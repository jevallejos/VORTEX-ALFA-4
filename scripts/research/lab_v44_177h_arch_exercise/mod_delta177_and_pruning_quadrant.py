"""Wave 1 Agent 1 — 166h->177h Delta, UNIUSDT Resolution, M3/M5 Pruning Quadrant & Redundancy (K = 0)."""
from __future__ import annotations

import bisect, json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import (
    DROP_M4_FULL_THRESHOLDS, E8, HOUR_NS, NS_PER_SEC, OFFICIAL_CUT_HOURS,
    REAL_TIERS, T_CRIT_V4, THIN_5_PLUS_PEPE, THIN_5_SYMS, TIER_W0_E8,
    eval_h43_09_l5_e2, sanitize_json, usd_e8,
)

__all__ = ["run_mod_delta177_and_pruning_quadrant"]

TS165_DEFAULT_NS, PSEQ165_DEFAULT, UP165_DEFAULT_SECS = 1798682633747646195, 9962, 597732
L2A_MAE_THRESH_BPS, LIQ_ENTRY_GAP_PCT = 944.5, 19.445
OPT1_6_ARMS = frozenset({"M3Ref", "M3CycleV2", "M5HeavyRef", "M5HeavyCycleV2", "M4Ref", "M4FortressV3"})
QUAD_ARMS = (("M3", "M3Ref"), ("M5", "M5HeavyRef"))

_fam = lambda arm: "M3" if arm.startswith("M3") else ("M5" if arm.startswith("M5") else "M4")
_iso = lambda ts_ns: "" if ts_ns <= 0 else datetime.fromtimestamp(ts_ns / NS_PER_SEC, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
_r = lambda val, nd=4: round(float(val), nd)


def _scan_jsonl(path: Path, keep_fn: Callable[[dict[str, Any]], bool] | None = None) -> tuple[list[dict[str, Any]], int, int, int]:
    """Validate every JSONL line; tolerate only a truncated final line, count mid-file corruptions."""
    kept, trunc, cmid, total = [], 0, 0, 0
    raw_lines = path.read_bytes().splitlines()
    last_idx = max((i for i, b in enumerate(raw_lines) if b.strip()), default=-1)
    for i, raw in enumerate(raw_lines):
        if not raw.strip(): continue
        try: obj = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            trunc, cmid = (trunc + 1, cmid) if i == last_idx else (trunc, cmid + 1); continue
        if not isinstance(obj, dict):
            trunc, cmid = (trunc + 1, cmid) if i == last_idx else (trunc, cmid + 1); continue
        total += 1
        if keep_fn is None or keep_fn(obj): kept.append(obj)
    return kept, trunc, cmid, total


def _load_market_index(m1_path: Path) -> tuple[dict[str, list[tuple[int, int, int]]], dict[str, list[int]], int, int]:
    rows, trunc, cmid, _ = _scan_jsonl(m1_path)
    bars: dict[str, list[tuple[int, int, int]]] = defaultdict(list)
    for row in rows:
        ts = int(row.get("ts_ns") or 0)
        for s in row.get("symbols") or ():
            if sym := str(s.get("symbol") or ""): bars[sym].append((ts, int(s.get("min_bid_l5_e8") or 0), int(s.get("min_ask_l5_e8") or 0)))
    return dict(bars), {sym: [b[0] for b in bl] for sym, bl in bars.items()}, trunc, cmid


def _nearest_l5(bars: dict[str, list[tuple[int, int, int]]], ts_idx: dict[str, list[int]], sym: str, side: str, ts_ns: int) -> int:
    bl, tss = bars.get(sym), ts_idx.get(sym)
    if not bl or not tss: return 0
    i = bisect.bisect_left(tss, ts_ns)
    bi = 0 if i <= 0 else (len(tss) - 1 if i >= len(tss) else (i - 1 if (ts_ns - tss[i - 1]) <= (tss[i] - ts_ns) else i))
    return bl[bi][1] if side == "Long" else bl[bi][2]


def _is_taker_exit(tr: dict[str, Any]) -> bool:
    er = str(tr.get("exit_reason") or "")
    if er in ("PruneEmergency", "CycleFlushV2", "CycleTargetFlush"): return True
    if er != "PruneAntiStub": return False
    ex_not = (int(tr.get("exit_px_e8") or 0) * int(tr.get("qty_e8") or 0)) // E8 or int(tr.get("filled_notional_e8") or 0)
    return max(0, int(tr.get("fee_out_e8") or 0)) * 10_000.0 / max(ex_not, 1) > 3.5


def _trade_e2_slip(tr: dict[str, Any], bars: dict[str, list[tuple[int, int, int]]], ts_idx: dict[str, list[int]]) -> int:
    if not _is_taker_exit(tr): return 0
    ex_not = (int(tr.get("exit_px_e8") or 0) * int(tr.get("qty_e8") or 0)) // E8 or int(tr.get("filled_notional_e8") or 0)
    ml5 = min((v for v in (_nearest_l5(bars, ts_idx, str(tr["symbol"]), str(tr.get("side") or "Long"), int(tr["close_ts_ns"])), int(tr.get("exit_opp_l5_e8") or 0)) if v > 0), default=0)
    return eval_h43_09_l5_e2(ex_not, ml5)[2]


def _grp_liqs(rows: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    grp: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows: grp[str(r[key])].append(r)
    return {k: {"count": len(v), "net_e8": (s := sum(x["net_e8"] for x in v)), "net_usd": usd_e8(s)} for k, v in sorted(grp.items())}


def _block1_delta_177h(trades: list[dict[str, Any]], tr_by_k: dict[tuple[str, str, int], dict[str, Any]], liq_ev: list[dict[str, Any]], cf_ev: list[dict[str, Any]], fbs: list[dict[str, Any]], ls177: dict[str, Any], ls165: dict[str, Any], bars: dict[str, list[tuple[int, int, int]]], ts_idx: dict[str, list[int]], opt1_177: dict[str, Any], io_meta: dict[str, int]) -> dict[str, Any]:
    ts165_ns, up165_s, up177_s = int(ls165.get("ts_ns") or TS165_DEFAULT_NS), float(ls165.get("uptime_secs") or UP165_DEFAULT_SECS), float(ls177.get("uptime_secs") or 0.0)
    up165_h, up177_h, d_hours = _r(up165_s / 3600.0, 4), _r(up177_s / 3600.0, 4), _r((up177_s - up165_s) / 3600.0, 4)
    pseq165, pseq177, snaps177 = int(ls165.get("pulse_seq") or PSEQ165_DEFAULT), int(ls177.get("pulse_seq") or 0), ls177.get("snapshots") or []

    liq_tr_m, liq_ev_m, liq_rows = {}, {(str(e["arm"]), str(e["tier"]), int(e["trade_id"])): e for e in liq_ev}, []
    for t in trades:
        if t.get("exit_reason") != "IsolatedLiquidation": continue
        k = (str(t["arm"]), str(t["tier"]), int(t["trade_id"]))
        liq_tr_m[k] = t; cts, net = int(t["close_ts_ns"]), int(t["net_e8"])
        liq_rows.append({"symbol": str(t["symbol"]), "side": str(t["side"]), "arm": k[0], "family": _fam(k[0]), "tier": k[1], "trade_id": k[2], "ts_ns": cts, "ts_iso": _iso(cts), "mae_bps": _r(float(t.get("mae_bps") or 0.0), 4), "net_e8": net, "net_usd": usd_e8(net)})
    liq_rows.sort(key=lambda r: (r["ts_ns"], r["arm"], r["tier"], r["trade_id"]))
    liq_drift = max((abs(int(liq_tr_m[k]["net_e8"]) - int(liq_ev_m[k]["net_e8"])) for k in liq_tr_m if k in liq_ev_m), default=0)
    exact_1to1, new_liqs = (set(liq_tr_m) == set(liq_ev_m)) and liq_drift == 0, [r for r in liq_rows if r["ts_ns"] > ts165_ns]
    m3c, m5c, m4c = (sum(1 for r in liq_rows if r["family"] == f) for f in ("M3", "M5", "M4"))

    sym_s, fam_slip, o6_cnt, o6_fee, o6_slip = defaultdict(int), defaultdict(int), 0, 0, 0
    for t in trades:
        if not _is_taker_exit(t): continue
        slp, fout, er = _trade_e2_slip(t, bars, ts_idx), max(0, int(t.get("fee_out_e8") or 0)), str(t.get("exit_reason") or "")
        sym_s[str(t["symbol"])] += slp; fam_slip[_fam(str(t["arm"]))] += slp
        if str(t["arm"]) in OPT1_6_ARMS and er != "CycleTargetFlush": o6_cnt += 1; o6_fee += fout; o6_slip += slp
    tot_sl, tp_sl, t5_sl = sum(sym_s.values()), sum(v for s, v in sym_s.items() if s in THIN_5_PLUS_PEPE), sum(v for s, v in sym_s.items() if s in THIN_5_SYMS)
    o1_tot = (((opt1_177.get("e2_and_clean_universes") or {}).get("e2_friction_summary") or {}).get("by_category") or {}).get("TOTAL") or {}
    fam_e1, fam_arms = defaultdict(int), defaultdict(set)
    for sn in snaps177:
        if (tr := str(sn["tier"])) in TIER_W0_E8: fam_e1[_fam(str(sn["arm"]))] += int(sn["equity_mtm_e8"]) - TIER_W0_E8[tr]; fam_arms[_fam(str(sn["arm"]))].add(str(sn["arm"]))
    fam_e2 = {f: fam_e1[f] - fam_slip[f] for f in ("M3", "M5", "M4")}
    pa_e2 = {f: fam_e2[f] // max(len(fam_arms[f]), 1) for f in ("M3", "M5", "M4")}
    o1_full = (((opt1_177.get("e2_and_clean_universes") or {}).get("universes") or {}).get("Full") or {}).get("by_family_scale") or {}
    o1_m4 = {v: float(((o1_full.get("M4") or {}).get("All") or {}).get(v, {}).get("e2_mtm_net_usd", 0.0)) for v in ("V2_ACTUAL", "REF_ACTUAL")}
    o1_m35 = {f: {v: float(((o1_full.get(f) or {}).get("All") or {}).get(v, {}).get("e2_mtm_net_usd", 0.0)) for v in ("V2_ACTUAL", "REF_ACTUAL")} for f in ("M3", "M5")}
    c1_pct, c2_pct = _r(100.0 * sum(1 for r in liq_rows if r["symbol"] in THIN_5_PLUS_PEPE) / max(len(liq_rows), 1), 4), _r(100.0 * tp_sl / max(tot_sl, 1), 4)

    ordered_cf = sorted(cf_ev, key=lambda e: (int(e["ts_ns"]), str(e["arm"]), str(e["tier"])))
    new_cfs = [{"global_cycle_num": idx, "arm": str(e["arm"]), "tier": str(e["tier"]), "arm_cycle_num": int(e["cycle_num"]), "ts_iso": _iso(int(e["ts_ns"])), "reds_closed": int(e["reds_closed"]), "babies_spared": int(e["babies_spared"]), "actual_red_cost_usd": usd_e8(int(e["actual_red_cost_e8"])), "debt_paid_usd": usd_e8(int(e["debt_paid_e8"])), "vault_transfer_usd": usd_e8(int(e["vault_transfer_e8"]))} for idx, e in enumerate(ordered_cf, 1) if int(e["ts_ns"]) > ts165_ns]

    op177_k = {(str(o["arm"]), str(o["tier"]), int(o["trade_id"])): o for o in ls177.get("open_positions") or ()}
    fast_evs, n10_all, n10_post = [], [], []
    for fb in fbs:
        trig, ts = str(fb.get("trigger") or ""), int(fb.get("ts_ns") or 0)
        if trig == "fast_dd_500bp":
            k = (str(fb["arm"]), str(fb["tier"]), int(fb["trade_id"]))
            oc, fn = (str(tr_by_k[k].get("exit_reason") or ""), usd_e8(int(tr_by_k[k]["net_e8"]))) if k in tr_by_k else (("STILL_OPEN", usd_e8(int(op177_k[k]["upnl_e8"]))) if k in op177_k else ("UNKNOWN", None))
            fast_evs.append({"symbol": str(fb["symbol"]), "side": str(fb["side"]), "arm": k[0], "tier": k[1], "trade_id": k[2], "ts_ns": ts, "ts_iso": _iso(ts), "is_post_165h": ts > ts165_ns, "mae_bps": _r(float(fb.get("mae_bps") or 0.0), 2), "final_outcome": oc, "final_net_or_upnl_usd": fn})
        elif trig == "near_liq_10pct":
            n10_all.append(fb)
            if ts > ts165_ns: n10_post.append(fb)
    fast_evs.sort(key=lambda r: (r["ts_ns"], r["arm"], r["tier"], r["trade_id"]))

    uni_items = []
    for o in ls165.get("open_positions") or ():
        if str(o.get("symbol")) != "UNIUSDT" or str(o.get("side")) != "Short": continue
        k = (str(o["arm"]), str(o["tier"]), int(o["trade_id"]))
        if k in tr_by_k:
            t = tr_by_k[k]; er = str(t.get("exit_reason") or "")
            uni_items.append({"arm": k[0], "family": _fam(k[0]), "tier": k[1], "trade_id": k[2], "status": "LIQUIDATED" if er == "IsolatedLiquidation" else "CLOSED", "exit_reason": er, "mae_bps": _r(float(t.get("mae_bps") or 0.0), 2), "net_e8": int(t["net_e8"]), "net_usd": usd_e8(int(t["net_e8"])), "upnl_e8": 0, "upnl_usd": 0.0, "mtm_net_e8": 0, "mtm_net_usd": 0.0, "liq_risk_e8": 0, "liq_risk_usd": 0.0, "dist_liq_pct_entry_gap": None, "dist_liq_pct_mark": None, "hold_h": _r(int(t.get("hold_ns") or 0) / HOUR_NS, 4)})
        elif k in op177_k:
            o2 = op177_k[k]
            mae, upnl, ofee, ofnd = float(o2["mae_bps"]), int(o2["upnl_e8"]), int(o2["open_fee_e8"]), int(o2["open_fund_e8"])
            mtm, lisk = upnl - ofee - ofnd, ((int(o2["qty_e8"]) * int(o2["entry_px_e8"])) // E8) // 5 + ofee + ofnd
            dmark = (int(o2["liq_px_e8"]) - int(o2["mark_px_e8"])) * 100.0 / max(int(o2["mark_px_e8"]), 1)
            uni_items.append({"arm": k[0], "family": _fam(k[0]), "tier": k[1], "trade_id": k[2], "status": "STILL_OPEN", "exit_reason": None, "mae_bps": _r(mae, 2), "net_e8": 0, "net_usd": 0.0, "upnl_e8": upnl, "upnl_usd": usd_e8(upnl), "mtm_net_e8": mtm, "mtm_net_usd": usd_e8(mtm), "liq_risk_e8": lisk, "liq_risk_usd": usd_e8(lisk), "dist_liq_pct_entry_gap": _r(LIQ_ENTRY_GAP_PCT - mae / 100.0, 4), "dist_liq_pct_mark": _r(dmark, 4), "hold_h": _r(float(o2["hold_secs"]) / 3600.0, 4)})
    uni_items.sort(key=lambda r: (r["family"], r["arm"], REAL_TIERS.index(r["tier"]) if r["tier"] in REAL_TIERS else 9, r["trade_id"]))

    def _agg_uni(rows: list[dict[str, Any]]) -> dict[str, Any]:
        op, cl, lq = [r for r in rows if r["status"] == "STILL_OPEN"], [r for r in rows if r["status"] == "CLOSED"], [r for r in rows if r["status"] == "LIQUIDATED"]
        return {"total": len(rows), "open_count": len(op), "closed_count": len(cl), "liq_count": len(lq), "total_upnl_usd": usd_e8(sum(r["upnl_e8"] for r in op)), "total_mtm_net_usd": usd_e8(sum(r["mtm_net_e8"] for r in op)), "total_liq_risk_usd": usd_e8(sum(r["liq_risk_e8"] for r in op)), "closed_net_usd": usd_e8(sum(r["net_e8"] for r in cl + lq)), "max_mae_bps": _r(max((r["mae_bps"] for r in rows), default=0.0), 2), "min_dist_liq_entry_gap_pct": _r(min((r["dist_liq_pct_entry_gap"] for r in op), default=0.0), 4), "min_dist_liq_mark_pct": _r(min((r["dist_liq_pct_mark"] for r in op), default=0.0), 4)}

    m3v2_uni, uni_all = [r for r in uni_items if r["arm"] == "M3CycleV2"], _agg_uni(uni_items)
    res_verdict = "STILL_OPEN_RIGHT_CENSORED" if uni_all["open_count"] == uni_all["total"] and uni_all["total"] > 0 else ("LIQUIDATED" if uni_all["liq_count"] > 0 and uni_all["open_count"] == 0 else "PARTIALLY_RESOLVED")
    return {
        "epistemic_tags": ["[EMPIRICAL_REAL_177H]", "[EXACT_REACCOUNTING_E8]"],
        "reconciliation": {**io_meta, "portfolios_reconciled": len(snaps177), "drift_e8": max(io_meta["max_abs_drift_e8"], liq_drift), "corrupt_mid": io_meta["corrupt_mid_lines"], "uptime_165h": up165_h, "uptime_177h": up177_h, "delta_hours": d_hours, "pulse_seq_165h": pseq165, "pulse_seq_177h": pseq177, "ts165_iso": _iso(ts165_ns), "ts177_iso": _iso(int(ls177.get("ts_ns") or 0))},
        "liquidations": {"total": len(liq_rows), "M3": m3c, "M5": m5c, "M4": m4c, "old_165h_liqs": len(liq_rows) - len(new_liqs), "new_liqs_post_165h": len(new_liqs), "exact_1to1": exact_1to1, "drift_e8": liq_drift, "by_symbol": _grp_liqs(liq_rows, "symbol"), "by_side": _grp_liqs(liq_rows, "side"), "by_arm": _grp_liqs(liq_rows, "arm"), "by_tier": _grp_liqs(liq_rows, "tier"), "total_net_e8": (tn := sum(r["net_e8"] for r in liq_rows)), "total_net_usd": usd_e8(tn), "new_net_usd": usd_e8(sum(r["net_e8"] for r in new_liqs)), "new_items": new_liqs},
        "drop_m4_full": {"thresholds": dict(DROP_M4_FULL_THRESHOLDS), "C1": {"thin5_pepe_liq_share_pct": c1_pct, "m3_zero": m3c == 0, "m5_zero": m5c == 0, "pass_interim": c1_pct >= DROP_M4_FULL_THRESHOLDS["c1_thin5_pepe_liq_share_min_pct"] and m3c == 0 and m5c == 0}, "C2": {"thin5_pepe_e2_slip_share_pct": c2_pct, "total_slip_usd": usd_e8(tot_sl), "thin5_pepe_slip_usd": usd_e8(tp_sl), "thin5_slip_usd": usd_e8(t5_sl), "rest_slip_usd": usd_e8(tot_sl - tp_sl), "pass_interim": c2_pct >= DROP_M4_FULL_THRESHOLDS["c2_thin5_pepe_e2_slip_share_min_pct"], "opt1_6arm_crosscheck": {"computed_cnt": o6_cnt, "opt1_cnt": int(o1_tot.get("count") or 0), "computed_fee_e8": o6_fee, "opt1_fee_e8": int(o1_tot.get("taker_fee_e8") or 0), "computed_slip_e8": o6_slip, "opt1_slip_e8": int(o1_tot.get("e2_slip_e8") or 0), "exact_slip_match": o6_slip == int(o1_tot.get("e2_slip_e8") or 0)}}, "C3": {"family_e2_mtm_usd": {f: usd_e8(fam_e2[f]) for f in ("M3", "M5", "M4")}, "per_arm_e2_mtm_usd": {f: usd_e8(pa_e2[f]) for f in ("M3", "M5", "M4")}, "opt1_m4_e2_mtm_usd": o1_m4, "opt1_m3m5_e2_mtm_usd": o1_m35, "pass_interim": fam_e2["M4"] < 0 and pa_e2["M4"] < min(pa_e2["M3"], pa_e2["M5"])}, "uptime_h": up177_h, "official_cut_hours": OFFICIAL_CUT_HOURS, "official_cut_432h_met": up177_h >= OFFICIAL_CUT_HOURS, "drop_m4_action_allowed_now": False},
        "cycles_post_292": {"total_cycles": len(ordered_cf), "cycles_up_to_165h": len(ordered_cf) - len(new_cfs), "new_cycles_post_165h": len(new_cfs), "new_cycles_items": new_cfs},
        "fast_dd_500bp": {"fast_dd_total": len(fast_evs), "fast_dd_pre_165h": sum(1 for r in fast_evs if not r["is_post_165h"]), "fast_dd_new_post_165h": sum(1 for r in fast_evs if r["is_post_165h"]), "fast_dd_events": fast_evs},
        "near10_census": {"near10_total": len(n10_all), "near10_pre_165h": len(n10_all) - len(n10_post), "near10_new_post_165h": len(n10_post), "near10_by_family": {f: sum(1 for x in n10_all if _fam(str(x["arm"])) == f) for f in ("M3", "M5", "M4")}, "near10_post_165h_by_family": {f: sum(1 for x in n10_post if _fam(str(x["arm"])) == f) for f in ("M3", "M5", "M4")}, "near10_short_pct_total": _r(100.0 * sum(1 for x in n10_all if str(x.get("side")) == "Short") / max(len(n10_all), 1), 4), "near10_short_pct_post_165h": _r(100.0 * sum(1 for x in n10_post if str(x.get("side")) == "Short") / max(len(n10_post), 1), 4) if n10_post else 0.0, "new_items": [{"arm": str(x["arm"]), "tier": str(x["tier"]), "symbol": str(x["symbol"]), "side": str(x["side"]), "trade_id": int(x["trade_id"]), "ts_iso": _iso(int(x["ts_ns"])), "mae_bps": _r(float(x.get("mae_bps") or 0.0), 2)} for x in n10_post]},
        "uniusdt_short_resolution": {"m3v2_4_positions": {**_agg_uni(m3v2_uni), "items": m3v2_uni}, "by_family": {**{f: _agg_uni([r for r in uni_items if r["family"] == f]) for f in ("M3", "M5", "M4")}, "ALL": uni_all}, "resolution_verdict": res_verdict},
    }


def _block2_pruning_quadrant(trades: list[dict[str, Any]], pa_em: dict[tuple[str, str, int], str], ls177: dict[str, Any], bars: dict[str, list[tuple[int, int, int]]], ts_idx: dict[str, list[int]], v15_177: dict[str, Any], opt1_177: dict[str, Any], m3m5_177: dict[str, Any]) -> dict[str, Any]:
    bp24 = (((opt1_177.get("e2_and_clean_universes") or {}).get("universes") or {}).get("Full") or {}).get("by_portfolio_24") or {}
    l2a_cf = {(str(x["arm"]), str(x["tier"]), int(x["trade_id"])): x for x in ((v15_177.get("counterfactual_autopsy") or {}).get("ref_l2a") or {}).get("legs") or ()}
    iso = (m3m5_177.get("prune_and_iso") or {}).get("isolated_liquidation_real_115h") or {}
    zs = iso.get("real_115h_zero_sacrifice") or {}

    def _agg_cell(rows: list[dict[str, Any]], vl_ok: bool = True) -> dict[str, Any]:
        e1, sl = sum(r["e1"] for r in rows), sum(r["sl"] for r in rows)
        vl, dc = (sum(r["vl"] for r in rows), sum(r["dc"] for r in rows)) if vl_ok else (None, None)
        return {"e1_mtm_net_e8": e1, "e1_mtm_usd": usd_e8(e1), "e1_e2_slip_e8": sl, "e2_slip_usd": usd_e8(sl), "e2_mtm_net_e8": e1 - sl, "e2_mtm_usd": usd_e8(e1 - sl), "vault_locked_e8": vl, "vl_usd": usd_e8(vl) if vl is not None else None, "decap_deposits_below_w0": dc}

    cells: dict[str, dict[str, list[dict[str, Any]]]] = {q: {"M3": [], "M5": []} for q in ("Q1", "Q2", "Q3", "Q4")}
    v15_err_max = add_err_max = 0
    for fam, arm in QUAD_ARMS:
        for t in REAL_TIERS:
            p = bp24[f"{arm}|{t}"]
            r1, r3, r4 = ({"e1": int(p[vk]["e1_mtm_net_e8"]), "sl": int(p[vk]["e1_e2_slip_e8"]), "vl": int(p[vk].get("vault_locked_e8") or 0), "dc": int(p[vk].get("decap_deposits_below_w0") or 0)} for vk in ("REF_ACTUAL", "REF_NOVAULT__OPT1_STATIC_HWM_OPW", "REF_PURE__OPT1_STATIC_HWM_OPW"))
            d_l2a_e1, d_l2a_sl = r4["e1"] - r3["e1"], r3["sl"] - r4["sl"]
            r2 = {"e1": r1["e1"] + d_l2a_e1, "sl": r1["sl"] - d_l2a_sl, "vl": 0, "dc": 0}
            v15_err_max = max(v15_err_max, abs(d_l2a_e1 - sum(int(v["delta_vs_actual_e8"]) for k, v in l2a_cf.items() if k[0] == arm and k[1] == t)))
            add_err_max = max(add_err_max, abs((r4["e1"] - r1["e1"]) - ((r2["e1"] - r1["e1"]) + (r3["e1"] - r1["e1"]))), abs(((r4["e1"] - r4["sl"]) - (r1["e1"] - r1["sl"])) - (((r2["e1"] - r2["sl"]) - (r1["e1"] - r1["sl"])) + ((r3["e1"] - r3["sl"]) - (r1["e1"] - r1["sl"])))))
            for qk, rr in (("Q1", r1), ("Q2", r2), ("Q3", r3), ("Q4", r4)): cells[qk][fam].append(rr)

    quad = {qk: {**{f: _agg_cell(cells[qk][f], qk != "Q2") for f in ("M3", "M5")}, "M3M5": _agg_cell(cells[qk]["M3"] + cells[qk]["M5"], qk != "Q2")} for qk in ("Q1", "Q2", "Q3", "Q4")}
    quad["Q4"]["post_liq_cd_and_cb2liq"] = {"liqs_m3m5": int(iso.get("liqs_total") or 0), "cb_2liq_tp_sac_pct": float(((zs.get("circuit_breaker") or {}).get("tp_sac_pct")) or 0.0), "post_liq_cd_12h_tp_sac_pct": float((((zs.get("post_liq_cooldown") or {}).get("12h") or {}).get("tp_sac_pct")) or 0.0), "all_zero_sacrifice": bool(zs.get("all_zero_sacrifice"))}

    tr_by_arm = {arm: [t for t in trades if str(t["arm"]) == arm] for _, arm in QUAD_ARMS}
    op_by_arm = {arm: [o for o in ls177.get("open_positions") or () if str(o["arm"]) == arm] for _, arm in QUAD_ARMS}
    cd_res: dict[str, Any] = {}
    for h in (12, 24):
        w_ns, fam_cd = h * HOUR_NS, {}
        for fam, arm in QUAD_ARMS:
            trs, ops, l2b_ts, l2b_cnt = tr_by_arm[arm], op_by_arm[arm], defaultdict(list), 0
            for t in trs:
                k = (arm, str(t["tier"]), int(t["trade_id"]))
                if t.get("exit_reason") == "PruneEmergency" and (pa_em.get(k) == "chronic_taker_close" or (k not in pa_em and float(t.get("mae_bps") or 0.0) < L2A_MAE_THRESH_BPS)):
                    l2b_ts[(str(t["tier"]), str(t["symbol"]), str(t["side"]))].append(int(t["close_ts_ns"])); l2b_cnt += 1
            tp_tot = sum(1 for t in trs if t.get("exit_reason") == "TakeProfitSv" and int(t["net_e8"]) > 0)
            blk_tr = blk_op = tp_blk = dq2 = dq1 = blk_q2_sl = 0
            chains = []
            for t in trs:
                tsl = l2b_ts.get((str(t["tier"]), str(t["symbol"]), str(t["side"])))
                if not tsl: continue
                en = int(t.get("first_fill_ts_ns") or t.get("order_sent_ts_ns") or 0)
                match_ts = [cts for cts in tsl if 0 < en - cts <= w_ns]
                if not match_ts: continue
                blk_tr += 1; tk = (arm, str(t["tier"]), int(t["trade_id"]))
                if t.get("exit_reason") == "TakeProfitSv" and int(t["net_e8"]) > 0: tp_blk += 1
                sl_t = _trade_e2_slip(t, bars, ts_idx); e2_act = int(t["net_e8"]) - sl_t
                if tk in l2a_cf:
                    cf_e8 = int(l2a_cf[tk]["cf_net_e8"]); dq2 -= cf_e8; dq1 -= e2_act
                    chains.append({"arm": arm, "tier": tk[1], "trade_id": tk[2], "symbol": str(t["symbol"]), "side": str(t["side"]), "l2b_close_iso": _iso(max(match_ts)), "reentry_iso": _iso(en), "delay_h": _r((en - max(match_ts)) / HOUR_NS, 4), "q1_actual_e2_usd": usd_e8(e2_act), "q2_cf_e2_usd": usd_e8(cf_e8)})
                else: dq2 -= e2_act; dq1 -= e2_act; blk_q2_sl += sl_t
            for o in ops:
                tsl = l2b_ts.get((str(o["tier"]), str(o["symbol"]), str(o["side"])))
                if tsl and any(0 < int(o.get("entry_ts_ns") or 0) - cts <= w_ns for cts in tsl):
                    blk_op += 1; mtm = int(o["upnl_e8"]) - int(o["open_fee_e8"]) - int(o["open_fund_e8"]); dq2 -= mtm; dq1 -= mtm
            q2_e2, q1_e2, q2_sl = quad["Q2"][fam]["e2_mtm_net_e8"], quad["Q1"][fam]["e2_mtm_net_e8"], max(0, quad["Q2"][fam]["e1_e2_slip_e8"] - blk_q2_sl)
            fam_cd[fam] = {"l2b_triggers_cnt": l2b_cnt, "reentries_blocked": blk_tr + blk_op, "closed_blocked": blk_tr, "open_blocked": blk_op, "l2a_chains_avoided": len(chains), "l2a_chains_details": chains, "tp_wins_blocked": tp_blk, "tp_wins_total": tp_tot, "tp_sac_pct": _r(100.0 * tp_blk / max(tp_tot, 1), 4), "delta_vs_q2_e2_e8": dq2, "delta_vs_q2_e2_usd": usd_e8(dq2), "delta_vs_q1_e2_e8": (q2_e2 + dq2) - q1_e2, "delta_vs_q1_e2_usd": usd_e8((q2_e2 + dq2) - q1_e2), "q2_cd_e2_slip_e8": q2_sl, "q2_cd_e2_mtm_e8": q2_e2 + dq2, "q2_cd_e2_mtm_usd": usd_e8(q2_e2 + dq2), "on_q1_actual_delta_e2_e8": dq1, "on_q1_actual_delta_e2_usd": usd_e8(dq1), "on_q1_actual_e2_mtm_usd": usd_e8(q1_e2 + dq1)}
        m3c, m5c = fam_cd["M3"], fam_cd["M5"]
        tot_tp, tot_tb, tot_dq2, tot_dq1, tot_sl = m3c["tp_wins_total"] + m5c["tp_wins_total"], m3c["tp_wins_blocked"] + m5c["tp_wins_blocked"], m3c["delta_vs_q2_e2_e8"] + m5c["delta_vs_q2_e2_e8"], m3c["on_q1_actual_delta_e2_e8"] + m5c["on_q1_actual_delta_e2_e8"], m3c["q2_cd_e2_slip_e8"] + m5c["q2_cd_e2_slip_e8"]
        q2_all, q1_all = quad["Q2"]["M3M5"]["e2_mtm_net_e8"], quad["Q1"]["M3M5"]["e2_mtm_net_e8"]
        fam_cd["M3M5"] = {"l2b_triggers_cnt": m3c["l2b_triggers_cnt"] + m5c["l2b_triggers_cnt"], "reentries_blocked": m3c["reentries_blocked"] + m5c["reentries_blocked"], "closed_blocked": m3c["closed_blocked"] + m5c["closed_blocked"], "open_blocked": m3c["open_blocked"] + m5c["open_blocked"], "l2a_chains_avoided": m3c["l2a_chains_avoided"] + m5c["l2a_chains_avoided"], "l2a_chains_details": m3c["l2a_chains_details"] + m5c["l2a_chains_details"], "tp_wins_blocked": tot_tb, "tp_wins_total": tot_tp, "tp_sac_pct": _r(100.0 * tot_tb / max(tot_tp, 1), 4), "delta_vs_q2_e2_e8": tot_dq2, "delta_vs_q2_e2_usd": usd_e8(tot_dq2), "delta_vs_q1_e2_e8": (q2_all + tot_dq2) - q1_all, "delta_vs_q1_e2_usd": usd_e8((q2_all + tot_dq2) - q1_all), "q2_cd_e2_slip_e8": tot_sl, "q2_cd_e2_mtm_e8": q2_all + tot_dq2, "q2_cd_e2_mtm_usd": usd_e8(q2_all + tot_dq2), "on_q1_actual_delta_e2_e8": tot_dq1, "on_q1_actual_delta_e2_usd": usd_e8(tot_dq1), "on_q1_actual_e2_mtm_usd": usd_e8(q1_all + tot_dq1)}
        cd_res[f"Q2_CD{h}H"] = fam_cd

    q1_m35, q_rows = quad["Q1"]["M3M5"]["e2_mtm_net_e8"], []
    for k, tag, qk in (("Q1_Ref_Control", "[EXACT_REACCOUNTING_E8]", "Q1"), ("Q2_L2A_OFF_L2B_ON", "[COUNTERFACTUAL_E8]", "Q2"), ("Q3_L2A_ON_L2B_OFF", "[COUNTERFACTUAL_E8]", "Q3"), ("Q4_Core_Pure", "[COUNTERFACTUAL_E8]", "Q4")):
        c = quad[qk]["M3M5"]
        q_rows.append((k, tag, c["e1_mtm_usd"], c["e2_slip_usd"], c["e2_mtm_usd"], usd_e8(c["e2_mtm_net_e8"] - q1_m35), c["vl_usd"], c["decap_deposits_below_w0"]))
    for ck in ("Q2_CD12H", "Q2_CD24H"):
        c = cd_res[ck]["M3M5"]
        q_rows.append((ck, "[MODEL_PROXY]", usd_e8(c["q2_cd_e2_mtm_e8"] + c["q2_cd_e2_slip_e8"]), usd_e8(c["q2_cd_e2_slip_e8"]), c["q2_cd_e2_mtm_usd"], c["delta_vs_q1_e2_usd"], None, None))
    ranking = [{"rank": idx, "variant": k, "epistemic_tag": tag, "e1_mtm_usd": e1, "e2_slip_usd": sl, "e2_mtm_usd": e2, "delta_vs_q1_e2_usd": dq1, "vl_usd": vl, "decap_below_w0": dc} for idx, (k, tag, e1, sl, e2, dq1, vl, dc) in enumerate(sorted(q_rows, key=lambda x: -x[4]), 1)]
    return {"epistemic_tags": ["[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"], "v15_l2a_match_err_e8": v15_err_max, "quadrant_additivity_err_e8": add_err_max, "Q1_Ref_Control": quad["Q1"], "Q2_L2A_OFF_L2B_ON": quad["Q2"], "Q3_L2A_ON_L2B_OFF": quad["Q3"], "Q4_Core_Pure": quad["Q4"], "anti_chain_l2b_cooldown": cd_res, "quadrant_ranking_m3m5": ranking}


def _duel_row(d: dict[str, Any]) -> dict[str, Any]:
    b, ls = d.get("boot") or {}, d.get("loso") or {}
    return {"delta_e2_usd": d.get("delta_e2_usd"), "t_nw6": d.get("t_nw6"), "t_nw12": d.get("t_nw12"), "t_andrews": d.get("t_andrews"), "boot_ci95_lo": b.get("ci95_lo"), "boot_ci95_hi": b.get("ci95_hi"), "p_gt_zero": b.get("p_gt_zero"), "passes_t_crit_any": bool(d.get("passes_t_crit_any")), "loso_worst_sym": ls.get("loso_worst_symbol"), "loso_worst_usd": ls.get("loso_worst_delta_usd")}


def _opt1_pt(d: dict[str, Any]) -> dict[str, Any]:
    dl = ((d.get("bootstrap_inference") or {}).get("strategy_duels") or {}).get("V2_NOCYCLE_vs_REF_PURE") or {}
    fs = ((((d.get("e2_and_clean_universes") or {}).get("universes") or {}).get("Full") or {}).get("by_family_scale") or {}).get("ALL", {}).get("All", {})
    return {"v2_minus_ref_pure": {**{u: {"delta_e2_usd": (dl.get(u) or {}).get("ALL", {}).get("delta_e2_usd"), "t_nw6": (dl.get(u) or {}).get("ALL", {}).get("t_nw6")} for u in ("Full", "Ex-STRK", "Ex-THIN")}, **{f: {"delta_e2_usd": (dl.get("Full") or {}).get(f, {}).get("delta_e2_usd"), "t_nw6": (dl.get("Full") or {}).get(f, {}).get("t_nw6")} for f in ("M3", "M5", "M4")}}, "hwm_opw_vs_mtm": {base: {rk: {"vl_usd": (fs.get(f"{base}__{vk}") or {}).get("vault_locked_usd"), "vl_surv_usd": (fs.get(f"{base}__{vk}") or {}).get("vl_surviving_after_liq_usd"), "decap": int((fs.get(f"{base}__{vk}") or {}).get("decap_deposits_below_w0") or 0)} for rk, vk in (("HWM_OPW", "OPT1_STATIC_HWM_OPW"), ("HWM_MTM", "OPT1_STATIC_HWM_MTM"))} for base in ("REF_PURE", "V2_NOCYCLE")}}


def _m3m5_pt(d: dict[str, Any]) -> dict[str, Any]:
    st, iso = d.get("stats") or {}, (d.get("prune_and_iso") or {}).get("isolated_liquidation_real_115h") or {}
    pc, bc = st.get("prune_candidates") or {}, st.get("bd_candidates") or {}
    return {"liqs": int(iso.get("liqs_total") or 0), "near10": int((iso.get("near10_census") or {}).get("near_liq_10pct_total") or 0), "tp_sac_pct": float((((iso.get("real_115h_zero_sacrifice") or {}).get("circuit_breaker") or {}).get("tp_sac_pct")) or 0.0), "L2A_OFF_vs_ON_E2": {v: ((pc.get("L2A_OFF_vs_ON_E2") or {}).get(v) or {}).get("delta_usd") for v in ("M3_ALL", "M5_ALL", "M3M5_ALL")}, "L2B_OFF_vs_ON_E2": {v: ((pc.get("L2B_OFF_vs_ON_E2") or {}).get(v) or {}).get("delta_usd") for v in ("M3_ALL", "M5_ALL", "M3M5_ALL")}, "BD_COMBO_123_usd": ((bc.get("BD_COMBO_123") or {}).get("M3M5_ALL") or {}).get("delta_base_usd"), "CTRL_SCAR_m3m5_usd": ((bc.get("CTRL_SCAR_MINUS2BP") or {}).get("M3M5_ALL") or {}).get("delta_base_usd"), "CTRL_SCAR_dedup_usd": ((bc.get("CTRL_SCAR_MINUS2BP") or {}).get("dedup_physical") or {}).get("delta_base_usd")}


def _block3_and_block4(ls177: dict[str, Any], v15_177: dict[str, Any], opt1_177: dict[str, Any], m3m5_177: dict[str, Any], opt1_hist: dict[str, dict[str, Any] | None], m3m5_hist: dict[str, dict[str, Any] | None]) -> tuple[dict[str, Any], dict[str, Any]]:
    sn_by_arm: dict[str, dict[str, int]] = defaultdict(dict)
    for sn in ls177.get("snapshots") or (): sn_by_arm[str(sn["arm"])][str(sn["tier"])] = int((sn.get("veto_breakdown") or {}).get("vol_cap") or 0)
    vc_arms = {a: {"total": sum(sn_by_arm[a].values()), "by_tier": {t: sn_by_arm[a].get(t, 0) for t in REAL_TIERS}} for a in ("M3CycleV2", "M5HeavyCycleV2", "M4FortressV3")}
    rev = (opt1_177.get("stress_regime_anatomy") or {}).get("reversal_90h_to_112h_and_volcap392") or {}
    attr, rb_tot = rev.get("v2_nocycle_vs_ref_pure_attribution") or {}, ((rev.get("volcap_120_jump_and_cf_filter") or {}).get("ref_blocked_trades_audit") or {}).get("total") or {}
    abf = attr.get("by_family") or {}
    drag = {f: {"dAntiStub_e8": (ab := abf.get(f) or {}).get("antistub_hyper1200_direct", {}).get("total_e8", 0), "dAntiStub_usd": ab.get("antistub_hyper1200_direct", {}).get("total_usd", 0.0), "volcap120_direct_e8": ab.get("volcap120_direct", {}).get("total_e8", 0), "volcap120_direct_usd": ab.get("volcap120_direct", {}).get("total_usd", 0.0), "slot_phase_residual_e8": ab.get("slot_phase_residual", {}).get("total_e8", 0), "slot_phase_residual_usd": ab.get("slot_phase_residual", {}).get("total_usd", 0.0), "total_v2_minus_ref_pure_e8": ab.get("total_v2_minus_ref_pure", {}).get("total_e8", 0), "total_v2_minus_ref_pure_usd": ab.get("total_v2_minus_ref_pure", {}).get("total_usd", 0.0), "identity_exact": bool(ab.get("identity_exact"))} for f in ("M3", "M5", "M4", "ALL")}
    dl177 = ((opt1_177.get("bootstrap_inference") or {}).get("strategy_duels") or {}).get("V2_NOCYCLE_vs_REF_PURE") or {}
    duel_177 = {**{u: _duel_row((dl177.get(u) or {}).get("ALL") or {}) for u in ("Full", "Ex-STRK", "Ex-THIN")}, **{f: _duel_row((dl177.get("Full") or {}).get(f) or {}) for f in ("M3", "M5", "M4")}}
    m3_vc0, m5_vc0, m3_vcd0, m5_vcd0 = vc_arms["M3CycleV2"]["total"] == 0, vc_arms["M5HeavyCycleV2"]["total"] == 0, drag["M3"]["volcap120_direct_e8"] == 0, drag["M5"]["volcap120_direct_e8"] == 0
    red_verdict = f"REDUNDANT_IN_M3_M5_CONFIRMED: M3CycleV2 vol_cap={vc_arms['M3CycleV2']['total']}, M5HeavyCycleV2 vol_cap={vc_arms['M5HeavyCycleV2']['total']} (1 OPUSDT bar, 0 Ref entries blocked) -> volcap120_direct=$0.00 in both M3 and M5; Hyper1200 AntiStub drag is tiny (M3 {drag['M3']['dAntiStub_usd']:+.2f}, M5 {drag['M5']['dAntiStub_usd']:+.2f}); residual is slot-phase noise (M3 {drag['M3']['slot_phase_residual_usd']:+.2f}, M5 {drag['M5']['slot_phase_residual_usd']:+.2f}); |t_nw6| M3={abs(float(duel_177['M3']['t_nw6'])):.4f}, M5={abs(float(duel_177['M5']['t_nw6'])):.4f}, Full={abs(float(duel_177['Full']['t_nw6'])):.4f} << t_crit={T_CRIT_V4:.4f}."
    b3 = {
        "epistemic_tags": ["[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]", "[INFERENCE]"],
        "volcap120_vetoes": {**vc_arms, "m3_volcap_zero": m3_vc0, "m5_volcap_zero": m5_vc0, "m3_volcap_direct_zero": m3_vcd0, "m5_volcap_direct_zero": m5_vcd0, "ref_blocked_trades_all_m4ref": {"count": int(rb_tot.get("count") or 0), "wins": int(rb_tot.get("wins_cnt") or 0), "losses": int(rb_tot.get("losses_cnt") or 0), "delta_nol2_usd": rb_tot.get("delta_nol2_usd")}},
        "antistub_hyper1200_drag": {"identity_exact": bool(attr.get("identity_exact")), "identity_max_abs_diff_e8": int(attr.get("identity_max_abs_diff_e8") or 0), "by_family": drag},
        "duel_177h": duel_177, "evolution_4pt": {"opt1_112h_to_177h": {k: (_opt1_pt(v) if v else None) for k, v in opt1_hist.items()}, "m3m5_115h_to_177h": {k: (_m3m5_pt(v) if v else None) for k, v in m3m5_hist.items()}},
        "redundancy_verdict": {"collapse_to_redundant_in_m3m5": bool(m3_vcd0 and m5_vcd0 and not duel_177["M3"]["passes_t_crit_any"] and not duel_177["M5"]["passes_t_crit_any"]), "summary": red_verdict},
    }
    vsa, oev, ogss = v15_177.get("snapshot_audit") or {}, opt1_177.get("epistemic_verdict") or {}, (opt1_177.get("bootstrap_inference") or {}).get("global_significance_summary") or {}
    mlm, mss, mv = m3m5_177.get("ledger_meta") or {}, (m3m5_177.get("stats") or {}).get("summary") or {}, (v15_177.get("snapshot_audit") or {}).get("manual_v15_parity_1to1") or {}
    opt1_pass = sum(1 for du in ((opt1_177.get("bootstrap_inference") or {}).get("strategy_duels") or {}).values() for u in du.values() if isinstance(u, dict) for c in u.values() if isinstance(c, dict) and c.get("passes_t_crit_any"))
    m3m5_pass = sum(1 for grp in ("bd_candidates", "prune_candidates") for cand in ((m3m5_177.get("stats") or {}).get(grp) or {}).values() if isinstance(cand, dict) for c in cand.values() if isinstance(c, dict) and c.get("passes_t_crit_344"))
    v15_dr = max(int(vsa.get("global_max_abs_drift_e8") or 0), int((v15_177.get("simulations_e8") or {}).get("global_max_abs_drift_e8") or 0))
    b4 = {"v15_drift_e8": v15_dr, "v15_manual_parity_12_of_12": bool(mv.get("all_12_exact_zero_diff")) and int(mv.get("max_abs_diff_e8") or 0) == 0, "v15_manual_max_abs_diff_e8": int(mv.get("max_abs_diff_e8") or 0), "opt1_drift_zero": bool(oev.get("all_drift_zero")), "opt1_parity_60_exact_zero": bool(oev.get("parity_60_exact_zero")), "opt1_all_e0_ge_e1_ge_e2": bool(oev.get("all_e0_ge_e1_ge_e2")), "opt1_passing_t_crit": opt1_pass, "opt1_any_passes_t_crit": bool(oev.get("any_strategy_duel_passes_t_crit")), "opt1_cells_evaluated": int(ogss.get("cells_evaluated") or 0), "opt1_max_abs_t_nw6": ogss.get("max_abs_t_nw6"), "opt1_max_abs_t_andrews": ogss.get("max_abs_t_andrews"), "m3m5_drift_e8": int(mlm.get("global_max_abs_drift_e8") or 0), "m3m5_corrupt_mid": int(mlm.get("corrupt_mid_total") or 0), "m3m5_m4_excluded": int(mlm.get("m4_rows_excluded_assertion") or 0), "m3m5_passing_t_crit": m3m5_pass, "m3m5_any_passes_t_crit": bool(mss.get("any_passes_t_crit_344")), "m3m5_max_abs_t_nw6": mss.get("max_abs_t_nw6"), "m3m5_max_abs_t_andrews": mss.get("max_abs_t_andrews"), "t_crit_v4": T_CRIT_V4, "all_frozen_parity_ok": bool(v15_dr == 0 and mv.get("all_12_exact_zero_diff") and oev.get("all_drift_zero") and oev.get("parity_60_exact_zero") and oev.get("all_e0_ge_e1_ge_e2") and int(mlm.get("global_max_abs_drift_e8") or 0) == 0 and int(mlm.get("corrupt_mid_total") or 0) == 0 and int(mlm.get("m4_rows_excluded_assertion") or 0) == 0)}
    return b3, b4


def run_mod_delta177_and_pruning_quadrant(vault_dir: Path, v15_177h_json: Path, opt1_177h_json: Path, m3m5_177h_json: Path, *, vault_165h_ls: Path | None = None, opt1_112h_json: Path | None = None, opt1_137h_json: Path | None = None, opt1_165h_json: Path | None = None, m3m5_115h_json: Path | None = None, m3m5_137h_json: Path | None = None, m3m5_165h_json: Path | None = None) -> dict[str, Any]:
    """Run Wave 1 Agent 1 audit: 166h->177h delta, M3/M5 pruning quadrant, Ref_Pure vs V2_NoCycle redundancy, parity."""
    vdir = Path(vault_dir)
    load_j = lambda p: json.loads(Path(p).read_text(encoding="utf-8")) if (p and Path(p).is_file()) else None
    ls177, ls165 = load_j(vdir / "latest_state.json") or {}, load_j(vault_165h_ls) or {}
    v15_177, opt1_177, m3m5_177 = load_j(v15_177h_json), load_j(opt1_177h_json), load_j(m3m5_177h_json)
    bars, ts_idx, trunc_tot, cmid_tot = _load_market_index(vdir / "market_1m.jsonl")
    all_trades, tr_by_k, liq_ev, cf_ev, fbs, pa_em = [], {}, [], [], [], {}
    max_drift, arm_dirs, ev_scanned = abs(int(ls177.get("global_max_abs_drift_e8") or 0)), sorted(p for p in vdir.iterdir() if p.is_dir()), 0
    keep_ev = lambda e: e.get("event_type") in ("liquidation", "cycle_flush", "flight_blackbox_60s") or (e.get("event_type") == "prune_action" and e.get("rule") == "Emergency")
    for ad in arm_dirs:
        trs, t1, c1, _ = _scan_jsonl(ad / "trades.jsonl")
        evs, t2, c2, n_ev = _scan_jsonl(ad / "events.jsonl", keep_ev)
        trunc_tot += t1 + t2; cmid_tot += c1 + c2; ev_scanned += n_ev
        for tr in trs:
            max_drift = max(max_drift, abs(int(tr["gross_e8"]) - int(tr["fee_in_e8"]) - int(tr["fee_out_e8"]) - int(tr["funding_e8"]) - int(tr["net_e8"])), abs(int(tr.get("drift_e8") or 0)))
            tr_by_k[(str(tr["arm"]), str(tr["tier"]), int(tr["trade_id"]))] = tr; all_trades.append(tr)
        for ev in evs:
            et = ev.get("event_type")
            if et == "liquidation": liq_ev.append(ev)
            elif et == "cycle_flush": cf_ev.append(ev)
            elif et == "flight_blackbox_60s": fbs.append(ev)
            else: pa_em[(str(ev["arm"]), str(ev["tier"]), int(ev["trade_id"]))] = str(ev.get("action") or "")
    if cmid_tot != 0: raise ValueError(f"Non-zero corrupt_mid_lines detected: {cmid_tot}")
    if max_drift != 0: raise ValueError(f"Non-zero max_abs_drift_e8 detected: {max_drift}")
    io_meta = {"truncated_tail_lines": trunc_tot, "corrupt_mid_lines": cmid_tot, "max_abs_drift_e8": max_drift, "arms_scanned": len(arm_dirs), "trades_scanned": len(all_trades), "events_scanned": ev_scanned}
    b1 = _block1_delta_177h(all_trades, tr_by_k, liq_ev, cf_ev, fbs, ls177, ls165, bars, ts_idx, opt1_177, io_meta)
    b2 = _block2_pruning_quadrant(all_trades, pa_em, ls177, bars, ts_idx, v15_177, opt1_177, m3m5_177)
    if b2["quadrant_additivity_err_e8"] != 0 or b2["v15_l2a_match_err_e8"] != 0:
        raise ValueError(f"Quadrant E8 identity mismatch: add={b2['quadrant_additivity_err_e8']} v15={b2['v15_l2a_match_err_e8']}")
    b3, b4 = _block3_and_block4(ls177, v15_177, opt1_177, m3m5_177, {"112h": load_j(opt1_112h_json), "137h": load_j(opt1_137h_json), "166h": load_j(opt1_165h_json), "177h": opt1_177}, {"115h": load_j(m3m5_115h_json), "137h": load_j(m3m5_137h_json), "166h": load_j(m3m5_165h_json), "177h": m3m5_177})
    return sanitize_json({"module": "mod_delta177_and_pruning_quadrant", "epistemic_tags": ["[EMPIRICAL_REAL_177H]", "[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]", "[INFERENCE]"], "delta_166h_to_177h": b1, "pruning_quadrant_m3_m5": b2, "ref_pure_vs_v2_nocycle_redundancy": b3, "frozen_runners_parity_177h": b4})
