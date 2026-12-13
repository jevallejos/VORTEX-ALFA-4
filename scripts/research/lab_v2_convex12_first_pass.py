#!/usr/bin/env python3
"""Offline first-pass research lab for V2-Convex12 on VORTEX-ALFA-4 snapshots.

Pure Python 3.12 stdlib, zero network calls, zero mutations to productive code,
exact i128-style integer E8 accounting (drift_e8 == 0 asserted on every step),
and strict epistemic separation:
  - [EMPIRICAL_REAL 0..T_obs]: direct observations on downloaded vault files
  - [SYNTHETIC_CONTINUATION T_obs..72h]: deterministic & bootstrap projections
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import random
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

# =============================================================================
# Agent 1: Exact Integer E8 Domain (V1 / V2 / V2-Convex12 / CONCAVE_SQRT)
# =============================================================================

E8 = 100_000_000
BPS_DENOM = 10_000
NS_PER_SEC = 1_000_000_000
NS_PER_MIN = 60 * NS_PER_SEC
NS_PER_HOUR = 3_600 * NS_PER_SEC
I128_MAX = (1 << 127) - 1

ARMS_TARGET = ("M1_CycleV1", "M4_CycleV1")
DIR_TO_ENUM = {"M1_CycleV1": "M1CycleV1", "M4_CycleV1": "M4CycleV1"}
TIERS_ORDER = ("Micro64", "Tier500", "Control2000")
TIER_W0_E8 = {
    "Micro64": 64 * E8,
    "Tier500": 500 * E8,
    "Control2000": 2000 * E8,
}
# 5x isolated margin per full clip: 32.8125% / 5 = 6.5625% = 65_625 ppm of W_0.
FULL_CLIP_MARGIN_PPM = 65_625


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


def theta_v2_convex12_bps(
    elapsed_ns: int,
    n_red: int,
    t_lock_ns: int = 12 * NS_PER_HOUR,
    ramp_ns: int = 24 * NS_PER_HOUR,
    theta_0_bps: int = 1_000,
    theta_max_bps: int = 3_500,
    valve_40: bool = False,
    valve_time_ns: int = 48 * NS_PER_HOUR,
    valve_min_n_red: int = 6,
    valve_bps: int = 4_000,
) -> int | None:
    """Exact integer V2-Convex12 threshold in bps (zero float, zero powf)."""
    if elapsed_ns < t_lock_ns:
        return None
    delta = theta_max_bps - theta_0_bps
    if delta < 0 or ramp_ns <= 0:
        raise ValueError("Invalid theta bounds or ramp_ns")
    dt_ns = elapsed_ns - t_lock_ns
    if dt_ns > ramp_ns:
        dt_ns = ramp_ns
    if dt_ns < 0:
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


def theta_v1_bps(elapsed_ns: int, theta_max_bps: int = 3_500) -> int | None:
    """Exact replica of src/domain/cycle_flush_types.rs::theta_v1_bps."""
    if elapsed_ns < 24 * NS_PER_HOUR:
        return None
    extra_h = (elapsed_ns // NS_PER_HOUR) - 36
    delta = 100 * extra_h if extra_h > 0 else 0
    val = 1_500 + delta
    return theta_max_bps if val > theta_max_bps else val


def theta_v2_bps(elapsed_ns: int, theta_max_bps: int = 3_500) -> int | None:
    """Exact replica of src/domain/cycle_flush_types.rs::theta_v2_bps."""
    if elapsed_ns < 24 * NS_PER_HOUR:
        return None
    extra_h = (elapsed_ns // NS_PER_HOUR) - 24
    delta = 100 * extra_h if extra_h > 0 else 0
    val = 1_000 + delta
    return theta_max_bps if val > theta_max_bps else val


def theta_concave_sqrt_bps(
    elapsed_ns: int,
    t_lock_ns: int = 12 * NS_PER_HOUR,
    ramp_ns: int = 24 * NS_PER_HOUR,
    theta_0_bps: int = 1_000,
    theta_max_bps: int = 3_500,
) -> int | None:
    """Negative control concave sqrt curve in exact integers via math.isqrt."""
    if elapsed_ns < t_lock_ns:
        return None
    delta = theta_max_bps - theta_0_bps
    dt_ns = elapsed_ns - t_lock_ns
    if dt_ns > ramp_ns:
        dt_ns = ramp_ns
    if dt_ns < 0:
        dt_ns = 0
    u_sqrt = math.isqrt((delta * delta * dt_ns) // ramp_ns)
    return theta_0_bps + u_sqrt


def g_min_e8(w_op_e8: int, g_min_bps: int) -> int:
    """Exact integer floor(W_op * g_min_bps / 10_000)."""
    if w_op_e8 <= 0:
        return I128_MAX
    return (w_op_e8 * g_min_bps) // BPS_DENOM


def ratio_bps_ceil(l_e8: int, g_e8: int) -> int | None:
    """Exact integer ceiling ratio ceil(L * 10_000 / G) in bps."""
    if g_e8 <= 0:
        return None
    if l_e8 <= 0:
        return 0
    return (l_e8 * BPS_DENOM + g_e8 - 1) // g_e8


def ratio_within_theta_bps(l_e8: int, g_e8: int, theta_bps: int) -> bool:
    """Exact cross-multiplied inequality L * 10_000 <= G * theta_bps."""
    if g_e8 <= 0 or theta_bps < 0:
        return False
    if l_e8 <= 0:
        return True
    return l_e8 * BPS_DENOM <= g_e8 * theta_bps


@dataclass
class CycleLedgerE8:
    """Exact integer E8 accounting ledger enforcing drift_e8 == 0 on every transition."""

    w0_e8: int
    op_wallet_e8: int
    vault_locked_e8: int
    cum_realized_net_e8: int
    cycle_g_e8: int
    liq_debt_e8: int
    carve_out: bool
    settlement_mode: str  # "GROSS_50" | "GROSS_50_HWM" | "NET_50_50"
    w_op_cycle_e8: int = 0

    def __post_init__(self) -> None:
        if self.w_op_cycle_e8 <= 0:
            self.w_op_cycle_e8 = max(self.w0_e8, self.op_wallet_e8)
        assert self.drift_e8() == 0, f"Initial drift non-zero: {self.drift_e8()}"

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
        if self.settlement_mode == "GROSS_50":
            vault = (g // 2) if g > 0 else 0
            compound = g - vault - cost_e8
        elif self.settlement_mode == "GROSS_50_HWM":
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
# Snapshot Loader (Streaming, Zero Network, Frozen --snapshot-dir Contract)
# =============================================================================


def resolve_vault_dir(snap_dir: pathlib.Path) -> pathlib.Path:
    sub = snap_dir / "vault_v4_168h"
    return sub if sub.is_dir() else snap_dir


def stream_jsonl(path: pathlib.Path, keep_fn: Any = None) -> tuple[list[dict[str, Any]], int, Counter[str]]:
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
    for arm in ARMS_TARGET:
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

    # Optional causal EDENUSDT price observations across Ref arms for Section A3 autopsy
    eden_obs: list[tuple[int, int, str]] = []
    for ref_arm in ("M1_Ref", "M4_Ref", "M1_CycleV1", "M4_CycleV1"):
        ref_dir = vault_dir / ref_arm
        if not ref_dir.is_dir():
            continue
        tr_ed, _, _ = stream_jsonl(
            ref_dir / "trades.jsonl", keep_fn=lambda o: o.get("symbol") == "EDENUSDT"
        )
        for t in tr_ed:
            eden_obs.append((int(t["first_fill_ts_ns"]), int(t["entry_px_e8"]), f"{ref_arm}:entry"))
            eden_obs.append((int(t["close_ts_ns"]), int(t["exit_px_e8"]), f"{ref_arm}:{t['exit_reason']}"))
        ev_ed, _, _ = stream_jsonl(
            ref_dir / "events.jsonl",
            keep_fn=lambda o: o.get("symbol") == "EDENUSDT"
            and o.get("event_type") in ("funding_settlement", "liquidation"),
        )
        for e in ev_ed:
            px = int(e.get("mark_price_e8") or e.get("mark_px_e8") or 0)
            if px > 0:
                eden_obs.append((int(e["ts_ns"]), px, f"{ref_arm}:{e['event_type']}"))
    eden_obs.sort(key=lambda x: x[0])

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
        "eden_obs": eden_obs,
        "t0_ns": t0_ns,
        "t_end_ns": t_end_ns,
        "obs_h": obs_h,
    }


# =============================================================================
# Helper: Exact E8 Ledger Initialization at Any Cutoff / Pulse State
# =============================================================================


def build_portfolio_timeline(
    arm_data: dict[str, Any], tier: str
) -> dict[str, Any]:
    """Extracts exact pulse-by-pulse E8 trajectory for one (arm, tier)."""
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
                "g_e8": g_e8,
                "g_carve_e8": g_carve_e8,
                "liq_cum_e8": liq_cum_e8,
                "l_red_e8": l_red_e8,
                "n_red": n_red,
                "r_bps": ratio_bps_ceil(l_red_e8, g_e8),
                "r_carve_bps": ratio_bps_ceil(l_red_e8, g_carve_e8),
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
    }


def make_ledger_at_pulse(
    w0_e8: int, pulse: dict[str, Any], carve_out: bool, settlement_mode: str
) -> CycleLedgerE8:
    """Reconstructs exact E8 CycleLedgerE8 from a real Cycle 0 pulse."""
    g_active = pulse["g_carve_e8"] if carve_out else pulse["g_e8"]
    liq_debt = pulse["liq_cum_e8"] if carve_out else 0
    # Cycle 0 has vault_locked == 0 and cum_realized == wallet - w0 == pulse["g_e8"]
    cum_real = pulse["wallet_e8"] - w0_e8
    assert cum_real == pulse["g_e8"], "Cycle 0 cum_realized parity mismatch"
    return CycleLedgerE8(
        w0_e8=w0_e8,
        op_wallet_e8=pulse["wallet_e8"],
        vault_locked_e8=0,
        cum_realized_net_e8=cum_real,
        cycle_g_e8=g_active,
        liq_debt_e8=liq_debt,
        carve_out=carve_out,
        settlement_mode=settlement_mode,
        w_op_cycle_e8=pulse["w_op_e8"],
    )


# =============================================================================
# Mathematical Verification Table (Exact Integer Curve Outputs)
# =============================================================================


def print_math_verification_table() -> None:
    print("\n" + "=" * 108)
    print("[MATH] EXACT INTEGER CURVE VERIFICATION TABLE (V1 / V2 / V2-Convex12 / CONCAVE_SQRT)")
    print("=" * 108)
    print(
        f"{'Hour':>6s} | {'V1':>7s} | {'V2':>7s} | {'Cvx12(N=3)':>10s} "
        f"{'Cvx12(N=6)':>10s} {'Cvx12(N=9)':>10s} | {'Vlv40(N=6)':>10s} | {'CONCAVE_SQRT':>12s}"
    )
    for h in (8, 12, 16, 18, 24, 30, 36, 48, 56):
        el = h * NS_PER_HOUR
        v1 = theta_v1_bps(el)
        v2 = theta_v2_bps(el)
        c3 = theta_v2_convex12_bps(el, 3, valve_40=False)
        c6 = theta_v2_convex12_bps(el, 6, valve_40=False)
        c9 = theta_v2_convex12_bps(el, 9, valve_40=False)
        v40 = theta_v2_convex12_bps(el, 6, valve_40=True)
        csq = theta_concave_sqrt_bps(el)
        print(
            f"{h:5d}h | {fmt_bps_pct(v1):>7s} | {fmt_bps_pct(v2):>7s} | "
            f"{fmt_bps_pct(c3):>10s} {fmt_bps_pct(c6):>10s} {fmt_bps_pct(c9):>10s} | "
            f"{fmt_bps_pct(v40):>10s} | {fmt_bps_pct(csq):>12s}"
        )


# =============================================================================
# Agent 2: Parte A — Empirical Real Audit (0..T_obs)
# =============================================================================


def run_part_a(data: dict[str, Any]) -> tuple[dict[tuple[str, str], dict[str, Any]], list[dict[str, Any]]]:
    obs_h = data["obs_h"]
    tag = f"[EMPIRICAL_REAL 0..{obs_h:.2f}h]"
    ls = data["latest_state"]

    print("\n" + "=" * 108)
    print(f"{tag} SECTION A1: SNAPSHOT INTEGRITY, E8 PARITY & MINUTE-BY-MINUTE RECONSTRUCTION")
    print("=" * 108)
    print(
        f"Snapshot dir     : {data['snap_dir'].as_posix()} | run_id={ls['run_id']}"
    )
    print(
        f"Window UTC       : {ts_utc(data['t0_ns'])} .. {ts_utc(data['t_end_ns'])} "
        f"({obs_h:.4f}h, pulse_seq={ls['pulse_seq']}, events={ls['events_processed']:,}, "
        f"global_drift_e8={ls['global_max_abs_drift_e8']})"
    )

    timelines: dict[tuple[str, str], dict[str, Any]] = {}
    for arm in ARMS_TARGET:
        ad = data["arms"][arm]
        bad_tot = sum(ad["bad"].values())
        max_tr_drift = max((abs(int(t["drift_e8"])) for t in ad["trades"]), default=0)
        assert bad_tot == 0 and max_tr_drift == 0
        print(
            f"  {arm:10s}: pulses={len(ad['regime'])} trades={len(ad['trades'])} "
            f"bad_lines={bad_tot} max_trade_drift_e8={max_tr_drift} "
            f"events={dict(ad['ev_counts'])}"
        )
        for tier in TIERS_ORDER:
            tl = build_portfolio_timeline(ad, tier)
            timelines[(arm, tier)] = tl
            last_p = tl["pulses"][-1]
            enum_arm = DIR_TO_ENUM[arm]
            op_red = [
                p
                for p in ls["open_positions"]
                if p["arm"] == enum_arm and p["tier"] == tier and int(p["upnl_e8"]) < 0
            ]
            sum_red_e8 = sum(-int(p["upnl_e8"]) for p in op_red)
            assert sum_red_e8 == last_p["l_red_e8"], "L_red vs open_positions mismatch"
            assert tl["max_gw_diff_e8"] == 0

    print("\n-- Table A1: Minute-by-Minute State Milestones & Minimum Ratios (E8 Exact) --")
    print(
        f"{'Arm':10s} {'Tier':11s} | {'12h G':>8s} {'12h Lred':>8s} {'12h r%':>7s} | "
        f"{'End G':>8s} {'End Gc':>8s} {'End Lred':>8s} {'End r%':>7s} {'End rc%':>7s} "
        f"{'G/Wop':>6s} | {'min_r[12..end]':>15s} {'min_rc[12..end]':>16s}"
    )
    for arm in ARMS_TARGET:
        for tier in TIERS_ORDER:
            tl = timelines[(arm, tier)]
            pls = tl["pulses"]
            p12 = min(pls, key=lambda x: abs(x["elapsed_ns"] - 12 * NS_PER_HOUR))
            pe = pls[-1]
            pls_12 = [p for p in pls if p["elapsed_ns"] >= 12 * NS_PER_HOUR]
            min_r = min(
                (p for p in pls_12 if p["r_bps"] is not None),
                key=lambda p: p["r_bps"],
            )
            min_rc = min(
                (p for p in pls_12 if p["r_carve_bps"] is not None),
                key=lambda p: p["r_carve_bps"],
            )
            g_wop_bps = (pe["g_e8"] * BPS_DENOM) // pe["w_op_e8"]
            print(
                f"{arm:10s} {tier:11s} | {fmt_usd(p12['g_e8'], True):>8s} {fmt_usd(p12['l_red_e8']):>8s} "
                f"{fmt_bps_pct(p12['r_bps']):>7s} | {fmt_usd(pe['g_e8'], True):>8s} "
                f"{fmt_usd(pe['g_carve_e8'], True):>8s} {fmt_usd(pe['l_red_e8']):>8s} "
                f"{fmt_bps_pct(pe['r_bps']):>7s} {fmt_bps_pct(pe['r_carve_bps']):>7s} "
                f"{fmt_bps_pct(g_wop_bps):>6s} | "
                f"{fmt_bps_pct(min_r['r_bps']):>7s}@{min_r['elapsed_ns']/NS_PER_HOUR:4.2f}h "
                f"{fmt_bps_pct(min_rc['r_carve_bps']):>7s}@{min_rc['elapsed_ns']/NS_PER_HOUR:4.2f}h"
            )

    # -------------------------------------------------------------------------
    # Section A2: Parameter Sweep on Real 0..T_obs Window
    # -------------------------------------------------------------------------
    print("\n" + "=" * 108)
    print(f"{tag} SECTION A2: PARAMETER SWEEP (T_lock x G_min x theta_0 x Carve-Out)")
    print("=" * 108)
    t_locks = (8, 12, 14, 15, 24)
    g_mins = (100, 250, 400)
    theta_0s = (800, 1000, 1200, 1500)
    carve_opts = (False, True)

    triggered_runs: list[dict[str, Any]] = []
    best_gap_by_cell: dict[tuple[str, str, int, bool, int, int], tuple[int, float]] = {}

    for arm in ARMS_TARGET:
        for tier in TIERS_ORDER:
            tl = timelines[(arm, tier)]
            pls = tl["pulses"]
            w0_e8 = tl["w0_e8"]
            for t_lock_h in t_locks:
                t_lock_ns = t_lock_h * NS_PER_HOUR
                for g_min_bps in g_mins:
                    for theta_0_bps in theta_0s:
                        for carve in carve_opts:
                            hit_pulse = None
                            hit_theta = None
                            min_gap_bps = 10**9
                            min_gap_h = -1.0
                            for p in pls:
                                el = p["elapsed_ns"]
                                th = theta_v2_convex12_bps(
                                    el,
                                    p["n_red"],
                                    t_lock_ns=t_lock_ns,
                                    ramp_ns=24 * NS_PER_HOUR,
                                    theta_0_bps=theta_0_bps,
                                    theta_max_bps=3_500,
                                    valve_40=False,
                                )
                                if th is None:
                                    continue
                                g_act = p["g_carve_e8"] if carve else p["g_e8"]
                                rb = p["r_carve_bps"] if carve else p["r_bps"]
                                g_req = g_min_e8(p["w_op_e8"], g_min_bps)
                                if g_act >= g_req and rb is not None:
                                    gap = rb - th
                                    if gap < min_gap_bps:
                                        min_gap_bps = gap
                                        min_gap_h = el / NS_PER_HOUR
                                    if ratio_within_theta_bps(p["l_red_e8"], g_act, th):
                                        hit_pulse = p
                                        hit_theta = th
                                        break
                            best_gap_by_cell[(arm, tier, t_lock_h, carve, theta_0_bps, g_min_bps)] = (
                                min_gap_bps,
                                min_gap_h,
                            )
                            if hit_pulse is not None and hit_theta is not None:
                                # Exact settlement in NET_50_50 and GROSS_50
                                l_net = make_ledger_at_pulse(w0_e8, hit_pulse, carve, "NET_50_50")
                                s_net = l_net.settle_cycle_flush(hit_pulse["l_red_e8"])
                                l_gr = make_ledger_at_pulse(w0_e8, hit_pulse, carve, "GROSS_50")
                                s_gr = l_gr.settle_cycle_flush(hit_pulse["l_red_e8"])
                                rb = hit_pulse["r_carve_bps"] if carve else hit_pulse["r_bps"]
                                triggered_runs.append(
                                    {
                                        "arm": arm,
                                        "tier": tier,
                                        "t_lock_h": t_lock_h,
                                        "g_min_bps": g_min_bps,
                                        "theta_0_bps": theta_0_bps,
                                        "carve": carve,
                                        "pulse_seq": hit_pulse["pulse_seq"],
                                        "ts_ns": hit_pulse["ts_ns"],
                                        "elapsed_h": hit_pulse["elapsed_ns"] / NS_PER_HOUR,
                                        "g_e8": hit_pulse["g_carve_e8"] if carve else hit_pulse["g_e8"],
                                        "l_red_e8": hit_pulse["l_red_e8"],
                                        "n_red": hit_pulse["n_red"],
                                        "r_bps": rb,
                                        "theta_bps": hit_theta,
                                        "net_vault_e8": s_net["vault_e8"],
                                        "net_comp_e8": s_net["compound_e8"],
                                        "net_debt_paid_e8": s_net["debt_paid_e8"],
                                        "net_op_after_e8": s_net["op_after_e8"],
                                        "gr_vault_e8": s_gr["vault_e8"],
                                        "gr_comp_e8": s_gr["compound_e8"],
                                    }
                                )

    total_combos = len(ARMS_TARGET) * len(TIERS_ORDER) * len(t_locks) * len(g_mins) * len(theta_0s) * len(carve_opts)
    print(
        f"Total sweep combinations: {total_combos} (6 portfolios x 120 configs) | "
        f"Triggered inside [0..{obs_h:.2f}h]: {len(triggered_runs)}"
    )
    print("\n-- Table A2a: ALL Triggered Parameter Combinations in [EMPIRICAL_REAL] --")
    print(
        f"{'Arm':10s} {'Tier':11s} {'Tlk':>3s} {'Gmn':>4s} {'th0':>4s} {'Crv':>3s} | "
        f"{'t_trig':>6s} {'p#':>3s} {'N':>2s} {'G_act':>7s} {'L_red':>6s} {'r%':>6s} {'th%':>6s} | "
        f"{'NET Vault':>9s} {'NET Comp':>9s} {'DebtPd':>7s} {'OpAfter':>8s} | {'GR50 Vlt':>8s} {'GR50 Cmp':>8s}"
    )
    for r in triggered_runs:
        print(
            f"{r['arm']:10s} {r['tier']:11s} {r['t_lock_h']:2d}h {fmt_bps_pct(r['g_min_bps']):>4s} "
            f"{fmt_bps_pct(r['theta_0_bps']):>4s} {'ON' if r['carve'] else 'OFF':>3s} | "
            f"{r['elapsed_h']:5.2f}h {r['pulse_seq']:3d} {r['n_red']:2d} "
            f"{fmt_usd(r['g_e8']):>7s} {fmt_usd(r['l_red_e8']):>6s} "
            f"{fmt_bps_pct(r['r_bps']):>6s} {fmt_bps_pct(r['theta_bps']):>6s} | "
            f"{fmt_usd(r['net_vault_e8']):>9s} {fmt_usd(r['net_comp_e8'], True):>9s} "
            f"{fmt_usd(r['net_debt_paid_e8']):>7s} {fmt_usd(r['net_op_after_e8']):>8s} | "
            f"{fmt_usd(r['gr_vault_e8']):>8s} {fmt_usd(r['gr_comp_e8'], True):>8s}"
        )

    print("\n-- Table A2b: Minimum Ratio-Minus-Theta Gap (bps) for Canonical G_min=1.0%, theta_0=10% & 15% --")
    print(
        f"{'Arm':10s} {'Tier':11s} {'Crv':>3s} | "
        f"{'T=8h th10':>13s} {'T=12h th10':>13s} {'T=14h th10':>13s} {'T=15h th10':>13s} | "
        f"{'T=8h th15':>13s} {'T=12h th15':>13s} {'T=14h th15':>13s}"
    )
    for arm in ARMS_TARGET:
        for tier in TIERS_ORDER:
            for carve in (False, True):
                cols = []
                for th0, tl_list in ((1000, (8, 12, 14, 15)), (1500, (8, 12, 14))):
                    for tlk in tl_list:
                        gap, gh = best_gap_by_cell[(arm, tier, tlk, carve, th0, 100)]
                        if gap >= 10**8:
                            cols.append(f"{'G<Gmin':>13s}")
                        elif gap <= 0:
                            cols.append(f"HIT({gap:+d})@{gh:4.1f}h"[:13].rjust(13))
                        else:
                            cols.append(f"{gap:+5d}bp@{gh:4.1f}h")
                print(
                    f"{arm:10s} {tier:11s} {'ON' if carve else 'OFF':>3s} | "
                    f"{cols[0]:>13s} {cols[1]:>13s} {cols[2]:>13s} {cols[3]:>13s} | "
                    f"{cols[4]:>13s} {cols[5]:>13s} {cols[6]:>13s}"
                )

    # -------------------------------------------------------------------------
    # Section A3: Surgical Proof #1 — EDENUSDT Long in M4_CycleV1 (12.00h..14.31h)
    # -------------------------------------------------------------------------
    print("\n" + "=" * 108)
    print(f"{tag} SECTION A3: SURGICAL PROOF #1 — EDENUSDT LONG IN M4_CycleV1 (12.00h -> 14.31h)")
    print("=" * 108)
    m4_liqs = [
        t
        for t in data["arms"]["M4_CycleV1"]["trades"]
        if t["symbol"] == "EDENUSDT" and t["side"] == "Long" and t["exit_reason"] == "IsolatedLiquidation"
    ]
    if not m4_liqs:
        print("  [SKIP] No EDENUSDT Long IsolatedLiquidation in M4_CycleV1 in this snapshot.")
    else:
        liq0 = m4_liqs[0]
        t0_ns = data["t0_ns"]
        open_h = (int(liq0["first_fill_ts_ns"]) - t0_ns) / NS_PER_HOUR
        close_h = (int(liq0["close_ts_ns"]) - t0_ns) / NS_PER_HOUR
        print(
            f"EDENUSDT Long open={open_h:.3f}h ({ts_utc(int(liq0['first_fill_ts_ns']))} UTC) "
            f"-> IsolatedLiquidation={close_h:.3f}h ({ts_utc(int(liq0['close_ts_ns']))} UTC)"
        )
        for t_l in m4_liqs:
            print(
                f"  Tier={t_l['tier']:11s} qty={int(t_l['qty_e8'])/E8:6.1f} "
                f"entry={int(t_l['entry_px_e8'])/E8:.5f} liq_px={int(t_l['exit_px_e8'])/E8:.5f} "
                f"net={fmt_usd(int(t_l['net_e8']), True)}"
            )
        print("  Causal EDENUSDT mark observations in 11.8h..14.4h:")
        seen_obs = set()
        for ts_o, px_o, src_o in data["eden_obs"]:
            h_o = (ts_o - t0_ns) / NS_PER_HOUR
            if 11.8 <= h_o <= 14.4:
                key = (round(h_o, 3), px_o, src_o)
                if key not in seen_obs:
                    seen_obs.add(key)
                    # Causal uPnL at that price for Control2000 (qty=610) & Micro64 (qty=195)
                    up_m = ((px_o - int(liq0["entry_px_e8"])) * int(m4_liqs[0]["qty_e8"])) // E8
                    up_c = ((px_o - int(liq0["entry_px_e8"])) * int(m4_liqs[-1]["qty_e8"])) // E8
                    print(
                        f"    h={h_o:6.3f} ({ts_hms(ts_o)}) px={px_o/E8:.5f} src={src_o:28s} "
                        f"uPnL_M64={fmt_usd(up_m, True)} uPnL_C2000={fmt_usd(up_c, True)}"
                    )

        print("\n-- Table A3: Pulse-by-Pulse V2-Convex12 Audit (12.00h .. 14.31h Pre-Liq + 14.35h Post-Liq) --")
        print(
            f"{'Tier':11s} | {'Min r% [12..14.31h)':>20s} {'th@Min_r':>9s} {'Gap':>9s} | "
            f"{'Max th [12..14.31)':>18s} {'Triggered?':>11s} {'Saved$':>8s} {'LiqLoss$':>9s} | "
            f"{'14.35h Crv=OFF':>15s} {'14.35h Crv=ON':>15s}"
        )
        for tier in TIERS_ORDER:
            tl = timelines[("M4_CycleV1", tier)]
            liq_loss = sum(-int(t["net_e8"]) for t in tl["liq_trades"])
            pre_pls = [
                p
                for p in tl["pulses"]
                if 12 * NS_PER_HOUR <= p["elapsed_ns"] < (int(liq0["close_ts_ns"]) - t0_ns)
            ]
            # Verify Carve-Out ON == OFF before first liquidation
            assert all(p["liq_cum_e8"] == 0 for p in pre_pls), "Unexpected prior liq in M4_CycleV1"
            min_p = min(pre_pls, key=lambda p: p["r_bps"] if p["r_bps"] is not None else 10**9)
            th_at_min = theta_v2_convex12_bps(min_p["elapsed_ns"], min_p["n_red"]) or 0
            max_th = max(
                (theta_v2_convex12_bps(p["elapsed_ns"], p["n_red"]) or 0) for p in pre_pls
            )
            trig_pre = any(
                p["g_e8"] >= g_min_e8(p["w_op_e8"], 100)
                and ratio_within_theta_bps(
                    p["l_red_e8"],
                    p["g_e8"],
                    theta_v2_convex12_bps(p["elapsed_ns"], p["n_red"]) or 0,
                )
                for p in pre_pls
            )
            post_p = min(tl["pulses"], key=lambda p: abs(p["elapsed_ns"] - int(14.35 * NS_PER_HOUR)))
            gap_bps = (min_p["r_bps"] or 0) - th_at_min
            print(
                f"{tier:11s} | {fmt_bps_pct(min_p['r_bps']):>7s}@{min_p['elapsed_ns']/NS_PER_HOUR:5.2f}h(N={min_p['n_red']}) "
                f"{fmt_bps_pct(th_at_min):>9s} {gap_bps:+7d}bp | "
                f"{fmt_bps_pct(max_th):>18s} {('YES' if trig_pre else 'NO (FALSADO)'):>11s} "
                f"{'$0.00':>8s} {fmt_usd(-liq_loss, True):>9s} | "
                f"r={fmt_bps_pct(post_p['r_bps']):>7s} rc={fmt_bps_pct(post_p['r_carve_bps']):>7s}"
            )

        # Print exact milestone trajectory 12.00..14.35h for M4_CycleV1
        print("\n  Selected M4_CycleV1 pulses (12.00h..14.35h) verifying V2-Convex12 theta vs r%:")
        for target_h in (12.00, 12.50, 12.90, 13.00, 13.30, 13.50, 14.00, 14.28, 14.35):
            row_parts = []
            for tier in TIERS_ORDER:
                tl = timelines[("M4_CycleV1", tier)]
                p = min(tl["pulses"], key=lambda x: abs(x["elapsed_ns"] - int(target_h * NS_PER_HOUR)))
                th = theta_v2_convex12_bps(p["elapsed_ns"], p["n_red"]) or 0
                row_parts.append(
                    f"{tier}: r={fmt_bps_pct(p['r_bps'])}, rc={fmt_bps_pct(p['r_carve_bps'])}, th={fmt_bps_pct(th)}(N={p['n_red']})"
                )
            p0 = min(timelines[("M4_CycleV1", "Micro64")]["pulses"], key=lambda x: abs(x["elapsed_ns"] - int(target_h * NS_PER_HOUR)))
            print(f"    p={p0['pulse_seq']:3d} h={p0['elapsed_ns']/NS_PER_HOUR:5.2f} | " + " | ".join(row_parts))

    # -------------------------------------------------------------------------
    # Section A4: Surgical Proof #2 — Baby Immunity (<30 min) & Counterfactuals
    # -------------------------------------------------------------------------
    print("\n" + "=" * 108)
    print(f"{tag} SECTION A4: SURGICAL PROOF #2 — <30 MIN BABY IMMUNITY & CLOSED-POSITION COUNTERFACTUAL")
    print("=" * 108)

    def eval_open_at_cut(arm: str, cut_ns: int) -> dict[str, Any]:
        enum_arm = DIR_TO_ENUM[arm]
        tr_arm = data["arms"][arm]["trades"]
        op_arm = [p for p in ls["open_positions"] if p["arm"] == enum_arm]
        # Verify open reconstruction at t_end matches latest_state
        buckets = {
            "lt30": {"tot": 0, "tp": 0, "stub": 0, "liq": 0, "open": 0, "tp_net_e8": 0, "other_net_e8": 0, "open_upnl_e8": 0},
            "ge30": {"tot": 0, "tp": 0, "stub": 0, "liq": 0, "open": 0, "tp_net_e8": 0, "other_net_e8": 0, "open_upnl_e8": 0},
        }
        fine_ages = Counter()
        fine_tp = Counter()
        for t in tr_arm:
            f_ts = int(t["first_fill_ts_ns"])
            c_ts = int(t["close_ts_ns"])
            if f_ts <= cut_ns < c_ts:
                age_ns = cut_ns - f_ts
                bkey = "lt30" if age_ns < 30 * NS_PER_MIN else "ge30"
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
                age_m = age_ns / NS_PER_MIN
                fb = "<15m" if age_m < 15 else ("15-30m" if age_m < 30 else ("30-60m" if age_m < 60 else ("1-4h" if age_m < 240 else ">=4h")))
                fine_ages[fb] += 1
                if er == "TakeProfitSv":
                    fine_tp[fb] += 1
        for p in op_arm:
            e_ts = int(p["entry_ts_ns"])
            if e_ts <= cut_ns:
                age_ns = cut_ns - e_ts
                bkey = "lt30" if age_ns < 30 * NS_PER_MIN else "ge30"
                b = buckets[bkey]
                b["tot"] += 1
                b["open"] += 1
                b["open_upnl_e8"] += int(p["upnl_e8"])
                age_m = age_ns / NS_PER_MIN
                fb = "<15m" if age_m < 15 else ("15-30m" if age_m < 30 else ("30-60m" if age_m < 60 else ("1-4h" if age_m < 240 else ">=4h")))
                fine_ages[fb] += 1
        return {"buckets": buckets, "fine_ages": fine_ages, "fine_tp": fine_tp}

    # Verify exact reconstruction at t_end == latest_state
    for arm in ARMS_TARGET:
        chk = eval_open_at_cut(arm, data["t_end_ns"])
        tot_at_end = chk["buckets"]["lt30"]["tot"] + chk["buckets"]["ge30"]["tot"]
        expected_end = sum(1 for p in ls["open_positions"] if p["arm"] == DIR_TO_ENUM[arm])
        assert tot_at_end == expected_end, f"Open reconstruction mismatch for {arm}: {tot_at_end} vs {expected_end}"

    # Gather cuts: fixed diagnostic cuts (8h, 12h, 15h) + unique triggered flush hours
    trig_hours = sorted({round(r["elapsed_h"], 4) for r in triggered_runs})
    diag_cuts = [8.0, 12.0, 15.0] + [h for h in trig_hours if all(abs(h - x) > 0.05 for x in (8.0, 12.0, 15.0))]
    print(
        f"Active open positions reconstructed at cuts (t_end check 100% matched). "
        f"Note: 15.0h cut has only {(obs_h - 15.0)*60:.0f}m observation left (right-censored)."
    )
    print("\n-- Table A4a: Baby (<30m) vs Adult (>=30m) Outcomes at Diagnostic & Triggered Flush Cuts --")
    print(
        f"{'Arm':10s} {'CutH':>6s} | "
        f"{'<30m (n/TP/Stb/Liq/Op | TP% | TP_Net$)':>40s} | "
        f"{'>=30m (n/TP/Stb/Liq/Op | TP% | TP_Net$)':>41s}"
    )
    for arm in ARMS_TARGET:
        for ch in diag_cuts:
            cut_ns = data["t0_ns"] + int(ch * NS_PER_HOUR)
            res = eval_open_at_cut(arm, cut_ns)
            lt = res["buckets"]["lt30"]
            ge = res["buckets"]["ge30"]
            lt_tp_pct = (100.0 * lt["tp"] / lt["tot"]) if lt["tot"] else 0.0
            ge_tp_pct = (100.0 * ge["tp"] / ge["tot"]) if ge["tot"] else 0.0
            s_lt = f"{lt['tot']:2d}/{lt['tp']:2d}/{lt['stub']:1d}/{lt['liq']:1d}/{lt['open']:2d} | {lt_tp_pct:5.1f}% | {fmt_usd(lt['tp_net_e8'], True):>8s}"
            s_ge = f"{ge['tot']:2d}/{ge['tp']:2d}/{ge['stub']:1d}/{ge['liq']:1d}/{ge['open']:2d} | {ge_tp_pct:5.1f}% | {fmt_usd(ge['tp_net_e8'], True):>8s}"
            lbl = f"{ch:5.2f}h"
            print(f"{arm:10s} {lbl:>6s} | {s_lt:>40s} | {s_ge:>41s}")

    # Pooled 30-min grid robustness across [8.0h .. 14.5h] (14 cuts with >= 1.16h future visibility)
    print("\n-- Table A4b: Pooled 30-Min Cut Audit [8.0h..14.5h] (14 cuts, >=70m observation remaining) --")
    print(
        f"{'Arm':10s} | {'<30m Tot':>8s} {'TP':>4s} {'Stb':>4s} {'Liq':>4s} {'Op':>4s} {'TP%':>6s} {'TP_Net$':>8s} | "
        f"{'>=30m Tot':>9s} {'TP':>4s} {'Stb':>4s} {'Liq':>4s} {'Op':>4s} {'TP%':>6s} {'TP_Net$':>8s} {'LiqNet$':>9s}"
    )
    for arm in ARMS_TARGET:
        agg = {
            "lt30": Counter(),
            "ge30": Counter(),
        }
        for half_i in range(16, 30):  # 8.0h to 14.5h
            cut_ns = data["t0_ns"] + half_i * 30 * NS_PER_MIN
            res = eval_open_at_cut(arm, cut_ns)
            for k in ("lt30", "ge30"):
                for fld, val in res["buckets"][k].items():
                    agg[k][fld] += val
        lt, ge = agg["lt30"], agg["ge30"]
        lt_tp_p = 100.0 * lt["tp"] / max(1, lt["tot"])
        ge_tp_p = 100.0 * ge["tp"] / max(1, ge["tot"])
        print(
            f"{arm:10s} | {lt['tot']:8d} {lt['tp']:4d} {lt['stub']:4d} {lt['liq']:4d} {lt['open']:4d} "
            f"{lt_tp_p:5.1f}% {fmt_usd(lt['tp_net_e8'], True):>8s} | "
            f"{ge['tot']:9d} {ge['tp']:4d} {ge['stub']:4d} {ge['liq']:4d} {ge['open']:4d} "
            f"{ge_tp_p:5.1f}% {fmt_usd(ge['tp_net_e8'], True):>8s} {fmt_usd(ge['other_net_e8'], True):>9s}"
        )

    return timelines, triggered_runs


# =============================================================================
# Agent 3: Parte B — Synthetic Continuation (T_obs -> 72h) & Theta_max Sweep
# =============================================================================


def extract_hourly_blocks(tl: dict[str, Any]) -> list[tuple[int, int, int, int]]:
    """Extracts the 15 empirical 1-hour E8 blocks (dg_noliq, dl_red, dn_red, liq_loss)."""
    pls = tl["pulses"]
    blocks: list[tuple[int, int, int, int]] = []
    prev_gc = 0
    prev_lr = 0
    prev_nr = 0
    prev_lq = 0
    for h in range(1, 16):
        target_ns = h * NS_PER_HOUR
        p = min(pls, key=lambda x: abs(x["elapsed_ns"] - target_ns))
        gc = p["g_carve_e8"]
        lr = p["l_red_e8"]
        nr = p["n_red"]
        lq = p["liq_cum_e8"]
        blocks.append((gc - prev_gc, lr - prev_lr, nr - prev_nr, lq - prev_lq))
        prev_gc, prev_lr, prev_nr, prev_lq = gc, lr, nr, lq
    return blocks


def build_deterministic_scenarios(
    dg_mean_e8: int, w0_e8: int
) -> dict[str, list[tuple[int, int, int, int, int]]]:
    """Builds 4 deterministic 1h-step scenarios from h=16..72 in exact E8.

    Tuple per hour step: (dg_e8, red_add_bps_of_dg, red_decay_bps, target_n_red, liq_loss_e8)
    """
    clip_liq_e8 = (w0_e8 * FULL_CLIP_MARGIN_PPM) // 1_000_000
    s1: list[tuple[int, int, int, int, int]] = []
    s2: list[tuple[int, int, int, int, int]] = []
    s3: list[tuple[int, int, int, int, int]] = []
    s4: list[tuple[int, int, int, int, int]] = []
    for h in range(16, 73):
        # S1_STEADY_REVERT: steady profit, mild red book (N=3), 0 new liqs
        s1.append((dg_mean_e8, 2_000, 500, 3, 0))
        # S2_CONGESTED_LIMBO: slower profit (75%), persistent high red book (N=8), 0 liqs
        s2.append(((dg_mean_e8 * 75) // 100, 3_800, 100, 8, 0))
        # S3_ONE_LIQ_PER_DAY: steady profit + 1 full-clip liquidation at h=24 and h=48
        lq3 = clip_liq_e8 if h in (24, 48) else 0
        s3.append((dg_mean_e8, 2_600, 300, 6, lq3))
        # S4_STRESS_REVERT_TRAP: stress spikes followed by strong TP reversion waves
        if 16 <= h <= 27:
            s4.append(((dg_mean_e8 * 60) // 100, 5_000, 0, 6, 0))
        elif 28 <= h <= 39:
            # Recovery wave: reds revert by 15%/h, feeding extra TP profit
            s4.append(((dg_mean_e8 * 120) // 100, 500, 1_500, 2, 0))
        elif 40 <= h <= 55:
            lq4 = clip_liq_e8 if h == 44 else 0
            s4.append(((dg_mean_e8 * 65) // 100, 4_200, 100, 7, lq4))
        else:
            s4.append(((dg_mean_e8 * 125) // 100, 500, 1_400, 2, 0))
    return {
        "S1_STEADY_REVERT": s1,
        "S2_CONGESTED_LIMBO": s2,
        "S3_ONE_LIQ_PER_DAY": s3,
        "S4_STRESS_REVERT_TRAP": s4,
    }


def eval_strategy_theta(
    curve_kind: str,
    elapsed_ns: int,
    n_red: int,
    theta_max_bps: int,
    valve_40: bool,
) -> tuple[int | None, int]:
    """Returns (theta_bps, cap_hours) for a strategy at elapsed_ns."""
    if curve_kind == "V1":
        return theta_v1_bps(elapsed_ns, theta_max_bps=theta_max_bps), 56
    if curve_kind == "V2":
        return theta_v2_bps(elapsed_ns, theta_max_bps=theta_max_bps), 49
    if curve_kind == "V2_CONVEX12":
        return (
            theta_v2_convex12_bps(
                elapsed_ns,
                n_red,
                t_lock_ns=12 * NS_PER_HOUR,
                ramp_ns=24 * NS_PER_HOUR,
                theta_0_bps=1_000,
                theta_max_bps=theta_max_bps,
                valve_40=valve_40,
                valve_time_ns=48 * NS_PER_HOUR,
                valve_min_n_red=6,
                valve_bps=4_000,
            ),
            36,
        )
    if curve_kind == "CONCAVE_SQRT":
        return (
            theta_concave_sqrt_bps(
                elapsed_ns,
                t_lock_ns=12 * NS_PER_HOUR,
                ramp_ns=24 * NS_PER_HOUR,
                theta_0_bps=1_000,
                theta_max_bps=theta_max_bps,
            ),
            36,
        )
    raise ValueError(f"Unknown curve_kind: {curve_kind}")


def simulate_to_72h(
    tl: dict[str, Any],
    curve_kind: str,
    settlement_mode: str,
    carve_out: bool,
    theta_max_bps: int,
    valve_40: bool,
    mode: str,
    det_steps: list[tuple[int, int, int, int, int]] | None = None,
    boot_blocks: list[tuple[int, int, int, int]] | None = None,
    slip_r_bps: int = 0,
) -> dict[str, int]:
    """Exact integer E8 simulation from pulse_seq=940 (15.67h) to 72.00h."""
    last_p = tl["pulses"][-1]
    w0_e8 = tl["w0_e8"]
    ledger = make_ledger_at_pulse(w0_e8, last_p, carve_out, settlement_mode)
    l_red_e8 = last_p["l_red_e8"]
    n_red = last_p["n_red"]
    cycle_start_ns = tl["t0_ns"]
    t_end_72h_ns = tl["t0_ns"] + 72 * NS_PER_HOUR

    cycles_completed = 0
    first_flush_ns: int | None = None
    limbo_hours = 0
    sum_r_paid_bps = 0
    hours_under_w0 = 0
    min_op_wallet_e8 = ledger.op_wallet_e8
    neg_compound_cnt = 0

    def try_flush(ts_ns: int) -> None:
        nonlocal l_red_e8, n_red, cycle_start_ns, cycles_completed
        nonlocal first_flush_ns, sum_r_paid_bps, neg_compound_cnt, min_op_wallet_e8
        el_ns = ts_ns - cycle_start_ns
        th, _ = eval_strategy_theta(curve_kind, el_ns, n_red, theta_max_bps, valve_40)
        if th is None:
            return
        g_req = g_min_e8(ledger.w_op_cycle_e8, 100)
        if ledger.cycle_g_e8 >= g_req and ratio_within_theta_bps(l_red_e8, ledger.cycle_g_e8, th):
            rb = ratio_bps_ceil(l_red_e8, ledger.cycle_g_e8) or 0
            extra_slip_e8 = (ledger.cycle_g_e8 * slip_r_bps) // BPS_DENOM if slip_r_bps > 0 else 0
            cost_e8 = l_red_e8 + extra_slip_e8
            st = ledger.settle_cycle_flush(cost_e8)
            cycles_completed += 1
            if first_flush_ns is None:
                first_flush_ns = ts_ns - tl["t0_ns"]
            sum_r_paid_bps += rb + slip_r_bps
            neg_compound_cnt += st["neg_compound"]
            if ledger.op_wallet_e8 < min_op_wallet_e8:
                min_op_wallet_e8 = ledger.op_wallet_e8
            l_red_e8 = 0
            n_red = 0
            cycle_start_ns = ts_ns

    # Evaluate once at the empirical boundary t_obs (last_p["ts_ns"])
    try_flush(last_p["ts_ns"])

    step_idx = 0
    for h in range(16, 73):
        ts_ns = tl["t0_ns"] + h * NS_PER_HOUR
        if ts_ns > t_end_72h_ns:
            break
        if mode == "DET":
            assert det_steps is not None
            dg_e8, red_add_bps, red_dec_bps, tgt_n, lq_e8 = det_steps[step_idx]
            ledger.apply_realized_delta(dg_e8)
            if lq_e8 > 0:
                ledger.apply_liquidation(-lq_e8)
                l_red_e8 = max(0, l_red_e8 - lq_e8 // 2)
            # Reversion feedback: reverted reds add partial TP recovery in S4
            dec_e8 = (l_red_e8 * red_dec_bps) // BPS_DENOM
            if red_dec_bps >= 1_000 and dec_e8 > 0:
                # Portion of recovered drawdown turns into realized TP gain
                ledger.apply_realized_delta(dec_e8 // 4)
            add_e8 = (max(0, dg_e8) * red_add_bps) // BPS_DENOM
            l_red_e8 = max(0, l_red_e8 - dec_e8 + add_e8)
            n_red = tgt_n if l_red_e8 > 0 else 0
        else:
            assert boot_blocks is not None
            dg_e8, dl_e8, dn_red, lq_e8 = boot_blocks[step_idx]
            ledger.apply_realized_delta(dg_e8)
            if lq_e8 > 0:
                ledger.apply_liquidation(-lq_e8)
            l_red_e8 = max(0, l_red_e8 + dl_e8)
            if l_red_e8 > 0:
                n_red = max(1, min(18, n_red + dn_red))
            else:
                n_red = 0
        step_idx += 1

        if ledger.op_wallet_e8 < w0_e8:
            hours_under_w0 += 1
        if ledger.op_wallet_e8 < min_op_wallet_e8:
            min_op_wallet_e8 = ledger.op_wallet_e8

        el_before = ts_ns - cycle_start_ns
        _, cap_h = eval_strategy_theta(curve_kind, el_before, n_red, theta_max_bps, valve_40)
        try_flush(ts_ns)
        # Limbo check: after flush attempt, if still in cycle >= cap_h with unpaid reds above cap
        if (ts_ns - cycle_start_ns) >= cap_h * NS_PER_HOUR and l_red_e8 > 0:
            if not ratio_within_theta_bps(l_red_e8, ledger.cycle_g_e8, theta_max_bps):
                limbo_hours += 1

    e_total_mtm_e8 = ledger.op_wallet_e8 + ledger.vault_locked_e8 - l_red_e8
    assert ledger.drift_e8() == 0
    return {
        "cycles_completed": cycles_completed,
        "first_flush_min": (first_flush_ns // NS_PER_MIN) if first_flush_ns is not None else -1,
        "limbo_hours": limbo_hours,
        "sum_r_paid_bps": sum_r_paid_bps,
        "vault_locked_e8": ledger.vault_locked_e8,
        "op_wallet_e8": ledger.op_wallet_e8,
        "e_total_mtm_e8": e_total_mtm_e8,
        "l_red_end_e8": l_red_e8,
        "liq_debt_end_e8": ledger.liq_debt_e8,
        "hours_under_w0": hours_under_w0,
        "decap": 1 if (ledger.op_wallet_e8 < w0_e8 or min_op_wallet_e8 < w0_e8) else 0,
        "neg_compound_cnt": neg_compound_cnt,
        "drift_e8": ledger.drift_e8(),
    }


def run_part_b(data: dict[str, Any], timelines: dict[tuple[str, str], dict[str, Any]]) -> None:
    obs_h = data["obs_h"]
    print("\n" + "=" * 108)
    print(f"[SYNTHETIC_CONTINUATION {obs_h:.2f}..72.00h] WARNING: MODEL PROJECTION, NOT REAL OOS EVIDENCE")
    print("=" * 108)
    if obs_h >= 72.0:
        print("  Snapshot already covers >= 72h empirically; synthetic continuation skipped.")
        return

    strategies = [
        ("V1 (24-56h, GROSS_50)", "V1", "GROSS_50", False, 3_500, False),
        ("V1 (24-56h, GROSS_50_HWM)", "V1", "GROSS_50_HWM", False, 3_500, False),
        ("V2 (24-49h, GROSS_50)", "V2", "GROSS_50", False, 3_500, False),
        ("V2 (24-49h, GROSS_50_HWM)", "V2", "GROSS_50_HWM", False, 3_500, False),
        ("V2-Cvx12 (NET_50_50)", "V2_CONVEX12", "NET_50_50", False, 3_500, False),
        ("V2-Cvx12+Vlv40 (NET_50_50)", "V2_CONVEX12", "NET_50_50", False, 3_500, True),
        ("V2-Cvx12+Crv (NET_50_50)", "V2_CONVEX12", "NET_50_50", True, 3_500, False),
        ("V2-Cvx12+Crv+Vlv40(NET)", "V2_CONVEX12", "NET_50_50", True, 3_500, True),
        ("CONCAVE_SQRT [NEG_CTRL]", "CONCAVE_SQRT", "NET_50_50", True, 3_500, False),
    ]

    # Pre-generate 200 paired block-bootstrap paths per portfolio (seed=42)
    n_boot = 200
    n_steps = 72 - 15  # hours 16..72 = 57 steps
    rng = random.Random(42)
    boot_emp_paths: dict[tuple[str, str], list[list[tuple[int, int, int, int]]]] = {}
    boot_noliq_paths: dict[tuple[str, str], list[list[tuple[int, int, int, int]]]] = {}
    det_scen_map: dict[tuple[str, str], dict[str, list[tuple[int, int, int, int, int]]]] = {}

    for arm in ARMS_TARGET:
        for tier in TIERS_ORDER:
            tl = timelines[(arm, tier)]
            blocks_all = extract_hourly_blocks(tl)
            blocks_noliq = [b for b in blocks_all if b[3] == 0]
            dg_mean = sum(b[0] for b in blocks_all) // len(blocks_all)
            det_scen_map[(arm, tier)] = build_deterministic_scenarios(dg_mean, tl["w0_e8"])
            boot_emp_paths[(arm, tier)] = [
                [blocks_all[rng.randrange(len(blocks_all))] for _ in range(n_steps)]
                for _ in range(n_boot)
            ]
            boot_noliq_paths[(arm, tier)] = [
                [blocks_noliq[rng.randrange(len(blocks_noliq))] for _ in range(n_steps)]
                for _ in range(n_boot)
            ]

    # 1. Aggregated 6-portfolio sum across 4 Deterministic Scenarios + 200 Bootstrap paths
    print("\n-- Table B1: Strategy Comparison (Sum of All 6 Portfolios: M1+M4 x Micro64/Tier500/Control2000) --")
    print(
        f"{'Scenario / Suite':22s} {'Strategy':27s} | {'Cyc':>5s} {'t1st':>6s} {'LmbH':>5s} {'avgR%':>6s} | "
        f"{'Vault$':>9s} {'OpWal$':>10s} {'E_MTM$':>10s} {'Days<W0':>7s} {'Decap%':>6s}"
    )

    def summarize_suite(suite_name: str, is_boot: bool, boot_dict: Any = None, scen_name: str = "") -> None:
        for s_lbl, c_kind, smode, carve, th_max, v40 in strategies:
            cyc_acc = 0
            first_hs: list[float] = []
            lmb_acc = 0
            sum_r_acc = 0
            sum_cyc_for_r = 0
            vlt_acc = 0
            op_acc = 0
            mtm_acc = 0
            days_u_acc = 0
            decap_port_runs = 0
            total_port_runs = 0
            runs = n_boot if is_boot else 1
            for r_i in range(runs):
                for arm in ARMS_TARGET:
                    for tier in TIERS_ORDER:
                        tl = timelines[(arm, tier)]
                        if is_boot:
                            out = simulate_to_72h(
                                tl, c_kind, smode, carve, th_max, v40, "BOOT",
                                boot_blocks=boot_dict[(arm, tier)][r_i],
                            )
                        else:
                            out = simulate_to_72h(
                                tl, c_kind, smode, carve, th_max, v40, "DET",
                                det_steps=det_scen_map[(arm, tier)][scen_name],
                            )
                        total_port_runs += 1
                        cyc_acc += out["cycles_completed"]
                        if out["first_flush_min"] >= 0:
                            first_hs.append(out["first_flush_min"] / 60.0)
                        lmb_acc += out["limbo_hours"]
                        sum_r_acc += out["sum_r_paid_bps"]
                        sum_cyc_for_r += out["cycles_completed"]
                        vlt_acc += out["vault_locked_e8"]
                        op_acc += out["op_wallet_e8"]
                        mtm_acc += out["e_total_mtm_e8"]
                        days_u_acc += out["hours_under_w0"]
                        decap_port_runs += out["decap"]
            div = float(runs)
            avg_cyc = cyc_acc / div
            avg_t1 = (sum(first_hs) / len(first_hs)) if first_hs else -1.0
            t1_s = f"{avg_t1:5.1f}h" if avg_t1 >= 0 else "  NONE"
            avg_lmb = lmb_acc / div
            avg_r_pct = (sum_r_acc / max(1, sum_cyc_for_r)) / 100.0
            days_w0 = (days_u_acc / div) / 24.0
            decap_pct = 100.0 * decap_port_runs / total_port_runs
            print(
                f"{suite_name:22s} {s_lbl:27s} | {avg_cyc:5.1f} {t1_s:>6s} {avg_lmb:5.1f} {avg_r_pct:5.2f}% | "
                f"{fmt_usd(int(vlt_acc // runs)):>9s} {fmt_usd(int(op_acc // runs)):>10s} "
                f"{fmt_usd(int(mtm_acc // runs)):>10s} {days_w0:7.2f} {decap_pct:5.1f}%"
            )
        print("-" * 108)

    for sc in ("S1_STEADY_REVERT", "S2_CONGESTED_LIMBO", "S3_ONE_LIQ_PER_DAY", "S4_STRESS_REVERT_TRAP"):
        summarize_suite(sc, False, scen_name=sc)
    summarize_suite("BOOT_EMP_200 (w/Liq)", True, boot_dict=boot_emp_paths)
    summarize_suite("BOOT_NOLIQ_200 (0Liq)", True, boot_dict=boot_noliq_paths)

    # 2. Per-Portfolio Breakdown for BOOT_EMP_200 (seed=42)
    print("\n-- Table B2: Per-Portfolio Breakdown in BOOT_EMP_200 (Mean over 200 Paths, seed=42) --")
    key_strats = [
        ("V2 (GROSS_50_HWM)", "V2", "GROSS_50_HWM", False, 3_500, False),
        ("V2-Cvx12 (NET)", "V2_CONVEX12", "NET_50_50", False, 3_500, False),
        ("V2-Cvx12+Crv (NET)", "V2_CONVEX12", "NET_50_50", True, 3_500, False),
        ("V2-Cvx12+Crv+V40", "V2_CONVEX12", "NET_50_50", True, 3_500, True),
    ]
    print(
        f"{'Arm':10s} {'Tier':11s} {'Strategy':19s} | {'Cyc':>4s} {'t1st':>6s} {'LmbH':>5s} {'avgR%':>6s} | "
        f"{'Vault$':>8s} {'OpWal$':>9s} {'E_MTM$':>9s} {'Days<W0':>7s} {'Decap%':>6s}"
    )
    for arm in ARMS_TARGET:
        for tier in TIERS_ORDER:
            tl = timelines[(arm, tier)]
            paths = boot_emp_paths[(arm, tier)]
            for s_lbl, c_kind, smode, carve, th_max, v40 in key_strats:
                outs = [
                    simulate_to_72h(tl, c_kind, smode, carve, th_max, v40, "BOOT", boot_blocks=p)
                    for p in paths
                ]
                cyc = sum(o["cycles_completed"] for o in outs) / n_boot
                fhs = [o["first_flush_min"] / 60.0 for o in outs if o["first_flush_min"] >= 0]
                t1_s = f"{sum(fhs)/len(fhs):5.1f}h" if fhs else "  NONE"
                lmb = sum(o["limbo_hours"] for o in outs) / n_boot
                sr = sum(o["sum_r_paid_bps"] for o in outs)
                sc = sum(o["cycles_completed"] for o in outs)
                avg_r = (sr / max(1, sc)) / 100.0
                vlt = sum(o["vault_locked_e8"] for o in outs) // n_boot
                opw = sum(o["op_wallet_e8"] for o in outs) // n_boot
                mtm = sum(o["e_total_mtm_e8"] for o in outs) // n_boot
                dw0 = (sum(o["hours_under_w0"] for o in outs) / n_boot) / 24.0
                dcp = 100.0 * sum(o["decap"] for o in outs) / n_boot
                print(
                    f"{arm:10s} {tier:11s} {s_lbl:19s} | {cyc:4.1f} {t1_s:>6s} {lmb:5.1f} {avg_r:5.2f}% | "
                    f"{fmt_usd(vlt):>8s} {fmt_usd(opw):>9s} {fmt_usd(mtm):>9s} {dw0:7.2f} {dcp:5.1f}%"
                )

    # 3. Ceiling Sensitivity Sweep theta_max in {25, 30, 35, 40, 45, 50}% (0 liq vs 1 liq/day + slippage)
    print("\n-- Table B3: Ceiling Band Sensitivity theta_max in {25%..50%} (V2-Convex12 + Carve-Out) --")
    print(
        f"{'Regime':24s} {'Settle':12s} {'thMax':>5s} | {'Cyc':>5s} {'LmbH':>5s} {'avgR%':>6s} | "
        f"{'Vault$':>9s} {'OpWal$':>10s} {'E_MTM$':>10s} {'Days<W0':>7s} {'Decap%':>6s} {'NegCmp':>6s}"
    )
    regimes = [
        ("0_Liq (S2_CONGESTED)", "DET", "S2_CONGESTED_LIMBO", 0),
        ("0_Liq (BOOT_NOLIQ_200)", "BOOT_NOLIQ", "", 0),
        ("1_Liq/d (S3_ONE_LIQ)", "DET", "S3_ONE_LIQ_PER_DAY", 0),
        ("1_Liq/d +2%Slip (S3)", "DET", "S3_ONE_LIQ_PER_DAY", 200),
        ("BOOT_EMP +2%Slip", "BOOT_EMP", "", 200),
    ]
    for reg_lbl, r_kind, sc_name, slip in regimes:
        for smode in ("GROSS_50", "GROSS_50_HWM", "NET_50_50"):
            for th_max in (2_500, 3_000, 3_500, 4_000, 4_500, 5_000):
                runs = n_boot if r_kind.startswith("BOOT") else 1
                cyc_a = lmb_a = sr_a = sc_a = vlt_a = op_a = mtm_a = dw_a = dcp_a = ncmp_a = tot_pr = 0
                for ri in range(runs):
                    for arm in ARMS_TARGET:
                        for tier in TIERS_ORDER:
                            tl = timelines[(arm, tier)]
                            if r_kind == "DET":
                                out = simulate_to_72h(
                                    tl, "V2_CONVEX12", smode, True, th_max, False, "DET",
                                    det_steps=det_scen_map[(arm, tier)][sc_name], slip_r_bps=slip,
                                )
                            else:
                                bdict = boot_noliq_paths if r_kind == "BOOT_NOLIQ" else boot_emp_paths
                                out = simulate_to_72h(
                                    tl, "V2_CONVEX12", smode, True, th_max, False, "BOOT",
                                    boot_blocks=bdict[(arm, tier)][ri], slip_r_bps=slip,
                                )
                            tot_pr += 1
                            cyc_a += out["cycles_completed"]
                            lmb_a += out["limbo_hours"]
                            sr_a += out["sum_r_paid_bps"]
                            sc_a += out["cycles_completed"]
                            vlt_a += out["vault_locked_e8"]
                            op_a += out["op_wallet_e8"]
                            mtm_a += out["e_total_mtm_e8"]
                            dw_a += out["hours_under_w0"]
                            dcp_a += out["decap"]
                            ncmp_a += out["neg_compound_cnt"]
                print(
                    f"{reg_lbl:24s} {smode:12s} {th_max//100:4d}% | "
                    f"{cyc_a/runs:5.1f} {lmb_a/runs:5.1f} {(sr_a/max(1,sc_a))/100.0:5.2f}% | "
                    f"{fmt_usd(vlt_a//runs):>9s} {fmt_usd(op_a//runs):>10s} {fmt_usd(mtm_a//runs):>10s} "
                    f"{(dw_a/runs)/24.0:7.2f} {100.0*dcp_a/tot_pr:5.1f}% {ncmp_a/runs:6.1f}"
                )
        print("-" * 108)


# =============================================================================
# Red-Team Self-Tests (--self-test)
# =============================================================================


def test_v2_convex12_analytical_exact() -> None:
    ramp = 24 * NS_PER_HOUR
    t_lock = 12 * NS_PER_HOUR
    delta = 2500
    assert delta * ramp * ramp < I128_MAX

    # Before 12h: locked (None)
    assert theta_v2_convex12_bps(0, 3) is None
    assert theta_v2_convex12_bps(12 * NS_PER_HOUR - 1, 9) is None

    # Exact closed-form analytical checkpoints at t = 12, 16, 18, 24, 30, 36, 48h
    # f = dt / 24 in {0, 1/6, 1/4, 1/2, 3/4, 1, 1}
    # u_lin = floor(2500 * f), u_quad = floor(2500 * f^2), mid = floor((u_lin + u_quad) / 2)
    expected = {
        12: (1000, 1000, 1000),
        16: (1069, 1242, 1416),  # f=1/6: u_lin=416, u_quad=69, mid=242
        18: (1156, 1390, 1625),  # f=1/4: u_lin=625, u_quad=156, mid=390
        24: (1625, 1937, 2250),  # f=1/2: u_lin=1250, u_quad=625, mid=937
        30: (2406, 2640, 2875),  # f=3/4: u_lin=1875, u_quad=1406, mid=1640
        36: (3500, 3500, 3500),  # f=1: exact cap 35.00%
        48: (3500, 3500, 3500),
    }
    for h, (e_low, e_mid, e_high) in expected.items():
        el = h * NS_PER_HOUR
        assert theta_v2_convex12_bps(el, 3, t_lock, ramp, valve_40=False) == e_low
        assert theta_v2_convex12_bps(el, 6, t_lock, ramp, valve_40=False) == e_mid
        assert theta_v2_convex12_bps(el, 9, t_lock, ramp, valve_40=False) == e_high

    # Valve40@48h activation only when elapsed >= 48h AND N_red >= 6
    assert theta_v2_convex12_bps(48 * NS_PER_HOUR - 1, 8, valve_40=True) == 3500
    assert theta_v2_convex12_bps(48 * NS_PER_HOUR, 5, valve_40=True) == 3500
    assert theta_v2_convex12_bps(48 * NS_PER_HOUR, 6, valve_40=True) == 4000
    assert theta_v2_convex12_bps(48 * NS_PER_HOUR, 9, valve_40=True) == 4000

    # V1, V2, CONCAVE_SQRT checkpoints
    assert theta_v1_bps(23 * NS_PER_HOUR) is None
    assert theta_v1_bps(24 * NS_PER_HOUR) == 1500
    assert theta_v1_bps(36 * NS_PER_HOUR) == 1500
    assert theta_v1_bps(56 * NS_PER_HOUR) == 3500
    assert theta_v2_bps(24 * NS_PER_HOUR) == 1000
    assert theta_v2_bps(49 * NS_PER_HOUR) == 3500
    assert theta_concave_sqrt_bps(18 * NS_PER_HOUR) == 2250  # 1000 + 2500 * sqrt(1/4)
    assert theta_concave_sqrt_bps(36 * NS_PER_HOUR) == 3500


def test_monotonicity_t_and_nred() -> None:
    for v40 in (False, True):
        prev_by_n = [0] * 16
        for q in range(48, 289):  # 12.00h .. 72.00h in 15m steps
            el = q * 15 * NS_PER_MIN
            prev_n = 0
            for nr in range(0, 16):
                th = theta_v2_convex12_bps(el, nr, valve_40=v40)
                assert th is not None
                cap = 4000 if (v40 and el >= 48 * NS_PER_HOUR and nr >= 6) else 3500
                assert 1000 <= th <= cap
                assert th >= prev_n, f"Not monotonic in N_red at q={q}, nr={nr}"
                assert th >= prev_by_n[nr], f"Not monotonic in t at q={q}, nr={nr}"
                prev_n = th
                prev_by_n[nr] = th


def test_accounting_conservation_and_debt_reignition() -> None:
    w0 = 500 * E8
    # 1. NET_50_50 with liquidation debt, partial amortization, full amortization & vault re-ignition
    led = CycleLedgerE8(w0, w0, 0, 0, 0, 0, carve_out=True, settlement_mode="NET_50_50")
    led.apply_liquidation(-30 * E8)  # op=470, liq_debt=30
    assert led.op_wallet_e8 == 470 * E8 and led.liq_debt_e8 == 30 * E8 and led.drift_e8() == 0

    # Cycle 1: G = +20, cost = 5 -> surplus = +15 -> partial debt amortization (30 -> 15), vault = 0
    led.apply_realized_delta(20 * E8)
    s1 = led.settle_cycle_flush(5 * E8)
    assert s1["vault_e8"] == 0 and s1["debt_paid_e8"] == 15 * E8 and s1["liq_debt_after_e8"] == 15 * E8
    assert led.op_wallet_e8 == 485 * E8 and led.vault_locked_e8 == 0 and led.drift_e8() == 0

    # Cycle 2: G = +30, cost = 5 -> surplus = +25 -> pays remaining debt 15, excess = 10 -> vault = 5, op = 505
    led.apply_realized_delta(30 * E8)
    s2 = led.settle_cycle_flush(5 * E8)
    assert s2["debt_paid_e8"] == 15 * E8 and s2["liq_debt_after_e8"] == 0
    assert s2["vault_e8"] == 5 * E8 and s2["compound_e8"] == 20 * E8
    assert led.op_wallet_e8 == 505 * E8 and led.vault_locked_e8 == 5 * E8 and led.drift_e8() == 0

    # Cycle 3: negative surplus flush (G = +10, cost = 12) -> vault = 0, op = 503, drift == 0
    led.apply_realized_delta(10 * E8)
    s3 = led.settle_cycle_flush(12 * E8)
    assert s3["vault_e8"] == 0 and s3["compound_e8"] == -2 * E8
    assert led.op_wallet_e8 == 503 * E8 and led.drift_e8() == 0

    # Cycle 4: debt=0 but op=503 -> earn +10, cost=2 -> surplus=+8 -> vault=4, op=507
    led.apply_realized_delta(10 * E8)
    s4 = led.settle_cycle_flush(2 * E8)
    assert s4["vault_e8"] == 4 * E8 and led.op_wallet_e8 == 507 * E8 and led.drift_e8() == 0

    # Check int purity (no floats anywhere)
    for val in (led.op_wallet_e8, led.vault_locked_e8, led.cum_realized_net_e8, led.liq_debt_e8):
        assert type(val) is int


def test_gross50_decap_wall_vs_net5050_immunity() -> None:
    w0 = 2_000 * E8
    g_cycle = 100 * E8
    cost = 52 * E8  # r = 50% + 2% slippage = 52%

    led_gr = CycleLedgerE8(w0, w0, 0, 0, 0, 0, carve_out=False, settlement_mode="GROSS_50")
    led_hwm = CycleLedgerE8(w0, w0, 0, 0, 0, 0, carve_out=False, settlement_mode="GROSS_50_HWM")
    led_net = CycleLedgerE8(w0, w0, 0, 0, 0, 0, carve_out=False, settlement_mode="NET_50_50")

    for _ in range(10):
        for ld in (led_gr, led_hwm, led_net):
            ld.apply_realized_delta(g_cycle)
        sg = led_gr.settle_cycle_flush(cost)
        sh = led_hwm.settle_cycle_flush(cost)
        sn = led_net.settle_cycle_flush(cost)
        assert sg["compound_e8"] == -2 * E8
        assert sh["compound_e8"] >= 0
        assert sn["compound_e8"] == 24 * E8 and sn["vault_e8"] == 24 * E8

    # GROSS_50 decapitalizes OpWallet below W_0 while NET_50_50 grows both Vault & OpWallet
    assert led_gr.op_wallet_e8 == 1_980 * E8 < w0 and led_gr.vault_locked_e8 == 500 * E8
    assert led_hwm.op_wallet_e8 == 2_000 * E8 and led_hwm.vault_locked_e8 == 480 * E8
    assert led_net.op_wallet_e8 == 2_240 * E8 > w0 and led_net.vault_locked_e8 == 240 * E8
    assert led_gr.drift_e8() == 0 and led_hwm.drift_e8() == 0 and led_net.drift_e8() == 0


def test_ratio_edge_cases_and_odd_sat_rounding() -> None:
    assert ratio_bps_ceil(100, 0) is None
    assert ratio_bps_ceil(100, -1) is None
    assert ratio_bps_ceil(0, 100) == 0
    assert ratio_within_theta_bps(100, 0, 3500) is False
    assert ratio_within_theta_bps(0, 100, 1000) is True
    assert ratio_within_theta_bps(3500, 10_000, 3500) is True
    assert ratio_within_theta_bps(3501, 10_000, 3500) is False

    # Odd satoshi split: surplus = 3, vault = 1, compound = 2 -> drift == 0
    led = CycleLedgerE8(100, 100, 0, 0, 0, 0, carve_out=False, settlement_mode="NET_50_50")
    led.apply_realized_delta(5)
    st = led.settle_cycle_flush(2)
    assert st["vault_e8"] == 1 and st["compound_e8"] == 2 and led.drift_e8() == 0


def test_synthetic_determinism_and_int_purity() -> None:
    dummy_tl = {
        "tier": "Micro64",
        "w0_e8": 64 * E8,
        "t0_ns": 1_796_971_296_038_968_486,
        "pulses": [
            {
                "pulse_seq": 940,
                "ts_ns": 1_796_971_296_038_968_486 + 15 * NS_PER_HOUR,
                "elapsed_ns": 15 * NS_PER_HOUR,
                "wallet_e8": 68 * E8,
                "w_op_e8": 64 * E8,
                "g_e8": 4 * E8,
                "g_carve_e8": 4 * E8,
                "liq_cum_e8": 0,
                "l_red_e8": 1 * E8,
                "n_red": 4,
            }
        ],
    }
    blocks = [(50_000_000, 10_000_000, 1, 0), (30_000_000, -15_000_000, -1, 0)]
    r1 = random.Random(42)
    p1 = [blocks[r1.randrange(len(blocks))] for _ in range(57)]
    r2 = random.Random(42)
    p2 = [blocks[r2.randrange(len(blocks))] for _ in range(57)]
    out1 = simulate_to_72h(dummy_tl, "V2_CONVEX12", "NET_50_50", True, 3500, False, "BOOT", boot_blocks=p1)
    out2 = simulate_to_72h(dummy_tl, "V2_CONVEX12", "NET_50_50", True, 3500, False, "BOOT", boot_blocks=p2)
    assert out1 == out2 and out1["drift_e8"] == 0
    for v in out1.values():
        assert type(v) is int


def run_self_tests() -> int:
    suites = [
        ("1. V2-Convex12 Exact Integer Closed-Form & V1/V2/SQRT", test_v2_convex12_analytical_exact),
        ("2. Strict Monotonicity in Time & N_red (w/ & w/o Valve40)", test_monotonicity_t_and_nred),
        ("3. Exact E8 Conservation, Debt Amortization & Vault Re-ignition", test_accounting_conservation_and_debt_reignition),
        ("4. GROSS_50 Decap Wall (r=50%+2% slip) vs NET_50_50 Immunity", test_gross50_decap_wall_vs_net5050_immunity),
        ("5. Cross-Multiplied Ratio Edge Guards & Odd-Satoshi Split", test_ratio_edge_cases_and_odd_sat_rounding),
        ("6. Synthetic Engine Determinism (seed=42) & Pure Int Types", test_synthetic_determinism_and_int_purity),
    ]
    for name, fn in suites:
        fn()
        print(f"[PASS] {name}")
    print("ALL 6 SELF-TEST SUITES PASSED (drift_e8 == 0)")
    return 0


def run_lab(snap_dir: pathlib.Path) -> int:
    data = load_snapshot(snap_dir)
    print("=" * 108)
    print("VORTEX-ALFA-4 — OFFLINE FIRST-PASS LAB FOR V2-Convex12 (EXACT INTEGER E8)")
    print("=" * 108)
    print(f"CLI snapshot_dir : {snap_dir.as_posix()} | vault_dir={data['vault_dir'].as_posix()}")
    print_math_verification_table()
    timelines, _ = run_part_a(data)
    run_part_b(data, timelines)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Offline deterministic first-pass lab for V2-Convex12 (pure stdlib, exact E8)."
    )
    parser.add_argument(
        "--snapshot-dir",
        type=pathlib.Path,
        default=pathlib.Path("data_local/audit_v4_14h"),
        help="Path to downloaded snapshot directory (default: data_local/audit_v4_14h)",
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
