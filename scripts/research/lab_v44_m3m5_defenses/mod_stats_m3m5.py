"""VORTEX-ALFA-4.4 — HAC (NW-6/12/Andrews), Block Bootstrap, Placebo & Stage-1 Gate."""
from __future__ import annotations

import bisect
import itertools
import math
import random
from typing import Any

from . import (
    BOOTSTRAP_BLOCK_H, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED, E8, M_CUM_ADJ, M_CUM_LIVE,
    PLACEBO_DRAWS, PLACEBO_SEED, PROMOTION_FORBIDDEN_LT_432H, REGIME_SPLIT_PULSE,
    T_CRIT_344, T_CRIT_ADJ_347, sanitize_json, usd_e8,
)

BD_EVAL_RULES: tuple[str, ...] = (
    "BASE_FLAT_4BP", "BD1_FUNDING_COMP", "BD2_TWO_STEP_ASYM",
    "BD3_NEARMISS_TIEBREAK", "BD_COMBO_123", "CTRL_SCAR_MINUS2BP",
)
BD_EVAL_VIEWS: tuple[str, ...] = (
    "M3_ALL", "M5_ALL", "M3M5_ALL", "M3_REF", "M3_V2",
    "M5_REF", "M5_V2", "dedup_m3", "dedup_m5", "dedup_physical",
)
PRUNE_SPECS: tuple[tuple[str, str, str, str], ...] = (
    ("L2A_OFF_vs_ON_E1", "l2a_off_vs_on", "hourly_e1_e8", "by_symbol_e1_e8"),
    ("L2A_OFF_vs_ON_E2", "l2a_off_vs_on", "hourly_e2_e8", "by_symbol_e2_e8"),
    ("L2B_OFF_vs_ON_E1", "l2b_off_vs_on", "hourly_e1_e8", "by_symbol_e1_e8"),
    ("L2B_OFF_vs_ON_E2", "l2b_off_vs_on", "hourly_e2_e8", "by_symbol_e2_e8"),
)
PRUNE_SCOPES: tuple[str, ...] = ("M3_ALL", "M5_ALL", "M3M5_ALL")


def _r(val: float, digits: int = 4) -> float:
    return round(float(val), digits) if math.isfinite(float(val)) else 0.0


def _sign_f(val: float, eps: float = 1e-12) -> int:
    return 1 if val > eps else (-1 if val < -eps else 0)


def _finite_floats(xs: list[float]) -> list[float]:
    return [float(x) for x in xs if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))]


def _quantile_sorted(sv: list[float], q: float) -> float:
    m = len(sv)
    if m <= 1:
        return sv[0] if m == 1 else 0.0
    pos = max(0.0, min(float(m - 1), float(q) * (m - 1)))
    lo = int(math.floor(pos))
    return sv[lo] + (pos - lo) * (sv[min(m - 1, lo + 1)] - sv[lo])


def _resolve_split_hour(pulse_seqs: list[int], n_hours: int, regime_split_pulse: int) -> int:
    if n_hours <= 1:
        return n_hours
    if not pulse_seqs:
        return max(1, min(n_hours - 1, int(round(int(regime_split_pulse) / 60.0))))
    pidx = bisect.bisect_left(pulse_seqs, int(regime_split_pulse))
    if pidx <= 0:
        h = 1
    elif pidx >= len(pulse_seqs):
        h = n_hours - 1
    elif len(pulse_seqs) >= n_hours * 60:
        h = int(round(pidx / 60.0))
    else:
        h = int(round(pidx * n_hours / len(pulse_seqs)))
    return max(1, min(n_hours - 1, h))


def newey_west_hac(xs: list[float], lag: int | None = None, auto_andrews: bool = False) -> dict[str, Any]:
    """Exact Bartlett-kernel Newey-West HAC with fixed lag or Andrews (1991) automatic lag."""
    vals = _finite_floats(xs)
    n = len(vals)
    if n == 0:
        return {
            "n": 0, "lag": 0, "rho1_hat": 0.0, "mean": 0.0, "sum": 0.0, "se_hac": 0.0,
            "t_stat": 0.0, "p_two_sided": 1.0, "passes_t_crit_344": False, "passes_t_crit_adj_347": False,
        }
    total = sum(vals)
    mu = total / n
    resid = [x - mu for x in vals]
    denom = sum(resid[t - 1] * resid[t - 1] for t in range(1, n)) if n >= 2 else 0.0
    rho1 = max(-0.97, min(0.97, sum(resid[t] * resid[t - 1] for t in range(1, n)) / denom)) if denom > 1e-18 else 0.0
    if auto_andrews or lag is None:
        alpha1 = (4.0 * rho1 * rho1) / (((1.0 - rho1) ** 2) * ((1.0 + rho1) ** 2))
        eff_lag = min(n - 1, max(0, int(math.floor(1.1447 * ((alpha1 * n) ** (1.0 / 3.0))))))
    else:
        eff_lag = max(0, min(int(lag), n - 1))
    lrv = sum(v * v for v in resid) / n
    for k in range(1, eff_lag + 1):
        lrv += 2.0 * (1.0 - k / (eff_lag + 1.0)) * (sum(resid[t] * resid[t - k] for t in range(k, n)) / n)
    se_hac = math.sqrt(max(lrv, 0.0)) / math.sqrt(n)
    t_stat = (mu / se_hac) if se_hac > 1e-15 else 0.0
    return {
        "n": n, "lag": eff_lag, "rho1_hat": _r(rho1, 6), "mean": _r(mu, 6), "sum": _r(total, 4),
        "se_hac": _r(se_hac, 6), "t_stat": _r(t_stat, 4), "p_two_sided": _r(math.erfc(abs(t_stat) / math.sqrt(2.0)), 6),
        "passes_t_crit_344": bool(abs(t_stat) >= T_CRIT_344),
        "passes_t_crit_adj_347": bool(abs(t_stat) >= T_CRIT_ADJ_347),
    }


def circular_block_bootstrap(
    xs: list[float], block_len: int = BOOTSTRAP_BLOCK_H,
    n_draws: int = BOOTSTRAP_DRAWS, seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Deterministic Circular Moving-Block Bootstrap over sum of hourly deltas."""
    vals = _finite_floats(xs)
    n, nd, b_req = len(vals), max(0, int(n_draws)), max(1, int(block_len))
    obs = sum(vals)
    if n == 0 or nd == 0:
        return {
            "observed": _r(obs, 4), "boot_mean": 0.0, "boot_se": 0.0, "ci95_lo": 0.0, "ci95_hi": 0.0,
            "p_gt_zero": 0.0, "ci95_excludes_zero": False, "block_len": b_req, "n_draws": nd, "seed": int(seed),
        }
    b = min(b_req, n)
    pref = list(itertools.accumulate(vals + vals[:b], initial=0.0))
    n_full, rem = divmod(n, b)
    rr = random.Random(int(seed)).randrange
    boots: list[float] = []
    for _ in range(nd):
        tot = 0.0
        for _ in range(n_full):
            s = rr(n); tot += pref[s + b] - pref[s]
        if rem > 0:
            s = rr(n); tot += pref[s + rem] - pref[s]
        boots.append(tot)
    bmean = sum(boots) / nd
    bse = math.sqrt(sum((v - bmean) ** 2 for v in boots) / (nd - 1)) if nd > 1 else 0.0
    sv = sorted(boots)
    p2_5, p97_5 = _quantile_sorted(sv, 0.025), _quantile_sorted(sv, 0.975)
    return {
        "observed": _r(obs, 4), "boot_mean": _r(bmean, 4), "boot_se": _r(bse, 4),
        "ci95_lo": _r(p2_5, 4), "ci95_hi": _r(p97_5, 4),
        "p_gt_zero": _r(sum(1 for v in sv if v > 0.0) / nd, 6),
        "ci95_excludes_zero": bool(p2_5 > 1e-12 or p97_5 < -1e-12),
        "block_len": b, "n_draws": nd, "seed": int(seed),
    }


def placebo_bd3_test(
    eligible_deltas_e8: list[int], treated_cnt: int, obs_delta_e8: int,
    n_draws: int = PLACEBO_DRAWS, seed: int = PLACEBO_SEED,
) -> dict[str, Any]:
    """Deterministic random-subset placebo test for BD-3 near-miss tie-breaker."""
    pool = [int(x) for x in eligible_deltas_e8]
    k, obs, nd = int(treated_cnt), int(obs_delta_e8), max(0, int(n_draws))
    if k <= 0 or len(pool) < k or nd <= 0:
        return {
            "p_placebo": 1.0, "beats_random_p05": False, "null_mean_usd": 0.0, "null_p95_usd": 0.0,
            "eligible_cnt": len(pool), "treated_cnt": k, "obs_delta_usd": usd_e8(obs),
        }
    rng = random.Random(int(seed))
    sims = [sum(rng.sample(pool, k)) for _ in range(nd)]
    p_val = (1.0 + sum(1 for s in sims if s >= obs)) / (nd + 1.0)
    sv_usd = [float(s) / E8 for s in sorted(sims)]
    return {
        "p_placebo": _r(p_val, 6), "beats_random_p05": bool(p_val < 0.05 and obs > 0),
        "null_mean_usd": _r((sum(sims) / nd) / E8, 4), "null_p95_usd": _r(_quantile_sorted(sv_usd, 0.95), 4),
        "eligible_cnt": len(pool), "treated_cnt": k, "obs_delta_usd": usd_e8(obs),
    }


def _compute_loso(sym_delta_e8: dict[str, int]) -> dict[str, Any]:
    if not sym_delta_e8:
        return {"worst_symbol": "", "worst_delta_usd": 0.0, "max_influence_symbol": "", "max_influence_usd": 0.0, "loso_flips_sign": False}
    items = [(str(s), int(v)) for s, v in sorted(sym_delta_e8.items())]
    tot = sum(v for _, v in items)
    sgn = 1 if tot >= 0 else -1
    worst_sym, worst_loo = min(((s, tot - v) for s, v in items), key=lambda it: (sgn * it[1], it[0]))
    inf_sym, inf_abs = min(((s, abs(v)) for s, v in items), key=lambda it: (-it[1], it[0]))
    flips = any((tot - v) <= 0 for _, v in items) if tot > 0 else (any((tot - v) >= 0 for _, v in items) if tot < 0 else False)
    return {
        "worst_symbol": worst_sym, "worst_delta_usd": usd_e8(worst_loo),
        "max_influence_symbol": inf_sym, "max_influence_usd": usd_e8(inf_abs), "loso_flips_sign": bool(flips),
    }


def _eval_hourly_core(xs_usd: list[float], split_hour: int, sym_delta_e8: dict[str, int]) -> dict[str, Any]:
    n = len(xs_usd)
    nw6, nw12, nwa = newey_west_hac(xs_usd, lag=6), newey_west_hac(xs_usd, lag=12), newey_west_hac(xs_usd, auto_andrews=True)
    boot = circular_block_bootstrap(xs_usd, BOOTSTRAP_BLOCK_H, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED)
    mid, sp = n // 2, max(0, min(n, int(split_hour)))
    h1_r, h2_r, ra_r, rb_r = sum(xs_usd[:mid]), sum(xs_usd[mid:]), sum(xs_usd[:sp]), sum(xs_usd[sp:])
    return {
        "t_nw6": nw6["t_stat"], "p_nw6": nw6["p_two_sided"], "t_nw12": nw12["t_stat"], "p_nw12": nw12["p_two_sided"],
        "t_andrews": nwa["t_stat"], "lag_andrews": nwa["lag"], "p_andrews": nwa["p_two_sided"],
        "passes_t_crit_344": bool(nw6["passes_t_crit_344"] or nw12["passes_t_crit_344"] or nwa["passes_t_crit_344"]),
        "passes_t_crit_adj_347": bool(nw6["passes_t_crit_adj_347"] or nw12["passes_t_crit_adj_347"] or nwa["passes_t_crit_adj_347"]),
        "boot": boot, "h1_usd": _r(h1_r, 4), "h2_usd": _r(h2_r, 4), "h1_h2_same_sign": bool(_sign_f(h1_r) == _sign_f(h2_r)),
        "reg_a_usd": _r(ra_r, 4), "reg_b_usd": _r(rb_r, 4), "reg_ab_same_sign": bool(_sign_f(ra_r) == _sign_f(rb_r)),
        "loso": _compute_loso(sym_delta_e8),
    }


def _stage1_bd_gate(
    rule: str, delta_base: float, delta_pess: float, d_manski_pess: float,
    illusion: bool, core: dict[str, Any], placebo: dict[str, Any] | None,
) -> tuple[str, list[str]]:
    if rule == "CTRL_SCAR_MINUS2BP":
        return ("SCAR_LOCK_NEGATIVE_CONTROL_REPRODUCED", []) if delta_base < 0.0 else ("SANITY_CHECK_FAILED", ["scar_lock_delta_base_nonnegative"])
    if illusion:
        return "FAIL_MAKER_QUEUE_ILLUSION", ["maker_queue_illusion_opt_gt0_base_or_pess_le0"]
    reasons: list[str] = []
    if not (delta_base > 0.0): reasons.append("delta_base_usd_le_0")
    if not (delta_pess >= 0.0): reasons.append("delta_pess_usd_lt_0")
    if not (d_manski_pess >= 0.0): reasons.append("delta_manski_pess_usd_lt_0")
    if not (core["h1_h2_same_sign"] and core["h1_usd"] >= 0.0 and core["h2_usd"] >= 0.0): reasons.append("h1_h2_sign_or_nonneg_failed")
    if core["loso"]["loso_flips_sign"]: reasons.append("loso_flips_sign")
    if rule == "BD3_NEARMISS_TIEBREAK" and not bool(placebo and placebo.get("beats_random_p05")): reasons.append("bd3_placebo_failed_p05")
    return ("SHORTLIST_FOR_432H_BLIND_OOS", []) if not reasons else ("REJECT_OR_NEUTRAL_NO_PROMOTION", reasons)


def run_stats_m3m5(
    ledger: dict[str, Any], bd_out: dict[str, Any], prune_iso_out: dict[str, Any],
    regime_split_pulse: int = REGIME_SPLIT_PULSE,
) -> dict[str, Any]:
    """Run HAC (NW-6/12/Andrews), 1,000x Block Bootstrap, 500x Placebo & Stage-1 Approval Gate."""
    bd_mem = bd_out.get("_in_memory") or {}
    n_hours = max(1, int(bd_mem.get("n_hours") or 1))
    pulse_seqs = list((ledger.get("market_1m") or {}).get("pulse_seqs") or ())
    split_hour = _resolve_split_hour(pulse_seqs, n_hours, int(regime_split_pulse))
    grid, tier_diag = bd_out.get("grid") or {}, bd_out.get("tier_diagnostics") or {}
    h_mem, s_mem, p_pools = bd_mem.get("hourly_delta_e8") or {}, bd_mem.get("symbol_delta_e8") or {}, bd_mem.get("bd3_placebo_pools") or {}

    bd_candidates: dict[str, dict[str, Any]] = {}
    any_344 = any_347 = False
    max_t6, max_t6_lbl, max_t12, max_ta = 0.0, "", 0.0, 0.0

    def _track_t(lbl: str, cell: dict[str, Any]) -> None:
        nonlocal any_344, any_347, max_t6, max_t6_lbl, max_t12, max_ta
        any_344 = any_344 or bool(cell["passes_t_crit_344"])
        any_347 = any_347 or bool(cell["passes_t_crit_adj_347"])
        a6, a12, aa = abs(float(cell["t_nw6"])), abs(float(cell["t_nw12"])), abs(float(cell["t_andrews"]))
        if a6 > max_t6:
            max_t6, max_t6_lbl = a6, lbl
        max_t12, max_ta = max(max_t12, a12), max(max_ta, aa)

    for rule in BD_EVAL_RULES:
        bd_candidates[rule] = {}
        r_grid, r_td = grid.get(rule) or {}, tier_diag.get(rule) or {}
        r_h, r_s = (h_mem.get(rule) or {}).get("FILL_BASE") or {}, (s_mem.get(rule) or {}).get("FILL_BASE") or {}
        for view in BD_EVAL_VIEWS:
            co = (r_grid.get("FILL_OPT") or {}).get(view) or {}
            cb = (r_grid.get("FILL_BASE") or {}).get(view) or {}
            cp = (r_grid.get("FILL_PESS") or {}).get(view) or {}
            td = r_td.get(view) or {}
            d_opt, d_base, d_pess = float(co.get("delta_vs_base_usd", 0.0)), float(cb.get("delta_vs_base_usd", 0.0)), float(cp.get("delta_vs_base_usd", 0.0))
            d_f4, d_mp, d_mo = float(cb.get("delta_vs_flat4_usd", 0.0)), float(cb.get("delta_manski_pess_usd", 0.0)), float(cb.get("delta_manski_opt_usd", 0.0))
            illusion = bool(td["maker_queue_illusion"]) if "maker_queue_illusion" in td else bool(d_opt > 0.0 and (d_base <= 0.0 or d_pess <= 0.0))
            xs_usd = [int(v) / E8 for v in (r_h.get(view) or [0] * n_hours)]
            core = _eval_hourly_core(xs_usd, split_hour, r_s.get(view) or {})
            placebo, pool = None, p_pools.get(view) or {}
            if rule == "BD3_NEARMISS_TIEBREAK":
                placebo = placebo_bd3_test(pool.get("eligible_deltas_e8") or [], int(pool.get("treated_cnt") or 0), int(pool.get("obs_delta_e8") or 0))
            elif rule == "BD_COMBO_123":
                b3_cnt = int(cb.get("bd3_triggered_cnt") or 0)
                placebo = (
                    {**placebo_bd3_test(pool.get("eligible_deltas_e8") or [], b3_cnt, int(pool.get("obs_delta_e8") or 0)), "note": "bd3_component_in_combo"}
                    if b3_cnt > 0 else {
                        "p_placebo": 1.0, "beats_random_p05": False, "null_mean_usd": 0.0, "null_p95_usd": 0.0,
                        "eligible_cnt": len(pool.get("eligible_deltas_e8") or ()), "treated_cnt": 0, "obs_delta_usd": 0.0, "note": "bd3_triggered_cnt == 0",
                    }
                )
            verdict, reasons = _stage1_bd_gate(rule, d_base, d_pess, d_mp, illusion, core, placebo)
            cell = {
                "delta_opt_usd": _r(d_opt, 4), "delta_base_usd": _r(d_base, 4), "delta_pess_usd": _r(d_pess, 4),
                "delta_vs_flat4_base_usd": _r(d_f4, 4), "delta_manski_pess_usd": _r(d_mp, 4), "delta_manski_opt_usd": _r(d_mo, 4),
                "new_zombies_created_cnt": int(cb.get("new_zombies_created_cnt") or 0),
                "rescued_zombies_cnt": int(cb.get("rescued_zombies_cnt") or 0),
                "maker_queue_illusion": illusion, **core, "placebo": placebo, "stage1_verdict": verdict, "gate_reasons": reasons,
            }
            bd_candidates[rule][view] = cell
            if rule != "CTRL_SCAR_MINUS2BP":
                _track_t(f"{rule}|{view}", cell)

    n_eff_liq = int((prune_iso_out.get("isolated_liquidation_real_115h") or {}).get("n_eff_liq") or 0)
    prune_mem, prune_candidates = prune_iso_out.get("_in_memory") or {}, {}
    for pname, bucket_k, h_k, s_k in PRUNE_SPECS:
        prune_candidates[pname] = {}
        b_map = prune_mem.get(bucket_k) or {}
        for scope in PRUNE_SCOPES:
            sc = b_map.get(scope) or {}
            dense = [0] * n_hours
            for h_idx, val in (sc.get(h_k) or {}).items():
                dense[min(n_hours - 1, max(0, int(h_idx)))] += int(val)
            xs_usd = [v / E8 for v in dense]
            core, d_usd = _eval_hourly_core(xs_usd, split_hour, sc.get(s_k) or {}), _r(sum(xs_usd), 4)
            if n_eff_liq < 5:
                pv, pr = "UNDERPOWERED_N_EFF_LIQ_LT_5_NO_PROMOTION", [f"n_eff_liq={n_eff_liq}_lt_5"]
            else:
                pr = [r for ok, r in (
                    (d_usd > 0.0, "delta_usd_le_0"),
                    (core["h1_h2_same_sign"] and core["h1_usd"] >= 0.0 and core["h2_usd"] >= 0.0, "h1_h2_sign_or_nonneg_failed"),
                    (not core["loso"]["loso_flips_sign"], "loso_flips_sign"),
                ) if not ok]
                pv = "SHORTLIST_FOR_432H_BLIND_OOS" if not pr else "REJECT_OR_NEUTRAL_NO_PROMOTION"
            p_cell = {"delta_usd": d_usd, "n_eff_liq": n_eff_liq, "sign_convention": "OFF_minus_ON", **core, "stage1_verdict": pv, "gate_reasons": pr}
            prune_candidates[pname][scope] = p_cell
            _track_t(f"{pname}|{scope}", p_cell)

    cand_rules = [r for r in BD_EVAL_RULES if r != "CTRL_SCAR_MINUS2BP"]
    shortlisted = [
        r for r in cand_rules
        if bd_candidates[r]["M3M5_ALL"]["stage1_verdict"] == "SHORTLIST_FOR_432H_BLIND_OOS"
        and bd_candidates[r]["dedup_physical"]["stage1_verdict"] == "SHORTLIST_FOR_432H_BLIND_OOS"
    ]
    scar_ok = (
        bd_candidates["CTRL_SCAR_MINUS2BP"]["M3M5_ALL"]["stage1_verdict"] == "SCAR_LOCK_NEGATIVE_CONTROL_REPRODUCED"
        and bd_candidates["CTRL_SCAR_MINUS2BP"]["dedup_physical"]["stage1_verdict"] == "SCAR_LOCK_NEGATIVE_CONTROL_REPRODUCED"
    )
    return sanitize_json({
        "meta": {
            "epistemic_tag": "[INFERENCE]", "n_hours": n_hours, "regime_split_pulse": int(regime_split_pulse), "split_hour": split_hour,
            "m_cum_live": M_CUM_LIVE, "t_crit_344": T_CRIT_344, "m_cum_adj": M_CUM_ADJ, "t_crit_adj_347": T_CRIT_ADJ_347,
            "bootstrap_draws": BOOTSTRAP_DRAWS, "bootstrap_block_h": BOOTSTRAP_BLOCK_H, "bootstrap_seed": BOOTSTRAP_SEED,
            "placebo_draws": PLACEBO_DRAWS, "placebo_seed": PLACEBO_SEED, "n_eff_liq": n_eff_liq,
            "promotion_forbidden_lt_432h": PROMOTION_FORBIDDEN_LT_432H,
        },
        "bd_candidates": bd_candidates,
        "prune_candidates": prune_candidates,
        "summary": {
            "any_passes_t_crit_344": any_344, "any_passes_t_crit_adj_347": any_347,
            "max_abs_t_nw6": _r(max_t6, 4), "max_abs_t_nw6_label": max_t6_lbl,
            "max_abs_t_nw12": _r(max_t12, 4), "max_abs_t_andrews": _r(max_ta, 4),
            "shortlisted_for_432h": shortlisted, "rejected_or_neutral": [r for r in cand_rules if r not in shortlisted],
            "scar_lock_verified": scar_ok, "promotion_forbidden_lt_432h": PROMOTION_FORBIDDEN_LT_432H,
        },
    })


__all__ = ["circular_block_bootstrap", "newey_west_hac", "placebo_bd3_test", "run_stats_m3m5"]
