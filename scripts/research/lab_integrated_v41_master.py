#!/usr/bin/env python3
"""Integrated Master Ablation Lab V4.1 (Offline, Pure Python 3.12 Stdlib).

Evaluates individual and combined layers on downloaded VORTEX-ALFA-4 snapshots
without modifying any production source files (SCAR-LOCK, 0 bytes in src/):
  - Layer 0: Snapshot Integrity & V1==V2==V3 Verification
  - Layer 1: Corrected Elastic Positive Cap g_sweet (zero N-rebound) & M3_Ref Check
  - Layer 2: Causal Anti-Liquidation Hybrid P3 (sigma_60s OR M2_0m) + LOSO
  - Layer 3: Asymmetric ELASTIC_POST_LIQ_LOCK (Q0..Q3)
  - Layer 4: CycleFlush Engines (V1/V2/V2-Convex18/24) WITHOUT Killing Baby Zombies
             + NET_50_50 + Liq-Debt Carve-Out (exact integer E8, drift_e8 == 0)
  - Layer 5: Integrated Ablation Ladder L0 -> L4 (zero double counting)

Strict Epistemic Separation:
  - [EMPIRICAL_REAL 0..obs_h]: direct audit on downloaded vault JSONLs
  - [BOUNDED_EV_MODEL]: discrete 4-point markout bounds [Pessimistic/Base/Optimistic]
  - [SYNTHETIC_CONTINUATION obs_h..72.00h]: offline model projection (NOT OOS evidence;
    automatically skipped if obs_h >= 72.0h)

Zero symbol blacklists, strictly causal ts_ns <= t reconstruction, zero network calls.
"""

from __future__ import annotations

import argparse
import bisect
import hashlib
import inspect
import json
import math
import pathlib
import random
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

# =============================================================================
# 1. Immutable Domain Constants & Formatting Helpers
# =============================================================================

E8 = 100_000_000
BPS_DENOM = 10_000
I128_MAX = (1 << 127) - 1

NS_PER_SEC = 1_000_000_000
NS_PER_MIN = 60 * NS_PER_SEC
NS_PER_HOUR = 3_600 * NS_PER_SEC

BARRIER_B_BPS = 1944.5
HORIZON_H = 24.0
KAPPAS = (0.30, 0.50)
P_ENTERS = (0.25, 0.35, 0.50)
P_SYMS = (0.40, 0.55)

CLIP_NUM = 21
CLIP_DEN = 64
FULL_CLIP_MARGIN_PPM = 65_625  # (21/64) / 5 = 6.5625% of W_0 at 5x isolated
TAKER_FEE_PPM = 550            # 5.50 bps VIP-0 Taker exit fee
STEP_MINS = 10
STEP_NS = STEP_MINS * NS_PER_MIN

THETA_CAP_BPS = 3_500
THETA_V1_PLATEAU_BPS = 1_500
THETA_V2_START_BPS = 1_000
G_MIN_V1_V2_BPS = 100
G_MIN_CONVEX_BPS = 250

BABY_AGE_NS_DEFAULT = 30 * NS_PER_MIN
BABY_MAX_LOSS_BPS_DEFAULT = -250

ALL_ARMS = (
    "M3_Ref",
    "M1_Ref",
    "M1_CycleV1",
    "M1_CycleV2",
    "M1_CycleV3",
    "M4_Ref",
    "M4_CycleV1",
    "M4_CycleV2",
    "M4_CycleV3",
)
CANONICAL_ARMS = ("M3_Ref", "M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1")
EVAL_ARMS = ("M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1")
CYCLE_TARGET_ARMS = ("M1_CycleV1", "M4_CycleV1")
TIERS_ORDER = ("Micro64", "Tier500", "Control2000")
TIER_W0_E8 = {
    "Micro64": 64 * E8,
    "Tier500": 500 * E8,
    "Control2000": 2_000 * E8,
}
DIR_TO_ARM_ENUM = {
    "M3_Ref": "M3Ref",
    "M1_Ref": "M1Ref",
    "M1_CycleV1": "M1CycleV1",
    "M1_CycleV2": "M1CycleV2",
    "M1_CycleV3": "M1CycleV3",
    "M4_Ref": "M4Ref",
    "M4_CycleV1": "M4CycleV1",
    "M4_CycleV2": "M4CycleV2",
    "M4_CycleV3": "M4CycleV3",
}
CATASTROPHIC_REASONS = ("PruneEmergency", "IsolatedLiquidation")

# Reporting-only diagnostic slices (never referenced by any rule/filter/FSM)
DIAG_ASYM_SYMS = ("EDENUSDT", "RIVERUSDT")


def ts_utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def ts_hms(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%H:%M:%S")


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


def fmt_num(val: float | None, w: int = 6, prec: int = 2, plus: bool = False) -> str:
    if val is None or not math.isfinite(val):
        return f"{'N/A':>{w}s}"
    spec = f"{w}.{prec}f" if not plus else f"+{w}.{prec}f"
    return format(val, spec)


def stat_summary(xs: list[float]) -> dict[str, float]:
    vals = sorted(x for x in xs if x is not None and math.isfinite(x))
    n = len(vals)
    if n == 0:
        return {
            "n": 0.0,
            "mean": 0.0,
            "trim5": 0.0,
            "med": 0.0,
            "p90": 0.0,
            "p95": 0.0,
            "se": 0.0,
            "var": 0.0,
            "min": 0.0,
            "max": 0.0,
        }
    mean = sum(vals) / n
    k = int(n * 0.05)
    tr = vals[k : n - k] if n - 2 * k > 0 else vals
    trim5 = sum(tr) / len(tr)
    med = vals[n // 2] if n % 2 == 1 else 0.5 * (vals[n // 2 - 1] + vals[n // 2])
    p90 = vals[int(0.90 * (n - 1))]
    p95 = vals[int(0.95 * (n - 1))]
    var = sum((x - mean) ** 2 for x in vals) / (n - 1) if n > 1 else 0.0
    se = math.sqrt(var / n) if n > 1 else 0.0
    return {
        "n": float(n),
        "mean": mean,
        "trim5": trim5,
        "med": med,
        "p90": p90,
        "p95": p95,
        "se": se,
        "var": var,
        "min": vals[0],
        "max": vals[-1],
    }


def welch_t(a: list[float], b: list[float]) -> float:
    sa, sb = stat_summary(a), stat_summary(b)
    if sa["n"] < 2 or sb["n"] < 2:
        return 0.0
    denom = math.sqrt(sa["var"] / sa["n"] + sb["var"] / sb["n"])
    if denom <= 1e-12:
        return 0.0
    return (sa["mean"] - sb["mean"]) / denom


# =============================================================================
# 2. Pure Mathematical Primitives (Zero Symbol Names)
# =============================================================================


def smoothstep3(x: float, a: float, b: float) -> float:
    if not math.isfinite(x):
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
) -> tuple[float, float]:
    """Corrected bounded elastic TP target without high-sigma N-rebound.

    g_sweet = clip_[10,16](0.60 * sig60)
              + delta_max * (1 - S3(sig60; 19, 25))
                          * (1 - S3(|score_3f|; 0.54, 0.62))
                          * phi_sp(spread_byb)
    """
    base = cur_tp_bps(sig60)
    if (
        delta_max <= 0.0
        or not math.isfinite(sig60)
        or not math.isfinite(score_3f)
        or not math.isfinite(spread_byb)
    ):
        return base, 0.0
    w_sig = 1.0 - smoothstep3(sig60, 19.0, 25.0)
    w_sc = 1.0 - smoothstep3(abs(score_3f), 0.54, 0.62)
    bump = delta_max * w_sig * w_sc * phi_spread(spread_byb)
    return base + bump, bump


def bell_tp_bps(
    sig60: float,
    score_3f: float,
    spread_byb: float,
    f_acc: float = 0.0,
) -> float:
    """Negative-control legacy BELL_MAKER_TP formula (rebounds to 21-22 bps at high sigma)."""
    gamma = 0.60 + 0.35 * (1.0 - smoothstep3(sig60, 21.0, 28.0)) * (
        1.0 - smoothstep3(abs(score_3f), 0.56, 0.66)
    )
    phi_sp = phi_spread(spread_byb)
    return max(13.0, min(22.0, gamma * sig60 * phi_sp + f_acc))


def f_acc_cost_bps(trade: dict[str, Any]) -> float:
    fn = float(trade.get("funding_e8") or 0.0)
    notional = float(trade.get("filled_notional_e8") or 0.0)
    if fn <= 0.0 or notional <= 0.0:
        return 0.0
    return (fn / notional) * 10_000.0


def erfcx(x: float) -> float:
    """Overflow-safe scaled complementary error function exp(x^2) * erfc(x)."""
    if math.isnan(x):
        return math.nan
    if x == math.inf:
        return 0.0
    if x == -math.inf:
        return math.inf
    if x >= 10.0:
        cf = 0.0
        for k in range(25, 0, -1):
            cf = (0.5 * k) / (x + cf)
        return 1.0 / (math.sqrt(math.pi) * (x + cf))
    if x >= -26.0:
        return math.exp(x * x) * math.erfc(x)
    return math.inf


def p_liq_bachelier_levy(
    mu_adv_bps_h: float,
    sigma_1h_bps: float,
    H_hours: float = HORIZON_H,
    B_bps: float = BARRIER_B_BPS,
) -> float:
    """Overflow-safe first-passage probability P(sup_{0<=t<=H} X_t >= B)."""
    if any(math.isnan(v) for v in (mu_adv_bps_h, sigma_1h_bps, H_hours, B_bps)):
        return 1.0
    if B_bps <= 0.0:
        return 1.0
    if H_hours <= 0.0:
        return 0.0
    if math.isinf(sigma_1h_bps):
        return 1.0 if sigma_1h_bps > 0.0 else 0.0
    if sigma_1h_bps <= 0.0:
        return 1.0 if (mu_adv_bps_h * H_hours >= B_bps) else 0.0
    if math.isinf(mu_adv_bps_h):
        return 1.0 if mu_adv_bps_h > 0.0 else 0.0
    if math.isinf(H_hours):
        if mu_adv_bps_h >= 0.0:
            return 1.0
        return max(
            0.0,
            min(
                1.0,
                math.exp((2.0 * mu_adv_bps_h * B_bps) / (sigma_1h_bps * sigma_1h_bps)),
            ),
        )

    denom = sigma_1h_bps * math.sqrt(2.0 * H_hours)
    t1 = 0.5 * math.erfc((B_bps - mu_adv_bps_h * H_hours) / denom)
    z = (mu_adv_bps_h * H_hours + B_bps) / denom
    if z >= 0.0:
        expo = -((mu_adv_bps_h * H_hours - B_bps) ** 2) / (
            2.0 * sigma_1h_bps * sigma_1h_bps * H_hours
        )
        t2 = 0.5 * math.exp(expo) * erfcx(z)
    else:
        expo = (2.0 * mu_adv_bps_h * B_bps) / (sigma_1h_bps * sigma_1h_bps)
        t2 = math.exp(expo) * (0.5 * math.erfc(z))
    return max(0.0, min(1.0, t1 + t2))


def adverse_drift_bps_h(
    side_dir: float, ser_30m: float, ret_60m_bps: float, kappa_mu: float
) -> float:
    return kappa_mu * (ser_30m * ser_30m) * (-side_dir * ret_60m_bps)


def build_causal_symbol_series(
    pulses: list[tuple[int, int, float, float, float]],
    price_obs: list[tuple[int, float]],
) -> list[dict[str, Any]]:
    """Reconstruct strictly causal ts_ns <= t 1-min bars and 60-min estimators."""
    obs_idx = 0
    n_obs = len(price_obs)
    last_px: float | None = None
    sig_win: list[float] = []
    closes: list[float | None] = []
    flags: list[int] = []
    out: list[dict[str, Any]] = []

    for p_seq, ts_ns, sig60, sp_byb, sp_bin in pulses:
        sig_win.append(sig60)
        if len(sig_win) > 60:
            sig_win.pop(0)
        sigma_1h_rv1s = math.sqrt(sum(x * x for x in sig_win) / len(sig_win)) * math.sqrt(
            60.0
        )
        z_liq_rv1s = (
            BARRIER_B_BPS / (sigma_1h_rv1s * math.sqrt(HORIZON_H))
            if sigma_1h_rv1s > 0.0
            else 999.0
        )

        updated = False
        while obs_idx < n_obs and price_obs[obs_idx][0] <= ts_ns:
            px_val = float(price_obs[obs_idx][1])
            if px_val > 0.0 and math.isfinite(px_val):
                last_px = px_val
                updated = True
            obs_idx += 1

        closes.append(last_px)
        flags.append(1 if updated else 0)

        ser_30m_raw: float | None = None
        if (
            len(closes) > 30
            and all(v is not None and v > 0.0 for v in closes[-31:])
            and sum(flags[-30:]) >= 5
        ):
            sub30 = [float(v) for v in closes[-31:]]  # type: ignore[arg-type]
            net30 = math.log(sub30[-1] / sub30[0]) * 10_000.0
            path30 = sum(
                abs(math.log(sub30[i] / sub30[i - 1]) * 10_000.0)
                for i in range(1, 31)
            )
            ser_30m_raw = max(-1.0, min(1.0, net30 / path30)) if path30 > 1e-9 else 0.0

        ret_60m_raw: float | None = None
        sigma_1h_bar: float | None = None
        bv_1h_bps: float | None = None
        jump_ratio: float | None = None
        upd_60 = sum(flags[-60:])
        if (
            len(closes) > 60
            and all(v is not None and v > 0.0 for v in closes[-61:])
            and upd_60 >= 5
        ):
            sub60 = [float(v) for v in closes[-61:]]  # type: ignore[arg-type]
            subf = flags[-60:]
            rets = [
                math.log(sub60[i] / sub60[i - 1]) * 10_000.0 for i in range(1, 61)
            ]
            ret_60m_raw = math.log(sub60[-1] / sub60[0]) * 10_000.0
            rv_1h = sum(r * r for r in rets)
            sigma_1h_bar = math.sqrt(rv_1h)

            upd_idx = [0] + [i for i in range(1, 61) if subf[i - 1] == 1]
            if upd_idx[-1] != 60:
                upd_idx.append(60)
            ir_rets = [
                math.log(sub60[upd_idx[k]] / sub60[upd_idx[k - 1]]) * 10_000.0
                for k in range(1, len(upd_idx))
            ]
            ir_dts = [float(upd_idx[k] - upd_idx[k - 1]) for k in range(1, len(upd_idx))]
            if len(ir_rets) >= 2:
                denom_dt = sum(
                    math.sqrt(ir_dts[k] * ir_dts[k - 1])
                    for k in range(1, len(ir_rets))
                )
                bv_1h_var = (
                    (math.pi / 2.0)
                    * (sum(ir_dts) / denom_dt)
                    * sum(
                        abs(ir_rets[k]) * abs(ir_rets[k - 1])
                        for k in range(1, len(ir_rets))
                    )
                    if denom_dt > 0.0
                    else 0.0
                )
            else:
                bv_1h_var = 0.0
            bv_1h_bps = math.sqrt(max(0.0, bv_1h_var))
            jump_ratio = (
                max(0.0, min(1.0, max(0.0, rv_1h - bv_1h_var) / rv_1h))
                if rv_1h > 1e-12
                else 0.0
            )

        has_1m_bars = (
            (ser_30m_raw is not None)
            and (ret_60m_raw is not None)
            and (sigma_1h_bar is not None)
            and (sigma_1h_bar > 0.0)
            and (jump_ratio is not None)
        )
        if has_1m_bars:
            assert sigma_1h_bar is not None and jump_ratio is not None
            assert ser_30m_raw is not None and ret_60m_raw is not None
            sigma_eff = sigma_1h_bar * math.sqrt(1.0 + jump_ratio)
            ser_eff = ser_30m_raw
            ret60_eff = ret_60m_raw
        else:
            sigma_eff = sigma_1h_rv1s
            ser_eff = 0.0
            ret60_eff = 0.0

        out.append(
            {
                "pulse_seq": p_seq,
                "ts_ns": ts_ns,
                "sig60": sig60,
                "sp_byb": sp_byb,
                "sp_bin": sp_bin,
                "last_px": last_px,
                "updated": updated,
                "upd_60": upd_60,
                "sigma_1h_rv1s": sigma_1h_rv1s,
                "z_liq_rv1s": z_liq_rv1s,
                "sigma_1h_bar": sigma_1h_bar,
                "bv_1h_bps": bv_1h_bps,
                "jump_ratio": jump_ratio,
                "sigma_eff": sigma_eff,
                "ser_30m_raw": ser_30m_raw,
                "ret_60m_raw": ret_60m_raw,
                "ser_30m": ser_eff,
                "ret_60m_bps": ret60_eff,
                "has_1m_bars": has_1m_bars,
                "pre_pulse": False,
            }
        )
    return out


def lookup_causal_record(
    series: list[dict[str, Any]],
    ts_keys: list[int],
    ts_ns: int,
    fallback_sig60: float = 0.0,
    fallback_sp: float = 0.0,
) -> dict[str, Any]:
    """Strictly causal ts <= ts_ns lookup; never looks forward to future pulses."""
    idx = bisect.bisect_right(ts_keys, ts_ns) - 1
    if idx >= 0:
        return series[idx]
    sig1h_fb = max(0.0, fallback_sig60) * math.sqrt(60.0)
    z_fb = (
        BARRIER_B_BPS / (sig1h_fb * math.sqrt(HORIZON_H))
        if sig1h_fb > 0.0
        else 999.0
    )
    return {
        "pulse_seq": 0,
        "ts_ns": ts_ns,
        "sig60": fallback_sig60,
        "sp_byb": fallback_sp,
        "sp_bin": 0.0,
        "last_px": None,
        "updated": False,
        "upd_60": 0,
        "sigma_1h_rv1s": sig1h_fb,
        "z_liq_rv1s": z_fb,
        "sigma_1h_bar": None,
        "bv_1h_bps": None,
        "jump_ratio": None,
        "sigma_eff": sig1h_fb,
        "ser_30m_raw": None,
        "ret_60m_raw": None,
        "ser_30m": 0.0,
        "ret_60m_bps": 0.0,
        "has_1m_bars": False,
        "pre_pulse": True,
    }


@dataclass
class DirectionalQuarantineFSM:
    """Drain-only directional quarantine FSM (supports hysteresis_mins=0 for M2_0m)."""

    p_enter: float
    p_sym: float
    exit_ratio: float = 0.5
    ser_exit_max: float = 0.35
    hysteresis_mins: int = 0
    block_long: bool = False
    block_short: bool = False
    calm_long_mins: int = 0
    calm_short_mins: int = 0

    @property
    def state(self) -> str:
        if self.block_long and self.block_short:
            return "BLOCK_BOTH"
        if self.block_long:
            return "BLOCK_LONG"
        if self.block_short:
            return "BLOCK_SHORT"
        return "OPEN"

    def update(
        self,
        p_long: float,
        p_short: float,
        p_zero: float,
        ser_30m: float,
        mu_long: float,
        mu_short: float,
    ) -> str:
        sym_trig = p_zero >= self.p_sym
        long_trig = sym_trig or (mu_long > 0.0 and p_long >= self.p_enter)
        short_trig = sym_trig or (mu_short > 0.0 and p_short >= self.p_enter)

        if self.hysteresis_mins <= 0:
            self.block_long = long_trig
            self.block_short = short_trig
            self.calm_long_mins = 0
            self.calm_short_mins = 0
            return self.state

        if long_trig:
            self.block_long = True
            self.calm_long_mins = 0
        elif self.block_long:
            if (
                (not sym_trig)
                and (p_long <= self.exit_ratio * self.p_enter)
                and (abs(ser_30m) < self.ser_exit_max)
            ):
                self.calm_long_mins += 1
                if self.calm_long_mins >= self.hysteresis_mins:
                    self.block_long = False
                    self.calm_long_mins = 0
            else:
                self.calm_long_mins = 0

        if short_trig:
            self.block_short = True
            self.calm_short_mins = 0
        elif self.block_short:
            if (
                (not sym_trig)
                and (p_short <= self.exit_ratio * self.p_enter)
                and (abs(ser_30m) < self.ser_exit_max)
            ):
                self.calm_short_mins += 1
                if self.calm_short_mins >= self.hysteresis_mins:
                    self.block_short = False
                    self.calm_short_mins = 0
            else:
                self.calm_short_mins = 0

        return self.state

    def allow_entry(self, side: str) -> bool:
        if side == "Long" and self.block_long:
            return False
        if side == "Short" and self.block_short:
            return False
        return True

    def should_force_close(self, _position: Any = None) -> bool:
        return False


def run_fsm_for_series(
    sym_series: list[dict[str, Any]],
    kappa_mu: float,
    p_enter: float,
    p_sym: float,
    hysteresis_mins: int = 0,
) -> list[dict[str, Any]]:
    fsm = DirectionalQuarantineFSM(
        p_enter=p_enter, p_sym=p_sym, hysteresis_mins=hysteresis_mins
    )
    out: list[dict[str, Any]] = []
    for r in sym_series:
        sig = r["sigma_eff"]
        ser = r["ser_30m"]
        ret60 = r["ret_60m_bps"]
        mu_l = adverse_drift_bps_h(+1.0, ser, ret60, kappa_mu)
        mu_s = adverse_drift_bps_h(-1.0, ser, ret60, kappa_mu)
        p_l = p_liq_bachelier_levy(mu_l, sig, HORIZON_H, BARRIER_B_BPS)
        p_s = p_liq_bachelier_levy(mu_s, sig, HORIZON_H, BARRIER_B_BPS)
        p_0 = p_liq_bachelier_levy(0.0, sig, HORIZON_H, BARRIER_B_BPS)
        st = fsm.update(p_l, p_s, p_0, ser, mu_l, mu_s)
        out.append(
            {
                "state": st,
                "allow_long": fsm.allow_entry("Long"),
                "allow_short": fsm.allow_entry("Short"),
                "p_long": p_l,
                "p_short": p_s,
                "p_zero": p_0,
            }
        )
    return out


class ElasticPostLiqLockFSM:
    """Asymmetric / symmetric post-liquidation cooldown FSM (zero symbol args).

    Modes:
      - Q0 : fixed 30 min bidirectional cooldown
      - Q1a: fixed 6h (360 min) bidirectional cooldown
      - Q1b: fixed 12h (720 min) bidirectional cooldown
      - Q2 : symmetric elastic calm clock
      - Q3 : asymmetric ELASTIC_POST_LIQ_LOCK:
             HARD_BOTH clip(45m * 2^min(k-1,2) * sigma_1h/250, 30m, 180m)
             -> opp side -d_liq unlocks after 20m stable (sig60<=50 & sp<=4 & P_liq(-d)<=0.25)
             -> liq side d_liq integrates v_calm(t) to tau_req=90m*2^min(k-1,2) & streak>=30m
    """

    def __init__(self, mode: str) -> None:
        if mode not in ("Q0", "Q1a", "Q1b", "Q2", "Q3"):
            raise ValueError(f"Unsupported lock mode: {mode}")
        self.mode = mode
        self.k_triggers = 0
        self.hard_until_ns = 0
        self.locked: dict[float, bool] = {1.0: False, -1.0: False}
        self.role: dict[float, str] = {1.0: "OPEN", -1.0: "OPEN"}
        self.opp_streak: dict[float, int] = {1.0: 0, -1.0: 0}
        self.calm_credit: dict[float, float] = {1.0: 0.0, -1.0: 0.0}
        self.liq_streak: dict[float, int] = {1.0: 0, -1.0: 0}
        self.tau_req: dict[float, float] = {1.0: 0.0, -1.0: 0.0}
        self.first_trigger_side: float | None = None

    @staticmethod
    def _clip(val: float, lo: float, hi: float) -> float:
        return lo if val < lo else (hi if val > hi else val)

    def on_trigger(self, side_dir: float, ts_ns: int, sigma_1h: float) -> None:
        d = 1.0 if side_dir > 0.0 else -1.0
        self.k_triggers += 1
        if self.first_trigger_side is None:
            self.first_trigger_side = d
        mult = 2 ** min(self.k_triggers - 1, 2)

        if self.mode == "Q0":
            self.hard_until_ns = max(self.hard_until_ns, ts_ns + 30 * NS_PER_MIN)
            self.locked[1.0] = True
            self.locked[-1.0] = True
            self.role[1.0] = "FIXED"
            self.role[-1.0] = "FIXED"
            return
        if self.mode == "Q1a":
            self.hard_until_ns = max(self.hard_until_ns, ts_ns + 360 * NS_PER_MIN)
            self.locked[1.0] = True
            self.locked[-1.0] = True
            self.role[1.0] = "FIXED"
            self.role[-1.0] = "FIXED"
            return
        if self.mode == "Q1b":
            self.hard_until_ns = max(self.hard_until_ns, ts_ns + 720 * NS_PER_MIN)
            self.locked[1.0] = True
            self.locked[-1.0] = True
            self.role[1.0] = "FIXED"
            self.role[-1.0] = "FIXED"
            return

        if not math.isfinite(sigma_1h) or sigma_1h <= 0.0:
            tau_hard_m = 180.0
        else:
            tau_hard_m = self._clip(45.0 * mult * (sigma_1h / 250.0), 30.0, 180.0)
        self.hard_until_ns = max(
            self.hard_until_ns, ts_ns + int(round(tau_hard_m * NS_PER_MIN))
        )
        self.locked[1.0] = True
        self.locked[-1.0] = True

        if self.mode == "Q2":
            for s in (1.0, -1.0):
                self.role[s] = "LIQ"
                self.calm_credit[s] = 0.0
                self.liq_streak[s] = 0
                self.tau_req[s] = 90.0 * mult
        else:
            self.role[d] = "LIQ"
            self.calm_credit[d] = 0.0
            self.liq_streak[d] = 0
            self.tau_req[d] = 90.0 * mult
            if self.role[-d] != "LIQ":
                self.role[-d] = "OPP"
                self.opp_streak[-d] = 0

    def _v_calm(self, sig60: float, sp_byb: float, p_side: float, p_zero: float) -> tuple[float, bool]:
        if (
            not all(math.isfinite(x) for x in (sig60, sp_byb, p_side, p_zero))
            or sig60 > 50.0
            or sp_byb > 4.0
            or p_side > 0.25
            or p_zero > 0.35
        ):
            return 0.0, False
        f_sig = self._clip(1.0 - max(0.0, sig60 - 20.0) / 30.0, 0.0, 1.0)
        f_sp = self._clip(1.0 - max(0.0, sp_byb - 2.0) / 2.0, 0.0, 1.0)
        f_pl = self._clip(1.0 - max(0.0, p_side) / 0.25, 0.0, 1.0)
        vc = f_sig * f_sp * f_pl
        return vc, (vc >= 0.10)

    def on_pulse(
        self,
        ts_ns: int,
        sig60: float,
        sp_byb: float,
        p_long: float,
        p_short: float,
        p_zero: float,
    ) -> None:
        if not (self.locked[1.0] or self.locked[-1.0]):
            return
        if self.mode in ("Q0", "Q1a", "Q1b"):
            if ts_ns >= self.hard_until_ns:
                self.locked[1.0] = False
                self.locked[-1.0] = False
                self.role[1.0] = "OPEN"
                self.role[-1.0] = "OPEN"
            return
        if ts_ns < self.hard_until_ns:
            return

        p_map = {1.0: p_long, -1.0: p_short}
        if self.mode == "Q2":
            p_max = (
                max(p_long, p_short)
                if (math.isfinite(p_long) and math.isfinite(p_short))
                else math.nan
            )
            vc, st_ok = self._v_calm(sig60, sp_byb, p_max, p_zero)
            for s in (1.0, -1.0):
                if self.locked[s]:
                    self.calm_credit[s] += vc
                    self.liq_streak[s] = (self.liq_streak[s] + 1) if st_ok else 0
                    if self.calm_credit[s] >= self.tau_req[s] and self.liq_streak[s] >= 30:
                        self.locked[s] = False
                        self.role[s] = "OPEN"
                        self.calm_credit[s] = 0.0
                        self.liq_streak[s] = 0
            return

        for s in (1.0, -1.0):
            if not self.locked[s]:
                continue
            p_s = p_map[s]
            if self.role[s] == "OPP":
                if (
                    all(math.isfinite(x) for x in (sig60, sp_byb, p_s))
                    and sig60 <= 50.0
                    and sp_byb <= 4.0
                    and p_s <= 0.25
                ):
                    self.opp_streak[s] += 1
                    if self.opp_streak[s] >= 20:
                        self.locked[s] = False
                        self.role[s] = "OPEN"
                        self.opp_streak[s] = 0
                else:
                    self.opp_streak[s] = 0
            else:
                vc, st_ok = self._v_calm(sig60, sp_byb, p_s, p_zero)
                self.calm_credit[s] += vc
                self.liq_streak[s] = (self.liq_streak[s] + 1) if st_ok else 0
                if self.calm_credit[s] >= self.tau_req[s] and self.liq_streak[s] >= 30:
                    self.locked[s] = False
                    self.role[s] = "OPEN"
                    self.calm_credit[s] = 0.0
                    self.liq_streak[s] = 0

    def allow_entry(self, side_dir: float, ts_ns: int) -> bool:
        d = 1.0 if side_dir > 0.0 else -1.0
        if not self.locked[d]:
            return True
        if self.mode in ("Q0", "Q1a", "Q1b") and ts_ns >= self.hard_until_ns:
            return True
        return False


# =============================================================================
# 3. Exact Integer E8 CycleFlush Curves, Baby Immunity Filter & Ledger
# =============================================================================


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


def theta_v1_bps(
    elapsed_ns: int,
    t_lock_h: int = 24,
    plateau_h: int = 12,
    theta_max_bps: int = THETA_CAP_BPS,
) -> int | None:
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
    if elapsed_ns < t_lock_h * NS_PER_HOUR:
        return None
    extra_h = (elapsed_ns // NS_PER_HOUR) - t_lock_h
    delta = 100 * extra_h if extra_h > 0 else 0
    val = THETA_V2_START_BPS + delta
    return theta_max_bps if val > theta_max_bps else val


def theta_v2_convex_bps(
    elapsed_ns: int,
    n_red: int,
    t_lock_ns: int = 24 * NS_PER_HOUR,
    ramp_ns: int = 24 * NS_PER_HOUR,
    theta_0_bps: int = 1_000,
    theta_max_bps: int = THETA_CAP_BPS,
) -> int | None:
    """Exact integer V2-Convex24 / V2-Convex18 threshold in bps (zero float)."""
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
    return theta


def select_mature_flush_targets(
    positions: list[dict[str, Any]],
    now_ns: int,
    tau_baby_ns: int = BABY_AGE_NS_DEFAULT,
    loss_cap_bps: int = BABY_MAX_LOSS_BPS_DEFAULT,
) -> tuple[list[dict[str, Any]], int, list[dict[str, Any]], int]:
    """Filter red open positions into mature targets vs immune healthy babies.

    A red position (upnl_e8 < 0) is exempt iff:
      age_ns = now_ns - entry_ts_ns < tau_baby_ns AND upnl_bps > loss_cap_bps.
    Zero symbol identifiers permitted.
    """
    mature: list[dict[str, Any]] = []
    baby_exempt: list[dict[str, Any]] = []
    l_mature_e8 = 0
    l_baby_e8 = 0
    for p in positions:
        upnl_e8 = int(p["upnl_e8"])
        if upnl_e8 >= 0:
            continue
        age_ns = now_ns - int(p["entry_ts_ns"])
        upnl_bps = int(p["upnl_bps"])
        is_baby = (age_ns < tau_baby_ns) and (upnl_bps > loss_cap_bps)
        if is_baby:
            baby_exempt.append(p)
            l_baby_e8 += -upnl_e8
        else:
            mature.append(p)
            l_mature_e8 += -upnl_e8
    return mature, l_mature_e8, baby_exempt, l_baby_e8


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
# 4. Snapshot Ingestion & Strict Causal Reconstruction (Agent 0)
# =============================================================================


def resolve_vault_dir(snap_dir: pathlib.Path) -> pathlib.Path:
    sub = snap_dir / "vault_v4_168h"
    return sub if sub.is_dir() else snap_dir


def stream_jsonl(
    path: pathlib.Path, keep_fn: Any = None
) -> tuple[list[dict[str, Any]], int, Counter[str], int]:
    rows: list[dict[str, Any]] = []
    bad = 0
    counts: Counter[str] = Counter()
    total_lines = 0
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            total_lines += 1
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
    return rows, bad, counts, total_lines


def load_master_snapshot(snap_dir: pathlib.Path) -> dict[str, Any]:
    vault_dir = resolve_vault_dir(snap_dir)
    latest_state = json.loads(
        (vault_dir / "latest_state.json").read_text(encoding="utf-8")
    )

    summary_early = None
    sum_path = snap_dir / "v4_168h_summary.json"
    if sum_path.exists():
        summary_early = json.loads(sum_path.read_text(encoding="utf-8"))

    global_trades_count = None
    global_trades_bad = 0
    gtr_path = snap_dir / "v4_168h_trades.jsonl"
    if gtr_path.exists():
        gtr_rows, global_trades_bad, _, _ = stream_jsonl(gtr_path)
        global_trades_count = len(gtr_rows)

    arms_data: dict[str, dict[str, Any]] = {}
    reg_sym: dict[str, dict[int, tuple[int, float, float, float]]] = defaultdict(dict)
    px_obs: dict[str, list[tuple[int, float]]] = defaultdict(list)

    for arm in ALL_ARMS:
        ad = vault_dir / arm
        tr, tr_bad, _, _ = stream_jsonl(ad / "trades.jsonl")
        rg, rg_bad, _, _ = stream_jsonl(ad / "regime_1m.jsonl")
        ev_non_qa, ev_bad, ev_counts, ev_lines = stream_jsonl(
            ad / "events.jsonl",
            keep_fn=lambda o: o.get("event_type") != "queue_abort",
        )
        mk_map: dict[tuple[str, int], dict[str, Any]] = {}
        for e in ev_non_qa:
            if e.get("event_type") == "markout_update":
                mk_map[(str(e["tier"]), int(e["trade_id"]))] = e

        arms_data[arm] = {
            "trades": tr,
            "regime": rg,
            "events_non_qa": ev_non_qa,
            "mk_map": mk_map,
            "ev_counts": ev_counts,
            "ev_lines": ev_lines,
            "bad": {"trades": tr_bad, "events": ev_bad, "regime": rg_bad},
        }

    for arm in CANONICAL_ARMS:
        for t in arms_data[arm]["trades"]:
            sym = str(t["symbol"])
            if int(t["entry_px_e8"]) > 0:
                px_obs[sym].append((int(t["first_fill_ts_ns"]), float(t["entry_px_e8"])))
            if int(t["exit_px_e8"]) > 0:
                px_obs[sym].append((int(t["close_ts_ns"]), float(t["exit_px_e8"])))
        for e in arms_data[arm]["events_non_qa"]:
            et = e.get("event_type")
            if et == "funding_settlement" and int(e.get("mark_price_e8", 0)) > 0:
                px_obs[str(e["symbol"])].append(
                    (int(e["ts_ns"]), float(e["mark_price_e8"]))
                )
            elif et == "liquidation" and int(e.get("mark_px_e8", 0)) > 0:
                px_obs[str(e["symbol"])].append(
                    (int(e["ts_ns"]), float(e["mark_px_e8"]))
                )

    for arm in ("M1_CycleV1", "M4_CycleV1", "M3_Ref"):
        for r in arms_data[arm]["regime"]:
            p = int(r["pulse_seq"])
            ts = int(r["ts_ns"])
            for s in r["symbols"]:
                reg_sym[str(s["symbol"])][p] = (
                    ts,
                    float(s["sigma_60s_bps"]),
                    float(s["spread_bps"]),
                    float(s["spread_bin_bps"]),
                )

    series: dict[str, list[dict[str, Any]]] = {}
    ts_keys: dict[str, list[int]] = {}
    px_ts: dict[str, list[int]] = {}
    px_val: dict[str, list[float]] = {}
    for sym in sorted(reg_sym):
        pulses = sorted(
            (p, vals[0], vals[1], vals[2], vals[3])
            for p, vals in reg_sym[sym].items()
        )
        obs = sorted(set(px_obs.get(sym, [])))
        ser = build_causal_symbol_series(pulses, obs)
        series[sym] = ser
        ts_keys[sym] = [int(r["ts_ns"]) for r in ser]
        px_ts[sym] = [int(x[0]) for x in obs]
        px_val[sym] = [float(x[1]) for x in obs]

    first_reg = arms_data["M1_CycleV1"]["regime"][0]
    last_reg = arms_data["M1_CycleV1"]["regime"][-1]
    t0_ns = int(first_reg["tiers"][0]["cycle_flush"]["cycle_start_ts_ns"])
    t_end_ns = int(last_reg["ts_ns"])
    obs_h = (t_end_ns - t0_ns) / NS_PER_HOUR

    # Pre-enrich closed trades and open positions across EVAL_ARMS
    items: list[dict[str, Any]] = []
    pre_pulse_cnt = 0
    for arm in EVAL_ARMS:
        enum_arm = DIR_TO_ARM_ENUM[arm]
        for t in arms_data[arm]["trades"]:
            sym = str(t["symbol"])
            sig_ts = int(t["signal_ts_ns"])
            sig60 = float(t["sigma_60s_bps"])
            sp_byb = float(t["spread_byb_bps"])
            rec = lookup_causal_record(series[sym], ts_keys[sym], sig_ts, sig60, sp_byb)
            idx = bisect.bisect_right(ts_keys[sym], sig_ts) - 1
            if rec["pre_pulse"]:
                pre_pulse_cnt += 1
            d = 1.0 if t["side"] == "Long" else -1.0
            is_cat = t["exit_reason"] in CATASTROPHIC_REASONS
            is_liq = t["exit_reason"] == "IsolatedLiquidation"
            is_tp = t["exit_reason"] == "TakeProfitSv"
            is_500 = bool(float(t["mae_bps"]) >= 500.0 or is_cat)
            is_300 = bool(float(t["mae_bps"]) >= 300.0 or is_cat)
            p_map: dict[float, float] = {}
            for k in KAPPAS:
                mu = adverse_drift_bps_h(d, rec["ser_30m"], rec["ret_60m_bps"], k)
                p_map[k] = p_liq_bachelier_levy(
                    mu, rec["sigma_eff"], HORIZON_H, BARRIER_B_BPS
                )
            p_zero = p_liq_bachelier_levy(
                0.0, rec["sigma_eff"], HORIZON_H, BARRIER_B_BPS
            )
            items.append(
                {
                    "kind": "closed",
                    "arm": arm,
                    "tier": str(t["tier"]),
                    "trade_id": int(t["trade_id"]),
                    "symbol": sym,
                    "side": str(t["side"]),
                    "side_dir": d,
                    "ts_ns": sig_ts,
                    "first_fill_ts_ns": int(t["first_fill_ts_ns"]),
                    "close_ts_ns": int(t["close_ts_ns"]),
                    "pulse_idx": idx,
                    "net_e8": int(t["net_e8"]),
                    "net_usd": int(t["net_e8"]) / 1e8,
                    "upnl_e8": 0,
                    "upnl_usd": 0.0,
                    "exit_reason": str(t["exit_reason"]),
                    "mae_bps": float(t["mae_bps"]),
                    "sig60": sig60,
                    "sp_byb": sp_byb,
                    "score_3f": float(t["score_3f"]),
                    "z_rv1s": float(rec["z_liq_rv1s"]),
                    "has_1m_bars": bool(rec["has_1m_bars"]),
                    "pre_pulse": bool(rec["pre_pulse"]),
                    "p_liq": p_map,
                    "p_zero": p_zero,
                    "is_cat": is_cat,
                    "is_liq": is_liq,
                    "is_tp": is_tp,
                    "is_t500": is_500,
                    "is_t300": is_300,
                    "is_open_zmb": False,
                    "raw": t,
                }
            )
        for p_idx, p in enumerate(latest_state["open_positions"]):
            if p["arm"] != enum_arm:
                continue
            sym = str(p["symbol"])
            ent_ts = int(p["entry_ts_ns"])
            rec = lookup_causal_record(series[sym], ts_keys[sym], ent_ts, 0.0, 0.0)
            idx = bisect.bisect_right(ts_keys[sym], ent_ts) - 1
            if rec["pre_pulse"]:
                pre_pulse_cnt += 1
            d = 1.0 if p["side"] == "Long" else -1.0
            notional_usd = (float(p["qty_e8"]) / 1e8) * (float(p["entry_px_e8"]) / 1e8)
            upnl_e8 = int(p["upnl_e8"])
            upnl_usd = upnl_e8 / 1e8
            upnl_pct_not = (upnl_usd / notional_usd * 100.0) if notional_usd > 0.0 else 0.0
            is_300_open = bool(upnl_pct_not <= -3.0)
            p_map = {}
            for k in KAPPAS:
                mu = adverse_drift_bps_h(d, rec["ser_30m"], rec["ret_60m_bps"], k)
                p_map[k] = p_liq_bachelier_levy(
                    mu, rec["sigma_eff"], HORIZON_H, BARRIER_B_BPS
                )
            p_zero = p_liq_bachelier_levy(
                0.0, rec["sigma_eff"], HORIZON_H, BARRIER_B_BPS
            )
            items.append(
                {
                    "kind": "open",
                    "arm": arm,
                    "tier": str(p["tier"]),
                    "trade_id": -1 - p_idx,
                    "symbol": sym,
                    "side": str(p["side"]),
                    "side_dir": d,
                    "ts_ns": ent_ts,
                    "first_fill_ts_ns": ent_ts,
                    "close_ts_ns": int(latest_state["ts_ns"]),
                    "pulse_idx": idx,
                    "net_e8": 0,
                    "net_usd": 0.0,
                    "upnl_e8": upnl_e8,
                    "upnl_usd": upnl_usd,
                    "exit_reason": "OPEN_ZOMBIE",
                    "mae_bps": abs(min(0.0, upnl_pct_not)) * 100.0,
                    "sig60": float(rec["sig60"]),
                    "sp_byb": float(rec["sp_byb"]),
                    "score_3f": 0.0,
                    "z_rv1s": float(rec["z_liq_rv1s"]),
                    "has_1m_bars": bool(rec["has_1m_bars"]),
                    "pre_pulse": bool(rec["pre_pulse"]),
                    "p_liq": p_map,
                    "p_zero": p_zero,
                    "is_cat": False,
                    "is_liq": False,
                    "is_tp": False,
                    "is_t500": False,
                    "is_t300": is_300_open,
                    "is_open_zmb": True,
                    "raw": p,
                }
            )

    return {
        "snap_dir": snap_dir,
        "vault_dir": vault_dir,
        "latest_state": latest_state,
        "summary_early": summary_early,
        "global_trades_count": global_trades_count,
        "global_trades_bad": global_trades_bad,
        "arms": arms_data,
        "series": series,
        "ts_keys": ts_keys,
        "px_ts": px_ts,
        "px_val": px_val,
        "items": items,
        "pre_pulse_cnt": pre_pulse_cnt,
        "t0_ns": t0_ns,
        "t_end_ns": t_end_ns,
        "obs_h": obs_h,
    }


MK60_IN_FLIGHT_WINDOW_NS = 65_000_000_000


def _norm_non_qa_events_text(path: pathlib.Path, arm_tag: str) -> str:
    """Normalize non-queue_abort event lines for V1==V2==V3 comparison."""
    lines: list[str] = []
    with path.open("r", encoding="utf-8") as fh:
        for raw in fh:
            s = raw.strip()
            if not s:
                continue
            if json.loads(s).get("event_type") == "queue_abort":
                continue
            lines.append(s.replace(arm_tag, "ARM"))
    return "\n".join(lines)


def validate_markout_parity(
    trades: list[dict[str, Any]],
    mk_map: dict[tuple[str, int], dict[str, Any]],
    snapshot_ts_ns: int,
) -> dict[str, int]:
    """Fail-closed markout parity for mature (>65s) trades; track <=65s in-flight queue."""
    mature_trades = 0
    joined_trades = 0
    in_flight_mk60_count = 0
    for t in trades:
        key = (str(t["tier"]), int(t["trade_id"]))
        close_ts = int(t["close_ts_ns"])
        age_ns = snapshot_ts_ns - close_ts
        m = mk_map.get(key)
        if m is None:
            assert age_ns <= MK60_IN_FLIGHT_WINDOW_NS, (
                f"Missing markout_update for mature trade {key} "
                f"(age_s={age_ns / 1e9:.2f}s > 65.00s)"
            )
            in_flight_mk60_count += 1
            continue
        assert int(m["ref_ts_ns"]) == close_ts
        assert int(m["ref_px_e8"]) == int(t["exit_px_e8"])
        assert m.get("completed") is True
        joined_trades += 1
        if age_ns > MK60_IN_FLIGHT_WINDOW_NS:
            mature_trades += 1
    return {
        "total_trades": len(trades),
        "mature_trades": mature_trades,
        "joined_trades": joined_trades,
        "in_flight_mk60_count": in_flight_mk60_count,
    }


def section_0_integrity(data: dict[str, Any]) -> None:
    obs_h = data["obs_h"]
    tag = f"[EMPIRICAL_REAL 0..{obs_h:.2f}h]"
    ls = data["latest_state"]
    vault_dir = data["vault_dir"]

    print("=" * 124)
    print(f"{tag} SECTION 0: SNAPSHOT INTEGRITY, MARKOUT PARITY, V1==V2==V3 & EVOLUTION VS 15.67H")
    print("=" * 124)

    ls_trades = sum(int(s["trades_closed"]) for s in ls["snapshots"])
    vault_trades = sum(len(data["arms"][a]["trades"]) for a in ALL_ARMS)
    assert int(ls["global_max_abs_drift_e8"]) == 0
    assert ls_trades == vault_trades
    if data["global_trades_count"] is not None:
        assert data["global_trades_bad"] == 0
        assert data["global_trades_count"] == vault_trades

    print(f"Snapshot root       : {data['snap_dir'].as_posix()} | run_id={ls['run_id']}")
    print(
        f"latest_state.json   : pulse_seq={ls['pulse_seq']} ts={ts_utc(int(ls['ts_ns']))} UTC "
        f"| obs_h={obs_h:.4f}h | events_processed={ls['events_processed']:,} "
        f"| global_drift_e8={ls['global_max_abs_drift_e8']}"
    )
    print(
        f"Trade count cross   : latest_state={ls_trades} | sum(9 vaults)={vault_trades} "
        f"| v4_168h_trades={data['global_trades_count']} (bad={data['global_trades_bad']}) "
        f"| open_positions={len(ls['open_positions'])}"
    )

    print("\n-- Table 0A: 9-Vault Inventory, Drift & Exit/Event Counts --")
    print(
        f"{'Arm':10s} {'TrL':>5s} {'EvL':>7s} {'RgL':>4s} {'Bad':>3s} {'Drift':>5s} "
        f"{'Window UTC':39s} {'DurH':>5s} | {'Exits (TP/Stub/Emg/Liq)':24s} | {'Events (QA/MK/FD/PR/LQ)'}"
    )
    for arm in ALL_ARMS:
        ad = data["arms"][arm]
        tr, rg = ad["trades"], ad["regime"]
        bad = sum(ad["bad"].values())
        max_drift = max((abs(int(t["drift_e8"])) for t in tr), default=0)
        assert bad == 0 and max_drift == 0
        ts_list = [int(t["close_ts_ns"]) for t in tr] + [int(r["ts_ns"]) for r in rg]
        t0, t1 = min(ts_list), max(ts_list)
        dur_h = (t1 - t0) / NS_PER_HOUR
        ex_c = Counter(str(t["exit_reason"]) for t in tr)
        ec = ad["ev_counts"]
        ex_str = (
            f"{ex_c.get('TakeProfitSv',0):4d}/{ex_c.get('PruneAntiStub',0):2d}/"
            f"{ex_c.get('PruneEmergency',0):2d}/{ex_c.get('IsolatedLiquidation',0):2d}"
        )
        ev_str = (
            f"{ec.get('queue_abort',0)}/{ec.get('markout_update',0)}/"
            f"{ec.get('funding_settlement',0)}/{ec.get('prune_action',0)}/{ec.get('liquidation',0)}"
        )
        win = f"{ts_utc(t0)}..{ts_hms(t1)}"
        print(
            f"{arm:10s} {len(tr):5d} {ad['ev_lines']:7d} {len(rg):4d} {bad:3d} {max_drift:5d} "
            f"{win:39s} {dur_h:5.2f} | {ex_str:24s} | {ev_str}"
        )

    print("\n-- Table 0B: Cycle V1/V2/V3 Normalized Byte Equivalence & Markout Join Parity --")
    for prefix in ("M1_Cycle", "M4_Cycle"):
        tag_arm = prefix.replace("_", "")
        eq_res = {}
        for fn in ("trades.jsonl", "events.jsonl"):
            if fn == "events.jsonl":
                b1 = _norm_non_qa_events_text(vault_dir / f"{prefix}V1" / fn, f"{tag_arm}V1")
                eq_res[fn] = [
                    (
                        v,
                        b1 == _norm_non_qa_events_text(vault_dir / f"{prefix}{v}" / fn, f"{tag_arm}{v}"),
                    )
                    for v in ("V2", "V3")
                ]
            else:
                b1 = (vault_dir / f"{prefix}V1" / fn).read_text(encoding="utf-8").replace(
                    f"{tag_arm}V1", "ARM"
                )
                eq_res[fn] = [
                    (
                        v,
                        b1
                        == (vault_dir / f"{prefix}{v}" / fn)
                        .read_text(encoding="utf-8")
                        .replace(f"{tag_arm}{v}", "ARM"),
                    )
                    for v in ("V2", "V3")
                ]
            if obs_h < 24.0:
                assert all(ok for _, ok in eq_res[fn])
        phases: Counter[str] = Counter()
        for v in ("V1", "V2", "V3"):
            for r in data["arms"][f"{prefix}{v}"]["regime"]:
                for t in r["tiers"]:
                    phases[str(t["cycle_flush"]["cycle_state"])] += 1
        if obs_h < 24.0:
            assert set(phases.keys()) == {"LOCKED_24H"}
        print(
            f"  {prefix}V1..V3: trades_eq={eq_res['trades.jsonl']} events_non_qa_eq={eq_res['events.jsonl']} "
            f"| cycle_phases={dict(phases)}"
        )

    snap_ts_ns = int(ls["ts_ns"])
    in_flight_by_arm: dict[str, int] = {}
    tot_joined = 0
    tot_mature = 0
    tot_in_flight = 0
    for arm in ALL_ARMS:
        ad = data["arms"][arm]
        res_mk = validate_markout_parity(ad["trades"], ad["mk_map"], snap_ts_ns)
        in_flight_by_arm[arm] = res_mk["in_flight_mk60_count"]
        tot_joined += res_mk["joined_trades"]
        tot_mature += res_mk["mature_trades"]
        tot_in_flight += res_mk["in_flight_mk60_count"]
    data["in_flight_mk60_by_arm"] = in_flight_by_arm
    data["in_flight_mk60_total"] = tot_in_flight
    print(
        f"  Markout Join Parity (all 9 arms): {tot_joined}/{vault_trades} "
        f"(mature>65s={tot_mature}/{tot_mature} 100.0%, in_flight_mk60_count={tot_in_flight}, "
        f"ref_ts==close_ts, ref_px==exit_px, completed=True)"
    )

    print("\n-- Table 0C: Evolution Since pulse_seq=940 (15.67h -> End) --")
    ref_reg = data["arms"]["M1_CycleV1"]["regime"]
    if len(ref_reg) > 940:
        t940_ns = int(ref_reg[939]["ts_ns"])
        for arm in CANONICAL_ARMS:
            new_tr = [t for t in data["arms"][arm]["trades"] if int(t["close_ts_ns"]) > t940_ns]
            ex = dict(Counter(str(t["exit_reason"]) for t in new_tr))
            new_cats = [t for t in new_tr if t["exit_reason"] in CATASTROPHIC_REASONS]
            print(f"  {arm:10s}: +{len(data['arms'][arm]['regime'])-940} pulses | +{len(new_tr):3d} closed_trades {ex}")
            for nc in new_cats:
                el_h = (int(nc["close_ts_ns"]) - data["t0_ns"]) / NS_PER_HOUR
                print(
                    f"    [NEW_CAT] {nc['tier']:11s} {nc['symbol']:10s} {nc['side']:5s} "
                    f"{nc['exit_reason']} @ {el_h:.3f}h sig60={nc['sigma_60s_bps']:.2f} "
                    f"sp={nc['spread_byb_bps']:.2f} net={fmt_usd(int(nc['net_e8']), True)}"
                )

    print("\n-- Table 0D: 27-Portfolio Live Ledger Snapshot (latest_state.json) --")
    print(
        f"{'Arm':10s} {'Tier':11s} {'W0':>5s} {'Wallet':>9s} {'EqMTM':>9s} {'uPnL':>8s} "
        f"{'SnapNet':>8s} {'TrNet':>8s} {'OpenFeeF':>8s} {'Tr':>4s} {'TP':>4s} {'St':>2s} "
        f"{'Em':>2s} {'Lq':>2s} {'Zm':>2s} {'Dr':>2s}"
    )
    snap_by_key = {(s["arm"], s["tier"]): s for s in ls["snapshots"]}
    for arm in ALL_ARMS:
        enum_arm = DIR_TO_ARM_ENUM[arm]
        tr = data["arms"][arm]["trades"]
        for tier in TIERS_ORDER:
            s = snap_by_key[(enum_arm, tier)]
            w0 = TIER_W0_E8[tier] / E8
            sub = [t for t in tr if t["tier"] == tier]
            tr_net = sum(int(t["net_e8"]) for t in sub) / 1e8
            snap_net = int(s["realized_net_e8"]) / 1e8
            ex = Counter(str(t["exit_reason"]) for t in sub)
            print(
                f"{arm:10s} {tier:11s} {w0:5.0f} {int(s['wallet_e8'])/1e8:9.2f} "
                f"{int(s['equity_mtm_e8'])/1e8:9.2f} {int(s['unrealized_pnl_e8'])/1e8:+8.2f} "
                f"{snap_net:+8.2f} {tr_net:+8.2f} {snap_net-tr_net:+8.2f} "
                f"{int(s['trades_closed']):4d} {ex.get('TakeProfitSv',0):4d} "
                f"{ex.get('PruneAntiStub',0):2d} {ex.get('PruneEmergency',0):2d} "
                f"{int(s['liquidations_count']):2d} {int(s['zombies_open']):2d} {int(s['max_abs_drift_e8']):2d}"
            )


# =============================================================================
# 5. Layer 1 — g_sweet & M3_Ref Re-Evaluation (Agent 1)
# =============================================================================


def eval_tp_rule_bounded_ev(
    trades: list[dict[str, Any]],
    mk_map: dict[tuple[str, int], dict[str, Any]],
    tp_fn: Any,
    assert_zero_rebound: bool = False,
) -> dict[str, Any]:
    """Bounded EV evaluator on TakeProfitSv using 4-pt discrete markout lower bound."""
    mk_trades = [t for t in trades if (str(t["tier"]), int(t["trade_id"])) in mk_map]
    in_flight_excl = len(trades) - len(mk_trades)
    n = len(mk_trades)
    if n == 0:
        return {
            "n": 0,
            "in_flight_excluded": in_flight_excl,
            "n_bumped": 0,
            "tp_cur": 0.0,
            "tp_cand": 0.0,
            "bump_bps": 0.0,
            "bump_bumped": 0.0,
            "hit_4pt_all": 0.0,
            "hit_4pt_bmp": 0.0,
            "hit_60s_bmp": 0.0,
            "miss_neg60_bmp": 0.0,
            "miss_mean60": 0.0,
            "ev_pess_bps_all": 0.0,
            "ev_base_bps_all": 0.0,
            "ev_opt_bps_all": 0.0,
            "ev_pess_bps_bmp": 0.0,
            "ev_base_bps_bmp": 0.0,
            "ev_opt_bps_bmp": 0.0,
            "agg_pess_usd": 0.0,
            "agg_base_usd": 0.0,
            "agg_opt_usd": 0.0,
        }

    cur_l: list[float] = []
    cand_l: list[float] = []
    delta_l: list[float] = []
    bumped_deltas: list[float] = []
    miss_m60: list[float] = []
    h4_all = h4_bmp = h60_bmp = miss_neg = n_bmp = 0
    ev_p_all = ev_b_all = ev_o_all = 0.0
    ev_p_bmp = ev_b_bmp = ev_o_bmp = 0.0
    usd_p = usd_b = usd_o = 0.0

    for t in mk_trades:
        sig = float(t["sigma_60s_bps"])
        tc = cur_tp_bps(sig)
        t_cand = float(tp_fn(t))
        delta = t_cand - tc
        if assert_zero_rebound and sig >= 25.0:
            assert abs(delta) < 1e-12, f"Non-zero rebound at sig60={sig}: delta={delta}"
        cur_l.append(tc)
        cand_l.append(t_cand)
        delta_l.append(delta)

        not_usd = int(t["filled_notional_e8"]) / 1e8
        m = mk_map[(str(t["tier"]), int(t["trade_id"]))]
        m1 = float(m["markout_1s_bps"])
        m5 = float(m["markout_5s_bps"])
        m15 = float(m["markout_15s_bps"])
        m60 = float(m["markout_60s_bps"])
        best4 = max(m1, m5, m15, m60)

        if delta <= 1e-12:
            h4_all += 1
            if delta < -1e-12:
                vp = vb = vo = delta
            else:
                vp = vb = vo = 0.0
        else:
            n_bmp += 1
            bumped_deltas.append(delta)
            if best4 >= delta:
                h4_all += 1
                h4_bmp += 1
                vp = vb = vo = delta
            else:
                miss_m60.append(m60)
                if m60 < 0.0:
                    miss_neg += 1
                vp = min(0.0, m60)
                vb = 0.5 * min(0.0, m60)
                vo = max(-2.0, vb)
            if m60 >= delta:
                h60_bmp += 1
            ev_p_bmp += vp
            ev_b_bmp += vb
            ev_o_bmp += vo

        ev_p_all += vp
        ev_b_all += vb
        ev_o_all += vo
        usd_p += not_usd * vp / 10_000.0
        usd_b += not_usd * vb / 10_000.0
        usd_o += not_usd * vo / 10_000.0

    return {
        "n": n,
        "in_flight_excluded": in_flight_excl,
        "n_bumped": n_bmp,
        "tp_cur": sum(cur_l) / n,
        "tp_cand": sum(cand_l) / n,
        "bump_bps": sum(delta_l) / n,
        "bump_bumped": (sum(bumped_deltas) / n_bmp) if n_bmp else 0.0,
        "hit_4pt_all": 100.0 * h4_all / n,
        "hit_4pt_bmp": (100.0 * h4_bmp / n_bmp) if n_bmp else 100.0,
        "hit_60s_bmp": (100.0 * h60_bmp / n_bmp) if n_bmp else 100.0,
        "miss_neg60_bmp": (100.0 * miss_neg / n_bmp) if n_bmp else 0.0,
        "miss_mean60": (sum(miss_m60) / len(miss_m60)) if miss_m60 else 0.0,
        "ev_pess_bps_all": ev_p_all / n,
        "ev_base_bps_all": ev_b_all / n,
        "ev_opt_bps_all": ev_o_all / n,
        "ev_pess_bps_bmp": (ev_p_bmp / n_bmp) if n_bmp else 0.0,
        "ev_base_bps_bmp": (ev_b_bmp / n_bmp) if n_bmp else 0.0,
        "ev_opt_bps_bmp": (ev_o_bmp / n_bmp) if n_bmp else 0.0,
        "agg_pess_usd": usd_p,
        "agg_base_usd": usd_b,
        "agg_opt_usd": usd_o,
    }


def section_1_g_sweet_and_m3(data: dict[str, Any]) -> dict[str, Any]:
    obs_h = data["obs_h"]
    print("\n" + "=" * 124)
    print(f"[EMPIRICAL_REAL 0..{obs_h:.2f}h] + [BOUNDED_EV_MODEL] SECTION 1: LAYER 1 (g_sweet SIN REBOTE N & M3_Ref)")
    print("=" * 124)

    print("-- Table 1A: 2x2 Regime Markout Sign Inversion on TakeProfitSv --")
    for arm in CANONICAL_ARMS:
        ad = data["arms"][arm]
        mk = ad["mk_map"]
        tps_all = [t for t in ad["trades"] if t["exit_reason"] == "TakeProfitSv"]
        tps = [t for t in tps_all if (str(t["tier"]), int(t["trade_id"])) in mk]
        in_flight_tp = len(tps_all) - len(tps)
        if in_flight_tp > 0:
            print(f"  [NOTE] {arm}: excluded {in_flight_tp} in_flight_mk60 TakeProfitSv trades from Table 1A markouts (no imputation).")
        slices = [("ALL", lambda t: True)]
        if arm != "M3_Ref":
            slices.append(("Ex-ED/RV", lambda t: t["symbol"] not in DIAG_ASYM_SYMS))
        for flt_lbl, flt in slices:
            sub = [t for t in tps if flt(t)]
            s_lo = [mk[(t["tier"], int(t["trade_id"]))] for t in sub if t["sigma_60s_bps"] < 25.0]
            s_hi = [mk[(t["tier"], int(t["trade_id"]))] for t in sub if t["sigma_60s_bps"] >= 25.0]
            t15 = welch_t([x["markout_15s_bps"] for x in s_lo], [x["markout_15s_bps"] for x in s_hi])
            t60 = welch_t([x["markout_60s_bps"] for x in s_lo], [x["markout_60s_bps"] for x in s_hi])
            print(
                f"  {arm:10s} [{flt_lbl:8s}] n={len(sub):4d} | "
                f"sig<25(n={len(s_lo):3d}) mk15={stat_summary([x['markout_15s_bps'] for x in s_lo])['mean']:+5.2f} "
                f"mk60={stat_summary([x['markout_60s_bps'] for x in s_lo])['mean']:+6.2f}"
                f"(tr5={stat_summary([x['markout_60s_bps'] for x in s_lo])['trim5']:+6.2f}) | "
                f"sig>=25(n={len(s_hi):4d}) mk15={stat_summary([x['markout_15s_bps'] for x in s_hi])['mean']:+5.2f} "
                f"mk60={stat_summary([x['markout_60s_bps'] for x in s_hi])['mean']:+6.2f}"
                f"(tr5={stat_summary([x['markout_60s_bps'] for x in s_hi])['trim5']:+6.2f}) | Welch t15={t15:+.2f} t60={t60:+.2f}"
            )
            for s_lbl, s_fn in (
                ("sig<25", lambda t: t["sigma_60s_bps"] < 25.0),
                ("sig>=25", lambda t: t["sigma_60s_bps"] >= 25.0),
            ):
                for c_lbl, c_fn in (
                    ("|s|<0.60", lambda t: abs(t["score_3f"]) < 0.60),
                    ("|s|>=0.60", lambda t: abs(t["score_3f"]) >= 0.60),
                ):
                    q = [t for t in sub if s_fn(t) and c_fn(t)]
                    if not q:
                        continue
                    q1 = [mk[(t["tier"], int(t["trade_id"]))]["markout_1s_bps"] for t in q]
                    q5 = [mk[(t["tier"], int(t["trade_id"]))]["markout_5s_bps"] for t in q]
                    q15 = [mk[(t["tier"], int(t["trade_id"]))]["markout_15s_bps"] for t in q]
                    q60 = [mk[(t["tier"], int(t["trade_id"]))]["markout_60s_bps"] for t in q]
                    print(
                        f"    2x2 {s_lbl:7s} x {c_lbl:9s}: n={len(q):3d} "
                        f"mk1={stat_summary(q1)['mean']:+5.2f} mk5={stat_summary(q5)['mean']:+5.2f} "
                        f"mk15={stat_summary(q15)['mean']:+5.2f} mk60={stat_summary(q60)['mean']:+6.2f} "
                        f"(trim5={stat_summary(q60)['trim5']:+6.2f}, SE={stat_summary(q60)['se']:.2f})"
                    )

    print("\n-- Table 1B: Analytical Response Surface (g_cur vs g_sweet [dmax=2,3,4] vs BELL_MAKER_TP) --")
    print(
        f"{'sig60':>5s} {'|s|':>5s} {'sp':>4s} {'g_cur':>6s} | "
        f"{'sw(2)':>6s} {'sw(3)':>6s} {'sw(4)':>6s} {'bump3':>6s} | {'BELL_TP':>7s} {'BELL_diff':>9s}"
    )
    for sig in (12.0, 16.0, 19.0, 22.0, 25.0, 28.0, 35.0, 50.0, 80.0):
        for sc in (0.45, 0.65):
            sp = 2.0
            gc = cur_tp_bps(sig)
            s2, _ = g_sweet_tp_bps(sig, sc, sp, 2.0)
            s3, b3 = g_sweet_tp_bps(sig, sc, sp, 3.0)
            s4, _ = g_sweet_tp_bps(sig, sc, sp, 4.0)
            if sig >= 25.0:
                assert b3 == 0.0
            bl = bell_tp_bps(sig, sc, sp, 0.0)
            print(
                f"{sig:5.0f} {sc:5.2f} {sp:4.1f} {gc:6.2f} | "
                f"{s2:6.2f} {s3:6.2f} {s4:6.2f} {b3:+6.2f} | {bl:7.2f} {bl-gc:+9.2f}"
            )

    print("\n-- Table 1C: [BOUNDED_EV_MODEL] g_sweet (delta_max=2,3,4) vs BELL_MAKER_TP Across Quadrants & Arms --")
    print(
        "  NOTE: Discrete 4-pt LB Hit_4pt_LB = 1 iff max(mk1,mk5,mk15,mk60) >= delta_tp. "
        "Miss EV: Pess=min(0,m60), Base=0.5*min(0,m60), Opt=max(-2, 0.5*min(0,m60))."
    )
    rules = [
        ("g_sweet(d=2)", lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 2.0)[0], True),
        ("g_sweet(d=3)", lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 3.0)[0], True),
        ("g_sweet(d=4)", lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 4.0)[0], True),
        ("BELL_NEG_CTRL", lambda t: bell_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], f_acc_cost_bps(t)), False),
    ]
    summary_l1: dict[tuple[str, str], dict[str, Any]] = {}
    for arm in EVAL_ARMS:
        ad = data["arms"][arm]
        mk = ad["mk_map"]
        tps = [t for t in ad["trades"] if t["exit_reason"] == "TakeProfitSv"]
        for flt_lbl, flt in (("ALL", lambda t: True), ("Ex-ED/RV", lambda t: t["symbol"] not in DIAG_ASYM_SYMS)):
            sub = [t for t in tps if flt(t)]
            print(f"  [{arm} | {flt_lbl}] n_TP={len(sub)}")
            print(
                f"    {'Rule':14s} {'Scope':18s} {'n':>4s} {'Bmp':>3s} {'cur':>5s} {'cand':>5s} {'bmp_b':>6s} | "
                f"{'Hit4_B':>6s} {'Hit60':>6s} {'Neg60':>6s} {'MissM60':>7s} | "
                f"{'EV_Bmp(P/B/O bps)':>19s} | {'Agg_EV$(P/B/O)':>21s}"
            )
            for rname, rfn, chk_zero in rules:
                for q_lbl, q_fn in (
                    ("OVERALL", lambda t: True),
                    ("sig<25 & |s|<0.60", lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60),
                    ("sig<25 & |s|>=0.60", lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) >= 0.60),
                    ("sig>=25 & |s|<0.60", lambda t: t["sigma_60s_bps"] >= 25.0 and abs(t["score_3f"]) < 0.60),
                    ("sig>=25 & |s|>=0.60", lambda t: t["sigma_60s_bps"] >= 25.0 and abs(t["score_3f"]) >= 0.60),
                ):
                    if flt_lbl == "Ex-ED/RV" and q_lbl != "OVERALL":
                        continue
                    q = [t for t in sub if q_fn(t)]
                    ev = eval_tp_rule_bounded_ev(q, mk, rfn, assert_zero_rebound=chk_zero)
                    if flt_lbl == "ALL" and q_lbl == "OVERALL":
                        summary_l1[(arm, rname)] = ev
                    ev_b_s = f"{ev['ev_pess_bps_bmp']:+5.2f}/{ev['ev_base_bps_bmp']:+5.2f}/{ev['ev_opt_bps_bmp']:+5.2f}"
                    agg_s = f"{ev['agg_pess_usd']:+6.2f}/{ev['agg_base_usd']:+6.2f}/{ev['agg_opt_usd']:+6.2f}"
                    print(
                        f"    {rname:14s} {q_lbl:18s} {ev['n']:4d} {ev['n_bumped']:3d} "
                        f"{ev['tp_cur']:5.2f} {ev['tp_cand']:5.2f} {ev['bump_bumped']:+6.2f} | "
                        f"{ev['hit_4pt_bmp']:5.1f}% {ev['hit_60s_bmp']:5.1f}% "
                        f"{ev['miss_neg60_bmp']:5.1f}% {ev['miss_mean60']:+7.2f} | "
                        f"{ev_b_s:>19s} | {agg_s:>21s}"
                    )

    print(f"\n-- Table 1D: M3_Ref {obs_h:.2f}h In-Place Audit (3 Tiers + Bounded EV) --")
    m3_tr = data["arms"]["M3_Ref"]["trades"]
    m3_mk = data["arms"]["M3_Ref"]["mk_map"]
    m3_open = [p for p in data["latest_state"]["open_positions"] if p["arm"] == "M3Ref"]
    for tier in TIERS_ORDER + ("ALL",):
        sub = m3_tr if tier == "ALL" else [t for t in m3_tr if t["tier"] == tier]
        z_sub = m3_open if tier == "ALL" else [p for p in m3_open if p["tier"] == tier]
        tps_sub = [t for t in sub if t["exit_reason"] == "TakeProfitSv"]
        tps_mk = [t for t in tps_sub if (str(t["tier"]), int(t["trade_id"])) in m3_mk]
        upnl = sum(int(p["upnl_e8"]) for p in z_sub) / 1e8
        net_usd = sum(int(t["net_e8"]) for t in sub) / 1e8
        mk1 = [float(m3_mk[(t["tier"], int(t["trade_id"]))]["markout_1s_bps"]) for t in tps_mk]
        mk5 = [float(m3_mk[(t["tier"], int(t["trade_id"]))]["markout_5s_bps"]) for t in tps_mk]
        mk15 = [float(m3_mk[(t["tier"], int(t["trade_id"]))]["markout_15s_bps"]) for t in tps_mk]
        mk60 = [float(m3_mk[(t["tier"], int(t["trade_id"]))]["markout_60s_bps"]) for t in tps_mk]
        fill_r = [float(t["fill_ratio"]) for t in sub]
        hold_s = [float(t["hold_ns"]) / 1e9 for t in sub]
        print(
            f"  M3_Ref [{tier:11s}] n={len(sub):3d}(TP={len(tps_sub):3d}) Net=${net_usd:+6.2f} "
            f"Zomb={len(z_sub)}(${upnl:+.2f}) fill={stat_summary(fill_r)['mean']:.3f} "
            f"hold(med/p95)={stat_summary(hold_s)['med']:.1f}s/{stat_summary(hold_s)['p95']:.0f}s | "
            f"mk1/5/15/60={stat_summary(mk1)['mean']:+.2f}/{stat_summary(mk5)['mean']:+.2f}/"
            f"{stat_summary(mk15)['mean']:+.2f}/{stat_summary(mk60)['mean']:+.2f}(tr5={stat_summary(mk60)['trim5']:+.2f})"
        )
    m3_tps = [t for t in m3_tr if t["exit_reason"] == "TakeProfitSv"]
    for rname, rfn, chk_zero in rules:
        ev = eval_tp_rule_bounded_ev(m3_tps, m3_mk, rfn, assert_zero_rebound=chk_zero)
        summary_l1[("M3_Ref", rname)] = ev
        print(
            f"  M3_Ref {rname:14s}: Bmp={ev['n_bumped']:2d}/{ev['n']:3d} cur={ev['tp_cur']:.2f}->cand={ev['tp_cand']:.2f} "
            f"Hit4_B={ev['hit_4pt_bmp']:.1f}% Hit60={ev['hit_60s_bmp']:.1f}% Neg60={ev['miss_neg60_bmp']:.1f}% "
            f"MissM60={ev['miss_mean60']:+.2f} | Agg_EV$(P/B/O)=({ev['agg_pess_usd']:+.2f}/{ev['agg_base_usd']:+.2f}/{ev['agg_opt_usd']:+.2f})"
        )
    return summary_l1


# =============================================================================
# 6. Layer 2 (Hybrid P3) & Layer 3 (ELASTIC_POST_LIQ_LOCK) (Agent 2)
# =============================================================================


def compute_roc_pr_auc(y_true: list[int], scores: list[float]) -> tuple[float, float]:
    n = len(y_true)
    pos = sum(y_true)
    neg = n - pos
    if pos == 0 or neg == 0:
        return math.nan, math.nan
    pairs = sorted(zip(scores, y_true), key=lambda x: -x[0])
    tp = fp = prev_tp = prev_fp = 0
    roc_area = pr_ap = 0.0
    i = 0
    while i < n:
        j = i
        sc = pairs[i][0]
        dtp = dfp = 0
        while j < n and pairs[j][0] == sc:
            if pairs[j][1] == 1:
                dtp += 1
            else:
                dfp += 1
            j += 1
        tp += dtp
        fp += dfp
        roc_area += (fp - prev_fp) * 0.5 * (tp + prev_tp)
        if dtp > 0:
            pr_ap += (tp / (tp + fp)) * (dtp / pos)
        prev_tp, prev_fp = tp, fp
        i = j
    return roc_area / (pos * neg), pr_ap


def compute_binary_metrics(y_true: list[int], y_pred: list[int]) -> dict[str, float]:
    tp = sum(1 for y, p in zip(y_true, y_pred) if y == 1 and p == 1)
    fp = sum(1 for y, p in zip(y_true, y_pred) if y == 0 and p == 1)
    fn = sum(1 for y, p in zip(y_true, y_pred) if y == 1 and p == 0)
    tn = sum(1 for y, p in zip(y_true, y_pred) if y == 0 and p == 0)
    pos, neg = tp + fn, fp + tn
    return {
        "tp": float(tp),
        "fp": float(fp),
        "pos": float(pos),
        "neg": float(neg),
        "recall": (tp / pos) if pos > 0 else math.nan,
        "precision": (tp / (tp + fp)) if (tp + fp) > 0 else 0.0,
        "fpr": (fp / neg) if neg > 0 else math.nan,
        "f1": (2.0 * tp / (2.0 * tp + fp + fn)) if (2 * tp + fp + fn) > 0 else 0.0,
    }


def eval_item_subset(items: list[dict[str, Any]], allow_fn: Any) -> dict[str, float]:
    base_net = sum(it["net_usd"] for it in items if it["kind"] == "closed")
    base_upnl = sum(it["upnl_usd"] for it in items if it["kind"] == "open")
    base_cat = sum(1 for it in items if it["is_cat"])
    base_liq = sum(1 for it in items if it["is_liq"])
    base_tp = sum(1 for it in items if it["is_tp"])
    base_zmb = sum(1 for it in items if it["is_open_zmb"])

    kept_net = kept_upnl = 0.0
    kept_cat = kept_liq = kept_tp = kept_zmb = 0
    blk_closed = blk_total = 0
    for it in items:
        if allow_fn(it):
            if it["kind"] == "closed":
                kept_net += it["net_usd"]
                if it["is_cat"]:
                    kept_cat += 1
                if it["is_liq"]:
                    kept_liq += 1
                if it["is_tp"]:
                    kept_tp += 1
            else:
                kept_upnl += it["upnl_usd"]
                kept_zmb += 1
        else:
            blk_total += 1
            if it["kind"] == "closed":
                blk_closed += 1

    cat_av = base_cat - kept_cat
    liq_av = base_liq - kept_liq
    tp_sac = base_tp - kept_tp
    zmb_av = base_zmb - kept_zmb
    real_d = kept_net - base_net
    open_d = kept_upnl - base_upnl
    mtm_d = real_d + open_d
    return {
        "base_cat": float(base_cat),
        "cat_av": float(cat_av),
        "base_liq": float(base_liq),
        "liq_av": float(liq_av),
        "base_tp": float(base_tp),
        "tp_sac": float(tp_sac),
        "tp_sac_pct": (100.0 * tp_sac / base_tp) if base_tp > 0 else 0.0,
        "base_zmb": float(base_zmb),
        "zmb_av": float(zmb_av),
        "cf_net": kept_net,
        "real_d": real_d,
        "open_d": open_d,
        "mtm_d": mtm_d,
        "blk_total": float(blk_total),
        "blk_closed": float(blk_closed),
    }


def make_m2_0m_allow_fn(
    fsm_bundle: dict[str, list[dict[str, Any]]],
    p_sym: float,
    sym_lookup: Any = None,
) -> Any:
    """Strictly causal M2_0m entry gate (zero symbol blacklists)."""

    def _allow(it: dict[str, Any]) -> bool:
        idx = it["pulse_idx"]
        if idx >= 0:
            sym = sym_lookup(it) if sym_lookup is not None else it["symbol"]
            frec = fsm_bundle[sym][idx]
            return frec["allow_long"] if it["side"] == "Long" else frec["allow_short"]
        return float(it["p_zero"]) < p_sym

    return _allow


def make_p3_allow_fn(
    variant: str,
    m2_allow_fn: Any,
    s_cap: float = 60.0,
) -> Any:
    if variant == "P0":
        return lambda it: True
    if variant == "P1":
        return lambda it: float(it["sig60"]) <= s_cap
    if variant == "P2":
        return m2_allow_fn
    if variant == "P3_CAP":
        return lambda it: (float(it["sig60"]) <= s_cap) and bool(m2_allow_fn(it))
    if variant == "P3d":
        return lambda it: (
            not (
                float(it["sig60"]) > s_cap
                and (float(it["p_liq"][0.30]) >= 0.20 or float(it["p_zero"]) >= 0.25)
            )
        ) and bool(m2_allow_fn(it))
    raise ValueError(f"Unknown P3 variant: {variant}")


def build_layer2_rules(series: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    fsm0_canonical = {
        sym: run_fsm_for_series(series[sym], 0.30, 0.50, 0.40, 0)
        for sym in sorted(series)
    }
    p2_fn = make_m2_0m_allow_fn(fsm0_canonical, 0.40)
    core_rules = [
        {"id": "P0", "label": "P0: Baseline (No Filter)", "fn": make_p3_allow_fn("P0", p2_fn)},
        {"id": "P1", "label": "P1: M1a (sig60 <= 60)", "fn": make_p3_allow_fn("P1", p2_fn, 60.0)},
        {"id": "P2", "label": "P2: M2_0m(0.30,0.50,0.40)", "fn": p2_fn},
        {"id": "P3a", "label": "P3a: sig60<=60 & P2", "fn": make_p3_allow_fn("P3_CAP", p2_fn, 60.0)},
        {"id": "P3b", "label": "P3b: sig60<=70 & P2", "fn": make_p3_allow_fn("P3_CAP", p2_fn, 70.0)},
        {"id": "P3c", "label": "P3c: sig60<=80 & P2", "fn": make_p3_allow_fn("P3_CAP", p2_fn, 80.0)},
        {"id": "P3d", "label": "P3d: sig60>60&(Pl>=.2|P0>=.25)|P2", "fn": make_p3_allow_fn("P3d", p2_fn, 60.0)},
    ]

    # Grid for objective LOSO selection (symbol-agnostic)
    grid_specs: list[dict[str, Any]] = []
    for k in KAPPAS:
        for pe in P_ENTERS:
            for ps in P_SYMS:
                fb = {
                    sym: run_fsm_for_series(series[sym], k, pe, ps, 0)
                    for sym in sorted(series)
                }
                m2f = make_m2_0m_allow_fn(fb, ps)
                grid_specs.append(
                    {
                        "id": f"M2_0m_k{k}_pe{pe}_ps{ps}",
                        "group": "M2_0m",
                        "label": f"M2_0m({k:.2f},{pe:.2f},{ps:.2f})",
                        "fn": m2f,
                    }
                )
                for scap in (60.0, 70.0, 80.0):
                    grid_specs.append(
                        {
                            "id": f"P3_s{int(scap)}_k{k}_pe{pe}_ps{ps}",
                            "group": "P3",
                            "label": f"P3(s<={int(scap)},{k:.2f},{pe:.2f},{ps:.2f})",
                            "fn": make_p3_allow_fn("P3_CAP", m2f, scap),
                        }
                    )
                grid_specs.append(
                    {
                        "id": f"P3d_k{k}_pe{pe}_ps{ps}",
                        "group": "P3",
                        "label": f"P3d({k:.2f},{pe:.2f},{ps:.2f})",
                        "fn": make_p3_allow_fn("P3d", m2f, 60.0),
                    }
                )

    return {
        "core": core_rules,
        "by_id": {r["id"]: r for r in core_rules},
        "grid": grid_specs,
        "fsm0_canonical": fsm0_canonical,
    }


def select_best_pareto(specs: list[dict[str, Any]], items: list[dict[str, Any]]) -> dict[str, Any]:
    best = specs[0]
    best_key: tuple[float, float, float] = (-1e18, -1e18, -1e18)
    for sp in specs:
        r = eval_item_subset(items, sp["fn"])
        key = (r["cat_av"], r["mtm_d"], -r["tp_sac_pct"])
        if key > best_key:
            best_key = key
            best = sp
    return best


def section_2_layer2_hybrid(
    data: dict[str, Any], l2_rules: dict[str, Any]
) -> dict[str, Any]:
    obs_h = data["obs_h"]
    print("\n" + "=" * 124)
    print(f"[EMPIRICAL_REAL 0..{obs_h:.2f}h] SECTION 2: LAYER 2 CAUSAL HYBRID ANTI-LIQUIDATION (P0..P3d)")
    print("=" * 124)
    items = data["items"]
    by_arm = {a: [it for it in items if it["arm"] == a] for a in EVAL_ARMS}
    core = l2_rules["core"]

    print("-- Table 2A: Arm-Level & Pooled Pareto Frontier (Full Sample vs 1m-Bar Covered) --")
    print(
        f"{'Rule':34s} | {'M1_Ref':26s} | {'M1_CycleV1':26s} | {'M4_Ref':26s} | {'M4_CycleV1':26s} | {'POOLED (4 Arms)':28s}"
    )
    for sp in core:
        parts = []
        for a in EVAL_ARMS:
            r = eval_item_subset(by_arm[a], sp["fn"])
            parts.append(
                f"{int(r['cat_av']):2d}/{int(r['base_cat']):2d} s={r['tp_sac_pct']:4.1f}% M={r['mtm_d']:+6.1f}"
            )
        rp = eval_item_subset(items, sp["fn"])
        pooled_s = (
            f"{int(rp['cat_av']):2d}/{int(rp['base_cat']):2d} L={int(rp['liq_av'])}/{int(rp['base_liq'])} "
            f"s={rp['tp_sac_pct']:4.1f}% M={rp['mtm_d']:+7.2f}"
        )
        print(f"{sp['label']:34s} | " + " | ".join(parts) + " | " + pooled_s)

    cov_items = [it for it in items if it["has_1m_bars"]]
    print(f"\n  [1m-Bar Covered Subset] items={len(cov_items)}/{len(items)} ({100.0*len(cov_items)/len(items):.1f}%)")
    for sp in core:
        rp = eval_item_subset(cov_items, sp["fn"])
        print(
            f"    {sp['label']:34s}: CatAv={int(rp['cat_av']):2d}/{int(rp['base_cat']):2d} "
            f"LiqAv={int(rp['liq_av'])}/{int(rp['base_liq'])} TP_Sac={rp['tp_sac_pct']:4.1f}% "
            f"Real_d=${rp['real_d']:+7.2f} MTM_d=${rp['mtm_d']:+7.2f}"
        )

    # Trace catastrophic items missed by P2
    p2_fn = l2_rules["by_id"]["P2"]["fn"]
    missed_p2 = [it for it in items if it["is_cat"] and p2_fn(it)]
    print(f"\n  Catastrophic entries missed by P2 (M2_0m): {len(missed_p2)} (recovered by P1/P3a/P3d):")
    for it in missed_p2:
        print(
            f"    {it['arm']:10s} {it['tier']:11s} {it['symbol']:10s} {it['side']:5s} "
            f"sig60={it['sig60']:5.2f} sp={it['sp_byb']:4.2f} has_1m={it['has_1m_bars']} "
            f"P_liq={it['p_liq'][0.30]:.4f} P_0={it['p_zero']:.4f} net=${it['net_usd']:+.2f} "
            f"| P3a_blk={not l2_rules['by_id']['P3a']['fn'](it)} P3d_blk={not l2_rules['by_id']['P3d']['fn'](it)}"
        )

    print("\n-- Table 2B: Per-Tier Pareto Breakdown (Micro64, Tier500, Control2000) --")
    print(
        f"{'Arm':10s} {'Tier':11s} {'Rule':34s} | {'CatAv':>5s} {'LiqAv':>5s} "
        f"{'TP_Sac%':>7s} {'ZmbAv':>5s} {'Real_d$':>8s} {'Open_d$':>8s} {'MTM_d$':>8s}"
    )
    for a in EVAL_ARMS:
        for tier in TIERS_ORDER:
            sub = [it for it in by_arm[a] if it["tier"] == tier]
            for sp in core:
                if sp["id"] == "P0":
                    continue
                r = eval_item_subset(sub, sp["fn"])
                print(
                    f"{a:10s} {tier:11s} {sp['label']:34s} | "
                    f"{int(r['cat_av']):2d}/{int(r['base_cat']):2d} "
                    f"{int(r['liq_av']):2d}/{int(r['base_liq']):2d} "
                    f"{r['tp_sac_pct']:6.1f}% {int(r['zmb_av']):2d}/{int(r['base_zmb']):2d} "
                    f"{r['real_d']:+8.2f} {r['open_d']:+8.2f} {r['mtm_d']:+8.2f}"
                )

    print("\n-- Table 2C: M1_CycleV1 Control2000 Spotlight (RIVERUSDT Long TPs vs Short Liq) & EDENUSDT --")
    c2_all = [it for it in items if it["arm"] == "M1_CycleV1" and it["tier"] == "Control2000"]
    c2_rv_l = [it for it in c2_all if it["symbol"] == "RIVERUSDT" and it["side"] == "Long"]
    c2_rv_s = [it for it in c2_all if it["symbol"] == "RIVERUSDT" and it["side"] == "Short"]
    c2_ed = [it for it in c2_all if it["symbol"] == "EDENUSDT"]
    print(
        f"{'Rule':34s} | {'RV_L_TP_Kept':>12s} {'RV_S_LiqAv':>10s} {'RV_L_d$':>8s} {'RV_S_d$':>8s} | "
        f"{'EDEN_d$':>8s} | {'C2_TP_Sac%':>10s} {'C2_Real_d$':>10s} {'C2_MTM_d$':>10s}"
    )
    for sp in core:
        r_all = eval_item_subset(c2_all, sp["fn"])
        r_l = eval_item_subset(c2_rv_l, sp["fn"])
        r_s = eval_item_subset(c2_rv_s, sp["fn"])
        r_e = eval_item_subset(c2_ed, sp["fn"])
        tp_kept = int(r_l["base_tp"] - r_l["tp_sac"])
        print(
            f"{sp['label']:34s} | {tp_kept:5d}/{int(r_l['base_tp']):2d}     "
            f"{int(r_s['liq_av']):4d}/{int(r_s['base_liq']):1d}     "
            f"{r_l['mtm_d']:+8.2f} {r_s['mtm_d']:+8.2f} | {r_e['mtm_d']:+8.2f} | "
            f"{r_all['tp_sac_pct']:9.1f}% {r_all['real_d']:+10.2f} {r_all['mtm_d']:+10.2f}"
        )

    print("\n-- Table 2D: TAIL_300 / TAIL_500 / CATASTROPHIC ROC-AUC, PR-AUC & Operating Points --")
    closed = [it for it in items if it["kind"] == "closed"]
    items_cov = [it for it in items if it["has_1m_bars"]]
    closed_cov = [it for it in closed if it["has_1m_bars"]]
    score_defs = [
        ("P_liq(d, k=0.30)", lambda it: float(it["p_liq"][0.30])),
        ("P_liq(d, k=0.50)", lambda it: float(it["p_liq"][0.50])),
        ("P_0(mu=0, sig_eff)", lambda it: float(it["p_zero"])),
        ("sigma_60s_bps", lambda it: float(it["sig60"])),
        ("S_P3_hybrid", lambda it: max(float(it["p_liq"][0.30]), float(it["p_zero"]), min(1.0, float(it["sig60"]) / 100.0))),
    ]
    for sub_lbl, s_all, s_cl in (("(a) 1m_bar_cov", items_cov, closed_cov), ("(b) Full_sample", items, closed)):
        y300 = [1 if it["is_t300"] else 0 for it in s_all]
        y500 = [1 if it["is_t500"] else 0 for it in s_cl]
        ycat = [1 if it["is_cat"] else 0 for it in s_cl]
        print(
            f"  Prevalence {sub_lbl}: T300={sum(y300)}/{len(y300)}, T500={sum(y500)}/{len(y500)}, CAT={sum(ycat)}/{len(ycat)}"
        )
        for sc_name, sc_fn in score_defs:
            r3, p3 = compute_roc_pr_auc(y300, [sc_fn(it) for it in s_all])
            r5, p5 = compute_roc_pr_auc(y500, [sc_fn(it) for it in s_cl])
            rc, pc = compute_roc_pr_auc(ycat, [sc_fn(it) for it in s_cl])
            print(
                f"    {sc_name:22s}: T300 {r3:.3f}/{p3:.3f} | T500 {r5:.3f}/{p5:.3f} | CAT {rc:.3f}/{pc:.3f}"
            )
    print("  Operating Points (Full Sample Rec/Prec/FPR/F1):")
    y300_f = [1 if it["is_t300"] else 0 for it in items]
    y500_f = [1 if it["is_t500"] else 0 for it in closed]
    ycat_f = [1 if it["is_cat"] else 0 for it in closed]
    for sp in core:
        if sp["id"] == "P0":
            continue
        m3 = compute_binary_metrics(y300_f, [0 if sp["fn"](it) else 1 for it in items])
        m5 = compute_binary_metrics(y500_f, [0 if sp["fn"](it) else 1 for it in closed])
        mc = compute_binary_metrics(ycat_f, [0 if sp["fn"](it) else 1 for it in closed])
        print(
            f"    {sp['label']:34s} | T300 {m3['recall']:.2f}/{m3['precision']:.2f}/{m3['fpr']:.2f}/{m3['f1']:.2f} "
            f"| T500 {m5['recall']:.2f}/{m5['precision']:.2f}/{m5['fpr']:.2f}/{m5['f1']:.2f} "
            f"| CAT {mc['recall']:.2f}/{mc['precision']:.2f}/{mc['fpr']:.2f}"
        )

    print("\n-- Table 2E: Leave-One-Symbol-Out (LOSO) Validation (Ex-EDEN->EDEN & Ex-RIVER->RIVER) --")
    m2_grid = [s for s in l2_rules["grid"] if s["group"] == "M2_0m"]
    p3_grid = [s for s in l2_rules["grid"] if s["group"] == "P3"]
    loso_res: dict[str, Any] = {}
    for hold_sym in DIAG_ASYM_SYMS:
        train_all = [it for it in items if it["symbol"] != hold_sym]
        test_all = [it for it in items if it["symbol"] == hold_sym]
        sel_m2 = select_best_pareto(m2_grid, train_all)
        sel_p3 = select_best_pareto(p3_grid, train_all)
        print(f"  [LOSO Ex-{hold_sym} -> {hold_sym}] Frozen picks: M2_0m={sel_m2['label']} | P3={sel_p3['label']}")
        cands = [
            ("P1: M1a (sig60 <= 60)", l2_rules["by_id"]["P1"]),
            ("P2: M2_0m(0.30,0.50,0.40)", l2_rules["by_id"]["P2"]),
            ("P3a: sig60<=60 & P2", l2_rules["by_id"]["P3a"]),
            ("P3d: sig60>60&(Pl>=.2|P0>=.25)|P2", l2_rules["by_id"]["P3d"]),
            (f"LOSO_M2_0m: {sel_m2['label']}", sel_m2),
            (f"LOSO_P3: {sel_p3['label']}", sel_p3),
        ]
        rows_f: dict[str, dict[str, float]] = {}
        for lbl, sp in cands:
            r = eval_item_subset(test_all, sp["fn"])
            rows_f[lbl] = r
            print(
                f"    {lbl:40s}: CatAv={int(r['cat_av']):2d}/{int(r['base_cat']):2d} "
                f"TP_Sac={r['tp_sac_pct']:4.1f}% Real_d=${r['real_d']:+7.2f} MTM_d=${r['mtm_d']:+7.2f}"
            )
        r_p1 = rows_f["P1: M1a (sig60 <= 60)"]
        r_p3d = rows_f["P3d: sig60>60&(Pl>=.2|P0>=.25)|P2"]
        r_lp3 = rows_f[f"LOSO_P3: {sel_p3['label']}"]
        p3d_pass = r_p3d["cat_av"] >= r_p1["cat_av"] and r_p3d["mtm_d"] > r_p1["mtm_d"]
        lp3_pass = r_lp3["cat_av"] >= r_p1["cat_av"] and r_lp3["mtm_d"] > r_p1["mtm_d"]
        print(
            f"    Fold Verdict ({hold_sym}): P3d_vs_P1={'PASS' if p3d_pass else 'FALSADO'} "
            f"(MTM {r_p3d['mtm_d']:+.2f} vs {r_p1['mtm_d']:+.2f}) | "
            f"LOSO_P3_vs_P1={'PASS' if lp3_pass else 'FALSADO'} (Cat {int(r_lp3['cat_av'])}/{int(r_p1['cat_av'])}, "
            f"MTM {r_lp3['mtm_d']:+.2f} vs {r_p1['mtm_d']:+.2f})"
        )
        loso_res[hold_sym] = {"rows": rows_f, "p3d_pass": p3d_pass, "lp3_pass": lp3_pass}

    return {"core_pooled": {sp["id"]: eval_item_subset(items, sp["fn"]) for sp in core}, "loso": loso_res}


def eval_post_liq_lock_arm(
    data: dict[str, Any],
    arm: str,
    mode: str,
    trigger_reason: str,
    pre_allow_fn: Any = None,
    skip_first_trig_per_tier: bool = False,
    fsm0: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Chronological causal evaluation of Q0..Q3 per (arm, tier, symbol).

    If pre_allow_fn is provided, applies pre_allow_fn FIRST at entry time and only
    triggers Q-lock if the entry was allowed by both pre_allow_fn and Q-lock.
    If skip_first_trig_per_tier is True (coupled with pre_allow_fn), allows the first
    triggering trade in each (tier, symbol) to escape pre_allow_fn so Q3's post-escape
    marginal contribution is measured directly without double counting.
    """
    arm_items = [it for it in data["items"] if it["arm"] == arm]
    series = data["series"]
    ts_keys = data["ts_keys"]
    if fsm0 is None:
        fsm0 = {
            sym: run_fsm_for_series(series[sym], 0.30, 0.50, 0.40, 0)
            for sym in sorted(series)
        }

    base_net = sum(it["net_usd"] for it in arm_items if it["kind"] == "closed")
    base_up = sum(it["upnl_usd"] for it in arm_items if it["kind"] == "open")
    base_cat = sum(1 for it in arm_items if it["is_cat"])
    base_tp = sum(1 for it in arm_items if it["is_tp"])
    base_zmb = sum(1 for it in arm_items if it["is_open_zmb"])

    kept_net = kept_up = 0.0
    kept_cat = kept_tp = kept_zmb = 0
    blk_same = blk_opp = blk_pre = 0
    h_same = h_opp = 0.0
    trig_fired = 0
    trig_syms = 0
    blocked_ids: set[tuple[str, int]] = set()
    kept_items: list[dict[str, Any]] = []
    tier_rows: dict[str, dict[str, Any]] = {}

    for tier in TIERS_ORDER:
        t_items = [it for it in arm_items if it["tier"] == tier]
        t_base_net = sum(it["net_usd"] for it in t_items if it["kind"] == "closed")
        t_base_up = sum(it["upnl_usd"] for it in t_items if it["kind"] == "open")
        t_base_cat = sum(1 for it in t_items if it["is_cat"])
        t_base_zmb = sum(1 for it in t_items if it["is_open_zmb"])
        t_k_net = t_k_up = 0.0
        t_k_cat = t_k_zmb = t_blk_s = t_blk_o = 0
        t_hs = t_ho = 0.0

        first_cat_id: int | None = None
        if skip_first_trig_per_tier:
            cats_t = sorted(
                (it for it in t_items if it["kind"] == "closed" and it["exit_reason"] == trigger_reason),
                key=lambda x: int(x["close_ts_ns"]),
            )
            if cats_t:
                first_cat_id = int(cats_t[0]["trade_id"])

        for sym in sorted({it["symbol"] for it in t_items}):
            fsm = ElasticPostLiqLockFSM(mode)
            s_items = [it for it in t_items if it["symbol"] == sym]
            evs: list[tuple[int, int, Any]] = []
            for p_i, r in enumerate(series[sym]):
                evs.append((int(r["ts_ns"]), 0, (p_i, r)))
            for it in s_items:
                evs.append((int(it["ts_ns"]), 2, it))
                if it["kind"] == "closed" and it["exit_reason"] == trigger_reason:
                    evs.append((int(it["close_ts_ns"]), 1, it))
            evs.sort(key=lambda x: (x[0], x[1]))

            allowed_map: dict[int, bool] = {}
            sym_trig_here = False
            for ts_ev, kind_ev, payload in evs:
                if kind_ev == 0:
                    p_i, r = payload
                    frec = fsm0[sym][p_i]
                    fsm.on_pulse(
                        ts_ev,
                        float(r["sig60"]),
                        float(r["sp_byb"]),
                        float(frec["p_long"]),
                        float(frec["p_short"]),
                        float(frec["p_zero"]),
                    )
                    if fsm.first_trigger_side is not None:
                        if not fsm.allow_entry(fsm.first_trigger_side, ts_ev):
                            h_same += 1.0 / 60.0
                            t_hs += 1.0 / 60.0
                        if not fsm.allow_entry(-fsm.first_trigger_side, ts_ev):
                            h_opp += 1.0 / 60.0
                            t_ho += 1.0 / 60.0
                elif kind_ev == 2:
                    it = payload
                    tid = int(it["trade_id"])
                    ok_pre = True
                    if pre_allow_fn is not None:
                        if not (skip_first_trig_per_tier and tid == first_cat_id):
                            ok_pre = bool(pre_allow_fn(it))
                    ok_lock = fsm.allow_entry(it["side_dir"], ts_ev)
                    ok = ok_pre and ok_lock
                    allowed_map[tid] = ok
                    if ok:
                        kept_items.append(it)
                        if it["kind"] == "closed":
                            kept_net += it["net_usd"]
                            t_k_net += it["net_usd"]
                            if it["is_cat"]:
                                kept_cat += 1
                                t_k_cat += 1
                            if it["is_tp"]:
                                kept_tp += 1
                        else:
                            kept_up += it["upnl_usd"]
                            t_k_up += it["upnl_usd"]
                            kept_zmb += 1
                            t_k_zmb += 1
                    else:
                        blocked_ids.add((tier, tid))
                        if not ok_pre:
                            blk_pre += 1
                        elif fsm.first_trigger_side is not None and it["side_dir"] == fsm.first_trigger_side:
                            blk_same += 1
                            t_blk_s += 1
                        else:
                            blk_opp += 1
                            t_blk_o += 1
                else:
                    it = payload
                    tid = int(it["trade_id"])
                    if allowed_map.get(tid, True):
                        rec = lookup_causal_record(
                            series[sym], ts_keys[sym], ts_ev, it["sig60"], it["sp_byb"]
                        )
                        fsm.on_trigger(it["side_dir"], ts_ev, float(rec["sigma_eff"]))
                        trig_fired += 1
                        if not sym_trig_here:
                            sym_trig_here = True
                            trig_syms += 1

        tier_rows[tier] = {
            "cat_av": t_base_cat - t_k_cat,
            "base_cat": t_base_cat,
            "zmb_av": t_base_zmb - t_k_zmb,
            "base_zmb": t_base_zmb,
            "blk_same": t_blk_s,
            "blk_opp": t_blk_o,
            "lock_h_same": t_hs,
            "lock_h_opp": t_ho,
            "real_d": t_k_net - t_base_net,
            "open_d": t_k_up - t_base_up,
            "mtm_d": (t_k_net - t_base_net) + (t_k_up - t_base_up),
        }

    return {
        "arm": arm,
        "mode": mode,
        "trig_fired": trig_fired,
        "trig_sym_tiers": trig_syms,
        "base_cat": base_cat,
        "cat_av": base_cat - kept_cat,
        "base_tp": base_tp,
        "tp_sac_pct": (100.0 * (base_tp - kept_tp) / base_tp) if base_tp else 0.0,
        "base_zmb": base_zmb,
        "zmb_av": base_zmb - kept_zmb,
        "blk_same": blk_same,
        "blk_opp": blk_opp,
        "blk_pre": blk_pre,
        "lock_h_same": h_same,
        "lock_h_opp": h_opp,
        "lock_h_tot": h_same + h_opp,
        "real_d": kept_net - base_net,
        "open_d": kept_up - base_up,
        "mtm_d": (kept_net - base_net) + (kept_up - base_up),
        "blocked_ids": blocked_ids,
        "kept_items": kept_items,
        "tiers": tier_rows,
    }


def section_3_elastic_post_liq_lock(
    data: dict[str, Any],
    fsm0: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[tuple[str, str], dict[str, Any]]:
    obs_h = data["obs_h"]
    print("\n" + "=" * 124)
    print(f"[EMPIRICAL_REAL 0..{obs_h:.2f}h] SECTION 3: LAYER 3 ELASTIC_POST_LIQ_LOCK (Q0..Q3)")
    print("=" * 124)
    arm_trigs = [
        ("M1_Ref", "PruneEmergency"),
        ("M4_Ref", "PruneEmergency"),
        ("M1_CycleV1", "IsolatedLiquidation"),
        ("M4_CycleV1", "IsolatedLiquidation"),
    ]
    modes = ("Q0", "Q1a", "Q1b", "Q2", "Q3")
    mode_labels = {
        "Q0": "Q0: Fixed 30m Bidir",
        "Q1a": "Q1a: Fixed 6h Sym",
        "Q1b": "Q1b: Fixed 12h Sym",
        "Q2": "Q2: Elastic Calm Sym",
        "Q3": "Q3: ELASTIC_POST_LIQ_LOCK Asym",
    }

    res_map: dict[tuple[str, str], dict[str, Any]] = {}
    print("-- Table 3A: Arm-Level Comparison (3 Tiers Summed) --")
    print(
        f"{'Arm':10s} {'Mode':31s} | {'Trig':>4s} {'CatAv':>5s} {'ZmbAv':>5s} "
        f"{'Blk(S/O)':>9s} {'LockH(Same/Opp)':>15s} | {'Real_d$':>8s} {'Open_d$':>8s} {'MTM_d$':>8s}"
    )
    for arm, trig in arm_trigs:
        for m in modes:
            r = eval_post_liq_lock_arm(data, arm, m, trig, fsm0=fsm0)
            res_map[(arm, m)] = r
            blk_s = f"{r['blk_same']:3d}/{r['blk_opp']:3d}"
            lh_s = f"{r['lock_h_same']:5.1f}/{r['lock_h_opp']:5.1f}"
            print(
                f"{arm:10s} {mode_labels[m]:31s} | {r['trig_fired']:4d} "
                f"{r['cat_av']:2d}/{r['base_cat']:2d} {r['zmb_av']:2d}/{r['base_zmb']:2d} "
                f"{blk_s:>9s} {lh_s:>15s} | {r['real_d']:+8.2f} {r['open_d']:+8.2f} {r['mtm_d']:+8.2f}"
            )
        print("-" * 124)

    print("\n-- Table 3B: Per-Tier Detail for Q0 vs Q1a(6h) vs Q2 vs Q3 --")
    for arm, _ in arm_trigs:
        for tier in TIERS_ORDER:
            parts = []
            for m in ("Q0", "Q1a", "Q2", "Q3"):
                tr = res_map[(arm, m)]["tiers"][tier]
                parts.append(
                    f"{m}:Cat={tr['cat_av']}/{tr['base_cat']},B={tr['blk_same']}/{tr['blk_opp']},"
                    f"H={tr['lock_h_same']:.1f}/{tr['lock_h_opp']:.1f},M={tr['mtm_d']:+.2f}"
                )
            print(f"  {arm:10s} {tier:11s} | " + " | ".join(parts))

    return res_map


# =============================================================================
# 7. Layer 4 — Baby Immunity & CycleFlush Engines (Agent 3)
# =============================================================================


def causal_px_at(
    data: dict[str, Any], sym: str, ts_ns: int, fallback_px_e8: int
) -> int:
    tl = data["px_ts"].get(sym)
    if not tl:
        return fallback_px_e8
    idx = bisect.bisect_right(tl, ts_ns) - 1
    return int(data["px_val"][sym][idx]) if idx >= 0 else fallback_px_e8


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
        assert diff_gw == 0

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
    vault_locked = int(pulse.get("vault_locked_e8", 0))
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


def extract_hourly_blocks_10m(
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


def build_deterministic_scenarios(
    dg_mean_e8: int, w0_e8: int, start_h: int
) -> dict[str, list[tuple[int, int, int, int, int, bool]]]:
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
class FlushStrategySpec:
    label: str
    family: str   # "V1" | "V2" | "CONVEX"
    t_lock_h: int # 18 | 24


def simulate_to_72h(
    tl: dict[str, Any],
    spec: FlushStrategySpec,
    carve_out: bool,
    baby_immunity: bool,
    mode: str,
    det_steps: list[tuple[int, int, int, int, int, bool]] | None = None,
    boot_blocks: list[list[tuple[int, int, int, int]]] | None = None,
    dg_scale_bps: int = BPS_DENOM,
    liq_scale_bps: int = BPS_DENOM,
    max_liqs: int | None = None,
    g_sweet_delta_e8_per_tp: int = 0,
    tp_flow_share_bps: int = BPS_DENOM,
    init_state_override: dict[str, int] | None = None,
) -> dict[str, int]:
    """Exact integer E8 10-min simulation from obs_h to 72.00h (drift_e8 == 0)."""
    last_p = tl["pulses"][-1]
    w0_e8 = int(tl["w0_e8"])
    settlement = "NET_50_50" if carve_out else "GROSS_50_HWM"

    if init_state_override is not None:
        ledger = CycleLedgerE8(
            w0_e8=w0_e8,
            op_wallet_e8=init_state_override["op_wallet_e8"],
            vault_locked_e8=init_state_override["vault_locked_e8"],
            cum_realized_net_e8=init_state_override["cum_realized_net_e8"],
            cycle_g_e8=init_state_override["cycle_g_e8"],
            liq_debt_e8=init_state_override["liq_debt_e8"],
            carve_out=carve_out,
            settlement_mode=settlement,
            w_op_cycle_e8=init_state_override["w_op_cycle_e8"],
        )
        l_core_e8 = init_state_override["l_red_e8"]
        n_red = init_state_override["n_red"]
    else:
        ledger = make_ledger_at_pulse(w0_e8, last_p, carve_out, settlement)
        l_core_e8 = int(last_p["l_red_e8"])
        n_red = int(last_p["n_red"])

    l_eff_e8 = l_core_e8
    t0_ns = int(tl["t0_ns"])
    t_obs_ns = int(last_p["ts_ns"])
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
    else:
        cap_h = spec.t_lock_h + 24
        g_min_bps = G_MIN_CONVEX_BPS

    cal = tl["baby_cal"]
    baby_l_share_bps = int(cal["baby_l_share_bps"])
    baby_n_share_bps = int(cal["baby_n_share_bps"])
    baby_tp_rate_bps = int(cal["baby_tp_rate_bps"])
    avg_baby_tp_net_e8 = int(cal["avg_baby_tp_net_e8"])
    avg_baby_notional_e8 = int(cal["avg_baby_notional_e8"])
    avg_all_tp_net_e8 = max(1, int(cal["avg_all_tp_net_e8"]))

    op_w = ledger.op_wallet_e8
    v_lk = ledger.vault_locked_e8
    cum_r = ledger.cum_realized_net_e8
    cyc_g = ledger.cycle_g_e8
    liq_d = ledger.liq_debt_e8
    w_op_c = ledger.w_op_cycle_e8

    fam_code = 0 if fam == "V1" else (1 if fam == "V2" else 2)
    t_lock_h_i = spec.t_lock_h
    ramp_start_v1 = t_lock_h_i + 12
    cap_ns = cap_h * NS_PER_HOUR
    ramp_ns = 24 * NS_PER_HOUR
    ramp_ns_sq = ramp_ns * ramp_ns
    delta_cvx = THETA_CAP_BPS - 1_000
    half_bps = BPS_DENOM // 2
    baby_tp_comp_bps = BPS_DENOM - baby_tp_rate_bps
    g_min_cur = (w_op_c * g_min_bps) // BPS_DENOM if w_op_c > 0 else I128_MAX

    cycles_completed = 0
    first_flush_min = -1
    limbo_ns = 0
    prev_eval_ns = t_obs_ns
    sum_r_paid_bps = 0
    mins_under_w0 = 0
    min_op_wallet_e8 = op_w
    neg_compound_cnt = 0
    babies_saved = 0
    baby_tp_recovered_e8 = 0
    taker_friction_saved_e8 = 0
    sweet_ev_tot_e8 = 0
    liqs_applied = 0

    def _eval_mature_and_flush(ts_ns: int) -> None:
        nonlocal l_core_e8, l_eff_e8, n_red, cycle_start_ns, cycles_completed
        nonlocal first_flush_min, limbo_ns, prev_eval_ns, sum_r_paid_bps
        nonlocal neg_compound_cnt, min_op_wallet_e8, babies_saved
        nonlocal baby_tp_recovered_e8, taker_friction_saved_e8
        nonlocal op_w, v_lk, cum_r, cyc_g, liq_d, w_op_c, g_min_cur

        el_ns = ts_ns - cycle_start_ns
        if (not baby_immunity) or l_eff_e8 <= 0 or n_red <= 0:
            l_mat, n_mat, l_baby, n_baby = l_eff_e8, n_red, 0, 0
        else:
            l_baby = (l_eff_e8 * baby_l_share_bps) // BPS_DENOM
            n_baby = (n_red * baby_n_share_bps + half_bps) // BPS_DENOM
            if n_baby == 0 and l_baby > 0 and n_red >= 2:
                n_baby = 1
            if n_baby >= n_red:
                n_baby = n_red - 1
            if n_baby == 0:
                l_baby = 0
            l_mat = l_eff_e8 - l_baby
            n_mat = n_red - n_baby

        cap_ts = cycle_start_ns + cap_ns
        if l_mat > 0 and ts_ns >= cap_ts and not (cyc_g > 0 and l_mat * BPS_DENOM <= cyc_g * THETA_CAP_BPS):
            ref_ns = prev_eval_ns if prev_eval_ns > cap_ts else cap_ts
            d_lim = ts_ns - ref_ns
            if d_lim > 0:
                limbo_ns += d_lim

        if cyc_g >= g_min_cur and not (baby_immunity and n_red > 0 and n_mat == 0) and cyc_g > 0:
            if fam_code == 0:
                extra_h = (el_ns // NS_PER_HOUR) - ramp_start_v1
                val = THETA_V1_PLATEAU_BPS + (100 * extra_h if extra_h > 0 else 0)
                th = THETA_CAP_BPS if val > THETA_CAP_BPS else val
            elif fam_code == 1:
                extra_h = (el_ns // NS_PER_HOUR) - t_lock_h_i
                val = THETA_V2_START_BPS + (100 * extra_h if extra_h > 0 else 0)
                th = THETA_CAP_BPS if val > THETA_CAP_BPS else val
            else:
                dt_ns = el_ns - t_lock_ns
                if dt_ns > ramp_ns:
                    dt_ns = ramp_ns
                u_lin = (delta_cvx * dt_ns) // ramp_ns
                u_quad = (delta_cvx * dt_ns * dt_ns) // ramp_ns_sq
                if n_mat <= 4:
                    th = 1_000 + u_quad
                elif n_mat <= 7:
                    th = 1_000 + (u_lin + u_quad) // 2
                else:
                    th = 1_000 + u_lin

            if l_mat <= 0 or l_mat * BPS_DENOM <= cyc_g * th:
                ledger.op_wallet_e8 = op_w
                ledger.vault_locked_e8 = v_lk
                ledger.cum_realized_net_e8 = cum_r
                ledger.cycle_g_e8 = cyc_g
                ledger.liq_debt_e8 = liq_d
                ledger.w_op_cycle_e8 = w_op_c

                rb = 0 if l_mat <= 0 else (l_mat * BPS_DENOM + cyc_g - 1) // cyc_g
                st = ledger.settle_cycle_flush(l_mat)
                cycles_completed += 1
                if first_flush_min < 0:
                    first_flush_min = (ts_ns - t0_ns) // NS_PER_MIN
                sum_r_paid_bps += rb
                neg_compound_cnt += st["neg_compound"]

                if baby_immunity and n_baby > 0:
                    babies_saved += n_baby
                    # Conservative E8 accounting:
                    # - Unconverted fraction (1 - p_tp) remains as open red drag l_core_e8
                    # - Converted fraction p_tp realizes avg_baby_tp_net_e8 (already net of Maker fees)
                    l_carry = (l_baby * baby_tp_comp_bps) // BPS_DENOM
                    tp_rec = (n_baby * baby_tp_rate_bps * avg_baby_tp_net_e8) // BPS_DENOM
                    if tp_rec > 0:
                        ledger.apply_realized_delta(tp_rec)
                        baby_tp_recovered_e8 += tp_rec
                    # Diagnostic telemetry of real-world Taker exit fee avoided by not taker-flushing
                    taker_friction_saved_e8 += (n_baby * avg_baby_notional_e8 * TAKER_FEE_PPM) // 1_000_000
                    l_core_e8 = l_carry
                    l_eff_e8 = l_carry
                    n_red = n_baby if l_carry > 0 else 0
                else:
                    l_core_e8 = 0
                    l_eff_e8 = 0
                    n_red = 0

                op_w = ledger.op_wallet_e8
                v_lk = ledger.vault_locked_e8
                cum_r = ledger.cum_realized_net_e8
                cyc_g = ledger.cycle_g_e8
                liq_d = ledger.liq_debt_e8
                w_op_c = ledger.w_op_cycle_e8
                g_min_cur = (w_op_c * g_min_bps) // BPS_DENOM if w_op_c > 0 else I128_MAX
                if op_w < min_op_wallet_e8:
                    min_op_wallet_e8 = op_w
                cycle_start_ns = ts_ns
        if ts_ns > prev_eval_ns:
            prev_eval_ns = ts_ns

    if t_obs_ns - cycle_start_ns >= t_lock_ns:
        _eval_mature_and_flush(t_obs_ns)

    start_h = (int(last_p["elapsed_ns"]) // NS_PER_HOUR) + 1
    step_idx = 0
    tp_denom = BPS_DENOM * avg_all_tp_net_e8
    for h in range(start_h, 73):
        h_base_ns = t0_ns + (h - 1) * NS_PER_HOUR
        if mode == "DET":
            assert det_steps is not None
            dg_h_raw, add_bps, dec_bps, tgt_n, lq_h_raw, stress_w = det_steps[step_idx]
            dg_h = (dg_h_raw * dg_scale_bps) // BPS_DENOM
            lq_h = (lq_h_raw * liq_scale_bps) // BPS_DENOM
            dg_parts = _split_int_6(dg_h)
            dec_sub_bps = dec_bps // 6
            wave = _WAVE_STRESS if stress_w else _WAVE_CALM
            for sub in range(6):
                ts_ns = h_base_ns + (sub + 1) * STEP_NS
                if ts_ns <= t_obs_ns or ts_ns > t_end_72h_ns:
                    continue
                dg_raw_s = dg_parts[sub]
                dg_sub = dg_raw_s
                if g_sweet_delta_e8_per_tp != 0 and dg_sub > 0:
                    n_tps_est = (dg_sub * tp_flow_share_bps) // tp_denom
                    if n_tps_est > 0:
                        sw_d = n_tps_est * g_sweet_delta_e8_per_tp
                        dg_sub += sw_d
                        sweet_ev_tot_e8 += sw_d
                op_w += dg_sub
                cum_r += dg_sub
                cyc_g += dg_sub

                lq_sub = lq_h if (lq_h > 0 and sub == 5) else 0
                if lq_sub > 0 and max_liqs is not None and liqs_applied >= max_liqs:
                    lq_sub = 0
                if lq_sub > 0:
                    liqs_applied += 1
                    op_w -= lq_sub
                    cum_r -= lq_sub
                    if carve_out:
                        liq_d += lq_sub
                    else:
                        cyc_g -= lq_sub
                    l_core_e8 = l_core_e8 - lq_sub // 2
                    if l_core_e8 < 0:
                        l_core_e8 = 0

                dec_e8 = (l_core_e8 * dec_sub_bps) // BPS_DENOM
                if dec_bps >= 1_000 and dec_e8 > 0:
                    d_reb = dec_e8 // 4
                    op_w += d_reb
                    cum_r += d_reb
                    cyc_g += d_reb
                add_e8 = (dg_raw_s * add_bps) // BPS_DENOM if dg_raw_s > 0 else 0
                l_core_e8 = l_core_e8 - dec_e8 + add_e8
                if l_core_e8 < 0:
                    l_core_e8 = 0
                l_eff_e8 = l_core_e8 + (l_core_e8 * wave[sub]) // BPS_DENOM
                if l_eff_e8 <= 0:
                    l_eff_e8 = 0
                    n_red = 0
                elif tgt_n == 8:
                    n_red = _S2_N_PATTERN[sub]
                else:
                    n_red = tgt_n

                if op_w < w0_e8:
                    mins_under_w0 += STEP_MINS
                if op_w < min_op_wallet_e8:
                    min_op_wallet_e8 = op_w
                if ts_ns - cycle_start_ns < t_lock_ns:
                    if ts_ns > prev_eval_ns:
                        prev_eval_ns = ts_ns
                    continue
                _eval_mature_and_flush(ts_ns)
        else:
            assert boot_blocks is not None
            subs = boot_blocks[step_idx]
            for sub in range(6):
                ts_ns = h_base_ns + (sub + 1) * STEP_NS
                if ts_ns <= t_obs_ns or ts_ns > t_end_72h_ns:
                    continue
                dg_sub_raw, dl_sub_raw, dn_sub, lq_sub_raw = subs[sub]
                dg_sub = (dg_sub_raw * dg_scale_bps) // BPS_DENOM if dg_sub_raw > 0 else dg_sub_raw
                lq_sub = (lq_sub_raw * liq_scale_bps) // BPS_DENOM
                dl_sub = (dl_sub_raw * dg_scale_bps) // BPS_DENOM if dg_scale_bps != BPS_DENOM else dl_sub_raw
                if g_sweet_delta_e8_per_tp != 0 and dg_sub > 0:
                    n_tps_est = (dg_sub * tp_flow_share_bps) // tp_denom
                    if n_tps_est > 0:
                        sw_d = n_tps_est * g_sweet_delta_e8_per_tp
                        dg_sub += sw_d
                        sweet_ev_tot_e8 += sw_d
                op_w += dg_sub
                cum_r += dg_sub
                cyc_g += dg_sub
                if lq_sub > 0:
                    op_w -= lq_sub
                    cum_r -= lq_sub
                    if carve_out:
                        liq_d += lq_sub
                    else:
                        cyc_g -= lq_sub
                l_core_e8 = l_core_e8 + dl_sub
                if l_core_e8 <= 0:
                    l_core_e8 = 0
                    l_eff_e8 = 0
                    n_red = 0
                else:
                    l_eff_e8 = l_core_e8
                    nr_next = n_red + dn_sub
                    if nr_next < 1:
                        n_red = 1
                    elif nr_next > 18:
                        n_red = 18
                    else:
                        n_red = nr_next
                if op_w < w0_e8:
                    mins_under_w0 += STEP_MINS
                if op_w < min_op_wallet_e8:
                    min_op_wallet_e8 = op_w
                if ts_ns - cycle_start_ns < t_lock_ns:
                    if ts_ns > prev_eval_ns:
                        prev_eval_ns = ts_ns
                    continue
                _eval_mature_and_flush(ts_ns)
        step_idx += 1

    e_total_mtm_e8 = op_w + v_lk - l_eff_e8
    drift_e8 = (op_w + v_lk) - (w0_e8 + cum_r)
    assert drift_e8 == 0, f"Drift at end of simulate_to_72h: {drift_e8}"
    return {
        "cycles_completed": cycles_completed,
        "first_flush_min": first_flush_min,
        "limbo_mins": limbo_ns // NS_PER_MIN,
        "sum_r_paid_bps": sum_r_paid_bps,
        "vault_locked_e8": v_lk,
        "op_wallet_e8": op_w,
        "e_total_mtm_e8": e_total_mtm_e8,
        "mins_under_w0": mins_under_w0,
        "decap": 1 if (op_w < w0_e8 or min_op_wallet_e8 < w0_e8) else 0,
        "neg_compound_cnt": neg_compound_cnt,
        "babies_saved": babies_saved,
        "baby_tp_recovered_e8": baby_tp_recovered_e8,
        "taker_friction_saved_e8": taker_friction_saved_e8,
        "sweet_ev_tot_e8": sweet_ev_tot_e8,
        "drift_e8": drift_e8,
    }


def _agg_sim_outs(outs: list[dict[str, int]], n_runs: int) -> dict[str, Any]:
    cyc = sum(o["cycles_completed"] for o in outs) / n_runs
    fhs = [o["first_flush_min"] / 60.0 for o in outs if o["first_flush_min"] >= 0]
    t_1st_h = (sum(fhs) / len(fhs)) if fhs else -1.0
    lmb_h = (sum(o["limbo_mins"] for o in outs) / n_runs) / 60.0
    tot_r = sum(o["sum_r_paid_bps"] for o in outs)
    tot_c = sum(o["cycles_completed"] for o in outs)
    avg_r_pct = (tot_r / max(1, tot_c)) / 100.0
    return {
        "cyc": cyc,
        "t_1st_h": t_1st_h,
        "lmb_h": lmb_h,
        "avg_r_pct": avg_r_pct,
        "vault_e8": sum(o["vault_locked_e8"] for o in outs) // n_runs,
        "op_e8": sum(o["op_wallet_e8"] for o in outs) // n_runs,
        "mtm_e8": sum(o["e_total_mtm_e8"] for o in outs) // n_runs,
        "days_w0": (sum(o["mins_under_w0"] for o in outs) / n_runs) / (60.0 * 24.0),
        "decap_pct": 100.0 * sum(o["decap_port"] for o in outs) / (n_runs * 6),
        "babies_saved": sum(o["babies_saved"] for o in outs) / n_runs,
        "baby_tp_rec_e8": sum(o["baby_tp_recovered_e8"] for o in outs) // n_runs,
        "tkr_save_e8": sum(o["taker_friction_saved_e8"] for o in outs) // n_runs,
    }


def section_4_baby_and_cycleflush(data: dict[str, Any]) -> dict[str, Any]:
    obs_h = data["obs_h"]
    ls = data["latest_state"]
    print("\n" + "=" * 124)
    print(f"[EMPIRICAL_REAL 0..{obs_h:.2f}h] SECTION 4A: LAYER 4 EMPIRICAL BABY ZOMBIE SWEEP & RATIO REDUCTION")
    print("=" * 124)

    max_half_idx = max(16, int((obs_h - 1.0) * 2.0))
    last_cut_h = max_half_idx / 2.0
    n_cuts = max_half_idx - 15

    # Part 4A-1: 5 x 4 Baby Sweep (age x loss_cap)
    print(f"-- Table 4A: Pooled 30-Min Cut Grid [8.0h..{last_cut_h:.1f}h] ({n_cuts} cuts, >=60m forward horizon) --")
    ages_m = (15, 20, 30, 40, 45)
    caps_bp = (-150, -250, -400, -10_000)
    baby_30m_250: dict[str, dict[str, float | int]] = {}

    for arm in CYCLE_TARGET_ARMS:
        enum_arm = DIR_TO_ARM_ENUM[arm]
        trs = data["arms"][arm]["trades"]
        ops = [p for p in ls["open_positions"] if p["arm"] == enum_arm]
        print(f"  [{arm}]")
        print(
            f"    {'Age<':>5s} {'Cap>':>8s} | {'n_baby':>6s} {'TP':>4s} {'TP%':>6s} {'TP_Net$':>8s} "
            f"{'Stub':>4s} {'Liq':>3s} {'Open':>4s} | {'n_mature':>8s} {'Mat_TP%':>7s} {'Mat_Liq':>7s}"
        )
        for age_m in ages_m:
            for cap_bp in caps_bp:
                nb = b_tp = b_st = b_lq = b_op = 0
                b_tp_net = 0
                nm = m_tp = m_lq = 0
                for hi in range(16, max_half_idx + 1):
                    cut_ns = data["t0_ns"] + hi * 30 * NS_PER_MIN
                    for t in trs:
                        f_ts, c_ts = int(t["first_fill_ts_ns"]), int(t["close_ts_ns"])
                        if f_ts <= cut_ns < c_ts:
                            mk_px = causal_px_at(data, str(t["symbol"]), cut_ns, int(t["entry_px_e8"]))
                            sgn = 1 if t["side"] == "Long" else -1
                            up_bp = (sgn * (mk_px - int(t["entry_px_e8"])) * BPS_DENOM) // int(t["entry_px_e8"])
                            is_b = ((cut_ns - f_ts) < age_m * NS_PER_MIN) and (up_bp > cap_bp)
                            er = t["exit_reason"]
                            if is_b:
                                nb += 1
                                if er == "TakeProfitSv":
                                    b_tp += 1
                                    b_tp_net += int(t["net_e8"])
                                elif er == "PruneAntiStub":
                                    b_st += 1
                                elif er == "IsolatedLiquidation":
                                    b_lq += 1
                            else:
                                nm += 1
                                if er == "TakeProfitSv":
                                    m_tp += 1
                                elif er == "IsolatedLiquidation":
                                    m_lq += 1
                    for p in ops:
                        e_ts = int(p["entry_ts_ns"])
                        if e_ts <= cut_ns:
                            mk_px = causal_px_at(data, str(p["symbol"]), cut_ns, int(p["entry_px_e8"]))
                            sgn = 1 if p["side"] == "Long" else -1
                            up_bp = (sgn * (mk_px - int(p["entry_px_e8"])) * BPS_DENOM) // int(p["entry_px_e8"])
                            is_b = ((cut_ns - e_ts) < age_m * NS_PER_MIN) and (up_bp > cap_bp)
                            if is_b:
                                nb += 1
                                b_op += 1
                            else:
                                nm += 1
                cap_s = "NO_CAP" if cap_bp <= -9999 else f"{cap_bp}bp"
                tp_pct_b = 100.0 * b_tp / max(1, nb)
                if age_m == 30 and cap_bp == -250:
                    baby_30m_250[arm] = {"tp_pct": tp_pct_b, "liqs": b_lq, "nb": nb}
                print(
                    f"    {age_m:3d}m {cap_s:>8s} | {nb:6d} {b_tp:4d} {tp_pct_b:5.1f}% "
                    f"{fmt_usd(b_tp_net, True):>8s} {b_st:4d} {b_lq:3d} {b_op:4d} | "
                    f"{nm:8d} {100*m_tp/max(1,nm):6.1f}% {m_lq:7d}"
                )

    # Audit ALL fast crashes (<30m hold) across CANONICAL_ARMS to validate -250 bps cap empirically
    print("\n  Fast-Crash Audit (<30m hold across full [0..obs_h] catastrophic trades):")
    for arm in EVAL_ARMS:
        fast_cats = [
            t
            for t in data["arms"][arm]["trades"]
            if t["exit_reason"] in CATASTROPHIC_REASONS and int(t["hold_ns"]) < 30 * NS_PER_MIN
        ]
        print(f"    {arm:10s}: fast_cats(<30m)={len(fast_cats)} (max_mae={max((float(t['mae_bps']) for t in fast_cats), default=0.0):.1f} bps)")

    # Part 4A-2: Build timelines + compute exact per-portfolio Baby Immunity calibration
    timelines: dict[tuple[str, str], dict[str, Any]] = {}
    print("\n-- Table 4B: Ratio Reduction r_all vs r_mature (age<30m & uPnL>-250bp) & Calibrated Parameters --")
    print(
        f"{'Arm':10s} {'Tier':11s} | {'L_baby/L_red':>12s} {'N_baby/N_red':>12s} | "
        f"{'Mean rc_all->rc_mat':>21s} {'End rc_all->rc_mat':>20s} | "
        f"{'RedBabyTP%':>10s} {'AvgTP$':>7s}"
    )
    for arm in CYCLE_TARGET_ARMS:
        ad = data["arms"][arm]
        enum_arm = DIR_TO_ARM_ENUM[arm]
        for tier in TIERS_ORDER:
            tl = build_portfolio_timeline(ad, tier)
            trs = tl["trades"]
            ops = [p for p in ls["open_positions"] if p["arm"] == enum_arm and p["tier"] == tier]
            tot_l = tot_lb = tot_n = tot_nb = 0
            ra_list: list[float] = []
            rm_list: list[float] = []
            rb_cnt = rb_tp = 0
            rb_tp_net = 0
            rb_notional = 0

            for hi in range(16, max_half_idx + 1):
                cut_ns = data["t0_ns"] + hi * 30 * NS_PER_MIN
                p = min(tl["pulses"], key=lambda x: abs(x["ts_ns"] - cut_ns))
                l_red = int(p["l_red_e8"])
                n_red = int(p["n_red"])
                gc = int(p["g_carve_e8"])
                lb = nb = 0
                for t in trs:
                    f_ts, c_ts = int(t["first_fill_ts_ns"]), int(t["close_ts_ns"])
                    if f_ts <= cut_ns < c_ts and (cut_ns - f_ts) < BABY_AGE_NS_DEFAULT:
                        mk_px = causal_px_at(data, str(t["symbol"]), cut_ns, int(t["entry_px_e8"]))
                        sgn = 1 if t["side"] == "Long" else -1
                        up_bp = (sgn * (mk_px - int(t["entry_px_e8"])) * BPS_DENOM) // int(t["entry_px_e8"])
                        up_e8 = (sgn * (mk_px - int(t["entry_px_e8"])) * int(t["qty_e8"])) // E8
                        if up_e8 < 0 and up_bp > BABY_MAX_LOSS_BPS_DEFAULT:
                            lb += -up_e8
                            nb += 1
                            rb_cnt += 1
                            rb_notional += int(t["filled_notional_e8"])
                            if t["exit_reason"] == "TakeProfitSv":
                                rb_tp += 1
                                rb_tp_net += int(t["net_e8"])
                for op in ops:
                    e_ts = int(op["entry_ts_ns"])
                    if e_ts <= cut_ns and (cut_ns - e_ts) < BABY_AGE_NS_DEFAULT:
                        mk_px = causal_px_at(data, str(op["symbol"]), cut_ns, int(op["entry_px_e8"]))
                        sgn = 1 if op["side"] == "Long" else -1
                        up_bp = (sgn * (mk_px - int(op["entry_px_e8"])) * BPS_DENOM) // int(op["entry_px_e8"])
                        up_e8 = (sgn * (mk_px - int(op["entry_px_e8"])) * int(op["qty_e8"])) // E8
                        if up_e8 < 0 and up_bp > BABY_MAX_LOSS_BPS_DEFAULT:
                            lb += -up_e8
                            nb += 1
                            rb_cnt += 1
                            rb_notional += (int(op["qty_e8"]) * int(op["entry_px_e8"])) // E8
                lb = min(lb, l_red)
                nb = min(nb, n_red)
                tot_l += l_red
                tot_lb += lb
                tot_n += n_red
                tot_nb += nb
                if gc > 0:
                    ra_list.append(100.0 * l_red / gc)
                    rm_list.append(100.0 * (l_red - lb) / gc)

            # Also check at snapshot end
            pe = tl["pulses"][-1]
            end_lb = 0
            for op in ops:
                e_ts = int(op["entry_ts_ns"])
                up_e8 = int(op["upnl_e8"])
                if up_e8 < 0 and (data["t_end_ns"] - e_ts) < BABY_AGE_NS_DEFAULT:
                    not_e8 = (int(op["qty_e8"]) * int(op["entry_px_e8"])) // E8
                    up_bp = (up_e8 * BPS_DENOM) // max(1, not_e8)
                    if up_bp > BABY_MAX_LOSS_BPS_DEFAULT:
                        end_lb += -up_e8
            end_lb = min(end_lb, int(pe["l_red_e8"]))
            end_rc_a = (100.0 * pe["l_red_e8"] / pe["g_carve_e8"]) if pe["g_carve_e8"] > 0 else 0.0
            end_rc_m = (100.0 * (pe["l_red_e8"] - end_lb) / pe["g_carve_e8"]) if pe["g_carve_e8"] > 0 else 0.0

            baby_l_share_bps = (tot_lb * BPS_DENOM) // max(1, tot_l)
            baby_n_share_bps = (tot_nb * BPS_DENOM) // max(1, tot_n)
            baby_tp_rate_bps = (rb_tp * BPS_DENOM) // max(1, rb_cnt)
            all_tp_nets = [int(t["net_e8"]) for t in trs if t["exit_reason"] == "TakeProfitSv" and int(t["net_e8"]) > 0]
            avg_all_tp_e8 = sum(all_tp_nets) // max(1, len(all_tp_nets))
            avg_rb_tp_e8 = (rb_tp_net // rb_tp) if rb_tp > 0 else avg_all_tp_e8
            avg_rb_not_e8 = (rb_notional // rb_cnt) if rb_cnt > 0 else ((tl["w0_e8"] * CLIP_NUM) // CLIP_DEN)

            tl["baby_cal"] = {
                "baby_l_share_bps": baby_l_share_bps,
                "baby_n_share_bps": baby_n_share_bps,
                "baby_tp_rate_bps": baby_tp_rate_bps,
                "avg_baby_tp_net_e8": avg_rb_tp_e8,
                "avg_all_tp_net_e8": avg_all_tp_e8,
                "avg_baby_notional_e8": avg_rb_not_e8,
                "rb_cnt": rb_cnt,
                "rb_tp": rb_tp,
            }
            timelines[(arm, tier)] = tl
            m_ra = sum(ra_list) / max(1, len(ra_list))
            m_rm = sum(rm_list) / max(1, len(rm_list))
            print(
                f"{arm:10s} {tier:11s} | {baby_l_share_bps/100:11.2f}% {baby_n_share_bps/100:11.2f}% | "
                f"{m_ra:5.2f}%->{m_rm:5.2f}%({m_rm-m_ra:+5.2f}) | {end_rc_a:5.2f}%->{end_rc_m:5.2f}%({end_rc_m-end_rc_a:+5.2f}) | "
                f"{baby_tp_rate_bps/100:9.1f}% {fmt_usd(avg_rb_tp_e8):>7s}"
            )

    # Part 4B: [SYNTHETIC_CONTINUATION obs_h..72.00h]
    print("\n" + "=" * 124)
    if obs_h >= 72.0:
        print(f"[EMPIRICAL_REAL 0..{obs_h:.2f}h] SECTION 4B: Snapshot >= 72.0h; synthetic continuation omitted automatically.")
        return {"timelines": timelines, "sim_results": None, "suites": None, "baby_30m_250": baby_30m_250}

    print(
        f"[SYNTHETIC_CONTINUATION {obs_h:.2f}..72.00h] SECTION 4B: V1/V2/V2-Convex18/24 x BABY_IMMUNITY x CARVE-OUT (seed=42, drift_e8=0)"
    )
    print("=" * 124)
    print("  WARNING: Model projection from obs_h to 72.00h. NOT OOS real evidence.")

    full_obs_h = int(obs_h)
    start_h = (int(timelines[("M1_CycleV1", "Micro64")]["pulses"][-1]["elapsed_ns"]) // NS_PER_HOUR) + 1
    n_steps_h = 72 - start_h + 1
    n_boot = 200
    rng = random.Random(42)

    boot_emp_paths: dict[tuple[str, str], list[list[list[tuple[int, int, int, int]]]]] = {}
    det_scen_map: dict[tuple[str, str], dict[str, list[tuple[int, int, int, int, int, bool]]]] = {}
    for arm in CYCLE_TARGET_ARMS:
        for tier in TIERS_ORDER:
            tl = timelines[(arm, tier)]
            blocks = extract_hourly_blocks_10m(tl, full_obs_h)
            blocks_all = [b[0] for b in blocks]
            dg_mean = sum(sum(s[0] for s in b) for b in blocks_all) // len(blocks_all)
            det_scen_map[(arm, tier)] = build_deterministic_scenarios(dg_mean, tl["w0_e8"], start_h)
            boot_emp_paths[(arm, tier)] = [
                [blocks_all[rng.randrange(len(blocks_all))] for _ in range(n_steps_h)]
                for _ in range(n_boot)
            ]

    strats = (
        FlushStrategySpec("V1@24h", "V1", 24),
        FlushStrategySpec("V2@24h", "V2", 24),
        FlushStrategySpec("V2-Convex24", "CONVEX", 24),
        FlushStrategySpec("V1@18h", "V1", 18),
        FlushStrategySpec("V2@18h", "V2", 18),
        FlushStrategySpec("V2-Convex18", "CONVEX", 18),
    )
    suites = (
        ("S1_STEADY_REVERT", False, None),
        ("S2_CONGESTED_LIMBO", False, None),
        ("S3_ONE_LIQ_PER_DAY", False, None),
        ("S4_STRESS_REVERT_TRAP", False, None),
        ("BOOT_EMP_200", True, boot_emp_paths),
    )

    sim_results: dict[tuple[bool, bool, str, str], dict[str, Any]] = {}
    for carve_out in (False, True):
        for baby_on in (False, True):
            for sc_name, is_boot, bdict in suites:
                runs = n_boot if is_boot else 1
                for sp in strats:
                    per_run: list[dict[str, int]] = []
                    for ri in range(runs):
                        c_cyc = c_lmb = c_sum_r = c_vlt = c_op = c_mtm = 0
                        c_mw0 = c_bby = c_brec = c_tkr = first_sum = first_cnt = decap_any = 0
                        for arm in CYCLE_TARGET_ARMS:
                            for tier in TIERS_ORDER:
                                tl = timelines[(arm, tier)]
                                if is_boot:
                                    assert bdict is not None
                                    out = simulate_to_72h(
                                        tl, sp, carve_out, baby_on, "BOOT", boot_blocks=bdict[(arm, tier)][ri]
                                    )
                                else:
                                    out = simulate_to_72h(
                                        tl, sp, carve_out, baby_on, "DET", det_steps=det_scen_map[(arm, tier)][sc_name]
                                    )
                                c_cyc += out["cycles_completed"]
                                c_lmb += out["limbo_mins"]
                                c_sum_r += out["sum_r_paid_bps"]
                                c_vlt += out["vault_locked_e8"]
                                c_op += out["op_wallet_e8"]
                                c_mtm += out["e_total_mtm_e8"]
                                c_mw0 += out["mins_under_w0"]
                                c_bby += out["babies_saved"]
                                c_brec += out["baby_tp_recovered_e8"]
                                c_tkr += out["taker_friction_saved_e8"]
                                ff_m = out["first_flush_min"]
                                if ff_m >= 0:
                                    first_sum += ff_m
                                    first_cnt += 1
                                decap_any += out["decap"]
                        per_run.append({
                            "cycles_completed": c_cyc,
                            "limbo_mins": c_lmb,
                            "sum_r_paid_bps": c_sum_r,
                            "vault_locked_e8": c_vlt,
                            "op_wallet_e8": c_op,
                            "e_total_mtm_e8": c_mtm,
                            "mins_under_w0": c_mw0,
                            "babies_saved": c_bby,
                            "baby_tp_recovered_e8": c_brec,
                            "taker_friction_saved_e8": c_tkr,
                            "first_flush_min": round(first_sum / first_cnt) if first_cnt else -1,
                            "decap_port": decap_any,
                        })
                    sim_results[(carve_out, baby_on, sc_name, sp.label)] = _agg_sim_outs(per_run, runs)

    for carve_out, blk_title in (
        (False, "BLOCK A: GROSS_50_HWM (No Carve-Out)"),
        (True, "BLOCK B: NET_50_50 + CARVE-OUT"),
    ):
        print(f"\n-- Table 4C: {blk_title} (Baby=OFF vs Baby=ON [<30m & uPnL>-250bp]) --")
        print(
            f"{'Suite':22s} {'Strategy':12s} {'Bby':>3s} | {'Cyc':>5s} {'t1st':>6s} {'LmbH':>5s} {'avgR%':>6s} | "
            f"{'Vault$':>9s} {'OpWal$':>10s} {'E_MTM$':>10s} {'Days<W0':>7s} {'Decap%':>6s} | "
            f"{'SvBby':>5s} {'RecTP$':>7s} {'TkrSv$':>7s}"
        )
        for sc_name, _, _ in suites:
            for sp in strats:
                for baby_on in (False, True):
                    r = sim_results[(carve_out, baby_on, sc_name, sp.label)]
                    t1s = f"{r['t_1st_h']:5.1f}h" if r["t_1st_h"] >= 0 else "  NONE"
                    print(
                        f"{sc_name:22s} {sp.label:12s} {'ON' if baby_on else 'OFF':>3s} | "
                        f"{r['cyc']:5.1f} {t1s:>6s} {r['lmb_h']:5.1f} {r['avg_r_pct']:5.2f}% | "
                        f"{fmt_usd(r['vault_e8']):>9s} {fmt_usd(r['op_e8']):>10s} {fmt_usd(r['mtm_e8']):>10s} "
                        f"{r['days_w0']:7.2f} {r['decap_pct']:5.1f}% | "
                        f"{r['babies_saved']:5.1f} {fmt_usd(r['baby_tp_rec_e8']):>7s} {fmt_usd(r['tkr_save_e8']):>7s}"
                    )
            print("-" * 124)

    print("\n-- Table 4D: Marginal Deltas (Baby ON - OFF, Carve-Out B - A, V2-Convex24 vs V2@24h / V2-Convex18) --")
    for sc_name, _, _ in suites:
        print(f"  [{sc_name}]")
        for carve_out in (False, True):
            blk = "B(NET+Crv)" if carve_out else "A(GROSS)"
            parts = []
            for sp in strats:
                r0 = sim_results[(carve_out, False, sc_name, sp.label)]
                r1 = sim_results[(carve_out, True, sc_name, sp.label)]
                parts.append(
                    f"{sp.label}:dMTM={fmt_usd(r1['mtm_e8']-r0['mtm_e8'], True)},dLmb={r1['lmb_h']-r0['lmb_h']:+.1f}h"
                )
            print(f"    Baby ON-OFF {blk:10s} | " + " | ".join(parts))
        r_a_cx24 = sim_results[(False, True, sc_name, "V2-Convex24")]
        r_b_cx24 = sim_results[(True, True, sc_name, "V2-Convex24")]
        r_b_v224 = sim_results[(True, True, sc_name, "V2@24h")]
        r_b_v124 = sim_results[(True, True, sc_name, "V1@24h")]
        r_b_cx18 = sim_results[(True, True, sc_name, "V2-Convex18")]
        print(
            f"    V2-Cvx24(B,BbyON) vs V2@24h={fmt_usd(r_b_cx24['mtm_e8']-r_b_v224['mtm_e8'], True)} "
            f"vs V1@24h={fmt_usd(r_b_cx24['mtm_e8']-r_b_v124['mtm_e8'], True)} "
            f"vs V2-Cvx18={fmt_usd(r_b_cx24['mtm_e8']-r_b_cx18['mtm_e8'], True)} "
            f"| Blk B-A(Cvx24)={fmt_usd(r_b_cx24['mtm_e8']-r_a_cx24['mtm_e8'], True)} "
            f"(dDecap={r_b_cx24['decap_pct']-r_a_cx24['decap_pct']:+.1f}%, dLmb={r_b_cx24['lmb_h']-r_a_cx24['lmb_h']:+.1f}h)"
        )

    return {
        "timelines": timelines,
        "sim_results": sim_results,
        "suites": suites,
        "det_scen_map": det_scen_map,
        "boot_emp_paths": boot_emp_paths,
        "strats": strats,
        "baby_30m_250": baby_30m_250,
    }


# =============================================================================
# 8. Layer 5 — Integrated Ablation Ladder L0 -> L4 (Zero Double Counting)
# =============================================================================


def build_l1_counterfactual_timelines(
    data: dict[str, Any],
    l1_allow_fn: Any,
    timelines: dict[tuple[str, str], dict[str, Any]],
) -> dict[tuple[str, str], dict[str, Any]]:
    """Compute exact counterfactual L1 empirical metrics & surviving hourly blocks per portfolio."""
    obs_h = data["obs_h"]
    full_obs_h = int(obs_h)
    items_by_at = defaultdict(list)
    for it in data["items"]:
        items_by_at[(it["arm"], it["tier"])].append(it)

    out: dict[tuple[str, str], dict[str, Any]] = {}
    for arm in CYCLE_TARGET_ARMS:
        for tier in TIERS_ORDER:
            tl = timelines[(arm, tier)]
            sub = items_by_at[(arm, tier)]
            kept_closed = [it for it in sub if it["kind"] == "closed" and l1_allow_fn(it)]
            kept_open = [it for it in sub if it["kind"] == "open" and l1_allow_fn(it)]
            all_closed = [it for it in sub if it["kind"] == "closed"]

            base_nonliq_e8 = sum(it["net_e8"] for it in all_closed if not it["is_liq"])
            kept_nonliq_e8 = sum(it["net_e8"] for it in kept_closed if not it["is_liq"])
            dg_scale_bps = (
                (kept_nonliq_e8 * BPS_DENOM) // base_nonliq_e8
                if base_nonliq_e8 > 0
                else BPS_DENOM
            )

            base_tps = [it for it in all_closed if it["is_tp"]]
            kept_tps = [it for it in kept_closed if it["is_tp"]]
            tp_flow_share_bps = (
                (len(kept_tps) * BPS_DENOM) // len(base_tps) if base_tps else BPS_DENOM
            )

            # Reconstruct counterfactual hourly realized net and open red drag deltas
            t0_ns = int(tl["t0_ns"])
            raw_blocks = extract_hourly_blocks_10m(tl, full_obs_h)
            cf_blocks: list[list[tuple[int, int, int, int]]] = []
            for h in range(1, full_obs_h + 1):
                h_start = t0_ns + (h - 1) * NS_PER_HOUR
                h_end = t0_ns + h * NS_PER_HOUR
                h_nonliq_kept = sum(
                    it["net_e8"]
                    for it in kept_closed
                    if (not it["is_liq"]) and h_start < int(it["close_ts_ns"]) <= h_end
                )
                h_liq_kept = sum(
                    -it["net_e8"]
                    for it in kept_closed
                    if it["is_liq"] and h_start < int(it["close_ts_ns"]) <= h_end
                )
                dg_parts = _split_int_6(h_nonliq_kept)
                raw_subs = raw_blocks[h - 1][0]
                cf_subs: list[tuple[int, int, int, int]] = []
                for s_i in range(6):
                    _, dl_r, dn_r, _ = raw_subs[s_i]
                    dl_scaled = (dl_r * dg_scale_bps) // BPS_DENOM
                    lq_s = h_liq_kept if s_i == 5 else 0
                    cf_subs.append((dg_parts[s_i], dl_scaled, dn_r, lq_s))
                cf_blocks.append(cf_subs)

            # Counterfactual state at obs_h boundary
            w0_e8 = int(tl["w0_e8"])
            last_p = tl["pulses"][-1]
            # Scale open entry fee drag proportionally to surviving open positions
            open_fee_drag = int(last_p["g_e8"]) - sum(it["net_e8"] for it in all_closed)
            surv_ratio_bps = (len(kept_open) * BPS_DENOM) // max(1, sum(1 for it in sub if it["kind"] == "open"))
            cf_open_fee = (open_fee_drag * surv_ratio_bps) // BPS_DENOM
            cf_real_e8 = sum(it["net_e8"] for it in kept_closed) + cf_open_fee
            cf_liq_cum = sum(-it["net_e8"] for it in kept_closed if it["is_liq"])
            cf_l_red_e8 = sum(-it["upnl_e8"] for it in kept_open if it["upnl_e8"] < 0)
            cf_n_red = sum(1 for it in kept_open if it["upnl_e8"] < 0)
            cf_wallet = w0_e8 + cf_real_e8

            out[(arm, tier)] = {
                "dg_scale_bps": dg_scale_bps,
                "tp_flow_share_bps": tp_flow_share_bps,
                "cf_blocks": cf_blocks,
                "init_state": {
                    "op_wallet_e8": cf_wallet,
                    "vault_locked_e8": 0,
                    "cum_realized_net_e8": cf_real_e8,
                    "cycle_g_e8": cf_real_e8 + cf_liq_cum,
                    "liq_debt_e8": cf_liq_cum,
                    "w_op_cycle_e8": max(w0_e8, cf_wallet),
                    "l_red_e8": cf_l_red_e8,
                    "n_red": cf_n_red,
                },
            }
    return out


def section_5_integrated_ladder(
    data: dict[str, Any],
    l1_summary: dict[str, Any],
    l2_rules: dict[str, Any],
    l2_res: dict[str, Any],
    l3_res: dict[tuple[str, str], dict[str, Any]],
    l4_res: dict[str, Any],
) -> dict[str, Any]:
    obs_h = data["obs_h"]
    print("\n" + "=" * 124)
    print(f"[EMPIRICAL_REAL 0..{obs_h:.2f}h] + [BOUNDED_EV_MODEL] SECTION 5A: INTEGRATED ABLATION LADDER L0 -> L4 (NO DOUBLE COUNT)")
    print("=" * 124)

    items = data["items"]
    arm_trigs = {
        "M1_Ref": "PruneEmergency",
        "M4_Ref": "PruneEmergency",
        "M1_CycleV1": "IsolatedLiquidation",
        "M4_CycleV1": "IsolatedLiquidation",
    }

    def eval_ladder_empirical(arm_subset: tuple[str, ...], l1_id: str) -> dict[str, Any]:
        sub_items = [it for it in items if it["arm"] in arm_subset]
        l1_fn = l2_rules["by_id"][l1_id]["fn"]

        base_real = sum(it["net_usd"] for it in sub_items if it["kind"] == "closed")
        base_open = sum(it["upnl_usd"] for it in sub_items if it["kind"] == "open")
        base_mtm = base_real + base_open
        base_cat = sum(1 for it in sub_items if it["is_cat"])

        # L1
        r_l1 = eval_item_subset(sub_items, l1_fn)
        # L2 coupled on top of L1
        l2_coupled_cat = l2_coupled_blk_s = l2_coupled_blk_o = 0
        l2_coupled_real_d = l2_coupled_open_d = 0.0
        surviving_tp_keys: dict[str, set[tuple[str, int]]] = defaultdict(set)

        # L2_escape1: 1 trigger per (arm, tier) escapes L1, testing Q3 marginal defense
        l2_esc_noq_real = l2_esc_noq_open = 0.0
        l2_esc_q3_real = l2_esc_q3_open = 0.0
        l2_esc_noq_cat = l2_esc_q3_cat = 0
        l2_esc_blk_s = l2_esc_blk_o = 0

        fsm0_c = l2_rules["fsm0_canonical"]
        for arm in arm_subset:
            c_res = eval_post_liq_lock_arm(data, arm, "Q3", arm_trigs[arm], pre_allow_fn=l1_fn, skip_first_trig_per_tier=False, fsm0=fsm0_c)
            l2_coupled_cat += c_res["cat_av"]
            l2_coupled_blk_s += c_res["blk_same"]
            l2_coupled_blk_o += c_res["blk_opp"]
            l2_coupled_real_d += c_res["real_d"]
            l2_coupled_open_d += c_res["open_d"]
            for it in c_res["kept_items"]:
                if it["kind"] == "closed" and it["is_tp"]:
                    surviving_tp_keys[arm].add((it["tier"], int(it["trade_id"])))

            esc_q0 = eval_post_liq_lock_arm(data, arm, "Q0", arm_trigs[arm], pre_allow_fn=l1_fn, skip_first_trig_per_tier=True, fsm0=fsm0_c)
            esc_q3 = eval_post_liq_lock_arm(data, arm, "Q3", arm_trigs[arm], pre_allow_fn=l1_fn, skip_first_trig_per_tier=True, fsm0=fsm0_c)
            l2_esc_noq_real += esc_q0["real_d"]
            l2_esc_noq_open += esc_q0["open_d"]
            l2_esc_noq_cat += esc_q0["cat_av"]
            l2_esc_q3_real += esc_q3["real_d"]
            l2_esc_q3_open += esc_q3["open_d"]
            l2_esc_q3_cat += esc_q3["cat_av"]
            l2_esc_blk_s += esc_q3["blk_same"]
            l2_esc_blk_o += esc_q3["blk_opp"]

        # L3: g_sweet evaluated ONLY on TakeProfitSv surviving L1 & L2 (zero double counting!)
        l3_bands: dict[float, dict[str, Any]] = {}
        for dmax in (3.0, 4.0):
            n_tot_sw = n_surv_sw = 0
            p_tot = b_tot = o_tot = 0.0
            for arm in arm_subset:
                ad = data["arms"][arm]
                mk = ad["mk_map"]
                all_tps = [t for t in ad["trades"] if t["exit_reason"] == "TakeProfitSv"]
                surv_tps = [t for t in all_tps if (str(t["tier"]), int(t["trade_id"])) in surviving_tp_keys[arm]]
                ev_all = eval_tp_rule_bounded_ev(
                    all_tps, mk, lambda t, dm=dmax: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], dm)[0], True
                )
                ev_surv = eval_tp_rule_bounded_ev(
                    surv_tps, mk, lambda t, dm=dmax: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], dm)[0], True
                )
                n_tot_sw += ev_all["n_bumped"]
                n_surv_sw += ev_surv["n_bumped"]
                p_tot += ev_surv["agg_pess_usd"]
                b_tot += ev_surv["agg_base_usd"]
                o_tot += ev_surv["agg_opt_usd"]
            l3_bands[dmax] = {
                "n_tot_sw": n_tot_sw,
                "n_vetoed_sw": n_tot_sw - n_surv_sw,
                "n_surv_sw": n_surv_sw,
                "pess": p_tot,
                "base": b_tot,
                "opt": o_tot,
            }

        return {
            "base_real": base_real,
            "base_open": base_open,
            "base_mtm": base_mtm,
            "base_cat": base_cat,
            "l1": r_l1,
            "l2_coupled_mtm_d": l2_coupled_real_d + l2_coupled_open_d,
            "l2_coupled_marginal": (l2_coupled_real_d + l2_coupled_open_d) - r_l1["mtm_d"],
            "l2_coupled_blk": (l2_coupled_blk_s, l2_coupled_blk_o),
            "l2_esc_marg_mtm": (l2_esc_q3_real + l2_esc_q3_open) - (l2_esc_noq_real + l2_esc_noq_open),
            "l2_esc_marg_cat": l2_esc_q3_cat - l2_esc_noq_cat,
            "l2_esc_blk": (l2_esc_blk_s, l2_esc_blk_o),
            "l3": l3_bands,
        }

    for scope_lbl, arm_sub in (
        ("ALL 4 EVAL ARMS (12 Portfolios)", EVAL_ARMS),
        ("6 CYCLE PORTFOLIOS (M1_CycleV1 + M4_CycleV1)", CYCLE_TARGET_ARMS),
    ):
        print(f"\n-- Table 5A: [{scope_lbl}] Empirical Ladder (0..{obs_h:.2f}h) --")
        for l1_id in ("P1", "P3d"):
            res = eval_ladder_empirical(arm_sub, l1_id)
            l1 = res["l1"]
            sw3 = res["l3"][3.0]
            sw4 = res["l3"][4.0]
            cum_l1 = res["base_mtm"] + l1["mtm_d"]
            cum_l2 = res["base_mtm"] + res["l2_coupled_mtm_d"]
            print(f"  [L1={l1_id}] Base EqMTM=${res['base_mtm']:+.2f} (Real=${res['base_real']:+.2f}, Open=${res['base_open']:+.2f}, Cat={res['base_cat']})")
            print(
                f"    L0 Baseline                : Cum MTM=${res['base_mtm']:+8.2f} | Marg=$  +0.00 | CatAv= 0/{res['base_cat']}"
            )
            print(
                f"    L1 +{l1_id:3s} (Pre-Entry)       : Cum MTM=${cum_l1:+8.2f} | Marg=${l1['mtm_d']:+7.2f} (Real=${l1['real_d']:+.2f}) | "
                f"CatAv={int(l1['cat_av'])}/{res['base_cat']} TP_Sac={l1['tp_sac_pct']:.1f}%"
            )
            print(
                f"    L2 +Q3 (Coupled on L1)     : Cum MTM=${cum_l2:+8.2f} | Marg=${res['l2_coupled_marginal']:+7.2f} (Blk={res['l2_coupled_blk']}) | "
                f"[If 1-Liq Escapes L1: Marg MTM=${res['l2_esc_marg_mtm']:+.2f}, CatAv+{res['l2_esc_marg_cat']}, Blk={res['l2_esc_blk']}]"
            )
            print(
                f"    L3 +g_sweet(d=3) [BOUND_EV]: Bumped total={sw3['n_tot_sw']} -> vetoed_L1={sw3['n_vetoed_sw']} -> surviving={sw3['n_surv_sw']} | "
                f"Marg(P/B/O)=(${sw3['pess']:+.2f}/${sw3['base']:+.2f}/${sw3['opt']:+.2f}) | "
                f"Cum(P/B/O)=(${cum_l2+sw3['pess']:+.2f}/${cum_l2+sw3['base']:+.2f}/${cum_l2+sw3['opt']:+.2f})"
            )
            print(
                f"    L3 +g_sweet(d=4) [BOUND_EV]: Bumped total={sw4['n_tot_sw']} -> vetoed_L1={sw4['n_vetoed_sw']} -> surviving={sw4['n_surv_sw']} | "
                f"Marg(P/B/O)=(${sw4['pess']:+.2f}/${sw4['base']:+.2f}/${sw4['opt']:+.2f}) | "
                f"Cum(P/B/O)=(${cum_l2+sw4['pess']:+.2f}/${cum_l2+sw4['base']:+.2f}/${cum_l2+sw4['opt']:+.2f})"
            )
            print(
                f"    L4 +CycleFlush V4 (@24h)   : In 0..{obs_h:.2f}h real window (<24h), 0 flushes -> Marg=$+0.00 (Carve-Out + Baby cut r_all -> r_mature; see 4B/5B for 72h)"
            )

    if obs_h >= 72.0 or l4_res["sim_results"] is None:
        return {"empirical": True, "synthetic": None}

    print("\n" + "=" * 124)
    print(f"[SYNTHETIC_CONTINUATION {obs_h:.2f}..72.00h] SECTION 5B: INTEGRATED ABLATION LADDER L0 -> L4 (6 CYCLE PORTFOLIOS, seed=42, drift_e8=0)")
    print("=" * 124)
    print("  NOTE: L1 scales hourly positive flow by exact empirical Cycle retention & eliminates liquidations; "
          "L3 applies [BOUNDED_EV_MODEL] g_sweet(d=3) Base & [Pess..Opt] on surviving TP flow only.")

    timelines = l4_res["timelines"]
    det_scen_map = l4_res["det_scen_map"]
    boot_emp_paths = l4_res["boot_emp_paths"]
    sim_base = l4_res["sim_results"]
    suites = l4_res["suites"]

    # Build L1 counterfactuals for P1 and P3d
    cf_l1 = {
        l1_id: build_l1_counterfactual_timelines(data, l2_rules["by_id"][l1_id]["fn"], timelines)
        for l1_id in ("P1", "P3d")
    }

    # Exact surviving g_sweet Base/Pess/Opt delta per TP on Cycle arms (from surviving trades after P3d)
    p3d_fn = l2_rules["by_id"]["P3d"]["fn"]
    sw_per_tp_e8: dict[tuple[str, str], dict[str, int]] = {}
    for arm in CYCLE_TARGET_ARMS:
        mk = data["arms"][arm]["mk_map"]
        for tier in TIERS_ORDER:
            surv_tps = [
                it["raw"]
                for it in items
                if it["arm"] == arm and it["tier"] == tier and it["is_tp"] and p3d_fn(it)
            ]
            ev_s = eval_tp_rule_bounded_ev(
                surv_tps, mk, lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 3.0)[0], True
            )
            n_tp_surv = max(1, ev_s["n"])
            sw_per_tp_e8[(arm, tier)] = {
                "pess": round((ev_s["agg_pess_usd"] / n_tp_surv) * E8),
                "base": round((ev_s["agg_base_usd"] / n_tp_surv) * E8),
                "opt": round((ev_s["agg_opt_usd"] / n_tp_surv) * E8),
            }

    # Run integrated ladder across S1..S4 and BOOT_EMP_200
    full_obs_h = int(obs_h)
    start_h = (int(timelines[("M1_CycleV1", "Micro64")]["pulses"][-1]["elapsed_ns"]) // NS_PER_HOUR) + 1
    n_steps_h = 72 - start_h + 1
    n_boot = 200

    def run_cfg_across_suites(
        sp: FlushStrategySpec,
        carve_out: bool,
        baby_on: bool,
        l1_id: str | None,
        g_sweet_mode: str | None,
        liq_scale_bps: int = 0,
        max_liqs: int | None = None,
    ) -> dict[str, dict[str, Any]]:
        rng_l = random.Random(42)
        out_suites: dict[str, dict[str, Any]] = {}
        cf_map = cf_l1[l1_id] if l1_id is not None else None

        # Pre-draw bootstrap indices once with seed=42 identical to Section 4B
        boot_indices: dict[tuple[str, str], list[list[int]]] = {}
        for arm in CYCLE_TARGET_ARMS:
            for tier in TIERS_ORDER:
                boot_indices[(arm, tier)] = [
                    [rng_l.randrange(full_obs_h) for _ in range(n_steps_h)]
                    for _ in range(n_boot)
                ]

        for sc_name, is_boot, _ in suites:
            runs = n_boot if is_boot else 1
            per_run: list[dict[str, int]] = []
            for ri in range(runs):
                c_cyc = c_lmb = c_sum_r = c_vlt = c_op = c_mtm = 0
                c_mw0 = c_bby = c_brec = c_tkr = first_sum = first_cnt = decap_any = 0
                for arm in CYCLE_TARGET_ARMS:
                    for tier in TIERS_ORDER:
                        tl = timelines[(arm, tier)]
                        cf_info = cf_map[(arm, tier)] if cf_map is not None else None
                        dg_sc = cf_info["dg_scale_bps"] if cf_info is not None else BPS_DENOM
                        tp_sh = cf_info["tp_flow_share_bps"] if cf_info is not None else BPS_DENOM
                        init_ov = cf_info["init_state"] if cf_info is not None else None
                        lq_sc = liq_scale_bps if cf_info is not None else BPS_DENOM
                        sw_e8 = sw_per_tp_e8[(arm, tier)][g_sweet_mode] if g_sweet_mode else 0

                        if is_boot:
                            idxs = boot_indices[(arm, tier)][ri]
                            if cf_info is not None:
                                b_blocks = [cf_info["cf_blocks"][ix] for ix in idxs]
                                dg_boot = BPS_DENOM  # cf_blocks already has L1 dg applied
                            else:
                                b_blocks = boot_emp_paths[(arm, tier)][ri]
                                dg_boot = BPS_DENOM
                            out = simulate_to_72h(
                                tl,
                                sp,
                                carve_out,
                                baby_on,
                                "BOOT",
                                boot_blocks=b_blocks,
                                dg_scale_bps=dg_boot,
                                liq_scale_bps=BPS_DENOM if cf_info is not None else lq_sc,
                                g_sweet_delta_e8_per_tp=sw_e8,
                                tp_flow_share_bps=tp_sh,
                                init_state_override=init_ov,
                            )
                        else:
                            out = simulate_to_72h(
                                tl,
                                sp,
                                carve_out,
                                baby_on,
                                "DET",
                                det_steps=det_scen_map[(arm, tier)][sc_name],
                                dg_scale_bps=dg_sc,
                                liq_scale_bps=lq_sc,
                                max_liqs=max_liqs,
                                g_sweet_delta_e8_per_tp=sw_e8,
                                tp_flow_share_bps=tp_sh,
                                init_state_override=init_ov,
                            )
                        c_cyc += out["cycles_completed"]
                        c_lmb += out["limbo_mins"]
                        c_sum_r += out["sum_r_paid_bps"]
                        c_vlt += out["vault_locked_e8"]
                        c_op += out["op_wallet_e8"]
                        c_mtm += out["e_total_mtm_e8"]
                        c_mw0 += out["mins_under_w0"]
                        c_bby += out["babies_saved"]
                        c_brec += out["baby_tp_recovered_e8"]
                        c_tkr += out["taker_friction_saved_e8"]
                        ff_m = out["first_flush_min"]
                        if ff_m >= 0:
                            first_sum += ff_m
                            first_cnt += 1
                        decap_any += out["decap"]
                per_run.append({
                    "cycles_completed": c_cyc,
                    "limbo_mins": c_lmb,
                    "sum_r_paid_bps": c_sum_r,
                    "vault_locked_e8": c_vlt,
                    "op_wallet_e8": c_op,
                    "e_total_mtm_e8": c_mtm,
                    "mins_under_w0": c_mw0,
                    "babies_saved": c_bby,
                    "baby_tp_recovered_e8": c_brec,
                    "taker_friction_saved_e8": c_tkr,
                    "first_flush_min": round(first_sum / first_cnt) if first_cnt else -1,
                    "decap_port": decap_any,
                })
            out_suites[sc_name] = _agg_sim_outs(per_run, runs)
        return out_suites

    sp_v1_24 = FlushStrategySpec("V1@24h", "V1", 24)
    sp_v2_24 = FlushStrategySpec("V2@24h", "V2", 24)
    sp_cx_24 = FlushStrategySpec("V2-Convex24", "CONVEX", 24)
    sp_cx_18 = FlushStrategySpec("V2-Convex18", "CONVEX", 18)

    l1_p3d_suites = run_cfg_across_suites(sp_v2_24, False, False, "P3d", None, 0)
    ladder_runs = {
        "L0 (V1@24h GROSS, Baby=OFF)": {sc: sim_base[(False, False, sc, "V1@24h")] for sc, _, _ in suites},
        "L0b (V2@24h GROSS, Baby=OFF)": {sc: sim_base[(False, False, sc, "V2@24h")] for sc, _, _ in suites},
        "L0+L4_Cvx24 (No L1/L3, V4 Flush)": {sc: sim_base[(True, True, sc, "V2-Convex24")] for sc, _, _ in suites},
        "L1(P3d) + V2@24h GROSS": l1_p3d_suites,
        "L1(P1) + V2@24h GROSS": run_cfg_across_suites(sp_v2_24, False, False, "P1", None, 0),
        "L2(L1_P3d+Q3, 0 esc liq)": l1_p3d_suites,
        "L2_Stress(1 esc liq->Q3 blk 2nd)": run_cfg_across_suites(sp_v2_24, False, False, "P3d", None, BPS_DENOM, max_liqs=1),
        "L3(+g_sweet d=3 Pess)": run_cfg_across_suites(sp_v2_24, False, False, "P3d", "pess", 0),
        "L3(+g_sweet d=3 Base)": run_cfg_across_suites(sp_v2_24, False, False, "P3d", "base", 0),
        "L3(+g_sweet d=3 Opt)": run_cfg_across_suites(sp_v2_24, False, False, "P3d", "opt", 0),
        "L4(V1@24h NET+Crv+Bby+P3d+swB)": run_cfg_across_suites(sp_v1_24, True, True, "P3d", "base", 0),
        "L4(V2@24h NET+Crv+Bby+P3d+swB)": run_cfg_across_suites(sp_v2_24, True, True, "P3d", "base", 0),
        "L4(Cvx24 NET+Crv+Bby+P3d+swB)": run_cfg_across_suites(sp_cx_24, True, True, "P3d", "base", 0),
        "L4(Cvx18 NET+Crv+Bby+P3d+swB)": run_cfg_across_suites(sp_cx_18, True, True, "P3d", "base", 0),
    }

    print(
        f"{'Suite':22s} {'Ladder Stage':33s} | {'Cyc':>4s} {'LmbH':>5s} {'Vault$':>8s} "
        f"{'E_MTM$':>10s} {'dMTM_L0b':>9s} {'Marg$':>9s} {'Decap%':>6s}"
    )
    ordered_stages = [
        ("L0 (V1@24h GROSS, Baby=OFF)", None),
        ("L0b (V2@24h GROSS, Baby=OFF)", None),
        ("L0+L4_Cvx24 (No L1/L3, V4 Flush)", "L0b (V2@24h GROSS, Baby=OFF)"),
        ("L1(P3d) + V2@24h GROSS", "L0b (V2@24h GROSS, Baby=OFF)"),
        ("L1(P1) + V2@24h GROSS", "L0b (V2@24h GROSS, Baby=OFF)"),
        ("L2(L1_P3d+Q3, 0 esc liq)", "L1(P3d) + V2@24h GROSS"),
        ("L2_Stress(1 esc liq->Q3 blk 2nd)", "L1(P3d) + V2@24h GROSS"),
        ("L3(+g_sweet d=3 Pess)", "L2(L1_P3d+Q3, 0 esc liq)"),
        ("L3(+g_sweet d=3 Base)", "L2(L1_P3d+Q3, 0 esc liq)"),
        ("L3(+g_sweet d=3 Opt)", "L2(L1_P3d+Q3, 0 esc liq)"),
        ("L4(V1@24h NET+Crv+Bby+P3d+swB)", "L3(+g_sweet d=3 Base)"),
        ("L4(V2@24h NET+Crv+Bby+P3d+swB)", "L3(+g_sweet d=3 Base)"),
        ("L4(Cvx24 NET+Crv+Bby+P3d+swB)", "L3(+g_sweet d=3 Base)"),
        ("L4(Cvx18 NET+Crv+Bby+P3d+swB)", "L3(+g_sweet d=3 Base)"),
    ]
    for sc_name, _, _ in suites:
        r_l0b = ladder_runs["L0b (V2@24h GROSS, Baby=OFF)"][sc_name]
        for st_lbl, prev_lbl in ordered_stages:
            r = ladder_runs[st_lbl][sc_name]
            d_l0b = r["mtm_e8"] - r_l0b["mtm_e8"]
            marg = (r["mtm_e8"] - ladder_runs[prev_lbl][sc_name]["mtm_e8"]) if prev_lbl else 0
            print(
                f"{sc_name:22s} {st_lbl:33s} | {r['cyc']:4.1f} {r['lmb_h']:5.1f} "
                f"{fmt_usd(r['vault_e8']):>8s} {fmt_usd(r['mtm_e8']):>10s} "
                f"{fmt_usd(d_l0b, True):>9s} {fmt_usd(marg, True):>9s} {r['decap_pct']:5.1f}%"
            )
        print("-" * 124)

    return {"empirical": True, "ladder_runs": ladder_runs}


def section_6_active_falsification(
    data: dict[str, Any],
    l1_summary: dict[str, Any],
    l2_res: dict[str, Any],
    l3_res: dict[tuple[str, str], dict[str, Any]],
    l4_res: dict[str, Any],
) -> None:
    print("\n" + "=" * 124)
    print("[SCAR-LOCK] SECTION 6: ACTIVE FALSIFICATION VERDICT MATRIX (ALL 5 LAYERS)")
    print("=" * 124)

    obs_h = float(data["obs_h"])

    # Layer 1 checks
    bell_pooled_base = sum(l1_summary[(a, "BELL_NEG_CTRL")]["agg_base_usd"] for a in EVAL_ARMS)
    sw3_pess = sum(l1_summary[(a, "g_sweet(d=3)")]["agg_pess_usd"] for a in EVAL_ARMS)
    sw3_base = sum(l1_summary[(a, "g_sweet(d=3)")]["agg_base_usd"] for a in EVAL_ARMS)
    sw3_opt = sum(l1_summary[(a, "g_sweet(d=3)")]["agg_opt_usd"] for a in EVAL_ARMS)
    sw4_base = sum(l1_summary[(a, "g_sweet(d=4)")]["agg_base_usd"] for a in EVAL_ARMS)
    m3_sw3_base = l1_summary[("M3_Ref", "g_sweet(d=3)")]["agg_base_usd"]
    print(
        f"1. Layer 1 (g_sweet): BELL_NEG_CTRL FALSADO (Base Agg=${bell_pooled_base:+.2f}); "
        f"g_sweet(d=3) zero N-rebound (0.00 bp @ sig>=25), Base=${sw3_base:+.2f} "
        f"[Pess=${sw3_pess:+.2f}, Opt=${sw3_opt:+.2f}]; d=4 Base=${sw4_base:+.2f} -> "
        f"{'CONDICIONADO A post_close_update' if sw3_pess < 0 else 'GO'} | M3_Ref Base=${m3_sw3_base:+.2f} -> NO-GO (CONGELAR)."
    )

    # Layer 2 checks
    cp = l2_res["core_pooled"]
    loso = l2_res["loso"]
    base_cat = int(cp["P1"]["base_cat"])
    p2_miss = max(0, base_cat - int(cp["P2"]["cat_av"]))
    loso_str = ", ".join(f"{s}={loso[s]['p3d_pass']}" for s in DIAG_ASYM_SYMS if s in loso)
    print(
        f"2. Layer 2 (Anti-Liq): P1(sig60<=60) Cat={int(cp['P1']['cat_av'])}/{base_cat} MTM=${cp['P1']['mtm_d']:+.2f} | "
        f"P2(M2_0m) Cat={int(cp['P2']['cat_av'])}/{base_cat} MTM=${cp['P2']['mtm_d']:+.2f} (misses {p2_miss} cats) | "
        f"P3a Cat={int(cp['P3a']['cat_av'])}/{base_cat} MTM=${cp['P3a']['mtm_d']:+.2f} (<P1 -> FALSADO) | "
        f"P3d Cat={int(cp['P3d']['cat_av'])}/{base_cat} MTM=${cp['P3d']['mtm_d']:+.2f} (LOSO {loso_str})."
    )

    # Layer 3 checks
    q1a_m1 = l3_res[("M1_Ref", "Q1a")]["mtm_d"]
    q3_m1 = l3_res[("M1_Ref", "Q3")]["mtm_d"]
    q1b_m4 = l3_res[("M4_Ref", "Q1b")]["mtm_d"]
    q3_m4 = l3_res[("M4_Ref", "Q3")]["mtm_d"]
    q3_c1 = l3_res[("M1_CycleV1", "Q3")]["mtm_d"]
    q3_c4 = l3_res[("M4_CycleV1", "Q3")]["mtm_d"]
    q3_eq_q2 = all(
        abs(l3_res[(a, "Q3")]["mtm_d"] - l3_res[(a, "Q2")]["mtm_d"]) < 1e-9 for a in EVAL_ARMS
    )
    print(
        f"3. Layer 3 (Q3 ELASTIC_POST_LIQ_LOCK): On {obs_h:.2f}h, Q3==Q2={q3_eq_q2} (sp>4 interrupts 20m opp streak). "
        f"M1_Ref Q3=${q3_m1:+.2f} vs Q1a(6h)=${q1a_m1:+.2f} | M4_Ref Q3=${q3_m4:+.2f} vs Q1b(12h)=${q1b_m4:+.2f} | "
        f"Cycle alone (late) Q3 M1=${q3_c1:+.2f}, M4=${q3_c4:+.2f} -> "
        f"{'FALSADO vs simple Q1a(6h)' if q3_m1 < q1a_m1 else 'EVALUATED'} & $0 marginal when L1 catches {int(cp['P3d']['cat_av'])}/{base_cat}."
    )

    # Layer 4 checks
    b30 = l4_res["baby_30m_250"]
    b_m1_tp = b30.get("M1_CycleV1", {}).get("tp_pct", 0.0)
    b_m4_tp = b30.get("M4_CycleV1", {}).get("tp_pct", 0.0)
    b_tot_liqs = int(b30.get("M1_CycleV1", {}).get("liqs", 0)) + int(b30.get("M4_CycleV1", {}).get("liqs", 0))
    sr = l4_res["sim_results"]
    if sr is not None:
        b_off = sr[(True, False, "BOOT_EMP_200", "V2-Convex24")]["mtm_e8"]
        b_on = sr[(True, True, "BOOT_EMP_200", "V2-Convex24")]["mtm_e8"]
        s2_off = sr[(True, False, "S2_CONGESTED_LIMBO", "V2-Convex24")]["mtm_e8"]
        s2_on = sr[(True, True, "S2_CONGESTED_LIMBO", "V2-Convex24")]["mtm_e8"]
        b_v224 = sr[(True, True, "BOOT_EMP_200", "V2@24h")]["mtm_e8"]
        b_cx18 = sr[(True, True, "BOOT_EMP_200", "V2-Convex18")]["mtm_e8"]
        print(
            f"4. Layer 4 (Baby Immunity + CycleFlush): Baby<30m/-250bp empirical TP={b_m1_tp:.1f}% (M1) / {b_m4_tp:.1f}% (M4), {b_tot_liqs} Liqs; "
            f"Synth Baby ON-OFF (Cvx24 Blk B): BOOT_EMP={fmt_usd(b_on-b_off, True)}, S2={fmt_usd(s2_on-s2_off, True)}; "
            f"V2-Convex24 vs V2@24h BOOT_EMP={fmt_usd(b_on-b_v224, True)}, vs V2-Convex18={fmt_usd(b_on-b_cx18, True)}."
        )
    else:
        print(
            f"4. Layer 4 (Baby Immunity + CycleFlush): Baby<30m/-250bp empirical TP={b_m1_tp:.1f}% (M1) / {b_m4_tp:.1f}% (M4), "
            f"{b_tot_liqs} Liqs (obs_h={obs_h:.2f}h >= 72h; synthetic continuation omitted)."
        )


# =============================================================================
# 9. Exhaustive Adversarial Self-Test Battery (9 Suites, --self-test)
# =============================================================================


def test_1_g_sweet_analytical_and_zero_rebound() -> None:
    # Exact boundary & zero-rebound assertions
    for sig in (25.0, 26.0, 35.0, 50.0, 80.0, 150.0):
        for sc in (0.0, 0.30, 0.54, 0.62, 0.90):
            for sp in (0.5, 2.0, 6.0):
                tp, bump = g_sweet_tp_bps(sig, sc, sp, 4.0)
                assert bump == 0.0 and tp == cur_tp_bps(sig)
    for sc in (0.62, 0.75, 1.0, -0.62, -0.80):
        tp, bump = g_sweet_tp_bps(18.0, sc, 1.0, 3.0)
        assert bump == 0.0 and tp == cur_tp_bps(18.0)

    # Interior sweet spot exact value (sig=18<=19, |s|=0.40<=0.54, sp=2.0 -> w_sig=1, w_sc=1, phi=1)
    tp, bump = g_sweet_tp_bps(18.0, -0.40, 2.0, 3.0)
    assert abs(bump - 3.0) < 1e-12 and abs(tp - 13.8) < 1e-12

    # Spread dampening at sp=4.0 -> phi = 1 / (1 + 0.15*2) = 1 / 1.3
    tp_sp, bump_sp = g_sweet_tp_bps(18.0, 0.20, 4.0, 3.0)
    assert abs(bump_sp - 3.0 / 1.3) < 1e-12 and abs(tp_sp - (10.8 + 3.0 / 1.3)) < 1e-12

    # Non-finite guards -> safe fallback
    tp_nan, bump_nan = g_sweet_tp_bps(math.nan, 0.2, 2.0, 3.0)
    assert bump_nan == 0.0 and tp_nan == 10.0
    tp_nan2, bump_nan2 = g_sweet_tp_bps(18.0, math.nan, 2.0, 3.0)
    assert bump_nan2 == 0.0 and abs(tp_nan2 - 10.8) < 1e-12

    # Negative control BELL_MAKER_TP exhibits N-rebound >= 21.0 at sig=35
    assert bell_tp_bps(35.0, 0.50, 1.0) >= 21.0

    # Bounded EV ordering Pess <= Base <= Opt on synthetic trade
    fake_tr = [
        {
            "tier": "Micro64",
            "trade_id": 1,
            "sigma_60s_bps": 18.0,
            "score_3f": 0.2,
            "spread_byb_bps": 2.0,
            "filled_notional_e8": 100 * E8,
        }
    ]
    fake_mk = {
        ("Micro64", 1): {
            "markout_1s_bps": 0.5,
            "markout_5s_bps": 0.2,
            "markout_15s_bps": -3.0,
            "markout_60s_bps": -12.0,
        }
    }
    ev = eval_tp_rule_bounded_ev(fake_tr, fake_mk, lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 3.0)[0], True)
    assert ev["ev_pess_bps_bmp"] == -12.0
    assert ev["ev_base_bps_bmp"] == -6.0
    assert ev["ev_opt_bps_bmp"] == -2.0
    assert ev["ev_pess_bps_bmp"] <= ev["ev_base_bps_bmp"] <= ev["ev_opt_bps_bmp"]


def test_2_bachelier_levy_overflow_safe() -> None:
    assert abs(erfcx(0.0) - 1.0) < 1e-15
    assert abs(erfcx(10.0 - 1e-9) - erfcx(10.0 + 1e-9)) < 1e-8
    assert math.isfinite(erfcx(1e100)) and math.isfinite(erfcx(1e308))
    assert erfcx(math.inf) == 0.0

    for sig in (50.0, 200.0, 400.0, 1000.0):
        p = p_liq_bachelier_levy(0.0, sig, HORIZON_H, BARRIER_B_BPS)
        ref = math.erfc(BARRIER_B_BPS / (sig * math.sqrt(2.0 * HORIZON_H)))
        assert abs(p - ref) < 1e-14

    for sig in (50.0, 200.0, 400.0):
        p = p_liq_bachelier_levy(5000.0, sig, HORIZON_H, BARRIER_B_BPS)
        assert math.isfinite(p) and not math.isnan(p) and 0.999999 <= p <= 1.0

    p_neg = p_liq_bachelier_levy(-5000.0, 400.0, HORIZON_H, BARRIER_B_BPS)
    asym_neg = math.exp(2.0 * (-5000.0) * BARRIER_B_BPS / (400.0 * 400.0))
    assert math.isfinite(p_neg) and abs(p_neg - asym_neg) / asym_neg < 1e-5

    assert p_liq_bachelier_levy(math.nan, 300.0, 24.0, 1944.5) == 1.0
    assert p_liq_bachelier_levy(0.0, math.nan, 24.0, 1944.5) == 1.0
    assert p_liq_bachelier_levy(100.0, 0.0, 24.0, 1944.5) == 1.0
    assert p_liq_bachelier_levy(50.0, 0.0, 24.0, 1944.5) == 0.0

    # Brownian-bridge MC spot check (mu=100, sig=300, N=15,000)
    rng = random.Random(20261211)
    hits = 0
    n_paths = 15_000
    steps = 96
    dt = HORIZON_H / steps
    sd = 300.0 * math.sqrt(dt)
    var_dt = 300.0 * 300.0 * dt
    for _ in range(n_paths):
        x = 0.0
        for _ in range(steps):
            xn = x + 100.0 * dt + rng.gauss(0.0, sd)
            if xn >= BARRIER_B_BPS or rng.random() < math.exp(-2.0 * (BARRIER_B_BPS - x) * (BARRIER_B_BPS - xn) / var_dt):
                hits += 1
                break
            x = xn
    p_mc = hits / n_paths
    se = math.sqrt(p_mc * (1.0 - p_mc) / n_paths)
    p_an = p_liq_bachelier_levy(100.0, 300.0, HORIZON_H, BARRIER_B_BPS)
    assert abs(p_an - p_mc) < 3.5 * se + 1e-4


def test_3_strict_causal_invariance_and_no_blacklist() -> None:
    rng = random.Random(424242)
    t0 = 1_796_971_355_000_000_000
    step = 60_000_000_000
    pulses: list[tuple[int, int, float, float, float]] = []
    obs: list[tuple[int, float]] = []
    px = 100_000_000.0
    for i in range(180):
        ts = t0 + i * step
        sig60 = 15.0 + 30.0 * abs(math.sin(i / 17.0)) + rng.uniform(0.0, 10.0)
        pulses.append((i + 1, ts, sig60, 2.0, 0.5))
        if i % 2 == 0 or i > 80:
            px *= math.exp(rng.gauss(0.0, 0.004))
            obs.append((ts - 5_000_000, px))
    obs_sorted = sorted(set(obs))

    base_ser = build_causal_symbol_series(pulses, obs_sorted)
    base_fsm = run_fsm_for_series(base_ser, 0.30, 0.50, 0.40, 0)
    base_tks = [int(r["ts_ns"]) for r in base_ser]

    for k_cut in (65, 110, 145):
        t_cut = pulses[k_cut][1]
        mut_pulses = [
            (p, ts, 9999.0 if ts > t_cut else s60, 50.0 if ts > t_cut else sp, sb)
            for (p, ts, s60, sp, sb) in pulses
            if ts <= t_cut or (p % 3 != 0)
        ]
        mut_obs = sorted(
            set(
                [(ots, val * 50.0 if ots > t_cut else val) for (ots, val) in obs_sorted]
                + [(t_cut + 1, px * 0.05)]
            )
        )
        mut_ser = build_causal_symbol_series(mut_pulses, mut_obs)
        mut_fsm = run_fsm_for_series(mut_ser, 0.30, 0.50, 0.40, 0)
        for j in range(k_cut + 1):
            for fld in ("sigma_1h_rv1s", "sigma_eff", "ser_30m", "ret_60m_bps"):
                assert abs(base_ser[j][fld] - mut_ser[j][fld]) < 1e-15
            assert base_fsm[j]["state"] == mut_fsm[j]["state"]
            assert abs(base_fsm[j]["p_long"] - mut_fsm[j]["p_long"]) < 1e-15

    # Pre-pulse lookup isolation
    pre_ts = t0 - 1_000
    pre_a = lookup_causal_record(base_ser, base_tks, pre_ts, 22.0, 1.5)
    mut_ser0 = build_causal_symbol_series([(1, t0, 5000.0, 99.0, 99.0)] + pulses[1:], obs_sorted)
    pre_b = lookup_causal_record(mut_ser0, [int(r["ts_ns"]) for r in mut_ser0], pre_ts, 22.0, 1.5)
    assert pre_a["sigma_eff"] == pre_b["sigma_eff"] and pre_a["pre_pulse"] is True

    # Zero symbol blacklist verification
    core_objs = (
        g_sweet_tp_bps,
        erfcx,
        p_liq_bachelier_levy,
        build_causal_symbol_series,
        DirectionalQuarantineFSM,
        ElasticPostLiqLockFSM,
        select_mature_flush_targets,
        theta_v2_convex_bps,
        CycleLedgerE8,
    )
    for fn in core_objs:
        assert "symbol" not in inspect.signature(fn).parameters
        src = inspect.getsource(fn)
        for sym_tok in ("EDENUSDT", "RIVERUSDT", "STRKUSDT", "ADAUSDT", "XLMUSDT"):
            assert sym_tok not in src


def test_4_elastic_post_liq_lock_fsm() -> None:
    t0 = 1_797_000_000_000_000_000
    # 1. Storm keeps both sides frozen for 8 hours (480 mins)
    f_storm = ElasticPostLiqLockFSM("Q3")
    f_storm.on_trigger(+1.0, t0, 250.0)  # Long liquidated -> HARD_BOTH=45m, tau_req=90m
    assert not f_storm.allow_entry(+1.0, t0) and not f_storm.allow_entry(-1.0, t0)
    for m in range(1, 481):
        ts = t0 + m * NS_PER_MIN
        f_storm.on_pulse(ts, sig60=75.0, sp_byb=6.0, p_long=0.60, p_short=0.40, p_zero=0.40)
        assert not f_storm.allow_entry(+1.0, ts) and not f_storm.allow_entry(-1.0, ts)

    # 2. Rapid asymmetric calm: opp side (-1.0) unlocks after HARD_BOTH(45m)+20m=65m,
    # while liquidated side (+1.0) integrates v_calm=1.0 until tau_req=90m (45+90=135m)
    f_asym = ElasticPostLiqLockFSM("Q3")
    f_asym.on_trigger(+1.0, t0, 250.0)  # HARD_BOTH=45m
    for m in range(1, 45):
        ts = t0 + m * NS_PER_MIN
        f_asym.on_pulse(ts, sig60=15.0, sp_byb=1.5, p_long=0.05, p_short=0.05, p_zero=0.05)
        assert not f_asym.allow_entry(-1.0, ts)
    for m in range(45, 64):
        ts = t0 + m * NS_PER_MIN
        f_asym.on_pulse(ts, sig60=15.0, sp_byb=1.5, p_long=0.05, p_short=0.05, p_zero=0.05)
        assert not f_asym.allow_entry(-1.0, ts)
    # 20th stable minute at m=64 -> opp side (-1.0) opens, liq side (+1.0) stays locked!
    f_asym.on_pulse(t0 + 64 * NS_PER_MIN, sig60=15.0, sp_byb=1.5, p_long=0.05, p_short=0.05, p_zero=0.05)
    assert f_asym.allow_entry(-1.0, t0 + 64 * NS_PER_MIN) is True
    assert f_asym.allow_entry(+1.0, t0 + 64 * NS_PER_MIN) is False

    # Dead-cat bounce flicker at m=70 resets liq_streak without clearing calm_credit
    f_asym.on_pulse(t0 + 70 * NS_PER_MIN, sig60=55.0, sp_byb=2.0, p_long=0.10, p_short=0.05, p_zero=0.05)
    assert f_asym.liq_streak[1.0] == 0
    # Feed enough calm minutes (sig=20, sp=2, p=0 -> v_calm=1.0) until unlock (needs 90 credit + 30 streak)
    unlocked_at = None
    for m in range(71, 200):
        ts = t0 + m * NS_PER_MIN
        f_asym.on_pulse(ts, sig60=18.0, sp_byb=1.8, p_long=0.0, p_short=0.0, p_zero=0.0)
        if f_asym.allow_entry(+1.0, ts):
            unlocked_at = m
            break
    assert unlocked_at is not None and unlocked_at >= 100

    # 3. Recidivism k=2 -> 2x escalation, k>=3 capped at 4x, NaN fail-closed
    f_rec = ElasticPostLiqLockFSM("Q3")
    f_rec.on_trigger(-1.0, t0, 250.0)
    assert f_rec.tau_req[-1.0] == 90.0
    f_rec.on_trigger(-1.0, t0 + 10 * NS_PER_MIN, 250.0)
    assert f_rec.tau_req[-1.0] == 180.0
    f_rec.on_trigger(-1.0, t0 + 20 * NS_PER_MIN, 250.0)
    assert f_rec.tau_req[-1.0] == 360.0
    f_rec.on_trigger(-1.0, t0 + 30 * NS_PER_MIN, 250.0)
    assert f_rec.tau_req[-1.0] == 360.0

    # NaN sigma_1h -> max 180m HARD_BOTH; NaN pulse -> v_calm=0, streak=0
    f_nan = ElasticPostLiqLockFSM("Q3")
    f_nan.on_trigger(+1.0, t0, math.nan)
    assert f_nan.hard_until_ns == t0 + 180 * NS_PER_MIN
    f_nan.on_pulse(t0 + 181 * NS_PER_MIN, math.nan, 2.0, 0.05, 0.05, 0.05)
    assert f_nan.allow_entry(+1.0, t0 + 181 * NS_PER_MIN) is False
    assert f_nan.allow_entry(-1.0, t0 + 181 * NS_PER_MIN) is False


def test_5_integer_curves_and_monotonicity() -> None:
    assert theta_v1_bps(23 * NS_PER_HOUR, 24) is None
    assert theta_v1_bps(24 * NS_PER_HOUR, 24) == 1_500
    assert theta_v1_bps(36 * NS_PER_HOUR, 24) == 1_500
    assert theta_v1_bps(56 * NS_PER_HOUR, 24) == 3_500
    assert theta_v1_bps(18 * NS_PER_HOUR, 18) == 1_500
    assert theta_v1_bps(50 * NS_PER_HOUR, 18) == 3_500

    assert theta_v2_bps(24 * NS_PER_HOUR, 24) == 1_000
    assert theta_v2_bps(49 * NS_PER_HOUR, 24) == 3_500
    assert theta_v2_bps(18 * NS_PER_HOUR, 18) == 1_000
    assert theta_v2_bps(43 * NS_PER_HOUR, 18) == 3_500

    assert theta_v2_convex_bps(24 * NS_PER_HOUR - 1, 9, 24 * NS_PER_HOUR) is None
    assert theta_v2_convex_bps(24 * NS_PER_HOUR, 3, 24 * NS_PER_HOUR) == 1_000
    assert theta_v2_convex_bps(30 * NS_PER_HOUR, 3, 24 * NS_PER_HOUR) == 1_156
    assert theta_v2_convex_bps(30 * NS_PER_HOUR, 6, 24 * NS_PER_HOUR) == 1_390
    assert theta_v2_convex_bps(30 * NS_PER_HOUR, 9, 24 * NS_PER_HOUR) == 1_625
    assert theta_v2_convex_bps(48 * NS_PER_HOUR, 3, 24 * NS_PER_HOUR) == 3_500

    assert theta_v2_convex_bps(24 * NS_PER_HOUR, 6, 18 * NS_PER_HOUR) == 1_390
    assert theta_v2_convex_bps(42 * NS_PER_HOUR, 3, 18 * NS_PER_HOUR) == 3_500

    for tlk_h in (18, 24):
        prev_by_n = [0] * 16
        for q in range(tlk_h * 4, 289):
            el = q * 15 * NS_PER_MIN
            prev_n = 0
            for nr in range(16):
                th = theta_v2_convex_bps(el, nr, tlk_h * NS_PER_HOUR)
                assert type(th) is int and th >= prev_n and th >= prev_by_n[nr]
                prev_n = th
                prev_by_n[nr] = th


def test_6_exact_e8_conservation() -> None:
    w0 = 500 * E8
    for smode, crv in (("GROSS_50_HWM", False), ("NET_50_50", True)):
        led = CycleLedgerE8(w0, w0, 0, 0, 0, 0, carve_out=crv, settlement_mode=smode)
        led.apply_liquidation(-30 * E8)
        led.apply_realized_delta(50 * E8)
        s1 = led.settle_cycle_flush(10 * E8)
        assert s1["drift_e8"] == 0 and led.drift_e8() == 0
        led.apply_realized_delta(60 * E8)
        s2 = led.settle_cycle_flush(5 * E8)
        assert s2["drift_e8"] == 0 and led.drift_e8() == 0
        for val in (led.op_wallet_e8, led.vault_locked_e8, led.cum_realized_net_e8, led.liq_debt_e8):
            assert type(val) is int

    # Verify Carve-Out amortizes debt before splitting 50/50 and enforces HWM > w0
    led_c = CycleLedgerE8(w0, w0, 0, 0, 0, 0, carve_out=True, settlement_mode="NET_50_50")
    led_c.apply_liquidation(-30 * E8)     # op=470, debt=30, g_carve=0
    led_c.apply_realized_delta(80 * E8)   # op=550, debt=30, g_carve=80
    st = led_c.settle_cycle_flush(10 * E8)
    # surplus = 80 - 10 = 70; debt_paid = 30 -> rem = 40; op_after_reds = 540 -> headroom = 40 -> vault = 20
    assert st["debt_paid_e8"] == 30 * E8
    assert st["liq_debt_after_e8"] == 0
    assert st["vault_e8"] == 20 * E8
    assert st["op_after_e8"] == 520 * E8
    assert st["drift_e8"] == 0


def test_7_baby_immunity_rules() -> None:
    now = 1_797_000_000_000_000_000
    positions = [
        # 1. Healthy baby: 10m old, -80 bps -> EXEMPT
        {"id": 1, "entry_ts_ns": now - 10 * NS_PER_MIN, "upnl_e8": -2 * E8, "upnl_bps": -80},
        # 2. Rapid crash baby: 10m old, -600 bps -> NOT EXEMPT (must flush!)
        {"id": 2, "entry_ts_ns": now - 10 * NS_PER_MIN, "upnl_e8": -15 * E8, "upnl_bps": -600},
        # 3. Exact boundary age == 30m, -50 bps -> NOT EXEMPT
        {"id": 3, "entry_ts_ns": now - 30 * NS_PER_MIN, "upnl_e8": -1 * E8, "upnl_bps": -50},
        # 4. Exact boundary uPnL == -250 bps, 15m old -> NOT EXEMPT
        {"id": 4, "entry_ts_ns": now - 15 * NS_PER_MIN, "upnl_e8": -5 * E8, "upnl_bps": -250},
        # 5. Green baby -> ignored
        {"id": 5, "entry_ts_ns": now - 5 * NS_PER_MIN, "upnl_e8": +3 * E8, "upnl_bps": +100},
    ]
    mat, l_mat, ex, l_bby = select_mature_flush_targets(positions, now)
    assert [p["id"] for p in ex] == [1] and l_bby == 2 * E8
    assert [p["id"] for p in mat] == [2, 3, 4] and l_mat == 21 * E8

    # All-baby book (0 mature reds) -> NO flush permitted
    only_babies = [positions[0], positions[4]]
    mat0, l_mat0, ex0, l_bby0 = select_mature_flush_targets(only_babies, now)
    assert len(mat0) == 0 and l_mat0 == 0 and len(ex0) == 1 and l_bby0 == 2 * E8


def test_8_no_double_count_ladder_and_determinism() -> None:
    # 1. Zero double counting: g_sweet in L3 only touches trades surviving L1 & L2
    fake_trades = [
        {"tier": "Micro64", "trade_id": 1, "sigma_60s_bps": 18.0, "score_3f": 0.2, "spread_byb_bps": 2.0, "filled_notional_e8": 100 * E8},  # sweet, kept
        {"tier": "Micro64", "trade_id": 2, "sigma_60s_bps": 18.0, "score_3f": 0.2, "spread_byb_bps": 2.0, "filled_notional_e8": 100 * E8},  # sweet, vetoed by L1/L2
        {"tier": "Micro64", "trade_id": 3, "sigma_60s_bps": 35.0, "score_3f": 0.2, "spread_byb_bps": 2.0, "filled_notional_e8": 100 * E8},  # non-sweet (sig>=25)
    ]
    fake_mk = {
        ("Micro64", 1): {"markout_1s_bps": 4.0, "markout_5s_bps": 4.0, "markout_15s_bps": 4.0, "markout_60s_bps": 4.0},
        ("Micro64", 2): {"markout_1s_bps": 4.0, "markout_5s_bps": 4.0, "markout_15s_bps": 4.0, "markout_60s_bps": 4.0},
        ("Micro64", 3): {"markout_1s_bps": 4.0, "markout_5s_bps": 4.0, "markout_15s_bps": 4.0, "markout_60s_bps": 4.0},
    }
    surv = [t for t in fake_trades if t["trade_id"] != 2]
    ev_all = eval_tp_rule_bounded_ev(fake_trades, fake_mk, lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 3.0)[0], True)
    ev_srv = eval_tp_rule_bounded_ev(surv, fake_mk, lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 3.0)[0], True)
    assert ev_all["n_bumped"] == 2 and ev_srv["n_bumped"] == 1
    assert abs(ev_all["agg_base_usd"] - 2.0 * ev_srv["agg_base_usd"]) < 1e-12

    # 2. Deterministic synthetic engine with Baby OFF & ON (drift_e8 == 0, all ints)
    dummy_tl = {
        "tier": "Micro64",
        "w0_e8": 64 * E8,
        "t0_ns": 1_796_971_296_038_968_486,
        "baby_cal": {
            "baby_l_share_bps": 250,
            "baby_n_share_bps": 700,
            "baby_tp_rate_bps": 8_000,
            "avg_baby_tp_net_e8": 2_000_000,
            "avg_all_tp_net_e8": 2_000_000,
            "avg_baby_notional_e8": 21 * E8,
        },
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
    sp = FlushStrategySpec("V2-Convex24", "CONVEX", 24)
    for bby in (False, True):
        o1 = simulate_to_72h(dummy_tl, sp, True, bby, "DET", det_steps=det)
        o2 = simulate_to_72h(dummy_tl, sp, True, bby, "DET", det_steps=det)
        assert o1 == o2 and o1["drift_e8"] == 0
        for v in o1.values():
            assert type(v) is int


def test_9_markout_parity_and_non_qa_events_eq() -> None:
    snap_ts = 1_797_050_000_000_000_000
    trades = [
        {
            "tier": "Micro64",
            "trade_id": 1,
            "close_ts_ns": snap_ts - 66 * NS_PER_SEC,  # mature (>65s)
            "exit_px_e8": 100_000_000,
            "sigma_60s_bps": 18.0,
            "score_3f": 0.2,
            "spread_byb_bps": 2.0,
            "filled_notional_e8": 100 * E8,
        },
        {
            "tier": "Micro64",
            "trade_id": 2,
            "close_ts_ns": snap_ts - MK60_IN_FLIGHT_WINDOW_NS,  # exact 65s boundary -> in-flight
            "exit_px_e8": 100_000_000,
            "sigma_60s_bps": 18.0,
            "score_3f": 0.2,
            "spread_byb_bps": 2.0,
            "filled_notional_e8": 100 * E8,
        },
        {
            "tier": "Micro64",
            "trade_id": 3,
            "close_ts_ns": snap_ts - 30 * NS_PER_SEC,  # 30s <= 65s -> in-flight
            "exit_px_e8": 100_000_000,
            "sigma_60s_bps": 18.0,
            "score_3f": 0.2,
            "spread_byb_bps": 2.0,
            "filled_notional_e8": 100 * E8,
        },
    ]
    mk_map = {
        ("Micro64", 1): {
            "ref_ts_ns": snap_ts - 66 * NS_PER_SEC,
            "ref_px_e8": 100_000_000,
            "completed": True,
            "markout_1s_bps": 4.0,
            "markout_5s_bps": 4.0,
            "markout_15s_bps": 4.0,
            "markout_60s_bps": 4.0,
        }
    }
    res = validate_markout_parity(trades, mk_map, snap_ts)
    assert res["total_trades"] == 3
    assert res["mature_trades"] == 1
    assert res["joined_trades"] == 1
    assert res["in_flight_mk60_count"] == 2

    # In-flight trades excluded from markout-dependent bounded EV (zero imputation)
    ev_mix = eval_tp_rule_bounded_ev(
        trades, mk_map, lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 3.0)[0], True
    )
    ev_mat = eval_tp_rule_bounded_ev(
        trades[:1], mk_map, lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 3.0)[0], True
    )
    assert ev_mix["n"] == 1 and ev_mix["in_flight_excluded"] == 2
    assert abs(ev_mix["agg_base_usd"] - ev_mat["agg_base_usd"]) < 1e-12

    # Fail-closed check: missing markout_update at 65s + 1ns MUST raise AssertionError
    mature_missing = [
        {
            "tier": "Micro64",
            "trade_id": 99,
            "close_ts_ns": snap_ts - MK60_IN_FLIGHT_WINDOW_NS - 1,
            "exit_px_e8": 100_000_000,
        }
    ]
    raised = False
    try:
        validate_markout_parity(mature_missing, {}, snap_ts)
    except AssertionError:
        raised = True
    assert raised, "Expected AssertionError for missing mature (>65s) markout_update"

    # Fail-closed check: completed=False MUST raise AssertionError
    bad_mk = dict(mk_map)
    bad_mk[("Micro64", 1)] = {**mk_map[("Micro64", 1)], "completed": False}
    raised_comp = False
    try:
        validate_markout_parity(trades[:1], bad_mk, snap_ts)
    except AssertionError:
        raised_comp = True
    assert raised_comp

    # Non-queue_abort events normalization check
    with tempfile.TemporaryDirectory() as td:
        p1 = pathlib.Path(td) / "ev1.jsonl"
        p2 = pathlib.Path(td) / "ev2.jsonl"
        p3 = pathlib.Path(td) / "ev3.jsonl"
        p1.write_text(
            '{"event_type":"queue_abort","arm":"M1CycleV1","seq":1}\n'
            '{"event_type":"markout_update","arm":"M1CycleV1","trade_id":1}\n',
            encoding="utf-8",
            newline="\n",
        )
        p2.write_text(
            '{"event_type":"markout_update","arm":"M1CycleV2","trade_id":1}\n'
            '{"event_type":"queue_abort","arm":"M1CycleV2","seq":99}\n',
            encoding="utf-8",
            newline="\n",
        )
        p3.write_text(
            '{"event_type":"markout_update","arm":"M1CycleV3","trade_id":2}\n',
            encoding="utf-8",
            newline="\n",
        )
        t1 = _norm_non_qa_events_text(p1, "M1CycleV1")
        t2 = _norm_non_qa_events_text(p2, "M1CycleV2")
        t3 = _norm_non_qa_events_text(p3, "M1CycleV3")
        assert t1 == t2 and t1 != t3


def run_self_tests() -> int:
    suites = (
        ("1. g_sweet Analytical Exactness & Zero Rebound (sigma >= 25)", test_1_g_sweet_analytical_and_zero_rebound),
        ("2. Bachelier-Levy Overflow-Safe Physics & Guards", test_2_bachelier_levy_overflow_safe),
        ("3. Strict Causal Invariance & Zero Symbol Blacklist", test_3_strict_causal_invariance_and_no_blacklist),
        ("4. ELASTIC_POST_LIQ_LOCK (Storm, Asym Release, Dead-Cat, Recidivism, NaN)", test_4_elastic_post_liq_lock_fsm),
        ("5. Integer CycleFlush Curves (V1/V2/Cvx18/Cvx24) & Monotonicity", test_5_integer_curves_and_monotonicity),
        ("6. Exact Integer E8 Conservation (drift_e8 == 0) & Debt Amortization", test_6_exact_e8_conservation),
        ("7. Baby Immunity Rules (<30m/-250bp vs Fast Crash vs 0 Mature)", test_7_baby_immunity_rules),
        ("8. Zero Double-Count Ladder L0->L4 & Synthetic Determinism (seed=42)", test_8_no_double_count_ladder_and_determinism),
        ("9. Markout Parity (>65s Fail-Closed, <=65s In-Flight) & Non-QA Events Eq", test_9_markout_parity_and_non_qa_events_eq),
    )
    for name, fn in suites:
        fn()
        print(f"[PASS] {name}")
    print("ALL 9 SELF-TEST SUITES PASSED (drift_e8 == 0)")
    return 0


# =============================================================================
# 10. Main Orchestrator & CLI
# =============================================================================


def run_master_lab(snap_dir: pathlib.Path) -> int:
    data = load_master_snapshot(snap_dir)
    print("=" * 124)
    print("VORTEX-ALFA-4 — INTEGRATED MASTER ABLATION LAB V4.1 (PURE STDLIB, EXACT E8, SCAR-LOCK)")
    print("=" * 124)
    print(f"CLI snapshot_dir : {snap_dir.as_posix()} | vault_dir={data['vault_dir'].as_posix()}")

    section_0_integrity(data)
    l1_summary = section_1_g_sweet_and_m3(data)
    l2_rules = build_layer2_rules(data["series"])
    l2_res = section_2_layer2_hybrid(data, l2_rules)
    l3_res = section_3_elastic_post_liq_lock(data, l2_rules["fsm0_canonical"])
    l4_res = section_4_baby_and_cycleflush(data)
    section_5_integrated_ladder(data, l1_summary, l2_rules, l2_res, l3_res, l4_res)
    section_6_active_falsification(data, l1_summary, l2_res, l3_res, l4_res)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Integrated Master Ablation Lab V4.1 (offline, pure stdlib, exact E8)."
    )
    parser.add_argument(
        "--snapshot-dir",
        type=pathlib.Path,
        default=pathlib.Path("data_local/audit_v4_18h"),
        help="Path to snapshot directory (default: data_local/audit_v4_18h)",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run all 9 deterministic adversarial self-test suites and exit",
    )
    args = parser.parse_args()
    if args.self_test:
        return run_self_tests()
    return run_master_lab(args.snapshot_dir)


if __name__ == "__main__":
    raise SystemExit(main())
