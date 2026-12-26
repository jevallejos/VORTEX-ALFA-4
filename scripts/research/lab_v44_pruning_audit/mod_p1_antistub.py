"""Module P1 — Level 0 AntiStub & Hyper1200 Forensic Microstructure Audit.

Exact integer E8 aggregation before USD/bps formatting, zero right-censoring
(closed PruneAntiStub + live open <15% stubs), Maker vs Taker exit attribution,
causal market_1m counterfactual replay (+1h/+4h/+24h/EOF), BC-01 slot pressure,
and bounded causal sensitivity over min_age x hyper_cap with L5 stress.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from typing import Any

try:
    from lab_v44_master42h import ARM_FAMILY, ARM_ORDER, E8, TIER_CLIP_USD, TIER_W0_USD, TIERS, VIP0_MAKER_BPS, VIP0_TAKER_BPS
    from lab_v44_master42h.loader_42h import quantile, round_clean, safe_float, safe_int
except ImportError:
    from ..lab_v44_master42h import ARM_FAMILY, ARM_ORDER, E8, TIER_CLIP_USD, TIER_W0_USD, TIERS, VIP0_MAKER_BPS, VIP0_TAKER_BPS
    from ..lab_v44_master42h.loader_42h import quantile, round_clean, safe_float, safe_int

from . import (
    BASE_ANTISTUB_ARMS, HYPER1200_ARMS, HYPER1200_CAP_WOP_SCALED, HYPER1723_CAP_WOP_SCALED,
    HYPER_WOP_CAP_DENOM, LIQ_ADVERSE_BPS, MAKER_TAKER_FEE_SPLIT_BPS, STUB_FILL_RATIO_MAX_BPS,
)

H1_NS, H4_NS, H24_NS, MIN_NS, MAX_SLOTS = 3_600_000_000_000, 14_400_000_000_000, 86_400_000_000_000, 60_000_000_000, 5
HORIZONS: tuple[tuple[str, int | None], ...] = (("+1h", H1_NS), ("+4h", H4_NS), ("+24h", H24_NS), ("EOF", None))
MIN_AGES_MIN: tuple[int, ...] = (15, 20, 30, 60)
HYPER_CAPS: tuple[tuple[str, int], ...] = (("base_15pct_avg_win", 0), ("hyper_12bp_wop", HYPER1200_CAP_WOP_SCALED), ("hyper_17_23bp_wop", HYPER1723_CAP_WOP_SCALED))
UNIVERSE_ORDER, REGIME_ORDER, FR_BAND_ORDER = ("M3", "M5", "M4"), ("Base_NoHyper1200", "Hyper1200_12bpWop"), ("<3%", "3-10%", "10-15%", ">=15%")

_usd = lambda v_e8: round_clean(v_e8 / E8, 4)
_pct = lambda num, den: round_clean(100.0 * num / den, 4) if den > 0 else 0.0
_key = lambda r: (str(r.get("arm") or ""), str(r.get("tier") or ""), safe_int(r.get("trade_id")))
_regime = lambda arm: "Hyper1200_12bpWop" if arm in HYPER1200_ARMS else "Base_NoHyper1200"
_fr_band = lambda b: "<3%" if b < 300 else ("3-10%" if b < 1000 else ("10-15%" if b < STUB_FILL_RATIO_MAX_BPS else ">=15%"))
_fr_closed = lambda tr: int(round(safe_float(tr.get("fill_ratio")) * 10_000.0))
_op_nmtm = lambda op: safe_int(op.get("upnl_e8")) - safe_int(op.get("open_fee_e8")) - safe_int(op.get("open_fund_e8"))


def _exit_fee_bps(tr: dict[str, Any]) -> float:
    ex_not = (safe_int(tr.get("exit_px_e8")) * safe_int(tr.get("qty_e8"))) // E8
    return safe_int(tr.get("fee_out_e8")) * 10_000.0 / max(ex_not if ex_not > 0 else safe_int(tr.get("filled_notional_e8")), 1)


def _bbo_ret_bps(bar: dict[str, Any], epx: int, is_l: bool, mode: int) -> float:
    k = "close_mid_e8" if mode == 0 else (("high_mid_e8" if is_l else "low_mid_e8") if mode > 0 else ("low_mid_e8" if is_l else "high_mid_e8"))
    mid = safe_int(bar.get(k))
    if epx <= 0 or mid <= 0: return 0.0
    sp = max(0.0, safe_float(bar.get("spread_bps")))
    px = mid * (1.0 - 0.5 * sp / 10_000.0) if is_l else mid * (1.0 + 0.5 * sp / 10_000.0)
    return ((px - epx) if is_l else (epx - px)) * 10_000.0 / epx


def _l5_stress_e8(bar: dict[str, Any] | None, ex_not_e8: int, is_l: bool) -> int:
    if bar is None or ex_not_e8 <= 0: return int(round(max(ex_not_e8, 0) * 2.0 / 10_000.0))
    opp_l5 = safe_int(bar.get("min_bid_l5_e8" if is_l else "min_ask_l5_e8"))
    spr_wid = max(0.0, safe_float(bar.get("spread_max_1m_bps")) - safe_float(bar.get("spread_bps")))
    return int(round(ex_not_e8 * min(50.0, max(2.0, 0.5 * spr_wid + ((20.0 * ex_not_e8 / opp_l5) if opp_l5 > 0 else 10.0))) / 10_000.0))


def _agg_slice(rows: list[dict[str, Any]], den: int) -> dict[str, Any]:
    n = len(rows)
    net, gross = sum(safe_int(t.get("net_e8")) for t in rows), sum(safe_int(t.get("gross_e8")) for t in rows)
    fin, fout, fnd = sum(safe_int(t.get("fee_in_e8")) for t in rows), sum(safe_int(t.get("fee_out_e8")) for t in rows), sum(safe_int(t.get("funding_e8")) for t in rows)
    nbps = [safe_float(t.get("net_bps")) for t in rows]
    return {"count": n, "pct": _pct(n, den), "net_e8": net, "net_usd": _usd(net), "gross_e8": gross, "gross_usd": _usd(gross), "fee_in_e8": fin, "fee_out_e8": fout, "fee_total_e8": fin + fout, "fee_total_usd": _usd(fin + fout), "funding_e8": fnd, "funding_usd": _usd(fnd), "mean_net_bps": round_clean(sum(nbps) / n, 4) if n else 0.0, "median_net_bps": quantile(nbps, 0.5, 4)}


def _agg_bucket(cl: list[dict[str, Any]], op: list[dict[str, Any]], tk_keys: set[tuple[str, str, int]]) -> dict[str, Any]:
    nc, no = len(cl), len(op)
    c_net, c_gr = sum(safe_int(t.get("net_e8")) for t in cl), sum(safe_int(t.get("gross_e8")) for t in cl)
    c_fee, c_fnd = sum(safe_int(t.get("fee_in_e8")) + safe_int(t.get("fee_out_e8")) for t in cl), sum(safe_int(t.get("funding_e8")) for t in cl)
    o_up, o_nm, nbps = sum(safe_int(o.get("upnl_e8")) for o in op), sum(_op_nmtm(o) for o in op), [safe_float(t.get("net_bps")) for t in cl]
    return {
        "closed_cnt": nc, "closed_pos_cnt": sum(1 for t in cl if safe_int(t.get("net_e8")) >= 0), "closed_neg_cnt": sum(1 for t in cl if safe_int(t.get("net_e8")) < 0),
        "closed_net_e8": c_net, "closed_net_usd": _usd(c_net), "closed_gross_e8": c_gr, "closed_fee_total_e8": c_fee, "closed_funding_e8": c_fnd,
        "closed_mean_net_bps": round_clean(sum(nbps) / nc, 4) if nc else 0.0, "closed_median_net_bps": quantile(nbps, 0.5, 4),
        "closed_taker_fallback_cnt": sum(1 for t in cl if _key(t) in tk_keys), "closed_vetoes_caused": sum(safe_int(t.get("vetoes_caused_while_open")) for t in cl),
        "open_stub_cnt": no, "open_upnl_e8": o_up, "open_upnl_usd": _usd(o_up), "open_net_mtm_e8": o_nm, "open_net_mtm_usd": _usd(o_nm),
        "unified_cnt": nc + no, "unified_net_mtm_e8": c_net + o_nm, "unified_net_mtm_usd": _usd(c_net + o_nm),
    }


def _replay_h(epx: int, qty: int, is_l: bool, tp_bps: float, start_ts: int, end_lim: int, fin: int, fnd: int, bars: list[dict[str, Any]], ts_arr: list[int]) -> tuple[str, int, int, int, dict[str, Any] | None]:
    not_e8 = (epx * qty) // E8
    if not_e8 <= 0 or not bars: return ("NO_DATA", start_ts, 0, -(fin + fnd), None)
    last_b: dict[str, Any] | None = None
    for j in range(bisect_left(ts_arr, start_ts), len(bars)):
        b = bars[j]
        if b["ts_ns"] > end_lim: break
        last_b = b
        if _bbo_ret_bps(b, epx, is_l, -1) <= -LIQ_ADVERSE_BPS:
            g = -int(round(not_e8 * LIQ_ADVERSE_BPS / 10_000.0))
            return ("LIQ", b["ts_ns"], g, g - fin - int(round(max(1, not_e8 + (g if is_l else -g)) * VIP0_TAKER_BPS / 10_000.0)) - fnd, b)
        if _bbo_ret_bps(b, epx, is_l, +1) >= tp_bps:
            g = int(round(not_e8 * tp_bps / 10_000.0))
            return ("TP", b["ts_ns"], g, g - fin - int(round(max(1, not_e8 + (g if is_l else -g)) * VIP0_MAKER_BPS / 10_000.0)) - fnd, b)
    if last_b is None: return ("NO_DATA", start_ts, 0, -(fin + fnd), None)
    g = int(round(not_e8 * _bbo_ret_bps(last_b, epx, is_l, 0) / 10_000.0))
    return ("UNRESOLVED", last_b["ts_ns"], g, g - fin - int(round(max(1, not_e8 + (g if is_l else -g)) * VIP0_TAKER_BPS / 10_000.0)) - fnd, last_b)


def _sign_and_mt(as_tr: list[dict[str, Any]], mk_ts: dict[tuple[str, str, int], int], tk_keys: set[tuple[str, str, int]]) -> dict[str, Any]:
    n, agree = len(as_tr), 0
    inf_mk, inf_tk, ev_mk, ev_tk, part_mix, mk_fb, tk_fb, mix_fb, waits_s = [], [], [], [], [], [], [], [], []
    for t in as_tr:
        k, fb = _key(t), _exit_fee_bps(t)
        itk, etk = (fb > MAKER_TAKER_FEE_SPLIT_BPS), (k in tk_keys)
        agree += int(itk == etk)
        (inf_tk if itk else inf_mk).append(t); (ev_tk if etk else ev_mk).append(t)
        if etk and not itk: part_mix.append(t); mix_fb.append(fb)
        elif etk: tk_fb.append(fb)
        else: mk_fb.append(fb)
        if k in mk_ts: waits_s.append(max(0.0, (safe_int(t.get("close_ts_ns")) - mk_ts[k]) / 1e9))
    _sp = lambda rows: {"all": _agg_slice(rows, n), "positive": _agg_slice([t for t in rows if safe_int(t.get("net_e8")) >= 0], len(rows)), "negative": _agg_slice([t for t in rows if safe_int(t.get("net_e8")) < 0], len(rows))}
    _rng = lambda xs: [round_clean(min(xs), 4), round_clean(max(xs), 4)] if xs else None
    return {
        "sign_split": {"positive": _agg_slice([t for t in as_tr if safe_int(t.get("net_e8")) >= 0], n), "negative": _agg_slice([t for t in as_tr if safe_int(t.get("net_e8")) < 0], n)},
        "fee_threshold_bps": MAKER_TAKER_FEE_SPLIT_BPS,
        "cross_check": {
            "total": n, "agreement_cnt": agree, "disagreement_cnt": n - agree, "agreement_pct": _pct(agree, n),
            "inferred_maker_cnt": len(inf_mk), "inferred_taker_cnt": len(inf_tk), "event_maker_only_cnt": len(ev_mk),
            "event_taker_fallback_cnt": len(ev_tk), "taker_fallback_rate_pct": _pct(len(ev_tk), n),
            "partial_maker_then_taker_fallback_cnt": len(part_mix), "partial_maker_share_of_fallbacks_pct": _pct(len(part_mix), len(ev_tk)),
            "pure_maker_fee_bps_range": _rng(mk_fb), "pure_taker_fee_bps_range": _rng(tk_fb), "partial_blended_fee_bps_range": _rng(mix_fb),
            "evict_wait_s_p50": quantile(waits_s, 0.5, 3), "evict_wait_s_p90": quantile(waits_s, 0.9, 3),
            "evict_wait_s_max": round_clean(max(waits_s), 3) if waits_s else None,
            "trades_exit_queue_wait_ms_nonzero_cnt": sum(1 for t in as_tr if safe_int(t.get("exit_queue_wait_ms")) > 0),
        },
        "by_fee_inferred": {"maker": _sp(inf_mk), "taker": _sp(inf_tk)},
        "by_event_ground_truth": {"maker_only": _sp(ev_mk), "taker_fallback": _sp(ev_tk)},
    }


def _cf_and_bc01(ds: dict[str, Any], as_tr: list[dict[str, Any]], by_sym: dict[str, list[dict[str, Any]]], sym_ts: dict[str, list[int]], eof_ts: int) -> dict[str, Any]:
    n, act_tot = len(as_tr), sum(safe_int(t.get("net_e8")) for t in as_tr)
    horizons_out: dict[str, Any] = {}
    eof_reg: dict[str, list[int]] = {r: [0, 0, 0, 0, 0] for r in REGIME_ORDER}
    eof_saved: list[tuple[dict[str, Any], float]] = []
    for lbl, h_ns in HORIZONS:
        tp_c = liq_c = unres_c = cens_c = cf_tot = 0
        sh_tot = 0.0
        for t in as_tr:
            sym, is_l = str(t.get("symbol") or ""), str(t.get("side") or "") == "Long"
            epx, qty, cts, ets = safe_int(t.get("entry_px_e8")), safe_int(t.get("qty_e8")), safe_int(t.get("close_ts_ns")), safe_int(t.get("first_fill_ts_ns"))
            end_lim = min(cts + h_ns, eof_ts) if h_ns is not None else eof_ts
            cens_c += int(h_ns is not None and cts + h_ns > eof_ts)
            out, hts, _, cf_e8, _ = _replay_h(epx, qty, is_l, safe_float(t.get("tp_target_bps")) or 12.0, cts, end_lim, safe_int(t.get("fee_in_e8")), safe_int(t.get("funding_e8")), by_sym.get(sym) or [], sym_ts.get(sym) or [])
            cf_e8 = safe_int(t.get("net_e8")) if out == "NO_DATA" else cf_e8
            tp_c += int(out == "TP"); liq_c += int(out == "LIQ"); unres_c += int(out not in ("TP", "LIQ")); cf_tot += cf_e8
            act_h = max(0.0, safe_int(t.get("hold_ns")) / 3.6e12)
            sh = max(0.0, (max(act_h, (hts - ets) / 3.6e12) if ets > 0 else act_h) - act_h)
            sh_tot += sh
            if lbl == "EOF":
                eof_saved.append((t, sh))
                rg = eof_reg[_regime(str(t.get("arm") or ""))]
                rg[0] += 1; rg[1] += int(out == "TP"); rg[2] += int(out == "LIQ"); rg[3] += safe_int(t.get("net_e8")); rg[4] += cf_e8
        d_e8 = act_tot - cf_tot
        horizons_out[lbl] = {"trades_evaluated": n, "censored_by_eof_cnt": cens_c, "tp_hit_cnt": tp_c, "tp_hit_pct": _pct(tp_c, n), "liq_avoided_cnt": liq_c, "liq_avoided_pct": _pct(liq_c, n), "unresolved_mtm_cnt": unres_c, "actual_antistub_net_e8": act_tot, "actual_antistub_net_usd": _usd(act_tot), "cf_net_e8_total": cf_tot, "cf_net_usd_total": _usd(cf_tot), "delta_ev_vs_antistub_e8": d_e8, "delta_ev_vs_antistub_usd": _usd(d_e8), "slot_hours_saved_total": round_clean(sh_tot, 2), "verdict_sign": "SAVED_MONEY" if d_e8 > 0 else ("DESTROYED_MONEY" if d_e8 < 0 else "NEUTRAL")}
    snap_cnts: dict[tuple[str, str, int], int] = {}
    all_pseqs: set[int] = set()
    for row in ds.get("open_snaps") or ():
        snap_cnts[(row[0], row[1], row[7])] = snap_cnts.get((row[0], row[1], row[7]), 0) + 1; all_pseqs.add(row[7])
    tot_p, sat_p = max(len(all_pseqs), 1), {}
    for (a, ti, _), cnt in snap_cnts.items():
        if cnt >= MAX_SLOTS: sat_p[(a, ti)] = sat_p.get((a, ti), 0) + 1
    port_u: dict[tuple[str, str], list[float]] = {}
    for tr in ds["trades"]:
        acc = port_u.setdefault((str(tr.get("arm") or ""), str(tr.get("tier") or "")), [0.0, 0.0, 0.0])
        ni = safe_int(tr.get("net_e8")); acc[0] += ni; acc[1] += ni; acc[2] += max(safe_int(tr.get("hold_ns")) / 3.6e12, 1e-6)
    for op in ds["open_positions"]:
        acc = port_u.setdefault((str(op.get("arm") or ""), str(op.get("tier") or "")), [0.0, 0.0, 0.0])
        acc[0] += _op_nmtm(op); acc[2] += max(safe_float(op.get("hold_secs")) / 3600.0, 1e-6)
    vet_sum, vet_nz, vet_max = sum(safe_int(t.get("vetoes_caused_while_open")) for t in as_tr), sum(1 for t in as_tr if safe_int(t.get("vetoes_caused_while_open")) > 0), max((safe_int(t.get("vetoes_caused_while_open")) for t in as_tr), default=0)
    cons_e8 = upper_e8 = 0
    sat_sh = 0.0
    for t, sh in eof_saved:
        pt = (str(t.get("arm") or ""), str(t.get("tier") or ""))
        u_net, cl_net, occ_h = port_u.get(pt, [0.0, 0.0, 1.0])
        sf = sat_p.get(pt, 0) / tot_p
        sat_sh += sh * sf; cons_e8 += int(round(sh * sf * max(0.0, u_net / max(occ_h, 1e-6))))
        if safe_int(t.get("vetoes_caused_while_open")) > 0: upper_e8 += int(round(sh * max(0.0, cl_net / max(occ_h, 1e-6))))
    eof_d = horizons_out["EOF"]["delta_ev_vs_antistub_e8"]
    return {
        "horizons": horizons_out,
        "eof_by_policy_regime": {r: {"count": v[0], "tp_hit_cnt": v[1], "tp_hit_pct": _pct(v[1], v[0]), "liq_avoided_cnt": v[2], "actual_net_e8": v[3], "actual_net_usd": _usd(v[3]), "cf_net_e8": v[4], "cf_net_usd": _usd(v[4]), "delta_ev_vs_antistub_e8": v[3] - v[4], "delta_ev_vs_antistub_usd": _usd(v[3] - v[4])} for r, v in eof_reg.items()},
        "bc01_slot_pressure": {"vetoes_caused_while_open_total": vet_sum, "trades_with_vetoes_cnt": vet_nz, "trades_with_vetoes_pct": _pct(vet_nz, n), "max_vetoes_single_stub": vet_max, "mean_vetoes_per_stub": round_clean(vet_sum / n, 2) if n else 0.0, "slot_hours_saved_eof_total": horizons_out["EOF"]["slot_hours_saved_total"], "slot_hours_saved_effective_saturated_eof": round_clean(sat_sh, 2), "est_bc01_conservative_saved_e8": cons_e8, "est_bc01_conservative_saved_usd": _usd(cons_e8), "est_bc01_upper_saved_e8": upper_e8, "est_bc01_upper_saved_usd": _usd(upper_e8), "direct_antistub_delta_eof_e8": eof_d, "direct_antistub_delta_eof_usd": _usd(eof_d), "net_with_bc01_conservative_e8": eof_d + cons_e8, "net_with_bc01_conservative_usd": _usd(eof_d + cons_e8), "net_with_bc01_upper_e8": eof_d + upper_e8, "net_with_bc01_upper_usd": _usd(eof_d + upper_e8)},
    }


def _sensitivity_and_verdict(ds: dict[str, Any], by_sym: dict[str, list[dict[str, Any]]], sym_ts: dict[str, list[int]], eof_ts: int, sign_mt: dict[str, Any]) -> dict[str, Any]:
    by_pt_w: dict[tuple[str, str], list[tuple[int, int]]] = {}
    for tr in ds["trades"]:
        if safe_int(tr.get("net_e8")) > 0:
            by_pt_w.setdefault((str(tr.get("arm") or ""), str(tr.get("tier") or "")), []).append((safe_int(tr.get("close_ts_ns")), safe_int(tr.get("net_e8"))))
    win_hist: dict[tuple[str, str], tuple[list[int], list[int], list[int]]] = {}
    for pt, rows in by_pt_w.items():
        rows.sort(key=lambda x: x[0]); ts_l, cnt_l, sum_l, cw, sw = [], [], [], 0, 0
        for cts, ne8 in rows: cw += 1; sw += ne8; ts_l.append(cts); cnt_l.append(cw); sum_l.append(sw)
        win_hist[pt] = (ts_l, cnt_l, sum_l)
    reg_ser = ds.get("regime_series") or {}
    reg_ts = {pt: [r[1] for r in ser] for pt, ser in reg_ser.items()}

    def _cap_e8(arm: str, tier: str, ts_ns: int, clip_e8: int, wop_sc: int) -> int:
        pt, wh = (arm, tier), win_hist.get((arm, tier))
        avg_w = (wh[2][idx] // wh[1][idx]) if (wh and (idx := bisect_right(wh[0], ts_ns) - 1) >= 0) else (clip_e8 * 8) // 10_000
        base = (max(0, avg_w) * 15) // 100
        if wop_sc <= 0: return base
        rts = reg_ts.get(pt)
        w_op = reg_ser[pt][bisect_right(rts, ts_ns) - 1][3] if (rts and bisect_right(rts, ts_ns) > 0) else int(TIER_W0_USD.get(tier, 100.0) * E8)
        return max(base, (max(0, w_op) * wop_sc) // HYPER_WOP_CAP_DENOM)

    cohort: list[dict[str, Any]] = []
    for tr in ds["trades"]:
        if _fr_closed(tr) < STUB_FILL_RATIO_MAX_BPS:
            ets, end_ts, nst = safe_int(tr.get("first_fill_ts_ns")), safe_int(tr.get("close_ts_ns")), tr.get("reached_non_stub_ts_ns")
            if end_ts >= ets + 15 * MIN_NS and (nst is None or safe_int(nst) > ets + 15 * MIN_NS):
                cohort.append({"is_op": False, "is_as": tr.get("exit_reason") == "PruneAntiStub", "arm": str(tr.get("arm") or ""), "tier": str(tr.get("tier") or ""), "sym": str(tr.get("symbol") or ""), "is_l": str(tr.get("side") or "") == "Long", "epx": safe_int(tr.get("entry_px_e8")), "qty": safe_int(tr.get("qty_e8")), "clip": safe_int(tr.get("effective_clip_e8")) or int(TIER_CLIP_USD.get(str(tr.get("tier") or ""), 32.8125) * E8), "ets": ets, "end_ts": end_ts, "nst": nst, "tp_bps": safe_float(tr.get("tp_target_bps")) or 12.0, "fin": safe_int(tr.get("fee_in_e8")), "fnd": safe_int(tr.get("funding_e8")), "act_g": safe_int(tr.get("gross_e8")), "act_n": safe_int(tr.get("net_e8"))})
    for op in ds["open_positions"]:
        if safe_int(op.get("fill_ratio_bps"), 10_000) < STUB_FILL_RATIO_MAX_BPS and safe_float(op.get("hold_secs")) >= 900.0:
            epx, qty, tpx = safe_int(op.get("entry_px_e8")), safe_int(op.get("qty_e8")), safe_int(op.get("tp_px_e8"))
            tp_b = max(4.0, min(25.0, abs(tpx - epx) * 10_000.0 / epx)) if (epx > 0 and tpx > 0) else 12.0
            cohort.append({"is_op": True, "is_as": False, "arm": str(op.get("arm") or ""), "tier": str(op.get("tier") or ""), "sym": str(op.get("symbol") or ""), "is_l": str(op.get("side") or "") == "Long", "epx": epx, "qty": qty, "clip": int(TIER_CLIP_USD.get(str(op.get("tier") or ""), 32.8125) * E8), "ets": safe_int(op.get("entry_ts_ns")), "end_ts": eof_ts, "nst": None, "tp_bps": tp_b, "fin": safe_int(op.get("open_fee_e8")), "fnd": safe_int(op.get("open_fund_e8")), "act_g": safe_int(op.get("upnl_e8")) + int(round(((epx * qty) // E8) * VIP0_TAKER_BPS / 10_000.0)), "act_n": _op_nmtm(op)})

    def _no_evict(c: dict[str, Any], not_e8: int, bars: list[dict[str, Any]], ts_arr: list[int]) -> tuple[int, int, int]:
        if c["is_as"]:
            out_c, _, gc, nc, bc = _replay_h(c["epx"], c["qty"], c["is_l"], c["tp_bps"], c["end_ts"], eof_ts, c["fin"], c["fnd"], bars, ts_arr)
            return gc, nc, nc - (_l5_stress_e8(bc, not_e8, c["is_l"]) if out_c != "TP" else 0)
        return c["act_g"], c["act_n"], c["act_n"] - (_l5_stress_e8(bars[-1] if bars else None, not_e8, c["is_l"]) if c["is_op"] else 0)

    grid: dict[str, dict[str, Any]] = {}
    for age_m in MIN_AGES_MIN:
        age_ns = age_m * MIN_NS
        for cap_lbl, wop_sc in HYPER_CAPS:
            elig = evict = e0 = e1 = e2 = 0
            for c in cohort:
                trig, not_e8, bars, ts_arr = c["ets"] + age_ns, (c["epx"] * c["qty"]) // E8, by_sym.get(c["sym"]) or [], sym_ts.get(c["sym"]) or []
                is_elig = not (c["nst"] is not None and safe_int(c["nst"]) <= trig)
                if is_elig and c["end_ts"] < trig:
                    if not c["is_as"] or trig > eof_ts: is_elig = False
                    else:
                        out_p, _, gp, np, bp = _replay_h(c["epx"], c["qty"], c["is_l"], c["tp_bps"], c["end_ts"], trig, c["fin"], c["fnd"], bars, ts_arr)
                        if out_p in ("TP", "LIQ"):
                            e0 += gp; e1 += np; e2 += np - (_l5_stress_e8(bp, not_e8, c["is_l"]) if out_p == "LIQ" else 0); continue
                if not is_elig:
                    d0, d1, d2 = _no_evict(c, not_e8, bars, ts_arr); e0 += d0; e1 += d1; e2 += d2; continue
                elig += 1
                cap_e8, scan_end, ev_bar, ev_j = _cap_e8(c["arm"], c["tier"], trig, c["clip"], wop_sc), (eof_ts if (c["is_as"] or c["is_op"]) else c["end_ts"]), None, -1
                for j in range(bisect_left(ts_arr, trig), len(bars)):
                    b = bars[j]
                    if b["ts_ns"] > scan_end or _bbo_ret_bps(b, c["epx"], c["is_l"], -1) <= -LIQ_ADVERSE_BPS or _bbo_ret_bps(b, c["epx"], c["is_l"], +1) >= c["tp_bps"]: break
                    gc = int(round(not_e8 * _bbo_ret_bps(b, c["epx"], c["is_l"], 0) / 10_000.0))
                    if max(0, -(gc - int(round(max(1, not_e8 + (gc if c["is_l"] else -gc)) * VIP0_TAKER_BPS / 10_000.0)))) <= cap_e8:
                        ev_bar, ev_j = b, j; break
                if ev_bar is not None:
                    evict += 1
                    mid_r = ((safe_int(ev_bar["close_mid_e8"]) - c["epx"]) if c["is_l"] else (c["epx"] - safe_int(ev_bar["close_mid_e8"]))) * 10_000.0 / max(c["epx"], 1)
                    e0 += int(round(not_e8 * mid_r / 10_000.0))
                    ret_b = _bbo_ret_bps(ev_bar, c["epx"], c["is_l"], 0)
                    nxt = bars[ev_j + 1] if (ev_j + 1 < len(bars) and bars[ev_j + 1]["ts_ns"] <= eof_ts) else None
                    mk_ok = nxt is not None and _bbo_ret_bps(nxt, c["epx"], c["is_l"], +1) >= ret_b
                    ex_b = ev_bar if mk_ok else (nxt or ev_bar)
                    g1 = int(round(not_e8 * (ret_b if mk_ok else _bbo_ret_bps(ex_b, c["epx"], c["is_l"], 0)) / 10_000.0))
                    ex_n = max(1, not_e8 + (g1 if c["is_l"] else -g1))
                    n1 = g1 - c["fin"] - int(round(ex_n * (VIP0_MAKER_BPS if mk_ok else VIP0_TAKER_BPS) / 10_000.0)) - c["fnd"]
                    e1 += n1; e2 += n1 - _l5_stress_e8(ex_b, ex_n, c["is_l"])
                else:
                    d0, d1, d2 = _no_evict(c, not_e8, bars, ts_arr); e0 += d0; e1 += d1; e2 += d2
            grid[f"age{age_m}m__{cap_lbl}"] = {"min_age_min": age_m, "hyper_cap": cap_lbl, "wop_scaled": wop_sc, "fixed_cohort_cnt": len(cohort), "eligible_cnt": elig, "evicted_cnt": evict, "evict_rate_pct": _pct(evict, elig), "E0_e8": e0, "E0_usd": _usd(e0), "E1_e8": e1, "E1_usd": _usd(e1), "E2_e8": e2, "E2_usd": _usd(e2)}
    xc = sign_mt["cross_check"]
    q_miss = _pct(xc["total"] - xc["trades_exit_queue_wait_ms_nonzero_cnt"], xc["total"])
    just = xc["disagreement_cnt"] > 0 or xc["taker_fallback_rate_pct"] >= 5.0 or q_miss >= 50.0
    return {
        "fixed_cohort_ge15m_cnt": len(cohort), "grid": grid,
        "telemetry_verdict": {"v44_block_a_stub_telemetry": "JUSTIFIED" if just else "NOT_NEEDED", "fields_evaluated": ["stub_evict_maker_vs_taker", "evict_wait_ms"], "taker_fallback_rate_pct": xc["taker_fallback_rate_pct"], "fee_inference_agreement_pct": xc["agreement_pct"], "fee_inference_disagreement_cnt": xc["disagreement_cnt"], "partial_maker_share_of_fallbacks_pct": xc["partial_maker_share_of_fallbacks_pct"], "exit_queue_wait_ms_zero_pct": q_miss, "reason": f"Fee-threshold inference misclassifies {xc['disagreement_cnt']}/{xc['total']} trades ({xc['partial_maker_share_of_fallbacks_pct']}% of {xc['event_taker_fallback_cnt']} fallbacks) due to blended partial-maker+taker-fallback fees; fallback rate is {xc['taker_fallback_rate_pct']}%, and trades.jsonl has exit_queue_wait_ms==0 on {q_miss}%."},
    }


def run_mod_p1(dataset: dict[str, Any]) -> dict[str, Any]:
    """Run Module P1: Level 0 AntiStub & Hyper1200 forensic microstructure audit."""
    tbk, obk, by_sym = dataset["trades_by_key"], dataset["open_pos_by_key"], dataset["market_1m"]["by_symbol"]
    sym_ts, eof_ts = {s: [b["ts_ns"] for b in bars] for s, bars in by_sym.items()}, max(safe_int(dataset["meta"].get("ts_ns")), safe_int(dataset["meta"].get("last_ts_ns")))
    as_ev = [e for e in (dataset["events_by_type"].get("prune_action") or ()) if e.get("rule") == "AntiStub"]
    mk_ev, tk_ev = [e for e in as_ev if e.get("action") == "maker_bbo_evict"], [e for e in as_ev if e.get("action") == "taker_fallback_close"]
    mk_ts, tk_keys = {_key(e): safe_int(e.get("ts_ns")) for e in mk_ev}, {_key(e) for e in tk_ev}
    ev_cl, ev_op = sum(1 for e in as_ev if _key(e) in tbk), sum(1 for e in as_ev if _key(e) in obk)
    as_tr = [t for t in dataset["trades"] if t.get("exit_reason") == "PruneAntiStub"]
    op_stubs = [o for o in dataset["open_positions"] if safe_int(o.get("fill_ratio_bps"), 10_000) < STUB_FILL_RATIO_MAX_BPS]
    cl_lt15 = [t for t in dataset["trades"] if _fr_closed(t) < STUB_FILL_RATIO_MAX_BPS]
    cl_rsns: dict[str, int] = {}
    for t in cl_lt15: cl_rsns[str(t.get("exit_reason") or "unknown")] = cl_rsns.get(str(t.get("exit_reason") or "unknown"), 0) + 1
    c_net, c_gr = sum(safe_int(t.get("net_e8")) for t in as_tr), sum(safe_int(t.get("gross_e8")) for t in as_tr)
    c_fi, c_fo, c_fn = sum(safe_int(t.get("fee_in_e8")) for t in as_tr), sum(safe_int(t.get("fee_out_e8")) for t in as_tr), sum(safe_int(t.get("funding_e8")) for t in as_tr)
    o_up, o_fe, o_fn, o_nm = sum(safe_int(o.get("upnl_e8")) for o in op_stubs), sum(safe_int(o.get("open_fee_e8")) for o in op_stubs), sum(safe_int(o.get("open_fund_e8")) for o in op_stubs), sum(_op_nmtm(o) for o in op_stubs)
    o_hh, tot_loss = [safe_float(o.get("hold_secs")) / 3600.0 for o in op_stubs], abs(min(0, c_net)) + abs(min(0, o_nm))
    join_pop = {
        "prune_action_antistub_total": len(as_ev), "maker_bbo_evict_events": len(mk_ev), "taker_fallback_close_events": len(tk_ev),
        "matched_closed_events": ev_cl, "matched_open_events": ev_op, "unmatched_events": len(as_ev) - ev_cl - ev_op,
        "unique_event_keys": len({_key(e) for e in as_ev}), "join_rate_pct": _pct(ev_cl + ev_op, len(as_ev)), "exact_1to1_maker_to_closed": {_key(e) for e in mk_ev} == {_key(t) for t in as_tr},
        "closed_prune_antistub_cnt": len(as_tr), "closed_all_stub_fr_lt15_cnt": len(cl_lt15), "closed_stub_by_exit_reason": cl_rsns,
        "open_live_stubs_cnt": len(op_stubs), "open_stubs_in_base_cnt": sum(1 for o in op_stubs if str(o.get("arm") or "") in BASE_ANTISTUB_ARMS),
        "open_stubs_in_hyper1200_cnt": sum(1 for o in op_stubs if str(o.get("arm") or "") in HYPER1200_ARMS), "unified_antistub_plus_open_cnt": len(as_tr) + len(op_stubs),
        "closed_e8": {"net_e8": c_net, "gross_e8": c_gr, "fee_in_e8": c_fi, "fee_out_e8": c_fo, "fee_total_e8": c_fi + c_fo, "funding_e8": c_fn, "e8_accounting_drift": c_gr - c_fi - c_fo - c_fn - c_net},
        "closed_usd": {"net_usd": _usd(c_net), "gross_usd": _usd(c_gr), "fee_in_usd": _usd(c_fi), "fee_out_usd": _usd(c_fo), "fee_total_usd": _usd(c_fi + c_fo), "funding_usd": _usd(c_fn)},
        "open_stubs_ls01": {"open_upnl_e8": o_up, "open_upnl_usd": _usd(o_up), "open_fee_e8": o_fe, "open_fee_usd": _usd(o_fe), "open_fund_e8": o_fn, "open_fund_usd": _usd(o_fn), "open_net_mtm_e8": o_nm, "open_net_mtm_usd": _usd(o_nm), "min_hold_h": round_clean(min(o_hh), 2) if o_hh else 0.0, "median_hold_h": quantile(o_hh, 0.5, 2), "max_hold_h": round_clean(max(o_hh), 2) if o_hh else 0.0},
        "right_censoring_impact": {"unified_net_mtm_e8": c_net + o_nm, "unified_net_mtm_usd": _usd(c_net + o_nm), "hidden_open_upnl_e8": o_up, "hidden_open_upnl_usd": _usd(o_up), "hidden_open_net_mtm_e8": o_nm, "hidden_open_net_mtm_usd": _usd(o_nm), "open_share_of_stub_population_pct": _pct(len(op_stubs), len(as_tr) + len(op_stubs)), "open_share_of_combined_loss_pct": _pct(abs(min(0, o_nm)), tot_loss)},
    }
    breakdowns = {
        "by_universe": {u: _agg_bucket([t for t in as_tr if ARM_FAMILY.get(str(t.get("arm") or "")) == u], [o for o in op_stubs if ARM_FAMILY.get(str(o.get("arm") or "")) == u], tk_keys) for u in UNIVERSE_ORDER},
        "by_policy_regime": {r: _agg_bucket([t for t in as_tr if _regime(str(t.get("arm") or "")) == r], [o for o in op_stubs if _regime(str(o.get("arm") or "")) == r], tk_keys) for r in REGIME_ORDER},
        "by_arm": {a: _agg_bucket([t for t in as_tr if str(t.get("arm") or "") == a], [o for o in op_stubs if str(o.get("arm") or "") == a], tk_keys) for a in ARM_ORDER},
        "by_tier": {ti: _agg_bucket([t for t in as_tr if str(t.get("tier") or "") == ti], [o for o in op_stubs if str(o.get("tier") or "") == ti], tk_keys) for ti in TIERS},
        "by_fill_ratio_band": {b: _agg_bucket([t for t in as_tr if _fr_band(_fr_closed(t)) == b], [o for o in op_stubs if _fr_band(safe_int(o.get("fill_ratio_bps"), 10_000)) == b], tk_keys) for b in FR_BAND_ORDER},
    }
    sign_mt = _sign_and_mt(as_tr, mk_ts, tk_keys)
    return {
        "antistub_join_and_population": join_pop, "breakdowns": breakdowns, "sign_and_maker_vs_taker_attribution": sign_mt,
        "counterfactual_market_1m_and_bc01": _cf_and_bc01(dataset, as_tr, by_sym, sym_ts, eof_ts),
        "sensitivity_grid_and_telemetry_verdict": _sensitivity_and_verdict(dataset, by_sym, sym_ts, eof_ts, sign_mt),
    }
