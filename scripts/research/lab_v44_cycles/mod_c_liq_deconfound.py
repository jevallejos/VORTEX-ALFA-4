"""Module C: Forensic Liquidation Autopsy, M4 Causal Deconfounding & Insurance vs Edge."""

from __future__ import annotations

import math
from typing import Any

from . import CYCLE_V2_ARMS, E8, FAMILY_ARMS, REF_ARMS, TIER_W0_USD, TIERS
from .loader_v431 import opt_float, safe_float, safe_int

MIN_NS = 60_000_000_000
TIER_IDX: dict[str, int] = {t: i for i, t in enumerate(TIERS)}
M4_ZERO_LIQ_ARMS: tuple[str, ...] = ("M4Ref", "M4Target01", "M4Manual")
LIQ_THRESH_PCT = 19.445  # 1/5x (20%) - 0.5% MMR - 0.055% taker
METRICS: tuple[str, ...] = ("full_usd", "ex_liq_usd", "ex_liq_emerg_usd", "ex_strk_all_usd")


def _rf(val: Any, nd: int = 4) -> float:
    x = safe_float(val, 0.0)
    return round(x, nd) if math.isfinite(x) else 0.0


def _opt_rf(val: Any, nd: int = 4) -> float | None:
    x = opt_float(val)
    return round(x, nd) if x is not None and math.isfinite(x) else None


def _rel_m(ts_ns: int, t0_ns: int) -> float:
    return _rf((ts_ns - t0_ns) / float(MIN_NS), 2) if ts_ns > 0 and t0_ns > 0 else 0.0


def _near_bar(bars: list[dict[str, Any]], ts_ns: int) -> dict[str, Any] | None:
    return min(bars, key=lambda b: abs(b["ts_ns"] - ts_ns)) if bars else None


def _pct(old: float | None, new: float | None) -> float | None:
    return None if old is None or new is None or old <= 0.0 else _rf(100.0 * (new - old) / old, 4)


def _ret_bps(side: str, ent_e8: int, px_e8: int) -> float:
    return 0.0 if ent_e8 <= 0 else 10000.0 * ((ent_e8 - px_e8) if side == "Short" else (px_e8 - ent_e8)) / float(ent_e8)


def _open_at_ts(ds: dict[str, Any], arm: str, tier: str, ts_ns: int) -> list[tuple[str, str]]:
    out = [(str(t["symbol"]), str(t["side"])) for t in ds["trades"] if t["arm"] == arm and t["tier"] == tier and safe_int(t.get("first_fill_ts_ns")) < ts_ns < safe_int(t.get("close_ts_ns"))]
    out.extend((str(o["symbol"]), str(o["side"])) for o in (ds["latest_state"].get("open_positions") or ()) if o["arm"] == arm and o["tier"] == tier and safe_int(o.get("entry_ts_ns")) < ts_ns)
    return sorted(out)


def _summarize_blackbox(ds: dict[str, Any], t0_ns: int) -> dict[str, Any]:
    """Summarize 1Hz flight_blackbox_60s traces by trigger and verify 1:1 trade joins."""
    bbs = sorted(ds["events_by_type"].get("flight_blackbox_60s") or (), key=lambda e: (str(e.get("trigger")), str(e.get("arm")), TIER_IDX.get(str(e.get("tier")), 9), safe_int(e.get("trade_id"))))
    tbk, by_sym, by_trig = ds["trades_by_key"], ds["market_1m"]["by_symbol"], {}
    for ev in bbs:
        by_trig.setdefault(str(ev.get("trigger") or "unknown"), []).append(ev)
    trig_out: dict[str, Any] = {}
    for trig, recs in sorted(by_trig.items()):
        e0 = recs[0]
        samps = e0.get("samples") or []
        ent_e8, side, sym, ev_ts = safe_int(e0.get("entry_px_e8")), str(e0.get("side")), str(e0.get("symbol")), safe_int(e0.get("ts_ns"))
        rets = [_ret_bps(side, ent_e8, safe_int(s.get("mid_e8"))) for s in samps]
        dists = [max(0.0, LIQ_THRESH_PCT + r / 100.0) for r in rets]
        sprs = [safe_float(s.get("spread_bps")) for s in samps]
        bl1 = [safe_int(s.get("bid_l1_e8")) / E8 for s in samps]
        al1 = [safe_int(s.get("ask_l1_e8")) / E8 for s in samps]
        bars = by_sym.get(sym, [])
        bp, be = _near_bar(bars, ev_ts - MIN_NS), _near_bar(bars, ev_ts)
        l5_p = min(safe_int(bp["min_bid_l5_e8"]), safe_int(bp["min_ask_l5_e8"])) / E8 if bp else 0.0
        l5_e = min(safe_int(be["min_bid_l5_e8"]), safe_int(be["min_ask_l5_e8"])) / E8 if be else 0.0
        trig_out[trig] = {
            "events_count": len(recs), "ts_ns": ev_ts, "rel_min": _rel_m(ev_ts, t0_ns), "symbol": sym, "side": side,
            "all_1to1_trade_matched": all((str(r["arm"]), str(r["tier"]), safe_int(r["trade_id"])) in tbk for r in recs),
            "unique_sample_series": len({tuple((safe_int(s.get("sec_epoch")), safe_int(s.get("mid_e8"))) for s in (r.get("samples") or ())) for r in recs}),
            "event_mae_bps": _rf(e0.get("mae_bps"), 4), "event_dist_liq_pct": _rf(e0.get("dist_liq_pct"), 4), "sample_count": len(samps),
            "start_ret_bps": _rf(rets[0], 2) if rets else 0.0, "end_ret_bps": _rf(rets[-1], 2) if rets else 0.0,
            "min_ret_bps": _rf(min(rets), 2) if rets else 0.0, "max_ret_bps": _rf(max(rets), 2) if rets else 0.0,
            "start_dist_liq_pct": _rf(dists[0], 4) if dists else 0.0, "end_dist_liq_pct": _rf(dists[-1], 4) if dists else 0.0,
            "min_dist_liq_pct": _rf(min(dists), 4) if dists else 0.0, "max_dist_liq_pct": _rf(max(dists), 4) if dists else 0.0,
            "start_spread_bps": _rf(sprs[0], 3) if sprs else 0.0, "end_spread_bps": _rf(sprs[-1], 3) if sprs else 0.0,
            "max_spread_bps": _rf(max(sprs), 3) if sprs else 0.0,
            "max_sigma_60s_bps": _rf(max((safe_float(s.get("sigma_60s_bps")) for s in samps), default=0.0), 3),
            "max_hawkes_rho": _rf(max((safe_float(s.get("hawkes_rho")) for s in samps), default=0.0), 4),
            "l1_collapse_60s": {
                "bid_l1_start_usd": _rf(bl1[0], 2) if bl1 else 0.0, "bid_l1_end_usd": _rf(bl1[-1], 2) if bl1 else 0.0, "bid_l1_min_usd": _rf(min(bl1), 2) if bl1 else 0.0,
                "ask_l1_start_usd": _rf(al1[0], 2) if al1 else 0.0, "ask_l1_end_usd": _rf(al1[-1], 2) if al1 else 0.0, "ask_l1_min_usd": _rf(min(al1), 2) if al1 else 0.0,
            },
            "l5_collapse_60s_market_1m": {
                "min_l5_pre60s_usd": _rf(l5_p, 2), "min_l5_at_trigger_usd": _rf(l5_e, 2),
                "bid_l5_at_trigger_usd": _rf(safe_int(be["min_bid_l5_e8"]) / E8, 2) if be else 0.0,
                "ask_l5_at_trigger_usd": _rf(safe_int(be["min_ask_l5_e8"]) / E8, 2) if be else 0.0,
            },
            "matched_keys": [f"{r['arm']}:{r['tier']}:{safe_int(r['trade_id'])}" for r in recs],
        }
    return {"total_records": len(bbs), "all_1to1_trade_matched": all(v["all_1to1_trade_matched"] for v in trig_out.values()), "by_trigger": trig_out}


def _build_liq_autopsy(ds: dict[str, Any]) -> dict[str, Any]:
    """Build Section 1: 12-event liquidation autopsy, n_eff, BV-07-OI, and blackbox 1Hz traces."""
    t0_ns = safe_int(ds["meta"].get("first_ts_ns"))
    liq_evs = {(str(e["arm"]), str(e["tier"]), safe_int(e["trade_id"])): e for e in (ds["events_by_type"].get("liquidation") or ())}
    bb_trigs: dict[tuple[str, str, int], list[str]] = {}
    for e in ds["events_by_type"].get("flight_blackbox_60s") or ():
        bb_trigs.setdefault((str(e["arm"]), str(e["tier"]), safe_int(e["trade_id"])), []).append(str(e.get("trigger") or ""))
    liq_trades = sorted((t for t in ds["trades"] if t.get("exit_reason") == "IsolatedLiquidation"), key=lambda t: (str(t["arm"]), TIER_IDX.get(str(t["tier"]), 9), safe_int(t["trade_id"])))
    rows, buckets = [], {}
    for t in liq_trades:
        k = (str(t["arm"]), str(t["tier"]), safe_int(t["trade_id"]))
        e_ts, c_ts = safe_int(t.get("first_fill_ts_ns")), safe_int(t.get("close_ts_ns"))
        buckets.setdefault((str(t["symbol"]), str(t["side"]), c_ts // MIN_NS), []).append(t)
        rows.append({
            "arm": k[0], "tier": k[1], "symbol": str(t["symbol"]), "side": str(t["side"]), "trade_id": k[2],
            "entry_ts_ns": e_ts, "close_ts_ns": c_ts, "entry_rel_min": _rel_m(e_ts, t0_ns), "close_rel_min": _rel_m(c_ts, t0_ns),
            "hold_mins": _rf(safe_int(t.get("hold_ns")) / float(MIN_NS), 2), "entry_px": _rf(safe_int(t.get("entry_px_e8")) / E8, 6),
            "exit_px": _rf(safe_int(t.get("exit_px_e8")) / E8, 6), "fill_ratio": _rf(t.get("fill_ratio"), 4),
            "filled_notional_usd": _rf(safe_int(t.get("filled_notional_e8")) / E8, 4), "net_usd": _rf(safe_int(t.get("net_e8")) / E8, 4),
            "mae_bps": _rf(t.get("mae_bps"), 2), "mfe_bps": _rf(t.get("mfe_bps"), 2), "open_slots_before": safe_int(t.get("open_slots_before")),
            "bv03b": {f: _opt_rf(t.get(f), 2 if f.endswith("usd") else 4) for f in ("entry_tfi_10s", "entry_er_5m", "entry_sigma_15m_bps", "entry_btc_u_bps", "entry_same_l5_usd")},
            "bz01": {f: _opt_rf(t.get(f), 2) for f in ("best_upnl_after_max_mae_bps", "best_upnl_after_200bp_bps", "best_recovery_after_500bp_bps")},
            "sec_to_mae_200_bp": _opt_rf(t.get("sec_to_mae_200_bp"), 2), "sec_to_mae_500_bp": _opt_rf(t.get("sec_to_mae_500_bp"), 2),
            "sec_to_mae_945_bp": _opt_rf(t.get("sec_to_mae_945_bp"), 2), "sec_to_mae_1500_bp": _opt_rf(t.get("sec_to_mae_1500_bp"), 2),
            "liq_event_1to1_match": k in liq_evs, "blackbox_triggers": sorted(bb_trigs.get(k, [])),
        })
    unique_evs, bv07 = [], []
    for (sym, side, min_bkt), grp in sorted(buckets.items()):
        e_ts, c_ts = min(safe_int(t["first_fill_ts_ns"]) for t in grp), max(safe_int(t["close_ts_ns"]) for t in grp)
        unique_evs.append({
            "symbol": sym, "side": side, "close_min_bucket": min_bkt, "entry_ts_ns": e_ts, "close_ts_ns": c_ts,
            "entry_rel_min": _rel_m(e_ts, t0_ns), "close_rel_min": _rel_m(c_ts, t0_ns), "instances_count": len(grp),
            "arms": sorted({str(t["arm"]) for t in grp}), "total_loss_usd": _rf(sum(safe_int(t["net_e8"]) for t in grp) / E8, 4),
        })
        bars = ds["market_1m"]["by_symbol"].get(sym, [])
        b_e, b_c, b_15, b_60 = _near_bar(bars, e_ts), _near_bar(bars, c_ts), _near_bar(bars, e_ts - 15 * MIN_NS), _near_bar(bars, e_ts - 60 * MIN_NS)
        win = [b for b in bars if e_ts <= b["ts_ns"] <= c_ts] or ([b_e] if b_e else [])
        oi = lambda b: safe_int(b["close_oi_e8"]) / E8 if b and b.get("close_oi_e8") else None
        oi_e, oi_c = oi(b_e), oi(b_c)
        mb, ma = min((safe_int(b["min_bid_l5_e8"]) / E8 for b in win), default=0.0), min((safe_int(b["min_ask_l5_e8"]) / E8 for b in win), default=0.0)
        bv07.append({
            "symbol": sym, "side": side, "bars_in_window": len(win), "oi_at_entry": _opt_rf(oi_e, 2), "oi_at_liq": _opt_rf(oi_c, 2),
            "doi_entry_to_liq_pct": _pct(oi_e, oi_c), "doi_pre_15m_pct": _pct(oi(b_15), oi_e), "doi_pre_60m_pct": _pct(oi(b_60), oi_e),
            "max_sigma_60s_bps": _rf(max((safe_float(b["sigma_60s_bps"]) for b in win), default=0.0), 3),
            "max_spread_bps": _rf(max((safe_float(b["spread_bps"]) for b in win), default=0.0), 3),
            "max_spread_1m_bps": _rf(max((safe_float(b["spread_max_1m_bps"]) for b in win), default=0.0), 3),
            "min_bid_l5_usd": _rf(mb, 2), "min_ask_l5_usd": _rf(ma, 2), "min_l5_usd": _rf(min(mb, ma), 2),
        })
    return {
        "n_raw": len(rows), "n_eff": len(unique_evs), "total_liq_loss_usd": _rf(sum(r["net_usd"] for r in rows), 4),
        "unique_market_events": unique_evs, "events": rows, "bv07_oi_market_1m": bv07, "flight_blackbox_60s": _summarize_blackbox(ds, t0_ns),
    }


def _build_causal_deconfounding(ds: dict[str, Any], liq: dict[str, Any]) -> dict[str, Any]:
    """Build Section 2: M4 wave-by-wave causal deconfounding, L2A emergency audit & confuser proofs."""
    t0_ns = safe_int(ds["meta"].get("first_ts_ns"))
    u0 = liq["unique_market_events"][0] if liq["unique_market_events"] else {}
    sym, w1_ts, liq_ts = str(u0.get("symbol") or "STRKUSDT"), safe_int(u0.get("entry_ts_ns")), safe_int(u0.get("close_ts_ns"))
    w_lo, w_hi = w1_ts - 30 * MIN_NS, liq_ts + 30 * MIN_NS
    f3_loss = {r["tier"]: r["net_usd"] for r in liq["events"] if r["arm"] == "M4FortressV3"}

    pa_em = {(str(e["arm"]), str(e["tier"]), safe_int(e["trade_id"])): e for e in (ds["events_by_type"].get("prune_action") or ()) if e.get("rule") == "Emergency"}
    em_rows, em_by_arm = [], {}
    for t in sorted((x for x in ds["trades"] if x.get("exit_reason") == "PruneEmergency"), key=lambda x: (safe_int(x["close_ts_ns"]), str(x["arm"]), TIER_IDX.get(str(x["tier"]), 9))):
        k, net_u = (str(t["arm"]), str(t["tier"]), safe_int(t["trade_id"])), _rf(safe_int(t["net_e8"]) / E8, 4)
        pe, e_ts, c_ts = pa_em.get(k, {}), safe_int(t["first_fill_ts_ns"]), safe_int(t["close_ts_ns"])
        em_rows.append({
            "arm": k[0], "tier": k[1], "trade_id": k[2], "symbol": str(t["symbol"]), "side": str(t["side"]),
            "entry_ts_ns": e_ts, "close_ts_ns": c_ts, "entry_rel_min": _rel_m(e_ts, t0_ns), "close_rel_min": _rel_m(c_ts, t0_ns),
            "net_usd": net_u, "mae_bps": _rf(t.get("mae_bps"), 2), "rule": str(pe.get("rule") or t.get("prune_rule") or "Emergency"),
            "action": str(pe.get("action") or "emergency_taker_close"),
        })
        st = em_by_arm.setdefault(k[0], {"count": 0, "total_net_usd": 0.0, "tiers": []})
        st["count"] += 1
        st["total_net_usd"] = _rf(st["total_net_usd"] + net_u, 4)
        if k[1] not in st["tiers"]:
            st["tiers"].append(k[1])

    w2_ts = min((r["entry_ts_ns"] for r in em_rows if r["symbol"] == sym and abs(r["entry_ts_ns"] - w1_ts) > 5 * MIN_NS), default=0)
    mech = lambda rsn: "a_small_cycle_flush_escape" if rsn == "CycleTargetFlush" else ("b_prune_emergency_l2a" if rsn == "PruneEmergency" else rsn)
    zero_cls = []
    for arm in M4_ZERO_LIQ_ARMS:
        for tier in TIERS:
            st = [t for t in ds["trades"] if t["arm"] == arm and t["tier"] == tier and t["symbol"] == sym and t["side"] == "Short"]
            w1 = min((t for t in st if abs(safe_int(t["first_fill_ts_ns"]) - w1_ts) <= 10_000_000_000), key=lambda x: safe_int(x["first_fill_ts_ns"]), default=None)
            w2 = min((t for t in st if w2_ts > 0 and abs(safe_int(t["first_fill_ts_ns"]) - w2_ts) <= 10_000_000_000), key=lambda x: safe_int(x["first_fill_ts_ns"]), default=None)
            w1_n = _rf(safe_int(w1["net_e8"]) / E8, 4) if w1 else 0.0
            w2_o = _open_at_ts(ds, arm, tier, w2_ts) if w2_ts else []
            w2_m = mech(str(w2["exit_reason"])) if w2 else ("c_confuser_block_dir_drift_volcap" if arm == "M4Manual" else "d_prior_slot_divergence_short_cap")
            zero_cls.append({
                "arm": arm, "tier": tier, "wave1_mechanism": mech(str(w1["exit_reason"])) if w1 else "not_entered", "wave2_mechanism": w2_m,
                "wave1_trade_id": safe_int(w1["trade_id"]) if w1 else None, "wave1_entry_ts_ns": safe_int(w1["first_fill_ts_ns"]) if w1 else None,
                "wave1_close_ts_ns": safe_int(w1["close_ts_ns"]) if w1 else None, "wave1_close_rel_min": _rel_m(safe_int(w1["close_ts_ns"]), t0_ns) if w1 else None,
                "wave1_net_usd": w1_n, "wave1_mae_bps": _rf(w1["mae_bps"], 2) if w1 else None,
                "wave1_loss_avoided_vs_f3_usd": _rf(w1_n - f3_loss.get(tier, 0.0), 4) if w1 else None, "wave1_open_slots_before": safe_int(w1["open_slots_before"]) if w1 else None,
                "wave2_trade_id": safe_int(w2["trade_id"]) if w2 else None, "wave2_close_rel_min": _rel_m(safe_int(w2["close_ts_ns"]), t0_ns) if w2 else None,
                "wave2_net_usd": _rf(safe_int(w2["net_e8"]) / E8, 4) if w2 else 0.0,
                "wave2_open_slots_at_ts": len(w2_o), "wave2_open_shorts_at_ts": sum(1 for _, sd in w2_o if sd == "Short"),
            })

    snaps = {(str(s["arm"]), str(s["tier"])): s for s in (ds["latest_state"].get("snapshots") or ())}
    veto_rows = [
        {"arm": arm, "tier": tier, **{k: safe_int((snaps[(arm, tier)].get("veto_breakdown") or {}).get(k)) for k in ("vol_cap", "dir_drift", "storm_shield", "slot_cap")},
         "cycles_completed": safe_int(snaps[(arm, tier)].get("cycles_completed")), "liquidations_count": safe_int(snaps[(arm, tier)].get("liquidations_count"))}
        for arm in FAMILY_ARMS["M4"] for tier in TIERS
    ]
    sv_grp: dict[tuple[str, str, str, str], list[int]] = {}
    for e in ds["events_by_type"].get("shield_veto_signal") or ():
        sv_grp.setdefault((str(e["arm"]), str(e["symbol"]), str(e["layer"]), str(e["side"])), []).append(safe_int(e["ts_ns"]))
    sv_tl = [
        {"arm": a, "symbol": s_sym, "layer": lay, "side": sd, "count": len(tss), "first_ts_ns": tss[0], "last_ts_ns": tss[-1],
         "first_rel_min": _rel_m(tss[0], t0_ns), "last_rel_min": _rel_m(tss[-1], t0_ns),
         "pre_liq_count": sum(1 for x in tss if x < liq_ts),
         "post_liq_30m_cooldown_count": sum(1 for x in tss if liq_ts <= x <= w_hi), "post_cooldown_count": sum(1 for x in tss if x > w_hi)}
        for (a, s_sym, lay, sd), raw_ts in sorted(sv_grp.items()) for tss in (sorted(raw_ts),)
    ]
    m4_act = [
        {"arm": arm, "full_strk_trades": len(all_s),
         "win_strk_trades": sum(1 for t in all_s if safe_int(t["close_ts_ns"]) >= w_lo and safe_int(t["first_fill_ts_ns"]) <= w_hi),
         "win_cycle_flushes": sum(1 for e in (ds["events_by_type"].get("cycle_flush") or ()) if e["arm"] == arm and w_lo <= safe_int(e["ts_ns"]) <= w_hi),
         "win_strk_prunes": sum(1 for e in (ds["events_by_type"].get("prune_action") or ()) if e["arm"] == arm and e.get("symbol") == sym and w_lo <= safe_int(e["ts_ns"]) <= w_hi),
         "win_strk_shield_vetoes": sum(1 for e in (ds["events_by_type"].get("shield_veto_signal") or ()) if e["arm"] == arm and e.get("symbol") == sym and w_lo <= safe_int(e["ts_ns"]) <= w_hi),
         "strk_long_real_usd": _rf(sum(safe_int(t["net_e8"]) for t in all_s if t["side"] == "Long") / E8, 4),
         "strk_short_real_usd": _rf(sum(safe_int(t["net_e8"]) for t in all_s if t["side"] == "Short") / E8, 4),
         "strk_open_upnl_usd": _rf(sum(safe_int(o["upnl_e8"]) for o in (ds["latest_state"].get("open_positions") or ()) if o["arm"] == arm and o["symbol"] == sym) / E8, 4)}
        for arm in FAMILY_ARMS["M4"] for all_s in ([t for t in ds["trades"] if t["arm"] == arm and t["symbol"] == sym],)
    ]
    m4m_dd = next((x for x in sv_tl if x["arm"] == "M4Manual" and x["symbol"] == sym and x["layer"] == "dir_drift"), {})
    m4v3_dd = next((x for x in sv_tl if x["arm"] == "M4TargetV3" and x["symbol"] == sym and x["layer"] == "dir_drift"), {})
    return {
        "liquidated_symbols": sorted({e["symbol"] for e in liq["unique_market_events"]}),
        "primary_wave_window": {"symbol": sym, "side": str(u0.get("side") or "Short"), "entry_ts_ns": w1_ts, "liq_ts_ns": liq_ts, "wave2_entry_ts_ns": w2_ts, "window_start_ts_ns": w_lo, "window_end_ts_ns": w_hi, "entry_rel_min": _rel_m(w1_ts, t0_ns), "liq_rel_min": _rel_m(liq_ts, t0_ns), "wave2_entry_rel_min": _rel_m(w2_ts, t0_ns)},
        "zero_liq_arm_tier_classification": zero_cls,
        "prune_emergency_audit": {"total_count": len(em_rows), "total_cost_usd": _rf(sum(r["net_usd"] for r in em_rows), 4), "by_arm": em_by_arm, "events": em_rows},
        "confuser_matrix_m4": {
            "veto_breakdown_by_arm_tier": veto_rows, "shield_veto_timeline": sv_tl,
            "short_circuit_verification": {
                "held_strk_window_m4f3_v3_v4_rel_min": [_rel_m(w1_ts, t0_ns), _rel_m(liq_ts, t0_ns)],
                "m4_manual_wave1_flush_rel_min": [r["wave1_close_rel_min"] for r in zero_cls if r["arm"] == "M4Manual"],
                "m4_manual_volcap_events_rel_min": [x["first_rel_min"] for x in sv_tl if x["arm"] == "M4Manual" and x["symbol"] == sym and x["layer"] == "vol_cap"],
                "m4_manual_strk_dd_window_rel_min": [m4m_dd.get("first_rel_min"), m4m_dd.get("last_rel_min")],
                "m4_manual_strk_dd_split": {"pre_liq_short_circuited_on_liq_arms": m4m_dd.get("pre_liq_count", 0), "during_30m_post_liq_cooldown": m4m_dd.get("post_liq_30m_cooldown_count", 0), "post_cooldown_matching_v3_v4": m4m_dd.get("post_cooldown_count", 0)},
                "m4_target_v3_v4_strk_dd_window_rel_min": [m4v3_dd.get("first_rel_min"), m4v3_dd.get("last_rel_min")],
                "m4_target_v3_v4_first_post_liq_reentry_rel_min": _rel_m(min((safe_int(t["first_fill_ts_ns"]) for t in ds["trades"] if t["arm"] == "M4TargetV3" and t["symbol"] == sym and safe_int(t["first_fill_ts_ns"]) > liq_ts), default=0), t0_ns),
            },
        },
        "m4_window_activity_summary": m4_act,
        "prior_slot_divergence": {
            "wave1_all_24_arm_tiers_open_slots_before_zero": all(safe_int(t["open_slots_before"]) == 0 for t in ds["trades"] if t["family"] == "M4" and t["symbol"] == sym and t["side"] == "Short" and abs(safe_int(t["first_fill_ts_ns"]) - w1_ts) <= 10_000_000_000),
            "wave2_m4ref_open_shorts_by_tier": {r["tier"]: {"open_slots": r["wave2_open_slots_at_ts"], "open_shorts": r["wave2_open_shorts_at_ts"], "entered_wave2": r["wave2_trade_id"] is not None} for r in zero_cls if r["arm"] == "M4Ref"},
        },
    }


def _build_insurance_vs_edge(ds: dict[str, Any]) -> dict[str, Any]:
    """Build Section 3: Full / Ex-Liq / Ex-Liq-and-Emergency / Ex-STRK-All + slot unblocking."""
    snaps = {(str(s["arm"]), str(s["tier"])): s for s in (ds["latest_state"].get("snapshots") or ())}
    tr_at: dict[tuple[str, str], list[dict[str, Any]]] = {}
    op_at: dict[tuple[str, str], list[dict[str, Any]]] = {}
    fl_at: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for t in ds["trades"]:
        tr_at.setdefault((str(t["arm"]), str(t["tier"])), []).append(t)
    for o in ds["latest_state"].get("open_positions") or ():
        op_at.setdefault((str(o["arm"]), str(o["tier"])), []).append(o)
    for f in ds["events_by_type"].get("cycle_flush") or ():
        fl_at.setdefault((str(f["arm"]), str(f["tier"])), []).append(f)

    fams_out, slot_summary = {}, {}
    fkeys = (*METRICS, "liq_net_usd", "emerg_net_usd", "strk_real_usd", "strk_open_usd", "tp_usd", "flush_net_usd", "flush_red_cost_usd", "flush_taker_fee_usd", "flush_gross_usd")
    ckeys = ("tp_count", "flush_count", "slot_veto_signal_cnt", "slot_cap_vetoes", "vetoes_caused_while_open")
    for fam in ("M3", "M5", "M4"):
        arms = FAMILY_ARMS[fam]
        ref_arm, cv2_arm = next(a for a in arms if a in REF_ARMS), next(a for a in arms if a in CYCLE_V2_ARMS)
        by_arm: dict[str, Any] = {}
        for arm in arms:
            per_tier, agg, cnt = {}, {k: 0.0 for k in fkeys}, {k: 0 for k in ckeys}
            for tier in TIERS:
                s, trs, ops, fls = snaps[(arm, tier)], tr_at.get((arm, tier), []), op_at.get((arm, tier), []), fl_at.get((arm, tier), [])
                full = safe_int(s.get("equity_mtm_e8")) / E8 - TIER_W0_USD[tier]
                liq_n = sum(safe_int(t["net_e8"]) for t in trs if t.get("exit_reason") == "IsolatedLiquidation") / E8
                em_n = sum(safe_int(t["net_e8"]) for t in trs if t.get("exit_reason") == "PruneEmergency") / E8
                s_real = sum(safe_int(t["net_e8"]) for t in trs if t.get("symbol") == "STRKUSDT") / E8
                s_open = sum(safe_int(o["upnl_e8"]) for o in ops if o.get("symbol") == "STRKUSDT") / E8
                tp_trs = [t for t in trs if t.get("exit_reason") == "TakeProfitSv"]
                td = {
                    "full_usd": _rf(full, 4), "ex_liq_usd": _rf(full - liq_n, 4), "ex_liq_emerg_usd": _rf(full - liq_n - em_n, 4),
                    "ex_strk_all_usd": _rf(full - s_real - s_open, 4), "liq_net_usd": _rf(liq_n, 4), "emerg_net_usd": _rf(em_n, 4),
                    "strk_real_usd": _rf(s_real, 4), "strk_open_usd": _rf(s_open, 4), "tp_count": len(tp_trs),
                    "tp_usd": _rf(sum(safe_int(t["net_e8"]) for t in tp_trs) / E8, 4), "flush_count": len(fls),
                    "flush_net_usd": _rf(sum(safe_int(t["net_e8"]) for t in trs if t.get("exit_reason") == "CycleTargetFlush") / E8, 4),
                    "flush_red_cost_usd": _rf(sum(safe_int(f.get("actual_red_cost_e8")) for f in fls) / E8, 4),
                    "flush_taker_fee_usd": _rf(sum(safe_int(f.get("taker_fee_paid_at_flush_e8")) for f in fls) / E8, 4),
                    "flush_gross_usd": _rf(sum(safe_int(f.get("flush_gross_e8")) for f in fls) / E8, 4),
                    "slot_veto_signal_cnt": ds["slot_veto_counts"].get((arm, tier), 0),
                    "slot_cap_vetoes": safe_int((s.get("veto_breakdown") or {}).get("slot_cap")),
                    "vetoes_caused_while_open": sum(safe_int(t.get("vetoes_caused_while_open")) for t in trs),
                }
                per_tier[tier] = td
                for k in fkeys:
                    agg[k] += td[k]
                for k in ckeys:
                    cnt[k] += td[k]
            by_arm[arm] = {"agg_4tier": {**{k: _rf(v, 4) for k, v in agg.items()}, **cnt}, "per_tier": per_tier}

        def _pw(base: str) -> dict[str, Any]:
            ba, bt = by_arm[base]["agg_4tier"], by_arm[base]["per_tier"]
            return {
                a: {"agg_4tier": {f"delta_{m}": _rf(by_arm[a]["agg_4tier"][m] - ba[m], 4) for m in METRICS},
                    "per_tier": {t: {f"delta_{m}": _rf(by_arm[a]["per_tier"][t][m] - bt[t][m], 4) for m in METRICS} for t in TIERS}}
                for a in arms if a != base
            }

        b_ref, b_cv2 = by_arm[ref_arm]["agg_4tier"], by_arm[cv2_arm]["agg_4tier"]
        slot_summary[fam] = {
            a: {"slot_cap_vetoes": ag["slot_cap_vetoes"], "slot_cap_vs_ref_pct": _pct(float(b_ref["slot_cap_vetoes"]), float(ag["slot_cap_vetoes"])),
                "slot_veto_signal_cnt": ag["slot_veto_signal_cnt"], "vetoes_caused_while_open": ag["vetoes_caused_while_open"],
                "tp_count": ag["tp_count"], "tp_usd": ag["tp_usd"], "extra_tp_vs_ref_usd": _rf(ag["tp_usd"] - b_ref["tp_usd"], 4),
                "extra_tp_vs_cv2_usd": _rf(ag["tp_usd"] - b_cv2["tp_usd"], 4), "flush_net_usd": ag["flush_net_usd"],
                "flush_red_cost_usd": ag["flush_red_cost_usd"], "flush_taker_fee_usd": ag["flush_taker_fee_usd"],
                "extra_tp_vs_ref_plus_flush_net_usd": _rf((ag["tp_usd"] - b_ref["tp_usd"]) + ag["flush_net_usd"], 4),
                "extra_tp_vs_cv2_plus_flush_net_usd": _rf((ag["tp_usd"] - b_cv2["tp_usd"]) + ag["flush_net_usd"], 4)}
            for a in arms for ag in (by_arm[a]["agg_4tier"],)
        }
        fams_out[fam] = {"ref_arm": ref_arm, "cycle_v2_arm": cv2_arm, "by_arm": by_arm, "pairwise_vs_ref": _pw(ref_arm), "pairwise_vs_cycle_v2": _pw(cv2_arm)}
    return {"families": fams_out, "slot_unblocking_summary": slot_summary}


def run_mod_c(dataset: dict[str, Any]) -> dict[str, Any]:
    """Run Module C: Liquidation Autopsy, M4 Causal Deconfounding & Insurance vs Edge."""
    liq_autopsy = _build_liq_autopsy(dataset)
    return {
        "module": "mod_c_liq_deconfound",
        "liq_autopsy": liq_autopsy,
        "causal_deconfounding": _build_causal_deconfounding(dataset, liq_autopsy),
        "insurance_vs_edge": _build_insurance_vs_edge(dataset),
    }
