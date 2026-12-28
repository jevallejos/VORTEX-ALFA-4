"""Exact i128 E8 Option 1 (1/7-1/5-1/4) + HWM_MTM + HybVolCap Simulator for Lab V4.4."""

from __future__ import annotations

import bisect
import math
from typing import Any

from lab_v44_vault15_simple.mod_sim_vault15 import (
    FAM_GROUPS, PROXY_KEYS, _build_base_state, _build_symbol_hourly, _max_dd_pct, _pct, _r, _tr_px_qty,
)
from . import (
    ARM_FAMILY, E8, LARGE_TIERS, LIQ_BUFFER_DEN, LIQ_BUFFER_NUM, OPT1_STATIC_MAP, REAL_TIERS,
    REF_ARMS, RULE_SPECS, SIM_REF_BASES, SIM_V2_BASES, SMALL_TIERS, TARGET_ARMS, TIER_W0_E8,
    V2_ARMS, VAULT_RULES, leg_fee_e8, notional_e8, resolve_opt1_divisor, usd_e8, variant_key,
)

REF_BASE_SPECS = (("REF_ACTUAL", (("REF_ACTUAL", "ACTUAL"),)), *tuple((m, tuple((variant_key(m, r), r) for r in VAULT_RULES)) for m in SIM_REF_BASES))
V2_BASE_SPECS = (("V2_ACTUAL", (("V2_ACTUAL", "ACTUAL"),)), *tuple((m, tuple((variant_key(m, r), r) for r in VAULT_RULES)) for m in SIM_V2_BASES))
REF_VARIANTS, V2_VARIANTS = tuple(v for _, vs in REF_BASE_SPECS for v, _ in vs), tuple(v for _, vs in V2_BASE_SPECS for v, _ in vs)
SCALES = (("All", REAL_TIERS), ("Small", SMALL_TIERS), ("Large", LARGE_TIERS))


def _tps_metrics(w0: int, win_sum: int, win_cnt: int, ret_frac: float) -> tuple[float, float]:
    if win_cnt <= 0 or win_sum <= 0: return 0.0, 0.0
    avg_w, buf = win_sum / win_cnt, w0 * LIQ_BUFFER_NUM / LIQ_BUFFER_DEN
    return _r(buf / (avg_w * max(0.05, ret_frac)), 4), _r(buf / avg_w, 4)


def _red_upnl_stats(opw_c: list[int], upnl_c: list[int], w0: int) -> tuple[int, float, int]:
    reds = [o for o, u in zip(opw_c, upnl_c) if u < 0]
    avg_e8 = int(round(sum(reds) / len(reds))) if reds else 0
    return avg_e8, _pct(avg_e8, w0), len(reds)


def _open_upnl_taker(bar_idx: dict[str, tuple[list[int], list[int]]], sym: str, side: str, epx: int, qty: int, ts_ns: int) -> int:
    if epx <= 0 or qty <= 0: return 0
    if not (pair := bar_idx.get(sym)): return -leg_fee_e8(notional_e8(epx, qty), True)
    idx = bisect.bisect_right(pair[0], ts_ns) - 1
    px = pair[1][idx] if idx >= 0 else pair[1][0]
    return -leg_fee_e8(notional_e8(epx, qty), True) if px <= 0 else ((((px - epx) if side == "Long" else (epx - px)) * qty) // E8 - leg_fee_e8(notional_e8(px, qty), True))


def apply_opt1_hwm_step(
    op_wallet_e8: int, vault_locked_e8: int, open_upnl_e8: int, w0_e8: int,
    net_e8: int, wins_since_deposit: int, tier: str, rule: str,
) -> dict[str, int]:
    """Pure exact integer step for Option 1 (FLAT/STATIC/DYNAMIC) with HWM_OPW or HWM_MTM."""
    if rule not in RULE_SPECS: raise ValueError(f"Unsupported vault rule: {rule}")
    if tier not in OPT1_STATIC_MAP: raise ValueError(f"Unsupported tier: {tier}")
    opw, vl, upnl, w0, net, wsd = int(op_wallet_e8), int(vault_locked_e8), int(open_upnl_e8), int(w0_e8), int(net_e8), int(wins_since_deposit)
    div_mode, lock_mode = RULE_SPECS[rule]
    divisor = resolve_opt1_divisor(tier, opw, div_mode)
    out = {"wins_since_deposit": wsd, "divisor": divisor, "deposit_e8": 0, "skipped_opw_cnt": 0, "skipped_opw_e8": 0,
           "clamped_opw_cnt": 0, "skipped_mtm_cnt": 0, "skipped_mtm_e8": 0, "decap_below_w0": 0, "decap_below_mtm_w0": 0}
    if net <= 0: return out
    if (new_wsd := wsd + 1) < divisor: out["wins_since_deposit"] = new_wsd; return out
    cand, avail_opw, e_mtm_post = net, opw - w0, opw + vl + upnl
    if avail_opw <= 0: dep, sk_oc, sk_oe, cl_oc, sk_mc, sk_me = 0, 1, cand, 0, 0, 0
    elif lock_mode == "HWM_MTM" and e_mtm_post < w0: dep, sk_oc, sk_oe, cl_oc, sk_mc, sk_me = 0, 0, 0, 0, 1, cand
    elif avail_opw >= cand: dep, sk_oc, sk_oe, cl_oc, sk_mc, sk_me = cand, 0, 0, 0, 0, 0
    else: dep, sk_oc, sk_oe, cl_oc, sk_mc, sk_me = avail_opw, 0, cand - avail_opw, 1, 0, 0
    return {"wins_since_deposit": 0, "divisor": divisor, "deposit_e8": dep, "skipped_opw_cnt": sk_oc, "skipped_opw_e8": sk_oe,
            "clamped_opw_cnt": cl_oc, "skipped_mtm_cnt": sk_mc, "skipped_mtm_e8": sk_me,
            "decap_below_w0": int(dep > 0 and (opw - dep) < w0), "decap_below_mtm_w0": int(dep > 0 and e_mtm_post < w0)}


def simulate_synthetic_opt1_ledger(
    w0_e8: int, tier: str, trades: list[dict[str, Any]], rule: str, eof_upnl_e8: int = 0,
) -> dict[str, Any]:
    """Pure exact i128 E8 synthetic ledger simulator with per-trade conservation check."""
    if rule not in RULE_SPECS: raise ValueError(f"Unsupported vault rule: {rule}")
    if tier not in OPT1_STATIC_MAP: raise ValueError(f"Unsupported tier: {tier}")
    w0, eof_up, div_mode = int(w0_e8), int(eof_upnl_e8), RULE_SPECS[rule][0]
    rn = vl = wsd = win_tot = dep_cnt = band_tr = sk_oc = sk_oe = cl_c = sk_mc = sk_me = dw0 = dmtm = 0
    opw = min_opw = min_eff = w0
    prev_div = resolve_opt1_divisor(tier, w0, div_mode); divs: set[int] = {prev_div}
    for tr in sorted(trades, key=lambda t: int(t.get("ts_ns", 0))):
        net, tr_up = int(tr["net_e8"]), int(tr.get("open_upnl_e8") or 0)
        rn, opw, win_tot = rn + net, opw + net, win_tot + int(net > 0)
        st = apply_opt1_hwm_step(opw, vl, tr_up, w0, net, wsd, tier, rule)
        if (d := st["divisor"]) != prev_div: band_tr, prev_div = band_tr + 1, d
        divs.add(d); wsd = st["wins_since_deposit"]
        if (dep := st["deposit_e8"]) > 0: opw, vl, dep_cnt = opw - dep, vl + dep, dep_cnt + 1
        sk_oc, sk_oe, cl_c = sk_oc + st["skipped_opw_cnt"], sk_oe + st["skipped_opw_e8"], cl_c + st["clamped_opw_cnt"]
        sk_mc, sk_me, dw0, dmtm = sk_mc + st["skipped_mtm_cnt"], sk_me + st["skipped_mtm_e8"], dw0 + st["decap_below_w0"], dmtm + st["decap_below_mtm_w0"]
        min_opw, min_eff = min(min_opw, opw), min(min_eff, opw + tr_up)
        if (opw + vl + tr_up - w0) - (rn + tr_up) != 0: raise AssertionError("Synthetic opt1 ledger conservation drift")
    min_eff, e_mtm = min(min_eff, opw + eof_up), opw + vl + eof_up
    if (drift := (e_mtm - w0) - (rn + eof_up)) != 0: raise AssertionError("Synthetic opt1 ledger EOF conservation drift")
    return {"w0_e8": w0, "tier": tier, "rule": rule, "op_wallet_e8": opw, "vault_locked_e8": vl, "open_upnl_e8": eof_up,
            "realized_net_e8": rn, "e_mtm_e8": e_mtm, "e_mtm_net_e8": e_mtm - w0, "drift_e8": drift, "wins_since_deposit": wsd,
            "min_opw_e8": min_opw, "min_opw_pct_w0": _pct(min_opw, w0), "min_effective_equity_e8": min_eff,
            "min_effective_equity_pct_w0": _pct(min_eff, w0), "decap_deposits_below_w0": dw0, "decap_deposits_below_mtm_w0": dmtm,
            "skipped_below_opw_cnt": sk_oc, "skipped_below_opw_e8": sk_oe, "skipped_below_mtm_cnt": sk_mc, "skipped_below_mtm_e8": sk_me,
            "clamped_partial_cnt": cl_c, "skipped_total_cnt": sk_oc + sk_mc, "skipped_total_e8": sk_oe + sk_me,
            "win_total_cnt": win_tot, "win_deposits_cnt": dep_cnt, "band_transitions_cnt": band_tr, "divisors_used": sorted(divs)}


def _build_base_state_filtered(
    pf: dict[str, Any], pulse_ts_ns: list[int], realized_act: list[int], upnl_act: list[int], rev_legs: list[dict[str, Any]],
    filtered_tids: frozenset[int], fund_ev_map: dict[tuple[str, str, int], list[tuple[int, int]]], bar_idx: dict[str, tuple[list[int], list[int]]],
) -> dict[str, Any]:
    eff_legs = [lg for lg in rev_legs if int(lg["trade_id"]) not in filtered_tids] if filtered_tids else rev_legs
    base = _build_base_state(pf, pulse_ts_ns, realized_act, upnl_act, eff_legs)
    if not filtered_tids: base["filtered_tids"] = frozenset(); return base
    w0, n, arm, tier = int(pf["w0_e8"]), len(pulse_ts_ns), str(pf["arm"]), str(pf["tier"])
    f_diff_rn, f_upnl, f_deltas, matched = [0] * n, [0] * n, [], set()
    for tr in pf["trades"]:
        if (tid := int(tr["trade_id"])) not in filtered_tids: continue
        matched.add(tid)
        fts = int(tr.get("first_fill_ts_ns") or tr.get("order_sent_ts_ns") or tr["close_ts_ns"])
        cts, fee_in = int(tr["close_ts_ns"]), int(tr.get("fee_in_e8") or 0)
        close_cf, fund_tot = int(tr["gross_e8"]) - int(tr["fee_out_e8"]), int(tr.get("funding_e8") or 0)
        if n > 0: f_diff_rn[min(bisect.bisect_left(pulse_ts_ns, fts), n - 1)] += fee_in
        f_deltas.append((fts, fee_in))
        if fund_tot != 0:
            fevs = [(int(ft), int(fc)) for ft, fc in (fund_ev_map.get((arm, tier, tid)) or ())]
            if not fevs or sum(fc for _, fc in fevs) != fund_tot: fevs = [(cts, fund_tot)]
            for ft, fc in fevs:
                if n > 0: f_diff_rn[min(bisect.bisect_left(pulse_ts_ns, ft), n - 1)] += fc
                f_deltas.append((ft, fc))
        if n > 0: f_diff_rn[min(bisect.bisect_left(pulse_ts_ns, cts), n - 1)] -= close_cf
        f_deltas.append((cts, -close_cf))
        (epx, qty), sym, side = _tr_px_qty(tr), str(tr["symbol"]), str(tr.get("side") or "Long")
        for p in range(bisect.bisect_left(pulse_ts_ns, fts), bisect.bisect_left(pulse_ts_ns, cts)):
            f_upnl[p] -= _open_upnl_taker(bar_idx, sym, side, epx, qty, pulse_ts_ns[p])
    rn_s, up_s, em_n, em_s, acc = base["realized_sim"], base["upnl_sim"], base["e_mtm_net"], base["e_mtm_sim"], 0
    for p in range(n):
        acc += f_diff_rn[p]; rn_s[p] += acc; up_s[p] += f_upnl[p]; em_n[p], em_s[p] = rn_s[p] + up_s[p], w0 + rn_s[p] + up_s[p]
    f_deltas.sort(key=lambda x: x[0]); fd_ts, fd_pref, fd_acc = [x[0] for x in f_deltas], [], 0
    for _, dv in f_deltas: fd_acc += dv; fd_pref.append(fd_acc)
    leg_ci, new_stream = {int(lg["trade_id"]): lg.get("cf_close_pseq_idx") for lg in eff_legs}, []
    for ev in base["stream"]:
        if ev["is_cf"] == 0 and ev["tid"] in matched: continue
        ci = leg_ci.get(ev["tid"]) if ev["is_cf"] == 1 else None
        if ci is not None and 0 <= int(ci) < n: ev["rn_sim"] = rn_s[int(ci)]
        else: ev["rn_sim"] += (fd_pref[k - 1] if (k := bisect.bisect_right(fd_ts, ev["ts_ns"])) > 0 else 0)
        new_stream.append(ev)
    skip_tids = base["rev_tids"] | matched
    ot = [int(op.get("entry_ts_ns") or 0) for op in (pf.get("open_positions") or ())] + [
        min(int(t.get("first_fill_ts_ns") or 0), int(t["close_ts_ns"])) for t in pf["trades"] if int(t["trade_id"]) not in skip_tids]
    for lg in eff_legs:
        fts = int((base["orig_by_tid"].get(int(lg["trade_id"])) or {}).get("first_fill_ts_ns") or 0)
        ot.append(min(fts, int(lg["cf_close_ts_ns"])) if (lg.get("outcome") != "OPEN_AT_EOF" and lg.get("cf_close_ts_ns") is not None) else fts)
    base["stream"], base["open_times"], base["filtered_tids"] = new_stream, sorted(ot), frozenset(matched)
    return base


def _pack_metrics(
    tag: str, w0: int, opw: int, vl: int, upnl: int, rn: int, em_net: int, drift: int, dw0: int, dmtm: int,
    sk_oc: int, sk_oe: int, sk_mc: int, sk_me: int, cl_c: int, min_opw: int, min_opw_pct: float, min_eff: int,
    min_eff_pct: float, avg_red_e8: int, avg_red_pct: float, red_cnt: int, below_w0: int, dd_m: float, dd_o: float,
    wc: int, dep_cnt: int, win_sum: int, tps_reb: float, tps_rec: float, vl_pre: int, vl_surv: int, tkr_f: int,
    p_dlt: int, mean_r: float, min_r: float, max_r: float, tr_tr: int, pl_tr: int, divs: list[int], up_h: float, extra: dict[str, Any],
) -> dict[str, Any]:
    sk_tc, sk_te, avg_w = sk_oc + sk_mc, sk_oe + sk_me, (int(round(win_sum / wc)) if wc > 0 else 0)
    return {
        **extra, "epistemic_tag": tag, "w0_e8": w0, "w0_usd": usd_e8(w0, 2), "op_wallet_e8": opw, "op_wallet_usd": usd_e8(opw),
        "vault_locked_e8": vl, "vault_locked_usd": usd_e8(vl), "vl_pct_w0": _pct(vl, w0), "vl_per_day_usd": _r((vl / E8) * 24.0 / up_h, 4),
        "open_upnl_e8": upnl, "open_upnl_usd": usd_e8(upnl), "realized_net_e8": rn, "realized_net_usd": usd_e8(rn), "e_mtm_e8": w0 + em_net,
        "e_mtm_net_e8": em_net, "e_mtm_net_usd": usd_e8(em_net), "e_mtm_pct_w0": _pct(em_net, w0), "drift_e8": drift,
        "decap_deposits_below_w0": dw0, "decap_deposits_below_mtm_w0": dmtm, "skipped_below_opw_cnt": sk_oc, "skipped_below_opw_e8": sk_oe,
        "skipped_below_opw_usd": usd_e8(sk_oe), "skipped_below_mtm_cnt": sk_mc, "skipped_below_mtm_e8": sk_me, "skipped_below_mtm_usd": usd_e8(sk_me),
        "clamped_partial_cnt": cl_c, "skipped_total_cnt": sk_tc, "skipped_total_e8": sk_te, "skipped_total_usd": usd_e8(sk_te),
        "min_opw_e8": min_opw, "min_opw_pct_w0": min_opw_pct, "min_effective_equity_e8": min_eff, "min_effective_equity_pct_w0": min_eff_pct,
        "avg_opw_during_red_upnl_e8": avg_red_e8, "avg_opw_during_red_upnl_usd": usd_e8(avg_red_e8), "avg_opw_during_red_upnl_pct_w0": avg_red_pct,
        "red_upnl_pulses_cnt": red_cnt, "below_w0_pulses": below_w0, "max_dd_mtm_pct": dd_m, "max_dd_opw_pct": dd_o, "win_total_cnt": wc,
        "win_deposits_cnt": dep_cnt, "win_sum_e8": win_sum, "avg_win_e8": avg_w, "avg_win_usd": usd_e8(avg_w),
        "tps_to_rebuild_1_liq_buffer": tps_reb, "tps_post_liq_recovery_hwm": tps_rec, "vl_locked_before_liq_e8": vl_pre,
        "vl_locked_before_liq_usd": usd_e8(vl_pre), "vl_surviving_after_liq_e8": vl_surv, "vl_surviving_after_liq_usd": usd_e8(vl_surv),
        "taker_flush_fees_e8": tkr_f, "taker_flush_fees_usd": usd_e8(tkr_f), "proxy_e_mtm_net_e8": em_net + p_dlt,
        "proxy_e_mtm_net_usd": usd_e8(em_net + p_dlt), "proxy_delta_e_mtm_e8": p_dlt, "proxy_delta_e_mtm_usd": usd_e8(p_dlt),
        "mean_clip_ratio": mean_r, "min_clip_ratio": min_r, "max_clip_ratio": max_r, "band_transitions_trade_cnt": tr_tr,
        "band_transitions_pulse_cnt": pl_tr, "divisors_used": divs,
    }


def _run_variant(
    pf: dict[str, Any], base: dict[str, Any], base_mode: str, variant: str, rule: str, pts: list[int],
    vl_act: list[int], opw_act: list[int], fees: tuple[int, int, int, int], liq_ts: int | None, up_h: float,
) -> tuple[dict[str, Any], list[int], list[int], int, float]:
    w0, n, tier = int(pf["w0_e8"]), len(pts), str(pf["tier"])
    rn_sim, up_sim, e_mtm_sim, e_mtm_net, stream = base["realized_sim"], base["upnl_sim"], base["e_mtm_sim"], base["e_mtm_net"], base["stream"]
    vl_cum = wsd = wc = win_sum = win_dsum = dep_cnt = proxy_rn_dlt = tr_tr = pl_tr = sk_oc = sk_oe = cl_c = sk_mc = sk_me = dw0 = dmtm = 0
    deposits, ratios, divs = [], [], set()
    if rule == "ACTUAL":
        vl_sim, wc, win_sum = list(vl_act), sum(1 for e in stream if e["net_e8"] > 0), sum(e["net_e8"] for e in stream if e["net_e8"] > 0)
        act_p = [p for p in range(n) if vl_act[p] > (vl_act[p - 1] if p > 0 else 0)]
        dep_cnt, ratios = len(act_p), [1.0] * len(stream)
        dw0, dmtm = sum(1 for p in act_p if opw_act[p] < w0), sum(1 for p in act_p if (opw_act[p] + vl_act[p] + up_sim[p]) < w0)
    else:
        div_mode = RULE_SPECS[rule][0]
        prev_td = resolve_opt1_divisor(tier, w0, div_mode); divs.add(prev_td)
        for ev in stream:
            ts, net, p_pre = ev["ts_ns"], ev["net_e8"], bisect.bisect_left(pts, ev["ts_ns"]) - 1
            ratio = max(0, w0 + ev["rn_sim"] - net - vl_cum) / max(1, w0 + ev["rn_act"] - net - (vl_act[p_pre] if p_pre >= 0 else 0))
            ratios.append(ratio); proxy_rn_dlt += int(round(net * ratio)) - net
            up_live = up_sim[max(0, min(n - 1, bisect.bisect_right(pts, ts) - 1))] if n > 0 else 0
            st = apply_opt1_hwm_step(w0 + ev["rn_sim"] - vl_cum, vl_cum, up_live, w0, net, wsd, tier, rule)
            if (d := st["divisor"]) != prev_td: tr_tr, prev_td = tr_tr + 1, d
            divs.add(d); wsd = st["wins_since_deposit"]
            if net > 0: wc, win_sum, win_dsum = wc + 1, win_sum + net, win_dsum + d
            if (dep := st["deposit_e8"]) > 0: vl_cum, dep_cnt = vl_cum + dep, dep_cnt + 1; deposits.append((ts, dep))
            sk_oc, sk_oe, cl_c = sk_oc + st["skipped_opw_cnt"], sk_oe + st["skipped_opw_e8"], cl_c + st["clamped_opw_cnt"]
            sk_mc, sk_me, dw0, dmtm = sk_mc + st["skipped_mtm_cnt"], sk_me + st["skipped_mtm_e8"], dw0 + st["decap_below_w0"], dmtm + st["decap_below_mtm_w0"]
        vl_sim, d_idx, n_dep, acc_vl = [0] * n, 0, len(deposits), 0
        for p in range(n):
            while d_idx < n_dep and deposits[d_idx][0] <= pts[p]: acc_vl, d_idx = acc_vl + deposits[d_idx][1], d_idx + 1
            vl_sim[p] = acc_vl
    opw_sim = [w0 + rn_sim[p] - vl_sim[p] for p in range(n)]
    if rule != "ACTUAL":
        div_mode, prev_pd = RULE_SPECS[rule][0], resolve_opt1_divisor(tier, w0, RULE_SPECS[rule][0])
        for opw_p in opw_sim:
            if (pd := resolve_opt1_divisor(tier, opw_p, div_mode)) != prev_pd: pl_tr, prev_pd = pl_tr + 1, pd
            divs.add(pd)
    max_drift = 0
    for p in range(n):
        if (dp := (opw_sim[p] + vl_sim[p] + up_sim[p] - w0) - (rn_sim[p] + up_sim[p])) != 0:
            raise AssertionError(f"Conservation drift {dp} at {pf['arm']}|{tier}|{variant} pulse {p}")
        max_drift = max(max_drift, abs(dp))
    eof_opw, eof_vl, eof_up, eof_rn, eof_net = opw_sim[-1], vl_sim[-1], up_sim[-1], rn_sim[-1], e_mtm_net[-1]
    min_opw, min_eff = min(opw_sim), min(opw_sim[p] + up_sim[p] for p in range(n))
    avg_red_e8, avg_red_pct, red_cnt = _red_upnl_stats(opw_sim, up_sim, w0)
    d_eff = (win_dsum / wc) if (rule != "ACTUAL" and wc > 0) else (float(resolve_opt1_divisor(tier, w0, RULE_SPECS[rule][0])) if rule != "ACTUAL" else 0.0)
    ret_frac = (max(0.05, min(1.0, 1.0 - (eof_vl / win_sum))) if win_sum > 0 else 1.0) if rule == "ACTUAL" else ((d_eff - 1.0) / d_eff)
    tps_reb, tps_rec = _tps_metrics(w0, win_sum, wc, ret_frac)
    vl_pre = (vl_sim[max(0, bisect.bisect_right(pts, liq_ts) - 1)] if rule == "ACTUAL" else sum(d for ts, d in deposits if ts <= liq_ts)) if liq_ts is not None else 0
    v2_f, l2b_f, l2a_f, oth_f = fees
    tkr_f = v2_f if variant == "V2_ACTUAL" else ((l2b_f + l2a_f + oth_f) if variant == "REF_ACTUAL" else 0)
    p_dlt = 0 if rule == "ACTUAL" else (proxy_rn_dlt + int(round(eof_up * (max(0.0, eof_opw) / max(1, opw_act[-1])))) - eof_up)
    tag = "[EMPIRICAL_REAL_90H]" if variant in ("REF_ACTUAL", "V2_ACTUAL") else ("[COUNTERFACTUAL_VOLCAP_FILTER]" if base["filtered_tids"] else ("[COUNTERFACTUAL_E8]" if base["rev_legs"] else "[EXACT_REACCOUNTING_E8]"))
    rec = _pack_metrics(
        tag, w0, eof_opw, eof_vl, eof_up, eof_rn, eof_net, max_drift, dw0, dmtm, sk_oc, sk_oe, sk_mc, sk_me, cl_c, min_opw, _pct(min_opw, w0),
        min_eff, _pct(min_eff, w0), avg_red_e8, avg_red_pct, red_cnt, sum(1 for x in opw_sim if x < w0), _max_dd_pct(e_mtm_sim, w0),
        _max_dd_pct(opw_sim, w0), wc, dep_cnt, win_sum, tps_reb, tps_rec, vl_pre, (eof_vl if liq_ts is not None else 0), tkr_f, p_dlt,
        (_r(sum(ratios) / len(ratios), 6) if ratios else 1.0), (_r(min(ratios), 6) if ratios else 1.0), (_r(max(ratios), 6) if ratios else 1.0),
        tr_tr, pl_tr, sorted(divs), up_h, {"arm": pf["arm"], "tier": tier, "family": pf["family"], "base_mode": base_mode, "rule": rule,
        "zero_cycle_v2": bool(pf.get("zero_cycle_v2")), "reverted_legs_cnt": len(base["rev_legs"]), "volcap_filtered_cnt": len(base["filtered_tids"])},
    )
    return rec, opw_sim, vl_sim, max_drift, ret_frac


def _aggregate_group(
    recs: list[dict[str, Any]], mtm_cs: list[list[int]], opw_cs: list[list[int]], upnl_cs: list[list[int]], ret_fs: list[float], up_h: float,
) -> dict[str, Any]:
    s = lambda k: sum(r[k] for r in recs)
    w0, n_p = s("w0_e8"), min((len(c) for c in mtm_cs), default=0)
    agg_mtm, agg_opw, agg_up = [w0 + sum(c[p] for c in mtm_cs) for p in range(n_p)], [sum(c[p] for c in opw_cs) for p in range(n_p)], [sum(c[p] for c in upnl_cs) for p in range(n_p)]
    agg_eff, (avg_red_e8, avg_red_pct, red_cnt) = [agg_opw[p] + agg_up[p] for p in range(n_p)], _red_upnl_stats(agg_opw, agg_up, w0)
    w_sum, w_cnt = s("win_sum_e8"), s("win_total_cnt")
    w_ret = (sum(r["win_sum_e8"] * rf for r, rf in zip(recs, ret_fs)) / w_sum if w_sum > 0 else (sum(r["win_total_cnt"] * rf for r, rf in zip(recs, ret_fs)) / w_cnt if w_cnt > 0 else 1.0))
    tps_reb, tps_rec = _tps_metrics(w0, w_sum, w_cnt, w_ret)
    tags = {r["epistemic_tag"] for r in recs}
    tag = "[EMPIRICAL_REAL_90H]" if tags == {"[EMPIRICAL_REAL_90H]"} else ("[COUNTERFACTUAL_VOLCAP_FILTER]" if "[COUNTERFACTUAL_VOLCAP_FILTER]" in tags else ("[COUNTERFACTUAL_E8]" if "[COUNTERFACTUAL_E8]" in tags else "[EXACT_REACCOUNTING_E8]"))
    return _pack_metrics(
        tag, w0, s("op_wallet_e8"), s("vault_locked_e8"), s("open_upnl_e8"), s("realized_net_e8"), s("e_mtm_net_e8"), max(r["drift_e8"] for r in recs),
        s("decap_deposits_below_w0"), s("decap_deposits_below_mtm_w0"), s("skipped_below_opw_cnt"), s("skipped_below_opw_e8"), s("skipped_below_mtm_cnt"),
        s("skipped_below_mtm_e8"), s("clamped_partial_cnt"), (min(agg_opw) if agg_opw else w0), _r(min(r["min_opw_pct_w0"] for r in recs), 4),
        (min(agg_eff) if agg_eff else w0), _r(min(r["min_effective_equity_pct_w0"] for r in recs), 4), avg_red_e8, avg_red_pct, red_cnt,
        s("below_w0_pulses"), _max_dd_pct(agg_mtm, w0), _max_dd_pct(agg_opw, w0), w_cnt, s("win_deposits_cnt"), w_sum, tps_reb, tps_rec,
        s("vl_locked_before_liq_e8"), s("vl_surviving_after_liq_e8"), s("taker_flush_fees_e8"), s("proxy_delta_e_mtm_e8"),
        _r(s("mean_clip_ratio") / len(recs), 6), _r(min(r["min_clip_ratio"] for r in recs), 6), _r(max(r["max_clip_ratio"] for r in recs), 6),
        s("band_transitions_trade_cnt"), s("band_transitions_pulse_cnt"), sorted({d for r in recs for d in r["divisors_used"]}), up_h, {"portfolios_cnt": len(recs)},
    )


def run_opt1_hwm_simulations(ctx: dict[str, Any], volcap_audit: dict[str, Any]) -> dict[str, Any]:
    """Run exact i128 E8 Option 1 + HWM_MTM + HybVolCap simulations across all 24 portfolios."""
    pulse_ts_ns = [int(t) for t in (ctx.get("pulse_ts_ns") or ())]
    n_p, n_hours = len(pulse_ts_ns), (max(1, len(pulse_ts_ns) // 60) if pulse_ts_ns else 0)
    ck_idxs = [min((h + 1) * 60, n_p - 1) if h < n_hours - 1 else (n_p - 1) for h in range(n_hours)]
    ck_ts, up_raw = [pulse_ts_ns[i] for i in ck_idxs], (ctx.get("meta") or {}).get("uptime_h")
    up_h = (float(up_raw) if isinstance(up_raw, (int, float)) and not isinstance(up_raw, bool) and math.isfinite(up_raw) and up_raw > 0
            else (((pulse_ts_ns[-1] - pulse_ts_ns[0]) / 3_600_000_000_000.0) if n_p >= 2 and pulse_ts_ns[-1] > pulse_ts_ns[0] else float(max(n_hours, 1))))
    bar_idx = {s: ([int(b["ts_ns"]) for b in bs], [int(b["close_mid_e8"]) for b in bs]) for s, bs in (ctx.get("market_bars_by_sym") or {}).items() if bs}
    rev_raw, rev_map = ctx.get("reverted_legs") or {}, {b: {} for b in ("cycle_v2", "ref_l2b", "ref_l2a")}
    for bkt in rev_map:
        for lg in rev_raw.get(bkt) or (): rev_map[bkt].setdefault((str(lg["arm"]), str(lg["tier"])), []).append(lg)
    vc_mem = (volcap_audit or {}).get("_in_memory") or {}
    ftids_by_port, fund_ev_map = vc_mem.get("filtered_trade_ids_by_port") or {}, vc_mem.get("funding_events_by_port_tid") or {}
    by_port, mtm_cs, opw_cs, vl_cs, upnl_cs, sym_h, ret_map, global_drift = {}, {}, {}, {}, {}, {}, {}, 0
    for arm in TARGET_ARMS:
        spec = REF_BASE_SPECS if arm in REF_ARMS else V2_BASE_SPECS
        for tier in REAL_TIERS:
            if not (pf := (ctx.get("portfolios") or {}).get((arm, tier))): continue
            w0, pulses, trs = int(pf.get("w0_e8") or TIER_W0_E8[tier]), pf.get("regime_pulses") or [], pf["trades"]
            sn = pf.get("latest_snapshot") or {}
            opw_act = [int(p[2]) for p in pulses] if pulses else [int(sn.get("wallet_e8") or w0)]
            vl_act = [int(p[3]) for p in pulses] if pulses else [int(sn.get("vault_locked_e8") or 0)]
            upnl_act = [int(p[4]) for p in pulses] if pulses else [int(sn.get("unrealized_pnl_e8") or 0)]
            pts_eff = [int(p[1]) for p in pulses] if pulses else [int(sn.get("ts_ns") or 0)]
            rn_act = [opw_act[i] + vl_act[i] - w0 for i in range(len(pts_eff))]
            pr_trs = [t for t in trs if str(t.get("exit_reason") or "") == "PruneEmergency"]
            l2b_f = sum(int(t.get("fee_out_e8") or 0) for t in pr_trs if str(t.get("prune_class") or "").upper().startswith("L2B"))
            l2a_f = sum(int(t.get("fee_out_e8") or 0) for t in pr_trs if str(t.get("prune_class") or "").upper().startswith("L2A"))
            fees = (sum(int(t.get("fee_out_e8") or 0) for t in trs if str(t.get("exit_reason") or "") == "CycleFlushV2"),
                    l2b_f, l2a_f, sum(int(t.get("fee_out_e8") or 0) for t in pr_trs) - l2b_f - l2a_f)
            p_ck_idxs = ck_idxs if len(pts_eff) == n_p else [min((h + 1) * 60, len(pts_eff) - 1) if h < n_hours - 1 else (len(pts_eff) - 1) for h in range(n_hours)]
            p_ck_ts = ck_ts if len(pts_eff) == n_p else [pts_eff[i] for i in p_ck_idxs]
            pkey, by_port[f"{arm}|{tier}"] = f"{arm}|{tier}", {}
            l2b_l, l2a_l, cyc_l = rev_map["ref_l2b"].get((arm, tier), ()), rev_map["ref_l2a"].get((arm, tier), ()), rev_map["cycle_v2"].get((arm, tier), ())
            seen: set[int] = set()
            pure_l = [lg for lg in (*l2b_l, *l2a_l) if not (int(lg["trade_id"]) in seen or seen.add(int(lg["trade_id"])))]
            p_ftids = frozenset(int(x) for x in (ftids_by_port.get((arm, tier)) or ()))
            mode_cfg = {"REF_ACTUAL": ([], frozenset()), "V2_ACTUAL": ([], frozenset()), "REF_NOVAULT": (list(l2b_l), frozenset()),
                        "REF_PURE": (pure_l, frozenset()), "V2_NOCYCLE": (list(cyc_l), frozenset()),
                        "HYB_BASE_VOLCAP_NOL2": (pure_l, p_ftids), "HYB_BASE_VOLCAP_L2A": (list(l2b_l), p_ftids)}
            for bmode, vlist in spec:
                raw_legs, ftids = mode_cfg[bmode]
                base = _build_base_state_filtered(pf, pts_eff, rn_act, upnl_act, raw_legs, ftids, fund_ev_map, bar_idx)
                eff_legs, eff_ftids = base["rev_legs"], base["filtered_tids"]
                liq_b = max((int(t["close_ts_ns"]) for t in trs if str(t.get("exit_reason") or "") == "IsolatedLiquidation" and int(t["trade_id"]) not in eff_ftids), default=None)
                liq_ts = max(([liq_b] if liq_b is not None else []) + [int(g["cf_close_ts_ns"]) for g in eff_legs if g.get("outcome") == "HIT_LIQ" and g.get("cf_close_ts_ns") is not None], default=None)
                sym_h[(arm, tier, bmode)] = _build_symbol_hourly(pf, eff_legs, base["rev_tids"] | eff_ftids, base["orig_by_tid"], p_ck_idxs, p_ck_ts, bar_idx)
                for var, rule in vlist:
                    rec, opw_s, vl_s, md, rf = _run_variant(pf, base, bmode, var, rule, pts_eff, vl_act, opw_act, fees, liq_ts, up_h)
                    global_drift, by_port[pkey][var], ret_map[(arm, tier, var)] = max(global_drift, md), rec, rf
                    mtm_cs[(arm, tier, var)], opw_cs[(arm, tier, var)], vl_cs[(arm, tier, var)], upnl_cs[(arm, tier, var)] = base["e_mtm_net"], opw_s, vl_s, base["upnl_sim"]
    by_fs, proxy_by_fam = {}, {}
    for fam_lbl, fam_list in FAM_GROUPS:
        by_fs[fam_lbl] = {}
        r_arms, v_arms = tuple(a for a in REF_ARMS if ARM_FAMILY[a] in fam_list), tuple(a for a in V2_ARMS if ARM_FAMILY[a] in fam_list)
        for sc_lbl, sc_tiers in SCALES:
            by_fs[fam_lbl][sc_lbl] = {
                var: _aggregate_group([by_port[f"{a}|{t}"][var] for a, t in pairs], [mtm_cs[(a, t, var)] for a, t in pairs],
                                      [opw_cs[(a, t, var)] for a, t in pairs], [upnl_cs[(a, t, var)] for a, t in pairs], [ret_map[(a, t, var)] for a, t in pairs], up_h)
                for arms, vset in ((r_arms, REF_VARIANTS), (v_arms, V2_VARIANTS)) for var in vset
                if (pairs := [(a, t) for a in arms for t in sc_tiers if var in by_port.get(f"{a}|{t}", {})])
            }
        proxy_by_fam[fam_lbl] = {var: {k: agg[k] for k in PROXY_KEYS} for var, agg in by_fs[fam_lbl]["All"].items()}
    sim_recs = [r for pv in by_port.values() for r in pv.values() if r["rule"] in RULE_SPECS]
    inv = {"all_drift_zero": global_drift == 0,
           "hwm_opw_decap_deposits_below_w0_total": sum(r["decap_deposits_below_w0"] for r in sim_recs if RULE_SPECS[r["rule"]][1] == "HWM_OPW"),
           "hwm_mtm_decap_deposits_below_w0_total": sum(r["decap_deposits_below_w0"] for r in sim_recs if RULE_SPECS[r["rule"]][1] == "HWM_MTM"),
           "hwm_mtm_decap_deposits_below_mtm_w0_total": sum(r["decap_deposits_below_mtm_w0"] for r in sim_recs if RULE_SPECS[r["rule"]][1] == "HWM_MTM"),
           "hwm_opw_deposits_while_mtm_below_w0_total": sum(r["decap_deposits_below_mtm_w0"] for r in sim_recs if RULE_SPECS[r["rule"]][1] == "HWM_OPW")}
    return {"global_max_abs_drift_e8": global_drift, "by_portfolio": by_port, "by_family_scale": by_fs,
            "compound_proxy_bounds": {"epistemic_tag": "[MODEL_PROXY]", "by_family": proxy_by_fam}, "invariants_summary": inv,
            "_in_memory": {"mtm_curves_e8": mtm_cs, "opw_curves_e8": opw_cs, "vl_curves_e8": vl_cs, "upnl_curves_e8": upnl_cs,
                           "symbol_hourly_e8": sym_h, "n_hours": n_hours}}
