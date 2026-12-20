"""VORTEX-ALFA-4.2.1 118.6h K=0 forensic audit & IsolatedLiquidation mining."""

SCALE_E8 = 100_000_000

ARMS_11 = (
    "M1_Ref", "M1_CycleV1", "M1_CycleV2", "M1_FortressV3",
    "M3_Ref", "M3_CycleV1", "M3_CycleV2",
    "M4_Ref", "M4_CycleV1", "M4_CycleV2", "M4_FortressV3",
)
TIERS_4 = ("Tier100", "Tier200", "Tier1000", "Tier2000")
TIER_W0_E8 = {
    "Tier100": 100 * SCALE_E8,
    "Tier200": 200 * SCALE_E8,
    "Tier1000": 1000 * SCALE_E8,
    "Tier2000": 2000 * SCALE_E8,
}

F3_ARMS = ("M1_FortressV3", "M4_FortressV3")
CYCLE_V1_ARMS = ("M1_CycleV1", "M3_CycleV1", "M4_CycleV1")
CYCLE_V2_ARMS = ("M1_CycleV2", "M3_CycleV2", "M4_CycleV2")
REF_ARMS = ("M1_Ref", "M3_Ref", "M4_Ref")
M3_ARMS = ("M3_Ref", "M3_CycleV1", "M3_CycleV2")
DEDUP_EX_V2_ARMS = tuple(a for a in ARMS_11 if a not in CYCLE_V2_ARMS)
CYCLE_FORTRESS_ARMS = tuple(a for a in ARMS_11 if a not in REF_ARMS)

TRACK_A_SPLIT_PULSE = 4320
TRACK_B_SPLIT_PULSE = 5890
K_BUDGET_SPENT = 0
M_CUM_RESEARCH_UNTOUCHED = 399
TAGS = (
    "[EMPIRICAL_REAL_118H]",
    "[DIAGNOSTIC_K0_CAUSAL]",
    "[MANSKI_CENSORED_BOUNDS]",
)
