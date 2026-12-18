"""Module C: Intratrade Kinematics & 1 Hz Blackbox Radiography (Lab v4.2.1 89h).

Zero-peeking (K = 0): purely descriptive/explanatory kinematics and 1 Hz
telemetry radiography. Does not evaluate or simulate any candidate rules.
"""

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import statistics
from typing import Any

MILESTONES = (200, 500, 945, 1500)
LIQ_LEGS = ((0, 200), (200, 500), (500, 945), (945, 1500), (1500, 1945))
TP_LEGS = ((0, 200), (200, 500), (500, 945))
WINDOWS_S = (10, 30, 60)
SPD_BUCKETS = ("fast_le_15m", "mid_15m_2h", "slow_gt_2h")
AGE_BUCKETS = ("lt_1h", "1h_to_8h", "gt_8h")
BASE_60S_ALIASES = (
    "basis_widening", "peak_spread_bps", "peak_hawkes", "adverse_l1_min_usd",
    "adverse_l1_collapse_ratio", "same_side_l1_collapse_ratio", "monotonic_adverse_ticks_frac",
)


def _p10_50_90(vals: list[float]) -> dict[str, Any]:
    sv = sorted(vals)
    if not sv:
        return {"n": 0, "p10": None, "p50": None, "p90": None}
    def qv(q: float) -> float:
        p = q * (len(sv) - 1)
        lo, hi = int(p), min(int(p) + 1, len(sv) - 1)
        return sv[lo] * (1.0 - (p - lo)) + sv[hi] * (p - lo)
    return {"n": len(sv), "p10": qv(0.10), "p50": qv(0.50), "p90": qv(0.90)}


def _auroc(pos: list[float], neg: list[float]) -> dict[str, float | None]:
    if not pos or not neg:
        return {"auroc": None, "auroc_abs": None}
    wins = sum(1.0 if p > n else (0.5 if p == n else 0.0) for p in pos for n in neg)
    auc = wins / (len(pos) * len(neg))
    return {"auroc": auc, "auroc_abs": max(auc, 1.0 - auc)}


def _scan_1m(
    rec: dict[str, Any], market_1m: dict[str, dict[str, Any]], end_p: int | None, need: tuple[int, ...]
) -> dict[int, int]:
    found: dict[int, int] = {}
    mkt, ep = market_1m.get(rec["symbol"]), int(rec["entry_price_e8"])
    if not need or not mkt or ep <= 0:
        return found
    pulses, is_long = mkt["pulses"], rec["side"] == "Long"
    i0 = bisect_left(pulses, rec["entry_pulse"])
    i1 = bisect_right(pulses, end_p) if end_p is not None else len(pulses)
    prices, ts_arr, entry_ts, pending = (mkt["low_e8"] if is_long else mkt["high_e8"]), mkt["ts_ms"], rec["entry_ts_ms"], list(need)
    for idx in range(i0, i1):
        px = int(prices[idx])
        adv_e8 = (ep - px) if is_long else (px - ep)
        if adv_e8 <= 0:
            continue
        adv_num, ts_val, still = adv_e8 * 10_000, max(int(ts_arr[idx]), entry_ts), []
        for x in pending:
            if adv_num >= x * ep:
                found[x] = ts_val
            else:
                still.append(x)
        if not still:
            break
        pending = still
    return found


def _resolve_closed_ms(t: dict[str, Any], market_1m: dict[str, dict[str, Any]], prov: Counter[str]) -> dict[int, int]:
    raw_ms = t.get("drawdown_milestones_ms") or {}
    ms = {x: int(raw_ms[x]) for x in MILESTONES if x in raw_ms}
    prov["1s"] += len(ms)
    mae, is_liq = float(t.get("mae_bps") or 0.0), t["exit_reason"] == "IsolatedLiquidation"
    missing = tuple(x for x in MILESTONES if x not in ms and (is_liq or mae >= x))
    if missing:
        for x, ts_val in _scan_1m(t, market_1m, t["close_pulse"], missing).items():
            ms[x] = ts_val
            prov["1m_backfill"] += 1
    if is_liq:
        ms[1945] = int(t["close_ts_ms"])
        prov["liq_close"] += 1
        nxt = ms[1945]
        for x in reversed(MILESTONES):
            if x in ms:
                nxt = min(nxt, ms[x])
            else:
                ms[x] = nxt
                prov["inferred_monotone"] += 1
    return ms


def _best_recovery_after_500(t: dict[str, Any], t500: int, market_1m: dict[str, dict[str, Any]]) -> float:
    ep, best_px, is_long = int(t["entry_price_e8"]), int(t["close_price_e8"]), t["side"] == "Long"
    mkt = market_1m.get(t["symbol"])
    if mkt and ep > 0:
        idx500 = bisect_left(mkt["ts_ms"], t500)
        i_end = bisect_right(mkt["pulses"], t["close_pulse"])
        fav = mkt["high_e8"] if is_long else mkt["low_e8"]
        for idx in range(idx500 + 1, i_end):
            px = int(fav[idx])
            if (is_long and px > best_px) or (not is_long and px < best_px):
                best_px = px
    return 500.0 - ((ep - best_px) if is_long else (best_px - ep)) * 10_000.0 / ep


def _fin_cell(c: Counter[str]) -> dict[str, Any]:
    n = c["crossed"]
    return {"n_crossed": n, "n_liq": c["liq"], "n_survived_tp": c["tp"], "n_still_open": c["open"],
            "n_other_closed": c["other"], "p_liq_lo": (c["liq"] / n) if n else None,
            "p_liq_hi": ((c["liq"] + c["open"]) / n) if n else None}


def _analyze_cohort(
    closed_rows: list[tuple[dict[str, Any], dict[int, int]]],
    open_rows: list[tuple[dict[str, Any], dict[int, int]]],
    market_1m: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    cross = {x: Counter() for x in (500, 945)}
    spd = {x: {b: Counter() for b in SPD_BUCKETS} for x in (500, 945)}
    age = {x: {b: Counter() for b in AGE_BUCKETS} for x in (500, 945)}
    liq_legs: dict[tuple[int, int], list[int]] = defaultdict(list)
    tp_legs: dict[tuple[int, int], list[int]] = defaultdict(list)
    w500_min, w945_min, rec_liq, rec_tp = [], [], [], []
    le600: Counter[str] = Counter()

    def _rec(ms: dict[int, int], t0: int, oc: str) -> None:
        for x in (500, 945):
            if x in ms:
                dt = max(0, ms[x] - t0)
                sb = "fast_le_15m" if dt <= 900_000 else ("mid_15m_2h" if dt <= 7_200_000 else "slow_gt_2h")
                ab = "lt_1h" if dt < 3_600_000 else ("1h_to_8h" if dt <= 28_800_000 else "gt_8h")
                for cell in (cross[x], spd[x][sb], age[x][ab]):
                    cell["crossed"] += 1
                    cell[oc] += 1
        if 500 in ms and (ms[500] - t0) <= 600_000:
            le600[oc] += 1

    for t, ms in closed_rows:
        er, t0 = t["exit_reason"], int(t["entry_ts_ms"])
        oc = "liq" if er == "IsolatedLiquidation" else ("tp" if er == "TakeProfitSv" else "other")
        _rec(ms, t0, oc)
        if oc in ("liq", "tp"):
            pts = {0: t0, **ms}
            spec, tgt = (LIQ_LEGS, liq_legs) if oc == "liq" else (TP_LEGS, tp_legs)
            for a, b in spec:
                if a in pts and b in pts:
                    tgt[(a, b)].append(max(0, pts[b] - pts[a]))
            if 500 in ms:
                (rec_liq if oc == "liq" else rec_tp).append(_best_recovery_after_500(t, ms[500], market_1m))
            if oc == "liq" and 500 in ms:
                w500_min.append(max(0, ms[1945] - ms[500]) / 60_000.0)
            if oc == "liq" and 945 in ms:
                w945_min.append(max(0, ms[1945] - ms[945]) / 60_000.0)
    for p, ms in open_rows:
        _rec(ms, int(p["entry_ts_ms"]), "open")

    def _legs(spec: tuple[tuple[int, int], ...], durs: dict[tuple[int, int], list[int]]) -> dict[str, Any]:
        out = {}
        for a, b in spec:
            ms_l = durs[(a, b)]
            s = _p10_50_90([v / 60_000.0 for v in ms_l])
            vels = [float(b - a) / max(v / 60_000.0, 1.0 / 60.0) for v in ms_l]
            s["median_vel_bps_per_min"] = statistics.median(vels) if vels else None
            out[f"{a}->{b}"] = s
        return out

    def _warn(vals_m: list[float]) -> dict[str, Any]:
        r = _p10_50_90(vals_m)
        r.update({"lt_15m": sum(1 for v in vals_m if v < 15.0),
                  "15m_to_2h": sum(1 for v in vals_m if 15.0 <= v <= 120.0),
                  "gt_2h": sum(1 for v in vals_m if v > 120.0)})
        return r

    cohorts_out, cond_out = {}, {}
    for x in (500, 945):
        c = _fin_cell(cross[x])
        c["conservation_ok"] = c["n_crossed"] == c["n_liq"] + c["n_survived_tp"] + c["n_still_open"] + c["n_other_closed"]
        cohorts_out[str(x)] = c
        cond_out[str(x)] = {"overall": _fin_cell(cross[x]), "by_arrival_speed_0_to_X": {k: _fin_cell(v) for k, v in spd[x].items()}, "by_trade_age_at_X": {k: _fin_cell(v) for k, v in age[x].items()}}
    return {
        "n_closed_total": len(closed_rows), "n_open_total": len(open_rows), "cohorts_crossing": cohorts_out,
        "legs_liq": _legs(LIQ_LEGS, liq_legs), "legs_survived_tp": _legs(TP_LEGS, tp_legs),
        "warning_times_liq": {"t_500_to_liq_min": _warn(w500_min), "t_945_to_liq_min": _warn(w945_min), "crossed_0_to_500_le_600s": {"liq": le600["liq"], "survived_tp": le600["tp"], "still_open": le600["open"], "other_closed": le600["other"], "total": sum(le600.values())}},
        "post_mortem_non_causal_recovery_after_500": {"LIQ": _p10_50_90(rec_liq), "SURVIVED_TP": _p10_50_90(rec_tp)},
        "conditional_p_liq": cond_out}


def _extract_flight_features(ev: dict[str, Any]) -> dict[str, float]:
    trig = int(ev["trigger_ts_ms"])
    samples = [s for s in ev["samples"] if int(s["ts_ms"]) <= trig]
    is_long = ev["side"] == "Long"
    sgn, s_end = (-1.0 if is_long else 1.0), samples[-1]
    end_ts = int(s_end["ts_ms"])
    adv_k, oth_k = ("bid_l1_usd", "ask_l1_usd") if is_long else ("ask_l1_usd", "bid_l1_usd")
    basis_end = (s_end["mark_e8"] - s_end["mid_e8"]) * 10_000.0 / s_end["mid_e8"]
    bid_e, ask_e = float(s_end["bid_l1_usd"]), float(s_end["ask_l1_usd"])
    feats: dict[str, float] = {
        "basis_bps_end": basis_end, "adverse_basis_bps_end": basis_end * sgn,
        "l1_imbalance_end": ((bid_e - ask_e) / (bid_e + ask_e) * sgn) if (bid_e + ask_e) > 0.0 else 0.0,
    }
    for w in WINDOWS_S:
        win = [s for s in samples if int(s["ts_ms"]) >= end_ts - w * 1000]
        s0, sfx = win[0], f"_{w}s"
        b0 = (s0["mark_e8"] - s0["mid_e8"]) * 10_000.0 / s0["mid_e8"]
        buy_s, sell_s = sum(float(s["buy_vol_usd"]) for s in win), sum(float(s["sell_vol_usd"]) for s in win)
        adv_s, oth_s = float(s0[adv_k]), float(s0[oth_k])
        ticks = sum(1 for i in range(1, len(win))
                    if (is_long and int(win[i]["mid_e8"]) < int(win[i - 1]["mid_e8"]))
                    or (not is_long and int(win[i]["mid_e8"]) > int(win[i - 1]["mid_e8"])))
        adv_min = min(float(s[adv_k]) for s in win)
        feats.update({f"adverse_delta_mid{sfx}": (s_end["mid_e8"] - s0["mid_e8"]) * 10_000.0 / s0["mid_e8"] * sgn,
                      f"adverse_delta_mark{sfx}": (s_end["mark_e8"] - s0["mark_e8"]) * 10_000.0 / s0["mark_e8"] * sgn,
                      f"basis_widening{sfx}": abs(basis_end) - abs(b0),
                      f"adverse_ofi{sfx}": ((buy_s - sell_s) / (buy_s + sell_s) * sgn) if (buy_s + sell_s) > 0.0 else 0.0,
                      f"peak_sigma{sfx}": max(float(s["sigma_bps"]) for s in win), f"peak_spread_bps{sfx}": max(float(s["spread_bps"]) for s in win),
                      f"peak_hawkes{sfx}": max(float(s["hawkes_rho"]) for s in win), f"adverse_l1_min_usd{sfx}": adv_min,
                      f"adverse_l1_collapse_ratio{sfx}": adv_min / max(adv_s, 1e-9), f"adverse_l1_end_ratio{sfx}": float(s_end[adv_k]) / max(adv_s, 1e-9),
                      f"same_side_l1_collapse_ratio{sfx}": float(s_end[oth_k]) / max(oth_s, 1e-9), f"other_l1_min_ratio{sfx}": min(float(s[oth_k]) for s in win) / max(oth_s, 1e-9),
                      f"monotonic_adverse_ticks_frac{sfx}": ticks / (len(win) - 1) if len(win) > 1 else 0.0})
    for k in BASE_60S_ALIASES:
        feats[k] = feats[f"{k}_60s"]
    return feats


def _build_part2(
    snap: dict[str, Any], trade_by_key: dict[tuple[str, str, int], dict[str, Any]],
    open_by_key: dict[tuple[str, str, int], dict[str, Any]], closed_ms: dict[str, dict[int, int]],
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    nl_events = [e for e in snap["flight_events"] if e["event_type"] == "near_liq_10pct"]
    liq_events = [e for e in snap["flight_events"] if e["event_type"] == "isolated_liquidation"]
    outcomes, open_nl, nl_by_tstr, liq_by_tstr = Counter(), 0, {}, {}
    by_oc: dict[str, list[tuple[dict[str, Any], dict[str, float]]]] = defaultdict(list)
    nl_by_ass: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)

    def _m_trade(ev: dict[str, Any]) -> dict[str, Any] | None:
        t = trade_by_key.get((ev["arm"], ev["tier"], ev["trade_id"]))
        return t if (t and t["symbol"] == ev["symbol"] and t["entry_ts_ms"] <= ev["trigger_ts_ms"] <= t["close_ts_ms"]) else None

    for ev in nl_events:
        nl_by_ass[(ev["arm"], ev["symbol"], ev["side"])].append(ev)
        feats, t = _extract_flight_features(ev), _m_trade(ev)
        tstr = f"{ev['arm']}|{ev['tier']}|{ev['trade_id']}"
        if t:
            er = t["exit_reason"]
            oc = "LED_TO_LIQ" if er == "IsolatedLiquidation" else ("SURVIVED_TP" if er == "TakeProfitSv" else "OTHER_CLOSED")
            nl_by_tstr[tstr] = feats
        else:
            p = open_by_key.get((ev["arm"], ev["tier"], ev["trade_id"]))
            is_open = bool(p and p["symbol"] == ev["symbol"] and p["entry_ts_ms"] <= ev["trigger_ts_ms"])
            oc, open_nl = ("STILL_OPEN", open_nl + 1) if is_open else ("UNMATCHED", open_nl)
        outcomes[oc] += 1
        by_oc[oc].append((ev, feats))

    liq_feats = []
    for ev in liq_events:
        feats, t = _extract_flight_features(ev), _m_trade(ev)
        liq_feats.append(feats)
        if t:
            liq_by_tstr[f"{ev['arm']}|{ev['tier']}|{ev['trade_id']}"] = feats

    fkeys = sorted(by_oc["LED_TO_LIQ"][0][1].keys()) if by_oc["LED_TO_LIQ"] else []
    liq_r, tp_r = by_oc["LED_TO_LIQ"], by_oc["SURVIVED_TP"]
    liq_ex, tp_ex = [f for e, f in liq_r if e["symbol"] != "EDENUSDT"], [f for e, f in tp_r if e["symbol"] != "EDENUSDT"]

    gap: dict[str, Counter[str]] = {"All11": Counter(), "F3": Counter()}
    gap_kind_by_tstr: dict[str, str] = {}
    for t in snap["trades"]:
        if t["exit_reason"] != "IsolatedLiquidation":
            continue
        tstr, tags = f"{t['arm']}|{t['tier']}|{t['trade_id']}", []
        if tstr in nl_by_tstr:
            kind = "with_same_trade_near_liq"
        else:
            peers = [p for p in nl_by_ass.get((t["arm"], t["symbol"], t["side"]), []) if p["tier"] != t["tier"]]
            liq_ts, t945 = int(t["close_ts_ms"]), int(closed_ms[tstr].get(945, int(t["close_ts_ms"])))
            in_945 = any(t945 - 300_000 <= p["trigger_ts_ms"] <= t945 + 300_000 for p in peers)
            tags = [tg for tg, ok in (
                ("suppressed_within_liq_300s", any(liq_ts - 300_000 <= p["trigger_ts_ms"] <= liq_ts for p in peers)),
                ("suppressed_within_t945_300s", in_945),
                ("suppressed_within_trade_life", any(t["entry_ts_ms"] <= p["trigger_ts_ms"] <= liq_ts for p in peers)),
            ) if ok]
            kind = "suppressed_by_300s_intertier_dedup" if in_945 else "true_direct_jump_no_near_liq"
        for tg in [kind, *tags]:
            gap["All11"][tg] += 1
            if t["is_f3"]:
                gap["F3"][tg] += 1
        gap_kind_by_tstr[tstr] = kind
    flags = {
        tstr: {"has_near_liq": tstr in nl_by_tstr,
               "near_liq_gap_kind": gap_kind_by_tstr.get(tstr, "with_same_trade_near_liq" if tstr in nl_by_tstr else None),
               "l1_asymmetry_flag": any(f["l1_imbalance_end"] > 0.30 or f["adverse_l1_collapse_ratio"] < 0.50 for f in evs),
               "basis_ofi_div_flag": any(f["adverse_ofi_60s"] > 0.30 or abs(f["basis_bps_end"]) > 15.0 for f in evs)}
        for t in snap["trades"] for tstr in [f"{t['arm']}|{t['tier']}|{t['trade_id']}"]
        for evs in [[f for f in (nl_by_tstr.get(tstr), liq_by_tstr.get(tstr)) if f is not None]]
    }
    return {"n_near_liq_total": len(nl_events), "n_isolated_liq_flight_total": len(liq_events),
            "n_open_positions_with_near_liq": open_nl, "near_liq_outcomes": dict(outcomes),
            "near_liq_features_by_outcome": {oc: {k: _p10_50_90([f[k] for _, f in rows]) for k in fkeys} for oc, rows in by_oc.items()},
            "near_liq_auroc_global": {k: _auroc([f[k] for _, f in liq_r], [f[k] for _, f in tp_r]) for k in fkeys},
            "near_liq_auroc_ex_eden": {"n_liq_ex_eden": len(liq_ex), "n_tp_ex_eden": len(tp_ex), "features": {k: _auroc([f[k] for f in liq_ex], [f[k] for f in tp_ex]) for k in fkeys}},
            "isolated_liq_flight_features": {k: _p10_50_90([f[k] for f in liq_feats]) for k in fkeys},
            "gap_audit": {k: dict(v) for k, v in gap.items()}}, flags


def run_mod_c(snap: dict[str, Any]) -> dict[str, Any]:
    """Run Module C: Intratrade Kinematics & 1 Hz Blackbox Radiography."""
    market_1m, prov_c, prov_o = snap["market_1m"], Counter(), Counter()
    closed_pairs, open_pairs, closed_ms, trade_kinematics, trade_by_key, open_by_key = [], [], {}, {}, {}, {}
    for t in snap["trades"]:
        k = (t["arm"], t["tier"], t["trade_id"])
        trade_by_key[k], tstr = t, f"{k[0]}|{k[1]}|{k[2]}"
        ms = _resolve_closed_ms(t, market_1m, prov_c)
        closed_ms[tstr] = ms
        closed_pairs.append((t, ms))
        t0, c500, c945, is_liq = int(t["entry_ts_ms"]), 500 in ms, 945 in ms, t["exit_reason"] == "IsolatedLiquidation"
        t_0_500_s = ((ms[500] - t0) / 1000.0) if c500 else None
        trade_kinematics[tstr] = {"crossed_500": c500, "crossed_945": c945, "t_0_to_500_s": t_0_500_s,
                                  "t_500_to_liq_min": ((ms[1945] - ms[500]) / 60_000.0) if (is_liq and c500) else None,
                                  "t_945_to_liq_min": ((ms[1945] - ms[945]) / 60_000.0) if (is_liq and c945) else None,
                                  "crossed_500_le_600s": bool(c500 and t_0_500_s is not None and t_0_500_s <= 600.0)}
    for p in snap["open_positions"]:
        open_by_key[(p["arm"], p["tier"], p["trade_id"])] = p
        ms = _scan_1m(p, market_1m, None, MILESTONES)
        prov_o["1m_scan"] += len(ms)
        open_pairs.append((p, ms))
    part1 = {
        "milestone_provenance": {"closed": dict(prov_c), "open": dict(prov_o)},
        "F3": _analyze_cohort([(t, m) for t, m in closed_pairs if t["is_f3"]], [(p, m) for p, m in open_pairs if p["is_f3"]], market_1m),
        "Cycle_Fortress": _analyze_cohort([(t, m) for t, m in closed_pairs if t["is_cycle_or_fortress"]], [(p, m) for p, m in open_pairs if p["is_cycle_or_fortress"]], market_1m),
    }
    part2, flight_flags = _build_part2(snap, trade_by_key, open_by_key, closed_ms)
    return {"part1_drawdown_ladder": part1, "trade_kinematics": trade_kinematics,
            "part2_flight_blackbox_60s": part2, "flight_flags_by_trade": flight_flags,
            "audit_metadata": {"k_budget_spent": 0, "thresholds_proposed": []}}
