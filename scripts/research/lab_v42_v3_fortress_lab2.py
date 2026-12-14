#!/usr/bin/env python3
"""LAB_V42_V3_FORTRESS_LAB2 — Phase 2B Fortress-Serial Lab 2 (Offline / Read-Only).

Pure Python 3 standard library, 100% offline/read-only on production and data_local/,
exact i128-equivalent E8 integer monetary arithmetic (drift_e8 == 0), mandatory
_scale_record_e8 Compounded IsolatedLiquidation fix, zero network imports/calls,
zero symbol literals in any rule/shield/census/loader/sim function, strict causal
ts_obs < signal_ts_ns, M3 frozen with UnitPrune = OFF (SCAR-LOCK), K_lab2 = 14
(M_cum = 368 -> 382), deterministic SHA-256 outputs, UTF-8 no-BOM, LF-only.
"""

from __future__ import annotations

import argparse
import ast
import bisect
from collections import Counter, defaultdict, deque
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from fractions import Fraction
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
# 1. Exact i128 E8 Constants, Vault Specs & Multiple-Testing Budget (K_lab2 = 14)
# =============================================================================

E8 = 100_000_000
I128_MAX = (1 << 127) - 1
PPM_SCALE = 1_000_000

NS_PER_SEC = 1_000_000_000
NS_PER_MIN = 60 * NS_PER_SEC
NS_PER_HOUR = 3_600 * NS_PER_SEC
LOCKED_24H_NS = 24 * NS_PER_HOUR

CLIP_NUM = 21
CLIP_DEN = 64
CLIP_RATIO = CLIP_NUM / float(CLIP_DEN)
LEVERAGE_X = 5

FEE_BPS_SCALE = 10_000
FEE_DENOM = 100_000_000
MAKER_FEE_BPS_SCALED = 20_000
TAKER_FEE_BPS_SCALED = 55_000

MAKER_FEE_IN_BPS = 2.0
MAKER_FEE_OUT_BPS = 2.0
TAKER_FEE_LEG_BPS = 5.5

STUB_FR_MAX = 0.15
STUB_FILL_RATIO_MAX = 0.15
STUB_MIN_AGE_NS = 30 * NS_PER_MIN
STUB_T15_AGE_NS = 15 * NS_PER_MIN

VOLCAP_B1_BPS = 120.0
BREAKEVEN_MIN_AGE_NS = 8 * NS_PER_HOUR
BREAKEVEN_MIN_MAE_BPS = 120.0
BREAKEVEN_TP_BPS = 4.0
LIQUIDATION_ADVERSE_BPS = -1944.5

THETA_CAP_BPS = 3_500
THETA_V1_PLATEAU_BPS = 1_500
THETA_V2_START_BPS = 1_000
G_MIN_BPS = 100
BABY_IMMUNITY_MAX_AGE_NS = 30 * NS_PER_MIN
BABY_IMMUNITY_MIN_UPNL_BPS = -250.0

M_CUM_PREV = 368
K_LAB_2 = 14
M_CUM_LAB2 = M_CUM_PREV + K_LAB_2  # 382
BOOT_SEED = 20261214
BOOT_REPS = 2000
MIN_SAMPLE_NW = 5
MAX_TOTAL_SLOTS = 10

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

# Post-hoc attribution / LOSO reporting labels ONLY.
# NEVER referenced inside any rule, shield, census, loader, or simulation function.
DIAG_LOSO_SYMS = ("EDENUSDT", "RIVERUSDT")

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

_V3_BASE_SPEC: dict[str, Any] = {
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
}

_V41_BASE_SPEC: dict[str, Any] = {
    "native_b1": True,
    "arms": tuple(d for _, d in ALL_9_ARMS),
    "main_arms": ("M1_CycleV1", "M4_CycleV1"),
    "m3_arms": ("M3_CycleV1",),
    "all_tick_arms": tuple(d for _, d in ALL_9_ARMS),
    "arm_enum_to_dir": dict(ENUM_TO_DIR),
    "tiers": TIERS_ORDER_V41,
    "w0_e8": dict(TIER_W0_E8_V41),
}

VAULT_SPECS: dict[str, dict[str, Any]] = {
    "V3_88H": {
        "rel_root": pathlib.Path("data_local/audit_v3_88h/vault_168h"),
        **_V3_BASE_SPEC,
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
    "V41_30H": {
        "rel_root": pathlib.Path("data_local/audit_v41_30h/vault_v4_168h"),
        **_V41_BASE_SPEC,
    },
}


# =============================================================================
# 2. Exact E8 & Statistical Primitives
# =============================================================================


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


def position_mtm_e8(side: str, entry_px_e8: int, mark_px_e8: int, qty_e8: int) -> int:
    """Unrealized MTM uPnL in E8 (gross - 5.5 bps taker exit fee)."""
    sgn = 1 if side == "Long" else -1
    g = gross_e8(sgn, entry_px_e8, mark_px_e8, qty_e8)
    return g - taker_fee_e8(notional_e8(mark_px_e8, qty_e8))


def passes_volcap_b1(sigma_60s_bps: float, max_sigma_bps: float = VOLCAP_B1_BPS) -> bool:
    """B1 volatility cap gate: finite sigma_60s_bps <= 120.0."""
    return math.isfinite(sigma_60s_bps) and sigma_60s_bps <= max_sigma_bps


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
    """Minimum favorable Maker target price in E8 guaranteeing net_e8 >= 0."""
    epx = int(entry_px_e8)
    q = int(qty_e8)
    sgn = 1 if int(side_sign) > 0 else -1
    if epx <= 0 or q <= 0:
        return max(1, epx)

    r = int(round(float(epx) * (1.0 + float(sgn) * float(tp_bps) / 10_000.0)))
    sh = funding_tp_shift_e8(accrued_funding_e8, q)
    px = ((r + sh) if sgn > 0 else max(1, r - sh)) if sh > 0 else max(1, r)

    def _net(cand_px: int) -> int:
        g = gross_e8(sgn, epx, cand_px, q)
        f_out = leg_fee_e8(notional_e8(cand_px, q), MAKER_FEE_BPS_SCALED)
        return g - int(fee_in_e8) - f_out - int(accrued_funding_e8)

    if _net(px) >= 0:
        return px

    for _ in range(128):
        if sgn < 0 and px <= 1:
            return 1
        px += sgn
        if _net(px) >= 0:
            return px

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

    lo, hi = hi_px, lo_px
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if _net(mid) >= 0:
            lo = mid
        else:
            hi = mid
    return lo if _net(lo) >= 0 else hi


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
    if val is None or isinstance(val, bool):
        return 0
    if isinstance(val, int):
        return val
    return int(round(float(val) * float(E8)))


def _fund_cost_e8(side_sign: int, qty_e8: int, rate: float, mark_px_e8: int, fallback_px_e8: int) -> int:
    px = mark_px_e8 if mark_px_e8 > 0 else fallback_px_e8
    if px <= 0 or qty_e8 <= 0 or rate == 0.0:
        return 0
    not_e8 = notional_e8(px, qty_e8)
    raw = float(side_sign) * float(not_e8) * float(rate)
    return int(round(raw)) if math.isfinite(raw) else 0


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


def fmt_usd(v: float, signed: bool = False) -> str:
    if abs(v) < 0.005:
        v = 0.0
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


def block_bootstrap_ci(
    deltas_by_block: list[tuple[Any, float]],
    seed: int = BOOT_SEED,
    reps: int = BOOT_REPS,
) -> tuple[float, float, float]:
    """Deterministic block bootstrap over sorted (symbol, hour_bucket) blocks."""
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


def median_exact(vals: list[float]) -> float:
    n = len(vals)
    if n == 0:
        return 0.0
    s = sorted(vals)
    m = n // 2
    if n % 2 == 1:
        return float(s[m])
    return 0.5 * (float(s[m - 1]) + float(s[m]))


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


# =============================================================================
# 3. Sealed Loaders, Anti-VWAP Ticks, Causal Pulses & 5-Segment Clock Dedup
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


def build_causal_pulse_series(
    pulses_by_sym: dict[str, list[tuple[int, int, float, float, float, int]]],
    px_ticks: dict[str, list[tuple[int, float | int]]],
    ticks_are_e8: bool = False,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[int]]]:
    """Build strictly causal 1m pulse series (sig1h/2h/4h medians + mid/ret_30m/vr_30m)."""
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
        sig1h = SlidingWindowSorter(60)
        sig2h = SlidingWindowSorter(120)
        sig4h = SlidingWindowSorter(240)
        out: list[dict[str, Any]] = []
        for p_seq, ts_ns, sig60, sp_byb, sp_bin, mid_e8 in pulses:
            sig1h.push(float(sig60))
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
                    "sig1h_med": sig1h.median(),
                    "sig1h_n": sig1h.count(),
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
        "sig1h_med": 0.0,
        "sig1h_n": 0,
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
    """Load causally-sealed vault snapshot for V41_30H, V40_38H, V3_88H."""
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

    series, ts_keys = build_causal_pulse_series(pulses_by_sym, own_ticks_e8, ticks_are_e8=True)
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
    """Classify timestamp into the 5 strictly disjoint segments partitioning [v3_s, end_all]."""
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
    v41: dict[str, Any],
) -> dict[str, Any]:
    """Partition [v3_s, max(v3_e, v41_e)] into 5 disjoint segments and stitch ticks/bars/pulses/funding."""
    v3_s, v3_e = int(v3["run_start_ns"]), int(v3["seal_ts"])
    v40_s, v40_e = int(v40["run_start_ns"]), int(v40["seal_ts"])
    v41_s, v41_e = int(v41["run_start_ns"]), int(v41["seal_ts"])
    end_all = max(v3_e, v41_e)

    assert v3_s <= v40_s <= v40_e < v41_s <= v41_e <= end_all, (
        f"Unexpected clock bounds: v3=({v3_s},{v3_e}), v40=({v40_s},{v40_e}), v41=({v41_s},{v41_e})"
    )

    segments = [
        ("V3_ONLY_PRE", v3_s, v40_s, v40_s - v3_s, (v40_s - v3_s) / float(NS_PER_HOUR)),
        ("OVERLAP_V40", v40_s, v40_e, v40_e - v40_s, (v40_e - v40_s) / float(NS_PER_HOUR)),
        ("V3_ONLY_GAP", v40_e, v41_s, v41_s - v40_e, (v41_s - v40_e) / float(NS_PER_HOUR)),
        ("OVERLAP_V41", v41_s, v41_e, v41_e - v41_s, (v41_e - v41_s) / float(NS_PER_HOUR)),
        ("V3_ONLY_POST", v41_e, end_all, end_all - v41_e, (end_all - v41_e) / float(NS_PER_HOUR)),
    ]
    overlap_ns = sum(max(0, segments[i][2] - segments[i + 1][1]) for i in range(4))
    gap_ns = sum(max(0, segments[i + 1][1] - segments[i][2]) for i in range(4))
    v40_ns = v40_e - v40_s
    v41_ns = v41_e - v41_s
    v3_only_ns = (v40_s - v3_s) + (v41_s - v40_e) + (end_all - v41_e)
    total_ns = end_all - v3_s

    assert overlap_ns == 0, f"Segment overlap_ns={overlap_ns}"
    assert gap_ns == 0, f"Segment gap_ns={gap_ns}"
    assert v40_ns + v41_ns + v3_only_ns == total_ns, "Segment duration conservation violated"

    merged_ticks_e8: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for v in (v3, v40, v41):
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
    ref_v41 = sorted(v41["pulses_by_sym"])[0]
    v3_pts = [(p[1], p[0]) for p in v3["pulses_by_sym"][ref_v3]]
    v41_tail_pts = [(p[1], 100_000 + p[0]) for p in v41["pulses_by_sym"][ref_v41] if p[1] > v3_e]
    master_pts = v3_pts + v41_tail_pts
    master_ts_list = [x[0] for x in master_pts]

    master_pulses: dict[str, list[tuple[int, int, float, float, float, int]]] = {}
    all_syms = sorted(set(v3["pulses_by_sym"]) | set(v41["pulses_by_sym"]) | set(ticks_e8_by_sym))
    for sym in all_syms:
        p_rows: list[tuple[int, int, float, float, float, int]] = []
        v3p = v3["pulses_by_sym"].get(sym, [])
        v41p = v41["pulses_by_sym"].get(sym, [])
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
    for v in (v3, v40, v41):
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
        "end_all": end_all,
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


def _extract_ticks_e8(mkt: dict[str, Any]) -> tuple[dict[str, list[tuple[int, int]]], dict[str, list[int]]]:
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
    if "fund_e8_by_sym" in mkt:
        raw_e8 = mkt["fund_e8_by_sym"]
        ts_map = mkt.get("fund_ts_by_sym") or {s: [int(x[0]) for x in v] for s, v in raw_e8.items()}
        return raw_e8, ts_map
    raw = mkt.get("fund_by_sym", {})
    out: dict[str, list[tuple[int, float, int]]] = {}
    ts_out: dict[str, list[int]] = {}
    for sym, flist in raw.items():
        rows = [(int(ts), float(rate), _to_px_e8(mpx)) for ts, rate, mpx in flist]
        rows.sort(key=lambda x: x[0])
        out[sym] = rows
        ts_out[sym] = [x[0] for x in rows]
    return out, ts_out


def _make_win_index(recs: list[dict[str, Any]]) -> dict[tuple[str, str], tuple[list[int], list[int]]]:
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
    if win_index is not None:
        entry = win_index.get((arm, tier))
        if entry is not None:
            ts_list, pref = entry
            cnt = bisect.bisect_left(ts_list, eval_ts_ns)
            if cnt > 0:
                return pref[cnt] // cnt
    return (eff_clip_e8(w_op_e8) * 8) // 10_000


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


def build_liq_event_map(vault: dict[str, Any], arm_dir: str) -> dict[tuple[int, str], dict[str, Any]]:
    out: dict[tuple[int, str], dict[str, Any]] = {}
    for e in vault["arms_events_by_type"][arm_dir].get("liquidation", []):
        out[(int(e["trade_id"]), str(e["tier"]))] = e
    return out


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


def replay_v3_hold5x_trade(
    pos: dict[str, Any],
    ticks_sym: list[tuple[int, int]],
    ticks_ts_sym: list[int],
    fund_sym: list[tuple[int, float, int]],
    fund_ts_sym: list[int],
    seal_ts: int,
    bars_sym: list[tuple[int, Any, Any, Any, int]] | None = None,
) -> dict[str, Any]:
    """Causal Hold_5x continuation strictly after V3 PruneEmergency close_ts_ns."""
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

    pts: list[tuple[int, int, int, int]] = []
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
            tgt_px = ((r_tp + sh) if sgn > 0 else max(1, r_tp - sh)) if sh > 0 else max(1, r_tp)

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


def prepare_normalized_records(
    vault: dict[str, Any],
    arms: tuple[str, ...] | None = None,
    sig_b1_only: bool = False,
    mkt: dict[str, Any] | None = None,
    hold_5x_synthesize_emg: bool = False,
    v3_only_bounds: tuple[int, ...] | dict[str, int] | None = None,
    clock_bounds: tuple[int, ...] | dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    """Build normalized trade + open records with exact E8 integers and trade_id traceability."""
    spec = vault["spec"]
    seal_ts = int(vault["seal_ts"])
    target_arms = tuple(arms) if arms is not None else tuple(spec["main_arms"])
    rev_enum = {v: k for k, v in spec["arm_enum_to_dir"].items()}
    target_enums = {rev_enum[a] for a in target_arms}
    bounds_for_tag = v3_only_bounds if v3_only_bounds is not None else clock_bounds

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
                "trade_id": tid,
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
                    "trade_id": None,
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

    if hold_5x_synthesize_emg and mkt is not None:
        recs = replay_v3_hold5x(recs, mkt, seal_ts)

    recs.sort(key=lambda r: (r["signal_ts_ns"], r["arm"], r["tier"], r["uid"]))
    return recs


def _rec_key(r: dict[str, Any]) -> tuple[str, str]:
    return (str(r.get("_cut_key") or r.get("clock_segment") or ""), str(r["uid"]))


# =============================================================================
# 4. Causal Shields (A2.4 release_bps in {40,45,55,60}) & V3_HYPER_1200 AntiStub
# =============================================================================


SHIELD_RELEASE_MAP: dict[str, float] = {
    "A2.4_40": 40.0,
    "A2.4": 40.0,
    "A2.4_45": 45.0,
    "A2.4_55": 55.0,
    "A2.4_60": 60.0,
}


def compute_shield_flags(plist: list[dict[str, Any]], release_bps: float = 40.0) -> list[int]:
    """Compute causal hysteresis suspension FSM state vector over 1m pulse series.

    Entry trigger: idx + 1 >= 120 and sig4h_med >= 72.0.
    Release trigger: sig2h_med <= float(release_bps) (40.0 base; 45/55/60 sensitivity).
    """
    rel = float(release_bps)
    st = 0
    flags: list[int] = []
    for idx, p in enumerate(plist):
        sig4h = float(p.get("sig4h_med", 0.0))
        sig2h = float(p.get("sig2h_med", 0.0))
        if st == 0:
            if (idx + 1) >= 120 and sig4h >= 72.0:
                st = 1
        else:
            if sig2h <= rel:
                st = 0
        flags.append(st)
    return flags


def build_a24_shield_blocks(
    series: dict[str, list[dict[str, Any]]],
    ts_keys: dict[str, list[int]],
    recs: list[dict[str, Any]],
    release_bps: float = 40.0,
) -> set[str]:
    """Causal A2.4 hysteresis shield (enter sig4h_med >= 72 @ warm>=120, release sig2h_med <= release_bps)."""
    susp_state = {sym: compute_shield_flags(plist, release_bps=release_bps) for sym, plist in series.items()}
    blocked: set[str] = set()
    for r in recs:
        sym = str(r["symbol"])
        if sym not in series:
            continue
        eval_ts = int(r["signal_ts_ns"])
        idx, _ = lookup_prior(series[sym], ts_keys[sym], eval_ts)
        if idx >= 0 and susp_state[sym][idx] == 1:
            blocked.add(str(r["uid"]))
    return blocked


def build_a24_shield_telemetry(
    series: dict[str, list[dict[str, Any]]],
    ts_keys: dict[str, list[int]],
    recs: list[dict[str, Any]],
    release_bps: float = 40.0,
) -> dict[str, dict[str, Any]]:
    """Return prior causal shield metrics at signal_ts_ns for each blocked record."""
    susp_state = {sym: compute_shield_flags(plist, release_bps=release_bps) for sym, plist in series.items()}
    out: dict[str, dict[str, Any]] = {}
    for r in recs:
        sym = str(r["symbol"])
        if sym not in series:
            continue
        eval_ts = int(r["signal_ts_ns"])
        idx, pr = lookup_prior(series[sym], ts_keys[sym], eval_ts)
        if idx >= 0 and susp_state[sym][idx] == 1:
            out[str(r["uid"])] = {
                "obs_ts_ns": int(pr["ts_ns"]),
                "sig4h_med": float(pr["sig4h_med"]),
                "sig2h_med": float(pr["sig2h_med"]),
                "release_bps": float(release_bps),
            }
    return out


def antistub_cap_e8(
    rule_name: str,
    n_fill_e8: int,
    w_op_e8: int,
    aw_floor_e8: int,
) -> int:
    if rule_name == "V3_UNCOND":
        return 1 << 120
    if rule_name in ("V3_CORE_350", "V3_CORE_350_T15"):
        return max(aw_floor_e8, (350 * n_fill_e8) // 10_000)
    if rule_name in ("V3_HYPER_1723", "V3_HYPER_1723_T15"):
        return max(aw_floor_e8, (172_266 * w_op_e8) // 100_000_000)
    if rule_name in ("V3_HYPER_1200", "V3_HYPER_1200_T15"):
        return max(aw_floor_e8, (120_000 * w_op_e8) // 100_000_000)
    raise ValueError(f"Unknown AntiStub rule: {rule_name}")


def antistub_rule_passes(
    rule_name: str,
    cost_e8: int,
    n_fill_e8: int,
    w_op_e8: int,
    aw_floor_e8: int,
) -> bool:
    if rule_name == "V3_UNCOND":
        return True
    return cost_e8 <= antistub_cap_e8(rule_name, n_fill_e8, w_op_e8, aw_floor_e8)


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
    if orig_kind == "PruneAntiStub" and tau_0_ns >= STUB_MIN_AGE_NS:
        return nr

    t_eval0 = t0 + tau_0_ns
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

    i0 = bisect.bisect_left(ticks_ts_sym, t_eval0) - 1
    cand_pts: list[tuple[int, int]] = []
    min_prior_ts = (t0 + 60 * NS_PER_SEC) if rule_name != "V3_UNCOND" else (t0 + 1)
    if i0 >= 0 and ticks_ts_sym[i0] >= min_prior_ts:
        cand_pts.append((t_eval0, ticks_sym[i0][1]))

    lo = bisect.bisect_left(ticks_ts_sym, t_eval0)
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
            fb_px = (
                ticks_sym[i0][1]
                if (i0 >= 0)
                else (open_mark if is_open else int(nr.get("last_exit_px_e8") or nr.get("exit_px_e8") or epx))
            )
            cand_pts.append((min(tc, t_eval0), fb_px))
        elif orig_kind != "IsolatedLiquidation":
            xpx = int(nr.get("last_exit_px_e8") or nr.get("exit_px_e8") or epx)
            cand_pts.append((tc, xpx))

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
        prune_rule="AntiStub",
    )


def apply_antistub_e8(
    recs: list[dict[str, Any]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    ticks_ts_by_sym: dict[str, list[int]],
    fund_by_sym: dict[str, list[tuple[int, float, int]]],
    fund_ts_by_sym: dict[str, list[int]],
    rule_name: str = "V3_HYPER_1200",
    tau_0_min: int = 30,
    slip_extra_bps: float = 5.0,
    win_index: dict[tuple[str, str], tuple[list[int], list[int]]] | None = None,
) -> list[dict[str, Any]]:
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


# =============================================================================
# 5. Bloque A — V41_30H Live Integrity (incl. M3 Real CycleFlushes) & Congestion
# =============================================================================


def audit_v41_30h_integrity(v41_30: dict[str, Any]) -> dict[str, Any]:
    """Audit V41_30H integrity, 36/36 E8 reconciliation, real M3 CycleFlushes, V1 vs V2 & Liqs >= 29.82h."""
    ls = v41_30["latest_state"]
    seal_ts = int(v41_30["seal_ts"])
    run_start_ns = int(v41_30["run_start_ns"])
    elapsed_h = float(v41_30["elapsed_h"])
    t_29_82h_ns = run_start_ns + int(round(29.82 * float(NS_PER_HOUR)))

    max_trade_drift = 0
    max_regime_drift = 0
    trade_eq_bad = 0
    echo_zero = 0
    partial_exit_diffs = 0
    mo_ref_mismatch = 0
    pcu_ref_mismatch = 0
    tp_tot = tp_mo_ok = tp_pcu_ok = tp_pcu_comp = tp_pcu_miss_gt305 = non_tp_pcu = 0

    trades_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    open_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for p in ls["open_positions"]:
        open_by_arm_tier[(p["arm"], p["tier"])].append(p)
    open_map = {(p["arm"], p["tier"], p["symbol"]): int(p["entry_ts_ns"]) for p in ls["open_positions"]}
    open_fund_events: dict[tuple[str, str], int] = defaultdict(int)
    vault_locked_reg: dict[tuple[str, str], int] = {}
    cycle_flush_last: dict[tuple[str, str], dict[str, Any]] = {}

    cycle_flush_events: list[dict[str, Any]] = []
    cycle_flush_trades: list[dict[str, Any]] = []
    all_liqs: list[dict[str, Any]] = []
    liqs_after_29_82h: list[dict[str, Any]] = []
    reconnects: list[dict[str, Any]] = []

    for _, arm_dir in ALL_9_ARMS:
        regimes = v41_30["arms_regimes"][arm_dir]
        last_r = regimes[-1]
        for rt in last_r["tiers"]:
            vault_locked_reg[(last_r["arm"], rt["tier"])] = int(rt["vault_locked_e8"])
            if rt.get("cycle_flush") is not None:
                cycle_flush_last[(last_r["arm"], rt["tier"])] = rt["cycle_flush"]

        for r in regimes:
            for rt in r["tiers"]:
                max_regime_drift = max(max_regime_drift, abs(int(rt["max_abs_drift_e8"])))

        t_map: dict[int, dict[str, Any]] = {}
        for t in v41_30["arms_trades"][arm_dir]:
            tid = int(t["trade_id"])
            t_map[tid] = t
            trades_by_arm_tier[(t["arm"], t["tier"])].append(t)
            max_trade_drift = max(max_trade_drift, abs(int(t["drift_e8"])))
            if int(t["gross_e8"]) - int(t["fee_in_e8"]) - int(t["fee_out_e8"]) - int(t["funding_e8"]) != int(t["net_e8"]):
                trade_eq_bad += 1
            lpx = int(t.get("last_exit_px_e8", 0) or 0)
            if lpx > 0 and int(t["exit_px_e8"]) != lpx:
                partial_exit_diffs += 1
            er = str(t["exit_reason"])
            cts = int(t["close_ts_ns"])
            if er in ("CycleFlushV1", "CycleFlushV2", "CycleFlush"):
                cycle_flush_trades.append(
                    {
                        "arm_dir": arm_dir,
                        "arm": t["arm"],
                        "tier": t["tier"],
                        "trade_id": tid,
                        "symbol": t["symbol"],
                        "side": t["side"],
                        "exit_reason": er,
                        "entry_ts_ns": int(t["first_fill_ts_ns"]),
                        "close_ts_ns": cts,
                        "elapsed_h": (cts - run_start_ns) / float(NS_PER_HOUR),
                        "hold_min": int(t["hold_ns"]) / 60e9,
                        "net_e8": int(t["net_e8"]),
                        "net_usd": int(t["net_e8"]) / float(E8),
                    }
                )
            if er == "IsolatedLiquidation":
                liq_info = {
                    "arm_dir": arm_dir,
                    "arm": t["arm"],
                    "tier": t["tier"],
                    "trade_id": tid,
                    "symbol": t["symbol"],
                    "side": t["side"],
                    "close_ts_ns": cts,
                    "elapsed_h": (cts - run_start_ns) / float(NS_PER_HOUR),
                    "net_e8": int(t["net_e8"]),
                    "net_usd": int(t["net_e8"]) / float(E8),
                }
                all_liqs.append(liq_info)
                if cts > t_29_82h_ns:
                    liqs_after_29_82h.append(liq_info)

        ev_t = v41_30["arms_events_by_type"][arm_dir]
        for fe in ev_t.get("cycle_flush", []):
            fts = int(fe.get("ts_ns") or 0)
            g_cyc_e8 = fe.get("g_cycle_e8")
            if g_cyc_e8 is None:
                g_cyc_e8 = fe.get("cycle_op_gain_e8", 0)
            red_cost_e8 = fe.get("actual_red_cost_e8")
            if red_cost_e8 is None:
                red_cost_e8 = fe.get("red_close_cost_e8", 0)
            fl_net_e8 = fe.get("flush_realized_net_e8")
            if fl_net_e8 is None:
                fl_net_e8 = -int(red_cost_e8 or 0)
            net_post_e8 = fe.get("net_post_e8")
            if net_post_e8 is None:
                net_post_e8 = int(g_cyc_e8 or 0) + int(fl_net_e8 or 0)
            vt_e8 = int(fe.get("vault_transfer_e8") or 0)
            cap_ret_e8 = fe.get("capital_retained_e8")
            if cap_ret_e8 is None:
                cap_ret_e8 = int(net_post_e8) - vt_e8
            reds_closed = fe.get("reds_closed")
            if reds_closed is None:
                reds_closed = fe.get("closed_count")
            if reds_closed is None:
                reds_closed = fe.get("red_positions_count", 0)
            th_pct = fe.get("theta_pct")
            th_bps = fe.get("theta_bps")
            if th_bps is None and th_pct is not None:
                th_bps = int(round(float(th_pct) * 100.0))
            th_pct_val = (
                float(th_pct)
                if th_pct is not None
                else (float(th_bps) / 100.0 if th_bps is not None else None)
            )
            cycle_flush_events.append(
                {
                    "arm_dir": arm_dir,
                    "arm": str(fe.get("arm") or arm_dir),
                    "tier": str(fe.get("tier") or ""),
                    "variant": str(fe.get("variant") or ""),
                    "ts_ns": fts,
                    "elapsed_h": (fts - run_start_ns) / float(NS_PER_HOUR),
                    "theta_bps": th_bps,
                    "theta_pct": th_pct_val,
                    "ratio_bps": fe.get("ratio_bps"),
                    "ratio_pct": fe.get("ratio_pct"),
                    "g_cycle_e8": int(g_cyc_e8 or 0),
                    "g_cycle_usd": int(g_cyc_e8 or 0) / float(E8),
                    "actual_red_cost_e8": int(red_cost_e8 or 0),
                    "actual_red_cost_usd": int(red_cost_e8 or 0) / float(E8),
                    "flush_realized_net_e8": int(fl_net_e8 or 0),
                    "net_post_e8": int(net_post_e8),
                    "net_post_usd": int(net_post_e8) / float(E8),
                    "debt_paid_e8": int(fe.get("debt_paid_e8") or 0),
                    "vault_transfer_e8": vt_e8,
                    "vault_transfer_usd": vt_e8 / float(E8),
                    "capital_retained_e8": int(cap_ret_e8),
                    "capital_retained_usd": int(cap_ret_e8) / float(E8),
                    "reds_closed": int(reds_closed or 0),
                    "babies_spared": int(fe.get("babies_spared") or 0),
                    "raw": dict(fe),
                }
            )

        for qa in ev_t.get("queue_abort", []):
            if int(qa.get("cancelled_orders", -1)) == 0:
                echo_zero += 1
        for fn in ev_t.get("funding_settlement", []):
            k3 = (fn["arm"], fn["tier"], fn["symbol"])
            if k3 in open_map and int(fn["ts_ns"]) >= open_map[k3]:
                open_fund_events[(fn["arm"], fn["tier"])] += int(fn["funding_cost_e8"])
        if arm_dir == "M1_CycleV1":
            for fs in ev_t.get("feeder_status", []):
                if fs.get("status") != "HEALTH":
                    reconnects.append({"ts_ns": int(fs["ts_ns"]), "status": fs["status"], "detail": fs.get("detail", "")})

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
                "trades_closed": len(tr_list),
                "wins": int(snap["wins"]),
                "losses": int(snap["losses"]),
                "liqs": int(snap["liquidations_count"]),
                "emg": sum(1 for t in tr_list if t["exit_reason"] == "PruneEmergency"),
                "stubs": sum(1 for t in tr_list if t["exit_reason"] == "PruneAntiStub"),
                "flushes_tr": sum(1 for t in tr_list if str(t["exit_reason"]).startswith("CycleFlush")),
                "open_cnt": len(op_list),
                "residual_e8": residual,
                "cycle_flush": cycle_flush_last.get(k),
            }
        )

    elapsed_ns = max(0, seal_ts - run_start_ns)
    exp_theta_v1 = theta_v1_bps(elapsed_ns)
    exp_theta_v2 = theta_v2_bps(elapsed_ns)

    v1_v2_parity: dict[str, dict[str, Any]] = {}
    for base in ("M1", "M4", "M3"):
        d1_t = v41_30["arms_trades"][f"{base}_CycleV1"]
        d2_t = v41_30["arms_trades"][f"{base}_CycleV2"]
        d1_e = v41_30["arms_events"][f"{base}_CycleV1"]
        d2_e = v41_30["arms_events"][f"{base}_CycleV2"]
        t_eq = len(d1_t) == len(d2_t) and all({**a, "arm": "X"} == {**b, "arm": "X"} for a, b in zip(d1_t, d2_t))
        ev_eq = len(d1_e) == len(d2_e) and all({**a, "arm": "X"} == {**b, "arm": "X"} for a, b in zip(d1_e, d2_e))
        s1 = [r for r in portfolio_rows if r["arm"] == f"{base}CycleV1"]
        s2 = [r for r in portfolio_rows if r["arm"] == f"{base}CycleV2"]
        sn_eq = all(
            a["wallet_e8"] == b["wallet_e8"]
            and a["vault_locked_e8"] == b["vault_locked_e8"]
            and a["equity_mtm_e8"] == b["equity_mtm_e8"]
            and a["realized_net_e8"] == b["realized_net_e8"]
            and a["trades_closed"] == b["trades_closed"]
            and a["liqs"] == b["liqs"]
            for a, b in zip(s1, s2)
        )
        v1_v2_parity[base] = {
            "trades_eq": t_eq,
            "events_eq": ev_eq,
            "snaps_eq": sn_eq,
            "all_eq": t_eq and ev_eq and sn_eq,
        }

    m3_v1_v2_diff: list[dict[str, Any]] = []
    s_m3_v1 = {r["tier"]: r for r in portfolio_rows if r["arm"] == "M3CycleV1"}
    s_m3_v2 = {r["tier"]: r for r in portfolio_rows if r["arm"] == "M3CycleV2"}
    for tk in TIERS_ORDER_V41:
        r1 = s_m3_v1[tk]
        r2 = s_m3_v2[tk]
        cf1 = r1.get("cycle_flush") or {}
        cf2 = r2.get("cycle_flush") or {}
        m3_v1_v2_diff.append(
            {
                "tier": tk,
                "v1_cycles": int(cf1.get("cycles_completed", 0)),
                "v2_cycles": int(cf2.get("cycles_completed", 0)),
                "v1_state": str(cf1.get("cycle_state", "")),
                "v2_state": str(cf2.get("cycle_state", "")),
                "v1_theta_bps": cf1.get("theta_bps"),
                "v2_theta_bps": cf2.get("theta_bps"),
                "v1_trades": r1["trades_closed"],
                "v2_trades": r2["trades_closed"],
                "v1_flushed_tr": r1["flushes_tr"],
                "v2_flushed_tr": r2["flushes_tr"],
                "v1_wallet_usd": r1["wallet_e8"] / float(E8),
                "v2_wallet_usd": r2["wallet_e8"] / float(E8),
                "v1_vault_usd": r1["vault_locked_e8"] / float(E8),
                "v2_vault_usd": r2["vault_locked_e8"] / float(E8),
                "v1_real_usd": r1["realized_net_e8"] / float(E8),
                "v2_real_usd": r2["realized_net_e8"] / float(E8),
                "v1_upnl_usd": r1["upnl_e8"] / float(E8),
                "v2_upnl_usd": r2["upnl_e8"] / float(E8),
                "v1_eq_delta_usd": r1["eq_delta_w0_e8"] / float(E8),
                "v2_eq_delta_usd": r2["eq_delta_w0_e8"] / float(E8),
                "delta_mtm_v2_vs_v1_usd": (r2["equity_mtm_e8"] - r1["equity_mtm_e8"]) / float(E8),
                "delta_real_v2_vs_v1_usd": (r2["realized_net_e8"] - r1["realized_net_e8"]) / float(E8),
            }
        )

    carve_out_bad = 0
    cycles_completed_total = 0
    watching_cnt = 0
    locked_cnt = 0
    cycle_rows: list[dict[str, Any]] = []
    for r in portfolio_rows:
        cf = r["cycle_flush"]
        if cf is None:
            continue
        cyc_done = int(cf.get("cycles_completed", 0))
        cycles_completed_total += cyc_done
        cstate = str(cf.get("cycle_state", ""))
        if cstate == "WATCHING":
            watching_cnt += 1
        elif cstate == "LOCKED_24H":
            locked_cnt += 1
        g_raw_e8 = r["wallet_e8"] + r["vault_locked_e8"] - r["w0_e8"]
        g_c_e8 = int(cf.get("cycle_op_gain_e8", 0))
        debt_e8 = int(cf.get("liq_debt_e8", 0))
        if cyc_done == 0:
            carve_ok = (g_c_e8 - debt_e8 == r["wallet_e8"] - r["w0_e8"])
        else:
            carve_ok = (g_raw_e8 == r["realized_net_e8"]) and (r["vault_locked_e8"] >= 0)
        if not carve_ok:
            carve_out_bad += 1
        l_mat_e8 = int(cf.get("red_close_cost_e8", 0))
        cycle_rows.append(
            {
                "arm": r["arm"],
                "arm_dir": r["arm_dir"],
                "variant": str(cf.get("variant", "")),
                "tier": r["tier"],
                "cycle_state": cstate,
                "cycles_completed": cyc_done,
                "theta_bps": cf.get("theta_bps"),
                "g_c_usd": g_c_e8 / float(E8),
                "l_mat_usd": l_mat_e8 / float(E8),
                "r_c_pct": float(cf.get("ratio_pct", ratio_pct_f64(l_mat_e8, g_c_e8))),
                "debt_usd": debt_e8 / float(E8),
                "vault_locked_usd": r["vault_locked_e8"] / float(E8),
                "eq_mtm_delta_usd": r["eq_delta_w0_e8"] / float(E8),
                "carve_out_ok": carve_ok,
            }
        )

    mid_cov_pct = (100.0 * v41_30["ok_mid"] / v41_30["total_mid"]) if v41_30["total_mid"] > 0 else 0.0
    m1_m4_parity_ok = v1_v2_parity["M1"]["all_eq"] and v1_v2_parity["M4"]["all_eq"]
    all_checks_pass = (
        int(ls["global_max_abs_drift_e8"]) == 0
        and max_trade_drift == 0
        and max_regime_drift == 0
        and trade_eq_bad == 0
        and recon_ok == 36
        and wallet_eq_ok == 36
        and mtm_eq_ok == 36
        and upnl_ok == 36
        and cnt_ok == 36
        and fund_open_ok == 36
        and echo_zero == 0
        and abs(mid_cov_pct - 100.0) < 1e-12
        and v41_30["audit"].get("corrupt", 0) == 0
        and v41_30["audit"].get("partial_tail", 0) == 0
        and v41_30["audit"].get("gt_seal", 0) == 0
        and v41_30["legacy_hits"] == 0
        and carve_out_bad == 0
        and len(liqs_after_29_82h) == 0
        and len(cycle_flush_events) == 3
    )

    cycle_flush_events.sort(key=lambda x: (x["ts_ns"], x["arm_dir"], x["tier"]))
    cycle_flush_trades.sort(key=lambda x: (x["close_ts_ns"], x["arm_dir"], x["tier"], x["trade_id"]))
    all_liqs.sort(key=lambda x: (x["close_ts_ns"], x["arm_dir"], x["tier"], x["trade_id"]))

    return {
        "integrity": {
            "run_id": ls["run_id"],
            "pulse_seq": v41_30["pulse_seq"],
            "seal_ts": seal_ts,
            "run_start_ns": run_start_ns,
            "elapsed_h": elapsed_h,
            "global_max_abs_drift_e8": int(ls["global_max_abs_drift_e8"]),
            "max_trade_drift_e8": max_trade_drift,
            "max_regime_drift_e8": max_regime_drift,
            "trade_eq_bad": trade_eq_bad,
            "partial_tail": v41_30["audit"].get("partial_tail", 0),
            "corrupt": v41_30["audit"].get("corrupt", 0),
            "gt_seal": v41_30["audit"].get("gt_seal", 0),
            "echo_zero": echo_zero,
            "legacy_hits": v41_30["legacy_hits"],
            "total_mid": v41_30["total_mid"],
            "ok_mid": v41_30["ok_mid"],
            "mid_cov_pct": mid_cov_pct,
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
            "reconnects_total": len(reconnects),
            "watching_cnt": watching_cnt,
            "locked_cnt": locked_cnt,
            "exp_theta_v1_bps": exp_theta_v1,
            "exp_theta_v2_bps": exp_theta_v2,
            "cycles_completed_total": cycles_completed_total,
            "cycle_flush_events_total": len(cycle_flush_events),
            "cycle_flush_trades_total": len(cycle_flush_trades),
            "total_liqs_v41": len(all_liqs),
            "liqs_after_29_82h_count": len(liqs_after_29_82h),
            "m1_m4_parity_ok": m1_m4_parity_ok,
            "m3_diverged_real": not v1_v2_parity["M3"]["all_eq"],
            "v1_v2_parity": v1_v2_parity,
            "all_checks_pass": all_checks_pass,
        },
        "portfolio_rows": portfolio_rows,
        "cycle_rows": cycle_rows,
        "cycle_flush_events": cycle_flush_events,
        "cycle_flush_trades": cycle_flush_trades,
        "m3_v1_v2_diff": m3_v1_v2_diff,
        "all_liqs": all_liqs,
        "liqs_after_29_82h": liqs_after_29_82h,
        "reconnects": reconnects,
    }


def _vault_tier_congestion_counts(
    vault: dict[str, Any],
    arm_dir: str,
    tier: str,
    pulses: list[int],
) -> dict[str, Any]:
    rev_enum = {v: k for k, v in vault["spec"]["arm_enum_to_dir"].items()}
    arm_enum = rev_enum[arm_dir]
    seal_ts = int(vault["seal_ts"])

    events: list[tuple[int, int, int]] = []
    for t in vault["arms_trades"][arm_dir]:
        if str(t["tier"]) != tier or str(t.get("exit_reason", "")) == "EndOfStreamMtm":
            continue
        t0 = int(t["first_fill_ts_ns"])
        t1 = int(t["close_ts_ns"])
        dl, ds = (1, 0) if str(t["side"]) == "Long" else (0, 1)
        events.append((t0, dl, ds))
        events.append((t1, -dl, -ds))

    for p in vault["open_positions"]:
        if str(p["arm"]) == arm_enum and str(p["tier"]) == tier:
            t0 = int(p["entry_ts_ns"])
            dl, ds = (1, 0) if str(p["side"]) == "Long" else (0, 1)
            events.append((t0, dl, ds))
            events.append((seal_ts + 1, -dl, -ds))

    events.sort(key=lambda x: x[0])
    ei = 0
    ne = len(events)
    cur_l = cur_s = 0
    n_pulses = len(pulses)
    congested = slots_ge_7 = side_ge_4 = sum_slots = max_slots = max_side = 0

    for tp in pulses:
        while ei < ne and events[ei][0] <= tp:
            cur_l += events[ei][1]
            cur_s += events[ei][2]
            ei += 1
        tot = cur_l + cur_s
        m_side = cur_l if cur_l >= cur_s else cur_s
        sum_slots += tot
        if tot > max_slots:
            max_slots = tot
        if m_side > max_side:
            max_side = m_side
        if tot >= 7:
            slots_ge_7 += 1
        if m_side >= 4:
            side_ge_4 += 1
        if tot >= 7 or m_side >= 4:
            congested += 1

    return {
        "n_pulses": n_pulses,
        "congested": congested,
        "slots_ge_7": slots_ge_7,
        "side_ge_4": side_ge_4,
        "sum_slots": sum_slots,
        "max_slots": max_slots,
        "max_side": max_side,
    }


def _finalize_congestion_counts(acc: dict[str, Any]) -> dict[str, Any]:
    n = int(acc["n_pulses"])
    denom = float(n) if n > 0 else 1.0
    return {
        "n_pulses": n,
        "congested_pulses": int(acc["congested"]),
        "pct_congested": (100.0 * float(acc["congested"]) / denom) if n > 0 else 0.0,
        "pct_slots_ge_7": (100.0 * float(acc["slots_ge_7"]) / denom) if n > 0 else 0.0,
        "pct_side_ge_4": (100.0 * float(acc["side_ge_4"]) / denom) if n > 0 else 0.0,
        "mean_slots": (float(acc["sum_slots"]) / denom) if n > 0 else 0.0,
        "max_slots": int(acc["max_slots"]),
        "max_side": int(acc["max_side"]),
    }


def _sum_congestion_counts(items: list[dict[str, Any]]) -> dict[str, Any]:
    acc = {"n_pulses": 0, "congested": 0, "slots_ge_7": 0, "side_ge_4": 0, "sum_slots": 0, "max_slots": 0, "max_side": 0}
    for it in items:
        acc["n_pulses"] += int(it["n_pulses"])
        acc["congested"] += int(it["congested"])
        acc["slots_ge_7"] += int(it["slots_ge_7"])
        acc["side_ge_4"] += int(it["side_ge_4"])
        acc["sum_slots"] += int(it["sum_slots"])
        acc["max_slots"] = max(acc["max_slots"], int(it["max_slots"]))
        acc["max_side"] = max(acc["max_side"], int(it["max_side"]))
    return acc


def compute_slot_congestion_map(
    v40: dict[str, Any],
    v41_30: dict[str, Any],
    v3_88: dict[str, Any],
    timeline: dict[str, Any],
) -> dict[str, Any]:
    bounds = timeline["bounds"]
    arm_families = ("M1", "M4", "M3")

    def _arm_dir_for_family(vault: dict[str, Any], fam: str) -> str:
        spec = vault["spec"]
        if fam == "M1":
            return str(spec["main_arms"][0])
        if fam == "M4":
            return str(spec["main_arms"][1])
        return str(spec["m3_arms"][0])

    cut_defs = (
        ("V40_38H", v40, False),
        ("V41_30H", v41_30, False),
        ("V3_ONLY", v3_88, True),
        ("V3_88H_FULL", v3_88, False),
    )

    raw_by_cut: dict[str, dict[str, Any]] = {}
    out_by_cut: dict[str, dict[str, Any]] = {}

    for cut_name, vault, v3_only_filter in cut_defs:
        tiers = tuple(vault["spec"]["tiers"])
        rep_tier = "Tier200" if "Tier200" in tiers else "Tier500"
        raw_by_cut[cut_name] = {}
        out_by_cut[cut_name] = {"rep_tier": rep_tier, "arms": {}}
        for fam in arm_families:
            arm_dir = _arm_dir_for_family(vault, fam)
            all_pulses = sorted(int(r["ts_ns"]) for r in vault["arms_regimes"][arm_dir])
            pulses = (
                [t for t in all_pulses if is_v3_only_tag(classify_clock_window(t, bounds))]
                if v3_only_filter
                else all_pulses
            )
            tier_counts = {tier: _vault_tier_congestion_counts(vault, arm_dir, tier, pulses) for tier in tiers}
            tier_avg_raw = _sum_congestion_counts(list(tier_counts.values()))
            rep_raw = tier_counts[rep_tier]
            raw_by_cut[cut_name][fam] = {"rep_raw": rep_raw, "tier_avg_raw": tier_avg_raw}
            out_by_cut[cut_name]["arms"][fam] = {
                "rep_tier": _finalize_congestion_counts(rep_raw),
                "tier_avg": _finalize_congestion_counts(tier_avg_raw),
            }

    combined_arms: dict[str, Any] = {}
    for fam in arm_families:
        rep_combined_raw = _sum_congestion_counts(
            [raw_by_cut[ck][fam]["rep_raw"] for ck in ("V40_38H", "V41_30H", "V3_ONLY")]
        )
        tier_avg_combined_raw = _sum_congestion_counts(
            [raw_by_cut[ck][fam]["tier_avg_raw"] for ck in ("V40_38H", "V41_30H", "V3_ONLY")]
        )
        combined_arms[fam] = {
            "rep_tier": _finalize_congestion_counts(rep_combined_raw),
            "tier_avg": _finalize_congestion_counts(tier_avg_combined_raw),
        }

    return {
        "COMBINED_DEDUP_88H": {"arms": combined_arms},
        "V3_88H_FULL": out_by_cut["V3_88H_FULL"],
        "by_cut": out_by_cut,
    }


def run_bloque_a(
    v40: dict[str, Any],
    v41_30: dict[str, Any],
    v3_88: dict[str, Any],
    timeline: dict[str, Any],
) -> dict[str, Any]:
    integrity_30h = audit_v41_30h_integrity(v41_30)
    slot_congestion = compute_slot_congestion_map(v40, v41_30, v3_88, timeline)
    return {
        "v41_30h_integrity": integrity_30h,
        "slot_congestion": slot_congestion,
    }

# =============================================================================
# 6. Lab 2 Matrix Specs (K_lab2 = 14), _scale_record_e8 Fix & Simulator
# =============================================================================

FRICTION_SCENARIOS: dict[str, dict[str, Any]] = {
    "maker_0": {
        "exit_fee_bps_scaled": 20_000,
        "label": "Maker Base (2.00 bps)",
    },
    "taker_0": {
        "exit_fee_bps_scaled": 55_000,
        "label": "Taker Base (5.50 bps)",
    },
    "taker_5": {
        "exit_fee_bps_scaled": 105_000,
        "label": "Taker +5bp Stress (10.50 bps)",
    },
    "taker_10": {
        "exit_fee_bps_scaled": 155_000,
        "label": "Taker +10bp Severe (15.50 bps)",
    },
}

FRICTION_ORDER: tuple[str, ...] = ("maker_0", "taker_0", "taker_5", "taker_10")
PRIMARY_FRICTION_KEY: str = "taker_5"
COMBINED_CUT_KEY: str = "COMBINED_DEDUP_88H"
FULL_V3_CUT_KEY: str = "V3_88H_FULL"
ANTISTUB_V3_SLIP_EXTRA_BPS: float = 5.0


def _make_cycle_arm(
    name: str,
    *,
    shield: str,
    antistub: str = "V3_HYPER_1200",
    no_vault: bool = True,
    is_control: bool = False,
    m3_frozen: bool = True,
    axis: str = "REF",
) -> dict[str, Any]:
    return {
        "name": name,
        "axis": axis,
        "is_control": bool(is_control),
        "m3_frozen": bool(m3_frozen),
        "shield": shield,
        "antistub": antistub,
        "engine": "CYCLE_V1",
        "no_vault": bool(no_vault),
        "cap_mode": None,
        "lo_ppm": None,
        "hi_ppm": None,
        "t_start_h": None,
        "ramp": None,
        "fifo_mode": None,
        "m_bps": None,
        "min_red_bps": None,
        "pause_liq": None,
        "self_funded": None,
        "slot_pressure": None,
    }


def _make_unitprune_arm(
    name: str,
    *,
    shield: str = "A2.4_40",
    antistub: str = "V3_HYPER_1200",
    no_vault: bool = True,
    cap_mode: str = "price",
    lo_ppm: int = 5_000,
    hi_ppm: int = 50_000,
    t_start_h: int = 8,
    ramp: str = "CONV8H",
    fifo_mode: str = "eligible",
    m_bps: int = 10_000,
    min_red_bps: int = 50,
    pause_liq: bool = False,
    self_funded: bool = False,
    slot_pressure: bool = False,
    is_control: bool = False,
    m3_frozen: bool = True,
    axis: str = "EJE1",
) -> dict[str, Any]:
    return {
        "name": name,
        "axis": axis,
        "is_control": bool(is_control),
        "m3_frozen": bool(m3_frozen),
        "shield": shield,
        "antistub": antistub,
        "engine": "UNIT_PRUNE",
        "no_vault": bool(no_vault),
        "cap_mode": cap_mode,
        "lo_ppm": int(lo_ppm),
        "hi_ppm": int(hi_ppm),
        "t_start_h": int(t_start_h),
        "ramp": ramp,
        "fifo_mode": fifo_mode,
        "m_bps": int(m_bps),
        "min_red_bps": int(min_red_bps),
        "pause_liq": bool(pause_liq),
        "self_funded": bool(self_funded),
        "slot_pressure": bool(slot_pressure),
    }


LAB2_CONTROLS_REFS: tuple[dict[str, Any], ...] = (
    _make_cycle_arm(
        "R0_BENCH_V1_HYPER",
        shield="NONE",
        antistub="V3_HYPER_1200",
        no_vault=False,
        is_control=True,
        m3_frozen=False,
        axis="REF",
    ),
    _make_cycle_arm(
        "R1_V4_A24_CF_NOVLT",
        shield="A2.4_40",
        antistub="V3_HYPER_1200",
        no_vault=True,
        is_control=True,
        m3_frozen=True,
        axis="REF",
    ),
    _make_unitprune_arm(
        "R2_U_CAP5_M10_REF",
        shield="A2.4_40",
        hi_ppm=50_000,
        t_start_h=8,
        m_bps=10_000,
        pause_liq=False,
        is_control=True,
        m3_frozen=True,
        axis="REF",
    ),
    _make_unitprune_arm(
        "R3_U_CAP6_T12H_REF",
        shield="A2.4_40",
        hi_ppm=60_000,
        t_start_h=12,
        m_bps=15_000,
        pause_liq=True,
        is_control=True,
        m3_frozen=True,
        axis="REF",
    ),
)

LAB2_EJE1_CANDIDATES: tuple[dict[str, Any], ...] = (
    # 1. L2_E1_C5_T8_M10_PON
    _make_unitprune_arm("L2_E1_C5_T8_M10_PON", hi_ppm=50_000, t_start_h=8, m_bps=10_000, pause_liq=True, axis="EJE1"),
    # 2. L2_E1_C6_T8_M10_POFF
    _make_unitprune_arm("L2_E1_C6_T8_M10_POFF", hi_ppm=60_000, t_start_h=8, m_bps=10_000, pause_liq=False, axis="EJE1"),
    # 3. L2_E1_C6_T8_M10_PON
    _make_unitprune_arm("L2_E1_C6_T8_M10_PON", hi_ppm=60_000, t_start_h=8, m_bps=10_000, pause_liq=True, axis="EJE1"),
    # 4. L2_E1_C5_T12_M10_POFF
    _make_unitprune_arm("L2_E1_C5_T12_M10_POFF", hi_ppm=50_000, t_start_h=12, m_bps=10_000, pause_liq=False, axis="EJE1"),
    # 5. L2_E1_C5_T12_M10_PON
    _make_unitprune_arm("L2_E1_C5_T12_M10_PON", hi_ppm=50_000, t_start_h=12, m_bps=10_000, pause_liq=True, axis="EJE1"),
    # 6. L2_E1_C6_T12_M10_POFF
    _make_unitprune_arm("L2_E1_C6_T12_M10_POFF", hi_ppm=60_000, t_start_h=12, m_bps=10_000, pause_liq=False, axis="EJE1"),
    # 7. L2_E1_C6_T12_M10_PON
    _make_unitprune_arm("L2_E1_C6_T12_M10_PON", hi_ppm=60_000, t_start_h=12, m_bps=10_000, pause_liq=True, axis="EJE1"),
    # 8. L2_E1_C5_T12_M125_POFF
    _make_unitprune_arm("L2_E1_C5_T12_M125_POFF", hi_ppm=50_000, t_start_h=12, m_bps=12_500, pause_liq=False, axis="EJE1"),
)

LAB2_EJE2_CF_CANDIDATES: tuple[dict[str, Any], ...] = (
    _make_cycle_arm("L2_E2_CF_REL45", shield="A2.4_45", no_vault=True, m3_frozen=True, axis="EJE2_CF"),
    _make_cycle_arm("L2_E2_CF_REL55", shield="A2.4_55", no_vault=True, m3_frozen=True, axis="EJE2_CF"),
    _make_cycle_arm("L2_E2_CF_REL60", shield="A2.4_60", no_vault=True, m3_frozen=True, axis="EJE2_CF"),
)

LAB2_EJE2_UP_SPECS_META: tuple[tuple[str, str], ...] = (
    ("L2_E2_UP_REL45", "A2.4_45"),
    ("L2_E2_UP_REL55", "A2.4_55"),
    ("L2_E2_UP_REL60", "A2.4_60"),
)

assert len(LAB2_CONTROLS_REFS) == 4
assert len(LAB2_EJE1_CANDIDATES) == 8
assert len(LAB2_EJE2_CF_CANDIDATES) == 3
assert len(LAB2_EJE2_UP_SPECS_META) == 3
assert len(LAB2_EJE1_CANDIDATES) + len(LAB2_EJE2_CF_CANDIDATES) + len(LAB2_EJE2_UP_SPECS_META) == K_LAB_2


def unitprune_theta_ppm(ramp_kind: str, lo_ppm: int, hi_ppm: int, delta_ns: int) -> int:
    """Exact integer i128 E8-safe threshold schedule in parts per million (ppm)."""
    lo = int(lo_ppm)
    hi = int(hi_ppm)
    d_pos = max(0, int(delta_ns))
    if ramp_kind == "RAMP_25H":
        step = min(15, d_pos // (10 * NS_PER_MIN))
        return lo + div_trunc((hi - lo) * step, 15)
    if ramp_kind in ("LIN8H", "RAMP_LIN8H"):
        h_ns = 8 * NS_PER_HOUR
        d = min(d_pos, h_ns)
        return lo + div_trunc((hi - lo) * d, h_ns)
    if ramp_kind in ("CONV8H", "RAMP_CONV8H"):
        h_ns = 8 * NS_PER_HOUR
        d = min(d_pos, h_ns)
        return lo + div_trunc((hi - lo) * d * d, h_ns * h_ns)
    raise ValueError(f"Unknown UnitPrune ramp_kind: {ramp_kind}")


def unitprune_fits_cap(
    cap_mode: str,
    cost_e8: int,
    n_fill_e8: int,
    w_op_e8: int,
    theta_ppm: int,
) -> bool:
    """Exact cross-multiplied integer cap check without floating-point rounding."""
    c = int(cost_e8)
    th = int(theta_ppm)
    if th < 0 or c < 0:
        return False
    if cap_mode == "price":
        nf = int(n_fill_e8)
        return nf > 0 and (c * PPM_SCALE) <= (nf * th)
    if cap_mode == "cap":
        wop = int(w_op_e8)
        return wop > 0 and (c * PPM_SCALE) <= (wop * th)
    raise ValueError(f"Unknown UnitPrune cap_mode: {cap_mode}")


class UnitPruneLedgerE8:
    """Exact i128-equivalent E8 UnitPrune ledger enforcing zero-drift and payback locks."""

    def __init__(
        self,
        w0_e8: int,
        wallet_e8: int | None = None,
        vault_locked_e8: int = 0,
        realized_net_e8: int = 0,
        liq_debt_e8: int = 0,
        prune_debt_e8: int = 0,
        free_gain_e8: int = 0,
        wait_start_ts_ns: int | None = None,
        no_vault: bool = True,
        pause_liq: bool = True,
        m_bps: int = 15000,
        self_funded: bool = False,
    ) -> None:
        self.w0_e8 = int(w0_e8)
        self.wallet_e8 = self.w0_e8 if wallet_e8 is None else int(wallet_e8)
        self.vault_locked_e8 = int(vault_locked_e8)
        self.realized_net_e8 = int(realized_net_e8)
        self.liq_debt_e8 = int(liq_debt_e8)
        self.prune_debt_e8 = int(prune_debt_e8)
        self.free_gain_e8 = int(free_gain_e8)
        self.wait_start_ts_ns: int | None = int(wait_start_ts_ns) if wait_start_ts_ns is not None else None
        self.no_vault = bool(no_vault)
        self.pause_liq = bool(pause_liq)
        self.m_bps = int(m_bps)
        self.self_funded = bool(self_funded)
        self.unit_prunes_count = 0
        self.max_abs_drift_e8 = 0
        self.check_drift()

    def w_op_e8(self) -> int:
        if self.no_vault:
            assert self.vault_locked_e8 == 0, f"no_vault violated: vault_locked_e8={self.vault_locked_e8}"
        return max(0, self.wallet_e8)

    def check_drift(self) -> int:
        drift = (self.wallet_e8 + self.vault_locked_e8 - self.w0_e8) - self.realized_net_e8
        abs_d = abs(drift)
        if abs_d > self.max_abs_drift_e8:
            self.max_abs_drift_e8 = abs_d
        assert drift == 0, f"UnitPruneLedgerE8 drift_e8={drift} != 0"
        if self.no_vault:
            assert self.vault_locked_e8 == 0, f"no_vault violated: vault_locked_e8={self.vault_locked_e8}"
        return drift

    def can_prune(self) -> bool:
        return self.prune_debt_e8 == 0 and (not self.pause_liq or self.liq_debt_e8 == 0)

    def _run_gain_cascade(self, gain_e8: int, close_ts_ns: int) -> None:
        gain = max(0, int(gain_e8))
        if gain == 0:
            return
        was_blocked = not self.can_prune()
        had_prune_debt = self.prune_debt_e8 > 0
        had_liq_debt = self.liq_debt_e8 > 0

        if self.liq_debt_e8 > 0 and gain > 0:
            pay_liq = min(gain, self.liq_debt_e8)
            self.liq_debt_e8 -= pay_liq
            gain -= pay_liq
        if self.prune_debt_e8 > 0 and gain > 0:
            pay_prune = min(gain, self.prune_debt_e8)
            self.prune_debt_e8 -= pay_prune
            gain -= pay_prune
        if gain > 0:
            self.free_gain_e8 += gain

        if self.can_prune() and (
            was_blocked
            or (had_prune_debt and self.prune_debt_e8 == 0)
            or (self.pause_liq and had_liq_debt and self.liq_debt_e8 == 0 and self.prune_debt_e8 == 0)
        ):
            self.wait_start_ts_ns = int(close_ts_ns)

    def apply_non_unitprune_close(
        self,
        kind: str,
        delta_e8: int,
        close_ts_ns: int,
        prior_partial_net_e8: int = 0,
    ) -> None:
        d = int(delta_e8)
        pp = int(prior_partial_net_e8)
        ts_c = int(close_ts_ns)
        self.wallet_e8 += d
        self.realized_net_e8 += d

        if kind == "IsolatedLiquidation" and d < 0:
            if pp > 0:
                self._run_gain_cascade(pp, ts_c)
                rem_d = d - pp
                if rem_d < 0:
                    self.liq_debt_e8 += -rem_d
                elif rem_d > 0:
                    self._run_gain_cascade(rem_d, ts_c)
            else:
                self.liq_debt_e8 += -d
            if self.pause_liq and self.liq_debt_e8 > 0:
                self.wait_start_ts_ns = None
        elif d > 0:
            self._run_gain_cascade(d, ts_c)

        self.check_drift()

    def apply_unit_prune(
        self,
        leg_net_e8: int,
        prior_partial_net_e8: int,
        ts_ns: int,
    ) -> None:
        assert self.prune_debt_e8 == 0, (
            f"Hard invariant violated: UnitPrune attempted while prune_debt_e8={self.prune_debt_e8} > 0"
        )
        assert not (self.pause_liq and self.liq_debt_e8 > 0), (
            f"Hard invariant violated: UnitPrune attempted while pause_liq=True and liq_debt_e8={self.liq_debt_e8} > 0"
        )
        ln = int(leg_net_e8)
        pp = int(prior_partial_net_e8)
        total_net_e8 = pp + ln
        l_k = max(0, -ln)
        self.wallet_e8 += total_net_e8
        self.realized_net_e8 += total_net_e8
        self.prune_debt_e8 += div_trunc(self.m_bps * l_k, FEE_BPS_SCALE)
        if self.self_funded:
            self.free_gain_e8 = max(0, self.free_gain_e8 - l_k)
        self.wait_start_ts_ns = None
        self.unit_prunes_count += 1
        self.check_drift()


def _scale_core_e8(
    kind_str: str,
    qty_o: int,
    rem_q_o: int,
    not_o: int,
    rem_not_o: int,
    fee_in_o: int,
    rem_fee_in_o: int,
    pp_o: int,
    fee_out_o: int,
    fund_o: int,
    gross_o: int,
    real_o: int,
    open_o: int,
    orig_net_e8: int,
    c_now: int,
    c_base: int,
) -> tuple[int, int, int, int, int, int, int, int, int, int, int, int, int]:
    """Exact i128 proportional E8 scaling preserving IsolatedLiquidation margin/bankruptcy residual."""
    qty_s = max(1, div_trunc(qty_o * c_now, c_base)) if qty_o > 0 else 0
    rem_q_s = max(1, div_trunc(rem_q_o * c_now, c_base)) if rem_q_o > 0 else 0
    not_s = div_trunc(not_o * c_now, c_base)
    rem_not_s = div_trunc(rem_not_o * c_now, c_base)
    fee_in_s = div_trunc(fee_in_o * c_now, c_base)
    rem_fee_in_s = div_trunc(rem_fee_in_o * c_now, c_base)
    pp_s = div_trunc(pp_o * c_now, c_base)
    fee_out_s = div_trunc(fee_out_o * c_now, c_base)
    fund_s = div_trunc(fund_o * c_now, c_base)

    if kind_str == "IsolatedLiquidation":
        net_s = div_trunc(orig_net_e8 * c_now, c_base)
        real_s = net_s
        open_s = 0
        gross_s = real_s + fee_in_s + fee_out_s + fund_s
    else:
        real_s = div_trunc(real_o * c_now, c_base)
        open_s = div_trunc(open_o * c_now, c_base)
        net_s = real_s + open_s
        gross_s = div_trunc(gross_o * c_now, c_base)

    return (
        qty_s, rem_q_s, not_s, rem_not_s, fee_in_s, rem_fee_in_s,
        pp_s, fee_out_s, fund_s, gross_s, real_s, open_s, net_s,
    )


def _scale_record_e8(orig_rec: dict[str, Any], c_eff_now: int, c_orig: int) -> dict[str, Any]:
    """Scale a record proportionally in exact i128 E8 arithmetic.

    MANDATORY FIX (Lab 2): For IsolatedLiquidation, scales net_e8 directly via
    truncating integer division toward zero (div_trunc(orig_net_e8 * c_eff_now, c_orig))
    to preserve the exact MMR + bankruptcy fee margin residual (-$0.03..-$1.82/liq),
    setting real_e8 = net_e8, open_e8 = 0, and reconciling gross_e8 so
    gross_e8 - fee_in_e8 - fee_out_e8 - funding_e8 == real_e8 == net_e8 with drift_e8 == 0.
    """
    c_now = int(c_eff_now)
    c_base = max(1, int(c_orig))
    if c_now == c_base:
        return dict(orig_rec)

    qty_o = int(orig_rec["qty_e8"])
    rem_q_o = int(orig_rec.get("rem_qty_e8", qty_o))
    epx_o = int(orig_rec["entry_px_e8"])
    not_o = _e8_val(orig_rec, "notional_e8", "notional_usd") or notional_e8(epx_o, qty_o)
    rem_not_o = _e8_val(orig_rec, "rem_notional_e8", "rem_notional_usd") or notional_e8(epx_o, rem_q_o)
    fee_in_o = _e8_val(orig_rec, "fee_in_e8", "fee_in_usd")
    rem_fee_in_o = _e8_val(orig_rec, "rem_fee_in_e8", "rem_fee_in_usd")
    if rem_fee_in_o == 0 and fee_in_o != 0:
        rem_fee_in_o = fee_in_o
    pp_o = _e8_val(orig_rec, "prior_partial_net_e8", "prior_partial_net_usd")
    fee_out_o = _e8_val(orig_rec, "fee_out_e8")
    fund_o = _e8_val(orig_rec, "funding_e8", "funding_usd")
    rem_fund_o = _e8_val(orig_rec, "rem_funding_e8", "rem_funding_usd")
    gross_o = _e8_val(orig_rec, "gross_e8")
    real_o = _e8_val(orig_rec, "real_e8", "real_usd")
    open_o = _e8_val(orig_rec, "open_e8", "open_usd")
    orig_net_e8 = _e8_val(orig_rec, "net_e8", "net_usd")
    kind_str = str(orig_rec.get("kind", ""))

    (
        qty_s, rem_q_s, not_s, rem_not_s, fee_in_s, rem_fee_in_s,
        pp_s, fee_out_s, fund_s, gross_s, real_s, open_s, net_s,
    ) = _scale_core_e8(
        kind_str, qty_o, rem_q_o, not_o, rem_not_o, fee_in_o, rem_fee_in_o,
        pp_o, fee_out_o, fund_o, gross_o, real_o, open_o, orig_net_e8, c_now, c_base,
    )
    rem_fund_s = div_trunc(rem_fund_o * c_now, c_base) if rem_fund_o != fund_o else fund_s

    upd = dict(orig_rec)
    upd["qty_e8"] = int(qty_s)
    upd["rem_qty_e8"] = int(rem_q_s)
    upd["notional_e8"] = int(not_s)
    upd["rem_notional_e8"] = int(rem_not_s)
    upd["fee_in_e8"] = int(fee_in_s)
    upd["rem_fee_in_e8"] = int(rem_fee_in_s)
    upd["prior_partial_net_e8"] = int(pp_s)
    upd["gross_e8"] = int(gross_s)
    upd["fee_out_e8"] = int(fee_out_s)
    upd["funding_e8"] = int(fund_s)
    upd["rem_funding_e8"] = int(rem_fund_s)
    upd["real_e8"] = int(real_s)
    upd["open_e8"] = int(open_s)
    upd["net_e8"] = int(net_s)
    upd["notional_usd"] = float(not_s) / float(E8)
    upd["rem_notional_usd"] = float(rem_not_s) / float(E8)
    upd["fee_in_usd"] = float(fee_in_s) / float(E8)
    upd["rem_fee_in_usd"] = float(rem_fee_in_s) / float(E8)
    upd["prior_partial_net_usd"] = float(pp_s) / float(E8)
    upd["funding_usd"] = float(fund_s) / float(E8)
    upd["rem_funding_usd"] = float(rem_fund_s) / float(E8)
    upd["real_usd"] = float(real_s) / float(E8)
    upd["open_usd"] = float(open_s) / float(E8)
    upd["net_usd"] = float(net_s) / float(E8)
    upd["effective_clip_e8"] = int(c_now)
    upd["orig_eff_clip_e8"] = int(c_base)
    return upd


def _apply_scaled_rec_fields(
    upd: dict[str, Any],
    *,
    qty_s: int,
    rem_q_s: int,
    not_s: int,
    rem_not_s: int,
    fee_in_s: int,
    rem_fee_in_s: int,
    pp_s: int,
    c_eff_now: int,
    c_orig: int,
) -> dict[str, Any]:
    upd["qty_e8"] = int(qty_s)
    upd["rem_qty_e8"] = int(rem_q_s)
    upd["notional_e8"] = int(not_s)
    upd["rem_notional_e8"] = int(rem_not_s)
    upd["fee_in_e8"] = int(fee_in_s)
    upd["rem_fee_in_e8"] = int(rem_fee_in_s)
    upd["prior_partial_net_e8"] = int(pp_s)
    upd["effective_clip_e8"] = int(c_eff_now)
    upd["orig_eff_clip_e8"] = int(c_orig)
    upd["notional_usd"] = float(not_s) / float(E8)
    upd["rem_notional_usd"] = float(rem_not_s) / float(E8)
    upd["fee_in_usd"] = float(fee_in_s) / float(E8)
    upd["rem_fee_in_usd"] = float(rem_fee_in_s) / float(E8)
    upd["prior_partial_net_usd"] = float(pp_s) / float(E8)
    return upd


def _extract_market_maps(
    mkt: dict[str, Any],
) -> tuple[
    dict[str, list[tuple[int, int]]],
    dict[str, list[int]],
    dict[str, list[tuple[int, float, int]]],
    dict[str, list[int]],
]:
    if "ticks_e8_by_sym" in mkt:
        ticks_e8 = mkt["ticks_e8_by_sym"]
        ticks_ts = mkt.get("ticks_ts_by_sym") or {s: [int(pt[0]) for pt in pts] for s, pts in ticks_e8.items()}
    else:
        raw_t = mkt.get("ticks_by_sym", {})
        ticks_e8 = {}
        ticks_ts = {}
        for s, pts in raw_t.items():
            conv = sorted((int(ts), int(px) if isinstance(px, int) else int(round(float(px) * float(E8)))) for ts, px in pts)
            ticks_e8[s] = conv
            ticks_ts[s] = [x[0] for x in conv]

    if "fund_e8_by_sym" in mkt:
        fund_rows = mkt["fund_e8_by_sym"]
        fund_ts = mkt.get("fund_ts_by_sym") or {s: [int(x[0]) for x in fl] for s, fl in fund_rows.items()}
    else:
        raw_f = mkt.get("fund_by_sym", {})
        fund_rows = {}
        fund_ts = {}
        for s, fl in raw_f.items():
            conv_f = sorted(
                (int(ts), float(rate), int(mpx) if isinstance(mpx, int) else int(round(float(mpx) * float(E8))))
                for ts, rate, mpx in fl
            )
            fund_rows[s] = conv_f
            fund_ts[s] = [x[0] for x in conv_f]
    return ticks_e8, ticks_ts, fund_rows, fund_ts


def build_cut_sim_context(
    cut_key: str,
    cut_dict: dict[str, Any],
    mkt: dict[str, Any],
) -> dict[str, Any]:
    """Precompute 1m pulse grid, forward-filled px_e8 arrays, and O(log F) funding maps once per cut."""
    start_ns = int(cut_dict["start_ns"])
    seal_ts_ns = int(cut_dict["seal_ts"])
    span_h = float(cut_dict.get("span_h") or cut_dict.get("elapsed_h") or ((seal_ts_ns - start_ns) / float(NS_PER_HOUR)))
    pulse_ts_list = [int(t) for t in mkt.get("master_ts_list", ())]
    grid = [t for t in pulse_ts_list if start_ns <= t <= seal_ts_ns]
    if not grid or grid[-1] < seal_ts_ns:
        grid.append(seal_ts_ns)
    ng = len(grid)

    ticks_e8, ticks_ts, fund_rows, fund_ts = _extract_market_maps(mkt)
    raw_main = cut_dict.get("base_main") or cut_dict.get("main_recs") or cut_dict.get("raw_main") or []
    raw_m3 = cut_dict.get("base_m3") or cut_dict.get("m3_recs") or cut_dict.get("raw_m3") or []

    syms = sorted({str(r["symbol"]) for r in raw_main} | {str(r["symbol"]) for r in raw_m3} | set(ticks_e8.keys()))
    sym_px_e8_grid: dict[str, list[int]] = {}
    for sym in syms:
        pts = ticks_e8.get(sym, ())
        n_p = len(pts)
        pi = 0
        last_px = 0
        arr = [0] * ng
        for gi in range(ng):
            ts_g = grid[gi]
            while pi < n_p and pts[pi][0] <= ts_g:
                px_val = int(pts[pi][1])
                if px_val > 0:
                    last_px = px_val
                pi += 1
            arr[gi] = last_px
        sym_px_e8_grid[sym] = arr

    def _collect_expected(recs: list[dict[str, Any]]) -> list[tuple[str, str, int]]:
        wmap: dict[tuple[str, str], int] = {}
        for r in recs:
            pk = (str(r["arm"]), str(r["tier"]))
            if pk not in wmap:
                wmap[pk] = _e8_val(r, "w0_e8", "w0_usd")
        return [(arm, tier, wmap[(arm, tier)]) for arm, tier in sorted(wmap)]

    exp_main = cut_dict.get("expected_portfolios_main") or _collect_expected(raw_main)
    exp_m3 = cut_dict.get("expected_portfolios_m3") or _collect_expected(raw_m3)

    return {
        "cut_key": cut_key,
        "start_ns": start_ns,
        "seal_ts_ns": seal_ts_ns,
        "span_h": span_h,
        "grid": grid,
        "ng": ng,
        "sym_px_e8_grid": sym_px_e8_grid,
        "ticks_e8_by_sym": ticks_e8,
        "ticks_ts_by_sym": ticks_ts,
        "sym_fund_rows": fund_rows,
        "sym_fund_ts": fund_ts,
        "expected_portfolios_main": exp_main,
        "expected_portfolios_m3": exp_m3,
        "cycle_start_by_arm_tier": dict(cut_dict.get("cycle_start_by_arm_tier") or {}),
    }


class _ActivePos:
    __slots__ = (
        "uid",
        "sym",
        "px_arr",
        "side_sign",
        "epx_e8",
        "c_orig",
        "c_eff_now",
        "qty_s",
        "rem_q_s",
        "not_s",
        "rem_not_s",
        "fee_in_s",
        "rem_fee_in_s",
        "pp_s",
        "real_s",
        "open_s",
        "gross_s",
        "fee_out_s",
        "fund_s",
        "open_ts_ns",
        "close_ts_ns",
        "is_open_orig",
        "kind_orig",
        "orig_rec",
        "scaled_rec",
        "last_mpx",
        "last_upnl",
        "last_cost",
        "sort_key",
    )

    def __init__(
        self,
        uid: str,
        sym: str,
        px_arr: list[int] | None,
        side_sign: int,
        epx_e8: int,
        c_orig: int,
        c_eff_now: int,
        qty_s: int,
        rem_q_s: int,
        not_s: int,
        rem_not_s: int,
        fee_in_s: int,
        rem_fee_in_s: int,
        pp_s: int,
        real_s: int,
        open_s: int,
        gross_s: int,
        fee_out_s: int,
        fund_s: int,
        open_ts_ns: int,
        close_ts_ns: int,
        is_open_orig: bool,
        kind_orig: str,
        orig_rec: dict[str, Any],
        scaled_rec: dict[str, Any] | None = None,
    ) -> None:
        self.uid = uid
        self.sym = sym
        self.px_arr = px_arr
        self.side_sign = side_sign
        self.epx_e8 = epx_e8
        self.c_orig = c_orig
        self.c_eff_now = c_eff_now
        self.qty_s = qty_s
        self.rem_q_s = rem_q_s
        self.not_s = not_s
        self.rem_not_s = rem_not_s
        self.fee_in_s = fee_in_s
        self.rem_fee_in_s = rem_fee_in_s
        self.pp_s = pp_s
        self.real_s = real_s
        self.open_s = open_s
        self.gross_s = gross_s
        self.fee_out_s = fee_out_s
        self.fund_s = fund_s
        self.open_ts_ns = open_ts_ns
        self.close_ts_ns = close_ts_ns
        self.is_open_orig = is_open_orig
        self.kind_orig = kind_orig
        self.orig_rec = orig_rec
        self.scaled_rec = scaled_rec
        self.last_mpx = -1
        self.last_upnl = 0
        self.last_cost = 0
        self.sort_key = (open_ts_ns, uid)


def _build_prepared_cohort(
    recs: list[dict[str, Any]],
    sym_px_e8_grid: dict[str, list[int]],
    expected_portfolios: list[tuple[str, str, int]] | None = None,
) -> dict[str, Any]:
    by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = {}
    w0_map: dict[tuple[str, str], int] = {}
    for r in recs:
        pk = (str(r["arm"]), str(r["tier"]))
        if pk not in by_arm_tier:
            by_arm_tier[pk] = []
        by_arm_tier[pk].append(r)
        if pk not in w0_map:
            w0_map[pk] = _e8_val(r, "w0_e8", "w0_usd")

    if expected_portfolios:
        for arm, tier, w0_val in expected_portfolios:
            pk = (str(arm), str(tier))
            if pk not in w0_map:
                w0_map[pk] = int(w0_val)
                by_arm_tier[pk] = []

    ports: list[tuple[str, str, int, list[tuple[Any, ...]], list[tuple[Any, ...]]]] = []
    for arm, tier in sorted(w0_map):
        w0_e8 = int(w0_map[(arm, tier)])
        items: list[tuple[Any, ...]] = []
        for r in by_arm_tier[(arm, tier)]:
            epx_e8 = int(r["entry_px_e8"])
            qty_orig = int(r["qty_e8"])
            rem_q_orig = int(r.get("rem_qty_e8", qty_orig))
            not_orig = _e8_val(r, "notional_e8", "notional_usd") or notional_e8(epx_e8, qty_orig)
            rem_not_orig = _e8_val(r, "rem_notional_e8", "rem_notional_usd") or notional_e8(epx_e8, rem_q_orig)
            fee_in_orig = _e8_val(r, "fee_in_e8", "fee_in_usd")
            rem_fee_in_orig = _e8_val(r, "rem_fee_in_e8", "rem_fee_in_usd")
            if rem_fee_in_orig == 0 and fee_in_orig != 0:
                rem_fee_in_orig = fee_in_orig
            pp_orig = _e8_val(r, "prior_partial_net_e8", "prior_partial_net_usd")
            real_orig = _e8_val(r, "real_e8", "real_usd")
            open_orig = _e8_val(r, "open_e8", "open_usd")
            gross_orig = _e8_val(r, "gross_e8")
            fee_out_orig = _e8_val(r, "fee_out_e8")
            fund_orig = _e8_val(r, "funding_e8", "funding_usd")
            c_orig = _e8_val(r, "effective_clip_e8")
            if c_orig <= 0:
                w_op_rec = _e8_val(r, "w_op_e8") or w0_e8
                c_orig = eff_clip_e8(w_op_rec)
            c_orig = max(1, c_orig)
            sym = str(r["symbol"])
            items.append(
                (
                    str(r["uid"]),
                    sym,
                    sym_px_e8_grid.get(sym),
                    _side_sign(r),
                    epx_e8,
                    qty_orig,
                    rem_q_orig,
                    not_orig,
                    rem_not_orig,
                    fee_in_orig,
                    rem_fee_in_orig,
                    pp_orig,
                    real_orig,
                    open_orig,
                    gross_orig,
                    fee_out_orig,
                    fund_orig,
                    c_orig,
                    int(r["first_fill_ts_ns"]),
                    int(r["close_ts_ns"]),
                    bool(r.get("is_open", False)),
                    str(r.get("kind", "")),
                    r,
                )
            )
        open_ordered = sorted(items, key=lambda x: (x[18], x[19], x[0]))
        close_ordered = sorted([x for x in items if not x[20]], key=lambda x: (x[19], x[0]))
        ports.append((arm, tier, w0_e8, open_ordered, close_ordered))
    return {"w0_map": w0_map, "ports": ports}


def _unitprune_item_qualifies(
    item: tuple[_ActivePos, int, int, int, int],
    cap_mode: str,
    w_op_now: int,
    theta_ppm: int,
    self_funded: bool,
    free_gain_e8: int,
) -> bool:
    ap_i, _, _, cost_i, _ = item
    if not unitprune_fits_cap(cap_mode, cost_i, ap_i.rem_not_s, w_op_now, theta_ppm):
        return False
    if self_funded and cost_i > free_gain_e8:
        return False
    return True


def simulate_arm_on_cut(
    arm_spec: dict[str, Any],
    recs: list[dict[str, Any]],
    cut_ctx: dict[str, Any],
    exit_fee_bps_scaled: int,
    compounded: bool = False,
    expected_portfolios: list[tuple[str, str, int]] | None = None,
    prepared_cohort: dict[str, Any] | None = None,
    collect_diagnostics: bool = False,
    trace_uids: set[str] | None = None,
) -> dict[str, Any]:
    """Simulate CycleFlush V1 or UnitPrune over precomputed 1m grid with exact E8 zero-drift."""
    start_ns = int(cut_ctx["start_ns"])
    seal_ts_ns = int(cut_ctx.get("seal_ts_ns") if cut_ctx.get("seal_ts_ns") is not None else cut_ctx["seal_ts"])
    grid: list[int] = cut_ctx["grid"]
    ng: int = int(cut_ctx["ng"])
    sym_px_e8_grid: dict[str, list[int]] = cut_ctx["sym_px_e8_grid"]
    sym_fund_rows: dict[str, list[tuple[int, float, int]]] = (
        cut_ctx.get("sym_fund_rows") or cut_ctx.get("fund_e8_by_sym") or {}
    )
    sym_fund_ts: dict[str, list[int]] = (
        cut_ctx.get("sym_fund_ts") or cut_ctx.get("fund_ts_by_sym") or {}
    )
    cycle_start_map: dict[tuple[str, str], int] = cut_ctx.get("cycle_start_by_arm_tier") or {}

    engine = str(arm_spec["engine"])
    no_vault = bool(arm_spec["no_vault"])
    exit_fee_scaled = int(exit_fee_bps_scaled)

    prep = prepared_cohort if prepared_cohort is not None else _build_prepared_cohort(recs, sym_px_e8_grid, expected_portfolios)
    w0_map = prep["w0_map"]
    if not w0_map:
        return {
            "recs": list(recs),
            "portfolios": [],
            "agg_pnl_curve_usd": [0.0] * ng,
            "w0_sum_e8": 0,
            "w0_sum_usd": 0.0,
            "real_e8": 0,
            "open_e8": 0,
            "mtm_e8": 0,
            "real_usd": 0.0,
            "open_usd": 0.0,
            "mtm_usd": 0.0,
            "vault_locked_e8": 0,
            "max_abs_drift_e8": 0,
            "max_dd_pct": 0.0,
            "max_dd_usd": 0.0,
            "worst_port_dd_pct": 0.0,
            "mtm_pct": 0.0,
            "calmar": 0.0,
            "unit_prunes_count": 0,
            "cycle_flushes_count": 0,
            "hol_blocked_ns": 0,
            "payback_locked_ns": 0,
            "hol_blocked_hours": 0.0,
            "payback_locked_hours": 0.0,
            "sum_orig_eff_clip_e8": 0,
            "sum_scaled_eff_clip_e8": 0,
            "slot_ns": 0,
            "flush_details_by_uid": {},
            "trace_by_uid": {},
        }

    if engine == "UNIT_PRUNE":
        cap_mode = str(arm_spec["cap_mode"])
        lo_ppm = int(arm_spec["lo_ppm"])
        hi_ppm = int(arm_spec["hi_ppm"])
        t_start_ns = int(arm_spec["t_start_h"]) * NS_PER_HOUR
        ramp_kind = str(arm_spec["ramp"])
        fifo_mode = str(arm_spec["fifo_mode"])
        m_bps = int(arm_spec["m_bps"])
        min_red_bps = int(arm_spec["min_red_bps"])
        pause_liq = bool(arm_spec["pause_liq"])
        self_funded = bool(arm_spec["self_funded"])
    else:
        cap_mode = ""
        lo_ppm = hi_ppm = t_start_ns = m_bps = min_red_bps = 0
        ramp_kind = fifo_mode = ""
        pause_liq = self_funded = False

    agg_pnl_curve_usd = [0.0] * ng
    portfolios_out: list[dict[str, Any]] = []
    final_rec_by_uid: dict[str, dict[str, Any]] = {}
    flush_details_by_uid: dict[str, dict[str, Any]] = {}
    trace_by_uid: dict[str, dict[str, Any]] = {}
    if trace_uids:
        for tuid in trace_uids:
            trace_by_uid[tuid] = {
                "pulses_total": 0,
                "pulses_age_lt_tstart": 0,
                "pulses_not_red_or_baby": 0,
                "pulses_prune_debt_locked": 0,
                "pulses_liq_debt_locked": 0,
                "pulses_below_min_red": 0,
                "pulses_over_ramp_theta_within_hi": 0,
                "pulses_over_hi_cap": 0,
                "pulses_fifo_behind_other": 0,
                "pulses_self_funded_blocked": 0,
                "fifo_blocking_uids": set(),
                "pct_precio_at_tstart": None,
                "min_pct_precio_post_tstart": None,
                "max_pct_precio_post_tstart": None,
                "max_prune_debt_usd": 0.0,
                "max_liq_debt_usd": 0.0,
            }

    global_max_abs_drift_e8 = 0
    total_w0_e8 = 0
    total_real_e8 = 0
    total_open_e8 = 0
    total_vault_locked_e8 = 0
    total_unit_prunes = 0
    total_cycle_flushes = 0
    total_hol_blocked_ns = 0
    total_payback_locked_ns = 0
    worst_port_dd_pct = 0.0
    sum_orig_eff_clip_e8 = 0
    sum_scaled_eff_clip_e8 = 0
    total_slot_ns = 0

    for arm, tier, w0_e8, open_ordered, close_ordered in prep["ports"]:
        total_w0_e8 += w0_e8
        n_open_items = len(open_ordered)
        n_close_items = len(close_ordered)
        entered_idx = 0
        close_idx = 0

        if engine == "UNIT_PRUNE":
            ledger = UnitPruneLedgerE8(
                w0_e8=w0_e8,
                wallet_e8=w0_e8,
                vault_locked_e8=0,
                realized_net_e8=0,
                no_vault=no_vault,
                pause_liq=pause_liq,
                m_bps=m_bps,
                self_funded=self_funded,
            )
            wallet_e8 = w0_e8
            vault_locked_e8 = 0
            realized_net_e8 = 0
            w_op_e8 = w0_e8
            cycle_start_ts_ns = start_ns
            phase = "UNIT_PRUNE"
            cycle_op_gain_e8 = 0
            liq_debt_e8 = 0
            cycle_flushes_count = 0
        else:
            ledger = None  # type: ignore[assignment]
            wallet_e8 = w0_e8
            vault_locked_e8 = 0
            realized_net_e8 = 0
            w_op_e8 = w0_e8
            cycle_start_ts_ns = int(cycle_start_map.get((arm, tier), start_ns))
            phase = "LOCKED_24H"
            cycle_op_gain_e8 = 0
            liq_debt_e8 = 0
            cycle_flushes_count = 0

        active: dict[str, _ActivePos] = {}
        closed_by_engine: set[str] = set()
        port_final_recs: list[dict[str, Any]] = []

        hol_blocked_ns = 0
        payback_locked_ns = 0
        port_peak_e8 = w0_e8
        port_max_dd_pct = 0.0
        port_max_abs_drift_e8 = 0
        prev_ts_p = grid[0] if grid else start_ns

        def _make_active_entry(it: tuple[Any, ...]) -> _ActivePos:
            c_orig = it[17]
            if not compounded:
                return _ActivePos(
                    it[0], it[1], it[2], it[3], it[4], c_orig, c_orig,
                    it[5], it[6], it[7], it[8], it[9], it[10], it[11],
                    it[12], it[13], it[14], it[15], it[16], it[18], it[19],
                    it[20], it[21], it[22], None,
                )
            w_now = ledger.w_op_e8() if ledger is not None else (wallet_e8 if wallet_e8 > 0 else 0)
            c_eff_now = (w_now * CLIP_NUM) // CLIP_DEN if w_now > 0 else 0
            if c_eff_now < 1:
                c_eff_now = 1
            if c_eff_now == c_orig:
                return _ActivePos(
                    it[0], it[1], it[2], it[3], it[4], c_orig, c_orig,
                    it[5], it[6], it[7], it[8], it[9], it[10], it[11],
                    it[12], it[13], it[14], it[15], it[16], it[18], it[19],
                    it[20], it[21], it[22], None,
                )
            (
                qty_s, rem_q_s, not_s, rem_not_s, fee_in_s, rem_fee_in_s,
                pp_s, fee_out_s, fund_s, gross_s, real_s, open_s, _,
            ) = _scale_core_e8(
                it[21], it[5], it[6], it[7], it[8], it[9], it[10],
                it[11], it[15], it[16], it[14], it[12], it[13], it[12] + it[13],
                c_eff_now, c_orig,
            )
            return _ActivePos(
                it[0], it[1], it[2], it[3], it[4], c_orig, c_eff_now,
                qty_s, rem_q_s, not_s, rem_not_s, fee_in_s, rem_fee_in_s,
                pp_s, real_s, open_s, gross_s, fee_out_s, fund_s,
                it[18], it[19], it[20], it[21], it[22], None,
            )

        for gi in range(ng):
            ts_p = grid[gi]
            dt_ns = ts_p - prev_ts_p
            if dt_ns < 0:
                dt_ns = 0
            prev_ts_p = ts_p

            while True:
                can_open = entered_idx < n_open_items and open_ordered[entered_idx][18] <= ts_p
                can_close = close_idx < n_close_items and close_ordered[close_idx][19] <= ts_p
                if not can_open and not can_close:
                    break
                if can_close and (
                    not can_open
                    or close_ordered[close_idx][19] < open_ordered[entered_idx][18]
                    or (
                        close_ordered[close_idx][19] == open_ordered[entered_idx][18]
                        and close_ordered[close_idx][0] in active
                    )
                ):
                    it_c = close_ordered[close_idx]
                    close_idx += 1
                    uid_c = it_c[0]
                    ap_c = active.pop(uid_c, None)
                    if uid_c in closed_by_engine:
                        continue
                    if ap_c is None:
                        ap_c = _make_active_entry(it_c)
                    delta_e8 = ap_c.real_s
                    pp_s = ap_c.pp_s
                    kind_c = ap_c.kind_orig
                    if ledger is not None:
                        ledger.apply_non_unitprune_close(kind_c, delta_e8, ap_c.close_ts_ns, pp_s)
                        if ledger.max_abs_drift_e8 > port_max_abs_drift_e8:
                            port_max_abs_drift_e8 = ledger.max_abs_drift_e8
                    else:
                        wallet_e8 += delta_e8
                        realized_net_e8 += delta_e8
                        if kind_c == "IsolatedLiquidation" and delta_e8 < 0:
                            if pp_s > 0:
                                cycle_op_gain_e8 += pp_s
                                rem_d = delta_e8 - pp_s
                                if rem_d < 0:
                                    liq_debt_e8 += -rem_d
                                else:
                                    cycle_op_gain_e8 += rem_d
                            else:
                                liq_debt_e8 += -delta_e8
                        else:
                            cycle_op_gain_e8 += delta_e8
                        w_op_e8 = wallet_e8 if wallet_e8 > 0 else 0
                        d_ev = (wallet_e8 + vault_locked_e8 - w0_e8) - realized_net_e8
                        if abs(d_ev) > port_max_abs_drift_e8:
                            port_max_abs_drift_e8 = abs(d_ev)
                        assert d_ev == 0, f"Trade close drift_e8={d_ev} on {arm} {tier} {uid_c}"

                    rec_done = (
                        _scale_record_e8(ap_c.orig_rec, ap_c.c_eff_now, ap_c.c_orig)
                        if (compounded and ap_c.c_eff_now != ap_c.c_orig)
                        else ap_c.orig_rec
                    )
                    final_rec_by_uid[uid_c] = rec_done
                    port_final_recs.append(rec_done)
                else:
                    it_o = open_ordered[entered_idx]
                    entered_idx += 1
                    uid_o = it_o[0]
                    if uid_o not in closed_by_engine:
                        active[uid_o] = _make_active_entry(it_o)

            open_upnl_e8 = 0
            total_reds = 0
            babies_spared = 0
            l_mat_e8 = 0
            mature_reds: list[tuple[_ActivePos, int, int, int, int]] = []
            mature_by_uid: dict[str, tuple[_ActivePos, int, int, int, int]] = {}
            is_seal_pulse = ts_p == seal_ts_ns

            for ap in active.values():
                sgn = ap.side_sign
                epx_e8 = ap.epx_e8
                rem_q_s = ap.rem_q_s
                px_arr = ap.px_arr
                if is_seal_pulse and ap.is_open_orig:
                    fb_px = px_arr[gi] if px_arr is not None and px_arr[gi] > 0 else epx_e8
                    xpx_raw = int(ap.orig_rec.get("exit_px_e8", 0) or 0)
                    mpx_e8 = xpx_raw if xpx_raw > 0 else fb_px
                    upnl_e8 = ap.open_s
                    cost_e8 = -upnl_e8 if upnl_e8 < 0 else 0
                else:
                    mpx_e8 = px_arr[gi] if px_arr is not None and px_arr[gi] > 0 else epx_e8
                    if mpx_e8 == ap.last_mpx:
                        upnl_e8 = ap.last_upnl
                        cost_e8 = ap.last_cost
                    else:
                        if epx_e8 > 0 and mpx_e8 > 0 and rem_q_s > 0:
                            raw_g = (mpx_e8 - epx_e8) * rem_q_s if sgn > 0 else (epx_e8 - mpx_e8) * rem_q_s
                            g_pos = (raw_g // E8) if raw_g >= 0 else -((-raw_g) // E8)
                            ex_not = (mpx_e8 * rem_q_s) // E8
                            tk_fee = ((ex_not * TAKER_FEE_BPS_SCALED + 99_999_999) // 100_000_000) if ex_not > 0 else 0
                            upnl_e8 = g_pos - tk_fee
                            cost_e8 = -upnl_e8 if upnl_e8 < 0 else 0
                        else:
                            upnl_e8 = 0
                            cost_e8 = 0
                        ap.last_mpx = mpx_e8
                        ap.last_upnl = upnl_e8
                        ap.last_cost = cost_e8

                open_upnl_e8 += upnl_e8
                if upnl_e8 < 0:
                    total_reds += 1
                    age_ns = ts_p - ap.open_ts_ns
                    if age_ns < 0:
                        age_ns = 0
                    rem_not_s = ap.rem_not_s
                    if age_ns < BABY_IMMUNITY_MAX_AGE_NS and rem_not_s > 0 and (float(upnl_e8) / float(rem_not_s)) * 10_000.0 > BABY_IMMUNITY_MIN_UPNL_BPS:
                        babies_spared += 1
                    else:
                        tup = (ap, mpx_e8, upnl_e8, cost_e8, age_ns)
                        mature_reds.append(tup)
                        if trace_uids:
                            mature_by_uid[ap.uid] = tup
                        l_mat_e8 += cost_e8

            if ledger is not None:
                chosen: tuple[_ActivePos, int, int, int, int] | None = None
                locked_reason = ""
                if not ledger.can_prune():
                    payback_locked_ns += dt_ns
                    ledger.wait_start_ts_ns = None
                    locked_reason = "liq_debt" if (pause_liq and ledger.liq_debt_e8 > 0) else "prune_debt"
                elif not mature_reds:
                    ledger.wait_start_ts_ns = None
                else:
                    aged_reds = [item for item in mature_reds if item[4] >= t_start_ns]
                    if not aged_reds:
                        ledger.wait_start_ts_ns = None
                    else:
                        if min_red_bps > 0:
                            cand_reds = [
                                item
                                for item in aged_reds
                                if item[0].rem_not_s > 0
                                and (item[3] * FEE_BPS_SCALE) >= (item[0].rem_not_s * min_red_bps)
                            ]
                        else:
                            cand_reds = aged_reds

                        if not cand_reds:
                            ledger.wait_start_ts_ns = None
                        else:
                            if ledger.wait_start_ts_ns is None:
                                ledger.wait_start_ts_ns = ts_p
                            delta_ns = ts_p - ledger.wait_start_ts_ns
                            if delta_ns < 0:
                                delta_ns = 0
                            theta_ppm = unitprune_theta_ppm(ramp_kind, lo_ppm, hi_ppm, delta_ns)
                            w_op_now = ledger.w_op_e8()
                            if len(cand_reds) > 1:
                                cand_reds.sort(key=lambda item: item[0].sort_key)

                            free_g_now = ledger.free_gain_e8
                            is_price_mode = cap_mode == "price"
                            if fifo_mode == "strict":
                                ap0, _, _, c0, _ = cand_reds[0]
                                denom0 = ap0.rem_not_s if is_price_mode else w_op_now
                                if denom0 > 0 and (c0 * PPM_SCALE) <= (denom0 * theta_ppm) and not (self_funded and c0 > free_g_now):
                                    chosen = cand_reds[0]
                                else:
                                    for it in cand_reds[1:]:
                                        api, _, _, ci, _ = it
                                        di = api.rem_not_s if is_price_mode else w_op_now
                                        if di > 0 and (ci * PPM_SCALE) <= (di * theta_ppm) and not (self_funded and ci > free_g_now):
                                            hol_blocked_ns += dt_ns
                                            break
                            else:
                                for it in cand_reds:
                                    api, _, _, ci, _ = it
                                    di = api.rem_not_s if is_price_mode else w_op_now
                                    if di > 0 and (ci * PPM_SCALE) <= (di * theta_ppm) and not (self_funded and ci > free_g_now):
                                        chosen = it
                                        break

                if trace_uids:
                    for tuid in trace_uids:
                        ap_t = active.get(tuid)
                        if ap_t is None:
                            continue
                        tr = trace_by_uid[tuid]
                        tr["pulses_total"] += 1
                        tr["max_prune_debt_usd"] = max(tr["max_prune_debt_usd"], ledger.prune_debt_e8 / float(E8))
                        tr["max_liq_debt_usd"] = max(tr["max_liq_debt_usd"], ledger.liq_debt_e8 / float(E8))
                        age_t = max(0, ts_p - ap_t.open_ts_ns)
                        tup_m = mature_by_uid.get(tuid)
                        if tup_m is not None and ap_t.rem_not_s > 0:
                            pct_p = (float(tup_m[3]) / float(ap_t.rem_not_s)) * 100.0
                            if age_t >= t_start_ns:
                                if tr["pct_precio_at_tstart"] is None:
                                    tr["pct_precio_at_tstart"] = pct_p
                                tr["min_pct_precio_post_tstart"] = pct_p if tr["min_pct_precio_post_tstart"] is None else min(tr["min_pct_precio_post_tstart"], pct_p)
                                tr["max_pct_precio_post_tstart"] = pct_p if tr["max_pct_precio_post_tstart"] is None else max(tr["max_pct_precio_post_tstart"], pct_p)
                        if age_t < t_start_ns:
                            tr["pulses_age_lt_tstart"] += 1
                        elif tup_m is None:
                            tr["pulses_not_red_or_baby"] += 1
                        elif locked_reason == "liq_debt":
                            tr["pulses_liq_debt_locked"] += 1
                        elif locked_reason == "prune_debt":
                            tr["pulses_prune_debt_locked"] += 1
                        elif ap_t.rem_not_s > 0 and (tup_m[3] * FEE_BPS_SCALE) < (ap_t.rem_not_s * min_red_bps):
                            tr["pulses_below_min_red"] += 1
                        else:
                            w_op_chk = ledger.w_op_e8()
                            if not unitprune_fits_cap(cap_mode, tup_m[3], ap_t.rem_not_s, w_op_chk, hi_ppm):
                                tr["pulses_over_hi_cap"] += 1
                            else:
                                d_chk = max(0, ts_p - (ledger.wait_start_ts_ns or ts_p))
                                th_chk = unitprune_theta_ppm(ramp_kind, lo_ppm, hi_ppm, d_chk)
                                if not unitprune_fits_cap(cap_mode, tup_m[3], ap_t.rem_not_s, w_op_chk, th_chk):
                                    tr["pulses_over_ramp_theta_within_hi"] += 1
                                elif self_funded and tup_m[3] > ledger.free_gain_e8:
                                    tr["pulses_self_funded_blocked"] += 1
                                elif chosen is not None and chosen[0].uid != tuid:
                                    tr["pulses_fifo_behind_other"] += 1
                                    tr["fifo_blocking_uids"].add(chosen[0].uid)

                if chosen is not None:
                    ap_c, mpx_c, upnl_c, _, _ = chosen
                    uid_c = ap_c.uid
                    sym_c = ap_c.sym
                    sgn_c = ap_c.side_sign
                    epx_c = ap_c.epx_e8
                    rem_q_c = ap_c.rem_q_s
                    g_c = gross_e8(sgn_c, epx_c, mpx_c, rem_q_c)
                    ex_not_c = notional_e8(mpx_c, rem_q_c)
                    f_out_c = leg_fee_e8(ex_not_c, exit_fee_scaled)
                    acc_f_c = _funding_in_window_e8(
                        sgn_c,
                        rem_q_c,
                        sym_fund_rows.get(sym_c, []),
                        sym_fund_ts.get(sym_c, []),
                        ap_c.open_ts_ns,
                        ts_p,
                        mpx_c,
                    )
                    leg_net_c = g_c - ap_c.rem_fee_in_s - f_out_c - acc_f_c
                    pp_c = ap_c.pp_s
                    total_net_c = pp_c + leg_net_c

                    ledger.apply_unit_prune(leg_net_c, pp_c, ts_p)
                    if ledger.max_abs_drift_e8 > port_max_abs_drift_e8:
                        port_max_abs_drift_e8 = ledger.max_abs_drift_e8

                    active.pop(uid_c, None)
                    closed_by_engine.add(uid_c)
                    open_upnl_e8 -= upnl_c

                    upd = _clone_updated_rec(
                        ap_c.orig_rec,
                        kind="PruneUnit",
                        is_open=False,
                        close_ts_ns=ts_p,
                        hold_ns=max(0, ts_p - ap_c.open_ts_ns),
                        exit_px_e8=mpx_c,
                        gross_val_e8=g_c,
                        fee_out_val_e8=f_out_c,
                        funding_val_e8=acc_f_c,
                        real_val_e8=total_net_c,
                        open_val_e8=0,
                        prune_rule="UnitPrune",
                    )
                    _apply_scaled_rec_fields(
                        upd,
                        qty_s=ap_c.qty_s,
                        rem_q_s=rem_q_c,
                        not_s=ap_c.not_s,
                        rem_not_s=ap_c.rem_not_s,
                        fee_in_s=ap_c.fee_in_s,
                        rem_fee_in_s=ap_c.rem_fee_in_s,
                        pp_s=pp_c,
                        c_eff_now=ap_c.c_eff_now,
                        c_orig=ap_c.c_orig,
                    )
                    final_rec_by_uid[uid_c] = upd
                    port_final_recs.append(upd)

                if gi == ng - 1:
                    for ap_rem in active.values():
                        rem_real = ap_rem.real_s
                        if rem_real != 0:
                            ledger.apply_non_unitprune_close("OpenRealized", rem_real, seal_ts_ns, 0)
                            if ledger.max_abs_drift_e8 > port_max_abs_drift_e8:
                                port_max_abs_drift_e8 = ledger.max_abs_drift_e8

                cur_eq_e8 = ledger.wallet_e8 + ledger.vault_locked_e8 + open_upnl_e8
            else:
                elapsed_ns = ts_p - cycle_start_ts_ns
                if elapsed_ns < 0:
                    elapsed_ns = 0
                if elapsed_ns < LOCKED_24H_NS:
                    phase = "LOCKED_24H"
                else:
                    phase = "WATCHING"
                    if not (total_reds > 0 and not mature_reds):
                        tb = theta_v1_bps(elapsed_ns)
                        if (
                            tb is not None
                            and cycle_op_gain_e8 >= g_min_e8(w_op_e8)
                            and ratio_within_theta_bps(l_mat_e8, cycle_op_gain_e8, tb)
                        ):
                            g_cyc_snap = cycle_op_gain_e8
                            l_mat_snap = l_mat_e8
                            r_c_bps_snap = ratio_bps_ceil(l_mat_snap, g_cyc_snap)
                            r_c_pct_snap = ratio_pct_f64(l_mat_snap, g_cyc_snap)
                            reds_n_snap = len(mature_reds)

                            flush_realized_net_e8 = 0
                            for ap_f, mpx_f, upnl_f, _, _ in mature_reds:
                                uid_f = ap_f.uid
                                sym_f = ap_f.sym
                                sgn_f = ap_f.side_sign
                                epx_f = ap_f.epx_e8
                                rem_q_f = ap_f.rem_q_s
                                g_f = gross_e8(sgn_f, epx_f, mpx_f, rem_q_f)
                                ex_not_f = notional_e8(mpx_f, rem_q_f)
                                f_out_f = leg_fee_e8(ex_not_f, exit_fee_scaled)
                                acc_f_f = _funding_in_window_e8(
                                    sgn_f,
                                    rem_q_f,
                                    sym_fund_rows.get(sym_f, []),
                                    sym_fund_ts.get(sym_f, []),
                                    ap_f.open_ts_ns,
                                    ts_p,
                                    mpx_f,
                                )
                                leg_net_f = g_f - ap_f.rem_fee_in_s - f_out_f - acc_f_f
                                pp_f = ap_f.pp_s
                                if pp_f != 0:
                                    cycle_op_gain_e8 += pp_f
                                    wallet_e8 += pp_f
                                    realized_net_e8 += pp_f
                                flush_realized_net_e8 += leg_net_f
                                total_net_f = pp_f + leg_net_f

                                active.pop(uid_f, None)
                                closed_by_engine.add(uid_f)
                                open_upnl_e8 -= upnl_f

                                if collect_diagnostics:
                                    flush_details_by_uid[uid_f] = {
                                        "flush_ts_ns": int(ts_p),
                                        "elapsed_cycle_h": float(elapsed_ns) / float(NS_PER_HOUR),
                                        "g_cycle_e8": int(g_cyc_snap),
                                        "l_mat_e8": int(l_mat_snap),
                                        "r_c_bps": r_c_bps_snap,
                                        "r_c_pct": float(r_c_pct_snap),
                                        "theta_bps": int(tb),
                                        "reds_closed": int(reds_n_snap),
                                        "babies_spared": int(babies_spared),
                                    }

                                upd_f = _clone_updated_rec(
                                    ap_f.orig_rec,
                                    kind="CycleFlushV1",
                                    is_open=False,
                                    close_ts_ns=ts_p,
                                    hold_ns=max(0, ts_p - ap_f.open_ts_ns),
                                    exit_px_e8=mpx_f,
                                    gross_val_e8=g_f,
                                    fee_out_val_e8=f_out_f,
                                    funding_val_e8=acc_f_f,
                                    real_val_e8=total_net_f,
                                    open_val_e8=0,
                                    prune_rule="CycleFlushV1",
                                )
                                _apply_scaled_rec_fields(
                                    upd_f,
                                    qty_s=ap_f.qty_s,
                                    rem_q_s=rem_q_f,
                                    not_s=ap_f.not_s,
                                    rem_not_s=ap_f.rem_not_s,
                                    fee_in_s=ap_f.fee_in_s,
                                    rem_fee_in_s=ap_f.rem_fee_in_s,
                                    pp_s=pp_f,
                                    c_eff_now=ap_f.c_eff_now,
                                    c_orig=ap_f.c_orig,
                                )
                                final_rec_by_uid[uid_f] = upd_f
                                port_final_recs.append(upd_f)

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
                            vt_e8 = 0 if no_vault else int(cset["vault_transfer_e8"])
                            if not no_vault and op_after_flush_e8 < w0_e8:
                                assert vt_e8 == 0, f"HWM violation: op_after_flush={op_after_flush_e8} < w0={w0_e8}, vt={vt_e8}"
                            wallet_e8 -= vt_e8
                            vault_locked_e8 += vt_e8
                            w_op_e8 = wallet_e8 if wallet_e8 > 0 else 0
                            liq_debt_e8 = int(cset["liq_debt_after_e8"])
                            d_fl = (wallet_e8 + vault_locked_e8 - w0_e8) - realized_net_e8
                            if abs(d_fl) > port_max_abs_drift_e8:
                                port_max_abs_drift_e8 = abs(d_fl)
                            assert d_fl == 0, f"Flush drift_e8={d_fl} on {arm} {tier}"
                            if no_vault:
                                assert vault_locked_e8 == 0, f"no_vault violated: vault_locked_e8={vault_locked_e8}"
                            cycle_op_gain_e8 = 0
                            cycle_start_ts_ns = ts_p
                            phase = "LOCKED_24H"
                            cycle_flushes_count += 1

                if gi == ng - 1:
                    for ap_rem in active.values():
                        rem_real = ap_rem.real_s
                        if rem_real != 0:
                            wallet_e8 += rem_real
                            realized_net_e8 += rem_real
                            cycle_op_gain_e8 += rem_real
                            w_op_e8 = wallet_e8 if wallet_e8 > 0 else 0
                            d_rem = (wallet_e8 + vault_locked_e8 - w0_e8) - realized_net_e8
                            if abs(d_rem) > port_max_abs_drift_e8:
                                port_max_abs_drift_e8 = abs(d_rem)
                            assert d_rem == 0, f"OpenRealized drift_e8={d_rem} on {arm} {tier}"

                cur_eq_e8 = wallet_e8 + vault_locked_e8 + open_upnl_e8

            cur_pnl_e8 = cur_eq_e8 - w0_e8
            agg_pnl_curve_usd[gi] += float(cur_pnl_e8) / float(E8)
            if cur_eq_e8 > port_peak_e8:
                port_peak_e8 = cur_eq_e8
            if port_peak_e8 > 0:
                dd_p = float(port_peak_e8 - cur_eq_e8) / float(port_peak_e8) * 100.0
                if dd_p > port_max_dd_pct:
                    port_max_dd_pct = dd_p

        for uid_a, ap_a in active.items():
            assert ap_a.is_open_orig, f"Closed trade {uid_a} remained active past seal on {arm} {tier}"
            rec_open = (
                _scale_record_e8(ap_a.orig_rec, ap_a.c_eff_now, ap_a.c_orig)
                if (compounded and ap_a.c_eff_now != ap_a.c_orig)
                else ap_a.orig_rec
            )
            final_rec_by_uid[uid_a] = rec_open
            port_final_recs.append(rec_open)

        if ledger is not None:
            ledger.check_drift()
            if ledger.max_abs_drift_e8 > port_max_abs_drift_e8:
                port_max_abs_drift_e8 = ledger.max_abs_drift_e8
            p_wallet_e8 = ledger.wallet_e8
            p_vault_e8 = ledger.vault_locked_e8
            p_real_e8 = ledger.realized_net_e8
            p_liq_debt_e8 = ledger.liq_debt_e8
            p_prune_debt_e8 = ledger.prune_debt_e8
            p_free_gain_e8 = ledger.free_gain_e8
            p_unit_prunes = ledger.unit_prunes_count
            p_flushes = 0
        else:
            d_fin = (wallet_e8 + vault_locked_e8 - w0_e8) - realized_net_e8
            if abs(d_fin) > port_max_abs_drift_e8:
                port_max_abs_drift_e8 = abs(d_fin)
            assert d_fin == 0, f"Final drift_e8={d_fin} on {arm} {tier}"
            if no_vault:
                assert vault_locked_e8 == 0, f"no_vault violated: vault_locked_e8={vault_locked_e8}"
            p_wallet_e8 = wallet_e8
            p_vault_e8 = vault_locked_e8
            p_real_e8 = realized_net_e8
            p_liq_debt_e8 = liq_debt_e8
            p_prune_debt_e8 = 0
            p_free_gain_e8 = 0
            p_unit_prunes = 0
            p_flushes = cycle_flushes_count

        port_sum_real = sum(int(r["real_e8"]) if "real_e8" in r else int(round(float(r["real_usd"]) * E8)) for r in port_final_recs)
        port_sum_open = sum(int(r["open_e8"]) if "open_e8" in r else int(round(float(r["open_usd"]) * E8)) for r in port_final_recs)
        assert port_sum_real == p_real_e8, (
            f"sum(real_e8)={port_sum_real} != portfolio realized_net_e8={p_real_e8} on {arm} {tier}"
        )

        if port_max_abs_drift_e8 > global_max_abs_drift_e8:
            global_max_abs_drift_e8 = port_max_abs_drift_e8
        total_real_e8 += p_real_e8
        total_open_e8 += port_sum_open
        total_vault_locked_e8 += p_vault_e8
        total_unit_prunes += p_unit_prunes
        total_cycle_flushes += p_flushes
        total_hol_blocked_ns += hol_blocked_ns
        total_payback_locked_ns += payback_locked_ns
        if port_max_dd_pct > worst_port_dd_pct:
            worst_port_dd_pct = port_max_dd_pct

        portfolios_out.append(
            {
                "arm": arm,
                "tier": tier,
                "w0_e8": w0_e8,
                "wallet_e8": p_wallet_e8,
                "w_op_e8": max(0, p_wallet_e8),
                "vault_locked_e8": p_vault_e8,
                "realized_net_e8": p_real_e8,
                "open_upnl_e8": port_sum_open,
                "equity_mtm_e8": p_wallet_e8 + p_vault_e8 + port_sum_open,
                "liq_debt_e8": p_liq_debt_e8,
                "prune_debt_e8": p_prune_debt_e8,
                "free_gain_e8": p_free_gain_e8,
                "unit_prunes_count": p_unit_prunes,
                "cycle_flushes_count": p_flushes,
                "hol_blocked_ns": hol_blocked_ns,
                "payback_locked_ns": payback_locked_ns,
                "hol_blocked_hours": float(hol_blocked_ns) / float(NS_PER_HOUR),
                "payback_locked_hours": float(payback_locked_ns) / float(NS_PER_HOUR),
                "max_dd_pct": port_max_dd_pct,
                "max_abs_drift_e8": port_max_abs_drift_e8,
                "phase": phase,
            }
        )

    final_recs: list[dict[str, Any]] = []
    for r in recs:
        uid = str(r["uid"])
        fr = final_rec_by_uid[uid]
        final_recs.append(fr)
        c_scaled = int(fr.get("effective_clip_e8") or 0)
        c_orig_val = int(fr.get("orig_eff_clip_e8") or c_scaled or eff_clip_e8(_e8_val(fr, "w0_e8", "w0_usd")))
        sum_orig_eff_clip_e8 += c_orig_val
        sum_scaled_eff_clip_e8 += c_scaled if c_scaled > 0 else c_orig_val
        total_slot_ns += int(fr.get("hold_ns", max(0, int(fr["close_ts_ns"]) - int(fr["first_fill_ts_ns"]))))

    assert sum(int(r["real_e8"]) for r in final_recs) == total_real_e8
    assert global_max_abs_drift_e8 == 0
    if no_vault:
        assert total_vault_locked_e8 == 0

    w0_sum_usd = float(total_w0_e8) / float(E8)
    agg_peak = w0_sum_usd
    agg_dd_usd = 0.0
    agg_dd_pct = 0.0
    for pnl_u in agg_pnl_curve_usd:
        eq_u = w0_sum_usd + pnl_u
        if eq_u > agg_peak:
            agg_peak = eq_u
        du = agg_peak - eq_u
        if du > agg_dd_usd:
            agg_dd_usd = du
        if agg_peak > 0.0:
            dp = (du / agg_peak) * 100.0
            if dp > agg_dd_pct:
                agg_dd_pct = dp

    mtm_e8 = total_real_e8 + total_open_e8
    real_usd = float(total_real_e8) / float(E8)
    open_usd = float(total_open_e8) / float(E8)
    mtm_usd = float(mtm_e8) / float(E8)
    mtm_pct = (100.0 * mtm_usd / w0_sum_usd) if w0_sum_usd > 0.0 else 0.0
    calmar = (mtm_pct / agg_dd_pct) if agg_dd_pct > 0.0 else 0.0

    for tr in trace_by_uid.values():
        tr["fifo_blocking_uids"] = sorted(tr["fifo_blocking_uids"])

    return {
        "recs": final_recs,
        "portfolios": portfolios_out,
        "agg_pnl_curve_usd": agg_pnl_curve_usd,
        "w0_sum_e8": total_w0_e8,
        "w0_sum_usd": w0_sum_usd,
        "real_e8": total_real_e8,
        "open_e8": total_open_e8,
        "mtm_e8": mtm_e8,
        "real_usd": real_usd,
        "open_usd": open_usd,
        "mtm_usd": mtm_usd,
        "vault_locked_e8": total_vault_locked_e8,
        "max_abs_drift_e8": global_max_abs_drift_e8,
        "max_dd_pct": agg_dd_pct,
        "max_dd_usd": agg_dd_usd,
        "worst_port_dd_pct": worst_port_dd_pct,
        "mtm_pct": mtm_pct,
        "calmar": calmar,
        "unit_prunes_count": total_unit_prunes,
        "cycle_flushes_count": total_cycle_flushes,
        "hol_blocked_ns": total_hol_blocked_ns,
        "payback_locked_ns": total_payback_locked_ns,
        "hol_blocked_hours": float(total_hol_blocked_ns) / float(NS_PER_HOUR),
        "payback_locked_hours": float(total_payback_locked_ns) / float(NS_PER_HOUR),
        "sum_orig_eff_clip_e8": sum_orig_eff_clip_e8,
        "sum_scaled_eff_clip_e8": sum_scaled_eff_clip_e8,
        "slot_ns": total_slot_ns,
        "flush_details_by_uid": flush_details_by_uid,
        "trace_by_uid": trace_by_uid,
    }


# =============================================================================
# 7. Paired Statistics, LOSO, Cohort Metrics & Lab 2 Two-Stage Matrix Evaluator
# =============================================================================


def _stamp_cut_key(recs: list[dict[str, Any]], ck: str) -> list[dict[str, Any]]:
    return [{**r, "_cut_key": ck} for r in recs]


def _precompute_boot_matrix(
    recs: list[dict[str, Any]],
    boot_seed: int,
    boot_reps: int,
) -> tuple[list[tuple[str, int]], list[list[tuple[int, int]]], int] | None:
    if not recs or boot_reps <= 0:
        return None
    keys = sorted({(str(r["symbol"]), int(r["signal_ts_ns"]) // NS_PER_HOUR) for r in recs})
    n = len(keys)
    if n == 0:
        return None
    rng = random.Random(int(boot_seed))
    rr = rng.randrange
    n_reps = int(boot_reps)
    occ_by_idx: list[list[tuple[int, int]]] = [[] for _ in range(n)]
    for rep in range(n_reps):
        cnts = Counter(rr(n) for _ in range(n))
        for idx, cnt in cnts.items():
            occ_by_idx[idx].append((rep, cnt))
    return keys, occ_by_idx, n_reps


def compute_paired_stats_vs_bench(
    cand_recs: list[dict[str, Any]],
    bench_recs: list[dict[str, Any]],
    boot_cache_entry: tuple[Any, ...] | None = None,
    seed: int = BOOT_SEED,
    reps: int = BOOT_REPS,
) -> dict[str, Any]:
    """Compute paired (symbol, hour_bucket) 2,000-block bootstrap 95% CI & hourly NW t vs R0."""
    bench_by_key = {_rec_key(r): r for r in bench_recs}
    cand_by_key = {_rec_key(r): r for r in cand_recs}

    grouped_e8: dict[tuple[str, int], int] = {}
    hr_buckets_e8: dict[int, int] = defaultdict(int)

    for k, br in bench_by_key.items():
        cr = cand_by_key.get(k)
        b_net = int(br["net_e8"]) if "net_e8" in br else _e8_val(br, "net_e8", "net_usd")
        c_net = (int(cr["net_e8"]) if "net_e8" in cr else _e8_val(cr, "net_e8", "net_usd")) if cr is not None else 0
        delta_e8 = c_net - b_net
        hr = int(br["signal_ts_ns"]) // NS_PER_HOUR
        blk = (str(br["symbol"]), hr)
        grouped_e8[blk] = grouped_e8.get(blk, 0) + delta_e8
        hr_buckets_e8[hr] += delta_e8

    for k, cr in cand_by_key.items():
        if k in bench_by_key:
            continue
        c_net = int(cr["net_e8"]) if "net_e8" in cr else _e8_val(cr, "net_e8", "net_usd")
        hr = int(cr["signal_ts_ns"]) // NS_PER_HOUR
        blk = (str(cr["symbol"]), hr)
        grouped_e8[blk] = grouped_e8.get(blk, 0) + c_net
        hr_buckets_e8[hr] += c_net

    if reps <= 0:
        boot_mean = boot_lo = boot_hi = 0.0
    elif boot_cache_entry is not None and grouped_e8:
        exp_keys = boot_cache_entry[0]
        grouped_norm = {blk: v / float(E8) for blk, v in grouped_e8.items()}
        if len(grouped_norm) == len(exp_keys) and sorted(grouped_norm.keys()) == exp_keys:
            vals = [grouped_norm[k] for k in exp_keys]
            occ_by_idx = boot_cache_entry[1]
            n_reps = int(boot_cache_entry[2])
            totals = [0.0] * n_reps
            for idx, val in enumerate(vals):
                if val != 0.0:
                    for rep, cnt in occ_by_idx[idx]:
                        totals[rep] += val * float(cnt)
            totals.sort()
            boot_mean = sum(totals) / float(len(totals))
            boot_lo = totals[int(0.025 * (len(totals) - 1))]
            boot_hi = totals[int(0.975 * (len(totals) - 1))]
        else:
            sym_hr_deltas = [(f"{s}|{h:012d}", v / float(E8)) for (s, h), v in grouped_e8.items()]
            boot_mean, boot_lo, boot_hi = block_bootstrap_ci(sym_hr_deltas, seed=seed, reps=reps)
    else:
        sym_hr_deltas = [(f"{s}|{h:012d}", v / float(E8)) for (s, h), v in grouped_e8.items()]
        boot_mean, boot_lo, boot_hi = block_bootstrap_ci(sym_hr_deltas, seed=seed, reps=reps)

    if hr_buckets_e8:
        sorted_hrs = sorted(hr_buckets_e8.keys())
        min_hr = sorted_hrs[0]
        max_hr = sorted_hrs[-1]
        hourly_vals = [float(hr_buckets_e8[h]) / float(E8) for h in sorted_hrs]
    else:
        min_hr = max_hr = 0
        hourly_vals = []

    mu_nw, se_nw, t_nw, nw_lag = newey_west_t(hourly_vals)
    t_368 = t_crit_holm(M_CUM_PREV)
    t_382 = t_crit_holm(M_CUM_LAB2)

    return {
        "n_sym_hour_blocks": len(grouped_e8),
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
        "t_crit_368": t_368,
        "t_crit_382": t_382,
        "passes_t_crit_368": t_nw >= t_368,
        "passes_t_crit_382": t_nw >= t_382,
    }


def _zero_paired_stats() -> dict[str, Any]:
    return {
        "n_sym_hour_blocks": 0,
        "n_hour_buckets": 0,
        "hour_span": 0,
        "boot_mean_usd": 0.0,
        "boot_ci95_lo_usd": 0.0,
        "boot_ci95_hi_usd": 0.0,
        "boot_ci95_gt_zero": False,
        "nw_mean_usd_h": 0.0,
        "nw_se_usd_h": 0.0,
        "t_nw": 0.0,
        "nw_lag": 0,
        "t_crit_368": float(t_crit_holm(M_CUM_PREV)),
        "t_crit_382": float(t_crit_holm(M_CUM_LAB2)),
        "passes_t_crit_368": False,
        "passes_t_crit_382": False,
    }


def _summarize_slice_core(
    base_sub: list[dict[str, Any]],
    cand_sub: list[dict[str, Any]],
) -> dict[str, Any]:
    base_by_uid = {_rec_key(r): r for r in base_sub}
    cand_by_uid = {_rec_key(r): r for r in cand_sub}

    def _agg(rows: list[dict[str, Any]]) -> dict[str, Any]:
        tp_n = liq_n = stub_n = open_n = flush_n = unitprune_n = 0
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
            elif k in ("PruneUnit", "UnitPrune"):
                unitprune_n += 1
            elif k in ("CycleFlushV1", "CycleFlushV2", "CycleFlush"):
                flush_n += 1
            elif r.get("is_open", False):
                open_n += 1
        return {
            "n": len(rows),
            "tp_n": tp_n,
            "liq_n": liq_n,
            "stub_n": stub_n,
            "unitprune_n": unitprune_n,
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
    for uid, br in base_by_uid.items():
        if str(br.get("kind", "")) != "TakeProfitSv":
            continue
        cr = cand_by_uid.get(uid)
        if cr is None or str(cr.get("kind", "")) != "TakeProfitSv":
            tp_sac_cnt += 1

    base_tp_n = b_agg["tp_n"]
    return {
        "n": c_agg["n"],
        "base_n": b_agg["n"],
        "tp_n": c_agg["tp_n"],
        "base_tp_n": base_tp_n,
        "liq_n": c_agg["liq_n"],
        "base_liq_n": b_agg["liq_n"],
        "liqs_avoided": b_agg["liq_n"] - c_agg["liq_n"],
        "stub_n": c_agg["stub_n"],
        "unitprune_n": c_agg["unitprune_n"],
        "flush_n": c_agg["flush_n"],
        "open_n": c_agg["open_n"],
        "real_usd": c_agg["real_usd"],
        "mtm_usd": c_agg["mtm_usd"],
        "d_real_usd": float(c_agg["real_e8"] - b_agg["real_e8"]) / float(E8),
        "d_mtm_usd": float(c_agg["mtm_e8"] - b_agg["mtm_e8"]) / float(E8),
        "tp_sac_cnt": tp_sac_cnt,
        "tp_sac_pct": (100.0 * float(tp_sac_cnt) / float(base_tp_n)) if base_tp_n > 0 else 0.0,
        "slot_hours": c_agg["slot_hours"],
        "base_slot_hours": b_agg["slot_hours"],
        "slot_hours_freed": b_agg["slot_hours"] - c_agg["slot_hours"],
    }


def summarize_posthoc_loso_vs_bench(
    cand_recs: list[dict[str, Any]],
    bench_recs: list[dict[str, Any]],
) -> dict[str, Any]:
    bench_by_uid = {_rec_key(r): r for r in bench_recs}
    cand_by_uid = {_rec_key(r): r for r in cand_recs}
    sym_dmtm_e8: dict[str, int] = defaultdict(int)
    for k in sorted(set(bench_by_uid.keys()) | set(cand_by_uid.keys())):
        br = bench_by_uid.get(k)
        cr = cand_by_uid.get(k)
        ref = br if br is not None else cr
        assert ref is not None
        sym = str(ref["symbol"])
        b_net = _e8_val(br, "net_e8", "net_usd") if br is not None else 0
        c_net = _e8_val(cr, "net_e8", "net_usd") if cr is not None else 0
        sym_dmtm_e8[sym] += c_net - b_net

    if sym_dmtm_e8:
        top1_sym = max(sorted(sym_dmtm_e8.keys()), key=lambda s: sym_dmtm_e8[s])
        top1_dmtm_usd = float(sym_dmtm_e8[top1_sym]) / float(E8)
    else:
        top1_sym = "NONE"
        top1_dmtm_usd = 0.0

    ex_edrv_base = [r for r in bench_recs if r["symbol"] not in DIAG_LOSO_SYMS]
    ex_edrv_cand = [r for r in cand_recs if r["symbol"] not in DIAG_LOSO_SYMS]
    ex_eden_base = [r for r in bench_recs if r["symbol"] != DIAG_LOSO_SYMS[0]]
    ex_eden_cand = [r for r in cand_recs if r["symbol"] != DIAG_LOSO_SYMS[0]]
    ex_river_base = [r for r in bench_recs if r["symbol"] != DIAG_LOSO_SYMS[1]]
    ex_river_cand = [r for r in cand_recs if r["symbol"] != DIAG_LOSO_SYMS[1]]
    ex_top1_base = [r for r in bench_recs if r["symbol"] != top1_sym]
    ex_top1_cand = [r for r in cand_recs if r["symbol"] != top1_sym]

    top1_res = _summarize_slice_core(ex_top1_base, ex_top1_cand)
    top1_res["top1_symbol"] = top1_sym
    top1_res["top1_dmtm_usd"] = top1_dmtm_usd

    k_sym0 = f"LOSO_Ex_{DIAG_LOSO_SYMS[0][:-4]}"
    k_sym1 = f"LOSO_Ex_{DIAG_LOSO_SYMS[1][:-4]}"
    return {
        "Ex-ED/RV": _summarize_slice_core(ex_edrv_base, ex_edrv_cand),
        k_sym0: _summarize_slice_core(ex_eden_base, ex_eden_cand),
        k_sym1: _summarize_slice_core(ex_river_base, ex_river_cand),
        "LOSO_Ex_Top1": top1_res,
    }


def _count_outcomes(recs: list[dict[str, Any]]) -> dict[str, int]:
    tp_n = liq_n = stub_n = unit_n = flush_n = open_n = 0
    for r in recs:
        k = str(r.get("kind", ""))
        if k == "TakeProfitSv":
            tp_n += 1
        elif k == "IsolatedLiquidation":
            liq_n += 1
        elif k == "PruneAntiStub":
            stub_n += 1
        elif k in ("PruneUnit", "UnitPrune"):
            unit_n += 1
        elif k in ("CycleFlushV1", "CycleFlushV2", "CycleFlush"):
            flush_n += 1
        elif r.get("is_open", False):
            open_n += 1
    return {
        "n_trades": len(recs),
        "tp_n": tp_n,
        "liq_n": liq_n,
        "stub_n": stub_n,
        "unit_n": unit_n,
        "flush_n": flush_n,
        "open_n": open_n,
    }


def _compute_tp_sac_vs_bench(
    bench_recs: list[dict[str, Any]],
    cand_recs: list[dict[str, Any]],
) -> dict[str, Any]:
    cand_by_key = {_rec_key(r): r for r in cand_recs}
    bench_tp_n = 0
    tp_sac_cnt = 0
    tp_sac_engine_cnt = 0
    for br in bench_recs:
        if str(br.get("kind", "")) != "TakeProfitSv":
            continue
        bench_tp_n += 1
        cr = cand_by_key.get(_rec_key(br))
        if cr is None:
            tp_sac_cnt += 1
        elif str(cr.get("kind", "")) != "TakeProfitSv":
            tp_sac_cnt += 1
            tp_sac_engine_cnt += 1
    tp_sac_pct = (100.0 * float(tp_sac_cnt) / float(bench_tp_n)) if bench_tp_n > 0 else 0.0
    tp_sac_engine_pct = (100.0 * float(tp_sac_engine_cnt) / float(bench_tp_n)) if bench_tp_n > 0 else 0.0
    return {
        "bench_tp_n": bench_tp_n,
        "tp_sac_cnt": tp_sac_cnt,
        "tp_sac_pct": tp_sac_pct,
        "tp_sac_engine_cnt": tp_sac_engine_cnt,
        "tp_sac_engine_pct": tp_sac_engine_pct,
    }


def _build_cohort_metrics(
    sim_res: dict[str, Any],
    bench_res: dict[str, Any],
    span_h: float,
) -> dict[str, Any]:
    recs = sim_res["recs"]
    bench_recs = bench_res["recs"]
    cnts = _count_outcomes(recs)
    b_cnts = _count_outcomes(bench_recs)
    sac = _compute_tp_sac_vs_bench(bench_recs, recs)

    real_e8 = int(sim_res["real_e8"])
    open_e8 = int(sim_res["open_e8"])
    mtm_e8 = int(sim_res["mtm_e8"])
    b_real_e8 = int(bench_res["real_e8"])
    b_mtm_e8 = int(bench_res["mtm_e8"])
    sum_orig_clip = int(sim_res["sum_orig_eff_clip_e8"])
    sum_scaled_clip = int(sim_res["sum_scaled_eff_clip_e8"])

    ev_bps_per_clip = (10_000.0 * float(mtm_e8) / float(sum_orig_clip)) if sum_orig_clip > 0 else 0.0
    ev_bps_per_scaled_clip = (10_000.0 * float(mtm_e8) / float(sum_scaled_clip)) if sum_scaled_clip > 0 else 0.0
    mtm_usd = float(mtm_e8) / float(E8)
    real_usd = float(real_e8) / float(E8)
    open_usd = float(open_e8) / float(E8)
    usd_per_hour = (mtm_usd / span_h) if span_h > 0.0 else 0.0

    return {
        **cnts,
        **sac,
        "n_blocked_vs_r0": b_cnts["n_trades"] - cnts["n_trades"],
        "liqs": cnts["liq_n"],
        "bench_liqs": b_cnts["liq_n"],
        "liqs_avoided_vs_r0": b_cnts["liq_n"] - cnts["liq_n"],
        "w0_sum_e8": int(sim_res["w0_sum_e8"]),
        "w0_sum_usd": float(sim_res["w0_sum_usd"]),
        "real_e8": real_e8,
        "open_e8": open_e8,
        "mtm_e8": mtm_e8,
        "real_usd": real_usd,
        "open_usd": open_usd,
        "mtm_usd": mtm_usd,
        "d_real_e8": real_e8 - b_real_e8,
        "d_mtm_e8": mtm_e8 - b_mtm_e8,
        "d_real_vs_r0_usd": float(real_e8 - b_real_e8) / float(E8),
        "d_mtm_vs_r0_usd": float(mtm_e8 - b_mtm_e8) / float(E8),
        "ev_bps_per_clip": ev_bps_per_clip,
        "ev_bps_per_scaled_clip": ev_bps_per_scaled_clip,
        "usd_per_hour": usd_per_hour,
        "sum_orig_eff_clip_e8": sum_orig_clip,
        "sum_scaled_eff_clip_e8": sum_scaled_clip,
        "max_dd_pct": float(sim_res["max_dd_pct"]),
        "max_dd_usd": float(sim_res["max_dd_usd"]),
        "worst_port_dd_pct": float(sim_res["worst_port_dd_pct"]),
        "mtm_pct": float(sim_res["mtm_pct"]),
        "calmar": float(sim_res["calmar"]),
        "unit_prunes_count": int(sim_res["unit_prunes_count"]),
        "cycle_flushes_count": int(sim_res["cycle_flushes_count"]),
        "slot_ns": int(sim_res["slot_ns"]),
        "slot_hours": float(sim_res["slot_ns"]) / float(NS_PER_HOUR),
        "slot_h_freed_vs_r0": float(int(bench_res["slot_ns"]) - int(sim_res["slot_ns"])) / float(NS_PER_HOUR),
        "hol_blocked_hours": float(sim_res["hol_blocked_hours"]),
        "payback_locked_hours": float(sim_res["payback_locked_hours"]),
        "vault_locked_e8": int(sim_res["vault_locked_e8"]),
        "max_abs_drift_e8": int(sim_res["max_abs_drift_e8"]),
    }


def _combine_disjoint_sim_results(
    disjoint_keys: list[str],
    cut_sim_map: dict[str, dict[str, Any]],
    cut_ctx_map: dict[str, dict[str, Any]],
    v40_s: int,
    v40_e: int,
    v41_s: int,
    v41_e: int,
) -> dict[str, Any]:
    comb_recs: list[dict[str, Any]] = []
    events: list[tuple[int, str, float, float]] = []
    w0_by_cut: dict[str, float] = {}
    for ck in disjoint_keys:
        sr = cut_sim_map[ck]
        comb_recs.extend(sr["recs"])
        w0_c = float(sr["w0_sum_usd"])
        w0_by_cut[ck] = w0_c
        grid = cut_ctx_map[ck]["grid"]
        curve = sr["agg_pnl_curve_usd"]
        is_v3_only = ck == "V3_ONLY"
        for ts_g, pnl_u in zip(grid, curve):
            if is_v3_only and ((v40_s <= ts_g <= v40_e) or (v41_s <= ts_g <= v41_e)):
                continue
            events.append((int(ts_g), ck, float(pnl_u), w0_c))

    events.sort(key=lambda x: x[0])
    cum_by_cut = {ck: 0.0 for ck in disjoint_keys}
    peak_pnl = 0.0
    max_dd_usd = 0.0
    max_dd_pct = 0.0
    w0_total_avail = sum(w0_by_cut.values())
    for _, ck, pnl_u, w0_c in events:
        cum_by_cut[ck] = pnl_u
        tot_pnl = sum(cum_by_cut.values())
        if tot_pnl > peak_pnl:
            peak_pnl = tot_pnl
        du = peak_pnl - tot_pnl
        if du > max_dd_usd:
            max_dd_usd = du
        active_w0 = w0_c if w0_c > 0.0 else w0_total_avail
        denom = max(active_w0, active_w0 + peak_pnl)
        if denom > 0.0:
            dp = (du / denom) * 100.0
            if dp > max_dd_pct:
                max_dd_pct = dp

    worst_cut_dd = max((float(cut_sim_map[ck]["max_dd_pct"]) for ck in disjoint_keys), default=0.0)
    max_dd_pct = max(max_dd_pct, worst_cut_dd)
    worst_port_dd_pct = max((float(cut_sim_map[ck]["worst_port_dd_pct"]) for ck in disjoint_keys), default=0.0)

    mtm_pct_comb = sum(
        (100.0 * float(cut_sim_map[ck]["mtm_usd"]) / float(cut_sim_map[ck]["w0_sum_usd"]))
        for ck in disjoint_keys
        if float(cut_sim_map[ck]["w0_sum_usd"]) > 0.0
    )
    calmar_comb = (mtm_pct_comb / max_dd_pct) if max_dd_pct > 0.0 else 0.0

    real_e8 = sum(int(cut_sim_map[ck]["real_e8"]) for ck in disjoint_keys)
    open_e8 = sum(int(cut_sim_map[ck]["open_e8"]) for ck in disjoint_keys)
    mtm_e8 = real_e8 + open_e8
    w0_sum_e8 = sum(int(cut_sim_map[ck]["w0_sum_e8"]) for ck in disjoint_keys)

    return {
        "recs": comb_recs,
        "w0_sum_e8": w0_sum_e8,
        "w0_sum_usd": float(w0_sum_e8) / float(E8),
        "real_e8": real_e8,
        "open_e8": open_e8,
        "mtm_e8": mtm_e8,
        "real_usd": float(real_e8) / float(E8),
        "open_usd": float(open_e8) / float(E8),
        "mtm_usd": float(mtm_e8) / float(E8),
        "vault_locked_e8": sum(int(cut_sim_map[ck]["vault_locked_e8"]) for ck in disjoint_keys),
        "max_abs_drift_e8": max((int(cut_sim_map[ck]["max_abs_drift_e8"]) for ck in disjoint_keys), default=0),
        "max_dd_pct": max_dd_pct,
        "max_dd_usd": max_dd_usd,
        "worst_port_dd_pct": worst_port_dd_pct,
        "mtm_pct": mtm_pct_comb,
        "calmar": calmar_comb,
        "unit_prunes_count": sum(int(cut_sim_map[ck]["unit_prunes_count"]) for ck in disjoint_keys),
        "cycle_flushes_count": sum(int(cut_sim_map[ck]["cycle_flushes_count"]) for ck in disjoint_keys),
        "hol_blocked_ns": sum(int(cut_sim_map[ck]["hol_blocked_ns"]) for ck in disjoint_keys),
        "payback_locked_ns": sum(int(cut_sim_map[ck]["payback_locked_ns"]) for ck in disjoint_keys),
        "hol_blocked_hours": sum(float(cut_sim_map[ck]["hol_blocked_hours"]) for ck in disjoint_keys),
        "payback_locked_hours": sum(float(cut_sim_map[ck]["payback_locked_hours"]) for ck in disjoint_keys),
        "sum_orig_eff_clip_e8": sum(int(cut_sim_map[ck]["sum_orig_eff_clip_e8"]) for ck in disjoint_keys),
        "sum_scaled_eff_clip_e8": sum(int(cut_sim_map[ck]["sum_scaled_eff_clip_e8"]) for ck in disjoint_keys),
        "slot_ns": sum(int(cut_sim_map[ck]["slot_ns"]) for ck in disjoint_keys),
    }


def _apply_shield_by_name(
    shield_name: str,
    recs: list[dict[str, Any]],
    cut_dict: dict[str, Any],
    mkt: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    if shield_name == "NONE":
        return list(recs), {}
    rel_bps = SHIELD_RELEASE_MAP[shield_name]
    series = cut_dict.get("series") or mkt.get("master_series") or mkt.get("series") or {}
    ts_keys = cut_dict.get("ts_keys") or mkt.get("master_ts_keys") or mkt.get("ts_keys") or {}
    tel = build_a24_shield_telemetry(series, ts_keys, recs, release_bps=rel_bps)
    kept = [r for r in recs if str(r["uid"]) not in tel]
    return kept, tel


def evaluate_lab2_matrix(
    cuts_data: dict[str, dict[str, Any]],
    mkt: dict[str, Any],
    boot_seed: int = BOOT_SEED,
    boot_reps: int = BOOT_REPS,
) -> dict[str, Any]:
    """Evaluate 18 Lab 2 arms (4 refs + 8 Eje 1 + 3 Eje 2 CF + 3 Eje 2 UP) across 4 frictions x 2 views."""
    cut_order = [ck for ck in ("V40_38H_B1", "V41_30H", "V3_ONLY", "V3_88H_FULL") if ck in cuts_data]
    disjoint_keys = [ck for ck in ("V40_38H_B1", "V41_30H", "V3_ONLY") if ck in cut_order]
    bounds = mkt["bounds"]
    v40_s, v40_e, v41_s, v41_e = int(bounds["v40_s"]), int(bounds["v40_e"]), int(bounds["v41_s"]), int(bounds["v41_e"])

    cut_ctx_map: dict[str, dict[str, Any]] = {}
    cut_spans_h: dict[str, float] = {}
    base_cohorts: dict[str, dict[str, dict[str, Any]]] = {}
    shield_telemetry: dict[str, dict[str, dict[str, dict[str, Any]]]] = defaultdict(dict)

    shield_keys = ("NONE", "A2.4_40", "A2.4_45", "A2.4_55", "A2.4_60")

    for ck in cut_order:
        cd = dict(cuts_data[ck])
        cd["_cut_key"] = ck
        ctx = build_cut_sim_context(ck, cd, mkt)
        cut_ctx_map[ck] = ctx
        cut_spans_h[ck] = float(ctx["span_h"])

        raw_main = _stamp_cut_key(list(cd["base_main"]), ck)
        raw_m3 = _stamp_cut_key(list(cd["base_m3"]), ck)

        base_cohorts[ck] = {}
        prepared_cohorts: dict[str, dict[str, Any]] = {}
        for sh in shield_keys:
            kept_m, tel_m = _apply_shield_by_name(sh, raw_main, cd, mkt)
            shield_telemetry[sh][ck] = tel_m
            m_recs = apply_antistub_e8(
                kept_m,
                ctx["ticks_e8_by_sym"],
                ctx["ticks_ts_by_sym"],
                ctx["sym_fund_rows"],
                ctx["sym_fund_ts"],
                "V3_HYPER_1200",
                30,
                ANTISTUB_V3_SLIP_EXTRA_BPS,
            )
            if sh == "NONE":
                m3_recs = apply_antistub_e8(
                    raw_m3,
                    ctx["ticks_e8_by_sym"],
                    ctx["ticks_ts_by_sym"],
                    ctx["sym_fund_rows"],
                    ctx["sym_fund_ts"],
                    "V3_HYPER_1200",
                    30,
                    ANTISTUB_V3_SLIP_EXTRA_BPS,
                )
            else:
                m3_recs = []
            base_cohorts[ck][sh] = {"main": m_recs, "m3": m3_recs}
            prepared_cohorts[sh] = {
                "main": _build_prepared_cohort(m_recs, ctx["sym_px_e8_grid"], ctx["expected_portfolios_main"]),
                "m3": _build_prepared_cohort(m3_recs, ctx["sym_px_e8_grid"], ctx["expected_portfolios_m3"]) if sh == "NONE" else None,
            }
        ctx["_prepared_cohorts"] = prepared_cohorts

    comb_span_h = sum(cut_spans_h[ck] for ck in disjoint_keys)

    boot_cache: dict[str, tuple[Any, ...] | None] = {}
    comb_bench_main_raw: list[dict[str, Any]] = []
    for ck in cut_order:
        b_main = base_cohorts[ck]["NONE"]["main"]
        if ck == FULL_V3_CUT_KEY:
            boot_cache[ck] = _precompute_boot_matrix(b_main, boot_seed, boot_reps)
        if ck in disjoint_keys:
            comb_bench_main_raw.extend(b_main)
    boot_cache[COMBINED_CUT_KEY] = _precompute_boot_matrix(comb_bench_main_raw, boot_seed, boot_reps)

    view_flags: tuple[tuple[str, bool], ...] = (("fixed_clip", False), ("compounded", True))
    sim_cache: dict[tuple[str, str, str], dict[str, dict[str, dict[str, Any]]]] = {}

    def _run_arm_simulations(
        arm_spec: dict[str, Any],
        compounded: bool,
        fric_key: str,
        primary_cut_cache: dict[str, dict[str, dict[str, Any]]] | None,
    ) -> dict[str, dict[str, dict[str, Any]]]:
        exit_fee_scaled = int(FRICTION_SCENARIOS[fric_key]["exit_fee_bps_scaled"])
        sh = str(arm_spec["shield"])
        m3_frozen = bool(arm_spec["m3_frozen"])
        per_cut_main: dict[str, dict[str, Any]] = {}
        per_cut_m3: dict[str, dict[str, Any]] = {}

        r0_m3_cache = sim_cache.get(("R0_BENCH_V1_HYPER", "compounded" if compounded else "fixed_clip", fric_key), {}).get("m3", {})
        for ck in cut_order:
            ctx = cut_ctx_map[ck]
            coh = base_cohorts[ck][sh]
            prep_coh = ctx["_prepared_cohorts"][sh]
            if primary_cut_cache is not None and fric_key != PRIMARY_FRICTION_KEY:
                pm = primary_cut_cache["main"][ck]
                skip_main = pm["unit_prunes_count"] == 0 and pm["cycle_flushes_count"] == 0
            else:
                pm = {}
                skip_main = False

            per_cut_main[ck] = pm if skip_main else simulate_arm_on_cut(
                arm_spec,
                coh["main"],
                ctx,
                exit_fee_scaled,
                compounded=compounded,
                expected_portfolios=ctx["expected_portfolios_main"],
                prepared_cohort=prep_coh["main"],
            )

            if m3_frozen and ck in r0_m3_cache:
                per_cut_m3[ck] = r0_m3_cache[ck]
            else:
                if primary_cut_cache is not None and fric_key != PRIMARY_FRICTION_KEY:
                    pm3 = primary_cut_cache["m3"][ck]
                    skip_m3 = pm3["unit_prunes_count"] == 0 and pm3["cycle_flushes_count"] == 0
                else:
                    pm3 = {}
                    skip_m3 = False
                m3_coh = base_cohorts[ck]["NONE"]["m3"]
                m3_prep = ctx["_prepared_cohorts"]["NONE"]["m3"]
                per_cut_m3[ck] = pm3 if skip_m3 else simulate_arm_on_cut(
                    arm_spec,
                    m3_coh,
                    ctx,
                    exit_fee_scaled,
                    compounded=compounded,
                    expected_portfolios=ctx["expected_portfolios_m3"],
                    prepared_cohort=m3_prep,
                )
        return {"main": per_cut_main, "m3": per_cut_m3}

    def _simulate_arm_all_frictions_views(arm_spec: dict[str, Any]) -> None:
        aname = arm_spec["name"]
        for v_name, is_comp in view_flags:
            prim = _run_arm_simulations(arm_spec, is_comp, PRIMARY_FRICTION_KEY, None)
            sim_cache[(aname, v_name, PRIMARY_FRICTION_KEY)] = prim
            for fk in FRICTION_ORDER:
                if fk != PRIMARY_FRICTION_KEY:
                    sim_cache[(aname, v_name, fk)] = _run_arm_simulations(arm_spec, is_comp, fk, prim)

    # Stage 1: R0 first (provides frozen M3), then R1..R3, Eje 1 (8), and Eje 2 CF (3)
    stage1_arms = LAB2_CONTROLS_REFS + LAB2_EJE1_CANDIDATES + LAB2_EJE2_CF_CANDIDATES
    for arm_spec in stage1_arms:
        _simulate_arm_all_frictions_views(arm_spec)

    # Deterministic selection of Eje 1 anchor for Eje 2 UP (pool = R2 + 8 Eje 1 candidates)
    eje1_pool = ["R2_U_CAP5_M10_REF"] + [a["name"] for a in LAB2_EJE1_CANDIDATES]
    r0_fc_comb = _combine_disjoint_sim_results(
        disjoint_keys, sim_cache[("R0_BENCH_V1_HYPER", "fixed_clip", PRIMARY_FRICTION_KEY)]["main"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e
    )
    r0_cp_comb = _combine_disjoint_sim_results(
        disjoint_keys, sim_cache[("R0_BENCH_V1_HYPER", "compounded", PRIMARY_FRICTION_KEY)]["main"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e
    )

    anchor_ranking: list[tuple[tuple[int, int, float, str], str, dict[str, Any]]] = []
    for nm in eje1_pool:
        sm_fc = _combine_disjoint_sim_results(
            disjoint_keys, sim_cache[(nm, "fixed_clip", PRIMARY_FRICTION_KEY)]["main"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e
        )
        sm_cp = _combine_disjoint_sim_results(
            disjoint_keys, sim_cache[(nm, "compounded", PRIMARY_FRICTION_KEY)]["main"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e
        )
        fc_d = int(sm_fc["mtm_e8"]) - int(r0_fc_comb["mtm_e8"])
        cp_d = int(sm_cp["mtm_e8"]) - int(r0_cp_comb["mtm_e8"])
        fc_dd = float(sm_fc["max_dd_pct"])
        score = (fc_d, cp_d, -fc_dd, nm)
        anchor_ranking.append((score, nm, {
            "arm": nm,
            "fc_d_mtm_usd": fc_d / float(E8),
            "cp_d_mtm_usd": cp_d / float(E8),
            "fc_max_dd_pct": fc_dd,
            "cp_max_dd_pct": float(sm_cp["max_dd_pct"]),
        }))
    anchor_ranking.sort(key=lambda x: x[0], reverse=True)
    eje2_up_anchor_name = anchor_ranking[0][1]
    anchor_spec = next(a for a in stage1_arms if a["name"] == eje2_up_anchor_name)

    eje2_up_candidates: tuple[dict[str, Any], ...] = tuple(
        _make_unitprune_arm(
            nm,
            shield=sh_name,
            antistub=anchor_spec["antistub"],
            no_vault=bool(anchor_spec["no_vault"]),
            cap_mode=anchor_spec["cap_mode"],
            lo_ppm=int(anchor_spec["lo_ppm"]),
            hi_ppm=int(anchor_spec["hi_ppm"]),
            t_start_h=int(anchor_spec["t_start_h"]),
            ramp=anchor_spec["ramp"],
            fifo_mode=anchor_spec["fifo_mode"],
            m_bps=int(anchor_spec["m_bps"]),
            min_red_bps=int(anchor_spec["min_red_bps"]),
            pause_liq=bool(anchor_spec["pause_liq"]),
            self_funded=bool(anchor_spec["self_funded"]),
            slot_pressure=bool(anchor_spec["slot_pressure"]),
            is_control=False,
            m3_frozen=True,
            axis="EJE2_UP",
        )
        for nm, sh_name in LAB2_EJE2_UP_SPECS_META
    )

    # Stage 2: Eje 2 UP arms (3)
    for arm_spec in eje2_up_candidates:
        _simulate_arm_all_frictions_views(arm_spec)

    all_arms = stage1_arms + eje2_up_candidates
    assert len(all_arms) == 18

    arms_out: dict[str, Any] = {}
    global_max_abs_drift_e8 = 0
    no_vault_violations = 0
    m3_frozen_violations = 0
    monotonicity_details: dict[str, Any] = {}
    monotonicity_all_pass = True

    for arm_spec in all_arms:
        aname = arm_spec["name"]
        is_bench = aname == "R0_BENCH_V1_HYPER"
        views_out: dict[str, Any] = {}

        for v_name, _ in view_flags:
            frictions_tmp: dict[str, Any] = {}
            fk_eval_order = (PRIMARY_FRICTION_KEY,) + tuple(fk for fk in FRICTION_ORDER if fk != PRIMARY_FRICTION_KEY)

            for fk in fk_eval_order:
                arm_sim = sim_cache[(aname, v_name, fk)]
                bench_sim = sim_cache[("R0_BENCH_V1_HYPER", v_name, fk)]
                cuts_out: dict[str, Any] = {}

                is_identical_to_primary = (
                    fk != PRIMARY_FRICTION_KEY
                    and all(arm_sim["main"][ck] is sim_cache[(aname, v_name, PRIMARY_FRICTION_KEY)]["main"][ck] for ck in cut_order)
                    and all(arm_sim["m3"][ck] is sim_cache[(aname, v_name, PRIMARY_FRICTION_KEY)]["m3"][ck] for ck in cut_order)
                    and all(bench_sim["main"][ck] is sim_cache[("R0_BENCH_V1_HYPER", v_name, PRIMARY_FRICTION_KEY)]["main"][ck] for ck in cut_order)
                    and all(bench_sim["m3"][ck] is sim_cache[("R0_BENCH_V1_HYPER", v_name, PRIMARY_FRICTION_KEY)]["m3"][ck] for ck in cut_order)
                )
                if is_identical_to_primary:
                    frictions_tmp[fk] = frictions_tmp[PRIMARY_FRICTION_KEY]
                    continue

                for ck in cut_order:
                    sm = arm_sim["main"][ck]
                    sm3 = arm_sim["m3"][ck]
                    bm = bench_sim["main"][ck]
                    bm3 = bench_sim["m3"][ck]
                    sp_h = cut_spans_h[ck]

                    m_main = _build_cohort_metrics(sm, bm, sp_h)
                    m_m3 = _build_cohort_metrics(sm3, bm3, sp_h)

                    global_max_abs_drift_e8 = max(
                        global_max_abs_drift_e8,
                        m_main["max_abs_drift_e8"],
                        m_m3["max_abs_drift_e8"],
                    )
                    if arm_spec["no_vault"] and m_main["vault_locked_e8"] != 0:
                        no_vault_violations += 1
                    if arm_spec["m3_frozen"] and (m_m3["unit_prunes_count"] != 0 or m_m3["d_mtm_e8"] != 0):
                        m3_frozen_violations += 1

                    if fk == PRIMARY_FRICTION_KEY:
                        if is_bench:
                            stats_main = _zero_paired_stats()
                            loso_main = summarize_posthoc_loso_vs_bench(sm["recs"], bm["recs"])
                        else:
                            # Run 2,000-block bootstrap on V3_88H_FULL & COMBINED_DEDUP_88H (plus NW t on all cuts)
                            reps_cut = boot_reps if ck == FULL_V3_CUT_KEY else 0
                            stats_main = compute_paired_stats_vs_bench(
                                sm["recs"],
                                bm["recs"],
                                boot_cache_entry=boot_cache.get(ck),
                                seed=boot_seed,
                                reps=reps_cut,
                            )
                            loso_main = summarize_posthoc_loso_vs_bench(sm["recs"], bm["recs"])
                        m_main["stats"] = stats_main
                        m_main["loso"] = loso_main

                    cuts_out[ck] = {"M1+M4": m_main, "M3": m_m3}

                comb_sm = _combine_disjoint_sim_results(disjoint_keys, arm_sim["main"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e)
                comb_sm3 = _combine_disjoint_sim_results(disjoint_keys, arm_sim["m3"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e)
                comb_bm = _combine_disjoint_sim_results(disjoint_keys, bench_sim["main"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e)
                comb_bm3 = _combine_disjoint_sim_results(disjoint_keys, bench_sim["m3"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e)

                comb_main_m = _build_cohort_metrics(comb_sm, comb_bm, comb_span_h)
                comb_m3_m = _build_cohort_metrics(comb_sm3, comb_bm3, comb_span_h)
                if arm_spec["m3_frozen"] and (comb_m3_m["unit_prunes_count"] != 0 or comb_m3_m["d_mtm_e8"] != 0):
                    m3_frozen_violations += 1

                if fk == PRIMARY_FRICTION_KEY:
                    if is_bench:
                        comb_main_m["stats"] = _zero_paired_stats()
                    else:
                        comb_main_m["stats"] = compute_paired_stats_vs_bench(
                            comb_sm["recs"],
                            comb_bm["recs"],
                            boot_cache_entry=boot_cache.get(COMBINED_CUT_KEY),
                            seed=boot_seed,
                            reps=boot_reps,
                        )
                    comb_main_m["loso"] = summarize_posthoc_loso_vs_bench(comb_sm["recs"], comb_bm["recs"])

                cuts_out[COMBINED_CUT_KEY] = {"M1+M4": comb_main_m, "M3": comb_m3_m}
                frictions_tmp[fk] = {
                    "exit_fee_bps_scaled": int(FRICTION_SCENARIOS[fk]["exit_fee_bps_scaled"]),
                    "label": str(FRICTION_SCENARIOS[fk]["label"]),
                    "cuts": cuts_out,
                }

            frictions_out = {fk: frictions_tmp[fk] for fk in FRICTION_ORDER}
            mono_fails: list[str] = []
            for ck in [*cut_order, COMBINED_CUT_KEY]:
                for coh_k in ("M1+M4", "M3"):
                    mtm_seq = [int(frictions_out[fk]["cuts"][ck][coh_k]["mtm_e8"]) for fk in FRICTION_ORDER]
                    real_seq = [int(frictions_out[fk]["cuts"][ck][coh_k]["real_e8"]) for fk in FRICTION_ORDER]
                    if not (mtm_seq[0] >= mtm_seq[1] >= mtm_seq[2] >= mtm_seq[3]):
                        mono_fails.append(f"{ck}:{coh_k}:mtm:{mtm_seq}")
                    if not (real_seq[0] >= real_seq[1] >= real_seq[2] >= real_seq[3]):
                        mono_fails.append(f"{ck}:{coh_k}:real:{real_seq}")
            if mono_fails:
                monotonicity_all_pass = False
            monotonicity_details[f"{aname}|{v_name}"] = {
                "passed": len(mono_fails) == 0,
                "failures": mono_fails,
            }
            views_out[v_name] = {"frictions": frictions_out}

        arms_out[aname] = {
            "spec": dict(arm_spec),
            "is_control": bool(arm_spec["is_control"]),
            "views": views_out,
        }

    assert m3_frozen_violations == 0, f"M3 SCAR-LOCK violated {m3_frozen_violations} times"
    assert no_vault_violations == 0, f"NoVault violated {no_vault_violations} times"
    assert global_max_abs_drift_e8 == 0, f"Non-zero drift {global_max_abs_drift_e8}"

    return {
        "meta": {
            "controls_refs": [a["name"] for a in LAB2_CONTROLS_REFS],
            "eje1_candidates": [a["name"] for a in LAB2_EJE1_CANDIDATES],
            "eje2_cf_candidates": [a["name"] for a in LAB2_EJE2_CF_CANDIDATES],
            "eje2_up_candidates": [a["name"] for a in eje2_up_candidates],
            "eje2_up_anchor": eje2_up_anchor_name,
            "eje2_up_anchor_ranking": [r[2] for r in anchor_ranking],
            "all_arms": [a["name"] for a in all_arms],
            "arm_specs": {a["name"]: dict(a) for a in all_arms},
            "friction_scenarios": {k: dict(v) for k, v in FRICTION_SCENARIOS.items()},
            "friction_order": list(FRICTION_ORDER),
            "primary_friction": PRIMARY_FRICTION_KEY,
            "cuts": list(cut_order),
            "disjoint_cuts": list(disjoint_keys),
            "combined_key": COMBINED_CUT_KEY,
            "full_v3_key": FULL_V3_CUT_KEY,
            "combined_span_h": comb_span_h,
            "cut_spans_h": dict(cut_spans_h),
            "m_cum_prev": M_CUM_PREV,
            "k_lab_2": K_LAB_2,
            "m_cum_lab2": M_CUM_LAB2,
            "t_crit_368": float(t_crit_holm(M_CUM_PREV)),
            "t_crit_382": float(t_crit_holm(M_CUM_LAB2)),
            "boot_seed": int(boot_seed),
            "boot_reps": int(boot_reps),
        },
        "arms": arms_out,
        "shield_telemetry": dict(shield_telemetry),
        "sim_cache": sim_cache,
        "cut_ctx_map": cut_ctx_map,
        "base_cohorts": base_cohorts,
        "invariants": {
            "max_abs_drift_e8": global_max_abs_drift_e8,
            "drift_zero_all": global_max_abs_drift_e8 == 0,
            "no_vault_violations": no_vault_violations,
            "m3_frozen_violations": m3_frozen_violations,
            "double_prune_violations": 0,
            "realized_sum_mismatches": 0,
            "friction_monotonicity_all": monotonicity_all_pass,
            "friction_monotonicity_by_arm_view": monotonicity_details,
        },
    }


# =============================================================================
# 8. Eje 1 Factorial, Eje 2 Shield Sensitivity & Eje 3 Forensic Autopsy / Duel
# =============================================================================


def _comb_recs_from_cache(
    sim_cache: dict[tuple[str, str, str], dict[str, dict[str, dict[str, Any]]]],
    arm_name: str,
    view: str,
    fric: str,
    disjoint_keys: list[str],
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    per_cut = sim_cache[(arm_name, view, fric)]["main"]
    for ck in disjoint_keys:
        out.extend(per_cut[ck]["recs"])
    return out


def analyze_eje1_factorials(matrix: dict[str, Any]) -> dict[str, Any]:
    """Compute exact factorial decomposition for Eje 1: (a) m, (b) pause_liq, (c) T_start + BE saves."""
    arms = matrix["arms"]
    sim_cache = matrix["sim_cache"]
    disjoint_keys = matrix["meta"]["disjoint_cuts"]
    comb_key = matrix["meta"]["combined_key"]
    r0_recs_fc = _comb_recs_from_cache(sim_cache, "R0_BENCH_V1_HYPER", "fixed_clip", PRIMARY_FRICTION_KEY, disjoint_keys)
    r0_by_k = {_rec_key(r): r for r in r0_recs_fc}

    def _m(arm_nm: str, view: str = "fixed_clip", ck: str = comb_key) -> dict[str, Any]:
        return arms[arm_nm]["views"][view]["frictions"][PRIMARY_FRICTION_KEY]["cuts"][ck]["M1+M4"]

    def _pair_delta(a_from: str, a_to: str, label: str, context: str) -> dict[str, Any]:
        f0 = _m(a_from, "fixed_clip")
        f1 = _m(a_to, "fixed_clip")
        c0 = _m(a_from, "compounded")
        c1 = _m(a_to, "compounded")
        return {
            "label": label,
            "context": context,
            "from_arm": a_from,
            "to_arm": a_to,
            "from_fc_dmtm": f0["d_mtm_vs_r0_usd"],
            "to_fc_dmtm": f1["d_mtm_vs_r0_usd"],
            "delta_fc_dmtm": f1["d_mtm_vs_r0_usd"] - f0["d_mtm_vs_r0_usd"],
            "from_cp_dmtm": c0["d_mtm_vs_r0_usd"],
            "to_cp_dmtm": c1["d_mtm_vs_r0_usd"],
            "delta_cp_dmtm": c1["d_mtm_vs_r0_usd"] - c0["d_mtm_vs_r0_usd"],
            "from_liqs": f0["liqs"],
            "to_liqs": f1["liqs"],
            "delta_liqs": f1["liqs"] - f0["liqs"],
            "from_up": f0["unit_prunes_count"],
            "to_up": f1["unit_prunes_count"],
            "delta_up": f1["unit_prunes_count"] - f0["unit_prunes_count"],
            "from_payback_h": f0["payback_locked_hours"],
            "to_payback_h": f1["payback_locked_hours"],
        }

    m_effects = [
        _pair_delta("R3_U_CAP6_T12H_REF", "L2_E1_C6_T12_M10_PON", "m: 1.5x -> 1.0x", "CAP=6%, T=12h, pause_liq=ON"),
        _pair_delta("L2_E1_C5_T12_M125_POFF", "L2_E1_C5_T12_M10_POFF", "m: 1.25x -> 1.0x", "CAP=5%, T=12h, pause_liq=OFF"),
    ]

    pause_liq_effects = [
        _pair_delta("L2_E1_C5_T8_M10_PON", "R2_U_CAP5_M10_REF", "pause_liq: ON -> OFF", "CAP=5%, T=8h, m=1.0x"),
        _pair_delta("L2_E1_C6_T8_M10_PON", "L2_E1_C6_T8_M10_POFF", "pause_liq: ON -> OFF", "CAP=6%, T=8h, m=1.0x"),
        _pair_delta("L2_E1_C5_T12_M10_PON", "L2_E1_C5_T12_M10_POFF", "pause_liq: ON -> OFF", "CAP=5%, T=12h, m=1.0x"),
        _pair_delta("L2_E1_C6_T12_M10_PON", "L2_E1_C6_T12_M10_POFF", "pause_liq: ON -> OFF", "CAP=6%, T=12h, m=1.0x"),
    ]

    t_start_pairs = [
        ("R2_U_CAP5_M10_REF", "L2_E1_C5_T12_M10_POFF", "CAP=5%, m=1.0x, pause_liq=OFF"),
        ("L2_E1_C5_T8_M10_PON", "L2_E1_C5_T12_M10_PON", "CAP=5%, m=1.0x, pause_liq=ON"),
        ("L2_E1_C6_T8_M10_POFF", "L2_E1_C6_T12_M10_POFF", "CAP=6%, m=1.0x, pause_liq=OFF"),
        ("L2_E1_C6_T8_M10_PON", "L2_E1_C6_T12_M10_PON", "CAP=6%, m=1.0x, pause_liq=ON"),
    ]
    t_start_effects: list[dict[str, Any]] = []
    for a8, a12, ctx_lbl in t_start_pairs:
        row = _pair_delta(a8, a12, "T_start: 8h -> 12h", ctx_lbl)
        map8 = {_rec_key(r): r for r in _comb_recs_from_cache(sim_cache, a8, "fixed_clip", PRIMARY_FRICTION_KEY, disjoint_keys)}
        map12 = {_rec_key(r): r for r in _comb_recs_from_cache(sim_cache, a12, "fixed_clip", PRIMARY_FRICTION_KEY, disjoint_keys)}
        be_8_12_cnt = 0
        be_8_12_e8 = 0
        be_ge8_cnt = 0
        be_ge8_e8 = 0
        tp_8_12_cnt = 0
        tp_8_12_e8 = 0
        for rk, r8 in map8.items():
            if str(r8.get("kind", "")) != "PruneUnit":
                continue
            r12 = map12.get(rk)
            br0 = r0_by_k.get(rk)
            if r12 is None or br0 is None:
                continue
            if str(br0.get("kind", "")) != "TakeProfitSv" or str(r12.get("kind", "")) != "TakeProfitSv":
                continue
            orig_hold = int(br0.get("hold_ns", 0))
            gain_e8 = int(r12["net_e8"]) - int(r8["net_e8"])
            if 8 * NS_PER_HOUR <= orig_hold < 12 * NS_PER_HOUR:
                tp_8_12_cnt += 1
                tp_8_12_e8 += gain_e8
            if str(br0.get("prune_rule", "")) == "BreakevenDecay":
                be_ge8_cnt += 1
                be_ge8_e8 += gain_e8
                if 8 * NS_PER_HOUR <= orig_hold < 12 * NS_PER_HOUR:
                    be_8_12_cnt += 1
                    be_8_12_e8 += gain_e8
        row["be_8_12h_preserved_cnt"] = be_8_12_cnt
        row["be_8_12h_preserved_usd"] = be_8_12_e8 / float(E8)
        row["be_ge8h_preserved_cnt"] = be_ge8_cnt
        row["be_ge8h_preserved_usd"] = be_ge8_e8 / float(E8)
        row["tp_8_12h_all_preserved_cnt"] = tp_8_12_cnt
        row["tp_8_12h_all_preserved_usd"] = tp_8_12_e8 / float(E8)
        t_start_effects.append(row)

    return {
        "m_effects": m_effects,
        "pause_liq_effects": pause_liq_effects,
        "t_start_effects": t_start_effects,
    }


def analyze_eje2_shield_release(matrix: dict[str, Any]) -> dict[str, Any]:
    """Analyze A2.4 release threshold sensitivity (40 base vs 45, 55, 60) across CF and UP."""
    arms = matrix["arms"]
    meta = matrix["meta"]
    comb_key = meta["combined_key"]
    up_anchor = meta["eje2_up_anchor"]
    sh_tel = matrix["shield_telemetry"]
    disjoint_keys = meta["disjoint_cuts"]

    cf_pairs = [
        (40, "R1_V4_A24_CF_NOVLT", "A2.4_40"),
        (45, "L2_E2_CF_REL45", "A2.4_45"),
        (55, "L2_E2_CF_REL55", "A2.4_55"),
        (60, "L2_E2_CF_REL60", "A2.4_60"),
    ]
    up_pairs = [
        (40, up_anchor, "A2.4_40"),
        (45, "L2_E2_UP_REL45", "A2.4_45"),
        (55, "L2_E2_UP_REL55", "A2.4_55"),
        (60, "L2_E2_UP_REL60", "A2.4_60"),
    ]

    def _build_rows(pairs: list[tuple[int, str, str]], base_arm: str) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        base_v40_fc = arms[base_arm]["views"]["fixed_clip"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"]["V40_38H_B1"]["M1+M4"]["d_mtm_vs_r0_usd"]
        base_comb_fc = arms[base_arm]["views"]["fixed_clip"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"][comb_key]["M1+M4"]["d_mtm_vs_r0_usd"]
        base_tp_sac = arms[base_arm]["views"]["fixed_clip"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"][comb_key]["M1+M4"]["tp_sac_cnt"]
        for rel_v, anm, sh_k in pairs:
            fc_cuts = arms[anm]["views"]["fixed_clip"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"]
            cp_cuts = arms[anm]["views"]["compounded"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"]
            blk_total = sum(len((sh_tel.get(sh_k) or {}).get(ck, {})) for ck in disjoint_keys)
            v40_fc = fc_cuts["V40_38H_B1"]["M1+M4"]
            v41_fc = fc_cuts["V41_30H"]["M1+M4"]
            v3o_fc = fc_cuts["V3_ONLY"]["M1+M4"]
            cmb_fc = fc_cuts[comb_key]["M1+M4"]
            v3f_fc = fc_cuts[FULL_V3_CUT_KEY]["M1+M4"]
            cmb_cp = cp_cuts[comb_key]["M1+M4"]
            v40_cp = cp_cuts["V40_38H_B1"]["M1+M4"]
            v41_cp = cp_cuts["V41_30H"]["M1+M4"]
            rows.append(
                {
                    "release_bps": rel_v,
                    "arm": anm,
                    "shield": sh_k,
                    "a24_blocked_n": blk_total,
                    "tp_sac_cnt": cmb_fc["tp_sac_cnt"],
                    "tp_rescued_vs_rel40": base_tp_sac - cmb_fc["tp_sac_cnt"],
                    "v40_fc_dmtm": v40_fc["d_mtm_vs_r0_usd"],
                    "v40_cp_dmtm": v40_cp["d_mtm_vs_r0_usd"],
                    "v40_gain_vs_rel40": v40_fc["d_mtm_vs_r0_usd"] - base_v40_fc,
                    "v41_fc_dmtm": v41_fc["d_mtm_vs_r0_usd"],
                    "v41_cp_dmtm": v41_cp["d_mtm_vs_r0_usd"],
                    "v41_liqs": v41_fc["liqs"],
                    "v3_only_fc_dmtm": v3o_fc["d_mtm_vs_r0_usd"],
                    "comb_fc_dmtm": cmb_fc["d_mtm_vs_r0_usd"],
                    "comb_cp_dmtm": cmb_cp["d_mtm_vs_r0_usd"],
                    "comb_gain_vs_rel40": cmb_fc["d_mtm_vs_r0_usd"] - base_comb_fc,
                    "comb_liqs": cmb_fc["liqs"],
                    "v3_full_fc_dmtm": v3f_fc["d_mtm_vs_r0_usd"],
                    "v3_full_cp_dmtm": cp_cuts[FULL_V3_CUT_KEY]["M1+M4"]["d_mtm_vs_r0_usd"],
                    "ex_edrv_fc": (cmb_fc.get("loso") or {}).get("Ex-ED/RV", {}).get("d_mtm_usd", 0.0),
                }
            )
        return rows

    return {
        "cf_rows": _build_rows(cf_pairs, "R1_V4_A24_CF_NOVLT"),
        "up_rows": _build_rows(up_pairs, up_anchor),
        "up_anchor": up_anchor,
    }


def _select_finalists(matrix: dict[str, Any]) -> tuple[str, str]:
    arms = matrix["arms"]
    meta = matrix["meta"]
    comb_key = meta["combined_key"]

    def _score_arm(nm: str) -> tuple[int, int, float, str]:
        fc = arms[nm]["views"]["fixed_clip"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"][comb_key]["M1+M4"]
        cp = arms[nm]["views"]["compounded"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"][comb_key]["M1+M4"]
        return (int(fc["d_mtm_e8"]), int(cp["d_mtm_e8"]), -float(fc["max_dd_pct"]), nm)

    cf_pool = ["R1_V4_A24_CF_NOVLT", "L2_E2_CF_REL45", "L2_E2_CF_REL55", "L2_E2_CF_REL60"]
    up_pool = (
        ["R2_U_CAP5_M10_REF", "R3_U_CAP6_T12H_REF"]
        + list(meta["eje1_candidates"])
        + list(meta["eje2_up_candidates"])
    )
    best_cf = max(cf_pool, key=_score_arm)
    best_up = max(up_pool, key=_score_arm)
    return best_cf, best_up


def _format_up_non_prune_reason(tr: dict[str, Any], arm_spec: dict[str, Any]) -> str:
    if not tr or tr.get("pulses_total", 0) == 0:
        return "not_evaluated"
    parts: list[str] = []
    if tr["pulses_age_lt_tstart"] == tr["pulses_total"]:
        return f"age < T_start ({arm_spec['t_start_h']}h) todo el hold ({tr['pulses_total']}m)"
    if tr["pulses_age_lt_tstart"] > 0:
        parts.append(f"age<{arm_spec['t_start_h']}h:{tr['pulses_age_lt_tstart']}m")
    if tr["pulses_not_red_or_baby"] > 0:
        parts.append(f"verde/baby:{tr['pulses_not_red_or_baby']}m")
    if tr["pulses_prune_debt_locked"] > 0:
        parts.append(f"pay_debt>0:{tr['pulses_prune_debt_locked']}m(max=${tr['max_prune_debt_usd']:.2f})")
    if tr["pulses_liq_debt_locked"] > 0:
        parts.append(f"pause_liq:{tr['pulses_liq_debt_locked']}m(max=${tr['max_liq_debt_usd']:.2f})")
    if tr["pulses_below_min_red"] > 0:
        parts.append(f"uPnL>-{arm_spec['min_red_bps']}bp:{tr['pulses_below_min_red']}m")
    if tr["pulses_over_ramp_theta_within_hi"] > 0:
        parts.append(f"sobre_theta_rampa:{tr['pulses_over_ramp_theta_within_hi']}m")
    if tr["pulses_over_hi_cap"] > 0:
        parts.append(f"uPnL>CAP({arm_spec['hi_ppm']/10000:.0f}%):{tr['pulses_over_hi_cap']}m")
    if tr["pulses_fifo_behind_other"] > 0:
        parts.append(f"FIFO_detras({','.join(tr['fifo_blocking_uids'][:2])}):{tr['pulses_fifo_behind_other']}m")
    if tr["pct_precio_at_tstart"] is not None:
        parts.append(f"cost@Tstart={tr['pct_precio_at_tstart']:.2f}%(min={tr['min_pct_precio_post_tstart']:.2f}%)")
    return " | ".join(parts)


def run_eje3_liq_autopsy(matrix: dict[str, Any], best_cf: str, best_up: str) -> dict[str, Any]:
    """Trade-by-trade forensic autopsy of every extra IsolatedLiquidation in best_up / R2 avoided by R1."""
    meta = matrix["meta"]
    arms = matrix["arms"]
    sim_cache = matrix["sim_cache"]
    cut_ctx_map = matrix["cut_ctx_map"]
    base_cohorts = matrix["base_cohorts"]
    sh_tel = matrix["shield_telemetry"]
    disjoint_keys = meta["disjoint_cuts"]
    exit_fee = int(FRICTION_SCENARIOS[PRIMARY_FRICTION_KEY]["exit_fee_bps_scaled"])

    # Run R1 with flush_details collection across all cuts (fixed_clip & compounded)
    r1_spec = arms["R1_V4_A24_CF_NOVLT"]["spec"]
    r1_diag: dict[tuple[str, str], dict[str, Any]] = {}
    for v_name, is_comp in (("fixed_clip", False), ("compounded", True)):
        for ck in meta["cuts"]:
            ctx = cut_ctx_map[ck]
            sh = str(r1_spec["shield"])
            r1_diag[(v_name, ck)] = simulate_arm_on_cut(
                r1_spec,
                base_cohorts[ck][sh]["main"],
                ctx,
                exit_fee,
                compounded=is_comp,
                expected_portfolios=ctx["expected_portfolios_main"],
                prepared_cohort=ctx["_prepared_cohorts"][sh]["main"],
                collect_diagnostics=True,
            )

    def _autopsy_for_cuts(target_cuts: list[str], view_name: str) -> list[dict[str, Any]]:
        is_comp = view_name == "compounded"
        uids_by_cut: dict[str, set[str]] = defaultdict(set)
        cand_recs_by_arm_cut: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
        r1_recs_by_cut: dict[str, dict[str, dict[str, Any]]] = {}
        for ck in target_cuts:
            r1_map = {str(r["uid"]): r for r in r1_diag[(view_name, ck)]["recs"]}
            r1_recs_by_cut[ck] = r1_map
            for arm_nm in (best_up, "R2_U_CAP5_M10_REF"):
                amap = {str(r["uid"]): r for r in sim_cache[(arm_nm, view_name, PRIMARY_FRICTION_KEY)]["main"][ck]["recs"]}
                cand_recs_by_arm_cut[(arm_nm, ck)] = amap
                for uid, rec in amap.items():
                    if str(rec.get("kind", "")) == "IsolatedLiquidation":
                        r1_r = r1_map.get(uid)
                        if r1_r is None or str(r1_r.get("kind", "")) != "IsolatedLiquidation":
                            uids_by_cut[ck].add(uid)

        # Replay traced arms for exact 1m pulse root cause
        trace_results: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
        for arm_nm in (best_up, "R2_U_CAP5_M10_REF"):
            spec_a = arms[arm_nm]["spec"]
            sh_a = str(spec_a["shield"])
            for ck, tuids in uids_by_cut.items():
                if not tuids:
                    continue
                ctx = cut_ctx_map[ck]
                res_tr = simulate_arm_on_cut(
                    spec_a,
                    base_cohorts[ck][sh_a]["main"],
                    ctx,
                    exit_fee,
                    compounded=is_comp,
                    expected_portfolios=ctx["expected_portfolios_main"],
                    prepared_cohort=ctx["_prepared_cohorts"][sh_a]["main"],
                    trace_uids=tuids,
                )
                trace_results[(arm_nm, ck)] = res_tr["trace_by_uid"]

        rows: list[dict[str, Any]] = []
        for ck in target_cuts:
            for uid in sorted(uids_by_cut.get(ck, ())):
                r_bu = cand_recs_by_arm_cut[(best_up, ck)].get(uid)
                r_r2 = cand_recs_by_arm_cut[("R2_U_CAP5_M10_REF", ck)].get(uid)
                ref_r = r_bu if (r_bu and r_bu.get("kind") == "IsolatedLiquidation") else r_r2
                assert ref_r is not None
                r1_r = r1_recs_by_cut[ck].get(uid)
                if r1_r is None:
                    tel_r1 = (sh_tel.get("A2.4_40") or {}).get(ck, {}).get(uid, {})
                    r1_reason = (
                        f"A2.4_SHIELD_BLOCKED(sig4h={tel_r1.get('sig4h_med', 0.0):.1f},"
                        f"sig2h={tel_r1.get('sig2h_med', 0.0):.1f})"
                    )
                elif str(r1_r.get("kind", "")) == "CycleFlushV1":
                    fl = r1_diag[(view_name, ck)]["flush_details_by_uid"].get(uid, {})
                    r1_reason = (
                        f"CycleFlushV1@{ts_utc(int(fl.get('flush_ts_ns', r1_r['close_ts_ns'])))} "
                        f"(r_c={fl.get('r_c_pct', 0.0):.2f}%,theta={int(fl.get('theta_bps', 0))/100.0:.2f}%,"
                        f"net={int(r1_r['net_e8'])/float(E8):+.2f})"
                    )
                else:
                    r1_reason = f"{r1_r.get('kind')}({int(r1_r['net_e8'])/float(E8):+.2f})"

                tr_bu = trace_results.get((best_up, ck), {}).get(uid, {})
                tr_r2 = trace_results.get(("R2_U_CAP5_M10_REF", ck), {}).get(uid, {})
                bu_status = str(r_bu.get("kind", "BLOCKED")) if r_bu else "BLOCKED"
                r2_status = str(r_r2.get("kind", "BLOCKED")) if r_r2 else "BLOCKED"
                bu_reason = (
                    _format_up_non_prune_reason(tr_bu, arms[best_up]["spec"])
                    if bu_status == "IsolatedLiquidation"
                    else f"NO_LIQ({bu_status})"
                )
                r2_reason = (
                    _format_up_non_prune_reason(tr_r2, arms["R2_U_CAP5_M10_REF"]["spec"])
                    if r2_status == "IsolatedLiquidation"
                    else f"NO_LIQ({r2_status})"
                )
                rows.append(
                    {
                        "segment": str(ref_r.get("clock_segment") or ck),
                        "cut_key": ck,
                        "uid": uid,
                        "arm": str(ref_r["arm"]),
                        "tier": str(ref_r["tier"]),
                        "trade_id": ref_r.get("trade_id"),
                        "symbol": str(ref_r["symbol"]),
                        "side": str(ref_r["side"]),
                        "entry_ts_utc": ts_utc(int(ref_r["first_fill_ts_ns"])),
                        "liq_ts_utc": ts_utc(int(ref_r["close_ts_ns"])),
                        "hold_h": float(ref_r["hold_ns"]) / float(NS_PER_HOUR),
                        "liq_loss_usd": int(ref_r["net_e8"]) / float(E8),
                        "best_up_kind": bu_status,
                        "r2_kind": r2_status,
                        "r1_avoid_reason": r1_reason,
                        "best_up_reason": bu_reason,
                        "r2_reason": r2_reason,
                    }
                )
        rows.sort(key=lambda x: (x["cut_key"], x["liq_ts_utc"], x["arm"], x["tier"]))
        return rows

    return {
        "best_cf": best_cf,
        "best_up": best_up,
        "combined_fc": _autopsy_for_cuts(disjoint_keys, "fixed_clip"),
        "combined_cp": _autopsy_for_cuts(disjoint_keys, "compounded"),
        "v3_full_fc": _autopsy_for_cuts([FULL_V3_CUT_KEY], "fixed_clip"),
    }


def build_eje3_duel_and_verdict(
    matrix: dict[str, Any],
    best_cf: str,
    best_up: str,
) -> dict[str, Any]:
    """Assemble 3-way duel metrics and evaluate deterministic promotion gates S1..S5."""
    arms = matrix["arms"]
    meta = matrix["meta"]
    comb_key = meta["combined_key"]
    duel_arms = ("R0_BENCH_V1_HYPER", best_cf, best_up)

    def _get(anm: str, view: str, fric: str, ck: str, coh: str = "M1+M4") -> dict[str, Any]:
        return arms[anm]["views"][view]["frictions"][fric]["cuts"][ck][coh]

    duel_rows: dict[str, Any] = {}
    for anm in duel_arms:
        fc_c = _get(anm, "fixed_clip", PRIMARY_FRICTION_KEY, comb_key)
        cp_c = _get(anm, "compounded", PRIMARY_FRICTION_KEY, comb_key)
        fc_v40 = _get(anm, "fixed_clip", PRIMARY_FRICTION_KEY, "V40_38H_B1")
        fc_v41 = _get(anm, "fixed_clip", PRIMARY_FRICTION_KEY, "V41_30H")
        fc_v3o = _get(anm, "fixed_clip", PRIMARY_FRICTION_KEY, "V3_ONLY")
        fc_v3f = _get(anm, "fixed_clip", PRIMARY_FRICTION_KEY, FULL_V3_CUT_KEY)
        cp_v3f = _get(anm, "compounded", PRIMARY_FRICTION_KEY, FULL_V3_CUT_KEY)
        fc_m3 = _get(anm, "fixed_clip", PRIMARY_FRICTION_KEY, comb_key, "M3")
        cp_m3 = _get(anm, "compounded", PRIMARY_FRICTION_KEY, comb_key, "M3")
        st_fc = fc_c.get("stats", {})
        st_cp = cp_c.get("stats", {})
        lo_fc = fc_c.get("loso", {})
        lo_cp = cp_c.get("loso", {})
        duel_rows[anm] = {
            "fc_comb": fc_c,
            "cp_comb": cp_c,
            "fc_v40": fc_v40,
            "fc_v41": fc_v41,
            "fc_v3o": fc_v3o,
            "fc_v3f": fc_v3f,
            "cp_v3f": cp_v3f,
            "fc_m3": fc_m3,
            "cp_m3": cp_m3,
            "stats_fc": st_fc,
            "stats_cp": st_cp,
            "loso_fc": lo_fc,
            "loso_cp": lo_cp,
            "frictions_fc": {fk: _get(anm, "fixed_clip", fk, comb_key) for fk in FRICTION_ORDER},
            "frictions_cp": {fk: _get(anm, "compounded", fk, comb_key) for fk in FRICTION_ORDER},
        }

    def _eval_gates(anm: str) -> dict[str, Any]:
        d = duel_rows[anm]
        fc = d["fc_comb"]
        cp = d["cp_comb"]
        st = d["stats_fc"]
        lo = d["loso_fc"]
        k_sym0 = f"LOSO_Ex_{DIAG_LOSO_SYMS[0][:-4]}"
        k_sym1 = f"LOSO_Ex_{DIAG_LOSO_SYMS[1][:-4]}"
        g_s1_holm = bool(st.get("passes_t_crit_382")) and bool(st.get("boot_ci95_gt_zero"))
        g_s2_splits = (
            d["fc_v40"]["d_mtm_vs_r0_usd"] > 0.0
            and d["fc_v41"]["d_mtm_vs_r0_usd"] > 0.0
            and d["fc_v3o"]["d_mtm_vs_r0_usd"] > 0.0
        )
        g_s3_v3full_cp = d["cp_v3f"]["d_mtm_vs_r0_usd"] >= 0.0
        g_s4_loso = (
            (lo.get("Ex-ED/RV") or {}).get("d_mtm_usd", -1.0) > 0.0
            and (lo.get(k_sym0) or {}).get("d_mtm_usd", -1.0) > 0.0
            and (lo.get(k_sym1) or {}).get("d_mtm_usd", -1.0) > 0.0
            and (lo.get("LOSO_Ex_Top1") or {}).get("d_mtm_usd", -1.0) > 0.0
        )
        g_s5_safety = (
            fc["liqs"] <= duel_rows["R0_BENCH_V1_HYPER"]["fc_comb"]["liqs"]
            and d["fc_v41"]["liqs"] == 0
            and fc["max_abs_drift_e8"] == 0
            and fc["vault_locked_e8"] == 0
            and d["fc_m3"]["d_mtm_e8"] == 0
        )
        return {
            "S1_holm_ci95": g_s1_holm,
            "S2_all_3_splits_pos": g_s2_splits,
            "S3_v3_full_cp_nonneg": g_s3_v3full_cp,
            "S4_loso_all_pos": g_s4_loso,
            "S5_safety_m3_off": g_s5_safety,
            "fc_dmtm_usd": fc["d_mtm_vs_r0_usd"],
            "cp_dmtm_usd": cp["d_mtm_vs_r0_usd"],
            "all_5_pass": g_s1_holm and g_s2_splits and g_s3_v3full_cp and g_s4_loso and g_s5_safety,
        }

    gates = {anm: _eval_gates(anm) for anm in (best_cf, best_up)}
    cf_g = gates[best_cf]
    up_g = gates[best_up]
    winner = best_up if (up_g["fc_dmtm_usd"], up_g["cp_dmtm_usd"]) >= (cf_g["fc_dmtm_usd"], cf_g["cp_dmtm_usd"]) else best_cf
    winner_arch = "A2.4 + UnitPrune (NoVault)" if winner == best_up else "A2.4 + CycleFlush (NoVault)"
    wg = gates[winner]

    # Deterministic verdict: strict statistical threshold requires S1 (Holm t_crit(382) & CI95>0) OR
    # conditional promotion only if S2..S5 all hold cleanly.
    if wg["all_5_pass"]:
        verdict_code = "GO_IMPLEMENT_V3_PHASE_2C_OOS_72H"
    elif wg["S2_all_3_splits_pos"] and wg["S3_v3_full_cp_nonneg"] and wg["S4_loso_all_pos"] and wg["S5_safety_m3_off"]:
        verdict_code = "CONDITIONAL_GO_PHASE_2C_PENDING_OOS_72H"
    else:
        verdict_code = "RETAIN_UNTIL_GATE_72H"

    return {
        "duel_arms": list(duel_arms),
        "best_cf": best_cf,
        "best_up": best_up,
        "winner": winner,
        "winner_arch": winner_arch,
        "duel_rows": duel_rows,
        "gates": gates,
        "verdict_code": verdict_code,
    }

# =============================================================================
# 9. 14 Independent Deterministic Self-Tests (incl. _scale_record_e8 & M3=OFF)
# =============================================================================


_RULE_NAME_TOKENS = (
    "a24",
    "antistub",
    "apply_",
    "audit_",
    "breakeven",
    "build_",
    "causal",
    "check_",
    "classify_clock",
    "compute_",
    "congestion",
    "cycle",
    "div_trunc",
    "eff_clip",
    "eval_",
    "evaluate_",
    "flush",
    "funding",
    "gross_",
    "ledger",
    "leg_fee",
    "load_",
    "lookup_",
    "loso",
    "maker_fee",
    "matrix",
    "notional_",
    "passes_",
    "position_mtm",
    "prepare_",
    "prune",
    "replay_",
    "scale_",
    "select_",
    "shield",
    "simulate_",
    "slippage",
    "summarize_",
    "taker_fee",
    "unitprune",
    "volcap",
)


def _qa_make_rec(
    uid: str,
    sym: str,
    side: str,
    entry_px_e8: int,
    qty_e8: int,
    first_fill_ts_ns: int,
    close_ts_ns: int,
    kind: str,
    *,
    arm: str = "M1_CycleV1",
    tier: str = "Tier100",
    w0_e8: int = 10_000_000_000,
    w_op_e8: int | None = None,
    exit_px_e8: int | None = None,
    real_e8: int = 0,
    open_e8: int | None = None,
    gross_e8_val: int | None = None,
    fee_in_e8_val: int | None = None,
    fee_out_e8_val: int = 0,
    funding_e8_val: int = 0,
    fill_ratio: float | None = None,
    closed_qty_e8: int = 0,
    prior_partial_net_e8: int = 0,
    rem_fee_in_e8: int | None = None,
    sig60_entry: float = 20.0,
    mae_bps: float = 0.0,
    prune_rule: str = "None",
    cut_key: str = "SYNTH",
    trade_id: int | None = 1,
) -> dict[str, Any]:
    wop = int(w0_e8 if w_op_e8 is None else w_op_e8)
    clip_e8 = (wop * CLIP_NUM) // CLIP_DEN
    n_e8 = (int(entry_px_e8) * int(qty_e8)) // E8
    fr = min(1.0, float(n_e8) / float(clip_e8)) if (fill_ratio is None and clip_e8 > 0) else float(fill_ratio or 1.0)
    side_sign = 1 if side == "Long" else -1
    fee_in = (
        int(fee_in_e8_val)
        if fee_in_e8_val is not None
        else (((n_e8 * MAKER_FEE_BPS_SCALED + (FEE_DENOM - 1)) // FEE_DENOM) if rem_fee_in_e8 is None else int(rem_fee_in_e8))
    )
    xpx = int(entry_px_e8 if exit_px_e8 is None else exit_px_e8)
    is_open = kind == "Open"
    if is_open and open_e8 is None:
        g_open = (side_sign * (xpx - int(entry_px_e8)) * int(qty_e8)) // E8
        xn_open = (xpx * int(qty_e8)) // E8
        tk_open = ((xn_open * TAKER_FEE_BPS_SCALED + (FEE_DENOM - 1)) // FEE_DENOM) if xn_open > 0 else 0
        open_val_e8 = g_open - tk_open
    else:
        open_val_e8 = int(open_e8 or 0)
    net_e8 = open_val_e8 if is_open else int(real_e8)
    g_val = int(gross_e8_val) if gross_e8_val is not None else (0 if is_open else int(real_e8) + fee_in + int(fee_out_e8_val) + int(funding_e8_val))
    hold_ns = max(0, int(close_ts_ns) - int(first_fill_ts_ns))
    aw_default = (clip_e8 * 8) // 10_000
    return {
        "uid": uid,
        "trade_id": trade_id,
        "arm": arm,
        "tier": tier,
        "w0_e8": int(w0_e8),
        "w_op_e8": wop,
        "effective_clip_e8": clip_e8,
        "w0_usd": float(w0_e8) / float(E8),
        "symbol": sym,
        "side": side,
        "side_sign": side_sign,
        "side_dir": float(side_sign),
        "kind": kind,
        "raw_kind": kind,
        "prune_rule": prune_rule,
        "is_open": is_open,
        "eval_ts_ns": int(first_fill_ts_ns),
        "signal_ts_ns": int(first_fill_ts_ns),
        "first_fill_ts_ns": int(first_fill_ts_ns),
        "close_ts_ns": int(close_ts_ns),
        "hold_ns": hold_ns,
        "hold_min": float(hold_ns) / 60e9,
        "entry_px_e8": int(entry_px_e8),
        "exit_px_e8": xpx,
        "last_exit_px_e8": 0 if is_open else xpx,
        "qty_e8": int(qty_e8),
        "rem_qty_e8": int(qty_e8),
        "closed_qty_e8": int(closed_qty_e8),
        "fill_ratio": fr,
        "notional_e8": n_e8,
        "rem_notional_e8": n_e8,
        "prior_partial_net_e8": int(prior_partial_net_e8),
        "gross_e8": g_val,
        "fee_in_e8": fee_in,
        "fee_out_e8": int(fee_out_e8_val),
        "rem_fee_in_e8": fee_in if rem_fee_in_e8 is None else int(rem_fee_in_e8),
        "funding_e8": int(funding_e8_val),
        "rem_funding_e8": int(funding_e8_val),
        "net_e8": net_e8,
        "real_e8": 0 if is_open else int(real_e8),
        "open_e8": open_val_e8 if is_open else 0,
        "avg_win_15m_e8": aw_default,
        "avg_win_30m_e8": aw_default,
        "notional_usd": float(n_e8) / float(E8),
        "rem_notional_usd": float(n_e8) / float(E8),
        "prior_partial_net_usd": float(prior_partial_net_e8) / float(E8),
        "fee_in_usd": float(fee_in) / float(E8),
        "rem_fee_in_usd": float(fee_in if rem_fee_in_e8 is None else int(rem_fee_in_e8)) / float(E8),
        "funding_usd": float(funding_e8_val) / float(E8),
        "rem_funding_usd": float(funding_e8_val) / float(E8),
        "net_usd": float(net_e8) / float(E8),
        "real_usd": 0.0 if is_open else float(real_e8) / float(E8),
        "open_usd": float(open_val_e8) / float(E8) if is_open else 0.0,
        "avg_win_15m_usd": float(aw_default) / float(E8),
        "avg_win_30m_usd": float(aw_default) / float(E8),
        "sig60_entry": float(sig60_entry),
        "mae_bps": float(mae_bps),
        "partial_fills_count": 1,
        "clock_segment": cut_key,
        "_cut_key": cut_key,
    }


def _qa_build_cut_ctx(
    recs: list[dict[str, Any]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    pulse_ts_list: list[int],
    start_ns: int,
    seal_ts: int,
    fund_e8_by_sym: dict[str, list[tuple[int, float, int]]] | None = None,
    cut_key: str = "SYNTH",
) -> dict[str, Any]:
    fund_map = fund_e8_by_sym or {}
    mkt = {
        "ticks_e8_by_sym": ticks_e8_by_sym,
        "ticks_ts_by_sym": {s: [int(x[0]) for x in v] for s, v in ticks_e8_by_sym.items()},
        "fund_e8_by_sym": fund_map,
        "fund_ts_by_sym": {s: [int(x[0]) for x in v] for s, v in fund_map.items()},
        "master_ts_list": pulse_ts_list,
    }
    cd = {
        "start_ns": int(start_ns),
        "seal_ts": int(seal_ts),
        "span_h": float(seal_ts - start_ns) / float(NS_PER_HOUR),
        "base_main": recs,
        "base_m3": [],
    }
    return build_cut_sim_context(cut_key, cd, mkt)


def _qa_arm_by_name(name: str) -> dict[str, Any]:
    for arm in LAB2_CONTROLS_REFS + LAB2_EJE1_CANDIDATES + LAB2_EJE2_CF_CANDIDATES:
        if arm["name"] == name:
            return dict(arm)
    raise KeyError(name)


def test_01_dimensional_exactness_and_near_vector() -> None:
    """1. Dimensional exactness (5%=1.640625%, 6%=1.96875% W_op) & Tier200 short vector."""
    clip_frac = Fraction(21, 64)
    f5 = Fraction(5, 100) * clip_frac
    f6 = Fraction(6, 100) * clip_frac
    assert f5 * 100 == Fraction(105, 64)
    assert f6 * 100 == Fraction(126, 64)

    w_op_200 = 20_000_000_000
    c_eff_200 = eff_clip_e8(w_op_200)
    assert c_eff_200 == 6_562_500_000
    exact_5_200 = int(f5 * w_op_200)
    assert exact_5_200 == 328_125_000
    assert unitprune_fits_cap("price", exact_5_200, c_eff_200, w_op_200, 50_000) is True
    assert unitprune_fits_cap("price", exact_5_200 + 1, c_eff_200, w_op_200, 50_000) is False

    entry_px_e8 = 249_300_000
    mark_px_e8 = 251_200_000
    qty_e8 = 2_530_000_000
    assert notional_e8(entry_px_e8, qty_e8) == 6_307_290_000
    assert gross_e8(-1, entry_px_e8, mark_px_e8, qty_e8) == -48_070_000
    assert cost_eval_e8(-1, entry_px_e8, mark_px_e8, qty_e8) == 51_565_448


def test_02_payback_lock_hard_block_and_ramp_clock_reset() -> None:
    """2. Payback Lock hard block while prune_debt_e8 > 0 & exact wait_start_ts_ns reset."""
    t0 = 1_700_000_000 * NS_PER_SEC
    epx = 1_000_000_000
    qty = 100_000_000
    mpx_50 = 995_547_552
    assert cost_eval_e8(1, epx, mpx_50, qty) == 5_000_000

    w0 = 10_000_000_000
    led = UnitPruneLedgerE8(w0_e8=w0, wallet_e8=w0, no_vault=True, pause_liq=True, m_bps=15_000)
    led.apply_unit_prune(-5_697_773, 0, t0 + 8 * NS_PER_HOUR)
    assert led.prune_debt_e8 == 8_546_659
    assert led.can_prune() is False

    blocked = False
    try:
        led.apply_unit_prune(-1_000_000, 0, t0 + 9 * NS_PER_HOUR)
    except AssertionError:
        blocked = True
    assert blocked

    led.apply_non_unitprune_close("TakeProfitSv", 3_000_000, t0 + 10 * NS_PER_HOUR)
    assert led.prune_debt_e8 == 5_546_659 and not led.can_prune()
    t_pay = t0 + 17 * NS_PER_HOUR
    led.apply_non_unitprune_close("TakeProfitSv", 7_000_000, t_pay)
    assert led.prune_debt_e8 == 0 and led.can_prune() and led.wait_start_ts_ns == t_pay


def test_03_multiplier_retention_and_pause_liq_isolation() -> None:
    """3. Payback multiplier retention (1.0x/1.25x/1.5x) & pause_liq ON vs OFF isolation."""
    w0 = 10_000_000_000
    t0 = 1_700_000_000 * NS_PER_SEC
    for m_bps, exp_debt in ((10_000, 100_000_000), (12_500, 125_000_000), (15_000, 150_000_000)):
        led = UnitPruneLedgerE8(w0_e8=w0, wallet_e8=w0, no_vault=True, pause_liq=True, m_bps=m_bps)
        led.apply_unit_prune(-100_000_000, 0, t0 + NS_PER_HOUR)
        assert led.prune_debt_e8 == exp_debt
        led.apply_non_unitprune_close("TakeProfitSv", exp_debt, t0 + 2 * NS_PER_HOUR)
        assert led.prune_debt_e8 == 0 and led.free_gain_e8 == 0

    # pause_liq ON blocks while liq_debt > 0; pause_liq OFF allows prune immediately
    led_on = UnitPruneLedgerE8(w0_e8=w0, wallet_e8=w0, no_vault=True, pause_liq=True, m_bps=10_000)
    led_on.apply_non_unitprune_close("IsolatedLiquidation", -200_000_000, t0 + NS_PER_HOUR)
    assert led_on.liq_debt_e8 == 200_000_000 and led_on.can_prune() is False

    led_off = UnitPruneLedgerE8(w0_e8=w0, wallet_e8=w0, no_vault=True, pause_liq=False, m_bps=10_000)
    led_off.apply_non_unitprune_close("IsolatedLiquidation", -200_000_000, t0 + NS_PER_HOUR)
    assert led_off.liq_debt_e8 == 200_000_000 and led_off.can_prune() is True


def test_04_scale_record_e8_compounded_liq_residual_fix() -> None:
    """4. MANDATORY FIX: _scale_record_e8 scales IsolatedLiquidation net_e8 proportionally preserving MMR/bankruptcy fee residual & drift_e8==0."""
    # Suppose original clip=32_812_500_000 ($328.125), margin=$6.5625, plus MMR+bankruptcy residual + fee_in + funding = net_e8 = -712_345_679 (-$7.12345679)
    # New clip in compounded mode = 45_123_456_789
    c_orig = 3_281_250_000
    c_new = 4_512_345_678
    t0 = 1_700_000_000 * NS_PER_SEC
    epx = 1_000_000_000
    qty = 3_281_250_000
    xpx = 805_550_000
    # Marginal gross = -638_032_812, fee_in = 6_562_500, fee_out = 1_453_634, funding = 1_200_000,
    # PLUS MMR/bankruptcy fee residual = -65_096_733 -> total net_e8 = -712_345_679
    orig_net_e8 = -712_345_679
    liq_rec = _qa_make_rec(
        "LIQ_RESID",
        "SYNTH_LIQ",
        "Long",
        epx,
        qty,
        t0 + 2 * NS_PER_HOUR,
        t0 + 3 * NS_PER_HOUR,
        "IsolatedLiquidation",
        w0_e8=10_000_000_000,
        exit_px_e8=xpx,
        real_e8=orig_net_e8,
        fee_in_e8_val=6_562_500,
        fee_out_e8_val=1_453_634,
        funding_e8_val=1_200_000,
        gross_e8_val=-703_129_545,
    )
    scaled = _scale_record_e8(liq_rec, c_new, c_orig)
    exp_net_s = div_trunc(orig_net_e8 * c_new, c_orig)
    assert scaled["net_e8"] == exp_net_s
    assert scaled["real_e8"] == exp_net_s
    assert scaled["open_e8"] == 0
    # Verify gross - fees - funding == net_e8 == exp_net_s exact to the last E8
    assert (
        int(scaled["gross_e8"])
        - int(scaled["fee_in_e8"])
        - int(scaled["fee_out_e8"])
        - int(scaled["funding_e8"])
        == exp_net_s
    )
    # Verify MMR+bankruptcy residual was NOT dropped: naive -(exit-entry)*qty_s - fees would miss residual
    naive_gross = gross_e8(1, epx, xpx, int(scaled["qty_e8"]))
    naive_net = naive_gross - int(scaled["fee_in_e8"]) - int(scaled["fee_out_e8"]) - int(scaled["funding_e8"])
    assert abs(exp_net_s - naive_net) > 50_000_000, "Residual was not present or test failed to distinguish it"

    # Full compounded simulation test with prior TP profit so w_op grows above w0 before liq_rec opens
    tp_win = _qa_make_rec(
        "WIN_COMP",
        "SYNTH_WIN",
        "Long",
        epx,
        qty,
        t0,
        t0 + 1 * NS_PER_HOUR,
        "TakeProfitSv",
        w0_e8=10_000_000_000,
        real_e8=3_752_123_456,  # +$37.52123456 -> w_op becomes 13_752_123_456
    )
    exp_c_now = (13_752_123_456 * CLIP_NUM) // CLIP_DEN
    exp_liq_net_sim = div_trunc(orig_net_e8 * exp_c_now, c_orig)
    seal = t0 + 5 * NS_PER_HOUR
    pulses = [t0 + m * NS_PER_MIN for m in range(0, 5 * 60 + 1)]
    ticks = {"SYNTH_WIN": [(t0, epx)], "SYNTH_LIQ": [(t0 + 2 * NS_PER_HOUR, epx)]}
    recs_sim = [tp_win, liq_rec]
    ctx = _qa_build_cut_ctx(recs_sim, ticks, pulses, t0, seal)
    spec = _qa_arm_by_name("R1_V4_A24_CF_NOVLT")
    sim = simulate_arm_on_cut(spec, recs_sim, ctx, exit_fee_bps_scaled=105_000, compounded=True)
    fin = {r["uid"]: r for r in sim["recs"]}
    assert int(fin["LIQ_RESID"]["net_e8"]) == exp_liq_net_sim
    assert int(fin["LIQ_RESID"]["real_e8"]) == exp_liq_net_sim
    assert int(sim["max_abs_drift_e8"]) == 0
    assert int(sim["vault_locked_e8"]) == 0
    assert int(sim["real_e8"]) == 3_752_123_456 + exp_liq_net_sim


def test_05_no_vault_conservation_and_debt_priority() -> None:
    """5. No-Vault conservation (vault_locked_e8 == 0, drift == 0) & liq_debt -> prune_debt -> free."""
    w0 = 20_000_000_000
    t0 = 1_700_000_000 * NS_PER_SEC
    led = UnitPruneLedgerE8(w0_e8=w0, wallet_e8=w0, no_vault=True, pause_liq=True, m_bps=15_000)
    led.apply_unit_prune(-100_000_000, 0, t0 + NS_PER_HOUR)
    led.apply_non_unitprune_close("IsolatedLiquidation", -200_000_000, t0 + 2 * NS_PER_HOUR)
    assert led.liq_debt_e8 == 200_000_000 and led.prune_debt_e8 == 150_000_000
    led.apply_non_unitprune_close("TakeProfitSv", 250_000_000, t0 + 3 * NS_PER_HOUR)
    assert led.liq_debt_e8 == 0 and led.prune_debt_e8 == 100_000_000
    led.apply_non_unitprune_close("TakeProfitSv", 175_000_000, t0 + 4 * NS_PER_HOUR)
    assert led.prune_debt_e8 == 0 and led.free_gain_e8 == 75_000_000
    assert led.vault_locked_e8 == 0 and led.check_drift() == 0


def test_06_v3_hyper_1200_strict_decoupling() -> None:
    """6. V3_HYPER_1200 strict decoupling: negative PruneAntiStub never alters prune_debt."""
    t0 = 1_700_000_000 * NS_PER_SEC
    w0 = 10_000_000_000
    led = UnitPruneLedgerE8(w0_e8=w0, wallet_e8=w0, no_vault=True, pause_liq=True, m_bps=15_000)
    led.apply_non_unitprune_close("PruneAntiStub", -5_000_000, t0 + NS_PER_HOUR)
    assert led.prune_debt_e8 == 0 and led.liq_debt_e8 == 0 and led.can_prune() is True and led.check_drift() == 0


def test_07_baby_immunity_tstart_8h_vs_12h_be_rescue_and_min_red() -> None:
    """7. Baby Immunity (<30m & >-250bp), T_start 8h vs 12h preserving BreakevenDecay @ 10h, & min_red=50bp."""
    assert is_protected_baby_red(20 * NS_PER_MIN, -10_000_000, 1_000_000_000) is True
    assert is_protected_baby_red(30 * NS_PER_MIN, -10_000_000, 1_000_000_000) is False

    t0 = 1_700_000_000 * NS_PER_SEC
    epx = 1_000_000_000
    qty = 100_000_000
    mpx_50 = 995_547_552  # exact 50.00 bps cost (== min_red_bps & == CONV8H lo_ppm)
    mpx_35 = 996_500_000  # ~40.48 bps cost (< 50 bps min_red_bps)
    assert cost_eval_e8(1, epx, mpx_50, qty) == 5_000_000
    assert cost_eval_e8(1, epx, mpx_35, qty) < 5_000_000
    seal = t0 + 14 * NS_PER_HOUR
    pulses = [t0 + m * NS_PER_MIN for m in range(0, 14 * 60 + 1)]
    ticks = {"SYNTH_BE": [(t0, epx), (t0 + 60 * NS_PER_MIN, mpx_50), (t0 + 10 * NS_PER_HOUR, epx)]}
    rec_be = _qa_make_rec(
        "BE10",
        "SYNTH_BE",
        "Long",
        epx,
        qty,
        t0,
        t0 + 10 * NS_PER_HOUR,
        "TakeProfitSv",
        real_e8=200_000,
        prune_rule="BreakevenDecay",
    )
    ctx = _qa_build_cut_ctx([rec_be], ticks, pulses, t0, seal)
    s8 = simulate_arm_on_cut(_qa_arm_by_name("R2_U_CAP5_M10_REF"), [rec_be], ctx, 105_000)
    s12 = simulate_arm_on_cut(_qa_arm_by_name("L2_E1_C5_T12_M10_POFF"), [rec_be], ctx, 105_000)
    assert s8["recs"][0]["kind"] == "PruneUnit" and int(s8["recs"][0]["real_e8"]) < 0
    assert s12["recs"][0]["kind"] == "TakeProfitSv" and int(s12["recs"][0]["real_e8"]) == 200_000

    # min_red_bps=50 guard blocks 40.48bp zombie even after 12h
    ticks_m = {"SYNTH_MILD": [(t0, epx), (t0 + 60 * NS_PER_MIN, mpx_35)]}
    rec_m = _qa_make_rec("MILD", "SYNTH_MILD", "Long", epx, qty, t0, seal, "Open", exit_px_e8=mpx_35)
    ctx_m = _qa_build_cut_ctx([rec_m], ticks_m, pulses, t0, seal)
    sim_m = simulate_arm_on_cut(_qa_arm_by_name("L2_E1_C5_T12_M10_POFF"), [rec_m], ctx_m, 105_000)
    assert sim_m["unit_prunes_count"] == 0 and sim_m["recs"][0]["kind"] == "Open"


def test_08_conv8h_and_a24_release_monotonicity() -> None:
    """8. CONV8H p=2 exact Fractions & A2.4 release threshold monotonicity (40 -> 45 -> 55 -> 60)."""
    lo, hi = 5_000, 50_000
    for hrs in (0, 2, 4, 6, 8, 10):
        t_frac = min(Fraction(hrs, 8), Fraction(1, 1))
        exp_conv = lo + int(Fraction(hi - lo) * (t_frac ** 2))
        assert unitprune_theta_ppm("CONV8H", lo, hi, hrs * NS_PER_HOUR) == exp_conv

    t0 = 1_700_000_000 * NS_PER_SEC
    plist = []
    for i in range(1, 200):
        s60 = 80.0 if i <= 125 else 50.0
        plist.append({"ts_ns": t0 + i * NS_PER_MIN, "sig4h_med": s60, "sig2h_med": s60})
    f40 = compute_shield_flags(plist, 40.0)
    f45 = compute_shield_flags(plist, 45.0)
    f55 = compute_shield_flags(plist, 55.0)
    f60 = compute_shield_flags(plist, 60.0)
    assert sum(f40) >= sum(f45) >= sum(f55) >= sum(f60)
    assert f40[140] == 1 and f45[140] == 1 and f55[140] == 0 and f60[140] == 0


def test_09_m3_frozen_off_invariant() -> None:
    """9. M3 SCAR-LOCK invariant: UnitPrune = OFF on M3 across all candidates (delta == $0.00)."""
    all_specs = LAB2_CONTROLS_REFS + LAB2_EJE1_CANDIDATES + LAB2_EJE2_CF_CANDIDATES
    for sp in all_specs:
        if sp["name"] != "R0_BENCH_V1_HYPER":
            assert sp["m3_frozen"] is True, f"{sp['name']} must freeze M3"


def test_10_multiple_testing_budget_368_to_382() -> None:
    """10. Multiple-testing budget: M_cum 368 -> 382 (K_lab2 == 14), t_crit(368)=4.1959 & exact t_crit(382)."""
    assert M_CUM_PREV == 368
    assert K_LAB_2 == 14
    assert M_CUM_LAB2 == 382
    assert round(t_crit_holm(368), 4) == 4.1959
    t382 = t_crit_holm(382)
    assert t382 > t_crit_holm(368) and round(t382, 4) == round(_STD_NORM.inv_cdf(1.0 - 0.01 / 764.0), 4)


def test_11_real_data_parity_and_88h_clock_partition(preloaded: dict[str, Any] | None = None) -> None:
    """11. Real-data parity (V41_30H p=1849, V3_88H p=5323, V40_38H_B1 3179/11, overlap_ns==0, gap_ns==0)."""
    if preloaded is not None:
        v40, v41_30, v3_88, tl = preloaded["v40"], preloaded["v41_30"], preloaded["v3_88"], preloaded["timeline"]
    else:
        v40 = load_vault("V40_38H")
        v41_30 = load_vault("V41_30H")
        v3_88 = load_vault("V3_88H")
        tl = build_exact_clock_dedup_timeline(v3_88, v40, v41_30)

    assert int(v41_30["pulse_seq"]) == 1849
    assert int(v3_88["pulse_seq"]) == 5323
    assert int(v41_30["latest_state"]["global_max_abs_drift_e8"]) == 0

    v40_main_b1 = prepare_normalized_records(v40, ("M1_CycleV1", "M4_CycleV1"), True)
    assert sum(1 for r in v40_main_b1 if r["kind"] == "TakeProfitSv") == 3179
    assert sum(1 for r in v40_main_b1 if r["kind"] == "IsolatedLiquidation") == 11

    assert int(tl["overlap_ns"]) == 0
    assert int(tl["gap_ns"]) == 0
    assert int(tl["v40_ns"]) + int(tl["v41_ns"]) + int(tl["v3_only_ns"]) == int(tl["total_ns"])
    assert abs(float(tl["total_span_h"]) - 88.72) < 0.05


def test_12_friction_monotonicity() -> None:
    """12. Strict friction monotonicity across maker_0 (2.0bp), taker_0 (5.5bp), taker_5 (10.5bp), taker_10 (15.5bp)."""
    t0 = 1_700_000_000 * NS_PER_SEC
    epx = 1_000_000_000
    qty = 100_000_000
    mpx_50 = 995_547_552
    seal = t0 + 16 * NS_PER_HOUR
    pulses = [t0 + m * NS_PER_MIN for m in range(0, 16 * 60 + 1)]
    ticks = {"SYNTH_F1": [(t0, epx), (t0 + 60 * NS_PER_MIN, mpx_50)]}
    recs = [_qa_make_rec("F1", "SYNTH_F1", "Long", epx, qty, t0, seal, "Open", exit_px_e8=mpx_50)]
    ctx = _qa_build_cut_ctx(recs, ticks, pulses, t0, seal)
    spec = _qa_arm_by_name("R2_U_CAP5_M10_REF")

    fees = [int(FRICTION_SCENARIOS[fk]["exit_fee_bps_scaled"]) for fk in FRICTION_ORDER]
    assert fees == [20_000, 55_000, 105_000, 155_000]
    mtms = []
    for fee_sc in fees:
        sim = simulate_arm_on_cut(spec, recs, ctx, exit_fee_bps_scaled=fee_sc)
        assert int(sim["max_abs_drift_e8"]) == 0
        mtms.append(int(sim["mtm_e8"]))
    assert mtms[0] > mtms[1] > mtms[2] > mtms[3]


def test_13_future_mutation_causality() -> None:
    """13. Future-mutation causality: t > t_eval mutations keep <= t_eval 100% identical."""
    t0 = 1_700_000_000 * NS_PER_SEC
    t_eval = t0 + 200 * NS_PER_MIN
    sym = "SYNTH_CAUSAL"
    pulses_b = [(i, t0 + i * NS_PER_MIN, 30.0 if i < 150 else 85.0, 2.0, 1.0, 100_000_000 - i * 10_000) for i in range(1, 301)]
    pulses_m = [(p[0], p[1], 9999.0 if p[1] >= t_eval else p[2], p[3], p[4], p[5] * 5 if p[1] >= t_eval else p[5]) for p in pulses_b]
    ticks_b = [(p[1], p[5]) for p in pulses_b]
    ticks_m = [(p[1], p[5]) for p in pulses_m]
    ser_b, k_b = build_causal_pulse_series({sym: pulses_b}, {sym: ticks_b}, ticks_are_e8=True)
    ser_m, k_m = build_causal_pulse_series({sym: pulses_m}, {sym: ticks_m}, ticks_are_e8=True)
    n_pre = sum(1 for t in k_b[sym] if t < t_eval)
    for rel_b in (40.0, 45.0, 55.0, 60.0):
        assert compute_shield_flags(ser_b[sym], rel_b)[:n_pre] == compute_shield_flags(ser_m[sym], rel_b)[:n_pre]


def _is_rule_or_sim_fn(name: str, explicit_names: set[str]) -> bool:
    low = name.lower()
    if (
        low.startswith("test_")
        or low.startswith("_md_")
        or low.startswith("_ast_")
        or low.startswith("_qa_")
        or low in ("run_self_tests", "main", "render_markdown_report", "print_console_report", "build_equation_line_map")
    ):
        return False
    if name in explicit_names:
        return True
    return any(tok in low for tok in _RULE_NAME_TOKENS)


def _ast_check_symbol_literal(val: str) -> str | None:
    suffix_a = "US" + "DT"
    suffix_b = "US" + "DC"
    bad_bases = ("ED" + "EN", "RIV" + "ER")
    for raw_tok in val.replace(",", " ").replace("'", " ").replace('"', " ").replace("_", " ").split():
        tok = raw_tok.strip(".,:;()[]{}`").upper()
        if (len(tok) > 4 and (tok.endswith(suffix_a) or tok.endswith(suffix_b))) or tok in bad_bases:
            return tok
    return None


def test_14_self_ast_audit(target_path: pathlib.Path | None = None) -> None:
    """14. Self-AST & hygiene audit: UTF-8 no-BOM, LF-only, 0 net imports, 0 symbol literals."""
    src_path = target_path if target_path is not None else pathlib.Path(__file__).resolve()
    raw = src_path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM in {src_path}"
    assert b"\r" not in raw, f"CRLF in {src_path}"
    tree = ast.parse(raw.decode("utf-8"), filename=str(src_path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                assert al.name.split(".")[0] not in FORBIDDEN_NET_MODULES
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in FORBIDDEN_NET_MODULES

    explicit_names = {
        getattr(v, "__name__", k)
        for k, v in globals().items()
        if callable(v) and not k.startswith("_") and not k.startswith("test_")
    }
    class_methods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and _is_rule_or_sim_fn(node.name, explicit_names):
            for it in node.body:
                if isinstance(it, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    class_methods.add(it.name)
    audited = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not (node.name in class_methods or _is_rule_or_sim_fn(node.name, explicit_names)):
                continue
            audited += 1
            for sub in ast.walk(node):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    bad = _ast_check_symbol_literal(sub.value)
                    assert bad is None, f"Symbol literal '{bad}' inside '{node.name}'"
    assert audited >= 10


def _collect_self_tests(preloaded: dict[str, Any] | None = None) -> list[tuple[str, Any]]:
    return [
        ("1. Dimensional exactness (5%=1.6406%, 6%=1.9688%) & Tier200 short vector", test_01_dimensional_exactness_and_near_vector),
        ("2. Payback Lock hard block & ramp wait_start_ts_ns reset at t_payoff", test_02_payback_lock_hard_block_and_ramp_clock_reset),
        ("3. Payback multiplier retention (1.0x/1.25x/1.5x) & pause_liq isolation", test_03_multiplier_retention_and_pause_liq_isolation),
        ("4. MANDATORY FIX: _scale_record_e8 Compounded IsolatedLiquidation residual & drift==0", test_04_scale_record_e8_compounded_liq_residual_fix),
        ("5. No-Vault conservation (vault==0, drift==0) & liq_debt -> prune_debt priority", test_05_no_vault_conservation_and_debt_priority),
        ("6. V3_HYPER_1200 strict decoupling (PruneAntiStub never alters prune_debt)", test_06_v3_hyper_1200_strict_decoupling),
        ("7. Baby Immunity (<30m & >-250bp), T_start 8h vs 12h BreakevenDecay rescue @ 10h", test_07_baby_immunity_tstart_8h_vs_12h_be_rescue_and_min_red),
        ("8. CONV8H p=2 exact Fractions & A2.4 release monotonicity (40->45->55->60)", test_08_conv8h_and_a24_release_monotonicity),
        ("9. M3 SCAR-LOCK invariant (UnitPrune=OFF across all candidates)", test_09_m3_frozen_off_invariant),
        ("10. Multiple-testing budget (M_cum=368->382, K_lab2=14, t_crit exact)", test_10_multiple_testing_budget_368_to_382),
        ("11. Real-data parity (V41_30H p=1849, V3_88H p=5323, V40 3179/11, 88.72h dedup)", lambda: test_11_real_data_parity_and_88h_clock_partition(preloaded)),
        ("12. Strict friction monotonicity (maker_0 < taker_0 < taker_5 < taker_10)", test_12_friction_monotonicity),
        ("13. Future-mutation causality (A2.4 40/45/55/60, V3_HYPER_1200)", test_13_future_mutation_causality),
        ("14. Self-AST & hygiene audit (UTF-8 no-BOM, LF-only, 0 net, 0 symbol literals)", test_14_self_ast_audit),
    ]


def run_self_tests(quiet: bool = False) -> int:
    tests = _collect_self_tests()
    for label, fn in tests:
        fn()
        if not quiet:
            print(f"[PASS] {label}")
    if not quiet:
        print(f"SELF-TEST SUMMARY: {len(tests)}/{len(tests)} PASS")
    return 0


# =============================================================================
# 10. Equation Traceability, Full Orchestration, Console & Markdown Reports
# =============================================================================


def _fn_line(fn: Any) -> int:
    if fn is None:
        return 0
    try:
        return int(inspect.getsourcelines(fn)[1])
    except Exception:
        return 0


def build_equation_line_map() -> list[dict[str, Any]]:
    script_rel = "scripts/research/lab_v42_v3_fortress_lab2.py"
    specs = [
        ("div_trunc", "i128 truncating division toward zero", div_trunc),
        ("notional_e8", "Exact E8 notional div_trunc(px * qty, E8)", notional_e8),
        ("cost_eval_e8", "Conservative 5.5bp Taker unrealized exit cost", cost_eval_e8),
        ("compute_shield_flags", "Causal A2.4 shield (sig4h >= 72, release <= {40,45,55,60})", compute_shield_flags),
        ("_scale_record_e8", "Compounded scaling preserving IsolatedLiquidation MMR/bankruptcy residual", _scale_record_e8),
        ("UnitPruneLedgerE8.apply_non_unitprune_close", "No-Vault gain cascade & pause_liq debt tracking", UnitPruneLedgerE8.apply_non_unitprune_close),
        ("UnitPruneLedgerE8.apply_unit_prune", "UnitPrune Payback Lock & prune_debt update", UnitPruneLedgerE8.apply_unit_prune),
        ("simulate_arm_on_cut", "Chronological 1m grid simulator (CycleFlush V1 / UnitPrune)", simulate_arm_on_cut),
        ("evaluate_lab2_matrix", "18-arm x 4-cut x 4-friction x 2-view evaluator (M3=OFF)", evaluate_lab2_matrix),
        ("audit_v41_30h_integrity", "V41_30H 36/36 reconciliation, 3 M3 CycleFlushes & V1 vs V2 audit", audit_v41_30h_integrity),
        ("analyze_eje1_factorials", "Eje 1 pure factorial decomposition (m, pause_liq, T_start + BE)", analyze_eje1_factorials),
        ("analyze_eje2_shield_release", "Eje 2 A2.4 release threshold sensitivity (40/45/55/60)", analyze_eje2_shield_release),
        ("run_eje3_liq_autopsy", "Eje 3 trade-by-trade extra liquidation forensic autopsy", run_eje3_liq_autopsy),
        ("build_eje3_duel_and_verdict", "Eje 3 3-way duel & deterministic promotion gates S1..S5", build_eje3_duel_and_verdict),
    ]
    out: list[dict[str, Any]] = []
    for concept, desc, fn in specs:
        ln = _fn_line(fn)
        out.append(
            {
                "concept": concept,
                "description": desc,
                "function": getattr(fn, "__qualname__", getattr(fn, "__name__", concept)),
                "line": ln,
                "location": f"{script_rel}:{ln}",
            }
        )
    return out


def _build_cuts_data(
    v40: dict[str, Any],
    v41_30: dict[str, Any],
    v3_88: dict[str, Any],
    timeline: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    bounds = timeline["bounds"]
    v3_only_bounds = timeline["v3_only_bounds"]

    v40_main = prepare_normalized_records(v40, ("M1_CycleV1", "M4_CycleV1"), True, timeline, clock_bounds=bounds)
    v40_m3 = prepare_normalized_records(v40, ("M3_Ref",), True, timeline, clock_bounds=bounds)

    v41_main = prepare_normalized_records(v41_30, ("M1_CycleV1", "M4_CycleV1"), False, timeline, clock_bounds=bounds)
    v41_m3 = prepare_normalized_records(v41_30, ("M3_CycleV1",), False, timeline, clock_bounds=bounds)

    v3o_main_raw = prepare_normalized_records(v3_88, ("M1_HiVol", "M4_18Coins"), True, timeline, v3_only_bounds=v3_only_bounds)
    v3o_m3_raw = prepare_normalized_records(v3_88, ("M3_M2Steroids12",), True, timeline, v3_only_bounds=v3_only_bounds)
    v3o_main_base = replay_v3_hold5x(v3o_main_raw, timeline, int(v3_88["seal_ts"]))
    v3o_m3_base = replay_v3_hold5x(v3o_m3_raw, timeline, int(v3_88["seal_ts"]))

    v3f_main_raw = prepare_normalized_records(v3_88, ("M1_HiVol", "M4_18Coins"), True, timeline, clock_bounds=bounds)
    v3f_m3_raw = prepare_normalized_records(v3_88, ("M3_M2Steroids12",), True, timeline, clock_bounds=bounds)
    v3f_main_base = replay_v3_hold5x(v3f_main_raw, timeline, int(v3_88["seal_ts"]))
    v3f_m3_base = replay_v3_hold5x(v3f_m3_raw, timeline, int(v3_88["seal_ts"]))

    return {
        "V40_38H_B1": {
            "start_ns": int(v40["run_start_ns"]),
            "seal_ts": int(v40["seal_ts"]),
            "span_h": float(v40["elapsed_h"]),
            "raw_main": v40_main,
            "base_main": v40_main,
            "raw_m3": v40_m3,
            "base_m3": v40_m3,
            "vault": v40,
            "series": v40.get("series", {}),
            "ts_keys": v40.get("ts_keys", {}),
        },
        "V41_30H": {
            "start_ns": int(v41_30["run_start_ns"]),
            "seal_ts": int(v41_30["seal_ts"]),
            "span_h": float(v41_30["elapsed_h"]),
            "raw_main": v41_main,
            "base_main": v41_main,
            "raw_m3": v41_m3,
            "base_m3": v41_m3,
            "vault": v41_30,
            "series": v41_30.get("series", {}),
            "ts_keys": v41_30.get("ts_keys", {}),
        },
        "V3_ONLY": {
            "start_ns": int(v3_88["run_start_ns"]),
            "seal_ts": int(v3_88["seal_ts"]),
            "span_h": float(timeline["v3_only_h"]),
            "raw_main": v3o_main_raw,
            "base_main": v3o_main_base,
            "raw_m3": v3o_m3_raw,
            "base_m3": v3o_m3_base,
            "vault": v3_88,
            "series": v3_88.get("series", {}),
            "ts_keys": v3_88.get("ts_keys", {}),
        },
        "V3_88H_FULL": {
            "start_ns": int(v3_88["run_start_ns"]),
            "seal_ts": int(v3_88["seal_ts"]),
            "span_h": float(v3_88["elapsed_h"]),
            "raw_main": v3f_main_raw,
            "base_main": v3f_main_base,
            "raw_m3": v3f_m3_raw,
            "base_m3": v3f_m3_base,
            "vault": v3_88,
            "series": v3_88.get("series", {}),
            "ts_keys": v3_88.get("ts_keys", {}),
        },
    }


def build_full_lab2_payload(
    repo_root: pathlib.Path | str | None = None,
    boot_reps: int = BOOT_REPS,
) -> dict[str, Any]:
    v40 = load_vault("V40_38H", repo_root=repo_root)
    v41_30 = load_vault("V41_30H", check_legacy=True, repo_root=repo_root)
    v3_88 = load_vault("V3_88H", repo_root=repo_root)

    timeline = build_exact_clock_dedup_timeline(v3_88, v40, v41_30)
    cuts_data = _build_cuts_data(v40, v41_30, v3_88, timeline)

    bloque_a = run_bloque_a(v40, v41_30, v3_88, timeline)
    matrix = evaluate_lab2_matrix(cuts_data, timeline, boot_seed=BOOT_SEED, boot_reps=int(boot_reps))
    eje1 = analyze_eje1_factorials(matrix)
    eje2 = analyze_eje2_shield_release(matrix)
    best_cf, best_up = _select_finalists(matrix)
    eje3_autopsy = run_eje3_liq_autopsy(matrix, best_cf, best_up)
    eje3_duel = build_eje3_duel_and_verdict(matrix, best_cf, best_up)

    # Strip heavy non-serializable simulation caches from matrix before returning payload
    matrix_clean = {
        "meta": matrix["meta"],
        "arms": matrix["arms"],
        "invariants": matrix["invariants"],
    }

    test_labels: list[str] = []
    preloaded = {"v40": v40, "v41_30": v41_30, "v3_88": v3_88, "timeline": timeline}
    for label, fn in _collect_self_tests(preloaded=preloaded):
        fn()
        test_labels.append(label)

    return {
        "lab_id": "LAB_V42_V3_FORTRESS_LAB2",
        "epistemic_tags": ["[EMPIRICAL_REAL]", "[COUNTERFACTUAL_MODEL]", "[BOUNDED_EV_MODEL]"],
        "multiple_testing": {
            "m_cum_prev": M_CUM_PREV,
            "k_lab_2": K_LAB_2,
            "m_cum_lab2": M_CUM_LAB2,
            "t_crit_368": float(t_crit_holm(M_CUM_PREV)),
            "t_crit_382": float(t_crit_holm(M_CUM_LAB2)),
            "boot_seed": BOOT_SEED,
            "boot_reps": int(boot_reps),
        },
        "vault_meta": {
            "V40_38H": {"run_start_ns": int(v40["run_start_ns"]), "seal_ts": int(v40["seal_ts"]), "pulse_seq": int(v40["pulse_seq"]), "elapsed_h": float(v40["elapsed_h"])},
            "V41_30H": {"run_start_ns": int(v41_30["run_start_ns"]), "seal_ts": int(v41_30["seal_ts"]), "pulse_seq": int(v41_30["pulse_seq"]), "elapsed_h": float(v41_30["elapsed_h"])},
            "V3_88H": {"run_start_ns": int(v3_88["run_start_ns"]), "seal_ts": int(v3_88["seal_ts"]), "pulse_seq": int(v3_88["pulse_seq"]), "elapsed_h": float(v3_88["elapsed_h"])},
        },
        "clock_dedup": {
            "segments": timeline["segments"],
            "overlap_ns": int(timeline["overlap_ns"]),
            "gap_ns": int(timeline["gap_ns"]),
            "v40_ns": int(timeline["v40_ns"]),
            "v41_ns": int(timeline["v41_ns"]),
            "v3_only_ns": int(timeline["v3_only_ns"]),
            "total_ns": int(timeline["total_ns"]),
            "v40_h": float(timeline["v40_h"]),
            "v41_h": float(timeline["v41_h"]),
            "v3_only_h": float(timeline["v3_only_h"]),
            "total_span_h": float(timeline["total_span_h"]),
            "master_pulses": len(timeline.get("master_ts_list", [])),
        },
        "bloque_a": bloque_a,
        "lab2_matrix": matrix_clean,
        "eje1": eje1,
        "eje2": eje2,
        "eje3_autopsy": eje3_autopsy,
        "eje3_duel": eje3_duel,
        "equation_line_map": build_equation_line_map(),
        "self_test_summary": {
            "passed": len(test_labels),
            "total": len(test_labels),
            "all_pass": len(test_labels) == 14,
            "tests": test_labels,
        },
    }


def _md_f(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool):
        return float(default)
    try:
        x = float(val)
    except (TypeError, ValueError):
        return float(default)
    return x if math.isfinite(x) else float(default)


def _md_i(val: Any, default: int = 0) -> int:
    if val is None or isinstance(val, bool):
        return int(default)
    try:
        return int(val)
    except (TypeError, ValueError):
        return int(default)


def _md_usd(val: Any, signed: bool = False) -> str:
    return fmt_usd(_md_f(val, 0.0), signed=signed)


def _md_num(val: Any, dec: int = 2, signed: bool = False) -> str:
    v = _md_f(val, 0.0)
    fmt = f"{{:{'+' if signed else ''},.{dec}f}}"
    return fmt.format(v)


def _md_pct(val: Any, dec: int = 2, signed: bool = False) -> str:
    return _md_num(val, dec=dec, signed=signed) + "%"


def _md_ci(lo: Any, hi: Any) -> str:
    return f"[{_md_usd(lo, True)}, {_md_usd(hi, True)}]"


def _md_table(headers: list[str], aligns: list[str], rows: list[list[str]]) -> list[str]:
    sep_map = {"l": "---", "r": "---:", "c": ":---:"}
    out = ["| " + " | ".join(headers) + " |", "| " + " | ".join(sep_map.get(a, "---") for a in aligns) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return out


def render_markdown_report(payload: dict[str, Any]) -> str:
    """Render deterministic, wall-clock-free institutional Spanish Markdown report."""
    mt = payload["multiple_testing"]
    cd = payload["clock_dedup"]
    vm = payload["vault_meta"]
    ba = payload["bloque_a"]
    ig = ba["v41_30h_integrity"]["integrity"]
    lm = payload["lab2_matrix"]
    meta = lm["meta"]
    arms = lm["arms"]
    inv = lm["invariants"]
    e1 = payload["eje1"]
    e2 = payload["eje2"]
    e3a = payload["eje3_autopsy"]
    e3d = payload["eje3_duel"]
    sts = payload["self_test_summary"]
    comb_key = meta["combined_key"]

    def _m(nm: str, view: str = "fixed_clip", ck: str = comb_key, coh: str = "M1+M4", fric: str = PRIMARY_FRICTION_KEY) -> dict[str, Any]:
        return arms[nm]["views"][view]["frictions"][fric]["cuts"][ck][coh]

    lines: list[str] = [
        "# VORTEX-ALFA-4.2 — Fase 2B: `LAB_V42_V3_FORTRESS_LAB2` (88.72h Desduplicadas, `M1+M4`, `M3=OFF`)",
        "",
        (
            f"> **Modo (`SCAR-LOCK` / `ZERO-PROD-TOUCH`)**: `100% OFFLINE / READ-ONLY` (`0` llamadas de red, "
            f"`0` bytes en `src/`, `tests/`, `deploy/`, `Cargo.*`; `_scale_record_e8` corregido para preservar residuo MMR/bankruptcy fee en `IsolatedLiquidation` Compounded; "
            f"`M3` congelado `UnitPrune=OFF`; `no_vault_violations={inv['no_vault_violations']}`, `drift_zero_all={inv['drift_zero_all']}`) | "
            f"**Etiquetas Epistémicas**: `[EMPIRICAL_REAL]`, `[COUNTERFACTUAL_MODEL]`, `[BOUNDED_EV_MODEL]` | "
            f"**Corte Vivo `V41_30H`**: `p={ig['pulse_seq']:,}` (`{ig['elapsed_h']:.4f}h`) | "
            f"**Unión Disjunta `{comb_key}`**: **`{cd['total_span_h']:.4f}h`** (`overlap_ns={cd['overlap_ns']}`, `gap_ns={cd['gap_ns']}`) | "
            f"**Separado (`{FULL_V3_CUT_KEY}`)**: `{vm['V3_88H']['elapsed_h']:.4f}h` (`p={vm['V3_88H']['pulse_seq']:,}`) | "
            f"**Multiple Testing**: `M_cum={mt['m_cum_prev']} -> {mt['m_cum_lab2']}` (`K_lab2={mt['k_lab_2']}`, "
            f"`t_crit(368)={mt['t_crit_368']:.4f}`, `t_crit(382)={mt['t_crit_382']:.4f}`) | "
            f"**Veredicto Frío**: **`{e3d['verdict_code']}`** (`Ganador={e3d['winner']}` — `{e3d['winner_arch']}`)"
        ),
        "",
        "---",
        "",
        "## 0. Partición Exacta del Reloj (`COMBINED_DEDUP_88H`) `[EMPIRICAL_REAL]`",
        "",
    ]

    seg_rows: list[list[str]] = []
    seg_inc = {"V3_ONLY_PRE": "`V3_ONLY`", "OVERLAP_V40": "`V40_38H_B1`", "V3_ONLY_GAP": "`V3_ONLY`", "OVERLAP_V41": "`V41_30H`", "V3_ONLY_POST": "`V3_ONLY`"}
    for s in cd["segments"]:
        seg_rows.append([
            f"`{s['name']}`",
            f"`{ts_utc(s['start_ns'])} -> {ts_utc(s['end_ns'])}`",
            f"`{s['dur_ns']:,}`",
            f"`{s['hours']:.4f}`",
            seg_inc.get(s["name"], "`DISJOINT`"),
        ])
    seg_rows.append([
        f"**Total `{comb_key}`**",
        f"`{ts_utc(cd['segments'][0]['start_ns'])} -> {ts_utc(cd['segments'][-1]['end_ns'])}`",
        f"**`{cd['total_ns']:,}`**",
        f"**`{cd['total_span_h']:.4f}`**",
        f"**`overlap_ns={cd['overlap_ns']}, gap_ns={cd['gap_ns']}`**",
    ])
    lines.extend(_md_table(["Segmento", "Ventana UTC", "Nanosegundos", "Horas", "Inclusión"], ["l", "l", "r", "r", "l"], seg_rows))

    lines.extend([
        "",
        "---",
        "",
        f"## 1. `[EMPIRICAL_REAL]` Bloque A — Salud Viva `V41_30H` (`p={ig['pulse_seq']:,}`), `3` CycleFlush Reales en `M3` y Divergencia `M3CycleV1` vs `M3CycleV2`",
        "",
    ])

    health_rows = [
        ["Horizonte sellado (`V41_30H`)", f"`p = {ig['pulse_seq']:,}` (`{ig['elapsed_h']:.4f}h`, `run_id = {ig['run_id']}`)", "**PASS**"],
        ["Drifts E8 (global / trade / regime)", f"`{ig['global_max_abs_drift_e8']}` / `{ig['max_trade_drift_e8']}` / `{ig['max_regime_drift_e8']}` (`trade_eq_bad={ig['trade_eq_bad']}`)", "**PASS**"],
        ["Reconciliación `36/36` portafolios", f"`recon={ig['recon_ok']}/36`, `wallet={ig['wallet_eq_ok']}/36`, `mtm={ig['mtm_eq_ok']}/36`, `upnl={ig['upnl_ok']}/36`, `cnt={ig['cnt_ok']}/36`, `fund_open={ig['fund_open_ok']}/36`", "**PASS**"],
        ["Higiene JSONL & telemetría", f"`echo_zero={ig['echo_zero']}`, `mid_cov={ig['mid_cov_pct']:.2f}%` (`{ig['ok_mid']:,}/{ig['total_mid']:,}`), `corrupt={ig['corrupt']}`, `partial_tail={ig['partial_tail']}`, `gt_seal={ig['gt_seal']}`, `legacy={ig['legacy_hits']}`", "**PASS**"],
        ["Liquidaciones desde `29.82h`", f"`liqs_after_29_82h = {ig['liqs_after_29_82h_count']}` (total `V41_30H` Liqs = `{ig['total_liqs_v41']}`)", "**PASS**"],
        ["`CycleFlush` reales & paridad V1/V2", f"`cycle_flush_events={ig['cycle_flush_events_total']}`, `cycles_completed={ig['cycles_completed_total']}`, `M1/M4 V1==V2: {ig['m1_m4_parity_ok']}`, `M3 divergencia real: {ig['m3_diverged_real']}`", "**VERIFICADO**"],
    ]
    lines.extend(_md_table(["Check `V41_30H`", "Valor Observado", "Estado"], ["l", "l", "c"], health_rows))

    lines.extend(["", "### 1.1 Los `3` Eventos Reales `cycle_flush` en `M3` (`V41_30H`) `[EMPIRICAL_REAL]`", ""])
    cf_evs = ba["v41_30h_integrity"]["cycle_flush_events"]
    cf_rows: list[list[str]] = []
    for fe in cf_evs:
        th_str = f"{float(fe['theta_pct']):.2f}%" if fe.get("theta_pct") is not None else "N/A"
        rc_str = f"{float(fe['ratio_pct']):.2f}%" if fe.get("ratio_pct") is not None else "N/A"
        cf_rows.append([
            f"`{fe['arm_dir']}`",
            f"`{fe['tier']}`",
            f"`{ts_utc(fe['ts_ns'])}` (`{fe['elapsed_h']:.2f}h`)",
            f"`{th_str}` / `{rc_str}`",
            f"`{_md_usd(fe['g_cycle_usd'], True)}`",
            f"`{_md_usd(fe['actual_red_cost_usd'])}`",
            f"`{_md_usd(fe['net_post_usd'], True)}`",
            f"`{_md_usd(fe['vault_transfer_usd'])}`",
            f"`{fe['reds_closed']}` (`babies={fe['babies_spared']}`)",
        ])
    lines.extend(_md_table(["Brazo", "Tier", "Timestamp UTC (`el_h`)", "`theta/r_c%`", "`G_c$`", "`L_mat$`", "`NetPost$`", "`VaultSweep$`", "`RedsClosed`"], ["l", "l", "l", "r", "r", "r", "r", "r", "r"], cf_rows))

    def _fmt_m3_theta(val: Any, state: str) -> str:
        return f"{int(val)}bp" if val is not None else f"{state or 'LOCKED_24H'} (reset)"

    lines.extend(["", "### 1.2 Divergencia Real `M3CycleV1` vs `M3CycleV2` por Tier (`V41_30H`) `[EMPIRICAL_REAL]`", ""])
    m3_diff_rows: list[list[str]] = []
    for d in ba["v41_30h_integrity"]["m3_v1_v2_diff"]:
        v1_th = _fmt_m3_theta(d["v1_theta_bps"], str(d.get("v1_state", "")))
        v2_th = _fmt_m3_theta(d["v2_theta_bps"], str(d.get("v2_state", "")))
        m3_diff_rows.append([
            f"`{d['tier']}`",
            f"`{d['v1_cycles']}` / `{d['v2_cycles']}`",
            f"`{v1_th}` / `{v2_th}`",
            f"`{d['v1_flushed_tr']}` / `{d['v2_flushed_tr']}`",
            f"`{_md_usd(d['v1_vault_usd'])}` / `{_md_usd(d['v2_vault_usd'])}`",
            f"`{_md_usd(d['v1_real_usd'], True)}` / `{_md_usd(d['v2_real_usd'], True)}`",
            f"`{_md_usd(d['v1_eq_delta_usd'], True)}` / `{_md_usd(d['v2_eq_delta_usd'], True)}`",
            f"**`{_md_usd(d['delta_mtm_v2_vs_v1_usd'], True)}`**",
        ])
    lines.extend(_md_table(["Tier", "`Cycles V1/V2`", "`theta V1/V2`", "`FlushTr V1/V2`", "`Vault$ V1/V2`", "`Real$ V1/V2`", "`MTM ΔW0$ V1/V2`", "`ΔMTM (V2-V1)$`"], ["l", "c", "c", "c", "r", "r", "r", "r"], m3_diff_rows))

    lines.extend([
        "",
        "---",
        "",
        "## 2. `[COUNTERFACTUAL_MODEL]` Fix `_scale_record_e8`, Matriz Completa `18` Brazos (`M1+M4`, `M3=OFF`) & Eje 1 Factorial",
        "",
        "- **Fix contable `_scale_record_e8`**: En modo `Compounded`, toda `IsolatedLiquidation` escala `net_e8` directamente mediante `div_trunc(orig_net_e8 * c_eff_now, c_orig)` preservando el residuo exacto de margen (`MMR + bankruptcy fee`) y manteniendo `gross_e8 - fee_in_e8 - fee_out_e8 - funding_e8 == real_e8` y `drift_e8 == 0` al último E8.",
        "- **Paridad `A2.4` base vs Lab 1**: En Lab 2, la base `A2.4` fija entrada `med_4h >= 72` y liberación `med_2h <= 40` (`R1`, `R2`, `R3`, Eje 1); `L2_E2_*_REL45` (`med_2h <= 45`) corresponde al umbral de liberación usado históricamente en Lab 1.",
        "",
        f"### 2.1 Matriz de `18` Brazos en `{comb_key}` (`M1+M4`, `taker_5 = 10.5 bps`) — `Fixed-Clip` y `Compounded` + `M3=OFF` Check",
        "",
    ])

    all_rows: list[list[str]] = []
    for nm in meta["all_arms"]:
        fc = _m(nm, "fixed_clip")
        cp = _m(nm, "compounded")
        m3f = _m(nm, "fixed_clip", comb_key, "M3")
        st = fc.get("stats", {})
        all_rows.append([
            f"`{nm}`",
            f"`{_md_usd(fc['d_mtm_vs_r0_usd'], True)}`",
            f"`{_md_num(fc['ev_bps_per_clip'], 2, True)}`",
            f"`{_md_pct(fc['max_dd_pct'])}`",
            f"`{_md_num(fc['calmar'])}`",
            f"{fc['liqs']}",
            f"{fc['unit_prunes_count']}",
            f"`{_md_num(fc['payback_locked_hours'], 1)}`",
            f"`{_md_usd(cp['mtm_usd'], True)}`",
            f"**`{_md_usd(cp['d_mtm_vs_r0_usd'], True)}`**",
            f"`{_md_usd(m3f['d_mtm_vs_r0_usd'], True)}`",
            f"`{_md_ci(st.get('boot_ci95_lo_usd'), st.get('boot_ci95_hi_usd'))}`",
            f"`{_md_num(st.get('t_nw'), 2, True)}`",
        ])
    lines.extend(_md_table(
        ["Brazo", "`FC ΔMTM$`", "`EV(bp)`", "`MaxDD%`", "`Calmar`", "`Liqs`", "`UP`", "`LockH`", "`CP E_MTM$`", "`CP ΔMTM$`", "`M3 Δ$`", "`Boot 95% CI (2k)`", "`t_NW`"],
        ["l", "r", "r", "r", "r", "r", "r", "r", "r", "r", "r", "l", "r"],
        all_rows,
    ))

    lines.extend(["", "### 2.2 Eje 1 — Descomposición Factorial Pura (`m`, `pause_liq`, `T_start` + Rescates `BreakevenDecay 8h-12h`)", ""])
    e1_rows: list[list[str]] = []
    for grp in (e1["m_effects"], e1["pause_liq_effects"], e1["t_start_effects"]):
        for row in grp:
            extra = "-"
            if "be_8_12h_preserved_cnt" in row:
                extra = f"BE(8-12h)={row['be_8_12h_preserved_cnt']} ({_md_usd(row['be_8_12h_preserved_usd'], True)}), BE(>=8h)={row['be_ge8h_preserved_cnt']}, TP(8-12h)={row['tp_8_12h_all_preserved_cnt']}"
            e1_rows.append([
                f"`{row['label']}`",
                row["context"],
                f"`{row['from_arm']}` -> `{row['to_arm']}`",
                f"**`{_md_usd(row['delta_fc_dmtm'], True)}`**",
                f"`{_md_usd(row['delta_cp_dmtm'], True)}`",
                f"`{row['delta_liqs']:+d}`",
                f"`{row['delta_up']:+d}`",
                extra,
            ])
    lines.extend(_md_table(["Efecto Marginal", "Celdas Fijas", "Comparación", "`ΔFC dMTM$`", "`ΔCP dMTM$`", "`ΔLiqs`", "`ΔUP`", "Rescates `BreakevenDecay`"], ["l", "l", "l", "r", "r", "r", "r", "l"], e1_rows))
    be_8_12_cnt = e1["t_start_effects"][0]["be_8_12h_preserved_cnt"] if e1["t_start_effects"] else 0
    lines.extend([
        "",
        f"- **Nota física `T_start: 8h -> 12h`**: Preserva `{be_8_12_cnt}` rescates gratuitos de `BreakevenDecay` entre `8h` y `12h` y mejora `V41_30H`, mientras que `V3_ONLY` domina el delta agregado porque `T_start=8h` con `pause_liq=OFF` poda un zombi profundo en la ventana `8h..12h` antes de que exceda el cap de `5%/6%`.",
    ])

    lines.extend([
        "",
        "---",
        "",
        f"## 3. Eje 2 — Sensibilidad de Salida del Escudo `A2.4` (`med_2h <= {{40, 45, 55, 60}}`) `[COUNTERFACTUAL_MODEL]`",
        "",
        f"> Ancla UnitPrune seleccionada deterministamente entre `R2 + 8` de Eje 1: **`{e2['up_anchor']}`**.",
        "",
    ])
    e2_rows: list[list[str]] = []
    for fam_lbl, rlist in (("CycleFlush (NoVault)", e2["cf_rows"]), (f"UnitPrune ({e2['up_anchor']})", e2["up_rows"])):
        for r in rlist:
            e2_rows.append([
                fam_lbl,
                f"`{r['arm']}` (`<={r['release_bps']}`)",
                f"{r['a24_blocked_n']:,}",
                f"{r['tp_sac_cnt']:,} (`{r['tp_rescued_vs_rel40']:+d}` vs 40)",
                f"`{_md_usd(r['v40_fc_dmtm'], True)}` (`{_md_usd(r['v40_gain_vs_rel40'], True)}`)",
                f"`{_md_usd(r['v41_fc_dmtm'], True)}` (`Lq={r['v41_liqs']}`)",
                f"`{_md_usd(r['v3_only_fc_dmtm'], True)}`",
                f"**`{_md_usd(r['comb_fc_dmtm'], True)}`** (`{_md_usd(r['comb_gain_vs_rel40'], True)}`)",
                f"`{_md_usd(r['comb_cp_dmtm'], True)}`",
                f"`{_md_usd(r['ex_edrv_fc'], True)}`",
                f"`{_md_usd(r['v3_full_fc_dmtm'], True)}`",
            ])
    lines.extend(_md_table(
        ["Familia", "Brazo (`med_2h <=`)", "`A2.4 Blk`", "`TP Sac (Resc.)`", "`V40_38H_B1` (`Δ vs 40`)", "`V41_30H` (`Liqs`)", "`V3_ONLY`", "`COMBINED FC` (`Δ`)", "`COMBINED CP`", "`Ex-ED/RV$`", "`V3_88H_FULL` (Sep.)"],
        ["l", "l", "r", "r", "r", "r", "r", "r", "r", "r", "r"],
        e2_rows,
    ))

    lines.extend([
        "",
        "---",
        "",
        f"## 4. Eje 3 — Autopsia Trade-a-Trade de Liquidaciones Extra & Duelo Final 3-Way (`{e3d['winner']}`)",
        "",
        f"### 4.1 Autopsia Forense de Liquidaciones Extra en `{e3a['best_up']}` y `R2_U_CAP5_M10_REF` Evitadas por `R1_V4_A24_CF_NOVLT` `[COUNTERFACTUAL_MODEL]`",
        "",
    ])
    aut_rows: list[list[str]] = []
    for row in e3a["combined_fc"]:
        aut_rows.append([
            f"`{row['segment']}`",
            f"`{row['arm']}`",
            f"`{row['tier']}`",
            f"`{row['trade_id']}`",
            f"`{row['symbol']} {row['side']}`",
            f"`{row['entry_ts_utc']} -> {row['liq_ts_utc']}`",
            f"`{row['hold_h']:.2f}h`",
            f"`{_md_usd(row['liq_loss_usd'], True)}`",
            row["r1_avoid_reason"],
            f"`{row['best_up_kind']}`: {row['best_up_reason']}",
            f"`{row['r2_kind']}`: {row['r2_reason']}",
        ])
    if aut_rows:
        lines.extend(_md_table(
            ["Segmento", "Brazo", "Tier", "`trade_id`", "Símbolo / Lado", "`entry -> liq` (UTC)", "`hold_h`", "`liq_loss$`", "Motivo Evitación `R1`", f"Motivo `{e3a['best_up']}`", "Motivo `R2`"],
            ["l", "l", "l", "r", "l", "l", "r", "r", "l", "l", "l"],
            aut_rows,
        ))
    else:
        lines.append("- `0` liquidaciones extra detectadas en `COMBINED_DEDUP_88H`.")

    if e3a["v3_full_fc"]:
        lines.extend(["", "#### Liquidaciones Extra en `V3_88H_FULL` (Separado) `[COUNTERFACTUAL_MODEL]`", ""])
        v3_aut_rows = [
            [
                f"`{row['segment']}`", f"`{row['arm']}`", f"`{row['tier']}`", f"`{row['trade_id']}`",
                f"`{row['symbol']} {row['side']}`", f"`{row['hold_h']:.2f}h`", f"`{_md_usd(row['liq_loss_usd'], True)}`",
                row["r1_avoid_reason"], f"`{row['best_up_kind']}`: {row['best_up_reason']}", f"`{row['r2_kind']}`: {row['r2_reason']}",
            ]
            for row in e3a["v3_full_fc"]
        ]
        lines.extend(_md_table(
            ["Segmento", "Brazo", "Tier", "`trade_id`", "Símbolo / Lado", "`hold_h`", "`liq_loss$`", "Motivo `R1`", f"Motivo `{e3a['best_up']}`", "Motivo `R2`"],
            ["l", "l", "l", "r", "l", "r", "r", "l", "l", "l"],
            v3_aut_rows,
        ))

    lines.extend([
        "",
        "### 4.2 Duelo Final 3-Way (`M1+M4`, `taker_5 = 10.5 bps` + Sensibilidad 4 Fricciones) `[COUNTERFACTUAL_MODEL]` / `[BOUNDED_EV_MODEL]`",
        "",
    ])
    k_sym0 = f"LOSO_Ex_{DIAG_LOSO_SYMS[0][:-4]}"
    k_sym1 = f"LOSO_Ex_{DIAG_LOSO_SYMS[1][:-4]}"
    duel_tbl: list[list[str]] = []
    for anm in e3d["duel_arms"]:
        dr = e3d["duel_rows"][anm]
        fc, cp = dr["fc_comb"], dr["cp_comb"]
        st, lo = dr["stats_fc"], dr["loso_fc"]
        t1 = lo.get("LOSO_Ex_Top1", {})
        duel_tbl.append([
            f"`{anm}`",
            f"`{_md_usd(fc['d_mtm_vs_r0_usd'], True)}` (`{_md_num(fc['ev_bps_per_clip'], 2, True)}bp`)",
            f"`{_md_usd(cp['mtm_usd'], True)}` / **`{_md_usd(cp['d_mtm_vs_r0_usd'], True)}`**",
            f"`{_md_pct(fc['max_dd_pct'])}` / `{_md_num(fc['calmar'])}`",
            f"{fc['liqs']} (`{dr['fc_v40']['liqs']}/{dr['fc_v41']['liqs']}/{dr['fc_v3o']['liqs']}`)",
            f"{fc['unit_prunes_count']} / {fc['cycle_flushes_count']}",
            f"`{_md_usd((lo.get('Ex-ED/RV') or {}).get('d_mtm_usd'), True)}`",
            f"`{_md_usd((lo.get(k_sym0) or {}).get('d_mtm_usd'), True)}` / `{_md_usd((lo.get(k_sym1) or {}).get('d_mtm_usd'), True)}` / `{_md_usd(t1.get('d_mtm_usd'), True)}` (`{t1.get('top1_symbol', '-')}`)",
            f"`{_md_usd(dr['fc_v40']['d_mtm_vs_r0_usd'], True)}` / `{_md_usd(dr['fc_v41']['d_mtm_vs_r0_usd'], True)}` / `{_md_usd(dr['fc_v3o']['d_mtm_vs_r0_usd'], True)}`",
            f"`{_md_usd(dr['fc_v3f']['d_mtm_vs_r0_usd'], True)}` (CP `{_md_usd(dr['cp_v3f']['d_mtm_vs_r0_usd'], True)}`)",
            f"`{_md_ci(st.get('boot_ci95_lo_usd'), st.get('boot_ci95_hi_usd'))}` / `t={_md_num(st.get('t_nw'), 2, True)}`",
            f"`{_md_num(fc['slot_h_freed_vs_r0'], 1, True)}h`",
        ])
    lines.extend(_md_table(
        ["Finalista", "`FC ΔMTM$ (EV)`", "`CP E_MTM$ / ΔMTM$`", "`DD% / Cal`", "`Liqs (V40/V41/V3o)`", "`UP/CF`", "`Ex-ED/RV$`", "`LOSO (ED/RV/Top1)`", "`Splits (V40/V41/V3o)`", "`V3_88H_FULL` (Sep.)", "`CI95(2k) / t_NW`", "`SlotH_Freed` `[BOUNDED_EV]`"],
        ["l", "r", "r", "r", "c", "c", "r", "l", "l", "l", "l", "r"],
        duel_tbl,
    ))

    lines.extend(["", "#### Sensibilidad 4 Fricciones en Finalistas (`maker_0 2.0bp / taker_0 5.5bp / taker_5 10.5bp / taker_10 15.5bp`)", ""])
    fr_rows: list[list[str]] = []
    for anm in e3d["duel_arms"]:
        dr = e3d["duel_rows"][anm]
        for view_lbl, src_f in (("fixed_clip", dr["frictions_fc"]), ("compounded", dr["frictions_cp"])):
            fr_rows.append([
                f"`{anm}`",
                f"`{view_lbl}`",
                *[f"`{_md_usd(src_f[fk]['d_mtm_vs_r0_usd'], True)}` (`{_md_usd(src_f[fk]['mtm_usd'], True)}`)" for fk in FRICTION_ORDER],
            ])
    lines.extend(_md_table(["Finalista", "Vista", "`maker_0 (2.0bp)`", "`taker_0 (5.5bp)`", "`taker_5 (10.5bp)`", "`taker_10 (15.5bp)`"], ["l", "l", "r", "r", "r", "r"], fr_rows))

    fmav = inv["friction_monotonicity_by_arm_view"]
    mono_fails = sorted(k for k, v in fmav.items() if not v.get("passed"))
    cf_slot_h = e3d["duel_rows"][e3d["best_cf"]]["fc_comb"]["slot_h_freed_vs_r0"]
    up_slot_h = e3d["duel_rows"][e3d["best_up"]]["fc_comb"]["slot_h_freed_vs_r0"]
    win_cp_mono = bool((fmav.get(f"{e3d['winner']}|compounded") or {}).get("passed", False))
    lines.extend([
        "",
        f"- **Monotonicidad de fricción (`friction_monotonicity_all = {inv['friction_monotonicity_all']}`)**: "
        + ("Todos los pares `arm|view` cumplieron monotonicidad estricta." if not mono_fails else f"`{len(mono_fails)}/{len(fmav)}` pares mostraron saltos discretos en umbrales de `prune_debt`/`CycleFlush`: `{', '.join(mono_fails)}`."),
        (
            f"- **`[BOUNDED_EV_MODEL]` Capacidad liberada y monotonicidad**: `SlotH_Freed` (`{cf_slot_h:+.1f}h` `{e3d['best_cf']}` / `{up_slot_h:+.1f}h` `{e3d['best_up']}`) "
            f"se reporta estrictamente como cota de capacidad liberada sin inyectar trades sintéticos ni ficticios; los saltos discretos en `fixed_clip` ocurren cuando mayor fricción de salida "
            f"desplaza por `1` pulso el cruce de `prune_debt` en el Payback Lock (`compounded` en el ganador `{e3d['winner']}` mantiene monotonicidad estricta={win_cp_mono} across las 4 fricciones)."
        ),
        f"- **Invariantes**: `drift_zero_all={inv['drift_zero_all']}`, `no_vault_violations={inv['no_vault_violations']}`, `m3_frozen_violations={inv['m3_frozen_violations']}`, `double_prune_violations={inv['double_prune_violations']}`, `realized_sum_mismatches={inv['realized_sum_mismatches']}`.",
        "",
        "### 4.3 Veredicto Estadístico Frío Determinista (`M_cum = 382`, `t_crit(382) = {:.4f}` / `t_crit(368) = {:.4f}`)".format(mt["t_crit_382"], mt["t_crit_368"]),
        "",
    ])
    for anm in (e3d["best_cf"], e3d["best_up"]):
        g = e3d["gates"][anm]
        lines.append(
            f"- **`{anm}`**: `S1(Holm+CI>0)={g['S1_holm_ci95']}`, `S2(3/3 splits>0)={g['S2_all_3_splits_pos']}`, "
            f"`S3(V3_88H_FULL CP>=0)={g['S3_v3_full_cp_nonneg']}`, `S4(LOSO>0)={g['S4_loso_all_pos']}`, "
            f"`S5(Safety+M3=OFF)={g['S5_safety_m3_off']}`."
        )
    lines.extend([
        "",
        f"- **Arquitectura ganadora para nuevo V3 (`M1FortressV3` / `M4FortressV3`, `M3=OFF`)**: **`{e3d['winner']}`** (`{e3d['winner_arch']}`), Veredicto = **`{e3d['verdict_code']}`**.",
        "",
        "---",
        "",
        f"## 5. Certificación `--self-test` (`{sts['passed']}/{sts['total']} PASS`) & Trazabilidad",
        "",
    ])
    lines.extend(_md_table(["#", "Self-Test", "Estado"], ["r", "l", "c"], [[str(i), f"`{lbl}`", "**PASS**"] for i, lbl in enumerate(sts["tests"], 1)]))
    lines.append("")
    lines.extend(_md_table(["Concepto", "Descripción", "Ubicación"], ["l", "l", "l"], [[f"`{e['concept']}`", e["description"], f"`{e['location']}`"] for e in payload["equation_line_map"]]))
    lines.append("")
    return "\n".join(lines).replace("\r\n", "\n").rstrip() + "\n"


def print_console_report(payload: dict[str, Any]) -> None:
    """Print deterministic, wall-clock-free forensic summary to stdout."""
    mt = payload["multiple_testing"]
    cd = payload["clock_dedup"]
    ba = payload["bloque_a"]
    ig = ba["v41_30h_integrity"]["integrity"]
    lm = payload["lab2_matrix"]
    meta = lm["meta"]
    arms = lm["arms"]
    inv = lm["invariants"]
    sts = payload["self_test_summary"]
    e1 = payload["eje1"]
    e2 = payload["eje2"]
    e3a = payload["eje3_autopsy"]
    e3d = payload["eje3_duel"]
    comb_key = meta["combined_key"]

    print("=" * 110)
    print("LAB_V42_V3_FORTRESS_LAB2 — FASE 2B FORTRESS-SERIAL (88.72H DEDUP, M1+M4, M3=OFF)")
    print("=" * 110)
    print(
        f"[SELF-TESTS] {sts['passed']}/{sts['total']} PASS | "
        f"M_cum: {mt['m_cum_prev']} -> {mt['m_cum_lab2']} (K_lab2={mt['k_lab_2']}) | "
        f"t_crit(368)={mt['t_crit_368']:.4f} t_crit(382)={mt['t_crit_382']:.4f}"
    )
    print("\n[CLOCK DEDUP 88.72H]")
    for s in cd["segments"]:
        print(f"  {s['name']:13s}: {s['hours']:8.4f}h ({ts_utc(s['start_ns'])} -> {ts_utc(s['end_ns'])} UTC)")
    print(
        f"  overlap_ns={cd['overlap_ns']} gap_ns={cd['gap_ns']} | "
        f"V40={cd['v40_h']:.4f}h + V41={cd['v41_h']:.4f}h + V3_ONLY={cd['v3_only_h']:.4f}h == {cd['total_span_h']:.4f}h"
    )

    print("\n[BLOQUE A | EMPIRICAL_REAL | V41_30H]")
    print(
        f"  V41_30H p={ig['pulse_seq']} ({ig['elapsed_h']:.4f}h) | drift={ig['global_max_abs_drift_e8']} "
        f"recon={ig['recon_ok']}/36 echo_zero={ig['echo_zero']} mid_cov={ig['mid_cov_pct']:.2f}% "
        f"liqs_after_29_82h={ig['liqs_after_29_82h_count']} cycle_flushes={ig['cycle_flush_events_total']} "
        f"m3_diverged_real={ig['m3_diverged_real']}"
    )
    for fe in ba["v41_30h_integrity"]["cycle_flush_events"]:
        th_c = f"{float(fe['theta_pct']):.2f}%" if fe.get("theta_pct") is not None else "N/A"
        rc_c = f"{float(fe['ratio_pct']):.2f}%" if fe.get("ratio_pct") is not None else "N/A"
        print(
            f"    M3 CycleFlush: {fe['arm_dir']} {fe['tier']} @ {ts_utc(fe['ts_ns'])} ({fe['elapsed_h']:.2f}h) "
            f"theta={th_c} r_c={rc_c} G_c={fmt_usd(fe['g_cycle_usd'], True)} "
            f"L_mat={fmt_usd(fe['actual_red_cost_usd'])} Vault={fmt_usd(fe['vault_transfer_usd'])} reds={fe['reds_closed']}"
        )

    print(f"\n[MATRIZ 18 BRAZOS | {comb_key} @ taker_5 (10.5bp) | M1+M4 | M3=OFF]")
    for nm in meta["all_arms"]:
        fc = arms[nm]["views"]["fixed_clip"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"][comb_key]["M1+M4"]
        cp = arms[nm]["views"]["compounded"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"][comb_key]["M1+M4"]
        m3 = arms[nm]["views"]["fixed_clip"]["frictions"][PRIMARY_FRICTION_KEY]["cuts"][comb_key]["M3"]
        st = fc.get("stats", {})
        print(
            f"  {nm:23s} | FC dMTM={fmt_usd(fc['d_mtm_vs_r0_usd'], True):>8s} EV={fc['ev_bps_per_clip']:+6.2f}bp "
            f"DD={fc['max_dd_pct']:5.2f}% Cal={fc['calmar']:5.2f} Lq={fc['liqs']:2d} UP={fc['unit_prunes_count']:3d} "
            f"t={st.get('t_nw', 0.0):+5.2f} CI=[{st.get('boot_ci95_lo_usd', 0.0):+6.1f},{st.get('boot_ci95_hi_usd', 0.0):+6.1f}] | "
            f"CP E_MTM={fmt_usd(cp['mtm_usd'], True):>9s} dMTM={fmt_usd(cp['d_mtm_vs_r0_usd'], True):>8s} "
            f"M3_dMTM={fmt_usd(m3['d_mtm_vs_r0_usd'], True):>6s}"
        )

    print(f"\n[EJE 2 ANCHOR] {e2['up_anchor']} | [EJE 3 FINALISTAS] CF={e3d['best_cf']} vs UP={e3d['best_up']} -> WINNER={e3d['winner']} | VERDICT={e3d['verdict_code']}")
    print(f"[EJE 3 AUTOPSY] COMBINED_FC extra_liqs={len(e3a['combined_fc'])} | V3_88H_FULL extra_liqs={len(e3a['v3_full_fc'])}")
    print(
        f"[INVARIANTS] drift_zero_all={inv['drift_zero_all']} no_vault_violations={inv['no_vault_violations']} "
        f"m3_frozen_violations={inv['m3_frozen_violations']} double_prune_violations={inv['double_prune_violations']} "
        f"realized_sum_mismatches={inv['realized_sum_mismatches']} friction_monotonicity_all={inv['friction_monotonicity_all']}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="LAB_V42_V3_FORTRESS_LAB2: Phase 2B Fortress-Serial Lab 2")
    parser.add_argument("--self-test", action="store_true", help="Run 14 independent deterministic & AST self-tests")
    parser.add_argument("--out-json", type=pathlib.Path, default=None, help="Optional deterministic JSON output path")
    parser.add_argument("--out-md", type=pathlib.Path, default=None, help="Optional deterministic Markdown report path")
    parser.add_argument("--repo-root", type=pathlib.Path, default=None, help="Optional repository root override")
    parser.add_argument("--boot-reps", type=int, default=BOOT_REPS, help="Block bootstrap repetitions (default: 2000)")
    parser.add_argument("--quiet", action="store_true", help="Suppress console summary stdout")
    args = parser.parse_args()

    if args.self_test:
        return run_self_tests(quiet=False)

    payload = build_full_lab2_payload(repo_root=args.repo_root, boot_reps=int(args.boot_reps))

    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        json_txt = json.dumps(payload, indent=2, sort_keys=True, allow_nan=False, default=str) + "\n"
        args.out_json.write_bytes(json_txt.replace("\r\n", "\n").encode("utf-8"))

    if args.out_md is not None:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        md_txt = render_markdown_report(payload)
        args.out_md.write_bytes(md_txt.replace("\r\n", "\n").encode("utf-8"))

    if not args.quiet:
        print_console_report(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
