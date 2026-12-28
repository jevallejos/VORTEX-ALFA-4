"""VORTEX-ALFA-4.4 — Deep 112.44h Option 1 + E2 L5 + Clean Universe + Bootstrap SSOT."""

from __future__ import annotations

from lab_v44_vault15_simple import (
    ARM_FAMILY, ARM_VAULT_DIR, CLIP_DEN, CLIP_NUM, E8, FAMILIES, FAMILY_REF_V2,
    K_BUDGET_SPENT, LARGE_TIERS, LEVERAGE_X, MANUAL_ARMS, M_CUM_LIVE,
    OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, PROD_HOST_NO_TOUCH, REF_ARMS,
    SMALL_TIERS, T_CRIT_V4, TARGET_ARMS, TIER_W0_E8, V2_ARMS,
    leg_fee_e8, notional_e8, sanitize_json, usd_e8,
)
from lab_v44_vault_tier_opt1 import (
    LIQ_BUFFER_DEN, LIQ_BUFFER_NUM, OPT1_BAND_HIGH_E8, OPT1_BAND_LOW_E8,
    OPT1_DYNAMIC_BANDS, OPT1_STATIC_MAP, REAL_TIERS, REF_BASE_MODES,
    RULE_SPECS, SIM_REF_BASES, SIM_V2_BASES, V2_BASE_MODES, VAULT_RULES,
    VOLCAP_SIGMA_60S_MAX_BPS, resolve_opt1_divisor, variant_key,
)

SCHEMA_VERSION = "lab_v44_opt1_deep112_v1"
STAGE_LABEL_DEFAULT = "STAGE1_EXPLORATORY_112H"
MAX_REPORT_BYTES = 28 * 1024
REGIME_SPLIT_PULSE = 5327
BOOTSTRAP_DRAWS = 1000
BOOTSTRAP_BLOCK_H = 6
BOOTSTRAP_SEED = 44112
MAKER_TAKER_FEE_SPLIT_BPS = 3.75

THIN_5_SYMS: frozenset[str] = frozenset({
    "STRKUSDT", "ALGOUSDT", "PENDLEUSDT", "EDENUSDT", "ENAUSDT",
})
CLEAN_UNIVERSES: tuple[tuple[str, frozenset[str]], ...] = (
    ("Full", frozenset()),
    ("Ex-STRK", frozenset({"STRKUSDT"})),
    ("Ex-THIN", THIN_5_SYMS),
)
DEEP_VAULT_RULES: tuple[str, ...] = (*VAULT_RULES, "R2D1_5BP")
EPISTEMIC_TAGS: tuple[str, ...] = (
    "[EMPIRICAL_REAL_112H]", "[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]",
    "[COUNTERFACTUAL_VOLCAP_FILTER]", "[MODEL_PROXY]", "[INFERENCE]",
)
H43_09_L5_E2_FORMULA = (
    "ratio=exit_notional_e8/min_exit_l5_e8; extra_bps=0 if ratio<=0.20 else "
    "15*(ratio-0.20)/0.80 if ratio<=1.00 else 15+25*(ratio-1.0); "
    "slip_e8=round(exit_notional_e8*extra_bps/10000); E0=E1+taker_fee_out; E2=E1-slip_e8."
)


def eval_h43_09_l5_e2(notional_e8_val: int, l5_e8: int) -> tuple[float, float, int, bool, bool]:
    """Exact H43-09 L5 E2 slippage: 0 <=20%, linear 0..15bp in 20..100%, 15+25*(r-1) >100%."""
    if notional_e8_val <= 0 or l5_e8 <= 0:
        return 0.0, 0.0, 0, False, False
    ratio = notional_e8_val / l5_e8
    gt20, gt100 = ratio > 0.20, ratio > 1.00
    extra_bps = 0.0 if not gt20 else (15.0 * (ratio - 0.20) / 0.80 if not gt100 else 15.0 + 25.0 * (ratio - 1.0))
    return ratio, extra_bps, max(0, int(round(notional_e8_val * extra_bps / 10_000.0))), gt20, gt100


__all__ = [
    "ARM_FAMILY", "ARM_VAULT_DIR", "BOOTSTRAP_BLOCK_H", "BOOTSTRAP_DRAWS",
    "BOOTSTRAP_SEED", "CLEAN_UNIVERSES", "CLIP_DEN", "CLIP_NUM", "DEEP_VAULT_RULES",
    "E8", "EPISTEMIC_TAGS", "FAMILIES", "FAMILY_REF_V2", "H43_09_L5_E2_FORMULA",
    "K_BUDGET_SPENT", "LARGE_TIERS", "LEVERAGE_X", "LIQ_BUFFER_DEN", "LIQ_BUFFER_NUM",
    "MAKER_TAKER_FEE_SPLIT_BPS", "MANUAL_ARMS", "MAX_REPORT_BYTES", "M_CUM_LIVE",
    "OFFICIAL_CUT_CLT", "OFFICIAL_CUT_HOURS", "OPT1_BAND_HIGH_E8", "OPT1_BAND_LOW_E8",
    "OPT1_DYNAMIC_BANDS", "OPT1_STATIC_MAP", "PROD_HOST_NO_TOUCH", "REAL_TIERS",
    "REF_ARMS", "REF_BASE_MODES", "REGIME_SPLIT_PULSE", "RULE_SPECS", "SCHEMA_VERSION",
    "SIM_REF_BASES", "SIM_V2_BASES", "SMALL_TIERS", "STAGE_LABEL_DEFAULT", "T_CRIT_V4",
    "TARGET_ARMS", "THIN_5_SYMS", "TIER_W0_E8", "V2_ARMS", "V2_BASE_MODES",
    "VAULT_RULES", "VOLCAP_SIGMA_60S_MAX_BPS", "eval_h43_09_l5_e2", "leg_fee_e8",
    "notional_e8", "resolve_opt1_divisor", "sanitize_json", "usd_e8", "variant_key",
]
