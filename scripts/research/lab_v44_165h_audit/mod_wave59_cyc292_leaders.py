"""Wave 1 Agent 2 — 59 Liqs & DROP_M4, M4F3 Cycles #289-#292 RC01, Frozen Runners 112h->137h->165h."""
from __future__ import annotations

import bisect, json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import (
    DROP_M4_FULL_THRESHOLDS, E8, HOUR_NS, NS_PER_SEC, OFFICIAL_CUT_HOURS,
    T_CRIT_V4, THIN_5_PLUS_PEPE, THIN_5_SYMS, TIER_W0_E8, eval_h43_09_l5_e2, sanitize_json, usd_e8,
)

__all__ = ["run_mod_wave59_cyc292_leaders"]

TS137_DEFAULT_NS = 1798580571894602621
LIQ_ADV_BPS, TKR_NUM, TKR_DEN, MKR_NUM, MKR_DEN = 1944.5, 55, 100_000, 2, 10_000
OPT1_6_ARMS = frozenset({"M3Ref", "M3CycleV2", "M5HeavyRef", "M5HeavyCycleV2", "M4Ref", "M4FortressV3"})
LARGE_TIERS = frozenset({"Tier1000", "Tier2000"})
BD_RULES = ("BD1_FUNDING_COMP", "BD2_TWO_STEP_ASYM", "BD3_NEARMISS_TIEBREAK", "BD_COMBO_123", "CTRL_SCAR_MINUS2BP")
OPT1_RULES = (("OPT1_HWM_OPW", "OPT1_STATIC_HWM_OPW"), ("OPT1_HWM_MTM", "OPT1_STATIC_HWM_MTM"), ("FLAT_V15_HWM_OPW", "FLAT_V15_HWM_OPW"))

_fam = lambda arm: "M3" if arm.startswith("M3") else ("M5" if arm.startswith("M5") else "M4")
_iso = lambda ts_ns: "" if ts_ns <= 0 else datetime.fromtimestamp(ts_ns / NS_PER_SEC, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
_r = lambda val, nd=4: round(float(val), nd)


def _read_jsonl_tolerant(path: Path) -> tuple[list[dict[str, Any]], int, int]:
    """Read JSONL tolerating only a truncated final line; count any mid-file corruption."""
    rows, trunc, cmid = [], 0, 0
    raw_lines = path.read_bytes().splitlines()
    last_idx = max((i for i, b in enumerate(raw_lines) if b.strip()), default=-1)
    for i, raw in enumerate(raw_lines):
        if not raw.strip(): continue
        try:
            obj = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            trunc, cmid = (trunc + 1, cmid) if i == last_idx else (trunc, cmid + 1)
            continue
        if isinstance(obj, dict): rows.append(obj)
        else: trunc, cmid = (trunc + 1, cmid) if i == last_idx else (trunc, cmid + 1)
    return rows, trunc, cmid


def _load_market_index(m1_path: Path) -> tuple[dict[str, list[tuple[int, int, int, int, int, int]]], dict[str, list[int]], int, int]:
    rows, trunc, cmid = _read_jsonl_tolerant(m1_path)
    by_sym: dict[str, list[tuple[int, int, int, int, int, int]]] = defaultdict(list)
    for row in rows:
        ts = int(row.get("ts_ns") or 0)
        for s in row.get("symbols") or ():
            if sym := str(s.get("symbol") or ""):
                by_sym[sym].append((ts, int(s.get("high_mid_e8") or 0), int(s.get("low_mid_e8") or 0), int(s.get("close_mid_e8") or 0), int(s.get("min_bid_l5_e8") or 0), int(s.get("min_ask_l5_e8") or 0)))
    return dict(by_sym), {sym: [b[0] for b in bars] for sym, bars in by_sym.items()}, trunc, cmid


def _nearest_l5(bars_by_sym: dict[str, list[tuple[int, int, int, int, int, int]]], ts_idx: dict[str, list[int]], sym: str, side: str, ts_ns: int) -> int:
    bars, tss = bars_by_sym.get(sym), ts_idx.get(sym)
    if not bars or not tss: return 0
    i = bisect.bisect_left(tss, ts_ns)
    bi = 0 if i <= 0 else (len(tss) - 1 if i >= len(tss) else (i - 1 if (ts_ns - tss[i - 1]) <= (tss[i] - ts_ns) else i))
    return bars[bi][4] if side == "Long" else bars[bi][5]


def _infer_flushed_qty(leg: dict[str, Any], dw: int) -> tuple[int, int, int, bool]:
    """Infer exact remaining flushed qty_e8, flush_gross_e8, flush_fee_e8 from wallet cashflow delta."""
    sign = 1 if str(leg.get("side") or "") == "Long" else -1
    epx, xpx, lpx = int(leg["entry_px_e8"]), int(leg["exit_px_e8"]), int(leg["last_exit_px_e8"])
    qty, g0, f0 = int(leg["qty_e8"]), int(leg["gross_e8"]), int(leg["fee_out_e8"])
    if lpx == xpx and dw == g0 - f0: return qty, g0, f0, False
    denom = sign * (lpx - epx) - lpx * (TKR_NUM / TKR_DEN)
    q_est = int(round(dw * E8 / denom)) if denom else qty
    for step in (10_000_000, 1_000_000, 100_000, 1):
        base = (q_est // step) * step
        for dq in range(-250, 251):
            qt = base + dq * step
            if qt <= 0 or qt > qty: continue
            gt, nt = (sign * (lpx - epx) * qt) // E8, (lpx * qt) // E8
            for k in (0, 50_000, 99_999):
                ft = (nt * TKR_NUM + k) // TKR_DEN
                if gt - ft == dw: return qt, gt, ft, True
    raise ValueError(f"Exact flushed qty not found for tid={leg.get('trade_id')} dw={dw}")


def _grp_liqs(rows: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    grp: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows: grp[str(r[key])].append(r)
    return {k: {"count": len(v), "net_e8": (s := sum(x["net_e8"] for x in v)), "net_usd": usd_e8(s)} for k, v in sorted(grp.items())}


def _block1_liqs_drop_m4(trades: list[dict[str, Any]], liq_events: list[dict[str, Any]], ls: dict[str, Any], bars_by_sym: dict[str, Any], ts_idx: dict[str, list[int]], ts137_ns: int, opt1_165: dict[str, Any], io_meta: dict[str, int]) -> dict[str, Any]:
    liq_tr_m, liq_ev_m, liq_rows = {}, {(str(e["arm"]), str(e["tier"]), int(e["trade_id"])): e for e in liq_events}, []
    for t in trades:
        if t.get("exit_reason") != "IsolatedLiquidation": continue
        k = (str(t["arm"]), str(t["tier"]), int(t["trade_id"]))
        liq_tr_m[k] = t
        cts, ens, net = int(t["close_ts_ns"]), int(t.get("first_fill_ts_ns") or t.get("order_sent_ts_ns") or 0), int(t["net_e8"])
        hold_ns = int(t.get("hold_ns") or max(0, cts - ens))
        liq_rows.append({"symbol": str(t["symbol"]), "side": str(t["side"]), "arm": k[0], "family": _fam(k[0]), "tier": k[1], "scale": "Large" if k[1] in LARGE_TIERS else "Small", "trade_id": k[2], "ts_ns": cts, "ts_iso": _iso(cts), "mae_bps": _r(float(t.get("mae_bps") or 0.0), 4), "net_e8": net, "net_usd": usd_e8(net), "hold_h": _r(hold_ns / HOUR_NS, 4)})
    liq_rows.sort(key=lambda r: (r["ts_ns"], r["arm"], r["tier"], r["trade_id"]))
    recon_drift = max((abs(int(liq_tr_m[k]["net_e8"]) - int(liq_ev_m[k]["net_e8"])) for k in liq_tr_m if k in liq_ev_m), default=0)
    exact_1to1, new15 = (set(liq_tr_m) == set(liq_ev_m)) and recon_drift == 0, [r for r in liq_rows if r["ts_ns"] > ts137_ns]
    bmap: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in new15: bmap[r["ts_ns"]].append(r)
    bursts = [{"ts_ns": ts, "ts_iso": _iso(ts), "count": len(g), "symbols": sorted({x["symbol"] for x in g}), "sides": sorted({x["side"] for x in g}), "arms": sorted({x["arm"] for x in g}), "scales": sorted({x["scale"] for x in g}), "tiers": sorted({x["tier"] for x in g}), "net_e8": (s := sum(x["net_e8"] for x in g)), "net_usd": usd_e8(s)} for ts, g in sorted(bmap.items())]

    m4m_rows = [r for r in liq_rows if r["arm"] == "M4Manual" and r["tier"] == "Tier2000"]
    m4m_sn = next((s for s in (ls.get("snapshots") or ()) if s.get("arm") == "M4Manual" and s.get("tier") == "Tier2000"), {})
    m4m_debt, m4m_res, m4m_f = int((m4m_sn.get("cycle_flush") or {}).get("liq_debt_e8") or 0), int(m4m_sn.get("manual_reserve_e8") or 0), (m4m_rows[0] if m4m_rows else None)
    m4m_highlight = {"arm": "M4Manual", "tier": "Tier2000", "is_first_liq_in_arm_tier": len(m4m_rows) == 1, "snapshot_liquidations_count": int(m4m_sn.get("liquidations_count") or 0), "trade_id": m4m_f["trade_id"] if m4m_f else None, "symbol": m4m_f["symbol"] if m4m_f else None, "side": m4m_f["side"] if m4m_f else None, "ts_ns": m4m_f["ts_ns"] if m4m_f else None, "ts_iso": m4m_f["ts_iso"] if m4m_f else "", "mae_bps": m4m_f["mae_bps"] if m4m_f else None, "hold_h": m4m_f["hold_h"] if m4m_f else None, "net_e8": m4m_f["net_e8"] if m4m_f else 0, "net_usd": m4m_f["net_usd"] if m4m_f else 0.0, "liq_debt_e8": m4m_debt, "liq_debt_usd": usd_e8(m4m_debt), "manual_reserve_e8": m4m_res, "manual_reserve_usd": usd_e8(m4m_res), "debt_matches_abs_net_e8": bool(m4m_f and m4m_debt == abs(m4m_f["net_e8"]))}

    sym_s, er_s, fam_slip = defaultdict(lambda: [0, 0, 0, 0]), defaultdict(lambda: [0, 0, 0, 0]), defaultdict(int)
    o6_cnt = o6_fee = o6_slip = 0
    for t in trades:
        er = str(t.get("exit_reason") or "")
        ex_not = (int(t.get("exit_px_e8") or 0) * int(t.get("qty_e8") or 0)) // E8 or int(t.get("filled_notional_e8") or 0)
        fout = max(0, int(t.get("fee_out_e8") or 0))
        if not (er in ("PruneEmergency", "CycleFlushV2", "CycleTargetFlush") or (er == "PruneAntiStub" and fout * 10_000.0 / max(ex_not, 1) > 3.5)): continue
        sym, side, cts = str(t["symbol"]), str(t.get("side") or "Long"), int(t["close_ts_ns"])
        ml5 = min((v for v in (_nearest_l5(bars_by_sym, ts_idx, sym, side, cts), int(t.get("exit_opp_l5_e8") or 0)) if v > 0), default=0)
        _, _, slp, g20, _ = eval_h43_09_l5_e2(ex_not, ml5)
        for d, k in ((sym_s, sym), (er_s, er)): d[k][0] += 1; d[k][1] += fout; d[k][2] += slp; d[k][3] += int(g20)
        fam_slip[_fam(str(t["arm"]))] += slp
        if str(t["arm"]) in OPT1_6_ARMS and er != "CycleTargetFlush": o6_cnt += 1; o6_fee += fout; o6_slip += slp

    tot_sl, tp_sl, t5_sl = sum(v[2] for v in sym_s.values()), sum(v[2] for s, v in sym_s.items() if s in THIN_5_PLUS_PEPE), sum(v[2] for s, v in sym_s.items() if s in THIN_5_SYMS)
    o1_tot = (((opt1_165.get("e2_and_clean_universes") or {}).get("e2_friction_summary") or {}).get("by_category") or {}).get("TOTAL") or {}
    fam_e1, fam_arms = defaultdict(int), defaultdict(set)
    for sn in ls.get("snapshots") or ():
        if (tr := str(sn["tier"])) in TIER_W0_E8: fam_e1[_fam(str(sn["arm"]))] += int(sn["equity_mtm_e8"]) - TIER_W0_E8[tr]; fam_arms[_fam(str(sn["arm"]))].add(str(sn["arm"]))
    fam_e2 = {f: fam_e1[f] - fam_slip[f] for f in ("M3", "M5", "M4")}
    pa_e2 = {f: fam_e2[f] // max(len(fam_arms[f]), 1) for f in ("M3", "M5", "M4")}
    o1_full = (((opt1_165.get("e2_and_clean_universes") or {}).get("universes") or {}).get("Full") or {}).get("by_family_scale") or {}
    o1_m4 = {v: float(((o1_full.get("M4") or {}).get("All") or {}).get(v, {}).get("e2_mtm_net_usd", 0.0)) for v in ("V2_ACTUAL", "REF_ACTUAL")}
    o1_m35 = {f: {v: float(((o1_full.get(f) or {}).get("All") or {}).get(v, {}).get("e2_mtm_net_usd", 0.0)) for v in ("V2_ACTUAL", "REF_ACTUAL")} for f in ("M3", "M5")}
    c1_pct, c2_pct = _r(100.0 * sum(1 for r in liq_rows if r["symbol"] in THIN_5_PLUS_PEPE) / max(len(liq_rows), 1), 4), _r(100.0 * tp_sl / max(tot_sl, 1), 4)
    m3c, m5c, m4c = (sum(1 for r in liq_rows if r["family"] == f) for f in ("M3", "M5", "M4"))
    up_h = _r(float(ls.get("uptime_secs") or 0.0) / 3600.0, 4)
    return {
        "epistemic_tags": ["[EMPIRICAL_REAL_165H]", "[EXACT_REACCOUNTING_E8]"],
        "io_reconciliation": {**io_meta, "total_liqs": len(liq_rows), "liq_events_count": len(liq_events), "exact_1to1": exact_1to1, "drift_e8": max(recon_drift, io_meta["max_abs_drift_e8"]), "M3": m3c, "M5": m5c, "M4": m4c, "old_137h_liqs": len(liq_rows) - len(new15), "new_liqs_post_137h": len(new15), "ts137_ns": ts137_ns, "ts137_iso": _iso(ts137_ns)},
        "all_59_grouped": {"by_symbol": _grp_liqs(liq_rows, "symbol"), "by_side": _grp_liqs(liq_rows, "side"), "by_family": _grp_liqs(liq_rows, "family"), "by_arm": _grp_liqs(liq_rows, "arm"), "by_tier": _grp_liqs(liq_rows, "tier"), "by_scale": _grp_liqs(liq_rows, "scale"), "total_net_e8": (t59 := sum(r["net_e8"] for r in liq_rows)), "total_net_usd": usd_e8(t59)},
        "new_15_liquidations": {"count": len(new15), "net_e8": (n15 := sum(r["net_e8"] for r in new15)), "net_usd": usd_e8(n15), "strk_short_share_pct": _r(100.0 * sum(1 for r in new15 if r["symbol"] == "STRKUSDT" and r["side"] == "Short") / max(len(new15), 1), 4), "by_symbol": _grp_liqs(new15, "symbol"), "by_side": _grp_liqs(new15, "side"), "by_arm": _grp_liqs(new15, "arm"), "by_tier": _grp_liqs(new15, "tier"), "by_scale": _grp_liqs(new15, "scale"), "micro_bursts": bursts, "items": new15},
        "m4manual_tier2000_first_liq": m4m_highlight,
        "taker_e2_l5_slippage_all_16_arms": {"total_taker_trades": sum(v[0] for v in er_s.values()), "total_slip_e8": tot_sl, "total_slip_usd": usd_e8(tot_sl), "thin5_pepe_slip_e8": tp_sl, "thin5_pepe_slip_usd": usd_e8(tp_sl), "thin5_slip_e8": t5_sl, "thin5_slip_usd": usd_e8(t5_sl), "rest_slip_e8": tot_sl - tp_sl, "rest_slip_usd": usd_e8(tot_sl - tp_sl), "thin5_pepe_slip_share_pct": c2_pct, "by_exit_reason": {k: {"count": v[0], "fee_out_e8": v[1], "fee_out_usd": usd_e8(v[1]), "slip_e8": v[2], "slip_usd": usd_e8(v[2]), "gt20_cnt": v[3]} for k, v in sorted(er_s.items())}, "by_symbol": {s: {"count": v[0], "fee_out_e8": v[1], "fee_out_usd": usd_e8(v[1]), "slip_e8": v[2], "slip_usd": usd_e8(v[2]), "gt20_cnt": v[3], "in_thin5_pepe": s in THIN_5_PLUS_PEPE} for s, v in sorted(sym_s.items(), key=lambda x: (-x[1][2], x[0]))}, "opt1_6arm_crosscheck": {"computed_cnt": o6_cnt, "opt1_cnt": int(o1_tot.get("count") or 0), "computed_fee_e8": o6_fee, "opt1_fee_e8": int(o1_tot.get("taker_fee_e8") or 0), "computed_slip_e8": o6_slip, "opt1_slip_e8": int(o1_tot.get("e2_slip_e8") or 0), "exact_slip_match": o6_slip == int(o1_tot.get("e2_slip_e8") or 0)}},
        "drop_m4_full_interim_compliance": {"thresholds": dict(DROP_M4_FULL_THRESHOLDS), "c1_thin5_pepe_liq_share_pct": c1_pct, "c1_pass_interim": c1_pct >= DROP_M4_FULL_THRESHOLDS["c1_thin5_pepe_liq_share_min_pct"] and m3c == 0 and m5c == 0, "c2_thin5_pepe_e2_slip_share_pct": c2_pct, "c2_pass_interim": c2_pct >= DROP_M4_FULL_THRESHOLDS["c2_thin5_pepe_e2_slip_share_min_pct"], "c3_all16_family_e2_mtm_usd": {f: usd_e8(fam_e2[f]) for f in ("M3", "M5", "M4")}, "c3_all16_per_arm_e2_mtm_usd": {f: usd_e8(pa_e2[f]) for f in ("M3", "M5", "M4")}, "c3_opt1_m4_e2_mtm_usd": o1_m4, "c3_opt1_m3m5_e2_mtm_usd": o1_m35, "c3_interim_drag_confirmed": fam_e2["M4"] < 0 and pa_e2["M4"] < min(pa_e2["M3"], pa_e2["M5"]), "uptime_h": up_h, "official_cut_hours": OFFICIAL_CUT_HOURS, "official_cut_432h_met": up_h >= OFFICIAL_CUT_HOURS, "drop_m4_action_allowed_now": False},
    }


def _audit_one_cycle(cf: dict[str, Any], g_cyc: int, m4_trades: list[dict[str, Any]], m4_events: list[dict[str, Any]], ls: dict[str, Any], bars_by_sym: dict[str, Any], ts_idx: dict[str, list[int]]) -> dict[str, Any]:
    tier, cf_ts = str(cf["tier"]), int(cf["ts_ns"])
    t_tier = [t for t in m4_trades if t.get("tier") == tier]
    legs = [t for t in t_tier if t.get("exit_reason") == "CycleFlushV2" and int(t.get("close_ts_ns") or 0) == cf_ts]
    last_pre = max((t for t in t_tier if int(t.get("close_ts_ns") or 0) < cf_ts), key=lambda x: (int(x["close_ts_ns"]), int(x["trade_id"])))
    pre_cts = int(last_pre["close_ts_ns"])
    mid_ent = [t for t in t_tier if pre_cts < int(t.get("first_fill_ts_ns") or 0) <= cf_ts]
    open_mid = [o for o in (ls.get("open_positions") or ()) if o.get("arm") == "M4FortressV3" and o.get("tier") == tier and pre_cts < int(o.get("entry_ts_ns") or 0) <= cf_ts]
    mid_fin = sum(int(t.get("fee_in_e8") or 0) for t in mid_ent) + sum(int(o.get("open_fee_e8") or 0) for o in open_mid)
    mid_fnd = sum(int(e.get("funding_cost_e8") or 0) for e in m4_events if e.get("event_type") == "funding_settlement" and e.get("tier") == tier and pre_cts < int(e.get("ts_ns") or 0) <= cf_ts)
    mid_liq = sum(int(e.get("net_e8") or 0) for e in m4_events if e.get("event_type") == "liquidation" and e.get("tier") == tier and pre_cts < int(e.get("ts_ns") or 0) <= cf_ts)
    wal_before = int(last_pre["wallet_after_e8"]) - mid_fin - mid_fnd + mid_liq
    op_gain, fl_gross, fl_fee, red_cost, net_post = int(cf["cycle_op_gain_e8"]), int(cf["flush_gross_e8"]), int(cf["taker_fee_paid_at_flush_e8"]), int(cf["actual_red_cost_e8"]), int(cf["net_post_e8"])
    debt_after, debt_paid, vault_tr, op_wal_after = int(cf["liq_debt_e8"]), int(cf["debt_paid_e8"]), int(cf["vault_transfer_e8"]), int(cf["op_wallet_after_e8"])
    debt_before, prev_w, leg_rows, max_r = debt_after + debt_paid, wal_before, [], 0.0
    oc_cnt, sum_g, sum_f, sum_slp, sum_nslp, sum_fe1, sum_fe2, sum_ce1, sum_ce2 = {"HIT_LIQ": 0, "HIT_TP": 0, "OPEN_EOF_MTM": 0}, 0, 0, 0, 0, 0, 0, 0, 0
    for leg in legs:
        dw, prev_w = int(leg["wallet_after_e8"]) - prev_w, int(leg["wallet_after_e8"])
        rem_q, g_leg, f_leg, had_p = _infer_flushed_qty(leg, dw)
        sum_g += g_leg; sum_f += f_leg
        sym, side, epx, lpx = str(leg["symbol"]), str(leg["side"]), int(leg["entry_px_e8"]), int(leg["last_exit_px_e8"])
        sign, ex_not, nom_not = (1 if side == "Long" else -1), (lpx * rem_q) // E8, (int(leg["exit_px_e8"]) * int(leg["qty_e8"])) // E8
        ml5 = min((v for v in (_nearest_l5(bars_by_sym, ts_idx, sym, side, cf_ts), int(leg.get("exit_opp_l5_e8") or 0)) if v > 0), default=0)
        ratio, xbps, slp, _, _ = eval_h43_09_l5_e2(ex_not, ml5)
        _, _, nslp, _, _ = eval_h43_09_l5_e2(nom_not, ml5)
        max_r = max(max_r, ratio); sum_slp += slp; sum_nslp += nslp
        post = bars_by_sym[sym][bisect.bisect_right(ts_idx[sym], cf_ts):]
        tp_bps = max(float(leg.get("tp_target_bps") or 10.0), 1.0)
        liq_px, tp_px = int(round(epx * (1.0 - sign * LIQ_ADV_BPS / 10_000.0))), int(round(epx * (1.0 + sign * tp_bps / 10_000.0)))
        oc, hit_ts = "OPEN_EOF_MTM", None
        for b in post:
            if (sign > 0 and 0 < b[2] <= liq_px) or (sign < 0 and b[1] >= liq_px): oc, hit_ts = "HIT_LIQ", b[0]; break
            if (sign > 0 and b[1] >= tp_px) or (sign < 0 and 0 < b[2] <= tp_px): oc, hit_ts = "HIT_TP", b[0]; break
        oc_cnt[oc] += 1
        eof_px = post[-1][3] if post else lpx
        if oc == "HIT_LIQ": cf_e1, cf_slp = -((rem_q * epx // E8) // 5), 0
        elif oc == "HIT_TP": cf_e1, cf_slp = ((sign * (tp_px - epx) * rem_q) // E8) - (((tp_px * rem_q // E8) * MKR_NUM) // MKR_DEN), 0
        else:
            eof_not = (eof_px * rem_q) // E8
            cf_e1 = ((sign * (eof_px - epx) * rem_q) // E8) - ((eof_not * TKR_NUM) // TKR_DEN)
            _, _, cf_slp, _, _ = eval_h43_09_l5_e2(eof_not, (post[-1][4] if side == "Long" else post[-1][5]) if post else ml5)
        fe1, fe2, ce2 = dw, dw - slp, cf_e1 - cf_slp
        sum_fe1 += fe1; sum_fe2 += fe2; sum_ce1 += cf_e1; sum_ce2 += ce2
        leg_rows.append({"trade_id": int(leg["trade_id"]), "symbol": sym, "side": side, "had_prior_partial_exit": had_p, "orig_qty_e8": int(leg["qty_e8"]), "flushed_rem_qty_e8": rem_q, "entry_px_e8": epx, "last_exit_px_e8": lpx, "trade_gross_e8": int(leg["gross_e8"]), "flush_gross_e8": g_leg, "flush_fee_e8": f_leg, "wallet_delta_e8": dw, "l5_ratio": _r(ratio, 5), "extra_bps": _r(xbps, 4), "e2_slip_e8": slp, "e2_slip_usd": usd_e8(slp), "cf_outcome": oc, "cf_hit_iso": _iso(hit_ts or 0), "eof_mid_e8": eof_px, "cf_hold_e1_e8": cf_e1, "cf_hold_e2_e8": ce2, "delta_e1_e8": fe1 - cf_e1, "delta_e1_usd": usd_e8(fe1 - cf_e1), "delta_e2_e8": fe2 - ce2, "delta_e2_usd": usd_e8(fe2 - ce2)})
    ec, en, ed, ew, elg, elf = (-fl_gross + fl_fee) - red_cost, (op_gain - red_cost) - net_post, (debt_before - debt_paid) - debt_after, (wal_before - op_wal_after) - red_cost, sum_g - fl_gross, sum_f - fl_fee
    rc01_err, d_e1, d_e2 = max(abs(ec), abs(en), abs(ed), abs(ew), abs(elg), abs(elf)), sum_fe1 - sum_ce1, sum_fe2 - sum_ce2
    return {
        "event_id": {"global_cycle_num": g_cyc, "arm": "M4FortressV3", "tier": tier, "arm_cycle_num": int(cf["cycle_num"]), "ts_ns": cf_ts, "ts_iso": _iso(cf_ts), "reds_closed": int(cf["reds_closed"]), "babies_spared": int(cf["babies_spared"]), "ratio_pct": _r(float(cf.get("ratio_pct") or 0.0), 4), "theta_pct": _r(float(cf.get("theta_pct") or 0.0), 4)},
        "satoshi_receipt_e8": {"op_gain_e8": op_gain, "flush_gross_e8": fl_gross, "taker_fee_e8": fl_fee, "actual_red_cost_e8": red_cost, "net_post_e8": net_post, "liq_debt_before_e8": debt_before, "debt_paid_e8": debt_paid, "liq_debt_after_e8": debt_after, "vault_transfer_e8": vault_tr, "op_wallet_after_e8": op_wal_after, "reds_closed": int(cf["reds_closed"]), "babies_spared": int(cf["babies_spared"]), "prev_trade_id": int(last_pre["trade_id"]), "prev_trade_wallet_after_e8": int(last_pre["wallet_after_e8"]), "mid_entry_tids": [int(x["trade_id"]) for x in mid_ent] + [int(x["trade_id"]) for x in open_mid], "mid_entry_fee_e8": mid_fin, "mid_funding_e8": mid_fnd, "wal_before_flush_e8": wal_before, "usd": {"op_gain": usd_e8(op_gain), "flush_gross": usd_e8(fl_gross), "taker_fee": usd_e8(fl_fee), "actual_red_cost": usd_e8(red_cost), "net_post": usd_e8(net_post), "liq_debt_before": usd_e8(debt_before), "debt_paid": usd_e8(debt_paid), "liq_debt_after": usd_e8(debt_after), "vault_transfer": usd_e8(vault_tr), "op_wallet_after": usd_e8(op_wal_after)}},
        "conservation_rc01": {"err_cost_e8": ec, "err_net_e8": en, "err_debt_e8": ed, "err_wallet_e8": ew, "err_leg_gross_e8": elg, "err_leg_fee_e8": elf, "rc01_err_e8": rc01_err},
        "partial_exit_reconciliation": {"sum_trade_gross_e8": (stg := sum(int(x["gross_e8"]) for x in legs)), "flush_gross_e8": fl_gross, "diff_e8": stg - fl_gross, "partial_exit_legs": [{"trade_id": r["trade_id"], "symbol": r["symbol"], "orig_qty_e8": r["orig_qty_e8"], "flushed_rem_qty_e8": r["flushed_rem_qty_e8"]} for r in leg_rows if r["had_prior_partial_exit"]]},
        "e2_l5_slippage": {"sum_e2_slip_e8": sum_slp, "sum_e2_slip_usd": usd_e8(sum_slp), "max_l5_ratio": _r(max_r, 5), "nominal_full_qty_e2_slip_e8": sum_nslp, "nominal_full_qty_e2_slip_usd": usd_e8(sum_nslp)},
        "counterfactual_hold_to_165h": {"flush_e1_e8": sum_fe1, "flush_e1_usd": usd_e8(sum_fe1), "flush_e2_e8": sum_fe2, "flush_e2_usd": usd_e8(sum_fe2), "cf_hold_e1_e8": sum_ce1, "cf_hold_e1_usd": usd_e8(sum_ce1), "cf_hold_e2_e8": sum_ce2, "cf_hold_e2_usd": usd_e8(sum_ce2), "delta_value_created_e1_e8": d_e1, "delta_value_created_e1_usd": usd_e8(d_e1), "delta_value_created_e2_e8": d_e2, "delta_value_created_e2_usd": usd_e8(d_e2), "outcome_counts": oc_cnt, "verdict": "CREATED_VALUE_AT_165H" if d_e2 > 0 else "DESTROYED_VALUE_AT_165H"},
        "legs": leg_rows,
    }


def _block2_cycles_289_292(all_cf_events: list[dict[str, Any]], m4_trades: list[dict[str, Any]], m4_events: list[dict[str, Any]], ls: dict[str, Any], bars_by_sym: dict[str, Any], ts_idx: dict[str, list[int]]) -> dict[str, Any]:
    ordered = sorted(all_cf_events, key=lambda e: (int(e["ts_ns"]), str(e["arm"]), str(e["tier"])))
    m4_indexed = [(idx, e) for idx, e in enumerate(ordered, 1) if str(e.get("arm")) == "M4FortressV3"]
    if len(m4_indexed) != 4: raise ValueError(f"Expected 4 M4FortressV3 cycle_flush events, found {len(m4_indexed)}")
    cycles = [_audit_one_cycle(cf, g_idx, m4_trades, m4_events, ls, bars_by_sym, ts_idx) for g_idx, cf in m4_indexed]
    g_nums = [c["event_id"]["global_cycle_num"] for c in cycles]
    tot_debt, tot_red = sum(c["satoshi_receipt_e8"]["debt_paid_e8"] for c in cycles), sum(c["satoshi_receipt_e8"]["actual_red_cost_e8"] for c in cycles)
    tot_slp, tot_nslp = sum(c["e2_l5_slippage"]["sum_e2_slip_e8"] for c in cycles), sum(c["e2_l5_slippage"]["nominal_full_qty_e2_slip_e8"] for c in cycles)
    tot_fe1, tot_fe2 = sum(c["counterfactual_hold_to_165h"]["flush_e1_e8"] for c in cycles), sum(c["counterfactual_hold_to_165h"]["flush_e2_e8"] for c in cycles)
    tot_ce1, tot_ce2 = sum(c["counterfactual_hold_to_165h"]["cf_hold_e1_e8"] for c in cycles), sum(c["counterfactual_hold_to_165h"]["cf_hold_e2_e8"] for c in cycles)
    tot_d1, tot_d2, created_n = tot_fe1 - tot_ce1, tot_fe2 - tot_ce2, sum(1 for c in cycles if c["counterfactual_hold_to_165h"]["verdict"] == "CREATED_VALUE_AT_165H")
    return {
        "epistemic_tags": ["[EMPIRICAL_REAL_165H]", "[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]"],
        "global_cycle_numbers": g_nums, "cycles": cycles,
        "aggregate_4_cycles": {
            "cycles_count": len(cycles), "global_cycle_numbers": g_nums, "total_vault_cycle_flushes": len(ordered),
            "all_rc01_err_e8": max(c["conservation_rc01"]["rc01_err_e8"] for c in cycles),
            "total_reds_closed": sum(c["event_id"]["reds_closed"] for c in cycles), "total_babies_spared": sum(c["event_id"]["babies_spared"] for c in cycles),
            "debt_paid_e8": tot_debt, "debt_paid_usd": usd_e8(tot_debt), "actual_red_cost_e8": tot_red, "actual_red_cost_usd": usd_e8(tot_red),
            "e2_slip_e8": tot_slp, "e2_slip_usd": usd_e8(tot_slp), "nominal_full_qty_e2_slip_usd": usd_e8(tot_nslp),
            "max_l5_ratio": max(c["e2_l5_slippage"]["max_l5_ratio"] for c in cycles),
            "flush_e1_usd": usd_e8(tot_fe1), "flush_e2_usd": usd_e8(tot_fe2), "cf_hold_e1_usd": usd_e8(tot_ce1), "cf_hold_e2_usd": usd_e8(tot_ce2),
            "delta_value_created_e1_e8": tot_d1, "delta_value_created_e1_usd": usd_e8(tot_d1),
            "delta_value_created_e2_e8": tot_d2, "delta_value_created_e2_usd": usd_e8(tot_d2),
            "created_count": created_n, "destroyed_count": len(cycles) - created_n,
            "outcome_counts": {k: sum(c["counterfactual_hold_to_165h"]["outcome_counts"][k] for c in cycles) for k in ("HIT_LIQ", "HIT_TP", "OPEN_EOF_MTM")},
            "overall_verdict": "CREATED_VALUE_AT_165H" if tot_d2 > 0 else "DESTROYED_VALUE_AT_165H",
        },
    }


def _duel_entry(a: dict[str, Any], fs: dict[str, Any]) -> dict[str, Any]:
    b, ls = a.get("boot") or {}, a.get("loso") or {}
    return {"delta_e2_usd": a.get("delta_e2_usd"), "t_nw6": a.get("t_nw6"), "t_nw12": a.get("t_nw12"), "t_andrews": a.get("t_andrews"), "ci95_lo_usd": b.get("ci95_lo"), "ci95_hi_usd": b.get("ci95_hi"), "p_gt_zero": b.get("p_gt_zero"), "passes_t_crit_any": a.get("passes_t_crit_any"), "loso_worst_sym": ls.get("loso_worst_symbol"), "loso_worst_usd": ls.get("loso_worst_delta_usd"), "v2_vl_surv_liq_usd": (fs.get("V2_NOCYCLE__OPT1_STATIC_HWM_OPW") or {}).get("vl_surviving_after_liq_usd"), "ref_vl_surv_liq_usd": (fs.get("REF_PURE__OPT1_STATIC_HWM_OPW") or {}).get("vl_surviving_after_liq_usd")}


def _opt1_duels(d: dict[str, Any]) -> dict[str, Any]:
    duel, univs = ((d.get("bootstrap_inference") or {}).get("strategy_duels") or {}).get("V2_NOCYCLE_vs_REF_PURE") or {}, (d.get("e2_and_clean_universes") or {}).get("universes") or {}
    full_bfs = (univs.get("Full") or {}).get("by_family_scale") or {}
    return {
        "universes": {u: _duel_entry((duel.get(u) or {}).get("ALL") or {}, (((univs.get(u) or {}).get("by_family_scale") or {}).get("ALL") or {}).get("All") or {}) for u in ("Full", "Ex-STRK", "Ex-THIN")},
        "by_family_full": {f: _duel_entry((duel.get("Full") or {}).get(f) or {}, (full_bfs.get(f) or {}).get("All") or {}) for f in ("M3", "M5", "M4")},
    }


def _opt1_rules(d: dict[str, Any]) -> dict[str, Any]:
    fs = ((((d.get("e2_and_clean_universes") or {}).get("universes") or {}).get("Full") or {}).get("by_family_scale") or {}).get("ALL", {}).get("All", {})
    ovf, mvo = (d.get("bootstrap_inference") or {}).get("opt1_vs_flat_inference") or {}, (d.get("bootstrap_inference") or {}).get("hwm_mtm_vs_opw_inference") or {}
    return {
        "decap_below_w0_total": sum(int(v.get("decap_deposits_below_w0") or 0) for v in fs.values()),
        **{base: {**{lbl: {"vl_usd": (fs.get(f"{base}__{vk}") or {}).get("vault_locked_usd"), "vl_surv_usd": (fs.get(f"{base}__{vk}") or {}).get("vl_surviving_after_liq_usd"), "min_eff_eq_pct": (fs.get(f"{base}__{vk}") or {}).get("min_effective_equity_pct_w0"), "decap_below_w0": int((fs.get(f"{base}__{vk}") or {}).get("decap_deposits_below_w0") or 0)} for lbl, vk in OPT1_RULES}, "t_nw6_opt1_vs_flat_vl": (((ovf.get(base) or {}).get("VL") or {}).get("Full") or {}).get("ALL", {}).get("t_nw6"), "t_nw6_mtm_vs_opw_vl": (((mvo.get(base) or {}).get("VL") or {}).get("Full") or {}).get("ALL", {}).get("t_nw6"), "t_nw6_mtm_vs_opw_meff": (((mvo.get(base) or {}).get("min_EffEq_pct") or {}).get("Full") or {}).get("ALL", {}).get("t_nw6")} for base in ("V2_NOCYCLE", "REF_PURE")},
    }


def _m3m5_snap(d: dict[str, Any]) -> dict[str, Any]:
    st, iso = d.get("stats") or {}, (d.get("prune_and_iso") or {}).get("isolated_liquidation_real_115h") or {}
    n10, zs, ss = iso.get("near10_census") or {}, iso.get("real_115h_zero_sacrifice") or {}, st.get("summary") or {}
    scar = (st.get("bd_candidates") or {}).get("CTRL_SCAR_MINUS2BP") or {}
    sa, sdp = scar.get("M3M5_ALL") or {}, scar.get("dedup_physical") or {}
    return {
        "bd_rules_m3m5_all": {r: {k: ((st.get("bd_candidates") or {}).get(r) or {}).get("M3M5_ALL", {}).get(k) for k in ("delta_base_usd", "t_nw6", "t_nw12", "t_andrews")} for r in BD_RULES},
        "ctrl_scar_dedup_physical": {k: sdp.get(k) for k in ("delta_base_usd", "t_nw6", "t_nw12", "t_andrews", "stage1_verdict")},
        "ctrl_scar_m3m5_vs_dedup_note": f"M3M5_ALL={sa.get('delta_base_usd')} (t6={sa.get('t_nw6')}, {sa.get('stage1_verdict')}) vs dedup_physical={sdp.get('delta_base_usd')} (t6={sdp.get('t_nw6')}, {sdp.get('stage1_verdict')}).",
        "prune_e2_off_minus_on": {c: {v: {k: ((st.get("prune_candidates") or {}).get(c) or {}).get(v, {}).get(k) for k in ("delta_usd", "t_nw6", "t_nw12", "t_andrews")} for v in ("M3_ALL", "M5_ALL", "M3M5_ALL")} for c in ("L2A_OFF_vs_ON_E2", "L2B_OFF_vs_ON_E2")},
        "scar_lock_verified": bool(ss.get("scar_lock_verified")), "near10_total": int(n10.get("near_liq_10pct_total") or 0),
        "near10_m3": int(n10.get("m3_count") or 0), "near10_m5": int(n10.get("m5_count") or 0),
        "liqs_total": int(iso.get("liqs_total") or 0), "n_eff_liq": int(iso.get("n_eff_liq") or 0),
        "tp_sac_pct": float(((zs.get("circuit_breaker") or {}).get("tp_sac_pct")) or 0.0),
        "max_abs_t_nw6": ss.get("max_abs_t_nw6"), "any_passes_t_crit": bool(ss.get("any_passes_t_crit_344")),
    }


def _block3_frozen_evolution(v15_165: dict[str, Any], opt1_165: dict[str, Any], m3m5_165: dict[str, Any], opt1_112: dict[str, Any] | None, opt1_137: dict[str, Any] | None, m3m5_115: dict[str, Any] | None, m3m5_137: dict[str, Any] | None, ls: dict[str, Any], all_trades: list[dict[str, Any]]) -> dict[str, Any]:
    vsa, oev, mlm = v15_165.get("snapshot_audit") or {}, opt1_165.get("epistemic_verdict") or {}, m3m5_165.get("ledger_meta") or {}
    mv = vsa.get("manual_v15_parity_1to1") or {}
    m5_p = (mv.get("by_portfolio") or {}).get("M5Manual|Tier2000") or {}
    m5_sn = next((s for s in (ls.get("snapshots") or ()) if s.get("arm") == "M5Manual" and s.get("tier") == "Tier2000"), {})
    m5_jc = sum(1 for t in all_trades if t.get("arm") == "M5Manual" and t.get("tier") == "Tier2000")
    d165, r165, m165 = _opt1_duels(opt1_165), _opt1_rules(opt1_165), _m3m5_snap(m3m5_165)
    d137, r137, m137 = (_opt1_duels(opt1_137) if opt1_137 else None), (_opt1_rules(opt1_137) if opt1_137 else None), (_m3m5_snap(m3m5_137) if m3m5_137 else None)
    d112, r112, m115 = (_opt1_duels(opt1_112) if opt1_112 else None), (_opt1_rules(opt1_112) if opt1_112 else None), (_m3m5_snap(m3m5_115) if m3m5_115 else None)
    _ds = lambda da, db: {"universes": {u: {"delta_e2_shift_usd": _r(db["universes"][u]["delta_e2_usd"] - da["universes"][u]["delta_e2_usd"], 4), "t_nw6_shift": _r(db["universes"][u]["t_nw6"] - da["universes"][u]["t_nw6"], 4)} for u in ("Full", "Ex-STRK", "Ex-THIN")}, "by_family_full": {f: {"delta_e2_shift_usd": _r(db["by_family_full"][f]["delta_e2_usd"] - da["by_family_full"][f]["delta_e2_usd"], 4), "t_nw6_shift": _r(db["by_family_full"][f]["t_nw6"] - da["by_family_full"][f]["t_nw6"], 4)} for f in ("M3", "M5", "M4")}}
    _rs = lambda ra, rb: {b: {rk: {"vl_shift_usd": _r(rb[b][rk]["vl_usd"] - ra[b][rk]["vl_usd"], 4), "vl_surv_shift_usd": _r(rb[b][rk]["vl_surv_usd"] - ra[b][rk]["vl_surv_usd"], 4), "min_eff_eq_shift_pp": _r(rb[b][rk]["min_eff_eq_pct"] - ra[b][rk]["min_eff_eq_pct"], 4)} for rk, _ in OPT1_RULES} for b in ("V2_NOCYCLE", "REF_PURE")}
    _ms = lambda ma, mb: {"near10_delta": mb["near10_total"] - ma["near10_total"], "l2a_m5_e2_shift_usd": _r(mb["prune_e2_off_minus_on"]["L2A_OFF_vs_ON_E2"]["M5_ALL"]["delta_usd"] - ma["prune_e2_off_minus_on"]["L2A_OFF_vs_ON_E2"]["M5_ALL"]["delta_usd"], 4), "l2b_m3m5_e2_shift_usd": _r(mb["prune_e2_off_minus_on"]["L2B_OFF_vs_ON_E2"]["M3M5_ALL"]["delta_usd"] - ma["prune_e2_off_minus_on"]["L2B_OFF_vs_ON_E2"]["M3M5_ALL"]["delta_usd"], 4), "bd_combo_shift_usd": _r(mb["bd_rules_m3m5_all"]["BD_COMBO_123"]["delta_base_usd"] - ma["bd_rules_m3m5_all"]["BD_COMBO_123"]["delta_base_usd"], 4), "ctrl_scar_m3m5_shift_usd": _r(mb["bd_rules_m3m5_all"]["CTRL_SCAR_MINUS2BP"]["delta_base_usd"] - ma["bd_rules_m3m5_all"]["CTRL_SCAR_MINUS2BP"]["delta_base_usd"], 4)}
    return {
        "epistemic_tags": ["[EXACT_REACCOUNTING_E8]", "[INFERENCE]"],
        "parity_checks": {
            "v15_drift_e8": max(int(vsa.get("global_max_abs_drift_e8") or 0), int((v15_165.get("simulations_e8") or {}).get("global_max_abs_drift_e8") or 0)),
            "v15_manual_max_abs_diff_e8": int(mv.get("max_abs_diff_e8") or 0),
            "v15_manual_reserve_12_of_12_exact_zero": all(int(v.get("diff_e8") or 0) == 0 for v in (mv.get("by_portfolio") or {}).values()) and len(mv.get("by_portfolio") or {}) == 12,
            "v15_manual_all_12_exact_zero_diff": bool(mv.get("all_12_exact_zero_diff")),
            "v15_manual_win_mod5_race_note": f"12/12 manual_reserve_e8 diffs are exact 0 E8 (max_abs_diff_e8=0); all_12_exact_zero_diff=False solely from M5Manual|Tier2000 rust_win_mod5={m5_p.get('rust_win_mod5')} vs sim_win_mod5={m5_p.get('sim_win_mod5')} caused by 1-trade live-snapshot race (snap={m5_sn.get('trades_closed')} vs jsonl={m5_jc}).",
            "opt1_drift_zero": bool(oev.get("all_drift_zero")), "opt1_parity_60_exact_zero": bool(oev.get("parity_60_exact_zero")),
            "opt1_all_e0_ge_e1_ge_e2": bool(oev.get("all_e0_ge_e1_ge_e2")),
            "m3m5_drift_e8": int(mlm.get("global_max_abs_drift_e8") or 0), "m3m5_m4_excluded": int(mlm.get("m4_rows_excluded_assertion") or 0), "t_crit_v4": T_CRIT_V4,
        },
        "v2_nocycle_vs_ref_pure_e2": {"at_112h": d112, "at_137h": d137, "at_165h": d165, "delta_112h_to_165h": (_ds(d112, d165) if d112 else None), "delta_137h_to_165h": (_ds(d137, d165) if d137 else None)},
        "opt1_hwm_opw_vs_mtm_vs_flat15": {"at_112h": r112, "at_137h": r137, "at_165h": r165, "delta_112h_to_165h": (_rs(r112, r165) if r112 else None), "delta_137h_to_165h": (_rs(r137, r165) if r137 else None)},
        "m3m5_defenses_evolution": {"at_115h": m115, "at_137h": m137, "at_165h": m165, "key_shifts_115h_to_165h": (_ms(m115, m165) if m115 else None), "key_shifts_137h_to_165h": (_ms(m137, m165) if m137 else None)},
    }


def run_mod_wave59_cyc292_leaders(vault_dir: Path, v15_165h_json: Path, opt1_165h_json: Path, m3m5_165h_json: Path, *, vault_137h_ls: Path | None = None, opt1_112h_json: Path | None = None, opt1_137h_json: Path | None = None, m3m5_115h_json: Path | None = None, m3m5_137h_json: Path | None = None) -> dict[str, Any]:
    """Run Wave 1 Agent 2 forensic audit: 59 liqs & DROP_M4, M4F3 cycles #289-#292 RC01, frozen runners."""
    vdir = Path(vault_dir)
    ls = json.loads((vdir / "latest_state.json").read_text(encoding="utf-8"))
    ts137_ns = int(json.loads(Path(vault_137h_ls).read_text(encoding="utf-8"))["ts_ns"]) if (vault_137h_ls and Path(vault_137h_ls).is_file()) else TS137_DEFAULT_NS
    bars_by_sym, ts_idx, trunc_tot, cmid_tot = _load_market_index(vdir / "market_1m.jsonl")
    all_trades, liq_events, all_cf_events, m4_fort_tr, m4_fort_ev = [], [], [], [], []
    max_drift, arm_dirs, ev_scanned = abs(int(ls.get("global_max_abs_drift_e8") or 0)), sorted(p for p in vdir.iterdir() if p.is_dir()), 0
    for ad in arm_dirs:
        trs, t1, c1 = _read_jsonl_tolerant(ad / "trades.jsonl")
        evs, t2, c2 = _read_jsonl_tolerant(ad / "events.jsonl")
        trunc_tot += t1 + t2; cmid_tot += c1 + c2; ev_scanned += len(evs); all_trades.extend(trs)
        for tr in trs: max_drift = max(max_drift, abs(int(tr["gross_e8"]) - int(tr["fee_in_e8"]) - int(tr["fee_out_e8"]) - int(tr["funding_e8"]) - int(tr["net_e8"])), abs(int(tr.get("drift_e8") or 0)))
        for ev in evs:
            et = ev.get("event_type")
            if et == "liquidation": liq_events.append(ev)
            elif et == "cycle_flush": all_cf_events.append(ev)
        if ad.name == "M4_FortressV3": m4_fort_tr, m4_fort_ev = trs, evs
    if cmid_tot != 0: raise ValueError(f"Non-zero corrupt_mid_lines detected: {cmid_tot}")
    if max_drift != 0: raise ValueError(f"Non-zero max_abs_drift_e8 detected: {max_drift}")
    load_j = lambda p: json.loads(Path(p).read_text(encoding="utf-8")) if (p and Path(p).is_file()) else None
    v15_165, opt1_165, m3m5_165 = load_j(v15_165h_json), load_j(opt1_165h_json), load_j(m3m5_165h_json)
    io_meta = {"truncated_tail_lines": trunc_tot, "corrupt_mid_lines": cmid_tot, "max_abs_drift_e8": max_drift, "arms_scanned": len(arm_dirs), "trades_scanned": len(all_trades), "events_scanned": ev_scanned}
    return sanitize_json({
        "module": "mod_wave59_cyc292_leaders", "epistemic_tags": ["[EMPIRICAL_REAL_165H]", "[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]", "[INFERENCE]"], "io_audit": io_meta,
        "liquidations_59_and_drop_m4": _block1_liqs_drop_m4(all_trades, liq_events, ls, bars_by_sym, ts_idx, ts137_ns, opt1_165, io_meta),
        "m4f3_cycles_289_to_292_rc01": _block2_cycles_289_292(all_cf_events, m4_fort_tr, m4_fort_ev, ls, bars_by_sym, ts_idx),
        "frozen_runners_112h_137h_165h_evolution": _block3_frozen_evolution(v15_165, opt1_165, m3m5_165, load_j(opt1_112h_json), load_j(opt1_137h_json), load_j(m3m5_115h_json), load_j(m3m5_137h_json), ls, all_trades),
    })
