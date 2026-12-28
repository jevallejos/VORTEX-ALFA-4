"""VORTEX-ALFA-4.4 — Offline Forensic Zombie Audit 92h SSOT constants & contracts."""

from __future__ import annotations

import math
from typing import Any

SCHEMA_VERSION = "lab_v44_zombie_audit_92h_v1"
STAGE_LABEL_DEFAULT = "STAGE1_EXPLORATORY_92H"
K_BUDGET_SPENT, M_CUM_LIVE, T_CRIT_V4 = 0, 344, 4.1806
OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS = "2027-01-11 01:01 CLT", 432.0
PROD_HOST_NO_TOUCH = "sniper-tokio-4"

E8, NS_PER_SEC, HOUR_S, DEDUP_BUCKET_S = 100_000_000, 1_000_000_000, 3600, 300
CLIP_NUM, CLIP_DEN, LEVERAGE_X = 21, 64, 5
MAKER_BPS_SCALED, TAKER_BPS_SCALED, FEE_DENOM = 20_000, 55_000, 100_000_000
LIQ_ADVERSE_BPS, BE_MIN_AGE_S, BE_MIN_MAE_BPS, BE_TP_BPS = -1944.5, 28_800, 120.0, 4.0
WAVE_GAP_NS, MAX_REPORT_BYTES = 21_600_000_000_000, 26 * 1024

ZOMBIE_AGE_THRESHOLDS_H: tuple[int, ...] = (1, 4, 8, 12, 24, 48)
KM_HORIZONS_H: tuple[int, ...] = (12, 24, 48, 72, 92)
MAE_BUCKETS_BPS: tuple[tuple[str, float, float], ...] = (
    ("<100bp", 0.0, 100.0), ("100-200bp", 100.0, 200.0), ("200-400bp", 200.0, 400.0),
    ("400-600bp", 400.0, 600.0), ("600-900bp", 600.0, 900.0), (">=900bp", 900.0, 1e9),
)
PLACEBO_DRAWS, PLACEBO_SEED = 500, 44092
EPISTEMIC_TAGS: tuple[str, ...] = (
    "[EMPIRICAL_REAL_92H]", "[EXACT_REACCOUNTING_E8]", "[KAPLAN_MEIER_SURVIVAL]",
    "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]", "[INFERENCE]",
)

REAL_TIERS: tuple[str, ...] = ("Tier100", "Tier200", "Tier1000", "Tier2000")
TIER_W0_E8: dict[str, int] = {
    "Tier100": 100 * E8, "Tier200": 200 * E8, "Tier1000": 1000 * E8, "Tier2000": 2000 * E8,
}
ARM_SPECS: tuple[tuple[str, str, str, str], ...] = (
    ("M3Ref", "M3_Ref", "M3", "M3_11"), ("M3CycleV2", "M3_CycleV2", "M3", "M3_11"), ("M3TargetV3", "M3_TargetV3", "M3", "M3_11"), ("M3Target01", "M3_Target01", "M3", "M3_11"),
    ("M3Manual", "M3_Manual", "M3", "M3_11"), ("M5HeavyRef", "M5_Heavy_Ref", "M5", "M5_HEAVY_17"), ("M5HeavyCycleV2", "M5_Heavy_CycleV2", "M5", "M5_HEAVY_17"), ("M5HeavyTargetV3", "M5_Heavy_TargetV3", "M5", "M5_HEAVY_17"),
    ("M5HeavyTarget01", "M5_Heavy_Target01", "M5", "M5_HEAVY_17"), ("M5Manual", "M5_Manual", "M5", "M5_HEAVY_17"), ("M4Ref", "M4_Ref", "M4", "UNIVERSE_18"), ("M4FortressV3", "M4_FortressV3", "M4", "UNIVERSE_18"),
    ("M4TargetV3", "M4_TargetV3", "M4", "UNIVERSE_18"), ("M4TargetV4", "M4_TargetV4", "M4", "UNIVERSE_18"), ("M4Target01", "M4_Target01", "M4", "UNIVERSE_18"), ("M4Manual", "M4_Manual", "M4", "UNIVERSE_18"),
)
ALL_ARMS: tuple[str, ...] = tuple(a for a, *_ in ARM_SPECS)
ARM_VAULT_DIR: dict[str, str] = {a: d for a, d, _, _ in ARM_SPECS}
ARM_FAMILY: dict[str, str] = {a: f for a, _, f, _ in ARM_SPECS}
ARM_UNIVERSE: dict[str, str] = {a: u for a, _, _, u in ARM_SPECS}
REF_ARMS, V2_ARMS = ("M3Ref", "M5HeavyRef", "M4Ref"), ("M3CycleV2", "M5HeavyCycleV2", "M4FortressV3")
MANUAL_ARMS, CLEAN_NO_CYCLE_ARMS = ("M3Manual", "M5Manual", "M4Manual"), V2_ARMS + REF_ARMS
EVAL_1TO1_ARMS: tuple[str, ...] = V2_ARMS + REF_ARMS + MANUAL_ARMS
CYCLE_AMPUTATION_REASONS: frozenset[str] = frozenset({"CycleFlushV2", "CycleTargetFlush", "ManualCycleFlush"})
THIN_SYMBOLS: frozenset[str] = frozenset({"STRKUSDT", "PENDLEUSDT", "ALGOUSDT", "ENAUSDT", "EDENUSDT"})
M3_11: tuple[str, ...] = ("ADAUSDT", "AVAXUSDT", "DOGEUSDT", "DOTUSDT", "LINKUSDT", "NEARUSDT", "SOLUSDT", "SUIUSDT", "UNIUSDT", "XLMUSDT", "XRPUSDT")
M5_HEAVY_17: tuple[str, ...] = M3_11 + ("AAVEUSDT", "LTCUSDT", "INJUSDT", "HBARUSDT", "APTUSDT", "OPUSDT")
UNIVERSE_18: tuple[str, ...] = M3_11 + ("PENDLEUSDT", "EDENUSDT", "ENAUSDT", "STRKUSDT", "1000PEPEUSDT", "AAVEUSDT", "ALGOUSDT")
ALL_23_SYMBOLS: tuple[str, ...] = tuple(sorted(set(M3_11) | set(M5_HEAVY_17) | set(UNIVERSE_18)))


def notional_e8(px_e8: int, qty_e8: int) -> int:
    return (int(px_e8) * int(qty_e8)) // E8

def leg_fee_e8(not_e8: int, is_taker: bool) -> int:
    return 0 if not_e8 <= 0 else (int(not_e8) * (TAKER_BPS_SCALED if is_taker else MAKER_BPS_SCALED) + FEE_DENOM - 1) // FEE_DENOM

def usd_e8(val_e8: int, digits: int = 4) -> float:
    val = val_e8 / E8
    return round(val, digits) if math.isfinite(val) else 0.0

def h43_09_e2_extra_e8(not_e8: int, min_l5_e8: int) -> tuple[float, float, int]:
    if not_e8 <= 0 or min_l5_e8 <= 0: return 0.0, 0.0, 0
    r = not_e8 / min_l5_e8
    xb = 0.0 if r <= 0.20 else (5.0 * (r - 0.20) if r <= 1.00 else min(500.0, 10.0 + 15.0 * (r - 1.0)))
    return r, xb, int(round(not_e8 * xb / 10_000.0))

def sanitize_json(obj: Any, ctx: str = "root") -> Any:
    if obj is None or isinstance(obj, (bool, int, str)): return obj
    if isinstance(obj, float):
        if not math.isfinite(obj): raise ValueError(f"Non-finite float at {ctx}: {obj!r}")
        return obj
    if isinstance(obj, dict): return {str(k): sanitize_json(v, f"{ctx}.{k}") for k, v in obj.items()}
    if isinstance(obj, (list, tuple)): return [sanitize_json(v, f"{ctx}[{i}]") for i, v in enumerate(obj)]
    raise TypeError(f"Unsupported JSON type at {ctx}: {type(obj).__name__}")
