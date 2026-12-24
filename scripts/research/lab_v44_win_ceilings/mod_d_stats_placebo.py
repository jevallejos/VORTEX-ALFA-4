"""Adversarial statistical inference, 1000x stratified placebo, power, and verdict (Mod D)."""

from __future__ import annotations

import math
import random
from typing import Any

from . import CANONICAL_ARMS, FIXED_SEED, MATRIX_A_SPECS, MATRIX_B_SPECS

Z_95, Z_ALPHA_001, Z_POWER_80 = 1.959963984540054, 2.5758293035489004, 0.8416212335729143
ALL_CELLS = tuple((s[0], s[1], "hit_up") for s in MATRIX_A_SPECS) + tuple((s[0], s[1], "plus_b") for s in MATRIX_B_SPECS)
CELL_META = {cid: (hcol, upv) for cid, hcol, upv in ALL_CELLS}
FLAGSHIP_CELLS = ("run_10_20", "tp_p8")


def _finite(series: list[float]) -> list[float]:
    return [float(x) for x in series if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))]


def _q_sorted(vals: list[float], q: float) -> float:
    idx = max(0.0, min(1.0, q)) * (len(vals) - 1)
    lo = int(math.floor(idx))
    hi = min(len(vals) - 1, lo + 1)
    return vals[lo] * (1.0 - (idx - lo)) + vals[hi] * (idx - lo)


def _norm_inv(p: float) -> float:
    """Inverse standard normal CDF for p in (0.5, 1.0) via 100-step erfc bisection."""
    if abs(p - 0.995) < 1e-12: return Z_ALPHA_001
    if abs(p - 0.80) < 1e-12: return Z_POWER_80
    target, lo, hi, inv_s2 = 2.0 * (1.0 - max(0.5, min(1.0 - 1e-15, p))), 0.0, 20.0, 1.0 / math.sqrt(2.0)
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if math.erfc(mid * inv_s2) > target: lo = mid
        else: hi = mid
    return 0.5 * (lo + hi)


def wilson_ci(k: int, n: int, z: float = Z_95) -> dict[str, float]:
    """Exact Wilson score confidence interval in [0, 1] rounded to 4 decimals."""
    if n <= 0:
        return {"p": 0.0, "lo": 0.0, "hi": 0.0}
    p, z2 = max(0, min(int(k), int(n))) / n, z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    margin = (z / denom) * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)
    return {"p": round(p, 4), "lo": round(max(0.0, min(1.0, center - margin)), 4), "hi": round(max(0.0, min(1.0, center + margin)), 4)}


def newey_west_hac(series: list[float], lag: int | None = None) -> dict[str, float | int]:
    """Newey-West Bartlett HAC estimator matching Rust src/domain/stats.rs lag formula."""
    xs = _finite(series)
    n = len(xs)
    if n == 0:
        return {"n": 0, "mean": 0.0, "std": 0.0, "se": 0.0, "t_stat": 0.0, "p_two_sided": 1.0, "lag": 0}
    mu = sum(xs) / n
    diffs = [x - mu for x in xs]
    ssq = sum(d * d for d in diffs)
    std = math.sqrt(max(0.0, ssq / (n - 1))) if n > 1 else 0.0
    use_lag = (0 if n <= 1 else min(n - 1, max(0, int(math.floor(4.0 * ((n / 100.0) ** (2.0 / 9.0))))))) if lag is None else min(max(0, int(lag)), max(0, n - 1))
    gamma_0 = ssq / n
    lrv = gamma_0
    for l_idx in range(1, use_lag + 1):
        lrv += 2.0 * (1.0 - l_idx / (use_lag + 1.0)) * (sum(diffs[t] * diffs[t - l_idx] for t in range(l_idx, n)) / n)
    if lrv <= 0.0: lrv = gamma_0 if gamma_0 > 0.0 else 0.0
    se = math.sqrt(lrv / n) if lrv > 0.0 else 0.0
    t_stat = (mu / se) if se > 1e-12 else 0.0
    p_two = max(0.0, min(1.0, math.erfc(abs(t_stat) / math.sqrt(2.0))))
    return {"n": n, "mean": round(mu, 6), "std": round(std, 6), "se": round(se, 6), "t_stat": round(t_stat, 6), "p_two_sided": round(p_two, 10), "lag": use_lag}


def block_bootstrap_ci(series: list[float], block_len: int = 5, n_boot: int = 1000, seed: int = FIXED_SEED) -> dict[str, float | int]:
    """Deterministic circular block bootstrap 95% percentile CI."""
    xs = _finite(series)
    n, bl, nb = len(xs), max(1, int(block_len)), max(0, int(n_boot))
    if n == 0:
        return {"mean": 0.0, "se_boot": 0.0, "ci95_lo": 0.0, "ci95_hi": 0.0, "block_len": bl, "n_boot": nb}
    bl_eff, obs_mean = min(bl, n), sum(xs) / n
    if n == 1 or nb == 0:
        m = round(obs_mean, 6)
        return {"mean": m, "se_boot": 0.0, "ci95_lo": m, "ci95_hi": m, "block_len": bl_eff, "n_boot": nb}
    pref = [0.0] * (2 * n + 1)
    for i, val in enumerate(xs + xs):
        pref[i + 1] = pref[i] + val
    rng, (n_full, rem), means = random.Random(seed), divmod(n, bl_eff), []
    for _ in range(nb):
        tot = sum(pref[st + bl_eff] - pref[st] for st in (rng.randrange(n) for _ in range(n_full)))
        if rem:
            st = rng.randrange(n)
            tot += pref[st + rem] - pref[st]
        means.append(tot / n)
    b_mean = sum(means) / nb
    se_boot = math.sqrt(sum((m - b_mean) ** 2 for m in means) / max(nb - 1, 1))
    means.sort()
    return {
        "mean": round(obs_mean, 6), "se_boot": round(se_boot, 6),
        "ci95_lo": round(_q_sorted(means, 0.025), 6), "ci95_hi": round(_q_sorted(means, 0.975), 6),
        "block_len": bl_eff, "n_boot": nb,
    }


def permutation_placebo(
    rows: list[dict[str, Any]], trigger_mask: list[bool], delta_r: list[float],
    n_perm: int = 1000, seed: int = FIXED_SEED, strata_key: str = "symbol",
) -> dict[str, Any]:
    """Within-stratum permutation placebo conserving exact trigger counts per stratum."""
    if len(rows) != len(trigger_mask) or len(rows) != len(delta_r):
        raise ValueError("rows, trigger_mask, and delta_r must share identical length")
    n_trig, np_int = sum(1 for m in trigger_mask if m), max(1, int(n_perm))
    if n_trig == 0 or not rows:
        return {"n_triggered": 0, "n_perm": np_int, "obs_mean_bps": 0.0, "placebo_mean_bps": 0.0, "placebo_p95_bps": 0.0, "p_placebo_ge": 1.0, "p_placebo_two_sided": 1.0}
    obs_mean = sum(float(d) for m, d in zip(trigger_mask, delta_r) if m) / n_trig
    by_stratum: dict[str, tuple[list[float], int]] = {}
    for row, flag, dr in zip(rows, trigger_mask, delta_r):
        sk = str(row.get(strata_key, ""))
        vals, k_cnt = by_stratum.get(sk, ([], 0))
        vals.append(float(dr))
        by_stratum[sk] = (vals, k_cnt + (1 if flag else 0))
    strata = [(vals, k_cnt) for _, (vals, k_cnt) in sorted(by_stratum.items()) if k_cnt > 0]
    rng, perm_means = random.Random(seed), []
    for _ in range(np_int):
        tot = sum(sum(vals) if k_cnt >= len(vals) else sum(rng.sample(vals, k_cnt)) for vals, k_cnt in strata)
        perm_means.append(tot / n_trig)
    p_mean = sum(perm_means) / np_int
    n_ge = sum(1 for pm in perm_means if pm >= obs_mean - 1e-12)
    n_two = sum(1 for pm in perm_means if abs(pm - p_mean) >= abs(obs_mean - p_mean) - 1e-12)
    perm_means.sort()
    return {
        "n_triggered": n_trig, "n_perm": np_int, "obs_mean_bps": round(obs_mean, 6),
        "placebo_mean_bps": round(p_mean, 6), "placebo_p95_bps": round(_q_sorted(perm_means, 0.95), 6),
        "p_placebo_ge": round((1 + n_ge) / (np_int + 1), 6), "p_placebo_two_sided": round((1 + n_two) / (np_int + 1), 6),
    }


def holm_bonferroni(p_values: list[float]) -> list[float]:
    """Exact step-down Holm-Bonferroni adjusted p-values in original input order."""
    m = len(p_values)
    if m == 0:
        return []
    clean = [min(1.0, max(0.0, float(p))) if isinstance(p, (int, float)) and not isinstance(p, bool) and math.isfinite(float(p)) else 1.0 for p in p_values]
    adj, rmax = [0.0] * m, 0.0
    for rank, idx in enumerate(sorted(range(m), key=lambda i: (clean[i], i))):
        rmax = max(rmax, min(1.0, (m - rank) * clean[idx]))
        adj[idx] = round(rmax, 10)
    return adj


def power_n_min(
    std_bps: float, deltas_bps: tuple[float, ...] = (1.0, 2.0, 3.0),
    alpha: float = 0.01, power: float = 0.80, current_n: int = 0, uptime_h: float = 17.05,
) -> dict[str, Any]:
    """Two-sided normal sample-size power & MDE analysis for Stage-1 vs 168h horizon."""
    z_a2, z_b = _norm_inv(1.0 - alpha / 2.0), _norm_inv(power)
    z_sum = z_a2 + z_b
    s_bps = max(0.0, float(std_bps)) if math.isfinite(float(std_bps)) else 0.0
    cur_n = max(0, int(current_n))
    up_h = float(uptime_h) if (math.isfinite(float(uptime_h)) and uptime_h > 0.0) else 0.0
    rate_h = (cur_n / up_h) if (cur_n > 0 and up_h > 0.0) else 0.0
    n_168h = int(round(rate_h * 168.0))
    by_delta, flat = {}, {}
    for d in deltas_bps:
        df, tag = float(d), f"{float(d):g}"
        n_min = int(math.ceil(((z_sum * s_bps) / df) ** 2)) if (s_bps > 0.0 and df > 0.0) else 0
        est_h = round(n_min / rate_h, 2) if rate_h > 0.0 else None
        by_delta[tag] = {"delta_bps": df, "n_min": n_min, "est_hours": est_h, "achievable_168h": bool(est_h is not None and est_h <= 168.0)}
        flat[f"n_min_{tag}bps"], flat[f"hours_{tag}bps"] = n_min, est_h
    return {
        "alpha": alpha, "power": power, "z_alpha2": round(z_a2, 6), "z_beta": round(z_b, 6),
        "std_bps": round(s_bps, 4), "n": cur_n, "current_n": cur_n, "uptime_h": round(up_h, 4),
        "rate_per_h": round(rate_h, 4), "projected_n_168h": n_168h,
        "mde_current_bps": round(z_sum * s_bps / math.sqrt(cur_n), 4) if (cur_n > 0 and s_bps > 0.0) else 0.0,
        "mde_168h_bps": round(z_sum * s_bps / math.sqrt(n_168h), 4) if (n_168h > 0 and s_bps > 0.0) else 0.0,
        "by_delta_bps": by_delta, **flat,
    }


def _eval_cell_inf(
    rows: list[dict[str, Any]], cid: str, sym_med: dict[str, float], glob_med: float,
    seed: int, series_fn: Any,
) -> tuple[dict[str, Any], list[float]]:
    hcol, upv = CELL_META[cid]
    e0 = series_fn(rows, cid, sym_med, glob_med, model="E0", to_mode="measured")
    e1 = series_fn(rows, cid, sym_med, glob_med, model="E1", to_mode="measured")
    nw = newey_west_hac(e1)
    boot = block_bootstrap_ci(e1, block_len=5, n_boot=1000, seed=seed)
    entry = {
        "n": len(rows), "p_up_wilson": wilson_ci(sum(1 for r in rows if r.get(hcol) == upv), len(rows)),
        "e0_mean_bps": round(sum(e0) / len(e0), 6) if e0 else 0.0,
        "nw_e1": nw, "boot_e1": boot, "t_nw": nw["t_stat"],
        "ci95_low_bps": boot["ci95_lo"], "ci95_high_bps": boot["ci95_hi"],
    }
    return entry, e1


def _rule_robustness(rows: list[dict[str, Any]], mask: list[bool], e1: list[float]) -> tuple[float, float, float, float]:
    mid, trig = len(rows) // 2, [i for i, m in enumerate(mask) if m]
    h1 = [e1[i] for i in trig if i < mid]
    h2 = [e1[i] for i in trig if i >= mid]
    syms = sorted({str(rows[i].get("symbol", "")) for i in trig})
    loso_means = [sum(s) / len(s) for sym in syms for s in ([e1[i] for i in trig if rows[i].get("symbol") != sym],) if s] if len(syms) >= 2 else []
    ex_s1 = [e1[i] for i in trig if not rows[i].get("is_sub1s", False)]
    return (
        round(sum(h1) / len(h1), 6) if h1 else 0.0,
        round(sum(h2) / len(h2), 6) if h2 else 0.0,
        round(min(loso_means), 6) if loso_means else 0.0,
        round(sum(ex_s1) / len(ex_s1), 6) if ex_s1 else 0.0,
    )


def _build_verdict(
    uncond: dict[str, dict[str, Any]], cond: dict[str, dict[str, dict[str, Any]]],
    prereg: list[str], p_r1020: dict[str, Any], n_dedup: int, uptime_h: float, n_rules: int,
) -> dict[str, Any]:
    r1020, tp8 = uncond["run_10_20"], uncond["tp_p8"]
    r1020_hi = float(r1020["nw_e1"]["mean"]) + Z_95 * float(r1020["nw_e1"]["se"])
    tp8_hi = float(tp8["nw_e1"]["mean"]) + Z_95 * float(tp8["nw_e1"]["se"])
    all_u_le0 = all(float(c["nw_e1"]["mean"]) <= 0.0 for c in uncond.values())
    best_u_hi = max((float(c["boot_e1"]["ci95_hi"]) for c in uncond.values()), default=0.0)
    all_c = [it for cmap in cond.values() for it in cmap.values()]
    all_c_fail = all((it["obs_e1_bps"] <= 0.0) or (it["p_holm_placebo"] >= 0.05) or (it["h1_e1_bps"] <= 0.0) or (it["h2_e1_bps"] <= 0.0) for it in all_c)
    any_c_pos = any(it["obs_e1_bps"] > 0.0 and it["h1_e1_bps"] > 0.0 and it["h2_e1_bps"] > 0.0 and it["placebo_1000x"]["p_placebo_ge"] < 0.05 for it in all_c)
    core_neg = (float(r1020["nw_e1"]["mean"]) < 0.0 and r1020_hi < 0.0) or (float(tp8["nw_e1"]["mean"]) < 0.0 and tp8_hi < 0.0)
    uncond_v = "FALSADO_CONFIRMA_F07" if (all_u_le0 and core_neg) else (
        "UNCONDITIONAL_POSITIVE_EXPLORATORY"
        if any(float(c["nw_e1"]["mean"]) > 0.0 and float(c["boot_e1"]["ci95_lo"]) > 0.0 and float(c["p_holm_e1"]) < 0.05 for c in uncond.values())
        else "INCONCLUSIVE_UNDERPOWERED"
    )
    cond_v = "EXPLORATORY_PROMISING_PREREG_AT_168H" if prereg else (
        "CONDITIONAL_POSITIVE_UNDERPOWERED" if any_c_pos else ("NO_CONDITIONAL_EDGE_CONFIRMS_F07" if all_c_fail else "INCONCLUSIVE_UNDERPOWERED")
    )
    code = "EXPLORATORY_PROMISING_PREREG_AT_168H" if prereg else (
        "FALSADO_CONFIRMA_F07" if (all_u_le0 and (best_u_hi <= 0.0 or all_c_fail) and core_neg) else "INCONCLUSIVE_UNDERPOWERED"
    )
    f07_tag = "F07_CONFIRMED_UNCONDITIONAL" if uncond_v == "FALSADO_CONFIRMA_F07" else "F07_NOT_REFUTED_AT_STAGE1"
    return {
        "code": code, "unconditional_verdict": uncond_v, "conditional_verdict": cond_v,
        "prereg_candidates": prereg,
        "scar_lock_f07_contrast": (
            f"{f07_tag}: run_10_20 E1={r1020['nw_e1']['mean']:+.3f}bps (t={r1020['nw_e1']['t_stat']:+.2f}, "
            f"CI95=[{r1020['boot_e1']['ci95_lo']:+.3f},{r1020['boot_e1']['ci95_hi']:+.3f}]); "
            f"tp_p8 E1={tp8['nw_e1']['mean']:+.3f}bps (t={tp8['nw_e1']['t_stat']:+.2f}, "
            f"CI95=[{tp8['boot_e1']['ci95_lo']:+.3f},{tp8['boot_e1']['ci95_hi']:+.3f}])."
        ),
        "stage_restriction": "STAGE1_DEV_DIAGNOSTIC_NO_PROD_PROMOTION_UNDER_168H",
        "rationale": (
            f"N_dedup={n_dedup} over {uptime_h:.2f}h; unconditional={uncond_v}, conditional={cond_v}, "
            f"prereg_pass={len(prereg)}/{n_rules}; MDE(run_10_20)={p_r1020['mde_current_bps']:.2f}bps now vs {p_r1020['mde_168h_bps']:.2f}bps at 168h."
        ),
    }


def run_mod_d(dataset: dict[str, Any], mod_a: dict[str, Any], mod_b: dict[str, Any]) -> dict[str, Any]:
    """Run adversarial inference, 1000x stratified placebo, power analysis, and cold Stage-1 verdict."""
    from .mod_a_unconditional_bbo import cell_delta_r_series  # noqa: PLC0415
    from .mod_b_conditional_regimes import CANDIDATE_RULES, get_rule_mask  # noqa: PLC0415

    dedup = dataset["dedup_physical"]
    sym_med = dataset.get("symbol_median_stop10_spread", {})
    glob_med = float(dataset.get("global_median_stop10_spread", 0.0))
    uptime_h = float(dataset.get("meta", {}).get("uptime_h") or 17.05)

    uncond: dict[str, dict[str, Any]] = {}
    dedup_e1: dict[str, list[float]] = {}
    for idx, (cid, _, _) in enumerate(ALL_CELLS):
        uncond[cid], dedup_e1[cid] = _eval_cell_inf(dedup, cid, sym_med, glob_med, FIXED_SEED + idx, cell_delta_r_series)
    cids = [c[0] for c in ALL_CELLS]
    for cid, ph in zip(cids, holm_bonferroni([float(uncond[c]["nw_e1"]["p_two_sided"]) for c in cids])):
        uncond[cid]["p_holm_e1"] = ph

    fam_inf, fam_pwr = {}, {}
    for a_i, arm in enumerate(CANONICAL_ARMS):
        f_rows = dataset.get("family_canonical", {}).get(arm, [])
        fam_inf[arm] = {}
        for c_i, cid in enumerate(FLAGSHIP_CELLS):
            entry, _ = _eval_cell_inf(f_rows, cid, sym_med, glob_med, FIXED_SEED + 100 + 10 * a_i + c_i, cell_delta_r_series)
            fam_inf[arm][cid] = entry
            if cid == "run_10_20":
                fam_pwr[arm] = power_n_min(float(entry["nw_e1"]["std"]), current_n=len(f_rows), uptime_h=uptime_h)

    rule_ids = [r[0] for r in CANDIDATE_RULES]
    cond: dict[str, dict[str, dict[str, Any]]] = {cid: {} for cid in FLAGSHIP_CELLS}
    flat_keys, raw_nw_p, raw_pl_p = [], [], []
    for c_i, cid in enumerate(FLAGSHIP_CELLS):
        e1 = dedup_e1[cid]
        for r_i, rid in enumerate(rule_ids):
            mask = get_rule_mask(dedup, rid)
            trig_e1 = [d for m, d in zip(mask, e1) if m]
            n_tr, seed_r = len(trig_e1), FIXED_SEED + 1000 + 100 * c_i + r_i
            nw_r = newey_west_hac(trig_e1)
            boot_r = block_bootstrap_ci(trig_e1, block_len=5, n_boot=1000, seed=seed_r)
            plac_r = permutation_placebo(dedup, mask, e1, n_perm=1000, seed=seed_r, strata_key="symbol")
            h1_m, h2_m, loso_m, ex1_m = _rule_robustness(dedup, mask, e1)
            cond[cid][rid] = {
                "rule_id": rid, "n_triggered": n_tr,
                "coverage_pct": round(100.0 * n_tr / len(dedup), 2) if dedup else 0.0,
                "obs_e1_bps": round(sum(trig_e1) / n_tr, 6) if n_tr else 0.0,
                "nw": nw_r, "boot": boot_r, "placebo_1000x": plac_r,
                "h1_e1_bps": h1_m, "h2_e1_bps": h2_m, "loso_min_e1_bps": loso_m, "ex_sub1s_e1_bps": ex1_m,
                "p_holm_nw": 1.0, "p_holm_placebo": 1.0, "passes_stage1_prereg": False,
                "t_nw": nw_r["t_stat"], "p_placebo": plac_r["p_placebo_ge"], "p_holm": 1.0, "passed": False,
            }
            flat_keys.append((cid, rid))
            raw_nw_p.append(float(nw_r["p_two_sided"]))
            raw_pl_p.append(float(plac_r["p_placebo_ge"]))
    prereg: list[str] = []
    for (cid, rid), p_nw, p_pl in zip(flat_keys, holm_bonferroni(raw_nw_p), holm_bonferroni(raw_pl_p)):
        it = cond[cid][rid]
        it["p_holm_nw"], it["p_holm_placebo"], it["p_holm"] = p_nw, p_pl, p_pl
        passed = (
            it["n_triggered"] >= 20 and it["obs_e1_bps"] > 0.0 and it["boot"]["ci95_lo"] > 0.0
            and p_pl < 0.05 and it["h1_e1_bps"] > 0.0 and it["h2_e1_bps"] > 0.0
            and it["loso_min_e1_bps"] > 0.0 and it["ex_sub1s_e1_bps"] > 0.0
        )
        it["passes_stage1_prereg"], it["passed"] = passed, passed
        if passed and rid not in prereg:
            prereg.append(rid)

    p_r1020 = power_n_min(float(uncond["run_10_20"]["nw_e1"]["std"]), current_n=len(dedup), uptime_h=uptime_h)
    p_tp8 = power_n_min(float(uncond["tp_p8"]["nw_e1"]["std"]), current_n=len(dedup), uptime_h=uptime_h)
    pwr = {"dedup_run_10_20_e1": p_r1020, "dedup_tp_p8_e1": p_tp8, "DEDUP_PHYSICAL": p_r1020, **fam_pwr, "by_family_run_10_20_e1": fam_pwr}
    verdict = _build_verdict(uncond, cond, prereg, p_r1020, len(dedup), uptime_h, len(rule_ids))
    return {"unconditional_inference": uncond, "family_inference": fam_inf, "conditional_rules_inference": cond, "power_analysis": pwr, "verdict": verdict}
