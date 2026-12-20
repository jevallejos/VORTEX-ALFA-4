"""LAB-FUT-01: Surgical MTM Ceiling Cut package (i128 E8, K=8, Zero-Peeking Track A/B)."""
from __future__ import annotations

SCALE: int = 100_000_000
BPS_DENOM: int = 10_000
BANDS_BPS: tuple[int, ...] = (100, 150, 200, 300)
SURGICAL_POLICIES: tuple[str, ...] = ("POL_B1_RED_60M", "POL_B2_RED_30M")
ALL_POLICIES: tuple[str, ...] = (
    "CTRL_HOLD",
    "POL_A_FULL",
    "POL_B1_RED_60M",
    "POL_B2_RED_30M",
)
L5_REGIMES: tuple[str, ...] = ("L5_Base", "L5_Stress_25", "L5_Hard_50")
THIN_5: frozenset[str] = frozenset(
    {"ALGOUSDT", "EDENUSDT", "PENDLEUSDT", "ENAUSDT", "AAVEUSDT"}
)

K_FUT01: int = 8
M_CUM_BEFORE: int = 399
M_CUM_AFTER: int = 407
M_CUM_V5: int = 6
PRE_V5_MAX_PULSE: int = 4320
PLACEBO_RUNS: int = 500
PLACEBO_SEED: int = 42

DEFAULT_V5_DIR: str = (
    r"D:\Desarrollo\VORTEX-5-EXPERIMENTAL\data_local\audit_v5_s01_62h\vault_v5_s01_120h"
)
DEFAULT_V421_DIR: str = r"data_local\audit_v421_134h\vault_v4_168h"
DEFAULT_V41_DIR: str = r"data_local\audit_v41_eof_final"
DEFAULT_OUT_JSON: str = r"data_local\audit_v421_134h\lab_fut01_mtm_cut.json"
DEFAULT_OUT_MD: str = r"DOCS\LAB_FUT01_MTM_SURGICAL_CUT_REPORT.md"
