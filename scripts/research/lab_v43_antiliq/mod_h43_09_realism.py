"""H43-09 Strategic Gate: Paper vs Live Realism (Hold Decomposition & Bounded L1 Audit)."""

from __future__ import annotations

import bisect
import math
from pathlib import Path
from typing import Any

try:
    from . import common_antiliq as ca
except ImportError:  # pragma: no cover
    import common_antiliq as ca

_HOLD_THRESHOLDS: tuple[tuple[str, int], ...] = (
    ("lt_1s", ca.NS_PER_SEC), ("lt_2s", 2 * ca.NS_PER_SEC), ("lt_5s", 5 * ca.NS_PER_SEC),
)
_ALL_11_ARMS: tuple[str, ...] = tuple(ca.ARM_DIR_BY_NAME.keys())
_ARM_GROUPS: dict[str, tuple[str, ...]] = {
    "F3": ca.F3_ARMS, "M1FortressV3": ("M1FortressV3",), "M4FortressV3": ("M4FortressV3",),
    "V1": ca.V1_ARMS, "V2": ca.V2_ARMS, "Ref": ca.REF_ARMS, "M3": ca.M3_ARMS, "ALL_11": _ALL_11_ARMS,
}
_UNIVERSES: dict[str, tuple[str, ...]] = {
    "M1": ("M1Ref", "M1CycleV1", "M1CycleV2", "M1FortressV3"),
    "M4": ("M4Ref", "M4CycleV1", "M4CycleV2", "M4FortressV3"),
    "M3": ca.M3_ARMS, "F3": ca.F3_ARMS,
}


def _entry_ts_ns(trade: dict[str, Any]) -> int:
    """Return exact integer nanosecond entry timestamp."""
    return int(trade["entry_ts_ns"]) if trade.get("entry_ts_ns") is not None else int(trade["first_fill_ts_ns"])


def _hold_ns(trade: dict[str, Any]) -> int:
    """Compute exact integer nanosecond hold duration."""
    return int(trade["close_ts_ns"]) - _entry_ts_ns(trade)


def _sorted_quantile(sorted_vals: list[float], q: float) -> float:
    """Compute interpolated quantile on a pre-sorted list."""
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return round(sorted_vals[0], 4)
    pos = q * (len(sorted_vals) - 1)
    lo, hi = int(math.floor(pos)), int(math.ceil(pos))
    return round(sorted_vals[lo] * (1.0 - (pos - lo)) + sorted_vals[hi] * (pos - lo), 4)


def _lookup_l1_e8(
    trade: dict[str, Any], ts_list: list[int], bid_map: dict[str, list[int]], ask_map: dict[str, list[int]]
) -> int:
    """Lookup bounded 1m L1 notional (min_bid for Long, min_ask for Short) at entry."""
    if not ts_list:
        return 0
    idx = min(len(ts_list) - 1, bisect.bisect_left(ts_list, _entry_ts_ns(trade)))
    if idx < 0:
        return 0
    side, sym = str(trade.get("side", "")), str(trade.get("symbol", ""))
    seq = bid_map.get(sym, ()) if side == "Long" else (ask_map.get(sym, ()) if side == "Short" else ())
    val = int(seq[idx]) if idx < len(seq) else 0
    if val <= 0 and idx > 0 and (idx - 1) < len(seq):
        val = int(seq[idx - 1])
    return val


def compute_hold_decomposition(
    trades: list[dict[str, Any]], open_positions: list[dict[str, Any]]
) -> dict[str, Any]:
    """Decompose realized/MTM PnL across hold duration cutoffs with exact E8 conservation."""
    bw: dict[tuple[str, str], int] = {}
    br: dict[tuple[str, str], int] = {}
    rw: dict[str, dict[tuple[str, str], int]] = {k: {} for k, _ in _HOLD_THRESHOLDS}
    rr: dict[str, dict[tuple[str, str], int]] = {k: {} for k, _ in _HOLD_THRESHOLDS}
    excl_cnt: dict[str, int] = {k: 0 for k, _ in _HOLD_THRESHOLDS}
    excl_e8: dict[str, int] = {k: 0 for k, _ in _HOLD_THRESHOLDS}
    k_drift: dict[str, int] = {k: 0 for k, _ in _HOLD_THRESHOLDS}
    b_drift = realized_e8 = 0

    for t in trades:
        at = (str(t.get("arm", "")), str(t.get("tier", "Tier100")))
        icap = ca.INIT_CAP_E8.get(at[1], 100 * ca.E8)
        if at not in bw:
            bw[at], br[at] = icap, 0
            for k, _ in _HOLD_THRESHOLDS:
                rw[k][at], rr[k][at] = icap, 0
        net = int(t["net_e8"])
        realized_e8 += net
        bw[at] += net
        br[at] += net
        b_drift = max(b_drift, abs(ca.check_e8_drift(icap, bw[at], 0, br[at])))
        h_ns = _hold_ns(t)
        for k, thr_ns in _HOLD_THRESHOLDS:
            if h_ns < thr_ns:
                excl_cnt[k] += 1
                excl_e8[k] += net
            else:
                rw[k][at] += net
                rr[k][at] += net
            k_drift[k] = max(k_drift[k], abs(ca.check_e8_drift(icap, rw[k][at], 0, rr[k][at])))

    trades_cnt = len(trades)
    open_upnl_e8 = sum(int(p.get("upnl_e8", 0)) for p in open_positions)
    mtm_total_e8 = realized_e8 + open_upnl_e8
    out: dict[str, Any] = {
        "trades_cnt": trades_cnt, "realized_net_e8": realized_e8, "realized_net_usd": ca.e8_to_usd(realized_e8),
        "open_cnt": len(open_positions), "open_upnl_e8": open_upnl_e8, "open_upnl_usd": ca.e8_to_usd(open_upnl_e8),
        "mtm_total_e8": mtm_total_e8, "mtm_total_usd": ca.e8_to_usd(mtm_total_e8),
        "max_abs_drift_e8": max([b_drift] + list(k_drift.values())),
    }
    for k, _ in _HOLD_THRESHOLDS:
        ec, re = excl_cnt[k], excl_e8[k]
        rem_real = realized_e8 - re
        rem_mtm = rem_real + open_upnl_e8
        out[k] = {
            "excluded_cnt": ec, "excluded_pct": round((100.0 * ec / trades_cnt) if trades_cnt > 0 else 0.0, 4),
            "removed_pnl_e8": re, "removed_pnl_usd": ca.e8_to_usd(re),
            "remaining_trades_cnt": trades_cnt - ec,
            "remaining_realized_e8": rem_real, "remaining_realized_usd": ca.e8_to_usd(rem_real),
            "remaining_mtm_e8": rem_mtm, "remaining_mtm_usd": ca.e8_to_usd(rem_mtm),
            "max_abs_drift_e8": max(b_drift, k_drift[k]),
        }
    return out


def compute_l1_liquidity_audit(
    trades: list[dict[str, Any]], open_positions: list[dict[str, Any]], timeline: dict[str, Any]
) -> dict[str, Any]:
    """Audit clip-to-L1 size ratios and conservative E8 MTM liquidity stress scenarios."""
    ts_list: list[int] = timeline.get("ts_ns", [])
    bid_map: dict[str, list[int]] = timeline.get("min_bid_l1_e8", {})
    ask_map: dict[str, list[int]] = timeline.get("min_ask_l1_e8", {})
    ratios: list[float] = []
    valid_l1_cnt = l1_miss_cnt = clip_gt_cnt = ex1_rem_cnt = 0
    base_real = pr_real = slip_real = ex1_slip_real = max_drift = 0
    w: list[dict[tuple[str, str], int]] = [{}, {}, {}, {}]
    r: list[dict[tuple[str, str], int]] = [{}, {}, {}, {}]

    for t in trades:
        at = (str(t.get("arm", "")), str(t.get("tier", "Tier100")))
        icap = ca.INIT_CAP_E8.get(at[1], 100 * ca.E8)
        if at not in w[0]:
            for s_idx in range(4):
                w[s_idx][at], r[s_idx][at] = icap, 0
        net = int(t["net_e8"])
        clip_e8 = ca.div_trunc(abs(int(t["entry_px_e8"])) * abs(int(t["qty_e8"])), ca.E8)
        l1_e8 = _lookup_l1_e8(t, ts_list, bid_map, ask_map)
        if l1_e8 > 0:
            valid_l1_cnt += 1
            ratios.append(float(clip_e8) / float(l1_e8))
            if clip_e8 > l1_e8:
                clip_gt_cnt += 1
                pr_net = ca.div_trunc(net * l1_e8, clip_e8)
                slip_net = net - ca.div_trunc((clip_e8 - l1_e8) * 5, 10_000)
            else:
                pr_net, slip_net = net, net
        else:
            l1_miss_cnt += 1
            pr_net, slip_net = net, net

        base_real += net
        pr_real += pr_net
        slip_real += slip_net
        for s_idx, delta in ((0, net), (1, pr_net), (2, slip_net)):
            w[s_idx][at] += delta
            r[s_idx][at] += delta
        if _hold_ns(t) >= ca.NS_PER_SEC:
            ex1_rem_cnt += 1
            ex1_slip_real += slip_net
            w[3][at] += slip_net
            r[3][at] += slip_net
        for s_idx in range(4):
            max_drift = max(max_drift, abs(ca.check_e8_drift(icap, w[s_idx][at], 0, r[s_idx][at])))

    ratios.sort()
    open_upnl_e8 = sum(int(p.get("upnl_e8", 0)) for p in open_positions)
    pr_mtm, slip_mtm, ex1_slip_mtm = pr_real + open_upnl_e8, slip_real + open_upnl_e8, ex1_slip_real + open_upnl_e8
    return {
        "trades_cnt": len(trades), "open_cnt": len(open_positions),
        "valid_l1_cnt": valid_l1_cnt, "l1_zero_or_missing_cnt": l1_miss_cnt, "clip_gt_l1_cnt": clip_gt_cnt,
        "pct_clip_gt_l1": round((100.0 * clip_gt_cnt / valid_l1_cnt) if valid_l1_cnt > 0 else 0.0, 4),
        "ratio_p50": _sorted_quantile(ratios, 0.50), "ratio_p90": _sorted_quantile(ratios, 0.90),
        "ratio_max": round(ratios[-1], 4) if ratios else 0.0,
        "baseline_realized_e8": base_real, "baseline_realized_usd": ca.e8_to_usd(base_real),
        "open_upnl_e8": open_upnl_e8, "open_upnl_usd": ca.e8_to_usd(open_upnl_e8),
        "baseline_mtm_e8": base_real + open_upnl_e8, "baseline_mtm_usd": ca.e8_to_usd(base_real + open_upnl_e8),
        "pro_rata_l1_cap_realized_e8": pr_real, "pro_rata_l1_cap_realized_usd": ca.e8_to_usd(pr_real),
        "pro_rata_l1_cap_mtm_e8": pr_mtm, "pro_rata_l1_cap_mtm_usd": ca.e8_to_usd(pr_mtm),
        "excess_slip_5bps_realized_e8": slip_real, "excess_slip_5bps_realized_usd": ca.e8_to_usd(slip_real),
        "excess_slip_5bps_mtm_e8": slip_mtm, "excess_slip_5bps_mtm_usd": ca.e8_to_usd(slip_mtm),
        "ex_1s_remaining_cnt": ex1_rem_cnt,
        "ex_1s_and_excess_slip_5bps_realized_e8": ex1_slip_real,
        "ex_1s_and_excess_slip_5bps_realized_usd": ca.e8_to_usd(ex1_slip_real),
        "ex_1s_and_excess_slip_5bps_mtm_e8": ex1_slip_mtm,
        "ex_1s_and_excess_slip_5bps_mtm_usd": ca.e8_to_usd(ex1_slip_mtm),
        "max_abs_drift_e8": max_drift,
    }


def decide_h43_09_provisional_verdict(
    f3_global_hold: dict[str, Any], f3_ex_eden_hold: dict[str, Any], f3_global_l1: dict[str, Any]
) -> dict[str, Any]:
    """Deterministic provisional H43-09 realism gate verdict (final deferred to 168h EOF)."""
    g_rem_mtm = float(f3_global_hold["lt_1s"]["remaining_mtm_usd"])
    ex_rem_mtm = float(f3_ex_eden_hold["lt_1s"]["remaining_mtm_usd"])
    g_excl_pct = float(f3_global_hold["lt_1s"]["excluded_pct"])
    ex1_slip_mtm = float(f3_global_l1["ex_1s_and_excess_slip_5bps_mtm_usd"])
    pct_gt_l1 = float(f3_global_l1["pct_clip_gt_l1"])
    crit_mtm, crit_excl = (g_rem_mtm <= 0.0 and ex_rem_mtm <= 0.0), (g_excl_pct >= 25.0)
    pass_all = g_rem_mtm > 0.0 and ex_rem_mtm > 0.0 and ex1_slip_mtm > 0.0 and g_excl_pct < 10.0 and pct_gt_l1 < 50.0
    if crit_mtm or crit_excl:
        verdict = "CRITICAL_RED_FLAG"
        rationale = f"Provisional red flag: F3 <1s rem MTM (Global=${g_rem_mtm:.2f}, Ex-EDEN=${ex_rem_mtm:.2f}), <1s={g_excl_pct:.2f}%. Final decision deferred to 168h EOF."
    elif pass_all:
        verdict = "PASS_PROVISIONAL"
        rationale = f"Provisional pass: F3 <1s+5bps MTM=${ex1_slip_mtm:.2f}, <1s={g_excl_pct:.2f}%, clip>L1={pct_gt_l1:.2f}%. Final decision deferred to 168h EOF."
    else:
        verdict = "BORDERLINE_WAIT_168H"
        rationale = f"Borderline provisional: F3 <1s rem MTM (Global=${g_rem_mtm:.2f}, Ex-EDEN=${ex_rem_mtm:.2f}), <1s+5bps=${ex1_slip_mtm:.2f}, <1s={g_excl_pct:.2f}%, clip>L1={pct_gt_l1:.2f}%. Deferred to 168h EOF."
    return {
        "verdict": verdict, "final_decision_deferred_to_168h": True,
        "criteria": {
            "f3_global_lt_1s_remaining_mtm_usd": g_rem_mtm, "f3_ex_eden_lt_1s_remaining_mtm_usd": ex_rem_mtm,
            "f3_global_lt_1s_excluded_pct": g_excl_pct, "f3_global_ex_1s_and_excess_slip_5bps_mtm_usd": ex1_slip_mtm,
            "f3_global_pct_clip_gt_l1": pct_gt_l1, "critical_mtm_nonpos_both": crit_mtm,
            "critical_lt_1s_excluded_ge_25pct": crit_excl, "pass_all_thresholds": pass_all,
        },
        "rationale": rationale,
    }


def _eval_slice(
    trades_sub: list[dict[str, Any]], open_sub: list[dict[str, Any]], timeline: dict[str, Any]
) -> dict[str, Any]:
    """Compute Global and Ex-EDEN hold decomposition and L1 audit on a filtered slice."""
    ex_tr = [t for t in trades_sub if t.get("symbol") != "EDENUSDT"]
    ex_op = [p for p in open_sub if p.get("symbol") != "EDENUSDT"]
    return {
        "Global": {"hold": compute_hold_decomposition(trades_sub, open_sub), "l1": compute_l1_liquidity_audit(trades_sub, open_sub, timeline)},
        "Ex-EDEN": {"hold": compute_hold_decomposition(ex_tr, ex_op), "l1": compute_l1_liquidity_audit(ex_tr, ex_op, timeline)},
    }


def _max_drift_in_obj(obj: Any) -> int:
    """Recursively collect maximum max_abs_drift_e8 across nested report dictionaries."""
    if isinstance(obj, dict):
        md = int(obj["max_abs_drift_e8"]) if "max_abs_drift_e8" in obj else 0
        return max([md] + [_max_drift_in_obj(v) for v in obj.values()])
    if isinstance(obj, (list, tuple)):
        return max((_max_drift_in_obj(v) for v in obj), default=0)
    return 0


def run_h43_09_gate(
    vault_main: Path | str, oos_split_pulse: int | None = 4320, timeline_main: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Run H43-09 realism gate across arm groups, tiers, universes, and OOS segments."""
    vdir = ca.resolve_vault_dir(vault_main)
    timeline = timeline_main if timeline_main is not None else ca.load_minute_timeline(vdir)
    all_trades = ca.load_arm_trades(vdir, _ALL_11_ARMS)
    open_positions = list(ca.load_latest_state(vdir).get("open_positions", ()))

    def _slice_by(arms: tuple[str, ...], tier: str | None = None) -> dict[str, Any]:
        aset = set(arms)
        tr_sub = [t for t in all_trades if t.get("arm") in aset and (tier is None or t.get("tier") == tier)]
        op_sub = [p for p in open_positions if p.get("arm") in aset and (tier is None or p.get("tier") == tier)]
        return _eval_slice(tr_sub, op_sub, timeline)

    by_arm_group = {grp: _slice_by(arms) for grp, arms in _ARM_GROUPS.items()}
    by_tier_f3 = {tier: _slice_by(ca.F3_ARMS, tier) for tier in ca.TIERS_ORDER}
    by_tier_all11 = {tier: _slice_by(_ALL_11_ARMS, tier) for tier in ca.TIERS_ORDER}
    by_universe_l1 = {uni: _slice_by(arms) for uni, arms in _UNIVERSES.items()}
    f3_g, f3_ex = by_arm_group["F3"]["Global"], by_arm_group["F3"]["Ex-EDEN"]
    p_min, p_max = int(timeline.get("p_min", 0)), int(timeline.get("p_max", 0))

    out: dict[str, Any] = {
        "gate_id": "H43-09", "epistemic_tags": list(ca.EPISTEMIC_TAGS),
        "p_min": p_min, "p_max": p_max, "oos_split_pulse": int(oos_split_pulse) if oos_split_pulse is not None else None,
        "by_arm_group": by_arm_group, "by_tier_f3": by_tier_f3,
        "by_tier_all11": by_tier_all11, "by_universe_l1": by_universe_l1,
        "provisional_verdict": decide_h43_09_provisional_verdict(f3_g["hold"], f3_ex["hold"], f3_g["l1"]),
        "max_abs_drift_e8": 0,
    }
    if oos_split_pulse is not None and p_max > int(oos_split_pulse):
        f3_set, ts_list, pulses = set(ca.F3_ARMS), timeline.get("ts_ns", []), timeline.get("pulses", [])
        seg_tr: dict[str, list[dict[str, Any]]] = {"TRAIN_DEV": [], "BLIND_OOS": []}
        seg_op: dict[str, list[dict[str, Any]]] = {"TRAIN_DEV": [], "BLIND_OOS": []}
        for t in all_trades:
            if t.get("arm") in f3_set:
                sts = int(t["signal_ts_ns"]) if t.get("signal_ts_ns") is not None else _entry_ts_ns(t)
                seg_tr[ca.assign_segment(ca.pulse_for_ts(sts, ts_list, pulses), oos_split_pulse)].append(t)
        for p in open_positions:
            if p.get("arm") in f3_set:
                pts = int(p["entry_ts_ns"]) if p.get("entry_ts_ns") is not None else 0
                seg_op[ca.assign_segment(ca.pulse_for_ts(pts, ts_list, pulses), oos_split_pulse)].append(p)
        out["segments_f3"] = {seg: _eval_slice(seg_tr[seg], seg_op[seg], timeline) for seg in ("TRAIN_DEV", "BLIND_OOS")}

    out["max_abs_drift_e8"] = _max_drift_in_obj(out)
    ca.assert_no_nan_inf(out)
    return out
