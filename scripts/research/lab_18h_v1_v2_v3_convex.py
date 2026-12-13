#!/usr/bin/env python3
"""Offline comparative 18h floor lab (V1, V2, V3, V2-Convex18 vs 24h & 12h controls).

Pure Python 3.12 stdlib, zero network calls, zero edits to productive code,
exact i128-style integer E8 accounting (drift_e8 == 0 asserted on every step),
exact Rust parity for V3 (src/domain/cycle_flush.rs & cycle_flush_types.rs),
and strict epistemic separation:
  - [EMPIRICAL_REAL 0..obs_h]: direct audit on downloaded vault snapshots
  - [SYNTHETIC_CONTINUATION obs_h..72.00h]: offline projection (NOT OOS evidence)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

# =============================================================================
# 1. Exact Integer E8 Domain & Rust-Parity Constants
# =============================================================================

E8 = 100_000_000
BPS_DENOM = 10_000
I128_MAX = (1 << 127) - 1

# Exact constants from src/domain/cycle_flush_types.rs (L5..L21, L154..L167)
NS_PER_SEC = 1_000_000_000
NS_PER_MIN = 60 * NS_PER_SEC
NS_PER_HOUR = 3_600 * NS_PER_SEC
THETA_CAP_BPS = 3_500
THETA_V1_PLATEAU_BPS = 1_500
THETA_V2_START_BPS = 1_000
THETA_V3_START_BPS = 1_000
THETA_V3_EARLY_BPS = 800
THETA_V3_UNIT_PER_BPS = 600_000  # L15: divisible by 60 & 10_000 -> zero ramp drift
V3_CLEAN_BOOK_BPS = 300          # L16
V3_REBOUND_BPS = 150             # L17
V3_IMPROVE_BPS = 10              # L18
V3_DISARM_BUFFER_BPS = 500       # L19
V3_ARMED_TIMEOUT_NS = 30 * NS_PER_MIN  # L20
V3_MAKER_WINDOW_NS = 30 * NS_PER_SEC   # L21

G_MIN_V1_V2_BPS = 100            # L154: 1.00% W_op
G_MIN_V3_BPS = 150               # L155: 1.50% W_op
G_MIN_V3_EARLY_BPS = 1_000       # L166: 10.00% W_op
G_MIN_CONVEX_BPS = 250           # 2.50% W_op for V2-Convex18 / V2-Convex12

# Exact clip & fee constants from src/domain/signals/ablation_types.rs & fees.rs
CLIP_NUM = 21                    # ablation_types.rs:29
CLIP_DEN = 64                    # ablation_types.rs:30
FULL_CLIP_MARGIN_PPM = 65_625    # 21/64 / 5 = 6.5625% of W_0 at 5x isolated
VIP0_FEE_DIFF_PPM = 350          # fees.rs:27-28: Taker 5.50 - Maker 2.00 = 3.50 bps = 350 ppm
FREEZE_FORGONE_TP_BPS = 8_000    # 80% of positive 10m TP flow forgone during ARMED freeze

STEP_MINS = 10
STEP_NS = STEP_MINS * NS_PER_MIN
PHASE_LOCKED = "LOCKED"
PHASE_WATCHING = "WATCHING"
PHASE_ARMED = "ARMED"
PHASE_EXECUTING_MAKER = "EXECUTING_MAKER"

ACT_NONE = "NONE"
ACT_ENTER_ARMED = "ENTER_ARMED"
ACT_DISARM_TO_WATCH = "DISARM_TO_WATCH"
ACT_START_MAKER_EXEC = "START_MAKER_EXEC"
ACT_START_TAKER_EXEC = "START_TAKER_EXEC"

ARMS_TARGET = ("M1_CycleV1", "M4_CycleV1")
ALL_CYCLE_ARMS = (
    "M1_CycleV1",
    "M1_CycleV2",
    "M1_CycleV3",
    "M4_CycleV1",
    "M4_CycleV2",
    "M4_CycleV3",
)
DIR_TO_ENUM = {"M1_CycleV1": "M1CycleV1", "M4_CycleV1": "M4CycleV1"}
TIERS_ORDER = ("Micro64", "Tier500", "Control2000")
TIER_W0_E8 = {
    "Micro64": 64 * E8,
    "Tier500": 500 * E8,
    "Control2000": 2_000 * E8,
}


def fmt_usd(val_e8: int, signed: bool = False) -> str:
    sign = "-" if val_e8 < 0 else ("+" if signed else "")
    abs_v = abs(val_e8)
    cents = (abs_v + 500_000) // 1_000_000
    dollars = cents // 100
    rem_c = cents % 100
    return f"{sign}${dollars:,}.{rem_c:02d}"


def fmt_bps_pct(bps: int | None) -> str:
    if bps is None:
        return "LOCKED"
    whole = abs(bps) // 100
    frac = abs(bps) % 100
    sign = "-" if bps < 0 else ""
    return f"{sign}{whole}.{frac:02d}%"


def ts_utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def ts_hms(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%H:%M:%S")


def g_min_e8(w_op_e8: int, g_min_bps: int) -> int:
    """Exact replica of cycle_flush_types.rs:149-168: floor(W_op * bps / 10_000)."""
    if w_op_e8 <= 0:
        return I128_MAX
    return (w_op_e8 * g_min_bps) // BPS_DENOM


def ratio_bps_ceil(l_e8: int, g_e8: int) -> int | None:
    """Exact replica of cycle_flush_types.rs:172-191: ceil(L * 10_000 / G)."""
    if g_e8 <= 0:
        return None
    if l_e8 <= 0:
        return 0
    return (l_e8 * BPS_DENOM + g_e8 - 1) // g_e8


def ratio_within_theta_bps(l_e8: int, g_e8: int, theta_bps: int) -> bool:
    """Exact replica of cycle_flush_types.rs:267-269: L * 10_000 <= G * theta_bps."""
    if g_e8 <= 0 or theta_bps < 0:
        return False
    if l_e8 <= 0:
        return True
    return l_e8 * BPS_DENOM <= g_e8 * theta_bps


def ratio_within_theta_e6(l_e8: int, g_e8: int, theta_e6: int) -> bool:
    """Exact replica of cycle_flush_types.rs:273-280: L * 6e9 <= G * theta_e6."""
    if g_e8 <= 0 or theta_e6 < 0:
        return False
    if l_e8 <= 0:
        return True
    return l_e8 * (THETA_V3_UNIT_PER_BPS * BPS_DENOM) <= g_e8 * theta_e6


def theta_v1_bps(
    elapsed_ns: int,
    t_lock_h: int = 24,
    plateau_h: int = 12,
    theta_max_bps: int = THETA_CAP_BPS,
) -> int | None:
    """Exact V1 schedule (cycle_flush_types.rs:231-233), parameterized by t_lock_h."""
    if elapsed_ns < t_lock_h * NS_PER_HOUR:
        return None
    ramp_start_h = t_lock_h + plateau_h
    extra_h = (elapsed_ns // NS_PER_HOUR) - ramp_start_h
    delta = 100 * extra_h if extra_h > 0 else 0
    val = THETA_V1_PLATEAU_BPS + delta
    return theta_max_bps if val > theta_max_bps else val


def theta_v2_bps(
    elapsed_ns: int,
    t_lock_h: int = 24,
    theta_max_bps: int = THETA_CAP_BPS,
) -> int | None:
    """Exact V2 schedule (cycle_flush_types.rs:237-239), parameterized by t_lock_h."""
    if elapsed_ns < t_lock_h * NS_PER_HOUR:
        return None
    extra_h = (elapsed_ns // NS_PER_HOUR) - t_lock_h
    delta = 100 * extra_h if extra_h > 0 else 0
    val = THETA_V2_START_BPS + delta
    return theta_max_bps if val > theta_max_bps else val


def theta_v2_convex_bps(
    elapsed_ns: int,
    n_red: int,
    t_lock_ns: int = 18 * NS_PER_HOUR,
    ramp_ns: int = 24 * NS_PER_HOUR,
    theta_0_bps: int = 1_000,
    theta_max_bps: int = THETA_CAP_BPS,
    valve_40: bool = False,
    valve_time_ns: int = 54 * NS_PER_HOUR,
    valve_min_n_red: int = 6,
    valve_bps: int = 4_000,
) -> int | None:
    """Exact integer V2-Convex18 / V2-Convex12 threshold in bps (zero float)."""
    if elapsed_ns < t_lock_ns:
        return None
    delta = theta_max_bps - theta_0_bps
    if delta < 0 or ramp_ns <= 0:
        raise ValueError("Invalid theta bounds or ramp_ns")
    dt_ns = elapsed_ns - t_lock_ns
    if dt_ns > ramp_ns:
        dt_ns = ramp_ns
    elif dt_ns < 0:
        dt_ns = 0
    u_lin = (delta * dt_ns) // ramp_ns
    u_quad = (delta * dt_ns * dt_ns) // (ramp_ns * ramp_ns)
    if n_red <= 4:
        theta = theta_0_bps + u_quad
    elif n_red <= 7:
        theta = theta_0_bps + (u_lin + u_quad) // 2
    else:
        theta = theta_0_bps + u_lin
    if valve_40 and elapsed_ns >= valve_time_ns and n_red >= valve_min_n_red:
        if valve_bps > theta:
            theta = valve_bps
    return theta


def v3_ramp_step_e6(n_red: int) -> int:
    """Exact replica of cycle_flush_types.rs:243-246."""
    capped = 10 if n_red > 10 else max(0, n_red)
    return (40 + 15 * capped) * 10_000


@dataclass
class CycleFlushV3Fsm:
    """Exact Python replica of src/domain/cycle_flush.rs::CycleFlushState.

    Supports parameterized t_lock_ns (18h or 24h) and Carve-Out Edge Guards 1 & 2:
      - Guard 1 (guard1_liq_reanchor): on liquidation while ARMED, re-anchor
        r_min <- r_post_liq immediately (or disarm cleanly if N_red == 0).
      - Guard 2 (guard2_debt_zero): require liq_debt_e8 == 0 to enable early gate < T_lock.
    """

    t_lock_ns: int = 18 * NS_PER_HOUR
    guard1_liq_reanchor: bool = False
    guard2_debt_zero: bool = False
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
        """Exact replica of cycle_flush.rs:208-234."""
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
        self,
        prev: int | None,
        ts_ns: int,
        g_e8: int,
        l_e8: int,
    ) -> None:
        """Exact replica of cycle_flush.rs:236-261."""
        if (
            self.phase == PHASE_EXECUTING_MAKER
            or l_e8 <= 0
            or ratio_within_theta_bps(l_e8, g_e8, THETA_CAP_BPS)
        ):
            return
        ct = self.v3_cap_reached_ts_ns
        if ct is not None and prev is not None and ts_ns >= ct:
            dt = max(0, ts_ns - max(prev, ct))
            self.limbo_ns += dt

    def clear_arm_state(self) -> None:
        """Exact replica of cycle_flush.rs:263-270."""
        self.entry_freeze = False
        self.early_armed = False
        self.r_min_bps = None
        self.r_stall_ref_bps = None
        self.armed_since_ts_ns = None
        self.last_r_min_ts_ns = None

    def _disarm(self, elapsed_ns: int) -> str:
        self.phase = PHASE_LOCKED if elapsed_ns < self.t_lock_ns else PHASE_WATCHING
        self.clear_arm_state()
        self.disarm_cnt += 1
        return ACT_DISARM_TO_WATCH

    def on_liquidation_while_armed(
        self,
        ts_ns: int,
        w_op_e8: int,
        g_post_e8: int,
        l_post_e8: int,
        n_red_post: int,
        liq_debt_e8: int = 0,
    ) -> str:
        """Guard 1: handle liquidation occurring while V3 is in ARMED state."""
        if self.phase != PHASE_ARMED or not self.guard1_liq_reanchor:
            return ACT_NONE
        start_ts = ts_ns if self.cycle_start_ts_ns is None else self.cycle_start_ts_ns
        elapsed_ns = max(0, ts_ns - start_ts)
        if n_red_post <= 0 or l_post_e8 <= 0 or g_post_e8 <= 0:
            return self._disarm(elapsed_ns)
        if self.early_armed and self.guard2_debt_zero and liq_debt_e8 > 0:
            return self._disarm(elapsed_ns)
        active_tb = self.active_theta_bps(elapsed_ns)
        if active_tb is None:
            active_tb = THETA_V3_START_BPS
        g_req = self.current_g_min_e8(elapsed_ns, w_op_e8)
        r_post = ratio_bps_ceil(l_post_e8, g_post_e8)
        if (
            r_post is None
            or g_post_e8 < g_req
            or r_post > active_tb + V3_DISARM_BUFFER_BPS
        ):
            return self._disarm(elapsed_ns)
        # Re-anchor ratchet floor immediately to r_post_liq (avoid false +150 bps)
        self.r_min_bps = r_post
        self.r_stall_ref_bps = r_post
        self.last_r_min_ts_ns = ts_ns
        return ACT_NONE

    def arm_v3(self, ts_ns: int, rb: int, early: bool) -> str:
        """Exact replica of cycle_flush.rs:272-287."""
        self.early_armed = early
        self.entry_freeze = True
        self.r_min_bps = rb
        self.r_stall_ref_bps = rb
        self.armed_since_ts_ns = ts_ns
        self.last_r_min_ts_ns = ts_ns
        if rb <= V3_CLEAN_BOOK_BPS:
            self.phase = PHASE_EXECUTING_MAKER
            self.exec_start_ts_ns = ts_ns
            return ACT_START_MAKER_EXEC
        self.phase = PHASE_ARMED
        self.armed_cnt += 1
        return ACT_ENTER_ARMED

    def eval_v3_armed(
        self,
        ts_ns: int,
        elapsed_ns: int,
        w_op_e8: int,
        g_e8: int,
        l_e8: int,
    ) -> str:
        """Exact replica of cycle_flush.rs:289-333."""
        active_tb = self.active_theta_bps(elapsed_ns)
        if active_tb is None:
            active_tb = THETA_V3_START_BPS
        g_req = self.current_g_min_e8(elapsed_ns, w_op_e8)
        rb = ratio_bps_ceil(l_e8, g_e8)
        if (
            rb is None
            or g_e8 < g_req
            or rb > active_tb + V3_DISARM_BUFFER_BPS
        ):
            return self._disarm(elapsed_ns)

        r_min = rb if self.r_min_bps is None else min(self.r_min_bps, rb)
        self.r_min_bps = r_min
        stall_ref = rb if self.r_stall_ref_bps is None else self.r_stall_ref_bps
        if rb <= stall_ref - V3_IMPROVE_BPS:
            self.r_stall_ref_bps = rb
            self.last_r_min_ts_ns = ts_ns

        rebound = rb > r_min and rb >= min(active_tb, r_min + V3_REBOUND_BPS)
        last_rm = ts_ns if self.last_r_min_ts_ns is None else self.last_r_min_ts_ns
        armed_since = ts_ns if self.armed_since_ts_ns is None else self.armed_since_ts_ns
        stall = (
            ts_ns - last_rm >= V3_ARMED_TIMEOUT_NS
            or ts_ns - armed_since >= V3_ARMED_TIMEOUT_NS
        )
        if rebound or rb <= V3_CLEAN_BOOK_BPS or stall:
            self.phase = PHASE_EXECUTING_MAKER
            self.exec_start_ts_ns = ts_ns
            return ACT_START_MAKER_EXEC
        return ACT_NONE

    def evaluate(
        self,
        ts_ns: int,
        w_op_e8: int,
        g_cycle_e8: int,
        n_red: int,
        red_close_cost_e8: int,
        liq_debt_e8: int = 0,
    ) -> str:
        """Exact replica of cycle_flush.rs:77-120 + Guard 2 on early gate."""
        self.ensure_started(ts_ns)
        prev_eval = self.last_eval_ts_ns
        start_ts = ts_ns if self.cycle_start_ts_ns is None else self.cycle_start_ts_ns
        elapsed_ns = max(0, ts_ns - start_ts)
        if elapsed_ns >= self.t_lock_ns:
            self.advance_v3_ramp(start_ts, ts_ns, n_red)
        self.accumulate_limbo(prev_eval, ts_ns, g_cycle_e8, red_close_cost_e8)
        self.last_eval_ts_ns = ts_ns if prev_eval is None else max(prev_eval, ts_ns)
        if self.phase == PHASE_EXECUTING_MAKER:
            return ACT_NONE
        if self.phase == PHASE_LOCKED and elapsed_ns >= self.t_lock_ns:
            self.phase = PHASE_WATCHING
        if self.phase != PHASE_ARMED:
            early = self.phase == PHASE_LOCKED
            if early:
                guard2_ok = (not self.guard2_debt_zero) or (liq_debt_e8 == 0)
                ok = (
                    guard2_ok
                    and g_cycle_e8 >= g_min_e8(w_op_e8, G_MIN_V3_EARLY_BPS)
                    and ratio_within_theta_bps(
                        red_close_cost_e8, g_cycle_e8, THETA_V3_EARLY_BPS
                    )
                )
            else:
                ok = (
                    g_cycle_e8 >= g_min_e8(w_op_e8, G_MIN_V3_BPS)
                    and ratio_within_theta_e6(
                        red_close_cost_e8, g_cycle_e8, self.theta_v3_e6
                    )
                )
            if ok:
                rb = ratio_bps_ceil(red_close_cost_e8, g_cycle_e8)
                if rb is not None:
                    return self.arm_v3(ts_ns, rb, early)
            return ACT_NONE
        if self.early_armed and self.guard2_debt_zero and liq_debt_e8 > 0:
            return self._disarm(elapsed_ns)
        return self.eval_v3_armed(
            ts_ns, elapsed_ns, w_op_e8, g_cycle_e8, red_close_cost_e8
        )

    def complete_cycle(self, ts_ns: int) -> None:
        """Exact replica of cycle_flush.rs:123-133 (preserves limbo_ns & counters)."""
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
    """Exact integer E8 ledger enforcing drift_e8 == 0 on every transition."""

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
            # Exact replica of cycle_flush_types.rs:284-307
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
# 2. Analytical Hour-by-Hour Curve Verification Table
# =============================================================================


def v3_theta_at_constant_nred(t_lock_h: int, target_h: int, n_red: int) -> int | None:
    """Computes exact V3 theta_bps at target_h assuming constant N_red from T_lock."""
    if target_h < t_lock_h:
        return None
    fsm = CycleFlushV3Fsm(t_lock_ns=t_lock_h * NS_PER_HOUR)
    fsm.ensure_started(0)
    fsm.advance_v3_ramp(0, target_h * NS_PER_HOUR, n_red)
    return fsm.active_theta_bps(target_h * NS_PER_HOUR)


def print_math_verification_table() -> None:
    print("\n" + "=" * 124)
    print("[MATH] EXACT INTEGER HOUR-BY-HOUR CURVE TABLE (V1@18/24, V2@18/24, V3@18/24, V2-Convex18/12)")
    print("=" * 124)
    print(
        f"{'Hour':>4s} | {'V1@18':>6s} {'V1@24':>6s} | {'V2@18':>6s} {'V2@24':>6s} | "
        f"{'V3@18(N3/6/9)':>21s} | {'V3@24(N3/6/9)':>21s} | "
        f"{'Cvx18(N3/6/9|V54)':>27s} | {'Cvx12(N3/6/9|V48)':>27s}"
    )
    hours = (12, 18, 24, 30, 36, 42, 43, 48, 50, 54, 56)
    for h in hours:
        el = h * NS_PER_HOUR
        v1_18 = fmt_bps_pct(theta_v1_bps(el, 18))
        v1_24 = fmt_bps_pct(theta_v1_bps(el, 24))
        v2_18 = fmt_bps_pct(theta_v2_bps(el, 18))
        v2_24 = fmt_bps_pct(theta_v2_bps(el, 24))

        def fmt_n369(vals: list[int | None]) -> str:
            if all(x is None for x in vals):
                return "LOCKED"
            return "/".join(fmt_bps_pct(x) for x in vals)

        v3_18 = fmt_n369([v3_theta_at_constant_nred(18, h, n) for n in (3, 6, 9)])
        v3_24 = fmt_n369([v3_theta_at_constant_nred(24, h, n) for n in (3, 6, 9)])
        c18_vals = [theta_v2_convex_bps(el, n, 18 * NS_PER_HOUR, valve_40=False) for n in (3, 6, 9)]
        c18_v = theta_v2_convex_bps(el, 6, 18 * NS_PER_HOUR, valve_40=True, valve_time_ns=54 * NS_PER_HOUR)
        c18_s = "LOCKED" if c18_vals[0] is None else f"{fmt_n369(c18_vals)}|{fmt_bps_pct(c18_v)}"

        c12_vals = [theta_v2_convex_bps(el, n, 12 * NS_PER_HOUR, valve_40=False) for n in (3, 6, 9)]
        c12_v = theta_v2_convex_bps(el, 6, 12 * NS_PER_HOUR, valve_40=True, valve_time_ns=48 * NS_PER_HOUR)
        c12_s = "LOCKED" if c12_vals[0] is None else f"{fmt_n369(c12_vals)}|{fmt_bps_pct(c12_v)}"

        print(
            f"{h:3d}h | {v1_18:>6s} {v1_24:>6s} | {v2_18:>6s} {v2_24:>6s} | "
            f"{v3_18:>21s} | {v3_24:>21s} | {c18_s:>27s} | {c12_s:>27s}"
        )


# =============================================================================
# 3. Snapshot Loader & Exact Ledger State Reconstruction
# =============================================================================


def resolve_vault_dir(snap_dir: pathlib.Path) -> pathlib.Path:
    sub = snap_dir / "vault_v4_168h"
    return sub if sub.is_dir() else snap_dir


def stream_jsonl(
    path: pathlib.Path, keep_fn: Any = None
) -> tuple[list[dict[str, Any]], int, Counter[str]]:
    rows: list[dict[str, Any]] = []
    bad = 0
    counts: Counter[str] = Counter()
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except Exception:
                bad += 1
                continue
            et = str(obj.get("event_type", ""))
            if et:
                counts[et] += 1
            if keep_fn is None or keep_fn(obj):
                rows.append(obj)
    return rows, bad, counts


def load_snapshot(snap_dir: pathlib.Path) -> dict[str, Any]:
    vault_dir = resolve_vault_dir(snap_dir)
    ls = json.loads((vault_dir / "latest_state.json").read_text(encoding="utf-8"))
    arms: dict[str, dict[str, Any]] = {}
    for arm in ALL_CYCLE_ARMS:
        ad = vault_dir / arm
        reg, reg_bad, _ = stream_jsonl(ad / "regime_1m.jsonl")
        tr, tr_bad, _ = stream_jsonl(ad / "trades.jsonl")
        ev_keep, ev_bad, ev_counts = stream_jsonl(
            ad / "events.jsonl",
            keep_fn=lambda o: o.get("event_type") != "queue_abort",
        )
        arms[arm] = {
            "regime": reg,
            "trades": tr,
            "events_non_qa": ev_keep,
            "ev_counts": ev_counts,
            "bad": {"regime": reg_bad, "trades": tr_bad, "events": ev_bad},
        }

    first_reg = arms["M1_CycleV1"]["regime"][0]
    last_reg = arms["M1_CycleV1"]["regime"][-1]
    t0_ns = int(first_reg["tiers"][0]["cycle_flush"]["cycle_start_ts_ns"])
    t_end_ns = int(last_reg["ts_ns"])
    obs_h = (t_end_ns - t0_ns) / NS_PER_HOUR

    return {
        "snap_dir": snap_dir,
        "vault_dir": vault_dir,
        "latest_state": ls,
        "arms": arms,
        "t0_ns": t0_ns,
        "t_end_ns": t_end_ns,
        "obs_h": obs_h,
    }


def build_portfolio_timeline(arm_data: dict[str, Any], tier: str) -> dict[str, Any]:
    reg = arm_data["regime"]
    tr_tier = [t for t in arm_data["trades"] if t["tier"] == tier]
    liq_tr = [t for t in tr_tier if t["exit_reason"] == "IsolatedLiquidation"]
    t0_ns = int(reg[0]["tiers"][0]["cycle_flush"]["cycle_start_ts_ns"])
    w0_e8 = TIER_W0_E8[tier]

    pulses: list[dict[str, Any]] = []
    max_gw_diff_e8 = 0
    for r in reg:
        ts_ns = int(r["ts_ns"])
        pseq = int(r["pulse_seq"])
        tb = next(x for x in r["tiers"] if x["tier"] == tier)
        cf = tb["cycle_flush"]
        wallet_e8 = int(tb["wallet_e8"])
        w_op_e8 = int(cf["w_op_e8"])
        g_e8 = int(cf["cycle_realized_net_e8"])
        l_red_e8 = int(cf["red_close_cost_e8"])
        n_red = int(cf["red_positions_count"])
        vault_locked_e8 = int(cf.get("vault_locked_e8", 0))
        diff_gw = abs((wallet_e8 - w_op_e8) - g_e8)
        if diff_gw > max_gw_diff_e8:
            max_gw_diff_e8 = diff_gw
        assert diff_gw == 0, f"Wallet-G parity mismatch at p={pseq}: {diff_gw}"

        liq_cum_e8 = sum(
            -int(t["net_e8"]) for t in liq_tr if int(t["close_ts_ns"]) <= ts_ns
        )
        g_carve_e8 = g_e8 + liq_cum_e8
        pulses.append(
            {
                "pulse_seq": pseq,
                "ts_ns": ts_ns,
                "elapsed_ns": ts_ns - t0_ns,
                "wallet_e8": wallet_e8,
                "w_op_e8": w_op_e8,
                "vault_locked_e8": vault_locked_e8,
                "g_e8": g_e8,
                "g_carve_e8": g_carve_e8,
                "liq_cum_e8": liq_cum_e8,
                "l_red_e8": l_red_e8,
                "n_red": n_red,
                "r_bps": ratio_bps_ceil(l_red_e8, g_e8),
                "r_carve_bps": ratio_bps_ceil(l_red_e8, g_carve_e8),
                "cycle_state": cf["cycle_state"],
                "cycles_completed": int(cf.get("cycles_completed", 0)),
            }
        )

    return {
        "tier": tier,
        "w0_e8": w0_e8,
        "t0_ns": t0_ns,
        "trades": tr_tier,
        "liq_trades": liq_tr,
        "pulses": pulses,
        "max_gw_diff_e8": max_gw_diff_e8,
        "emp_red_fill_bps": 8_000,
    }


def make_ledger_at_pulse(
    w0_e8: int, pulse: dict[str, Any], carve_out: bool, settlement_mode: str
) -> CycleLedgerE8:
    vault_locked = int(pulse.get("vault_locked_e8", 0))
    if vault_locked == 0 and pulse.get("cycles_completed", 0) == 0:
        g_active = pulse["g_carve_e8"] if carve_out else pulse["g_e8"]
        liq_debt = pulse["liq_cum_e8"] if carve_out else 0
        cum_real = pulse["wallet_e8"] - w0_e8
    else:
        g_active = pulse["g_carve_e8"] if carve_out else pulse["g_e8"]
        liq_debt = pulse["liq_cum_e8"] if carve_out else 0
        cum_real = (pulse["wallet_e8"] + vault_locked) - w0_e8
    return CycleLedgerE8(
        w0_e8=w0_e8,
        op_wallet_e8=pulse["wallet_e8"],
        vault_locked_e8=vault_locked,
        cum_realized_net_e8=cum_real,
        cycle_g_e8=g_active,
        liq_debt_e8=liq_debt,
        carve_out=carve_out,
        settlement_mode=settlement_mode,
        w_op_cycle_e8=pulse["w_op_e8"],
    )


# =============================================================================
# 4. Parte A — [EMPIRICAL_REAL 0..obs_h]
# =============================================================================


def evaluate_empirical_strategy(
    tl: dict[str, Any],
    family: str,
    t_lock_h: int,
    carve_out: bool,
    min_elapsed_ns: int = 0,
) -> dict[str, Any]:
    """Evaluates real pulse-by-pulse triggers and min gap in [min_elapsed_ns..obs_h]."""
    pls = tl["pulses"]
    w0_e8 = tl["w0_e8"]
    settlement = "NET_50_50" if carve_out else "GROSS_50_HWM"

    if family == "V1":
        g_min_bps = G_MIN_V1_V2_BPS
    elif family == "V2":
        g_min_bps = G_MIN_V1_V2_BPS
    elif family == "V3":
        g_min_bps = G_MIN_V3_BPS
    else:
        g_min_bps = G_MIN_CONVEX_BPS

    v3_fsm = CycleFlushV3Fsm(
        t_lock_ns=t_lock_h * NS_PER_HOUR,
        guard1_liq_reanchor=carve_out,
        guard2_debt_zero=carve_out,
    )
    prev_liq = 0
    hit_pulse: dict[str, Any] | None = None
    hit_theta_bps: int | None = None
    hit_action = ""
    min_gap_bps = 10**9
    min_gap_p: dict[str, Any] | None = None
    min_gap_th: int | None = None
    v3_armed_pulses = 0
    v3_disarm_pulses = 0

    for p in pls:
        el = p["elapsed_ns"]
        g_act = p["g_carve_e8"] if carve_out else p["g_e8"]
        rb = p["r_carve_bps"] if carve_out else p["r_bps"]
        liq_debt = p["liq_cum_e8"] if carve_out else 0
        if p["liq_cum_e8"] > prev_liq and family == "V3":
            act_l = v3_fsm.on_liquidation_while_armed(
                p["ts_ns"], p["w_op_e8"], g_act, p["l_red_e8"], p["n_red"], liq_debt
            )
            if act_l == ACT_DISARM_TO_WATCH:
                v3_disarm_pulses += 1
        prev_liq = p["liq_cum_e8"]

        if family == "V3":
            act = v3_fsm.evaluate(
                p["ts_ns"], p["w_op_e8"], g_act, p["n_red"], p["l_red_e8"], liq_debt
            )
            if act == ACT_ENTER_ARMED:
                v3_armed_pulses += 1
            elif act == ACT_DISARM_TO_WATCH:
                v3_disarm_pulses += 1
            th = v3_fsm.active_theta_bps(el)
            if el >= min_elapsed_ns and th is not None and rb is not None:
                g_req = v3_fsm.current_g_min_e8(el, p["w_op_e8"])
                if g_act >= g_req:
                    gap = rb - th
                    if gap < min_gap_bps:
                        min_gap_bps = gap
                        min_gap_p = p
                        min_gap_th = th
            if (
                hit_pulse is None
                and el >= min_elapsed_ns
                and act in (ACT_START_MAKER_EXEC, ACT_START_TAKER_EXEC)
            ):
                hit_pulse = p
                hit_theta_bps = th
                hit_action = act
        else:
            if family == "V1":
                th = theta_v1_bps(el, t_lock_h=t_lock_h)
            elif family == "V2":
                th = theta_v2_bps(el, t_lock_h=t_lock_h)
            else:
                th = theta_v2_convex_bps(
                    el, p["n_red"], t_lock_ns=t_lock_h * NS_PER_HOUR, valve_40=False
                )
            if el >= min_elapsed_ns and th is not None and rb is not None:
                g_req = g_min_e8(p["w_op_e8"], g_min_bps)
                if g_act >= g_req:
                    gap = rb - th
                    if gap < min_gap_bps:
                        min_gap_bps = gap
                        min_gap_p = p
                        min_gap_th = th
                    if hit_pulse is None and ratio_within_theta_bps(
                        p["l_red_e8"], g_act, th
                    ):
                        hit_pulse = p
                        hit_theta_bps = th
                        hit_action = "START_TAKER_EXEC"

    settlement_res: dict[str, int] | None = None
    if hit_pulse is not None:
        led = make_ledger_at_pulse(w0_e8, hit_pulse, carve_out, settlement)
        settlement_res = led.settle_cycle_flush(hit_pulse["l_red_e8"])

    return {
        "hit_pulse": hit_pulse,
        "hit_theta_bps": hit_theta_bps,
        "hit_action": hit_action,
        "settlement": settlement_res,
        "min_gap_bps": min_gap_bps,
        "min_gap_p": min_gap_p,
        "min_gap_th": min_gap_th,
        "v3_armed_pulses": v3_armed_pulses,
        "v3_disarm_pulses": v3_disarm_pulses,
    }


def run_part_a(
    data: dict[str, Any]
) -> tuple[dict[tuple[str, str], dict[str, Any]], list[dict[str, Any]]]:
    obs_h = data["obs_h"]
    tag = f"[EMPIRICAL_REAL 0..{obs_h:.2f}h]"
    ls = data["latest_state"]

    print("\n" + "=" * 124)
    print(f"{tag} SECTION A1: SNAPSHOT INTEGRITY, V1==V2==V3 PARITY, & MINUTE-BY-MINUTE E8 STATE")
    print("=" * 124)
    print(f"Snapshot dir     : {data['snap_dir'].as_posix()} | run_id={ls['run_id']}")
    print(
        f"Window UTC       : {ts_utc(data['t0_ns'])} .. {ts_utc(data['t_end_ns'])} "
        f"({obs_h:.4f}h, pulse_seq={ls['pulse_seq']}, events={ls['events_processed']:,}, "
        f"global_drift_e8={ls['global_max_abs_drift_e8']})"
    )

    for arm in ALL_CYCLE_ARMS:
        ad = data["arms"][arm]
        bad_tot = sum(ad["bad"].values())
        max_tr_drift = max((abs(int(t["drift_e8"])) for t in ad["trades"]), default=0)
        assert bad_tot == 0 and max_tr_drift == 0
        print(
            f"  {arm:10s}: pulses={len(ad['regime'])} trades={len(ad['trades'])} "
            f"bad_lines={bad_tot} max_trade_drift_e8={max_tr_drift} "
            f"events={dict(ad['ev_counts'])}"
        )

    # Check V1==V2==V3 equivalence while LOCKED_24H (obs_h < 24.0)
    print("\n-- Equivalence & Delta vs Prior 15.67h Cutoff (pulse_seq=940) --")
    for base in ("M1_Cycle", "M4_Cycle"):
        r_v1 = data["arms"][base + "V1"]["regime"]
        t_v1 = data["arms"][base + "V1"]["trades"]
        for sfx in ("V2", "V3"):
            r_x = data["arms"][base + sfx]["regime"]
            t_x = data["arms"][base + sfx]["trades"]
            reg_mism = sum(
                1
                for a, b in zip(r_v1, r_x)
                for ta, tb in zip(a["tiers"], b["tiers"])
                if ta["wallet_e8"] != tb["wallet_e8"]
                or ta["cycle_flush"]["cycle_realized_net_e8"]
                != tb["cycle_flush"]["cycle_realized_net_e8"]
                or ta["cycle_flush"]["red_close_cost_e8"]
                != tb["cycle_flush"]["red_close_cost_e8"]
                or ta["cycle_flush"]["cycle_state"] != tb["cycle_flush"]["cycle_state"]
            )
            tr_mism = sum(
                1
                for a, b in zip(t_v1, t_x)
                if a["net_e8"] != b["net_e8"] or a["close_ts_ns"] != b["close_ts_ns"]
            )
            if obs_h < 24.0:
                assert reg_mism == 0 and tr_mism == 0
            print(f"  EQUIV {base}V1 vs {base}{sfx}: reg_mism={reg_mism}, tr_mism={tr_mism}")

        if len(r_v1) > 940:
            t940_ns = int(r_v1[939]["ts_ns"])
            new_tr = [t for t in t_v1 if int(t["close_ts_ns"]) > t940_ns]
            reasons = dict(Counter(t["exit_reason"] for t in new_tr))
            new_liqs = sum(1 for t in new_tr if t["exit_reason"] == "IsolatedLiquidation")
            print(
                f"  DIFF_SINCE_15.67h ({base}V1): +{len(r_v1)-940} pulses, "
                f"+{len(new_tr)} closed_trades {reasons}, new_liqs={new_liqs}"
            )
        all_liqs = [t for t in t_v1 if t["exit_reason"] == "IsolatedLiquidation"]
        for lq in all_liqs:
            oh = (int(lq["first_fill_ts_ns"]) - data["t0_ns"]) / NS_PER_HOUR
            ch = (int(lq["close_ts_ns"]) - data["t0_ns"]) / NS_PER_HOUR
            print(
                f"  LIQ ({base}V1 {lq['tier']:11s}): {lq['symbol']} {lq['side']} "
                f"open={oh:.3f}h close={ch:.3f}h net={fmt_usd(int(lq['net_e8']), True)}"
            )

    timelines: dict[tuple[str, str], dict[str, Any]] = {}
    for arm in ARMS_TARGET:
        ad = data["arms"][arm]
        enum_arm = DIR_TO_ENUM[arm]
        for tier in TIERS_ORDER:
            tl = build_portfolio_timeline(ad, tier)
            last_p = tl["pulses"][-1]
            op_red = [
                p
                for p in ls["open_positions"]
                if p["arm"] == enum_arm and p["tier"] == tier and int(p["upnl_e8"]) < 0
            ]
            sum_red_e8 = sum(-int(p["upnl_e8"]) for p in op_red)
            assert sum_red_e8 == last_p["l_red_e8"], "L_red vs open_positions mismatch"
            assert tl["max_gw_diff_e8"] == 0
            if op_red:
                not_sum_e8 = sum(
                    (int(p["qty_e8"]) * int(p["mark_px_e8"])) // E8 for p in op_red
                )
                clip_e8 = (last_p["w_op_e8"] * CLIP_NUM) // CLIP_DEN
                fill_bps = (not_sum_e8 * BPS_DENOM) // max(1, len(op_red) * clip_e8)
                tl["emp_red_fill_bps"] = max(2_000, min(10_000, fill_bps))
                tl["open_red_notional_e8"] = not_sum_e8
            else:
                tl["emp_red_fill_bps"] = 8_000
                tl["open_red_notional_e8"] = 0
            timelines[(arm, tier)] = tl

    print("\n-- Table A1: Minute-by-Minute State Milestones & Minimum Ratios (E8 Exact) --")
    print(
        f"{'Arm':10s} {'Tier':11s} | {'15.67h G':>8s} {'r%':>6s} | "
        f"{'18.00h G':>8s} {'Gc':>8s} {'Lred':>7s} {'r%':>6s} {'rc%':>6s} {'N':>2s} | "
        f"{'End G':>8s} {'Gc':>8s} {'Lred':>7s} {'r%':>6s} {'rc%':>6s} {'G/W':>5s} {'Gc/W':>5s} | "
        f"{'min_rc[12..end]':>15s} {'min_rc[18..end]':>15s}"
    )
    for arm in ARMS_TARGET:
        for tier in TIERS_ORDER:
            tl = timelines[(arm, tier)]
            pls = tl["pulses"]
            p15 = min(pls, key=lambda x: abs(x["elapsed_ns"] - 940 * NS_PER_MIN))
            p18 = min(pls, key=lambda x: abs(x["elapsed_ns"] - 18 * NS_PER_HOUR))
            pe = pls[-1]
            pls_12 = [p for p in pls if p["elapsed_ns"] >= 12 * NS_PER_HOUR]
            pls_18 = [p for p in pls if p["elapsed_ns"] >= 18 * NS_PER_HOUR]
            min_rc12 = min((p for p in pls_12 if p["r_carve_bps"] is not None), key=lambda p: p["r_carve_bps"])
            min_rc18 = (
                min((p for p in pls_18 if p["r_carve_bps"] is not None), key=lambda p: p["r_carve_bps"])
                if pls_18
                else pe
            )
            gw = (pe["g_e8"] * BPS_DENOM) // pe["w_op_e8"]
            gcw = (pe["g_carve_e8"] * BPS_DENOM) // pe["w_op_e8"]
            print(
                f"{arm:10s} {tier:11s} | {fmt_usd(p15['g_e8'], True):>8s} {fmt_bps_pct(p15['r_bps']):>6s} | "
                f"{fmt_usd(p18['g_e8'], True):>8s} {fmt_usd(p18['g_carve_e8'], True):>8s} "
                f"{fmt_usd(p18['l_red_e8']):>7s} {fmt_bps_pct(p18['r_bps']):>6s} "
                f"{fmt_bps_pct(p18['r_carve_bps']):>6s} {p18['n_red']:2d} | "
                f"{fmt_usd(pe['g_e8'], True):>8s} {fmt_usd(pe['g_carve_e8'], True):>8s} "
                f"{fmt_usd(pe['l_red_e8']):>7s} {fmt_bps_pct(pe['r_bps']):>6s} "
                f"{fmt_bps_pct(pe['r_carve_bps']):>6s} {fmt_bps_pct(gw):>5s} {fmt_bps_pct(gcw):>5s} | "
                f"{fmt_bps_pct(min_rc12['r_carve_bps']):>7s}@{min_rc12['elapsed_ns']/NS_PER_HOUR:4.2f}h "
                f"{fmt_bps_pct(min_rc18['r_carve_bps']):>7s}@{min_rc18['elapsed_ns']/NS_PER_HOUR:4.2f}h"
            )

    # -------------------------------------------------------------------------
    # Section A2: Real Window >= 18h Audit, @18h vs @12h Triggers, V3 Early Gate
    # -------------------------------------------------------------------------
    print("\n" + "=" * 124)
    print(f"{tag} SECTION A2: REAL TRIGGERS & MINIMUM GAPS (@18h vs @12h, BLOCK A vs BLOCK B, V3 EARLY GATE)")
    print("=" * 124)

    strats_a = [
        ("V1@18h", "V1", 18),
        ("V2@18h", "V2", 18),
        ("V3@18h", "V3", 18),
        ("V2-Cvx18", "CONVEX", 18),
        ("V2-Cvx12", "CONVEX", 12),
    ]

    p18_cnt = sum(1 for p in timelines[("M1_CycleV1", "Micro64")]["pulses"] if p["elapsed_ns"] >= 18 * NS_PER_HOUR)
    print(f"Live pulses >= 18.00h observed: {p18_cnt} (elapsed >= 18.0000h .. {obs_h:.4f}h)")

    print("\n-- Table A2a: Minimum Gap (r - theta) in LIVE >= 18.00h Window (Block A vs Block B) --")
    print(
        f"{'Arm':10s} {'Tier':11s} {'Blk':3s} | "
        f"{'V1@18h':>16s} | {'V2@18h':>16s} | {'V3@18h':>16s} | {'V2-Cvx18':>16s} | {'V2-Cvx12':>16s}"
    )
    for arm in ARMS_TARGET:
        for tier in TIERS_ORDER:
            tl = timelines[(arm, tier)]
            for blk_lbl, carve in (("A", False), ("B", True)):
                cols = []
                for _, fam, tlk in strats_a:
                    res = evaluate_empirical_strategy(tl, fam, tlk, carve, min_elapsed_ns=18 * NS_PER_HOUR)
                    if res["hit_pulse"] is not None:
                        hp = res["hit_pulse"]
                        cols.append(f"HIT@{hp['elapsed_ns']/NS_PER_HOUR:5.2f}h")
                    elif res["min_gap_p"] is not None:
                        gp = res["min_gap_p"]
                        cols.append(f"{res['min_gap_bps']:+6d}bp@{gp['elapsed_ns']/NS_PER_HOUR:5.2f}h")
                    else:
                        cols.append("G<Gmin / LOCKED")
                print(
                    f"{arm:10s} {tier:11s} {blk_lbl:3s} | "
                    f"{cols[0]:>16s} | {cols[1]:>16s} | {cols[2]:>16s} | {cols[3]:>16s} | {cols[4]:>16s}"
                )

    print("\n-- Table A2b: ALL Real Triggers & Minimum Gaps across Full [0..obs_h] (0..18.05h) --")
    triggered_runs: list[dict[str, Any]] = []
    print(
        f"{'Arm':10s} {'Tier':11s} {'Blk':3s} | "
        f"{'V1@18h':>16s} | {'V2@18h':>16s} | {'V3@18h':>16s} | {'V2-Cvx18':>16s} | {'V2-Cvx12':>16s}"
    )
    for arm in ARMS_TARGET:
        for tier in TIERS_ORDER:
            tl = timelines[(arm, tier)]
            for blk_lbl, carve in (("A", False), ("B", True)):
                cols = []
                for s_lbl, fam, tlk in strats_a:
                    res = evaluate_empirical_strategy(tl, fam, tlk, carve, min_elapsed_ns=0)
                    if res["hit_pulse"] is not None:
                        hp = res["hit_pulse"]
                        cols.append(f"HIT@{hp['elapsed_ns']/NS_PER_HOUR:5.2f}h")
                        triggered_runs.append(
                            {
                                "arm": arm,
                                "tier": tier,
                                "block": blk_lbl,
                                "carve": carve,
                                "strategy": s_lbl,
                                "pulse": hp,
                                "theta_bps": res["hit_theta_bps"],
                                "settlement": res["settlement"],
                            }
                        )
                    elif res["min_gap_p"] is not None:
                        gp = res["min_gap_p"]
                        cols.append(f"{res['min_gap_bps']:+6d}bp@{gp['elapsed_ns']/NS_PER_HOUR:5.2f}h")
                    else:
                        cols.append("NO_ELIGIBLE")
                print(
                    f"{arm:10s} {tier:11s} {blk_lbl:3s} | "
                    f"{cols[0]:>16s} | {cols[1]:>16s} | {cols[2]:>16s} | {cols[3]:>16s} | {cols[4]:>16s}"
                )

    print(f"\nTriggered real flushes in [0..{obs_h:.2f}h]: {len(triggered_runs)}")
    for tr in triggered_runs:
        hp = tr["pulse"]
        st = tr["settlement"]
        rb = hp["r_carve_bps"] if tr["carve"] else hp["r_bps"]
        g_act = hp["g_carve_e8"] if tr["carve"] else hp["g_e8"]
        end_p = timelines[(tr["arm"], tr["tier"])]["pulses"][-1]
        mtm_at_flush = st["op_after_e8"] + st["vault_locked_after_e8"]
        mtm_at_end = end_p["wallet_e8"] - end_p["l_red_e8"]
        print(
            f"  [REAL_HIT] {tr['arm']} {tr['tier']} Blk{tr['block']} {tr['strategy']}: "
            f"p={hp['pulse_seq']} t={hp['elapsed_ns']/NS_PER_HOUR:.4f}h ({ts_hms(hp['ts_ns'])} UTC) "
            f"N={hp['n_red']} G={fmt_usd(g_act)} L={fmt_usd(hp['l_red_e8'])} "
            f"r={fmt_bps_pct(rb)} <= th={fmt_bps_pct(tr['theta_bps'])} | "
            f"DebtPd={fmt_usd(st['debt_paid_e8'])} DebtRem={fmt_usd(st['liq_debt_after_e8'])} "
            f"Vault={fmt_usd(st['vault_e8'])} OpAfter={fmt_usd(st['op_after_e8'])} | "
            f"MTM@flush={fmt_usd(mtm_at_flush)} vs Hold@{obs_h:.2f}h={fmt_usd(mtm_at_end)} "
            f"(drift_e8={st['drift_e8']})"
        )

    print("\n-- Table A2c: V3 Early Gate (<18h: G >= 10% W_op && L/G <= 8% [Guard 2: liq_debt == 0]) --")
    print(
        f"{'Arm':10s} {'Tier':11s} | {'max G/Wop':>9s} {'max Gc/Wop':>10s} | "
        f"{'Pulses G>=10% (A/B)':>19s} {'Early Hits (A/B)':>16s} {'Min r% overall':>15s}"
    )
    for arm in ARMS_TARGET:
        for tier in TIERS_ORDER:
            pls_pre = [p for p in timelines[(arm, tier)]["pulses"] if p["elapsed_ns"] < 18 * NS_PER_HOUR]
            max_gw = max((p["g_e8"] * BPS_DENOM) // p["w_op_e8"] for p in pls_pre)
            max_gcw = max((p["g_carve_e8"] * BPS_DENOM) // p["w_op_e8"] for p in pls_pre)
            ge10_a = sum(1 for p in pls_pre if p["g_e8"] >= g_min_e8(p["w_op_e8"], G_MIN_V3_EARLY_BPS))
            ge10_b = sum(
                1
                for p in pls_pre
                if p["liq_cum_e8"] == 0 and p["g_carve_e8"] >= g_min_e8(p["w_op_e8"], G_MIN_V3_EARLY_BPS)
            )
            min_r_all = min((p["r_bps"] for p in pls_pre if p["r_bps"] is not None), default=10**9)
            print(
                f"{arm:10s} {tier:11s} | {fmt_bps_pct(max_gw):>9s} {fmt_bps_pct(max_gcw):>10s} | "
                f"{ge10_a:8d} / {ge10_b:<8d} | {'0 / 0':>16s} | {fmt_bps_pct(min_r_all):>15s}"
            )

    # -------------------------------------------------------------------------
    # Section A3: Extended Baby Immunity (<30 min) up to obs_h - 1h
    # -------------------------------------------------------------------------
    print("\n" + "=" * 124)
    print(f"{tag} SECTION A3: EXTENDED BABY IMMUNITY (<30 MIN) AUDIT UP TO {obs_h - 1.0:.2f}h")
    print("=" * 124)

    def eval_open_at_cut(arm: str, cut_ns: int) -> dict[str, dict[str, int]]:
        enum_arm = DIR_TO_ENUM[arm]
        tr_arm = data["arms"][arm]["trades"]
        op_arm = [p for p in ls["open_positions"] if p["arm"] == enum_arm]
        buckets = {
            "lt30": {"tot": 0, "tp": 0, "stub": 0, "liq": 0, "open": 0, "tp_net_e8": 0, "other_net_e8": 0},
            "ge30": {"tot": 0, "tp": 0, "stub": 0, "liq": 0, "open": 0, "tp_net_e8": 0, "other_net_e8": 0},
        }
        for t in tr_arm:
            f_ts, c_ts = int(t["first_fill_ts_ns"]), int(t["close_ts_ns"])
            if f_ts <= cut_ns < c_ts:
                bkey = "lt30" if (cut_ns - f_ts) < 30 * NS_PER_MIN else "ge30"
                b = buckets[bkey]
                b["tot"] += 1
                er = t["exit_reason"]
                net_v = int(t["net_e8"])
                if er == "TakeProfitSv":
                    b["tp"] += 1
                    b["tp_net_e8"] += net_v
                elif er == "PruneAntiStub":
                    b["stub"] += 1
                    b["other_net_e8"] += net_v
                elif er == "IsolatedLiquidation":
                    b["liq"] += 1
                    b["other_net_e8"] += net_v
                else:
                    b["other_net_e8"] += net_v
        for p in op_arm:
            e_ts = int(p["entry_ts_ns"])
            if e_ts <= cut_ns:
                bkey = "lt30" if (cut_ns - e_ts) < 30 * NS_PER_MIN else "ge30"
                buckets[bkey]["tot"] += 1
                buckets[bkey]["open"] += 1
        return buckets

    for arm in ARMS_TARGET:
        chk = eval_open_at_cut(arm, data["t_end_ns"])
        tot_at_end = chk["lt30"]["tot"] + chk["ge30"]["tot"]
        exp_end = sum(1 for p in ls["open_positions"] if p["arm"] == DIR_TO_ENUM[arm])
        assert tot_at_end == exp_end, f"Open reconstruction mismatch: {tot_at_end} vs {exp_end}"

    max_half_idx = max(16, int((obs_h - 1.0) * 2.0))
    last_cut_h = max_half_idx / 2.0
    fixed_cuts = [8.0, 12.0, 15.0]
    for tr in triggered_runs:
        ch = round(tr["pulse"]["elapsed_ns"] / NS_PER_HOUR, 4)
        if all(abs(ch - x) > 0.05 for x in fixed_cuts):
            fixed_cuts.append(ch)
    if last_cut_h not in fixed_cuts and last_cut_h > 15.0:
        fixed_cuts.append(last_cut_h)
    fixed_cuts.sort()

    print(
        f"{'Arm':10s} {'CutH':>6s} | "
        f"{'<30m (n/TP/Stb/Liq/Op | TP% | TP_Net$)':>40s} | "
        f"{'>=30m (n/TP/Stb/Liq/Op | TP% | TP_Net$)':>41s}"
    )
    for arm in ARMS_TARGET:
        for ch in fixed_cuts:
            b = eval_open_at_cut(arm, data["t0_ns"] + int(ch * NS_PER_HOUR))
            lt, ge = b["lt30"], b["ge30"]
            lt_p = 100.0 * lt["tp"] / lt["tot"] if lt["tot"] else 0.0
            ge_p = 100.0 * ge["tp"] / ge["tot"] if ge["tot"] else 0.0
            s_lt = f"{lt['tot']:2d}/{lt['tp']:2d}/{lt['stub']:1d}/{lt['liq']:1d}/{lt['open']:2d} | {lt_p:5.1f}% | {fmt_usd(lt['tp_net_e8'], True):>8s}"
            s_ge = f"{ge['tot']:2d}/{ge['tp']:2d}/{ge['stub']:1d}/{ge['liq']:1d}/{ge['open']:2d} | {ge_p:5.1f}% | {fmt_usd(ge['tp_net_e8'], True):>8s}"
            print(f"{arm:10s} {ch:5.2f}h | {s_lt:>40s} | {s_ge:>41s}")

    print(f"\n-- Table A3b: Pooled 30-Min Cut Grid [8.0h..{last_cut_h:.1f}h] ({max_half_idx - 15} cuts, >=60m remaining) --")
    print(
        f"{'Arm':10s} | {'<30m Tot':>8s} {'TP':>4s} {'Stb':>4s} {'Liq':>4s} {'Op':>4s} {'TP%':>6s} {'TP_Net$':>8s} | "
        f"{'>=30m Tot':>9s} {'TP':>4s} {'Stb':>4s} {'Liq':>4s} {'Op':>4s} {'TP%':>6s} {'TP_Net$':>8s} {'LiqNet$':>9s}"
    )
    for arm in ARMS_TARGET:
        agg = {"lt30": Counter(), "ge30": Counter()}
        for half_i in range(16, max_half_idx + 1):
            b = eval_open_at_cut(arm, data["t0_ns"] + half_i * 30 * NS_PER_MIN)
            for k in ("lt30", "ge30"):
                for fld, val in b[k].items():
                    agg[k][fld] += val
        lt, ge = agg["lt30"], agg["ge30"]
        print(
            f"{arm:10s} | {lt['tot']:8d} {lt['tp']:4d} {lt['stub']:4d} {lt['liq']:4d} {lt['open']:4d} "
            f"{100.0*lt['tp']/max(1,lt['tot']):5.1f}% {fmt_usd(lt['tp_net_e8'], True):>8s} | "
            f"{ge['tot']:9d} {ge['tp']:4d} {ge['stub']:4d} {ge['liq']:4d} {ge['open']:4d} "
            f"{100.0*ge['tp']/max(1,ge['tot']):5.1f}% {fmt_usd(ge['tp_net_e8'], True):>8s} {fmt_usd(ge['other_net_e8'], True):>9s}"
        )

    return timelines, triggered_runs


# =============================================================================
# 5. Parte B — [SYNTHETIC_CONTINUATION obs_h..72.00h] (10-min Sub-Steps)
# =============================================================================


def extract_hourly_blocks_10m(
    tl: dict[str, Any], max_full_h: int
) -> list[tuple[list[tuple[int, int, int, int]], int]]:
    """Extracts full empirical 1-hour blocks, each split into 6 exact 10m sub-steps."""
    pls = tl["pulses"]
    blocks: list[tuple[list[tuple[int, int, int, int]], int]] = []
    prev_gc = 0
    prev_lr = 0
    prev_nr = 0
    prev_lq = 0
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


def build_deterministic_scenarios(
    dg_mean_e8: int, w0_e8: int, start_h: int
) -> dict[str, list[tuple[int, int, int, int, int, bool]]]:
    """Hourly specs for hours start_h..72: (dg_e8, add_bps, dec_bps, tgt_n, liq_e8, stress_wave)."""
    clip_liq_e8 = (w0_e8 * FULL_CLIP_MARGIN_PPM) // 1_000_000
    s1, s2, s3, s4 = [], [], [], []
    for h in range(start_h, 73):
        s1.append((dg_mean_e8, 2_000, 500, 3, 0, False))
        s2.append(((dg_mean_e8 * 75) // 100, 3_800, 100, 8, 0, False))
        s3.append((dg_mean_e8, 2_600, 300, 6, clip_liq_e8 if h in (24, 48) else 0, False))
        if h <= 27:
            s4.append(((dg_mean_e8 * 60) // 100, 5_000, 0, 6, 0, True))
        elif h <= 39:
            s4.append(((dg_mean_e8 * 120) // 100, 500, 1_500, 2, 0, False))
        elif h <= 55:
            s4.append(((dg_mean_e8 * 65) // 100, 4_200, 100, 7, clip_liq_e8 if h == 44 else 0, True))
        else:
            s4.append(((dg_mean_e8 * 125) // 100, 500, 1_400, 2, 0, False))
    return {
        "S1_STEADY_REVERT": s1,
        "S2_CONGESTED_LIMBO": s2,
        "S3_ONE_LIQ_PER_DAY": s3,
        "S4_STRESS_REVERT_TRAP": s4,
    }


def _split_int_6(total: int) -> tuple[int, int, int, int, int, int]:
    q, r = divmod(total, 6)
    return (q, q, q, q, q, q + r)


_WAVE_CALM = (-500, -900, 200, 900, 300, 0)
_WAVE_STRESS = (-600, -1000, 400, 1600, 600, 0)
_S2_N_PATTERN = (7, 8, 9, 7, 8, 9)


@dataclass(frozen=True)
class StrategySpec:
    label: str
    family: str           # "V1" | "V2" | "V3" | "CONVEX"
    t_lock_h: int         # 12 | 18 | 24
    valve_40: bool = False
    valve_h: int = 54
    maker_fill_bps: int = 0   # 0 | 5_000 | 10_000 (for V3 only)


def simulate_to_72h(
    tl: dict[str, Any],
    spec: StrategySpec,
    block_b: bool,
    mode: str,
    det_steps: list[tuple[int, int, int, int, int, bool]] | None = None,
    boot_blocks: list[list[tuple[int, int, int, int]]] | None = None,
) -> dict[str, int]:
    """Exact E8 10-minute sub-step simulation from last_p to 72.00h."""
    last_p = tl["pulses"][-1]
    w0_e8 = tl["w0_e8"]
    settlement = "NET_50_50" if block_b else "GROSS_50_HWM"
    ledger = make_ledger_at_pulse(w0_e8, last_p, block_b, settlement)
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
        cap_h = spec.t_lock_h + 32
        g_min_bps = G_MIN_V1_V2_BPS
    elif fam == "V2":
        cap_h = spec.t_lock_h + 25
        g_min_bps = G_MIN_V1_V2_BPS
    elif fam == "V3":
        cap_h = 72
        g_min_bps = G_MIN_V3_BPS
    else:
        cap_h = spec.t_lock_h + 24
        g_min_bps = G_MIN_CONVEX_BPS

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
    sum_r_paid_bps = 0
    mins_under_w0 = 0
    min_op_wallet_e8 = ledger.op_wallet_e8
    neg_compound_cnt = 0
    freeze_mins = 0
    forgone_tp_e8 = 0
    maker_rebate_tot_e8 = 0

    def execute_flush(ts_ns: int) -> None:
        nonlocal l_core_e8, l_eff_e8, n_red, cycle_start_ns, cycles_completed
        nonlocal first_flush_min, sum_r_paid_bps, neg_compound_cnt, min_op_wallet_e8
        nonlocal maker_rebate_tot_e8
        rebate_e8 = 0
        if fam == "V3" and spec.maker_fill_bps > 0 and l_eff_e8 > 0 and n_red > 0:
            clip_e8 = (ledger.w_op_cycle_e8 * CLIP_NUM) // CLIP_DEN
            red_notional_e8 = (n_red * clip_e8 * emp_fill_bps) // BPS_DENOM
            rebate_e8 = min(
                l_eff_e8,
                (red_notional_e8 * VIP0_FEE_DIFF_PPM * spec.maker_fill_bps)
                // (1_000_000 * BPS_DENOM),
            )
        cost_e8 = l_eff_e8 - rebate_e8
        rb = ratio_bps_ceil(cost_e8, ledger.cycle_g_e8) or 0
        st = ledger.settle_cycle_flush(cost_e8)
        maker_rebate_tot_e8 += rebate_e8
        cycles_completed += 1
        if first_flush_min < 0:
            first_flush_min = (ts_ns - t0_ns) // NS_PER_MIN
        sum_r_paid_bps += rb
        neg_compound_cnt += st["neg_compound"]
        if ledger.op_wallet_e8 < min_op_wallet_e8:
            min_op_wallet_e8 = ledger.op_wallet_e8
        l_core_e8 = 0
        l_eff_e8 = 0
        n_red = 0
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
            # Exact Rust limbo accumulation for V1/V2/Convex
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
                th = theta_v2_convex_bps(
                    el_ns,
                    n_red,
                    t_lock_ns=t_lock_ns,
                    valve_40=spec.valve_40,
                    valve_time_ns=spec.valve_h * NS_PER_HOUR,
                )
            if (
                th is not None
                and ledger.cycle_g_e8 >= g_min_e8(ledger.w_op_cycle_e8, g_min_bps)
                and ratio_within_theta_bps(l_eff_e8, ledger.cycle_g_e8, th)
            ):
                execute_flush(ts_ns)
        prev_eval_ns = max(prev_eval_ns, ts_ns)

    # Evaluate once at empirical boundary t_obs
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
                frozen = v3_fsm is not None and v3_fsm.entry_freeze
                dg_sub = dg_parts[sub]
                if frozen:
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
                if l_eff_e8 <= 0:
                    n_red = 0
                elif tgt_n == 8:
                    n_red = _S2_N_PATTERN[sub]
                else:
                    n_red = tgt_n

                if lq_sub > 0 and v3_fsm is not None:
                    v3_fsm.on_liquidation_while_armed(
                        ts_ns,
                        ledger.w_op_cycle_e8,
                        ledger.cycle_g_e8,
                        l_eff_e8,
                        n_red,
                        ledger.liq_debt_e8,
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
                frozen = v3_fsm is not None and v3_fsm.entry_freeze
                if frozen:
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
                        ts_ns,
                        ledger.w_op_cycle_e8,
                        ledger.cycle_g_e8,
                        l_eff_e8,
                        n_red,
                        ledger.liq_debt_e8,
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
        "sum_r_paid_bps": sum_r_paid_bps,
        "vault_locked_e8": ledger.vault_locked_e8,
        "op_wallet_e8": ledger.op_wallet_e8,
        "e_total_mtm_e8": e_total_mtm_e8,
        "mins_under_w0": mins_under_w0,
        "decap": 1 if (ledger.op_wallet_e8 < w0_e8 or min_op_wallet_e8 < w0_e8) else 0,
        "neg_compound_cnt": neg_compound_cnt,
        "armed_cnt": v3_fsm.armed_cnt if v3_fsm is not None else 0,
        "disarm_cnt": v3_fsm.disarm_cnt if v3_fsm is not None else 0,
        "freeze_mins": freeze_mins,
        "forgone_tp_e8": forgone_tp_e8,
        "maker_rebate_e8": maker_rebate_tot_e8,
        "drift_e8": ledger.drift_e8(),
    }


def _agg_results(outs: list[dict[str, int]], n_runs: int) -> dict[str, Any]:
    cyc = sum(o["cycles_completed"] for o in outs) / n_runs
    fhs = [o["first_flush_min"] / 60.0 for o in outs if o["first_flush_min"] >= 0]
    t_1st_h = (sum(fhs) / len(fhs)) if fhs else -1.0
    lmb_h = (sum(o["limbo_mins"] for o in outs) / n_runs) / 60.0
    tot_r = sum(o["sum_r_paid_bps"] for o in outs)
    tot_c = sum(o["cycles_completed"] for o in outs)
    avg_r_pct = (tot_r / max(1, tot_c)) / 100.0
    vault_e8 = sum(o["vault_locked_e8"] for o in outs) // n_runs
    op_e8 = sum(o["op_wallet_e8"] for o in outs) // n_runs
    mtm_e8 = sum(o["e_total_mtm_e8"] for o in outs) // n_runs
    days_w0 = (sum(o["mins_under_w0"] for o in outs) / n_runs) / (60.0 * 24.0)
    decap_pct = 100.0 * sum(o["decap"] for o in outs) / len(outs)
    arm_c = sum(o["armed_cnt"] for o in outs) / n_runs
    dis_c = sum(o["disarm_cnt"] for o in outs) / n_runs
    frz_m = sum(o["freeze_mins"] for o in outs) / n_runs
    fg_e8 = sum(o["forgone_tp_e8"] for o in outs) // n_runs
    mr_e8 = sum(o["maker_rebate_e8"] for o in outs) // n_runs
    return {
        "cyc": cyc,
        "t_1st_h": t_1st_h,
        "lmb_h": lmb_h,
        "avg_r_pct": avg_r_pct,
        "vault_e8": vault_e8,
        "op_e8": op_e8,
        "mtm_e8": mtm_e8,
        "days_w0": days_w0,
        "decap_pct": decap_pct,
        "arm_c": arm_c,
        "dis_c": dis_c,
        "frz_m": frz_m,
        "fg_e8": fg_e8,
        "mr_e8": mr_e8,
    }


def run_part_b(data: dict[str, Any], timelines: dict[tuple[str, str], dict[str, Any]]) -> None:
    obs_h = data["obs_h"]
    print("\n" + "=" * 124)
    print(f"[SYNTHETIC_CONTINUATION {obs_h:.2f}..72.00h] WARNING: MODEL PROJECTION, NOT REAL OOS EVIDENCE")
    print("=" * 124)
    if obs_h >= 72.0:
        print("  Snapshot already covers >= 72h empirically; synthetic continuation skipped.")
        return

    full_obs_h = int(obs_h)
    start_h = (timelines[("M1_CycleV1", "Micro64")]["pulses"][-1]["elapsed_ns"] // NS_PER_HOUR) + 1
    n_steps_h = 72 - start_h + 1
    n_boot = 200
    rng = random.Random(42)

    boot_emp_paths: dict[tuple[str, str], list[list[list[tuple[int, int, int, int]]]]] = {}
    boot_noliq_paths: dict[tuple[str, str], list[list[list[tuple[int, int, int, int]]]]] = {}
    det_scen_map: dict[tuple[str, str], dict[str, list[tuple[int, int, int, int, int, bool]]]] = {}

    for arm in ARMS_TARGET:
        for tier in TIERS_ORDER:
            tl = timelines[(arm, tier)]
            blocks = extract_hourly_blocks_10m(tl, full_obs_h)
            blocks_all = [b[0] for b in blocks]
            blocks_noliq = [b[0] for b in blocks if b[1] == 0]
            dg_mean = sum(sum(s[0] for s in b) for b in blocks_all) // len(blocks_all)
            det_scen_map[(arm, tier)] = build_deterministic_scenarios(dg_mean, tl["w0_e8"], start_h)
            boot_emp_paths[(arm, tier)] = [
                [blocks_all[rng.randrange(len(blocks_all))] for _ in range(n_steps_h)]
                for _ in range(n_boot)
            ]
            boot_noliq_paths[(arm, tier)] = [
                [blocks_noliq[rng.randrange(len(blocks_noliq))] for _ in range(n_steps_h)]
                for _ in range(n_boot)
            ]

    core_strats = [
        StrategySpec("V1@18h", "V1", 18),
        StrategySpec("V1@24h [ctrl]", "V1", 24),
        StrategySpec("V2@18h", "V2", 18),
        StrategySpec("V2@24h [ctrl]", "V2", 24),
        StrategySpec("V3@18h (Mkr=50%)", "V3", 18, maker_fill_bps=5_000),
        StrategySpec("V3@24h [ctrl] (M50%)", "V3", 24, maker_fill_bps=5_000),
        StrategySpec("V2-Convex18", "CONVEX", 18, valve_40=False),
        StrategySpec("V2-Convex18+Vlv40@54", "CONVEX", 18, valve_40=True, valve_h=54),
        StrategySpec("V2-Convex12 [ctrl]", "CONVEX", 12, valve_40=False),
        StrategySpec("V2-Convex12+V40@48 [c]", "CONVEX", 12, valve_40=True, valve_h=48),
    ]
    v3_sens_strats = [
        StrategySpec("V3@18h (Mkr=0%)", "V3", 18, maker_fill_bps=0),
        StrategySpec("V3@18h (Mkr=50%)", "V3", 18, maker_fill_bps=5_000),
        StrategySpec("V3@18h (Mkr=100%)", "V3", 18, maker_fill_bps=10_000),
        StrategySpec("V3@24h (Mkr=0%)", "V3", 24, maker_fill_bps=0),
        StrategySpec("V3@24h (Mkr=50%)", "V3", 24, maker_fill_bps=5_000),
        StrategySpec("V3@24h (Mkr=100%)", "V3", 24, maker_fill_bps=10_000),
    ]

    suites = [
        ("S1_STEADY_REVERT", False, None),
        ("S2_CONGESTED_LIMBO", False, None),
        ("S3_ONE_LIQ_PER_DAY", False, None),
        ("S4_STRESS_REVERT_TRAP", False, None),
        ("BOOT_EMP_200", True, boot_emp_paths),
        ("BOOT_NOLIQ_200", True, boot_noliq_paths),
    ]

    # Store aggregated results for Table B2 & B3
    results: dict[tuple[str, str, str], dict[str, Any]] = {}
    all_strats_unique = {s.label: s for s in core_strats + v3_sens_strats}.values()

    for blk_lbl, block_b in (("A", False), ("B", True)):
        for sc_name, is_boot, bdict in suites:
            runs = n_boot if is_boot else 1
            for sp in all_strats_unique:
                per_run_sums: list[dict[str, int]] = []
                for ri in range(runs):
                    acc = Counter()
                    firsts: list[int] = []
                    decap_any = 0
                    for arm in ARMS_TARGET:
                        for tier in TIERS_ORDER:
                            tl = timelines[(arm, tier)]
                            if is_boot:
                                assert bdict is not None
                                out = simulate_to_72h(
                                    tl, sp, block_b, "BOOT", boot_blocks=bdict[(arm, tier)][ri]
                                )
                            else:
                                out = simulate_to_72h(
                                    tl, sp, block_b, "DET", det_steps=det_scen_map[(arm, tier)][sc_name]
                                )
                            for k, v in out.items():
                                if k not in ("first_flush_min", "drift_e8"):
                                    acc[k] += v
                            if out["first_flush_min"] >= 0:
                                firsts.append(out["first_flush_min"])
                            decap_any += out["decap"]
                    acc_d = dict(acc)
                    acc_d["first_flush_min"] = round(sum(firsts) / len(firsts)) if firsts else -1
                    acc_d["decap_port"] = decap_any
                    per_run_sums.append(acc_d)
                agg = _agg_results(per_run_sums, runs)
                agg["decap_pct"] = 100.0 * sum(r["decap_port"] for r in per_run_sums) / (runs * 6)
                results[(blk_lbl, sc_name, sp.label)] = agg

    for blk_lbl, blk_title in (
        ("A", "BLOCK A: PURE CURVE/FLOOR ISOLATION (GROSS_50_HWM, NO CARVE-OUT, V3 GUARDS OFF)"),
        ("B", "BLOCK B: V4.1 CANDIDATE ARCHITECTURE (NET_50_50 + CARVE-OUT, V3 GUARDS 1 & 2 ON)"),
    ):
        print(f"\n-- Table B1{blk_lbl}: {blk_title} --")
        print(
            f"{'Suite':22s} {'Strategy':23s} | {'Cyc':>5s} {'t1st':>6s} {'LmbH':>5s} {'avgR%':>6s} | "
            f"{'Vault$':>9s} {'OpWal$':>10s} {'E_MTM$':>10s} {'Days<W0':>7s} {'Decap%':>6s} | {'V3(Arm/Dis/FrzM)':>16s}"
        )
        for sc_name, _, _ in suites:
            for sp in core_strats:
                r = results[(blk_lbl, sc_name, sp.label)]
                t1s = f"{r['t_1st_h']:5.1f}h" if r["t_1st_h"] >= 0 else "  NONE"
                v3_s = (
                    f"{r['arm_c']:4.1f}/{r['dis_c']:4.1f}/{r['frz_m']:5.0f}"
                    if sp.family == "V3"
                    else "-"
                )
                print(
                    f"{sc_name:22s} {sp.label:23s} | {r['cyc']:5.1f} {t1s:>6s} {r['lmb_h']:5.1f} "
                    f"{r['avg_r_pct']:5.2f}% | {fmt_usd(r['vault_e8']):>9s} {fmt_usd(r['op_e8']):>10s} "
                    f"{fmt_usd(r['mtm_e8']):>10s} {r['days_w0']:7.2f} {r['decap_pct']:5.1f}% | {v3_s:>16s}"
                )
            print("-" * 124)

    print("\n-- Table B2: DIRECT FLOOR CONTRAST (12h vs 18h vs 24h) & OCKHAM DELTAS --")
    pairs = [
        ("V1@18h - V1@24h", "V1@18h", "V1@24h [ctrl]"),
        ("V2@18h - V2@24h", "V2@18h", "V2@24h [ctrl]"),
        ("V3@18h - V3@24h (M50%)", "V3@18h (Mkr=50%)", "V3@24h [ctrl] (M50%)"),
        ("Cvx18 - Cvx12", "V2-Convex18", "V2-Convex12 [ctrl]"),
        ("Cvx18 - V2@24h", "V2-Convex18", "V2@24h [ctrl]"),
        ("Cvx18 - V2@18h", "V2-Convex18", "V2@18h"),
        ("V3@18h(50%) - Cvx18", "V3@18h (Mkr=50%)", "V2-Convex18"),
        ("V3@18h(50%) - V2@18h", "V3@18h (Mkr=50%)", "V2@18h"),
    ]
    print(
        f"{'Blk':3s} {'Suite':22s} {'Contrast':23s} | {'dCyc':>6s} {'dt1st':>7s} {'dLmbH':>7s} | "
        f"{'dVault$':>10s} {'dOpWal$':>10s} {'dE_MTM$':>10s} {'dDecap%':>8s}"
    )
    for blk_lbl in ("A", "B"):
        for sc_name, _, _ in suites[:5]:  # S1..S4 + BOOT_EMP_200
            for p_lbl, s_new, s_ref in pairs:
                rn = results[(blk_lbl, sc_name, s_new)]
                rr = results[(blk_lbl, sc_name, s_ref)]
                dt1 = (
                    f"{rn['t_1st_h'] - rr['t_1st_h']:+6.1f}h"
                    if (rn["t_1st_h"] >= 0 and rr["t_1st_h"] >= 0)
                    else "    N/A"
                )
                print(
                    f"{blk_lbl:3s} {sc_name:22s} {p_lbl:23s} | "
                    f"{rn['cyc'] - rr['cyc']:+6.1f} {dt1:>7s} {rn['lmb_h'] - rr['lmb_h']:+7.1f} | "
                    f"{fmt_usd(rn['vault_e8'] - rr['vault_e8'], True):>10s} "
                    f"{fmt_usd(rn['op_e8'] - rr['op_e8'], True):>10s} "
                    f"{fmt_usd(rn['mtm_e8'] - rr['mtm_e8'], True):>10s} "
                    f"{rn['decap_pct'] - rr['decap_pct']:+7.1f}%"
                )
            print("-" * 124)

    print("\n-- Table B3: V3 MAKER FILL SENSITIVITY (0% / 50% / 100%) & ENTRY_FREEZE COST --")
    print(
        f"{'Blk':3s} {'Suite':22s} {'V3 Variant':18s} | {'Cyc':>5s} {'E_MTM$':>10s} {'Vault$':>9s} | "
        f"{'Arm/Dis':>9s} {'FrzM':>5s} {'FrgTP$':>8s} {'MkrReb$':>8s} | "
        f"{'dMTM_Cvx18':>10s} {'dMTM_V2@18':>10s}"
    )
    for blk_lbl in ("A", "B"):
        for sc_name, _, _ in suites[:5]:
            r_cx = results[(blk_lbl, sc_name, "V2-Convex18")]
            r_v2 = results[(blk_lbl, sc_name, "V2@18h")]
            for sp in v3_sens_strats:
                r = results[(blk_lbl, sc_name, sp.label)]
                print(
                    f"{blk_lbl:3s} {sc_name:22s} {sp.label:18s} | {r['cyc']:5.1f} "
                    f"{fmt_usd(r['mtm_e8']):>10s} {fmt_usd(r['vault_e8']):>9s} | "
                    f"{r['arm_c']:4.1f}/{r['dis_c']:4.1f} {r['frz_m']:5.0f} "
                    f"{fmt_usd(r['fg_e8']):>8s} {fmt_usd(r['mr_e8']):>8s} | "
                    f"{fmt_usd(r['mtm_e8'] - r_cx['mtm_e8'], True):>10s} "
                    f"{fmt_usd(r['mtm_e8'] - r_v2['mtm_e8'], True):>10s}"
                )
            print("-" * 124)


# =============================================================================
# 6. Red-Team Exhaustive Self-Tests (--self-test)
# =============================================================================


def test_1_analytical_curves_and_rust_parity() -> None:
    ramp = 24 * NS_PER_HOUR
    assert 2_500 * ramp * ramp < I128_MAX

    # V1@18h (18/30/50h) & V1@24h (24/36/56h)
    assert theta_v1_bps(17 * NS_PER_HOUR, 18) is None
    assert theta_v1_bps(18 * NS_PER_HOUR, 18) == 1_500
    assert theta_v1_bps(30 * NS_PER_HOUR, 18) == 1_500
    assert theta_v1_bps(42 * NS_PER_HOUR, 18) == 2_700
    assert theta_v1_bps(50 * NS_PER_HOUR, 18) == 3_500
    assert theta_v1_bps(23 * NS_PER_HOUR, 24) is None
    assert theta_v1_bps(24 * NS_PER_HOUR, 24) == 1_500
    assert theta_v1_bps(36 * NS_PER_HOUR, 24) == 1_500
    assert theta_v1_bps(56 * NS_PER_HOUR, 24) == 3_500

    # V2@18h (18/43h) & V2@24h (24/49h)
    assert theta_v2_bps(17 * NS_PER_HOUR, 18) is None
    assert theta_v2_bps(18 * NS_PER_HOUR, 18) == 1_000
    assert theta_v2_bps(43 * NS_PER_HOUR, 18) == 3_500
    assert theta_v2_bps(24 * NS_PER_HOUR, 24) == 1_000
    assert theta_v2_bps(49 * NS_PER_HOUR, 24) == 3_500

    # V3 exact Rust ramp constants & cap-hit minutes (N=3->1765m, N=6->1154m, N=9->858m)
    assert v3_ramp_step_e6(3) == 850_000
    assert v3_ramp_step_e6(6) == 1_300_000
    assert v3_ramp_step_e6(9) == 1_750_000
    assert v3_ramp_step_e6(15) == 1_900_000
    for n_red, exp_mins in ((3, 1765), (6, 1154), (9, 858)):
        fsm18 = CycleFlushV3Fsm(t_lock_ns=18 * NS_PER_HOUR)
        fsm18.ensure_started(0)
        fsm18.advance_v3_ramp(0, 60 * NS_PER_HOUR, n_red)
        assert fsm18.v3_cap_reached_ts_ns == (18 * 60 + exp_mins) * NS_PER_MIN
        fsm24 = CycleFlushV3Fsm(t_lock_ns=24 * NS_PER_HOUR)
        fsm24.ensure_started(0)
        fsm24.advance_v3_ramp(0, 60 * NS_PER_HOUR, n_red)
        assert fsm24.v3_cap_reached_ts_ns == (24 * 60 + exp_mins) * NS_PER_MIN

    # V2-Convex18 (18->42h, Valve40@54h) & V2-Convex12 (12->36h, Valve40@48h)
    assert theta_v2_convex_bps(18 * NS_PER_HOUR - 1, 9, 18 * NS_PER_HOUR) is None
    assert theta_v2_convex_bps(18 * NS_PER_HOUR, 3, 18 * NS_PER_HOUR) == 1_000
    assert theta_v2_convex_bps(24 * NS_PER_HOUR, 3, 18 * NS_PER_HOUR) == 1_156
    assert theta_v2_convex_bps(24 * NS_PER_HOUR, 6, 18 * NS_PER_HOUR) == 1_390
    assert theta_v2_convex_bps(24 * NS_PER_HOUR, 9, 18 * NS_PER_HOUR) == 1_625
    assert theta_v2_convex_bps(30 * NS_PER_HOUR, 6, 18 * NS_PER_HOUR) == 1_937
    assert theta_v2_convex_bps(42 * NS_PER_HOUR, 3, 18 * NS_PER_HOUR) == 3_500
    assert theta_v2_convex_bps(54 * NS_PER_HOUR - 1, 8, 18 * NS_PER_HOUR, valve_40=True, valve_time_ns=54 * NS_PER_HOUR) == 3_500
    assert theta_v2_convex_bps(54 * NS_PER_HOUR, 5, 18 * NS_PER_HOUR, valve_40=True, valve_time_ns=54 * NS_PER_HOUR) == 3_500
    assert theta_v2_convex_bps(54 * NS_PER_HOUR, 6, 18 * NS_PER_HOUR, valve_40=True, valve_time_ns=54 * NS_PER_HOUR) == 4_000

    assert theta_v2_convex_bps(12 * NS_PER_HOUR, 3, 12 * NS_PER_HOUR) == 1_000
    assert theta_v2_convex_bps(18 * NS_PER_HOUR, 6, 12 * NS_PER_HOUR) == 1_390
    assert theta_v2_convex_bps(36 * NS_PER_HOUR, 3, 12 * NS_PER_HOUR) == 3_500
    assert theta_v2_convex_bps(48 * NS_PER_HOUR, 6, 12 * NS_PER_HOUR, valve_40=True, valve_time_ns=48 * NS_PER_HOUR) == 4_000
    assert g_min_e8(2_000 * E8, G_MIN_CONVEX_BPS) == 50 * E8


def test_2_v3_fsm_rust_parity() -> None:
    w_op = 2_000 * E8  # G_min=30, G_early=200
    t0 = 1_000 * NS_PER_SEC
    lock = 18 * NS_PER_HOUR
    fsm = CycleFlushV3Fsm(t_lock_ns=lock)
    assert fsm.evaluate(t0, w_op, 0, 0, 0) == ACT_NONE
    assert fsm.evaluate(t0 + NS_PER_HOUR, w_op, 198 * E8, 0, 0) == ACT_NONE and not fsm.entry_freeze
    assert fsm.evaluate(t0 + 2 * NS_PER_HOUR, w_op, 200 * E8, 1, 1_620_000_001) == ACT_NONE
    assert fsm.evaluate(t0 + 3 * NS_PER_HOUR, w_op, 200 * E8, 1, 12 * E8) == ACT_ENTER_ARMED
    assert fsm.phase == PHASE_ARMED and fsm.entry_freeze
    assert fsm.evaluate(t0 + 3 * NS_PER_HOUR + NS_PER_MIN, w_op, 200 * E8, 1, 2_602_000_000) == ACT_DISARM_TO_WATCH
    assert not fsm.entry_freeze and fsm.phase == PHASE_LOCKED

    # Ratchet rebound +149 vs +150 bps and defensive disarm > theta+500
    ta = t0 + lock + NS_PER_SEC
    r_fsm = CycleFlushV3Fsm(t_lock_ns=lock)
    r_fsm.evaluate(t0, w_op, 100 * E8, 1, 6 * E8)
    assert r_fsm.evaluate(ta, w_op, 100 * E8, 1, 6 * E8) == ACT_ENTER_ARMED
    assert r_fsm.evaluate(ta + 10 * NS_PER_SEC, w_op, 100 * E8, 1, 4 * E8) == ACT_NONE and r_fsm.r_min_bps == 400
    assert r_fsm.evaluate(ta + 20 * NS_PER_SEC, w_op, 100 * E8, 1, 549_000_000) == ACT_NONE
    assert r_fsm.evaluate(ta + 30 * NS_PER_SEC, w_op, 100 * E8, 1, 550_000_000) == ACT_START_MAKER_EXEC

    # Clean book <= 300 bps & 30m stall timeout
    c_fsm = CycleFlushV3Fsm(t_lock_ns=lock)
    c_fsm.evaluate(t0, w_op, 100 * E8, 1, 3 * E8)
    assert c_fsm.evaluate(ta, w_op, 100 * E8, 1, 3 * E8) == ACT_START_MAKER_EXEC

    s_fsm = CycleFlushV3Fsm(t_lock_ns=lock)
    s_fsm.evaluate(t0, w_op, 100 * E8, 1, 5 * E8)
    s_fsm.evaluate(ta, w_op, 100 * E8, 1, 5 * E8)
    assert s_fsm.evaluate(ta + 10 * NS_PER_MIN, w_op, 100 * E8, 1, 491_000_000) == ACT_NONE
    assert s_fsm.evaluate(ta + 30 * NS_PER_MIN - NS_PER_SEC, w_op, 100 * E8, 1, 491_000_000) == ACT_NONE
    assert s_fsm.evaluate(ta + 30 * NS_PER_MIN, w_op, 100 * E8, 1, 491_000_000) == ACT_START_MAKER_EXEC


def test_3_adversarial_v3_guard1_reanchor_and_nred0() -> None:
    """Adversarial test for Guard 1: liquidation during ARMED under Carve-Out."""
    w_op = 2_000 * E8
    t0 = 1_000 * NS_PER_SEC
    ta = t0 + 18 * NS_PER_HOUR + NS_PER_SEC

    # Case 3A: r_min was 400 bps (L=$4 / G=$100). Later L rises to $5.60 (560 bps),
    # or during a bounce+liq: r_min was 400, another liq leaves L=$5.60? Wait:
    # Even cleaner: before liq, r_min=400; another position enters red and pushes L=$7.50,
    # Wait: if L rises while ARMED, r_min stays 400 -> 550 fires. Suppose BEFORE the liq,
    # r_min was 350 bps (L=$3.50 / G=$100), then reds worsen to $9.00, THEN ONE red liquidates
    # dropping L from $9.00 -> $5.50 (550 bps), while Carve-Out keeps G=$100!
    # WITHOUT Guard 1: 550 >= 350 + 150 -> FALSE rebound StartMakerExec!
    # WITH Guard 1: r_min <- 550 immediately -> stays ARMED, does NOT falsely fire!
    fsm_no = CycleFlushV3Fsm(t_lock_ns=18 * NS_PER_HOUR, guard1_liq_reanchor=False)
    fsm_ok = CycleFlushV3Fsm(t_lock_ns=18 * NS_PER_HOUR, guard1_liq_reanchor=True)
    for f in (fsm_no, fsm_ok):
        f.evaluate(t0, w_op, 100 * E8, 2, 4 * E8)
        assert f.evaluate(ta, w_op, 100 * E8, 2, 4 * E8) == ACT_ENTER_ARMED
        assert f.evaluate(ta + 10 * NS_PER_SEC, w_op, 100 * E8, 2, 350_000_000) == ACT_NONE
        assert f.r_min_bps == 350

    # Liquidation occurs at ta+20s leaving 1 red with L=$5.50, G_carve=$100 (r_post = 550 bps)
    assert fsm_no.evaluate(ta + 20 * NS_PER_SEC, w_op, 100 * E8, 1, 550_000_000, 13 * E8) == ACT_START_MAKER_EXEC
    assert fsm_ok.on_liquidation_while_armed(ta + 20 * NS_PER_SEC, w_op, 100 * E8, 550_000_000, 1, 13 * E8) == ACT_NONE
    assert fsm_ok.r_min_bps == 550 and fsm_ok.r_stall_ref_bps == 550
    assert fsm_ok.evaluate(ta + 20 * NS_PER_SEC, w_op, 100 * E8, 1, 550_000_000, 13 * E8) == ACT_NONE
    assert fsm_ok.phase == PHASE_ARMED
    # Real +150 bps rebound from new anchor 550 -> 700 fires cleanly!
    assert fsm_ok.evaluate(ta + 30 * NS_PER_SEC, w_op, 100 * E8, 1, 700_000_000, 13 * E8) == ACT_START_MAKER_EXEC

    # Case 3B: Liquidation reduces N_red from 1 -> 0 (L_post = 0)
    f_no0 = CycleFlushV3Fsm(t_lock_ns=18 * NS_PER_HOUR, guard1_liq_reanchor=False)
    f_ok0 = CycleFlushV3Fsm(t_lock_ns=18 * NS_PER_HOUR, guard1_liq_reanchor=True)
    for f in (f_no0, f_ok0):
        f.evaluate(t0, w_op, 100 * E8, 1, 5 * E8)
        assert f.evaluate(ta, w_op, 100 * E8, 1, 5 * E8) == ACT_ENTER_ARMED
    assert f_no0.evaluate(ta + 15 * NS_PER_SEC, w_op, 100 * E8, 0, 0, 13 * E8) == ACT_START_MAKER_EXEC
    assert f_ok0.on_liquidation_while_armed(ta + 15 * NS_PER_SEC, w_op, 100 * E8, 0, 0, 13 * E8) == ACT_DISARM_TO_WATCH
    assert f_ok0.phase == PHASE_WATCHING and not f_ok0.entry_freeze and f_ok0.disarm_cnt == 1


def test_4_adversarial_v3_guard2_early_gate_debt_lock() -> None:
    """Adversarial test for Guard 2: block early gate < T_lock while liq_debt_e8 > 0."""
    w_op = 2_000 * E8  # early G_min = $200, early theta = 800 bps
    t0 = 1_000 * NS_PER_SEC
    t_early = t0 + 10 * NS_PER_HOUR

    fsm_no = CycleFlushV3Fsm(t_lock_ns=18 * NS_PER_HOUR, guard2_debt_zero=False)
    fsm_ok = CycleFlushV3Fsm(t_lock_ns=18 * NS_PER_HOUR, guard2_debt_zero=True)
    for f in (fsm_no, fsm_ok):
        f.evaluate(t0, w_op, 0, 0, 0, 0)

    # G_carve = $250 >= $200, L = $10 -> r = 400 bps <= 800 bps, BUT liq_debt_e8 = $13 > 0!
    assert fsm_no.evaluate(t_early, w_op, 250 * E8, 1, 10 * E8, 13 * E8) == ACT_ENTER_ARMED
    assert fsm_ok.evaluate(t_early, w_op, 250 * E8, 1, 10 * E8, 13 * E8) == ACT_NONE
    assert fsm_ok.phase == PHASE_LOCKED and not fsm_ok.entry_freeze

    # Once liq_debt_e8 == 0, early gate unlocks cleanly
    assert fsm_ok.evaluate(t_early + NS_PER_MIN, w_op, 250 * E8, 1, 10 * E8, 0) == ACT_ENTER_ARMED
    assert fsm_ok.phase == PHASE_ARMED and fsm_ok.early_armed and fsm_ok.entry_freeze

    # If a new liquidation creates debt while early_armed, Guard 2 disarms cleanly
    assert fsm_ok.evaluate(t_early + 2 * NS_PER_MIN, w_op, 250 * E8, 1, 10 * E8, 5 * E8) == ACT_DISARM_TO_WATCH
    assert fsm_ok.phase == PHASE_LOCKED and not fsm_ok.entry_freeze


def test_5_conservation_and_monotonicity() -> None:
    w0 = 500 * E8
    for smode, crv in (("GROSS_50_HWM", False), ("NET_50_50", True)):
        led = CycleLedgerE8(w0, w0, 0, 0, 0, 0, carve_out=crv, settlement_mode=smode)
        led.apply_liquidation(-30 * E8)
        led.apply_realized_delta(50 * E8)
        s1 = led.settle_cycle_flush(10 * E8)
        assert s1["drift_e8"] == 0 and led.drift_e8() == 0
        led.apply_realized_delta(40 * E8)
        s2 = led.settle_cycle_flush(5 * E8)
        assert s2["drift_e8"] == 0 and led.drift_e8() == 0
        for val in (led.op_wallet_e8, led.vault_locked_e8, led.cum_realized_net_e8, led.liq_debt_e8):
            assert type(val) is int

    # Monotonicity in t & N_red for V2-Convex18 and V3@18h
    prev_by_n = [0] * 16
    for q in range(72, 289):  # 18h..72h in 15m steps
        el = q * 15 * NS_PER_MIN
        prev_n = 0
        for nr in range(0, 16):
            th = theta_v2_convex_bps(el, nr, 18 * NS_PER_HOUR, valve_40=True, valve_time_ns=54 * NS_PER_HOUR)
            assert th is not None and th >= prev_n and th >= prev_by_n[nr]
            prev_n = th
            prev_by_n[nr] = th

    prev_v3 = 0
    for nr in range(0, 16):
        th_v3 = v3_theta_at_constant_nred(18, 30, nr)
        assert th_v3 is not None and th_v3 >= prev_v3
        prev_v3 = th_v3


def test_6_synthetic_determinism_and_maker_monotonicity() -> None:
    dummy_tl = {
        "tier": "Micro64",
        "w0_e8": 64 * E8,
        "t0_ns": 1_796_971_296_038_968_486,
        "emp_red_fill_bps": 8_000,
        "pulses": [
            {
                "pulse_seq": 1083,
                "ts_ns": 1_796_971_296_038_968_486 + 18 * NS_PER_HOUR + 3 * NS_PER_MIN,
                "elapsed_ns": 18 * NS_PER_HOUR + 3 * NS_PER_MIN,
                "wallet_e8": 68 * E8,
                "w_op_e8": 64 * E8,
                "vault_locked_e8": 0,
                "g_e8": 4 * E8,
                "g_carve_e8": 4 * E8,
                "liq_cum_e8": 0,
                "l_red_e8": 50_000_000,
                "n_red": 4,
                "cycles_completed": 0,
            }
        ],
    }
    det = build_deterministic_scenarios(25_000_000, 64 * E8, 19)["S1_STEADY_REVERT"]
    outs = []
    for mkr in (0, 5_000, 10_000):
        sp = StrategySpec(f"V3_{mkr}", "V3", 18, maker_fill_bps=mkr)
        o1 = simulate_to_72h(dummy_tl, sp, True, "DET", det_steps=det)
        o2 = simulate_to_72h(dummy_tl, sp, True, "DET", det_steps=det)
        assert o1 == o2 and o1["drift_e8"] == 0
        for v in o1.values():
            assert type(v) is int
        outs.append(o1)
    assert outs[0]["maker_rebate_e8"] <= outs[1]["maker_rebate_e8"] <= outs[2]["maker_rebate_e8"]
    assert outs[0]["e_total_mtm_e8"] <= outs[1]["e_total_mtm_e8"] <= outs[2]["e_total_mtm_e8"]


def run_self_tests() -> int:
    suites = [
        ("1. Analytical Closed-Form Curves (V1/V2/V3/Cvx @18h/24h/12h)", test_1_analytical_curves_and_rust_parity),
        ("2. Rust-Parity CycleFlushV3Fsm Transitions & Timers", test_2_v3_fsm_rust_parity),
        ("3. Adversarial V3 Guard 1 (ARMED Liq Re-anchor & N_red==0)", test_3_adversarial_v3_guard1_reanchor_and_nred0),
        ("4. Adversarial V3 Guard 2 (Early Gate Blocked if liq_debt > 0)", test_4_adversarial_v3_guard2_early_gate_debt_lock),
        ("5. Exact E8 Accounting Conservation & Strict Monotonicity", test_5_conservation_and_monotonicity),
        ("6. Synthetic Engine Determinism (seed=42) & Maker Monotonicity", test_6_synthetic_determinism_and_maker_monotonicity),
    ]
    for name, fn in suites:
        fn()
        print(f"[PASS] {name}")
    print("ALL 6 SELF-TEST SUITES PASSED (drift_e8 == 0)")
    return 0


def run_lab(snap_dir: pathlib.Path) -> int:
    data = load_snapshot(snap_dir)
    print("=" * 124)
    print("VORTEX-ALFA-4 — OFFLINE 18H FLOOR COMPARATIVE LAB (V1/V2/V3/V2-Convex18 vs 24h & 12h CONTROLS)")
    print("=" * 124)
    print(f"CLI snapshot_dir : {snap_dir.as_posix()} | vault_dir={data['vault_dir'].as_posix()}")
    print_math_verification_table()
    timelines, _ = run_part_a(data)
    run_part_b(data, timelines)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Offline deterministic 18h comparative lab (pure stdlib, exact E8)."
    )
    parser.add_argument(
        "--snapshot-dir",
        type=pathlib.Path,
        default=pathlib.Path("data_local/audit_v4_18h"),
        help="Path to downloaded snapshot directory (default: data_local/audit_v4_18h)",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run exhaustive red-team exact-E8 self-tests and exit",
    )
    args = parser.parse_args()
    if args.self_test:
        return run_self_tests()
    return run_lab(args.snapshot_dir)


if __name__ == "__main__":
    raise SystemExit(main())
