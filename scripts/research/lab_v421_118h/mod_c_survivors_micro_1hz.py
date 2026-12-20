"""Mod C: Manski MAE ladder, Survivors vs Casualties duel, 1Hz blackbox & Open Tail."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
import math
from typing import Any

from . import (ARMS_11, CYCLE_FORTRESS_ARMS, CYCLE_V1_ARMS, CYCLE_V2_ARMS, DEDUP_EX_V2_ARMS,
               F3_ARMS, M3_ARMS, REF_ARMS, SCALE_E8, TIERS_4, TRACK_B_SPLIT_PULSE)

MAE_LEVELS, BE_VOLCAP_PROB = (200, 500, 945, 1500), 0.4786
SPOTLIGHT_SYMS = ("LINKUSDT", "AAVEUSDT", "NEARUSDT", "SOLUSDT", "DOTUSDT")
KIN_VARS = (
    "delta_mid_60s_bps", "delta_mid_10s_bps", "accel_last15_minus_first15_bps", "basis_mark_minus_mid_bps",
    "basis_raw_mark_minus_mid_bps", "spread_expansion_ratio", "book_imbalance_log_l1",
    "book_imbalance_adverse_log_l1", "consec_adverse_tick_ratio", "max_consec_adverse_run_ratio",
)


def _fin(val: Any) -> float | None:
    return float(val) if (val is not None and not isinstance(val, bool) and math.isfinite(float(val))) else None


def _auroc_ties(pos: list[float], neg: list[float]) -> float | None:
    """Tie-aware Mann-Whitney U AUROC (pos=1 vs neg=0)."""
    pc = [f for x in pos if (f := _fin(x)) is not None]
    nc = sorted(f for x in neg if (f := _fin(x)) is not None)
    if not pc or not nc:
        return None
    u2 = sum(2 * bisect_left(nc, p) + (bisect_right(nc, p) - bisect_left(nc, p)) for p in pc)
    return u2 / (2.0 * len(pc) * len(nc))


def _quantiles(vals: list[float]) -> dict[str, Any]:
    """Return {n, p25, p50, p75} guarding empty and non-finite inputs."""
    xs = sorted(f for v in vals if (f := _fin(v)) is not None)
    n = len(xs)
    if n == 0:
        return {"n": 0, "p25": None, "p50": None, "p75": None}

    def _pct(q: float) -> float:
        pos = q * (n - 1)
        lo, hi = math.floor(pos), math.ceil(pos)
        return xs[lo] if lo == hi else xs[lo] * (1.0 - (pos - lo)) + xs[hi] * (pos - lo)

    return {"n": n, "p25": _pct(0.25), "p50": _pct(0.50), "p75": _pct(0.75)}


def _stability(h1: float | None, h2: float | None) -> str:
    if h1 is None or h2 is None or h1 == 0.5 or h2 == 0.5:
        return "INSUFFICIENT_DATA"
    return "STABLE_POS" if (h1 > 0.5 and h2 > 0.5) else ("STABLE_NEG" if (h1 < 0.5 and h2 < 0.5) else "SIGN_FLIP")


def _crossed_mae(rec: dict, lvl: int) -> bool:
    mae = _fin(rec.get("mae_bps"))
    return (mae is not None and mae >= float(lvl)) or (rec.get(f"sec_to_mae_{lvl}_bp") is not None)


def _all_open_positions(snap: dict) -> list[dict]:
    ports = snap.get("portfolios") or {}
    return [o for arm in ARMS_11 for tier in TIERS_4 if (p := ports.get((arm, tier))) for o in (p.get("open_positions") or [])]


def _compute_mae_ladder(trades: list[dict], open_pos: list[dict]) -> tuple[dict, dict, int]:
    """Compute Manski censored MAE ladder bounds and H43-03 BE check."""
    cohorts = {"F3": set(F3_ARMS), "Cycle_Fortress": set(CYCLE_FORTRESS_ARMS)}
    ladder, h43_03 = {}, {}
    for cname, arms in cohorts.items():
        ladder[cname] = {}
        for scope in ("global", "ex_eden"):
            c_tr = [t for t in trades if t["arm"] in arms and (scope == "global" or t["symbol"] != "EDENUSDT")]
            c_op = [o for o in open_pos if o["arm"] in arms and (scope == "global" or o["symbol"] != "EDENUSDT")]
            ladder[cname][scope] = {}
            for lvl in MAE_LEVELS:
                cl = [t for t in c_tr if _crossed_mae(t, lvl)]
                op = [o for o in c_op if _crossed_mae(o, lvl)]
                liqs = [t for t in cl if t.get("exit_reason") == "IsolatedLiquidation"]
                tp_cnt = sum(1 for t in cl if t.get("exit_reason") == "TakeProfitSv")
                liq_cnt, open_cnt, closed_cross = len(liqs), len(op), len(cl)
                crossings = closed_cross + open_cnt
                lo = (liq_cnt / crossings) if crossings > 0 else 0.0
                hi = ((liq_cnt + open_cnt) / crossings) if crossings > 0 else 0.0
                mk = f"sec_to_mae_{lvl}_bp"
                t2liq = [
                    (max(0.0, hs - sec) / 60.0) if (sec := _fin(t.get(mk))) is not None else (hs / 60.0)
                    for t in liqs if (hs := _fin(t.get("hold_s"))) is not None
                ]
                tlvl = [(float(t["hold_s"]) - float(t[mk])) / 60.0
                        for t in liqs if _fin(t.get("hold_s")) is not None and _fin(t.get(mk)) is not None]
                liq_net_e8 = sum(int(t["net_pnl_e8"]) for t in liqs)
                ladder[cname][scope][str(lvl)] = {
                    "level_bps": lvl, "crossings": crossings, "closed_cross": closed_cross, "open_cnt": open_cnt,
                    "liq_cnt": liq_cnt, "tp_cnt": tp_cnt, "other_closed_cnt": closed_cross - liq_cnt - tp_cnt,
                    "manski_lo": lo, "manski_hi": hi, "t2liq_p50_m": _quantiles(t2liq)["p50"],
                    "t_lvl_to_liq_p50_m": _quantiles(tlvl)["p50"], "liq_net_e8": liq_net_e8, "liq_loss_e8": -liq_net_e8,
                }
                if lvl in (500, 945):
                    st = ("INSUFFICIENT_DATA" if crossings == 0 else ("RESOLVED_ABOVE_BE" if lo > BE_VOLCAP_PROB
                          else ("RESOLVED_BELOW_BE" if hi < BE_VOLCAP_PROB else "CENSORED_STRADDLES_BE")))
                    h43_03[f"{cname}_{lvl}_{scope}"] = {
                        "be_pct": 47.86, "be_prob": BE_VOLCAP_PROB, "manski_lo": lo, "manski_hi": hi,
                        "crossings": crossings, "liq_cnt": liq_cnt, "open_cnt": open_cnt, "status": st,
                    }
    f3_ed = sum(int(t["net_pnl_e8"]) for t in trades if t["arm"] in cohorts["F3"] and t["symbol"] == "EDENUSDT"
                and t.get("exit_reason") == "IsolatedLiquidation" and _crossed_mae(t, 945))
    drift = abs(ladder["F3"]["global"]["945"]["liq_net_e8"] - (ladder["F3"]["ex_eden"]["945"]["liq_net_e8"] + f3_ed))
    return ladder, h43_03, drift


def _duel_feature_map(t: dict) -> dict[str, float | None]:
    s500, s945, hs = _fin(t.get("sec_to_mae_500_bp")), _fin(t.get("sec_to_mae_945_bp")), _fin(t.get("hold_s"))
    return {
        "sec_to_mae_200_bp": _fin(t.get("sec_to_mae_200_bp")), "sec_to_mae_500_bp": s500, "sec_to_mae_945_bp": s945,
        "accel_500_to_945_s": (s945 - s500) if (s500 is not None and s945 is not None) else None,
        "best_recovery_after_500bp_bps": _fin(t.get("best_recovery_after_500bp_bps")),
        "upnl_at_30m_bps": _fin(t.get("upnl_at_30m_bps")), "mfe_bps": _fin(t.get("mfe_bps")),
        "funding_cuts_count": _fin(t.get("funding_cuts_count")), "hold_h": (hs / 3600.0) if hs is not None else None,
    }


def _compare_groups(surv_rows: list[dict], liq_rows: list[dict], half_p: int, var_names: tuple[str, ...]) -> dict[str, Any]:
    feats: dict[str, Any] = {}
    h1_s, h2_s = [r for r in surv_rows if r["pulse"] <= half_p], [r for r in surv_rows if r["pulse"] > half_p]
    h1_l, h2_l = [r for r in liq_rows if r["pulse"] <= half_p], [r for r in liq_rows if r["pulse"] > half_p]
    for vn in var_names:
        sv = [v for r in surv_rows if (v := r["vals"].get(vn)) is not None]
        lv = [v for r in liq_rows if (v := r["vals"].get(vn)) is not None]
        au_1 = _auroc_ties([v for r in h1_l if (v := r["vals"].get(vn)) is not None], [v for r in h1_s if (v := r["vals"].get(vn)) is not None])
        au_2 = _auroc_ties([v for r in h2_l if (v := r["vals"].get(vn)) is not None], [v for r in h2_s if (v := r["vals"].get(vn)) is not None])
        feats[vn] = {
            "surv": _quantiles(sv), "liq": _quantiles(lv), "auroc_liq_gt_tp": _auroc_ties(lv, sv),
            "auroc_h1": au_1, "auroc_h2": au_2, "stability": _stability(au_1, au_2),
        }
    return {
        "n_surv": len(surv_rows), "n_liq": len(liq_rows), "h1_n_surv": len(h1_s), "h1_n_liq": len(h1_l),
        "h2_n_surv": len(h2_s), "h2_n_liq": len(h2_l), "split_pulse": half_p, "features": feats,
    }


def _compute_duel(trades: list[dict], half_p: int) -> dict[str, Any]:
    """Compare TakeProfitSv survivors vs IsolatedLiquidation casualties at 945/1500 bps."""
    var_names = tuple(_duel_feature_map({}).keys())
    cohorts, out = {"dedup_ex_v2": set(DEDUP_EX_V2_ARMS), "F3": set(F3_ARMS)}, {}
    for zname, lvl in (("mae_ge_945", 945), ("mae_ge_1500", 1500)):
        out[zname] = {}
        for cname, arms in cohorts.items():
            out[zname][cname] = {}
            for scope in ("global", "ex_eden"):
                sub = [t for t in trades if t["arm"] in arms and _crossed_mae(t, lvl) and (scope == "global" or t["symbol"] != "EDENUSDT")]
                surv = [{"pulse": int(t["close_pulse"]), "vals": _duel_feature_map(t)} for t in sub if t.get("exit_reason") == "TakeProfitSv"]
                liqs = [{"pulse": int(t["close_pulse"]), "vals": _duel_feature_map(t)} for t in sub if t.get("exit_reason") == "IsolatedLiquidation"]
                out[zname][cname][scope] = _compare_groups(surv, liqs, half_p, var_names)
    return out


def _bb_features(bb: dict) -> tuple[dict[str, float | None], int]:
    """Extract causal 60s 1Hz micro-kinematics strictly <= trigger_ts_ns."""
    trig_ts, side = int(bb["trigger_ts_ns"]), bb["side"]
    adv_sign, pos_sign = (1.0 if side == "Short" else -1.0), (1.0 if side == "Long" else -1.0)
    rows, dropped = [], 0
    for s in bb.get("samples") or []:
        ts = int(s["ts_ns"] if isinstance(s, dict) else s[0])
        if ts > trig_ts:
            dropped += 1
            continue
        vals = (s["mid_e8"], s["mark_e8"], s["bid_e8"], s["ask_e8"], s["bid_l1_e8"], s["ask_l1_e8"]) if isinstance(s, dict) else s[1:7]
        rows.append((ts, *(float(v) / SCALE_E8 for v in vals)))
    rows.sort(key=lambda r: r[0])
    n = len(rows)
    if n < 2:
        return {k: None for k in KIN_VARS}, dropped
    _, mids, marks, bids, asks, bl1s, al1s = (list(c) for c in zip(*rows))
    i10, if15, il15 = max(0, n - 11), min(n - 1, 15), max(0, n - 16)
    d60 = adv_sign * (mids[-1] - mids[0]) / mids[0] * 10000.0 if mids[0] > 0 else None
    d10 = adv_sign * (mids[-1] - mids[i10]) / mids[i10] * 10000.0 if mids[i10] > 0 else None
    f15 = adv_sign * (mids[if15] - mids[0]) / mids[0] * 10000.0 if mids[0] > 0 else None
    l15 = adv_sign * (mids[-1] - mids[il15]) / mids[il15] * 10000.0 if mids[il15] > 0 else None
    basis_raw = (marks[-1] - mids[-1]) / mids[-1] * 10000.0 if mids[-1] > 0 else None
    sp_f = [asks[i] - bids[i] for i in range(min(10, n)) if asks[i] >= bids[i] and bids[i] > 0]
    sp_l = [asks[i] - bids[i] for i in range(max(0, n - 10), n) if asks[i] >= bids[i] and bids[i] > 0]
    sp_ratio = ((sum(sp_l) / len(sp_l)) / max(1e-12, sum(sp_f) / len(sp_f))) if (sp_f and sp_l and sum(sp_f) > 0) else None
    imb_raw = [math.log(bl1s[i] / al1s[i]) for i in range(max(0, n - 10), n) if bl1s[i] > 0 and al1s[i] > 0]
    imb_adv = [pos_sign * math.log(al1s[i] / bl1s[i]) for i in range(max(0, n - 10), n) if bl1s[i] > 0 and al1s[i] > 0]
    adv_steps, cur_run, max_run = 0, 0, 0
    for i in range(n - 1):
        if (mids[i + 1] > mids[i]) if side == "Short" else (mids[i + 1] < mids[i]):
            adv_steps, cur_run, max_run = adv_steps + 1, cur_run + 1, max(max_run, cur_run + 1)
        else:
            cur_run = 0
    return {
        "delta_mid_60s_bps": d60, "delta_mid_10s_bps": d10,
        "accel_last15_minus_first15_bps": (l15 - f15) if (l15 is not None and f15 is not None) else None,
        "basis_mark_minus_mid_bps": (adv_sign * basis_raw) if basis_raw is not None else None,
        "basis_raw_mark_minus_mid_bps": basis_raw, "spread_expansion_ratio": sp_ratio,
        "book_imbalance_log_l1": (sum(imb_raw) / len(imb_raw)) if imb_raw else None,
        "book_imbalance_adverse_log_l1": (sum(imb_adv) / len(imb_adv)) if imb_adv else None,
        "consec_adverse_tick_ratio": adv_steps / (n - 1), "max_consec_adverse_run_ratio": max_run / (n - 1)}, dropped


def _norm_trig(trig: str | None) -> str:
    s = str(trig or "").strip().lower().replace("-", "_")
    return "near_liq_10pct" if ("near" in s and "liq" in s) else ("isolated_liquidation" if ("isolat" in s and "liq" in s) else s)


def _trade_outcome(reason: str | None) -> str:
    return "LED_TO_LIQ" if reason == "IsolatedLiquidation" else ("SURVIVED_TP" if reason == "TakeProfitSv" else "OTHER_CLOSED")


def _match_blackboxes(bbs: list[dict], trades: list[dict], open_pos: list[dict]) -> tuple[list[dict], int]:
    cl_by_id = {(t["arm"], t["tier"], t["pos_id"]): t for t in trades if t.get("pos_id")}
    op_by_id = {(o["arm"], o["tier"], o["pos_id"]): o for o in open_pos if o.get("pos_id")}
    cl_by_k, op_by_k, matched, unmatched = {}, {}, [], 0
    for t in trades:
        cl_by_k.setdefault((t["arm"], t["tier"], t["symbol"], t["side"]), []).append(t)
    for o in open_pos:
        op_by_k.setdefault((o["arm"], o["tier"], o["symbol"], o["side"]), []).append(o)
    for bb in bbs:
        arm, tier, sym, side = bb["arm"], bb["tier"], bb["symbol"], bb["side"]
        pid, trig_ts, outcome = bb.get("pos_id"), int(bb["trigger_ts_ns"]), "UNMATCHED"
        if pid and (arm, tier, pid) in cl_by_id:
            outcome = _trade_outcome(cl_by_id[(arm, tier, pid)].get("exit_reason"))
        elif pid and (arm, tier, pid) in op_by_id:
            outcome = "STILL_OPEN"
        elif cands := [t for t in cl_by_k.get((arm, tier, sym, side), []) if int(t["entry_ts_ns"]) <= trig_ts <= int(t["close_ts_ns"])]:
            best = min(cands, key=lambda t: (abs(int(t["close_ts_ns"]) - trig_ts), str(t.get("pos_id", ""))))
            outcome = _trade_outcome(best.get("exit_reason"))
        elif [o for o in op_by_k.get((arm, tier, sym, side), []) if int(o["entry_ts_ns"]) <= trig_ts]:
            outcome = "STILL_OPEN"
        else:
            unmatched += 1
        feats, drop_s = _bb_features(bb)
        matched.append({"trigger": _norm_trig(bb.get("trigger")), "pulse": int(bb["pulse"]), "symbol": sym, "is_eden": sym == "EDENUSDT",
                        "outcome": outcome, "vals": feats, "future_dropped": int(bb.get("future_dropped", 0)) + drop_s})
    return matched, unmatched


def _outcome_counts(rows: list[dict]) -> dict[str, int]:
    return {k: sum(1 for r in rows if r["outcome"] == k) for k in ("LED_TO_LIQ", "SURVIVED_TP", "OTHER_CLOSED", "STILL_OPEN", "UNMATCHED")}


def _trigger_counts(rows: list[dict]) -> dict[str, int]:
    return {"total": len(rows), "near_liq_10pct": sum(1 for r in rows if r["trigger"] == "near_liq_10pct"),
            "isolated_liquidation": sum(1 for r in rows if r["trigger"] == "isolated_liquidation")}


def _kin_block(sub_rows: list[dict], half_p: int) -> dict[str, Any]:
    return {sc: _compare_groups([r for r in sc_r if r["outcome"] == "SURVIVED_TP"],
                                [r for r in sc_r if r["outcome"] == "LED_TO_LIQ"], half_p, KIN_VARS)
            for sc in ("global", "ex_eden") for sc_r in [[r for r in sub_rows if sc == "global" or not r["is_eden"]]]}


def _compute_flight_bb(snap_118: dict, snap_98: dict, trades: list[dict], open_pos: list[dict]) -> dict[str, Any]:
    """Inventory, outcome matching, and 1Hz kinematic discrimination for flight_blackbox_60s."""
    rows, unmatched = _match_blackboxes(snap_118.get("blackboxes") or [], trades, open_pos)
    split_p, half_p = int(snap_98.get("pulse") or TRACK_B_SPLIT_PULSE), int(snap_118["pulse"]) // 2
    cnt_118, cnt_le = _trigger_counts(rows), _trigger_counts([r for r in rows if r["pulse"] <= split_p])
    bbs_98, bb98_int = (snap_98.get("blackboxes") or []), (snap_98.get("integrity") or {}).get("blackbox_counts")
    if bbs_98:
        base_98, base_src = _trigger_counts([{"trigger": _norm_trig(b.get("trigger"))} for b in bbs_98]), "snap_98_blackboxes"
    elif isinstance(bb98_int, dict):
        base_98, base_src = {k: int(bb98_int.get(k, 0)) for k in ("total", "near_liq_10pct", "isolated_liquidation")}, "snap_98_integrity"
    else:
        base_98, base_src = cnt_le, "pulse_le_split_in_118"
    near_rows = [r for r in rows if r["trigger"] == "near_liq_10pct"]
    return {
        "inventory_118h": cnt_118, "baseline_98h": base_98, "baseline_98h_source": base_src,
        "delta_vs_98h": {k: cnt_118[k] - base_98[k] for k in cnt_118}, "pulse_le_98h": cnt_le,
        "pulse_gt_98h": _trigger_counts([r for r in rows if r["pulse"] > split_p]), "split_98h_pulse": split_p,
        "unmatched": unmatched, "future_samples_dropped_total": sum(r["future_dropped"] for r in rows),
        "outcomes_all": _outcome_counts(rows), "outcomes_all_eden": _outcome_counts([r for r in rows if r["is_eden"]]),
        "outcomes_all_ex_eden": _outcome_counts([r for r in rows if not r["is_eden"]]),
        "outcomes_near_liq_10pct": _outcome_counts(near_rows), "outcomes_near_liq_eden": _outcome_counts([r for r in near_rows if r["is_eden"]]),
        "outcomes_near_liq_ex_eden": _outcome_counts([r for r in near_rows if not r["is_eden"]]),
        "outcomes_iso_liq": _outcome_counts([r for r in rows if r["trigger"] == "isolated_liquidation"]),
        "kinematics_near_liq_10pct": _kin_block(near_rows, half_p), "kinematics_all_triggers": _kin_block(rows, half_p),
    }


def _tail_stats(open_pos: list[dict]) -> tuple[dict[str, Any], int]:
    tail = [o for o in open_pos if float(o["dliq_pct"]) < 12.0]
    f3_set, m3_set = set(F3_ARMS), set(M3_ARMS)
    upnl_tot = sum(int(o["upnl_e8"]) for o in tail)
    f3_tail, m3_tail = [o for o in tail if o["arm"] in f3_set], [o for o in tail if o["arm"] in m3_set]
    f3_upnl, m3_upnl = sum(int(o["upnl_e8"]) for o in f3_tail), sum(int(o["upnl_e8"]) for o in m3_tail)
    arm_sum = f3_upnl + sum(int(o["upnl_e8"]) for o in tail if o["arm"] in set(CYCLE_V1_ARMS + CYCLE_V2_ARMS + REF_ARMS))
    by_ss: dict[tuple[str, str], list[dict]] = {}
    for o in tail:
        by_ss.setdefault((o["symbol"], o["side"]), []).append(o)
    top5 = sorted(
        ({"symbol": sym, "side": side, "count": len(grp), "f3_cnt": sum(1 for o in grp if o["arm"] in f3_set),
          "m3_cnt": sum(1 for o in grp if o["arm"] in m3_set), "min_dliq_pct": min(float(o["dliq_pct"]) for o in grp),
          "upnl_e8": sum(int(o["upnl_e8"]) for o in grp)} for (sym, side), grp in by_ss.items()),
        key=lambda r: (r["min_dliq_pct"], r["symbol"], r["side"]),
    )[:5]
    spot = {sym: {"count_lt12": len(t_s), "upnl_lt12_e8": sum(int(o["upnl_e8"]) for o in t_s),
                  "min_dliq_pct": min((float(o["dliq_pct"]) for o in a_s), default=None), "all11_count": len(a_s),
                  "all11_upnl_e8": sum(int(o["upnl_e8"]) for o in a_s), "f3_count": sum(1 for o in a_s if o["arm"] in f3_set),
                  "f3_upnl_e8": sum(int(o["upnl_e8"]) for o in a_s if o["arm"] in f3_set),
                  "m3_count": sum(1 for o in a_s if o["arm"] in m3_set), "m3_upnl_e8": sum(int(o["upnl_e8"]) for o in a_s if o["arm"] in m3_set)}
            for sym in SPOTLIGHT_SYMS for t_s, a_s in [([o for o in tail if o["symbol"] == sym], [o for o in open_pos if o["symbol"] == sym])]}
    m3_link = [o for o in open_pos if o["arm"] in m3_set and o["symbol"] == "LINKUSDT"]
    return {
        "total_count": len(tail), "long_count": sum(1 for o in tail if o["side"] == "Long"),
        "short_count": sum(1 for o in tail if o["side"] == "Short"), "total_upnl_e8": upnl_tot,
        "f3_count": len(f3_tail), "f3_upnl_e8": f3_upnl, "m3_count": len(m3_tail), "m3_upnl_e8": m3_upnl,
        "top5_closest_symbols": top5, "spotlight_symbols": spot,
        "m3_linkusdt": {"count_all": len(m3_link), "count_lt12": sum(1 for o in m3_link if float(o["dliq_pct"]) < 12.0),
                        "min_dliq_pct": min((float(o["dliq_pct"]) for o in m3_link), default=None), "upnl_e8": sum(int(o["upnl_e8"]) for o in m3_link)},
    }, abs(upnl_tot - arm_sum)


def _compute_open_tail(snap_118: dict, snap_98: dict, op_118: list[dict]) -> tuple[dict[str, Any], int]:
    """Summarize open positions with dliq_pct < 12.0 and delta vs 98h."""
    t118, d1 = _tail_stats(op_118)
    t98, d2 = _tail_stats(_all_open_positions(snap_98))
    port_upnl = sum(int(p["upnl_e8"]) for p in (snap_118.get("portfolios") or {}).values())
    open_upnl = sum(int(o["upnl_e8"]) for o in op_118)
    tail_ge12 = sum(int(o["upnl_e8"]) for o in op_118 if float(o["dliq_pct"]) >= 12.0)
    d3 = abs(port_upnl - open_upnl) + abs(open_upnl - (t118["total_upnl_e8"] + tail_ge12))
    bkeys = ("total_count", "long_count", "short_count", "total_upnl_e8", "f3_count", "f3_upnl_e8", "m3_count", "m3_upnl_e8")
    t118["baseline_98h"] = {k: t98[k] for k in bkeys}
    t118["delta_vs_98h"] = {
        **{k: t118[k] - t98[k] for k in ("total_count", "total_upnl_e8", "f3_count", "f3_upnl_e8", "m3_count", "m3_upnl_e8")},
        "m3_linkusdt_count": t118["m3_linkusdt"]["count_all"] - t98["m3_linkusdt"]["count_all"],
        "m3_linkusdt_upnl_e8": t118["m3_linkusdt"]["upnl_e8"] - t98["m3_linkusdt"]["upnl_e8"]}
    return t118, max(d1, d2, d3)


def compute_mod_c(snap_118: dict, snap_98: dict) -> dict[str, Any]:
    """Compute Mod C: Manski MAE ladder, survivor duel, 1Hz blackbox & open tail."""
    trades, open_pos, half_p = (snap_118.get("trades") or []), _all_open_positions(snap_118), int(snap_118["pulse"]) // 2
    ladder, h43_03, d_lad = _compute_mae_ladder(trades, open_pos)
    tail, d_tail = _compute_open_tail(snap_118, snap_98, open_pos)
    return {"max_abs_drift_e8": max(d_lad, d_tail), "mae_ladder_manski": ladder, "h43_03_volcap120": h43_03,
            "survivors_vs_casualties_duel": _compute_duel(trades, half_p),
            "flight_blackbox_60s_1hz": _compute_flight_bb(snap_118, snap_98, trades, open_pos),
            "open_extreme_tail_118h": tail}
