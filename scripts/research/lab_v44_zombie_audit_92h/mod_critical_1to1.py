"""VORTEX-ALFA-4.4 — Critical 1-to-1 Counterfactual Audit (E0/E1/E2, Placebo 500x, Reserve)."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
import math
import random
from typing import Any

from . import (
    BE_MIN_AGE_S, BE_MIN_MAE_BPS, BE_TP_BPS, E8, EVAL_1TO1_ARMS, HOUR_S, LIQ_ADVERSE_BPS,
    NS_PER_SEC, PLACEBO_DRAWS, PLACEBO_SEED, REAL_TIERS, THIN_SYMBOLS, TIER_W0_E8,
    WAVE_GAP_NS, h43_09_e2_extra_e8, leg_fee_e8, notional_e8, usd_e8,
)

HOUR_NS, FUND_PERIOD_NS = HOUR_S * NS_PER_SEC, 8 * HOUR_S * NS_PER_SEC
EVAL_ARM_SET, LIQ_MAE_BPS = frozenset(EVAL_1TO1_ARMS), abs(LIQ_ADVERSE_BPS)
GREEN_SET, SIM_REASONS = frozenset({"GREEN_TP", "GREEN_BE"}), frozenset({"PruneEmergency", "CycleFlushV2"})
RULE_SPECS: tuple[tuple[str, str, int, float, str], ...] = (
    ("CRIT_1_EXTREME_STAGNANT", "CRIT_1", 2, 48.0, "age>=48h & mae>=600bp & (best_after_mae<-200bp | upnl<=-400bp)"),
    ("CRIT_2_LIQ_NEAR_CONDITIONAL", "CRIT_2", 2, 0.0, "dist_liq<=12% & (sigma_60s>=80bp | adverse_dOI_60m>=1%)"),
    ("CRIT_3_PARTIAL_FILL_SATURATED", "CRIT_3", 2, 8.0, "1500<=fill_bps<=4000 & age>=8h & active_BC01_saturation"),
    ("CRIT_4_FUNDING_BLEEDER", "CRIT_4", 2, 24.0, "age>=24h & cum_fund>=16bp*notional & upnl<-200bp"),
)


def _i(v: Any) -> int:
    if v is None or isinstance(v, bool): return 0
    try: return int(v)
    except (TypeError, ValueError): return 0
def _f(v: Any, d: float = 0.0) -> float:
    if v is None or isinstance(v, bool): return d
    try: x = float(v)
    except (TypeError, ValueError): return d
    return x if math.isfinite(x) else d
def _pct(num: int | float, den: int | float) -> float: return round(100.0 * num / den, 2) if den > 0 else 0.0
def _nearest_bar(bars: list[dict[str, Any]], tsl: list[int], ts_ns: int) -> dict[str, Any] | None:
    if not bars or not tsl or ts_ns <= 0: return None
    idx = bisect_left(tsl, ts_ns); cands = [j for j in (idx - 1, idx) if 0 <= j < len(bars)]
    return bars[min(cands, key=lambda j: abs(tsl[j] - ts_ns))] if cands else None
def _exec_exit_px_e8(bar: dict[str, Any], is_long: bool) -> int:
    mid = _i(bar.get("close_mid_e8")) or _i(bar.get("close_mark_e8"))
    dpx = int(round(mid * (0.5 * max(0.0, _f(bar.get("spread_bps"))) / 10_000.0)))
    return max(1, mid - dpx) if is_long else max(1, mid + dpx)
def _bar_moves_bps(bar: dict[str, Any], entry_px_e8: int, is_long: bool) -> tuple[float, float, float]:
    if entry_px_e8 <= 0: return 0.0, 0.0, 0.0
    mid = _i(bar.get("close_mid_e8")) or entry_px_e8
    lo, hi, sc = (_i(bar.get("low_mid_e8")) or mid), (_i(bar.get("high_mid_e8")) or mid), (10_000.0 / entry_px_e8)
    return ((entry_px_e8 - lo) * sc, (hi - entry_px_e8) * sc, (mid - entry_px_e8) * sc) if is_long else ((hi - entry_px_e8) * sc, (entry_px_e8 - lo) * sc, (entry_px_e8 - mid) * sc)

def _sim_hold_natural(p: dict[str, Any], bars: list[dict[str, Any]], tsl: list[int], eof_ts_ns: int) -> tuple[int, str, int]:
    """Return exact HOLD_TO_NATURAL_EXIT baseline (hold_net_e8, hold_outcome, hold_end_ts_ns)."""
    if p["exit_reason"] not in SIM_REASONS: return _i(p["net_e8"]), str(p["outcome_class"]), _i(p["end_ts_ns"])
    is_long, sign = (p["side"] == "Long"), (1 if p["side"] == "Long" else -1)
    entry_px, qty, fee_in = _i(p["entry_px_e8"]), _i(p["qty_e8"]), _i(p["fee_in_e8"])
    entry_ts, t_start = _i(p["entry_ts_ns"]), _i(p["end_ts_ns"])
    not_e8 = _i(p["notional_e8"]) or notional_e8(entry_px, qty)
    if not bars or not tsl or entry_px <= 0 or qty <= 0: return _i(p["net_e8"]), "RIGHT_CENSORED_OPEN", eof_ts_ns
    idx = bisect_right(tsl, t_start)
    if idx >= len(bars): return _i(p["net_e8"]), "RIGHT_CENSORED_OPEN", _i(bars[-1]["ts_ns"]) or eof_ts_ns
    cum_f, run_mae, prev_fb = _i(p["funding_e8"]), _f(p["mae_bps"]), t_start // FUND_PERIOD_NS
    tp_bps, had_be = (_f(p.get("tp_target_bps"), 10.0) or 10.0), bool(p.get("had_be_prune_event"))
    for j in range(idx, len(bars)):
        b = bars[j]; ts = _i(b["ts_ns"]); fb = ts // FUND_PERIOD_NS
        if fb > prev_fb:
            mpx = _i(b.get("close_mark_e8")) or _i(b.get("close_mid_e8")) or entry_px
            cum_f += (fb - prev_fb) * (sign * notional_e8(mpx, qty) * _i(b.get("funding_rate_e8")) // E8); prev_fb = fb
        adv_bps, fav_bps, _ = _bar_moves_bps(b, entry_px, is_long)
        if adv_bps > run_mae: run_mae = adv_bps
        if adv_bps >= LIQ_MAE_BPS:
            lpx = max(1, int(round(entry_px * (1.0 - sign * LIQ_MAE_BPS / 10_000.0))))
            return sign * (lpx - entry_px) * qty // E8 - fee_in - leg_fee_e8(notional_e8(lpx, qty), True) - cum_f, "LIQ", ts
        be_on = had_be or (((ts - entry_ts) / NS_PER_SEC) >= BE_MIN_AGE_S and run_mae > BE_MIN_MAE_BPS)
        tgt_bps = (BE_TP_BPS + 1.0 if be_on else tp_bps) + (max(0.0, cum_f * 10_000.0 / not_e8) if not_e8 > 0 else 0.0)
        if fav_bps >= tgt_bps:
            tpx = max(1, int(round(entry_px * (1.0 + sign * tgt_bps / 10_000.0))))
            net_tp = sign * (tpx - entry_px) * qty // E8 - fee_in - leg_fee_e8(notional_e8(tpx, qty), False) - cum_f
            if net_tp > 0: return net_tp, ("GREEN_BE" if be_on else "GREEN_TP"), ts
    lb = bars[-1]; epx = _i(lb.get("close_mark_e8")) or _i(lb.get("close_mid_e8")) or entry_px
    return sign * (epx - entry_px) * qty // E8 - fee_in - leg_fee_e8(notional_e8(epx, qty), True) - cum_f, "RIGHT_CENSORED_OPEN", _i(lb["ts_ns"]) or eof_ts_ns

def _build_reserve_timelines(eval_pos: list[dict[str, Any]]) -> dict[tuple[str, str], list[tuple[int, int]]]:
    """Build per-(arm, tier) 1/5 reserve deposit timelines from closed wins; OpW >= W0, VL untouched."""
    by_pt: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for p in eval_pos:
        if not p["is_open"]: by_pt[(p["arm"], p["tier"])].append(p)
    out: dict[tuple[str, str], list[tuple[int, int]]] = {}
    for pt, plist in by_pt.items():
        plist.sort(key=lambda x: (_i(x["end_ts_ns"]), _i(x["trade_id"])))
        w0 = TIER_W0_E8.get(pt[1], 100 * E8); opw, wins, deps = w0, 0, []
        for p in plist:
            net = _i(p["net_e8"]); opw += net
            if net > 0:
                wins += 1
                if wins % 5 == 0 and (dep := min(net, max(0, opw - w0))) > 0:
                    opw -= dep; deps.append((_i(p["end_ts_ns"]), dep))
        out[pt] = deps
    return out

def _fund_at_ts(p: dict[str, Any], t_trig: int, sim_fund_e8: int | None = None) -> int:
    if sim_fund_e8 is not None: return sim_fund_e8
    if (fev := p.get("funding_events") or ()): return sum(_i(fc) for fts, fc in fev if _i(fts) <= t_trig)
    f_tot, t0, t1 = _i(p.get("funding_e8")), _i(p["entry_ts_ns"]), _i(p["end_ts_ns"])
    if f_tot == 0 or t_trig <= t0: return 0
    return f_tot if (t_trig >= t1 or t1 <= t0) else (f_tot * (t_trig - t0)) // (t1 - t0)

def _eval_cut_at_bar(p: dict[str, Any], hold_net_e8: int, hold_outcome: str, hold_end_ts_ns: int, bar: dict[str, Any], pctx: dict[str, Any], sim_fund_e8: int | None = None) -> dict[str, Any]:
    """Exact i128 E8 counterfactual cut evaluator (E0 >= E1 >= E2 guaranteed)."""
    is_long, sign = (p["side"] == "Long"), (1 if p["side"] == "Long" else -1)
    t_trig, entry_px, qty, fee_in = _i(bar["ts_ns"]), _i(p["entry_px_e8"]), _i(p["qty_e8"]), _i(p["fee_in_e8"])
    exit_px = _exec_exit_px_e8(bar, is_long)
    gross_cut, exit_not = sign * (exit_px - entry_px) * qty // E8, notional_e8(exit_px, qty)
    taker_fee, fund_trig = leg_fee_e8(exit_not, True), _fund_at_ts(p, t_trig, sim_fund_e8)
    cut_e0 = gross_cut - fee_in - fund_trig; cut_e1 = cut_e0 - taker_fee
    b_l5, p_l5 = (_i(bar.get("min_bid_l5_e8")) if is_long else _i(bar.get("min_ask_l5_e8"))), _i(p.get("exit_opp_l5_e8"))
    min_l5 = (min(b_l5, p_l5) if b_l5 > 0 else p_l5) if (p_l5 > 0 and abs(t_trig - _i(p["end_ts_ns"])) <= 120 * NS_PER_SEC) else b_l5
    _, _, extra_slip = h43_09_e2_extra_e8(exit_not, min_l5); cut_e2 = cut_e1 - extra_slip
    d0, d1, d2 = cut_e0 - hold_net_e8, cut_e1 - hold_net_e8, cut_e2 - hold_net_e8
    freed_h, avg_win = max(0.0, (hold_end_ts_ns - t_trig) / HOUR_NS), max(0, _i(pctx.get("avg_win_e8")))
    sv_hrly, h0, h1 = (pctx.get("slot_veto_hourly") or {}), t_trig // HOUR_NS, hold_end_ts_ns // HOUR_NS
    v_win = sum(_i(sv_hrly.get(hb, 0)) for hb in range(h0, h1 + 1)) if (sv_hrly and h1 >= h0) else 0
    slot_ev = min(min((v_win * 2) // 100, int(freed_h)) * avg_win, avg_win * int(round(freed_h / 2.0))) if (v_win > 0 and avg_win > 0 and freed_h > 0.0) else 0
    return {"arm": p["arm"], "tier": p["tier"], "trade_id": _i(p["trade_id"]), "symbol": p["symbol"], "t_trig": t_trig, "delta_e0_e8": d0, "delta_e1_e8": d1, "delta_e2_e8": d2, "loss_avoided_e8": max(0, d0), "forgone_recovery_e8": max(0, -d0), "taker_l5_cost_e8": taker_fee + extra_slip, "slot_ev_freed_e8": slot_ev, "close_cost_e8": max(0, -cut_e1), "is_liq_avoided": hold_outcome == "LIQ", "is_false_cut_recovered": hold_outcome in GREEN_SET, "e0_ge_e1_ge_e2": cut_e0 >= cut_e1 >= cut_e2}

def _scan_rules_for_pos(p: dict[str, Any], h_net: int, h_out: str, h_end: int, bars: list[dict[str, Any]], tsl: list[int], pctx: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Strictly causal 1m scan firing each rule on its FIRST triggering bar."""
    entry_ts, entry_px, qty = _i(p["entry_ts_ns"]), _i(p["entry_px_e8"]), _i(p["qty_e8"])
    if not bars or not tsl or entry_px <= 0 or qty <= 0: return {}
    hold_s, fr_bps, is_sim = max(0.0, (h_end - entry_ts) / NS_PER_SEC), _i(p.get("fill_ratio_bps")), (p["exit_reason"] in SIM_REASONS)
    need_c1, need_c2 = (hold_s >= 36.0 * HOUR_S), ((_f(p.get("mae_bps")) >= 700.0) or is_sim)
    need_c3, need_c4 = ((1500 <= fr_bps <= 4000) and (hold_s >= 8.0 * HOUR_S)), (hold_s >= 24.0 * HOUR_S)
    if not (need_c1 or need_c2 or need_c3 or need_c4): return {}
    is_long, sign = (p["side"] == "Long"), (1 if p["side"] == "Long" else -1)
    not_e8, sv_hrs = (_i(p["notional_e8"]) or notional_e8(entry_px, qty)), (pctx.get("slot_veto_hours") or set())
    fev, f_idx, f_acc, obs_end = (p.get("funding_events") or ()), 0, 0, _i(p["end_ts_ns"])
    prev_fb, run_mae, best_after, hits = obs_end // FUND_PERIOD_NS, 0.0, 0.0, {}
    for j in range(bisect_left(tsl, entry_ts), bisect_right(tsl, h_end)):
        b = bars[j]; ts = _i(b["ts_ns"])
        if h_out == "LIQ" and ts >= h_end: break
        age_s = (ts - entry_ts) / NS_PER_SEC
        if fev:
            while f_idx < len(fev) and _i(fev[f_idx][0]) <= ts: f_acc += _i(fev[f_idx][1]); f_idx += 1
            cur_fund = f_acc
        else:
            cur_fund = _fund_at_ts(p, min(ts, obs_end))
        if ts > obs_end:
            fb = ts // FUND_PERIOD_NS
            if fb > prev_fb:
                mpx = _i(b.get("close_mark_e8")) or _i(b.get("close_mid_e8")) or entry_px
                f_acc += (fb - prev_fb) * (sign * notional_e8(mpx, qty) * _i(b.get("funding_rate_e8")) // E8); prev_fb = fb
            cur_fund = (_i(p["funding_e8"]) + f_acc) if not fev else f_acc
        adv_bps, fav_bps, cur_bps = _bar_moves_bps(b, entry_px, is_long)
        if adv_bps > run_mae: run_mae, best_after = adv_bps, cur_bps
        elif fav_bps > best_after: best_after = fav_bps
        if need_c1 and ("CRIT_1" not in hits or "CRIT_1_36H" not in hits) and age_s >= 36.0 * HOUR_S:
            if run_mae >= 600.0 and (best_after < -200.0 or cur_bps <= -400.0):
                ev = _eval_cut_at_bar(p, h_net, h_out, h_end, b, pctx, cur_fund)
                if "CRIT_1_36H" not in hits: hits["CRIT_1_36H"] = ev
                if "CRIT_1" not in hits and age_s >= 48.0 * HOUR_S: hits["CRIT_1"] = ev
        if need_c2 and ("CRIT_2" not in hits or "CRIT_2_10P" not in hits):
            dist_liq = max(0.0, (LIQ_MAE_BPS - max(0.0, adv_bps)) / 100.0)
            if dist_liq <= 12.0:
                bo = bars[j - 60] if (j >= 60 and abs((ts - tsl[j - 60]) - HOUR_NS) <= 300 * NS_PER_SEC) else _nearest_bar(bars, tsl, ts - HOUR_NS)
                oi0, oi1 = (_i(bo.get("close_oi_e8")) if bo else 0), _i(b.get("close_oi_e8"))
                doi = (100.0 * (oi1 - oi0) / oi0) if (oi0 > 0 and oi1 > 0) else 0.0
                if (_f(b.get("sigma_60s_bps")) >= 80.0) or (doi <= -1.0 if is_long else doi >= 1.0):
                    ev = _eval_cut_at_bar(p, h_net, h_out, h_end, b, pctx, cur_fund)
                    if "CRIT_2" not in hits: hits["CRIT_2"] = ev
                    if "CRIT_2_10P" not in hits and dist_liq <= 10.0: hits["CRIT_2_10P"] = ev
        if need_c3 and "CRIT_3" not in hits and age_s >= 8.0 * HOUR_S:
            hb = ts // HOUR_NS
            if (hb in sv_hrs) or ((hb - 1) in sv_hrs): hits["CRIT_3"] = _eval_cut_at_bar(p, h_net, h_out, h_end, b, pctx, cur_fund)
        if need_c4 and "CRIT_4" not in hits and age_s >= 24.0 * HOUR_S:
            if (cur_fund * 10_000 >= 16 * not_e8) and (cur_bps < -200.0): hits["CRIT_4"] = _eval_cut_at_bar(p, h_net, h_out, h_end, b, pctx, cur_fund)
        if ((not need_c1) or "CRIT_1" in hits) and ((not need_c2) or "CRIT_2_10P" in hits) and ((not need_c3) or "CRIT_3" in hits) and ((not need_c4) or "CRIT_4" in hits): break
    return hits

def _agg_slice(cuts: list[dict[str, Any]]) -> dict[str, Any]:
    n, liqs, fc = len(cuts), sum(1 for c in cuts if c["is_liq_avoided"]), sum(1 for c in cuts if c["is_false_cut_recovered"])
    d0, d1, d2, sev = sum(c["delta_e0_e8"] for c in cuts), sum(c["delta_e1_e8"] for c in cuts), sum(c["delta_e2_e8"] for c in cuts), sum(c["slot_ev_freed_e8"] for c in cuts)
    net_s = d2 + sev
    return {"n_triggered": n, "liqs_avoided": liqs, "false_cuts_recovered_pct": _pct(fc, n), "delta_e0_e8": d0, "delta_e1_e8": d1, "delta_e2_e8": d2, "delta_e1_usd": usd_e8(d1), "delta_e2_usd": usd_e8(d2), "slot_ev_freed_e8": sev, "net_delta_e2_with_slot_ev_e8": net_s, "net_delta_e2_with_slot_ev_usd": usd_e8(net_s)}

def _agg_sensitivity(cuts: list[dict[str, Any]]) -> dict[str, Any]:
    s = _agg_slice(cuts)
    return {k: s[k] for k in ("n_triggered", "liqs_avoided", "false_cuts_recovered_pct", "delta_e1_e8", "delta_e2_e8", "delta_e2_usd", "net_delta_e2_with_slot_ev_e8")} | {"net_economic_inequality_pass": (s["n_triggered"] > 0) and (s["net_delta_e2_with_slot_ev_e8"] > 0)}

def _sim_reserve_1to1(cuts: list[dict[str, Any]], timelines: dict[tuple[str, str], list[tuple[int, int]]]) -> dict[str, Any]:
    bal: dict[tuple[str, str], int] = defaultdict(int); ptr: dict[tuple[str, str], int] = defaultdict(int)
    ex: list[dict[str, Any]] = []; skipped = spent = 0
    for c in sorted(cuts, key=lambda x: (x["t_trig"], x["arm"], x["tier"], x["trade_id"])):
        pt = (c["arm"], c["tier"]); tl = timelines.get(pt) or (); i = ptr[pt]
        while i < len(tl) and tl[i][0] <= c["t_trig"]: bal[pt] += tl[i][1]; i += 1
        ptr[pt] = i; cost = c["close_cost_e8"]
        if cost <= bal[pt]: bal[pt] -= cost; spent += cost; ex.append(c)
        else: skipped += 1
    d0, d1, d2, sev = sum(c["delta_e0_e8"] for c in ex), sum(c["delta_e1_e8"] for c in ex), sum(c["delta_e2_e8"] for c in ex), sum(c["slot_ev_freed_e8"] for c in ex)
    net_s = d2 + sev
    return {"executed_cnt": len(ex), "skipped_insufficient_reserve_cnt": skipped, "reserve_spent_e8": spent, "reserve_spent_usd": usd_e8(spent), "vl_touched_e8": 0, "delta_e0_e8": d0, "delta_e1_e8": d1, "delta_e2_e8": d2, "delta_e1_usd": usd_e8(d1), "delta_e2_usd": usd_e8(d2), "slot_ev_freed_e8": sev, "net_delta_e2_with_slot_ev_e8": net_s, "net_economic_inequality_pass": (len(ex) > 0) and (net_s > 0)}

def _run_placebo(rule_idx: int, n_trig: int, obs_d1: int, obs_d2: int, pool: list[tuple[int, int]]) -> dict[str, Any]:
    seed = PLACEBO_SEED + rule_idx
    if n_trig <= 0 or not pool:
        return {"draws": PLACEBO_DRAWS, "seed": seed, "eligible_pool_size": len(pool), "placebo_mean_delta_e1_e8": 0, "placebo_mean_delta_e2_e8": 0, "placebo_mean_delta_e2_usd": 0.0, "placebo_p95_delta_e2_e8": 0, "p_placebo_e1": 1.0, "p_placebo_e2": 1.0, "beats_placebo_p05": False}
    rng, k = random.Random(seed), min(n_trig, len(pool))
    d1s: list[int] = []; d2s: list[int] = []; ge1 = ge2 = 0
    for _ in range(PLACEBO_DRAWS):
        samp = rng.sample(pool, k); s1, s2 = sum(x[0] for x in samp), sum(x[1] for x in samp)
        d1s.append(s1); d2s.append(s2); ge1 += int(s1 >= obs_d1); ge2 += int(s2 >= obs_d2)
    mean1, mean2, p95 = sum(d1s) // PLACEBO_DRAWS, sum(d2s) // PLACEBO_DRAWS, sorted(d2s)[int(0.95 * (PLACEBO_DRAWS - 1))]
    p1, p2 = round((ge1 + 1) / (PLACEBO_DRAWS + 1), 4), round((ge2 + 1) / (PLACEBO_DRAWS + 1), 4)
    return {"draws": PLACEBO_DRAWS, "seed": seed, "eligible_pool_size": len(pool), "placebo_mean_delta_e1_e8": mean1, "placebo_mean_delta_e2_e8": mean2, "placebo_mean_delta_e2_usd": usd_e8(mean2), "placebo_p95_delta_e2_e8": p95, "p_placebo_e1": p1, "p_placebo_e2": p2, "beats_placebo_p05": p2 < 0.05}

def _build_l2_benchmark(events: list[dict[str, Any]], pos_map: dict[Any, dict[str, Any]], hold_map: dict[Any, tuple[int, str, int]], m1_by: dict[str, Any], m1_ts: dict[str, Any]) -> dict[str, Any]:
    n = liqs = fc = d0 = d1 = d2 = ex_n = ex_d2 = 0
    for ev in events:
        k = (ev["arm"], ev["tier"], _i(ev["trade_id"]))
        if (p := pos_map.get(k)) is None or (h := hold_map.get(k)) is None: continue
        n += 1; h_net, h_out, _ = h; is_long = (p["side"] == "Long")
        c_e1 = _i(p["net_e8"]); c_e0 = c_e1 + _i(p["fee_out_e8"])
        b = _nearest_bar(m1_by.get(p["symbol"]) or [], m1_ts.get(p["symbol"]) or [], _i(p["end_ts_ns"]))
        b_l5 = (_i(b.get("min_bid_l5_e8")) if is_long else _i(b.get("min_ask_l5_e8"))) if b else 0
        p_l5 = _i(p.get("exit_opp_l5_e8")); ml5 = (min(b_l5, p_l5) if b_l5 > 0 else p_l5) if p_l5 > 0 else b_l5
        _, _, ex_slip = h43_09_e2_extra_e8(notional_e8(_i(p["exit_px_e8"]), _i(p["qty_e8"])), ml5)
        c_e2 = c_e1 - ex_slip; d0 += c_e0 - h_net; d1 += c_e1 - h_net; d2 += c_e2 - h_net
        liqs += int(h_out == "LIQ"); fc += int(h_out in GREEN_SET)
        if p["symbol"] != "STRKUSDT": ex_n += 1; ex_d2 += c_e2 - h_net
    return {"n_events": n, "liqs_avoided_vs_cf": liqs, "false_cuts_recovered_pct": _pct(fc, n), "delta_e0_e8": d0, "delta_e1_e8": d1, "delta_e2_e8": d2, "delta_e1_usd": usd_e8(d1), "delta_e2_usd": usd_e8(d2), "ex_strk_n": ex_n, "ex_strk_delta_e2_usd": usd_e8(ex_d2)}

def _build_bb_waves(ledger: dict[str, Any]) -> dict[str, Any]:
    bbs, liqs = ledger.get("blackboxes_all") or [], [p for p in (ledger.get("positions") or ()) if p.get("outcome_class") == "LIQ"]
    by_ss: dict[tuple[str, str], list[tuple[int, bool]]] = defaultdict(list)
    for b in bbs: by_ss[(str(b.get("symbol") or ""), str(b.get("side") or ""))].append((_i(b.get("ts_ns")), False))
    for p in liqs: by_ss[(str(p.get("symbol") or ""), str(p.get("side") or ""))].append((_i(p.get("end_ts_ns")) or _i(p.get("entry_ts_ns")), True))
    tot_w = liq_w = ex_strk_w = 0
    for (sym, _), evs in sorted(by_ss.items()):
        evs.sort(key=lambda x: x[0]); cur_liq, last_t = False, -1
        for ts, is_l in evs:
            if last_t >= 0 and (ts - last_t) > WAVE_GAP_NS:
                tot_w += 1; liq_w += int(cur_liq); ex_strk_w += int(cur_liq and sym != "STRKUSDT"); cur_liq = is_l
            else: cur_liq = cur_liq or is_l
            last_t = ts
        if last_t >= 0: tot_w += 1; liq_w += int(cur_liq); ex_strk_w += int(cur_liq and sym != "STRKUSDT")
    under = liq_w < 5
    return {"n_blackboxes": len(bbs), "n_eff_total_waves": tot_w, "n_eff_liq_waves": liq_w, "n_eff_ex_strk_liq_waves": ex_strk_w, "strk_share_of_liqs_pct": _pct(sum(1 for p in liqs if p.get("symbol") == "STRKUSDT"), len(liqs)), "underpowered_liq_n_eff_lt_5": under, "warning": "UNDERPOWERED_LIQ_WAVES_N_EFF_LT_5_NO_PARAM_PROMOTION" if under else "ADEQUATE_LIQ_WAVES_EXPLORATORY"}


def run_critical_1to1_audit(ledger: dict[str, Any]) -> dict[str, Any]:
    """Run exact E8 counterfactual audit for the 4 critical 1-to-1 rules on Ref+V2+Manual."""
    meta, pctx_all, m1 = ledger.get("meta") or {}, ledger.get("portfolio_context") or {}, ledger.get("market_1m") or {}
    m1_by, m1_ts = m1.get("by_symbol") or {}, m1.get("ts_by_symbol") or {}
    eof_ts = _i(meta.get("eof_ts_ns")) or _i(m1.get("last_ts_ns"))
    eval_pos = sorted([p for p in (ledger.get("positions") or ()) if p.get("arm") in EVAL_ARM_SET], key=lambda p: (_i(p["entry_ts_ns"]), str(p["arm"]), str(p["tier"]), _i(p["trade_id"])))
    first_ts = _i(meta.get("first_ts_ns")) or min((_i(p["entry_ts_ns"]) for p in eval_pos), default=0)
    mid_ts = (first_ts + (_i(meta.get("last_ts_ns")) or eof_ts)) // 2
    timelines = _build_reserve_timelines(eval_pos)
    pos_map: dict[Any, dict[str, Any]] = {}; hold_map: dict[Any, tuple[int, str, int]] = {}
    rule_hits: dict[str, list[dict[str, Any]]] = {k: [] for k in ("CRIT_1", "CRIT_1_36H", "CRIT_2", "CRIT_2_10P", "CRIT_3", "CRIT_4")}
    pools: dict[float, list[tuple[int, int]]] = {0.0: [], 8.0: [], 24.0: [], 48.0: []}
    h_green = h_liq = h_open = h_net_tot = 0
    for p in eval_pos:
        k = (p["arm"], p["tier"], _i(p["trade_id"])); pos_map[k] = p
        bars, tsl, pctx = m1_by.get(p["symbol"]) or [], m1_ts.get(p["symbol"]) or [], pctx_all.get((p["arm"], p["tier"])) or {}
        h_net, h_out, h_end = _sim_hold_natural(p, bars, tsl, eof_ts)
        hold_map[k] = (h_net, h_out, h_end); h_net_tot += h_net
        if h_out in GREEN_SET: h_green += 1
        elif h_out == "LIQ": h_liq += 1
        elif h_out == "RIGHT_CENSORED_OPEN": h_open += 1
        for rk, ev in _scan_rules_for_pos(p, h_net, h_out, h_end, bars, tsl, pctx).items(): rule_hits[rk].append(ev)
        entry_ts = _i(p["entry_ts_ns"]); hold_s = max(0.0, (h_end - entry_ts) / NS_PER_SEC)
        if bars and tsl:
            for mh in (0.0, 8.0, 24.0, 48.0):
                if hold_s < mh * HOUR_S: continue
                bi = bisect_left(tsl, (entry_ts + (h_end - entry_ts) // 2) if mh == 0.0 else (entry_ts + int(mh * HOUR_NS)))
                if bi < len(bars) and tsl[bi] <= h_end and not (h_out == "LIQ" and tsl[bi] >= h_end):
                    pc = _eval_cut_at_bar(p, h_net, h_out, h_end, bars[bi], pctx); pools[mh].append((pc["delta_e1_e8"], pc["delta_e2_e8"]))
    rules_out: dict[str, Any] = {}
    for idx, (rname, skey, vcnt, mh, fdesc) in enumerate(RULE_SPECS):
        cuts = rule_hits[skey]; n = len(cuts)
        d0, d1, d2 = sum(c["delta_e0_e8"] for c in cuts), sum(c["delta_e1_e8"] for c in cuts), sum(c["delta_e2_e8"] for c in cuts)
        lav, frec, tl5, sev = sum(c["loss_avoided_e8"] for c in cuts), sum(c["forgone_recovery_e8"] for c in cuts), sum(c["taker_l5_cost_e8"] for c in cuts), sum(c["slot_ev_freed_e8"] for c in cuts)
        lhs, rhs, net_s = lav + sev, tl5 + frec, d2 + sev
        liqs, fc = sum(1 for c in cuts if c["is_liq_avoided"]), sum(1 for c in cuts if c["is_false_cut_recovered"])
        opw = {"n_triggered": n, "true_positives_liq_avoided": liqs, "false_cuts_recovered_cnt": fc, "false_cuts_recovered_pct": _pct(fc, n), "delta_e0_e8": d0, "delta_e1_e8": d1, "delta_e2_e8": d2, "delta_e0_usd": usd_e8(d0), "delta_e1_usd": usd_e8(d1), "delta_e2_usd": usd_e8(d2), "loss_avoided_e8": lav, "slot_ev_freed_e8": sev, "taker_l5_cost_e8": tl5, "forgone_recovery_e8": frec, "economic_inequality_lhs_e8": lhs, "economic_inequality_rhs_e8": rhs, "net_delta_e2_with_slot_ev_e8": net_s, "net_delta_e2_with_slot_ev_usd": usd_e8(net_s), "net_economic_inequality_pass": (n > 0) and (lhs > rhs), "vl_touched_e8": 0, "e0_ge_e1_ge_e2_ok": all(c["e0_ge_e1_ge_e2"] for c in cuts) and (d0 >= d1 >= d2)}
        res = _sim_reserve_1to1(cuts, timelines)
        slices = {"Full": _agg_slice(cuts), "Ex-STRK": _agg_slice([c for c in cuts if c["symbol"] != "STRKUSDT"]), "Ex-THIN": _agg_slice([c for c in cuts if c["symbol"] not in THIN_SYMBOLS])}
        h1_c, h2_c = [c for c in cuts if c["t_trig"] < mid_ts], [c for c in cuts if c["t_trig"] >= mid_ts]
        h1_d = {"n_triggered": len(h1_c), "delta_e1_e8": sum(c["delta_e1_e8"] for c in h1_c), "delta_e2_e8": (x1 := sum(c["delta_e2_e8"] for c in h1_c)), "net_delta_e2_with_slot_ev_e8": x1 + sum(c["slot_ev_freed_e8"] for c in h1_c)}
        h2_d = {"n_triggered": len(h2_c), "delta_e1_e8": sum(c["delta_e1_e8"] for c in h2_c), "delta_e2_e8": (x2 := sum(c["delta_e2_e8"] for c in h2_c)), "net_delta_e2_with_slot_ev_e8": x2 + sum(c["slot_ev_freed_e8"] for c in h2_c)}
        h1_h2 = {"H1": h1_d, "H2": h2_d, "both_halves_positive_e2": h1_d["n_triggered"] > 0 and h2_d["n_triggered"] > 0 and h1_d["net_delta_e2_with_slot_ev_e8"] > 0 and h2_d["net_delta_e2_with_slot_ev_e8"] > 0}
        by_s: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for c in cuts: by_s[c["symbol"]].append(c)
        if by_s:
            w_net, w_d2, w_sym = min((net_s - sum(c["delta_e2_e8"] + c["slot_ev_freed_e8"] for c in sc), d2 - sum(c["delta_e2_e8"] for c in sc), sym) for sym, sc in sorted(by_s.items()))
            loso = {"symbols_present": len(by_s), "worst_removed_symbol": w_sym, "min_loso_delta_e2_e8": w_d2, "min_loso_net_e2_with_slot_e8": w_net, "loso_all_positive_e2": (len(by_s) >= 2) and (w_net > 0)}
        else:
            loso = {"symbols_present": 0, "worst_removed_symbol": None, "min_loso_delta_e2_e8": 0, "min_loso_net_e2_with_slot_e8": 0, "loso_all_positive_e2": False}
        by_tier = {t: {"n_triggered": len(tc), "delta_e1_e8": sum(c["delta_e1_e8"] for c in tc), "delta_e2_e8": (td2 := sum(c["delta_e2_e8"] for c in tc)), "delta_e2_usd": usd_e8(td2)} for t in REAL_TIERS for tc in ([c for c in cuts if c["tier"] == t],)}
        plac = _run_placebo(idx, n, d1, d2, pools[mh])
        gates = {"n_gt_0": n > 0, "ineq_pass_e2_full": opw["net_economic_inequality_pass"], "ex_strk_pass_e2": (slices["Ex-STRK"]["n_triggered"] > 0) and (slices["Ex-STRK"]["net_delta_e2_with_slot_ev_e8"] > 0), "loso_pass_e2": loso["loso_all_positive_e2"], "placebo_p05_pass": plac["beats_placebo_p05"], "vl_untouched": (opw["vl_touched_e8"] == 0) and (res["vl_touched_e8"] == 0)}
        rpass = all(gates.values())
        entry: dict[str, Any] = {"rule_id": rname, "variables_count": vcnt, "formula_desc": fdesc, "budget_opw": opw, "budget_reserve_1to1": res, "slices": slices, "h1_h2": h1_h2, "loso": loso, "by_tier": by_tier, "placebo_500x": plac, "gate_checks": gates, "rule_pass": rpass, "verdict": "PASS_STAGE1_EXPLORATORY_ONLY" if rpass else "REJECT_FAILS_E2_GATE"}
        if rname == "CRIT_1_EXTREME_STAGNANT": entry["sensitivity_36h"] = _agg_sensitivity(rule_hits["CRIT_1_36H"])
        if rname == "CRIT_2_LIQ_NEAR_CONDITIONAL": entry["sensitivity_10pct"] = _agg_sensitivity(rule_hits["CRIT_2_10P"])
        rules_out[rname] = entry
    l2_all = [e for e in (ledger.get("l2_prune_events") or ()) if e.get("arm") in EVAL_ARM_SET]
    l2a = [e for e in l2_all if any(t in str(e.get("action") or "").lower() for t in ("emergency", "l2a"))]
    l2b = [e for e in l2_all if any(t in str(e.get("action") or "").lower() for t in ("chronic", "l2b"))]
    passed = sum(1 for r in rules_out.values() if r["rule_pass"])
    return {
        "rules": rules_out,
        "benchmarks": {
            "HOLD_TO_NATURAL_EXIT": {"positions_evaluated": len(eval_pos), "green_cnt": h_green, "liq_cnt": h_liq, "open_cnt": h_open, "total_hold_net_e8": h_net_tot, "total_hold_net_usd": usd_e8(h_net_tot), "delta_e2_e8": 0},
            "BLIND_L2A_ACTUAL": _build_l2_benchmark(l2a, pos_map, hold_map, m1_by, m1_ts),
            "BLIND_L2B_ACTUAL": _build_l2_benchmark(l2b, pos_map, hold_map, m1_by, m1_ts),
        },
        "blackbox_waves_92h": _build_bb_waves(ledger),
        "summary": {"rules_evaluated": 4, "rules_passed": passed, "rules_rejected": 4 - passed, "vl_touched_total_e8": 0, "all_e0_ge_e1_ge_e2": all(r["budget_opw"]["e0_ge_e1_ge_e2_ok"] for r in rules_out.values()), "overall_verdict": "0/4 PASS -> REJECT_ALL_CRITICAL_1TO1_AT_92H" if passed == 0 else f"{passed}/4 PASS -> STAGE1_EXPLORATORY_HOLD_UNTIL_432H"},
    }

__all__ = ["run_critical_1to1_audit"]
