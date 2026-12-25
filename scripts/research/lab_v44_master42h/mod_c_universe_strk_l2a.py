"""Module C (Q3) — Universes 23/23, STRKUSDT Double Whiplash, 33 Blackboxes & M4Ref Gap."""

from __future__ import annotations

import bisect
from collections import defaultdict
from typing import Any

from . import (
    ALL_OPERABLE_23, ARM_FAMILY, E8, FAMILY_ARMS, LARGE_TIERS, M3_11, M4_ONLY_6,
    M5_HEAVY_17, M5_HEAVY_EXTRA_6, SMALL_TIERS, SYMBOL_BLOCK, TIER_CLIP_USD,
    TIER_W0_USD, TIERS, UNIVERSE_18,
)
from .loader_42h import ns_to_iso, opt_float, quantile, round_clean, safe_float, safe_int

BV03B_FIELDS = ("entry_tfi_10s", "entry_er_5m", "entry_sigma_15m_bps", "entry_btc_u_bps", "entry_same_l5_usd")
BZ01_FIELDS = ("age_at_max_mae_s", "best_upnl_after_max_mae_bps", "best_upnl_after_200bp_bps", "best_recovery_after_500bp_bps")
LIQ_ADVERSE_PCT = 19.445


def _e8(val: Any) -> float:
    return safe_int(val) / E8


def _mmx(vals: list[float], digits: int = 4) -> dict[str, Any]:
    if not vals:
        return {"n": 0, "min": None, "median": None, "max": None}
    return {"n": len(vals), "min": round_clean(min(vals), digits), "median": quantile(vals, 0.5, digits), "max": round_clean(max(vals), digits)}


def _pct_chg(a: float, b: float) -> float | None:
    return round_clean(100.0 * (b - a) / a, 4) if a > 0.0 else None


def _nearest_bar(bars: list[dict[str, Any]], ts_list: list[int], target_ns: int) -> dict[str, Any] | None:
    if not bars:
        return None
    i = bisect.bisect_left(ts_list, target_ns)
    if i <= 0 or i >= len(bars):
        return bars[0] if i <= 0 else bars[-1]
    return bars[i - 1] if (target_ns - ts_list[i - 1]) <= (ts_list[i] - target_ns) else bars[i]


def _expected_arm_count(sym: str) -> int:
    return max((len(FAMILY_ARMS["M3"]) if sym in M3_11 else 0) + (len(FAMILY_ARMS["M5"]) if sym in M5_HEAVY_17 else 0) + (len(FAMILY_ARMS["M4"]) if sym in UNIVERSE_18 else 0), 1)


def _summarize_bb_group(rows: list[dict[str, Any]]) -> dict[str, Any]:
    ts_vals = [t for r in rows if (t := safe_int(r.get("ts_ns"))) > 0]
    arms = sorted({str(r.get("arm") or "") for r in rows if r.get("arm")})
    tiers = sorted({str(r.get("tier") or "") for r in rows if r.get("tier")})
    sprs, sigs, bids, asks, rhos, ofis, buys_u, sells_u = [], [], [], [], [], [], [], []
    for r in rows:
        bs = ss = 0.0
        for s in r.get("samples") or ():
            sprs.append(safe_float(s.get("spread_bps"))); sigs.append(safe_float(s.get("sigma_60s_bps"))); rhos.append(safe_float(s.get("hawkes_rho")))
            if (bl1 := _e8(s.get("bid_l1_e8"))) > 0.0: bids.append(bl1)
            if (al1 := _e8(s.get("ask_l1_e8"))) > 0.0: asks.append(al1)
            bs += _e8(s.get("buy_vol_1s_e8")); ss += _e8(s.get("sell_vol_1s_e8"))
        buys_u.append(bs); sells_u.append(ss); ofis.append((bs - ss) / (bs + ss) if (bs + ss) > 0.0 else 0.0)
    return {
        "count": len(rows), "unique_arms": len(arms), "arms": arms, "unique_tiers": len(tiers), "tiers": tiers,
        "ts_range_iso": [ns_to_iso(min(ts_vals)) if ts_vals else "", ns_to_iso(max(ts_vals)) if ts_vals else ""],
        "mae_bps": _mmx([safe_float(r.get("mae_bps")) for r in rows], 4), "dist_liq_pct": _mmx([safe_float(r.get("dist_liq_pct")) for r in rows], 4),
        "samples_1hz": {
            "peak_spread_bps": round_clean(max(sprs), 4) if sprs else 0.0, "peak_sigma_60s_bps": round_clean(max(sigs), 4) if sigs else 0.0,
            "min_bid_l1_usd": round_clean(min(bids), 4) if bids else 0.0, "min_ask_l1_usd": round_clean(min(asks), 4) if asks else 0.0,
            "peak_hawkes_rho": round_clean(max(rhos), 4) if rhos else 0.0, "ofi_1m": _mmx(ofis, 4),
            "median_buy_vol_1m_usd": quantile(buys_u, 0.5, 2), "median_sell_vol_1m_usd": quantile(sells_u, 0.5, 2),
        },
    }


def _oi_wave_window(bars: list[dict[str, Any]], ts_list: list[int], trig_ns: int, end_ns: int | None = None) -> dict[str, Any]:
    if not bars or trig_ns <= 0:
        return {}
    t_m60, t_p15 = trig_ns - 3_600_000_000_000, (end_ns or trig_ns) + 900_000_000_000
    bm, bt, bp = _nearest_bar(bars, ts_list, t_m60), _nearest_bar(bars, ts_list, trig_ns), _nearest_bar(bars, ts_list, t_p15)
    win = [b for b in bars if t_m60 <= b["ts_ns"] <= t_p15]
    ois = [_e8(b["close_oi_e8"]) for b in win if b.get("close_oi_e8")]
    pxs = [_e8(b["close_mid_e8"]) for b in win if safe_int(b.get("close_mid_e8")) > 0]
    om, ot, op = (_e8(x.get("close_oi_e8")) if x and x.get("close_oi_e8") else 0.0 for x in (bm, bt, bp))
    pm, pt, pp = (_e8(x.get("close_mid_e8")) if x else 0.0 for x in (bm, bt, bp))
    return {
        "trigger_iso": ns_to_iso(trig_ns), "window_end_iso": ns_to_iso(t_p15), "bars_in_window": len(win),
        "oi_m60": round_clean(om, 2), "oi_trigger": round_clean(ot, 2), "oi_p15": round_clean(op, 2),
        "d_oi_m60_to_trigger_pct": _pct_chg(om, ot), "d_oi_trigger_to_p15_pct": _pct_chg(ot, op),
        "wave_oi_min": round_clean(min(ois), 2) if ois else 0.0, "wave_oi_max": round_clean(max(ois), 2) if ois else 0.0,
        "wave_oi_range_pct": _pct_chg(min(ois), max(ois)) if ois else None,
        "px_m60": round_clean(pm, 6), "px_trigger": round_clean(pt, 6), "px_p15": round_clean(pp, 6),
        "px_m60_to_trigger_pct": _pct_chg(pm, pt), "px_min": round_clean(min(pxs), 6) if pxs else 0.0,
        "px_max": round_clean(max(pxs), 6) if pxs else 0.0, "px_excursion_pct": _pct_chg(min(pxs), max(pxs)) if pxs else None,
    }


def _audit_blackboxes_and_whiplash(dataset: dict[str, Any]) -> dict[str, Any]:
    bbs = dataset["events_by_type"].get("flight_blackbox_60s") or []
    tbk, obk = dataset["trades_by_key"], dataset["open_pos_by_key"]
    by_tss, by_wave = defaultdict(list), defaultdict(list)
    closed_map, open_map = {}, {}
    m_cl = m_op = unm = 0
    for b in bbs:
        trig, sym, side = str(b.get("trigger") or ""), str(b.get("symbol") or ""), str(b.get("side") or "")
        by_tss[f"{trig}|{sym}|{side}"].append(b)
        by_wave["Wave1_Short" if (sym == "STRKUSDT" and side == "Short") else ("Wave2_Long" if (sym == "STRKUSDT" and side == "Long") else f"{sym}_{side}")].append(b)
        key = (str(b.get("arm") or ""), str(b.get("tier") or ""), safe_int(b.get("trade_id")))
        if key in tbk: m_cl += 1; closed_map[key] = tbk[key]
        elif key in obk: m_op += 1; open_map[key] = obk[key]
        else: unm += 1

    def _cl_prof(trs: list[dict[str, Any]]) -> dict[str, Any]:
        ex: dict[str, int] = defaultdict(int)
        for t in trs: ex[str(t.get("exit_reason") or "unknown")] += 1
        return {
            "unique_trades": len(trs), "exit_reasons": dict(ex),
            "realized_net_usd_total": round_clean(sum(_e8(t.get("net_e8")) for t in trs), 4),
            "bv03b_entry_micro": {f: _mmx([v for t in trs if (v := opt_float(t.get(f))) is not None], 4) for f in BV03B_FIELDS},
            "bz01_recovery": {f: _mmx([v for t in trs if (v := opt_float(t.get(f))) is not None], 4) for f in BZ01_FIELDS},
        }

    cl_all = list(closed_map.values())
    op_list = sorted(open_map.values(), key=lambda o: (str(o.get("arm")), str(o.get("tier")), safe_int(o.get("trade_id"))))
    op_maes, op_upnls = [safe_float(o.get("mae_bps")) for o in op_list], [_e8(o.get("upnl_e8")) for o in op_list]
    op_dists = [round_clean(100.0 * abs(safe_int(o.get("mark_px_e8")) - safe_int(o.get("liq_px_e8"))) / max(safe_int(o.get("entry_px_e8")), 1), 4) for o in op_list]
    sb = (dataset["market_1m"].get("by_symbol") or {}).get("STRKUSDT") or []
    sts = [b["ts_ns"] for b in sb]
    w1n = [safe_int(b.get("ts_ns")) for b in by_tss.get("near_liq_10pct|STRKUSDT|Short", ())]
    w1l = [safe_int(b.get("ts_ns")) for b in by_tss.get("isolated_liquidation|STRKUSDT|Short", ())]
    w2n = sorted(safe_int(b.get("ts_ns")) for b in by_tss.get("near_liq_10pct|STRKUSDT|Long", ()))
    oi_specs = (
        ("wave1_short_near_liq", min(w1n) if w1n else 0, None), ("wave1_short_liquidation", min(w1l) if w1l else 0, None),
        ("wave1_short_full_span", min(w1n) if (w1n and w1l) else 0, max(w1l) if (w1n and w1l) else None),
        ("wave2_long_primary", w2n[0] if w2n else 0, None), ("wave2_long_late_cluster", w2n[-1] if (w2n and w2n[-1] - w2n[0] > 1_800_000_000_000) else 0, None),
        ("wave2_long_full_span", w2n[0] if w2n else 0, w2n[-1] if w2n else None),
    )
    return {
        "total_blackbox_events": len(bbs), "trigger_counts": {k: len(v) for k, v in sorted(by_tss.items())},
        "by_trigger_symbol_side": {k: _summarize_bb_group(v) for k, v in sorted(by_tss.items())},
        "by_wave": {w: {"unique_positions": len({(r.get("arm"), r.get("tier"), safe_int(r.get("trade_id"))) for r in rows}), **_summarize_bb_group(rows)} for w, rows in sorted(by_wave.items())},
        "join_1to1_audit": {"total_events": len(bbs), "matched_closed_events": m_cl, "matched_open_events": m_op, "unmatched_events": unm, "unique_closed_trades": len(cl_all), "unique_open_survivors": len(op_list)},
        "closed_blackbox_trades": {"all": _cl_prof(cl_all), "by_wave": {"Wave1_Short": _cl_prof([t for t in cl_all if t.get("side") == "Short"]), "Wave2_Long": _cl_prof([t for t in cl_all if t.get("side") == "Long"])}},
        "live_open_survivors_ls01": {
            "count": len(op_list), "arms": sorted({str(o.get("arm") or "") for o in op_list}), "tiers": sorted({str(o.get("tier") or "") for o in op_list}),
            "max_mae_bps": round_clean(max(op_maes), 4) if op_maes else 0.0, "min_dist_liq_reached_pct": round_clean(max(0.0, LIQ_ADVERSE_PCT - max(op_maes) / 100.0), 4) if op_maes else None,
            "mae_bps": _mmx(op_maes, 4), "dist_liq_now_pct": _mmx(op_dists, 4), "upnl_usd_total": round_clean(sum(op_upnls), 4),
            "upnl_usd": _mmx(op_upnls, 4), "hold_secs": _mmx([safe_float(o.get("hold_secs")) for o in op_list], 2),
            "positions": [{"arm": o.get("arm"), "tier": o.get("tier"), "trade_id": safe_int(o.get("trade_id")), "symbol": o.get("symbol"), "side": o.get("side"), "mae_bps": round_clean(safe_float(o.get("mae_bps")), 4), "upnl_usd": round_clean(_e8(o.get("upnl_e8")), 4), "hold_secs": round_clean(safe_float(o.get("hold_secs")), 1)} for o in op_list],
        },
        "bv07_oi_whiplash_waves": {k: _oi_wave_window(sb, sts, t0, t1) for k, t0, t1 in oi_specs if t0 > 0},
    }


def _audit_m4ref_gap_and_l2(dataset: dict[str, Any], pa_emerg: list[dict[str, Any]], m1_ts: dict[str, list[int]]) -> dict[str, Any]:
    snaps = {(str(s.get("arm")), str(s.get("tier"))): s for s in (dataset["latest_state"].get("snapshots") or ())}
    vl_map = {(str(v.get("arm")), str(v.get("tier"))): _e8(v.get("vault_locked_after_e8")) for v in (dataset["events_by_type"].get("vault_sweep") or ())}
    tbk, by_sym = dataset["trades_by_key"], dataset["market_1m"].get("by_symbol") or {}
    em_items, l2_cnt = [], defaultdict(int)
    for p in pa_emerg:
        arm, tier, tid = str(p.get("arm") or ""), str(p.get("tier") or ""), safe_int(p.get("trade_id"))
        act, sym, side = str(p.get("action") or ""), str(p.get("symbol") or ""), str(p.get("side") or "")
        l2_cnt[(arm, tier, act)] += 1
        tr = tbk.get((arm, tier, tid)) or {}
        clip = _e8(tr.get("filled_notional_e8")) or _e8(tr.get("effective_clip_e8")) or TIER_CLIP_USD.get(tier, 0.0)
        ex_l5 = _e8(tr.get("exit_opp_l5_e8"))
        bar = _nearest_bar(by_sym.get(sym) or [], m1_ts.get(sym) or [], safe_int(tr.get("close_ts_ns") or p.get("ts_ns")))
        bar_l5 = _e8(bar["min_bid_l5_e8" if side == "Long" else "min_ask_l5_e8"]) if bar else 0.0
        min_l5 = min((v for v in (ex_l5, bar_l5) if v > 0.0), default=0.0)
        spr, e1 = safe_float(tr.get("exit_spread_byb_bps")), (_e8(tr.get("net_e8")) if tr else -_e8(p.get("cost_e8")))
        breach = min_l5 > 0.0 and clip > 0.20 * min_l5
        ex_bps = (max(spr, 5.0) * ((clip / (0.20 * min_l5)) - 1.0)) if breach else 0.0
        ex_usd = clip * ex_bps / 10_000.0
        em_items.append({
            "arm": arm, "tier": tier, "trade_id": tid, "action": act, "symbol": sym, "side": side,
            "pa_cost_usd": round_clean(_e8(p.get("cost_e8")), 4), "realized_net_usd": round_clean(e1, 4), "mae_bps": round_clean(safe_float(p.get("mae_bps")), 4),
            "dist_liq_pct": round_clean(safe_float(p.get("dist_liq_pct")), 4), "age_h": round_clean(safe_float(p.get("age_secs")) / 3600.0, 3),
            "clip_usd": round_clean(clip, 4), "exit_opp_l5_usd": round_clean(ex_l5, 2), "bar_1m_min_l5_usd": round_clean(bar_l5, 2), "min_l5_usd": round_clean(min_l5, 2),
            "clip_to_min_l5_pct": round_clean((100.0 * clip / min_l5) if min_l5 > 0.0 else 0.0, 2), "exit_spread_bps": round_clean(spr, 3),
            "e0_zero_slip_usd": round_clean(e1 + clip * (spr / 2.0) / 10_000.0, 4), "e1_actual_usd": round_clean(e1, 4),
            "e2_extra_slip_bps": round_clean(ex_bps, 2), "e2_extra_slip_usd": round_clean(ex_usd, 4), "e2_stressed_usd": round_clean(e1 - ex_usd, 4), "e2_breach": breach,
        })

    def _agg_em(rows: list[dict[str, Any]]) -> dict[str, Any]:
        n = max(len(rows), 1)
        return {
            "count": len(rows), "realized_net_usd": round_clean(sum(r["e1_actual_usd"] for r in rows), 4), "pa_cost_usd": round_clean(sum(r["pa_cost_usd"] for r in rows), 4),
            "avg_mae_bps": round_clean(sum(r["mae_bps"] for r in rows) / n, 3), "avg_dist_liq_pct": round_clean(sum(r["dist_liq_pct"] for r in rows) / n, 4),
            "avg_age_h": round_clean(sum(r["age_h"] for r in rows) / n, 3), "total_clip_usd": round_clean(sum(r["clip_usd"] for r in rows), 2),
            "min_l5_usd": round_clean(min((r["min_l5_usd"] for r in rows if r["min_l5_usd"] > 0), default=0.0), 2),
            "max_clip_to_min_l5_pct": round_clean(max((r["clip_to_min_l5_pct"] for r in rows), default=0.0), 2),
            "e0_zero_slip_usd": round_clean(sum(r["e0_zero_slip_usd"] for r in rows), 4), "e1_actual_usd": round_clean(sum(r["e1_actual_usd"] for r in rows), 4),
            "e2_stressed_usd": round_clean(sum(r["e2_stressed_usd"] for r in rows), 4), "e2_extra_slip_usd": round_clean(sum(r["e2_extra_slip_usd"] for r in rows), 4),
            "e2_breach_count": sum(int(r["e2_breach"]) for r in rows),
        }

    def _cohort(tsub: tuple[str, ...]) -> dict[str, Any]:
        w0, ss = sum(TIER_W0_USD[t] for t in tsub), [snaps.get(("M4Ref", t)) or {} for t in tsub]
        eq, re, up = sum(_e8(s.get("equity_mtm_e8")) for s in ss), sum(_e8(s.get("realized_net_e8")) for s in ss), sum(_e8(s.get("unrealized_pnl_e8")) for s in ss)
        tc, wi, net = sum(safe_int(s.get("trades_closed")) for s in ss), sum(safe_int(s.get("wins")) for s in ss), eq - w0
        return {
            "w0_usd": round_clean(w0, 2), "equity_mtm_usd": round_clean(eq, 4), "net_mtm_usd": round_clean(net, 4), "pct_w0": round_clean(100.0 * net / w0, 4),
            "realized_net_usd": round_clean(re, 4), "open_upnl_usd": round_clean(up, 4), "vault_locked_usd": round_clean(sum(vl_map.get(("M4Ref", t), 0.0) for t in tsub), 4),
            "fees_usd": round_clean(sum(_e8(s.get("fees_e8")) for s in ss), 4), "funding_usd": round_clean(sum(_e8(s.get("funding_e8")) for s in ss), 4),
            "trades_closed": tc, "wins": wi, "losses": sum(safe_int(s.get("losses")) for s in ss), "win_rate_pct": round_clean(100.0 * wi / max(tc, 1), 3),
            "open_slots": sum(safe_int(s.get("active_slots")) for s in ss), "slot_cap_vetoes": sum(safe_int((s.get("veto_breakdown") or {}).get("slot_cap")) for s in ss),
            "l2a_count": sum(l2_cnt[("M4Ref", t, "emergency_taker_close")] for t in tsub), "l2b_count": sum(l2_cnt[("M4Ref", t, "chronic_taker_close")] for t in tsub),
        }

    sm, lg = _cohort(SMALL_TIERS), _cohort(LARGE_TIERS)
    gap_pp, gap_bps = round_clean(sm["pct_w0"] - lg["pct_w0"], 4), round_clean((sm["pct_w0"] - lg["pct_w0"]) * 100.0, 2)
    s_acc = {s: {"sm_r": 0.0, "sm_u": 0.0, "sm_t": 0, "sm_o": 0, "sm_l2a": 0, "sm_l2b": 0, "lg_r": 0.0, "lg_u": 0.0, "lg_t": 0, "lg_o": 0, "lg_l2a": 0, "lg_l2b": 0} for s in UNIVERSE_18}
    pa_act = {(r["arm"], r["tier"], r["trade_id"]): r["action"] for r in em_items}
    for tr in dataset["trades"]:
        if tr.get("arm") == "M4Ref" and tr.get("symbol") in s_acc:
            pf, a = ("sm" if tr.get("tier") in SMALL_TIERS else "lg"), s_acc[tr["symbol"]]
            a[f"{pf}_r"] += _e8(tr.get("net_e8")); a[f"{pf}_t"] += 1
            act = pa_act.get(("M4Ref", str(tr.get("tier")), safe_int(tr.get("trade_id"))))
            a[f"{pf}_l2a"] += int(act == "emergency_taker_close"); a[f"{pf}_l2b"] += int(act == "chronic_taker_close")
    for op in dataset["open_positions"]:
        if op.get("arm") == "M4Ref" and op.get("symbol") in s_acc:
            pf = "sm" if op.get("tier") in SMALL_TIERS else "lg"
            s_acc[op["symbol"]][f"{pf}_u"] += _e8(op.get("upnl_e8")); s_acc[op["symbol"]][f"{pf}_o"] += 1
    sym_cmp = sorted((
        {"symbol": s, "block": SYMBOL_BLOCK[s], "small_trades": a["sm_t"], "small_open": a["sm_o"], "small_l2a": a["sm_l2a"], "small_l2b": a["sm_l2b"],
         "small_mtm_usd": round_clean(sm_m, 4), "small_bps_w0": round_clean(sbps, 2), "large_trades": a["lg_t"], "large_open": a["lg_o"],
         "large_l2a": a["lg_l2a"], "large_l2b": a["lg_l2b"], "large_mtm_usd": round_clean(lg_m, 4), "large_bps_w0": round_clean(lbps, 2),
         "gap_small_minus_large_bps_w0": round_clean(sbps - lbps, 2), "gap_share_pct": round_clean(100.0 * (sbps - lbps) / gap_bps, 2) if abs(gap_bps) > 1e-6 else 0.0}
        for s, a in s_acc.items() for sm_m, lg_m in ((a["sm_r"] + a["sm_u"], a["lg_r"] + a["lg_u"]),) for sbps, lbps in ((sm_m / 300.0 * 10_000.0, lg_m / 3000.0 * 10_000.0),)
    ), key=lambda r: r["gap_small_minus_large_bps_w0"], reverse=True)
    sum_sym_bps = round_clean(sum(r["gap_small_minus_large_bps_w0"] for r in sym_cmp), 2)
    by_atas, by_act, by_arm = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in em_items:
        by_atas[(r["arm"], r["tier"], r["action"], r["symbol"])].append(r); by_act[r["action"]].append(r); by_arm[r["arm"]].append(r)
    em_tr_cnt = sum(1 for t in dataset["trades"] if t.get("exit_reason") == "PruneEmergency")
    return {
        "m4ref_by_tier": {t: _cohort((t,)) for t in TIERS}, "m4ref_small_300": sm, "m4ref_large_3000": lg,
        "gap_small_minus_large": {
            "net_mtm_usd_raw_diff": round_clean(sm["net_mtm_usd"] - lg["net_mtm_usd"], 4), "net_mtm_usd_on_3000_basis": round_clean(10.0 * sm["net_mtm_usd"] - lg["net_mtm_usd"], 4),
            "pct_w0_gap_pp": gap_pp, "bps_w0_gap": gap_bps, "realized_pct_w0_gap_pp": round_clean(100.0 * sm["realized_net_usd"] / 300.0 - 100.0 * lg["realized_net_usd"] / 3000.0, 4),
            "open_upnl_pct_w0_gap_pp": round_clean(100.0 * sm["open_upnl_usd"] / 300.0 - 100.0 * lg["open_upnl_usd"] / 3000.0, 4),
            "trades_diff": sm["trades_closed"] - lg["trades_closed"], "open_slots_diff": sm["open_slots"] - lg["open_slots"], "l2a_count_diff": sm["l2a_count"] - lg["l2a_count"], "l2b_count_diff": sm["l2b_count"] - lg["l2b_count"],
        },
        "m4ref_symbol_gap_normalized_bps": sym_cmp,
        "m4ref_symbol_gap_reconciliation": {"sum_symbol_gap_bps": sum_sym_bps, "snapshot_gap_bps": gap_bps, "open_fee_fund_partial_residual_bps": round_clean(gap_bps - sum_sym_bps, 2)},
        "prune_emergency_audit": {
            "prune_action_emergency_count": len(em_items), "trades_prune_emergency_count": em_tr_cnt, "exact_1to1_match": len(em_items) == em_tr_cnt and len(pa_act) == len(em_items),
            "totals_all": _agg_em(em_items), "by_action": {k: _agg_em(v) for k, v in sorted(by_act.items())}, "by_arm": {k: _agg_em(v) for k, v in sorted(by_arm.items())},
            "by_arm_tier_action_symbol": [{"arm": k[0], "tier": k[1], "action": k[2], "symbol": k[3], **_agg_em(v)} for k, v in sorted(by_atas.items())],
            "h43_09_l5_stress_rule": "E0=actual+half_spread; E1=actual; E2=E1-clip*max(spr,5bp)*(clip/(0.20*min_L5)-1)/1e4 if clip>0.20*min_L5",
            "itemized_events": em_items,
        },
    }


def _audit_symbol_leaderboard_23(dataset: dict[str, Any], pa_emerg: list[dict[str, Any]]) -> dict[str, Any]:
    by_sym = dataset["market_1m"].get("by_symbol") or {}
    l5_map = {
        sym: (quantile(vals, 0.5, 2) or 0.0, round_clean(min(vals), 2) if vals else 0.0)
        for sym in ALL_OPERABLE_23
        for vals in ([min(_e8(b["min_bid_l5_e8"]), _e8(b["min_ask_l5_e8"])) for b in (by_sym.get(sym) or ()) if safe_int(b.get("min_bid_l5_e8")) > 0 and safe_int(b.get("min_ask_l5_e8")) > 0],)
    }
    pa_act = {(str(p.get("arm")), str(p.get("tier")), safe_int(p.get("trade_id"))): str(p.get("action") or "") for p in pa_emerg}
    near_liqs = [b for b in (dataset["events_by_type"].get("flight_blackbox_60s") or ()) if b.get("trigger") == "near_liq_10pct"]

    def _build(sym_list: tuple[str, ...], fam: str | None) -> list[dict[str, Any]]:
        acc = {s: {"tr": 0, "wi": 0, "re": 0.0, "op": 0, "up": 0.0, "lq": 0, "l2a": 0, "l2a_c": 0.0, "l2b": 0, "l2b_c": 0.0, "nl": 0, "arms": set()} for s in sym_list}
        for t in dataset["trades"]:
            s = str(t.get("symbol") or "")
            if s not in acc or (fam and t.get("family") != fam): continue
            a, net, er = acc[s], _e8(t.get("net_e8")), t.get("exit_reason")
            a["tr"] += 1; a["wi"] += int(net > 0.0); a["re"] += net; a["arms"].add(str(t.get("arm")))
            if er == "IsolatedLiquidation": a["lq"] += 1
            elif er == "PruneEmergency":
                act = pa_act.get((str(t.get("arm")), str(t.get("tier")), safe_int(t.get("trade_id"))))
                if act == "emergency_taker_close": a["l2a"] += 1; a["l2a_c"] += abs(net)
                elif act == "chronic_taker_close": a["l2b"] += 1; a["l2b_c"] += abs(net)
        for o in dataset["open_positions"]:
            if (s := str(o.get("symbol") or "")) in acc and (not fam or ARM_FAMILY.get(str(o.get("arm"))) == fam):
                acc[s]["op"] += 1; acc[s]["up"] += _e8(o.get("upnl_e8")); acc[s]["arms"].add(str(o.get("arm")))
        for b in near_liqs:
            if (s := str(b.get("symbol") or "")) in acc and (not fam or b.get("family") == fam): acc[s]["nl"] += 1
        rows = [
            {"symbol": s, "block": SYMBOL_BLOCK[s], "active_arms": na, "observed_arms": len(a["arms"]), "trades": a["tr"], "wins": a["wi"],
             "win_rate_pct": round_clean(100.0 * a["wi"] / max(a["tr"], 1), 3), "realized_net_usd": round_clean(a["re"], 4), "open_count": a["op"],
             "open_upnl_usd": round_clean(a["up"], 4), "total_mtm_usd": round_clean(mtm, 4), "mtm_per_active_arm_usd": round_clean(mtm / max(na, 1), 4),
             "liqs": a["lq"], "l2a_count": a["l2a"], "l2a_cost_usd": round_clean(a["l2a_c"], 4), "l2b_count": a["l2b"], "l2b_cost_usd": round_clean(a["l2b_c"], 4),
             "near_liq_count": a["nl"], "median_min_l5_usd": med_l5, "min_l5_usd": min_l5, "pct_of_negative_mtm_pool": 0.0}
            for s, a in acc.items()
            for mtm, na, (med_l5, min_l5) in ((a["re"] + a["up"], len(FAMILY_ARMS[fam]) if fam else _expected_arm_count(s), l5_map.get(s, (0.0, 0.0))),)
        ]
        npool = sum(abs(r["total_mtm_usd"]) for r in rows if r["total_mtm_usd"] < 0.0)
        for r in rows:
            if r["total_mtm_usd"] < 0.0 and npool > 0.0: r["pct_of_negative_mtm_pool"] = round_clean(100.0 * abs(r["total_mtm_usd"]) / npool, 2)
        return sorted(rows, key=lambda r: (r["total_mtm_usd"], r["symbol"]))

    def _blk(rows: list[dict[str, Any]], syms: set[str]) -> dict[str, Any]:
        sub = [r for r in rows if r["symbol"] in syms]
        tr, wi, mtm = sum(r["trades"] for r in sub), sum(r["wins"] for r in sub), sum(r["total_mtm_usd"] for r in sub)
        return {
            "symbols_count": len(sub), "trades": tr, "win_rate_pct": round_clean(100.0 * wi / max(tr, 1), 3),
            "realized_net_usd": round_clean(sum(r["realized_net_usd"] for r in sub), 4), "open_count": sum(r["open_count"] for r in sub),
            "open_upnl_usd": round_clean(sum(r["open_upnl_usd"] for r in sub), 4), "total_mtm_usd": round_clean(mtm, 4),
            "avg_mtm_per_symbol_usd": round_clean(mtm / max(len(sub), 1), 4), "sum_mtm_per_active_arm_usd": round_clean(sum(r["mtm_per_active_arm_usd"] for r in sub), 4),
            "liqs": sum(r["liqs"] for r in sub), "l2a_count": sum(r["l2a_count"] for r in sub), "l2a_cost_usd": round_clean(sum(r["l2a_cost_usd"] for r in sub), 4),
            "l2b_count": sum(r["l2b_count"] for r in sub), "l2b_cost_usd": round_clean(sum(r["l2b_cost_usd"] for r in sub), 4), "near_liq_count": sum(r["near_liq_count"] for r in sub),
        }

    all_r, m4_r = _build(ALL_OPERABLE_23, None), _build(UNIVERSE_18, "M4")
    s_m3, s_m5, s_m4o, s_u18 = set(M3_11), set(M5_HEAVY_EXTRA_6), set(M4_ONLY_6), set(UNIVERSE_18)
    all_defs = {"M3_11": s_m3, "M5_HEAVY_EXTRA_6": s_m5, "M5_EXTRA_5_EX_AAVE": s_m5 - {"AAVEUSDT"}, "M4_ONLY_6": s_m4o, "M4_ONLY_5_EX_STRK": s_m4o - {"STRKUSDT"}, "M4_ONLY_4_EX_STRK_PENDLE": s_m4o - {"STRKUSDT", "PENDLEUSDT"}, "UNIVERSE_18_WITH_STRK": s_u18, "UNIVERSE_18_WITHOUT_STRK": s_u18 - {"STRKUSDT"}, "UNIVERSE_18_EX_STRK_PENDLE": s_u18 - {"STRKUSDT", "PENDLEUSDT"}, "ALL_23": set(ALL_OPERABLE_23)}
    m4_defs = {"M3_11_in_M4": s_m3, "AAVE_in_M4": {"AAVEUSDT"}, "M4_ONLY_6_in_M4": s_m4o, "M4_ONLY_5_EX_STRK_in_M4": s_m4o - {"STRKUSDT"}, "M4_ONLY_4_EX_STRK_PENDLE_in_M4": s_m4o - {"STRKUSDT", "PENDLEUSDT"}, "UNIVERSE_18_WITH_STRK": s_u18, "UNIVERSE_18_WITHOUT_STRK": s_u18 - {"STRKUSDT"}, "UNIVERSE_18_EX_STRK_PENDLE": s_u18 - {"STRKUSDT", "PENDLEUSDT"}}
    return {
        "symbols_total": len(all_r), "negative_mtm_pool_all16_usd": round_clean(sum(abs(r["total_mtm_usd"]) for r in all_r if r["total_mtm_usd"] < 0.0), 4),
        "leaderboard_all_16_arms": all_r, "bottom_5_worst": all_r[:5], "top_5_best": list(reversed(all_r[-5:])),
        "universe_block_summary_all_16_arms": {k: _blk(all_r, v) for k, v in all_defs.items()},
        "m4_family_only": {"negative_mtm_pool_m4_usd": round_clean(sum(abs(r["total_mtm_usd"]) for r in m4_r if r["total_mtm_usd"] < 0.0), 4), "by_symbol": m4_r, "block_summary": {k: _blk(m4_r, v) for k, v in m4_defs.items()}},
    }


def run_mod_c(dataset: dict[str, Any]) -> dict[str, Any]:
    """Execute Q3: Universes 23/23, STRKUSDT double whiplash, 33 blackboxes & M4Ref Small vs Large gap."""
    pa_emerg = [p for p in (dataset["events_by_type"].get("prune_action") or ()) if p.get("rule") == "Emergency"]
    m1_ts = {sym: [b["ts_ns"] for b in bars] for sym, bars in (dataset["market_1m"].get("by_symbol") or {}).items()}
    return {
        "blackbox_and_strk_whiplash_autopsy": _audit_blackboxes_and_whiplash(dataset),
        "m4ref_small_vs_large_and_l2_audit": _audit_m4ref_gap_and_l2(dataset, pa_emerg, m1_ts),
        "symbol_leaderboard_23": _audit_symbol_leaderboard_23(dataset, pa_emerg),
    }
