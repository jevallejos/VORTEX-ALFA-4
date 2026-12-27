"""Exact i128 E8 Vault 1/5 WIN & Simple Variants Simulator for VORTEX-ALFA-4.4."""

from __future__ import annotations

import bisect
import math
from typing import Any

from . import (
    ARM_FAMILY, E8, FAMILIES, LARGE_TIERS, REF_ARMS, SMALL_TIERS, TARGET_ARMS, TIER_W0_E8, TIERS, V2_ARMS, usd_e8,
)

V15_RULES: frozenset[str] = frozenset({"V15_RAW", "V15_HWM", "V15_PCT20_RAW", "V15_PCT20_HWM"})
_ACT = (("", "ACTUAL"), ("_R2D1_5BP", "R2D1_5BP"), ("_R2D1_25BP", "R2D1_25BP"))
_SIM = (("_V15_RAW", "V15_RAW"), ("_V15_HWM", "V15_HWM"), ("_PCT20_RAW", "V15_PCT20_RAW"),
        ("_PCT20_HWM", "V15_PCT20_HWM"), ("_R2D1_5BP", "R2D1_5BP"), ("_R2D1_25BP", "R2D1_25BP"))
REF_BASE_VARIANTS = tuple((m, tuple((f"{m}{s}", r) for s, r in rs)) for m, rs in (("REF_ACTUAL", _ACT), ("REF_NOVAULT", _SIM), ("REF_PURE", _SIM)))
V2_BASE_VARIANTS = tuple((m, tuple((f"{m}{s}", r) for s, r in rs)) for m, rs in (("V2_ACTUAL", _ACT), ("V2_NOCYCLE", _SIM)))
REF_VARIANTS = tuple(v for _, vs in REF_BASE_VARIANTS for v, _ in vs)
V2_VARIANTS = tuple(v for _, vs in V2_BASE_VARIANTS for v, _ in vs)
SCALES = (("All", TIERS), ("Small", SMALL_TIERS), ("Large", LARGE_TIERS))
FAM_GROUPS = (("M3", ("M3",)), ("M5", ("M5",)), ("M4", ("M4",)), ("ALL", FAMILIES))
PROXY_KEYS = ("e_mtm_net_e8", "e_mtm_net_usd", "proxy_e_mtm_net_e8", "proxy_e_mtm_net_usd",
              "proxy_delta_e_mtm_e8", "proxy_delta_e_mtm_usd", "mean_clip_ratio", "min_clip_ratio", "max_clip_ratio")

def _r(val: float, digits: int = 4) -> float: return round(val, digits) if math.isfinite(val) else 0.0
def _pct(num: int, den: int, digits: int = 4) -> float: return _r(100.0 * num / den, digits) if den > 0 else 0.0
def _deposit_cv(vals: list[int]) -> float:
    return 0.0 if len(vals) < 2 or (mu := sum(vals) / len(vals)) <= 0.0 else _r(math.sqrt(max(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1), 0.0)) / mu, 4)


def _max_dd_pct(curve: list[int], w0_e8: int) -> float:
    peak, max_dd = max(1, int(w0_e8)), 0.0
    for val in curve:
        if val > peak: peak = val
        if (dd := 100.0 * (peak - val) / peak) > max_dd: max_dd = dd
    return _r(max_dd, 4)


def apply_vault15_step(op_wallet_e8: int, w0_e8: int, net_e8: int, win_count: int, rule: str) -> tuple[int, int, int, int, int]:
    """Pure exact integer step for Vault 1/5 WIN & 20% rules (RAW or HWM)."""
    if rule not in V15_RULES: raise ValueError(f"Unsupported vault rule: {rule}")
    if net_e8 <= 0: return (win_count, 0, 0, 0, 0)
    new_wc = win_count + 1
    cand = (net_e8 if (new_wc % 5 == 0) else 0) if rule in ("V15_RAW", "V15_HWM") else (net_e8 // 5)
    if cand <= 0: return (new_wc, 0, 0, 0, 0)
    if rule.endswith("_RAW"): return (new_wc, min(cand, max(0, op_wallet_e8)), 0, 0, 0)
    if op_wallet_e8 <= w0_e8: return (new_wc, 0, 1, 0, cand)
    avail = op_wallet_e8 - w0_e8
    return (new_wc, cand, 0, 0, 0) if avail >= cand else (new_wc, avail, 0, 1, cand - avail)


def simulate_synthetic_ledger(w0_e8: int, trades: list[dict[str, Any]], rule: str, eof_upnl_e8: int = 0) -> dict[str, Any]:
    """Pure exact i128 E8 unit-testable ledger simulator with per-trade conservation check."""
    if rule not in V15_RULES: raise ValueError(f"Unsupported vault rule: {rule}")
    w0, upnl = int(w0_e8), int(eof_upnl_e8)
    rn, opw, vl, min_opw, wc, dep_cnt, sk_cnt, cl_cnt, sk_e8 = 0, w0, 0, w0, 0, 0, 0, 0, 0
    for tr in sorted(trades, key=lambda t: int(t.get("ts_ns", 0))):
        net = int(tr["net_e8"])
        rn, opw = rn + net, opw + net
        wc, dep, sk_i, cl_i, ske_i = apply_vault15_step(opw, w0, net, wc, rule)
        if dep > 0: opw, vl, dep_cnt = opw - dep, vl + dep, dep_cnt + 1
        sk_cnt, cl_cnt, sk_e8, min_opw = sk_cnt + sk_i, cl_cnt + cl_i, sk_e8 + ske_i, min(min_opw, opw)
        if (opw + vl + upnl - w0) - (rn + upnl) != 0: raise AssertionError("Synthetic ledger conservation drift")
    e_mtm = opw + vl + upnl
    return {
        "w0_e8": w0, "op_wallet_e8": opw, "vault_locked_e8": vl, "open_upnl_e8": upnl,
        "realized_net_e8": rn, "e_mtm_e8": e_mtm, "e_mtm_net_e8": e_mtm - w0,
        "drift_e8": (e_mtm - w0) - (rn + upnl), "min_opw_e8": min_opw, "min_opw_pct_w0": _pct(min_opw, w0),
        "win_total_cnt": wc, "win_deposits_cnt": dep_cnt,
        "skipped_below_w0_cnt": sk_cnt, "clamped_partial_cnt": cl_cnt, "skipped_e8": sk_e8,
    }


def _open_mtm(bar_idx: dict[str, tuple[list[int], list[int]]], sym: str, side: str, epx: int, qty: int, ts_ns: int, fee: int) -> int:
    pair = bar_idx.get(sym) if (epx > 0 and qty > 0) else None
    if not pair: return -fee
    idx = bisect.bisect_right(pair[0], ts_ns) - 1
    px = pair[1][idx] if idx >= 0 else pair[1][0]
    return ((((px - epx) if side == "Long" else (epx - px)) * qty) // E8 - fee) if px > 0 else -fee


def _tr_px_qty(tr: dict[str, Any] | None) -> tuple[int, int]:
    if not tr: return 0, 0
    epx, qty = int(tr.get("entry_px_e8") or 0), int(tr.get("qty_e8") or tr.get("filled_qty_e8") or 0)
    return epx, ((int(tr["filled_notional_e8"]) * E8) // epx if (qty == 0 and epx > 0 and tr.get("filled_notional_e8")) else qty)


def _build_symbol_hourly(
    pf: dict[str, Any], rev_legs: list[dict[str, Any]], rev_tids: set[int], orig_by_tid: dict[int, dict[str, Any]],
    ck_idxs: list[int], ck_ts: list[int], bar_idx: dict[str, tuple[list[int], list[int]]],
) -> dict[str, list[int]]:
    n_h = len(ck_idxs)
    if n_h == 0: return {}
    cum: dict[str, list[int]] = {}
    for tr in pf["trades"]:
        if int(tr["trade_id"]) in rev_tids: continue
        sym, side = str(tr["symbol"]), str(tr.get("side") or "Long")
        arr, open_ts, close_ts = cum.setdefault(sym, [0] * n_h), int(tr.get("first_fill_ts_ns") or 0), int(tr["close_ts_ns"])
        net, fee_in, (epx, qty) = int(tr["net_e8"]), int(tr.get("fee_in_e8") or 0), _tr_px_qty(tr)
        for h, ts_h in enumerate(ck_ts):
            if h == n_h - 1 or close_ts <= ts_h: arr[h] += net
            elif open_ts <= ts_h: arr[h] += _open_mtm(bar_idx, sym, side, epx, qty, ts_h, fee_in)
    for op in pf.get("open_positions") or ():
        sym, side = str(op["symbol"]), str(op.get("side") or "Long")
        arr, open_ts = cum.setdefault(sym, [0] * n_h), int(op.get("entry_ts_ns") or 0)
        epx, qty, fee = int(op.get("entry_px_e8") or 0), int(op.get("qty_e8") or 0), int(op.get("open_fee_e8") or 0)
        eof_net = int(op.get("upnl_e8") or 0) - fee - int(op.get("open_fund_e8") or 0)
        for h, ts_h in enumerate(ck_ts):
            if h == n_h - 1: arr[h] += eof_net
            elif open_ts <= ts_h: arr[h] += _open_mtm(bar_idx, sym, side, epx, qty, ts_h, fee)
    for leg in rev_legs:
        sym, side = str(leg["symbol"]), str(leg.get("side") or "Long")
        arr, otr = cum.setdefault(sym, [0] * n_h), orig_by_tid.get(int(leg["trade_id"]))
        open_ts, orig_cts = (int(otr.get("first_fill_ts_ns") or 0) if otr else 0), int(leg["orig_close_ts_ns"])
        cost_base = int(leg["orig_net_e8"]) - int(leg["orig_close_cf_e8"])
        is_closed = (leg.get("outcome") != "OPEN_AT_EOF") and (leg.get("cf_close_ts_ns") is not None)
        cf_cts, cf_net = (int(leg["cf_close_ts_ns"]) if is_closed else None), int(leg["cf_net_e8"])
        funds, umap = leg.get("incr_fund_events") or (), leg.get("_upnl_by_idx") or {}
        eof_val = cf_net if is_closed else (cost_base - sum(int(fc) for _, _, fc in funds) + int(leg.get("cf_eof_upnl_e8") or 0))
        epx, qty, fee_in = *_tr_px_qty(otr), (int(otr.get("fee_in_e8") or 0) if otr else 0)
        for h, (p_h, ts_h) in enumerate(zip(ck_idxs, ck_ts)):
            if h == n_h - 1: arr[h] += eof_val
            elif is_closed and cf_cts is not None and cf_cts <= ts_h: arr[h] += cf_net
            elif orig_cts <= ts_h: arr[h] += cost_base - sum(int(fc) for fi, _, fc in funds if int(fi) <= p_h) + int(umap.get(p_h, 0))
            elif open_ts <= ts_h: arr[h] += _open_mtm(bar_idx, sym, side, epx, qty, ts_h, fee_in)
    return {s: [a[0]] + [a[i] - a[i - 1] for i in range(1, n_h)] for s, a in cum.items()}


def _build_base_state(
    pf: dict[str, Any], pulse_ts_ns: list[int], realized_act: list[int], upnl_act: list[int], rev_legs: list[dict[str, Any]],
) -> dict[str, Any]:
    w0, n = int(pf["w0_e8"]), len(pulse_ts_ns)
    diff_rn, cf_upnl, cf_deltas = [0] * n, [0] * n, []
    for leg in rev_legs:
        oi, ocf = leg.get("orig_close_pseq_idx"), int(leg["orig_close_cf_e8"])
        if oi is not None and 0 <= int(oi) < n: diff_rn[int(oi)] -= ocf
        cf_deltas.append((int(leg["orig_close_ts_ns"]), -ocf))
        for fi, fts, fcost in leg.get("incr_fund_events") or ():
            if 0 <= int(fi) < n: diff_rn[int(fi)] -= int(fcost)
            cf_deltas.append((int(fts), -int(fcost)))
        ci = leg.get("cf_close_pseq_idx")
        if ci is not None and 0 <= int(ci) < n: diff_rn[int(ci)] += int(leg["cf_close_cf_e8"])
        if leg.get("outcome") != "OPEN_AT_EOF" and leg.get("cf_close_ts_ns") is not None:
            cf_deltas.append((int(leg["cf_close_ts_ns"]), int(leg["cf_close_cf_e8"])))
        for p, u in (leg.get("_upnl_by_idx") or {}).items():
            if 0 <= int(p) < n: cf_upnl[int(p)] += int(u)
    realized_sim, upnl_sim, e_mtm_sim, e_mtm_net, acc = [0] * n, [0] * n, [0] * n, [0] * n, 0
    for p in range(n):
        acc += diff_rn[p]
        rn_p, up_p = realized_act[p] + acc, upnl_act[p] + cf_upnl[p]
        realized_sim[p], upnl_sim[p], e_mtm_net[p], e_mtm_sim[p] = rn_p, up_p, rn_p + up_p, w0 + rn_p + up_p
    cf_deltas.sort(key=lambda x: x[0])
    d_ts, d_pref, d_acc = [x[0] for x in cf_deltas], [], 0
    for _, dv in cf_deltas: d_acc += dv; d_pref.append(d_acc)
    rev_tids, orig_by_tid = {int(leg["trade_id"]) for leg in rev_legs}, {int(tr["trade_id"]): tr for tr in pf["trades"]}
    stream: list[dict[str, Any]] = []
    open_times: list[int] = [int(op.get("entry_ts_ns") or 0) for op in (pf.get("open_positions") or ())]
    for tr in pf["trades"]:
        if (tid := int(tr["trade_id"])) in rev_tids: continue
        cts, fts = int(tr["close_ts_ns"]), int(tr.get("first_fill_ts_ns") or 0)
        rn_a, k = int(tr["wallet_after_e8"]) + int(tr["vault_locked_e8"]) - w0, bisect.bisect_right(d_ts, cts)
        stream.append({"ts_ns": cts, "is_cf": 0, "tid": tid, "net_e8": int(tr["net_e8"]), "rn_act": rn_a, "rn_sim": rn_a + (d_pref[k - 1] if k > 0 else 0)})
        open_times.append(min(fts, cts))
    for leg in rev_legs:
        tid, otr = int(leg["trade_id"]), orig_by_tid.get(int(leg["trade_id"]))
        fts = int(otr.get("first_fill_ts_ns") or 0) if otr else 0
        if leg.get("outcome") != "OPEN_AT_EOF" and leg.get("cf_close_ts_ns") is not None:
            cts, ci = int(leg["cf_close_ts_ns"]), leg.get("cf_close_pseq_idx")
            if ci is not None and 0 <= int(ci) < n: rn_s, rn_a = realized_sim[int(ci)], realized_act[int(ci)]
            else:
                pi, k = max(0, min(n - 1, bisect.bisect_right(pulse_ts_ns, cts) - 1)), bisect.bisect_right(d_ts, cts)
                rn_a = realized_act[pi] if n > 0 else 0; rn_s = rn_a + (d_pref[k - 1] if k > 0 else 0)
            stream.append({"ts_ns": cts, "is_cf": 1, "tid": tid, "net_e8": int(leg["cf_net_e8"]), "rn_act": rn_a, "rn_sim": rn_s})
            open_times.append(min(fts, cts))
        else: open_times.append(fts)
    stream.sort(key=lambda e: (e["ts_ns"], e["is_cf"], e["tid"])); open_times.sort()
    return {"realized_sim": realized_sim, "upnl_sim": upnl_sim, "e_mtm_sim": e_mtm_sim, "e_mtm_net": e_mtm_net,
            "stream": stream, "open_times": open_times, "rev_tids": rev_tids, "orig_by_tid": orig_by_tid, "rev_legs": rev_legs}


def _pack_metrics(
    tag: str, w0: int, opw: int, vl: int, upnl: int, rn: int, em_net: int, drift: int,
    min_opw: int, min_opw_pct: float, below_w0: int, dd_m: float, dd_o: float, wc: int, dep_cnt: int,
    dep_cv: float, sk_cnt: int, cl_cnt: int, sk_e8: int, vl_pre: int, vl_surv: int, tkr_f: int,
    p_dlt: int, mean_r: float, min_r: float, max_r: float, uptime_h: float, extra: dict[str, Any],
) -> dict[str, Any]:
    return {
        **extra, "epistemic_tag": tag, "w0_e8": w0, "w0_usd": usd_e8(w0, 2), "op_wallet_e8": opw, "op_wallet_usd": usd_e8(opw),
        "vault_locked_e8": vl, "vault_locked_usd": usd_e8(vl), "vl_pct_w0": _pct(vl, w0),
        "vl_per_day_usd": _r((vl / E8) * 24.0 / uptime_h, 4), "open_upnl_e8": upnl, "open_upnl_usd": usd_e8(upnl),
        "realized_net_e8": rn, "realized_net_usd": usd_e8(rn), "e_mtm_e8": w0 + em_net, "e_mtm_net_e8": em_net,
        "e_mtm_net_usd": usd_e8(em_net), "e_mtm_pct_w0": _pct(em_net, w0), "drift_e8": drift, "min_opw_e8": min_opw,
        "min_opw_pct_w0": min_opw_pct, "below_w0_pulses": below_w0, "max_dd_mtm_pct": dd_m, "max_dd_opw_pct": dd_o,
        "win_total_cnt": wc, "win_deposits_cnt": dep_cnt, "deposit_cv": dep_cv, "skipped_below_w0_cnt": sk_cnt,
        "clamped_partial_cnt": cl_cnt, "skipped_e8": sk_e8, "skipped_usd": usd_e8(sk_e8),
        "vl_locked_before_liq_e8": vl_pre, "vl_locked_before_liq_usd": usd_e8(vl_pre), "vl_surviving_after_liq_e8": vl_surv, "vl_surviving_after_liq_usd": usd_e8(vl_surv),
        "taker_flush_fees_e8": tkr_f, "taker_flush_fees_usd": usd_e8(tkr_f),
        "proxy_e_mtm_net_e8": em_net + p_dlt, "proxy_e_mtm_net_usd": usd_e8(em_net + p_dlt),
        "proxy_delta_e_mtm_e8": p_dlt, "proxy_delta_e_mtm_usd": usd_e8(p_dlt),
        "mean_clip_ratio": mean_r, "min_clip_ratio": min_r, "max_clip_ratio": max_r,
    }


def _run_variant(
    pf: dict[str, Any], base: dict[str, Any], base_mode: str, variant: str, rule: str,
    pts: list[int], vl_act: list[int], opw_act: list[int], fees: tuple[int, int, int, int],
    liq_ts: int | None, uptime_h: float,
) -> tuple[dict[str, Any], list[int], list[int], int]:
    w0, n = int(pf["w0_e8"]), len(pts)
    rn_sim, up_sim, e_mtm_sim, e_mtm_net = base["realized_sim"], base["upnl_sim"], base["e_mtm_sim"], base["e_mtm_net"]
    stream, open_times = base["stream"], base["open_times"]
    vl_cum = wc = dep_cnt = sk_cnt = cl_cnt = sk_e8 = proxy_rn_delta = 0
    deposits, ratios = [], []
    if rule == "ACTUAL":
        vl_sim, wc = list(vl_act), sum(1 for ev in stream if ev["net_e8"] > 0)
        act_incs = [vl_act[p] - (vl_act[p - 1] if p > 0 else 0) for p in range(n) if vl_act[p] > (vl_act[p - 1] if p > 0 else 0)]
        dep_cnt, dep_cv, ratios = len(act_incs), _deposit_cv(act_incs), [1.0] * len(stream)
    else:
        w_base, tbps = w0, (5 if rule == "R2D1_5BP" else (25 if rule == "R2D1_25BP" else 0))
        for i, ev in enumerate(stream):
            ts, net, p_pre = ev["ts_ns"], ev["net_e8"], bisect.bisect_left(pts, ev["ts_ns"]) - 1
            ratio = max(0, w0 + ev["rn_sim"] - net - vl_cum) / max(1, w0 + ev["rn_act"] - net - (vl_act[p_pre] if p_pre >= 0 else 0))
            ratios.append(ratio); proxy_rn_delta += int(round(net * ratio)) - net
            opw_pre = w0 + ev["rn_sim"] - vl_cum
            if tbps > 0:
                wc += int(net > 0)
                if bisect.bisect_right(open_times, ts) - (i + 1) == 0 and opw_pre >= w_base + (w_base * tbps) // 10_000 and opw_pre > w0:
                    if (sw := min((opw_pre - w_base) // 2, opw_pre - w0)) > 0:
                        vl_cum, dep_cnt, w_base = vl_cum + sw, dep_cnt + 1, max(w0, opw_pre - sw); deposits.append((ts, sw))
            else:
                wc, dep, sk_i, cl_i, ske_i = apply_vault15_step(opw_pre, w0, net, wc, rule)
                if dep > 0: vl_cum, dep_cnt = vl_cum + dep, dep_cnt + 1; deposits.append((ts, dep))
                sk_cnt, cl_cnt, sk_e8 = sk_cnt + sk_i, cl_cnt + cl_i, sk_e8 + ske_i
        vl_sim, d_idx, n_dep, acc_vl = [0] * n, 0, len(deposits), 0
        for p in range(n):
            while d_idx < n_dep and deposits[d_idx][0] <= pts[p]: acc_vl, d_idx = acc_vl + deposits[d_idx][1], d_idx + 1
            vl_sim[p] = acc_vl
        dep_cv = _deposit_cv([d for _, d in deposits])

    opw_sim = [w0 + rn_sim[p] - vl_sim[p] for p in range(n)]
    max_drift = 0
    for p in range(n):
        if (dp := (opw_sim[p] + vl_sim[p] + up_sim[p] - w0) - (rn_sim[p] + up_sim[p])) != 0:
            raise AssertionError(f"Conservation drift {dp} at {pf['arm']}|{pf['tier']}|{variant} pulse {p}")
        max_drift = max(max_drift, abs(dp))
    eof_opw, eof_vl, eof_up, eof_rn, eof_net, min_opw = opw_sim[-1], vl_sim[-1], up_sim[-1], rn_sim[-1], e_mtm_net[-1], min(opw_sim)
    vl_pre = (vl_sim[max(0, bisect.bisect_right(pts, liq_ts) - 1)] if rule == "ACTUAL" else sum(d for ts, d in deposits if ts <= liq_ts)) if liq_ts is not None else 0
    v2_f, l2b_f, l2a_f, oth_f = fees
    tkr_f = v2_f if variant == "V2_ACTUAL" else ((l2b_f + l2a_f + oth_f) if variant == "REF_ACTUAL" else 0)
    p_dlt = 0 if rule == "ACTUAL" else (proxy_rn_delta + int(round(eof_up * (max(0.0, eof_opw) / max(1, opw_act[-1])))) - eof_up)
    tag = "[EMPIRICAL_REAL_90H]" if variant in ("REF_ACTUAL", "V2_ACTUAL") else ("[EXACT_REACCOUNTING_E8]" if not base["rev_legs"] else "[COUNTERFACTUAL_E8]")
    rec = _pack_metrics(
        tag, w0, eof_opw, eof_vl, eof_up, eof_rn, eof_net, max_drift, min_opw, _pct(min_opw, w0),
        sum(1 for x in opw_sim if x < w0), _max_dd_pct(e_mtm_sim, w0), _max_dd_pct(opw_sim, w0), wc, dep_cnt, dep_cv,
        sk_cnt, cl_cnt, sk_e8, vl_pre, (eof_vl if liq_ts is not None else 0), tkr_f, p_dlt,
        (_r(sum(ratios) / len(ratios), 6) if ratios else 1.0), (_r(min(ratios), 6) if ratios else 1.0), (_r(max(ratios), 6) if ratios else 1.0),
        uptime_h, {"arm": pf["arm"], "tier": pf["tier"], "family": pf["family"], "base_mode": base_mode, "rule": rule,
                   "zero_cycle_v2": bool(pf.get("zero_cycle_v2")), "reverted_legs_cnt": len(base["rev_legs"]),
                   "l2b_taker_fees_e8": l2b_f if variant == "REF_ACTUAL" else 0,
                   "l2a_taker_fees_e8": l2a_f if (variant == "REF_ACTUAL" or base_mode == "REF_NOVAULT") else 0},
    )
    return rec, opw_sim, vl_sim, max_drift


def _aggregate_group(recs: list[dict[str, Any]], mtm_cs: list[list[int]], opw_cs: list[list[int]], uptime_h: float) -> dict[str, Any]:
    w0, n_p = sum(r["w0_e8"] for r in recs), min((len(c) for c in mtm_cs), default=0)
    agg_mtm, agg_opw = [w0 + sum(c[p] for c in mtm_cs) for p in range(n_p)], [sum(c[p] for c in opw_cs) for p in range(n_p)]
    tags = {r["epistemic_tag"] for r in recs}
    tag = "[EMPIRICAL_REAL_90H]" if tags == {"[EMPIRICAL_REAL_90H]"} else ("[COUNTERFACTUAL_E8]" if "[COUNTERFACTUAL_E8]" in tags else "[EXACT_REACCOUNTING_E8]")
    return _pack_metrics(
        tag, w0, sum(r["op_wallet_e8"] for r in recs), sum(r["vault_locked_e8"] for r in recs), sum(r["open_upnl_e8"] for r in recs),
        sum(r["realized_net_e8"] for r in recs), sum(r["e_mtm_net_e8"] for r in recs), max(r["drift_e8"] for r in recs),
        (min(agg_opw) if agg_opw else w0), _r(min(r["min_opw_pct_w0"] for r in recs), 4), sum(r["below_w0_pulses"] for r in recs),
        _max_dd_pct(agg_mtm, w0), _max_dd_pct(agg_opw, w0), sum(r["win_total_cnt"] for r in recs), sum(r["win_deposits_cnt"] for r in recs),
        _r(sum(r["deposit_cv"] for r in recs) / len(recs), 4), sum(r["skipped_below_w0_cnt"] for r in recs),
        sum(r["clamped_partial_cnt"] for r in recs), sum(r["skipped_e8"] for r in recs), sum(r["vl_locked_before_liq_e8"] for r in recs),
        sum(r["vl_surviving_after_liq_e8"] for r in recs), sum(r["taker_flush_fees_e8"] for r in recs), sum(r["proxy_delta_e_mtm_e8"] for r in recs),
        _r(sum(r["mean_clip_ratio"] for r in recs) / len(recs), 6), _r(min(r["min_clip_ratio"] for r in recs), 6),
        _r(max(r["max_clip_ratio"] for r in recs), 6), uptime_h, {"portfolios_cnt": len(recs)},
    )


def run_vault15_simulations(ctx: dict[str, Any]) -> dict[str, Any]:
    """Run exact i128 E8 Vault 1/5 WIN & Simple Variants simulations across all 24 portfolios."""
    pulse_ts_ns = [int(t) for t in (ctx.get("pulse_ts_ns") or ())]
    n_p = len(pulse_ts_ns)
    n_hours = max(1, n_p // 60) if n_p > 0 else 0
    ck_idxs = [min((h + 1) * 60, n_p - 1) if h < n_hours - 1 else (n_p - 1) for h in range(n_hours)]
    ck_ts, up_raw = [pulse_ts_ns[i] for i in ck_idxs], (ctx.get("meta") or {}).get("uptime_h")
    uptime_h = (float(up_raw) if isinstance(up_raw, (int, float)) and not isinstance(up_raw, bool) and math.isfinite(up_raw) and up_raw > 0
                else (((pulse_ts_ns[-1] - pulse_ts_ns[0]) / 3_600_000_000_000.0) if n_p >= 2 and pulse_ts_ns[-1] > pulse_ts_ns[0] else float(max(n_hours, 1))))
    bar_idx = {s: ([int(b["ts_ns"]) for b in bs], [int(b["close_mid_e8"]) for b in bs]) for s, bs in (ctx.get("market_bars_by_sym") or {}).items() if bs}
    rev_raw, rev_map = ctx.get("reverted_legs") or {}, {b: {} for b in ("cycle_v2", "ref_l2b", "ref_l2a")}
    for bkt in rev_map:
        for lg in rev_raw.get(bkt) or (): rev_map[bkt].setdefault((str(lg["arm"]), str(lg["tier"])), []).append(lg)

    by_port, mtm_curves, opw_curves, vl_curves, sym_hourly, global_drift = {}, {}, {}, {}, {}, 0
    for arm in TARGET_ARMS:
        spec = REF_BASE_VARIANTS if arm in REF_ARMS else V2_BASE_VARIANTS
        for tier in TIERS:
            if not (pf := (ctx.get("portfolios") or {}).get((arm, tier))): continue
            w0, pulses, trs = int(pf.get("w0_e8") or TIER_W0_E8[tier]), pf.get("regime_pulses") or [], pf["trades"]
            if pulses:
                opw_act, vl_act, upnl_act = [int(p[2]) for p in pulses], [int(p[3]) for p in pulses], [int(p[4]) for p in pulses]
                rn_act, pts_eff = [opw_act[i] + vl_act[i] - w0 for i in range(len(pulses))], [int(p[1]) for p in pulses]
            else:
                sn = pf.get("latest_snapshot") or {}
                opw_act, vl_act, upnl_act = [int(sn.get("wallet_e8") or w0)], [int(sn.get("vault_locked_e8") or 0)], [int(sn.get("unrealized_pnl_e8") or 0)]
                rn_act, pts_eff = [opw_act[0] + vl_act[0] - w0], [int(sn.get("ts_ns") or 0)]
            pr_trs = [t for t in trs if str(t.get("exit_reason") or "") == "PruneEmergency"]
            l2b_f = sum(int(t.get("fee_out_e8") or 0) for t in pr_trs if str(t.get("prune_class") or "").upper().startswith("L2B"))
            l2a_f = sum(int(t.get("fee_out_e8") or 0) for t in pr_trs if str(t.get("prune_class") or "").upper().startswith("L2A"))
            fees = (sum(int(t.get("fee_out_e8") or 0) for t in trs if str(t.get("exit_reason") or "") == "CycleFlushV2"),
                    l2b_f, l2a_f, sum(int(t.get("fee_out_e8") or 0) for t in pr_trs) - l2b_f - l2a_f)
            liq_ts = max((int(t["close_ts_ns"]) for t in trs if str(t.get("exit_reason") or "") == "IsolatedLiquidation"), default=None)
            p_ck_idxs = ck_idxs if len(pts_eff) == n_p else [min((h + 1) * 60, len(pts_eff) - 1) if h < n_hours - 1 else (len(pts_eff) - 1) for h in range(n_hours)]
            p_ck_ts = ck_ts if len(pts_eff) == n_p else [pts_eff[i] for i in p_ck_idxs]
            pkey, by_port[f"{arm}|{tier}"] = f"{arm}|{tier}", {}
            l2b_l, l2a_l, cyc_l = rev_map["ref_l2b"].get((arm, tier), ()), rev_map["ref_l2a"].get((arm, tier), ()), rev_map["cycle_v2"].get((arm, tier), ())
            seen: set[int] = set()
            pure_l = [lg for lg in (*l2b_l, *l2a_l) if not (int(lg["trade_id"]) in seen or seen.add(int(lg["trade_id"])))]
            leg_by_mode = {"REF_ACTUAL": [], "V2_ACTUAL": [], "REF_NOVAULT": list(l2b_l), "REF_PURE": pure_l, "V2_NOCYCLE": list(cyc_l)}
            for bmode, vlist in spec:
                rlegs = leg_by_mode[bmode]
                liq_ts_mode = max(([liq_ts] if liq_ts is not None else []) + [int(g["cf_close_ts_ns"]) for g in rlegs if g.get("outcome") == "HIT_LIQ" and g.get("cf_close_ts_ns") is not None], default=None)
                base = _build_base_state(pf, pts_eff, rn_act, upnl_act, rlegs)
                sym_hourly[(arm, tier, bmode)] = _build_symbol_hourly(pf, rlegs, base["rev_tids"], base["orig_by_tid"], p_ck_idxs, p_ck_ts, bar_idx)
                for var, rule in vlist:
                    rec, opw_s, vl_s, md = _run_variant(pf, base, bmode, var, rule, pts_eff, vl_act, opw_act, fees, liq_ts_mode, uptime_h)
                    global_drift, by_port[pkey][var] = max(global_drift, md), rec
                    mtm_curves[(arm, tier, var)], opw_curves[(arm, tier, var)], vl_curves[(arm, tier, var)] = base["e_mtm_net"], opw_s, vl_s

    by_fs, proxy_by_fam = {}, {}
    for fam_lbl, fam_list in FAM_GROUPS:
        by_fs[fam_lbl] = {}
        r_arms, v_arms = tuple(a for a in REF_ARMS if ARM_FAMILY[a] in fam_list), tuple(a for a in V2_ARMS if ARM_FAMILY[a] in fam_list)
        for sc_lbl, sc_tiers in SCALES:
            by_fs[fam_lbl][sc_lbl] = {
                var: _aggregate_group([by_port[f"{a}|{t}"][var] for a, t in pairs], [mtm_curves[(a, t, var)] for a, t in pairs], [opw_curves[(a, t, var)] for a, t in pairs], uptime_h)
                for arms, vset in ((r_arms, REF_VARIANTS), (v_arms, V2_VARIANTS)) for var in vset
                if (pairs := [(a, t) for a in arms for t in sc_tiers if var in by_port.get(f"{a}|{t}", {})])
            }
        proxy_by_fam[fam_lbl] = {var: {k: agg[k] for k in PROXY_KEYS} for var, agg in by_fs[fam_lbl]["All"].items()}
    return {
        "global_max_abs_drift_e8": global_drift, "by_portfolio": by_port, "by_family_scale": by_fs,
        "compound_proxy_bounds": {"epistemic_tag": "[MODEL_PROXY]", "by_family": proxy_by_fam},
        "_in_memory": {"mtm_curves_e8": mtm_curves, "opw_curves_e8": opw_curves, "vl_curves_e8": vl_curves, "symbol_hourly_e8": sym_hourly, "n_hours": n_hours},
    }
