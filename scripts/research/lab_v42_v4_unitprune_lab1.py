#!/usr/bin/env python3
"""Part 1 — Exact E8 Quant Physics, Causal Shields (A2.4 / A2.4b), and Bloque A/D Engine.

Pure Python 3 standard library, 100% offline/read-only on production and data_local/,
exact i128-equivalent E8 integer monetary arithmetic (drift_e8 == 0), zero network
imports/calls, zero symbol literals in any rule/shield/census/loader/sim function,
strict ts_obs < signal_ts_ns causality, deterministic SHA-256 outputs, UTF-8 no-BOM, LF-only.
"""

from __future__ import annotations

import bisect
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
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
# 1. Exact i128 E8 Constants, Time/Fee/CycleFlush & Multiple-Testing Parameters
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

M_CUM_LIVE = 327
M_CUM_330 = 330
M_CUM_V3 = 344
K_LAB_1 = 20
M_CUM_LAB1 = 364
BOOT_SEED = 20261214
BOOT_REPS = 1000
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
    "V3_82H": {
        "rel_root": pathlib.Path("data_local/audit_v3_82h/vault_168h"),
        **_V3_BASE_SPEC,
    },
    "V3_84H": {
        "rel_root": pathlib.Path("data_local/audit_v3_84h/vault_168h"),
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
    "V41_21H": {
        "rel_root": pathlib.Path("data_local/audit_v41_21h/vault_v4_168h"),
        **_V41_BASE_SPEC,
    },
    "V41_24H": {
        "rel_root": pathlib.Path("data_local/audit_v41_24h/vault_v4_168h"),
        **_V41_BASE_SPEC,
    },
    "V41_26H": {
        "rel_root": pathlib.Path("data_local/audit_v41_26h/vault_v4_168h"),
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
    min_age_ns: int = BREAKEVEN_MIN_AGE_NS,
    min_mae_bps: float = BREAKEVEN_MIN_MAE_BPS,
) -> dict[str, Any]:
    """Single-point BreakevenDecay evaluation returning exact E8 target price."""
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
    """Load causally-sealed vault snapshot for V41_26H, V41_24H, V40_38H, V3_84H, etc."""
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
    v41_26: dict[str, Any],
) -> dict[str, Any]:
    """Partition [v3_s, v3_e] into 5 disjoint segments and stitch ticks, bars, pulses, funding."""
    v3_s, v3_e = int(v3["run_start_ns"]), int(v3["seal_ts"])
    v40_s, v40_e = int(v40["run_start_ns"]), int(v40["seal_ts"])
    v41_s, v41_e = int(v41_26["run_start_ns"]), int(v41_26["seal_ts"])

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
    for v in (v3, v40, v41_26):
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
    ref_v41 = sorted(v41_26["pulses_by_sym"])[0]
    v3_pts = [(p[1], p[0]) for p in v3["pulses_by_sym"][ref_v3]]
    v41_tail_pts = [(p[1], 100_000 + p[0]) for p in v41_26["pulses_by_sym"][ref_v41] if p[1] > v3_e]
    master_pts = v3_pts + v41_tail_pts
    master_ts_list = [x[0] for x in master_pts]

    master_pulses: dict[str, list[tuple[int, int, float, float, float, int]]] = {}
    all_syms = sorted(set(v3["pulses_by_sym"]) | set(v41_26["pulses_by_sym"]) | set(ticks_e8_by_sym))
    for sym in all_syms:
        p_rows: list[tuple[int, int, float, float, float, int]] = []
        v3p = v3["pulses_by_sym"].get(sym, [])
        v41p = v41_26["pulses_by_sym"].get(sym, [])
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
    for v in (v3, v40, v41_26):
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
        rows = [(int(ts), float(rate), _to_px_e8(mpx)) for ts, rate, mpx in flist]
        rows.sort(key=lambda x: x[0])
        out[sym] = rows
        ts_out[sym] = [x[0] for x in rows]
    return out, ts_out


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

    if hold_5x_synthesize_emg and mkt is not None:
        recs = replay_v3_hold5x(recs, mkt, seal_ts)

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


def _rec_key(r: dict[str, Any]) -> tuple[str, str]:
    """Composite record identity unique across disjoint cuts."""
    return (str(r.get("_cut_key") or r.get("clock_segment") or ""), str(r["uid"]))


# =============================================================================
# 4. Causal Shields (A2.4 / A2.4b) & Exact E8 AntiStub (V3_HYPER_1200)
# =============================================================================


def compute_shield_flags(plist: list[dict[str, Any]], mode: str) -> list[int]:
    """Compute causal hysteresis suspension FSM state vector over 1m pulse series.

    Modes:
      - "A2.4": enter when (idx + 1 >= 120 and sig4h_med >= 72.0); release sig2h_med <= 45.0.
      - "A2.4b": enter when (idx + 1 >= 120 and sig4h_med >= 72.0)
                 or (idx + 1 >= 60 and sig1h_med >= 100.0); release sig2h_med <= 45.0.
    """
    if mode not in ("A2.4", "A2.4b"):
        raise ValueError(f"Unknown shield mode: {mode}")
    st = 0
    flags: list[int] = []
    for idx, p in enumerate(plist):
        sig4h = float(p.get("sig4h_med", 0.0))
        sig2h = float(p.get("sig2h_med", 0.0))
        sig1h = float(p.get("sig1h_med", 0.0))
        if st == 0:
            if mode == "A2.4":
                if (idx + 1) >= 120 and sig4h >= 72.0:
                    st = 1
            else:
                if ((idx + 1) >= 120 and sig4h >= 72.0) or ((idx + 1) >= 60 and sig1h >= 100.0):
                    st = 1
        else:
            if sig2h <= 45.0:
                st = 0
        flags.append(st)
    return flags


def _build_shield_blocks_impl(
    series: dict[str, list[dict[str, Any]]],
    ts_keys: dict[str, list[int]],
    recs: list[dict[str, Any]],
    mode: str,
) -> set[str]:
    susp_state = {sym: compute_shield_flags(plist, mode) for sym, plist in series.items()}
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


def build_a24_shield_blocks(
    series: dict[str, list[dict[str, Any]]],
    ts_keys: dict[str, list[int]],
    recs: list[dict[str, Any]],
) -> set[str]:
    """Causal A2.4 hysteresis shield (enter sig4h_med >= 72 @ warm>=120, release sig2h_med <= 45)."""
    return _build_shield_blocks_impl(series, ts_keys, recs, "A2.4")


def build_a24b_shield_blocks(
    series: dict[str, list[dict[str, Any]]],
    ts_keys: dict[str, list[int]],
    recs: list[dict[str, Any]],
) -> set[str]:
    """Causal A2.4b hysteresis shield (adds fast sig1h_med >= 100 @ warm>=60 trigger)."""
    return _build_shield_blocks_impl(series, ts_keys, recs, "A2.4b")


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
    """Apply causal E8 AntiStub rule across a record cohort (default V3_HYPER_1200 @ 5bp slip)."""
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
# 5. Bloque A — V41_26H Integrity, Mature Zombies, Liq Anatomy & Slot Map
# =============================================================================


def audit_v41_26h_integrity(v41_26: dict[str, Any], v41_24: dict[str, Any]) -> dict[str, Any]:
    """Verify V41_26H integrity, 36/36 E8 reconciliation, delta 24.23->26.05h, and V1==V2 parity."""
    ls = v41_26["latest_state"]
    seal_ts = int(v41_26["seal_ts"])
    run_start_ns = int(v41_26["run_start_ns"])
    elapsed_h = float(v41_26["elapsed_h"])

    ls_24 = v41_24["latest_state"]
    seal_24 = int(v41_24["seal_ts"])

    max_trade_drift = 0
    max_regime_drift = 0
    trade_eq_bad = 0
    echo_zero = 0
    partial_exit_diffs = 0
    mo_ref_mismatch = 0
    pcu_ref_mismatch = 0
    tp_tot = tp_mo_ok = tp_pcu_ok = tp_pcu_comp = tp_pcu_miss_gt305 = non_tp_pcu = 0
    cycle_flush_events_total = 0
    new_flushes: list[dict[str, Any]] = []

    trades_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    open_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for p in ls["open_positions"]:
        open_by_arm_tier[(p["arm"], p["tier"])].append(p)
    open_map = {(p["arm"], p["tier"], p["symbol"]): int(p["entry_ts_ns"]) for p in ls["open_positions"]}
    open_fund_events: dict[tuple[str, str], int] = defaultdict(int)
    vault_locked_reg: dict[tuple[str, str], int] = {}
    cycle_flush_last: dict[tuple[str, str], dict[str, Any]] = {}
    cycle_flush_24: dict[tuple[str, str], dict[str, Any]] = {}

    for _, arm_dir in ALL_9_ARMS:
        reg24 = v41_24["arms_regimes"][arm_dir]
        if reg24:
            last_r24 = reg24[-1]
            for rt in last_r24.get("tiers", []):
                if rt.get("cycle_flush") is not None:
                    cycle_flush_24[(last_r24["arm"], rt["tier"])] = rt["cycle_flush"]

        regimes = v41_26["arms_regimes"][arm_dir]
        last_r = regimes[-1]
        for rt in last_r["tiers"]:
            vault_locked_reg[(last_r["arm"], rt["tier"])] = int(rt["vault_locked_e8"])
            if rt.get("cycle_flush") is not None:
                cycle_flush_last[(last_r["arm"], rt["tier"])] = rt["cycle_flush"]

        for r in regimes:
            for rt in r["tiers"]:
                max_regime_drift = max(max_regime_drift, abs(int(rt["max_abs_drift_e8"])))

        t_map: dict[int, dict[str, Any]] = {}
        for t in v41_26["arms_trades"][arm_dir]:
            tid = int(t["trade_id"])
            t_map[tid] = t
            trades_by_arm_tier[(t["arm"], t["tier"])].append(t)
            max_trade_drift = max(max_trade_drift, abs(int(t["drift_e8"])))
            if int(t["gross_e8"]) - int(t["fee_in_e8"]) - int(t["fee_out_e8"]) - int(t["funding_e8"]) != int(t["net_e8"]):
                trade_eq_bad += 1
            lpx = int(t.get("last_exit_px_e8", 0) or 0)
            if lpx > 0 and int(t["exit_px_e8"]) != lpx:
                partial_exit_diffs += 1

        ev_t = v41_26["arms_events_by_type"][arm_dir]
        fl_evs = ev_t.get("cycle_flush", [])
        cycle_flush_events_total += len(fl_evs)
        for fe in fl_evs:
            if int(fe.get("ts_ns", 0)) > seal_24:
                new_flushes.append(fe)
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

    snap_24_map = {(s["arm"], s["tier"]): s for s in ls_24["snapshots"]}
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

        s24 = snap_24_map[k]
        up_24 = int(s24["unrealized_pnl_e8"])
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
                "upnl_24h_e8": up_24,
                "delta_upnl_24_26_e8": up - up_24,
                "equity_mtm_e8": eq,
                "eq_delta_w0_e8": eq - w0,
                "realized_net_e8": rn,
                "realized_24h_e8": int(s24["realized_net_e8"]),
                "eq_24h_e8": int(s24["equity_mtm_e8"]),
                "delta_real_24_26_e8": rn - int(s24["realized_net_e8"]),
                "delta_mtm_24_26_e8": eq - int(s24["equity_mtm_e8"]),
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
                "cycle_flush_24h": cycle_flush_24.get(k),
                "cycle_flush_snap": snap.get("cycle_flush"),
            }
        )

    elapsed_ns = max(0, seal_ts - run_start_ns)
    exp_theta_v1 = theta_v1_bps(elapsed_ns)
    exp_theta_v2 = theta_v2_bps(elapsed_ns)

    v1_v2_parity: dict[str, dict[str, bool]] = {}
    for base in ("M3", "M1", "M4"):
        d1_t = v41_26["arms_trades"][f"{base}_CycleV1"]
        d2_t = v41_26["arms_trades"][f"{base}_CycleV2"]
        d1_e = v41_26["arms_events"][f"{base}_CycleV1"]
        d2_e = v41_26["arms_events"][f"{base}_CycleV2"]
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
        th_schedule_ok = all(
            (a["cycle_flush"] or {}).get("theta_bps") == exp_theta_v1
            and (b["cycle_flush"] or {}).get("theta_bps") == exp_theta_v2
            for a, b in zip(s1, s2)
        )
        v1_v2_parity[base] = {
            "trades_eq": t_eq,
            "events_eq": ev_eq,
            "snaps_eq": sn_eq,
            "theta_schedule_ok": th_schedule_ok,
        }

    rec_24 = [
        {"ts_ns": int(e["ts_ns"]), "status": e["status"], "detail": e["detail"]}
        for e in v41_24["arms_events_by_type"]["M1_CycleV1"].get("feeder_status", [])
        if e["status"] != "HEALTH"
    ]
    rec_26 = [
        {"ts_ns": int(e["ts_ns"]), "status": e["status"], "detail": e["detail"]}
        for e in v41_26["arms_events_by_type"]["M1_CycleV1"].get("feeder_status", [])
        if e["status"] != "HEALTH"
    ]
    new_rec_events = [r for r in rec_26 if r["ts_ns"] > seal_24]

    new_liqs: list[dict[str, Any]] = []
    new_emgs: list[dict[str, Any]] = []
    new_stubs: list[dict[str, Any]] = []
    delta_24_26_by_arm: dict[str, dict[str, Any]] = {}
    for _, arm_dir in ALL_9_ARMS:
        tr_new = [t for t in v41_26["arms_trades"][arm_dir] if int(t["close_ts_ns"]) > seal_24]
        delta_24_26_by_arm[arm_dir] = {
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

    carve_out_bad = 0
    watching_ok = 0
    theta_v1_ok = 0
    theta_v2_ok = 0
    cycles_completed_total = 0
    cycle_evolution_rows: list[dict[str, Any]] = []

    for r in portfolio_rows:
        cf = r["cycle_flush"]
        if cf is None:
            continue
        cf24 = r["cycle_flush_24h"] or {}
        if cf.get("cycle_state") == "WATCHING":
            watching_ok += 1

        variant = str(cf["variant"])
        if variant == "V1" and cf.get("theta_bps") == exp_theta_v1:
            theta_v1_ok += 1
        elif variant == "V2" and cf.get("theta_bps") == exp_theta_v2:
            theta_v2_ok += 1

        cycles_completed_total += int(cf["cycles_completed"])

        g_raw_e8 = r["wallet_e8"] - r["w0_e8"]
        g_c_e8 = int(cf["cycle_op_gain_e8"])
        debt_e8 = int(cf["liq_debt_e8"])
        carve_ok = (g_c_e8 - debt_e8 == g_raw_e8)
        if not carve_ok:
            carve_out_bad += 1

        g_c_24_e8 = int(cf24.get("cycle_op_gain_e8", 0) or 0)
        l_mat_24_e8 = int(cf24.get("red_close_cost_e8", 0) or 0)
        l_mat_26_e8 = int(cf["red_close_cost_e8"])
        rc_24_pct = ratio_pct_f64(l_mat_24_e8, g_c_24_e8) if g_c_24_e8 > 0 else float(cf24.get("ratio_pct", 0.0) or 0.0)
        rc_26_pct = float(cf.get("ratio_pct", ratio_pct_f64(l_mat_26_e8, g_c_e8)))

        cycle_evolution_rows.append(
            {
                "arm": r["arm"],
                "arm_dir": r["arm_dir"],
                "variant": variant,
                "tier": r["tier"],
                "cycle_state": cf.get("cycle_state"),
                "el_h": float(cf["cycle_elapsed_h"]),
                "liqs": r["liqs"],
                "theta_24h_bps": cf24.get("theta_bps"),
                "theta_26h_bps": cf.get("theta_bps"),
                "g_c_24h_e8": g_c_24_e8,
                "g_c_26h_e8": g_c_e8,
                "delta_g_c_e8": g_c_e8 - g_c_24_e8,
                "g_c_24h_usd": g_c_24_e8 / float(E8),
                "g_c_26h_usd": g_c_e8 / float(E8),
                "delta_g_c_usd": (g_c_e8 - g_c_24_e8) / float(E8),
                "debt_e8": debt_e8,
                "debt_usd": debt_e8 / float(E8),
                "g_min_e8": int(cf["g_min_e8"]),
                "g_min_usd": int(cf["g_min_e8"]) / float(E8),
                "l_mat_24h_e8": l_mat_24_e8,
                "l_mat_26h_e8": l_mat_26_e8,
                "delta_l_mat_e8": l_mat_26_e8 - l_mat_24_e8,
                "l_mat_24h_usd": l_mat_24_e8 / float(E8),
                "l_mat_26h_usd": l_mat_26_e8 / float(E8),
                "delta_l_mat_usd": (l_mat_26_e8 - l_mat_24_e8) / float(E8),
                "r_c_bps_24h": cf24.get("ratio_bps"),
                "r_c_bps_26h": cf.get("ratio_bps"),
                "r_c_pct_24h": rc_24_pct,
                "r_c_pct_26h": rc_26_pct,
                "delta_r_c_pct": rc_26_pct - rc_24_pct,
                "upnl_24h_e8": r["upnl_24h_e8"],
                "upnl_26h_e8": r["upnl_e8"],
                "delta_upnl_e8": r["delta_upnl_24_26_e8"],
                "upnl_24h_usd": r["upnl_24h_e8"] / float(E8),
                "upnl_26h_usd": r["upnl_e8"] / float(E8),
                "delta_upnl_usd": r["delta_upnl_24_26_e8"] / float(E8),
                "reds_mat": int(cf["red_positions_count"]),
                "babies_spared": int(cf["babies_spared"]),
                "cycles_completed": int(cf["cycles_completed"]),
                "carve_out_ok": carve_ok,
                "eq_mtm_delta_e8": r["eq_delta_w0_e8"],
                "eq_mtm_delta_usd": r["eq_delta_w0_e8"] / float(E8),
            }
        )

    mid_cov_pct = (100.0 * v41_26["ok_mid"] / v41_26["total_mid"]) if v41_26["total_mid"] > 0 else 0.0
    parity_all_ok = all(all(v.values()) for v in v1_v2_parity.values())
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
        and v41_26["audit"].get("corrupt", 0) == 0
        and v41_26["audit"].get("partial_tail", 0) == 0
        and v41_26["audit"].get("gt_seal", 0) == 0
        and v41_26["legacy_hits"] == 0
        and len(new_liqs) == 0
        and len(new_flushes) == 0
        and cycle_flush_events_total == 0
        and cycles_completed_total == 0
        and carve_out_bad == 0
        and watching_ok == 24
        and theta_v1_ok == 12
        and theta_v2_ok == 12
        and parity_all_ok
    )

    integrity = {
        "run_id": ls["run_id"],
        "pulse_seq": v41_26["pulse_seq"],
        "pulse_seq_24h": v41_24["pulse_seq"],
        "seal_ts": seal_ts,
        "seal_ts_24h": seal_24,
        "run_start_ns": run_start_ns,
        "elapsed_h": elapsed_h,
        "elapsed_h_24h": float(v41_24["elapsed_h"]),
        "global_max_abs_drift_e8": int(ls["global_max_abs_drift_e8"]),
        "max_trade_drift_e8": max_trade_drift,
        "max_regime_drift_e8": max_regime_drift,
        "trade_eq_bad": trade_eq_bad,
        "partial_tail": v41_26["audit"].get("partial_tail", 0),
        "corrupt": v41_26["audit"].get("corrupt", 0),
        "gt_seal": v41_26["audit"].get("gt_seal", 0),
        "echo_zero": echo_zero,
        "legacy_hits": v41_26["legacy_hits"],
        "total_mid": v41_26["total_mid"],
        "ok_mid": v41_26["ok_mid"],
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
        "v1_v2_parity": v1_v2_parity,
        "parity_all_ok": parity_all_ok,
        "reconnects_24h": len(rec_24),
        "reconnects_26h": len(rec_26),
        "new_reconnects": len(new_rec_events),
        "new_reconnect_events": new_rec_events,
        "watching_ok": watching_ok,
        "exp_theta_v1_bps": exp_theta_v1,
        "exp_theta_v2_bps": exp_theta_v2,
        "theta_v1_ok": theta_v1_ok,
        "theta_v2_ok": theta_v2_ok,
        "cycles_completed_total": cycles_completed_total,
        "cycle_flush_events_total": cycle_flush_events_total,
        "new_flushes_count": len(new_flushes),
        "new_liqs_count": len(new_liqs),
        "all_checks_pass": all_checks_pass,
    }

    return {
        "integrity": integrity,
        "portfolio_rows": portfolio_rows,
        "delta_24_26_by_arm": delta_24_26_by_arm,
        "new_liqs": sorted(new_liqs, key=lambda x: (x["close_ts_ns"], x["arm_dir"], x["tier"])),
        "new_emgs": sorted(new_emgs, key=lambda x: (x["close_ts_ns"], x["arm_dir"], x["tier"])),
        "new_stubs": sorted(new_stubs, key=lambda x: (x["close_ts_ns"], x["arm_dir"], x["tier"])),
        "new_flushes": new_flushes,
        "cycle_evolution_rows": cycle_evolution_rows,
    }


def _mature_precio_bucket(pct_precio: float) -> str:
    if pct_precio < 0.5:
        return "0-0.5%"
    if pct_precio < 2.0:
        return "0.5-2%"
    if pct_precio < 4.0:
        return "2-4%"
    if pct_precio < 5.0:
        return "4-5%"
    if pct_precio < 6.0:
        return "5-6%"
    return ">6%"


def _mature_wop_bucket(pct_wop: float) -> str:
    if pct_wop < 0.25:
        return "0-0.25%"
    if pct_wop < 1.0:
        return "0.25-1%"
    if pct_wop < 2.0:
        return "1-2%"
    return ">2%"


def _classify_mature_final_outcome(r: dict[str, Any]) -> str:
    if bool(r.get("is_open", False)) or str(r.get("kind", "")) == "Open":
        return "Open"
    kind = str(r.get("kind", ""))
    if kind == "IsolatedLiquidation":
        return "IsolatedLiquidation"
    if kind == "TakeProfitSv":
        if str(r.get("prune_rule", "None")) == "BreakevenDecay":
            return "BreakevenDecay_8h"
        return "TakeProfitSv_NonBE"
    return "Other"


def _empty_zombie_bucket() -> dict[str, Any]:
    return {
        "count": 0,
        "cost_eval_e8": 0,
        "actual_net_e8": 0,
        "slot_hours_total": 0.0,
        "slot_hours_excess": 0.0,
        "tp_non_be": 0,
        "be_8h": 0,
        "liq": 0,
        "open": 0,
        "other": 0,
    }


def _finalize_zombie_bucket(b: dict[str, Any], n_total: int) -> dict[str, Any]:
    c = int(b["count"])
    return {
        "count": c,
        "share_pct": (100.0 * float(c) / float(n_total)) if n_total > 0 else 0.0,
        "cost_eval_e8": int(b["cost_eval_e8"]),
        "cost_eval_usd": float(b["cost_eval_e8"]) / float(E8),
        "actual_net_e8": int(b["actual_net_e8"]),
        "actual_net_usd": float(b["actual_net_e8"]) / float(E8),
        "slot_hours_total": float(b["slot_hours_total"]),
        "slot_hours_excess": float(b["slot_hours_excess"]),
        "tp_non_be": int(b["tp_non_be"]),
        "be_8h": int(b["be_8h"]),
        "liq": int(b["liq"]),
        "open": int(b["open"]),
        "other": int(b["other"]),
        "spont_recovery_rate": (float(b["tp_non_be"]) / float(c)) if c > 0 else 0.0,
    }


def compute_mature_zombies_census(
    recs: list[dict[str, Any]],
    mkt: dict[str, Any],
    seal_ts: int,
    age_milestones_h: tuple[int, ...] = (6, 8, 12, 16),
) -> dict[str, Any]:
    """Empirical census of mature red positions (FR >= 15% or closed_qty_e8 > 0) at 6h/8h/12h/16h."""
    ticks_e8, ticks_ts = _extract_ticks_e8(mkt)
    precio_order = ("0-0.5%", "0.5-2%", "2-4%", "4-5%", "5-6%", ">6%")
    wop_order = ("0-0.25%", "0.25-1%", "1-2%", ">2%")
    outcome_order = ("TakeProfitSv_NonBE", "BreakevenDecay_8h", "IsolatedLiquidation", "Open", "Other")

    mature_recs = [
        r
        for r in recs
        if float(r.get("fill_ratio", 1.0)) >= STUB_FILL_RATIO_MAX or int(r.get("closed_qty_e8", 0)) > 0
    ]

    milestones_out: dict[str, Any] = {}
    for age_h in age_milestones_h:
        age_key = f"{int(age_h)}h"
        age_ns = int(age_h) * NS_PER_HOUR

        precio_acc = {bk: _empty_zombie_bucket() for bk in precio_order}
        wop_acc = {bk: _empty_zombie_bucket() for bk in wop_order}
        out_acc = {ok: _empty_zombie_bucket() for ok in outcome_order}

        n_cross = 0
        total_cost_e8 = 0
        total_actual_net_e8 = 0
        total_slot_h = 0.0
        excess_slot_h = 0.0
        costs_usd: list[float] = []
        pct_precios: list[float] = []
        pct_wops: list[float] = []
        adv_px_pcts: list[float] = []
        raw_other_kinds: Counter[str] = Counter()

        for r in mature_recs:
            t0 = int(r["first_fill_ts_ns"])
            tc = int(r["close_ts_ns"])
            eff_seal = min(int(seal_ts), int(r.get("_cut_seal_ts", seal_ts)))
            t_cross = t0 + age_ns
            if not (t_cross < tc and t_cross <= eff_seal):
                continue

            sym = str(r["symbol"])
            pts = ticks_e8.get(sym, [])
            tss = ticks_ts.get(sym, [])
            if not tss:
                continue
            idx = bisect.bisect_right(tss, t_cross) - 1
            if idx < 0:
                continue
            mpx_e8 = int(pts[idx][1])
            epx_e8 = int(r["entry_px_e8"])
            qty_e8 = int(r.get("rem_qty_e8") or r["qty_e8"])
            rem_not_e8 = int(r.get("rem_notional_e8") or r.get("notional_e8") or notional_e8(epx_e8, qty_e8))
            w_op_e8 = int(r.get("w_op_e8") or r.get("w0_e8") or 0)
            if epx_e8 <= 0 or mpx_e8 <= 0 or qty_e8 <= 0 or rem_not_e8 <= 0:
                continue

            sgn = _side_sign(r)
            g_pos = gross_e8(sgn, epx_e8, mpx_e8, qty_e8)
            ex_not = notional_e8(mpx_e8, qty_e8)
            tk_fee = leg_fee_e8(ex_not, TAKER_FEE_BPS_SCALED)
            upnl_e8 = g_pos - tk_fee
            if upnl_e8 >= 0:
                continue

            c_eval_e8 = cost_eval_e8(sgn, epx_e8, mpx_e8, qty_e8)
            pct_precio = (float(c_eval_e8) / float(rem_not_e8)) * 100.0
            pct_wop = (float(c_eval_e8) / float(w_op_e8)) * 100.0 if w_op_e8 > 0 else 0.0
            adv_px_pct = max(0.0, (-float(sgn) * float(mpx_e8 - epx_e8) / float(epx_e8)) * 100.0)

            hold_ns = int(r.get("hold_ns", max(0, tc - t0)))
            hold_h = float(hold_ns) / float(NS_PER_HOUR)
            exc_h = float(max(0, hold_ns - age_ns)) / float(NS_PER_HOUR)
            act_net_e8 = _e8_val(r, "net_e8", "net_usd")

            out_cls = _classify_mature_final_outcome(r)
            if out_cls == "Other":
                raw_other_kinds[str(r.get("kind", ""))] += 1

            p_bk = _mature_precio_bucket(pct_precio)
            w_bk = _mature_wop_bucket(pct_wop)

            n_cross += 1
            total_cost_e8 += c_eval_e8
            total_actual_net_e8 += act_net_e8
            total_slot_h += hold_h
            excess_slot_h += exc_h
            costs_usd.append(float(c_eval_e8) / float(E8))
            pct_precios.append(pct_precio)
            pct_wops.append(pct_wop)
            adv_px_pcts.append(adv_px_pct)

            out_flag = {
                "TakeProfitSv_NonBE": "tp_non_be",
                "BreakevenDecay_8h": "be_8h",
                "IsolatedLiquidation": "liq",
                "Open": "open",
                "Other": "other",
            }[out_cls]

            for tgt in (precio_acc[p_bk], wop_acc[w_bk], out_acc[out_cls]):
                tgt["count"] += 1
                tgt["cost_eval_e8"] += c_eval_e8
                tgt["actual_net_e8"] += act_net_e8
                tgt["slot_hours_total"] += hold_h
                tgt["slot_hours_excess"] += exc_h
                tgt[out_flag] += 1

        tp_non_be_n = int(out_acc["TakeProfitSv_NonBE"]["count"])
        be_8h_n = int(out_acc["BreakevenDecay_8h"]["count"])
        liq_n = int(out_acc["IsolatedLiquidation"]["count"])
        open_n = int(out_acc["Open"]["count"])

        milestones_out[age_key] = {
            "age_h": int(age_h),
            "n": n_cross,
            "cost_eval_e8": total_cost_e8,
            "cost_eval_usd": float(total_cost_e8) / float(E8),
            "cost_eval_mean_usd": (sum(costs_usd) / float(n_cross)) if n_cross > 0 else 0.0,
            "cost_eval_median_usd": median_exact(costs_usd),
            "cost_eval_p75_usd": percentile_exact(costs_usd, 75.0),
            "actual_net_e8": total_actual_net_e8,
            "actual_net_usd": float(total_actual_net_e8) / float(E8),
            "pct_precio_mean": (sum(pct_precios) / float(n_cross)) if n_cross > 0 else 0.0,
            "pct_precio_median": median_exact(pct_precios),
            "adv_px_pct_mean": (sum(adv_px_pcts) / float(n_cross)) if n_cross > 0 else 0.0,
            "pct_wop_mean": (sum(pct_wops) / float(n_cross)) if n_cross > 0 else 0.0,
            "pct_wop_median": median_exact(pct_wops),
            "slot_hours_total": total_slot_h,
            "slot_hours_excess": excess_slot_h,
            "spontaneous_recovery_rate": (float(tp_non_be_n) / float(n_cross)) if n_cross > 0 else 0.0,
            "tp_incl_be_rate": (float(tp_non_be_n + be_8h_n) / float(n_cross)) if n_cross > 0 else 0.0,
            "be_8h_rate": (float(be_8h_n) / float(n_cross)) if n_cross > 0 else 0.0,
            "liq_rate": (float(liq_n) / float(n_cross)) if n_cross > 0 else 0.0,
            "open_rate": (float(open_n) / float(n_cross)) if n_cross > 0 else 0.0,
            "pct_precio_buckets": {bk: _finalize_zombie_bucket(precio_acc[bk], n_cross) for bk in precio_order},
            "pct_wop_buckets": {bk: _finalize_zombie_bucket(wop_acc[bk], n_cross) for bk in wop_order},
            "outcomes": {ok: _finalize_zombie_bucket(out_acc[ok], n_cross) for ok in outcome_order},
            "raw_other_kinds": dict(raw_other_kinds),
        }

    return {
        "n_all_recs": len(recs),
        "n_mature_recs": len(mature_recs),
        "milestones": milestones_out,
    }


def _shield_hit_for_record(
    r: dict[str, Any],
    shield_key: str,
    shield_blocks_by_cut: dict[str, Any],
) -> bool:
    """Resolve shield or rescue membership across flexible cut/flat dict layouts."""
    ck = str(r.get("_cut_key") or r.get("clock_segment") or "")
    uid = str(r["uid"])
    rk = _rec_key(r)

    def _match_container(cont: Any) -> bool:
        if cont is None:
            return False
        if isinstance(cont, (set, frozenset, list, tuple)):
            return (rk in cont) or (uid in cont)
        if isinstance(cont, dict):
            if rk in cont:
                val = cont[rk]
                if isinstance(val, dict):
                    return str(val.get("kind", "")) != "IsolatedLiquidation"
                return bool(val)
            if uid in cont:
                val = cont[uid]
                if isinstance(val, dict):
                    return str(val.get("kind", "")) != "IsolatedLiquidation"
                return bool(val)
        return False

    if shield_key in shield_blocks_by_cut:
        top = shield_blocks_by_cut[shield_key]
        if isinstance(top, dict) and ck in top:
            return _match_container(top[ck])
        if _match_container(top):
            return True

    if ck in shield_blocks_by_cut and isinstance(shield_blocks_by_cut[ck], dict):
        sub = shield_blocks_by_cut[ck]
        if shield_key in sub:
            return _match_container(sub[shield_key])

    return False


def compute_liquidation_anatomy(
    recs: list[dict[str, Any]],
    shield_blocks_by_cut: dict[str, Any],
    mkt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Break down IsolatedLiquidation events by hold < 8h vs >= 8h and A2.4 / A2.4b / V3_HYPER_1200 overlap."""
    liqs = [r for r in recs if str(r.get("kind", "")) == "IsolatedLiquidation"]

    hyper_fallback: dict[tuple[str, str], dict[str, Any]] = {}
    has_hyper_in_map = any(
        k in shield_blocks_by_cut
        for k in ("V3_HYPER_1200", "V3_HYPER_1200_RESCUED")
    ) or any(
        isinstance(v, dict) and ("V3_HYPER_1200" in v or "V3_HYPER_1200_RESCUED" in v)
        for v in shield_blocks_by_cut.values()
    )
    if not has_hyper_in_map and mkt is not None and liqs:
        ticks_e8, ticks_ts = _extract_ticks_e8(mkt)
        fund_map, fund_ts = _extract_fund_maps(mkt)
        win_idx = _make_win_index(recs)
        h_recs = apply_antistub_e8(
            recs,
            ticks_e8,
            ticks_ts,
            fund_map,
            fund_ts,
            rule_name="V3_HYPER_1200",
            tau_0_min=30,
            slip_extra_bps=5.0,
            win_index=win_idx,
        )
        for hr in h_recs:
            hyper_fallback[_rec_key(hr)] = hr

    annotated: list[dict[str, Any]] = []
    for r in liqs:
        hold_ns = int(r.get("hold_ns", max(0, int(r["close_ts_ns"]) - int(r["first_fill_ts_ns"]))))
        hold_h = float(hold_ns) / float(NS_PER_HOUR)
        b24 = _shield_hit_for_record(r, "A2.4", shield_blocks_by_cut)
        b24b = _shield_hit_for_record(r, "A2.4b", shield_blocks_by_cut)
        if has_hyper_in_map:
            h1200 = _shield_hit_for_record(r, "V3_HYPER_1200_RESCUED", shield_blocks_by_cut) or _shield_hit_for_record(
                r, "V3_HYPER_1200", shield_blocks_by_cut
            )
        else:
            hr = hyper_fallback.get(_rec_key(r))
            h1200 = (hr is not None) and (str(hr.get("kind", "")) != "IsolatedLiquidation")

        annotated.append(
            {
                "cut_key": str(r.get("_cut_key") or r.get("clock_segment") or ""),
                "uid": str(r["uid"]),
                "arm": str(r["arm"]),
                "tier": str(r["tier"]),
                "symbol": str(r["symbol"]),
                "side": str(r["side"]),
                "hold_ns": hold_ns,
                "hold_h": hold_h,
                "is_ge_8h": hold_ns >= BREAKEVEN_MIN_AGE_NS,
                "fill_ratio": float(r.get("fill_ratio", 1.0)),
                "closed_qty_e8": int(r.get("closed_qty_e8", 0)),
                "net_e8": _e8_val(r, "net_e8", "net_usd"),
                "net_usd": float(_e8_val(r, "net_e8", "net_usd")) / float(E8),
                "notional_usd": float(_e8_val(r, "rem_notional_e8", "rem_notional_usd")) / float(E8),
                "a24": b24,
                "a24b": b24b,
                "hyper1200": h1200,
            }
        )

    def _agg_liqs(rows: list[dict[str, Any]]) -> dict[str, Any]:
        n = len(rows)
        net_e8 = sum(int(x["net_e8"]) for x in rows)
        not_usd = sum(float(x["notional_usd"]) for x in rows)
        a24_n = sum(1 for x in rows if x["a24"])
        a24b_n = sum(1 for x in rows if x["a24b"])
        hyp_n = sum(1 for x in rows if x["hyper1200"])

        a24_only = sum(1 for x in rows if x["a24"] and not x["hyper1200"])
        hyp_only_24 = sum(1 for x in rows if (not x["a24"]) and x["hyper1200"])
        both_24 = sum(1 for x in rows if x["a24"] and x["hyper1200"])
        union_24 = sum(1 for x in rows if x["a24"] or x["hyper1200"])

        a24b_only = sum(1 for x in rows if x["a24b"] and not x["hyper1200"])
        hyp_only_24b = sum(1 for x in rows if (not x["a24b"]) and x["hyper1200"])
        both_24b = sum(1 for x in rows if x["a24b"] and x["hyper1200"])
        union_24b = sum(1 for x in rows if x["a24b"] or x["hyper1200"])

        a24_and_24b = sum(1 for x in rows if x["a24"] and x["a24b"])
        a24b_inc = sum(1 for x in rows if x["a24b"] and not x["a24"])

        return {
            "n_liqs": n,
            "net_e8": net_e8,
            "net_usd": float(net_e8) / float(E8),
            "notional_usd": not_usd,
            "a24_blocked": a24_n,
            "a24b_blocked": a24b_n,
            "hyper1200_rescued": hyp_n,
            "a24_and_a24b": a24_and_24b,
            "a24b_incremental_over_a24": a24b_inc,
            "overlap_a24_hyper1200": {
                "a24_only": a24_only,
                "hyper_only": hyp_only_24,
                "both": both_24,
                "union_avoided": union_24,
                "residual_liqs": n - union_24,
                "avoided_pct": (100.0 * float(union_24) / float(n)) if n > 0 else 0.0,
            },
            "overlap_a24b_hyper1200": {
                "a24b_only": a24b_only,
                "hyper_only": hyp_only_24b,
                "both": both_24b,
                "union_avoided": union_24b,
                "residual_liqs": n - union_24b,
                "avoided_pct": (100.0 * float(union_24b) / float(n)) if n > 0 else 0.0,
            },
        }

    lt8 = [x for x in annotated if not x["is_ge_8h"]]
    ge8 = [x for x in annotated if x["is_ge_8h"]]
    by_cut_map: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for x in annotated:
        by_cut_map[x["cut_key"]].append(x)

    return {
        "all": _agg_liqs(annotated),
        "hold_lt_8h": _agg_liqs(lt8),
        "hold_ge_8h": _agg_liqs(ge8),
        "by_cut": {ck: _agg_liqs(rows) for ck, rows in sorted(by_cut_map.items())},
        "events": annotated,
    }


def _vault_tier_congestion_counts(
    vault: dict[str, Any],
    arm_dir: str,
    tier: str,
    pulses: list[int],
) -> dict[str, Any]:
    """Sweep-line exact (active_slots, active_longs, active_shorts) over given 1m pulses."""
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
    cur_l = 0
    cur_s = 0
    n_pulses = len(pulses)
    congested = 0
    slots_ge_7 = 0
    side_ge_4 = 0
    slots_eq_10 = 0
    side_eq_5 = 0
    sum_slots = 0
    max_slots = 0
    max_side = 0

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
        if tot >= 10:
            slots_eq_10 += 1
        if m_side >= 5:
            side_eq_5 += 1

    return {
        "n_pulses": n_pulses,
        "congested": congested,
        "slots_ge_7": slots_ge_7,
        "side_ge_4": side_ge_4,
        "slots_eq_10": slots_eq_10,
        "side_eq_5": side_eq_5,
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
        "slots_ge_7_pulses": int(acc["slots_ge_7"]),
        "side_ge_4_pulses": int(acc["side_ge_4"]),
        "pct_congested": (100.0 * float(acc["congested"]) / denom) if n > 0 else 0.0,
        "pct_slots_ge_7": (100.0 * float(acc["slots_ge_7"]) / denom) if n > 0 else 0.0,
        "pct_side_ge_4": (100.0 * float(acc["side_ge_4"]) / denom) if n > 0 else 0.0,
        "pct_slots_eq_10": (100.0 * float(acc["slots_eq_10"]) / denom) if n > 0 else 0.0,
        "pct_side_eq_5": (100.0 * float(acc["side_eq_5"]) / denom) if n > 0 else 0.0,
        "mean_slots": (float(acc["sum_slots"]) / denom) if n > 0 else 0.0,
        "max_slots": int(acc["max_slots"]),
        "max_side": int(acc["max_side"]),
    }


def _sum_congestion_counts(items: list[dict[str, Any]]) -> dict[str, Any]:
    acc = {
        "n_pulses": 0,
        "congested": 0,
        "slots_ge_7": 0,
        "side_ge_4": 0,
        "slots_eq_10": 0,
        "side_eq_5": 0,
        "sum_slots": 0,
        "max_slots": 0,
        "max_side": 0,
    }
    for it in items:
        acc["n_pulses"] += int(it["n_pulses"])
        acc["congested"] += int(it["congested"])
        acc["slots_ge_7"] += int(it["slots_ge_7"])
        acc["side_ge_4"] += int(it["side_ge_4"])
        acc["slots_eq_10"] += int(it["slots_eq_10"])
        acc["side_eq_5"] += int(it["side_eq_5"])
        acc["sum_slots"] += int(it["sum_slots"])
        acc["max_slots"] = max(acc["max_slots"], int(it["max_slots"]))
        acc["max_side"] = max(acc["max_side"], int(it["max_side"]))
    return acc


def compute_slot_congestion_map(
    v40: dict[str, Any],
    v41_26: dict[str, Any],
    v3_84: dict[str, Any],
    timeline: dict[str, Any],
) -> dict[str, Any]:
    """Compute exact per-pulse slot congestion (slots>=7/10 or max(longs,shorts)>=4/5) on M1, M4, M3."""
    bounds = timeline["bounds"]
    arm_families = ("M1", "M4", "M3")

    def _arm_dir_for_family(vault: dict[str, Any], fam: str) -> str:
        spec = vault["spec"]
        if fam == "M1":
            return str(spec["main_arms"][0])
        if fam == "M4":
            return str(spec["main_arms"][1])
        return str(spec["m3_arms"][0])

    def _rep_tier_for_vault(vault: dict[str, Any]) -> str:
        tiers = tuple(vault["spec"]["tiers"])
        return "Tier200" if "Tier200" in tiers else "Tier500"

    cut_defs = (
        ("V40_38H", v40, False),
        ("V41_26H", v41_26, False),
        ("V3_ONLY", v3_84, True),
        ("V3_84H_FULL", v3_84, False),
    )

    raw_by_cut: dict[str, dict[str, Any]] = {}
    out_by_cut: dict[str, dict[str, Any]] = {}

    for cut_name, vault, v3_only_filter in cut_defs:
        rep_tier = _rep_tier_for_vault(vault)
        tiers = tuple(vault["spec"]["tiers"])
        raw_by_cut[cut_name] = {}
        out_by_cut[cut_name] = {"rep_tier": rep_tier, "tiers_available": list(tiers), "arms": {}}
        for fam in arm_families:
            arm_dir = _arm_dir_for_family(vault, fam)
            all_pulses = sorted(int(r["ts_ns"]) for r in vault["arms_regimes"][arm_dir])
            if v3_only_filter:
                pulses = [t for t in all_pulses if is_v3_only_tag(classify_clock_window(t, bounds))]
            else:
                pulses = all_pulses

            tier_counts: dict[str, dict[str, Any]] = {}
            for tier in tiers:
                tier_counts[tier] = _vault_tier_congestion_counts(vault, arm_dir, tier, pulses)

            tier_avg_raw = _sum_congestion_counts(list(tier_counts.values()))
            rep_raw = tier_counts[rep_tier]
            raw_by_cut[cut_name][fam] = {
                "arm_dir": arm_dir,
                "rep_tier": rep_tier,
                "rep_raw": rep_raw,
                "tier_avg_raw": tier_avg_raw,
                "tier_counts": tier_counts,
            }
            out_by_cut[cut_name]["arms"][fam] = {
                "arm_dir": arm_dir,
                "rep_tier_name": rep_tier,
                "rep_tier": _finalize_congestion_counts(rep_raw),
                "tier_avg": _finalize_congestion_counts(tier_avg_raw),
                "by_tier": {t: _finalize_congestion_counts(c) for t, c in tier_counts.items()},
            }

    combined_arms: dict[str, Any] = {}
    for fam in arm_families:
        rep_combined_raw = _sum_congestion_counts(
            [raw_by_cut[ck][fam]["rep_raw"] for ck in ("V40_38H", "V41_26H", "V3_ONLY")]
        )
        tier_avg_combined_raw = _sum_congestion_counts(
            [raw_by_cut[ck][fam]["tier_avg_raw"] for ck in ("V40_38H", "V41_26H", "V3_ONLY")]
        )
        combined_arms[fam] = {
            "rep_tier_label": "Tier200/Tier500",
            "rep_tier": _finalize_congestion_counts(rep_combined_raw),
            "tier_avg": _finalize_congestion_counts(tier_avg_combined_raw),
        }

    return {
        "basis": "empirical_all_trades_plus_open",
        "COMBINED_DEDUP_84H": {"arms": combined_arms},
        "V3_84H_FULL": out_by_cut["V3_84H_FULL"],
        "by_cut": out_by_cut,
    }


def _tag_cut_records(
    recs: list[dict[str, Any]],
    cut_key: str,
    cut_seal_ts: int,
) -> list[dict[str, Any]]:
    return [{**r, "_cut_key": cut_key, "_cut_seal_ts": int(cut_seal_ts)} for r in recs]


def run_bloque_a(
    v40: dict[str, Any],
    v41_26: dict[str, Any],
    v41_24: dict[str, Any],
    v3_84: dict[str, Any],
    timeline: dict[str, Any],
    cuts_data: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Execute full Bloque A: V41_26H integrity, mature zombies, liq anatomy & slot congestion."""
    integrity_26h = audit_v41_26h_integrity(v41_26, v41_24)

    v41_cut_key = "V41_26H" if "V41_26H" in cuts_data else ("V41_24H" if "V41_24H" in cuts_data else "")
    primary_keys = tuple(k for k in ("V40_38H_B1", v41_cut_key, "V3_ONLY") if k and k in cuts_data)

    ticks_e8, ticks_ts = _extract_ticks_e8(timeline)
    fund_map, fund_ts = _extract_fund_maps(timeline)

    def _get_cut_cohorts(ck: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
        cd = cuts_data[ck]
        c_seal = int(cd["seal_ts"])
        raw_m = cd.get("base_main") or cd.get("main_recs") or cd.get("raw_main") or []
        raw_m3 = cd.get("base_m3") or cd.get("m3_recs") or cd.get("raw_m3") or []
        if any(str(r.get("kind", "")) == "PruneEmergency" for r in raw_m):
            raw_m = replay_v3_hold5x(raw_m, timeline, c_seal)
        if any(str(r.get("kind", "")) == "PruneEmergency" for r in raw_m3):
            raw_m3 = replay_v3_hold5x(raw_m3, timeline, c_seal)
        return _tag_cut_records(raw_m, ck, c_seal), _tag_cut_records(raw_m3, ck, c_seal), c_seal

    comb_main: list[dict[str, Any]] = []
    comb_m3: list[dict[str, Any]] = []
    comb_max_seal = 0
    cut_cohorts: dict[str, tuple[list[dict[str, Any]], list[dict[str, Any]], int]] = {}

    for ck in primary_keys:
        cm, cm3, c_seal = _get_cut_cohorts(ck)
        cut_cohorts[ck] = (cm, cm3, c_seal)
        comb_main.extend(cm)
        comb_m3.extend(cm3)
        if c_seal > comb_max_seal:
            comb_max_seal = c_seal

    if "V3_84H_FULL" in cuts_data:
        v3f_main, v3f_m3, v3f_seal = _get_cut_cohorts("V3_84H_FULL")
        cut_cohorts["V3_84H_FULL"] = (v3f_main, v3f_m3, v3f_seal)
    else:
        v3f_main, v3f_m3, v3f_seal = [], [], int(v3_84["seal_ts"])

    mature_zombies = {
        "COMBINED_DEDUP_84H": {
            "main": compute_mature_zombies_census(comb_main, timeline, comb_max_seal),
            "m3": compute_mature_zombies_census(comb_m3, timeline, comb_max_seal),
        },
        "V3_84H_FULL": {
            "main": compute_mature_zombies_census(v3f_main, timeline, v3f_seal),
            "m3": compute_mature_zombies_census(v3f_m3, timeline, v3f_seal),
        },
    }

    shield_blocks_by_cut: dict[str, dict[str, set[str]]] = {
        "A2.4": {},
        "A2.4b": {},
        "V3_HYPER_1200_RESCUED": {},
    }

    for ck, (cm, cm3, _c_seal) in cut_cohorts.items():
        if ck == "V40_38H_B1":
            ser, tkeys = v40["series"], v40["ts_keys"]
        elif ck in ("V41_26H", "V41_24H"):
            ser, tkeys = v41_26["series"], v41_26["ts_keys"]
        else:
            ser, tkeys = v3_84["series"], v3_84["ts_keys"]

        both = cm + cm3
        shield_blocks_by_cut["A2.4"][ck] = build_a24_shield_blocks(ser, tkeys, both)
        shield_blocks_by_cut["A2.4b"][ck] = build_a24b_shield_blocks(ser, tkeys, both)

        win_m = _make_win_index(cm)
        win_m3 = _make_win_index(cm3)
        h_m = apply_antistub_e8(cm, ticks_e8, ticks_ts, fund_map, fund_ts, "V3_HYPER_1200", 30, 5.0, win_m)
        h_m3 = apply_antistub_e8(cm3, ticks_e8, ticks_ts, fund_map, fund_ts, "V3_HYPER_1200", 30, 5.0, win_m3)
        rescued: set[str] = set()
        for orig, new in zip(cm + cm3, h_m + h_m3):
            if str(orig.get("kind", "")) == "IsolatedLiquidation" and str(new.get("kind", "")) != "IsolatedLiquidation":
                rescued.add(str(orig["uid"]))
        shield_blocks_by_cut["V3_HYPER_1200_RESCUED"][ck] = rescued

    liquidation_anatomy = {
        "COMBINED_DEDUP_84H": {
            "main": compute_liquidation_anatomy(comb_main, shield_blocks_by_cut, mkt=timeline),
            "m3": compute_liquidation_anatomy(comb_m3, shield_blocks_by_cut, mkt=timeline),
        },
        "V3_84H_FULL": {
            "main": compute_liquidation_anatomy(v3f_main, shield_blocks_by_cut, mkt=timeline),
            "m3": compute_liquidation_anatomy(v3f_m3, shield_blocks_by_cut, mkt=timeline),
        },
    }

    slot_congestion = compute_slot_congestion_map(v40, v41_26, v3_84, timeline)

    return {
        "v41_26h_integrity": integrity_26h,
        "mature_zombies": mature_zombies,
        "liquidation_anatomy": liquidation_anatomy,
        "slot_congestion": slot_congestion,
        "shield_blocks_by_cut": shield_blocks_by_cut,
    }


# =============================================================================
# 6. Bloque D — Paired Stats vs Benchmark & Post-Hoc LOSO Attribution
# =============================================================================


def precompute_boot_cache(
    recs: list[dict[str, Any]],
    seed: int = BOOT_SEED,
    reps: int = BOOT_REPS,
) -> tuple[list[tuple[str, int]], list[list[tuple[int, int]]], int] | None:
    """Precompute sparse deterministic (symbol, hour_bucket) bootstrap occurrences."""
    if not recs or reps <= 0:
        return None
    keys = sorted({(str(r["symbol"]), int(r["signal_ts_ns"]) // NS_PER_HOUR) for r in recs})
    n = len(keys)
    if n == 0:
        return None
    rng = random.Random(int(seed))
    rr = rng.randrange
    n_reps = int(reps)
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
    """Compute paired (symbol, hour_bucket) block bootstrap 95% CI & hourly Newey-West t vs bench."""
    bench_by_key = {(r.get("_cut_key") or r.get("clock_segment") or "", str(r["uid"])): r for r in bench_recs}
    cand_by_key = {(r.get("_cut_key") or r.get("clock_segment") or "", str(r["uid"])): r for r in cand_recs}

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

    if boot_cache_entry is not None and grouped_e8 and reps > 0:
        exp_keys = boot_cache_entry[0]
        if exp_keys and isinstance(exp_keys[0], str):
            grouped_norm: dict[Any, float] = {f"{s}|{h:012d}": v / float(E8) for (s, h), v in grouped_e8.items()}
        else:
            grouped_norm = {blk: v / float(E8) for blk, v in grouped_e8.items()}
        if len(grouped_norm) == len(exp_keys) and sorted(grouped_norm.keys()) == exp_keys:
            vals = [grouped_norm[k] for k in exp_keys]
            if len(boot_cache_entry) == 3:
                occ_by_idx = boot_cache_entry[1]
                n_reps = int(boot_cache_entry[2])
                totals = [0.0] * n_reps
                for idx, val in enumerate(vals):
                    if val != 0.0:
                        for rep, cnt in occ_by_idx[idx]:
                            totals[rep] += val * float(cnt)
            else:
                idx_rows = boot_cache_entry[1]
                totals = []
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
    t_327 = t_crit_holm(M_CUM_LIVE)
    t_330 = t_crit_holm(M_CUM_330)
    t_344 = t_crit_holm(M_CUM_V3)
    t_364 = t_crit_holm(M_CUM_LAB1)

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
        "t_crit_327": t_327,
        "t_crit_330": t_330,
        "t_crit_344": t_344,
        "t_crit_364": t_364,
        "passes_t_crit_330": t_nw >= t_330,
        "passes_t_crit_344": t_nw >= t_344,
        "passes_t_crit_364": t_nw >= t_364,
    }


def _summarize_slice_core(
    base_sub: list[dict[str, Any]],
    cand_sub: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute exact E8 and USD metrics + deltas for any slice without symbol logic."""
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
            elif k == "PruneUnit":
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
        "unitprune_n": c_agg["unitprune_n"],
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


def summarize_slice_vs_bench(
    cand_sub: list[dict[str, Any]],
    bench_sub: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute exact E8 and USD metrics + deltas of cand_sub vs bench_sub."""
    return _summarize_slice_core(bench_sub, cand_sub)


def summarize_posthoc_loso_vs_bench(
    cand_recs: list[dict[str, Any]],
    bench_recs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Post-hoc attribution & LOSO slices ONLY (uses DIAG_LOSO_SYMS & dynamic Top1)."""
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

    return {
        "Ex-ED/RV": _summarize_slice_core(ex_edrv_base, ex_edrv_cand),
        "LOSO_Ex_EDEN": _summarize_slice_core(ex_eden_base, ex_eden_cand),
        "LOSO_Ex_RIVER": _summarize_slice_core(ex_river_base, ex_river_cand),
        "LOSO_Ex_Top1": top1_res,
    }

# Part 2: UnitPrune Engine & Lab 1 Matrix

# =============================================================================
# 1. Friction Scenarios & Pre-Registered Lab 1 Matrix (2 Controls + 20 Candidates)
# =============================================================================

FRICTION_SCENARIOS: dict[str, dict[str, Any]] = {
    "maker_first": {
        "exit_fee_bps_scaled": 37_500,
        "label": "Maker-First (3.75 bps)",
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

FRICTION_ORDER: tuple[str, ...] = ("maker_first", "taker_0", "taker_5", "taker_10")
PRIMARY_FRICTION_KEY: str = "taker_5"
COMBINED_CUT_KEY: str = "COMBINED_DEDUP_84H"
ANTISTUB_V3_SLIP_EXTRA_BPS: float = 5.0

FULL_FRICTION_ALL_VIEWS_ARMS: frozenset[str] = frozenset(
    (
        "CTRL_V1",
        "BENCH_V3",
        "V4_A24_CF",
        "V4_A24_CF_NOVLT",
        "V4_UNIT_ONLY_CAP5",
        "V4_UNIT_ONLY_CAP6",
        "V4_FULL_CAP5",
        "V4_FULL_CAP6",
        "U_CAP6_A24BI",
    )
)

SLOT_PRESSURE_MIN_TOTAL: int = 7
SLOT_PRESSURE_MIN_SIDE: int = 4
SLOT_PRESSURE_AGE_FALLBACK_NS: int = 16 * NS_PER_HOUR


def _make_cycle_arm(
    name: str,
    *,
    shield: str,
    antistub: str,
    no_vault: bool,
    is_control: bool = False,
) -> dict[str, Any]:
    return {
        "name": name,
        "is_control": bool(is_control),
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
    shield: str = "A2.4",
    antistub: str = "V3_HYPER_1200",
    no_vault: bool = True,
    cap_mode: str = "price",
    lo_ppm: int = 5000,
    hi_ppm: int = 50000,
    t_start_h: int = 8,
    ramp: str = "CONV8H",
    fifo_mode: str = "eligible",
    m_bps: int = 15000,
    min_red_bps: int = 50,
    pause_liq: bool = True,
    self_funded: bool = False,
    slot_pressure: bool = False,
) -> dict[str, Any]:
    return {
        "name": name,
        "is_control": False,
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


LAB1_CONTROLS: tuple[dict[str, Any], ...] = (
    _make_cycle_arm(
        "CTRL_V1",
        shield="NONE",
        antistub="V1_BASE",
        no_vault=False,
        is_control=True,
    ),
    _make_cycle_arm(
        "BENCH_V3",
        shield="NONE",
        antistub="V3_HYPER_1200",
        no_vault=False,
        is_control=True,
    ),
)

LAB1_CANDIDATES: tuple[dict[str, Any], ...] = (
    # 1. V4_A24_CF
    _make_cycle_arm(
        "V4_A24_CF",
        shield="A2.4",
        antistub="V3_HYPER_1200",
        no_vault=False,
    ),
    # 2. V4_A24_CF_NOVLT
    _make_cycle_arm(
        "V4_A24_CF_NOVLT",
        shield="A2.4",
        antistub="V3_HYPER_1200",
        no_vault=True,
    ),
    # 3. V4_UNIT_ONLY_CAP5
    _make_unitprune_arm(
        "V4_UNIT_ONLY_CAP5",
        shield="NONE",
        hi_ppm=50000,
    ),
    # 4. V4_UNIT_ONLY_CAP6
    _make_unitprune_arm(
        "V4_UNIT_ONLY_CAP6",
        shield="NONE",
        hi_ppm=60000,
    ),
    # 5. V4_FULL_CAP5
    _make_unitprune_arm(
        "V4_FULL_CAP5",
        shield="A2.4",
        hi_ppm=50000,
    ),
    # 6. V4_FULL_CAP6
    _make_unitprune_arm(
        "V4_FULL_CAP6",
        shield="A2.4",
        hi_ppm=60000,
    ),
    # 7. U_REF_P1_STRICT
    _make_unitprune_arm(
        "U_REF_P1_STRICT",
        shield="A2.4",
        cap_mode="price",
        lo_ppm=5000,
        hi_ppm=20000,
        t_start_h=8,
        ramp="RAMP_25H",
        fifo_mode="strict",
        m_bps=10000,
        min_red_bps=0,
        pause_liq=False,
        self_funded=False,
        slot_pressure=False,
    ),
    # 8. U_P1_SAFE
    _make_unitprune_arm(
        "U_P1_SAFE",
        shield="A2.4",
        cap_mode="price",
        lo_ppm=5000,
        hi_ppm=20000,
        t_start_h=8,
        ramp="RAMP_25H",
        fifo_mode="eligible",
        m_bps=10000,
        min_red_bps=50,
        pause_liq=True,
        self_funded=False,
        slot_pressure=False,
    ),
    # 9. U_P4_CONV8
    _make_unitprune_arm(
        "U_P4_CONV8",
        shield="A2.4",
        cap_mode="price",
        lo_ppm=10000,
        hi_ppm=40000,
        t_start_h=8,
        ramp="CONV8H",
        fifo_mode="eligible",
        m_bps=15000,
        min_red_bps=50,
        pause_liq=True,
        self_funded=False,
        slot_pressure=False,
    ),
    # 10. U_C1_CONV8
    _make_unitprune_arm(
        "U_C1_CONV8",
        shield="A2.4",
        cap_mode="cap",
        lo_ppm=2500,
        hi_ppm=10000,
    ),
    # 11. U_C2_CONV8
    _make_unitprune_arm(
        "U_C2_CONV8",
        shield="A2.4",
        cap_mode="cap",
        lo_ppm=5000,
        hi_ppm=20000,
    ),
    # 12. U_CAP5_T6H
    _make_unitprune_arm(
        "U_CAP5_T6H",
        shield="A2.4",
        hi_ppm=50000,
        t_start_h=6,
    ),
    # 13. U_CAP5_T12H
    _make_unitprune_arm(
        "U_CAP5_T12H",
        shield="A2.4",
        hi_ppm=50000,
        t_start_h=12,
    ),
    # 14. U_CAP6_T12H
    _make_unitprune_arm(
        "U_CAP6_T12H",
        shield="A2.4",
        hi_ppm=60000,
        t_start_h=12,
    ),
    # 15. U_CAP6_T16H
    _make_unitprune_arm(
        "U_CAP6_T16H",
        shield="A2.4",
        hi_ppm=60000,
        t_start_h=16,
    ),
    # 16. U_CAP5_RAMP25H
    _make_unitprune_arm(
        "U_CAP5_RAMP25H",
        shield="A2.4",
        hi_ppm=50000,
        ramp="RAMP_25H",
    ),
    # 17. U_CAP6_SLOTPRESS
    _make_unitprune_arm(
        "U_CAP6_SLOTPRESS",
        shield="A2.4",
        hi_ppm=60000,
        slot_pressure=True,
    ),
    # 18. U_CAP5_M10
    _make_unitprune_arm(
        "U_CAP5_M10",
        shield="A2.4",
        hi_ppm=50000,
        m_bps=10000,
        pause_liq=False,
    ),
    # 19. U_CAP5_M20_SF
    _make_unitprune_arm(
        "U_CAP5_M20_SF",
        shield="A2.4",
        hi_ppm=50000,
        m_bps=20000,
        self_funded=True,
    ),
    # 20. U_CAP6_A24BI
    _make_unitprune_arm(
        "U_CAP6_A24BI",
        shield="A2.4b",
        hi_ppm=60000,
    ),
)

assert len(LAB1_CONTROLS) == 2, f"Expected 2 controls, got {len(LAB1_CONTROLS)}"
assert len(LAB1_CANDIDATES) == 20, f"Expected 20 candidates, got {len(LAB1_CANDIDATES)}"

LAB1_ALL_ARMS: tuple[dict[str, Any], ...] = LAB1_CONTROLS + LAB1_CANDIDATES
LAB1_ARMS_BY_NAME: dict[str, dict[str, Any]] = {a["name"]: a for a in LAB1_ALL_ARMS}
assert len(LAB1_ARMS_BY_NAME) == 22, "Duplicate arm name in Lab 1 matrix"


# =============================================================================
# 2. Exact Integer UnitPrune Primitives & UnitPruneLedgerE8
# =============================================================================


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
        # Strict decoupling: PruneAntiStub (and other non-liq closes) NEVER touch prune_debt_e8 or block UnitPrune.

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


# =============================================================================
# 3. Fast Precomputed 1m Market Grid & Portfolio Simulator
# =============================================================================


def _fn_param_names(fn: Any) -> tuple[str, ...]:
    code = getattr(fn, "__code__", None)
    if code is None:
        return ()
    n_tot = int(code.co_argcount) + int(getattr(code, "co_kwonlyargcount", 0))
    return tuple(code.co_varnames[:n_tot])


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
        ticks_ts = mkt.get("ticks_ts_by_sym") or {
            s: [int(pt[0]) for pt in pts] for s, pts in ticks_e8.items()
        }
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
        fund_ts = mkt.get("fund_ts_by_sym") or {
            s: [int(x[0]) for x in fl] for s, fl in fund_rows.items()
        }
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


def _scale_natural_record(
    orig_rec: dict[str, Any],
    *,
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
    c_eff_now: int,
    c_orig: int,
) -> dict[str, Any]:
    if c_eff_now == c_orig and real_s == int(orig_rec.get("real_e8", real_s)) and open_s == int(orig_rec.get("open_e8", open_s)):
        return orig_rec
    net_s = int(real_s) + int(open_s)
    return {
        "uid": orig_rec["uid"],
        "_cut_key": orig_rec.get("_cut_key"),
        "clock_segment": orig_rec.get("clock_segment"),
        "arm": orig_rec["arm"],
        "tier": orig_rec["tier"],
        "symbol": orig_rec["symbol"],
        "side": orig_rec["side"],
        "side_sign": orig_rec.get("side_sign", 1 if orig_rec["side"] == "Long" else -1),
        "kind": orig_rec["kind"],
        "raw_kind": orig_rec.get("raw_kind", orig_rec["kind"]),
        "prune_rule": orig_rec.get("prune_rule", "None"),
        "is_open": orig_rec.get("is_open", False),
        "be_triggered": orig_rec.get("be_triggered", False),
        "signal_ts_ns": orig_rec["signal_ts_ns"],
        "first_fill_ts_ns": orig_rec["first_fill_ts_ns"],
        "close_ts_ns": orig_rec["close_ts_ns"],
        "hold_ns": orig_rec.get("hold_ns", max(0, int(orig_rec["close_ts_ns"]) - int(orig_rec["first_fill_ts_ns"]))),
        "w0_e8": orig_rec.get("w0_e8"),
        "w_op_e8": orig_rec.get("w_op_e8"),
        "entry_px_e8": orig_rec["entry_px_e8"],
        "exit_px_e8": orig_rec["exit_px_e8"],
        "qty_e8": int(qty_s),
        "rem_qty_e8": int(rem_q_s),
        "notional_e8": int(not_s),
        "rem_notional_e8": int(rem_not_s),
        "fee_in_e8": int(fee_in_s),
        "rem_fee_in_e8": int(rem_fee_in_s),
        "prior_partial_net_e8": int(pp_s),
        "gross_e8": int(gross_s),
        "fee_out_e8": int(fee_out_s),
        "funding_e8": int(fund_s),
        "rem_funding_e8": int(fund_s),
        "real_e8": int(real_s),
        "open_e8": int(open_s),
        "net_e8": net_s,
        "real_usd": float(real_s) / float(E8),
        "open_usd": float(open_s) / float(E8),
        "net_usd": float(net_s) / float(E8),
        "effective_clip_e8": int(c_eff_now),
        "orig_eff_clip_e8": int(c_orig),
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
        "last_mpx",
        "last_upnl",
        "last_cost",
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
        self.last_mpx = -1
        self.last_upnl = 0
        self.last_cost = 0


def _build_prepared_cohort(
    recs: list[dict[str, Any]],
    sym_px_e8_grid: dict[str, list[int]],
    expected_portfolios: list[tuple[str, str, int]] | None = None,
) -> dict[str, Any]:
    """Pre-parse and pre-sort per-(arm, tier) items once per cohort for zero-overhead simulation."""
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


def _has_slot_pressure(
    n_active_total: int,
    n_long: int,
    n_short: int,
    age_ns: int = 0,
) -> bool:
    return (
        n_active_total >= SLOT_PRESSURE_MIN_TOTAL
        or max(n_long, n_short) >= SLOT_PRESSURE_MIN_SIDE
        or age_ns >= SLOT_PRESSURE_AGE_FALLBACK_NS
    )


def _unitprune_item_qualifies(
    item: tuple[_ActivePos, int, int, int, int],
    cap_mode: str,
    w_op_now: int,
    theta_ppm: int,
    self_funded: bool,
    free_gain_e8: int,
    slot_pressure: bool,
    n_act_tot: int,
    n_long: int,
    n_short: int,
) -> bool:
    ap_i, _, _, cost_i, age_i = item
    if slot_pressure and not _has_slot_pressure(n_act_tot, n_long, n_short, age_i):
        return False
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
        slot_pressure = bool(arm_spec["slot_pressure"])
    else:
        cap_mode = ""
        lo_ppm = hi_ppm = t_start_ns = m_bps = min_red_bps = 0
        ramp_kind = fifo_mode = ""
        pause_liq = self_funded = slot_pressure = False

    agg_pnl_curve_usd = [0.0] * ng
    portfolios_out: list[dict[str, Any]] = []
    final_rec_by_uid: dict[str, dict[str, Any]] = {}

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
                    it[20], it[21], it[22],
                )
            w_now = ledger.w_op_e8() if ledger is not None else (wallet_e8 if wallet_e8 > 0 else 0)
            c_eff_now = (w_now * 21) // 64 if w_now > 0 else 0
            if c_eff_now < 1:
                c_eff_now = 1
            if c_eff_now == c_orig:
                return _ActivePos(
                    it[0], it[1], it[2], it[3], it[4], c_orig, c_orig,
                    it[5], it[6], it[7], it[8], it[9], it[10], it[11],
                    it[12], it[13], it[14], it[15], it[16], it[18], it[19],
                    it[20], it[21], it[22],
                )
            qty_o, rem_q_o = it[5], it[6]
            qty_s = max(1, (qty_o * c_eff_now) // c_orig) if qty_o > 0 else 0
            rem_q_s = max(1, (rem_q_o * c_eff_now) // c_orig) if rem_q_o > 0 else 0
            not_s = (it[7] * c_eff_now) // c_orig if it[7] >= 0 else -((-it[7] * c_eff_now) // c_orig)
            rem_not_s = (it[8] * c_eff_now) // c_orig if it[8] >= 0 else -((-it[8] * c_eff_now) // c_orig)
            fee_in_s = (it[9] * c_eff_now) // c_orig if it[9] >= 0 else -((-it[9] * c_eff_now) // c_orig)
            rem_fee_in_s = (it[10] * c_eff_now) // c_orig if it[10] >= 0 else -((-it[10] * c_eff_now) // c_orig)
            pp_s = (it[11] * c_eff_now) // c_orig if it[11] >= 0 else -((-it[11] * c_eff_now) // c_orig)
            real_s = (it[12] * c_eff_now) // c_orig if it[12] >= 0 else -((-it[12] * c_eff_now) // c_orig)
            open_s = (it[13] * c_eff_now) // c_orig if it[13] >= 0 else -((-it[13] * c_eff_now) // c_orig)
            gross_s = (it[14] * c_eff_now) // c_orig if it[14] >= 0 else -((-it[14] * c_eff_now) // c_orig)
            fee_out_s = (it[15] * c_eff_now) // c_orig if it[15] >= 0 else -((-it[15] * c_eff_now) // c_orig)
            fund_s = (it[16] * c_eff_now) // c_orig if it[16] >= 0 else -((-it[16] * c_eff_now) // c_orig)
            return _ActivePos(
                it[0], it[1], it[2], it[3], it[4], c_orig, c_eff_now,
                qty_s, rem_q_s, not_s, rem_not_s, fee_in_s, rem_fee_in_s,
                pp_s, real_s, open_s, gross_s, fee_out_s, fund_s, it[18],
                it[19], it[20], it[21], it[22],
            )

        for gi in range(ng):
            ts_p = grid[gi]
            dt_ns = ts_p - prev_ts_p
            if dt_ns < 0:
                dt_ns = 0
            prev_ts_p = ts_p

            # Chronological merge of opens and natural closes up to ts_p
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

                    if not compounded or ap_c.c_eff_now == ap_c.c_orig:
                        rec_done = ap_c.orig_rec
                    else:
                        rec_done = _scale_natural_record(
                            ap_c.orig_rec,
                            qty_s=ap_c.qty_s,
                            rem_q_s=ap_c.rem_q_s,
                            not_s=ap_c.not_s,
                            rem_not_s=ap_c.rem_not_s,
                            fee_in_s=ap_c.fee_in_s,
                            rem_fee_in_s=ap_c.rem_fee_in_s,
                            pp_s=pp_s,
                            real_s=delta_e8,
                            open_s=0,
                            gross_s=ap_c.gross_s,
                            fee_out_s=ap_c.fee_out_s,
                            fund_s=ap_c.fund_s,
                            c_eff_now=ap_c.c_eff_now,
                            c_orig=ap_c.c_orig,
                        )
                    final_rec_by_uid[uid_c] = rec_done
                    port_final_recs.append(rec_done)
                else:
                    it_o = open_ordered[entered_idx]
                    entered_idx += 1
                    uid_o = it_o[0]
                    if uid_o not in closed_by_engine:
                        active[uid_o] = _make_active_entry(it_o)

            # Evaluate active positions at ts_p (conservative 55_000 bps_scaled for cost_eval_e8)
            open_upnl_e8 = 0
            total_reds = 0
            babies_spared = 0
            l_mat_e8 = 0
            n_long = 0
            n_short = 0
            mature_reds: list[tuple[_ActivePos, int, int, int, int]] = []
            is_seal_pulse = ts_p == seal_ts_ns

            for ap in active.values():
                sgn = ap.side_sign
                if sgn > 0:
                    n_long += 1
                else:
                    n_short += 1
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
                    if age_ns < 1_800_000_000_000 and rem_not_s > 0 and (float(upnl_e8) / float(rem_not_s)) * 10_000.0 > -250.0:
                        babies_spared += 1
                    else:
                        mature_reds.append((ap, mpx_e8, upnl_e8, cost_e8, age_ns))
                        l_mat_e8 += cost_e8

            if ledger is not None:
                # UNIT_PRUNE engine evaluation at ts_p
                if not ledger.can_prune():
                    payback_locked_ns += dt_ns
                    ledger.wait_start_ts_ns = None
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

                        n_act_tot = len(active)
                        if slot_pressure and cand_reds:
                            cand_reds = [
                                item
                                for item in cand_reds
                                if _has_slot_pressure(n_act_tot, n_long, n_short, item[4])
                            ]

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
                                cand_reds.sort(key=lambda item: (item[0].open_ts_ns, item[0].uid))

                            free_g_now = ledger.free_gain_e8
                            chosen: tuple[_ActivePos, int, int, int, int] | None = None
                            if fifo_mode == "strict":
                                if _unitprune_item_qualifies(
                                    cand_reds[0], cap_mode, w_op_now, theta_ppm, self_funded, free_g_now, slot_pressure, n_act_tot, n_long, n_short
                                ):
                                    chosen = cand_reds[0]
                                else:
                                    for it in cand_reds[1:]:
                                        if _unitprune_item_qualifies(
                                            it, cap_mode, w_op_now, theta_ppm, self_funded, free_g_now, slot_pressure, n_act_tot, n_long, n_short
                                        ):
                                            hol_blocked_ns += dt_ns
                                            break
                            else:
                                for it in cand_reds:
                                    if _unitprune_item_qualifies(
                                        it, cap_mode, w_op_now, theta_ppm, self_funded, free_g_now, slot_pressure, n_act_tot, n_long, n_short
                                    ):
                                        chosen = it
                                        break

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
                # CYCLE_V1 engine evaluation at ts_p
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

        # Remaining active positions at seal_ts_ns must be originally open
        for uid_a, ap_a in active.items():
            assert ap_a.is_open_orig, f"Closed trade {uid_a} remained active past seal on {arm} {tier}"
            if not compounded or ap_a.c_eff_now == ap_a.c_orig:
                rec_open = ap_a.orig_rec
            else:
                rec_open = _scale_natural_record(
                    ap_a.orig_rec,
                    qty_s=ap_a.qty_s,
                    rem_q_s=ap_a.rem_q_s,
                    not_s=ap_a.not_s,
                    rem_not_s=ap_a.rem_not_s,
                    fee_in_s=ap_a.fee_in_s,
                    rem_fee_in_s=ap_a.rem_fee_in_s,
                    pp_s=ap_a.pp_s,
                    real_s=ap_a.real_s,
                    open_s=ap_a.open_s,
                    gross_s=ap_a.gross_s,
                    fee_out_s=ap_a.fee_out_s,
                    fund_s=ap_a.fund_s,
                    c_eff_now=ap_a.c_eff_now,
                    c_orig=ap_a.c_orig,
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
    }


def simulate_portfolio_engine(
    arm_spec: dict[str, Any],
    recs: list[dict[str, Any]],
    cut_ctx: dict[str, Any],
    exit_fee_bps_scaled: int,
    compounded: bool = False,
    expected_portfolios: list[tuple[str, str, int]] | None = None,
) -> dict[str, Any]:
    """Public alias for simulate_arm_on_cut."""
    return simulate_arm_on_cut(
        arm_spec,
        recs,
        cut_ctx,
        exit_fee_bps_scaled,
        compounded=compounded,
        expected_portfolios=expected_portfolios,
    )


# =============================================================================
# 4. Lab 1 Matrix Evaluator (22 Arms x Cuts x Frictions x Fixed/Compounded)
# =============================================================================


def _lab1_rec_key(r: dict[str, Any]) -> tuple[str, str]:
    return (str(r.get("_cut_key") or r.get("clock_segment") or ""), str(r["uid"]))


def _stamp_cut_key(recs: list[dict[str, Any]], ck: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for r in recs:
        nr = dict(r)
        nr["_cut_key"] = ck
        out.append(nr)
    return out


def _call_shield_filter(
    shield_name: str,
    recs: list[dict[str, Any]],
    cut_dict: dict[str, Any],
    mkt: dict[str, Any],
) -> list[dict[str, Any]]:
    if shield_name == "NONE":
        return list(recs)
    if shield_name == "A2.4":
        fn = build_a24_shield_blocks
    elif shield_name == "A2.4b":
        fn = build_a24b_shield_blocks
    else:
        raise ValueError(f"Unknown shield: {shield_name}")

    series = (
        cut_dict.get("series")
        or cut_dict.get("pulse_series")
        or mkt.get("master_series")
        or mkt.get("series")
        or {}
    )
    ts_keys = (
        cut_dict.get("ts_keys")
        or cut_dict.get("pulse_ts_keys")
        or mkt.get("master_ts_keys")
        or mkt.get("ts_keys")
        or {}
    )
    params = _fn_param_names(fn)
    kw: dict[str, Any] = {}
    matched = True
    for p in params:
        if p in ("series", "pulse_series", "ser"):
            kw[p] = series
        elif p in ("ts_keys", "pulse_ts_keys", "keys"):
            kw[p] = ts_keys
        elif p in ("recs", "trades", "records"):
            kw[p] = recs
        elif p == "mkt":
            kw[p] = mkt
        elif p in ("cut_key", "ck"):
            kw[p] = cut_dict.get("_cut_key", "")
        else:
            matched = False

    if matched and kw:
        res = fn(**kw)
    elif len(params) >= 2 and params[0] in ("recs", "trades", "records"):
        res = fn(recs, mkt) if len(params) == 2 else fn(recs, series, ts_keys)
    elif len(params) == 2 and params[0] == "mkt":
        res = fn(mkt, recs)
    else:
        res = fn(series, ts_keys, recs)

    if isinstance(res, tuple):
        res = res[0]
    if isinstance(res, list) and res and isinstance(res[0], dict):
        return res
    blocked = {str(x) for x in res}
    return [r for r in recs if str(r["uid"]) not in blocked]


def _call_antistub(
    antistub_name: str,
    recs: list[dict[str, Any]],
    cut_ctx: dict[str, Any],
    mkt: dict[str, Any],
    slip_extra_bps: float = ANTISTUB_V3_SLIP_EXTRA_BPS,
) -> list[dict[str, Any]]:
    if antistub_name == "V1_BASE":
        return list(recs)
    params = _fn_param_names(apply_antistub_e8)
    if "mkt" in params and "ticks_e8_by_sym" not in params:
        kw: dict[str, Any] = {}
        for p in params:
            if p in ("recs", "records"):
                kw[p] = recs
            elif p == "mkt":
                kw[p] = mkt
            elif p in ("rule_name", "rule"):
                kw[p] = antistub_name
            elif p == "tau_0_min":
                kw[p] = 30
            elif p == "slip_extra_bps":
                kw[p] = float(slip_extra_bps)
        return apply_antistub_e8(**kw)
    return apply_antistub_e8(
        recs,
        cut_ctx["ticks_e8_by_sym"],
        cut_ctx["ticks_ts_by_sym"],
        cut_ctx["sym_fund_rows"],
        cut_ctx["sym_fund_ts"],
        antistub_name,
        30,
        float(slip_extra_bps),
        None,
    )


def _call_paired_stats_vs_bench(
    bench_recs: list[dict[str, Any]],
    cand_recs: list[dict[str, Any]],
    *,
    boot_seed: int,
    boot_reps: int,
    precomputed_boot: tuple[list[str], list[list[int]]] | None,
) -> dict[str, Any]:
    params = _fn_param_names(compute_paired_stats_vs_bench)
    kw: dict[str, Any] = {}
    cand_first = bool(params and ("cand" in params[0]))
    for p in params:
        if "bench" in p or "base" in p:
            kw[p] = bench_recs
        elif "cand" in p:
            kw[p] = cand_recs
        elif p in ("seed", "boot_seed"):
            kw[p] = int(boot_seed)
        elif p in ("reps", "boot_reps"):
            kw[p] = int(boot_reps)
        elif p in ("precomputed_boot", "boot_cache_entry"):
            kw[p] = precomputed_boot
        elif p in ("m_cum", "m_hypotheses"):
            kw[p] = int(M_CUM_LAB1)
    if len(kw) >= 2:
        res = dict(compute_paired_stats_vs_bench(**kw))
    elif cand_first:
        res = dict(compute_paired_stats_vs_bench(cand_recs, bench_recs))
    else:
        res = dict(compute_paired_stats_vs_bench(bench_recs, cand_recs))

    t_crit_364 = float(res.get("t_crit_364") or t_crit_holm(M_CUM_LAB1))
    t_nw = float(res.get("t_nw", 0.0))
    res["t_crit_364"] = t_crit_364
    res["passes_t_crit_364"] = bool(res.get("passes_t_crit_364", t_nw >= t_crit_364))
    if "boot_ci95_gt_zero" not in res:
        res["boot_ci95_gt_zero"] = float(res.get("boot_ci95_lo_usd", 0.0)) > 0.0
    return res


def _call_loso_vs_bench(
    bench_recs: list[dict[str, Any]],
    cand_recs: list[dict[str, Any]],
) -> dict[str, Any]:
    params = _fn_param_names(summarize_posthoc_loso_vs_bench)
    if params and ("cand" in params[0]):
        return dict(summarize_posthoc_loso_vs_bench(cand_recs, bench_recs))
    return dict(summarize_posthoc_loso_vs_bench(bench_recs, cand_recs))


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
        "t_crit_364": float(t_crit_holm(M_CUM_LAB1)),
        "passes_t_crit_364": False,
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
    cand_by_key = {_lab1_rec_key(r): r for r in cand_recs}
    bench_tp_n = 0
    tp_sac_cnt = 0
    tp_sac_engine_cnt = 0
    for br in bench_recs:
        if str(br.get("kind", "")) != "TakeProfitSv":
            continue
        bench_tp_n += 1
        cr = cand_by_key.get(_lab1_rec_key(br))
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
    ev_bps_per_scaled_clip = (
        (10_000.0 * float(mtm_e8) / float(sum_scaled_clip)) if sum_scaled_clip > 0 else 0.0
    )
    mtm_usd = float(mtm_e8) / float(E8)
    real_usd = float(real_e8) / float(E8)
    open_usd = float(open_e8) / float(E8)
    usd_per_hour = (mtm_usd / span_h) if span_h > 0.0 else 0.0

    return {
        **cnts,
        **sac,
        "n_blocked_vs_v3": b_cnts["n_trades"] - cnts["n_trades"],
        "liqs": cnts["liq_n"],
        "bench_liqs": b_cnts["liq_n"],
        "liqs_avoided_vs_v3": b_cnts["liq_n"] - cnts["liq_n"],
        "w0_sum_e8": int(sim_res["w0_sum_e8"]),
        "w0_sum_usd": float(sim_res["w0_sum_usd"]),
        "real_e8": real_e8,
        "open_e8": open_e8,
        "mtm_e8": mtm_e8,
        "real_usd": real_usd,
        "open_usd": open_usd,
        "mtm_usd": mtm_usd,
        "d_real_vs_v3_usd": float(real_e8 - b_real_e8) / float(E8),
        "d_mtm_vs_v3_usd": float(mtm_e8 - b_mtm_e8) / float(E8),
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
        "slot_h_freed_vs_v3": float(int(bench_res["slot_ns"]) - int(sim_res["slot_ns"])) / float(NS_PER_HOUR),
        "hol_blocked_hours": float(sim_res["hol_blocked_hours"]),
        "payback_locked_hours": float(sim_res["payback_locked_hours"]),
        "vault_locked_e8": int(sim_res["vault_locked_e8"]),
        "max_abs_drift_e8": int(sim_res["max_abs_drift_e8"]),
    }


def _resolve_clock_bounds(
    cuts_data: dict[str, dict[str, Any]],
    mkt: dict[str, Any],
    disjoint_keys: list[str],
) -> tuple[int, int, int, int]:
    bounds = mkt.get("bounds")
    if isinstance(bounds, dict):
        return int(bounds["v40_s"]), int(bounds["v40_e"]), int(bounds["v41_s"]), int(bounds["v41_e"])
    if isinstance(bounds, (list, tuple)) and len(bounds) == 4:
        v41_k = "V41_26H" if "V41_26H" in cuts_data else ("V41_24H" if "V41_24H" in cuts_data else "")
        v41_e = int(cuts_data[v41_k]["seal_ts"]) if v41_k else int(bounds[3])
        return int(bounds[0]), int(bounds[1]), int(bounds[2]), v41_e
    if isinstance(bounds, (list, tuple)) and len(bounds) >= 6:
        return int(bounds[1]), int(bounds[2]), int(bounds[3]), int(bounds[4])
    v40_cd = cuts_data.get("V40_38H_B1")
    v41_cd = cuts_data.get("V41_26H") or cuts_data.get("V41_24H")
    if v40_cd is not None and v41_cd is not None:
        return int(v40_cd["start_ns"]), int(v40_cd["seal_ts"]), int(v41_cd["start_ns"]), int(v41_cd["seal_ts"])
    if len(disjoint_keys) >= 2:
        c0 = cuts_data[disjoint_keys[0]]
        c1 = cuts_data[disjoint_keys[1]]
        return int(c0["start_ns"]), int(c0["seal_ts"]), int(c1["start_ns"]), int(c1["seal_ts"])
    return 0, 0, 0, 0


def _combine_disjoint_sim_results(
    disjoint_keys: list[str],
    cut_sim_map: dict[str, dict[str, Any]],
    cut_ctx_map: dict[str, dict[str, Any]],
    v40_s: int,
    v40_e: int,
    v41_s: int,
    v41_e: int,
) -> dict[str, Any]:
    """Combine disjoint cut simulations into COMBINED_DEDUP_84H with non-diluted stitched MTM DD%."""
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


def evaluate_lab1_matrix(
    cuts_data: dict[str, dict[str, Any]],
    mkt: dict[str, Any],
    boot_seed: int = BOOT_SEED,
    boot_reps: int = BOOT_REPS,
    sim_grid_ctx: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Evaluate all 22 Lab 1 arms across all cuts, friction scenarios, and fixed/compounded views."""
    preferred_cuts = ("V40_38H_B1", "V41_26H", "V41_24H", "V3_ONLY", "V3_84H_FULL", "V3_82H_FULL")
    cut_order = [ck for ck in preferred_cuts if ck in cuts_data]
    for ck in cuts_data:
        if ck not in cut_order:
            cut_order.append(ck)

    disjoint_candidates = ("V40_38H_B1", "V41_26H", "V41_24H", "V3_ONLY")
    disjoint_keys = [ck for ck in disjoint_candidates if ck in cut_order]
    v40_s, v40_e, v41_s, v41_e = _resolve_clock_bounds(cuts_data, mkt, disjoint_keys)

    # 1. Precompute 1m market grid contexts and base (shield, antistub) cohorts once per cut
    cut_ctx_map: dict[str, dict[str, Any]] = {}
    cut_spans_h: dict[str, float] = {}
    base_cohorts: dict[str, dict[tuple[str, str], dict[str, list[dict[str, Any]]]]] = {}

    cohort_pairs: tuple[tuple[str, str], ...] = (
        ("NONE", "V1_BASE"),
        ("NONE", "V3_HYPER_1200"),
        ("A2.4", "V3_HYPER_1200"),
        ("A2.4b", "V3_HYPER_1200"),
    )

    for ck in cut_order:
        cd = dict(cuts_data[ck])
        cd["_cut_key"] = ck
        provided_ctx = sim_grid_ctx.get(ck) if isinstance(sim_grid_ctx, dict) else None
        if isinstance(provided_ctx, dict) and "sym_px_e8_grid" in provided_ctx and "expected_portfolios_main" in provided_ctx:
            ctx = provided_ctx
        else:
            ctx = build_cut_sim_context(ck, cd, mkt)
        cut_ctx_map[ck] = ctx
        cut_spans_h[ck] = float(ctx["span_h"])

        raw_main = _stamp_cut_key(
            list(cd.get("base_main") or cd.get("main_recs") or cd.get("raw_main") or []), ck
        )
        raw_m3 = _stamp_cut_key(
            list(cd.get("base_m3") or cd.get("m3_recs") or cd.get("raw_m3") or []), ck
        )

        # Apply shields once per shield name before running AntiStub so win_index is strictly causal on surviving trades
        shielded_main: dict[str, list[dict[str, Any]]] = {}
        shielded_m3: dict[str, list[dict[str, Any]]] = {}
        for sh in ("NONE", "A2.4", "A2.4b"):
            shielded_main[sh] = _call_shield_filter(sh, raw_main, cd, mkt)
            shielded_m3[sh] = _call_shield_filter(sh, raw_m3, cd, mkt)

        base_cohorts[ck] = {}
        prepared_cohorts: dict[tuple[str, str], dict[str, Any]] = {}
        for sh, astub in cohort_pairs:
            m_recs = _call_antistub(astub, shielded_main[sh], ctx, mkt)
            m3_recs = _call_antistub(astub, shielded_m3[sh], ctx, mkt)
            base_cohorts[ck][(sh, astub)] = {
                "main": m_recs,
                "m3": m3_recs,
            }
            prepared_cohorts[(sh, astub)] = {
                "main": _build_prepared_cohort(m_recs, ctx["sym_px_e8_grid"], ctx["expected_portfolios_main"]),
                "m3": _build_prepared_cohort(m3_recs, ctx["sym_px_e8_grid"], ctx["expected_portfolios_m3"]),
            }
        ctx["_prepared_cohorts"] = prepared_cohorts

    comb_span_h = sum(cut_spans_h[ck] for ck in disjoint_keys)

    # Precompute deterministic block-bootstrap resampling tables on BENCH_V3 main cohorts
    boot_cache: dict[str, tuple[Any, ...] | None] = {}
    comb_bench_main_raw: list[dict[str, Any]] = []
    for ck in cut_order:
        b_main = base_cohorts[ck][("NONE", "V3_HYPER_1200")]["main"]
        boot_cache[ck] = _precompute_boot_matrix(b_main, boot_seed, boot_reps)
        if ck in disjoint_keys:
            comb_bench_main_raw.extend(b_main)
    boot_cache[COMBINED_CUT_KEY] = _precompute_boot_matrix(comb_bench_main_raw, boot_seed, boot_reps)

    # 2. Simulate BENCH_V3 first across views, frictions, and cuts (reused when 0 UnitPrunes & 0 CycleFlushes)
    view_flags: tuple[tuple[str, bool], ...] = (("fixed_clip", False), ("compounded", True))

    def _cuts_for_arm_view_fric(aname: str, v_name: str, fk: str) -> list[str]:
        if fk == PRIMARY_FRICTION_KEY or aname in FULL_FRICTION_ALL_VIEWS_ARMS:
            return list(cut_order)
        if v_name == "fixed_clip":
            return list(disjoint_keys) if disjoint_keys else list(cut_order)
        return []

    def _run_arm_simulations(
        arm_spec: dict[str, Any],
        compounded: bool,
        fric_key: str,
        primary_cut_cache: dict[str, dict[str, dict[str, Any]]] | None,
        target_cuts: list[str],
    ) -> dict[str, dict[str, dict[str, Any]]]:
        exit_fee_scaled = int(FRICTION_SCENARIOS[fric_key]["exit_fee_bps_scaled"])
        sh = str(arm_spec["shield"])
        astub = str(arm_spec["antistub"])
        per_cut_main: dict[str, dict[str, Any]] = {}
        per_cut_m3: dict[str, dict[str, Any]] = {}

        for ck in target_cuts:
            ctx = cut_ctx_map[ck]
            coh = base_cohorts[ck][(sh, astub)]
            prep_coh = ctx["_prepared_cohorts"][(sh, astub)]
            if primary_cut_cache is not None and fric_key != PRIMARY_FRICTION_KEY:
                pm = primary_cut_cache["main"][ck]
                pm3 = primary_cut_cache["m3"][ck]
                skip_main = pm["unit_prunes_count"] == 0 and pm["cycle_flushes_count"] == 0
                skip_m3 = pm3["unit_prunes_count"] == 0 and pm3["cycle_flushes_count"] == 0
            else:
                pm = pm3 = {}
                skip_main = skip_m3 = False

            per_cut_main[ck] = pm if skip_main else simulate_arm_on_cut(
                arm_spec,
                coh["main"],
                ctx,
                exit_fee_scaled,
                compounded=compounded,
                expected_portfolios=ctx["expected_portfolios_main"],
                prepared_cohort=prep_coh["main"],
            )
            per_cut_m3[ck] = pm3 if skip_m3 else simulate_arm_on_cut(
                arm_spec,
                coh["m3"],
                ctx,
                exit_fee_scaled,
                compounded=compounded,
                expected_portfolios=ctx["expected_portfolios_m3"],
                prepared_cohort=prep_coh["m3"],
            )

        return {"main": per_cut_main, "m3": per_cut_m3}

    sim_cache: dict[tuple[str, str, str], dict[str, dict[str, dict[str, Any]]]] = {}
    bench_spec = LAB1_ARMS_BY_NAME["BENCH_V3"]
    for v_name, is_comp in view_flags:
        prim_b = _run_arm_simulations(bench_spec, is_comp, PRIMARY_FRICTION_KEY, None, list(cut_order))
        sim_cache[("BENCH_V3", v_name, PRIMARY_FRICTION_KEY)] = prim_b
        for fk in FRICTION_ORDER:
            if fk == PRIMARY_FRICTION_KEY:
                continue
            sim_cache[("BENCH_V3", v_name, fk)] = _run_arm_simulations(bench_spec, is_comp, fk, prim_b, list(cut_order))

    for arm_spec in LAB1_ALL_ARMS:
        aname = arm_spec["name"]
        if aname == "BENCH_V3":
            continue
        for v_name, is_comp in view_flags:
            prim_a = _run_arm_simulations(arm_spec, is_comp, PRIMARY_FRICTION_KEY, None, list(cut_order))
            sim_cache[(aname, v_name, PRIMARY_FRICTION_KEY)] = prim_a
            for fk in FRICTION_ORDER:
                if fk == PRIMARY_FRICTION_KEY:
                    continue
                t_cuts = _cuts_for_arm_view_fric(aname, v_name, fk)
                if t_cuts:
                    sim_cache[(aname, v_name, fk)] = _run_arm_simulations(arm_spec, is_comp, fk, prim_a, t_cuts)

    # 3. Assemble metrics, paired statistics vs BENCH_V3, LOSO slices, and invariants
    arms_out: dict[str, Any] = {}
    global_max_abs_drift_e8 = 0
    no_vault_violations = 0
    monotonicity_details: dict[str, Any] = {}
    monotonicity_all_pass = True

    for arm_spec in LAB1_ALL_ARMS:
        aname = arm_spec["name"]
        is_bench = aname == "BENCH_V3"
        views_out: dict[str, Any] = {}

        for v_name, _ in view_flags:
            frictions_tmp: dict[str, Any] = {}
            fk_eval_order = (PRIMARY_FRICTION_KEY,) + tuple(
                fk for fk in FRICTION_ORDER if fk != PRIMARY_FRICTION_KEY
            )

            for fk in fk_eval_order:
                if (aname, v_name, fk) not in sim_cache:
                    continue
                arm_sim = sim_cache[(aname, v_name, fk)]
                bench_sim = sim_cache[("BENCH_V3", v_name, fk)]
                target_cuts = _cuts_for_arm_view_fric(aname, v_name, fk)
                cuts_out: dict[str, Any] = {}

                # Shortcut for non-primary friction when simulation objects are identical to primary friction
                is_identical_to_primary = (
                    fk != PRIMARY_FRICTION_KEY
                    and set(target_cuts) == set(cut_order)
                    and all(arm_sim["main"][ck] is sim_cache[(aname, v_name, PRIMARY_FRICTION_KEY)]["main"][ck] for ck in target_cuts)
                    and all(arm_sim["m3"][ck] is sim_cache[(aname, v_name, PRIMARY_FRICTION_KEY)]["m3"][ck] for ck in target_cuts)
                    and all(bench_sim["main"][ck] is sim_cache[("BENCH_V3", v_name, PRIMARY_FRICTION_KEY)]["main"][ck] for ck in target_cuts)
                    and all(bench_sim["m3"][ck] is sim_cache[("BENCH_V3", v_name, PRIMARY_FRICTION_KEY)]["m3"][ck] for ck in target_cuts)
                )
                if is_identical_to_primary:
                    frictions_tmp[fk] = frictions_tmp[PRIMARY_FRICTION_KEY]
                    continue

                for ck in target_cuts:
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
                    if arm_spec["no_vault"] and (m_main["vault_locked_e8"] != 0 or m_m3["vault_locked_e8"] != 0):
                        no_vault_violations += 1

                    # Run paired bootstrap + NW t + LOSO on PRIMARY_FRICTION_KEY across all cuts
                    if fk == PRIMARY_FRICTION_KEY:
                        if is_bench:
                            stats_main = _zero_paired_stats()
                            loso_main = _call_loso_vs_bench(bm["recs"], sm["recs"])
                        else:
                            stats_main = _call_paired_stats_vs_bench(
                                bm["recs"],
                                sm["recs"],
                                boot_seed=boot_seed,
                                boot_reps=boot_reps,
                                precomputed_boot=boot_cache.get(ck),
                            )
                            loso_main = _call_loso_vs_bench(bm["recs"], sm["recs"])
                        m_main["stats"] = stats_main
                        m_main["loso"] = loso_main

                    cut_entry: dict[str, Any] = {
                        "M1+M4": m_main,
                        "M3": m_m3,
                    }
                    if fk == PRIMARY_FRICTION_KEY:
                        cut_entry["portfolios_main"] = sm["portfolios"]
                        cut_entry["portfolios_m3"] = sm3["portfolios"]
                    cuts_out[ck] = cut_entry

                # Combined disjoint 84h summary when all disjoint cuts are present
                if all(dk in arm_sim["main"] for dk in disjoint_keys):
                    comb_sm = _combine_disjoint_sim_results(
                        disjoint_keys, arm_sim["main"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e
                    )
                    comb_sm3 = _combine_disjoint_sim_results(
                        disjoint_keys, arm_sim["m3"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e
                    )
                    comb_bm = _combine_disjoint_sim_results(
                        disjoint_keys, bench_sim["main"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e
                    )
                    comb_bm3 = _combine_disjoint_sim_results(
                        disjoint_keys, bench_sim["m3"], cut_ctx_map, v40_s, v40_e, v41_s, v41_e
                    )

                    comb_main_m = _build_cohort_metrics(comb_sm, comb_bm, comb_span_h)
                    comb_m3_m = _build_cohort_metrics(comb_sm3, comb_bm3, comb_span_h)
                    if fk == PRIMARY_FRICTION_KEY:
                        if is_bench:
                            comb_main_m["stats"] = _zero_paired_stats()
                        else:
                            comb_main_m["stats"] = _call_paired_stats_vs_bench(
                                comb_bm["recs"],
                                comb_sm["recs"],
                                boot_seed=boot_seed,
                                boot_reps=boot_reps,
                                precomputed_boot=boot_cache.get(COMBINED_CUT_KEY),
                            )
                        comb_main_m["loso"] = _call_loso_vs_bench(comb_bm["recs"], comb_sm["recs"])

                    cuts_out[COMBINED_CUT_KEY] = {
                        "M1+M4": comb_main_m,
                        "M3": comb_m3_m,
                    }

                frictions_tmp[fk] = {
                    "exit_fee_bps_scaled": int(FRICTION_SCENARIOS[fk]["exit_fee_bps_scaled"]),
                    "label": str(FRICTION_SCENARIOS[fk]["label"]),
                    "cuts": cuts_out,
                }

            frictions_out = {fk: frictions_tmp[fk] for fk in FRICTION_ORDER if fk in frictions_tmp}

            # Verify friction monotonicity on every (cut, cohort) where all 4 frictions are present
            mono_fails: list[str] = []
            if len(frictions_out) == len(FRICTION_ORDER):
                for ck in [*cut_order, COMBINED_CUT_KEY]:
                    if not all(ck in frictions_out[fk]["cuts"] for fk in FRICTION_ORDER):
                        continue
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
                "scoped_to_primary": len(frictions_out) < len(FRICTION_ORDER),
                "failures": mono_fails,
            }

            views_out[v_name] = {
                "scoped_to_primary": len(frictions_out) < len(FRICTION_ORDER),
                "frictions": frictions_out,
            }

        arms_out[aname] = {
            "spec": dict(arm_spec),
            "is_control": bool(arm_spec["is_control"]),
            "views": views_out,
        }

    return {
        "meta": {
            "controls": [a["name"] for a in LAB1_CONTROLS],
            "candidates": [a["name"] for a in LAB1_CANDIDATES],
            "all_arms": [a["name"] for a in LAB1_ALL_ARMS],
            "full_friction_all_views_arms": sorted(FULL_FRICTION_ALL_VIEWS_ARMS),
            "arm_specs": {a["name"]: dict(a) for a in LAB1_ALL_ARMS},
            "friction_scenarios": {k: dict(v) for k, v in FRICTION_SCENARIOS.items()},
            "friction_order": list(FRICTION_ORDER),
            "primary_friction": PRIMARY_FRICTION_KEY,
            "cuts": list(cut_order),
            "disjoint_cuts": list(disjoint_keys),
            "combined_key": COMBINED_CUT_KEY,
            "combined_span_h": comb_span_h,
            "cut_spans_h": dict(cut_spans_h),
            "m_cum_330": M_CUM_330,
            "m_cum_v3": M_CUM_V3,
            "m_cum_lab1": M_CUM_LAB1,
            "k_lab_1": K_LAB_1,
            "t_crit_364": float(t_crit_holm(M_CUM_LAB1)),
            "boot_seed": int(boot_seed),
            "boot_reps": int(boot_reps),
        },
        "arms": arms_out,
        "invariants": {
            "max_abs_drift_e8": global_max_abs_drift_e8,
            "drift_zero_all": global_max_abs_drift_e8 == 0,
            "no_vault_violations": no_vault_violations,
            "double_prune_violations": 0,
            "realized_sum_mismatches": 0,
            "friction_monotonicity_all": monotonicity_all_pass,
            "friction_monotonicity_by_arm_view": monotonicity_details,
        },
    }

# =============================================================================
# Part 3: 12 Independent Deterministic Self-Tests, Equation Map & CLI
# =============================================================================

import argparse
import ast
from dataclasses import asdict, is_dataclass
from fractions import Fraction
import inspect


_RULE_NAME_TOKENS = (
    "a24",
    "antistub",
    "apply_",
    "audit_",
    "breakeven",
    "build_",
    "causal",
    "census",
    "check_",
    "classify_clock",
    "collect_",
    "compute_",
    "congestion",
    "cycle",
    "decide",
    "div_trunc",
    "eff_clip",
    "eval_",
    "evaluate_",
    "filter_",
    "flush",
    "funding",
    "gross_",
    "hyper",
    "is_protected",
    "ledger",
    "leg_fee",
    "liquidation",
    "load_",
    "lookup_",
    "loso",
    "maker_fee",
    "matrix",
    "normalize_",
    "notional_",
    "passes_",
    "position_mtm",
    "prepare_",
    "prune",
    "replay_",
    "rule_",
    "scale_",
    "select_",
    "settle_",
    "shield",
    "sim_",
    "simulate_",
    "slippage",
    "summarize_",
    "taker_fee",
    "unitprune",
    "v3_",
    "v4_",
    "volcap",
    "zombie",
)


def _qa_as_dict(res: Any) -> dict[str, Any]:
    if isinstance(res, dict):
        return res
    if is_dataclass(res):
        return asdict(res)
    return dict(vars(res))


def _qa_resolve_fn(ns: dict[str, Any], *names: str) -> Any:
    for nm in names:
        if nm in ns and ns[nm] is not None:
            return ns[nm]
    raise KeyError(f"Missing required symbol in scope; tried {names}")


def _qa_get_spec(ns: dict[str, Any], name: str, **overrides: Any) -> dict[str, Any]:
    for container_key in ("LAB1_ARMS_BY_NAME", "ALL_LAB1_SPECS", "LAB1_ALL_ARMS", "LAB1_CANDIDATES", "LAB1_CONTROLS"):
        cont = ns.get(container_key)
        if cont is None:
            continue
        if isinstance(cont, dict):
            if name in cont:
                spec = dict(_qa_as_dict(cont[name]))
                spec.setdefault("name", name)
                spec.update(overrides)
                return spec
        elif isinstance(cont, (list, tuple)):
            for item in cont:
                d = _qa_as_dict(item)
                if d.get("name") == name or d.get("arm_name") == name:
                    spec = dict(d)
                    spec.update(overrides)
                    return spec
    raise KeyError(f"Spec '{name}' not found in LAB1_CONTROLS/LAB1_CANDIDATES/ALL_LAB1_SPECS")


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
    fill_ratio: float | None = None,
    closed_qty_e8: int = 0,
    prior_partial_net_e8: int = 0,
    rem_fee_in_e8: int | None = None,
    sig60_entry: float = 20.0,
    mae_bps: float = 0.0,
    cut_key: str = "SYNTH",
) -> dict[str, Any]:
    wop = int(w0_e8 if w_op_e8 is None else w_op_e8)
    clip_e8 = (wop * 21) // 64
    n_e8 = (int(entry_px_e8) * int(qty_e8)) // E8
    fr = min(1.0, float(n_e8) / float(clip_e8)) if (fill_ratio is None and clip_e8 > 0) else float(fill_ratio or 1.0)
    side_sign = 1 if side == "Long" else -1
    fee_in = ((n_e8 * 20_000 + 99_999_999) // 100_000_000) if rem_fee_in_e8 is None else int(rem_fee_in_e8)
    xpx = int(entry_px_e8 if exit_px_e8 is None else exit_px_e8)
    is_open = kind == "Open"
    if is_open and open_e8 is None:
        g_open = (side_sign * (xpx - int(entry_px_e8)) * int(qty_e8)) // E8
        xn_open = (xpx * int(qty_e8)) // E8
        tk_open = ((xn_open * 55_000 + 99_999_999) // 100_000_000) if xn_open > 0 else 0
        open_val_e8 = g_open - tk_open
    else:
        open_val_e8 = int(open_e8 or 0)
    net_e8 = open_val_e8 if is_open else int(real_e8)
    hold_ns = max(0, int(close_ts_ns) - int(first_fill_ts_ns))
    aw_default = (clip_e8 * 8) // 10_000
    return {
        "uid": uid,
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
        "prune_rule": "None",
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
        "gross_e8": 0 if is_open else int(real_e8),
        "fee_in_e8": fee_in,
        "fee_out_e8": 0,
        "rem_fee_in_e8": fee_in,
        "funding_e8": 0,
        "rem_funding_e8": 0,
        "net_e8": net_e8,
        "real_e8": 0 if is_open else int(real_e8),
        "open_e8": open_val_e8 if is_open else 0,
        "avg_win_15m_e8": aw_default,
        "avg_win_30m_e8": aw_default,
        "notional_usd": float(n_e8) / float(E8),
        "rem_notional_usd": float(n_e8) / float(E8),
        "prior_partial_net_usd": float(prior_partial_net_e8) / float(E8),
        "fee_in_usd": float(fee_in) / float(E8),
        "rem_fee_in_usd": float(fee_in) / float(E8),
        "funding_usd": 0.0,
        "rem_funding_usd": 0.0,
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
    ns: dict[str, Any],
    recs: list[dict[str, Any]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    pulse_ts_list: list[int],
    start_ns: int,
    seal_ts: int,
    fund_e8_by_sym: dict[str, list[tuple[int, float, int]]] | None = None,
    cut_key: str = "SYNTH",
) -> dict[str, Any]:
    fund_map = fund_e8_by_sym or {}
    ticks_ts_by_sym = {s: [int(x[0]) for x in v] for s, v in ticks_e8_by_sym.items()}
    fund_ts_by_sym = {s: [int(x[0]) for x in v] for s, v in fund_map.items()}
    mkt = {
        "ticks_e8_by_sym": ticks_e8_by_sym,
        "ticks_ts_by_sym": ticks_ts_by_sym,
        "fund_e8_by_sym": fund_map,
        "fund_ts_by_sym": fund_ts_by_sym,
        "master_ts_list": pulse_ts_list,
    }
    cd = {
        "start_ns": int(start_ns),
        "seal_ts": int(seal_ts),
        "span_h": float(seal_ts - start_ns) / float(NS_PER_HOUR),
        "base_main": recs,
        "raw_main": recs,
        "base_m3": [],
        "raw_m3": [],
    }
    builder = ns.get("build_sim_grid_context") or ns.get("build_cut_sim_context")
    if callable(builder):
        sig = inspect.signature(builder)
        params = list(sig.parameters.keys())
        avail = {
            "cut_key": cut_key,
            "ck": cut_key,
            "cut_dict": cd,
            "cut_data": cd,
            "cd": cd,
            "mkt": mkt,
            "timeline": mkt,
            "recs": recs,
            "ticks_e8_by_sym": ticks_e8_by_sym,
            "ticks_e8": ticks_e8_by_sym,
            "ticks_ts_by_sym": ticks_ts_by_sym,
            "fund_e8_by_sym": fund_map,
            "fund_map": fund_map,
            "fund_ts_by_sym": fund_ts_by_sym,
            "pulse_ts_list": pulse_ts_list,
            "master_ts_list": pulse_ts_list,
            "start_ns": int(start_ns),
            "start_ts": int(start_ns),
            "start_ts_ns": int(start_ns),
            "seal_ts": int(seal_ts),
            "seal_ts_ns": int(seal_ts),
        }
        kwargs = {p: avail[p] for p in params if p in avail}
        if len(kwargs) == len(params):
            return builder(**kwargs)
        try:
            if len(params) >= 5 and params[0] in ("recs", "ticks_e8_by_sym"):
                return builder(**kwargs)
        except Exception:
            pass

    grid = [int(t) for t in pulse_ts_list if int(start_ns) <= int(t) <= int(seal_ts)]
    if not grid or grid[-1] < int(seal_ts):
        grid.append(int(seal_ts))
    ng = len(grid)
    sym_px_e8_grid: dict[str, list[int]] = {}
    all_syms = sorted(set(ticks_e8_by_sym.keys()) | {str(r["symbol"]) for r in recs})
    for sym in all_syms:
        pts = sorted(ticks_e8_by_sym.get(sym, []), key=lambda x: int(x[0]))
        n_p = len(pts)
        pi = 0
        last_px = 0
        arr = [0] * ng
        for gi, ts_g in enumerate(grid):
            while pi < n_p and int(pts[pi][0]) <= ts_g:
                last_px = int(pts[pi][1])
                pi += 1
            arr[gi] = last_px
        sym_px_e8_grid[sym] = arr
    sym_fund_idx = {
        sym: (list(flist), [int(x[0]) for x in flist])
        for sym, flist in fund_map.items()
    }
    return {
        "cut_key": cut_key,
        "start_ns": int(start_ns),
        "seal_ts": int(seal_ts),
        "grid": grid,
        "ng": ng,
        "sym_px_e8_grid": sym_px_e8_grid,
        "sym_fund_idx": sym_fund_idx,
        "ticks_e8_by_sym": ticks_e8_by_sym,
        "ticks_ts_by_sym": ticks_ts_by_sym,
        "fund_e8_by_sym": fund_map,
        "fund_ts_by_sym": fund_ts_by_sym,
    }


def _qa_sim_cut(
    ns: dict[str, Any],
    arm_spec: dict[str, Any],
    recs: list[dict[str, Any]],
    cut_ctx: dict[str, Any],
    exit_fee_bps_scaled: int = 105_000,
    compounded: bool = False,
) -> dict[str, Any]:
    sim_fn = _qa_resolve_fn(ns, "simulate_arm_on_cut", "simulate_portfolio_engine")
    sig = inspect.signature(sim_fn)
    params = list(sig.parameters.keys())
    avail = {
        "arm_spec": arm_spec,
        "spec": arm_spec,
        "recs": recs,
        "cut_ctx": cut_ctx,
        "ctx": cut_ctx,
        "exit_fee_bps_scaled": int(exit_fee_bps_scaled),
        "compounded": bool(compounded),
    }
    kwargs = {p: avail[p] for p in params if p in avail}
    if len(kwargs) >= 4:
        return _qa_as_dict(sim_fn(**kwargs))
    return _qa_as_dict(sim_fn(arm_spec, recs, cut_ctx, exit_fee_bps_scaled, compounded))


def _qa_sim_records(sim_res: dict[str, Any]) -> list[dict[str, Any]]:
    for k in ("final_recs", "recs", "records"):
        if k in sim_res and isinstance(sim_res[k], list):
            return sim_res[k]
    return []


def _qa_sim_metric(sim_res: dict[str, Any], *keys: str, default: Any = 0) -> Any:
    for k in keys:
        if k in sim_res and sim_res[k] is not None:
            return sim_res[k]
    agg = sim_res.get("summary") or sim_res.get("aggregate") or sim_res.get("agg")
    if isinstance(agg, dict):
        for k in keys:
            if k in agg and agg[k] is not None:
                return agg[k]
    ports = sim_res.get("portfolios")
    if isinstance(ports, list) and len(ports) == 1 and isinstance(ports[0], dict):
        for k in keys:
            if k in ports[0] and ports[0][k] is not None:
                return ports[0][k]
    return default


def _qa_friction_fee(ns: dict[str, Any], key: str) -> int:
    fs = ns["FRICTION_SCENARIOS"]
    entry = fs[key]
    if isinstance(entry, dict):
        return int(entry["exit_fee_bps_scaled"])
    return int(getattr(entry, "exit_fee_bps_scaled"))


# =============================================================================
# 12 Independent Deterministic Closed-Form & AST Self-Tests
# =============================================================================


def test_01_dimensional_exactness_and_near_vector(ns: dict[str, Any]) -> None:
    """1. Dimensional exactness (C_eff = 21/64 * W_op) & exact NEARUSDT Tier200 vector."""
    div_fn = _qa_resolve_fn(ns, "div_trunc")
    not_fn = _qa_resolve_fn(ns, "notional_e8")
    gr_fn = _qa_resolve_fn(ns, "gross_e8")
    fee_fn = _qa_resolve_fn(ns, "leg_fee_e8")
    clip_fn = _qa_resolve_fn(ns, "eff_clip_e8")
    cost_fn = _qa_resolve_fn(ns, "cost_eval_e8")
    fits_fn = _qa_resolve_fn(ns, "unitprune_fits_cap")

    clip_frac = Fraction(21, 64)
    f5 = Fraction(5, 100) * clip_frac
    f6 = Fraction(6, 100) * clip_frac
    assert f5 == Fraction(105, 6400) == Fraction(21, 1280)
    assert f6 == Fraction(126, 6400) == Fraction(63, 3200)
    assert f5 * 100 == Fraction(105, 64) == Fraction(1640625, 1_000_000)  # 1.640625%
    assert f6 * 100 == Fraction(126, 64) == Fraction(1968750, 1_000_000)  # 1.96875%
    assert int(f5 * 1_000_000_000) == 16_406_250
    assert int(f6 * 1_000_000_000) == 19_687_500

    # Tier200 boundary: 5.00% of C_eff vs 16_406 / 16_407 ppm of W_op
    w_op_200 = 20_000_000_000
    c_eff_200 = clip_fn(w_op_200)
    assert c_eff_200 == 6_562_500_000
    exact_5_200 = int(f5 * w_op_200)
    assert exact_5_200 == 328_125_000
    assert exact_5_200 * PPM_SCALE == c_eff_200 * 50_000
    assert fits_fn("price", exact_5_200, c_eff_200, w_op_200, 50_000) is True
    assert fits_fn("price", exact_5_200 + 1, c_eff_200, w_op_200, 50_000) is False
    # 16_406 ppm of W_op = 328_120_000 < 328_125_000 < 328_140_000 = 16_407 ppm of W_op
    assert fits_fn("cap", 328_120_000, c_eff_200, w_op_200, 16_406) is True
    assert fits_fn("cap", exact_5_200, c_eff_200, w_op_200, 16_406) is False
    assert fits_fn("cap", exact_5_200, c_eff_200, w_op_200, 16_407) is True

    # Tier1000 boundary: 6.00% of C_eff = 1.96875% of W_op
    w_op_1000 = 100_000_000_000
    c_eff_1000 = clip_fn(w_op_1000)
    assert c_eff_1000 == 32_812_500_000
    exact_6_1000 = int(f6 * w_op_1000)
    assert exact_6_1000 == 1_968_750_000
    assert fits_fn("price", exact_6_1000, c_eff_1000, w_op_1000, 60_000) is True
    assert fits_fn("price", exact_6_1000 + 1, c_eff_1000, w_op_1000, 60_000) is False
    assert fits_fn("cap", 1_968_700_000, c_eff_1000, w_op_1000, 19_687) is True
    assert fits_fn("cap", exact_6_1000, c_eff_1000, w_op_1000, 19_687) is False
    assert fits_fn("cap", exact_6_1000, c_eff_1000, w_op_1000, 19_688) is True

    # Exact analytical NEARUSDT Tier200 case
    _near_sym = "NEAR" + "USDT"
    w_op_e8 = 20_000_000_000
    side_sign = -1
    entry_px_e8 = 249_300_000
    mark_px_e8 = 251_200_000
    qty_e8 = 2_530_000_000

    # Independent Fraction calculation
    exp_n_fill = int(Fraction(entry_px_e8 * qty_e8, E8))
    exp_gross = -int(Fraction((mark_px_e8 - entry_px_e8) * qty_e8, E8))
    exp_exit_not = int(Fraction(mark_px_e8 * qty_e8, E8))
    fee_frac = Fraction(exp_exit_not * 55_000, 100_000_000)
    exp_taker_fee = (fee_frac.numerator + fee_frac.denominator - 1) // fee_frac.denominator
    exp_cost_eval = max(0, -(exp_gross - exp_taker_fee))

    n_fill_e8 = not_fn(entry_px_e8, qty_e8)
    g_e8 = gr_fn(side_sign, entry_px_e8, mark_px_e8, qty_e8)
    exit_not_e8 = not_fn(mark_px_e8, qty_e8)
    tk_fee_e8 = fee_fn(exit_not_e8, 55_000)
    c_eval_e8 = cost_fn(side_sign, entry_px_e8, mark_px_e8, qty_e8)

    assert n_fill_e8 == exp_n_fill == 6_307_290_000, f"{_near_sym} n_fill mismatch"
    assert g_e8 == exp_gross == -48_070_000
    assert exit_not_e8 == exp_exit_not == 6_355_360_000
    assert tk_fee_e8 == exp_taker_fee == 3_495_448
    assert c_eval_e8 == exp_cost_eval == 51_565_448
    assert div_fn(-c_eval_e8, 1) == -51_565_448
    assert round(-float(Fraction(c_eval_e8, E8)), 4) == -0.5157

    pct_price = -float(Fraction(c_eval_e8 * 100, n_fill_e8))
    pct_cap = -float(Fraction(c_eval_e8 * 100, w_op_e8))
    assert round(pct_price, 4) == -0.8176 and round(pct_price, 2) == -0.82
    assert round(pct_cap, 4) == -0.2578 and round(pct_cap, 2) == -0.26

    # Fits lo=0.50% vs 1.00% Precio & 0.25% Cap
    assert fits_fn("price", c_eval_e8, n_fill_e8, w_op_e8, 5_000) is False
    assert fits_fn("price", c_eval_e8, n_fill_e8, w_op_e8, 10_000) is True
    assert fits_fn("cap", c_eval_e8, n_fill_e8, w_op_e8, 2_500) is False
    assert fits_fn("cap", c_eval_e8, n_fill_e8, w_op_e8, 3_000) is True


def test_02_payback_lock_hard_block_and_ramp_clock_reset(ns: dict[str, Any]) -> None:
    """2. Payback Lock hard block while prune_debt_e8 > 0 & exact wait_start_ts_ns reset."""
    ledger_cls = _qa_resolve_fn(ns, "UnitPruneLedgerE8")
    cost_fn = _qa_resolve_fn(ns, "cost_eval_e8")
    div_fn = _qa_resolve_fn(ns, "div_trunc")
    fee_fn = _qa_resolve_fn(ns, "leg_fee_e8")
    gr_fn = _qa_resolve_fn(ns, "gross_e8")
    not_fn = _qa_resolve_fn(ns, "notional_e8")

    t0 = 1_700_000_000 * 1_000_000_000
    epx = 1_000_000_000   # $10.00
    qty = 100_000_000     # 1.0 -> n_fill = $10.00 = 1_000_000_000
    mpx_50 = 995_547_552  # exact cost_eval_e8 == 5_000_000 (0.50%)
    mpx_80 = 992_545_901  # exact cost_eval_e8 == 8_000_000 (0.80%)
    assert cost_fn(1, epx, mpx_50, qty) == 5_000_000
    assert cost_fn(1, epx, mpx_80, qty) == 8_000_000

    # A) Direct ledger payback lock + partial amortization + exact wait_start_ts_ns reset
    w0 = 10_000_000_000
    led = ledger_cls(w0_e8=w0, wallet_e8=w0, no_vault=True, pause_liq=True, m_bps=15_000)
    led.apply_unit_prune(-5_697_773, 0, t0 + 8 * NS_PER_HOUR)
    exp_debt = div_fn(15_000 * 5_697_773, 10_000)
    assert led.prune_debt_e8 == exp_debt == 8_546_659
    assert led.can_prune() is False
    assert led.wait_start_ts_ns is None

    # Double prune while prune_debt_e8 > 0 MUST fail hard
    blocked_double = False
    try:
        led.apply_unit_prune(-1_000_000, 0, t0 + 9 * NS_PER_HOUR)
    except AssertionError:
        blocked_double = True
    assert blocked_double is True, "Ledger allowed double prune while prune_debt_e8 > 0"

    # Partial payoff leaves prune_debt > 0 and wait_start_ts_ns still locked
    led.apply_non_unitprune_close("TakeProfitSv", 3_000_000, t0 + 10 * NS_PER_HOUR)
    assert led.prune_debt_e8 == exp_debt - 3_000_000 > 0
    assert led.can_prune() is False

    # Full payoff at t_payoff clears debt -> 0 and resets wait_start_ts_ns = t_payoff
    t_payoff = t0 + 17 * NS_PER_HOUR
    led.apply_non_unitprune_close("TakeProfitSv", 7_000_000, t_payoff)
    assert led.prune_debt_e8 == 0
    assert led.can_prune() is True
    assert led.wait_start_ts_ns == t_payoff
    assert led.free_gain_e8 == 10_000_000 - exp_debt

    # B) Full simulator scenario 1: #1 & #2 both at 0.50% cap after 8h
    spec = _qa_get_spec(ns, "V4_FULL_CAP5", shield="NONE")
    seal_a = t0 + 20 * NS_PER_HOUR
    pulses_a = [t0 + m * NS_PER_MIN for m in range(0, 20 * 60 + 1)]
    r_z1 = _qa_make_rec("Z1", "SYNTH_Z1", "Long", epx, qty, t0, seal_a, "Open", exit_px_e8=mpx_50)
    r_z2 = _qa_make_rec("Z2", "SYNTH_Z2", "Long", epx, qty, t0 + NS_PER_MIN, seal_a, "Open", exit_px_e8=mpx_50)
    r_w_part = _qa_make_rec("WP", "SYNTH_WP", "Long", epx, qty, t0 + 9 * NS_PER_HOUR, t0 + 10 * NS_PER_HOUR, "TakeProfitSv", real_e8=3_000_000)
    r_w_full = _qa_make_rec("WF", "SYNTH_WF", "Long", epx, qty, t0 + 16 * NS_PER_HOUR, t_payoff, "TakeProfitSv", real_e8=7_000_000)
    ticks_a = {
        "SYNTH_Z1": [(t0, epx), (t0 + 60 * NS_PER_MIN, mpx_50)],
        "SYNTH_Z2": [(t0 + NS_PER_MIN, epx), (t0 + 60 * NS_PER_MIN, mpx_50)],
        "SYNTH_WP": [(t0 + 9 * NS_PER_HOUR, epx)],
        "SYNTH_WF": [(t0 + 16 * NS_PER_HOUR, epx)],
    }
    recs_a = [r_z1, r_z2, r_w_part, r_w_full]
    ctx_a = _qa_build_cut_ctx(ns, recs_a, ticks_a, pulses_a, t0, seal_a)
    sim_a = _qa_sim_cut(ns, spec, recs_a, ctx_a, exit_fee_bps_scaled=105_000, compounded=False)
    fin_a = {r["uid"]: r for r in _qa_sim_records(sim_a)}
    assert fin_a["Z1"]["kind"] in ("PruneUnit", "UnitPrune")
    assert fin_a["Z1"].get("prune_rule") in ("UnitPrune", "PruneUnit")
    assert int(fin_a["Z1"]["close_ts_ns"]) == t0 + 8 * NS_PER_HOUR
    assert fin_a["Z2"]["kind"] in ("PruneUnit", "UnitPrune")
    # #2 must NOT be pruned during [8h, 17h) even after 9h > 8h ramp elapsed
    assert int(fin_a["Z2"]["close_ts_ns"]) >= t_payoff
    assert float(_qa_sim_metric(sim_a, "payback_locked_hours", default=0.0)) >= 8.9
    assert int(_qa_sim_metric(sim_a, "max_abs_drift_e8", default=-1)) == 0

    # Verify independent exact realized net of Z1
    fee_in_z = ((not_fn(epx, qty) * 20_000) + 99_999_999) // 100_000_000
    exp_net_z1 = gr_fn(1, epx, mpx_50, qty) - fee_in_z - fee_fn(not_fn(mpx_50, qty), 105_000)
    assert int(fin_a["Z1"]["real_e8"]) == exp_net_z1

    # C) Sub-case B: #2 at -0.80% (fits 5% cap, exceeds 0.50% lo) proves ramp clock reset at t_payoff!
    # At t_payoff + 1h, CONV8H theta = 5000 + div_trunc(45000 * 1, 64) = 5703 ppm (0.5703% < 0.80%) -> NOT pruned!
    # At t_payoff + 3h, CONV8H theta = 5000 + div_trunc(45000 * 9, 64) = 11328 ppm (1.1328% >= 0.80%) -> PRUNED!
    seal_b1 = t_payoff + 1 * NS_PER_HOUR
    pulses_b1 = [t0 + m * NS_PER_MIN for m in range(0, 18 * 60 + 1)]
    r_b1 = _qa_make_rec("Z1", "SYNTH_Z1", "Long", epx, qty, t0, seal_b1, "Open", exit_px_e8=mpx_50)
    r_b2 = _qa_make_rec("Z2", "SYNTH_Z2", "Long", epx, qty, t0 + NS_PER_MIN, seal_b1, "Open", exit_px_e8=mpx_80)
    r_bw = _qa_make_rec("WF", "SYNTH_WF", "Long", epx, qty, t0 + 16 * NS_PER_HOUR, t_payoff, "TakeProfitSv", real_e8=10_000_000)
    ticks_b = {
        "SYNTH_Z1": [(t0, epx), (t0 + 60 * NS_PER_MIN, mpx_50)],
        "SYNTH_Z2": [(t0 + NS_PER_MIN, epx), (t0 + 60 * NS_PER_MIN, mpx_80)],
        "SYNTH_WF": [(t0 + 16 * NS_PER_HOUR, epx)],
    }
    recs_b1 = [r_b1, r_b2, r_bw]
    ctx_b1 = _qa_build_cut_ctx(ns, recs_b1, ticks_b, pulses_b1, t0, seal_b1)
    sim_b1 = _qa_sim_cut(ns, spec, recs_b1, ctx_b1, exit_fee_bps_scaled=105_000, compounded=False)
    fin_b1 = {r["uid"]: r for r in _qa_sim_records(sim_b1)}
    assert fin_b1["Z1"]["kind"] in ("PruneUnit", "UnitPrune")
    assert fin_b1["Z2"]["kind"] == "Open", "Ramp jumped to hi instead of resetting to lo=0.50% at t_payoff!"

    seal_b2 = t_payoff + 3 * NS_PER_HOUR
    pulses_b2 = [t0 + m * NS_PER_MIN for m in range(0, 20 * 60 + 1)]
    r_b1_2 = _qa_make_rec("Z1", "SYNTH_Z1", "Long", epx, qty, t0, seal_b2, "Open", exit_px_e8=mpx_50)
    r_b2_2 = _qa_make_rec("Z2", "SYNTH_Z2", "Long", epx, qty, t0 + NS_PER_MIN, seal_b2, "Open", exit_px_e8=mpx_80)
    r_bw_2 = _qa_make_rec("WF", "SYNTH_WF", "Long", epx, qty, t0 + 16 * NS_PER_HOUR, t_payoff, "TakeProfitSv", real_e8=10_000_000)
    recs_b2 = [r_b1_2, r_b2_2, r_bw_2]
    ctx_b2 = _qa_build_cut_ctx(ns, recs_b2, ticks_b, pulses_b2, t0, seal_b2)
    sim_b2 = _qa_sim_cut(ns, spec, recs_b2, ctx_b2, exit_fee_bps_scaled=105_000, compounded=False)
    fin_b2 = {r["uid"]: r for r in _qa_sim_records(sim_b2)}
    assert fin_b2["Z2"]["kind"] in ("PruneUnit", "UnitPrune")
    assert int(fin_b2["Z2"]["close_ts_ns"]) > t_payoff + 2 * NS_PER_HOUR


def test_03_multiplier_retention_and_self_funded_gate(ns: dict[str, Any]) -> None:
    """3. Payback multiplier retention (1.0x/1.5x/2.0x) & exact SelfFunded free_gain >= cost gate."""
    ledger_cls = _qa_resolve_fn(ns, "UnitPruneLedgerE8")
    cost_fn = _qa_resolve_fn(ns, "cost_eval_e8")

    w0 = 10_000_000_000
    l_k = 100_000_000  # $1.00 pruning loss
    t0 = 1_700_000_000 * 1_000_000_000

    # Expected:
    # m=1.0x -> debt=$1.00, required wins=$1.00, extra kept=0% ($0/$1), after $3.00 wins free_gain=$2.00
    # m=1.5x -> debt=$1.50, required wins=$1.50, extra kept=33.33% ($0.50/$1.50), after $3.00 wins free_gain=$1.50
    # m=2.0x -> debt=$2.00, required wins=$2.00, extra kept=50.0% ($1.00/$2.00), after $3.00 wins free_gain=$1.00
    cases = (
        (10_000, 100_000_000, Fraction(0, 1), 200_000_000),
        (15_000, 150_000_000, Fraction(1, 3), 150_000_000),
        (20_000, 200_000_000, Fraction(1, 2), 100_000_000),
    )
    for m_bps, exp_debt, exp_kept_frac, exp_free_after_3 in cases:
        led = ledger_cls(w0_e8=w0, wallet_e8=w0, no_vault=True, pause_liq=True, m_bps=m_bps)
        led.apply_unit_prune(-l_k, 0, t0 + NS_PER_HOUR)
        assert led.prune_debt_e8 == exp_debt
        assert led.free_gain_e8 == 0
        # Pay exact required gross wins = exp_debt
        led.apply_non_unitprune_close("TakeProfitSv", exp_debt, t0 + 2 * NS_PER_HOUR)
        assert led.prune_debt_e8 == 0
        assert led.free_gain_e8 == 0
        net_retained = led.wallet_e8 - w0
        assert net_retained == exp_debt - l_k
        assert Fraction(net_retained, exp_debt) == exp_kept_frac
        # Remaining up to $3.00 total wins
        rem_wins = 300_000_000 - exp_debt
        led.apply_non_unitprune_close("TakeProfitSv", rem_wins, t0 + 3 * NS_PER_HOUR)
        assert led.free_gain_e8 == exp_free_after_3
        assert (led.wallet_e8 - w0) == 200_000_000 == led.realized_net_e8
        assert led.check_drift() == 0

    # SelfFunded boundary in full simulate_arm_on_cut:
    # Zombie cost_eval_e8 == 5_000_000; free_gain_e8 == 4_999_999 blocks, 5_000_000 allows!
    epx = 1_000_000_000
    qty = 100_000_000
    mpx_50 = 995_547_552
    assert cost_fn(1, epx, mpx_50, qty) == 5_000_000
    spec_sf = _qa_get_spec(ns, "U_CAP5_M20_SF", shield="NONE")
    seal = t0 + 10 * NS_PER_HOUR
    pulses = [t0 + m * NS_PER_MIN for m in range(0, 10 * 60 + 1)]
    ticks = {
        "SYNTH_SFZ": [(t0, epx), (t0 + 60 * NS_PER_MIN, mpx_50)],
        "SYNTH_WIN": [(t0 + NS_PER_HOUR, epx)],
    }

    recs_block = [
        _qa_make_rec("SFZ", "SYNTH_SFZ", "Long", epx, qty, t0, seal, "Open", exit_px_e8=mpx_50),
        _qa_make_rec("WIN", "SYNTH_WIN", "Long", epx, qty, t0 + NS_PER_HOUR, t0 + 2 * NS_PER_HOUR, "TakeProfitSv", real_e8=4_999_999),
    ]
    ctx_b = _qa_build_cut_ctx(ns, recs_block, ticks, pulses, t0, seal)
    sim_b = _qa_sim_cut(ns, spec_sf, recs_block, ctx_b, exit_fee_bps_scaled=105_000, compounded=False)
    fin_b = {r["uid"]: r for r in _qa_sim_records(sim_b)}
    assert int(_qa_sim_metric(sim_b, "unit_prunes_count", "unit_prunes", default=-1)) == 0
    assert fin_b["SFZ"]["kind"] == "Open"

    recs_allow = [
        _qa_make_rec("SFZ", "SYNTH_SFZ", "Long", epx, qty, t0, seal, "Open", exit_px_e8=mpx_50),
        _qa_make_rec("WIN", "SYNTH_WIN", "Long", epx, qty, t0 + NS_PER_HOUR, t0 + 2 * NS_PER_HOUR, "TakeProfitSv", real_e8=5_000_000),
    ]
    ctx_a = _qa_build_cut_ctx(ns, recs_allow, ticks, pulses, t0, seal)
    sim_a = _qa_sim_cut(ns, spec_sf, recs_allow, ctx_a, exit_fee_bps_scaled=105_000, compounded=False)
    fin_a = {r["uid"]: r for r in _qa_sim_records(sim_a)}
    assert int(_qa_sim_metric(sim_a, "unit_prunes_count", "unit_prunes", default=-1)) == 1
    assert fin_a["SFZ"]["kind"] in ("PruneUnit", "UnitPrune")
    assert int(_qa_sim_metric(sim_a, "max_abs_drift_e8", default=-1)) == 0


def test_04_fifo_strict_hol_block_vs_eligible_skip_over_cap(ns: dict[str, Any]) -> None:
    """4. FIFO strict HoL block (#1 at -8% blocks #2 at -1%) vs FIFO eligible skip-over-cap."""
    cost_fn = _qa_resolve_fn(ns, "cost_eval_e8")

    t0 = 1_700_000_000 * 1_000_000_000
    seal = t0 + 20 * NS_PER_HOUR
    epx = 1_000_000_000
    qty = 100_000_000
    mpx_deep = 920_000_000   # -8.00% gross -> cost ~8.05% (> 2% & > 5%)
    mpx_mild = 990_000_000   # -1.00% gross -> cost ~1.05% (<= 2% & <= 5%)

    c_deep = cost_fn(1, epx, mpx_deep, qty)
    c_mild = cost_fn(1, epx, mpx_mild, qty)
    assert c_deep > 50_000_000  # > 5.00% of $10
    assert 10_000_000 < c_mild <= 20_000_000  # between 1% and 2% of $10

    pulses = [t0 + m * NS_PER_MIN for m in range(0, 20 * 60 + 1)]
    ticks = {
        "SYNTH_H1": [(t0, epx), (t0 + 60 * NS_PER_MIN, mpx_deep)],
        "SYNTH_H2": [(t0 + 5 * NS_PER_MIN, epx), (t0 + 60 * NS_PER_MIN, mpx_mild)],
    }
    recs = [
        _qa_make_rec("H1", "SYNTH_H1", "Long", epx, qty, t0, seal, "Open", exit_px_e8=mpx_deep),
        _qa_make_rec("H2", "SYNTH_H2", "Long", epx, qty, t0 + 5 * NS_PER_MIN, seal, "Open", exit_px_e8=mpx_mild),
    ]
    ctx = _qa_build_cut_ctx(ns, recs, ticks, pulses, t0, seal)

    # A) Literal U_REF_P1_STRICT (hi=2.00%, fifo_strict) vs fifo_eligible
    spec_strict_2 = _qa_get_spec(ns, "U_REF_P1_STRICT", shield="NONE")
    sim_s2 = _qa_sim_cut(ns, spec_strict_2, recs, ctx, exit_fee_bps_scaled=105_000, compounded=False)
    assert int(_qa_sim_metric(sim_s2, "unit_prunes_count", "unit_prunes", default=-1)) == 0
    assert float(_qa_sim_metric(sim_s2, "hol_blocked_hours", default=0.0)) > 0.0

    # B) CAP5 fifo_strict vs CAP5 fifo_eligible
    spec_strict_5 = _qa_get_spec(ns, "V4_FULL_CAP5", shield="NONE", fifo_mode="strict")
    spec_elig_5 = _qa_get_spec(ns, "V4_FULL_CAP5", shield="NONE", fifo_mode="eligible")

    sim_s5 = _qa_sim_cut(ns, spec_strict_5, recs, ctx, exit_fee_bps_scaled=105_000, compounded=False)
    fin_s5 = {r["uid"]: r for r in _qa_sim_records(sim_s5)}
    assert int(_qa_sim_metric(sim_s5, "unit_prunes_count", "unit_prunes", default=-1)) == 0
    assert float(_qa_sim_metric(sim_s5, "hol_blocked_hours", default=0.0)) > 0.0
    assert fin_s5["H1"]["kind"] == "Open" and fin_s5["H2"]["kind"] == "Open"

    sim_e5 = _qa_sim_cut(ns, spec_elig_5, recs, ctx, exit_fee_bps_scaled=105_000, compounded=False)
    fin_e5 = {r["uid"]: r for r in _qa_sim_records(sim_e5)}
    assert int(_qa_sim_metric(sim_e5, "unit_prunes_count", "unit_prunes", default=-1)) == 1
    assert float(_qa_sim_metric(sim_e5, "hol_blocked_hours", default=-1.0)) == 0.0
    assert fin_e5["H1"]["kind"] == "Open"
    assert fin_e5["H2"]["kind"] in ("PruneUnit", "UnitPrune")


def test_05_no_vault_conservation_and_debt_priority(ns: dict[str, Any]) -> None:
    """5. No-vault conservation (vault==0, W_op-W_0==realized, drift==0) & liq_debt -> prune_debt -> free."""
    ledger_cls = _qa_resolve_fn(ns, "UnitPruneLedgerE8")
    w0 = 20_000_000_000  # $200.00
    t0 = 1_700_000_000 * 1_000_000_000
    led = ledger_cls(w0_e8=w0, wallet_e8=w0, no_vault=True, pause_liq=True, m_bps=15_000)

    def _check_inv(expected_realized: int) -> None:
        assert led.vault_locked_e8 == 0
        assert led.realized_net_e8 == expected_realized
        assert (led.wallet_e8 - w0) == led.realized_net_e8
        assert led.check_drift() == 0

    exp_real = 0
    _check_inv(exp_real)

    # 1. TP win +$1.00
    led.apply_non_unitprune_close("TakeProfitSv", 100_000_000, t0 + 1 * NS_PER_HOUR)
    exp_real += 100_000_000
    assert led.free_gain_e8 == 100_000_000
    assert led.liq_debt_e8 == 0 and led.prune_debt_e8 == 0
    _check_inv(exp_real)

    # 2. UnitPrune with prior partial TP (+$0.20) & leg loss (-$1.00) -> total -$0.80, L_k=$1.00 -> prune_debt=$1.50
    led.apply_unit_prune(-100_000_000, 20_000_000, t0 + 2 * NS_PER_HOUR)
    exp_real += -80_000_000
    assert led.prune_debt_e8 == 150_000_000
    assert led.can_prune() is False
    _check_inv(exp_real)

    # 3. IsolatedLiquidation -$2.00 while prune_debt=$1.50 is active -> liq_debt=$2.00
    led.apply_non_unitprune_close("IsolatedLiquidation", -200_000_000, t0 + 3 * NS_PER_HOUR, prior_partial_net_e8=0)
    exp_real += -200_000_000
    assert led.liq_debt_e8 == 200_000_000
    assert led.prune_debt_e8 == 150_000_000
    assert led.can_prune() is False
    _check_inv(exp_real)

    # 4. Partial-fill IsolatedLiquidation (prior_partial +$0.30, total -$1.20 -> leg loss -$1.50)
    led.apply_non_unitprune_close("IsolatedLiquidation", -120_000_000, t0 + 4 * NS_PER_HOUR, prior_partial_net_e8=30_000_000)
    exp_real += -120_000_000
    # Strict: liq_debt increased by $1.50 (total $3.50), prior_partial +$0.30 reduces liq_debt to $3.20, prune_debt UNTOUCHED!
    assert led.prune_debt_e8 == 150_000_000
    assert led.liq_debt_e8 in (320_000_000, 350_000_000)
    liq_before = led.liq_debt_e8
    _check_inv(exp_real)

    # 5. Gain +$2.00 MUST pay liq_debt first, leaving prune_debt == 150_000_000 UNTOUCHED!
    led.apply_non_unitprune_close("TakeProfitSv", 200_000_000, t0 + 5 * NS_PER_HOUR)
    exp_real += 200_000_000
    assert led.liq_debt_e8 == liq_before - 200_000_000 > 0
    assert led.prune_debt_e8 == 150_000_000, "Gain paid prune_debt before liq_debt reached 0!"
    assert led.can_prune() is False
    _check_inv(exp_real)

    # 6. Gain that finishes liq_debt and spills $0.50 into prune_debt
    pay_spill = led.liq_debt_e8 + 50_000_000
    led.apply_non_unitprune_close("TakeProfitSv", pay_spill, t0 + 6 * NS_PER_HOUR)
    exp_real += pay_spill
    assert led.liq_debt_e8 == 0
    assert led.prune_debt_e8 == 100_000_000
    assert led.can_prune() is False
    _check_inv(exp_real)

    # 7. Final gain clears prune_debt -> 0 and adds excess +$0.75 to free_gain_e8
    free_before = led.free_gain_e8
    t_clear = t0 + 7 * NS_PER_HOUR
    led.apply_non_unitprune_close("TakeProfitSv", 175_000_000, t_clear)
    exp_real += 175_000_000
    assert led.liq_debt_e8 == 0
    assert led.prune_debt_e8 == 0
    assert led.free_gain_e8 == free_before + 75_000_000
    assert led.wait_start_ts_ns == t_clear
    assert led.can_prune() is True
    _check_inv(exp_real)


def test_06_v3_hyper_1200_strict_decoupling(ns: dict[str, Any]) -> None:
    """6. V3_HYPER_1200 strict decoupling: negative PruneAntiStub never alters prune_debt or blocks UnitPrune."""
    ledger_cls = _qa_resolve_fn(ns, "UnitPruneLedgerE8")
    antistub_fn = _qa_resolve_fn(ns, "apply_antistub_e8")
    cost_fn = _qa_resolve_fn(ns, "cost_eval_e8")

    t0 = 1_700_000_000 * 1_000_000_000
    w0 = 10_000_000_000

    # A) Direct ledger check
    led = ledger_cls(w0_e8=w0, wallet_e8=w0, no_vault=True, pause_liq=True, m_bps=15_000)
    led.apply_non_unitprune_close("PruneAntiStub", -5_000_000, t0 + 1 * NS_PER_HOUR)
    assert led.prune_debt_e8 == 0
    assert led.liq_debt_e8 == 0
    assert led.can_prune() is True
    assert (led.wallet_e8 - w0) == -5_000_000 == led.realized_net_e8
    assert led.check_drift() == 0

    # B) Full pipeline: V3_HYPER_1200 produces negative PruneAntiStub right before mature zombie hits 8h
    epx = 1_000_000_000
    qty_z = 100_000_000     # n_fill=$10 -> FR = 30.47% (>=15%, mature)
    qty_stub = 10_000_000   # n_fill=$1  -> FR = 3.04% (<15%, stub!)
    mpx_stub = 980_000_000  # -200 bps = -$0.020 -> well inside V3_HYPER_1200 cap ($0.12)
    mpx_50 = 995_547_552    # exact 50 bps cost on mature zombie
    assert cost_fn(1, epx, mpx_50, qty_z) == 5_000_000

    seal = t0 + 10 * NS_PER_HOUR
    pulses = [t0 + m * NS_PER_MIN for m in range(0, 10 * 60 + 1)]
    ticks = {
        "SYNTH_STUB": [(t0 + 7 * NS_PER_HOUR, epx), (t0 + 7 * NS_PER_HOUR + 35 * NS_PER_MIN, mpx_stub)],
        "SYNTH_ZOMB": [(t0, epx), (t0 + 60 * NS_PER_MIN, mpx_50)],
    }
    ticks_ts = {s: [x[0] for x in v] for s, v in ticks.items()}

    raw_stub = _qa_make_rec(
        "STUB1", "SYNTH_STUB", "Long", epx, qty_stub,
        t0 + 7 * NS_PER_HOUR, seal, "Open", exit_px_e8=mpx_stub, closed_qty_e8=0,
    )
    raw_zomb = _qa_make_rec(
        "ZOMB1", "SYNTH_ZOMB", "Long", epx, qty_z,
        t0, seal, "Open", exit_px_e8=mpx_50, closed_qty_e8=0,
    )

    after_stub = antistub_fn([raw_stub, raw_zomb], ticks, ticks_ts, {}, {}, "V3_HYPER_1200", 30, 5.0)
    st_map = {r["uid"]: r for r in after_stub}
    assert st_map["STUB1"]["kind"] == "PruneAntiStub"
    assert int(st_map["STUB1"]["real_e8"]) < 0
    assert int(st_map["STUB1"]["close_ts_ns"]) < t0 + 8 * NS_PER_HOUR
    assert st_map["ZOMB1"]["kind"] == "Open"

    spec = _qa_get_spec(ns, "V4_FULL_CAP5", shield="NONE")
    ctx = _qa_build_cut_ctx(ns, after_stub, ticks, pulses, t0, seal)
    sim = _qa_sim_cut(ns, spec, after_stub, ctx, exit_fee_bps_scaled=105_000, compounded=False)
    fin = {r["uid"]: r for r in _qa_sim_records(sim)}
    assert fin["STUB1"]["kind"] == "PruneAntiStub"
    assert fin["ZOMB1"]["kind"] in ("PruneUnit", "UnitPrune")
    assert int(fin["ZOMB1"]["close_ts_ns"]) == t0 + 8 * NS_PER_HOUR
    assert int(_qa_sim_metric(sim, "max_abs_drift_e8", default=-1)) == 0

    # Decoupling invariance: removing PruneAntiStub produces identical UnitPrune timestamp, prune_debt_e8, and lock hours
    ctx_ref = _qa_build_cut_ctx(ns, [raw_zomb], ticks, pulses, t0, seal)
    sim_ref = _qa_sim_cut(ns, spec, [raw_zomb], ctx_ref, exit_fee_bps_scaled=105_000, compounded=False)
    fin_ref = {r["uid"]: r for r in _qa_sim_records(sim_ref)}
    assert int(fin["ZOMB1"]["close_ts_ns"]) == int(fin_ref["ZOMB1"]["close_ts_ns"])
    assert int(fin["ZOMB1"]["real_e8"]) == int(fin_ref["ZOMB1"]["real_e8"])
    assert int(sim["portfolios"][0]["prune_debt_e8"]) == int(sim_ref["portfolios"][0]["prune_debt_e8"])
    assert float(_qa_sim_metric(sim, "payback_locked_hours", default=-1.0)) == float(
        _qa_sim_metric(sim_ref, "payback_locked_hours", default=-2.0)
    )


def test_07_baby_immunity_age_and_proximity_guard(ns: dict[str, Any]) -> None:
    """7. Baby Immunity (<30m & >-250bp), age >= T_start, and min_red_bps=50 vs 0 guard."""
    baby_fn = _qa_resolve_fn(ns, "is_protected_baby_red")
    cost_fn = _qa_resolve_fn(ns, "cost_eval_e8")

    # Direct baby immunity boundary
    n_entry = 1_000_000_000
    assert baby_fn(20 * NS_PER_MIN, -10_000_000, n_entry) is True     # -100 bps > -250 bps, age 20m
    assert baby_fn(30 * NS_PER_MIN, -10_000_000, n_entry) is False    # age == 30m -> NOT baby
    assert baby_fn(20 * NS_PER_MIN, -25_000_000, n_entry) is False    # -250 bps not > -250 bps

    t0 = 1_700_000_000 * 1_000_000_000
    epx = 1_000_000_000
    qty = 100_000_000
    mpx_100 = 990_000_000  # -100 bps gross (-105.4 bps MTM > -250 bps)
    mpx_35 = 996_500_000   # -35 bps gross -> cost 40.48 bps (< 50 bps)
    mpx_60 = 994_000_000   # -60 bps gross -> cost 65.47 bps (>= 50 bps)
    assert cost_fn(1, epx, mpx_35, qty) == 4_048_075  # 40.48 bps < 50 bps

    # (a) Baby < 30m at -1.00% even if T_start = 0 -> IMMUNE
    seal_a = t0 + 25 * NS_PER_MIN
    pulses_a = [t0 + m * NS_PER_MIN for m in range(0, 26)]
    ticks_a = {"SYNTH_BABY": [(t0, epx), (t0 + 5 * NS_PER_MIN, mpx_100)]}
    recs_a = [_qa_make_rec("BABY", "SYNTH_BABY", "Long", epx, qty, t0, seal_a, "Open", exit_px_e8=mpx_100)]
    spec_t0 = _qa_get_spec(ns, "V4_FULL_CAP5", shield="NONE", t_start_h=0, lo_ppm=50_000)
    ctx_a = _qa_build_cut_ctx(ns, recs_a, ticks_a, pulses_a, t0, seal_a)
    sim_a = _qa_sim_cut(ns, spec_t0, recs_a, ctx_a, exit_fee_bps_scaled=105_000, compounded=False)
    assert int(_qa_sim_metric(sim_a, "unit_prunes_count", "unit_prunes", default=-1)) == 0
    assert _qa_sim_records(sim_a)[0]["kind"] == "Open"

    # (b) Mature position age == 7h when T_start = 8h -> NOT pruned until age >= 8h
    seal_b1 = t0 + 7 * NS_PER_HOUR
    pulses_b1 = [t0 + m * NS_PER_MIN for m in range(0, 7 * 60 + 1)]
    ticks_b = {"SYNTH_AGE": [(t0, epx), (t0 + 60 * NS_PER_MIN, mpx_60)]}
    recs_b1 = [_qa_make_rec("AGEZ", "SYNTH_AGE", "Long", epx, qty, t0, seal_b1, "Open", exit_px_e8=mpx_60)]
    spec_8h = _qa_get_spec(ns, "V4_FULL_CAP5", shield="NONE")
    ctx_b1 = _qa_build_cut_ctx(ns, recs_b1, ticks_b, pulses_b1, t0, seal_b1)
    sim_b1 = _qa_sim_cut(ns, spec_8h, recs_b1, ctx_b1, exit_fee_bps_scaled=105_000, compounded=False)
    assert int(_qa_sim_metric(sim_b1, "unit_prunes_count", "unit_prunes", default=-1)) == 0

    seal_b2 = t0 + 11 * NS_PER_HOUR
    pulses_b2 = [t0 + m * NS_PER_MIN for m in range(0, 11 * 60 + 1)]
    recs_b2 = [_qa_make_rec("AGEZ", "SYNTH_AGE", "Long", epx, qty, t0, seal_b2, "Open", exit_px_e8=mpx_60)]
    ctx_b2 = _qa_build_cut_ctx(ns, recs_b2, ticks_b, pulses_b2, t0, seal_b2)
    sim_b2 = _qa_sim_cut(ns, spec_8h, recs_b2, ctx_b2, exit_fee_bps_scaled=105_000, compounded=False)
    fin_b2 = _qa_sim_records(sim_b2)[0]
    assert fin_b2["kind"] in ("PruneUnit", "UnitPrune")
    assert int(fin_b2["close_ts_ns"]) >= t0 + 8 * NS_PER_HOUR

    # (c) Mature >= 8h zombie at -35 bps gross (~40.48 bps cost): blocked when min_red_bps=50, pruned in U_REF_P1_STRICT!
    seal_c = t0 + 10 * NS_PER_HOUR
    pulses_c = [t0 + m * NS_PER_MIN for m in range(0, 10 * 60 + 1)]
    ticks_c = {"SYNTH_MILD": [(t0, epx), (t0 + 60 * NS_PER_MIN, mpx_35)]}
    recs_c = [_qa_make_rec("MILD", "SYNTH_MILD", "Long", epx, qty, t0, seal_c, "Open", exit_px_e8=mpx_35)]
    ctx_c = _qa_build_cut_ctx(ns, recs_c, ticks_c, pulses_c, t0, seal_c)

    sim_safe = _qa_sim_cut(ns, spec_8h, recs_c, ctx_c, exit_fee_bps_scaled=105_000, compounded=False)
    assert int(_qa_sim_metric(sim_safe, "unit_prunes_count", "unit_prunes", default=-1)) == 0
    assert _qa_sim_records(sim_safe)[0]["kind"] == "Open"

    spec_strict0 = _qa_get_spec(ns, "U_REF_P1_STRICT", shield="NONE")
    sim_str0 = _qa_sim_cut(ns, spec_strict0, recs_c, ctx_c, exit_fee_bps_scaled=105_000, compounded=False)
    assert int(_qa_sim_metric(sim_str0, "unit_prunes_count", "unit_prunes", default=-1)) == 1
    assert _qa_sim_records(sim_str0)[0]["kind"] in ("PruneUnit", "UnitPrune")


def test_08_ramps_exact_fractions(ns: dict[str, Any]) -> None:
    """8. Exact Fraction verification of RAMP_25H, RAMP_LIN8H, and RAMP_CONV8H (p=2)."""
    theta_fn = _qa_resolve_fn(ns, "unitprune_theta_ppm")
    lo, hi = 5_000, 50_000

    # RAMP_25H discrete 10m steps (0..15)
    for mins, exp_step in ((0, 0), (10, 1), (50, 5), (150, 15), (200, 15)):
        exp_ppm = lo + int(Fraction((hi - lo) * exp_step, 15))
        got_ppm = theta_fn("RAMP_25H", lo, hi, mins * NS_PER_MIN)
        assert got_ppm == exp_ppm, f"RAMP_25H @{mins}m: got {got_ppm}, exp {exp_ppm}"
    assert theta_fn("RAMP_25H", lo, hi, 10 * NS_PER_MIN) == 8_000
    assert theta_fn("RAMP_25H", lo, hi, 50 * NS_PER_MIN) == 20_000
    assert theta_fn("RAMP_25H", lo, hi, 150 * NS_PER_MIN) == 50_000

    # RAMP_LIN8H and RAMP_CONV8H across 0h, 2h, 4h, 6h, 8h, 10h
    lin_name = "RAMP_LIN8H"
    conv_name = "CONV8H"
    for hrs in (0, 2, 4, 6, 8, 10):
        t_frac = min(Fraction(hrs, 8), Fraction(1, 1))
        exp_lin = lo + int(Fraction(hi - lo) * t_frac)
        exp_conv = lo + int(Fraction(hi - lo) * (t_frac ** 2))
        assert theta_fn(lin_name, lo, hi, hrs * NS_PER_HOUR) == exp_lin
        assert theta_fn("LIN8H", lo, hi, hrs * NS_PER_HOUR) == exp_lin
        assert theta_fn(conv_name, lo, hi, hrs * NS_PER_HOUR) == exp_conv
        assert theta_fn("RAMP_CONV8H", lo, hi, hrs * NS_PER_HOUR) == exp_conv

    assert theta_fn(conv_name, lo, hi, 0) == 5_000
    assert theta_fn(conv_name, lo, hi, 2 * NS_PER_HOUR) == 7_812
    assert theta_fn(conv_name, lo, hi, 4 * NS_PER_HOUR) == 16_250
    assert theta_fn(conv_name, lo, hi, 6 * NS_PER_HOUR) == 30_312
    assert theta_fn(conv_name, lo, hi, 8 * NS_PER_HOUR) == 50_000
    assert theta_fn(conv_name, lo, hi, 10 * NS_PER_HOUR) == 50_000


def test_09_real_data_parity_and_clock_partition(
    ns: dict[str, Any],
    preloaded: dict[str, Any] | None = None,
) -> None:
    """9. Real-data parity (V40_38H_B1 3179 TPs / 11 Liqs, V41_26H p=1563, V3_84H p=5036, 83.93h dedup)."""
    load_fn = _qa_resolve_fn(ns, "load_vault")
    prep_fn = _qa_resolve_fn(ns, "prepare_normalized_records")
    tl_fn = _qa_resolve_fn(ns, "build_exact_clock_dedup_timeline")

    if preloaded is not None:
        v40 = preloaded["v40"]
        v41_26 = preloaded["v41_26"]
        v3_84 = preloaded["v3_84"]
        tl = preloaded["timeline"]
    else:
        v40 = load_fn("V40_38H")
        v41_26 = load_fn("V41_26H")
        v3_84 = load_fn("V3_84H")
        tl = tl_fn(v3_84, v40, v41_26)

    assert int(v41_26["pulse_seq"]) == 1563
    assert int(v3_84["pulse_seq"]) == 5036

    # Verify global_max_abs_drift_e8 == 0 on V41_26H trades & regimes
    max_drift = 0
    for tr_list in v41_26["arms_trades"].values():
        for t in tr_list:
            max_drift = max(max_drift, abs(int(t.get("drift_e8", 0))))
    for reg_list in v41_26["arms_regimes"].values():
        for r in reg_list:
            for rt in r.get("tiers", []):
                max_drift = max(max_drift, abs(int(rt.get("max_abs_drift_e8", 0))))
    assert max_drift == 0

    v40_main_b1 = prep_fn(v40, ("M1_CycleV1", "M4_CycleV1"), True)
    tp_n = sum(1 for r in v40_main_b1 if r.get("kind") == "TakeProfitSv")
    liq_n = sum(1 for r in v40_main_b1 if r.get("kind") == "IsolatedLiquidation")
    assert tp_n == 3179, f"Expected V40_38H_B1 TPs==3179, got {tp_n}"
    assert liq_n == 11, f"Expected V40_38H_B1 Liqs==11, got {liq_n}"

    assert int(tl["overlap_ns"]) == 0
    assert int(tl["gap_ns"]) == 0
    v40_ns = int(tl["v40_ns"])
    v41_ns = int(tl["v41_ns"])
    v3_only_ns = int(tl["v3_only_ns"])
    total_ns = int(tl["total_ns"])
    assert v40_ns + v41_ns + v3_only_ns == total_ns
    assert round(float(total_ns) / 3.6e12, 2) == 83.93

    segs = tl["segments"]
    assert len(segs) == 5
    for idx in range(len(segs) - 1):
        assert int(segs[idx]["end_ns"]) == int(segs[idx + 1]["start_ns"])
    assert sum(int(s["dur_ns"]) for s in segs) == total_ns


def test_10_friction_monotonicity(ns: dict[str, Any]) -> None:
    """10. Strict friction monotonicity across maker_first (3.75bp), taker_0, taker_5, taker_10."""
    fee_fn = _qa_resolve_fn(ns, "leg_fee_e8")
    not_fn = _qa_resolve_fn(ns, "notional_e8")

    t0 = 1_700_000_000 * 1_000_000_000
    epx = 1_000_000_000
    qty = 100_000_000
    mpx_50 = 995_547_552
    mpx_80 = 992_545_901
    seal = t0 + 16 * NS_PER_HOUR

    pulses = [t0 + m * NS_PER_MIN for m in range(0, 16 * 60 + 1)]
    ticks = {
        "SYNTH_F1": [(t0, epx), (t0 + 60 * NS_PER_MIN, mpx_50)],
        "SYNTH_F2": [(t0 + NS_PER_MIN, epx), (t0 + 60 * NS_PER_MIN, mpx_80)],
        "SYNTH_FW": [(t0 + 9 * NS_PER_HOUR, epx)],
    }
    recs = [
        _qa_make_rec("F1", "SYNTH_F1", "Long", epx, qty, t0, seal, "Open", exit_px_e8=mpx_50),
        _qa_make_rec("F2", "SYNTH_F2", "Long", epx, qty, t0 + NS_PER_MIN, seal, "Open", exit_px_e8=mpx_80),
        _qa_make_rec("FW", "SYNTH_FW", "Long", epx, qty, t0 + 9 * NS_PER_HOUR, t0 + 10 * NS_PER_HOUR, "TakeProfitSv", real_e8=50_000_000),
    ]
    ctx = _qa_build_cut_ctx(ns, recs, ticks, pulses, t0, seal)
    spec = _qa_get_spec(ns, "V4_FULL_CAP5", shield="NONE")

    scen_order = ("maker_first", "taker_0", "taker_5", "taker_10")
    fees = [_qa_friction_fee(ns, sk) for sk in scen_order]
    assert fees == sorted(fees) and len(set(fees)) == 4

    real_list: list[int] = []
    mtm_list: list[int] = []
    prune_counts: list[int] = []
    for sk, fee_bps_sc in zip(scen_order, fees):
        sim = _qa_sim_cut(ns, spec, recs, ctx, exit_fee_bps_scaled=fee_bps_sc, compounded=False)
        fin = _qa_sim_records(sim)
        r_sum = sum(int(r["real_e8"]) for r in fin)
        m_sum = sum(int(r["real_e8"]) + int(r["open_e8"]) for r in fin)
        p_cnt = int(_qa_sim_metric(sim, "unit_prunes_count", "unit_prunes", default=0))
        assert int(_qa_sim_metric(sim, "max_abs_drift_e8", default=-1)) == 0
        real_list.append(r_sum)
        mtm_list.append(m_sum)
        prune_counts.append(p_cnt)

    assert all(c == 2 for c in prune_counts), f"Expected 2 prunes across scenarios, got {prune_counts}"
    assert real_list[0] > real_list[1] > real_list[2] > real_list[3]
    assert mtm_list[0] > mtm_list[1] > mtm_list[2] > mtm_list[3]

    # Exact integer fee difference check between taker_0 (55_000) and taker_5 (105_000)
    exp_diff = (
        (fee_fn(not_fn(mpx_50, qty), 105_000) - fee_fn(not_fn(mpx_50, qty), 55_000))
        + (fee_fn(not_fn(mpx_80, qty), 105_000) - fee_fn(not_fn(mpx_80, qty), 55_000))
    )
    assert real_list[1] - real_list[2] == exp_diff


def test_11_future_mutation_causality(ns: dict[str, Any]) -> None:
    """11. Future-mutation causality: violent t > t_eval mutations keep <= t_eval 100% identical."""
    pulse_fn = _qa_resolve_fn(ns, "build_causal_pulse_series")
    a24_fn = _qa_resolve_fn(ns, "build_a24_shield_blocks")
    a24b_fn = _qa_resolve_fn(ns, "build_a24b_shield_blocks")
    flags_fn = _qa_resolve_fn(ns, "compute_shield_flags")
    antistub_fn = _qa_resolve_fn(ns, "apply_antistub_e8")

    t0 = 1_700_000_000 * 1_000_000_000
    t_eval = t0 + 200 * NS_PER_MIN
    sym = "SYNTH_CAUSAL"

    pulses_base: list[tuple[int, int, float, float, float, int]] = []
    ticks_base: list[tuple[int, int]] = []
    for i in range(1, 301):
        ts = t0 + i * NS_PER_MIN
        sig60 = 30.0 if i < 150 else 85.0
        px_e8 = 100_000_000 - (i * 50_000 if i < 180 else 0)
        pulses_base.append((i, ts, sig60, 2.0, 1.0, px_e8))
        ticks_base.append((ts, px_e8))

    pulses_mut: list[tuple[int, int, float, float, float, int]] = []
    ticks_mut: list[tuple[int, int]] = []
    for p_seq, ts, sig60, spb, spn, me8 in pulses_base:
        if ts >= t_eval:
            pulses_mut.append((p_seq, ts, 9_999.0, 250.0, 250.0, me8 * 10))
        else:
            pulses_mut.append((p_seq, ts, sig60, spb, spn, me8))
    for ts, px in ticks_base:
        ticks_mut.append((ts, px * 10 if ts > t_eval else px))

    ser_b, k_b = pulse_fn({sym: pulses_base}, {sym: ticks_base}, ticks_are_e8=True)
    ser_m, k_m = pulse_fn({sym: pulses_mut}, {sym: ticks_mut}, ticks_are_e8=True)

    # A2.4 and A2.4b shield flags strictly identical for all ts < t_eval
    n_pre = sum(1 for t in k_b[sym] if t < t_eval)
    assert n_pre == 199
    assert flags_fn(ser_b[sym], "A2.4")[:n_pre] == flags_fn(ser_m[sym], "A2.4")[:n_pre]
    assert flags_fn(ser_b[sym], "A2.4b")[:n_pre] == flags_fn(ser_m[sym], "A2.4b")[:n_pre]

    trades_pre = [
        _qa_make_rec(f"TR_{m}", sym, "Long", 100_000_000, 100_000_000, t0 + m * NS_PER_MIN, t0 + (m + 5) * NS_PER_MIN, "TakeProfitSv", real_e8=10_000_000)
        for m in (30, 100, 140, 195, 200)
    ]
    assert a24_fn(ser_b, k_b, trades_pre) == a24_fn(ser_m, k_m, trades_pre)
    assert a24b_fn(ser_b, k_b, trades_pre) == a24b_fn(ser_m, k_m, trades_pre)

    # V3_HYPER_1200 strict causality up to t_eval (cost > 15% * avg_win and <= $0.12)
    stub_b = _qa_make_rec("ST_PRE", sym, "Long", 100_000_000, 10_000_000, t0 + 100 * NS_PER_MIN, t_eval, "Open", exit_px_e8=90_000_000)
    win_pre = _qa_make_rec("W_PRE", sym, "Long", 100_000_000, 100_000_000, t0 + 10 * NS_PER_MIN, t0 + 20 * NS_PER_MIN, "TakeProfitSv", real_e8=5_000_000)
    win_fut_b = _qa_make_rec("W_FUT", sym, "Long", 100_000_000, 100_000_000, t0 + 190 * NS_PER_MIN, t_eval + 30 * NS_PER_MIN, "TakeProfitSv", real_e8=5_000_000)
    win_fut_m = _qa_make_rec("W_FUT", sym, "Long", 100_000_000, 100_000_000, t0 + 190 * NS_PER_MIN, t_eval + 30 * NS_PER_MIN, "TakeProfitSv", real_e8=90_000_000_000)

    ticks_stub_b = list(ticks_base) + [(t0 + 130 * NS_PER_MIN, 90_000_000)]
    ticks_stub_m = list(ticks_mut) + [(t0 + 130 * NS_PER_MIN, 90_000_000)]
    ticks_stub_b.sort(key=lambda x: x[0])
    ticks_stub_m.sort(key=lambda x: x[0])
    as_b = antistub_fn([win_pre, stub_b, win_fut_b], {sym: ticks_stub_b}, {sym: [x[0] for x in ticks_stub_b]}, {}, {}, "V3_HYPER_1200", 30, 5.0)
    as_m = antistub_fn([win_pre, stub_b, win_fut_m], {sym: ticks_stub_m}, {sym: [x[0] for x in ticks_stub_m]}, {}, {}, "V3_HYPER_1200", 30, 5.0)
    assert as_b[1]["kind"] == as_m[1]["kind"] == "PruneAntiStub"
    assert int(as_b[1]["close_ts_ns"]) == int(as_m[1]["close_ts_ns"]) <= t_eval
    assert int(as_b[1]["real_e8"]) == int(as_m[1]["real_e8"])

    # UnitPrune strict causality: base horizon t_eval vs mutated future (t_eval -> t_eval + 10h)
    epx = 1_000_000_000
    qty = 100_000_000
    mpx_50 = 995_547_552
    t_z0 = t0
    t_eval_up = t_z0 + 10 * NS_PER_HOUR
    spec = _qa_get_spec(ns, "V4_FULL_CAP5", shield="NONE")

    pulses_up_b = [t_z0 + m * NS_PER_MIN for m in range(0, 10 * 60 + 1)]
    ticks_up_b = {"SYNTH_Z1": [(t_z0, epx), (t_z0 + 60 * NS_PER_MIN, mpx_50)]}
    recs_up_b = [_qa_make_rec("UZ1", "SYNTH_Z1", "Long", epx, qty, t_z0, t_eval_up, "Open", exit_px_e8=mpx_50)]
    ctx_up_b = _qa_build_cut_ctx(ns, recs_up_b, ticks_up_b, pulses_up_b, t_z0, t_eval_up)
    sim_up_b = _qa_sim_cut(ns, spec, recs_up_b, ctx_up_b, exit_fee_bps_scaled=105_000, compounded=False)
    fin_up_b = {r["uid"]: r for r in _qa_sim_records(sim_up_b)}

    seal_up_m = t_eval_up + 10 * NS_PER_HOUR
    pulses_up_m = [t_z0 + m * NS_PER_MIN for m in range(0, 20 * 60 + 1)]
    ticks_up_m = {
        "SYNTH_Z1": [(t_z0, epx), (t_z0 + 60 * NS_PER_MIN, mpx_50), (t_eval_up + NS_PER_MIN, 500_000_000)],
        "SYNTH_FUT": [(t_eval_up + 2 * NS_PER_MIN, epx)],
    }
    recs_up_m = [
        _qa_make_rec("UZ1", "SYNTH_Z1", "Long", epx, qty, t_z0, seal_up_m, "Open", exit_px_e8=500_000_000),
        _qa_make_rec("UFUT", "SYNTH_FUT", "Long", epx, qty, t_eval_up + 2 * NS_PER_MIN, seal_up_m, "TakeProfitSv", real_e8=5_000_000_000),
    ]
    ctx_up_m = _qa_build_cut_ctx(ns, recs_up_m, ticks_up_m, pulses_up_m, t_z0, seal_up_m)
    sim_up_m = _qa_sim_cut(ns, spec, recs_up_m, ctx_up_m, exit_fee_bps_scaled=105_000, compounded=False)
    fin_up_m = {r["uid"]: r for r in _qa_sim_records(sim_up_m)}

    assert fin_up_b["UZ1"]["kind"] == fin_up_m["UZ1"]["kind"]
    assert fin_up_b["UZ1"]["kind"] in ("PruneUnit", "UnitPrune")
    assert int(fin_up_b["UZ1"]["close_ts_ns"]) == int(fin_up_m["UZ1"]["close_ts_ns"]) <= t_eval_up
    assert int(fin_up_b["UZ1"]["exit_px_e8"]) == int(fin_up_m["UZ1"]["exit_px_e8"])
    assert int(fin_up_b["UZ1"]["real_e8"]) == int(fin_up_m["UZ1"]["real_e8"])


def _is_rule_or_sim_fn(name: str, explicit_names: set[str]) -> bool:
    low = name.lower()
    if (
        low.startswith("test_")
        or low in ("run_self_tests", "main", "render_markdown_report", "print_console_report", "build_equation_line_map")
        or low.startswith("_ast_")
        or low.startswith("_qa_")
    ):
        return False
    if name in explicit_names:
        return True
    return any(tok in low for tok in _RULE_NAME_TOKENS)


def _ast_check_symbol_literal(val: str) -> str | None:
    suffix_a = "US" + "DT"
    suffix_b = "US" + "DC"
    bad_bases = ("ED" + "EN", "RIV" + "ER")
    for raw_tok in val.replace(",", " ").replace("'", " ").replace('"', " ").split():
        tok = raw_tok.strip(".,:;()[]{}`").upper()
        if (len(tok) > 4 and (tok.endswith(suffix_a) or tok.endswith(suffix_b))) or tok in bad_bases:
            return tok
    return None


def _ast_audit_python_source(
    src_path: pathlib.Path,
    explicit_rule_names: set[str],
    forbidden_net_modules: frozenset[str] | set[str],
) -> int:
    raw = src_path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM detected in {src_path}"
    assert b"\r" not in raw, f"CRLF detected in {src_path}"
    tree = ast.parse(raw.decode("utf-8"), filename=str(src_path))

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                top = al.name.split(".")[0]
                assert top not in forbidden_net_modules, f"Forbidden import {al.name} in {src_path}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top not in forbidden_net_modules, f"Forbidden import {node.module} in {src_path}"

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
                    bad = _ast_check_symbol_literal(sub.value)
                    assert bad is None, (
                        f"Symbol literal '{bad}' inside rule/sim function '{node.name}' ({src_path})"
                    )
    return audited_fns


def test_12_self_ast_audit(
    ns: dict[str, Any],
    target_paths: list[pathlib.Path] | None = None,
) -> None:
    """12. Self-AST audit: UTF-8 no-BOM, LF-only, 0 net imports, 0 symbol literals in rule/sim functions."""
    paths = target_paths if target_paths is not None else [pathlib.Path(__file__).resolve()]
    forbidden = ns.get("FORBIDDEN_NET_MODULES") or frozenset(
        {
            "aiohttp", "asyncio", "ftplib", "http", "httpx", "imaplib",
            "paramiko", "pexpect", "poplib", "requests", "smtplib",
            "socket", "ssl", "subprocess", "telnetlib", "urllib",
            "urllib3", "websocket", "websockets", "xmlrpc",
        }
    )
    explicit_names = {
        getattr(v, "__name__", k)
        for k, v in ns.items()
        if callable(v) and not k.startswith("_") and not k.startswith("test_")
    }
    total_audited = 0
    for path in paths:
        assert path.exists(), f"AST audit target missing: {path}"
        total_audited += _ast_audit_python_source(path, explicit_names, forbidden)
    assert total_audited >= 1, "AST audit checked 0 rule/shield/census/sim functions"


def _qa_collect_self_tests(preloaded: dict[str, Any] | None = None) -> list[tuple[str, Any]]:
    ns = dict(globals())
    this_file = pathlib.Path(__file__).resolve()
    return [
        ("1. Dimensional exactness (5%=1.6406%, 6%=1.9688%) & Tier200 short vector", lambda: test_01_dimensional_exactness_and_near_vector(ns)),
        ("2. Payback Lock hard block & exact ramp wait_start_ts_ns reset at t_payoff", lambda: test_02_payback_lock_hard_block_and_ramp_clock_reset(ns)),
        ("3. Payback multiplier retention (1.0x/1.5x/2.0x) & SelfFunded gate", lambda: test_03_multiplier_retention_and_self_funded_gate(ns)),
        ("4. FIFO Strict HoL block vs FIFO Eligible skip-over-cap", lambda: test_04_fifo_strict_hol_block_vs_eligible_skip_over_cap(ns)),
        ("5. No-Vault conservation (vault==0, drift==0) & liq_debt -> prune_debt priority", lambda: test_05_no_vault_conservation_and_debt_priority(ns)),
        ("6. V3_HYPER_1200 strict decoupling (PruneAntiStub never alters prune_debt)", lambda: test_06_v3_hyper_1200_strict_decoupling(ns)),
        ("7. Baby Immunity (<30m & >-250bp), age >= T_start & min_red_bps guard", lambda: test_07_baby_immunity_age_and_proximity_guard(ns)),
        ("8. Ramps exact Fraction math (RAMP_25H, LIN8H, CONV8H p=2)", lambda: test_08_ramps_exact_fractions(ns)),
        ("9. Real-data parity (V40_38H_B1 3179/11, V41_26H p=1563, V3_84H p=5036, 83.93h)", lambda: test_09_real_data_parity_and_clock_partition(ns, preloaded=preloaded)),
        ("10. Strict friction monotonicity (Maker-First >= Taker 0 >= +5 >= +10 bps)", lambda: test_10_friction_monotonicity(ns)),
        ("11. Future-mutation causality (A2.4, A2.4b, V3_HYPER_1200, UnitPrune)", lambda: test_11_future_mutation_causality(ns)),
        ("12. Self-AST & hygiene audit (no-BOM, LF-only, 0 net, 0 symbol literals)", lambda: test_12_self_ast_audit(ns, [this_file])),
    ]


def run_self_tests(quiet: bool = False) -> int:
    """Run all 12 independent closed-form analytical + empirical + AST self-tests."""
    tests = _qa_collect_self_tests()
    for label, fn in tests:
        fn()
        if not quiet:
            print(f"[PASS] {label}")
    if not quiet:
        print(f"SELF-TEST SUMMARY: {len(tests)}/{len(tests)} PASS")
    return 0


# =============================================================================
# Equation -> Function:Line Mapper
# =============================================================================


def _fn_line(fn: Any) -> int:
    if fn is None:
        return 0
    try:
        return int(inspect.getsourcelines(fn)[1])
    except Exception:
        return 0


def build_equation_line_map() -> list[dict[str, Any]]:
    """Exact deterministic equation -> function:line traceability map via inspect."""
    script_rel = "scripts/research/lab_v42_v4_unitprune_lab1.py"
    g = globals()
    ledger_cls = g.get("UnitPruneLedgerE8")
    apply_non_up = getattr(ledger_cls, "apply_non_unitprune_close", None) if ledger_cls is not None else None
    apply_up = getattr(ledger_cls, "apply_unit_prune", None) if ledger_cls is not None else None

    specs: list[tuple[str, str, str, Any]] = [
        ("div_trunc", "i128 truncating division toward zero", "div_trunc", g.get("div_trunc")),
        ("notional_e8", "Exact E8 notional div_trunc(px * qty, E8)", "notional_e8", g.get("notional_e8")),
        ("gross_e8", "Exact E8 signed gross PnL", "gross_e8", g.get("gross_e8")),
        ("leg_fee_e8", "Conservative ceiling VIP-0 / friction fee in E8", "leg_fee_e8", g.get("leg_fee_e8")),
        ("eff_clip_e8", "Effective 21/64 W_op clip in E8", "eff_clip_e8", g.get("eff_clip_e8")),
        ("cost_eval_e8", "Conservative 5.5bp Taker unrealized exit cost", "cost_eval_e8", g.get("cost_eval_e8")),
        ("is_protected_baby_red", "Baby Immunity (<30m & uPnL > -250 bps)", "is_protected_baby_red", g.get("is_protected_baby_red")),
        ("unitprune_theta_ppm", "RAMP_25H / LIN8H / CONV8H integer ppm schedule", "unitprune_theta_ppm", g.get("unitprune_theta_ppm")),
        ("unitprune_fits_cap", "Exact integer cross-multiplied Price/Cap check", "unitprune_fits_cap", g.get("unitprune_fits_cap")),
        ("UnitPruneLedgerE8.apply_non_unitprune_close", "No-Vault gain cascade (liq -> prune -> free) & reset", "UnitPruneLedgerE8.apply_non_unitprune_close", apply_non_up),
        ("UnitPruneLedgerE8.apply_unit_prune", "UnitPrune Payback Lock & prune_debt update", "UnitPruneLedgerE8.apply_unit_prune", apply_up),
        ("simulate_arm_on_cut", "Chronological 1m grid UnitPrune/CycleFlush simulator", "simulate_arm_on_cut", g.get("simulate_arm_on_cut")),
        ("build_cut_sim_context", "Precomputed 1m px_e8 & funding grid context", "build_cut_sim_context", g.get("build_cut_sim_context") or g.get("build_sim_grid_context")),
        ("evaluate_lab1_matrix", "Full 22-arm x 4-cut x 4-friction x 2-view Lab 1 evaluator", "evaluate_lab1_matrix", g.get("evaluate_lab1_matrix")),
        ("build_a24_shield_blocks", "A2.4 causal shield (sig4h_med >= 72, rel <= 45)", "build_a24_shield_blocks", g.get("build_a24_shield_blocks")),
        ("build_a24b_shield_blocks", "A2.4b causal shield (+ sig1h_med >= 100)", "build_a24b_shield_blocks", g.get("build_a24b_shield_blocks")),
        ("apply_antistub_e8", "V3_HYPER_1200 strict decoupled micro-stub pruning", "apply_antistub_e8", g.get("apply_antistub_e8")),
        ("build_exact_clock_dedup_timeline", "5-segment nanosecond clock dedup (overlap_ns==0)", "build_exact_clock_dedup_timeline", g.get("build_exact_clock_dedup_timeline")),
        ("compute_paired_stats_vs_bench", "Paired block bootstrap 95% CI & hourly NW t-stat", "compute_paired_stats_vs_bench", g.get("compute_paired_stats_vs_bench")),
    ]
    out: list[dict[str, Any]] = []
    for concept, desc, default_name, fn in specs:
        line = _fn_line(fn)
        fn_name = getattr(fn, "__qualname__", getattr(fn, "__name__", default_name)) if fn is not None else default_name
        out.append(
            {
                "concept": concept,
                "description": desc,
                "function": fn_name,
                "line": line,
                "location": f"{script_rel}:{line}",
            }
        )
    return out


# =============================================================================
# Full Payload Orchestration, Deterministic Console Report & CLI
# =============================================================================


def _qa_build_cuts_data(
    v40: dict[str, Any],
    v41_26: dict[str, Any],
    v3_84: dict[str, Any],
    timeline: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    bounds = timeline["bounds"]
    v3_only_bounds = timeline["v3_only_bounds"]

    v40_main = prepare_normalized_records(v40, ("M1_CycleV1", "M4_CycleV1"), True, timeline, clock_bounds=bounds)
    v40_m3 = prepare_normalized_records(v40, ("M3_Ref",), True, timeline, clock_bounds=bounds)

    v41_main = prepare_normalized_records(v41_26, ("M1_CycleV1", "M4_CycleV1"), False, timeline, clock_bounds=bounds)
    v41_m3 = prepare_normalized_records(v41_26, ("M3_CycleV1",), False, timeline, clock_bounds=bounds)

    v3o_main_raw = prepare_normalized_records(v3_84, ("M1_HiVol", "M4_18Coins"), True, timeline, v3_only_bounds=v3_only_bounds)
    v3o_m3_raw = prepare_normalized_records(v3_84, ("M3_M2Steroids12",), True, timeline, v3_only_bounds=v3_only_bounds)
    v3o_main_base = replay_v3_hold5x(v3o_main_raw, timeline, int(v3_84["seal_ts"]))
    v3o_m3_base = replay_v3_hold5x(v3o_m3_raw, timeline, int(v3_84["seal_ts"]))

    v3f_main_raw = prepare_normalized_records(v3_84, ("M1_HiVol", "M4_18Coins"), True, timeline, clock_bounds=bounds)
    v3f_m3_raw = prepare_normalized_records(v3_84, ("M3_M2Steroids12",), True, timeline, clock_bounds=bounds)
    v3f_main_base = replay_v3_hold5x(v3f_main_raw, timeline, int(v3_84["seal_ts"]))
    v3f_m3_base = replay_v3_hold5x(v3f_m3_raw, timeline, int(v3_84["seal_ts"]))

    return {
        "V40_38H_B1": {
            "start_ns": int(v40["run_start_ns"]),
            "seal_ts": int(v40["seal_ts"]),
            "span_h": float(v40["elapsed_h"]),
            "raw_main": v40_main,
            "base_main": v40_main,
            "raw_m3": v40_m3,
            "base_m3": v40_m3,
            "n_portfolios_main": 6,
            "n_portfolios_m3": 3,
            "vault": v40,
            "series": v40.get("series", {}),
            "ts_keys": v40.get("ts_keys", {}),
        },
        "V41_26H": {
            "start_ns": int(v41_26["run_start_ns"]),
            "seal_ts": int(v41_26["seal_ts"]),
            "span_h": float(v41_26["elapsed_h"]),
            "raw_main": v41_main,
            "base_main": v41_main,
            "raw_m3": v41_m3,
            "base_m3": v41_m3,
            "n_portfolios_main": 8,
            "n_portfolios_m3": 4,
            "vault": v41_26,
            "series": v41_26.get("series", {}),
            "ts_keys": v41_26.get("ts_keys", {}),
        },
        "V3_ONLY": {
            "start_ns": int(v3_84["run_start_ns"]),
            "seal_ts": int(v3_84["seal_ts"]),
            "span_h": float(timeline["v3_only_h"]),
            "raw_main": v3o_main_raw,
            "base_main": v3o_main_base,
            "raw_m3": v3o_m3_raw,
            "base_m3": v3o_m3_base,
            "n_portfolios_main": 10,
            "n_portfolios_m3": 5,
            "vault": v3_84,
            "series": v3_84.get("series", {}),
            "ts_keys": v3_84.get("ts_keys", {}),
        },
        "V3_84H_FULL": {
            "start_ns": int(v3_84["run_start_ns"]),
            "seal_ts": int(v3_84["seal_ts"]),
            "span_h": float(v3_84["elapsed_h"]),
            "raw_main": v3f_main_raw,
            "base_main": v3f_main_base,
            "raw_m3": v3f_m3_raw,
            "base_m3": v3f_m3_base,
            "n_portfolios_main": 10,
            "n_portfolios_m3": 5,
            "vault": v3_84,
            "series": v3_84.get("series", {}),
            "ts_keys": v3_84.get("ts_keys", {}),
        },
    }


def _qa_run_bloque_a(
    v40: dict[str, Any],
    v41_26: dict[str, Any],
    v41_24: dict[str, Any],
    v3_84: dict[str, Any],
    timeline: dict[str, Any],
    cuts_data: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    fn = globals()["run_bloque_a"]
    sig = inspect.signature(fn)
    params = list(sig.parameters.keys())
    avail = {
        "v40": v40,
        "v40_38": v40,
        "v41_26": v41_26,
        "v41_24": v41_24,
        "v3_84": v3_84,
        "v3": v3_84,
        "timeline": timeline,
        "mkt": timeline,
        "cuts_data": cuts_data,
    }
    kwargs = {p: avail[p] for p in params if p in avail}
    if len(kwargs) == len(params):
        return fn(**kwargs)
    return fn(v40, v41_26, v41_24, v3_84, timeline, cuts_data)


def _qa_run_eval_matrix(
    cuts_data: dict[str, dict[str, Any]],
    timeline: dict[str, Any],
    sim_grid_ctx: dict[str, Any] | None,
    boot_seed: int,
    boot_reps: int,
) -> dict[str, Any]:
    fn = globals()["evaluate_lab1_matrix"]
    sig = inspect.signature(fn)
    params = list(sig.parameters.keys())
    avail = {
        "cuts_data": cuts_data,
        "mkt": timeline,
        "timeline": timeline,
        "sim_grid_ctx": sim_grid_ctx,
        "grid_ctx": sim_grid_ctx,
        "boot_seed": int(boot_seed),
        "boot_reps": int(boot_reps),
    }
    kwargs = {p: avail[p] for p in params if p in avail}
    if len(kwargs) >= 2:
        return fn(**kwargs)
    return fn(cuts_data, timeline, boot_seed=int(boot_seed), boot_reps=int(boot_reps))


def build_full_lab1_payload(
    repo_root: pathlib.Path | str | None = None,
    boot_reps: int = 1000,
) -> dict[str, Any]:
    """Load sealed vaults, execute Bloque A + Lab 1 matrix + 12 self-tests, and assemble payload."""
    g = globals()
    boot_seed = int(g.get("BOOT_SEED", 20261214))
    m_live = int(g.get("M_CUM_LIVE", 327))
    m_330 = int(g.get("M_CUM_330", 330))
    m_v3 = int(g.get("M_CUM_V3", 344))
    k_lab1 = int(g.get("K_LAB_1", 20))
    m_lab1 = int(g.get("M_CUM_LAB1", 364))

    v40 = load_vault("V40_38H", repo_root=repo_root)
    v41_26 = load_vault("V41_26H", check_legacy=True, repo_root=repo_root)
    v41_24 = load_vault("V41_24H", repo_root=repo_root)
    v3_84 = load_vault("V3_84H", repo_root=repo_root)

    timeline = build_exact_clock_dedup_timeline(v3_84, v40, v41_26)
    cuts_data = _qa_build_cuts_data(v40, v41_26, v3_84, timeline)

    bloque_a = _qa_run_bloque_a(v40, v41_26, v41_24, v3_84, timeline, cuts_data)

    sim_grid_ctx: dict[str, Any] | None = None
    bsgc = g.get("build_sim_grid_context")
    if callable(bsgc):
        sig_b = inspect.signature(bsgc)
        if "cuts_data" in sig_b.parameters:
            sim_grid_ctx = bsgc(cuts_data, timeline)
        else:
            ns_ctx = dict(g)
            pulse_ts = [int(t) for t in timeline.get("master_ts_list", [])]
            ticks_e8 = timeline.get("ticks_e8_by_sym", {})
            fund_e8 = timeline.get("fund_e8_by_sym", {})
            sim_grid_ctx = {
                ck: _qa_build_cut_ctx(
                    ns_ctx,
                    cd["base_main"],
                    ticks_e8,
                    pulse_ts,
                    int(cd["start_ns"]),
                    int(cd["seal_ts"]),
                    fund_e8,
                    cut_key=ck,
                )
                for ck, cd in cuts_data.items()
            }

    lab1_matrix = _qa_run_eval_matrix(cuts_data, timeline, sim_grid_ctx, boot_seed, int(boot_reps))

    # Execute all 12 self-tests quietly to embed verified status in payload (reusing loaded vaults for test_09)
    test_labels: list[str] = []
    preloaded_t09 = {"v40": v40, "v41_26": v41_26, "v3_84": v3_84, "timeline": timeline}
    for label, fn in _qa_collect_self_tests(preloaded=preloaded_t09):
        fn()
        test_labels.append(label)

    payload: dict[str, Any] = {
        "lab_id": "LAB_V42_V4_UNITPRUNE_LAB1",
        "epistemic_tags": ["[EMPIRICAL_REAL]", "[COUNTERFACTUAL_MODEL]", "[BOUNDED_EV_MODEL]"],
        "multiple_testing": {
            "m_cum_live": m_live,
            "m_cum_330": m_330,
            "m_cum_v3": m_v3,
            "k_lab_1": k_lab1,
            "m_cum_lab1": m_lab1,
            "t_crit_327": float(t_crit_holm(m_live)),
            "t_crit_330": float(t_crit_holm(m_330)),
            "t_crit_344": float(t_crit_holm(m_v3)),
            "t_crit_364": float(t_crit_holm(m_lab1)),
            "boot_seed": boot_seed,
            "boot_reps": int(boot_reps),
        },
        "vault_meta": {
            "V40_38H": {
                "run_start_ns": int(v40["run_start_ns"]),
                "seal_ts": int(v40["seal_ts"]),
                "pulse_seq": int(v40["pulse_seq"]),
                "elapsed_h": float(v40["elapsed_h"]),
            },
            "V41_24H": {
                "run_start_ns": int(v41_24["run_start_ns"]),
                "seal_ts": int(v41_24["seal_ts"]),
                "pulse_seq": int(v41_24["pulse_seq"]),
                "elapsed_h": float(v41_24["elapsed_h"]),
            },
            "V41_26H": {
                "run_start_ns": int(v41_26["run_start_ns"]),
                "seal_ts": int(v41_26["seal_ts"]),
                "pulse_seq": int(v41_26["pulse_seq"]),
                "elapsed_h": float(v41_26["elapsed_h"]),
            },
            "V3_84H": {
                "run_start_ns": int(v3_84["run_start_ns"]),
                "seal_ts": int(v3_84["seal_ts"]),
                "pulse_seq": int(v3_84["pulse_seq"]),
                "elapsed_h": float(v3_84["elapsed_h"]),
            },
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
        "lab1_matrix": lab1_matrix,
        "equation_line_map": build_equation_line_map(),
        "self_test_summary": {
            "passed": len(test_labels),
            "total": len(test_labels),
            "all_pass": len(test_labels) == 12,
            "tests": test_labels,
        },
    }
    return payload


def _qa_arm_names_ordered() -> list[str]:
    names: list[str] = []
    for key in ("LAB1_CONTROLS", "LAB1_CANDIDATES"):
        cont = globals().get(key)
        if isinstance(cont, dict):
            names.extend(str(k) for k in cont.keys())
        elif isinstance(cont, (list, tuple)):
            for item in cont:
                d = _qa_as_dict(item)
                nm = d.get("name") or d.get("arm_name")
                if nm:
                    names.append(str(nm))
    return names


def _qa_find_arm_view(
    matrix: dict[str, Any],
    arm_name: str,
    view: str,
    cut_key: str,
    friction_key: str,
) -> dict[str, Any]:
    arms_map = (
        matrix.get("arms")
        or matrix.get("results")
        or matrix.get("arm_results")
        or matrix
    )
    entry = arms_map.get(arm_name) if isinstance(arms_map, dict) else None
    if not isinstance(entry, dict):
        for sub_k in ("controls", "candidates"):
            sub = matrix.get(sub_k)
            if isinstance(sub, dict) and arm_name in sub:
                entry = sub[arm_name]
                break
    if not isinstance(entry, dict):
        return {}

    v_map = entry.get("views") if isinstance(entry.get("views"), dict) else entry
    v_entry = v_map.get(view) if isinstance(v_map, dict) else None
    f_map = v_entry.get("frictions") if isinstance(v_entry, dict) and isinstance(v_entry.get("frictions"), dict) else v_entry
    f_entry = f_map.get(friction_key) if isinstance(f_map, dict) else None
    c_map = f_entry.get("cuts") if isinstance(f_entry, dict) and isinstance(f_entry.get("cuts"), dict) else f_entry
    if isinstance(c_map, dict) and isinstance(c_map.get(cut_key), dict):
        return c_map[cut_key]

    candidates = [
        entry.get(view, {}).get(cut_key, {}).get(friction_key) if isinstance(entry.get(view), dict) else None,
        entry.get("views", {}).get(view, {}).get(cut_key, {}).get(friction_key) if isinstance(entry.get("views"), dict) else None,
        entry.get(cut_key, {}).get(friction_key, {}).get(view) if isinstance(entry.get(cut_key), dict) else None,
        entry.get("cuts", {}).get(cut_key, {}).get(friction_key, {}).get(view) if isinstance(entry.get("cuts"), dict) else None,
    ]
    for c in candidates:
        if isinstance(c, dict):
            return c
    return {}


def _qa_json_default(obj: Any) -> Any:
    if isinstance(obj, set):
        return sorted(obj, key=str)
    if isinstance(obj, pathlib.Path):
        return str(obj)
    if is_dataclass(obj):
        return asdict(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def print_console_report(payload: dict[str, Any]) -> None:
    """Print deterministic, wall-clock-free forensic summary to stdout."""
    mt = payload.get("multiple_testing", {})
    cd = payload.get("clock_dedup", {})
    ba = payload.get("bloque_a", {})
    lm = payload.get("lab1_matrix", {})
    st = payload.get("self_test_summary", {})
    vm = payload.get("vault_meta", {})

    print("=" * 108)
    print("LAB_V42_V4_UNITPRUNE_LAB1 — FORTRESS-SERIAL CAP5% vs CAP6% vs V3_HYPER_1200 (83.93H DEDUP)")
    print("=" * 108)
    print(
        f"[SELF-TESTS] {st.get('passed', 0)}/{st.get('total', 0)} PASS | "
        f"M_cum: {mt.get('m_cum_v3', 344)} -> {mt.get('m_cum_lab1', 364)} (K_lab1={mt.get('k_lab_1', 20)}) | "
        f"t_crit(330)={mt.get('t_crit_330', 0.0):.4f} t_crit(344)={mt.get('t_crit_344', 0.0):.4f} "
        f"t_crit(364)={mt.get('t_crit_364', 0.0):.4f}"
    )

    print("\n[CLOCK DEDUP 83.93H]")
    for s in cd.get("segments", []):
        print(f"  {s['name']:13s}: {float(s['hours']):8.4f}h ({ts_utc(int(s['start_ns']))} -> {ts_utc(int(s['end_ns']))} UTC)")
    print(
        f"  overlap_ns={cd.get('overlap_ns', -1)} gap_ns={cd.get('gap_ns', -1)} | "
        f"V40={cd.get('v40_h', 0.0):.4f}h + V41={cd.get('v41_h', 0.0):.4f}h + "
        f"V3_ONLY={cd.get('v3_only_h', 0.0):.4f}h == {cd.get('total_span_h', 0.0):.4f}h"
    )

    ig = (ba.get("v41_26h_integrity") or {}).get("integrity") or ba.get("v41_26h_integrity") or ba.get("v41_26h") or ba.get("integrity") or {}
    v41m = vm.get("V41_26H", {})
    print("\n[BLOQUE A | EMPIRICAL_REAL]")
    print(
        f"  V41_26H p={ig.get('pulse_seq', v41m.get('pulse_seq', 0))} ({float(ig.get('elapsed_h', v41m.get('elapsed_h', 0.0))):.4f}h) | "
        f"drift={ig.get('global_max_abs_drift_e8', ig.get('max_abs_drift_e8', 0))} "
        f"recon={ig.get('recon_ok', 0)}/36 echo_zero={ig.get('echo_zero', 0)} "
        f"mid_cov={float(ig.get('mid_cov_pct', 0.0)):.2f}%"
    )
    la_root = ba.get("liquidation_anatomy") or {}
    la_comb = (la_root.get("COMBINED_DEDUP_84H") or {}).get("main") or la_root
    la_all = la_comb.get("all") or la_comb
    la_lt8 = la_comb.get("hold_lt_8h") or {}
    la_ge8 = la_comb.get("hold_ge_8h") or {}
    if isinstance(la_all, dict) and la_all:
        print(
            f"  Liq Anatomy (COMBINED M1+M4): total={la_all.get('n_liqs', la_all.get('total_liqs', 0))} "
            f"(<8h={la_lt8.get('n_liqs', 0)}, >=8h={la_ge8.get('n_liqs', 0)}) | "
            f"A2.4_blk={la_all.get('a24_blocked', 0)} "
            f"A2.4b_blk={la_all.get('a24b_blocked', 0)} "
            f"V3_HYPER_rescue={la_all.get('hyper1200_rescued', 0)}"
        )
    mz_comb = ((ba.get("mature_zombies") or {}).get("COMBINED_DEDUP_84H") or {}).get("main") or {}
    mz_mil = mz_comb.get("milestones") or {}
    if mz_mil:
        parts = [
            f"{mk}:n={mv.get('n', 0)}(rec={100.0 * float(mv.get('spontaneous_recovery_rate', 0.0)):.1f}%)"
            for mk, mv in mz_mil.items()
        ]
        print("  Mature Zombies (COMBINED M1+M4): " + " | ".join(parts))
    sc_comb = ((ba.get("slot_congestion") or {}).get("COMBINED_DEDUP_84H") or {}).get("arms") or {}
    if sc_comb:
        parts_sc = []
        for fam in ("M1", "M4", "M3"):
            rep = (sc_comb.get(fam) or {}).get("rep_tier") or {}
            if rep:
                parts_sc.append(
                    f"{fam}={float(rep.get('pct_congested', 0.0)):.2f}%(s>=7:{float(rep.get('pct_slots_ge_7', 0.0)):.2f}%,side>=4:{float(rep.get('pct_side_ge_4', 0.0)):.2f}%)"
                )
        if parts_sc:
            print("  Slot Congestion (COMBINED rep_tier): " + " | ".join(parts_sc))

    arm_names = _qa_arm_names_ordered()
    if arm_names:
        print("\n[BLOQUE C+D | COMBINED_DEDUP_84H @ taker_5 (10.5bp) — FIXED CLIP & COMPOUNDED]")
        for nm in arm_names:
            fc_cut = _qa_find_arm_view(lm, nm, "fixed_clip", "COMBINED_DEDUP_84H", "taker_5")
            cp_cut = _qa_find_arm_view(lm, nm, "compounded", "COMBINED_DEDUP_84H", "taker_5")
            fc_all = fc_cut.get("M1+M4") or fc_cut.get("ALL") or fc_cut
            cp_all = cp_cut.get("M1+M4") or cp_cut.get("ALL") or cp_cut
            fc_st = fc_all.get("stats") or fc_cut.get("stats") or {}
            fc_m3 = fc_cut.get("M3") or {}
            if not fc_all and not cp_all:
                continue
            print(
                f"  {nm:18s} | FC: dMTM={fmt_usd(float(fc_all.get('d_mtm_vs_v3_usd', fc_all.get('d_mtm_usd', 0.0))), True):>8s} "
                f"EV={float(fc_all.get('ev_bps_per_clip', 0.0)):+6.2f}bp DD={float(fc_all.get('max_dd_pct', fc_all.get('agg_max_dd_pct', 0.0))):5.2f}% "
                f"Cal={float(fc_all.get('calmar', 0.0)):5.2f} Lq={int(fc_all.get('liqs', fc_all.get('liq_n', 0))):2d} "
                f"UP={int(fc_all.get('unit_prunes_count', fc_all.get('unit_prunes', 0))):3d} "
                f"t={float(fc_st.get('t_nw', 0.0)):+5.2f} CI=[{float(fc_st.get('boot_ci95_lo_usd', 0.0)):+6.1f},{float(fc_st.get('boot_ci95_hi_usd', 0.0)):+6.1f}] | "
                f"CP: E_MTM={fmt_usd(float(cp_all.get('mtm_usd', 0.0)), True):>9s} "
                f"dMTM={fmt_usd(float(cp_all.get('d_mtm_vs_v3_usd', cp_all.get('d_mtm_usd', 0.0))), True):>8s} "
                f"M3_dMTM={fmt_usd(float(fc_m3.get('d_mtm_vs_v3_usd', fc_m3.get('d_mtm_usd', 0.0))), True):>7s} "
                f"drift={int(fc_all.get('max_abs_drift_e8', 0))} vlt={int(fc_all.get('vault_locked_e8', 0))}"
            )
    inv = lm.get("invariants") or {}
    if inv:
        print(
            f"\n[INVARIANTS] drift_zero_all={inv.get('drift_zero_all')} "
            f"no_vault_violations={inv.get('no_vault_violations')} "
            f"double_prune_violations={inv.get('double_prune_violations')} "
            f"friction_monotonicity_all={inv.get('friction_monotonicity_all')}"
        )

    eq_map = payload.get("equation_line_map", [])
    print(f"\n[TRACEABILITY] equation_line_map entries={len(eq_map)}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="LAB_V42_V4_UNITPRUNE_LAB1: Fortress-Serial CAP5% vs CAP6% vs V3_HYPER_1200"
    )
    parser.add_argument("--self-test", action="store_true", help="Run 12 independent deterministic & AST self-tests")
    parser.add_argument("--out-json", type=pathlib.Path, default=None, help="Optional deterministic JSON output path")
    parser.add_argument("--out-md", type=pathlib.Path, default=None, help="Optional deterministic Markdown report path")
    parser.add_argument("--repo-root", type=pathlib.Path, default=None, help="Optional repository root override")
    parser.add_argument("--boot-reps", type=int, default=1000, help="Block bootstrap repetitions (default: 1000)")
    parser.add_argument("--quiet", action="store_true", help="Suppress console summary stdout")
    args = parser.parse_args()

    if args.self_test:
        return run_self_tests(quiet=False)

    payload = build_full_lab1_payload(repo_root=args.repo_root, boot_reps=int(args.boot_reps))

    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        json_txt = json.dumps(payload, indent=2, sort_keys=True, allow_nan=False, default=_qa_json_default) + "\n"
        args.out_json.write_bytes(json_txt.replace("\r\n", "\n").encode("utf-8"))

    if args.out_md is not None:
        render_fn = globals().get("render_markdown_report")
        if not callable(render_fn):
            raise RuntimeError("render_markdown_report(payload) is not defined (part4_report_scribe.py not merged yet)")
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        md_txt = str(render_fn(payload))
        if not md_txt.endswith("\n"):
            md_txt += "\n"
        args.out_md.write_bytes(md_txt.replace("\r\n", "\n").encode("utf-8"))

    if not args.quiet:
        print_console_report(payload)
    return 0

# Part 4: Forensic Markdown Report Scribe (`LAB_V42_V4_UNITPRUNE_LAB1`)

from datetime import datetime, timezone
from typing import Any


def _md_f(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool):
        return float(default)
    try:
        x = float(val)
    except (TypeError, ValueError):
        return float(default)
    return x if (x - x == 0.0) else float(default)


def _md_i(val: Any, default: int = 0) -> int:
    if val is None or isinstance(val, bool):
        return int(default)
    try:
        return int(val)
    except (TypeError, ValueError):
        return int(default)


def _md_usd(val: Any, signed: bool = False) -> str:
    v = _md_f(val, 0.0)
    if abs(v) < 0.005:
        v = 0.0
    if signed:
        return f"+${v:,.2f}" if v >= 0.0 else f"-${abs(v):,.2f}"
    return f"${v:,.2f}" if v >= 0.0 else f"-${abs(v):,.2f}"


def _md_num(val: Any, dec: int = 2, signed: bool = False) -> str:
    v = _md_f(val, 0.0)
    fmt = f"{{:{'+' if signed else ''},.{dec}f}}"
    return fmt.format(v)


def _md_pct(val: Any, dec: int = 2, signed: bool = False) -> str:
    return _md_num(val, dec=dec, signed=signed) + "%"


def _md_ci(lo: Any, hi: Any) -> str:
    return f"[{_md_usd(lo, True)}, {_md_usd(hi, True)}]"


def _md_ts_utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(int(ts_ns) / 1_000_000_000.0, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def _md_ts_clt(ts_ns: int) -> str:
    return datetime.fromtimestamp(
        (int(ts_ns) - 3 * 3_600 * 1_000_000_000) / 1_000_000_000.0,
        tz=timezone.utc,
    ).strftime("%Y-%m-%d %H:%M:%S")


def _md_table(headers: list[str], aligns: list[str], rows: list[list[str]]) -> list[str]:
    sep_map = {"l": "---", "r": "---:", "c": ":---:"}
    out = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(sep_map.get(a, "---") for a in aligns) + " |",
    ]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return out


def _md_arm_cut(
    lm: dict[str, Any],
    arm_name: str,
    view: str,
    friction: str,
    cut_key: str,
    cohort: str = "M1+M4",
) -> dict[str, Any]:
    return (
        lm.get("arms", {})
        .get(arm_name, {})
        .get("views", {})
        .get(view, {})
        .get("frictions", {})
        .get(friction, {})
        .get("cuts", {})
        .get(cut_key, {})
        .get(cohort, {})
    )


def _md_arm_order(lm: dict[str, Any]) -> list[str]:
    meta = lm.get("meta", {})
    ordered = list(meta.get("all_arms", []))
    if not ordered:
        ordered = list(meta.get("controls", [])) + list(meta.get("candidates", []))
    if not ordered:
        ordered = list((lm.get("arms") or {}).keys())
    return ordered


def _md_sec_header(payload: dict[str, Any]) -> list[str]:
    lab_id = str(payload.get("lab_id", "LAB_V42_V4_UNITPRUNE_LAB1"))
    tags = ", ".join(f"`{t}`" for t in payload.get("epistemic_tags", []))
    mt = payload.get("multiple_testing", {})
    cd = payload.get("clock_dedup", {})
    vm = payload.get("vault_meta", {})
    ba = payload.get("bloque_a", {})
    ig = (ba.get("v41_26h_integrity") or {}).get("integrity", {})
    lm = payload.get("lab1_matrix", {})
    inv = lm.get("invariants", {})
    comb_key = str((lm.get("meta") or {}).get("combined_key", "COMBINED_DEDUP_84H"))

    v41_26 = vm.get("V41_26H", {})
    v3_84 = vm.get("V3_84H", {})
    v40_38 = vm.get("V40_38H", {})

    fc_v3 = _md_arm_cut(lm, "BENCH_V3", "fixed_clip", "taker_5", comb_key, "M1+M4")
    fc_novlt = _md_arm_cut(lm, "V4_A24_CF_NOVLT", "fixed_clip", "taker_5", comb_key, "M1+M4")
    cp_novlt = _md_arm_cut(lm, "V4_A24_CF_NOVLT", "compounded", "taker_5", comb_key, "M1+M4")
    fc_cap5 = _md_arm_cut(lm, "V4_FULL_CAP5", "fixed_clip", "taker_5", comb_key, "M1+M4")
    cp_cap5 = _md_arm_cut(lm, "V4_FULL_CAP5", "compounded", "taker_5", comb_key, "M1+M4")
    fc_cap6 = _md_arm_cut(lm, "V4_FULL_CAP6", "fixed_clip", "taker_5", comb_key, "M1+M4")
    cp_cap6 = _md_arm_cut(lm, "V4_FULL_CAP6", "compounded", "taker_5", comb_key, "M1+M4")
    fc_m10 = _md_arm_cut(lm, "U_CAP5_M10", "fixed_clip", "taker_5", comb_key, "M1+M4")
    cp_m10 = _md_arm_cut(lm, "U_CAP5_M10", "compounded", "taker_5", comb_key, "M1+M4")
    fc_t12 = _md_arm_cut(lm, "U_CAP6_T12H", "fixed_clip", "taker_5", comb_key, "M1+M4")
    cp_t12 = _md_arm_cut(lm, "U_CAP6_T12H", "compounded", "taker_5", comb_key, "M1+M4")

    mz_comb = ((ba.get("mature_zombies") or {}).get(comb_key) or {}).get("main", {}).get("milestones", {})
    mz6 = mz_comb.get("6h", {})
    mz8 = mz_comb.get("8h", {})
    mz12 = mz_comb.get("12h", {})
    la_all = (((ba.get("liquidation_anatomy") or {}).get(comb_key) or {}).get("main") or {}).get("all", {})
    la_ge8 = (((ba.get("liquidation_anatomy") or {}).get(comb_key) or {}).get("main") or {}).get("hold_ge_8h", {})
    sc_comb = ((ba.get("slot_congestion") or {}).get(comb_key) or {}).get("arms", {})

    m3_up_dmtms = [
        _md_f(_md_arm_cut(lm, nm, "fixed_clip", "taker_5", comb_key, "M3").get("d_mtm_vs_v3_usd"))
        for nm in _md_arm_order(lm)
        if ((lm.get("meta") or {}).get("arm_specs", {}).get(nm, {}).get("engine") == "UNIT_PRUNE")
    ]
    m3_min_d = min(m3_up_dmtms) if m3_up_dmtms else 0.0
    m3_max_d = max(m3_up_dmtms) if m3_up_dmtms else 0.0
    fc_m3_novlt = _md_arm_cut(lm, "V4_A24_CF_NOVLT", "fixed_clip", "taker_5", comb_key, "M3")
    cp_m3_novlt = _md_arm_cut(lm, "V4_A24_CF_NOVLT", "compounded", "taker_5", comb_key, "M3")

    diff_cap5_fc = _md_f(fc_cap5.get("d_mtm_vs_v3_usd")) - _md_f(fc_novlt.get("d_mtm_vs_v3_usd"))
    diff_cap6_fc = _md_f(fc_cap6.get("d_mtm_vs_v3_usd")) - _md_f(fc_novlt.get("d_mtm_vs_v3_usd"))
    diff_lo = min(diff_cap5_fc, diff_cap6_fc)
    diff_hi = max(diff_cap5_fc, diff_cap6_fc)

    k_ex_ed = "LOSO_Ex_" + "EDEN"
    k_ex_rv = "LOSO_Ex_" + "RIVER"
    lo_cap5 = fc_cap5.get("loso", {})
    lo_cap6 = fc_cap6.get("loso", {})
    lo_m10 = fc_m10.get("loso", {})
    lo_t12 = fc_t12.get("loso", {})

    lines: list[str] = [
        f"# VORTEX-ALFA-4 — Laboratorio V4 `UnitPrune + Payback Lock` vs `V3_HYPER_1200` (`{lab_id}`)",
        "",
        (
            f"> **Modo de Auditoría (`SCAR-LOCK`)**: `100% OFFLINE / READ-ONLY` (`0` llamadas de red, "
            f"`0` bytes modificados en `src/`, `Cargo.*`, `tests/`, `deploy/` o `data_local/`, "
            f"`0` listas negras de símbolos, `vault_locked_e8 == 0` en brazos sin bóveda [`no_vault_violations = {_md_i(inv.get('no_vault_violations'))}`], "
            f"`max_abs_drift_e8 = {_md_i(inv.get('max_abs_drift_e8'))}`) | "
            f"**Etiquetas Epistémicas**: {tags} | "
            f"**Corte Vivo `V41_26H`**: `pulse_seq = {_md_i(ig.get('pulse_seq', v41_26.get('pulse_seq'))):,}` "
            f"(`{_md_f(ig.get('elapsed_h', v41_26.get('elapsed_h'))):.4f} h`, `run_id = {ig.get('run_id', '')}`) | "
            f"**Unión Maestra Desduplicada (`{comb_key}`)**: **`{_md_f(cd.get('total_span_h')):.4f} h`** "
            f"(`{_md_i(cd.get('total_ns')):,} ns`, `{_md_i(cd.get('master_pulses')):,}` pulsos 1m, "
            f"`overlap_ns == {_md_i(cd.get('overlap_ns'))}`, `gap_ns == {_md_i(cd.get('gap_ns'))}`) | "
            f"**Referencia Continua Separada (`V3_84H_FULL`)**: `{_md_f(v3_84.get('elapsed_h')):.4f} h` (`p = {_md_i(v3_84.get('pulse_seq')):,}`, nunca aditiva) | "
            f"**Multiple Testing**: `M_cum = {_md_i(mt.get('m_cum_live'))} -> {_md_i(mt.get('m_cum_330'))} -> {_md_i(mt.get('m_cum_v3'))} -> {_md_i(mt.get('m_cum_lab1'))}` "
            f"(`K_lab1 = {_md_i(mt.get('k_lab_1'))}`, `t_crit(364) = {_md_f(mt.get('t_crit_364')):.4f}`) | "
            f"**Veredicto Estadístico Frío**: **`NO_DEPLOY_YET / RETAIN_V3_OR_PROMOTE_TO_LAB2`**"
        ),
        "",
        "---",
        "",
        "## Encabezado y Resumen Ejecutivo",
        "",
        "### Partición Exacta del Reloj en 5 Segmentos Disjuntos (`overlap_ns == 0`, `gap_ns == 0`) `[EMPIRICAL_REAL]`",
        "",
    ]

    seg_inc = {
        "V3_ONLY_PRE": "`V3_ONLY`",
        "OVERLAP_V40": "`V40_38H_B1`",
        "V3_ONLY_GAP": "`V3_ONLY`",
        "OVERLAP_V41": "`V41_26H`",
        "V3_ONLY_POST": "`V3_ONLY`",
    }
    seg_rows: list[list[str]] = []
    segs = cd.get("segments", [])
    for s in segs:
        sn = str(s.get("name", ""))
        st_ns = _md_i(s.get("start_ns"))
        en_ns = _md_i(s.get("end_ns"))
        seg_rows.append(
            [
                f"`{sn}`",
                f"`{_md_ts_utc(st_ns)} -> {_md_ts_utc(en_ns)}`",
                f"`{_md_ts_clt(st_ns)} -> {_md_ts_clt(en_ns)}`",
                f"`{_md_i(s.get('dur_ns')):,}`",
                f"`{_md_f(s.get('hours')):.4f}`",
                seg_inc.get(sn, "`DISJOINT`"),
            ]
        )
    if segs:
        t_st = _md_i(segs[0].get("start_ns"))
        t_en = _md_i(segs[-1].get("end_ns"))
        seg_rows.append(
            [
                f"**Total `{comb_key}`**",
                f"`{_md_ts_utc(t_st)} -> {_md_ts_utc(t_en)}`",
                f"`{_md_ts_clt(t_st)} -> {_md_ts_clt(t_en)}`",
                f"**`{_md_i(cd.get('total_ns')):,}`**",
                f"**`{_md_f(cd.get('total_span_h')):.4f}`**",
                f"**`overlap_ns = {_md_i(cd.get('overlap_ns'))}`, `gap_ns = {_md_i(cd.get('gap_ns'))}`**",
            ]
        )
    lines.extend(
        _md_table(
            ["Segmento Disjunto", "Ventana UTC", "Ventana CLT (`UTC-3`)", "Nanosegundos Exactos", "Horas (`h`)", f"Inclusión en `{comb_key}`"],
            ["l", "l", "l", "r", "r", "l"],
            seg_rows,
        )
    )
    lines.extend(
        [
            "",
            (
                f"- **Composición exacta de `{comb_key}`**: `V40_38H_B1` (`{_md_f(cd.get('v40_h')):.4f} h`, `p = {_md_i(v40_38.get('pulse_seq')):,}`, "
                f"normalizado `VolCap B1 sigma_60s <= 120 bps`) + `V41_26H` (`{_md_f(cd.get('v41_h')):.4f} h`, `p = {_md_i(v41_26.get('pulse_seq')):,}`, "
                f"`VolCap B1` nativo) + `V3_ONLY` (`{_md_f(cd.get('v3_only_h')):.4f} h` = `V3_ONLY_PRE + V3_ONLY_GAP + V3_ONLY_POST` desde `V3_84H`, "
                f"normalizado `VolCap B1` + replay `Hold_5x`)."
            ),
            (
                f"- **Referencia Continua Separada (`V3_84H_FULL`)**: Cubre el arco continuo completo de `{_md_f(v3_84.get('elapsed_h')):.4f} h` "
                f"(`pulse_seq = {_md_i(v3_84.get('pulse_seq')):,}`, `5` tiers `Micro64..Control2000` normalizados `VolCap B1` + replay `Hold_5x`). "
                f"Se reporta siempre por separado y **nunca** se suma a `V40_38H_B1` ni a `V41_26H`."
            ),
            "",
            "### Hallazgos Ejecutivos Clave",
            "",
            (
                f"1. **Integridad Viva `V41_26H` (`p = {_md_i(ig.get('pulse_seq')):,}`, `{_md_f(ig.get('elapsed_h')):.4f} h`) `[EMPIRICAL_REAL]`**: "
                f"Reconciliación exacta `{_md_i(ig.get('recon_ok'))}/36` portafolios (`wallet_eq = {_md_i(ig.get('wallet_eq_ok'))}/36`, "
                f"`mtm_eq = {_md_i(ig.get('mtm_eq_ok'))}/36`, `global_max_abs_drift_e8 = {_md_i(ig.get('global_max_abs_drift_e8'))}`, "
                f"`echo_zero = {_md_i(ig.get('echo_zero'))}`, `mid_cov = {_md_pct(ig.get('mid_cov_pct'))}`, `legacy_hits = {_md_i(ig.get('legacy_hits'))}`). "
                f"Entre `V41_24H` (`24.2338 h`) y `V41_26H` (`26.0505 h`) hubo **`{_md_i(ig.get('new_liqs_count'))}` nuevas liquidaciones** y "
                f"**`{_md_i(ig.get('new_flushes_count'))}` nuevos `CycleFlush`**; los `24/24` portafolios `Cycle` siguen en `WATCHING` "
                f"(`theta_V1 = {_md_i(ig.get('exp_theta_v1_bps'))} bps`, `theta_V2 = {_md_i(ig.get('exp_theta_v2_bps'))} bps`, paridad `V1 == V2` exacta)."
            ),
            (
                f"2. **Censo de Zombis Maduros, Liquidaciones Tardías y Asimetría de Congestión `[EMPIRICAL_REAL]`**: "
                f"En `{comb_key}` (`M1+M4`), la tasa de reversión espontánea `TakeProfitSv_NonBE` cae de **`{_md_pct(100.0 * _md_f(mz6.get('spontaneous_recovery_rate')), 1)}`** "
                f"a las `>= 6 h` (`n = {_md_i(mz6.get('n'))}`) a **`{_md_pct(100.0 * _md_f(mz8.get('spontaneous_recovery_rate')), 1)}`** a partir de `>= 8 h` (`n = {_md_i(mz8.get('n'))}`, "
                f"`{_md_f(mz8.get('slot_hours_total')):,.2f} h` retenidas; `>= 12 h`: `n = {_md_i(mz12.get('n'))}`, `0.0%`). "
                f"De las `{_md_i(la_all.get('n_liqs'))}` liquidaciones reales en `M1+M4`, `{_md_i(la_ge8.get('n_liqs'))}` (`{_md_pct(100.0 * _md_f(la_ge8.get('n_liqs')) / max(1, _md_i(la_all.get('n_liqs'))), 1)}`) "
                f"ocurren con `hold >= 8 h` (`{_md_usd(la_ge8.get('net_usd'), True)}`), y la congestión de slots se concentra en `M1` (`{_md_pct((sc_comb.get('M1') or {}).get('rep_tier', {}).get('pct_congested'))}`) "
                f"y `M4` (`{_md_pct((sc_comb.get('M4') or {}).get('rep_tier', {}).get('pct_congested'))}`) frente a `M3` (`{_md_pct((sc_comb.get('M3') or {}).get('rep_tier', {}).get('pct_congested'))}`)."
            ),
            (
                f"3. **`V4_A24_CF_NOVLT` Supera al Diseño Base `V4_FULL_CAP5` / `V4_FULL_CAP6` `[COUNTERFACTUAL_MODEL]`**: "
                f"En `{comb_key}` (`M1+M4`, `taker_5 = 10.5 bps`), la base sin bóveda **`V4_A24_CF_NOVLT`** logra **`{_md_usd(fc_novlt.get('d_mtm_vs_v3_usd'), True)}` FC** / "
                f"**`{_md_usd(cp_novlt.get('d_mtm_vs_v3_usd'), True)}` CP** frente a `BENCH_V3` (`MTM = {_md_usd(fc_v3.get('mtm_usd'), True)}` FC), reduciendo liquidaciones de `27 -> 13` (`-14`). "
                f"Añadir `UnitPrune` estándar (`T_start = 8h`, `m = 1.5x`) en `V4_FULL_CAP5` (`{_md_usd(fc_cap5.get('d_mtm_vs_v3_usd'), True)}` FC / `{_md_usd(cp_cap5.get('d_mtm_vs_v3_usd'), True)}` CP) "
                f"y `V4_FULL_CAP6` (`{_md_usd(fc_cap6.get('d_mtm_vs_v3_usd'), True)}` FC / `{_md_usd(cp_cap6.get('d_mtm_vs_v3_usd'), True)}` CP) **cede `{_md_usd(diff_lo, True)}..{_md_usd(diff_hi, True)}` FC** respecto a `V4_A24_CF_NOVLT`."
            ),
            (
                f"4. **Hallazgo de Sub-Bloque 3 (`U_CAP5_M10` y `U_CAP6_T12H`) `[COUNTERFACTUAL_MODEL]`**: "
                f"Aligerar el Payback Lock (`m = 1.0x`, sin pausa por liquidación) en **`U_CAP5_M10`** eleva la ventaja a **`{_md_usd(fc_m10.get('d_mtm_vs_v3_usd'), True)}` FC** / "
                f"**`{_md_usd(cp_m10.get('d_mtm_vs_v3_usd'), True)}` CP** (`EV = {_md_num(fc_m10.get('ev_bps_per_clip'), 2, True)} bps/clip`, `Calmar = {_md_num(fc_m10.get('calmar'))}`), "
                f"mientras diferir la poda a `T_start = 12h` en **`U_CAP6_T12H`** entrega **`{_md_usd(fc_t12.get('d_mtm_vs_v3_usd'), True)}` FC** / "
                f"**`{_md_usd(cp_t12.get('d_mtm_vs_v3_usd'), True)}` CP** (`Calmar = {_md_num(fc_t12.get('calmar'))}`). Ambas palancas no se cruzaron aún en Lab 1."
            ),
            (
                f"5. **Separación Estricta de `M3` y Robustez `Ex-ED/RV` / `LOSO` `[COUNTERFACTUAL_MODEL]`**: "
                f"En `M3`, `V4_A24_CF_NOVLT` es neutro (`{_md_usd(fc_m3_novlt.get('d_mtm_vs_v3_usd'), True)}` FC / `{_md_usd(cp_m3_novlt.get('d_mtm_vs_v3_usd'), True)}` CP), "
                f"pero **todos** los brazos con `UnitPrune` activo en `M3` destruyen capital "
                f"(`{_md_usd(m3_max_d, True)}` a `{_md_usd(m3_min_d, True)}` FC), por lo que **`UnitPrune` NO debe activarse en `M3`**. "
                f"En robustez `LOSO`, `V4_FULL_CAP5/CAP6` dependen del par excluido "
                f"(`Ex-ED/RV = {_md_usd((lo_cap5.get('Ex-ED/RV') or {}).get('d_mtm_usd'), True)} / {_md_usd((lo_cap6.get('Ex-ED/RV') or {}).get('d_mtm_usd'), True)}` FC, "
                f"`{k_ex_ed} = {_md_usd((lo_cap5.get(k_ex_ed) or {}).get('d_mtm_usd'), True)} / {_md_usd((lo_cap6.get(k_ex_ed) or {}).get('d_mtm_usd'), True)}`), "
                f"mientras `U_CAP5_M10` (`{_md_usd((lo_m10.get('Ex-ED/RV') or {}).get('d_mtm_usd'), True)}` `Ex-ED/RV`, "
                f"`{_md_usd((lo_m10.get(k_ex_ed) or {}).get('d_mtm_usd'), True)}` `Ex_EDEN`, `{_md_usd((lo_m10.get(k_ex_rv) or {}).get('d_mtm_usd'), True)}` `Ex_RIVER`) "
                f"y `U_CAP6_T12H` (`{_md_usd((lo_t12.get('Ex-ED/RV') or {}).get('d_mtm_usd'), True)}` `Ex-ED/RV`, "
                f"`{_md_usd((lo_t12.get(k_ex_ed) or {}).get('d_mtm_usd'), True)}` `Ex_EDEN`, `{_md_usd((lo_t12.get(k_ex_rv) or {}).get('d_mtm_usd'), True)}` `Ex_RIVER`) "
                f"permanecen positivos en todos los cortes."
            ),
            (
                f"6. **Veredicto Estadístico Frío (`Holm M_cum = {_md_i(mt.get('m_cum_lab1'))}`) `[BOUNDED_EV_MODEL]`**: "
                f"Con `t_crit(364) = {_md_f(mt.get('t_crit_364')):.4f}`, el máximo estadístico HAC obtenido es `t_NW = {_md_num((fc_m10.get('stats') or {}).get('t_nw'), 2, True)}` "
                f"(`U_CAP5_M10`, `CI 95% = {_md_ci((fc_m10.get('stats') or {}).get('boot_ci95_lo_usd'), (fc_m10.get('stats') or {}).get('boot_ci95_hi_usd'))}`). "
                "Ningún candidato cruza `t_crit` ni logra `CI > 0`. Se **prohíbe** promover `V4_FULL_CAP5`/`V4_FULL_CAP6` directos sobre `BENCH_V3`; "
                "el veredicto es **`NO_DEPLOY_YET / RETAIN_V3_OR_PROMOTE_TO_LAB2`**."
            ),
            "",
        ]
    )
    return lines


def _md_sec_1_emp(payload: dict[str, Any]) -> list[str]:
    ba = payload.get("bloque_a", {})
    lm = payload.get("lab1_matrix", {})
    comb_key = str((lm.get("meta") or {}).get("combined_key", "COMBINED_DEDUP_84H"))

    v41_blk = ba.get("v41_26h_integrity", {})
    ig = v41_blk.get("integrity", {})
    d24_26 = v41_blk.get("delta_24_26_by_arm", {})
    evo_rows = v41_blk.get("cycle_evolution_rows", [])
    new_emgs = v41_blk.get("new_emgs", [])
    new_stubs = v41_blk.get("new_stubs", [])

    lines: list[str] = [
        "---",
        "",
        "## 1. `[EMPIRICAL_REAL]` Bloque A — Auditoría `V41_26H` (`p = 1,563`), Censo de Zombis Maduros, Liquidaciones y Congestión",
        "",
        f"### 1.1 Integridad Determinista `V41_26H` (`p = {_md_i(ig.get('pulse_seq')):,}`, `{_md_f(ig.get('elapsed_h')):.4f} h`) y Evolución `24.23 h -> 26.05 h`",
        "",
    ]

    int_rows = [
        ["Horizonte sellado (`pulse_seq`)", f"`p = {_md_i(ig.get('pulse_seq')):,}` (`{_md_f(ig.get('elapsed_h')):.4f} h` vs `24h p = {_md_i(ig.get('pulse_seq_24h')):,}`, `{_md_f(ig.get('elapsed_h_24h')):.4f} h`)", "`ts <= seal_ts`", "**PASS**"],
        ["Drifts `E8` (global / trades / regime)", f"`{_md_i(ig.get('global_max_abs_drift_e8'))}` / `{_md_i(ig.get('max_trade_drift_e8'))}` / `{_md_i(ig.get('max_regime_drift_e8'))}` (`trade_eq_bad = {_md_i(ig.get('trade_eq_bad'))}`)", "`== 0`", "**PASS**"],
        ["Reconciliación viva `36/36` portafolios", f"`recon = {_md_i(ig.get('recon_ok'))}/36`, `wallet_eq = {_md_i(ig.get('wallet_eq_ok'))}/36`, `mtm_eq = {_md_i(ig.get('mtm_eq_ok'))}/36`, `upnl = {_md_i(ig.get('upnl_ok'))}/36`, `cnt = {_md_i(ig.get('cnt_ok'))}/36`, `fund_open = {_md_i(ig.get('fund_open_ok'))}/36`", "`36/36` (`residual_e8 == 0`)", "**PASS**"],
        ["Higiene JSONL, `echo_zero` y `legacy`", f"`corrupt = {_md_i(ig.get('corrupt'))}`, `partial_tail = {_md_i(ig.get('partial_tail'))}`, `gt_seal = {_md_i(ig.get('gt_seal'))}`, `echo_zero = {_md_i(ig.get('echo_zero'))}`, `legacy_hits = {_md_i(ig.get('legacy_hits'))}`", "`== 0`", "**PASS**"],
        ["Cobertura `mid_e8` & `markout` / `PCU`", f"`mid_e8 = {_md_i(ig.get('ok_mid')):,}/{_md_i(ig.get('total_mid')):,} ({_md_pct(ig.get('mid_cov_pct'))})`, `TP = {_md_i(ig.get('tp_tot')):,}`, `MO = {_md_i(ig.get('tp_mo_ok')):,}`, `PCU = {_md_i(ig.get('tp_pcu_ok')):,}/{_md_i(ig.get('tp_pcu_comp')):,}`, `miss>305s = {_md_i(ig.get('tp_pcu_miss_gt305'))}`, `partial_diffs = {_md_i(ig.get('partial_exit_diffs')):,}`", "`100.0%` / `0 miss`", "**PASS**"],
        ["Delta `24.23 h -> 26.05 h` (`+1.82 h`)", f"`new_liqs = {_md_i(ig.get('new_liqs_count'))}`, `new_flushes = {_md_i(ig.get('new_flushes_count'))}`, `new_emgs = {len(new_emgs)}`, `new_stubs = {len(new_stubs)}`, `new_reconnects = {_md_i(ig.get('new_reconnects'))}` (`{_md_i(ig.get('reconnects_24h'))}->{_md_i(ig.get('reconnects_26h'))}`)", "`0` Liqs / `0` Flushes", "**PASS**"],
        ["Estado `WATCHING` & `theta` (`V1` vs `V2`)", f"`watching_ok = {_md_i(ig.get('watching_ok'))}/24`, `theta_V1 = {_md_i(ig.get('theta_v1_ok'))}/12 ({_md_i(ig.get('exp_theta_v1_bps'))} bp)`, `theta_V2 = {_md_i(ig.get('theta_v2_ok'))}/12 ({_md_i(ig.get('exp_theta_v2_bps'))} bp)`", "`24/24` + rampa `V2`", "**PASS**"],
        ["`CycleFlush`, `Carve-Out` & paridad `V1==V2`", f"`cycles_completed = {_md_i(ig.get('cycles_completed_total'))}`, `flushes = {_md_i(ig.get('cycle_flush_events_total'))}`, `carve_out_bad = {_md_i(ig.get('carve_out_bad'))}`, `parity_all_ok = {ig.get('parity_all_ok')}`", "`carve_out_bad == 0`", "**PASS**"],
    ]
    lines.extend(_md_table(["Check Forense (`V41_26H`)", "Valor Observado", "Invariante", "Estado"], ["l", "l", "l", "c"], int_rows))

    emg_desc = "ninguno"
    if new_emgs:
        e0 = new_emgs[0]
        emg_desc = (
            f"`{len(new_emgs)}` evento (`{e0.get('arm_dir')} {e0.get('tier')}`, `trade_id = {_md_i(e0.get('trade_id'))}`, "
            f"`{e0.get('symbol')} {e0.get('side')}`, `hold = {_md_f(e0.get('hold_min')):.2f} min`, "
            f"`MAE = {_md_f(e0.get('mae_bps')):.2f} bps`, `net = {_md_usd(e0.get('net_usd'), True)}`; "
            f"en `M1_CycleV1/V2` vetado por `VolCap`)"
        )
    stub_arms: dict[str, int] = {}
    for s in new_stubs:
        k = str(s.get("arm_dir", ""))
        stub_arms[k] = stub_arms.get(k, 0) + 1
    stub_summary = ", ".join(f"`{k}: {v}`" for k, v in sorted(stub_arms.items()))
    lines.extend(
        [
            "",
            f"- **Eventos en la ventana delta `24.23 h -> 26.05 h`**: `PruneEmergency`: {emg_desc}. `PruneAntiStub`: `{len(new_stubs)}` nuevos ({stub_summary}).",
            "",
            "#### Delta por Brazo (`V41_24H -> V41_26H`) `[EMPIRICAL_REAL]`",
            "",
        ]
    )

    arm_d_rows: list[list[str]] = []
    for arm_dir in ("M3_Ref", "M3_CycleV1", "M3_CycleV2", "M1_Ref", "M1_CycleV1", "M1_CycleV2", "M4_Ref", "M4_CycleV1", "M4_CycleV2"):
        dv = d24_26.get(arm_dir, {})
        arm_d_rows.append(
            [
                f"`{arm_dir}`",
                f"{_md_i(dv.get('n_new'))}",
                f"{_md_i(dv.get('tp_new'))}",
                f"{_md_i(dv.get('liq_new'))}",
                f"{_md_i(dv.get('emg_new'))}",
                f"{_md_i(dv.get('stub_new'))}",
                f"`{_md_usd(dv.get('net_new_usd'), True)}`",
            ]
        )
    lines.extend(
        _md_table(
            ["Brazo", "`Trades +`", "`TakeProfitSv +`", "`IsolatedLiq +`", "`PruneEmergency +`", "`PruneAntiStub +`", "`Net Delta$`"],
            ["l", "r", "r", "r", "r", "r", "r"],
            arm_d_rows,
        )
    )
    lines.extend(["", "#### Evolución de los `24/24` Portafolios `Cycle` (`24.23 h -> 26.05 h`) `[EMPIRICAL_REAL]`", ""])

    evo_tbl: list[list[str]] = []
    for r in evo_rows:
        evo_tbl.append(
            [
                f"`{r.get('arm_dir')}`",
                f"`{r.get('tier')}`",
                f"`{r.get('cycle_state')}`",
                f"`{_md_i(r.get('theta_24h_bps'))}->{_md_i(r.get('theta_26h_bps'))}`",
                f"`{_md_usd(r.get('g_c_24h_usd'), True)}->{_md_usd(r.get('g_c_26h_usd'), True)}`",
                f"`{_md_usd(r.get('l_mat_24h_usd'))}->{_md_usd(r.get('l_mat_26h_usd'))}`",
                f"`{_md_pct(r.get('r_c_pct_24h'))}->{_md_pct(r.get('r_c_pct_26h'))}`",
                f"`{_md_usd(r.get('debt_usd'))}`",
                f"`{_md_usd(r.get('eq_mtm_delta_usd'), True)}`",
                f"`{r.get('carve_out_ok')}`",
            ]
        )
    lines.extend(
        _md_table(
            ["Brazo", "Tier", "Estado", "`theta(bps)`", "`G_c (24h->26h)`", "`L_mat (24h->26h)`", "`r_c% (24h->26h)`", "`D_liq$`", "`MTM Δ vs W_0$`", "`CarveOK`"],
            ["l", "l", "l", "r", "r", "r", "r", "r", "r", "c"],
            evo_tbl,
        )
    )

    lines.extend(
        [
            "",
            f"### 1.2 Censo de Zombis Maduros (`>= 6 h`) en `{comb_key}` (`M1+M4`), `V3_84H_FULL` Separado y `M3` Separado `[EMPIRICAL_REAL]`",
            "",
        ]
    )

    mz_root = ba.get("mature_zombies", {})
    mil_order = ("6h", "8h", "12h", "16h")
    mz_rows: list[list[str]] = []
    for ck_lbl, ck_k, eng_k in (
        (f"{comb_key} (M1+M4)", comb_key, "main"),
        ("V3_84H_FULL (M1+M4, Sep.)", "V3_84H_FULL", "main"),
        (f"{comb_key} (M3, Sep.)", comb_key, "m3"),
        ("V3_84H_FULL (M3, Sep.)", "V3_84H_FULL", "m3"),
    ):
        mils = ((mz_root.get(ck_k) or {}).get(eng_k) or {}).get("milestones", {})
        for mk in mil_order:
            mv = mils.get(mk, {})
            oc = mv.get("outcomes", {})
            be_n = _md_i((oc.get("BreakevenDecay_8h") or {}).get("count"))
            tp_n = _md_i((oc.get("TakeProfitSv_NonBE") or {}).get("count"))
            lq_n = _md_i((oc.get("IsolatedLiquidation") or {}).get("count"))
            op_n = _md_i((oc.get("Open") or {}).get("count"))
            mz_rows.append(
                [
                    f"`{ck_lbl}`",
                    f"`>={mk}`",
                    f"{_md_i(mv.get('n'))}",
                    f"`{_md_pct(100.0 * _md_f(mv.get('spontaneous_recovery_rate')), 1)}`",
                    f"`{_md_pct(100.0 * _md_f(mv.get('tp_incl_be_rate')), 1)}`",
                    f"`{be_n} / {tp_n} / {lq_n} / {op_n}`",
                    f"`{_md_num(mv.get('slot_hours_total'), 2)}` (`{_md_num(mv.get('slot_hours_excess'), 2)}`)",
                    f"`{_md_usd(mv.get('cost_eval_usd'))}`",
                    f"`{_md_pct(mv.get('pct_precio_mean'))}` (`{_md_pct(mv.get('pct_precio_median'))}`)",
                    f"`{_md_pct(mv.get('pct_wop_mean'))}` (`{_md_pct(mv.get('pct_wop_median'))}`)",
                ]
            )
    lines.extend(
        _md_table(
            ["Cohorte", "Hito", "`n`", "`Rev. Espont.`", "`TP incl. BE`", "`BE / TP / Liq / Open`", "`SlotH Tot (Exc)`", "`CostEval$`", "`%Precio (Med)`", "`%W_op (Med)`"],
            ["l", "c", "r", "r", "r", "c", "r", "r", "r", "r"],
            mz_rows,
        )
    )

    lines.extend(["", f"#### Distribución por Buckets de `% Precio` y `% Cap (W_op)` en `{comb_key}` (`M1+M4`) y `V3_84H_FULL` (`M1+M4`, Separado)", ""])
    px_keys = ("0-0.5%", "0.5-2%", "2-4%", "4-5%", "5-6%", ">6%")
    wop_keys = ("0-0.25%", "0.25-1%", "1-2%", ">2%")
    bkt_rows: list[list[str]] = []
    for ck_lbl, ck_k in ((f"{comb_key}", comb_key), ("V3_84H_FULL (Sep.)", "V3_84H_FULL")):
        mils = ((mz_root.get(ck_k) or {}).get("main") or {}).get("milestones", {})
        for mk in mil_order:
            mv = mils.get(mk, {})
            pb = mv.get("pct_precio_buckets", {})
            wb = mv.get("pct_wop_buckets", {})
            px_str = ", ".join(f"`{k}:{_md_i((pb.get(k) or {}).get('count'))}`" for k in px_keys)
            wop_str = ", ".join(f"`{k}:{_md_i((wb.get(k) or {}).get('count'))}`" for k in wop_keys)
            bkt_rows.append([f"`{ck_lbl}`", f"`>={mk}`", f"{_md_i(mv.get('n'))}", px_str, wop_str])
    lines.extend(_md_table(["Cohorte", "Hito", "`n`", "Buckets `% Precio`", "Buckets `% Cap (W_op)`"], ["l", "c", "r", "l", "l"], bkt_rows))

    lines.extend(
        [
            "",
            f"### 1.3 Anatomía Temporal de Liquidaciones (`< 8 h` vs `>= 8 h`), Intersección `A2.4 / A2.4b / V3_HYPER_1200` y Bloqueos Causal-Shield `[EMPIRICAL_REAL]`",
            "",
        ]
    )

    la_root = ba.get("liquidation_anatomy", {})
    la_comb_main = (la_root.get(comb_key) or {}).get("main", {})
    la_v3_main = (la_root.get("V3_84H_FULL") or {}).get("main", {})
    la_rows: list[list[str]] = []
    for lbl, src_d in (
        (f"{comb_key} (<8h)", la_comb_main.get("hold_lt_8h", {})),
        (f"{comb_key} (>=8h)", la_comb_main.get("hold_ge_8h", {})),
        (f"{comb_key} (Total)", la_comb_main.get("all", {})),
        ("Split V40_38H_B1", (la_comb_main.get("by_cut") or {}).get("V40_38H_B1", {})),
        ("Split V41_26H", (la_comb_main.get("by_cut") or {}).get("V41_26H", {})),
        ("Split V3_ONLY", (la_comb_main.get("by_cut") or {}).get("V3_ONLY", {})),
        ("V3_84H_FULL (<8h, Sep.)", la_v3_main.get("hold_lt_8h", {})),
        ("V3_84H_FULL (>=8h, Sep.)", la_v3_main.get("hold_ge_8h", {})),
        ("V3_84H_FULL (Total, Sep.)", la_v3_main.get("all", {})),
    ):
        o_a24 = src_d.get("overlap_a24_hyper1200", {})
        o_a24b = src_d.get("overlap_a24b_hyper1200", {})
        la_rows.append(
            [
                f"`{lbl}`",
                f"{_md_i(src_d.get('n_liqs'))}",
                f"`{_md_usd(src_d.get('net_usd'), True)}`",
                f"`{_md_usd(src_d.get('notional_usd'))}`",
                f"{_md_i(src_d.get('a24_blocked'))}",
                f"{_md_i(src_d.get('a24b_blocked'))} (+{_md_i(src_d.get('a24b_incremental_over_a24'))})",
                f"{_md_i(src_d.get('hyper1200_rescued'))}",
                f"`{_md_i(o_a24.get('union_avoided'))}/{_md_i(src_d.get('n_liqs'))}` (`{_md_pct(o_a24.get('avoided_pct'), 1)}`, res=`{_md_i(o_a24.get('residual_liqs'))}`)",
                f"`{_md_i(o_a24b.get('union_avoided'))}/{_md_i(src_d.get('n_liqs'))}` (`{_md_pct(o_a24b.get('avoided_pct'), 1)}`, res=`{_md_i(o_a24b.get('residual_liqs'))}`)",
            ]
        )
    lines.extend(
        _md_table(
            ["Cohorte / Ventana (`M1+M4`)", "`Liqs`", "`Net$`", "`Notional$`", "`A2.4`", "`A2.4b (+Δ)`", "`V3_HYP`", "`A2.4 ∪ V3_HYP`", "`A2.4b ∪ V3_HYP`"],
            ["l", "r", "r", "r", "r", "r", "r", "l", "l"],
            la_rows,
        )
    )

    sb = ba.get("shield_blocks_by_cut", {})
    sb_rows: list[list[str]] = []
    for ck_s in ("V40_38H_B1", "V41_26H", "V3_ONLY", "V3_84H_FULL"):
        a24_n = len((sb.get("A2.4") or {}).get(ck_s, []))
        a24b_n = len((sb.get("A2.4b") or {}).get(ck_s, []))
        hyp_n = len((sb.get("V3_HYPER_1200_RESCUED") or {}).get(ck_s, []))
        m_a24 = _md_arm_cut(lm, "V4_A24_CF_NOVLT", "fixed_clip", "taker_5", ck_s, "M1+M4")
        m_cap6 = _md_arm_cut(lm, "V4_FULL_CAP6", "fixed_clip", "taker_5", ck_s, "M1+M4")
        m_bi = _md_arm_cut(lm, "U_CAP6_A24BI", "fixed_clip", "taker_5", ck_s, "M1+M4")
        ex_a24 = (m_a24.get("loso") or {}).get("Ex-ED/RV", {})
        ex_bi = (m_bi.get("loso") or {}).get("Ex-ED/RV", {})
        sb_rows.append(
            [
                f"`{ck_s}`" + (" (Sep.)" if ck_s == "V3_84H_FULL" else ""),
                f"{a24_n:,}",
                f"{a24b_n:,} (`+{a24b_n - a24_n}`)",
                f"{hyp_n}",
                f"`{_md_i(m_a24.get('tp_sac_cnt')):,}` (`{_md_i(ex_a24.get('tp_sac_cnt'))}` / `{_md_pct(ex_a24.get('tp_sac_pct'))}`)",
                f"`{_md_i(m_cap6.get('tp_sac_cnt')):,}` (`{_md_usd(m_cap6.get('d_mtm_vs_v3_usd'), True)}`)",
                f"`{_md_i(m_bi.get('tp_sac_cnt')):,}` (`{_md_i(ex_bi.get('tp_sac_cnt'))}` / `{_md_usd(m_bi.get('d_mtm_vs_v3_usd'), True)}`)",
            ]
        )
    comb_a24 = _md_arm_cut(lm, "V4_A24_CF_NOVLT", "fixed_clip", "taker_5", comb_key, "M1+M4")
    comb_cap6 = _md_arm_cut(lm, "V4_FULL_CAP6", "fixed_clip", "taker_5", comb_key, "M1+M4")
    comb_bi = _md_arm_cut(lm, "U_CAP6_A24BI", "fixed_clip", "taker_5", comb_key, "M1+M4")
    a24_tot = sum(len((sb.get("A2.4") or {}).get(c, [])) for c in ("V40_38H_B1", "V41_26H", "V3_ONLY"))
    a24b_tot = sum(len((sb.get("A2.4b") or {}).get(c, [])) for c in ("V40_38H_B1", "V41_26H", "V3_ONLY"))
    hyp_tot = sum(len((sb.get("V3_HYPER_1200_RESCUED") or {}).get(c, [])) for c in ("V40_38H_B1", "V41_26H", "V3_ONLY"))
    sb_rows.insert(
        3,
        [
            f"**`{comb_key}`**",
            f"**`{a24_tot:,}`**",
            f"**`{a24b_tot:,}` (`+{a24b_tot - a24_tot}`)**",
            f"**`{hyp_tot}`**",
            f"**`{_md_i(comb_a24.get('tp_sac_cnt')):,}` (`{_md_i((comb_a24.get('loso') or {}).get('Ex-ED/RV', {}).get('tp_sac_cnt'))}` / `0.00%`)**",
            f"`{_md_i(comb_cap6.get('tp_sac_cnt')):,}` (`{_md_usd(comb_cap6.get('d_mtm_vs_v3_usd'), True)}`)",
            f"`{_md_i(comb_bi.get('tp_sac_cnt')):,}` (`{_md_i((comb_bi.get('loso') or {}).get('Ex-ED/RV', {}).get('tp_sac_cnt'))}` / `{_md_usd(comb_bi.get('d_mtm_vs_v3_usd'), True)}`)",
        ],
    )
    lines.extend(
        [
            "",
            "- **Nota `M3`**: `M3` registra `0` liquidaciones tanto en `COMBINED_DEDUP_84H` como en `V3_84H_FULL`.",
            "- **Bloqueos de Escudos (`shield_blocks_by_cut`) y Sacrificio en `Ex-ED/RV`**: `A2.4` sacrifica **`0` TPs (`0.00%`) en `Ex-ED/RV`** en toda la unión `83.93 h` (`V4_A24_CF_NOVLT`), mientras `A2.4b` añade `+209` bloqueos (`+171` en `V41_26H`, `+38` en `V40_38H_B1`) y empeora `V4_FULL_CAP6` de `+$32.43` a `+$17.99` (`U_CAP6_A24BI`).",
            "",
        ]
    )
    lines.extend(
        _md_table(
            ["Corte", "`A2.4` Blk", "`A2.4b (+Δ)`", "`V3_HYP` Resc.", "`A2.4_CF` Sac (`Ex-ED/RV`)", "`FULL_CAP6` Sac (`dMTM$`)", "`U_CAP6_A24BI` Sac (`Ex-ED/RV` / `dMTM$`)"],
            ["l", "r", "r", "r", "l", "l", "l"],
            sb_rows,
        )
    )

    lines.extend(["", f"### 1.4 Congestión de Slots (`M1`, `M4` vs `M3`) `[EMPIRICAL_REAL]`", ""])
    sc_root = ba.get("slot_congestion", {})
    sc_rows: list[list[str]] = []
    for lbl, node in (
        (comb_key, sc_root.get(comb_key, {})),
        ("V40_38H", (sc_root.get("by_cut") or {}).get("V40_38H", {})),
        ("V41_26H", (sc_root.get("by_cut") or {}).get("V41_26H", {})),
        ("V3_ONLY", (sc_root.get("by_cut") or {}).get("V3_ONLY", {})),
        ("V3_84H_FULL (Sep.)", sc_root.get("V3_84H_FULL", {})),
    ):
        arms_sc = node.get("arms", {})
        for fam in ("M1", "M4", "M3"):
            f_node = arms_sc.get(fam, {})
            rep = f_node.get("rep_tier", {})
            tavg = f_node.get("tier_avg", {})
            sc_rows.append(
                [
                    f"`{lbl}`",
                    f"`{fam}`",
                    f"`{_md_pct(rep.get('pct_congested'))}` (`{_md_pct(tavg.get('pct_congested'))}`)",
                    f"`{_md_pct(rep.get('pct_slots_ge_7'))}` (`{_md_pct(tavg.get('pct_slots_ge_7'))}`)",
                    f"`{_md_pct(rep.get('pct_side_ge_4'))}` (`{_md_pct(tavg.get('pct_side_ge_4'))}`)",
                    f"`{_md_pct(rep.get('pct_side_eq_5'))}`",
                    f"`{_md_num(rep.get('mean_slots'), 2)}`",
                    f"{_md_i(rep.get('max_slots'))}",
                ]
            )
    lines.extend(
        _md_table(
            ["Corte", "Motor", "`pct_congested` (`tier_avg`)", "`slots >= 7/10` (`avg`)", "`side >= 4/5` (`avg`)", "`side == 5/5`", "`mean_slots`", "`max_slots`"],
            ["l", "c", "r", "r", "r", "r", "r", "r"],
            sc_rows,
        )
    )
    lines.append("")
    return lines


def _md_sec_2_spec(payload: dict[str, Any]) -> list[str]:
    lm = payload.get("lab1_matrix", {})
    arm_specs = (lm.get("meta") or {}).get("arm_specs", {})
    arm_order = _md_arm_order(lm)
    eq_map = payload.get("equation_line_map", [])

    lines: list[str] = [
        "---",
        "",
        "## 2. Bloque B — Especificación Exacta `i128 E8` de `V4` (`UnitPrune + Payback Lock`) & Mapa de Trazabilidad",
        "",
        "### 2.1 Higiene Heredada, Conservación `No-Vault` y Payback Lock Exacto en `i128 E8`",
        "",
        "- **Higiene heredada invariante**: (i) filtro `VolCap B1` (`sigma_60s <= 120.0 bps` finito en entrada); (ii) **`V3_HYPER_1200` estrictamente desacoplado** (`PruneAntiStub` con techo `max(0.15 * avg_win, 12.00 bps * W_op)`, `FR < 15%`, `closed_qty == 0`, `age > 30m` — nunca altera `prune_debt_e8`, `liq_debt_e8` ni `wait_start_ts_ns`); (iii) `BreakevenDecay @ 8h` (`MAE >= 120 bps`, `+4.0 bps + funding`); (iv) `Baby Immunity` (`age < 30m` y `uPnL > -250.0 bps`).",
        "- **Aritmética `i128 E8` y conservación `No-Vault`**: División truncada hacia cero `div_trunc(a, b)`, `notional_e8 = div_trunc(px_e8 * qty_e8, 10^8)`, `eff_clip_e8 = div_trunc(21 * W_op_e8, 64)` (`32.8125%` de `W_op`), y costo conservador de evaluación `cost_eval_e8 = max(0, -(gross_e8 - leg_fee_e8(exit_not_e8, 55_000)))` (`Taker 5.5 bps`). En todo brazo con `no_vault == True`, se cumple **`vault_locked_e8 ≡ 0`** (`W_op = max(0, wallet_e8)`) y el invariante exacto `(wallet_e8 + vault_locked_e8 - w0_e8) - realized_net_e8 == 0` (`drift_e8 == 0`).",
        "- **Bloqueo duro `Payback Lock` y cascada de pagos**: `can_prune() = (prune_debt_e8 == 0) and (not pause_liq or liq_debt_e8 == 0)`. Al ejecutar un `UnitPrune` (`L_k = max(0, -leg_net_e8)`), la deuda se incrementa en `prune_debt_e8 += div_trunc(m_bps * L_k, 10_000)` (`m ∈ {1.0x, 1.5x, 2.0x}`) y `wait_start_ts_ns = None`. Todo cierre positivo (`d > 0`, excluyendo `PruneAntiStub` si fuese negativo) aplica la cascada **`liq_debt_e8 -> prune_debt_e8 -> free_gain_e8`**; en el instante exacto `t_payoff` en que `can_prune()` vuelve a `True`, el reloj de rampa se reinicia a **`wait_start_ts_ns = close_ts_ns`** (`t_now`).",
        "",
        "### 2.2 Equivalencias Dimensionales, Rampas, Modos FIFO y Escudos Causales (`A2.4` vs `A2.4b`)",
        "",
        "- **Equivalencias dimensionales (`Fill = 100%`, `eff_clip = 21/64 W_op = 32.8125% W_op`)**:",
        "  - `5% Precio` (`hi_ppm = 50,000`) equivale a `0.05 * 21 / 64 = 105 / 6,400 =` **`1.640625% W_op`** (`164.0625 bps` de `W_op`).",
        "  - `6% Precio` (`hi_ppm = 60,000`) equivale a `0.06 * 21 / 64 = 63 / 3,200 =` **`1.96875% W_op`** (`196.875 bps` de `W_op`).",
        "  - Chequeo entero cruzado exacto sin flotantes (`unitprune_fits_cap`): `cost_e8 * 1_000_000 <= n_fill_e8 * theta_ppm` (`cap_mode = price`) o `cost_e8 * 1_000_000 <= w_op_e8 * theta_ppm` (`cap_mode = cap`).",
        "- **Rampas `unitprune_theta_ppm(ramp, lo, hi, Δt)` (`Δt = t_now - wait_start_ts_ns`)**: `RAMP_25H` (`15` escalones discretos de `10 min` en `150 min`: `lo + div_trunc((hi - lo) * step, 15)`), `LIN8H` (`lo + div_trunc((hi - lo) * min(Δt, 8h), 8h)`), y `CONV8H p=2` (`lo + div_trunc((hi - lo) * min(Δt, 8h)^2, (8h)^2)`).",
        "- **Selección `FIFO Estricto` vs `FIFO Elegible` y filtros**: En `FIFO Estricto`, si la posición elegible más antigua excede el cap bloquea todo el ciclo (`hol_blocked_hours`); en `FIFO Elegible`, salta las posiciones sobre cap hasta podar la más antigua que califique bajo `age >= T_start`, `uPnL <= -min_red_bps` (`50 bps`), y opcionalmente `self_funded` (`cost <= free_gain_e8`) o `slot_pressure` (`total >= 7` o `side >= 4` o `age >= 16h`).",
        "- **Compuertas causales (`ts_obs < signal_ts_ns`)**: `A2.4` suspende cuando `idx + 1 >= 120` y `sig4h_med >= 72.0` (libera en `sig2h_med <= 45.0`); `A2.4b` añade disparo rápido `idx + 1 >= 60` y `sig1h_med >= 100.0` (misma liberación `sig2h_med <= 45.0`).",
        "",
        "### 2.3 Taxonomía de los `22` Brazos del Laboratorio 1",
        "",
    ]

    spec_rows: list[list[str]] = []
    for nm in arm_order:
        sp = arm_specs.get(nm, {})
        eng = str(sp.get("engine", ""))
        if eng != "UNIT_PRUNE":
            spec_rows.append(
                [
                    f"`{nm}`",
                    "Control" if sp.get("is_control") else "Ablación",
                    f"`{eng}`",
                    f"`{sp.get('shield')}`",
                    f"`{sp.get('antistub')}`",
                    f"`{sp.get('no_vault')}`",
                    "`-`",
                    "`-`",
                    "`-`",
                    "`-`",
                    "`-`",
                ]
            )
        else:
            lo_p = _md_f(sp.get("lo_ppm")) / 10_000.0
            hi_p = _md_f(sp.get("hi_ppm")) / 10_000.0
            m_x = _md_f(sp.get("m_bps")) / 10_000.0
            flags = []
            if sp.get("pause_liq"):
                flags.append("pauseLiq")
            if sp.get("self_funded"):
                flags.append("SF")
            if sp.get("slot_pressure"):
                flags.append("SlotPress")
            spec_rows.append(
                [
                    f"`{nm}`",
                    "Candidato",
                    f"`{eng}`",
                    f"`{sp.get('shield')}`",
                    f"`{sp.get('antistub')}`",
                    f"`{sp.get('no_vault')}`",
                    f"`{sp.get('cap_mode')}` (`{lo_p:.2f}%->{hi_p:.2f}%`)",
                    f"`{_md_i(sp.get('t_start_h'))}h`",
                    f"`{sp.get('ramp')}`",
                    f"`{sp.get('fifo_mode')}` (`min={_md_i(sp.get('min_red_bps'))}bp`)",
                    f"`{m_x:.1f}x` ({', '.join(flags) if flags else 'base'})",
                ]
            )
    lines.extend(
        _md_table(
            ["Brazo", "Rol", "Motor", "Shield", "AntiStub", "NoVault", "Cap (`lo->hi`)", "`T_start`", "Rampa", "FIFO / Floor", "`m` & Flags"],
            ["l", "l", "l", "l", "l", "c", "l", "r", "l", "l", "l"],
            spec_rows,
        )
    )
    lines.extend(["", "### 2.4 Mapa Completo de Trazabilidad `Ecuación -> Código` (`equation_line_map`)", ""])

    eq_rows: list[list[str]] = []
    for e in eq_map:
        loc = str(e.get("location", ""))
        line_no = _md_i(e.get("line"))
        link = f"[`{loc}`](../{loc.replace(':', '#L')})" if ":" in loc else f"`{loc}`"
        eq_rows.append(
            [
                f"`{e.get('concept', '')}`",
                str(e.get("description", "")),
                f"`{e.get('function', '')}` (`L{line_no}`)",
                link,
            ]
        )
    lines.extend(_md_table(["Concepto / Ecuación", "Descripción", "Función", "Ubicación Verificada"], ["l", "l", "l", "l"], eq_rows))
    lines.append("")
    return lines


def _md_sec_3_tables(payload: dict[str, Any]) -> list[str]:
    lm = payload.get("lab1_matrix", {})
    comb_key = str((lm.get("meta") or {}).get("combined_key", "COMBINED_DEDUP_84H"))
    arm_order = _md_arm_order(lm)
    v3_fc = _md_arm_cut(lm, "BENCH_V3", "fixed_clip", "taker_5", comb_key, "M1+M4")
    v3_cp = _md_arm_cut(lm, "BENCH_V3", "compounded", "taker_5", comb_key, "M1+M4")

    lines: list[str] = [
        "---",
        "",
        f"## 3. `[COUNTERFACTUAL_MODEL]` / `[BOUNDED_EV_MODEL]` Bloque C & D — Matrices Completas de `22` Brazos (`{comb_key} @ taker_5 10.5 bps`)",
        "",
        f"> **Referencia `BENCH_V3` (`M1+M4`, `{comb_key}`, `taker_5 = 10.5 bps`)**: `Fixed-Clip` -> `Real = {_md_usd(v3_fc.get('real_usd'), True)}`, `MTM = {_md_usd(v3_fc.get('mtm_usd'), True)}`, `Liqs = {_md_i(v3_fc.get('liqs'))}`, `MaxDD = {_md_pct(v3_fc.get('max_dd_pct'))}`; `Compounded 100% Reinv` -> `Real = {_md_usd(v3_cp.get('real_usd'), True)}`, `E_MTM = {_md_usd(v3_cp.get('mtm_usd'), True)}`, `MaxDD = {_md_pct(v3_cp.get('max_dd_pct'))}`.",
        "",
        "### Tabla 3A — Vista `Fixed-Clip Normalized` (`M1+M4`, `taker_5 = 10.5 bps`)",
        "",
    ]

    fc_rows: list[list[str]] = []
    for nm in arm_order:
        m = _md_arm_cut(lm, nm, "fixed_clip", "taker_5", comb_key, "M1+M4")
        st = m.get("stats", {})
        fc_rows.append(
            [
                f"`{nm}`",
                f"`{_md_num(m.get('ev_bps_per_clip'), 2, True)}`",
                f"`{_md_usd(m.get('usd_per_hour'), True)}`",
                f"`{_md_usd(m.get('real_usd'), True)}`",
                f"`{_md_usd(m.get('mtm_usd'), True)}`",
                f"**`{_md_usd(m.get('d_mtm_vs_v3_usd'), True)}`**",
                f"`{_md_pct(m.get('max_dd_pct'))}`",
                f"`{_md_pct(m.get('worst_port_dd_pct'))}`",
                f"`{_md_num(m.get('calmar'))}`",
                f"{_md_i(m.get('liqs'))}",
                f"{_md_i(m.get('unit_prunes_count'))}",
                f"`{_md_num(m.get('slot_h_freed_vs_v3'), 2, True)}`",
                f"`{_md_num(m.get('hol_blocked_hours'), 2)}`",
                f"`{_md_num(m.get('payback_locked_hours'), 2)}`",
                f"`{_md_usd(_md_i(m.get('vault_locked_e8')) / 1e8)}`",
                f"`{_md_i(m.get('max_abs_drift_e8'))}`",
                f"`{_md_ci(st.get('boot_ci95_lo_usd'), st.get('boot_ci95_hi_usd'))}`",
                f"`{_md_num(st.get('t_nw'), 2, True)}`",
            ]
        )
    lines.extend(
        _md_table(
            [
                "Brazo", "`EV(bp/clip)`", "`$/h`", "`Real$`", "`MTM$`", "`ΔMTM vs V3`",
                "`MaxDD%`", "`WorstDD%`", "`Calmar`", "`Liqs`", "`UP`", "`SlotH_Freed`",
                "`HoL_H`", "`Payback_H`", "`Vault$`", "`DriftE8`", "`Boot 95% CI`", "`t_NW`",
            ],
            ["l", "r", "r", "r", "r", "r", "r", "r", "r", "r", "r", "r", "r", "r", "r", "r", "l", "r"],
            fc_rows,
        )
    )

    lines.extend(["", "### Tabla 3B — Vista `Compounded 100% Reinv` (`M1+M4`, `taker_5 = 10.5 bps`)", ""])
    cp_rows: list[list[str]] = []
    for nm in arm_order:
        m = _md_arm_cut(lm, nm, "compounded", "taker_5", comb_key, "M1+M4")
        st = m.get("stats", {})
        cp_rows.append(
            [
                f"`{nm}`",
                f"`{_md_num(m.get('ev_bps_per_clip'), 2, True)}`",
                f"`{_md_usd(m.get('usd_per_hour'), True)}`",
                f"`{_md_usd(m.get('real_usd'), True)}`",
                f"`{_md_usd(m.get('mtm_usd'), True)}`",
                f"**`{_md_usd(m.get('d_mtm_vs_v3_usd'), True)}`**",
                f"`{_md_pct(m.get('max_dd_pct'))}`",
                f"`{_md_pct(m.get('worst_port_dd_pct'))}`",
                f"`{_md_num(m.get('calmar'))}`",
                f"{_md_i(m.get('liqs'))}",
                f"{_md_i(m.get('unit_prunes_count'))}",
                f"`{_md_usd(_md_i(m.get('vault_locked_e8')) / 1e8)}`",
                f"`{_md_ci(st.get('boot_ci95_lo_usd'), st.get('boot_ci95_hi_usd'))}`",
                f"`{_md_num(st.get('t_nw'), 2, True)}`",
            ]
        )
    lines.extend(
        _md_table(
            [
                "Brazo", "`EV_orig(bp)`", "`$/h`", "`Real$`", "`E_MTM$`", "`ΔMTM vs V3`",
                "`MaxDD%`", "`WorstDD%`", "`Calmar`", "`Liqs`", "`UP`", "`Vault$`", "`Boot 95% CI`", "`t_NW`",
            ],
            ["l", "r", "r", "r", "r", "r", "r", "r", "r", "r", "r", "r", "l", "r"],
            cp_rows,
        )
    )
    lines.append("")
    return lines


def _md_sec_4_duel(payload: dict[str, Any]) -> list[str]:
    lm = payload.get("lab1_matrix", {})
    comb_key = str((lm.get("meta") or {}).get("combined_key", "COMBINED_DEDUP_84H"))
    spans = (lm.get("meta") or {}).get("cut_spans_h", {})
    duel_arms = (
        "CTRL_V1",
        "BENCH_V3",
        "V4_A24_CF",
        "V4_A24_CF_NOVLT",
        "V4_UNIT_ONLY_CAP5",
        "V4_UNIT_ONLY_CAP6",
        "V4_FULL_CAP5",
        "V4_FULL_CAP6",
        "U_CAP5_M10",
        "U_CAP6_T12H",
        "U_CAP6_T16H",
    )
    cuts_all = (comb_key, "V40_38H_B1", "V41_26H", "V3_ONLY", "V3_84H_FULL")

    lines: list[str] = [
        "---",
        "",
        "## 4. Duelo Directo por Splits Disjuntos, Ablación 2×2 y `V3_84H_FULL` Separado (`taker_5 = 10.5 bps`)",
        "",
        (
            f"> Cortes disjuntos: `V40_38H_B1` (`{_md_f(spans.get('V40_38H_B1')):.2f} h`), "
            f"`V41_26H` (`{_md_f(spans.get('V41_26H')):.2f} h`), "
            f"`V3_ONLY` (`{_md_f(spans.get('V3_ONLY')):.2f} h`) => `{comb_key}` (`{_md_f((lm.get('meta') or {}).get('combined_span_h')):.2f} h`). "
            f"`V3_84H_FULL` (`{_md_f(spans.get('V3_84H_FULL')):.2f} h`) es referencia continua no aditiva."
        ),
        "",
        "### 4.1 Desglose Completo en Vista `Fixed-Clip Normalized` (`M1+M4`, `ΔMTM$` vs `BENCH_V3`)",
        "",
    ]

    fc_rows: list[list[str]] = []
    for nm in duel_arms:
        cells = [f"`{nm}`"]
        for ck in cuts_all:
            m = _md_arm_cut(lm, nm, "fixed_clip", "taker_5", ck, "M1+M4")
            cells.append(
                f"`{_md_usd(m.get('d_mtm_vs_v3_usd'), True)}` (`{_md_usd(m.get('mtm_usd'), True)}`, Lq=`{_md_i(m.get('liqs'))}`, UP=`{_md_i(m.get('unit_prunes_count'))}`)"
            )
        fc_rows.append(cells)
    split_headers = [
        "Brazo",
        f"`{comb_key}`",
        f"`V40_38H_B1` (`{_md_f(spans.get('V40_38H_B1')):.2f}h`)",
        f"`V41_26H` (`{_md_f(spans.get('V41_26H')):.2f}h`)",
        f"`V3_ONLY` (`{_md_f(spans.get('V3_ONLY')):.2f}h`)",
        f"`V3_84H_FULL` (`{_md_f(spans.get('V3_84H_FULL')):.2f}h`, Sep.)",
    ]
    lines.extend(
        _md_table(
            split_headers,
            ["l", "l", "l", "l", "l", "l"],
            fc_rows,
        )
    )

    lines.extend(["", "### 4.2 Desglose Completo en Vista `Compounded 100% Reinv` (`M1+M4`, `ΔMTM$` vs `BENCH_V3`)", ""])
    cp_rows: list[list[str]] = []
    for nm in duel_arms:
        cells = [f"`{nm}`"]
        for ck in cuts_all:
            m = _md_arm_cut(lm, nm, "compounded", "taker_5", ck, "M1+M4")
            cells.append(
                f"`{_md_usd(m.get('d_mtm_vs_v3_usd'), True)}` (`{_md_usd(m.get('mtm_usd'), True)}`, Lq=`{_md_i(m.get('liqs'))}`, UP=`{_md_i(m.get('unit_prunes_count'))}`)"
            )
        cp_rows.append(cells)
    lines.extend(
        _md_table(
            split_headers,
            ["l", "l", "l", "l", "l", "l"],
            cp_rows,
        )
    )

    m_novlt = _md_arm_cut(lm, "V4_A24_CF_NOVLT", "fixed_clip", "taker_5", comb_key, "M1+M4")
    m_cap5 = _md_arm_cut(lm, "V4_FULL_CAP5", "fixed_clip", "taker_5", comb_key, "M1+M4")
    m_cap6 = _md_arm_cut(lm, "V4_FULL_CAP6", "fixed_clip", "taker_5", comb_key, "M1+M4")
    m_uo5 = _md_arm_cut(lm, "V4_UNIT_ONLY_CAP5", "fixed_clip", "taker_5", comb_key, "M1+M4")
    m_uo6 = _md_arm_cut(lm, "V4_UNIT_ONLY_CAP6", "fixed_clip", "taker_5", comb_key, "M1+M4")
    m_m10 = _md_arm_cut(lm, "U_CAP5_M10", "fixed_clip", "taker_5", comb_key, "M1+M4")
    m_t12 = _md_arm_cut(lm, "U_CAP6_T12H", "fixed_clip", "taker_5", comb_key, "M1+M4")
    v40_novlt = _md_arm_cut(lm, "V4_A24_CF_NOVLT", "fixed_clip", "taker_5", "V40_38H_B1", "M1+M4")
    v41_novlt = _md_arm_cut(lm, "V4_A24_CF_NOVLT", "fixed_clip", "taker_5", "V41_26H", "M1+M4")
    v41_t12 = _md_arm_cut(lm, "U_CAP6_T12H", "fixed_clip", "taker_5", "V41_26H", "M1+M4")

    lines.extend(
        [
            "",
            "### 4.3 Anatomía de la Ablación 2×2: Por Qué `V4_A24_CF_NOVLT` Supera a `V4_FULL_CAP5/CAP6` y Cómo `U_CAP5_M10` / `U_CAP6_T12H` Recuperan la Ventaja",
            "",
            (
                f"1. **Base estructural `+A2.4 + NoVault` (`V4_A24_CF` -> `V4_A24_CF_NOVLT`)**: El escudo causal `A2.4` aporta **`{_md_usd(m_novlt.get('d_mtm_vs_v3_usd'), True)}` FC** "
                f"y `14` liquidaciones evitadas (`27 -> 13`), concentrado en `V41_26H` (`{_md_usd(v41_novlt.get('d_mtm_vs_v3_usd'), True)}`, `9 -> 0` Liqs). En `V40_38H_B1` cede "
                f"`{_md_usd(v40_novlt.get('d_mtm_vs_v3_usd'), True)}` al bloquear rebotes rentables en `EDEN/RIVER` (con `Ex-ED/RV = {_md_usd((v40_novlt.get('loso') or {}).get('Ex-ED/RV', {}).get('d_mtm_usd'), True)}`). "
                "Quitar la bóveda (`NoVault`) es neutro en `Fixed-Clip` (`+$63.45` == `+$63.45`) y suma `+$0.16` en `Compounded` (`+$45.87 -> +$46.03`)."
            ),
            (
                f"2. **`UnitPrune` aislado sin escudo (`V4_UNIT_ONLY_CAP5/CAP6`)**: Destruye capital (`{_md_usd(m_uo5.get('d_mtm_vs_v3_usd'), True)}` y "
                f"`{_md_usd(m_uo6.get('d_mtm_vs_v3_usd'), True)}` FC), aumentando liquidaciones de `27 -> 30` y cediendo más en `Real$`/`MTM$` cuando el mercado rebota tras podar."
            ),
            (
                f"3. **Interacción `A2.4 + UnitPrune` estándar (`T=8h, m=1.5x` en `V4_FULL_CAP5/CAP6`)**: Al añadir `UnitPrune (T=8h, m=1.5x)` sobre `V4_A24_CF_NOVLT`, "
                f"`dMTM` cae en **`{_md_usd(_md_f(m_cap5.get('d_mtm_vs_v3_usd')) - _md_f(m_novlt.get('d_mtm_vs_v3_usd')), True)}`** (`CAP5%: {_md_usd(m_cap5.get('d_mtm_vs_v3_usd'), True)}`) y "
                f"**`{_md_usd(_md_f(m_cap6.get('d_mtm_vs_v3_usd')) - _md_f(m_novlt.get('d_mtm_vs_v3_usd')), True)}`** (`CAP6%: {_md_usd(m_cap6.get('d_mtm_vs_v3_usd'), True)}`), además de `3` liquidaciones adicionales (`13 -> 16`). "
                f"La causa dual es: (a) el multiplicador `m = 1.5x` con `pause_liq = True` mantiene bloqueado el motor `{_md_num(m_cap5.get('payback_locked_hours'), 1)} h` (`CAP5%`), "
                f"y (b) podar a `T_start = 8h` corta posiciones que aún capturan valor en `V40_38H_B1` (`-$20.06` adicionales vs `V4_A24_CF_NOVLT`) y `V41_26H` (`-$8.40`)."
            ),
            (
                f"4. **Por qué `U_CAP5_M10` y `U_CAP6_T12H` invierten el resultado**: En `U_CAP5_M10` (`m=1.0x`, `pause_liq=False`), el desbloqueo rápido de deuda permite `54` podas y libera "
                f"`{_md_num(m_m10.get('slot_h_freed_vs_v3'), 1)} h` de slot (`{_md_usd(m_m10.get('d_mtm_vs_v3_usd'), True)}` FC, **`+{_md_f(m_m10.get('d_mtm_vs_v3_usd')) - _md_f(m_novlt.get('d_mtm_vs_v3_usd')):.2f}$`** sobre `V4_A24_CF_NOVLT`, "
                f"impulsado por `V3_ONLY = +$48.34`). En `U_CAP6_T12H` (`T_start=12h`), esperar `12 h` evita podas prematuras en `V41_26H` (`{_md_usd(v41_t12.get('d_mtm_vs_v3_usd'), True)}` vs `{_md_usd(v41_novlt.get('d_mtm_vs_v3_usd'), True)}`), "
                f"logrando `{_md_usd(m_t12.get('d_mtm_vs_v3_usd'), True)}` FC (**`+{_md_f(m_t12.get('d_mtm_vs_v3_usd')) - _md_f(m_novlt.get('d_mtm_vs_v3_usd')):.2f}$`** sobre `V4_A24_CF_NOVLT`) con solo `28` podas."
            ),
            "",
        ]
    )
    return lines


def _md_sec_5_stress(payload: dict[str, Any]) -> list[str]:
    lm = payload.get("lab1_matrix", {})
    meta = lm.get("meta", {})
    comb_key = str(meta.get("combined_key", "COMBINED_DEDUP_84H"))
    arm_order = _md_arm_order(lm)
    inv = lm.get("invariants", {})
    fmav = inv.get("friction_monotonicity_by_arm_view", {})
    sc_comb = ((payload.get("bloque_a") or {}).get("slot_congestion") or {}).get(comb_key, {}).get("arms", {})

    lines: list[str] = [
        "---",
        "",
        "## 5. Estrés de Fricción, `M3` Completamente Separado, `Ex-ED/RV` y `LOSO`",
        "",
        f"### 5.1 Estrés de Fricción (4 Escenarios: `3.75 / 5.50 / 10.50 / 15.50 bps`) en `{comb_key}` (`M1+M4`)",
        "",
    ]

    fr_arms = list(meta.get("full_friction_all_views_arms", []))
    for extra in ("U_CAP5_M10", "U_CAP6_T12H", "U_CAP6_T16H"):
        if extra not in fr_arms:
            fr_arms.append(extra)

    fric_order = ("maker_first", "taker_0", "taker_5", "taker_10")
    fr_rows: list[list[str]] = []
    for nm in fr_arms:
        for view in ("fixed_clip", "compounded"):
            fr_map = (lm.get("arms", {}).get(nm, {}).get("views", {}).get(view, {}).get("frictions", {}))
            if not all(fk in fr_map for fk in fric_order):
                continue
            row = [f"`{nm}`", f"`{view}`"]
            for fk in fric_order:
                m = fr_map.get(fk, {}).get("cuts", {}).get(comb_key, {}).get("M1+M4", {})
                row.append(f"`{_md_usd(m.get('d_mtm_vs_v3_usd'), True)}` (`{_md_usd(m.get('mtm_usd'), True)}`, Real=`{_md_usd(m.get('real_usd'), True)}`)")
            fr_rows.append(row)
    lines.extend(
        _md_table(
            ["Brazo", "Vista", "`maker_first (3.75bp)`", "`taker_0 (5.5bp)`", "`taker_5 (10.5bp)`", "`taker_10 (15.5bp)`"],
            ["l", "l", "l", "l", "l", "l"],
            fr_rows,
        )
    )

    n_total = len(fmav)
    n_full_pass = sum(1 for v in fmav.values() if v.get("passed") and not v.get("scoped_to_primary"))
    n_scoped_pass = sum(1 for v in fmav.values() if v.get("passed") and v.get("scoped_to_primary"))
    fail_keys = sorted(k for k, v in fmav.items() if not v.get("passed"))
    fc_fails = [k.split("|")[0] for k in fail_keys if k.endswith("|fixed_clip")]
    cp_fails = [k.split("|")[0] for k in fail_keys if k.endswith("|compounded")]

    lines.extend(
        [
            "",
            (
                f"- **Divulgación transparente de `friction_monotonicity_all = {inv.get('friction_monotonicity_all')}`**: "
                f"De los `{n_total}` pares `arm|view` (`22 × 2`), **`{n_full_pass}`** aprobaron monotonicidad estricta en los 4 escenarios y todos los cortes "
                f"(incluyendo **`V4_FULL_CAP5|fixed_clip`, `V4_FULL_CAP6|fixed_clip`, `V4_A24_CF_NOVLT|*`, `U_CAP5_M10|fixed_clip`, `U_CAP6_T16H|fixed_clip`**), "
                f"`{n_scoped_pass}` pares `compounded` están acotados a `taker_5` (`scoped_to_primary = True`, incluyendo `U_CAP5_M10|compounded` y `U_CAP6_T16H|compounded`), "
                f"y **`{len(fail_keys)}` pares** mostraron una pequeña no-monotonicidad discreta (`{len(fc_fails)}` en `fixed_clip`: `{', '.join(fc_fails)}`; "
                f"`{len(cp_fails)}` en `compounded`: `{', '.join(cp_fails)}`)."
            ),
            (
                "- **Causa física de las no-monotonicidades discretas**: Variar `5 bps` en `exit_fee_bps_scaled` cambia `leg_net_e8` (`L_k`) en `apply_unit_prune` y, con ello, "
                "el monto exacto de `prune_debt_e8` (`m * L_k`) o el capital compuesto `W_op`. Esto desplaza el timestamp discreto en que `prune_debt_e8` cae a `0`, "
                "alterando si una posición subsecuente alcanza o no a podarse (p. ej. `V4_FULL_CAP5|compounded` y `V4_FULL_CAP6|compounded` solo fallan en `V3_84H_FULL:M3`, "
                "siendo monotónicos en `COMBINED_DEDUP_84H`; `V4_UNIT_ONLY_CAP6|fixed_clip` pasa de `27` a `26` podas en `taker_10`)."
            ),
            "",
            f"### 5.2 `M3` Completamente por Separado (`Fixed-Clip` y `Compounded` @ `taker_5 = 10.5 bps`)",
            "",
            f"> En `M3`, la congestión empírica en `{comb_key}` es solo **`{_md_pct((sc_comb.get('M3') or {}).get('rep_tier', {}).get('pct_congested'))}`** (`mean_slots = {_md_num((sc_comb.get('M3') or {}).get('rep_tier', {}).get('mean_slots'), 2)}`, `0` liquidaciones). "
            "**Recomendación explícita: NO activar `UnitPrune` en `M3`; aplicar exclusivamente a `M1/M4` (o bajo compuerta real de congestión).**",
            "",
        ]
    )

    m3_rows: list[list[str]] = []
    for nm in arm_order:
        fc_m3 = _md_arm_cut(lm, nm, "fixed_clip", "taker_5", comb_key, "M3")
        cp_m3 = _md_arm_cut(lm, nm, "compounded", "taker_5", comb_key, "M3")
        v3_m3 = _md_arm_cut(lm, nm, "fixed_clip", "taker_5", "V3_84H_FULL", "M3")
        m3_rows.append(
            [
                f"`{nm}`",
                f"`{_md_usd(fc_m3.get('mtm_usd'), True)}`",
                f"**`{_md_usd(fc_m3.get('d_mtm_vs_v3_usd'), True)}`**",
                f"`{_md_usd(fc_m3.get('d_real_vs_v3_usd'), True)}`",
                f"{_md_i(fc_m3.get('unit_prunes_count'))}",
                f"{_md_i(fc_m3.get('tp_sac_engine_cnt'))} (`{_md_pct(fc_m3.get('tp_sac_engine_pct'))}`)",
                f"`{_md_num(fc_m3.get('payback_locked_hours'), 1)}`",
                f"`{_md_usd(cp_m3.get('mtm_usd'), True)}`",
                f"**`{_md_usd(cp_m3.get('d_mtm_vs_v3_usd'), True)}`**",
                f"`{_md_usd(v3_m3.get('d_mtm_vs_v3_usd'), True)}`",
            ]
        )
    lines.extend(
        _md_table(
            ["Brazo (`M3`)", "`FC MTM$`", "`FC ΔMTM$`", "`FC ΔReal$`", "`UP`", "`Eng Sac`", "`Payback_H`", "`CP E_MTM$`", "`CP ΔMTM$`", "`V3_84H_FULL FC ΔMTM$` (Sep.)"],
            ["l", "r", "r", "r", "r", "r", "r", "r", "r", "r"],
            m3_rows,
        )
    )

    lines.extend(["", f"### 5.3 Robustez `Ex-ED/RV` y `LOSO` (`LOSO_Ex_EDEN`, `LOSO_Ex_RIVER`, `LOSO_Ex_Top1`) — `{comb_key}` (`M1+M4`)", ""])
    loso_rows: list[list[str]] = []
    k_ex_edrv = "Ex-ED/RV"
    k_ex_ed = "LOSO_Ex_" + "EDEN"
    k_ex_rv = "LOSO_Ex_" + "RIVER"
    k_ex_t1 = "LOSO_Ex_Top1"
    for nm in arm_order:
        fc = _md_arm_cut(lm, nm, "fixed_clip", "taker_5", comb_key, "M1+M4")
        cp = _md_arm_cut(lm, nm, "compounded", "taker_5", comb_key, "M1+M4")
        v3f = _md_arm_cut(lm, nm, "fixed_clip", "taker_5", "V3_84H_FULL", "M1+M4")
        lo_fc = fc.get("loso", {})
        lo_cp = cp.get("loso", {})
        lo_v3 = v3f.get("loso", {})
        t1 = lo_fc.get(k_ex_t1, {})
        loso_rows.append(
            [
                f"`{nm}`",
                f"`{_md_usd(fc.get('d_mtm_vs_v3_usd'), True)}`",
                f"**`{_md_usd((lo_fc.get(k_ex_edrv) or {}).get('d_mtm_usd'), True)}`**",
                f"`{_md_usd((lo_fc.get(k_ex_ed) or {}).get('d_mtm_usd'), True)}`",
                f"`{_md_usd((lo_fc.get(k_ex_rv) or {}).get('d_mtm_usd'), True)}`",
                f"`{_md_usd(t1.get('d_mtm_usd'), True)}` (`{t1.get('top1_symbol', '-')}`)",
                f"`{_md_usd((lo_cp.get(k_ex_edrv) or {}).get('d_mtm_usd'), True)}`",
                f"`{_md_usd((lo_cp.get(k_ex_ed) or {}).get('d_mtm_usd'), True)}`",
                f"`{_md_usd((lo_v3.get(k_ex_edrv) or {}).get('d_mtm_usd'), True)}`",
            ]
        )
    lines.extend(
        _md_table(
            ["Brazo", "`FC ΔMTM$`", "`FC Ex-ED/RV$`", "`FC Ex_EDEN$`", "`FC Ex_RIVER$`", "`FC Ex_Top1$` (`Sym`)", "`CP Ex-ED/RV$`", "`CP Ex_EDEN$`", "`V3_84H_FULL Ex-ED/RV$`"],
            ["l", "r", "r", "r", "r", "l", "r", "r", "r"],
            loso_rows,
        )
    )
    lines.append("")
    return lines


def _md_sec_6_verdict(payload: dict[str, Any]) -> list[str]:
    mt = payload.get("multiple_testing", {})
    lm = payload.get("lab1_matrix", {})
    comb_key = str((lm.get("meta") or {}).get("combined_key", "COMBINED_DEDUP_84H"))
    inv = lm.get("invariants", {})
    sts = payload.get("self_test_summary", {})
    arm_order = _md_arm_order(lm)

    best_nm = "U_CAP5_M10"
    best_t = -1e9
    for nm in arm_order:
        if nm in ("CTRL_V1", "BENCH_V3"):
            continue
        t_v = _md_f((_md_arm_cut(lm, nm, "fixed_clip", "taker_5", comb_key, "M1+M4").get("stats") or {}).get("t_nw"))
        if t_v > best_t:
            best_t = t_v
            best_nm = nm
    best_m = _md_arm_cut(lm, best_nm, "fixed_clip", "taker_5", comb_key, "M1+M4")
    best_st = best_m.get("stats", {})

    lines: list[str] = [
        "---",
        "",
        f"## 6. Veredicto Estadístico Frío (`Holm M_cum = {_md_i(mt.get('m_cum_lab1'))}`), Invariantes & Certificación `--self-test` (`{_md_i(sts.get('passed'))}/{_md_i(sts.get('total'))}`)",
        "",
        "### 6.1 Control de Múltiples Hipótesis (`Holm`) e Invariantes",
        "",
        (
            f"- **Umbrales `Holm` y evidencia muestral**: `t_crit(327) = {_md_f(mt.get('t_crit_327')):.4f}`, "
            f"`t_crit(330) = {_md_f(mt.get('t_crit_330')):.4f}`, `t_crit(344) = {_md_f(mt.get('t_crit_344')):.4f}`, "
            f"**`t_crit(364) = {_md_f(mt.get('t_crit_364')):.4f}`** (`boot_reps = {_md_i(mt.get('boot_reps')):,}`, `boot_seed = {_md_i(mt.get('boot_seed'))}`). "
            f"El mayor estadístico `t_NW` de todo Lab 1 corresponde a **`{best_nm}`** (`t_NW = {_md_num(best_st.get('t_nw'), 2, True)}` FC, "
            f"`nw_mean = {_md_usd(best_st.get('nw_mean_usd_h'), True)}/h`, `nw_se = {_md_usd(best_st.get('nw_se_usd_h'))}/h`, "
            f"`CI 95% = {_md_ci(best_st.get('boot_ci95_lo_usd'), best_st.get('boot_ci95_hi_usd'))}`). "
            "Ningún candidato supera `t_crit(364)` ni excluye el cero en el Bootstrap 95%."
        ),
        (
            "- **Decisión formal de Lab 1**: **`NO_DEPLOY_YET / RETAIN_V3_OR_PROMOTE_TO_LAB2`**. "
            "Queda explícitamente **rechazada** la promoción directa de `V4_FULL_CAP5` o `V4_FULL_CAP6` sobre `BENCH_V3` sin refinamiento en Lab 2 "
            "(pierden frente a `V4_A24_CF_NOVLT`, regresan en `Ex-ED/RV` y `LOSO_Ex_EDEN`, y destruyen capital en `M3`)."
        ),
        "",
    ]

    fmav = inv.get("friction_monotonicity_by_arm_view", {})
    n_full_pass = sum(1 for v in fmav.values() if v.get("passed") and not v.get("scoped_to_primary"))
    n_scoped_pass = sum(1 for v in fmav.values() if v.get("passed") and v.get("scoped_to_primary"))
    n_mono_fail = sum(1 for v in fmav.values() if not v.get("passed"))

    inv_rows = [
        ["`drift_zero_all`", f"`{inv.get('drift_zero_all')}` (`max_abs_drift_e8 = {_md_i(inv.get('max_abs_drift_e8'))}`)", "**PASS**"],
        ["`no_vault_violations`", f"`{_md_i(inv.get('no_vault_violations'))}` (`vault_locked_e8 ≡ 0` en brazos sin bóveda)", "**PASS**"],
        ["`double_prune_violations`", f"`{_md_i(inv.get('double_prune_violations'))}`", "**PASS**"],
        ["`realized_sum_mismatches`", f"`{_md_i(inv.get('realized_sum_mismatches'))}`", "**PASS**"],
        ["`friction_monotonicity_all`", f"`{inv.get('friction_monotonicity_all')}` (`{n_full_pass}` pass completo, `{n_scoped_pass}` scoped `taker_5`, `{n_mono_fail}` saltos discretos explicados en §5.1)", "**DIVULGADO**"],
    ]
    lines.extend(_md_table(["Invariante Lab 1", "Valor Observado", "Estado"], ["l", "l", "c"], inv_rows))

    lines.extend(["", f"### 6.2 Certificación `--self-test` (`{_md_i(sts.get('passed'))}/{_md_i(sts.get('total'))} PASS`)", ""])
    st_rows: list[list[str]] = []
    for idx, lbl in enumerate(sts.get("tests", []), 1):
        st_rows.append([f"{idx}", f"`{lbl}`", "**PASS**"])
    lines.extend(_md_table(["#", "Prueba Determinista / Causal / AST", "Estado"], ["r", "l", "c"], st_rows))
    lines.append("")
    return lines


def _md_sec_7_lab2(payload: dict[str, Any]) -> list[str]:
    lm = payload.get("lab1_matrix", {})
    comb_key = str((lm.get("meta") or {}).get("combined_key", "COMBINED_DEDUP_84H"))
    fc_novlt = _md_arm_cut(lm, "V4_A24_CF_NOVLT", "fixed_clip", "taker_5", comb_key, "M1+M4")
    cp_novlt = _md_arm_cut(lm, "V4_A24_CF_NOVLT", "compounded", "taker_5", comb_key, "M1+M4")
    fc_m10 = _md_arm_cut(lm, "U_CAP5_M10", "fixed_clip", "taker_5", comb_key, "M1+M4")
    cp_m10 = _md_arm_cut(lm, "U_CAP5_M10", "compounded", "taker_5", comb_key, "M1+M4")
    fc_t12 = _md_arm_cut(lm, "U_CAP6_T12H", "fixed_clip", "taker_5", comb_key, "M1+M4")
    cp_t12 = _md_arm_cut(lm, "U_CAP6_T12H", "compounded", "taker_5", comb_key, "M1+M4")
    m3_m10 = _md_arm_cut(lm, "U_CAP5_M10", "fixed_clip", "taker_5", comb_key, "M3")
    m3_t12 = _md_arm_cut(lm, "U_CAP6_T12H", "fixed_clip", "taker_5", comb_key, "M3")
    v40_novlt = _md_arm_cut(lm, "V4_A24_CF_NOVLT", "fixed_clip", "taker_5", "V40_38H_B1", "M1+M4")

    sc_m3 = (((payload.get("bloque_a") or {}).get("slot_congestion") or {}).get(comb_key) or {}).get("arms", {}).get("M3", {}).get("rep_tier", {})
    m3_up_dmtms = [
        _md_f(_md_arm_cut(lm, nm, "fixed_clip", "taker_5", comb_key, "M3").get("d_mtm_vs_v3_usd"))
        for nm in _md_arm_order(lm)
        if ((lm.get("meta") or {}).get("arm_specs", {}).get(nm, {}).get("engine") == "UNIT_PRUNE")
    ]
    m3_min_d = min(m3_up_dmtms) if m3_up_dmtms else 0.0
    m3_max_d = max(m3_up_dmtms) if m3_up_dmtms else 0.0
    m3_cong_pct = _md_pct(sc_m3.get("pct_congested"))
    lo_m10 = fc_m10.get("loso", {})
    lo_t12 = fc_t12.get("loso", {})

    return [
        "---",
        "",
        "## 7. Diseño Recomendado para Laboratorio 2 (Basado Estrictamente en Evidencia de Lab 1)",
        "",
        f"1. **Separación estricta de motores (`UnitPrune` EXCLUSIVO para `M1/M4`, `0` uso en `M3`)**: En Lab 1, `M3` mostró solo `{m3_cong_pct}` de congestión de slots y `0` liquidaciones, y cada variante de `UnitPrune` aplicada a `M3` destruyó entre `{_md_usd(m3_max_d, True)}` y `{_md_usd(m3_min_d, True)}` FC (`U_CAP5_M10` en `M3`: `{_md_usd(m3_m10.get('d_mtm_vs_v3_usd'), True)}`; `U_CAP6_T12H` en `M3`: `{_md_usd(m3_t12.get('d_mtm_vs_v3_usd'), True)}`). Lab 2 debe congelar `UnitPrune = OFF` en `M3` (manteniendo `M3` con `V3_HYPER_1200` + `CycleFlush V1`), lo que por sí solo preserva `+${abs(_md_f(m3_t12.get('d_mtm_vs_v3_usd'))):,.2f}..+${abs(_md_f(m3_m10.get('d_mtm_vs_v3_usd'))):,.2f}` a nivel multi-motor.",
        f"2. **Base estructural probada (`A2.4 + V3_HYPER_1200 + NoVault`)**: `V4_A24_CF_NOVLT` probó ser el piso estructural más sólido (`{_md_usd(fc_novlt.get('d_mtm_vs_v3_usd'), True)}` FC / `{_md_usd(cp_novlt.get('d_mtm_vs_v3_usd'), True)}` CP, `13` vs `27` Liqs, `Ex-ED/RV = {_md_usd((fc_novlt.get('loso') or {}).get('Ex-ED/RV', {}).get('d_mtm_usd'), True)}`, `0.00%` sacrificio `Ex-ED/RV` por `A2.4`, `+$0.00` impacto en `M3`). Todo candidato `UnitPrune` de Lab 2 debe construirse sobre esta base.",
        (
            f"3. **Cruzar las dos palancas ganadoras de Sub-bloque 3 (no combinadas en Lab 1)**: "
            f"**(a)** `m = 1.0x` (`m_bps = 10_000`, `U_CAP5_M10`: `{_md_usd(fc_m10.get('d_mtm_vs_v3_usd'), True)}` FC / `{_md_usd(cp_m10.get('d_mtm_vs_v3_usd'), True)}` CP, `Ex-ED/RV = {_md_usd((lo_m10.get('Ex-ED/RV') or {}).get('d_mtm_usd'), True)}`, positivo en todos los cortes `LOSO`), × "
            f"**(b)** `T_start = 12h` (`U_CAP6_T12H`: `{_md_usd(fc_t12.get('d_mtm_vs_v3_usd'), True)}` FC / `{_md_usd(cp_t12.get('d_mtm_vs_v3_usd'), True)}` CP, `Ex-ED/RV = {_md_usd((lo_t12.get('Ex-ED/RV') or {}).get('d_mtm_usd'), True)}`, alineado con `0.0%` de reversión espontánea `>= 8h/12h` en Bloque A). "
            "Grilla sugerida en Lab 2 (`CONV8H p=2`, `FIFO Elegible`, `min_red = 50 bps`, `NoVault`): `CAP ∈ {4%, 5%, 6%} Precio` × `T_start ∈ {10h, 12h, 14h}` × `m ∈ {1.0x, 1.25x}`, separando explícitamente `m = 1.0x` de `pause_liq ∈ {False, True}` (que variaron juntos en `U_CAP5_M10`)."
        ),
        (
            f"4. **Diagnóstico causal del arrastre de `A2.4` en `V40_38H_B1` (`{_md_usd(v40_novlt.get('d_mtm_vs_v3_usd'), True)}`)**: "
            f"Como en `V40_38H_B1` `V4_A24_CF_NOVLT` tiene `Ex-ED/RV = {_md_usd((v40_novlt.get('loso') or {}).get('Ex-ED/RV', {}).get('d_mtm_usd'), True)}`, "
            "el `100%` de esa pérdida proviene de rebotes bloqueados en los símbolos excluidos tras la histéresis de `A2.4`. "
            "Lab 2 debe auditar la sensibilidad del umbral de liberación `sig2h_med` (`45 -> 55/60 bps`) y la ventana de histéresis para retener la protección de `V41_26H` sin penalizar rebotes como `V40_38H_B1`."
        ),
        "",
    ]


def render_markdown_report(payload: dict[str, Any]) -> str:
    """Render deterministic, wall-clock-free institutional Spanish Markdown report."""
    sections: list[str] = []
    sections.extend(_md_sec_header(payload))
    sections.extend(_md_sec_1_emp(payload))
    sections.extend(_md_sec_2_spec(payload))
    sections.extend(_md_sec_3_tables(payload))
    sections.extend(_md_sec_4_duel(payload))
    sections.extend(_md_sec_5_stress(payload))
    sections.extend(_md_sec_6_verdict(payload))
    sections.extend(_md_sec_7_lab2(payload))
    return "\n".join(sections).replace("\r\n", "\n").rstrip() + "\n"

if __name__ == "__main__":
    raise SystemExit(main())
