"""Agente 1 — Wave 3 L2A STRK, 30m Cooldown & M4F3/V3/V4 Survivor Forensics (88.79h)."""

from __future__ import annotations

import bisect
from collections import defaultdict
from typing import Any

from . import E8, H43_09_FORMULA, eval_h43_09_e2_stress, usd_e8

try:
    from lab_v44_master42h import ARM_FAMILY, M3_11, M4_ONLY_6, M5_HEAVY_EXTRA_6, TIER_CLIP_USD, TIERS, UNIVERSE_18
    from lab_v44_master42h.loader_42h import ns_to_iso, quantile, round_clean, safe_float, safe_int
    from lab_v44_pruning_audit import L2_DISABLED_ARMS, L2_ENABLED_ARMS, THIN_SYMBOLS
except ImportError:
    from scripts.research.lab_v44_master42h import ARM_FAMILY, M3_11, M4_ONLY_6, M5_HEAVY_EXTRA_6, TIER_CLIP_USD, TIERS, UNIVERSE_18
    from scripts.research.lab_v44_master42h.loader_42h import ns_to_iso, quantile, round_clean, safe_float, safe_int
    from scripts.research.lab_v44_pruning_audit import L2_DISABLED_ARMS, L2_ENABLED_ARMS, THIN_SYMBOLS

ALL_23, U18_SET = frozenset(M3_11) | frozenset(M5_HEAVY_EXTRA_6) | frozenset(M4_ONLY_6), frozenset(UNIVERSE_18)
LIQ_BPS, LIQ_PCT, WAVE_GAP_NS, SUBWAVE_GAP_NS, COOLDOWN_MIN, W0_4T_E8 = 1944.5, 19.445, 21_600_000_000_000, 1_800_000_000_000, 30.0, 3300 * E8
SIBLINGS_L2A_OFF, PEERS_L2A_ON = ("M4FortressV3", "M4TargetV3", "M4TargetV4"), ("M4Ref", "M4Target01")
STRESS_KEYS = ("arm", "tier", "trade_id", "symbol", "side", "close_iso", "exit_notional_e8", "exit_notional_usd", "bv01_exit_l5_e8", "exit_opp_l5_e8", "min_exit_l5_e8", "min_exit_l5_usd", "clip_to_l5_ratio", "extra_bps", "breach_gt_20pct", "breach_gt_100pct", "e0_e8", "e1_e8", "e2_e8", "slip_e8", "e0_usd", "e1_usd", "e2_usd", "slip_usd", "monotonic_e0_ge_e1_ge_e2")
L2B_EV_KEYS = ("arm", "tier", "trade_id", "symbol", "side", "close_iso", "e0_e8", "e1_e8", "e2_e8", "e0_usd", "e1_usd", "e2_usd", "cf_outcome", "cf_net_e8", "cf_net_usd", "saved_vs_cf_e1_e8", "saved_vs_cf_e1_usd")
TAIL_SLICE_KEYS = ("l2a_count", "l2a_e1_e8", "l2a_e1_usd", "l2b_count", "l2b_e1_e8", "l2b_e1_usd", "isolated_liq_count", "isolated_liq_net_e8", "isolated_liq_net_usd", "total_tail_cost_e1_e8", "total_tail_cost_e1_usd", "combined_l2_vs_cf_saved_e1_e8", "combined_l2_vs_cf_saved_e1_usd")


def _to_e8(usd_val: Any) -> int: return int(round(safe_float(usd_val) * E8))
def _pct_chg(a: int, b: int) -> float | None: return round_clean(100.0 * (b - a) / a, 4) if a > 0 else None


def _nearest(bars: list[dict[str, Any]], ts: list[int], t_ns: int) -> dict[str, Any] | None:
    if not bars or t_ns <= 0: return None
    i = bisect.bisect_left(ts, t_ns)
    return (bars[0] if i <= 0 else bars[-1]) if (i <= 0 or i >= len(bars)) else (bars[i - 1] if (t_ns - ts[i - 1]) <= (ts[i] - t_ns) else bars[i])


def _liq_dists(side: str, epx: int, eof_px: int, mae_bps: float) -> tuple[float, float]:
    sign = 1 if side == "Long" else -1
    now_pct = max(0.0, LIQ_PCT + sign * (eof_px - epx) / epx * 100.0) if (epx > 0 and eof_px > 0) else 0.0
    return round_clean(now_pct, 4), round_clean(max(0.0, LIQ_PCT - mae_bps / 100.0), 4)


def _market_cf(tr: dict[str, Any], bars: list[dict[str, Any]], ts: list[int]) -> dict[str, Any]:
    epx, qty = safe_int(tr.get("entry_px_e8")), safe_int(tr.get("qty_e8"))
    fee_in, fund, cns = safe_int(tr.get("fee_in_e8")), safe_int(tr.get("funding_e8")), safe_int(tr.get("close_ts_ns"))
    sign, tp_bps = (1 if str(tr.get("side") or "") == "Long" else -1), max(safe_float(tr.get("tp_target_bps"), 10.0), 1.0)
    if epx <= 0 or qty <= 0 or not bars:
        n0 = safe_int(tr.get("net_e8"))
        return {"outcome": "NO_DATA", "cf_net_e8": n0, "cf_net_usd": usd_e8(n0), "max_adv_bps": 0.0, "max_fav_bps": 0.0}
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
    return {"outcome": oc, "cf_net_e8": cf_e8, "cf_net_usd": usd_e8(cf_e8), "max_adv_bps": round_clean(m_adv, 2), "max_fav_bps": round_clean(m_fav if m_fav > -1e8 else 0.0, 2)}


def _cluster_bb_waves(bbs: list[dict[str, Any]]) -> int:
    by_pos: dict[tuple[str, str, int], tuple[str, str, int]] = {}
    for b in bbs:
        k = (str(b.get("arm") or ""), str(b.get("tier") or ""), safe_int(b.get("trade_id")))
        if k not in by_pos or b.get("trigger") == "near_liq_10pct":
            by_pos[k] = (str(b.get("symbol") or ""), str(b.get("side") or ""), safe_int(b.get("ts_ns")))
    by_ss: dict[tuple[str, str], list[int]] = defaultdict(list)
    for sym, side, tns in by_pos.values():
        by_ss[(sym, side)].append(tns)
    waves = 0
    for ts_vals in by_ss.values():
        last = -1
        for t in sorted(ts_vals):
            waves += int(last < 0 or (t - last) > WAVE_GAP_NS)
            last = t
    return waves


def _eval_pa_row(p: dict[str, Any], tr: dict[str, Any] | None, by_sym: dict[str, list[dict[str, Any]]], m1_ts: dict[str, list[int]], ts_cap: int | None = None) -> dict[str, Any]:
    arm, tier, tid = str(p.get("arm") or ""), str(p.get("tier") or ""), safe_int(p.get("trade_id"))
    act, sym, side = str(p.get("action") or ""), str(p.get("symbol") or ""), str(p.get("side") or "")
    cls, tr_d = ("L2A" if act == "emergency_taker_close" else ("L2B" if act == "chronic_taker_close" else "UNKNOWN")), (tr or {})
    cns = safe_int(tr_d.get("close_ts_ns")) or safe_int(p.get("ts_ns"))
    ens = safe_int(tr_d.get("first_fill_ts_ns")) or safe_int(tr_d.get("order_sent_ts_ns")) or safe_int(tr_d.get("signal_ts_ns"))
    e1, fo_raw = (safe_int(tr_d.get("net_e8")) if tr else -safe_int(p.get("cost_e8"))), (safe_int(tr_d.get("fee_out_e8")) if tr else 0)
    fo = max(0, fo_raw)
    e0, qty, xpx = e1 + fo, safe_int(tr_d.get("qty_e8")), safe_int(tr_d.get("exit_px_e8"))
    ex_not = (qty * xpx // E8) if (qty > 0 and xpx > 0) else (safe_int(tr_d.get("filled_notional_e8")) or safe_int(tr_d.get("effective_clip_e8")) or _to_e8(TIER_CLIP_USD.get(tier, 0.0)))
    b_all, t_all = by_sym.get(sym) or [], m1_ts.get(sym) or []
    cut = bisect.bisect_right(t_all, ts_cap) if ts_cap is not None else len(t_all)
    bars, tsl = b_all[:cut], t_all[:cut]
    bar = _nearest(bars, tsl, cns)
    bv01_l5, opp_l5 = (safe_int(bar.get("min_bid_l5_e8" if side == "Long" else "min_ask_l5_e8")) if bar else 0), safe_int(tr_d.get("exit_opp_l5_e8"))
    min_l5 = min((v for v in (bv01_l5, opp_l5) if v > 0), default=0)
    ratio, xbps, slip, b20, b100 = eval_h43_09_e2_stress(ex_not, min_l5)
    e2, cf = e1 - slip, _market_cf(tr_d, bars, tsl)
    g, fi, fu = safe_int(tr_d.get("gross_e8")), safe_int(tr_d.get("fee_in_e8")), safe_int(tr_d.get("funding_e8"))
    return {
        "class": cls, "action": act, "arm": arm, "family": ARM_FAMILY.get(arm, ""), "tier": tier, "trade_id": tid, "symbol": sym, "side": side,
        "matched": tr is not None, "sign_conv_ok": (tr is not None and (g - fi - fo_raw - fu == e1) and fo_raw >= 0),
        "entry_ts_ns": ens, "entry_iso": ns_to_iso(ens), "close_ts_ns": cns, "close_iso": ns_to_iso(cns), "fee_out_e8": fo,
        "e0_e8": e0, "e1_e8": e1, "e2_e8": e2, "slip_e8": slip, "e0_usd": usd_e8(e0), "e1_usd": usd_e8(e1), "e2_usd": usd_e8(e2), "slip_usd": usd_e8(slip),
        "exit_notional_e8": ex_not, "exit_notional_usd": usd_e8(ex_not, 2), "bv01_exit_l5_e8": bv01_l5, "exit_opp_l5_e8": opp_l5, "min_exit_l5_e8": min_l5, "min_exit_l5_usd": usd_e8(min_l5, 2),
        "clip_to_l5_ratio": round_clean(ratio, 5), "extra_bps": round_clean(xbps, 3), "breach_gt_20pct": b20, "breach_gt_100pct": b100, "monotonic_e0_ge_e1_ge_e2": (e0 >= e1 >= e2),
        "mae_bps": round_clean(safe_float(p.get("mae_bps")), 3), "dist_liq_pct": round_clean(safe_float(p.get("dist_liq_pct")), 4),
        "cf_outcome": cf["outcome"], "cf_net_e8": cf["cf_net_e8"], "cf_net_usd": cf["cf_net_usd"], "cf_max_adv_bps": cf["max_adv_bps"], "cf_max_fav_bps": cf["max_fav_bps"],
        "saved_vs_cf_e1_e8": e1 - cf["cf_net_e8"], "saved_vs_cf_e1_usd": usd_e8(e1 - cf["cf_net_e8"]), "saved_vs_cf_e2_e8": e2 - cf["cf_net_e8"], "saved_vs_cf_e2_usd": usd_e8(e2 - cf["cf_net_e8"]),
    }


def _agg_pa(rows: list[dict[str, Any]]) -> dict[str, Any]:
    e0, e1, e2, sl, cf = sum(r["e0_e8"] for r in rows), sum(r["e1_e8"] for r in rows), sum(r["e2_e8"] for r in rows), sum(r["slip_e8"] for r in rows), sum(r["cf_net_e8"] for r in rows)
    return {
        "count": len(rows), "e0_e8": e0, "e1_e8": e1, "e2_e8": e2, "slip_e8": sl, "e0_usd": usd_e8(e0), "e1_usd": usd_e8(e1), "e2_usd": usd_e8(e2), "slip_usd": usd_e8(sl),
        "breaches_gt_20pct": sum(int(r["breach_gt_20pct"]) for r in rows), "breaches_gt_100pct": sum(int(r["breach_gt_100pct"]) for r in rows),
        "max_clip_to_l5_ratio": round_clean(max((r["clip_to_l5_ratio"] for r in rows), default=0.0), 5),
        "monotonic_e0_ge_e1_ge_e2": (e0 >= e1 >= e2) and all(r["monotonic_e0_ge_e1_ge_e2"] for r in rows),
        "hit_tp_cnt": sum(int(r["cf_outcome"] == "HIT_TP") for r in rows), "liquidated_cnt": sum(int(r["cf_outcome"] == "LIQUIDATED") for r in rows),
        "open_eof_cnt": sum(int(r["cf_outcome"] == "OPEN_EOF_MTM") for r in rows), "cf_net_e8": cf, "cf_net_usd": usd_e8(cf),
        "saved_vs_cf_e1_e8": e1 - cf, "saved_vs_cf_e1_usd": usd_e8(e1 - cf), "saved_vs_cf_e2_e8": e2 - cf, "saved_vs_cf_e2_usd": usd_e8(e2 - cf),
    }


def _sec1_blackboxes(ds: dict[str, Any], ts63: int) -> dict[str, Any]:
    bbs, tbk, obk = ds["events_by_type"].get("flight_blackbox_60s") or [], ds["trades_by_key"], ds["open_pos_by_key"]
    prior, new = [b for b in bbs if safe_int(b.get("ts_ns")) <= ts63], [b for b in bbs if safe_int(b.get("ts_ns")) > ts63]
    events, grp = [], defaultdict(list)
    for b in sorted(new, key=lambda x: (safe_int(x.get("ts_ns")), str(x.get("arm")), str(x.get("tier")), safe_int(x.get("trade_id")))):
        k = (str(b.get("arm") or ""), str(b.get("tier") or ""), safe_int(b.get("trade_id")))
        tr, op = tbk.get(k), obk.get(k)
        er = str((tr or {}).get("exit_reason") or "")
        oc = "LIQUIDATED" if (b.get("trigger") == "isolated_liquidation" or er == "IsolatedLiquidation") else ("PRUNED_L2A" if er == "PruneEmergency" else ("CLOSED_OTHER" if tr else ("SURVIVED_OPEN_LS01" if op else "UNKNOWN")))
        ev = {"ts_ns": safe_int(b.get("ts_ns")), "ts_iso": ns_to_iso(safe_int(b.get("ts_ns"))), "arm": k[0], "tier": k[1], "trade_id": k[2], "symbol": str(b.get("symbol") or ""), "side": str(b.get("side") or ""), "trigger": str(b.get("trigger") or ""), "outcome": oc, "mae_bps": round_clean(safe_float(b.get("mae_bps")), 3), "dist_liq_pct": round_clean(safe_float(b.get("dist_liq_pct")), 4)}
        events.append(ev)
        grp[f"{ev['symbol']}|{ev['side']}|{ev['trigger']}"].append(ev)
    eden = [e for e in events if e["symbol"] != "STRKUSDT"]
    return {
        "ts63_ns": ts63, "ts63_iso": ns_to_iso(ts63), "prior_count": len(prior), "new_count": len(new), "total_count": len(bbs),
        "new_liquidations_count": sum(int(e["outcome"] == "LIQUIDATED") for e in events),
        "near_liq_prior": sum(int(b.get("trigger") == "near_liq_10pct") for b in prior), "near_liq_total": sum(int(b.get("trigger") == "near_liq_10pct") for b in bbs),
        "by_symbol_side_trigger": {k: {"count": len(v), "arms": sorted({x["arm"] for x in v}), "tiers": sorted({x["tier"] for x in v}), "first_ts_iso": v[0]["ts_iso"], "last_ts_iso": v[-1]["ts_iso"], "outcomes": sorted({x["outcome"] for x in v})} for k, v in sorted(grp.items())},
        "first_non_strk_near_liq": {"count": len(eden), "symbols": sorted({e["symbol"] for e in eden}), "first_ts_iso": eden[0]["ts_iso"] if eden else "", "arms": sorted({e["arm"] for e in eden}), "liquidations": sum(int(e["outcome"] == "LIQUIDATED") for e in eden)},
        "events": events,
    }


def _sec5_survivors(ds: dict[str, Any], m63: dict[str, Any], m88: dict[str, Any], ts63: int, eof_px: int, new_l2a: list[dict[str, Any]]) -> dict[str, Any]:
    sb = (ds["market_1m"].get("by_symbol") or {}).get("STRKUSDT") or []
    bars63 = [b for b in sb if b["ts_ns"] <= ts63]
    px63 = safe_int(bars63[-1]["close_mid_e8"]) if bars63 else 0
    snaps88 = {(str(s.get("arm")), str(s.get("tier"))): safe_int(s.get("equity_mtm_e8")) for s in (ds["latest_state"].get("snapshots") or ())}
    ls63 = (((m63.get("mod_c_universe_strk_l2a") or {}).get("blackbox_and_strk_whiplash_autopsy") or {}).get("live_open_survivors_ls01") or {}).get("positions") or []
    ls63_arm: dict[str, int] = defaultdict(int)
    for p in ls63:
        if p.get("symbol") == "STRKUSDT": ls63_arm[str(p.get("arm") or "")] += _to_e8(p.get("upnl_usd"))
    r2_88 = ((((m88.get("mod_f_synthesis_stats") or {}).get("evolution_19h_to_cur") or {}).get("r2_19h_to_cur") or {}).get("current") or {}).get("arms_4tier_summary") or {}

    def _arm_row(arm: str, is_sib: bool) -> dict[str, Any]:
        e63_e8, e88_e8 = -W0_4T_E8, -W0_4T_E8
        for t in TIERS:
            ser = ds["regime_series"].get((arm, t)) or []
            e63_e8 += ser[max(0, bisect.bisect_right([x[1] for x in ser], ts63) - 1)][2] if ser else 0
            e88_e8 += snaps88.get((arm, t), ser[-1][2] if ser else 0)
        ops = sorted([o for o in ds["open_positions"] if o.get("arm") == arm and o.get("symbol") == "STRKUSDT"], key=lambda o: TIERS.index(str(o.get("tier"))) if o.get("tier") in TIERS else 9)
        pos_list = [
            {"tier": str(o.get("tier") or ""), "trade_id": safe_int(o.get("trade_id")), "side": side, "entry_iso": ns_to_iso(safe_int(o.get("entry_ts_ns"))), "entry_px_e8": epx, "eof_px_e8": eof_px, "upnl_e8": up, "upnl_usd": usd_e8(up), "mae_bps": round_clean(mae, 3), "liq_dist_now_pct": now_d, "min_dist_liq_pct": min_d}
            for o in ops for side, epx, mae, up in ((str(o.get("side") or ""), safe_int(o.get("entry_px_e8")), safe_float(o.get("mae_bps")), safe_int(o.get("upnl_e8"))),) for now_d, min_d in (_liq_dists(side, epx, eof_px, mae),)
        ]
        up88_e8 = sum(p["upnl_e8"] for p in pos_list)
        if arm in ls63_arm:
            up63_e8, src63 = ls63_arm[arm], "m63_live_open_survivors_ls01"
        else:
            src63 = "ts63_market_1m_close_mid_mark"
            up63_e8 = sum((1 if o.get("side") == "Long" else -1) * (px63 - safe_int(o.get("entry_px_e8"))) * safe_int(o.get("qty_e8")) // E8 for o in ops if safe_int(o.get("entry_ts_ns")) <= ts63)
            up63_e8 += sum((1 if tr.get("side") == "Long" else -1) * (px63 - safe_int(tr.get("entry_px_e8"))) * safe_int(tr.get("qty_e8")) // E8 for tr in ds["trades"] if tr.get("arm") == arm and tr.get("symbol") == "STRKUSDT" and (safe_int(tr.get("first_fill_ts_ns")) or safe_int(tr.get("order_sent_ts_ns")) or safe_int(tr.get("signal_ts_ns"))) <= ts63 < safe_int(tr.get("close_ts_ns")))
        w3_e1 = sum(r["e1_e8"] for r in new_l2a if r["arm"] == arm)
        new_liqs = sum(1 for tr in ds["trades"] if tr.get("arm") == arm and tr.get("exit_reason") == "IsolatedLiquidation" and safe_int(tr.get("close_ts_ns")) > ts63)
        return {
            "l2a_enabled": arm in L2_ENABLED_ARMS, "l2a_disabled": arm in L2_DISABLED_ARMS, "open_count": len(pos_list), "liqs_count": new_liqs, "cum_liqs_88h": safe_int((r2_88.get(arm) or {}).get("liqs")),
            "max_mae_bps": round_clean(max((p["mae_bps"] for p in pos_list), default=0.0), 3), "min_dist_liq_pct": round_clean(min((p["min_dist_liq_pct"] for p in pos_list), default=0.0), 4) if pos_list else None,
            "min_liq_dist_now_pct": round_clean(min((p["liq_dist_now_pct"] for p in pos_list), default=0.0), 4) if pos_list else None,
            "e_mtm_63h_e8": e63_e8, "e_mtm_63h_usd": usd_e8(e63_e8), "e_mtm_88h_e8": e88_e8, "e_mtm_88h_usd": usd_e8(e88_e8),
            "delta_e_mtm_63_to_88_e8": e88_e8 - e63_e8, "delta_e_mtm_63_to_88_usd": usd_e8(e88_e8 - e63_e8),
            "strk_upnl_63h_e8": up63_e8, "strk_upnl_63h_usd": usd_e8(up63_e8), "strk_upnl_63h_source": src63, "strk_upnl_88h_e8": up88_e8, "strk_upnl_88h_usd": usd_e8(up88_e8),
            "delta_strk_upnl_63_to_88_e8": up88_e8 - up63_e8, "delta_strk_upnl_63_to_88_usd": usd_e8(up88_e8 - up63_e8),
            "wave3_l2a_realized_e1_e8": w3_e1, "wave3_l2a_realized_e1_usd": usd_e8(w3_e1),
            "surviving_20261224_long_all4t": (is_sib and len(pos_list) == 4 and all(p["side"] == "Long" and p["entry_iso"].startswith("2026-12-24") for p in pos_list)), "positions": pos_list,
        }

    sibs, peers = {a: _arm_row(a, True) for a in SIBLINGS_L2A_OFF}, {a: _arm_row(a, False) for a in PEERS_L2A_ON}
    mean_sib = int(round(sum(s["delta_e_mtm_63_to_88_e8"] for s in sibs.values()) / max(len(sibs), 1)))
    return {
        "strk_eof_close_mid_e8": eof_px, "l2a_off_siblings": sibs, "l2a_on_peers": peers,
        "contrast_summary": {
            "siblings_total_open_longs": sum(s["open_count"] for s in sibs.values()), "siblings_new_liqs_63_to_88": sum(s["liqs_count"] for s in sibs.values()),
            "siblings_mean_delta_e_mtm_e8": mean_sib, "siblings_mean_delta_e_mtm_usd": usd_e8(mean_sib),
            "siblings_vs_m4ref_delta_e8": mean_sib - peers["M4Ref"]["delta_e_mtm_63_to_88_e8"], "siblings_vs_m4ref_delta_usd": usd_e8(mean_sib - peers["M4Ref"]["delta_e_mtm_63_to_88_e8"]),
            "siblings_vs_m4target01_delta_e8": mean_sib - peers["M4Target01"]["delta_e_mtm_63_to_88_e8"], "siblings_vs_m4target01_delta_usd": usd_e8(mean_sib - peers["M4Target01"]["delta_e_mtm_63_to_88_e8"]),
        },
    }


def _sec6_cooldown(ds: dict[str, Any], new_l2a: list[dict[str, Any]], eof_px: int) -> dict[str, Any]:
    slots, delays, tot_cl, tot_cl_e8, tot_op_e8, tot_mtm_e8, open_all = [], [], 0, 0, 0, 0, []
    for (arm, tier), r in sorted({(x["arm"], x["tier"]): x for x in new_l2a}.items()):
        cns = r["close_ts_ns"]
        cl = sorted(((ets, tr) for tr in ds["trades"] if tr.get("arm") == arm and tr.get("tier") == tier and tr.get("symbol") == "STRKUSDT" and (ets := safe_int(tr.get("first_fill_ts_ns")) or safe_int(tr.get("order_sent_ts_ns")) or safe_int(tr.get("signal_ts_ns"))) > cns), key=lambda x: x[0])
        ops = sorted(((safe_int(o.get("entry_ts_ns")), o) for o in ds["open_positions"] if o.get("arm") == arm and o.get("tier") == tier and o.get("symbol") == "STRKUSDT" and safe_int(o.get("entry_ts_ns")) > cns), key=lambda x: x[0])
        firsts = [(ets, str(tr.get("side") or "")) for ets, tr in cl[:1]] + [(ets, str(o.get("side") or "")) for ets, o in ops[:1]]
        f_ts, f_side = min(firsts, key=lambda x: x[0]) if firsts else (0, "")
        d_min = round_clean((f_ts - cns) / 60_000_000_000.0, 3) if f_ts > 0 else None
        if d_min is not None: delays.append(d_min)
        cl_net = sum(safe_int(t.get("net_e8")) for _, t in cl)
        tot_cl += len(cl); tot_cl_e8 += cl_net
        op_rows = []
        for ets, o in ops:
            up, mae = safe_int(o.get("upnl_e8")), safe_float(o.get("mae_bps"))
            mtm = up - safe_int(o.get("open_fee_e8")) - safe_int(o.get("open_fund_e8"))
            now_d, min_d = _liq_dists(str(o.get("side") or ""), safe_int(o.get("entry_px_e8")), eof_px, mae)
            tot_op_e8 += up; tot_mtm_e8 += mtm
            item = {"arm": arm, "tier": tier, "trade_id": safe_int(o.get("trade_id")), "side": str(o.get("side") or ""), "entry_ts_ns": ets, "entry_iso": ns_to_iso(ets), "delay_after_l2a_min": round_clean((ets - cns) / 60_000_000_000.0, 3), "entry_px_e8": safe_int(o.get("entry_px_e8")), "upnl_e8": up, "upnl_usd": usd_e8(up), "open_mtm_e8": mtm, "open_mtm_usd": usd_e8(mtm), "mae_bps": round_clean(mae, 3), "liq_dist_now_pct": now_d, "min_dist_liq_pct": min_d}
            op_rows.append(item); open_all.append(item)
        slots.append({"arm": arm, "tier": tier, "l2a_trade_id": r["trade_id"], "l2a_close_ts_ns": cns, "l2a_close_iso": r["close_iso"], "first_reentry_iso": ns_to_iso(f_ts), "first_reentry_side": f_side, "first_reentry_delay_min": d_min, "cooldown_30m_respected": (d_min is None or d_min >= COOLDOWN_MIN), "closed_count": len(cl), "closed_net_e8": cl_net, "closed_net_usd": usd_e8(cl_net), "open_count": len(op_rows), "open_positions": op_rows})
    ret0814 = [o for o in open_all if o["side"] == "Long" and o["entry_iso"].startswith("2026-12-27T08:14:11")]
    return {
        "cooldown_threshold_min": COOLDOWN_MIN, "slots_audited": len(slots), "min_reentry_delay_mins": round_clean(min(delays), 3) if delays else None,
        "median_reentry_delay_mins": quantile(delays, 0.5, 3), "cooldown_30m_respected": all(d >= COOLDOWN_MIN for d in delays),
        "post_cooldown_closed_count": tot_cl, "post_cooldown_closed_net_e8": tot_cl_e8, "post_cooldown_closed_net_usd": usd_e8(tot_cl_e8),
        "post_cooldown_open_count": len(open_all), "post_cooldown_open_long_count": sum(int(o["side"] == "Long") for o in open_all), "post_cooldown_open_short_count": sum(int(o["side"] == "Short") for o in open_all),
        "post_cooldown_open_upnl_e8": tot_op_e8, "post_cooldown_open_upnl_usd": usd_e8(tot_op_e8), "post_cooldown_net_mtm_e8": tot_cl_e8 + tot_mtm_e8, "post_cooldown_net_mtm_usd": usd_e8(tot_cl_e8 + tot_mtm_e8),
        "retrapped_0814z_long_highlight": {"count": len(ret0814), "t1000_positions": [o for o in ret0814 if o["tier"] == "Tier1000"], "all_0814z_positions": ret0814, "sum_upnl_e8": sum(o["upnl_e8"] for o in ret0814), "sum_upnl_usd": usd_e8(sum(o["upnl_e8"] for o in ret0814))},
        "by_arm_tier": slots,
    }


def _sec7_neff_l2b(ds: dict[str, Any], ts63: int, m1_ts: dict[str, list[int]], new_l2b: list[dict[str, Any]], p88: dict[str, Any]) -> dict[str, Any]:
    p2 = p88.get("mod_p2_prune_emergency") or {}
    bb_sec, s3 = p2.get("flow_velocity_blackbox_discrimination") or {}, p2.get("universe_decomposition_and_scar_lock_f08") or {}
    l2b_cf, bbs = s3.get("l2b_chronic_counterfactual_eof") or {}, ds["events_by_type"].get("flight_blackbox_60s") or []
    eden_bbs = [b for b in bbs if b.get("symbol") == "EDENUSDT"]
    eden_ts = min((safe_int(b.get("ts_ns")) for b in eden_bbs), default=0)
    ebars, etsl = (ds["market_1m"].get("by_symbol") or {}).get("EDENUSDT") or [], m1_ts.get("EDENUSDT") or []
    om, ot, op = (safe_int(x.get("close_oi_e8")) if x else 0 for x in (_nearest(ebars, etsl, eden_ts - 3_600_000_000_000), _nearest(ebars, etsl, eden_ts), _nearest(ebars, etsl, eden_ts + 900_000_000_000)))
    eden_wave = next((w for w in (bb_sec.get("waves") or ()) if w.get("symbol") == "EDENUSDT"), {})
    samps = [s for b in eden_bbs for s in (b.get("samples") or ())]
    l1s = [v for s in samps for v in (safe_int(s.get("bid_l1_e8")), safe_int(s.get("ask_l1_e8"))) if v > 0]
    prior_l2b = sum(1 for p in (ds["events_by_type"].get("prune_action") or ()) if p.get("rule") == "Emergency" and p.get("action") == "chronic_taker_close" and safe_int(p.get("ts_ns")) <= ts63)
    new_saved = sum(r["saved_vs_cf_e1_e8"] for r in new_l2b)
    return {
        "n_eff_63h": _cluster_bb_waves([b for b in bbs if safe_int(b.get("ts_ns")) <= ts63]), "n_eff_88h": safe_int(bb_sec.get("n_eff_physical_waves")),
        "n_eff_uncensored_88h": safe_int((bb_sec.get("epistemic_validation") or {}).get("n_eff_uncensored")),
        "status": str((bb_sec.get("epistemic_validation") or {}).get("status") or "UNDERPOWERED_N_EFF_LT_5"),
        "eden_wave_summary": {
            "wave_id": str(eden_wave.get("wave_id") or "EDENUSDT_Long_Wave1"), "symbol": "EDENUSDT", "side": "Long", "blackbox_count": len(eden_bbs),
            "liquidations_count": safe_int(eden_wave.get("liquidated_cnt")), "survived_count": safe_int(eden_wave.get("survived_cnt")), "first_trigger_iso": ns_to_iso(eden_ts),
            "arms": sorted({str(b.get("arm") or "") for b in eden_bbs}), "tiers": sorted({str(b.get("tier") or "") for b in eden_bbs}),
            "bv07_oi": {"oi_m60_e8": om, "oi_trig_e8": ot, "oi_p15_e8": op, "d_oi_m60_to_trig_pct": _pct_chg(om, ot), "d_oi_trig_to_p15_pct": _pct_chg(ot, op), "d_oi_m60_to_p15_pct": _pct_chg(om, op)},
            "features_1hz": {"peak_spread_bps": round_clean(max(safe_float(s.get("spread_bps")) for s in samps), 4) if samps else None, "peak_sigma_60s_bps": round_clean(max(safe_float(s.get("sigma_60s_bps")) for s in samps), 4) if samps else None, "min_l1_e8": min(l1s) if l1s else 0, "min_l1_usd": usd_e8(min(l1s), 2) if l1s else None, "peak_hawkes_rho": round_clean(max(safe_float(s.get("hawkes_rho")) for s in samps), 4) if samps else None, "median_wave_features": eden_wave.get("median_features") or {}},
        },
        "l2b_63h_count": prior_l2b, "l2b_88h_count": safe_int(l2b_cf.get("count")), "l2b_new_count": len(new_l2b),
        "l2b_new_events": [{k: r[k] for k in L2B_EV_KEYS} for r in new_l2b], "l2b_new_saved_vs_cf_e1_e8": new_saved, "l2b_new_saved_vs_cf_e1_usd": usd_e8(new_saved),
        "l2b_liqs_avoided": safe_int(l2b_cf.get("cf_hit_liq")), "l2b_e1_e8": safe_int(l2b_cf.get("e1_e8")), "l2b_e1_usd": usd_e8(safe_int(l2b_cf.get("e1_e8"))),
        "l2b_saved_vs_cf_e1_e8": safe_int(l2b_cf.get("saved_vs_cf_e1_e8")), "l2b_saved_vs_cf_e1_usd": usd_e8(safe_int(l2b_cf.get("saved_vs_cf_e1_e8"))),
        "f08_status": str((s3.get("verdicts") or {}).get("F08_STATUS") or "F08_CONFIRMED_EX_STRK_BLIND_L2_HURTS_ZERO_LIQS"),
    }


def _sec8_r3_u1(ds: dict[str, Any], m63: dict[str, Any], m88: dict[str, Any], p88: dict[str, Any]) -> dict[str, Any]:
    mc88 = m88.get("mod_c_universe_strk_l2a") or {}
    slb = mc88.get("symbol_leaderboard_23") or {}
    lb_all, lb_m4 = slb.get("leaderboard_all_16_arms") or [], (slb.get("m4_family_only") or {}).get("by_symbol") or []

    def _sl(rows: list[dict[str, Any]], allowed: frozenset[str]) -> dict[str, Any]:
        sub = [r for r in rows if str(r.get("symbol") or "") in allowed]
        re_e8, up_e8 = sum(_to_e8(r.get("realized_net_usd")) for r in sub), sum(_to_e8(r.get("open_upnl_usd")) for r in sub)
        return {"symbols_count": len(sub), "trades": sum(safe_int(r.get("trades")) for r in sub), "realized_net_e8": re_e8, "realized_net_usd": usd_e8(re_e8), "open_upnl_e8": up_e8, "open_upnl_usd": usd_e8(up_e8), "total_mtm_e8": re_e8 + up_e8, "total_mtm_usd": usd_e8(re_e8 + up_e8), "liqs": sum(safe_int(r.get("liqs")) for r in sub), "l2a_count": sum(safe_int(r.get("l2a_count")) for r in sub), "l2b_count": sum(safe_int(r.get("l2b_count")) for r in sub)}

    sym_arm: dict[tuple[str, str], int] = defaultdict(int)
    for t in ds["trades"]: sym_arm[(str(t.get("arm") or ""), str(t.get("symbol") or ""))] += safe_int(t.get("net_e8"))
    for o in ds["open_positions"]: sym_arm[(str(o.get("arm") or ""), str(o.get("symbol") or ""))] += safe_int(o.get("upnl_e8")) - safe_int(o.get("open_fee_e8")) - safe_int(o.get("open_fund_e8"))
    pmap = {str(r.get("pair_id") or ""): r for r in ((m88.get("mod_f_synthesis_stats") or {}).get("global_inference_pairs") or ())}
    pairs_out = {}
    for pid, a, b in (("M4Ref-M3Ref", "M4Ref", "M3Ref"), ("M4F3-M3V2", "M4FortressV3", "M3CycleV2")):
        pr = pmap.get(pid) or {}
        full_e8, strk_e8, thin_e8 = _to_e8(pr.get("delta_e_mtm_usd")), sym_arm[(a, "STRKUSDT")] - sym_arm[(b, "STRKUSDT")], sum(sym_arm[(a, s)] - sym_arm[(b, s)] for s in THIN_SYMBOLS)
        pairs_out[pid] = {"full_e8": full_e8, "full_usd": usd_e8(full_e8), "ex_strk_e8": full_e8 - strk_e8, "ex_strk_usd": usd_e8(full_e8 - strk_e8), "ex_thin_e8": full_e8 - thin_e8, "ex_thin_usd": usd_e8(full_e8 - thin_e8), "strk_contrib_e8": strk_e8, "strk_contrib_usd": usd_e8(strk_e8), "thin_contrib_e8": thin_e8, "thin_contrib_usd": usd_e8(thin_e8), "t_nw_lag6": round_clean(safe_float(pr.get("t_nw_lag6")), 4), "p_nw_lag6": round_clean(safe_float(pr.get("p_nw_lag6")), 6), "passes_t_crit_lag6": bool(pr.get("passes_t_crit_lag6"))}
    p2_sl = ((p88.get("mod_p2_prune_emergency") or {}).get("universe_decomposition_and_scar_lock_f08") or {}).get("by_slice") or {}
    g88, g63 = mc88.get("m4ref_small_vs_large_and_l2_audit") or {}, ((m63.get("mod_c_universe_strk_l2a") or {}).get("m4ref_small_vs_large_and_l2_audit") or {})
    sg88, sg63 = next((r for r in (g88.get("m4ref_symbol_gap_normalized_bps") or ()) if r.get("symbol") == "STRKUSDT"), {}), next((r for r in (g63.get("m4ref_symbol_gap_normalized_bps") or ()) if r.get("symbol") == "STRKUSDT"), {})
    gap88, gap63 = g88.get("gap_small_minus_large") or {}, g63.get("gap_small_minus_large") or {}
    return {
        "ALL_23": {"Full": _sl(lb_all, ALL_23), "Ex-STRK": _sl(lb_all, ALL_23 - {"STRKUSDT"}), "Ex-THIN": _sl(lb_all, ALL_23 - THIN_SYMBOLS)},
        "UNIVERSE_18": {"m4_family": {"Full": _sl(lb_m4, U18_SET), "Ex-STRK": _sl(lb_m4, U18_SET - {"STRKUSDT"}), "Ex-THIN": _sl(lb_m4, U18_SET - THIN_SYMBOLS)}, "all_16_arms": {"Full": _sl(lb_all, U18_SET), "Ex-STRK": _sl(lb_all, U18_SET - {"STRKUSDT"}), "Ex-THIN": _sl(lb_all, U18_SET - THIN_SYMBOLS)}},
        "pairs_88h": pairs_out, "tail_costs_by_slice": {k: {f: v.get(f) for f in TAIL_SLICE_KEYS} for k, v in p2_sl.items()},
        "m4ref_small_vs_large_gap": {"small_pct_w0": round_clean(safe_float((g88.get("m4ref_small_300") or {}).get("pct_w0")), 4), "large_pct_w0": round_clean(safe_float((g88.get("m4ref_large_3000") or {}).get("pct_w0")), 4), "pct_w0_gap_pp": round_clean(safe_float(gap88.get("pct_w0_gap_pp")), 4), "bps_w0_gap": round_clean(safe_float(gap88.get("bps_w0_gap")), 2), "net_mtm_on_3000_basis_e8": _to_e8(gap88.get("net_mtm_usd_on_3000_basis")), "net_mtm_on_3000_basis_usd": round_clean(safe_float(gap88.get("net_mtm_usd_on_3000_basis")), 4), "strk_gap_bps_w0": round_clean(safe_float(sg88.get("gap_small_minus_large_bps_w0")), 2), "strk_gap_share_pct": round_clean(safe_float(sg88.get("gap_share_pct")), 2), "m63_bps_w0_gap": round_clean(safe_float(gap63.get("bps_w0_gap")), 2), "m63_strk_gap_share_pct": round_clean(safe_float(sg63.get("gap_share_pct")), 2)},
    }


def run_mod_w3_l2a_strk(ds: dict[str, Any], m63: dict[str, Any], m88: dict[str, Any], p88: dict[str, Any]) -> dict[str, Any]:
    """Execute Agente 1 forensic audit: Wave 3 L2A STRK, 30m Cooldown & M4F3/V3/V4 survivors."""
    ts63, by_sym, tbk = safe_int((m63.get("meta") or {}).get("ts_ns")), ds["market_1m"].get("by_symbol") or {}, ds["trades_by_key"]
    m1_ts = {sym: [b["ts_ns"] for b in bars] for sym, bars in by_sym.items()}
    pa_em = [p for p in (ds["events_by_type"].get("prune_action") or ()) if p.get("rule") == "Emergency"]
    new_pa = sorted([p for p in pa_em if safe_int(p.get("ts_ns")) > ts63], key=lambda x: (safe_int(x.get("ts_ns")), str(x.get("arm")), str(x.get("tier"))))
    new_rows = [_eval_pa_row(p, tbk.get((str(p.get("arm") or ""), str(p.get("tier") or ""), safe_int(p.get("trade_id")))), by_sym, m1_ts) for p in new_pa]
    new_l2a, new_l2b = [r for r in new_rows if r["class"] == "L2A"], [r for r in new_rows if r["class"] == "L2B"]
    prior_l2a = [p for p in pa_em if safe_int(p.get("ts_ns")) <= ts63 and p.get("action") == "emergency_taker_close"]
    p63_rows = [_eval_pa_row(p, tbk.get((str(p.get("arm") or ""), str(p.get("tier") or ""), safe_int(p.get("trade_id")))), by_sym, m1_ts, ts_cap=ts63) for p in prior_l2a]
    p88_rows = [_eval_pa_row(p, tbk.get((str(p.get("arm") or ""), str(p.get("tier") or ""), safe_int(p.get("trade_id")))), by_sym, m1_ts) for p in prior_l2a]
    unm = sum(int(not r["matched"]) for r in new_rows)
    pe_all, pe_new = sum(1 for t in ds["trades"] if t.get("exit_reason") == "PruneEmergency"), sum(1 for t in ds["trades"] if t.get("exit_reason") == "PruneEmergency" and safe_int(t.get("close_ts_ns")) > ts63)
    t0_w3 = min((r["close_ts_ns"] for r in new_l2a), default=0)
    w3a, w3b = [r for r in new_l2a if (r["close_ts_ns"] - t0_w3) < SUBWAVE_GAP_NS], [r for r in new_l2a if (r["close_ts_ns"] - t0_w3) >= SUBWAVE_GAP_NS]
    agg_w3, agg_63, agg_reval, agg_88 = _agg_pa(new_l2a), _agg_pa(p63_rows), _agg_pa(p88_rows), _agg_pa(p88_rows + new_l2a)
    p88_l2a = ((p88.get("mod_p2_prune_emergency") or {}).get("l2a_vs_l2b_strict_audit") or {}).get("L2A") or {}
    eof_strk_px = safe_int((by_sym.get("STRKUSDT") or [{}])[-1].get("close_mid_e8"))
    return {
        "new_blackboxes_63_to_88": _sec1_blackboxes(ds, ts63),
        "new_prune_actions_63_to_88": {"total_new": len(new_rows), "new_l2a_count": len(new_l2a), "new_l2b_count": len(new_l2b), "tid02_exact_1to1": (len(pa_em) == pe_all and len(new_rows) == pe_new and unm == 0), "unmatched_count": unm, "sign_convention_verified": all(r["sign_conv_ok"] for r in new_rows), "L2A": agg_w3, "L2B": _agg_pa(new_l2b), "combined": _agg_pa(new_rows), "itemized": new_rows},
        "wave3_strk_chronology": {
            "epistemic_tag": "[EMPIRICAL_REAL_88H]",
            "empirical_side_correction": "All +8 Wave 3 L2A triggers (6 at 05:48:09Z sub-wave 3A + 2 at 06:38:16Z sub-wave 3B) were STRKUSDT Short during a short-squeeze rally, NOT Long; post-30m-cooldown re-entries first scalped Short profitably before getting re-trapped in STRKUSDT Long at 08:14:11Z.",
            "wave3_side_counts": {"Short": sum(int(r["side"] == "Short") for r in new_l2a), "Long": sum(int(r["side"] == "Long") for r in new_l2a)},
            "by_subwave": {"wave3a_0548z": _agg_pa(w3a), "wave3b_0638z": _agg_pa(w3b)}, "by_arm": {a: _agg_pa([r for r in new_l2a if r["arm"] == a]) for a in PEERS_L2A_ON}, "wave3_total": agg_w3,
            "cumulative_l2a_sign_flip": {"at_63h_n15": agg_63, "prior_n15_revalued_at_88h": agg_reval, "wave3_delta_n8": agg_w3, "at_88h_n23": agg_88, "sign_flipped_positive_to_negative": (agg_63["saved_vs_cf_e1_e8"] > 0 and agg_88["saved_vs_cf_e1_e8"] < 0), "p88_crosscheck": {"p88_count": safe_int(p88_l2a.get("count")), "p88_e1_e8": safe_int(p88_l2a.get("e1_e8")), "p88_saved_vs_cf_e1_e8": safe_int(p88_l2a.get("saved_vs_market_cf_e1_e8")), "exact_match_e1_e8": (agg_88["e1_e8"] == safe_int(p88_l2a.get("e1_e8"))), "exact_match_saved_e1_e8": (agg_88["saved_vs_cf_e1_e8"] == safe_int(p88_l2a.get("saved_vs_market_cf_e1_e8")))}},
        },
        "wave3_e0_e1_e2_l5_stress": {"formula": H43_09_FORMULA, "wave3_l2a_count": len(new_l2a), "e0_e8": agg_w3["e0_e8"], "e1_e8": agg_w3["e1_e8"], "e2_e8": agg_w3["e2_e8"], "slip_e8": agg_w3["slip_e8"], "e0_usd": agg_w3["e0_usd"], "e1_usd": agg_w3["e1_usd"], "e2_usd": agg_w3["e2_usd"], "slip_usd": agg_w3["slip_usd"], "monotonic_pass": agg_w3["monotonic_e0_ge_e1_ge_e2"], "breaches_gt_20pct": agg_w3["breaches_gt_20pct"], "breaches_gt_100pct": agg_w3["breaches_gt_100pct"], "max_clip_to_l5_ratio": agg_w3["max_clip_to_l5_ratio"], "per_event": [{k: r[k] for k in STRESS_KEYS} for r in new_l2a]},
        "paired_survivors_m4f3_v3_v4": _sec5_survivors(ds, m63, m88, ts63, eof_strk_px, new_l2a),
        "cooldown_30m_reentry_autopsy": _sec6_cooldown(ds, new_l2a, eof_strk_px),
        "n_eff_and_l2b_f08_update": _sec7_neff_l2b(ds, ts63, m1_ts, new_l2b, p88),
        "r3_u1_ex_strk_ex_thin_88h": _sec8_r3_u1(ds, m63, m88, p88),
    }
