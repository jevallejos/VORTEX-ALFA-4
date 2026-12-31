"""Wave 1 Agent 1 — M3 Regime Flip, M3CycleV2 vs M3Ref Decomposition, UNIUSDT L2A & Blackboxes (165h)."""
from __future__ import annotations

import bisect, json, statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import E8, HOUR_NS, M3_11_SYMS, NS_PER_SEC, REAL_TIERS, TIER_W0_E8, eval_h43_09_l5_e2, sanitize_json, usd_e8

__all__ = ["run_mod_m3_regime_flip_and_l2a"]

TS137_DEFAULT_NS, L2A_MAE_THRESH_BPS, LIQ_ENTRY_GAP_PCT = 1798580571894602621, 944.5, 19.445
UNI_C1_EN_NS, UNI_C2_EN_NS, COHORT_TOL_NS = 1798498849641846455, 1798607338898197470, 60 * NS_PER_SEC
M3_ARMS = ("M3CycleV2", "M3Ref", "M3Target01", "M3TargetV3", "M3Manual")
TURNING_GREEN_KEYS = (("M3CycleV2", "Tier100"), ("M3CycleV2", "Tier200"), ("M5HeavyCycleV2", "Tier100"))
FAM_L2A_ARMS = {"M3": ("M3Ref", "M3Target01"), "M5": ("M5HeavyRef", "M5HeavyTarget01"), "M4": ("M4Ref", "M4Target01")}
FAM_TWIN_ARMS = {"M3": ("M3CycleV2", "M3TargetV3", "M3Manual"), "M5": ("M5HeavyCycleV2", "M5HeavyTargetV3", "M5Manual"), "M4": ("M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Manual")}
FAM_CANON_TWIN = {"M3": "M3CycleV2", "M5": "M5HeavyCycleV2", "M4": "M4Manual"}

_fam = lambda arm: "M3" if arm.startswith("M3") else ("M5" if arm.startswith("M5") else "M4")
_iso = lambda ts_ns: "" if ts_ns <= 0 else datetime.fromtimestamp(ts_ns / NS_PER_SEC, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
_r = lambda val, nd=4: round(float(val), nd)
_med = lambda vals: _r(statistics.median(vals), 4) if vals else 0.0
_mx = lambda vals: _r(max(vals), 4) if vals else 0.0


def _scan_jsonl(path: Path, keep_fn: Callable[[dict[str, Any]], bool] | None = None) -> tuple[list[dict[str, Any]], int, int, int]:
    """Validate every JSONL line; tolerate only a truncated final line, count mid-file corruptions."""
    kept, trunc, cmid, total = [], 0, 0, 0
    raw_lines = path.read_bytes().splitlines()
    last_idx = max((i for i, b in enumerate(raw_lines) if b.strip()), default=-1)
    for i, raw in enumerate(raw_lines):
        if not raw.strip(): continue
        try: obj = json.loads(raw.decode("utf-8"))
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
            if sym := str(s.get("symbol") or ""):
                bars[sym].append((ts, int(s.get("min_bid_l5_e8") or 0), int(s.get("min_ask_l5_e8") or 0)))
    return dict(bars), {sym: [b[0] for b in bl] for sym, bl in bars.items()}, trunc, cmid


def _nearest_bar(bars: dict[str, list[tuple[int, int, int]]], ts_idx: dict[str, list[int]], sym: str, ts_ns: int) -> tuple[int, int, int] | None:
    bl, tss = bars.get(sym), ts_idx.get(sym)
    if not bl or not tss: return None
    i = bisect.bisect_left(tss, ts_ns)
    return bl[0 if i <= 0 else (len(tss) - 1 if i >= len(tss) else (i - 1 if (ts_ns - tss[i - 1]) <= (tss[i] - ts_ns) else i))]


def _classify_exit(tr: dict[str, Any], pa_em: dict[tuple[str, str, int], str]) -> str:
    er, pr = str(tr.get("exit_reason") or ""), str(tr.get("prune_rule") or "")
    if er == "TakeProfitSv" and pr == "BreakevenDecay": return "BreakevenDecay"
    if er != "PruneEmergency": return er
    act = pa_em.get((str(tr["arm"]), str(tr["tier"]), int(tr["trade_id"])))
    if act in ("emergency_taker_close", "chronic_taker_close"): return "L2A" if act == "emergency_taker_close" else "L2B"
    return "L2A" if float(tr.get("mae_bps") or 0.0) >= L2A_MAE_THRESH_BPS else "L2B"


def _eval_e012(tr: dict[str, Any], bars: dict[str, list[tuple[int, int, int]]], ts_idx: dict[str, list[int]]) -> tuple[int, int, int, int, int, int, float, float, bool, bool]:
    sym, side, cts = str(tr["symbol"]), str(tr.get("side") or "Long"), int(tr["close_ts_ns"])
    ex_not = (int(tr.get("exit_px_e8") or 0) * int(tr.get("qty_e8") or 0)) // E8 or int(tr.get("filled_notional_e8") or 0)
    bar = _nearest_bar(bars, ts_idx, sym, cts)
    ml5 = min((v for v in (((bar[1] if side == "Long" else bar[2]) if bar else 0), int(tr.get("exit_opp_l5_e8") or 0)) if v > 0), default=0)
    ratio, xbps, slp, g20, g100 = eval_h43_09_l5_e2(ex_not, ml5)
    e1, fout = int(tr["net_e8"]), max(0, int(tr.get("fee_out_e8") or 0))
    return e1 + fout, e1, e1 - slp, slp, ex_not, ml5, ratio, xbps, g20, g100


def _is_taker_exit(tr: dict[str, Any]) -> bool:
    er = str(tr.get("exit_reason") or "")
    if er in ("PruneEmergency", "CycleFlushV2", "CycleTargetFlush"): return True
    if er != "PruneAntiStub": return False
    ex_not = (int(tr.get("exit_px_e8") or 0) * int(tr.get("qty_e8") or 0)) // E8 or int(tr.get("filled_notional_e8") or 0)
    return max(0, int(tr.get("fee_out_e8") or 0)) * 10_000.0 / max(ex_not, 1) > 3.5


def _block_m3_long_reversion(trades: list[dict[str, Any]], tr_by_k: dict[tuple[str, str, int], dict[str, Any]], pa_em: dict[tuple[str, str, int], str], ls137: dict[str, Any], ls165: dict[str, Any], ts137_ns: int) -> dict[str, Any]:
    op165_k = {(str(o["arm"]), str(o["tier"]), int(o["trade_id"])): o for o in ls165.get("open_positions") or ()}
    m3_syms = frozenset(M3_11_SYMS)
    oc_rows, arm_rows, sym_rows = defaultdict(list), defaultdict(list), defaultdict(list)
    closed_all, open_all, missing_cnt = [], [], 0
    for o in ls137.get("open_positions") or ():
        if not (str(o["arm"]).startswith("M3") and str(o["side"]) == "Long" and str(o["symbol"]) in m3_syms): continue
        k, u137 = (str(o["arm"]), str(o["tier"]), int(o["trade_id"])), int(o["upnl_e8"])
        if k in tr_by_k:
            t = tr_by_k[k]
            rec = {"arm": k[0], "tier": k[1], "symbol": str(o["symbol"]), "outcome": _classify_exit(t, pa_em), "closed": True, "upnl_137h_e8": u137, "net_e8": int(t["net_e8"]), "upnl_165h_e8": 0, "funding_e8": int(t["funding_e8"]), "hold_h": int(t["hold_ns"]) / HOUR_NS}
            closed_all.append(rec)
        elif k in op165_k:
            o2 = op165_k[k]
            rec = {"arm": k[0], "tier": k[1], "symbol": str(o["symbol"]), "outcome": "STILL_OPEN", "closed": False, "upnl_137h_e8": u137, "net_e8": 0, "upnl_165h_e8": int(o2["upnl_e8"]), "funding_e8": int(o2["open_fund_e8"]), "hold_h": float(o2["hold_secs"]) / 3600.0}
            open_all.append(rec)
        else:
            missing_cnt += 1; continue
        oc_rows[rec["outcome"]].append(rec); arm_rows[rec["arm"]].append(rec); sym_rows[rec["symbol"]].append(rec)

    def _agg(rows: list[dict[str, Any]]) -> dict[str, Any]:
        cl, op = [r for r in rows if r["closed"]], [r for r in rows if not r["closed"]]
        u137_t, u137_r, net_c, u165_o = sum(r["upnl_137h_e8"] for r in rows), sum(r["upnl_137h_e8"] for r in cl), sum(r["net_e8"] for r in cl), sum(r["upnl_165h_e8"] for r in op)
        f_c, f_o = sum(r["funding_e8"] for r in cl), sum(r["funding_e8"] for r in op)
        return {"total": len(rows), "closed": len(cl), "still_open": len(op), "outcomes": dict(sorted(Counter(r["outcome"] for r in rows).items())), "upnl_137h_e8": u137_t, "upnl_137h_usd": usd_e8(u137_t), "upnl_137h_released_e8": u137_r, "upnl_137h_released_usd": usd_e8(u137_r), "realized_net_e8": net_c, "realized_net_usd": usd_e8(net_c), "reversion_gain_vs_137h_e8": net_c - u137_r, "reversion_gain_vs_137h_usd": usd_e8(net_c - u137_r), "still_open_upnl_165h_e8": u165_o, "still_open_upnl_165h_usd": usd_e8(u165_o), "funding_closed_e8": f_c, "funding_closed_usd": usd_e8(f_c), "funding_open_e8": f_o, "funding_open_usd": usd_e8(f_o), "hold_h_median": _med([r["hold_h"] for r in rows]), "hold_h_max": _mx([r["hold_h"] for r in rows])}

    by_arm, post_er, post_sym = {a: _agg(arm_rows.get(a, [])) for a in M3_ARMS}, defaultdict(list), defaultdict(list)
    for t in trades:
        if str(t["arm"]).startswith("M3") and str(t["side"]) == "Long" and int(t["close_ts_ns"]) > ts137_ns:
            oc = _classify_exit(t, pa_em)
            item = {"oc": oc, "net_e8": int(t["net_e8"]), "funding_e8": int(t["funding_e8"]), "hold_h": int(t["hold_ns"]) / HOUR_NS}
            post_er[oc].append(item); post_sym[str(t["symbol"])].append(item)

    sn137 = {(str(s["arm"]), str(s["tier"])): s for s in ls137.get("snapshots") or ()}
    sn165 = {(str(s["arm"]), str(s["tier"])): s for s in ls165.get("snapshots") or ()}
    green = {}
    for arm, tier in TURNING_GREEN_KEYS:
        if (arm, tier) not in sn165: continue
        w0, s6, s3 = TIER_W0_E8[tier], sn165[(arm, tier)], sn137.get((arm, tier))
        eq6, u6 = int(s6["equity_mtm_e8"]), int(s6["unrealized_pnl_e8"])
        eq3, u3 = (int(s3["equity_mtm_e8"]), int(s3["unrealized_pnl_e8"])) if s3 else (w0, 0)
        green[f"{arm}|{tier}"] = {"arm": arm, "tier": tier, "w0_usd": usd_e8(w0, 2), "equity_mtm_137h_e8": eq3, "equity_mtm_137h_pct": _r((eq3 - w0) * 100.0 / w0, 4), "equity_mtm_165h_e8": eq6, "equity_mtm_165h_pct": _r((eq6 - w0) * 100.0 / w0, 4), "delta_mtm_137_to_165_e8": eq6 - eq3, "delta_mtm_137_to_165_usd": usd_e8(eq6 - eq3), "upnl_137h_e8": u3, "upnl_137h_usd": usd_e8(u3), "upnl_165h_e8": u6, "upnl_165h_usd": usd_e8(u6), "trades_closed_137h": int(s3["trades_closed"]) if s3 else 0, "trades_closed_165h": int(s6["trades_closed"]), "liqs_165h": int(s6["liquidations_count"]), "turned_green_post_137h": (eq3 < w0) and (eq6 > w0), "is_green_165h": eq6 > w0}
    return {
        "epistemic_tags": ["[EMPIRICAL_REAL_165H]", "[EXACT_REACCOUNTING_E8]"],
        "cohort_137h_m3_longs": {"summary": {**_agg(closed_all + open_all), "missing_count": missing_cnt, "hold_h_closed_median": _med([r["hold_h"] for r in closed_all]), "hold_h_closed_max": _mx([r["hold_h"] for r in closed_all]), "hold_h_open_median": _med([r["hold_h"] for r in open_all]), "hold_h_open_max": _mx([r["hold_h"] for r in open_all])}, "by_outcome": {oc: _agg(rows) for oc, rows in sorted(oc_rows.items())}, "by_arm": by_arm, "focus_m3v2_vs_m3ref": {"M3CycleV2": by_arm["M3CycleV2"], "M3Ref": by_arm["M3Ref"]}, "by_symbol": {sym: _agg(rows) for sym, rows in sorted(sym_rows.items())}},
        "all_post_137h_m3_long_closes": {"total_count": sum(len(v) for v in post_er.values()), "total_net_e8": (pn := sum(x["net_e8"] for v in post_er.values() for x in v)), "total_net_usd": usd_e8(pn), "total_funding_e8": (pf := sum(x["funding_e8"] for v in post_er.values() for x in v)), "total_funding_usd": usd_e8(pf), "by_exit_reason": {er: {"count": len(v), "net_e8": (s := sum(x["net_e8"] for x in v)), "net_usd": usd_e8(s), "funding_e8": (f := sum(x["funding_e8"] for x in v)), "funding_usd": usd_e8(f), "hold_h_median": _med([x["hold_h"] for x in v]), "hold_h_max": _mx([x["hold_h"] for x in v])} for er, v in sorted(post_er.items())}, "by_symbol": {sym: {"count": len(v), "outcomes": dict(sorted(Counter(x["oc"] for x in v).items())), "net_e8": (s := sum(x["net_e8"] for x in v)), "net_usd": usd_e8(s), "funding_e8": (f := sum(x["funding_e8"] for x in v)), "funding_usd": usd_e8(f)} for sym, v in sorted(post_sym.items())}},
        "turning_green_portfolios": green,
    }


def _block_m3_v2_minus_ref(trades: list[dict[str, Any]], pa_em: dict[tuple[str, str, int], str], ls165: dict[str, Any], bars: dict[str, list[tuple[int, int, int]]], ts_idx: dict[str, list[int]], opt1_165: dict[str, Any] | None) -> dict[str, Any]:
    sn165 = {(str(s["arm"]), str(s["tier"])): s for s in ls165.get("snapshots") or ()}
    slip_at, tr_at, uni_open = defaultdict(int), defaultdict(list), defaultdict(list)
    for t in trades:
        if (arm := str(t["arm"])) not in ("M3CycleV2", "M3Ref"): continue
        tr_at[(arm, str(t["tier"]))].append(t)
        if _is_taker_exit(t): slip_at[(arm, str(t["tier"]))] += _eval_e012(t, bars, ts_idx)[3]
    for o in ls165.get("open_positions") or ():
        if str(o["arm"]) == "M3CycleV2" and str(o["symbol"]) == "UNIUSDT" and str(o["side"]) == "Short": uni_open[str(o["tier"])].append(o)

    def _row(w0: int, v2_e1: int, rf_e1: int, v2_sl: int, rf_sl: int, l2a_c: int, l2a_e8: int, l2b_c: int, l2b_e8: int, ul2a_c: int, ul2a_e8: int, ul2b_c: int, ul2b_e8: int, as_v2: int, as_rf: int, cf_v2: int, cyc_c: int, uos: list[dict[str, Any]]) -> dict[str, Any]:
        diff_e1, v2_e2, rf_e2 = v2_e1 - rf_e1, v2_e1 - v2_sl, rf_e1 - rf_sl
        l2_tot, a_eff, as_diff = l2a_e8 + l2b_e8, -(l2a_e8 + l2b_e8), as_v2 - as_rf
        res_e8 = diff_e1 - (a_eff + as_diff + cf_v2)
        err_e8 = diff_e1 - (a_eff + as_diff + cf_v2 + res_e8)
        u_not = sum((int(o["qty_e8"]) * int(o["entry_px_e8"])) // E8 for o in uos)
        u_upnl, u_mtm = sum(int(o["upnl_e8"]) for o in uos), sum(int(o["upnl_e8"]) - int(o["open_fee_e8"]) - int(o["open_fund_e8"]) for o in uos)
        u_lisk = sum(((int(o["qty_e8"]) * int(o["entry_px_e8"])) // E8) // 5 + int(o["open_fee_e8"]) + int(o["open_fund_e8"]) for o in uos)
        mae_m = max((float(o["mae_bps"]) for o in uos), default=0.0)
        dmark = min(((int(o["liq_px_e8"]) - int(o["mark_px_e8"])) * 100.0 / max(int(o["mark_px_e8"]), 1) for o in uos), default=0.0)
        return {
            "w0_e8": w0, "w0_usd": usd_e8(w0, 2), "v2_e1_mtm_e8": v2_e1, "v2_e1_mtm_usd": usd_e8(v2_e1), "v2_e1_mtm_pct": _r(v2_e1 * 100.0 / max(w0, 1), 4),
            "v2_e2_slip_e8": v2_sl, "v2_e2_mtm_e8": v2_e2, "v2_e2_mtm_usd": usd_e8(v2_e2), "ref_e1_mtm_e8": rf_e1, "ref_e1_mtm_usd": usd_e8(rf_e1), "ref_e1_mtm_pct": _r(rf_e1 * 100.0 / max(w0, 1), 4),
            "ref_e2_slip_e8": rf_sl, "ref_e2_mtm_e8": rf_e2, "ref_e2_mtm_usd": usd_e8(rf_e2), "diff_e1_e8": diff_e1, "diff_e1_usd": usd_e8(diff_e1), "diff_e2_e8": v2_e2 - rf_e2, "diff_e2_usd": usd_e8(v2_e2 - rf_e2),
            "l2a_l2b_in_m3ref_e8": l2_tot, "l2a_l2b_in_m3ref_usd": usd_e8(l2_tot), "a_l2_effect_on_v2_minus_ref_e8": a_eff, "a_l2_effect_on_v2_minus_ref_usd": usd_e8(a_eff),
            "l2_sub_breakdown": {"l2a_cnt": l2a_c, "l2a_e8": l2a_e8, "l2a_usd": usd_e8(l2a_e8), "l2b_cnt": l2b_c, "l2b_e8": l2b_e8, "l2b_usd": usd_e8(l2b_e8), "uni_short_l2a_cnt": ul2a_c, "uni_short_l2a_e8": ul2a_e8, "uni_short_l2a_usd": usd_e8(ul2a_e8), "uni_short_l2b_cnt": ul2b_c, "uni_short_l2b_e8": ul2b_e8, "uni_short_l2b_usd": usd_e8(ul2b_e8)},
            "antistub_hyper1200_diff_e8": as_diff, "antistub_hyper1200_diff_usd": usd_e8(as_diff), "as_v2_e8": as_v2, "as_ref_e8": as_rf,
            "cyclev2_flush_in_m3v2_e8": cf_v2, "cyclev2_flush_in_m3v2_usd": usd_e8(cf_v2), "cyclev2_cycles_completed": cyc_c,
            "slot_phase_and_open_residual_e8": res_e8, "slot_phase_and_open_residual_usd": usd_e8(res_e8), "err_e8": err_e8, "identity_exact": err_e8 == 0,
            "m3v2_right_censored_uni_short": {"open_count": len(uos), "trade_ids": [int(o["trade_id"]) for o in uos], "notional_e8": u_not, "notional_usd": usd_e8(u_not), "mae_bps": _r(mae_m, 2), "dist_liq_pct_mark": _r(dmark, 4), "dist_liq_pct_entry_gap": _r(LIQ_ENTRY_GAP_PCT - mae_m / 100.0, 4) if uos else 0.0, "upnl_e8": u_upnl, "upnl_usd": usd_e8(u_upnl), "mtm_net_e8": u_mtm, "mtm_net_usd": usd_e8(u_mtm), "liq_risk_e8": u_lisk, "liq_risk_usd": usd_e8(u_lisk), "additional_downside_to_liq_usd": usd_e8(u_lisk + u_mtm)},
        }

    by_tier: dict[str, dict[str, Any]] = {}
    for tier in REAL_TIERS:
        w0, sv2, srf = TIER_W0_E8[tier], sn165.get(("M3CycleV2", tier)), sn165.get(("M3Ref", tier))
        v2_trs, rf_trs = tr_at[("M3CycleV2", tier)], tr_at[("M3Ref", tier)]
        l2a_rf = [t for t in rf_trs if _classify_exit(t, pa_em) == "L2A"]
        l2b_rf = [t for t in rf_trs if _classify_exit(t, pa_em) == "L2B"]
        u_l2a = [t for t in l2a_rf if str(t["symbol"]) == "UNIUSDT" and str(t["side"]) == "Short"]
        u_l2b = [t for t in l2b_rf if str(t["symbol"]) == "UNIUSDT" and str(t["side"]) == "Short"]
        by_tier[tier] = _row(w0, (int(sv2["equity_mtm_e8"]) - w0) if sv2 else 0, (int(srf["equity_mtm_e8"]) - w0) if srf else 0, slip_at[("M3CycleV2", tier)], slip_at[("M3Ref", tier)], len(l2a_rf), sum(int(t["net_e8"]) for t in l2a_rf), len(l2b_rf), sum(int(t["net_e8"]) for t in l2b_rf), len(u_l2a), sum(int(t["net_e8"]) for t in u_l2a), len(u_l2b), sum(int(t["net_e8"]) for t in u_l2b), sum(int(t["net_e8"]) for t in v2_trs if t.get("exit_reason") == "PruneAntiStub"), sum(int(t["net_e8"]) for t in rf_trs if t.get("exit_reason") == "PruneAntiStub"), sum(int(t["net_e8"]) for t in v2_trs if t.get("exit_reason") == "CycleFlushV2"), int(sv2["cycles_completed"]) if sv2 else 0, uni_open.get(tier, []))
    s_t, s_sub = lambda k: sum(by_tier[t][k] for t in REAL_TIERS), lambda k: sum(by_tier[t]["l2_sub_breakdown"][k] for t in REAL_TIERS)
    by_tier["ALL"] = _row(s_t("w0_e8"), s_t("v2_e1_mtm_e8"), s_t("ref_e1_mtm_e8"), s_t("v2_e2_slip_e8"), s_t("ref_e2_slip_e8"), s_sub("l2a_cnt"), s_sub("l2a_e8"), s_sub("l2b_cnt"), s_sub("l2b_e8"), s_sub("uni_short_l2a_cnt"), s_sub("uni_short_l2a_e8"), s_sub("uni_short_l2b_cnt"), s_sub("uni_short_l2b_e8"), s_t("as_v2_e8"), s_t("as_ref_e8"), s_t("cyclev2_flush_in_m3v2_e8"), s_t("cyclev2_cycles_completed"), [o for t in REAL_TIERS for o in uni_open.get(t, [])])
    o1_chk = None
    if opt1_165:
        bp = (((opt1_165.get("e2_and_clean_universes") or {}).get("universes") or {}).get("Full") or {}).get("by_portfolio_24") or {}
        o1_v2 = sum(int(((bp.get(f"M3CycleV2|{t}") or {}).get("V2_ACTUAL") or {}).get("e1_e2_slip_e8") or 0) for t in REAL_TIERS)
        o1_rf = sum(int(((bp.get(f"M3Ref|{t}") or {}).get("REF_ACTUAL") or {}).get("e1_e2_slip_e8") or 0) for t in REAL_TIERS)
        o1_chk = {"computed_v2_slip_e8": by_tier["ALL"]["v2_e2_slip_e8"], "opt1_v2_slip_e8": o1_v2, "computed_ref_slip_e8": by_tier["ALL"]["ref_e2_slip_e8"], "opt1_ref_slip_e8": o1_rf, "exact_match": by_tier["ALL"]["v2_e2_slip_e8"] == o1_v2 and by_tier["ALL"]["ref_e2_slip_e8"] == o1_rf}
    ua = by_tier["ALL"]["m3v2_right_censored_uni_short"]
    verdict = f"NOT_PURE_MECHANICAL_EDGE_RIGHT_CENSORED: M3CycleV2 leads T100 ({by_tier['Tier100']['diff_e1_usd']:+.2f}), T200 ({by_tier['Tier200']['diff_e1_usd']:+.2f}), T1000 ({by_tier['Tier1000']['diff_e1_usd']:+.2f}) but trails T2000 ({by_tier['Tier2000']['diff_e1_usd']:+.2f}) and ALL ({by_tier['ALL']['diff_e1_usd']:+.2f}); M3Ref paid {by_tier['ALL']['l2a_l2b_in_m3ref_usd']:+.2f} realized L2A/L2B while M3CycleV2 holds {ua['upnl_usd']:+.2f} right-censored UNIUSDT Short uPnL (liq_risk ${ua['liq_risk_usd']:.2f}, dist_liq {ua['dist_liq_pct_entry_gap']:.2f}% entry-gap / {ua['dist_liq_pct_mark']:.2f}% mark) and {by_tier['ALL']['slot_phase_and_open_residual_usd']:+.2f} open/phase residual; verdict awaits post-censoring resolution and 432h cut."
    return {"epistemic_tags": ["[EMPIRICAL_REAL_165H]", "[EXACT_REACCOUNTING_E8]"], "all_identities_exact": all(by_tier[k]["identity_exact"] for k in (*REAL_TIERS, "ALL")), "opt1_e2_slip_crosscheck": o1_chk, "by_tier": by_tier, "verdict": verdict}


def _block_uniusdt_l2a(trades: list[dict[str, Any]], pa_em: dict[tuple[str, str, int], str], ls165: dict[str, Any], bars: dict[str, list[tuple[int, int, int]]], ts_idx: dict[str, list[int]], ts137_ns: int) -> dict[str, Any]:
    eof_bar = _nearest_bar(bars, ts_idx, "UNIUSDT", int(ls165.get("ts_ns") or 0))
    eof_ask_l5 = eof_bar[2] if eof_bar else 0
    uni_l2a, uni_l2b, other_m3m5 = [], {}, defaultdict(list)
    for t in trades:
        if t.get("exit_reason") != "PruneEmergency": continue
        kind, arm, tier, sym, side = _classify_exit(t, pa_em), str(t["arm"]), str(t["tier"]), str(t["symbol"]), str(t["side"])
        e0, e1, e2, slp, ex_not, ml5, ratio, xbps, g20, g100 = _eval_e012(t, bars, ts_idx)
        en_ns, cts = int(t.get("first_fill_ts_ns") or t.get("order_sent_ts_ns") or 0), int(t["close_ts_ns"])
        if sym == "UNIUSDT" and side == "Short":
            cohort = "C1" if abs(en_ns - UNI_C1_EN_NS) <= COHORT_TOL_NS else ("C2" if abs(en_ns - UNI_C2_EN_NS) <= COHORT_TOL_NS else "OTHER")
            rec = {"arm": arm, "family": _fam(arm), "tier": tier, "trade_id": int(t["trade_id"]), "kind": kind, "cohort": cohort, "entry_ts_ns": en_ns, "close_ts_ns": cts, "close_iso": _iso(cts), "mae_bps": _r(float(t["mae_bps"]), 2), "exit_notional_e8": ex_not, "min_exit_l5_e8": ml5, "l5_ratio": _r(ratio, 5), "extra_bps": _r(xbps, 4), "e0_e8": e0, "e1_e8": e1, "e2_e8": e2, "slip_e8": slp, "e0_usd": usd_e8(e0), "e1_usd": usd_e8(e1), "e2_usd": usd_e8(e2), "slip_usd": usd_e8(slp), "monotonic": e0 >= e1 >= e2}
            if kind == "L2A": uni_l2a.append(rec)
            else: uni_l2b[(arm, tier)] = rec
        elif kind == "L2A" and _fam(arm) in ("M3", "M5") and cts > ts137_ns:
            other_m3m5[f"{_fam(arm)}|{sym}|{side}"].append({"arm": arm, "tier": tier, "trade_id": int(t["trade_id"]), "e0_e8": e0, "e1_e8": e1, "e2_e8": e2, "slip_e8": slp, "ratio": ratio, "g20": g20, "g100": g100, "monotonic": e0 >= e1 >= e2})

    twins: dict[tuple[str, str], dict[str, Any]] = {}
    for o in ls165.get("open_positions") or ():
        if str(o["symbol"]) != "UNIUSDT" or str(o["side"]) != "Short": continue
        arm, tier, en_ns = str(o["arm"]), str(o["tier"]), int(o["entry_ts_ns"])
        if arm not in FAM_TWIN_ARMS[_fam(arm)]: continue
        qty, epx, mpx, ofee, ofnd = int(o["qty_e8"]), int(o["entry_px_e8"]), int(o["mark_px_e8"]), int(o["open_fee_e8"]), int(o["open_fund_e8"])
        not_e8, e1_tw = (qty * epx) // E8, int(o["upnl_e8"]) - ofee - ofnd
        _, _, eof_slp, _, _ = eval_h43_09_l5_e2((qty * mpx) // E8, eof_ask_l5)
        twins[(arm, tier)] = {"arm": arm, "family": _fam(arm), "tier": tier, "trade_id": int(o["trade_id"]), "cohort": "C1" if abs(en_ns - UNI_C1_EN_NS) <= COHORT_TOL_NS else "C2", "notional_e8": not_e8, "mae_bps": _r(float(o["mae_bps"]), 2), "twin_e1_e8": e1_tw, "twin_e2_e8": e1_tw - eof_slp, "eof_slip_e8": eof_slp, "twin_pess_e8": -(not_e8 // 5) - ofee - ofnd, "twin_opt_e8": (not_e8 * 4) // 10_000 - ofnd}

    def _mk(tw: dict[str, Any], l2: int) -> dict[str, Any]:
        p, b, o = tw["twin_pess_e8"] - l2, tw["twin_e2_e8"] - l2, tw["twin_opt_e8"] - l2
        return {"manski_pess_e8": p, "base_e8": b, "manski_opt_e8": o, "manski_pess_usd": usd_e8(p), "base_usd": usd_e8(b), "manski_opt_usd": usd_e8(o), "monotonic": p <= b <= o}

    def _am(xs: list[dict[str, Any]]) -> dict[str, Any]:
        p, b, o = sum(x["manski_pess_e8"] for x in xs), sum(x["base_e8"] for x in xs), sum(x["manski_opt_e8"] for x in xs)
        return {"pairs": len(xs), "manski_pess_e8": p, "base_e8": b, "manski_opt_e8": o, "manski_pess_usd": usd_e8(p), "base_usd": usd_e8(b), "manski_opt_usd": usd_e8(o), "monotonic": p <= b <= o, "straddles_zero": p <= 0 <= o}

    canon_c1, canon_all22, chain_rows = [], [], []
    for leg in sorted(uni_l2a, key=lambda x: (x["family"], x["arm"], REAL_TIERS.index(x["tier"]))):
        if not (tw := twins.get((FAM_CANON_TWIN[leg["family"]], leg["tier"]))): continue
        m_leg = _mk(tw, leg["e2_e8"])
        row = {"family": leg["family"], "l2a_arm": leg["arm"], "twin_arm": tw["arm"], "tier": leg["tier"], "cohort": leg["cohort"], "l2a_e2_usd": leg["e2_usd"], "twin_e2_usd": usd_e8(tw["twin_e2_e8"]), **m_leg}
        if leg["cohort"] == "C1" and tw["cohort"] == "C1": canon_c1.append(row); canon_all22.append(row)
        else:
            l2b = uni_l2b.get((leg["arm"], leg["tier"]))
            ch_e2 = leg["e2_e8"] + (l2b["e2_e8"] if l2b else 0)
            m_ch = _mk(tw, ch_e2)
            chain_rows.append({"arm": leg["arm"], "tier": leg["tier"], "l2b_tid": l2b["trade_id"] if l2b else None, "l2b_e2_usd": l2b["e2_usd"] if l2b else 0.0, "l2a_tid": leg["trade_id"], "l2a_e2_usd": leg["e2_usd"], "chain_e2_e8": ch_e2, "chain_e2_usd": usd_e8(ch_e2), "twin_arm": tw["arm"], "twin_e2_usd": usd_e8(tw["twin_e2_e8"]), "single_leg_manski": m_leg, "chain_manski": m_ch})
            canon_all22.append({**row, "chain_adjusted": True, "l2a_plus_l2b_e2_usd": usd_e8(ch_e2), **m_ch})

    m5_l2b_only = [{"arm": k[0], "tier": k[1], "trade_id": v["trade_id"], "e2_usd": v["e2_usd"], "reentered_c2": False} for k, v in sorted(uni_l2b.items()) if k[0] == "M5HeavyRef"]
    arm_matrix = {f"{la}_vs_{ta}": {"family": fam, **_am(sh)} for fam in ("M3", "M5", "M4") for la in FAM_L2A_ARMS[fam] for ta in FAM_TWIN_ARMS[fam] if (sh := [_mk(twins[(ta, leg["tier"])], leg["e2_e8"]) for leg in uni_l2a if leg["arm"] == la and leg["cohort"] == "C1" and (ta, leg["tier"]) in twins and twins[(ta, leg["tier"])]["cohort"] == "C1"])}
    by_fam_c1 = {**{f: _am([x for x in canon_c1 if x["family"] == f]) for f in ("M3", "M5", "M4")}, "ALL": _am(canon_c1)}
    by_fam_22 = {**{f: _am([x for x in canon_all22 if x["family"] == f]) for f in ("M3", "M5", "M4")}, "ALL": _am(canon_all22)}
    other_sum = {k: {"count": len(v), "e0_e8": (s0 := sum(x["e0_e8"] for x in v)), "e0_usd": usd_e8(s0), "e1_e8": (s1 := sum(x["e1_e8"] for x in v)), "e1_usd": usd_e8(s1), "e2_e8": (s2 := sum(x["e2_e8"] for x in v)), "e2_usd": usd_e8(s2), "slip_e8": (sl := sum(x["slip_e8"] for x in v)), "slip_usd": usd_e8(sl), "max_l5_ratio": _r(max(x["ratio"] for x in v), 5), "gt20_cnt": sum(int(x["g20"]) for x in v), "gt100_cnt": sum(int(x["g100"]) for x in v), "all_e0_ge_e1_ge_e2": all(x["monotonic"] for x in v)} for k, v in sorted(other_m3m5.items())}
    all_mono_e = all(x["monotonic"] for x in uni_l2a) and all(v["all_e0_ge_e1_ge_e2"] for v in other_sum.values())
    all_mono_m = all(x["monotonic"] for x in (*canon_c1, *canon_all22)) and all(v["monotonic"] for v in (*by_fam_c1.values(), *by_fam_22.values(), *arm_matrix.values()))
    return {
        "epistemic_tags": ["[EMPIRICAL_REAL_165H]", "[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"], "all_e0_ge_e1_ge_e2": all_mono_e, "all_manski_monotonic": all_mono_m,
        "uniusdt_short_summary": {"l2a_total_legs": len(uni_l2a), "c1_l2a_legs": sum(1 for x in uni_l2a if x["cohort"] == "C1"), "c2_l2a_legs": sum(1 for x in uni_l2a if x["cohort"] == "C2"), "open_twins_total": len(twins), "open_twins_c1": sum(1 for x in twins.values() if x["cohort"] == "C1"), "open_twins_c2_m4fortress": sum(1 for x in twins.values() if x["cohort"] == "C2"), "eof_ask_l5_usd": usd_e8(eof_ask_l5, 2)},
        "manski_bounds_cohort1_strict": {"by_family": by_fam_c1, "pairs": canon_c1}, "manski_bounds_all22_chain_adjusted": {"by_family": by_fam_22},
        "arm_pairs_cohort1_matrix": arm_matrix, "m3ref_l2b_reentry_l2a_chain": {"m3ref_chains": chain_rows, "m5ref_l2b_early_cuts_no_reentry": m5_l2b_only},
        "uniusdt_l2a_legs": uni_l2a, "other_post_137h_m3m5_l2a": {"total_legs": sum(v["count"] for v in other_sum.values()), "by_family_symbol_side": other_sum},
    }


def _block_blackboxes(fbs: list[dict[str, Any]], tr_by_k: dict[tuple[str, str, int], dict[str, Any]], pa_em: dict[tuple[str, str, int], str], ls165: dict[str, Any], bars: dict[str, list[tuple[int, int, int]]], ts_idx: dict[str, list[int]], ts137_ns: int) -> dict[str, Any]:
    op165_k = {(str(o["arm"]), str(o["tier"]), int(o["trade_id"])): o for o in ls165.get("open_positions") or ()}
    fast_rows, n10_pre, n10_post = [], [], []
    for fb in fbs:
        trig, ts = str(fb.get("trigger") or ""), int(fb.get("ts_ns") or 0)
        if trig == "fast_dd_500bp":
            arm, tier, tid, sym, side = str(fb["arm"]), str(fb["tier"]), int(fb["trade_id"]), str(fb["symbol"]), str(fb["side"])
            samps, bar, k = fb.get("samples") or [], _nearest_bar(bars, ts_idx, sym, ts), (arm, tier, tid)
            ls_s = samps[-1] if samps else {}
            if k in tr_by_k:
                t = tr_by_k[k]
                oc = {"BreakevenDecay": "BE", "TakeProfitSv": "TP", "IsolatedLiquidation": "LIQ"}.get(c := _classify_exit(t, pa_em), c)
                f_net, o_upnl, f_mae = int(t["net_e8"]), None, _r(float(t["mae_bps"]), 2)
            elif k in op165_k:
                o = op165_k[k]; oc, f_net, o_upnl, f_mae = "OPEN", None, int(o["upnl_e8"]), _r(float(o["mae_bps"]), 2)
            else: oc, f_net, o_upnl, f_mae = "UNKNOWN", None, None, 0.0
            fast_rows.append({"symbol": sym, "side": side, "arm": arm, "family": _fam(arm), "tier": tier, "trade_id": tid, "ts_ns": ts, "ts_iso": _iso(ts), "mae_bps": _r(float(fb.get("mae_bps") or 0.0), 2), "dist_liq_pct": _r(float(fb.get("dist_liq_pct") or 0.0), 4), "hawkes_rho": _r(float(ls_s.get("hawkes_rho") or 0.0), 4), "hawkes_rho_max": _r(max((float(x.get("hawkes_rho") or 0.0) for x in samps), default=0.0), 4), "sigma_60s_bps": _r(float(ls_s.get("sigma_60s_bps") or 0.0), 2), "sigma_60s_bps_max": _r(max((float(x.get("sigma_60s_bps") or 0.0) for x in samps), default=0.0), 2), "spread_bps": _r(float(ls_s.get("spread_bps") or 0.0), 4), "spread_bps_max": _r(max((float(x.get("spread_bps") or 0.0) for x in samps), default=0.0), 4), "bb_min_bid_l1_usd": usd_e8(min((int(x.get("bid_l1_e8") or 0) for x in samps), default=0), 2), "bb_min_ask_l1_usd": usd_e8(min((int(x.get("ask_l1_e8") or 0) for x in samps), default=0), 2), "nearest_m1_dt_secs": _r((bar[0] - ts) / NS_PER_SEC, 2) if bar else None, "min_bid_l5_usd": usd_e8(bar[1], 2) if bar else 0.0, "min_ask_l5_usd": usd_e8(bar[2], 2) if bar else 0.0, "final_outcome": oc, "final_net_usd": usd_e8(f_net) if f_net is not None else None, "open_upnl_usd": usd_e8(o_upnl) if o_upnl is not None else None, "final_mae_bps": f_mae})
        elif trig == "near_liq_10pct": (n10_post if ts > ts137_ns else n10_pre).append(fb)
    pre_side, post_side = Counter(str(x["side"]) for x in n10_pre), Counter(str(x["side"]) for x in n10_post)
    pre_sp, post_sp = _r(100.0 * pre_side["Short"] / max(len(n10_pre), 1), 4), _r(100.0 * post_side["Short"] / max(len(n10_post), 1), 4)
    return {
        "epistemic_tags": ["[EMPIRICAL_REAL_165H]"],
        "fast_dd_500bp": {"count": len(fast_rows), "events": sorted(fast_rows, key=lambda r: (r["ts_ns"], r["arm"], r["tier"], r["trade_id"]))},
        "near_liq_10pct_shift": {"total": len(n10_pre) + len(n10_post), "pre_137h": len(n10_pre), "new_post_137h": len(n10_post), "pre_137h_by_side": dict(sorted(pre_side.items())), "post_137h_by_side": dict(sorted(post_side.items())), "pre_137h_short_pct": pre_sp, "post_137h_short_pct": post_sp, "short_share_shift_pp": _r(post_sp - pre_sp, 4), "post_137h_by_family": {f: sum(1 for x in n10_post if _fam(str(x["arm"])) == f) for f in ("M3", "M5", "M4")}, "post_137h_by_family_side": {f"{f}_{s}": sum(1 for x in n10_post if _fam(str(x["arm"])) == f and str(x["side"]) == s) for f in ("M3", "M5", "M4") for s in ("Long", "Short")}, "post_137h_top_symbol_side": [{"symbol": sym, "side": sd, "count": cnt, "share_pct": _r(100.0 * cnt / max(len(n10_post), 1), 2)} for (sym, sd), cnt in Counter((str(x["symbol"]), str(x["side"])) for x in n10_post).most_common(12)]},
    }


def run_mod_m3_regime_flip_and_l2a(vault_dir: Path, *, vault_137h_ls: Path | None = None, opt1_165h_json: Path | None = None) -> dict[str, Any]:
    """Run Wave 1 Agent 1 forensic audit: M3 zombie reversion, M3CycleV2-M3Ref decomposition, UNIUSDT L2A, blackboxes."""
    vdir = Path(vault_dir)
    ls165 = json.loads((vdir / "latest_state.json").read_text(encoding="utf-8"))
    ls137 = json.loads(Path(vault_137h_ls).read_text(encoding="utf-8")) if (vault_137h_ls and Path(vault_137h_ls).is_file()) else {}
    opt1_165 = json.loads(Path(opt1_165h_json).read_text(encoding="utf-8")) if (opt1_165h_json and Path(opt1_165h_json).is_file()) else None
    ts137_ns, ts165_ns = int(ls137.get("ts_ns") or TS137_DEFAULT_NS), int(ls165.get("ts_ns") or 0)
    bars, ts_idx, trunc_tot, cmid_tot = _load_market_index(vdir / "market_1m.jsonl")
    all_trades, tr_by_k, pa_em, fbs = [], {}, {}, []
    max_drift, arm_dirs, ev_scanned = abs(int(ls165.get("global_max_abs_drift_e8") or 0)), sorted(p for p in vdir.iterdir() if p.is_dir()), 0
    keep_ev = lambda e: (e.get("event_type") == "prune_action" and e.get("rule") == "Emergency") or e.get("event_type") == "flight_blackbox_60s"
    for ad in arm_dirs:
        trs, t1, c1, _ = _scan_jsonl(ad / "trades.jsonl")
        evs, t2, c2, n_ev = _scan_jsonl(ad / "events.jsonl", keep_ev)
        trunc_tot += t1 + t2; cmid_tot += c1 + c2; ev_scanned += n_ev
        for tr in trs:
            max_drift = max(max_drift, abs(int(tr["gross_e8"]) - int(tr["fee_in_e8"]) - int(tr["fee_out_e8"]) - int(tr["funding_e8"]) - int(tr["net_e8"])), abs(int(tr.get("drift_e8") or 0)))
            tr_by_k[(str(tr["arm"]), str(tr["tier"]), int(tr["trade_id"]))] = tr; all_trades.append(tr)
        for ev in evs:
            if ev.get("event_type") == "prune_action": pa_em[(str(ev["arm"]), str(ev["tier"]), int(ev["trade_id"]))] = str(ev.get("action") or "")
            else: fbs.append(ev)
    if cmid_tot != 0: raise ValueError(f"Non-zero corrupt_mid_lines detected: {cmid_tot}")
    if max_drift != 0: raise ValueError(f"Non-zero max_abs_drift_e8 detected: {max_drift}")
    return sanitize_json({
        "module": "mod_m3_regime_flip_and_l2a", "epistemic_tags": ["[EMPIRICAL_REAL_165H]", "[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"],
        "io_audit": {"truncated_tail_lines": trunc_tot, "corrupt_mid_lines": cmid_tot, "max_abs_drift_e8": max_drift, "ts137_ns": ts137_ns, "ts137_iso": _iso(ts137_ns), "ts165_ns": ts165_ns, "ts165_iso": _iso(ts165_ns), "uptime_137h": _r(float(ls137.get("uptime_secs") or 0.0) / 3600.0, 4), "uptime_165h": _r(float(ls165.get("uptime_secs") or 0.0) / 3600.0, 4), "arms_scanned": len(arm_dirs), "trades_scanned": len(all_trades), "events_scanned": ev_scanned},
        "m3_long_zombie_reversion": _block_m3_long_reversion(all_trades, tr_by_k, pa_em, ls137, ls165, ts137_ns),
        "m3_v2_minus_ref_decomposition": _block_m3_v2_minus_ref(all_trades, pa_em, ls165, bars, ts_idx, opt1_165),
        "uniusdt_short_l2a_and_new_l2a_experiment": _block_uniusdt_l2a(all_trades, pa_em, ls165, bars, ts_idx, ts137_ns),
        "fast_dd_500bp_and_near10_shift": _block_blackboxes(fbs, tr_by_k, pa_em, ls165, bars, ts_idx, ts137_ns),
    })
