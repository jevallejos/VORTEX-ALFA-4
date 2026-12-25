"""Module B (Q2) — CycleFlushV2 Autopsy, TargetV3 Enigma & Stepper 20/40/25/50bp."""

from __future__ import annotations

import bisect
from collections import defaultdict
from typing import Any

from . import (
    ARM_FAMILY, ARM_ORDER, DEFAULT_T0_NS, E8, EXPECTED_STEPPER_TARGETS_BPS,
    TIERS, TIER_W0_USD, VIP0_MAKER_BPS, VIP0_TAKER_BPS,
)
from .loader_42h import ns_to_iso, round_clean as rc, safe_float, safe_int

V2_TO_REF = {"M3CycleV2": "M3Ref", "M5HeavyCycleV2": "M5HeavyRef", "M4FortressV3": "M4Ref"}
V3_PAIRS: tuple[tuple[str, str], ...] = (("M3TargetV3", "M3Ref"), ("M5HeavyTargetV3", "M5HeavyRef"))
FAMILY_PEERS = {
    "M3": ("M3Manual", "M3Ref", "M3CycleV2", "M3Target01", "M3TargetV3"),
    "M5": ("M5Manual", "M5HeavyRef", "M5HeavyCycleV2", "M5HeavyTarget01", "M5HeavyTargetV3"),
    "M4": ("M4Manual", "M4Ref", "M4FortressV3", "M4Target01", "M4TargetV3", "M4TargetV4"),
}
FLUSH_REASONS = frozenset({"CycleFlushV2", "CycleTargetFlush", "ManualCycleFlush"})
TP_REF_BPS, LIQ_STOP_BPS, NS_60S = 12.0, -1945.0, 60_000_000_000


def _usd(e8: Any) -> float: return safe_int(e8) / E8
def _open_net(op: dict[str, Any]) -> float: return (safe_int(op.get("upnl_e8")) - safe_int(op.get("open_fee_e8")) - safe_int(op.get("open_fund_e8"))) / E8


def _reg_pick(ser: list[tuple[Any, ...]], ts_ns: int, *, before: bool) -> tuple[Any, ...] | None:
    if not ser: return None
    if not before: return next((r for r in ser if r[1] >= ts_ns), ser[-1])
    best = None
    for r in ser:
        if r[1] < ts_ns: best = r
        else: break
    return best or ser[0]


def _l5_leg_friction(tr: dict[str, Any], open_cnt: int, m1: dict[str, list[dict[str, Any]]], m1_ts: dict[str, list[int]]) -> tuple[float, float]:
    """Return H43-09 (e1_extra_usd, e2_extra_usd) beyond Paper BBO 5.5bp."""
    sym, not_u = str(tr.get("symbol") or ""), max(0.0, _usd(tr.get("filled_notional_e8")))
    bars = m1.get(sym) or []
    if bars:
        b = bars[min(bisect.bisect_left(m1_ts[sym], safe_int(tr.get("close_ts_ns"))), len(bars) - 1)]
        l5_u = max(0.0, _usd(b["min_bid_l5_e8"] if tr.get("side") == "Long" else b["min_ask_l5_e8"]))
        sp = max(0.0, safe_float(b.get("spread_bps")))
    else:
        l5_u, sp = 0.0, max(0.0, safe_float(tr.get("exit_spread_byb_bps")))
    imp = (not_u / max(l5_u, 1.0)) if l5_u > 0.0 else min(not_u, 25.0)
    return not_u * (0.5 * sp + 2.0 * imp) / 1e4, not_u * (sp + 4.0 * imp * (1.0 + 0.15 * max(0, int(open_cnt) - 1))) / 1e4


def _cf_replay_leg(tr: dict[str, Any], bars: list[dict[str, Any]], ts_list: list[int], flush_ts_ns: int) -> dict[str, Any]:
    """Replay market_1m bars strictly post-flush using conservative half-spread BBO."""
    entry, exit_px = float(max(safe_int(tr.get("entry_px_e8")), 1)), float(max(safe_int(tr.get("exit_px_e8")), 1))
    is_long = str(tr.get("side") or "") == "Long"
    tp_own = v if (v := safe_float(tr.get("tp_target_bps"), TP_REF_BPS)) > 0.0 else TP_REF_BPS
    not_u, fin_u, fnd_u, act_u = max(0.0, _usd(tr.get("filled_notional_e8"))), _usd(tr.get("fee_in_e8")), _usd(tr.get("funding_e8")), _usd(tr.get("net_e8"))
    last_cl = ((exit_px / entry - 1.0) if is_long else (1.0 - exit_px / entry)) * 1e4
    hit_tp = hit_tp12 = hit_liq = False
    st = "mtm"
    for b in bars[bisect.bisect_right(ts_list, flush_ts_ns) if bars else 0:]:
        hsp = 0.5 * max(0.0, safe_float(b.get("spread_bps")))
        if is_long: best, worst, last_cl = (b["high_mid_e8"] / entry - 1.0) * 1e4 - hsp, (b["low_mid_e8"] / entry - 1.0) * 1e4 - hsp, (b["close_mid_e8"] / entry - 1.0) * 1e4 - hsp
        else: best, worst, last_cl = (1.0 - b["low_mid_e8"] / entry) * 1e4 - hsp, (1.0 - b["high_mid_e8"] / entry) * 1e4 - hsp, (1.0 - b["close_mid_e8"] / entry) * 1e4 - hsp
        hit_tp12 = hit_tp12 or (not hit_liq and best >= TP_REF_BPS)
        if st == "mtm":
            if worst <= LIQ_STOP_BPS: st, hit_liq = "liq", True
            elif best >= tp_own: st, hit_tp = "tp", True
    bps_net = (tp_own - VIP0_MAKER_BPS) if st == "tp" else ((LIQ_STOP_BPS if st == "liq" else last_cl) - VIP0_TAKER_BPS)
    cf_net = not_u * bps_net / 1e4 - fin_u - fnd_u
    return {"tp_target_bps": rc(tp_own, 3), "touched_tp_own": hit_tp, "touched_tp12": hit_tp12, "hit_liq": hit_liq,
            "cf_outcome": st, "actual_net_usd": rc(act_u), "cf_net_usd": rc(cf_net), "rebound_missed_usd": rc(cf_net - act_u)}


def _sym_window_pnl(
    trs: list[dict[str, Any]], ops: list[dict[str, Any]], lo_ns: int, hi_ns: int | None = None,
    *, strict_lo: bool = False, skip_cl: set[int] | None = None, skip_op: set[int] | None = None,
) -> dict[str, list[float]]:
    out: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    for t in trs:
        ct = safe_int(t.get("close_ts_ns"))
        if (ct > lo_ns if strict_lo else ct >= lo_ns) and (hi_ns is None or ct <= hi_ns) and (not skip_cl or safe_int(t.get("trade_id")) not in skip_cl):
            out[str(t.get("symbol") or "")][0] += _usd(t.get("net_e8"))
    if hi_ns is None:
        for op in ops:
            if not skip_op or safe_int(op.get("trade_id")) not in skip_op:
                out[str(op.get("symbol") or "")][1] += _open_net(op)
    return out


def _build_v2_autopsy(
    ds: dict[str, Any], tr_at: dict[tuple[str, str], list[dict[str, Any]]], op_at: dict[tuple[str, str], list[dict[str, Any]]],
    m1: dict[str, list[dict[str, Any]]], m1_ts: dict[str, list[int]],
) -> dict[str, Any]:
    """Autopsy all CycleFlushV2 post-24h flushes, spared babies, and paired Ref deltas."""
    v2_evs = sorted((c for c in (ds["events_by_type"].get("cycle_flush") or []) if str(c.get("variant") or "") == "V2"),
                    key=lambda c: (safe_int(c.get("ts_ns")), str(c.get("arm") or ""), str(c.get("tier") or "")))
    reg, rows, tot_sp_net, tot_post_ref, tot_eof_ref, tot_sp_tp, tot_sp_op = ds["regime_series"], [], 0.0, 0.0, 0.0, 0, 0
    for ev in v2_evs:
        arm, tier, ts, oc = str(ev.get("arm") or ""), str(ev.get("tier") or ""), safe_int(ev.get("ts_ns")), safe_int(ev.get("open_count_at_flush"))
        trs, ops = tr_at.get((arm, tier), []), op_at.get((arm, tier), [])
        fl_legs = [t for t in trs if str(t.get("exit_reason") or "") == "CycleFlushV2" and abs(safe_int(t.get("close_ts_ns")) - ts) <= NS_60S]
        l5p = [_l5_leg_friction(lg, max(oc, len(fl_legs)), m1, m1_ts) for lg in fl_legs]
        sp_cl = [{"trade_id": safe_int(t.get("trade_id")), "symbol": str(t.get("symbol") or ""), "side": str(t.get("side") or ""), "status": "closed",
                  "exit_reason": str(t.get("exit_reason") or ""), "age_at_flush_min": rc((ts - safe_int(t.get("first_fill_ts_ns"))) / NS_60S, 2),
                  "subsequent_net_usd": rc(_usd(t.get("net_e8"))), "live_upnl_usd": None}
                 for t in trs if safe_int(t.get("first_fill_ts_ns")) < ts < safe_int(t.get("close_ts_ns")) and str(t.get("exit_reason") or "") != "CycleFlushV2"]
        sp_op = [{"trade_id": safe_int(op.get("trade_id")), "symbol": str(op.get("symbol") or ""), "side": str(op.get("side") or ""), "status": "open",
                  "exit_reason": "OPEN", "age_at_flush_min": rc((ts - safe_int(op.get("entry_ts_ns"))) / NS_60S, 2),
                  "subsequent_net_usd": rc(_open_net(op)), "live_upnl_usd": rc(_usd(op.get("upnl_e8")))}
                 for op in ops if safe_int(op.get("entry_ts_ns")) < ts]
        spared = sp_cl + sp_op
        sp_net = sum(s["subsequent_net_usd"] for s in spared)
        tot_sp_tp += sum(int(s["exit_reason"] == "TakeProfitSv") for s in sp_cl); tot_sp_op += len(sp_op); tot_sp_net += sp_net
        ref = V2_TO_REF.get(arm, "M3Ref")
        sv, sr = reg.get((arm, tier), []), reg.get((ref, tier), [])
        pv, pr, av, ar = _reg_pick(sv, ts, before=True), _reg_pick(sr, ts, before=True), _reg_pick(sv, ts, before=False), _reg_pick(sr, ts, before=False)
        d_pre, d_at, d_eof = _usd((pv[2] - pr[2]) if (pv and pr) else 0), _usd((av[2] - ar[2]) if (av and ar) else 0), _usd((sv[-1][2] - sr[-1][2]) if (sv and sr) else 0)
        tot_post_ref += d_eof - d_at; tot_eof_ref += d_eof
        w_base = _usd(ev.get("cycle_start_w_op_e8"))
        rows.append({
            "arm": arm, "tier": tier, "cycle_num": safe_int(ev.get("cycle_num")), "ts_ns": ts, "ts_iso": ns_to_iso(ts),
            "cycle_elapsed_h": rc(safe_float(ev.get("cycle_elapsed_secs")) / 3600.0), "w_base_usd": rc(w_base), "bug04_w_base_gt_0": w_base > 0.0,
            "g_cycle_usd": rc(_usd(ev.get("g_cycle_e8"))), "actual_red_cost_usd": rc(_usd(ev.get("actual_red_cost_e8"))),
            "taker_fee_usd": rc(_usd(ev.get("taker_fee_paid_at_flush_e8"))), "flush_gross_usd": rc(_usd(ev.get("flush_gross_e8"))),
            "net_post_usd": rc(_usd(ev.get("net_post_e8"))), "vault_transfer_usd": rc(_usd(ev.get("vault_transfer_e8"))),
            "theta_pct": rc(safe_float(ev.get("theta_pct")), 3), "ratio_pct": rc(safe_float(ev.get("ratio_pct"))),
            "reds_closed": safe_int(ev.get("reds_closed")), "babies_spared": safe_int(ev.get("babies_spared")),
            "open_count_at_flush": oc, "green_count_at_flush": safe_int(ev.get("green_count_at_flush")),
            "rc02_min_ratio_post24h_bps": ev.get("cycle_min_ratio_post24h_bps"), "rc02_peak_usd": rc(_usd(ev.get("cycle_peak_realizable_gain_e8"))),
            "rc02_min_usd": rc(_usd(ev.get("cycle_min_realizable_gain_e8"))), "realizable_equity_usd": rc(_usd(ev.get("realizable_equity_e8"))),
            "l5_extra_e1_usd": rc(sum(p[0] for p in l5p)), "l5_extra_e2_usd": rc(sum(p[1] for p in l5p)),
            "closed_red_legs": [{"trade_id": safe_int(x.get("trade_id")), "symbol": str(x.get("symbol") or ""), "side": str(x.get("side") or ""),
                                 "net_usd": rc(_usd(x.get("net_e8"))), "age_at_flush_min": rc((ts - safe_int(x.get("first_fill_ts_ns"))) / NS_60S, 2)} for x in fl_legs],
            "spared_babies": spared, "spared_babies_net_usd": rc(sp_net), "spared_babies_helped": sp_net > 0.0,
            "vs_ref": {"ref_arm": ref, "delta_emtm_pre_flush_usd": rc(d_pre), "delta_emtm_at_flush_usd": rc(d_at),
                       "delta_emtm_post_flush_usd": rc(d_eof - d_at), "delta_emtm_eof_usd": rc(d_eof)},
        })
    return {
        "flushes": rows,
        "summary": {
            "v2_flush_count": len(rows), "bug04_all_w_base_gt_0": bool(rows) and all(r["bug04_w_base_gt_0"] for r in rows),
            "total_vault_transfer_usd": rc(sum(r["vault_transfer_usd"] for r in rows)), "total_actual_red_cost_usd": rc(sum(r["actual_red_cost_usd"] for r in rows)),
            "total_taker_fee_usd": rc(sum(r["taker_fee_usd"] for r in rows)), "total_reds_closed": sum(r["reds_closed"] for r in rows),
            "total_babies_spared": sum(r["babies_spared"] for r in rows), "spared_babies_recovered_tp_cnt": tot_sp_tp,
            "spared_babies_still_open_cnt": tot_sp_op, "spared_babies_total_net_usd": rc(tot_sp_net),
            "spared_babies_verdict": "NET_HELPFUL" if tot_sp_net > 0.0 else "NET_HARMFUL",
            "total_delta_emtm_post_flush_vs_ref_usd": rc(tot_post_ref), "total_delta_emtm_eof_vs_ref_usd": rc(tot_eof_ref),
        },
    }


def _agg_v3_rows(rs: list[dict[str, Any]]) -> dict[str, Any]:
    n_lg = sum(r["counterfactual_rebound"]["legs_count"] for r in rs)
    n_tp = sum(r["counterfactual_rebound"]["legs_touched_tp_own_cnt"] for r in rs)
    n_12 = sum(r["counterfactual_rebound"]["legs_touched_tp12_cnt"] for r in rs)
    return {
        "flushes_count": len(rs), "total_delta_usd": rc(sum(r["total_delta_usd"] for r in rs)),
        "pre_flush_delta_usd": rc(sum(r["pre_flush_delta_usd"] for r in rs)),
        "flush_legs_diff_vs_ref_usd": rc(sum(r["counterfactual_rebound"]["flush_legs_diff_vs_ref_usd"] for r in rs)),
        "post_flush_phase_divergence_usd": rc(sum(r["post_flush_phase_divergence_usd"] for r in rs)),
        "actual_red_cost_usd": rc(sum(r["flush_ticket_realized_loss_and_fee"]["actual_red_cost_usd"] for r in rs)),
        "taker_fee_usd": rc(sum(r["flush_ticket_realized_loss_and_fee"]["taker_fee_usd"] for r in rs)),
        "counterfactual_rebound_missed_usd": rc(sum(r["counterfactual_rebound"]["counterfactual_rebound_missed_usd"] for r in rs)),
        "vault_transfer_usd": rc(sum(r["vault_transfer_usd"] for r in rs)), "legs_total": n_lg, "legs_touched_tp_own_cnt": n_tp,
        "legs_touched_tp12_cnt": n_12, "tp_own_rebound_pct": rc(100.0 * n_tp / max(n_lg, 1), 2), "tp12_rebound_pct": rc(100.0 * n_12 / max(n_lg, 1), 2),
        "max_identity_err_usd": rc(max((r["balance_identity_err_usd"] for r in rs), default=0.0), 6),
    }


def _build_target_v3_enigma(
    ds: dict[str, Any], tr_at: dict[tuple[str, str], list[dict[str, Any]]], op_at: dict[tuple[str, str], list[dict[str, Any]]],
    m1: dict[str, list[dict[str, Any]]], m1_ts: dict[str, list[int]],
) -> dict[str, Any]:
    """Decompose M3TargetV3 - M3Ref and M5HeavyTargetV3 - M5HeavyRef across all tiers."""
    reg, fl_at = ds["regime_series"], defaultdict(list)
    for c in ds["events_by_type"].get("cycle_flush") or []: fl_at[(str(c.get("arm") or ""), str(c.get("tier") or ""))].append(c)
    by_pair, all_rows = {}, []
    for v3_arm, ref_arm in V3_PAIRS:
        pair_rows = []
        for tier in TIERS:
            evs = sorted(fl_at.get((v3_arm, tier), []), key=lambda c: safe_int(c.get("ts_ns")))
            sv, sr = reg.get((v3_arm, tier), []), reg.get((ref_arm, tier), [])
            v3_trs, v3_ops, rf_trs, rf_ops = tr_at.get((v3_arm, tier), []), op_at.get((v3_arm, tier), []), tr_at.get((ref_arm, tier), []), op_at.get((ref_arm, tier), [])
            for i, ev in enumerate(evs):
                ts, nxt = safe_int(ev.get("ts_ns")), (safe_int(evs[i + 1].get("ts_ns")) if i + 1 < len(evs) else None)
                pv, pr, av, ar = _reg_pick(sv, ts, before=True), _reg_pick(sr, ts, before=True), _reg_pick(sv, ts, before=False), _reg_pick(sr, ts, before=False)
                ev_r, er_r = (_reg_pick(sv, nxt, before=True) if nxt else (sv[-1] if sv else None)), (_reg_pick(sr, nxt, before=True) if nxt else (sr[-1] if sr else None))
                pre_d, at_d, tot_d = _usd((pv[2] - pr[2]) if (pv and pr) else 0), _usd((av[2] - ar[2]) if (av and ar) else 0), _usd((ev_r[2] - er_r[2]) if (ev_r and er_r) else 0)
                legs = [t for t in v3_trs if str(t.get("exit_reason") or "") == "CycleTargetFlush" and safe_int(t.get("close_ts_ns")) == ts]
                ref_map = {(str(t.get("symbol") or ""), str(t.get("side") or "")): ("closed", safe_int(t.get("trade_id")), str(t.get("exit_reason") or ""), _usd(t.get("net_e8")), safe_int(t.get("entry_px_e8")))
                           for t in rf_trs if safe_int(t.get("first_fill_ts_ns")) < ts < safe_int(t.get("close_ts_ns"))}
                ref_map.update({(str(op.get("symbol") or ""), str(op.get("side") or "")): ("open", safe_int(op.get("trade_id")), "OPEN", _open_net(op), safe_int(op.get("entry_px_e8")))
                                for op in rf_ops if safe_int(op.get("entry_ts_ns")) < ts})
                leg_rows, m_cl, m_op, oc = [], set(), set(), max(safe_int(ev.get("open_count_at_flush")), len(legs))
                legs_diff = cf_miss = cf_sum = act_sum = e1_u = e2_u = 0.0
                for lg in legs:
                    sym, side, act_u = str(lg.get("symbol") or ""), str(lg.get("side") or ""), _usd(lg.get("net_e8"))
                    cf, (c1, c2) = _cf_replay_leg(lg, m1.get(sym, []), m1_ts.get(sym, []), ts), _l5_leg_friction(lg, oc, m1, m1_ts)
                    e1_u += c1; e2_u += c2; act_sum += act_u; cf_sum += cf["cf_net_usd"]; cf_miss += cf["rebound_missed_usd"]
                    rm = ref_map.get((sym, side))
                    diff_u = (act_u - rm[3]) if rm else 0.0
                    if rm: (m_cl if rm[0] == "closed" else m_op).add(rm[1]); legs_diff += diff_u
                    leg_rows.append({"symbol": sym, "side": side, **cf, "ref_matched": rm is not None, "ref_status": rm[0] if rm else "unmatched",
                                     "ref_exit_reason": rm[2] if rm else None, "ref_same_entry_px": bool(rm and rm[4] == safe_int(lg.get("entry_px_e8"))),
                                     "ref_outcome_usd": rc(rm[3]) if rm else None, "v3_minus_ref_leg_usd": rc(diff_u)})
                phase_div = tot_d - pre_d - legs_diff
                sv3, srf = _sym_window_pnl(v3_trs, v3_ops, ts, nxt, strict_lo=True), _sym_window_pnl(rf_trs, rf_ops, ts, nxt, strict_lo=True, skip_cl=m_cl, skip_op=m_op)
                sym_rows = [{"symbol": s, "v3_post_usd": rc(sv3[s][0] + sv3[s][1]), "ref_post_usd": rc(srf[s][0] + srf[s][1]),
                             "delta_usd": rc((sv3[s][0] + sv3[s][1]) - (srf[s][0] + srf[s][1])), "v3_open_usd": rc(sv3[s][1]), "ref_open_usd": rc(srf[s][1])}
                            for s in sorted(set(sv3) | set(srf))]
                row = {
                    "arm": v3_arm, "ref_arm": ref_arm, "tier": tier, "cycle_num": safe_int(ev.get("cycle_num")), "ts_ns": ts, "ts_iso": ns_to_iso(ts),
                    "target_bps": safe_int(ev.get("target_bps")), "open_count_at_flush": oc, "reds_closed": safe_int(ev.get("reds_closed")),
                    "green_count_at_flush": safe_int(ev.get("green_count_at_flush")), "vault_transfer_usd": rc(_usd(ev.get("vault_transfer_e8"))),
                    "total_delta_usd": rc(tot_d), "pre_flush_delta_usd": rc(pre_d), "at_flush_delta_usd": rc(at_d),
                    "flush_ticket_realized_loss_and_fee": {"realized_red_loss_usd": rc(-_usd(ev.get("actual_red_cost_e8"))), "actual_red_cost_usd": rc(_usd(ev.get("actual_red_cost_e8"))),
                                                           "taker_fee_usd": rc(_usd(ev.get("taker_fee_paid_at_flush_e8"))), "flush_gross_usd": rc(_usd(ev.get("flush_gross_e8"))),
                                                           "flushed_legs_net_usd": rc(act_sum), "l5_extra_e1_usd": rc(e1_u), "l5_extra_e2_usd": rc(e2_u)},
                    "counterfactual_rebound": {"legs_count": len(leg_rows), "legs_touched_tp_own_cnt": sum(int(x["touched_tp_own"]) for x in leg_rows),
                                               "legs_touched_tp12_cnt": sum(int(x["touched_tp12"]) for x in leg_rows), "legs_hit_liq_cnt": sum(int(x["hit_liq"]) for x in leg_rows),
                                               "cf_let_run_net_usd": rc(cf_sum), "actual_legs_net_usd": rc(act_sum), "counterfactual_rebound_missed_usd": rc(cf_miss),
                                               "ref_matched_legs_cnt": sum(int(x["ref_matched"]) for x in leg_rows), "flush_legs_diff_vs_ref_usd": rc(legs_diff), "legs": leg_rows},
                    "post_flush_phase_divergence_usd": rc(phase_div), "balance_identity_err_usd": rc(abs((pre_d + legs_diff + phase_div) - tot_d), 6),
                    "top_negative_symbol_drivers": sorted((x for x in sym_rows if x["delta_usd"] < 0), key=lambda x: x["delta_usd"])[:5],
                    "top_positive_symbol_drivers": sorted((x for x in sym_rows if x["delta_usd"] > 0), key=lambda x: -x["delta_usd"])[:5],
                }
                pair_rows.append(row); all_rows.append(row)
        by_pair[f"{v3_arm}_vs_{ref_arm}"] = {"by_tier": pair_rows, "aggregate_4tier": _agg_v3_rows(pair_rows)}
    return {"pairs": by_pair, "grand_total_all_v3": _agg_v3_rows(all_rows)}


def _build_stepper_t0(
    ds: dict[str, Any], tr_at: dict[tuple[str, str], list[dict[str, Any]]], op_at: dict[tuple[str, str], list[dict[str, Any]]],
    snaps: dict[tuple[str, str], dict[str, Any]], m1: dict[str, list[dict[str, Any]]], m1_ts: dict[str, list[int]], t0_ns: int,
) -> dict[str, Any]:
    """Evaluate [T0..EOF] Stepper 20/40/25/50bp, M5Manual T2000 autopsy & M4 paralysis."""
    reg, post_fl = ds["regime_series"], defaultdict(list)
    for c in ds["events_by_type"].get("cycle_flush") or []:
        if safe_int(c.get("ts_ns")) >= t0_ns: post_fl[(str(c.get("arm") or ""), str(c.get("tier") or ""))].append(c)

    at_tbl, arm_sums = {}, {}
    for arm in ARM_ORDER:
        at_tbl[arm], s_d, s_vl, s_f15, s_fee, s_e1, s_e2, s_w0, s_cyc = {}, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0
        for tier in TIERS:
            ser, w0 = reg.get((arm, tier), []), TIER_W0_USD[tier]
            r0, re = _reg_pick(ser, t0_ns, before=False), (ser[-1] if ser else None)
            em0, eme = (_usd(r0[2]) if r0 else w0), (_usd(re[2]) if re else w0)
            d_em, d_vl, d_f15 = eme - em0, (_usd(re[4]) - _usd(r0[4])) if (r0 and re) else 0.0, (_usd(re[5]) - _usd(r0[5])) if (r0 and re) else 0.0
            fls = post_fl.get((arm, tier), [])
            fee_u, oc_map = sum(_usd(f.get("taker_fee_paid_at_flush_e8")) for f in fls), {safe_int(f.get("ts_ns")): safe_int(f.get("open_count_at_flush")) for f in fls}
            l5p = [_l5_leg_friction(t, max(oc_map.get(safe_int(t.get("close_ts_ns")), 1), 1), m1, m1_ts)
                   for t in tr_at.get((arm, tier), []) if str(t.get("exit_reason") or "") in FLUSH_REASONS and safe_int(t.get("close_ts_ns")) >= t0_ns]
            e1_u, e2_u = sum(p[0] for p in l5p), sum(p[1] for p in l5p)
            at_tbl[arm][tier] = {
                "arm": arm, "family": ARM_FAMILY[arm], "tier": tier, "w0_usd": w0, "stepper_target_bps": EXPECTED_STEPPER_TARGETS_BPS[tier],
                "e_mtm_at_t0_usd": rc(em0), "e_mtm_eof_usd": rc(eme), "delta_t0_eof_usd": rc(d_em), "delta_t0_eof_pct_w0": rc(100.0 * d_em / w0),
                "delta_vl_t0_eof_usd": rc(d_vl), "delta_f15_t0_eof_usd": rc(d_f15), "cycles_post_t0": len(fls), "taker_fee_post_t0_usd": rc(fee_u),
                "l5_stress_post_t0": {"e0_zero_friction_usd": 0.0, "e1_actual_taker_fee_usd": rc(fee_u), "l5_clip_impact_e1_usd": rc(e1_u),
                                      "l5_clip_impact_e2_usd": rc(e2_u), "e2_actual_plus_l5_usd": rc(fee_u + e2_u),
                                      "delta_t0_eof_e1_usd": rc(d_em - e1_u), "delta_t0_eof_e2_usd": rc(d_em - e2_u)},
            }
            s_d += d_em; s_vl += d_vl; s_f15 += d_f15; s_fee += fee_u; s_e1 += e1_u; s_e2 += e2_u; s_w0 += w0; s_cyc += len(fls)
        arm_sums[arm] = {
            "arm": arm, "family": ARM_FAMILY[arm], "w0_4tier_usd": s_w0, "delta_t0_eof_usd": rc(s_d), "delta_t0_eof_pct_w0": rc(100.0 * s_d / max(s_w0, 1.0)),
            "delta_vl_t0_eof_usd": rc(s_vl), "delta_f15_t0_eof_usd": rc(s_f15), "cycles_post_t0": s_cyc, "taker_fee_post_t0_usd": rc(s_fee),
            "l5_clip_impact_e1_usd": rc(s_e1), "l5_clip_impact_e2_usd": rc(s_e2), "e2_actual_plus_l5_usd": rc(s_fee + s_e2), "delta_t0_eof_e2_usd": rc(s_d - s_e2),
        }

    def _t2k_diff(a1: str, a2: str, since: int) -> list[dict[str, Any]]:
        m1s, m2s = _sym_window_pnl(tr_at.get((a1, "Tier2000"), []), op_at.get((a1, "Tier2000"), []), since), _sym_window_pnl(tr_at.get((a2, "Tier2000"), []), op_at.get((a2, "Tier2000"), []), since)
        return sorted(({"symbol": s, "m5_manual_usd": rc(m1s[s][0] + m1s[s][1]), "peer_usd": rc(m2s[s][0] + m2s[s][1]),
                        "delta_usd": rc((m1s[s][0] + m1s[s][1]) - (m2s[s][0] + m2s[s][1]))} for s in set(m1s) | set(m2s)), key=lambda r: -abs(r["delta_usd"]))[:8]

    diff_v2 = _t2k_diff("M5Manual", "M5HeavyCycleV2", t0_ns)
    lead_ref = at_tbl["M5Manual"]["Tier2000"]["delta_t0_eof_usd"] - at_tbl["M5HeavyRef"]["Tier2000"]["delta_t0_eof_usd"]
    lead_v2 = at_tbl["M5Manual"]["Tier2000"]["delta_t0_eof_usd"] - at_tbl["M5HeavyCycleV2"]["Tier2000"]["delta_t0_eof_usd"]
    m5_autopsy = {
        "tier2000_comparison": {a: {"full_emtm_minus_w0_usd": rc(at_tbl[a]["Tier2000"]["e_mtm_eof_usd"] - 2000.0), "pre_t0_emtm_minus_w0_usd": rc(at_tbl[a]["Tier2000"]["e_mtm_at_t0_usd"] - 2000.0),
                                    "delta_t0_eof_usd": at_tbl[a]["Tier2000"]["delta_t0_eof_usd"], "delta_vl_t0_eof_usd": at_tbl[a]["Tier2000"]["delta_vl_t0_eof_usd"],
                                    "delta_f15_t0_eof_usd": at_tbl[a]["Tier2000"]["delta_f15_t0_eof_usd"], "cycles_post_t0": at_tbl[a]["Tier2000"]["cycles_post_t0"]}
                                for a in ("M5Manual", "M5HeavyRef", "M5HeavyCycleV2")},
        "m5_manual_vs_ref_t0_eof_usd": rc(lead_ref), "m5_manual_vs_cyclev2_t0_eof_usd": rc(lead_v2),
        "m5_manual_all_tiers_t0_vs_ref": {t: rc(at_tbl["M5Manual"][t]["delta_t0_eof_usd"] - at_tbl["M5HeavyRef"][t]["delta_t0_eof_usd"]) for t in TIERS},
        "post_t0_flushes": [{"cycle_num": safe_int(f.get("cycle_num")), "ts_iso": ns_to_iso(safe_int(f.get("ts_ns"))), "target_bps": safe_int(f.get("target_bps")),
                             "open_count": safe_int(f.get("open_count_at_flush")), "net_post_usd": rc(_usd(f.get("net_post_e8"))),
                             "taker_fee_usd": rc(_usd(f.get("taker_fee_paid_at_flush_e8"))), "vault_transfer_usd": rc(_usd(f.get("vault_transfer_e8")))}
                            for f in sorted(post_fl.get(("M5Manual", "Tier2000"), []), key=lambda x: safe_int(x.get("ts_ns")))],
        "top_symbol_diffs_t0_vs_ref": _t2k_diff("M5Manual", "M5HeavyRef", t0_ns), "top_symbol_diffs_t0_vs_cyclev2": diff_v2,
        "top_symbol_diffs_full_vs_ref": _t2k_diff("M5Manual", "M5HeavyRef", 0),
        "top2_symbols_share_of_cyclev2_lead_pct": rc(100.0 * sum(r["delta_usd"] for r in diff_v2[:2]) / lead_v2, 2) if abs(lead_v2) > 1e-6 else 0.0,
        "verdict": "FORTUITOUS_PHASE_AND_PRE_T0_NOT_STRUCTURAL" if lead_ref < 0.0 else "STRUCTURAL_OUTPERFORMANCE",
    }

    m4_diag = {}
    for arm in ("M4Target01", "M4Manual"):
        t_rows = []
        for tier in TIERS:
            s, ops = snaps.get((arm, tier), {}), op_at.get((arm, tier), [])
            wb, tbps = max(TIER_W0_USD[tier], _usd(s.get("cycle_start_w_op_e8"))), safe_int(s.get("target_bps"))
            tgt_u, pk_u, mn_u = wb * tbps / 1e4, _usd(s.get("cycle_peak_realizable_gain_e8")), _usd(s.get("cycle_min_realizable_gain_e8"))
            l2a = [t for t in tr_at.get((arm, tier), []) if str(t.get("exit_reason") or "") == "PruneEmergency" and safe_int(t.get("close_ts_ns")) >= t0_ns]
            t_rows.append({
                "tier": tier, "cycles_post_t0": at_tbl[arm][tier]["cycles_post_t0"], "delta_t0_eof_usd": at_tbl[arm][tier]["delta_t0_eof_usd"],
                "target_bps": tbps, "w_base_usd": rc(wb), "target_gain_usd": rc(tgt_u), "rc02_peak_realizable_gain_usd": rc(pk_u),
                "rc02_min_realizable_gain_usd": rc(mn_u), "rc02_shortfall_to_target_usd": rc(tgt_u - pk_u), "l2a_emergency_count_post_t0": len(l2a),
                "l2a_realized_drag_usd": rc(sum(_usd(t.get("net_e8")) for t in l2a)), "open_positions_count": len(ops),
                "open_upnl_total_usd": rc(sum(_usd(op.get("upnl_e8")) for op in ops)),
                "deep_red_anchors": sorted(({"symbol": str(op.get("symbol") or ""), "side": str(op.get("side") or ""), "upnl_usd": rc(_usd(op.get("upnl_e8"))),
                                             "mae_bps": rc(safe_float(op.get("mae_bps")), 1), "hold_h": rc(safe_float(op.get("hold_secs")) / 3600.0, 2)} for op in ops),
                                           key=lambda x: x["upnl_usd"])[:3],
            })
        m4_diag[arm] = {"total_cycles_post_t0": sum(r["cycles_post_t0"] for r in t_rows), "total_delta_t0_eof_usd": rc(sum(r["delta_t0_eof_usd"] for r in t_rows)),
                        "total_l2a_realized_drag_usd": rc(sum(r["l2a_realized_drag_usd"] for r in t_rows)),
                        "total_open_upnl_usd": rc(sum(r["open_upnl_total_usd"] for r in t_rows)), "by_tier": t_rows}
    return {
        "t0_ns": t0_ns, "t0_iso": ns_to_iso(t0_ns), "all_16_arms_by_tier": at_tbl, "all_16_arms_4tier_sum": arm_sums,
        "stepper_vs_peers": {f: {"by_arm_4tier_sum": {a: arm_sums[a] for a in arms}, "by_tier": {t: {a: at_tbl[a][t] for a in arms} for t in TIERS}} for f, arms in FAMILY_PEERS.items()},
        "m5_manual_t2000_autopsy": m5_autopsy, "m4_paralysis_diagnosis": m4_diag,
    }


def run_mod_b(dataset: dict[str, Any], t0_ns: int = DEFAULT_T0_NS) -> dict[str, Any]:
    """Execute Q2: CycleFlushV2 autopsy, TargetV3 enigma & Stepper [T0..EOF] audit."""
    m1: dict[str, list[dict[str, Any]]] = dataset.get("market_1m", {}).get("by_symbol") or {}
    m1_ts = {s: [b["ts_ns"] for b in bs] for s, bs in m1.items()}
    tr_at, op_at = defaultdict(list), defaultdict(list)
    for t in dataset.get("trades") or (): tr_at[(str(t.get("arm") or ""), str(t.get("tier") or ""))].append(t)
    for op in dataset.get("open_positions") or (): op_at[(str(op.get("arm") or ""), str(op.get("tier") or ""))].append(op)
    snaps = {(str(s.get("arm") or ""), str(s.get("tier") or "")): s for s in (dataset.get("latest_state", {}).get("snapshots") or ())}
    return {
        "cycle_flush_v2_autopsy": _build_v2_autopsy(dataset, tr_at, op_at, m1, m1_ts),
        "target_v3_enigma": _build_target_v3_enigma(dataset, tr_at, op_at, m1, m1_ts),
        "stepper_clean_window_t0": _build_stepper_t0(dataset, tr_at, op_at, snaps, m1, m1_ts, t0_ns),
    }
