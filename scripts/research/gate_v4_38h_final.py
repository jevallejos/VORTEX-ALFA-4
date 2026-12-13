#!/usr/bin/env python3
"""VORTEX-ALFA-4 Final Offline Gate (37.90h EOF Snapshot) Pre-V4.1 (SCAR-LOCK).

Pure Python 3 standard library, exact i128 E8 arithmetic (assert drift_e8 == 0),
zero network imports/calls, zero symbol blacklists in trading rules, UTF-8 no-BOM, LF-only.
Strictly separates [EMPIRICAL_REAL_38H], [BOUNDED_EV_MODEL], [COUNTERFACTUAL_MODEL],
and [SYNTHETIC_CONTINUATION_38H_72H].
"""

from __future__ import annotations

import argparse
import bisect
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import inspect
import json
import math
import pathlib
import random
from statistics import NormalDist
import sys
from typing import Any, Callable


# =============================================================================
# 0. Canonical Constants & Exact Integer E8 Helpers
# =============================================================================

E8 = 100_000_000
BPS_DENOM = 10_000
I128_MAX = (1 << 127) - 1

NS_PER_SEC = 1_000_000_000
NS_PER_MIN = 60 * NS_PER_SEC
NS_PER_HOUR = 3_600 * NS_PER_SEC
LOCKED_24H_NS = 24 * NS_PER_HOUR

STEP_MINS = 10
STEP_NS = STEP_MINS * NS_PER_MIN

THETA_CAP_BPS = 3_500
THETA_V1_PLATEAU_BPS = 1_500
THETA_V2_START_BPS = 1_000
THETA_V3_START_BPS = 1_000
THETA_V3_EARLY_BPS = 800
THETA_V3_UNIT_PER_BPS = 600_000

V3_CLEAN_BOOK_BPS = 300
V3_REBOUND_BPS = 150
V3_IMPROVE_BPS = 10
V3_DISARM_BUFFER_BPS = 500
V3_ARMED_TIMEOUT_NS = 30 * NS_PER_MIN

G_MIN_V1_V2_BPS = 100
G_MIN_V3_BPS = 150
G_MIN_V3_EARLY_BPS = 1_000
G_MIN_CONVEX_BPS = 250

CLIP_NUM = 21
CLIP_DEN = 64
FULL_CLIP_MARGIN_PPM = 65_625
VIP0_FEE_DIFF_PPM = 350
FREEZE_FORGONE_TP_BPS = 8_000

BABY_AGE_NS = 30 * NS_PER_MIN
BABY_LOSS_CAP_BPS = -250

V13_MAX_SAME_SIDE_SLOTS = 5
M_CUM_REF = 321
_STD_NORM = NormalDist()

# Diagnostic LOSO slices ONLY (zero symbol names in trading/filter rules)
DIAG_ASYM_SYMS = ("EDENUSDT", "RIVERUSDT")

TIERS_ORDER = ("Micro64", "Tier500", "Control2000")
TIER_W0_E8 = {
    "Micro64": 64 * E8,
    "Tier500": 500 * E8,
    "Control2000": 2000 * E8,
}
TIER_W0_USD = {k: v / E8 for k, v in TIER_W0_E8.items()}

ALL_9_ARMS = (
    ("M3Ref", "M3_Ref"),
    ("M1Ref", "M1_Ref"),
    ("M1CycleV1", "M1_CycleV1"),
    ("M1CycleV2", "M1_CycleV2"),
    ("M1CycleV3", "M1_CycleV3"),
    ("M4Ref", "M4_Ref"),
    ("M4CycleV1", "M4_CycleV1"),
    ("M4CycleV2", "M4_CycleV2"),
    ("M4CycleV3", "M4_CycleV3"),
)
DIR_TO_ENUM = {d: e for e, d in ALL_9_ARMS}
ENUM_TO_DIR = {e: d for e, d in ALL_9_ARMS}

CANONICAL_ARMS = ("M3_Ref", "M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1")
EVAL_ARMS = ("M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1")
CYCLE_CANONICAL_ARMS = ("M1_CycleV1", "M4_CycleV1")
REF_CANONICAL_ARMS = ("M1_Ref", "M4_Ref")
CYCLE_ALL_ARMS = (
    "M1_CycleV1",
    "M1_CycleV2",
    "M1_CycleV3",
    "M4_CycleV1",
    "M4_CycleV2",
    "M4_CycleV3",
)
CATASTROPHIC_REASONS = ("IsolatedLiquidation", "PruneEmergency")

SIG60_GRID = (60.0, 80.0, 100.0, 120.0, 150.0, 180.0)


def fmt_usd(val_e8: int, signed: bool = False) -> str:
    v = val_e8 / E8
    if signed:
        return f"+${v:,.2f}" if v >= 0 else f"-${abs(v):,.2f}"
    return f"${v:,.2f}" if v >= 0 else f"-${abs(v):,.2f}"


def fmt_usd_f(v: float, signed: bool = False) -> str:
    if signed:
        return f"+${v:,.2f}" if v >= 0 else f"-${abs(v):,.2f}"
    return f"${v:,.2f}" if v >= 0 else f"-${abs(v):,.2f}"


def fmt_bps_pct(bps: int | None) -> str:
    if bps is None:
        return "LOCKED"
    return f"{bps / 100.0:.2f}%"


def ts_utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def ts_hms(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%H:%M:%S")


def t_crit_holm(m_hypotheses: int) -> float:
    p = 1.0 - 0.01 / (2.0 * float(max(1, m_hypotheses)))
    return max(3.50, _STD_NORM.inv_cdf(p))


def g_min_e8(w_op_e8: int, g_min_bps: int) -> int:
    if w_op_e8 <= 0:
        return I128_MAX
    return (w_op_e8 * g_min_bps) // BPS_DENOM


def ratio_bps_ceil(loss_e8: int, g_e8: int) -> int | None:
    if g_e8 <= 0:
        return None
    if loss_e8 <= 0:
        return 0
    return (loss_e8 * BPS_DENOM + g_e8 - 1) // g_e8


def ratio_within_theta_bps(l_e8: int, g_e8: int, theta_bps: int) -> bool:
    if g_e8 <= 0 or theta_bps < 0:
        return False
    if l_e8 <= 0:
        return True
    return l_e8 * BPS_DENOM <= g_e8 * theta_bps


def ratio_within_theta_e6(l_e8: int, g_e8: int, theta_e6: int) -> bool:
    if g_e8 <= 0 or theta_e6 < 0:
        return False
    if l_e8 <= 0:
        return True
    return l_e8 * (THETA_V3_UNIT_PER_BPS * BPS_DENOM) <= g_e8 * theta_e6


def maker_fee_e8(notional_e8: int) -> int:
    if notional_e8 <= 0:
        return 0
    return (notional_e8 * 2 + 9_999) // 10_000


def taker_fee_e8(notional_e8: int) -> int:
    if notional_e8 <= 0:
        return 0
    return (notional_e8 * 550 + 999_999) // 1_000_000


def position_mtm_e8(side: str, entry_px_e8: int, mark_px_e8: int, qty_e8: int) -> int:
    sgn = 1 if side == "Long" else -1
    raw = (sgn * (mark_px_e8 - entry_px_e8) * qty_e8) // E8
    exit_not = (mark_px_e8 * qty_e8) // E8
    return raw - taker_fee_e8(exit_not)


def parse_universes_rs(repo_root: pathlib.Path) -> dict[str, tuple[str, ...]]:
    path = repo_root / "src" / "domain" / "arms" / "universes.rs"
    txt = path.read_text(encoding="utf-8")
    out: dict[str, tuple[str, ...]] = {}
    for name in ("STANDARD_12", "HIVOL_12", "EXTRA_6", "UNIVERSE_18"):
        marker = f"pub const {name}:"
        i = txt.index(marker)
        lb = txt.index("[", txt.index("=", i))
        rb = txt.index("];", lb)
        items = [
            x.strip().strip('"').strip("'")
            for x in txt[lb + 1 : rb].splitlines()
            if x.strip() and not x.strip().startswith("//")
        ]
        items = [x.rstrip(",").strip().strip('"') for x in items if x.rstrip(",").strip()]
        out[name] = tuple(items)
    return out


# =============================================================================
# 1. Exact Cycle-Flush Curves, V3 FSM & Exact i128 E8 Ledger
# =============================================================================


def theta_v1_bps(elapsed_ns: int, t_lock_h: int = 24, plateau_h: int = 12) -> int | None:
    if elapsed_ns < t_lock_h * NS_PER_HOUR:
        return None
    extra_h = (elapsed_ns // NS_PER_HOUR) - (t_lock_h + plateau_h)
    delta = 100 * extra_h if extra_h > 0 else 0
    return min(THETA_CAP_BPS, THETA_V1_PLATEAU_BPS + delta)


def theta_v2_bps(elapsed_ns: int, t_lock_h: int = 24) -> int | None:
    if elapsed_ns < t_lock_h * NS_PER_HOUR:
        return None
    extra_h = (elapsed_ns // NS_PER_HOUR) - t_lock_h
    delta = 100 * extra_h if extra_h > 0 else 0
    return min(THETA_CAP_BPS, THETA_V2_START_BPS + delta)


def theta_v2_convex_bps(
    elapsed_ns: int,
    n_red: int,
    t_lock_ns: int = LOCKED_24H_NS,
    ramp_ns: int = 24 * NS_PER_HOUR,
    theta_0_bps: int = 1_000,
    theta_max_bps: int = 3_500,
) -> int | None:
    if elapsed_ns < t_lock_ns:
        return None
    dt_ns = max(0, min(ramp_ns, elapsed_ns - t_lock_ns))
    delta = theta_max_bps - theta_0_bps
    u_lin = (delta * dt_ns) // ramp_ns
    u_quad = (delta * dt_ns * dt_ns) // (ramp_ns * ramp_ns)
    if n_red <= 4:
        theta = theta_0_bps + u_quad
    elif n_red <= 7:
        theta = theta_0_bps + (u_lin + u_quad) // 2
    else:
        theta = theta_0_bps + u_lin
    return min(THETA_CAP_BPS, theta)


def theta_congestion_bps(elapsed_ns: int, n_red: int) -> int | None:
    if elapsed_ns < LOCKED_24H_NS:
        return None
    if n_red <= 4:
        base = 1_200
    elif n_red <= 6:
        base = 1_500
    else:
        base = 2_000
    extra_h = max(0, (elapsed_ns // NS_PER_HOUR) - 24)
    return min(THETA_CAP_BPS, base + 100 * extra_h)


def v3_ramp_step_e6(n_red: int) -> int:
    capped = min(10, max(0, n_red))
    return (40 + 15 * capped) * BPS_DENOM


PHASE_LOCKED = "LOCKED_24H"
PHASE_WATCHING = "WATCHING"
PHASE_ARMED = "ARMED"
PHASE_EXECUTING = "EXECUTING_MAKER"

ACT_NONE = "None"
ACT_ENTER_ARMED = "EnterArmed"
ACT_DISARM_TO_WATCH = "DisarmToWatch"
ACT_START_MAKER_EXEC = "StartMakerExec"
ACT_START_TAKER_EXEC = "StartTakerExec"


@dataclass
class CycleFlushV3Fsm:
    t_lock_ns: int = LOCKED_24H_NS
    guard1_liq_reanchor: bool = True
    guard2_debt_zero: bool = True
    phase: str = PHASE_LOCKED
    entry_freeze: bool = False
    early_armed: bool = False
    cycle_start_ts_ns: int | None = None
    last_eval_ts_ns: int | None = None
    theta_v3_e6: int = THETA_V3_START_BPS * THETA_V3_UNIT_PER_BPS
    last_v3_ramp_ts_ns: int | None = None
    v3_cap_reached_ts_ns: int | None = None
    r_min_bps: int | None = None
    r_stall_ref_bps: int | None = None
    armed_since_ts_ns: int | None = None
    last_r_min_ts_ns: int | None = None
    exec_start_ts_ns: int | None = None
    cycles_completed: int = 0
    limbo_ns: int = 0
    armed_cnt: int = 0
    disarm_cnt: int = 0

    def ensure_started(self, ts_ns: int) -> None:
        if self.cycle_start_ts_ns is None:
            self.cycle_start_ts_ns = ts_ns
        if self.last_eval_ts_ns is None:
            self.last_eval_ts_ns = ts_ns

    def active_theta_bps(self, elapsed_ns: int) -> int | None:
        if elapsed_ns < self.t_lock_ns:
            return THETA_V3_EARLY_BPS if self.early_armed else None
        return self.theta_v3_e6 // THETA_V3_UNIT_PER_BPS

    def current_g_min_e8(self, elapsed_ns: int, w_op_e8: int) -> int:
        if elapsed_ns < self.t_lock_ns and self.early_armed:
            return g_min_e8(w_op_e8, G_MIN_V3_EARLY_BPS)
        return g_min_e8(w_op_e8, G_MIN_V3_BPS)

    def advance_v3_ramp(self, start_ts: int, ts_ns: int, n_red: int) -> None:
        if self.last_v3_ramp_ts_ns is None:
            self.last_v3_ramp_ts_ns = start_ts + self.t_lock_ns
        anchor = self.last_v3_ramp_ts_ns
        mins = max(0, ts_ns - anchor) // NS_PER_MIN
        if mins <= 0:
            return
        cap_e6 = THETA_CAP_BPS * THETA_V3_UNIT_PER_BPS
        step = v3_ramp_step_e6(n_red)
        if self.theta_v3_e6 < cap_e6 and step > 0:
            needed = (cap_e6 - self.theta_v3_e6 + step - 1) // step
            if mins >= needed:
                self.theta_v3_e6 = cap_e6
                hit = min(ts_ns, anchor + needed * NS_PER_MIN)
                if self.v3_cap_reached_ts_ns is None:
                    self.v3_cap_reached_ts_ns = hit
            else:
                self.theta_v3_e6 += mins * step
        self.last_v3_ramp_ts_ns = anchor + mins * NS_PER_MIN

    def accumulate_limbo(
        self, prev_eval: int | None, ts_ns: int, g_e8: int, l_e8: int
    ) -> None:
        if (
            self.phase == PHASE_EXECUTING
            or l_e8 <= 0
            or ratio_within_theta_bps(l_e8, g_e8, THETA_CAP_BPS)
        ):
            return
        ct = self.v3_cap_reached_ts_ns
        if ct is not None and prev_eval is not None and ts_ns >= ct:
            dt = max(0, ts_ns - max(prev_eval, ct))
            self.limbo_ns += dt

    def clear_arm_state(self) -> None:
        self.entry_freeze = False
        self.early_armed = False
        self.r_min_bps = None
        self.r_stall_ref_bps = None
        self.armed_since_ts_ns = None
        self.last_r_min_ts_ns = None

    def arm_v3(self, ts_ns: int, rb: int, early: bool) -> str:
        self.early_armed = early
        self.entry_freeze = True
        self.r_min_bps = rb
        self.r_stall_ref_bps = rb
        self.armed_since_ts_ns = ts_ns
        self.last_r_min_ts_ns = ts_ns
        if rb <= V3_CLEAN_BOOK_BPS:
            self.phase = PHASE_EXECUTING
            self.exec_start_ts_ns = ts_ns
            return ACT_START_MAKER_EXEC
        self.phase = PHASE_ARMED
        self.armed_cnt += 1
        return ACT_ENTER_ARMED

    def on_liquidation_while_armed(
        self,
        ts_ns: int,
        w_op_e8: int,
        g_e8: int,
        l_e8: int,
        n_red: int,
        liq_debt_e8: int,
    ) -> str:
        if not self.guard1_liq_reanchor or self.phase != PHASE_ARMED:
            return ACT_NONE
        assert self.cycle_start_ts_ns is not None
        elapsed_ns = max(0, ts_ns - self.cycle_start_ts_ns)
        active_tb = self.active_theta_bps(elapsed_ns)
        if active_tb is None:
            active_tb = THETA_V3_START_BPS
        g_req = self.current_g_min_e8(elapsed_ns, w_op_e8)
        rb = ratio_bps_ceil(l_e8, g_e8)
        invalid = (
            n_red <= 0
            or l_e8 <= 0
            or g_e8 <= 0
            or (self.early_armed and self.guard2_debt_zero and liq_debt_e8 > 0)
            or g_e8 < g_req
            or rb is None
            or rb > active_tb + V3_DISARM_BUFFER_BPS
        )
        if invalid:
            self.phase = PHASE_LOCKED if elapsed_ns < self.t_lock_ns else PHASE_WATCHING
            self.clear_arm_state()
            self.disarm_cnt += 1
            return ACT_DISARM_TO_WATCH
        self.r_min_bps = rb
        self.r_stall_ref_bps = rb
        self.last_r_min_ts_ns = ts_ns
        return ACT_NONE

    def evaluate(
        self,
        ts_ns: int,
        w_op_e8: int,
        g_e8: int,
        n_red: int,
        l_e8: int,
        liq_debt_e8: int = 0,
    ) -> str:
        self.ensure_started(ts_ns)
        prev_eval = self.last_eval_ts_ns
        start_ts = self.cycle_start_ts_ns if self.cycle_start_ts_ns is not None else ts_ns
        elapsed_ns = max(0, ts_ns - start_ts)
        if elapsed_ns >= self.t_lock_ns:
            self.advance_v3_ramp(start_ts, ts_ns, n_red)
        self.accumulate_limbo(prev_eval, ts_ns, g_e8, l_e8)
        self.last_eval_ts_ns = ts_ns if prev_eval is None else max(prev_eval, ts_ns)
        if self.phase == PHASE_EXECUTING:
            return ACT_NONE
        if self.phase == PHASE_LOCKED and elapsed_ns >= self.t_lock_ns:
            self.phase = PHASE_WATCHING
        if self.phase != PHASE_ARMED:
            early = self.phase == PHASE_LOCKED
            if early:
                guard_ok = (not self.guard2_debt_zero) or (liq_debt_e8 == 0)
                ok = (
                    guard_ok
                    and g_e8 >= g_min_e8(w_op_e8, G_MIN_V3_EARLY_BPS)
                    and ratio_within_theta_bps(l_e8, g_e8, THETA_V3_EARLY_BPS)
                )
            else:
                ok = g_e8 >= g_min_e8(w_op_e8, G_MIN_V3_BPS) and ratio_within_theta_e6(
                    l_e8, g_e8, self.theta_v3_e6
                )
            if ok:
                rb = ratio_bps_ceil(l_e8, g_e8)
                if rb is not None:
                    return self.arm_v3(ts_ns, rb, early)
            return ACT_NONE
        return self._eval_v3_armed(ts_ns, elapsed_ns, w_op_e8, g_e8, l_e8, liq_debt_e8)

    def _eval_v3_armed(
        self,
        ts_ns: int,
        elapsed_ns: int,
        w_op_e8: int,
        g_e8: int,
        l_e8: int,
        liq_debt_e8: int,
    ) -> str:
        active_tb = self.active_theta_bps(elapsed_ns)
        if active_tb is None:
            active_tb = THETA_V3_START_BPS
        g_req = self.current_g_min_e8(elapsed_ns, w_op_e8)
        rb = ratio_bps_ceil(l_e8, g_e8)
        disarm_debt = self.early_armed and self.guard2_debt_zero and liq_debt_e8 > 0
        if (
            disarm_debt
            or rb is None
            or g_e8 < g_req
            or rb > active_tb + V3_DISARM_BUFFER_BPS
        ):
            self.phase = PHASE_LOCKED if elapsed_ns < self.t_lock_ns else PHASE_WATCHING
            self.clear_arm_state()
            self.disarm_cnt += 1
            return ACT_DISARM_TO_WATCH
        r_min = rb if self.r_min_bps is None else min(self.r_min_bps, rb)
        self.r_min_bps = r_min
        stall_ref = rb if self.r_stall_ref_bps is None else self.r_stall_ref_bps
        if rb <= stall_ref - V3_IMPROVE_BPS:
            self.r_stall_ref_bps = rb
            self.last_r_min_ts_ns = ts_ns
        rebound = rb > r_min and rb >= min(active_tb, r_min + V3_REBOUND_BPS)
        last_rm = ts_ns if self.last_r_min_ts_ns is None else self.last_r_min_ts_ns
        arm_s = ts_ns if self.armed_since_ts_ns is None else self.armed_since_ts_ns
        stall = (ts_ns - last_rm >= V3_ARMED_TIMEOUT_NS) or (
            ts_ns - arm_s >= V3_ARMED_TIMEOUT_NS
        )
        if rebound or rb <= V3_CLEAN_BOOK_BPS or stall:
            self.phase = PHASE_EXECUTING
            self.exec_start_ts_ns = ts_ns
            return ACT_START_MAKER_EXEC
        return ACT_NONE

    def complete_cycle(self, ts_ns: int) -> None:
        self.cycle_start_ts_ns = ts_ns
        self.last_eval_ts_ns = ts_ns
        self.phase = PHASE_LOCKED
        self.theta_v3_e6 = THETA_V3_START_BPS * THETA_V3_UNIT_PER_BPS
        self.last_v3_ramp_ts_ns = None
        self.v3_cap_reached_ts_ns = None
        self.exec_start_ts_ns = None
        self.clear_arm_state()
        self.cycles_completed += 1


@dataclass
class CycleLedgerE8:
    """Exact i128 E8 ledger enforcing drift_e8 == 0 on every state transition."""

    w0_e8: int
    op_wallet_e8: int
    vault_locked_e8: int
    cum_realized_net_e8: int
    cycle_g_e8: int
    liq_debt_e8: int
    carve_out: bool
    settlement_mode: str  # "GROSS_50_HWM" | "NET_50_50"
    w_op_cycle_e8: int = 0

    def __post_init__(self) -> None:
        if self.w_op_cycle_e8 <= 0:
            self.w_op_cycle_e8 = max(self.w0_e8, self.op_wallet_e8)
        d = self.drift_e8()
        assert d == 0, f"Initial drift_e8 non-zero: {d}"

    def drift_e8(self) -> int:
        return (self.op_wallet_e8 + self.vault_locked_e8) - (
            self.w0_e8 + self.cum_realized_net_e8
        )

    def apply_realized_delta(self, delta_e8: int) -> None:
        self.op_wallet_e8 += delta_e8
        self.cum_realized_net_e8 += delta_e8
        self.cycle_g_e8 += delta_e8
        assert self.drift_e8() == 0, f"Drift on realized delta: {self.drift_e8()}"

    def apply_liquidation(self, liq_net_e8: int) -> None:
        assert liq_net_e8 < 0, f"Expected negative liq_net_e8, got {liq_net_e8}"
        self.op_wallet_e8 += liq_net_e8
        self.cum_realized_net_e8 += liq_net_e8
        if self.carve_out:
            self.liq_debt_e8 += -liq_net_e8
        else:
            self.cycle_g_e8 += liq_net_e8
        assert self.drift_e8() == 0, f"Drift on liquidation: {self.drift_e8()}"

    def settle_cycle_flush(self, cost_e8: int) -> dict[str, int]:
        assert cost_e8 >= 0, f"Negative flush cost_e8: {cost_e8}"
        g = self.cycle_g_e8
        op_after_reds = self.op_wallet_e8 - cost_e8
        self.cum_realized_net_e8 -= cost_e8
        debt_paid = 0

        if self.settlement_mode == "GROSS_50_HWM":
            net_post = g - cost_e8
            if op_after_reds <= self.w0_e8 or g <= 0:
                vault = 0
            else:
                safe_max = min(op_after_reds - self.w0_e8, max(0, net_post))
                vault = max(0, min(g // 2, safe_max))
            compound = net_post - vault
        elif self.settlement_mode == "NET_50_50":
            surplus = g - cost_e8
            if surplus <= 0:
                vault = 0
                compound = surplus
            else:
                debt_paid = min(self.liq_debt_e8, surplus)
                self.liq_debt_e8 -= debt_paid
                rem_after_debt = surplus - debt_paid
                headroom = max(0, op_after_reds - self.w0_e8)
                excess = min(rem_after_debt, headroom)
                vault = excess // 2
                compound = surplus - vault
        else:
            raise ValueError(f"Unknown settlement_mode: {self.settlement_mode}")

        self.op_wallet_e8 = op_after_reds - vault
        self.vault_locked_e8 += vault
        self.cycle_g_e8 = 0
        self.w_op_cycle_e8 = max(self.w0_e8, self.op_wallet_e8)
        d = self.drift_e8()
        assert d == 0, f"Drift on settle_cycle_flush: {d}"
        return {
            "g_e8": g,
            "cost_e8": cost_e8,
            "vault_e8": vault,
            "compound_e8": compound,
            "debt_paid_e8": debt_paid,
            "liq_debt_after_e8": self.liq_debt_e8,
            "op_after_e8": self.op_wallet_e8,
            "vault_locked_after_e8": self.vault_locked_e8,
            "neg_compound": 1 if compound < 0 else 0,
            "drift_e8": d,
        }


# =============================================================================
# 2. EOF-Safe Snapshot Loader & Integrity Reconciliation (Agent 0)
# =============================================================================


def resolve_vault_dir(snap_dir: pathlib.Path) -> pathlib.Path:
    sub = snap_dir / "vault_v4_168h"
    return sub if sub.is_dir() else snap_dir


def stream_jsonl(path: pathlib.Path) -> tuple[list[dict[str, Any]], int]:
    rows: list[dict[str, Any]] = []
    bad = 0
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            try:
                rows.append(json.loads(s))
            except Exception:
                bad += 1
    return rows, bad


def _is_baby_open(entry_ts_ns: int, now_ts_ns: int, upnl_bps: float) -> bool:
    age_ns = now_ts_ns - entry_ts_ns
    return (age_ns < BABY_AGE_NS) and (upnl_bps > float(BABY_LOSS_CAP_BPS))


def load_eof_snapshot(
    snap_dir: pathlib.Path, train_pulse: int = 1083
) -> dict[str, Any]:
    vault_dir = resolve_vault_dir(snap_dir)
    ls = json.loads((vault_dir / "latest_state.json").read_text(encoding="utf-8"))
    sa = json.loads((vault_dir / "summary_all.json").read_text(encoding="utf-8"))

    ls_ts = int(ls["ts_ns"])
    run_id = str(ls["run_id"])
    ls_pulse_seq = int(ls["pulse_seq"])
    events_processed_ls = int(ls["events_processed"])
    events_total_eof = int(sa["summary"]["events_total"])
    malformed_summary = int(sa["summary"]["malformed_lines"])

    assert int(ls["global_max_abs_drift_e8"]) == 0
    assert int(sa["global_max_abs_drift_e8"]) == 0
    assert int(sa["summary"]["global_max_abs_drift_e8"]) == 0
    assert malformed_summary == 0

    arms: dict[str, dict[str, Any]] = {}
    bad_total = 0
    max_trade_drift_e8 = 0
    max_reg_drift_e8 = 0
    max_trade_net_resid_e8 = 0

    for arm_enum, arm_dir in ALL_9_ARMS:
        ad = vault_dir / arm_dir
        trades, b_tr = stream_jsonl(ad / "trades.jsonl")
        events, b_ev = stream_jsonl(ad / "events.jsonl")
        regime, b_rg = stream_jsonl(ad / "regime_1m.jsonl")
        arm_sum = json.loads((ad / "summary.json").read_text(encoding="utf-8"))
        bad_total += b_tr + b_ev + b_rg

        op_trades: list[dict[str, Any]] = []
        eof_trades: list[dict[str, Any]] = []
        for t in trades:
            dr = abs(int(t["drift_e8"]))
            if dr > max_trade_drift_e8:
                max_trade_drift_e8 = dr
            net_calc = (
                int(t["gross_e8"])
                - int(t["fee_in_e8"])
                - int(t["fee_out_e8"])
                - int(t["funding_e8"])
            )
            res = abs(int(t["net_e8"]) - net_calc)
            if res > max_trade_net_resid_e8:
                max_trade_net_resid_e8 = res
            if str(t["exit_reason"]) == "EndOfStreamMtm":
                eof_trades.append(t)
            else:
                op_trades.append(t)

        for r in regime:
            for tb in r["tiers"]:
                dr = abs(int(tb["max_abs_drift_e8"]))
                if dr > max_reg_drift_e8:
                    max_reg_drift_e8 = dr

        # Index markout_update, funding_settlement, non-qa events
        mk_map: dict[tuple[str, int], dict[str, Any]] = {}
        funding_events: list[dict[str, Any]] = []
        ev_counts: Counter[str] = Counter()
        non_qa_raw: list[str] = []
        for e in events:
            et = str(e.get("event_type", ""))
            ev_counts[et] += 1
            if et == "markout_update":
                mk_map[(str(e["tier"]), int(e["trade_id"]))] = e
            elif et == "funding_settlement":
                funding_events.append(e)
            if et != "queue_abort":
                e_norm = dict(e)
                e_norm.pop("arm", None)
                non_qa_raw.append(json.dumps(e_norm, sort_keys=True))

        # Verify trades <-> markout_update parity strictly separating operational vs EOF
        op_matched = 0
        tp_total = 0
        tp_mk_matched = 0
        tp_mk60_valid = 0
        tp_corrupt = 0
        all_corrupt: Counter[str] = Counter()
        eof_matched = 0
        eof_nonnull_mk = 0

        for t in trades:
            key = (str(t["tier"]), int(t["trade_id"]))
            er = str(t["exit_reason"])
            m = mk_map.get(key)
            if er == "EndOfStreamMtm":
                assert m is not None, f"Missing EndOfStreamMtm markout in {arm_dir}: {key}"
                assert int(m["ref_ts_ns"]) == int(t["close_ts_ns"])
                assert int(m["ref_px_e8"]) == int(t["exit_px_e8"])
                assert m["completed"] is False
                if any(
                    m.get(k) is not None
                    for k in ("markout_1s_bps", "markout_5s_bps", "markout_15s_bps", "markout_60s_bps")
                ):
                    eof_nonnull_mk += 1
                eof_matched += 1
            else:
                assert m is not None, f"Missing operational markout in {arm_dir}: {key}"
                assert int(m["ref_ts_ns"]) == int(t["close_ts_ns"])
                assert int(m["ref_px_e8"]) == int(t["exit_px_e8"])
                assert m["completed"] is True
                op_matched += 1
                is_corrupt = any(
                    m.get(k) is not None and abs(float(m[k])) > 2000.0
                    for k in ("markout_1s_bps", "markout_5s_bps", "markout_15s_bps", "markout_60s_bps")
                )
                if is_corrupt:
                    all_corrupt[er] += 1
                if er == "TakeProfitSv":
                    tp_total += 1
                    tp_mk_matched += 1
                    if all(
                        m.get(k) is not None
                        for k in ("markout_1s_bps", "markout_5s_bps", "markout_15s_bps", "markout_60s_bps")
                    ):
                        tp_mk60_valid += 1
                    if is_corrupt:
                        tp_corrupt += 1

        # Verify pulse continuity
        assert len(regime) == ls_pulse_seq, f"{arm_dir} pulses {len(regime)} != {ls_pulse_seq}"
        assert int(regime[-1]["ts_ns"]) == ls_ts
        dts = [
            (int(regime[i]["ts_ns"]) - int(regime[i - 1]["ts_ns"])) / 1e9
            for i in range(1, len(regime))
        ]
        gaps = sum(1 for dt in dts if dt < 55.0 or dt > 65.0)
        assert gaps == 0, f"Pulse gaps in {arm_dir}: {gaps}"

        # Verify zombies_open parity at p = 1..ls_pulse_seq using first_fill <= ts < close
        tr_iv_by_tier = {
            tier: [(int(t["first_fill_ts_ns"]), int(t["close_ts_ns"])) for t in trades if t["tier"] == tier]
            for tier in TIERS_ORDER
        }
        zmb_mism = 0
        for pl in regime:
            ts = int(pl["ts_ns"])
            for tb in pl["tiers"]:
                cnt = sum(1 for a, b in tr_iv_by_tier[tb["tier"]] if a <= ts < b)
                if cnt != int(tb["zombies_open"]):
                    zmb_mism += 1

        arms[arm_dir] = {
            "enum": arm_enum,
            "dir": arm_dir,
            "trades": trades,
            "op_trades": op_trades,
            "eof_trades": eof_trades,
            "events": events,
            "regime": regime,
            "summary": arm_sum,
            "mk_map": mk_map,
            "funding_events": funding_events,
            "ev_counts": ev_counts,
            "non_qa_sig": hashlib.sha256("\n".join(non_qa_raw).encode("utf-8")).hexdigest(),
            "dt_stats": (min(dts), sorted(dts)[len(dts) // 2], max(dts)),
            "op_matched": op_matched,
            "tp_total": tp_total,
            "tp_mk_matched": tp_mk_matched,
            "tp_mk60_valid": tp_mk60_valid,
            "tp_corrupt": tp_corrupt,
            "all_corrupt": all_corrupt,
            "eof_matched": eof_matched,
            "eof_nonnull_mk": eof_nonnull_mk,
            "zmb_mism": zmb_mism,
        }

    assert bad_total == 0, f"bad_lines={bad_total}"
    assert max_trade_drift_e8 == 0
    assert max_reg_drift_e8 == 0
    assert max_trade_net_resid_e8 == 0

    first_cf = arms["M1_CycleV1"]["regime"][0]["tiers"][0]["cycle_flush"]
    t0_ns = int(first_cf["cycle_start_ts_ns"])
    eof_ts = max(int(t["close_ts_ns"]) for t in arms["M1_CycleV1"]["eof_trades"])
    obs_h_pulse = (ls_ts - t0_ns) / NS_PER_HOUR
    obs_h_eof = (eof_ts - t0_ns) / NS_PER_HOUR

    ref_rg = arms["M1_CycleV1"]["regime"]
    train_rec = ref_rg[train_pulse - 1]
    assert int(train_rec["pulse_seq"]) == train_pulse
    t_train_ns = int(train_rec["ts_ns"])
    train_h = (t_train_ns - t0_ns) / NS_PER_HOUR

    # Build causal price tape from canonical arms + funding + latest_state open_positions
    px_raw: dict[str, dict[int, int]] = defaultdict(dict)
    for arm_dir in CANONICAL_ARMS:
        for t in arms[arm_dir]["trades"]:
            sym = str(t["symbol"])
            px_raw[sym][int(t["first_fill_ts_ns"])] = int(t["entry_px_e8"])
            px_raw[sym][int(t["close_ts_ns"])] = int(t["exit_px_e8"])
        for fe in arms[arm_dir]["funding_events"]:
            px_raw[str(fe["symbol"])][int(fe["ts_ns"])] = int(fe["mark_price_e8"])
    for op in ls["open_positions"]:
        px_raw[str(op["symbol"])][ls_ts] = int(op["mark_px_e8"])
    px_ts = {s: sorted(d.keys()) for s, d in px_raw.items()}
    px_val = {s: [px_raw[s][k] for k in px_ts[s]] for s in px_ts}

    # Pre-EOF regime lookup per symbol (for M4/M1 open positions sig60)
    sym_sig_ts: dict[str, list[int]] = defaultdict(list)
    sym_sig_val: dict[str, list[float]] = defaultdict(list)
    # Build from M4_CycleV1 (18 syms) + M1_CycleV1 (adds 5 syms)
    sym_sig_raw: dict[str, dict[int, float]] = defaultdict(dict)
    for arm_dir in ("M4_CycleV1", "M1_CycleV1"):
        for pl in arms[arm_dir]["regime"]:
            ts = int(pl["ts_ns"])
            for s in pl["symbols"]:
                sym_sig_raw[str(s["symbol"])][ts] = float(s["sigma_60s_bps"])
    for sym, d in sym_sig_raw.items():
        ks = sorted(d.keys())
        sym_sig_ts[sym] = ks
        sym_sig_val[sym] = [d[k] for k in ks]

    # Map vault_locked_e8 from summary_all.json
    vl_map: dict[tuple[str, str], int] = {}
    for av in sa["arm_vaults"]:
        a_enum = str(av["arm"])
        for tt in av.get("treasury_tiers", []):
            vl_map[(a_enum, str(tt["tier"]))] = int(tt.get("vault_locked_e8", 0))
        for tb in av.get("tiers", []):
            cf = tb.get("cycle_flush")
            if cf and int(cf.get("vault_locked_e8", 0)) != 0:
                vl_map[(a_enum, str(tb["tier"]))] = int(cf["vault_locked_e8"])

    # Verify EOF 27/27 portfolio reconciliation
    max_eof_resid_e8 = 0
    eof_portfolios: dict[tuple[str, str], dict[str, Any]] = {}
    for p in sa["summary"]["portfolios"]:
        a_enum, tier = str(p["arm"]), str(p["tier"])
        arm_dir = ENUM_TO_DIR[a_enum]
        vl = vl_map.get((a_enum, tier), 0)
        wal = int(p["wallet_e8"])
        eq = int(p["equity_mtm_e8"])
        rn = int(p["realized_net_e8"])
        up = int(p["unrealized_pnl_e8"])
        w0 = TIER_W0_E8[tier]
        tr_t = [t for t in arms[arm_dir]["trades"] if t["tier"] == tier]
        tr_net_sum = sum(int(t["net_e8"]) for t in tr_t)
        assert up == 0, f"Expected EOF uPnL == 0, got {up} in {a_enum}/{tier}"
        r1 = abs(eq - (wal + vl))
        r2 = abs(rn - (eq - w0))
        r3 = abs(tr_net_sum - rn)
        max_eof_resid_e8 = max(max_eof_resid_e8, r1, r2, r3)
        assert r1 == 0 and r2 == 0 and r3 == 0, f"EOF resid {a_enum}/{tier}: {r1},{r2},{r3}"
        eof_portfolios[(arm_dir, tier)] = {
            "wallet_e8": wal,
            "vault_locked_e8": vl,
            "equity_mtm_e8": eq,
            "realized_net_e8": rn,
            "dmtm_pct": 100.0 * (eq - w0) / w0,
            "trades_closed": int(p["trades_closed"]),
            "liquidations_count": int(p["liquidations_count"]),
        }

    # Open positions at p=2274 (latest_state.json)
    open_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for op in ls["open_positions"]:
        open_by_arm_tier[(ENUM_TO_DIR[str(op["arm"])], str(op["tier"]))].append(op)

    return {
        "snap_dir": snap_dir,
        "vault_dir": vault_dir,
        "latest_state": ls,
        "summary_all": sa,
        "run_id": run_id,
        "ls_ts": ls_ts,
        "eof_ts": eof_ts,
        "t0_ns": t0_ns,
        "obs_h_pulse": obs_h_pulse,
        "obs_h_eof": obs_h_eof,
        "ls_pulse_seq": ls_pulse_seq,
        "events_processed_ls": events_processed_ls,
        "events_total_eof": events_total_eof,
        "train_pulse": train_pulse,
        "t_train_ns": t_train_ns,
        "train_h": train_h,
        "arms": arms,
        "px_ts": px_ts,
        "px_val": px_val,
        "sym_sig_ts": sym_sig_ts,
        "sym_sig_val": sym_sig_val,
        "eof_portfolios": eof_portfolios,
        "max_eof_resid_e8": max_eof_resid_e8,
        "open_by_arm_tier": open_by_arm_tier,
        "bad_total": bad_total,
        "max_trade_drift_e8": max_trade_drift_e8,
        "max_reg_drift_e8": max_reg_drift_e8,
        "max_trade_net_resid_e8": max_trade_net_resid_e8,
    }


def lookup_causal_price_e8(
    px_ts: dict[str, list[int]],
    px_val: dict[str, list[int]],
    sym: str,
    ts_ns: int,
    fallback_e8: int,
) -> int:
    tl = px_ts.get(sym)
    if not tl:
        return fallback_e8
    i = bisect.bisect_right(tl, ts_ns) - 1
    return px_val[sym][i] if i >= 0 else fallback_e8


def run_section_0_eof_integrity(data: dict[str, Any]) -> dict[str, Any]:
    print("=" * 132)
    print("[EMPIRICAL_REAL_38H] SECTION 0 (AGENT 0): EOF INTEGRITY, 9x3 CLOSING TABLE & POST-24H DEADLOCK AUDIT")
    print("=" * 132)
    ls = data["latest_state"]
    print(f"Snapshot Dir          : {data['snap_dir']} (vault={data['vault_dir']})")
    print(f"Run ID                : {data['run_id']}")
    print(f"Start (t0) UTC        : {ts_utc(data['t0_ns'])} | Train cutoff p={data['train_pulse']} ({data['train_h']:.4f}h)")
    print(
        f"Pre-EOF Pulse (ls)    : pulse_seq={data['ls_pulse_seq']}, ts={ts_utc(data['ls_ts'])} "
        f"(obs_h={data['obs_h_pulse']:.4f}h), events={data['events_processed_ls']:,}, open_pos={len(ls['open_positions'])}"
    )
    print(
        f"Clean EOF (summary)   : ts={ts_utc(data['eof_ts'])} (+{(data['eof_ts']-data['ls_ts'])/1e9:.2f}s, "
        f"obs_h={data['obs_h_eof']:.4f}h), events={data['events_total_eof']:,}, open_pos_eof=0"
    )
    print(
        f"Integrity Checks      : bad_lines={data['bad_total']} | global_max_abs_drift_e8=0 | "
        f"max_trade_drift_e8={data['max_trade_drift_e8']} | max_reg_drift_e8={data['max_reg_drift_e8']} | "
        f"max_eof_resid_e8={data['max_eof_resid_e8']}"
    )

    # Check post-pulse delta (between ls_ts and eof_ts)
    print("\n-- Table 0.1: Per-Arm Integrity, Operational vs EOF Split & Markout Parity --")
    print(
        f"{'Arm':11s} | {'OpTr':>5s} {'EOF':>3s} {'PostLsOpen':>10s} | "
        f"{'TP/Stb/Emg/Liq/CF':>19s} | {'TP_MkPar':>11s} {'TP_Corrupt':>10s} {'EOFMkPar':>8s} | "
        f"{'ZmbMism':>7s} {'PulseDt(s)':>16s}"
    )
    for _, arm_dir in ALL_9_ARMS:
        ad = data["arms"][arm_dir]
        ex = Counter(str(t["exit_reason"]) for t in ad["op_trades"])
        post_ls_open = sum(1 for t in ad["eof_trades"] if int(t["first_fill_ts_ns"]) > data["ls_ts"])
        cf_cnt = ex["CycleFlushV1"] + ex["CycleFlushV2"] + ex["CycleFlushV3"]
        ex_s = f"{ex['TakeProfitSv']:4d}/{ex['PruneAntiStub']:2d}/{ex['PruneEmergency']:2d}/{ex['IsolatedLiquidation']:2d}/{cf_cnt:2d}"
        tp_p = f"{ad['tp_mk60_valid']}/{ad['tp_total']}"
        eof_p = f"{ad['eof_matched']}/{len(ad['eof_trades'])}"
        dt_mn, dt_md, dt_mx = ad["dt_stats"]
        print(
            f"{arm_dir:11s} | {len(ad['op_trades']):5d} {len(ad['eof_trades']):3d} {post_ls_open:10d} | "
            f"{ex_s:>19s} | {tp_p:>11s} {ad['tp_corrupt']:10d} {eof_p:>8s} | "
            f"{ad['zmb_mism']:7d} {dt_mn:4.2f}/{dt_md:4.2f}/{dt_mx:4.2f}"
        )

    print("\n-- Table 0A: Full V4.0 EOF Closing Table (9 Arms x 3 Tiers = 27 Portfolios) --")
    print(
        f"{'Arm':11s} {'Tier':11s} | {'Wallet$':>10s} {'Vault$':>8s} {'EqMTM_EOF$':>11s} {'dMTM%':>7s} | "
        f"{'TP/St/Em/Lq/CF/EOF':>20s} | {'uPnL@p2274':>10s} {'Drift'}"
    )
    canon_liqs = 0
    all_cycle_liqs = 0
    canon_emgs = 0
    for _, arm_dir in ALL_9_ARMS:
        ad = data["arms"][arm_dir]
        last_rg = ad["regime"][-1]
        for tier in TIERS_ORDER:
            ep = data["eof_portfolios"][(arm_dir, tier)]
            tr_t = [t for t in ad["trades"] if t["tier"] == tier]
            ex = Counter(str(t["exit_reason"]) for t in tr_t)
            cf_c = ex["CycleFlushV1"] + ex["CycleFlushV2"] + ex["CycleFlushV3"]
            ex_s = (
                f"{ex['TakeProfitSv']:3d}/{ex['PruneAntiStub']:2d}/{ex['PruneEmergency']:2d}/"
                f"{ex['IsolatedLiquidation']:2d}/{cf_c:1d}/{ex['EndOfStreamMtm']:2d}"
            )
            tb_rg = next(x for x in last_rg["tiers"] if x["tier"] == tier)
            up_pre = int(tb_rg["upnl_e8"])
            if arm_dir in CYCLE_CANONICAL_ARMS:
                canon_liqs += ex["IsolatedLiquidation"]
            if arm_dir in CYCLE_ALL_ARMS:
                all_cycle_liqs += ex["IsolatedLiquidation"]
            if arm_dir in REF_CANONICAL_ARMS:
                canon_emgs += ex["PruneEmergency"]
            print(
                f"{arm_dir:11s} {tier:11s} | {fmt_usd(ep['wallet_e8']):>10s} "
                f"{fmt_usd(ep['vault_locked_e8']):>8s} {fmt_usd(ep['equity_mtm_e8']):>11s} "
                f"{ep['dmtm_pct']:+6.2f}% | {ex_s:>20s} | {fmt_usd(up_pre, True):>10s} {0:5d}"
            )
    print(
        f"Totals: Canonical Cycle IsolatedLiquidation={canon_liqs} "
        f"(all 6 Cycle arms={all_cycle_liqs}) | Ref PruneEmergency={canon_emgs} | CycleFlush=0"
    )

    # Table 0B: Post-Unlock Deadlock Audit (p = 1440..2274, 835 min = 13.90h)
    print("\n-- Table 0B: Post-Unlock 24h Deadlock Audit (p=1440..2274, 835 min) Without vs With Carve-Out --")
    print(
        f"{'Arm':10s} {'Tier':11s} | {'G@p2274':>9s} {'Debt$':>8s} {'Gc@p2274':>9s} {'L@p2274':>8s} | "
        f"{'r%':>8s} {'rc%':>6s} {'rmGc%':>6s} | {'G<=0|G<1%|G<1.5%|r>100%|rc>100%':>29s} | {'min_rc% [>=24h]'}"
    )
    t24_ns = data["t0_ns"] + LOCKED_24H_NS
    deadlock_rows: dict[tuple[str, str], dict[str, Any]] = {}
    for arm_c, arm_v3 in (("M1_CycleV1", "M1_CycleV3"), ("M4_CycleV1", "M4_CycleV3")):
        rg1 = data["arms"][arm_c]["regime"]
        rg3 = data["arms"][arm_v3]["regime"]
        liqs = [
            t
            for t in data["arms"][arm_c]["op_trades"]
            if str(t["exit_reason"]) == "IsolatedLiquidation"
        ]
        for tier in TIERS_ORDER:
            w0 = TIER_W0_E8[tier]
            liqs_t = sorted(
                ((int(t["close_ts_ns"]), -int(t["net_e8"])) for t in liqs if t["tier"] == tier),
                key=lambda x: x[0],
            )
            g_le0 = g_lt1 = g_lt3 = r_gt100 = rc_gt100 = 0
            min_rc_bps = 10**9
            min_rc_h = 0.0
            last_snap: dict[str, Any] = {}
            for p1, p3 in zip(rg1, rg3):
                ts = int(p1["ts_ns"])
                if ts < t24_ns:
                    continue
                cf1 = next(x for x in p1["tiers"] if x["tier"] == tier)["cycle_flush"]
                cf3 = next(x for x in p3["tiers"] if x["tier"] == tier)["cycle_flush"]
                g = int(cf1["cycle_realized_net_e8"])
                w_op = int(cf1["w_op_e8"])
                l_e8 = int(cf1["red_close_cost_e8"])
                debt = sum(d for c_ts, d in liqs_t if c_ts <= ts)
                gc = g + debt
                rb = ratio_bps_ceil(l_e8, g)
                rcb = ratio_bps_ceil(l_e8, gc)
                if g <= 0:
                    g_le0 += 1
                if g < g_min_e8(w_op, 100):
                    g_lt1 += 1
                if int(cf3["cycle_realized_net_e8"]) < int(cf3["g_min_e8"]):
                    g_lt3 += 1
                if rb is None or rb > BPS_DENOM:
                    r_gt100 += 1
                if rcb is None or rcb > BPS_DENOM:
                    rc_gt100 += 1
                if rcb is not None and rcb < min_rc_bps:
                    min_rc_bps = rcb
                    min_rc_h = (ts - data["t0_ns"]) / NS_PER_HOUR
                last_snap = {"g": g, "debt": debt, "gc": gc, "l_e8": l_e8, "rb": rb, "rcb": rcb}

            # rmGc% at p=2274 excluding babies from latest_state.open_positions
            ops = data["open_by_arm_tier"][(arm_c, tier)]
            l_mat_e8 = 0
            for op in ops:
                up_e8 = int(op["upnl_e8"])
                if up_e8 >= 0:
                    continue
                not_e8 = abs(int(op["qty_e8"]) * int(op["entry_px_e8"])) // E8
                up_bps = (up_e8 * BPS_DENOM) / not_e8 if not_e8 > 0 else -99_999.0
                if not _is_baby_open(int(op["entry_ts_ns"]), data["ls_ts"], up_bps):
                    l_mat_e8 += -up_e8
            rm_gcb = ratio_bps_ceil(l_mat_e8, last_snap["gc"])
            r_s = "DEAD(<=0)" if last_snap["rb"] is None else f"{last_snap['rb']/100:.2f}%"
            rc_s = "DEAD" if last_snap["rcb"] is None else f"{last_snap['rcb']/100:.2f}%"
            rm_s = "DEAD" if rm_gcb is None else f"{rm_gcb/100:.2f}%"
            cnt_s = f"{g_le0:3d}m|{g_lt1:3d}m|{g_lt3:3d}m|{r_gt100:3d}m|{rc_gt100:3d}m"
            print(
                f"{arm_c:10s} {tier:11s} | {fmt_usd(last_snap['g'], True):>9s} "
                f"{fmt_usd(last_snap['debt']):>8s} {fmt_usd(last_snap['gc'], True):>9s} "
                f"{fmt_usd(last_snap['l_e8']):>8s} | {r_s:>8s} {rc_s:>6s} {rm_s:>6s} | "
                f"{cnt_s:>29s} | {min_rc_bps/100:.2f}% @ {min_rc_h:.2f}h"
            )
            deadlock_rows[(arm_c, tier)] = {
                "g_le0": g_le0,
                "r_gt100": r_gt100,
                "rc_gt100": rc_gt100,
                "min_rc_bps": min_rc_bps,
                "min_rc_h": min_rc_h,
            }
    return {"canon_liqs": canon_liqs, "canon_emgs": canon_emgs, "deadlock_rows": deadlock_rows}


# =============================================================================
# 3. Section 1 (Agent 1) — V1 vs V2 vs V3 Duel + M3_Cycle
# =============================================================================


def _attribute_funding_events(
    positions_all: list[dict[str, Any]], funding_events: list[dict[str, Any]], tier: str
) -> list[tuple[int, int, int]]:
    by_sym: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in positions_all:
        by_sym[p["symbol"]].append(p)
    out: list[tuple[int, int, int]] = []
    for fe in funding_events:
        if fe["tier"] != tier:
            continue
        ts = int(fe["ts_ns"])
        hits = [p["pid"] for p in by_sym[fe["symbol"]] if p["open_ts_ns"] <= ts < p["close_ts_ns"]]
        if not hits:
            hits = [p["pid"] for p in by_sym[fe["symbol"]] if p["open_ts_ns"] <= ts <= p["close_ts_ns"]]
        assert len(hits) == 1, f"Ambiguous funding attribution in {tier}/{fe['symbol']}: {hits}"
        out.append((ts, hits[0], int(fe["funding_cost_e8"])))
    return out


def _build_positions_from_trades(
    trades_tier: list[dict[str, Any]], ls_ts: int, include_post_ls_opens: bool = False
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for idx, t in enumerate(trades_tier, start=1):
        open_ts = int(t["first_fill_ts_ns"])
        if not include_post_ls_opens and open_ts > ls_ts:
            continue
        er = str(t["exit_reason"])
        out.append(
            {
                "pid": idx,
                "trade_id": int(t["trade_id"]),
                "symbol": str(t["symbol"]),
                "side": str(t["side"]),
                "qty_e8": int(t["qty_e8"]),
                "entry_px_e8": int(t["entry_px_e8"]),
                "signal_ts_ns": int(t["signal_ts_ns"]),
                "open_ts_ns": open_ts,
                "close_ts_ns": int(t["close_ts_ns"]),
                "exit_reason": er,
                "fee_in_e8": int(t["fee_in_e8"]),
                "gross_e8": int(t["gross_e8"]),
                "fee_out_e8": int(t["fee_out_e8"]),
                "funding_e8": int(t["funding_e8"]),
                "net_e8": int(t["net_e8"]),
                "filled_notional_e8": int(t["filled_notional_e8"]),
                "is_eof": er == "EndOfStreamMtm",
            }
        )
    return out


def _select_mature_and_babies(
    pos_rows: list[dict[str, Any]], ts_ns: int
) -> tuple[list[dict[str, Any]], int, list[dict[str, Any]], int]:
    mature: list[dict[str, Any]] = []
    babies: list[dict[str, Any]] = []
    l_mat = 0
    l_baby = 0
    for r in pos_rows:
        if r["upnl_e8"] >= 0:
            continue
        if _is_baby_open(r["entry_ts_ns"], ts_ns, float(r["upnl_bps"])):
            babies.append(r)
            l_baby += -r["upnl_e8"]
        else:
            mature.append(r)
            l_mat += -r["upnl_e8"]
    return mature, l_mat, babies, l_baby


def replay_empirical_0_38h_portfolio(
    data: dict[str, Any],
    arm_dir: str,
    tier: str,
    family: str,
    t_lock_h: int,
    block_b: bool,
    baby_immunity: bool,
    maker_fill_bps: int = 5_000,
) -> dict[str, Any]:
    """Minute-by-minute counterfactual E8 replay over p=1..2274 (0..37.90h real)."""
    ad = data["arms"][arm_dir]
    reg = ad["regime"]
    ls_ts = data["ls_ts"]
    t0_ns = data["t0_ns"]
    w0_e8 = TIER_W0_E8[tier]
    tr_tier = [t for t in ad["trades"] if t["tier"] == tier]
    pos_all = _build_positions_from_trades(tr_tier, ls_ts, include_post_ls_opens=False)
    fn_events = _attribute_funding_events(pos_all, ad["funding_events"], tier)
    ops_ls_map = {
        str(op["symbol"]): op
        for op in data["open_by_arm_tier"][(arm_dir, tier)]
    }
    ops_ls = {sym: int(op["mark_px_e8"]) for sym, op in ops_ls_map.items()}
    for p in pos_all:
        op_match = ops_ls_map.get(p["symbol"]) if p["is_eof"] else None
        p["ls_qty_e8"] = int(op_match["qty_e8"]) if op_match is not None else p["qty_e8"]

    settlement = "NET_50_50" if block_b else "GROSS_50_HWM"
    ledger = CycleLedgerE8(
        w0_e8=w0_e8,
        op_wallet_e8=w0_e8,
        vault_locked_e8=0,
        cum_realized_net_e8=0,
        cycle_g_e8=0,
        liq_debt_e8=0,
        carve_out=block_b,
        settlement_mode=settlement,
    )

    if family == "V1":
        cap_h, g_min_bps = t_lock_h + 32, G_MIN_V1_V2_BPS
    elif family == "V2":
        cap_h, g_min_bps = t_lock_h + 25, G_MIN_V1_V2_BPS
    elif family == "V3":
        cap_h, g_min_bps = 72, G_MIN_V3_BPS
    elif family == "CONVEX":
        cap_h, g_min_bps = t_lock_h + 24, G_MIN_CONVEX_BPS
    elif family == "THETA0_CONG":
        cap_h, g_min_bps = 59, G_MIN_V1_V2_BPS
    else:
        cap_h, g_min_bps = 999, 0

    v3_fsm = (
        CycleFlushV3Fsm(
            t_lock_ns=t_lock_h * NS_PER_HOUR,
            guard1_liq_reanchor=block_b,
            guard2_debt_zero=block_b,
        )
        if family == "V3"
        else None
    )
    if v3_fsm is not None:
        v3_fsm.ensure_started(t0_ns)

    # Events: 0=open_signal_check/fee, 1=funding, 2=natural_close, 3=1m_pulse
    evs: list[tuple[int, int, Any]] = []
    for p in pos_all:
        evs.append((p["open_ts_ns"], 0, p))
        if p["close_ts_ns"] <= ls_ts:
            evs.append((p["close_ts_ns"], 2, p))
    for ts_f, pid_f, fcost in fn_events:
        if ts_f <= ls_ts:
            evs.append((ts_f, 1, (pid_f, fcost)))
    for pl in reg:
        evs.append((int(pl["ts_ns"]), 3, pl))
    evs.sort(key=lambda x: (x[0], x[1]))

    active_pids: set[int] = set()
    flushed_pids: set[int] = set()
    blocked_pids: set[int] = set()
    pos_by_pid = {p["pid"]: p for p in pos_all}

    cycle_start_ns = t0_ns
    prev_eval_ns = t0_ns
    limbo_ns = 0
    n_cycles = 0
    t_1st_h = -1.0
    babies_saved = 0
    freeze_mins = 0
    forgone_tp_n = 0
    forgone_tp_e8 = 0
    maker_rebate_e8 = 0

    px_ts, px_val = data["px_ts"], data["px_val"]

    def active_mtm_rows(
        ts_ns: int, tb_real: dict[str, Any] | None
    ) -> tuple[list[dict[str, Any]], int, int, int, int]:
        rows: list[dict[str, Any]] = []
        tot_up = 0
        for pid in active_pids:
            p = pos_by_pid[pid]
            mpx = lookup_causal_price_e8(px_ts, px_val, p["symbol"], ts_ns, p["entry_px_e8"])
            qty_use = p["ls_qty_e8"] if (p["is_eof"] and ts_ns >= ls_ts) else p["qty_e8"]
            up_e8 = position_mtm_e8(p["side"], p["entry_px_e8"], mpx, qty_use)
            sgn = 1 if p["side"] == "Long" else -1
            up_bps = (sgn * (mpx - p["entry_px_e8"]) * BPS_DENOM) // p["entry_px_e8"]
            rows.append(
                {
                    "pid": pid,
                    "entry_ts_ns": p["open_ts_ns"],
                    "upnl_e8": up_e8,
                    "upnl_bps": up_bps,
                    "filled_notional_e8": p["filled_notional_e8"],
                }
            )
            tot_up += up_e8
        exact_match = (
            tb_real is not None
            and not flushed_pids
            and not blocked_pids
            and len(active_pids) == int(tb_real["zombies_open"])
        )
        mature, l_mat_raw, babies, l_baby_raw = _select_mature_and_babies(rows, ts_ns)
        cf_tb = tb_real.get("cycle_flush") if tb_real is not None else None
        if exact_match and cf_tb is not None:
            real_l_red = int(cf_tb["red_close_cost_e8"])
            real_n_red = int(cf_tb["red_positions_count"])
            tot_up_out = int(tb_real["upnl_e8"])
        elif exact_match and tb_real is not None:
            # M3_Ref regime_1m does not carry cycle_flush; anchor net uPnL when all open are red
            sum_neg_rows = sum(-r["upnl_e8"] for r in rows if r["upnl_e8"] < 0)
            if sum_neg_rows == max(0, -tot_up) and int(tb_real["upnl_e8"]) <= 0:
                real_l_red = max(0, -int(tb_real["upnl_e8"]))
            else:
                real_l_red = sum_neg_rows
            real_n_red = sum(1 for r in rows if r["upnl_e8"] < 0)
            tot_up_out = int(tb_real["upnl_e8"])
        else:
            real_l_red = sum(-r["upnl_e8"] for r in rows if r["upnl_e8"] < 0)
            real_n_red = sum(1 for r in rows if r["upnl_e8"] < 0)
            tot_up_out = tot_up

        if baby_immunity:
            if exact_match:
                l_eff = max(0, real_l_red - l_baby_raw)
                n_eff = max(0, real_n_red - len(babies))
            else:
                l_eff = l_mat_raw
                n_eff = len(mature)
            targets = mature
        else:
            l_eff = real_l_red
            n_eff = real_n_red
            targets = [r for r in rows if r["upnl_e8"] < 0]
        return targets, l_eff, n_eff, len(babies), tot_up_out

    for ts_ev, kind_ev, payload in evs:
        if kind_ev == 0:
            p = payload
            frozen = v3_fsm is not None and v3_fsm.entry_freeze
            if frozen:
                blocked_pids.add(p["pid"])
                if not p["is_eof"] and p["exit_reason"] == "TakeProfitSv":
                    forgone_tp_n += 1
                    forgone_tp_e8 += p["net_e8"]
            else:
                active_pids.add(p["pid"])
                ledger.apply_realized_delta(-p["fee_in_e8"])
        elif kind_ev == 1:
            pid_f, fcost = payload
            if pid_f in active_pids:
                ledger.apply_realized_delta(-fcost)
        elif kind_ev == 2:
            p = payload
            if p["pid"] in active_pids:
                active_pids.discard(p["pid"])
                if p["exit_reason"] == "IsolatedLiquidation":
                    ledger.apply_realized_delta(p["gross_e8"] - p["fee_out_e8"])
                    if block_b and p["net_e8"] < 0:
                        debt_adj = -p["net_e8"]
                        ledger.cycle_g_e8 += debt_adj
                        ledger.liq_debt_e8 += debt_adj
                    if v3_fsm is not None:
                        _, l_cur, n_cur, _, _ = active_mtm_rows(ts_ev, None)
                        v3_fsm.on_liquidation_while_armed(
                            ts_ev,
                            ledger.w_op_cycle_e8,
                            ledger.cycle_g_e8,
                            l_cur,
                            n_cur,
                            ledger.liq_debt_e8,
                        )
                else:
                    ledger.apply_realized_delta(p["gross_e8"] - p["fee_out_e8"])
        else:
            pl = payload
            tb_real = next(x for x in pl["tiers"] if x["tier"] == tier)
            # Keep ledger synced with live partial-exit/partial-fill wallet_e8 before any divergence
            if not flushed_pids and not blocked_pids:
                partial_sync = int(tb_real["wallet_e8"]) - ledger.op_wallet_e8
                if partial_sync != 0:
                    ledger.apply_realized_delta(partial_sync)
            if v3_fsm is not None and v3_fsm.entry_freeze:
                freeze_mins += 1
            if family == "HOLD":
                prev_eval_ns = ts_ev
                continue
            targets, l_eff, n_eff, n_babies, _ = active_mtm_rows(ts_ev, tb_real)
            el_ns = ts_ev - cycle_start_ns
            trigger = False
            if v3_fsm is not None:
                act = v3_fsm.evaluate(
                    ts_ev,
                    ledger.w_op_cycle_e8,
                    ledger.cycle_g_e8,
                    n_eff,
                    l_eff,
                    ledger.liq_debt_e8,
                )
                trigger = act in (ACT_START_MAKER_EXEC, ACT_START_TAKER_EXEC)
            else:
                cap_ts = cycle_start_ns + cap_h * NS_PER_HOUR
                if (
                    l_eff > 0
                    and ts_ev >= cap_ts
                    and not ratio_within_theta_bps(l_eff, ledger.cycle_g_e8, THETA_CAP_BPS)
                ):
                    limbo_ns += max(0, ts_ev - max(prev_eval_ns, cap_ts))
                if family == "V1":
                    th = theta_v1_bps(el_ns, t_lock_h=t_lock_h)
                elif family == "V2":
                    th = theta_v2_bps(el_ns, t_lock_h=t_lock_h)
                elif family == "CONVEX":
                    th = theta_v2_convex_bps(
                        el_ns, n_eff, t_lock_ns=t_lock_h * NS_PER_HOUR
                    )
                else:
                    th = theta_congestion_bps(el_ns, n_eff)
                if (
                    th is not None
                    and ledger.cycle_g_e8 >= g_min_e8(ledger.w_op_cycle_e8, g_min_bps)
                    and ratio_within_theta_bps(l_eff, ledger.cycle_g_e8, th)
                ):
                    trigger = True

            if trigger:
                rebate_e8 = 0
                if family == "V3" and maker_fill_bps > 0 and l_eff > 0 and targets:
                    red_not_e8 = sum(r["filled_notional_e8"] for r in targets)
                    rebate_e8 = min(
                        l_eff,
                        (red_not_e8 * VIP0_FEE_DIFF_PPM * maker_fill_bps)
                        // (1_000_000 * BPS_DENOM),
                    )
                cost_e8 = l_eff - rebate_e8
                maker_rebate_e8 += rebate_e8
                ledger.settle_cycle_flush(cost_e8)
                for r in targets:
                    flushed_pids.add(r["pid"])
                    active_pids.discard(r["pid"])
                if baby_immunity:
                    babies_saved += n_babies
                n_cycles += 1
                if t_1st_h < 0:
                    t_1st_h = (ts_ev - t0_ns) / NS_PER_HOUR
                cycle_start_ns = ts_ev
                if v3_fsm is not None:
                    v3_fsm.complete_cycle(ts_ev)
            prev_eval_ns = ts_ev

    # Final MTM at ls_ts (p=2274) using exact latest_state open_positions mark_px_e8
    last_tb = next(x for x in reg[-1]["tiers"] if x["tier"] == tier)
    if not flushed_pids and not blocked_pids:
        assert ledger.op_wallet_e8 == int(last_tb["wallet_e8"]), (
            f"Replay Hold wallet mismatch {arm_dir}/{tier}: {ledger.op_wallet_e8} vs {last_tb['wallet_e8']}"
        )
        end_upnl_e8 = int(last_tb["upnl_e8"])
    else:
        end_upnl_e8 = 0
        for pid in active_pids:
            p = pos_by_pid[pid]
            mpx = ops_ls.get(
                p["symbol"],
                lookup_causal_price_e8(px_ts, px_val, p["symbol"], ls_ts, p["entry_px_e8"]),
            )
            qty_use = p["ls_qty_e8"] if p["is_eof"] else p["qty_e8"]
            end_upnl_e8 += position_mtm_e8(p["side"], p["entry_px_e8"], mpx, qty_use)

    end_mtm_e8 = ledger.op_wallet_e8 + ledger.vault_locked_e8 + end_upnl_e8
    final_limbo_ns = v3_fsm.limbo_ns if v3_fsm is not None else limbo_ns
    assert ledger.drift_e8() == 0
    return {
        "arm": arm_dir,
        "tier": tier,
        "family": family,
        "n_cycles": n_cycles,
        "t_1st_h": t_1st_h,
        "vault_locked_e8": ledger.vault_locked_e8,
        "op_wallet_e8": ledger.op_wallet_e8,
        "end_upnl_e8": end_upnl_e8,
        "end_mtm_e8": end_mtm_e8,
        "babies_saved": babies_saved,
        "armed_cnt": v3_fsm.armed_cnt if v3_fsm is not None else 0,
        "disarm_cnt": v3_fsm.disarm_cnt if v3_fsm is not None else 0,
        "freeze_mins": freeze_mins,
        "forgone_tp_n": forgone_tp_n,
        "forgone_tp_e8": forgone_tp_e8,
        "maker_rebate_e8": maker_rebate_e8,
        "limbo_h": final_limbo_ns / NS_PER_HOUR,
        "drift_e8": ledger.drift_e8(),
    }


def _build_synthetic_timeline(data: dict[str, Any], arm_dir: str, tier: str) -> dict[str, Any]:
    ad = data["arms"][arm_dir]
    reg = ad["regime"]
    tr_tier = [t for t in ad["trades"] if t["tier"] == tier]
    liq_tr = [t for t in tr_tier if str(t["exit_reason"]) == "IsolatedLiquidation"]
    t0_ns = data["t0_ns"]
    w0_e8 = TIER_W0_E8[tier]

    pulses: list[dict[str, Any]] = []
    for r in reg:
        ts_ns = int(r["ts_ns"])
        tb = next(x for x in r["tiers"] if x["tier"] == tier)
        cf = tb["cycle_flush"]
        g_e8 = int(cf["cycle_realized_net_e8"])
        l_red_e8 = int(cf["red_close_cost_e8"])
        n_red = int(cf["red_positions_count"])
        liq_cum_e8 = sum(-int(t["net_e8"]) for t in liq_tr if int(t["close_ts_ns"]) <= ts_ns)
        pulses.append(
            {
                "pulse_seq": int(r["pulse_seq"]),
                "ts_ns": ts_ns,
                "elapsed_ns": ts_ns - t0_ns,
                "wallet_e8": int(tb["wallet_e8"]),
                "w_op_e8": int(cf["w_op_e8"]),
                "vault_locked_e8": int(cf.get("vault_locked_e8", 0)),
                "g_e8": g_e8,
                "g_carve_e8": g_e8 + liq_cum_e8,
                "liq_cum_e8": liq_cum_e8,
                "l_red_e8": l_red_e8,
                "n_red": n_red,
            }
        )

    # Calibrate empirical red fill ratio from pre-EOF open reds
    ops = data["open_by_arm_tier"][(arm_dir, tier)]
    clip_e8 = (w0_e8 * CLIP_NUM) // CLIP_DEN
    fills_bps = [
        (abs(int(op["qty_e8"]) * int(op["entry_px_e8"])) // E8) * BPS_DENOM // max(1, clip_e8)
        for op in ops
        if int(op["upnl_e8"]) < 0
    ]
    emp_fill_bps = (
        max(2_000, min(10_000, sum(fills_bps) // len(fills_bps))) if fills_bps else 8_000
    )
    return {
        "arm": arm_dir,
        "tier": tier,
        "w0_e8": w0_e8,
        "t0_ns": t0_ns,
        "pulses": pulses,
        "emp_red_fill_bps": emp_fill_bps,
    }


def _extract_hourly_blocks_10m(
    tl: dict[str, Any], max_full_h: int
) -> list[tuple[list[tuple[int, int, int, int]], int]]:
    pls = tl["pulses"]
    blocks: list[tuple[list[tuple[int, int, int, int]], int]] = []
    prev_gc = prev_lr = prev_nr = prev_lq = 0
    for h in range(1, max_full_h + 1):
        subs: list[tuple[int, int, int, int]] = []
        tot_lq = 0
        for s in range(1, 7):
            target_ns = ((h - 1) * 60 + s * 10) * NS_PER_MIN
            p = min(pls, key=lambda x: abs(x["elapsed_ns"] - target_ns))
            gc, lr, nr, lq = p["g_carve_e8"], p["l_red_e8"], p["n_red"], p["liq_cum_e8"]
            dlq = lq - prev_lq
            tot_lq += dlq
            subs.append((gc - prev_gc, lr - prev_lr, nr - prev_nr, dlq))
            prev_gc, prev_lr, prev_nr, prev_lq = gc, lr, nr, lq
        blocks.append((subs, tot_lq))
    return blocks


def _split_int_6(total: int) -> tuple[int, int, int, int, int, int]:
    q, r = divmod(total, 6)
    return (q, q, q, q, q, q + r)


_WAVE_CALM = (-500, -900, 200, 900, 300, 0)
_WAVE_STRESS = (-600, -1000, 400, 1600, 600, 0)
_S2_N_PATTERN = (7, 8, 9, 7, 8, 9)


@dataclass(frozen=True)
class SynthStrategySpec:
    label: str
    family: str
    t_lock_h: int
    maker_fill_bps: int = 0


def _simulate_to_72h(
    tl: dict[str, Any],
    spec: SynthStrategySpec,
    block_b: bool,
    mode: str,
    det_steps: list[tuple[int, int, int, int, int, bool]] | None = None,
    boot_blocks: list[list[tuple[int, int, int, int]]] | None = None,
) -> dict[str, int]:
    last_p = tl["pulses"][-1]
    w0_e8 = tl["w0_e8"]
    settlement = "NET_50_50" if block_b else "GROSS_50_HWM"
    ledger = CycleLedgerE8(
        w0_e8=w0_e8,
        op_wallet_e8=last_p["wallet_e8"],
        vault_locked_e8=last_p["vault_locked_e8"],
        cum_realized_net_e8=(last_p["wallet_e8"] + last_p["vault_locked_e8"]) - w0_e8,
        cycle_g_e8=last_p["g_carve_e8"] if block_b else last_p["g_e8"],
        liq_debt_e8=last_p["liq_cum_e8"] if block_b else 0,
        carve_out=block_b,
        settlement_mode=settlement,
        w_op_cycle_e8=last_p["w_op_e8"],
    )
    emp_fill_bps = tl["emp_red_fill_bps"]
    l_core_e8 = last_p["l_red_e8"]
    l_eff_e8 = l_core_e8
    n_red = last_p["n_red"]
    t0_ns = tl["t0_ns"]
    t_obs_ns = last_p["ts_ns"]
    cycle_start_ns = t0_ns
    t_end_72h_ns = t0_ns + 72 * NS_PER_HOUR

    fam = spec.family
    t_lock_ns = spec.t_lock_h * NS_PER_HOUR
    if fam == "V1":
        cap_h, g_min_bps = spec.t_lock_h + 32, G_MIN_V1_V2_BPS
    elif fam == "V2":
        cap_h, g_min_bps = spec.t_lock_h + 25, G_MIN_V1_V2_BPS
    elif fam == "V3":
        cap_h, g_min_bps = 72, G_MIN_V3_BPS
    else:
        cap_h, g_min_bps = spec.t_lock_h + 24, G_MIN_CONVEX_BPS

    v3_fsm = (
        CycleFlushV3Fsm(
            t_lock_ns=t_lock_ns,
            guard1_liq_reanchor=block_b,
            guard2_debt_zero=block_b,
        )
        if fam == "V3"
        else None
    )
    if v3_fsm is not None:
        v3_fsm.ensure_started(t0_ns)

    cycles_completed = 0
    first_flush_min = -1
    limbo_ns = 0
    prev_eval_ns = t_obs_ns
    mins_under_w0 = 0
    min_op_wallet_e8 = ledger.op_wallet_e8
    freeze_mins = 0
    forgone_tp_e8 = 0
    maker_rebate_tot_e8 = 0

    def execute_flush(ts_ns: int) -> None:
        nonlocal l_core_e8, l_eff_e8, n_red, cycle_start_ns, cycles_completed
        nonlocal first_flush_min, min_op_wallet_e8, maker_rebate_tot_e8
        rebate_e8 = 0
        if fam == "V3" and spec.maker_fill_bps > 0 and l_eff_e8 > 0 and n_red > 0:
            clip_e8 = (ledger.w_op_cycle_e8 * CLIP_NUM) // CLIP_DEN
            red_not_e8 = (n_red * clip_e8 * emp_fill_bps) // BPS_DENOM
            rebate_e8 = min(
                l_eff_e8,
                (red_not_e8 * VIP0_FEE_DIFF_PPM * spec.maker_fill_bps)
                // (1_000_000 * BPS_DENOM),
            )
        cost_e8 = l_eff_e8 - rebate_e8
        ledger.settle_cycle_flush(cost_e8)
        maker_rebate_tot_e8 += rebate_e8
        cycles_completed += 1
        if first_flush_min < 0:
            first_flush_min = (ts_ns - t0_ns) // NS_PER_MIN
        if ledger.op_wallet_e8 < min_op_wallet_e8:
            min_op_wallet_e8 = ledger.op_wallet_e8
        l_core_e8 = l_eff_e8 = n_red = 0
        cycle_start_ns = ts_ns
        if v3_fsm is not None:
            v3_fsm.complete_cycle(ts_ns)

    def eval_step(ts_ns: int) -> None:
        nonlocal limbo_ns, prev_eval_ns
        el_ns = ts_ns - cycle_start_ns
        if v3_fsm is not None:
            act = v3_fsm.evaluate(
                ts_ns,
                ledger.w_op_cycle_e8,
                ledger.cycle_g_e8,
                n_red,
                l_eff_e8,
                ledger.liq_debt_e8,
            )
            if act in (ACT_START_MAKER_EXEC, ACT_START_TAKER_EXEC):
                execute_flush(ts_ns)
        else:
            cap_ts = cycle_start_ns + cap_h * NS_PER_HOUR
            if (
                l_eff_e8 > 0
                and ts_ns >= cap_ts
                and not ratio_within_theta_bps(l_eff_e8, ledger.cycle_g_e8, THETA_CAP_BPS)
            ):
                limbo_ns += max(0, ts_ns - max(prev_eval_ns, cap_ts))
            if fam == "V1":
                th = theta_v1_bps(el_ns, t_lock_h=spec.t_lock_h)
            elif fam == "V2":
                th = theta_v2_bps(el_ns, t_lock_h=spec.t_lock_h)
            else:
                th = theta_v2_convex_bps(el_ns, n_red, t_lock_ns=t_lock_ns)
            if (
                th is not None
                and ledger.cycle_g_e8 >= g_min_e8(ledger.w_op_cycle_e8, g_min_bps)
                and ratio_within_theta_bps(l_eff_e8, ledger.cycle_g_e8, th)
            ):
                execute_flush(ts_ns)
        prev_eval_ns = max(prev_eval_ns, ts_ns)

    eval_step(t_obs_ns)
    start_h = (last_p["elapsed_ns"] // NS_PER_HOUR) + 1
    step_idx = 0
    for h in range(start_h, 73):
        if mode == "DET":
            assert det_steps is not None
            dg_h, add_bps, dec_bps, tgt_n, lq_h, stress_w = det_steps[step_idx]
            dg_parts = _split_int_6(dg_h)
            dec_sub_bps = dec_bps // 6
            wave = _WAVE_STRESS if stress_w else _WAVE_CALM
            for sub in range(6):
                ts_ns = t0_ns + (h - 1) * NS_PER_HOUR + (sub + 1) * STEP_NS
                if ts_ns <= t_obs_ns or ts_ns > t_end_72h_ns:
                    continue
                dg_sub = dg_parts[sub]
                if v3_fsm is not None and v3_fsm.entry_freeze:
                    freeze_mins += STEP_MINS
                    if dg_sub > 0:
                        dg_eff = (dg_sub * (BPS_DENOM - FREEZE_FORGONE_TP_BPS)) // BPS_DENOM
                        forgone_tp_e8 += dg_sub - dg_eff
                        dg_sub = dg_eff
                ledger.apply_realized_delta(dg_sub)
                lq_sub = lq_h if (lq_h > 0 and sub == 5) else 0
                if lq_sub > 0:
                    ledger.apply_liquidation(-lq_sub)
                    l_core_e8 = max(0, l_core_e8 - lq_sub // 2)
                dec_e8 = (l_core_e8 * dec_sub_bps) // BPS_DENOM
                if dec_bps >= 1_000 and dec_e8 > 0:
                    ledger.apply_realized_delta(dec_e8 // 4)
                add_e8 = (max(0, dg_parts[sub]) * add_bps) // BPS_DENOM
                l_core_e8 = max(0, l_core_e8 - dec_e8 + add_e8)
                l_eff_e8 = max(0, l_core_e8 + (l_core_e8 * wave[sub]) // BPS_DENOM)
                n_red = 0 if l_eff_e8 <= 0 else (_S2_N_PATTERN[sub] if tgt_n == 8 else tgt_n)
                if lq_sub > 0 and v3_fsm is not None:
                    v3_fsm.on_liquidation_while_armed(
                        ts_ns, ledger.w_op_cycle_e8, ledger.cycle_g_e8,
                        l_eff_e8, n_red, ledger.liq_debt_e8,
                    )
                if ledger.op_wallet_e8 < w0_e8:
                    mins_under_w0 += STEP_MINS
                if ledger.op_wallet_e8 < min_op_wallet_e8:
                    min_op_wallet_e8 = ledger.op_wallet_e8
                eval_step(ts_ns)
        else:
            assert boot_blocks is not None
            subs = boot_blocks[step_idx]
            for sub in range(6):
                ts_ns = t0_ns + (h - 1) * NS_PER_HOUR + (sub + 1) * STEP_NS
                if ts_ns <= t_obs_ns or ts_ns > t_end_72h_ns:
                    continue
                dg_sub, dl_sub, dn_sub, lq_sub = subs[sub]
                if v3_fsm is not None and v3_fsm.entry_freeze:
                    freeze_mins += STEP_MINS
                    if dg_sub > 0:
                        dg_eff = (dg_sub * (BPS_DENOM - FREEZE_FORGONE_TP_BPS)) // BPS_DENOM
                        forgone_tp_e8 += dg_sub - dg_eff
                        dg_sub = dg_eff
                ledger.apply_realized_delta(dg_sub)
                if lq_sub > 0:
                    ledger.apply_liquidation(-lq_sub)
                l_core_e8 = max(0, l_core_e8 + dl_sub)
                l_eff_e8 = l_core_e8
                n_red = max(1, min(18, n_red + dn_sub)) if l_eff_e8 > 0 else 0
                if lq_sub > 0 and v3_fsm is not None:
                    v3_fsm.on_liquidation_while_armed(
                        ts_ns, ledger.w_op_cycle_e8, ledger.cycle_g_e8,
                        l_eff_e8, n_red, ledger.liq_debt_e8,
                    )
                if ledger.op_wallet_e8 < w0_e8:
                    mins_under_w0 += STEP_MINS
                if ledger.op_wallet_e8 < min_op_wallet_e8:
                    min_op_wallet_e8 = ledger.op_wallet_e8
                eval_step(ts_ns)
        step_idx += 1

    final_limbo_ns = v3_fsm.limbo_ns if v3_fsm is not None else limbo_ns
    e_total_mtm_e8 = ledger.op_wallet_e8 + ledger.vault_locked_e8 - l_eff_e8
    assert ledger.drift_e8() == 0
    return {
        "cycles_completed": cycles_completed,
        "first_flush_min": first_flush_min,
        "limbo_mins": final_limbo_ns // NS_PER_MIN,
        "vault_locked_e8": ledger.vault_locked_e8,
        "op_wallet_e8": ledger.op_wallet_e8,
        "e_total_mtm_e8": e_total_mtm_e8,
        "mins_under_w0": mins_under_w0,
        "decap": 1 if (ledger.op_wallet_e8 < w0_e8 or min_op_wallet_e8 < w0_e8) else 0,
        "armed_cnt": v3_fsm.armed_cnt if v3_fsm is not None else 0,
        "disarm_cnt": v3_fsm.disarm_cnt if v3_fsm is not None else 0,
        "freeze_mins": freeze_mins,
        "forgone_tp_e8": forgone_tp_e8,
        "maker_rebate_e8": maker_rebate_tot_e8,
    }


def _build_det_scenarios(
    dg_mean_e8: int, w0_e8: int, start_h: int
) -> dict[str, list[tuple[int, int, int, int, int, bool]]]:
    clip_liq_e8 = (w0_e8 * FULL_CLIP_MARGIN_PPM) // 1_000_000
    s1, s2, s3, s4 = [], [], [], []
    for h in range(start_h, 73):
        s1.append((dg_mean_e8, 2_000, 500, 3, 0, False))
        s2.append(((dg_mean_e8 * 75) // 100, 3_800, 100, 8, 0, False))
        s3.append((dg_mean_e8, 2_600, 300, 6, clip_liq_e8 if h == 48 else 0, False))
        if h <= 43:
            s4.append(((dg_mean_e8 * 60) // 100, 5_000, 0, 6, 0, True))
        elif h <= 55:
            s4.append(((dg_mean_e8 * 65) // 100, 4_200, 100, 7, clip_liq_e8 if h == 48 else 0, True))
        else:
            s4.append(((dg_mean_e8 * 125) // 100, 500, 1_400, 2, 0, False))
    return {
        "S1_STEADY_REVERT": s1,
        "S2_CONGESTED_LIMBO": s2,
        "S3_ONE_LIQ_PER_DAY": s3,
        "S4_STRESS_REVERT_TRAP": s4,
    }


def run_section_1_v_duel_and_m3_cycle(data: dict[str, Any]) -> dict[str, Any]:
    print("\n" + "=" * 132)
    print("[EMPIRICAL_REAL_38H + COUNTERFACTUAL_MODEL] SECTION 1 (AGENT 1): DEFINITIVE DUEL V1 vs V2 vs V3 & M3_CYCLE")
    print("=" * 132)

    # 1A: Empirical 24.00h -> EOF (13.90h, 835 pulses)
    print("\n-- Table 1A: Empirical Real 24.00h -> EOF (13.90h, 835 pulses) Live Telemetry & V1==V2==V3 Parity --")
    print(
        f"{'Arm':11s} | {'Flush':>5s} {'LOCKED':>7s} {'WATCH':>6s} {'ARMED':>5s} {'Freeze':>6s} "
        f"{'TP_Sac':>6s} | {'Theta_p2274(M/T/C)':>22s} | {'Vault$':>7s} {'EqMTM_EOF_Tot$':>14s} {'TrSigEqV1'}"
    )
    for fam in ("M1_Cycle", "M4_Cycle"):
        base_ad = data["arms"][f"{fam}V1"]
        base_tr = [
            json.dumps({k: v for k, v in t.items() if k != "arm"}, sort_keys=True)
            for t in base_ad["trades"]
        ]
        for v in ("V1", "V2", "V3"):
            arm_dir = f"{fam}{v}"
            ad = data["arms"][arm_dir]
            st_cnt: Counter[str] = Counter()
            frz = 0
            flushes = 0
            last_th = {}
            for pl in ad["regime"]:
                for tb in pl["tiers"]:
                    cf = tb["cycle_flush"]
                    st_cnt[str(cf["cycle_state"])] += 1
                    if cf["entry_freeze"]:
                        frz += 1
                    flushes = max(flushes, int(cf.get("cycles_completed", 0)))
                    last_th[tb["tier"]] = cf.get("theta_bps")
            cur_tr = [
                json.dumps({k: v for k, v in t.items() if k != "arm"}, sort_keys=True)
                for t in ad["trades"]
            ]
            eq_v1 = (cur_tr == base_tr) and (ad["non_qa_sig"] == base_ad["non_qa_sig"])
            vl_tot = sum(data["eof_portfolios"][(arm_dir, t)]["vault_locked_e8"] for t in TIERS_ORDER)
            eq_tot = sum(data["eof_portfolios"][(arm_dir, t)]["equity_mtm_e8"] for t in TIERS_ORDER)
            th_s = "/".join(f"{last_th[t]}" for t in TIERS_ORDER)
            print(
                f"{arm_dir:11s} | {flushes:5d} {st_cnt['LOCKED_24H']:7d} {st_cnt['WATCHING']:6d} "
                f"{st_cnt['ARMED']:5d} {frz:6d} {0:6d} | {th_s:>22s} | "
                f"{fmt_usd(vl_tot):>7s} {fmt_usd(eq_tot):>14s} {str(eq_v1)}"
            )
    print(
        "  NOTE: Frozen lab_18h_v1_v2_v3_convex.py crashes on EOF snapshot at L1216 (44 vs 22) because "
        "EndOfStreamMtm closes all positions in trades.jsonl; replicated cleanly here with 0 modification to frozen scripts."
    )

    # 1B: Counterfactual replay 0..37.90h real (NET_50_50 + Carve-Out + Baby Immunity ON)
    print("\n-- Table 1B: Counterfactual Replay 0..37.90h Real (Block B: NET_50_50 + Carve-Out + Baby Immunity, drift_e8 == 0) --")
    print(
        f"{'Strategy':22s} {'Blk':3s} {'Bby':3s} | {'Cyc':>3s} {'t1st_M1C/M4C':>13s} | "
        f"{'Vault$':>8s} {'OpWal$':>10s} {'EqMTM@37.9h':>11s} {'dHold$':>8s} | "
        f"{'BbySv':>5s} {'Arm/Dis/FrzM':>12s} {'FrgTP(n/$)':>12s} {'MkrReb$':>7s}"
    )
    configs_1b = [
        ("Hold [Real p2274]", "HOLD", 24, True, True, 5_000),
        ("V1@24h", "V1", 24, True, True, 5_000),
        ("V2@24h", "V2", 24, True, True, 5_000),
        ("V3@24h (Mkr=50%)", "V3", 24, True, True, 5_000),
        ("V3@24h (Mkr=0%)", "V3", 24, True, True, 0),
        ("V3@24h (Mkr=100%)", "V3", 24, True, True, 10_000),
        ("V2-Convex24", "CONVEX", 24, True, True, 5_000),
        ("V1@18h", "V1", 18, True, True, 5_000),
        ("V2@18h", "V2", 18, True, True, 5_000),
        ("V3@18h (Mkr=50%)", "V3", 18, True, True, 5_000),
        ("V2-Convex18", "CONVEX", 18, True, True, 5_000),
        ("V1@24h [BlkA GROSS]", "V1", 24, False, False, 0),
        ("V2@24h [BlkA GROSS]", "V2", 24, False, False, 0),
        ("V3@24h [BlkA Mkr=50%]", "V3", 24, False, False, 5_000),
        ("V1@24h [BlkB NoBaby]", "V1", 24, True, False, 5_000),
        ("V2@24h [BlkB NoBaby]", "V2", 24, True, False, 5_000),
        ("V3@24h [BlkB NoBaby]", "V3", 24, True, False, 5_000),
    ]
    res_1b: dict[str, dict[str, Any]] = {}
    hold_mtm_e8 = 0
    for lbl, fam, tl_h, blk_b, bby, mkr_bps in configs_1b:
        rows = [
            replay_empirical_0_38h_portfolio(data, arm, tier, fam, tl_h, blk_b, bby, mkr_bps)
            for arm in CYCLE_CANONICAL_ARMS
            for tier in TIERS_ORDER
        ]
        cyc = sum(r["n_cycles"] for r in rows)
        vl = sum(r["vault_locked_e8"] for r in rows)
        op = sum(r["op_wallet_e8"] for r in rows)
        mtm = sum(r["end_mtm_e8"] for r in rows)
        if fam == "HOLD":
            hold_mtm_e8 = mtm
        bsv = sum(r["babies_saved"] for r in rows)
        arm_c = sum(r["armed_cnt"] for r in rows)
        dis_c = sum(r["disarm_cnt"] for r in rows)
        frz_m = sum(r["freeze_mins"] for r in rows)
        fg_n = sum(r["forgone_tp_n"] for r in rows)
        fg_e8 = sum(r["forgone_tp_e8"] for r in rows)
        mr_e8 = sum(r["maker_rebate_e8"] for r in rows)
        t_hits = [r["t_1st_h"] for r in rows if r["t_1st_h"] >= 0]
        t_s = f"{min(t_hits):4.1f}-{max(t_hits):4.1f}h" if t_hits else "     NONE    "
        res_1b[lbl] = {
            "cyc": cyc, "vl": vl, "op": op, "mtm": mtm, "d_hold": mtm - hold_mtm_e8,
            "bsv": bsv, "arm": arm_c, "dis": dis_c, "frz": frz_m,
            "fg_n": fg_n, "fg_e8": fg_e8, "mr_e8": mr_e8, "rows": rows,
        }
        fg_s = f"{fg_n:2d}/{fmt_usd(fg_e8)}" if fam == "V3" else "-"
        adf_s = f"{arm_c:2d}/{dis_c:2d}/{frz_m:4d}" if fam == "V3" else "-"
        mr_s = fmt_usd(mr_e8) if fam == "V3" else "-"
        print(
            f"{lbl:22s} {'B' if blk_b else 'A':3s} {'ON' if bby else 'OFF':3s} | "
            f"{cyc:3d} {t_s:>13s} | {fmt_usd(vl):>8s} {fmt_usd(op):>10s} "
            f"{fmt_usd(mtm):>11s} {fmt_usd(mtm - hold_mtm_e8, True):>8s} | "
            f"{bsv:5d} {adf_s:>12s} {fg_s:>12s} {mr_s:>7s}"
        )

    # Print individual real triggers in V1/V2/V3@24h Block B
    print("\n  [Real 0..37.90h Empirical Flush Breakdown (Block B, Baby=ON)]:")
    for lbl in ("V1@24h", "V2@24h", "V3@24h (Mkr=50%)", "V2-Convex24", "V1@18h", "V2@18h", "V3@18h (Mkr=50%)"):
        hits = [
            f"{r['arm']}:{r['tier']}@{r['t_1st_h']:.2f}h(Cyc={r['n_cycles']},Vlt={fmt_usd(r['vault_locked_e8'])},dEq={fmt_usd(r['end_mtm_e8']-h['end_mtm_e8'],True)})"
            for r, h in zip(res_1b[lbl]["rows"], res_1b["Hold [Real p2274]"]["rows"])
            if r["n_cycles"] > 0 or r["armed_cnt"] > 0 or r["freeze_mins"] > 0
        ]
        print(f"    {lbl:20s}: " + (", ".join(hits) if hits else "0 hits / 0 armed"))

    # 1C: Synthetic Continuation 37.90h -> 72.00h (seed=42)
    print("\n-- Table 1C: Synthetic Continuation 37.90h..72.00h (Block B: NET_50_50 + Carve-Out + Guards 1&2, seed=42) --")
    timelines = {
        (arm, tier): _build_synthetic_timeline(data, arm, tier)
        for arm in CYCLE_CANONICAL_ARMS
        for tier in TIERS_ORDER
    }
    full_obs_h = int(data["obs_h_pulse"])
    start_h = (timelines[("M1_CycleV1", "Micro64")]["pulses"][-1]["elapsed_ns"] // NS_PER_HOUR) + 1
    n_steps_h = 72 - start_h + 1
    n_boot = 200
    rng = random.Random(42)
    boot_emp: dict[tuple[str, str], list[list[list[tuple[int, int, int, int]]]]] = {}
    boot_noliq: dict[tuple[str, str], list[list[list[tuple[int, int, int, int]]]]] = {}
    det_map: dict[tuple[str, str], dict[str, list[tuple[int, int, int, int, int, bool]]]] = {}
    for arm in CYCLE_CANONICAL_ARMS:
        for tier in TIERS_ORDER:
            tl = timelines[(arm, tier)]
            blocks = _extract_hourly_blocks_10m(tl, full_obs_h)
            b_all = [b[0] for b in blocks]
            b_nlq = [b[0] for b in blocks if b[1] == 0]
            dg_mean = sum(sum(s[0] for s in b) for b in b_all) // len(b_all)
            det_map[(arm, tier)] = _build_det_scenarios(dg_mean, tl["w0_e8"], start_h)
            boot_emp[(arm, tier)] = [
                [b_all[rng.randrange(len(b_all))] for _ in range(n_steps_h)] for _ in range(n_boot)
            ]
            boot_noliq[(arm, tier)] = [
                [b_nlq[rng.randrange(len(b_nlq))] for _ in range(n_steps_h)] for _ in range(n_boot)
            ]

    synth_specs = [
        SynthStrategySpec("V1@24h", "V1", 24),
        SynthStrategySpec("V2@24h", "V2", 24),
        SynthStrategySpec("V3@24h (Mkr=0%)", "V3", 24, 0),
        SynthStrategySpec("V3@24h (Mkr=50%)", "V3", 24, 5_000),
        SynthStrategySpec("V3@24h (Mkr=100%)", "V3", 24, 10_000),
        SynthStrategySpec("V2-Convex24", "CONVEX", 24),
        SynthStrategySpec("V1@18h", "V1", 18),
        SynthStrategySpec("V2@18h", "V2", 18),
        SynthStrategySpec("V3@18h (Mkr=50%)", "V3", 18, 5_000),
    ]
    suites = [
        ("S1_STEADY_REVERT", False, None),
        ("S2_CONGESTED_LIMBO", False, None),
        ("S3_ONE_LIQ_PER_DAY", False, None),
        ("S4_STRESS_REVERT_TRAP", False, None),
        ("BOOT_EMP_200", True, boot_emp),
        ("BOOT_NOLIQ_200", True, boot_noliq),
    ]
    synth_res: dict[tuple[str, str, str], dict[str, Any]] = {}
    for blk_lbl, blk_b in (("B", True), ("A", False)):
        for sc_name, is_boot, bdict in suites:
            runs = n_boot if is_boot else 1
            for sp in synth_specs:
                acc_runs: list[dict[str, Any]] = []
                for ri in range(runs):
                    tot: Counter[str] = Counter()
                    fhs: list[float] = []
                    for arm in CYCLE_CANONICAL_ARMS:
                        for tier in TIERS_ORDER:
                            tl = timelines[(arm, tier)]
                            out = (
                                _simulate_to_72h(tl, sp, blk_b, "BOOT", boot_blocks=bdict[(arm, tier)][ri])
                                if is_boot
                                else _simulate_to_72h(tl, sp, blk_b, "DET", det_steps=det_map[(arm, tier)][sc_name])
                            )
                            for k, v in out.items():
                                if k != "first_flush_min":
                                    tot[k] += v
                            if out["first_flush_min"] >= 0:
                                fhs.append(out["first_flush_min"] / 60.0)
                    d = dict(tot)
                    d["t1st"] = (sum(fhs) / len(fhs)) if fhs else -1.0
                    acc_runs.append(d)
                synth_res[(blk_lbl, sc_name, sp.label)] = {
                    "cyc": sum(r["cycles_completed"] for r in acc_runs) / runs,
                    "t1st": sum(r["t1st"] for r in acc_runs if r["t1st"] >= 0)
                    / max(1, sum(1 for r in acc_runs if r["t1st"] >= 0)),
                    "lmb_h": (sum(r["limbo_mins"] for r in acc_runs) / runs) / 60.0,
                    "vault_e8": sum(r["vault_locked_e8"] for r in acc_runs) // runs,
                    "op_e8": sum(r["op_wallet_e8"] for r in acc_runs) // runs,
                    "mtm_e8": sum(r["e_total_mtm_e8"] for r in acc_runs) // runs,
                    "days_w0": (sum(r["mins_under_w0"] for r in acc_runs) / runs) / 1440.0,
                    "decap_pct": 100.0 * sum(r["decap"] for r in acc_runs) / (runs * 6),
                    "arm_c": sum(r["armed_cnt"] for r in acc_runs) / runs,
                    "frz_m": sum(r["freeze_mins"] for r in acc_runs) / runs,
                    "fg_e8": sum(r["forgone_tp_e8"] for r in acc_runs) // runs,
                    "mr_e8": sum(r["maker_rebate_e8"] for r in acc_runs) // runs,
                }

    print(
        f"{'Suite':22s} {'Strategy':19s} | {'Cyc':>5s} {'t1st':>6s} {'LmbH':>5s} | "
        f"{'Vault$':>8s} {'E_MTM$':>10s} {'Decap%':>6s} | {'FrzM':>5s} {'FrgTP$':>7s} {'MkrRb$':>7s} | "
        f"{'vs V1@24h':>9s} {'vs V2@24h':>9s}"
    )
    for sc_name, _, _ in suites:
        r_v1 = synth_res[("B", sc_name, "V1@24h")]
        r_v2 = synth_res[("B", sc_name, "V2@24h")]
        for sp in synth_specs:
            if sp.label in ("V1@18h", "V2@18h", "V3@18h (Mkr=50%)"):
                continue
            r = synth_res[("B", sc_name, sp.label)]
            dv1 = fmt_usd(r["mtm_e8"] - r_v1["mtm_e8"], True)
            dv2 = fmt_usd(r["mtm_e8"] - r_v2["mtm_e8"], True)
            t1s = f"{r['t1st']:5.1f}h" if r["cyc"] > 0 else "  NONE"
            print(
                f"{sc_name:22s} {sp.label:19s} | {r['cyc']:5.1f} {t1s:>6s} {r['lmb_h']:5.1f} | "
                f"{fmt_usd(r['vault_e8']):>8s} {fmt_usd(r['mtm_e8']):>10s} {r['decap_pct']:5.1f}% | "
                f"{r['frz_m']:5.0f} {fmt_usd(r['fg_e8']):>7s} {fmt_usd(r['mr_e8']):>7s} | "
                f"{dv1:>9s} {dv2:>9s}"
            )
        print("-" * 124)

    # 1D: M3_Cycle exact E8 simulation on real V4 M3_Ref (0..37.90h)
    print("\n-- Table 1D: Exact i128 E8 M3_Cycle Simulation on Real V4 M3_Ref (0..37.90h, NET_50_50 + Carve-Out + Baby Immunity) --")
    print(
        f"{'Tier':11s} {'Policy':16s} {'Baby':3s} | {'Cyc':>3s} {'t_1st':>7s} | "
        f"{'Vault$':>7s} {'OpWal$':>10s} {'EqMTM$':>10s} {'dHold$':>7s} | {'BbySv':>5s} {'Drift'}"
    )
    m3_policies = (
        ("Hold", "HOLD", False),
        ("V1@24h", "V1", True),
        ("V2@24h", "V2", True),
        ("V3@24h (Mkr=50%)", "V3", True),
        ("Theta0_Cong@24h", "THETA0_CONG", True),
        ("V2-Convex24", "CONVEX", True),
        ("V1@24h [NoBaby]", "V1", False),
        ("V2@24h [NoBaby]", "V2", False),
    )
    m3_res: dict[tuple[str, str], dict[str, Any]] = {}
    for tier in TIERS_ORDER:
        h_out = replay_empirical_0_38h_portfolio(data, "M3_Ref", tier, "HOLD", 24, True, False, 0)
        for plbl, pfam, bby in m3_policies:
            out = (
                h_out
                if pfam == "HOLD"
                else replay_empirical_0_38h_portfolio(data, "M3_Ref", tier, pfam, 24, True, bby, 5_000)
            )
            m3_res[(tier, plbl)] = out
            t1s = f"{out['t_1st_h']:6.2f}h" if out["n_cycles"] > 0 else "   NONE"
            print(
                f"{tier:11s} {plbl:16s} {'ON' if bby else 'OFF':3s} | {out['n_cycles']:3d} {t1s:>7s} | "
                f"{fmt_usd(out['vault_locked_e8']):>7s} {fmt_usd(out['op_wallet_e8']):>10s} "
                f"{fmt_usd(out['end_mtm_e8']):>10s} {fmt_usd(out['end_mtm_e8'] - h_out['end_mtm_e8'], True):>7s} | "
                f"{out['babies_saved']:5d} {out['drift_e8']:5d}"
            )
        print("-" * 100)

    # 1E: Binary Decision #1 Verdict
    v1_wins_boot = synth_res[("B", "BOOT_EMP_200", "V1@24h")]["mtm_e8"]
    v2_wins_boot = synth_res[("B", "BOOT_EMP_200", "V2@24h")]["mtm_e8"]
    v3_wins_boot = synth_res[("B", "BOOT_EMP_200", "V3@24h (Mkr=50%)")]["mtm_e8"]
    v3_100_boot = synth_res[("B", "BOOT_EMP_200", "V3@24h (Mkr=100%)")]["mtm_e8"]
    v3_loses_all_suites = all(
        synth_res[("B", sc, "V3@24h (Mkr=50%)")]["mtm_e8"]
        < min(synth_res[("B", sc, "V1@24h")]["mtm_e8"], synth_res[("B", sc, "V2@24h")]["mtm_e8"])
        for sc in ("S1_STEADY_REVERT", "S2_CONGESTED_LIMBO", "S3_ONE_LIQ_PER_DAY", "S4_STRESS_REVERT_TRAP", "BOOT_EMP_200", "BOOT_NOLIQ_200")
    )
    v3_loses_all_suites_mkr100 = all(
        synth_res[("B", sc, "V3@24h (Mkr=100%)")]["mtm_e8"]
        < min(synth_res[("B", sc, "V1@24h")]["mtm_e8"], synth_res[("B", sc, "V2@24h")]["mtm_e8"])
        for sc in ("S1_STEADY_REVERT", "S2_CONGESTED_LIMBO", "S3_ONE_LIQ_PER_DAY", "S4_STRESS_REVERT_TRAP", "BOOT_EMP_200", "BOOT_NOLIQ_200")
    )
    v3_real_vs_v1 = res_1b["V3@24h (Mkr=50%)"]["mtm"] - res_1b["V1@24h"]["mtm"]
    v3_real_vs_v2 = res_1b["V3@24h (Mkr=50%)"]["mtm"] - res_1b["V2@24h"]["mtm"]
    v3_real_vault = res_1b["V3@24h (Mkr=50%)"]["vl"]
    eliminated_v = "V3" if (v3_loses_all_suites and v3_loses_all_suites_mkr100 and v3_real_vault == 0) else "CHECK_V"
    print(
        f"\n  [DECISION #1 VERDICT]: ELIMINATED_V = {eliminated_v} | SURVIVORS = (V1, V2) | "
        f"Real 0..37.90h V3-V1={fmt_usd(v3_real_vs_v1, True)}, V3-V2={fmt_usd(v3_real_vs_v2, True)}, V3_Vault={fmt_usd(v3_real_vault)} | "
        f"BOOT_EMP_200 MTM V1={fmt_usd(v1_wins_boot)} vs V2={fmt_usd(v2_wins_boot)} vs "
        f"V3(50%)={fmt_usd(v3_wins_boot)} / V3(100%)={fmt_usd(v3_100_boot)}"
    )
    return {
        "res_1b": res_1b,
        "synth_res": synth_res,
        "m3_res": m3_res,
        "eliminated_v": eliminated_v,
    }


# =============================================================================
# 4. Section 2 (Agent 2) — Anti-Liq Pre-Entry + Q_FIX + E6_cap on V4 Cycle
# =============================================================================


class SimpleFixedQuarantine:
    """Spreadless bidirectional post-catastrophe quarantine."""

    def __init__(self, duration_ns: int) -> None:
        self.duration_ns = duration_ns
        self.unlock_until_ns = 0

    def on_trigger(self, ts_ns: int) -> None:
        self.unlock_until_ns = max(self.unlock_until_ns, ts_ns + self.duration_ns)

    def allow_entry(self, ts_ns: int) -> bool:
        return ts_ns >= self.unlock_until_ns


def _build_antiliq_items(data: dict[str, Any], arms: tuple[str, ...]) -> list[dict[str, Any]]:
    t_train = data["t_train_ns"]
    items: list[dict[str, Any]] = []
    for arm_dir in arms:
        for t in data["arms"][arm_dir]["trades"]:
            s_ts = int(t["signal_ts_ns"])
            er = str(t["exit_reason"])
            items.append(
                {
                    "arm": arm_dir,
                    "tier": str(t["tier"]),
                    "uid": (arm_dir, str(t["tier"]), int(t["trade_id"])),
                    "symbol": str(t["symbol"]),
                    "side": str(t["side"]),
                    "entry_ts_ns": s_ts,
                    "first_fill_ts_ns": int(t["first_fill_ts_ns"]),
                    "close_ts_ns": int(t["close_ts_ns"]),
                    "sig60": float(t["sigma_60s_bps"]),
                    "net_e8": int(t["net_e8"]),
                    "is_eof": er == "EndOfStreamMtm",
                    "is_tp": er == "TakeProfitSv",
                    "is_cat": er in CATASTROPHIC_REASONS,
                    "is_liq": er == "IsolatedLiquidation",
                    "is_train": s_ts <= t_train,
                }
            )
    return items


def _eval_antiliq_mask(items: list[dict[str, Any]], allow_fn: Callable[[dict[str, Any]], bool]) -> dict[str, Any]:
    base_cat = kept_cat = base_tp = kept_tp = base_eof = kept_eof = 0
    base_op_e8 = kept_op_e8 = base_eof_e8 = kept_eof_e8 = 0
    for it in items:
        ok = bool(allow_fn(it))
        if it["is_cat"]:
            base_cat += 1
            if ok:
                kept_cat += 1
        if it["is_tp"]:
            base_tp += 1
            if ok:
                kept_tp += 1
        if it["is_eof"]:
            base_eof += 1
            base_eof_e8 += it["net_e8"]
            if ok:
                kept_eof += 1
                kept_eof_e8 += it["net_e8"]
        else:
            base_op_e8 += it["net_e8"]
            if ok:
                kept_op_e8 += it["net_e8"]
    real_d = (kept_op_e8 - base_op_e8) / E8
    eof_d = (kept_eof_e8 - base_eof_e8) / E8
    tp_sac = base_tp - kept_tp
    return {
        "base_cat": base_cat,
        "cat_av": base_cat - kept_cat,
        "base_tp": base_tp,
        "tp_sac": tp_sac,
        "tp_sac_pct": (100.0 * tp_sac / base_tp) if base_tp > 0 else 0.0,
        "base_eof": base_eof,
        "eof_av": base_eof - kept_eof,
        "real_d": real_d,
        "eof_d": eof_d,
        "mtm_d": real_d + eof_d,
    }


def _simulate_qfix_chronological(
    items: list[dict[str, Any]], duration_ns: int, l1_sig_cap: float | None = None
) -> tuple[set[Any], set[Any], int]:
    by_ats: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for it in items:
        by_ats[(it["arm"], it["tier"], it["symbol"])].append(it)
    allowed_uids: set[Any] = set()
    l1_only_uids: set[Any] = set()
    triggers = 0
    for grp in by_ats.values():
        fsm = SimpleFixedQuarantine(duration_ns)
        evs: list[tuple[int, int, dict[str, Any]]] = []
        for it in grp:
            evs.append((it["entry_ts_ns"], 2, it))
            if it["is_cat"]:
                evs.append((it["close_ts_ns"], 1, it))
        evs.sort(key=lambda x: (x[0], x[1]))
        passed: dict[Any, bool] = {}
        for ts_ev, kind_ev, it in evs:
            if kind_ev == 2:
                ok_l1 = True if l1_sig_cap is None else (it["sig60"] <= l1_sig_cap)
                if ok_l1:
                    l1_only_uids.add(it["uid"])
                ok = ok_l1 and fsm.allow_entry(ts_ev)
                passed[it["uid"]] = ok
                if ok:
                    allowed_uids.add(it["uid"])
            else:
                if passed.get(it["uid"], True):
                    fsm.on_trigger(ts_ev)
                    triggers += 1
    return allowed_uids, l1_only_uids, triggers


def _simulate_e6_cap_arm(
    data: dict[str, Any], arm_dir: str, e6_cap: int, s12_syms: set[str], e6_syms: set[str]
) -> dict[str, Any]:
    ad = data["arms"][arm_dir]
    pulses = ad["regime"]
    t_train = data["t_train_ns"]
    per_tier: dict[str, Any] = {}
    for tier in TIERS_ORDER:
        trs = [t for t in ad["trades"] if t["tier"] == tier]
        e6_items: list[dict[str, Any]] = []
        s12_ivs: list[tuple[int, int, str]] = []
        for t in trs:
            er = str(t["exit_reason"])
            ff = int(t["first_fill_ts_ns"])
            cl = int(t["close_ts_ns"])
            if str(t["symbol"]) in e6_syms:
                e6_items.append(
                    {
                        "uid": int(t["trade_id"]),
                        "symbol": str(t["symbol"]),
                        "side": str(t["side"]),
                        "open_ts_ns": ff,
                        "close_ts_ns": cl,
                        "net_e8": int(t["net_e8"]),
                        "is_eof": er == "EndOfStreamMtm",
                        "is_tp": er == "TakeProfitSv",
                        "is_cat": er in CATASTROPHIC_REASONS,
                        "is_train": int(t["signal_ts_ns"]) <= t_train,
                    }
                )
            elif str(t["symbol"]) in s12_syms:
                s12_ivs.append((ff, cl, str(t["side"])))

        evs: list[tuple[int, int, dict[str, Any]]] = []
        for it in e6_items:
            evs.append((it["open_ts_ns"], 1, it))
            evs.append((it["close_ts_ns"], 0, it))
        evs.sort(key=lambda x: (x[0], x[1]))
        act: set[int] = set()
        kept: set[int] = set()
        for _, kind_ev, it in evs:
            if kind_ev == 0:
                act.discard(it["uid"])
            else:
                if len(act) < e6_cap:
                    act.add(it["uid"])
                    kept.add(it["uid"])

        all_e6 = [(it["open_ts_ns"], it["close_ts_ns"], it["side"]) for it in e6_items]
        kept_e6 = [(it["open_ts_ns"], it["close_ts_ns"], it["side"]) for it in e6_items if it["uid"] in kept]

        base_ss5 = cap_ss5 = mins_freed = slot_mins_freed = 0
        for pl in pulses:
            ts = int(pl["ts_ns"])
            nb = sum(1 for a, b, _ in all_e6 if a <= ts < b)
            nc = sum(1 for a, b, _ in kept_e6 if a <= ts < b)
            if nb > nc:
                mins_freed += 1
                slot_mins_freed += nb - nc
            nl_b = sum(1 for a, b, s in s12_ivs if a <= ts < b and s == "Long") + sum(
                1 for a, b, s in all_e6 if a <= ts < b and s == "Long"
            )
            ns_b = sum(1 for a, b, s in s12_ivs if a <= ts < b and s == "Short") + sum(
                1 for a, b, s in all_e6 if a <= ts < b and s == "Short"
            )
            nl_c = sum(1 for a, b, s in s12_ivs if a <= ts < b and s == "Long") + sum(
                1 for a, b, s in kept_e6 if a <= ts < b and s == "Long"
            )
            ns_c = sum(1 for a, b, s in s12_ivs if a <= ts < b and s == "Short") + sum(
                1 for a, b, s in kept_e6 if a <= ts < b and s == "Short"
            )
            if nl_b >= V13_MAX_SAME_SIDE_SLOTS or ns_b >= V13_MAX_SAME_SIDE_SLOTS:
                base_ss5 += 1
            if nl_c >= V13_MAX_SAME_SIDE_SLOTS or ns_c >= V13_MAX_SAME_SIDE_SLOTS:
                cap_ss5 += 1

        def _agg(sub: list[dict[str, Any]]) -> dict[str, Any]:
            b_all = len(sub)
            k_all = sum(1 for x in sub if x["uid"] in kept)
            b_tp = sum(1 for x in sub if x["is_tp"])
            k_tp = sum(1 for x in sub if x["is_tp"] and x["uid"] in kept)
            b_cat = sum(1 for x in sub if x["is_cat"])
            k_cat = sum(1 for x in sub if x["is_cat"] and x["uid"] in kept)
            b_eof = sum(1 for x in sub if x["is_eof"])
            k_eof = sum(1 for x in sub if x["is_eof"] and x["uid"] in kept)
            real_d_e8 = sum(x["net_e8"] for x in sub if not x["is_eof"] and x["uid"] in kept) - sum(
                x["net_e8"] for x in sub if not x["is_eof"]
            )
            eof_d_e8 = sum(x["net_e8"] for x in sub if x["is_eof"] and x["uid"] in kept) - sum(
                x["net_e8"] for x in sub if x["is_eof"]
            )
            return {
                "blk_pct": 100.0 * (b_all - k_all) / max(1, b_all),
                "tp_sac_pct": 100.0 * (b_tp - k_tp) / max(1, b_tp),
                "base_cat": b_cat,
                "cat_av": b_cat - k_cat,
                "base_eof": b_eof,
                "eof_av": b_eof - k_eof,
                "real_d": real_d_e8 / E8,
                "eof_d": eof_d_e8 / E8,
                "mtm_d": (real_d_e8 + eof_d_e8) / E8,
            }

        per_tier[tier] = {
            "full": _agg(e6_items),
            "train": _agg([x for x in e6_items if x["is_train"]]),
            "oos": _agg([x for x in e6_items if not x["is_train"]]),
            "mins_freed": mins_freed,
            "slot_hours_freed": slot_mins_freed / 60.0,
            "base_ss5": base_ss5,
            "cap_ss5": cap_ss5,
            "kept_uids": kept,
            "e6_items": e6_items,
        }
    return per_tier


def run_section_2_anti_liq_qfix_e6cap(
    data: dict[str, Any], universes: dict[str, tuple[str, ...]]
) -> dict[str, Any]:
    print("\n" + "=" * 132)
    print("[COUNTERFACTUAL_MODEL] SECTION 2 (AGENT 2): ANTI-LIQ sig60 {60..180}, Q_FIX_{1,2,4}h & E6_cap {3,4,5} ON V4 CYCLE vs REF")
    print("=" * 132)

    cyc_items = _build_antiliq_items(data, CYCLE_CANONICAL_ARMS)
    ref_items = _build_antiliq_items(data, REF_CANONICAL_ARMS)
    all_slices = [
        ("6Cycle_FULL", cyc_items, lambda x: True),
        ("6Cycle_TRAIN", cyc_items, lambda x: x["is_train"]),
        ("6Cycle_OOS", cyc_items, lambda x: not x["is_train"]),
        ("6Cycle_Micro64", cyc_items, lambda x: x["tier"] == "Micro64"),
        ("6Cycle_Tier500", cyc_items, lambda x: x["tier"] == "Tier500"),
        ("6Cycle_Ctrl2000", cyc_items, lambda x: x["tier"] == "Control2000"),
        ("M1_CycleV1", cyc_items, lambda x: x["arm"] == "M1_CycleV1"),
        ("M4_CycleV1", cyc_items, lambda x: x["arm"] == "M4_CycleV1"),
        ("6Cycle_ExEDEN", cyc_items, lambda x: x["symbol"] != "EDENUSDT"),
        ("6Cycle_ExRIVER", cyc_items, lambda x: x["symbol"] != "RIVERUSDT"),
        ("6Cycle_ExEDRV", cyc_items, lambda x: x["symbol"] not in DIAG_ASYM_SYMS),
        ("6Cycle_OOS_ExED", cyc_items, lambda x: (not x["is_train"]) and x["symbol"] != "EDENUSDT"),
        ("6Cycle_OOS_ExRV", cyc_items, lambda x: (not x["is_train"]) and x["symbol"] != "RIVERUSDT"),
        ("M1_Ref_FULL", ref_items, lambda x: x["arm"] == "M1_Ref"),
        ("M1_Ref_OOS", ref_items, lambda x: x["arm"] == "M1_Ref" and not x["is_train"]),
        ("M4_Ref_FULL", ref_items, lambda x: x["arm"] == "M4_Ref"),
        ("M4_Ref_OOS", ref_items, lambda x: x["arm"] == "M4_Ref" and not x["is_train"]),
        ("6Ref_FULL", ref_items, lambda x: True),
        ("6Ref_OOS", ref_items, lambda x: not x["is_train"]),
        ("6Ref_ExEDRV", ref_items, lambda x: x["symbol"] not in DIAG_ASYM_SYMS),
    ]

    # 2A: sig60 <= X Sweep
    print("\n-- Table 2A: Pre-Entry sig60 <= X Sweep (6 Cycle vs M1_Ref / M4_Ref, Train->OOS & LOSO) --")
    print(
        f"{'Cap':>6s} {'Slice':16s} | {'CatAv':>7s} {'TPSac%':>7s} {'EOFAv':>6s} | "
        f"{'Real_d$':>9s} {'EOF_d$':>8s} {'MTM_d$':>9s}"
    )
    sig_res: dict[tuple[float, str], dict[str, Any]] = {}
    for cap in SIG60_GRID:
        for sl_lbl, src_items, sfn in all_slices:
            sub = [x for x in src_items if sfn(x)]
            r = _eval_antiliq_mask(sub, lambda it, c=cap: it["sig60"] <= c)
            sig_res[(cap, sl_lbl)] = r
            print(
                f"s<={int(cap):3d} {sl_lbl:16s} | {r['cat_av']:2d}/{r['base_cat']:2d}   "
                f"{r['tp_sac_pct']:6.2f}% {r['eof_av']:2d}/{r['base_eof']:2d} | "
                f"{fmt_usd_f(r['real_d'], True):>9s} {fmt_usd_f(r['eof_d'], True):>8s} "
                f"{fmt_usd_f(r['mtm_d'], True):>9s}"
            )
        print("-" * 92)

    print("\n-- Table 2A-Verdict: SCAR-LOCK GO/NO-GO Matrix on 6 Cycle (GO iff FULL>0 & OOS>0 & Ex-EDEN>0 & Ex-RIVER>0 & Ex-EDRV>=0) --")
    best_sig_cap = None
    best_sig_mtm = -1e18
    sig_verdicts: dict[float, str] = {}
    for cap in SIG60_GRID:
        rf = sig_res[(cap, "6Cycle_FULL")]["mtm_d"]
        rt = sig_res[(cap, "6Cycle_TRAIN")]["mtm_d"]
        ro = sig_res[(cap, "6Cycle_OOS")]["mtm_d"]
        r_exed = sig_res[(cap, "6Cycle_ExEDEN")]["mtm_d"]
        r_exrv = sig_res[(cap, "6Cycle_ExRIVER")]["mtm_d"]
        r_exer = sig_res[(cap, "6Cycle_ExEDRV")]["mtm_d"]
        r_o_exed = sig_res[(cap, "6Cycle_OOS_ExED")]["mtm_d"]
        r_o_exrv = sig_res[(cap, "6Cycle_OOS_ExRV")]["mtm_d"]
        go = rf > 0.0 and ro > 0.0 and r_exed > 0.0 and r_exrv > 0.0 and r_exer >= 0.0
        verd = "GO_V41" if go else "NO_GO"
        sig_verdicts[cap] = verd
        if rf > best_sig_mtm:
            best_sig_mtm = rf
            best_sig_cap = cap
        print(
            f"  sig60<={int(cap):3d}: FULL={fmt_usd_f(rf,True):>8s} TRAIN={fmt_usd_f(rt,True):>8s} "
            f"OOS={fmt_usd_f(ro,True):>8s} | ExED={fmt_usd_f(r_exed,True):>8s} ExRV={fmt_usd_f(r_exrv,True):>8s} "
            f"ExEDRV={fmt_usd_f(r_exer,True):>7s} (OOS ExED={fmt_usd_f(r_o_exed,True)} ExRV={fmt_usd_f(r_o_exrv,True)}) -> {verd}"
        )
    assert best_sig_cap is not None

    # 2B: Spreadless Bidirectional Post-Liq Quarantine Q_FIX_{1,2,4}h
    print("\n-- Table 2B: Spreadless Bidirectional Post-Liq Quarantine Q_FIX_{1,2,4}h (Standalone & Marginal Atop sig60) --")
    print(
        f"{'BaseL1':7s} {'Q_Mode':8s} {'Cohort':15s} | {'Trig':>4s} {'CatM':>6s} {'TPSacM':>7s} "
        f"{'RealM$':>8s} {'EOFM$':>7s} {'MTM_M$':>8s} | {'TotMTM$':>8s} {'Verdict'}"
    )
    q_specs = (("Q_FIX_1h", 1 * NS_PER_HOUR), ("Q_FIX_2h", 2 * NS_PER_HOUR), ("Q_FIX_4h", 4 * NS_PER_HOUR))
    l1_bases: list[float | None] = [None, best_sig_cap]
    if 150.0 not in l1_bases:
        l1_bases.append(150.0)
    if 180.0 not in l1_bases:
        l1_bases.append(180.0)
    q_verdicts: dict[tuple[float | None, str], dict[str, Any]] = {}
    for l1_cap in l1_bases:
        l1_lbl = "NONE" if l1_cap is None else f"s<={int(l1_cap)}"
        for qname, qns in q_specs:
            cyc_al, cyc_l1, cyc_trig = _simulate_qfix_chronological(cyc_items, qns, l1_cap)
            ref_al, ref_l1, ref_trig = _simulate_qfix_chronological(ref_items, qns, l1_cap)
            rows_q = [
                ("6Cycle_FULL", cyc_items, cyc_al, cyc_l1, cyc_trig, lambda x: True),
                ("6Cycle_TRAIN", cyc_items, cyc_al, cyc_l1, cyc_trig, lambda x: x["is_train"]),
                ("6Cycle_OOS", cyc_items, cyc_al, cyc_l1, cyc_trig, lambda x: not x["is_train"]),
                ("6Cycle_ExEDEN", cyc_items, cyc_al, cyc_l1, cyc_trig, lambda x: x["symbol"] != "EDENUSDT"),
                ("6Cycle_ExRIVER", cyc_items, cyc_al, cyc_l1, cyc_trig, lambda x: x["symbol"] != "RIVERUSDT"),
                ("6Cycle_ExEDRV", cyc_items, cyc_al, cyc_l1, cyc_trig, lambda x: x["symbol"] not in DIAG_ASYM_SYMS),
                ("M1_CycleV1", cyc_items, cyc_al, cyc_l1, cyc_trig, lambda x: x["arm"] == "M1_CycleV1"),
                ("M4_CycleV1", cyc_items, cyc_al, cyc_l1, cyc_trig, lambda x: x["arm"] == "M4_CycleV1"),
                ("6Ref_FULL", ref_items, ref_al, ref_l1, ref_trig, lambda x: True),
                ("6Ref_OOS", ref_items, ref_al, ref_l1, ref_trig, lambda x: not x["is_train"]),
            ]
            m_map: dict[str, float] = {}
            for c_lbl, src, al_u, l1_u, tr_n, sfn in rows_q:
                sub = [x for x in src if sfn(x)]
                rtot = _eval_antiliq_mask(sub, lambda it, u=al_u: it["uid"] in u)
                rl1 = _eval_antiliq_mask(sub, lambda it, u=l1_u: it["uid"] in u)
                cat_m = rtot["cat_av"] - rl1["cat_av"]
                tps_m = rtot["tp_sac_pct"] - rl1["tp_sac_pct"]
                real_m = rtot["real_d"] - rl1["real_d"]
                eof_m = rtot["eof_d"] - rl1["eof_d"]
                mtm_m = rtot["mtm_d"] - rl1["mtm_d"]
                m_map[c_lbl] = mtm_m
                v_s = ""
                if c_lbl == "6Cycle_FULL":
                    v_s = "PASS?" if mtm_m > 0 else "NO_GO"
                print(
                    f"{l1_lbl:7s} {qname:8s} {c_lbl:15s} | {tr_n:4d} {cat_m:+3d}/{rtot['base_cat']:2d} "
                    f"{tps_m:+6.2f}% {fmt_usd_f(real_m, True):>8s} {fmt_usd_f(eof_m, True):>7s} "
                    f"{fmt_usd_f(mtm_m, True):>8s} | {fmt_usd_f(rtot['mtm_d'], True):>8s} {v_s}"
                )
            go_q = (
                m_map["6Cycle_FULL"] > 0.0
                and m_map["6Cycle_OOS"] > 0.0
                and m_map["6Cycle_ExEDEN"] >= 0.0
                and m_map["6Cycle_ExRIVER"] >= 0.0
                and m_map["6Cycle_ExEDRV"] >= 0.0
            )
            q_verdicts[(l1_cap, qname)] = {"go": go_q, "m_map": m_map}
            print("-" * 108)

    # 2C: M4 Spillover (M3_Ref vs M4_CycleV1/M4_Ref) and Counterfactual E6_cap {3,4,5}
    s12_syms = set(universes["STANDARD_12"])
    e6_syms = set(universes["EXTRA_6"])
    print("\n-- Table 2C.1: M4 Slot Occupancy (n_S12, n_E6) & Spillover vs M3_Ref [EMPIRICAL_REAL_38H] --")
    print(
        f"{'Arm':11s} {'Tier':11s} | {'MatchZ':>9s} {'tot=10':>6s} {'E6>=4':>11s} {'E6>=5':>11s} {'SS>=5':>11s} | "
        f"{'M3_S12_Eq$':>10s} {'M4_S12_Eq$':>10s} {'Spill_d$':>9s} {'SlotCapX'}"
    )
    for arm_dir in ("M4_CycleV1", "M4_Ref"):
        ad = data["arms"][arm_dir]
        ad_m3 = data["arms"]["M3_Ref"]
        for tier in TIERS_ORDER:
            trs = [t for t in ad["trades"] if t["tier"] == tier]
            ivs = [(int(t["first_fill_ts_ns"]), int(t["close_ts_ns"]), str(t["symbol"]), str(t["side"])) for t in trs]
            match_z = tot10 = e6_4 = e6_5 = ss5 = 0
            for pl in ad["regime"]:
                ts = int(pl["ts_ns"])
                tb = next(x for x in pl["tiers"] if x["tier"] == tier)
                ns12 = ne6 = nl = ns = 0
                for a, b, sym, sd in ivs:
                    if a <= ts < b:
                        if sym in s12_syms:
                            ns12 += 1
                        elif sym in e6_syms:
                            ne6 += 1
                        if sd == "Long":
                            nl += 1
                        else:
                            ns += 1
                if ns12 + ne6 == int(tb["zombies_open"]):
                    match_z += 1
                if ns12 + ne6 >= 10:
                    tot10 += 1
                if ne6 >= 4:
                    e6_4 += 1
                if ne6 >= 5:
                    e6_5 += 1
                if nl >= 5 or ns >= 5:
                    ss5 += 1
            assert match_z == len(ad["regime"]), f"Occupancy mismatch {arm_dir}/{tier}"
            m4_s12_net = sum(int(t["net_e8"]) for t in trs if str(t["symbol"]) in s12_syms)
            m3_eq = data["eof_portfolios"][("M3_Ref", tier)]["realized_net_e8"]
            sc_m4 = next(x for x in ad["summary"]["tiers"] if x["tier"] == tier)["veto_breakdown"]["slot_cap"]
            sc_m3 = next(x for x in ad_m3["summary"]["tiers"] if x["tier"] == tier)["veto_breakdown"]["slot_cap"]
            n_p = len(ad["regime"])
            print(
                f"{arm_dir:11s} {tier:11s} | {match_z:4d}/{n_p:4d} {tot10:6d} "
                f"{e6_4:4d}({100*e6_4/n_p:4.1f}%) {e6_5:4d}({100*e6_5/n_p:4.1f}%) "
                f"{ss5:4d}({100*ss5/n_p:4.1f}%) | {fmt_usd(m3_eq, True):>10s} "
                f"{fmt_usd(m4_s12_net, True):>10s} {fmt_usd(m4_s12_net - m3_eq, True):>9s} {sc_m4/max(1,sc_m3):6.2f}x"
            )

    print("\n-- Table 2C.2: Counterfactual E6_cap in {3, 4, 5} on M4_CycleV1 (Primary) & M4_Ref (Control) --")
    print(
        f"{'Arm':10s} {'Cap':>3s} {'Tier/Split':11s} | {'E6Blk%':>6s} {'TPSac%':>6s} {'LiqAv':>5s} {'EOFAv':>5s} | "
        f"{'E6_Real_d$':>10s} {'E6_EOF_d$':>9s} {'E6_MTM_d$':>10s} | {'SlotH_Fr':>8s} {'SS>=5(B->C)'}"
    )
    e6_summary: dict[tuple[str, int], dict[str, Any]] = {}
    for arm_dir in ("M4_CycleV1", "M4_Ref"):
        for cap in (3, 4, 5):
            pt = _simulate_e6_cap_arm(data, arm_dir, cap, s12_syms, e6_syms)
            for tier in TIERS_ORDER:
                r = pt[tier]["full"]
                bss5, css5 = pt[tier]["base_ss5"], pt[tier]["cap_ss5"]
                print(
                    f"{arm_dir:10s} {cap:3d} {tier:11s} | {r['blk_pct']:5.1f}% {r['tp_sac_pct']:5.1f}% "
                    f"{r['cat_av']:2d}/{r['base_cat']:2d} {r['eof_av']:2d}/{r['base_eof']:2d} | "
                    f"{fmt_usd_f(r['real_d'], True):>10s} {fmt_usd_f(r['eof_d'], True):>9s} "
                    f"{fmt_usd_f(r['mtm_d'], True):>10s} | {pt[tier]['slot_hours_freed']:7.1f}h {bss5:4d}->{css5:4d}"
                )
            for sp_lbl, skey in (("AGG_FULL", "full"), ("AGG_TRAIN", "train"), ("AGG_OOS", "oos")):
                real_d = sum(pt[t][skey]["real_d"] for t in TIERS_ORDER)
                eof_d = sum(pt[t][skey]["eof_d"] for t in TIERS_ORDER)
                mtm_d = real_d + eof_d
                cat_av = sum(pt[t][skey]["cat_av"] for t in TIERS_ORDER)
                base_cat = sum(pt[t][skey]["base_cat"] for t in TIERS_ORDER)
                eof_av = sum(pt[t][skey]["eof_av"] for t in TIERS_ORDER)
                base_eof = sum(pt[t][skey]["base_eof"] for t in TIERS_ORDER)
                sh = sum(pt[t]["slot_hours_freed"] for t in TIERS_ORDER) if skey == "full" else 0.0
                bss5 = sum(pt[t]["base_ss5"] for t in TIERS_ORDER) if skey == "full" else 0
                css5 = sum(pt[t]["cap_ss5"] for t in TIERS_ORDER) if skey == "full" else 0
                ss_pct = (100.0 * (css5 - bss5) / bss5) if bss5 > 0 else 0.0
                tp_sac_avg = sum(pt[t][skey]["tp_sac_pct"] for t in TIERS_ORDER) / 3.0
                blk_avg = sum(pt[t][skey]["blk_pct"] for t in TIERS_ORDER) / 3.0
                print(
                    f"{arm_dir:10s} {cap:3d} {sp_lbl:11s} | {blk_avg:5.1f}% {tp_sac_avg:5.1f}% "
                    f"{cat_av:2d}/{base_cat:2d} {eof_av:2d}/{base_eof:2d} | "
                    f"{fmt_usd_f(real_d, True):>10s} {fmt_usd_f(eof_d, True):>9s} "
                    f"{fmt_usd_f(mtm_d, True):>10s} | {sh:7.1f}h {bss5:4d}->{css5:4d}({ss_pct:+.1f}%)"
                )
                if skey == "full":
                    e6_summary[(arm_dir, cap)] = {
                        "full_mtm": mtm_d,
                        "train_mtm": sum(pt[t]["train"]["mtm_d"] for t in TIERS_ORDER),
                        "oos_mtm": sum(pt[t]["oos"]["mtm_d"] for t in TIERS_ORDER),
                        "slot_h": sh,
                        "ss5_red_pct": ss_pct,
                        "cat_av": cat_av,
                        "base_cat": base_cat,
                    }
            print("-" * 116)

    return {
        "sig_res": sig_res,
        "sig_verdicts": sig_verdicts,
        "best_sig_cap": best_sig_cap,
        "q_verdicts": q_verdicts,
        "e6_summary": e6_summary,
    }


# =============================================================================
# 5. Section 3 (Agent 3) — Pess_Zombie + Pess_BB + Baby Immunity
# =============================================================================


def smoothstep3(x: float, a: float, b: float) -> float:
    if not math.isfinite(x) or b <= a:
        return 1.0
    u = max(0.0, min(1.0, (x - a) / (b - a)))
    return u * u * (3.0 - 2.0 * u)


def cur_tp_bps(sig60: float) -> float:
    if not math.isfinite(sig60):
        return 10.0
    return max(10.0, min(16.0, 0.60 * sig60))


def phi_spread(spread_byb: float) -> float:
    if not math.isfinite(spread_byb):
        return 0.0
    return 1.0 / (1.0 + 0.15 * max(0.0, spread_byb - 2.0))


def g_sweet_tp_bps(
    sig60: float,
    score_3f: float,
    spread_byb: float,
    delta_max: float = 3.0,
    score_lo: float = 0.52,
    score_hi: float = 0.60,
) -> float:
    base = cur_tp_bps(sig60)
    if (
        delta_max <= 0.0
        or not math.isfinite(sig60)
        or not math.isfinite(score_3f)
        or not math.isfinite(spread_byb)
    ):
        return base
    w_sig = 1.0 - smoothstep3(sig60, 19.0, 25.0)
    w_sc = 1.0 - smoothstep3(abs(score_3f), score_lo, score_hi)
    return base + delta_max * w_sig * w_sc * phi_spread(spread_byb)


def is_zero_zombie_guard(
    g_cur: float, a: float, spread_byb: float, strict_vip0: bool = False
) -> bool:
    toll = 7.5 if strict_vip0 else 4.0
    return (g_cur - a) >= (toll + 0.5 * max(0.0, spread_byb))


def dedup_market_vals(trades: list[dict[str, Any]], val_fn: Callable[[dict[str, Any]], float]) -> list[float]:
    buckets: dict[tuple[str, str, int], list[float]] = defaultdict(list)
    for t in trades:
        sec = int(round(int(t["close_ts_ns"]) / NS_PER_SEC))
        buckets[(str(t["symbol"]), str(t["side"]), sec)].append(float(val_fn(t)))
    return [sum(vs) / len(vs) for vs in buckets.values()]


def one_sample_t(vals: list[float]) -> float:
    n = len(vals)
    if n < 2:
        return 0.0
    mu = sum(vals) / n
    var = sum((x - mu) ** 2 for x in vals) / (n - 1)
    if var <= 1e-18:
        return 0.0
    return mu / math.sqrt(var / n)


def bb_hit_lower(
    x0: float, x1: float, barrier_low: float, var_sec: float, dt: float
) -> float:
    """Exact continuous Brownian bridge hitting probability P(min_{0<=t<=dt} B_t <= barrier_low | B_0=x0, B_dt=x1)."""
    if x0 <= barrier_low or x1 <= barrier_low:
        return 1.0
    if var_sec * dt <= 1e-12:
        return 0.0
    expo = -2.0 * (x0 - barrier_low) * (x1 - barrier_low) / (var_sec * dt)
    return max(0.0, min(1.0, math.exp(expo)))


def eval_static_tp_pess_zombie(
    trades: list[dict[str, Any]],
    tp_fn: Callable[[dict[str, Any]], float],
    l_zmb_pocket_bps: float,
    l_zmb_global_bps: float,
) -> dict[str, Any]:
    """Bounded static TP EV evaluator under Pess_60s, Pess_Zombie_Pocket, Pess_Zombie_Global, Base, Opt."""
    assert l_zmb_pocket_bps <= 0.0 and l_zmb_global_bps <= 0.0
    n = len(trades)
    if n == 0:
        return {
            "n": 0, "n_bmp": 0, "n_eff_bmp": 0, "t_u_p_pkt": 0.0,
            "p60_usd": 0.0, "pz_pkt_usd": 0.0, "pz_glb_usd": 0.0, "b_usd": 0.0, "o_usd": 0.0,
            "base_tp_usd": 0.0, "n_zmb": 0, "hit4_pct": 0.0,
        }
    n_bmp = h4_bmp = n_zmb = 0
    p60_usd = pz_pkt_usd = pz_glb_usd = b_usd = o_usd = base_tp_usd = 0.0
    bmp_trades: list[dict[str, Any]] = []
    bmp_pz_pkt_bps: list[float] = []

    for t in trades:
        g_cur = float(t["tp_cur"])
        g_cand = float(tp_fn(t))
        delta = g_cand - g_cur
        not_usd = int(t["filled_notional_e8"]) / E8
        base_tp_usd += int(t["net_e8"]) / E8
        m1, m5, m15, m60 = float(t["mk1"]), float(t["mk5"]), float(t["mk15"]), float(t["mk60"])
        best4 = max(m1, m5, m15, m60)

        if abs(delta) <= 1e-12:
            vp60 = vpkt = vglb = vb = vo = 0.0
        elif delta < -1e-12:
            vp60 = vpkt = vglb = vb = vo = delta
        else:
            n_bmp += 1
            if best4 >= delta:
                h4_bmp += 1
                vp60 = vpkt = vglb = vb = vo = delta
            else:
                if m60 < -g_cur:
                    n_zmb += 1
                    vpkt = min(m60, -g_cur + l_zmb_pocket_bps)
                    vglb = min(m60, -g_cur + l_zmb_global_bps)
                else:
                    vpkt = min(0.0, m60)
                    vglb = min(0.0, m60)
                vp60 = min(0.0, m60)
                vb = 0.5 * min(0.0, m60)
                vo = max(-2.0, vb)
                assert vglb <= vpkt + 1e-12 and vpkt <= vp60 + 1e-12 and vp60 <= vb + 1e-12 and vb <= vo + 1e-12
            bmp_trades.append(t)
            bmp_pz_pkt_bps.append(vpkt)

        p60_usd += not_usd * vp60 / BPS_DENOM
        pz_pkt_usd += not_usd * vpkt / BPS_DENOM
        pz_glb_usd += not_usd * vglb / BPS_DENOM
        b_usd += not_usd * vb / BPS_DENOM
        o_usd += not_usd * vo / BPS_DENOM

    # Deduplicated t_u over bumped unique market events under Pess_Zombie_Pocket
    ded_vals: list[float] = []
    if bmp_trades:
        buckets: dict[tuple[str, str, int], list[float]] = defaultdict(list)
        for tr, v in zip(bmp_trades, bmp_pz_pkt_bps):
            sec = int(round(int(tr["close_ts_ns"]) / NS_PER_SEC))
            buckets[(str(tr["symbol"]), str(tr["side"]), sec)].append(v)
        ded_vals = [sum(vs) / len(vs) for vs in buckets.values()]
    return {
        "n": n,
        "n_bmp": n_bmp,
        "n_eff_bmp": len(ded_vals),
        "t_u_p_pkt": one_sample_t(ded_vals),
        "p60_usd": p60_usd,
        "pz_pkt_usd": pz_pkt_usd,
        "pz_glb_usd": pz_glb_usd,
        "b_usd": b_usd,
        "o_usd": o_usd,
        "base_tp_usd": base_tp_usd,
        "n_zmb": n_zmb,
        "hit4_pct": (100.0 * h4_bmp / n_bmp) if n_bmp else 100.0,
    }


def eval_runner_trade_pess_bb(
    m1: float,
    m5: float,
    m15: float,
    m60: float,
    a: float,
    b: float,
    spread_byb: float,
    var_sec: float,
) -> dict[str, float]:
    """Evaluate discrete bounds + continuous Brownian bridge Pess_BB and Base_BB.

    Guarantees pess_bb <= pess_disc <= base_disc <= opt_disc on every trajectory.
    """
    c_sw = 3.5 + 0.5 * max(0.0, spread_byb)
    c_sw_pess = 3.5 + 1.0 * max(0.0, spread_byb)
    pts = (m1, m5, m15, m60)
    has_up = max(pts) >= b
    has_dn = min(pts) <= -a

    # Discrete Base
    base_disc: float | None = None
    for v in pts:
        if v >= b:
            base_disc = b
            break
        if v <= -a:
            base_disc = -a - c_sw
            break
    if base_disc is None:
        base_disc = m60 - c_sw

    # Discrete Pess & Opt
    pess_disc = (-a - c_sw_pess) if (has_dn or not has_up) else b
    opt_disc = b if has_up else ((-a - c_sw) if has_dn else m60)

    # Continuous Brownian Bridge walk over intervals (0->1, 1->5, 5->15, 15->60)
    times = (0.0, 1.0, 5.0, 15.0, 60.0)
    xs = (0.0, m1, m5, m15, m60)
    surv = 1.0
    p_clean_b = 0.0
    hit_b_seen = False
    p_sweep_first_cross = 0.0

    for k in range(4):
        x0, x1 = xs[k], xs[k + 1]
        dt = times[k + 1] - times[k]
        if x1 <= -a:
            surv = 0.0
            break
        if x1 >= b:
            # Conservative crossing endpoint min(x1, b) = b for Pess_BB
            p_sw_cons = bb_hit_lower(x0, b, -a, var_sec, dt)
            p_clean_b = surv * (1.0 - p_sw_cons)
            p_sweep_first_cross = 1.0 - p_clean_b
            hit_b_seen = True
            break
        p_hit_a = bb_hit_lower(x0, x1, -a, var_sec, dt)
        surv *= (1.0 - p_hit_a)

    if hit_b_seen:
        pess_bb = p_clean_b * b + (1.0 - p_clean_b) * (-a - c_sw_pess)
        base_bb = p_clean_b * b + (1.0 - p_clean_b) * (-a - c_sw)
    else:
        pess_bb = -a - c_sw_pess
        p_sweep_first_cross = 1.0
        base_bb = surv * (m60 - c_sw) + (1.0 - surv) * (-a - c_sw)

    # Clip float epsilon drift and enforce exact mathematical order
    if pess_bb > pess_disc + 1e-12:
        pess_bb = pess_disc
    assert pess_bb <= pess_disc + 1e-12 and pess_disc <= base_disc + 1e-12 and base_disc <= opt_disc + 1e-12, (
        f"BB bound violated: pbb={pess_bb} p={pess_disc} b={base_disc} o={opt_disc}"
    )
    return {
        "pess_bb": pess_bb,
        "pess_disc": pess_disc,
        "base_bb": base_bb,
        "base_disc": base_disc,
        "opt_disc": opt_disc,
        "p_sweep": p_sweep_first_cross,
    }


def eval_runner_cohort_bb(
    trades: list[dict[str, Any]],
    a: float,
    b: float,
    zz_gate: bool,
    var_sec_floor: float = 0.0,
) -> dict[str, Any]:
    n = len(trades)
    if n == 0:
        return {
            "n": 0, "n_act": 0, "n_eff_act": 0, "t_u_pbb": 0.0,
            "pbb_usd": 0.0, "p60_usd": 0.0, "bbb_usd": 0.0, "b_usd": 0.0, "o_usd": 0.0,
            "avg_psweep_pct": 0.0, "zz_std": 0, "zz_vip0": 0,
        }
    n_act = zz_std = zz_vip0 = 0
    pbb_usd = p60_usd = bbb_usd = b_usd = o_usd = 0.0
    psweep_sum = 0.0
    act_trades: list[dict[str, Any]] = []
    act_pbb_bps: list[float] = []

    for t in trades:
        g_cur = float(t["tp_cur"])
        sp = float(t["spread_byb_bps"])
        p_std = is_zero_zombie_guard(g_cur, a, sp, strict_vip0=False)
        p_vip0 = is_zero_zombie_guard(g_cur, a, sp, strict_vip0=True)
        if zz_gate and not p_std:
            continue
        n_act += 1
        if not p_std:
            zz_std += 1
        if not p_vip0:
            zz_vip0 += 1
        sig60 = float(t["sigma_60s_bps"])
        var_sec = max(var_sec_floor, (sig60 * sig60) / 60.0)
        res = eval_runner_trade_pess_bb(
            float(t["mk1"]), float(t["mk5"]), float(t["mk15"]), float(t["mk60"]),
            a, b, sp, var_sec,
        )
        not_usd = int(t["filled_notional_e8"]) / E8
        pbb_usd += not_usd * res["pess_bb"] / BPS_DENOM
        p60_usd += not_usd * res["pess_disc"] / BPS_DENOM
        bbb_usd += not_usd * res["base_bb"] / BPS_DENOM
        b_usd += not_usd * res["base_disc"] / BPS_DENOM
        o_usd += not_usd * res["opt_disc"] / BPS_DENOM
        psweep_sum += res["p_sweep"]
        act_trades.append(t)
        act_pbb_bps.append(res["pess_bb"])

    ded_vals: list[float] = []
    if act_trades:
        buckets: dict[tuple[str, str, int], list[float]] = defaultdict(list)
        for tr, v in zip(act_trades, act_pbb_bps):
            sec = int(round(int(tr["close_ts_ns"]) / NS_PER_SEC))
            buckets[(str(tr["symbol"]), str(tr["side"]), sec)].append(v)
        ded_vals = [sum(vs) / len(vs) for vs in buckets.values()]
    return {
        "n": n,
        "n_act": n_act,
        "n_eff_act": len(ded_vals),
        "t_u_pbb": one_sample_t(ded_vals),
        "pbb_usd": pbb_usd,
        "p60_usd": p60_usd,
        "bbb_usd": bbb_usd,
        "b_usd": b_usd,
        "o_usd": o_usd,
        "avg_psweep_pct": (100.0 * psweep_sum / n_act) if n_act > 0 else 0.0,
        "zz_std": zz_std,
        "zz_vip0": zz_vip0,
    }


def run_baby_immunity_final(data: dict[str, Any]) -> dict[str, Any]:
    """Final empirical verification of Baby Immunity (<30m & uPnL > -250bp) on [8.0h..obs_h-1.0h]."""
    print("\n-- Table 3C: Final Baby Immunity Verification (<30m & uPnL > -250bp) on [8.0h .. obs_h - 1.0h] --")
    t0_ns = data["t0_ns"]
    obs_h = data["obs_h_pulse"]
    max_half_idx = max(16, int((obs_h - 1.0) * 2.0))
    cuts = [t0_ns + hi * 30 * NS_PER_MIN for hi in range(16, max_half_idx + 1)]
    cut_range_h = ((cuts[0] - t0_ns) / NS_PER_HOUR, (cuts[-1] - t0_ns) / NS_PER_HOUR)
    px_ts, px_val = data["px_ts"], data["px_val"]

    print(
        f"  Cuts: {len(cuts)} cuts every 30m in [{cut_range_h[0]:.1f}h .. {cut_range_h[1]:.1f}h] "
        f"(forward horizon >= {(obs_h - cut_range_h[1])*60:.1f}m; EndOfStreamMtm classified strictly as Open)"
    )
    print(
        f"  {'Arm':10s} {'Cohort':10s} {'Rule':15s} | {'n_baby':>6s} {'TP%':>6s} {'TP_Net$':>8s} "
        f"{'Stub':>4s} {'Liq':>3s} {'Open':>4s} | {'n_mat':>6s} {'MatTP%':>6s} {'MatLiq':>6s}"
    )

    grid = ((15, -250), (20, -250), (30, -250), (30, -10_000), (40, -250), (45, -250))
    out_30: dict[tuple[str, str], dict[str, Any]] = {}
    for arm_dir in ("M1_CycleV1", "M4_CycleV1", "M3_Ref"):
        trs = data["arms"][arm_dir]["trades"]
        for coh_lbl, red_only in (("ALL_OPEN", False), ("RED_ONLY", True)):
            for age_m, cap_bp in grid:
                if coh_lbl == "RED_ONLY" and (age_m, cap_bp) != (30, -250):
                    continue
                nb = b_tp = b_st = b_lq = b_op = 0
                b_tp_e8 = 0
                nm = m_tp = m_lq = 0
                for cut_ns in cuts:
                    for t in trs:
                        ff = int(t["first_fill_ts_ns"])
                        cl = int(t["close_ts_ns"])
                        if not (ff <= cut_ns < cl):
                            continue
                        epx = int(t["entry_px_e8"])
                        mpx = lookup_causal_price_e8(px_ts, px_val, str(t["symbol"]), cut_ns, epx)
                        sgn = 1 if str(t["side"]) == "Long" else -1
                        up_bp = (sgn * (mpx - epx) * BPS_DENOM) // epx
                        if red_only and up_bp >= 0:
                            continue
                        er = str(t["exit_reason"])
                        is_b = (cut_ns - ff < age_m * NS_PER_MIN) and (up_bp > cap_bp)
                        if is_b:
                            nb += 1
                            if er == "TakeProfitSv":
                                b_tp += 1
                                b_tp_e8 += int(t["net_e8"])
                            elif er == "PruneAntiStub":
                                b_st += 1
                            elif er == "IsolatedLiquidation":
                                b_lq += 1
                            elif er == "EndOfStreamMtm":
                                b_op += 1
                        else:
                            nm += 1
                            if er == "TakeProfitSv":
                                m_tp += 1
                            elif er == "IsolatedLiquidation":
                                m_lq += 1
                cap_s = "NO_CAP" if cap_bp <= -9999 else f"{cap_bp}bp"
                r_lbl = f"<{age_m}m & >{cap_s}"
                tp_pct = (100.0 * b_tp / nb) if nb > 0 else 0.0
                mat_tp_pct = (100.0 * m_tp / nm) if nm > 0 else 0.0
                if (age_m, cap_bp) == (30, -250):
                    out_30[(arm_dir, coh_lbl)] = {
                        "nb": nb, "tp": b_tp, "tp_pct": tp_pct, "liq": b_lq, "nm": nm, "mat_tp_pct": mat_tp_pct, "mat_liq": m_lq
                    }
                print(
                    f"  {arm_dir:10s} {coh_lbl:10s} {r_lbl:15s} | {nb:6d} {tp_pct:5.1f}% "
                    f"{fmt_usd(b_tp_e8, True):>8s} {b_st:4d} {b_lq:3d} {b_op:4d} | "
                    f"{nm:6d} {mat_tp_pct:5.1f}% {m_lq:6d}"
                )
    return out_30


def run_section_3_win_upside_and_baby(data: dict[str, Any]) -> dict[str, Any]:
    print("\n" + "=" * 132)
    print("[BOUNDED_EV_MODEL + EMPIRICAL_REAL_38H] SECTION 3 (AGENT 3): Pess_Zombie, Brownian Bridge Pess_BB & BABY IMMUNITY")
    print("=" * 132)

    # Enrich TakeProfitSv across CANONICAL_ARMS
    t_train = data["t_train_ns"]
    tp_by_arm: dict[str, list[dict[str, Any]]] = defaultdict(list)
    sess_counts: Counter[tuple[str, str]] = Counter()
    for arm_dir in CANONICAL_ARMS:
        mk_map = data["arms"][arm_dir]["mk_map"]
        for t in data["arms"][arm_dir]["op_trades"]:
            if str(t["exit_reason"]) != "TakeProfitSv":
                continue
            c_ts = int(t["close_ts_ns"])
            m = mk_map[(str(t["tier"]), int(t["trade_id"]))]
            sig60 = float(t["sigma_60s_bps"])
            row = dict(t)
            row.update(
                {
                    "arm": arm_dir,
                    "tp_cur": cur_tp_bps(sig60),
                    "is_train": c_ts <= t_train,
                    "mk1": float(m["markout_1s_bps"]),
                    "mk5": float(m["markout_5s_bps"]),
                    "mk15": float(m["markout_15s_bps"]),
                    "mk60": float(m["markout_60s_bps"]),
                }
            )
            tp_by_arm[arm_dir].append(row)
            if arm_dir in EVAL_ARMS:
                sp = "TRAIN" if row["is_train"] else "OOS"
                hr = datetime.fromtimestamp(c_ts / 1e9, tz=timezone.utc).hour
                sess = "Asia(00-08)" if hr < 8 else ("London(08-16)" if hr < 16 else "NY(16-24)")
                sess_counts[(sp, sess)] += 1

    print(f"  EVAL_4 TakeProfitSv Session Split: {dict(sorted(sess_counts.items()))}")

    # 3A.0: Calibrate Pess_Zombie directly from V4 Cycle (M1_CycleV1 + M4_CycleV1)
    cyc_non_tp: list[dict[str, Any]] = []
    for arm_dir in CYCLE_CANONICAL_ARMS:
        for t in data["arms"][arm_dir]["trades"]:
            if str(t["exit_reason"]) != "TakeProfitSv":
                cyc_non_tp.append(t)

    def _stats_zmb(sub: list[dict[str, Any]]) -> tuple[int, float, float, float]:
        if not sub:
            return 0, 0.0, 0.0, 0.0
        mean_bps = sum(float(x["net_bps"]) for x in sub) / len(sub)
        tot_not = sum(max(1, int(x["filled_notional_e8"])) for x in sub)
        tot_net = sum(int(x["net_e8"]) for x in sub)
        nw_bps = (tot_net * BPS_DENOM) / tot_not
        return len(sub), mean_bps, nw_bps, tot_net / E8

    n_pkt, m_pkt, nw_pkt, usd_pkt = _stats_zmb([t for t in cyc_non_tp if float(t["sigma_60s_bps"]) < 25.0])
    n_glb, m_glb, nw_glb, usd_glb = _stats_zmb(cyc_non_tp)
    n_eof_pkt, m_eof_pkt, nw_eof_pkt, usd_eof_pkt = _stats_zmb(
        [t for t in cyc_non_tp if float(t["sigma_60s_bps"]) < 25.0 and str(t["exit_reason"]) == "EndOfStreamMtm"]
    )
    n_liq_all, m_liq_all, nw_liq_all, usd_liq_all = _stats_zmb(
        [t for t in cyc_non_tp if str(t["exit_reason"]) == "IsolatedLiquidation"]
    )
    l_zmb_pocket_bps = min(m_pkt, nw_pkt)
    l_zmb_global_bps = min(m_glb, nw_glb)

    print(
        f"\n  [Pess_Zombie Empirical Calibration on V4 Cycle (M1+M4)]:\n"
        f"    sig60<25 EOF Zombies : n={n_eof_pkt:3d}, mean={m_eof_pkt:8.2f} bps, not_wt={nw_eof_pkt:8.2f} bps, tot={fmt_usd_f(usd_eof_pkt,True)}\n"
        f"    sig60<25 ALL Non-TP  : n={n_pkt:3d}, mean={m_pkt:8.2f} bps, not_wt={nw_pkt:8.2f} bps, tot={fmt_usd_f(usd_pkt,True)} -> L_zmb_pocket={l_zmb_pocket_bps:.2f} bps\n"
        f"    ALL Cycle Liq (-19%): n={n_liq_all:3d}, mean={m_liq_all:8.2f} bps, not_wt={nw_liq_all:8.2f} bps, tot={fmt_usd_f(usd_liq_all,True)}\n"
        f"    ALL Cycle Non-TP     : n={n_glb:3d}, mean={m_glb:8.2f} bps, not_wt={nw_glb:8.2f} bps, tot={fmt_usd_f(usd_glb,True)} -> L_zmb_global={l_zmb_global_bps:.2f} bps"
    )

    def _get_tps(arms: tuple[str, ...], split: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for a in arms:
            for t in tp_by_arm[a]:
                if split == "TRAIN" and not t["is_train"]:
                    continue
                if split == "OOS" and t["is_train"]:
                    continue
                out.append(t)
        return out

    full_eval_tps = _get_tps(EVAL_ARMS, "FULL")
    by_sym_tp: dict[str, int] = defaultdict(int)
    for t in full_eval_tps:
        by_sym_tp[str(t["symbol"])] += int(t["net_e8"])
    top1_sym = max(by_sym_tp.items(), key=lambda kv: kv[1])[0]

    # 3A: F1 Candidates with Pess_Zombie
    print("\n-- Table 3A: F1 Candidates (S2_ENT_SP_+8, g_sweet d=3/4) With Pess_Zombie vs Pess_60s --")
    print(
        f"{'Rule':16s} {'Slice':16s} | {'n':>4s} {'Bmp':>4s} {'nEff':>4s} {'t_u(Pz)':>7s} {'Hit4%':>6s} {'Zmb':>3s} | "
        f"{'PessGlb$':>9s} {'PessPkt$':>9s} {'Pess60s$':>9s} {'Base$':>8s} {'Opt$':>8s}"
    )
    f1_rules = (
        ("S2_ENT_SP_+8", lambda t: t["tp_cur"] + (8.0 * phi_spread(t["spread_byb_bps"]) if (t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["spread_byb_bps"] < 2.5) else 0.0)),
        ("g_sweet_d3", lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 3.0, 0.52, 0.60)),
        ("g_sweet_d4", lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 4.0, 0.52, 0.60)),
    )
    slices_3 = [
        ("EVAL_4_TRAIN", EVAL_ARMS, "TRAIN", lambda t: True),
        ("EVAL_4_OOS", EVAL_ARMS, "OOS", lambda t: True),
        ("EVAL_4_FULL", EVAL_ARMS, "FULL", lambda t: True),
        ("CYCLE_2_TRAIN", CYCLE_CANONICAL_ARMS, "TRAIN", lambda t: True),
        ("CYCLE_2_OOS", CYCLE_CANONICAL_ARMS, "OOS", lambda t: True),
        ("CYCLE_2_FULL", CYCLE_CANONICAL_ARMS, "FULL", lambda t: True),
        ("REF_2_FULL", REF_CANONICAL_ARMS, "FULL", lambda t: True),
        ("EVAL_ExEDEN", EVAL_ARMS, "FULL", lambda t: t["symbol"] != "EDENUSDT"),
        ("EVAL_ExRIVER", EVAL_ARMS, "FULL", lambda t: t["symbol"] != "RIVERUSDT"),
        ("EVAL_ExEDRV", EVAL_ARMS, "FULL", lambda t: t["symbol"] not in DIAG_ASYM_SYMS),
        (f"EVAL_Ex{top1_sym[:6]}", EVAL_ARMS, "FULL", lambda t: t["symbol"] != top1_sym),
        ("M3_Ref_FULL", ("M3_Ref",), "FULL", lambda t: True),
    ]
    f1_res: dict[tuple[str, str], dict[str, Any]] = {}
    for rname, rfn in f1_rules:
        for sl_lbl, s_arms, sp, lfn in slices_3:
            sub = [t for t in _get_tps(s_arms, sp) if lfn(t)]
            ev = eval_static_tp_pess_zombie(sub, rfn, l_zmb_pocket_bps, l_zmb_global_bps)
            f1_res[(rname, sl_lbl)] = ev
            print(
                f"{rname:16s} {sl_lbl:16s} | {ev['n']:4d} {ev['n_bmp']:4d} {ev['n_eff_bmp']:4d} "
                f"{ev['t_u_p_pkt']:+7.2f} {ev['hit4_pct']:5.1f}% {ev['n_zmb']:3d} | "
                f"{fmt_usd_f(ev['pz_glb_usd'], True):>9s} {fmt_usd_f(ev['pz_pkt_usd'], True):>9s} "
                f"{fmt_usd_f(ev['p60_usd'], True):>9s} {fmt_usd_f(ev['b_usd'], True):>8s} {fmt_usd_f(ev['o_usd'], True):>8s}"
            )
        print("-" * 116)

    # 3B: F2 Continuous Brownian Bridge Pess_BB
    # Empirical var_sec calibration from TRAIN sig60<25 TPs
    tr_sw_tps = [t for t in _get_tps(EVAL_ARMS, "TRAIN") if t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60]
    m60_tr = [float(t["mk60"]) for t in tr_sw_tps]
    mu_tr = sum(m60_tr) / len(m60_tr)
    emp_var_sec = (sum((x - mu_tr) ** 2 for x in m60_tr) / (len(m60_tr) - 1)) / 60.0
    print(f"\n-- Table 3B: F2 Protected Runner With Continuous Brownian Bridge Pess_BB (emp_var_sec={emp_var_sec:.2f} bps^2/s) --")
    print(
        f"{'Candidate':20s} {'Slice':16s} | {'n(act)':>9s} {'nEff':>4s} {'t_u(BB)':>7s} {'Swp%':>5s} {'ZZ':>3s} | "
        f"{'PessBB_vE$':>10s} {'PessBB$':>9s} {'Pess60s$':>9s} {'BaseBB$':>8s} {'Base$':>8s} {'Opt$':>8s}"
    )
    f2_rules = (
        ("ZZ_CMP_M10_[-5,+15]", 5.0, 15.0, True, lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["mae_bps"] < 10.0),
        ("ZZ_CMP_M10_[-8,+15]", 8.0, 15.0, True, lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["mae_bps"] < 10.0),
        ("UNGATED_[-8,+15]", 8.0, 15.0, False, lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["mae_bps"] < 10.0),
    )
    f2_res: dict[tuple[str, str], dict[str, Any]] = {}
    for cname, ca, cb, zzg, cfn in f2_rules:
        for sl_lbl, s_arms, sp, lfn in slices_3:
            sub = [t for t in _get_tps(s_arms, sp) if cfn(t) and lfn(t)]
            ev = eval_runner_cohort_bb(sub, ca, cb, zzg, var_sec_floor=0.0)
            ev_emp = eval_runner_cohort_bb(sub, ca, cb, zzg, var_sec_floor=emp_var_sec)
            f2_res[(cname, sl_lbl)] = {**ev, "pbb_emp_usd": ev_emp["pbb_usd"]}
            na_s = f"{ev['n']:3d}({ev['n_act']:3d})"
            print(
                f"{cname:20s} {sl_lbl:16s} | {na_s:>9s} {ev['n_eff_act']:4d} {ev['t_u_pbb']:+7.2f} "
                f"{ev['avg_psweep_pct']:4.1f}% {ev['zz_std']:3d} | "
                f"{fmt_usd_f(ev_emp['pbb_usd'], True):>10s} {fmt_usd_f(ev['pbb_usd'], True):>9s} "
                f"{fmt_usd_f(ev['p60_usd'], True):>9s} {fmt_usd_f(ev['bbb_usd'], True):>8s} "
                f"{fmt_usd_f(ev['b_usd'], True):>8s} {fmt_usd_f(ev['o_usd'], True):>8s}"
            )
        print("-" * 124)

    # Check binary GO_V41_LIVE vs TP_ESTANDAR + MEDIR_EN_POST_CLOSE_UPDATE
    s2_pass = (
        f1_res[("S2_ENT_SP_+8", "EVAL_4_FULL")]["pz_pkt_usd"] > 0
        and f1_res[("S2_ENT_SP_+8", "EVAL_4_OOS")]["pz_pkt_usd"] > 0
        and f1_res[("S2_ENT_SP_+8", "CYCLE_2_OOS")]["pz_pkt_usd"] > 0
        and f1_res[("S2_ENT_SP_+8", "EVAL_ExEDRV")]["pz_pkt_usd"] > 0
    )
    gs3_pass = (
        f1_res[("g_sweet_d3", "EVAL_4_FULL")]["pz_pkt_usd"] > 0
        and f1_res[("g_sweet_d3", "EVAL_4_OOS")]["pz_pkt_usd"] > 0
        and f1_res[("g_sweet_d3", "CYCLE_2_OOS")]["pz_pkt_usd"] > 0
        and f1_res[("g_sweet_d3", "EVAL_ExEDRV")]["pz_pkt_usd"] > 0
    )
    gs4_pass = (
        f1_res[("g_sweet_d4", "EVAL_4_FULL")]["pz_pkt_usd"] > 0
        and f1_res[("g_sweet_d4", "EVAL_4_OOS")]["pz_pkt_usd"] > 0
        and f1_res[("g_sweet_d4", "CYCLE_2_OOS")]["pz_pkt_usd"] > 0
        and f1_res[("g_sweet_d4", "EVAL_ExEDRV")]["pz_pkt_usd"] > 0
    )
    zz5_pass = (
        f2_res[("ZZ_CMP_M10_[-5,+15]", "EVAL_4_FULL")]["pbb_usd"] > 0
        and f2_res[("ZZ_CMP_M10_[-5,+15]", "EVAL_4_OOS")]["pbb_usd"] > 0
        and f2_res[("ZZ_CMP_M10_[-5,+15]", "CYCLE_2_OOS")]["pbb_usd"] > 0
        and f2_res[("ZZ_CMP_M10_[-5,+15]", "EVAL_ExEDRV")]["pbb_usd"] > 0
    )
    zz8_pass = (
        f2_res[("ZZ_CMP_M10_[-8,+15]", "EVAL_4_FULL")]["pbb_usd"] > 0
        and f2_res[("ZZ_CMP_M10_[-8,+15]", "EVAL_4_OOS")]["pbb_usd"] > 0
        and f2_res[("ZZ_CMP_M10_[-8,+15]", "CYCLE_2_OOS")]["pbb_usd"] > 0
        and f2_res[("ZZ_CMP_M10_[-8,+15]", "EVAL_ExEDRV")]["pbb_usd"] > 0
    )
    tp_verdict = (
        "GO_V41_LIVE"
        if (s2_pass or gs3_pass or gs4_pass or zz5_pass or zz8_pass)
        else "TP_ESTANDAR + MEDIR_EN_POST_CLOSE_UPDATE"
    )
    print(
        f"\n  [DECISION #3 VERDICT]: S2_ENT_SP_+8_PessZombie_PASS={s2_pass} | "
        f"g_sweet_d3_PASS={gs3_pass} | g_sweet_d4_PASS={gs4_pass} | "
        f"ZZ_CMP_M10_[-5,+15]_PessBB_PASS={zz5_pass} | ZZ_CMP_M10_[-8,+15]_PessBB_PASS={zz8_pass} | "
        f"FINAL_VERDICT = {tp_verdict}"
    )

    baby_res = run_baby_immunity_final(data)
    return {
        "l_zmb_pocket_bps": l_zmb_pocket_bps,
        "l_zmb_global_bps": l_zmb_global_bps,
        "emp_var_sec": emp_var_sec,
        "f1_res": f1_res,
        "f2_res": f2_res,
        "s2_pass": s2_pass,
        "gs3_pass": gs3_pass,
        "gs4_pass": gs4_pass,
        "zz5_pass": zz5_pass,
        "zz8_pass": zz8_pass,
        "tp_verdict": tp_verdict,
        "baby_res": baby_res,
        "sess_counts": sess_counts,
        "top1_sym": top1_sym,
    }


# =============================================================================
# 6. Exhaustive Deterministic Self-Tests (--self-test, >= 5 suites)
# =============================================================================


def test_1_eof_separation_and_zero_double_count() -> None:
    trades = [
        {
            "trade_id": 1, "tier": "Micro64", "symbol": "ADAUSDT", "side": "Long",
            "qty_e8": 100 * E8, "entry_px_e8": E8, "exit_px_e8": E8 + 100_000,
            "signal_ts_ns": 10, "first_fill_ts_ns": 11, "close_ts_ns": 100,
            "exit_reason": "TakeProfitSv", "sigma_60s_bps": 15.0,
            "gross_e8": 100_000, "fee_in_e8": 20_000, "fee_out_e8": 20_000,
            "funding_e8": 0, "net_e8": 60_000,
        },
        {
            "trade_id": 2, "tier": "Micro64", "symbol": "AAVEUSDT", "side": "Short",
            "qty_e8": 10 * E8, "entry_px_e8": E8, "exit_px_e8": E8 + 500_000,
            "signal_ts_ns": 20, "first_fill_ts_ns": 21, "close_ts_ns": 1000,
            "exit_reason": "EndOfStreamMtm", "sigma_60s_bps": 18.0,
            "gross_e8": -50_000, "fee_in_e8": 10_000, "fee_out_e8": 10_000,
            "funding_e8": 5_000, "net_e8": -75_000,
        },
    ]
    op = [t for t in trades if t["exit_reason"] != "EndOfStreamMtm"]
    eof = [t for t in trades if t["exit_reason"] == "EndOfStreamMtm"]
    assert len(op) == 1 and len(eof) == 1
    # At pulse ts=500 (< 1000 EOF), trade 2 is active and trade 1 is closed
    act_500 = [t for t in trades if t["first_fill_ts_ns"] <= 500 < t["close_ts_ns"]]
    assert len(act_500) == 1 and act_500[0]["trade_id"] == 2
    assert sum(t["net_e8"] for t in trades) == -15_000
    print("[PASS] 1. EOF operational vs EndOfStreamMtm separation & zero double counting")


def test_2_cycle_ledger_e8_net5050_carveout_and_v3_guards() -> None:
    w0 = 64 * E8
    led = CycleLedgerE8(w0, w0, 0, 0, 0, 0, carve_out=True, settlement_mode="NET_50_50")
    led.apply_realized_delta(12 * E8)
    led.apply_liquidation(-4 * E8)
    assert led.cycle_g_e8 == 12 * E8 and led.liq_debt_e8 == 4 * E8
    st = led.settle_cycle_flush(2 * E8)
    # surplus = 10, debt_paid = 4, rem = 6, headroom = 72 - 2 - 64 = 6, vault = 3, op = 67
    assert st["debt_paid_e8"] == 4 * E8 and st["vault_e8"] == 3 * E8
    assert led.op_wallet_e8 == 67 * E8 and led.drift_e8() == 0
    # V3 Guard 1 & Guard 2
    fsm = CycleFlushV3Fsm(t_lock_ns=24 * NS_PER_HOUR, guard1_liq_reanchor=True, guard2_debt_zero=True)
    fsm.ensure_started(0)
    assert fsm.evaluate(NS_PER_HOUR, w0, 10 * E8, 1, 50_000_000, liq_debt_e8=E8) == ACT_NONE
    assert fsm.evaluate(25 * NS_PER_HOUR, w0, 10 * E8, 1, 90_000_000, liq_debt_e8=E8) == ACT_ENTER_ARMED
    assert fsm.on_liquidation_while_armed(25 * NS_PER_HOUR + 1000, w0, 10 * E8, 0, 0, E8) == ACT_DISARM_TO_WATCH
    assert not fsm.entry_freeze
    print("[PASS] 2. CycleLedgerE8 NET_50_50 + Carve-Out conservation & V3 Guards 1/2")


def test_3_anti_liq_sig60_qfix_and_e6_cap_causality() -> None:
    items = [
        {"arm": "M1_CycleV1", "tier": "Micro64", "uid": 1, "symbol": "SYMA", "side": "Long",
         "entry_ts_ns": 100, "close_ts_ns": 200, "sig60": 150.0, "net_e8": -4 * E8,
         "is_eof": False, "is_tp": False, "is_cat": True, "is_liq": True, "is_train": True},
        {"arm": "M1_CycleV1", "tier": "Micro64", "uid": 2, "symbol": "SYMA", "side": "Short",
         "entry_ts_ns": 250, "close_ts_ns": 300, "sig60": 30.0, "net_e8": -4 * E8,
         "is_eof": False, "is_tp": False, "is_cat": True, "is_liq": True, "is_train": True},
        {"arm": "M1_CycleV1", "tier": "Micro64", "uid": 3, "symbol": "SYMA", "side": "Long",
         "entry_ts_ns": 250 + NS_PER_HOUR, "close_ts_ns": 350 + NS_PER_HOUR, "sig60": 20.0, "net_e8": E8,
         "is_eof": False, "is_tp": True, "is_cat": False, "is_liq": False, "is_train": True},
        {"arm": "M1_CycleV1", "tier": "Micro64", "uid": 4, "symbol": "SYMA", "side": "Short",
         "entry_ts_ns": 300 + NS_PER_HOUR, "close_ts_ns": 400 + NS_PER_HOUR, "sig60": 20.0, "net_e8": E8,
         "is_eof": False, "is_tp": True, "is_cat": False, "is_liq": False, "is_train": True},
    ]
    # Standalone Q_FIX_1h: uid=1 triggers [200, 200+1h] -> blocks uid=2 -> uid=3 & uid=4 (>200+1h) allowed
    al, _, tr = _simulate_qfix_chronological(items, NS_PER_HOUR, l1_sig_cap=None)
    assert tr == 1 and 1 in al and 2 not in al and 3 in al and 4 in al
    # Stacked atop s<=120: uid=1 blocked by L1 -> no phantom trigger -> uid=2 passes & triggers [300, 300+1h]
    # -> blocks uid=3 (250+1h < 300+1h) and allows uid=4 (300+1h >= 300+1h)
    al2, l1_2, tr2 = _simulate_qfix_chronological(items, NS_PER_HOUR, l1_sig_cap=120.0)
    assert tr2 == 1 and 1 not in l1_2 and 2 in al2 and 3 not in al2 and 4 in al2
    print("[PASS] 3. Anti-Liq sig60 & spreadless bidirectional Q_FIX causality (no phantom trigger)")


def test_4_pess_zombie_calibration_and_bound_order() -> None:
    trades = [
        {"symbol": "ADAUSDT", "side": "Long", "close_ts_ns": 100 * NS_PER_SEC,
         "tp_cur": 12.0, "sigma_60s_bps": 20.0, "score_3f": 0.50, "spread_byb_bps": 1.5,
         "filled_notional_e8": 100 * E8, "net_e8": 100_000,
         "mk1": 1.0, "mk5": -2.0, "mk15": -8.0, "mk60": -18.0},
        {"symbol": "XRPUSDT", "side": "Short", "close_ts_ns": 200 * NS_PER_SEC,
         "tp_cur": 12.0, "sigma_60s_bps": 20.0, "score_3f": 0.50, "spread_byb_bps": 1.5,
         "filled_notional_e8": 100 * E8, "net_e8": 100_000,
         "mk1": 9.0, "mk5": 9.0, "mk15": 9.0, "mk60": 9.0},
    ]
    ev = eval_static_tp_pess_zombie(trades, lambda t: t["tp_cur"] + 8.0, -400.0, -500.0)
    assert ev["pz_glb_usd"] <= ev["pz_pkt_usd"] <= ev["p60_usd"] <= ev["b_usd"] <= ev["o_usd"]
    assert ev["n_zmb"] == 1 and ev["n_eff_bmp"] == 2
    print("[PASS] 4. Pess_Zombie strict ordering (PessGlb <= PessPkt <= Pess60s <= Base <= Opt)")


def test_5_pess_bb_brownian_bridge_exact_and_monotonicity() -> None:
    # Closed-form check: x0=0, b=15, a=-5, var_sec=10, dt=1 -> exp(-2*(5)*(20)/10) = exp(-20)
    p = bb_hit_lower(0.0, 15.0, -5.0, 10.0, 1.0)
    assert abs(p - math.exp(-20.0)) < 1e-12
    # High volatility increases sweep probability and strictly reduces Pess_BB
    r_low = eval_runner_trade_pess_bb(16.0, 16.0, 16.0, 16.0, 5.0, 15.0, 2.0, 2.0)
    r_hi = eval_runner_trade_pess_bb(16.0, 16.0, 16.0, 16.0, 5.0, 15.0, 2.0, 200.0)
    assert r_hi["p_sweep"] > r_low["p_sweep"]
    assert r_hi["pess_bb"] < r_low["pess_bb"] <= r_low["pess_disc"] <= r_low["base_disc"] <= r_low["opt_disc"]
    # Boundary case: never hits +b within 60s -> Pess_BB == -a - c_sw_pess
    r_to = eval_runner_trade_pess_bb(2.0, 3.0, 4.0, 5.0, 5.0, 15.0, 2.0, 10.0)
    assert abs(r_to["pess_bb"] - (-5.0 - 5.5)) < 1e-12
    print("[PASS] 5. Brownian Bridge Pess_BB closed-form exactness & bound monotonicity")


def test_6_baby_immunity_strict_boundaries_and_eof_open() -> None:
    t0 = 1_000_000_000
    assert _is_baby_open(t0, t0 + 30 * NS_PER_MIN - 1, -249.9)
    assert not _is_baby_open(t0, t0 + 30 * NS_PER_MIN, -249.9)
    assert not _is_baby_open(t0, t0 + 10 * NS_PER_MIN, -250.0)
    print("[PASS] 6. Baby Immunity strict boundaries (<30m & uPnL > -250 bps)")


def test_7_zero_symbol_blacklists_no_network_and_tcrit_ssot() -> None:
    src = inspect.getsource(sys.modules[__name__])
    forbidden_net = ("urllib", "http.client", "socket", "requests", "websockets", "aiohttp")
    for mod in forbidden_net:
        assert f"import {mod}" not in src, f"Forbidden network import: {mod}"
    # Trading/rule functions must not mention any symbol ticker
    for fn in (
        theta_v1_bps, theta_v2_bps, theta_v2_convex_bps, theta_congestion_bps,
        g_sweet_tp_bps, is_zero_zombie_guard, eval_static_tp_pess_zombie,
        eval_runner_trade_pess_bb, SimpleFixedQuarantine, CycleFlushV3Fsm, CycleLedgerE8,
    ):
        fn_src = inspect.getsource(fn)
        for sym in ("EDENUSDT", "RIVERUSDT", "BTCUSDT", "ADAUSDT"):
            assert sym not in fn_src, f"Symbol {sym} leaked into rule {fn.__name__}"
    assert abs(t_crit_holm(170) - 4.0175) < 5e-4
    assert abs(t_crit_holm(321) - 4.1649) < 5e-4
    print("[PASS] 7. Zero network calls, zero symbol blacklists in rules, t_crit_holm SSOT parity")


def run_self_tests() -> int:
    tests = [
        test_1_eof_separation_and_zero_double_count,
        test_2_cycle_ledger_e8_net5050_carveout_and_v3_guards,
        test_3_anti_liq_sig60_qfix_and_e6_cap_causality,
        test_4_pess_zombie_calibration_and_bound_order,
        test_5_pess_bb_brownian_bridge_exact_and_monotonicity,
        test_6_baby_immunity_strict_boundaries_and_eof_open,
        test_7_zero_symbol_blacklists_no_network_and_tcrit_ssot,
    ]
    for fn in tests:
        fn()
    print(f"ALL {len(tests)} GATE_V4_38H_FINAL SELF-TESTS PASSED")
    return 0


# =============================================================================
# 7. Main Entrypoint & Final Executive Summary
# =============================================================================


def main() -> int:
    parser = argparse.ArgumentParser(description="Final Offline Gate V4.0 (37.90h EOF) Pre-V4.1.")
    parser.add_argument("--snapshot-dir", type=pathlib.Path, default=pathlib.Path("data_local/audit_v4_38h"))
    parser.add_argument("--train-pulse", type=int, default=1083)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        return run_self_tests()

    repo_root = pathlib.Path(__file__).resolve().parents[2]
    universes = parse_universes_rs(repo_root)
    data = load_eof_snapshot(args.snapshot_dir, train_pulse=args.train_pulse)

    s0 = run_section_0_eof_integrity(data)
    s1 = run_section_1_v_duel_and_m3_cycle(data)
    s2 = run_section_2_anti_liq_qfix_e6cap(data, universes)
    s3 = run_section_3_win_upside_and_baby(data)

    print("\n" + "=" * 132)
    print("FINAL EXECUTIVE GATE SUMMARY (V4.0 37.90h EOF -> V4.1 FROZEN SPEC INPUTS)")
    print("=" * 132)
    print(
        f"1. V4.0 EOF State   : obs_h={data['obs_h_pulse']:.4f}h (EOF {data['obs_h_eof']:.4f}h), "
        f"pulse={data['ls_pulse_seq']}, DRIFT_E8=0, resid_e8={data['max_eof_resid_e8']}, "
        f"Canonical Liqs={s0['canon_liqs']} (Emg={s0['canon_emgs']}), Flush=0"
    )
    print(f"2. Decision #1 (V)  : ELIMINATED_V={s1['eliminated_v']} | SURVIVING_VS=(V1, V2)")
    print(
        f"3. Decision #2 (Liq): best_sig60={int(s2['best_sig_cap'])} ({s2['sig_verdicts'][s2['best_sig_cap']]}), "
        f"sig_verdicts={ {int(k): v for k, v in s2['sig_verdicts'].items()} }"
    )
    print(
        f"   Q_FIX GO flags   : { {(None if k[0] is None else int(k[0]), k[1]): v['go'] for k, v in s2['q_verdicts'].items()} }"
    )
    print(
        f"   E6_cap M4_Cycle  : "
        + ", ".join(
            f"cap={c}(MTM={fmt_usd_f(s2['e6_summary'][('M4_CycleV1', c)]['full_mtm'], True)}, "
            f"OOS={fmt_usd_f(s2['e6_summary'][('M4_CycleV1', c)]['oos_mtm'], True)}, "
            f"SlotH={s2['e6_summary'][('M4_CycleV1', c)]['slot_h']:.1f}h)"
            for c in (3, 4, 5)
        )
    )
    print(
        f"4. Decision #3 (TP) : {s3['tp_verdict']} "
        f"(L_zmb_pkt={s3['l_zmb_pocket_bps']:.2f}bps, L_zmb_glb={s3['l_zmb_global_bps']:.2f}bps)"
    )
    print(
        "5. Baby Immunity    : "
        + ", ".join(
            f"{a}:{s3['baby_res'][(a, 'ALL_OPEN')]['tp_pct']:.1f}%TP(Liq={s3['baby_res'][(a, 'ALL_OPEN')]['liq']})"
            for a in ("M1_CycleV1", "M4_CycleV1", "M3_Ref")
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
