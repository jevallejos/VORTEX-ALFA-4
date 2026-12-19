"""VORTEX-ALFA-4.2.1 96.0h K=0 zero-peeking forensic audit package."""
from __future__ import annotations
import math

E8: int = 100_000_000
PREREG_OOS_SPLIT_PULSE: int = 4320
M_CUM_RESEARCH_UNTOUCHED: int = 391
T_CRIT_LIVE: float = 4.1705
ARMS_ORDER: tuple[str, ...] = (
    "M1_Ref", "M1_CycleV1", "M1_CycleV2", "M1_FortressV3", "M3_Ref", "M3_CycleV1",
    "M3_CycleV2", "M4_Ref", "M4_CycleV1", "M4_CycleV2", "M4_FortressV3",
)
TIERS_ORDER: tuple[str, ...] = ("Tier100", "Tier200", "Tier1000", "Tier2000")
TIER_W0_E8: dict[str, int] = {"Tier100": 100 * E8, "Tier200": 200 * E8, "Tier1000": 1000 * E8, "Tier2000": 2000 * E8}
ARM_W0_E8: int = 3300 * E8
COHORT_ARMS: dict[str, tuple[str, ...]] = {
    "All-11": ARMS_ORDER,
    "dedup_ex_v2": tuple(a for a in ARMS_ORDER if not a.endswith("CycleV2")),
    "F3": ("M1_FortressV3", "M4_FortressV3"),
    "M1FortressV3": ("M1_FortressV3",), "M4FortressV3": ("M4_FortressV3",),
    "CycleV1": ("M1_CycleV1", "M3_CycleV1", "M4_CycleV1"),
    "CycleV2": ("M1_CycleV2", "M3_CycleV2", "M4_CycleV2"),
    "Cycle_Fortress": tuple(a for a in ARMS_ORDER if not a.endswith("Ref")),
    "M3": ("M3_Ref", "M3_CycleV1", "M3_CycleV2"), "Ref": ("M1_Ref", "M3_Ref", "M4_Ref"),
}

def e8_to_usd(value_e8: int) -> float:
    """Convert exact i128 E8 integer to finite USD float."""
    return value_e8 / float(E8)

def count_non_finite(obj: object) -> int:
    """Recursively count NaN or Inf floats in nested structures."""
    if isinstance(obj, float):
        return 0 if math.isfinite(obj) else 1
    if isinstance(obj, dict):
        return sum(count_non_finite(v) for v in obj.values())
    if isinstance(obj, (list, tuple)):
        return sum(count_non_finite(v) for v in obj)
    return 0
