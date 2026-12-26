"""Module P2 — Tail-Risk & Emergency Pruning (L2A vs L2B) Forensic Auditor."""

from __future__ import annotations

import bisect
from collections import defaultdict
import math
import random
from typing import Any

try:
    from lab_v44_master42h import ARM_FAMILY, E8, TIER_CLIP_USD
    from lab_v44_master42h.loader_42h import ns_to_iso, opt_float, quantile, round_clean, safe_float, safe_int
except ImportError:
    from scripts.research.lab_v44_master42h import ARM_FAMILY, E8, TIER_CLIP_USD
    from scripts.research.lab_v44_master42h.loader_42h import ns_to_iso, opt_float, quantile, round_clean, safe_float, safe_int

L2_ENABLED_ARMS = frozenset({"M3Ref", "M3Target01", "M5HeavyRef", "M5HeavyTarget01", "M4Ref", "M4Target01"})
L2_DISABLED_ARMS = frozenset({"M3CycleV2", "M3TargetV3", "M3Manual", "M5HeavyCycleV2", "M5HeavyTargetV3", "M5Manual", "M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Manual"})
THIN_SYMBOLS = frozenset({"STRKUSDT", "PENDLEUSDT", "ALGOUSDT", "ENAUSDT", "EDENUSDT"})
BV03B_F = ("entry_tfi_10s", "entry_er_5m", "entry_sigma_15m_bps", "entry_btc_u_bps", "entry_same_l5_usd")
BZ01_F = ("age_at_max_mae_s", "best_upnl_after_max_mae_bps", "sec_to_mae_500_bp")
BB_F = ("peak_sigma_60s_bps", "peak_hawkes_rho", "ofi_1m", "d_oi_60m_pct", "entry_er_5m", "entry_sigma_15m_bps")
LIQ_BPS, TWIN_NS, WAVE_NS, BB_FB_NS, PERM_RUNS, PERM_SEED = 1944.5, 3_600_000_000_000, 21_600_000_000_000, 120_000_000_000, 500, 44632026 + 200
H43_09_FORMULA = (
    "E0=gross_e8-fee_in_e8-funding_e8 (0 exit taker fee); E1=net_e8 (VIP-0 5.5bp exit taker); "
    "ratio=exit_notional_e8/min_exit_l5_e8 (min positive of BV-01 1m exit-side L5 & exit_opp_l5_e8); "
    "extra_bps=0 if ratio<=0.20 else 5*(ratio-0.20) if ratio<=1.00 else min(500,10+15*(ratio-1.0)); "
    "E2=E1-round(exit_notional_e8*extra_bps/10000)."
)


def _usd(v_e8: int, d: int = 4) -> float: return round_clean(v_e8 / E8, d)
def _pct(a: int | float, b: int | float) -> float | None: return round_clean(100.0 * (b - a) / a, 4) if a > 0 else None
def _mmx(vals: list[float], d: int = 4) -> dict[str, Any]:
    return {"n": len(vals), "min": round_clean(min(vals), d), "median": quantile(vals, 0.5, d), "max": round_clean(max(vals), d)} if vals else {"n": 0, "min": None, "median": None, "max": None}


def _nearest(bars: list[dict[str, Any]], ts: list[int], t_ns: int) -> dict[str, Any] | None:
    if not bars or t_ns <= 0: return None
    i = bisect.bisect_left(ts, t_ns)
    return (bars[0] if i <= 0 else bars[-1]) if (i <= 0 or i >= len(bars)) else (bars[i - 1] if (t_ns - ts[i - 1]) <= (ts[i] - t_ns) else bars[i])


def _oi_win(bars: list[dict[str, Any]], ts: list[int], t_ns: int) -> dict[str, float | None]:
    om, ot, op = (safe_int(x.get("close_oi_e8")) if x else 0 for x in (_nearest(bars, ts, t_ns - TWIN_NS), _nearest(bars, ts, t_ns), _nearest(bars, ts, t_ns + 900_000_000_000)))
    return {"d_oi_m60_to_trig_pct": _pct(om, ot), "d_oi_trig_to_p15_pct": _pct(ot, op), "d_oi_m60_to_p15_pct": _pct(om, op)}


def _bb_1hz(bb: dict[str, Any] | None) -> dict[str, float | None]:
    samps = (bb.get("samples") or ()) if bb else ()
    if not samps:
        return {"peak_spread_bps": None, "peak_sigma_60s_bps": None, "min_l1_usd": None, "peak_hawkes_rho": None, "ofi_1m": None}
    l1 = [v for s in samps for v in (safe_int(s.get("bid_l1_e8")), safe_int(s.get("ask_l1_e8"))) if v > 0]
    be, se = sum(safe_int(s.get("buy_vol_1s_e8")) for s in samps), sum(safe_int(s.get("sell_vol_1s_e8")) for s in samps)
    return {"peak_spread_bps": round_clean(max(safe_float(s.get("spread_bps")) for s in samps), 4), "peak_sigma_60s_bps": round_clean(max(safe_float(s.get("sigma_60s_bps")) for s in samps), 4), "min_l1_usd": _usd(min(l1), 2) if l1 else None, "peak_hawkes_rho": round_clean(max(safe_float(s.get("hawkes_rho")) for s in samps), 4), "ofi_1m": round_clean((be - se) / (be + se), 4) if (be + se) > 0 else 0.0}


def _e2_stress(not_e8: int, l5_e8: int) -> tuple[float, float, int, bool, bool]:
    if not_e8 <= 0 or l5_e8 <= 0: return 0.0, 0.0, 0, False, False
    r = not_e8 / l5_e8
    b20, b100 = r > 0.20, r > 1.00
    xb = 0.0 if not b20 else (5.0 * (r - 0.20) if not b100 else min(500.0, 10.0 + 15.0 * (r - 1.0)))
    return r, xb, int(round(not_e8 * xb / 10_000.0)), b20, b100


def _cluster_waves(rows: list[dict[str, Any]], ts_key: str) -> list[tuple[str, list[dict[str, Any]]]]:
    by_ss: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in rows: by_ss[(r["symbol"], r["side"])].append(r)
    out: list[tuple[str, list[dict[str, Any]]]] = []
    for (sym, side), grp in sorted(by_ss.items()):
        cls: list[list[dict[str, Any]]] = []
        for r in sorted(grp, key=lambda x: x[ts_key]):
            cls.append([r]) if (not cls or (r[ts_key] - cls[-1][-1][ts_key]) > WAVE_NS) else cls[-1].append(r)
        out.extend((f"{sym}_{side}_Wave{i}", cl) for i, cl in enumerate(cls, 1))
    return out


def _market_cf(tr: dict[str, Any], bars: list[dict[str, Any]], ts: list[int]) -> dict[str, Any]:
    epx, qty = safe_int(tr.get("entry_px_e8")), safe_int(tr.get("qty_e8"))
    fee_in, fund, cns = safe_int(tr.get("fee_in_e8")), safe_int(tr.get("funding_e8")), safe_int(tr.get("close_ts_ns"))
    sign, tp_bps = (1 if str(tr.get("side") or "") == "Long" else -1), max(safe_float(tr.get("tp_target_bps"), 10.0), 1.0)
    if epx <= 0 or qty <= 0 or not bars:
        n0 = safe_int(tr.get("net_e8"))
        return {"outcome": "NO_DATA", "cf_net_e8": n0, "cf_net_usd": _usd(n0), "max_adv_bps": 0.0, "max_fav_bps": 0.0, "eof_bps": 0.0}
    liq_px, tp_px = int(round(epx * (1.0 - sign * LIQ_BPS / 10_000.0))), int(round(epx * (1.0 + sign * tp_bps / 10_000.0)))
    idx = bisect.bisect_right(ts, cns)
    post = bars[idx:] if idx < len(bars) else bars[-1:]
    oc, m_adv, m_fav = "OPEN_EOF_MTM", 0.0, -1e9
    for b in post:
        hi, lo = safe_int(b.get("high_mid_e8")), safe_int(b.get("low_mid_e8"))
        fav, adv = (hi, lo) if sign > 0 else (lo, hi)
        if adv > 0: m_adv = max(m_adv, -sign * (adv - epx) / epx * 10_000.0)
        if fav > 0: m_fav = max(m_fav, sign * (fav - epx) / epx * 10_000.0)
        if oc == "OPEN_EOF_MTM":
            if (sign > 0 and 0 < lo <= liq_px) or (sign < 0 and hi >= liq_px): oc = "LIQUIDATED"
            elif (sign > 0 and hi >= tp_px) or (sign < 0 and 0 < lo <= tp_px): oc = "HIT_TP"
    eof_px = safe_int(post[-1].get("close_mid_e8")) or epx
    if oc == "LIQUIDATED": cf_e8 = -(((qty * epx) // E8) // 5) - fee_in - fund
    elif oc == "HIT_TP": cf_e8 = (sign * (tp_px - epx) * qty // E8) - fee_in - (((tp_px * qty // E8) * 2 + 9999) // 10_000) - fund
    else: cf_e8 = (sign * (eof_px - epx) * qty // E8) - fee_in - (((eof_px * qty // E8) * 55 + 99999) // 100_000) - fund
    return {"outcome": oc, "cf_net_e8": cf_e8, "cf_net_usd": _usd(cf_e8), "max_adv_bps": round_clean(m_adv, 2), "max_fav_bps": round_clean(m_fav if m_fav > -1e8 else 0.0, 2), "eof_bps": round_clean(sign * (eof_px - epx) / epx * 10_000.0, 2)}


def _agg_em(rows: list[dict[str, Any]]) -> dict[str, Any]:
    e0, e1, e2 = sum(r["e0_e8"] for r in rows), sum(r["e1_e8"] for r in rows), sum(r["e2_e8"] for r in rows)
    sl, fe, nt = sum(r["e2_extra_slip_e8"] for r in rows), sum(r["fee_out_e8"] for r in rows), sum(r["exit_notional_e8"] for r in rows)
    pc, cf = sum(r["pa_cost_e8"] for r in rows), sum(r["market_cf"]["cf_net_e8"] for r in rows)
    return {
        "count": len(rows), "e0_e8": e0, "e1_e8": e1, "e2_e8": e2, "e2_extra_slip_e8": sl, "exit_fee_e8": fe, "pa_cost_e8": pc, "exit_notional_e8": nt, "e0_usd": _usd(e0), "e1_usd": _usd(e1), "e2_usd": _usd(e2), "e2_extra_slip_usd": _usd(sl), "exit_fee_usd": _usd(fe), "pa_cost_usd": _usd(pc),
        "market_cf_net_e8": cf, "market_cf_net_usd": _usd(cf), "saved_vs_market_cf_e1_e8": e1 - cf, "saved_vs_market_cf_e1_usd": _usd(e1 - cf), "saved_vs_market_cf_e2_e8": e2 - cf, "saved_vs_market_cf_e2_usd": _usd(e2 - cf),
        "breaches_gt_20pct": sum(int(r["breach_gt_20pct"]) for r in rows), "breaches_gt_100pct": sum(int(r["breach_gt_100pct"]) for r in rows), "clip_to_l5_ratio": _mmx([r["clip_to_l5_ratio"] for r in rows], 5), "mae_bps": _mmx([r["mae_bps"] for r in rows], 2), "dist_liq_pct": _mmx([r["dist_liq_pct"] for r in rows], 3), "age_h": _mmx([r["age_h"] for r in rows], 3),
        "bv03b": {f: _mmx([v for r in rows if (v := r["bv03b"][f]) is not None], 4) for f in BV03B_F}, "bz01": {f: _mmx([v for r in rows if (v := r["bz01"][f]) is not None], 2) for f in BZ01_F}, "bv07_oi_m60_to_trig_pct": _mmx([v for r in rows if (v := r["bv07_oi"]["d_oi_m60_to_trig_pct"]) is not None], 3),
        "bb_exact_matched": sum(int(r["bb_join_mode"] == "exact_key") for r in rows), "bb_coincident_matched": sum(int(r["bb_join_mode"] == "coincident_120s") for r in rows), "blackbox_1hz_peaks": {k: _mmx([v for r in rows if (v := r["blackbox_1hz"][k]) is not None], 4) for k in ("peak_spread_bps", "peak_sigma_60s_bps", "min_l1_usd", "peak_hawkes_rho", "ofi_1m")},
    }


def _sec1_l2a_vs_l2b(ds: dict[str, Any], m1_ts: dict[str, list[int]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    pa_em = [p for p in (ds["events_by_type"].get("prune_action") or ()) if p.get("rule") == "Emergency"]
    tbk, by_sym = ds["trades_by_key"], ds["market_1m"].get("by_symbol") or {}
    bb_key: dict[tuple[str, str, int], dict[str, Any]] = {}
    bb_ss: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for b in ds["events_by_type"].get("flight_blackbox_60s") or ():
        k = (str(b.get("arm") or ""), str(b.get("tier") or ""), safe_int(b.get("trade_id")))
        if k not in bb_key or b.get("trigger") == "near_liq_10pct": bb_key[k] = b
        bb_ss[(str(b.get("symbol") or ""), str(b.get("side") or ""))].append(b)
    rows, unm, unk = [], 0, 0
    for p in pa_em:
        arm, tier, tid = str(p.get("arm") or ""), str(p.get("tier") or ""), safe_int(p.get("trade_id"))
        act, sym, side = str(p.get("action") or ""), str(p.get("symbol") or ""), str(p.get("side") or "")
        cls = "L2A" if act == "emergency_taker_close" else ("L2B" if act == "chronic_taker_close" else "UNKNOWN")
        tr = tbk.get((arm, tier, tid))
        unk += int(cls == "UNKNOWN"); unm += int(tr is None); tr = tr or {}
        tns = safe_int(tr.get("close_ts_ns")) or safe_int(p.get("ts_ns"))
        ens = safe_int(tr.get("first_fill_ts_ns")) or safe_int(tr.get("order_sent_ts_ns")) or safe_int(tr.get("signal_ts_ns"))
        qty, xpx = safe_int(tr.get("qty_e8")), safe_int(tr.get("exit_px_e8"))
        ex_not = (qty * xpx // E8) if (qty > 0 and xpx > 0) else (safe_int(tr.get("filled_notional_e8")) or safe_int(tr.get("effective_clip_e8")) or int(round(TIER_CLIP_USD.get(tier, 0.0) * E8)))
        e0 = safe_int(tr.get("gross_e8")) - safe_int(tr.get("fee_in_e8")) - safe_int(tr.get("funding_e8")) if tr else -safe_int(p.get("cost_e8"))
        e1 = safe_int(tr.get("net_e8")) if tr else -safe_int(p.get("cost_e8"))
        bars, tsl = by_sym.get(sym) or [], m1_ts.get(sym) or []
        bar = _nearest(bars, tsl, tns)
        bv01_l5, opp_l5 = (safe_int(bar.get("min_bid_l5_e8" if side == "Long" else "min_ask_l5_e8")) if bar else 0), safe_int(tr.get("exit_opp_l5_e8"))
        ratio, xbps, xsl, b20, b100 = _e2_stress(ex_not, min_l5 := min((v for v in (bv01_l5, opp_l5) if v > 0), default=0))
        bb, bmode = bb_key.get((arm, tier, tid)), "exact_key"
        if bb is None:
            near = [(abs(safe_int(b.get("ts_ns")) - tns), b) for b in bb_ss.get((sym, side), ()) if abs(safe_int(b.get("ts_ns")) - tns) <= BB_FB_NS]
            bb, bmode = (min(near, key=lambda x: x[0])[1], "coincident_120s") if near else (None, "none")
        rows.append({
            "class": cls, "action": act, "arm": arm, "family": ARM_FAMILY.get(arm, ""), "tier": tier, "trade_id": tid, "symbol": sym, "side": side,
            "entry_ts_ns": ens, "close_ts_ns": tns, "entry_iso": ns_to_iso(ens), "close_iso": ns_to_iso(tns), "pa_cost_e8": safe_int(p.get("cost_e8")),
            "fee_out_e8": safe_int(tr.get("fee_out_e8")), "e0_e8": e0, "e1_e8": e1, "e2_e8": e1 - xsl, "e2_extra_slip_e8": xsl, "e2_extra_slip_bps": round_clean(xbps, 3),
            "e0_usd": _usd(e0), "e1_usd": _usd(e1), "e2_usd": _usd(e1 - xsl), "exit_notional_e8": ex_not, "bv01_exit_l5_e8": bv01_l5, "exit_opp_l5_e8": opp_l5,
            "min_exit_l5_e8": min_l5, "clip_to_l5_ratio": round_clean(ratio, 5), "breach_gt_20pct": b20, "breach_gt_100pct": b100,
            "mae_bps": round_clean(safe_float(p.get("mae_bps")), 3), "dist_liq_pct": round_clean(safe_float(p.get("dist_liq_pct")), 4), "age_h": round_clean(safe_float(p.get("age_secs")) / 3600.0, 3),
            "bv03b": {f: opt_float(tr.get(f)) for f in BV03B_F}, "bz01": {f: opt_float(tr.get(f)) for f in BZ01_F},
            "bv07_oi": _oi_win(bars, tsl, tns), "bb_join_mode": bmode, "blackbox_1hz": _bb_1hz(bb), "market_cf": _market_cf(tr, bars, tsl),
        })
    grp: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in rows: grp[(r["class"], r["arm"], r["tier"], r["symbol"])].append(r)
    pe_tr = sum(1 for t in ds["trades"] if t.get("exit_reason") == "PruneEmergency")
    return {
        "join_integrity_tid02": {"prune_action_emergency_count": len(pa_em), "trades_prune_emergency_count": pe_tr, "matched_trades": len(pa_em) - unm, "unmatched_events": unm, "unknown_emergency_actions": unk, "exact_1to1_match": len(pa_em) == pe_tr and unm == 0},
        "h43_09_e2_formula": H43_09_FORMULA, "L2A": _agg_em([r for r in rows if r["class"] == "L2A"]), "L2B": _agg_em([r for r in rows if r["class"] == "L2B"]), "combined": _agg_em(rows),
        "by_class_arm_tier_symbol": [
            {"class": k[0], "arm": k[1], "tier": k[2], "symbol": k[3], "count": len(v), "e0_e8": (s0 := sum(x["e0_e8"] for x in v)), "e1_e8": (s1 := sum(x["e1_e8"] for x in v)), "e2_e8": (s2 := sum(x["e2_e8"] for x in v)),
             "e0_usd": _usd(s0), "e1_usd": _usd(s1), "e2_usd": _usd(s2), "max_clip_to_l5_ratio": round_clean(max(x["clip_to_l5_ratio"] for x in v), 5), "breaches_gt_20pct": sum(int(x["breach_gt_20pct"]) for x in v), "breaches_gt_100pct": sum(int(x["breach_gt_100pct"]) for x in v)}
            for k, v in sorted(grp.items())
        ],
        "itemized_events": rows,
    }, rows


def _sec2_paired_experiment(ds: dict[str, Any], l2a_rows: list[dict[str, Any]]) -> dict[str, Any]:
    dis: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for t in ds["trades"]:
        if (arm := str(t.get("arm") or "")) in L2_DISABLED_ARMS:
            er = str(t.get("exit_reason") or "")
            oc = "LIQ" if er == "IsolatedLiquidation" else ("TP" if ("TakeProfit" in er or er == "BreakevenDecay") else "OTHER")
            ets = safe_int(t.get("first_fill_ts_ns")) or safe_int(t.get("order_sent_ts_ns")) or safe_int(t.get("signal_ts_ns"))
            dis[(ARM_FAMILY.get(arm, ""), str(t.get("symbol") or ""), str(t.get("side") or ""), str(t.get("tier") or ""))].append({"arm": arm, "tier": str(t.get("tier") or ""), "trade_id": safe_int(t.get("trade_id")), "entry_ts_ns": ets, "close_ts_ns": safe_int(t.get("close_ts_ns")), "net_e8": safe_int(t.get("net_e8")), "outcome": oc, "is_open": False})
    for o in ds["open_positions"]:
        if (arm := str(o.get("arm") or "")) in L2_DISABLED_ARMS:
            mtm = safe_int(o.get("upnl_e8")) - safe_int(o.get("open_fee_e8")) - safe_int(o.get("open_fund_e8"))
            dis[(ARM_FAMILY.get(arm, ""), str(o.get("symbol") or ""), str(o.get("side") or ""), str(o.get("tier") or ""))].append({"arm": arm, "tier": str(o.get("tier") or ""), "trade_id": safe_int(o.get("trade_id")), "entry_ts_ns": safe_int(o.get("entry_ts_ns")), "close_ts_ns": 0, "net_e8": mtm, "outcome": "OPEN_LS01", "is_open": True})
    waves, w_out, all_dt, acc = _cluster_waves([r for r in l2a_rows if r["arm"] in L2_ENABLED_ARMS], "entry_ts_ns"), {}, [], [0] * 7
    for wn, cl in waves:
        wdt, utw, wp1, wp2, wtw, wpd = [], {}, 0, 0, 0, 0
        for r in cl:
            best: dict[str, tuple[int, dict[str, Any]]] = {}
            for c in dis.get((r["family"], r["symbol"], r["side"], r["tier"])) or ():
                if (c["is_open"] or c["close_ts_ns"] > r["entry_ts_ns"]) and (dt := abs(c["entry_ts_ns"] - r["entry_ts_ns"])) <= TWIN_NS and (c["arm"] not in best or dt < best[c["arm"]][0]):
                    best[c["arm"]] = (dt, c)
            if best:
                wpd += 1; wp1 += r["e1_e8"]; wp2 += r["e2_e8"]; wtw += int(round(sum(x[1]["net_e8"] for x in best.values()) / len(best)))
                for dt, c in best.values(): wdt.append(dt / 1_000_000_000.0); utw[(c["arm"], c["tier"], c["trade_id"])] = c
        ae1, ae2, cf = sum(r["e1_e8"] for r in cl), sum(r["e2_e8"] for r in cl), sum(r["market_cf"]["cf_net_e8"] for r in cl)
        all_dt.extend(wdt); tv = list(utw.values())
        for j, v in enumerate((wp1, wp2, wtw, ae1, ae2, cf, wpd)): acc[j] += v
        w_out[wn] = {
            "symbol": cl[0]["symbol"], "side": cl[0]["side"], "entry_range_iso": [ns_to_iso(min(r["entry_ts_ns"] for r in cl)), ns_to_iso(max(r["entry_ts_ns"] for r in cl))], "close_range_iso": [ns_to_iso(min(r["close_ts_ns"] for r in cl)), ns_to_iso(max(r["close_ts_ns"] for r in cl))],
            "l2a_events": len(cl), "l2a_paired_events": wpd, "l2a_unpaired_events": len(cl) - wpd, "unique_twins_matched": len(tv), "median_entry_delta_s": quantile(wdt, 0.5, 3),
            "twins_liquidated": sum(int(t["outcome"] == "LIQ") for t in tv), "twins_open_survivors_ls01": sum(int(t["outcome"] == "OPEN_LS01") for t in tv), "twins_closed_tp": sum(int(t["outcome"] == "TP") for t in tv), "twins_other_close": sum(int(t["outcome"] == "OTHER") for t in tv),
            "paired_l2a_e1_usd": _usd(wp1), "paired_l2a_e2_usd": _usd(wp2), "twin_mean_net_mtm_usd": _usd(int(round(wtw / wpd))) if wpd else None,
            "l2a_vs_twins_saved_e1_e8": (wp1 - wtw) if wpd else None, "l2a_vs_twins_saved_e1_usd": _usd(wp1 - wtw) if wpd else None, "l2a_vs_twins_saved_e2_e8": (wp2 - wtw) if wpd else None, "l2a_vs_twins_saved_e2_usd": _usd(wp2 - wtw) if wpd else None,
            "all_l2a_e1_usd": _usd(ae1), "all_l2a_e2_usd": _usd(ae2), "market_cf_net_e8": cf, "market_cf_net_usd": _usd(cf), "market_cf_outcomes": {k: sum(int(r["market_cf"]["outcome"] == k) for r in cl) for k in ("LIQUIDATED", "HIT_TP", "OPEN_EOF_MTM")},
            "l2a_vs_market_cf_saved_e1_e8": ae1 - cf, "l2a_vs_market_cf_saved_e1_usd": _usd(ae1 - cf), "l2a_vs_market_cf_saved_e2_e8": ae2 - cf, "l2a_vs_market_cf_saved_e2_usd": _usd(ae2 - cf),
        }
    tp1, tp2, ttw, ta1, ta2, tcf, tpd = acc
    return {
        "matching_rule": "Same (family,symbol,side,tier), abs(entry_dt)<=3600s, causal overlap (is_open or close_ts>l2a_entry_ts), nearest twin per disabled arm across trades U open_positions (LS-01); open MTM=upnl_e8-open_fee_e8-open_fund_e8.",
        "waves_count": len(w_out), "by_wave": w_out,
        "totals_all_waves": {
            "l2a_events": sum(len(cl) for _, cl in waves), "l2a_paired_events": tpd, "median_entry_delta_s": quantile(all_dt, 0.5, 3),
            "paired_l2a_e1_usd": _usd(tp1), "paired_twin_baseline_sum_usd": _usd(ttw), "l2a_vs_twins_saved_e1_e8": tp1 - ttw, "l2a_vs_twins_saved_e1_usd": _usd(tp1 - ttw),
            "l2a_vs_twins_saved_e2_e8": tp2 - ttw, "l2a_vs_twins_saved_e2_usd": _usd(tp2 - ttw), "all_l2a_e1_e8": ta1, "all_l2a_e1_usd": _usd(ta1), "all_l2a_e2_usd": _usd(ta2),
            "market_cf_net_e8": tcf, "market_cf_net_usd": _usd(tcf), "l2a_vs_market_cf_saved_e1_e8": ta1 - tcf, "l2a_vs_market_cf_saved_e1_usd": _usd(ta1 - tcf),
            "l2a_vs_market_cf_saved_e2_e8": ta2 - tcf, "l2a_vs_market_cf_saved_e2_usd": _usd(ta2 - tcf),
        },
    }


def _sec3_universe_f08(ds: dict[str, Any], em: list[dict[str, Any]]) -> dict[str, Any]:
    liqs = [t for t in ds["trades"] if t.get("exit_reason") == "IsolatedLiquidation"]
    def _sl(er: list[dict[str, Any]], lq: list[dict[str, Any]]) -> dict[str, Any]:
        a, b = [r for r in er if r["class"] == "L2A"], [r for r in er if r["class"] == "L2B"]
        a1, a2, ac = sum(r["e1_e8"] for r in a), sum(r["e2_e8"] for r in a), sum(r["market_cf"]["cf_net_e8"] for r in a)
        b1, b2, bc = sum(r["e1_e8"] for r in b), sum(r["e2_e8"] for r in b), sum(r["market_cf"]["cf_net_e8"] for r in b)
        le, pe = sum(safe_int(t.get("net_e8")) for t in lq), a1 + b1
        return {
            "l2a_count": len(a), "l2a_e1_e8": a1, "l2a_e1_usd": _usd(a1), "l2a_e2_usd": _usd(a2), "l2a_cf_saved_e1_usd": _usd(a1 - ac), "l2b_count": len(b), "l2b_e1_e8": b1, "l2b_e1_usd": _usd(b1), "l2b_e2_usd": _usd(b2), "l2b_cf_saved_e1_usd": _usd(b1 - bc),
            "prune_emergency_count": len(er), "prune_emergency_e1_e8": pe, "prune_emergency_e1_usd": _usd(pe), "isolated_liq_count": len(lq), "isolated_liq_net_e8": le, "isolated_liq_net_usd": _usd(le), "total_tail_cost_e1_e8": pe + le, "total_tail_cost_e1_usd": _usd(pe + le), "combined_l2_vs_cf_saved_e1_e8": pe - (ac + bc), "combined_l2_vs_cf_saved_e1_usd": _usd(pe - (ac + bc)),
        }
    slices = {"Full": _sl(em, liqs), "Ex-STRK": _sl([r for r in em if r["symbol"] != "STRKUSDT"], [t for t in liqs if t.get("symbol") != "STRKUSDT"]), "Ex-THIN": _sl([r for r in em if r["symbol"] not in THIN_SYMBOLS], [t for t in liqs if t.get("symbol") not in THIN_SYMBOLS])}
    by_uni = {u: _sl([r for r in em if r["family"] == f], [t for t in liqs if t.get("family") == f]) for u, f in (("M3_11", "M3"), ("M5_HEAVY_17", "M5"), ("UNIVERSE_18", "M4"))}
    l2b = [r for r in em if r["class"] == "L2B"]
    b1, b2, bcf = sum(r["e1_e8"] for r in l2b), sum(r["e2_e8"] for r in l2b), sum(r["market_cf"]["cf_net_e8"] for r in l2b)
    by_s: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in l2b: by_s[r["symbol"]].append(r)
    b_liq, b_tp, b_amp = sum(int(r["market_cf"]["outcome"] == "LIQUIDATED") for r in l2b), sum(int(r["market_cf"]["outcome"] == "HIT_TP") for r in l2b), sum(int(r["market_cf"]["cf_net_e8"] > r["e1_e8"]) for r in l2b)
    full, ex_s = slices["Full"], slices["Ex-STRK"]
    return {
        "by_slice": slices, "by_arm_family_universe": by_uni,
        "l2b_chronic_counterfactual_eof": {
            "count": len(l2b), "e1_e8": b1, "e2_e8": b2, "cf_net_e8": bcf, "e1_usd": _usd(b1), "e2_usd": _usd(b2), "cf_net_usd": _usd(bcf), "saved_vs_cf_e1_e8": b1 - bcf, "saved_vs_cf_e1_usd": _usd(b1 - bcf), "saved_vs_cf_e2_e8": b2 - bcf, "saved_vs_cf_e2_usd": _usd(b2 - bcf), "cf_hit_liq": b_liq, "cf_hit_tp": b_tp, "cf_open_eof_mtm": len(l2b) - b_liq - b_tp, "amputated_recoveries_count": b_amp,
            "by_symbol": {s: {"count": len(v), "e1_usd": _usd(sum(x["e1_e8"] for x in v)), "cf_net_usd": _usd(sum(x["market_cf"]["cf_net_e8"] for x in v)), "saved_vs_cf_e1_usd": _usd(sum(x["e1_e8"] - x["market_cf"]["cf_net_e8"] for x in v)), "hit_liq": sum(int(x["market_cf"]["outcome"] == "LIQUIDATED") for x in v), "hit_tp": sum(int(x["market_cf"]["outcome"] == "HIT_TP") for x in v), "amputated_better_cf": sum(int(x["market_cf"]["cf_net_e8"] > x["e1_e8"]) for x in v)} for s, v in sorted(by_s.items())},
        },
        "verdicts": {
            "L2A_SURVIVAL_ON_TAIL_ONLY": "NO_L2A_EVENTS" if full["l2a_count"] == 0 else ("TAIL_ONLY_STRK_EXCLUSIVE_MIXED_REENTRY_DRAG" if ex_s["l2a_count"] == 0 else "MULTI_SYMBOL_L2A_ACTIVE"),
            "L2B_SCAR_LOCK_CHECK": "NO_L2B_EVENTS" if not l2b else ("FAIL_ZERO_LIQS_AVOIDED_NET_AMPUTATION" if (b_liq == 0 and (b1 - bcf) < 0) else ("MIXED_ZERO_LIQS_AVOIDED" if b_liq == 0 else "SAVED_AT_LEAST_ONE_LIQ")),
            "F08_STATUS": "F08_CONFIRMED_EX_STRK_BLIND_L2_HURTS_ZERO_LIQS" if (ex_s["isolated_liq_count"] == 0 and ex_s["combined_l2_vs_cf_saved_e1_e8"] < 0) else "F08_CHALLENGED_REVIEW_EX_STRK_METRICS",
        },
    }


def _open_proxy(op: dict[str, Any], bars: list[dict[str, Any]], ts: list[int]) -> tuple[float | None, float | None, float | None]:
    ets, epx, sign = safe_int(op.get("entry_ts_ns")), safe_int(op.get("entry_px_e8")), (1 if str(op.get("side") or "") == "Long" else -1)
    if not bars or ets <= 0 or epx <= 0:
        return None, None, None
    i0, s500, er5, sig15 = bisect.bisect_left(ts, ets), None, None, None
    for b in bars[i0:]:
        if (ap := safe_int(b.get("low_mid_e8" if sign > 0 else "high_mid_e8"))) > 0 and -sign * (ap - epx) / epx * 10_000.0 >= 500.0:
            s500 = max(0.0, (b["ts_ns"] - ets) / 1_000_000_000.0); break
    if i0 >= 5 and len(c5 := [safe_int(b.get("close_mid_e8")) for b in bars[i0 - 5:i0 + 1] if safe_int(b.get("close_mid_e8")) > 0]) >= 2 and (pt := sum(abs(c5[j] - c5[j - 1]) for j in range(1, len(c5)))) > 0:
        er5 = round_clean(abs(c5[-1] - c5[0]) / pt, 4)
    if i0 >= 15 and len(c15 := [safe_int(b.get("close_mid_e8")) for b in bars[i0 - 15:i0 + 1] if safe_int(b.get("close_mid_e8")) > 0]) >= 3:
        sig15 = round_clean(math.sqrt(sum(((c15[j] - c15[j - 1]) / c15[j - 1] * 10_000.0) ** 2 for j in range(1, len(c15)))), 4)
    return s500, er5, sig15


def _best_1d(items: list[tuple[float, int]]) -> dict[str, Any]:
    if not items or len({y for _, y in items}) < 2:
        return {"n": len(items), "accuracy": None, "true_positives": 0, "false_positives": 0, "threshold": None, "direction": None}
    best = (-1.0, 0, 0, 0.0, ">=")
    for thr in sorted({x for x, _ in items}):
        for d in (">=", "<="):
            tp = sum(int((x >= thr if d == ">=" else x <= thr) and y == 1) for x, y in items)
            fp = sum(int((x >= thr if d == ">=" else x <= thr) and y == 0) for x, y in items)
            tn = sum(int((not (x >= thr if d == ">=" else x <= thr)) and y == 0) for x, y in items)
            if (acc := (tp + tn) / len(items)) > best[0]: best = (acc, tp, fp, thr, d)
    return {"n": len(items), "accuracy": round_clean(best[0], 4), "true_positives": best[1], "false_positives": best[2], "threshold": round_clean(best[3], 4), "direction": best[4]}


def _sec4_blackbox(ds: dict[str, Any], m1_ts: dict[str, list[int]]) -> dict[str, Any]:
    bbs, tbk, obk, by_sym = ds["events_by_type"].get("flight_blackbox_60s") or [], ds["trades_by_key"], ds["open_pos_by_key"], ds["market_1m"].get("by_symbol") or {}
    by_pos: dict[tuple[str, str, int], list[dict[str, Any]]] = defaultdict(list)
    for b in bbs: by_pos[(str(b.get("arm") or ""), str(b.get("tier") or ""), safe_int(b.get("trade_id")))].append(b)
    pos_rows = []
    for k, evs in sorted(by_pos.items()):
        evs.sort(key=lambda e: (0 if e.get("trigger") == "near_liq_10pct" else 1, safe_int(e.get("ts_ns"))))
        b0, tr, op = evs[0], tbk.get(k), obk.get(k)
        sym, side, tns = str(b0.get("symbol") or ""), str(b0.get("side") or ""), safe_int(b0.get("ts_ns"))
        is_liq = any(e.get("trigger") == "isolated_liquidation" for e in evs) or (tr is not None and tr.get("exit_reason") == "IsolatedLiquidation")
        oc = "LIQUIDATED" if is_liq else ("PRUNED_L2A" if (tr is not None and tr.get("exit_reason") == "PruneEmergency") else ("SURVIVED" if (op is not None or tr is not None) else "UNKNOWN"))
        s1, bars, tsl = _bb_1hz(b0), by_sym.get(sym) or [], m1_ts.get(sym) or []
        s500, er5, sig15 = (opt_float(tr.get("sec_to_mae_500_bp")), opt_float(tr.get("entry_er_5m")), opt_float(tr.get("entry_sigma_15m_bps"))) if tr is not None else (_open_proxy(op, bars, tsl) if op is not None else (None, None, None))
        pos_rows.append({"arm": k[0], "tier": k[1], "trade_id": k[2], "symbol": sym, "side": side, "trigger_ts_ns": tns, "outcome": oc, "sec_to_mae_500_bp": round_clean(s500, 2) if s500 is not None else None, "fast_drop_500_15m": (s500 <= 900.0) if s500 is not None else None, "peak_sigma_60s_bps": s1["peak_sigma_60s_bps"], "peak_hawkes_rho": s1["peak_hawkes_rho"], "ofi_1m": s1["ofi_1m"], "d_oi_60m_pct": _oi_win(bars, tsl, tns)["d_oi_m60_to_trig_pct"], "entry_er_5m": er5, "entry_sigma_15m_bps": sig15})
    waves = []
    for wid, cl in _cluster_waves(pos_rows, "trigger_ts_ns"):
        w_oc = "LIQUIDATED" if any(x["outcome"] == "LIQUIDATED" for x in cl) else ("SURVIVED" if any(x["outcome"] == "SURVIVED" for x in cl) else "PRUNED_ONLY")
        fds = [x["fast_drop_500_15m"] for x in cl if x["fast_drop_500_15m"] is not None]
        waves.append({"wave_id": wid, "symbol": cl[0]["symbol"], "side": cl[0]["side"], "outcome": w_oc, "first_trigger_iso": ns_to_iso(cl[0]["trigger_ts_ns"]), "positions": len(cl), "liquidated_cnt": sum(int(x["outcome"] == "LIQUIDATED") for x in cl), "survived_cnt": sum(int(x["outcome"] == "SURVIVED") for x in cl), "pruned_l2a_cnt": sum(int(x["outcome"] == "PRUNED_L2A") for x in cl), "fast_drop_500_15m_rate": round_clean(sum(int(v) for v in fds) / len(fds), 4) if fds else None, "median_features": {f: quantile([x[f] for x in cl if x[f] is not None], 0.5, 4) for f in (*BB_F, "sec_to_mae_500_bp")}})
    unc = [r for r in pos_rows if r["outcome"] in ("LIQUIDATED", "SURVIVED")]
    fd = [(r["fast_drop_500_15m"], r["outcome"] == "LIQUIDATED") for r in unc if r["fast_drop_500_15m"] is not None]
    pos_sep = {"fast_drop_500_15m_rule": {"n": len(fd), "accuracy": round_clean(sum(int(p == y) for p, y in fd) / len(fd), 4) if fd else None, "true_positives": sum(int(p and y) for p, y in fd), "false_positives": sum(int(p and not y) for p, y in fd)}, **{f: _best_1d([(r[f], int(r["outcome"] == "LIQUIDATED")) for r in unc if r[f] is not None]) for f in BB_F}}
    w_unc, n_eff = [w for w in waves if w["outcome"] in ("LIQUIDATED", "SURVIVED")], len(waves)
    if n_eff >= 5 and len({w["outcome"] for w in w_unc}) >= 2:
        rng, wy, wx = random.Random(PERM_SEED), [int(w["outcome"] == "LIQUIDATED") for w in w_unc], [w["median_features"]["peak_sigma_60s_bps"] or 0.0 for w in w_unc]
        obs = _best_1d(list(zip(wx, wy)))["accuracy"] or 0.0
        nulls = [(_best_1d(list(zip(wx, rng.sample(wy, len(wy)))))["accuracy"] or 0.0) for _ in range(PERM_RUNS)]
        pval = round_clean((sum(int(a >= obs - 1e-12) for a in nulls) + 1) / (PERM_RUNS + 1), 4)
        ep = {"status": "EVALUATED_PERMUTATION_500X", "n_eff": n_eff, "n_eff_uncensored": len(w_unc), "permutation_runs": PERM_RUNS, "seed": PERM_SEED, "observed_wave_acc": obs, "p_value": pval, "null_p95_acc": quantile(nulls, 0.95, 4), "statistically_significant": pval < 0.05}
    else:
        ep = {"status": "UNDERPOWERED_N_EFF_LT_5", "n_eff": n_eff, "n_eff_uncensored": len(w_unc), "permutation_runs": 0, "seed": PERM_SEED, "statistically_significant": False, "epistemic_warning": f"n_eff={n_eff}<5 independent shock waves; in-sample separation across cloned arms/tiers MUST NOT be claimed statistically significant."}
    return {"total_blackbox_events": len(bbs), "unique_positions": len(pos_rows), "n_eff_physical_waves": n_eff, "outcome_counts_unique_positions": {k: sum(int(r["outcome"] == k) for r in pos_rows) for k in ("LIQUIDATED", "SURVIVED", "PRUNED_L2A", "UNKNOWN")}, "waves": waves, "in_sample_position_separation": pos_sep, "epistemic_validation": ep}


def run_mod_p2(dataset: dict[str, Any]) -> dict[str, Any]:
    """Execute Module P2: Tail-Risk & Emergency Pruning (L2A vs L2B) Audit."""
    m1_ts = {sym: [b["ts_ns"] for b in bars] for sym, bars in (dataset["market_1m"].get("by_symbol") or {}).items()}
    sec1, em_rows = _sec1_l2a_vs_l2b(dataset, m1_ts)
    return {
        "module": "mod_p2_prune_emergency", "l2a_vs_l2b_strict_audit": sec1,
        "paired_live_natural_experiment": _sec2_paired_experiment(dataset, [r for r in em_rows if r["class"] == "L2A"]),
        "universe_decomposition_and_scar_lock_f08": _sec3_universe_f08(dataset, em_rows),
        "flow_velocity_blackbox_discrimination": _sec4_blackbox(dataset, m1_ts),
    }
