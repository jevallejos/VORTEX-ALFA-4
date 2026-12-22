"""Block 3: Causal 1m OHLC + i128 E8 Counterfactual Cycle & Escape Simulator (9 configs)."""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from . import K_CYCLES, M_CUM_POST_EOF, TIERS_4, count_non_finite, e8_to_usd
from .loader_168h import AuditSnapshot168h
from .mod_c_cycles_helpers import (
    TARGET_ARMS, SimConfig, SimContext, aggregate_candidate, build_sim_context, simulate_arm_tier,
)

CONFIGS_9: tuple[SimConfig, ...] = (
    SimConfig("BASE_V2_35", 0, "[COUNTERFACTUAL_E8]"),
    SimConfig("VALVE_40_48H", 1, "[COUNTERFACTUAL_E8]", valve_40_48h=True),
    SimConfig("DESTRABADOR_1A1_48H_STRICT", 1, "[COUNTERFACTUAL_E8]", destrabador_mode="STRICT", destrabador_on_m3=False),
    SimConfig("DESTRABADOR_1A1_48H_CARVEOUT", 0, "[DIAG_SENSITIVITY_K0]", destrabador_mode="CARVEOUT", destrabador_on_m3=False),
    SimConfig("CE_P1_BE", 1, "[COUNTERFACTUAL_E8]", p1_age_h=2, p1_mae_bps=250.0),
    SimConfig("CE_P1_BE_2H_350", 0, "[DIAG_SENSITIVITY_K0]", p1_age_h=2, p1_mae_bps=350.0),
    SimConfig("CE_P1_BE_4H_250", 0, "[DIAG_SENSITIVITY_K0]", p1_age_h=4, p1_mae_bps=250.0),
    SimConfig("CE_P1_P2_MAKER100", 1, "[COUNTERFACTUAL_E8]", p1_age_h=2, p1_mae_bps=250.0, p2_maker100=True),
    SimConfig("CE_P1_P2_P3_WHALE", 1, "[COUNTERFACTUAL_E8]", p1_age_h=2, p1_mae_bps=250.0, p2_maker100=True, p3_whale=True),
)

M3_NEG_DIAG_CFG = SimConfig(
    "DESTRABADOR_1A1_48H_STRICT_M3_DIAG", 0, "[DIAG_SENSITIVITY_K0]",
    destrabador_mode="STRICT", destrabador_on_m3=True,
)


def _run_cohort(
    ctx: SimContext, cfg: SimConfig, arms: tuple[str, ...] = TARGET_ARMS,
) -> dict[tuple[str, str], dict[str, Any]]:
    return {(arm, tier): simulate_arm_tier(ctx, arm, tier, cfg) for arm in arms for tier in TIERS_4}


def _build_calibration_vs_live(snap: AuditSnapshot168h, base_res: dict[tuple[str, str], dict[str, Any]]) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    by_arm: dict[str, dict[str, int]] = {}
    tot_eq_diff = tot_liq_diff = tot_flush_diff = max_drift = 0
    for arm in TARGET_ARMS:
        a_obs_eq = a_sim_eq = a_obs_liq = a_sim_liq = a_obs_fl = a_sim_fl = 0
        for tier in TIERS_4:
            pf = snap.portfolios[(arm, tier)]
            sim = base_res[(arm, tier)]
            eq_diff = sim["equity_mtm_e8"] - pf.equity_mtm_e8
            liq_diff = sim["liqs"] - pf.liqs
            fl_diff = sim["flushes"] - pf.flushes
            max_drift = max(max_drift, sim["max_abs_drift_e8"])
            rows.append({
                "arm": arm, "tier": tier, "obs_eq_mtm_e8": pf.equity_mtm_e8, "sim_eq_mtm_e8": sim["equity_mtm_e8"],
                "eq_diff_e8": eq_diff, "eq_diff_usd": e8_to_usd(eq_diff), "obs_liqs": pf.liqs, "sim_liqs": sim["liqs"],
                "liq_diff": liq_diff, "obs_flushes": pf.flushes, "sim_flushes": sim["flushes"], "flush_diff": fl_diff,
                "max_abs_drift_e8": sim["max_abs_drift_e8"],
            })
            a_obs_eq += pf.equity_mtm_e8; a_sim_eq += sim["equity_mtm_e8"]
            a_obs_liq += pf.liqs; a_sim_liq += sim["liqs"]; a_obs_fl += pf.flushes; a_sim_fl += sim["flushes"]
        by_arm[arm] = {
            "obs_eq_mtm_e8": a_obs_eq, "sim_eq_mtm_e8": a_sim_eq, "eq_diff_e8": a_sim_eq - a_obs_eq,
            "obs_liqs": a_obs_liq, "sim_liqs": a_sim_liq, "liq_diff": a_sim_liq - a_obs_liq,
            "obs_flushes": a_obs_fl, "sim_flushes": a_sim_fl, "flush_diff": a_sim_fl - a_obs_fl,
        }
        tot_eq_diff += a_sim_eq - a_obs_eq; tot_liq_diff += a_sim_liq - a_obs_liq; tot_flush_diff += a_sim_fl - a_obs_fl
    return {
        "rows": rows, "by_arm": by_arm,
        "total": {"eq_diff_e8": tot_eq_diff, "eq_diff_usd": e8_to_usd(tot_eq_diff),
                  "liq_diff": tot_liq_diff, "flush_diff": tot_flush_diff, "max_abs_drift_e8": max_drift},
    }


def _compact_summary_row(cand: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": cand["name"], "k_budget": cand["k_budget"], "diag_tag": cand["diag_tag"], "verdict": cand["verdict"],
        "delta_e_mtm_base_usd": e8_to_usd(cand["delta_e_mtm_base_e8"]),
        "delta_e_mtm_stress25_usd": e8_to_usd(cand["delta_e_mtm_stress25_e8"]),
        "delta_rnet_base_usd": e8_to_usd(cand["delta_rnet_base_e8"]),
        "delta_liqs": cand["delta_liqs"], "delta_flushes": cand["delta_flushes"],
        "amputated_be_tp": cand["amputated_be_tp"], "trades_rescued": cand["trades_rescued"], "bps_ceded": cand["bps_ceded"],
        "ex_eden_base_usd": e8_to_usd(cand["ex_eden_base_e8"]), "ex_thin5_base_usd": e8_to_usd(cand["ex_thin5_base_e8"]),
        "loso_min_base_usd": e8_to_usd(cand["loso_min_base_e8"]), "worst_sym": cand["worst_sym"],
        "small_base_usd": e8_to_usd(cand["small_base_e8"]), "large_base_usd": e8_to_usd(cand["large_base_e8"]),
        "p_placebo": cand["placebo_500x"]["p_placebo"], "max_abs_drift_e8": cand["max_abs_drift_e8"],
    }


def run_mod_c(snap: AuditSnapshot168h) -> dict[str, Any]:
    """Run full Block 3 168h CycleFlush + Escape counterfactual simulation across all 9 configs."""
    ctx = build_sim_context(snap)
    base_cfg = CONFIGS_9[0]
    base_res = _run_cohort(ctx, base_cfg, TARGET_ARMS)
    calib = _build_calibration_vs_live(snap, base_res)

    candidates: dict[str, Any] = {}
    summary_rows: list[dict[str, Any]] = []
    max_drift = int(calib["total"]["max_abs_drift_e8"])

    for cfg in CONFIGS_9:
        if cfg.name == "BASE_V2_35":
            cf_base = base_res
            cf_s25 = base_res
        else:
            cf_base = _run_cohort(ctx, cfg, TARGET_ARMS)
            cf_s25 = _run_cohort(ctx, replace(cfg, taker_bps_x10=305), TARGET_ARMS)
        agg = aggregate_candidate(cfg, ctx, base_res, cf_base, cf_s25, TARGET_ARMS)
        max_drift = max(max_drift, int(agg["max_abs_drift_e8"]))
        candidates[cfg.name] = agg
        summary_rows.append(_compact_summary_row(agg))

    m3_base = _run_cohort(ctx, M3_NEG_DIAG_CFG, ("M3_CycleV1",))
    m3_s25 = _run_cohort(ctx, replace(M3_NEG_DIAG_CFG, taker_bps_x10=305), ("M3_CycleV1",))
    m3_neg_diag = aggregate_candidate(M3_NEG_DIAG_CFG, ctx, base_res, m3_base, m3_s25, ("M3_CycleV1",))
    max_drift = max(max_drift, int(m3_neg_diag["max_abs_drift_e8"]))

    k_used = sum(c.k_budget for c in CONFIGS_9)
    out: dict[str, Any] = {
        "epistemic_tags": ["[COUNTERFACTUAL_E8]", "[BOUNDED_OHLC_1M_PROXY]", "[DIAG_SENSITIVITY_K0]"],
        "target_arms": list(TARGET_ARMS), "views": ["M3_11"], "tiers": list(TIERS_4),
        "k_cycles_budget": K_CYCLES, "k_cycles_used": k_used, "m_cum_post_eof": M_CUM_POST_EOF,
        "calibration_vs_live": calib, "candidates": candidates, "m3_negative_diag": m3_neg_diag,
        "summary_table": summary_rows, "max_abs_drift_e8": max_drift,
    }
    non_finite = count_non_finite(out)
    out["non_finite_count"] = non_finite
    if max_drift != 0 or non_finite != 0:
        raise ValueError(f"Block 3 invariant violated: max_abs_drift_e8={max_drift}, non_finite={non_finite}")
    return out
