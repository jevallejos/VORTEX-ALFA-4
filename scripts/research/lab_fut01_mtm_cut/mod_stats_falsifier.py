"""Statistical falsifier, placebo 500x, and preregistered gates G1..G7 for LAB-FUT-01."""
from __future__ import annotations

import hashlib
import json
import math
import random
from typing import Any

from . import (
    ALL_POLICIES, BANDS_BPS, K_FUT01, L5_REGIMES, M_CUM_AFTER, M_CUM_BEFORE,
    M_CUM_V5, PLACEBO_RUNS, PLACEBO_SEED, PRE_V5_MAX_PULSE, SCALE, SURGICAL_POLICIES, THIN_5,
)
from .loader_fut01 import PortfolioData
from .mod_surgical_engine import CutPosDetail, SimResult, simulate_portfolio

PRIMARY_CORPUS: str = "V5_62H_EXP05"
CTRL_CORPORA: tuple[str, ...] = ("V5_62H_CTRL", "V421_134H_F3", "V421_134H_F3_PRE_V5", "V41_EOF_42H")
EX_EDEN: frozenset[str] = frozenset({"EDENUSDT"})
EX_STRK: frozenset[str] = frozenset({"STRKUSDT"})


def t_crit_holm(m: int, alpha: float = 0.01) -> float:
    """Two-sided normal critical z via 100-step bisection solving erfc(z/sqrt(2)) == alpha/m."""
    target = alpha / max(m, 1)
    if target >= 1.0:
        return 0.0
    lo, hi, inv_sqrt2 = 0.0, 20.0, 1.0 / math.sqrt(2.0)
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if math.erfc(mid * inv_sqrt2) > target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def compute_param_sha256(policy: str, band_bps: int) -> str:
    """Canonical JSON SHA-256 of frozen (policy, band_bps) parameters."""
    canon = json.dumps({"band_bps": int(band_bps), "policy": policy, "lab": "LAB-FUT-01"}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def count_non_finite(obj: Any) -> int:
    """Recursively count float values where not math.isfinite(x)."""
    if isinstance(obj, float):
        return 0 if math.isfinite(obj) else 1
    if isinstance(obj, dict):
        return sum(count_non_finite(k) + count_non_finite(v) for k, v in obj.items())
    if isinstance(obj, (list, tuple, set, frozenset)):
        return sum(count_non_finite(v) for v in obj)
    return 0


def _corpus_max_dd_pct(sims: list[SimResult]) -> float:
    """Aggregate equity_curve_e8 across portfolios and compute peak-to-trough MaxDD%."""
    curves = [s.equity_curve_e8 for s in sims if s.equity_curve_e8]
    if not curves:
        return 0.0
    max_len = max(len(c) for c in curves)
    equal_len = all(len(c) == max_len for c in curves)
    peak, max_dd = 0, 0.0
    for idx in range(max_len):
        eq = sum(c[idx] for c in curves) if equal_len else sum(c[idx] if idx < len(c) else c[-1] for c in curves)
        if idx == 0 or eq > peak:
            peak = eq
        if peak > 0:
            dd = 100.0 * (peak - eq) / peak
            if dd > max_dd:
                max_dd = dd
    return max_dd


def _run_arm(
    pfs: list[PortfolioData], policy: str, band_bps: int, regime: str = "L5_Base",
    cooldown: str = "KEEP_30M", ex_sub1s: bool = False,
    pulse_window: tuple[int | None, int | None] | None = None,
    excluded_symbols: frozenset[str] | None = None, collect_placebo: bool = False,
) -> list[SimResult]:
    """Run simulate_portfolio across every portfolio in a corpus."""
    return [simulate_portfolio(pf, policy, band_bps, regime, cooldown, ex_sub1s, pulse_window, excluded_symbols, collect_placebo) for pf in pfs]


def _ctrl_ref(sims: list[SimResult]) -> tuple[int, int, float, int]:
    """Extract (end_rnet_e8, n_liqs, max_dd_pct, ctrl_tp_cnt) from CTRL_HOLD sims."""
    return (sum(s.end_realized_net_e8 for s in sims), sum(s.n_liqs for s in sims), _corpus_max_dd_pct(sims), sum(s.ctrl_tp_cnt for s in sims))


def _summarize_sims(sims: list[SimResult], ctrl_ref: tuple[int, int, float, int]) -> dict[str, Any]:
    """Aggregate corpus-level counterfactual metrics vs matching CTRL_HOLD."""
    ctrl_rnet_e8, ctrl_liqs, ctrl_dd_pct, ctrl_tp_cnt = ctrl_ref
    n_cuts, n_pos_cut = sum(s.n_cuts for s in sims), sum(s.n_pos_cut for s in sims)
    delta_neu_e8, n_liqs = sum(s.delta_neu_e8 for s in sims), sum(s.n_liqs for s in sims)
    max_dd_pct = _corpus_max_dd_pct(sims)
    amp_tp_cnt = sum(s.amputated_tp_cnt for s in sims)
    ref_tp = ctrl_tp_cnt if ctrl_tp_cnt > 0 else sum(s.ctrl_tp_cnt for s in sims)
    return {
        "n_cuts": n_cuts, "n_pos_cut": n_pos_cut,
        "delta_pes_e8": sum(s.delta_pes_e8 for s in sims), "delta_neu_e8": delta_neu_e8,
        "delta_mtm_neu_e8": delta_neu_e8, "delta_opt_e8": sum(s.delta_opt_e8 for s in sims),
        "delta_rnet_e8": sum(s.end_realized_net_e8 for s in sims) - ctrl_rnet_e8,
        "n_liqs": n_liqs, "delta_liqs": n_liqs - ctrl_liqs,
        "max_dd_pct": max_dd_pct, "delta_max_dd_pct": max_dd_pct - ctrl_dd_pct,
        "amputated_tp_cnt": amp_tp_cnt, "ctrl_tp_cnt": ref_tp,
        "amputated_tp_pct": 100.0 * amp_tp_cnt / max(ref_tp, 1),
        "amp_tp_cut_pct": 100.0 * amp_tp_cnt / max(n_pos_cut, 1),
        "amputated_be_decay_cnt": sum(s.amputated_be_decay_cnt for s in sims),
        "cold_start_coma_ports": sum(1 for s in sims if s.cold_start_coma),
        "sweep_friction_e8": sum(s.sweep_friction_e8 for s in sims),
        "slot_bonus_e8": sum(s.slot_bonus_e8 for s in sims),
        "eof_censored_cnt": sum(1 for s in sims for d in s.cut_details if d.is_eof_censored),
        "max_abs_drift_e8": max((s.max_abs_drift_e8 for s in sims), default=0),
    }


def _in_window(pulse: int, pulse_window: tuple[int | None, int | None] | None) -> bool:
    if pulse_window is None:
        return True
    lo, hi = pulse_window
    return (lo is None or pulse >= lo) and (hi is None or pulse <= hi)


def _run_placebo_impl(
    pfs: list[PortfolioData], sim_by_pf: list[SimResult], policy: str,
    seed: int = PLACEBO_SEED, n_runs: int = PLACEBO_RUNS,
    pulse_window: tuple[int | None, int | None] | None = None,
    elig_override: list[dict[int, list[CutPosDetail]]] | None = None,
) -> dict[str, Any]:
    """Internal placebo runner using cached per-policy eligible_red_by_pulse when available."""
    rng = random.Random(seed)
    obs = sum(s.delta_neu_e8 for s in sim_by_pf)
    total_cuts = sum(s.n_cuts for s in sim_by_pf)
    if total_cuts == 0:
        return {
            "p_placebo": 1.0, "z_placebo": 0.0, "placebo_mean_e8": 0, "placebo_std_e8": 0,
            "obs_delta_neu_e8": obs, "n_runs": n_runs, "n_ge": 0, "total_cuts": 0,
        }
    pf_pools: list[tuple[int, list[int], dict[int, tuple[tuple[str, int], ...]]]] = []
    for idx, (pf, sim) in enumerate(zip(pfs, sim_by_pf)):
        if sim.n_cuts <= 0:
            continue
        elig = sim.eligible_red_by_pulse or (elig_override[idx] if elig_override is not None else {})
        if not elig:
            elig = simulate_portfolio(
                pf=pf, policy=policy, band_bps=sim.band_bps, regime="L5_Base",
                cooldown="KEEP_30M", pulse_window=pulse_window, collect_placebo=True,
            ).eligible_red_by_pulse
        avail = sorted(p for p in elig if _in_window(p, pulse_window) and elig[p])
        if not avail:
            continue
        pmap = {p: tuple((d.pos_id, d.delta_neu_e8) for d in elig[p]) for p in avail}
        pf_pools.append((min(sim.n_cuts, len(avail)), avail, pmap))

    reps: list[int] = []
    for _ in range(n_runs):
        rep_sum = 0
        for k_cuts, avail, pmap in pf_pools:
            seen: set[str] = set()
            for pulse in sorted(rng.sample(avail, k_cuts)):
                for pos_id, d_neu in pmap[pulse]:
                    if pos_id not in seen:
                        seen.add(pos_id)
                        rep_sum += d_neu
        reps.append(rep_sum)

    n_ge = sum(1 for r in reps if r >= obs)
    mean_f = sum(reps) / n_runs
    std_f = math.sqrt(sum((r - mean_f) ** 2 for r in reps) / max(n_runs - 1, 1))
    return {
        "p_placebo": (n_ge + 1) / (n_runs + 1),
        "z_placebo": (obs - mean_f) / std_f if std_f > 0.0 else 0.0,
        "placebo_mean_e8": int(round(mean_f)), "placebo_std_e8": int(round(std_f)),
        "obs_delta_neu_e8": obs, "n_runs": n_runs, "n_ge": n_ge, "total_cuts": total_cuts,
    }


def run_placebo_500x(
    pfs: list[PortfolioData], sim_by_pf: list[SimResult], policy: str,
    seed: int = PLACEBO_SEED, n_runs: int = PLACEBO_RUNS,
    pulse_window: tuple[int | None, int | None] | None = None,
) -> dict[str, Any]:
    """Sample sim.n_cuts distinct eligible pulses per portfolio over 500 replicates."""
    return _run_placebo_impl(pfs, sim_by_pf, policy, seed, n_runs, pulse_window, None)


def _cut_splits(sims: list[SimResult]) -> dict[str, Any]:
    """Compute LOSO_min, Small/Large, and L5_CLEAN_13/THIN_5 splits on cut positions."""
    total_neu = sum(s.delta_neu_e8 for s in sims)
    sym_sums: dict[str, int] = {}
    clean_e8 = thin_e8 = clean_n = thin_n = 0
    for s in sims:
        for d in s.cut_details:
            sym_sums[d.symbol] = sym_sums.get(d.symbol, 0) + d.delta_neu_e8
            if d.is_thin5 or d.symbol in THIN_5:
                thin_e8 += d.delta_neu_e8
                thin_n += 1
            else:
                clean_e8 += d.delta_neu_e8
                clean_n += 1
    worst_sym = max(sym_sums, key=lambda k: (sym_sums[k], k)) if sym_sums else None
    loso_min_e8 = (total_neu - sym_sums[worst_sym]) if worst_sym is not None else total_neu
    return {
        "loso_min_e8": loso_min_e8, "loso_worst_symbol": worst_sym,
        "small_delta_neu_e8": sum(s.delta_neu_e8 for s in sims if s.is_small),
        "large_delta_neu_e8": sum(s.delta_neu_e8 for s in sims if not s.is_small),
        "small_n_pos_cut": sum(s.n_pos_cut for s in sims if s.is_small),
        "large_n_pos_cut": sum(s.n_pos_cut for s in sims if not s.is_small),
        "clean13_delta_neu_e8": clean_e8, "thin5_delta_neu_e8": thin_e8,
        "clean13_n_pos_cut": clean_n, "thin5_n_pos_cut": thin_n,
    }


def evaluate_corpus(
    corpus_label: str, pfs: list[PortfolioData],
    pulse_window: tuple[int | None, int | None] | None = None, is_primary: bool = False,
) -> dict[str, Any]:
    """Run CTRL_HOLD, POL_A_FULL, and all 8 surgical candidates on a corpus."""
    ctrl_base = _run_arm(pfs, "CTRL_HOLD", 100, "L5_Base", "KEEP_30M", False, pulse_window)
    c_base = _ctrl_ref(ctrl_base)
    c_h43 = _ctrl_ref(_run_arm(pfs, "CTRL_HOLD", 100, "L5_Stress_25", "KEEP_30M", True, pulse_window))
    c_eden = _ctrl_ref(_run_arm(pfs, "CTRL_HOLD", 100, "L5_Base", "KEEP_30M", False, pulse_window, EX_EDEN))
    c_strk = _ctrl_ref(_run_arm(pfs, "CTRL_HOLD", 100, "L5_Base", "KEEP_30M", False, pulse_window, EX_STRK))
    max_drift = max((s.max_abs_drift_e8 for s in ctrl_base), default=0)

    pol_a_full: dict[str, Any] = {}
    for band in BANDS_BPS:
        sum_a = _summarize_sims(_run_arm(pfs, "POL_A_FULL", band, "L5_Base", "KEEP_30M", False, pulse_window), c_base)
        sum_a["l5_stress_25"] = _summarize_sims(_run_arm(pfs, "POL_A_FULL", band, "L5_Stress_25", "KEEP_30M", False, pulse_window), c_base)
        sum_a["l5_hard_50"] = _summarize_sims(_run_arm(pfs, "POL_A_FULL", band, "L5_Hard_50", "KEEP_30M", False, pulse_window), c_base)
        pol_a_full[str(band)] = sum_a
        max_drift = max(max_drift, sum_a["max_abs_drift_e8"])

    candidates: dict[str, Any] = {}
    for policy in SURGICAL_POLICIES:
        elig_cache: list[dict[int, list[CutPosDetail]]] | None = None
        by_band: dict[int, dict[str, Any]] = {}
        for band in reversed(BANDS_BPS):
            is_top = band == BANDS_BPS[-1]
            sims_base = _run_arm(pfs, policy, band, "L5_Base", "KEEP_30M", False, pulse_window, None, is_top)
            if is_top:
                elig_cache = [s.eligible_red_by_pulse for s in sims_base]
            m_base = _summarize_sims(sims_base, c_base)
            m_s25 = _summarize_sims(_run_arm(pfs, policy, band, "L5_Stress_25", "KEEP_30M", False, pulse_window), c_base)
            m_h50 = _summarize_sims(_run_arm(pfs, policy, band, "L5_Hard_50", "KEEP_30M", False, pulse_window), c_base)
            m_cd4 = _summarize_sims(_run_arm(pfs, policy, band, "L5_Base", "CD_4H", False, pulse_window), c_base)
            m_h43 = _summarize_sims(_run_arm(pfs, policy, band, "L5_Stress_25", "KEEP_30M", True, pulse_window), c_h43)
            m_eden = _summarize_sims(_run_arm(pfs, policy, band, "L5_Base", "KEEP_30M", False, pulse_window, EX_EDEN), c_eden)
            m_strk = _summarize_sims(_run_arm(pfs, policy, band, "L5_Base", "KEEP_30M", False, pulse_window, EX_STRK), c_strk)
            placebo = _run_placebo_impl(pfs, sims_base, policy, PLACEBO_SEED, PLACEBO_RUNS, pulse_window, elig_cache)
            max_drift = max(max_drift, m_base["max_abs_drift_e8"], m_s25["max_abs_drift_e8"], m_h50["max_abs_drift_e8"])
            key = f"{policy}@{band}"
            by_band[band] = {
                "key": key, "policy": policy, "band_bps": band, "param_sha256": compute_param_sha256(policy, band),
                "l5_base": m_base, "l5_stress_25": m_s25, "l5_hard_50": m_h50,
                "cd_4h": m_cd4, "h43_09": m_h43, "ex_eden": m_eden, "ex_strk": m_strk,
                **_cut_splits(sims_base),
                "manski_e8": [m_base["delta_pes_e8"], m_base["delta_neu_e8"], m_base["delta_opt_e8"]],
                "placebo": placebo,
            }
        for band in BANDS_BPS:
            candidates[f"{policy}@{band}"] = by_band[band]

    return {
        "corpus_label": corpus_label, "is_primary": is_primary,
        "pulse_window": list(pulse_window) if pulse_window is not None else None,
        "n_portfolios": len(pfs), "w_0_total_e8": sum(pf.w_0_e8 for pf in pfs),
        "ctrl_hold": {
            "policy": "CTRL_HOLD", "band_bps": 100, "regime": "L5_Base",
            "end_mtm_e8": sum(s.end_mtm_e8 for s in ctrl_base), "end_realized_net_e8": c_base[0],
            "n_liqs": c_base[1], "max_dd_pct": c_base[2], "ctrl_tp_cnt": c_base[3],
            "max_abs_drift_e8": max((s.max_abs_drift_e8 for s in ctrl_base), default=0),
        },
        "pol_a_full": pol_a_full, "candidates": candidates, "max_abs_drift_e8": max_drift,
    }


def evaluate_all_verdicts(corpus_evals: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Evaluate preregistered gates G1..G7 across V5_62H_EXP05 and cross-control corpora."""
    prim = corpus_evals[PRIMARY_CORPUS]
    pol_a = prim["pol_a_full"]
    cand_results: dict[str, Any] = {}
    passed, watched = [], []
    for policy in SURGICAL_POLICIES:
        for band in BANDS_BPS:
            key = f"{policy}@{band}"
            c = prim["candidates"][key]
            b, s25, pa = c["l5_base"], c["l5_stress_25"], (pol_a.get(str(band)) or pol_a[band])
            g1 = (b["delta_mtm_neu_e8"] > 0 and b["delta_rnet_e8"] > 0) and (s25["delta_mtm_neu_e8"] > 0 and s25["delta_rnet_e8"] > 0)
            g2 = b["delta_mtm_neu_e8"] > pa["delta_mtm_neu_e8"]
            g3 = c["ex_eden"]["delta_mtm_neu_e8"] > 0 and c["ex_strk"]["delta_mtm_neu_e8"] > 0
            g4 = b["delta_liqs"] <= 0 and b["delta_max_dd_pct"] <= 0.0 and b["amputated_tp_pct"] <= 4.0
            g5 = c["h43_09"]["delta_mtm_neu_e8"] > 0
            g6 = c["placebo"]["p_placebo"] < 0.05
            g7_detail: dict[str, Any] = {}
            g7 = True
            for ck in CTRL_CORPORA:
                if ck not in corpus_evals:
                    g7, g7_detail[ck] = False, {"pass": False, "delta_mtm_neu_e8": 0, "n_cuts": -1}
                    continue
                cb = corpus_evals[ck]["candidates"][key]["l5_base"]
                ok = cb["n_cuts"] == 0 or cb["delta_mtm_neu_e8"] >= 0
                g7 = g7 and ok
                g7_detail[ck] = {"pass": ok, "delta_mtm_neu_e8": cb["delta_mtm_neu_e8"], "n_cuts": cb["n_cuts"]}
            if g1 and g2 and g3 and g4 and g5 and g6 and g7:
                verdict = "PASS_PREREG_V5_62_120H"
                passed.append(key)
            elif g1 and g2 and g3 and g4:
                verdict = "WATCH_CONDITIONAL"
                watched.append(key)
            else:
                verdict = "FALSADO_SCAR_LOCK"
            cand_results[key] = {
                "key": key, "policy": policy, "band_bps": band, "param_sha256": c["param_sha256"],
                "gates": {"G1": g1, "G2": g2, "G3": g3, "G4": g4, "G5": g5, "G6": g6, "G7": g7},
                "g7_detail": g7_detail, "verdict": verdict,
            }
    best_key = max(
        cand_results,
        key=lambda k: (
            2 if cand_results[k]["verdict"] == "PASS_PREREG_V5_62_120H" else (1 if cand_results[k]["verdict"] == "WATCH_CONDITIONAL" else 0),
            prim["candidates"][k]["l5_base"]["delta_mtm_neu_e8"],
        ),
    )
    overall = "PASS_PREREG_V5_62_120H" if passed else ("WATCH_CONDITIONAL" if watched else "FALSADO_SCAR_LOCK")
    return {
        "k_budget": K_FUT01, "m_cum_before": M_CUM_BEFORE, "m_cum_after": M_CUM_AFTER,
        "m_cum_v5": M_CUM_V5, "pre_v5_max_pulse": PRE_V5_MAX_PULSE,
        "l5_regimes": list(L5_REGIMES), "all_policies": list(ALL_POLICIES),
        "candidates": cand_results, "passed_candidates": passed, "watch_candidates": watched,
        "best_candidate": best_key, "overall_verdict": overall,
        "frozen_param_sha256": cand_results[best_key]["param_sha256"] if passed else None,
        "frozen_policy": cand_results[best_key]["policy"] if passed else None,
        "frozen_band_bps": cand_results[best_key]["band_bps"] if passed else None,
    }
