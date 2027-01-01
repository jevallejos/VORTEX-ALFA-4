"""Wave 1 Agent 1 — 188h Year-End 2026 Scoreboard 64/64, 177h->188h Delta & UNIUSDT Resolution (K = 0)."""
from __future__ import annotations

import bisect, json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import (
    DROP_M4_FULL_THRESHOLDS, E8, HOUR_NS, NS_PER_SEC, OFFICIAL_CUT_HOURS, PSEQ177_DEFAULT,
    REAL_TIERS, THIN_5_PLUS_PEPE, THIN_5_SYMS, TIER_W0_E8, TS177_DEFAULT_NS, UP177_DEFAULT_SECS,
    eval_h43_09_l5_e2, sanitize_json, usd_e8,
)

__all__ = ["run_mod_ye2026_delta_and_uniusdt"]

LIQ_ENTRY_GAP_PCT = 19.445
OPT1_6_ARMS = frozenset({"M3Ref", "M3CycleV2", "M5HeavyRef", "M5HeavyCycleV2", "M4Ref", "M4FortressV3"})
FAMILIES: tuple[str, ...] = ("M3", "M5", "M4")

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


def _load_regime_vl(arm_dirs: list[Path]) -> tuple[dict[tuple[str, str], int], int]:
    """Read last valid regime_1m.jsonl pulse per arm for Ref arms vault_locked_e8."""
    reg_vl, trunc = {}, 0
    for ad in arm_dirs:
        rp = ad / "regime_1m.jsonl"
        if not rp.is_file(): continue
        with rp.open("rb") as fh:
            if (sz := rp.stat().st_size) > 262_144: fh.seek(sz - 262_144); fh.readline()
            lines = [ln for ln in fh.read().splitlines() if ln.strip()]
        for rev_i, raw in enumerate(reversed(lines)):
            try: obj = json.loads(raw)
            except (UnicodeDecodeError, json.JSONDecodeError):
                trunc += int(rev_i == 0); continue
            if isinstance(obj, dict) and isinstance(obj.get("tiers"), list) and (arm_id := str(obj.get("arm") or "")):
                for td in obj["tiers"]:
                    if td.get("tier"): reg_vl[(arm_id, str(td["tier"]))] = int(td.get("vault_locked_e8") or 0)
                break
    return reg_vl, trunc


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


def _cycle_rc01_err(cf: dict[str, Any], trades: list[dict[str, Any]]) -> int:
    arm, tier, cts = str(cf["arm"]), str(cf["tier"]), int(cf["ts_ns"])
    op_g, fl_g, fl_f = int(cf.get("cycle_op_gain_e8") or 0), int(cf.get("flush_gross_e8") or 0), int(cf.get("taker_fee_paid_at_flush_e8") or 0)
    rc, np_e8 = int(cf.get("actual_red_cost_e8") or 0), int(cf.get("net_post_e8") or 0)
    err = max(abs((-fl_g + fl_f) - rc), abs((op_g - rc) - np_e8))
    legs = [t for t in trades if t.get("arm") == arm and t.get("tier") == tier and t.get("exit_reason") == "CycleFlushV2" and int(t.get("close_ts_ns") or 0) == cts]
    if legs and all(int(l.get("last_exit_px_e8") or l.get("exit_px_e8") or 0) == int(l.get("exit_px_e8") or 0) for l in legs):
        err = max(err, abs(sum(int(l["gross_e8"]) for l in legs) - fl_g), abs(sum(int(l["fee_out_e8"]) for l in legs) - fl_f))
    return err


def _snap_vl_e8(sn: dict[str, Any], reg_vl: dict[tuple[str, str], int]) -> int:
    cf = sn.get("cycle_flush")
    if isinstance(cf, dict): return int(cf.get("vault_locked_e8") or 0)
    k = (str(sn["arm"]), str(sn["tier"]))
    return reg_vl[k] if k in reg_vl else int(sn.get("vault_locked_e8") or 0)


def _build_scoreboard_64(snaps188: list[dict[str, Any]], snaps177: list[dict[str, Any]], reg_vl: dict[tuple[str, str], int]) -> tuple[dict[str, Any], int, int]:
    has177 = bool(snaps177)
    e177_map = {(str(s["arm"]), str(s["tier"])): int(s["equity_mtm_e8"]) - TIER_W0_E8[str(s["tier"])] for s in snaps177 if str(s.get("tier")) in TIER_W0_E8}
    rows, cons_err, snap_drift = [], 0, 0
    for sn in snaps188:
        arm, tier = str(sn["arm"]), str(sn["tier"])
        if tier not in TIER_W0_E8: continue
        w0, eq, wal, upnl = TIER_W0_E8[tier], int(sn["equity_mtm_e8"]), int(sn["wallet_e8"]), int(sn["unrealized_pnl_e8"])
        vl, mr, rnet = _snap_vl_e8(sn, reg_vl), int(sn.get("manual_reserve_e8") or 0), int(sn.get("realized_net_e8") or 0)
        cons_err, snap_drift, em = max(cons_err, abs(eq - (wal + upnl + vl + mr))), max(snap_drift, abs(int(sn.get("max_abs_drift_e8") or 0))), eq - w0
        rows.append({"arm": arm, "tier": tier, "family": _fam(arm), "w0_e8": w0, "e_mtm_net_e8": em, "e177_e8": e177_map.get((arm, tier), 0), "realized_net_e8": rnet, "upnl_e8": upnl, "vault_locked_e8": vl, "manual_reserve_e8": mr, "liqs": int(sn.get("liquidations_count") or 0), "cycles": int(sn.get("cycles_completed") or 0), "green": int(em > 0), "trades_closed": int(sn.get("trades_closed") or 0), "open_positions": int(sn.get("active_slots") or 0)})

    def _agg_grp(grp: list[dict[str, Any]], include_e8: bool) -> dict[str, Any]:
        w0, em = sum(r["w0_e8"] for r in grp), sum(r["e_mtm_net_e8"] for r in grp)
        rn, up, vl, mr = (sum(r[k] for r in grp) for k in ("realized_net_e8", "upnl_e8", "vault_locked_e8", "manual_reserve_e8"))
        out: dict[str, Any] = {"w0_usd": usd_e8(w0), "e_mtm_net_e8": em, "e_mtm_net_usd": usd_e8(em), "e_mtm_pct_w0": _r(100.0 * em / max(w0, 1), 4), "delta_e_mtm_vs_177h_usd": usd_e8(em - sum(r["e177_e8"] for r in grp)) if has177 else None, "realized_net_usd": usd_e8(rn), "upnl_usd": usd_e8(up), "vault_locked_usd": usd_e8(vl), "manual_reserve_usd": usd_e8(mr), "liqs": sum(r["liqs"] for r in grp), "cycles": sum(r["cycles"] for r in grp), "green_portfolios": sum(r["green"] for r in grp), "trades_closed": sum(r["trades_closed"] for r in grp), "open_positions": sum(r["open_positions"] for r in grp)}
        if include_e8: out.update({"arms_count": len({r["arm"] for r in grp}), "portfolios_count": len(grp), "realized_net_e8": rn, "upnl_e8": up, "vault_locked_e8": vl, "manual_reserve_e8": mr})
        return out

    by_fam = {**{f: _agg_grp([r for r in rows if r["family"] == f], True) for f in FAMILIES}, "GLOBAL": _agg_grp(rows, True)}
    arm_grp: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows: arm_grp[r["arm"]].append(r)
    arm_rows = sorted(({"arm": arm, "family": _fam(arm), **_agg_grp(grp, False)} for arm, grp in arm_grp.items()), key=lambda x: (-x["e_mtm_net_e8"], x["arm"]))
    ranking = [{"rank": idx, **r} for idx, r in enumerate(arm_rows, 1)]
    green_list = [{"arm": r["arm"], "tier": r["tier"], "family": r["family"], "e_mtm_net_usd": usd_e8(r["e_mtm_net_e8"]), "e_mtm_pct_w0": _r(100.0 * r["e_mtm_net_e8"] / max(r["w0_e8"], 1), 4), "realized_net_usd": usd_e8(r["realized_net_e8"]), "upnl_usd": usd_e8(r["upnl_e8"]), "vault_locked_usd": usd_e8(r["vault_locked_e8"])} for r in sorted((r for r in rows if r["green"]), key=lambda x: (-x["e_mtm_net_e8"], x["arm"], x["tier"]))]
    return {"epistemic_tags": ["[EMPIRICAL_REAL_188H]", "[EXACT_REACCOUNTING_E8]"], "by_family": by_fam, "arms_16_ranking": ranking, "green_portfolios_list": green_list}, cons_err, snap_drift


def _build_delta_177h_to_188h(
    trades: list[dict[str, Any]], tr_by_k: dict[tuple[str, str, int], dict[str, Any]], liq_ev: list[dict[str, Any]],
    cf_ev: list[dict[str, Any]], fbs: list[dict[str, Any]], ls188: dict[str, Any], op188_k: dict[tuple[str, str, int], dict[str, Any]],
    bars: dict[str, list[tuple[int, int, int]]], ts_idx: dict[str, list[int]], opt1_188: dict[str, Any], ts177_ns: int, up188_h: float,
) -> tuple[dict[str, Any], int]:
    liq_tr_m, liq_ev_m, liq_rows = {}, {(str(e["arm"]), str(e["tier"]), int(e["trade_id"])): e for e in liq_ev}, []
    for t in trades:
        if t.get("exit_reason") != "IsolatedLiquidation": continue
        k = (str(t["arm"]), str(t["tier"]), int(t["trade_id"]))
        liq_tr_m[k] = t; cts, net = int(t["close_ts_ns"]), int(t["net_e8"])
        liq_rows.append({"symbol": str(t["symbol"]), "side": str(t["side"]), "arm": k[0], "family": _fam(k[0]), "tier": k[1], "trade_id": k[2], "ts_ns": cts, "ts_iso": _iso(cts), "mae_bps": _r(float(t.get("mae_bps") or 0.0), 4), "net_e8": net, "net_usd": usd_e8(net)})
    liq_rows.sort(key=lambda r: (r["ts_ns"], r["arm"], r["tier"], r["trade_id"]))
    liq_drift = max((abs(int(liq_tr_m[k]["net_e8"]) - int(liq_ev_m[k]["net_e8"])) for k in liq_tr_m if k in liq_ev_m), default=0)
    exact_1to1, new_liqs = (set(liq_tr_m) == set(liq_ev_m)) and liq_drift == 0, [r for r in liq_rows if r["ts_ns"] > ts177_ns]
    m3c, m5c, m4c = (sum(1 for r in liq_rows if r["family"] == f) for f in FAMILIES)

    sym_s, fam_slip, o6_cnt, o6_fee, o6_slip = defaultdict(int), defaultdict(int), 0, 0, 0
    for t in trades:
        if not _is_taker_exit(t): continue
        slp, fout, er = _trade_e2_slip(t, bars, ts_idx), max(0, int(t.get("fee_out_e8") or 0)), str(t.get("exit_reason") or "")
        sym_s[str(t["symbol"])] += slp; fam_slip[_fam(str(t["arm"]))] += slp
        if str(t["arm"]) in OPT1_6_ARMS and er != "CycleTargetFlush": o6_cnt += 1; o6_fee += fout; o6_slip += slp
    tot_sl, tp_sl, t5_sl = sum(sym_s.values()), sum(v for s, v in sym_s.items() if s in THIN_5_PLUS_PEPE), sum(v for s, v in sym_s.items() if s in THIN_5_SYMS)
    o1_tot = (((opt1_188.get("e2_and_clean_universes") or {}).get("e2_friction_summary") or {}).get("by_category") or {}).get("TOTAL") or {}
    fam_e1, fam_arms = defaultdict(int), defaultdict(set)
    for sn in ls188.get("snapshots") or ():
        if (tr := str(sn.get("tier"))) in TIER_W0_E8:
            fam_e1[_fam(str(sn["arm"]))] += int(sn["equity_mtm_e8"]) - TIER_W0_E8[tr]; fam_arms[_fam(str(sn["arm"]))].add(str(sn["arm"]))
    fam_e2 = {f: fam_e1[f] - fam_slip[f] for f in FAMILIES}
    pa_e2 = {f: fam_e2[f] // max(len(fam_arms[f]), 1) for f in FAMILIES}
    o1_full = (((opt1_188.get("e2_and_clean_universes") or {}).get("universes") or {}).get("Full") or {}).get("by_family_scale") or {}
    o1_m4 = {v: float(((o1_full.get("M4") or {}).get("All") or {}).get(v, {}).get("e2_mtm_net_usd", 0.0)) for v in ("V2_ACTUAL", "REF_ACTUAL")}
    o1_m35 = {f: {v: float(((o1_full.get(f) or {}).get("All") or {}).get(v, {}).get("e2_mtm_net_usd", 0.0)) for v in ("V2_ACTUAL", "REF_ACTUAL")} for f in ("M3", "M5")}
    c1_pct, c2_pct = _r(100.0 * sum(1 for r in liq_rows if r["symbol"] in THIN_5_PLUS_PEPE) / max(len(liq_rows), 1), 4), _r(100.0 * tp_sl / max(tot_sl, 1), 4)

    ordered_cf = sorted(cf_ev, key=lambda e: (int(e["ts_ns"]), str(e["arm"]), str(e["tier"])))
    new_cfs = [{"global_cycle_num": idx, "arm": str(e["arm"]), "tier": str(e["tier"]), "arm_cycle_num": int(e["cycle_num"]), "ts_iso": _iso(int(e["ts_ns"])), "reds_closed": int(e["reds_closed"]), "babies_spared": int(e["babies_spared"]), "actual_red_cost_usd": usd_e8(int(e["actual_red_cost_e8"])), "debt_paid_usd": usd_e8(int(e["debt_paid_e8"])), "vault_transfer_usd": usd_e8(int(e["vault_transfer_e8"])), "rc01_err_e8": _cycle_rc01_err(e, trades)} for idx, e in enumerate(ordered_cf, 1) if int(e["ts_ns"]) > ts177_ns]
    fast_evs, n10_all, n10_post = [], [], []
    for fb in fbs:
        trig, ts = str(fb.get("trigger") or ""), int(fb.get("ts_ns") or 0)
        if trig == "fast_dd_500bp":
            k = (str(fb["arm"]), str(fb["tier"]), int(fb["trade_id"]))
            oc, fn = (str(tr_by_k[k].get("exit_reason") or ""), usd_e8(int(tr_by_k[k]["net_e8"]))) if k in tr_by_k else (("STILL_OPEN", usd_e8(int(op188_k[k]["upnl_e8"]))) if k in op188_k else ("UNKNOWN", None))
            fast_evs.append({"symbol": str(fb["symbol"]), "side": str(fb["side"]), "arm": k[0], "tier": k[1], "trade_id": k[2], "ts_ns": ts, "ts_iso": _iso(ts), "is_post_177h": ts > ts177_ns, "mae_bps": _r(float(fb.get("mae_bps") or 0.0), 2), "final_outcome": oc, "final_net_or_upnl_usd": fn})
        elif trig == "near_liq_10pct":
            n10_all.append(fb)
            if ts > ts177_ns: n10_post.append(fb)
    fast_evs.sort(key=lambda r: (r["ts_ns"], r["arm"], r["tier"], r["trade_id"]))
    n10_post.sort(key=lambda x: (int(x["ts_ns"]), str(x["arm"]), str(x["tier"]), int(x["trade_id"])))
    delta = {
        "liquidations": {"total": len(liq_rows), "M3": m3c, "M5": m5c, "M4": m4c, "old_177h_liqs": len(liq_rows) - len(new_liqs), "new_liqs_post_177h": len(new_liqs), "exact_1to1": exact_1to1, "drift_e8": liq_drift, "by_symbol": _grp_liqs(liq_rows, "symbol"), "by_side": _grp_liqs(liq_rows, "side"), "by_arm": _grp_liqs(liq_rows, "arm"), "by_tier": _grp_liqs(liq_rows, "tier"), "total_net_e8": (tn := sum(r["net_e8"] for r in liq_rows)), "total_net_usd": usd_e8(tn), "new_net_usd": usd_e8(sum(r["net_e8"] for r in new_liqs)), "new_items": new_liqs},
        "cycles_post_292": {"total_cycles": len(ordered_cf), "cycles_up_to_177h": len(ordered_cf) - len(new_cfs), "new_cycles_post_177h": len(new_cfs), "new_cycles_items": new_cfs},
        "fast_dd_500bp": {"fast_dd_total": len(fast_evs), "fast_dd_pre_177h": sum(1 for r in fast_evs if not r["is_post_177h"]), "fast_dd_new_post_177h": sum(1 for r in fast_evs if r["is_post_177h"]), "fast_dd_events": fast_evs},
        "near10_census": {"near10_total": len(n10_all), "near10_pre_177h": len(n10_all) - len(n10_post), "near10_new_post_177h": len(n10_post), "near10_by_family": {f: sum(1 for x in n10_all if _fam(str(x["arm"])) == f) for f in FAMILIES}, "near10_post_177h_by_family": {f: sum(1 for x in n10_post if _fam(str(x["arm"])) == f) for f in FAMILIES}, "near10_short_pct_total": _r(100.0 * sum(1 for x in n10_all if str(x.get("side")) == "Short") / max(len(n10_all), 1), 4), "near10_short_pct_post_177h": _r(100.0 * sum(1 for x in n10_post if str(x.get("side")) == "Short") / max(len(n10_post), 1), 4) if n10_post else 0.0, "new_items": [{"arm": str(x["arm"]), "tier": str(x["tier"]), "symbol": str(x["symbol"]), "side": str(x["side"]), "trade_id": int(x["trade_id"]), "ts_iso": _iso(int(x["ts_ns"])), "mae_bps": _r(float(x.get("mae_bps") or 0.0), 2)} for x in n10_post]},
        "drop_m4_full": {"thresholds": dict(DROP_M4_FULL_THRESHOLDS), "C1": {"thin5_pepe_liq_share_pct": c1_pct, "m3_zero": m3c == 0, "m5_zero": m5c == 0, "pass_interim": c1_pct >= DROP_M4_FULL_THRESHOLDS["c1_thin5_pepe_liq_share_min_pct"] and m3c == 0 and m5c == 0}, "C2": {"thin5_pepe_e2_slip_share_pct": c2_pct, "total_slip_usd": usd_e8(tot_sl), "thin5_pepe_slip_usd": usd_e8(tp_sl), "thin5_slip_usd": usd_e8(t5_sl), "rest_slip_usd": usd_e8(tot_sl - tp_sl), "pass_interim": c2_pct >= DROP_M4_FULL_THRESHOLDS["c2_thin5_pepe_e2_slip_share_min_pct"], "opt1_6arm_crosscheck": {"computed_cnt": o6_cnt, "opt1_cnt": int(o1_tot.get("count") or 0), "computed_fee_e8": o6_fee, "opt1_fee_e8": int(o1_tot.get("taker_fee_e8") or 0), "computed_slip_e8": o6_slip, "opt1_slip_e8": int(o1_tot.get("e2_slip_e8") or 0), "exact_slip_match": o6_slip == int(o1_tot.get("e2_slip_e8") or 0)}}, "C3": {"family_e2_mtm_usd": {f: usd_e8(fam_e2[f]) for f in FAMILIES}, "per_arm_e2_mtm_usd": {f: usd_e8(pa_e2[f]) for f in FAMILIES}, "opt1_m4_e2_mtm_usd": o1_m4, "opt1_m3m5_e2_mtm_usd": o1_m35, "pass_interim": fam_e2["M4"] < 0 and pa_e2["M4"] < min(pa_e2["M3"], pa_e2["M5"])}, "uptime_h": up188_h, "official_cut_hours": OFFICIAL_CUT_HOURS, "official_cut_432h_met": up188_h >= OFFICIAL_CUT_HOURS, "drop_m4_action_allowed_now": False},
    }
    return delta, liq_drift


def _build_uniusdt_resolution(
    trades: list[dict[str, Any]], tr_by_k: dict[tuple[str, str, int], dict[str, Any]], ls188: dict[str, Any],
    op188_k: dict[tuple[str, str, int], dict[str, Any]], ls177: dict[str, Any], ls165: dict[str, Any],
) -> dict[str, Any]:
    seed_ops = [o for o in (ls177.get("open_positions") or ()) if str(o.get("symbol")) == "UNIUSDT" and str(o.get("side")) == "Short"] or [o for o in (ls165.get("open_positions") or ()) if str(o.get("symbol")) == "UNIUSDT" and str(o.get("side")) == "Short"]
    seed_ks, uni_items = set(), []
    for o in seed_ops:
        k = (str(o["arm"]), str(o["tier"]), int(o["trade_id"])); seed_ks.add(k)
        if k in tr_by_k:
            t = tr_by_k[k]; er, net = str(t.get("exit_reason") or ""), int(t["net_e8"])
            uni_items.append({"arm": k[0], "family": _fam(k[0]), "tier": k[1], "trade_id": k[2], "status": "LIQUIDATED" if er == "IsolatedLiquidation" else "CLOSED", "exit_reason": er, "mae_bps": _r(float(t.get("mae_bps") or 0.0), 2), "net_e8": net, "net_usd": usd_e8(net), "upnl_e8": 0, "upnl_usd": 0.0, "mtm_net_e8": 0, "mtm_net_usd": 0.0, "liq_risk_e8": 0, "liq_risk_usd": 0.0, "dist_liq_pct_entry_gap": None, "dist_liq_pct_mark": None, "hold_h": _r(int(t.get("hold_ns") or 0) / HOUR_NS, 4)})
        elif k in op188_k:
            o2 = op188_k[k]
            mae, upnl, ofee, ofnd = float(o2["mae_bps"]), int(o2["upnl_e8"]), int(o2["open_fee_e8"]), int(o2["open_fund_e8"])
            mtm, lisk = upnl - ofee - ofnd, ((int(o2["qty_e8"]) * int(o2["entry_px_e8"])) // E8) // 5 + ofee + ofnd
            dmark = (int(o2["liq_px_e8"]) - int(o2["mark_px_e8"])) * 100.0 / max(int(o2["mark_px_e8"]), 1)
            uni_items.append({"arm": k[0], "family": _fam(k[0]), "tier": k[1], "trade_id": k[2], "status": "STILL_OPEN", "exit_reason": None, "mae_bps": _r(mae, 2), "net_e8": 0, "net_usd": 0.0, "upnl_e8": upnl, "upnl_usd": usd_e8(upnl), "mtm_net_e8": mtm, "mtm_net_usd": usd_e8(mtm), "liq_risk_e8": lisk, "liq_risk_usd": usd_e8(lisk), "dist_liq_pct_entry_gap": _r(LIQ_ENTRY_GAP_PCT - mae / 100.0, 4), "dist_liq_pct_mark": _r(dmark, 4), "hold_h": _r(float(o2["hold_secs"]) / 3600.0, 4)})
    uni_items.sort(key=lambda r: (r["family"], r["arm"], REAL_TIERS.index(r["tier"]) if r["tier"] in REAL_TIERS else 9, r["trade_id"]))

    def _agg_uni(rows: list[dict[str, Any]]) -> dict[str, Any]:
        op, cl, lq = [r for r in rows if r["status"] == "STILL_OPEN"], [r for r in rows if r["status"] == "CLOSED"], [r for r in rows if r["status"] == "LIQUIDATED"]
        return {"total": len(rows), "open_count": len(op), "closed_count": len(cl), "liq_count": len(lq), "total_upnl_usd": usd_e8(sum(r["upnl_e8"] for r in op)), "total_mtm_net_usd": usd_e8(sum(r["mtm_net_e8"] for r in op)), "total_liq_risk_usd": usd_e8(sum(r["liq_risk_e8"] for r in op)), "closed_net_usd": usd_e8(sum(r["net_e8"] for r in cl + lq)), "max_mae_bps": _r(max((r["mae_bps"] for r in rows), default=0.0), 2), "min_dist_liq_entry_gap_pct": _r(min((r["dist_liq_pct_entry_gap"] for r in op), default=0.0), 4), "min_dist_liq_mark_pct": _r(min((r["dist_liq_pct_mark"] for r in op), default=0.0), 4)}

    by_er: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in uni_items:
        if r["exit_reason"]: by_er[str(r["exit_reason"])].append(r)
    by_exit_reason = {er: {"count": len(v), "net_e8": (s := sum(x["net_e8"] for x in v)), "net_usd": usd_e8(s)} for er, v in sorted(by_er.items())}
    new_open_cnt = sum(1 for o in (ls188.get("open_positions") or ()) if str(o.get("symbol")) == "UNIUSDT" and str(o.get("side")) == "Short" and (str(o["arm"]), str(o["tier"]), int(o["trade_id"])) not in seed_ks)

    def _arm_emtm(ls: dict[str, Any], arm: str) -> int | None:
        snaps = [s for s in (ls.get("snapshots") or ()) if str(s.get("arm")) == arm and str(s.get("tier")) in TIER_W0_E8]
        return sum(int(s["equity_mtm_e8"]) - TIER_W0_E8[str(s["tier"])] for s in snaps) if snaps else None

    def _arm_uni(arm: str) -> dict[str, Any]:
        trs = [t for t in trades if str(t.get("arm")) == arm and str(t.get("symbol")) == "UNIUSDT"]
        tsh = [t for t in trs if str(t.get("side")) == "Short"]
        ops = [o for o in (ls188.get("open_positions") or ()) if str(o.get("arm")) == arm and str(o.get("symbol")) == "UNIUSDT"]
        osh = [o for o in ops if str(o.get("side")) == "Short"]
        cn, csn = sum(int(t["net_e8"]) for t in trs), sum(int(t["net_e8"]) for t in tsh)
        oup, omtm = sum(int(o["upnl_e8"]) for o in osh), sum(int(o["upnl_e8"]) - int(o["open_fee_e8"]) - int(o["open_fund_e8"]) for o in osh)
        oall = sum(int(o["upnl_e8"]) - int(o["open_fee_e8"]) - int(o["open_fund_e8"]) for o in ops)
        return {"closed_count": len(trs), "closed_net_usd": usd_e8(cn), "closed_short_count": len(tsh), "closed_short_net_usd": usd_e8(csn), "open_short_count": len(osh), "open_short_upnl_usd": usd_e8(oup), "open_short_mtm_net_usd": usd_e8(omtm), "total_uniusdt_mtm_e8": cn + oall, "total_uniusdt_mtm_usd": usd_e8(cn + oall)}

    v2_177, rf_177, v2_188, rf_188 = _arm_emtm(ls177, "M3CycleV2"), _arm_emtm(ls177, "M3Ref"), _arm_emtm(ls188, "M3CycleV2"), _arm_emtm(ls188, "M3Ref")
    d177 = (v2_177 - rf_177) if (v2_177 is not None and rf_177 is not None) else None
    d188 = (v2_188 - rf_188) if (v2_188 is not None and rf_188 is not None) else None
    u_v2, u_rf, m3v2_uni, uni_all = _arm_uni("M3CycleV2"), _arm_uni("M3Ref"), [r for r in uni_items if r["arm"] == "M3CycleV2"], _agg_uni(uni_items)
    verdict = ("STILL_OPEN_RIGHT_CENSORED" if uni_all["open_count"] == uni_all["total"] and uni_all["total"] > 0 else ("FULLY_RESOLVED_REVERTED" if uni_all["open_count"] == 0 and uni_all["liq_count"] == 0 and uni_all["total"] > 0 else ("LIQUIDATED" if uni_all["liq_count"] > 0 and uni_all["open_count"] == 0 else "PARTIALLY_RESOLVED")))
    balance = {"m3v2_e_mtm_177h_usd": usd_e8(v2_177) if v2_177 is not None else None, "m3ref_e_mtm_177h_usd": usd_e8(rf_177) if rf_177 is not None else None, "diff_v2_minus_ref_177h_usd": usd_e8(d177) if d177 is not None else None, "m3v2_e_mtm_188h_usd": usd_e8(v2_188) if v2_188 is not None else None, "m3ref_e_mtm_188h_usd": usd_e8(rf_188) if rf_188 is not None else None, "diff_v2_minus_ref_188h_usd": usd_e8(d188) if d188 is not None else None, "swing_177h_to_188h_usd": usd_e8(d188 - d177) if (d188 is not None and d177 is not None) else None, "m3v2_uniusdt": u_v2, "m3ref_uniusdt": u_rf, "uniusdt_diff_v2_minus_ref_usd": usd_e8(u_v2["total_uniusdt_mtm_e8"] - u_rf["total_uniusdt_mtm_e8"]), "right_censoring_persists": bool(uni_all["open_count"] > 0)}
    return {"by_exit_reason": by_exit_reason, "m3v2_4_positions": {**_agg_uni(m3v2_uni), "items": m3v2_uni}, "by_family": {**{f: _agg_uni([r for r in uni_items if r["family"] == f]) for f in FAMILIES}, "ALL": uni_all}, "new_uniusdt_shorts_open_at_188h_count": new_open_cnt, "m3v2_vs_m3ref_balance": balance, "resolution_verdict": verdict, "items": uni_items}


def run_mod_ye2026_delta_and_uniusdt(
    vault_dir: Path, opt1_188h_json: Path, *, vault_177h_ls: Path | None = None, vault_165h_ls: Path | None = None,
) -> dict[str, Any]:
    """Run Wave 1 Agent 1 audit: 188h scoreboard 64/64, 177h->188h delta, DROP_M4_FULL, UNIUSDT Short resolution."""
    vdir = Path(vault_dir)
    load_j = lambda p: json.loads(Path(p).read_text(encoding="utf-8")) if (p and Path(p).is_file()) else None
    ls188, ls177, ls165, opt1_188 = load_j(vdir / "latest_state.json") or {}, load_j(vault_177h_ls) or {}, load_j(vault_165h_ls) or {}, load_j(opt1_188h_json) or {}
    bars, ts_idx, trunc_tot, cmid_tot = _load_market_index(vdir / "market_1m.jsonl")
    arm_dirs = sorted(p for p in vdir.iterdir() if p.is_dir())
    reg_vl, r_trunc = _load_regime_vl(arm_dirs); trunc_tot += r_trunc
    all_trades, tr_by_k, liq_ev, cf_ev, fbs = [], {}, [], [], []
    max_drift, ev_scanned = abs(int(ls188.get("global_max_abs_drift_e8") or 0)), 0
    keep_ev = lambda e: e.get("event_type") in ("liquidation", "cycle_flush", "flight_blackbox_60s")
    for ad in arm_dirs:
        trs, t1, c1, _ = _scan_jsonl(ad / "trades.jsonl")
        evs, t2, c2, n_ev = _scan_jsonl(ad / "events.jsonl", keep_ev)
        trunc_tot += t1 + t2; cmid_tot += c1 + c2; ev_scanned += n_ev
        for tr in trs:
            max_drift = max(max_drift, abs(int(tr["gross_e8"]) - int(tr["fee_in_e8"]) - int(tr["fee_out_e8"]) - int(tr["funding_e8"]) - int(tr["net_e8"])), abs(int(tr.get("drift_e8") or 0)))
            tr_by_k[(str(tr["arm"]), str(tr["tier"]), int(tr["trade_id"]))] = tr; all_trades.append(tr)
        for ev in evs:
            et = ev.get("event_type")
            (liq_ev if et == "liquidation" else (cf_ev if et == "cycle_flush" else fbs)).append(ev)

    snaps188, snaps177 = ls188.get("snapshots") or [], ls177.get("snapshots") or []
    scoreboard_64, cons_err, snap_drift = _build_scoreboard_64(snaps188, snaps177, reg_vl)
    max_drift, ts177_ns = max(max_drift, snap_drift), int(ls177.get("ts_ns") or TS177_DEFAULT_NS)
    up177_s, up188_s = float(ls177.get("uptime_secs") or UP177_DEFAULT_SECS), float(ls188.get("uptime_secs") or 0.0)
    up177_h, up188_h, d_hours = _r(up177_s / 3600.0, 4), _r(up188_s / 3600.0, 4), _r((up188_s - up177_s) / 3600.0, 4)
    op188_list, op177_list = ls188.get("open_positions") or [], ls177.get("open_positions") or []
    op188_k = {(str(o["arm"]), str(o["tier"]), int(o["trade_id"])): o for o in op188_list}
    delta_177h_to_188h, liq_drift = _build_delta_177h_to_188h(all_trades, tr_by_k, liq_ev, cf_ev, fbs, ls188, op188_k, bars, ts_idx, opt1_188, ts177_ns, up188_h)
    max_drift = max(max_drift, liq_drift)
    if cmid_tot != 0: raise ValueError(f"Non-zero corrupt_mid_lines detected: {cmid_tot}")
    if max_drift != 0: raise ValueError(f"Non-zero max_abs_drift_e8 detected: {max_drift}")
    if cons_err != 0: raise ValueError(f"Non-zero conservation_max_abs_err_e8 detected: {cons_err}")
    recon = {"portfolios_reconciled": len(snaps188), "arms_scanned": len(arm_dirs), "trades_scanned": len(all_trades), "events_scanned": ev_scanned, "drift_e8": max(max_drift, cons_err), "max_abs_drift_e8": max_drift, "conservation_max_abs_err_e8": cons_err, "truncated_tail_lines": trunc_tot, "corrupt_mid_lines": cmid_tot, "corrupt_mid": cmid_tot, "uptime_177h": up177_h, "uptime_188h": up188_h, "delta_hours": d_hours, "pulse_seq_177h": int(ls177.get("pulse_seq") or PSEQ177_DEFAULT), "pulse_seq_188h": int(ls188.get("pulse_seq") or 0), "ts177_iso": _iso(ts177_ns), "ts188_iso": _iso(int(ls188.get("ts_ns") or 0)), "open_positions_177h": len(op177_list), "open_positions_188h": len(op188_list)}
    return sanitize_json({"module": "mod_ye2026_delta_and_uniusdt", "epistemic_tags": ["[EMPIRICAL_REAL_188H]", "[EXACT_REACCOUNTING_E8]"], "reconciliation": recon, "scoreboard_64": scoreboard_64, "delta_177h_to_188h": delta_177h_to_188h, "uniusdt_short_resolution": _build_uniusdt_resolution(all_trades, tr_by_k, ls188, op188_k, ls177, ls165)})
