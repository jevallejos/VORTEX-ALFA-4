"""VORTEX-ALFA-4.4 — 88.79h Multi-Agent Forensic Delta Audit Package (K = 0).

SSOT constants, epistemic tags, exact i128 E8 helpers, H43-09 L5 stress model,
and strict finite-JSON sanitizer shared across all 88h delta modules.
"""

from __future__ import annotations

import math
from typing import Any

SCHEMA_VERSION = "lab_v44_88h_delta_v1"
STAGE_LABEL_88H = "STAGE1_EXPLORATORY_88H"
EPISTEMIC_TAG = (
    "STAGE1_EXPLORATORY_88H | K = 0 | M_cum_live = 344 | "
    "t_crit = 4.1806 | promotion_forbidden_lt_432h = True"
)
OFFICIAL_CUT_CLT = "2027-01-11 01:01 CLT"
OFFICIAL_CUT_HOURS = 432.0
NO_TOUCH_PROD_HOST = "sniper-tokio-4"

E8 = 100_000_000
M_CUM_LIVE = 344
T_CRIT_V4 = 4.1806
MEMORY_HIGH_MIB = 832.0
MEMORY_MAX_MIB = 1024.0
MAX_REPORT_BYTES = 28 * 1024

H43_09_FORMULA = (
    "E0=gross_e8-fee_in_e8-funding_e8 (0 exit taker fee); E1=net_e8 (VIP-0 5.5bp exit taker); "
    "ratio=exit_notional_e8/min_exit_l5_e8; extra_bps=0 if ratio<=0.20 else "
    "5*(ratio-0.20) if ratio<=1.00 else min(500,10+15*(ratio-1.0)); "
    "E2=E1-round(exit_notional_e8*extra_bps/10000)."
)


def usd_e8(val_e8: int, digits: int = 4) -> float:
    """Convert exact i128 E8 integer to finite rounded USD float."""
    val = val_e8 / E8
    return round(val, digits) if math.isfinite(val) else 0.0


def eval_h43_09_e2_stress(notional_e8: int, l5_e8: int) -> tuple[float, float, int, bool, bool]:
    """Compute exact H43-09 L5 slippage: (ratio, extra_bps, slip_e8, gt20, gt100)."""
    if notional_e8 <= 0 or l5_e8 <= 0:
        return 0.0, 0.0, 0, False, False
    ratio = notional_e8 / l5_e8
    gt20 = ratio > 0.20
    gt100 = ratio > 1.00
    if not gt20:
        extra_bps = 0.0
    elif not gt100:
        extra_bps = 5.0 * (ratio - 0.20)
    else:
        extra_bps = min(500.0, 10.0 + 15.0 * (ratio - 1.0))
    slip_e8 = int(round(notional_e8 * extra_bps / 10_000.0))
    return ratio, extra_bps, max(0, slip_e8), gt20, gt100


def sanitize_json(obj: Any, ctx: str = "root") -> Any:
    """Recursively validate zero NaN/Inf floats and normalize containers."""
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


__all__ = [
    "E8", "EPISTEMIC_TAG", "H43_09_FORMULA", "MAX_REPORT_BYTES", "MEMORY_HIGH_MIB",
    "MEMORY_MAX_MIB", "M_CUM_LIVE", "NO_TOUCH_PROD_HOST", "OFFICIAL_CUT_CLT",
    "OFFICIAL_CUT_HOURS", "SCHEMA_VERSION", "STAGE_LABEL_88H", "T_CRIT_V4",
    "eval_h43_09_e2_stress", "sanitize_json", "usd_e8",
]
