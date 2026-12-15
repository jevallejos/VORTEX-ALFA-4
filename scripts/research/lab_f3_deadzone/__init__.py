"""Lab Express F3 package: 104h deadzone & 2h warmup offline audit (K_lab_f3 = 6)."""

from __future__ import annotations

M_CUM_PREV = 382
K_LAB_F3 = 6
M_CUM_F3 = M_CUM_PREV + K_LAB_F3  # 388

LAB3_CUTOFF_PULSE_SEQ = 2285
VOLCAP_B1_BPS = 120.0

CUT_ORDER: tuple[str, ...] = ("V3_ONLY", "V40_38H", "V41_EOF_42H", "V42_4H")
DISJOINT_4_SEGMENTS: tuple[str, ...] = (
    "V3_ONLY",
    "V40_38H",
    "V41_PRE_38H",
    "BLIND_NEW_8H",
)
COMBINED_KEY = "COMBINED_DEDUP_104H"
BLIND_KEY = "BLIND_NEW_8H"
