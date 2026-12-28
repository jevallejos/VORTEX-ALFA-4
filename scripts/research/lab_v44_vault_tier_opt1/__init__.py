"""VORTEX-ALFA-4.4 — Offline Lab 'Simple + Option 1 (1/7·1/5·1/4) + HWM_MTM + HybVolCap' SSOT."""

from __future__ import annotations

from lab_v44_vault15_simple import (
    ARM_FAMILY, ARM_VAULT_DIR, CLIP_DEN, CLIP_NUM, E8, FAMILIES, FAMILY_REF_V2,
    K_BUDGET_SPENT, LARGE_TIERS, LEVERAGE_X, MANUAL_ARMS, MAX_REPORT_BYTES,
    M_CUM_LIVE, OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, PROD_HOST_NO_TOUCH,
    REF_ARMS, SMALL_TIERS, STAGE_LABEL_DEFAULT, TARGET_ARMS, T_CRIT_V4,
    THIN_SYMBOLS, TIER_W0_E8, TIERS, V2_ARMS, leg_fee_e8, notional_e8,
    sanitize_json, usd_e8,
)

SCHEMA_VERSION = "lab_v44_vault_tier_opt1_v1"
BASELINE_VAULT15_JSON_REL = "data_local/audit_v431_90h/lab_v44_vault15_simple_90h_results.json"
VOLCAP_SIGMA_60S_MAX_BPS = 120.0
LIQ_BUFFER_NUM, LIQ_BUFFER_DEN = 21, 320  # (21/64)/5 = 6.5625% W_0

REAL_TIERS: tuple[str, ...] = TIERS  # ("Tier100", "Tier200", "Tier1000", "Tier2000")
OPT1_STATIC_MAP: dict[str, int] = {"Tier100": 7, "Tier200": 7, "Tier1000": 4, "Tier2000": 4}
OPT1_BAND_LOW_E8, OPT1_BAND_HIGH_E8 = 500 * E8, 1000 * E8
OPT1_DYNAMIC_BANDS: tuple[tuple[int | None, int], ...] = (
    (OPT1_BAND_LOW_E8, 7), (OPT1_BAND_HIGH_E8, 5), (None, 4),
)
VAULT_RULES: tuple[str, ...] = (
    "FLAT_V15_HWM_OPW", "OPT1_STATIC_HWM_OPW", "OPT1_STATIC_HWM_MTM",
    "OPT1_DYNAMIC_HWM_OPW", "OPT1_DYNAMIC_HWM_MTM",
)
RULE_SPECS: dict[str, tuple[str, str]] = {
    "FLAT_V15_HWM_OPW": ("FLAT", "HWM_OPW"),
    "OPT1_STATIC_HWM_OPW": ("STATIC", "HWM_OPW"),
    "OPT1_STATIC_HWM_MTM": ("STATIC", "HWM_MTM"),
    "OPT1_DYNAMIC_HWM_OPW": ("DYNAMIC", "HWM_OPW"),
    "OPT1_DYNAMIC_HWM_MTM": ("DYNAMIC", "HWM_MTM"),
}
REF_BASE_MODES: tuple[str, ...] = (
    "REF_ACTUAL", "REF_NOVAULT", "REF_PURE", "HYB_BASE_VOLCAP_NOL2", "HYB_BASE_VOLCAP_L2A",
)
V2_BASE_MODES: tuple[str, ...] = ("V2_ACTUAL", "V2_NOCYCLE")
SIM_REF_BASES: tuple[str, ...] = (
    "REF_NOVAULT", "REF_PURE", "HYB_BASE_VOLCAP_NOL2", "HYB_BASE_VOLCAP_L2A",
)
SIM_V2_BASES: tuple[str, ...] = ("V2_NOCYCLE",)


def variant_key(base_mode: str, rule: str) -> str:
    return base_mode if rule == "ACTUAL" else f"{base_mode}__{rule}"


def resolve_opt1_divisor(tier: str, opw_e8: int, mode: str) -> int:
    if mode == "FLAT":
        return 5
    if mode == "STATIC":
        return OPT1_STATIC_MAP[tier]
    if mode == "DYNAMIC":
        return 7 if opw_e8 < OPT1_BAND_LOW_E8 else (5 if opw_e8 < OPT1_BAND_HIGH_E8 else 4)
    raise ValueError(f"Unsupported divisor mode: {mode}")
