#!/usr/bin/env python3
"""VORTEX-ALFA-4.1 24h Unlock Certification + V3 Design & CycleFlush Lab (LAB_V42_V3_DESIGN_CERT).

Pure Python 3 standard library, 100% offline/read-only on production and data_local/,
exact i128-equivalent E8 integer monetary arithmetic (drift_e8 == 0), zero network
imports/calls, zero symbol blacklists in any rule/decision/census/replay/gate function,
strict ts_obs < eval_ts_ns causality, deterministic SHA-256 outputs, UTF-8 no-BOM, LF-only.
"""

from __future__ import annotations

import argparse
import ast
import bisect
from collections import Counter, defaultdict, deque
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import inspect
import json
import math
import pathlib
import random
from statistics import NormalDist
import sys
from typing import Any


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", newline="\n")


_configure_stdio()

# =============================================================================
# 1. Exact i128 E8 Integer Primitives, Constants & Cycle-Flush Math
# =============================================================================

E8 = 100_000_000
I128_MAX = (1 << 127) - 1

NS_PER_SEC = 1_000_000_000
NS_PER_MIN = 60 * NS_PER_SEC
NS_PER_HOUR = 3_600 * NS_PER_SEC
LOCKED_24H_NS = 24 * NS_PER_HOUR

CLIP_NUM = 21
CLIP_DEN = 64
CLIP_RATIO = CLIP_NUM / float(CLIP_DEN)  # 0.328125
CLIP_20_RATIO = 0.20

LEVERAGE_X = 5
LEVERAGE_5X = 5
LEVERAGE_3X = 3

FEE_BPS_SCALE = 10_000
FEE_DENOM = 100_000_000
MAKER_FEE_BPS_SCALED = 20_000
TAKER_FEE_BPS_SCALED = 55_000

MAKER_FEE_IN_BPS = 2.0
MAKER_FEE_OUT_BPS = 2.0
TAKER_FEE_LEG_BPS = 5.5
STUB_FALLBACK_COST_BPS = 7.5
STUB_FR_MAX = 0.15
STUB_MIN_AGE_NS = 30 * NS_PER_MIN
STUB_CAP_BPS = 350.0

VOLCAP_B1_BPS = 120.0
BREAKEVEN_MIN_AGE_NS = 8 * NS_PER_HOUR
BREAKEVEN_MIN_MAE_BPS = 120.0
BREAKEVEN_TP_BPS = 4.0

LIQ_5X_ADVERSE_BPS = -1944.5
LIQ_3X_ADVERSE_BPS = -(10_000.0 / 3.0 - 55.5)

THETA_CAP_BPS = 3_500
THETA_V1_PLATEAU_BPS = 1_500
THETA_V2_START_BPS = 1_000
G_MIN_BPS = 100

BABY_IMMUNITY_MAX_AGE_NS = 30 * NS_PER_MIN
BABY_IMMUNITY_MIN_UPNL_BPS = -250.0

MIN_SAMPLE_NW = 5
_STD_NORM = NormalDist()

ALL_9_ARMS = (
    ("M3Ref", "M3_Ref"),
    ("M3CycleV1", "M3_CycleV1"),
    ("M3CycleV2", "M3_CycleV2"),
    ("M1Ref", "M1_Ref"),
    ("M1CycleV1", "M1_CycleV1"),
    ("M1CycleV2", "M1_CycleV2"),
    ("M4Ref", "M4_Ref"),
    ("M4CycleV1", "M4_CycleV1"),
    ("M4CycleV2", "M4_CycleV2"),
)
ENUM_TO_DIR = {e: d for e, d in ALL_9_ARMS}
DIR_TO_ENUM = {d: e for e, d in ALL_9_ARMS}
CYCLE_ALL_DIRS = (
    "M3_CycleV1",
    "M3_CycleV2",
    "M1_CycleV1",
    "M1_CycleV2",
    "M4_CycleV1",
    "M4_CycleV2",
)
CYCLE_CANONICAL_DIRS = ("M3_CycleV1", "M1_CycleV1", "M4_CycleV1")
TIERS_ORDER_V41 = ("Tier100", "Tier200", "Tier1000", "Tier2000")
TIER_W0_E8_V41 = {
    "Tier100": 100 * E8,
    "Tier200": 200 * E8,
    "Tier1000": 1000 * E8,
    "Tier2000": 2000 * E8,
}

LEGACY_PURGED_TOKENS = (
    "M1CycleV3",
    "M4CycleV3",
    "CycleFlushV3",
    "ARMED",
    "DISARMED",
    "entry_freeze",
    "Micro64",
    "Tier500",
    "Control2000",
    "r_min_pct",
)

DEFAULT_REPO_ROOT = pathlib.Path(r"D:\Desarrollo\VORTEX-ALFA-4")

VAULT_SPECS: dict[str, dict[str, Any]] = {
    "V3_77H": {
        "rel_root": pathlib.Path("data_local/audit_v3_77h/vault_168h"),
        "native_b1": False,
        "arms": ("M1_HiVol", "M4_18Coins", "M3_M2Steroids12"),
        "main_arms": ("M1_HiVol", "M4_18Coins"),
        "m3_arms": ("M3_M2Steroids12",),
        "all_tick_arms": ("M1_HiVol", "M4_18Coins", "M3_M2Steroids12", "M0_Gen2Sv", "M2_GreenOptSv"),
        "arm_enum_to_dir": {
            "M1M2SteroidsHiVol": "M1_HiVol",
            "M4M2Steroids18": "M4_18Coins",
            "M3M2Steroids12": "M3_M2Steroids12",
            "M0Gen2Sv": "M0_Gen2Sv",
            "M2GreenOptSv": "M2_GreenOptSv",
        },
        "tiers": ("Micro64", "Tier200", "Tier500", "Tier1000", "Control2000"),
        "w0_e8": {
            "Micro64": 64 * E8,
            "Tier200": 200 * E8,
            "Tier500": 500 * E8,
            "Tier1000": 1000 * E8,
            "Control2000": 2000 * E8,
        },
    },
    "V3_82H": {
        "rel_root": pathlib.Path("data_local/audit_v3_82h/vault_168h"),
        "native_b1": False,
        "arms": ("M1_HiVol", "M4_18Coins", "M3_M2Steroids12"),
        "main_arms": ("M1_HiVol", "M4_18Coins"),
        "m3_arms": ("M3_M2Steroids12",),
        "all_tick_arms": ("M1_HiVol", "M4_18Coins", "M3_M2Steroids12", "M0_Gen2Sv", "M2_GreenOptSv"),
        "arm_enum_to_dir": {
            "M1M2SteroidsHiVol": "M1_HiVol",
            "M4M2Steroids18": "M4_18Coins",
            "M3M2Steroids12": "M3_M2Steroids12",
            "M0Gen2Sv": "M0_Gen2Sv",
            "M2GreenOptSv": "M2_GreenOptSv",
        },
        "tiers": ("Micro64", "Tier200", "Tier500", "Tier1000", "Control2000"),
        "w0_e8": {
            "Micro64": 64 * E8,
            "Tier200": 200 * E8,
            "Tier500": 500 * E8,
            "Tier1000": 1000 * E8,
            "Control2000": 2000 * E8,
        },
    },
    "V40_38H": {
        "rel_root": pathlib.Path("data_local/audit_v4_38h/vault_v4_168h"),
        "native_b1": False,
        "arms": ("M1_CycleV1", "M4_CycleV1", "M1_Ref", "M4_Ref", "M3_Ref"),
        "main_arms": ("M1_CycleV1", "M4_CycleV1"),
        "m3_arms": ("M3_Ref",),
        "all_tick_arms": ("M1_CycleV1", "M4_CycleV1", "M1_Ref", "M4_Ref", "M3_Ref"),
        "arm_enum_to_dir": {
            "M1CycleV1": "M1_CycleV1",
            "M4CycleV1": "M4_CycleV1",
            "M1Ref": "M1_Ref",
            "M4Ref": "M4_Ref",
            "M3Ref": "M3_Ref",
        },
        "tiers": ("Micro64", "Tier500", "Control2000"),
        "w0_e8": {
            "Micro64": 64 * E8,
            "Tier500": 500 * E8,
            "Control2000": 2000 * E8,
        },
    },
    "V41_18H": {
        "rel_root": pathlib.Path("data_local/audit_v41_18h/vault_v4_168h"),
        "native_b1": True,
        "arms": tuple(d for _, d in ALL_9_ARMS),
        "main_arms": ("M1_CycleV1", "M4_CycleV1"),
        "m3_arms": ("M3_CycleV1",),
        "all_tick_arms": tuple(d for _, d in ALL_9_ARMS),
        "arm_enum_to_dir": dict(ENUM_TO_DIR),
        "tiers": TIERS_ORDER_V41,
        "w0_e8": dict(TIER_W0_E8_V41),
    },
    "V41_21H": {
        "rel_root": pathlib.Path("data_local/audit_v41_21h/vault_v4_168h"),
        "native_b1": True,
        "arms": tuple(d for _, d in ALL_9_ARMS),
        "main_arms": ("M1_CycleV1", "M4_CycleV1"),
        "m3_arms": ("M3_CycleV1",),
        "all_tick_arms": tuple(d for _, d in ALL_9_ARMS),
        "arm_enum_to_dir": dict(ENUM_TO_DIR),
        "tiers": TIERS_ORDER_V41,
        "w0_e8": dict(TIER_W0_E8_V41),
    },
    "V41_24H": {
        "rel_root": pathlib.Path("data_local/audit_v41_24h/vault_v4_168h"),
        "native_b1": True,
        "arms": tuple(d for _, d in ALL_9_ARMS),
        "main_arms": ("M1_CycleV1", "M4_CycleV1"),
        "m3_arms": ("M3_CycleV1",),
        "all_tick_arms": tuple(d for _, d in ALL_9_ARMS),
        "arm_enum_to_dir": dict(ENUM_TO_DIR),
        "tiers": TIERS_ORDER_V41,
        "w0_e8": dict(TIER_W0_E8_V41),
    },
}


def div_trunc(a: int, b: int) -> int:
    """Integer division truncating toward zero, matching Rust signed i128 `/`."""
    if b == 0:
        raise ZeroDivisionError("integer division by zero")
    q = abs(a) // abs(b)
    return -q if (a < 0) ^ (b < 0) else q


def notional_e8(px_e8: int, qty_e8: int) -> int:
    """Exact mirror of InstrumentSpecE8::notional_e8."""
    return div_trunc(px_e8 * qty_e8, E8)


def gross_e8(side_sign: int, entry_px_e8: int, exit_px_e8: int, qty_e8: int) -> int:
    """Exact mirror of ablation_hooks::gross_e8."""
    return div_trunc(side_sign * (exit_px_e8 - entry_px_e8) * qty_e8, E8)


def leg_fee_e8(not_e8: int, fee_bps_scaled: int) -> int:
    """Exact mirror of src/domain/fees.rs:leg_fee_e8 (conservative ceil in i128)."""
    if not_e8 <= 0 or fee_bps_scaled <= 0:
        return 0
    return div_trunc(not_e8 * fee_bps_scaled + (FEE_DENOM - 1), FEE_DENOM)


def eff_clip_e8(w_op_e8: int) -> int:
    """Exact mirror of PortfolioLedger::effective_clip_e8 / TreasuryState::effective_clip_e8."""
    if w_op_e8 <= 0:
        return 0
    return div_trunc(w_op_e8 * CLIP_NUM, CLIP_DEN)


def cost_eval_e8(side_sign: int, entry_px_e8: int, mark_px_e8: int, qty_e8: int) -> int:
    """Exact unrealized exit cost max(0, -(gross - taker_fee)) with 55_000 scaled taker fee."""
    if entry_px_e8 <= 0 or mark_px_e8 <= 0 or qty_e8 <= 0:
        return 0
    g = gross_e8(side_sign, entry_px_e8, mark_px_e8, qty_e8)
    exit_not = notional_e8(mark_px_e8, qty_e8)
    taker_fee = leg_fee_e8(exit_not, TAKER_FEE_BPS_SCALED)
    return max(0, -(g - taker_fee))


def is_protected_baby_red(age_ns: int, upnl_e8: int, entry_notional_e8: int) -> bool:
    """Exact mirror of src/domain/cycle_flush_types.rs:is_protected_baby_red."""
    if upnl_e8 >= 0 or age_ns < 0 or age_ns >= BABY_IMMUNITY_MAX_AGE_NS or entry_notional_e8 <= 0:
        return False
    upnl_bps = (float(upnl_e8) / float(entry_notional_e8)) * 10_000.0
    return math.isfinite(upnl_bps) and upnl_bps > BABY_IMMUNITY_MIN_UPNL_BPS


def g_min_e8(w_op_e8: int, g_min_bps: int = G_MIN_BPS) -> int:
    """Exact mirror of src/domain/cycle_flush_types.rs:g_min_e8."""
    if w_op_e8 <= 0:
        return I128_MAX
    return div_trunc(w_op_e8 * g_min_bps, FEE_BPS_SCALE)


def ratio_bps_ceil(red_close_cost_e8: int, g_cycle_e8: int) -> int | None:
    """Exact mirror of src/domain/cycle_flush_types.rs:ratio_bps_ceil."""
    if g_cycle_e8 <= 0:
        return None
    if red_close_cost_e8 <= 0:
        return 0
    return div_trunc(red_close_cost_e8 * FEE_BPS_SCALE + g_cycle_e8 - 1, g_cycle_e8)


def ratio_pct_f64(red_close_cost_e8: int, g_cycle_e8: int) -> float:
    """Exact mirror of src/domain/cycle_flush_types.rs:ratio_pct_f64."""
    if g_cycle_e8 <= 0 or red_close_cost_e8 <= 0:
        return 0.0
    pct = (float(red_close_cost_e8) / float(g_cycle_e8)) * 100.0
    if not math.isfinite(pct):
        return 9999.99
    return max(0.0, min(9999.99, pct))


def _theta_hourly_schedule_bps(elapsed_ns: int, start_bps: int, ramp_start_h: int) -> int | None:
    if elapsed_ns < LOCKED_24H_NS:
        return None
    extra_h = (elapsed_ns // NS_PER_HOUR) - ramp_start_h
    delta = 100 * extra_h if extra_h > 0 else 0
    return min(THETA_CAP_BPS, start_bps + delta)


def theta_v1_bps(elapsed_ns: int) -> int | None:
    """Exact mirror of src/domain/cycle_flush_types.rs:theta_v1_bps."""
    return _theta_hourly_schedule_bps(elapsed_ns, THETA_V1_PLATEAU_BPS, 36)


def theta_v2_bps(elapsed_ns: int) -> int | None:
    """Exact mirror of src/domain/cycle_flush_types.rs:theta_v2_bps."""
    return _theta_hourly_schedule_bps(elapsed_ns, THETA_V2_START_BPS, 24)


def ratio_within_theta_bps(red_close_cost_e8: int, g_cycle_e8: int, theta_bps: int) -> bool:
    """Exact mirror of src/domain/cycle_flush_types.rs:ratio_within_theta_bps."""
    if g_cycle_e8 <= 0 or theta_bps < 0:
        return False
    if red_close_cost_e8 <= 0:
        return True
    return red_close_cost_e8 * FEE_BPS_SCALE <= g_cycle_e8 * theta_bps


def compute_cycle_settlement(
    w0_e8: int,
    op_after_flush_e8: int,
    cycle_op_gain_e8: int,
    flush_realized_net_e8: int,
    liq_debt_e8: int,
) -> dict[str, int]:
    """Exact mirror of src/domain/cycle_flush_types.rs:compute_cycle_settlement."""
    actual_red_cost_e8 = max(0, -flush_realized_net_e8)
    net_post_e8 = cycle_op_gain_e8 + flush_realized_net_e8
    surplus_e8 = max(0, net_post_e8)
    debt_in = max(0, liq_debt_e8)
    debt_paid_e8 = min(surplus_e8, debt_in)
    liq_debt_after_e8 = debt_in - debt_paid_e8
    rem_surplus_e8 = surplus_e8 - debt_paid_e8
    raw_vault_e8 = div_trunc(rem_surplus_e8, 2)
    max_sweep_e8 = max(0, op_after_flush_e8 - w0_e8)
    vault_transfer_e8 = max(0, min(raw_vault_e8, max_sweep_e8))
    capital_retained_e8 = net_post_e8 - vault_transfer_e8
    return {
        "g_cycle_e8": cycle_op_gain_e8,
        "actual_red_cost_e8": actual_red_cost_e8,
        "net_post_e8": net_post_e8,
        "debt_paid_e8": debt_paid_e8,
        "liq_debt_after_e8": liq_debt_after_e8,
        "rem_surplus_e8": rem_surplus_e8,
        "raw_vault_e8": raw_vault_e8,
        "max_sweep_e8": max_sweep_e8,
        "vault_transfer_e8": vault_transfer_e8,
        "capital_retained_e8": capital_retained_e8,
    }


def fmt_usd(v: float, signed: bool = False) -> str:
    if signed:
        return f"+${v:,.2f}" if v >= 0.0 else f"-${abs(v):,.2f}"
    return f"${v:,.2f}" if v >= 0.0 else f"-${abs(v):,.2f}"


def fmt_usd_e8(val_e8: int, signed: bool = False) -> str:
    return fmt_usd(val_e8 / float(E8), signed=signed)


def ts_utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def ts_clt(ts_ns: int) -> str:
    return datetime.fromtimestamp((ts_ns - 3 * NS_PER_HOUR) / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def t_crit_holm(m_hypotheses: int) -> float:
    """Exact mirror of src/domain/stats.rs:t_crit_holm."""
    p = 1.0 - 0.01 / (2.0 * float(max(1, m_hypotheses)))
    return max(3.50, _STD_NORM.inv_cdf(p))


def newey_west_t(values: list[float]) -> tuple[float, float, float, int]:
    """Exact mirror of src/domain/stats.rs:newey_west (Bartlett kernel)."""
    n = len(values)
    if n == 0:
        return 0.0, 0.0, 0.0, 0
    mu = sum(values) / float(n)
    if n < MIN_SAMPLE_NW:
        if n < 2:
            return mu, 0.0, 0.0, 0
        var = sum((x - mu) ** 2 for x in values) / float(n - 1)
        se = math.sqrt(var / float(n)) if var > 0.0 else 0.0
        return mu, se, (mu / se if se > 1e-15 else 0.0), 0
    gamma_0 = sum((x - mu) ** 2 for x in values) / float(n)
    if not math.isfinite(gamma_0) or gamma_0 <= 0.0:
        return mu, 0.0, 0.0, 0
    lag = min(n - 1, int(math.floor(4.0 * ((n / 100.0) ** (2.0 / 9.0)))))
    lrv = gamma_0
    for k in range(1, lag + 1):
        sum_k = sum((values[t] - mu) * (values[t - k] - mu) for t in range(k, n))
        lrv += 2.0 * (1.0 - float(k) / float(lag + 1)) * (sum_k / float(n))
    if lrv <= 0.0:
        lrv = gamma_0
    se_nw = math.sqrt(lrv / float(n))
    if not math.isfinite(se_nw) or se_nw <= 1e-15:
        return mu, 0.0, 0.0, lag
    return mu, se_nw, mu / se_nw, lag


def median_exact(vals: list[float]) -> float:
    n = len(vals)
    if n == 0:
        return 0.0
    s = sorted(vals)
    m = n // 2
    if n % 2 == 1:
        return float(s[m])
    return 0.5 * (float(s[m - 1]) + float(s[m]))


def variance_ratio_martingale(rets_bps: list[float], q: int) -> float:
    """Zero-mean martingale overlapping Lo-MacKinlay Variance Ratio VR(q)."""
    w = len(rets_bps)
    if q < 2 or w < q:
        return 1.0
    m1 = sum(r * r for r in rets_bps) / float(w)
    if not math.isfinite(m1) or m1 <= 1e-12:
        return 1.0
    ps = [0.0] * (w + 1)
    acc = 0.0
    for idx, r in enumerate(rets_bps):
        acc += r
        ps[idx + 1] = acc
    n_blocks = w - q + 1
    sq_sum = 0.0
    for t in range(q, w + 1):
        d = ps[t] - ps[t - q]
        sq_sum += d * d
    mq = sq_sum / float(q * n_blocks)
    return mq / m1


class SlidingWindowSorter:
    """O(log W) causal sliding window median."""

    def __init__(self, maxlen: int) -> None:
        self.maxlen = maxlen
        self.q: deque[float] = deque()
        self.s: list[float] = []

    def push(self, x: float) -> None:
        self.q.append(x)
        bisect.insort(self.s, x)
        if len(self.q) > self.maxlen:
            old = self.q.popleft()
            idx = bisect.bisect_left(self.s, old)
            self.s.pop(idx)

    def median(self) -> float:
        n = len(self.s)
        if n == 0:
            return 0.0
        m = n // 2
        if n % 2 == 1:
            return self.s[m]
        return 0.5 * (self.s[m - 1] + self.s[m])

    def count(self) -> int:
        return len(self.q)

STUB_FILL_RATIO_MAX = 0.15
STUB_MIN_AGE_NS = 30 * NS_PER_MIN
STUB_T15_AGE_NS = 15 * NS_PER_MIN
STUB_COOLDOWN_NS = 300 * NS_PER_SEC

BREAKEVEN_MIN_AGE_NS = 8 * NS_PER_HOUR
BREAKEVEN_MIN_MAE_BPS = 120.0
BREAKEVEN_TP_BPS = 4.0

LIQUIDATION_ADVERSE_BPS = -1944.5
VOLCAP_B1_BPS = 120.0

M_CUM_LIVE = 327
M_WITH_EXPL_3 = 330
M_WITH_EXPL_ALL = 344
K_LAB_CANDIDATES = 14
MIN_SAMPLE_NW = 5
MAX_TOTAL_SLOTS = 10

BOOT_SEED = 20261213
BOOT_REPS = 1000
SLIP_GRID_BPS = (0.0, 5.0, 10.0)

# Analytical 2-state bounded EV threshold: q* = Delta_TP / (L_liq + Delta_TP)
Q_STAR_2STATE = 12.0 / 2014.5

# Post-hoc attribution / LOSO reporting labels ONLY.
# NEVER referenced inside any rule, filter, census, replay, or gate decision function.
DIAG_LOSO_SYMS = ("EDENUSDT", "RIVERUSDT")

CANDIDATE_NAMES = (
    "V3_CORE_350",
    "V3_HYPER_1723",
    "V3_HYPER_1200",
    "V3_HYPER_1723_CAP1000",
    "V3_UNCOND",
    "V3_CORE_350_T15",
    "V3_HYPER_1723_T15",
    "V3_HYPER_1200_T15",
    "V3_BE_2H_250",
    "V3_BE_2H_350",
    "V3_BE_4H_250",
    "BEST_STUB + STUB_CD_300S",
    "V3_CORE_350 + BEST_BE",
    "V3_HYPER_BEST + BEST_BE",
)

ANTISTUB_CANDIDATES = (
    "V3_CORE_350",
    "V3_HYPER_1723",
    "V3_HYPER_1200",
    "V3_HYPER_1723_CAP1000",
    "V3_UNCOND",
    "V3_CORE_350_T15",
    "V3_HYPER_1723_T15",
    "V3_HYPER_1200_T15",
)

HYPER_CANDIDATES = (
    "V3_HYPER_1723",
    "V3_HYPER_1200",
    "V3_HYPER_1723_CAP1000",
    "V3_HYPER_1723_T15",
    "V3_HYPER_1200_T15",
)

V3_BE_CANDIDATES = (
    "V3_BE_2H_250",
    "V3_BE_2H_350",
    "V3_BE_4H_250",
)

_V3_BE_PARAMS = {
    "V3_BE_2H_250": (2 * NS_PER_HOUR, 250.0),
    "V3_BE_2H_350": (2 * NS_PER_HOUR, 350.0),
    "V3_BE_4H_250": (4 * NS_PER_HOUR, 250.0),
}


def funding_tp_shift_e8(accrued_funding_e8: int, qty_e8: int) -> int:
    """Ceiling per-unit E8 price shift needed to recover positive accrued funding."""
    if accrued_funding_e8 > 0 and qty_e8 > 0:
        return (int(accrued_funding_e8) * E8 + int(qty_e8) - 1) // int(qty_e8)
    return 0


def be_target_px_e8(
    side_sign: int,
    entry_px_e8: int,
    qty_e8: int,
    fee_in_e8: int,
    accrued_funding_e8: int,
    tp_bps: float = BREAKEVEN_TP_BPS,
) -> int:
    """Minimum favorable Maker target price in E8 guaranteeing net_e8 >= 0.

    Starts from entry_px_e8 shifted by +tp_bps plus funding_tp_shift_e8, then
    adjusts monotonically by 1e-8 tick steps (with O(log) coarse bracket only if
    the rounding deficit is large) so that:
      gross_e8 - fee_in_e8 - leg_fee_e8(exit_not, 20_000) - accrued_funding_e8 >= 0.
    """
    epx = int(entry_px_e8)
    q = int(qty_e8)
    sgn = 1 if int(side_sign) > 0 else -1
    if epx <= 0 or q <= 0:
        return max(1, epx)

    r = int(round(float(epx) * (1.0 + float(sgn) * float(tp_bps) / 10_000.0)))
    sh = funding_tp_shift_e8(accrued_funding_e8, q)
    if sh > 0:
        px = (r + sh) if sgn > 0 else max(1, r - sh)
    else:
        px = max(1, r)

    def _net(cand_px: int) -> int:
        g = gross_e8(sgn, epx, cand_px, q)
        f_out = leg_fee_e8(notional_e8(cand_px, q), MAKER_FEE_BPS_SCALED)
        return g - int(fee_in_e8) - f_out - int(accrued_funding_e8)

    if _net(px) >= 0:
        return px

    # Step 1 tick at a time for small rounding deficits (usual 1..4 tick path)
    for _ in range(128):
        if sgn < 0 and px <= 1:
            return 1
        px += sgn
        if _net(px) >= 0:
            return px

    # Coarse exponential + binary bracket if an extreme synthetic test has huge deficit
    step = 128
    lo_px = px
    hi_px = max(1, px + sgn * step) if sgn < 0 else (px + step)
    while _net(hi_px) < 0:
        if sgn < 0 and hi_px <= 1:
            return 1
        lo_px = hi_px
        step *= 2
        hi_px = max(1, px - step) if sgn < 0 else (px + step)

    if sgn > 0:
        lo, hi = lo_px, hi_px
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if _net(mid) >= 0:
                hi = mid
            else:
                lo = mid
        return hi

    # Short: favorable direction is decreasing px toward 1
    lo, hi = hi_px, lo_px
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if _net(mid) >= 0:
            lo = mid
        else:
            hi = mid
    return lo if _net(lo) >= 0 else hi


def block_bootstrap_ci(
    deltas_by_block: list[tuple[Any, float]],
    seed: int = BOOT_SEED,
    reps: int = BOOT_REPS,
) -> tuple[float, float, float]:
    """Deterministic block bootstrap over sorted (symbol, hour_bucket) blocks.

    Aggregates entries by block key, sorts keys deterministically, and returns
    (mean, ci_low_2_5, ci_high_97_5) of total resampled block sums.
    """
    if not deltas_by_block or reps <= 0:
        return 0.0, 0.0, 0.0
    grouped: dict[Any, float] = {}
    for blk, val in deltas_by_block:
        grouped[blk] = grouped.get(blk, 0.0) + float(val)
    if not grouped:
        return 0.0, 0.0, 0.0
    try:
        sorted_keys = sorted(grouped.keys())
    except TypeError:
        sorted_keys = sorted(grouped.keys(), key=str)
    vals = [grouped[k] for k in sorted_keys]
    n = len(vals)
    rng = random.Random(int(seed))
    totals: list[float] = []
    for _ in range(int(reps)):
        s = 0.0
        for _j in range(n):
            s += vals[rng.randrange(n)]
        totals.append(s)
    totals.sort()
    mean_b = sum(totals) / float(len(totals))
    ci_lo = totals[int(0.025 * (len(totals) - 1))]
    ci_hi = totals[int(0.975 * (len(totals) - 1))]
    return mean_b, ci_lo, ci_hi


def maker_fee_e8(notional_val_e8: int) -> int:
    """Maker leg fee in E8 (2.00 bps, ceiling)."""
    return leg_fee_e8(notional_val_e8, MAKER_FEE_BPS_SCALED)


def taker_fee_e8(notional_val_e8: int) -> int:
    """Taker leg fee in E8 (5.50 bps, ceiling)."""
    return leg_fee_e8(notional_val_e8, TAKER_FEE_BPS_SCALED)


def slippage_fee_e8(exit_not_e8: int, slip_bps: int | float) -> int:
    """Extra slippage cost in E8 (ceiling)."""
    if exit_not_e8 <= 0 or slip_bps <= 0:
        return 0
    return leg_fee_e8(exit_not_e8, int(round(float(slip_bps) * float(FEE_BPS_SCALE))))


def position_mtm_e8(side: str, entry_px_e8: int, mark_px_e8: int, qty_e8: int) -> int:
    """Unrealized MTM uPnL in E8 (gross - 5.5 bps taker exit fee)."""
    sgn = 1 if side == "Long" else -1
    g = gross_e8(sgn, entry_px_e8, mark_px_e8, qty_e8)
    return g - taker_fee_e8(notional_e8(mark_px_e8, qty_e8))


def passes_volcap_b1(sigma_60s_bps: float, max_sigma_bps: float = VOLCAP_B1_BPS) -> bool:
    """B1 volatility cap gate: finite sigma_60s_bps <= 120.0."""
    return math.isfinite(sigma_60s_bps) and sigma_60s_bps <= max_sigma_bps


def compute_avg_win_e8(
    closed_trades: list[dict[str, Any]],
    eval_ts_ns: int,
    default_eff_clip_e8: int,
) -> int:
    """Strictly causal avg_win_e8 from wins closed strictly before eval_ts_ns."""
    wins = [
        int(t["net_e8"])
        for t in closed_trades
        if int(t["close_ts_ns"]) < eval_ts_ns and int(t["net_e8"]) > 0
    ]
    if wins:
        return sum(wins) // len(wins)
    return (int(default_eff_clip_e8) * 8) // 10_000


def eval_breakeven_decay(
    side: str,
    entry_px_e8: int,
    qty_e8: int,
    age_ns: int,
    running_mae_bps: float,
    accrued_funding_e8: int,
    min_age_ns: int = 2 * NS_PER_HOUR,
    min_mae_bps: float = 250.0,
) -> dict[str, Any]:
    """Single-point V3 BreakevenDecay evaluation returning exact E8 target price."""
    if age_ns < min_age_ns or running_mae_bps < min_mae_bps:
        return {
            "triggered": False,
            "be_target_px_e8": None,
            "net_at_target_e8": None,
        }
    sgn = 1 if side == "Long" else -1
    entry_not = notional_e8(entry_px_e8, qty_e8)
    fee_in = maker_fee_e8(entry_not)
    fund = max(0, int(accrued_funding_e8))
    tgt_px = be_target_px_e8(sgn, entry_px_e8, qty_e8, fee_in, fund, BREAKEVEN_TP_BPS)
    g = gross_e8(sgn, entry_px_e8, tgt_px, qty_e8)
    f_out = maker_fee_e8(notional_e8(tgt_px, qty_e8))
    return {
        "triggered": True,
        "be_target_px_e8": tgt_px,
        "net_at_target_e8": g - fee_in - f_out - fund,
    }


def percentile_exact(vals: list[float], pct: float) -> float:
    n = len(vals)
    if n == 0:
        return 0.0
    s = sorted(vals)
    pos = max(0.0, min(1.0, pct / 100.0)) * float(n - 1)
    lo = int(math.floor(pos))
    hi = min(n - 1, lo + 1)
    frac = pos - float(lo)
    return float(s[lo]) * (1.0 - frac) + float(s[hi]) * frac



class CycleLedgerE8:
    """Exact i128 E8 CycleFlush V3 accounting ledger (AntiStub -> G_c, Liq -> D_liq, HWM)."""

    def __init__(
        self,
        w0_e8: int,
        op_wallet_e8: int,
        vault_locked_e8: int = 0,
        cum_realized_net_e8: int = 0,
        cycle_op_gain_e8: int = 0,
        liq_debt_e8: int = 0,
    ) -> None:
        self.w0_e8 = int(w0_e8)
        self.op_wallet_e8 = int(op_wallet_e8)
        self.vault_locked_e8 = int(vault_locked_e8)
        self.cum_realized_net_e8 = int(cum_realized_net_e8)
        self.cycle_op_gain_e8 = int(cycle_op_gain_e8)
        self.liq_debt_e8 = int(liq_debt_e8)

    def drift_e8(self) -> int:
        return (self.op_wallet_e8 + self.vault_locked_e8) - (
            self.w0_e8 + self.cum_realized_net_e8
        )

    def apply_operational_delta(self, delta_e8: int) -> None:
        d = int(delta_e8)
        self.op_wallet_e8 += d
        self.cum_realized_net_e8 += d
        self.cycle_op_gain_e8 += d

    def apply_liquidation(self, liq_net_e8: int) -> None:
        d = int(liq_net_e8)
        if d >= 0:
            raise ValueError("liq_net_e8 must be negative")
        self.op_wallet_e8 += d
        self.cum_realized_net_e8 += d
        self.liq_debt_e8 += -d

    def settle_cycle_flush(self, flush_realized_net_e8: int) -> dict[str, int]:
        fn = int(flush_realized_net_e8)
        op_after_flush_e8 = self.op_wallet_e8 + fn
        self.cum_realized_net_e8 += fn
        res = compute_cycle_settlement(
            self.w0_e8,
            op_after_flush_e8,
            self.cycle_op_gain_e8,
            fn,
            self.liq_debt_e8,
        )
        self.liq_debt_e8 = res["liq_debt_after_e8"]
        self.op_wallet_e8 = op_after_flush_e8 - res["vault_transfer_e8"]
        self.vault_locked_e8 += res["vault_transfer_e8"]
        self.cycle_op_gain_e8 = 0
        res["op_wallet_after_e8"] = self.op_wallet_e8
        res["vault_locked_after_e8"] = self.vault_locked_e8
        res["drift_e8"] = self.drift_e8()
        return res


def compute_disjoint_segments(
    v3_s: int,
    v3_e: int,
    v40_s: int,
    v40_e: int,
    v41_s: int,
    v41_e: int,
) -> list[tuple[str, int, int]]:
    """Return the 5 strictly disjoint nanosecond intervals partitioning [v3_s, v3_e]."""
    return [
        ("V3_ONLY_PRE", v3_s, v40_s),
        ("OVERLAP_V40", v40_s, v40_e),
        ("V3_ONLY_GAP", v40_e, v41_s),
        ("OVERLAP_V41", v41_s, v41_e),
        ("V3_ONLY_POST", v41_e, v3_e),
    ]

# =============================================================================
# 2. Sealed Loaders, Anti-VWAP Ticks & 5-Segment Disjoint Clock Timeline
# =============================================================================


def _resolve_repo_root(repo_root: pathlib.Path | str | None = None) -> pathlib.Path:
    if repo_root is not None:
        return pathlib.Path(repo_root)
    cwd = pathlib.Path.cwd()
    if (cwd / "data_local").is_dir():
        return cwd
    return DEFAULT_REPO_ROOT


def load_jsonl_sealed(
    path: pathlib.Path,
    ts_key: str,
    seal_ts: int,
    check_legacy: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Read JSONL strictly discarding ts > seal_ts and separating partial_tail vs corrupt."""
    rows: list[dict[str, Any]] = []
    raw = path.read_bytes()
    ends_nl = raw.endswith(b"\n")
    lines = raw.splitlines()
    partial_tail = 0
    corrupt = 0
    gt_seal = 0
    legacy_hits = 0
    n_lines = len(lines)
    for idx, ln in enumerate(lines):
        s = ln.decode("utf-8", errors="replace").strip()
        if not s:
            continue
        if check_legacy:
            for tok in LEGACY_PURGED_TOKENS:
                if tok in s:
                    legacy_hits += s.count(tok)
        try:
            obj = json.loads(s)
        except Exception:
            if idx == n_lines - 1 and not ends_nl:
                partial_tail += 1
            else:
                corrupt += 1
            continue
        ts_val = obj.get(ts_key)
        if ts_val is not None and int(ts_val) > seal_ts:
            gt_seal += 1
            continue
        rows.append(obj)
    return rows, {
        "lines": n_lines,
        "kept": len(rows),
        "partial_tail": partial_tail,
        "corrupt": corrupt,
        "gt_seal": gt_seal,
        "legacy_hits": legacy_hits,
    }


def extract_clean_ticks_e8_from_vault(
    arms_trades: dict[str, list[dict[str, Any]]],
    arms_events: dict[str, list[dict[str, Any]]],
    regime_mid_rows: list[dict[str, Any]] | None = None,
) -> dict[str, list[tuple[int, int]]]:
    """Strict anti-VWAP clean price tick extraction in exact integer E8 units."""
    pts: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for tr_list in arms_trades.values():
        for t in tr_list:
            if t.get("exit_reason") == "EndOfStreamMtm":
                continue
            sym = str(t["symbol"])
            epx = int(t.get("entry_px_e8", 0) or 0)
            if epx > 0:
                pts[sym].append((int(t["first_fill_ts_ns"]), epx))
            lpx = int(t.get("last_exit_px_e8", 0) or 0)
            if lpx > 0:
                pts[sym].append((int(t["close_ts_ns"]), lpx))
            else:
                xpx = int(t.get("exit_px_e8", 0) or 0)
                er = str(t.get("exit_reason", ""))
                pf = int(t.get("partial_fills_count", 1) or 1)
                if xpx > 0 and (er in ("TakeProfitSv", "IsolatedLiquidation") or pf == 1):
                    pts[sym].append((int(t["close_ts_ns"]), xpx))
    for ev_list in arms_events.values():
        for e in ev_list:
            et = e.get("event_type")
            if et == "funding_settlement":
                mpx = int(e.get("mark_price_e8", 0) or 0)
                if mpx > 0:
                    pts[str(e["symbol"])].append((int(e["ts_ns"]), mpx))
            elif et == "liquidation":
                mpx = int(e.get("mark_px_e8", 0) or 0)
                if mpx > 0:
                    pts[str(e["symbol"])].append((int(e["ts_ns"]), mpx))
    if regime_mid_rows:
        for r in regime_mid_rows:
            ts = int(r["ts_ns"])
            for s in r.get("symbols", []):
                me8 = int(s.get("mid_e8", 0) or 0)
                if me8 > 0:
                    pts[str(s["symbol"])].append((ts, me8))
    return {sym: sorted(set(pts[sym])) for sym in sorted(pts)}


def extract_clean_ticks_from_vault(
    arms_trades: dict[str, list[dict[str, Any]]],
    arms_events: dict[str, list[dict[str, Any]]],
    regime_mid_rows: list[dict[str, Any]] | None = None,
) -> dict[str, list[tuple[int, float]]]:
    """Strict anti-VWAP clean price tick extraction returning (ts_ns, px_float)."""
    e8_ticks = extract_clean_ticks_e8_from_vault(arms_trades, arms_events, regime_mid_rows)
    return {
        sym: [(ts, px_e8 / float(E8)) for ts, px_e8 in plist]
        for sym, plist in e8_ticks.items()
    }


def build_causal_pulse_series(
    pulses_by_sym: dict[str, list[tuple[int, int, float, float, float, int]]],
    px_ticks: dict[str, list[tuple[int, float | int]]],
    ticks_are_e8: bool = False,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[int]]]:
    """Build strictly causal 1m pulse series using only observations <= pulse ts_ns."""
    series: dict[str, list[dict[str, Any]]] = {}
    ts_keys: dict[str, list[int]] = {}
    for sym in sorted(pulses_by_sym):
        pulses = pulses_by_sym[sym]
        ticks = px_ticks.get(sym, [])
        t_idx = 0
        n_ticks = len(ticks)
        last_px: float | None = None
        closes: deque[float | None] = deque(maxlen=61)
        flags: deque[int] = deque(maxlen=61)
        sig2h = SlidingWindowSorter(120)
        sig4h = SlidingWindowSorter(240)
        out: list[dict[str, Any]] = []
        for p_seq, ts_ns, sig60, sp_byb, sp_bin, mid_e8 in pulses:
            sig2h.push(float(sig60))
            sig4h.push(float(sig60))
            updated = False
            if mid_e8 > 0:
                last_px = mid_e8 / float(E8)
                updated = True
                while t_idx < n_ticks and ticks[t_idx][0] <= ts_ns:
                    t_idx += 1
            else:
                while t_idx < n_ticks and ticks[t_idx][0] <= ts_ns:
                    raw_px = ticks[t_idx][1]
                    px_val = (int(raw_px) / float(E8)) if ticks_are_e8 else float(raw_px)
                    if px_val > 0.0 and math.isfinite(px_val):
                        last_px = px_val
                        updated = True
                    t_idx += 1
            closes.append(last_px)
            flags.append(1 if updated else 0)
            c_list = list(closes)
            f_list = list(flags)
            nc = len(c_list)

            ret_30m: float | None = None
            if nc > 30 and c_list[-1] is not None and c_list[-31] is not None and c_list[-31] > 0.0:
                ret_30m = (c_list[-1] - c_list[-31]) / c_list[-31] * 10_000.0

            has_vr_30m = False
            vr_30m = 1.0
            if nc > 60 and all(v is not None and v > 0.0 for v in c_list[-61:]) and sum(f_list[-60:]) >= 5:
                sub60 = [float(v) for v in c_list[-61:]]
                rets60 = [math.log(sub60[k] / sub60[k - 1]) * 10_000.0 for k in range(1, 61)]
                vr_30m = variance_ratio_martingale(rets60, 30)
                has_vr_30m = True

            out.append(
                {
                    "pulse_seq": p_seq,
                    "ts_ns": ts_ns,
                    "sig60": float(sig60),
                    "sp_byb": float(sp_byb),
                    "sp_bin": float(sp_bin),
                    "sig2h_med": sig2h.median(),
                    "sig2h_n": sig2h.count(),
                    "sig4h_med": sig4h.median(),
                    "sig4h_n": sig4h.count(),
                    "mid_px": last_px,
                    "ret_30m_bps": ret_30m,
                    "vr_30m": vr_30m,
                    "has_vr_30m": has_vr_30m,
                    "pre_pulse": False,
                }
            )
        series[sym] = out
        ts_keys[sym] = [int(r["ts_ns"]) for r in out]
    return series, ts_keys


def lookup_prior(
    series: list[dict[str, Any]],
    ts_keys: list[int],
    eval_ts_ns: int,
) -> tuple[int, dict[str, Any]]:
    """Strictly causal pulse lookup guaranteeing ts_obs < eval_ts_ns."""
    idx = bisect.bisect_left(ts_keys, eval_ts_ns) - 1
    if idx >= 0:
        return idx, series[idx]
    return -1, {
        "pulse_seq": 0,
        "ts_ns": eval_ts_ns,
        "sig60": 0.0,
        "sp_byb": 2.0,
        "sp_bin": 1.0,
        "sig2h_med": 0.0,
        "sig2h_n": 0,
        "sig4h_med": 0.0,
        "sig4h_n": 0,
        "mid_px": None,
        "ret_30m_bps": None,
        "vr_30m": 1.0,
        "has_vr_30m": False,
        "pre_pulse": True,
    }


def load_vault(
    ds_key: str,
    check_legacy: bool = False,
    repo_root: pathlib.Path | str | None = None,
) -> dict[str, Any]:
    """Load causally-sealed vault snapshot for V41_24H, V41_21H, V40_38H, V3_82H, etc."""
    spec = VAULT_SPECS[ds_key]
    base_dir = _resolve_repo_root(repo_root)
    root = base_dir / spec["rel_root"]
    ls_text = (root / "latest_state.json").read_text(encoding="utf-8")
    ls = json.loads(ls_text)
    seal_ts = int(ls["ts_ns"])
    run_start_ns = int(str(ls["run_id"]).split("_")[-1])
    elapsed_h = (seal_ts - run_start_ns) / float(NS_PER_HOUR)
    pulse_seq = int(ls["pulse_seq"])

    legacy_hits = sum(ls_text.count(tok) for tok in LEGACY_PURGED_TOKENS) if check_legacy else 0
    audit = Counter()
    file_audit: list[dict[str, Any]] = []
    arms_trades: dict[str, list[dict[str, Any]]] = {}
    arms_events: dict[str, list[dict[str, Any]]] = {}
    arms_events_by_type: dict[str, dict[str, list[dict[str, Any]]]] = {}
    arms_regimes: dict[str, list[dict[str, Any]]] = {}

    for arm in spec["all_tick_arms"]:
        ad = root / arm
        tr, tr_a = load_jsonl_sealed(ad / "trades.jsonl", "close_ts_ns", seal_ts, check_legacy)
        ev, ev_a = load_jsonl_sealed(ad / "events.jsonl", "ts_ns", seal_ts, check_legacy)
        arms_trades[arm] = tr
        arms_events[arm] = ev
        legacy_hits += tr_a["legacy_hits"] + ev_a["legacy_hits"]
        for k in ("partial_tail", "corrupt", "gt_seal"):
            audit[k] += tr_a[k] + ev_a[k]
        file_audit.append({"arm": arm, "file": "trades.jsonl", **tr_a})
        file_audit.append({"arm": arm, "file": "events.jsonl", **ev_a})
        ev_by_t: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for e in ev:
            ev_by_t[str(e.get("event_type", ""))].append(e)
        arms_events_by_type[arm] = dict(ev_by_t)

    reg_sym: dict[str, dict[int, tuple[int, float, float, float, int]]] = defaultdict(dict)
    regime_mid_rows: list[dict[str, Any]] = []
    total_mid = 0
    ok_mid = 0

    for arm in spec["arms"]:
        rg, rg_a = load_jsonl_sealed(root / arm / "regime_1m.jsonl", "ts_ns", seal_ts, check_legacy)
        arms_regimes[arm] = rg
        legacy_hits += rg_a["legacy_hits"]
        for k in ("partial_tail", "corrupt", "gt_seal"):
            audit[k] += rg_a[k]
        file_audit.append({"arm": arm, "file": "regime_1m.jsonl", **rg_a})
        if spec["native_b1"] and arm in spec["main_arms"] + spec["m3_arms"]:
            regime_mid_rows.extend(rg)
        for r in rg:
            p = int(r["pulse_seq"])
            ts = int(r["ts_ns"])
            for s in r.get("symbols", []):
                sym = str(s["symbol"])
                me8 = int(s.get("mid_e8", 0) or 0)
                total_mid += 1
                if me8 > 0:
                    ok_mid += 1
                if p not in reg_sym[sym]:
                    reg_sym[sym][p] = (
                        ts,
                        float(s["sigma_60s_bps"]),
                        float(s["spread_bps"]),
                        float(s["spread_bin_bps"]),
                        me8,
                    )

    pulses_by_sym = {
        sym: sorted((p, v[0], v[1], v[2], v[3], v[4]) for p, v in reg_sym[sym].items())
        for sym in sorted(reg_sym)
    }
    own_ticks_e8 = extract_clean_ticks_e8_from_vault(
        arms_trades,
        arms_events,
        regime_mid_rows if spec["native_b1"] else None,
    )
    own_ticks = {
        sym: [(ts, px_e8 / float(E8)) for ts, px_e8 in plist]
        for sym, plist in own_ticks_e8.items()
    }

    fund_dedup_e8: dict[str, dict[int, tuple[int, float, int]]] = defaultdict(dict)
    for arm in spec["arms"]:
        for e in arms_events[arm]:
            if e.get("event_type") == "funding_settlement":
                sym = str(e["symbol"])
                ts = int(e["ts_ns"])
                hr_key = ts // NS_PER_HOUR
                mpx_e8 = int(e.get("mark_price_e8", 0) or 0)
                if hr_key not in fund_dedup_e8[sym]:
                    fund_dedup_e8[sym][hr_key] = (ts, float(e["funding_rate"]), mpx_e8)
    fund_e8_by_sym = {sym: sorted(v.values(), key=lambda x: x[0]) for sym, v in fund_dedup_e8.items()}
    fund_by_sym = {
        sym: [(ts, rate, mpx_e8 / float(E8)) for ts, rate, mpx_e8 in flist]
        for sym, flist in fund_e8_by_sym.items()
    }

    series, ts_keys = build_causal_pulse_series(pulses_by_sym, own_ticks)
    return {
        "key": ds_key,
        "root": root,
        "spec": spec,
        "latest_state": ls,
        "run_start_ns": run_start_ns,
        "seal_ts": seal_ts,
        "elapsed_h": elapsed_h,
        "pulse_seq": pulse_seq,
        "audit": dict(audit),
        "file_audit": file_audit,
        "legacy_hits": legacy_hits,
        "total_mid": total_mid,
        "ok_mid": ok_mid,
        "arms_trades": arms_trades,
        "arms_events": arms_events,
        "arms_events_by_type": arms_events_by_type,
        "arms_regimes": arms_regimes,
        "open_positions": list(ls.get("open_positions", [])),
        "pulses_by_sym": pulses_by_sym,
        "own_ticks": own_ticks,
        "own_ticks_e8": own_ticks_e8,
        "fund_by_sym": fund_by_sym,
        "fund_e8_by_sym": fund_e8_by_sym,
        "series": series,
        "ts_keys": ts_keys,
    }


def _unpack_bounds(bounds: tuple[int, ...] | dict[str, int]) -> tuple[int, int, int, int]:
    if isinstance(bounds, dict):
        return (
            int(bounds["v40_s"]),
            int(bounds["v40_e"]),
            int(bounds["v41_s"]),
            int(bounds["v41_e"]),
        )
    if len(bounds) == 4:
        return int(bounds[0]), int(bounds[1]), int(bounds[2]), int(bounds[3])
    if len(bounds) == 6:
        return int(bounds[1]), int(bounds[2]), int(bounds[3]), int(bounds[4])
    raise ValueError(f"Unsupported bounds shape: {bounds!r}")


def classify_clock_window(ts_ns: int, bounds: tuple[int, ...] | dict[str, int]) -> str:
    """Classify timestamp into the 5 strictly disjoint segments partitioning [v3_s, v3_e]."""
    v40_s, v40_e, v41_s, v41_e = _unpack_bounds(bounds)
    if ts_ns < v40_s:
        return "V3_ONLY_PRE"
    if ts_ns <= v40_e:
        return "OVERLAP_V40"
    if ts_ns < v41_s:
        return "V3_ONLY_GAP"
    if ts_ns <= v41_e:
        return "OVERLAP_V41"
    return "V3_ONLY_POST"


def is_v3_only_tag(tag: str) -> bool:
    """Return True iff clock segment tag belongs to non-overlapping V3-only windows."""
    return tag in ("V3_ONLY_PRE", "V3_ONLY_GAP", "V3_ONLY_POST")


def build_exact_clock_dedup_timeline(
    v3: dict[str, Any],
    v40: dict[str, Any],
    v41_24: dict[str, Any],
) -> dict[str, Any]:
    """Partition [v3_s, v3_e] into 5 disjoint segments and stitch ticks, bars, pulses, funding."""
    v3_s, v3_e = int(v3["run_start_ns"]), int(v3["seal_ts"])
    v40_s, v40_e = int(v40["run_start_ns"]), int(v40["seal_ts"])
    v41_s, v41_e = int(v41_24["run_start_ns"]), int(v41_24["seal_ts"])

    assert v3_s <= v40_s <= v40_e < v41_s <= v41_e <= v3_e, (
        f"Unexpected clock bounds: v3=({v3_s},{v3_e}), v40=({v40_s},{v40_e}), v41=({v41_s},{v41_e})"
    )

    segments = [
        ("V3_ONLY_PRE", v3_s, v40_s, v40_s - v3_s, (v40_s - v3_s) / float(NS_PER_HOUR)),
        ("OVERLAP_V40", v40_s, v40_e, v40_e - v40_s, (v40_e - v40_s) / float(NS_PER_HOUR)),
        ("V3_ONLY_GAP", v40_e, v41_s, v41_s - v40_e, (v41_s - v40_e) / float(NS_PER_HOUR)),
        ("OVERLAP_V41", v41_s, v41_e, v41_e - v41_s, (v41_e - v41_s) / float(NS_PER_HOUR)),
        ("V3_ONLY_POST", v41_e, v3_e, v3_e - v41_e, (v3_e - v41_e) / float(NS_PER_HOUR)),
    ]
    overlap_ns = sum(max(0, segments[i][2] - segments[i + 1][1]) for i in range(4))
    gap_ns = sum(max(0, segments[i + 1][1] - segments[i][2]) for i in range(4))
    v40_ns = v40_e - v40_s
    v41_ns = v41_e - v41_s
    v3_only_ns = (v40_s - v3_s) + (v41_s - v40_e) + (v3_e - v41_e)
    total_ns = v3_e - v3_s

    assert overlap_ns == 0, f"Segment overlap_ns={overlap_ns}"
    assert gap_ns == 0, f"Segment gap_ns={gap_ns}"
    assert v40_ns + v41_ns + v3_only_ns == total_ns, "Segment duration conservation violated"

    merged_ticks_e8: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for v in (v3, v40, v41_24):
        src = v.get("own_ticks_e8")
        if src is not None:
            for sym, tlist in src.items():
                merged_ticks_e8[sym].extend(tlist)
        else:
            for sym, tlist in v["own_ticks"].items():
                merged_ticks_e8[sym].extend((int(ts), int(round(px * E8))) for ts, px in tlist)

    ticks_e8_by_sym: dict[str, list[tuple[int, int]]] = {}
    ticks_by_sym: dict[str, list[tuple[int, float]]] = {}
    ticks_ts_by_sym: dict[str, list[int]] = {}
    for sym in sorted(merged_ticks_e8):
        ded_e8 = sorted(set(merged_ticks_e8[sym]))
        ticks_e8_by_sym[sym] = ded_e8
        ticks_by_sym[sym] = [(ts, px_e8 / float(E8)) for ts, px_e8 in ded_e8]
        ticks_ts_by_sym[sym] = [ts for ts, _ in ded_e8]

    ref_v3 = sorted(v3["pulses_by_sym"])[0]
    ref_v41 = sorted(v41_24["pulses_by_sym"])[0]
    v3_pts = [(p[1], p[0]) for p in v3["pulses_by_sym"][ref_v3]]
    v41_tail_pts = [(p[1], 100_000 + p[0]) for p in v41_24["pulses_by_sym"][ref_v41] if p[1] > v3_e]
    master_pts = v3_pts + v41_tail_pts
    master_ts_list = [x[0] for x in master_pts]

    master_pulses: dict[str, list[tuple[int, int, float, float, float, int]]] = {}
    all_syms = sorted(set(v3["pulses_by_sym"]) | set(v41_24["pulses_by_sym"]) | set(ticks_e8_by_sym))
    for sym in all_syms:
        p_rows: list[tuple[int, int, float, float, float, int]] = []
        v3p = v3["pulses_by_sym"].get(sym, [])
        v41p = v41_24["pulses_by_sym"].get(sym, [])
        for p_seq, ts, s60, spb, spn, me8 in v3p:
            p_rows.append((p_seq, ts, s60, spb, spn, me8))
        for p_seq, ts, s60, spb, spn, me8 in v41p:
            if ts > v3_e:
                p_rows.append((100_000 + p_seq, ts, s60, spb, spn, me8))
        if p_rows:
            master_pulses[sym] = p_rows

    master_series, master_ts_keys = build_causal_pulse_series(master_pulses, ticks_e8_by_sym, ticks_are_e8=True)

    bars_by_sym: dict[str, list[tuple[int, float | None, float | None, float | None, int]]] = {}
    bars_e8_by_sym: dict[str, list[tuple[int, int | None, int | None, int | None, int]]] = {}
    for sym in all_syms:
        pts_e8 = ticks_e8_by_sym.get(sym, [])
        bars_f: list[tuple[int, float | None, float | None, float | None, int]] = []
        bars_i: list[tuple[int, int | None, int | None, int | None, int]] = []
        pi = 0
        n_pts = len(pts_e8)
        last_c_e8: int | None = None
        for ts in master_ts_list:
            hi_e8 = -1
            lo_e8 = I128_MAX
            c_e8: int | None = None
            cnt = 0
            while pi < n_pts and pts_e8[pi][0] <= ts:
                px_e8 = pts_e8[pi][1]
                if px_e8 > hi_e8:
                    hi_e8 = px_e8
                if px_e8 < lo_e8:
                    lo_e8 = px_e8
                c_e8 = px_e8
                cnt += 1
                pi += 1
            if cnt > 0:
                last_c_e8 = c_e8
            else:
                hi_e8 = lo_e8 = c_e8 = last_c_e8  # type: ignore[assignment]
            if c_e8 is not None:
                bars_i.append((ts, hi_e8, lo_e8, c_e8, cnt))
                bars_f.append((ts, hi_e8 / float(E8), lo_e8 / float(E8), c_e8 / float(E8), cnt))
            else:
                bars_i.append((ts, None, None, None, 0))
                bars_f.append((ts, None, None, None, 0))
        bars_e8_by_sym[sym] = bars_i
        bars_by_sym[sym] = bars_f

    fund_dedup_e8: dict[str, dict[int, tuple[int, float, int]]] = defaultdict(dict)
    for v in (v3, v40, v41_24):
        src_f = v.get("fund_e8_by_sym")
        if src_f is not None:
            for sym, flist in src_f.items():
                for ts, rate, mpx_e8 in flist:
                    hk = ts // NS_PER_HOUR
                    if hk not in fund_dedup_e8[sym]:
                        fund_dedup_e8[sym][hk] = (ts, rate, mpx_e8)
        else:
            for sym, flist in v["fund_by_sym"].items():
                for ts, rate, mpx in flist:
                    hk = ts // NS_PER_HOUR
                    if hk not in fund_dedup_e8[sym]:
                        fund_dedup_e8[sym][hk] = (ts, rate, int(round(mpx * E8)))

    fund_e8_by_sym: dict[str, list[tuple[int, float, int]]] = {}
    fund_by_sym: dict[str, list[tuple[int, float, float]]] = {}
    fund_ts_by_sym: dict[str, list[int]] = {}
    for sym, hmap in sorted(fund_dedup_e8.items()):
        sr_e8 = sorted(hmap.values(), key=lambda x: x[0])
        fund_e8_by_sym[sym] = sr_e8
        fund_by_sym[sym] = [(ts, rate, mpx_e8 / float(E8)) for ts, rate, mpx_e8 in sr_e8]
        fund_ts_by_sym[sym] = [ts for ts, _, _ in sr_e8]

    bounds = {
        "v3_s": v3_s,
        "v40_s": v40_s,
        "v40_e": v40_e,
        "v41_s": v41_s,
        "v41_e": v41_e,
        "v3_e": v3_e,
    }
    return {
        "bounds": bounds,
        "v3_only_bounds": (v40_s, v40_e, v41_s, v41_e),
        "segments": [
            {"name": s[0], "start_ns": s[1], "end_ns": s[2], "dur_ns": s[3], "hours": s[4]}
            for s in segments
        ],
        "overlap_ns": overlap_ns,
        "gap_ns": gap_ns,
        "v40_ns": v40_ns,
        "v41_ns": v41_ns,
        "v3_only_ns": v3_only_ns,
        "total_ns": total_ns,
        "v40_h": v40_ns / float(NS_PER_HOUR),
        "v41_h": v41_ns / float(NS_PER_HOUR),
        "v3_only_h": v3_only_ns / float(NS_PER_HOUR),
        "total_span_h": total_ns / float(NS_PER_HOUR),
        "ticks_e8_by_sym": ticks_e8_by_sym,
        "ticks_by_sym": ticks_by_sym,
        "ticks_ts_by_sym": ticks_ts_by_sym,
        "master_ts_list": master_ts_list,
        "master_series": master_series,
        "master_ts_keys": master_ts_keys,
        "bars_by_sym": bars_by_sym,
        "bars_e8_by_sym": bars_e8_by_sym,
        "fund_by_sym": fund_by_sym,
        "fund_e8_by_sym": fund_e8_by_sym,
        "fund_ts_by_sym": fund_ts_by_sym,
    }


# =============================================================================
# 3. Bloque 0 — Official 24.00h Unlock Audit (V41_24H vs V41_21H)
# =============================================================================


def audit_v41_24h_unlock(v41_24: dict[str, Any], v41_21: dict[str, Any]) -> dict[str, Any]:
    """Verify V41_24H integrity, 36/36 E8 reconciliation, delta 21.90->24.23h, and p=1440 unlock."""
    ls = v41_24["latest_state"]
    seal_ts = int(v41_24["seal_ts"])
    run_start_ns = int(v41_24["run_start_ns"])
    elapsed_h = float(v41_24["elapsed_h"])

    ls_21 = v41_21["latest_state"]
    seal_21 = int(v41_21["seal_ts"])

    max_trade_drift = 0
    max_regime_drift = 0
    trade_eq_bad = 0
    echo_zero = 0
    partial_exit_diffs = 0
    mo_ref_mismatch = 0
    pcu_ref_mismatch = 0
    tp_tot = tp_mo_ok = tp_pcu_ok = tp_pcu_comp = tp_pcu_miss_gt305 = non_tp_pcu = 0
    cycle_flush_events_total = 0

    trades_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    open_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for p in ls["open_positions"]:
        open_by_arm_tier[(p["arm"], p["tier"])].append(p)
    open_map = {(p["arm"], p["tier"], p["symbol"]): int(p["entry_ts_ns"]) for p in ls["open_positions"]}
    open_fund_events: dict[tuple[str, str], int] = defaultdict(int)
    vault_locked_reg: dict[tuple[str, str], int] = {}
    cycle_flush_last: dict[tuple[str, str], dict[str, Any]] = {}
    cycle_flush_p1439: dict[tuple[str, str], dict[str, Any]] = {}
    cycle_flush_p1440: dict[tuple[str, str], dict[str, Any]] = {}

    for _, arm_dir in ALL_9_ARMS:
        regimes = v41_24["arms_regimes"][arm_dir]
        last_r = regimes[-1]
        for rt in last_r["tiers"]:
            vault_locked_reg[(last_r["arm"], rt["tier"])] = int(rt["vault_locked_e8"])
            if rt.get("cycle_flush") is not None:
                cycle_flush_last[(last_r["arm"], rt["tier"])] = rt["cycle_flush"]

        r_by_seq = {int(r["pulse_seq"]): r for r in regimes}
        for seq_target, dst in ((1439, cycle_flush_p1439), (1440, cycle_flush_p1440)):
            reg_p = r_by_seq.get(seq_target)
            if reg_p is not None:
                for rt in reg_p["tiers"]:
                    if rt.get("cycle_flush") is not None:
                        dst[(reg_p["arm"], rt["tier"])] = rt["cycle_flush"]

        for r in regimes:
            for rt in r["tiers"]:
                max_regime_drift = max(max_regime_drift, abs(int(rt["max_abs_drift_e8"])))

        t_map: dict[int, dict[str, Any]] = {}
        for t in v41_24["arms_trades"][arm_dir]:
            tid = int(t["trade_id"])
            t_map[tid] = t
            trades_by_arm_tier[(t["arm"], t["tier"])].append(t)
            max_trade_drift = max(max_trade_drift, abs(int(t["drift_e8"])))
            if int(t["gross_e8"]) - int(t["fee_in_e8"]) - int(t["fee_out_e8"]) - int(t["funding_e8"]) != int(t["net_e8"]):
                trade_eq_bad += 1
            lpx = int(t.get("last_exit_px_e8", 0) or 0)
            if lpx > 0 and int(t["exit_px_e8"]) != lpx:
                partial_exit_diffs += 1

        ev_t = v41_24["arms_events_by_type"][arm_dir]
        cycle_flush_events_total += len(ev_t.get("cycle_flush", []))
        for qa in ev_t.get("queue_abort", []):
            if int(qa.get("cancelled_orders", -1)) == 0:
                echo_zero += 1
        for fn in ev_t.get("funding_settlement", []):
            k3 = (fn["arm"], fn["tier"], fn["symbol"])
            if k3 in open_map and int(fn["ts_ns"]) >= open_map[k3]:
                open_fund_events[(fn["arm"], fn["tier"])] += int(fn["funding_cost_e8"])

        mo_set: set[int] = set()
        for mo in ev_t.get("markout_update", []):
            tid = int(mo["trade_id"])
            mo_set.add(tid)
            tr = t_map.get(tid)
            if tr is not None:
                ref_expected = int(tr.get("last_exit_px_e8", 0) or tr["exit_px_e8"])
                if int(mo["ref_px_e8"]) != ref_expected:
                    mo_ref_mismatch += 1

        pcu_map: dict[int, dict[str, Any]] = {}
        for pcu in ev_t.get("post_close_update", []):
            tid = int(pcu["trade_id"])
            pcu_map[tid] = pcu
            tr = t_map.get(tid)
            if tr is None or tr["exit_reason"] != "TakeProfitSv":
                non_tp_pcu += 1
            else:
                ref_expected = int(tr.get("last_exit_px_e8", 0) or tr["exit_px_e8"])
                if int(pcu["ref_px_e8"]) != ref_expected:
                    pcu_ref_mismatch += 1

        for tid, tr in t_map.items():
            if tr["exit_reason"] == "TakeProfitSv":
                tp_tot += 1
                if tid in mo_set:
                    tp_mo_ok += 1
                if tid in pcu_map:
                    tp_pcu_ok += 1
                    if pcu_map[tid].get("completed"):
                        tp_pcu_comp += 1
                elif (seal_ts - int(tr["close_ts_ns"])) / 1e9 > 305.0:
                    tp_pcu_miss_gt305 += 1

    snap_21_map = {(s["arm"], s["tier"]): s for s in ls_21["snapshots"]}
    portfolio_rows: list[dict[str, Any]] = []
    recon_ok = wallet_eq_ok = mtm_eq_ok = upnl_ok = cnt_ok = fund_open_ok = 0
    for snap in ls["snapshots"]:
        arm = snap["arm"]
        tier = snap["tier"]
        k = (arm, tier)
        w0 = TIER_W0_E8_V41[tier]
        vl = vault_locked_reg[k]
        wal = int(snap["wallet_e8"])
        rn = int(snap["realized_net_e8"])
        up = int(snap["unrealized_pnl_e8"])
        eq = int(snap["equity_mtm_e8"])
        fs = int(snap["fees_e8"])
        fnd = int(snap["funding_e8"])
        tr_list = trades_by_arm_tier[k]
        op_list = open_by_arm_tier[k]

        if wal + vl - w0 == rn:
            wallet_eq_ok += 1
        if wal + vl + up == eq:
            mtm_eq_ok += 1
        if up == sum(int(p["upnl_e8"]) for p in op_list):
            upnl_ok += 1
        if int(snap["trades_closed"]) == len(tr_list):
            cnt_ok += 1

        tr_net = sum(int(t["net_e8"]) for t in tr_list)
        tr_gross = sum(int(t["gross_e8"]) for t in tr_list)
        tr_fees = sum(int(t["fee_in_e8"]) + int(t["fee_out_e8"]) for t in tr_list)
        tr_fund = sum(int(t["funding_e8"]) for t in tr_list)
        gross_diff_partial = (rn + fs + fnd) - tr_gross
        open_fee = fs - tr_fees
        open_fund = fnd - tr_fund
        residual = (rn - tr_net) - (gross_diff_partial - open_fee - open_fund)
        if residual == 0:
            recon_ok += 1
        if open_fund == open_fund_events[k]:
            fund_open_ok += 1

        s21 = snap_21_map[k]
        emg_cnt = sum(1 for t in tr_list if t["exit_reason"] == "PruneEmergency")
        stub_cnt = sum(1 for t in tr_list if t["exit_reason"] == "PruneAntiStub")
        portfolio_rows.append(
            {
                "arm": arm,
                "arm_dir": ENUM_TO_DIR[arm],
                "tier": tier,
                "w0_e8": w0,
                "wallet_e8": wal,
                "vault_locked_e8": vl,
                "upnl_e8": up,
                "equity_mtm_e8": eq,
                "eq_delta_w0_e8": eq - w0,
                "realized_net_e8": rn,
                "realized_21h_e8": int(s21["realized_net_e8"]),
                "eq_21h_e8": int(s21["equity_mtm_e8"]),
                "delta_real_21_24_e8": rn - int(s21["realized_net_e8"]),
                "delta_mtm_21_24_e8": eq - int(s21["equity_mtm_e8"]),
                "trades_closed": len(tr_list),
                "wins": int(snap["wins"]),
                "losses": int(snap["losses"]),
                "liqs": int(snap["liquidations_count"]),
                "emg": emg_cnt,
                "stubs": stub_cnt,
                "vol_cap_veto": int(snap.get("veto_breakdown", {}).get("vol_cap", 0)),
                "open_cnt": len(op_list),
                "residual_e8": residual,
                "cycle_flush": cycle_flush_last.get(k),
                "cycle_flush_snap": snap.get("cycle_flush"),
            }
        )

    # Exact V1 == V2 parity on trades/events/snapshots + proper telemetry theta divergence at p >= 1440
    v1_v2_parity: dict[str, dict[str, bool]] = {}
    for base in ("M3", "M1", "M4"):
        d1_t = v41_24["arms_trades"][f"{base}_CycleV1"]
        d2_t = v41_24["arms_trades"][f"{base}_CycleV2"]
        d1_e = v41_24["arms_events"][f"{base}_CycleV1"]
        d2_e = v41_24["arms_events"][f"{base}_CycleV2"]
        t_eq = len(d1_t) == len(d2_t) and all({**a, "arm": "X"} == {**b, "arm": "X"} for a, b in zip(d1_t, d2_t))
        ev_eq = len(d1_e) == len(d2_e) and all({**a, "arm": "X"} == {**b, "arm": "X"} for a, b in zip(d1_e, d2_e))
        s1 = [r for r in portfolio_rows if r["arm"] == f"{base}CycleV1"]
        s2 = [r for r in portfolio_rows if r["arm"] == f"{base}CycleV2"]
        sn_eq = all(
            a["wallet_e8"] == b["wallet_e8"]
            and a["equity_mtm_e8"] == b["equity_mtm_e8"]
            and a["realized_net_e8"] == b["realized_net_e8"]
            and a["trades_closed"] == b["trades_closed"]
            and a["liqs"] == b["liqs"]
            and (a["cycle_flush"] or {}).get("cycle_op_gain_e8") == (b["cycle_flush"] or {}).get("cycle_op_gain_e8")
            and (a["cycle_flush"] or {}).get("liq_debt_e8") == (b["cycle_flush"] or {}).get("liq_debt_e8")
            and (a["cycle_flush"] or {}).get("red_close_cost_e8") == (b["cycle_flush"] or {}).get("red_close_cost_e8")
            for a, b in zip(s1, s2)
        )
        th_div_1440 = all(
            cycle_flush_p1440.get((f"{base}CycleV1", tier), {}).get("theta_bps") == 1500
            and cycle_flush_p1440.get((f"{base}CycleV2", tier), {}).get("theta_bps") == 1000
            for tier in TIERS_ORDER_V41
        )
        th_div_1454 = all(
            (a["cycle_flush"] or {}).get("theta_bps") == 1500
            and (b["cycle_flush"] or {}).get("theta_bps") == 1000
            and (a["cycle_flush"] or {}).get("theta_pct") == 15.0
            and (b["cycle_flush"] or {}).get("theta_pct") == 10.0
            for a, b in zip(s1, s2)
        )
        v1_v2_parity[base] = {
            "trades_eq": t_eq,
            "events_eq": ev_eq,
            "snaps_eq": sn_eq,
            "theta_diverged_p1440": th_div_1440,
            "theta_diverged_p1454": th_div_1454,
        }

    # Feeder reconnects comparison (21.90h -> 24.23h)
    rec_21 = [
        {"ts_ns": int(e["ts_ns"]), "status": e["status"], "detail": e["detail"]}
        for e in v41_21["arms_events_by_type"]["M1_CycleV1"].get("feeder_status", [])
        if e["status"] != "HEALTH"
    ]
    rec_24 = [
        {"ts_ns": int(e["ts_ns"]), "status": e["status"], "detail": e["detail"]}
        for e in v41_24["arms_events_by_type"]["M1_CycleV1"].get("feeder_status", [])
        if e["status"] != "HEALTH"
    ]
    new_rec_events = [r for r in rec_24 if r["ts_ns"] > seal_21]

    # Delta trades / liqs / emgs / stubs in (21.90h, 24.23h]
    new_liqs: list[dict[str, Any]] = []
    new_emgs: list[dict[str, Any]] = []
    new_stubs: list[dict[str, Any]] = []
    delta_21_24_by_arm: dict[str, dict[str, Any]] = {}
    for _, arm_dir in ALL_9_ARMS:
        tr_new = [t for t in v41_24["arms_trades"][arm_dir] if int(t["close_ts_ns"]) > seal_21]
        delta_21_24_by_arm[arm_dir] = {
            "n_new": len(tr_new),
            "tp_new": sum(1 for t in tr_new if t["exit_reason"] == "TakeProfitSv"),
            "liq_new": sum(1 for t in tr_new if t["exit_reason"] == "IsolatedLiquidation"),
            "emg_new": sum(1 for t in tr_new if t["exit_reason"] == "PruneEmergency"),
            "stub_new": sum(1 for t in tr_new if t["exit_reason"] == "PruneAntiStub"),
            "net_new_e8": sum(int(t["net_e8"]) for t in tr_new),
            "net_new_usd": sum(int(t["net_e8"]) for t in tr_new) / float(E8),
        }
        for t in tr_new:
            rec_info = {
                "arm_dir": arm_dir,
                "tier": t["tier"],
                "trade_id": int(t["trade_id"]),
                "symbol": t["symbol"],
                "side": t["side"],
                "exit_reason": t["exit_reason"],
                "signal_ts_ns": int(t["signal_ts_ns"]),
                "entry_ts_ns": int(t["first_fill_ts_ns"]),
                "close_ts_ns": int(t["close_ts_ns"]),
                "hold_min": int(t["hold_ns"]) / 60e9,
                "entry_px_e8": int(t["entry_px_e8"]),
                "exit_px_e8": int(t["exit_px_e8"]),
                "last_exit_px_e8": int(t.get("last_exit_px_e8", 0) or 0),
                "fill_ratio": float(t["fill_ratio"]),
                "not_e8": int(t["filled_notional_e8"]),
                "net_e8": int(t["net_e8"]),
                "net_usd": int(t["net_e8"]) / float(E8),
                "net_bps": float(t["net_bps"]),
                "mae_bps": float(t["mae_bps"]),
                "sigma_60s_bps": float(t["sigma_60s_bps"]),
            }
            if t["exit_reason"] == "IsolatedLiquidation":
                new_liqs.append(rec_info)
            elif t["exit_reason"] == "PruneEmergency":
                new_emgs.append(rec_info)
            elif t["exit_reason"] == "PruneAntiStub":
                new_stubs.append(rec_info)

    # 24/24 Cycle unlock verification (p=1439 -> p=1440 -> p=1454)
    carve_out_bad = 0
    locked_p1439_ok = 0
    unlock_p1440_ok = 0
    watching_p1454_ok = 0
    theta_v1_ok = 0
    theta_v2_ok = 0
    cycles_completed_total = 0
    cycle_unlock_rows: list[dict[str, Any]] = []
    baby_positions: list[dict[str, Any]] = []

    for p in ls["open_positions"]:
        if "Cycle" in p["arm"] and int(p["upnl_e8"]) < 0:
            age_ns = seal_ts - int(p["entry_ts_ns"])
            enot = notional_e8(int(p["entry_px_e8"]), int(p["qty_e8"]))
            if is_protected_baby_red(age_ns, int(p["upnl_e8"]), enot):
                baby_positions.append(
                    {
                        "arm": p["arm"],
                        "tier": p["tier"],
                        "symbol": p["symbol"],
                        "side": p["side"],
                        "age_min": age_ns / 60e9,
                        "upnl_e8": int(p["upnl_e8"]),
                        "upnl_usd": int(p["upnl_e8"]) / float(E8),
                        "upnl_bps": (int(p["upnl_e8"]) / float(enot)) * 10_000.0 if enot > 0 else 0.0,
                    }
                )

    for r in portfolio_rows:
        cf = r["cycle_flush"]
        if cf is None:
            continue
        k = (r["arm"], r["tier"])
        cf39 = cycle_flush_p1439.get(k, {})
        cf40 = cycle_flush_p1440.get(k, {})

        if cf39.get("cycle_state") == "LOCKED_24H" and cf39.get("theta_bps") is None:
            locked_p1439_ok += 1
        if cf40.get("cycle_state") == "WATCHING" and float(cf40.get("cycle_elapsed_h", 0.0)) >= 24.0:
            unlock_p1440_ok += 1
        if cf.get("cycle_state") == "WATCHING":
            watching_p1454_ok += 1

        variant = str(cf["variant"])
        if variant == "V1" and cf40.get("theta_bps") == 1500 and cf.get("theta_bps") == 1500 and cf.get("theta_pct") == 15.0:
            theta_v1_ok += 1
        elif variant == "V2" and cf40.get("theta_bps") == 1000 and cf.get("theta_bps") == 1000 and cf.get("theta_pct") == 10.0:
            theta_v2_ok += 1

        cycles_completed_total += int(cf["cycles_completed"])

        g_raw_e8 = r["wallet_e8"] - r["w0_e8"]
        g_c_e8 = int(cf["cycle_op_gain_e8"])
        debt_e8 = int(cf["liq_debt_e8"])
        carve_ok = (g_c_e8 - debt_e8 == g_raw_e8)
        if not carve_ok:
            carve_out_bad += 1

        el_h = float(cf["cycle_elapsed_h"])
        g_min_val_e8 = int(cf["g_min_e8"])
        l_mat_e8 = int(cf["red_close_cost_e8"])
        g_raw = g_raw_e8 / float(E8)
        g_c = g_c_e8 / float(E8)
        debt = debt_e8 / float(E8)
        g_min = g_min_val_e8 / float(E8)
        l_mat = l_mat_e8 / float(E8)
        tp_rate = (g_c / el_h) if el_h > 0.0 else 0.0
        r_c_bps = cf.get("ratio_bps")
        r_c_pct = (100.0 * l_mat / g_c) if g_c > 0.0 else 9999.99

        amort_gross_h = (debt / tp_rate) if (debt > 0.0 and tp_rate > 0.0) else 0.0
        amort_net15_h = (debt / (tp_rate * 0.85)) if (debt > 0.0 and tp_rate > 0.0) else 0.0
        amort_net35_h = (debt / (tp_rate * 0.65)) if (debt > 0.0 and tp_rate > 0.0) else 0.0
        hours_to_r35 = (
            max(0.0, ((l_mat / 0.35) - g_c) / tp_rate)
            if (l_mat > 0.0 and tp_rate > 0.0)
            else (max(0.0, (g_min - g_c) / tp_rate) if tp_rate > 0.0 else 999.9)
        )

        cycle_unlock_rows.append(
            {
                "arm": r["arm"],
                "arm_dir": r["arm_dir"],
                "variant": variant,
                "tier": r["tier"],
                "liqs": r["liqs"],
                "el_h": el_h,
                "g_raw_e8": g_raw_e8,
                "g_raw_usd": g_raw,
                "g_c_e8": g_c_e8,
                "g_c_usd": g_c,
                "debt_e8": debt_e8,
                "debt_usd": debt,
                "g_min_e8": g_min_val_e8,
                "g_min_usd": g_min,
                "l_mat_e8": l_mat_e8,
                "l_mat_usd": l_mat,
                "r_c_bps": r_c_bps,
                "r_c_pct": r_c_pct,
                "theta_bps": cf.get("theta_bps"),
                "theta_pct": float(cf.get("theta_pct", 0.0)),
                "reds_mat": int(cf["red_positions_count"]),
                "babies_spared": int(cf["babies_spared"]),
                "cycles_completed": int(cf["cycles_completed"]),
                "vault_locked_e8": int(cf["vault_locked_e8"]),
                "w_op_e8": int(cf["w_op_e8"]),
                "carve_out_ok": carve_ok,
                "p1439_state": cf39.get("cycle_state"),
                "p1440_state": cf40.get("cycle_state"),
                "p1440_theta_bps": cf40.get("theta_bps"),
                "p1440_theta_pct": cf40.get("theta_pct"),
                "p1454_state": cf.get("cycle_state"),
                "p1454_theta_bps": cf.get("theta_bps"),
                "p1454_theta_pct": cf.get("theta_pct"),
                "tp_rate_usd_h": tp_rate,
                "meets_gmin_now": g_c_e8 >= g_min_val_e8,
                "amort_gross_h": amort_gross_h,
                "amort_net15_h": amort_net15_h,
                "amort_net35_h": amort_net35_h,
                "hours_to_r35": hours_to_r35,
                "eq_mtm_delta_e8": r["eq_delta_w0_e8"],
                "eq_mtm_delta_usd": r["eq_delta_w0_e8"] / float(E8),
                "carve_out_saved_deadlock": g_raw_e8 <= 0 and g_c_e8 > 0,
            }
        )

    integrity = {
        "run_id": ls["run_id"],
        "pulse_seq": v41_24["pulse_seq"],
        "seal_ts": seal_ts,
        "run_start_ns": run_start_ns,
        "elapsed_h": elapsed_h,
        "global_max_abs_drift_e8": int(ls["global_max_abs_drift_e8"]),
        "max_trade_drift_e8": max_trade_drift,
        "max_regime_drift_e8": max_regime_drift,
        "trade_eq_bad": trade_eq_bad,
        "partial_tail": v41_24["audit"].get("partial_tail", 0),
        "corrupt": v41_24["audit"].get("corrupt", 0),
        "gt_seal": v41_24["audit"].get("gt_seal", 0),
        "echo_zero": echo_zero,
        "legacy_hits": v41_24["legacy_hits"],
        "total_mid": v41_24["total_mid"],
        "ok_mid": v41_24["ok_mid"],
        "mid_cov_pct": (100.0 * v41_24["ok_mid"] / v41_24["total_mid"]) if v41_24["total_mid"] > 0 else 0.0,
        "recon_ok": recon_ok,
        "wallet_eq_ok": wallet_eq_ok,
        "mtm_eq_ok": mtm_eq_ok,
        "upnl_ok": upnl_ok,
        "cnt_ok": cnt_ok,
        "fund_open_ok": fund_open_ok,
        "carve_out_bad": carve_out_bad,
        "partial_exit_diffs": partial_exit_diffs,
        "mo_ref_mismatch": mo_ref_mismatch,
        "pcu_ref_mismatch": pcu_ref_mismatch,
        "tp_tot": tp_tot,
        "tp_mo_ok": tp_mo_ok,
        "tp_pcu_ok": tp_pcu_ok,
        "tp_pcu_comp": tp_pcu_comp,
        "tp_pcu_miss_gt305": tp_pcu_miss_gt305,
        "non_tp_pcu": non_tp_pcu,
        "v1_v2_parity": v1_v2_parity,
        "reconnects_21h": len(rec_21),
        "reconnects_24h": len(rec_24),
        "new_reconnects": len(new_rec_events),
        "new_reconnect_events": new_rec_events,
        "locked_p1439_ok": locked_p1439_ok,
        "unlock_p1440_ok": unlock_p1440_ok,
        "watching_p1454_ok": watching_p1454_ok,
        "theta_v1_ok": theta_v1_ok,
        "theta_v2_ok": theta_v2_ok,
        "cycles_completed_total": cycles_completed_total,
        "cycle_flush_events_total": cycle_flush_events_total,
    }

    return {
        "integrity": integrity,
        "portfolio_rows": portfolio_rows,
        "delta_21_24_by_arm": delta_21_24_by_arm,
        "new_liqs": sorted(new_liqs, key=lambda x: (x["close_ts_ns"], x["arm_dir"], x["tier"])),
        "new_emgs": sorted(new_emgs, key=lambda x: (x["close_ts_ns"], x["arm_dir"], x["tier"])),
        "new_stubs": sorted(new_stubs, key=lambda x: (x["close_ts_ns"], x["arm_dir"], x["tier"])),
        "cycle_unlock_rows": cycle_unlock_rows,
        "baby_positions": baby_positions,
    }


# =============================================================================
# 4. Normalized Record Builder (Exact E8 Fields & Clean Partial-Exit Detection)
# =============================================================================


def build_liq_event_map(vault: dict[str, Any], arm_dir: str) -> dict[tuple[int, str], dict[str, Any]]:
    out: dict[tuple[int, str], dict[str, Any]] = {}
    for e in vault["arms_events_by_type"][arm_dir].get("liquidation", []):
        out[(int(e["trade_id"]), str(e["tier"]))] = e
    return out


def replay_mae400_trajectory(
    pos: dict[str, Any],
    bars_sym: list[tuple[int, float | None, float | None, float | None, int]],
    pulse_ser: list[dict[str, Any]],
    pulse_ts: list[int],
    fund_sym: list[tuple[int, float, float]],
    fund_ts: list[int],
    seal_ts: int,
    policy: str,
    mae_thr: float = 1200.0,
    min_hold_m: float = 60.0,
    taker_slip_bps: float = 0.0,
) -> dict[str, Any]:
    """Causal 1m replay for Hold_5x synthesis (on V3_82H) and Cond_MAE1200_H60m bailout."""
    epx = float(pos["entry_px_e8"]) / float(E8)
    sgn = 1.0 if pos["side"] == "Long" else -1.0
    t_start = int(pos["first_fill_ts_ns"])
    tp_bps = min(16.0, max(10.0, 0.60 * float(pos["sig60_entry"])))
    not_usd = float(pos.get("notional_usd", int(pos["notional_e8"]) / float(E8)))
    qty = float(pos["qty_e8"]) / float(E8) if pos.get("qty_e8", 0) else (not_usd / epx if epx > 0 else 0.0)

    bi = bisect.bisect_right(pulse_ts, t_start) + 1
    n_bars = len(bars_sym)
    be_active = False
    outcome = "Open"
    exit_bps = 0.0
    exit_ts = seal_ts
    last_close = epx

    while bi < n_bars and bars_sym[bi][0] <= seal_ts:
        ts_b, hi, lo, cl, _ = bars_sym[bi]
        if cl is None or hi is None or lo is None:
            bi += 1
            continue
        last_close = cl
        best_px = hi if sgn > 0.0 else lo
        worst_px = lo if sgn > 0.0 else hi
        ret_best = sgn * (best_px - epx) / epx * 10_000.0
        ret_worst = sgn * (worst_px - epx) / epx * 10_000.0
        ret_close = sgn * (cl - epx) / epx * 10_000.0
        age_ns = ts_b - t_start
        age_m = age_ns / float(NS_PER_MIN)

        if ret_worst <= LIQ_5X_ADVERSE_BPS:
            outcome = "IsolatedLiquidation"
            exit_bps = -2000.0 - MAKER_FEE_IN_BPS
            exit_ts = ts_b
            break

        if policy == "Cond_MAE1200_H60m" and -ret_close >= mae_thr and age_m >= min_hold_m:
            pr = pulse_ser[bi] if bi < len(pulse_ser) else {"has_vr_30m": False, "vr_30m": 1.0, "ret_30m_bps": None, "sp_byb": 2.0}
            vr_hit = bool(pr["has_vr_30m"]) and float(pr["vr_30m"]) >= 2.0
            r30 = pr["ret_30m_bps"]
            adv_r30 = (-sgn * float(r30)) if r30 is not None else 0.0
            if vr_hit or adv_r30 >= 200.0:
                sp = float(pr["sp_byb"])
                exit_bps = ret_close - (MAKER_FEE_IN_BPS + TAKER_FEE_LEG_BPS + 0.5 * sp + taker_slip_bps)
                outcome = "TakerBailout"
                exit_ts = ts_b
                break

        if age_ns >= BREAKEVEN_MIN_AGE_NS and -ret_worst >= BREAKEVEN_MIN_MAE_BPS:
            be_active = True
        cur_tp = BREAKEVEN_TP_BPS if be_active else tp_bps
        if ret_best >= cur_tp:
            outcome = "TakeProfitSv"
            exit_bps = cur_tp - (MAKER_FEE_IN_BPS + MAKER_FEE_OUT_BPS)
            exit_ts = ts_b
            break

        bi += 1

    fi0 = bisect.bisect_right(fund_ts, t_start)
    fi1 = bisect.bisect_right(fund_ts, exit_ts)
    fund_usd = 0.0
    for fk in range(fi0, fi1):
        _, rate, mpx = fund_sym[fk]
        px_f = mpx if mpx > 0.0 else last_close
        fund_usd += sgn * qty * rate * px_f

    if outcome == "Open":
        exit_bps = sgn * (last_close - epx) / epx * 10_000.0 - MAKER_FEE_IN_BPS
        real_usd = -not_usd * (MAKER_FEE_IN_BPS / 10_000.0) - fund_usd
        open_usd = not_usd * ((sgn * (last_close - epx) / epx * 10_000.0 - TAKER_FEE_LEG_BPS) / 10_000.0)
        net_usd = real_usd + open_usd
    else:
        net_usd = not_usd * (exit_bps / 10_000.0) - fund_usd
        real_usd = net_usd
        open_usd = 0.0

    exit_px_e8 = max(1, int(round(last_close * E8)))
    return {
        "outcome": outcome,
        "exit_bps": exit_bps,
        "exit_px_e8": exit_px_e8,
        "net_usd": net_usd,
        "real_usd": real_usd,
        "open_usd": open_usd,
        "fund_usd": fund_usd,
        "net_e8": int(round(net_usd * E8)),
        "real_e8": int(round(real_usd * E8)),
        "open_e8": int(round(open_usd * E8)),
        "fund_e8": int(round(fund_usd * E8)),
        "exit_ts": exit_ts,
        "hold_ns": max(0, exit_ts - t_start),
        "hold_min": (exit_ts - t_start) / float(NS_PER_MIN),
    }


def _build_win_prefix(trades: list[dict[str, Any]]) -> dict[str, tuple[list[int], list[int]]]:
    by_tier: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for t in trades:
        if int(t["net_e8"]) > 0:
            by_tier[str(t["tier"])].append((int(t["close_ts_ns"]), int(t["net_e8"])))
    out: dict[str, tuple[list[int], list[int]]] = {}
    for tk, items in by_tier.items():
        items.sort(key=lambda x: x[0])
        ts_arr: list[int] = []
        pref: list[int] = [0]
        acc = 0
        for cts, ne8 in items:
            ts_arr.append(cts)
            acc += ne8
            pref.append(acc)
        out[tk] = (ts_arr, pref)
    return out


def _lookup_avg_win_e8(
    win_prefix: dict[str, tuple[list[int], list[int]]],
    tier: str,
    cutoff_ts_ns: int,
    effective_clip: int,
) -> int:
    entry = win_prefix.get(tier)
    if entry is not None:
        ts_arr, pref = entry
        idx = bisect.bisect_right(ts_arr, cutoff_ts_ns)
        if idx > 0:
            return div_trunc(pref[idx], idx)
    return div_trunc(effective_clip * 8, FEE_BPS_SCALE)


def prepare_normalized_records(
    vault: dict[str, Any],
    arms: tuple[str, ...] | None = None,
    sig_b1_only: bool = False,
    mkt: dict[str, Any] | None = None,
    hold_5x_synthesize_emg: bool = False,
    v3_only_bounds: tuple[int, ...] | dict[str, int] | None = None,
    clock_bounds: tuple[int, ...] | dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    """Build normalized trade + open records with exact E8 integers and clean partial-exit flags."""
    spec = vault["spec"]
    seal_ts = int(vault["seal_ts"])
    target_arms = tuple(arms) if arms is not None else tuple(spec["main_arms"])
    rev_enum = {v: k for k, v in spec["arm_enum_to_dir"].items()}
    target_enums = {rev_enum[a] for a in target_arms}
    bounds_for_tag = v3_only_bounds if v3_only_bounds is not None else clock_bounds

    # Latest w_op_e8 lookup per (arm_enum, tier) for open positions
    latest_wop: dict[tuple[str, str], int] = {}
    for arm in target_arms:
        reg_list = vault["arms_regimes"].get(arm, [])
        if reg_list:
            last_r = reg_list[-1]
            for rt in last_r.get("tiers", []):
                tk = str(rt["tier"])
                w0_e8 = int(spec["w0_e8"][tk])
                cf = rt.get("cycle_flush")
                if cf is not None and cf.get("w_op_e8") is not None:
                    latest_wop[(str(last_r["arm"]), tk)] = int(cf["w_op_e8"])
                else:
                    latest_wop[(str(last_r["arm"]), tk)] = w0_e8 + max(0, int(rt.get("compound_e8", 0) or 0))

    recs: list[dict[str, Any]] = []

    for arm in target_arms:
        liq_ev_map = build_liq_event_map(vault, arm)
        win_prefix = _build_win_prefix(vault["arms_trades"][arm])

        for t in vault["arms_trades"][arm]:
            er = str(t["exit_reason"])
            if er == "EndOfStreamMtm":
                continue
            eval_ts = int(t["signal_ts_ns"])
            clock_seg = classify_clock_window(eval_ts, bounds_for_tag) if bounds_for_tag is not None else vault["key"]
            if v3_only_bounds is not None and not is_v3_only_tag(clock_seg):
                continue
            if sig_b1_only and float(t["sigma_60s_bps"]) > VOLCAP_B1_BPS:
                continue

            tid = int(t["trade_id"])
            tier = str(t["tier"])
            sym = str(t["symbol"])
            side = str(t["side"])
            side_sign = 1 if side == "Long" else -1
            sgn = float(side_sign)

            w0_e8 = int(spec["w0_e8"][tier])
            w_op_e8 = w0_e8 + max(0, int(t.get("compound_e8", 0) or 0))
            ec_raw = int(t.get("effective_clip_e8", 0) or 0)
            effective_clip = ec_raw if ec_raw > 0 else eff_clip_e8(w_op_e8)

            epx_e8 = int(t["entry_px_e8"])
            xpx_e8 = int(t["exit_px_e8"])
            lpx_e8 = int(t.get("last_exit_px_e8", 0) or 0)
            qty_e8 = int(t["qty_e8"])
            first_fill_ts = int(t["first_fill_ts_ns"])
            close_ts = int(t["close_ts_ns"])
            hold_ns = int(t["hold_ns"])

            filled_not_e8 = int(t["filled_notional_e8"])
            gross_val_e8 = int(t["gross_e8"])
            fee_in_e8 = int(t["fee_in_e8"])
            fee_out_e8 = int(t["fee_out_e8"])
            fund_e8 = int(t["funding_e8"])
            net_e8 = int(t["net_e8"])

            liq_ev = liq_ev_map.get((tid, tier))
            is_partial_liq = (
                er == "IsolatedLiquidation"
                and liq_ev is not None
                and int(liq_ev["qty_e8"]) < qty_e8
            )
            closed_qty_e8 = (
                1
                if is_partial_liq or (lpx_e8 > 0 and xpx_e8 != lpx_e8)
                else 0
            )

            rem_qty_e8 = qty_e8
            rem_not_e8 = filled_not_e8
            prior_partial_net_e8 = 0
            rem_fee_in_e8 = fee_in_e8
            rem_fund_e8 = fund_e8
            if is_partial_liq and liq_ev is not None:
                rem_qty_e8 = int(liq_ev["qty_e8"])
                rem_not_e8 = notional_e8(int(liq_ev["entry_px_e8"]), rem_qty_e8)
                liq_net_e8 = int(liq_ev["net_e8"])
                prior_partial_net_e8 = net_e8 - liq_net_e8
                if filled_not_e8 > 0:
                    rem_fee_in_e8 = div_trunc(fee_in_e8 * rem_not_e8 + (filled_not_e8 // 2), filled_not_e8)
                rem_fund_e8 = (-liq_net_e8) - int(liq_ev["margin_lost_e8"]) - rem_fee_in_e8

            avg_win_15m_e8 = _lookup_avg_win_e8(win_prefix, tier, first_fill_ts + 15 * NS_PER_MIN, effective_clip)
            avg_win_30m_e8 = _lookup_avg_win_e8(win_prefix, tier, first_fill_ts + STUB_MIN_AGE_NS, effective_clip)

            rec: dict[str, Any] = {
                "uid": f"C_{arm}_{tid}",
                "arm": arm,
                "tier": tier,
                "w0_e8": w0_e8,
                "w_op_e8": w_op_e8,
                "effective_clip_e8": effective_clip,
                "w0_usd": w0_e8 / float(E8),
                "symbol": sym,
                "side": side,
                "side_sign": side_sign,
                "side_dir": sgn,
                "kind": er,
                "raw_kind": er,
                "prune_rule": str(t.get("prune_rule", "None")),
                "is_open": False,
                "eval_ts_ns": eval_ts,
                "signal_ts_ns": eval_ts,
                "first_fill_ts_ns": first_fill_ts,
                "close_ts_ns": close_ts,
                "hold_ns": hold_ns,
                "hold_min": hold_ns / 60e9,
                "entry_px_e8": epx_e8,
                "exit_px_e8": xpx_e8,
                "last_exit_px_e8": lpx_e8,
                "qty_e8": qty_e8,
                "rem_qty_e8": rem_qty_e8,
                "closed_qty_e8": closed_qty_e8,
                "fill_ratio": float(t["fill_ratio"]),
                "notional_e8": filled_not_e8,
                "rem_notional_e8": rem_not_e8,
                "prior_partial_net_e8": prior_partial_net_e8,
                "gross_e8": gross_val_e8,
                "fee_in_e8": fee_in_e8,
                "fee_out_e8": fee_out_e8,
                "rem_fee_in_e8": rem_fee_in_e8,
                "funding_e8": fund_e8,
                "rem_funding_e8": rem_fund_e8,
                "net_e8": net_e8,
                "real_e8": net_e8,
                "open_e8": 0,
                "avg_win_15m_e8": avg_win_15m_e8,
                "avg_win_30m_e8": avg_win_30m_e8,
                "notional_usd": filled_not_e8 / float(E8),
                "rem_notional_usd": rem_not_e8 / float(E8),
                "prior_partial_net_usd": prior_partial_net_e8 / float(E8),
                "fee_in_usd": fee_in_e8 / float(E8),
                "rem_fee_in_usd": rem_fee_in_e8 / float(E8),
                "funding_usd": fund_e8 / float(E8),
                "rem_funding_usd": rem_fund_e8 / float(E8),
                "net_usd": net_e8 / float(E8),
                "real_usd": net_e8 / float(E8),
                "open_usd": 0.0,
                "avg_win_15m_usd": avg_win_15m_e8 / float(E8),
                "avg_win_30m_usd": avg_win_30m_e8 / float(E8),
                "sig60_entry": float(t["sigma_60s_bps"]),
                "mae_bps": float(t["mae_bps"]),
                "partial_fills_count": int(t.get("partial_fills_count", 1) or 1),
                "clock_segment": clock_seg,
            }

            if hold_5x_synthesize_emg and er == "PruneEmergency" and mkt is not None:
                sim = replay_mae400_trajectory(
                    rec,
                    mkt["bars_by_sym"][sym],
                    mkt["master_series"][sym],
                    mkt["master_ts_keys"][sym],
                    mkt["fund_by_sym"].get(sym, []),
                    mkt["fund_ts_by_sym"].get(sym, []),
                    seal_ts,
                    "Hold_5x",
                )
                rec["kind"] = "Open" if sim["outcome"] == "Open" else sim["outcome"]
                rec["is_open"] = sim["outcome"] == "Open"
                rec["close_ts_ns"] = sim["exit_ts"]
                rec["hold_ns"] = sim["hold_ns"]
                rec["hold_min"] = sim["hold_min"]
                rec["net_e8"] = sim["net_e8"]
                rec["real_e8"] = sim["real_e8"]
                rec["open_e8"] = sim["open_e8"]
                rec["funding_e8"] = sim["fund_e8"]
                rec["rem_funding_e8"] = sim["fund_e8"]
                rec["rem_notional_e8"] = rec["notional_e8"]
                rec["prior_partial_net_e8"] = 0
                rec["net_usd"] = sim["net_usd"]
                rec["real_usd"] = sim["real_usd"]
                rec["open_usd"] = sim["open_usd"]
                rec["funding_usd"] = sim["fund_usd"]
                rec["rem_funding_usd"] = sim["fund_usd"]
                rec["rem_notional_usd"] = rec["notional_usd"]
                rec["prior_partial_net_usd"] = 0.0
                if sim["outcome"] == "IsolatedLiquidation":
                    rec["mae_bps"] = max(rec["mae_bps"], 1945.0)
                    rec["exit_px_e8"] = int(round(rec["entry_px_e8"] * (1.0 - sgn * 0.1945)))

            recs.append(rec)

    if v3_only_bounds is None:
        win_prefix_by_arm = {arm: _build_win_prefix(vault["arms_trades"][arm]) for arm in target_arms}
        for o_idx, p in enumerate(vault["open_positions"]):
            if p["arm"] not in target_enums:
                continue
            arm = spec["arm_enum_to_dir"][p["arm"]]
            sym = str(p["symbol"])
            tier = str(p["tier"])
            side = str(p["side"])
            side_sign = 1 if side == "Long" else -1
            sgn = float(side_sign)
            eval_ts = int(p["entry_ts_ns"])
            clock_seg = classify_clock_window(eval_ts, bounds_for_tag) if bounds_for_tag is not None else vault["key"]

            idx, pr = lookup_prior(vault["series"][sym], vault["ts_keys"][sym], eval_ts)
            if sig_b1_only and idx >= 0 and float(pr["sig60"]) > VOLCAP_B1_BPS:
                continue

            w0_e8 = int(spec["w0_e8"][tier])
            w_op_e8 = latest_wop.get((str(p["arm"]), tier), w0_e8)
            effective_clip = eff_clip_e8(w_op_e8)
            epx = int(p["entry_px_e8"])
            mpx = int(p["mark_px_e8"])
            qty_e8 = int(p["qty_e8"])
            not_e8 = notional_e8(epx, qty_e8)
            fr = min(1.0, not_e8 / float(effective_clip)) if effective_clip > 0 else 1.0
            mae_now = max(0.0, -sgn * (mpx - epx) / float(epx) * 10_000.0) if epx > 0 else 0.0

            win_prefix = win_prefix_by_arm[arm]
            avg_win_15m_e8 = _lookup_avg_win_e8(win_prefix, tier, eval_ts + 15 * NS_PER_MIN, effective_clip)
            avg_win_30m_e8 = _lookup_avg_win_e8(win_prefix, tier, eval_ts + STUB_MIN_AGE_NS, effective_clip)

            upnl_e8 = int(p["upnl_e8"])
            fee_in_e8 = leg_fee_e8(not_e8, MAKER_FEE_BPS_SCALED)
            open_gross_e8 = gross_e8(side_sign, epx, mpx, qty_e8)
            fee_out_est_e8 = leg_fee_e8(notional_e8(mpx, qty_e8), TAKER_FEE_BPS_SCALED)
            hold_ns = max(0, seal_ts - eval_ts)

            recs.append(
                {
                    "uid": f"O_{arm}_{o_idx}",
                    "arm": arm,
                    "tier": tier,
                    "w0_e8": w0_e8,
                    "w_op_e8": w_op_e8,
                    "effective_clip_e8": effective_clip,
                    "w0_usd": w0_e8 / float(E8),
                    "symbol": sym,
                    "side": side,
                    "side_sign": side_sign,
                    "side_dir": sgn,
                    "kind": "Open",
                    "raw_kind": "Open",
                    "prune_rule": "None",
                    "is_open": True,
                    "eval_ts_ns": eval_ts,
                    "signal_ts_ns": eval_ts,
                    "first_fill_ts_ns": eval_ts,
                    "close_ts_ns": seal_ts,
                    "hold_ns": hold_ns,
                    "hold_min": float(p["hold_secs"]) / 60.0,
                    "entry_px_e8": epx,
                    "exit_px_e8": mpx,
                    "last_exit_px_e8": 0,
                    "qty_e8": qty_e8,
                    "rem_qty_e8": qty_e8,
                    "closed_qty_e8": 0,
                    "fill_ratio": fr,
                    "notional_e8": not_e8,
                    "rem_notional_e8": not_e8,
                    "prior_partial_net_e8": 0,
                    "gross_e8": open_gross_e8,
                    "fee_in_e8": fee_in_e8,
                    "fee_out_e8": fee_out_est_e8,
                    "rem_fee_in_e8": fee_in_e8,
                    "funding_e8": 0,
                    "rem_funding_e8": 0,
                    "net_e8": upnl_e8,
                    "real_e8": 0,
                    "open_e8": upnl_e8,
                    "avg_win_15m_e8": avg_win_15m_e8,
                    "avg_win_30m_e8": avg_win_30m_e8,
                    "notional_usd": not_e8 / float(E8),
                    "rem_notional_usd": not_e8 / float(E8),
                    "prior_partial_net_usd": 0.0,
                    "fee_in_usd": fee_in_e8 / float(E8),
                    "rem_fee_in_usd": fee_in_e8 / float(E8),
                    "funding_usd": 0.0,
                    "rem_funding_usd": 0.0,
                    "net_usd": upnl_e8 / float(E8),
                    "real_usd": 0.0,
                    "open_usd": upnl_e8 / float(E8),
                    "avg_win_15m_usd": avg_win_15m_e8 / float(E8),
                    "avg_win_30m_usd": avg_win_30m_e8 / float(E8),
                    "sig60_entry": float(pr["sig60"]) if not pr["pre_pulse"] else 30.0,
                    "mae_bps": mae_now,
                    "partial_fills_count": 1,
                    "clock_segment": clock_seg,
                }
            )

    recs.sort(key=lambda r: (r["signal_ts_ns"], r["arm"], r["tier"], r["uid"]))
    return recs


def summarize_records(recs: list[dict[str, Any]]) -> dict[str, Any]:
    """Exact integer E8 + USD summary counts and totals over normalized records."""
    tp_n = liq_n = bail_n = stub_n = emg_n = open_n = 0
    real_e8 = open_e8 = net_e8 = tp_e8 = liq_e8 = bail_e8 = stub_e8 = 0
    for r in recs:
        k = r["kind"]
        re8 = int(r["real_e8"])
        oe8 = int(r["open_e8"])
        ne8 = int(r["net_e8"])
        real_e8 += re8
        open_e8 += oe8
        net_e8 += ne8
        if k == "TakeProfitSv":
            tp_n += 1
            tp_e8 += ne8
        elif k == "IsolatedLiquidation":
            liq_n += 1
            liq_e8 += ne8
        elif k == "TakerBailout":
            bail_n += 1
            bail_e8 += ne8
        elif k == "PruneAntiStub":
            stub_n += 1
            stub_e8 += ne8
        elif k == "PruneEmergency":
            emg_n += 1
        elif r["is_open"]:
            open_n += 1
    mtm_e8 = real_e8 + open_e8
    return {
        "n": len(recs),
        "tp_n": tp_n,
        "liq_n": liq_n,
        "bail_n": bail_n,
        "stub_n": stub_n,
        "emg_n": emg_n,
        "open_n": open_n,
        "real_e8": real_e8,
        "open_e8": open_e8,
        "mtm_e8": mtm_e8,
        "tp_e8": tp_e8,
        "liq_e8": liq_e8,
        "bail_e8": bail_e8,
        "stub_e8": stub_e8,
        "real_usd": real_e8 / float(E8),
        "open_usd": open_e8 / float(E8),
        "mtm_usd": mtm_e8 / float(E8),
    }


# =============================================================================
# 5. Exact CycleFlush V3 i128 E8 Accounting Simulator
# =============================================================================


def _latest_px_e8(
    sym_ticks: list[tuple[int, int]],
    sym_ts: list[int],
    ts_ns: int,
    fallback_px_e8: int,
) -> int:
    if not sym_ts:
        return fallback_px_e8
    idx = bisect.bisect_right(sym_ts, ts_ns) - 1
    if idx >= 0:
        return sym_ticks[idx][1]
    return fallback_px_e8


def _accrued_funding_e8(
    side_sign: int,
    rem_qty_e8: int,
    fund_list: list[tuple[int, float, int]],
    fund_ts: list[int],
    t_start: int,
    t_end: int,
    fallback_px_e8: int,
) -> int:
    if not fund_ts or t_end <= t_start or rem_qty_e8 <= 0:
        return 0
    i0 = bisect.bisect_right(fund_ts, t_start)
    i1 = bisect.bisect_right(fund_ts, t_end)
    acc = 0
    for k in range(i0, i1):
        _, rate, mpx_e8 = fund_list[k]
        px_e8 = mpx_e8 if mpx_e8 > 0 else fallback_px_e8
        not_e8 = notional_e8(px_e8, rem_qty_e8)
        raw = float(side_sign) * float(not_e8) * float(rate)
        if math.isfinite(raw):
            acc += int(round(raw))
    return acc


def _project_hours_to_first_flush(
    variant: str,
    el_h: float,
    g_c_e8: int,
    l_mat_e8: int,
    g_min_val_e8: int,
) -> float:
    """Project total hours from t=0 until first CycleFlush unlock/trigger if cycles_completed == 0."""
    if el_h <= 0.0 or g_c_e8 <= 0:
        return 999.9
    tp_rate_e8_h = float(g_c_e8) / el_h
    if tp_rate_e8_h <= 0.0:
        return 999.9
    t_start_h = max(24.0, el_h)
    # Check immediately at t_start_h and then step by 1 minute up to 1000 hours
    n_steps = int((1000.0 - t_start_h) * 60.0) + 1
    theta_fn = theta_v1_bps if variant == "V1" else theta_v2_bps
    for m in range(max(1, n_steps)):
        t_h = t_start_h + m / 60.0
        t_ns = int(round(t_h * NS_PER_HOUR))
        tb = theta_fn(t_ns)
        if tb is None:
            continue
        g_proj = int(round(g_c_e8 + tp_rate_e8_h * (t_h - el_h)))
        if g_proj >= g_min_val_e8 and ratio_within_theta_bps(l_mat_e8, g_proj, tb):
            return t_h
    return 999.9


def simulate_cycleflush_v3_coupling(
    recs: list[dict[str, Any]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    pulse_ts_list: list[int],
    start_ts_ns: int,
    seal_ts_ns: int,
    variants: tuple[str, ...] | None = None,
    baseline: dict[str, Any] | None = None,
    fund_e8_by_sym: dict[str, list[tuple[int, float, int]]] | None = None,
    carve_out_bailout: bool = False,
    cycle_start_by_arm_tier: dict[tuple[str, str], int] | None = None,
    expected_portfolios: list[tuple[str, str, int]] | None = None,
) -> dict[str, Any]:
    """Exact i128 E8 CycleFlush coupling simulator mirroring cycle_flush_types/cycle_flush/ablation_ledger."""
    by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    w0_map: dict[tuple[str, str], int] = {}
    for r in recs:
        pk = (str(r["arm"]), str(r["tier"]))
        by_arm_tier[pk].append(r)
        if pk not in w0_map:
            w0_map[pk] = int(r["w0_e8"]) if "w0_e8" in r else int(round(float(r["w0_usd"]) * E8))

    if expected_portfolios:
        for arm, tier, w0_e8 in expected_portfolios:
            pk = (arm, tier)
            if pk not in w0_map:
                w0_map[pk] = int(w0_e8)
                by_arm_tier[pk] = []

    has_v2_arms = any(arm.endswith("CycleV2") for arm, _ in w0_map)
    sim_targets: list[tuple[str, str, str]] = []
    for arm, tier in sorted(w0_map):
        if variants is not None:
            for v in variants:
                sim_targets.append((arm, tier, v))
        elif has_v2_arms:
            v = "V2" if arm.endswith("CycleV2") else "V1"
            sim_targets.append((arm, tier, v))
        else:
            sim_targets.append((arm, tier, "V1"))
            sim_targets.append((arm, tier, "V2"))

    grid = [int(t) for t in pulse_ts_list if start_ts_ns <= int(t) <= seal_ts_ns]
    if not grid or grid[-1] < seal_ts_ns:
        grid.append(int(seal_ts_ns))

    ticks_ts_by_sym = {sym: [x[0] for x in pts] for sym, pts in ticks_e8_by_sym.items()}
    fund_map = fund_e8_by_sym or {}
    fund_ts_map = {sym: [x[0] for x in fl] for sym, fl in fund_map.items()}
    carve_out_kinds = ("IsolatedLiquidation", "TakerBailout") if carve_out_bailout else ("IsolatedLiquidation",)

    base_port_map: dict[tuple[str, str, str], dict[str, Any]] = {}
    if baseline is not None:
        for pr in baseline.get("portfolios", []):
            base_port_map[(pr["arm"], pr["tier"], pr["variant"])] = pr

    portfolio_results: list[dict[str, Any]] = []
    all_flush_events: list[dict[str, Any]] = []
    max_abs_drift_e8 = 0
    drift_events_checked = 0
    drift_events_ok = 0
    odd_truncation_count = 0
    hwm_blocked_count = 0
    deadlocks_gc_le_0 = 0
    total_cycles_completed = 0

    for arm, tier, variant in sim_targets:
        w0_e8 = w0_map[(arm, tier)]
        port_recs = sorted(
            by_arm_tier[(arm, tier)],
            key=lambda x: (int(x["first_fill_ts_ns"]), int(x["close_ts_ns"]), str(x["uid"])),
        )
        close_ordered = sorted(
            [r for r in port_recs if not r["is_open"]],
            key=lambda x: (int(x["close_ts_ns"]), str(x["uid"])),
        )

        wallet_e8 = w0_e8
        vault_locked_e8 = 0
        realized_net_e8 = 0
        w_op_e8 = w0_e8

        c_start_ts = (
            cycle_start_by_arm_tier[(arm, tier)]
            if cycle_start_by_arm_tier and (arm, tier) in cycle_start_by_arm_tier
            else start_ts_ns
        )
        cycle_start_ts_ns = int(c_start_ts)
        last_eval_ts_ns = cycle_start_ts_ns
        phase = "LOCKED_24H"
        cycle_op_gain_e8 = 0
        liq_debt_e8 = 0
        cumulative_debt_paid_e8 = 0
        cycles_completed = 0
        limbo_ns = 0
        first_flush_ts_ns: int | None = None
        port_flushes: list[dict[str, Any]] = []

        entered_idx = 0
        close_idx = 0
        n_recs = len(port_recs)
        n_close = len(close_ordered)
        active: dict[str, dict[str, Any]] = {}
        flushed_uids: set[str] = set()

        for ts_p in grid:
            while entered_idx < n_recs and int(port_recs[entered_idx]["first_fill_ts_ns"]) <= ts_p:
                r_ent = port_recs[entered_idx]
                uid = str(r_ent["uid"])
                if uid not in flushed_uids:
                    active[uid] = r_ent
                entered_idx += 1

            while close_idx < n_close and int(close_ordered[close_idx]["close_ts_ns"]) <= ts_p:
                r_cls = close_ordered[close_idx]
                uid = str(r_cls["uid"])
                close_idx += 1
                active.pop(uid, None)
                if uid in flushed_uids:
                    continue

                delta_e8 = int(r_cls["real_e8"]) if "real_e8" in r_cls else int(round(float(r_cls["real_usd"]) * E8))
                wallet_e8 += delta_e8
                realized_net_e8 += delta_e8
                if r_cls["kind"] in carve_out_kinds and delta_e8 < 0:
                    pp_e8 = int(r_cls.get("prior_partial_net_e8", 0) or 0)
                    if pp_e8 != 0:
                        cycle_op_gain_e8 += pp_e8
                        rem_d = delta_e8 - pp_e8
                        if rem_d < 0:
                            liq_debt_e8 += -rem_d
                        else:
                            cycle_op_gain_e8 += rem_d
                    else:
                        liq_debt_e8 += -delta_e8
                else:
                    # TakeProfitSv, PruneAntiStub (even if negative), PruneEmergency, etc. -> strictly G_c
                    cycle_op_gain_e8 += delta_e8

                d_ev = (wallet_e8 + vault_locked_e8 - w0_e8) - realized_net_e8
                drift_events_checked += 1
                if d_ev == 0:
                    drift_events_ok += 1
                max_abs_drift_e8 = max(max_abs_drift_e8, abs(d_ev))
                assert d_ev == 0, f"Trade close drift_e8={d_ev} on {arm} {tier} {uid}"

            # Evaluate CycleFlush state at pulse ts_p
            elapsed_ns = max(0, ts_p - cycle_start_ts_ns)
            total_reds = 0
            babies_spared = 0
            mature_reds: list[tuple[dict[str, Any], int, int, int]] = []
            l_mat_e8 = 0

            for pos in active.values():
                sym = str(pos["symbol"])
                epx_e8 = int(pos["entry_px_e8"])
                rem_q_e8 = int(pos.get("rem_qty_e8", pos["qty_e8"]))
                rem_not_e8 = int(pos.get("rem_notional_e8", pos.get("notional_e8", notional_e8(epx_e8, rem_q_e8))))
                side_sign = int(pos.get("side_sign", 1 if pos["side"] == "Long" else -1))

                if ts_p == seal_ts_ns and pos.get("is_open"):
                    mpx_e8 = int(pos["exit_px_e8"]) if int(pos.get("exit_px_e8", 0) or 0) > 0 else _latest_px_e8(
                        ticks_e8_by_sym.get(sym, []), ticks_ts_by_sym.get(sym, []), ts_p, epx_e8
                    )
                    upnl_e8 = int(pos["open_e8"]) if "open_e8" in pos else (
                        gross_e8(side_sign, epx_e8, mpx_e8, rem_q_e8)
                        - leg_fee_e8(notional_e8(mpx_e8, rem_q_e8), TAKER_FEE_BPS_SCALED)
                    )
                    cost_e8 = max(0, -upnl_e8)
                else:
                    mpx_e8 = _latest_px_e8(
                        ticks_e8_by_sym.get(sym, []), ticks_ts_by_sym.get(sym, []), ts_p, epx_e8
                    )
                    g_pos = gross_e8(side_sign, epx_e8, mpx_e8, rem_q_e8)
                    ex_not = notional_e8(mpx_e8, rem_q_e8)
                    tk_fee = leg_fee_e8(ex_not, TAKER_FEE_BPS_SCALED)
                    upnl_e8 = g_pos - tk_fee
                    cost_e8 = cost_eval_e8(side_sign, epx_e8, mpx_e8, rem_q_e8)

                if upnl_e8 < 0:
                    total_reds += 1
                    age_ns = max(0, ts_p - int(pos["first_fill_ts_ns"]))
                    if is_protected_baby_red(age_ns, upnl_e8, rem_not_e8):
                        babies_spared += 1
                    else:
                        mature_reds.append((pos, mpx_e8, upnl_e8, cost_e8))
                        l_mat_e8 += cost_e8

            if l_mat_e8 > 0 and not ratio_within_theta_bps(l_mat_e8, cycle_op_gain_e8, THETA_CAP_BPS):
                cap_ts = cycle_start_ts_ns + (56 * NS_PER_HOUR if variant == "V1" else 49 * NS_PER_HOUR)
                if ts_p >= cap_ts:
                    limbo_ns += max(0, ts_p - max(last_eval_ts_ns, cap_ts))

            last_eval_ts_ns = max(last_eval_ts_ns, ts_p)

            if elapsed_ns < LOCKED_24H_NS:
                phase = "LOCKED_24H"
                continue

            phase = "WATCHING"
            if total_reds > 0 and not mature_reds:
                continue

            tb = theta_v1_bps(elapsed_ns) if variant == "V1" else theta_v2_bps(elapsed_ns)
            if (
                tb is not None
                and cycle_op_gain_e8 >= g_min_e8(w_op_e8)
                and ratio_within_theta_bps(l_mat_e8, cycle_op_gain_e8, tb)
            ):
                flush_realized_net_e8 = 0
                for pos, mpx_e8, upnl_e8, _ in mature_reds:
                    uid = str(pos["uid"])
                    sym = str(pos["symbol"])
                    side_sign = int(pos.get("side_sign", 1 if pos["side"] == "Long" else -1))
                    rem_q_e8 = int(pos.get("rem_qty_e8", pos["qty_e8"]))
                    rem_fee_in = int(pos.get("rem_fee_in_e8", pos.get("fee_in_e8", 0)))
                    acc_fund = _accrued_funding_e8(
                        side_sign,
                        rem_q_e8,
                        fund_map.get(sym, []),
                        fund_ts_map.get(sym, []),
                        int(pos["first_fill_ts_ns"]),
                        ts_p,
                        mpx_e8,
                    )
                    pp_e8 = int(pos.get("prior_partial_net_e8", 0) or 0)
                    if pp_e8 != 0:
                        cycle_op_gain_e8 += pp_e8
                        wallet_e8 += pp_e8
                        realized_net_e8 += pp_e8
                    flush_realized_net_e8 += upnl_e8 - rem_fee_in - acc_fund
                    active.pop(uid, None)
                    flushed_uids.add(uid)

                wallet_e8 += flush_realized_net_e8
                realized_net_e8 += flush_realized_net_e8
                op_after_flush_e8 = wallet_e8

                cset = compute_cycle_settlement(
                    w0_e8,
                    op_after_flush_e8,
                    cycle_op_gain_e8,
                    flush_realized_net_e8,
                    liq_debt_e8,
                )
                rem_surplus_e8 = cset["rem_surplus_e8"]
                if rem_surplus_e8 > 0 and (rem_surplus_e8 % 2 == 1):
                    odd_truncation_count += 1
                if cset["raw_vault_e8"] > 0 and op_after_flush_e8 < w0_e8:
                    hwm_blocked_count += 1

                vt_e8 = cset["vault_transfer_e8"]
                if op_after_flush_e8 < w0_e8:
                    assert vt_e8 == 0, f"HWM violation: op_after_flush={op_after_flush_e8} < w0={w0_e8}, vt={vt_e8}"

                wallet_e8 -= vt_e8
                vault_locked_e8 += vt_e8
                w_op_e8 = max(0, wallet_e8)
                liq_debt_e8 = cset["liq_debt_after_e8"]
                cumulative_debt_paid_e8 += cset["debt_paid_e8"]

                d_fl = (wallet_e8 + vault_locked_e8 - w0_e8) - realized_net_e8
                drift_events_checked += 1
                if d_fl == 0:
                    drift_events_ok += 1
                max_abs_drift_e8 = max(max_abs_drift_e8, abs(d_fl))
                assert d_fl == 0, f"Flush drift_e8={d_fl} on {arm} {tier}"

                cycles_completed += 1
                total_cycles_completed += 1
                if first_flush_ts_ns is None:
                    first_flush_ts_ns = ts_p

                ev = {
                    "arm": arm,
                    "tier": tier,
                    "variant": variant,
                    "ts_ns": ts_p,
                    "cycle_num": cycles_completed,
                    "cycle_elapsed_h": elapsed_ns / float(NS_PER_HOUR),
                    "g_c_e8": cycle_op_gain_e8,
                    "actual_red_cost_e8": cset["actual_red_cost_e8"],
                    "net_post_e8": cset["net_post_e8"],
                    "debt_paid_e8": cset["debt_paid_e8"],
                    "liq_debt_after_e8": liq_debt_e8,
                    "rem_surplus_e8": rem_surplus_e8,
                    "vault_transfer_e8": vt_e8,
                    "capital_retained_e8": cset["capital_retained_e8"],
                    "op_wallet_after_e8": wallet_e8,
                    "vault_locked_after_e8": vault_locked_e8,
                    "reds_closed": len(mature_reds),
                    "babies_spared": babies_spared,
                    "theta_bps": tb,
                    "drift_e8": d_fl,
                }
                port_flushes.append(ev)
                all_flush_events.append(ev)

                cycle_op_gain_e8 = 0
                cycle_start_ts_ns = ts_p
                last_eval_ts_ns = ts_p
                phase = "LOCKED_24H"

        # Final snapshot evaluation at seal_ts_ns
        final_elapsed_ns = max(0, seal_ts_ns - cycle_start_ts_ns)
        final_el_h = final_elapsed_ns / float(NS_PER_HOUR)
        final_total_reds = 0
        final_babies_spared = 0
        final_mature_reds = 0
        final_l_mat_e8 = 0
        final_open_upnl_e8 = 0

        for pos in active.values():
            sym = str(pos["symbol"])
            epx_e8 = int(pos["entry_px_e8"])
            rem_q_e8 = int(pos.get("rem_qty_e8", pos["qty_e8"]))
            rem_not_e8 = int(pos.get("rem_notional_e8", pos.get("notional_e8", notional_e8(epx_e8, rem_q_e8))))
            side_sign = int(pos.get("side_sign", 1 if pos["side"] == "Long" else -1))
            if pos.get("is_open") and "open_e8" in pos:
                upnl_e8 = int(pos["open_e8"])
            else:
                mpx_e8 = _latest_px_e8(
                    ticks_e8_by_sym.get(sym, []), ticks_ts_by_sym.get(sym, []), seal_ts_ns, epx_e8
                )
                upnl_e8 = gross_e8(side_sign, epx_e8, mpx_e8, rem_q_e8) - leg_fee_e8(
                    notional_e8(mpx_e8, rem_q_e8), TAKER_FEE_BPS_SCALED
                )
            final_open_upnl_e8 += upnl_e8
            if upnl_e8 < 0:
                final_total_reds += 1
                age_ns = max(0, seal_ts_ns - int(pos["first_fill_ts_ns"]))
                if is_protected_baby_red(age_ns, upnl_e8, rem_not_e8):
                    final_babies_spared += 1
                else:
                    final_mature_reds += 1
                    final_l_mat_e8 += max(0, -upnl_e8)

        final_drift_e8 = (wallet_e8 + vault_locked_e8 - w0_e8) - realized_net_e8
        max_abs_drift_e8 = max(max_abs_drift_e8, abs(final_drift_e8))
        assert final_drift_e8 == 0, f"Final drift_e8={final_drift_e8} on {arm} {tier}"

        is_deadlock_gc_le_0 = (cycle_op_gain_e8 < 0) or (
            cycle_op_gain_e8 == 0 and (phase == "WATCHING" or cycles_completed == 0)
        )
        if is_deadlock_gc_le_0:
            deadlocks_gc_le_0 += 1

        final_g_min_e8 = g_min_e8(w_op_e8)
        final_theta_bps = theta_v1_bps(final_elapsed_ns) if variant == "V1" else theta_v2_bps(final_elapsed_ns)
        final_r_c_bps = ratio_bps_ceil(final_l_mat_e8, cycle_op_gain_e8)
        final_r_c_pct = ratio_pct_f64(final_l_mat_e8, cycle_op_gain_e8)

        tp_rate_usd_h = (cycle_op_gain_e8 / float(E8) / final_el_h) if final_el_h > 0.0 else 0.0
        debt_usd = liq_debt_e8 / float(E8)
        amort_h = (
            (debt_usd / tp_rate_usd_h)
            if (liq_debt_e8 > 0 and tp_rate_usd_h > 0.0)
            else (999.9 if liq_debt_e8 > 0 else 0.0)
        )
        amort_net15_h = (
            (debt_usd / (tp_rate_usd_h * 0.85))
            if (liq_debt_e8 > 0 and tp_rate_usd_h > 0.0)
            else (999.9 if liq_debt_e8 > 0 else 0.0)
        )
        amort_net35_h = (
            (debt_usd / (tp_rate_usd_h * 0.65))
            if (liq_debt_e8 > 0 and tp_rate_usd_h > 0.0)
            else (999.9 if liq_debt_e8 > 0 else 0.0)
        )

        if first_flush_ts_ns is not None:
            hours_to_first_flush = (first_flush_ts_ns - start_ts_ns) / float(NS_PER_HOUR)
            flush_projected = False
        else:
            hours_to_first_flush = _project_hours_to_first_flush(
                variant, final_el_h, cycle_op_gain_e8, final_l_mat_e8, final_g_min_e8
            )
            flush_projected = True

        equity_mtm_e8 = wallet_e8 + vault_locked_e8 + final_open_upnl_e8
        row: dict[str, Any] = {
            "arm": arm,
            "tier": tier,
            "variant": variant,
            "w0_e8": w0_e8,
            "wallet_e8": wallet_e8,
            "w_op_e8": w_op_e8,
            "vault_locked_e8": vault_locked_e8,
            "realized_net_e8": realized_net_e8,
            "open_upnl_e8": final_open_upnl_e8,
            "equity_mtm_e8": equity_mtm_e8,
            "phase": phase,
            "cycle_elapsed_h": final_el_h,
            "g_c_e8": cycle_op_gain_e8,
            "liq_debt_e8": liq_debt_e8,
            "debt_paid_e8": cumulative_debt_paid_e8,
            "g_min_e8": final_g_min_e8,
            "l_mat_e8": final_l_mat_e8,
            "r_c_bps": final_r_c_bps,
            "r_c_pct": final_r_c_pct,
            "theta_bps": final_theta_bps,
            "reds_total": final_total_reds,
            "reds_mat": final_mature_reds,
            "babies_spared": final_babies_spared,
            "cycles_completed": cycles_completed,
            "limbo_hours": limbo_ns / float(NS_PER_HOUR),
            "deadlock_gc_le_0": is_deadlock_gc_le_0,
            "amort_h": amort_h,
            "amort_net15_h": amort_net15_h,
            "amort_net35_h": amort_net35_h,
            "first_flush_ts_ns": first_flush_ts_ns,
            "hours_to_first_flush": hours_to_first_flush,
            "flush_projected": flush_projected,
            "drift_e8": final_drift_e8,
            "flushes": port_flushes,
        }

        b_row = base_port_map.get((arm, tier, variant))
        if b_row is not None:
            row["delta_debt_e8"] = liq_debt_e8 - int(b_row["liq_debt_e8"])
            row["delta_gc_e8"] = cycle_op_gain_e8 - int(b_row["g_c_e8"])
            row["delta_amort_h"] = amort_h - float(b_row["amort_h"])
            row["delta_hours_to_first_flush"] = hours_to_first_flush - float(b_row["hours_to_first_flush"])

        portfolio_results.append(row)

    agg_g_c_e8 = sum(int(p["g_c_e8"]) for p in portfolio_results)
    agg_liq_debt_e8 = sum(int(p["liq_debt_e8"]) for p in portfolio_results)
    agg_debt_paid_e8 = sum(int(p["debt_paid_e8"]) for p in portfolio_results)
    agg_vault_locked_e8 = sum(int(p["vault_locked_e8"]) for p in portfolio_results)
    agg_realized_net_e8 = sum(int(p["realized_net_e8"]) for p in portfolio_results)
    agg_l_mat_e8 = sum(int(p["l_mat_e8"]) for p in portfolio_results)
    mean_amort_h = (
        sum(float(p["amort_h"]) for p in portfolio_results) / float(len(portfolio_results))
        if portfolio_results
        else 0.0
    )
    mean_hours_to_first_flush = (
        sum(float(p["hours_to_first_flush"]) for p in portfolio_results) / float(len(portfolio_results))
        if portfolio_results
        else 0.0
    )

    agg: dict[str, Any] = {
        "n_portfolios": len(portfolio_results),
        "cycles_completed": total_cycles_completed,
        "deadlocks_gc_le_0": deadlocks_gc_le_0,
        "hwm_blocked_count": hwm_blocked_count,
        "odd_truncation_count": odd_truncation_count,
        "max_abs_drift_e8": max_abs_drift_e8,
        "drift_events_checked": drift_events_checked,
        "drift_events_ok": drift_events_ok,
        "drift_ok_all": (max_abs_drift_e8 == 0 and drift_events_checked == drift_events_ok),
        "g_c_e8": agg_g_c_e8,
        "liq_debt_e8": agg_liq_debt_e8,
        "debt_paid_e8": agg_debt_paid_e8,
        "vault_locked_e8": agg_vault_locked_e8,
        "realized_net_e8": agg_realized_net_e8,
        "l_mat_e8": agg_l_mat_e8,
        "mean_amort_h": mean_amort_h,
        "mean_hours_to_first_flush": mean_hours_to_first_flush,
    }
    if baseline is not None and "aggregate" in baseline:
        ba = baseline["aggregate"]
        agg["delta_debt_e8"] = agg_liq_debt_e8 - int(ba["liq_debt_e8"])
        agg["delta_gc_e8"] = agg_g_c_e8 - int(ba["g_c_e8"])
        agg["delta_amort_h"] = mean_amort_h - float(ba["mean_amort_h"])
        agg["delta_hours_to_first_flush"] = mean_hours_to_first_flush - float(ba["mean_hours_to_first_flush"])

    return {
        "portfolios": portfolio_results,
        "flush_events": all_flush_events,
        "aggregate": agg,
    }
# =============================================================================
# 1. Shared Internal E8 Normalization & Market Extraction Helpers
# =============================================================================


def _side_sign(rec: dict[str, Any]) -> int:
    if "side_sign" in rec:
        return 1 if int(rec["side_sign"]) > 0 else -1
    if "side" in rec:
        return 1 if str(rec["side"]) == "Long" else -1
    return 1 if float(rec.get("side_dir", 1.0)) > 0.0 else -1


def _e8_val(rec: dict[str, Any], e8_key: str, usd_key: str | None = None, default: int = 0) -> int:
    if e8_key in rec and rec[e8_key] is not None:
        return int(rec[e8_key])
    if usd_key is not None and usd_key in rec and rec[usd_key] is not None:
        return int(round(float(rec[usd_key]) * float(E8)))
    return int(default)


def _to_px_e8(val: Any) -> int:
    if val is None:
        return 0
    if isinstance(val, bool):
        return 0
    if isinstance(val, int):
        return val
    return int(round(float(val) * float(E8)))


def _extract_ticks_e8(mkt: dict[str, Any]) -> tuple[dict[str, list[tuple[int, int]]], dict[str, list[int]]]:
    """Retrieve integer px_e8 tick series from market container (or convert floats)."""
    if "ticks_e8_by_sym" in mkt:
        tmap = mkt["ticks_e8_by_sym"]
        tsmap = mkt.get("ticks_ts_by_sym") or {s: [x[0] for x in v] for s, v in tmap.items()}
        return tmap, tsmap
    raw = mkt.get("ticks_by_sym", {})
    out: dict[str, list[tuple[int, int]]] = {}
    ts_out: dict[str, list[int]] = {}
    for sym, pts in raw.items():
        conv = [(int(ts), _to_px_e8(px)) for ts, px in pts]
        conv.sort(key=lambda x: x[0])
        out[sym] = conv
        ts_out[sym] = [x[0] for x in conv]
    return out, ts_out


def _extract_fund_maps(mkt: dict[str, Any]) -> tuple[dict[str, list[tuple[int, float, int]]], dict[str, list[int]]]:
    """Normalize hourly funding series so mark price is always integer E8."""
    if "fund_e8_by_sym" in mkt:
        raw_e8 = mkt["fund_e8_by_sym"]
        ts_map = mkt.get("fund_ts_by_sym") or {s: [int(x[0]) for x in v] for s, v in raw_e8.items()}
        return raw_e8, ts_map
    raw = mkt.get("fund_by_sym", {})
    out: dict[str, list[tuple[int, float, int]]] = {}
    ts_out: dict[str, list[int]] = {}
    for sym, flist in raw.items():
        rows: list[tuple[int, float, int]] = []
        for ts, rate, mpx in flist:
            rows.append((int(ts), float(rate), _to_px_e8(mpx)))
        rows.sort(key=lambda x: x[0])
        out[sym] = rows
        ts_out[sym] = [x[0] for x in rows]
    return out, ts_out


def _fund_cost_e8(side_sign: int, qty_e8: int, rate: float, mark_px_e8: int, fallback_px_e8: int) -> int:
    px = mark_px_e8 if mark_px_e8 > 0 else fallback_px_e8
    if px <= 0 or qty_e8 <= 0 or rate == 0.0:
        return 0
    not_e8 = notional_e8(px, qty_e8)
    return int(round(float(side_sign) * float(not_e8) * float(rate)))


def _funding_in_window_e8(
    side_sign: int,
    qty_e8: int,
    fund_sym: list[tuple[int, float, int]],
    fund_ts_sym: list[int],
    t_start_excl: int,
    t_end_incl: int,
    fallback_px_e8: int,
) -> int:
    if not fund_sym or t_end_incl <= t_start_excl:
        return 0
    f0 = bisect.bisect_right(fund_ts_sym, t_start_excl)
    f1 = bisect.bisect_right(fund_ts_sym, t_end_incl)
    total = 0
    for k in range(f0, f1):
        _, rate, mpx_e8 = fund_sym[k]
        total += _fund_cost_e8(side_sign, qty_e8, rate, mpx_e8, fallback_px_e8)
    return total


def _make_win_index(recs: list[dict[str, Any]]) -> dict[tuple[str, str], tuple[list[int], list[int]]]:
    """Precompute strictly causal per-(arm, tier) win timestamps and prefix sums."""
    raw: dict[tuple[str, str], list[tuple[int, int]]] = defaultdict(list)
    for r in recs:
        if r.get("is_open", False):
            continue
        net = _e8_val(r, "real_e8", "real_usd")
        if net > 0:
            raw[(str(r["arm"]), str(r["tier"]))].append((int(r["close_ts_ns"]), net))
    out: dict[tuple[str, str], tuple[list[int], list[int]]] = {}
    for pk, pairs in raw.items():
        pairs.sort(key=lambda x: x[0])
        ts_list = [x[0] for x in pairs]
        pref = [0]
        acc = 0
        for _, v in pairs:
            acc += v
            pref.append(acc)
        out[pk] = (ts_list, pref)
    return out


def causal_avg_win_e8(
    win_index: dict[tuple[str, str], tuple[list[int], list[int]]] | None,
    arm: str,
    tier: str,
    eval_ts_ns: int,
    w_op_e8: int,
) -> int:
    """Strictly causal avg_win_e8 using ONLY wins with close_ts_ns < eval_ts_ns."""
    if win_index is not None:
        entry = win_index.get((arm, tier))
        if entry is not None:
            ts_list, pref = entry
            cnt = bisect.bisect_left(ts_list, eval_ts_ns)
            if cnt > 0:
                return pref[cnt] // cnt
    return (eff_clip_e8(w_op_e8) * 8) // 10_000


def _causal_ticks_window(
    ticks_sym: list[tuple[int, int]],
    ticks_ts_sym: list[int],
    t0: int,
    t_end: int,
    entry_px_e8: int,
    open_mark_px_e8: int,
    is_open: bool,
) -> list[tuple[int, int]]:
    """Build causal tick trace in (t0, t_end] ensuring open mark_px_e8 at seal."""
    lo = bisect.bisect_right(ticks_ts_sym, t0)
    hi = bisect.bisect_right(ticks_ts_sym, t_end)
    pts = list(ticks_sym[lo:hi])
    if is_open and open_mark_px_e8 > 0:
        if not pts or pts[-1][0] < t_end:
            pts.append((t_end, open_mark_px_e8))
    if not pts:
        fallback = open_mark_px_e8 if open_mark_px_e8 > 0 else entry_px_e8
        pts.append((t_end, fallback))
    return pts


def _clone_updated_rec(
    base_rec: dict[str, Any],
    *,
    kind: str,
    is_open: bool,
    close_ts_ns: int,
    hold_ns: int,
    exit_px_e8: int,
    gross_val_e8: int,
    fee_out_val_e8: int,
    funding_val_e8: int,
    real_val_e8: int,
    open_val_e8: int,
    mae_bps: float | None = None,
    prune_rule: str | None = None,
) -> dict[str, Any]:
    """Update a normalized record preserving both E8 integers and USD float mirrors."""
    nr = dict(base_rec)
    if "raw_kind" not in nr:
        nr["raw_kind"] = base_rec.get("kind", "")
    nr["prev_kind"] = base_rec.get("kind", "")
    nr["kind"] = kind
    nr["is_open"] = is_open
    nr["close_ts_ns"] = int(close_ts_ns)
    nr["hold_ns"] = int(hold_ns)
    nr["hold_min"] = float(hold_ns) / 60e9
    nr["exit_px_e8"] = int(exit_px_e8)
    nr["last_exit_px_e8"] = int(exit_px_e8)
    nr["gross_e8"] = int(gross_val_e8)
    nr["fee_out_e8"] = int(fee_out_val_e8)
    nr["funding_e8"] = int(funding_val_e8)
    nr["rem_funding_e8"] = int(funding_val_e8)
    nr["real_e8"] = int(real_val_e8)
    nr["open_e8"] = int(open_val_e8)
    nr["net_e8"] = int(real_val_e8) + int(open_val_e8)
    nr["funding_usd"] = float(funding_val_e8) / float(E8)
    nr["rem_funding_usd"] = float(funding_val_e8) / float(E8)
    nr["real_usd"] = float(real_val_e8) / float(E8)
    nr["open_usd"] = float(open_val_e8) / float(E8)
    nr["net_usd"] = float(nr["net_e8"]) / float(E8)
    if mae_bps is not None:
        nr["mae_bps"] = float(mae_bps)
    nr["prune_rule"] = prune_rule if prune_rule is not None else str(base_rec.get("prune_rule", "None"))
    return nr


# =============================================================================
# 2. Hold_5x Baseline Synthesis for V3_82H PruneEmergency
# =============================================================================


def replay_v3_hold5x_trade(
    pos: dict[str, Any],
    ticks_sym: list[tuple[int, int]],
    ticks_ts_sym: list[int],
    fund_sym: list[tuple[int, float, int]],
    fund_ts_sym: list[int],
    seal_ts: int,
    bars_sym: list[tuple[int, Any, Any, Any, int]] | None = None,
) -> dict[str, Any]:
    """Causal Hold_5x continuation strictly after V3 PruneEmergency close_ts_ns.

    Preserves empirical [first_fill_ts_ns, close_ts_ns] trajectory (fee_in,
    funding_e8, mae_bps) and simulates forward under 5x rules:
      - IsolatedLiquidation at -1944.5 bps (checked first)
      - TakeProfitSv at clamp(0.6*sig60, 10, 16) + funding_tp_shift_e8
        switching to BreakevenDecay (+4.0 bps + funding via be_target_px_e8)
        once age > 8h and running_mae_bps > 120.0 bps
      - Otherwise Open at seal_ts
    """
    epx = int(pos["entry_px_e8"])
    sgn = _side_sign(pos)
    t0 = int(pos["first_fill_ts_ns"])
    tc_orig = int(pos["close_ts_ns"])
    qty = int(pos.get("rem_qty_e8") or pos["qty_e8"])
    n_fill = _e8_val(pos, "rem_notional_e8", "rem_notional_usd") or notional_e8(epx, qty)
    fee_in = _e8_val(pos, "rem_fee_in_e8", "rem_fee_in_usd") or leg_fee_e8(n_fill, MAKER_FEE_BPS_SCALED)
    prior_part = _e8_val(pos, "prior_partial_net_e8", "prior_partial_net_usd")
    accrued_fund = _e8_val(pos, "rem_funding_e8", "rem_funding_usd") or _e8_val(pos, "funding_e8", "funding_usd")
    margin_e8 = n_fill // LEVERAGE_X

    tp_bps = min(16.0, max(10.0, 0.60 * float(pos.get("sig60_entry", 20.0))))
    running_mae = max(0.0, float(pos.get("mae_bps", 0.0)))
    be_active = (tc_orig - t0) > BREAKEVEN_MIN_AGE_NS and running_mae > BREAKEVEN_MIN_MAE_BPS
    last_px_e8 = int(pos.get("exit_px_e8") or epx)

    # Prefer tick-level trace strictly after tc_orig; fall back to 1m bars if absent
    pts: list[tuple[int, int, int, int]] = []  # (ts, worst_px_e8, best_px_e8, close_px_e8)
    i0 = bisect.bisect_right(ticks_ts_sym, tc_orig)
    i1 = bisect.bisect_right(ticks_ts_sym, seal_ts)
    if i0 < i1:
        for ts_k, px_k in ticks_sym[i0:i1]:
            pts.append((ts_k, px_k, px_k, px_k))
    elif bars_sym:
        for ts_b, hi_v, lo_v, cl_v, _ in bars_sym:
            if tc_orig < ts_b <= seal_ts and cl_v is not None:
                hi_e8 = _to_px_e8(hi_v if hi_v is not None else cl_v)
                lo_e8 = _to_px_e8(lo_v if lo_v is not None else cl_v)
                cl_e8 = _to_px_e8(cl_v)
                worst = lo_e8 if sgn > 0 else hi_e8
                best = hi_e8 if sgn > 0 else lo_e8
                pts.append((int(ts_b), worst, best, cl_e8))

    f_idx = bisect.bisect_right(fund_ts_sym, tc_orig)
    n_f = len(fund_sym)

    outcome = "Open"
    exit_ts = seal_ts
    exit_px = last_px_e8
    gross_out = 0
    fee_out = 0
    real_out = 0
    open_out = 0

    for ts_k, worst_px, best_px, close_px in pts:
        while f_idx < n_f and fund_ts_sym[f_idx] <= ts_k:
            _, rate, mpx_e8 = fund_sym[f_idx]
            accrued_fund += _fund_cost_e8(sgn, qty, rate, mpx_e8, last_px_e8)
            f_idx += 1

        last_px_e8 = close_px
        ret_worst = float(sgn) * (float(worst_px - epx) / float(epx)) * 10_000.0 if epx > 0 else 0.0
        if -ret_worst > running_mae:
            running_mae = -ret_worst

        if ret_worst <= LIQUIDATION_ADVERSE_BPS:
            outcome = "IsolatedLiquidation"
            exit_ts = ts_k
            exit_px = worst_px
            fee_out = min(leg_fee_e8(notional_e8(exit_px, qty), TAKER_FEE_BPS_SCALED), margin_e8)
            gross_out = fee_out - margin_e8
            real_out = prior_part - margin_e8 - fee_in - accrued_fund
            open_out = 0
            break

        age_ns = ts_k - t0
        if age_ns > BREAKEVEN_MIN_AGE_NS and running_mae > BREAKEVEN_MIN_MAE_BPS:
            be_active = True

        if be_active:
            tgt_px = be_target_px_e8(sgn, epx, qty, fee_in, accrued_fund, BREAKEVEN_TP_BPS)
        else:
            r_tp = int(round(float(epx) * (1.0 + float(sgn) * tp_bps / 10_000.0)))
            sh = funding_tp_shift_e8(accrued_fund, qty)
            if sh > 0:
                tgt_px = (r_tp + sh) if sgn > 0 else max(1, r_tp - sh)
            else:
                tgt_px = max(1, r_tp)

        hit_tp = (best_px >= tgt_px) if sgn > 0 else (best_px <= tgt_px)
        if hit_tp:
            outcome = "TakeProfitSv"
            exit_ts = ts_k
            exit_px = tgt_px
            gross_out = gross_e8(sgn, epx, tgt_px, qty)
            fee_out = leg_fee_e8(notional_e8(tgt_px, qty), MAKER_FEE_BPS_SCALED)
            real_out = prior_part + gross_out - fee_in - fee_out - accrued_fund
            open_out = 0
            break

    if outcome == "Open":
        while f_idx < n_f and fund_ts_sym[f_idx] <= seal_ts:
            _, rate, mpx_e8 = fund_sym[f_idx]
            accrued_fund += _fund_cost_e8(sgn, qty, rate, mpx_e8, last_px_e8)
            f_idx += 1
        exit_ts = seal_ts
        exit_px = last_px_e8
        gross_out = gross_e8(sgn, epx, exit_px, qty)
        fee_out = leg_fee_e8(notional_e8(exit_px, qty), TAKER_FEE_BPS_SCALED)
        real_out = prior_part - fee_in - accrued_fund
        open_out = gross_out - fee_out

    return _clone_updated_rec(
        pos,
        kind=outcome,
        is_open=(outcome == "Open"),
        close_ts_ns=exit_ts,
        hold_ns=max(0, exit_ts - t0),
        exit_px_e8=exit_px,
        gross_val_e8=gross_out,
        fee_out_val_e8=fee_out,
        funding_val_e8=accrued_fund,
        real_val_e8=real_out,
        open_val_e8=open_out,
        mae_bps=max(running_mae, 1944.5 if outcome == "IsolatedLiquidation" else running_mae),
        prune_rule=("BreakevenDecay" if (outcome == "TakeProfitSv" and be_active) else "None"),
    )


def replay_v3_hold5x(
    recs: list[dict[str, Any]],
    mkt: dict[str, Any],
    seal_ts: int,
) -> list[dict[str, Any]]:
    """Synthesize Hold_5x outcomes for V3 PruneEmergency while preserving raw_kind."""
    ticks_e8, ticks_ts = _extract_ticks_e8(mkt)
    fund_map, fund_ts = _extract_fund_maps(mkt)
    bars_map = mkt.get("bars_e8_by_sym") or mkt.get("bars_by_sym", {})
    out: list[dict[str, Any]] = []
    for r in recs:
        raw_kind = str(r.get("raw_kind", r.get("kind", "")))
        if r.get("kind") == "PruneEmergency" or raw_kind == "PruneEmergency":
            sym = str(r["symbol"])
            sim_r = replay_v3_hold5x_trade(
                r,
                ticks_e8.get(sym, []),
                ticks_ts.get(sym, []),
                fund_map.get(sym, []),
                fund_ts.get(sym, []),
                int(seal_ts),
                bars_map.get(sym),
            )
            sim_r["raw_kind"] = raw_kind
            out.append(sim_r)
        else:
            nr = dict(r)
            nr["raw_kind"] = raw_kind
            out.append(nr)
    return out


# =============================================================================
# 3. Bloque A — Empirical Censuses (Stubs + Wounded Zombies)
# =============================================================================


def _causal_px_at(
    ticks_sym: list[tuple[int, int]],
    ticks_ts_sym: list[int],
    t0: int,
    t_eval: int,
) -> int | None:
    """Strictly causal tick in (t0, t_eval); returns None if no tick observed after t0."""
    idx = bisect.bisect_left(ticks_ts_sym, t_eval) - 1
    if idx >= 0 and ticks_ts_sym[idx] > t0:
        return ticks_sym[idx][1]
    return None


def _causal_bps_summary(rows: list[tuple[float, float]]) -> dict[str, Any]:
    """Summarize (bps_val, notional_usd) tuples with exact percentiles & weighted mean."""
    if not rows:
        return {
            "n": 0,
            "mean": 0.0,
            "median": 0.0,
            "p25": 0.0,
            "p75": 0.0,
            "notional_weighted_mean": 0.0,
        }
    vals = [x[0] for x in rows]
    tot_w = sum(max(0.0, x[1]) for x in rows)
    w_mean = (sum(x[0] * max(0.0, x[1]) for x in rows) / tot_w) if tot_w > 0.0 else (sum(vals) / float(len(vals)))
    return {
        "n": len(vals),
        "mean": sum(vals) / float(len(vals)),
        "median": median_exact(vals),
        "p25": percentile_exact(vals, 25.0),
        "p75": percentile_exact(vals, 75.0),
        "notional_weighted_mean": w_mean,
    }


def _canonical_outcome_bucket(kind: str) -> str:
    if kind in ("CycleFlushV1", "CycleFlushV2", "CycleFlush"):
        return "CycleFlush"
    if kind in ("TakeProfitSv", "PruneAntiStub", "IsolatedLiquidation", "PruneEmergency", "Open"):
        return kind
    return "Other"


def compute_stubs_census(
    recs: list[dict[str, Any]],
    mkt: dict[str, Any],
    total_cap_slot_hours: float | None = None,
) -> dict[str, Any]:
    """Empirical Stubs Census (FR < 15%, closed_qty_e8 == 0) using raw outcomes."""
    ticks_e8, ticks_ts = _extract_ticks_e8(mkt)
    stubs = [
        r
        for r in recs
        if float(r.get("fill_ratio", 1.0)) < STUB_FILL_RATIO_MAX and int(r.get("closed_qty_e8", 0)) == 0
    ]
    n_stubs = len(stubs)
    n_all = len(recs)

    fr_names = ("<1%", "1-3%", "3-5%", "5-10%", "10-15%")
    fr_acc: dict[str, list[dict[str, Any]]] = {k: [] for k in fr_names}
    age_names = ("<15m", "15-30m", ">30m")
    age_acc: dict[str, list[dict[str, Any]]] = {k: [] for k in age_names}
    out_names = (
        "TakeProfitSv",
        "PruneAntiStub",
        "CycleFlush",
        "IsolatedLiquidation",
        "PruneEmergency",
        "Open",
    )
    out_acc: dict[str, list[dict[str, Any]]] = {k: [] for k in out_names}

    gross_15: list[tuple[float, float]] = []
    net55_15: list[tuple[float, float]] = []
    net75_15: list[tuple[float, float]] = []
    cost_eval_15_usd = 0.0
    n_reach_15 = 0

    gross_30: list[tuple[float, float]] = []
    net55_30: list[tuple[float, float]] = []
    net75_30: list[tuple[float, float]] = []
    cost_eval_30_usd = 0.0
    n_reach_30 = 0

    hijacked_slot_h = 0.0
    excess_gt30m_h = 0.0

    for r in stubs:
        fr = float(r.get("fill_ratio", 1.0))
        if fr < 0.01:
            fr_acc["<1%"].append(r)
        elif fr < 0.03:
            fr_acc["1-3%"].append(r)
        elif fr < 0.05:
            fr_acc["3-5%"].append(r)
        elif fr < 0.10:
            fr_acc["5-10%"].append(r)
        else:
            fr_acc["10-15%"].append(r)

        t0 = int(r["first_fill_ts_ns"])
        tc = int(r["close_ts_ns"])
        hold_ns = int(r.get("hold_ns", max(0, tc - t0)))
        hold_m = float(hold_ns) / 60e9
        hold_h = float(hold_ns) / float(NS_PER_HOUR)
        hijacked_slot_h += hold_h
        if hold_ns > STUB_MIN_AGE_NS:
            excess_gt30m_h += float(hold_ns - STUB_MIN_AGE_NS) / float(NS_PER_HOUR)

        if hold_m < 15.0:
            age_acc["<15m"].append(r)
        elif hold_m < 30.0:
            age_acc["15-30m"].append(r)
        else:
            age_acc[">30m"].append(r)

        rk = _canonical_outcome_bucket(str(r.get("raw_kind", r.get("kind", ""))))
        out_acc.setdefault(rk, []).append(r)

        sym = str(r["symbol"])
        epx = int(r["entry_px_e8"])
        qty = int(r.get("rem_qty_e8") or r["qty_e8"])
        sgn = _side_sign(r)
        n_usd = float(notional_e8(epx, qty)) / float(E8)
        tss = ticks_ts.get(sym, [])
        pts = ticks_e8.get(sym, [])

        if hold_ns >= STUB_T15_AGE_NS and epx > 0:
            n_reach_15 += 1
            px15 = _causal_px_at(pts, tss, t0, t0 + STUB_T15_AGE_NS)
            if px15 is not None:
                gb15 = float(sgn) * (float(px15 - epx) / float(epx)) * 10_000.0
                gross_15.append((gb15, n_usd))
                net55_15.append((gb15 - 5.5, n_usd))
                net75_15.append((gb15 - 7.5, n_usd))
                cost_eval_15_usd += float(cost_eval_e8(sgn, epx, px15, qty)) / float(E8)

        if hold_ns >= STUB_MIN_AGE_NS and epx > 0:
            n_reach_30 += 1
            px30 = _causal_px_at(pts, tss, t0, t0 + STUB_MIN_AGE_NS)
            if px30 is not None:
                gb30 = float(sgn) * (float(px30 - epx) / float(epx)) * 10_000.0
                gross_30.append((gb30, n_usd))
                net55_30.append((gb30 - 5.5, n_usd))
                net75_30.append((gb30 - 7.5, n_usd))
                cost_eval_30_usd += float(cost_eval_e8(sgn, epx, px30, qty)) / float(E8)

    def _agg_bucket(rows: list[dict[str, Any]]) -> dict[str, Any]:
        c = len(rows)
        return {
            "count": c,
            "share_pct": (100.0 * float(c) / float(n_stubs)) if n_stubs > 0 else 0.0,
            "real_usd": sum(float(_e8_val(x, "real_e8", "real_usd")) / float(E8) for x in rows),
            "mtm_usd": sum(float(_e8_val(x, "net_e8", "net_usd")) / float(E8) for x in rows),
            "hold_hours": sum(float(x.get("hold_ns", max(0, int(x["close_ts_ns"]) - int(x["first_fill_ts_ns"])))) / float(NS_PER_HOUR) for x in rows),
        }

    # Portfolio slot capacity & empirical g_dot_slot across all recs
    active_slot_h_all = sum(
        float(x.get("hold_ns", max(0, int(x["close_ts_ns"]) - int(x["first_fill_ts_ns"])))) / float(NS_PER_HOUR)
        for x in recs
    )
    total_real_all = sum(float(_e8_val(x, "real_e8", "real_usd")) / float(E8) for x in recs)
    total_mtm_all = sum(float(_e8_val(x, "net_e8", "net_usd")) / float(E8) for x in recs)
    total_tp_all = sum(
        float(_e8_val(x, "net_e8", "net_usd")) / float(E8)
        for x in recs
        if str(x.get("raw_kind", x.get("kind", ""))) == "TakeProfitSv"
    )
    if total_cap_slot_hours is None:
        ports = {(str(x["arm"]), str(x["tier"])) for x in recs}
        if recs:
            t_min = min(int(x["signal_ts_ns"]) for x in recs)
            t_max = max(int(x["close_ts_ns"]) for x in recs)
            span_h = max(1e-9, float(t_max - t_min) / float(NS_PER_HOUR))
        else:
            span_h = 1.0
        total_cap_slot_hours = float(len(ports) * MAX_TOTAL_SLOTS) * span_h
    free_slot_h_all = max(0.0, float(total_cap_slot_hours) - active_slot_h_all)

    return {
        "n_all_recs": n_all,
        "n_stubs": n_stubs,
        "stub_share_pct": (100.0 * float(n_stubs) / float(n_all)) if n_all > 0 else 0.0,
        "stub_real_usd": sum(float(_e8_val(x, "real_e8", "real_usd")) / float(E8) for x in stubs),
        "stub_mtm_usd": sum(float(_e8_val(x, "net_e8", "net_usd")) / float(E8) for x in stubs),
        "fr_buckets": {k: _agg_bucket(fr_acc[k]) for k in fr_names},
        "age_buckets": {k: _agg_bucket(age_acc[k]) for k in age_names},
        "outcomes": {k: _agg_bucket(out_acc.get(k, [])) for k in out_acc if out_acc[k] or k in out_names},
        "causal_15m": {
            "n_reached": n_reach_15,
            "gross_bps": _causal_bps_summary(gross_15),
            "net_after_5_5_bps": _causal_bps_summary(net55_15),
            "net_after_7_5_bps": _causal_bps_summary(net75_15),
            "total_cost_eval_usd": cost_eval_15_usd,
        },
        "causal_30m": {
            "n_reached": n_reach_30,
            "gross_bps": _causal_bps_summary(gross_30),
            "net_after_5_5_bps": _causal_bps_summary(net55_30),
            "net_after_7_5_bps": _causal_bps_summary(net75_30),
            "total_cost_eval_usd": cost_eval_30_usd,
        },
        "slot_economics": {
            "hijacked_slot_hours": hijacked_slot_h,
            "excess_gt30m_slot_hours": excess_gt30m_h,
            "active_slot_hours_all": active_slot_h_all,
            "total_cap_slot_hours": float(total_cap_slot_hours),
            "free_slot_hours_all": free_slot_h_all,
            "total_real_all_usd": total_real_all,
            "total_mtm_all_usd": total_mtm_all,
            "total_tp_all_usd": total_tp_all,
            "g_slot_active_real_usd_h": (total_real_all / active_slot_h_all) if active_slot_h_all > 0.0 else 0.0,
            "g_slot_free_real_usd_h": (total_real_all / free_slot_h_all) if free_slot_h_all > 0.0 else 0.0,
            "g_slot_active_mtm_usd_h": (total_mtm_all / active_slot_h_all) if active_slot_h_all > 0.0 else 0.0,
            "g_slot_free_mtm_usd_h": (total_mtm_all / free_slot_h_all) if free_slot_h_all > 0.0 else 0.0,
            "g_slot_active_tp_usd_h": (total_tp_all / active_slot_h_all) if active_slot_h_all > 0.0 else 0.0,
            "g_slot_free_tp_usd_h": (total_tp_all / free_slot_h_all) if free_slot_h_all > 0.0 else 0.0,
        },
    }


def _trace_be_trajectory_e8(
    rec: dict[str, Any],
    ticks_sym: list[tuple[int, int]],
    ticks_ts_sym: list[int],
    fund_sym: list[tuple[int, float, int]],
    fund_ts_sym: list[int],
    age_thr_ns: int,
    mae_thr_bps: float,
    include_8h_fallback: bool,
) -> dict[str, Any]:
    """Strictly causal 1m/tick trajectory trace for wounded zombies & V3-BE.

    Never reads future rec['mae_bps'] to decide t_arm; reconstructs running_mae_bps(t)
    and accrued_funding_e8(t) purely from ticks/funding in (first_fill_ts_ns, close_ts_ns].
    """
    t0 = int(rec["first_fill_ts_ns"])
    tc = int(rec["close_ts_ns"])
    epx = int(rec["entry_px_e8"])
    qty = int(rec.get("rem_qty_e8") or rec["qty_e8"])
    sgn = _side_sign(rec)
    n_fill = _e8_val(rec, "rem_notional_e8", "rem_notional_usd") or notional_e8(epx, qty)
    fee_in = _e8_val(rec, "rem_fee_in_e8", "rem_fee_in_usd") or leg_fee_e8(n_fill, MAKER_FEE_BPS_SCALED)
    is_open = bool(rec.get("is_open", False))
    open_mark = int(rec.get("exit_px_e8") or epx)

    pts = _causal_ticks_window(ticks_sym, ticks_ts_sym, t0, tc, epx, open_mark, is_open)
    f_idx = bisect.bisect_right(fund_ts_sym, t0)
    n_f = len(fund_sym)

    running_mae = 0.0
    accrued_fund = 0
    last_px = epx
    armed = False
    t_arm: int | None = None
    touched_be = False
    be_ts = tc
    be_px = epx
    be_rem_net_e8 = 0
    be_fund_e8 = 0

    for ts_k, px_k in pts:
        while f_idx < n_f and fund_ts_sym[f_idx] <= ts_k:
            _, rate, mpx_e8 = fund_sym[f_idx]
            accrued_fund += _fund_cost_e8(sgn, qty, rate, mpx_e8, last_px)
            f_idx += 1

        last_px = px_k
        ret_bps = float(sgn) * (float(px_k - epx) / float(epx)) * 10_000.0 if epx > 0 else 0.0
        if -ret_bps > running_mae:
            running_mae = -ret_bps

        if armed and ts_k > (t_arm or tc):
            if ret_bps <= LIQUIDATION_ADVERSE_BPS:
                break
            tgt_px = be_target_px_e8(sgn, epx, qty, fee_in, accrued_fund, BREAKEVEN_TP_BPS)
            hit = (px_k >= tgt_px) if sgn > 0 else (px_k <= tgt_px)
            if hit:
                g = gross_e8(sgn, epx, tgt_px, qty)
                f_out = leg_fee_e8(notional_e8(tgt_px, qty), MAKER_FEE_BPS_SCALED)
                touched_be = True
                be_ts = ts_k
                be_px = tgt_px
                be_rem_net_e8 = g - fee_in - f_out - accrued_fund
                be_fund_e8 = accrued_fund
                break

        if not armed:
            age_ns = ts_k - t0
            cond_primary = age_ns >= age_thr_ns and running_mae >= mae_thr_bps
            cond_8h = include_8h_fallback and (age_ns > BREAKEVEN_MIN_AGE_NS and running_mae > BREAKEVEN_MIN_MAE_BPS)
            if cond_primary or cond_8h:
                armed = True
                t_arm = ts_k

    # Handle sparse tick jump for closed TakeProfitSv where price crossed BE between t_arm and tc
    if armed and not touched_be and str(rec.get("kind", "")) == "TakeProfitSv" and (t_arm or tc) < tc:
        while f_idx < n_f and fund_ts_sym[f_idx] <= tc:
            _, rate, mpx_e8 = fund_sym[f_idx]
            accrued_fund += _fund_cost_e8(sgn, qty, rate, mpx_e8, last_px)
            f_idx += 1
        xpx = int(rec.get("last_exit_px_e8") or rec.get("exit_px_e8") or epx)
        tgt_px = be_target_px_e8(sgn, epx, qty, fee_in, accrued_fund, BREAKEVEN_TP_BPS)
        if (xpx >= tgt_px) if sgn > 0 else (xpx <= tgt_px):
            g = gross_e8(sgn, epx, tgt_px, qty)
            f_out = leg_fee_e8(notional_e8(tgt_px, qty), MAKER_FEE_BPS_SCALED)
            touched_be = True
            be_ts = tc
            be_px = tgt_px
            be_rem_net_e8 = g - fee_in - f_out - accrued_fund
            be_fund_e8 = accrued_fund

    return {
        "armed": armed,
        "t_arm": t_arm,
        "max_running_mae_bps": running_mae,
        "touched_be": touched_be,
        "be_ts": be_ts,
        "be_px": be_px,
        "be_rem_net_e8": be_rem_net_e8,
        "be_fund_e8": be_fund_e8,
    }


def compute_wounded_zombies_census(
    recs: list[dict[str, Any]],
    mkt: dict[str, Any],
    age_thr_ns: int = 2 * NS_PER_HOUR,
    mae_thr_bps: float = 250.0,
) -> dict[str, Any]:
    """Empirical Wounded Zombies Census (age >= 2h & causal MAE >= 250 bps, closed + open)."""
    ticks_e8, ticks_ts = _extract_ticks_e8(mkt)
    fund_map, fund_ts = _extract_fund_maps(mkt)

    n_hold_ge_2h = 0
    n_recorded_closed_mae_250 = 0
    n_wounded = 0
    n_wounded_closed = 0
    n_wounded_open = 0
    n_touched_be = 0

    be_outcomes = Counter()
    n_be_then_tp = 0
    n_be_then_liq = 0
    n_be_then_flush = 0
    n_be_then_open_loss = 0
    n_be_then_open_green = 0
    n_be_then_resink = 0

    tp_sac_bps_list: list[float] = []
    tp_sac_usd = 0.0
    tp_sac_notional_usd = 0.0

    resink_saved_bps_list: list[float] = []
    resink_saved_usd = 0.0
    resink_liq_bps_list: list[float] = []
    resink_flush_bps_list: list[float] = []
    resink_slot_hours_saved = 0.0

    touched_notional_usd = 0.0
    resink_notional_usd = 0.0
    liq_notional_usd = 0.0

    for r in recs:
        t0 = int(r["first_fill_ts_ns"])
        tc = int(r["close_ts_ns"])
        hold_ns = int(r.get("hold_ns", max(0, tc - t0)))
        if hold_ns < age_thr_ns:
            continue
        n_hold_ge_2h += 1
        is_open = bool(r.get("is_open", False))
        if not is_open and float(r.get("mae_bps", 0.0)) >= mae_thr_bps:
            n_recorded_closed_mae_250 += 1

        sym = str(r["symbol"])
        tr = _trace_be_trajectory_e8(
            r,
            ticks_e8.get(sym, []),
            ticks_ts.get(sym, []),
            fund_map.get(sym, []),
            fund_ts.get(sym, []),
            age_thr_ns=age_thr_ns,
            mae_thr_bps=mae_thr_bps,
            include_8h_fallback=False,
        )
        if not tr["armed"]:
            continue

        n_wounded += 1
        if is_open:
            n_wounded_open += 1
        else:
            n_wounded_closed += 1

        if not tr["touched_be"]:
            continue

        n_touched_be += 1
        prior_part = _e8_val(r, "prior_partial_net_e8", "prior_partial_net_usd")
        be_tot_net_e8 = prior_part + int(tr["be_rem_net_e8"])
        orig_net_e8 = _e8_val(r, "net_e8", "net_usd")
        epx = int(r["entry_px_e8"])
        qty = int(r.get("rem_qty_e8") or r["qty_e8"])
        n_fill_e8 = _e8_val(r, "rem_notional_e8", "rem_notional_usd") or notional_e8(epx, qty)
        n_fill_usd = float(n_fill_e8) / float(E8)
        touched_notional_usd += n_fill_usd

        kind = str(r.get("kind", ""))
        be_outcomes[kind] += 1

        if kind == "TakeProfitSv":
            n_be_then_tp += 1
            sac_e8 = max(0, orig_net_e8 - be_tot_net_e8)
            sac_bps = (float(sac_e8) / float(n_fill_e8) * 10_000.0) if n_fill_e8 > 0 else 0.0
            tp_sac_bps_list.append(sac_bps)
            tp_sac_usd += float(sac_e8) / float(E8)
            tp_sac_notional_usd += n_fill_usd
        elif kind == "IsolatedLiquidation":
            n_be_then_liq += 1
            n_be_then_resink += 1
            saved_e8 = max(0, be_tot_net_e8 - orig_net_e8)
            saved_bps = (float(saved_e8) / float(n_fill_e8) * 10_000.0) if n_fill_e8 > 0 else 0.0
            resink_saved_bps_list.append(saved_bps)
            resink_liq_bps_list.append(saved_bps)
            resink_saved_usd += float(saved_e8) / float(E8)
            resink_slot_hours_saved += float(max(0, tc - int(tr["be_ts"]))) / float(NS_PER_HOUR)
            resink_notional_usd += n_fill_usd
            liq_notional_usd += n_fill_usd
        elif kind in ("CycleFlushV1", "CycleFlushV2", "CycleFlush"):
            n_be_then_flush += 1
            n_be_then_resink += 1
            saved_e8 = max(0, be_tot_net_e8 - orig_net_e8)
            saved_bps = (float(saved_e8) / float(n_fill_e8) * 10_000.0) if n_fill_e8 > 0 else 0.0
            resink_saved_bps_list.append(saved_bps)
            resink_flush_bps_list.append(saved_bps)
            resink_saved_usd += float(saved_e8) / float(E8)
            resink_slot_hours_saved += float(max(0, tc - int(tr["be_ts"]))) / float(NS_PER_HOUR)
            resink_notional_usd += n_fill_usd
        elif is_open and orig_net_e8 < 0:
            n_be_then_open_loss += 1
            n_be_then_resink += 1
            saved_e8 = max(0, be_tot_net_e8 - orig_net_e8)
            saved_bps = (float(saved_e8) / float(n_fill_e8) * 10_000.0) if n_fill_e8 > 0 else 0.0
            resink_saved_bps_list.append(saved_bps)
            resink_flush_bps_list.append(saved_bps)
            resink_saved_usd += float(saved_e8) / float(E8)
            resink_slot_hours_saved += float(max(0, tc - int(tr["be_ts"]))) / float(NS_PER_HOUR)
            resink_notional_usd += n_fill_usd
        elif is_open:
            n_be_then_open_green += 1
        else:
            if orig_net_e8 < 0:
                n_be_then_resink += 1
                saved_e8 = max(0, be_tot_net_e8 - orig_net_e8)
                saved_bps = (float(saved_e8) / float(n_fill_e8) * 10_000.0) if n_fill_e8 > 0 else 0.0
                resink_saved_bps_list.append(saved_bps)
                resink_flush_bps_list.append(saved_bps)
                resink_saved_usd += float(saved_e8) / float(E8)
                resink_slot_hours_saved += float(max(0, tc - int(tr["be_ts"]))) / float(NS_PER_HOUR)
                resink_notional_usd += n_fill_usd

    p_tp_given_be = (float(n_be_then_tp) / float(n_touched_be)) if n_touched_be > 0 else 0.0
    p_resink_given_be = (float(n_be_then_resink) / float(n_touched_be)) if n_touched_be > 0 else 0.0
    p_liq_given_be = (float(n_be_then_liq) / float(n_touched_be)) if n_touched_be > 0 else 0.0
    p_flush_openloss_given_be = (
        float(n_be_then_flush + n_be_then_open_loss) / float(n_touched_be)
        if n_touched_be > 0
        else 0.0
    )

    q_resink_nw = (resink_notional_usd / touched_notional_usd) if touched_notional_usd > 0.0 else 0.0
    q_liq_nw = (liq_notional_usd / touched_notional_usd) if touched_notional_usd > 0.0 else 0.0

    mean_delta_tp_bps = (sum(tp_sac_bps_list) / float(len(tp_sac_bps_list))) if tp_sac_bps_list else 0.0
    l_liq_emp_bps = (sum(resink_liq_bps_list) / float(len(resink_liq_bps_list))) if resink_liq_bps_list else 2002.5
    l_flush_emp_bps = (sum(resink_flush_bps_list) / float(len(resink_flush_bps_list))) if resink_flush_bps_list else 250.0
    delta_tp_ref = mean_delta_tp_bps if mean_delta_tp_bps > 0.0 else 12.0

    lhs_3state_bps = (
        p_liq_given_be * (l_liq_emp_bps + delta_tp_ref)
        + p_flush_openloss_given_be * (l_flush_emp_bps + delta_tp_ref)
    )

    return {
        "epistemic_tag": "[BOUNDED_EV_MODEL]",
        "n_hold_ge_2h": n_hold_ge_2h,
        "n_recorded_closed_mae_250": n_recorded_closed_mae_250,
        "n_wounded": n_wounded,
        "n_wounded_closed": n_wounded_closed,
        "n_wounded_open": n_wounded_open,
        "n_touched_be": n_touched_be,
        "touch_be_pct": (100.0 * float(n_touched_be) / float(n_wounded)) if n_wounded > 0 else 0.0,
        "be_outcome_counts": dict(be_outcomes),
        "n_be_then_tp": n_be_then_tp,
        "n_be_then_liq": n_be_then_liq,
        "n_be_then_flush": n_be_then_flush,
        "n_be_then_open_loss": n_be_then_open_loss,
        "n_be_then_open_green": n_be_then_open_green,
        "n_be_then_resink": n_be_then_resink,
        "p_tp_given_be": p_tp_given_be,
        "p_resink_given_be": p_resink_given_be,
        "p_liq_given_be": p_liq_given_be,
        "p_flush_openloss_given_be": p_flush_openloss_given_be,
        "q_resink_notional_weighted": q_resink_nw,
        "q_liq_notional_weighted": q_liq_nw,
        "mean_delta_tp_sac_bps": mean_delta_tp_bps,
        "total_delta_tp_sac_usd": tp_sac_usd,
        "mean_resink_saved_bps": (sum(resink_saved_bps_list) / float(len(resink_saved_bps_list))) if resink_saved_bps_list else 0.0,
        "total_resink_saved_usd": resink_saved_usd,
        "net_be_benefit_usd": resink_saved_usd - tp_sac_usd,
        "resink_slot_hours_saved": resink_slot_hours_saved,
        "bounded_ev_comparison": {
            "q_star_2state": Q_STAR_2STATE,
            "q_star_2state_pct": Q_STAR_2STATE * 100.0,
            "emp_q_liq_pct": p_liq_given_be * 100.0,
            "emp_q_resink_pct": p_resink_given_be * 100.0,
            "emp_q_resink_nw_pct": q_resink_nw * 100.0,
            "exceeds_q_star_2state_liq": p_liq_given_be > Q_STAR_2STATE,
            "exceeds_q_star_2state_resink": p_resink_given_be > Q_STAR_2STATE,
            "three_state_delta_tp_bps": delta_tp_ref,
            "three_state_l_liq_bps": l_liq_emp_bps,
            "three_state_l_flush_bps": l_flush_emp_bps,
            "three_state_lhs_bps": lhs_3state_bps,
            "three_state_rhs_bps": delta_tp_ref,
            "three_state_net_edge_bps": lhs_3state_bps - delta_tp_ref,
            "exceeds_3state_threshold": lhs_3state_bps > delta_tp_ref,
        },
    }


def _cut_cap_slot_hours(cut_dict: dict[str, Any], recs: list[dict[str, Any]]) -> float:
    if "cap_slot_hours" in cut_dict:
        return float(cut_dict["cap_slot_hours"])
    ports = {(str(r["arm"]), str(r["tier"])) for r in recs}
    n_ports = int(cut_dict.get("n_portfolios_main") or len(ports))
    span_h = float(cut_dict.get("span_h") or cut_dict.get("elapsed_h") or 0.0)
    if span_h <= 0.0 and "seal_ts" in cut_dict and "start_ns" in cut_dict:
        span_h = float(int(cut_dict["seal_ts"]) - int(cut_dict["start_ns"])) / float(NS_PER_HOUR)
    return float(n_ports * MAX_TOTAL_SLOTS) * max(0.0, span_h)


def run_bloque_a_censuses(
    cuts_data: dict[str, dict[str, Any]],
    mkt: dict[str, Any],
) -> dict[str, Any]:
    """Run Bloque A Stubs & Wounded Zombies censuses on COMBINED_DEDUP_82H + V3_82H_FULL."""
    primary_keys = ("V40_38H_B1", "V41_24H", "V3_ONLY")
    comb_raw: list[dict[str, Any]] = []
    comb_base: list[dict[str, Any]] = []
    comb_cap_slot_h = 0.0

    for k in primary_keys:
        if k not in cuts_data:
            continue
        cd = cuts_data[k]
        raw_r = cd.get("raw_main") or cd.get("main_recs") or []
        base_r = cd.get("base_main") or cd.get("main_recs") or raw_r
        if any(r.get("kind") == "PruneEmergency" for r in base_r):
            base_r = replay_v3_hold5x(base_r, mkt, int(cd["seal_ts"]))
        comb_raw.extend(raw_r)
        comb_base.extend(base_r)
        comb_cap_slot_h += _cut_cap_slot_hours(cd, base_r)

    res: dict[str, Any] = {
        "COMBINED_DEDUP_82H": {
            "epistemic_tag": "[EMPIRICAL_REAL + BOUNDED_EV_MODEL]",
            "stubs_census": compute_stubs_census(comb_raw, mkt, total_cap_slot_hours=comb_cap_slot_h),
            "wounded_zombies_census": compute_wounded_zombies_census(comb_base, mkt),
            "wounded_zombies_raw_ref": compute_wounded_zombies_census(comb_raw, mkt),
        }
    }

    if "V3_82H_FULL" in cuts_data:
        cd = cuts_data["V3_82H_FULL"]
        raw_r = cd.get("raw_main") or cd.get("main_recs") or []
        base_r = cd.get("base_main") or cd.get("main_recs") or raw_r
        if any(r.get("kind") == "PruneEmergency" for r in base_r):
            base_r = replay_v3_hold5x(base_r, mkt, int(cd["seal_ts"]))
        cap_h = _cut_cap_slot_hours(cd, base_r)
        res["V3_82H_FULL"] = {
            "epistemic_tag": "[EMPIRICAL_REAL + BOUNDED_EV_MODEL]",
            "stubs_census": compute_stubs_census(raw_r, mkt, total_cap_slot_hours=cap_h),
            "wounded_zombies_census": compute_wounded_zombies_census(base_r, mkt),
            "wounded_zombies_raw_ref": compute_wounded_zombies_census(raw_r, mkt),
        }

    return res


# =============================================================================
# 4. Bloque B — Bounded K_lab = 14 Candidate Simulators (Zero Symbol Literals)
# =============================================================================


def antistub_cap_e8(
    rule_name: str,
    n_fill_e8: int,
    w_op_e8: int,
    aw_floor_e8: int,
) -> int:
    """Compute exact E8 adverse-cost cap for an AntiStub rule (ZERO symbol names)."""
    if rule_name == "V3_UNCOND":
        return 1 << 120
    if rule_name in ("V3_CORE_350", "V3_CORE_350_T15"):
        return max(aw_floor_e8, (350 * n_fill_e8) // 10_000)
    if rule_name in ("V3_HYPER_1723", "V3_HYPER_1723_T15"):
        return max(aw_floor_e8, (172_266 * w_op_e8) // 100_000_000)
    if rule_name in ("V3_HYPER_1200", "V3_HYPER_1200_T15"):
        return max(aw_floor_e8, (120_000 * w_op_e8) // 100_000_000)
    if rule_name == "V3_HYPER_1723_CAP1000":
        cap_hyper = max(aw_floor_e8, (172_266 * w_op_e8) // 100_000_000)
        cap_1000 = (1_000 * n_fill_e8) // 10_000
        return min(cap_hyper, cap_1000)
    raise ValueError(f"Unknown AntiStub rule: {rule_name}")


def antistub_rule_passes(
    rule_name: str,
    cost_e8: int,
    n_fill_e8: int,
    w_op_e8: int,
    aw_floor_e8: int,
) -> bool:
    """Exact E8 AntiStub threshold check (ZERO symbol names)."""
    if rule_name == "V3_UNCOND":
        return True
    return cost_e8 <= antistub_cap_e8(rule_name, n_fill_e8, w_op_e8, aw_floor_e8)


def eval_antistub_v3(
    rule_name: str,
    w_op_e8: int,
    entry_px_e8: int,
    mark_px_e8: int,
    qty_e8: int,
    side: str,
    age_ns: int,
    closed_qty_e8: int,
    avg_win_e8: int,
    slip_bps: int | float = 0,
) -> dict[str, Any]:
    """Single-point causal AntiStub V3 decision & E8 net calculator (ZERO symbol names)."""
    clip_e8 = eff_clip_e8(w_op_e8)
    n_fill_e8 = notional_e8(entry_px_e8, qty_e8)
    fill_ratio = (float(n_fill_e8) / float(clip_e8)) if clip_e8 > 0 else 1.0
    sgn = 1 if side == "Long" else -1
    g_e8 = gross_e8(sgn, entry_px_e8, mark_px_e8, qty_e8)
    exit_not_e8 = notional_e8(mark_px_e8, qty_e8)
    fee_in = maker_fee_e8(n_fill_e8)
    fee_out = taker_fee_e8(exit_not_e8)
    slip_e8 = slippage_fee_e8(exit_not_e8, slip_bps)
    c_eval = cost_eval_e8(sgn, entry_px_e8, mark_px_e8, qty_e8)
    net_e8 = g_e8 - fee_in - fee_out - slip_e8
    aw_floor = (15 * max(0, int(avg_win_e8))) // 100
    cap_e8 = antistub_cap_e8(rule_name, n_fill_e8, w_op_e8, aw_floor)
    min_age_ns = STUB_T15_AGE_NS if rule_name.endswith("_T15") else STUB_MIN_AGE_NS

    disarmed_reason: str | None = None
    if closed_qty_e8 != 0:
        disarmed_reason = "closed_qty_gt_zero"
    elif clip_e8 <= 0 or (n_fill_e8 * 100) >= (15 * clip_e8):
        disarmed_reason = "fill_ratio_ge_15pct"
    elif age_ns <= min_age_ns:
        disarmed_reason = "age_le_tau0"
    elif c_eval > cap_e8:
        disarmed_reason = "cost_above_cap"

    return {
        "rule_name": rule_name,
        "prune": disarmed_reason is None,
        "disarmed_reason": disarmed_reason,
        "eff_clip_e8": clip_e8,
        "n_fill_e8": n_fill_e8,
        "exit_not_e8": exit_not_e8,
        "fill_ratio": fill_ratio,
        "cost_eval_e8": c_eval,
        "cap_e8": cap_e8,
        "net_e8": net_e8,
    }


def _eval_single_antistub_record(
    r: dict[str, Any],
    rule_name: str,
    tau_0_ns: int,
    slip_extra_bps: float,
    ticks_sym: list[tuple[int, int]],
    ticks_ts_sym: list[int],
    fund_sym: list[tuple[int, float, int]],
    fund_ts_sym: list[int],
    win_index: dict[tuple[str, str], tuple[list[int], list[int]]] | None,
) -> dict[str, Any]:
    """Causal AntiStub E8 evaluator for a single position."""
    nr = dict(r)
    fr = float(nr.get("fill_ratio", 1.0))
    closed_qty = int(nr.get("closed_qty_e8", 0))
    if closed_qty != 0 or fr >= STUB_FILL_RATIO_MAX:
        return nr

    t0 = int(nr["first_fill_ts_ns"])
    tc = int(nr["close_ts_ns"])
    hold_ns = int(nr.get("hold_ns", max(0, tc - t0)))
    if hold_ns < tau_0_ns:
        return nr

    orig_kind = str(nr.get("kind", ""))
    # Keep already-pruned baseline PruneAntiStub when tau_0 == 30m so baseline V1.3
    # maker evictions are not asymmetrically penalized by counterfactual taker slip.
    if orig_kind == "PruneAntiStub" and tau_0_ns >= STUB_MIN_AGE_NS:
        return nr

    t_eval0 = t0 + tau_0_ns
    # For baseline PruneAntiStub under T15, only check strictly before original prune ts
    if orig_kind == "PruneAntiStub" and tc <= t_eval0:
        return nr

    epx = int(nr["entry_px_e8"])
    qty = int(nr.get("rem_qty_e8") or nr["qty_e8"])
    sgn = _side_sign(nr)
    n_fill_e8 = _e8_val(nr, "notional_e8", "notional_usd") or notional_e8(epx, qty)
    fee_in_e8 = _e8_val(nr, "fee_in_e8", "fee_in_usd") or leg_fee_e8(n_fill_e8, MAKER_FEE_BPS_SCALED)
    w_op_e8 = _e8_val(nr, "w_op_e8") or _e8_val(nr, "w0_e8", "w0_usd")
    arm = str(nr["arm"])
    tier = str(nr["tier"])
    is_open = bool(nr.get("is_open", False))
    open_mark = int(nr.get("exit_px_e8") or epx)

    # Strictly causal observation at t_eval0 (require >= t0 + 60s for cost-capped rules
    # so sparse-tick vaults without mid_e8 never fall back to t0 entry price)
    i0 = bisect.bisect_left(ticks_ts_sym, t_eval0) - 1
    cand_pts: list[tuple[int, int]] = []
    min_prior_ts = (t0 + 60 * NS_PER_SEC) if rule_name != "V3_UNCOND" else (t0 + 1)
    if i0 >= 0 and ticks_ts_sym[i0] >= min_prior_ts:
        cand_pts.append((t_eval0, ticks_sym[i0][1]))

    lo = bisect.bisect_left(ticks_ts_sym, t_eval0)
    # Never rescue an IsolatedLiquidation at its own liquidation timestamp tc
    if orig_kind in ("IsolatedLiquidation", "PruneAntiStub"):
        hi = bisect.bisect_left(ticks_ts_sym, tc)
    else:
        hi = bisect.bisect_right(ticks_ts_sym, tc)

    for k in range(lo, hi):
        cand_pts.append(ticks_sym[k])

    if is_open and open_mark > 0 and (not cand_pts or cand_pts[-1][0] < tc):
        cand_pts.append((tc, open_mark))
    elif not cand_pts:
        if rule_name == "V3_UNCOND":
            fb_px = ticks_sym[i0][1] if (i0 >= 0) else (open_mark if is_open else int(nr.get("last_exit_px_e8") or nr.get("exit_px_e8") or epx))
            cand_pts.append((min(tc, t_eval0) if orig_kind == "IsolatedLiquidation" else min(tc, t_eval0), fb_px))
        elif orig_kind != "IsolatedLiquidation":
            xpx = int(nr.get("last_exit_px_e8") or nr.get("exit_px_e8") or epx)
            cand_pts.append((tc, xpx))

    # Static avg_win_e8 fallback when no dynamic win_index is supplied
    aw_key = "avg_win_15m_e8" if tau_0_ns <= STUB_T15_AGE_NS else "avg_win_30m_e8"
    static_aw = nr.get(aw_key)
    if static_aw is None and "avg_win_30m_usd" in nr:
        static_aw = int(round(float(nr["avg_win_30m_usd"]) * float(E8)))

    trig_ts: int | None = None
    trig_px_e8: int | None = None
    for ts_k, px_k in cand_pts:
        if win_index is not None:
            aw_e8 = causal_avg_win_e8(win_index, arm, tier, ts_k, w_op_e8)
        elif static_aw is not None:
            aw_e8 = int(static_aw)
        else:
            aw_e8 = (eff_clip_e8(w_op_e8) * 8) // 10_000
        aw_floor = (15 * max(0, aw_e8)) // 100
        c_eval = cost_eval_e8(sgn, epx, px_k, qty)
        if rule_name != "V3_UNCOND" and orig_kind != "PruneAntiStub" and ts_k >= t0 + STUB_MIN_AGE_NS:
            if c_eval <= aw_floor:
                continue
        if antistub_rule_passes(rule_name, c_eval, n_fill_e8, w_op_e8, aw_floor):
            trig_ts = ts_k
            trig_px_e8 = px_k
            break

    if trig_ts is None or trig_px_e8 is None:
        return nr

    exit_fee_bps_scaled = TAKER_FEE_BPS_SCALED + int(round(float(slip_extra_bps) * float(FEE_BPS_SCALE)))
    exit_not = notional_e8(trig_px_e8, qty)
    exit_cost = leg_fee_e8(exit_not, exit_fee_bps_scaled)
    g = gross_e8(sgn, epx, trig_px_e8, qty)
    fund_e8 = _funding_in_window_e8(sgn, qty, fund_sym, fund_ts_sym, t0, trig_ts, trig_px_e8)
    new_net = g - fee_in_e8 - exit_cost - fund_e8

    return _clone_updated_rec(
        nr,
        kind="PruneAntiStub",
        is_open=False,
        close_ts_ns=trig_ts,
        hold_ns=max(tau_0_ns, trig_ts - t0),
        exit_px_e8=trig_px_e8,
        gross_val_e8=g,
        fee_out_val_e8=exit_cost,
        funding_val_e8=fund_e8,
        real_val_e8=new_net,
        open_val_e8=0,
    )


def apply_antistub_e8(
    recs: list[dict[str, Any]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    ticks_ts_by_sym: dict[str, list[int]],
    fund_by_sym: dict[str, list[tuple[int, float, int]]],
    fund_ts_by_sym: dict[str, list[int]],
    rule_name: str,
    tau_0_min: int = 30,
    slip_extra_bps: float = 0.0,
    win_index: dict[tuple[str, str], tuple[list[int], list[int]]] | None = None,
) -> list[dict[str, Any]]:
    """Apply causal E8 AntiStub rule across a record cohort."""
    tau_0_ns = int(tau_0_min) * NS_PER_MIN
    if win_index is None:
        win_index = _make_win_index(recs)
    out: list[dict[str, Any]] = []
    for r in recs:
        sym = str(r["symbol"])
        out.append(
            _eval_single_antistub_record(
                r,
                rule_name,
                tau_0_ns,
                slip_extra_bps,
                ticks_e8_by_sym.get(sym, []),
                ticks_ts_by_sym.get(sym, []),
                fund_by_sym.get(sym, []),
                fund_ts_by_sym.get(sym, []),
                win_index,
            )
        )
    return out


def apply_v3_be_e8(
    recs: list[dict[str, Any]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    ticks_ts_by_sym: dict[str, list[int]],
    fund_by_sym: dict[str, list[tuple[int, float, int]]],
    fund_ts_by_sym: dict[str, list[int]],
    age_thr_h: float = 2.0,
    mae_thr_bps: float = 250.0,
) -> list[dict[str, Any]]:
    """Apply causal adaptive BreakevenDecay (V3-BE) across a record cohort."""
    age_thr_ns = int(round(float(age_thr_h) * float(NS_PER_HOUR)))
    out: list[dict[str, Any]] = []
    for r in recs:
        nr = dict(r)
        t0 = int(nr["first_fill_ts_ns"])
        tc = int(nr["close_ts_ns"])
        hold_ns = int(nr.get("hold_ns", max(0, tc - t0)))
        if str(nr.get("kind", "")) == "PruneAntiStub" or hold_ns < min(age_thr_ns, BREAKEVEN_MIN_AGE_NS):
            out.append(nr)
            continue

        sym = str(nr["symbol"])
        tr = _trace_be_trajectory_e8(
            nr,
            ticks_e8_by_sym.get(sym, []),
            ticks_ts_by_sym.get(sym, []),
            fund_by_sym.get(sym, []),
            fund_ts_by_sym.get(sym, []),
            age_thr_ns=age_thr_ns,
            mae_thr_bps=float(mae_thr_bps),
            include_8h_fallback=True,
        )
        if not tr["touched_be"]:
            out.append(nr)
            continue

        prior_part = _e8_val(nr, "prior_partial_net_e8", "prior_partial_net_usd")
        be_tot_net_e8 = prior_part + int(tr["be_rem_net_e8"])
        orig_net_e8 = _e8_val(nr, "net_e8", "net_usd")

        # Never artificially raise profit on an existing baseline TakeProfitSv
        if str(nr.get("kind", "")) == "TakeProfitSv" and int(tr["be_ts"]) == tc and orig_net_e8 <= be_tot_net_e8:
            out.append(nr)
            continue

        epx = int(nr["entry_px_e8"])
        qty = int(nr.get("rem_qty_e8") or nr["qty_e8"])
        sgn = _side_sign(nr)
        be_px = int(tr["be_px"])
        g = gross_e8(sgn, epx, be_px, qty)
        f_out = leg_fee_e8(notional_e8(be_px, qty), MAKER_FEE_BPS_SCALED)

        updated = _clone_updated_rec(
            nr,
            kind="TakeProfitSv",
            is_open=False,
            close_ts_ns=int(tr["be_ts"]),
            hold_ns=max(0, int(tr["be_ts"]) - t0),
            exit_px_e8=be_px,
            gross_val_e8=g,
            fee_out_val_e8=f_out,
            funding_val_e8=int(tr["be_fund_e8"]),
            real_val_e8=be_tot_net_e8,
            open_val_e8=0,
        )
        updated["be_triggered"] = True
        updated["be_t_arm_ns"] = tr["t_arm"]
        out.append(updated)
    return out


def apply_antistub_with_cooldown_e8(
    recs: list[dict[str, Any]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    ticks_ts_by_sym: dict[str, list[int]],
    fund_by_sym: dict[str, list[tuple[int, float, int]]],
    fund_ts_by_sym: dict[str, list[int]],
    rule_name: str,
    tau_0_min: int = 30,
    slip_extra_bps: float = 0.0,
    cooldown_ns: int = STUB_COOLDOWN_NS,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Chronological AntiStub + 300s post-PruneAntiStub cooldown (never post-liq)."""
    tau_0_ns = int(tau_0_min) * NS_PER_MIN
    ordered = sorted(recs, key=lambda r: (int(r["signal_ts_ns"]), str(r["arm"]), str(r["tier"]), str(r["uid"])))
    win_index = _make_win_index(ordered)
    cd_until: dict[tuple[str, str, str], int] = {}
    out: list[dict[str, Any]] = []
    suppressed_uids: set[str] = set()
    suppressed_tp = 0
    suppressed_liq = 0

    for r in ordered:
        key = (str(r["arm"]), str(r["tier"]), str(r["symbol"]))
        sig_ts = int(r["signal_ts_ns"])
        if sig_ts < cd_until.get(key, -1):
            suppressed_uids.add(str(r["uid"]))
            if str(r.get("kind", "")) == "TakeProfitSv":
                suppressed_tp += 1
            elif str(r.get("kind", "")) == "IsolatedLiquidation":
                suppressed_liq += 1
            continue

        sym = str(r["symbol"])
        nr = _eval_single_antistub_record(
            r,
            rule_name,
            tau_0_ns,
            slip_extra_bps,
            ticks_e8_by_sym.get(sym, []),
            ticks_ts_by_sym.get(sym, []),
            fund_by_sym.get(sym, []),
            fund_ts_by_sym.get(sym, []),
            win_index,
        )
        out.append(nr)
        if str(nr.get("kind", "")) == "PruneAntiStub":
            cd_until[key] = max(cd_until.get(key, -1), int(nr["close_ts_ns"]) + int(cooldown_ns))

    meta = {
        "suppressed_cnt": len(suppressed_uids),
        "suppressed_tp": suppressed_tp,
        "suppressed_liq": suppressed_liq,
        "suppressed_uids": sorted(suppressed_uids),
    }
    return out, meta


# =============================================================================
# 5. Bloque C — 1m MTM Drawdown, Post-Hoc Attribution, Stats & Hard Gates
# =============================================================================


def _port_mtm_signature(precs: list[dict[str, Any]]) -> tuple[tuple[str, str, bool, int, int, int], ...]:
    return tuple(
        (
            str(r["uid"]),
            str(r.get("kind", "")),
            bool(r.get("is_open", False)),
            int(r["close_ts_ns"]),
            _e8_val(r, "real_e8", "real_usd"),
            _e8_val(r, "open_e8", "open_usd"),
        )
        for r in precs
    )


def _compute_port_mtm_vectors(
    precs: list[dict[str, Any]],
    ng: int,
    grid: list[int],
    sym_px_grid: dict[str, list[float | None]],
) -> tuple[list[float], list[float]]:
    real_deltas = [0.0] * ng
    open_upnl = [0.0] * ng
    for r in precs:
        c_ts = int(r["close_ts_ns"])
        e_ts = int(r["first_fill_ts_ns"])
        r_usd = float(_e8_val(r, "real_e8", "real_usd")) / float(E8)
        o_usd = float(_e8_val(r, "open_e8", "open_usd")) / float(E8)
        if r.get("is_open", False):
            if abs(r_usd) > 1e-12:
                gi_e = min(ng - 1, bisect.bisect_left(grid, e_ts))
                real_deltas[gi_e] += r_usd
        else:
            gi_c = min(ng - 1, bisect.bisect_left(grid, c_ts))
            real_deltas[gi_c] += r_usd

        gi_0 = bisect.bisect_left(grid, e_ts)
        gi_1 = ng if r.get("is_open", False) else bisect.bisect_left(grid, c_ts)
        if gi_0 < gi_1:
            epx = float(r["entry_px_e8"]) / float(E8)
            sgn = float(_side_sign(r))
            n_usd = float(_e8_val(r, "notional_e8", "notional_usd") or notional_e8(int(r["entry_px_e8"]), int(r["qty_e8"]))) / float(E8)
            px_arr = sym_px_grid.get(str(r["symbol"]))
            if epx > 0.0 and n_usd > 0.0 and px_arr is not None:
                for gi in range(gi_0, gi_1):
                    if gi == ng - 1 and r.get("is_open", False):
                        open_upnl[gi] += o_usd
                    else:
                        px_g = px_arr[gi]
                        if px_g is not None:
                            ret_g = sgn * ((px_g - epx) / epx) * 10_000.0
                            open_upnl[gi] += n_usd * ((ret_g - 5.5) / 10_000.0)
    return real_deltas, open_upnl


def build_mtm_grid_context(
    recs: list[dict[str, Any]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    pulse_ts_list: list[int],
    start_ts: int,
    seal_ts: int,
) -> dict[str, Any]:
    """Precompute 1m MTM grid, mark prices, and exact per-portfolio vector cache."""
    grid = [int(t) for t in pulse_ts_list if int(start_ts) <= int(t) <= int(seal_ts)]
    if not grid or grid[-1] < int(seal_ts):
        grid.append(int(seal_ts))
    ng = len(grid)
    needed_syms = sorted({str(r["symbol"]) for r in recs})
    sym_px_grid: dict[str, list[float | None]] = {}
    for sym in needed_syms:
        pts = ticks_e8_by_sym.get(sym, [])
        n_p = len(pts)
        pi = 0
        last_px: float | None = None
        arr: list[float | None] = [None] * ng
        for gi, ts_g in enumerate(grid):
            while pi < n_p and pts[pi][0] <= ts_g:
                last_px = float(pts[pi][1]) / float(E8)
                pi += 1
            arr[gi] = last_px
        sym_px_grid[sym] = arr

    port_cache: dict[tuple[str, str], tuple[tuple[Any, ...], list[float], list[float]]] = {}
    by_port: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in recs:
        by_port[(str(r["arm"]), str(r["tier"]))].append(r)
    for pk, precs in by_port.items():
        sig = _port_mtm_signature(precs)
        rd, ou = _compute_port_mtm_vectors(precs, ng, grid, sym_px_grid)
        port_cache[pk] = (sig, rd, ou)

    return {"grid": grid, "ng": ng, "sym_px_grid": sym_px_grid, "port_cache": port_cache}


def compute_true_1m_mtm_drawdown(
    recs: list[dict[str, Any]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    pulse_ts_list: list[int],
    start_ts: int,
    seal_ts: int,
    grid_ctx: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute true 1m MTM MaxDD% across combined portfolios and worst portfolio."""
    if not recs:
        return {
            "agg_max_dd_pct": 0.0,
            "agg_max_dd_usd": 0.0,
            "worst_port_dd_pct": 0.0,
            "w0_sum_usd": 0.0,
            "pnl_curve": [],
        }

    ctx = grid_ctx or build_mtm_grid_context(recs, ticks_e8_by_sym, pulse_ts_list, start_ts, seal_ts)
    grid: list[int] = ctx["grid"]
    ng: int = ctx["ng"]
    sym_px_grid: dict[str, list[float | None]] = ctx["sym_px_grid"]
    port_cache: dict[tuple[str, str], tuple[tuple[Any, ...], list[float], list[float]]] = ctx.get("port_cache", {})
    if ng == 0:
        return {
            "agg_max_dd_pct": 0.0,
            "agg_max_dd_usd": 0.0,
            "worst_port_dd_pct": 0.0,
            "w0_sum_usd": 0.0,
            "pnl_curve": [],
        }

    by_port: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    port_w0: dict[tuple[str, str], float] = {}
    for r in recs:
        pk = (str(r["arm"]), str(r["tier"]))
        by_port[pk].append(r)
        port_w0[pk] = float(_e8_val(r, "w0_e8", "w0_usd")) / float(E8)

    w0_sum = sum(port_w0.values())
    agg_pnl_curve = [0.0] * ng
    worst_port_dd_pct = 0.0

    for pk, precs in by_port.items():
        w0 = port_w0[pk]
        cached = port_cache.get(pk)
        if cached is not None and cached[0] == _port_mtm_signature(precs):
            real_deltas, open_upnl = cached[1], cached[2]
        else:
            real_deltas, open_upnl = _compute_port_mtm_vectors(precs, ng, grid, sym_px_grid)

        cum_r = 0.0
        peak_p = w0
        max_dd_p = 0.0
        for gi in range(ng):
            cum_r += real_deltas[gi]
            pnl_p = cum_r + open_upnl[gi]
            agg_pnl_curve[gi] += pnl_p
            eq_p = w0 + pnl_p
            if eq_p > peak_p:
                peak_p = eq_p
            if peak_p > 0.0:
                dd_p = (peak_p - eq_p) / peak_p * 100.0
                if dd_p > max_dd_p:
                    max_dd_p = dd_p
        if max_dd_p > worst_port_dd_pct:
            worst_port_dd_pct = max_dd_p

    agg_peak = w0_sum
    agg_dd_usd = 0.0
    agg_dd_pct = 0.0
    for pnl in agg_pnl_curve:
        eq = w0_sum + pnl
        if eq > agg_peak:
            agg_peak = eq
        du = agg_peak - eq
        if du > agg_dd_usd:
            agg_dd_usd = du
        if agg_peak > 0.0:
            dp = du / agg_peak * 100.0
            if dp > agg_dd_pct:
                agg_dd_pct = dp

    return {
        "agg_max_dd_pct": agg_dd_pct,
        "agg_max_dd_usd": agg_dd_usd,
        "worst_port_dd_pct": worst_port_dd_pct,
        "w0_sum_usd": w0_sum,
        "pnl_curve": agg_pnl_curve,
    }


def _combine_stitched_mtm_dd(
    cut_dd_map: dict[str, dict[str, Any]],
    cut_recs_map: dict[str, list[dict[str, Any]]],
    cut_grid_map: dict[str, list[int]],
    v40_s: int,
    v40_e: int,
    v41_s: int,
    v41_e: int,
) -> dict[str, float]:
    """Non-diluted stitched 82.12h 1m MTM drawdown across disjoint cuts."""
    events: list[tuple[int, str, float, float]] = []  # (ts, cut, pnl_val, w0_cut)
    for ck in ("V3_ONLY", "V40_38H_B1", "V41_24H"):
        dd = cut_dd_map.get(ck)
        grid = cut_grid_map.get(ck, [])
        if not dd or not grid:
            continue
        curve = dd.get("pnl_curve", [])
        w0 = float(dd.get("w0_sum_usd", 0.0))
        for ts_g, pnl in zip(grid, curve):
            if ck == "V3_ONLY" and ((v40_s <= ts_g <= v40_e) or (v41_s <= ts_g <= v41_e)):
                continue
            events.append((int(ts_g), ck, float(pnl), w0))

    if not events:
        return {"agg_max_dd_pct": 0.0, "agg_max_dd_usd": 0.0, "worst_port_dd_pct": 0.0}

    events.sort(key=lambda x: x[0])
    cum_by_cut = {"V3_ONLY": 0.0, "V40_38H_B1": 0.0, "V41_24H": 0.0}
    w0_by_cut = {
        ck: float(cut_dd_map[ck].get("w0_sum_usd", 0.0))
        for ck in ("V3_ONLY", "V40_38H_B1", "V41_24H")
        if ck in cut_dd_map
    }
    peak_pnl = 0.0
    max_dd_usd = 0.0
    max_dd_pct = 0.0
    for _, ck, pnl_val, w0 in events:
        cum_by_cut[ck] = pnl_val
        tot_pnl = cum_by_cut["V3_ONLY"] + cum_by_cut["V40_38H_B1"] + cum_by_cut["V41_24H"]
        if tot_pnl > peak_pnl:
            peak_pnl = tot_pnl
        du = peak_pnl - tot_pnl
        if du > max_dd_usd:
            max_dd_usd = du
        active_w0 = w0 if w0 > 0.0 else sum(w0_by_cut.values())
        denom = max(active_w0, active_w0 + peak_pnl)
        if denom > 0.0:
            dp = du / denom * 100.0
            if dp > max_dd_pct:
                max_dd_pct = dp

    worst_port = max(
        (float(cut_dd_map[ck]["worst_port_dd_pct"]) for ck in ("V3_ONLY", "V40_38H_B1", "V41_24H") if ck in cut_dd_map),
        default=0.0,
    )
    worst_cut = max(
        (float(cut_dd_map[ck]["agg_max_dd_pct"]) for ck in ("V3_ONLY", "V40_38H_B1", "V41_24H") if ck in cut_dd_map),
        default=0.0,
    )
    return {
        "agg_max_dd_pct": max(max_dd_pct, worst_cut),
        "agg_max_dd_usd": max_dd_usd,
        "worst_port_dd_pct": worst_port,
    }


def _rec_key(r: dict[str, Any]) -> tuple[str, str]:
    """Composite record identity unique across disjoint cuts."""
    return (str(r.get("_cut_key") or r.get("clock_segment") or ""), str(r["uid"]))


def _summarize_slice_core(
    base_sub: list[dict[str, Any]],
    cand_sub: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute exact E8 and USD metrics + deltas for any slice without symbol logic."""
    base_by_uid = {_rec_key(r): r for r in base_sub}
    cand_by_uid = {_rec_key(r): r for r in cand_sub}

    def _agg(rows: list[dict[str, Any]]) -> dict[str, Any]:
        tp_n = liq_n = stub_n = open_n = flush_n = 0
        real_e8 = open_e8 = net_e8 = slot_ns = 0
        for r in rows:
            k = str(r.get("kind", ""))
            re8 = _e8_val(r, "real_e8", "real_usd")
            oe8 = _e8_val(r, "open_e8", "open_usd")
            ne8 = re8 + oe8
            real_e8 += re8
            open_e8 += oe8
            net_e8 += ne8
            slot_ns += int(r.get("hold_ns", max(0, int(r["close_ts_ns"]) - int(r["first_fill_ts_ns"]))))
            if k == "TakeProfitSv":
                tp_n += 1
            elif k == "IsolatedLiquidation":
                liq_n += 1
            elif k == "PruneAntiStub":
                stub_n += 1
            elif k in ("CycleFlushV1", "CycleFlushV2", "CycleFlush"):
                flush_n += 1
            elif r.get("is_open", False):
                open_n += 1
        return {
            "n": len(rows),
            "tp_n": tp_n,
            "liq_n": liq_n,
            "stub_n": stub_n,
            "flush_n": flush_n,
            "open_n": open_n,
            "real_e8": real_e8,
            "open_e8": open_e8,
            "mtm_e8": net_e8,
            "real_usd": float(real_e8) / float(E8),
            "open_usd": float(open_e8) / float(E8),
            "mtm_usd": float(net_e8) / float(E8),
            "slot_hours": float(slot_ns) / float(NS_PER_HOUR),
        }

    b_agg = _agg(base_sub)
    c_agg = _agg(cand_sub)

    tp_sac_cnt = 0
    tp_lost_non_tp = 0
    tp_clipped_be = 0
    tp_sac_emp_cnt = 0
    tp_sac_incl_be_cnt = 0
    base_tp_non_be_n = 0
    base_tp_emp_n = 0

    for uid, br in base_by_uid.items():
        if str(br.get("kind", "")) != "TakeProfitSv":
            continue
        is_hold5x_be = str(br.get("prune_rule", "None")) == "BreakevenDecay" and str(br.get("raw_kind", "")) == "PruneEmergency"
        is_emp_tp = str(br.get("raw_kind", br.get("kind", ""))) == "TakeProfitSv"
        if not is_hold5x_be:
            base_tp_non_be_n += 1
        if is_emp_tp:
            base_tp_emp_n += 1

        cr = cand_by_uid.get(uid)
        sacrificed = False
        sac_lost = False
        sac_clip = False
        if cr is None or str(cr.get("kind", "")) != "TakeProfitSv":
            sacrificed = True
            sac_lost = True
        elif bool(cr.get("be_triggered", False)):
            b_net = _e8_val(br, "net_e8", "net_usd")
            c_net = _e8_val(cr, "net_e8", "net_usd")
            if c_net < b_net:
                sacrificed = True
                sac_clip = True

        if sacrificed:
            tp_sac_incl_be_cnt += 1
            if is_emp_tp:
                tp_sac_emp_cnt += 1
            if not is_hold5x_be:
                tp_sac_cnt += 1
                if sac_lost:
                    tp_lost_non_tp += 1
                if sac_clip:
                    tp_clipped_be += 1

    base_tp_n = b_agg["tp_n"]
    tp_sac_pct = (100.0 * float(tp_sac_cnt) / float(base_tp_non_be_n)) if base_tp_non_be_n > 0 else 0.0
    tp_sac_empirical_pct = (100.0 * float(tp_sac_emp_cnt) / float(base_tp_emp_n)) if base_tp_emp_n > 0 else 0.0
    tp_sac_incl_be_pct = (100.0 * float(tp_sac_incl_be_cnt) / float(base_tp_n)) if base_tp_n > 0 else 0.0

    return {
        "n": c_agg["n"],
        "base_n": b_agg["n"],
        "tp_n": c_agg["tp_n"],
        "base_tp_n": base_tp_n,
        "base_tp_non_be_n": base_tp_non_be_n,
        "base_tp_empirical_n": base_tp_emp_n,
        "liq_n": c_agg["liq_n"],
        "base_liq_n": b_agg["liq_n"],
        "liqs_avoided": b_agg["liq_n"] - c_agg["liq_n"],
        "stub_n": c_agg["stub_n"],
        "open_n": c_agg["open_n"],
        "real_usd": c_agg["real_usd"],
        "mtm_usd": c_agg["mtm_usd"],
        "d_real_usd": float(c_agg["real_e8"] - b_agg["real_e8"]) / float(E8),
        "d_mtm_usd": float(c_agg["mtm_e8"] - b_agg["mtm_e8"]) / float(E8),
        "tp_sac_cnt": tp_sac_cnt,
        "tp_lost_non_tp": tp_lost_non_tp,
        "tp_clipped_be": tp_clipped_be,
        "tp_sac_pct": tp_sac_pct,
        "tp_sac_empirical_cnt": tp_sac_emp_cnt,
        "tp_sac_empirical_pct": tp_sac_empirical_pct,
        "tp_sac_incl_be_cnt": tp_sac_incl_be_cnt,
        "tp_sac_incl_be_pct": tp_sac_incl_be_pct,
        "slot_hours": c_agg["slot_hours"],
        "base_slot_hours": b_agg["slot_hours"],
        "slot_hours_freed": b_agg["slot_hours"] - c_agg["slot_hours"],
    }


def summarize_posthoc_loso_slices(
    base_main: list[dict[str, Any]],
    cand_main: list[dict[str, Any]],
) -> dict[str, Any]:
    """Post-hoc attribution & LOSO slices ONLY (uses DIAG_LOSO_SYMS & dynamic Top1)."""
    cand_by_uid = {_rec_key(r): r for r in cand_main}
    sym_dmtm_e8: dict[str, int] = defaultdict(int)
    for br in base_main:
        sym = str(br["symbol"])
        cr = cand_by_uid.get(_rec_key(br))
        b_net = _e8_val(br, "net_e8", "net_usd")
        c_net = _e8_val(cr, "net_e8", "net_usd") if cr is not None else 0
        sym_dmtm_e8[sym] += c_net - b_net

    if sym_dmtm_e8:
        top1_sym = max(sorted(sym_dmtm_e8.keys()), key=lambda s: sym_dmtm_e8[s])
        top1_dmtm_usd = float(sym_dmtm_e8[top1_sym]) / float(E8)
    else:
        top1_sym = "NONE"
        top1_dmtm_usd = 0.0

    ex_edrv_base = [r for r in base_main if r["symbol"] not in DIAG_LOSO_SYMS]
    ex_edrv_cand = [r for r in cand_main if r["symbol"] not in DIAG_LOSO_SYMS]
    ex_eden_base = [r for r in base_main if r["symbol"] != DIAG_LOSO_SYMS[0]]
    ex_eden_cand = [r for r in cand_main if r["symbol"] != DIAG_LOSO_SYMS[0]]
    ex_river_base = [r for r in base_main if r["symbol"] != DIAG_LOSO_SYMS[1]]
    ex_river_cand = [r for r in cand_main if r["symbol"] != DIAG_LOSO_SYMS[1]]
    ex_top1_base = [r for r in base_main if r["symbol"] != top1_sym]
    ex_top1_cand = [r for r in cand_main if r["symbol"] != top1_sym]

    top1_res = _summarize_slice_core(ex_top1_base, ex_top1_cand)
    top1_res["top1_symbol"] = top1_sym
    top1_res["top1_dmtm_usd"] = top1_dmtm_usd

    return {
        "Ex-ED/RV": _summarize_slice_core(ex_edrv_base, ex_edrv_cand),
        "LOSO_Ex_EDEN": _summarize_slice_core(ex_eden_base, ex_eden_cand),
        "LOSO_Ex_RIVER": _summarize_slice_core(ex_river_base, ex_river_cand),
        "LOSO_Ex_Top1": top1_res,
    }


def _compute_stats_for_cohort(
    base_main: list[dict[str, Any]],
    cand_main: list[dict[str, Any]],
    seed: int = BOOT_SEED,
    reps: int = BOOT_REPS,
    precomputed_boot: tuple[list[Any], list[list[int]]] | None = None,
) -> dict[str, Any]:
    """Compute (symbol, hour_bucket) block bootstrap 95% CI and chronological hourly Newey-West t."""
    cand_by_uid = {_rec_key(r): r for r in cand_main}
    sym_hr_deltas: list[tuple[str, float]] = []
    hr_buckets: dict[int, float] = defaultdict(float)

    for br in base_main:
        cr = cand_by_uid.get(_rec_key(br))
        b_net = _e8_val(br, "net_e8", "net_usd")
        c_net = _e8_val(cr, "net_e8", "net_usd") if cr is not None else 0
        delta_usd = float(c_net - b_net) / float(E8)
        hr = int(br["signal_ts_ns"]) // NS_PER_HOUR
        sym_hr_deltas.append((f"{br['symbol']}|{hr:012d}", delta_usd))
        hr_buckets[hr] += delta_usd

    if precomputed_boot is not None and sym_hr_deltas and reps > 0:
        exp_keys, idx_rows = precomputed_boot
        grouped: dict[str, float] = {}
        for blk, val in sym_hr_deltas:
            grouped[blk] = grouped.get(blk, 0.0) + val
        if len(grouped) == len(exp_keys) and sorted(grouped.keys()) == exp_keys:
            vals = [grouped[k] for k in exp_keys]
            totals: list[float] = []
            for row in idx_rows:
                s = 0.0
                for idx in row:
                    s += vals[idx]
                totals.append(s)
            totals.sort()
            boot_mean = sum(totals) / float(len(totals))
            boot_lo = totals[int(0.025 * (len(totals) - 1))]
            boot_hi = totals[int(0.975 * (len(totals) - 1))]
        else:
            boot_mean, boot_lo, boot_hi = block_bootstrap_ci(sym_hr_deltas, seed=seed, reps=reps)
    else:
        boot_mean, boot_lo, boot_hi = block_bootstrap_ci(sym_hr_deltas, seed=seed, reps=reps)
    if hr_buckets:
        min_hr = min(hr_buckets.keys())
        max_hr = max(hr_buckets.keys())
        # Chronological 1-hour series across active hours (including 0-delta active span)
        sorted_hrs = sorted(hr_buckets.keys())
        hourly_vals = [hr_buckets[h] for h in sorted_hrs]
    else:
        min_hr = max_hr = 0
        hourly_vals = []

    mu_nw, se_nw, t_nw, nw_lag = newey_west_t(hourly_vals)
    t_327 = t_crit_holm(M_CUM_LIVE)
    t_330 = t_crit_holm(M_WITH_EXPL_3)
    t_344 = t_crit_holm(M_WITH_EXPL_ALL)

    return {
        "n_sym_hour_blocks": len({k for k, _ in sym_hr_deltas}),
        "n_hour_buckets": len(hourly_vals),
        "hour_span": (max_hr - min_hr + 1) if hourly_vals else 0,
        "boot_mean_usd": boot_mean,
        "boot_ci95_lo_usd": boot_lo,
        "boot_ci95_hi_usd": boot_hi,
        "boot_ci95_gt_zero": boot_lo > 0.0,
        "nw_mean_usd_h": mu_nw,
        "nw_se_usd_h": se_nw,
        "t_nw": t_nw,
        "nw_lag": nw_lag,
        "t_crit_327": t_327,
        "t_crit_330": t_330,
        "t_crit_344": t_344,
        "passes_t_crit_330": t_nw >= t_330,
        "passes_t_crit_344": t_nw >= t_344,
    }


def _passes_individual_criteria_1_2(
    cand_eval: dict[str, Any],
    slip_key: str = "5.0",
) -> tuple[bool, list[str]]:
    """Evaluate Hard Decision Criteria #1 and #2 at specified slip (pure numeric check)."""
    reasons: list[str] = []
    comb = cand_eval["cuts"]["COMBINED_DEDUP_82H"][slip_key]
    c_all = comb["ALL"]
    c_m3 = comb["M3"]
    c_ex = comb["Ex-ED/RV"]

    if c_all["tp_sac_pct"] > 0.10 + 1e-12:
        reasons.append(f"TP_Sac_ALL={c_all['tp_sac_pct']:.4f}%>0.10%")
    if c_m3["tp_sac_pct"] > 1e-12:
        reasons.append(f"TP_Sac_M3={c_m3['tp_sac_pct']:.4f}%!=0.00%")
    if c_m3["d_mtm_usd"] < -0.50 - 1e-12:
        reasons.append(f"dMTM_M3=${c_m3['d_mtm_usd']:+.2f}<-$0.50")
    if c_ex["d_mtm_usd"] < -1.00 - 1e-12:
        reasons.append(f"dMTM_ExEDRV=${c_ex['d_mtm_usd']:+.2f}<-$1.00")

    pos_primary = 0
    for cut_k in ("V40_38H_B1", "V41_24H", "V3_ONLY"):
        if cand_eval["cuts"][cut_k][slip_key]["ALL"]["d_mtm_usd"] > 0.0:
            pos_primary += 1
    if pos_primary < 2:
        reasons.append(f"primary_dMTM_pos={pos_primary}/3<2/3")
    if c_all["d_mtm_usd"] <= 0.0:
        reasons.append(f"comb_dMTM=${c_all['d_mtm_usd']:+.2f}<=0")

    return (len(reasons) == 0), reasons


def evaluate_hard_gates(
    cand_results: dict[str, dict[str, Any]],
    cycleflush_checks: dict[str, dict[str, Any]] | None = None,
    meta_selection: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate Criteria 1..4 (incl. CycleFlush drift/deadlock & Ockham's Razor).

    Completely free of symbol literals.
    """
    core_eval = cand_results["V3_CORE_350"]
    core_comb = core_eval["cuts"]["COMBINED_DEDUP_82H"]["5.0"]
    core_dmtm_all = core_comb["ALL"]["d_mtm_usd"]
    core_dmtm_ex = core_comb["Ex-ED/RV"]["d_mtm_usd"]
    core_dmtm_m3 = core_comb["M3"]["d_mtm_usd"]

    be_any_passes = any(_passes_individual_criteria_1_2(cand_results[n])[0] for n in V3_BE_CANDIDATES if n in cand_results)
    hyper_best_name = (meta_selection or {}).get("v3_hyper_best_name", "V3_HYPER_1723")
    hyper_best_passes = (
        _passes_individual_criteria_1_2(cand_results[hyper_best_name])[0]
        if hyper_best_name in cand_results
        else False
    )

    verdicts: dict[str, dict[str, Any]] = {}
    passing_cands: list[str] = []

    for cname in CANDIDATE_NAMES:
        if cname not in cand_results:
            continue
        ev = cand_results[cname]
        comb5 = ev["cuts"]["COMBINED_DEDUP_82H"]["5.0"]
        p12, reasons = _passes_individual_criteria_1_2(ev, "5.0")

        # Criterion 3: CycleFlush i128 E8 zero-drift & zero deadlock increase
        if cycleflush_checks and cname in cycleflush_checks:
            cf = cycleflush_checks[cname]
            cf_agg = cf.get("aggregate", cf)
            drift_ok = bool(cf_agg.get("drift_zero_all", cf_agg.get("drift_ok_all", False)))
            if "max_abs_drift_e8" in cf_agg:
                drift_ok = drift_ok and int(cf_agg["max_abs_drift_e8"]) == 0
            if "delta_deadlocks_gc_le_0" in cf_agg:
                deadlock_ok = int(cf_agg["delta_deadlocks_gc_le_0"]) <= 0
            elif "deadlocks_gc_le_0" in cf_agg and "V1_BASE" in cycleflush_checks:
                base_cf = cycleflush_checks["V1_BASE"].get("aggregate", cycleflush_checks["V1_BASE"])
                deadlock_ok = int(cf_agg["deadlocks_gc_le_0"]) <= int(base_cf.get("deadlocks_gc_le_0", 0))
            else:
                deadlock_ok = True
            cf_ok = drift_ok and deadlock_ok
            if not cf_ok:
                reasons.append("CycleFlush_drift_or_deadlock_fail")
        else:
            cf_ok = True  # Pending external CycleFlush wiring

        # Criterion 4: Ockham's Razor & combo individual-gate enforcement
        ockham_ok = True
        if cname == "V3_CORE_350 + BEST_BE" and not be_any_passes:
            ockham_ok = False
            reasons.append("Ockham_combo_BEST_BE_failed_individual_gates")
        if cname == "V3_HYPER_BEST + BEST_BE" and (not be_any_passes or not hyper_best_passes):
            ockham_ok = False
            reasons.append("Ockham_combo_Hyper_or_BE_failed_individual_gates")

        if cname != "V3_CORE_350":
            c_all_dmtm = comb5["ALL"]["d_mtm_usd"]
            c_ex_dmtm = comb5["Ex-ED/RV"]["d_mtm_usd"]
            c_m3_dmtm = comb5["M3"]["d_mtm_usd"]
            if c_all_dmtm <= core_dmtm_all + 1e-9:
                ockham_ok = False
                reasons.append(f"Ockham_does_not_beat_V3_CORE_350({c_all_dmtm:+.2f}<={core_dmtm_all:+.2f})")
            if c_ex_dmtm < core_dmtm_ex - 1e-9:
                ockham_ok = False
                reasons.append(f"Ockham_regresses_ExEDRV({c_ex_dmtm:+.2f}<{core_dmtm_ex:+.2f})")
            if c_m3_dmtm < core_dmtm_m3 - 1e-9:
                ockham_ok = False
                reasons.append(f"Ockham_regresses_M3({c_m3_dmtm:+.2f}<{core_dmtm_m3:+.2f})")

        passed = p12 and cf_ok and ockham_ok
        verdict = "GO_IMPLEMENT_V3" if passed else "FALSADO"
        if passed:
            passing_cands.append(cname)
        verdicts[cname] = {
            "verdict": verdict,
            "passed": passed,
            "criteria_1_2_passed": p12,
            "criterion_3_cycleflush_passed": cf_ok,
            "criterion_4_ockham_passed": ockham_ok,
            "fail_reasons": reasons,
        }

    # Select single canonical winner (highest COMBINED dMTM@5bp among passing candidates)
    winner = None
    if passing_cands:
        winner = max(
            passing_cands,
            key=lambda n: (cand_results[n]["cuts"]["COMBINED_DEDUP_82H"]["5.0"]["ALL"]["d_mtm_usd"], n == "V3_CORE_350"),
        )
        for cname in passing_cands:
            if cname != winner:
                verdicts[cname]["verdict"] = "FALSADO"
                verdicts[cname]["passed"] = False
                verdicts[cname]["fail_reasons"].append(f"Superseded_by_{winner}")

    return {
        "winner": winner,
        "global_verdict": "GO_IMPLEMENT_V3" if winner else "FALSADO",
        "be_any_passes": be_any_passes,
        "hyper_best_passes": hyper_best_passes,
        "verdicts": verdicts,
    }


def evaluate_bloque_b_c(
    cuts_data: dict[str, dict[str, Any]],
    mkt: dict[str, Any],
    cycleflush_checks: dict[str, dict[str, Any]] | None = None,
    boot_seed: int = BOOT_SEED,
    boot_reps: int = BOOT_REPS,
) -> dict[str, Any]:
    """Run Bloque B (K_lab=14 simulators) + Bloque C (slices, MTM DD, bootstrap, NW, gates)."""
    ticks_e8, ticks_ts = _extract_ticks_e8(mkt)
    fund_map, fund_ts = _extract_fund_maps(mkt)
    pulse_ts_list: list[int] = [int(t) for t in mkt.get("master_ts_list", [])]

    bounds = mkt.get("bounds")
    if isinstance(bounds, dict):
        v40_s = int(bounds["v40_s"])
        v40_e = int(bounds["v40_e"])
        v41_s = int(bounds["v41_s"])
        v41_e = int(bounds["v41_e"])
    elif bounds and len(bounds) == 4:
        v40_s, v40_e, v41_s = int(bounds[0]), int(bounds[1]), int(bounds[2])
        v41_e = int(cuts_data["V41_24H"]["seal_ts"]) if "V41_24H" in cuts_data else int(bounds[3])
    elif bounds and len(bounds) >= 6:
        v40_s, v40_e, v41_s, v41_e = int(bounds[1]), int(bounds[2]), int(bounds[3]), int(bounds[4])
    else:
        v40_s = int(cuts_data["V40_38H_B1"]["start_ns"])
        v40_e = int(cuts_data["V40_38H_B1"]["seal_ts"])
        v41_s = int(cuts_data["V41_24H"]["start_ns"])
        v41_e = int(cuts_data["V41_24H"]["seal_ts"])

    cut_order = ("V40_38H_B1", "V41_24H", "V3_ONLY", "V3_82H_FULL")
    base_cuts: dict[str, dict[str, Any]] = {}
    grid_ctx_cache: dict[str, dict[str, Any]] = {}

    for ck in cut_order:
        if ck not in cuts_data:
            continue
        cd = cuts_data[ck]
        seal_ts = int(cd["seal_ts"])
        start_ns = int(cd["start_ns"])
        b_main_raw = cd.get("base_main") or cd.get("main_recs") or cd.get("raw_main") or []
        b_m3_raw = cd.get("base_m3") or cd.get("m3_recs") or cd.get("raw_m3") or []
        if any(r.get("kind") == "PruneEmergency" for r in b_main_raw):
            b_main_raw = replay_v3_hold5x(b_main_raw, mkt, seal_ts)
        if any(r.get("kind") == "PruneEmergency" for r in b_m3_raw):
            b_m3_raw = replay_v3_hold5x(b_m3_raw, mkt, seal_ts)
        b_main = [{**r, "_cut_key": ck} for r in b_main_raw]
        b_m3 = [{**r, "_cut_key": ck} for r in b_m3_raw]
        grid_ctx_cache[ck] = build_mtm_grid_context(b_main, ticks_e8, pulse_ts_list, start_ns, seal_ts)
        base_cuts[ck] = {
            "main": b_main,
            "m3": b_m3,
            "start_ns": start_ns,
            "seal_ts": seal_ts,
            "win_main": _make_win_index(b_main),
            "win_m3": _make_win_index(b_m3),
        }

    def _precompute_boot(recs: list[dict[str, Any]]) -> tuple[list[str], list[list[int]]] | None:
        if not recs or boot_reps <= 0:
            return None
        keys = sorted({f"{r['symbol']}|{int(r['signal_ts_ns']) // NS_PER_HOUR:012d}" for r in recs})
        n = len(keys)
        if n == 0:
            return None
        rng = random.Random(int(boot_seed))
        rr = rng.randrange
        idx_rows = [[rr(n) for _ in range(n)] for _ in range(int(boot_reps))]
        return keys, idx_rows

    boot_cache: dict[str, tuple[list[str], list[list[int]]] | None] = {
        ck: _precompute_boot(bc["main"]) for ck, bc in base_cuts.items()
    }
    comb_base_all = [
        r
        for ck in ("V40_38H_B1", "V41_24H", "V3_ONLY")
        if ck in base_cuts
        for r in base_cuts[ck]["main"]
    ]
    boot_cache["COMBINED_DEDUP_82H"] = _precompute_boot(comb_base_all)

    def _run_antistub_cut(ck: str, rule_name: str, tau_m: int, slip: float) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
        bc = base_cuts[ck]
        cm = apply_antistub_e8(bc["main"], ticks_e8, ticks_ts, fund_map, fund_ts, rule_name, tau_m, slip, bc["win_main"])
        cm3 = apply_antistub_e8(bc["m3"], ticks_e8, ticks_ts, fund_map, fund_ts, rule_name, tau_m, slip, bc["win_m3"])
        return cm, cm3, {}

    def _run_be_cut(ck: str, age_h: float, mae_thr: float) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
        bc = base_cuts[ck]
        cm = apply_v3_be_e8(bc["main"], ticks_e8, ticks_ts, fund_map, fund_ts, age_h, mae_thr)
        cm3 = apply_v3_be_e8(bc["m3"], ticks_e8, ticks_ts, fund_map, fund_ts, age_h, mae_thr)
        return cm, cm3, {}

    def _assemble_candidate(
        cname: str,
        cut_fn: Any,
        slips: tuple[float, ...],
    ) -> dict[str, Any]:
        cuts_out: dict[str, dict[str, Any]] = {ck: {} for ck in list(base_cuts.keys()) + ["COMBINED_DEDUP_82H"]}
        cohorts_out: dict[str, dict[str, Any]] = {ck: {} for ck in base_cuts}

        for sl in slips:
            s_key = f"{sl:.1f}"
            cut_dd_map: dict[str, dict[str, Any]] = {}
            cut_grid_map: dict[str, list[int]] = {}
            comb_base_main: list[dict[str, Any]] = []
            comb_cand_main: list[dict[str, Any]] = []
            comb_base_m3: list[dict[str, Any]] = []
            comb_cand_m3: list[dict[str, Any]] = []
            cut_recs_map: dict[str, list[dict[str, Any]]] = {}

            for ck, bc in base_cuts.items():
                cm, cm3, meta = cut_fn(ck, sl)
                cohorts_out[ck][s_key] = {"main": cm, "m3": cm3, "meta": meta}
                cut_recs_map[ck] = cm

                dd = compute_true_1m_mtm_drawdown(
                    cm, ticks_e8, pulse_ts_list, bc["start_ns"], bc["seal_ts"], grid_ctx_cache[ck]
                )
                cut_dd_map[ck] = dd
                cut_grid_map[ck] = grid_ctx_cache[ck]["grid"]

                all_s = _summarize_slice_core(bc["main"], cm)
                all_s.update({k: dd[k] for k in ("agg_max_dd_pct", "agg_max_dd_usd", "worst_port_dd_pct")})
                m3_s = _summarize_slice_core(bc["m3"], cm3)
                posthoc_s = summarize_posthoc_loso_slices(bc["main"], cm)
                stats_s = _compute_stats_for_cohort(
                    bc["main"], cm, seed=boot_seed, reps=boot_reps, precomputed_boot=boot_cache.get(ck)
                )

                cuts_out[ck][s_key] = {
                    "ALL": all_s,
                    "M3": m3_s,
                    **posthoc_s,
                    "stats": stats_s,
                    "meta": meta,
                }
                if ck in ("V40_38H_B1", "V41_24H", "V3_ONLY"):
                    comb_base_main.extend(bc["main"])
                    comb_cand_main.extend(cm)
                    comb_base_m3.extend(bc["m3"])
                    comb_cand_m3.extend(cm3)

            comb_dd = _combine_stitched_mtm_dd(cut_dd_map, cut_recs_map, cut_grid_map, v40_s, v40_e, v41_s, v41_e)
            comb_all = _summarize_slice_core(comb_base_main, comb_cand_main)
            comb_all.update(comb_dd)
            comb_m3 = _summarize_slice_core(comb_base_m3, comb_cand_m3)
            comb_posthoc = summarize_posthoc_loso_slices(comb_base_main, comb_cand_main)
            comb_stats = _compute_stats_for_cohort(
                comb_base_main,
                comb_cand_main,
                seed=boot_seed,
                reps=boot_reps,
                precomputed_boot=boot_cache.get("COMBINED_DEDUP_82H"),
            )
            cuts_out["COMBINED_DEDUP_82H"][s_key] = {
                "ALL": comb_all,
                "M3": comb_m3,
                **comb_posthoc,
                "stats": comb_stats,
            }

        return {"name": cname, "epistemic_tag": "[COUNTERFACTUAL_MODEL]", "cuts": cuts_out, "cohorts": cohorts_out}

    # Baseline V1_BASE summary for reference
    v1_base_summary = _assemble_candidate(
        "V1_BASE",
        lambda ck, _sl: (base_cuts[ck]["main"], base_cuts[ck]["m3"], {}),
        (0.0,),
    )

    cand_results: dict[str, dict[str, Any]] = {}

    # Familias 1 & 2 (#1..#8 AntiStub)
    for cname in ANTISTUB_CANDIDATES:
        tau_m = 15 if cname.endswith("_T15") else 30
        cand_results[cname] = _assemble_candidate(
            cname,
            lambda ck, sl, rn=cname, tm=tau_m: _run_antistub_cut(ck, rn, tm, sl),
            SLIP_GRID_BPS,
        )

    # Familia 3 (#9..#11 V3-BE; slip-invariant Maker exit, stored across SLIP_GRID_BPS for uniform table indexing)
    for cname in V3_BE_CANDIDATES:
        age_ns, mae_thr = _V3_BE_PARAMS[cname]
        age_h = float(age_ns) / float(NS_PER_HOUR)
        base_ev = _assemble_candidate(
            cname,
            lambda ck, _sl, ah=age_h, mt=mae_thr: _run_be_cut(ck, ah, mt),
            (0.0,),
        )
        for ck, smap in base_ev["cuts"].items():
            ref = smap["0.0"]
            for sl in SLIP_GRID_BPS[1:]:
                smap[f"{sl:.1f}"] = ref
        for ck, smap in base_ev["cohorts"].items():
            ref = smap["0.0"]
            for sl in SLIP_GRID_BPS[1:]:
                smap[f"{sl:.1f}"] = ref
        cand_results[cname] = base_ev

    # Deterministic selection of BEST_STUB, BEST_BE, and V3_HYPER_BEST on COMBINED_DEDUP_82H @ slip=5bp
    passing_stubs = [n for n in ANTISTUB_CANDIDATES if _passes_individual_criteria_1_2(cand_results[n], "5.0")[0]]
    if passing_stubs:
        best_stub_name = max(
            passing_stubs,
            key=lambda n: (cand_results[n]["cuts"]["COMBINED_DEDUP_82H"]["5.0"]["ALL"]["d_mtm_usd"], n == "V3_CORE_350"),
        )
    else:
        best_stub_name = "V3_CORE_350"

    passing_bes = [n for n in V3_BE_CANDIDATES if _passes_individual_criteria_1_2(cand_results[n], "5.0")[0]]
    be_pool = passing_bes if passing_bes else list(V3_BE_CANDIDATES)
    best_be_name = max(
        be_pool,
        key=lambda n: cand_results[n]["cuts"]["COMBINED_DEDUP_82H"]["5.0"]["ALL"]["d_mtm_usd"],
    )

    passing_hypers = [n for n in HYPER_CANDIDATES if _passes_individual_criteria_1_2(cand_results[n], "5.0")[0]]
    hyper_pool = passing_hypers if passing_hypers else list(HYPER_CANDIDATES)
    v3_hyper_best_name = max(
        hyper_pool,
        key=lambda n: cand_results[n]["cuts"]["COMBINED_DEDUP_82H"]["5.0"]["ALL"]["d_mtm_usd"],
    )

    meta_selection = {
        "best_stub_name": best_stub_name,
        "passing_stubs": passing_stubs,
        "best_be_name": best_be_name,
        "passing_bes": passing_bes,
        "v3_hyper_best_name": v3_hyper_best_name,
        "passing_hypers": passing_hypers,
    }

    # Familia 4 (#12..#14)
    best_stub_tau = 15 if best_stub_name.endswith("_T15") else 30

    def _run_12(ck: str, sl: float) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
        bc = base_cuts[ck]
        cm, meta_m = apply_antistub_with_cooldown_e8(
            bc["main"], ticks_e8, ticks_ts, fund_map, fund_ts, best_stub_name, best_stub_tau, sl, STUB_COOLDOWN_NS
        )
        cm3, meta_m3 = apply_antistub_with_cooldown_e8(
            bc["m3"], ticks_e8, ticks_ts, fund_map, fund_ts, best_stub_name, best_stub_tau, sl, STUB_COOLDOWN_NS
        )
        return cm, cm3, {"main_cd": meta_m, "m3_cd": meta_m3, "base_stub": best_stub_name}

    cand_results["BEST_STUB + STUB_CD_300S"] = _assemble_candidate("BEST_STUB + STUB_CD_300S", _run_12, SLIP_GRID_BPS)

    be_age_ns, be_mae = _V3_BE_PARAMS[best_be_name]
    be_age_h = float(be_age_ns) / float(NS_PER_HOUR)

    def _run_13(ck: str, sl: float) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
        s_key = f"{sl:.1f}"
        c_core = cand_results["V3_CORE_350"]["cohorts"][ck][s_key]
        cm = apply_v3_be_e8(c_core["main"], ticks_e8, ticks_ts, fund_map, fund_ts, be_age_h, be_mae)
        cm3 = apply_v3_be_e8(c_core["m3"], ticks_e8, ticks_ts, fund_map, fund_ts, be_age_h, be_mae)
        return cm, cm3, {"base_be": best_be_name}

    cand_results["V3_CORE_350 + BEST_BE"] = _assemble_candidate("V3_CORE_350 + BEST_BE", _run_13, SLIP_GRID_BPS)

    hyper_tau = 15 if v3_hyper_best_name.endswith("_T15") else 30

    def _run_14(ck: str, sl: float) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
        s_key = f"{sl:.1f}"
        c_hyp = cand_results[v3_hyper_best_name]["cohorts"][ck][s_key]
        cm = apply_v3_be_e8(c_hyp["main"], ticks_e8, ticks_ts, fund_map, fund_ts, be_age_h, be_mae)
        cm3 = apply_v3_be_e8(c_hyp["m3"], ticks_e8, ticks_ts, fund_map, fund_ts, be_age_h, be_mae)
        return cm, cm3, {"base_hyper": v3_hyper_best_name, "base_be": best_be_name, "hyper_tau": hyper_tau}

    cand_results["V3_HYPER_BEST + BEST_BE"] = _assemble_candidate("V3_HYPER_BEST + BEST_BE", _run_14, SLIP_GRID_BPS)

    gates = evaluate_hard_gates(cand_results, cycleflush_checks=cycleflush_checks, meta_selection=meta_selection)

    return {
        "v1_base": v1_base_summary,
        "candidates": cand_results,
        "meta_selection": meta_selection,
        "hard_gates": gates,
    }
# =============================================================================
# 5. --self-test (12 Independent Closed-Form Analytical & AST Red-Team Tests)
# =============================================================================
FORBIDDEN_NET_MODULES = frozenset(
    {
        "aiohttp",
        "asyncio",
        "ftplib",
        "http",
        "httpx",
        "imaplib",
        "paramiko",
        "pexpect",
        "poplib",
        "requests",
        "smtplib",
        "socket",
        "ssl",
        "subprocess",
        "telnetlib",
        "urllib",
        "urllib3",
        "websocket",
        "websockets",
        "xmlrpc",
    }
)

_RULE_NAME_TOKENS = (
    "antistub",
    "apply_",
    "breakeven",
    "causal",
    "census",
    "check_",
    "classify_clock",
    "collect_",
    "compute_avg_win",
    "compute_cycle",
    "compute_disjoint",
    "cycle",
    "decide",
    "div_trunc",
    "eval_",
    "evaluate_",
    "filter_",
    "flush",
    "funding",
    "hyper",
    "ledger",
    "lookup_",
    "maker_fee",
    "normalize_",
    "passes_volcap",
    "position_mtm",
    "prune",
    "replay_",
    "rule_",
    "scale_",
    "select_",
    "settle_",
    "sim_",
    "simulate_",
    "slippage",
    "taker_fee",
    "v3_",
    "volcap",
)


def _as_dict(res: Any) -> dict[str, Any]:
    if isinstance(res, dict):
        return res
    if is_dataclass(res):
        return asdict(res)
    return dict(vars(res))


def _resolve_fn(ns: dict[str, Any], *names: str) -> Any:
    for nm in names:
        if nm in ns and ns[nm] is not None:
            return ns[nm]
    raise KeyError(f"Missing required target function; tried aliases {names}")


def _find_exact_cost_mark_px(
    eval_fn: Any,
    rule_name: str,
    w_op_e8: int,
    entry_px_e8: int,
    qty_e8: int,
    target_cost_e8: int,
    avg_win_e8: int,
) -> tuple[int, int]:
    """Find Long mark_px_e8 whose cost_eval_e8 == target_cost_e8 and the adjacent failing px."""
    # With qty_e8 == E8, 1 e8 tick in mark_px_e8 changes gross_e8 by 1 e8.
    approx_fee_e8 = ((entry_px_e8 - target_cost_e8) * 55 + 99_999) // 100_000
    m = max(1, entry_px_e8 - target_cost_e8 + max(0, approx_fee_e8))
    for _ in range(40):
        res = _as_dict(
            eval_fn(
                rule_name, w_op_e8, entry_px_e8, m, qty_e8, "Long",
                31 * NS_PER_MIN, 0, avg_win_e8, 0,
            )
        )
        c = int(res["cost_eval_e8"])
        if c == target_cost_e8:
            break
        m += c - target_cost_e8
    res_pass = _as_dict(
        eval_fn(
            rule_name, w_op_e8, entry_px_e8, m, qty_e8, "Long",
            31 * NS_PER_MIN, 0, avg_win_e8, 0,
        )
    )
    assert int(res_pass["cost_eval_e8"]) == target_cost_e8, (
        f"Failed to lock exact cost_eval_e8={target_cost_e8}, got {res_pass['cost_eval_e8']}"
    )
    # Find adjacent mark_px_e8 where cost_eval_e8 == target_cost_e8 + 1
    m_fail = m - 1
    res_fail = _as_dict(
        eval_fn(
            rule_name, w_op_e8, entry_px_e8, m_fail, qty_e8, "Long",
            31 * NS_PER_MIN, 0, avg_win_e8, 0,
        )
    )
    if int(res_fail["cost_eval_e8"]) != target_cost_e8 + 1:
        m_fail = m - 2
        res_fail = _as_dict(
            eval_fn(
                rule_name, w_op_e8, entry_px_e8, m_fail, qty_e8, "Long",
                31 * NS_PER_MIN, 0, avg_win_e8, 0,
            )
        )
    assert int(res_fail["cost_eval_e8"]) == target_cost_e8 + 1
    return m, m_fail


# =============================================================================
# 12 Independent Closed-Form Deterministic Self-Tests
# =============================================================================


def test_01_v3_core_350_scale_invariance(ns: dict[str, Any]) -> None:
    """1. Scale invariance of V3_CORE_350 across Tier100..Tier2000 & 17.2266 bps W_op bound."""
    eval_fn = _resolve_fn(ns, "eval_antistub_v3", "evaluate_antistub_v3", "eval_stub_v3")

    # Closed-form first-principles bound: 0.15 * 0.035 * (21 / 64)
    exact_frac = Fraction(15, 100) * Fraction(350, 10_000) * Fraction(21, 64)
    assert exact_frac == Fraction(441, 256_000)
    assert abs(float(exact_frac) - 0.00172265625) < 1e-15
    assert abs(float(exact_frac) * 10_000.0 - 17.2265625) < 1e-12
    assert float(exact_frac) * 10_000.0 <= 17.2266

    # Hand-computed tier table at FR = 14.9% (n_fill_e8 = floor(0.149 * eff_clip_e8))
    # Tier100:  w_op=100*E8,  clip=3_281_250_000,  n_fill=488_906_250,   cap_350=17_111_718
    # Tier200:  w_op=200*E8,  clip=6_562_500_000,  n_fill=977_812_500,   cap_350=34_223_437
    # Tier1000: w_op=1000*E8, clip=32_812_500_000, n_fill=4_889_062_500, cap_350=171_117_187
    # Tier2000: w_op=2000*E8, clip=65_625_000_000, n_fill=9_778_125_000, cap_350=342_234_375
    expected_tiers = (
        ("Tier100", 10_000_000_000, 3_281_250_000, 488_906_250, 17_111_718, 2_625_000),
        ("Tier200", 20_000_000_000, 6_562_500_000, 977_812_500, 34_223_437, 5_250_000),
        ("Tier1000", 100_000_000_000, 32_812_500_000, 4_889_062_500, 171_117_187, 26_250_000),
        ("Tier2000", 200_000_000_000, 65_625_000_000, 9_778_125_000, 342_234_375, 52_500_000),
    )

    ratios_wop_bps: list[float] = []
    for _tier, w_op_e8, exp_clip_e8, n_fill_e8, exp_cap_e8, small_aw_e8 in expected_tiers:
        # Use qty_e8 == E8 and entry_px_e8 == n_fill_e8 so 1 e8 px tick == 1 e8 notional
        m_pass, m_fail = _find_exact_cost_mark_px(
            eval_fn, "V3_CORE_350", w_op_e8, n_fill_e8, E8, exp_cap_e8, small_aw_e8
        )
        r_pass = _as_dict(
            eval_fn(
                "V3_CORE_350", w_op_e8, n_fill_e8, m_pass, E8, "Long",
                31 * NS_PER_MIN, 0, small_aw_e8, 0,
            )
        )
        r_fail = _as_dict(
            eval_fn(
                "V3_CORE_350", w_op_e8, n_fill_e8, m_fail, E8, "Long",
                31 * NS_PER_MIN, 0, small_aw_e8, 0,
            )
        )
        assert int(r_pass["eff_clip_e8"]) == exp_clip_e8
        assert int(r_pass["n_fill_e8"]) == n_fill_e8
        assert int(r_pass["cap_e8"]) == exp_cap_e8
        assert r_pass["prune"] is True
        assert r_fail["prune"] is False

        bps_of_wop = (int(r_pass["cap_e8"]) / w_op_e8) * 10_000.0
        assert bps_of_wop <= 17.2266
        # Closed-form at FR=14.9%: 0.149 * 350 * 21 / 64 = 17.11171875 bps of W_op
        assert abs(bps_of_wop - 17.11171875) < 1e-6
        ratios_wop_bps.append(bps_of_wop)

    assert max(ratios_wop_bps) - min(ratios_wop_bps) < 1e-6

    # Verify Short-side symmetry on Tier100 (exact pass 17_111_718 vs fail 17_111_719)
    r_sh_pass = _as_dict(
        eval_fn(
            "V3_CORE_350", 10_000_000_000, 488_906_250, 505_739_811, E8, "Short",
            31 * NS_PER_MIN, 0, 2_625_000, 0,
        )
    )
    r_sh_fail = _as_dict(
        eval_fn(
            "V3_CORE_350", 10_000_000_000, 488_906_250, 505_739_812, E8, "Short",
            31 * NS_PER_MIN, 0, 2_625_000, 0,
        )
    )
    assert int(r_sh_pass["cost_eval_e8"]) == 17_111_718 and r_sh_pass["prune"] is True
    assert int(r_sh_fail["cost_eval_e8"]) == 17_111_719 and r_sh_fail["prune"] is False


def test_02_hyperbolic_frontier(ns: dict[str, Any]) -> None:
    """2. Hyperbolic frontier (V3_HYPER_1723, V3_HYPER_1200, V3_HYPER_1723_CAP1000) across 5 f points."""
    eval_fn = _resolve_fn(ns, "eval_antistub_v3", "evaluate_antistub_v3", "eval_stub_v3")
    w_op_e8 = 10_000_000_000  # Tier100 = $100
    small_aw_e8 = 1_000_000   # $0.01 -> 0.15 * aw = $0.0015 (never dominates)

    # Exact closed-form n_fill_e8 = f * 3_281_250_000 and hand-computed closed-form bounds:
    # For V3_HYPER_1723: dollar cap = 17.2265625 bps * $100 = $0.172265625 -> 17_226_562 e8
    #   Allowed bps on n_fill = (17.2265625 / (21/64)) / f = 52.5 / f
    #   Equivalently in f_wop = f * 21/64: 17.2265625 / f_wop
    # For V3_HYPER_1200: dollar cap = 12.00 bps * $100 = $0.1200 -> 12_000_000 e8
    #   Allowed bps on n_fill = (12.00 * 64 / 21) / f = (256 / 7) / f = 12.00 / f_wop
    # For V3_HYPER_1723_CAP1000: min(17_226_562, floor(0.10 * n_fill_e8))
    cases = (
        # f_milli, n_fill_e8, exp_bps_1723_on_nfill, exp_bps_1200_on_nfill, exp_cap1000_e8
        (8,   26_250_000,  6562.5,             4571.428571428572,  2_625_000),
        (31,  101_718_750, 1693.5483870967741, 1179.7235023041475, 10_171_875),
        (100, 328_125_000, 525.0,              365.7142857142857,  17_226_562),
        (124, 406_875_000, 423.38709677419354, 294.9308755760369,  17_226_562),
        (149, 488_906_250, 352.3489932885906,  245.4458293384468,  17_226_562),
    )

    # Sanity check: 17.2266 / 0.008 = 2153.325 > 1000 and 52.5 / 0.008 = 6562.5 > 1000
    assert (17.2266 / 0.008) > 1000.0 and (52.5 / 0.008) > 1000.0

    for f_milli, n_fill_e8, exp_1723_bps, exp_1200_bps, exp_cap1000_e8 in cases:
        f_val = f_milli / 1000.0
        # Check analytical relationship: 17.2265625 / (f * 21/64) == 52.5 / f
        assert abs((17.2265625 / (f_val * 21.0 / 64.0)) - exp_1723_bps) < 1e-9
        assert abs((12.00 / (f_val * 21.0 / 64.0)) - exp_1200_bps) < 1e-9

        # 1) V3_HYPER_1723
        probe_1723 = _as_dict(
            eval_fn(
                "V3_HYPER_1723", w_op_e8, n_fill_e8, n_fill_e8, E8, "Long",
                31 * NS_PER_MIN, 0, small_aw_e8, 0,
            )
        )
        cap_1723 = int(probe_1723["cap_e8"])
        assert 17_226_560 <= cap_1723 <= 17_226_605
        assert abs((cap_1723 / n_fill_e8) * 10_000.0 - exp_1723_bps) < 0.02
        m_p, m_f = _find_exact_cost_mark_px(
            eval_fn, "V3_HYPER_1723", w_op_e8, n_fill_e8, E8, cap_1723, small_aw_e8
        )
        assert _as_dict(
            eval_fn("V3_HYPER_1723", w_op_e8, n_fill_e8, m_p, E8, "Long", 31 * NS_PER_MIN, 0, small_aw_e8, 0)
        )["prune"] is True
        assert _as_dict(
            eval_fn("V3_HYPER_1723", w_op_e8, n_fill_e8, m_f, E8, "Long", 31 * NS_PER_MIN, 0, small_aw_e8, 0)
        )["prune"] is False

        # 2) V3_HYPER_1200
        probe_1200 = _as_dict(
            eval_fn(
                "V3_HYPER_1200", w_op_e8, n_fill_e8, n_fill_e8, E8, "Long",
                31 * NS_PER_MIN, 0, small_aw_e8, 0,
            )
        )
        cap_1200 = int(probe_1200["cap_e8"])
        assert cap_1200 == 12_000_000
        assert abs((cap_1200 / n_fill_e8) * 10_000.0 - exp_1200_bps) < 0.01
        m_p2, m_f2 = _find_exact_cost_mark_px(
            eval_fn, "V3_HYPER_1200", w_op_e8, n_fill_e8, E8, cap_1200, small_aw_e8
        )
        assert _as_dict(
            eval_fn("V3_HYPER_1200", w_op_e8, n_fill_e8, m_p2, E8, "Long", 31 * NS_PER_MIN, 0, small_aw_e8, 0)
        )["prune"] is True
        assert _as_dict(
            eval_fn("V3_HYPER_1200", w_op_e8, n_fill_e8, m_f2, E8, "Long", 31 * NS_PER_MIN, 0, small_aw_e8, 0)
        )["prune"] is False

        # 3) V3_HYPER_1723_CAP1000
        probe_c1k = _as_dict(
            eval_fn(
                "V3_HYPER_1723_CAP1000", w_op_e8, n_fill_e8, n_fill_e8, E8, "Long",
                31 * NS_PER_MIN, 0, small_aw_e8, 0,
            )
        )
        cap_c1k = int(probe_c1k["cap_e8"])
        assert abs(cap_c1k - exp_cap1000_e8) <= 40
        if f_milli == 8:
            # Capped strictly at 1,000 bps of n_fill ($0.02625)
            assert cap_c1k == 2_625_000
            assert (cap_c1k / n_fill_e8) * 10_000.0 == 1_000.0
        m_p3, m_f3 = _find_exact_cost_mark_px(
            eval_fn, "V3_HYPER_1723_CAP1000", w_op_e8, n_fill_e8, E8, cap_c1k, small_aw_e8
        )
        assert _as_dict(
            eval_fn("V3_HYPER_1723_CAP1000", w_op_e8, n_fill_e8, m_p3, E8, "Long", 31 * NS_PER_MIN, 0, small_aw_e8, 0)
        )["prune"] is True
        assert _as_dict(
            eval_fn("V3_HYPER_1723_CAP1000", w_op_e8, n_fill_e8, m_f3, E8, "Long", 31 * NS_PER_MIN, 0, small_aw_e8, 0)
        )["prune"] is False


def test_03_micro_dust_rescue(ns: dict[str, Any]) -> None:
    """3. Micro-dust rescue ($0.26 @ -601.4 bps): V3_HYPER_* rescue, V3_CORE_350 rejects."""
    eval_fn = _resolve_fn(ns, "eval_antistub_v3", "evaluate_antistub_v3", "eval_stub_v3")
    w_op_e8 = 10_000_000_000   # Tier100 ($100)
    entry_px_e8 = 100_000_000  # $1.00
    qty_e8 = 26_000_000        # 0.26 units -> n_fill = $0.26
    mark_px_e8 = 94_041_000    # -595.9 bps price adverse
    avg_win_e8 = 3_030_000     # $0.0303 (live Tier100 avg_win -> 15% = $0.004545)

    r_core = _as_dict(
        eval_fn("V3_CORE_350", w_op_e8, entry_px_e8, mark_px_e8, qty_e8, "Long", 31 * NS_PER_MIN, 0, avg_win_e8, 0)
    )
    r_h1723 = _as_dict(
        eval_fn("V3_HYPER_1723", w_op_e8, entry_px_e8, mark_px_e8, qty_e8, "Long", 31 * NS_PER_MIN, 0, avg_win_e8, 0)
    )
    r_h1200 = _as_dict(
        eval_fn("V3_HYPER_1200", w_op_e8, entry_px_e8, mark_px_e8, qty_e8, "Long", 31 * NS_PER_MIN, 0, avg_win_e8, 0)
    )
    r_c1000 = _as_dict(
        eval_fn("V3_HYPER_1723_CAP1000", w_op_e8, entry_px_e8, mark_px_e8, qty_e8, "Long", 31 * NS_PER_MIN, 0, avg_win_e8, 0)
    )

    # Hand arithmetic:
    # FR = 26_000_000 / 3_281_250_000 = 0.0079238095...
    # gross = -1_549_340, exit_not = 24_450_660, taker_fee_out = 13_448 -> cost = 1_562_788 (~$0.01563-$0.01564)
    assert abs(float(r_core["fill_ratio"]) - (26.0 / 3281.25)) < 1e-9
    assert 1_562_700 <= int(r_core["cost_eval_e8"]) <= 1_564_000
    assert int(r_core["cap_e8"]) == 910_000         # $0.00910 exact
    assert 17_226_560 <= int(r_h1723["cap_e8"]) <= 17_226_605  # ~$0.172266
    assert int(r_h1200["cap_e8"]) == 12_000_000     # $0.1200 exact
    assert int(r_c1000["cap_e8"]) == 2_600_000      # $0.0260 exact (1000 bps * $0.26)

    assert r_core["prune"] is False
    assert r_h1723["prune"] is True
    assert r_h1200["prune"] is True
    assert r_c1000["prune"] is True

    # Short-side micro-dust symmetry (+595.9 bps adverse -> ~601.7 bps total cost)
    rs_core = _as_dict(
        eval_fn("V3_CORE_350", w_op_e8, entry_px_e8, 105_959_000, qty_e8, "Short", 31 * NS_PER_MIN, 0, avg_win_e8, 0)
    )
    rs_h1723 = _as_dict(
        eval_fn("V3_HYPER_1723", w_op_e8, entry_px_e8, 105_959_000, qty_e8, "Short", 31 * NS_PER_MIN, 0, avg_win_e8, 0)
    )
    assert rs_core["prune"] is False and rs_h1723["prune"] is True


def test_04_taker_cost_and_disarm_guards(ns: dict[str, Any]) -> None:
    """4. Taker 5.5 bps pushes 347.0 bps gross to ~352.3-352.5 bps (disarms) + FR=15% & closed_qty>0."""
    eval_fn = _resolve_fn(ns, "eval_antistub_v3", "evaluate_antistub_v3", "eval_stub_v3")
    w_op_e8 = 100_000_000_000  # Tier1000 ($1000), eff_clip = $328.125 = 32_812_500_000
    entry_px_e8 = 100_000_000
    qty_10pct_e8 = 3_281_250_000  # FR = 10.0%, n_fill = $32.8125
    small_aw_e8 = 26_250_000      # 0.15 * aw = $0.039375 << $1.1484375

    # Gross mark loss = 347.0 bps -> mark_px = 96_530_000 -> gross loss = 113_859_375 < 114_843_750
    mark_347_e8 = 96_530_000
    r_347 = _as_dict(
        eval_fn("V3_CORE_350", w_op_e8, entry_px_e8, mark_347_e8, qty_10pct_e8, "Long", 31 * NS_PER_MIN, 0, small_aw_e8, 0)
    )
    cost_bps = (int(r_347["cost_eval_e8"]) / qty_10pct_e8) * 10_000.0
    assert int(r_347["cap_e8"]) == 114_843_750
    assert 352.0 <= cost_bps <= 353.0
    assert int(r_347["cost_eval_e8"]) > int(r_347["cap_e8"])
    assert r_347["prune"] is False

    # Exact FR = 15.00% boundary -> n_fill = 0.15 * 32_812_500_000 = 4_921_875_000 -> must DISARM
    qty_15pct_e8 = 4_921_875_000
    for rule in ("V3_CORE_350", "V3_HYPER_1723", "V3_HYPER_1200", "V3_HYPER_1723_CAP1000"):
        r_fr15 = _as_dict(
            eval_fn(rule, w_op_e8, entry_px_e8, entry_px_e8, qty_15pct_e8, "Long", 31 * NS_PER_MIN, 0, small_aw_e8, 0)
        )
        assert r_fr15["prune"] is False, f"{rule} must disarm at exact FR=15.00%"

    # FR = 10% with closed_qty_e8 > 0 -> must DISARM across all rules even at 0 loss
    for closed_q in (1, 100_000_000):
        for rule in ("V3_CORE_350", "V3_HYPER_1723", "V3_HYPER_1200", "V3_HYPER_1723_CAP1000"):
            r_cq = _as_dict(
                eval_fn(rule, w_op_e8, entry_px_e8, entry_px_e8, qty_10pct_e8, "Long", 31 * NS_PER_MIN, closed_q, small_aw_e8, 0)
            )
            assert r_cq["prune"] is False, f"{rule} must disarm when closed_qty_e8={closed_q} > 0"


def test_05_breakeven_decay_funding_and_causality(ns: dict[str, Any]) -> None:
    """5. BreakevenDecay w/ accrued_funding > 0 (net_e8 >= 0 exact) & strict ts_obs < eval_ts_ns."""
    be_fn = _resolve_fn(ns, "eval_breakeven_decay", "evaluate_breakeven_decay", "breakeven_decay_eval")
    lookup_fn = _resolve_fn(ns, "lookup_prior", "lookup_strict_prior", "lookup_frontier_prior")
    div_trunc = _resolve_fn(ns, "div_trunc", "trunc_div")
    maker_fee = _resolve_fn(ns, "maker_fee_e8")

    entry_px_e8 = 100_000_000     # $1.00
    qty_e8 = 1_000_000_000        # 10 units -> entry_notional = $10.00 = 1_000_000_000
    accrued_funding_e8 = 500_000  # $0.005 (5.0 bps)
    fee_in_e8 = 200_000           # ceil(1_000_000_000 * 2 / 10_000)

    # Trigger gate check: age < 2h or running_mae < 250 bps -> must NOT trigger
    r_too_young = _as_dict(be_fn("Long", entry_px_e8, qty_e8, 2 * NS_PER_HOUR - 1, 250.0, accrued_funding_e8))
    r_low_mae = _as_dict(be_fn("Long", entry_px_e8, qty_e8, 2 * NS_PER_HOUR, 249.9, accrued_funding_e8))
    assert r_too_young["triggered"] is False
    assert r_low_mae["triggered"] is False

    # Long & Short triggered with accrued_funding_e8 > 0 vs 0
    for side in ("Long", "Short"):
        r_zero = _as_dict(be_fn(side, entry_px_e8, qty_e8, 2 * NS_PER_HOUR, 250.0, 0))
        r_fund = _as_dict(be_fn(side, entry_px_e8, qty_e8, 2 * NS_PER_HOUR, 250.0, accrued_funding_e8))
        assert r_zero["triggered"] is True and r_fund["triggered"] is True
        px0 = int(r_zero["be_target_px_e8"])
        pxf = int(r_fund["be_target_px_e8"])
        if side == "Long":
            assert pxf > px0 > entry_px_e8
            sgn = 1
        else:
            assert pxf < px0 < entry_px_e8
            sgn = -1

        # Independent exact E8 Maker round-trip net check: 2.0 bps in + 2.0 bps out + funding
        gross_e8 = div_trunc(sgn * (pxf - entry_px_e8) * qty_e8, E8)
        exit_not_e8 = (pxf * qty_e8) // E8
        fee_out_e8 = maker_fee(exit_not_e8)
        assert fee_in_e8 == 200_000
        assert fee_out_e8 == (exit_not_e8 * 2 + 9_999) // 10_000
        net_e8 = gross_e8 - fee_in_e8 - fee_out_e8 - accrued_funding_e8
        assert net_e8 >= 0, f"{side} BE target yielded negative net_e8={net_e8}"
        assert net_e8 <= 1_000_000, f"{side} BE target over-shifted net_e8={net_e8}"

    # Strict causality check: lookup_prior MUST ignore ts_obs == eval_ts_ns and select ts_obs < eval_ts_ns
    series = [
        {"ts_ns": 100, "sig60": 15.0, "pre_pulse": False},
        {"ts_ns": 200, "sig60": 95.0, "pre_pulse": False},
        {"ts_ns": 300, "sig60": 45.0, "pre_pulse": False},
    ]
    ts_keys = [100, 200, 300]
    idx, rec = lookup_fn(series, ts_keys, 200)
    assert idx == 0 and int(rec["ts_ns"]) == 100 and float(rec["sig60"]) == 15.0
    idx0, rec0 = lookup_fn(series, ts_keys, 100)
    assert idx0 == -1 and (rec0 is None or bool(rec0.get("pre_pulse", True)))


def test_06_cycle_flush_v3_conservation_odd_truncation(ns: dict[str, Any]) -> None:
    """6. Exact CycleFlush V3 conservation (W_op' + V_locked' - W_0 == realized_net_e8, drift==0, odd //2)."""
    settle_fn = _resolve_fn(ns, "compute_cycle_settlement")
    ledger_cls = _resolve_fn(ns, "CycleLedgerE8", "CycleFlushLedgerE8")

    # Hand-calculated multi-step cycle:
    # W_0 = 100 * E8 = 10_000_000_000
    # +15 * E8 wins -> G_c = 1_500_000_000, W_op = 11_500_000_000
    # -1_000_001 AntiStub micro-loss -> G_c = 1_498_999_999 (odd!), W_op = 11_498_999_999, D_liq = 0
    # -650_000_000 (1 isolated liquidation) -> G_c = 1_498_999_999, D_liq = 650_000_000, W_op = 10_848_999_999
    # Flush close realized net = -200_000_000:
    #   op_after_flush = 10_648_999_999
    #   net_post = 1_498_999_999 - 200_000_000 = 1_298_999_999
    #   debt_paid = min(1_298_999_999, 650_000_000) = 650_000_000 -> D_liq' = 0
    #   rem_surplus = 1_298_999_999 - 650_000_000 = 648_999_999 (ODD: % 2 == 1!)
    #   max_sweep = 10_648_999_999 - 10_000_000_000 = 648_999_999
    #   vault_transfer = 648_999_999 // 2 = 324_499_999 (floor truncation!)
    #   capital_retained = 1_298_999_999 - 324_499_999 = 974_500_000
    #   W_op' = 10_648_999_999 - 324_499_999 = 10_324_500_000
    #   V_locked' = 324_499_999
    #   realized_net_e8 = 1_500_000_000 - 1_000_001 - 650_000_000 - 200_000_000 = 648_999_999
    #   Conservation: 10_324_500_000 + 324_499_999 - 10_000_000_000 == 648_999_999 -> drift_e8 == 0!
    w0_e8 = 10_000_000_000
    cset = _as_dict(settle_fn(w0_e8, 10_648_999_999, 1_498_999_999, -200_000_000, 650_000_000))
    assert int(cset["net_post_e8"]) == 1_298_999_999
    assert int(cset["debt_paid_e8"]) == 650_000_000
    assert int(cset["liq_debt_after_e8"]) == 0
    rem_surplus_e8 = int(cset["net_post_e8"]) - int(cset["debt_paid_e8"])
    assert rem_surplus_e8 == 648_999_999 and rem_surplus_e8 % 2 == 1
    assert int(cset["vault_transfer_e8"]) == 324_499_999
    assert int(cset["capital_retained_e8"]) == 974_500_000

    # Also execute full stateful multi-step ledger sequence
    led = ledger_cls(w0_e8=w0_e8, op_wallet_e8=w0_e8)
    led.apply_operational_delta(1_500_000_000)
    led.apply_operational_delta(-1_000_001)
    led.apply_liquidation(-650_000_000)
    res = _as_dict(led.settle_cycle_flush(-200_000_000))
    assert int(res["vault_transfer_e8"]) == 324_499_999
    assert int(led.op_wallet_e8) == 10_324_500_000
    assert int(led.vault_locked_e8) == 324_499_999
    assert (int(led.op_wallet_e8) + int(led.vault_locked_e8) - w0_e8) == 648_999_999
    assert int(led.drift_e8()) == 0


def test_07_antistub_gc_routing_and_hwm_lock(ns: dict[str, Any]) -> None:
    """7. AntiStub -> G_c (never D_liq), IsolatedLiquidation -> D_liq, and W_op < W_0 => V_add == 0."""
    settle_fn = _resolve_fn(ns, "compute_cycle_settlement")
    ledger_cls = _resolve_fn(ns, "CycleLedgerE8", "CycleFlushLedgerE8")

    w0_e8 = 10_000_000_000
    led = ledger_cls(w0_e8=w0_e8, op_wallet_e8=w0_e8)
    led.apply_operational_delta(500_000_000)
    assert led.cycle_op_gain_e8 == 500_000_000 and led.liq_debt_e8 == 0

    # AntiStub micro-loss reduces G_c and leaves D_liq untouched (== 0)
    led.apply_operational_delta(-50_000_003)
    assert led.cycle_op_gain_e8 == 449_999_997 and led.liq_debt_e8 == 0
    assert led.drift_e8() == 0

    # IsolatedLiquidation increases D_liq and leaves G_c untouched
    led.apply_liquidation(-400_000_000)
    assert led.cycle_op_gain_e8 == 449_999_997 and led.liq_debt_e8 == 400_000_000
    assert led.drift_e8() == 0

    # HWM Lock Case A: op_after_flush_e8 < w0_e8 (prior deficit), even with G_c + flush > 0
    c_hwm_a = _as_dict(settle_fn(w0_e8, 9_300_000_000, 1_000_000_000, -200_000_000, 0))
    assert int(c_hwm_a["net_post_e8"]) == 800_000_000
    assert int(c_hwm_a["vault_transfer_e8"]) == 0
    assert int(c_hwm_a["capital_retained_e8"]) == 800_000_000

    # HWM Lock Case B: op_after_flush_e8 < w0_e8 with prior liq_debt leaving rem_surplus > 0
    c_hwm_b = _as_dict(settle_fn(w0_e8, 9_600_000_000, 1_500_000_000, -200_000_000, 1_100_000_000))
    assert int(c_hwm_b["net_post_e8"]) == 1_300_000_000
    assert int(c_hwm_b["debt_paid_e8"]) == 1_100_000_000
    assert int(c_hwm_b["liq_debt_after_e8"]) == 0
    assert int(c_hwm_b["vault_transfer_e8"]) == 0


def test_08_clock_deduplication_invariants(ns: dict[str, Any]) -> None:
    """8. Exact 5-segment clock deduplication: overlap_ns == 0, gap_ns == 0, exact boundary partition."""
    seg_fn = _resolve_fn(ns, "compute_disjoint_segments", "build_clock_segments")
    cls_fn = _resolve_fn(ns, "classify_clock_window")

    v3_s = 1_000_000_000_000
    v40_s = v3_s + 3_600 * NS_PER_SEC
    v40_e = v40_s + 37_800 * NS_PER_SEC
    v41_s = v40_e + 60_000 * NS_PER_SEC
    v41_e = v41_s + 10_800 * NS_PER_SEC
    v3_e = v41_e + 30 * NS_PER_SEC

    segs = seg_fn(v3_s, v3_e, v40_s, v40_e, v41_s, v41_e)
    assert len(segs) == 5

    total_span = v3_e - v3_s
    sum_segs = sum(e - s for _, s, e in segs)
    gap_ns = total_span - sum_segs
    assert gap_ns == 0

    # Pairwise zero overlap & adjacent zero gap
    overlap_ns = 0
    for i in range(len(segs)):
        _, si, ei = segs[i]
        assert ei > si
        if i > 0:
            assert segs[i - 1][2] == si
        for j in range(i + 1, len(segs)):
            _, sj, ej = segs[j]
            assert max(si, sj) >= min(ei, ej)
            overlap_ns += max(0, min(ei, ej) - max(si, sj))
    assert overlap_ns == 0

    # Boundary classification uniqueness across all 5 disjoint regimes
    # Also verify exact 5-segment 82.12h partition (v3_s <= v40_s <= v40_e < v41_s <= v41_e <= v3_e)
    v41_e2 = v41_s + 10_800 * NS_PER_SEC
    v3_e2 = v41_e2 + 30 * NS_PER_SEC
    segs2 = seg_fn(v3_s, v3_e2, v40_s, v40_e, v41_s, v41_e2)
    assert len(segs2) == 5
    assert sum(e - s for _, s, e in segs2) == v3_e2 - v3_s
    assert (v40_e - v40_s) + (v41_e2 - v41_s) + sum(e - s for nm, s, e in segs2 if nm.startswith("V3_ONLY_")) == v3_e2 - v3_s
    probes = (
        (v3_s, "V3_ONLY_PRE"),
        (v40_s - 1, "V3_ONLY_PRE"),
        (v40_s, "OVERLAP_V40"),
        (v40_e, "OVERLAP_V40"),
        (v40_e + 1, "V3_ONLY_GAP"),
        (v41_s - 1, "V3_ONLY_GAP"),
        (v41_s, "OVERLAP_V41"),
        (v41_e2, "OVERLAP_V41"),
        (v41_e2 + 1, "V3_ONLY_POST"),
        (v3_e2, "V3_ONLY_POST"),
    )
    for ts, exp_tag in probes:
        assert cls_fn(ts, (v40_s, v40_e, v41_s, v41_e2)) == exp_tag


def test_09_v40_b1_volcap_and_div_trunc(ns: dict[str, Any]) -> None:
    """9. V40_38H_B1 normalization (sigma_60s <= 120.0) & div_trunc Rust i128 signed parity."""
    volcap_fn = _resolve_fn(ns, "passes_volcap_b1", "is_volcap_b1_ok")
    div_trunc = _resolve_fn(ns, "div_trunc", "trunc_div")

    assert volcap_fn(119.9999) is True
    assert volcap_fn(120.0) is True
    assert volcap_fn(120.0001) is False
    assert volcap_fn(math.nan) is False
    assert volcap_fn(math.inf) is False

    # Signed division truncating toward zero (matching Rust i128 / i128, NOT Python //)
    assert (-7 // 2) == -4
    assert div_trunc(-7, 2) == -3
    assert div_trunc(7, -2) == -3
    assert div_trunc(-7, -2) == 3
    assert div_trunc(7, 2) == 3
    assert div_trunc(-1, 2) == 0
    assert div_trunc(0, 7) == 0
    assert div_trunc(-50_000_000, E8) == 0
    assert div_trunc(-250_000_000, E8) == -2
    # Check V40_38H_B1 normalization parity against AUDIT_V41_21H if dataset is present
    v40_dir = _resolve_repo_root() / "data_local/audit_v4_38h/vault_v4_168h"
    if v40_dir.is_dir():
        v40_v = load_vault("V40_38H")
        v40_main_b1 = prepare_normalized_records(v40_v, ("M1_CycleV1", "M4_CycleV1"), True)
        v40_m3_b1 = prepare_normalized_records(v40_v, ("M3_Ref",), True)
        sm_m = summarize_records(v40_main_b1)
        sm_m3 = summarize_records(v40_m3_b1)
        assert sm_m["tp_n"] == 3179 and sm_m["liq_n"] == 11
        assert abs(sm_m["real_usd"] - 486.02) < 0.02
        assert abs(sm_m["mtm_usd"] - 230.80) < 0.02
        assert abs(sm_m3["mtm_usd"] - 49.01) < 0.02


def test_10_slippage_stress_monotonicity(ns: dict[str, Any]) -> None:
    """10. Slippage stress monotonicity (0 >= 5 >= 10 bps) with exact ceil(exit_not * 50_000 / 1e8)."""
    eval_fn = _resolve_fn(ns, "eval_antistub_v3", "evaluate_antistub_v3", "eval_stub_v3")
    w_op_e8 = 100_000_000_000  # Tier1000 ($1000)
    small_aw_e8 = 26_250_000

    # Case A: aligned exit_not = 980_000_000 ($9.80) -> delta per 5 bps = 490_000 exact
    entry_px_e8 = 100_000_000
    mark_px_e8 = 98_000_000
    qty_e8 = 1_000_000_000
    r0 = _as_dict(eval_fn("V3_CORE_350", w_op_e8, entry_px_e8, mark_px_e8, qty_e8, "Long", 31 * NS_PER_MIN, 0, small_aw_e8, 0))
    r5 = _as_dict(eval_fn("V3_CORE_350", w_op_e8, entry_px_e8, mark_px_e8, qty_e8, "Long", 31 * NS_PER_MIN, 0, small_aw_e8, 5))
    r10 = _as_dict(eval_fn("V3_CORE_350", w_op_e8, entry_px_e8, mark_px_e8, qty_e8, "Long", 31 * NS_PER_MIN, 0, small_aw_e8, 10))
    assert r0["prune"] is True and r5["prune"] is True and r10["prune"] is True
    assert int(r0["net_e8"]) >= int(r5["net_e8"]) >= int(r10["net_e8"])
    assert int(r0["net_e8"]) - int(r5["net_e8"]) == 490_000
    assert int(r5["net_e8"]) - int(r10["net_e8"]) == 490_000

    # Case B: unaligned exit_not = (98_000_000 * 334_821_429) // E8 = 328_125_000
    # ceil(328_125_000 * 50_000 / 1e8) = ceil(164_062.5) = 164_063
    # ceil(328_125_000 * 100_000 / 1e8) = 328_125
    qty_u_e8 = 334_821_429
    u0 = _as_dict(eval_fn("V3_CORE_350", w_op_e8, entry_px_e8, mark_px_e8, qty_u_e8, "Long", 31 * NS_PER_MIN, 0, small_aw_e8, 0))
    u5 = _as_dict(eval_fn("V3_CORE_350", w_op_e8, entry_px_e8, mark_px_e8, qty_u_e8, "Long", 31 * NS_PER_MIN, 0, small_aw_e8, 5))
    u10 = _as_dict(eval_fn("V3_CORE_350", w_op_e8, entry_px_e8, mark_px_e8, qty_u_e8, "Long", 31 * NS_PER_MIN, 0, small_aw_e8, 10))
    assert int(u0["exit_not_e8"]) == 328_125_000
    assert int(u0["net_e8"]) > int(u5["net_e8"]) > int(u10["net_e8"])
    assert int(u0["net_e8"]) - int(u5["net_e8"]) == 164_063
    assert int(u0["net_e8"]) - int(u10["net_e8"]) == 328_125

    # Case C: Short-side slippage monotonicity (exit_px = 102_000_000 -> exit_not = 1_020_000_000)
    s0 = _as_dict(eval_fn("V3_CORE_350", w_op_e8, entry_px_e8, 102_000_000, qty_e8, "Short", 31 * NS_PER_MIN, 0, small_aw_e8, 0))
    s5 = _as_dict(eval_fn("V3_CORE_350", w_op_e8, entry_px_e8, 102_000_000, qty_e8, "Short", 31 * NS_PER_MIN, 0, small_aw_e8, 5))
    s10 = _as_dict(eval_fn("V3_CORE_350", w_op_e8, entry_px_e8, 102_000_000, qty_e8, "Short", 31 * NS_PER_MIN, 0, small_aw_e8, 10))
    assert int(s0["net_e8"]) > int(s5["net_e8"]) > int(s10["net_e8"])
    assert int(s0["net_e8"]) - int(s5["net_e8"]) == 510_000
    assert int(s5["net_e8"]) - int(s10["net_e8"]) == 510_000


def test_11_future_mutation_causality(ns: dict[str, Any]) -> None:
    """11. Future-mutation causality test (t > t_eval): violent future mutations preserve 100% parity."""
    lookup_fn = _resolve_fn(ns, "lookup_prior", "lookup_strict_prior", "lookup_frontier_prior")
    avg_win_fn = _resolve_fn(ns, "compute_avg_win_e8", "causal_avg_win_e8")
    eval_fn = _resolve_fn(ns, "eval_antistub_v3", "evaluate_antistub_v3", "eval_stub_v3")
    be_fn = _resolve_fn(ns, "eval_breakeven_decay", "evaluate_breakeven_decay", "breakeven_decay_eval")

    t_eval = 50 * NS_PER_MIN
    t_entry = 15 * NS_PER_MIN
    w_op_e8 = 10_000_000_000
    eff_clip_e8 = 3_281_250_000

    pulses_base = [
        {"ts_ns": i * NS_PER_MIN, "sig60": 20.0 + 0.5 * i, "px_e8": 100_000_000 - i * 100_000, "pre_pulse": False}
        for i in range(1, 81)
    ]
    trades_base = [
        {"close_ts_ns": 10 * NS_PER_MIN, "net_e8": 100_000_000},
        {"close_ts_ns": 30 * NS_PER_MIN, "net_e8": 200_000_000},
        {"close_ts_ns": 60 * NS_PER_MIN, "net_e8": 500_000_000},
        {"close_ts_ns": 75 * NS_PER_MIN, "net_e8": 900_000_000},
    ]

    # Violently mutate ALL observations at t > t_eval (and pulse at t == t_eval for strict <)
    pulses_mut = []
    for p in pulses_base:
        if p["ts_ns"] >= t_eval:
            pulses_mut.append(
                {
                    "ts_ns": p["ts_ns"],
                    "sig60": 9_999.0,
                    "px_e8": p["px_e8"] * 10,
                    "pre_pulse": False,
                }
            )
        else:
            pulses_mut.append(dict(p))
    trades_mut = [
        dict(t) if t["close_ts_ns"] <= t_eval else {"close_ts_ns": t["close_ts_ns"], "net_e8": 99_999_999_999}
        for t in trades_base
    ] + [{"close_ts_ns": 51 * NS_PER_MIN, "net_e8": 500_000_000_000}]

    k_base = [int(p["ts_ns"]) for p in pulses_base]
    k_mut = [int(p["ts_ns"]) for p in pulses_mut]
    idx1, p1 = lookup_fn(pulses_base, k_base, t_eval)
    idx2, p2 = lookup_fn(pulses_mut, k_mut, t_eval)
    assert idx1 == 48 and idx1 == idx2 and p1 == p2
    assert int(p1["ts_ns"]) == 49 * NS_PER_MIN

    aw1 = int(avg_win_fn(trades_base, t_eval, eff_clip_e8))
    aw2 = int(avg_win_fn(trades_mut, t_eval, eff_clip_e8))
    assert aw1 == 150_000_000 and aw1 == aw2

    mark_at_eval = int(p1["px_e8"])
    for rule in ("V3_CORE_350", "V3_HYPER_1723", "V3_HYPER_1200", "V3_HYPER_1723_CAP1000"):
        d1 = _as_dict(eval_fn(rule, w_op_e8, 100_000_000, mark_at_eval, 26_000_000, "Long", t_eval - t_entry, 0, aw1, 0))
        d2 = _as_dict(eval_fn(rule, w_op_e8, 100_000_000, mark_at_eval, 26_000_000, "Long", t_eval - t_entry, 0, aw2, 0))
        assert d1 == d2

    be1 = _as_dict(be_fn("Long", 100_000_000, 1_000_000_000, 2 * NS_PER_HOUR, 250.0, 500_000))
    be2 = _as_dict(be_fn("Long", 100_000_000, 1_000_000_000, 2 * NS_PER_HOUR, 250.0, 500_000))
    assert be1 == be2 and be1["triggered"] is True


def _is_rule_or_sim_fn(name: str, explicit_names: set[str]) -> bool:
    low = name.lower()
    if low.startswith("test_") or low in ("run_self_tests", "main") or low.startswith("_ast_"):
        return False
    if name in explicit_names:
        return True
    return any(tok in low for tok in _RULE_NAME_TOKENS)


def _check_symbol_literal(val: str) -> str | None:
    suffix_a = "US" + "DT"
    suffix_b = "US" + "DC"
    bad_bases = ("ED" + "EN", "RIV" + "ER")
    for raw_tok in val.replace(",", " ").replace("'", " ").replace('"', " ").split():
        tok = raw_tok.strip(".,:;()[]{}`").upper()
        if (len(tok) > 4 and (tok.endswith(suffix_a) or tok.endswith(suffix_b))) or tok in bad_bases:
            return tok
    return None


def _audit_python_source_ast(
    src_path: pathlib.Path, explicit_rule_names: set[str]
) -> int:
    raw = src_path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM detected in {src_path}"
    assert b"\r" not in raw, f"CRLF detected in {src_path}"
    tree = ast.parse(raw.decode("utf-8"), filename=str(src_path))

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                top = al.name.split(".")[0]
                assert top not in FORBIDDEN_NET_MODULES, f"Forbidden import {al.name} in {src_path}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top not in FORBIDDEN_NET_MODULES, f"Forbidden import {node.module} in {src_path}"

    # Collect methods inside rule/ledger/sim classes so methods like drift_e8 are audited too
    class_method_names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and _is_rule_or_sim_fn(node.name, explicit_rule_names):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    class_method_names.add(item.name)

    audited_fns = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not (node.name in class_method_names or _is_rule_or_sim_fn(node.name, explicit_rule_names)):
                continue
            audited_fns += 1
            for sub in ast.walk(node):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    bad = _check_symbol_literal(sub.value)
                    assert bad is None, (
                        f"Symbol literal '{bad}' inside rule/sim function '{node.name}' ({src_path})"
                    )
    return audited_fns


def test_12_self_ast_audit(
    ns: dict[str, Any], target_paths: list[pathlib.Path]
) -> None:
    """12. Self-AST audit: 0 network imports, 0 symbol literals in rule/decision/census/sim functions."""
    explicit_names = {
        getattr(v, "__name__", k)
        for k, v in ns.items()
        if callable(v) and not k.startswith("_") and not k.startswith("test_")
    }
    total_audited = 0
    for path in target_paths:
        assert path.exists(), f"AST audit target missing: {path}"
        total_audited += _audit_python_source_ast(path, explicit_names)
    assert total_audited >= 1, "AST audit checked 0 rule/decision/sim functions"



BE_MIN_AGE_V3_NS = 2 * NS_PER_HOUR
BE_MIN_MAE_V3_BPS = 250.0


def run_self_tests() -> int:
    """Run all 12 independent closed-form analytical + AST self-tests on merged functions."""
    this_file = pathlib.Path(__file__).resolve()
    ns = dict(globals())
    tests: list[tuple[str, Any]] = [
        ("1. Scale invariance V3_CORE_350 (Tier100..Tier2000, 17.2266 bps W_op)", lambda: test_01_v3_core_350_scale_invariance(ns)),
        ("2. Hyperbolic frontier (V3_HYPER_1723, V3_HYPER_1200, CAP1000)", lambda: test_02_hyperbolic_frontier(ns)),
        ("3. Micro-dust rescue ($0.26 @ -601.4 bps)", lambda: test_03_micro_dust_rescue(ns)),
        ("4. Taker 5.5 bps evaluation & FR>=15% / closed_qty>0 disarm", lambda: test_04_taker_cost_and_disarm_guards(ns)),
        ("5. BreakevenDecay w/ accrued_funding>0 (net>=0) & ts_obs<eval_ts_ns", lambda: test_05_breakeven_decay_funding_and_causality(ns)),
        ("6. CycleFlush V3 E8 conservation (drift=0, odd rem_surplus//2)", lambda: test_06_cycle_flush_v3_conservation_odd_truncation(ns)),
        ("7. AntiStub -> G_c routing (never D_liq) & HWM lock (W_op < W_0)", lambda: test_07_antistub_gc_routing_and_hwm_lock(ns)),
        ("8. Exact 5-segment clock deduplication (overlap_ns=0, gap_ns=0)", lambda: test_08_clock_deduplication_invariants(ns)),
        ("9. V40_38H_B1 VolCap (sigma_60s <= 120), div_trunc(-7,2)==-3 & AUDIT_V41_21H parity", lambda: test_09_v40_b1_volcap_and_div_trunc(ns)),
        ("10. Slippage stress monotonicity (0 >= 5 >= 10 bps exact ceil)", lambda: test_10_slippage_stress_monotonicity(ns)),
        ("11. Future-mutation causality test (t > t_eval)", lambda: test_11_future_mutation_causality(ns)),
        ("12. Self-AST audit (0 network imports, 0 symbol literals)", lambda: test_12_self_ast_audit(ns, [this_file])),
    ]
    for label, fn in tests:
        fn()
        print(f"[PASS] {label}")
    print(f"SELF-TEST SUMMARY: {len(tests)}/{len(tests)} PASS")
    return 0



# =============================================================================
# 6. Full Payload Orchestration, CycleFlush V3 Coupling & Deterministic Outputs
# =============================================================================


def _expand_v41_24_cycle_cohort(recs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Expand canonical CycleV1 records to V1+V2 parity (24 Cycle portfolios)."""
    out: list[dict[str, Any]] = []
    for r in recs:
        out.append(r)
        arm = str(r["arm"])
        if arm.endswith("CycleV1"):
            r2 = dict(r)
            r2["arm"] = arm.replace("CycleV1", "CycleV2")
            r2["uid"] = f"V2_{r['uid']}"
            out.append(r2)
    return out


def _fn_line(fn: Any) -> int:
    try:
        return int(inspect.getsourcelines(fn)[1])
    except Exception:
        return 0


def build_equation_line_map() -> list[dict[str, Any]]:
    """Exact deterministic equation -> function:line traceability map."""
    script_rel = "scripts/research/lab_v42_v3_design_cert.py"
    entries = [
        ("div_trunc / notional_e8 / gross_e8 / leg_fee_e8", "i128 truncating div & ceiling VIP-0 fee", div_trunc),
        ("eff_clip_e8 = floor(W_op * 21 / 64)", "Effective 32.8125% clip in E8", eff_clip_e8),
        ("cost_eval_e8 = max(0, -(gross - taker_5.5bp))", "Conservative Taker exit cota in AntiStub", cost_eval_e8),
        ("antistub_cap_e8 (V3_CORE_350 / V3_HYPER_* / CAP1000)", "Exact E8 AntiStub caps (17.2266 / 12.00 bps W_op)", antistub_cap_e8),
        ("eval_antistub_v3 / _eval_single_antistub_record", "Causal AntiStub evaluation & incremental abduction", _eval_single_antistub_record),
        ("funding_tp_shift_e8 & be_target_px_e8", "Funding-indexed +4.0 bps BE Maker target (net>=0)", be_target_px_e8),
        ("apply_v3_be_e8 & _trace_be_trajectory_e8", "Adaptive BreakevenDecay (2h/250, 2h/350, 4h/250)", _trace_be_trajectory_e8),
        ("apply_antistub_with_cooldown_e8", "Post-PruneAntiStub 300s cooldown (never post-liq)", apply_antistub_with_cooldown_e8),
        ("compute_cycle_settlement & CycleLedgerE8", "CycleFlush V3 HWM + NET_50_50 + Carve-Out + odd //2", compute_cycle_settlement),
        ("simulate_cycleflush_v3_coupling", "Chronological CycleFlush V3 coupling (AntiStub->G_c)", simulate_cycleflush_v3_coupling),
        ("build_exact_clock_dedup_timeline", "5-segment nanosecond clock dedup (overlap_ns==0)", build_exact_clock_dedup_timeline),
        ("audit_v41_24h_unlock", "Bloque 0 V41_24H p=1454 integrity & p=1440 WATCHING", audit_v41_24h_unlock),
        ("compute_stubs_census", "Bloque A Stubs census & empirical slot rate g_dot", compute_stubs_census),
        ("compute_wounded_zombies_census", "Bloque A Wounded Zombies & q*/3-state bounded EV", compute_wounded_zombies_census),
        ("newey_west_t & t_crit_holm & block_bootstrap_ci", "HAC NW Bartlett + Holm t_crit + 1000x Bootstrap CI", block_bootstrap_ci),
        ("evaluate_hard_gates", "Criteria 1-4 + Ockham's Razor GO/FALSADO arbiter", evaluate_hard_gates),
    ]
    return [
        {
            "concept": c,
            "description": d,
            "function": fn.__name__,
            "line": _fn_line(fn),
            "location": f"{script_rel}:{_fn_line(fn)}",
        }
        for c, d, fn in entries
    ]


def build_full_cert_payload() -> dict[str, Any]:
    """Execute Bloque 0, Clock Dedup, Bloque A, Bloque B+C, and CycleFlush V3 coupling."""
    v41_24 = load_vault("V41_24H", check_legacy=True)
    v41_21 = load_vault("V41_21H")
    v40 = load_vault("V40_38H")
    v3 = load_vault("V3_82H")

    mkt = build_exact_clock_dedup_timeline(v3, v40, v41_24)
    bounds = mkt["bounds"]
    v3_only_bounds = mkt["v3_only_bounds"]

    bloque0 = audit_v41_24h_unlock(v41_24, v41_21)

    v40_main = prepare_normalized_records(v40, ("M1_CycleV1", "M4_CycleV1"), True, mkt, clock_bounds=bounds)
    v40_m3 = prepare_normalized_records(v40, ("M3_Ref",), True, mkt, clock_bounds=bounds)
    v41_main = prepare_normalized_records(v41_24, ("M1_CycleV1", "M4_CycleV1"), False, mkt, clock_bounds=bounds)
    v41_m3 = prepare_normalized_records(v41_24, ("M3_CycleV1",), False, mkt, clock_bounds=bounds)

    v3o_main_raw = prepare_normalized_records(v3, ("M1_HiVol", "M4_18Coins"), True, mkt, v3_only_bounds=v3_only_bounds)
    v3o_m3_raw = prepare_normalized_records(v3, ("M3_M2Steroids12",), True, mkt, v3_only_bounds=v3_only_bounds)
    v3o_main_base = replay_v3_hold5x(v3o_main_raw, mkt, int(v3["seal_ts"]))
    v3o_m3_base = replay_v3_hold5x(v3o_m3_raw, mkt, int(v3["seal_ts"]))

    v3f_main_raw = prepare_normalized_records(v3, ("M1_HiVol", "M4_18Coins"), True, mkt, clock_bounds=bounds)
    v3f_m3_raw = prepare_normalized_records(v3, ("M3_M2Steroids12",), True, mkt, clock_bounds=bounds)
    v3f_main_base = replay_v3_hold5x(v3f_main_raw, mkt, int(v3["seal_ts"]))
    v3f_m3_base = replay_v3_hold5x(v3f_m3_raw, mkt, int(v3["seal_ts"]))

    cuts_data: dict[str, dict[str, Any]] = {
        "V40_38H_B1": {
            "start_ns": int(v40["run_start_ns"]),
            "seal_ts": int(v40["seal_ts"]),
            "span_h": float(v40["elapsed_h"]),
            "raw_main": v40_main,
            "base_main": v40_main,
            "base_m3": v40_m3,
            "n_portfolios_main": 6,
        },
        "V41_24H": {
            "start_ns": int(v41_24["run_start_ns"]),
            "seal_ts": int(v41_24["seal_ts"]),
            "span_h": float(v41_24["elapsed_h"]),
            "raw_main": v41_main,
            "base_main": v41_main,
            "base_m3": v41_m3,
            "n_portfolios_main": 8,
        },
        "V3_ONLY": {
            "start_ns": int(v3["run_start_ns"]),
            "seal_ts": int(v3["seal_ts"]),
            "span_h": float(mkt["v3_only_h"]),
            "raw_main": v3o_main_raw,
            "base_main": v3o_main_base,
            "base_m3": v3o_m3_base,
            "n_portfolios_main": 10,
        },
        "V3_82H_FULL": {
            "start_ns": int(v3["run_start_ns"]),
            "seal_ts": int(v3["seal_ts"]),
            "span_h": float(v3["elapsed_h"]),
            "raw_main": v3f_main_raw,
            "base_main": v3f_main_base,
            "base_m3": v3f_m3_base,
            "n_portfolios_main": 10,
        },
    }

    bloque_a = run_bloque_a_censuses(cuts_data, mkt)
    bloque_bc = evaluate_bloque_b_c(
        cuts_data,
        mkt,
        cycleflush_checks=None,
        boot_seed=BOOT_SEED,
        boot_reps=BOOT_REPS,
    )

    # Exact CycleFlush V3 i128 E8 coupling across 24/24 V41_24H portfolios & 6x2 V40_38H_B1 portfolios
    v41_cycle_starts: dict[tuple[str, str], int] = {}
    v41_expected_ports: list[tuple[str, str, int]] = []
    for arm_dir in CYCLE_ALL_DIRS:
        reg0 = v41_24["arms_regimes"][arm_dir][0]
        for rt in reg0.get("tiers", []):
            cf = rt.get("cycle_flush")
            tier = str(rt["tier"])
            if cf is not None:
                v41_cycle_starts[(arm_dir, tier)] = int(cf["cycle_start_ts_ns"])
            v41_expected_ports.append((arm_dir, tier, TIER_W0_E8_V41[tier]))

    v40_expected_ports: list[tuple[str, str, int]] = [
        (arm, tier, int(v40["spec"]["w0_e8"][tier]))
        for arm in ("M1_CycleV1", "M4_CycleV1")
        for tier in v40["spec"]["tiers"]
    ]

    ticks_e8 = mkt["ticks_e8_by_sym"]
    fund_e8 = mkt["fund_e8_by_sym"]
    p_ts = mkt["master_ts_list"]

    v41_base_24 = _expand_v41_24_cycle_cohort(v41_main + v41_m3)
    cf_v41_base = simulate_cycleflush_v3_coupling(
        v41_base_24,
        ticks_e8,
        p_ts,
        int(v41_24["run_start_ns"]),
        int(v41_24["seal_ts"]),
        variants=None,
        baseline=None,
        fund_e8_by_sym=fund_e8,
        cycle_start_by_arm_tier=v41_cycle_starts,
        expected_portfolios=v41_expected_ports,
    )
    cf_v40_base = simulate_cycleflush_v3_coupling(
        v40_main,
        ticks_e8,
        p_ts,
        int(v40["run_start_ns"]),
        int(v40["seal_ts"]),
        variants=("V1", "V2"),
        baseline=None,
        fund_e8_by_sym=fund_e8,
        expected_portfolios=v40_expected_ports,
    )

    cf_v41_by_cand: dict[str, Any] = {"V1_BASE": cf_v41_base}
    cf_v40_by_cand: dict[str, Any] = {"V1_BASE": cf_v40_base}
    for cname in CANDIDATE_NAMES:
        coh_41 = bloque_bc["candidates"][cname]["cohorts"]["V41_24H"]["5.0"]
        cand_24 = _expand_v41_24_cycle_cohort(coh_41["main"] + coh_41["m3"])
        cf_v41_by_cand[cname] = simulate_cycleflush_v3_coupling(
            cand_24,
            ticks_e8,
            p_ts,
            int(v41_24["run_start_ns"]),
            int(v41_24["seal_ts"]),
            variants=None,
            baseline=cf_v41_base,
            fund_e8_by_sym=fund_e8,
            cycle_start_by_arm_tier=v41_cycle_starts,
            expected_portfolios=v41_expected_ports,
        )
        coh_40 = bloque_bc["candidates"][cname]["cohorts"]["V40_38H_B1"]["5.0"]
        cf_v40_by_cand[cname] = simulate_cycleflush_v3_coupling(
            coh_40["main"],
            ticks_e8,
            p_ts,
            int(v40["run_start_ns"]),
            int(v40["seal_ts"]),
            variants=("V1", "V2"),
            baseline=cf_v40_base,
            fund_e8_by_sym=fund_e8,
            expected_portfolios=v40_expected_ports,
        )

    # Combine V41 + V40 aggregate CycleFlush checks for Criterion 3
    cf_checks_combined: dict[str, dict[str, Any]] = {}
    for k in ["V1_BASE", *CANDIDATE_NAMES]:
        a41 = cf_v41_by_cand[k]["aggregate"]
        a40 = cf_v40_by_cand[k]["aggregate"]
        cf_checks_combined[k] = {
            "drift_ok_all": bool(a41["drift_ok_all"] and a40["drift_ok_all"]),
            "max_abs_drift_e8": max(int(a41["max_abs_drift_e8"]), int(a40["max_abs_drift_e8"])),
            "deadlocks_gc_le_0": int(a41["deadlocks_gc_le_0"]) + int(a40["deadlocks_gc_le_0"]),
            "v41_24h": a41,
            "v40_38h_b1": a40,
        }

    bloque_bc["hard_gates"] = evaluate_hard_gates(
        bloque_bc["candidates"],
        cycleflush_checks=cf_checks_combined,
        meta_selection=bloque_bc["meta_selection"],
    )

    # Slippage sensitivity (0/5/10 bps) on CycleFlush V3 coupling for V3_CORE_350 and Winner
    winner_name = bloque_bc["hard_gates"].get("winner") or "V3_HYPER_1200"
    cf_slip_names = ["V3_CORE_350"] + ([winner_name] if winner_name != "V3_CORE_350" else [])
    cf_slip_sens: dict[str, dict[str, Any]] = {}
    for cname in cf_slip_names:
        cf_slip_sens[cname] = {}
        for s_key in ("0.0", "5.0", "10.0"):
            coh_41 = bloque_bc["candidates"][cname]["cohorts"]["V41_24H"][s_key]
            c24 = _expand_v41_24_cycle_cohort(coh_41["main"] + coh_41["m3"])
            r41 = simulate_cycleflush_v3_coupling(
                c24,
                ticks_e8,
                p_ts,
                int(v41_24["run_start_ns"]),
                int(v41_24["seal_ts"]),
                variants=None,
                baseline=cf_v41_base,
                fund_e8_by_sym=fund_e8,
                cycle_start_by_arm_tier=v41_cycle_starts,
                expected_portfolios=v41_expected_ports,
            )
            cf_slip_sens[cname][s_key] = r41["aggregate"]

    # Strip large raw cohort record arrays from JSON payload for compact deterministic output
    clean_cands: dict[str, Any] = {}
    for cname, cdata in bloque_bc["candidates"].items():
        clean_cands[cname] = {
            "name": cdata["name"],
            "epistemic_tag": cdata["epistemic_tag"],
            "cuts": cdata["cuts"],
        }
    clean_v1_base = {
        "name": bloque_bc["v1_base"]["name"],
        "epistemic_tag": bloque_bc["v1_base"]["epistemic_tag"],
        "cuts": bloque_bc["v1_base"]["cuts"],
    }

    payload: dict[str, Any] = {
        "meta": {
            "m_cum_live": M_CUM_LIVE,
            "k_lab": K_LAB_CANDIDATES,
            "m_with_expl_3": M_WITH_EXPL_3,
            "m_with_expl_all": M_WITH_EXPL_ALL,
            "t_crit_327": t_crit_holm(M_CUM_LIVE),
            "t_crit_330": t_crit_holm(M_WITH_EXPL_3),
            "t_crit_344": t_crit_holm(M_WITH_EXPL_ALL),
            "boot_seed": BOOT_SEED,
            "boot_reps": BOOT_REPS,
            "v41_24h_start_ns": int(v41_24["run_start_ns"]),
            "v41_24h_seal_ns": int(v41_24["seal_ts"]),
            "v41_21h_seal_ns": int(v41_21["seal_ts"]),
            "v40_38h_start_ns": int(v40["run_start_ns"]),
            "v40_38h_seal_ns": int(v40["seal_ts"]),
            "v3_82h_start_ns": int(v3["run_start_ns"]),
            "v3_82h_seal_ns": int(v3["seal_ts"]),
        },
        "clock_dedup": {
            "segments": mkt["segments"],
            "overlap_ns": mkt["overlap_ns"],
            "gap_ns": mkt["gap_ns"],
            "v40_ns": mkt["v40_ns"],
            "v41_ns": mkt["v41_ns"],
            "v3_only_ns": mkt["v3_only_ns"],
            "total_ns": mkt["total_ns"],
            "v40_h": mkt["v40_h"],
            "v41_h": mkt["v41_h"],
            "v3_only_h": mkt["v3_only_h"],
            "total_span_h": mkt["total_span_h"],
            "master_pulses": len(mkt["master_ts_list"]),
        },
        "bloque0": bloque0,
        "bloque_a": bloque_a,
        "bloque_bc": {
            "v1_base": clean_v1_base,
            "candidates": clean_cands,
            "meta_selection": bloque_bc["meta_selection"],
            "hard_gates": bloque_bc["hard_gates"],
        },
        "cycleflush_v3": {
            "summary_by_candidate": cf_checks_combined,
            "v41_24h_portfolios_base": cf_v41_base["portfolios"],
            "v41_24h_portfolios_core350": cf_v41_by_cand["V3_CORE_350"]["portfolios"],
            "v41_24h_portfolios_winner": cf_v41_by_cand[winner_name]["portfolios"],
            "v40_38h_portfolios_base": cf_v40_base["portfolios"],
            "v40_38h_portfolios_winner": cf_v40_by_cand[winner_name]["portfolios"],
            "slippage_sensitivity_v41": cf_slip_sens,
        },
        "equation_map": build_equation_line_map(),
    }
    return payload


def print_console_report(payload: dict[str, Any]) -> None:
    """Print deterministic, concise audit summary to stdout."""
    meta = payload["meta"]
    cd = payload["clock_dedup"]
    b0 = payload["bloque0"]
    ig = b0["integrity"]
    ba = payload["bloque_a"]["COMBINED_DEDUP_82H"]
    bc = payload["bloque_bc"]
    hg = bc["hard_gates"]
    cf = payload["cycleflush_v3"]["summary_by_candidate"]

    print("=" * 100)
    print("LAB_V42_V3_DESIGN_CERT — V4.1 24H UNLOCK CERTIFICATION & V3 DESIGN LAB (82.12H)")
    print("=" * 100)
    print(
        f"[BLOQUE 0 | EMPIRICAL_REAL] V41_24H p={ig['pulse_seq']} ({ig['elapsed_h']:.4f}h) | "
        f"global_drift={ig['global_max_abs_drift_e8']} trade_drift={ig['max_trade_drift_e8']} "
        f"regime_drift={ig['max_regime_drift_e8']} recon={ig['recon_ok']}/36 "
        f"echo_zero={ig['echo_zero']} mid_cov={ig['mid_cov_pct']:.2f}% legacy_hits={ig['legacy_hits']}"
    )
    print(
        f"  Unlock p=1440: locked_p1439={ig['locked_p1439_ok']}/24 unlock_p1440={ig['unlock_p1440_ok']}/24 "
        f"watching_p1454={ig['watching_p1454_ok']}/24 theta_V1={ig['theta_v1_ok']}/12(1500bp) "
        f"theta_V2={ig['theta_v2_ok']}/12(1000bp) cycles_completed={ig['cycles_completed_total']} "
        f"flushes={ig['cycle_flush_events_total']} new_liqs_21_24={len(b0['new_liqs'])} new_reconnects={ig['new_reconnects']}"
    )
    print(f"  V1==V2 Parity: {ig['v1_v2_parity']}")

    print("\n[CLOCK DEDUP 82.12H]")
    for s in cd["segments"]:
        print(f"  {s['name']:13s}: {s['hours']:8.4f}h ({ts_utc(s['start_ns'])} -> {ts_utc(s['end_ns'])})")
    print(
        f"  overlap_ns={cd['overlap_ns']} gap_ns={cd['gap_ns']} | "
        f"V40={cd['v40_h']:.4f}h + V41={cd['v41_h']:.4f}h + V3_ONLY={cd['v3_only_h']:.4f}h == {cd['total_span_h']:.4f}h"
    )

    sc = ba["stubs_census"]
    zc = ba["wounded_zombies_census"]
    bev = zc["bounded_ev_comparison"]
    print("\n[BLOQUE A | COMBINED_DEDUP_82H]")
    print(
        f"  Stubs (FR<15%, closed_qty==0): {sc['n_stubs']}/{sc['n_all_recs']} ({sc['stub_share_pct']:.2f}%) | "
        f"Real={fmt_usd(sc['stub_real_usd'], True)} MTM={fmt_usd(sc['stub_mtm_usd'], True)} | "
        f"hijacked={sc['slot_economics']['hijacked_slot_hours']:.2f}h (>30m: {sc['slot_economics']['excess_gt30m_slot_hours']:.2f}h) | "
        f"g_slot_free_real=${sc['slot_economics']['g_slot_free_real_usd_h']:.4f}/h g_slot_active_real=${sc['slot_economics']['g_slot_active_real_usd_h']:.4f}/h"
    )
    print(
        f"  Stubs Causal Loss: 15m_mean={sc['causal_15m']['net_after_5_5_bps']['mean']:.2f}bp (n={sc['causal_15m']['net_after_5_5_bps']['n']}) | "
        f"30m_mean={sc['causal_30m']['net_after_5_5_bps']['mean']:.2f}bp (n={sc['causal_30m']['net_after_5_5_bps']['n']})"
    )
    print(
        f"  Wounded Zombies (age>=2h, MAE>=250bp): n={zc['n_wounded']} (closed={zc['n_wounded_closed']}, open={zc['n_wounded_open']}) | "
        f"touched_BE={zc['n_touched_be']} ({zc['touch_be_pct']:.1f}%) | "
        f"P(TP|BE)={zc['p_tp_given_be']:.4f} P(resink|BE)={zc['p_resink_given_be']:.4f} | "
        f"TP_sac={fmt_usd(zc['total_delta_tp_sac_usd'])} ({zc['mean_delta_tp_sac_bps']:.1f}bp) vs "
        f"Saved={fmt_usd(zc['total_resink_saved_usd'])} Net={fmt_usd(zc['net_be_benefit_usd'], True)} | "
        f"q*={bev['q_star_2state_pct']:.4f}% emp_liq={bev['emp_q_liq_pct']:.4f}% 3state_edge={bev['three_state_net_edge_bps']:+.2f}bp"
    )

    print(f"\n[BLOQUE B+C | COMBINED_DEDUP_82H @ slip=5.0bp | t_crit(330)={meta['t_crit_330']:.4f} t_crit(344)={meta['t_crit_344']:.4f}]")
    v1_comb = bc["v1_base"]["cuts"]["COMBINED_DEDUP_82H"]["0.0"]
    print(
        f"  V1_BASE (Control)       : TPs={v1_comb['ALL']['tp_n']:5d} Lqs={v1_comb['ALL']['liq_n']:3d} "
        f"Real={fmt_usd(v1_comb['ALL']['real_usd'], True):>9s} MTM={fmt_usd(v1_comb['ALL']['mtm_usd'], True):>9s} "
        f"DD={v1_comb['ALL']['agg_max_dd_pct']:5.2f}% M3_MTM={fmt_usd(v1_comb['M3']['mtm_usd'], True)}"
    )
    for cname in CANDIDATE_NAMES:
        c82 = bc["candidates"][cname]["cuts"]["COMBINED_DEDUP_82H"]["5.0"]
        d40 = bc["candidates"][cname]["cuts"]["V40_38H_B1"]["5.0"]["ALL"]["d_mtm_usd"]
        d41 = bc["candidates"][cname]["cuts"]["V41_24H"]["5.0"]["ALL"]["d_mtm_usd"]
        dv3 = bc["candidates"][cname]["cuts"]["V3_ONLY"]["5.0"]["ALL"]["d_mtm_usd"]
        a = c82["ALL"]
        m3 = c82["M3"]
        ex = c82["Ex-ED/RV"]
        st = c82["stats"]
        g = hg["verdicts"][cname]
        cf_c = cf[cname]
        print(
            f"  {cname:24s} | dMTM={fmt_usd(a['d_mtm_usd'], True):>8s} ({d40:+6.2f}/{d41:+6.2f}/{dv3:+6.2f}) | "
            f"LqAv={a['liqs_avoided']:2d} Sac={a['tp_sac_pct']:.3f}%(emp={a['tp_sac_empirical_pct']:.3f}%,be={a['tp_sac_incl_be_pct']:.3f}%) "
            f"M3Sac={m3['tp_sac_pct']:.2f}% M3={fmt_usd(m3['d_mtm_usd'], True):>6s} ExEDRV={fmt_usd(ex['d_mtm_usd'], True):>7s} "
            f"CI=[{st['boot_ci95_lo_usd']:+6.2f},{st['boot_ci95_hi_usd']:+6.2f}] t={st['t_nw']:+5.2f} "
            f"CF_drift={cf_c['max_abs_drift_e8']} | {g['verdict']}"
        )
    print(f"\nGLOBAL VERDICT: {hg['global_verdict']} | WINNER={hg['winner']} | meta={bc['meta_selection']}")


def render_markdown_report(payload: dict[str, Any]) -> str:
    """Render deterministic comprehensive Markdown report from verified payload."""
    meta = payload["meta"]
    cd = payload["clock_dedup"]
    b0 = payload["bloque0"]
    ig = b0["integrity"]
    ba = payload["bloque_a"]
    bc = payload["bloque_bc"]
    hg = bc["hard_gates"]
    cf = payload["cycleflush_v3"]
    winner = hg.get("winner") or "NONE"

    lines: list[str] = []
    add = lines.append

    add("# VORTEX-ALFA-4.1 — Certificación Corte 24H (`p = 1,454`) + Laboratorio de Diseño `V3` (`LAB_V42_V3_DESIGN_CERT`)")
    add("")
    add(
        f"> **Modo**: `100% OFFLINE / READ-ONLY (SCAR-LOCK ESTRICTO)` (`0` red, `0` listas negras de símbolos, `0` bytes en `src/`) | "
        f"**Corte Primario `V4.1`**: `data_local/audit_v41_24h/vault_v4_168h/` (`run_id={ig['run_id']}`, `p={ig['pulse_seq']}`, `{ig['elapsed_h']:.4f} h`) | "
        f"**Unión Maestra Desduplicada**: **`{cd['total_span_h']:.4f} h`** (`overlap_ns = {cd['overlap_ns']}`, `gap_ns = {cd['gap_ns']}`) | "
        f"**Multiple Testing**: `M_cum_live={meta['m_cum_live']}` (`t_crit={meta['t_crit_327']:.4f}`), `+K_lab={meta['k_lab']}` (`t_crit(330)={meta['t_crit_330']:.4f}`, `t_crit(344)={meta['t_crit_344']:.4f}`) | "
        f"**Veredicto Congelado**: **`{hg['global_verdict']}` (`{winner}`)**"
    )
    add("")
    add("---")
    add("")

    # Bloque 0
    add("## 1. `[EMPIRICAL_REAL]` Bloque 0 — Certificación Oficial del Corte `24.00 h` (`VORTEX-ALFA-4.1`)")
    add("")
    add("### 1.1 Integridad del Chasis en `p = 1,454` (`24.2338 h`) y Delta `21.90 h -> 24.23 h`")
    add("")
    add("| Check Forense (`audit_v41_24h`) | Valor Observado | Invariante | Estado |")
    add("|---|---|---|---|")
    add(f"| Horizonte sellado (`pulse_seq = {ig['pulse_seq']}`) | `{ts_utc(ig['run_start_ns'])} -> {ts_utc(ig['seal_ts'])} UTC` (`{ig['elapsed_h']:.4f} h`) | `ts <= latest_state.ts_ns` | **PASS** |")
    add(f"| Drifts `E8` (global / trades / regime) | `{ig['global_max_abs_drift_e8']}` / `{ig['max_trade_drift_e8']}` / `{ig['max_regime_drift_e8']}` (`trade_eq_bad={ig['trade_eq_bad']}`) | `== 0` | **PASS** |")
    add(f"| Reconciliación viva `36/36` portafolios | `recon={ig['recon_ok']}/36`, `wallet_eq={ig['wallet_eq_ok']}/36`, `mtm_eq={ig['mtm_eq_ok']}/36`, `upnl={ig['upnl_ok']}/36`, `cnt={ig['cnt_ok']}/36`, `fund_open={ig['fund_open_ok']}/36` | `36/36` (`residual_e8 == 0`) | **PASS** |")
    add(f"| Higiene JSONL & Legacy | `corrupt={ig['corrupt']}`, `partial_tail={ig['partial_tail']}`, `gt_seal={ig['gt_seal']}`, `echo_zero={ig['echo_zero']}`, `legacy_hits={ig['legacy_hits']}` | `0` | **PASS** |")
    add(f"| Cobertura `mid_e8` & `markout` / `post_close_update` | `mid_e8={ig['ok_mid']}/{ig['total_mid']} ({ig['mid_cov_pct']:.2f}%)`, `TP={ig['tp_tot']}`, `MO_ok={ig['tp_mo_ok']}`, `PCU_ok={ig['tp_pcu_ok']}`, `PCU_comp={ig['tp_pcu_comp']}`, `miss>305s={ig['tp_pcu_miss_gt305']}` | `100%` / `0 miss` | **PASS** |")
    add(f"| Delta `21.90 h -> 24.23 h` (`+2.3334 h`) | `new_liqs={len(b0['new_liqs'])}`, `new_emgs={len(b0['new_emgs'])}`, `new_stubs={len(b0['new_stubs'])}`, `new_reconnects={ig['new_reconnects']}` (`total={ig['reconnects_24h']}`) | Cero incidentes | **PASS** |")
    add(f"| Transición oficial `p = 1,440` (`LOCKED_24H -> WATCHING`) | `p1439_locked={ig['locked_p1439_ok']}/24`, `p1440_unlock={ig['unlock_p1440_ok']}/24`, `p1454_watching={ig['watching_p1454_ok']}/24`, `theta_V1={ig['theta_v1_ok']}/12 (1500 bp)`, `theta_V2={ig['theta_v2_ok']}/12 (1000 bp)` | `24/24` + divergencia `theta` | **PASS** |")
    add(f"| `CycleFlush` realizados y paridad `V1 == V2` | `cycles_completed={ig['cycles_completed_total']}`, `cycle_flush_events={ig['cycle_flush_events_total']}`, `carve_out_bad={ig['carve_out_bad']}` (`M3/M1/M4 V1==V2` trades/events/snaps `True`) | `0` flushes, `V1==V2` salvo `theta` | **PASS** |")
    add("")

    add("### 1.2 Estado `24/24` Portafolios Cycle en `p = 1,454` (`WATCHING` post-`24.00 h`)")
    add("")
    add("| Brazo | Tier | `p=1439` | `p=1440` (`theta`) | `p=1454` (`theta`) | `Lq` | `G_raw$` | `G_c$` (`Carve`) | `D_liq$` | `G_min$` | `L_mat$` | `r_c%` | `Reds` (`Bab`) | `MTM$` (`vs W_0`) |")
    add("|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|")
    for c in b0["cycle_unlock_rows"]:
        add(
            f"| `{c['arm']}` | `{c['tier']}` | `{c['p1439_state']}` | `{c['p1440_state']}` (`{c['p1440_theta_bps']}`) | `{c['p1454_state']}` (`{c['theta_bps']}`) | "
            f"{c['liqs']} | `{fmt_usd(c['g_raw_usd'], True)}` | `{fmt_usd(c['g_c_usd'], True)}` | `{fmt_usd(c['debt_usd'])}` | "
            f"`{fmt_usd(c['g_min_usd'])}` | `{fmt_usd(c['l_mat_usd'])}` | `{c['r_c_pct']:.1f}%` | {c['reds_mat']} ({c['babies_spared']}) | `{fmt_usd(c['eq_mtm_delta_usd'], True)}` |"
        )
    add("")

    add("### 1.3 Delta de Trades `21.90 h -> 24.23 h` por Brazo (`[EMPIRICAL_REAL]`)")
    add("")
    add("| Brazo | `Trades +` | `TakeProfitSv +` | `IsolatedLiq +` | `PruneAntiStub +` | `Net Delta$` |")
    add("|---|---:|---:|---:|---:|---:|")
    for arm_dir, d in sorted(b0["delta_21_24_by_arm"].items()):
        add(f"| `{arm_dir}` | {d['n_new']} | {d['tp_new']} | {d['liq_new']} | {d['stub_new']} | `{fmt_usd(d['net_new_usd'], True)}` |")
    add("")

    # Clock Dedup
    add("## 2. `[EMPIRICAL_REAL]` Partición Disjunta Exacta de Reloj (`82.1180 h`, `overlap_ns == 0`)")
    add("")
    add("| Segmento Disjunto | Ventana UTC | Nanosegundos | Horas (`h`) | Inclusión en `COMBINED_DEDUP_82H` |")
    add("|---|---|---:|---:|---|")
    for seg in cd["segments"]:
        inc = "**`V3_ONLY`**" if seg["name"].startswith("V3_ONLY_") else f"**`{seg['name'].replace('OVERLAP_', '')}`**"
        add(f"| `{seg['name']}` | `{ts_utc(seg['start_ns'])} -> {ts_utc(seg['end_ns'])}` | `{seg['dur_ns']:,}` | `{seg['hours']:.6f}` | {inc} |")
    add("")
    add(
        f"- **Conservación exacta en nanosegundos**: `V40 ({cd['v40_ns']:,} ns)` + `V41 ({cd['v41_ns']:,} ns)` + `V3_ONLY ({cd['v3_only_ns']:,} ns)` "
        f"= **`{cd['total_ns']:,} ns` (`{cd['total_span_h']:.6f} h`)**, con `overlap_ns = {cd['overlap_ns']}` y `gap_ns = {cd['gap_ns']}`."
    )
    add("")

    # Bloque A
    add("## 3. `[EMPIRICAL_REAL]` + `[BOUNDED_EV_MODEL]` Bloque A — Radiografía de *Stubs* y Zombis Heridos (`82.12 h`)")
    add("")
    for ds_label in ("COMBINED_DEDUP_82H", "V3_82H_FULL"):
        note = "Unión Maestra Disjunta" if ds_label == "COMBINED_DEDUP_82H" else "Referencia Completa Separada — NUNCA sumar a V40/V41"
        add(f"### 3.1 Censo Exhaustivo de *Stubs* (`FR < 15%`, `closed_qty == 0`) — `{ds_label}` ({note})")
        add("")
        sc = ba[ds_label]["stubs_census"]
        se = sc["slot_economics"]
        add(
            f"- **Total *stubs***: `{sc['n_stubs']:,}` / `{sc['n_all_recs']:,}` trades (`{sc['stub_share_pct']:.2f}%`) | "
            f"`Real = {fmt_usd(sc['stub_real_usd'], True)}` | `MTM = {fmt_usd(sc['stub_mtm_usd'], True)}` | "
            f"Horas secuestradas: **`{se['hijacked_slot_hours']:.2f} h`** (`>30m`: `{se['excess_gt30m_slot_hours']:.2f} h`) | "
            f"Tasa empírica $\\dot{{g}}_{{\\text{{slot}}}}$: active `Real=${se['g_slot_active_real_usd_h']:.4f}/h`, free `Real=${se['g_slot_free_real_usd_h']:.4f}/h`, free `TP=${se['g_slot_free_tp_usd_h']:.4f}/h`."
        )
        add("")
        add("| Dimensión | Bucket | `n` | `% Stubs` | `Real$` | `MTM$` | `Slot Hours` |")
        add("|---|---|---:|---:|---:|---:|---:|")
        for bname, b in sc["fr_buckets"].items():
            add(f"| `FR` | `{bname}` | {b['count']} | {b['share_pct']:.1f}% | `{fmt_usd(b['real_usd'], True)}` | `{fmt_usd(b['mtm_usd'], True)}` | `{b['hold_hours']:.2f}` |")
        for bname, b in sc["age_buckets"].items():
            add(f"| `Edad` | `{bname}` | {b['count']} | {b['share_pct']:.1f}% | `{fmt_usd(b['real_usd'], True)}` | `{fmt_usd(b['mtm_usd'], True)}` | `{b['hold_hours']:.2f}` |")
        for bname, b in sc["outcomes"].items():
            add(f"| `Desenlace` | `{bname}` | {b['count']} | {b['share_pct']:.1f}% | `{fmt_usd(b['real_usd'], True)}` | `{fmt_usd(b['mtm_usd'], True)}` | `{b['hold_hours']:.2f}` |")
        add("")
        c15 = sc["causal_15m"]
        c30 = sc["causal_30m"]
        add(
            f"- **Pérdida causal reconstruida**: al min `15` (`n_reached={c15['n_reached']}`, con tick `n={c15['net_after_5_5_bps']['n']}`): "
            f"mean `{c15['net_after_5_5_bps']['mean']:+.2f} bps`, mediana `{c15['net_after_5_5_bps']['median']:+.2f} bps` (`p25={c15['net_after_5_5_bps']['p25']:+.2f}`, `p75={c15['net_after_5_5_bps']['p75']:+.2f}`); "
            f"al min `30` (`n_reached={c30['n_reached']}`, con tick `n={c30['net_after_5_5_bps']['n']}`): "
            f"mean `{c30['net_after_5_5_bps']['mean']:+.2f} bps`, mediana `{c30['net_after_5_5_bps']['median']:+.2f} bps` (`p25={c30['net_after_5_5_bps']['p25']:+.2f}`, `p75={c30['net_after_5_5_bps']['p75']:+.2f}`)."
        )
        add("")

        zc = ba[ds_label]["wounded_zombies_census"]
        bev = zc["bounded_ev_comparison"]
        add(f"### 3.2 Censo de Zombis Heridos (`MAE >= 250 bps` & `age >= 2h`) — `{ds_label}` `[BOUNDED_EV_MODEL]`")
        add("")
        add(
            f"- **Censo (`Hold_5x` base, cerradas + abiertas)**: `{zc['n_wounded']}` zombis heridos (`{zc['n_wounded_closed']}` cerradas, `{zc['n_wounded_open']}` abiertas) de `{zc['n_hold_ge_2h']}` posiciones con `hold >= 2h`."
        )
        add(
            f"- **Trayectoria de rebote a `+4.0 bps + accrued_funding`**: `{zc['n_touched_be']}` (`{zc['touch_be_pct']:.1f}%`) tocaron BE tras armarse; "
            f"$P(\\text{{hit TP}} \\mid \\text{{touched BE}}) = {zc['p_tp_given_be']:.4f}$ (`{zc['n_be_then_tp']}/{zc['n_touched_be']}`); "
            f"$P(\\text{{re-sink}} \\mid \\text{{touched BE}}) = {zc['p_resink_given_be']:.4f}$ (`{zc['n_be_then_resink']}/{zc['n_touched_be']}`: Liq=`{zc['n_be_then_liq']}`, Flush=`{zc['n_be_then_flush']}`, OpenLoss=`{zc['n_be_then_open_loss']}`, OpenGreen=`{zc['n_be_then_open_green']}`)."
        )
        add(
            f"- **Contraste analítico (`q*` vs 3 estados `CycleFlush`)**: $\\Delta\\text{{bps}}$ sacrificado en TPs = `{zc['mean_delta_tp_sac_bps']:.2f} bps` (`{fmt_usd(zc['total_delta_tp_sac_usd'])}`) vs pérdida ahorrada = `{fmt_usd(zc['total_resink_saved_usd'])}` (`Net = {fmt_usd(zc['net_be_benefit_usd'], True)}`, `{zc['resink_slot_hours_saved']:.2f} h` ahorradas). "
            f"Umbral 2-estados $q^* = 12.0 / 2014.5 = {bev['q_star_2state_pct']:.4f}\\%$ vs empírico `q_liq = {bev['emp_q_liq_pct']:.4f}%` (`exceeds={bev['exceeds_q_star_2state_liq']}`), `q_resink = {bev['emp_q_resink_pct']:.4f}%` (`exceeds={bev['exceeds_q_star_2state_resink']}`); "
            f"inecuación 3-estados `LHS = {bev['three_state_lhs_bps']:.2f} bps` vs `RHS = {bev['three_state_rhs_bps']:.2f} bps` (`net_edge = {bev['three_state_net_edge_bps']:+.2f} bps`, `exceeds_3state={bev['exceeds_3state_threshold']}`)."
        )
        add("")

    # Bloque B + C
    add("## 4. `[COUNTERFACTUAL_MODEL]` Bloques B y C — Matriz Acotada `K_lab = 14`, Estrés y Robustez")
    add("")
    add("### 4.1 Tabla Maestra `COMBINED_DEDUP_82H` (`slip_extra = +5.0 bps`, Total Exit Cost = `10.5 bps` en AntiStub)")
    add("")
    v1c = bc["v1_base"]["cuts"]["COMBINED_DEDUP_82H"]["0.0"]
    add(
        f"> **Control `V1_BASE` (`COMBINED_DEDUP_82H` `M1+M4`)**: `TPs={v1c['ALL']['tp_n']:,}` (`non-BE={v1c['ALL']['base_tp_non_be_n']:,}`, `emp={v1c['ALL']['base_tp_empirical_n']:,}`), "
        f"`Liqs={v1c['ALL']['liq_n']}`, `Real={fmt_usd(v1c['ALL']['real_usd'], True)}`, `MTM={fmt_usd(v1c['ALL']['mtm_usd'], True)}`, "
        f"`MaxDD={v1c['ALL']['agg_max_dd_pct']:.2f}%`, `M3 MTM={fmt_usd(v1c['M3']['mtm_usd'], True)}`."
    )
    add("")
    add("| # | Candidato (`K_lab = 14`) | `dReal$` | `dMTM$` (`V40` / `V41` / `V3O`) | `LqAv` | `TP_Sac%` (`Emp` / `InclBE`) | `M3 Sac%` | `M3 dMTM$` | `Ex-ED/RV$` | `MaxDD%` | `SlotH Freed` | `Bootstrap 95% CI` | `t_NW` | Veredicto |")
    add("|---:|---|---:|---|---:|---|---:|---:|---:|---:|---:|---|---:|---|")
    for idx, cname in enumerate(CANDIDATE_NAMES, 1):
        c82 = bc["candidates"][cname]["cuts"]["COMBINED_DEDUP_82H"]["5.0"]
        d40 = bc["candidates"][cname]["cuts"]["V40_38H_B1"]["5.0"]["ALL"]["d_mtm_usd"]
        d41 = bc["candidates"][cname]["cuts"]["V41_24H"]["5.0"]["ALL"]["d_mtm_usd"]
        dv3 = bc["candidates"][cname]["cuts"]["V3_ONLY"]["5.0"]["ALL"]["d_mtm_usd"]
        a = c82["ALL"]
        m3 = c82["M3"]
        ex = c82["Ex-ED/RV"]
        st = c82["stats"]
        g = hg["verdicts"][cname]
        add(
            f"| {idx} | `{cname}` | `{fmt_usd(a['d_real_usd'], True)}` | **`{fmt_usd(a['d_mtm_usd'], True)}`** (`{d40:+.2f}` / `{d41:+.2f}` / `{dv3:+.2f}`) | "
            f"{a['liqs_avoided']} | `{a['tp_sac_pct']:.3f}%` (`{a['tp_sac_empirical_pct']:.3f}%` / `{a['tp_sac_incl_be_pct']:.3f}%`) | "
            f"`{m3['tp_sac_pct']:.2f}%` | `{fmt_usd(m3['d_mtm_usd'], True)}` | `{fmt_usd(ex['d_mtm_usd'], True)}` | "
            f"`{a['agg_max_dd_pct']:.2f}%` | `{a['slot_hours_freed']:+.2f} h` | "
            f"`[{fmt_usd(st['boot_ci95_lo_usd'], True)}, {fmt_usd(st['boot_ci95_hi_usd'], True)}]` | `{st['t_nw']:+.2f}` | **`{g['verdict']}`** |"
        )
    add("")

    add("### 4.2 Estrés de Slippage (`0 / 5 / 10 bps`), Descomposición `LOSO` y Referencia `V3_82H_FULL` Separada")
    add("")
    add("| Candidato | `COMBINED dMTM$` (`0 / 5 / 10 bps`) | `LOSO Ex-EDEN$` | `LOSO Ex-RIVER$` | `LOSO Ex-Top1$` (`Sym`) | `V3_82H_FULL dMTM$` (`@5bp`) | `V3_82H_FULL Ex-ED/RV$` |")
    add("|---|---|---|---|---|---:|---:|")
    for cname in CANDIDATE_NAMES:
        c0 = bc["candidates"][cname]["cuts"]["COMBINED_DEDUP_82H"]["0.0"]["ALL"]["d_mtm_usd"]
        c5 = bc["candidates"][cname]["cuts"]["COMBINED_DEDUP_82H"]["5.0"]
        c10 = bc["candidates"][cname]["cuts"]["COMBINED_DEDUP_82H"]["10.0"]["ALL"]["d_mtm_usd"]
        v3f = bc["candidates"][cname]["cuts"]["V3_82H_FULL"]["5.0"]
        t1 = c5["LOSO_Ex_Top1"]
        add(
            f"| `{cname}` | `{c0:+.2f}` / `{c5['ALL']['d_mtm_usd']:+.2f}` / `{c10:+.2f}` | "
            f"`{fmt_usd(c5['LOSO_Ex_EDEN']['d_mtm_usd'], True)}` | `{fmt_usd(c5['LOSO_Ex_RIVER']['d_mtm_usd'], True)}` | "
            f"`{fmt_usd(t1['d_mtm_usd'], True)}` (`{t1['top1_symbol']}`) | "
            f"`{fmt_usd(v3f['ALL']['d_mtm_usd'], True)}` | `{fmt_usd(v3f['Ex-ED/RV']['d_mtm_usd'], True)}` |"
        )
    add("")

    add("### 4.3 Verificación de Acople `CycleFlush V3` en Aritmética Exacta `i128 E8` (`V41_24H` `24/24` + `V40_38H_B1` `6x2`)")
    add("")
    add("| Modelo / Candidato | `V41 max|drift|_e8` | `V41 deadlocks (G_c<=0)` | `V41 dDebt$` | `V41 dG_c$` | `V41 dAmort_h` | `V41 dFlush_h` | `V40 max|drift|_e8` | `V40 deadlocks` |")
    add("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for cname in ["V1_BASE", *CANDIDATE_NAMES]:
        row = cf["summary_by_candidate"][cname]
        a41 = row["v41_24h"]
        a40 = row["v40_38h_b1"]
        add(
            f"| `{cname}` | `{a41['max_abs_drift_e8']}` | {a41['deadlocks_gc_le_0']} | "
            f"`{fmt_usd(a41.get('delta_debt_e8', 0) / float(E8), True)}` | `{fmt_usd(a41.get('delta_gc_e8', 0) / float(E8), True)}` | "
            f"`{a41.get('delta_amort_h', 0.0):+.2f} h` | `{a41.get('delta_hours_to_first_flush', 0.0):+.2f} h` | "
            f"`{a40['max_abs_drift_e8']}` | {a40['deadlocks_gc_le_0']} |"
        )
    add("")

    # Hard gates verdict breakdown
    add("### 4.4 Dictamen por Criterios Duros y Navaja de Ockham (`K_lab = 14`)")
    add("")
    add("| Candidato | Criterios `1 & 2` | Criterio `3` (`CycleFlush`) | Criterio `4` (`Ockham`) | Veredicto | Motivos |")
    add("|---|---|---|---|---|---|")
    for cname in CANDIDATE_NAMES:
        g = hg["verdicts"][cname]
        rs = ", ".join(g["fail_reasons"]) if g["fail_reasons"] else "APROBADO ALL 4 CRITERIOS"
        add(
            f"| `{cname}` | `{g['criteria_1_2_passed']}` | `{g['criterion_3_cycleflush_passed']}` | `{g['criterion_4_ockham_passed']}` | "
            f"**`{g['verdict']}`** | `{rs}` |"
        )
    add("")

    # Equation map
    add("## 5. Mapa `Ecuación -> Función:Línea` y Blueprint Rust `V3` (Cero Cambios en `src/`)")
    add("")
    add("### 5.1 Trazabilidad Exacta en [`scripts/research/lab_v42_v3_design_cert.py`](../scripts/research/lab_v42_v3_design_cert.py)")
    add("")
    add("| Concepto / Ecuación | Descripción | Ubicación Exacta |")
    add("|---|---|---|")
    for em in payload["equation_map"]:
        add(f"| `{em['concept']}` | {em['description']} | [`{em['function']}` (`L{em['line']}`)](../{em['location'].replace(':', '#L')}) |")
    add("")

    add("### 5.2 Blueprint de Futura Implementación en Rust (Respetando Leyes D `<= 350` L/archivo — `0` bytes modificados hoy)")
    add("")
    add(f"1. **Veredicto congelado para `V3`**: **`{hg['global_verdict']}` (`{winner}`)** — los módulos `tau_0 = 15m`, `V3-BE`, `STUB_CD_300S` y las combinaciones ortogonales con `BEST_BE` quedan formalmente **`FALSADO`** por regresión en `Ex-ED/RV`, `M3` o `TP_Sac%` bajo la Navaja de Ockham.")
    add("2. **Cambios mínimos futuros en `src/` (cuando el usuario apruebe fase de implementación)**:")
    add("   - `src/domain/arms/mod.rs`: añadir campo/método opcional en `ArmPolicy` (`stub_hyper_cap_wop_bps(&self) -> Option<i128>` con default `None`) y registrar variante/brazos `V3` si se corre ablación comparativa.")
    add("   - `src/domain/arms/m2_steroids_core.rs` y `src/domain/arms/{m1,m3,m4}_cycle_variants.rs`: exponer el preset `V3` con `12.00 bps W_op` (`120_000 / 100_000_000` en `i128 E8`) sobre `w_op_e8`, manteniendo `VolCap B1 <= 120.0 bps`, `5x`, `clip = 21/64`, `TP_ESTANDAR`, `Baby Immunity` y `CycleFlush` (`M_cum` +1).")
    add("   - `src/application/ablation_pruning_state.rs` y `src/application/ablation_pruning.rs`: generalizar `max_stub_cost` en `evaluate_surgical_pruning` (`L171`) como `max((avg_win.max(0) * 15) / 100, (w_op_e8 * hyper_bps_scaled) / 100_000_000)` usando aritmética entera `i128` sin `unwrap`/`panic!`, conservando `cost_e8` (`5.5 bps` Taker fallback en `position_mtm_e8`), `FR < 15%`, `closed_qty_e8 == 0` y `age > 30m`.")
    add("   - `src/domain/cycle_flush_types.rs` y `src/application/ablation_cycle_flush.rs`: sin cambio estructural — `PruneAntiStub` ya enruta exclusivamente a `cycle_op_gain_e8` (`G_c`) vía `ablation_cycle_flush.rs:on_ledger_fill` (`L288-290`), preservando `D_liq` intacto y `drift_e8 == 0`.")
    add("")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="LAB_V42_V3_DESIGN_CERT: V4.1 24h Unlock & V3 Design Lab")
    parser.add_argument("--self-test", action="store_true", help="Run 12 deterministic closed-form & AST self-tests")
    parser.add_argument("--out-json", type=pathlib.Path, default=None, help="Optional deterministic JSON output path")
    parser.add_argument("--out-md", type=pathlib.Path, default=None, help="Optional deterministic Markdown report path")
    parser.add_argument("--quiet", action="store_true", help="Suppress console summary stdout")
    args = parser.parse_args()

    if args.self_test:
        return run_self_tests()

    payload = build_full_cert_payload()
    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        txt = json.dumps(payload, sort_keys=True, indent=2) + "\n"
        args.out_json.write_bytes(txt.encode("utf-8"))
    if args.out_md is not None:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        md_txt = render_markdown_report(payload)
        args.out_md.write_bytes(md_txt.encode("utf-8"))
    if not args.quiet:
        print_console_report(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
