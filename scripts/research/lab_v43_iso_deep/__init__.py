"""Track B (V4.3) Anti-IsolatedLiquidation Deep Lab shared integer-E8 contract."""

E8 = 100_000_000
BPS_DENOM = 10_000
NS_PER_SEC = 1_000_000_000
NS_PER_HOUR = 3_600_000_000_000

K_BUDGET_TRACK_B = 8
M_CUM_BEFORE = 391
M_CUM_AFTER = 399
M_CUM_MONDAY_PROJ = 401
OOS_SPLIT_PULSE_TRACK_B = 5890
H1_MAX_PULSE = 2945

CANDIDATE_IDS = (
    "M1_CD_4H", "M1_CD_6H", "M2_CAP_SIDE_4", "M2_CAP_SIDE_3",
    "M3_FAST_DROP_500_15M", "M3_SILENT_GRINDER_945",
    "M4_VET_ZOMBIE_48H_945", "M5_COMBO_CD4H_FAST500",
)
ALL_11_ARMS = (
    "M1_Ref", "M1_CycleV1", "M1_CycleV2", "M1_FortressV3",
    "M3_Ref", "M3_CycleV1", "M3_CycleV2",
    "M4_Ref", "M4_CycleV1", "M4_CycleV2", "M4_FortressV3",
)
COHORT_F3 = ("M1_FortressV3", "M4_FortressV3")
COHORT_DEDUP_EX_V2 = (
    "M1_CycleV1", "M4_CycleV1", "M1_FortressV3", "M4_FortressV3", "M3_CycleV1",
)
COHORT_ALL_CYCLE_FORTRESS = (
    "M1_CycleV1", "M1_CycleV2", "M1_FortressV3",
    "M3_CycleV1", "M3_CycleV2", "M4_CycleV1", "M4_CycleV2", "M4_FortressV3",
)
COHORT_M3 = ("M3_Ref", "M3_CycleV1", "M3_CycleV2")
COHORT_REF = ("M1_Ref", "M3_Ref", "M4_Ref")
COHORT_CYCLE_V1 = ("M1_CycleV1", "M3_CycleV1", "M4_CycleV1")
COHORT_CYCLE_V2 = ("M1_CycleV2", "M3_CycleV2", "M4_CycleV2")
TIERS = ("Tier100", "Tier200", "Tier1000", "Tier2000")
SMALL_TIERS = ("Tier100", "Tier200")
LARGE_TIERS = ("Tier1000", "Tier2000")
FRICTIONS = (("Base", 55), ("Stress_25", 305), ("Stress_50", 555))
