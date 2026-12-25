"""Module D — Forward Counterfactual (market_1m) & Multi-Tier L5 Friction Stress (H43-09)."""

from __future__ import annotations

import bisect
import math
import statistics
from typing import Any

from . import E8, TIERS, TIER_W0_USD, VIP0_MAKER_BPS, VIP0_TAKER_BPS
from .loader_v431 import safe_float, safe_int

FLUSH_REASONS: frozenset[str] = frozenset({"CycleTargetFlush", "ManualCycleFlush"})
ACTIVE_SMALL_CYCLE_ARMS: tuple[str, ...] = (
    "M3Target01", "M3Manual", "M5HeavyTarget01", "M5Manual", "M4Target01", "M4Manual",
)
HORIZONS: tuple[tuple[str, int | None], ...] = (
    ("1h", 3_600_000_000_000), ("4h", 14_400_000_000_000), ("12h", 43_200_000_000_000), ("EOF", None),
)
SURVIVAL_TARGET_GRID: tuple[int, ...] = (2, 3, 5, 7, 10)
NS_1M, NS_8H = 60_000_000_000, 28_800_000_000_000
TP_REF_BPS, BE_DECAY_BPS = 12.0, 4.0
WORSE_500_BPS, L2A_STOP_BPS, LIQ_STOP_BPS = -500.0, -945.0, -1945.0


def _f(val: float) -> float: return val if math.isfinite(val) else 0.0
def _r(val: float, nd: int = 4) -> float: return round(_f(val), nd)
def _pct(num: int, den: int) -> float: return _r(100.0 * num / den, 2) if den > 0 else 0.0


def _quantile(vals: list[float], q: float) -> float:
    if not vals:
        return 0.0
    pos = max(0.0, min(1.0, q)) * (len(vals) - 1)
    lo = int(math.floor(pos))
    hi = min(len(vals) - 1, lo + 1)
    return _f(vals[lo] * (1.0 - (pos - lo)) + vals[hi] * (pos - lo))


def compute_leg_friction_bps(
    spread_bps: float, notional_usd: float, l5_usd: float, open_cnt: int,
) -> tuple[float, float, float]:
    """Return monotonic extra Taker slippage (E0, E1, E2) in bps beyond Paper BBO 5.5bp."""
    sp, not_u, l5_u = max(0.0, _f(float(spread_bps))), max(0.0, _f(float(notional_usd))), _f(float(l5_usd))
    mult = 1.0 + 0.15 * max(0, int(open_cnt) - 1)
    impact = (not_u / max(l5_u, 1.0)) if l5_u > 0.0 else min(not_u, 25.0)
    return (0.0, _f(0.5 * sp + 2.0 * impact), _f(1.0 * sp + 4.0 * impact * mult))


def _policy_net(st: str, tp: float, stop: float, cl: float, nu: float, fin: float, fnd: float) -> float:
    leg = (tp - VIP0_MAKER_BPS) if st == "tp" else ((stop if st == "stop" else cl) - VIP0_TAKER_BPS)
    return _f(nu * leg / 1e4 - fin - fnd)


def _sim_trade_horizons(tr: dict[str, Any], bars: list[dict[str, Any]], ts_list: list[int]) -> dict[str, dict[str, Any]]:
    """Walk forward strictly post-close on market_1m bars and snapshot 1h/4h/12h/EOF."""
    c_ts, hold_ns = safe_int(tr.get("close_ts_ns")), safe_int(tr.get("hold_ns"))
    entry, is_long = float(max(safe_int(tr.get("entry_px_e8")), 1)), str(tr.get("side") or "") == "Long"
    tp_own = (tp_raw if (tp_raw := safe_float(tr.get("tp_target_bps"), TP_REF_BPS)) > 0.0 else TP_REF_BPS)
    not_u, fin_u = safe_int(tr.get("filled_notional_e8")) / E8, safe_int(tr.get("fee_in_e8")) / E8
    fnd_u, act_u = safe_int(tr.get("funding_e8")) / E8, safe_int(tr.get("net_e8")) / E8
    exit_px = float(max(safe_int(tr.get("exit_px_e8")), 1))
    last_cl = ((exit_px / entry - 1.0) if is_long else (1.0 - exit_px / entry)) * 1e4
    start, last_ts = (bisect.bisect_left(ts_list, c_ts + NS_1M) if bars else 0), (bars[-1]["ts_ns"] if bars else c_ts)
    h_tp12 = h_be4 = open_8h = h_be8 = h_500 = h_945 = h_1945 = rev_b = be8_done = False
    st_no = st_l2a = "mtm"

    def _snap(full_h: bool) -> dict[str, Any]:
        lr_no = _policy_net(st_no, tp_own, LIQ_STOP_BPS, last_cl, not_u, fin_u, fnd_u)
        lr_l2 = _policy_net(st_l2a, tp_own, L2A_STOP_BPS, last_cl, not_u, fin_u, fnd_u)
        return {"full_h": full_h, "not_u": not_u, "act_u": act_u, "tp12": h_tp12, "tp_own": st_no == "tp",
                "be4": h_be4, "open_8h": open_8h, "be8": h_be8, "w500": h_500, "w945": h_945, "w1945": h_1945,
                "rev": rev_b, "rev_notp": rev_b and st_no != "tp",
                "lr_no": lr_no, "lr_l2": lr_l2, "d_no": act_u - lr_no, "d_l2": act_u - lr_l2}

    out, targets, t_idx = {}, [(k, (c_ts + h) if h is not None else last_ts) for k, h in HORIZONS], 0
    for idx in range(start, len(bars)):
        b = bars[idx]
        bts = b["ts_ns"]
        while t_idx < len(targets) - 1 and bts > targets[t_idx][1]:
            out[targets[t_idx][0]] = _snap(last_ts >= targets[t_idx][1])
            t_idx += 1
        hsp = 0.5 * max(0.0, safe_float(b.get("spread_bps")))
        if is_long:
            best, worst, last_cl = (b["high_mid_e8"] / entry - 1.0) * 1e4 - hsp, (b["low_mid_e8"] / entry - 1.0) * 1e4 - hsp, (b["close_mid_e8"] / entry - 1.0) * 1e4 - hsp
        else:
            best, worst, last_cl = (1.0 - b["low_mid_e8"] / entry) * 1e4 - hsp, (1.0 - b["high_mid_e8"] / entry) * 1e4 - hsp, (1.0 - b["close_mid_e8"] / entry) * 1e4 - hsp
        if not h_tp12:
            h_500, h_945, h_1945 = h_500 or (worst <= WORSE_500_BPS), h_945 or (worst <= L2A_STOP_BPS), h_1945 or (worst <= LIQ_STOP_BPS)
        if not h_1945:
            h_be4, h_tp12 = h_be4 or (best >= BE_DECAY_BPS), h_tp12 or (best >= TP_REF_BPS)
        if st_no == "mtm":
            rev_b = rev_b or (worst < 0.0)
            st_no = "stop" if worst <= LIQ_STOP_BPS else ("tp" if best >= tp_own else "mtm")
        if st_l2a == "mtm":
            st_l2a = "stop" if worst <= L2A_STOP_BPS else ("tp" if best >= tp_own else "mtm")
        if not be8_done:
            if worst <= LIQ_STOP_BPS or best >= tp_own:
                be8_done = True
            elif hold_ns + (bts - c_ts) >= NS_8H:
                open_8h = True
                if best >= BE_DECAY_BPS:
                    h_be8 = be8_done = True
    while t_idx < len(targets):
        hk, end_ts = targets[t_idx]
        out[hk] = _snap(True if hk == "EOF" else last_ts >= end_ts)
        t_idx += 1
    return out


def _aggregate_cf(per_trade: list[dict[str, dict[str, Any]]]) -> dict[str, Any]:
    n, by_h = len(per_trade), {}
    for hk, _ in HORIZONS:
        rows = [pt[hk] for pt in per_trade]
        tot_not, act_u = sum(r["not_u"] for r in rows), sum(r["act_u"] for r in rows)
        lr_no, lr_l2 = sum(r["lr_no"] for r in rows), sum(r["lr_l2"] for r in rows)
        d_no, d_l2 = sum(r["d_no"] for r in rows), sum(r["d_l2"] for r in rows)
        m_no = (sum(1e4 * r["d_no"] / max(r["not_u"], 1e-9) for r in rows) / n) if n else 0.0
        m_l2 = (sum(1e4 * r["d_l2"] / max(r["not_u"], 1e-9) for r in rows) / n) if n else 0.0
        o8, b8 = sum(int(r["open_8h"]) for r in rows), sum(int(r["be8"]) for r in rows)
        by_h[hk] = {
            "n_full_horizon": sum(int(r["full_h"]) for r in rows), "total_notional_usd": _r(tot_not, 2),
            "actual_net_usd": _r(act_u), "actual_net_bps": _r(1e4 * act_u / tot_not, 2) if tot_not > 0 else 0.0,
            "tp_12bp_pct": _pct(sum(int(r["tp12"]) for r in rows), n), "tp_own_pct": _pct(sum(int(r["tp_own"]) for r in rows), n),
            "be_4bp_any_pct": _pct(sum(int(r["be4"]) for r in rows), n),
            "open_at_8h_cnt": o8, "be_4bp_post8h_cnt": b8, "be_4bp_post8h_pct_of_open8h": _pct(b8, o8),
            "worse_500bp_pct": _pct(sum(int(r["w500"]) for r in rows), n),
            "worse_945bp_l2a_pct": _pct(sum(int(r["w945"]) for r in rows), n),
            "worse_1945bp_liq_pct": _pct(sum(int(r["w1945"]) for r in rows), n),
            "rev_below_entry_pct": _pct(sum(int(r["rev"]) for r in rows), n),
            "rev_below_and_no_tp_pct": _pct(sum(int(r["rev_notp"]) for r in rows), n),
            "let_run_no_l2a_usd": _r(lr_no), "delta_ev_no_l2a_usd": _r(d_no),
            "delta_ev_no_l2a_bps": _r(1e4 * d_no / tot_not, 2) if tot_not > 0 else 0.0, "mean_delta_ev_no_l2a_bps": _r(m_no, 2),
            "let_run_with_l2a_usd": _r(lr_l2), "delta_ev_with_l2a_usd": _r(d_l2),
            "delta_ev_with_l2a_bps": _r(1e4 * d_l2 / tot_not, 2) if tot_not > 0 else 0.0, "mean_delta_ev_with_l2a_bps": _r(m_l2, 2),
        }
    return {"n_trades": n, "by_horizon": by_h}


def _build_counterfactual(flushes: list[dict[str, Any]], m1: dict[str, list[dict[str, Any]]], ts_idx: dict[str, list[int]]) -> dict[str, Any]:
    sims, missing = [], 0
    for tr in flushes:
        sym = str(tr.get("symbol") or "")
        bars = m1.get(sym, [])
        missing += int(not bars)
        sims.append((tr, _sim_trade_horizons(tr, bars, ts_idx.get(sym, []))))
    univs = (("all_symbols", lambda t: True), ("ex_strkusdt", lambda t: t.get("symbol") != "STRKUSDT"),
             ("strkusdt_only", lambda t: t.get("symbol") == "STRKUSDT"))
    legs = (("all", lambda t: True), ("red", lambda t: safe_int(t.get("net_e8")) < 0),
            ("green", lambda t: safe_int(t.get("net_e8")) >= 0))
    return {
        "summary": {
            "total_flushed_trades": len(flushes), "red_legs": sum(safe_int(t.get("net_e8")) < 0 for t in flushes),
            "green_legs": sum(safe_int(t.get("net_e8")) >= 0 for t in flushes),
            "strkusdt_legs": sum(t.get("symbol") == "STRKUSDT" for t in flushes),
            "missing_market_1m_bars": missing,
            "delta_ev_sign_convention": "flush_actual_net_usd - counterfactual_let_run_net_usd (>0 flush helped; <0 flush destroyed EV)",
            "let_run_assumptions": "post-close 1m bars; half-spread bid/ask; Maker TP(-2bp) vs stop(-945bp L2A/-1945bp Liq -5.5bp) vs MTM(-5.5bp)",
        },
        "by_universe_and_leg": {
            u: {l: _aggregate_cf([s for t, s in sims if u_fn(t) and l_fn(t)]) for l, l_fn in legs} for u, u_fn in univs
        },
    }


def _agg_events(ers: list[dict[str, Any]]) -> tuple[float, float, float, float, float, float, float, float, int, int]:
    c1, c2 = sum(r["e1_u"] for r in ers), sum(r["e2_u"] for r in ers)
    ng0, ng1, ng2 = sum(r["ng0"] for r in ers), sum(r["ng1"] for r in ers), sum(r["ng2"] for r in ers)
    vl0, vl1, vl2 = sum(r["vl0"] for r in ers), sum(r["vl1"] for r in ers), sum(r["vl2"] for r in ers)
    return c1, c2, ng0, ng1, ng2, vl0, vl1, vl2, sum(r["ng1"] < 0.0 for r in ers), sum(r["ng2"] < 0.0 for r in ers)


def _build_l5_and_friction(
    dataset: dict[str, Any], flushes: list[dict[str, Any]], m1: dict[str, list[dict[str, Any]]], ts_idx: dict[str, list[int]],
) -> dict[str, Any]:
    tr_by_ev: dict[tuple[str, str, int], list[dict[str, Any]]] = {}
    for tr in flushes:
        tr_by_ev.setdefault((str(tr.get("arm") or ""), str(tr.get("tier") or ""), safe_int(tr.get("close_ts_ns"))), []).append(tr)
    cf_events = list(dataset.get("events_by_type", {}).get("cycle_flush") or ())
    leg_rows, ev_rows, mono_viol = [], [], 0

    for ev in cf_events:
        arm, tier, ts_ns = str(ev.get("arm") or ""), str(ev.get("tier") or ""), safe_int(ev.get("ts_ns"))
        legs = tr_by_ev.get((arm, tier, ts_ns), [])
        open_cnt = max(safe_int(ev.get("open_count_at_flush")), len(legs))
        e1_u = e2_u = tot_not = 0.0
        any_20 = any_100 = False
        for tr in legs:
            sym, bars = str(tr.get("symbol") or ""), m1.get(str(tr.get("symbol") or ""), [])
            if bars:
                b = bars[min(bisect.bisect_left(ts_idx[sym], safe_int(tr.get("close_ts_ns"))), len(bars) - 1)]
                l5_u = safe_int(b["min_bid_l5_e8"] if tr.get("side") == "Long" else b["min_ask_l5_e8"]) / E8
                sp = max(0.0, safe_float(b.get("spread_bps")))
            else:
                l5_u, sp = 0.0, max(0.0, safe_float(tr.get("exit_spread_byb_bps")))
            not_u = safe_int(tr.get("filled_notional_e8")) / E8
            util = (100.0 * not_u / l5_u) if l5_u > 0.0 else 9999.0
            e0_b, e1_b, e2_b = compute_leg_friction_bps(sp, not_u, l5_u, open_cnt)
            mono_viol += int(not (0.0 == e0_b <= e1_b <= e2_b))
            e1_u, e2_u, tot_not = e1_u + not_u * e1_b / 1e4, e2_u + not_u * e2_b / 1e4, tot_not + not_u
            any_20, any_100 = any_20 or (util > 20.0), any_100 or (util > 100.0)
            leg_rows.append({"tier": tier, "symbol": sym, "not_u": not_u, "l5_u": l5_u, "util": util, "e1_b": e1_b, "e2_b": e2_b})
        ng0, debt, vl0 = safe_int(ev.get("net_post_e8")) / E8, safe_int(ev.get("debt_paid_e8")) / E8, safe_int(ev.get("vault_transfer_e8")) / E8
        vl1 = min(vl0, 0.5 * max(0.0, max(0.0, ng0 - e1_u) - debt))
        vl2 = min(vl1, 0.5 * max(0.0, max(0.0, ng0 - e2_u) - debt))
        ev_rows.append({"arm": arm, "tier": tier, "tbps": safe_int(ev.get("target_bps")), "open_cnt": open_cnt, "tot_not": tot_not,
                        "ng0": ng0, "ng1": ng0 - e1_u, "ng2": ng0 - e2_u, "vl0": vl0, "vl1": vl1, "vl2": vl2,
                        "e1_u": e1_u, "e2_u": e2_u, "any_20": any_20, "any_100": any_100})

    l5_by_tier: dict[str, Any] = {}
    for tier in (*TIERS, "ALL"):
        lr = leg_rows if tier == "ALL" else [r for r in leg_rows if r["tier"] == tier]
        er_all = ev_rows if tier == "ALL" else [r for r in ev_rows if r["tier"] == tier]
        er_op, us = [r for r in er_all if r["open_cnt"] >= 1], sorted(r["util"] for r in lr)
        g20, g100 = sum(r["util"] > 20.0 for r in lr), sum(r["util"] > 100.0 for r in lr)
        f20, f100 = sum(r["any_20"] for r in er_op), sum(r["any_100"] for r in er_op)
        l5_by_tier[tier] = {
            "n_legs": len(lr), "median_l5_util_pct": _r(statistics.median(us) if us else 0.0, 2),
            "p90_l5_util_pct": _r(_quantile(us, 0.90), 2), "max_l5_util_pct": _r(us[-1] if us else 0.0, 2),
            "legs_gt_20pct_cnt": g20, "legs_gt_20pct_pct": _pct(g20, len(lr)),
            "legs_gt_100pct_cnt": g100, "legs_gt_100pct_pct": _pct(g100, len(lr)),
            "n_flushes_all": len(er_all), "n_flushes_open": len(er_op),
            "flushes_open_gt_20pct_cnt": f20, "flushes_open_gt_20pct_pct": _pct(f20, len(er_op)),
            "flushes_open_gt_100pct_cnt": f100, "flushes_open_gt_100pct_pct": _pct(f100, len(er_op)),
            "avg_e1_slip_bps": _r(sum(r["e1_b"] for r in lr) / len(lr), 2) if lr else 0.0,
            "avg_e2_slip_bps": _r(sum(r["e2_b"] for r in lr) / len(lr), 2) if lr else 0.0,
        }

    by_sym: dict[str, list[dict[str, Any]]] = {}
    for r in leg_rows:
        by_sym.setdefault(r["symbol"], []).append(r)
    worst_syms = sorted(
        ({"symbol": s, "n_legs": len(rs), "min_l5_usd": _r(min(r["l5_u"] for r in rs), 2),
          "median_l5_usd": _r(statistics.median(r["l5_u"] for r in rs), 2),
          "max_l5_util_pct": _r(max(r["util"] for r in rs), 2),
          "legs_gt_100pct_cnt": sum(r["util"] > 100.0 for r in rs)} for s, rs in by_sym.items()),
        key=lambda x: (-x["max_l5_util_pct"], x["symbol"]),
    )[:10]

    snaps = {(str(s.get("arm") or ""), str(s.get("tier") or "")): s for s in (dataset.get("latest_state", {}).get("snapshots") or ())}
    arms_eval: dict[str, dict[str, Any]] = {}
    for arm in ACTIVE_SMALL_CYCLE_ARMS:
        arms_eval[arm] = {}
        for tier in TIERS:
            s, w0 = snaps.get((arm, tier), {}), TIER_W0_USD[tier]
            em0 = (safe_int(s.get("equity_mtm_e8")) / E8 - w0) if s else 0.0
            vl0_s = ((safe_int(s.get("equity_mtm_e8")) - safe_int(s.get("wallet_e8"))
                      - safe_int(s.get("unrealized_pnl_e8")) - safe_int(s.get("manual_reserve_e8"))) / E8) if s else 0.0
            ers = [r for r in ev_rows if r["arm"] == arm and r["tier"] == tier]
            c1, c2, ng0, ng1, ng2, vl0, vl1, vl2, n1, n2 = _agg_events(ers)
            v1, v2 = max(0.0, vl0_s - (vl0 - vl1)), max(0.0, vl0_s - (vl0 - vl2))
            mono_viol += int(not (em0 >= em0 - c1 >= em0 - c2 and vl0_s >= v1 >= v2 and ng0 >= ng1 >= ng2))
            arms_eval[arm][tier] = {
                "cycles": len(ers), "swept_legs": sum(r["open_cnt"] for r in ers),
                "extra_cost_e0_usd": 0.0, "extra_cost_e1_usd": _r(c1), "extra_cost_e2_usd": _r(c2),
                "emtm_minus_w0_e0_usd": _r(em0), "emtm_minus_w0_e1_usd": _r(em0 - c1), "emtm_minus_w0_e2_usd": _r(em0 - c2),
                "vl_e0_usd": _r(vl0_s), "vl_e1_usd": _r(v1), "vl_e2_usd": _r(v2),
                "net_flush_gain_e0_usd": _r(ng0), "net_flush_gain_e1_usd": _r(ng1), "net_flush_gain_e2_usd": _r(ng2),
                "neg_cycles_e1": n1, "neg_cycles_e2": n2,
            }

    by_tbps: dict[str, dict[str, Any]] = {}
    for tb in sorted({r["tbps"] for r in ev_rows}):
        by_tbps[str(tb)] = {}
        for tier in TIERS:
            ers = [r for r in ev_rows if r["tbps"] == tb and r["tier"] == tier]
            if not ers:
                continue
            n_c = len(ers)
            c1, c2, ng0, ng1, ng2, vl0, vl1, vl2, n1, n2 = _agg_events(ers)
            by_tbps[str(tb)][tier] = {
                "cycles": n_c, "avg_open_cnt": _r(sum(r["open_cnt"] for r in ers) / n_c, 2),
                "avg_notional_usd": _r(sum(r["tot_not"] for r in ers) / n_c, 2),
                "extra_cost_e1_usd": _r(c1), "extra_cost_e2_usd": _r(c2),
                "net_flush_gain_e0_usd": _r(ng0), "net_flush_gain_e1_usd": _r(ng1), "net_flush_gain_e2_usd": _r(ng2),
                "avg_cycle_net_e0_usd": _r(ng0 / n_c), "avg_cycle_net_e1_usd": _r(ng1 / n_c), "avg_cycle_net_e2_usd": _r(ng2 / n_c),
                "vl_e0_usd": _r(vl0), "vl_e1_usd": _r(vl1), "vl_e2_usd": _r(vl2),
                "neg_cycles_e1": n1, "neg_cycles_e2": n2, "turns_negative_e1": ng1 < 0.0, "turns_negative_e2": ng2 < 0.0,
            }

    survival: dict[str, Any] = {}
    for tier in TIERS:
        w0 = TIER_W0_USD[tier]
        er_all, er_op = [r for r in ev_rows if r["tier"] == tier], [r for r in ev_rows if r["tier"] == tier and r["open_cnt"] >= 1]
        be1_a, be2_a = ((1e4 * sum(r[k] for r in er_all) / len(er_all) / w0) if er_all else 0.0 for k in ("e1_u", "e2_u"))
        be1_o, be2_o = ((1e4 * sum(r[k] for r in er_op) / len(er_op) / w0) if er_op else 0.0 for k in ("e1_u", "e2_u"))
        grid = {str(tb): {
            "target_bps": tb, "gross_gain_usd": _r(w0 * tb / 1e4),
            "net_e1_all_bps": _r(tb - be1_a, 2), "net_e2_all_bps": _r(tb - be2_a, 2),
            "net_e1_open_bps": _r(tb - be1_o, 2), "net_e2_open_bps": _r(tb - be2_o, 2),
            "survives_e1_open": tb > be1_o, "survives_e2_open": tb > be2_o,
            "empirical_obs_cycles": obs["cycles"] if (obs := by_tbps.get(str(tb), {}).get(tier)) else 0,
            "empirical_turns_neg_e1": obs["turns_negative_e1"] if obs else None,
            "empirical_turns_neg_e2": obs["turns_negative_e2"] if obs else None,
            "empirical_vl_e0_to_e2_usd": [obs["vl_e0_usd"], obs["vl_e1_usd"], obs["vl_e2_usd"]] if obs else None,
        } for tb in SURVIVAL_TARGET_GRID}
        survival[tier] = {
            "w0_usd": w0, "n_flushes_all": len(er_all), "n_flushes_open": len(er_op),
            "avg_notional_all_usd": _r(sum(r["tot_not"] for r in er_all) / len(er_all), 2) if er_all else 0.0,
            "avg_notional_open_usd": _r(sum(r["tot_not"] for r in er_op) / len(er_op), 2) if er_op else 0.0,
            "breakeven_target_bps_e1_all": _r(be1_a, 2), "breakeven_target_bps_e2_all": _r(be2_a, 2),
            "breakeven_target_bps_e1_open": _r(be1_o, 2), "breakeven_target_bps_e2_open": _r(be2_o, 2),
            "failing_grid_e1_open": [t for t in SURVIVAL_TARGET_GRID if t <= be1_o],
            "failing_grid_e2_open": [t for t in SURVIVAL_TARGET_GRID if t <= be2_o],
            "min_viable_grid_e1_open": next((t for t in SURVIVAL_TARGET_GRID if t > be1_o), None),
            "min_viable_grid_e2_open": next((t for t in SURVIVAL_TARGET_GRID if t > be2_o), None), "grid": grid,
        }

    tot_not = sum(r["not_u"] for r in leg_rows)
    swept_not = (sum(safe_int(e.get("taker_fee_paid_at_flush_e8")) for e in cf_events) / E8) / (VIP0_TAKER_BPS / 1e4)
    return {
        "l5_liquidity_by_tier": l5_by_tier, "l5_worst_symbols_top10": worst_syms,
        "swept_notional_diagnostic": {"total_filled_notional_usd": _r(tot_not, 2), "implied_taker_swept_notional_usd": _r(swept_not, 2),
                                      "implied_swept_ratio": _r(swept_not / tot_not, 4) if tot_not > 0 else 0.0},
        "arms_friction_eval": arms_eval, "by_target_bps_tier": by_tbps, "min_viable_target_bps_h43_09": survival,
        "monotonicity_audit": {"all_monotonic": mono_viol == 0, "violations_count": mono_viol},
    }


def run_mod_d(dataset: dict[str, Any]) -> dict[str, Any]:
    """Execute Module D: Forward Counterfactual (market_1m) & Multi-Tier L5 Friction Audit."""
    m1: dict[str, list[dict[str, Any]]] = dataset.get("market_1m", {}).get("by_symbol") or {}
    ts_idx: dict[str, list[int]] = {s: [b["ts_ns"] for b in bs] for s, bs in m1.items()}
    flushes = [t for t in (dataset.get("trades") or ()) if str(t.get("exit_reason") or "") in FLUSH_REASONS]
    return {
        "module": "mod_d_counterfactual_l5", "hypothesis": "H43-09",
        "counterfactual": _build_counterfactual(flushes, m1, ts_idx),
        "l5_friction": _build_l5_and_friction(dataset, flushes, m1, ts_idx),
    }
