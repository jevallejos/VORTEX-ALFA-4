"""VORTEX-ALFA-4.4 — Offline Lab 'Simple + Vault 1/5 WIN' SSOT constants."""

from __future__ import annotations

import math
from typing import Any

SCHEMA_VERSION = "lab_v44_vault15_simple_v1"
STAGE_LABEL_DEFAULT = "STAGE1_EXPLORATORY_90H"
K_BUDGET_SPENT, M_CUM_LIVE, T_CRIT_V4 = 0, 344, 4.1806
OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS = "2027-01-11 01:01 CLT", 432.0
PROD_HOST_NO_TOUCH = "sniper-tokio-4"

E8, CLIP_NUM, CLIP_DEN, LEVERAGE_X = 100_000_000, 21, 64, 5
MAKER_BPS_SCALED, TAKER_BPS_SCALED, FEE_DENOM = 20_000, 55_000, 100_000_000
LIQ_ADVERSE_BPS, BE_MIN_AGE_NS = -1944.5, 28_800_000_000_000
BE_MIN_MAE_BPS, BE_TP_BPS, MAX_REPORT_BYTES = 120.0, 4.0, 26 * 1024

TIERS: tuple[str, ...] = ("Tier100", "Tier200", "Tier1000", "Tier2000")
SMALL_TIERS: tuple[str, ...] = ("Tier100", "Tier200")
LARGE_TIERS: tuple[str, ...] = ("Tier1000", "Tier2000")
TIER_W0_E8: dict[str, int] = {
    "Tier100": 100 * E8, "Tier200": 200 * E8,
    "Tier1000": 1000 * E8, "Tier2000": 2000 * E8,
}
REF_ARMS: tuple[str, ...] = ("M3Ref", "M5HeavyRef", "M4Ref")
V2_ARMS: tuple[str, ...] = ("M3CycleV2", "M5HeavyCycleV2", "M4FortressV3")
TARGET_ARMS: tuple[str, ...] = REF_ARMS + V2_ARMS
MANUAL_ARMS: tuple[str, ...] = ("M3Manual", "M5Manual", "M4Manual")
FAMILIES: tuple[str, ...] = ("M3", "M5", "M4")
FAMILY_REF_V2: dict[str, tuple[str, str]] = {
    "M3": ("M3Ref", "M3CycleV2"), "M5": ("M5HeavyRef", "M5HeavyCycleV2"),
    "M4": ("M4Ref", "M4FortressV3"),
}
ARM_FAMILY: dict[str, str] = {
    "M3Ref": "M3", "M3CycleV2": "M3", "M3Manual": "M3",
    "M5HeavyRef": "M5", "M5HeavyCycleV2": "M5", "M5Manual": "M5",
    "M4Ref": "M4", "M4FortressV3": "M4", "M4Manual": "M4",
}
ARM_VAULT_DIR: dict[str, str] = {
    "M3Ref": "M3_Ref", "M5HeavyRef": "M5_Heavy_Ref", "M4Ref": "M4_Ref",
    "M3CycleV2": "M3_CycleV2", "M5HeavyCycleV2": "M5_Heavy_CycleV2",
    "M4FortressV3": "M4_FortressV3", "M3Manual": "M3_Manual",
    "M5Manual": "M5_Manual", "M4Manual": "M4_Manual",
}
THIN_SYMBOLS: frozenset[str] = frozenset({
    "STRKUSDT", "PENDLEUSDT", "ALGOUSDT", "ENAUSDT", "EDENUSDT",
})


def notional_e8(px_e8: int, qty_e8: int) -> int:
    return (int(px_e8) * int(qty_e8)) // E8


def leg_fee_e8(not_e8: int, is_taker: bool) -> int:
    if not_e8 <= 0:
        return 0
    bps = TAKER_BPS_SCALED if is_taker else MAKER_BPS_SCALED
    return (int(not_e8) * bps + FEE_DENOM - 1) // FEE_DENOM


def usd_e8(val_e8: int, digits: int = 4) -> float:
    val = val_e8 / E8
    return round(val, digits) if math.isfinite(val) else 0.0


def sanitize_json(obj: Any, ctx: str = "root") -> Any:
    if obj is None or isinstance(obj, (bool, int, str)):
        return obj
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError(f"Non-finite float at {ctx}: {obj!r}")
        return obj
    if isinstance(obj, dict):
        return {str(k): sanitize_json(v, f"{ctx}.{k}") for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_json(v, f"{ctx}[{i}]") for i, v in enumerate(obj)]
    raise TypeError(f"Unsupported JSON type at {ctx}: {type(obj).__name__}")
