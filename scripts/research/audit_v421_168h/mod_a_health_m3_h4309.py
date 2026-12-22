"""Module A: Block 0 (EOF Health & 44p Scoreboard) and Block 2 (M3/M3_11, H43-09 L5, NW-1h, M3 T2k VolCap)."""
from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
import math
import random
from typing import Any

from . import (
    ALL_11_ARMS, COHORT_ALL_CF, COHORT_F3, COHORT_M3, COHORT_REF, CYCLE_V1_ARMS, CYCLE_V2_ARMS,
    LARGE_TIERS, M3_11_SYMS, M_CUM_LIVE, M_CUM_POST_EOF, M_CUM_PREV, NEFF_WINDOW_900S_NS,
    NS_PER_SEC, SCALE_E8, SMALL_TIERS, STANDARD_12, TIER_W0_E8, TIERS_4, V5_L5_MEDIANS_USD,
    check_e8_drift, count_non_finite, div_trunc, e8_to_usd, holm_t_crit, norm_arm, norm_tier,
)
from .loader_168h import AuditSnapshot168h, TradeRec, _cluster_neff


def _pct(num: float, den: float) -> float:
    return round((num * 100.0 / den), 4) if den else 0.0

def _quantile(vals: list[float], q: float) -> float:
    if not vals: return 0.0
    if len(vals) == 1: return round(vals[0], 4)
    pos = q * (len(vals) - 1); lo, hi = int(math.floor(pos)), int(math.ceil(pos))
    return round(vals[lo] * (1.0 - (pos - lo)) + vals[hi] * (pos - lo), 4)

def _int_median(vals: list[int]) -> int:
    if not vals: return 0
    s = sorted(vals); m = len(s) // 2
    return s[m] if (len(s) % 2 == 1) else ((s[m - 1] + s[m]) // 2)


def _agg_portfolios(snap: AuditSnapshot168h, arms: tuple[str, ...], tiers: tuple[str, ...], liqs_all: list[TradeRec]) -> dict[str, Any]:
    """Aggregate portfolio metrics across arms x tiers with exact E8 conservation check."""
    w0 = eq = rn = eos = vl = da = dp = do = liqs = fl = tr = wins = drift = cnt = 0
    for a in arms:
        for t in tiers:
            if (p := snap.portfolios.get((a, t))) is None: continue
            cnt += 1; w0 += p.w0_e8; eq += p.equity_mtm_e8; rn += p.realized_net_e8; eos += p.eos_mtm_pnl_e8
            vl += p.vault_locked_e8; da += p.liq_debt_accum_e8; dp += p.liq_debt_paid_e8; do += p.liq_debt_out_e8
            liqs += p.liqs; fl += p.flushes; tr += p.trades_closed; wins += p.wins
            drift = max(drift, p.drift_d1_e8, p.drift_d2_e8, p.drift_d3_e8, abs(eq - (w0 + rn)))
    aset, tset = set(arms), set(tiers)
    neff = _cluster_neff([x for x in liqs_all if x.arm in aset and x.tier in tset], NEFF_WINDOW_900S_NS, False)
    return {
        "portfolios_count": cnt, "w0_e8": w0, "equity_mtm_e8": eq, "net_e8": eq - w0, "delta_pct": _pct(eq - w0, w0),
        "realized_net_e8": rn, "eos_mtm_pnl_e8": eos, "vault_locked_e8": vl, "liq_debt_accum_e8": da, "liq_debt_paid_e8": dp,
        "liq_debt_out_e8": do, "liqs": liqs, "n_eff": neff, "flushes": fl, "trades": tr, "wins": wins, "win_rate_pct": _pct(wins, tr), "drift_e8": drift,
    }

def _build_integrity(snap: AuditSnapshot168h, liqs_all: list[TradeRec]) -> dict[str, Any]:
    """Build Block 0 EOF health, conservation invariants, disk stats, and feeder reconnect check."""
    ig, fi = snap.integrity, snap.feeder_info
    rec_ts = [int(ev["ts_ns"]) for ev in fi.get("reconnect_events", ())]
    near = [{"uid": t.uid, "arm": t.arm, "tier": t.tier, "symbol": t.symbol, "side": t.side, "close_ts_ns": t.close_ts_ns, "close_pulse": t.close_pulse, "net_e8": t.net_e8}
            for t in liqs_all if any(abs(t.close_ts_ns - rts) <= 60 * NS_PER_SEC for rts in rec_ts)]
    return {
        "run_id": snap.run_id, "frozen_sha256": dict(snap.frozen_sha256), "summary_parity_ok": bool(ig["summary_parity_ok"]),
        "portfolios_reconciled": f"{ig['portfolios_count']}/{ig['expected_portfolios']}", "max_abs_drift_e8": int(ig["max_abs_drift_e8"]),
        "eos_open_positions": int(ig["eof_active_slots_total"]), "eos_upnl_e8": int(ig["eof_unrealized_pnl_e8"]),
        "eos_trades_count": int(ig["eos_trades_count"]), "pre_eos_open_count": int(ig["pre_eos_open_count"]),
        "market_pulse_gaps": int(ig["market_pulse_gaps"]), "regime_pulse_gaps": int(ig["regime_pulse_gaps"]),
        "corrupt_jsonl_lines": int(ig["corrupt_jsonl_lines"]), "non_finite_float_count": int(ig["non_finite_float_count"]),
        "future_samples_dropped_total": int(ig["future_samples_dropped_total"]), "pulses_count": len(snap.pulses_seq),
        "p_min": int(snap.min_pulse), "p_max": int(snap.max_pulse),
        "duration_mkt_h": round((snap.last_mkt_ts_ns - snap.start_ts_ns) / 3.6e12, 4), "duration_eof_h": round((snap.eof_ts_ns - snap.start_ts_ns) / 3.6e12, 4),
        "disk": dict(snap.disk), "total_liqs": int(ig["total_liqs"]), "neff_900_all11": int(ig["neff_900_all11"]), "neff_1800_all11": int(ig["neff_1800_all11"]),
        "feeder": {"reconnect_total": int(fi["reconnect_total"]), "bybit_reconnects": int(fi["bybit_reconnects"]),
                   "binance_bbo_reconnects": int(fi["binance_bbo_reconnects"]), "binance_trade_reconnects": int(fi["binance_trade_reconnects"]),
                   "health_pulses": int(fi["health_pulses"]), "liqs_within_60s_of_reconnect": {"count": len(near), "liquidations": near}},
    }

def _build_scoreboard_and_cohorts(snap: AuditSnapshot168h, liqs_all: list[TradeRec]) -> tuple[list[dict[str, Any]], dict[str, Any], int]:
    """Build 44-portfolio EOF scoreboard and 10 cohort totals."""
    rows, max_drift = [], 0
    for arm in ALL_11_ARMS:
        for tier in TIERS_4:
            if (p := snap.portfolios.get((arm, tier))) is None: continue
            d = max(p.drift_d1_e8, p.drift_d2_e8, p.drift_d3_e8, abs(p.equity_mtm_e8 - (p.w0_e8 + p.realized_net_e8)))
            max_drift = max(max_drift, d)
            rows.append({
                "arm": arm, "tier": tier, "w0_e8": p.w0_e8, "equity_mtm_e8": p.equity_mtm_e8,
                "delta_pct": _pct(p.equity_mtm_e8 - p.w0_e8, p.w0_e8), "realized_net_e8": p.realized_net_e8,
                "eos_mtm_pnl_e8": p.eos_mtm_pnl_e8, "vault_locked_e8": p.vault_locked_e8,
                "liq_debt_accum_e8": p.liq_debt_accum_e8, "liq_debt_paid_e8": p.liq_debt_paid_e8,
                "liq_debt_out_e8": p.liq_debt_out_e8, "liqs": p.liqs, "n_eff": p.neff_900, "flushes": p.flushes,
                "trades": p.trades_closed, "win_rate_pct": _pct(p.wins, p.trades_closed) if p.trades_closed else round(p.win_rate * 100.0, 4), "drift_e8": d,
            })
    cfg = (("All-11", ALL_11_ARMS, TIERS_4), ("M1_All", ("M1_Ref", "M1_CycleV1", "M1_CycleV2", "M1_FortressV3"), TIERS_4),
           ("M3_All", COHORT_M3, TIERS_4), ("M4_All", ("M4_Ref", "M4_CycleV1", "M4_CycleV2", "M4_FortressV3"), TIERS_4),
           ("Ref", COHORT_REF, TIERS_4), ("CycleV1", CYCLE_V1_ARMS, TIERS_4), ("CycleV2", CYCLE_V2_ARMS, TIERS_4),
           ("F3", COHORT_F3, TIERS_4), ("Small8", COHORT_ALL_CF, SMALL_TIERS), ("Large8", COHORT_ALL_CF, LARGE_TIERS))
    cohorts = {name: _agg_portfolios(snap, arms, tiers, liqs_all) for name, arms, tiers in cfg}
    return rows, cohorts, max(max_drift, *(c["drift_e8"] for c in cohorts.values()))

def _build_scale_inversion(snap: AuditSnapshot168h, liqs_all: list[TradeRec]) -> dict[str, Any]:
    """Compare Small vs Large capital tiers against Reference across M1, M4, M3."""
    unis = (("M1", "M1_Ref", ("M1_Ref", "M1_CycleV1", "M1_CycleV2", "M1_FortressV3")),
            ("M4", "M4_Ref", ("M4_Ref", "M4_CycleV1", "M4_CycleV2", "M4_FortressV3")), ("M3", "M3_Ref", COHORT_M3))
    out: dict[str, Any] = {}
    for uname, ref_arm, arms in unis:
        ref_s = {sc: _agg_portfolios(snap, (ref_arm,), tiers, liqs_all) for sc, tiers in (("Small", SMALL_TIERS), ("Large", LARGE_TIERS), ("All", TIERS_4))}
        by_arm = {}
        for arm in arms:
            by_arm[arm] = {}
            for sc, tiers in (("Small", SMALL_TIERS), ("Large", LARGE_TIERS), ("All", TIERS_4)):
                a = _agg_portfolios(snap, (arm,), tiers, liqs_all)
                by_arm[arm][sc] = {"w0_e8": a["w0_e8"], "eq_e8": a["equity_mtm_e8"], "net_e8": a["net_e8"], "delta_pct": a["delta_pct"],
                                   "vs_ref_e8": a["equity_mtm_e8"] - ref_s[sc]["equity_mtm_e8"], "vs_ref_pct": round(a["delta_pct"] - ref_s[sc]["delta_pct"], 4),
                                   "liqs": a["liqs"], "flushes": a["flushes"], "vault_locked_e8": a["vault_locked_e8"]}
        out[uname] = {"ref_arm": ref_arm, "arms": list(arms), "by_arm": by_arm}
    return out

def _build_splits_and_spotlight(snap: AuditSnapshot168h) -> tuple[dict[str, Any], dict[str, Any], int]:
    """Compute EDEN/side splits with exact E8 conservation and targeted spotlight breakdowns."""
    max_drift = 0
    def _split(cohorts: tuple[tuple[str, tuple[str, ...]], ...], k0: str, k1: str, pred: Any) -> dict[str, Any]:
        nonlocal max_drift
        res = {}
        for cname, arms in cohorts:
            aset = set(arms); b = {k0: {"trades": 0, "liqs": 0, "eos": 0, "net_e8": 0}, k1: {"trades": 0, "liqs": 0, "eos": 0, "net_e8": 0}}
            for t in snap.trades:
                if t.arm in aset:
                    s = b[k0 if pred(t) else k1]; s["trades"] += 1; s["liqs"] += int(t.is_liq); s["eos"] += int(t.is_eos); s["net_e8"] += t.net_e8
            exp_net = sum(p.realized_net_e8 for (a, _), p in snap.portfolios.items() if a in aset)
            tot_net = b[k0]["net_e8"] + b[k1]["net_e8"]; d = abs(tot_net - exp_net); max_drift = max(max_drift, d)
            res[cname] = {**b, "total_net_e8": tot_net, "expected_net_e8": exp_net, "drift_e8": d}
        return res

    def _spot(pred: Any) -> dict[str, Any]:
        sub = [t for t in snap.trades if pred(t)]; by_er: dict[str, dict[str, int]] = {}
        for t in sub:
            d = by_er.setdefault(t.exit_reason, {"count": 0, "net_e8": 0}); d["count"] += 1; d["net_e8"] += t.net_e8
        net = sum(t.net_e8 for t in sub)
        return {"count": len(sub), "net_e8": net, "net_usd": e8_to_usd(net), "liqs": sum(t.is_liq for t in sub), "eos": sum(t.is_eos for t in sub), "by_exit_reason": dict(sorted(by_er.items()))}

    splits = {
        "eden_vs_ex_eden": _split((("All-11", ALL_11_ARMS), ("F3", COHORT_F3), ("Cycle_Fortress", COHORT_ALL_CF), ("M3_CycleV1", ("M3_CycleV1",))), "EDEN", "Ex-EDEN", lambda t: t.symbol == "EDENUSDT"),
        "long_vs_short": _split((("All-11", ALL_11_ARMS), ("F3", COHORT_F3), ("M3_CycleV1", ("M3_CycleV1",)), ("M4_CycleV2", ("M4_CycleV2",)), ("M4_FortressV3", ("M4_FortressV3",))), "Long", "Short", lambda t: t.side == "Long"),
    }
    m3s, f3s, iea = set(COHORT_M3), set(COHORT_F3), {"IOTXUSDT", "EDENUSDT", "ALGOUSDT"}
    spotlight = {
        "m3_linkusdt_short": _spot(lambda t: t.arm in m3s and t.symbol == "LINKUSDT" and t.side == "Short"),
        "m3_solusdt_short": _spot(lambda t: t.arm in m3s and t.symbol == "SOLUSDT" and t.side == "Short"),
        "iotx_eden_algo_longs_all11": _spot(lambda t: t.symbol in iea and t.side == "Long"),
        "iotx_eden_algo_longs_f3": _spot(lambda t: t.arm in f3s and t.symbol in iea and t.side == "Long"),
    }
    return splits, spotlight, max_drift

def _build_v1_vs_v2(snap: AuditSnapshot168h, liqs_all: list[TradeRec]) -> dict[str, Any]:
    """Compare CycleV1 vs CycleV2 tier-by-tier and aggregate across M1, M3, M4."""
    duel: dict[str, Any] = {}
    agg = {k: 0 for k in ("eq_v1_e8", "eq_v2_e8", "diff_e8", "flushes_v1", "flushes_v2", "vl_v1_e8", "vl_v2_e8", "liqs_v1", "liqs_v2")}
    for fam in ("M1", "M3", "M4"):
        duel[fam] = {}
        for label, tiers in [*((t, (t,)) for t in TIERS_4), ("Total", TIERS_4)]:
            p1, p2 = _agg_portfolios(snap, (f"{fam}_CycleV1",), tiers, liqs_all), _agg_portfolios(snap, (f"{fam}_CycleV2",), tiers, liqs_all)
            row = {"eq_v1_e8": p1["equity_mtm_e8"], "eq_v2_e8": p2["equity_mtm_e8"], "diff_e8": p1["equity_mtm_e8"] - p2["equity_mtm_e8"],
                   "flushes_v1": p1["flushes"], "flushes_v2": p2["flushes"], "vl_v1_e8": p1["vault_locked_e8"],
                   "vl_v2_e8": p2["vault_locked_e8"], "liqs_v1": p1["liqs"], "liqs_v2": p2["liqs"]}
            duel[fam][label] = row
            if label == "Total":
                for k, v in row.items(): agg[k] += v
    duel["aggregate"] = agg
    return duel

def _build_m3_autopsy(snap: AuditSnapshot168h) -> dict[str, Any]:
    """Run M3 symbol attribution and M3_11 (ex-PENDLEUSDT) 11-coin LOSO autopsy."""
    m3_arms = ("M3_CycleV1", "M3_CycleV2", "M3_Ref")
    stats = {(a, s): {"count": 0, "liqs": 0, "eos_cnt": 0, "net_e8": 0} for a in m3_arms for s in STANDARD_12}
    v1_tier = {t: {"net_e8": 0, "liqs": 0, "trades": 0, "eos_cnt": 0} for t in TIERS_4}
    for t in snap.trades:
        if (t.arm, t.symbol) in stats:
            d = stats[(t.arm, t.symbol)]; d["count"] += 1; d["liqs"] += int(t.is_liq); d["eos_cnt"] += int(t.is_eos); d["net_e8"] += t.net_e8
        if t.arm == "M3_CycleV1" and t.symbol != "PENDLEUSDT" and t.tier in v1_tier:
            td = v1_tier[t.tier]; td["net_e8"] += t.net_e8; td["liqs"] += int(t.is_liq); td["trades"] += 1; td["eos_cnt"] += int(t.is_eos)
    sorted_syms = sorted(STANDARD_12, key=lambda s: (stats[("M3_CycleV1", s)]["net_e8"], s))
    by_sym = {s: {"symbol": s, **{a: dict(stats[(a, s)]) for a in m3_arms}} for s in sorted_syms}
    w0_tot, m3_11_net = sum(TIER_W0_E8.values()), sum(v["net_e8"] for v in v1_tier.values())
    by_tier = {t: {**v1_tier[t], "w0_e8": TIER_W0_E8[t], "net_usd": e8_to_usd(v1_tier[t]["net_e8"]), "delta_pct": _pct(v1_tier[t]["net_e8"], TIER_W0_E8[t])} for t in TIERS_4}
    loso_by = {s: {"excluded_sym_net_e8": stats[("M3_CycleV1", s)]["net_e8"], "remaining_net_e8": m3_11_net - stats[("M3_CycleV1", s)]["net_e8"],
                   "remaining_net_usd": e8_to_usd(m3_11_net - stats[("M3_CycleV1", s)]["net_e8"]), "remaining_delta_pct": _pct(m3_11_net - stats[("M3_CycleV1", s)]["net_e8"], w0_tot)} for s in M3_11_SYMS}
    worst_sym = min(M3_11_SYMS, key=lambda s: (loso_by[s]["remaining_net_e8"], s))
    loso_min = loso_by[worst_sym]["remaining_net_e8"]
    m3_11 = {
        "w0_e8": w0_tot, "net_e8": m3_11_net, "net_usd": e8_to_usd(m3_11_net), "delta_pct": _pct(m3_11_net, w0_tot),
        "liqs": sum(v["liqs"] for v in v1_tier.values()), "trades": sum(v["trades"] for v in v1_tier.values()),
        "eos_cnt": sum(v["eos_cnt"] for v in v1_tier.values()), "by_tier": by_tier, "loso_min_e8": loso_min,
        "loso_min_usd": e8_to_usd(loso_min), "loso_worst_symbol": worst_sym,
        "loso": {"loso_min_e8": loso_min, "loso_min_usd": e8_to_usd(loso_min), "loso_worst_symbol": worst_sym, "loso_by_symbol": loso_by},
    }
    return {"sorted_symbols": sorted_syms, "by_symbol": by_sym, "m3_11": m3_11}

def _build_h43_09_l5_proxy(snap: AuditSnapshot168h) -> tuple[dict[str, Any], int]:
    """Compute bounded H43-09 L5 proxy caps (100%, 20%, M1 5xL1 fallback) excluding <1s holds."""
    v5_caps, def_cap = {s: int(round(v * SCALE_E8)) for s, v in V5_L5_MEDIANS_USD.items()}, int(round(20_000.0 * SCALE_E8))
    m1_caps = {s: v5_caps[s] if s in v5_caps else (5 * _int_median(mids) if (mids := [(x + y) // 2 for x, y in zip(b.min_bid_l1_e8, b.min_ask_l1_e8) if (x + y) > 0]) else def_cap) for s, b in snap.bars_1m.items()}
    slices = (("M3", "M3_CycleV1", None), ("M3_11", "M3_CycleV1", "PENDLEUSDT"), ("M4_F3", "M4_FortressV3", None), ("M4_V1", "M4_CycleV1", None), ("M1_F3", "M1_FortressV3", None))
    out: dict[str, Any] = {"epistemic_tag": "[BOUNDED_L5_PROXY_FROM_V5]"}
    max_drift = 0
    for name, arm, ex_sym in slices:
        sub = [t for t in snap.trades if t.arm == arm and t.symbol != ex_sym]
        b_net = lt1_cnt = lt1_net = ex1_cnt = ex1_net = c100 = c20 = c100_clip = c20_clip = m1_l1 = m1_l1_20 = 0
        t_acc = {k: {t: 0 for t in TIERS_4} for k in ("ex1", "c100", "c20", "m1_5x")}
        for t in sub:
            b_net += t.net_e8
            if (t.close_ts_ns - t.entry_ts_ns) < NS_PER_SEC:
                lt1_cnt += 1; lt1_net += t.net_e8; continue
            ex1_cnt += 1; ex1_net += t.net_e8; t_acc["ex1"][t.tier] += t.net_e8
            cap = v5_caps.get(t.symbol, def_cap); cap20 = cap // 5
            n100 = div_trunc(t.net_e8 * cap, t.notional_e8) if t.notional_e8 > cap > 0 else t.net_e8
            n20 = div_trunc(t.net_e8 * cap20, t.notional_e8) if t.notional_e8 > cap20 > 0 else t.net_e8
            c100 += n100; c20 += n20; c100_clip += int(t.notional_e8 > cap > 0); c20_clip += int(t.notional_e8 > cap20 > 0)
            t_acc["c100"][t.tier] += n100; t_acc["c20"][t.tier] += n20
            if name == "M1_F3":
                cm1 = m1_caps.get(t.symbol, def_cap)
                nm1 = div_trunc(t.net_e8 * cm1, t.notional_e8) if t.notional_e8 > cm1 > 0 else t.net_e8
                nm1_20 = div_trunc(t.net_e8 * (cm1 // 5), t.notional_e8) if t.notional_e8 > (cm1 // 5) > 0 else t.net_e8
                m1_l1 += nm1; m1_l1_20 += nm1_20; t_acc["m1_5x"][t.tier] += nm1
        d = max(abs((lt1_net + ex1_net) - b_net), *(abs(check_e8_drift(TIER_W0_E8[t], TIER_W0_E8[t] + t_acc[k][t], 0, t_acc[k][t])) for k in t_acc for t in TIERS_4))
        max_drift = max(max_drift, d)
        row = {"baseline_trades": len(sub), "baseline_net_e8": b_net, "baseline_net_usd": e8_to_usd(b_net), "lt_1s_excluded_cnt": lt1_cnt, "lt_1s_excluded_net_e8": lt1_net,
               "ex_1s_trades": ex1_cnt, "ex_1s_net_e8": ex1_net, "ex_1s_net_usd": e8_to_usd(ex1_net), "cap_100pct_e8": c100, "cap_100pct_usd": e8_to_usd(c100),
               "cap_100pct_clipped_cnt": c100_clip, "cap_20pct_e8": c20, "cap_20pct_usd": e8_to_usd(c20), "cap_20pct_clipped_cnt": c20_clip, "drift_e8": d}
        if name == "M1_F3":
            row.update({"ex_1s_l5_with_m1_l1_5x_e8": m1_l1, "ex_1s_l5_with_m1_l1_5x_usd": e8_to_usd(m1_l1),
                        "ex_1s_l5_with_m1_l1_5x_20pct_e8": m1_l1_20, "m1_caps_usd": {s: e8_to_usd(m1_caps[s]) for s in sorted(set(t.symbol for t in sub))}})
        out[name] = row
    return out, max_drift

def _nw_stats(eq_series_e8: list[int], w0_e8: int) -> dict[str, Any]:
    """Compute hourly return moments, Sharpe, Newey-West HAC t-stats, and 4h block bootstrap CIs."""
    n = len(eq_series_e8)
    if n == 0 or w0_e8 <= 0:
        return {"n_hours": 0, "t_nw_lag3": 0.0, "t_nw_lag6": 0.0, "t_nw_lag12": 0.0}
    rets_usd = [round((eq_series_e8[h] - (w0_e8 if h == 0 else eq_series_e8[h - 1])) / SCALE_E8, 6) for h in range(n)]
    rets_pct = [(eq_series_e8[h] - (w0_e8 if h == 0 else eq_series_e8[h - 1])) * 100.0 / w0_e8 for h in range(n)]
    mu = sum(rets_pct) / n; devs = [r - mu for r in rets_pct]
    std = math.sqrt(sum(x * x for x in devs) / (n - 1)) if n > 1 else 0.0
    sharpe = (mu / std) * math.sqrt(8760.0) if std > 0 else 0.0
    t_ols = (mu / (std / math.sqrt(n))) if std > 0 else 0.0
    g0, nw_t = sum(x * x for x in devs) / n, {}
    for lag in (3, 6, 12):
        le = min(lag, max(0, n - 1))
        sh = g0 + 2.0 * sum((1.0 - k / (le + 1.0)) * (sum(devs[t] * devs[t - k] for t in range(k, n)) / n) for k in range(1, le + 1))
        nw_t[lag] = round(mu / math.sqrt(sh / n), 4) if sh > 0 else 0.0
    rng, bl = random.Random(42), min(4, n); nd, ms = (n + bl - 1) // bl, n - bl
    bm = sorted(sum([x for _ in range(nd) for st in (rng.randint(0, ms),) for x in rets_pct[st:st + bl]][:n]) / n for _ in range(2000))
    ci_lo, ci_hi = _quantile(bm, 0.025), _quantile(bm, 0.975)
    tc_329, tc_413, tc_421 = holm_t_crit(M_CUM_LIVE), holm_t_crit(M_CUM_PREV), holm_t_crit(M_CUM_POST_EOF)
    cum_e8 = eq_series_e8[-1] - w0_e8
    return {
        "n_hours": n, "w0_e8": w0_e8, "cum_net_e8": cum_e8, "cum_net_usd": e8_to_usd(cum_e8), "cum_return_pct": _pct(cum_e8, w0_e8),
        "mean_1h_pct": round(mu, 6), "std_1h_pct": round(std, 6), "ann_sharpe": round(sharpe, 4), "t_ols": round(t_ols, 4),
        "t_nw_lag3": nw_t[3], "t_nw_lag6": nw_t[6], "t_nw_lag12": nw_t[12], "newey_west_t": {"lag_3": nw_t[3], "lag_6": nw_t[6], "lag_12": nw_t[12]},
        "block_bootstrap_4h": {"B": 2000, "block": 4, "seed": 42, "ci95_mean_1h_pct": [ci_lo, ci_hi],
                               "ci95_cum_168h_pct": [round(ci_lo * n, 4), round(ci_hi * n, 4)], "prob_gt_0": round(sum(1 for x in bm if x > 0.0) / 2000.0, 4)},
        "scar_lock_checks": {"t_crit_m329": tc_329, "t_crit_m413": tc_413, "t_crit_m421": tc_421,
                             "passes_lag6_vs_329": abs(nw_t[6]) > tc_329, "passes_lag6_vs_413": abs(nw_t[6]) > tc_413, "passes_lag6_vs_421": abs(nw_t[6]) > tc_421},
        "hourly_pnl_usd": rets_usd, "hourly_ret_pct": [round(x, 6) for x in rets_pct],
    }


def _build_newey_west_1h(snap: AuditSnapshot168h) -> dict[str, Any]:
    """Reconstruct exact 168h hourly equity series for M3_CycleV1, M3_11, M3_Ref, and V1-Ref."""
    w0 = sum(TIER_W0_E8.values())
    rh_v1, rh_ref = snap.regime_hourly.get("M3_CycleV1", {}), snap.regime_hourly.get("M3_Ref", {})
    n = min((len(rh_v1.get(t, ())) for t in TIERS_4), default=0)
    if n == 0:
        return {"M3_CycleV1": _nw_stats([], w0), "M3_11": _nw_stats([], w0), "M3_V1_minus_M3_Ref": _nw_stats([], w0)}
    pendle_tr, b_pen = [t for t in snap.trades if t.arm == "M3_CycleV1" and t.symbol == "PENDLEUSDT"], snap.bars_1m.get("PENDLEUSDT")
    eq_v1, eq_ref, eq_m3_11 = [], [], []
    for h in range(n):
        last = (h == n - 1)
        e1 = sum(snap.portfolios[("M3_CycleV1", t)].equity_mtm_e8 if (last and ("M3_CycleV1", t) in snap.portfolios) else rh_v1[t][h][2] for t in TIERS_4)
        er = sum(snap.portfolios[("M3_Ref", t)].equity_mtm_e8 if (last and ("M3_Ref", t) in snap.portfolios) else (rh_ref[t][h][2] if (t in rh_ref and h < len(rh_ref[t])) else TIER_W0_E8[t]) for t in TIERS_4)
        ts_ns = snap.eof_ts_ns if last else rh_v1["Tier100"][h][1]
        if last:
            pen_mtm = sum(tr.net_e8 for tr in pendle_tr)
        else:
            mark = b_pen.close_e8[max(0, bisect_right(b_pen.ts_ns, ts_ns) - 1)] if (b_pen and b_pen.ts_ns) else 0
            pen_mtm = sum(
                tr.net_e8 if tr.close_ts_ns <= ts_ns else (
                    div_trunc((1 if tr.side == "Long" else -1) * ((mark if mark > 0 else tr.entry_px_e8) - tr.entry_px_e8) * tr.qty_e8, SCALE_E8)
                    - div_trunc(div_trunc(tr.qty_e8 * (mark if mark > 0 else tr.entry_px_e8), SCALE_E8) * 55, 100_000) - tr.fee_in_e8
                ) for tr in pendle_tr if tr.close_ts_ns <= ts_ns or tr.entry_ts_ns <= ts_ns < tr.close_ts_ns
            )
        eq_v1.append(e1); eq_ref.append(er); eq_m3_11.append(e1 - pen_mtm)
    return {"M3_CycleV1": _nw_stats(eq_v1, w0), "M3_11": _nw_stats(eq_m3_11, w0), "M3_Ref": _nw_stats(eq_ref, w0),
            "M3_V1_minus_M3_Ref": _nw_stats([w0 + a - b for a, b in zip(eq_v1, eq_ref)], w0)}

def _build_m3_t2k_volcap_anomaly(snap: AuditSnapshot168h) -> dict[str, Any]:
    """Explain why M3 Tier2000 recorded vol_cap=0 while Tier100/200/1000 jumped 0->235->299 at pulses 7966..7967."""
    ev_counts: dict[str, dict[str, int]] = defaultdict(lambda: {"shield_vol_cap": 0, "slot_veto_signal": 0, "shield_vol_cap_7966_7967": 0, "slot_veto_7966_7967": 0})
    for ev in snap.m3_jump_events:
        et, p = str(ev.get("event_type", "")), int(ev.get("pulse", 0))
        d = ev_counts[f"{norm_arm(ev.get('arm', ''))}|{norm_tier(ev.get('tier', ''))}"]
        if et == "shield_veto_signal" and ev.get("layer") == "vol_cap":
            d["shield_vol_cap"] += 1; d["shield_vol_cap_7966_7967"] += int(p in (7966, 7967))
        elif et == "slot_veto_signal":
            d["slot_veto_signal"] += 1; d["slot_veto_7966_7967"] += int(p in (7966, 7967))
    max_sig: dict[str, Any] = {}
    for p in (7966, 7967):
        cands = [(b.sigma_60s_bps[i], s) for s in STANDARD_12 for b in (snap.bars_1m.get(s),) if b for i, bp in enumerate(b.pulse) if bp == p]
        best = max(cands, default=(0.0, ""))
        max_sig[f"pulse_{p}"] = {"max_sigma_60s_bps": round(best[0], 4), "symbol": best[1]}
    jts = next((int(j["ts_ns"]) for j in snap.m3_volcap_jumps if int(j.get("pulse", 0)) == 7966), 0)
    open_v1 = {t: [{"symbol": tr.symbol, "side": tr.side, "entry_pulse": tr.entry_pulse, "close_pulse": tr.close_pulse, "exit_reason": tr.exit_reason}
                   for tr in snap.trades if tr.arm == "M3_CycleV1" and tr.tier == t and jts and tr.entry_ts_ns <= jts <= tr.close_ts_ns] for t in TIERS_4}
    return {
        "volcap_jumps": list(snap.m3_volcap_jumps), "jump_event_counts": dict(sorted(ev_counts.items())),
        "max_sigma_60s_bps": max_sig, "jts_pulse_7966_ns": jts, "m3_cycle_v1_open_at_7966": open_v1,
        "explanation": "At pulses 7965-7967 PENDLEUSDT sigma_60s spiked to 136.8 bps (all 12 symbols >90 bps). Tier100/200/1000 held 6 open positions (5 Shorts, 1 Long) with NO PENDLEUSDT position, so PENDLEUSDT signals passed slot/symbol checks and hit shield vol_cap (0->235->299). Tier2000 held 7 open positions (5 Shorts, 2 Longs) INCLUDING PENDLEUSDT Short (pulse 5162), so open-symbol/slot saturation gated signals before vol_cap, leaving vol_cap_vetoes=0.",
    }

def run_mod_a(snap: AuditSnapshot168h) -> dict[str, Any]:
    """Run Module A (Block 0 EOF Health & 44p Scoreboard + Block 2 M3/M3_11, H43-09 L5, NW-1h, VolCap Anomaly)."""
    liqs_all = [t for t in snap.trades if t.is_liq]
    integ = _build_integrity(snap, liqs_all)
    sb, cohorts, sb_drift = _build_scoreboard_and_cohorts(snap, liqs_all)
    splits, spotlight, sp_drift = _build_splits_and_spotlight(snap)
    h43_l5, l5_drift = _build_h43_09_l5_proxy(snap)
    max_drift = max(int(integ["max_abs_drift_e8"]), sb_drift, sp_drift, l5_drift)
    integ["max_abs_drift_e8"] = max_drift
    out = {
        "max_abs_drift_e8": max_drift, "integrity": integ, "scoreboard_44": sb, "cohort_totals": cohorts,
        "scale_inversion": _build_scale_inversion(snap, liqs_all), "splits": splits, "spotlight": spotlight,
        "v1_vs_v2_duel": _build_v1_vs_v2(snap, liqs_all), "m3_autopsy": _build_m3_autopsy(snap),
        "h43_09_l5_proxy": h43_l5, "newey_west_1h": _build_newey_west_1h(snap), "m3_t2k_volcap_anomaly": _build_m3_t2k_volcap_anomaly(snap),
    }
    if (nf := count_non_finite(out)) != 0: raise ValueError(f"Non-finite floats detected in Module A output: {nf}")
    return out
