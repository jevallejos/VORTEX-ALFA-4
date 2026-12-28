"""Agent 1 — 112.44h Liquidations (+17), near10 (44->90), L2A/L2B, M3Ref & 23-Symbol Forensics."""

from __future__ import annotations

import bisect
from collections import defaultdict
from typing import Any

from . import E8, H43_09_FORMULA, eval_h43_09_e2_stress, sanitize_json, usd_e8

try:
    from lab_v44_master42h import ALL_OPERABLE_23, ARM_FAMILY, FAMILY_ARMS, M3_11, M5_HEAVY_17, SYMBOL_BLOCK, TIER_CLIP_USD, TIER_W0_USD, TIERS, UNIVERSE_18
    from lab_v44_master42h.loader_42h import ns_to_iso, round_clean, safe_float, safe_int
    from lab_v44_pruning_audit import L2_ENABLED_ARMS, THIN_SYMBOLS
except ImportError:
    from scripts.research.lab_v44_master42h import ALL_OPERABLE_23, ARM_FAMILY, FAMILY_ARMS, M3_11, M5_HEAVY_17, SYMBOL_BLOCK, TIER_CLIP_USD, TIER_W0_USD, TIERS, UNIVERSE_18
    from scripts.research.lab_v44_master42h.loader_42h import ns_to_iso, round_clean, safe_float, safe_int
    from scripts.research.lab_v44_pruning_audit import L2_ENABLED_ARMS, THIN_SYMBOLS

ALL_23_SET, M3_SET, M5_SET, U18_SET = frozenset(ALL_OPERABLE_23), frozenset(M3_11), frozenset(M5_HEAVY_17), frozenset(UNIVERSE_18)
LIQ_ADVERSE_BPS, LIQ_ADVERSE_PCT, WAVE_GAP_NS = 1944.5, 19.445, 21_600_000_000_000
W0_TIER_E8 = {t: int(round(v * E8)) for t, v in TIER_W0_USD.items()}
W0_4T_E8 = sum(W0_TIER_E8.values())
L2_TRACKED_ARMS = ("M3Ref", "M3Target01", "M5HeavyRef", "M5HeavyTarget01", "M4Ref", "M4Target01")
EV_ITEM_KEYS = ("class", "arm", "tier", "trade_id", "symbol", "side", "entry_iso", "close_iso", "mae_bps", "dist_liq_pct", "e0_e8", "e1_e8", "e2_e8", "slip_e8", "e0_usd", "e1_usd", "e2_usd", "slip_usd", "clip_to_l5_ratio", "cf_outcome", "cf_net_e8", "cf_net_usd", "saved_vs_cf_e1_e8", "saved_vs_cf_e1_usd", "saved_vs_cf_e2_e8", "saved_vs_cf_e2_usd")


def _entry_ts(tr: dict[str, Any]) -> int: return safe_int(tr.get("first_fill_ts_ns")) or safe_int(tr.get("order_sent_ts_ns")) or safe_int(tr.get("signal_ts_ns"))
def _pos_key(rec: dict[str, Any]) -> tuple[str, str, int]: return (str(rec.get("arm") or ""), str(rec.get("tier") or ""), safe_int(rec.get("trade_id")))


def _nearest_bar(bars: list[dict[str, Any]], ts: list[int], t_ns: int) -> dict[str, Any] | None:
    if not bars or t_ns <= 0: return None
    i = bisect.bisect_left(ts, t_ns)
    return (bars[0] if i <= 0 else bars[-1]) if (i <= 0 or i >= len(bars)) else (bars[i - 1] if (t_ns - ts[i - 1]) <= (ts[i] - t_ns) else bars[i])


def _cluster_waves(rows: list[dict[str, Any]], ts_key: str) -> list[tuple[str, list[dict[str, Any]]]]:
    by_ss: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in rows: by_ss[(str(r["symbol"]), str(r["side"]))].append(r)
    out: list[tuple[str, list[dict[str, Any]]]] = []
    for (sym, side), grp in sorted(by_ss.items()):
        cls: list[list[dict[str, Any]]] = []
        for r in sorted(grp, key=lambda x: safe_int(x[ts_key])):
            cls.append([r]) if (not cls or (safe_int(r[ts_key]) - safe_int(cls[-1][-1][ts_key])) > WAVE_GAP_NS) else cls[-1].append(r)
        out.extend((f"{sym}_{side}_Wave{i}", cl) for i, cl in enumerate(cls, 1))
    return out


def _market_cf(tr: dict[str, Any], bars: list[dict[str, Any]], ts: list[int]) -> dict[str, Any]:
    epx, qty = safe_int(tr.get("entry_px_e8")), safe_int(tr.get("qty_e8"))
    fee_in, fund, cns = safe_int(tr.get("fee_in_e8")), safe_int(tr.get("funding_e8")), safe_int(tr.get("close_ts_ns"))
    sign, tp_bps = (1 if str(tr.get("side") or "") == "Long" else -1), max(safe_float(tr.get("tp_target_bps"), 10.0), 1.0)
    if epx <= 0 or qty <= 0 or not bars:
        n0 = safe_int(tr.get("net_e8"))
        return {"outcome": "NO_DATA", "cf_net_e8": n0, "cf_net_usd": usd_e8(n0)}
    liq_px, tp_px = int(round(epx * (1.0 - sign * LIQ_ADVERSE_BPS / 10_000.0))), int(round(epx * (1.0 + sign * tp_bps / 10_000.0)))
    idx = bisect.bisect_right(ts, cns)
    post = bars[idx:] if idx < len(bars) else bars[-1:]
    oc = "OPEN_EOF_MTM"
    for b in post:
        hi, lo = safe_int(b.get("high_mid_e8")), safe_int(b.get("low_mid_e8"))
        if (sign > 0 and 0 < lo <= liq_px) or (sign < 0 and hi >= liq_px): oc = "LIQUIDATED"; break
        if (sign > 0 and hi >= tp_px) or (sign < 0 and 0 < lo <= tp_px): oc = "HIT_TP"; break
    eof_px = safe_int(post[-1].get("close_mid_e8")) or epx
    cf_e8 = (-(((qty * epx) // E8) // 5) if oc == "LIQUIDATED" else ((sign * (tp_px - epx) * qty // E8) - (((tp_px * qty // E8) * 2 + 9999) // 10_000) if oc == "HIT_TP" else (sign * (eof_px - epx) * qty // E8) - (((eof_px * qty // E8) * 55 + 99999) // 100_000))) - fee_in - fund
    return {"outcome": oc, "cf_net_e8": cf_e8, "cf_net_usd": usd_e8(cf_e8)}


def eval_emergency_row(p: dict[str, Any], tr: dict[str, Any] | None, by_sym: dict[str, list[dict[str, Any]]], m1_ts: dict[str, list[int]], ts_cap: int | None = None) -> dict[str, Any]:
    """Evaluate a single L2A/L2B emergency prune event under E0/E1/E2 and market_1m CF."""
    arm, tier, tid = _pos_key(p)
    act, sym, side = str(p.get("action") or ""), str(p.get("symbol") or ""), str(p.get("side") or "")
    cls, tr_d = ("L2A" if act == "emergency_taker_close" else ("L2B" if act == "chronic_taker_close" else "UNKNOWN")), (tr or {})
    cns, ens = safe_int(tr_d.get("close_ts_ns")) or safe_int(p.get("ts_ns")), _entry_ts(tr_d)
    e0 = (safe_int(tr_d.get("gross_e8")) - safe_int(tr_d.get("fee_in_e8")) - safe_int(tr_d.get("funding_e8"))) if tr else -safe_int(p.get("cost_e8"))
    e1 = safe_int(tr_d.get("net_e8")) if tr else -safe_int(p.get("cost_e8"))
    qty, xpx = safe_int(tr_d.get("qty_e8")), safe_int(tr_d.get("exit_px_e8"))
    ex_not = (qty * xpx // E8) if (qty > 0 and xpx > 0) else (safe_int(tr_d.get("filled_notional_e8")) or safe_int(tr_d.get("effective_clip_e8")) or int(round(TIER_CLIP_USD.get(tier, 0.0) * E8)))
    b_all, t_all = by_sym.get(sym) or [], m1_ts.get(sym) or []
    cut = bisect.bisect_right(t_all, ts_cap) if ts_cap is not None else len(t_all)
    bars, tsl = b_all[:cut], t_all[:cut]
    bar = _nearest_bar(bars, tsl, cns)
    bv01_l5, opp_l5 = (safe_int(bar.get("min_bid_l5_e8" if side == "Long" else "min_ask_l5_e8")) if bar else 0), safe_int(tr_d.get("exit_opp_l5_e8"))
    ratio, xbps, slip, b20, b100 = eval_h43_09_e2_stress(ex_not, min((v for v in (bv01_l5, opp_l5) if v > 0), default=0))
    e2, cf = e1 - slip, _market_cf(tr_d, bars, tsl)
    cf_e8 = cf["cf_net_e8"]
    return {
        "class": cls, "action": act, "arm": arm, "family": ARM_FAMILY.get(arm, ""), "tier": tier, "trade_id": tid, "symbol": sym, "side": side, "matched": tr is not None,
        "entry_ts_ns": ens, "entry_iso": ns_to_iso(ens), "close_ts_ns": cns, "close_iso": ns_to_iso(cns), "mae_bps": round_clean(safe_float(p.get("mae_bps")), 3),
        "dist_liq_pct": round_clean(safe_float(p.get("dist_liq_pct")), 4), "e0_e8": e0, "e1_e8": e1, "e2_e8": e2, "slip_e8": slip, "e0_usd": usd_e8(e0), "e1_usd": usd_e8(e1),
        "e2_usd": usd_e8(e2), "slip_usd": usd_e8(slip), "clip_to_l5_ratio": round_clean(ratio, 5), "extra_bps": round_clean(xbps, 3), "breach_gt_20pct": b20, "breach_gt_100pct": b100,
        "cf_outcome": cf["outcome"], "cf_net_e8": cf_e8, "cf_net_usd": cf["cf_net_usd"], "saved_vs_cf_e0_e8": e0 - cf_e8, "saved_vs_cf_e0_usd": usd_e8(e0 - cf_e8),
        "saved_vs_cf_e1_e8": e1 - cf_e8, "saved_vs_cf_e1_usd": usd_e8(e1 - cf_e8), "saved_vs_cf_e2_e8": e2 - cf_e8, "saved_vs_cf_e2_usd": usd_e8(e2 - cf_e8),
    }


def aggregate_emergency_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate exact i128 E8 totals and CF metrics over L2A/L2B rows."""
    e0, e1, e2, sl, cf = sum(r["e0_e8"] for r in rows), sum(r["e1_e8"] for r in rows), sum(r["e2_e8"] for r in rows), sum(r["slip_e8"] for r in rows), sum(r["cf_net_e8"] for r in rows)
    return {
        "count": len(rows), "symbols": sorted({r["symbol"] for r in rows}), "sides": sorted({r["side"] for r in rows}),
        "e0_e8": e0, "e1_e8": e1, "e2_e8": e2, "slip_e8": sl, "e0_usd": usd_e8(e0), "e1_usd": usd_e8(e1), "e2_usd": usd_e8(e2), "slip_usd": usd_e8(sl),
        "breaches_gt_20pct": sum(int(r["breach_gt_20pct"]) for r in rows), "breaches_gt_100pct": sum(int(r["breach_gt_100pct"]) for r in rows),
        "max_clip_to_l5_ratio": round_clean(max((r["clip_to_l5_ratio"] for r in rows), default=0.0), 5),
        "monotonic_e0_ge_e1_ge_e2": (e0 >= e1 >= e2) and all(r["e0_e8"] >= r["e1_e8"] >= r["e2_e8"] for r in rows),
        "cf_outcomes": {k: sum(int(r["cf_outcome"] == k) for r in rows) for k in ("LIQUIDATED", "HIT_TP", "OPEN_EOF_MTM")},
        "amputated_better_cf_cnt": sum(int(r["cf_net_e8"] > r["e1_e8"]) for r in rows), "cf_net_e8": cf, "cf_net_usd": usd_e8(cf),
        "saved_vs_cf_e0_e8": e0 - cf, "saved_vs_cf_e0_usd": usd_e8(e0 - cf), "saved_vs_cf_e1_e8": e1 - cf, "saved_vs_cf_e1_usd": usd_e8(e1 - cf),
        "saved_vs_cf_e2_e8": e2 - cf, "saved_vs_cf_e2_usd": usd_e8(e2 - cf),
    }


def eval_open_dist_liq_pct(op: dict[str, Any]) -> tuple[float, float]:
    """Compute exact Rust calc_pos_risk dist_liq_pct and historical min_dist_liq_pct."""
    epx, mpx = safe_int(op.get("entry_px_e8")), safe_int(op.get("mark_px_e8"))
    raw_bps = ((1.0 if str(op.get("side") or "") == "Long" else -1.0) * (mpx - epx) / epx * 10_000.0) if (epx > 0 and mpx > 0) else 0.0
    return round_clean(max(0.0, (raw_bps + LIQ_ADVERSE_BPS) / 100.0), 4), round_clean(max(0.0, LIQ_ADVERSE_PCT - safe_float(op.get("mae_bps")) / 100.0), 4)


def _liq_row(tr: dict[str, Any]) -> dict[str, Any]:
    cns, ens, net = safe_int(tr.get("close_ts_ns")), _entry_ts(tr), safe_int(tr.get("net_e8"))
    hold_h = round_clean((cns - ens) / 3_600_000_000_000.0, 4) if (ens > 0 and cns > ens) else round_clean(safe_float(tr.get("hold_secs")) / 3600.0, 4)
    return {"ts_ns": cns, "ts_iso": ns_to_iso(cns), "arm": str(tr.get("arm") or ""), "family": str(tr.get("family") or ""), "tier": str(tr.get("tier") or ""), "symbol": str(tr.get("symbol") or ""), "side": str(tr.get("side") or ""), "trade_id": safe_int(tr.get("trade_id")), "net_e8": net, "net_usd": usd_e8(net), "hold_h": hold_h, "mae_bps": round_clean(safe_float(tr.get("mae_bps")), 3), "entry_ts_ns": ens, "entry_ts_iso": ns_to_iso(ens), "is_ex_strk": str(tr.get("symbol") or "") != "STRKUSDT"}


def _grp_liq(rows: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    by_k: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows: by_k[str(r[key])].append(r)
    return {k: {"count": len(v), "net_e8": (s := sum(x["net_e8"] for x in v)), "net_usd": usd_e8(s), "arms": sorted({x["arm"] for x in v}), "tiers": sorted({x["tier"] for x in v})} for k, v in sorted(by_k.items())}


def _sec1_liqs_near10(ds: dict[str, Any], ts88: int, p88: dict[str, Any], p112: dict[str, Any], z112: dict[str, Any]) -> dict[str, Any]:
    liqs_all = sorted((_liq_row(t) for t in ds["trades"] if t.get("exit_reason") == "IsolatedLiquidation"), key=lambda x: (x["ts_ns"], x["arm"], x["tier"], x["trade_id"]))
    old_l, new_l, ex_strk_l = [r for r in liqs_all if r["ts_ns"] <= ts88], [r for r in liqs_all if r["ts_ns"] > ts88], [r for r in liqs_all if r["is_ex_strk"]]
    old_w, all_w, new_w = _cluster_waves(old_l, "ts_ns"), _cluster_waves(liqs_all, "ts_ns"), _cluster_waves(new_l, "ts_ns")
    liq_ev_cnt, bbs = len(ds["events_by_type"].get("liquidation") or ()), ds["events_by_type"].get("flight_blackbox_60s") or []
    bb_old, bb_new = [b for b in bbs if safe_int(b.get("ts_ns")) <= ts88], [b for b in bbs if safe_int(b.get("ts_ns")) > ts88]
    n10_old, n10_new = [b for b in bb_old if b.get("trigger") == "near_liq_10pct"], [b for b in bb_new if b.get("trigger") == "near_liq_10pct"]
    u_old, u_all, un_old, un_all = {_pos_key(b) for b in bb_old}, {_pos_key(b) for b in bbs}, {_pos_key(b) for b in n10_old}, {_pos_key(b) for b in (n10_old + n10_new)}
    n10_grp: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for b in n10_new: n10_grp[f"{b.get('symbol')}|{b.get('side')}"].append(b)
    bb88 = (p88.get("mod_p2_prune_emergency") or {}).get("flow_velocity_blackbox_discrimination") or {}
    bb112 = (p112.get("mod_p2_prune_emergency") or {}).get("flow_velocity_blackbox_discrimination") or {}
    s0, s1, se = sum(r["net_e8"] for r in old_l), sum(r["net_e8"] for r in new_l), sum(r["net_e8"] for r in ex_strk_l)
    return {
        "window": {"ts88_ns": ts88, "ts88_iso": ns_to_iso(ts88), "ts112_ns": safe_int(ds["meta"].get("ts_ns")), "ts112_iso": ns_to_iso(safe_int(ds["meta"].get("ts_ns"))), "uptime_112h": safe_float(ds["meta"].get("uptime_h")), "pulse_seq_112": safe_int(ds["meta"].get("pulse_seq"))},
        "counts": {"total_liqs": len(liqs_all), "liq_events_count": liq_ev_cnt, "exact_trade_event_1to1": len(liqs_all) == liq_ev_cnt, "prev_88h_liqs": len(old_l), "new_liqs": len(new_l), "m3_liqs": sum(int(r["family"] == "M3") for r in liqs_all), "m5_liqs": sum(int(r["family"] == "M5") for r in liqs_all), "m4_liqs": sum(int(r["family"] == "M4") for r in liqs_all), "ex_strk_liqs": len(ex_strk_l), "strk_share_of_liqs_pct": round_clean(100.0 * sum(int(not r["is_ex_strk"]) for r in liqs_all) / max(len(liqs_all), 1), 4)},
        "net_e8_summary": {"prev_88h": {"count": len(old_l), "net_e8": s0, "net_usd": usd_e8(s0)}, "new_88_to_112": {"count": len(new_l), "net_e8": s1, "net_usd": usd_e8(s1)}, "cumulative_112h": {"count": len(liqs_all), "net_e8": s0 + s1, "net_usd": usd_e8(s0 + s1)}},
        "new_17_grouped": {"by_symbol": _grp_liq(new_l, "symbol"), "by_side": _grp_liq(new_l, "side"), "by_arm": _grp_liq(new_l, "arm"), "by_tier": _grp_liq(new_l, "tier"), "by_physical_wave": {wn: {"count": len(cl), "net_e8": (ws := sum(x["net_e8"] for x in cl)), "net_usd": usd_e8(ws), "ts_iso": cl[0]["ts_iso"], "entry_ts_iso": cl[0]["entry_ts_iso"], "hold_h": cl[0]["hold_h"], "arms": sorted({x["arm"] for x in cl}), "tiers": sorted({x["tier"] for x in cl}), "is_ex_strk": cl[0]["is_ex_strk"]} for wn, cl in new_w}},
        "ex_strk_liquidations": {"count": len(ex_strk_l), "net_e8": se, "net_usd": usd_e8(se), "symbols": sorted({r["symbol"] for r in ex_strk_l}), "arms": sorted({r["arm"] for r in ex_strk_l}), "tiers": sorted({r["tier"] for r in ex_strk_l}), "items": ex_strk_l},
        "new_17_liquidations": new_l,
        "n_eff_update": {
            "n_eff_liq_88h": len(old_w), "n_eff_liq_112h": len(all_w), "n_eff_liq_ex_strk_112h": sum(int(cl[0]["is_ex_strk"]) for _, cl in all_w),
            "liq_underpowered_lt_5": len(all_w) < 5, "liq_epistemic_status": "UNDERPOWERED_N_EFF_LT_5" if len(all_w) < 5 else "EVALUABLE_N_EFF_GE_5",
            "liq_waves_112h": [{"wave_id": wn, "count": len(cl), "net_e8": (ws := sum(x["net_e8"] for x in cl)), "net_usd": usd_e8(ws), "first_ts_iso": cl[0]["ts_iso"], "is_ex_strk": cl[0]["is_ex_strk"]} for wn, cl in all_w],
            "p88_bb_n_eff_waves": safe_int(bb88.get("n_eff_physical_waves")), "p112_bb_n_eff_waves": safe_int(bb112.get("n_eff_physical_waves")),
            "p112_bb_epistemic": bb112.get("epistemic_validation") or {}, "z112_crosscheck": (z112.get("critical_1to1") or {}).get("blackbox_waves_92h") or {},
        },
        "near10_blackbox_progression": {
            "raw_blackbox_events": {"at_88h": len(bb_old), "new_88_to_112": len(bb_new), "at_112h": len(bbs)},
            "near_liq_10pct_events": {"at_88h": len(n10_old), "new_88_to_112": len(n10_new), "at_112h": len(n10_old) + len(n10_new)},
            "isolated_liq_bb_events": {"at_88h": sum(int(b.get("trigger") == "isolated_liquidation") for b in bb_old), "new_88_to_112": sum(int(b.get("trigger") == "isolated_liquidation") for b in bb_new), "at_112h": sum(int(b.get("trigger") == "isolated_liquidation") for b in bbs)},
            "unique_positions_all_bb": {"at_88h": len(u_old), "new_88_to_112": len(u_all - u_old), "at_112h": len(u_all)},
            "unique_positions_near10": {"at_88h": len(un_old), "new_88_to_112": len(un_all - un_old), "at_112h": len(un_all)}, "all_liq_positions_had_near10": u_all == un_all,
            "new_near10_by_symbol_side": {k: {"count": len(v), "arms": sorted({str(x.get("arm") or "") for x in v}), "tiers": sorted({str(x.get("tier") or "") for x in v}), "first_ts_iso": ns_to_iso(min(safe_int(x.get("ts_ns")) for x in v)), "last_ts_iso": ns_to_iso(max(safe_int(x.get("ts_ns")) for x in v))} for k, v in sorted(n10_grp.items())},
            "p88_vs_p112_crosscheck": {"p88_total_bb": safe_int(bb88.get("total_blackbox_events")), "p88_unique_pos": safe_int(bb88.get("unique_positions")), "p112_total_bb": safe_int(bb112.get("total_blackbox_events")), "p112_unique_pos": safe_int(bb112.get("unique_positions"))},
        },
    }


def _sec2_l2a_l2b(ds: dict[str, Any], ts88: int, p88: dict[str, Any], p112: dict[str, Any]) -> dict[str, Any]:
    by_sym, tbk = ds["market_1m"].get("by_symbol") or {}, ds["trades_by_key"]
    m1_ts = {sym: [b["ts_ns"] for b in bars] for sym, bars in by_sym.items()}
    pa_em = sorted((p for p in (ds["events_by_type"].get("prune_action") or ()) if p.get("rule") == "Emergency"), key=lambda x: (safe_int(x.get("ts_ns")), *_pos_key(x)))
    ev_pa = lambda p, cap=None: eval_emergency_row(p, tbk.get(_pos_key(p)), by_sym, m1_ts, ts_cap=cap)
    rows_112 = [ev_pa(p) for p in pa_em]
    rows_88 = [ev_pa(p, ts88) for p in pa_em if (safe_int((tbk.get(_pos_key(p)) or {}).get("close_ts_ns")) or safe_int(p.get("ts_ns"))) <= ts88]
    l2a_112, l2b_112 = [r for r in rows_112 if r["class"] == "L2A"], [r for r in rows_112 if r["class"] == "L2B"]
    l2a_old_r, l2a_new = [r for r in l2a_112 if r["close_ts_ns"] <= ts88], [r for r in l2a_112 if r["close_ts_ns"] > ts88]
    l2b_old_r, l2b_new = [r for r in l2b_112 if r["close_ts_ns"] <= ts88], [r for r in l2b_112 if r["close_ts_ns"] > ts88]
    l2a_88, l2b_88 = [r for r in rows_88 if r["class"] == "L2A"], [r for r in rows_88 if r["class"] == "L2B"]
    pe_tr = sum(1 for t in ds["trades"] if t.get("exit_reason") == "PruneEmergency")

    def _brk(all_r: list[dict[str, Any]], new_r: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "by_arm": {a: {"cumulative_112h": aggregate_emergency_rows([r for r in all_r if r["arm"] == a]), "new_88_to_112": aggregate_emergency_rows([r for r in new_r if r["arm"] == a])} for a in L2_TRACKED_ARMS},
            "by_arm_tier": {f"{a}:{t}": {"cumulative_112h": aggregate_emergency_rows([r for r in all_r if r["arm"] == a and r["tier"] == t]), "new_88_to_112": aggregate_emergency_rows([r for r in new_r if r["arm"] == a and r["tier"] == t])} for a in L2_TRACKED_ARMS for t in TIERS if any(r["arm"] == a and r["tier"] == t for r in all_r)},
            "by_symbol_side": {f"{s}:{sd}": {"cumulative_112h": aggregate_emergency_rows([r for r in all_r if r["symbol"] == s and r["side"] == sd]), "new_88_to_112": aggregate_emergency_rows([r for r in new_r if r["symbol"] == s and r["side"] == sd])} for s, sd in sorted({(r["symbol"], r["side"]) for r in all_r})},
        }

    a88, a_rev, a_new, a112 = aggregate_emergency_rows(l2a_88), aggregate_emergency_rows(l2a_old_r), aggregate_emergency_rows(l2a_new), aggregate_emergency_rows(l2a_112)
    b88, b_rev, b_new, b112 = aggregate_emergency_rows(l2b_88), aggregate_emergency_rows(l2b_old_r), aggregate_emergency_rows(l2b_new), aggregate_emergency_rows(l2b_112)
    p88_s1, p112_s1 = (p88.get("mod_p2_prune_emergency") or {}).get("l2a_vs_l2b_strict_audit") or {}, (p112.get("mod_p2_prune_emergency") or {}).get("l2a_vs_l2b_strict_audit") or {}
    p88_f08, p112_f08 = (p88.get("mod_p2_prune_emergency") or {}).get("universe_decomposition_and_scar_lock_f08") or {}, (p112.get("mod_p2_prune_emergency") or {}).get("universe_decomposition_and_scar_lock_f08") or {}
    ex_s112, dot_l2a = (p112_f08.get("by_slice") or {}).get("Ex-STRK") or {}, [r for r in l2a_112 if r["symbol"] == "DOTUSDT"]
    dot_n10 = [b for b in (ds["events_by_type"].get("flight_blackbox_60s") or ()) if b.get("symbol") == "DOTUSDT" and b.get("trigger") == "near_liq_10pct"]
    m4r_a = aggregate_emergency_rows([r for r in l2a_112 if r["arm"] == "M4Ref"])
    return {
        "h43_09_formula": H43_09_FORMULA,
        "join_integrity": {"prune_emergency_events": len(pa_em), "trades_prune_emergency": pe_tr, "unmatched": sum(int(not r["matched"]) for r in rows_112), "exact_1to1": len(pa_em) == pe_tr and all(r["matched"] for r in rows_112)},
        "counts": {"l2a_88h": len(l2a_88), "l2a_new": len(l2a_new), "l2a_112h": len(l2a_112), "l2b_88h": len(l2b_88), "l2b_new": len(l2b_new), "l2b_112h": len(l2b_112)},
        "l2a_breakdown": _brk(l2a_112, l2a_new), "l2b_breakdown": _brk(l2b_112, l2b_new),
        "dotusdt_long_verification": {"l2a_count": len(dot_l2a), "first_m3_l2a_confirmed": len(dot_l2a) > 0 and all(r["family"] == "M3" for r in dot_l2a), "m3ref_l2a_count": sum(int(r["arm"] == "M3Ref") for r in l2a_112), "m3target01_l2a_count": sum(int(r["arm"] == "M3Target01") for r in l2a_112), "m5_total_l2a_count": sum(int(r["family"] == "M5") for r in l2a_112), "dot_l2b_count": sum(int(r["symbol"] == "DOTUSDT") for r in l2b_112), "dot_near10_count": len(dot_n10), "dot_near10_arms": sorted({str(b.get("arm") or "") for b in dot_n10}), "events": [{k: r[k] for k in EV_ITEM_KEYS} for r in dot_l2a]},
        "l2a_counterfactual_balance_flip_check": {
            "at_88h_n23": a88, "prior_n23_revalued_at_112h": a_rev, "new_n21_88_to_112": a_new, "at_112h_n44": a112,
            "by_driver_112h": {
                "STRKUSDT_Long_all": aggregate_emergency_rows([r for r in l2a_112 if r["symbol"] == "STRKUSDT" and r["side"] == "Long"]), "STRKUSDT_Long_old_reval": aggregate_emergency_rows([r for r in l2a_old_r if r["symbol"] == "STRKUSDT" and r["side"] == "Long"]),
                "STRKUSDT_Long_new": aggregate_emergency_rows([r for r in l2a_new if r["symbol"] == "STRKUSDT" and r["side"] == "Long"]), "STRKUSDT_Short_all": aggregate_emergency_rows([r for r in l2a_112 if r["symbol"] == "STRKUSDT" and r["side"] == "Short"]),
                "Ex_STRK_all": aggregate_emergency_rows([r for r in l2a_112 if r["symbol"] != "STRKUSDT"]), "M4Ref_all": m4r_a, "M4Target01_all": aggregate_emergency_rows([r for r in l2a_112 if r["arm"] == "M4Target01"]), "M3Target01_all": aggregate_emergency_rows([r for r in l2a_112 if r["arm"] == "M3Target01"]),
            },
            "cumulative_flipped_positive_e0": a112["saved_vs_cf_e0_e8"] > 0, "cumulative_flipped_positive_e1": a112["saved_vs_cf_e1_e8"] > 0, "cumulative_flipped_positive_e2": a112["saved_vs_cf_e2_e8"] > 0,
            "deficit_narrowed_only": a88["saved_vs_cf_e1_e8"] < a112["saved_vs_cf_e1_e8"] < 0, "m4ref_cumulative_positive_e1": m4r_a["saved_vs_cf_e1_e8"] > 0,
            "delta_saved_e1_88_to_112_usd": usd_e8(a112["saved_vs_cf_e1_e8"] - a88["saved_vs_cf_e1_e8"]), "delta_saved_e2_88_to_112_usd": usd_e8(a112["saved_vs_cf_e2_e8"] - a88["saved_vs_cf_e2_e8"]),
            "p88_p112_exact_e8_match": {"p88_e1_match": a88["e1_e8"] == safe_int((p88_s1.get("L2A") or {}).get("e1_e8")), "p88_saved_e1_match": a88["saved_vs_cf_e1_e8"] == safe_int((p88_s1.get("L2A") or {}).get("saved_vs_market_cf_e1_e8")), "p112_e1_match": a112["e1_e8"] == safe_int((p112_s1.get("L2A") or {}).get("e1_e8")), "p112_e2_match": a112["e2_e8"] == safe_int((p112_s1.get("L2A") or {}).get("e2_e8")), "p112_saved_e1_match": a112["saved_vs_cf_e1_e8"] == safe_int((p112_s1.get("L2A") or {}).get("saved_vs_market_cf_e1_e8"))},
        },
        "l2b_flip_and_f08_autopsy": {
            "at_88h_n22": b88, "prior_n22_revalued_at_112h": b_rev, "new_n21_88_to_112": b_new, "at_112h_n43": b112,
            "liqs_avoided_112h": b112["cf_outcomes"]["LIQUIDATED"], "flipped_negative_to_positive_vs_cf": (b88["saved_vs_cf_e1_e8"] < 0 and b112["saved_vs_cf_e1_e8"] > 0),
            "xlm_twin_driver": aggregate_emergency_rows([r for r in l2b_112 if r["symbol"] == "XLMUSDT"]),
            "f08_verdict_88h": str((p88_f08.get("verdicts") or {}).get("F08_STATUS") or ""), "f08_verdict_112h": str((p112_f08.get("verdicts") or {}).get("F08_STATUS") or ""),
            "p112_ex_strk_slice": ex_s112, "f08_challenged_trigger_cause": {"ex_strk_liqs_gt_0": safe_int(ex_s112.get("isolated_liq_count")) > 0, "ex_strk_combined_l2_still_negative": safe_int(ex_s112.get("combined_l2_vs_cf_saved_e1_e8")) < 0},
            "p112_exact_e8_match": {"e1_match": b112["e1_e8"] == safe_int((p112_s1.get("L2B") or {}).get("e1_e8")), "saved_e1_match": b112["saved_vs_cf_e1_e8"] == safe_int((p112_s1.get("L2B") or {}).get("saved_vs_market_cf_e1_e8"))},
        },
        "new_l2a_itemized": [{k: r[k] for k in EV_ITEM_KEYS} for r in l2a_new], "new_l2b_itemized": [{k: r[k] for k in EV_ITEM_KEYS} for r in l2b_new],
    }


def _sec3_m3ref_leadership(ds: dict[str, Any], ts88: int, l2_res: dict[str, Any]) -> dict[str, Any]:
    snaps = {(str(s.get("arm")), str(s.get("tier"))): s for s in (ds["latest_state"].get("snapshots") or ())}
    vl_sw = {(str(sw.get("arm") or ""), str(sw.get("tier") or "")): safe_int(sw.get("vault_locked_after_e8")) for sw in sorted(ds["events_by_type"].get("vault_sweep") or (), key=lambda x: safe_int(x.get("ts_ns")))}
    m3_arms, m3ref_tiers = {}, {}
    for arm in FAMILY_ARMS["M3"]:
        e88 = re88 = u88 = e112 = re112 = u112 = vl112 = 0
        for t in TIERS:
            ser = ds["regime_series"].get((arm, t)) or []
            r88 = ser[max(0, bisect.bisect_right([x[1] for x in ser], ts88) - 1)] if ser else None
            me88, mu88 = (r88[2], r88[6]) if r88 else (W0_TIER_E8[t], 0)
            mr88 = me88 - mu88 - W0_TIER_E8[t]
            s = snaps.get((arm, t)) or {}
            me112, mr112, mu112, v112 = safe_int(s.get("equity_mtm_e8")), safe_int(s.get("realized_net_e8")), safe_int(s.get("unrealized_pnl_e8")), safe_int(s.get("vault_locked_e8")) or vl_sw.get((arm, t), 0)
            e88 += me88; re88 += mr88; u88 += mu88; e112 += me112; re112 += mr112; u112 += mu112; vl112 += v112
            if arm == "M3Ref":
                l2b_t = (l2_res["l2b_breakdown"]["by_arm_tier"].get(f"M3Ref:{t}") or {}).get("new_88_to_112") or {}
                m3ref_tiers[t] = {"e_mtm_88h_usd": usd_e8(me88), "e_mtm_112h_usd": usd_e8(me112), "delta_e_mtm_usd": usd_e8(me112 - me88), "realized_net_88h_usd": usd_e8(mr88), "realized_net_112h_usd": usd_e8(mr112), "delta_realized_net_usd": usd_e8(mr112 - mr88), "open_upnl_88h_usd": usd_e8(mu88), "open_upnl_112h_usd": usd_e8(mu112), "delta_open_upnl_usd": usd_e8(mu112 - mu88), "vault_locked_112h_usd": usd_e8(v112), "new_l2b_count": safe_int(l2b_t.get("count")), "new_l2b_e1_usd": round_clean(safe_float(l2b_t.get("e1_usd")), 4)}
        tr88 = sum(safe_int(x.get("net_e8")) for x in ds["trades"] if x.get("arm") == arm and safe_int(x.get("close_ts_ns")) <= ts88)
        tr112 = sum(safe_int(x.get("net_e8")) for x in ds["trades"] if x.get("arm") == arm)
        m3_arms[arm] = {"e_mtm_88h_e8": e88, "e_mtm_88h_usd": usd_e8(e88), "e_mtm_112h_e8": e112, "e_mtm_112h_usd": usd_e8(e112), "net_mtm_112h_usd": usd_e8(e112 - W0_4T_E8), "delta_e_mtm_e8": e112 - e88, "delta_e_mtm_usd": usd_e8(e112 - e88), "realized_net_88h_e8": re88, "realized_net_88h_usd": usd_e8(re88), "realized_net_112h_e8": re112, "realized_net_112h_usd": usd_e8(re112), "delta_realized_net_e8": re112 - re88, "delta_realized_net_usd": usd_e8(re112 - re88), "closed_trades_net_88h_usd": usd_e8(tr88), "closed_trades_net_112h_usd": usd_e8(tr112), "delta_closed_trades_net_usd": usd_e8(tr112 - tr88), "open_upnl_88h_e8": u88, "open_upnl_88h_usd": usd_e8(u88), "open_upnl_112h_e8": u112, "open_upnl_112h_usd": usd_e8(u112), "delta_open_upnl_e8": u112 - u88, "delta_open_upnl_usd": usd_e8(u112 - u88), "vault_locked_112h_e8": vl112, "vault_locked_112h_usd": usd_e8(vl112)}
    by_er: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for tr in ds["trades"]:
        if tr.get("arm") == "M3Ref" and safe_int(tr.get("close_ts_ns")) > ts88:
            sl = by_er[str(tr.get("exit_reason") or "unknown")]
            sl[0] += 1; sl[1] += safe_int(tr.get("net_e8"))
    ranking = sorted(FAMILY_ARMS["M3"], key=lambda a: (-m3_arms[a]["e_mtm_112h_e8"], a))
    r_m3, v2_m3 = m3_arms["M3Ref"], m3_arms["M3CycleV2"]
    return {
        "m3_family_4t": m3_arms, "m3ref_per_tier": m3ref_tiers, "m3ref_new_trades_88_to_112_by_exit_reason": {k: {"count": v[0], "net_e8": v[1], "net_usd": usd_e8(v[1])} for k, v in sorted(by_er.items())},
        "m3_mtm_ranking_112h": [{"rank": i, "arm": a, "e_mtm_112h_usd": m3_arms[a]["e_mtm_112h_usd"], "net_mtm_112h_usd": m3_arms[a]["net_mtm_112h_usd"], "realized_net_112h_usd": m3_arms[a]["realized_net_112h_usd"], "open_upnl_112h_usd": m3_arms[a]["open_upnl_112h_usd"]} for i, a in enumerate(ranking, 1)],
        "m3ref_still_leads_m3": ranking[0] == "M3Ref",
        "m3ref_vs_m3cyclev2": {"spread_e_mtm_88h_e8": r_m3["e_mtm_88h_e8"] - v2_m3["e_mtm_88h_e8"], "spread_e_mtm_88h_usd": usd_e8(r_m3["e_mtm_88h_e8"] - v2_m3["e_mtm_88h_e8"]), "spread_e_mtm_112h_e8": r_m3["e_mtm_112h_e8"] - v2_m3["e_mtm_112h_e8"], "spread_e_mtm_112h_usd": usd_e8(r_m3["e_mtm_112h_e8"] - v2_m3["e_mtm_112h_e8"]), "spread_realized_112h_usd": usd_e8(r_m3["realized_net_112h_e8"] - v2_m3["realized_net_112h_e8"]), "spread_open_upnl_112h_usd": usd_e8(r_m3["open_upnl_112h_e8"] - v2_m3["open_upnl_112h_e8"])},
    }


def _sec4_symbols_and_open(ds: dict[str, Any], m112: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    pa_act = {_pos_key(p): str(p.get("action") or "") for p in (ds["events_by_type"].get("prune_action") or ()) if p.get("rule") == "Emergency"}
    n10_all = [b for b in (ds["events_by_type"].get("flight_blackbox_60s") or ()) if b.get("trigger") == "near_liq_10pct"]

    def _build_syms(fam: str | None) -> list[dict[str, Any]]:
        acc = {s: {"tr": 0, "op": 0, "re": 0, "up": 0, "um": 0, "lq": 0, "l2a": 0, "l2b": 0, "n10": 0} for s in ALL_OPERABLE_23}
        for t in ds["trades"]:
            if (s := str(t.get("symbol") or "")) not in acc or (fam and t.get("family") != fam): continue
            a, er = acc[s], str(t.get("exit_reason") or "")
            a["tr"] += 1; a["re"] += safe_int(t.get("net_e8")); a["lq"] += int(er == "IsolatedLiquidation")
            if er == "PruneEmergency":
                act = pa_act.get(_pos_key(t))
                a["l2a"] += int(act == "emergency_taker_close"); a["l2b"] += int(act == "chronic_taker_close")
        for o in ds["open_positions"]:
            if (s := str(o.get("symbol") or "")) in acc and (not fam or ARM_FAMILY.get(str(o.get("arm") or "")) == fam):
                up = safe_int(o.get("upnl_e8"))
                acc[s]["op"] += 1; acc[s]["up"] += up; acc[s]["um"] += up - safe_int(o.get("open_fee_e8")) - safe_int(o.get("open_fund_e8"))
        for b in n10_all:
            if (s := str(b.get("symbol") or "")) in acc and (not fam or b.get("family") == fam): acc[s]["n10"] += 1
        return sorted(({"symbol": s, "block": SYMBOL_BLOCK[s], "is_thin": s in THIN_SYMBOLS, "trades": a["tr"], "open_count": a["op"], "realized_net_e8": a["re"], "realized_net_usd": usd_e8(a["re"]), "open_upnl_e8": a["up"], "open_upnl_usd": usd_e8(a["up"]), "total_mtm_e8": a["re"] + a["up"], "total_mtm_usd": usd_e8(a["re"] + a["up"]), "open_mtm_net_e8": a["um"], "open_mtm_net_usd": usd_e8(a["um"]), "unified_mtm_net_e8": a["re"] + a["um"], "unified_mtm_net_usd": usd_e8(a["re"] + a["um"]), "liqs": a["lq"], "l2a_count": a["l2a"], "l2b_count": a["l2b"], "near10_count": a["n10"]} for s, a in acc.items()), key=lambda r: (r["total_mtm_e8"], r["symbol"]))

    def _sl(rows: list[dict[str, Any]], syms: frozenset[str]) -> dict[str, Any]:
        sub = [r for r in rows if r["symbol"] in syms]
        re, up, um = sum(r["realized_net_e8"] for r in sub), sum(r["open_upnl_e8"] for r in sub), sum(r["open_mtm_net_e8"] for r in sub)
        return {"symbols_count": len(sub), "trades": sum(r["trades"] for r in sub), "open_count": sum(r["open_count"] for r in sub), "realized_net_e8": re, "realized_net_usd": usd_e8(re), "open_upnl_e8": up, "open_upnl_usd": usd_e8(up), "total_mtm_e8": re + up, "total_mtm_usd": usd_e8(re + up), "unified_mtm_net_e8": re + um, "unified_mtm_net_usd": usd_e8(re + um), "liqs": sum(r["liqs"] for r in sub), "l2a_count": sum(r["l2a_count"] for r in sub), "l2b_count": sum(r["l2b_count"] for r in sub), "near10_count": sum(r["near10_count"] for r in sub)}

    all_r, m3_r, m5_r, m4_r = _build_syms(None), _build_syms("M3"), _build_syms("M5"), _build_syms("M4")
    m112_a23 = (((m112.get("mod_c_universe_strk_l2a") or {}).get("symbol_leaderboard_23") or {}).get("universe_block_summary_all_16_arms") or {}).get("ALL_23") or {}
    sym_out = {
        "thin_symbols_definition": sorted(THIN_SYMBOLS), "symbols_count": len(all_r), "ranking_23_all_16_arms": all_r,
        "universes": {"ALL_23": {"Full": _sl(all_r, ALL_23_SET), "Ex-STRK": _sl(all_r, ALL_23_SET - {"STRKUSDT"}), "Ex-THIN": _sl(all_r, ALL_23_SET - THIN_SYMBOLS)}, "M3_11": {"all_16_arms": _sl(all_r, M3_SET), "m3_family_only": _sl(m3_r, M3_SET)}, "M5_17": {"all_16_arms": _sl(all_r, M5_SET), "m5_family_only": _sl(m5_r, M5_SET)}, "UNIVERSE_18": {"all_16_arms": {"Full": _sl(all_r, U18_SET), "Ex-STRK": _sl(all_r, U18_SET - {"STRKUSDT"}), "Ex-THIN": _sl(all_r, U18_SET - THIN_SYMBOLS)}, "m4_family_only": {"Full": _sl(m4_r, U18_SET), "Ex-STRK": _sl(m4_r, U18_SET - {"STRKUSDT"}), "Ex-THIN": _sl(m4_r, U18_SET - THIN_SYMBOLS)}}},
        "m112_all23_crosscheck": {"computed_total_mtm_usd": _sl(all_r, ALL_23_SET)["total_mtm_usd"], "m112_total_mtm_usd": round_clean(safe_float(m112_a23.get("total_mtm_usd")), 4)},
    }
    op_rows = sorted(({"arm": (arm := str(o.get("arm") or "")), "family": ARM_FAMILY.get(arm, ""), "tier": str(o.get("tier") or ""), "trade_id": safe_int(o.get("trade_id")), "symbol": str(o.get("symbol") or ""), "side": str(o.get("side") or ""), "dist_liq_pct": d_now, "min_dist_liq_pct": d_min, "mae_bps": round_clean(safe_float(o.get("mae_bps")), 3), "upnl_e8": (up := safe_int(o.get("upnl_e8"))), "upnl_usd": usd_e8(up), "open_mtm_e8": (mtm := up - safe_int(o.get("open_fee_e8")) - safe_int(o.get("open_fund_e8"))), "open_mtm_usd": usd_e8(mtm), "hold_h": round_clean(safe_float(o.get("hold_secs")) / 3600.0, 3), "entry_iso": ns_to_iso(safe_int(o.get("entry_ts_ns"))), "l2a_enabled": arm in L2_ENABLED_ARMS} for o in ds["open_positions"] for d_now, d_min in (eval_open_dist_liq_pct(o),)), key=lambda r: (r["dist_liq_pct"], r["arm"], r["tier"], r["trade_id"]))
    le10, le15 = [r for r in op_rows if r["dist_liq_pct"] <= 10.0], [r for r in op_rows if r["dist_liq_pct"] <= 15.0]
    by_s10, by_a10 = defaultdict(int), defaultdict(int)
    for r in le10: by_s10[r["symbol"]] += 1; by_a10[r["arm"]] += 1
    open_out = {
        "total_open_positions": len(op_rows), "dist_liq_le_5pct_count": sum(int(r["dist_liq_pct"] <= 5.0) for r in op_rows), "dist_liq_le_10pct_count": len(le10), "dist_liq_le_15pct_count": len(le15),
        "min_dist_liq_reached_le_10pct_count": sum(int(r["min_dist_liq_pct"] <= 10.0) for r in op_rows), "le_10pct_total_upnl_usd": usd_e8(sum(r["upnl_e8"] for r in le10)), "le_15pct_total_upnl_usd": usd_e8(sum(r["upnl_e8"] for r in le15)),
        "le_10pct_by_symbol": dict(sorted(by_s10.items())), "le_10pct_by_arm": dict(sorted(by_a10.items())), "positions_le_10pct": le10,
        "watchlist_highlights": {"m4manual_t1000_strk": [r for r in op_rows if r["arm"] == "M4Manual" and r["tier"] == "Tier1000" and r["symbol"] == "STRKUSDT"], "m4manual_t2000_strk": [r for r in op_rows if r["arm"] == "M4Manual" and r["tier"] == "Tier2000" and r["symbol"] == "STRKUSDT"], "m4manual_all_strk": [r for r in op_rows if r["arm"] == "M4Manual" and r["symbol"] == "STRKUSDT"], "eden_le_15pct": [r for r in le15 if r["symbol"] == "EDENUSDT"], "dot_le_15pct": [r for r in le15 if r["symbol"] == "DOTUSDT"]},
    }
    return sym_out, open_out


def run_mod_wave112_liqs_l2a(ds: dict[str, Any], m88: dict[str, Any], m112: dict[str, Any], p88: dict[str, Any], p112: dict[str, Any], z112: dict[str, Any]) -> dict[str, Any]:
    """Execute Agent 1 112.44h forensic audit: +17 liqs, near10 44->90, L2A/L2B, M3Ref & 23 symbols."""
    ts88 = safe_int((m88.get("meta") or {}).get("ts_ns"))
    sec1 = _sec1_liqs_near10(ds, ts88, p88, p112, z112)
    sec2 = _sec2_l2a_l2b(ds, ts88, p88, p112)
    sec3 = _sec3_m3ref_leadership(ds, ts88, sec2)
    sec4_sym, sec4_open = _sec4_symbols_and_open(ds, m112)
    return sanitize_json({"module": "mod_wave112_liqs_l2a", "epistemic_tag": "[EMPIRICAL_REAL_112H]", "liquidations_and_near10_autopsy": sec1, "l2a_and_l2b_autopsy": sec2, "m3ref_realized_vs_mtm_leadership": sec3, "symbol_ranking_23_and_universes": sec4_sym, "critical_open_positions": sec4_open})
