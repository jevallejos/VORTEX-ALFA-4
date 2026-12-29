"""VORTEX-ALFA-4.4 — Offline Lab for M3_11 & M5_HEAVY_17 Defenses (115h SSOT)."""
from __future__ import annotations

import math
from typing import Any

SCHEMA_VERSION, STAGE_LABEL_DEFAULT = "lab_v44_m3m5_defenses_v1", "STAGE1_EXPLORATORY_115H"
OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS = "2027-01-11 01:01 CLT", 432
PROD_HOST_NO_TOUCH, PROMOTION_FORBIDDEN_LT_432H = "sniper-tokio-4", True
M_CUM_LIVE, T_CRIT_344, K_LAB_BD, M_CUM_ADJ, T_CRIT_ADJ_347 = 344, 4.1806, 3, 347, 4.1825
REGIME_SPLIT_PULSE, MAX_REPORT_BYTES = 5327, 28 * 1024
BOOTSTRAP_DRAWS, BOOTSTRAP_BLOCK_H, BOOTSTRAP_SEED = 1000, 6, 44115
PLACEBO_DRAWS, PLACEBO_SEED = 500, 55115

E8, NS_PER_SEC, MIN_NS, HOUR_NS = 100_000_000, 1_000_000_000, 60_000_000_000, 3_600_000_000_000
CLIP_NUM, CLIP_DEN, LEVERAGE_X = 21, 64, 5
MAKER_FEE_BPS, TAKER_FEE_BPS, RT_TAKER_FEE_BPS = 2.0, 5.5, 7.5
LIQ_ADVERSE_BPS, LIQ_MARGIN_BPS, NEAR_LIQ_10PCT_MAE_BPS = 1944.5, 2000.0, 944.5
VAR_EXTREME_PER_SLOT_PCT = 100.0 * CLIP_NUM / (CLIP_DEN * LEVERAGE_X)

REAL_TIERS: tuple[str, ...] = ("Tier100", "Tier200", "Tier1000", "Tier2000")
SMALL_TIERS: tuple[str, ...] = ("Tier100", "Tier200")
LARGE_TIERS: tuple[str, ...] = ("Tier1000", "Tier2000")
TIER_W0_E8: dict[str, int] = {"Tier100": 100 * E8, "Tier200": 200 * E8, "Tier1000": 1000 * E8, "Tier2000": 2000 * E8}
M3_ARMS: tuple[str, ...] = ("M3Ref", "M3CycleV2", "M3TargetV3", "M3Target01", "M3Manual")
M5_ARMS: tuple[str, ...] = ("M5HeavyRef", "M5HeavyCycleV2", "M5HeavyTargetV3", "M5HeavyTarget01", "M5Manual")
M3M5_ARMS: tuple[str, ...] = M3_ARMS + M5_ARMS
CLEAN_ARMS: tuple[str, ...] = ("M3Ref", "M3CycleV2", "M5HeavyRef", "M5HeavyCycleV2")
ARM_VAULT_DIR: dict[str, str] = {
    "M3Ref": "M3_Ref", "M3CycleV2": "M3_CycleV2", "M3TargetV3": "M3_TargetV3", "M3Target01": "M3_Target01", "M3Manual": "M3_Manual",
    "M5HeavyRef": "M5_Heavy_Ref", "M5HeavyCycleV2": "M5_Heavy_CycleV2", "M5HeavyTargetV3": "M5_Heavy_TargetV3",
    "M5HeavyTarget01": "M5_Heavy_Target01", "M5Manual": "M5_Manual",
}
ARM_FAMILY: dict[str, str] = {**{a: "M3" for a in M3_ARMS}, **{a: "M5" for a in M5_ARMS}}
ARM_ROLE: dict[str, str] = {
    "M3Ref": "Ref", "M3CycleV2": "V2", "M3TargetV3": "TargetV3", "M3Target01": "Target01", "M3Manual": "Manual",
    "M5HeavyRef": "Ref", "M5HeavyCycleV2": "V2", "M5HeavyTargetV3": "TargetV3", "M5HeavyTarget01": "Target01", "M5Manual": "Manual",
}
M3_11_SYMS: tuple[str, ...] = ("ADAUSDT", "AVAXUSDT", "DOGEUSDT", "DOTUSDT", "LINKUSDT", "NEARUSDT", "SOLUSDT", "SUIUSDT", "UNIUSDT", "XLMUSDT", "XRPUSDT")
M5_HEAVY_17_SYMS: tuple[str, ...] = M3_11_SYMS + ("AAVEUSDT", "LTCUSDT", "INJUSDT", "HBARUSDT", "APTUSDT", "OPUSDT")
BD_RULES: tuple[str, ...] = ("BASE_CURRENT", "BASE_FLAT_4BP", "BD1_FUNDING_COMP", "BD2_TWO_STEP_ASYM", "BD3_NEARMISS_TIEBREAK", "BD_COMBO_123", "CTRL_SCAR_MINUS2BP")
FILL_TIERS: tuple[str, ...] = ("FILL_OPT", "FILL_BASE", "FILL_PESS")
EPISTEMIC_TAGS: tuple[str, ...] = ("[EMPIRICAL_REAL_115H]", "[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_CAUSAL_1M]", "[MANSKI_BOUNDS]", "[STRESS_SIM_PROXY]", "[INFERENCE]")
RUST_GROUND_TRUTH_REFS: dict[str, str] = {
    "take_profit_sv": "src/domain/arms/m2_steroids_core.rs:64-70,257-266 + src/application/ablation_hooks.rs:28-50",
    "breakeven_decay": "src/application/ablation_pruning_state.rs:17-19 + src/application/ablation_pruning.rs:146-174",
    "l2a_emergency": "src/application/ablation_pruning_state.rs:22,193 + src/application/ablation_pruning.rs:42-57",
    "l2b_chronic": "src/application/ablation_pruning_state.rs:20,23-24 + src/application/ablation_pruning.rs:177-199",
    "isolated_liq_5x": "src/domain/signals/ablation_types.rs:17-20 + src/application/ablation_ledger.rs:241-263",
    "funding_settlement": "src/application/ablation_ledger.rs:223-240 + src/application/ablation_policy.rs:314-335",
    "bz02_near_miss": "src/application/ablation_trade_traj.rs:201-210",
    "fees_vip0": "src/domain/fees.rs:24-31,66-92",
}

def notional_e8(px_e8: int, qty_e8: int) -> int: return (int(px_e8) * int(qty_e8)) // E8
def usd_e8(val_e8: int, digits: int = 4) -> float: return round(int(val_e8) / E8, digits)
def leg_fee_e8(not_e8: int, is_taker: bool) -> int:
    return 0 if not_e8 <= 0 else (int(not_e8) * (55_000 if is_taker else 20_000) + 99_999_999) // 100_000_000

def eval_h43_09_l5_e2(not_e8: int, l5_e8: int) -> tuple[float, float, int, bool, bool]:
    if not_e8 <= 0 or l5_e8 <= 0: return 0.0, 0.0, 0, False, False
    r = not_e8 / l5_e8
    g20, g100 = r > 0.20, r > 1.00
    xb = 0.0 if not g20 else (15.0 * (r - 0.20) / 0.80 if not g100 else 15.0 + 25.0 * (r - 1.0))
    return r, xb, max(0, int(round(not_e8 * xb / 10_000.0))), g20, g100

def sanitize_json(obj: Any) -> Any:
    if isinstance(obj, float):
        if not math.isfinite(obj): raise ValueError(f"Non-finite float rejected: {obj!r}")
        return obj
    if isinstance(obj, dict): return {str(k): sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)): return [sanitize_json(v) for v in obj]
    return obj
