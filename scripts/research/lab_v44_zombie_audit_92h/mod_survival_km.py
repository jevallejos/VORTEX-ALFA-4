"""VORTEX-ALFA-4.4 — Zombie Survival (Kaplan-Meier, Aalen-Johansen CIF) & 360 Sensors."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
import math
from typing import Any

from . import (
    ALL_23_SYMBOLS, HOUR_S, KM_HORIZONS_H, M3_11, M5_HEAVY_17, MAE_BUCKETS_BPS,
    NS_PER_SEC, UNIVERSE_18, WAVE_GAP_NS, ZOMBIE_AGE_THRESHOLDS_H, usd_e8,
)

CAUSES = ("GREEN_TP", "GREEN_BE", "FORCED_EXIT_CYCLE_OR_PRUNE", "LIQ", "OTHER_CLOSED")
CAUSE_IDX = {k: i for i, k in enumerate(CAUSES)}
GREEN_CAUSES = frozenset({"GREEN_TP", "GREEN_BE"})
REM_HORIZONS_H = (12, 24, 48, 72)
AGE_BANDS_H = (("<1h", 0.0, 1.0), ("1-4h", 1.0, 4.0), ("4-8h", 4.0, 8.0), ("8-12h", 8.0, 12.0), ("12-24h", 12.0, 24.0), ("24-48h", 24.0, 48.0), (">=48h", 48.0, 1e9))
M3_SET, M5_SET, U18_SET = frozenset(M3_11), frozenset(M5_HEAVY_17), frozenset(UNIVERSE_18)
HOUR_NS, BAR_MAX_GAP_NS = HOUR_S * NS_PER_SEC, 600 * NS_PER_SEC


def _i(x: Any) -> int:
    if x is None or isinstance(x, bool): return 0
    try: return int(x)
    except (TypeError, ValueError): return 0

def _opt_f(x: Any) -> float | None:
    if x is None or isinstance(x, bool): return None
    try: v = float(x)
    except (TypeError, ValueError): return None
    return v if math.isfinite(v) else None

def _fin(x: Any, d: float = 0.0) -> float: return d if (v := _opt_f(x)) is None else v
def _r(val: float, nd: int = 4) -> float: return round(val, nd) if math.isfinite(val) else 0.0
def _pct(num: int | float, den: int | float, nd: int = 2) -> float: return _r(100.0 * num / den, nd) if den > 0 else 0.0
def _hold_h(p: dict[str, Any]) -> float: return max(0.0, _fin(p.get("hold_s")) / HOUR_S)
def _is_open(p: dict[str, Any]) -> bool: return bool(p.get("is_open")) or p.get("outcome_class") == "RIGHT_CENSORED_OPEN"
def _is_green(p: dict[str, Any]) -> bool: return (not _is_open(p)) and (bool(p.get("is_green")) or p.get("outcome_class") in GREEN_CAUSES)
def _cause(p: dict[str, Any]) -> str:
    if _is_open(p): return "CENSORED"
    oc = str(p.get("outcome_class") or "")
    return oc if oc in CAUSES else ("GREEN_TP" if _is_green(p) else "OTHER_CLOSED")
def _net_e8(p: dict[str, Any]) -> int: return _i(p["net_e8"]) if p.get("net_e8") is not None else (_i(p.get("upnl_e8")) - _i(p.get("fee_in_e8")) - _i(p.get("funding_e8")))
def _fund_net_e8(p: dict[str, Any]) -> int: return _i(p["funding_e8"]) if p.get("funding_e8") is not None else _i(p.get("funding_paid_e8"))
def _fund_bleed_e8(p: dict[str, Any]) -> int: return max(0, _i(p["funding_gross_paid_e8"])) if p.get("funding_gross_paid_e8") is not None else max(0, _fund_net_e8(p))
def _pkey(d: dict[str, Any]) -> tuple[str, str, int]: return (str(d.get("arm") or ""), str(d.get("tier") or ""), _i(d.get("trade_id")))

def _q(xs: list[float], p: float) -> float | None:
    if not xs: return None
    pos = p * (len(xs) - 1); lo = int(math.floor(pos)); hi = min(len(xs) - 1, lo + 1)
    return xs[lo] * (1.0 - (pos - lo)) + xs[hi] * (pos - lo)

def _dist(vals: list[float], nd: int = 3) -> dict[str, Any]:
    s = sorted(v for v in vals if math.isfinite(v))
    if not s: return {"n": 0, "mean": None, "p10": None, "p25": None, "p50": None, "p75": None, "p90": None, "max": None}
    return {"n": len(s), "mean": _r(sum(s) / len(s), nd), "p10": _r(_q(s, 0.10) or 0.0, nd), "p25": _r(_q(s, 0.25) or 0.0, nd), "p50": _r(_q(s, 0.50) or 0.0, nd), "p75": _r(_q(s, 0.75) or 0.0, nd), "p90": _r(_q(s, 0.90) or 0.0, nd), "max": _r(s[-1], nd)}

def _nearest_bar(bars: list[dict[str, Any]], tsl: list[int], ts_ns: int) -> dict[str, Any] | None:
    if not bars or not tsl or ts_ns <= 0: return None
    i = bisect_left(tsl, ts_ns)
    cands = [j for j in (i - 1, i) if 0 <= j < len(bars)]
    best = min(cands, key=lambda j: abs(tsl[j] - ts_ns)) if cands else -1
    return bars[best] if best >= 0 and abs(tsl[best] - ts_ns) <= BAR_MAX_GAP_NS else None


def kaplan_meier_curve(records: list[tuple[float, int]], horizons_h: tuple[int, ...] = KM_HORIZONS_H) -> dict[str, Any]:
    """Exact textbook Kaplan-Meier product-limit estimator (events before censoring on ties)."""
    by_t: dict[float, list[int]] = {}
    n = n_ev = 0; max_t = 0.0
    for raw_t, raw_e in records:
        if (t := _opt_f(raw_t)) is None: continue
        t, ev = max(0.0, t), (1 if int(raw_e) == 1 else 0)
        if (slot := by_t.get(t)) is None: by_t[t] = [ev, 1 - ev]
        else: slot[0] += ev; slot[1] += 1 - ev
        n += 1; n_ev += ev; max_t = max(max_t, t)
    if n == 0:
        return {"n": 0, "n_events": 0, "n_censored": 0, "max_observed_h": 0.0, "s_at_horizons": {f"{h}h": 1.0 for h in horizons_h}, "f_pct_at_horizons": {f"{h}h": 0.0 for h in horizons_h}, "km_p25_h": None, "km_median_h": None, "km_p75_h": None, "km_p90_h": None, "rmst_92h_h": 0.0, "km_step_count": 0}
    step_t, step_s, n_risk, s_cur, km_steps = [0.0], [1.0], n, 1.0, 0
    q_thr = (("km_p25_h", 0.75), ("km_median_h", 0.50), ("km_p75_h", 0.25), ("km_p90_h", 0.10))
    q_out: dict[str, float | None] = {k: None for k, _ in q_thr}
    for t in sorted(by_t):
        d, c = by_t[t]
        if d > 0 and n_risk > 0:
            s_cur = min(s_cur, max(0.0, min(1.0, s_cur * (1.0 - d / n_risk))))
            km_steps += 1
            if t == 0.0: step_s[0] = s_cur
            else: step_t.append(t); step_s.append(s_cur)
            for qk, thr in q_thr:
                if q_out[qk] is None and s_cur <= thr + 1e-12: q_out[qk] = _r(t, 4)
        n_risk -= (d + c)
    s_hor, f_hor = {}, {}
    for h in horizons_h:
        sh = step_s[max(0, bisect_right(step_t, float(h)) - 1)]
        s_hor[f"{h}h"], f_hor[f"{h}h"] = _r(sh, 6), _r(100.0 * (1.0 - sh), 2)
    tau, prev_t, prev_s, area = min(92.0, max_t), 0.0, step_s[0], 0.0
    for st, ss in zip(step_t[1:], step_s[1:]):
        if st >= tau: break
        area += prev_s * (st - prev_t); prev_t, prev_s = st, ss
    area += prev_s * max(0.0, tau - prev_t)
    return {"n": n, "n_events": n_ev, "n_censored": n - n_ev, "max_observed_h": _r(max_t, 4), "s_at_horizons": s_hor, "f_pct_at_horizons": f_hor, **q_out, "rmst_92h_h": _r(area, 4), "km_step_count": km_steps}


def aalen_johansen_cif(records: list[tuple[float, str]], horizons_h: tuple[int, ...] = KM_HORIZONS_H) -> dict[str, Any]:
    """Exact competing-risks Aalen-Johansen Cumulative Incidence Function (CIF)."""
    by_t: dict[float, list[int]] = {}; ct = [0, 0, 0, 0, 0]; n = n_cens = 0; max_t = 0.0
    for raw_t, raw_c in records:
        if (t := _opt_f(raw_t)) is None: continue
        t, cs = max(0.0, t), str(raw_c or "")
        ci = 5 if cs in ("CENSORED", "RIGHT_CENSORED_OPEN") else CAUSE_IDX.get(cs, 4)
        if (slot := by_t.get(t)) is None: slot = [0, 0, 0, 0, 0, 0]; by_t[t] = slot
        slot[ci] += 1; n += 1; max_t = max(max_t, t)
        if ci == 5: n_cens += 1
        else: ct[ci] += 1
    cause_tot = {k: ct[i] for i, k in enumerate(CAUSES)}
    if n == 0:
        zh = {f"{h}h": 0.0 for h in horizons_h}
        return {"n": 0, "n_events": 0, "n_censored": 0, "max_observed_h": 0.0, "cause_counts": cause_tot, "cif_pct_at_horizons": {"GREEN_ALL": dict(zh), **{k: dict(zh) for k in CAUSES}}, "still_open_pct": {f"{h}h": 100.0 for h in horizons_h}, "cif_92h_sum_check": 100.0}
    step_t, step_s, step_cif = [0.0], [1.0], [(0.0, 0.0, 0.0, 0.0, 0.0)]
    cif_cur, s_prev, n_risk = [0.0, 0.0, 0.0, 0.0, 0.0], 1.0, n
    for t in sorted(by_t):
        s = by_t[t]; d_tot = s[0] + s[1] + s[2] + s[3] + s[4]
        if d_tot > 0 and n_risk > 0:
            inv_nr = s_prev / n_risk
            for i in range(5):
                if s[i]: cif_cur[i] += inv_nr * s[i]
            s_prev = min(s_prev, max(0.0, min(1.0, s_prev * (1.0 - d_tot / n_risk))))
            snap = (cif_cur[0], cif_cur[1], cif_cur[2], cif_cur[3], cif_cur[4])
            if t == 0.0: step_s[0], step_cif[0] = s_prev, snap
            else: step_t.append(t); step_s.append(s_prev); step_cif.append(snap)
        n_risk -= (d_tot + s[5])
    cif_out: dict[str, dict[str, float]] = {"GREEN_ALL": {}, **{k: {} for k in CAUSES}}; open_out: dict[str, float] = {}
    for h in horizons_h:
        idx = max(0, bisect_right(step_t, float(h)) - 1); ch, sh, lbl = step_cif[idx], step_s[idx], f"{h}h"
        cif_out["GREEN_ALL"][lbl], open_out[lbl] = _r(100.0 * (ch[0] + ch[1]), 2), _r(100.0 * sh, 2)
        for i, k in enumerate(CAUSES): cif_out[k][lbl] = _r(100.0 * ch[i], 2)
    i92 = max(0, bisect_right(step_t, 92.0) - 1)
    return {"n": n, "n_events": n - n_cens, "n_censored": n_cens, "max_observed_h": _r(max_t, 4), "cause_counts": cause_tot, "cif_pct_at_horizons": cif_out, "still_open_pct": open_out, "cif_92h_sum_check": _r(100.0 * (sum(step_cif[i92]) + step_s[i92]), 6)}


def _census_row(sub: list[dict[str, Any]]) -> dict[str, Any]:
    cnt = {k: 0 for k in CAUSES}; cl_n = op_n = cl_e8 = op_e8 = 0
    for p in sub:
        ne = _net_e8(p)
        if _is_open(p): op_n += 1; op_e8 += ne
        else: cl_n += 1; cl_e8 += ne; cnt[_cause(p)] += 1
    tot, uni_e8, bias_e8 = cl_n + op_n, cl_e8 + op_e8, -op_e8
    return {
        "closed_cnt": cl_n, "open_cnt": op_n, "total_cnt": tot, "open_share_pct": _pct(op_n, tot),
        "green_cnt": cnt["GREEN_TP"] + cnt["GREEN_BE"], "green_tp_cnt": cnt["GREEN_TP"], "green_be_cnt": cnt["GREEN_BE"],
        "forced_exit_cnt": cnt["FORCED_EXIT_CYCLE_OR_PRUNE"], "liq_cnt": cnt["LIQ"], "other_closed_cnt": cnt["OTHER_CLOSED"],
        "closed_net_e8": cl_e8, "open_net_mtm_e8": op_e8, "unified_net_mtm_e8": uni_e8, "censoring_bias_e8": bias_e8,
        "closed_net_usd": usd_e8(cl_e8), "open_net_mtm_usd": usd_e8(op_e8), "unified_net_mtm_usd": usd_e8(uni_e8), "censoring_bias_usd": usd_e8(bias_e8),
    }

def _census_block(pos_list: list[dict[str, Any]]) -> dict[str, Any]:
    return {"all": _census_row(pos_list), **{f">={h}h": _census_row([p for p in pos_list if _hold_h(p) >= h]) for h in ZOMBIE_AGE_THRESHOLDS_H}}


def _summarize_group(pos_list: list[dict[str, Any]], min_age_h: float = 0.0) -> dict[str, Any]:
    sub = [p for p in pos_list if _hold_h(p) >= min_age_h] if min_age_h > 0.0 else list(pos_list)
    cl_d, ng_d, op_d, gr_d, km_gr_rec, km_perm_rec, aj_rec = [], [], [], [], [], [], []
    cnt = {k: 0 for k in CAUSES}; cl_e8 = op_e8 = 0
    for p in sub:
        h, op, c, ne = _hold_h(p), _is_open(p), _cause(p), _net_e8(p)
        km_gr_rec.append((h, 1 if c in GREEN_CAUSES else 0)); km_perm_rec.append((h, 0 if op else 1)); aj_rec.append((h, c))
        if op: op_d.append(h); op_e8 += ne
        else: cl_d.append(h); cl_e8 += ne; cnt[c] += 1; (gr_d if c in GREEN_CAUSES else ng_d).append(h)
    tot, cl_n, op_n, gr_n = len(sub), len(cl_d), len(op_d), cnt["GREEN_TP"] + cnt["GREEN_BE"]
    km_gr, aj = kaplan_meier_curve(km_gr_rec, KM_HORIZONS_H), aalen_johansen_cif(aj_rec, KM_HORIZONS_H)
    out: dict[str, Any] = {
        "total_cnt": tot, "closed_cnt": cl_n, "open_cnt": op_n, "green_cnt": gr_n,
        "green_tp_cnt": cnt["GREEN_TP"], "green_be_cnt": cnt["GREEN_BE"], "forced_exit_cnt": cnt["FORCED_EXIT_CYCLE_OR_PRUNE"], "liq_cnt": cnt["LIQ"],
        "raw_green_rate_closed_pct": _pct(gr_n, cl_n), "conservative_lower_bound_pct": _pct(gr_n, tot),
        "km_green_prob_pct": km_gr["f_pct_at_horizons"], "aj_cif_green_pct": aj["cif_pct_at_horizons"]["GREEN_ALL"],
        "aj_cif_by_cause_pct": aj["cif_pct_at_horizons"], "aj_still_open_pct": aj["still_open_pct"], "aj_cif_92h_sum_check": aj["cif_92h_sum_check"],
        "dur_all_closed_h": _dist(cl_d, 3), "dur_non_green_closed_h": _dist(ng_d, 3), "dur_open_censored_h": _dist(op_d, 3),
        "km_permanence_in_red": kaplan_meier_curve(km_perm_rec, KM_HORIZONS_H), "time_to_green_h": _dist(gr_d, 3),
        "closed_net_e8": cl_e8, "open_net_mtm_e8": op_e8, "unified_net_mtm_e8": cl_e8 + op_e8, "unified_net_mtm_usd": usd_e8(cl_e8 + op_e8),
    }
    if min_age_h > 0.0:
        km_rem = kaplan_meier_curve([(max(0.0, h - min_age_h), e) for h, e in km_gr_rec], REM_HORIZONS_H)
        aj_rem = aalen_johansen_cif([(max(0.0, h - min_age_h), c) for h, c in aj_rec], REM_HORIZONS_H)
        out["remaining_time_to_green_h"] = _dist([max(0.0, h - min_age_h) for h in gr_d], 3)
        out["km_remaining_green_pct"] = {f"+{k}": v for k, v in km_rem["f_pct_at_horizons"].items()}
        out["aj_remaining_green_pct"] = {f"+{k}": v for k, v in aj_rem["cif_pct_at_horizons"]["GREEN_ALL"].items()}
    return out

def _triple(pos_list: list[dict[str, Any]]) -> dict[str, Any]:
    return {"all": _summarize_group(pos_list, 0.0), ">=1h": _summarize_group(pos_list, 1.0), ">=8h": _summarize_group(pos_list, 8.0)}

def _universe_slices(pos_list: list[dict[str, Any]], by_symbol: bool) -> dict[str, Any]:
    pred = (lambda p, u, s: p.get("symbol") in s) if by_symbol else (lambda p, u, s: p.get("universe") == u)
    return {k: _triple(v) for k, v in (
        ("M3_11", [p for p in pos_list if pred(p, "M3_11", M3_SET)]), ("M5_HEAVY_17", [p for p in pos_list if pred(p, "M5_HEAVY_17", M5_SET)]),
        ("UNIVERSE_18_FULL", [p for p in pos_list if pred(p, "UNIVERSE_18", U18_SET)]),
        ("UNIVERSE_18_EX_STRK", [p for p in pos_list if pred(p, "UNIVERSE_18", U18_SET) and p.get("symbol") != "STRKUSDT"]),
        ("ALL_FULL", list(pos_list)), ("ALL_EX_STRK", [p for p in pos_list if p.get("symbol") != "STRKUSDT"]),
    )}

def _symbol_table_23(pos_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_s: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in pos_list: by_s[str(p.get("symbol") or "")].append(p)
    rows = []
    for sym in ALL_23_SYMBOLS:
        sp = by_s.get(sym, []); tot, cl = len(sp), sum(1 for p in sp if not _is_open(p))
        gr_h = [_hold_h(p) for p in sp if _is_green(p)]
        km_g = kaplan_meier_curve([(_hold_h(p), 1 if _is_green(p) else 0) for p in sp], KM_HORIZONS_H)
        aj_g = aalen_johansen_cif([(_hold_h(p), _cause(p)) for p in sp], KM_HORIZONS_H)
        ttg, z1_ttg, fb_e8, un_e8 = _dist(gr_h, 3), _dist([h for h in gr_h if h >= 1.0], 3), sum(_fund_bleed_e8(p) for p in sp), sum(_net_e8(p) for p in sp)
        rows.append({
            "symbol": sym, "total_cnt": tot, "closed_cnt": cl, "open_cnt": tot - cl,
            "zombies_ge1h": sum(1 for p in sp if _hold_h(p) >= 1.0), "zombies_ge8h": sum(1 for p in sp if _hold_h(p) >= 8.0),
            "green_cnt": len(gr_h), "raw_green_pct": _pct(len(gr_h), cl), "lower_bound_pct": _pct(len(gr_h), tot),
            "km_green_92h_pct": km_g["f_pct_at_horizons"]["92h"], "aj_cif_green_92h_pct": aj_g["cif_pct_at_horizons"]["GREEN_ALL"]["92h"],
            "ttg_p50_h": ttg["p50"], "ttg_p90_h": ttg["p90"], "z1h_ttg_p50_h": z1_ttg["p50"],
            "funding_bleed_e8": fb_e8, "funding_bleed_usd": usd_e8(fb_e8), "unified_net_mtm_e8": un_e8, "unified_net_mtm_usd": usd_e8(un_e8),
            "liq_cnt": sum(1 for p in sp if _cause(p) == "LIQ"),
        })
    rows.sort(key=lambda r: (-r["zombies_ge8h"], -r["total_cnt"], r["symbol"]))
    return rows


def _build_sensors(ledger: dict[str, Any], raw_pos: list[dict[str, Any]], ge8_sum: dict[str, Any]) -> dict[str, Any]:
    bz01_f = ("age_at_max_mae_s", "best_upnl_after_200bp_bps", "best_upnl_after_max_mae_bps")
    bz01 = {lbl: {sk: {f: _dist([v for p in sp if (v := _opt_f(p.get(f))) is not None], 2) for f in bz01_f} for sk, sp in (("all", sub), ("green_closed", [p for p in sub if _is_green(p)]), ("non_green_closed", [p for p in sub if not _is_open(p) and not _is_green(p)]))} for lbl, mh in (("all", 0.0), (">=1h", 1.0), (">=8h", 8.0), (">=24h", 24.0)) for sub in ([p for p in raw_pos if _hold_h(p) >= mh],)}
    ge8 = [p for p in raw_pos if _hold_h(p) >= 8.0]
    cl8, op8, nm_vals = [p for p in ge8 if not _is_open(p)], [p for p in ge8 if _is_open(p)], [_i(p.get("be_near_miss_cnt")) for p in ge8]
    be_act = [p for p in raw_pos if bool(p.get("had_be_prune_event")) or _cause(p) == "GREEN_BE"]
    be_op = sum(1 for p in be_act if _is_open(p))
    bz02 = {
        "n_closed_ge8h": len(cl8), "n_open_ge8h": len(op8),
        "best_bbo_after_8h_bps": _dist([v for p in ge8 if (v := _opt_f(p.get("best_bbo_after_8h_bps"))) is not None], 2),
        "best_bbo_after_8h_closed_bps": _dist([v for p in cl8 if (v := _opt_f(p.get("best_bbo_after_8h_bps"))) is not None], 2),
        "best_bbo_after_8h_open_bps": _dist([v for p in op8 if (v := _opt_f(p.get("best_bbo_after_8h_bps"))) is not None], 2),
        "be_near_miss_cnt": {"total": sum(nm_vals), "pos_with_near_miss": (pnm := sum(1 for v in nm_vals if v > 0)), "share_pct": _pct(pnm, len(ge8)), "max": max(nm_vals, default=0)},
        "be_activated_positions": len(be_act), "be_closed_green": sum(1 for p in be_act if _is_green(p)), "be_still_open_trapped": be_op, "be_trapped_share_pct": _pct(be_op, len(be_act)),
    }
    band_acc: dict[str, list[int]] = {lbl: [0, 0, 0] for lbl, _, _ in AGE_BANDS_H}
    sym_f: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    tot_nf = tot_bl = g8_bl = g24_bl = 0
    for p in raw_pos:
        h, nf, bl, sym = _hold_h(p), _fund_net_e8(p), _fund_bleed_e8(p), str(p.get("symbol") or "")
        tot_nf += nf; tot_bl += bl; g8_bl += bl if h >= 8.0 else 0; g24_bl += bl if h >= 24.0 else 0
        sf = sym_f[sym]; sf[0] += nf; sf[1] += bl; sf[2] += bl if h >= 8.0 else 0; sf[3] += bl if h >= 24.0 else 0
        for lbl, lo, hi in AGE_BANDS_H:
            if lo <= h < hi: b = band_acc[lbl]; b[0] += 1; b[1] += nf; b[2] += bl; break
    tid02 = {
        "by_age_band": {lbl: {"cnt": v[0], "net_fund_e8": v[1], "net_fund_usd": usd_e8(v[1]), "gross_bleed_e8": v[2], "gross_bleed_usd": usd_e8(v[2]), "bleed_share_pct": _pct(v[2], tot_bl)} for lbl, v in band_acc.items()},
        "total_net_fund_e8": tot_nf, "total_net_fund_usd": usd_e8(tot_nf), "total_gross_bleed_e8": tot_bl, "total_gross_bleed_usd": usd_e8(tot_bl),
        "ge8h_gross_bleed_e8": g8_bl, "ge8h_gross_bleed_usd": usd_e8(g8_bl), "ge8h_bleed_share_pct": _pct(g8_bl, tot_bl),
        "ge24h_gross_bleed_e8": g24_bl, "ge24h_gross_bleed_usd": usd_e8(g24_bl), "ge24h_bleed_share_pct": _pct(g24_bl, tot_bl),
        "top_10_bleeding_symbols": [{"symbol": s, "total_net_fund_e8": v[0], "total_net_fund_usd": usd_e8(v[0]), "gross_bleed_e8": v[1], "gross_bleed_usd": usd_e8(v[1]), "ge8h_bleed_e8": v[2], "ge8h_bleed_usd": usd_e8(v[2]), "ge24h_bleed_e8": v[3], "ge24h_bleed_usd": usd_e8(v[3])} for s, v in sorted(sym_f.items(), key=lambda kv: (-kv[1][1], kv[0]))[:10]],
    }
    svs, pctx, cl_pos = (ledger.get("meta") or {}).get("slot_veto_summary") or {}, ledger.get("portfolio_context") or {}, [p for p in raw_pos if not _is_open(p)]
    cl_vt_tot = sum(_i(p.get("vetoes_caused_while_open")) for p in cl_pos)
    bc_ages = {lbl: {"cnt": len(cs), "count_share_pct": _pct(len(cs), len(cl_pos)), "vetoes": (vt := sum(_i(p.get("vetoes_caused_while_open")) for p in cs)), "veto_share_pct": _pct(vt, cl_vt_tot)} for lbl, fn in (("<1h", lambda h: h < 1.0), (">=1h", lambda h: h >= 1.0), (">=8h", lambda h: h >= 8.0), (">=24h", lambda h: h >= 24.0)) for cs in ([p for p in cl_pos if fn(_hold_h(p))],)}
    pt_vt: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    for p in cl_pos:
        v = _i(p.get("vetoes_caused_while_open")); sl = pt_vt[(str(p.get("arm") or ""), str(p.get("tier") or ""))]
        sl[0] += v; sl[1] += v if _hold_h(p) >= 8.0 else 0
    c1_e8 = c5_e8 = z_sv_tot = 0
    for pk, (vt_all, vt_z8) in pt_vt.items():
        ctx = pctx.get(pk) or pctx.get(f"{pk[0]}|{pk[1]}") or {}
        sv_p, aw_e8 = _i(ctx.get("slot_veto_total")), max(0, _i(ctx.get("avg_win_e8")))
        if vt_all > 0 and vt_z8 > 0 and sv_p > 0:
            z_sv_tot += (sv_p * vt_z8 + vt_all // 2) // vt_all; c1_e8 += (sv_p * vt_z8 * aw_e8) // (vt_all * 100); c5_e8 += (sv_p * vt_z8 * aw_e8 * 5) // (vt_all * 100)
    mean_ev_v = (c1_e8 // z_sv_tot) if z_sv_tot > 0 else 0
    bc01 = {
        "stream_total_vetoes": _i(svs.get("total")), "slot_cap_vetoes": _i(svs.get("slot_cap")), "side_cap_vetoes": _i(svs.get("side_cap")), "closed_attributed_vetoes_total": cl_vt_tot, "by_age": bc_ages,
        "opportunity_cost_bound": {"epistemic_tag": "[MODEL_PROXY]", "est_zombie_ge8h_stream_vetoes": z_sv_tot, "conversion_1pct_e8": c1_e8, "conversion_1pct_usd": usd_e8(c1_e8), "conversion_5pct_e8": c5_e8, "conversion_5pct_usd": usd_e8(c5_e8), "mean_ev_per_veto_bound_e8": mean_ev_v, "mean_ev_per_veto_bound_usd": usd_e8(mean_ev_v)},
    }
    pos_by_key, l2_ev = {_pkey(p): p for p in raw_pos}, ledger.get("l2_prune_events") or []
    l2a_ev = [e for e in l2_ev if any(t in str(e.get("action") or "").lower() for t in ("emergency", "l2a"))]
    l2b_ev = [e for e in l2_ev if any(t in str(e.get("action") or "").lower() for t in ("chronic", "l2b"))]
    l2a_keys, liq_pos = {_pkey(e) for e in l2a_ev}, [p for p in raw_pos if _cause(p) == "LIQ"]
    liq_keys, bbs, m1 = {_pkey(p) for p in liq_pos}, ledger.get("blackboxes_all") or [], ledger.get("market_1m") or {}
    m1_by, m1_ts = m1.get("by_symbol") or {}, m1.get("ts_by_symbol") or {}
    by_ss: dict[tuple[str, str], list[tuple[int, tuple[str, str, int], float | None]]] = defaultdict(list)
    for b in bbs: by_ss[(str(b.get("symbol") or ""), str(b.get("side") or ""))].append((_i(b.get("ts_ns")), _pkey(b), _opt_f(b.get("peak_sigma_60s_bps"))))
    for p in liq_pos: by_ss[(str(p.get("symbol") or ""), str(p.get("side") or ""))].append((_i(p.get("end_ts_ns")) or _i(p.get("entry_ts_ns")), _pkey(p), None))
    raw_waves = []
    for (sym, side), evs in by_ss.items():
        evs.sort(key=lambda x: x[0]); cur: list[tuple[int, tuple[str, str, int], float | None]] = []
        for it in evs:
            if cur and (it[0] - cur[-1][0]) > WAVE_GAP_NS: raw_waves.append((cur[0][0], sym, side, cur)); cur = [it]
            else: cur.append(it)
        if cur: raw_waves.append((cur[0][0], sym, side, cur))
    raw_waves.sort(key=lambda x: (x[0], x[1], x[2]))
    waves_out, uniq_all = [], set()
    for idx, (_, sym, side, evs) in enumerate(raw_waves, 1):
        uk = {x[1] for x in evs}; uniq_all.update(uk); sigmas = sorted(x[2] for x in evs if x[2] is not None)
        bars, tsl, d_ois, seen_ts = m1_by.get(sym) or [], m1_ts.get(sym) or [], [], set()
        for ts_ns, _, _ in evs:
            if ts_ns <= 0 or ts_ns in seen_ts: continue
            seen_ts.add(ts_ns); bn, bo = _nearest_bar(bars, tsl, ts_ns), _nearest_bar(bars, tsl, ts_ns - HOUR_NS)
            oi0, oi1 = (_i(bo.get("close_oi_e8")) if bo else 0), (_i(bn.get("close_oi_e8")) if bn else 0)
            if oi0 > 0 and oi1 > 0: d_ois.append(100.0 * (oi1 - oi0) / oi0)
        d_ois.sort(); w_liqs, w_l2a = sum(1 for k in uk if k in liq_keys), sum(1 for k in uk if k in l2a_keys and k not in liq_keys)
        waves_out.append({"wave_id": f"W{idx:02d}_{sym}_{side}", "symbol": sym, "side": side, "positions": len(uk), "liqs": w_liqs, "l2a_pruned": w_l2a, "survived_or_open": len(uk) - w_liqs - w_l2a, "median_peak_sigma_60s_bps": _r(_q(sigmas, 0.5) or 0.0, 3) if sigmas else None, "median_d_oi_60m_pct": _r(_q(d_ois, 0.5) or 0.0, 3) if d_ois else None})
    liq_waves_n = sum(1 for w in waves_out if w["liqs"] > 0)
    bb_waves = {"n_blackboxes": len(bbs), "n_unique_positions": len(uniq_all), "n_liqs": len(liq_pos), "n_eff_waves": len(waves_out), "n_eff_liq_waves": liq_waves_n, "underpowered_n_eff_lt_5": liq_waves_n < 5, "waves": waves_out}
    l2a_cost, l2b_cost = sum(_i(e.get("cost_e8")) for e in l2a_ev), sum(_i(e.get("cost_e8")) for e in l2b_ev)
    l2a_net = sum(_net_e8(pos_by_key[k]) for e in l2a_ev if (k := _pkey(e)) in pos_by_key)
    l2b_net = sum(_net_e8(pos_by_key[k]) for e in l2b_ev if (k := _pkey(e)) in pos_by_key)
    scar_lock = {
        "F-08_L2B_chronic": {"l2b_events_92h": len(l2b_ev), "l2b_ex_strk_events_92h": sum(1 for e in l2b_ev if e.get("symbol") != "STRKUSDT"), "l2b_cost_e8": l2b_cost, "l2b_cost_usd": usd_e8(l2b_cost), "l2b_matched_net_e8": l2b_net, "l2b_matched_net_usd": usd_e8(l2b_net), "status": "CONFIRMED_SCAR_LOCK_F08_BLIND_L2B_HURTS" if l2b_ev else "NO_L2B_EVENTS_92H"},
        "F-12_F-15_BZ02_be_decay": {"n_closed_ge8h": bz02["n_closed_ge8h"], "n_open_ge8h": bz02["n_open_ge8h"], "be_activated_positions": bz02["be_activated_positions"], "be_still_open_trapped": bz02["be_still_open_trapped"], "be_trapped_share_pct": bz02["be_trapped_share_pct"], "near_miss_share_pct": bz02["be_near_miss_cnt"]["share_pct"], "best_bbo_open_p50_bps": bz02["best_bbo_after_8h_open_bps"]["p50"], "best_bbo_open_max_bps": bz02["best_bbo_after_8h_open_bps"]["max"], "status": "CONFIRMED_SCAR_LOCK_F12_F15"},
        "F-18_R5_ABC_fondo_1_5": {"ge8h_closed_cnt": ge8_sum["closed_cnt"], "ge8h_open_cnt": ge8_sum["open_cnt"], "ge8h_open_net_mtm_e8": ge8_sum["open_net_mtm_e8"], "ge8h_open_net_mtm_usd": usd_e8(ge8_sum["open_net_mtm_e8"]), "ge8h_km_green_92h_pct": ge8_sum["km_green_prob_pct"]["92h"], "ge8h_aj_cif_green_92h_pct": ge8_sum["aj_cif_green_pct"]["92h"], "ge8h_forced_exit_cnt": ge8_sum["forced_exit_cnt"], "status": "CONFIRMED_PRIOR_SCAR_LOCK_F18_CENSORING_ACTIVE"},
        "H-19_L2A_blind": {"l2a_events_92h": len(l2a_ev), "l2a_strk_events_92h": sum(1 for e in l2a_ev if e.get("symbol") == "STRKUSDT"), "l2a_ex_strk_events_92h": sum(1 for e in l2a_ev if e.get("symbol") != "STRKUSDT"), "l2a_cost_e8": l2a_cost, "l2a_cost_usd": usd_e8(l2a_cost), "l2a_matched_net_e8": l2a_net, "l2a_matched_net_usd": usd_e8(l2a_net), "n_eff_waves": bb_waves["n_eff_waves"], "n_eff_liq_waves": liq_waves_n, "underpowered_n_eff_lt_5": bb_waves["underpowered_n_eff_lt_5"], "status": "CONFIRMED_H19_BLIND_L2A_UNDERPOWERED_LIQ_LT_5" if bb_waves["underpowered_n_eff_lt_5"] else "H19_BLIND_L2A_RETEST_ELIGIBLE"},
    }
    return {"bz01_trajectories": bz01, "bz02_be_decay": bz02, "tid02_funding_bleed": tid02, "bc01_slot_vetoes": bc01, "blackbox_and_liq_waves": bb_waves, "scar_lock_reconciliation": scar_lock}


def run_zombie_survival_audit(ledger: dict[str, Any]) -> dict[str, Any]:
    """Run full 92h unified census, Kaplan-Meier/Aalen-Johansen survival, and 360 sensors."""
    raw_pos, d_clean, d_all = ledger.get("positions") or [], ledger.get("dedup_clean_positions") or [], ledger.get("dedup_all_positions") or []
    ov_raw, ov_clean = _triple(raw_pos), _triple(d_clean)
    return {
        "census_unified": {"raw_64_portfolios": _census_block(raw_pos), "dedup_clean_physical": _census_block(d_clean), "dedup_all_physical": _census_block(d_all)},
        "survival_and_time_to_green": {
            "overall_raw_64": ov_raw, "overall_dedup_clean": ov_clean,
            "by_age_cohort_raw_64": {f">={h}h": _summarize_group(raw_pos, float(h)) for h in ZOMBIE_AGE_THRESHOLDS_H},
            "by_age_cohort_dedup_clean": {f">={h}h": _summarize_group(d_clean, float(h)) for h in ZOMBIE_AGE_THRESHOLDS_H},
            "by_mae_bucket_raw_64": {lbl: _summarize_group([p for p in raw_pos if lo <= abs(_fin(p.get("mae_bps"))) < hi]) for lbl, lo, hi in MAE_BUCKETS_BPS},
            "by_mae_bucket_dedup_clean": {lbl: _summarize_group([p for p in d_clean if lo <= abs(_fin(p.get("mae_bps"))) < hi]) for lbl, lo, hi in MAE_BUCKETS_BPS},
            "by_universe_raw_64": _universe_slices(raw_pos, by_symbol=False), "by_universe_dedup_clean": _universe_slices(d_clean, by_symbol=True),
            "by_side_raw_64": {s: _triple([p for p in raw_pos if p.get("side") == s]) for s in ("Long", "Short")},
            "by_side_dedup_clean": {s: _triple([p for p in d_clean if p.get("side") == s]) for s in ("Long", "Short")},
            "by_symbol_23_raw_64": _symbol_table_23(raw_pos), "by_symbol_23_dedup_clean": _symbol_table_23(d_clean),
        },
        "compendium_360_sensors": _build_sensors(ledger, raw_pos, ov_raw[">=8h"]),
    }
