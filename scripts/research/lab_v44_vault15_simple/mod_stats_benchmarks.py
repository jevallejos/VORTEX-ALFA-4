"""Comparative Statistics, Paired Differentials, LOSO & Vault Benchmarks for Lab V4.4."""

from __future__ import annotations

import math
from typing import Any

from . import (
    E8, FAMILIES, FAMILY_REF_V2, K_BUDGET_SPENT, LARGE_TIERS, M_CUM_LIVE, OFFICIAL_CUT_CLT,
    OFFICIAL_CUT_HOURS, PROD_HOST_NO_TOUCH, SMALL_TIERS, STAGE_LABEL_DEFAULT, T_CRIT_V4,
    THIN_SYMBOLS, TIER_W0_E8, TIERS, usd_e8,
)

NW_LAG_DEFAULT = 6
SCALES: tuple[tuple[str, tuple[str, ...]], ...] = (("All", TIERS), ("Small", SMALL_TIERS), ("Large", LARGE_TIERS))
FAMILY_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (("M3", ("M3",)), ("M5", ("M5",)), ("M4", ("M4",)), ("ALL", FAMILIES))
SLICES: tuple[tuple[str, frozenset[str]], ...] = (("Full", frozenset()), ("Ex-STRK", frozenset({"STRKUSDT"})), ("Ex-THIN", THIN_SYMBOLS))
PAIRED_SPECS: tuple[tuple[str, int, str, int, str], ...] = (
    ("V2_NOCYCLE_V15_HWM_vs_V2_ACTUAL", 1, "V2_NOCYCLE_V15_HWM", 1, "V2_ACTUAL"),
    ("V2_NOCYCLE_V15_RAW_vs_V2_ACTUAL", 1, "V2_NOCYCLE_V15_RAW", 1, "V2_ACTUAL"),
    ("REF_NOVAULT_V15_HWM_vs_REF_ACTUAL", 0, "REF_NOVAULT_V15_HWM", 0, "REF_ACTUAL"),
    ("REF_NOVAULT_V15_RAW_vs_REF_ACTUAL", 0, "REF_NOVAULT_V15_RAW", 0, "REF_ACTUAL"),
    ("REF_PURE_V15_HWM_vs_REF_ACTUAL", 0, "REF_PURE_V15_HWM", 0, "REF_ACTUAL"),
    ("REF_PURE_V15_RAW_vs_REF_ACTUAL", 0, "REF_PURE_V15_RAW", 0, "REF_ACTUAL"),
)
DUEL_SPECS: tuple[tuple[str, int, str, int, str], ...] = (
    ("V15_HWM", 1, "V2_NOCYCLE_V15_HWM", 0, "REF_PURE_V15_HWM"),
    ("V15_RAW", 1, "V2_NOCYCLE_V15_RAW", 0, "REF_PURE_V15_RAW"),
    ("V2_NOCYCLE_vs_REF_NOVAULT_HWM", 1, "V2_NOCYCLE_V15_HWM", 0, "REF_NOVAULT_V15_HWM"),
)
REF_MECH_VARIANTS: tuple[str, ...] = (
    "REF_ACTUAL", "REF_NOVAULT_V15_RAW", "REF_NOVAULT_V15_HWM", "REF_NOVAULT_PCT20_RAW",
    "REF_NOVAULT_PCT20_HWM", "REF_PURE_V15_RAW", "REF_PURE_V15_HWM", "REF_PURE_PCT20_RAW",
    "REF_PURE_PCT20_HWM", "REF_ACTUAL_R2D1_5BP", "REF_ACTUAL_R2D1_25BP", "REF_PURE_R2D1_5BP", "REF_PURE_R2D1_25BP",
)
V2_MECH_VARIANTS: tuple[str, ...] = (
    "V2_ACTUAL", "V2_NOCYCLE_V15_RAW", "V2_NOCYCLE_V15_HWM", "V2_NOCYCLE_PCT20_RAW",
    "V2_NOCYCLE_PCT20_HWM", "V2_ACTUAL_R2D1_5BP", "V2_ACTUAL_R2D1_25BP", "V2_NOCYCLE_R2D1_5BP", "V2_NOCYCLE_R2D1_25BP",
)
DECAP_PAIRS: tuple[tuple[int, str, str, str], ...] = (
    (0, "REF_NOVAULT", "REF_NOVAULT_V15_RAW", "REF_NOVAULT_V15_HWM"),
    (0, "REF_PURE", "REF_PURE_V15_RAW", "REF_PURE_V15_HWM"),
    (1, "V2_NOCYCLE", "V2_NOCYCLE_V15_RAW", "V2_NOCYCLE_V15_HWM"),
)


def _r(val: float, digits: int = 6) -> float:
    return round(val, digits) if math.isfinite(val) else 0.0


def _sign_int(val: int) -> int:
    return 1 if val > 0 else (-1 if val < 0 else 0)


def _resolve_uptime_h(ctx: dict[str, Any], sim_out: dict[str, Any], n_hours: int) -> float:
    for meta in (ctx.get("meta") or {}, sim_out.get("meta") or {}):
        for key in ("uptime_h", "duration_h", "hours"):
            val = meta.get(key)
            if isinstance(val, (int, float)) and not isinstance(val, bool) and val > 0:
                return float(val)
    ts_ns = ctx.get("pulse_ts_ns") or ()
    return ((int(ts_ns[-1]) - int(ts_ns[0])) / 3_600_000_000_000.0) if (len(ts_ns) >= 2 and ts_ns[-1] > ts_ns[0]) else float(max(n_hours, 1))


def _extract_proxy_delta_usd(rec: dict[str, Any]) -> float:
    if "proxy_delta_e_mtm_usd" in rec:
        return _r(float(rec["proxy_delta_e_mtm_usd"]), 6)
    cp = rec.get("compound_proxy")
    if isinstance(cp, dict):
        for k in ("proxy_delta_e_mtm_usd", "delta_e_mtm_usd", "delta_usd"):
            if k in cp:
                return _r(float(cp[k]), 6)
        for k in ("proxy_delta_e_mtm_e8", "delta_e_mtm_e8", "delta_e8"):
            if k in cp:
                return usd_e8(int(cp[k]), 6)
    return _r(float(cp), 6) if (isinstance(cp, (int, float)) and not isinstance(cp, bool)) else 0.0


def _extract_below_w0_pulses(rec: dict[str, Any], opw_curves: dict[Any, list[int]], arm: str, tier: str, var: str, w0_e8: int) -> int:
    for key in ("below_w0_pulses", "opw_below_w0_pulses"):
        if rec.get(key) is not None:
            return int(rec[key])
    curve = opw_curves.get((arm, tier, var))
    return sum(1 for v in curve if int(v) < w0_e8) if curve else 0


def newey_west_tstat_lag(xs: list[float], lag: int = 6) -> dict[str, float]:
    """Exact Bartlett-kernel Newey-West HAC t-statistic with fixed lag."""
    vals = [float(x) for x in xs if math.isfinite(float(x))]
    n = len(vals)
    if n == 0:
        return {"n": 0, "lag": 0, "mean": 0.0, "sum": 0.0, "se_hac": 0.0, "t_nw6": 0.0, "p_two_sided": 1.0}
    eff_lag = max(0, min(int(lag), max(0, n - 1)))
    total = sum(vals)
    mu = total / n
    resid = [x - mu for x in vals]
    lrv = sum(v * v for v in resid) / n
    for k in range(1, eff_lag + 1):
        lrv += 2.0 * (1.0 - k / (eff_lag + 1.0)) * (sum(resid[t] * resid[t - k] for t in range(k, n)) / n)
    se_hac = math.sqrt(max(lrv, 0.0)) / math.sqrt(n)
    t_nw = (mu / se_hac) if se_hac > 1e-15 else 0.0
    p_two = math.erfc(abs(t_nw) / math.sqrt(2.0))
    return {"n": n, "lag": eff_lag, "mean": _r(mu, 6), "sum": _r(total, 4), "se_hac": _r(se_hac, 6), "t_nw6": _r(t_nw, 4), "p_two_sided": _r(p_two, 6)}


def hourly_returns_from_curve(curve_e8: list[int], n_hours: int) -> list[int]:
    """Convert cumulative e8 MTM curve into exact integer hourly increments summing to curve_e8[-1]."""
    if n_hours <= 0:
        return []
    if not curve_e8:
        return [0] * n_hours
    last_idx, out, prev = len(curve_e8) - 1, [], 0
    for h in range(n_hours):
        end_idx = min((h + 1) * 60, last_idx) if h < n_hours - 1 else last_idx
        cur = int(curve_e8[end_idx])
        out.append(cur - prev)
        prev = cur
    return out


def _loso_metrics(delta_full_e8: int, sym_delta_e8: dict[str, int]) -> dict[str, Any]:
    if not sym_delta_e8:
        return {"loso_most_adverse_symbol": "", "loso_most_adverse_delta_usd": usd_e8(delta_full_e8), "loso_max_influence_symbol": "", "loso_max_influence_usd": 0.0, "loso_all_same_sign": True}
    sgn = 1 if delta_full_e8 >= 0 else -1
    adv_sym, adv_without = min(((s, delta_full_e8 - c) for s, c in sym_delta_e8.items()), key=lambda it: (sgn * it[1], it[0]))
    inf_sym, inf_abs = min(((s, abs(c)) for s, c in sym_delta_e8.items()), key=lambda it: (-it[1], it[0]))
    full_sign = _sign_int(delta_full_e8)
    return {
        "loso_most_adverse_symbol": adv_sym, "loso_most_adverse_delta_usd": usd_e8(adv_without),
        "loso_max_influence_symbol": inf_sym, "loso_max_influence_usd": usd_e8(inf_abs),
        "loso_all_same_sign": all(_sign_int(delta_full_e8 - c) == full_sign for c in sym_delta_e8.values()),
    }


def _accum_sym(target: dict[str, list[int]], sym_map: dict[str, list[int]], n_hours: int) -> None:
    for sym, vec in sym_map.items():
        acc = target.setdefault(sym, [0] * n_hours)
        for h in range(min(n_hours, len(vec))):
            acc[h] += int(vec[h])


def _eval_comparison_grid(
    by_port: dict[str, dict[str, Any]], hourly_cache: dict[tuple[str, str, str], list[int]],
    sym_hourly: dict[tuple[str, str, str], dict[str, list[int]]], n_hours: int,
    track_a: int, var_a: str, track_b: int, var_b: str,
) -> dict[str, Any]:
    grid, mid = {}, n_hours // 2
    for fam_lbl, fam_list in FAMILY_GROUPS:
        grid[fam_lbl] = {}
        arm_pairs = [(FAMILY_REF_V2[f][track_a], FAMILY_REF_V2[f][track_b]) for f in fam_list]
        for sc_lbl, tiers in SCALES:
            w0_e8 = vl_a = vl_b = opw_a = opw_b = tf_a = tf_b = 0
            a_full, b_full = [0] * n_hours, [0] * n_hours
            sym_a_h: dict[str, list[int]] = {}
            sym_b_h: dict[str, list[int]] = {}
            for arm_a, arm_b in arm_pairs:
                for tier in tiers:
                    ra, rb = by_port.get(f"{arm_a}|{tier}", {}).get(var_a, {}), by_port.get(f"{arm_b}|{tier}", {}).get(var_b, {})
                    w0_e8 += int(ra.get("w0_e8") or TIER_W0_E8[tier])
                    vl_a, vl_b = vl_a + int(ra.get("vault_locked_e8") or 0), vl_b + int(rb.get("vault_locked_e8") or 0)
                    opw_a, opw_b = opw_a + int(ra.get("op_wallet_e8") or 0), opw_b + int(rb.get("op_wallet_e8") or 0)
                    tf_a, tf_b = tf_a + int(ra.get("taker_flush_fees_e8") or 0), tf_b + int(rb.get("taker_flush_fees_e8") or 0)
                    ha, hb = hourly_cache.get((arm_a, tier, var_a)) or [0] * n_hours, hourly_cache.get((arm_b, tier, var_b)) or [0] * n_hours
                    for h in range(n_hours):
                        a_full[h] += ha[h]
                        b_full[h] += hb[h]
                    ba, bb = str(ra.get("base_mode") or var_a), str(rb.get("base_mode") or var_b)
                    _accum_sym(sym_a_h, sym_hourly.get((arm_a, tier, ba)) or sym_hourly.get((arm_a, tier, var_a), {}), n_hours)
                    _accum_sym(sym_b_h, sym_hourly.get((arm_b, tier, bb)) or sym_hourly.get((arm_b, tier, var_b), {}), n_hours)
            sym_tot = {s: sum(sym_a_h.get(s, ())) - sum(sym_b_h.get(s, ())) for s in (set(sym_a_h) | set(sym_b_h))}
            sc_out: dict[str, Any] = {}
            for slc_lbl, excl in SLICES:
                diff_h = [a_full[h] - b_full[h] for h in range(n_hours)]
                for s in excl:
                    va, vb = sym_a_h.get(s), sym_b_h.get(s)
                    if va or vb:
                        for h in range(n_hours):
                            diff_h[h] -= (va[h] if va else 0) - (vb[h] if vb else 0)
                delta_e8 = sum(diff_h)
                nw = newey_west_tstat_lag([v / E8 for v in diff_h], lag=NW_LAG_DEFAULT)
                h1_e8, h2_e8 = sum(diff_h[:mid]), sum(diff_h[mid:])
                cell = {
                    "w0_usd": usd_e8(w0_e8, 2), "delta_e_mtm_e8": delta_e8, "delta_e_mtm_usd": usd_e8(delta_e8),
                    "delta_e_mtm_bps_w0": _r(10_000.0 * delta_e8 / w0_e8, 2) if w0_e8 > 0 else 0.0,
                    "delta_vl_e8": vl_a - vl_b, "delta_vl_usd": usd_e8(vl_a - vl_b), "delta_opw_e8": opw_a - opw_b,
                    "delta_opw_usd": usd_e8(opw_a - opw_b), "taker_fee_saved_usd": usd_e8(tf_b - tf_a),
                    "t_nw6": nw["t_nw6"], "p_two_sided": nw["p_two_sided"], "passes_t_crit": abs(nw["t_nw6"]) >= T_CRIT_V4,
                    "h1_usd": usd_e8(h1_e8), "h2_usd": usd_e8(h2_e8), "h1_h2_same_sign": _sign_int(h1_e8) == _sign_int(h2_e8),
                    "epistemic_tag": "[INFERENCE]",
                }
                cell.update(_loso_metrics(delta_e8, {s: v for s, v in sym_tot.items() if s not in excl}))
                sc_out[slc_lbl] = cell
            grid[fam_lbl][sc_lbl] = sc_out
    return {"treatment": var_a, "control": var_b, "by_family_scale_slice": grid}


def _agg_track_variant(
    by_port: dict[str, dict[str, Any]], arms: tuple[str, ...], tiers: tuple[str, ...], var: str, uptime_h: float,
) -> dict[str, Any] | None:
    recs = [by_port[f"{a}|{t}"][var] for a in arms for t in tiers if var in by_port.get(f"{a}|{t}", {})]
    if not recs:
        return None
    w0_e8 = sum(int(r.get("w0_e8") or 0) for r in recs)
    vl_e8 = sum(int(r.get("vault_locked_e8") or 0) for r in recs)
    mtm_e8 = sum(int(r.get("e_mtm_net_e8") or 0) for r in recs)
    opw_e8 = sum(int(r.get("op_wallet_e8") or 0) for r in recs)
    surv_e8 = sum(int(r.get("vl_surviving_after_liq_e8") or 0) for r in recs)
    skip_e8 = sum(int(r.get("skipped_e8") or 0) for r in recs)
    tf_e8 = sum(int(r.get("taker_flush_fees_e8") or 0) for r in recs)
    min_opws = [float(r.get("min_opw_pct_w0", 100.0)) for r in recs]
    vpd = sum(float(r["vl_per_day_usd"]) for r in recs) if all("vl_per_day_usd" in r for r in recs) else (vl_e8 / E8) * 24.0 / max(uptime_h, 1e-9)
    mcv = _r(sum(float(r.get("deposit_cv") or 0.0) for r in recs) / len(recs), 4)
    return {
        "vl_usd": usd_e8(vl_e8), "vl_pct_w0": _r(100.0 * vl_e8 / w0_e8, 4) if w0_e8 > 0 else 0.0, "vl_per_day_usd": _r(vpd, 4),
        "e_mtm_net_usd": usd_e8(mtm_e8), "op_wallet_usd": usd_e8(opw_e8), "min_opw_pct_w0": _r(min(min_opws), 4),
        "tiers_below_w0_cnt": sum(1 for v in min_opws if v < 100.0 - 1e-6),
        "skipped_below_w0_cnt": sum(int(r.get("skipped_below_w0_cnt") or 0) for r in recs), "skipped_usd": usd_e8(skip_e8),
        "vl_surviving_after_liq_usd": usd_e8(surv_e8), "taker_flush_fees_usd": usd_e8(tf_e8),
        "mean_deposit_cv": mcv, "deposit_cv": mcv,
        "proxy_delta_e_mtm_usd": _r(sum(_extract_proxy_delta_usd(r) for r in recs), 4),
    }


def _build_vault_mechanism_comparison(
    by_port: dict[str, dict[str, Any]], opw_curves: dict[Any, list[int]], uptime_h: float,
) -> tuple[dict[str, Any], dict[str, Any]]:
    by_fs, by_fam = {}, {}
    for fam_lbl, fam_list in FAMILY_GROUPS:
        ref_arms, v2_arms = tuple(FAMILY_REF_V2[f][0] for f in fam_list), tuple(FAMILY_REF_V2[f][1] for f in fam_list)
        by_fs[fam_lbl] = {
            sc_lbl: {
                "ref_track": {v: r for v in REF_MECH_VARIANTS if (r := _agg_track_variant(by_port, ref_arms, tiers, v, uptime_h)) is not None},
                "v2_track": {v: r for v in V2_MECH_VARIANTS if (r := _agg_track_variant(by_port, v2_arms, tiers, v, uptime_h)) is not None},
            }
            for sc_lbl, tiers in SCALES
        }
        by_fam[fam_lbl] = {**by_fs[fam_lbl]["All"]["ref_track"], **by_fs[fam_lbl]["All"]["v2_track"]}
    decap_arms: dict[str, Any] = {"M4FortressV3": {}, "M4Ref": {}}
    raw_worst, raw_lbl, hwm_worst, hwm_lbl, decap_detected, tot_skip_cnt, tot_skip_e8 = 100.0, "", 100.0, "", False, 0, 0
    for fam in FAMILIES:
        for track, mode_lbl, v_raw, v_hwm in DECAP_PAIRS:
            arm = FAMILY_REF_V2[fam][track]
            for tier in TIERS:
                pdict = by_port.get(f"{arm}|{tier}", {})
                r_raw, r_hwm = pdict.get(v_raw), pdict.get(v_hwm)
                if not r_raw or not r_hwm:
                    continue
                m_raw, m_hwm = float(r_raw.get("min_opw_pct_w0", 100.0)), float(r_hwm.get("min_opw_pct_w0", 100.0))
                if m_raw < raw_worst or not raw_lbl:
                    raw_worst, raw_lbl = m_raw, f"{arm}|{tier}|{v_raw}"
                if m_hwm < hwm_worst or not hwm_lbl:
                    hwm_worst, hwm_lbl = m_hwm, f"{arm}|{tier}|{v_hwm}"
                sk_cnt, sk_e8 = int(r_hwm.get("skipped_below_w0_cnt") or 0), int(r_hwm.get("skipped_e8") or 0)
                tot_skip_cnt, tot_skip_e8 = tot_skip_cnt + sk_cnt, tot_skip_e8 + sk_e8
                if (m_raw < m_hwm - 1e-6) or sk_cnt > 0 or (m_raw < 100.0 - 1e-6 and int(r_raw.get("op_wallet_e8") or 0) < int(r_hwm.get("op_wallet_e8") or 0)):
                    decap_detected = True
                if arm in decap_arms:
                    w0_r, w0_h = int(r_raw.get("w0_e8") or TIER_W0_E8[tier]), int(r_hwm.get("w0_e8") or TIER_W0_E8[tier])
                    s_raw = {"min_opw_pct_w0": _r(m_raw, 4), "below_w0_pulses": _extract_below_w0_pulses(r_raw, opw_curves, arm, tier, v_raw, w0_r), "op_wallet_usd": usd_e8(int(r_raw.get("op_wallet_e8") or 0)), "vl_usd": usd_e8(int(r_raw.get("vault_locked_e8") or 0)), "skipped_below_w0_cnt": int(r_raw.get("skipped_below_w0_cnt") or 0), "skipped_usd": usd_e8(int(r_raw.get("skipped_e8") or 0))}
                    s_hwm = {"min_opw_pct_w0": _r(m_hwm, 4), "below_w0_pulses": _extract_below_w0_pulses(r_hwm, opw_curves, arm, tier, v_hwm, w0_h), "op_wallet_usd": usd_e8(int(r_hwm.get("op_wallet_e8") or 0)), "vl_usd": usd_e8(int(r_hwm.get("vault_locked_e8") or 0)), "skipped_below_w0_cnt": sk_cnt, "skipped_usd": usd_e8(sk_e8)}
                    decap_arms[arm].setdefault(mode_lbl, {})[tier] = {"V15_RAW": s_raw, "V15_HWM": s_hwm, "delta_min_opw_pct": _r(m_hwm - m_raw, 4), "hwm_prevented_decap": (sk_cnt > 0) or (m_raw < m_hwm - 1e-6)}
    global_decap = {
        "decapitalization_detected_v15_raw": decap_detected, "v15_raw_worst_min_opw_pct": _r(raw_worst, 4),
        "v15_raw_worst_portfolio": raw_lbl, "v15_hwm_worst_min_opw_pct": _r(hwm_worst, 4),
        "v15_hwm_worst_portfolio": hwm_lbl, "total_hwm_skipped_below_w0_cnt": tot_skip_cnt, "total_hwm_skipped_usd": usd_e8(tot_skip_e8),
    }
    decap_audit = {**global_decap, **decap_arms, "global_summary": global_decap}
    return {"by_family": by_fam, "by_family_scale": by_fs, "decapitalization_audit": decap_audit}, global_decap


def _build_epistemic_verdict(
    ctx: dict[str, Any], uptime_h: float, paired: dict[str, Any], duels: dict[str, Any],
    mech_cmp: dict[str, Any], decap_g: dict[str, Any],
) -> dict[str, Any]:
    max_t, max_lbl, any_pass = 0.0, "", False
    for grp, tbl in (("paired", paired), ("duel", duels)):
        for cn, entry in tbl.items():
            for fam, scs in entry["by_family_scale_slice"].items():
                for sc, slcs in scs.items():
                    for slc, cell in slcs.items():
                        at = abs(float(cell["t_nw6"]))
                        if at > max_t or not max_lbl:
                            max_t, max_lbl = at, f"{grp}:{cn}|{fam}|{sc}|{slc}"
                        any_pass = any_pass or bool(cell["passes_t_crit"])
    meets_432 = uptime_h >= OFFICIAL_CUT_HOURS
    stage = str((ctx.get("meta") or {}).get("stage_label") or ("STAGE2_BLIND_OOS_432H" if meets_432 else STAGE_LABEL_DEFAULT))
    ar, av = mech_cmp["by_family_scale"]["ALL"]["All"]["ref_track"], mech_cmp["by_family_scale"]["ALL"]["All"]["v2_track"]
    rn_f = paired["REF_NOVAULT_V15_HWM_vs_REF_ACTUAL"]["by_family_scale_slice"]["ALL"]["All"]["Full"]
    rp_all = paired["REF_PURE_V15_HWM_vs_REF_ACTUAL"]["by_family_scale_slice"]["ALL"]["All"]
    v2_all = paired["V2_NOCYCLE_V15_HWM_vs_V2_ACTUAL"]["by_family_scale_slice"]["ALL"]["All"]
    d_all = duels["V15_HWM"]["by_family_scale_slice"]["ALL"]["All"]
    dnv = duels["V2_NOCYCLE_vs_REF_NOVAULT_HWM"]["by_family_scale_slice"]["ALL"]["All"]["Full"]
    rp_f, rp_xs, v2_f, v2_xs, df, dxs = rp_all["Full"], rp_all["Ex-STRK"], v2_all["Full"], v2_all["Ex-STRK"], d_all["Full"], d_all["Ex-STRK"]
    rv15, rpct, vv15, vpct = ar.get("REF_PURE_V15_HWM", {}), ar.get("REF_PURE_PCT20_HWM", {}), av.get("V2_NOCYCLE_V15_HWM", {}), av.get("V2_NOCYCLE_PCT20_HWM", {})
    r5, r25, v5, v25 = ar.get("REF_PURE_R2D1_5BP", {}), ar.get("REF_PURE_R2D1_25BP", {}), av.get("V2_NOCYCLE_R2D1_5BP", {}), av.get("V2_NOCYCLE_R2D1_25BP", {})
    gate_tag = f"OOS_{OFFICIAL_CUT_HOURS:.0f}H_GATE_REACHED" if meets_432 else f"EXPLORATORY_NO_PROMOTION_UNTIL_{OFFICIAL_CUT_HOURS:.0f}H"
    verdicts = {
        "vault_rule": f"{'HWM_MANDATORY_DECAP_BLOCKED' if decap_g['decapitalization_detected_v15_raw'] else 'NO_RAW_DECAP_OBSERVED'}: V15_RAW min_opw={decap_g['v15_raw_worst_min_opw_pct']:.2f}% vs V15_HWM={decap_g['v15_hwm_worst_min_opw_pct']:.2f}%; HWM skipped {decap_g['total_hwm_skipped_below_w0_cnt']} deposits (${decap_g['total_hwm_skipped_usd']:.2f}).",
        "ref_simplification": f"REF_NOVAULT_V15_HWM dMTM={rn_f['delta_e_mtm_usd']:+.2f} (t={rn_f['t_nw6']:+.2f}); REF_PURE_V15_HWM dMTM={rp_f['delta_e_mtm_usd']:+.2f} (Ex-STRK={rp_xs['delta_e_mtm_usd']:+.2f}, t={rp_f['t_nw6']:+.2f}, dVL={rp_f['delta_vl_usd']:+.2f}, fee_saved=${rp_f['taker_fee_saved_usd']:.2f}, pass={rp_f['passes_t_crit']}).",
        "v2_simplification": f"V2_NOCYCLE_V15_HWM vs V2_ACTUAL: dMTM={v2_f['delta_e_mtm_usd']:+.2f} (Ex-STRK={v2_xs['delta_e_mtm_usd']:+.2f}, t={v2_f['t_nw6']:+.2f}, H1/H2_same={v2_f['h1_h2_same_sign']}, dVL={v2_f['delta_vl_usd']:+.2f}, taker_saved=${v2_f['taker_fee_saved_usd']:.2f}, pass={v2_f['passes_t_crit']}).",
        "duel_v2_vs_ref_pure": f"V2_NOCYCLE_V15_HWM vs REF_PURE_V15_HWM: dMTM={df['delta_e_mtm_usd']:+.2f} (Ex-STRK={dxs['delta_e_mtm_usd']:+.2f}, t={df['t_nw6']:+.2f}, LOSO_adv={df['loso_most_adverse_symbol']}:{df['loso_most_adverse_delta_usd']:+.2f}, all_same={df['loso_all_same_sign']}); vs REF_NOVAULT_HWM={dnv['delta_e_mtm_usd']:+.2f} (t={dnv['t_nw6']:+.2f}).",
        "smoothing_1in5_vs_pct20": f"RefPure V15_HWM VL=${rv15.get('vl_usd', 0.0):.2f} (CV={rv15.get('mean_deposit_cv', 0.0):.2f}) vs PCT20_HWM VL=${rpct.get('vl_usd', 0.0):.2f} (CV={rpct.get('mean_deposit_cv', 0.0):.2f}); V2NoCycle V15_HWM VL=${vv15.get('vl_usd', 0.0):.2f} (CV={vv15.get('mean_deposit_cv', 0.0):.2f}) vs PCT20_HWM VL=${vpct.get('vl_usd', 0.0):.2f} (CV={vpct.get('mean_deposit_cv', 0.0):.2f}).",
        "r2d1_vs_v15": f"RefPure V15_HWM VL=${rv15.get('vl_usd', 0.0):.2f} vs R2D1_5bp=${r5.get('vl_usd', 0.0):.2f} / R2D1_25bp=${r25.get('vl_usd', 0.0):.2f}; V2NoCycle V15_HWM VL=${vv15.get('vl_usd', 0.0):.2f} vs R2D1_5bp=${v5.get('vl_usd', 0.0):.2f} / R2D1_25bp=${v25.get('vl_usd', 0.0):.2f}.",
        "v44_candidates_for_432h": f"{gate_tag} ({OFFICIAL_CUT_CLT}, host={PROD_HOST_NO_TOUCH}, k={K_BUDGET_SPENT}, M_cum={M_CUM_LIVE}, t_crit={T_CRIT_V4}): shortlist V2_NOCYCLE_V15_HWM, REF_PURE_V15_HWM, and PCT20_HWM smoothing comparator (current={uptime_h:.2f}h).",
    }
    return {
        "stage_label": stage, "k_budget_spent": K_BUDGET_SPENT, "m_cum_live": M_CUM_LIVE, "t_crit": T_CRIT_V4,
        "promotion_forbidden_lt_432h": True, "runtime_meets_432h_gate": meets_432, "any_diff_passes_t_crit": any_pass,
        "max_abs_t_nw6": _r(max_t, 4), "max_abs_t_nw6_label": max_lbl,
        "decapitalization_detected_v15_raw": decap_g["decapitalization_detected_v15_raw"],
        "v15_raw_worst_min_opw_pct": decap_g["v15_raw_worst_min_opw_pct"],
        "v15_hwm_worst_min_opw_pct": decap_g["v15_hwm_worst_min_opw_pct"], "verdicts": verdicts,
    }


def run_benchmarks_and_stats(ctx: dict[str, Any], sim_out: dict[str, Any]) -> dict[str, Any]:
    """Run paired Newey-West lag-6 differentials, direct duels, LOSO, vault comparisons & epistemic verdict."""
    in_mem = sim_out.get("_in_memory") or {}
    n_hours = int(in_mem.get("n_hours") or 90)
    uptime_h = _resolve_uptime_h(ctx, sim_out, n_hours)
    by_port = sim_out.get("by_portfolio") or {}
    hourly_cache = {k: hourly_returns_from_curve(v, n_hours) for k, v in (in_mem.get("mtm_curves_e8") or {}).items()}
    sym_hourly = in_mem.get("symbol_hourly_e8") or {}
    paired = {n: _eval_comparison_grid(by_port, hourly_cache, sym_hourly, n_hours, ta, va, tb, vb) for n, ta, va, tb, vb in PAIRED_SPECS}
    duels = {n: _eval_comparison_grid(by_port, hourly_cache, sym_hourly, n_hours, ta, va, tb, vb) for n, ta, va, tb, vb in DUEL_SPECS}
    mech_cmp, decap_g = _build_vault_mechanism_comparison(by_port, in_mem.get("opw_curves_e8") or {}, uptime_h)
    return {
        "meta": {"n_hours": n_hours, "uptime_h": _r(uptime_h, 4), "nw_lag": NW_LAG_DEFAULT, "t_crit": T_CRIT_V4, "m_cum_live": M_CUM_LIVE, "k_budget_spent": K_BUDGET_SPENT, "official_cut_clt": OFFICIAL_CUT_CLT, "official_cut_hours": OFFICIAL_CUT_HOURS, "prod_host_no_touch": PROD_HOST_NO_TOUCH, "thin_symbols": sorted(THIN_SYMBOLS)},
        "paired_differentials": paired, "direct_duel_v2_nocycle_vs_ref_pure": duels,
        "vault_mechanism_comparison": mech_cmp, "epistemic_verdict": _build_epistemic_verdict(ctx, uptime_h, paired, duels, mech_cmp, decap_g),
    }
