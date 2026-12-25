"""Module E (Q5) — Right-Censoring-Free Zombies (BZ-01/BZ-02, TID-02, LS-01) & Fondo 1/5 R5."""

from __future__ import annotations

from bisect import bisect_left
import math
import random
from typing import Any

from . import E8, EIGHT_HOURS_NS, MANUAL_ARMS, MASTER_SEED, REF_ARMS, TIER_W0_USD, TIERS, VIP0_MAKER_BPS, VIP0_TAKER_BPS
from .loader_42h import opt_float, quantile, round_clean, safe_float, safe_int

ONE_HOUR_NS, FOUR_HOURS_NS, R5_N_PERM = 3_600_000_000_000, 14_400_000_000_000, 1000
TAU_GRID: tuple[float, ...] = (4.0, 2.0, 0.0, -2.0, -5.0)
COHORTS: tuple[str, ...] = ("<1h", "1-4h", "4-8h", "8-24h", ">=24h")
LS01_FIELDS: tuple[str, ...] = ("trade_id", "open_fund_e8", "open_fee_e8", "fill_ratio_bps", "mae_bps")
BANDS_DEF = ((">=+4", 4.0, 1e9), ("[+2,+4)", 2.0, 4.0), ("[0,+2)", 0.0, 2.0), ("[-2,0)", -2.0, 0.0), ("[-5,-2)", -5.0, -2.0), ("<-5", -1e9, -5.0))


def _pct(num: int, den: int) -> float:
    return round_clean(100.0 * num / den, 4) if den > 0 else 0.0

def _cohort(hs: float) -> str:
    return "<1h" if hs < 3600.0 else ("1-4h" if hs < 14400.0 else ("4-8h" if hs < 28800.0 else ("8-24h" if hs < 86400.0 else ">=24h")))

def _pearson(xs: list[float], ys: list[float]) -> float:
    if len(xs) < 2: return 0.0
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
    return round_clean(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den, 4) if den > 1e-12 else 0.0

def _bar_bbo_bps(bar: dict[str, Any], epx: int, is_l: bool, mode: int = 1) -> float:
    key = "close_mid_e8" if mode == 0 else (("high_mid_e8" if is_l else "low_mid_e8") if mode > 0 else ("low_mid_e8" if is_l else "high_mid_e8"))
    mid = safe_int(bar.get(key))
    if epx <= 0 or mid <= 0: return 0.0
    sp = max(0.0, safe_float(bar.get("spread_bps")))
    px = mid * (1.0 - 0.5 * sp / 10000.0) if is_l else mid * (1.0 + 0.5 * sp / 10000.0)
    return ((px - epx) if is_l else (epx - px)) * 10000.0 / epx


def _build_context(dataset: dict[str, Any]) -> dict[str, Any]:
    by_sym = dataset["market_1m"]["by_symbol"]
    sym_ts = {s: [b["ts_ns"] for b in bars] for s, bars in by_sym.items()}
    p_cnt: dict[tuple[str, str, int], int] = {}; be_keys: set[tuple[str, str, int]] = set()
    for ev in dataset["events_by_type"].get("prune_action") or ():
        k = (str(ev.get("arm") or ""), str(ev.get("tier") or ""), safe_int(ev.get("trade_id")))
        p_cnt[k] = p_cnt.get(k, 0) + 1
        if str(ev.get("rule") or "") == "BreakevenDecay": be_keys.add(k)
    f_by_k: dict[tuple[str, str, int], list[tuple[int, int]]] = {}
    for ev in dataset["events_by_type"].get("funding_settlement") or ():
        k = (str(ev.get("arm") or ""), str(ev.get("tier") or ""), safe_int(ev.get("trade_id")))
        f_by_k.setdefault(k, []).append((safe_int(ev.get("ts_ns")), safe_int(ev.get("funding_cost_e8"))))
    for fl in f_by_k.values(): fl.sort(key=lambda x: x[0])
    s_cnt: dict[tuple[str, str, int], int] = {}
    for row in dataset.get("open_snaps") or (): s_cnt[(row[0], row[1], row[2])] = s_cnt.get((row[0], row[1], row[2]), 0) + 1
    snap_map = {(str(s.get("arm") or ""), str(s.get("tier") or "")): s for s in (dataset["latest_state"].get("snapshots") or ())}
    eof_ts = max(safe_int(dataset["meta"].get("ts_ns")), safe_int(dataset["meta"].get("last_ts_ns")))

    def _mk(rec: dict[str, Any], is_op: bool) -> dict[str, Any]:
        arm, tier, tid = str(rec.get("arm") or ""), str(rec.get("tier") or ""), safe_int(rec.get("trade_id"))
        k, epx, qty = (arm, tier, tid), safe_int(rec.get("entry_px_e8")), safe_int(rec.get("qty_e8"))
        if not is_op:
            fin_u, fu, upnl_u = safe_int(rec.get("fee_in_e8")) / E8, safe_int(rec.get("funding_e8")) / E8, 0.0
            ag, an, ets, end_ts, hs = safe_int(rec.get("gross_e8")) / E8, safe_int(rec.get("net_e8")) / E8, safe_int(rec.get("first_fill_ts_ns")), safe_int(rec.get("close_ts_ns")), safe_int(rec.get("hold_ns")) / 1e9
            fr_bps, vet = int(round(safe_float(rec.get("fill_ratio")) * 10000.0)), safe_int(rec.get("vetoes_caused_while_open"))
        else:
            upnl_u, fin_u, fu = safe_int(rec.get("upnl_e8")) / E8, safe_int(rec.get("open_fee_e8")) / E8, safe_int(rec.get("open_fund_e8")) / E8
            ag = upnl_u + (safe_int(rec.get("mark_px_e8"), epx) * qty / (E8 * E8)) * (VIP0_TAKER_BPS / 10000.0)
            an, ets, end_ts, hs, fr_bps, vet = upnl_u - fin_u - fu, safe_int(rec.get("entry_ts_ns")), eof_ts, safe_float(rec.get("hold_secs")), safe_int(rec.get("fill_ratio_bps")), 0
        return {
            "k": k, "is_op": is_op, "arm": arm, "tier": tier, "tid": tid, "sym": str(rec.get("symbol") or ""),
            "is_l": str(rec.get("side") or "") == "Long", "epx": epx, "qty": qty, "not_u": (epx * qty) / (E8 * E8),
            "entry_ts": ets, "end_ts": end_ts, "hold_s": hs, "fin_u": fin_u, "act_gross_u": ag, "act_net_u": an, "upnl_u": upnl_u,
            "fund_u": fu, "fr_bps": fr_bps, "mae_bps": safe_float(rec.get("mae_bps")), "vetoes": vet,
            "prune_rule": "" if is_op else str(rec.get("prune_rule") or ""), "exit_reason": "" if is_op else str(rec.get("exit_reason") or ""),
            "emp_bbo": None if is_op else opt_float(rec.get("best_bbo_after_8h_bps")), "nm_cnt": 0 if is_op else safe_int(rec.get("be_near_miss_cnt")),
            "funds": f_by_k.get(k, []), "snaps": s_cnt.get(k, 0), "prunes": p_cnt.get(k, 0), "in_be": k in be_keys,
        }

    positions = [_mk(t, False) for t in dataset["trades"]] + [_mk(o, True) for o in dataset["open_positions"]]
    ls01_ok = sum(1 for o in dataset["open_positions"] if all(o.get(f) is not None for f in LS01_FIELDS) and safe_int(o.get("trade_id")) > 0)
    return {"by_sym": by_sym, "sym_ts": sym_ts, "be_keys": be_keys, "s_cnt": s_cnt, "snap_map": snap_map, "eof_ts": eof_ts, "positions": positions, "ls01_ok": ls01_ok}


def _unified_population_audit(dataset: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    tbk, obk = dataset["trades_by_key"], dataset["open_pos_by_key"]
    coh = {c: [0, 0, 0.0, 0.0, 0.0, 0, 0, 0] for c in COHORTS}
    sym_f: dict[str, list[Any]] = {}
    cl_fn = cl_bl = op_fn = op_bl = ge8_fn = ge8_bl = op_l1_u = op_l1_n = op_l1_f = 0.0
    be_cl_n, be_cl_h, be_cl_m, be_cl_f, op_l1_h, op_l1_m = [], [], [], [], [], []
    be_cl_er: dict[str, int] = {}
    be_ev_cl = be_ev_tp = op_be_ev = op_l1_cr = 0
    for p in ctx["positions"]:
        d, fu, bu, ge8 = coh[_cohort(p["hold_s"])], p["fund_u"], max(0.0, p["fund_u"]), p["hold_s"] >= 28800.0
        d[5] += p["snaps"]; d[6] += p["prunes"]; d[7] += len(p["funds"])
        sf = sym_f.setdefault(p["sym"], [0, 0.0, 0.0, 0.0, 0, 0])
        sf[0] += len(p["funds"]); sf[1] += fu; sf[2] += bu; sf[3] += bu if ge8 else 0.0
        if ge8: ge8_fn += fu; ge8_bl += bu
        if not p["is_op"]:
            d[0] += 1; d[2] += p["act_net_u"]; cl_fn += fu; cl_bl += bu; sf[4] += int(fu != 0.0)
            if p["in_be"]: be_ev_cl += 1; be_ev_tp += int(p["prune_rule"] == "BreakevenDecay")
            if p["prune_rule"] == "BreakevenDecay":
                be_cl_n.append(p["act_net_u"]); be_cl_h.append(p["hold_s"] / 3600.0); be_cl_m.append(p["mae_bps"]); be_cl_f.append(fu)
                be_cl_er[p["exit_reason"]] = be_cl_er.get(p["exit_reason"], 0) + 1
        else:
            d[1] += 1; d[3] += p["upnl_u"]; d[4] += p["act_net_u"]; op_fn += fu; op_bl += bu; sf[5] += int(fu != 0.0)
            is_l1 = ge8 and p["mae_bps"] > 120.0; op_be_ev += int(p["in_be"]); op_l1_cr += int(is_l1)
            if p["in_be"] or is_l1:
                op_l1_u += p["upnl_u"]; op_l1_n += p["act_net_u"]; op_l1_f += fu; op_l1_h.append(p["hold_s"] / 3600.0); op_l1_m.append(p["mae_bps"])
    cohorts_out = {
        c: {"closed_cnt": d[0], "open_alive_cnt": d[1], "total_cnt": d[0] + d[1], "open_share_pct": _pct(d[1], d[0] + d[1]),
            "closed_net_usd": round_clean(d[2], 4), "open_upnl_usd": round_clean(d[3], 4), "open_net_mtm_usd": round_clean(d[4], 4),
            "unified_net_mtm_usd": round_clean(d[2] + d[4], 4), "closed_only_mean_usd": round_clean(d[2] / d[0], 4) if d[0] else 0.0,
            "unified_mean_usd": round_clean((d[2] + d[4]) / (d[0] + d[1]), 4) if (d[0] + d[1]) else 0.0,
            "censoring_bias_usd": round_clean(-d[4], 4), "snaps_15m_rows": d[5], "prune_events": d[6], "funding_events": d[7]}
        for c, d in coh.items()
    }
    p_ev, f_ev, s_cnt = dataset["events_by_type"].get("prune_action") or (), dataset["events_by_type"].get("funding_settlement") or (), ctx["s_cnt"]
    jc = lambda rows: (sum(1 for e in rows if (str(e.get("arm") or ""), str(e.get("tier") or ""), safe_int(e.get("trade_id"))) in tbk),
                       sum(1 for e in rows if (str(e.get("arm") or ""), str(e.get("tier") or ""), safe_int(e.get("trade_id"))) in obk))
    p_cl, p_op = jc(p_ev); f_cl, f_op = jc(f_ev); sn_cl, sn_op = sum(1 for k in s_cnt if k in tbk), sum(1 for k in s_cnt if k in obk)
    c8, c24 = cohorts_out["8-24h"], cohorts_out[">=24h"]
    ge8_cl_n, ge8_op_n, ge8_cl_u, ge8_op_u = c8["closed_cnt"] + c24["closed_cnt"], c8["open_alive_cnt"] + c24["open_alive_cnt"], c8["closed_net_usd"] + c24["closed_net_usd"], c8["open_net_mtm_usd"] + c24["open_net_mtm_usd"]
    tot_cl_u, tot_op_u, tot_bl, nbc, nbo = sum(v["closed_net_usd"] for v in cohorts_out.values()), sum(v["open_net_mtm_usd"] for v in cohorts_out.values()), cl_bl + op_bl, len(be_cl_n), len(op_l1_h)
    return {
        "join_audit": {
            "closed_trades": len(dataset["trades"]), "open_alive": len(dataset["open_positions"]), "unified_total": len(ctx["positions"]),
            "ls01_open_fields_complete": ctx["ls01_ok"], "ls01_cov_pct": _pct(ctx["ls01_ok"], len(dataset["open_positions"])),
            "prune_action": {"total": len(p_ev), "closed": p_cl, "open": p_op, "unmatched": len(p_ev) - p_cl - p_op},
            "funding_settlement": {"total": len(f_ev), "closed": f_cl, "open": f_op, "unmatched": len(f_ev) - f_cl - f_op},
            "open_snap_15m": {"rows": len(dataset.get("open_snaps") or ()), "unique_keys": len(s_cnt), "closed": sn_cl, "open": sn_op, "unmatched": len(s_cnt) - sn_cl - sn_op}},
        "cohorts": cohorts_out,
        "right_censoring_proof": {
            "all_closed_net_usd": round_clean(tot_cl_u, 4), "all_open_net_mtm_usd": round_clean(tot_op_u, 4), "all_unified_net_mtm_usd": round_clean(tot_cl_u + tot_op_u, 4),
            "ge8h_closed_cnt": ge8_cl_n, "ge8h_open_alive_cnt": ge8_op_n, "ge8h_open_share_pct": _pct(ge8_op_n, ge8_cl_n + ge8_op_n),
            "ge8h_closed_only_net_usd": round_clean(ge8_cl_u, 4), "ge8h_hidden_open_net_mtm_usd": round_clean(ge8_op_u, 4), "ge8h_unified_net_mtm_usd": round_clean(ge8_cl_u + ge8_op_u, 4)},
        "tid02_funding_audit": {
            "total_settlements": len(f_ev), "positive_bleed_settlements": sum(1 for e in f_ev if safe_int(e.get("funding_cost_e8")) > 0),
            "negative_rebate_settlements": sum(1 for e in f_ev if safe_int(e.get("funding_cost_e8")) < 0),
            "closed_funding_net_usd": round_clean(cl_fn, 4), "open_funding_net_usd": round_clean(op_fn, 4), "total_funding_net_usd": round_clean(cl_fn + op_fn, 4),
            "event_stream_funding_net_usd": round_clean(sum(safe_int(e.get("funding_cost_e8")) for e in f_ev) / E8, 4),
            "closed_gross_bleed_usd": round_clean(cl_bl, 4), "open_gross_bleed_usd": round_clean(op_bl, 4), "total_gross_bleed_usd": round_clean(tot_bl, 4),
            "ge8h_funding_net_usd": round_clean(ge8_fn, 4), "ge8h_gross_bleed_usd": round_clean(ge8_bl, 4),
            "ge8h_share_of_total_bleed_pct": round_clean(100.0 * ge8_bl / tot_bl, 2) if tot_bl > 0 else 0.0,
            "top_bleeding_symbols": [{"symbol": s, "settlements": v[0], "net_funding_cost_usd": round_clean(v[1], 4), "gross_bleed_usd": round_clean(v[2], 4),
                                      "ge8h_bleed_usd": round_clean(v[3], 4), "closed_pos_funded": v[4], "open_pos_funded": v[5]}
                                     for s, v in sorted(sym_f.items(), key=lambda kv: kv[1][2], reverse=True)[:10]]},
        "breakeven_decay_outcomes": {
            "total_be_activation_positions": len(ctx["be_keys"]), "closed_after_be_activation": be_ev_cl, "closed_via_be_tp": be_ev_tp,
            "still_trapped_open_after_be": op_be_ev, "be_still_trapped_share_pct": _pct(op_be_ev, len(ctx["be_keys"])),
            "closed_breakeven_decay": {"count": nbc, "win_rate_pct": _pct(sum(1 for x in be_cl_n if x > 0), nbc), "total_net_usd": round_clean(sum(be_cl_n), 4),
                                       "mean_net_usd": round_clean(sum(be_cl_n) / nbc, 4) if nbc else 0.0, "median_hold_h": quantile(be_cl_h, 0.5, 3),
                                       "p90_hold_h": quantile(be_cl_h, 0.9, 3), "mean_mae_bps": round_clean(sum(be_cl_m) / nbc, 2) if nbc else 0.0,
                                       "mean_funding_usd": round_clean(sum(be_cl_f) / nbc, 4) if nbc else 0.0, "exit_reasons": be_cl_er},
            "open_active_level1": {"count": nbo, "with_be_prune_event": op_be_ev, "meeting_l1_criteria": op_l1_cr, "total_open_upnl_usd": round_clean(op_l1_u, 4),
                                   "total_open_net_mtm_usd": round_clean(op_l1_n, 4), "total_open_fund_usd": round_clean(op_l1_f, 4),
                                   "mean_hold_h": round_clean(sum(op_l1_h) / nbo, 2) if nbo else 0.0, "mean_mae_bps": round_clean(sum(op_l1_m) / nbo, 2) if nbo else 0.0}},
    }


def _bz02_counterfactual(dataset: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    by_sym, sym_ts, snap_map = ctx["by_sym"], ctx["sym_ts"], ctx["snap_map"]
    pos_8h = [p for p in ctx["positions"] if p["hold_s"] >= 28800.0 and p["epx"] > 0 and p["qty"] > 0]
    cl_8h = [p for p in pos_8h if not p["is_op"]]
    emp_bbo, nm_vals = [p["emp_bbo"] for p in cl_8h if p["emp_bbo"] is not None], [float(p["nm_cnt"]) for p in cl_8h]
    uptime_h, slot_v = max(safe_float(dataset["meta"].get("uptime_h"), 1.0), 1e-3), dataset.get("slot_veto_counts") or {}
    xv_e, xv_p, xv_d, op_best = [], [], [], []
    acc = {t: [0, 0, 0.0, 0.0, 0, 0.0, 0.0, 0.0, 0] for t in TAU_GRID}
    n_ports = max(len({(p["arm"], p["tier"]) for p in pos_8h}), 1)
    for p in pos_8h:
        bars, ts_arr = by_sym.get(p["sym"], ()), sym_ts.get(p["sym"], ())
        t0, t1, not_u, not_e8 = p["entry_ts"] + EIGHT_HOURS_NS, p["end_ts"], p["not_u"], p["not_u"] * E8
        hits: dict[float, tuple[int, float, int]] = {}
        best_p: float | None = None
        for j in range(bisect_left(ts_arr, t0), len(bars)):
            b, bts = bars[j], bars[j]["ts_ns"]
            if bts > t1: break
            ret = _bar_bbo_bps(b, p["epx"], p["is_l"], mode=1)
            best_p = ret if best_p is None or ret > best_p else best_p
            if len(hits) < len(TAU_GRID):
                cf_e8 = sum(fc for f_ts, fc in p["funds"] if f_ts <= bts)
                fsh = max(0.0, cf_e8 * 10000.0 / not_e8) if not_e8 > 0 else 0.0
                for tau in TAU_GRID:
                    if tau not in hits and ret >= tau + fsh: hits[tau] = (bts, tau + fsh, cf_e8)
        if p["is_op"] and best_p is not None: op_best.append(best_p)
        elif not p["is_op"] and p["emp_bbo"] is not None and best_p is not None:
            xv_e.append(p["emp_bbo"]); xv_p.append(best_p); xv_d.append(best_p - p["emp_bbo"])
        vr = (p["vetoes"] / max(p["hold_s"] / 3600.0, 1e-3)) if not p["is_op"] else (
            safe_int(slot_v.get((p["arm"], p["tier"]))) / (uptime_h * max(1, safe_int((snap_map.get((p["arm"], p["tier"])) or {}).get("active_slots"), 1))))
        act_tp4 = (not p["is_op"]) and ((p["exit_reason"] == "TakeProfitSv" and p["act_net_u"] > 0) or (p["emp_bbo"] is not None and p["emp_bbo"] >= 4.0))
        hit_p4 = 4.0 in hits
        for tau, (hts, req_bps, cf_e8) in hits.items():
            a, fh = acc[tau], max(0.0, (t1 - hts) / 3.6e12)
            a[8] += 1; a[0 if p["is_op"] else 1] += 1; a[2] += fh; a[3] += fh * vr; a[4] += int(tau < 4.0 and (act_tp4 or hit_p4))
            cf_g, ex_u = not_u * (req_bps / 10000.0), not_u * max(0.01, 1.0 + (1.0 if p["is_l"] else -1.0) * req_bps / 10000.0)
            cf_e1 = cf_g - p["fin_u"] - ex_u * (VIP0_MAKER_BPS / 10000.0) - (cf_e8 / E8)
            a[5] += cf_g - p["act_gross_u"]; a[6] += cf_e1 - p["act_net_u"]; a[7] += (cf_e1 - not_u * (2.0 / 10000.0)) - p["act_net_u"]
    base, grid = acc[4.0], {}
    for tau in TAU_GRID:
        a = acc[tau]
        de0, de1, de2, fcr = a[5] - base[5], a[6] - base[6], a[7] - base[7], _pct(a[4], a[8])
        verd = "BASELINE_V431" if tau == 4.0 else ("CANDIDATE_STAGE2" if de1 > 0.0 and de2 > 0.0 and fcr < 30.0 else "SCAR_LOCK_F12_F15")
        grid[f"{tau:+.1f}bp"] = {
            "tau_bps": tau, "total_hits": a[8], "open_zombies_rescued_cnt": a[0], "delta_open_rescued_vs_p4": a[0] - base[0],
            "closed_zombies_earlier_exit_cnt": a[1], "slot_hours_freed_total": round_clean(a[2], 2), "delta_slot_hours_vs_p4": round_clean(a[2] - base[2], 2),
            "bc01_vetoes_saved_est": round_clean(a[3], 1), "false_cuts_on_eventual_tp4_cnt": a[4], "false_cut_rate_pct": fcr,
            "vs_actual_e0_usd": round_clean(a[5], 4), "vs_actual_e1_usd": round_clean(a[6], 4), "vs_actual_e2_usd": round_clean(a[7], 4),
            "delta_ev_e0_usd": round_clean(de0, 4), "delta_ev_e1_usd": round_clean(de1, 4), "delta_ev_e2_usd": round_clean(de2, 4),
            "per_portfolio_mean_delta_e1_usd": round_clean(de1 / 64.0, 4), "per_active_portfolio_mean_delta_e1_usd": round_clean(de1 / n_ports, 4), "verdict": verd}
    return {
        "empirical_closed_ge8h": {
            "n_closed_ge8h": len(cl_8h), "n_open_ge8h": len(pos_8h) - len(cl_8h), "n_with_best_bbo_8h": len(emp_bbo),
            "open_ge8h_max_proxy_bbo_bps": round_clean(max(op_best), 2) if op_best else None, "open_ge8h_p50_proxy_bbo_bps": quantile(op_best, 0.50, 2),
            "best_bbo_after_8h_bps": {
                "min": round_clean(min(emp_bbo), 2) if emp_bbo else None, "p10": quantile(emp_bbo, 0.10, 2), "p25": quantile(emp_bbo, 0.25, 2),
                "p50": quantile(emp_bbo, 0.50, 2), "p75": quantile(emp_bbo, 0.75, 2), "p90": quantile(emp_bbo, 0.90, 2),
                "max": round_clean(max(emp_bbo), 2) if emp_bbo else None, "mean": round_clean(sum(emp_bbo) / len(emp_bbo), 2) if emp_bbo else None,
                "bands": {lbl: {"cnt": (c := sum(1 for v in emp_bbo if lo <= v < hi)), "pct": _pct(c, len(emp_bbo))} for lbl, lo, hi in BANDS_DEF}},
            "be_near_miss_cnt": {
                "total": int(sum(nm_vals)), "trades_with_near_miss": sum(1 for x in nm_vals if x > 0),
                "share_with_near_miss_pct": _pct(sum(1 for x in nm_vals if x > 0), len(nm_vals)),
                "mean": round_clean(sum(nm_vals) / len(nm_vals), 3) if nm_vals else 0.0,
                "p50": quantile(nm_vals, 0.50, 2), "p90": quantile(nm_vals, 0.90, 2), "max": int(max(nm_vals)) if nm_vals else 0}},
        "proxy_cross_validation": {
            "n_compared": len(xv_e), "coverage_pct": _pct(len(xv_e), len(emp_bbo)), "pearson_r": _pearson(xv_e, xv_p),
            "p10_diff_bps": quantile(xv_d, 0.10, 2), "median_diff_bps": quantile(xv_d, 0.50, 2), "p90_diff_bps": quantile(xv_d, 0.90, 2)},
        "counterfactual_grid": grid,
    }


def _eval_r5_close(p: dict[str, Any], trig_ts: int, ctx: dict[str, Any]) -> tuple[float, float, float, float, bool] | None:
    bars, ts_arr = ctx["by_sym"].get(p["sym"], ()), ctx["sym_ts"].get(p["sym"], ())
    if not bars: return None
    j = min(bisect_left(ts_arr, trig_ts), len(bars) - 1)
    b, not_u = bars[j], p["not_u"]
    ret_bps = _bar_bbo_bps(b, p["epx"], p["is_l"], mode=0)
    ex_u = not_u * max(0.01, 1.0 + (1.0 if p["is_l"] else -1.0) * ret_bps / 10000.0)
    gross_u, tfee_u = not_u * (ret_bps / 10000.0), ex_u * (VIP0_TAKER_BPS / 10000.0)
    cf_e1 = gross_u - p["fin_u"] - tfee_u - (sum(fc for f_ts, fc in p["funds"] if f_ts <= trig_ts) / E8)
    opp_l5 = safe_int(b.get("min_bid_l5_e8" if p["is_l"] else "min_ask_l5_e8")) / E8
    slip_bps = min(50.0, max(2.0, 0.5 * max(0.0, safe_float(b.get("spread_max_1m_bps")) - safe_float(b.get("spread_bps"))) + ((20.0 * not_u / opp_l5) if opp_l5 > 0 else 10.0)))
    amp = (not p["is_op"] and p["act_net_u"] > 0.0) or any(_bar_bbo_bps(bars[m], p["epx"], p["is_l"], mode=1) >= 4.0 for m in range(j + 1, len(bars)) if bars[m]["ts_ns"] <= p["end_ts"])
    return max(0.0, -(gross_u - tfee_u)), gross_u - p["act_gross_u"], cf_e1 - p["act_net_u"], (cf_e1 - ex_u * (slip_bps / 10000.0)) - p["act_net_u"], amp

def _grinder_trigger(p: dict[str, Any], ctx: dict[str, Any]) -> int | None:
    if p["end_ts"] - p["entry_ts"] < FOUR_HOURS_NS or p["mae_bps"] < 300.0: return None
    bars, ts_arr, max_mae, best_after = ctx["by_sym"].get(p["sym"], ()), ctx["sym_ts"].get(p["sym"], ()), 0.0, -1e9
    for j in range(bisect_left(ts_arr, p["entry_ts"]), len(bars)):
        b, bts = bars[j], bars[j]["ts_ns"]
        if bts > p["end_ts"]: break
        mae_now, ret_hi = max(0.0, -_bar_bbo_bps(b, p["epx"], p["is_l"], mode=-1)), _bar_bbo_bps(b, p["epx"], p["is_l"], mode=1)
        max_mae, best_after = (mae_now, ret_hi) if mae_now > max_mae else (max_mae, max(best_after, ret_hi))
        if bts - p["entry_ts"] >= FOUR_HOURS_NS and max_mae >= 300.0 and (best_after + max_mae) < 50.0: return bts
    return None


def _run_r5_cohort(dataset: dict[str, Any], ctx: dict[str, Any], arms: frozenset[str], cap_arms: frozenset[str]) -> dict[str, Any]:
    snap_map, slot_v = ctx["snap_map"], dataset.get("slot_veto_counts") or {}
    pool = [p for p in ctx["positions"] if p["arm"] in arms and p["epx"] > 0 and p["qty"] > 0]
    f15_deps, f15_caps = {}, {}
    for arm in sorted(arms):
        for tier in TIERS:
            wc, deps, cum = 0, [], 0.0
            cap = safe_int((snap_map.get((arm, tier)) or {}).get("manual_reserve_e8")) / E8 if arm in cap_arms else 1e18
            for p in sorted((x for x in pool if not x["is_op"] and x["arm"] == arm and x["tier"] == tier), key=lambda x: (x["end_ts"], x["tid"])):
                if p["act_net_u"] > 0.0:
                    wc += 1
                    if wc % 5 == 0 and (add := min(p["act_net_u"], max(0.0, cap - cum))) > 0.0:
                        cum += add; deps.append((p["end_ts"], add))
            f15_deps[(arm, tier)], f15_caps[(arm, tier)] = deps, round_clean(cum, 4)
    accrued = lambda pt, ts: sum(a for d_ts, a in f15_deps.get(pt, ()) if d_ts <= ts)

    def _sim(name: str, min_age: int, cands: list[tuple[int, dict[str, Any]]]) -> dict[str, Any]:
        cands.sort(key=lambda x: (x[0], x[1]["arm"], x[1]["tier"], x[1]["tid"]))
        spent: dict[tuple[str, str], float] = {}
        exec_n = skip_n = amp_n = 0; f15_u = d0 = d1 = d2 = 0.0
        for tts, p in cands:
            if (ev := _eval_r5_close(p, tts, ctx)) is None: continue
            lu, e0, e1, e2, amp = ev; pt = (p["arm"], p["tier"])
            if lu <= max(0.0, accrued(pt, tts) - spent.get(pt, 0.0)) + 1e-12:
                spent[pt] = spent.get(pt, 0.0) + lu; f15_u += lu; exec_n += 1; d0 += e0; d1 += e1; d2 += e2; amp_n += int(amp)
            else: skip_n += 1
        pl_pool = [(tts, (p["arm"], p["tier"]), ev[0], ev[2]) for p in pool if p["end_ts"] - p["entry_ts"] >= min_age
                   for tts in (min(p["end_ts"], p["entry_ts"] + min_age),) if (ev := _eval_r5_close(p, tts, ctx)) is not None]
        ge, pl_d, p_pl = 0, [], 1.0
        if exec_n > 0 and pl_pool:
            rng, idxs = random.Random(MASTER_SEED + 500), list(range(len(pl_pool)))
            for _ in range(R5_N_PERM):
                rng.shuffle(idxs); ps: dict[tuple[str, str], float] = {}; pk, td = 0, 0.0
                for ii in idxs:
                    if pk >= exec_n: break
                    tts, pt, lu, e1 = pl_pool[ii]
                    if lu <= max(0.0, accrued(pt, tts) - ps.get(pt, 0.0)) + 1e-12:
                        ps[pt] = ps.get(pt, 0.0) + lu; td += e1; pk += 1
                pl_d.append(td); ge += int(td >= d1)
            p_pl = round_clean((1 + ge) / (R5_N_PERM + 1), 4)
        amp_r = _pct(amp_n, exec_n); gate = exec_n > 0 and d1 > 0.0 and p_pl < 0.05 and amp_r < 30.0
        return {
            "rule": name, "candidates_evaluated": len(cands), "closes_executed_f15_funded": exec_n, "skipped_insufficient_f15": skip_n,
            "f15_spent_usd": round_clean(f15_u, 4), "vl_touched_usd": 0.0, "delta_e_mtm_total_e0_usd": round_clean(d0, 4),
            "delta_e_mtm_total_e1_usd": round_clean(d1, 4), "delta_e_mtm_total_e2_usd": round_clean(d2, 4),
            "be_amputation_count": amp_n, "be_amputation_rate_pct": amp_r, "placebo_n_perm": R5_N_PERM, "placebo_pool_size": len(pl_pool),
            "placebo_mean_delta_e1_usd": round_clean(sum(pl_d) / len(pl_d), 4) if pl_d else 0.0,
            "p_placebo": p_pl, "gate_pass": gate, "verdict": "PASS_R5_GATE" if gate else "REJECT_R5_GATE"}

    ca, cb, cc = [], [], []
    for p in pool:
        dur, pt = p["end_ts"] - p["entry_ts"], (p["arm"], p["tier"])
        near_cap = safe_int((snap_map.get(pt) or {}).get("active_slots")) >= 4 or safe_int(slot_v.get(pt)) > 0
        if p["fr_bps"] <= 4000 and dur >= ONE_HOUR_NS and (p["vetoes"] >= 50 or (dur >= FOUR_HOURS_NS and near_cap)):
            ca.append((min(p["end_ts"], p["entry_ts"] + (ONE_HOUR_NS if p["vetoes"] >= 50 else FOUR_HOURS_NS)), p))
        pos_f = [f_ts for f_ts, fc in p["funds"] if fc > 0]
        if p["fund_u"] > 0.0 and dur >= EIGHT_HOURS_NS and pos_f and max(p["entry_ts"] + EIGHT_HOURS_NS, pos_f[0]) <= p["end_ts"]:
            cb.append((max(p["entry_ts"] + EIGHT_HOURS_NS, pos_f[0]), p))
        if (gt := _grinder_trigger(p, ctx)) is not None: cc.append((gt, p))
    return {
        "arms": sorted(arms), "f15_total_budget_usd": round_clean(sum(f15_caps.values()), 4),
        "f15_budget_by_portfolio_usd": {f"{a}:{t}": f15_caps[(a, t)] for a in sorted(arms) for t in TIERS},
        "tier_w0_total_usd": round_clean(len(arms) * sum(TIER_W0_USD.values()), 2), "vl_touched_usd": 0.0,
        "rules": {"R5_A_PARTIAL_BC01": _sim("R5_A_PARTIAL_BC01", ONE_HOUR_NS, ca),
                  "R5_B_FUNDING_BLEED": _sim("R5_B_FUNDING_BLEED", EIGHT_HOURS_NS, cb),
                  "R5_C_BZ01_GRINDER": _sim("R5_C_BZ01_GRINDER", FOUR_HOURS_NS, cc)}}


def run_mod_e(dataset: dict[str, Any]) -> dict[str, Any]:
    """Execute Q5: Zero-censoring zombies (BZ-01/BZ-02, TID-02, LS-01) & Fondo 1/5 R5."""
    ctx = _build_context(dataset)
    return {
        "unified_zombie_population_no_censoring": _unified_population_audit(dataset, ctx),
        "bz02_breakeven_decay_counterfactual": _bz02_counterfactual(dataset, ctx),
        "r5_fondo15_one_to_one_simulation": {
            "manual_arms_real": _run_r5_cohort(dataset, ctx, MANUAL_ARMS, MANUAL_ARMS),
            "ref_arms_shadow": _run_r5_cohort(dataset, ctx, REF_ARMS, frozenset()),
            "combined_manual_plus_ref": _run_r5_cohort(dataset, ctx, MANUAL_ARMS | REF_ARMS, MANUAL_ARMS)}}
