"""Shared integer-E8 contract, SCAR-LOCK budgets, and utilities for 168.00h EOF audit."""
from __future__ import annotations

import hashlib, json, math, os, statistics
from typing import Any

SCALE_E8 = E8 = 100_000_000
BPS_DENOM = 10_000
NS_PER_SEC = 1_000_000_000
NS_PER_MIN = 60 * NS_PER_SEC
NS_PER_HOUR = 3600 * NS_PER_SEC

M_CUM_LIVE, M_CUM_PREV = 329, 413
K_TRACK_A, M_CUM_AFTER_1A = 2, 415
K_TRACK_B_BLIND, M_CUM_AFTER_1B = 1, 416
K_CYCLES, M_CUM_POST_EOF = 5, 421
TRACK_A_SPLIT_PULSE, TRACK_B_SPLIT_PULSE, HALF_SPLIT_PULSE = 4320, 5890, 5040
NEFF_WINDOW_900S_NS, NEFF_WINDOW_1800S_NS = 900 * NS_PER_SEC, 1800 * NS_PER_SEC

ALL_11_ARMS = (
    "M1_Ref", "M1_CycleV1", "M1_CycleV2", "M1_FortressV3",
    "M3_Ref", "M3_CycleV1", "M3_CycleV2",
    "M4_Ref", "M4_CycleV1", "M4_CycleV2", "M4_FortressV3",
)
ARM_COMPACT_TO_DIR = {a.replace("_", "").lower(): a for a in ALL_11_ARMS}
TIERS_4 = ("Tier100", "Tier200", "Tier1000", "Tier2000")
SMALL_TIERS, LARGE_TIERS = ("Tier100", "Tier200"), ("Tier1000", "Tier2000")
TIER_W0_E8 = {t: int(t[4:]) * SCALE_E8 for t in TIERS_4}
COHORT_F3 = ("M1_FortressV3", "M4_FortressV3")
COHORT_DEDUP_EX_V2 = ("M1_CycleV1", "M4_CycleV1", "M1_FortressV3", "M4_FortressV3", "M3_CycleV1")
COHORT_ALL_CF = ("M1_CycleV1", "M1_CycleV2", "M1_FortressV3", "M3_CycleV1", "M3_CycleV2", "M4_CycleV1", "M4_CycleV2", "M4_FortressV3")
COHORT_M3, COHORT_REF = ("M3_Ref", "M3_CycleV1", "M3_CycleV2"), ("M1_Ref", "M3_Ref", "M4_Ref")
CYCLE_V1_ARMS, CYCLE_V2_ARMS = ("M1_CycleV1", "M3_CycleV1", "M4_CycleV1"), ("M1_CycleV2", "M3_CycleV2", "M4_CycleV2")

STANDARD_12 = ("ADAUSDT", "AVAXUSDT", "DOGEUSDT", "DOTUSDT", "LINKUSDT", "NEARUSDT", "PENDLEUSDT", "SOLUSDT", "SUIUSDT", "UNIUSDT", "XLMUSDT", "XRPUSDT")
M3_11_SYMS = tuple(s for s in STANDARD_12 if s != "PENDLEUSDT")
V5_L5_MEDIANS_USD = {"ALGOUSDT": 95.0, "PENDLEUSDT": 358.54, "EDENUSDT": 791.0, "ENAUSDT": 1393.0, "AAVEUSDT": 5188.62, "DOTUSDT": 5808.0, "STRKUSDT": 5950.0}
THIN_5_SYMS = ("ALGOUSDT", "PENDLEUSDT", "EDENUSDT", "ENAUSDT", "AAVEUSDT")
FRICTIONS, MAKER_BPS_X10 = (("Base", 55), ("Stress_25", 305), ("Stress_50", 555)), 20

def div_trunc(num: int, den: int) -> int:
    """Truncated integer division toward zero matching Rust i128 `/`."""
    if den == 0: raise ZeroDivisionError("division by zero in div_trunc")
    q = abs(int(num)) // abs(int(den))
    return -q if ((num < 0) ^ (den < 0)) else q

def check_e8_drift(w0_e8: int, wallet_e8: int, vault_locked_e8: int, realized_net_e8: int) -> int:
    """Exact E8 identity: (wallet + vault_locked) - (W0 + realized_net) == 0."""
    return (int(wallet_e8) + int(vault_locked_e8)) - (int(w0_e8) + int(realized_net_e8))

def holm_t_crit(m_cum: int, alpha: float = 0.01) -> float:
    """Two-sided Holm/Bonferroni z_crit = Phi^-1(1 - alpha / (2 * M_cum))."""
    return round(float(statistics.NormalDist().inv_cdf(1.0 - float(alpha) / (2.0 * float(max(1, int(m_cum)))))), 4)

def e8_to_usd(val_e8: int) -> float:
    return round(float(val_e8) / float(SCALE_E8), 4)

def norm_arm(raw: Any) -> str:
    return ARM_COMPACT_TO_DIR.get(str(raw).strip().replace("_", "").replace("-", "").lower(), str(raw).strip())

def norm_tier(raw: Any) -> str:
    if isinstance(raw, int): return f"Tier{raw}"
    s = str(raw).strip()
    return f"Tier{s}" if s.isdigit() else (f"Tier{s[4:].lstrip('_')}" if s.lower().startswith("tier") else s)

def norm_side(raw: Any) -> str:
    s = str(raw).strip().lower()
    return "Long" if s in ("long", "buy", "b", "1") else ("Short" if s in ("short", "sell", "s", "-1") else str(raw).strip())

def count_non_finite(obj: Any) -> int:
    cnt, stk = 0, [obj]
    while stk:
        cur = stk.pop()
        if isinstance(cur, float): cnt += int(not math.isfinite(cur))
        elif isinstance(cur, dict):
            for k, v in cur.items(): stk.extend((k, v))
        elif isinstance(cur, (list, tuple, set, frozenset)): stk.extend(cur)
    return cnt

def canonical_json_bytes(obj: Any) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""): h.update(chunk)
    return h.hexdigest()

def write_lf_utf8(path: str, text: str) -> bytes:
    parent = os.path.dirname(os.path.abspath(path))
    if parent: os.makedirs(parent, exist_ok=True)
    raw = text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
    with open(path, "wb") as fh: fh.write(raw)
    return raw
