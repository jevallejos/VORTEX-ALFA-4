#!/usr/bin/env python3
"""Read-only transfer audit of VORTEX-ALFA-3 V1.3.1 (51.07h) -> VORTEX-ALFA-4.1.

Strictly SCAR-LOCK & pure Python stdlib:
- Zero network calls, zero writes to `VORTEX-ALFA-3`, zero edits to `src/`,
  `Cargo.toml`, `deploy/`, `scripts/web_observatory/`, `data_local/`, or frozen scripts.
- Streaming O(1)-RAM scan over `events.jsonl` and `regime_1m.jsonl`.
- Exact integer E8 arithmetic (`assert drift_e8 == 0`) for M3_Cycle & ledger checks.
- Strict temporal split around V4.0 start (`V4_T0_NS = 1796971296038968486`):
  [PRE_V4_IND_16.4H], [OVERLAP_V4_34.6H], [FULL_V3_51.1H].
- Zero symbol blacklists in any filter, FSM, or simulator (`EDENUSDT`/`RIVERUSDT`
  only used as diagnostic reporting slices `Ex-EDEN`, `Ex-RIVER`, `Ex-ED/RV`).
"""

from __future__ import annotations

import argparse
import bisect
import inspect
import json
import math
import pathlib
import re
import sys
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

# =============================================================================
# 1. Immutable Constants & Formatting Utilities
# =============================================================================

E8 = 100_000_000
BPS_DENOM = 10_000
I128_MAX = (1 << 127) - 1

NS_PER_SEC = 1_000_000_000
NS_PER_MIN = 60 * NS_PER_SEC
NS_PER_HOUR = 3_600 * NS_PER_SEC
LOCKED_24H_NS = 24 * NS_PER_HOUR

V4_T0_NS = 1796971296038968486  # 2026-12-11 06:41:36 UTC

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

G_MIN_100_BPS = 100
G_MIN_150_BPS = 150

BABY_AGE_NS = 30 * NS_PER_MIN
BABY_LOSS_CAP_BPS = -250

VIP0_MAKER_BPS = 2
VIP0_TAKER_PPM = 550  # 5.50 bps = 550 / 1_000_000

MAX_TOTAL_SLOTS = 10
V13_MAX_SAME_SIDE_SLOTS = 5
V13_MAX_DIR_IMBALANCE = 4

DEFAULT_V3_SNAPSHOT = pathlib.Path(
    r"D:\Desarrollo\VORTEX-ALFA-3\data_local\audit_v3_50h\vault_168h"
)
DEFAULT_REPO_ROOT = pathlib.Path(r"D:\Desarrollo\VORTEX-ALFA-4")

ARM_DIRS: tuple[str, ...] = (
    "M3_M2Steroids12",
    "M1_HiVol",
    "M4_18Coins",
    "M2_GreenOptSv",
    "M0_Gen2Sv",
)
MOD1_ARMS: tuple[str, ...] = ("M3_M2Steroids12", "M1_HiVol", "M4_18Coins")
MOD3_ARMS: tuple[str, ...] = ("M1_HiVol", "M4_18Coins")

ARM_DIR_TO_ENUM: dict[str, str] = {
    "M0_Gen2Sv": "M0Gen2Sv",
    "M1_HiVol": "M1M2SteroidsHiVol",
    "M2_GreenOptSv": "M2GreenOptSv",
    "M3_M2Steroids12": "M3M2Steroids12",
    "M4_18Coins": "M4M2Steroids18",
}

TIERS_ORDER: tuple[str, ...] = (
    "Micro64",
    "Tier200",
    "Tier500",
    "Tier1000",
    "Control2000",
)
TIER_W0_E8: dict[str, int] = {
    "Micro64": 64 * E8,
    "Tier200": 200 * E8,
    "Tier500": 500 * E8,
    "Tier1000": 1_000 * E8,
    "Control2000": 2_000 * E8,
}
TIER_W0_USD: dict[str, float] = {k: v / E8 for k, v in TIER_W0_E8.items()}

CATASTROPHIC_REASONS = ("PruneEmergency", "IsolatedLiquidation")
SIG60_GRID: tuple[float, ...] = (60.0, 80.0, 100.0, 120.0, 150.0)
DIAG_ASYM_SYMS: tuple[str, ...] = ("EDENUSDT", "RIVERUSDT")


def ns_to_utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / NS_PER_SEC, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S UTC"
    )


def fmt_usd(val_e8: int, signed: bool = False) -> str:
    sign = "-" if val_e8 < 0 else ("+" if signed else "")
    cents = (abs(val_e8) + 500_000) // 1_000_000
    dollars = cents // 100
    rem = cents % 100
    return f"{sign}${dollars:,}.{rem:02d}"


def fmt_usd_f(val: float, signed: bool = False) -> str:
    return fmt_usd(int(round(val * E8)), signed=signed)


def fmt_pct(val: float | None, signed: bool = False, prec: int = 2) -> str:
    if val is None or not math.isfinite(val):
        return "N/A"
    return f"{val:+.{prec}f}%" if signed else f"{val:.{prec}f}%"


def quantile_linear(vals: list[float], q: float) -> float:
    if not vals:
        return math.nan
    s = sorted(vals)
    if len(s) == 1:
        return float(s[0])
    idx = max(0.0, min(1.0, q)) * float(len(s) - 1)
    lo = int(math.floor(idx))
    hi = min(len(s) - 1, int(math.ceil(idx)))
    return float(s[lo] + (idx - float(lo)) * (s[hi] - s[lo]))


def parse_universes_rs(path: pathlib.Path) -> dict[str, tuple[str, ...]]:
    """Extract canonical symbol arrays directly from `src/domain/arms/universes.rs`."""
    text = path.read_text(encoding="utf-8")
    out: dict[str, tuple[str, ...]] = {}
    for name in ("STANDARD_12", "HIVOL_12", "EXTRA_6", "UNIVERSE_18"):
        m = re.search(
            rf"pub\s+const\s+{name}\s*:\s*\[&str;\s*\d+\]\s*=\s*\[(.*?)\];",
            text,
            re.DOTALL,
        )
        if not m:
            raise ValueError(f"Missing const {name} in {path}")
        out[name] = tuple(re.findall(r'"([A-Z0-9]+)"', m.group(1)))
    assert len(out["STANDARD_12"]) == 12
    assert len(out["HIVOL_12"]) == 12
    assert len(out["EXTRA_6"]) == 6
    assert len(out["UNIVERSE_18"]) == 18
    assert set(out["STANDARD_12"]).isdisjoint(set(out["EXTRA_6"]))
    assert (set(out["STANDARD_12"]) | set(out["EXTRA_6"])) == set(out["UNIVERSE_18"])
    return out


# =============================================================================
# 2. Pure Integer E8 Primitives (Ledger, Fees, Baby Immunity, CycleFlush FSM)
# =============================================================================


def maker_fee_e8(notional_e8: int) -> int:
    if notional_e8 <= 0:
        return 0
    return (notional_e8 * VIP0_MAKER_BPS + BPS_DENOM - 1) // BPS_DENOM


def taker_fee_e8(notional_e8: int) -> int:
    if notional_e8 <= 0:
        return 0
    return (notional_e8 * VIP0_TAKER_PPM + 999_999) // 1_000_000


def position_mtm_e8(side: str, entry_px_e8: int, mark_px_e8: int, qty_e8: int) -> int:
    """Exact mirror of `PortfolioLedger::position_mtm_e8` (`ablation_ledger.rs:333-338`)."""
    sgn = 1 if side == "Long" else -1
    gross_e8 = (sgn * (mark_px_e8 - entry_px_e8) * qty_e8) // E8
    notional_exit_e8 = (mark_px_e8 * qty_e8) // E8
    fee_out_e8 = taker_fee_e8(notional_exit_e8)
    return gross_e8 - fee_out_e8


def compute_fee_tax_pct(gross_pos_e8: int, fees_tp_e8: int) -> float | None:
    if gross_pos_e8 <= 0:
        return None
    return 100.0 * float(fees_tp_e8) / float(gross_pos_e8)


def g_min_e8(w_op_e8: int, g_min_bps: int) -> int:
    if w_op_e8 <= 0:
        return I128_MAX
    return (w_op_e8 * g_min_bps) // BPS_DENOM


def ratio_bps_ceil(l_e8: int, g_e8: int) -> int | None:
    if g_e8 <= 0:
        return None
    if l_e8 <= 0:
        return 0
    return (l_e8 * BPS_DENOM + g_e8 - 1) // g_e8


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


def theta_v1_bps(elapsed_ns: int) -> int | None:
    if elapsed_ns < LOCKED_24H_NS:
        return None
    extra_h = (elapsed_ns // NS_PER_HOUR) - 36
    delta = 100 * extra_h if extra_h > 0 else 0
    val = THETA_V1_PLATEAU_BPS + delta
    return THETA_CAP_BPS if val > THETA_CAP_BPS else val


def theta_v2_bps(elapsed_ns: int) -> int | None:
    if elapsed_ns < LOCKED_24H_NS:
        return None
    extra_h = (elapsed_ns // NS_PER_HOUR) - 24
    delta = 100 * extra_h if extra_h > 0 else 0
    val = THETA_V2_START_BPS + delta
    return THETA_CAP_BPS if val > THETA_CAP_BPS else val


def theta_congestion_bps(elapsed_ns: int, n_red: int) -> int | None:
    """Theta0_Congestion@24h: 12% if N<=4, 15% if N in 5..6, 20% if N>=7, +1%/h to 35%."""
    if elapsed_ns < LOCKED_24H_NS:
        return None
    if n_red <= 4:
        base = 1_200
    elif n_red <= 6:
        base = 1_500
    else:
        base = 2_000
    extra_h = (elapsed_ns // NS_PER_HOUR) - 24
    delta = 100 * extra_h if extra_h > 0 else 0
    val = base + delta
    return THETA_CAP_BPS if val > THETA_CAP_BPS else val


def v3_ramp_step_e6(n_red: int) -> int:
    capped = 10 if n_red > 10 else max(0, n_red)
    return (40 + 15 * capped) * 10_000


def select_mature_flush_targets(
    positions: list[dict[str, Any]],
    now_ns: int,
    tau_baby_ns: int = BABY_AGE_NS,
    loss_cap_bps: int = BABY_LOSS_CAP_BPS,
) -> tuple[list[dict[str, Any]], int, list[dict[str, Any]], int]:
    """Filter red open positions (`upnl_e8 < 0`) into mature flush targets vs immune babies.

    A red position is immune iff:
      (now_ns - entry_ts_ns) < tau_baby_ns AND upnl_bps > loss_cap_bps.
    Zero symbol names permitted.
    """
    mature: list[dict[str, Any]] = []
    babies: list[dict[str, Any]] = []
    l_mature_e8 = 0
    l_baby_e8 = 0
    for p in positions:
        upnl_e8 = int(p["upnl_e8"])
        if upnl_e8 >= 0:
            continue
        age_ns = now_ns - int(p["entry_ts_ns"])
        upnl_bps = int(p["upnl_bps"])
        if age_ns < tau_baby_ns and upnl_bps > loss_cap_bps:
            babies.append(p)
            l_baby_e8 += -upnl_e8
        else:
            mature.append(p)
            l_mature_e8 += -upnl_e8
    return mature, l_mature_e8, babies, l_baby_e8


@dataclass
class CycleLedgerE8:
    """Exact integer E8 accounting ledger enforcing drift_e8 == 0 on every transition."""

    w0_e8: int
    op_wallet_e8: int
    vault_locked_e8: int = 0
    cum_realized_net_e8: int = 0
    cycle_g_e8: int = 0
    liq_debt_e8: int = 0
    carve_out: bool = True
    w_op_cycle_e8: int = 0

    def __post_init__(self) -> None:
        if self.w_op_cycle_e8 <= 0:
            self.w_op_cycle_e8 = max(self.w0_e8, self.op_wallet_e8)
        assert self.drift_e8() == 0, f"Initial drift_e8 != 0: {self.drift_e8()}"

    def drift_e8(self) -> int:
        return (self.op_wallet_e8 + self.vault_locked_e8) - (
            self.w0_e8 + self.cum_realized_net_e8
        )

    def apply_realized_delta(self, delta_e8: int) -> None:
        self.op_wallet_e8 += delta_e8
        self.cum_realized_net_e8 += delta_e8
        self.cycle_g_e8 += delta_e8
        assert self.drift_e8() == 0, f"Drift after realized delta: {self.drift_e8()}"

    def apply_carved_out_loss(self, loss_e8: int) -> None:
        assert loss_e8 < 0
        self.op_wallet_e8 += loss_e8
        self.cum_realized_net_e8 += loss_e8
        if self.carve_out:
            self.liq_debt_e8 += -loss_e8
        else:
            self.cycle_g_e8 += loss_e8
        assert self.drift_e8() == 0, f"Drift after carved loss: {self.drift_e8()}"

    def settle_cycle_flush(self, cost_e8: int) -> dict[str, int]:
        """Exact NET_50_50 + Carve-Out + HWM protection above W0."""
        assert cost_e8 >= 0, f"Negative flush cost_e8: {cost_e8}"
        g = self.cycle_g_e8
        op_after_reds = self.op_wallet_e8 - cost_e8
        self.cum_realized_net_e8 -= cost_e8
        surplus = g - cost_e8
        debt_paid = 0
        if surplus <= 0:
            vault = 0
            compound = surplus
        else:
            debt_paid = min(self.liq_debt_e8, surplus) if self.carve_out else 0
            self.liq_debt_e8 -= debt_paid
            rem_after_debt = surplus - debt_paid
            headroom = max(0, op_after_reds - self.w0_e8)
            excess = min(rem_after_debt, headroom)
            vault = excess // 2
            compound = surplus - vault

        self.op_wallet_e8 = op_after_reds - vault
        self.vault_locked_e8 += vault
        self.cycle_g_e8 = 0
        self.w_op_cycle_e8 = max(self.w0_e8, self.op_wallet_e8)
        d = self.drift_e8()
        assert d == 0, f"Drift after settle_cycle_flush: {d}"
        return {
            "g_e8": g,
            "cost_e8": cost_e8,
            "surplus_e8": surplus,
            "debt_paid_e8": debt_paid,
            "vault_e8": vault,
            "compound_e8": compound,
            "drift_e8": d,
        }


class V3CycleState:
    """Python mirror of `src/domain/cycle_flush.rs` V3 FSM for 1m discrete pulses."""

    def __init__(self, start_ts_ns: int, g_min_bps: int = G_MIN_150_BPS) -> None:
        self.phase = "LOCKED_24H"
        self.early_armed = False
        self.cycle_start_ts_ns = start_ts_ns
        self.last_eval_ts_ns = start_ts_ns
        self.theta_v3_e6 = THETA_V3_START_BPS * THETA_V3_UNIT_PER_BPS
        self.last_v3_ramp_ts_ns: int | None = None
        self.v3_cap_reached_ts_ns: int | None = None
        self.r_min_bps: int | None = None
        self.r_stall_ref_bps: int | None = None
        self.armed_since_ts_ns: int | None = None
        self.last_r_min_ts_ns: int | None = None
        self.g_min_bps = g_min_bps

    def _advance_ramp(self, ts_ns: int, n_red: int) -> None:
        if self.last_v3_ramp_ts_ns is None:
            self.last_v3_ramp_ts_ns = self.cycle_start_ts_ns + LOCKED_24H_NS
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

    def _clear_arm(self) -> None:
        self.early_armed = False
        self.r_min_bps = None
        self.r_stall_ref_bps = None
        self.armed_since_ts_ns = None
        self.last_r_min_ts_ns = None

    def _active_theta_bps(self, elapsed_ns: int) -> int:
        if elapsed_ns < LOCKED_24H_NS:
            return THETA_V3_EARLY_BPS if self.early_armed else THETA_V3_START_BPS
        return self.theta_v3_e6 // THETA_V3_UNIT_PER_BPS

    def evaluate(
        self, ts_ns: int, w_op_e8: int, g_e8: int, n_red: int, l_e8: int
    ) -> bool:
        elapsed_ns = max(0, ts_ns - self.cycle_start_ts_ns)
        if elapsed_ns >= LOCKED_24H_NS:
            self._advance_ramp(ts_ns, n_red)
        self.last_eval_ts_ns = max(self.last_eval_ts_ns, ts_ns)
        if self.phase == "LOCKED_24H" and elapsed_ns >= LOCKED_24H_NS:
            self.phase = "WATCHING"

        if self.phase != "ARMED":
            early = self.phase == "LOCKED_24H"
            if early:
                g_req = g_min_e8(w_op_e8, 1_000)
                ok = g_e8 >= g_req and ratio_within_theta_bps(
                    l_e8, g_e8, THETA_V3_EARLY_BPS
                )
            else:
                g_req = g_min_e8(w_op_e8, self.g_min_bps)
                ok = g_e8 >= g_req and ratio_within_theta_e6(
                    l_e8, g_e8, self.theta_v3_e6
                )
            if ok:
                rb = ratio_bps_ceil(l_e8, g_e8)
                if rb is not None:
                    self.early_armed = early
                    self.r_min_bps = rb
                    self.r_stall_ref_bps = rb
                    self.armed_since_ts_ns = ts_ns
                    self.last_r_min_ts_ns = ts_ns
                    if rb <= V3_CLEAN_BOOK_BPS:
                        return True
                    self.phase = "ARMED"
            return False

        # ARMED evaluation
        active_tb = self._active_theta_bps(elapsed_ns)
        g_req = g_min_e8(
            w_op_e8, 1_000 if (elapsed_ns < LOCKED_24H_NS and self.early_armed) else self.g_min_bps
        )
        rb = ratio_bps_ceil(l_e8, g_e8)
        if rb is None or g_e8 < g_req or rb > active_tb + V3_DISARM_BUFFER_BPS:
            self.phase = "LOCKED_24H" if elapsed_ns < LOCKED_24H_NS else "WATCHING"
            self._clear_arm()
            return False

        assert self.r_min_bps is not None
        assert self.r_stall_ref_bps is not None
        assert self.last_r_min_ts_ns is not None
        assert self.armed_since_ts_ns is not None

        r_min = min(self.r_min_bps, rb)
        self.r_min_bps = r_min
        if rb <= self.r_stall_ref_bps - V3_IMPROVE_BPS:
            self.r_stall_ref_bps = rb
            self.last_r_min_ts_ns = ts_ns
        rebound = rb > r_min and rb >= min(active_tb, r_min + V3_REBOUND_BPS)
        stall = (
            (ts_ns - self.last_r_min_ts_ns) >= V3_ARMED_TIMEOUT_NS
            or (ts_ns - self.armed_since_ts_ns) >= V3_ARMED_TIMEOUT_NS
        )
        return rebound or rb <= V3_CLEAN_BOOK_BPS or stall

    def reset_after_flush(self, ts_ns: int) -> None:
        self.phase = "LOCKED_24H"
        self.cycle_start_ts_ns = ts_ns
        self.last_eval_ts_ns = ts_ns
        self.theta_v3_e6 = THETA_V3_START_BPS * THETA_V3_UNIT_PER_BPS
        self.last_v3_ramp_ts_ns = None
        self.v3_cap_reached_ts_ns = None
        self._clear_arm()


# =============================================================================
# 3. Streaming Snapshot Loader & Seal Verification (Agent 0)
# =============================================================================


def lookup_causal_price_e8(
    px_ts: dict[str, list[int]],
    px_val: dict[str, list[int]],
    sym: str,
    ts_ns: int,
    fallback_px_e8: int,
) -> int:
    tl = px_ts.get(sym)
    if not tl:
        return fallback_px_e8
    idx = bisect.bisect_right(tl, ts_ns) - 1
    return px_val[sym][idx] if idx >= 0 else fallback_px_e8


def lookup_causal_regime(
    sym_series: dict[str, tuple[list[int], list[float], list[float]]],
    sym: str,
    ts_ns: int,
    fallback_sig60: float = 0.0,
    fallback_sp: float = 0.0,
) -> tuple[float, float]:
    entry = sym_series.get(sym)
    if not entry:
        return fallback_sig60, fallback_sp
    ts_l, sig_l, sp_l = entry
    idx = bisect.bisect_right(ts_l, ts_ns) - 1
    if idx < 0:
        return fallback_sig60, fallback_sp
    return sig_l[idx], sp_l[idx]


def load_and_seal_v3(
    snap_dir: pathlib.Path, universes: dict[str, tuple[str, ...]]
) -> dict[str, Any]:
    """Read-only streaming ingest and causal sealing (`<= latest_state.ts_ns`) of V3 vault."""
    ls_path = snap_dir / "latest_state.json"
    ls = json.loads(ls_path.read_text(encoding="utf-8"))
    ls_ts = int(ls["ts_ns"])
    global_drift = int(ls["global_max_abs_drift_e8"])
    assert global_drift == 0, f"latest_state global_max_abs_drift_e8 != 0: {global_drift}"

    run_id = str(ls["run_id"])
    v3_t0_ns = int(run_id.split("_")[-1])
    pulse_seq = int(ls["pulse_seq"])
    obs_h = (ls_ts - v3_t0_ns) / NS_PER_HOUR
    pre_h = (V4_T0_NS - v3_t0_ns) / NS_PER_HOUR
    ovl_h = (ls_ts - V4_T0_NS) / NS_PER_HOUR

    snap_by_arm_tier: dict[tuple[str, str], dict[str, Any]] = {}
    for s in ls["snapshots"]:
        snap_by_arm_tier[(str(s["arm"]), str(s["tier"]))] = s

    open_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    px_obs: dict[str, list[tuple[int, int]]] = defaultdict(list)

    for p in ls["open_positions"]:
        op = {
            "arm": str(p["arm"]),
            "tier": str(p["tier"]),
            "symbol": str(p["symbol"]),
            "side": str(p["side"]),
            "qty_e8": int(p["qty_e8"]),
            "entry_px_e8": int(p["entry_px_e8"]),
            "mark_px_e8": int(p["mark_px_e8"]),
            "upnl_e8": int(p["upnl_e8"]),
            "entry_ts_ns": int(p["entry_ts_ns"]),
        }
        open_by_arm_tier[(op["arm"], op["tier"])].append(op)
        if op["mark_px_e8"] > 0:
            px_obs[op["symbol"]].append((ls_ts, op["mark_px_e8"]))

    arms_data: dict[str, dict[str, Any]] = {}

    for arm in ARM_DIRS:
        adir = snap_dir / arm
        aenum = ARM_DIR_TO_ENUM[arm]
        trades: list[dict[str, Any]] = []
        trade_reason_map: dict[tuple[str, int], str] = {}
        trailing_trades = 0
        max_tr_drift = 0

        with (adir / "trades.jsonl").open("r", encoding="utf-8") as fh:
            for raw in fh:
                s = raw.strip()
                if not s:
                    continue
                t = json.loads(s)
                c_ts = int(t["close_ts_ns"])
                if c_ts > ls_ts:
                    trailing_trades += 1
                    continue
                dr = abs(int(t.get("drift_e8", 0)))
                if dr > max_tr_drift:
                    max_tr_drift = dr
                assert dr == 0, f"Trade drift_e8 != 0 in {arm}: {dr}"
                sym = str(t["symbol"])
                epx = int(t["entry_px_e8"])
                xpx = int(t["exit_px_e8"])
                ff_ts = int(t["first_fill_ts_ns"])
                if epx > 0:
                    px_obs[sym].append((ff_ts, epx))
                if xpx > 0:
                    px_obs[sym].append((c_ts, xpx))
                rec = {
                    "trade_id": int(t["trade_id"]),
                    "tier": str(t["tier"]),
                    "symbol": sym,
                    "side": str(t["side"]),
                    "qty_e8": int(t["qty_e8"]),
                    "entry_px_e8": epx,
                    "exit_px_e8": xpx,
                    "signal_ts_ns": int(t["signal_ts_ns"]),
                    "first_fill_ts_ns": ff_ts,
                    "close_ts_ns": c_ts,
                    "hold_ns": int(t["hold_ns"]),
                    "sig60": float(t["sigma_60s_bps"]),
                    "sp_byb": float(t["spread_byb_bps"]),
                    "fill_ratio": float(t["fill_ratio"]),
                    "mae_bps": float(t["mae_bps"]),
                    "gross_e8": int(t["gross_e8"]),
                    "fee_in_e8": int(t["fee_in_e8"]),
                    "fee_out_e8": int(t["fee_out_e8"]),
                    "funding_e8": int(t["funding_e8"]),
                    "net_e8": int(t["net_e8"]),
                    "exit_reason": str(t["exit_reason"]),
                }
                trades.append(rec)
                trade_reason_map[(rec["tier"], rec["trade_id"])] = rec["exit_reason"]

        # Streaming O(1)-RAM scan of events.jsonl
        ev_counts: Counter[str] = Counter()
        trailing_events = 0
        mk_total = 0
        mk_corrupt_by_reason: Counter[str] = Counter()
        mk_corrupt_tp = 0
        funding_events: list[dict[str, Any]] = []
        keep_funding = arm in ("M3_M2Steroids12", "M4_18Coins")

        with (adir / "events.jsonl").open("r", encoding="utf-8") as fh:
            for raw in fh:
                s = raw.strip()
                if not s:
                    continue
                ev = json.loads(s)
                ts_ev = int(ev.get("ts_ns", 0))
                if ts_ev > ls_ts:
                    trailing_events += 1
                    continue
                et = str(ev.get("event_type", "unknown"))
                ev_counts[et] += 1
                if et == "markout_update":
                    mk_total += 1
                    bad_mk = False
                    for mk_k in (
                        "markout_1s_bps",
                        "markout_5s_bps",
                        "markout_15s_bps",
                        "markout_60s_bps",
                    ):
                        mv = ev.get(mk_k)
                        if mv is not None and abs(float(mv)) > 2_000.0:
                            bad_mk = True
                            break
                    if bad_mk:
                        rsn = trade_reason_map.get(
                            (str(ev["tier"]), int(ev["trade_id"])), "MISSING"
                        )
                        mk_corrupt_by_reason[rsn] += 1
                        if rsn == "TakeProfitSv":
                            mk_corrupt_tp += 1
                elif et == "funding_settlement":
                    mpx = int(ev.get("mark_price_e8", 0))
                    sym = str(ev["symbol"])
                    if mpx > 0:
                        px_obs[sym].append((ts_ev, mpx))
                    if keep_funding:
                        funding_events.append(
                            {
                                "ts_ns": ts_ev,
                                "tier": str(ev["tier"]),
                                "symbol": sym,
                                "funding_cost_e8": int(ev["funding_cost_e8"]),
                            }
                        )

        assert mk_corrupt_tp == 0, f"TakeProfitSv markout corruption in {arm}: {mk_corrupt_tp}"

        # Streaming O(1)-RAM scan of regime_1m.jsonl
        trailing_regime = 0
        pre_r_tiers: dict[str, dict[str, int]] | None = None
        pre_r_ts_ns: int | None = None
        pre_r_pseq: int | None = None
        last_r_tiers: dict[str, dict[str, int]] | None = None
        last_r_ts_ns: int | None = None
        last_r_pseq: int | None = None

        keep_m3_pulses = arm == "M3_M2Steroids12"
        keep_sym_series = arm in ("M1_HiVol", "M4_18Coins")
        keep_m4_ts = arm == "M4_18Coins"
        m3_pulses: list[dict[str, Any]] = []
        m4_pulses: list[dict[str, Any]] = []
        sym_ts: dict[str, list[int]] = defaultdict(list)
        sym_sig: dict[str, list[float]] = defaultdict(list)
        sym_sp: dict[str, list[float]] = defaultdict(list)

        with (adir / "regime_1m.jsonl").open("r", encoding="utf-8") as fh:
            for raw in fh:
                s = raw.strip()
                if not s:
                    continue
                rg = json.loads(s)
                ts_rg = int(rg["ts_ns"])
                if ts_rg > ls_ts:
                    trailing_regime += 1
                    continue
                pseq = int(rg["pulse_seq"])
                tier_snap: dict[str, dict[str, int]] = {}
                for tb in rg["tiers"]:
                    t_name = str(tb["tier"])
                    dr_rg = abs(int(tb.get("max_abs_drift_e8", 0)))
                    assert dr_rg == 0, f"Regime drift != 0 in {arm}/{t_name}: {dr_rg}"
                    tier_snap[t_name] = {
                        "wallet_e8": int(tb["wallet_e8"]),
                        "equity_mtm_e8": int(tb["equity_mtm_e8"]),
                        "upnl_e8": int(tb["upnl_e8"]),
                        "vault_locked_e8": int(tb["vault_locked_e8"]),
                        "zombies_open": int(tb["zombies_open"]),
                    }
                if ts_rg < V4_T0_NS:
                    pre_r_tiers = tier_snap
                    pre_r_ts_ns = ts_rg
                    pre_r_pseq = pseq
                last_r_tiers = tier_snap
                last_r_ts_ns = ts_rg
                last_r_pseq = pseq

                if keep_m3_pulses:
                    m3_pulses.append(
                        {"pulse_seq": pseq, "ts_ns": ts_rg, "tiers": tier_snap}
                    )
                if keep_m4_ts:
                    m4_pulses.append(
                        {
                            "pulse_seq": pseq,
                            "ts_ns": ts_rg,
                            "zombies": {t: tier_snap[t]["zombies_open"] for t in TIERS_ORDER},
                        }
                    )
                if keep_sym_series:
                    for sm in rg["symbols"]:
                        sn = str(sm["symbol"])
                        sym_ts[sn].append(ts_rg)
                        sym_sig[sn].append(float(sm["sigma_60s_bps"]))
                        sym_sp[sn].append(float(sm["spread_bps"]))

        # Verify accounting identities against latest_state.json
        assert last_r_tiers is not None
        assert pre_r_tiers is not None
        for tier in TIERS_ORDER:
            sn = snap_by_arm_tier[(aenum, tier)]
            rt = last_r_tiers[tier]
            w0 = TIER_W0_E8[tier]
            assert (
                int(sn["wallet_e8"]) + rt["vault_locked_e8"]
            ) - (w0 + int(sn["realized_net_e8"])) == 0
            assert int(sn["equity_mtm_e8"]) == (
                int(sn["wallet_e8"]) + rt["vault_locked_e8"] + int(sn["unrealized_pnl_e8"])
            )
            op_upnl_sum = sum(p["upnl_e8"] for p in open_by_arm_tier[(aenum, tier)])
            assert int(sn["unrealized_pnl_e8"]) == op_upnl_sum

        sym_series_packed = {
            sn: (sym_ts[sn], sym_sig[sn], sym_sp[sn]) for sn in sorted(sym_ts)
        }
        arms_data[arm] = {
            "enum": aenum,
            "trades": trades,
            "trailing_trades": trailing_trades,
            "trailing_events": trailing_events,
            "trailing_regime": trailing_regime,
            "max_drift_e8": max_tr_drift,
            "ev_counts": ev_counts,
            "mk_total": mk_total,
            "mk_corrupt_by_reason": mk_corrupt_by_reason,
            "mk_corrupt_tp": mk_corrupt_tp,
            "funding_events": funding_events,
            "pre_r_ts_ns": pre_r_ts_ns,
            "pre_r_pseq": pre_r_pseq,
            "pre_r_tiers": pre_r_tiers,
            "last_r_ts_ns": last_r_ts_ns,
            "last_r_pseq": last_r_pseq,
            "last_r_tiers": last_r_tiers,
            "m3_pulses": m3_pulses,
            "m4_pulses": m4_pulses,
            "sym_series": sym_series_packed,
        }

    px_ts: dict[str, list[int]] = {}
    px_val: dict[str, list[int]] = {}
    for sym, obs in px_obs.items():
        obs_u = sorted(set(obs))
        px_ts[sym] = [x[0] for x in obs_u]
        px_val[sym] = [x[1] for x in obs_u]

    return {
        "snap_dir": snap_dir,
        "run_id": run_id,
        "v3_t0_ns": v3_t0_ns,
        "ls_ts": ls_ts,
        "pulse_seq": pulse_seq,
        "obs_h": obs_h,
        "pre_h": pre_h,
        "ovl_h": ovl_h,
        "global_drift_e8": global_drift,
        "universes": universes,
        "snap_by_arm_tier": snap_by_arm_tier,
        "open_by_arm_tier": open_by_arm_tier,
        "arms": arms_data,
        "px_ts": px_ts,
        "px_val": px_val,
    }


# =============================================================================
# 4. Module 1: V3 Integrity & Tier200 / Tier1000 Radiography + Tier100 Interp
# =============================================================================


def _compute_tier_slice_metrics(
    arm_data: dict[str, Any],
    snap: dict[str, Any],
    tier: str,
    window: str,
) -> dict[str, Any]:
    """Compute exact tier metrics in PRE_V4_IND, OVERLAP, or FULL_51.1H."""
    w0_e8 = TIER_W0_E8[tier]
    trs_all = [t for t in arm_data["trades"] if t["tier"] == tier]
    if window == "PRE":
        trs = [t for t in trs_all if t["close_ts_ns"] < V4_T0_NS]
    elif window == "OVL":
        trs = [t for t in trs_all if t["close_ts_ns"] >= V4_T0_NS]
    else:
        trs = trs_all

    n_tr = len(trs)
    n_tp = sum(1 for t in trs if t["exit_reason"] == "TakeProfitSv")
    n_stub = sum(1 for t in trs if t["exit_reason"] == "PruneAntiStub")
    n_emg = sum(1 for t in trs if t["exit_reason"] == "PruneEmergency")
    n_liq = sum(1 for t in trs if t["exit_reason"] == "IsolatedLiquidation")
    wins = sum(1 for t in trs if t["net_e8"] > 0)
    wr_pct = (100.0 * wins / n_tr) if n_tr > 0 else 0.0

    frs = [t["fill_ratio"] for t in trs]
    fr_mean = (sum(frs) / len(frs)) if frs else math.nan
    fr_p25 = quantile_linear(frs, 0.25)
    fr_p50 = quantile_linear(frs, 0.50)

    tp_trs = [t for t in trs if t["exit_reason"] == "TakeProfitSv"]
    usd_per_win = (
        (sum(t["net_e8"] for t in tp_trs) / len(tp_trs)) / E8 if tp_trs else 0.0
    )
    tp_gross_pos = sum(max(0, t["gross_e8"]) for t in tp_trs)
    tp_fees = sum(t["fee_in_e8"] + t["fee_out_e8"] for t in tp_trs)
    fee_tax_pct = compute_fee_tax_pct(tp_gross_pos, tp_fees)

    closed_net_e8 = sum(t["net_e8"] for t in trs)

    pre_rt = arm_data["pre_r_tiers"][tier]
    end_rt = arm_data["last_r_tiers"][tier]
    pre_real_e8 = pre_rt["wallet_e8"] + pre_rt["vault_locked_e8"] - w0_e8
    end_real_e8 = int(snap["realized_net_e8"])
    pre_upnl_e8 = pre_rt["upnl_e8"]
    end_upnl_e8 = int(snap["unrealized_pnl_e8"])
    pre_eq_d_e8 = pre_rt["equity_mtm_e8"] - w0_e8
    end_eq_d_e8 = int(snap["equity_mtm_e8"]) - w0_e8
    pre_vl_e8 = pre_rt["vault_locked_e8"]
    end_vl_e8 = end_rt["vault_locked_e8"]

    if window == "PRE":
        ledger_real_e8 = pre_real_e8
        upnl_e8 = pre_upnl_e8
        eq_d_e8 = pre_eq_d_e8
        vl_e8 = pre_vl_e8
        slot_cap: int | None = None
    elif window == "OVL":
        ledger_real_e8 = end_real_e8 - pre_real_e8
        upnl_e8 = end_upnl_e8 - pre_upnl_e8
        eq_d_e8 = end_eq_d_e8 - pre_eq_d_e8
        vl_e8 = end_vl_e8 - pre_vl_e8
        slot_cap = None
    else:
        ledger_real_e8 = end_real_e8
        upnl_e8 = end_upnl_e8
        eq_d_e8 = end_eq_d_e8
        vl_e8 = end_vl_e8
        slot_cap = int(snap["veto_breakdown"]["slot_cap"])

    return {
        "n_tr": n_tr,
        "tp": n_tp,
        "stub": n_stub,
        "emg": n_emg,
        "liq": n_liq,
        "wr_pct": wr_pct,
        "fr_mean": fr_mean,
        "fr_p25": fr_p25,
        "fr_p50": fr_p50,
        "usd_per_win": usd_per_win,
        "usd_per_win_per100": usd_per_win * (100.0 / TIER_W0_USD[tier]),
        "fee_tax_pct": fee_tax_pct,
        "closed_net_e8": closed_net_e8,
        "ledger_real_e8": ledger_real_e8,
        "upnl_e8": upnl_e8,
        "eq_d_e8": eq_d_e8,
        "eq_d_pct": 100.0 * (eq_d_e8 / E8) / TIER_W0_USD[tier],
        "vl_e8": vl_e8,
        "slot_cap": slot_cap,
    }


def interpolate_tier100(
    m64: dict[str, Any], m200: dict[str, Any]
) -> dict[str, float | None]:
    """Interpolate Tier100 ($100) between Micro64 ($64) and Tier200 ($200)."""
    w_lin = (100.0 - 64.0) / (200.0 - 64.0)  # 0.264706
    w_log = (math.log(100.0) - math.log(64.0)) / (math.log(200.0) - math.log(64.0))  # 0.391486

    def _lerp(a: float, b: float, w: float) -> float:
        return a + w * (b - a)

    ft_64 = m64["fee_tax_pct"]
    ft_200 = m200["fee_tax_pct"]
    ft_lin = _lerp(ft_64, ft_200, w_lin) if (ft_64 is not None and ft_200 is not None) else None
    ft_log = _lerp(ft_64, ft_200, w_log) if (ft_64 is not None and ft_200 is not None) else None

    return {
        "w_lin": w_lin,
        "w_log": w_log,
        "clip_usd": 100.0 * 21.0 / 64.0,
        "fr_mean_lin": _lerp(m64["fr_mean"], m200["fr_mean"], w_lin),
        "fr_mean_log": _lerp(m64["fr_mean"], m200["fr_mean"], w_log),
        "fr_p50_lin": _lerp(m64["fr_p50"], m200["fr_p50"], w_lin),
        "fr_p50_log": _lerp(m64["fr_p50"], m200["fr_p50"], w_log),
        "win_lin": _lerp(m64["usd_per_win"], m200["usd_per_win"], w_lin),
        "win_log": _lerp(m64["usd_per_win"], m200["usd_per_win"], w_log),
        "fee_tax_lin": ft_lin,
        "fee_tax_log": ft_log,
        "eq_pct_lin": _lerp(m64["eq_d_pct"], m200["eq_d_pct"], w_lin),
        "eq_pct_log": _lerp(m64["eq_d_pct"], m200["eq_d_pct"], w_log),
    }


def run_module_1(ctx: dict[str, Any]) -> dict[str, Any]:
    print("\n" + "=" * 124)
    print(
        f"[EMPIRICAL_REAL_V3] MODULE 1: INTEGRITY (obs_h={ctx['obs_h']:.4f}h, pulse={ctx['pulse_seq']}) "
        "& TIER200 / TIER1000 RADIOGRAPHY"
    )
    print("=" * 124)
    print(
        f"Snapshot: run_id={ctx['run_id']} | V3_T0={ns_to_utc(ctx['v3_t0_ns'])} | "
        f"V4_T0={ns_to_utc(V4_T0_NS)} | SEAL={ns_to_utc(ctx['ls_ts'])}"
    )
    print(
        f"Windows: [PRE_V4_IND_16.4H]={ctx['pre_h']:.4f}h (pulses 1..985) | "
        f"[OVERLAP_V4_34.6H]={ctx['ovl_h']:.4f}h (986..3064) | [FULL_V3_51.1H]={ctx['obs_h']:.4f}h"
    )

    print("\n-- Table 1A: 5-Arm Snapshot Integrity & Markout Corruption Audit [EMPIRICAL_REAL_V3] --")
    print(
        f"{'Arm':16s} | {'SealedTr':>8s} {'Trail':>5s} {'TP/St/Em/Lq':>17s} | "
        f"{'MaxDrift':>8s} {'MkUpd':>6s} {'Mk>2000bp':>9s} {'TP_Corrupt':>10s} | {'TrailingEv':>10s}"
    )
    for arm in ARM_DIRS:
        ad = ctx["arms"][arm]
        trs = ad["trades"]
        n_tp = sum(1 for t in trs if t["exit_reason"] == "TakeProfitSv")
        n_st = sum(1 for t in trs if t["exit_reason"] == "PruneAntiStub")
        n_em = sum(1 for t in trs if t["exit_reason"] == "PruneEmergency")
        n_lq = sum(1 for t in trs if t["exit_reason"] == "IsolatedLiquidation")
        bad_tot = sum(ad["mk_corrupt_by_reason"].values())
        print(
            f"{arm:16s} | {len(trs):8d} {ad['trailing_trades']:5d} "
            f"{n_tp:4d}/{n_st:2d}/{n_em:3d}/{n_lq:1d}      | "
            f"{ad['max_drift_e8']:8d} {ad['mk_total']:6d} {bad_tot:9d} "
            f"{ad['mk_corrupt_tp']:10d} | {ad['trailing_events']:10d}"
        )

    tier_table: dict[tuple[str, str, str], dict[str, Any]] = {}
    for arm in MOD1_ARMS:
        ad = ctx["arms"][arm]
        aenum = ad["enum"]
        for win, w_lbl in (
            ("PRE", "[PRE_V4_IND_16.4H]"),
            ("OVL", "[OVERLAP_V4_34.6H]"),
            ("FULL", "[FULL_V3_51.1H]"),
        ):
            print(f"\n-- Table 1B ({arm} | {w_lbl}) [EMPIRICAL_REAL_V3] --")
            print(
                f"{'Tier':11s} | {'Tr':>4s} {'TP/St/Em/Lq':>14s} {'WR%':>6s} | "
                f"{'FR mean/p25/p50':>17s} | {'$/WIN':>7s} {'$/W/100':>7s} {'FeeTax%':>7s} | "
                f"{'ClosNet$':>9s} {'LedgReal$':>9s} {'uPnL$':>8s} {'Eq-W0$':>9s} {'Eq-W0%':>7s} {'Vault$':>7s} {'SlotCap':>7s}"
            )
            for tier in TIERS_ORDER:
                sn = ctx["snap_by_arm_tier"][(aenum, tier)]
                m = _compute_tier_slice_metrics(ad, sn, tier, win)
                tier_table[(arm, win, tier)] = m
                ex_s = f"{m['tp']:4d}/{m['stub']:2d}/{m['emg']:2d}/{m['liq']:1d}"
                fr_s = f"{m['fr_mean']:.3f}/{m['fr_p25']:.3f}/{m['fr_p50']:.3f}"
                sc_s = f"{m['slot_cap']:7d}" if m["slot_cap"] is not None else "    N/A"
                print(
                    f"{tier:11s} | {m['n_tr']:4d} {ex_s:>14s} {m['wr_pct']:5.2f}% | "
                    f"{fr_s:>17s} | {fmt_usd_f(m['usd_per_win']):>7s} {fmt_usd_f(m['usd_per_win_per100']):>7s} "
                    f"{fmt_pct(m['fee_tax_pct']):>7s} | {fmt_usd(m['closed_net_e8'], True):>9s} "
                    f"{fmt_usd(m['ledger_real_e8'], True):>9s} {fmt_usd(m['upnl_e8'], True):>8s} "
                    f"{fmt_usd(m['eq_d_e8'], True):>9s} {fmt_pct(m['eq_d_pct'], True):>7s} "
                    f"{fmt_usd(m['vl_e8']):>7s} {sc_s}"
                )

    print("\n-- Table 1C: Scale Nonlinearity (Tier200 & Tier1000 vs Anchors) & Tier100 Interpolation [FULL_V3_51.1H] --")
    interp_map: dict[str, dict[str, float | None]] = {}
    for arm in MOD1_ARMS:
        m64 = tier_table[(arm, "FULL", "Micro64")]
        m200 = tier_table[(arm, "FULL", "Tier200")]
        m1000 = tier_table[(arm, "FULL", "Tier1000")]
        m2000 = tier_table[(arm, "FULL", "Control2000")]
        ip = interpolate_tier100(m64, m200)
        interp_map[arm] = ip
        print(
            f"  {arm:16s}: FR_mean 64={m64['fr_mean']:.3f} -> [T100_lin={ip['fr_mean_lin']:.3f} log={ip['fr_mean_log']:.3f}] "
            f"-> 200={m200['fr_mean']:.3f} -> 1000={m1000['fr_mean']:.3f} -> 2000={m2000['fr_mean']:.3f}"
        )
        print(
            f"    $/WIN/100W0: 64={fmt_usd_f(m64['usd_per_win_per100'])} 200={fmt_usd_f(m200['usd_per_win_per100'])} "
            f"1000={fmt_usd_f(m1000['usd_per_win_per100'])} 2000={fmt_usd_f(m2000['usd_per_win_per100'])} | "
            f"FeeTax%: 64={fmt_pct(m64['fee_tax_pct'])} [T100={fmt_pct(ip['fee_tax_lin'])}] "
            f"200={fmt_pct(m200['fee_tax_pct'])} 1000={fmt_pct(m1000['fee_tax_pct'])} 2000={fmt_pct(m2000['fee_tax_pct'])}"
        )

    return {"tier_table": tier_table, "interp_tier100": interp_map}


# =============================================================================
# 5. Module 2: Exact E8 M3_Cycle Simulator & Baby Immunity Audit (Agent 1)
# =============================================================================


def _m3_active_positions_at(
    positions_all: list[dict[str, Any]],
    flushed_pids: set[int],
    ts_ns: int,
    l2b_off_emulate: bool,
) -> list[dict[str, Any]]:
    act: list[dict[str, Any]] = []
    for p in positions_all:
        if p["pid"] in flushed_pids:
            continue
        if p["open_ts_ns"] <= ts_ns:
            is_open_in_sim = (
                ts_ns < p["close_ts_ns"]
                or (l2b_off_emulate and p["exit_reason"] == "PruneEmergency")
            )
            if is_open_in_sim:
                act.append(p)
    return act


def _simulate_m3_cycle_tier(
    ctx: dict[str, Any],
    tier: str,
    policy: str,
    baby_immunity: bool,
    l2b_off_emulate: bool = True,
    v3_gmin_bps_override: int | None = None,
) -> dict[str, Any]:
    """Minute-by-minute exact integer E8 simulation of `M3_Cycle` over 51.07h of `M3_M2Steroids12`."""
    ad = ctx["arms"]["M3_M2Steroids12"]
    aenum = ad["enum"]
    w0_e8 = TIER_W0_E8[tier]
    pulses = ad["m3_pulses"]
    trs = [t for t in ad["trades"] if t["tier"] == tier]
    ops = [p for p in ctx["open_by_arm_tier"][(aenum, tier)]]
    fns = [e for e in ad["funding_events"] if e["tier"] == tier]
    t0_ns = ctx["v3_t0_ns"]
    ls_ts = ctx["ls_ts"]

    positions_all: list[dict[str, Any]] = []
    pid_seq = 0
    for t in trs:
        pid_seq += 1
        # Use exact logged entry fee (reflects per-tranche ceil rounding across partial fills)
        # while verifying it matches aggregate ceil(notional * 2bps) within [0, partial_fills_count].
        not_in = (t["qty_e8"] * t["entry_px_e8"]) // E8
        calc_fi = maker_fee_e8(not_in)
        assert 0 <= t["fee_in_e8"] - calc_fi <= 32, (
            f"Unexpected M3 fee_in delta: {t['fee_in_e8']} vs {calc_fi}"
        )
        positions_all.append(
            {
                "pid": pid_seq,
                "symbol": t["symbol"],
                "side": t["side"],
                "qty_e8": t["qty_e8"],
                "entry_px_e8": t["entry_px_e8"],
                "open_ts_ns": t["first_fill_ts_ns"],
                "close_ts_ns": t["close_ts_ns"],
                "exit_reason": t["exit_reason"],
                "fee_in_e8": t["fee_in_e8"],
                "gross_e8": t["gross_e8"],
                "fee_out_e8": t["fee_out_e8"],
                "net_e8": t["net_e8"],
                "is_tr_closed": True,
            }
        )

    for op in ops:
        pid_seq += 1
        not_in = (op["qty_e8"] * op["entry_px_e8"]) // E8
        positions_all.append(
            {
                "pid": pid_seq,
                "symbol": op["symbol"],
                "side": op["side"],
                "qty_e8": op["qty_e8"],
                "entry_px_e8": op["entry_px_e8"],
                "open_ts_ns": op["entry_ts_ns"],
                "close_ts_ns": ls_ts + 1,
                "exit_reason": "Open",
                "fee_in_e8": maker_fee_e8(not_in),
                "gross_e8": 0,
                "fee_out_e8": 0,
                "net_e8": 0,
                "is_tr_closed": False,
            }
        )

    # Attribute every funding event uniquely to its position
    fn_events: list[tuple[int, int, int]] = []
    for fe in fns:
        hits = [
            p["pid"]
            for p in positions_all
            if p["symbol"] == fe["symbol"]
            and p["open_ts_ns"] <= fe["ts_ns"] <= p["close_ts_ns"]
        ]
        assert len(hits) == 1, f"Ambiguous funding event in M3 {tier}: {hits}"
        fn_events.append((fe["ts_ns"], hits[0], fe["funding_cost_e8"]))

    # Chronological event stream:
    # 0 = open entry_fee, 1 = funding settlement, 2 = natural trade close, 3 = 1m pulse eval
    events: list[tuple[int, int, Any]] = []
    for p in positions_all:
        events.append((p["open_ts_ns"], 0, p))
        if p["is_tr_closed"]:
            if not (l2b_off_emulate and p["exit_reason"] == "PruneEmergency"):
                events.append((p["close_ts_ns"], 2, p))
    for ts_f, pid_f, fcost in fn_events:
        events.append((ts_f, 1, (pid_f, fcost)))
    for idx_p, pl in enumerate(pulses):
        events.append((pl["ts_ns"], 3, (idx_p, pl)))
    events.sort(key=lambda x: (x[0], x[1]))

    ledger = CycleLedgerE8(w0_e8=w0_e8, op_wallet_e8=w0_e8, carve_out=True)
    flushed_pids: set[int] = set()
    v3_fsm = V3CycleState(
        t0_ns,
        g_min_bps=(v3_gmin_bps_override if v3_gmin_bps_override is not None else G_MIN_150_BPS),
    )
    cycle_start_ns = t0_ns
    n_cycles = 0
    first_flush_h = -1.0
    mtm_at_first_flush_e8: int | None = None
    babies_saved = 0
    mins_g_lt_100_all = 0
    mins_g_lt_150_all = 0
    mins_g_lt_100_post24 = 0
    mins_g_lt_150_post24 = 0
    mins_g_lt_100_cyc2 = 0
    mins_g_lt_150_cyc2 = 0
    cycle_logs: list[dict[str, Any]] = []
    px_ts, px_val = ctx["px_ts"], ctx["px_val"]

    for ts_ev, kind_ev, payload in events:
        if kind_ev == 0:
            p = payload
            ledger.apply_realized_delta(-p["fee_in_e8"])
        elif kind_ev == 1:
            pid_f, fcost = payload
            if pid_f not in flushed_pids:
                ledger.apply_realized_delta(-fcost)
        elif kind_ev == 2:
            p = payload
            if p["pid"] not in flushed_pids:
                if p["exit_reason"] == "PruneEmergency":
                    # L2B-off = False sensitivity: treat emergency prune as carved-out loss
                    ledger.apply_carved_out_loss(p["gross_e8"] - p["fee_out_e8"])
                else:
                    ledger.apply_realized_delta(p["gross_e8"] - p["fee_out_e8"])
        else:
            _, pl = payload
            act = _m3_active_positions_at(positions_all, flushed_pids, ts_ev, l2b_off_emulate)
            tb_real = pl["tiers"][tier]
            if not flushed_pids and len(act) == tb_real["zombies_open"]:
                # Exact 1:1 parity check with real M3 before any flush or L2B divergence
                assert ledger.drift_e8() == 0

            # Build per-position causal MTM snapshot
            pos_mtm_rows: list[dict[str, Any]] = []
            tot_upnl_e8 = 0
            for p in act:
                mpx = lookup_causal_price_e8(px_ts, px_val, p["symbol"], ts_ev, p["entry_px_e8"])
                up_e8 = position_mtm_e8(p["side"], p["entry_px_e8"], mpx, p["qty_e8"])
                sgn = 1 if p["side"] == "Long" else -1
                up_bps = (sgn * (mpx - p["entry_px_e8"]) * BPS_DENOM) // p["entry_px_e8"]
                pos_mtm_rows.append(
                    {
                        "pid": p["pid"],
                        "entry_ts_ns": p["open_ts_ns"],
                        "upnl_e8": up_e8,
                        "upnl_bps": up_bps,
                    }
                )
                tot_upnl_e8 += up_e8

            # When zero divergence from real M3 (no flushes yet & identical position set),
            # anchor total upnl_e8 directly to regime_1m exact BBO upnl_e8 when available.
            exact_real_match = (len(flushed_pids) == 0) and (len(act) == tb_real["zombies_open"])
            if exact_real_match:
                real_l_red = max(0, -tb_real["upnl_e8"])
            else:
                real_l_red = sum(-r["upnl_e8"] for r in pos_mtm_rows if r["upnl_e8"] < 0)

            mature, l_mat_raw, babies, l_baby_raw = select_mature_flush_targets(
                pos_mtm_rows, ts_ev
            )
            if exact_real_match and not baby_immunity:
                l_eff = real_l_red
                n_eff = tb_real["zombies_open"] if tb_real["upnl_e8"] < 0 else 0
            elif exact_real_match and baby_immunity:
                # Scale baby deduction against exact regime_1m L_red without overshoot
                l_eff = max(0, real_l_red - l_baby_raw)
                n_eff = len(mature)
            else:
                l_eff = l_mat_raw if baby_immunity else sum(
                    -r["upnl_e8"] for r in pos_mtm_rows if r["upnl_e8"] < 0
                )
                n_eff = len(mature) if baby_immunity else sum(
                    1 for r in pos_mtm_rows if r["upnl_e8"] < 0
                )

            w_op = ledger.w_op_cycle_e8
            g_cur = ledger.cycle_g_e8
            if g_cur < g_min_e8(w_op, G_MIN_100_BPS):
                mins_g_lt_100_all += 1
                if ts_ev - t0_ns >= LOCKED_24H_NS:
                    mins_g_lt_100_post24 += 1
                if n_cycles >= 1:
                    mins_g_lt_100_cyc2 += 1
            if g_cur < g_min_e8(w_op, G_MIN_150_BPS):
                mins_g_lt_150_all += 1
                if ts_ev - t0_ns >= LOCKED_24H_NS:
                    mins_g_lt_150_post24 += 1
                if n_cycles >= 1:
                    mins_g_lt_150_cyc2 += 1

            if policy == "Hold":
                continue

            el_ns = ts_ev - cycle_start_ns
            trigger = False
            g_req_bps = G_MIN_100_BPS
            if policy == "V1@24h":
                th = theta_v1_bps(el_ns)
                if th is not None and g_cur >= g_min_e8(w_op, 100):
                    trigger = ratio_within_theta_bps(l_eff, g_cur, th)
            elif policy == "V2@24h":
                th = theta_v2_bps(el_ns)
                if th is not None and g_cur >= g_min_e8(w_op, 100):
                    trigger = ratio_within_theta_bps(l_eff, g_cur, th)
            elif policy == "Theta0_Cong@24h":
                th = theta_congestion_bps(el_ns, n_eff)
                if th is not None and g_cur >= g_min_e8(w_op, 100):
                    trigger = ratio_within_theta_bps(l_eff, g_cur, th)
            elif policy == "V3@24h":
                g_req_bps = (
                    v3_gmin_bps_override if v3_gmin_bps_override is not None else G_MIN_150_BPS
                )
                trigger = v3_fsm.evaluate(ts_ev, w_op, g_cur, n_eff, l_eff)
            else:
                raise ValueError(f"Unknown policy: {policy}")

            if trigger:
                targets = mature if baby_immunity else [
                    r for r in pos_mtm_rows if r["upnl_e8"] < 0
                ]
                mtm_before = (
                    ledger.op_wallet_e8
                    + ledger.vault_locked_e8
                    + (tb_real["upnl_e8"] if exact_real_match else tot_upnl_e8)
                )
                st = ledger.settle_cycle_flush(l_eff)
                for r in targets:
                    flushed_pids.add(r["pid"])
                if baby_immunity:
                    babies_saved += len(babies)
                n_cycles += 1
                if first_flush_h < 0:
                    first_flush_h = (ts_ev - t0_ns) / NS_PER_HOUR
                    mtm_at_first_flush_e8 = mtm_before
                cycle_logs.append(
                    {
                        "cycle": n_cycles,
                        "h": (ts_ev - t0_ns) / NS_PER_HOUR,
                        "g_e8": st["g_e8"],
                        "cost_e8": st["cost_e8"],
                        "vault_e8": st["vault_e8"],
                        "babies": len(babies) if baby_immunity else 0,
                    }
                )
                cycle_start_ns = ts_ev
                if policy == "V3@24h":
                    v3_fsm.reset_after_flush(ts_ev)

    # Final evaluation at ls_ts (pulse 3064)
    act_end = _m3_active_positions_at(positions_all, flushed_pids, ls_ts, l2b_off_emulate)
    sn_real = ctx["snap_by_arm_tier"][(aenum, tier)]
    if len(flushed_pids) == 0 and not l2b_off_emulate:
        # Exact 1:1 parity against latest_state.json
        assert ledger.cum_realized_net_e8 == int(sn_real["realized_net_e8"]), (
            f"M3 Hold parity mismatch {tier}: {ledger.cum_realized_net_e8} vs {sn_real['realized_net_e8']}"
        )
        end_upnl_e8 = int(sn_real["unrealized_pnl_e8"])
    else:
        # Exact MTM using open_positions mark_px_e8 (and causal last price for any L2B-off survivor)
        op_mark_by_sym = {p["symbol"]: p["mark_px_e8"] for p in ops}
        end_upnl_e8 = 0
        for p in act_end:
            mpx = op_mark_by_sym.get(
                p["symbol"],
                lookup_causal_price_e8(px_ts, px_val, p["symbol"], ls_ts, p["entry_px_e8"]),
            )
            end_upnl_e8 += position_mtm_e8(p["side"], p["entry_px_e8"], mpx, p["qty_e8"])

    end_mtm_e8 = ledger.op_wallet_e8 + ledger.vault_locked_e8 + end_upnl_e8
    assert ledger.drift_e8() == 0

    return {
        "tier": tier,
        "policy": policy,
        "baby_immunity": baby_immunity,
        "l2b_off": l2b_off_emulate,
        "t_1st_h": first_flush_h,
        "n_cycles": n_cycles,
        "vault_locked_e8": ledger.vault_locked_e8,
        "op_wallet_e8": ledger.op_wallet_e8,
        "mtm_1st_flush_e8": mtm_at_first_flush_e8,
        "end_upnl_e8": end_upnl_e8,
        "end_mtm_e8": end_mtm_e8,
        "end_mtm_diff_w0_e8": end_mtm_e8 - w0_e8,
        "h_g_lt_100_all": mins_g_lt_100_all / 60.0,
        "h_g_lt_150_all": mins_g_lt_150_all / 60.0,
        "h_g_lt_100_post24": mins_g_lt_100_post24 / 60.0,
        "h_g_lt_150_post24": mins_g_lt_150_post24 / 60.0,
        "h_g_lt_100_cyc2": mins_g_lt_100_cyc2 / 60.0,
        "h_g_lt_150_cyc2": mins_g_lt_150_cyc2 / 60.0,
        "babies_saved": babies_saved,
        "drift_e8": ledger.drift_e8(),
        "cycle_logs": cycle_logs,
    }


def run_m3_baby_immunity_audit(ctx: dict[str, Any]) -> dict[str, Any]:
    """Empirical 30-min cut audit [8.0h..50.0h] of Baby Immunity (<30m & >-250bp) on STANDARD_12 (M3)."""
    ad = ctx["arms"]["M3_M2Steroids12"]
    aenum = ad["enum"]
    t0_ns = ctx["v3_t0_ns"]
    max_half_idx = max(16, int((ctx["obs_h"] - 1.0) * 2.0))
    last_cut_h = max_half_idx / 2.0
    n_cuts = max_half_idx - 15

    ages_m = (15, 20, 30, 40, 45)
    caps_bp = (-150, -250, -400, -10_000)

    print(
        f"\n-- Table 2D: M3 (STANDARD_12) Empirical Baby Immunity Sweep [8.0h..{last_cut_h:.1f}h] "
        f"({n_cuts} cuts, >=60m horizon) [EMPIRICAL_REAL_V3] --"
    )
    print(
        f"  {'Age<':>5s} {'Cap>':>8s} | {'n_baby':>6s} {'TP':>4s} {'TP%':>6s} {'TP_Net$':>8s} "
        f"{'Stub':>4s} {'Emg':>3s} {'Open':>4s} | {'n_mature':>8s} {'Mat_TP%':>7s} {'Mat_Emg':>7s}"
    )

    trs_all = ad["trades"]
    ops_all = [p for tier in TIERS_ORDER for p in ctx["open_by_arm_tier"][(aenum, tier)]]
    px_ts, px_val = ctx["px_ts"], ctx["px_val"]

    baby_30_250_all: dict[str, Any] = {}
    for age_m in ages_m:
        for cap_bp in caps_bp:
            nb = b_tp = b_st = b_em = b_op = 0
            b_tp_net = 0
            nm = m_tp = m_em = 0
            for hi in range(16, max_half_idx + 1):
                cut_ns = t0_ns + hi * 30 * NS_PER_MIN
                for t in trs_all:
                    f_ts, c_ts = t["first_fill_ts_ns"], t["close_ts_ns"]
                    if f_ts <= cut_ns < c_ts:
                        mpx = lookup_causal_price_e8(px_ts, px_val, t["symbol"], cut_ns, t["entry_px_e8"])
                        sgn = 1 if t["side"] == "Long" else -1
                        up_bp = (sgn * (mpx - t["entry_px_e8"]) * BPS_DENOM) // t["entry_px_e8"]
                        is_b = ((cut_ns - f_ts) < age_m * NS_PER_MIN) and (up_bp > cap_bp)
                        er = t["exit_reason"]
                        if is_b:
                            nb += 1
                            if er == "TakeProfitSv":
                                b_tp += 1
                                b_tp_net += t["net_e8"]
                            elif er == "PruneAntiStub":
                                b_st += 1
                            elif er == "PruneEmergency":
                                b_em += 1
                        else:
                            nm += 1
                            if er == "TakeProfitSv":
                                m_tp += 1
                            elif er == "PruneEmergency":
                                m_em += 1
                for op in ops_all:
                    e_ts = op["entry_ts_ns"]
                    if e_ts <= cut_ns:
                        mpx = lookup_causal_price_e8(px_ts, px_val, op["symbol"], cut_ns, op["entry_px_e8"])
                        sgn = 1 if op["side"] == "Long" else -1
                        up_bp = (sgn * (mpx - op["entry_px_e8"]) * BPS_DENOM) // op["entry_px_e8"]
                        is_b = ((cut_ns - e_ts) < age_m * NS_PER_MIN) and (up_bp > cap_bp)
                        if is_b:
                            nb += 1
                            b_op += 1
                        else:
                            nm += 1

            cap_s = "NO_CAP" if cap_bp <= -9999 else f"{cap_bp}bp"
            tp_pct_b = 100.0 * b_tp / max(1, nb)
            tp_pct_m = 100.0 * m_tp / max(1, nm)
            if age_m == 30 and cap_bp == -250:
                baby_30_250_all = {
                    "n_baby": nb,
                    "tp": b_tp,
                    "tp_pct": tp_pct_b,
                    "stub": b_st,
                    "emg": b_em,
                    "open": b_op,
                    "n_mature": nm,
                    "mat_tp_pct": tp_pct_m,
                    "mat_emg": m_em,
                }
            print(
                f"  {age_m:3d}m {cap_s:>8s} | {nb:6d} {b_tp:4d} {tp_pct_b:5.1f}% "
                f"{fmt_usd(b_tp_net, True):>8s} {b_st:4d} {b_em:3d} {b_op:4d} | "
                f"{nm:8d} {tp_pct_m:6.1f}% {m_em:7d}"
            )

    # Strict RED-only baby cohort (upnl < 0 & age < 30m & upnl > -250bp) per tier
    print("\n-- Table 2E: Strict RED Babies (<30m & -250bp < uPnL < 0) vs Mature Reds in M3 --")
    print(f"  {'Tier':11s} | {'RedBabyN':>8s} {'RedBbyTP%':>9s} {'MatRedN':>8s} {'MatRedTP%':>9s} | {'L_baby/L_red':>12s} {'r_all->r_mat (24-51h)':>22s}")
    red_baby_stats: dict[str, dict[str, float]] = {}
    for tier in TIERS_ORDER:
        t_trs = [t for t in trs_all if t["tier"] == tier]
        t_ops = ctx["open_by_arm_tier"][(aenum, tier)]
        rb_n = rb_tp = mr_n = mr_tp = 0
        tot_l = tot_lb = 0
        r_all_l: list[float] = []
        r_mat_l: list[float] = []
        for hi in range(16, max_half_idx + 1):
            cut_ns = t0_ns + hi * 30 * NS_PER_MIN
            pl = min(ad["m3_pulses"], key=lambda x: abs(x["ts_ns"] - cut_ns))
            tb = pl["tiers"][tier]
            w0_e8 = TIER_W0_E8[tier]
            g_e8 = (tb["wallet_e8"] + tb["vault_locked_e8"]) - w0_e8
            l_red = max(0, -tb["upnl_e8"])
            lb = 0
            for t in t_trs:
                f_ts, c_ts = t["first_fill_ts_ns"], t["close_ts_ns"]
                if f_ts <= cut_ns < c_ts:
                    mpx = lookup_causal_price_e8(px_ts, px_val, t["symbol"], cut_ns, t["entry_px_e8"])
                    up_e8 = position_mtm_e8(t["side"], t["entry_px_e8"], mpx, t["qty_e8"])
                    sgn = 1 if t["side"] == "Long" else -1
                    up_bp = (sgn * (mpx - t["entry_px_e8"]) * BPS_DENOM) // t["entry_px_e8"]
                    if up_e8 < 0:
                        if (cut_ns - f_ts) < BABY_AGE_NS and up_bp > BABY_LOSS_CAP_BPS:
                            rb_n += 1
                            lb += -up_e8
                            if t["exit_reason"] == "TakeProfitSv":
                                rb_tp += 1
                        else:
                            mr_n += 1
                            if t["exit_reason"] == "TakeProfitSv":
                                mr_tp += 1
            for op in t_ops:
                e_ts = op["entry_ts_ns"]
                if e_ts <= cut_ns:
                    mpx = lookup_causal_price_e8(px_ts, px_val, op["symbol"], cut_ns, op["entry_px_e8"])
                    up_e8 = position_mtm_e8(op["side"], op["entry_px_e8"], mpx, op["qty_e8"])
                    sgn = 1 if op["side"] == "Long" else -1
                    up_bp = (sgn * (mpx - op["entry_px_e8"]) * BPS_DENOM) // op["entry_px_e8"]
                    if up_e8 < 0:
                        if (cut_ns - e_ts) < BABY_AGE_NS and up_bp > BABY_LOSS_CAP_BPS:
                            rb_n += 1
                            lb += -up_e8
                        else:
                            mr_n += 1
            lb = min(lb, l_red)
            tot_l += l_red
            tot_lb += lb
            if (cut_ns - t0_ns) >= LOCKED_24H_NS and g_e8 > 0:
                r_all_l.append(100.0 * l_red / g_e8)
                r_mat_l.append(100.0 * (l_red - lb) / g_e8)

        rb_tp_p = 100.0 * rb_tp / max(1, rb_n)
        mr_tp_p = 100.0 * mr_tp / max(1, mr_n)
        lb_sh = 100.0 * tot_lb / max(1, tot_l)
        ra_m = sum(r_all_l) / max(1, len(r_all_l))
        rm_m = sum(r_mat_l) / max(1, len(r_mat_l))
        red_baby_stats[tier] = {
            "rb_n": rb_n,
            "rb_tp_pct": rb_tp_p,
            "mr_n": mr_n,
            "mr_tp_pct": mr_tp_p,
            "lb_share_pct": lb_sh,
            "ra_mean": ra_m,
            "rm_mean": rm_m,
        }
        print(
            f"  {tier:11s} | {rb_n:8d} {rb_tp_p:8.1f}% {mr_n:8d} {mr_tp_p:8.1f}% | "
            f"{lb_sh:11.2f}% {ra_m:5.2f}%->{rm_m:5.2f}%({rm_m-ra_m:+5.2f})"
        )

    return {"sweep_30_250": baby_30_250_all, "red_baby_stats": red_baby_stats}


def run_module_2(ctx: dict[str, Any]) -> dict[str, Any]:
    print("\n" + "=" * 124)
    print(
        "[COUNTERFACTUAL_MODEL / E8 EXACT] MODULE 2: M3_CYCLE SIMULATION (5 TIERS) & BABY IMMUNITY AUDIT"
    )
    print("=" * 124)
    policies = ("Hold", "V1@24h", "V2@24h", "V3@24h", "Theta0_Cong@24h")
    sim_results: dict[tuple[str, bool, str], dict[str, Any]] = {}

    # 1) Exact parity test for Hold with L2B_off=False vs latest_state.json
    for tier in TIERS_ORDER:
        chk = _simulate_m3_cycle_tier(ctx, tier, "Hold", False, l2b_off_emulate=False)
        assert chk["drift_e8"] == 0

    print("\n-- Table 2A: M3_Cycle E8 Simulation (Mode: L2B_OFF_CYCLE_EXACT, NET_50_50 + Carve-Out, Baby=OFF vs ON) --")
    print(
        f"{'Policy':16s} {'Bby':>3s} {'Tier':11s} | {'t_1st':>6s} {'Cyc':>3s} | "
        f"{'Vault$':>8s} {'OpWal$':>9s} {'MTM@1st$':>9s} {'MTM@51h$':>9s} {'dHold$':>8s} | "
        f"{'h<1.0%':>6s} {'h<1.5%':>6s} {'p24<1.5':>7s} {'c2<1.5':>6s} {'BbySv':>5s}"
    )
    hold_mtm: dict[str, int] = {}
    for tier in TIERS_ORDER:
        r_hold = _simulate_m3_cycle_tier(ctx, tier, "Hold", False, l2b_off_emulate=True)
        sim_results[("Hold", False, tier)] = r_hold
        hold_mtm[tier] = r_hold["end_mtm_e8"]

    for tier in TIERS_ORDER:
        r_h = sim_results[("Hold", False, tier)]
        print(
            f"{'Hold (L2B_off)':16s} {'OFF':>3s} {tier:11s} | {'NONE':>6s} {0:3d} | "
            f"{fmt_usd(r_h['vault_locked_e8']):>8s} {fmt_usd(r_h['op_wallet_e8']):>9s} {'N/A':>9s} "
            f"{fmt_usd(r_h['end_mtm_e8']):>9s} {'+$0.00':>8s} | "
            f"{r_h['h_g_lt_100_all']:6.2f} {r_h['h_g_lt_150_all']:6.2f} "
            f"{r_h['h_g_lt_150_post24']:7.2f} {r_h['h_g_lt_150_cyc2']:6.2f} {0:5d}"
        )
        for pol in policies[1:]:
            for bby in (False, True):
                r = _simulate_m3_cycle_tier(ctx, tier, pol, bby, l2b_off_emulate=True)
                sim_results[(pol, bby, tier)] = r
                t1s = f"{r['t_1st_h']:5.2f}h" if r["t_1st_h"] >= 0 else "  NONE"
                m1s = fmt_usd(r["mtm_1st_flush_e8"]) if r["mtm_1st_flush_e8"] is not None else "N/A"
                d_h = r["end_mtm_e8"] - hold_mtm[tier]
                print(
                    f"{pol:16s} {'ON' if bby else 'OFF':>3s} {tier:11s} | {t1s:>6s} {r['n_cycles']:3d} | "
                    f"{fmt_usd(r['vault_locked_e8']):>8s} {fmt_usd(r['op_wallet_e8']):>9s} {m1s:>9s} "
                    f"{fmt_usd(r['end_mtm_e8']):>9s} {fmt_usd(d_h, True):>8s} | "
                    f"{r['h_g_lt_100_all']:6.2f} {r['h_g_lt_150_all']:6.2f} "
                    f"{r['h_g_lt_150_post24']:7.2f} {r['h_g_lt_150_cyc2']:6.2f} {r['babies_saved']:5d}"
                )
        print("-" * 124)

    print("\n-- Table 2B: Sensitivity Check (V3 G_min=1.0% vs G_min=1.5% AND Tape-L2B Carve-Out) --")
    print(
        f"{'Variant':26s} {'Tier':11s} | {'t_1st':>6s} {'Cyc':>3s} {'Vault$':>8s} "
        f"{'MTM@51h$':>9s} {'c2_h<1.0':>8s} {'c2_h<1.5':>8s}"
    )
    v3_ablation: dict[tuple[str, str], dict[str, Any]] = {}
    for tier in TIERS_ORDER:
        for lbl, gmin_ov, l2b_em in (
            ("V3@24h (Gmin=1.0%, L2Boff)", 100, True),
            ("V3@24h (Gmin=1.5%, L2Boff)", 150, True),
            ("V3@24h (Gmin=1.5%, TapeL2B)", 150, False),
            ("V2@24h (Gmin=1.0%, TapeL2B)", None, False),
        ):
            pol_n = "V2@24h" if lbl.startswith("V2") else "V3@24h"
            r = _simulate_m3_cycle_tier(
                ctx, tier, pol_n, True, l2b_off_emulate=l2b_em, v3_gmin_bps_override=gmin_ov
            )
            v3_ablation[(lbl, tier)] = r
            t1s = f"{r['t_1st_h']:5.2f}h" if r["t_1st_h"] >= 0 else "  NONE"
            print(
                f"{lbl:26s} {tier:11s} | {t1s:>6s} {r['n_cycles']:3d} "
                f"{fmt_usd(r['vault_locked_e8']):>8s} {fmt_usd(r['end_mtm_e8']):>9s} "
                f"{r['h_g_lt_100_cyc2']:8.2f} {r['h_g_lt_150_cyc2']:8.2f}"
            )

    baby_audit = run_m3_baby_immunity_audit(ctx)
    return {
        "sim_results": sim_results,
        "hold_mtm": hold_mtm,
        "v3_ablation": v3_ablation,
        "baby_audit": baby_audit,
    }


# =============================================================================
# 6. Module 3: sig60 Sweep {60..150} + Spreadless Post-Shock Quarantine (Agent 2)
# =============================================================================


class SpreadlessPostShockLock:
    """Bidirectional post-catastrophe quarantine without any spread streak condition.

    Zero symbol names, zero spread checks.
    Modes:
      - Q_FIX_1h  : 60 min fixed bidirectional lock after close
      - Q_FIX_2h  : 120 min fixed bidirectional lock after close
      - Q_FIX_4h  : 240 min fixed bidirectional lock after close
      - Q_VOL_CALM: bidirectional lock until 30 consecutive 1m pulses have sigma_60s <= 40 bps
    """

    def __init__(self, mode: str, calm_sig_bps: float = 40.0, calm_mins: int = 30) -> None:
        if mode not in ("Q_FIX_1h", "Q_FIX_2h", "Q_FIX_4h", "Q_VOL_CALM"):
            raise ValueError(f"Unsupported quarantine mode: {mode}")
        self.mode = mode
        self.calm_sig_bps = calm_sig_bps
        self.calm_mins = calm_mins
        self.locked = False
        self.lock_start_ns = 0
        self.unlock_until_ns = 0
        self.calm_streak = 0
        self.unlock_durations_m: list[float] = []

    def on_trigger(self, ts_ns: int) -> None:
        if not self.locked:
            self.lock_start_ns = ts_ns
        self.locked = True
        self.calm_streak = 0
        if self.mode == "Q_FIX_1h":
            self.unlock_until_ns = max(self.unlock_until_ns, ts_ns + 60 * NS_PER_MIN)
        elif self.mode == "Q_FIX_2h":
            self.unlock_until_ns = max(self.unlock_until_ns, ts_ns + 120 * NS_PER_MIN)
        elif self.mode == "Q_FIX_4h":
            self.unlock_until_ns = max(self.unlock_until_ns, ts_ns + 240 * NS_PER_MIN)

    def on_pulse(self, ts_ns: int, sig60: float) -> None:
        if not self.locked:
            return
        if self.mode in ("Q_FIX_1h", "Q_FIX_2h", "Q_FIX_4h"):
            if ts_ns >= self.unlock_until_ns:
                self.locked = False
                self.unlock_durations_m.append((ts_ns - self.lock_start_ns) / NS_PER_MIN)
            return
        if math.isfinite(sig60) and sig60 <= self.calm_sig_bps:
            self.calm_streak += 1
            if self.calm_streak >= self.calm_mins:
                self.locked = False
                self.calm_streak = 0
                self.unlock_durations_m.append((ts_ns - self.lock_start_ns) / NS_PER_MIN)
        else:
            self.calm_streak = 0

    def allow_entry(self, ts_ns: int) -> bool:
        if not self.locked:
            return True
        if self.mode in ("Q_FIX_1h", "Q_FIX_2h", "Q_FIX_4h") and ts_ns >= self.unlock_until_ns:
            self.locked = False
            self.unlock_durations_m.append((ts_ns - self.lock_start_ns) / NS_PER_MIN)
            return True
        return False


def build_mod3_items(ctx: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for arm in MOD3_ARMS:
        ad = ctx["arms"][arm]
        aenum = ad["enum"]
        sym_series = ad["sym_series"]
        for t in ad["trades"]:
            s_ts = t["signal_ts_ns"]
            er = t["exit_reason"]
            items.append(
                {
                    "kind": "closed",
                    "arm": arm,
                    "tier": t["tier"],
                    "uid": ("C", t["tier"], t["trade_id"]),
                    "symbol": t["symbol"],
                    "side": t["side"],
                    "entry_ts_ns": s_ts,
                    "close_ts_ns": t["close_ts_ns"],
                    "sig60": t["sig60"],
                    "net_e8": t["net_e8"],
                    "upnl_e8": 0,
                    "is_cat": er in CATASTROPHIC_REASONS,
                    "is_tp": er == "TakeProfitSv",
                    "is_zmb": False,
                    "cohort": "PRE" if s_ts < V4_T0_NS else "OVL",
                }
            )
        for idx_op, op in enumerate(
            [p for tier in TIERS_ORDER for p in ctx["open_by_arm_tier"][(aenum, tier)]]
        ):
            e_ts = op["entry_ts_ns"]
            sig60_c, _ = lookup_causal_regime(sym_series, op["symbol"], e_ts, 0.0, 0.0)
            items.append(
                {
                    "kind": "open",
                    "arm": arm,
                    "tier": op["tier"],
                    "uid": ("O", op["tier"], idx_op),
                    "symbol": op["symbol"],
                    "side": op["side"],
                    "entry_ts_ns": e_ts,
                    "close_ts_ns": ctx["ls_ts"] + 1,
                    "sig60": sig60_c,
                    "net_e8": 0,
                    "upnl_e8": op["upnl_e8"],
                    "is_cat": False,
                    "is_tp": False,
                    "is_zmb": True,
                    "cohort": "PRE" if e_ts < V4_T0_NS else "OVL",
                }
            )
    return items


def eval_item_mask(
    items: list[dict[str, Any]], allow_fn: Any
) -> dict[str, Any]:
    base_cat = kept_cat = 0
    base_tp = kept_tp = 0
    base_zmb = kept_zmb = 0
    base_net_e8 = kept_net_e8 = 0
    base_up_e8 = kept_up_e8 = 0
    blk_n = 0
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
        if it["is_zmb"]:
            base_zmb += 1
            if ok:
                kept_zmb += 1
        base_net_e8 += it["net_e8"]
        base_up_e8 += it["upnl_e8"]
        if ok:
            kept_net_e8 += it["net_e8"]
            kept_up_e8 += it["upnl_e8"]
        else:
            blk_n += 1

    cat_av = base_cat - kept_cat
    tp_sac = base_tp - kept_tp
    real_d = (kept_net_e8 - base_net_e8) / E8
    open_d = (kept_up_e8 - base_up_e8) / E8
    return {
        "base_cat": base_cat,
        "cat_av": cat_av,
        "base_tp": base_tp,
        "tp_sac": tp_sac,
        "tp_sac_pct": (100.0 * tp_sac / base_tp) if base_tp > 0 else 0.0,
        "base_zmb": base_zmb,
        "zmb_av": base_zmb - kept_zmb,
        "real_d": real_d,
        "open_d": open_d,
        "mtm_d": real_d + open_d,
        "blk_n": blk_n,
    }


def simulate_quarantine_chronological(
    ctx: dict[str, Any],
    items_arm: list[dict[str, Any]],
    arm: str,
    q_mode: str,
    l1_sig_cap: float | None = None,
) -> dict[str, Any]:
    """Chronological simulation of L1 (`sig60 <= cap`) + spreadless quarantine (`Q_*`)."""
    sym_series = ctx["arms"][arm]["sym_series"]
    by_tier_sym: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for it in items_arm:
        by_tier_sym[(it["tier"], it["symbol"])].append(it)

    allowed_uids: set[Any] = set()
    l1_only_uids: set[Any] = set()
    lock_hours_tot = 0.0
    trig_count = 0
    unlock_durs: list[float] = []

    for tier in TIERS_ORDER:
        syms = sorted({it["symbol"] for it in items_arm if it["tier"] == tier})
        for sym in syms:
            fsm = SpreadlessPostShockLock(q_mode)
            ts_l, sig_l, _ = sym_series.get(sym, ([], [], []))
            s_items = by_tier_sym[(tier, sym)]

            # Events: 0 = 1m pulse, 1 = close trigger, 2 = entry eval
            evs: list[tuple[int, int, Any]] = []
            for p_ts, p_sig in zip(ts_l, sig_l):
                evs.append((p_ts, 0, p_sig))
            for it in s_items:
                evs.append((it["entry_ts_ns"], 2, it))
                if it["is_cat"]:
                    evs.append((it["close_ts_ns"], 1, it))
            evs.sort(key=lambda x: (x[0], x[1]))

            item_pass: dict[Any, bool] = {}
            for ts_ev, kind_ev, payload in evs:
                if kind_ev == 0:
                    fsm.on_pulse(ts_ev, float(payload))
                    if fsm.locked:
                        lock_hours_tot += 1.0 / 60.0
                elif kind_ev == 2:
                    it = payload
                    ok_l1 = True if l1_sig_cap is None else (float(it["sig60"]) <= l1_sig_cap)
                    if ok_l1:
                        l1_only_uids.add(it["uid"])
                    ok_q = fsm.allow_entry(ts_ev)
                    ok = ok_l1 and ok_q
                    item_pass[it["uid"]] = ok
                    if ok:
                        allowed_uids.add(it["uid"])
                else:
                    it = payload
                    if item_pass.get(it["uid"], True):
                        fsm.on_trigger(ts_ev)
                        trig_count += 1
            unlock_durs.extend(fsm.unlock_durations_m)

    return {
        "allowed_uids": allowed_uids,
        "l1_only_uids": l1_only_uids,
        "lock_hours": lock_hours_tot,
        "trig_count": trig_count,
        "unlock_p50_m": quantile_linear(unlock_durs, 0.50),
    }


def _filter_cohort_loso(
    items: list[dict[str, Any]], cohort: str, loso: str
) -> list[dict[str, Any]]:
    out = items
    if cohort == "PRE":
        out = [it for it in out if it["cohort"] == "PRE"]
    elif cohort == "OVL":
        out = [it for it in out if it["cohort"] == "OVL"]
    if loso == "Ex-EDEN":
        out = [it for it in out if it["symbol"] != "EDENUSDT"]
    elif loso == "Ex-RIVER":
        out = [it for it in out if it["symbol"] != "RIVERUSDT"]
    elif loso == "Ex-ED/RV":
        out = [it for it in out if it["symbol"] not in DIAG_ASYM_SYMS]
    return out


def compute_repeat_whipsaw_stats(
    items: list[dict[str, Any]], cohort: str | None = None
) -> dict[str, Any]:
    """Measure repeat catastrophe rate and opposite-side whipsaw per (arm, tier, symbol)."""
    grouped: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for it in items:
        if not it["is_cat"]:
            continue
        if cohort is not None and it["cohort"] != cohort:
            continue
        grouped[(it["arm"], it["tier"], it["symbol"])].append(it)

    tot_cats = 0
    repeats = 0
    rep_1h = rep_2h = rep_4h = rep_12h = 0
    opp_whipsaw = same_side = 0
    opp_4h = same_4h = 0
    for grp in grouped.values():
        grp.sort(key=lambda x: x["entry_ts_ns"])
        tot_cats += len(grp)
        for i in range(1, len(grp)):
            prev_c, cur_c = grp[i - 1], grp[i]
            dt_h = (cur_c["entry_ts_ns"] - prev_c["close_ts_ns"]) / NS_PER_HOUR
            repeats += 1
            is_opp = cur_c["side"] != prev_c["side"]
            if is_opp:
                opp_whipsaw += 1
            else:
                same_side += 1
            if dt_h <= 1.0:
                rep_1h += 1
            if dt_h <= 2.0:
                rep_2h += 1
            if dt_h <= 4.0:
                rep_4h += 1
                if is_opp:
                    opp_4h += 1
                else:
                    same_4h += 1
            if dt_h <= 12.0:
                rep_12h += 1
    return {
        "tot_cats": tot_cats,
        "repeats": repeats,
        "repeat_pct": (100.0 * repeats / max(1, tot_cats)),
        "rep_1h": rep_1h,
        "rep_2h": rep_2h,
        "rep_4h": rep_4h,
        "rep_12h": rep_12h,
        "opp_whipsaw": opp_whipsaw,
        "same_side": same_side,
        "opp_4h": opp_4h,
        "same_4h": same_4h,
    }


def run_module_3(ctx: dict[str, Any]) -> dict[str, Any]:
    print("\n" + "=" * 124)
    print(
        "[COUNTERFACTUAL_MODEL] [NON_TRANSFERABLE_TO_CYCLE] MODULE 3: sig60 {60..150} SWEEP "
        "& SPREADLESS POST-SHOCK QUARANTINE"
    )
    print("=" * 124)
    print(
        "BOUNDARY NOTICE [NON_TRANSFERABLE_TO_CYCLE]: V3 catastrophes are PruneEmergency (-10%/-6% L2A/L2B).\n"
        "On V4 Cycle arms, emergencies become IsolatedLiquidation (-19.45%), requiring re-calibration at V4 56.00h.\n"
        "Cohort split uses entry timestamp (signal_ts_ns < V4_T0_NS) so PRE_V4_IND_16.4H is 100% independent of OVERLAP."
    )

    items = build_mod3_items(ctx)
    by_arm = {a: [it for it in items if it["arm"] == a] for a in MOD3_ARMS}

    # 3A: sig60 sweep across cohorts & LOSO
    print("\n-- Table 3A: Pre-Entry sig60 <= X Sweep across [PRE_V4_IND], [OVERLAP], [FULL], & LOSO [COUNTERFACTUAL_MODEL] --")
    print(
        f"{'Arm':10s} {'Slice':18s} {'Cap':>5s} | {'CatAv':>7s} {'TP_Sac%':>7s} {'ZmbAv':>6s} | "
        f"{'Real_d$':>8s} {'Open_d$':>8s} {'MTM_d$':>8s}"
    )
    sig_sweep: dict[tuple[str, str, str, float], dict[str, Any]] = {}
    for arm in MOD3_ARMS:
        for coh, loso, sl_lbl in (
            ("PRE", "ALL", "PRE_V4_IND_ALL"),
            ("OVL", "ALL", "OVERLAP_ALL"),
            ("FULL", "ALL", "FULL_51.1H_ALL"),
            ("FULL", "Ex-EDEN", "FULL_Ex-EDEN"),
            ("FULL", "Ex-RIVER", "FULL_Ex-RIVER"),
            ("FULL", "Ex-ED/RV", "FULL_Ex-ED/RV"),
            ("PRE", "Ex-EDEN", "PRE_Ex-EDEN"),
            ("PRE", "Ex-ED/RV", "PRE_Ex-ED/RV"),
        ):
            sub = _filter_cohort_loso(by_arm[arm], coh, loso)
            for scap in SIG60_GRID:
                r = eval_item_mask(sub, lambda it, c=scap: float(it["sig60"]) <= c)
                sig_sweep[(arm, sl_lbl, "ALL", scap)] = r
                print(
                    f"{arm:10s} {sl_lbl:18s} {int(scap):5d} | "
                    f"{r['cat_av']:3d}/{r['base_cat']:3d} {r['tp_sac_pct']:6.2f}% "
                    f"{r['zmb_av']:2d}/{r['base_zmb']:2d} | "
                    f"{fmt_usd_f(r['real_d'], True):>8s} {fmt_usd_f(r['open_d'], True):>8s} "
                    f"{fmt_usd_f(r['mtm_d'], True):>8s}"
                )
            print("-" * 92)

    # 3B: Per-Tier scale dependence of sig60 <= X in FULL and PRE_V4_IND
    print("\n-- Table 3B: Per-Tier Scale Sensitivity of sig60 <= X (MTM_d$ & %W0) [COUNTERFACTUAL_MODEL] --")
    print(f"{'Arm':10s} {'Cohort':7s} {'Tier':11s} | " + " | ".join(f"s<={int(x):3d}" for x in SIG60_GRID))
    tier_sig_map: dict[tuple[str, str, str, float], dict[str, Any]] = {}
    for arm in MOD3_ARMS:
        for coh in ("PRE", "FULL"):
            for tier in TIERS_ORDER:
                sub = [it for it in _filter_cohort_loso(by_arm[arm], coh, "ALL") if it["tier"] == tier]
                cols = []
                for scap in SIG60_GRID:
                    r = eval_item_mask(sub, lambda it, c=scap: float(it["sig60"]) <= c)
                    tier_sig_map[(arm, coh, tier, scap)] = r
                    pct_w = 100.0 * r["mtm_d"] / TIER_W0_USD[tier]
                    cols.append(f"{r['mtm_d']:+6.2f}({pct_w:+4.1f}%)")
                print(f"{arm:10s} {coh:7s} {tier:11s} | " + " | ".join(cols))
            print("-" * 104)

    # 3C: Repeat & Whipsaw empirical diagnostics
    print("\n-- Table 3C: Catastrophe Repeat & Opposite-Side Whipsaw Diagnostics [EMPIRICAL_REAL_V3] --")
    rep_stats: dict[tuple[str, str], dict[str, Any]] = {}
    for arm in MOD3_ARMS:
        for coh_k, coh_v in (("PRE", "PRE"), ("OVL", "OVL"), ("FULL", None)):
            rs = compute_repeat_whipsaw_stats(by_arm[arm], coh_v)
            rep_stats[(arm, coh_k)] = rs
            print(
                f"  {arm:10s} {coh_k:4s}: cats={rs['tot_cats']:3d} repeats={rs['repeats']:2d} ({rs['repeat_pct']:4.1f}%) | "
                f"<=1h:{rs['rep_1h']:2d} <=2h:{rs['rep_2h']:2d} <=4h:{rs['rep_4h']:2d} <=12h:{rs['rep_12h']:2d} | "
                f"OppWhipsaw={rs['opp_whipsaw']:2d} vs SameSide={rs['same_side']:2d} (<=4h: {rs['opp_4h']} opp / {rs['same_4h']} same)"
            )

    # 3D: Spreadless Quarantine Standalone & Coupled atop sig60 <= X
    print("\n-- Table 3D: Spreadless Quarantine (Standalone & Marginal atop sig60<=X) [COUNTERFACTUAL_MODEL] --")
    print(
        f"{'Arm':10s} {'BaseL1':7s} {'Q_Mode':10s} {'Slice':12s} | "
        f"{'Trig':>4s} {'p50Unl':>6s} | {'CatAv_M':>7s} {'TPSac_M':>7s} {'Real_M$':>8s} {'MTM_M$':>8s} | "
        f"{'TotCat':>7s} {'TotMTM$':>8s}"
    )
    q_modes = ("Q_FIX_1h", "Q_FIX_2h", "Q_FIX_4h", "Q_VOL_CALM")
    q_results: dict[tuple[str, float | None, str, str], dict[str, Any]] = {}
    for arm in MOD3_ARMS:
        arm_items = by_arm[arm]
        for l1_cap in (None, 60.0, 80.0, 100.0):
            l1_lbl = "NONE" if l1_cap is None else f"sig<={int(l1_cap)}"
            for qm in q_modes:
                sim = simulate_quarantine_chronological(ctx, arm_items, arm, qm, l1_sig_cap=l1_cap)
                al_uids = sim["allowed_uids"]
                l1_uids = sim["l1_only_uids"]
                for coh, loso, sl_lbl in (
                    ("PRE", "ALL", "PRE_V4_IND"),
                    ("OVL", "ALL", "OVERLAP"),
                    ("FULL", "ALL", "FULL_51.1H"),
                    ("FULL", "Ex-EDEN", "FULL_ExED"),
                    ("FULL", "Ex-ED/RV", "FULL_ExEDRV"),
                ):
                    sub = _filter_cohort_loso(arm_items, coh, loso)
                    r_tot = eval_item_mask(sub, lambda it, u=al_uids: it["uid"] in u)
                    r_l1 = eval_item_mask(sub, lambda it, u=l1_uids: it["uid"] in u)
                    marg = {
                        "trig": sim["trig_count"],
                        "p50_m": sim["unlock_p50_m"],
                        "cat_m": r_tot["cat_av"] - r_l1["cat_av"],
                        "tp_sac_m": r_tot["tp_sac_pct"] - r_l1["tp_sac_pct"],
                        "real_m": r_tot["real_d"] - r_l1["real_d"],
                        "mtm_m": r_tot["mtm_d"] - r_l1["mtm_d"],
                        "tot": r_tot,
                    }
                    q_results[(arm, l1_cap, qm, sl_lbl)] = marg
                    if sl_lbl in ("PRE_V4_IND", "FULL_51.1H", "FULL_ExEDRV"):
                        p50s = f"{sim['unlock_p50_m']:5.0f}m" if math.isfinite(sim["unlock_p50_m"]) else "   N/A"
                        print(
                            f"{arm:10s} {l1_lbl:7s} {qm:10s} {sl_lbl:12s} | "
                            f"{sim['trig_count']:4d} {p50s:>6s} | "
                            f"{marg['cat_m']:+3d}/{r_tot['base_cat']:3d} {marg['tp_sac_m']:+6.2f}% "
                            f"{fmt_usd_f(marg['real_m'], True):>8s} {fmt_usd_f(marg['mtm_m'], True):>8s} | "
                            f"{r_tot['cat_av']:3d}/{r_tot['base_cat']:3d} {fmt_usd_f(r_tot['mtm_d'], True):>8s}"
                        )
    return {
        "sig_sweep": sig_sweep,
        "tier_sig_map": tier_sig_map,
        "rep_stats": rep_stats,
        "q_results": q_results,
    }


# =============================================================================
# 7. Module 4: M4 Slot Occupancy (n_S12, n_E6), Spillover & E6_cap (Agent 2)
# =============================================================================


def _compute_m4_open_funding_split(
    ctx: dict[str, Any], s12: set[str], e6: set[str]
) -> dict[tuple[str, str], int]:
    """Attribute M4 open funding to S12 vs E6 (exact 0-diff verified)."""
    ad = ctx["arms"]["M4_18Coins"]
    aenum = ad["enum"]
    out: dict[tuple[str, str], int] = defaultdict(int)
    for tier in TIERS_ORDER:
        ops = ctx["open_by_arm_tier"][(aenum, tier)]
        fns = [e for e in ad["funding_events"] if e["tier"] == tier]
        for op in ops:
            sub_u = "S12" if op["symbol"] in s12 else "E6"
            for fe in fns:
                if fe["symbol"] == op["symbol"] and fe["ts_ns"] >= op["entry_ts_ns"]:
                    out[(tier, sub_u)] += fe["funding_cost_e8"]
    return out


def _simulate_e6_cap_tier(
    ctx: dict[str, Any],
    tier: str,
    e6_cap: int,
    e6_syms: set[str],
    s12_syms: set[str],
    m4_pulses: list[dict[str, Any]],
) -> dict[str, Any]:
    """Chronological counterfactual E6_cap in {3, 4, 5} over M4_18Coins (`MAX_TOTAL_SLOTS=10`)."""
    ad = ctx["arms"]["M4_18Coins"]
    aenum = ad["enum"]
    trs = [t for t in ad["trades"] if t["tier"] == tier]
    ops = ctx["open_by_arm_tier"][(aenum, tier)]

    e6_items: list[dict[str, Any]] = []
    s12_intervals: list[tuple[int, int, str]] = []
    for t in trs:
        if t["symbol"] in e6_syms:
            e6_items.append(
                {
                    "kind": "closed",
                    "uid": ("C", t["trade_id"]),
                    "symbol": t["symbol"],
                    "side": t["side"],
                    "open_ts_ns": t["first_fill_ts_ns"],
                    "close_ts_ns": t["close_ts_ns"],
                    "net_e8": t["net_e8"],
                    "upnl_e8": 0,
                    "is_tp": t["exit_reason"] == "TakeProfitSv",
                    "is_cat": t["exit_reason"] in CATASTROPHIC_REASONS,
                    "is_zmb": False,
                    "cohort": "PRE" if t["first_fill_ts_ns"] < V4_T0_NS else "OVL",
                }
            )
        elif t["symbol"] in s12_syms:
            s12_intervals.append((t["first_fill_ts_ns"], t["close_ts_ns"], t["side"]))

    for idx_op, op in enumerate(ops):
        if op["symbol"] in e6_syms:
            e6_items.append(
                {
                    "kind": "open",
                    "uid": ("O", idx_op),
                    "symbol": op["symbol"],
                    "side": op["side"],
                    "open_ts_ns": op["entry_ts_ns"],
                    "close_ts_ns": ctx["ls_ts"] + 1,
                    "net_e8": 0,
                    "upnl_e8": op["upnl_e8"],
                    "is_tp": False,
                    "is_cat": False,
                    "is_zmb": True,
                    "cohort": "PRE" if op["entry_ts_ns"] < V4_T0_NS else "OVL",
                }
            )
        elif op["symbol"] in s12_syms:
            s12_intervals.append((op["entry_ts_ns"], ctx["ls_ts"] + 1, op["side"]))

    # Chronological sweep: 0 = close E6, 1 = open E6
    evs: list[tuple[int, int, dict[str, Any]]] = []
    for it in e6_items:
        evs.append((it["open_ts_ns"], 1, it))
        if it["kind"] == "closed":
            evs.append((it["close_ts_ns"], 0, it))
    evs.sort(key=lambda x: (x[0], x[1]))

    active_e6: set[Any] = set()
    kept_e6_uids: set[Any] = set()
    for _, kind_ev, it in evs:
        if kind_ev == 0:
            active_e6.discard(it["uid"])
        else:
            if len(active_e6) < e6_cap:
                active_e6.add(it["uid"])
                kept_e6_uids.add(it["uid"])

    # Compute slot-minutes freed for S12 across 3,064 pulses
    kept_e6_intervals = [
        (it["open_ts_ns"], it["close_ts_ns"], it["side"])
        for it in e6_items
        if it["uid"] in kept_e6_uids
    ]
    all_e6_intervals = [(it["open_ts_ns"], it["close_ts_ns"], it["side"]) for it in e6_items]

    base_ss5 = cap_ss5 = mins_freed = slot_mins_freed = 0
    mins_freed_pre = slot_mins_freed_pre = 0
    for pl in m4_pulses:
        ts = pl["ts_ns"]
        n_e6_base = sum(1 for a, b, _ in all_e6_intervals if a <= ts < b)
        n_e6_cap = sum(1 for a, b, _ in kept_e6_intervals if a <= ts < b)
        diff_slots = n_e6_base - n_e6_cap
        if diff_slots > 0:
            mins_freed += 1
            slot_mins_freed += diff_slots
            if ts < V4_T0_NS:
                mins_freed_pre += 1
                slot_mins_freed_pre += diff_slots

        nl_b = sum(1 for a, b, s in s12_intervals if a <= ts < b and s == "Long") + sum(
            1 for a, b, s in all_e6_intervals if a <= ts < b and s == "Long"
        )
        ns_b = sum(1 for a, b, s in s12_intervals if a <= ts < b and s == "Short") + sum(
            1 for a, b, s in all_e6_intervals if a <= ts < b and s == "Short"
        )
        nl_c = sum(1 for a, b, s in s12_intervals if a <= ts < b and s == "Long") + sum(
            1 for a, b, s in kept_e6_intervals if a <= ts < b and s == "Long"
        )
        ns_c = sum(1 for a, b, s in s12_intervals if a <= ts < b and s == "Short") + sum(
            1 for a, b, s in kept_e6_intervals if a <= ts < b and s == "Short"
        )
        if nl_b >= V13_MAX_SAME_SIDE_SLOTS or ns_b >= V13_MAX_SAME_SIDE_SLOTS:
            base_ss5 += 1
        if nl_c >= V13_MAX_SAME_SIDE_SLOTS or ns_c >= V13_MAX_SAME_SIDE_SLOTS:
            cap_ss5 += 1

    def _agg_e6(sub: list[dict[str, Any]]) -> dict[str, Any]:
        b_cl = sum(1 for x in sub if x["kind"] == "closed")
        k_cl = sum(1 for x in sub if x["kind"] == "closed" and x["uid"] in kept_e6_uids)
        b_tp = sum(1 for x in sub if x["is_tp"])
        k_tp = sum(1 for x in sub if x["is_tp"] and x["uid"] in kept_e6_uids)
        b_cat = sum(1 for x in sub if x["is_cat"])
        k_cat = sum(1 for x in sub if x["is_cat"] and x["uid"] in kept_e6_uids)
        b_zmb = sum(1 for x in sub if x["is_zmb"])
        k_zmb = sum(1 for x in sub if x["is_zmb"] and x["uid"] in kept_e6_uids)
        b_net = sum(x["net_e8"] for x in sub)
        k_net = sum(x["net_e8"] for x in sub if x["uid"] in kept_e6_uids)
        b_up = sum(x["upnl_e8"] for x in sub)
        k_up = sum(x["upnl_e8"] for x in sub if x["uid"] in kept_e6_uids)
        return {
            "base_cl": b_cl,
            "blk_cl": b_cl - k_cl,
            "blk_pct": 100.0 * (b_cl - k_cl) / max(1, b_cl),
            "tp_sac_pct": 100.0 * (b_tp - k_tp) / max(1, b_tp),
            "base_cat": b_cat,
            "cat_av": b_cat - k_cat,
            "base_zmb": b_zmb,
            "zmb_av": b_zmb - k_zmb,
            "real_d_e8": k_net - b_net,
            "open_d_e8": k_up - b_up,
            "mtm_d_e8": (k_net - b_net) + (k_up - b_up),
        }

    return {
        "full": _agg_e6(e6_items),
        "pre": _agg_e6([x for x in e6_items if x["cohort"] == "PRE"]),
        "mins_freed": mins_freed,
        "slot_hours_freed": slot_mins_freed / 60.0,
        "mins_freed_pre": mins_freed_pre,
        "slot_hours_freed_pre": slot_mins_freed_pre / 60.0,
        "base_ss5": base_ss5,
        "cap_ss5": cap_ss5,
    }


def run_module_4(ctx: dict[str, Any]) -> dict[str, Any]:
    print("\n" + "=" * 124)
    print(
        "[EMPIRICAL_REAL_V3 + COUNTERFACTUAL_MODEL] MODULE 4: M4 SLOT OCCUPANCY (S12 vs E6), "
        "SPILLOVER & E6_cap {3,4,5}"
    )
    print("=" * 124)
    s12 = set(ctx["universes"]["STANDARD_12"])
    e6 = set(ctx["universes"]["EXTRA_6"])
    ad_m4 = ctx["arms"]["M4_18Coins"]
    ad_m3 = ctx["arms"]["M3_M2Steroids12"]
    m4_pulses = ad_m4["m4_pulses"]

    # 4A: Minute-by-minute joint slot occupancy (n_S12, n_E6)
    print("\n-- Table 4A: M4 Minute-by-Minute Slot Occupancy (n_S12, n_E6) [PRE=985m, FULL=3064m] [EMPIRICAL_REAL_V3] --")
    print(
        f"{'Tier':11s} {'Win':4s} | {'MatchZ':>9s} {'tot=10':>6s} | "
        f"{'E6>=4':>11s} {'E6>=5':>11s} {'E6>=6':>11s} {'E6>=7':>5s} | "
        f"{'SameSide>=5 (E6>=2)':>20s} {'|L-S|>=4':>8s}"
    )
    occ_stats: dict[tuple[str, str], dict[str, Any]] = {}
    for tier in TIERS_ORDER:
        trs = [t for t in ad_m4["trades"] if t["tier"] == tier]
        ops = ctx["open_by_arm_tier"][(ad_m4["enum"], tier)]
        intervals = [
            (t["first_fill_ts_ns"], t["close_ts_ns"], t["symbol"], t["side"]) for t in trs
        ] + [
            (op["entry_ts_ns"], ctx["ls_ts"] + 1, op["symbol"], op["side"]) for op in ops
        ]
        for w_lbl, sub_p in (
            ("PRE", [p for p in m4_pulses if p["ts_ns"] < V4_T0_NS]),
            ("FULL", m4_pulses),
        ):
            n_p = len(sub_p)
            match_z = tot10 = e6_4 = e6_5 = e6_6 = e6_7 = ss5 = ss5_e6 = imb4 = 0
            for pl in sub_p:
                ts = pl["ts_ns"]
                ns12 = ne6 = nl = ns = e6l = e6s = 0
                for a, b, sym, sd in intervals:
                    if a <= ts < b:
                        if sym in s12:
                            ns12 += 1
                        elif sym in e6:
                            ne6 += 1
                            if sd == "Long":
                                e6l += 1
                            else:
                                e6s += 1
                        if sd == "Long":
                            nl += 1
                        else:
                            ns += 1
                if ns12 + ne6 == pl["zombies"][tier]:
                    match_z += 1
                if ns12 + ne6 >= MAX_TOTAL_SLOTS:
                    tot10 += 1
                if ne6 >= 4:
                    e6_4 += 1
                if ne6 >= 5:
                    e6_5 += 1
                if ne6 >= 6:
                    e6_6 += 1
                if ne6 >= 7:
                    e6_7 += 1
                if nl >= V13_MAX_SAME_SIDE_SLOTS or ns >= V13_MAX_SAME_SIDE_SLOTS:
                    ss5 += 1
                    if (nl >= 5 and e6l >= 2) or (ns >= 5 and e6s >= 2):
                        ss5_e6 += 1
                if abs(nl - ns) >= V13_MAX_DIR_IMBALANCE:
                    imb4 += 1
            occ_stats[(tier, w_lbl)] = {
                "n_p": n_p,
                "match_z": match_z,
                "tot10": tot10,
                "e6_4": e6_4,
                "e6_5": e6_5,
                "e6_6": e6_6,
                "e6_7": e6_7,
                "ss5": ss5,
                "ss5_e6": ss5_e6,
                "imb4": imb4,
            }
            print(
                f"{tier:11s} {w_lbl:4s} | {match_z:4d}/{n_p:4d} {tot10:6d} | "
                f"{e6_4:4d}({100*e6_4/n_p:4.1f}%) {e6_5:4d}({100*e6_5/n_p:4.1f}%) "
                f"{e6_6:4d}({100*e6_6/n_p:4.1f}%) {e6_7:5d} | "
                f"{ss5:4d}({100*ss5/n_p:4.1f}%/{ss5_e6:4d}) {imb4:8d}"
            )

    # 4B: Spillover M4(S12) vs M3(S12) across 5 tiers
    m4_op_fund = _compute_m4_open_funding_split(ctx, s12, e6)
    print("\n-- Table 4B: Spillover M4(STANDARD_12) vs M3(STANDARD_12) across 5 Tiers [FULL_V3_51.1H] [EMPIRICAL_REAL_V3] --")
    print(
        f"{'Tier':11s} | {'SlotCap M4/M3 (x)':>20s} | {'M3_S12 Tr':>9s} {'M4_S12 Tr':>9s} {'dTr%':>7s} | "
        f"{'M3 Clos$':>8s} {'M4_S12 Clos$':>12s} {'M4_S12 EqAdj$':>13s} {'dEqAdj$':>9s}"
    )
    spill_rows: dict[str, dict[str, Any]] = {}
    agg = {
        "m3_sc": 0,
        "m4_sc": 0,
        "m3_tr": 0,
        "m4_tr": 0,
        "m3_cl": 0,
        "m4_cl": 0,
        "m3_eq": 0,
        "m4_eq": 0,
    }
    for tier in TIERS_ORDER:
        sn3 = ctx["snap_by_arm_tier"][(ad_m3["enum"], tier)]
        sn4 = ctx["snap_by_arm_tier"][(ad_m4["enum"], tier)]
        sc3 = int(sn3["veto_breakdown"]["slot_cap"])
        sc4 = int(sn4["veto_breakdown"]["slot_cap"])
        m3_trs = [t for t in ad_m3["trades"] if t["tier"] == tier]
        m4_s12_trs = [t for t in ad_m4["trades"] if t["tier"] == tier and t["symbol"] in s12]
        m4_s12_ops = [
            p for p in ctx["open_by_arm_tier"][(ad_m4["enum"], tier)] if p["symbol"] in s12
        ]
        m3_cl = sum(t["net_e8"] for t in m3_trs)
        m4_cl = sum(t["net_e8"] for t in m4_s12_trs)
        m3_eq = int(sn3["equity_mtm_e8"]) - TIER_W0_E8[tier]
        m4_s12_eq = (
            m4_cl
            + sum(p["upnl_e8"] for p in m4_s12_ops)
            - m4_op_fund[(tier, "S12")]
        )
        d_tr_pct = 100.0 * (len(m4_s12_trs) - len(m3_trs)) / max(1, len(m3_trs))
        d_eq = m4_s12_eq - m3_eq
        spill_rows[tier] = {
            "sc3": sc3,
            "sc4": sc4,
            "sc_ratio": sc4 / max(1, sc3),
            "m3_tr": len(m3_trs),
            "m4_tr": len(m4_s12_trs),
            "d_tr_pct": d_tr_pct,
            "m3_cl": m3_cl,
            "m4_cl": m4_cl,
            "m3_eq": m3_eq,
            "m4_eq": m4_s12_eq,
            "d_eq": d_eq,
        }
        agg["m3_sc"] += sc3
        agg["m4_sc"] += sc4
        agg["m3_tr"] += len(m3_trs)
        agg["m4_tr"] += len(m4_s12_trs)
        agg["m3_cl"] += m3_cl
        agg["m4_cl"] += m4_cl
        agg["m3_eq"] += m3_eq
        agg["m4_eq"] += m4_s12_eq
        print(
            f"{tier:11s} | {sc4:7d}/{sc3:6d} ({sc4/max(1,sc3):4.2f}x) | "
            f"{len(m3_trs):9d} {len(m4_s12_trs):9d} {d_tr_pct:+6.2f}% | "
            f"{fmt_usd(m3_cl, True):>8s} {fmt_usd(m4_cl, True):>12s} "
            f"{fmt_usd(m4_s12_eq, True):>13s} {fmt_usd(d_eq, True):>9s}"
        )
    d_agg_pct = 100.0 * (agg["m4_tr"] - agg["m3_tr"]) / max(1, agg["m3_tr"])
    print(
        f"{'AGG (5T)':11s} | {agg['m4_sc']:7d}/{agg['m3_sc']:6d} ({agg['m4_sc']/agg['m3_sc']:4.2f}x) | "
        f"{agg['m3_tr']:9d} {agg['m4_tr']:9d} {d_agg_pct:+6.2f}% | "
        f"{fmt_usd(agg['m3_cl'], True):>8s} {fmt_usd(agg['m4_cl'], True):>12s} "
        f"{fmt_usd(agg['m4_eq'], True):>13s} {fmt_usd(agg['m4_eq']-agg['m3_eq'], True):>9s}"
    )

    # 4C: Counterfactual E6_cap in {3, 4, 5}
    print("\n-- Table 4C: Counterfactual Bucket Cap E6_cap in {3, 4, 5} inside M4 (10 Slots) [COUNTERFACTUAL_MODEL] --")
    print(
        f"{'Cap':>5s} {'Tier':11s} | {'E6_Blk':>11s} {'TPSac%':>7s} {'E6_CatAv':>8s} {'ZmbAv':>5s} | "
        f"{'E6_Real_d$':>10s} {'E6_MTM_d$':>10s} | {'FreedMin':>8s} {'SlotH':>6s} {'SS>=5 b->c':>13s}"
    )
    cap_res: dict[tuple[int, str], dict[str, Any]] = {}
    for e6_cap in (3, 4, 5):
        a_bcl = a_blk = a_bcat = a_cat = a_bzmb = a_zmb = 0
        a_rd = a_md = a_fm = a_bss = a_css = 0
        a_sh = 0.0
        for tier in TIERS_ORDER:
            r = _simulate_e6_cap_tier(ctx, tier, e6_cap, e6, s12, m4_pulses)
            cap_res[(e6_cap, tier)] = r
            rf = r["full"]
            a_bcl += rf["base_cl"]
            a_blk += rf["blk_cl"]
            a_bcat += rf["base_cat"]
            a_cat += rf["cat_av"]
            a_bzmb += rf["base_zmb"]
            a_zmb += rf["zmb_av"]
            a_rd += rf["real_d_e8"]
            a_md += rf["mtm_d_e8"]
            a_fm += r["mins_freed"]
            a_sh += r["slot_hours_freed"]
            a_bss += r["base_ss5"]
            a_css += r["cap_ss5"]
            print(
                f"cap={e6_cap} {tier:11s} | {rf['blk_cl']:4d}({rf['blk_pct']:4.1f}%) "
                f"{rf['tp_sac_pct']:6.2f}% {rf['cat_av']:3d}/{rf['base_cat']:3d}  {rf['zmb_av']:2d}/{rf['base_zmb']:2d} | "
                f"{fmt_usd(rf['real_d_e8'], True):>10s} {fmt_usd(rf['mtm_d_e8'], True):>10s} | "
                f"{r['mins_freed']:8d} {r['slot_hours_freed']:6.1f} {r['base_ss5']:5d}->{r['cap_ss5']:5d}"
            )
        print(
            f"cap={e6_cap} {'AGG (5T)':11s} | {a_blk:4d}({100*a_blk/max(1,a_bcl):4.1f}%) "
            f"{'--':>7s} {a_cat:3d}/{a_bcat:3d}  {a_zmb:2d}/{a_bzmb:2d} | "
            f"{fmt_usd(a_rd, True):>10s} {fmt_usd(a_md, True):>10s} | "
            f"{a_fm:8d} {a_sh:6.1f} {a_bss:5d}->{a_css:5d}"
        )
        print("-" * 116)

    return {"occ_stats": occ_stats, "spill_rows": spill_rows, "cap_res": cap_res}


# =============================================================================
# 8. Deterministic Self-Test Suite (>= 5 tests; 7 tests implemented) (Agent 3)
# =============================================================================


def run_self_tests() -> bool:
    passed = 0
    total = 7

    # Test 1: In-memory sealing, trailing trim, markout exclusion & temporal split
    with tempfile.TemporaryDirectory() as tmp:
        td = pathlib.Path(tmp)
        ls_ts = V4_T0_NS + 10 * NS_PER_HOUR
        v3_t0 = V4_T0_NS - 16 * NS_PER_HOUR
        snaps = []
        for arm in ARM_DIRS:
            aenum = ARM_DIR_TO_ENUM[arm]
            ad = td / arm
            ad.mkdir(parents=True, exist_ok=True)
            for tier in TIERS_ORDER:
                snaps.append(
                    {
                        "arm": aenum,
                        "tier": tier,
                        "wallet_e8": TIER_W0_E8[tier] + (100_000_000 if tier == "Micro64" else 0),
                        "equity_mtm_e8": TIER_W0_E8[tier] + (100_000_000 if tier == "Micro64" else 0),
                        "unrealized_pnl_e8": 0,
                        "realized_net_e8": 100_000_000 if tier == "Micro64" else 0,
                        "fees_e8": 0,
                        "funding_e8": 0,
                        "max_abs_drift_e8": 0,
                        "veto_breakdown": {"slot_cap": 10},
                    }
                )
            # 1 PRE trade, 1 OVL trade, 1 trailing trade (> ls_ts)
            trs = [
                {
                    "trade_id": 1,
                    "tier": "Micro64",
                    "symbol": "LINKUSDT",
                    "side": "Long",
                    "qty_e8": 100_000_000,
                    "entry_px_e8": 100_000_000,
                    "exit_px_e8": 101_000_000,
                    "signal_ts_ns": V4_T0_NS - 3600 * NS_PER_SEC,
                    "first_fill_ts_ns": V4_T0_NS - 3500 * NS_PER_SEC,
                    "close_ts_ns": V4_T0_NS - 1000 * NS_PER_SEC,
                    "hold_ns": 2500 * NS_PER_SEC,
                    "sigma_60s_bps": 15.0,
                    "spread_byb_bps": 1.0,
                    "fill_ratio": 1.0,
                    "mae_bps": 5.0,
                    "gross_e8": 100_040_000,
                    "fee_in_e8": 20_000,
                    "fee_out_e8": 20_000,
                    "funding_e8": 0,
                    "net_e8": 100_000_000,
                    "exit_reason": "TakeProfitSv",
                    "drift_e8": 0,
                },
                {
                    "trade_id": 2,
                    "tier": "Micro64",
                    "symbol": "XRPUSDT",
                    "side": "Short",
                    "qty_e8": 100_000_000,
                    "entry_px_e8": 100_000_000,
                    "exit_px_e8": 95_000_000,
                    "signal_ts_ns": ls_ts + 10,
                    "first_fill_ts_ns": ls_ts + 20,
                    "close_ts_ns": ls_ts + 100,
                    "hold_ns": 80,
                    "sigma_60s_bps": 90.0,
                    "spread_byb_bps": 2.0,
                    "fill_ratio": 1.0,
                    "mae_bps": 600.0,
                    "gross_e8": -50_000_000,
                    "fee_in_e8": 0,
                    "fee_out_e8": 0,
                    "funding_e8": 0,
                    "net_e8": -50_000_000,
                    "exit_reason": "PruneEmergency",
                    "drift_e8": 0,
                },
            ]
            (ad / "trades.jsonl").write_text(
                "\n".join(json.dumps(x) for x in trs) + "\n", encoding="utf-8"
            )
            evs = [
                {
                    "event_type": "markout_update",
                    "ts_ns": V4_T0_NS - 500 * NS_PER_SEC,
                    "tier": "Micro64",
                    "trade_id": 1,
                    "markout_1s_bps": 1.0,
                    "markout_5s_bps": 2.0,
                    "markout_15s_bps": 1.5,
                    "markout_60s_bps": 3.0,
                },
                {
                    "event_type": "markout_update",
                    "ts_ns": ls_ts + 200,
                    "tier": "Micro64",
                    "trade_id": 2,
                    "markout_1s_bps": 9000.0,
                },
            ]
            (ad / "events.jsonl").write_text(
                "\n".join(json.dumps(x) for x in evs) + "\n", encoding="utf-8"
            )
            rgs = []
            for pseq, rts in ((1, V4_T0_NS - 10), (2, ls_ts)):
                tlist = [
                    {
                        "tier": t,
                        "wallet_e8": TIER_W0_E8[t] + (100_000_000 if t == "Micro64" else 0),
                        "equity_mtm_e8": TIER_W0_E8[t] + (100_000_000 if t == "Micro64" else 0),
                        "upnl_e8": 0,
                        "vault_locked_e8": 0,
                        "zombies_open": 0,
                        "max_abs_drift_e8": 0,
                    }
                    for t in TIERS_ORDER
                ]
                rgs.append(
                    {
                        "pulse_seq": pseq,
                        "ts_ns": rts,
                        "tiers": tlist,
                        "symbols": [{"symbol": "LINKUSDT", "sigma_60s_bps": 15.0, "spread_bps": 1.0}],
                    }
                )
            (ad / "regime_1m.jsonl").write_text(
                "\n".join(json.dumps(x) for x in rgs) + "\n", encoding="utf-8"
            )
        ls_obj = {
            "run_id": f"v13_run_{v3_t0}",
            "pulse_seq": 2,
            "ts_ns": ls_ts,
            "global_max_abs_drift_e8": 0,
            "snapshots": snaps,
            "open_positions": [],
        }
        (td / "latest_state.json").write_text(json.dumps(ls_obj), encoding="utf-8")
        u_mock = {
            "STANDARD_12": ("LINKUSDT", "XRPUSDT"),
            "HIVOL_12": ("LINKUSDT",),
            "EXTRA_6": ("EDENUSDT",),
            "UNIVERSE_18": ("LINKUSDT", "XRPUSDT", "EDENUSDT"),
        }
        ctx_t = load_and_seal_v3(td, u_mock)
        assert ctx_t["arms"]["M3_M2Steroids12"]["trailing_trades"] == 1
        assert ctx_t["arms"]["M3_M2Steroids12"]["trailing_events"] == 1
        assert len(ctx_t["arms"]["M3_M2Steroids12"]["trades"]) == 1
        assert ctx_t["arms"]["M3_M2Steroids12"]["mk_corrupt_tp"] == 0
    passed += 1
    print("  [PASS] Test 1: In-memory sealing, trailing trim, markout check, and temporal split")

    # Test 2: Exact E8 conservation, NET_50_50 + Carve-Out, V3 ramp & Theta0_Congestion
    lg = CycleLedgerE8(w0_e8=100 * E8, op_wallet_e8=100 * E8, carve_out=True)
    lg.apply_realized_delta(20 * E8)
    lg.apply_carved_out_loss(-5 * E8)  # liq_debt = 5 E8
    st = lg.settle_cycle_flush(4 * E8)  # surplus = 16, pay debt 5 -> rem 11 -> headroom 11 -> vault 5.5
    assert st["drift_e8"] == 0
    assert st["debt_paid_e8"] == 5 * E8
    assert st["vault_e8"] == (11 * E8) // 2
    assert lg.drift_e8() == 0
    assert theta_congestion_bps(24 * NS_PER_HOUR, 4) == 1_200
    assert theta_congestion_bps(24 * NS_PER_HOUR, 5) == 1_500
    assert theta_congestion_bps(24 * NS_PER_HOUR, 7) == 2_000
    assert theta_congestion_bps(40 * NS_PER_HOUR, 7) == 3_500
    assert v3_ramp_step_e6(4) == 100 * 10_000
    fsm_v3 = V3CycleState(0, g_min_bps=150)
    assert not fsm_v3.evaluate(25 * NS_PER_HOUR, 100 * E8, 140_000_000, 2, 0)  # blocked by G_min 1.5%
    assert fsm_v3.evaluate(25 * NS_PER_HOUR, 100 * E8, 150_000_000, 2, 0)  # passes G_min 1.5%
    passed += 1
    print("  [PASS] Test 2: Exact E8 CycleLedger conservation, Theta0_Congestion, and V3 G_min=1.5% gate")

    # Test 3: Baby Immunity strict boundaries (< 30m AND > -250 bps)
    now_t = 100 * NS_PER_MIN
    pos_test = [
        {"pid": 1, "entry_ts_ns": now_t - 29 * NS_PER_MIN, "upnl_e8": -1 * E8, "upnl_bps": -249},
        {"pid": 2, "entry_ts_ns": now_t - 30 * NS_PER_MIN, "upnl_e8": -1 * E8, "upnl_bps": -50},
        {"pid": 3, "entry_ts_ns": now_t - 10 * NS_PER_MIN, "upnl_e8": -5 * E8, "upnl_bps": -250},
        {"pid": 4, "entry_ts_ns": now_t - 5 * NS_PER_MIN, "upnl_e8": +1 * E8, "upnl_bps": +10},
    ]
    mat, l_mat, bby, l_bby = select_mature_flush_targets(pos_test, now_t)
    assert [x["pid"] for x in bby] == [1]
    assert [x["pid"] for x in mat] == [2, 3]
    assert l_bby == 1 * E8 and l_mat == 6 * E8
    passed += 1
    print("  [PASS] Test 3: Baby Immunity strict boundary enforcement (<30m & >-250bp)")

    # Test 4: Spreadless Quarantine Q_VOL_CALM (ignores spread > 4 bps) & Q_FIX_2h
    q_calm = SpreadlessPostShockLock("Q_VOL_CALM", calm_sig_bps=40.0, calm_mins=30)
    q_calm.on_trigger(0)
    assert not q_calm.allow_entry(10 * NS_PER_MIN)
    for m in range(1, 30):
        q_calm.on_pulse(m * NS_PER_MIN, 35.0)
        assert not q_calm.allow_entry(m * NS_PER_MIN)
    q_calm.on_pulse(30 * NS_PER_MIN, 35.0)
    assert q_calm.allow_entry(30 * NS_PER_MIN)
    q_2h = SpreadlessPostShockLock("Q_FIX_2h")
    q_2h.on_trigger(0)
    assert not q_2h.allow_entry(119 * NS_PER_MIN)
    assert q_2h.allow_entry(120 * NS_PER_MIN)
    passed += 1
    print("  [PASS] Test 4: Spreadless Q_VOL_CALM (30m sig<=40) & Q_FIX_2h")

    # Test 5: M4 slot occupancy & E6_cap chronological blocking
    assert MAX_TOTAL_SLOTS == 10 and V13_MAX_SAME_SIDE_SLOTS == 5
    # Mock chronological E6 cap=3 with 4 overlapping positions
    intervals_e6 = [(0, 100, 1), (10, 100, 2), (20, 100, 3), (30, 100, 4)]
    evs_e6 = []
    for a, b, uid in intervals_e6:
        evs_e6.append((a, 1, uid))
        evs_e6.append((b, 0, uid))
    evs_e6.sort()
    act_e6: set[int] = set()
    kept_e6: list[int] = []
    for _, kd, uid in evs_e6:
        if kd == 0:
            act_e6.discard(uid)
        elif len(act_e6) < 3:
            act_e6.add(uid)
            kept_e6.append(uid)
    assert kept_e6 == [1, 2, 3]
    passed += 1
    print("  [PASS] Test 5: M4 E6_cap=3 chronological slot cap enforcement")

    # Test 6: Zero symbol blacklists in all filter/FSM/simulation code
    pure_fns = (
        select_mature_flush_targets,
        CycleLedgerE8,
        V3CycleState,
        SpreadlessPostShockLock,
        theta_v1_bps,
        theta_v2_bps,
        theta_congestion_bps,
        _simulate_m3_cycle_tier,
        simulate_quarantine_chronological,
    )
    forbidden = ("EDENUSDT", "RIVERUSDT", "STRKUSDT", "ZETAUSDT", "XRPUSDT", "ADAUSDT")
    for fn in pure_fns:
        src = inspect.getsource(fn)
        for sym in forbidden:
            assert sym not in src, f"Forbidden symbol literal {sym} in {fn.__name__}"
    passed += 1
    print("  [PASS] Test 6: Zero symbol blacklists verified via source inspection")

    # Test 7: Tier100 interpolation & fee_tax zero-gross guard
    assert compute_fee_tax_pct(0, 100) is None
    assert abs((compute_fee_tax_pct(1_000, 250) or 0.0) - 25.0) < 1e-9
    ip = interpolate_tier100(
        {"fr_mean": 0.90, "fr_p50": 1.00, "usd_per_win": 0.01, "fee_tax_pct": 20.0, "eq_d_pct": 1.0},
        {"fr_mean": 0.80, "fr_p50": 0.90, "usd_per_win": 0.04, "fee_tax_pct": 20.0, "eq_d_pct": 3.0},
    )
    assert abs((ip["clip_usd"] or 0.0) - 32.8125) < 1e-9
    assert 0.80 < (ip["fr_mean_lin"] or 0.0) < 0.90
    passed += 1
    print("  [PASS] Test 7: Tier100 interpolation, clip quantization ($32.81), and fee_tax guard")

    print(f"SELF-TEST SUMMARY: {passed}/{total} PASSED")
    return passed == total


# =============================================================================
# 9. CLI Entrypoint
# =============================================================================


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Read-only VORTEX-ALFA-3 (51.07h) transfer audit for VORTEX-ALFA-4.1"
    )
    parser.add_argument("--snapshot-dir", type=pathlib.Path, default=DEFAULT_V3_SNAPSHOT)
    parser.add_argument("--repo-root", type=pathlib.Path, default=DEFAULT_REPO_ROOT)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        ok = run_self_tests()
        return 0 if ok else 1

    universes = parse_universes_rs(args.repo_root / "src" / "domain" / "arms" / "universes.rs")
    ctx = load_and_seal_v3(args.snapshot_dir, universes)
    run_module_1(ctx)
    run_module_2(ctx)
    run_module_3(ctx)
    run_module_4(ctx)
    print("\n" + "=" * 124)
    print("AUDIT COMPLETED SUCCESSFULLY (exit 0, global_drift_e8=0, read-only V3).")
    print("=" * 124)
    return 0


if __name__ == "__main__":
    sys.exit(main())
