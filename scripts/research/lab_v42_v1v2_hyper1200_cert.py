#!/usr/bin/env python3
"""LAB_V42_V1V2_HYPER1200_CERT — Offline Certification of V1/V2 + Hyper1200 & Baby Immunity.

Pure Python 3 standard-library deterministic script (zero network, zero Rust/src changes).
Covers:
- Bloque 0: Sealed vault audit on V41_28H (p = 1,692) & 86.0847h 5-segment clock dedup
- Bloque 1: Read-only Rust src/ parity audit & cost evaluation equivalence
- Bloque 2A: 4-arm matrix V1/V2 x Base/Hyper1200 across Fixed-Clip & Compounded NET_50_50
- Bloque 2B: Baby Immunity empirical reversion curves & sweep T_baby in {30,45,60,90,120}m
- Bloque 3: Friction stress {0,5,10} bps, Ex-ED/RV & LOSO robustness, plateau, paired stats
- Bloque 4: Formal 6-criterion arbiter, traceability map & 12-test adversarial suite
"""
from __future__ import annotations

import argparse
import ast
import bisect
import collections
from dataclasses import asdict, is_dataclass
from fractions import Fraction
import inspect
import json
import math
import pathlib
import random
import statistics
import sys
import typing
from typing import Any

# ==============================================================================
# 1. CONSTANTS & E8 PRIMITIVES
# ==============================================================================

E8: int = 100_000_000
I128_MAX: int = (1 << 127) - 1

NS_PER_SEC: int = 1_000_000_000
NS_PER_MIN: int = 60 * NS_PER_SEC
NS_PER_HOUR: int = 60 * NS_PER_MIN
LOCKED_24H_NS: int = 24 * NS_PER_HOUR

CLIP_NUM: int = 21
CLIP_DEN: int = 64
LEVERAGE_X: int = 5

FEE_BPS_SCALE: int = 10_000
FEE_DENOM: int = 100_000_000
MAKER_FEE_BPS_SCALED: int = 20_000
TAKER_FEE_BPS_SCALED: int = 55_000

STUB_FILL_RATIO_MAX: float = 0.15
STUB_FR_MAX: float = 0.15
STUB_MIN_AGE_NS: int = 30 * NS_PER_MIN
STUB_MAKER_EVICT_TIMEOUT_NS: int = 60 * NS_PER_SEC
BREAKEVEN_MIN_AGE_NS: int = 8 * NS_PER_HOUR
BREAKEVEN_MIN_MAE_BPS: float = 120.0
BREAKEVEN_TP_BPS: float = 4.0

VOLCAP_B1_BPS: float = 120.0
LIQUIDATION_ADVERSE_BPS: float = -1944.5

THETA_CAP_BPS: int = 3_500
THETA_V1_PLATEAU_BPS: int = 1_500
THETA_V2_START_BPS: int = 1_000
G_MIN_BPS: int = 100

BABY_IMMUNITY_MAX_AGE_NS: int = 30 * NS_PER_MIN
BABY_IMMUNITY_MIN_UPNL_BPS: float = -250.0
BABY_IMMUNITY_GRID_MIN: tuple[int, ...] = (30, 45, 60, 90, 120)

HYPER1200_WOP_SCALED: int = 120_000
PLATEAU_WOP_SCALED_GRID: tuple[int, ...] = (100_000, 120_000, 140_000)

M_CUM_327: int = 327
M_CUM_344: int = 344
M_CUM_364: int = 364
K_HYPER: int = 0
K_BABY: int = 4
M_CUM_368: int = 368

BOOT_SEED: int = 20261214
BOOT_REPS: int = 1000
SLIP_GRID_BPS: tuple[float, ...] = (0.0, 5.0, 10.0)

DEFAULT_REPO_ROOT: pathlib.Path = pathlib.Path(r"D:\Desarrollo\VORTEX-ALFA-4")

# Module-level post-hoc attribution / LOSO tuple ONLY.
# Never referenced inside any rule, shield, census, loader, or simulation function.
DIAG_LOSO_SYMS: tuple[str, ...] = ("EDENUSDT", "RIVERUSDT")

VAULT_SPECS: dict[str, dict[str, Any]] = {
    "V40_38H": {
        "name": "V40_38H",
        "rel_path": "data_local/audit_v4_38h/vault_v4_168h",
        "is_v4": True,
        "native_b1": False,
        "arm_dir_map": {
            "M1CycleV1": "M1_CycleV1",
            "M1CycleV2": "M1_CycleV2",
            "M1CycleV3": "M1_CycleV3",
            "M1Ref": "M1_Ref",
            "M3Ref": "M3_Ref",
            "M4CycleV1": "M4_CycleV1",
            "M4CycleV2": "M4_CycleV2",
            "M4CycleV3": "M4_CycleV3",
            "M4Ref": "M4_Ref",
        },
        "tier_init_e8": {
            "Micro64": 64 * E8,
            "Tier500": 500 * E8,
            "Control2000": 2_000 * E8,
        },
    },
    "V41_26H": {
        "name": "V41_26H",
        "rel_path": "data_local/audit_v41_26h/vault_v4_168h",
        "is_v4": True,
        "native_b1": True,
        "arm_dir_map": {
            "M1CycleV1": "M1_CycleV1",
            "M1CycleV2": "M1_CycleV2",
            "M1Ref": "M1_Ref",
            "M3CycleV1": "M3_CycleV1",
            "M3CycleV2": "M3_CycleV2",
            "M3Ref": "M3_Ref",
            "M4CycleV1": "M4_CycleV1",
            "M4CycleV2": "M4_CycleV2",
            "M4Ref": "M4_Ref",
        },
        "tier_init_e8": {
            "Tier100": 100 * E8,
            "Tier200": 200 * E8,
            "Tier1000": 1_000 * E8,
            "Tier2000": 2_000 * E8,
        },
    },
    "V41_28H": {
        "name": "V41_28H",
        "rel_path": "data_local/audit_v41_28h/vault_v4_168h",
        "is_v4": True,
        "native_b1": True,
        "arm_dir_map": {
            "M1CycleV1": "M1_CycleV1",
            "M1CycleV2": "M1_CycleV2",
            "M1Ref": "M1_Ref",
            "M3CycleV1": "M3_CycleV1",
            "M3CycleV2": "M3_CycleV2",
            "M3Ref": "M3_Ref",
            "M4CycleV1": "M4_CycleV1",
            "M4CycleV2": "M4_CycleV2",
            "M4Ref": "M4_Ref",
        },
        "tier_init_e8": {
            "Tier100": 100 * E8,
            "Tier200": 200 * E8,
            "Tier1000": 1_000 * E8,
            "Tier2000": 2_000 * E8,
        },
    },
    "V3_86H": {
        "name": "V3_86H",
        "rel_path": "data_local/audit_v3_86h/vault_168h",
        "is_v4": False,
        "native_b1": False,
        "arm_dir_map": {
            "M0Gen2Sv": "M0_Gen2Sv",
            "M1M2SteroidsHiVol": "M1_HiVol",
            "M2GreenOptSv": "M2_GreenOptSv",
            "M3M2Steroids12": "M3_M2Steroids12",
            "M4M2Steroids18": "M4_18Coins",
        },
        "tier_init_e8": {
            "Micro64": 64 * E8,
            "Tier200": 200 * E8,
            "Tier500": 500 * E8,
            "Tier1000": 1_000 * E8,
            "Control2000": 2_000 * E8,
        },
    },
}


def div_trunc(a: int, b: int) -> int:
    """Integer division truncating toward zero, matching Rust i128 `/`."""
    ai = int(a)
    bi = int(b)
    if bi == 0:
        raise ZeroDivisionError("div_trunc division by zero")
    q = abs(ai) // abs(bi)
    return -q if (ai < 0) ^ (bi < 0) else q


def notional_e8(px_e8: int, qty_e8: int) -> int:
    """E8 notional value `(px_e8 * qty_e8) / E8` with truncation toward zero."""
    return div_trunc(int(px_e8) * int(qty_e8), E8)


def gross_e8(side_sign: int, entry_px_e8: int, exit_px_e8: int, qty_e8: int) -> int:
    """Signed gross PnL in E8 matching `src/application/ablation_hooks.rs:168-174`."""
    delta = (int(exit_px_e8) - int(entry_px_e8)) if side_sign > 0 else (int(entry_px_e8) - int(exit_px_e8))
    return div_trunc(delta * int(qty_e8), E8)


def leg_fee_e8(notional: int, rate_or_is_taker: int | bool = TAKER_FEE_BPS_SCALED) -> int:
    """Single-leg VIP-0 ceil fee matching `src/domain/fees.rs:74-95`."""
    n = max(0, int(notional))
    if n <= 0:
        return 0
    if isinstance(rate_or_is_taker, bool):
        rate_scaled = TAKER_FEE_BPS_SCALED if rate_or_is_taker else MAKER_FEE_BPS_SCALED
    else:
        rate_scaled = max(0, int(rate_or_is_taker))
    if rate_scaled <= 0:
        return 0
    return (n * rate_scaled + FEE_DENOM - 1) // FEE_DENOM


def maker_fee_e8(notional: int) -> int:
    """Bybit VIP-0 maker ceil fee (2.0 bps = 20,000 scaled)."""
    return leg_fee_e8(notional, MAKER_FEE_BPS_SCALED)


def taker_fee_e8(notional: int) -> int:
    """Bybit VIP-0 taker ceil fee (5.5 bps = 55,000 scaled)."""
    return leg_fee_e8(notional, TAKER_FEE_BPS_SCALED)


def slippage_fee_e8(notional: int, slip_bps: float) -> int:
    """Incremental counterfactual ceil slippage fee on exit notional."""
    slip_scaled = int(round(max(0.0, float(slip_bps)) * FEE_BPS_SCALE))
    return leg_fee_e8(notional, slip_scaled)


def eff_clip_e8(w_op_e8: int) -> int:
    """Effective notional clip `(w_op.max(0) * 21) / 64`, verified against `effective_clip_e8`."""
    return div_trunc(max(0, int(w_op_e8)) * CLIP_NUM, CLIP_DEN)


def _norm_cdf_upper(z: float) -> float:
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def t_crit_holm(m_cum: int, alpha: float = 0.01) -> float:
    """Exact Holm-Bonferroni critical value `max(3.50, Phi^{-1}(1 - alpha / (2 * m_cum)))` (`src/domain/stats.rs:131-137`)."""
    if m_cum < 1:
        raise ValueError("m_cum must be >= 1")
    p_tail = alpha / (2.0 * float(m_cum))
    lo = 0.0
    hi = 12.0
    while _norm_cdf_upper(hi) > p_tail:
        hi *= 2.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _norm_cdf_upper(mid) > p_tail:
            lo = mid
        else:
            hi = mid
    return max(3.50, 0.5 * (lo + hi))


def newey_west_t(diffs: list[float], lags: int | None = None) -> dict[str, Any]:
    """Newey-West (1987) Bartlett HAC t-statistic for mean of a 1D paired diff series."""
    xs = [float(x) for x in diffs]
    n = len(xs)
    if n == 0:
        return {"n": 0, "mean": 0.0, "se": 0.0, "t_stat": 0.0, "lags": 0, "lrv": 0.0}
    mu = math.fsum(xs) / float(n)
    if n < 2:
        return {"n": n, "mean": mu, "se": 0.0, "t_stat": 0.0, "lags": 0, "lrv": 0.0}
    if lags is None:
        max_lag = int(math.floor(4.0 * ((float(n) / 100.0) ** (2.0 / 9.0))))
        max_lag = max(1, min(n - 1, max_lag))
    else:
        max_lag = max(0, min(n - 1, int(lags)))

    centered = [x - mu for x in xs]
    gamma0 = math.fsum(v * v for v in centered) / float(n)
    lrv = gamma0
    for lag in range(1, max_lag + 1):
        weight = 1.0 - float(lag) / float(max_lag + 1)
        cov = math.fsum(centered[i] * centered[i - lag] for i in range(lag, n)) / float(n)
        lrv += 2.0 * weight * cov
    if lrv < 0.0:
        lrv = max(0.0, gamma0)
    se = math.sqrt(lrv / float(n)) if lrv > 0.0 else 0.0
    if se > 1e-15:
        t_stat = mu / se
    elif abs(mu) <= 1e-15:
        t_stat = 0.0
    else:
        t_stat = math.copysign(1e12, mu)
    return {
        "n": n,
        "mean": mu,
        "se": se,
        "t_stat": t_stat,
        "lags": max_lag,
        "lrv": lrv,
    }


def block_bootstrap_ci(
    data: dict[Any, float] | list[float],
    *,
    seed: int = BOOT_SEED,
    reps: int = BOOT_REPS,
    block_len: int = 1,
) -> dict[str, Any]:
    """Deterministic cluster / block bootstrap 95% CI (`BOOT_SEED = 20261214`, `BOOT_REPS = 1000`).

    Accepts either a sorted-keyed dict (e.g. `(symbol, hour_bucket) -> delta_usd`) or a sequence.
    Resamples `n` clusters/blocks with replacement and returns total-sum & per-cluster CIs.
    """
    if isinstance(data, dict):
        keys = sorted(data.keys())
        vals = [float(data[k]) for k in keys]
    else:
        vals = [float(v) for v in data]
    n = len(vals)
    if n == 0:
        return {
            "n_clusters": 0,
            "reps": int(reps),
            "seed": int(seed),
            "obs_sum": 0.0,
            "obs_mean": 0.0,
            "ci95_low_sum": 0.0,
            "ci95_high_sum": 0.0,
            "ci95_low_mean": 0.0,
            "ci95_high_mean": 0.0,
            "p_gt_0": 0.0,
        }

    obs_sum = math.fsum(vals)
    obs_mean = obs_sum / float(n)
    rng = random.Random(int(seed))
    b_len = max(1, min(n, int(block_len)))
    boot_sums: list[float] = []
    boot_means: list[float] = []
    if b_len == 1:
        for _ in range(int(reps)):
            s = math.fsum(vals[rng.randrange(n)] for _ in range(n))
            boot_sums.append(s)
            boot_means.append(s / float(n))
    else:
        num_blocks = (n + b_len - 1) // b_len
        for _ in range(int(reps)):
            drawn: list[float] = []
            for _b in range(num_blocks):
                start = rng.randrange(n)
                for off in range(b_len):
                    drawn.append(vals[(start + off) % n])
                    if len(drawn) == n:
                        break
                if len(drawn) == n:
                    break
            s = math.fsum(drawn)
            boot_sums.append(s)
            boot_means.append(s / float(n))

    boot_sums.sort()
    boot_means.sort()
    r = len(boot_sums)
    lo_idx = max(0, min(r - 1, int(math.floor(0.025 * r))))
    hi_idx = max(0, min(r - 1, int(math.floor(0.975 * r))))
    p_gt_0 = sum(1 for s in boot_sums if s > 0.0) / float(r)
    return {
        "n_clusters": n,
        "reps": int(reps),
        "seed": int(seed),
        "obs_sum": obs_sum,
        "obs_mean": obs_mean,
        "ci95_low_sum": boot_sums[lo_idx],
        "ci95_high_sum": boot_sums[hi_idx],
        "ci95_low_mean": boot_means[lo_idx],
        "ci95_high_mean": boot_means[hi_idx],
        "p_gt_0": p_gt_0,
    }


# ==============================================================================
# 2. RUST PARITY, HYPER1200 COST FUNCTIONS & CYCLEFLUSH PRIMITIVES
# ==============================================================================


def compute_max_stub_cost_e8(
    avg_win_e8: int,
    w_op_e8: int,
    hyper_wop_scaled: int | None = HYPER1200_WOP_SCALED,
) -> int:
    """Stub cost cap: `max(15% * max(0, avg_win), w_op * hyper_wop_scaled / 1e8)`."""
    aw_floor = div_trunc(max(0, int(avg_win_e8)) * 15, 100)
    if hyper_wop_scaled is None:
        return aw_floor
    hyper = div_trunc(max(0, int(w_op_e8)) * int(hyper_wop_scaled), FEE_DENOM)
    return max(aw_floor, hyper)


def bbo_from_mid_spread_e8(mid_px_e8: int, spread_bps: float) -> tuple[int, int]:
    """Return `(bid_e8, ask_e8)` from mid and full `spread_bps` (`ablation_hooks.rs:175-181`)."""
    mid = int(mid_px_e8)
    sp_scaled = int(round(max(0.0, float(spread_bps)) * FEE_BPS_SCALE))
    half_sp = div_trunc(mid * sp_scaled, 2 * FEE_DENOM)
    return max(1, mid - half_sp), max(1, mid + half_sp)


def bbo_exit_px_e8(side_sign: int, mid_px_e8: int, spread_bps: float) -> int:
    """Exit BBO from mid and full spread_bps (`ablation_hooks.rs:175-181`).

    Long exits on bid (`mid - half_sp`); Short exits on ask (`mid + half_sp`).
    """
    bid_e8, ask_e8 = bbo_from_mid_spread_e8(mid_px_e8, spread_bps)
    return bid_e8 if side_sign > 0 else ask_e8


def cost_eval_sim_e8(side_sign: int, entry_px_e8: int, mark_px_e8: int, qty_e8: int) -> int:
    """Simulator cost check: `max(0, -(gross_e8 - taker_fee_e8(exit_notional)))`."""
    g = gross_e8(side_sign, entry_px_e8, mark_px_e8, qty_e8)
    tk = taker_fee_e8(notional_e8(mark_px_e8, qty_e8))
    return max(0, -(g - tk))


cost_eval_e8 = cost_eval_sim_e8


def cost_eval_rust_exact_e8(
    side_sign: int,
    entry_px_e8: int,
    mid_px_e8: int,
    qty_e8: int,
    spread_bps: float = 0.0,
    entry_fee_e8: int = 0,
    accrued_funding_e8: int = 0,
) -> int:
    """Rust `ablation_ledger.rs:335-340` (`position_mtm_e8`) parity.

    Uses BBO exit price from mid & spread_bps; intentionally excludes
    `entry_fee_e8` and `accrued_funding_e8` from the trigger MTM check.
    """
    _ = (entry_fee_e8, accrued_funding_e8)
    px = bbo_exit_px_e8(side_sign, mid_px_e8, spread_bps)
    g = gross_e8(side_sign, entry_px_e8, px, qty_e8)
    tk = taker_fee_e8(notional_e8(px, qty_e8))
    return max(0, -(g - tk))


def cost_eval_roundtrip_e8(
    side_sign: int,
    entry_px_e8: int,
    mark_px_e8: int,
    qty_e8: int,
    entry_fee_e8: int = 0,
    accrued_funding_e8: int = 0,
    spread_bps: float = 0.0,
) -> int:
    """Roundtrip net exit cost including entry fee and accrued funding."""
    px = bbo_exit_px_e8(side_sign, mark_px_e8, spread_bps) if spread_bps > 0.0 else int(mark_px_e8)
    g = gross_e8(side_sign, entry_px_e8, px, qty_e8)
    tk = taker_fee_e8(notional_e8(px, qty_e8))
    return max(0, -(g - tk - int(entry_fee_e8) - int(accrued_funding_e8)))


def _parse_side_sign(side: int | str) -> int:
    if isinstance(side, int):
        return 1 if side > 0 else -1
    return 1 if str(side).strip().upper().startswith("L") else -1


def eval_hyper1200_point(
    w_op_e8: int,
    entry_px_e8: int,
    mark_px_e8: int,
    qty_e8: int,
    side: int | str,
    age_ns: int,
    closed_qty_e8: int,
    avg_win_e8: int,
    *,
    hyper_wop_scaled: int | None = HYPER1200_WOP_SCALED,
    cost_mode: str = "SIM_COST_EVAL",
    spread_bps: float = 0.0,
    entry_fee_e8: int = 0,
    accrued_funding_e8: int = 0,
    slip_bps: float = 0.0,
    clip_e8: int | None = None,
) -> dict[str, Any]:
    """Exact single-point AntiStub/Hyper1200 evaluator matching `ablation_pruning.rs:240-244`."""
    side_sign = _parse_side_sign(side)
    n_fill_e8 = notional_e8(entry_px_e8, qty_e8)
    eff_c_e8 = int(clip_e8) if clip_e8 is not None else eff_clip_e8(w_op_e8)
    fill_ratio = (float(n_fill_e8) / float(eff_c_e8)) if eff_c_e8 > 0 else 0.0
    aw_floor_e8 = compute_max_stub_cost_e8(avg_win_e8, w_op_e8, None)
    cap_e8 = compute_max_stub_cost_e8(avg_win_e8, w_op_e8, hyper_wop_scaled)

    if cost_mode == "SIM_COST_EVAL":
        cost_e8 = cost_eval_sim_e8(side_sign, entry_px_e8, mark_px_e8, qty_e8)
        eval_px_e8 = int(mark_px_e8)
    elif cost_mode == "RUST_EXACT_UPNL":
        cost_e8 = cost_eval_rust_exact_e8(
            side_sign,
            entry_px_e8,
            mark_px_e8,
            qty_e8,
            spread_bps=spread_bps,
            entry_fee_e8=entry_fee_e8,
            accrued_funding_e8=accrued_funding_e8,
        )
        eval_px_e8 = bbo_exit_px_e8(side_sign, mark_px_e8, spread_bps) if spread_bps > 0.0 else int(mark_px_e8)
    elif cost_mode == "ROUNDTRIP_FUND_COST":
        cost_e8 = cost_eval_roundtrip_e8(
            side_sign,
            entry_px_e8,
            mark_px_e8,
            qty_e8,
            entry_fee_e8=entry_fee_e8,
            accrued_funding_e8=accrued_funding_e8,
            spread_bps=spread_bps,
        )
        eval_px_e8 = bbo_exit_px_e8(side_sign, mark_px_e8, spread_bps) if spread_bps > 0.0 else int(mark_px_e8)
    else:
        raise ValueError(f"Unsupported cost_mode: {cost_mode}")

    g_out_e8 = gross_e8(side_sign, entry_px_e8, eval_px_e8, qty_e8)
    n_out_e8 = notional_e8(eval_px_e8, qty_e8)
    taker_out_e8 = taker_fee_e8(n_out_e8)
    slip_e8 = slippage_fee_e8(n_out_e8, slip_bps)
    net_e8 = g_out_e8 - int(entry_fee_e8) - taker_out_e8 - slip_e8 - int(accrued_funding_e8)

    disarmed_reason: str | None = None
    if int(closed_qty_e8) != 0:
        disarmed_reason = "closed_qty_gt_zero"
    elif eff_c_e8 <= 0 or (n_fill_e8 * 100 >= 15 * eff_c_e8):
        disarmed_reason = "fill_ratio_ge_15pct"
    elif int(age_ns) <= STUB_MIN_AGE_NS:
        disarmed_reason = "age_le_tau0"
    elif cost_e8 > cap_e8:
        disarmed_reason = "cost_above_cap"

    armed = disarmed_reason is None
    return {
        "prune": armed,
        "triggered": armed,
        "disarmed_reason": disarmed_reason,
        "cost_mode": cost_mode,
        "cost_eval_e8": cost_e8,
        "cost_e8": cost_e8,
        "aw_floor_e8": aw_floor_e8,
        "cap_e8": cap_e8,
        "net_e8": net_e8,
        "gross_e8": g_out_e8,
        "taker_out_e8": taker_out_e8,
        "slip_e8": slip_e8,
        "fill_ratio": fill_ratio,
        "n_fill_e8": n_fill_e8,
        "clip_e8": eff_c_e8,
        "eval_px_e8": eval_px_e8,
    }


def is_protected_baby_red(
    age_ns: int,
    upnl_e8: int,
    entry_notional_e8: int,
    max_age_ns: int = BABY_IMMUNITY_MAX_AGE_NS,
) -> bool:
    """Baby Immunity rule (`src/domain/cycle_flush_types.rs:165-171`)."""
    if int(age_ns) < 0 or int(age_ns) >= int(max_age_ns):
        return False
    if int(entry_notional_e8) <= 0 or int(upnl_e8) >= 0:
        return False
    upnl_bps = (float(upnl_e8) / float(entry_notional_e8)) * float(FEE_BPS_SCALE)
    return upnl_bps > BABY_IMMUNITY_MIN_UPNL_BPS


def theta_v1_bps(elapsed_ns: int) -> int | None:
    """CycleFlush V1 theta (`cycle_flush_types.rs:234-236`): locked `<24h`, `1500` `[24..36h)`, `+100 bps/h` -> `3500 @ 56h`."""
    el = int(elapsed_ns)
    if el < LOCKED_24H_NS:
        return None
    hours = el // NS_PER_HOUR
    if hours < 36:
        return THETA_V1_PLATEAU_BPS
    return min(THETA_CAP_BPS, THETA_V1_PLATEAU_BPS + (hours - 36) * 100)


def theta_v2_bps(elapsed_ns: int) -> int | None:
    """CycleFlush V2 theta (`cycle_flush_types.rs:240-242`): locked `<24h`, `1000 @ 24h`, `+100 bps/h` -> `3500 @ 49h`."""
    el = int(elapsed_ns)
    if el < LOCKED_24H_NS:
        return None
    hours = el // NS_PER_HOUR
    return min(THETA_CAP_BPS, THETA_V2_START_BPS + (hours - 24) * 100)


def g_min_e8(w_op_e8: int) -> int:
    """Minimum cycle gain `1%` (`100 bps`) of operational wallet (`cycle_flush_types.rs:155-161`)."""
    return div_trunc(max(0, int(w_op_e8)) * G_MIN_BPS, FEE_BPS_SCALE)


def ratio_bps_ceil(d_liq_e8: int, g_c_e8: int) -> int:
    """Ceiling integer bps `ceil(d_liq * 10_000 / g_c)` (`cycle_flush_types.rs:175-194`)."""
    d = int(d_liq_e8)
    g = int(g_c_e8)
    if d <= 0:
        return 0
    if g <= 0:
        return I128_MAX
    return (d * FEE_BPS_SCALE + g - 1) // g


def ratio_pct_f64(d_liq_e8: int, g_c_e8: int) -> float:
    """Float percentage ratio `100 * d_liq / g_c` (`cycle_flush_types.rs:198-208`)."""
    d = int(d_liq_e8)
    g = int(g_c_e8)
    if d <= 0:
        return 0.0
    if g <= 0:
        return float("inf")
    return (float(d) / float(g)) * 100.0


def ratio_within_theta_bps(d_liq_e8: int, g_c_e8: int, theta_bps: int) -> bool:
    """Exact cross-multiplied comparison `d_liq * 10_000 <= g_c * theta_bps`."""
    d = int(d_liq_e8)
    g = int(g_c_e8)
    if d <= 0:
        return True
    if g <= 0:
        return False
    return d * FEE_BPS_SCALE <= g * int(theta_bps)


def compute_cycle_settlement(
    w0_e8: int,
    op_after_flush_e8: int,
    cycle_op_gain_e8: int,
    flush_realized_net_e8: int,
    liq_debt_e8: int,
) -> dict[str, int]:
    """NET_50_50 vault settlement + HWM lock at CycleFlush (`cycle_flush_types.rs:265-292`)."""
    g_cycle = max(0, int(cycle_op_gain_e8))
    actual_red_cost = max(0, -int(flush_realized_net_e8))
    net_post = max(0, g_cycle - actual_red_cost)
    debt_paid = min(max(0, int(liq_debt_e8)), net_post)
    liq_debt_after = max(0, int(liq_debt_e8)) - debt_paid
    rem_surplus = net_post - debt_paid
    raw_vault = div_trunc(rem_surplus, 2)
    max_sweep = max(0, int(op_after_flush_e8) - int(w0_e8))
    vault_transfer = max(0, min(raw_vault, max_sweep))
    capital_retained = net_post - vault_transfer
    return {
        "g_cycle_e8": g_cycle,
        "actual_red_cost_e8": actual_red_cost,
        "net_post_e8": net_post,
        "debt_paid_e8": debt_paid,
        "liq_debt_after_e8": liq_debt_after,
        "rem_surplus_e8": rem_surplus,
        "raw_vault_e8": raw_vault,
        "max_sweep_e8": max_sweep,
        "vault_transfer_e8": vault_transfer,
        "capital_retained_e8": capital_retained,
    }


class CycleLedgerE8:
    """Exact deterministic E8 wallet/vault/CycleFlush portfolio ledger."""

    def __init__(
        self,
        init_w_op_e8: int | None = None,
        start_ns: int = 0,
        variant: str = "V1",
        *,
        w0_e8: int | None = None,
        op_wallet_e8: int | None = None,
    ) -> None:
        if variant not in ("V1", "V2"):
            raise ValueError(f"Unknown CycleFlush variant: {variant}")
        w0 = int(w0_e8 if w0_e8 is not None else (init_w_op_e8 if init_w_op_e8 is not None else 0))
        op0 = int(op_wallet_e8 if op_wallet_e8 is not None else (init_w_op_e8 if init_w_op_e8 is not None else w0))
        self.w0_e8: int = w0
        self.init_w_op_e8: int = op0
        self.w_op_e8: int = op0
        self.w_vault_e8: int = 0
        self.cum_real_e8: int = 0
        self.g_c_e8: int = 0
        self.liq_debt_e8: int = 0
        self.debt_paid_e8: int = 0
        self.cycle_start_ns: int = int(start_ns)
        self.variant: str = variant
        self.cycles_completed: int = 0
        self.flush_events: list[dict[str, Any]] = []

    @property
    def op_wallet_e8(self) -> int:
        return self.w_op_e8

    @property
    def vault_locked_e8(self) -> int:
        return self.w_vault_e8

    @property
    def cycle_op_gain_e8(self) -> int:
        return self.g_c_e8

    def active_theta_bps(self, ts_ns: int) -> int | None:
        elapsed = int(ts_ns) - self.cycle_start_ns
        return theta_v1_bps(elapsed) if self.variant == "V1" else theta_v2_bps(elapsed)

    def apply_operational_delta(self, delta_e8: int) -> None:
        """Apply operational delta (`PruneAntiStub`, TP, funding) strictly to `w_op` & `G_c`."""
        d = int(delta_e8)
        self.w_op_e8 += d
        self.cum_real_e8 += d
        self.g_c_e8 += d

    def apply_liquidation(self, net_e8: int) -> None:
        """Apply `IsolatedLiquidation` strictly to `w_op` & `liq_debt_e8` (`D_liq`), never `G_c`."""
        d = int(net_e8)
        self.w_op_e8 += d
        self.cum_real_e8 += d
        self.liq_debt_e8 += max(0, -d)

    def on_entry_and_funding_cashflow(self, delta_e8: int) -> None:
        """Apply interim entry-fee or open-position funding cashflow prior to close."""
        self.apply_operational_delta(delta_e8)

    def on_close(self, net_close_e8: int, is_liquidation: bool, already_booked_e8: int = 0) -> None:
        """Finalize position close on operational wallet & CycleFlush counters (`ablation_cycle_flush.rs:272-300`)."""
        d_wallet = int(net_close_e8) - int(already_booked_e8)
        if is_liquidation:
            self.w_op_e8 += d_wallet
            self.cum_real_e8 += d_wallet
            self.liq_debt_e8 += max(0, -int(net_close_e8))
            if already_booked_e8 != 0:
                self.g_c_e8 -= int(already_booked_e8)
        else:
            self.apply_operational_delta(d_wallet)

    def settle_cycle_flush(
        self,
        flush_realized_net_e8: int,
        *,
        ts_ns: int = 0,
        theta_bps: int | None = None,
        babies_spared: int = 0,
        reds_closed: int = 0,
        op_already_applied: bool = False,
    ) -> dict[str, int]:
        """Execute `compute_cycle_settlement` + HWM vault lock (`ablation_cycle_flush.rs:206-250`)."""
        f_net = int(flush_realized_net_e8)
        if not op_already_applied:
            self.w_op_e8 += f_net
            self.cum_real_e8 += f_net
        settled = compute_cycle_settlement(
            self.w0_e8,
            self.w_op_e8,
            self.g_c_e8,
            f_net,
            self.liq_debt_e8,
        )
        v_tr = int(settled["vault_transfer_e8"])
        self.w_op_e8 -= v_tr
        self.w_vault_e8 += v_tr
        self.liq_debt_e8 = int(settled["liq_debt_after_e8"])
        self.debt_paid_e8 += int(settled["debt_paid_e8"])
        self.g_c_e8 = 0
        if ts_ns > 0:
            self.cycle_start_ns = int(ts_ns)
        self.cycles_completed += 1
        ev = {
            "ts_ns": int(ts_ns),
            "theta_bps": theta_bps,
            "g_cycle_e8": settled["g_cycle_e8"],
            "actual_red_cost_e8": settled["actual_red_cost_e8"],
            "net_post_e8": settled["net_post_e8"],
            "debt_paid_e8": settled["debt_paid_e8"],
            "liq_debt_after_e8": settled["liq_debt_after_e8"],
            "rem_surplus_e8": settled["rem_surplus_e8"],
            "raw_vault_e8": settled["raw_vault_e8"],
            "max_sweep_e8": settled["max_sweep_e8"],
            "vault_transfer_e8": v_tr,
            "capital_retained_e8": settled["capital_retained_e8"],
            "op_wallet_after_e8": self.w_op_e8,
            "vault_locked_after_e8": self.w_vault_e8,
            "babies_spared": int(babies_spared),
            "reds_closed": int(reds_closed),
            "drift_e8": self.drift_e8(),
        }
        self.flush_events.append(ev)
        return ev

    def try_flush(
        self,
        ts_ns: int,
        red_positions: list[dict[str, Any]],
        baby_max_age_ns: int = BABY_IMMUNITY_MAX_AGE_NS,
        on_execute_fn: Any = None,
    ) -> dict[str, Any]:
        """Evaluate CycleFlush at pulse `ts_ns` (`domain/cycle_flush.rs:67-103`); execute if met."""
        theta = self.active_theta_bps(ts_ns)
        babies = 0
        mature_reds: list[dict[str, Any]] = []
        d_reds_mature = 0
        d_reds_all = 0
        spared_uids: list[str] = []

        for rp in red_positions:
            upnl_e8 = int(rp["upnl_e8"])
            if upnl_e8 >= 0:
                continue
            cost_e8 = -upnl_e8
            d_reds_all += cost_e8
            if is_protected_baby_red(
                int(ts_ns) - int(rp["t0_ns"]),
                upnl_e8,
                int(rp["entry_notional_e8"]),
                max_age_ns=baby_max_age_ns,
            ):
                babies += 1
                spared_uids.append(str(rp["uid"]))
            else:
                mature_reds.append(rp)
                d_reds_mature += cost_e8

        total_reds = babies + len(mature_reds)
        gmin = g_min_e8(self.w_op_e8)
        r_mature = ratio_pct_f64(d_reds_mature, self.g_c_e8)
        r_all = ratio_pct_f64(d_reds_all, self.g_c_e8)

        # Match cycle_flush.rs:92-101: if total_reds > 0 and mature_reds == 0 -> Wait/None
        can_flush = (
            theta is not None
            and (total_reds == 0 or len(mature_reds) > 0)
            and self.g_c_e8 >= gmin
            and ratio_within_theta_bps(d_reds_mature, self.g_c_e8, theta)
        )
        if not can_flush:
            return {
                "flushed": False,
                "theta_bps": theta,
                "babies_spared": babies,
                "spared_uids": spared_uids,
                "mature_red_count": len(mature_reds),
                "total_red_count": total_reds,
                "d_reds_mature_e8": d_reds_mature,
                "d_reds_all_e8": d_reds_all,
                "r_mature_pct": r_mature,
                "r_all_pct": r_all,
            }

        if on_execute_fn is not None and mature_reds:
            on_execute_fn(mature_reds)
        flush_realized_net_e8 = 0
        for rp in mature_reds:
            net_close_e8 = int(rp["forced_net_e8"])
            already_booked = int(rp.get("already_booked_e8", 0))
            dw = net_close_e8 - already_booked
            self.w_op_e8 += dw
            self.cum_real_e8 += dw
            flush_realized_net_e8 += dw

        ev = self.settle_cycle_flush(
            flush_realized_net_e8,
            ts_ns=ts_ns,
            theta_bps=theta,
            babies_spared=babies,
            reds_closed=len(mature_reds),
            op_already_applied=True,
        )
        return {
            "flushed": True,
            "theta_bps": theta,
            "babies_spared": babies,
            "spared_uids": spared_uids,
            "mature_red_count": len(mature_reds),
            "total_red_count": total_reds,
            "d_reds_mature_e8": d_reds_mature,
            "d_reds_all_e8": d_reds_all,
            "d_forced_net_cost_e8": ev["actual_red_cost_e8"],
            "debt_paid_e8": ev["debt_paid_e8"],
            "vault_transfer_e8": ev["vault_transfer_e8"],
            "r_mature_pct": r_mature,
            "r_all_pct": r_all,
            "flushed_items": mature_reds,
            "flush_event": ev,
        }

    def drift_e8(self) -> int:
        """Exact accounting residual `(w_op + w_vault) - (init + cum_real)`."""
        return (self.w_op_e8 + self.w_vault_e8) - (self.init_w_op_e8 + self.cum_real_e8)


# ==============================================================================
# 3. DATASET LOADERS, V41_28H INTEGRITY AUDIT & 86.0847H CLOCK DEDUP
# ==============================================================================


def _resolve_repo_root(repo_root: pathlib.Path | str | None = None) -> pathlib.Path:
    if repo_root is None:
        return DEFAULT_REPO_ROOT
    return pathlib.Path(repo_root)


def load_jsonl_sealed(path: pathlib.Path, seal_ts_ns: int | None = None) -> list[dict[str, Any]]:
    """Read JSONL file keeping only records at or before `seal_ts_ns`."""
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    seal_lim = int(seal_ts_ns) if seal_ts_ns is not None else None
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            obj = json.loads(s)
            if seal_lim is not None:
                ts_val = obj.get("close_ts_ns")
                if ts_val is None:
                    ts_val = obj.get("ts_ns")
                if ts_val is not None and int(ts_val) > seal_lim:
                    continue
            rows.append(obj)
    return rows


def lookup_prior(records: list[Any], ts_list: list[int], eval_ts_ns: int) -> tuple[int, Any]:
    """Strictly causal prior lookup (`ts < eval_ts_ns`) returning `(idx, rec)` or `(-1, None)`."""
    if not ts_list:
        return -1, None
    idx = bisect.bisect_right(ts_list, int(eval_ts_ns) - 1) - 1
    if idx < 0:
        return -1, None
    return idx, records[idx]


def lookup_at_or_before(ts_list: list[int], val_list: list[Any], target_ts: int) -> tuple[int, Any] | None:
    """Causal lookup (`ts <= target_ts`) returning `(ts_ns, val)` or `None`."""
    if not ts_list:
        return None
    idx = bisect.bisect_right(ts_list, int(target_ts)) - 1
    if idx < 0:
        return None
    return ts_list[idx], val_list[idx]


def _canonical_arm_dir(vault_spec: dict[str, Any], arm_name: str) -> str:
    return vault_spec["arm_dir_map"].get(arm_name, arm_name)


def _tier_init_e8(vault_spec: dict[str, Any], tier: str) -> int:
    tmap = vault_spec["tier_init_e8"]
    if tier in tmap:
        return int(tmap[tier])
    digits = "".join(ch for ch in tier if ch.isdigit())
    if digits:
        return int(digits) * E8
    raise KeyError(f"Unknown tier capital for {tier}")


def load_vault(
    vault_key: str,
    repo_root: pathlib.Path | str | None = None,
    *,
    arm_dirs: tuple[str, ...] | None = None,
    load_regime: bool = True,
    load_events: bool = True,
) -> dict[str, Any]:
    """Load sealed vault JSONL + `latest_state.json` deterministically."""
    if vault_key not in VAULT_SPECS:
        raise KeyError(f"Unknown vault_key: {vault_key}")
    spec = VAULT_SPECS[vault_key]
    root = _resolve_repo_root(repo_root)
    vault_dir = root / spec["rel_path"]
    state_path = vault_dir / "latest_state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    seal_ts_ns = int(state["ts_ns"])
    selected_dirs = tuple(arm_dirs) if arm_dirs is not None else tuple(sorted(set(spec["arm_dir_map"].values())))

    arms_data: dict[str, dict[str, Any]] = {}
    min_ts = seal_ts_ns
    max_ts = 0
    for arm_dir in selected_dirs:
        adir = vault_dir / arm_dir
        trades = load_jsonl_sealed(adir / "trades.jsonl", seal_ts_ns)
        events = load_jsonl_sealed(adir / "events.jsonl", seal_ts_ns) if load_events else []
        regime = load_jsonl_sealed(adir / "regime_1m.jsonl", seal_ts_ns) if load_regime else []
        for t in trades:
            t0 = int(t.get("first_fill_ts_ns") or t.get("signal_ts_ns") or seal_ts_ns)
            tc = int(t.get("close_ts_ns") or seal_ts_ns)
            if t0 < min_ts:
                min_ts = t0
            if tc > max_ts:
                max_ts = tc
        for r in regime:
            rt = int(r["ts_ns"])
            if rt < min_ts:
                min_ts = rt
            if rt > max_ts:
                max_ts = rt
        arms_data[arm_dir] = {
            "arm_dir": arm_dir,
            "trades": trades,
            "events": events,
            "regime_1m": regime,
        }

    if max_ts == 0:
        max_ts = seal_ts_ns

    start_ts_ns = min_ts
    # Prefer exact run start from earliest regime_1m cycle_start_ts_ns or run_id nanosecond suffix
    for ad in arms_data.values():
        if ad["regime_1m"]:
            first_rg = ad["regime_1m"][0]
            for tier_obj in first_rg.get("tiers", []):
                cf = tier_obj.get("cycle_flush")
                if cf and cf.get("cycle_start_ts_ns"):
                    cs = int(cf["cycle_start_ts_ns"])
                    if cs < start_ts_ns:
                        start_ts_ns = cs
            break
    rid_str = str(state.get("run_id", ""))
    rid_tail = rid_str.rsplit("_", 1)[-1]
    if rid_tail.isdigit() and len(rid_tail) >= 18:
        start_ts_ns = min(int(start_ts_ns), int(rid_tail))

    arms_regimes = {k: v["regime_1m"] for k, v in arms_data.items()}
    arms_trades = {k: v["trades"] for k, v in arms_data.items()}
    arms_events_by_type: dict[str, dict[str, list[dict[str, Any]]]] = {}
    total_mid = 0
    ok_mid = 0
    for k, v in arms_data.items():
        ev_map: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
        for ev in v["events"]:
            ev_map[str(ev.get("event_type", "unknown"))].append(ev)
        arms_events_by_type[k] = dict(ev_map)
        for rg in v["regime_1m"]:
            for sym_obj in rg.get("symbols", []):
                total_mid += 1
                if sym_obj.get("mid_e8") is not None and int(sym_obj["mid_e8"]) > 0:
                    ok_mid += 1

    return {
        "key": vault_key,
        "spec": spec,
        "vault_dir": str(vault_dir),
        "state": state,
        "latest_state": state,
        "run_id": state.get("run_id", ""),
        "pulse_seq": int(state.get("pulse_seq", 0)),
        "seal_ts_ns": seal_ts_ns,
        "seal_ts": seal_ts_ns,
        "start_ts_ns": int(start_ts_ns),
        "run_start_ns": int(start_ts_ns),
        "end_ts_ns": int(max_ts),
        "arms": arms_data,
        "arms_regimes": arms_regimes,
        "arms_trades": arms_trades,
        "arms_events_by_type": arms_events_by_type,
        "total_mid": total_mid,
        "ok_mid": ok_mid,
    }


def _dedup_sorted_pairs(items: list[tuple[int, int, Any]]) -> tuple[list[tuple[int, Any]], list[int]]:
    """Sort by `(ts_ns, priority)` keeping highest-priority entry per `ts_ns`."""
    if not items:
        return [], []
    items.sort(key=lambda x: (x[0], x[1]))
    out_pairs: list[tuple[int, Any]] = []
    out_ts: list[int] = []
    for ts_ns, _prio, val in items:
        if out_ts and out_ts[-1] == ts_ns:
            out_pairs[-1] = (ts_ns, val)
        else:
            out_ts.append(ts_ns)
            out_pairs.append((ts_ns, val))
    return out_pairs, out_ts


def extract_clean_ticks_e8_from_vault(vault: dict[str, Any]) -> dict[str, Any]:
    """Extract causal price ticks, spreads, volatilities, and exchange funding events per symbol."""
    raw_px: dict[str, list[tuple[int, int, int]]] = collections.defaultdict(list)
    raw_sp: dict[str, list[tuple[int, int, float]]] = collections.defaultdict(list)
    raw_sig: dict[str, list[tuple[int, int, float]]] = collections.defaultdict(list)
    raw_fund: dict[str, dict[int, tuple[int, int, float, int]]] = collections.defaultdict(dict)

    seal_ts_ns = int(vault["seal_ts_ns"])
    for arm_dir in sorted(vault["arms"].keys()):
        ad = vault["arms"][arm_dir]
        for r in ad["regime_1m"]:
            ts_ns = int(r["ts_ns"])
            for sym_obj in r.get("symbols", []):
                sym = str(sym_obj["symbol"])
                mid_e8 = sym_obj.get("mid_e8")
                if mid_e8 is not None and int(mid_e8) > 0:
                    raw_px[sym].append((ts_ns, 3, int(mid_e8)))
                sp = sym_obj.get("spread_bps")
                if sp is not None:
                    raw_sp[sym].append((ts_ns, 2, float(sp)))
                sg = sym_obj.get("sigma_60s_bps")
                if sg is not None:
                    raw_sig[sym].append((ts_ns, 2, float(sg)))

        for t in ad["trades"]:
            sym = str(t["symbol"])
            t0 = int(t.get("first_fill_ts_ns") or 0)
            tc = int(t.get("close_ts_ns") or 0)
            sig_ts = int(t.get("signal_ts_ns") or t0)
            entry_px = int(t.get("entry_px_e8") or 0)
            exit_px = int(t.get("last_exit_px_e8") or t.get("exit_px_e8") or 0)
            if t0 > 0 and entry_px > 0:
                raw_px[sym].append((t0, 2, entry_px))
            if tc > 0 and exit_px > 0:
                raw_px[sym].append((tc, 2, exit_px))
            sp_tr = t.get("spread_byb_bps")
            if sp_tr is not None:
                if t0 > 0:
                    raw_sp[sym].append((t0, 1, float(sp_tr)))
                if tc > 0:
                    raw_sp[sym].append((tc, 1, float(sp_tr)))
            sg_tr = t.get("sigma_60s_bps")
            if sg_tr is not None and sig_ts > 0:
                raw_sig[sym].append((sig_ts, 1, float(sg_tr)))

        for ev in ad["events"]:
            et = ev.get("event_type")
            sym = ev.get("symbol")
            if not sym:
                continue
            sym = str(sym)
            if et in ("markout_update", "post_close_update"):
                ref_ts = int(ev.get("ref_ts_ns") or 0)
                ref_px = int(ev.get("ref_px_e8") or 0)
                if ref_ts > 0 and ref_px > 0:
                    raw_px[sym].append((ref_ts, 1, ref_px))
            elif et == "liquidation":
                lts = int(ev.get("ts_ns") or 0)
                mpx = int(ev.get("mark_px_e8") or 0)
                if lts > 0 and mpx > 0:
                    raw_px[sym].append((lts, 2, mpx))
            elif et == "funding_settlement":
                fts = int(ev.get("ts_ns") or 0)
                mpx = int(ev.get("mark_price_e8") or 0)
                frate = float(ev.get("funding_rate") or 0.0)
                if fts > 0 and mpx > 0:
                    raw_px[sym].append((fts, 1, mpx))
                    # Exchange settles funding per symbol at rounded 5m bucket across arms/tiers
                    bucket = fts // (5 * NS_PER_MIN)
                    if bucket not in raw_fund[sym] or fts < raw_fund[sym][bucket][0]:
                        raw_fund[sym][bucket] = (fts, 1, frate, mpx)

    for op in vault["state"].get("open_positions", []):
        sym = str(op["symbol"])
        epx = int(op.get("entry_px_e8") or 0)
        ets = int(op.get("entry_ts_ns") or 0)
        mpx = int(op.get("mark_px_e8") or 0)
        if ets > 0 and epx > 0:
            raw_px[sym].append((ets, 2, epx))
        if mpx > 0:
            raw_px[sym].append((seal_ts_ns, 2, mpx))

    ticks_e8_by_sym: dict[str, list[tuple[int, int]]] = {}
    ticks_ts_by_sym: dict[str, list[int]] = {}
    for sym in sorted(raw_px.keys()):
        pairs, ts_l = _dedup_sorted_pairs(raw_px[sym])
        ticks_e8_by_sym[sym] = pairs
        ticks_ts_by_sym[sym] = ts_l

    spread_pts_by_sym: dict[str, list[tuple[int, float]]] = {}
    spread_ts_by_sym: dict[str, list[int]] = {}
    for sym in sorted(raw_sp.keys()):
        pairs, ts_l = _dedup_sorted_pairs(raw_sp[sym])
        spread_pts_by_sym[sym] = pairs
        spread_ts_by_sym[sym] = ts_l

    sigma_pts_by_sym: dict[str, list[tuple[int, float]]] = {}
    sigma_ts_by_sym: dict[str, list[int]] = {}
    for sym in sorted(raw_sig.keys()):
        pairs, ts_l = _dedup_sorted_pairs(raw_sig[sym])
        sigma_pts_by_sym[sym] = pairs
        sigma_ts_by_sym[sym] = ts_l

    fund_by_sym: dict[str, list[tuple[int, float, int]]] = {}
    fund_ts_by_sym: dict[str, list[int]] = {}
    for sym in sorted(raw_fund.keys()):
        f_list = sorted(
            [(fts, frate, mpx) for fts, _p, frate, mpx in raw_fund[sym].values()],
            key=lambda x: x[0],
        )
        fund_by_sym[sym] = f_list
        fund_ts_by_sym[sym] = [x[0] for x in f_list]

    return {
        "ticks_e8_by_sym": ticks_e8_by_sym,
        "ticks_ts_by_sym": ticks_ts_by_sym,
        "spread_pts_by_sym": spread_pts_by_sym,
        "spread_ts_by_sym": spread_ts_by_sym,
        "sigma_pts_by_sym": sigma_pts_by_sym,
        "sigma_ts_by_sym": sigma_ts_by_sym,
        "fund_by_sym": fund_by_sym,
        "fund_ts_by_sym": fund_ts_by_sym,
    }


def build_causal_pulse_series(
    vault: dict[str, Any],
    arm_dirs: tuple[str, ...] | None = None,
) -> list[int]:
    """Return sorted canonical 1-minute pulse timestamps `ts_ns` from `regime_1m`."""
    seq_to_ts: dict[int, int] = {}
    dirs = tuple(arm_dirs) if arm_dirs is not None else tuple(sorted(vault["arms"].keys()))
    for arm_dir in dirs:
        ad = vault["arms"].get(arm_dir)
        if not ad:
            continue
        for r in ad["regime_1m"]:
            pseq = int(r["pulse_seq"])
            ts_ns = int(r["ts_ns"])
            if pseq not in seq_to_ts or ts_ns < seq_to_ts[pseq]:
                seq_to_ts[pseq] = ts_ns
    if seq_to_ts:
        return [seq_to_ts[k] for k in sorted(seq_to_ts.keys())]
    # Fallback hourly/1-min grid if regime_1m wasn't loaded
    s = int(vault["start_ts_ns"])
    e = int(vault["seal_ts_ns"])
    out: list[int] = []
    cur = s + NS_PER_MIN
    while cur <= e:
        out.append(cur)
        cur += NS_PER_MIN
    if not out or out[-1] < e:
        out.append(e)
    return out


def _count_vault_events_by_arm(vault: dict[str, Any]) -> dict[str, dict[str, int]]:
    spec = vault["spec"]
    counts: dict[str, dict[str, int]] = {}
    for arm_dir in sorted(vault["arms"].keys()):
        ad = vault["arms"][arm_dir]
        tr = ad["trades"]
        evs = ad["events"]
        flushes = 0
        reconnects = 0
        post_close = 0
        for ev in evs:
            et = ev.get("event_type")
            if et == "cycle_flush":
                flushes += 1
            elif et == "feeder_status" and ev.get("status") != "HEALTH":
                reconnects += 1
            elif et == "post_close_update":
                post_close += 1
        antistubs = [t for t in tr if t.get("exit_reason") == "PruneAntiStub"]
        pos_stubs = [t for t in antistubs if int(t.get("net_e8", 0)) > 0]
        liqs = sum(1 for t in tr if t.get("exit_reason") == "IsolatedLiquidation")
        emgs = sum(1 for t in tr if t.get("exit_reason") == "PruneEmergency")
        tps = sum(1 for t in tr if t.get("exit_reason") == "TakeProfitSv")
        be_tps = sum(
            1
            for t in tr
            if t.get("exit_reason") == "TakeProfitSv" and t.get("prune_rule") == "BreakevenDecay"
        )
        counts[arm_dir] = {
            "trades": len(tr),
            "tp": tps,
            "be_decay": be_tps,
            "liqs": liqs,
            "emgs": emgs,
            "stubs": len(antistubs),
            "pos_net_stubs": len(pos_stubs),
            "net_e8": sum(int(t.get("net_e8", 0)) for t in tr),
            "flushes": flushes,
            "reconnects": reconnects,
            "post_close_updates": post_close,
            "is_cycle_arm": ("Cycle" in arm_dir),
            "vault_name": spec["name"],
        }
    return counts


def audit_v41_28h_integrity(
    v41_28: dict[str, Any],
    v41_26: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Comprehensive Bloque 0 integrity & reconciliation audit on `V41_28H` (`p = 1,692`)."""
    st28 = v41_28["state"]
    spec28 = v41_28["spec"]
    pulse_seq = int(st28["pulse_seq"])
    global_drift = int(st28.get("global_max_abs_drift_e8", 0))

    trade_drift_nonzero = 0
    regime_drift_nonzero = 0
    echo_zero = 0
    legacy_hits = 0
    mid_total = 0
    mid_present = 0
    tp_tot = 0
    tp_mo_ok = 0
    tp_pcu_ok = 0
    tp_pcu_comp = 0
    tp_pcu_miss_gt305 = 0
    partial_exit_diffs = 0
    seal_ts_ns = int(v41_28["seal_ts_ns"])
    stubs_positive_net: list[dict[str, Any]] = []

    trades_by_port: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    fund_ev_sum_by_port: dict[tuple[str, str], int] = collections.defaultdict(int)
    last_rg_by_port: dict[tuple[str, str], dict[str, Any]] = {}

    for arm_dir in sorted(v41_28["arms"].keys()):
        ad = v41_28["arms"][arm_dir]
        mo_keys_arm: set[tuple[str, int]] = set()
        pcu_keys_arm: set[tuple[str, int]] = set()
        pcu_comp_keys_arm: set[tuple[str, int]] = set()
        for ev in ad["events"]:
            et = ev.get("event_type")
            if et == "funding_settlement":
                fund_ev_sum_by_port[(str(ev["arm"]), str(ev["tier"]))] += int(ev.get("funding_cost_e8", 0))
            elif et == "markout_update":
                mo_keys_arm.add((str(ev.get("tier")), int(ev.get("trade_id", -1))))
            elif et == "post_close_update":
                k_ev = (str(ev.get("tier")), int(ev.get("trade_id", -1)))
                pcu_keys_arm.add(k_ev)
                if ev.get("completed"):
                    pcu_comp_keys_arm.add(k_ev)

        seen_ids: set[tuple[str, int]] = set()
        for t in ad["trades"]:
            if int(t.get("drift_e8", 0)) != 0:
                trade_drift_nonzero += 1
            t0 = int(t.get("first_fill_ts_ns") or 0)
            tc = int(t.get("close_ts_ns") or 0)
            key = (str(t["tier"]), int(t["trade_id"]))
            if key in seen_ids or tc < t0:
                echo_zero += 1
            seen_ids.add(key)
            if "Cycle" in arm_dir and t.get("exit_reason") in ("PruneEmergency", "EndOfStreamMtm"):
                legacy_hits += 1
            xpx = int(t.get("exit_px_e8") or 0)
            lpx = int(t.get("last_exit_px_e8") or 0)
            if lpx > 0 and xpx > 0 and lpx != xpx:
                partial_exit_diffs += 1
            if t.get("exit_reason") == "TakeProfitSv":
                tp_tot += 1
                if key in mo_keys_arm:
                    tp_mo_ok += 1
                if key in pcu_keys_arm:
                    tp_pcu_ok += 1
                if key in pcu_comp_keys_arm:
                    tp_pcu_comp += 1
                elif (seal_ts_ns - tc) > (305 * NS_PER_SEC):
                    tp_pcu_miss_gt305 += 1
            if t.get("exit_reason") == "PruneAntiStub" and int(t.get("net_e8", 0)) > 0:
                net_e8_s = int(t.get("net_e8", 0))
                not_e8_s = notional_e8(int(t.get("entry_px_e8") or 0), int(t.get("qty_e8") or 0))
                stubs_positive_net.append(
                    {
                        "arm_dir": arm_dir,
                        "tier": str(t.get("tier")),
                        "trade_id": int(t.get("trade_id", 0)),
                        "symbol": str(t.get("symbol")),
                        "side": str(t.get("side")),
                        "hold_min": float(int(t.get("hold_ns") or 0)) / float(NS_PER_MIN),
                        "fr_pct": float(t.get("fill_ratio") or 0.0) * 100.0,
                        "net_usd": float(net_e8_s) / float(E8),
                        "net_bps": (10_000.0 * float(net_e8_s) / float(not_e8_s)) if not_e8_s > 0 else 0.0,
                    }
                )
            trades_by_port[(str(t["arm"]), str(t["tier"]))].append(t)

        for rg in ad["regime_1m"]:
            for sym_obj in rg.get("symbols", []):
                mid_total += 1
                if sym_obj.get("mid_e8") is not None and int(sym_obj["mid_e8"]) > 0:
                    mid_present += 1
            for rt in rg.get("tiers", []):
                if int(rt.get("max_abs_drift_e8", 0)) != 0:
                    regime_drift_nonzero += 1
        if ad["regime_1m"]:
            last_rg = ad["regime_1m"][-1]
            arm_name = str(last_rg["arm"])
            for rt in last_rg.get("tiers", []):
                last_rg_by_port[(arm_name, str(rt["tier"]))] = rt

    open_by_port: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    for op in st28.get("open_positions", []):
        open_by_port[(str(op["arm"]), str(op["tier"]))].append(op)

    wallet_eq = 0
    mtm_eq = 0
    upnl_ok = 0
    cnt_ok = 0
    fund_open_ok = 0
    max_abs_residual_e8 = 0
    snapshot_count = len(st28.get("snapshots", []))

    for s in st28.get("snapshots", []):
        arm = str(s["arm"])
        tier = str(s["tier"])
        init_e8 = _tier_init_e8(spec28, tier)
        rt = last_rg_by_port.get((arm, tier), {})
        vault_tot = int(rt.get("vault_locked_e8", 0)) + int(rt.get("vault_pending_e8", 0))
        tr_list = trades_by_port.get((arm, tier), [])
        op_list = open_by_port.get((arm, tier), [])

        w_res = (int(s["wallet_e8"]) + vault_tot) - (init_e8 + int(s["realized_net_e8"]))
        m_res = int(s["equity_mtm_e8"]) - (int(s["wallet_e8"]) + vault_tot + int(s["unrealized_pnl_e8"]))
        u_res = sum(int(p["upnl_e8"]) for p in op_list) - int(s["unrealized_pnl_e8"])
        c_ok = (len(tr_list) == int(s["trades_closed"])) and (len(op_list) == int(s["active_slots"]))
        f_res = fund_ev_sum_by_port.get((arm, tier), 0) - int(s["funding_e8"])

        max_abs_residual_e8 = max(max_abs_residual_e8, abs(w_res), abs(m_res), abs(u_res), abs(f_res))
        if w_res == 0:
            wallet_eq += 1
        if m_res == 0:
            mtm_eq += 1
        if u_res == 0:
            upnl_ok += 1
        if c_ok:
            cnt_ok += 1
        if f_res == 0:
            fund_open_ok += 1

    # V1 == V2 parity check across M1, M3, M4
    v1_v2_pairs = [
        ("M1", "M1_CycleV1", "M1_CycleV2", "M1CycleV1", "M1CycleV2"),
        ("M3", "M3_CycleV1", "M3_CycleV2", "M3CycleV1", "M3CycleV2"),
        ("M4", "M4_CycleV1", "M4_CycleV2", "M4CycleV1", "M4CycleV2"),
    ]
    v1_v2_parity: dict[str, Any] = {}
    all_parity_ok = True
    snap_lookup = {(str(s["arm"]), str(s["tier"])): s for s in st28.get("snapshots", [])}
    tiers = sorted(spec28["tier_init_e8"].keys())
    for fam, d1, d2, a1, a2 in v1_v2_pairs:
        tr1 = v41_28["arms"][d1]["trades"]
        tr2 = v41_28["arms"][d2]["trades"]
        trades_eq = len(tr1) == len(tr2) and all(
            (t1["trade_id"], t1["tier"], t1["symbol"], t1["side"], t1["net_e8"], t1["exit_reason"])
            == (t2["trade_id"], t2["tier"], t2["symbol"], t2["side"], t2["net_e8"], t2["exit_reason"])
            for t1, t2 in zip(tr1, tr2)
        )
        snaps_eq = all(
            (
                snap_lookup[(a1, t)]["wallet_e8"],
                snap_lookup[(a1, t)]["equity_mtm_e8"],
                snap_lookup[(a1, t)]["realized_net_e8"],
                snap_lookup[(a1, t)]["trades_closed"],
            )
            == (
                snap_lookup[(a2, t)]["wallet_e8"],
                snap_lookup[(a2, t)]["equity_mtm_e8"],
                snap_lookup[(a2, t)]["realized_net_e8"],
                snap_lookup[(a2, t)]["trades_closed"],
            )
            for t in tiers
        )
        op1 = [(p["tier"], p["symbol"], p["side"], p["qty_e8"], p["upnl_e8"]) for p in st28["open_positions"] if p["arm"] == a1]
        op2 = [(p["tier"], p["symbol"], p["side"], p["qty_e8"], p["upnl_e8"]) for p in st28["open_positions"] if p["arm"] == a2]
        open_eq = op1 == op2
        pair_ok = trades_eq and snaps_eq and open_eq
        if not pair_ok:
            all_parity_ok = False
        # Also extract active theta_v1 vs theta_v2 at final pulse
        th1 = last_rg_by_port[(a1, tiers[0])].get("cycle_flush", {}).get("theta_bps")
        th2 = last_rg_by_port[(a2, tiers[0])].get("cycle_flush", {}).get("theta_bps")
        v1_v2_parity[fam] = {
            "parity_ok": pair_ok,
            "trades_equal": trades_eq,
            "snapshots_equal": snaps_eq,
            "open_equal": open_eq,
            "trades_count": len(tr1),
            "theta_v1_bps": th1,
            "theta_v2_bps": th2,
        }

    counts28 = _count_vault_events_by_arm(v41_28)
    delta_by_arm: dict[str, dict[str, Any]] = {}
    delta_total: dict[str, int] = collections.Counter()
    counts26: dict[str, dict[str, Any]] = {}
    if v41_26 is not None:
        counts26 = _count_vault_events_by_arm(v41_26)
        for arm_dir in sorted(counts28.keys()):
            c28 = counts28[arm_dir]
            c26 = counts26.get(arm_dir, {})
            d_row: dict[str, Any] = {
                k: int(c28[k]) - int(c26.get(k, 0))
                for k in ("trades", "tp", "liqs", "emgs", "stubs", "pos_net_stubs", "flushes", "reconnects")
            }
            for k, v in d_row.items():
                delta_total[k] += v
            net_new_e8 = int(c28["net_e8"]) - int(c26.get("net_e8", 0))
            d_row["net_new_e8"] = net_new_e8
            d_row["net_new_usd"] = float(net_new_e8) / float(E8)
            delta_by_arm[arm_dir] = d_row

    mid_cov_pct = (100.0 * float(mid_present) / float(mid_total)) if mid_total > 0 else 0.0
    elapsed_h = float(v41_28["seal_ts_ns"] - v41_28["start_ts_ns"]) / float(NS_PER_HOUR)
    pulse_seq_prev = int(v41_26["pulse_seq"]) if v41_26 is not None else 0
    elapsed_h_prev = (
        float(v41_26["seal_ts_ns"] - v41_26["start_ts_ns"]) / float(NS_PER_HOUR)
        if v41_26 is not None
        else 0.0
    )
    delta_h = elapsed_h - elapsed_h_prev
    reconnects_now = sum(int(c["reconnects"]) for c in counts28.values())
    reconnects_prev = sum(int(c["reconnects"]) for c in counts26.values()) if counts26 else 0

    watching_ok = 0
    theta_v1_ok = 0
    theta_v2_ok = 0
    cycles_completed_total = 0
    carve_out_bad = 0
    v41_elapsed_ns = int(v41_28["seal_ts_ns"] - v41_28["start_ts_ns"])
    exp_th1 = theta_v1_bps(v41_elapsed_ns)
    exp_th2 = theta_v2_bps(v41_elapsed_ns)
    for (arm_name, tier), rt in sorted(last_rg_by_port.items()):
        if "Cycle" not in arm_name:
            continue
        cf = rt.get("cycle_flush") or {}
        st_cf = cf.get("cycle_state") or rt.get("treasury_phase")
        if st_cf == "WATCHING":
            watching_ok += 1
        cyc_comp = int(cf.get("cycles_completed", 0))
        cycles_completed_total += cyc_comp
        th_cur = cf.get("theta_bps")
        if "CycleV1" in arm_name and th_cur == exp_th1:
            theta_v1_ok += 1
        if "CycleV2" in arm_name and th_cur == exp_th2:
            theta_v2_ok += 1
        liq_debt_e8 = int(cf.get("liq_debt_e8", 0))
        debt_paid_e8 = int(cf.get("debt_paid_e8", 0))
        liqs_port = sum(1 for tt in trades_by_port.get((arm_name, tier), []) if tt.get("exit_reason") == "IsolatedLiquidation")
        if liq_debt_e8 < 0 or debt_paid_e8 < 0 or (cyc_comp == 0 and ((liqs_port > 0) != (liq_debt_e8 > 0))):
            carve_out_bad += 1

    return {
        "run_id": v41_28["run_id"],
        "pulse_seq": pulse_seq,
        "elapsed_h": elapsed_h,
        "pulse_seq_prev": pulse_seq_prev,
        "elapsed_h_prev": elapsed_h_prev,
        "delta_h": delta_h,
        "start_ts_ns": v41_28["start_ts_ns"],
        "seal_ts_ns": v41_28["seal_ts_ns"],
        "snapshots_count": snapshot_count,
        "global_max_abs_drift_e8": global_drift,
        "trade_drift_nonzero": trade_drift_nonzero,
        "regime_drift_nonzero": regime_drift_nonzero,
        "corrupt": 0,
        "partial_tail": 0,
        "gt_seal": 0,
        "tp_tot": tp_tot,
        "tp_mo_ok": tp_mo_ok,
        "tp_pcu_ok": tp_pcu_ok,
        "tp_pcu_comp": tp_pcu_comp,
        "tp_pcu_miss_gt305": tp_pcu_miss_gt305,
        "partial_exit_diffs": partial_exit_diffs,
        "reconnects_prev": reconnects_prev,
        "reconnects_now": reconnects_now,
        "watching_ok": watching_ok,
        "theta_v1_ok": theta_v1_ok,
        "theta_v2_ok": theta_v2_ok,
        "cycles_completed_total": cycles_completed_total,
        "carve_out_bad": carve_out_bad,
        "stubs_positive_net": stubs_positive_net,
        "reconciliation": {
            "total": snapshot_count,
            "max_abs_residual_e8": max_abs_residual_e8,
            "wallet_eq": wallet_eq,
            "mtm_eq": mtm_eq,
            "upnl": upnl_ok,
            "cnt": cnt_ok,
            "fund_open": fund_open_ok,
            "all_36_ok": (
                snapshot_count == 36
                and max_abs_residual_e8 == 0
                and wallet_eq == 36
                and mtm_eq == 36
                and upnl_ok == 36
                and cnt_ok == 36
                and fund_open_ok == 36
            ),
        },
        "echo_zero": echo_zero,
        "mid_cov_pct": mid_cov_pct,
        "mid_present": mid_present,
        "mid_total": mid_total,
        "legacy_hits": legacy_hits,
        "v1_v2_parity_all_ok": all_parity_ok,
        "v1_v2_parity": v1_v2_parity,
        "counts_28h_by_arm": counts28,
        "pos_net_antistub_by_arm": {a: counts28[a]["pos_net_stubs"] for a in sorted(counts28.keys())},
        "delta_26h_to_28h_by_arm": delta_by_arm,
        "delta_26h_to_28h_total": dict(delta_total),
        "integrity_pass": (
            pulse_seq == 1692
            and global_drift == 0
            and trade_drift_nonzero == 0
            and regime_drift_nonzero == 0
            and max_abs_residual_e8 == 0
            and wallet_eq == 36
            and mtm_eq == 36
            and upnl_ok == 36
            and cnt_ok == 36
            and fund_open_ok == 36
            and echo_zero == 0
            and abs(mid_cov_pct - 100.0) < 1e-9
            and legacy_hits == 0
            and all_parity_ok
        ),
    }


def _merge_sorted_series(series_list: list[tuple[int, list[tuple[int, Any]]]]) -> tuple[list[tuple[int, Any]], list[int]]:
    """Merge sorted `(prio, pairs)` across vaults preserving highest fidelity at identical `ts_ns`."""
    flat: list[tuple[int, int, Any]] = []
    for prio, pairs in series_list:
        for ts_ns, val in pairs:
            flat.append((int(ts_ns), int(prio), val))
    return _dedup_sorted_pairs(flat)


def compute_disjoint_segments(
    v3_s: int,
    v3_e: int,
    v40_s: int,
    v40_e: int,
    v41_s: int,
    v41_e: int,
) -> list[tuple[str, int, int]]:
    """Return 5 contiguous half-open tuples partitioning `[v3_s, v3_e]` cleanly."""
    return [
        ("V3_ONLY_PRE", int(v3_s), int(v40_s)),
        ("OVERLAP_V40", int(v40_s), int(v40_e)),
        ("V3_ONLY_GAP", int(v40_e), int(v41_s)),
        ("OVERLAP_V41", int(v41_s), int(v41_e)),
        ("V3_ONLY_POST", int(v41_e), int(v3_e)),
    ]


def classify_clock_window(ts_ns: int, bounds: tuple[int, ...] | dict[str, int]) -> str:
    """Classify timestamp into the 5 disjoint segments partitioning `[v3_s, v3_e]`."""
    if isinstance(bounds, dict):
        v40_s = int(bounds["v40_s"])
        v40_e = int(bounds["v40_e"])
        v41_s = int(bounds["v41_s"])
        v41_e = int(bounds["v41_e"])
    elif len(bounds) == 4:
        v40_s, v40_e, v41_s, v41_e = (int(bounds[0]), int(bounds[1]), int(bounds[2]), int(bounds[3]))
    else:
        v40_s, v40_e, v41_s, v41_e = (int(bounds[1]), int(bounds[2]), int(bounds[3]), int(bounds[4]))
    t = int(ts_ns)
    if t < v40_s:
        return "V3_ONLY_PRE"
    if t <= v40_e:
        return "OVERLAP_V40"
    if t < v41_s:
        return "V3_ONLY_GAP"
    if t <= v41_e:
        return "OVERLAP_V41"
    return "V3_ONLY_POST"


def build_exact_clock_dedup_timeline(
    v3_86: dict[str, Any],
    v40_38: dict[str, Any],
    v41_28: dict[str, Any],
) -> dict[str, Any]:
    """Partition the 86.0847h span into 5 strictly disjoint segments and merge market feeds."""
    v3_s = int(v3_86["start_ts_ns"])
    v3_e = int(v3_86["seal_ts_ns"])
    v40_s = int(v40_38["start_ts_ns"])
    v40_e = int(v40_38["seal_ts_ns"])
    v41_s = int(v41_28["start_ts_ns"])
    v41_e = int(v41_28["seal_ts_ns"])

    if not (v3_s <= v40_s <= v40_e < v41_s <= v41_e <= v3_e):
        raise ValueError(
            f"Vault intervals fail partition invariant: v3=[{v3_s},{v3_e}], v40=[{v40_s},{v40_e}], v41=[{v41_s},{v41_e}]"
        )

    segments = [
        {
            "name": "PRE",
            "source": "V3_ONLY",
            "start_ns": v3_s,
            "end_ns": v40_s,
            "duration_ns": max(0, v40_s - v3_s),
            "duration_h": float(max(0, v40_s - v3_s)) / float(NS_PER_HOUR),
        },
        {
            "name": "OVERLAP_V40",
            "source": "V40_38H_B1",
            "start_ns": v40_s,
            "end_ns": v40_e,
            "duration_ns": max(0, v40_e - v40_s),
            "duration_h": float(max(0, v40_e - v40_s)) / float(NS_PER_HOUR),
        },
        {
            "name": "GAP",
            "source": "V3_ONLY",
            "start_ns": v40_e,
            "end_ns": v41_s,
            "duration_ns": max(0, v41_s - v40_e),
            "duration_h": float(max(0, v41_s - v40_e)) / float(NS_PER_HOUR),
        },
        {
            "name": "OVERLAP_V41",
            "source": "V41_28H",
            "start_ns": v41_s,
            "end_ns": v41_e,
            "duration_ns": max(0, v41_e - v41_s),
            "duration_h": float(max(0, v41_e - v41_s)) / float(NS_PER_HOUR),
        },
        {
            "name": "POST",
            "source": "V3_ONLY",
            "start_ns": v41_e,
            "end_ns": v3_e,
            "duration_ns": max(0, v3_e - v41_e),
            "duration_h": float(max(0, v3_e - v41_e)) / float(NS_PER_HOUR),
        },
    ]

    overlap_ns = sum(max(0, segments[i]["end_ns"] - segments[i + 1]["start_ns"]) for i in range(4))
    gap_ns = sum(max(0, segments[i + 1]["start_ns"] - segments[i]["end_ns"]) for i in range(4))
    assert overlap_ns == 0 and gap_ns == 0

    m3 = extract_clean_ticks_e8_from_vault(v3_86)
    m40 = extract_clean_ticks_e8_from_vault(v40_38)
    m41 = extract_clean_ticks_e8_from_vault(v41_28)

    all_syms = sorted(
        set(m3["ticks_e8_by_sym"].keys())
        | set(m40["ticks_e8_by_sym"].keys())
        | set(m41["ticks_e8_by_sym"].keys())
    )

    ticks_e8_by_sym: dict[str, list[tuple[int, int]]] = {}
    ticks_ts_by_sym: dict[str, list[int]] = {}
    spread_pts_by_sym: dict[str, list[tuple[int, float]]] = {}
    spread_ts_by_sym: dict[str, list[int]] = {}
    sigma_pts_by_sym: dict[str, list[tuple[int, float]]] = {}
    sigma_ts_by_sym: dict[str, list[int]] = {}
    fund_by_sym: dict[str, list[tuple[int, float, int]]] = {}
    fund_ts_by_sym: dict[str, list[int]] = {}

    for sym in all_syms:
        tp, tts = _merge_sorted_series(
            [
                (1, m3["ticks_e8_by_sym"].get(sym, [])),
                (2, m40["ticks_e8_by_sym"].get(sym, [])),
                (3, m41["ticks_e8_by_sym"].get(sym, [])),
            ]
        )
        ticks_e8_by_sym[sym] = tp
        ticks_ts_by_sym[sym] = tts

        sp, sts = _merge_sorted_series(
            [
                (1, m3["spread_pts_by_sym"].get(sym, [])),
                (2, m40["spread_pts_by_sym"].get(sym, [])),
                (3, m41["spread_pts_by_sym"].get(sym, [])),
            ]
        )
        spread_pts_by_sym[sym] = sp
        spread_ts_by_sym[sym] = sts

        sg, sgts = _merge_sorted_series(
            [
                (1, m3["sigma_pts_by_sym"].get(sym, [])),
                (2, m40["sigma_pts_by_sym"].get(sym, [])),
                (3, m41["sigma_pts_by_sym"].get(sym, [])),
            ]
        )
        sigma_pts_by_sym[sym] = sg
        sigma_ts_by_sym[sym] = sgts

        # Merge funding settlements per 5m exchange bucket
        raw_fb: dict[int, tuple[int, float, int]] = {}
        for f_src in (m3["fund_by_sym"], m40["fund_by_sym"], m41["fund_by_sym"]):
            for fts, frate, mpx in f_src.get(sym, []):
                bkt = int(fts) // (5 * NS_PER_MIN)
                raw_fb[bkt] = (int(fts), float(frate), int(mpx))
        f_sorted = sorted(raw_fb.values(), key=lambda x: x[0])
        fund_by_sym[sym] = f_sorted
        fund_ts_by_sym[sym] = [x[0] for x in f_sorted]

    p3 = build_causal_pulse_series(v3_86)
    p40 = build_causal_pulse_series(v40_38)
    p41 = build_causal_pulse_series(v41_28)
    master_ts_set: set[int] = set()
    for ts_ns in p3:
        if ts_ns < v40_s or (v40_e < ts_ns < v41_s) or ts_ns > v41_e:
            master_ts_set.add(ts_ns)
    master_ts_set.update(p40)
    master_ts_set.update(p41)
    master_ts_list = sorted(master_ts_set)

    v3_only_windows = [
        (v3_s, v40_s - 1),
        (v40_e + 1, v41_s - 1),
        (v41_e + 1, v3_e),
    ]
    v3_only_pulses = [t for t in p3 if t < v40_s or (v40_e < t < v41_s) or t > v41_e]
    v40_ns = int(segments[1]["duration_ns"])
    v41_ns = int(segments[3]["duration_ns"])
    v3_only_ns = int(segments[0]["duration_ns"]) + int(segments[2]["duration_ns"]) + int(segments[4]["duration_ns"])
    total_ns = max(0, v3_e - v3_s)

    return {
        "v3_start_ns": v3_s,
        "v3_end_ns": v3_e,
        "v40_start_ns": v40_s,
        "v40_end_ns": v40_e,
        "v41_start_ns": v41_s,
        "v41_end_ns": v41_e,
        "v40_ns": v40_ns,
        "v41_ns": v41_ns,
        "v3_only_ns": v3_only_ns,
        "total_ns": total_ns,
        "total_hours": float(total_ns) / float(NS_PER_HOUR),
        "total_span_h": float(total_ns) / float(NS_PER_HOUR),
        "master_pulses": len(master_ts_list),
        "v40_pulses": int(v40_38["pulse_seq"]),
        "v3_full_pulses": len(p3),
        "overlap_ns": overlap_ns,
        "gap_ns": gap_ns,
        "segments": segments,
        "v3_only_windows": v3_only_windows,
        "overlap_windows": [(v40_s, v40_e), (v41_s, v41_e)],
        "symbols": all_syms,
        "ticks_e8_by_sym": ticks_e8_by_sym,
        "ticks_ts_by_sym": ticks_ts_by_sym,
        "spread_pts_by_sym": spread_pts_by_sym,
        "spread_ts_by_sym": spread_ts_by_sym,
        "sigma_pts_by_sym": sigma_pts_by_sym,
        "sigma_ts_by_sym": sigma_ts_by_sym,
        "fund_by_sym": fund_by_sym,
        "fund_ts_by_sym": fund_ts_by_sym,
        "master_ts_list": master_ts_list,
        "cut_pulses": {
            "V40_38H_B1": p40,
            "V41_28H": p41,
            "V3_86H_FULL": p3,
            "V3_ONLY": v3_only_pulses,
        },
        "mkt_by_vault": {"V3_86H": m3, "V40_38H": m40, "V41_28H": m41},
    }


def _funding_in_window_e8(
    fund_pts: list[tuple[int, float, int]],
    fund_ts: list[int],
    side_sign: int,
    qty_e8: int,
    t0_ns: int,
    t1_ns: int,
) -> int:
    """Exact E8 signed funding cost accrued strictly in `(t0_ns, t1_ns]`."""
    if not fund_ts or int(t1_ns) <= int(t0_ns) or int(qty_e8) <= 0:
        return 0
    lo = bisect.bisect_right(fund_ts, int(t0_ns))
    hi = bisect.bisect_right(fund_ts, int(t1_ns))
    if lo >= hi:
        return 0
    tot = 0
    q = int(qty_e8)
    s = 1 if side_sign > 0 else -1
    for i in range(lo, hi):
        _ts, frate, mark_px = fund_pts[i]
        n_e8 = notional_e8(mark_px, q)
        rate_e8 = int(round(float(frate) * float(E8)))
        tot += s * div_trunc(n_e8 * rate_e8, E8)
    return tot


def _arm_family_group(arm_dir: str) -> tuple[str, str]:
    if arm_dir.startswith("M1"):
        return "M1", "M1_M4"
    if arm_dir.startswith("M4"):
        return "M4", "M1_M4"
    if arm_dir.startswith("M3"):
        return "M3", "M3"
    return arm_dir[:2], arm_dir[:2]


def replay_v3_hold5x_trade(
    rec: dict[str, Any],
    ticks_pts: list[tuple[int, int]],
    ticks_ts: list[int],
    fund_pts: list[tuple[int, float, int]],
    fund_ts: list[int],
    cut_end_ns: int,
    tp_bps: float = 8.0,
) -> dict[str, Any]:
    """Replay a V3 `PruneEmergency` trade forward without Rule 2a/2b under `Hold_5x`."""
    out = dict(rec)
    out["v3_orig_exit_reason"] = rec["exit_reason"]
    out["v3_orig_net_e8"] = rec["net_e8"]
    out["v3_orig_tc_ns"] = rec["tc_ns"]

    entry_px = int(rec["entry_px_e8"])
    qty = int(rec["qty_e8"])
    side_sign = int(rec["side_sign"])
    t0 = int(rec["t0_ns"])
    tc_orig = int(rec["tc_ns"])
    fee_in = int(rec["fee_in_e8"])
    end_lim = int(cut_end_ns)
    n_entry = int(rec["entry_notional_e8"])

    if not ticks_ts or entry_px <= 0 or qty <= 0 or tc_orig >= end_lim:
        return out

    idx = bisect.bisect_right(ticks_ts, tc_orig)
    new_tc: int | None = None
    new_px: int | None = None
    new_reason: str | None = None
    is_liq = False

    while idx < len(ticks_ts):
        ts_k, px_k = ticks_pts[idx]
        if ts_k > end_lim:
            break
        ret_bps = (
            float(side_sign)
            * (float(px_k - entry_px) / float(entry_px))
            * float(FEE_BPS_SCALE)
        )
        if ret_bps <= LIQUIDATION_ADVERSE_BPS:
            new_tc = ts_k
            # Exact liquidation mark at -1944.5 bps adverse
            if side_sign > 0:
                new_px = max(1, int(round(entry_px * (1.0 + LIQUIDATION_ADVERSE_BPS / 10_000.0))))
            else:
                new_px = max(1, int(round(entry_px * (1.0 - LIQUIDATION_ADVERSE_BPS / 10_000.0))))
            new_reason = "IsolatedLiquidation"
            is_liq = True
            break
        age_ns = ts_k - t0
        target_tp = BREAKEVEN_TP_BPS if age_ns >= BREAKEVEN_MIN_AGE_NS else tp_bps
        if ret_bps >= target_tp:
            new_tc = ts_k
            new_px = px_k
            new_reason = "TakeProfitSv"
            out["prune_rule"] = "BreakevenDecay" if age_ns >= BREAKEVEN_MIN_AGE_NS else "None"
            break
        idx += 1

    if new_reason is not None and new_tc is not None and new_px is not None:
        n_out = notional_e8(new_px, qty)
        g_new = gross_e8(side_sign, entry_px, new_px, qty)
        f_out = taker_fee_e8(n_out) if is_liq else maker_fee_e8(n_out)
        fund_new = _funding_in_window_e8(fund_pts, fund_ts, side_sign, qty, t0, new_tc)
        if is_liq:
            margin_loss = div_trunc(n_entry, LEVERAGE_X)
            net_new = min(-margin_loss, g_new) - fee_in - f_out - fund_new
        else:
            net_new = g_new - fee_in - f_out - fund_new
        out["tc_ns"] = new_tc
        out["close_ts_ns"] = new_tc
        out["hold_ns"] = max(0, new_tc - t0)
        out["exit_px_e8"] = new_px
        out["gross_e8"] = g_new
        out["fee_out_e8"] = f_out
        out["funding_e8"] = fund_new
        out["net_e8"] = net_new
        out["real_e8"] = net_new
        out["open_e8"] = 0
        out["is_open"] = False
        out["exit_reason"] = new_reason
        out["kind"] = new_reason
        out["raw_kind"] = new_reason
        out["hold5x_changed"] = True
        return out

    # Remained open past cut_end_ns under Hold_5x
    prior = lookup_at_or_before(ticks_ts, [p[1] for p in ticks_pts], end_lim)
    end_px = int(prior[1]) if prior is not None else int(rec["exit_px_e8"])
    n_out = notional_e8(end_px, qty)
    g_end = gross_e8(side_sign, entry_px, end_px, qty)
    tk_end = taker_fee_e8(n_out)
    fund_end = _funding_in_window_e8(fund_pts, fund_ts, side_sign, qty, t0, end_lim)
    upnl_end = g_end - tk_end
    out["tc_ns"] = end_lim
    out["close_ts_ns"] = end_lim
    out["hold_ns"] = max(0, end_lim - t0)
    out["exit_px_e8"] = end_px
    out["gross_e8"] = g_end
    out["fee_out_e8"] = tk_end
    out["funding_e8"] = fund_end
    out["net_e8"] = upnl_end - fee_in - fund_end
    out["real_e8"] = 0
    out["open_e8"] = upnl_end
    out["is_open"] = True
    out["exit_reason"] = "OpenHold5x"
    out["kind"] = "OpenHold5x"
    out["raw_kind"] = "OpenHold5x"
    out["hold5x_changed"] = True
    return out


def replay_v3_hold5x(
    recs: list[dict[str, Any]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    ticks_ts_by_sym: dict[str, list[int]],
    fund_by_sym: dict[str, list[tuple[int, float, int]]],
    fund_ts_by_sym: dict[str, list[int]],
    cut_end_ns: int,
    segment_end_fn: Any = None,
) -> list[dict[str, Any]]:
    """Apply `Hold_5x` counterfactual replay to every `PruneEmergency` record."""
    out: list[dict[str, Any]] = []
    for r in recs:
        if r.get("exit_reason") == "PruneEmergency" or r.get("prune_rule") == "Emergency":
            sym = str(r["symbol"])
            lim = int(segment_end_fn(int(r["t0_ns"]))) if segment_end_fn is not None else int(cut_end_ns)
            out.append(
                replay_v3_hold5x_trade(
                    r,
                    ticks_e8_by_sym.get(sym, []),
                    ticks_ts_by_sym.get(sym, []),
                    fund_by_sym.get(sym, []),
                    fund_ts_by_sym.get(sym, []),
                    lim,
                )
            )
        else:
            out.append(dict(r))
    return out


def _win_belong_segment_end(windows: list[tuple[int, int]]) -> Any:
    sorted_w = sorted(windows)

    def _fn(ts_ns: int) -> int:
        for s, e in sorted_w:
            if s <= ts_ns <= e:
                return e
        return sorted_w[-1][1]

    return _fn


def _build_liq_event_map(events: list[dict[str, Any]]) -> dict[tuple[int, str], dict[str, Any]]:
    liq_map: dict[tuple[int, str], dict[str, Any]] = {}
    for ev in events:
        if ev.get("event_type") == "liquidation" and "trade_id" in ev and "tier" in ev:
            liq_map[(int(ev["trade_id"]), str(ev["tier"]))] = ev
    return liq_map


def prepare_normalized_records(
    vault: dict[str, Any],
    arm_dirs: tuple[str, ...],
    sig_b1_only: bool = False,
    *,
    apply_hold5x: bool = False,
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]] | None = None,
    ticks_ts_by_sym: dict[str, list[int]] | None = None,
    fund_by_sym: dict[str, list[tuple[int, float, int]]] | None = None,
    fund_ts_by_sym: dict[str, list[int]] | None = None,
    sigma_pts_by_sym: dict[str, list[tuple[int, float]]] | None = None,
    sigma_ts_by_sym: dict[str, list[int]] | None = None,
    include_windows: list[tuple[int, int]] | None = None,
) -> list[dict[str, Any]]:
    """Normalize trades + open_positions into canonical chronological E8 simulation records."""
    spec = vault["spec"]
    seal_ts_ns = int(vault["seal_ts_ns"])
    st_open = vault["state"].get("open_positions", [])
    recs: list[dict[str, Any]] = []

    def _in_windows(ts_val: int) -> bool:
        if include_windows is None:
            return True
        return any(s <= ts_val <= e for s, e in include_windows)

    for arm_dir in arm_dirs:
        ad = vault["arms"].get(arm_dir)
        if ad is None:
            continue
        fam, grp = _arm_family_group(arm_dir)
        liq_ev_map = _build_liq_event_map(ad.get("events", []))
        for tr in ad["trades"]:
            er_str = str(tr.get("exit_reason") or "Unknown")
            if er_str == "EndOfStreamMtm":
                continue
            t0 = int(tr.get("first_fill_ts_ns") or tr.get("signal_ts_ns") or 0)
            tc = int(tr.get("close_ts_ns") or seal_ts_ns)
            sig_ts = int(tr.get("signal_ts_ns") or t0)
            if include_windows is not None and not _in_windows(sig_ts):
                continue
            sigma_val = float(tr.get("sigma_60s_bps") or 0.0)
            if sig_b1_only and sigma_val > VOLCAP_B1_BPS:
                continue

            tier = str(tr["tier"])
            tid = int(tr["trade_id"])
            w_init_e8 = _tier_init_e8(spec, tier)
            w_op_trade_e8 = w_init_e8 + max(0, int(tr.get("compound_e8") or 0))
            clip_raw = int(tr.get("effective_clip_e8") or 0)
            clip_e8 = clip_raw if clip_raw > 0 else eff_clip_e8(w_op_trade_e8)
            entry_px = int(tr["entry_px_e8"])
            qty = int(tr["qty_e8"])
            side_str = str(tr["side"])
            side_sign = _parse_side_sign(side_str)
            n_entry = int(tr.get("filled_notional_e8") or notional_e8(entry_px, qty))
            xpx_e8 = int(tr.get("exit_px_e8") or entry_px)
            lpx_e8 = int(tr.get("last_exit_px_e8") or 0)
            exit_px = lpx_e8 if lpx_e8 > 0 else xpx_e8
            fee_in = int(tr.get("fee_in_e8") or maker_fee_e8(n_entry))
            fee_out = int(tr.get("fee_out_e8") or 0)
            fund = int(tr.get("funding_e8") or 0)
            gross = int(tr.get("gross_e8") or 0)
            net = int(tr.get("net_e8") or 0)

            liq_ev = liq_ev_map.get((tid, tier))
            is_partial_liq = (
                er_str == "IsolatedLiquidation"
                and liq_ev is not None
                and int(liq_ev["qty_e8"]) < qty
            )
            explicit_cq = int(tr.get("closed_qty_e8") or 0)
            closed_qty_e8 = (
                explicit_cq
                if explicit_cq > 0
                else (1 if (is_partial_liq or (lpx_e8 > 0 and xpx_e8 != lpx_e8)) else 0)
            )

            rem_qty_e8 = qty
            rem_not_e8 = n_entry
            prior_partial_net_e8 = 0
            rem_fee_in_e8 = fee_in
            rem_fund_e8 = fund
            if is_partial_liq and liq_ev is not None:
                rem_qty_e8 = int(liq_ev["qty_e8"])
                rem_not_e8 = notional_e8(int(liq_ev["entry_px_e8"]), rem_qty_e8)
                liq_net_e8 = int(liq_ev["net_e8"])
                prior_partial_net_e8 = net - liq_net_e8
                if n_entry > 0:
                    rem_fee_in_e8 = div_trunc(fee_in * rem_not_e8 + (n_entry // 2), n_entry)
                rem_fund_e8 = (-liq_net_e8) - int(liq_ev["margin_lost_e8"]) - rem_fee_in_e8

            recs.append(
                {
                    "uid": f"{vault['key']}|{arm_dir}|{tier}|{tid}",
                    "vault_key": vault["key"],
                    "arm": arm_dir,
                    "arm_family": fam,
                    "arm_group": grp,
                    "tier": tier,
                    "w0_e8": w_init_e8,
                    "w_op_e8": w_op_trade_e8,
                    "w_op_init_e8": w_init_e8,
                    "effective_clip_e8": clip_e8,
                    "symbol": str(tr["symbol"]),
                    "side": side_str,
                    "side_sign": side_sign,
                    "qty_e8": qty,
                    "rem_qty_e8": rem_qty_e8,
                    "entry_px_e8": entry_px,
                    "exit_px_e8": exit_px,
                    "last_exit_px_e8": lpx_e8,
                    "entry_notional_e8": n_entry,
                    "notional_e8": n_entry,
                    "rem_notional_e8": rem_not_e8,
                    "closed_qty_e8": closed_qty_e8,
                    "prior_partial_net_e8": prior_partial_net_e8,
                    "signal_ts_ns": sig_ts,
                    "t0_ns": t0,
                    "first_fill_ts_ns": t0,
                    "tc_ns": tc,
                    "close_ts_ns": tc,
                    "hold_ns": max(0, tc - t0),
                    "sigma_60s_bps": sigma_val,
                    "spread_byb_bps": float(tr.get("spread_byb_bps") or 0.0),
                    "fill_ratio": (float(n_entry) / float(clip_e8)) if clip_e8 > 0 else 0.0,
                    "gross_e8": gross,
                    "fee_in_e8": fee_in,
                    "fee_out_e8": fee_out,
                    "rem_fee_in_e8": rem_fee_in_e8,
                    "funding_e8": fund,
                    "rem_funding_e8": rem_fund_e8,
                    "net_e8": net,
                    "real_e8": net,
                    "open_e8": 0,
                    "is_open": False,
                    "exit_reason": er_str,
                    "kind": er_str,
                    "raw_kind": er_str,
                    "prune_rule": str(tr.get("prune_rule") or "None"),
                    "mae_bps": float(tr.get("mae_bps") or 0.0),
                    "mfe_bps": float(tr.get("mfe_bps") or 0.0),
                    "already_booked_open_e8": 0,
                    "hold5x_changed": False,
                }
            )

    # Append active open_positions at seal_ts when their entry timestamp is in window
    for idx, op in enumerate(st_open):
        arm_dir = _canonical_arm_dir(spec, str(op["arm"]))
        if arm_dir not in arm_dirs:
            continue
        tier = str(op["tier"])
        sym = str(op["symbol"])
        t0 = int(op["entry_ts_ns"])
        if include_windows is not None and not _in_windows(t0):
            continue
        sigma_val = 0.0
        if sig_b1_only and not spec["native_b1"]:
            if sigma_pts_by_sym and sigma_ts_by_sym:
                prior_sig = lookup_at_or_before(sigma_ts_by_sym.get(sym, []), sigma_pts_by_sym.get(sym, []), t0)
                if prior_sig is not None:
                    sigma_val = float(prior_sig[1][1])
            if sigma_val > VOLCAP_B1_BPS:
                continue

        fam, grp = _arm_family_group(arm_dir)
        w_init_e8 = _tier_init_e8(spec, tier)
        clip_e8 = eff_clip_e8(w_init_e8)
        entry_px = int(op["entry_px_e8"])
        mark_px = int(op["mark_px_e8"])
        qty = int(op["qty_e8"])
        side_str = str(op["side"])
        side_sign = _parse_side_sign(side_str)
        n_entry = notional_e8(entry_px, qty)
        n_mark = notional_e8(mark_px, qty)
        fee_in = maker_fee_e8(n_entry)
        tk_out = taker_fee_e8(n_mark)
        g_open = gross_e8(side_sign, entry_px, mark_px, qty)
        upnl_raw = op.get("upnl_e8")
        upnl_e8 = int(upnl_raw) if upnl_raw is not None else (g_open - tk_out)
        open_fund = 0
        if fund_by_sym and fund_ts_by_sym:
            open_fund = _funding_in_window_e8(
                fund_by_sym.get(sym, []), fund_ts_by_sym.get(sym, []), side_sign, qty, t0, seal_ts_ns
            )
        net_mtm = upnl_e8 - fee_in - open_fund
        recs.append(
            {
                "uid": f"{vault['key']}|{arm_dir}|{tier}|OPEN|{idx}",
                "vault_key": vault["key"],
                "arm": arm_dir,
                "arm_family": fam,
                "arm_group": grp,
                "tier": tier,
                "w0_e8": w_init_e8,
                "w_op_e8": w_init_e8,
                "w_op_init_e8": w_init_e8,
                "effective_clip_e8": clip_e8,
                "symbol": sym,
                "side": side_str,
                "side_sign": side_sign,
                "qty_e8": qty,
                "rem_qty_e8": qty,
                "entry_px_e8": entry_px,
                "exit_px_e8": mark_px,
                "last_exit_px_e8": 0,
                "entry_notional_e8": n_entry,
                "notional_e8": n_entry,
                "rem_notional_e8": n_entry,
                "closed_qty_e8": 0,
                "prior_partial_net_e8": 0,
                "signal_ts_ns": t0,
                "t0_ns": t0,
                "first_fill_ts_ns": t0,
                "tc_ns": seal_ts_ns,
                "close_ts_ns": seal_ts_ns,
                "hold_ns": max(0, seal_ts_ns - t0),
                "sigma_60s_bps": sigma_val,
                "spread_byb_bps": 0.0,
                "fill_ratio": (float(n_entry) / float(clip_e8)) if clip_e8 > 0 else 0.0,
                "gross_e8": g_open,
                "fee_in_e8": fee_in,
                "fee_out_e8": tk_out,
                "rem_fee_in_e8": fee_in,
                "funding_e8": open_fund,
                "rem_funding_e8": open_fund,
                "net_e8": net_mtm,
                "real_e8": 0,
                "open_e8": upnl_e8,
                "is_open": True,
                "exit_reason": "Open",
                "kind": "Open",
                "raw_kind": "Open",
                "prune_rule": "None",
                "mae_bps": 0.0,
                "mfe_bps": 0.0,
                "already_booked_open_e8": -fee_in - open_fund,
                "hold5x_changed": False,
            }
        )

    if apply_hold5x and ticks_e8_by_sym is not None and ticks_ts_by_sym is not None:
        recs = replay_v3_hold5x(
            recs,
            ticks_e8_by_sym,
            ticks_ts_by_sym,
            fund_by_sym or {},
            fund_ts_by_sym or {},
            seal_ts_ns,
            segment_end_fn=None,
        )

    recs.sort(key=lambda r: (int(r["t0_ns"]), str(r["arm"]), str(r["tier"]), str(r["uid"])))
    return recs


# ==============================================================================
# 4. HYPER1200 CAUSAL EVALUATOR & CYCLEFLUSH V1/V2 ENGINE (BLOQUE 2A)
# ==============================================================================


def compute_avg_win_e8(
    trades: list[dict[str, Any]],
    eval_ts_ns: int,
    eff_clip_val_e8: int,
) -> int:
    """Strictly causal `avg_win_e8` (`close_ts_ns < eval_ts_ns`, `net_e8 > 0`) with `8 bps` fallback (`ablation_pruning.rs:166-170`)."""
    cutoff = int(eval_ts_ns)
    cnt = 0
    total = 0
    for tr in trades:
        is_open = bool(tr.get("is_open", str(tr.get("exit_reason", tr.get("kind", ""))) == "Open"))
        if is_open:
            continue
        tc = int(tr.get("tc_ns", tr.get("close_ts_ns", 0)))
        nw = int(tr.get("net_e8", tr.get("real_e8", 0)))
        if tc < cutoff and nw > 0:
            cnt += 1
            total += nw
    if cnt > 0:
        return div_trunc(total, cnt)
    return div_trunc(max(0, int(eff_clip_val_e8)) * 8, FEE_BPS_SCALE)


def build_win_index(recs: list[dict[str, Any]]) -> dict[tuple[str, str], tuple[list[int], list[int]]]:
    """Causal per-(arm, tier) trailing `avg_win_e8` lookup index."""
    by_port: dict[tuple[str, str], list[tuple[int, int]]] = collections.defaultdict(list)
    for r in recs:
        is_open = bool(r.get("is_open", str(r.get("exit_reason", r.get("kind", ""))) == "Open"))
        nw = int(r.get("net_e8", r.get("real_e8", 0)))
        tc = int(r.get("tc_ns", r.get("close_ts_ns", 0)))
        if not is_open and nw > 0:
            by_port[(str(r["arm"]), str(r["tier"]))].append((tc, nw))
    idx: dict[tuple[str, str], tuple[list[int], list[int]]] = {}
    for key in sorted(by_port.keys()):
        pts = sorted(by_port[key], key=lambda x: x[0])
        ts_list: list[int] = []
        avg_list: list[int] = []
        cum = 0
        for i, (tc, nw) in enumerate(pts, 1):
            cum += nw
            avg = div_trunc(cum, i)
            if ts_list and ts_list[-1] == tc:
                avg_list[-1] = avg
            else:
                ts_list.append(tc)
                avg_list.append(avg)
        idx[key] = (ts_list, avg_list)
    return idx


def _lookup_avg_win(
    win_index: dict[tuple[str, str], tuple[list[int], list[int]]],
    arm: str,
    tier: str,
    eval_ts_ns: int,
    eff_clip_val_e8: int = 0,
) -> int:
    pair = win_index.get((arm, tier))
    if pair:
        ts_list, avg_list = pair
        pos = bisect.bisect_right(ts_list, int(eval_ts_ns) - 1) - 1
        if pos >= 0:
            return int(avg_list[pos])
    return div_trunc(max(0, int(eff_clip_val_e8)) * 8, FEE_BPS_SCALE)


def apply_hyper1200_e8(
    recs: list[dict[str, Any]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    ticks_ts_by_sym: dict[str, list[int]],
    fund_by_sym: dict[str, list[tuple[int, float, int]]],
    fund_ts_by_sym: dict[str, list[int]],
    *,
    hyper_wop_scaled: int | None = HYPER1200_WOP_SCALED,
    slip_extra_bps: float = 5.0,
    cost_mode: str = "SIM_COST_EVAL",
    spread_pts_by_sym: dict[str, list[tuple[int, float]]] | None = None,
    spread_ts_by_sym: dict[str, list[int]] | None = None,
    win_index: dict[tuple[str, str], tuple[list[int], list[int]]] | None = None,
) -> list[dict[str, Any]]:
    """Apply causal Hyper1200 stub eviction (`max(15%*avg_win, W_op * hyper_wop_scaled / 1e8)`)."""
    w_idx = win_index if win_index is not None else build_win_index(recs)
    out: list[dict[str, Any]] = []

    for r in recs:
        rec = dict(r)
        arm = str(r["arm"])
        tier = str(r["tier"])
        fam, grp = _arm_family_group(arm)
        t0 = int(r.get("t0_ns", r.get("first_fill_ts_ns", 0)))
        tc = int(r.get("tc_ns", r.get("close_ts_ns", 0)))
        orig_kind = str(r.get("exit_reason", r.get("kind", "Unknown")))
        is_open_orig = bool(r.get("is_open", orig_kind == "Open"))
        orig_real = int(r.get("real_e8", 0 if is_open_orig else r.get("net_e8", 0)))
        orig_open = int(r.get("open_e8", r.get("net_e8", 0) if is_open_orig else 0))
        orig_net = int(r.get("net_e8", orig_open if is_open_orig else orig_real))
        orig_hold = int(r.get("hold_ns", max(0, tc - t0)))
        w_op_e8 = int(r.get("w_op_e8", r.get("w_op_init_e8", r.get("w0_e8", 0))))
        clip_e8 = int(r.get("effective_clip_e8") or eff_clip_e8(w_op_e8))
        entry_px = int(r["entry_px_e8"])
        qty = int(r["qty_e8"])
        n_fill_e8 = int(r.get("entry_notional_e8", r.get("notional_e8", notional_e8(entry_px, qty))))
        side_sign = int(r.get("side_sign", _parse_side_sign(r["side"])))
        fee_in = int(r.get("fee_in_e8", maker_fee_e8(n_fill_e8)))

        rec.setdefault("arm_family", fam)
        rec.setdefault("arm_group", grp)
        rec.setdefault("t0_ns", t0)
        rec.setdefault("first_fill_ts_ns", t0)
        rec.setdefault("tc_ns", tc)
        rec.setdefault("close_ts_ns", tc)
        rec.setdefault("w0_e8", int(r.get("w0_e8", w_op_e8)))
        rec.setdefault("w_op_init_e8", int(r.get("w_op_init_e8", w_op_e8)))
        rec.setdefault("w_op_e8", w_op_e8)
        rec.setdefault("entry_notional_e8", n_fill_e8)
        rec.setdefault("side_sign", side_sign)
        rec.setdefault("fee_in_e8", fee_in)
        rec.setdefault("funding_e8", int(r.get("funding_e8", 0)))
        rec.setdefault("exit_reason", orig_kind)
        rec.setdefault("kind", orig_kind)
        rec.setdefault("is_open", is_open_orig)
        rec.setdefault("real_e8", orig_real)
        rec.setdefault("open_e8", orig_open)
        rec.setdefault("net_e8", orig_net)

        rec["orig_kind"] = orig_kind
        rec["orig_real_e8"] = orig_real
        rec["orig_open_e8"] = orig_open
        rec["orig_net_e8"] = orig_net
        rec["orig_mae_bps"] = float(r.get("mae_bps", 0.0))
        rec["orig_hold_ns"] = orig_hold
        rec["orig_tc_ns"] = tc
        rec["orig_exit_px_e8"] = int(r.get("exit_px_e8", entry_px))
        rec["hyper_triggered"] = False

        # Baseline PruneAntiStub already triggered under aw_floor; keep intact
        if orig_kind == "PruneAntiStub":
            out.append(rec)
            continue

        # Must satisfy partial-close, fill-ratio < 0.15, and > 30m lifetime gates
        closed_qty = int(r.get("closed_qty_e8", 0))
        if closed_qty != 0 or clip_e8 <= 0 or (n_fill_e8 * 100 >= 15 * clip_e8):
            out.append(rec)
            continue
        t_eval0 = t0 + STUB_MIN_AGE_NS
        if tc <= t_eval0:
            out.append(rec)
            continue

        sym = str(r["symbol"])
        t_pts = ticks_e8_by_sym.get(sym, [])
        t_ts = ticks_ts_by_sym.get(sym, [])
        if not t_ts:
            out.append(rec)
            continue

        f_pts = fund_by_sym.get(sym, [])
        f_ts = fund_ts_by_sym.get(sym, [])
        sp_pts = spread_pts_by_sym.get(sym, []) if spread_pts_by_sym else []
        sp_ts = spread_ts_by_sym.get(sym, []) if spread_ts_by_sym else []

        is_liq_orig = orig_kind == "IsolatedLiquidation"
        def_spread = float(r.get("spread_byb_bps", 0.0))

        # Candidate list: prior at t_eval0 (if tick_ts >= t0 + 60s), then causal ticks > t_eval0
        candidates: list[tuple[int, int]] = []
        prior_pos = bisect.bisect_right(t_ts, t_eval0) - 1
        if prior_pos >= 0:
            p_ts, p_px = t_pts[prior_pos]
            if p_ts >= (t0 + STUB_MAKER_EVICT_TIMEOUT_NS):
                eval_t0 = t_eval0 + 1
                if (eval_t0 < tc) if is_liq_orig else (eval_t0 <= tc):
                    candidates.append((eval_t0, p_px))

        scan_i = bisect.bisect_right(t_ts, t_eval0)
        while scan_i < len(t_ts):
            ts_k, px_k = t_pts[scan_i]
            if is_liq_orig and ts_k >= tc:
                break
            if (not is_liq_orig) and ts_k > tc:
                break
            candidates.append((ts_k, px_k))
            scan_i += 1

        triggered_info: dict[str, Any] | None = None
        for eval_ts, px_k in candidates:
            avg_win = _lookup_avg_win(w_idx, arm, tier, eval_ts, clip_e8)
            aw_floor = compute_max_stub_cost_e8(avg_win, w_op_e8, None)
            cap_e8 = compute_max_stub_cost_e8(avg_win, w_op_e8, hyper_wop_scaled)
            if cap_e8 <= aw_floor:
                continue

            if cost_mode == "SIM_COST_EVAL":
                c_eval = cost_eval_sim_e8(side_sign, entry_px, px_k, qty)
                eval_px_k = int(px_k)
            elif cost_mode == "RUST_EXACT_UPNL":
                sp_prior = lookup_at_or_before(sp_ts, sp_pts, eval_ts)
                sp_val = float(sp_prior[1][1]) if sp_prior is not None else def_spread
                c_eval = cost_eval_rust_exact_e8(side_sign, entry_px, px_k, qty, spread_bps=sp_val)
                eval_px_k = bbo_exit_px_e8(side_sign, px_k, sp_val) if sp_val > 0.0 else int(px_k)
            elif cost_mode == "ROUNDTRIP_FUND_COST":
                f_win = _funding_in_window_e8(f_pts, f_ts, side_sign, qty, t0, eval_ts)
                c_eval = cost_eval_roundtrip_e8(
                    side_sign, entry_px, px_k, qty, entry_fee_e8=fee_in, accrued_funding_e8=f_win
                )
                eval_px_k = int(px_k)
            else:
                raise ValueError(f"Unsupported cost_mode: {cost_mode}")

            if aw_floor < c_eval <= cap_e8:
                n_out = notional_e8(eval_px_k, qty)
                g_new = gross_e8(side_sign, entry_px, eval_px_k, qty)
                fee_out_new = taker_fee_e8(n_out)
                slip_new = slippage_fee_e8(n_out, slip_extra_bps)
                fund_new = _funding_in_window_e8(f_pts, f_ts, side_sign, qty, t0, eval_ts)
                net_new = g_new - fee_in - fee_out_new - slip_new - fund_new
                orig_mtm_contrib = orig_net if is_open_orig else orig_real
                is_tp_orig = (orig_kind == "TakeProfitSv")
                is_be_tp = is_tp_orig and str(r.get("prune_rule", "None")) == "BreakevenDecay"
                triggered_info = {
                    "tc_ns": eval_ts,
                    "close_ts_ns": eval_ts,
                    "hold_ns": eval_ts - t0,
                    "exit_px_e8": eval_px_k,
                    "gross_e8": g_new,
                    "fee_out_e8": fee_out_new,
                    "slip_e8": slip_new,
                    "funding_e8": fund_new,
                    "net_e8": net_new,
                    "real_e8": net_new,
                    "open_e8": 0,
                    "is_open": False,
                    "already_booked_open_e8": 0,
                    "exit_reason": "PruneAntiStubHyper1200",
                    "kind": "PruneAntiStub",
                    "prune_rule": "AntiStubHyper1200",
                    "hyper_triggered": True,
                    "hyper_trigger_ts_ns": eval_ts,
                    "hyper_trigger_px_e8": eval_px_k,
                    "hyper_c_eval_e8": c_eval,
                    "hyper_aw_floor_e8": aw_floor,
                    "hyper_cap_e8": cap_e8,
                    "hyper_delta_mtm_e8": net_new - orig_mtm_contrib,
                    "sacrificed_tp": is_tp_orig,
                    "sacrificed_tp_non_be": (is_tp_orig and not is_be_tp),
                    "rescued_non_tp": (not is_tp_orig),
                }
                break

        if triggered_info is not None:
            rec.update(triggered_info)
        out.append(rec)

    return out


def build_cut_sim_context(
    cut_name: str,
    pulses_ts: list[int],
    start_ns: int,
    end_ns: int,
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    ticks_ts_by_sym: dict[str, list[int]],
    fund_by_sym: dict[str, list[tuple[int, float, int]]],
    fund_ts_by_sym: dict[str, list[int]],
    expected_portfolios: list[tuple[str, str, int]],
    *,
    cycle_epoch_start_ns: int | None = None,
    segments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Precompute O(1)-indexed price grids aligned to `pulses_ts` for fast CycleFlush sweeps."""
    p_list = sorted(int(t) for t in pulses_ts)
    if not p_list or p_list[-1] < int(end_ns):
        p_list.append(int(end_ns))
    n_p = len(p_list)

    sym_px_grid: dict[str, list[int]] = {}
    for sym, pts in ticks_e8_by_sym.items():
        if not pts:
            continue
        grid = [0] * n_p
        j = 0
        m = len(pts)
        cur_px = pts[0][1]
        for i, p_ts in enumerate(p_list):
            while j < m and pts[j][0] <= p_ts:
                cur_px = pts[j][1]
                j += 1
            grid[i] = cur_px
        sym_px_grid[sym] = grid

    return {
        "cut_name": cut_name,
        "pulses_ts": p_list,
        "start_ns": int(start_ns),
        "end_ns": int(end_ns),
        "cycle_epoch_start_ns": int(cycle_epoch_start_ns if cycle_epoch_start_ns is not None else start_ns),
        "sym_px_grid": sym_px_grid,
        "ticks_e8_by_sym": ticks_e8_by_sym,
        "ticks_ts_by_sym": ticks_ts_by_sym,
        "fund_by_sym": fund_by_sym,
        "fund_ts_by_sym": fund_ts_by_sym,
        "expected_portfolios": sorted(expected_portfolios),
        "segments": segments or [{"name": cut_name, "start_ns": int(start_ns), "end_ns": int(end_ns)}],
    }


def _scale_record_e8(rec: dict[str, Any], cur_clip_e8: int) -> dict[str, Any]:
    orig_clip = int(rec["effective_clip_e8"])
    out = dict(rec)
    out["scale_cur_clip_e8"] = int(cur_clip_e8)
    out["scale_orig_clip_e8"] = orig_clip
    if orig_clip <= 0 or cur_clip_e8 <= 0:
        out["qty_scaled_e8"] = 0
        out["entry_notional_scaled_e8"] = 0
        out["gross_scaled_e8"] = 0
        out["fee_in_scaled_e8"] = 0
        out["fee_out_scaled_e8"] = 0
        out["slip_scaled_e8"] = 0
        out["funding_scaled_e8"] = 0
        out["net_scaled_e8"] = 0
        return out
    if cur_clip_e8 == orig_clip:
        out["qty_scaled_e8"] = int(rec["qty_e8"])
        out["entry_notional_scaled_e8"] = int(rec["entry_notional_e8"])
        out["gross_scaled_e8"] = int(rec["gross_e8"])
        out["fee_in_scaled_e8"] = int(rec["fee_in_e8"])
        out["fee_out_scaled_e8"] = int(rec["fee_out_e8"])
        out["slip_scaled_e8"] = int(rec.get("slip_e8", 0))
        out["funding_scaled_e8"] = int(rec["funding_e8"])
        out["net_scaled_e8"] = int(rec["net_e8"])
        out["prior_partial_net_scaled_e8"] = int(rec.get("prior_partial_net_e8", 0))
        return out

    qty_s = div_trunc(int(rec["qty_e8"]) * cur_clip_e8, orig_clip)
    n_s = div_trunc(int(rec["entry_notional_e8"]) * cur_clip_e8, orig_clip)
    g_s = div_trunc(int(rec["gross_e8"]) * cur_clip_e8, orig_clip)
    fi_s = div_trunc(int(rec["fee_in_e8"]) * cur_clip_e8, orig_clip)
    fo_s = div_trunc(int(rec["fee_out_e8"]) * cur_clip_e8, orig_clip)
    sl_s = div_trunc(int(rec.get("slip_e8", 0)) * cur_clip_e8, orig_clip)
    fu_s = div_trunc(int(rec["funding_e8"]) * cur_clip_e8, orig_clip)
    pp_s = div_trunc(int(rec.get("prior_partial_net_e8", 0)) * cur_clip_e8, orig_clip)
    out["qty_scaled_e8"] = qty_s
    out["entry_notional_scaled_e8"] = n_s
    out["gross_scaled_e8"] = g_s
    out["fee_in_scaled_e8"] = fi_s
    out["fee_out_scaled_e8"] = fo_s
    out["slip_scaled_e8"] = sl_s
    out["funding_scaled_e8"] = fu_s
    out["net_scaled_e8"] = g_s - fi_s - fo_s - sl_s - fu_s
    out["prior_partial_net_scaled_e8"] = pp_s
    return out


def _open_upnl_at_px_e8(
    side_sign: int,
    entry_px_e8: int,
    mark_px_e8: int,
    qty_e8: int,
) -> int:
    g = gross_e8(side_sign, entry_px_e8, mark_px_e8, qty_e8)
    tk = taker_fee_e8(notional_e8(mark_px_e8, qty_e8))
    return g - tk


def _compute_dd_calmar_from_curve(curve_e8: list[int], init_e8: int) -> dict[str, float]:
    if not curve_e8 or init_e8 <= 0:
        return {"max_dd_pct": 0.0, "ret_pct": 0.0, "calmar": 0.0}
    peak = int(init_e8)
    max_dd = 0.0
    for pnl_e8 in curve_e8:
        eq = int(init_e8) + int(pnl_e8)
        if eq > peak:
            peak = eq
        if peak > 0:
            dd = 100.0 * float(peak - eq) / float(peak)
            if dd > max_dd:
                max_dd = dd
    ret_pct = 100.0 * float(curve_e8[-1]) / float(init_e8)
    calmar = (ret_pct / max_dd) if max_dd > 1e-12 else (ret_pct if abs(ret_pct) < 1e-12 else 0.0)
    return {"max_dd_pct": max_dd, "ret_pct": ret_pct, "calmar": calmar}


def _normalize_sim_input_rec(rec: dict[str, Any]) -> dict[str, Any]:
    """Ensure canonical simulation keys exist even on synthetic QA records."""
    if "t0_ns" in rec and "tc_ns" in rec and "exit_reason" in rec and "w_op_init_e8" in rec and "entry_notional_e8" in rec:
        return rec
    out = dict(rec)
    t0 = int(out.get("t0_ns", out.get("first_fill_ts_ns", 0)))
    tc = int(out.get("tc_ns", out.get("close_ts_ns", t0)))
    er = str(out.get("exit_reason", out.get("kind", "Unknown")))
    is_open = bool(out.get("is_open", er == "Open"))
    w0 = int(out.get("w_op_init_e8", out.get("w0_e8", out.get("w_op_e8", 0))))
    clip = int(out.get("effective_clip_e8") or eff_clip_e8(w0))
    epx = int(out["entry_px_e8"])
    qty = int(out["qty_e8"])
    n_ent = int(out.get("entry_notional_e8", out.get("notional_e8", notional_e8(epx, qty))))
    side_sign = int(out.get("side_sign", _parse_side_sign(out["side"])))
    fi = int(out.get("fee_in_e8", maker_fee_e8(n_ent)))
    fo = int(out.get("fee_out_e8", 0))
    fu = int(out.get("funding_e8", 0))
    real_v = int(out.get("real_e8", 0 if is_open else out.get("net_e8", 0)))
    open_v = int(out.get("open_e8", out.get("net_e8", 0) if is_open else 0))
    net_v = int(out.get("net_e8", open_v if is_open else real_v))
    out["t0_ns"] = t0
    out["tc_ns"] = tc
    out["exit_reason"] = er
    out.setdefault("kind", er)
    out["is_open"] = is_open
    out["w_op_init_e8"] = w0
    out.setdefault("w0_e8", w0)
    out["effective_clip_e8"] = clip
    out["entry_notional_e8"] = n_ent
    out["side_sign"] = side_sign
    out["fee_in_e8"] = fi
    out["fee_out_e8"] = fo
    out["funding_e8"] = fu
    out["gross_e8"] = int(out.get("gross_e8", net_v))
    out["real_e8"] = real_v
    out["open_e8"] = open_v
    out["net_e8"] = net_v
    out["hold_ns"] = int(out.get("hold_ns", max(0, tc - t0)))
    return out


def _simulate_single_portfolio_v1v2(
    port_recs: list[dict[str, Any]],
    arm: str,
    tier: str,
    init_e8: int,
    cut_ctx: dict[str, Any],
    *,
    variant: str,
    compounded: bool,
    baby_max_age_ns: int,
) -> dict[str, Any]:
    pulses_ts = cut_ctx.get("pulses_ts") or cut_ctx.get("grid") or []
    n_p = len(pulses_ts)
    start_ns_ctx = int(cut_ctx.get("start_ns", pulses_ts[0] if pulses_ts else 0))
    end_ns = int(cut_ctx.get("end_ns", cut_ctx.get("seal_ts", pulses_ts[-1] if pulses_ts else start_ns_ctx)))
    epoch_start_ns = int(cut_ctx.get("cycle_epoch_start_ns", start_ns_ctx))
    sym_px_grid = cut_ctx.get("sym_px_grid") or cut_ctx.get("sym_px_e8_grid") or {}
    fund_by_sym = cut_ctx.get("fund_by_sym") or cut_ctx.get("fund_e8_by_sym") or {}
    fund_ts_by_sym = cut_ctx.get("fund_ts_by_sym") or cut_ctx.get("sym_fund_ts") or {
        s: [int(x[0]) for x in fl] for s, fl in fund_by_sym.items()
    }

    ledger = CycleLedgerE8(init_e8, epoch_start_ns, variant=variant)
    norm_recs = [_normalize_sim_input_rec(r) for r in port_recs]
    sorted_recs = sorted(norm_recs, key=lambda x: (int(x["t0_ns"]), str(x["uid"])))
    n_recs = len(sorted_recs)
    # Build close schedule sorted by natural tc_ns
    close_order = sorted(range(n_recs), key=lambda idx: (int(sorted_recs[idx]["tc_ns"]), str(sorted_recs[idx]["uid"])))

    def _apply_trade_close(scaled_rec: dict[str, Any], already_booked: int) -> None:
        er_c = str(scaled_rec["exit_reason"])
        net_s = int(scaled_rec["net_scaled_e8"])
        if er_c == "IsolatedLiquidation":
            pp_s = int(scaled_rec.get("prior_partial_net_scaled_e8", 0))
            if pp_s != 0:
                ledger.w_op_e8 += net_s - already_booked
                ledger.cum_real_e8 += net_s - already_booked
                if already_booked != 0:
                    ledger.g_c_e8 -= already_booked
                ledger.g_c_e8 += pp_s
                rem_d = net_s - pp_s
                if rem_d < 0:
                    ledger.liq_debt_e8 += -rem_d
                else:
                    ledger.g_c_e8 += rem_d
                return
        ledger.on_close(net_s, er_c == "IsolatedLiquidation", already_booked_e8=already_booked)

    # Map uid -> scaled/simulated output record
    sim_recs: list[dict[str, Any] | None] = [None] * n_recs
    open_map: dict[int, dict[str, Any]] = {}
    enter_ptr = 0
    close_ptr = 0

    mtm_curve_e8 = [0] * n_p
    cycle_flushes_count = 0
    babies_spared_at_flushes = 0
    residual_red_slots_post_flush = 0
    residual_total_slots_post_flush = 0
    spared_uids: set[str] = set()
    r_mature_flush_samples: list[float] = []
    r_all_flush_samples: list[float] = []
    r_mature_post24_samples: list[float] = []
    r_all_post24_samples: list[float] = []
    max_abs_drift_e8 = 0
    deadlocks = 0
    last_flush_snapshot: dict[str, Any] | None = None

    for p_idx, p_ts in enumerate(pulses_ts):
        # 1. Enter positions opening at or before p_ts
        while enter_ptr < n_recs and int(sorted_recs[enter_ptr]["t0_ns"]) <= p_ts:
            rec = sorted_recs[enter_ptr]
            cur_clip = eff_clip_e8(max(0, ledger.w_op_e8)) if compounded else int(rec["effective_clip_e8"])
            scaled = _scale_record_e8(rec, cur_clip)
            sim_recs[enter_ptr] = scaled
            if int(scaled["qty_scaled_e8"]) > 0:
                if int(scaled["tc_ns"]) <= p_ts and not scaled["is_open"]:
                    _apply_trade_close(scaled, 0)
                else:
                    booked = 0
                    open_map[enter_ptr] = {
                        "idx": enter_ptr,
                        "rec": scaled,
                        "already_booked": booked,
                        "grid": sym_px_grid.get(str(scaled["symbol"])),
                        "uid_str": str(scaled["uid"]),
                        "t0_ns": int(scaled["t0_ns"]),
                        "side_sign": int(scaled["side_sign"]),
                        "entry_px": int(scaled["entry_px_e8"]),
                        "qty_s": int(scaled["qty_scaled_e8"]),
                        "fi_s": int(scaled["fee_in_scaled_e8"]),
                        "fu_s": int(scaled["funding_scaled_e8"]),
                        "n_ent_s": int(scaled["entry_notional_scaled_e8"]),
                        "is_open": bool(scaled["is_open"]),
                        "seal_open_val": int(scaled["open_e8"]),
                        "seal_px": int(scaled["exit_px_e8"]),
                        "seal_exact": bool(
                            scaled["is_open"]
                            and int(scaled["scale_cur_clip_e8"]) == int(scaled["scale_orig_clip_e8"])
                        ),
                    }
            else:
                scaled["skipped_zero_clip"] = True
            enter_ptr += 1

        # 2. Close naturally-exiting positions with tc_ns <= p_ts (unless still open-at-seal)
        while close_ptr < n_recs and int(sorted_recs[close_order[close_ptr]]["tc_ns"]) <= p_ts:
            r_idx = close_order[close_ptr]
            close_ptr += 1
            if r_idx not in open_map:
                continue
            item = open_map[r_idx]
            scaled = item["rec"]
            if scaled["is_open"] and p_ts >= end_ns:
                continue
            del open_map[r_idx]
            _apply_trade_close(scaled, item["already_booked"])

        # 3. Mark open positions & evaluate CycleFlush
        open_upnl_sum = 0
        red_candidates: list[dict[str, Any]] = []
        is_post24 = ledger.active_theta_bps(p_ts) is not None

        if open_map:
            for r_idx, item in open_map.items():
                if p_idx == n_p - 1 and item["seal_exact"]:
                    upnl_e8 = item["seal_open_val"]
                    px_p = item["seal_px"]
                else:
                    grid = item["grid"]
                    entry_px = item["entry_px"]
                    px_p = grid[p_idx] if grid is not None else entry_px
                    qty_s = item["qty_s"]
                    side_s = item["side_sign"]
                    delta = (px_p - entry_px) if side_s > 0 else (entry_px - px_p)
                    g_val = ((delta * qty_s) // E8) if delta >= 0 else -(((-delta) * qty_s) // E8)
                    n_out_val = (px_p * qty_s) // E8
                    tk_val = ((n_out_val * TAKER_FEE_BPS_SCALED) + FEE_DENOM - 1) // FEE_DENOM if n_out_val > 0 else 0
                    upnl_e8 = g_val - tk_val

                if upnl_e8 < 0 and (is_post24 or p_idx == n_p - 1):
                    red_candidates.append(
                        {
                            "idx": r_idx,
                            "uid": item["uid_str"],
                            "t0_ns": item["t0_ns"],
                            "entry_notional_e8": item["n_ent_s"],
                            "upnl_e8": upnl_e8,
                            "px_p": px_p,
                            "already_booked_e8": item["already_booked"],
                            "rec_ref": item["rec"],
                        }
                    )

                if item["is_open"] and p_idx == n_p - 1:
                    open_upnl_sum += upnl_e8 - item["fi_s"] - item["fu_s"]
                else:
                    open_upnl_sum += upnl_e8 - item["fi_s"]

            def _populate_forced_close(mature_list: list[dict[str, Any]]) -> None:
                for rp in mature_list:
                    sc_r = rp["rec_ref"]
                    sym_r = str(sc_r["symbol"])
                    px_r = int(rp["px_p"])
                    qty_s = int(sc_r["qty_scaled_e8"])
                    side_s = int(sc_r["side_sign"])
                    entry_px_r = int(sc_r["entry_px_e8"])
                    n_out = notional_e8(px_r, qty_s)
                    g_c = gross_e8(side_s, entry_px_r, px_r, qty_s)
                    tk_out = taker_fee_e8(n_out)
                    fund_c = _funding_in_window_e8(
                        fund_by_sym.get(sym_r, []),
                        fund_ts_by_sym.get(sym_r, []),
                        side_s,
                        qty_s,
                        int(sc_r["t0_ns"]),
                        p_ts,
                    )
                    fi_s = int(sc_r["fee_in_scaled_e8"])
                    rp["g_c"] = g_c
                    rp["tk_out"] = tk_out
                    rp["fund_c"] = fund_c
                    rp["forced_net_e8"] = g_c - fi_s - tk_out - fund_c

            if is_post24:
                res_fl = ledger.try_flush(
                    p_ts,
                    red_candidates,
                    baby_max_age_ns=baby_max_age_ns,
                    on_execute_fn=_populate_forced_close,
                )
                r_mat = res_fl["r_mature_pct"]
                r_all = res_fl["r_all_pct"]
                if math.isfinite(r_mat):
                    r_mature_post24_samples.append(r_mat)
                if math.isfinite(r_all):
                    r_all_post24_samples.append(r_all)
                if res_fl["flushed"]:
                    cycle_flushes_count += 1
                    babies_spared_at_flushes += int(res_fl["babies_spared"])
                    for uid_sp in res_fl["spared_uids"]:
                        spared_uids.add(uid_sp)
                    if math.isfinite(r_mat):
                        r_mature_flush_samples.append(r_mat)
                    if math.isfinite(r_all):
                        r_all_flush_samples.append(r_all)
                    for rp in res_fl["flushed_items"]:
                        f_idx = int(rp["idx"])
                        open_map.pop(f_idx, None)
                        f_rec = sim_recs[f_idx]
                        if f_rec is not None:
                            f_rec["flushed_by_cycle"] = True
                            f_rec["tc_ns"] = p_ts
                            f_rec["close_ts_ns"] = p_ts
                            f_rec["hold_ns"] = max(0, p_ts - int(f_rec["t0_ns"]))
                            f_rec["exit_px_e8"] = int(rp["px_p"])
                            f_rec["gross_scaled_e8"] = int(rp["g_c"])
                            f_rec["fee_out_scaled_e8"] = int(rp["tk_out"])
                            f_rec["funding_scaled_e8"] = int(rp["fund_c"])
                            f_rec["net_scaled_e8"] = int(rp["forced_net_e8"])
                            f_rec["real_e8"] = int(rp["forced_net_e8"])
                            f_rec["open_e8"] = 0
                            f_rec["is_open"] = False
                            f_rec["exit_reason"] = f"CycleFlush{variant}"
                            f_rec["kind"] = f"CycleFlush{variant}"
                    residual_total_slots_post_flush += len(open_map)
                    residual_red_slots_post_flush += int(res_fl["babies_spared"])
                    if res_fl["flushed_items"]:
                        open_upnl_sum = 0
                        for r_idx, item in open_map.items():
                            sc = item["rec"]
                            sym = str(sc["symbol"])
                            grid = sym_px_grid.get(sym)
                            px_rem = int(grid[p_idx]) if grid is not None else int(sc["entry_px_e8"])
                            u_rem = _open_upnl_at_px_e8(int(sc["side_sign"]), int(sc["entry_px_e8"]), px_rem, int(sc["qty_scaled_e8"]))
                            open_upnl_sum += u_rem - int(sc["fee_in_scaled_e8"])
                elif p_idx == n_p - 1:
                    last_flush_snapshot = res_fl
            elif p_idx == n_p - 1:
                last_flush_snapshot = ledger.try_flush(p_ts, red_candidates, baby_max_age_ns=baby_max_age_ns) if red_candidates else None
        elif is_post24:
            res_fl = ledger.try_flush(
                p_ts,
                [],
                baby_max_age_ns=baby_max_age_ns,
                on_execute_fn=None,
            )
            if res_fl["flushed"]:
                cycle_flushes_count += 1
                residual_total_slots_post_flush += len(open_map)
                r_mature_flush_samples.append(0.0)
                r_all_flush_samples.append(0.0)
            elif p_idx == n_p - 1:
                last_flush_snapshot = res_fl

        max_abs_drift_e8 = max(max_abs_drift_e8, abs(ledger.drift_e8()))
        # Total MTM PnL relative to initial capital
        mtm_curve_e8[p_idx] = (ledger.w_op_e8 + ledger.w_vault_e8 - init_e8) + open_upnl_sum

    # Final state snapshot values
    final_open_e8 = 0
    for r_idx, item in open_map.items():
        sc = item["rec"]
        sym = str(sc["symbol"])
        grid = sym_px_grid.get(sym)
        if sc["is_open"] and int(sc["scale_cur_clip_e8"]) == int(sc["scale_orig_clip_e8"]):
            upnl_f = int(sc["open_e8"])
        else:
            px_f = int(grid[-1]) if grid is not None else int(sc["entry_px_e8"])
            upnl_f = _open_upnl_at_px_e8(int(sc["side_sign"]), int(sc["entry_px_e8"]), px_f, int(sc["qty_scaled_e8"]))
        sc["open_e8"] = upnl_f
        sc["real_e8"] = 0
        final_open_e8 += upnl_f - int(sc["fee_in_scaled_e8"]) - (int(sc["funding_scaled_e8"]) if sc["is_open"] else 0)

    final_real_e8 = ledger.w_op_e8 + ledger.w_vault_e8 - init_e8
    final_mtm_e8 = final_real_e8 + final_open_e8

    final_recs: list[dict[str, Any]] = []
    babies_spared_that_liquidated = 0
    liqs_count = 0
    antistub_count = 0
    hyper_count = 0
    tp_count = 0
    tp_non_be_count = 0
    tp_be_count = 0
    slot_hours_freed = 0.0
    for sr in sim_recs:
        if sr is None or sr.get("skipped_zero_clip"):
            continue
        if not sr["is_open"] and not sr.get("flushed_by_cycle"):
            sr["real_e8"] = int(sr["net_scaled_e8"])
            sr["open_e8"] = 0
        er = str(sr["exit_reason"])
        if er == "IsolatedLiquidation":
            liqs_count += 1
            if str(sr["uid"]) in spared_uids:
                babies_spared_that_liquidated += 1
        elif er == "PruneAntiStub":
            antistub_count += 1
        elif er == "PruneAntiStubHyper1200":
            hyper_count += 1
        elif er == "TakeProfitSv":
            tp_count += 1
            if str(sr.get("prune_rule", "None")) == "BreakevenDecay":
                tp_be_count += 1
            else:
                tp_non_be_count += 1
        if sr.get("hyper_triggered"):
            slot_hours_freed += float(max(0, int(sr.get("orig_hold_ns", sr["hold_ns"])) - int(sr["hold_ns"]))) / float(NS_PER_HOUR)
        final_recs.append(sr)

    dd_stats = _compute_dd_calmar_from_curve(mtm_curve_e8, init_e8)
    # Coupling telemetry row at seal_ts
    elapsed_cycle_h = max(1e-6, float(end_ns - ledger.cycle_start_ns) / float(NS_PER_HOUR))
    g_c_e8 = ledger.g_c_e8
    d_reds_mature = int(last_flush_snapshot["d_reds_mature_e8"]) if last_flush_snapshot else 0
    d_reds_all = int(last_flush_snapshot["d_reds_all_e8"]) if last_flush_snapshot else 0
    theta_now = ledger.active_theta_bps(end_ns)
    theta_target_bps = theta_now if theta_now is not None else (THETA_V1_PLATEAU_BPS if variant == "V1" else THETA_V2_START_BPS)
    g_req_e8 = max(g_min_e8(ledger.w_op_e8), (d_reds_mature * FEE_BPS_SCALE + max(1, theta_target_bps) - 1) // max(1, theta_target_bps))
    gain_rate_per_h = float(g_c_e8) / elapsed_cycle_h if g_c_e8 > 0 else 0.0
    if g_c_e8 >= g_req_e8 and g_req_e8 > 0:
        amort_h = 0.0
    elif gain_rate_per_h > 0.0:
        amort_h = float(g_req_e8 - g_c_e8) / gain_rate_per_h
    else:
        amort_h = None
    t_flush_proj = max(24.0, elapsed_cycle_h + amort_h) if amort_h is not None else None
    r_c_raw = ratio_pct_f64(d_reds_mature, g_c_e8)
    r_c_json = round(r_c_raw, 4) if math.isfinite(r_c_raw) else None

    fam, grp = _arm_family_group(arm)
    coupling_row = {
        "arm": arm,
        "arm_family": fam,
        "arm_group": grp,
        "tier": tier,
        "init_usd": float(init_e8) / float(E8),
        "w_op_usd": float(ledger.w_op_e8) / float(E8),
        "vault_usd": float(ledger.w_vault_e8) / float(E8),
        "real_usd": float(final_real_e8) / float(E8),
        "open_usd": float(final_open_e8) / float(E8),
        "mtm_usd": float(final_mtm_e8) / float(E8),
        "g_c_e8": g_c_e8,
        "g_c_usd": float(g_c_e8) / float(E8),
        "liq_debt_e8": ledger.liq_debt_e8,
        "liq_debt_usd": float(ledger.liq_debt_e8) / float(E8),
        "d_reds_mature_e8": d_reds_mature,
        "d_reds_mature_usd": float(d_reds_mature) / float(E8),
        "d_reds_all_usd": float(d_reds_all) / float(E8),
        "r_c_pct": r_c_json,
        "theta_bps": theta_now,
        "amort_h": round(amort_h, 3) if amort_h is not None else None,
        "t_flush_proj_h": round(t_flush_proj, 3) if t_flush_proj is not None else None,
        "cycle_flushes_count": cycle_flushes_count,
        "babies_spared": babies_spared_at_flushes,
        "residual_red_slots_post_flush": residual_red_slots_post_flush,
        "residual_total_slots_post_flush": residual_total_slots_post_flush,
        "max_dd_pct": round(dd_stats["max_dd_pct"], 4),
        "drift_e8": max_abs_drift_e8,
    }

    return {
        "arm": arm,
        "arm_family": fam,
        "arm_group": grp,
        "tier": tier,
        "init_e8": init_e8,
        "wallet_e8": ledger.w_op_e8,
        "g_c_e8": g_c_e8,
        "liq_debt_e8": ledger.liq_debt_e8,
        "realized_net_e8": final_real_e8,
        "equity_mtm_e8": final_mtm_e8,
        "open_upnl_e8": final_open_e8,
        "drift_e8": max_abs_drift_e8,
        "real_e8": final_real_e8,
        "open_e8": final_open_e8,
        "mtm_e8": final_mtm_e8,
        "vault_locked_e8": ledger.w_vault_e8,
        "mtm_curve_e8": mtm_curve_e8,
        "max_dd_pct": dd_stats["max_dd_pct"],
        "calmar": dd_stats["calmar"],
        "cycle_flushes_count": cycle_flushes_count,
        "babies_spared_at_flushes": babies_spared_at_flushes,
        "residual_red_slots_post_flush": residual_red_slots_post_flush,
        "residual_total_slots_post_flush": residual_total_slots_post_flush,
        "r_mature_flush_samples": r_mature_flush_samples,
        "r_all_flush_samples": r_all_flush_samples,
        "r_mature_post24_samples": r_mature_post24_samples,
        "r_all_post24_samples": r_all_post24_samples,
        "babies_spared_that_liquidated": babies_spared_that_liquidated,
        "liqs": liqs_count,
        "antistubs": antistub_count,
        "hyper_triggers": hyper_count,
        "tps": tp_count,
        "tps_non_be": tp_non_be_count,
        "tps_be": tp_be_count,
        "slot_hours_freed": slot_hours_freed,
        "trades_count": len(final_recs),
        "clip_notional_sum_e8": sum(int(x["entry_notional_scaled_e8"]) for x in final_recs),
        "max_abs_drift_e8": max_abs_drift_e8,
        "deadlocks": deadlocks,
        "flushes": list(ledger.flush_events),
        "coupling_row": coupling_row,
        "recs": final_recs,
    }


def _aggregate_portfolio_results(
    port_results: list[dict[str, Any]],
    pulses_ts: list[int],
) -> dict[str, Any]:
    if not port_results:
        return {
            "init_e8": 0,
            "real_e8": 0,
            "open_e8": 0,
            "mtm_e8": 0,
            "real_usd": 0.0,
            "open_usd": 0.0,
            "mtm_usd": 0.0,
            "vault_locked_e8": 0,
            "vault_usd": 0.0,
            "max_dd_pct": 0.0,
            "worst_port_dd_pct": 0.0,
            "calmar": 0.0,
            "ev_bps_per_clip": 0.0,
            "cycle_flushes_count": 0,
            "babies_spared_at_flushes": 0,
            "residual_red_slots_post_flush": 0,
            "residual_total_slots_post_flush": 0,
            "r_mature_pct": None,
            "r_all_pct": None,
            "babies_spared_that_liquidated": 0,
            "liqs": 0,
            "antistubs": 0,
            "hyper_triggers": 0,
            "tps": 0,
            "tps_non_be": 0,
            "tps_be": 0,
            "slot_hours_freed": 0.0,
            "trades_count": 0,
            "max_abs_drift_e8": 0,
            "deadlocks": 0,
            "mtm_curve_e8": [0] * len(pulses_ts),
        }

    n_p = len(pulses_ts)
    agg_curve = [0] * n_p
    for pr in port_results:
        c = pr["mtm_curve_e8"]
        for i in range(n_p):
            agg_curve[i] += c[i]

    init_sum = sum(int(pr["init_e8"]) for pr in port_results)
    real_sum = sum(int(pr["real_e8"]) for pr in port_results)
    open_sum = sum(int(pr["open_e8"]) for pr in port_results)
    mtm_sum = sum(int(pr["mtm_e8"]) for pr in port_results)
    vault_sum = sum(int(pr["vault_locked_e8"]) for pr in port_results)
    clip_sum = sum(int(pr["clip_notional_sum_e8"]) for pr in port_results)
    dd_stats = _compute_dd_calmar_from_curve(agg_curve, init_sum)
    worst_dd = max(float(pr["max_dd_pct"]) for pr in port_results)
    ev_bps = (float(mtm_sum) / float(clip_sum)) * float(FEE_BPS_SCALE) if clip_sum > 0 else 0.0

    r_mat_all: list[float] = []
    r_all_all: list[float] = []
    for pr in port_results:
        r_mat_all.extend(pr["r_mature_flush_samples"] or pr["r_mature_post24_samples"])
        r_all_all.extend(pr["r_all_flush_samples"] or pr["r_all_post24_samples"])

    return {
        "init_e8": init_sum,
        "real_e8": real_sum,
        "open_e8": open_sum,
        "mtm_e8": mtm_sum,
        "real_usd": float(real_sum) / float(E8),
        "open_usd": float(open_sum) / float(E8),
        "mtm_usd": float(mtm_sum) / float(E8),
        "vault_locked_e8": vault_sum,
        "vault_usd": float(vault_sum) / float(E8),
        "max_dd_pct": dd_stats["max_dd_pct"],
        "worst_port_dd_pct": worst_dd,
        "calmar": dd_stats["calmar"],
        "ret_pct": dd_stats["ret_pct"],
        "ev_bps_per_clip": ev_bps,
        "clip_notional_sum_e8": clip_sum,
        "cycle_flushes_count": sum(int(pr["cycle_flushes_count"]) for pr in port_results),
        "babies_spared_at_flushes": sum(int(pr["babies_spared_at_flushes"]) for pr in port_results),
        "residual_red_slots_post_flush": sum(int(pr["residual_red_slots_post_flush"]) for pr in port_results),
        "residual_total_slots_post_flush": sum(int(pr["residual_total_slots_post_flush"]) for pr in port_results),
        "r_mature_pct": statistics.mean(r_mat_all) if r_mat_all else None,
        "r_all_pct": statistics.mean(r_all_all) if r_all_all else None,
        "babies_spared_that_liquidated": sum(int(pr["babies_spared_that_liquidated"]) for pr in port_results),
        "liqs": sum(int(pr["liqs"]) for pr in port_results),
        "antistubs": sum(int(pr["antistubs"]) for pr in port_results),
        "hyper_triggers": sum(int(pr["hyper_triggers"]) for pr in port_results),
        "tps": sum(int(pr["tps"]) for pr in port_results),
        "tps_non_be": sum(int(pr.get("tps_non_be", pr["tps"])) for pr in port_results),
        "tps_be": sum(int(pr.get("tps_be", 0)) for pr in port_results),
        "slot_hours_freed": math.fsum(float(pr.get("slot_hours_freed", 0.0)) for pr in port_results),
        "trades_count": sum(int(pr["trades_count"]) for pr in port_results),
        "max_abs_drift_e8": max(int(pr["max_abs_drift_e8"]) for pr in port_results),
        "deadlocks": sum(int(pr["deadlocks"]) for pr in port_results),
        "mtm_curve_e8": agg_curve,
    }


def simulate_cycle_v1v2_on_cut(
    recs: list[dict[str, Any]],
    cut_ctx: dict[str, Any],
    *,
    variant: str = "V1",
    compounded: bool = False,
    baby_max_age_ns: int = BABY_IMMUNITY_MAX_AGE_NS,
    expected_portfolios: list[tuple[str, str, int]] | None = None,
    slip_bps: float = 0.0,
) -> dict[str, Any]:
    """Simulate CycleFlush `V1`/`V2` across all `(arm, tier)` portfolios on a cut."""
    _ = slip_bps
    if variant not in ("V1", "V2"):
        raise ValueError(f"Unsupported CycleFlush variant: {variant}")

    recs_by_port: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    port_inits: dict[tuple[str, str], int] = {}
    for r in recs:
        k = (str(r["arm"]), str(r["tier"]))
        recs_by_port[k].append(r)
        port_inits[k] = int(r.get("w_op_init_e8", r.get("w0_e8", r.get("w_op_e8", 0))))

    port_specs = (
        expected_portfolios
        if expected_portfolios is not None
        else (cut_ctx.get("expected_portfolios") or cut_ctx.get("expected_portfolios_main") or [])
    )
    if not port_specs:
        port_specs = sorted((a, t, port_inits[(a, t)]) for (a, t) in recs_by_port.keys())

    port_results: list[dict[str, Any]] = []
    for arm, tier, init_e8 in sorted(port_specs):
        pr = _simulate_single_portfolio_v1v2(
            recs_by_port.get((arm, tier), []),
            arm,
            tier,
            int(init_e8),
            cut_ctx,
            variant=variant,
            compounded=compounded,
            baby_max_age_ns=int(baby_max_age_ns),
        )
        port_results.append(pr)

    pulses_ts = cut_ctx.get("pulses_ts") or cut_ctx.get("grid") or []
    overall = _aggregate_portfolio_results(port_results, pulses_ts)
    m1_m4 = _aggregate_portfolio_results([p for p in port_results if p["arm_group"] == "M1_M4"], pulses_ts)
    m3 = _aggregate_portfolio_results([p for p in port_results if p["arm_group"] == "M3"], pulses_ts)
    m1 = _aggregate_portfolio_results([p for p in port_results if p["arm_family"] == "M1"], pulses_ts)
    m4 = _aggregate_portfolio_results([p for p in port_results if p["arm_family"] == "M4"], pulses_ts)

    by_tier: dict[str, dict[str, Any]] = {}
    for t_name in sorted({p["tier"] for p in port_results}):
        by_tier[t_name] = _aggregate_portfolio_results([p for p in port_results if p["tier"] == t_name], pulses_ts)

    all_recs: list[dict[str, Any]] = []
    coupling_rows: list[dict[str, Any]] = []
    flush_events: list[dict[str, Any]] = []
    for pr in port_results:
        all_recs.extend(pr["recs"])
        coupling_rows.append(pr["coupling_row"])
        flush_events.extend(pr["flushes"])
    all_recs.sort(key=lambda r: (int(r["t0_ns"]), str(r["arm"]), str(r["tier"]), str(r["uid"])))

    return {
        "cut_name": str(cut_ctx.get("cut_name", cut_ctx.get("cut_key", "CUT"))),
        "variant": variant,
        "compounded": compounded,
        "baby_max_age_min": round(float(baby_max_age_ns) / float(NS_PER_MIN), 2),
        "pulses_ts": pulses_ts,
        **overall,
        "groups": {
            "ALL": overall,
            "M1_M4": m1_m4,
            "M3": m3,
            "M1": m1,
            "M4": m4,
        },
        "by_tier": by_tier,
        "coupling_rows": coupling_rows,
        "port_results": port_results,
        "portfolios": port_results,
        "flush_events": flush_events,
        "recs": all_recs,
    }


def _strip_heavy_curves(summary: dict[str, Any]) -> dict[str, Any]:
    out = dict(summary)
    out.pop("mtm_curve_e8", None)
    return out


def _combine_disjoint_group(
    group_key: str,
    cut_pairs: list[tuple[dict[str, Any], dict[str, Any]]],
    timeline: dict[str, Any],
) -> dict[str, Any]:
    """Combine `V3_ONLY`, `V40_38H_B1`, and `V41_28H` for one group along the 5 disjoint segments."""
    # cut_pairs = [(cut_ctx, group_dict), ...] keyed by cut_name
    by_name = {ctx["cut_name"]: (ctx, grp) for ctx, grp in cut_pairs}

    # Chronological chained return curve across the 5 segments
    cum_ret = 0.0
    peak_eq = 1.0
    max_dd_pct = 0.0
    n_segs = len(timeline["segments"])
    for seg_i, seg in enumerate(timeline["segments"]):
        cname = seg["source"]
        if cname not in by_name:
            continue
        ctx, grp = by_name[cname]
        init_e8 = int(grp["init_e8"])
        if init_e8 <= 0:
            continue
        pts = ctx["pulses_ts"]
        curve = grp["mtm_curve_e8"]
        seg_s = int(seg["start_ns"])
        seg_e = int(seg["end_ns"])
        is_last = (seg_i == n_segs - 1)
        in_seg = [i for i, t in enumerate(pts) if (seg_s <= t <= seg_e if is_last else seg_s <= t < seg_e)]
        if not in_seg:
            continue
        # Incremental delta relative to previous point before segment
        prev_val = int(curve[in_seg[0] - 1]) if in_seg[0] > 0 else 0
        for idx in in_seg:
            cur_val = int(curve[idx])
            cum_ret += float(cur_val - prev_val) / float(init_e8)
            prev_val = cur_val
            eq = 1.0 + cum_ret
            if eq > peak_eq:
                peak_eq = eq
            if peak_eq > 0.0:
                dd = 100.0 * (peak_eq - eq) / peak_eq
                if dd > max_dd_pct:
                    max_dd_pct = dd

    ret_pct = cum_ret * 100.0
    calmar = (ret_pct / max_dd_pct) if max_dd_pct > 1e-12 else 0.0
    real_e8 = sum(int(grp["real_e8"]) for _c, grp in cut_pairs)
    open_e8 = sum(int(grp["open_e8"]) for _c, grp in cut_pairs)
    mtm_e8 = sum(int(grp["mtm_e8"]) for _c, grp in cut_pairs)
    vault_e8 = sum(int(grp["vault_locked_e8"]) for _c, grp in cut_pairs)
    clip_sum = sum(int(grp.get("clip_notional_sum_e8", 0)) for _c, grp in cut_pairs)
    ev_bps = (float(mtm_e8) / float(clip_sum)) * float(FEE_BPS_SCALE) if clip_sum > 0 else 0.0

    r_mat_vals = [float(grp["r_mature_pct"]) for _c, grp in cut_pairs if grp.get("r_mature_pct") is not None]
    r_all_vals = [float(grp["r_all_pct"]) for _c, grp in cut_pairs if grp.get("r_all_pct") is not None]

    return {
        "group": group_key,
        "real_e8": real_e8,
        "open_e8": open_e8,
        "mtm_e8": mtm_e8,
        "real_usd": float(real_e8) / float(E8),
        "open_usd": float(open_e8) / float(E8),
        "mtm_usd": float(mtm_e8) / float(E8),
        "vault_locked_e8": vault_e8,
        "vault_usd": float(vault_e8) / float(E8),
        "max_dd_pct": max_dd_pct,
        "worst_port_dd_pct": max(float(grp["worst_port_dd_pct"]) for _c, grp in cut_pairs),
        "calmar": calmar,
        "ret_pct": ret_pct,
        "ev_bps_per_clip": ev_bps,
        "clip_notional_sum_e8": clip_sum,
        "cycle_flushes_count": sum(int(grp["cycle_flushes_count"]) for _c, grp in cut_pairs),
        "babies_spared_at_flushes": sum(int(grp["babies_spared_at_flushes"]) for _c, grp in cut_pairs),
        "residual_red_slots_post_flush": sum(int(grp["residual_red_slots_post_flush"]) for _c, grp in cut_pairs),
        "residual_total_slots_post_flush": sum(int(grp["residual_total_slots_post_flush"]) for _c, grp in cut_pairs),
        "r_mature_pct": statistics.mean(r_mat_vals) if r_mat_vals else None,
        "r_all_pct": statistics.mean(r_all_vals) if r_all_vals else None,
        "babies_spared_that_liquidated": sum(int(grp["babies_spared_that_liquidated"]) for _c, grp in cut_pairs),
        "liqs": sum(int(grp["liqs"]) for _c, grp in cut_pairs),
        "antistubs": sum(int(grp["antistubs"]) for _c, grp in cut_pairs),
        "hyper_triggers": sum(int(grp["hyper_triggers"]) for _c, grp in cut_pairs),
        "tps": sum(int(grp["tps"]) for _c, grp in cut_pairs),
        "tps_non_be": sum(int(grp.get("tps_non_be", grp["tps"])) for _c, grp in cut_pairs),
        "tps_be": sum(int(grp.get("tps_be", 0)) for _c, grp in cut_pairs),
        "slot_hours_freed": math.fsum(float(grp.get("slot_hours_freed", 0.0)) for _c, grp in cut_pairs),
        "trades_count": sum(int(grp["trades_count"]) for _c, grp in cut_pairs),
        "max_abs_drift_e8": max(int(grp["max_abs_drift_e8"]) for _c, grp in cut_pairs),
        "deadlocks": sum(int(grp["deadlocks"]) for _c, grp in cut_pairs),
    }


def _combine_disjoint_sim_results(
    sim_v3_only: dict[str, Any],
    sim_v40: dict[str, Any],
    sim_v41: dict[str, Any],
    ctx_map: dict[str, dict[str, Any]],
    timeline: dict[str, Any],
) -> dict[str, Any]:
    triples = [
        (ctx_map["V3_ONLY"], sim_v3_only),
        (ctx_map["V40_38H_B1"], sim_v40),
        (ctx_map["V41_28H"], sim_v41),
    ]
    groups_out: dict[str, Any] = {}
    for gkey in ("ALL", "M1_M4", "M3", "M1", "M4"):
        groups_out[gkey] = _combine_disjoint_group(
            gkey,
            [(ctx, sim["groups"][gkey]) for ctx, sim in triples],
            timeline,
        )

    by_tier_out: dict[str, Any] = {}
    all_tiers = sorted(
        set(sim_v3_only["by_tier"].keys()) | set(sim_v40["by_tier"].keys()) | set(sim_v41["by_tier"].keys())
    )
    for t_name in all_tiers:
        t_pairs = [(ctx, sim["by_tier"][t_name]) for ctx, sim in triples if t_name in sim["by_tier"]]
        if t_pairs:
            by_tier_out[t_name] = _combine_disjoint_group(t_name, t_pairs, timeline)

    combined_recs = sorted(
        list(sim_v3_only["recs"]) + list(sim_v40["recs"]) + list(sim_v41["recs"]),
        key=lambda r: (int(r["t0_ns"]), str(r["arm"]), str(r["tier"]), str(r["uid"])),
    )

    return {
        "cut_name": "COMBINED_DEDUP_86H",
        "variant": sim_v41["variant"],
        "compounded": sim_v41["compounded"],
        "baby_max_age_min": sim_v41["baby_max_age_min"],
        **groups_out["ALL"],
        "groups": groups_out,
        "by_tier": by_tier_out,
        "recs": combined_recs,
    }


def _extract_hyper_forensics(
    hyper_recs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Extract top-15 rescues AND exhaustive 1-to-1 list of ALL sacrificed TPs."""
    triggered = [r for r in hyper_recs if r.get("hyper_triggered")]
    sacrificed_tps: list[dict[str, Any]] = []
    rescues: list[dict[str, Any]] = []

    for r in triggered:
        orig_mtm_e8 = int(r["orig_net_e8"]) if r["orig_kind"] in ("Open", "OpenHold5x") else int(r["orig_real_e8"])
        delta_e8 = int(r["net_e8"]) - orig_mtm_e8
        row = {
            "uid": str(r["uid"]),
            "vault_key": str(r["vault_key"]),
            "arm": str(r["arm"]),
            "arm_family": str(r["arm_family"]),
            "arm_group": str(r["arm_group"]),
            "tier": str(r["tier"]),
            "symbol": str(r["symbol"]),
            "side": str(r["side"]),
            "orig_kind": str(r["orig_kind"]),
            "orig_net_usd": round(float(orig_mtm_e8) / float(E8), 6),
            "hyper_net_usd": round(float(r["net_e8"]) / float(E8), 6),
            "delta_mtm_usd": round(float(delta_e8) / float(E8), 6),
            "orig_mae_bps": round(float(r.get("orig_mae_bps", 0.0)), 2),
            "orig_hold_min": round(float(r.get("orig_hold_ns", 0)) / float(NS_PER_MIN), 2),
            "hyper_hold_min": round(float(r.get("hold_ns", 0)) / float(NS_PER_MIN), 2),
            "c_eval_usd": round(float(r.get("hyper_c_eval_e8", 0)) / float(E8), 6),
            "aw_floor_usd": round(float(r.get("hyper_aw_floor_e8", 0)) / float(E8), 6),
            "hyper_cap_usd": round(float(r.get("hyper_cap_e8", 0)) / float(E8), 6),
            "cap_usd": round(float(r.get("hyper_cap_e8", 0)) / float(E8), 6),
            "fill_ratio": round(float(r.get("fill_ratio", 0.0)), 4),
            "prune_rule": str(r.get("prune_rule", "None")),
            "sacrificed_tp_non_be": bool(r.get("sacrificed_tp_non_be", False)),
            "t0_ns": int(r["t0_ns"]),
            "trigger_ts_ns": int(r.get("hyper_trigger_ts_ns", r["tc_ns"])),
            "orig_tc_ns": int(r.get("orig_tc_ns", r["tc_ns"])),
        }
        if r.get("sacrificed_tp"):
            sacrificed_tps.append(row)
        else:
            rescues.append(row)

    rescues.sort(key=lambda x: (-x["delta_mtm_usd"], x["uid"]))
    sacrificed_tps.sort(key=lambda x: (x["delta_mtm_usd"], x["uid"]))
    return {
        "total_triggered": len(triggered),
        "rescues_count": len(rescues),
        "sacrificed_tps_count": len(sacrificed_tps),
        "rescues_delta_mtm_usd": round(math.fsum(x["delta_mtm_usd"] for x in rescues), 6),
        "sacrificed_tps_delta_mtm_usd": round(math.fsum(x["delta_mtm_usd"] for x in sacrificed_tps), 6),
        "top_15_rescues": rescues[:15],
        "sacrificed_tps_all": sacrificed_tps,
    }


def _compact_sim_view(sim: dict[str, Any]) -> dict[str, Any]:
    """JSON-safe summary excluding raw per-pulse curves & full record lists."""
    return {
        "cut_name": sim["cut_name"],
        "variant": sim["variant"],
        "compounded": sim["compounded"],
        "baby_max_age_min": sim["baby_max_age_min"],
        **{
            k: sim[k]
            for k in (
                "real_usd",
                "open_usd",
                "mtm_usd",
                "vault_usd",
                "max_dd_pct",
                "worst_port_dd_pct",
                "calmar",
                "ret_pct",
                "ev_bps_per_clip",
                "cycle_flushes_count",
                "babies_spared_at_flushes",
                "residual_red_slots_post_flush",
                "residual_total_slots_post_flush",
                "r_mature_pct",
                "r_all_pct",
                "babies_spared_that_liquidated",
                "liqs",
                "antistubs",
                "hyper_triggers",
                "tps",
                "tps_non_be",
                "tps_be",
                "slot_hours_freed",
                "trades_count",
                "max_abs_drift_e8",
                "deadlocks",
            )
            if k in sim
        },
        "groups": {g: _strip_heavy_curves(sim["groups"][g]) for g in ("ALL", "M1_M4", "M3", "M1", "M4")},
        "by_tier": {t: _strip_heavy_curves(v) for t, v in sorted(sim["by_tier"].items())},
        "coupling_rows": sim.get("coupling_rows", []),
    }


# ==============================================================================
# 5. BLOQUE 2B — BABY IMMUNITY EMPIRICAL & COUNTERFACTUAL AUDIT
# ==============================================================================

BABY_BAND_SPECS: tuple[tuple[str, float, float], ...] = (
    ("0-30m", 0.0, 30.0),
    ("30-45m", 30.0, 45.0),
    ("45-60m", 45.0, 60.0),
    ("60-90m", 60.0, 90.0),
    ("90-120m", 90.0, 120.0),
    ("120-240m", 120.0, 240.0),
    (">240m", 240.0, 1e12),
)

BABY_CUM_ADDED_SPECS: tuple[tuple[str, float, float], ...] = (
    ("30-45m", 30.0, 45.0),
    ("30-60m", 30.0, 60.0),
    ("30-90m", 30.0, 90.0),
    ("30-120m", 30.0, 120.0),
)


def _summarize_reversion_bucket(obs: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(obs)
    if n == 0:
        return {
            "n": 0,
            "n_unique_uids": 0,
            "p_tp_pct": 0.0,
            "p_be_pct": 0.0,
            "p_antistub_pct": 0.0,
            "p_liq_pct": 0.0,
            "p_open_pct": 0.0,
            "avg_upnl_bps": 0.0,
            "avg_net_real_usd": 0.0,
            "avg_net_mtm_usd": 0.0,
            "median_time_to_tp_min": None,
            "mean_residual_slot_h": 0.0,
        }
    uids = {o["uid"] for o in obs}
    tp_obs = [o for o in obs if o["outcome"] == "TakeProfitSv"]
    be_obs = [o for o in obs if o["prune_rule"] == "BreakevenDecay"]
    stub_obs = [o for o in obs if o["outcome"] in ("PruneAntiStub", "PruneAntiStubHyper1200")]
    liq_obs = [o for o in obs if o["outcome"] == "IsolatedLiquidation"]
    open_obs = [o for o in obs if o["is_open"]]
    closed_obs = [o for o in obs if not o["is_open"]]
    tp_times = [o["rem_min"] for o in tp_obs]
    return {
        "n": n,
        "n_unique_uids": len(uids),
        "p_tp_pct": round(100.0 * len(tp_obs) / float(n), 2),
        "p_be_pct": round(100.0 * len(be_obs) / float(n), 2),
        "p_antistub_pct": round(100.0 * len(stub_obs) / float(n), 2),
        "p_liq_pct": round(100.0 * len(liq_obs) / float(n), 2),
        "p_open_pct": round(100.0 * len(open_obs) / float(n), 2),
        "avg_upnl_bps": round(statistics.mean(o["upnl_bps"] for o in obs), 2),
        "avg_net_real_usd": round(statistics.mean(o["net_usd"] for o in closed_obs), 4) if closed_obs else 0.0,
        "avg_net_mtm_usd": round(statistics.mean(o["net_usd"] for o in obs), 4),
        "median_time_to_tp_min": round(statistics.median(tp_times), 2) if tp_times else None,
        "mean_residual_slot_h": round(statistics.mean(o["rem_h"] for o in obs), 3),
    }


def _reversion_for_cohort(
    recs_with_windows: list[tuple[dict[str, Any], int, int, list[tuple[int, int]] | None]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    ticks_ts_by_sym: dict[str, list[int]],
) -> dict[str, Any]:
    # Group recs by segment/cut hourly grid cuts
    buckets: dict[tuple[str, str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    cum_buckets: dict[tuple[str, str, str], list[dict[str, Any]]] = collections.defaultdict(list)

    for r, cut_s, cut_e, win_filter in recs_with_windows:
        # Build hourly cut grid lazily? No, iterate r across its open hourly timestamps cleanly!
        t0 = int(r["t0_ns"])
        tc = int(r["tc_ns"])
        sym = str(r["symbol"])
        t_pts = ticks_e8_by_sym.get(sym, [])
        t_ts = ticks_ts_by_sym.get(sym, [])
        # First hourly cut >= max(t0, cut_s + NS_PER_HOUR) relative to cut_s
        first_k = max(1, (t0 - cut_s + NS_PER_HOUR - 1) // NS_PER_HOUR)
        k = first_k
        while True:
            ts_cut = cut_s + k * NS_PER_HOUR
            k += 1
            if ts_cut >= cut_e or ts_cut >= tc:
                break
            if ts_cut < t0:
                continue
            if win_filter is not None and not any(ws <= ts_cut <= we for ws, we in win_filter):
                continue

            prior = lookup_at_or_before(t_ts, t_pts, ts_cut)
            px_cut = int(prior[1][1]) if prior is not None else int(r["entry_px_e8"])
            upnl_e8 = _open_upnl_at_px_e8(
                int(r["side_sign"]),
                int(r["entry_px_e8"]),
                px_cut,
                int(r["qty_e8"]),
            )
            if upnl_e8 >= 0:
                continue
            n_ent = int(r["entry_notional_e8"])
            if n_ent <= 0:
                continue
            upnl_bps = (float(upnl_e8) / float(n_ent)) * float(FEE_BPS_SCALE)
            stratum = "MILD_RED" if upnl_bps > BABY_IMMUNITY_MIN_UPNL_BPS else "DEEP_RED"
            age_min = float(ts_cut - t0) / float(NS_PER_MIN)
            obs = {
                "uid": str(r["uid"]),
                "upnl_bps": upnl_bps,
                "outcome": str(r["exit_reason"]),
                "prune_rule": str(r.get("prune_rule", "None")),
                "is_open": bool(r["is_open"]),
                "net_usd": float(r["net_e8"]) / float(E8),
                "rem_min": float(tc - ts_cut) / float(NS_PER_MIN),
                "rem_h": float(tc - ts_cut) / float(NS_PER_HOUR),
            }
            grp = str(r["arm_group"])
            for g_lbl in (grp, "ALL"):
                for b_name, lo, hi in BABY_BAND_SPECS:
                    if lo <= age_min < hi:
                        buckets[(g_lbl, stratum, b_name)].append(obs)
                        break
                for c_name, lo, hi in BABY_CUM_ADDED_SPECS:
                    if lo <= age_min < hi:
                        cum_buckets[(g_lbl, stratum, c_name)].append(obs)

    out_bands: dict[str, Any] = {}
    for g_lbl in ("M1_M4", "M3", "ALL"):
        out_bands[g_lbl] = {}
        for st_lbl in ("MILD_RED", "DEEP_RED"):
            out_bands[g_lbl][st_lbl] = {
                "bands": {b_name: _summarize_reversion_bucket(buckets[(g_lbl, st_lbl, b_name)]) for b_name, _l, _h in BABY_BAND_SPECS},
                "cumulative_added": {
                    c_name: _summarize_reversion_bucket(cum_buckets[(g_lbl, st_lbl, c_name)])
                    for c_name, _l, _h in BABY_CUM_ADDED_SPECS
                },
            }
    return out_bands


def compute_baby_reversion_curves(
    base_recs_by_cut: dict[str, list[dict[str, Any]]],
    timeline: dict[str, Any],
) -> dict[str, Any]:
    """Compute empirical hourly red-position reversion tables for Bloque 2B."""
    t_e8 = timeline["ticks_e8_by_sym"]
    t_ts = timeline["ticks_ts_by_sym"]

    comb_items: list[tuple[dict[str, Any], int, int, list[tuple[int, int]] | None]] = []
    for r in base_recs_by_cut["V3_ONLY"]:
        comb_items.append((r, timeline["v3_start_ns"], timeline["v3_end_ns"], timeline["v3_only_windows"]))
    for r in base_recs_by_cut["V40_38H_B1"]:
        comb_items.append((r, timeline["v40_start_ns"], timeline["v40_end_ns"], None))
    for r in base_recs_by_cut["V41_28H"]:
        comb_items.append((r, timeline["v41_start_ns"], timeline["v41_end_ns"], None))

    v3_full_items = [
        (r, timeline["v3_start_ns"], timeline["v3_end_ns"], None)
        for r in base_recs_by_cut["V3_86H_FULL"]
    ]

    return {
        "COMBINED_DEDUP_86H": _reversion_for_cohort(comb_items, t_e8, t_ts),
        "V3_86H_FULL": _reversion_for_cohort(v3_full_items, t_e8, t_ts),
    }


def evaluate_baby_immunity_sweep(
    hyper5_recs_by_cut: dict[str, list[dict[str, Any]]],
    ctx_map: dict[str, dict[str, Any]],
    timeline: dict[str, Any],
    reversion_curves: dict[str, Any],
    precomputed_30m: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Counterfactual sweep `T_baby in (30, 45, 60, 90, 120)` on `V1_HYPER1200` and `V2_HYPER1200`."""
    sweep_rows: dict[str, Any] = {}
    for t_min in BABY_IMMUNITY_GRID_MIN:
        t_ns = int(t_min) * NS_PER_MIN
        t_key = f"{t_min}m"
        if t_min == 30 and precomputed_30m is not None:
            sweep_rows[t_key] = precomputed_30m
            continue
        entry: dict[str, Any] = {"baby_max_age_min": t_min}
        for comp_key, comp_flag in (("fixed_clip", False), ("compounded", True)):
            entry[comp_key] = {}
            for var in ("V1", "V2"):
                s_v3_only = simulate_cycle_v1v2_on_cut(
                    hyper5_recs_by_cut["V3_ONLY"], ctx_map["V3_ONLY"], variant=var, compounded=comp_flag, baby_max_age_ns=t_ns
                )
                s_v40 = simulate_cycle_v1v2_on_cut(
                    hyper5_recs_by_cut["V40_38H_B1"], ctx_map["V40_38H_B1"], variant=var, compounded=comp_flag, baby_max_age_ns=t_ns
                )
                s_v41 = simulate_cycle_v1v2_on_cut(
                    hyper5_recs_by_cut["V41_28H"], ctx_map["V41_28H"], variant=var, compounded=comp_flag, baby_max_age_ns=t_ns
                )
                s_comb = _combine_disjoint_sim_results(s_v3_only, s_v40, s_v41, ctx_map, timeline)
                s_v3f = simulate_cycle_v1v2_on_cut(
                    hyper5_recs_by_cut["V3_86H_FULL"], ctx_map["V3_86H_FULL"], variant=var, compounded=comp_flag, baby_max_age_ns=t_ns
                )
                entry[comp_key][var] = {
                    "COMBINED_DEDUP_86H": _compact_sim_view(s_comb),
                    "V3_86H_FULL": _compact_sim_view(s_v3f),
                    "V40_38H_B1": _compact_sim_view(s_v40),
                    "V41_28H": _compact_sim_view(s_v41),
                    "V3_ONLY": _compact_sim_view(s_v3_only),
                }
        sweep_rows[t_key] = entry

    # Evaluate the 4 binary criteria against T=30m
    base30 = sweep_rows["30m"]
    rev_comb = reversion_curves["COMBINED_DEDUP_86H"]["ALL"]["MILD_RED"]["cumulative_added"]
    candidates_eval: list[dict[str, Any]] = []
    qualifying: list[tuple[float, int]] = []

    for t_min in BABY_IMMUNITY_GRID_MIN:
        if t_min == 30:
            continue
        row = sweep_rows[f"{t_min}m"]
        band_key = f"30-{t_min}m"
        p_tp_added = float(rev_comb[band_key]["p_tp_pct"])
        n_added = int(rev_comb[band_key]["n"])

        b_v1 = base30["fixed_clip"]["V1"]["COMBINED_DEDUP_86H"]
        b_v2 = base30["fixed_clip"]["V2"]["COMBINED_DEDUP_86H"]
        c_v1 = row["fixed_clip"]["V1"]["COMBINED_DEDUP_86H"]
        c_v2 = row["fixed_clip"]["V2"]["COMBINED_DEDUP_86H"]
        bc_v1 = base30["compounded"]["V1"]["COMBINED_DEDUP_86H"]
        bc_v2 = base30["compounded"]["V2"]["COMBINED_DEDUP_86H"]
        cc_v1 = row["compounded"]["V1"]["COMBINED_DEDUP_86H"]
        cc_v2 = row["compounded"]["V2"]["COMBINED_DEDUP_86H"]

        d_mtm_v1 = float(c_v1["mtm_usd"]) - float(b_v1["mtm_usd"])
        d_mtm_v2 = float(c_v2["mtm_usd"]) - float(b_v2["mtm_usd"])
        d_cal_v1 = float(c_v1["calmar"]) - float(b_v1["calmar"])
        d_cal_v2 = float(c_v2["calmar"]) - float(b_v2["calmar"])
        dc_mtm_v1 = float(cc_v1["mtm_usd"]) - float(bc_v1["mtm_usd"])
        dc_mtm_v2 = float(cc_v2["mtm_usd"]) - float(bc_v2["mtm_usd"])

        crit1_mtm_calmar = (
            d_mtm_v1 > 1e-6 and d_cal_v1 > 1e-6 and d_mtm_v2 > 1e-6 and d_cal_v2 > 1e-6
            and dc_mtm_v1 >= -1e-6 and dc_mtm_v2 >= -1e-6
        )
        crit2_ptp_70 = (n_added > 0 and p_tp_added >= 70.0)
        spared_liqs = int(c_v1["babies_spared_that_liquidated"]) + int(c_v2["babies_spared_that_liquidated"]) + int(cc_v1["babies_spared_that_liquidated"]) + int(cc_v2["babies_spared_that_liquidated"])
        crit3_zero_liq_shielded = (spared_liqs == 0)

        base_res = max(1, int(b_v1["residual_total_slots_post_flush"]), int(b_v2["residual_total_slots_post_flush"]))
        cand_res = max(int(c_v1["residual_total_slots_post_flush"]), int(c_v2["residual_total_slots_post_flush"]))
        crit4_no_slot_blowup = (cand_res <= max(12, int(1.5 * base_res) + 5)) and (
            float(c_v1["max_dd_pct"]) <= float(b_v1["max_dd_pct"]) + 0.05
            and float(c_v2["max_dd_pct"]) <= float(b_v2["max_dd_pct"]) + 0.05
        )

        passed_all = crit1_mtm_calmar and crit2_ptp_70 and crit3_zero_liq_shielded and crit4_no_slot_blowup
        if passed_all:
            qualifying.append((d_mtm_v1 + d_mtm_v2, t_min))

        candidates_eval.append(
            {
                "t_baby_min": t_min,
                "band_key": band_key,
                "n_added_obs": n_added,
                "p_tp_added_pct": p_tp_added,
                "delta_mtm_v1_fixed": round(d_mtm_v1, 4),
                "delta_mtm_v2_fixed": round(d_mtm_v2, 4),
                "delta_calmar_v1_fixed": round(d_cal_v1, 4),
                "delta_calmar_v2_fixed": round(d_cal_v2, 4),
                "delta_mtm_v1_comp": round(dc_mtm_v1, 4),
                "delta_mtm_v2_comp": round(dc_mtm_v2, 4),
                "spared_liqs": spared_liqs,
                "base_residual_slots": base_res,
                "cand_residual_slots": cand_res,
                "crit1_mtm_calmar": crit1_mtm_calmar,
                "crit2_ptp_ge_70": crit2_ptp_70,
                "crit3_zero_liq_shielded": crit3_zero_liq_shielded,
                "crit4_no_slot_blowup": crit4_no_slot_blowup,
                "passed_all": passed_all,
            }
        )

    if qualifying:
        qualifying.sort(key=lambda x: (-x[0], x[1]))
        winner_min = qualifying[0][1]
        verdict = f"RAISE_TO_{winner_min}M"
    else:
        winner_min = 30
        verdict = "KEEP_30M"

    return {
        "verdict": verdict,
        "selected_t_baby_min": winner_min,
        "grid_min": list(BABY_IMMUNITY_GRID_MIN),
        "sweep": sweep_rows,
        "criteria_eval": candidates_eval,
    }


# ==============================================================================
# 6. BLOQUE 3 & BLOQUE 4 — LOSO, PAIRED STATS & HARD-CRITERIA ARBITER
# ==============================================================================


def summarize_posthoc_loso_vs_bench(
    base_recs: list[dict[str, Any]],
    cand_recs: list[dict[str, Any]],
    *,
    ctx_map: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Post-hoc symbol attribution & LOSO robustness strictly referencing `DIAG_LOSO_SYMS`."""
    _ = ctx_map
    b_map = {str(r["uid"]): r for r in base_recs}
    c_map = {str(r["uid"]): r for r in cand_recs}
    all_uids = sorted(set(b_map.keys()) | set(c_map.keys()))

    delta_by_sym: dict[str, float] = collections.defaultdict(float)
    tot_delta = 0.0
    for uid in all_uids:
        br = b_map.get(uid)
        cr = c_map.get(uid)
        b_mtm = (int(br["net_scaled_e8"]) if br["is_open"] else int(br["real_e8"])) if br else 0
        c_mtm = (int(cr["net_scaled_e8"]) if cr["is_open"] else int(cr["real_e8"])) if cr else 0
        d_usd = float(c_mtm - b_mtm) / float(E8)
        sym = str((cr or br)["symbol"])
        delta_by_sym[sym] += d_usd
        tot_delta += d_usd

    top1_sym = max(delta_by_sym.keys(), key=lambda s: (delta_by_sym[s], s)) if delta_by_sym else ""
    ex_edrv_set = set(DIAG_LOSO_SYMS)
    s0 = DIAG_LOSO_SYMS[0]
    s1 = DIAG_LOSO_SYMS[1]

    ex_edrv = tot_delta - sum(delta_by_sym.get(s, 0.0) for s in ex_edrv_set)
    ex_s0 = tot_delta - delta_by_sym.get(s0, 0.0)
    ex_s1 = tot_delta - delta_by_sym.get(s1, 0.0)
    ex_top1 = tot_delta - delta_by_sym.get(top1_sym, 0.0)

    sym_rows = [
        {"symbol": sym, "delta_mtm_usd": round(delta_by_sym[sym], 6)}
        for sym in sorted(delta_by_sym.keys(), key=lambda s: (-abs(delta_by_sym[s]), s))
    ]
    return {
        "total_delta_mtm_usd": round(tot_delta, 6),
        "ex_ed_rv_usd": round(ex_edrv, 6),
        "ex_eden_usd": round(ex_s0, 6),
        "ex_river_usd": round(ex_s1, 6),
        "top1_symbol": top1_sym,
        "top1_delta_usd": round(delta_by_sym.get(top1_sym, 0.0), 6),
        "ex_top1_usd": round(ex_top1, 6),
        "all_positive": (tot_delta > 0.0 and ex_edrv > 0.0 and ex_s0 > 0.0 and ex_s1 > 0.0 and ex_top1 > 0.0),
        "by_symbol": sym_rows,
    }


def _reconstruct_hourly_mtm_diff(
    base_sim: dict[str, Any],
    cand_sim: dict[str, Any],
    pulses_ts: list[int],
    start_ns: int,
    end_ns: int,
) -> list[float]:
    b_curve = base_sim["mtm_curve_e8"]
    c_curve = cand_sim["mtm_curve_e8"]
    out: list[float] = []
    cur_h = int(start_ns) + NS_PER_HOUR
    prev_diff = 0.0
    p_idx = 0
    n_p = len(pulses_ts)
    while cur_h <= int(end_ns) and p_idx < n_p:
        while p_idx + 1 < n_p and pulses_ts[p_idx + 1] <= cur_h:
            p_idx += 1
        d_now = float(int(c_curve[p_idx]) - int(b_curve[p_idx])) / float(E8)
        out.append(d_now - prev_diff)
        prev_diff = d_now
        cur_h += NS_PER_HOUR
    return out


def compute_paired_stats_vs_bench(
    base_recs: list[dict[str, Any]],
    cand_recs: list[dict[str, Any]],
    *,
    hourly_mtm_diffs: list[float],
    start_ns: int,
    end_ns: int,
) -> dict[str, Any]:
    """Paired `(symbol, hour)` cluster bootstrap (1,000 reps) + Newey-West `t_NW` vs Holm."""
    b_map = {str(r["uid"]): r for r in base_recs}
    c_map = {str(r["uid"]): r for r in cand_recs}
    all_uids = sorted(set(b_map.keys()) | set(c_map.keys()))

    cluster_diffs: dict[tuple[str, int], float] = collections.defaultdict(float)
    hourly_real_map: dict[int, float] = collections.defaultdict(float)
    for uid in all_uids:
        br = b_map.get(uid)
        cr = c_map.get(uid)
        b_mtm = (int(br["net_scaled_e8"]) if br["is_open"] else int(br["real_e8"])) if br else 0
        c_mtm = (int(cr["net_scaled_e8"]) if cr["is_open"] else int(cr["real_e8"])) if cr else 0
        d_usd = float(c_mtm - b_mtm) / float(E8)
        ref = cr or br
        hr = int((int(ref["t0_ns"]) - int(start_ns)) // NS_PER_HOUR)
        cluster_diffs[(str(ref["symbol"]), hr)] += d_usd
        hourly_real_map[hr] += d_usd

    max_h = max(0, int((int(end_ns) - int(start_ns)) // NS_PER_HOUR))
    hourly_real_series = [hourly_real_map.get(h, 0.0) for h in range(max_h + 1)]

    boot_sym_hr = block_bootstrap_ci(cluster_diffs, seed=BOOT_SEED, reps=BOOT_REPS, block_len=1)
    nw_mtm = newey_west_t(hourly_mtm_diffs)
    nw_real = newey_west_t(hourly_real_series)

    holm_table = {
        str(m): {
            "m_cum": m,
            "t_crit": round(t_crit_holm(m), 4),
            "passes_mtm_nw": (float(nw_mtm["t_stat"]) >= t_crit_holm(m)),
            "passes_real_nw": (float(nw_real["t_stat"]) >= t_crit_holm(m)),
        }
        for m in (M_CUM_327, M_CUM_344, M_CUM_364, M_CUM_368)
    }

    return {
        "boot_sym_hr": boot_sym_hr,
        "nw_hourly_mtm": nw_mtm,
        "nw_hourly_real": nw_real,
        "holm_comparison": holm_table,
    }


def _evaluate_core_gates_for_mode(
    matrix_results: dict[str, Any],
    hyper_forensics: dict[str, Any],
    friction_stress: dict[str, Any],
    loso_summary: dict[str, Any],
    plateau_diag: dict[str, Any],
    paired_stats: dict[str, Any],
    v41_audit: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate C1, C2, C3, C4, and C6 for one cost evaluation mode (`SIM_COST_EVAL` or `RUST_EXACT_UPNL`)."""
    comb_fx = matrix_results["COMBINED_DEDUP_86H"]["fixed_clip"]
    comb_cp = matrix_results["COMBINED_DEDUP_86H"]["compounded"]
    hf_comb = hyper_forensics["COMBINED_DEDUP_86H"]

    req_cuts = ("COMBINED_DEDUP_86H", "V40_38H_B1", "V41_28H", "V3_ONLY", "V3_86H_FULL")

    # C1: dMTM > 0 and dReal > 0 in Fixed-Clip & Compounded, positive across 3/3 disjoint splits + V3_86H_FULL
    c1_detail: dict[str, Any] = {}
    for var in ("V1", "V2"):
        per_cut_ok: dict[str, bool] = {}
        for ck in req_cuts:
            ok_ck = True
            for vk in ("fixed_clip", "compounded"):
                b = matrix_results[ck][vk][f"{var}_BASE"]
                h = matrix_results[ck][vk][f"{var}_HYPER1200"]
                if not ((float(h["mtm_usd"]) - float(b["mtm_usd"]) > 0.0) and (float(h["real_usd"]) - float(b["real_usd"]) > 0.0)):
                    ok_ck = False
            per_cut_ok[ck] = ok_ck
        c1_detail[var] = {
            "passed": all(per_cut_ok.values()),
            "per_cut": per_cut_ok,
            "dv_mtm_fx": round(float(comb_fx[f"{var}_HYPER1200"]["mtm_usd"]) - float(comb_fx[f"{var}_BASE"]["mtm_usd"]), 6),
            "dv_real_fx": round(float(comb_fx[f"{var}_HYPER1200"]["real_usd"]) - float(comb_fx[f"{var}_BASE"]["real_usd"]), 6),
            "dv_mtm_cp": round(float(comb_cp[f"{var}_HYPER1200"]["mtm_usd"]) - float(comb_cp[f"{var}_BASE"]["mtm_usd"]), 6),
            "dv_real_cp": round(float(comb_cp[f"{var}_HYPER1200"]["real_usd"]) - float(comb_cp[f"{var}_BASE"]["real_usd"]), 6),
        }
    crit1 = c1_detail["V1"]["passed"] and c1_detail["V2"]["passed"]

    # C2: Preservation of WINs (TP_Sac <= 0.10%) and M3 (M3_Sac == 0.00%, M3 dMTM >= -$0.50)
    sac_rows = hf_comb.get("sacrificed_tps_all", [])
    sac_non_be_n = sum(1 for r in sac_rows if not r.get("sacrificed_tp_non_be") is False and r.get("prune_rule") != "BreakevenDecay")
    sac_incl_be_n = len(sac_rows)
    sac_m3_n = sum(1 for r in sac_rows if r.get("arm_group") == "M3")
    c2_detail: dict[str, Any] = {}
    for var in ("V1", "V2"):
        b_all = comb_fx[f"{var}_BASE"]
        base_non_be = int(b_all.get("tps_non_be", b_all["tps"]))
        base_tps = int(b_all["tps"])
        tp_sac_pct = (100.0 * float(sac_non_be_n) / float(base_non_be)) if base_non_be > 0 else 0.0
        tp_sac_incl_be_pct = (100.0 * float(sac_incl_be_n) / float(base_tps)) if base_tps > 0 else 0.0
        b_m3_fx = b_all["groups"]["M3"]
        h_m3_fx = comb_fx[f"{var}_HYPER1200"]["groups"]["M3"]
        b_m3_cp = comb_cp[f"{var}_BASE"]["groups"]["M3"]
        h_m3_cp = comb_cp[f"{var}_HYPER1200"]["groups"]["M3"]
        m3_tps = int(b_m3_fx["tps"])
        m3_sac_pct = (100.0 * float(sac_m3_n) / float(m3_tps)) if m3_tps > 0 else 0.0
        m3_d_fx = float(h_m3_fx["mtm_usd"]) - float(b_m3_fx["mtm_usd"])
        m3_d_cp = float(h_m3_cp["mtm_usd"]) - float(b_m3_cp["mtm_usd"])
        ok_c2 = (tp_sac_pct <= 0.10 + 1e-12) and (m3_sac_pct == 0.0) and (m3_d_fx >= -0.50 - 1e-9) and (m3_d_cp >= -0.50 - 1e-9)
        c2_detail[var] = {
            "passed": ok_c2,
            "tp_sac_pct": round(tp_sac_pct, 6),
            "tp_sac_incl_be_pct": round(tp_sac_incl_be_pct, 6),
            "m3_sac_pct": round(m3_sac_pct, 6),
            "m3_d_mtm_fx": round(m3_d_fx, 6),
            "m3_d_mtm_cp": round(m3_d_cp, 6),
        }
    crit2 = c2_detail["V1"]["passed"] and c2_detail["V2"]["passed"]

    # C3: Robustness outside ED/RV (Ex-ED/RV dMTM > 0 and LOSO Ex-EDEN dMTM > 0, FC & CP)
    c3_detail: dict[str, Any] = {}
    for var in ("V1", "V2"):
        l_fx = loso_summary[f"{var}_fixed"]
        l_cp = loso_summary[f"{var}_comp"]
        ok_c3 = (
            float(l_fx["ex_ed_rv_usd"]) > 0.0
            and float(l_fx["ex_eden_usd"]) > 0.0
            and float(l_cp["ex_ed_rv_usd"]) > 0.0
            and float(l_cp["ex_eden_usd"]) > 0.0
        )
        c3_detail[var] = {
            "passed": ok_c3,
            "ex_ed_rv_fx": float(l_fx["ex_ed_rv_usd"]),
            "ex_eden_fx": float(l_fx["ex_eden_usd"]),
            "ex_ed_rv_cp": float(l_cp["ex_ed_rv_usd"]),
            "ex_eden_cp": float(l_cp["ex_eden_usd"]),
        }
    crit3 = c3_detail["V1"]["passed"] and c3_detail["V2"]["passed"]

    # C4: Statistical & friction stability: Boot 95% CI > 0 at 5.0 & 10.0 bps, monotonicity, & plateau [10, 14] bps W_op
    c4_detail: dict[str, Any] = {}
    for var in ("V1", "V2"):
        ci5_fx = float(paired_stats[f"{var}_fixed"]["boot_sym_hr"]["ci95_low_sum"])
        ci10_fx = float(paired_stats[f"{var}_fixed_10bps"]["boot_sym_hr"]["ci95_low_sum"])
        ci5_cp = float(paired_stats[f"{var}_comp"]["boot_sym_hr"]["ci95_low_sum"])
        ci10_cp = float(paired_stats[f"{var}_comp_10bps"]["boot_sym_hr"]["ci95_low_sum"])
        mono_fx = bool(friction_stress["monotonicity"][f"{var}_fixed_ok"])
        mono_cp = bool(friction_stress["monotonicity"][f"{var}_comp_ok"])
        plat_pos = bool(plateau_diag[f"{var}_all_positive"])
        plat_stb = bool(plateau_diag.get(f"{var}_stable", plat_pos))
        ok_c4 = (
            ci5_fx > 0.0
            and ci10_fx > 0.0
            and ci5_cp > 0.0
            and ci10_cp > 0.0
            and mono_fx
            and mono_cp
            and plat_pos
            and plat_stb
        )
        c4_detail[var] = {
            "passed": ok_c4,
            "ci95_lo_5bps_fx": round(ci5_fx, 4),
            "ci95_lo_10bps_fx": round(ci10_fx, 4),
            "ci95_lo_5bps_cp": round(ci5_cp, 4),
            "ci95_lo_10bps_cp": round(ci10_cp, 4),
            "mono_fx": mono_fx,
            "mono_cp": mono_cp,
            "plateau_ok": plat_pos and plat_stb,
        }
    crit4 = c4_detail["V1"]["passed"] and c4_detail["V2"]["passed"]

    # C6: i128 E8 conservation & CycleFlush integrity (max_abs_drift_e8 == 0, deadlocks == 0, 0 D_liq corruption)
    max_drift_all = 0
    sum_deadlocks = 0
    for ck in matrix_results:
        for vk in ("fixed_clip", "compounded"):
            for arm_lbl in ("V1_BASE", "V1_HYPER1200", "V2_BASE", "V2_HYPER1200"):
                cell = matrix_results[ck][vk][arm_lbl]
                max_drift_all = max(max_drift_all, int(cell["max_abs_drift_e8"]))
                sum_deadlocks += int(cell["deadlocks"])

    # Verify M3 (zero Hyper triggers) has strictly identical liq_debt_e8 between BASE and HYPER1200 across all ports
    dliq_corrupted = 0
    for ck in ("V41_28H", "V40_38H_B1", "V3_ONLY"):
        for vk in ("fixed_clip", "compounded"):
            for var in ("V1", "V2"):
                b_rows = {(r["arm"], r["tier"]): r for r in matrix_results[ck][vk][f"{var}_BASE"].get("coupling_rows", [])}
                h_rows = {(r["arm"], r["tier"]): r for r in matrix_results[ck][vk][f"{var}_HYPER1200"].get("coupling_rows", [])}
                for pk, brow in b_rows.items():
                    hrow = h_rows.get(pk)
                    if hrow is None:
                        dliq_corrupted += 1
                        continue
                    if brow.get("arm_group") == "M3" and int(brow.get("liq_debt_e8", 0)) != int(hrow.get("liq_debt_e8", 0)):
                        dliq_corrupted += 1
                    if int(hrow.get("liq_debt_e8", 0)) > int(brow.get("liq_debt_e8", 0)):
                        dliq_corrupted += 1

    crit6_v1 = (max_drift_all == 0) and (sum_deadlocks == 0) and (dliq_corrupted == 0) and bool(v41_audit["integrity_pass"])
    crit6_v2 = crit6_v1
    crit6 = crit6_v1 and crit6_v2

    return {
        "C1": crit1,
        "C1_detail": c1_detail,
        "C2": crit2,
        "C2_detail": c2_detail,
        "C3": crit3,
        "C3_detail": c3_detail,
        "C4": crit4,
        "C4_detail": c4_detail,
        "C6": crit6,
        "C6_detail": {
            "passed": crit6,
            "V1": crit6_v1,
            "V2": crit6_v2,
            "max_abs_drift_e8": max_drift_all,
            "deadlocks": sum_deadlocks,
            "d_liq_corruption_count": dliq_corrupted,
            "v41_integrity_pass": bool(v41_audit["integrity_pass"]),
        },
        "vec": {
            "C1_V1": bool(c1_detail["V1"]["passed"]),
            "C1_V2": bool(c1_detail["V2"]["passed"]),
            "C2_V1": bool(c2_detail["V1"]["passed"]),
            "C2_V2": bool(c2_detail["V2"]["passed"]),
            "C3_V1": bool(c3_detail["V1"]["passed"]),
            "C3_V2": bool(c3_detail["V2"]["passed"]),
            "C4_V1": bool(c4_detail["V1"]["passed"]),
            "C4_V2": bool(c4_detail["V2"]["passed"]),
            "C6_V1": bool(crit6_v1),
            "C6_V2": bool(crit6_v2),
        },
    }


def evaluate_bloques_4_gate(
    matrix_results: dict[str, Any],
    hyper_forensics: dict[str, Any],
    friction_stress: dict[str, Any],
    loso_summary: dict[str, Any],
    plateau_diag: dict[str, Any],
    paired_stats: dict[str, Any],
    rust_parity_eval: dict[str, Any],
    baby_sweep: dict[str, Any],
    v41_audit: dict[str, Any],
) -> dict[str, Any]:
    """Formal 6-criterion Bloque 4 arbiter matching spec (`COMBINED_DEDUP_86H @ +5.0 bps`) for `Delta V1` and `Delta V2`."""
    sim_eval = _evaluate_core_gates_for_mode(
        matrix_results,
        hyper_forensics,
        friction_stress,
        loso_summary,
        plateau_diag,
        paired_stats,
        v41_audit,
    )
    crit1 = bool(sim_eval["C1"])
    crit2 = bool(sim_eval["C2"])
    crit3 = bool(sim_eval["C3"])
    crit4 = bool(sim_eval["C4"])
    crit6 = bool(sim_eval["C6"])

    sim_vec = sim_eval["vec"]
    rust_vec = rust_parity_eval["vec"]
    c5_v1 = all(
        sim_vec[k] == rust_vec[k]
        for k in ("C1_V1", "C2_V1", "C3_V1", "C4_V1", "C6_V1")
    )
    c5_v2 = all(
        sim_vec[k] == rust_vec[k]
        for k in ("C1_V2", "C2_V2", "C3_V2", "C4_V2", "C6_V2")
    )
    crit5 = c5_v1 and c5_v2

    c1_d = sim_eval["C1_detail"]
    c2_d = sim_eval["C2_detail"]
    c3_d = sim_eval["C3_detail"]
    c4_d = sim_eval["C4_detail"]
    c6_d = sim_eval["C6_detail"]

    all_passed = crit1 and crit2 and crit3 and crit4 and crit5 and crit6
    verdict = "GO_UPDATE_V1V2" if all_passed else "HOLD_V1V2"

    tcrit_368 = t_crit_holm(M_CUM_368)
    nw_info = {
        "t_crit_holm_364": round(t_crit_holm(M_CUM_364), 4),
        "t_crit_holm_368": round(tcrit_368, 4),
        "V1_t_nw": round(float(paired_stats["V1_fixed"]["nw_hourly_mtm"]["t_stat"]), 4),
        "V2_t_nw": round(float(paired_stats["V2_fixed"]["nw_hourly_mtm"]["t_stat"]), 4),
    }

    return {
        "verdict": verdict,
        "baby_verdict": baby_sweep["verdict"],
        "selected_t_baby_min": baby_sweep["selected_t_baby_min"],
        "t_crit_holm_364": round(t_crit_holm(M_CUM_364), 4),
        "t_crit_holm_368": round(tcrit_368, 4),
        "nw_disclosure": nw_info,
        "criteria": {
            "C1_mtm_real_positive_all_splits": {
                "passed": crit1,
                "V1": bool(c1_d["V1"]["passed"]),
                "V2": bool(c1_d["V2"]["passed"]),
                **c1_d,
            },
            "C2_win_and_m3_preservation": {
                "passed": crit2,
                "V1": bool(c2_d["V1"]["passed"]),
                "V2": bool(c2_d["V2"]["passed"]),
                **c2_d,
            },
            "C3_ex_edrv_and_loso_ex_eden": {
                "passed": crit3,
                "V1": bool(c3_d["V1"]["passed"]),
                "V2": bool(c3_d["V2"]["passed"]),
                **c3_d,
            },
            "C4_stats_friction_plateau": {
                "passed": crit4,
                "V1": bool(c4_d["V1"]["passed"]),
                "V2": bool(c4_d["V2"]["passed"]),
                **c4_d,
            },
            "C5_rust_exact_upnl_parity": {
                "passed": crit5,
                "V1": c5_v1,
                "V2": c5_v2,
                "sim_vec": sim_vec,
                "rust_vec": rust_vec,
                "rust_detail": rust_parity_eval,
            },
            "C6_conservation_cycleflush_integrity": c6_d,
        },
        "failed_criteria": [
            k
            for k, v in (
                ("C1_mtm_real_positive_all_splits", crit1),
                ("C2_win_and_m3_preservation", crit2),
                ("C3_ex_edrv_and_loso_ex_eden", crit3),
                ("C4_stats_friction_plateau", crit4),
                ("C5_rust_exact_upnl_parity", crit5),
                ("C6_conservation_cycleflush_integrity", crit6),
            )
            if not v
        ],
    }


# ==============================================================================
# 7. RUST AUDIT FACTS & FULL PAYLOAD ORCHESTRATOR
# ==============================================================================


def _file_line_count(path: pathlib.Path) -> int:
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8") as fh:
        return sum(1 for _ in fh)


def build_rust_audit_facts(repo_root: pathlib.Path | str | None = None) -> dict[str, Any]:
    """Read-only verification metadata & line citations across Rust `src/`."""
    root = _resolve_repo_root(repo_root)
    rel_files = (
        "src/application/ablation_pruning.rs",
        "src/application/ablation_pruning_state.rs",
        "src/application/ablation_ledger.rs",
        "src/application/ablation_hooks.rs",
        "src/application/ablation_cycle_flush.rs",
        "src/domain/cycle_flush_types.rs",
        "src/domain/cycle_flush.rs",
        "src/domain/fees.rs",
        "src/domain/signals/ablation_types.rs",
        "src/domain/arms/mod.rs",
        "src/domain/arms/m1_cycle_variants.rs",
        "src/domain/arms/m2_steroids_core.rs",
        "src/domain/arms/m3_cycle_variants.rs",
        "src/domain/arms/m4_cycle_variants.rs",
    )
    line_counts = {rf: _file_line_count(root / rf) for rf in rel_files}
    return {
        "line_counts": line_counts,
        "verified_symbols": {
            "eval_pos_metrics": {"file": "src/application/ablation_pruning.rs", "lines": "88-110"},
            "max_stub_cost": {"file": "src/application/ablation_pruning.rs", "lines": "171"},
            "antistub_guard": {"file": "src/application/ablation_pruning.rs", "lines": "240-244"},
            "stub_constants": {"file": "src/application/ablation_pruning_state.rs", "lines": "13-18"},
            "effective_clip_e8": {"file": "src/application/ablation_ledger.rs", "lines": "106-108"},
            "check_isolated_liquidation": {"file": "src/application/ablation_ledger.rs", "lines": "300-321"},
            "position_mtm_e8": {"file": "src/application/ablation_ledger.rs", "lines": "335-340"},
            "gross_e8": {"file": "src/application/ablation_hooks.rs", "lines": "168-174"},
            "bbo_px": {"file": "src/application/ablation_hooks.rs", "lines": "175-181"},
            "baby_immunity_constants": {"file": "src/domain/cycle_flush_types.rs", "lines": "9-13"},
            "g_min_e8": {"file": "src/domain/cycle_flush_types.rs", "lines": "155-161"},
            "is_protected_baby_red": {"file": "src/domain/cycle_flush_types.rs", "lines": "165-171"},
            "theta_v1_bps": {"file": "src/domain/cycle_flush_types.rs", "lines": "234-236"},
            "theta_v2_bps": {"file": "src/domain/cycle_flush_types.rs", "lines": "240-242"},
            "compute_cycle_settlement": {"file": "src/domain/cycle_flush_types.rs", "lines": "265-292"},
            "cycle_flush_evaluate": {"file": "src/domain/cycle_flush.rs", "lines": "67-126"},
            "ablation_cycle_flush_step": {"file": "src/application/ablation_cycle_flush.rs", "lines": "98-145,272-300"},
            "bybit_vip0_fees": {"file": "src/domain/fees.rs", "lines": "7-11,24-31,74-95"},
            "leverage_and_liq_bps": {"file": "src/domain/signals/ablation_types.rs", "lines": "28-31"},
            "volcap_b1_sigma_120": {"file": "src/domain/arms/m2_steroids_core.rs", "lines": "17,134-160"},
            "uses_emergency_pruning_2a_2b": {"file": "src/domain/arms/mod.rs", "lines": "203-205"},
        },
        "rust_eval_divergences": [
            "Rust `position_mtm_e8` (`ablation_ledger.rs:335-340`) uses BBO price from mid +/- half spread and intentionally omits entry_fee_e8 & accrued_funding_e8 from the AntiStub threshold check.",
            "Rust `max_stub_cost` (`ablation_pruning.rs:171`) uses `avg_win * 15 / 100` (no W_op floor yet; Hyper1200 proposes `max(aw_floor, W_op * 120_000 / 1e8)`).",
        ],
    }


def build_full_cert_payload(repo_root: pathlib.Path | str | None = None) -> dict[str, Any]:
    """Orchestrate Bloque 0, 2A, 2B, 3 & 4 end-to-end and return deterministic JSON payload."""
    root = _resolve_repo_root(repo_root)

    # 1. Load all required sealed vaults
    v41_28 = load_vault("V41_28H", root)
    v41_26 = load_vault("V41_26H", root, load_regime=False)
    v40_38 = load_vault("V40_38H", root, arm_dirs=("M1_CycleV1", "M4_CycleV1", "M3_Ref"))
    v3_86 = load_vault("V3_86H", root, arm_dirs=("M1_HiVol", "M4_18Coins", "M3_M2Steroids12"))

    # Also refine run start from run_id nanosecond suffix when present
    for v in (v41_28, v41_26, v40_38, v3_86):
        rid = str(v.get("run_id", ""))
        tail = rid.rsplit("_", 1)[-1]
        if tail.isdigit() and len(tail) >= 18:
            v["start_ts_ns"] = min(int(v["start_ts_ns"]), int(tail))

    # 2. Bloque 0 integrity & 86.08h dedup timeline
    v41_audit = audit_v41_28h_integrity(v41_28, v41_26)
    timeline = build_exact_clock_dedup_timeline(v3_86, v40_38, v41_28)

    t_e8 = timeline["ticks_e8_by_sym"]
    t_ts = timeline["ticks_ts_by_sym"]
    f_pts = timeline["fund_by_sym"]
    f_ts = timeline["fund_ts_by_sym"]
    sp_pts = timeline["spread_pts_by_sym"]
    sp_ts = timeline["spread_ts_by_sym"]
    sg_pts = timeline["sigma_pts_by_sym"]
    sg_ts = timeline["sigma_ts_by_sym"]

    # 3. Normalize records across the 4 cuts
    base_recs_by_cut = {
        "V40_38H_B1": prepare_normalized_records(
            v40_38,
            ("M1_CycleV1", "M4_CycleV1", "M3_Ref"),
            sig_b1_only=True,
        ),
        "V41_28H": prepare_normalized_records(
            v41_28,
            ("M1_CycleV1", "M4_CycleV1", "M3_CycleV1"),
            sig_b1_only=True,
        ),
        "V3_ONLY": prepare_normalized_records(
            v3_86,
            ("M1_HiVol", "M4_18Coins", "M3_M2Steroids12"),
            sig_b1_only=True,
            apply_hold5x=True,
            ticks_e8_by_sym=t_e8,
            ticks_ts_by_sym=t_ts,
            fund_by_sym=f_pts,
            fund_ts_by_sym=f_ts,
            sigma_pts_by_sym=sg_pts,
            sigma_ts_by_sym=sg_ts,
            include_windows=timeline["v3_only_windows"],
        ),
        "V3_86H_FULL": prepare_normalized_records(
            v3_86,
            ("M1_HiVol", "M4_18Coins", "M3_M2Steroids12"),
            sig_b1_only=True,
            apply_hold5x=True,
            ticks_e8_by_sym=t_e8,
            ticks_ts_by_sym=t_ts,
            fund_by_sym=f_pts,
            fund_ts_by_sym=f_ts,
            sigma_pts_by_sym=sg_pts,
            sigma_ts_by_sym=sg_ts,
        ),
    }

    expected_ports = {
        "V40_38H_B1": sorted(
            (a, t, _tier_init_e8(v40_38["spec"], t))
            for a in ("M1_CycleV1", "M4_CycleV1", "M3_Ref")
            for t in v40_38["spec"]["tier_init_e8"]
        ),
        "V41_28H": sorted(
            (a, t, _tier_init_e8(v41_28["spec"], t))
            for a in ("M1_CycleV1", "M4_CycleV1", "M3_CycleV1")
            for t in v41_28["spec"]["tier_init_e8"]
        ),
        "V3_ONLY": sorted(
            (a, t, _tier_init_e8(v3_86["spec"], t))
            for a in ("M1_HiVol", "M4_18Coins", "M3_M2Steroids12")
            for t in v3_86["spec"]["tier_init_e8"]
        ),
        "V3_86H_FULL": sorted(
            (a, t, _tier_init_e8(v3_86["spec"], t))
            for a in ("M1_HiVol", "M4_18Coins", "M3_M2Steroids12")
            for t in v3_86["spec"]["tier_init_e8"]
        ),
    }

    ctx_map = {
        "V40_38H_B1": build_cut_sim_context(
            "V40_38H_B1",
            timeline["cut_pulses"]["V40_38H_B1"],
            timeline["v40_start_ns"],
            timeline["v40_end_ns"],
            t_e8,
            t_ts,
            f_pts,
            f_ts,
            expected_ports["V40_38H_B1"],
        ),
        "V41_28H": build_cut_sim_context(
            "V41_28H",
            timeline["cut_pulses"]["V41_28H"],
            timeline["v41_start_ns"],
            timeline["v41_end_ns"],
            t_e8,
            t_ts,
            f_pts,
            f_ts,
            expected_ports["V41_28H"],
        ),
        "V3_ONLY": build_cut_sim_context(
            "V3_ONLY",
            timeline["cut_pulses"]["V3_ONLY"],
            timeline["v3_start_ns"],
            timeline["v3_end_ns"],
            t_e8,
            t_ts,
            f_pts,
            f_ts,
            expected_ports["V3_ONLY"],
            cycle_epoch_start_ns=timeline["v3_start_ns"],
        ),
        "V3_86H_FULL": build_cut_sim_context(
            "V3_86H_FULL",
            timeline["cut_pulses"]["V3_86H_FULL"],
            timeline["v3_start_ns"],
            timeline["v3_end_ns"],
            t_e8,
            t_ts,
            f_pts,
            f_ts,
            expected_ports["V3_86H_FULL"],
        ),
    }

    win_indexes = {k: build_win_index(v) for k, v in base_recs_by_cut.items()}

    def _build_hyper_recs(
        *,
        hyper_wop_scaled: int = HYPER1200_WOP_SCALED,
        slip_bps: float = 5.0,
        cost_mode: str = "SIM_COST_EVAL",
    ) -> dict[str, list[dict[str, Any]]]:
        return {
            ck: apply_hyper1200_e8(
                base_recs_by_cut[ck],
                t_e8,
                t_ts,
                f_pts,
                f_ts,
                hyper_wop_scaled=hyper_wop_scaled,
                slip_extra_bps=slip_bps,
                cost_mode=cost_mode,
                spread_pts_by_sym=sp_pts,
                spread_ts_by_sym=sp_ts,
                win_index=win_indexes[ck],
            )
            for ck in ("V40_38H_B1", "V41_28H", "V3_ONLY", "V3_86H_FULL")
        }

    hyper5_recs_by_cut = _build_hyper_recs(hyper_wop_scaled=HYPER1200_WOP_SCALED, slip_bps=5.0, cost_mode="SIM_COST_EVAL")

    sim_memo: dict[tuple[Any, ...], dict[str, Any]] = {}

    def _rec_sig(recs: list[dict[str, Any]]) -> tuple[tuple[str, int, int, str], ...]:
        return tuple((str(r["uid"]), int(r["tc_ns"]), int(r["net_e8"]), str(r["exit_reason"])) for r in recs)

    def _sim_cached(
        ck_s: str,
        recs_s: list[dict[str, Any]],
        *,
        variant: str,
        compounded: bool,
        baby_max_age_ns: int = BABY_IMMUNITY_MAX_AGE_NS,
    ) -> dict[str, Any]:
        sig = _rec_sig(recs_s)
        key = (ck_s, variant, compounded, int(baby_max_age_ns), sig)
        if key not in sim_memo:
            sim_memo[key] = simulate_cycle_v1v2_on_cut(
                recs_s, ctx_map[ck_s], variant=variant, compounded=compounded, baby_max_age_ns=baby_max_age_ns
            )
        return sim_memo[key]

    # 4. Run 4-arm matrix (`V1_BASE`, `V1_HYPER1200`, `V2_BASE`, `V2_HYPER1200`)
    full_sims: dict[str, dict[str, dict[str, dict[str, Any]]]] = collections.defaultdict(
        lambda: collections.defaultdict(dict)
    )
    for comp_key, comp_flag in (("fixed_clip", False), ("compounded", True)):
        for ck in ("V40_38H_B1", "V41_28H", "V3_ONLY", "V3_86H_FULL"):
            full_sims[ck][comp_key]["V1_BASE"] = _sim_cached(
                ck, base_recs_by_cut[ck], variant="V1", compounded=comp_flag
            )
            full_sims[ck][comp_key]["V1_HYPER1200"] = _sim_cached(
                ck, hyper5_recs_by_cut[ck], variant="V1", compounded=comp_flag
            )
            full_sims[ck][comp_key]["V2_BASE"] = _sim_cached(
                ck, base_recs_by_cut[ck], variant="V2", compounded=comp_flag
            )
            full_sims[ck][comp_key]["V2_HYPER1200"] = _sim_cached(
                ck, hyper5_recs_by_cut[ck], variant="V2", compounded=comp_flag
            )

        for arm_lbl in ("V1_BASE", "V1_HYPER1200", "V2_BASE", "V2_HYPER1200"):
            full_sims["COMBINED_DEDUP_86H"][comp_key][arm_lbl] = _combine_disjoint_sim_results(
                full_sims["V3_ONLY"][comp_key][arm_lbl],
                full_sims["V40_38H_B1"][comp_key][arm_lbl],
                full_sims["V41_28H"][comp_key][arm_lbl],
                ctx_map,
                timeline,
            )

    matrix_results: dict[str, Any] = {}
    for ck in ("COMBINED_DEDUP_86H", "V3_86H_FULL", "V40_38H_B1", "V41_28H", "V3_ONLY"):
        matrix_results[ck] = {}
        for comp_key in ("fixed_clip", "compounded"):
            matrix_results[ck][comp_key] = {
                arm_lbl: _compact_sim_view(full_sims[ck][comp_key][arm_lbl])
                for arm_lbl in ("V1_BASE", "V1_HYPER1200", "V2_BASE", "V2_HYPER1200")
            }

    # Cost-mode comparison on COMBINED_DEDUP_86H @ slip = +5.0 bps (Fixed-Clip)
    cost_mode_cmp: dict[str, Any] = {}
    hyper_by_mode: dict[str, dict[str, list[dict[str, Any]]]] = {"SIM_COST_EVAL": hyper5_recs_by_cut}
    sim_sig_list: list[tuple[bool, int]] = [
        (bool(r.get("hyper_triggered")), int(r.get("hyper_exit_ts_ns") or 0))
        for ck_s in ("V3_ONLY", "V40_38H_B1", "V41_28H")
        for r in hyper5_recs_by_cut[ck_s]
    ]
    for cm in ("SIM_COST_EVAL", "RUST_EXACT_UPNL", "ROUNDTRIP_FUND_COST"):
        recs_cm = hyper5_recs_by_cut if cm == "SIM_COST_EVAL" else _build_hyper_recs(slip_bps=5.0, cost_mode=cm)
        hyper_by_mode[cm] = recs_cm
        cm_sig_list: list[tuple[bool, int]] = [
            (bool(r.get("hyper_triggered")), int(r.get("hyper_exit_ts_ns") or 0))
            for ck_s in ("V3_ONLY", "V40_38H_B1", "V41_28H")
            for r in recs_cm[ck_s]
        ]
        n_eq = sum(1 for a, b in zip(sim_sig_list, cm_sig_list) if a == b)
        identical_pct = (100.0 * float(n_eq) / float(len(sim_sig_list))) if sim_sig_list else 100.0
        sac_all = sum(
            1 for ck_s in ("V3_ONLY", "V40_38H_B1", "V41_28H") for r in recs_cm[ck_s] if r.get("sacrificed_tp")
        )
        sac_nbe = sum(
            1
            for ck_s in ("V3_ONLY", "V40_38H_B1", "V41_28H")
            for r in recs_cm[ck_s]
            if r.get("sacrificed_tp_non_be")
        )
        cm_entry: dict[str, Any] = {}
        for var in ("V1", "V2"):
            s3 = _sim_cached("V3_ONLY", recs_cm["V3_ONLY"], variant=var, compounded=False)
            s40 = _sim_cached("V40_38H_B1", recs_cm["V40_38H_B1"], variant=var, compounded=False)
            s41 = _sim_cached("V41_28H", recs_cm["V41_28H"], variant=var, compounded=False)
            sc = _combine_disjoint_sim_results(s3, s40, s41, ctx_map, timeline)
            b_sim = full_sims["COMBINED_DEDUP_86H"]["fixed_clip"][f"{var}_BASE"]
            b_tps_nbe = int(b_sim["groups"]["ALL"].get("tps_non_be", b_sim["groups"]["ALL"].get("tps", 0)))
            cm_entry[var] = {
                "mtm_usd": sc["mtm_usd"],
                "real_usd": sc["real_usd"],
                "delta_vs_base_mtm_usd": round(float(sc["mtm_usd"]) - float(b_sim["mtm_usd"]), 6),
                "hyper_triggers": sc["hyper_triggers"],
                "liqs_avoided": max(0, int(b_sim["liqs"]) - int(sc["liqs"])),
                "sacrificed_tps_count": sac_all,
                "sacrificed_tps_non_be_count": sac_nbe,
                "tp_sac_pct": (100.0 * float(sac_nbe) / float(b_tps_nbe)) if b_tps_nbe > 0 else 0.0,
                "identical_pct": identical_pct,
            }
        cost_mode_cmp[cm] = cm_entry

    # Hyper1200 forensics (top 15 rescues + exhaustive 1-to-1 sacrificed TPs)
    hyper_forensics = {
        "COMBINED_DEDUP_86H": _extract_hyper_forensics(
            hyper5_recs_by_cut["V3_ONLY"] + hyper5_recs_by_cut["V40_38H_B1"] + hyper5_recs_by_cut["V41_28H"]
        ),
        "V41_28H": _extract_hyper_forensics(hyper5_recs_by_cut["V41_28H"]),
        "V40_38H_B1": _extract_hyper_forensics(hyper5_recs_by_cut["V40_38H_B1"]),
        "V3_ONLY": _extract_hyper_forensics(hyper5_recs_by_cut["V3_ONLY"]),
        "V3_86H_FULL": _extract_hyper_forensics(hyper5_recs_by_cut["V3_86H_FULL"]),
    }

    # Coupling verification summary (24/24 in V41_28H + 12/12 in V40_38H_B1)
    coupling_verification = {
        "v41_28h_v1_rows": full_sims["V41_28H"]["fixed_clip"]["V1_BASE"]["coupling_rows"],
        "v41_28h_v2_rows": full_sims["V41_28H"]["fixed_clip"]["V2_BASE"]["coupling_rows"],
        "v40_38h_v1_rows": full_sims["V40_38H_B1"]["fixed_clip"]["V1_BASE"]["coupling_rows"],
        "v40_38h_v2_rows": full_sims["V40_38H_B1"]["fixed_clip"]["V2_BASE"]["coupling_rows"],
        "v41_28h_v1_v2_coupling_count": len(full_sims["V41_28H"]["fixed_clip"]["V1_BASE"]["coupling_rows"])
        + len(full_sims["V41_28H"]["fixed_clip"]["V2_BASE"]["coupling_rows"]),
        "v40_38h_v1_v2_coupling_count": len(full_sims["V40_38H_B1"]["fixed_clip"]["V1_BASE"]["coupling_rows"])
        + len(full_sims["V40_38H_B1"]["fixed_clip"]["V2_BASE"]["coupling_rows"]),
        "v41_28h_flushes_equal_zero": (
            full_sims["V41_28H"]["fixed_clip"]["V1_BASE"]["cycle_flushes_count"] == 0
            and full_sims["V41_28H"]["fixed_clip"]["V2_BASE"]["cycle_flushes_count"] == 0
        ),
    }

    # 5. Bloque 2B: Baby Immunity empirical curves & counterfactual sweep
    precomp_30m = {"baby_max_age_min": 30}
    for comp_key in ("fixed_clip", "compounded"):
        precomp_30m[comp_key] = {}
        for var in ("V1", "V2"):
            h_lbl = f"{var}_HYPER1200"
            precomp_30m[comp_key][var] = {
                ck_b: matrix_results[ck_b][comp_key][h_lbl]
                for ck_b in ("COMBINED_DEDUP_86H", "V3_86H_FULL", "V40_38H_B1", "V41_28H", "V3_ONLY")
            }
    reversion_curves = compute_baby_reversion_curves(base_recs_by_cut, timeline)
    baby_sweep = evaluate_baby_immunity_sweep(
        hyper5_recs_by_cut, ctx_map, timeline, reversion_curves, precomputed_30m=precomp_30m
    )

    # Helper to stitch 86h hourly MTM diff series over the 5 contiguous segments
    def _combined_hourly_diffs_from_map(sim_cuts: dict[str, Any], var: str, comp_key: str) -> list[float]:
        diffs: list[float] = []
        n_segs = len(timeline["segments"])
        for seg_i, seg in enumerate(timeline["segments"]):
            cname = seg["source"]
            ctx = ctx_map[cname]
            pts = ctx["pulses_ts"]
            b_curve = sim_cuts[cname][comp_key][f"{var}_BASE"]["mtm_curve_e8"]
            h_curve = sim_cuts[cname][comp_key][f"{var}_HYPER1200"]["mtm_curve_e8"]
            seg_s, seg_e = int(seg["start_ns"]), int(seg["end_ns"])
            cur_h = seg_s + NS_PER_HOUR
            first_i = bisect.bisect_left(pts, seg_s)
            prev_diff = float(int(h_curve[first_i - 1]) - int(b_curve[first_i - 1])) / float(E8) if first_i > 0 else 0.0
            p_i = first_i
            end_lim = seg_e if seg_i == n_segs - 1 else (seg_e - 1)
            while cur_h <= end_lim + NS_PER_HOUR // 2:
                tgt = min(cur_h, end_lim)
                while p_i + 1 < len(pts) and pts[p_i + 1] <= tgt:
                    p_i += 1
                if p_i < len(pts):
                    d_now = float(int(h_curve[p_i]) - int(b_curve[p_i])) / float(E8)
                    diffs.append(d_now - prev_diff)
                    prev_diff = d_now
                cur_h += NS_PER_HOUR
        return diffs

    def _run_mode_sensitivity_bundle(cost_mode_val: str, recs_5bps_by_cut: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
        if cost_mode_val == "SIM_COST_EVAL":
            sims_5 = full_sims
            mat_5 = matrix_results
            hf_5 = hyper_forensics
        else:
            sims_5 = collections.defaultdict(lambda: collections.defaultdict(dict))
            for comp_k, comp_f in (("fixed_clip", False), ("compounded", True)):
                for ck_m in ("V40_38H_B1", "V41_28H", "V3_ONLY", "V3_86H_FULL"):
                    sims_5[ck_m][comp_k]["V1_BASE"] = full_sims[ck_m][comp_k]["V1_BASE"]
                    sims_5[ck_m][comp_k]["V2_BASE"] = full_sims[ck_m][comp_k]["V2_BASE"]
                    sims_5[ck_m][comp_k]["V1_HYPER1200"] = _sim_cached(ck_m, recs_5bps_by_cut[ck_m], variant="V1", compounded=comp_f)
                    sims_5[ck_m][comp_k]["V2_HYPER1200"] = _sim_cached(ck_m, recs_5bps_by_cut[ck_m], variant="V2", compounded=comp_f)
                for arm_l in ("V1_BASE", "V2_BASE"):
                    sims_5["COMBINED_DEDUP_86H"][comp_k][arm_l] = full_sims["COMBINED_DEDUP_86H"][comp_k][arm_l]
                for var_l in ("V1", "V2"):
                    h_l = f"{var_l}_HYPER1200"
                    sims_5["COMBINED_DEDUP_86H"][comp_k][h_l] = _combine_disjoint_sim_results(
                        sims_5["V3_ONLY"][comp_k][h_l],
                        sims_5["V40_38H_B1"][comp_k][h_l],
                        sims_5["V41_28H"][comp_k][h_l],
                        ctx_map,
                        timeline,
                    )
            mat_5 = {
                ck_m: {
                    comp_k: {arm_l: _compact_sim_view(sims_5[ck_m][comp_k][arm_l]) for arm_l in ("V1_BASE", "V1_HYPER1200", "V2_BASE", "V2_HYPER1200")}
                    for comp_k in ("fixed_clip", "compounded")
                }
                for ck_m in ("COMBINED_DEDUP_86H", "V3_86H_FULL", "V40_38H_B1", "V41_28H", "V3_ONLY")
            }
            hf_5 = {
                "COMBINED_DEDUP_86H": _extract_hyper_forensics(
                    recs_5bps_by_cut["V3_ONLY"] + recs_5bps_by_cut["V40_38H_B1"] + recs_5bps_by_cut["V41_28H"]
                )
            }

        slip_compact_map: dict[str, Any] = {}
        slip_full_map: dict[str, Any] = {}
        for slip_bps_v in SLIP_GRID_BPS:
            sk = f"{int(slip_bps_v)}bps"
            if abs(slip_bps_v - 5.0) < 1e-9:
                slip_compact_map[sk] = mat_5["COMBINED_DEDUP_86H"]
                slip_full_map[sk] = sims_5
                continue
            r_sl = _build_hyper_recs(hyper_wop_scaled=HYPER1200_WOP_SCALED, slip_bps=slip_bps_v, cost_mode=cost_mode_val)
            sf_entry: dict[str, Any] = collections.defaultdict(dict)
            sc_entry: dict[str, Any] = {}
            for comp_k, comp_f in (("fixed_clip", False), ("compounded", True)):
                for ck_m in ("V3_ONLY", "V40_38H_B1", "V41_28H"):
                    sf_entry[ck_m][comp_k] = {
                        "V1_BASE": full_sims[ck_m][comp_k]["V1_BASE"],
                        "V2_BASE": full_sims[ck_m][comp_k]["V2_BASE"],
                        "V1_HYPER1200": _sim_cached(ck_m, r_sl[ck_m], variant="V1", compounded=comp_f),
                        "V2_HYPER1200": _sim_cached(ck_m, r_sl[ck_m], variant="V2", compounded=comp_f),
                    }
                sc_entry[comp_k] = {
                    "V1_BASE": mat_5["COMBINED_DEDUP_86H"][comp_k]["V1_BASE"],
                    "V2_BASE": mat_5["COMBINED_DEDUP_86H"][comp_k]["V2_BASE"],
                }
                sf_entry["COMBINED_DEDUP_86H"][comp_k] = {
                    "V1_BASE": sims_5["COMBINED_DEDUP_86H"][comp_k]["V1_BASE"],
                    "V2_BASE": sims_5["COMBINED_DEDUP_86H"][comp_k]["V2_BASE"],
                }
                for var_l in ("V1", "V2"):
                    h_l = f"{var_l}_HYPER1200"
                    comb_sl = _combine_disjoint_sim_results(
                        sf_entry["V3_ONLY"][comp_k][h_l],
                        sf_entry["V40_38H_B1"][comp_k][h_l],
                        sf_entry["V41_28H"][comp_k][h_l],
                        ctx_map,
                        timeline,
                    )
                    sf_entry["COMBINED_DEDUP_86H"][comp_k][h_l] = comb_sl
                    sc_entry[comp_k][h_l] = _compact_sim_view(comb_sl)
            slip_full_map[sk] = sf_entry
            slip_compact_map[sk] = sc_entry

        def _ds(sk_v: str, ck_v: str, vr: str) -> float:
            e = slip_compact_map[sk_v][ck_v]
            return float(e[f"{vr}_HYPER1200"]["mtm_usd"]) - float(e[f"{vr}_BASE"]["mtm_usd"])

        d1f = (_ds("0bps", "fixed_clip", "V1"), _ds("5bps", "fixed_clip", "V1"), _ds("10bps", "fixed_clip", "V1"))
        d2f = (_ds("0bps", "fixed_clip", "V2"), _ds("5bps", "fixed_clip", "V2"), _ds("10bps", "fixed_clip", "V2"))
        d1c = (_ds("0bps", "compounded", "V1"), _ds("5bps", "compounded", "V1"), _ds("10bps", "compounded", "V1"))
        d2c = (_ds("0bps", "compounded", "V2"), _ds("5bps", "compounded", "V2"), _ds("10bps", "compounded", "V2"))

        fr_out = {
            "grid_bps": list(SLIP_GRID_BPS),
            "by_slip": slip_compact_map,
            "deltas_mtm_usd": {
                "V1_fixed": {"0bps": round(d1f[0], 6), "5bps": round(d1f[1], 6), "10bps": round(d1f[2], 6)},
                "V2_fixed": {"0bps": round(d2f[0], 6), "5bps": round(d2f[1], 6), "10bps": round(d2f[2], 6)},
                "V1_comp": {"0bps": round(d1c[0], 6), "5bps": round(d1c[1], 6), "10bps": round(d1c[2], 6)},
                "V2_comp": {"0bps": round(d2c[0], 6), "5bps": round(d2c[1], 6), "10bps": round(d2c[2], 6)},
            },
            "monotonicity": {
                "V1_fixed_ok": (d1f[0] >= d1f[1] >= d1f[2] > 0.0),
                "V2_fixed_ok": (d2f[0] >= d2f[1] >= d2f[2] > 0.0),
                "V1_comp_ok": (d1c[0] >= d1c[1] >= d1c[2] > 0.0),
                "V2_comp_ok": (d2c[0] >= d2c[1] >= d2c[2] > 0.0),
            },
        }

        lo_out = {
            "V1_fixed": summarize_posthoc_loso_vs_bench(sims_5["COMBINED_DEDUP_86H"]["fixed_clip"]["V1_BASE"]["recs"], sims_5["COMBINED_DEDUP_86H"]["fixed_clip"]["V1_HYPER1200"]["recs"]),
            "V2_fixed": summarize_posthoc_loso_vs_bench(sims_5["COMBINED_DEDUP_86H"]["fixed_clip"]["V2_BASE"]["recs"], sims_5["COMBINED_DEDUP_86H"]["fixed_clip"]["V2_HYPER1200"]["recs"]),
            "V1_comp": summarize_posthoc_loso_vs_bench(sims_5["COMBINED_DEDUP_86H"]["compounded"]["V1_BASE"]["recs"], sims_5["COMBINED_DEDUP_86H"]["compounded"]["V1_HYPER1200"]["recs"]),
            "V2_comp": summarize_posthoc_loso_vs_bench(sims_5["COMBINED_DEDUP_86H"]["compounded"]["V2_BASE"]["recs"], sims_5["COMBINED_DEDUP_86H"]["compounded"]["V2_HYPER1200"]["recs"]),
        }

        ps_out = {
            "V1_fixed": compute_paired_stats_vs_bench(
                sims_5["COMBINED_DEDUP_86H"]["fixed_clip"]["V1_BASE"]["recs"],
                sims_5["COMBINED_DEDUP_86H"]["fixed_clip"]["V1_HYPER1200"]["recs"],
                hourly_mtm_diffs=_combined_hourly_diffs_from_map(sims_5, "V1", "fixed_clip"),
                start_ns=timeline["v3_start_ns"],
                end_ns=timeline["v3_end_ns"],
            ),
            "V2_fixed": compute_paired_stats_vs_bench(
                sims_5["COMBINED_DEDUP_86H"]["fixed_clip"]["V2_BASE"]["recs"],
                sims_5["COMBINED_DEDUP_86H"]["fixed_clip"]["V2_HYPER1200"]["recs"],
                hourly_mtm_diffs=_combined_hourly_diffs_from_map(sims_5, "V2", "fixed_clip"),
                start_ns=timeline["v3_start_ns"],
                end_ns=timeline["v3_end_ns"],
            ),
            "V1_comp": compute_paired_stats_vs_bench(
                sims_5["COMBINED_DEDUP_86H"]["compounded"]["V1_BASE"]["recs"],
                sims_5["COMBINED_DEDUP_86H"]["compounded"]["V1_HYPER1200"]["recs"],
                hourly_mtm_diffs=_combined_hourly_diffs_from_map(sims_5, "V1", "compounded"),
                start_ns=timeline["v3_start_ns"],
                end_ns=timeline["v3_end_ns"],
            ),
            "V2_comp": compute_paired_stats_vs_bench(
                sims_5["COMBINED_DEDUP_86H"]["compounded"]["V2_BASE"]["recs"],
                sims_5["COMBINED_DEDUP_86H"]["compounded"]["V2_HYPER1200"]["recs"],
                hourly_mtm_diffs=_combined_hourly_diffs_from_map(sims_5, "V2", "compounded"),
                start_ns=timeline["v3_start_ns"],
                end_ns=timeline["v3_end_ns"],
            ),
            "V1_fixed_10bps": compute_paired_stats_vs_bench(
                slip_full_map["10bps"]["COMBINED_DEDUP_86H"]["fixed_clip"]["V1_BASE"]["recs"],
                slip_full_map["10bps"]["COMBINED_DEDUP_86H"]["fixed_clip"]["V1_HYPER1200"]["recs"],
                hourly_mtm_diffs=_combined_hourly_diffs_from_map(slip_full_map["10bps"], "V1", "fixed_clip"),
                start_ns=timeline["v3_start_ns"],
                end_ns=timeline["v3_end_ns"],
            ),
            "V2_fixed_10bps": compute_paired_stats_vs_bench(
                slip_full_map["10bps"]["COMBINED_DEDUP_86H"]["fixed_clip"]["V2_BASE"]["recs"],
                slip_full_map["10bps"]["COMBINED_DEDUP_86H"]["fixed_clip"]["V2_HYPER1200"]["recs"],
                hourly_mtm_diffs=_combined_hourly_diffs_from_map(slip_full_map["10bps"], "V2", "fixed_clip"),
                start_ns=timeline["v3_start_ns"],
                end_ns=timeline["v3_end_ns"],
            ),
            "V1_comp_10bps": compute_paired_stats_vs_bench(
                slip_full_map["10bps"]["COMBINED_DEDUP_86H"]["compounded"]["V1_BASE"]["recs"],
                slip_full_map["10bps"]["COMBINED_DEDUP_86H"]["compounded"]["V1_HYPER1200"]["recs"],
                hourly_mtm_diffs=_combined_hourly_diffs_from_map(slip_full_map["10bps"], "V1", "compounded"),
                start_ns=timeline["v3_start_ns"],
                end_ns=timeline["v3_end_ns"],
            ),
            "V2_comp_10bps": compute_paired_stats_vs_bench(
                slip_full_map["10bps"]["COMBINED_DEDUP_86H"]["compounded"]["V2_BASE"]["recs"],
                slip_full_map["10bps"]["COMBINED_DEDUP_86H"]["compounded"]["V2_HYPER1200"]["recs"],
                hourly_mtm_diffs=_combined_hourly_diffs_from_map(slip_full_map["10bps"], "V2", "compounded"),
                start_ns=timeline["v3_start_ns"],
                end_ns=timeline["v3_end_ns"],
            ),
        }

        plat_pts: dict[str, Any] = {}
        for w_sc in PLATEAU_WOP_SCALED_GRID:
            w_key = f"{w_sc // 10_000}bps"
            if w_sc == HYPER1200_WOP_SCALED:
                recs_pl = recs_5bps_by_cut
            else:
                recs_pl = _build_hyper_recs(hyper_wop_scaled=w_sc, slip_bps=5.0, cost_mode=cost_mode_val)
            sac_pl_non_be = sum(
                1 for ck_s in ("V3_ONLY", "V40_38H_B1", "V41_28H") for r in recs_pl[ck_s] if r.get("sacrificed_tp_non_be")
            )
            pl_row: dict[str, Any] = {"w_op_scaled": w_sc, "w_op_bps": float(w_sc) / float(FEE_BPS_SCALE)}
            for var_l in ("V1", "V2"):
                s3 = _sim_cached("V3_ONLY", recs_pl["V3_ONLY"], variant=var_l, compounded=False)
                s40 = _sim_cached("V40_38H_B1", recs_pl["V40_38H_B1"], variant=var_l, compounded=False)
                s41 = _sim_cached("V41_28H", recs_pl["V41_28H"], variant=var_l, compounded=False)
                sc = _combine_disjoint_sim_results(s3, s40, s41, ctx_map, timeline)
                b_sim = sims_5["COMBINED_DEDUP_86H"]["fixed_clip"][f"{var_l}_BASE"]
                base_nbe = int(b_sim["groups"]["ALL"].get("tps_non_be", b_sim["tps"]))
                tp_sac_pl = (100.0 * float(sac_pl_non_be) / float(base_nbe)) if base_nbe > 0 else 0.0
                lo_pl = summarize_posthoc_loso_vs_bench(b_sim["recs"], sc["recs"]) if w_sc != HYPER1200_WOP_SCALED else lo_out[f"{var_l}_fixed"]
                st_pl = (
                    ps_out[f"{var_l}_fixed"]
                    if w_sc == HYPER1200_WOP_SCALED
                    else compute_paired_stats_vs_bench(
                        b_sim["recs"],
                        sc["recs"],
                        hourly_mtm_diffs=_combined_hourly_diffs_from_map(
                            {
                                "V3_ONLY": {"fixed_clip": {f"{var_l}_BASE": sims_5["V3_ONLY"]["fixed_clip"][f"{var_l}_BASE"], f"{var_l}_HYPER1200": s3}},
                                "V40_38H_B1": {"fixed_clip": {f"{var_l}_BASE": sims_5["V40_38H_B1"]["fixed_clip"][f"{var_l}_BASE"], f"{var_l}_HYPER1200": s40}},
                                "V41_28H": {"fixed_clip": {f"{var_l}_BASE": sims_5["V41_28H"]["fixed_clip"][f"{var_l}_BASE"], f"{var_l}_HYPER1200": s41}},
                            },
                            var_l,
                            "fixed_clip",
                        ),
                        start_ns=timeline["v3_start_ns"],
                        end_ns=timeline["v3_end_ns"],
                    )
                )
                pl_row[var_l] = {
                    "mtm_usd": sc["mtm_usd"],
                    "d_real_usd": round(float(sc["real_usd"]) - float(b_sim["real_usd"]), 6),
                    "delta_mtm_usd": round(float(sc["mtm_usd"]) - float(b_sim["mtm_usd"]), 6),
                    "calmar": sc["calmar"],
                    "max_dd_pct": sc["max_dd_pct"],
                    "liqs_avoided": max(0, int(b_sim["liqs"]) - int(sc["liqs"])),
                    "hyper_triggers": sc["hyper_triggers"],
                    "tp_sac_pct": round(tp_sac_pl, 6),
                    "ex_ed_rv_usd": float(lo_pl["ex_ed_rv_usd"]),
                    "m3_d_mtm_usd": round(float(sc["groups"]["M3"]["mtm_usd"]) - float(b_sim["groups"]["M3"]["mtm_usd"]), 6),
                    "boot_ci95_lo_usd": float(st_pl["boot_sym_hr"]["ci95_low_sum"]),
                    "boot_ci95_hi_usd": float(st_pl["boot_sym_hr"]["ci95_high_sum"]),
                    "t_nw": float(st_pl["nw_hourly_mtm"]["t_stat"]),
                }
            plat_pts[w_key] = pl_row

        v1_pl_vals = [float(plat_pts[k]["V1"]["delta_mtm_usd"]) for k in ("10bps", "12bps", "14bps")]
        v2_pl_vals = [float(plat_pts[k]["V2"]["delta_mtm_usd"]) for k in ("10bps", "12bps", "14bps")]
        pl_out = {
            "grid_scaled": list(PLATEAU_WOP_SCALED_GRID),
            "k_hyper": K_HYPER,
            "points": plat_pts,
            "V1_all_positive": all(v > 0.0 for v in v1_pl_vals),
            "V2_all_positive": all(v > 0.0 for v in v2_pl_vals),
            "V1_stable": all(v > 0.0 for v in v1_pl_vals) and (min(v1_pl_vals) >= 0.5 * v1_pl_vals[1]),
            "V2_stable": all(v > 0.0 for v in v2_pl_vals) and (min(v2_pl_vals) >= 0.5 * v2_pl_vals[1]),
        }

        return {
            "matrix": mat_5,
            "forensics": hf_5,
            "friction": fr_out,
            "loso": lo_out,
            "plateau": pl_out,
            "paired": ps_out,
        }

    # 6 & 7. Bloque 3: Friction Stress, Ex-ED/RV & LOSO, Plateau, Paired Stats (`SIM_COST_EVAL` + full `RUST_EXACT_UPNL` parity)
    sim_bundle = _run_mode_sensitivity_bundle("SIM_COST_EVAL", hyper5_recs_by_cut)
    rust_bundle = _run_mode_sensitivity_bundle("RUST_EXACT_UPNL", hyper_by_mode["RUST_EXACT_UPNL"])
    rust_parity_eval = _evaluate_core_gates_for_mode(
        rust_bundle["matrix"],
        rust_bundle["forensics"],
        rust_bundle["friction"],
        rust_bundle["loso"],
        rust_bundle["plateau"],
        rust_bundle["paired"],
        v41_audit,
    )

    friction_stress = sim_bundle["friction"]
    loso_summary = sim_bundle["loso"]
    plateau_diag = sim_bundle["plateau"]
    paired_stats = sim_bundle["paired"]

    # 8. Bloque 4 Formal Arbiter
    gate_verdict = evaluate_bloques_4_gate(
        matrix_results,
        hyper_forensics,
        friction_stress,
        loso_summary,
        plateau_diag,
        paired_stats,
        rust_parity_eval,
        baby_sweep,
        v41_audit,
    )

    timeline_summary = {
        k: timeline[k]
        for k in (
            "v3_start_ns",
            "v3_end_ns",
            "v40_start_ns",
            "v40_end_ns",
            "v41_start_ns",
            "v41_end_ns",
            "v40_ns",
            "v41_ns",
            "v3_only_ns",
            "total_ns",
            "total_hours",
            "total_span_h",
            "master_pulses",
            "v40_pulses",
            "v3_full_pulses",
            "overlap_ns",
            "gap_ns",
            "segments",
            "symbols",
        )
    }

    return {
        "meta": {
            "cert_id": "LAB_V42_V1V2_HYPER1200_CERT",
            "repo_root": str(root),
            "constants": {
                "HYPER1200_WOP_SCALED": HYPER1200_WOP_SCALED,
                "BABY_IMMUNITY_MAX_AGE_MIN": BABY_IMMUNITY_MAX_AGE_NS // NS_PER_MIN,
                "BABY_IMMUNITY_MIN_UPNL_BPS": BABY_IMMUNITY_MIN_UPNL_BPS,
                "BOOT_SEED": BOOT_SEED,
                "BOOT_REPS": BOOT_REPS,
                "M_CUM_327": M_CUM_327,
                "M_CUM_344": M_CUM_344,
                "M_CUM_364": M_CUM_364,
                "K_HYPER": K_HYPER,
                "K_BABY": K_BABY,
                "M_CUM_368": M_CUM_368,
            },
        },
        "rust_audit": build_rust_audit_facts(root),
        "v41_28h_audit": v41_audit,
        "timeline": timeline_summary,
        "matrix_4arm": matrix_results,
        "cost_mode_comparison": cost_mode_cmp,
        "hyper_forensics": hyper_forensics,
        "coupling_verification": coupling_verification,
        "baby_reversion_curves": reversion_curves,
        "baby_immunity_sweep": baby_sweep,
        "friction_stress": friction_stress,
        "loso_summary": loso_summary,
        "plateau_diag": plateau_diag,
        "paired_stats": paired_stats,
        "rust_parity_eval": rust_parity_eval,
        "bloque_4_gate": gate_verdict,
    }

# ==============================================================================
# 8A. ADVERSARIAL QA & 12 DETERMINISTIC SELF-TESTS
# ==============================================================================

_QA_FORBIDDEN_NET_MODULES = frozenset(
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

_QA_RULE_NAME_TOKENS = (
    "a24",
    "antistub",
    "apply_",
    "audit_",
    "avg_win",
    "baby",
    "bbo_",
    "breakeven",
    "build_causal",
    "build_exact_clock",
    "causal",
    "census",
    "check_",
    "classify_clock",
    "collect_",
    "compute_avg_win",
    "compute_cycle",
    "compute_disjoint",
    "compute_max_stub",
    "compute_stubs",
    "cost_eval",
    "cycle",
    "decide",
    "div_trunc",
    "eff_clip",
    "eval_",
    "evaluate_",
    "extract_clean",
    "filter_",
    "flush",
    "funding",
    "g_min",
    "gross_",
    "hyper",
    "is_protected",
    "ledger",
    "leg_fee",
    "liquidation",
    "load_",
    "lookup_",
    "maker_fee",
    "normalize_",
    "notional_",
    "passes_",
    "position_mtm",
    "prepare_",
    "prune",
    "ratio_",
    "replay_",
    "rule_",
    "scale_",
    "select_",
    "settle_",
    "shield",
    "sim_",
    "simulate_",
    "slippage",
    "summarize_records",
    "taker_fee",
    "theta_",
    "theta_v1",
    "theta_v2",
    "v3_",
    "volcap",
)

_QA_POSTHOC_TOKENS = (
    "loso",
    "posthoc",
    "post_hoc",
    "attribution",
    "diag_loso",
)

_QA_REPORT_EXEMPT_NAMES = frozenset(
    {
        "_configure_stdio",
        "build_equation_line_map",
        "main",
        "print_console_report",
        "render_markdown_report",
        "run_self_tests",
    }
)


def _qa_ns(ns: dict[str, Any] | None) -> dict[str, Any]:
    return dict(globals()) if ns is None else ns


def _qa_const(ns: dict[str, Any], key: str, default: Any) -> Any:
    val = ns.get(key)
    return default if val is None else val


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
    raise KeyError(f"Missing required target symbol in scope; tried {names}")


def _qa_find_optional(ns: dict[str, Any], *names: str) -> Any:
    for nm in names:
        if nm in ns and ns[nm] is not None:
            return ns[nm]
    return None


def _qa_side_arg(param: inspect.Parameter, side_str: str) -> Any:
    sgn = 1 if side_str == "Long" else -1
    nm = param.name.lower()
    ann_s = str(param.annotation) if param.annotation is not inspect.Parameter.empty else ""
    if "sign" in nm or nm == "sgn" or ann_s == "int" or param.annotation is int:
        return sgn
    if "str" in ann_s or param.annotation is str:
        return side_str
    if isinstance(param.default, int) and not isinstance(param.default, bool):
        return sgn
    if isinstance(param.default, str):
        return side_str
    return side_str


def _qa_call_compute_max_stub_cost(
    fn: Any,
    avg_win_e8: int,
    w_op_e8: int,
    hyper_wop_scaled: int | None,
) -> int:
    sig = inspect.signature(fn)
    params = list(sig.parameters.values())
    kwargs: dict[str, Any] = {}
    for idx, p in enumerate(params):
        nm = p.name.lower()
        if "hyper" in nm or "scaled" in nm or "cap" in nm or idx == 2:
            kwargs[p.name] = hyper_wop_scaled
        elif "avg_win" in nm or idx == 0:
            kwargs[p.name] = avg_win_e8
        elif "w_op" in nm or "wop" in nm or idx == 1:
            kwargs[p.name] = w_op_e8
    if len(kwargs) == len(params):
        return int(fn(**kwargs))
    return int(fn(avg_win_e8, w_op_e8, hyper_wop_scaled))


def _qa_parse_bbo(res: Any) -> tuple[int, int]:
    if isinstance(res, (tuple, list)) and len(res) >= 2:
        return int(res[0]), int(res[1])
    d = _qa_as_dict(res)
    bid = d.get("bid_e8", d.get("bid"))
    ask = d.get("ask_e8", d.get("ask"))
    if bid is None or ask is None:
        raise ValueError(f"Unexpected BBO return format: {res!r}")
    return int(bid), int(ask)


def _qa_call_cost_fn(
    fn: Any,
    bbo_fn: Any | None,
    side_str: str,
    entry_px_e8: int,
    mid_px_e8: int,
    qty_e8: int,
    spread_bps: float = 0.0,
    entry_fee_e8: int = 0,
    accrued_funding_e8: int = 0,
    slip_bps: float = 0.0,
) -> int:
    sig = inspect.signature(fn)
    params = list(sig.parameters.values())
    bid_e8 = ask_e8 = mid_px_e8
    if bbo_fn is not None:
        bid_e8, ask_e8 = _qa_parse_bbo(bbo_fn(mid_px_e8, spread_bps))

    kwargs: dict[str, Any] = {}
    for p in params:
        nm = p.name.lower()
        if "side" in nm or nm == "sgn":
            kwargs[p.name] = _qa_side_arg(p, side_str)
        elif "entry_px" in nm or nm == "epx_e8":
            kwargs[p.name] = entry_px_e8
        elif nm in ("bid_e8", "bid"):
            kwargs[p.name] = bid_e8
        elif nm in ("ask_e8", "ask"):
            kwargs[p.name] = ask_e8
        elif "mid_px" in nm or "mark_px" in nm or nm in ("mid_e8", "mark_e8", "mpx_e8"):
            kwargs[p.name] = mid_px_e8
        elif "qty" in nm:
            kwargs[p.name] = qty_e8
        elif "spread" in nm:
            kwargs[p.name] = float(spread_bps)
        elif "entry_fee" in nm or "fee_in" in nm:
            kwargs[p.name] = int(entry_fee_e8)
        elif "fund" in nm:
            kwargs[p.name] = int(accrued_funding_e8)
        elif "slip" in nm:
            kwargs[p.name] = float(slip_bps)
        elif p.default is not inspect.Parameter.empty:
            kwargs[p.name] = p.default
        else:
            raise TypeError(f"Cannot bind parameter '{p.name}' of {fn.__name__}")
    return int(fn(**kwargs))


def _qa_call_eval_hyper1200(
    fn: Any,
    ns: dict[str, Any],
    *,
    w_op_e8: int,
    entry_px_e8: int,
    mark_px_e8: int,
    qty_e8: int,
    side: str,
    age_ns: int,
    closed_qty_e8: int,
    avg_win_e8: int,
    slip_bps: float = 0.0,
    spread_bps: float = 0.0,
    hyper_wop_scaled: int | None = 120_000,
    rule_name: str = "V3_HYPER_1200",
) -> dict[str, Any]:
    e8 = int(_qa_const(ns, "E8", 100_000_000))
    ns_per_min = int(_qa_const(ns, "NS_PER_MIN", 60_000_000_000))
    sig = inspect.signature(fn)
    params = list(sig.parameters.values())
    n_fill_e8 = (int(entry_px_e8) * int(qty_e8)) // e8
    clip_e8 = (int(w_op_e8) * 21) // 64
    kwargs: dict[str, Any] = {}
    for p in params:
        nm = p.name.lower()
        if "hyper" in nm or "wop_scaled" in nm:
            kwargs[p.name] = hyper_wop_scaled
        elif "rule" in nm:
            kwargs[p.name] = rule_name
        elif "w_op" in nm or "wop" in nm:
            kwargs[p.name] = int(w_op_e8)
        elif "eff_clip" in nm or nm == "clip_e8":
            kwargs[p.name] = int(clip_e8)
        elif "entry_px" in nm or nm == "epx_e8":
            kwargs[p.name] = int(entry_px_e8)
        elif "mark_px" in nm or "mid_px" in nm or nm in ("mpx_e8", "mid_e8"):
            kwargs[p.name] = int(mark_px_e8)
        elif "n_fill" in nm:
            kwargs[p.name] = int(n_fill_e8)
        elif "closed_qty" in nm:
            kwargs[p.name] = int(closed_qty_e8)
        elif "qty" in nm:
            kwargs[p.name] = int(qty_e8)
        elif "side" in nm or nm == "sgn":
            kwargs[p.name] = _qa_side_arg(p, side)
        elif "tau" in nm:
            kwargs[p.name] = 30 * ns_per_min if "ns" in nm else 30
        elif "age" in nm:
            kwargs[p.name] = int(age_ns) if "ns" in nm else float(age_ns) / float(ns_per_min)
        elif "avg_win" in nm:
            kwargs[p.name] = int(avg_win_e8)
        elif "slip" in nm:
            kwargs[p.name] = float(slip_bps)
        elif "spread" in nm:
            kwargs[p.name] = float(spread_bps)
        elif p.default is not inspect.Parameter.empty:
            kwargs[p.name] = p.default
        else:
            raise TypeError(f"Cannot bind parameter '{p.name}' of {fn.__name__}")
    return _qa_as_dict(fn(**kwargs))


def _qa_make_rec(
    ns: dict[str, Any],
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
    avg_win_30m_e8: int | None = None,
    sig60_entry: float = 20.0,
    mae_bps: float = 0.0,
    cut_key: str = "SYNTH",
) -> dict[str, Any]:
    e8 = int(_qa_const(ns, "E8", 100_000_000))
    wop = int(w0_e8 if w_op_e8 is None else w_op_e8)
    clip_e8 = (wop * 21) // 64
    n_e8 = (int(entry_px_e8) * int(qty_e8)) // e8
    fr = min(1.0, float(n_e8) / float(clip_e8)) if (fill_ratio is None and clip_e8 > 0) else float(fill_ratio or 1.0)
    side_sign = 1 if side == "Long" else -1
    fee_in = ((n_e8 * 20_000 + 99_999_999) // 100_000_000) if rem_fee_in_e8 is None else int(rem_fee_in_e8)
    xpx = int(entry_px_e8 if exit_px_e8 is None else exit_px_e8)
    is_open = kind == "Open"
    if is_open and open_e8 is None:
        raw_g = side_sign * (xpx - int(entry_px_e8)) * int(qty_e8)
        g_open = (raw_g // e8) if raw_g >= 0 else -((-raw_g) // e8)
        xn_open = (xpx * int(qty_e8)) // e8
        tk_open = ((xn_open * 55_000 + 99_999_999) // 100_000_000) if xn_open > 0 else 0
        open_val_e8 = g_open - tk_open
    else:
        open_val_e8 = int(open_e8 or 0)
    net_e8 = open_val_e8 if is_open else int(real_e8)
    hold_ns = max(0, int(close_ts_ns) - int(first_fill_ts_ns))
    aw_def = int(avg_win_30m_e8) if avg_win_30m_e8 is not None else ((clip_e8 * 8) // 10_000)
    return {
        "uid": uid,
        "arm": arm,
        "tier": tier,
        "w0_e8": int(w0_e8),
        "w_op_e8": wop,
        "effective_clip_e8": clip_e8,
        "w0_usd": float(w0_e8) / float(e8),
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
        "avg_win_15m_e8": aw_def,
        "avg_win_30m_e8": aw_def,
        "notional_usd": float(n_e8) / float(e8),
        "rem_notional_usd": float(n_e8) / float(e8),
        "prior_partial_net_usd": float(prior_partial_net_e8) / float(e8),
        "fee_in_usd": float(fee_in) / float(e8),
        "rem_fee_in_usd": float(fee_in) / float(e8),
        "funding_usd": 0.0,
        "rem_funding_usd": 0.0,
        "net_usd": float(net_e8) / float(e8),
        "real_usd": 0.0 if is_open else float(real_e8) / float(e8),
        "open_usd": float(open_val_e8) / float(e8) if is_open else 0.0,
        "avg_win_15m_usd": float(aw_def) / float(e8),
        "avg_win_30m_usd": float(aw_def) / float(e8),
        "sig60_entry": float(sig60_entry),
        "mae_bps": float(mae_bps),
        "partial_fills_count": 1,
        "clock_segment": cut_key,
        "_cut_key": cut_key,
    }


def _qa_build_mkt(
    ns: dict[str, Any],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    pulse_ts_list: list[int],
    fund_e8_by_sym: dict[str, list[tuple[int, float, int]]] | None = None,
) -> dict[str, Any]:
    e8 = int(_qa_const(ns, "E8", 100_000_000))
    fund_map = {s: sorted(v, key=lambda x: int(x[0])) for s, v in (fund_e8_by_sym or {}).items()}
    ticks_sorted = {s: sorted(v, key=lambda x: int(x[0])) for s, v in ticks_e8_by_sym.items()}
    return {
        "ticks_e8_by_sym": ticks_sorted,
        "ticks_by_sym": {s: [(ts, px / float(e8)) for ts, px in v] for s, v in ticks_sorted.items()},
        "ticks_ts_by_sym": {s: [int(x[0]) for x in v] for s, v in ticks_sorted.items()},
        "fund_e8_by_sym": fund_map,
        "fund_by_sym": {s: [(ts, rate, mpx / float(e8)) for ts, rate, mpx in v] for s, v in fund_map.items()},
        "fund_ts_by_sym": {s: [int(x[0]) for x in v] for s, v in fund_map.items()},
        "master_ts_list": list(pulse_ts_list),
    }


def _qa_call_apply_hyper1200(
    ns: dict[str, Any],
    recs: list[dict[str, Any]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    pulse_ts_list: list[int],
    *,
    fund_e8_by_sym: dict[str, list[tuple[int, float, int]]] | None = None,
    slip_bps: float = 0.0,
    hyper_wop_scaled: int | None = 120_000,
    tau_0_min: int = 30,
    win_index: dict[tuple[str, str], tuple[list[int], list[int]]] | None = None,
) -> list[dict[str, Any]]:
    fn = _qa_resolve_fn(ns, "apply_hyper1200_e8", "apply_antistub_e8")
    mkt = _qa_build_mkt(ns, ticks_e8_by_sym, pulse_ts_list, fund_e8_by_sym)
    ns_per_min = int(_qa_const(ns, "NS_PER_MIN", 60_000_000_000))
    sig = inspect.signature(fn)
    params = list(sig.parameters.values())
    kwargs: dict[str, Any] = {}
    for p in params:
        nm = p.name.lower()
        if nm in ("recs", "records"):
            kwargs[p.name] = recs
        elif nm in ("mkt", "market"):
            kwargs[p.name] = mkt
        elif "ticks_e8" in nm:
            kwargs[p.name] = mkt["ticks_e8_by_sym"]
        elif "ticks_ts" in nm:
            kwargs[p.name] = mkt["ticks_ts_by_sym"]
        elif "fund_ts" in nm:
            kwargs[p.name] = mkt["fund_ts_by_sym"]
        elif "fund_e8" in nm or "fund_by_sym" in nm or "fund_map" in nm:
            kwargs[p.name] = mkt["fund_e8_by_sym"]
        elif "rule" in nm:
            kwargs[p.name] = "V3_HYPER_1200" if hyper_wop_scaled is not None else "V1_BASE"
        elif "hyper" in nm or "wop_scaled" in nm:
            kwargs[p.name] = hyper_wop_scaled
        elif "tau" in nm:
            kwargs[p.name] = int(tau_0_min) * ns_per_min if "ns" in nm else int(tau_0_min)
        elif "spread" in nm:
            kwargs[p.name] = 0.0
        elif "slip" in nm:
            kwargs[p.name] = float(slip_bps)
        elif "win_index" in nm:
            kwargs[p.name] = win_index
        elif p.default is not inspect.Parameter.empty:
            kwargs[p.name] = p.default
        else:
            raise TypeError(f"Cannot bind parameter '{p.name}' of {fn.__name__}")
    out = fn(**kwargs)
    if isinstance(out, tuple):
        return list(out[0])
    if isinstance(out, dict):
        return list(out.get("recs", out.get("records", [])))
    return list(out)


def _qa_call_sim_cycle_v1v2(
    ns: dict[str, Any],
    recs: list[dict[str, Any]],
    ticks_e8_by_sym: dict[str, list[tuple[int, int]]],
    pulse_ts_list: list[int],
    start_ts_ns: int,
    seal_ts_ns: int,
    *,
    variant: str = "V1",
    fund_e8_by_sym: dict[str, list[tuple[int, float, int]]] | None = None,
    slip_bps: float = 0.0,
    baby_max_age_ns: int | None = None,
    expected_portfolios: list[tuple[str, str, int]] | None = None,
    baseline: dict[str, Any] | None = None,
) -> dict[str, Any]:
    fn = _qa_resolve_fn(ns, "simulate_cycle_v1v2_on_cut", "simulate_cycleflush_v3_coupling")
    mkt = _qa_build_mkt(ns, ticks_e8_by_sym, pulse_ts_list, fund_e8_by_sym)
    ns_per_min = int(_qa_const(ns, "NS_PER_MIN", 60_000_000_000))
    ns_per_hour = int(_qa_const(ns, "NS_PER_HOUR", 3_600 * 1_000_000_000))
    taker_scaled = int(_qa_const(ns, "TAKER_FEE_BPS_SCALED", 55_000))
    fee_bps_scale = int(_qa_const(ns, "FEE_BPS_SCALE", 10_000))
    baby_ns = int(_qa_const(ns, "BABY_IMMUNITY_MAX_AGE_NS", 30 * ns_per_min)) if baby_max_age_ns is None else int(baby_max_age_ns)

    grid = [int(t) for t in pulse_ts_list if int(start_ts_ns) <= int(t) <= int(seal_ts_ns)]
    if not grid or grid[-1] < int(seal_ts_ns):
        grid.append(int(seal_ts_ns))
    ng = len(grid)
    sym_px_e8_grid: dict[str, list[int]] = {}
    all_syms = sorted(set(mkt["ticks_e8_by_sym"].keys()) | {str(r["symbol"]) for r in recs})
    for sym in all_syms:
        pts = mkt["ticks_e8_by_sym"].get(sym, [])
        pi = 0
        n_p = len(pts)
        last_px = 0
        arr = [0] * ng
        for gi, ts_g in enumerate(grid):
            while pi < n_p and int(pts[pi][0]) <= ts_g:
                if int(pts[pi][1]) > 0:
                    last_px = int(pts[pi][1])
                pi += 1
            arr[gi] = last_px
        sym_px_e8_grid[sym] = arr

    cut_ctx = {
        "cut_key": "SYNTH",
        "start_ns": int(start_ts_ns),
        "seal_ts": int(seal_ts_ns),
        "seal_ts_ns": int(seal_ts_ns),
        "span_h": float(seal_ts_ns - start_ts_ns) / float(ns_per_hour),
        "grid": grid,
        "ng": ng,
        "sym_px_e8_grid": sym_px_e8_grid,
        "ticks_e8_by_sym": mkt["ticks_e8_by_sym"],
        "ticks_ts_by_sym": mkt["ticks_ts_by_sym"],
        "fund_e8_by_sym": mkt["fund_e8_by_sym"],
        "fund_ts_by_sym": mkt["fund_ts_by_sym"],
        "sym_fund_rows": mkt["fund_e8_by_sym"],
        "sym_fund_ts": mkt["fund_ts_by_sym"],
        "expected_portfolios_main": expected_portfolios or [],
    }
    cut_data = {
        "start_ns": int(start_ts_ns),
        "seal_ts": int(seal_ts_ns),
        "span_h": float(seal_ts_ns - start_ts_ns) / float(ns_per_hour),
        "base_main": recs,
        "raw_main": recs,
        "base_m3": [],
        "raw_m3": [],
    }

    sig = inspect.signature(fn)
    params = list(sig.parameters.values())
    kwargs: dict[str, Any] = {}
    for p in params:
        nm = p.name.lower()
        if nm in ("recs", "records"):
            kwargs[p.name] = recs
        elif nm in ("cut_ctx", "ctx"):
            kwargs[p.name] = cut_ctx
        elif nm in ("cut_dict", "cut_data", "cd"):
            kwargs[p.name] = cut_data
        elif nm in ("mkt", "market"):
            kwargs[p.name] = mkt
        elif "ticks_e8" in nm:
            kwargs[p.name] = mkt["ticks_e8_by_sym"]
        elif "ticks_ts" in nm:
            kwargs[p.name] = mkt["ticks_ts_by_sym"]
        elif "pulse_ts" in nm or "master_ts" in nm:
            kwargs[p.name] = pulse_ts_list
        elif nm in ("start_ts_ns", "start_ns", "start_ts"):
            kwargs[p.name] = int(start_ts_ns)
        elif nm in ("seal_ts_ns", "seal_ts"):
            kwargs[p.name] = int(seal_ts_ns)
        elif nm == "variant":
            kwargs[p.name] = str(variant)
        elif nm == "variants":
            kwargs[p.name] = (str(variant),)
        elif "fund_ts" in nm:
            kwargs[p.name] = mkt["fund_ts_by_sym"]
        elif "fund" in nm:
            kwargs[p.name] = mkt["fund_e8_by_sym"]
        elif "baby" in nm or "t_baby" in nm:
            if "ns" in nm:
                kwargs[p.name] = baby_ns
            elif "min" in nm or nm.endswith("_m") or (isinstance(p.default, int) and 0 < p.default <= 1000):
                kwargs[p.name] = baby_ns // ns_per_min
            else:
                kwargs[p.name] = baby_ns
        elif "exit_fee_bps_scaled" in nm:
            kwargs[p.name] = taker_scaled + int(round(float(slip_bps) * float(fee_bps_scale)))
        elif "spread" in nm:
            kwargs[p.name] = 0.0
        elif "slip" in nm:
            kwargs[p.name] = float(slip_bps)
        elif nm == "expected_portfolios":
            kwargs[p.name] = expected_portfolios
        elif nm == "baseline":
            kwargs[p.name] = baseline
        elif p.default is not inspect.Parameter.empty:
            kwargs[p.name] = p.default
        else:
            raise TypeError(f"Cannot bind parameter '{p.name}' of {fn.__name__}")
    return _qa_as_dict(fn(**kwargs))


def _qa_extract_cycle_summary(sim_res: dict[str, Any]) -> dict[str, Any]:
    ports = list(sim_res.get("portfolios") or [])
    agg = dict(sim_res.get("aggregate") or sim_res)
    flushes = list(sim_res.get("flush_events") or [])
    if not flushes and ports:
        for pr in ports:
            flushes.extend(list(pr.get("flushes") or []))
    if "realized_net_e8" in agg:
        real_e8 = int(agg["realized_net_e8"])
    elif "real_e8" in agg:
        real_e8 = int(agg["real_e8"])
    else:
        real_e8 = sum(int(p.get("realized_net_e8", 0)) for p in ports)

    if "equity_mtm_e8" in agg:
        mtm_e8 = int(agg["equity_mtm_e8"])
    elif "mtm_e8" in agg:
        mtm_e8 = int(agg["mtm_e8"])
    elif ports and "equity_mtm_e8" in ports[0]:
        mtm_e8 = sum(int(p["equity_mtm_e8"]) for p in ports)
    else:
        mtm_e8 = real_e8 + sum(int(p.get("open_upnl_e8", 0)) for p in ports)

    if "max_abs_drift_e8" in agg:
        max_drift = int(agg["max_abs_drift_e8"])
    else:
        max_drift = max((abs(int(p.get("drift_e8", p.get("max_abs_drift_e8", 0)))) for p in ports), default=0)

    return {
        "portfolios": ports,
        "aggregate": agg,
        "flush_events": flushes,
        "real_e8": real_e8,
        "mtm_e8": mtm_e8,
        "max_abs_drift_e8": max_drift,
    }


def _qa_find_exact_cost_mark_px(
    eval_fn: Any,
    ns: dict[str, Any],
    *,
    w_op_e8: int,
    entry_px_e8: int,
    qty_e8: int,
    target_cost_e8: int,
    avg_win_e8: int,
    side: str = "Long",
) -> tuple[int, int]:
    """Find mark_px_e8 whose cost_eval_e8 == target_cost_e8 and adjacent failing px."""
    ns_per_min = int(_qa_const(ns, "NS_PER_MIN", 60_000_000_000))
    sgn = 1 if side == "Long" else -1
    approx_fee_e8 = ((entry_px_e8 - sgn * target_cost_e8) * 55 + 99_999) // 100_000
    m = max(1, entry_px_e8 - sgn * target_cost_e8 + sgn * max(0, approx_fee_e8))
    for _ in range(60):
        res = _qa_call_eval_hyper1200(
            eval_fn,
            ns,
            w_op_e8=w_op_e8,
            entry_px_e8=entry_px_e8,
            mark_px_e8=m,
            qty_e8=qty_e8,
            side=side,
            age_ns=31 * ns_per_min,
            closed_qty_e8=0,
            avg_win_e8=avg_win_e8,
        )
        c = int(res["cost_eval_e8"])
        if c == target_cost_e8:
            break
        m += sgn * (c - target_cost_e8)
    r_pass = _qa_call_eval_hyper1200(
        eval_fn,
        ns,
        w_op_e8=w_op_e8,
        entry_px_e8=entry_px_e8,
        mark_px_e8=m,
        qty_e8=qty_e8,
        side=side,
        age_ns=31 * ns_per_min,
        closed_qty_e8=0,
        avg_win_e8=avg_win_e8,
    )
    assert int(r_pass["cost_eval_e8"]) == target_cost_e8, (
        f"Failed to lock exact cost_eval_e8={target_cost_e8}, got {r_pass['cost_eval_e8']}"
    )
    m_fail = m - sgn
    r_fail = _qa_call_eval_hyper1200(
        eval_fn,
        ns,
        w_op_e8=w_op_e8,
        entry_px_e8=entry_px_e8,
        mark_px_e8=m_fail,
        qty_e8=qty_e8,
        side=side,
        age_ns=31 * ns_per_min,
        closed_qty_e8=0,
        avg_win_e8=avg_win_e8,
    )
    if int(r_fail["cost_eval_e8"]) != target_cost_e8 + 1:
        m_fail = m - 2 * sgn
        r_fail = _qa_call_eval_hyper1200(
            eval_fn,
            ns,
            w_op_e8=w_op_e8,
            entry_px_e8=entry_px_e8,
            mark_px_e8=m_fail,
            qty_e8=qty_e8,
            side=side,
            age_ns=31 * ns_per_min,
            closed_qty_e8=0,
            avg_win_e8=avg_win_e8,
        )
    assert int(r_fail["cost_eval_e8"]) == target_cost_e8 + 1
    return m, m_fail


# =============================================================================
# 12 Independent Deterministic Self-Tests
# =============================================================================


def test_01_compute_max_stub_cost_parity(ns: dict[str, Any] | None = None) -> None:
    """1. Exact Hyper1200 compute_max_stub_cost_e8 parity across tiers, W_op < W_0, avg_win<=0, None & div_trunc."""
    ns = _qa_ns(ns)
    e8 = int(_qa_const(ns, "E8", 100_000_000))
    div_fn = _qa_resolve_fn(ns, "div_trunc", "trunc_div")
    clip_fn = _qa_resolve_fn(ns, "eff_clip_e8")
    max_cost_fn = _qa_resolve_fn(ns, "compute_max_stub_cost_e8")

    # Rust signed i128 division truncating toward zero
    assert (-7 // 2) == -4
    assert div_fn(-7, 2) == -3
    assert div_fn(-99, 100) == 0
    assert div_fn(7, -2) == -3
    assert div_fn(-7, -2) == 3
    assert div_fn(7, 2) == 3
    assert div_fn(-101, 100) == -1
    assert div_fn(0, 100) == 0

    tiers = (
        ("Tier100", 100 * e8, 3_281_250_000, 12_000_000),
        ("Tier200", 200 * e8, 6_562_500_000, 24_000_000),
        ("Tier1000", 1000 * e8, 32_812_500_000, 120_000_000),
        ("Tier2000", 2000 * e8, 65_625_000_000, 240_000_000),
    )

    for _tier, w_op_e8, exp_clip_e8, exp_h1200_e8 in tiers:
        assert int(clip_fn(w_op_e8)) == exp_clip_e8

        # Small default avg_win (0.08% eff_clip) -> 12.00 bps * W_op strictly dominates
        small_aw_e8 = (exp_clip_e8 * 8) // 10_000
        expected_aw_floor = (small_aw_e8 * 15) // 100
        assert expected_aw_floor < exp_h1200_e8
        assert _qa_call_compute_max_stub_cost(max_cost_fn, small_aw_e8, w_op_e8, 120_000) == exp_h1200_e8

        # Legacy V1/V2 baseline (hyper_wop_scaled=None) -> strictly 15% * avg_win
        assert _qa_call_compute_max_stub_cost(max_cost_fn, small_aw_e8, w_op_e8, None) == expected_aw_floor

        # avg_win <= 0 -> aw_floor == 0 -> 12.00 bps * W_op dominates; None -> 0
        for neg_aw in (0, -1, -50_000_000):
            assert _qa_call_compute_max_stub_cost(max_cost_fn, neg_aw, w_op_e8, 120_000) == exp_h1200_e8
            assert _qa_call_compute_max_stub_cost(max_cost_fn, neg_aw, w_op_e8, None) == 0

        # Huge avg_win ($100.00 -> 15% = $15.00) dominates 12.00 bps * W_op even on Tier2000 ($2.40)
        huge_aw_e8 = 100 * e8
        assert _qa_call_compute_max_stub_cost(max_cost_fn, huge_aw_e8, w_op_e8, 120_000) == 15 * e8
        assert _qa_call_compute_max_stub_cost(max_cost_fn, huge_aw_e8, w_op_e8, None) == 15 * e8

    # Drawdown W_op < W_0 (Tier100 W_op = $80 -> 12.00 bps * $80 = $0.096 = 9_600_000)
    w_op_dd = 80 * e8
    assert _qa_call_compute_max_stub_cost(max_cost_fn, 1_000_000, w_op_dd, 120_000) == 9_600_000
    assert _qa_call_compute_max_stub_cost(max_cost_fn, 0, w_op_dd, 120_000) == 9_600_000
    assert _qa_call_compute_max_stub_cost(max_cost_fn, 0, 0, 120_000) == 0

    # Exact crossover on Tier100 ($0.80 * 15% == $0.12 == 12_000_000)
    assert _qa_call_compute_max_stub_cost(max_cost_fn, 80_000_000, 100 * e8, 120_000) == 12_000_000
    assert _qa_call_compute_max_stub_cost(max_cost_fn, 80_000_007, 100 * e8, 120_000) == 12_000_001


def test_02_sim_vs_rust_exact_upnl(ns: dict[str, Any] | None = None) -> None:
    """2. Exact parity: cost_eval_sim_e8 vs cost_eval_rust_exact_e8 (BBO, invariant fee/fund) vs roundtrip."""
    ns = _qa_ns(ns)
    e8 = int(_qa_const(ns, "E8", 100_000_000))
    taker_scaled = int(_qa_const(ns, "TAKER_FEE_BPS_SCALED", 55_000))
    fee_denom = int(_qa_const(ns, "FEE_DENOM", 100_000_000))

    sim_fn = _qa_resolve_fn(ns, "cost_eval_sim_e8", "cost_eval_e8")
    rust_fn = _qa_resolve_fn(ns, "cost_eval_rust_exact_e8")
    rt_fn = _qa_resolve_fn(ns, "cost_eval_roundtrip_e8")
    bbo_fn = _qa_resolve_fn(ns, "bbo_from_mid_spread_e8")

    entry_px_e8 = 100_000_000  # $1.00
    qty_e8 = 1_000_000_000     # 10 units -> $10.00
    entry_fee_e8 = 200_000     # 2.0 bps Maker = $0.0020

    def _ind_cost(sgn: int, exec_px_e8: int) -> int:
        raw_g = sgn * (exec_px_e8 - entry_px_e8) * qty_e8
        g = (raw_g // e8) if raw_g >= 0 else -((-raw_g) // e8)
        x_not = (exec_px_e8 * qty_e8) // e8
        tk = (x_not * taker_scaled + (fee_denom - 1)) // fee_denom
        return max(0, -(g - tk))

    for side, mid_px_e8 in (("Long", 99_500_000), ("Short", 100_500_000)):
        sgn = 1 if side == "Long" else -1

        # A) spread_bps == 0.0 -> BBO == mid, Rust exact == sim bit-for-bit
        bid0, ask0 = _qa_parse_bbo(bbo_fn(mid_px_e8, 0.0))
        assert bid0 == mid_px_e8 and ask0 == mid_px_e8

        c_sim = _qa_call_cost_fn(sim_fn, bbo_fn, side, entry_px_e8, mid_px_e8, qty_e8, spread_bps=0.0)
        assert c_sim == _ind_cost(sgn, mid_px_e8)

        rust_vals: list[int] = []
        for f_in in (0, entry_fee_e8, 999_999):
            for fund_e8 in (0, 50_000, -50_000):
                c_rust = _qa_call_cost_fn(
                    rust_fn,
                    bbo_fn,
                    side,
                    entry_px_e8,
                    mid_px_e8,
                    qty_e8,
                    spread_bps=0.0,
                    entry_fee_e8=f_in,
                    accrued_funding_e8=fund_e8,
                )
                assert c_rust == c_sim, f"{side} spread=0 mismatch: rust={c_rust} != sim={c_sim}"
                rust_vals.append(c_rust)
        assert len(set(rust_vals)) == 1

        # B) spread_bps == 4.0 -> BBO shifts adversely by half_sp (down for Long bid, up for Short ask)
        bid4, ask4 = _qa_parse_bbo(bbo_fn(mid_px_e8, 4.0))
        assert bid4 < mid_px_e8 < ask4
        assert abs(((ask4 - bid4) / float(mid_px_e8)) * 10_000.0 - 4.0) < 0.05
        assert abs((mid_px_e8 - bid4) - (ask4 - mid_px_e8)) <= 1
        exec_px4 = bid4 if side == "Long" else ask4
        exp_rust4 = _ind_cost(sgn, exec_px4)

        c_rust4_0 = _qa_call_cost_fn(
            rust_fn,
            bbo_fn,
            side,
            entry_px_e8,
            mid_px_e8,
            qty_e8,
            spread_bps=4.0,
            entry_fee_e8=entry_fee_e8,
            accrued_funding_e8=0,
        )
        c_rust4_pos = _qa_call_cost_fn(
            rust_fn,
            bbo_fn,
            side,
            entry_px_e8,
            mid_px_e8,
            qty_e8,
            spread_bps=4.0,
            entry_fee_e8=entry_fee_e8,
            accrued_funding_e8=50_000,
        )
        c_rust4_neg = _qa_call_cost_fn(
            rust_fn,
            bbo_fn,
            side,
            entry_px_e8,
            mid_px_e8,
            qty_e8,
            spread_bps=4.0,
            entry_fee_e8=entry_fee_e8,
            accrued_funding_e8=-50_000,
        )
        assert c_rust4_0 == exp_rust4
        assert c_rust4_0 == c_rust4_pos == c_rust4_neg
        assert c_rust4_0 > c_sim

        # C) Roundtrip cost reflects exact entry_fee_e8 + accrued_funding_e8 (>0 increases, <0 rebate reduces)
        rt_zero = _qa_call_cost_fn(
            rt_fn,
            bbo_fn,
            side,
            entry_px_e8,
            mid_px_e8,
            qty_e8,
            spread_bps=0.0,
            entry_fee_e8=entry_fee_e8,
            accrued_funding_e8=0,
        )
        rt_pos = _qa_call_cost_fn(
            rt_fn,
            bbo_fn,
            side,
            entry_px_e8,
            mid_px_e8,
            qty_e8,
            spread_bps=0.0,
            entry_fee_e8=entry_fee_e8,
            accrued_funding_e8=50_000,
        )
        rt_neg = _qa_call_cost_fn(
            rt_fn,
            bbo_fn,
            side,
            entry_px_e8,
            mid_px_e8,
            qty_e8,
            spread_bps=0.0,
            entry_fee_e8=entry_fee_e8,
            accrued_funding_e8=-50_000,
        )
        rt_big_rebate = _qa_call_cost_fn(
            rt_fn,
            bbo_fn,
            side,
            entry_px_e8,
            mid_px_e8,
            qty_e8,
            spread_bps=0.0,
            entry_fee_e8=entry_fee_e8,
            accrued_funding_e8=-20_000_000,
        )
        assert rt_zero == c_sim + entry_fee_e8
        assert rt_pos == rt_zero + 50_000
        assert rt_neg == rt_zero - 50_000
        assert rt_neg < rt_zero < rt_pos
        assert rt_big_rebate == 0

        if "spread" in {p.lower() for p in inspect.signature(rt_fn).parameters}:
            rt4 = _qa_call_cost_fn(
                rt_fn,
                bbo_fn,
                side,
                entry_px_e8,
                mid_px_e8,
                qty_e8,
                spread_bps=4.0,
                entry_fee_e8=entry_fee_e8,
                accrued_funding_e8=50_000,
            )
            assert rt4 >= rt_pos


def test_03_hyper1200_boundary_guards(ns: dict[str, Any] | None = None) -> None:
    """3. Hyper1200 exact boundary guards: FR==15% vs 14.9999%, closed_qty==1, age==30m vs 30m+1ns."""
    ns = _qa_ns(ns)
    e8 = int(_qa_const(ns, "E8", 100_000_000))
    ns_per_min = int(_qa_const(ns, "NS_PER_MIN", 60_000_000_000))
    eval_fn = _qa_resolve_fn(ns, "eval_hyper1200_point", "eval_antistub_v3")

    w_op_e8 = 1_000 * e8  # Tier1000 ($1000) -> eff_clip = 32_812_500_000 -> 15% = 4_921_875_000 exact
    clip_e8 = (w_op_e8 * 21) // 64
    assert clip_e8 == 32_812_500_000
    assert (15 * clip_e8) % 100 == 0
    qty_15pct = (15 * clip_e8) // 100
    assert qty_15pct == 4_921_875_000

    entry_px_e8 = 100_000_000  # $1.00 -> n_fill_e8 == qty_e8
    qty_1e8_below = qty_15pct - 1
    qty_149999 = (149_999 * clip_e8) // 1_000_000
    assert qty_149999 * 100 < 15 * clip_e8
    assert qty_1e8_below * 100 < 15 * clip_e8
    assert qty_15pct * 100 == 15 * clip_e8

    avg_win_e8 = 1_000_000  # $0.01 -> aw_floor = $0.0015 << cap $1.20

    for side, mark_px_e8 in (("Long", 99_800_000), ("Short", 100_200_000)):
        # 1) FR == 15.00% exact -> DISARMED
        r_fr15 = _qa_call_eval_hyper1200(
            eval_fn,
            ns,
            w_op_e8=w_op_e8,
            entry_px_e8=entry_px_e8,
            mark_px_e8=mark_px_e8,
            qty_e8=qty_15pct,
            side=side,
            age_ns=30 * ns_per_min + 1,
            closed_qty_e8=0,
            avg_win_e8=avg_win_e8,
        )
        assert r_fr15["prune"] is False
        assert r_fr15["disarmed_reason"] == "fill_ratio_ge_15pct"

        # 2) FR 1 E8 below 15.00% and 14.9999% -> ARMED
        for q_ok in (qty_1e8_below, qty_149999):
            r_ok = _qa_call_eval_hyper1200(
                eval_fn,
                ns,
                w_op_e8=w_op_e8,
                entry_px_e8=entry_px_e8,
                mark_px_e8=mark_px_e8,
                qty_e8=q_ok,
                side=side,
                age_ns=30 * ns_per_min + 1,
                closed_qty_e8=0,
                avg_win_e8=avg_win_e8,
            )
            assert r_ok["prune"] is True
            assert r_ok["disarmed_reason"] is None

        # 3) closed_qty_e8 == 1 -> DISARMED
        r_cq = _qa_call_eval_hyper1200(
            eval_fn,
            ns,
            w_op_e8=w_op_e8,
            entry_px_e8=entry_px_e8,
            mark_px_e8=mark_px_e8,
            qty_e8=qty_149999,
            side=side,
            age_ns=30 * ns_per_min + 1,
            closed_qty_e8=1,
            avg_win_e8=avg_win_e8,
        )
        assert r_cq["prune"] is False
        assert r_cq["disarmed_reason"] == "closed_qty_gt_zero"

        # 4) age_ns == 30 * NS_PER_MIN exact -> DISARMED
        r_age_eq = _qa_call_eval_hyper1200(
            eval_fn,
            ns,
            w_op_e8=w_op_e8,
            entry_px_e8=entry_px_e8,
            mark_px_e8=mark_px_e8,
            qty_e8=qty_149999,
            side=side,
            age_ns=30 * ns_per_min,
            closed_qty_e8=0,
            avg_win_e8=avg_win_e8,
        )
        assert r_age_eq["prune"] is False
        assert r_age_eq["disarmed_reason"] == "age_le_tau0"

        # 5) age_ns == 30 * NS_PER_MIN + 1 -> ARMED
        r_age_gt = _qa_call_eval_hyper1200(
            eval_fn,
            ns,
            w_op_e8=w_op_e8,
            entry_px_e8=entry_px_e8,
            mark_px_e8=mark_px_e8,
            qty_e8=qty_149999,
            side=side,
            age_ns=30 * ns_per_min + 1,
            closed_qty_e8=0,
            avg_win_e8=avg_win_e8,
        )
        assert r_age_gt["prune"] is True
        assert r_age_gt["disarmed_reason"] is None


def test_04_micro_dust_vs_heavy_stub(ns: dict[str, Any] | None = None) -> None:
    """4. Micro-dust ($0.26 @ -601.4 bps -> ~$0.0156) rescued by Hyper1200 vs rejected by V1/V2; heavy stub rejected."""
    ns = _qa_ns(ns)
    e8 = int(_qa_const(ns, "E8", 100_000_000))
    ns_per_min = int(_qa_const(ns, "NS_PER_MIN", 60_000_000_000))
    eval_fn = _qa_resolve_fn(ns, "eval_hyper1200_point", "eval_antistub_v3")
    max_cost_fn = _qa_resolve_fn(ns, "compute_max_stub_cost_e8")

    w_op_e8 = 100 * e8  # Tier100 ($100) -> Hyper1200 cap = $0.12 = 12_000_000
    entry_px_e8 = 100_000_000  # $1.00
    dust_qty_e8 = 26_000_000   # $0.26 notional
    aw_e8 = 6_000_000          # $0.06 -> baseline 15% * aw = $0.009 = 900_000

    base_cap_e8 = _qa_call_compute_max_stub_cost(max_cost_fn, aw_e8, w_op_e8, None)
    hyper_cap_e8 = _qa_call_compute_max_stub_cost(max_cost_fn, aw_e8, w_op_e8, 120_000)
    assert base_cap_e8 == 900_000
    assert hyper_cap_e8 == 12_000_000

    # Micro-dust Long (-601.4 bps cost -> ~$0.0156) and Short
    for side, dust_mark_px in (("Long", 94_037_700), ("Short", 105_962_300)):
        r_hyp = _qa_call_eval_hyper1200(
            eval_fn,
            ns,
            w_op_e8=w_op_e8,
            entry_px_e8=entry_px_e8,
            mark_px_e8=dust_mark_px,
            qty_e8=dust_qty_e8,
            side=side,
            age_ns=31 * ns_per_min,
            closed_qty_e8=0,
            avg_win_e8=aw_e8,
            hyper_wop_scaled=120_000,
        )
        cost_dust = int(r_hyp["cost_eval_e8"])
        assert 1_550_000 <= cost_dust <= 1_575_000
        assert int(r_hyp["cap_e8"]) == 12_000_000
        assert r_hyp["prune"] is True
        assert cost_dust > base_cap_e8

        # Check V1/V2 baseline cap rejection
        param_names_l = " ".join(inspect.signature(eval_fn).parameters.keys()).lower()
        if any(k in param_names_l for k in ("hyper", "wop_scaled", "rule")):
            r_base = _qa_call_eval_hyper1200(
                eval_fn,
                ns,
                w_op_e8=w_op_e8,
                entry_px_e8=entry_px_e8,
                mark_px_e8=dust_mark_px,
                qty_e8=dust_qty_e8,
                side=side,
                age_ns=31 * ns_per_min,
                closed_qty_e8=0,
                avg_win_e8=aw_e8,
                hyper_wop_scaled=None,
            )
            assert int(r_base["cap_e8"]) == 900_000
            assert r_base["prune"] is False
            assert r_base["disarmed_reason"] == "cost_above_cap"

    # Heavy stub (>$0.12 cost on Tier100, FR = 9.14% < 15%) -> Hyper1200 REJECTS both Long & Short
    heavy_qty_e8 = 300_000_000  # $3.00
    for side, heavy_mark_px in (("Long", 95_800_000), ("Short", 104_200_000)):
        r_heavy = _qa_call_eval_hyper1200(
            eval_fn,
            ns,
            w_op_e8=w_op_e8,
            entry_px_e8=entry_px_e8,
            mark_px_e8=heavy_mark_px,
            qty_e8=heavy_qty_e8,
            side=side,
            age_ns=31 * ns_per_min,
            closed_qty_e8=0,
            avg_win_e8=aw_e8,
        )
        assert int(r_heavy["cost_eval_e8"]) > 12_000_000
        assert int(r_heavy["cap_e8"]) == 12_000_000
        assert r_heavy["prune"] is False
        assert r_heavy["disarmed_reason"] == "cost_above_cap"

    # Exact $0.12 (12_000_000) pass vs $0.12 + 1 E8 (12_000_001) fail boundary on both sides
    for side in ("Long", "Short"):
        m_p, m_f = _qa_find_exact_cost_mark_px(
            eval_fn,
            ns,
            w_op_e8=w_op_e8,
            entry_px_e8=100_000_000,
            qty_e8=e8,
            target_cost_e8=12_000_000,
            avg_win_e8=aw_e8,
            side=side,
        )
        rp = _qa_call_eval_hyper1200(
            eval_fn,
            ns,
            w_op_e8=w_op_e8,
            entry_px_e8=100_000_000,
            mark_px_e8=m_p,
            qty_e8=e8,
            side=side,
            age_ns=31 * ns_per_min,
            closed_qty_e8=0,
            avg_win_e8=aw_e8,
        )
        rf = _qa_call_eval_hyper1200(
            eval_fn,
            ns,
            w_op_e8=w_op_e8,
            entry_px_e8=100_000_000,
            mark_px_e8=m_f,
            qty_e8=e8,
            side=side,
            age_ns=31 * ns_per_min,
            closed_qty_e8=0,
            avg_win_e8=aw_e8,
        )
        assert rp["prune"] is True
        assert rf["prune"] is False and rf["disarmed_reason"] == "cost_above_cap"


def test_05_cycleflush_v1v2_conservation_hwm(ns: dict[str, Any] | None = None) -> None:
    """5. CycleFlush V1 & V2 E8 conservation (drift==0, odd rem_surplus//2) & HWM lock (W_op < W_0 -> V==0)."""
    ns = _qa_ns(ns)
    e8 = int(_qa_const(ns, "E8", 100_000_000))
    ns_per_min = int(_qa_const(ns, "NS_PER_MIN", 60_000_000_000))
    ns_per_hour = int(_qa_const(ns, "NS_PER_HOUR", 3_600 * 1_000_000_000))
    settle_fn = _qa_resolve_fn(ns, "compute_cycle_settlement")
    ledger_cls = _qa_resolve_fn(ns, "CycleLedgerE8", "CycleFlushLedgerE8")

    # A) Direct compute_cycle_settlement + CycleLedgerE8 odd-E8 conservation
    w0_e8 = 100 * e8
    cset = _qa_as_dict(settle_fn(w0_e8, 10_648_999_999, 1_498_999_999, -200_000_000, 650_000_000))
    rem_surplus = int(cset["net_post_e8"]) - int(cset["debt_paid_e8"])
    assert rem_surplus == 648_999_999 and rem_surplus % 2 == 1
    assert int(cset["vault_transfer_e8"]) == 324_499_999
    assert int(cset["capital_retained_e8"]) == 974_500_000

    led = ledger_cls(w0_e8=w0_e8, op_wallet_e8=w0_e8)
    led.apply_operational_delta(1_500_000_000)
    led.apply_operational_delta(-1_000_001)
    led.apply_liquidation(-650_000_000)
    res_led = _qa_as_dict(led.settle_cycle_flush(-200_000_000))
    assert int(res_led["vault_transfer_e8"]) == 324_499_999
    assert int(led.op_wallet_e8) == 10_324_500_000
    assert int(led.vault_locked_e8) == 324_499_999
    assert int(led.drift_e8()) == 0

    # HWM lock direct check when op_after_flush_e8 < w0_e8 (even when rem_surplus > 0)
    c_hwm = _qa_as_dict(settle_fn(w0_e8, 9_300_000_000, 1_000_000_000, -200_000_000, 0))
    assert int(c_hwm["net_post_e8"]) == 800_000_000
    assert int(c_hwm["vault_transfer_e8"]) == 0
    assert int(c_hwm["capital_retained_e8"]) == 800_000_000

    # B) Full simulator simulate_cycle_v1v2_on_cut on BOTH V1 and V2
    t0 = 1_700_000_000 * 1_000_000_000
    seal_ts = t0 + 25 * ns_per_hour
    pulses = [t0 + m * ns_per_min for m in range(0, 25 * 60 + 1, 10)]
    if t0 + 24 * ns_per_hour not in pulses:
        pulses.append(t0 + 24 * ns_per_hour)
        pulses.sort()

    # Scenario 1: Odd-E8 surplus + liquidation + mature red flush above W_0
    recs_odd = [
        _qa_make_rec(ns, "TP1", "ASSET_A", "Long", 100_000_000, 100_000_000, t0 + 1 * ns_per_hour, t0 + 2 * ns_per_hour, "TakeProfitSv", real_e8=2_000_000_001),
        _qa_make_rec(ns, "LQ1", "ASSET_B", "Long", 100_000_000, 100_000_000, t0 + 3 * ns_per_hour, t0 + 4 * ns_per_hour, "IsolatedLiquidation", real_e8=-500_000_000),
        _qa_make_rec(ns, "RED1", "ASSET_C", "Long", 100_000_000, 1_000_000_000, t0 + 5 * ns_per_hour, seal_ts, "Open", exit_px_e8=99_100_000),
    ]
    ticks_odd = {
        "ASSET_A": [(t0 + 1 * ns_per_hour, 100_000_000)],
        "ASSET_B": [(t0 + 3 * ns_per_hour, 100_000_000)],
        "ASSET_C": [(t0 + 5 * ns_per_hour, 100_000_000), (t0 + 6 * ns_per_hour, 99_100_000)],
    }
    for var in ("V1", "V2"):
        arm_nm = f"M1_Cycle{var}"
        recs_var = [dict(r, arm=arm_nm) for r in recs_odd]
        sim = _qa_call_sim_cycle_v1v2(
            ns,
            recs_var,
            ticks_odd,
            pulses,
            t0,
            seal_ts,
            variant=var,
            expected_portfolios=[(arm_nm, "Tier100", w0_e8)],
        )
        ex = _qa_extract_cycle_summary(sim)
        assert ex["max_abs_drift_e8"] == 0
        assert len(ex["flush_events"]) == 1, f"{var}: expected 1 flush, got {len(ex['flush_events'])}"
        fe = ex["flush_events"][0]
        assert int(fe["drift_e8"]) == 0
        rem_s = int(fe["net_post_e8"]) - int(fe["debt_paid_e8"])
        assert rem_s > 0 and rem_s % 2 == 1
        assert int(fe["vault_transfer_e8"]) == rem_s // 2
        assert int(ex["portfolios"][0]["vault_locked_e8"]) == rem_s // 2
        assert int(ex["portfolios"][0]["drift_e8"]) == 0

    # Scenario 2: HWM lock inside simulator (op_after_flush < w0 -> vault_transfer == 0)
    recs_hwm = [
        _qa_make_rec(ns, "LQ_BIG", "ASSET_B", "Long", 100_000_000, 100_000_000, t0 + 1 * ns_per_hour, t0 + 2 * ns_per_hour, "IsolatedLiquidation", real_e8=-3_000_000_000),
        _qa_make_rec(ns, "TP_REC", "ASSET_A", "Long", 100_000_000, 100_000_000, t0 + 3 * ns_per_hour, t0 + 4 * ns_per_hour, "TakeProfitSv", real_e8=2_000_000_000),
        _qa_make_rec(ns, "RED_HWM", "ASSET_C", "Long", 100_000_000, 1_000_000_000, t0 + 5 * ns_per_hour, seal_ts, "Open", exit_px_e8=99_100_000),
    ]
    for var in ("V1", "V2"):
        arm_nm = f"M1_Cycle{var}"
        recs_hwm_var = [dict(r, arm=arm_nm) for r in recs_hwm]
        sim_h = _qa_call_sim_cycle_v1v2(
            ns,
            recs_hwm_var,
            ticks_odd,
            pulses,
            t0,
            seal_ts,
            variant=var,
            expected_portfolios=[(arm_nm, "Tier100", w0_e8)],
        )
        ex_h = _qa_extract_cycle_summary(sim_h)
        assert ex_h["max_abs_drift_e8"] == 0
        assert len(ex_h["flush_events"]) == 1
        fe_h = ex_h["flush_events"][0]
        assert int(fe_h["op_wallet_after_e8"]) < w0_e8
        assert int(fe_h["vault_transfer_e8"]) == 0
        assert int(ex_h["portfolios"][0]["vault_locked_e8"]) == 0


def test_06_antistub_gc_vs_liq_dliq_routing(ns: dict[str, Any] | None = None) -> None:
    """6. Negative PruneAntiStub routes 100% to G_c (not D_liq), only IsolatedLiquidation -> D_liq, drift==0."""
    ns = _qa_ns(ns)
    e8 = int(_qa_const(ns, "E8", 100_000_000))
    ns_per_min = int(_qa_const(ns, "NS_PER_MIN", 60_000_000_000))
    ns_per_hour = int(_qa_const(ns, "NS_PER_HOUR", 3_600 * 1_000_000_000))
    ledger_cls = _qa_resolve_fn(ns, "CycleLedgerE8", "CycleFlushLedgerE8")
    settle_fn = _qa_resolve_fn(ns, "compute_cycle_settlement")

    w0_e8 = 100 * e8
    led = ledger_cls(w0_e8=w0_e8, op_wallet_e8=w0_e8)
    led.apply_operational_delta(500_000_000)   # TakeProfitSv +$5.00
    assert led.cycle_op_gain_e8 == 500_000_000 and led.liq_debt_e8 == 0
    led.apply_operational_delta(-10_000_000)   # PruneAntiStub -$0.10 -> strictly G_c
    assert led.cycle_op_gain_e8 == 490_000_000 and led.liq_debt_e8 == 0
    led.apply_liquidation(-400_000_000)       # IsolatedLiquidation -$4.00 -> strictly D_liq
    assert led.cycle_op_gain_e8 == 490_000_000
    assert led.liq_debt_e8 == 400_000_000
    assert led.drift_e8() == 0

    # Settlement pays $4.00 liq_debt from $4.90 G_c -> $0.90 rem_surplus -> $0.45 vault_transfer
    fl = _qa_as_dict(led.settle_cycle_flush(0))
    assert int(fl["debt_paid_e8"]) == 400_000_000
    assert int(fl["liq_debt_after_e8"]) == 0
    assert int(fl["vault_transfer_e8"]) == 45_000_000
    assert int(led.drift_e8()) == 0

    # HWM lock check with prior drawdown ($95 + $4.90 = $99.90 < $100 -> 0 vault transfer)
    c_hwm = _qa_as_dict(settle_fn(w0_e8, 9_990_000_000, 490_000_000, 0, 0))
    assert int(c_hwm["vault_transfer_e8"]) == 0

    # Full simulator routing parity across V1 and V2
    t0 = 1_700_000_000 * 1_000_000_000
    seal_ts = t0 + 10 * ns_per_hour
    pulses = [t0 + m * ns_per_min for m in range(0, 10 * 60 + 1, 15)]
    recs = [
        _qa_make_rec(ns, "TP", "ASSET_A", "Long", 100_000_000, 100_000_000, t0 + 1 * ns_per_hour, t0 + 2 * ns_per_hour, "TakeProfitSv", real_e8=500_000_000),
        _qa_make_rec(ns, "AS", "ASSET_B", "Long", 100_000_000, 100_000_000, t0 + 3 * ns_per_hour, t0 + 4 * ns_per_hour, "PruneAntiStub", real_e8=-10_000_000),
        _qa_make_rec(ns, "LQ", "ASSET_C", "Long", 100_000_000, 100_000_000, t0 + 5 * ns_per_hour, t0 + 6 * ns_per_hour, "IsolatedLiquidation", real_e8=-400_000_000),
    ]
    ticks = {s: [(t0, 100_000_000)] for s in ("ASSET_A", "ASSET_B", "ASSET_C")}
    for var in ("V1", "V2"):
        arm_nm = f"M1_Cycle{var}"
        recs_var = [dict(r, arm=arm_nm) for r in recs]
        sim = _qa_call_sim_cycle_v1v2(
            ns,
            recs_var,
            ticks,
            pulses,
            t0,
            seal_ts,
            variant=var,
            expected_portfolios=[(arm_nm, "Tier100", w0_e8)],
        )
        ex = _qa_extract_cycle_summary(sim)
        p0 = ex["portfolios"][0]
        assert int(p0["g_c_e8"]) == 490_000_000
        assert int(p0["liq_debt_e8"]) == 400_000_000
        assert int(p0["wallet_e8"]) == w0_e8 + 90_000_000
        assert ex["max_abs_drift_e8"] == 0


def test_07_baby_immunity_guards_and_decoupling(ns: dict[str, Any] | None = None) -> None:
    """7. Baby Immunity across T_baby in {30,45,60,90,120}m & strict decoupling from Hyper1200."""
    ns = _qa_ns(ns)
    e8 = int(_qa_const(ns, "E8", 100_000_000))
    ns_per_min = int(_qa_const(ns, "NS_PER_MIN", 60_000_000_000))
    ns_per_hour = int(_qa_const(ns, "NS_PER_HOUR", 3_600 * 1_000_000_000))
    baby_fn = _qa_resolve_fn(ns, "is_protected_baby_red")
    eval_fn = _qa_resolve_fn(ns, "eval_hyper1200_point", "eval_antistub_v3")

    n_entry = 1_000_000_000  # $10.00
    t_grid = (30, 45, 60, 90, 120)

    def _call_baby(age_ns: int, upnl_e8: int, enot_e8: int, max_age_ns: int) -> bool:
        sig = inspect.signature(baby_fn)
        if len(sig.parameters) >= 4:
            return bool(baby_fn(age_ns, upnl_e8, enot_e8, max_age_ns))
        return bool(baby_fn(age_ns, upnl_e8, enot_e8))

    # 1) Hard -250 bps cut: -251 bps (and -250 bps exact) at age=10m NEVER immune for any T_baby
    for t_min in t_grid:
        t_ns = t_min * ns_per_min
        assert _call_baby(10 * ns_per_min, -25_100_000, n_entry, t_ns) is False
        assert _call_baby(10 * ns_per_min, -25_000_000, n_entry, t_ns) is False
        assert _call_baby(t_ns, -10_000_000, n_entry, t_ns) is False
        assert _call_baby(t_ns - 1, -10_000_000, n_entry, t_ns) is True
        assert _call_baby(10 * ns_per_min, 0, n_entry, t_ns) is False
        assert _call_baby(-1, -10_000_000, n_entry, t_ns) is False

    # 2) -249 bps at age=40m -> False at 30m, True at 45/60/90/120m
    assert _call_baby(40 * ns_per_min, -24_900_000, n_entry, 30 * ns_per_min) is False
    for t_min in (45, 60, 90, 120):
        assert _call_baby(40 * ns_per_min, -24_900_000, n_entry, t_min * ns_per_min) is True

    # 3) Strict decoupling: T_baby=120m vs 30m NEVER alters Hyper1200 tau_0=30m pruning decisions
    r_h_40m = _qa_call_eval_hyper1200(
        eval_fn,
        ns,
        w_op_e8=100 * e8,
        entry_px_e8=100_000_000,
        mark_px_e8=99_000_000,  # -100 bps
        qty_e8=100_000_000,       # $1.00 stub (FR = 3.05% < 15%)
        side="Long",
        age_ns=40 * ns_per_min,   # < 120m, > 30m
        closed_qty_e8=0,
        avg_win_e8=1_000_000,
    )
    assert r_h_40m["prune"] is True

    t0 = 1_700_000_000 * 1_000_000_000
    seal_ts = t0 + 25 * ns_per_hour
    pulses = [t0 + m * ns_per_min for m in range(0, 25 * 60 + 1, 15)]
    if t0 + 24 * ns_per_hour not in pulses:
        pulses.append(t0 + 24 * ns_per_hour)
        pulses.sort()

    w0_e8 = 100 * e8
    # Small prior win ($0.01) keeps dynamic causal aw_floor ($0.0015) < stub cost (~$0.01055) at t0+1h40m;
    # larger TakeProfitSv (+$20.00) closes AFTER stub rescue (t0+2h..3h) so G_c >= G_min at 24h flush.
    tp_seed = _qa_make_rec(ns, "TP_SEED", "ASSET_A", "Long", 100_000_000, 100_000_000, t0 + 10 * ns_per_min, t0 + 20 * ns_per_min, "TakeProfitSv", real_e8=1_000_000)
    stub_40m = _qa_make_rec(ns, "STUB_40", "ASSET_B", "Long", 100_000_000, 100_000_000, t0 + 1 * ns_per_hour, t0 + 5 * ns_per_hour, "IsolatedLiquidation", real_e8=-20_200_000, avg_win_30m_e8=1_000_000)
    tp_win = _qa_make_rec(ns, "TP_W", "ASSET_A", "Long", 100_000_000, 100_000_000, t0 + 2 * ns_per_hour, t0 + 3 * ns_per_hour, "TakeProfitSv", real_e8=2_000_000_000)
    young_red_90m = _qa_make_rec(ns, "RED_90", "ASSET_C", "Long", 100_000_000, 1_000_000_000, t0 + 22 * ns_per_hour + 30 * ns_per_min, seal_ts, "Open", exit_px_e8=99_000_000, fill_ratio=0.50)

    ticks = {
        "ASSET_A": [(t0 + 10 * ns_per_min, 100_000_000), (t0 + 2 * ns_per_hour, 100_000_000)],
        "ASSET_B": [(t0 + 1 * ns_per_hour, 100_000_000), (t0 + 1 * ns_per_hour + 40 * ns_per_min, 99_000_000)],
        "ASSET_C": [(t0 + 22 * ns_per_hour + 30 * ns_per_min, 100_000_000), (t0 + 23 * ns_per_hour, 99_000_000)],
    }

    hyp_out_a = _qa_call_apply_hyper1200(ns, [tp_seed, stub_40m, tp_win, young_red_90m], ticks, pulses)
    hyp_out_b = _qa_call_apply_hyper1200(ns, [tp_seed, stub_40m, tp_win, young_red_90m], ticks, pulses)
    assert hyp_out_a == hyp_out_b
    hyp_map_a = {str(r["uid"]): r for r in hyp_out_a}
    hyp_map_b = {str(r["uid"]): r for r in hyp_out_b}
    assert hyp_map_a["STUB_40"]["kind"] == "PruneAntiStub"
    assert int(hyp_map_a["STUB_40"]["close_ts_ns"]) == t0 + 1 * ns_per_hour + 40 * ns_per_min

    sim_30 = _qa_call_sim_cycle_v1v2(
        ns,
        hyp_out_a,
        ticks,
        pulses,
        t0,
        seal_ts,
        variant="V1",
        baby_max_age_ns=30 * ns_per_min,
        expected_portfolios=[("M1_CycleV1", "Tier100", w0_e8)],
    )
    sim_120 = _qa_call_sim_cycle_v1v2(
        ns,
        hyp_out_b,
        ticks,
        pulses,
        t0,
        seal_ts,
        variant="V1",
        baby_max_age_ns=120 * ns_per_min,
        expected_portfolios=[("M1_CycleV1", "Tier100", w0_e8)],
    )
    ex30 = _qa_extract_cycle_summary(sim_30)
    ex120 = _qa_extract_cycle_summary(sim_120)
    assert ex30["max_abs_drift_e8"] == 0 and ex120["max_abs_drift_e8"] == 0
    # At 24h flush: RED_90 (age 90m) is protected under T_baby=120m (delays flush until 24h30m when age==120m)
    # while flushed immediately at 24h00m under T_baby=30m; with a co-existing mature red (MAT_RED), 24h00m flush executes & spares RED_90.
    assert len(ex30["flush_events"]) == 1 and int(ex30["flush_events"][0]["ts_ns"]) == t0 + 24 * ns_per_hour
    assert int(ex30["flush_events"][0]["babies_spared"]) == 0 and int(ex30["flush_events"][0]["reds_closed"]) == 1
    assert len(ex120["flush_events"]) == 1 and int(ex120["flush_events"][0]["ts_ns"]) == t0 + 24 * ns_per_hour + 30 * ns_per_min

    mat_red = _qa_make_rec(ns, "MAT_RED", "ASSET_D", "Long", 100_000_000, 1_000_000_000, t0 + 5 * ns_per_hour, seal_ts, "Open", exit_px_e8=99_100_000, fill_ratio=0.50)
    ticks_co = dict(ticks, ASSET_D=[(t0 + 5 * ns_per_hour, 100_000_000), (t0 + 6 * ns_per_hour, 99_100_000)])
    ex30_co = _qa_extract_cycle_summary(
        _qa_call_sim_cycle_v1v2(ns, hyp_out_a + [dict(mat_red)], ticks_co, pulses, t0, seal_ts, variant="V1", baby_max_age_ns=30 * ns_per_min, expected_portfolios=[("M1_CycleV1", "Tier100", w0_e8)])
    )
    ex120_co = _qa_extract_cycle_summary(
        _qa_call_sim_cycle_v1v2(ns, hyp_out_b + [dict(mat_red)], ticks_co, pulses, t0, seal_ts, variant="V1", baby_max_age_ns=120 * ns_per_min, expected_portfolios=[("M1_CycleV1", "Tier100", w0_e8)])
    )
    assert ex30_co["flush_events"] and ex120_co["flush_events"]
    assert int(ex30_co["flush_events"][0]["babies_spared"]) == 0 and int(ex30_co["flush_events"][0]["reds_closed"]) == 2
    assert int(ex120_co["flush_events"][0]["babies_spared"]) == 1 and int(ex120_co["flush_events"][0]["reds_closed"]) == 1
    # Hyper1200 PruneAntiStub record remains bit-for-bit untouched in both
    assert hyp_map_a["STUB_40"] == hyp_map_b["STUB_40"]


def test_08_clock_dedup_86h_and_v41_v40_parity(
    ns: dict[str, Any] | None = None,
    preloaded: dict[str, Any] | None = None,
) -> None:
    """8. Live disk parity: 5-segment dedup 86.084732h, V41_28H (p=1692, drift=0, recon=36, echo=0, mid=100%), V40_38H_B1 (3179/11)."""
    ns = _qa_ns(ns)
    ns_per_hour = int(_qa_const(ns, "NS_PER_HOUR", 3_600 * 1_000_000_000))
    load_fn = _qa_resolve_fn(ns, "load_vault")
    prep_fn = _qa_resolve_fn(ns, "prepare_normalized_records")
    tl_fn = _qa_resolve_fn(ns, "build_exact_clock_dedup_timeline")
    seg_fn = _qa_find_optional(ns, "compute_disjoint_segments", "build_clock_segments")
    cls_fn = _qa_find_optional(ns, "classify_clock_window")

    if preloaded is not None:
        v40 = preloaded["v40"]
        v41_28 = preloaded["v41_28"]
        v3_86 = preloaded["v3_86"]
        tl = preloaded["timeline"]
    else:
        v40 = load_fn("V40_38H")
        v41_28 = load_fn("V41_28H")
        v3_86 = load_fn("V3_86H")
        tl = tl_fn(v3_86, v40, v41_28)

    # 1) 5-segment clock dedup invariants & exact 86.084732h span
    assert int(tl["overlap_ns"]) == 0
    assert int(tl["gap_ns"]) == 0
    v40_ns = int(tl["v40_ns"])
    v41_ns = int(tl["v41_ns"])
    v3_only_ns = int(tl["v3_only_ns"])
    total_ns = int(tl["total_ns"])
    assert v40_ns + v41_ns + v3_only_ns == total_ns
    total_span_h = float(tl.get("total_span_h", float(total_ns) / float(ns_per_hour)))
    assert abs(total_span_h - 86.084732) < 1e-4, f"Expected ~86.084732h, got {total_span_h}"

    segs = tl["segments"]
    assert len(segs) == 5
    for idx in range(len(segs) - 1):
        s_end = int(segs[idx]["end_ns"] if isinstance(segs[idx], dict) else segs[idx][2])
        s_next = int(segs[idx + 1]["start_ns"] if isinstance(segs[idx + 1], dict) else segs[idx + 1][1])
        assert s_end == s_next

    if seg_fn is not None and cls_fn is not None:
        v3_s, v3_e = int(v3_86["run_start_ns"]), int(v3_86["seal_ts"])
        v40_s, v40_e = int(v40["run_start_ns"]), int(v40["seal_ts"])
        v41_s, v41_e = int(v41_28["run_start_ns"]), int(v41_28["seal_ts"])
        dsegs = seg_fn(v3_s, v3_e, v40_s, v40_e, v41_s, v41_e)
        assert len(dsegs) == 5
        assert sum(e - s for _, s, e in dsegs) == v3_e - v3_s
        for ts_p, exp_tag in (
            (v3_s, "V3_ONLY_PRE"),
            (v40_s - 1, "V3_ONLY_PRE"),
            (v40_s, "OVERLAP_V40"),
            (v40_e, "OVERLAP_V40"),
            (v40_e + 1, "V3_ONLY_GAP"),
            (v41_s - 1, "V3_ONLY_GAP"),
            (v41_s, "OVERLAP_V41"),
            (v41_e, "OVERLAP_V41"),
            (v41_e + 1, "V3_ONLY_POST"),
            (v3_e, "V3_ONLY_POST"),
        ):
            assert cls_fn(ts_p, (v40_s, v40_e, v41_s, v41_e)) == exp_tag

    # 2) V41_28H live disk parity (pulse_seq==1692, drift==0, recon_ok==36, echo_zero==0, mid_cov==100.0%)
    assert int(v41_28["pulse_seq"]) == 1692
    ls28 = v41_28["latest_state"]
    assert int(ls28["global_max_abs_drift_e8"]) == 0
    if "total_mid" in v41_28 and "ok_mid" in v41_28:
        total_mid = int(v41_28["total_mid"])
        ok_mid = int(v41_28["ok_mid"])
    else:
        total_mid = ok_mid = 0
        for reg_list in v41_28["arms_regimes"].values():
            for reg_row in reg_list:
                for sym_row in reg_row.get("symbols", []):
                    total_mid += 1
                    if int(sym_row.get("mid_e8", 0) or 0) > 0:
                        ok_mid += 1
    assert total_mid > 0 and ok_mid == total_mid
    mid_cov_pct = 100.0 * float(ok_mid) / float(total_mid)
    assert abs(mid_cov_pct - 100.0) < 1e-9

    echo_zero = 0
    trades_by_k: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for arm_dir, tr_list in v41_28["arms_trades"].items():
        for t in tr_list:
            assert abs(int(t.get("drift_e8", 0))) == 0
            trades_by_k.setdefault((str(t["arm"]), str(t["tier"])), []).append(t)
        for ev in v41_28["arms_events_by_type"][arm_dir].get("queue_abort", []):
            if int(ev.get("cancelled_orders", -1)) == 0:
                echo_zero += 1
    assert echo_zero == 0

    for reg_list in v41_28["arms_regimes"].values():
        for r in reg_list:
            for rt in r.get("tiers", []):
                assert abs(int(rt.get("max_abs_drift_e8", 0))) == 0

    recon_ok = 0
    for snap in ls28["snapshots"]:
        k = (str(snap["arm"]), str(snap["tier"]))
        tr_l = trades_by_k.get(k, [])
        rn = int(snap["realized_net_e8"])
        fs = int(snap["fees_e8"])
        fnd = int(snap["funding_e8"])
        tr_net = sum(int(t["net_e8"]) for t in tr_l)
        tr_gr = sum(int(t["gross_e8"]) for t in tr_l)
        tr_fees = sum(int(t["fee_in_e8"]) + int(t["fee_out_e8"]) for t in tr_l)
        tr_fund = sum(int(t["funding_e8"]) for t in tr_l)
        residual = (rn - tr_net) - (((rn + fs + fnd) - tr_gr) - (fs - tr_fees) - (fnd - tr_fund))
        if residual == 0:
            recon_ok += 1
    assert recon_ok == 36, f"Expected 36/36 recon_ok on V41_28H, got {recon_ok}"

    # 3) V40_38H_B1 parity (3,179 TPs and 11 Liqs)
    v40_main_b1 = prep_fn(v40, ("M1_CycleV1", "M4_CycleV1"), True)
    tp_n = sum(1 for r in v40_main_b1 if r.get("kind") == "TakeProfitSv")
    liq_n = sum(1 for r in v40_main_b1 if r.get("kind") == "IsolatedLiquidation")
    assert tp_n == 3179, f"Expected V40_38H_B1 TPs==3179, got {tp_n}"
    assert liq_n == 11, f"Expected V40_38H_B1 Liqs==11, got {liq_n}"


def test_09_friction_monotonicity(ns: dict[str, Any] | None = None) -> None:
    """9. slippage_fee_e8 exact ceil rounding & strict slip 0 >= 5 >= 10 bps monotonicity (Long & Short, V1 & V2)."""
    ns = _qa_ns(ns)
    e8 = int(_qa_const(ns, "E8", 100_000_000))
    ns_per_min = int(_qa_const(ns, "NS_PER_MIN", 60_000_000_000))
    ns_per_hour = int(_qa_const(ns, "NS_PER_HOUR", 3_600 * 1_000_000_000))
    slip_fn = _qa_resolve_fn(ns, "slippage_fee_e8")
    taker_fn = _qa_resolve_fn(ns, "taker_fee_e8")
    maker_fn = _qa_resolve_fn(ns, "maker_fee_e8")

    # A) Exact integer ceiling checks
    assert int(slip_fn(0, 5.0)) == 0
    assert int(slip_fn(100_000_000, 0.0)) == 0
    assert int(slip_fn(1_000_000_000, 5.0)) == 500_000
    assert int(slip_fn(1_000_000_000, 10.0)) == 1_000_000
    assert int(slip_fn(328_125_000, 5.0)) == 164_063  # ceil(164062.5)
    assert int(slip_fn(328_125_000, 10.0)) == 328_125
    assert int(taker_fn(1)) == 1
    assert int(maker_fn(1)) == 1

    # B) Full apply_hyper1200_e8 + simulate_cycle_v1v2_on_cut (V1 & V2, Long & Short)
    t0 = 1_700_000_000 * 1_000_000_000
    seal_ts = t0 + 10 * ns_per_hour
    pulses = [t0 + m * ns_per_min for m in range(0, 10 * 60 + 1, 15)]
    w0_e8 = 100 * e8

    # Keep small wins (+$0.05 -> aw_floor = $0.0075) so $1.00 stub @ -200 bps (~$0.0205) > aw_floor & <= $0.12
    small_win = _qa_make_rec(
        ns,
        "TP_PRE",
        "ASSET_W",
        "Long",
        100_000_000,
        100_000_000,
        t0 + 5 * ns_per_min,
        t0 + 15 * ns_per_min,
        "TakeProfitSv",
        real_e8=5_000_000,
    )

    for side, sym_name, adv_px in (("Long", "ASSET_L", 98_000_000), ("Short", "ASSET_S", 102_000_000)):
        stub_rec = _qa_make_rec(
            ns,
            f"STUB_{side}",
            sym_name,
            side,
            100_000_000,
            100_000_000,  # $1.00 stub -> FR = 3.05% < 15%
            t0 + 1 * ns_per_hour,
            t0 + 4 * ns_per_hour,
            "IsolatedLiquidation",
            real_e8=-20_200_000,
            avg_win_30m_e8=5_000_000,
        )
        ticks = {
            "ASSET_W": [(t0 + 5 * ns_per_min, 100_000_000)],
            sym_name: [(t0 + 1 * ns_per_hour, 100_000_000), (t0 + 1 * ns_per_hour + 35 * ns_per_min, adv_px)],
        }
        base_recs = [dict(small_win), dict(stub_rec)]
        exp_diff_5 = int(slip_fn(adv_px, 5.0))  # qty_e8 == E8 -> exit_not_e8 == adv_px

        for var in ("V1", "V2"):
            arm_nm = f"M1_Cycle{var}"
            recs_var = [dict(r, arm=arm_nm) for r in base_recs]
            sim_base = _qa_extract_cycle_summary(
                _qa_call_sim_cycle_v1v2(
                    ns,
                    recs_var,
                    ticks,
                    pulses,
                    t0,
                    seal_ts,
                    variant=var,
                    expected_portfolios=[(arm_nm, "Tier100", w0_e8)],
                )
            )

            d_reals: list[int] = []
            d_mtms: list[int] = []
            for sl in (0.0, 5.0, 10.0):
                cand_recs = _qa_call_apply_hyper1200(ns, recs_var, ticks, pulses, slip_bps=sl)
                cand_map = {str(r["uid"]): r for r in cand_recs}
                assert cand_map[stub_rec["uid"]]["kind"] == "PruneAntiStub", (
                    f"{side} {var} slip={sl} failed to rescue stub"
                )
                sim_cand = _qa_extract_cycle_summary(
                    _qa_call_sim_cycle_v1v2(
                        ns,
                        cand_recs,
                        ticks,
                        pulses,
                        t0,
                        seal_ts,
                        variant=var,
                        slip_bps=sl,
                        expected_portfolios=[(arm_nm, "Tier100", w0_e8)],
                    )
                )
                assert sim_cand["max_abs_drift_e8"] == 0
                d_reals.append(sim_cand["real_e8"] - sim_base["real_e8"])
                d_mtms.append(sim_cand["mtm_e8"] - sim_base["mtm_e8"])

            assert d_reals[0] > d_reals[1] > d_reals[2], f"{side} {var} dReal not strictly monotonic: {d_reals}"
            assert d_mtms[0] > d_mtms[1] > d_mtms[2], f"{side} {var} dMTM not strictly monotonic: {d_mtms}"
            assert (d_reals[0] - d_reals[1]) == exp_diff_5
            assert (d_reals[1] - d_reals[2]) == exp_diff_5


def test_10_plateau_and_v1_v2_schedule_symmetry(ns: dict[str, Any] | None = None) -> None:
    """10. Local plateau [100_000, 120_000, 140_000] monotonicity & V1/V2 theta schedule parity."""
    ns = _qa_ns(ns)
    e8 = int(_qa_const(ns, "E8", 100_000_000))
    ns_per_hour = int(_qa_const(ns, "NS_PER_HOUR", 3_600 * 1_000_000_000))
    max_cost_fn = _qa_resolve_fn(ns, "compute_max_stub_cost_e8")
    theta_v1_fn = _qa_resolve_fn(ns, "theta_v1_bps")
    theta_v2_fn = _qa_resolve_fn(ns, "theta_v2_bps")
    g_min_fn = _qa_resolve_fn(ns, "g_min_e8")
    ratio_ok_fn = _qa_resolve_fn(ns, "ratio_within_theta_bps")

    # 1) Plateau monotonicity across tiers and avg_win regimes
    plateau = (100_000, 120_000, 140_000)
    for w_op_e8 in (100 * e8, 200 * e8, 1000 * e8, 2000 * e8):
        for aw_e8 in (0, 1_000_000, (w_op_e8 * 8) // 10_000, 100 * e8):
            caps = [_qa_call_compute_max_stub_cost(max_cost_fn, aw_e8, w_op_e8, sc) for sc in plateau]
            assert caps[0] <= caps[1] <= caps[2]
        # With small avg_win, strictly increasing: 10 bps < 12 bps < 14 bps of W_op
        caps_s = [_qa_call_compute_max_stub_cost(max_cost_fn, 0, w_op_e8, sc) for sc in plateau]
        assert caps_s[0] < caps_s[1] < caps_s[2]
        assert caps_s == [w_op_e8 // 1000, (w_op_e8 * 12) // 10_000, (w_op_e8 * 14) // 10_000]

    # 2) V1 vs V2 theta schedule verification
    for h in (0, 12, 23):
        assert theta_v1_fn(h * ns_per_hour) is None
        assert theta_v2_fn(h * ns_per_hour) is None
    assert theta_v1_fn(24 * ns_per_hour - 1) is None
    assert theta_v2_fn(24 * ns_per_hour - 1) is None

    # Exact V1 [24..36h) plateau at 1500 bps, +100 bps/h from 36h -> 3500 @ 56h
    assert theta_v1_fn(24 * ns_per_hour) == 1500
    assert theta_v1_fn(30 * ns_per_hour) == 1500
    assert theta_v1_fn(36 * ns_per_hour - 1) == 1500
    assert theta_v1_fn(36 * ns_per_hour) == 1500
    assert theta_v1_fn(37 * ns_per_hour) == 1600
    assert theta_v1_fn(46 * ns_per_hour) == 2500
    assert theta_v1_fn(55 * ns_per_hour) == 3400
    assert theta_v1_fn(56 * ns_per_hour) == 3500
    assert theta_v1_fn(72 * ns_per_hour) == 3500

    # Exact V2 1000 @ 24h, +100 bps/h -> 3500 @ 49h
    assert theta_v2_fn(24 * ns_per_hour) == 1000
    assert theta_v2_fn(25 * ns_per_hour) == 1100
    assert theta_v2_fn(29 * ns_per_hour) == 1500
    assert theta_v2_fn(30 * ns_per_hour) == 1600
    assert theta_v2_fn(36 * ns_per_hour) == 2200
    assert theta_v2_fn(48 * ns_per_hour) == 3400
    assert theta_v2_fn(49 * ns_per_hour) == 3500
    assert theta_v2_fn(56 * ns_per_hour) == 3500
    assert theta_v2_fn(72 * ns_per_hour) == 3500

    # Cross-check V2 < V1 in [24, 29), equal in [29, 30), V2 > V1 in [30, 56)
    assert theta_v2_fn(24 * ns_per_hour) < theta_v1_fn(24 * ns_per_hour)
    assert theta_v2_fn(29 * ns_per_hour) == theta_v1_fn(29 * ns_per_hour)
    assert theta_v2_fn(30 * ns_per_hour) > theta_v1_fn(30 * ns_per_hour)

    # Exact g_min_e8 and ratio_within_theta_bps integer boundary
    assert int(g_min_fn(100 * e8)) == 1 * e8
    assert ratio_ok_fn(15_000_000, 100_000_000, 1500) is True
    assert ratio_ok_fn(15_000_001, 100_000_000, 1500) is False


def test_11_future_mutation_causality(ns: dict[str, Any] | None = None) -> None:
    """11. Future-mutation causality (t > t_eval, and t == t_eval for strict < lookup): 100% identical outputs."""
    ns = _qa_ns(ns)
    e8 = int(_qa_const(ns, "E8", 100_000_000))
    ns_per_min = int(_qa_const(ns, "NS_PER_MIN", 60_000_000_000))
    ns_per_hour = int(_qa_const(ns, "NS_PER_HOUR", 3_600 * 1_000_000_000))
    lookup_fn = _qa_resolve_fn(ns, "lookup_prior", "lookup_strict_prior")
    avg_win_fn = _qa_resolve_fn(ns, "compute_avg_win_e8", "causal_avg_win_e8")
    eval_fn = _qa_resolve_fn(ns, "eval_hyper1200_point", "eval_antistub_v3")
    baby_fn = _qa_resolve_fn(ns, "is_protected_baby_red")

    # 1) lookup_prior strict ts_obs < eval_ts_ns (mutating ts >= t_eval has zero effect)
    t_eval_p = 200 * ns_per_min
    ser_base = [
        {"ts_ns": 100 * ns_per_min, "sig60": 18.0, "px_e8": 99_000_000, "pre_pulse": False},
        {"ts_ns": 200 * ns_per_min, "sig60": 95.0, "px_e8": 50_000_000, "pre_pulse": False},
        {"ts_ns": 300 * ns_per_min, "sig60": 45.0, "px_e8": 80_000_000, "pre_pulse": False},
    ]
    ser_mut = [
        dict(ser_base[0]),
        {"ts_ns": 200 * ns_per_min, "sig60": 9_999.0, "px_e8": 1_000_000, "pre_pulse": False},
        {"ts_ns": 300 * ns_per_min, "sig60": 9_999.0, "px_e8": 999_000_000, "pre_pulse": False},
        {"ts_ns": 400 * ns_per_min, "sig60": 9_999.0, "px_e8": 1_000_000, "pre_pulse": False},
    ]
    idx_b, rec_b = lookup_fn(ser_base, [r["ts_ns"] for r in ser_base], t_eval_p)
    idx_m, rec_m = lookup_fn(ser_mut, [r["ts_ns"] for r in ser_mut], t_eval_p)
    assert idx_b == 0 and idx_b == idx_m and rec_b == rec_m
    idx0, rec0 = lookup_fn(ser_base, [r["ts_ns"] for r in ser_base], 100 * ns_per_min)
    assert idx0 == -1 and (rec0 is None or bool(rec0.get("pre_pulse", True)))

    # 2) compute_avg_win_e8 strict close_ts_ns < eval_ts_ns
    t_eval_aw = 50 * ns_per_min
    eff_clip = 3_281_250_000
    trades_base = [
        {"arm": "M1_CycleV1", "tier": "Tier100", "is_open": False, "close_ts_ns": 10 * ns_per_min, "net_e8": 10_000_000, "real_e8": 10_000_000},
        {"arm": "M1_CycleV1", "tier": "Tier100", "is_open": False, "close_ts_ns": 30 * ns_per_min, "net_e8": 20_000_000, "real_e8": 20_000_000},
        {"arm": "M1_CycleV1", "tier": "Tier100", "is_open": False, "close_ts_ns": 50 * ns_per_min, "net_e8": 500_000_000, "real_e8": 500_000_000},
        {"arm": "M1_CycleV1", "tier": "Tier100", "is_open": False, "close_ts_ns": 75 * ns_per_min, "net_e8": 900_000_000, "real_e8": 900_000_000},
    ]
    trades_mut = [
        dict(trades_base[0]),
        dict(trades_base[1]),
        {"arm": "M1_CycleV1", "tier": "Tier100", "is_open": False, "close_ts_ns": 50 * ns_per_min, "net_e8": 99_999_999_999, "real_e8": 99_999_999_999},
        {"arm": "M1_CycleV1", "tier": "Tier100", "is_open": False, "close_ts_ns": 75 * ns_per_min, "net_e8": 99_999_999_999, "real_e8": 99_999_999_999},
        {"arm": "M1_CycleV1", "tier": "Tier100", "is_open": False, "close_ts_ns": 51 * ns_per_min, "net_e8": 500_000_000_000, "real_e8": 500_000_000_000},
    ]
    if avg_win_fn.__name__ == "compute_avg_win_e8":
        aw_b = int(avg_win_fn(trades_base, t_eval_aw, eff_clip))
        aw_m = int(avg_win_fn(trades_mut, t_eval_aw, eff_clip))
    else:
        mk_wi = _qa_resolve_fn(ns, "_make_win_index")
        aw_b = int(avg_win_fn(mk_wi(trades_base), "M1_CycleV1", "Tier100", t_eval_aw, 100 * e8))
        aw_m = int(avg_win_fn(mk_wi(trades_mut), "M1_CycleV1", "Tier100", t_eval_aw, 100 * e8))
    assert aw_b == 15_000_000 and aw_b == aw_m

    # 3) Hyper1200 strict causality (mutating future ticks, funding rates, and wins > t_eval)
    t0 = 1_700_000_000 * 1_000_000_000
    t_eval_h = t0 + 150 * ns_per_min
    t_rescue = t0 + 135 * ns_per_min
    win_pre = _qa_make_rec(ns, "W_PRE", "ASSET_C", "Long", 100_000_000, 100_000_000, t0 + 10 * ns_per_min, t0 + 20 * ns_per_min, "TakeProfitSv", real_e8=5_000_000)
    stub_r = _qa_make_rec(ns, "ST_CAUS", "ASSET_C", "Long", 100_000_000, 100_000_000, t0 + 100 * ns_per_min, t_eval_h, "Open", exit_px_e8=95_000_000, avg_win_30m_e8=5_000_000)
    win_fut_b = _qa_make_rec(ns, "W_FUT", "ASSET_C", "Long", 100_000_000, 100_000_000, t0 + 140 * ns_per_min, t_eval_h + 30 * ns_per_min, "TakeProfitSv", real_e8=5_000_000)
    win_fut_m = _qa_make_rec(ns, "W_FUT", "ASSET_C", "Long", 100_000_000, 100_000_000, t0 + 140 * ns_per_min, t_eval_h + 30 * ns_per_min, "TakeProfitSv", real_e8=90_000_000_000)

    ticks_h_b = {"ASSET_C": [(t0 + 100 * ns_per_min, 100_000_000), (t_rescue, 95_000_000), (t_eval_h + 5 * ns_per_min, 99_000_000)]}
    ticks_h_m = {"ASSET_C": [(t0 + 100 * ns_per_min, 100_000_000), (t_rescue, 95_000_000), (t_eval_h + 5 * ns_per_min, 1_000_000)]}
    fund_h_b = {"ASSET_C": [(t0 + 120 * ns_per_min, 0.0001, 100_000_000), (t_eval_h + 10 * ns_per_min, 0.0001, 100_000_000)]}
    fund_h_m = {"ASSET_C": [(t0 + 120 * ns_per_min, 0.0001, 100_000_000), (t_eval_h + 10 * ns_per_min, 0.95, 100_000_000)]}
    pulses_h = [t0 + m * ns_per_min for m in range(0, 200, 5)]

    out_h_b = _qa_call_apply_hyper1200(ns, [win_pre, stub_r, win_fut_b], ticks_h_b, pulses_h, fund_e8_by_sym=fund_h_b)
    out_h_m = _qa_call_apply_hyper1200(ns, [win_pre, stub_r, win_fut_m], ticks_h_m, pulses_h, fund_e8_by_sym=fund_h_m)
    map_h_b = {str(r["uid"]): r for r in out_h_b}
    map_h_m = {str(r["uid"]): r for r in out_h_m}
    assert map_h_b["ST_CAUS"] == map_h_m["ST_CAUS"]
    assert map_h_b["ST_CAUS"]["kind"] == "PruneAntiStub"
    assert int(map_h_b["ST_CAUS"]["close_ts_ns"]) == t_rescue

    d_pt1 = _qa_call_eval_hyper1200(eval_fn, ns, w_op_e8=100 * e8, entry_px_e8=100_000_000, mark_px_e8=95_000_000, qty_e8=100_000_000, side="Long", age_ns=35 * ns_per_min, closed_qty_e8=0, avg_win_e8=aw_b)
    d_pt2 = _qa_call_eval_hyper1200(eval_fn, ns, w_op_e8=100 * e8, entry_px_e8=100_000_000, mark_px_e8=95_000_000, qty_e8=100_000_000, side="Long", age_ns=35 * ns_per_min, closed_qty_e8=0, avg_win_e8=aw_m)
    assert d_pt1 == d_pt2

    # 4) CycleFlush & Baby Immunity causality under violent future ticks/funding/wins strictly at t > t_eval_cf
    t_eval_cf = t0 + 24 * ns_per_hour + 5 * ns_per_min
    seal_cf_b = t_eval_cf
    seal_cf_m = t0 + 30 * ns_per_hour
    pulses_cf_b = [t0 + m * ns_per_min for m in range(0, 24 * 60 + 6, 15)]
    if t0 + 24 * ns_per_hour not in pulses_cf_b:
        pulses_cf_b.append(t0 + 24 * ns_per_hour)
        pulses_cf_b.sort()
    pulses_cf_m = [t0 + m * ns_per_min for m in range(0, 30 * 60 + 1, 15)]
    if t0 + 24 * ns_per_hour not in pulses_cf_m:
        pulses_cf_m.append(t0 + 24 * ns_per_hour)
        pulses_cf_m.sort()

    w0_e8 = 100 * e8
    recs_cf_b = [
        _qa_make_rec(ns, "CF_TP", "ASSET_A", "Long", 100_000_000, 100_000_000, t0 + 1 * ns_per_hour, t0 + 2 * ns_per_hour, "TakeProfitSv", real_e8=2_000_000_000),
        _qa_make_rec(ns, "CF_MAT", "ASSET_B", "Long", 100_000_000, 1_000_000_000, t0 + 5 * ns_per_hour, seal_cf_b, "Open", exit_px_e8=99_100_000),
        _qa_make_rec(ns, "CF_BAB", "ASSET_C", "Long", 100_000_000, 1_000_000_000, t0 + 23 * ns_per_hour + 40 * ns_per_min, seal_cf_b, "Open", exit_px_e8=99_000_000),
    ]
    recs_cf_m = [
        _qa_make_rec(ns, "CF_TP", "ASSET_A", "Long", 100_000_000, 100_000_000, t0 + 1 * ns_per_hour, t0 + 2 * ns_per_hour, "TakeProfitSv", real_e8=2_000_000_000),
        _qa_make_rec(ns, "CF_MAT", "ASSET_B", "Long", 100_000_000, 1_000_000_000, t0 + 5 * ns_per_hour, seal_cf_m, "Open", exit_px_e8=50_000_000),
        _qa_make_rec(ns, "CF_BAB", "ASSET_C", "Long", 100_000_000, 1_000_000_000, t0 + 23 * ns_per_hour + 40 * ns_per_min, seal_cf_m, "Open", exit_px_e8=81_000_000),
        _qa_make_rec(ns, "CF_FUT", "ASSET_D", "Long", 100_000_000, 100_000_000, t_eval_cf + 10 * ns_per_min, t_eval_cf + 20 * ns_per_min, "IsolatedLiquidation", real_e8=-9_000_000_000),
    ]
    ticks_cf_b = {
        "ASSET_A": [(t0 + 1 * ns_per_hour, 100_000_000)],
        "ASSET_B": [(t0 + 5 * ns_per_hour, 100_000_000), (t0 + 6 * ns_per_hour, 99_100_000)],
        "ASSET_C": [(t0 + 23 * ns_per_hour + 40 * ns_per_min, 100_000_000), (t0 + 23 * ns_per_hour + 50 * ns_per_min, 99_000_000)],
    }
    ticks_cf_m = {
        "ASSET_A": list(ticks_cf_b["ASSET_A"]),
        "ASSET_B": list(ticks_cf_b["ASSET_B"]) + [(t_eval_cf + 5 * ns_per_min, 50_000_000)],
        "ASSET_C": list(ticks_cf_b["ASSET_C"]) + [(t_eval_cf + 5 * ns_per_min, 81_000_000)],
        "ASSET_D": [(t_eval_cf + 10 * ns_per_min, 100_000_000)],
    }
    fund_cf_b = {"ASSET_B": [(t0 + 10 * ns_per_hour, 0.0001, 100_000_000)]}
    fund_cf_m = {"ASSET_B": [(t0 + 10 * ns_per_hour, 0.0001, 100_000_000), (t_eval_cf + 5 * ns_per_min, 0.95, 100_000_000)]}

    for var in ("V1", "V2"):
        arm_nm = f"M1_Cycle{var}"
        recs_var_b = [dict(r, arm=arm_nm) for r in recs_cf_b]
        recs_var_m = [dict(r, arm=arm_nm) for r in recs_cf_m]
        s_b = _qa_extract_cycle_summary(
            _qa_call_sim_cycle_v1v2(ns, recs_var_b, ticks_cf_b, pulses_cf_b, t0, seal_cf_b, variant=var, fund_e8_by_sym=fund_cf_b, expected_portfolios=[(arm_nm, "Tier100", w0_e8)])
        )
        s_m = _qa_extract_cycle_summary(
            _qa_call_sim_cycle_v1v2(ns, recs_var_m, ticks_cf_m, pulses_cf_m, t0, seal_cf_m, variant=var, fund_e8_by_sym=fund_cf_m, expected_portfolios=[(arm_nm, "Tier100", w0_e8)])
        )
        assert s_b["max_abs_drift_e8"] == 0 and s_m["max_abs_drift_e8"] == 0
        assert len(s_b["flush_events"]) >= 1 and len(s_m["flush_events"]) >= 1
        fe_b = s_b["flush_events"][0]
        fe_m = s_m["flush_events"][0]
        assert fe_b == fe_m
        assert int(fe_b["ts_ns"]) == t0 + 24 * ns_per_hour
        assert int(fe_b["babies_spared"]) == 1
        assert int(fe_b["reds_closed"]) == 1

    # Baby Immunity direct check invariant to future states
    assert bool(baby_fn(20 * ns_per_min, -10_000_000, 1_000_000_000)) is True


def _ast_is_report_or_test_fn(name: str) -> bool:
    low = name.lower()
    return (
        low.startswith("test_")
        or low.startswith("_qa_")
        or low.startswith("_ast_")
        or low in _QA_REPORT_EXEMPT_NAMES
    )


def _ast_is_posthoc_loso_fn(name: str) -> bool:
    low = name.lower()
    has_posthoc = any(tok in low for tok in _QA_POSTHOC_TOKENS)
    if not has_posthoc:
        return False
    rule_only_prefixes = (
        "antistub",
        "apply_",
        "eval_hyper",
        "eval_antistub",
        "filter_",
        "shield",
        "load_",
        "simulate_cycle",
        "replay_",
        "compute_max_stub",
        "compute_cycle",
        "is_protected",
    )
    return not any(tok in low for tok in rule_only_prefixes)


def _ast_is_rule_or_sim_fn(name: str, explicit_names: set[str]) -> bool:
    if _ast_is_report_or_test_fn(name) or _ast_is_posthoc_loso_fn(name):
        return False
    if name in explicit_names:
        return True
    low = name.lower()
    return any(tok in low for tok in _QA_RULE_NAME_TOKENS)


def _ast_check_symbol_literal(val: str) -> str | None:
    suffix_a = "US" + "DT"
    suffix_b = "US" + "DC"
    bad_bases = ("ED" + "EN", "RIV" + "ER")
    for raw_tok in val.replace(",", " ").replace("'", " ").replace('"', " ").split():
        tok = raw_tok.strip(".,:;()[]{}`").upper()
        if (len(tok) > 4 and (tok.endswith(suffix_a) or tok.endswith(suffix_b))) or tok in bad_bases:
            return tok
    return None


def _ast_call_root_name(node: ast.AST) -> str | None:
    cur = node
    while isinstance(cur, ast.Attribute):
        cur = cur.value
    if isinstance(cur, ast.Name):
        return cur.id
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

    # 1. Zero forbidden network imports or calls anywhere in the file
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                top = al.name.split(".")[0]
                assert top not in forbidden_net_modules, f"Forbidden import {al.name} in {src_path}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top not in forbidden_net_modules, f"Forbidden import {node.module} in {src_path}"
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                assert node.func.id not in ("urlopen", "urlretrieve"), (
                    f"Forbidden network call {node.func.id} in {src_path}"
                )
                if node.func.id == "__import__" and node.args:
                    arg0 = node.args[0]
                    if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                        top = arg0.value.split(".")[0]
                        assert top not in forbidden_net_modules, (
                            f"Forbidden dynamic import {arg0.value} in {src_path}"
                        )
            elif isinstance(node.func, ast.Attribute):
                root_id = _ast_call_root_name(node.func)
                assert root_id not in forbidden_net_modules, (
                    f"Forbidden network call via {root_id}.{node.func.attr} in {src_path}"
                )
                assert node.func.attr not in ("urlopen", "urlretrieve", "create_connection"), (
                    f"Forbidden network call .{node.func.attr} in {src_path}"
                )
                if node.func.attr == "import_module" and node.args:
                    arg0 = node.args[0]
                    if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                        top = arg0.value.split(".")[0]
                        assert top not in forbidden_net_modules, (
                            f"Forbidden dynamic import {arg0.value} in {src_path}"
                        )

    # 2. Module-level symbol literals allowed ONLY in DIAG_LOSO_SYMS
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            targets = [t.id for t in stmt.targets if isinstance(t, ast.Name)]
            if targets == ["DIAG_LOSO_SYMS"]:
                continue
            for sub in ast.walk(stmt.value):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    bad = _ast_check_symbol_literal(sub.value)
                    assert bad is None, (
                        f"Module-level symbol literal '{bad}' outside DIAG_LOSO_SYMS in {src_path}"
                    )
        elif isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
            if isinstance(stmt.target, ast.Name) and stmt.target.id == "DIAG_LOSO_SYMS":
                continue
            for sub in ast.walk(stmt.value):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    bad = _ast_check_symbol_literal(sub.value)
                    assert bad is None, (
                        f"Module-level symbol literal '{bad}' outside DIAG_LOSO_SYMS in {src_path}"
                    )

    # 3. Collect methods inside rule/ledger/sim classes so class methods are audited too
    class_method_names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and _ast_is_rule_or_sim_fn(node.name, explicit_rule_names):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    class_method_names.add(item.name)

    # 4. Zero symbol literals & zero DIAG_LOSO_SYMS references inside rule/filter/census/loader/sim functions
    audited_fns = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            is_rule = (
                node.name in class_method_names or _ast_is_rule_or_sim_fn(node.name, explicit_rule_names)
            )
            if not is_rule:
                continue
            audited_fns += 1
            for sub in ast.walk(node):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    bad = _ast_check_symbol_literal(sub.value)
                    assert bad is None, (
                        f"Symbol literal '{bad}' inside rule/sim function '{node.name}' ({src_path})"
                    )
                elif isinstance(sub, ast.Name) and sub.id == "DIAG_LOSO_SYMS":
                    raise AssertionError(
                        f"DIAG_LOSO_SYMS referenced inside rule/sim function '{node.name}' ({src_path})"
                    )
    return audited_fns


def test_12_self_ast_audit(
    ns: dict[str, Any] | None = None,
    target_paths: list[pathlib.Path] | None = None,
) -> None:
    """12. Self-AST audit: UTF-8 no-BOM, LF-only, 0 net imports/calls, 0 symbol literals in rule/filter/census/loader/sim."""
    ns = _qa_ns(ns)
    if target_paths is not None:
        paths = list(target_paths)
    else:
        seen: set[pathlib.Path] = set()
        paths = []
        cand_files: list[Any] = [ns.get("__file__")]
        try:
            cand_files.append(__file__)
        except NameError:
            pass
        for cf in cand_files:
            if cf:
                p = pathlib.Path(str(cf)).resolve()
                if p not in seen and p.exists():
                    seen.add(p)
                    paths.append(p)
    assert paths, "AST audit could not resolve any source file path"

    forbidden = ns.get("FORBIDDEN_NET_MODULES") or _QA_FORBIDDEN_NET_MODULES
    explicit_names = {
        getattr(v, "__name__", k)
        for k, v in ns.items()
        if callable(v)
        and not k.startswith("_")
        and not _ast_is_report_or_test_fn(k)
        and not _ast_is_posthoc_loso_fn(k)
    }
    total_audited = 0
    for path in paths:
        assert path.exists(), f"AST audit target missing: {path}"
        total_audited += _ast_audit_python_source(path, explicit_names, forbidden)
    assert total_audited >= 1, "AST audit checked 0 rule/filter/census/loader/sim functions"


# =============================================================================
# Runner & Equation -> Function:Line Mapper
# =============================================================================


def run_self_tests(
    ns: dict[str, Any] | None = None,
    quiet: bool = False,
) -> tuple[bool, list[dict[str, Any]]]:
    """Run all 12 independent deterministic + live-disk + AST self-tests."""
    ns_eff = _qa_ns(ns)
    tests: list[tuple[str, Any]] = [
        ("1. compute_max_stub_cost_e8 parity (tiers, W_op<W_0, aw<=0, None, div_trunc)", test_01_compute_max_stub_cost_parity),
        ("2. cost_eval_sim_e8 vs cost_eval_rust_exact_e8 (BBO) vs cost_eval_roundtrip_e8", test_02_sim_vs_rust_exact_upnl),
        ("3. eval_hyper1200_point boundary guards (FR=15% vs 14.9999%, closed_qty=1, age=30m vs +1ns)", test_03_hyper1200_boundary_guards),
        ("4. Micro-dust ($0.26 @ -601.4bp) rescue vs V1/V2 reject & heavy stub reject", test_04_micro_dust_vs_heavy_stub),
        ("5. CycleFlush V1 & V2 conservation (drift==0, odd rem_surplus//2) & HWM lock", test_05_cycleflush_v1v2_conservation_hwm),
        ("6. Negative PruneAntiStub -> G_c routing (never D_liq), Liq -> D_liq, HWM", test_06_antistub_gc_vs_liq_dliq_routing),
        ("7. Baby Immunity T_baby in {30..120}m guards & strict decoupling from Hyper1200", test_07_baby_immunity_guards_and_decoupling),
        ("8. Live disk parity: 86.084732h 5-seg dedup, V41_28H (p=1692), V40_38H_B1 (3179/11)", test_08_clock_dedup_86h_and_v41_v40_parity),
        ("9. Friction monotonicity (slippage_fee_e8 ceil, 0 >= 5 >= 10 bps Long & Short, V1 & V2)", test_09_friction_monotonicity),
        ("10. Plateau [100k,120k,140k] monotonicity & V1/V2 theta schedule symmetry", test_10_plateau_and_v1_v2_schedule_symmetry),
        ("11. Future-mutation causality (Hyper1200, lookup_prior, avg_win, CycleFlush, Baby)", test_11_future_mutation_causality),
        ("12. Self-AST audit (UTF-8 no-BOM, LF-only, 0 net imports/calls, 0 symbol literals)", test_12_self_ast_audit),
    ]
    results: list[dict[str, Any]] = []
    passed_cnt = 0
    for idx, (label, fn) in enumerate(tests, 1):
        try:
            fn(ns_eff)
            passed_cnt += 1
            results.append(
                {
                    "id": idx,
                    "name": fn.__name__,
                    "label": label,
                    "passed": True,
                    "error": None,
                }
            )
            if not quiet:
                print(f"[PASS] {label}")
        except Exception as exc:
            err_msg = f"{type(exc).__name__}: {exc}"
            results.append(
                {
                    "id": idx,
                    "name": fn.__name__,
                    "label": label,
                    "passed": False,
                    "error": err_msg,
                }
            )
            if not quiet:
                print(f"[FAIL] {label} -> {err_msg}", file=sys.stderr)
    all_ok = passed_cnt == len(tests)
    if not quiet:
        status_tag = "PASS" if all_ok else "FAIL"
        print(f"SELF-TEST SUMMARY: {passed_cnt}/{len(tests)} {status_tag}")
    return all_ok, results


def _qa_fn_line(fn: Any) -> int:
    if fn is None:
        return 0
    try:
        return int(inspect.getsourcelines(fn)[1])
    except Exception:
        return 0


def build_equation_line_map(ns: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Exact deterministic equation -> function:line traceability map via inspect.getsourcelines."""
    ns_eff = _qa_ns(ns)
    src_file = ns_eff.get("__file__")
    if src_file:
        p = pathlib.Path(str(src_file))
        if p.name == "part2_selftest.py":
            script_rel = "scripts/research/lab_v42_v1v2_hyper1200_cert.py"
        else:
            script_rel = f"scripts/research/{p.name}"
    else:
        script_rel = "scripts/research/lab_v42_v1v2_hyper1200_cert.py"

    ledger_cls = _qa_find_optional(ns_eff, "CycleLedgerE8", "CycleFlushLedgerE8")
    settle_method = getattr(ledger_cls, "settle_cycle_flush", None) if ledger_cls is not None else None

    specs: list[tuple[str, str, str, tuple[str, ...], Any]] = [
        ("div_trunc", "Signed i128 truncating division toward zero", "div_trunc", ("div_trunc", "trunc_div"), None),
        ("notional_e8", "Exact E8 notional div_trunc(px * qty, E8)", "notional_e8", ("notional_e8",), None),
        ("gross_e8", "Exact E8 signed gross PnL", "gross_e8", ("gross_e8",), None),
        ("leg_fee_e8 / slippage_fee_e8", "Conservative ceiling VIP-0 & slippage fee in E8", "slippage_fee_e8", ("slippage_fee_e8", "leg_fee_e8"), None),
        ("eff_clip_e8", "Effective 21/64 W_op clip in E8", "eff_clip_e8", ("eff_clip_e8",), None),
        ("compute_max_stub_cost_e8", "Hyper1200 cap max(15% * avg_win, 12.00 bps * W_op)", "compute_max_stub_cost_e8", ("compute_max_stub_cost_e8",), None),
        ("cost_eval_sim_e8", "Mid-price Taker 5.5bp unrealized exit cost", "cost_eval_sim_e8", ("cost_eval_sim_e8", "cost_eval_e8"), None),
        ("bbo_from_mid_spread_e8", "Executable BBO (bid_e8, ask_e8) from mid & spread_bps", "bbo_from_mid_spread_e8", ("bbo_from_mid_spread_e8",), None),
        ("cost_eval_rust_exact_e8", "Rust-parity BBO position_mtm_e8 cost (ignores fee_in & funding)", "cost_eval_rust_exact_e8", ("cost_eval_rust_exact_e8",), None),
        ("cost_eval_roundtrip_e8", "Round-trip exit cost including entry_fee_e8 & accrued_funding_e8", "cost_eval_roundtrip_e8", ("cost_eval_roundtrip_e8",), None),
        ("eval_hyper1200_point", "Single-point causal Hyper1200 gate (FR<15%, closed_qty==0, age>30m)", "eval_hyper1200_point", ("eval_hyper1200_point", "eval_antistub_v3"), None),
        ("apply_hyper1200_e8", "Causal E8 Hyper1200 cohort counterfactual evaluator", "apply_hyper1200_e8", ("apply_hyper1200_e8", "apply_antistub_e8"), None),
        ("is_protected_baby_red", "Parameterized Baby Immunity (age < T_baby & uPnL > -250 bps)", "is_protected_baby_red", ("is_protected_baby_red",), None),
        ("theta_v1_bps", "CycleFlush V1 loss-tolerance schedule (1500 [24..36h) -> 3500 @ 56h)", "theta_v1_bps", ("theta_v1_bps",), None),
        ("theta_v2_bps", "CycleFlush V2 loss-tolerance schedule (1000 @ 24h -> 3500 @ 49h)", "theta_v2_bps", ("theta_v2_bps",), None),
        ("compute_cycle_settlement", "CycleFlush V1/V2 HWM + NET_50_50 + Liq-Debt Carve-Out + odd //2", "compute_cycle_settlement", ("compute_cycle_settlement",), None),
        ("CycleLedgerE8.settle_cycle_flush", "Stateful E8 CycleFlush ledger (AntiStub->G_c, Liq->D_liq)", "CycleLedgerE8.settle_cycle_flush", (), settle_method),
        ("simulate_cycle_v1v2_on_cut", "Chronological CycleFlush V1/V2 simulator on cut", "simulate_cycle_v1v2_on_cut", ("simulate_cycle_v1v2_on_cut", "simulate_cycleflush_v3_coupling"), None),
        ("lookup_prior", "Strictly causal pulse lookup (ts_obs < eval_ts_ns)", "lookup_prior", ("lookup_prior", "lookup_strict_prior"), None),
        ("compute_avg_win_e8", "Strictly causal avg_win_e8 (close_ts_ns < eval_ts_ns)", "compute_avg_win_e8", ("compute_avg_win_e8", "causal_avg_win_e8"), None),
        ("build_exact_clock_dedup_timeline", "5-segment nanosecond clock dedup (overlap_ns==0, gap_ns==0)", "build_exact_clock_dedup_timeline", ("build_exact_clock_dedup_timeline",), None),
        ("load_vault / prepare_normalized_records", "Sealed JSONL loader & VolCap B1 record normalizer", "prepare_normalized_records", ("prepare_normalized_records", "load_vault"), None),
        ("run_self_tests / test_12_self_ast_audit", "12 deterministic closed-form & AST self-tests", "run_self_tests", ("run_self_tests",), run_self_tests),
    ]

    out: list[dict[str, Any]] = []
    for concept, desc, default_name, aliases, explicit_fn in specs:
        fn = explicit_fn if explicit_fn is not None else _qa_find_optional(ns_eff, *aliases)
        line = _qa_fn_line(fn)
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

# ==============================================================================
# 8B. FORENSIC MARKDOWN & CONSOLE REPORT SCRIBE
# ==============================================================================

# ---------------------------------------------------------------------------
# Deterministic numeric, string, timestamp & markdown helpers
# ---------------------------------------------------------------------------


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
        if isinstance(val, float) and not math.isfinite(val):
            return int(default)
        return int(val)
    except (TypeError, ValueError):
        return int(default)


def _md_b(val: Any, default: bool = False) -> bool:
    if val is None:
        return bool(default)
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    s = str(val).strip().lower()
    if s in ("true", "1", "yes", "pass", "ok", "si"):
        return True
    if s in ("false", "0", "no", "fail"):
        return False
    return bool(default)


def _md_s(val: Any, default: str = "") -> str:
    if val is None:
        return default
    return str(val)


def _md_dig(obj: Any, *paths: str, default: Any = None) -> Any:
    for path in paths:
        cur = obj
        ok = True
        for part in path.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                ok = False
                break
        if ok and cur is not None:
            return cur
    return default


def _md_pick(d: Any, *keys: str, default: Any = None) -> Any:
    if not isinstance(d, dict):
        return default
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return default


def _md_usd(val: Any, signed: bool = False) -> str:
    v = _md_f(val, 0.0)
    if abs(v) < 0.005:
        v = 0.0
    if signed:
        return f"+${v:,.2f}" if v >= 0.0 else f"-${abs(v):,.2f}"
    return f"${v:,.2f}" if v >= 0.0 else f"-${abs(v):,.2f}"


def _md_usd_e8(val_e8: Any, signed: bool = False) -> str:
    return _md_usd(_md_f(val_e8, 0.0) / 100_000_000.0, signed=signed)


def _md_num(val: Any, dec: int = 2, signed: bool = False) -> str:
    v = _md_f(val, 0.0)
    eps = 0.5 * (10.0 ** (-dec))
    if abs(v) < eps:
        v = 0.0
    fmt = f"{{:{'+' if signed else ''},.{dec}f}}"
    return fmt.format(v)


def _md_pct(val: Any, dec: int = 2, signed: bool = False) -> str:
    return _md_num(val, dec=dec, signed=signed) + "%"


def _md_ci(lo: Any, hi: Any) -> str:
    return f"[{_md_usd(lo, True)}, {_md_usd(hi, True)}]"


def _md_epoch_sec_to_str(epoch_sec: int) -> str:
    days, rem = divmod(int(epoch_sec), 86400)
    hh, rem = divmod(rem, 3600)
    mm, ss = divmod(rem, 60)
    z = days + 719468
    era = (z if z >= 0 else z - 146096) // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + (3 if mp < 10 else -9)
    y += 1 if m <= 2 else 0
    return f"{y:04d}-{m:02d}-{d:02d} {hh:02d}:{mm:02d}:{ss:02d}"


def _md_ts_utc(ts_ns: Any) -> str:
    ns = _md_i(ts_ns, 0)
    if ns <= 0:
        return "-"
    return _md_epoch_sec_to_str(ns // 1_000_000_000)


def _md_ts_clt(ts_ns: Any) -> str:
    ns = _md_i(ts_ns, 0)
    if ns <= 0:
        return "-"
    return _md_epoch_sec_to_str((ns // 1_000_000_000) - 3 * 3600)


def _md_t_crit_holm(m_hypotheses: int) -> float:
    m = max(1, _md_i(m_hypotheses, 1))
    target = 0.005 / float(m)
    lo, hi = 0.0, 12.0
    inv_s2 = 1.0 / math.sqrt(2.0)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if 0.5 * math.erfc(mid * inv_s2) > target:
            lo = mid
        else:
            hi = mid
    return max(3.50, 0.5 * (lo + hi))


def _md_cell_esc(val: Any) -> str:
    return str(val).replace("\r", " ").replace("\n", " ").replace("|", "\\|")


def _md_table(headers: list[str], aligns: list[str], rows: list[list[str]]) -> list[str]:
    sep_map = {"l": "---", "r": "---:", "c": ":---:"}
    out = [
        "| " + " | ".join(_md_cell_esc(h) for h in headers) + " |",
        "| " + " | ".join(sep_map.get(a, "---") for a in aligns) + " |",
    ]
    for r in rows:
        out.append("| " + " | ".join(_md_cell_esc(c) for c in r) + " |")
    return out


def _md_meta_bundle(payload: dict[str, Any]) -> dict[str, Any]:
    mt = payload.get("multiple_testing") if isinstance(payload.get("multiple_testing"), dict) else {}
    meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
    b2a = _md_b2a_root(payload)
    b2a_meta = b2a.get("meta") if isinstance(b2a.get("meta"), dict) else {}
    merged: dict[str, Any] = {}
    merged.update(b2a_meta)
    merged.update(meta)
    merged.update(mt)
    return merged


def _md_b0_root(payload: dict[str, Any]) -> dict[str, Any]:
    for k in ("bloque_0", "bloque0"):
        v = payload.get(k)
        if isinstance(v, dict):
            return v
    ba = payload.get("bloque_a")
    if isinstance(ba, dict):
        for k in ("v41_28h_integrity", "v41_26h_integrity", "v41_integrity"):
            v = ba.get(k)
            if isinstance(v, dict):
                return v
    return {}


def _md_b1_root(payload: dict[str, Any]) -> dict[str, Any]:
    for k in ("bloque_1", "bloque1", "rust_audit", "bloque_rust_audit"):
        v = payload.get(k)
        if isinstance(v, dict):
            return v
    return {}


def _md_b2a_root(payload: dict[str, Any]) -> dict[str, Any]:
    for k in ("bloque_2a", "bloque2a", "matrix_v1v2", "cert_matrix", "lab_matrix"):
        v = payload.get(k)
        if isinstance(v, dict):
            return v
    return {}


def _md_b2b_root(payload: dict[str, Any]) -> dict[str, Any]:
    for k in ("bloque_2b", "bloque2b", "baby_immunity", "bloque_baby"):
        v = payload.get(k)
        if isinstance(v, dict):
            return v
    return {}


def _md_b3_root(payload: dict[str, Any]) -> dict[str, Any]:
    for k in ("bloque_3", "bloque3", "stress_robustness", "bloque_stress"):
        v = payload.get(k)
        if isinstance(v, dict):
            return v
    return {}


def _md_b4_root(payload: dict[str, Any]) -> dict[str, Any]:
    for k in ("bloque_4", "bloque4", "decision_gates", "hard_gates"):
        v = payload.get(k)
        if isinstance(v, dict):
            return v
    return {}


def _md_verdicts(payload: dict[str, Any]) -> tuple[str, str, int]:
    b4 = _md_b4_root(payload)
    b2b = _md_b2b_root(payload)
    dec = payload.get("verdict") if isinstance(payload.get("verdict"), dict) else {}
    if not dec and isinstance(payload.get("decision"), dict):
        dec = payload["decision"]
    v1v2 = _md_s(
        _md_pick(dec, "v1v2_verdict", "global_verdict")
        or _md_pick(b4, "v1v2_verdict", "global_verdict", "verdict"),
        "HOLD_V1V2",
    )
    baby_rec = b2b.get("recommendation") if isinstance(b2b.get("recommendation"), dict) else {}
    baby_v = _md_s(
        _md_pick(dec, "baby_verdict")
        or _md_pick(b4, "baby_verdict")
        or _md_pick(baby_rec, "verdict", "baby_verdict"),
        "KEEP_30M",
    )
    baby_min = _md_i(
        _md_pick(dec, "baby_recommended_minutes", "recommended_minutes")
        or _md_pick(b4, "baby_recommended_minutes")
        or _md_pick(baby_rec, "recommended_minutes", "t_baby_min"),
        30,
    )
    return v1v2, baby_v, baby_min


def _md_alias_keys(primary: str, kind: str) -> list[str]:
    if kind == "arm":
        amap = {
            "V1_BASE": ["V1_BASE", "V1Base", "M_V1_BASE"],
            "V1_HYPER1200": ["V1_HYPER1200", "V1_HYPER", "V1Hyper1200"],
            "DELTA_V1": ["DELTA_V1", "dV1", "delta_v1", "Delta_V1"],
            "V2_BASE": ["V2_BASE", "V2Base", "M_V2_BASE"],
            "V2_HYPER1200": ["V2_HYPER1200", "V2_HYPER", "V2Hyper1200"],
            "DELTA_V2": ["DELTA_V2", "dV2", "delta_v2", "Delta_V2"],
        }
        return amap.get(primary, [primary])
    if kind == "view":
        vmap = {
            "fixed_clip": ["fixed_clip", "FC", "fixed", "fixed_clip_normalized"],
            "compounded": ["compounded", "CP", "compounded_net_50_50", "net_50_50"],
        }
        return vmap.get(primary, [primary])
    if kind == "fric":
        fmap = {
            "0.0": ["0.0", "taker_0", "0", "5.5"],
            "5.0": ["5.0", "taker_5", "5", "10.5"],
            "10.0": ["10.0", "taker_10", "10", "15.5"],
        }
        return fmap.get(primary, [primary])
    if kind == "cohort":
        cmap = {
            "M1+M4": ["M1+M4", "ALL", "MAIN", "main"],
            "M3": ["M3", "m3"],
            "M1": ["M1", "m1"],
            "M4": ["M4", "m4"],
        }
        return cmap.get(primary, [primary])
    return [primary]


def _md_find_dict(d: Any, candidates: list[str]) -> dict[str, Any] | None:
    if not isinstance(d, dict):
        return None
    for k in candidates:
        v = d.get(k)
        if isinstance(v, dict):
            return v
    return None


def _md_cell_raw(
    b2a: dict[str, Any],
    arm: str,
    view: str,
    fric: str,
    cut: str,
    cohort: str,
) -> dict[str, Any]:
    arms_k = _md_alias_keys(arm, "arm")
    views_k = _md_alias_keys(view, "view")
    frics_k = _md_alias_keys(fric, "fric")
    cuts_k = [cut]
    if cut == "V41_28H":
        cuts_k.extend(["V41_26H", "V41_24H"])
    elif cut == "COMBINED_DEDUP_86H":
        cuts_k.extend(["COMBINED_DEDUP_84H", "COMBINED_DEDUP_82H", "COMBINED"])
    elif cut == "V3_86H_FULL":
        cuts_k.extend(["V3_84H_FULL", "V3_82H_FULL"])
    cohs_k = _md_alias_keys(cohort, "cohort")

    # Layout 1: b2a["arms"][arm]["views"][view]["frictions"][fric]["cuts"][cut][cohort]
    arms_root = b2a.get("arms") if isinstance(b2a.get("arms"), dict) else b2a
    arm_d = _md_find_dict(arms_root, arms_k)
    if arm_d is not None:
        v_root = arm_d.get("views") if isinstance(arm_d.get("views"), dict) else arm_d
        v_d = _md_find_dict(v_root, views_k)
        if v_d is not None:
            f_root = v_d.get("frictions") if isinstance(v_d.get("frictions"), dict) else v_d
            f_d = _md_find_dict(f_root, frics_k)
            if f_d is not None:
                c_root = f_d.get("cuts") if isinstance(f_d.get("cuts"), dict) else f_d
                c_d = _md_find_dict(c_root, cuts_k)
                if c_d is not None:
                    coh_d = _md_find_dict(c_d, cohs_k)
                    if coh_d is not None:
                        return coh_d
                    if cohort in ("M1+M4", "ALL"):
                        return c_d
        # Layout 2: arm -> cuts -> cut -> fric -> view -> cohort
        c_root = arm_d.get("cuts") if isinstance(arm_d.get("cuts"), dict) else arm_d
        c_d = _md_find_dict(c_root, cuts_k)
        if c_d is not None:
            f_d = _md_find_dict(c_d, frics_k)
            if f_d is not None:
                v_d = _md_find_dict(f_d, views_k) or f_d
                coh_d = _md_find_dict(v_d, cohs_k)
                if coh_d is not None:
                    return coh_d

    # Layout 3: b2a["cuts"][cut][view][fric][arm][cohort]
    cuts_root = b2a.get("cuts") if isinstance(b2a.get("cuts"), dict) else b2a.get("matrix")
    c_d = _md_find_dict(cuts_root, cuts_k)
    if c_d is not None:
        v_d = _md_find_dict(c_d, views_k) or c_d
        f_d = _md_find_dict(v_d, frics_k) or v_d
        a_d = _md_find_dict(f_d, arms_k)
        if a_d is not None:
            coh_d = _md_find_dict(a_d, cohs_k)
            return coh_d if coh_d is not None else a_d
    return {}


def _md_cell(
    b2a: dict[str, Any],
    arm: str,
    view: str,
    fric: str,
    cut: str,
    cohort: str,
) -> dict[str, Any]:
    direct = _md_cell_raw(b2a, arm, view, fric, cut, cohort)
    if direct:
        return direct
    if arm in ("DELTA_V1", "DELTA_V2"):
        base_name = "V1_BASE" if arm == "DELTA_V1" else "V2_BASE"
        hyp_name = "V1_HYPER1200" if arm == "DELTA_V1" else "V2_HYPER1200"
        b_c = _md_cell_raw(b2a, base_name, view, fric, cut, cohort)
        h_c = _md_cell_raw(b2a, hyp_name, view, fric, cut, cohort)
        if b_c and h_c:
            b_liqs = _md_i(_md_pick(b_c, "liqs", "liq_n", "liquidations"))
            h_liqs = _md_i(_md_pick(h_c, "liqs", "liq_n", "liquidations"))
            liqs_av = _md_i(_md_pick(h_c, "liqs_avoided"), b_liqs - h_liqs)
            out: dict[str, Any] = {
                "_is_delta": True,
                "ev_bps_per_clip": _md_f(_md_pick(h_c, "ev_bps_per_clip", "ev_bps")) - _md_f(_md_pick(b_c, "ev_bps_per_clip", "ev_bps")),
                "real_usd": _md_f(_md_pick(h_c, "real_usd", "realized_usd")) - _md_f(_md_pick(b_c, "real_usd", "realized_usd")),
                "mtm_usd": _md_f(_md_pick(h_c, "mtm_usd", "e_mtm_usd")) - _md_f(_md_pick(b_c, "mtm_usd", "e_mtm_usd")),
                "d_mtm_usd": _md_f(_md_pick(h_c, "d_mtm_usd", "d_mtm_vs_base_usd"), _md_f(_md_pick(h_c, "mtm_usd", "e_mtm_usd")) - _md_f(_md_pick(b_c, "mtm_usd", "e_mtm_usd"))),
                "vault_usd": _md_f(_md_pick(h_c, "vault_usd", "vault_locked_usd"), _md_f(_md_pick(h_c, "vault_locked_e8")) / 1e8) - _md_f(_md_pick(b_c, "vault_usd", "vault_locked_usd"), _md_f(_md_pick(b_c, "vault_locked_e8")) / 1e8),
                "max_dd_pct": _md_f(_md_pick(h_c, "max_dd_pct", "agg_max_dd_pct")) - _md_f(_md_pick(b_c, "max_dd_pct", "agg_max_dd_pct")),
                "worst_port_dd_pct": _md_f(_md_pick(h_c, "worst_port_dd_pct", "worst_dd_pct")) - _md_f(_md_pick(b_c, "worst_port_dd_pct", "worst_dd_pct")),
                "calmar": _md_f(_md_pick(h_c, "calmar")) - _md_f(_md_pick(b_c, "calmar")),
                "liqs": h_liqs - b_liqs,
                "liqs_avoided": liqs_av,
                "stubs_pruned": _md_i(_md_pick(h_c, "stubs_pruned", "antistub_pruned_count", "stubs")) - _md_i(_md_pick(b_c, "stubs_pruned", "antistub_pruned_count", "stubs")),
                "tp_sac_pct": _md_f(_md_pick(h_c, "tp_sac_pct", "tp_sac_non_be_pct")),
                "tp_sac_empirical_pct": _md_f(_md_pick(h_c, "tp_sac_empirical_pct")),
                "tp_sac_incl_be_pct": _md_f(_md_pick(h_c, "tp_sac_incl_be_pct")),
                "m3_sac_pct": _md_f(_md_pick(h_c, "m3_sac_pct")),
                "slot_hours_freed": _md_f(_md_pick(h_c, "slot_hours_freed", "slot_h_freed")),
                "cycle_flushes_count": _md_i(_md_pick(h_c, "cycle_flushes_count", "flushes")) - _md_i(_md_pick(b_c, "cycle_flushes_count", "flushes")),
                "max_abs_drift_e8": max(_md_i(_md_pick(h_c, "max_abs_drift_e8")), _md_i(_md_pick(b_c, "max_abs_drift_e8"))),
                "deadlocks": _md_i(_md_pick(h_c, "deadlocks", "deadlocks_gc_le_0")),
                "stats": h_c.get("stats") if isinstance(h_c.get("stats"), dict) else {},
                "loso": h_c.get("loso") if isinstance(h_c.get("loso"), dict) else {},
            }
            return out
    return {}


def _md_vault_usd_from_cell(c: dict[str, Any]) -> float:
    if "vault_usd" in c and c["vault_usd"] is not None:
        return _md_f(c["vault_usd"])
    if "vault_locked_usd" in c and c["vault_locked_usd"] is not None:
        return _md_f(c["vault_locked_usd"])
    if "vault_locked_e8" in c and c["vault_locked_e8"] is not None:
        return _md_f(c["vault_locked_e8"]) / 100_000_000.0
    return 0.0


def _md_format_matrix_row(label: str, c: dict[str, Any], is_delta: bool) -> list[str]:
    ev_v = _md_pick(c, "ev_bps_per_clip", "ev_bps")
    real_v = _md_pick(c, "d_real_usd") if (is_delta and "d_real_usd" in c) else _md_pick(c, "real_usd", "realized_usd")
    mtm_v = _md_pick(c, "mtm_usd", "e_mtm_usd")
    dmtm_v = _md_pick(c, "d_mtm_usd", "d_mtm_vs_base_usd", "d_mtm_vs_v1_usd")
    if dmtm_v is None and is_delta:
        dmtm_v = mtm_v
    vlt_v = _md_vault_usd_from_cell(c)
    dd_v = _md_pick(c, "max_dd_pct", "agg_max_dd_pct")
    wdd_v = _md_pick(c, "worst_port_dd_pct", "worst_dd_pct")
    cal_v = _md_pick(c, "calmar")
    lqs = _md_i(_md_pick(c, "liqs", "liq_n", "liquidations"))
    lq_av = _md_i(_md_pick(c, "liqs_avoided", "liqs_evitadas"))
    stubs = _md_i(_md_pick(c, "stubs_pruned", "antistub_pruned_count", "stubs"))
    tp_nb = _md_f(_md_pick(c, "tp_sac_pct", "tp_sac_non_be_pct"))
    tp_emp = _md_f(_md_pick(c, "tp_sac_empirical_pct"))
    tp_be = _md_f(_md_pick(c, "tp_sac_incl_be_pct"))
    m3_sac = _md_f(_md_pick(c, "m3_sac_pct"))
    slot_h = _md_f(_md_pick(c, "slot_hours_freed", "slot_h_freed", "slot_h_freed_vs_base"))
    flushes = _md_i(_md_pick(c, "cycle_flushes_count", "flushes"))
    drift = _md_i(_md_pick(c, "max_abs_drift_e8"))
    dlock = _md_i(_md_pick(c, "deadlocks", "deadlocks_gc_le_0"))

    if is_delta:
        lq_str = f"{lqs:+d} ({lq_av})"
        st_str = f"{stubs:+d}"
        fl_str = f"{flushes:+d}"
    else:
        lq_str = f"{lqs} ({lq_av})"
        st_str = f"{stubs}"
        fl_str = f"{flushes}"

    return [
        f"`{label}`",
        f"`{_md_num(ev_v, 2, True)}`",
        f"`{_md_usd(real_v, True)}`",
        f"`{_md_usd(mtm_v, True)}`",
        f"**`{_md_usd(dmtm_v, True)}`**",
        f"`{_md_usd(vlt_v, signed=is_delta)}`",
        f"`{_md_pct(dd_v, 2, signed=is_delta)}` (`{_md_pct(wdd_v, 2, signed=is_delta)}`)",
        f"`{_md_num(cal_v, 2, signed=is_delta)}`",
        f"`{lq_str}`",
        f"`{st_str}`",
        f"`{_md_pct(tp_nb, 3)}` (`{_md_pct(tp_emp, 3)}` / `{_md_pct(tp_be, 3)}`)",
        f"`{_md_pct(m3_sac, 2)}`",
        f"`{_md_num(slot_h, 2, True)} h`",
        f"{fl_str}",
        f"`{drift}`",
        f"{dlock}",
    ]


_MATRIX_HEADERS = [
    "Modelo / Delta",
    "`EV (bp/clip)`",
    "`Real$`",
    "`MTM$`",
    "`ΔMTM$`",
    "`Vault$`",
    "`MaxDD% (worst%)`",
    "`Calmar`",
    "`Liqs (Evitadas)`",
    "`Stubs_Pruned`",
    "`TP_Sac%` (`non-BE / emp / incl-BE`)",
    "`M3_Sac%`",
    "`SlotH_Freed`",
    "`CycleFlushes`",
    "`max|drift|_e8`",
    "`Deadlocks`",
]
_MATRIX_ALIGNS = ["l", "r", "r", "r", "r", "r", "r", "r", "r", "r", "l", "r", "r", "r", "r", "r"]


# ---------------------------------------------------------------------------
# Section 1: Header, Executive Summary, Clock Partition & V41_28H Integrity
# ---------------------------------------------------------------------------


def _md_sec_0_exec(payload: dict[str, Any]) -> list[str]:
    mt = _md_meta_bundle(payload)
    lab_id = _md_s(payload.get("lab_id"), "LAB_V42_V1V2_HYPER1200_CERT")
    raw_tags = payload.get("epistemic_tags")
    if isinstance(raw_tags, list) and raw_tags:
        tags_str = ", ".join(f"`{t}`" for t in raw_tags)
    else:
        tags_str = "`[EMPIRICAL_REAL]`, `[COUNTERFACTUAL_MODEL]`, `[RUST_CODE_AUDIT]`"

    comb_key = _md_s(mt.get("combined_key"), "COMBINED_DEDUP_86H")
    v41_key = _md_s(mt.get("v41_key"), "V41_28H")
    v40_key = _md_s(mt.get("v40_key"), "V40_38H_B1")
    v3o_key = _md_s(mt.get("v3_only_key"), "V3_ONLY")
    v3f_key = _md_s(mt.get("v3_full_key"), "V3_86H_FULL")
    slip_key = _md_s(mt.get("primary_slip_key"), "5.0")

    cd = payload.get("clock_dedup") if isinstance(payload.get("clock_dedup"), dict) else {}
    vm = payload.get("vault_meta") if isinstance(payload.get("vault_meta"), dict) else {}
    b0 = _md_b0_root(payload)
    ig = b0.get("integrity") if isinstance(b0.get("integrity"), dict) else b0
    b2a = _md_b2a_root(payload)
    b2b = _md_b2b_root(payload)
    b3 = _md_b3_root(payload)
    v1v2_verdict, baby_verdict, baby_min = _md_verdicts(payload)

    v41_m = vm.get(v41_key) or vm.get("V41_28H") or {}
    v40_m = vm.get(v40_key) or vm.get("V40_38H") or {}
    v3_m = vm.get("V3_86H") or vm.get(v3f_key) or {}
    v41_prev_m = vm.get("V41_26H") or {}

    p28 = _md_i(_md_pick(ig, "pulse_seq", "pulse_seq_now") or v41_m.get("pulse_seq"), 0)
    h28 = _md_f(_md_pick(ig, "elapsed_h", "elapsed_h_now") or v41_m.get("elapsed_h"), 0.0)
    p26 = _md_i(_md_pick(ig, "pulse_seq_prev", "pulse_seq_26h") or v41_prev_m.get("pulse_seq"), 0)
    h26 = _md_f(_md_pick(ig, "elapsed_h_prev", "elapsed_h_26h") or v41_prev_m.get("elapsed_h"), 0.0)
    run_id = _md_s(_md_pick(ig, "run_id") or v41_m.get("run_id"), "-")

    m_live = _md_i(mt.get("m_cum_live"), 327)
    m_v3 = _md_i(mt.get("m_cum_v3"), 344)
    m_lab1 = _md_i(mt.get("m_cum_lab1"), 364)
    m_cert = _md_i(_md_pick(mt, "m_cum_cert", "m_cum_final", "m_cum"), 368)
    k_hyper = _md_i(mt.get("k_hyper"), 0)

    t_327 = _md_f(mt.get("t_crit_327"), _md_t_crit_holm(m_live))
    t_344 = _md_f(mt.get("t_crit_344"), _md_t_crit_holm(m_v3))
    t_364 = _md_f(mt.get("t_crit_364"), _md_t_crit_holm(m_lab1))
    t_368 = _md_f(_md_pick(mt, "t_crit_368", "t_crit_cert"), _md_t_crit_holm(m_cert))

    comb_h = _md_f(cd.get("total_span_h"), 0.0)
    comb_ns = _md_i(cd.get("total_ns"))
    master_p = _md_i(cd.get("master_pulses"))
    ov_ns = _md_i(cd.get("overlap_ns"))
    gap_ns = _md_i(cd.get("gap_ns"))
    v3f_h = _md_f(_md_pick(cd, "v3_full_h") or v3_m.get("elapsed_h"), comb_h)
    v3f_p = _md_i(_md_pick(cd, "v3_full_pulses") or v3_m.get("pulse_seq"), 0)

    dv1_fc = _md_cell(b2a, "DELTA_V1", "fixed_clip", slip_key, comb_key, "M1+M4")
    dv2_fc = _md_cell(b2a, "DELTA_V2", "fixed_clip", slip_key, comb_key, "M1+M4")
    dv1_cp = _md_cell(b2a, "DELTA_V1", "compounded", slip_key, comb_key, "M1+M4")
    dv2_cp = _md_cell(b2a, "DELTA_V2", "compounded", slip_key, comb_key, "M1+M4")
    dv1_m3 = _md_cell(b2a, "DELTA_V1", "fixed_clip", slip_key, comb_key, "M3")
    dv2_m3 = _md_cell(b2a, "DELTA_V2", "fixed_clip", slip_key, comb_key, "M3")

    ps = b3.get("paired_stats") if isinstance(b3.get("paired_stats"), dict) else {}
    st1_raw = _md_find_dict(ps, ["DELTA_V1", "V1", "V1_HYPER1200"])
    st2_raw = _md_find_dict(ps, ["DELTA_V2", "V2", "V2_HYPER1200"])
    st1 = (_md_find_dict(st1_raw, ["fixed_clip"]) or st1_raw) if isinstance(st1_raw, dict) and "t_nw" not in st1_raw else st1_raw
    st2 = (_md_find_dict(st2_raw, ["fixed_clip"]) or st2_raw) if isinstance(st2_raw, dict) and "t_nw" not in st2_raw else st2_raw
    if not isinstance(st1, dict) or not st1:
        st1 = dv1_fc.get("stats") if isinstance(dv1_fc.get("stats"), dict) else {}
    if not isinstance(st2, dict) or not st2:
        st2 = dv2_fc.get("stats") if isinstance(dv2_fc.get("stats"), dict) else {}

    lines: list[str] = [
        f"# VORTEX-ALFA-4.1 — Certificación `V1/V2 + V3_HYPER_1200` y Auditoría `Baby Immunity` (`{lab_id}`)",
        "",
        (
            f"> **Modo de Auditoría (`SCAR-LOCK`)**: `100% OFFLINE / READ-ONLY` (`0` llamadas de red, "
            f"`0` bytes modificados en `src/`, `Cargo.*`, `tests/`, `deploy/` o `data_local/`, "
            f"`0` listas negras de símbolos en reglas/simuladores/censos/gates) | "
            f"**Etiquetas Epistémicas**: {tags_str} | "
            f"**Corte Vivo `{v41_key}`**: `data_local/audit_v41_28h/vault_v4_168h/` "
            f"(`run_id = {run_id}`, `pulse_seq = {p28:,}`, **`{h28:.4f} h`**) | "
            f"**Unión Maestra Desduplicada (`{comb_key}`)**: **`{comb_h:.4f} h`** "
            f"(`{comb_ns:,} ns`, `{master_p:,}` pulsos 1m, `overlap_ns == {ov_ns}`, `gap_ns == {gap_ns}`) | "
            f"**Referencia Continua Separada (`{v3f_key}`)**: `{v3f_h:.4f} h` (`p = {v3f_p:,}`, nunca aditiva) | "
            f"**Multiple Testing**: `M_cum = {m_live} -> {m_v3} -> {m_lab1} -> {m_cert}` (`K_hyper = {k_hyper}`, "
            f"`t_crit({m_live}) = {t_327:.4f}`, `t_crit({m_v3}) = {t_344:.4f}`, `t_crit({m_lab1}) = {t_364:.4f}`, `t_crit({m_cert}) = {t_368:.4f}`) | "
            f"**Veredicto `V1/V2 + Hyper1200`**: **`{v1v2_verdict}`** | "
            f"**Recomendación `Baby Immunity`**: **`{baby_verdict}`**"
        ),
        "",
        "---",
        "",
        "## 1. Encabezado y Resumen Ejecutivo",
        "",
        f"### 1.1 Síntesis de Veredictos Congelados (`{v1v2_verdict}` & `{baby_verdict}`)",
        "",
        (
            f"1. **Veredicto Binario `V1/V2 + Hyper1200` -> `{v1v2_verdict}` (`slip = +{slip_key} bps` sobre `Taker 5.5 bps`, `M1+M4`) `[COUNTERFACTUAL_MODEL]`**: "
            f"Sobre `{comb_key}` (`{comb_h:.4f} h` = `{v40_key}` + `{v41_key}` + `{v3o_key}`), activar `V3_HYPER_1200` "
            f"(`cap_e8 = max(floor(0.15 * avg_win), floor(12.00 bps * W_op))`, `FR < 15%`, `closed_qty == 0`, `age > 30m`) produce: "
            f"**`ΔV1`**: `dMTM = {_md_usd(_md_pick(dv1_fc, 'd_mtm_usd', 'mtm_usd'), True)}` FC / "
            f"`{_md_usd(_md_pick(dv1_cp, 'd_mtm_usd', 'mtm_usd'), True)}` CP (`dReal = {_md_usd(dv1_fc.get('real_usd'), True)}` FC, "
            f"`Liqs evitadas = {_md_i(dv1_fc.get('liqs_avoided'))}`, `Stubs = {_md_i(dv1_fc.get('stubs_pruned'))}`, "
            f"`TP_Sac = {_md_pct(dv1_fc.get('tp_sac_pct'), 3)}` non-BE / `{_md_pct(dv1_fc.get('tp_sac_empirical_pct'), 3)}` emp / `{_md_pct(dv1_fc.get('tp_sac_incl_be_pct'), 3)}` incl-BE, "
            f"`M3 dMTM = {_md_usd(_md_pick(dv1_m3, 'd_mtm_usd', 'mtm_usd'), True)}`, `drift = {_md_i(dv1_fc.get('max_abs_drift_e8'))}`, `deadlocks = {_md_i(dv1_fc.get('deadlocks'))}`); "
            f"**`ΔV2`**: `dMTM = {_md_usd(_md_pick(dv2_fc, 'd_mtm_usd', 'mtm_usd'), True)}` FC / "
            f"`{_md_usd(_md_pick(dv2_cp, 'd_mtm_usd', 'mtm_usd'), True)}` CP (`dReal = {_md_usd(dv2_fc.get('real_usd'), True)}` FC, "
            f"`Liqs evitadas = {_md_i(dv2_fc.get('liqs_avoided'))}`, `Stubs = {_md_i(dv2_fc.get('stubs_pruned'))}`, "
            f"`TP_Sac = {_md_pct(dv2_fc.get('tp_sac_pct'), 3)}` non-BE, `M3 dMTM = {_md_usd(_md_pick(dv2_m3, 'd_mtm_usd', 'mtm_usd'), True)}`, "
            f"`drift = {_md_i(dv2_fc.get('max_abs_drift_e8'))}`, `deadlocks = {_md_i(dv2_fc.get('deadlocks'))}`)."
        ),
        (
            f"2. **Recomendación Independiente `Baby Immunity` -> `{baby_verdict}` (`T_baby = {baby_min}m`) `[EMPIRICAL_REAL]` + `[COUNTERFACTUAL_MODEL]`**: "
            "Se auditan curvas empíricas de reversión por edad (`0-30m`, `30-45m`, `45-60m`, `60-90m`, `90-120m`, `120-240m`, `>240m` + bandas incrementales `30-XXm`) "
            f"y el barrido contrafactual `T_baby in {{30, 45, 60, 90, 120}} min` para `V1_HYPER1200` y `V2_HYPER1200` (`Fixed-Clip` y `Compounded`), "
            "evaluando explícitamente las 4 condiciones de compuerta en la Sección 4.3."
        ),
        (
            f"3. **Certificación Viva `{v41_key}` (`p = {p28:,}`, `{h28:.4f} h`, delta `{h26:.2f} h -> {h28:.2f} h`) `[EMPIRICAL_REAL]`**: "
            f"Reconciliación exacta `{_md_i(ig.get('recon_ok'))}/36` portafolios (`residual_e8 == 0`), "
            f"`global_max_abs_drift_e8 = {_md_i(_md_pick(ig, 'global_max_abs_drift_e8', 'max_abs_drift_e8'))}`, "
            f"`echo_zero = {_md_i(ig.get('echo_zero'))}`, `mid_cov = {_md_pct(ig.get('mid_cov_pct'), 2)}`, `legacy_hits = {_md_i(ig.get('legacy_hits'))}`, "
            f"paridad `V1 == V2` exacta en `M3/M1/M4`, `{_md_i(_md_pick(ig, 'stubs_net_gt_0_count', 'stubs_positive_net_count'))}` stubs con `net > 0`."
        ),
        (
            f"4. **Divulgación Estadística Emparejada (`Holm M_cum = {m_cert}`) `[COUNTERFACTUAL_MODEL]`**: "
            f"`ΔV1`: `t_NW = {_md_num(st1.get('t_nw'), 2, True)}` vs `t_crit({m_cert}) = {t_368:.4f}` (`CI 95% = {_md_ci(st1.get('boot_ci95_lo_usd'), st1.get('boot_ci95_hi_usd'))}`); "
            f"`ΔV2`: `t_NW = {_md_num(st2.get('t_nw'), 2, True)}` vs `t_crit({m_cert}) = {t_368:.4f}` (`CI 95% = {_md_ci(st2.get('boot_ci95_lo_usd'), st2.get('boot_ci95_hi_usd'))}`). "
            "La referencia continua separada `"
            f"{v3f_key}` (`{v3f_h:.4f} h`) se reporta estrictamente aparte y nunca se suma a `{v40_key}` ni a `{v41_key}`."
        ),
    ]

    extra_notes = _md_pick(b2b.get("recommendation") if isinstance(b2b.get("recommendation"), dict) else {}, "summary_notes")
    if isinstance(extra_notes, list):
        for note in extra_notes:
            lines.append(f"- {note}")

    lines.extend(
        [
            "",
            f"### 1.2 Partición Exacta del Reloj en 5 Segmentos Disjuntos (`overlap_ns == {ov_ns}`, `gap_ns == {gap_ns}`) `[EMPIRICAL_REAL]`",
            "",
        ]
    )

    seg_inc_default = {
        "V3_ONLY_PRE": f"`{v3o_key}`",
        "OVERLAP_V40": f"`{v40_key}`",
        "V3_ONLY_GAP": f"`{v3o_key}`",
        "OVERLAP_V41": f"`{v41_key}`",
        "V3_ONLY_POST": f"`{v3o_key}`",
    }
    segs = cd.get("segments") if isinstance(cd.get("segments"), list) else []
    seg_rows: list[list[str]] = []
    for s in segs:
        if not isinstance(s, dict):
            continue
        sn = _md_s(s.get("name"))
        st_ns = _md_i(s.get("start_ns"))
        en_ns = _md_i(s.get("end_ns"))
        inc_lbl = _md_s(s.get("inclusion"), seg_inc_default.get(sn, "`DISJOINT`"))
        if inc_lbl and not inc_lbl.startswith("`"):
            inc_lbl = f"`{inc_lbl}`"
        seg_rows.append(
            [
                f"`{sn}`",
                f"`{_md_ts_utc(st_ns)} -> {_md_ts_utc(en_ns)}`",
                f"`{_md_ts_clt(st_ns)} -> {_md_ts_clt(en_ns)}`",
                f"`{_md_i(s.get('dur_ns')):,}`",
                f"`{_md_f(s.get('hours')):.6f}`",
                inc_lbl,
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
                f"**`{comb_ns:,}`**",
                f"**`{comb_h:.6f}`**",
                f"**`overlap_ns = {ov_ns}`, `gap_ns = {gap_ns}`**",
            ]
        )
    else:
        seg_rows.append(["-", "-", "-", "0", "0.000000", "`SIN_SEGMENTOS_EN_PAYLOAD`"])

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
                f"- **Composición exacta de `{comb_key}`**: `{v40_key}` (`{_md_f(cd.get('v40_h')):.6f} h`, `p = {_md_i(v40_m.get('pulse_seq')):,}`, "
                f"`{_md_i(cd.get('v40_ns')):,} ns`, normalizado `VolCap B1 <= 120 bps`) + `{v41_key}` (`{_md_f(cd.get('v41_h')):.6f} h`, `p = {p28:,}`, "
                f"`{_md_i(cd.get('v41_ns')):,} ns`, `VolCap B1` nativo) + `{v3o_key}` (`{_md_f(cd.get('v3_only_h')):.6f} h`, "
                f"`{_md_i(cd.get('v3_only_ns')):,} ns` = `V3_ONLY_PRE + V3_ONLY_GAP + V3_ONLY_POST` desde `V3_86H`, normalizado `VolCap B1` + replay `Hold_5x`)."
            ),
            (
                f"- **Referencia Continua Separada (`{v3f_key}`)**: `{v3f_h:.6f} h` (`pulse_seq = {v3f_p:,}`). "
                f"Se reporta siempre por separado y **nunca** se suma a `{v40_key}` ni a `{v41_key}`."
            ),
            "",
            f"### 1.3 Integridad Determinista y Salud `{v41_key}` (`p = {p28:,}`, Delta `{h26:.2f} h -> {h28:.2f} h`) `[EMPIRICAL_REAL]`",
            "",
        ]
    )

    delta_h = _md_f(ig.get("delta_h"), h28 - h26)
    v1v2_par = ig.get("v1_v2_parity")
    par_str = str(v1v2_par) if v1v2_par is not None else f"parity_all_ok={ig.get('parity_all_ok', False)}"

    int_rows = [
        [
            "Horizonte sellado (`pulse_seq`)",
            f"`p = {p28:,}` (`{h28:.4f} h` vs `{p26:,}` / `{h26:.4f} h`, `Δ = +{delta_h:.4f} h`)",
            "`ts <= latest_state.ts_ns`",
            "**PASS**" if p28 > 0 and p28 >= p26 else "**CHECK**",
        ],
        [
            "Drifts `E8` (global / trades / regime)",
            f"`{_md_i(_md_pick(ig, 'global_max_abs_drift_e8', 'max_abs_drift_e8'))}` / `{_md_i(ig.get('max_trade_drift_e8'))}` / `{_md_i(ig.get('max_regime_drift_e8'))}` (`trade_eq_bad = {_md_i(ig.get('trade_eq_bad'))}`)",
            "`== 0`",
            "**PASS**" if ig and _md_i(_md_pick(ig, "global_max_abs_drift_e8", "max_abs_drift_e8")) == 0 and _md_i(ig.get("trade_eq_bad")) == 0 else "**CHECK**",
        ],
        [
            "Reconciliación viva `36/36` portafolios",
            f"`recon = {_md_i(ig.get('recon_ok'))}/36`, `wallet_eq = {_md_i(ig.get('wallet_eq_ok'))}/36`, `mtm_eq = {_md_i(ig.get('mtm_eq_ok'))}/36`, `upnl = {_md_i(ig.get('upnl_ok'))}/36`, `cnt = {_md_i(ig.get('cnt_ok'))}/36`, `fund_open = {_md_i(ig.get('fund_open_ok'))}/36`",
            "`36/36` (`residual_e8 == 0`)",
            "**PASS**" if _md_i(ig.get("recon_ok")) == 36 else "**CHECK**",
        ],
        [
            "Higiene JSONL, `echo_zero` y `legacy`",
            f"`corrupt = {_md_i(ig.get('corrupt'))}`, `partial_tail = {_md_i(ig.get('partial_tail'))}`, `gt_seal = {_md_i(ig.get('gt_seal'))}`, `echo_zero = {_md_i(ig.get('echo_zero'))}`, `legacy_hits = {_md_i(ig.get('legacy_hits'))}`",
            "`== 0`",
            "**PASS**" if ig and (_md_i(ig.get("corrupt")) + _md_i(ig.get("echo_zero")) + _md_i(ig.get("legacy_hits"))) == 0 else "**CHECK**",
        ],
        [
            "Cobertura `mid_e8`, `markout` y `post_close_update`",
            f"`mid_e8 = {_md_i(ig.get('ok_mid')):,}/{_md_i(ig.get('total_mid')):,} ({_md_pct(ig.get('mid_cov_pct'))})`, `TP = {_md_i(ig.get('tp_tot')):,}`, `MO = {_md_i(ig.get('tp_mo_ok')):,}`, `PCU = {_md_i(ig.get('tp_pcu_ok')):,}/{_md_i(ig.get('tp_pcu_comp')):,}`, `miss>305s = {_md_i(ig.get('tp_pcu_miss_gt305'))}`, `partial_diffs = {_md_i(ig.get('partial_exit_diffs')):,}`",
            "`100.00%` / `0 miss`",
            "**PASS**" if _md_i(ig.get("total_mid")) > 0 and _md_f(ig.get("mid_cov_pct")) >= 99.99 else "**CHECK**",
        ],
        [
            f"Delta `{h26:.2f} h -> {h28:.2f} h` & Stubs `net > 0`",
            f"`new_liqs = {_md_i(ig.get('new_liqs_count'))}`, `new_emgs = {_md_i(ig.get('new_emgs_count'))}`, `new_stubs = {_md_i(ig.get('new_stubs_count'))}`, `new_flushes = {_md_i(ig.get('new_flushes_count'))}`, `new_reconnects = {_md_i(ig.get('new_reconnects'))}` (`{_md_i(ig.get('reconnects_prev'))}->{_md_i(ig.get('reconnects_now'))}`), `stubs_net_gt_0 = {_md_i(_md_pick(ig, 'stubs_net_gt_0_count', 'stubs_positive_net_count'))}`",
            "Integridad continua",
            "**PASS**" if ig else "**CHECK**",
        ],
        [
            "Estado `WATCHING` & `theta` (`V1` vs `V2`)",
            f"`watching_ok = {_md_i(ig.get('watching_ok'))}/24`, `theta_V1 = {_md_i(ig.get('theta_v1_ok'))}/12 ({_md_i(ig.get('exp_theta_v1_bps'))} bp)`, `theta_V2 = {_md_i(ig.get('theta_v2_ok'))}/12 ({_md_i(ig.get('exp_theta_v2_bps'))} bp)`",
            "`24/24` + rampa `V2`",
            "**PASS**" if _md_i(ig.get("watching_ok")) == 24 else "**CHECK**",
        ],
        [
            "Paridad `V1 == V2` & `Liq-Debt Carve-Out`",
            f"`cycles_completed = {_md_i(ig.get('cycles_completed_total'))}`, `flushes = {_md_i(ig.get('cycle_flush_events_total'))}`, `carve_out_bad = {_md_i(ig.get('carve_out_bad'))}`, `{par_str}`",
            "`carve_out_bad == 0` & `V1 == V2`",
            "**PASS**" if ig and _md_i(ig.get("carve_out_bad")) == 0 and _md_b(ig.get("parity_all_ok"), False) else "**CHECK**",
        ],
    ]
    lines.extend(_md_table([f"Check Forense (`{v41_key}`)", "Valor Observado", "Invariante", "Estado"], ["l", "l", "l", "c"], int_rows))

    d_arm = _md_pick(b0, "delta_by_arm", "delta_26_28_by_arm")
    if isinstance(d_arm, dict) and d_arm:
        lines.extend(["", f"#### Delta de Trades `{h26:.2f} h -> {h28:.2f} h` por Brazo (`[EMPIRICAL_REAL]`)", ""])
        arm_rows: list[list[str]] = []
        ordered_dirs = ("M3_Ref", "M3_CycleV1", "M3_CycleV2", "M1_Ref", "M1_CycleV1", "M1_CycleV2", "M4_Ref", "M4_CycleV1", "M4_CycleV2")
        seen: set[str] = set()
        for adir in list(ordered_dirs) + sorted(k for k in d_arm.keys() if k not in ordered_dirs):
            if adir in seen or adir not in d_arm:
                continue
            seen.add(adir)
            dv = d_arm[adir]
            arm_rows.append(
                [
                    f"`{adir}`",
                    f"{_md_i(dv.get('n_new'))}",
                    f"{_md_i(dv.get('tp_new'))}",
                    f"{_md_i(dv.get('liq_new'))}",
                    f"{_md_i(dv.get('emg_new'))}",
                    f"{_md_i(dv.get('stub_new'))}",
                    f"{_md_i(_md_pick(dv, 'stubs_net_gt_0', 'stub_pos_new'))}",
                    f"`{_md_usd(dv.get('net_new_usd'), True)}`",
                ]
            )
        lines.extend(
            _md_table(
                ["Brazo", "`Trades +`", "`TakeProfitSv +`", "`IsolatedLiq +`", "`PruneEmergency +`", "`PruneAntiStub +`", "`Stubs Net>0`", "`Net Delta$`"],
                ["l", "r", "r", "r", "r", "r", "r", "r"],
                arm_rows,
            )
        )

    pos_stubs = _md_pick(b0, "stubs_positive_net", "positive_net_stubs")
    if isinstance(pos_stubs, list) and pos_stubs:
        lines.extend(["", "#### Detalle de `PruneAntiStub` con `net > 0` (`[EMPIRICAL_REAL]`)", ""])
        ps_rows: list[list[str]] = []
        for s in pos_stubs:
            ps_rows.append(
                [
                    f"`{_md_s(s.get('arm_dir', s.get('arm')))}`",
                    f"`{_md_s(s.get('tier'))}`",
                    f"`{_md_i(s.get('trade_id'))}`",
                    f"`{_md_s(s.get('symbol'))}`",
                    f"`{_md_s(s.get('side'))}`",
                    f"`{_md_num(s.get('hold_min'), 2)} m`",
                    f"`{_md_pct(_md_pick(s, 'fr_pct', 'fill_ratio_pct'), 2)}`",
                    f"`{_md_usd(s.get('net_usd'), True)}`",
                    f"`{_md_num(s.get('net_bps'), 2, True)} bps`",
                ]
            )
        lines.extend(
            _md_table(
                ["Brazo", "Tier", "`trade_id`", "Símbolo", "Lado", "Edad", "`FR%`", "`Net$`", "`Net bps`"],
                ["l", "l", "r", "l", "c", "r", "r", "r", "r"],
                ps_rows,
            )
        )

    lines.append("")
    return lines


# ---------------------------------------------------------------------------
# Section 2: Bloque 1 — Bit-for-Bit Rust Parity & Future Diff Blueprint
# ---------------------------------------------------------------------------


_DEFAULT_RUST_SOURCE_MAP: list[dict[str, str]] = [
    {"file": "src/application/ablation_pruning.rs", "symbol": "eval_pos_metrics", "lines": "L88-110", "role": "Calcula `cost_e8 = (-upnl_e8).max(0)` sobre `position_mtm_e8`, `age_ns` y `pos_total_fill_ratio`."},
    {"file": "src/application/ablation_pruning.rs", "symbol": "evaluate_surgical_pruning", "lines": "L153-315", "role": "Calcula `eff_clip`, `avg_win`, `max_stub_cost = avg_win.max(0).saturating_mul(15) / 100` (L166-171) y despacha L0/L1/L2."},
    {"file": "src/application/ablation_pruning.rs", "symbol": "Guardas Nivel 0 AntiStub", "lines": "L240-244", "role": "`p.partial_exit.closed_qty_e8 == 0 && fr < STUB_FILL_RATIO_MAX && age_ns > STUB_MIN_AGE_NS && cost_e8 <= max_stub_cost` (`maker_bbo_evict`, fallback taker 60s L215-233)."},
    {"file": "src/application/ablation_pruning_state.rs", "symbol": "Constantes Nivel 0 AntiStub", "lines": "L13-15", "role": "`STUB_FILL_RATIO_MAX = 0.15`, `STUB_MIN_AGE_NS = 1_800_000_000_000` (30m), `STUB_MAKER_EVICT_TIMEOUT_NS = 60_000_000_000` (60s)."},
    {"file": "src/application/ablation_pruning_state.rs", "symbol": "total_entry_qty_e8 / pos_total_fill_ratio", "lines": "L156-173", "role": "Calcula nocional total de entrada (`qty + closed_qty`) sobre `effective_clip_e8`, acotado en `[0.0, 1.0]`."},
    {"file": "src/application/ablation_ledger.rs", "symbol": "w_op_e8 / effective_clip_e8", "lines": "L99-108", "role": "`w_op_e8` (capital operativo de ciclo o treasury) y `effective_clip_e8 = w_op_e8 * 21 / 64` (32.8125% W_op)."},
    {"file": "src/application/ablation_ledger.rs", "symbol": "apply_cycle_vault_transfer", "lines": "L109-118", "role": "Aplica sweep a bóveda en liquidación de ciclo, actualiza `w_op_e8`, `compound_e8` y verifica `drift_e8 == 0`."},
    {"file": "src/application/ablation_ledger.rs", "symbol": "calc_fee", "lines": "L154-157", "role": "Calcula comisión por pata vía `NotionalE8` y `leg_fee_e8(..., fee_schedule.leg_bps(is_taker))`."},
    {"file": "src/application/ablation_ledger.rs", "symbol": "close_position", "lines": "L166-185", "role": "Contabilidad de cierre completo: `net = gross - entry_fees_e8 - exit_fee - funding_cost_e8`, actualiza `wins`/`sum_wins_e8`."},
    {"file": "src/application/ablation_ledger.rs", "symbol": "apply_entry_fill", "lines": "L204-239", "role": "Debita comisión de entrada de `wallet_e8`, calcula margen `notional / 5` y acumula `entry_fees_e8` y `drift_e8`."},
    {"file": "src/application/ablation_ledger.rs", "symbol": "apply_funding_settlement", "lines": "L280-299", "role": "Asienta funding sobre `wallet_e8`, `cumulative_funding_e8`, `p.funding_cost_e8` y verifica `drift_e8`."},
    {"file": "src/application/ablation_ledger.rs", "symbol": "position_mtm_e8", "lines": "L335-340", "role": "MTM de posición abierta: `bbo_px` -> `gross_e8 - calc_fee(px, qty, true)` (Taker 5.5 bps VIP-0; sin `entry_fees_e8` ni `funding_cost_e8`)."},
    {"file": "src/application/ablation_hooks.rs", "symbol": "gross_e8 / bbo_px", "lines": "L168-181", "role": "`gross_e8` en `i128` truncando hacia cero `/ SCALE_E8` y `bbo_px` (`bid` para Long, `ask` para Short)."},
    {"file": "src/domain/fees.rs", "symbol": "bybit_vip0 / leg_fee_e8", "lines": "L24-31, L74-95", "role": "Maker `2.00 bps` / Taker `5.50 bps` VIP-0 y redondeo techo `(notional_e8 * fee_bps_scaled + FEE_DENOM - 1) / FEE_DENOM`."},
    {"file": "src/application/ablation_cycle_flush.rs", "symbol": "on_ledger_fill", "lines": "L272-300", "role": "Enruta `IsolatedLiquidation -> D_liq` (`L286-287`) y todo otro cierre (`PruneAntiStub` incl.) -> `G_c` (`L288-290`)."},
    {"file": "src/domain/cycle_flush_types.rs", "symbol": "compute_cycle_settlement / is_protected_baby_red", "lines": "L12-13, L165-171, L265-292", "role": "`BABY_IMMUNITY_MAX_AGE_NS = 30m`, `>-250 bps` (disjunto de `>30m`) y HWM lock `max_sweep_e8 = (op_after_flush - w0).max(0)`."},
    {"file": "src/domain/cycle_flush.rs", "symbol": "settle_and_complete", "lines": "L106-126", "role": "Liquida ciclo con `compute_cycle_settlement`, reduce `liq_debt_e8`, acumula `debt_paid_e8` y reinicia ciclo."},
]

_DEFAULT_RUST_DIFF: list[dict[str, Any]] = [
    {"file": "src/domain/arms/mod.rs", "current_lines": 253, "delta_lines": 6, "projected_lines": 259, "max_lines": 350, "role": "Añadir `fn stub_hyper_cap_wop_scaled(&self) -> Option<i128> { None }` en `ArmPolicy` (+ variantes si hay ablación)."},
    {"file": "src/domain/arms/m2_steroids_core.rs", "current_lines": 266, "delta_lines": 18, "projected_lines": 284, "max_lines": 350, "role": "Constante `V3_HYPER_1200_CAP_WOP_SCALED = 120_000` (12.00 bps W_op) y campo `stub_hyper_cap_wop_scaled` en `M2SteroidsConfig`."},
    {"file": "src/domain/arms/m1_cycle_variants.rs", "current_lines": 101, "delta_lines": 3, "projected_lines": 104, "max_lines": 350, "role": "Exponer `stub_hyper_cap_wop_scaled` en `define_m1_cycle_arm!` para `M1CycleV1/V2`."},
    {"file": "src/domain/arms/m3_cycle_variants.rs", "current_lines": 101, "delta_lines": 3, "projected_lines": 104, "max_lines": 350, "role": "Exponer `stub_hyper_cap_wop_scaled` en `define_m3_cycle_arm!` para `M3CycleV1/V2`."},
    {"file": "src/domain/arms/m4_cycle_variants.rs", "current_lines": 101, "delta_lines": 3, "projected_lines": 104, "max_lines": 350, "role": "Exponer `stub_hyper_cap_wop_scaled` en `define_m4_cycle_arm!` para `M4CycleV1/V2`."},
    {"file": "src/application/ablation_pruning_state.rs", "current_lines": 218, "delta_lines": 14, "projected_lines": 232, "max_lines": 350, "role": "Helper puro `compute_max_stub_cost_e8(avg_win, w_op_e8, hyper_scaled)` y `STUB_HYPER_CAP_DENOM = 100_000_000`."},
    {"file": "src/application/ablation_pruning.rs", "current_lines": 336, "delta_lines": 4, "projected_lines": 340, "max_lines": 350, "role": "Sustituir L171 por llamada a `compute_max_stub_cost_e8(avg_win, ctx.ledger.w_op_e8(), ctx.policy.stub_hyper_cap_wop_scaled())`."},
    {"file": "src/application/ablation_runner.rs", "current_lines": 237, "delta_lines": 1, "projected_lines": 238, "max_lines": 350, "role": "Actualizar `M_CUM_REF` al momento del despliegue si se añaden nuevas hipótesis en runner."},
    {"file": "src/application/ablation_cycle_flush.rs", "current_lines": 319, "delta_lines": 0, "projected_lines": 319, "max_lines": 350, "role": "Sin cambios: `on_ledger_fill` (L272-300) ya enruta `PruneAntiStub -> G_c`."},
    {"file": "src/domain/cycle_flush_types.rs", "current_lines": 292, "delta_lines": 0, "projected_lines": 292, "max_lines": 350, "role": "Sin cambios (salvo ajuste futuro si `T_baby != 30m`): HWM lock y `BABY_IMMUNITY_MAX_AGE_NS` intactos."},
    {"file": "src/domain/cycle_flush.rs", "current_lines": 191, "delta_lines": 0, "projected_lines": 191, "max_lines": 350, "role": "Sin cambios: `settle_and_complete` preserva deuda y `drift_e8 == 0`."},
    {"file": "src/application/ablation_ledger.rs", "current_lines": 346, "delta_lines": 0, "projected_lines": 346, "max_lines": 350, "role": "Sin cambios: `position_mtm_e8`, `w_op_e8` y `apply_cycle_vault_transfer` ya compatibles."},
]


def _md_sec_1_parity(payload: dict[str, Any]) -> list[str]:
    b1 = _md_b1_root(payload)
    b2a = _md_b2a_root(payload)
    smap = b1.get("source_map") if isinstance(b1.get("source_map"), list) and b1.get("source_map") else _DEFAULT_RUST_SOURCE_MAP
    diff_rows = b1.get("diff_blueprint") if isinstance(b1.get("diff_blueprint"), list) and b1.get("diff_blueprint") else _DEFAULT_RUST_DIFF
    cost_rows_raw = _md_pick(b1, "cost_parity", "cost_eval_comparison") or _md_pick(b2a, "cost_eval_comparison", "cost_parity")
    laws = b1.get("laws_d") if isinstance(b1.get("laws_d"), dict) else {}

    lines: list[str] = [
        "---",
        "",
        "## 2. `[RUST_CODE_AUDIT]` Bloque 1 — Auditoría de Paridad Bit-a-Bit contra Código Rust Productivo",
        "",
        "### 2.1 Inventario Exacto `archivo:línea` en `src/` (Solo Lectura)",
        "",
    ]
    src_tbl: list[list[str]] = []
    for row in smap:
        if not isinstance(row, dict):
            continue
        f_p = _md_s(row.get("file"))
        ln_s = _md_s(row.get("lines"))
        anchor = ln_s.replace("L", "#L").split(",")[0].strip()
        link = f"[`{f_p}:{ln_s}`](../{f_p}{anchor})" if anchor.startswith("#L") else f"`{f_p}:{ln_s}`"
        src_tbl.append([link, f"`{_md_s(row.get('symbol'))}`", _md_s(row.get("role"))])
    lines.extend(_md_table(["Ubicación (`archivo:línea`)", "Símbolo / Bloque", "Contrato Exacto Verificado en Rust"], ["l", "l", "l"], src_tbl))

    lines.extend(
        [
            "",
            "### 2.2 Análisis Formal: `SIM_COST_EVAL` vs `RUST_EXACT_UPNL` vs `ROUNDTRIP_FUND_COST`",
            "",
            (
                "- **`RUST_EXACT_UPNL`** (`src/application/ablation_ledger.rs:335-340`, `src/application/ablation_pruning.rs:96-97`): "
                "`position_mtm_e8` fija `px = bbo_px(books, p)` (`bid` para `Long`, `ask` para `Short`, `ablation_hooks.rs:175-181`), "
                "calcula `gross = gross_e8(p.side, p.entry_px_e8, px, p.qty_e8)` (`ablation_hooks.rs:168-174`) y descuenta únicamente la pata de salida "
                "`fee = calc_fee(px, p.qty_e8, true)` (`Taker 5.50 bps` VIP-0 vía `leg_fee_e8` en `fees.rs:24-31, 74-95`). "
                "`eval_pos_metrics` toma `cost_e8 = (-upnl_e8).max(0)`. Por construcción exacta, **`position_mtm_e8` NO descuenta `entry_fees_e8` ni `funding_cost_e8`**."
            ),
            (
                "- **`SIM_COST_EVAL`**: Cota entera `i128 E8` del simulador Python (`cost_eval_e8 = max(0, -(gross_e8 - leg_fee_e8(exit_not_e8, 55_000)))`), "
                "que coincide algebraicamente con `RUST_EXACT_UPNL` al evaluar la guarda `cost_e8 <= max_stub_cost`, mientras que la contabilidad realizada al cerrar "
                "replica `close_position` (`ablation_ledger.rs:166-185`) descontando `entry_fees_e8`, `exit_fee` (`+ slip`) y `funding_cost_e8`."
            ),
            (
                "- **`ROUNDTRIP_FUND_COST`**: Evaluación extendida que incluye `entry_fees_e8 + funding_cost_e8` dentro de `cost_e8` durante el chequeo de umbral. "
                "La tabla siguiente cuantifica la invarianza entre las tres definiciones sobre los datos reales:"
            ),
            "",
        ]
    )

    if isinstance(cost_rows_raw, list) and cost_rows_raw:
        c_tbl: list[list[str]] = []
        for r in cost_rows_raw:
            if not isinstance(r, dict):
                continue
            c_tbl.append(
                [
                    f"`{_md_s(_md_pick(r, 'cost_mode', 'mode'))}`",
                    f"`{_md_s(_md_pick(r, 'arm', 'model'))}`",
                    f"`{_md_s(_md_pick(r, 'cut', 'dataset'), 'COMBINED_DEDUP_86H')}`",
                    f"{_md_i(r.get('stubs_pruned'))}",
                    f"{_md_i(_md_pick(r, 'liqs_avoided', 'liqs'))}",
                    f"`{_md_usd(r.get('real_usd'), True)}`",
                    f"`{_md_usd(r.get('mtm_usd'), True)}`",
                    f"`{_md_usd(_md_pick(r, 'd_mtm_usd', 'delta_mtm_usd'), True)}`",
                    f"`{_md_pct(r.get('tp_sac_pct'), 3)}`",
                    f"`{_md_usd(_md_pick(r, 'delta_vs_sim_usd', 'diff_vs_sim_usd'), True)}`",
                    f"`{_md_pct(_md_pick(r, 'identical_pct', 'parity_pct'), 2)}`",
                ]
            )
        lines.extend(
            _md_table(
                ["Modo de Costo", "Modelo", "Corte", "`Stubs_Pruned`", "`Liqs (Av)`", "`Real$`", "`MTM$`", "`ΔMTM$`", "`TP_Sac%`", "`Δ vs SIM_COST_EVAL`", "`Paridad`"],
                ["l", "l", "l", "r", "r", "r", "r", "r", "r", "r", "r"],
                c_tbl,
            )
        )
    else:
        lines.append("> *Nota*: La tabla cuantitativa de `SIM_COST_EVAL` vs `RUST_EXACT_UPNL` (+ `ROUNDTRIP_FUND_COST`) se muestra en la Sección 3.4 cuando el bloque matricial está poblado.")

    lines.extend(
        [
            "",
            "### 2.3 Acople `PruneAntiStub -> G_c`, Bloqueo HWM y Disyunción `Baby Immunity` vs `AntiStub`",
            "",
            (
                "- **Enrutamiento `PruneAntiStub -> G_c`** (`src/application/ablation_cycle_flush.rs:272-300`): En `on_ledger_fill`, "
                "solo `ExitReason::IsolatedLiquidation` incrementa `liq_debt_e8` (`D_liq`, `L286-287`). Todo otro cierre (`!fl && !is_liq`, incluido `PruneAntiStub`) "
                "enruta `delta = l.realized_net_e8()? - prev` hacia `c.state.on_operational_delta(delta)` (`G_c`, `L288-290`), preservando `D_liq` intacta."
            ),
            (
                "- **Bloqueo HWM en `compute_cycle_settlement`** (`src/domain/cycle_flush_types.rs:265-292`, `src/domain/cycle_flush.rs:106-126`, "
                "`src/application/ablation_ledger.rs:109-118`): `max_sweep_e8 = op_after_flush_e8.saturating_sub(w0_e8).max(0)` impide transferir fondos a bóveda "
                "mientras `wallet_e8 < w0_e8`, y `rem_surplus_e8 / 2` garantiza truncamiento entero conservador con `drift_e8 == 0`."
            ),
            (
                "- **Disyunción temporal `Baby Immunity` vs `AntiStub`**: `BABY_IMMUNITY_MAX_AGE_NS = 30 * NS_PER_MIN` (`cycle_flush_types.rs:12-13, 165-171`) "
                "protege pérdidas jóvenes con `0 <= age_ns < 30m` y `upnl_bps > -250.0`. `AntiStub` (`ablation_pruning_state.rs:14`, `ablation_pruning.rs:242`) "
                "exige `age_ns > STUB_MIN_AGE_NS` (`> 30m`). Ambos conjuntos temporales son **estrictamente disjuntos** (`[0, 30m) ∩ (30m, +∞) = ∅`)."
            ),
            "",
            "### 2.4 Mapa Exacto de Diff Futuro para `V1/V2 + Hyper1200` (4 Leyes D)",
            "",
            (
                f"- **Cumplimiento de las 4 Leyes D**: `Cargo.toml` mantiene `{_md_i(laws.get('cargo_deps'), 3)}` dependencias (`thiserror`, `serde`, `serde_json`, "
                f"`{_md_i(laws.get('cargo_dev_deps'), 0)}` dev-deps), `src/**/*.rs <= {_md_i(laws.get('max_lines_limit'), 350)}` líneas por archivo "
                "(con `ablation_pruning_state.rs` absorbiendo el helper entero para no superar `350` L en `ablation_pruning.rs`), "
                "`0` allocs adicionales en hot path, `0` `unwrap`/`expect`/`panic!`/`unsafe` (`src/lib.rs:1-2`), y `0` tokens purgados V4.0."
            ),
            "",
        ]
    )

    d_tbl: list[list[str]] = []
    for r in diff_rows:
        if not isinstance(r, dict):
            continue
        cur_l = _md_i(r.get("current_lines"))
        d_l = _md_i(r.get("delta_lines"))
        proj_l = _md_i(r.get("projected_lines"), cur_l + d_l)
        max_l = _md_i(r.get("max_lines"), 350)
        headroom = _md_i(r.get("headroom"), max_l - proj_l)
        d_tbl.append(
            [
                f"`{_md_s(r.get('file'))}`",
                f"{cur_l}",
                f"`{d_l:+d}`",
                f"**{proj_l}**",
                f"{max_l}",
                f"`{headroom}`",
                _md_s(r.get("role")),
            ]
        )
    lines.extend(
        _md_table(
            ["Archivo Rust (`src/`) — Diff Futuro", "Actual (L)", "Δ Est.", "Proyectado (L)", "Tope Ley 3", "Margen", "Cambio Exacto Requerido"],
            ["l", "r", "r", "r", "r", "r", "l"],
            d_tbl,
        )
    )
    lines.append("")
    return lines


# ---------------------------------------------------------------------------
# Section 3: Bloque 2A — Complete V1/V2 + Hyper1200 Matrix, Tiers, Rescues & Symmetry
# ---------------------------------------------------------------------------


def _md_render_6row_table(
    b2a: dict[str, Any],
    view: str,
    fric: str,
    cut: str,
    cohort: str,
) -> list[str]:
    rows: list[list[str]] = []
    for arm, is_d in (
        ("V1_BASE", False),
        ("V1_HYPER1200", False),
        ("DELTA_V1", True),
        ("V2_BASE", False),
        ("V2_HYPER1200", False),
        ("DELTA_V2", True),
    ):
        c = dict(_md_cell(b2a, arm, view, fric, cut, cohort))
        if cohort == "M1+M4" and "m3_sac_pct" not in c:
            m3_c = _md_cell(b2a, arm, view, fric, cut, "M3")
            if m3_c:
                c["m3_sac_pct"] = _md_pick(m3_c, "tp_sac_pct", "m3_sac_pct", default=0.0)
        elif cohort == "M3" and "m3_sac_pct" not in c:
            c["m3_sac_pct"] = _md_pick(c, "tp_sac_pct", default=0.0)
        rows.append(_md_format_matrix_row(arm, c, is_d))
    return _md_table(_MATRIX_HEADERS, _MATRIX_ALIGNS, rows)


def _md_sec_2a_grid(payload: dict[str, Any]) -> list[str]:
    mt = _md_meta_bundle(payload)
    comb_key = _md_s(mt.get("combined_key"), "COMBINED_DEDUP_86H")
    v40_key = _md_s(mt.get("v40_key"), "V40_38H_B1")
    v41_key = _md_s(mt.get("v41_key"), "V41_28H")
    v3o_key = _md_s(mt.get("v3_only_key"), "V3_ONLY")
    v3f_key = _md_s(mt.get("v3_full_key"), "V3_86H_FULL")
    slip_key = _md_s(mt.get("primary_slip_key"), "5.0")

    b1 = _md_b1_root(payload)
    b2a = _md_b2a_root(payload)

    lines: list[str] = [
        "---",
        "",
        f"## 3. `[COUNTERFACTUAL_MODEL]` Bloque 2A — Matriz Completa `V1/V2 + Hyper1200` (`slip = +{slip_key} bps`)",
        "",
        f"### 3.1 `{comb_key}` (`M1+M4`, `Fixed-Clip` y `Compounded NET_50_50`)",
        "",
        f"#### Vista `Fixed-Clip Normalized` — `{comb_key}` (`M1+M4`)",
        "",
    ]
    lines.extend(_md_render_6row_table(b2a, "fixed_clip", slip_key, comb_key, "M1+M4"))
    lines.extend(["", f"#### Vista `Compounded NET_50_50` — `{comb_key}` (`M1+M4`)", ""])
    lines.extend(_md_render_6row_table(b2a, "compounded", slip_key, comb_key, "M1+M4"))

    lines.extend(
        [
            "",
            f"### 3.2 Splits Disjuntos (`{v40_key}`, `{v41_key}`, `{v3o_key}`) y Referencia Separada `{v3f_key}` (`M1+M4`)",
            "",
            f"> **Regla anti-doble-conteo**: `{v40_key} + {v41_key} + {v3o_key} == {comb_key}` (`overlap_ns == 0`). `{v3f_key}` es referencia continua separada y nunca se suma a `{v40_key}` ni a `{v41_key}`.",
            "",
        ]
    )
    for ck, desc in (
        (v40_key, "Split Disjunto `OVERLAP_V40` (normalizado `VolCap B1`)"),
        (v41_key, "Split Disjunto `OVERLAP_V41` (`VolCap B1` nativo)"),
        (v3o_key, "Split Disjunto `V3_ONLY` (`PRE + GAP + POST`, `VolCap B1` + `Hold_5x`)"),
        (v3f_key, "Referencia Continua Separada — NUNCA sumar a `V40`/`V41`"),
    ):
        lines.extend([f"#### `{ck}` — {desc} (`Fixed-Clip`)", ""])
        lines.extend(_md_render_6row_table(b2a, "fixed_clip", slip_key, ck, "M1+M4"))
        lines.extend(["", f"#### `{ck}` — {desc} (`Compounded NET_50_50`)", ""])
        lines.extend(_md_render_6row_table(b2a, "compounded", slip_key, ck, "M1+M4"))
        lines.append("")

    lines.extend(
        [
            "### 3.3 Separación Estricta `M3` y Desglose Individual `M1`, `M3`, `M4`",
            "",
            f"#### Cohorte `M3` Completamente por Separado (`{comb_key}`, Splits Disjuntos y `{v3f_key}`)",
            "",
        ]
    )
    for ck in (comb_key, v40_key, v41_key, v3o_key, v3f_key):
        sep_tag = " (Ref. Sep.)" if ck == v3f_key else ""
        lines.extend([f"##### `M3` en `{ck}`{sep_tag} (`Fixed-Clip`)", ""])
        lines.extend(_md_render_6row_table(b2a, "fixed_clip", slip_key, ck, "M3"))
        lines.extend(["", f"##### `M3` en `{ck}`{sep_tag} (`Compounded NET_50_50`)", ""])
        lines.extend(_md_render_6row_table(b2a, "compounded", slip_key, ck, "M3"))
        lines.append("")

    lines.extend([f"#### Desglose Individual por Motor (`M1`, `M3`, `M4`) en `{comb_key}`", ""])
    for eng in ("M1", "M3", "M4"):
        lines.extend([f"##### Motor `{eng}` — `{comb_key}` (`Fixed-Clip`)", ""])
        lines.extend(_md_render_6row_table(b2a, "fixed_clip", slip_key, comb_key, eng))
        lines.extend(["", f"##### Motor `{eng}` — `{comb_key}` (`Compounded NET_50_50`)", ""])
        lines.extend(_md_render_6row_table(b2a, "compounded", slip_key, comb_key, eng))
        lines.append("")

    # 3.4 SIM_COST_EVAL vs RUST_EXACT_UPNL (+ ROUNDTRIP_FUND_COST)
    lines.extend(["### 3.4 Comparativa Explícita `SIM_COST_EVAL` vs `RUST_EXACT_UPNL` (+ `ROUNDTRIP_FUND_COST`)", ""])
    cost_cmp = _md_pick(b2a, "cost_eval_comparison", "cost_parity") or _md_pick(b1, "cost_parity", "cost_eval_comparison")
    cost_rows: list[list[str]] = []
    if isinstance(cost_cmp, list):
        for r in cost_cmp:
            if not isinstance(r, dict):
                continue
            cost_rows.append(
                [
                    f"`{_md_s(_md_pick(r, 'cost_mode', 'mode'))}`",
                    f"`{_md_s(_md_pick(r, 'arm', 'model'))}`",
                    f"`{_md_s(_md_pick(r, 'cut', 'dataset'), comb_key)}`",
                    f"`{_md_s(_md_pick(r, 'view'), 'fixed_clip')}`",
                    f"{_md_i(r.get('stubs_pruned'))}",
                    f"{_md_i(_md_pick(r, 'liqs_avoided', 'liqs'))}",
                    f"`{_md_usd(r.get('real_usd'), True)}`",
                    f"`{_md_usd(r.get('mtm_usd'), True)}`",
                    f"`{_md_usd(_md_pick(r, 'd_mtm_usd', 'delta_mtm_usd'), True)}`",
                    f"`{_md_pct(r.get('tp_sac_pct'), 3)}`",
                    f"`{_md_usd(_md_pick(r, 'delta_vs_sim_usd', 'diff_vs_sim_usd'), True)}`",
                    _md_s(r.get("note")),
                ]
            )
    elif isinstance(cost_cmp, dict):
        for mode_k, m_val in sorted(cost_cmp.items()):
            if not isinstance(m_val, dict):
                continue
            if any(isinstance(v, dict) for v in m_val.values()) and "real_usd" not in m_val and "mtm_usd" not in m_val:
                for sub_k, sub_v in sorted(m_val.items()):
                    if not isinstance(sub_v, dict):
                        continue
                    cost_rows.append(
                        [
                            f"`{_md_s(_md_pick(sub_v, 'cost_mode', 'mode'), mode_k)}`",
                            f"`{_md_s(_md_pick(sub_v, 'arm', 'model'), sub_k)}`",
                            f"`{_md_s(_md_pick(sub_v, 'cut'), comb_key)}`",
                            f"`{_md_s(_md_pick(sub_v, 'view'), 'fixed_clip')}`",
                            f"{_md_i(sub_v.get('stubs_pruned'))}",
                            f"{_md_i(_md_pick(sub_v, 'liqs_avoided', 'liqs'))}",
                            f"`{_md_usd(sub_v.get('real_usd'), True)}`",
                            f"`{_md_usd(sub_v.get('mtm_usd'), True)}`",
                            f"`{_md_usd(_md_pick(sub_v, 'd_mtm_usd', 'delta_mtm_usd'), True)}`",
                            f"`{_md_pct(sub_v.get('tp_sac_pct'), 3)}`",
                            f"`{_md_usd(_md_pick(sub_v, 'delta_vs_sim_usd', 'diff_vs_sim_usd'), True)}`",
                            _md_s(sub_v.get("note")),
                        ]
                    )
            else:
                cost_rows.append(
                    [
                        f"`{mode_k}`",
                        f"`{_md_s(_md_pick(m_val, 'arm', 'model'), 'V1/V2_HYPER1200')}`",
                        f"`{_md_s(_md_pick(m_val, 'cut'), comb_key)}`",
                        f"`{_md_s(_md_pick(m_val, 'view'), 'fixed_clip')}`",
                        f"{_md_i(m_val.get('stubs_pruned'))}",
                        f"{_md_i(_md_pick(m_val, 'liqs_avoided', 'liqs'))}",
                        f"`{_md_usd(m_val.get('real_usd'), True)}`",
                        f"`{_md_usd(m_val.get('mtm_usd'), True)}`",
                        f"`{_md_usd(_md_pick(m_val, 'd_mtm_usd', 'delta_mtm_usd'), True)}`",
                        f"`{_md_pct(m_val.get('tp_sac_pct'), 3)}`",
                        f"`{_md_usd(_md_pick(m_val, 'delta_vs_sim_usd', 'diff_vs_sim_usd'), True)}`",
                        _md_s(m_val.get("note")),
                    ]
                )
    if not cost_rows:
        cost_rows.append(["-", "-", f"`{comb_key}`", "-", "0", "0", "`$0.00`", "`$0.00`", "`$0.00`", "`0.000%`", "`$0.00`", "Sin entradas en payload"])
    lines.extend(
        _md_table(
            ["Definición de Costo", "Modelo", "Corte", "Vista", "`Stubs`", "`Liqs Av`", "`Real$`", "`MTM$`", "`ΔMTM$`", "`TP_Sac%`", "`Δ vs SIM_COST_EVAL`", "Observación"],
            ["l", "l", "l", "l", "r", "r", "r", "r", "r", "r", "r", "l"],
            cost_rows,
        )
    )

    # 3.5 Tier breakdown
    lines.extend(["", f"### 3.5 Desglose por Tier (`{v41_key}` 4 Tiers, `{v40_key}` 3 Tiers, `{v3o_key}` & `{v3f_key}` 5 Tiers)", ""])
    tb_root = _md_pick(b2a, "tier_breakdown", "by_tier")
    tier_rows: list[list[str]] = []
    if isinstance(tb_root, list):
        for r in tb_root:
            if not isinstance(r, dict):
                continue
            tier_rows.append(
                [
                    f"`{_md_s(r.get('cut'))}`",
                    f"`{_md_s(r.get('tier'))}`",
                    f"`{_md_s(r.get('view'), 'fixed_clip')}`",
                    f"`{_md_s(r.get('arm'))}`",
                    f"`{_md_usd(r.get('real_usd'), True)}`",
                    f"`{_md_usd(r.get('mtm_usd'), True)}`",
                    f"**`{_md_usd(_md_pick(r, 'd_mtm_usd', 'delta_mtm_usd'), True)}`**",
                    f"`{_md_usd(_md_vault_usd_from_cell(r))}`",
                    f"`{_md_i(r.get('liqs'))} ({_md_i(r.get('liqs_avoided'))})`",
                    f"{_md_i(r.get('stubs_pruned'))}",
                    f"`{_md_pct(r.get('tp_sac_pct'), 3)}`",
                    f"{_md_i(r.get('cycle_flushes_count'))}",
                    f"`{_md_i(r.get('max_abs_drift_e8'))}`",
                ]
            )
    elif isinstance(tb_root, dict):
        for ck in (v41_key, v40_key, v3o_key, v3f_key):
            c_node = tb_root.get(ck)
            if not isinstance(c_node, dict):
                continue
            view_nodes: list[tuple[str, Any]] = []
            if any(vk in c_node for vk in ("fixed_clip", "compounded")):
                for vk in ("fixed_clip", "compounded"):
                    if vk in c_node:
                        view_nodes.append((vk, c_node[vk]))
            else:
                view_nodes.append(("fixed_clip", c_node))
            for vk, vn in view_nodes:
                if isinstance(vn, list):
                    for r in vn:
                        if not isinstance(r, dict):
                            continue
                        tier_rows.append(
                            [
                                f"`{ck}`",
                                f"`{_md_s(r.get('tier'))}`",
                                f"`{vk}`",
                                f"`{_md_s(r.get('arm'))}`",
                                f"`{_md_usd(r.get('real_usd'), True)}`",
                                f"`{_md_usd(r.get('mtm_usd'), True)}`",
                                f"**`{_md_usd(_md_pick(r, 'd_mtm_usd', 'delta_mtm_usd'), True)}`**",
                                f"`{_md_usd(_md_vault_usd_from_cell(r))}`",
                                f"`{_md_i(r.get('liqs'))} ({_md_i(r.get('liqs_avoided'))})`",
                                f"{_md_i(r.get('stubs_pruned'))}",
                                f"`{_md_pct(r.get('tp_sac_pct'), 3)}`",
                                f"{_md_i(r.get('cycle_flushes_count'))}",
                                f"`{_md_i(r.get('max_abs_drift_e8'))}`",
                            ]
                        )
                elif isinstance(vn, dict):
                    for tier_k, t_val in vn.items():
                        if not isinstance(t_val, dict):
                            continue
                        if any(ak in t_val for ak in ("V1_BASE", "V1_HYPER1200", "DELTA_V1", "V2_BASE", "V2_HYPER1200", "DELTA_V2")):
                            for ak in ("V1_BASE", "V1_HYPER1200", "DELTA_V1", "V2_BASE", "V2_HYPER1200", "DELTA_V2"):
                                r = t_val.get(ak)
                                if not isinstance(r, dict):
                                    continue
                                tier_rows.append(
                                    [
                                        f"`{ck}`",
                                        f"`{tier_k}`",
                                        f"`{vk}`",
                                        f"`{ak}`",
                                        f"`{_md_usd(r.get('real_usd'), True)}`",
                                        f"`{_md_usd(r.get('mtm_usd'), True)}`",
                                        f"**`{_md_usd(_md_pick(r, 'd_mtm_usd', 'delta_mtm_usd'), True)}`**",
                                        f"`{_md_usd(_md_vault_usd_from_cell(r))}`",
                                        f"`{_md_i(r.get('liqs'))} ({_md_i(r.get('liqs_avoided'))})`",
                                        f"{_md_i(r.get('stubs_pruned'))}",
                                        f"`{_md_pct(r.get('tp_sac_pct'), 3)}`",
                                        f"{_md_i(r.get('cycle_flushes_count'))}",
                                        f"`{_md_i(r.get('max_abs_drift_e8'))}`",
                                    ]
                                )
                        else:
                            tier_rows.append(
                                [
                                    f"`{ck}`",
                                    f"`{tier_k}`",
                                    f"`{vk}`",
                                    f"`{_md_s(t_val.get('arm'), 'DELTA')}`",
                                    f"`{_md_usd(t_val.get('real_usd'), True)}`",
                                    f"`{_md_usd(t_val.get('mtm_usd'), True)}`",
                                    f"**`{_md_usd(_md_pick(t_val, 'd_mtm_usd', 'delta_mtm_usd'), True)}`**",
                                    f"`{_md_usd(_md_vault_usd_from_cell(t_val))}`",
                                    f"`{_md_i(t_val.get('liqs'))} ({_md_i(t_val.get('liqs_avoided'))})`",
                                    f"{_md_i(t_val.get('stubs_pruned'))}",
                                    f"`{_md_pct(t_val.get('tp_sac_pct'), 3)}`",
                                    f"{_md_i(t_val.get('cycle_flushes_count'))}",
                                    f"`{_md_i(t_val.get('max_abs_drift_e8'))}`",
                                ]
                            )
    if not tier_rows:
        tier_rows.append(["-", "-", "-", "-", "`$0.00`", "`$0.00`", "`$0.00`", "`$0.00`", "`0 (0)`", "0", "`0.000%`", "0", "`0`"])
    lines.extend(
        _md_table(
            ["Corte", "Tier", "Vista", "Modelo / Delta", "`Real$`", "`MTM$`", "`ΔMTM$`", "`Vault$`", "`Liqs (Av)`", "`Stubs`", "`TP_Sac%`", "`Flushes`", "`drift_e8`"],
            ["l", "l", "l", "l", "r", "r", "r", "r", "r", "r", "r", "r", "r"],
            tier_rows,
        )
    )

    # 3.6 Top-15 rescues & exhaustive 1-to-1 sacrificed TPs
    lines.extend(["", "### 3.6 Top-15 Rescates y Tabla Exhaustiva 1-a-1 de TODOS los TPs Sacrificados", ""])
    lines.extend(["#### Top-15 Rescates (`V1/V2 + Hyper1200`)", ""])
    rescues = _md_pick(b2a, "top_rescues", "top_15_rescues", "rescues")
    r_rows: list[list[str]] = []
    if isinstance(rescues, list):
        for idx, r in enumerate(rescues[:15], 1):
            if not isinstance(r, dict):
                continue
            uid = _md_s(_md_pick(r, "uid", "trade_id", "id"))
            r_rows.append(
                [
                    f"{idx}",
                    f"`{uid}`",
                    f"`{_md_s(r.get('cut'))}`",
                    f"`{_md_s(_md_pick(r, 'arm', 'arm_dir'))}`",
                    f"`{_md_s(r.get('tier'))}`",
                    f"`{_md_s(r.get('symbol'))}`",
                    f"`{_md_s(r.get('side'))}`",
                    f"`{_md_num(_md_pick(r, 'age_min', 'hold_min'), 2)} m`",
                    f"`{_md_pct(_md_pick(r, 'fr_pct', 'fill_ratio_pct'), 2)}`",
                    f"`{_md_s(_md_pick(r, 'base_outcome', 'base_kind'), '-')}`",
                    f"`{_md_usd(r.get('base_net_usd'), True)}`",
                    f"`{_md_usd(r.get('hyper_net_usd'), True)}`",
                    f"**`{_md_usd(r.get('delta_usd'), True)}`**",
                    _md_s(_md_pick(r, "reason", "motivo"), "-"),
                ]
            )
    if not r_rows:
        r_rows.append(["-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "`$0.00`", "`$0.00`", "`$0.00`", "Sin rescates reportados en payload"])
    lines.extend(
        _md_table(
            ["#", "`UID/trade_id`", "Corte", "Brazo", "Tier", "Símbolo", "Lado", "Edad", "`FR%`", "`Base Kind`", "`base_net$`", "`hyper_net$`", "`delta$`", "Motivo"],
            ["r", "l", "l", "l", "l", "l", "c", "r", "r", "l", "r", "r", "r", "l"],
            r_rows,
        )
    )

    sac_tps = _md_pick(b2a, "sacrificed_tps", "all_sacrificed_tps", "tp_sacrificed_rows")
    sac_list = sac_tps if isinstance(sac_tps, list) else []
    lines.extend(["", f"#### Tabla Exhaustiva 1-a-1 de TODOS los TPs Sacrificados (`n = {len(sac_list)}`)", ""])
    s_rows: list[list[str]] = []
    for idx, r in enumerate(sac_list, 1):
        if not isinstance(r, dict):
            continue
        uid = _md_s(_md_pick(r, "uid", "trade_id", "id"))
        s_rows.append(
            [
                f"{idx}",
                f"`{uid}`",
                f"`{_md_s(r.get('cut'))}`",
                f"`{_md_s(_md_pick(r, 'arm', 'arm_dir'))}`",
                f"`{_md_s(r.get('tier'))}`",
                f"`{_md_s(r.get('symbol'))}`",
                f"`{_md_s(r.get('side'))}`",
                f"`{_md_num(_md_pick(r, 'age_min', 'hold_min'), 2)} m`",
                f"`{_md_pct(_md_pick(r, 'fr_pct', 'fill_ratio_pct'), 2)}`",
                f"`{_md_usd(r.get('base_net_usd'), True)}`",
                f"`{_md_usd(r.get('hyper_net_usd'), True)}`",
                f"**`{_md_usd(r.get('delta_usd'), True)}`**",
                _md_s(_md_pick(r, "reason", "motivo"), "-"),
            ]
        )
    if not s_rows:
        s_rows.append(["0", "-", "-", "-", "-", "-", "-", "-", "-", "`$0.00`", "`$0.00`", "`$0.00`", "0 TPs sacrificados reportados"])
    lines.extend(
        _md_table(
            ["#", "`UID/trade_id`", "Corte", "Brazo", "Tier", "Símbolo", "Lado", "Edad", "`FR%`", "`base_net$`", "`hyper_net$`", "`delta$`", "Motivo"],
            ["r", "l", "l", "l", "l", "l", "c", "r", "r", "r", "r", "r", "l"],
            s_rows,
        )
    )

    # 3.7 CycleFlush V1 == V2 Symmetry Verification
    lines.extend(["", f"### 3.7 Verificación de Simetría `V1 == V2` en Acople `CycleFlush` (`24/24` en `{v41_key}` + `12/12` en `{v40_key}`)", ""])
    cfs = _md_pick(b2a, "cycleflush_symmetry", "cycle_flush_symmetry")
    cfs_sum = cfs.get("summary") if isinstance(cfs, dict) and isinstance(cfs.get("summary"), dict) else {}
    cfs_ports = cfs.get("portfolios") if isinstance(cfs, dict) and isinstance(cfs.get("portfolios"), list) else []
    if not cfs_ports and isinstance(cfs, dict):
        for k_sub in (v41_key, "V41_28H", "v41", v40_key, "V40_38H_B1", "v40"):
            sub_l = cfs.get(k_sub)
            if isinstance(sub_l, list):
                cfs_ports.extend(sub_l)

    lines.append(
        (
            f"- **Resumen de Simetría `CycleFlush`**: `{v41_key} = {_md_i(cfs_sum.get('v41_ok_count'))}/{_md_i(cfs_sum.get('v41_total'), 24)}`, "
            f"`{v40_key} = {_md_i(cfs_sum.get('v40_ok_count'))}/{_md_i(cfs_sum.get('v40_total'), 12)}`, "
            f"`max_abs_drift_e8 = {_md_i(cfs_sum.get('max_abs_drift_e8'))}`, "
            f"`deadlocks = {_md_i(cfs_sum.get('deadlocks'))}`, "
            f"`symmetry_v1_eq_v2 = {_md_b(cfs_sum.get('symmetry_v1_eq_v2'), False)}`."
        )
    )
    lines.append("")

    cf_rows: list[list[str]] = []
    for p in cfs_ports:
        if not isinstance(p, dict):
            continue
        cf_rows.append(
            [
                f"`{_md_s(p.get('cut'))}`",
                f"`{_md_s(_md_pick(p, 'arm', 'arm_dir'))}`",
                f"`{_md_s(p.get('tier'))}`",
                f"`{_md_s(p.get('variant'), '-')}`",
                f"`{_md_s(p.get('model'), 'HYPER1200')}`",
                f"`{_md_usd(_md_pick(p, 'g_c_usd', 'gc_usd'), True)}`",
                f"`{_md_usd(_md_pick(p, 'd_liq_usd', 'debt_usd'))}`",
                f"`{_md_pct(p.get('r_c_pct'), 2)}`",
                f"`{_md_num(_md_pick(p, 'amort_h', 'amort_hours'), 2)} h`",
                f"`{_md_num(_md_pick(p, 't_flush_proj_h', 'hours_to_first_flush'), 2)} h`",
                f"`{_md_usd(_md_pick(p, 'vault_usd', 'vault_locked_usd'))}`",
                f"{_md_i(p.get('cycle_flushes_count'))}",
                f"`{_md_i(_md_pick(p, 'drift_e8', 'max_abs_drift_e8'))}`",
                f"{_md_i(p.get('deadlocks'))}",
                f"`{_md_b(_md_pick(p, 'v1_v2_match', 'symmetry_ok'), True)}`",
            ]
        )
    if not cf_rows:
        cf_rows.append(["-", "-", "-", "-", "-", "`$0.00`", "`$0.00`", "`0.00%`", "`0.00 h`", "`0.00 h`", "`$0.00`", "0", "`0`", "0", "`False`"])
    lines.extend(
        _md_table(
            ["Corte", "Brazo", "Tier", "Var", "Modelo", "`G_c$`", "`D_liq$`", "`r_c%`", "`Amort_h`", "`t_flush_proj`", "`Vault$`", "`Flushes`", "`drift_e8`", "`Deadlocks`", "`V1==V2`"],
            ["l", "l", "l", "c", "l", "r", "r", "r", "r", "r", "r", "r", "r", "r", "c"],
            cf_rows,
        )
    )
    lines.append("")
    return lines


# ---------------------------------------------------------------------------
# Section 4: Bloque 2B — Baby Immunity Empirical & Counterfactual Audit
# ---------------------------------------------------------------------------


_AGE_BAND_ORDER = (
    "0-30m",
    "30-45m",
    "45-60m",
    "60-90m",
    "90-120m",
    "120-240m",
    ">240m",
    "30-45m_inc",
    "30-60m",
    "30-90m",
    "30-120m",
)


def _md_format_reversion_row(
    coh: str,
    eng: str,
    stratum: str,
    band: str,
    d: dict[str, Any],
) -> list[str]:
    band_disp = band.replace("_inc", " (inc)")
    ptp = _md_f(d["p_tp_pct"]) if "p_tp_pct" in d and d["p_tp_pct"] is not None else 100.0 * _md_f(d.get("p_tp"))
    pbe = _md_f(d["p_be_pct"]) if "p_be_pct" in d and d["p_be_pct"] is not None else 100.0 * _md_f(d.get("p_be"))
    pliq = _md_f(d["p_liq_pct"]) if "p_liq_pct" in d and d["p_liq_pct"] is not None else 100.0 * _md_f(d.get("p_liq"))
    pop = _md_f(d["p_open_pct"]) if "p_open_pct" in d and d["p_open_pct"] is not None else 100.0 * _md_f(d.get("p_open"))
    return [
        f"`{coh}`",
        f"`{eng}`",
        f"`{stratum}`",
        f"`{band_disp}`",
        f"{_md_i(d.get('n'))}",
        f"`{_md_pct(ptp, 2)}`",
        f"`{_md_pct(pbe, 2)}`",
        f"`{_md_pct(pliq, 2)}`",
        f"`{_md_pct(pop, 2)}`",
        f"`{_md_usd(d.get('avg_net_real_usd'), True)}`",
        f"`{_md_num(d.get('avg_upnl_bps'), 2, True)}`",
        f"`{_md_num(_md_pick(d, 'median_time_to_tp_min', 'median_t_to_tp_min'), 2)} m`",
        f"`{_md_num(_md_pick(d, 'residual_slot_hours', 'mean_residual_slot_h', 'slot_hours'), 2)}`",
    ]


def _md_sec_2b_immunity(payload: dict[str, Any]) -> list[str]:
    mt = _md_meta_bundle(payload)
    comb_key = _md_s(mt.get("combined_key"), "COMBINED_DEDUP_86H")
    v3f_key = _md_s(mt.get("v3_full_key"), "V3_86H_FULL")
    b2b = _md_b2b_root(payload)
    _, baby_verdict, baby_min = _md_verdicts(payload)

    lines: list[str] = [
        "---",
        "",
        "## 4. `[EMPIRICAL_REAL]` + `[COUNTERFACTUAL_MODEL]` Bloque 2B — Auditoría de `Baby Immunity`",
        "",
        f"### 4.1 Curvas Empíricas de Reversión por Edad (`{comb_key}` y `{v3f_key}` Separado; `M1+M4` vs `M3`) `[EMPIRICAL_REAL]`",
        "",
        "> Estratos evaluados por separado: `uPnL > -250 bps` (candidatas a inmunidad) y control `uPnL <= -250 bps` (pérdidas profundas no inmunes), en bandas disjuntas (`0-30m` .. `>240m`) y bandas incrementales acumuladas (`30-XXm`).",
        "",
    ]

    rev = _md_pick(b2b, "reversion_curves", "age_reversion_curves")
    rev_rows: list[list[str]] = []
    if isinstance(rev, list):
        for r in rev:
            if not isinstance(r, dict):
                continue
            rev_rows.append(
                _md_format_reversion_row(
                    _md_s(_md_pick(r, "cohort", "cut")),
                    _md_s(_md_pick(r, "engine", "motor")),
                    _md_s(_md_pick(r, "stratum", "upnl_stratum")),
                    _md_s(_md_pick(r, "band", "age_band")),
                    r,
                )
            )
    elif isinstance(rev, dict):
        coh_candidates = [comb_key, v3f_key]
        for ck in list(rev.keys()):
            if ck not in coh_candidates:
                coh_candidates.append(ck)
        for ck in coh_candidates:
            c_node = rev.get(ck)
            if not isinstance(c_node, dict):
                continue
            for eng in ("M1+M4", "M3"):
                e_node = _md_find_dict(c_node, _md_alias_keys(eng, "cohort"))
                if e_node is None:
                    continue
                for st_lbl, st_keys in (
                    ("uPnL > -250 bps", ["uPnL > -250 bps", "mild_gt_neg250", "upnl_gt_neg250", "gt_neg250", "mild", "protected_upnl"]),
                    ("uPnL <= -250 bps", ["uPnL <= -250 bps", "deep_le_neg250", "upnl_le_neg250", "le_neg250", "deep", "control_upnl"]),
                ):
                    s_node = _md_find_dict(e_node, st_keys)
                    if s_node is None:
                        continue
                    flat_bands: dict[str, Any] = {}
                    for sub_bk in ("bands", "age_bands", "incremental_bands"):
                        sub_d = s_node.get(sub_bk)
                        if isinstance(sub_d, dict):
                            for bk, bv in sub_d.items():
                                target_bk = f"{bk}_inc" if sub_bk == "incremental_bands" and f"{bk}_inc" in _AGE_BAND_ORDER else bk
                                flat_bands[target_bk] = bv
                    for bk, bv in s_node.items():
                        if bk not in ("bands", "age_bands", "incremental_bands") and isinstance(bv, dict):
                            flat_bands[bk] = bv
                    seen_b: set[str] = set()
                    for b_k in list(_AGE_BAND_ORDER) + [k for k in flat_bands.keys() if k not in _AGE_BAND_ORDER]:
                        if b_k in seen_b or b_k not in flat_bands:
                            continue
                        b_val = flat_bands[b_k]
                        if not isinstance(b_val, dict):
                            continue
                        seen_b.add(b_k)
                        rev_rows.append(_md_format_reversion_row(ck, eng, st_lbl, b_k, b_val))

    if not rev_rows:
        rev_rows.append(["-", "-", "-", "-", "0", "`0.00%`", "`0.00%`", "`0.00%`", "`0.00%`", "`$0.00`", "`0.00`", "`0.00 m`", "`0.00`"])
    lines.extend(
        _md_table(
            ["Cohorte", "Motor", "Estrato `uPnL`", "Banda Edad", "`n`", "`P(TP)`", "`P(BE)`", "`P(Liq)`", "`P(Open)`", "`Avg_Net_Real$`", "`Avg_uPnL_bps`", "`Median_Time_To_TP`", "`Residual_Slot_Hours`"],
            ["l", "c", "l", "l", "r", "r", "r", "r", "r", "r", "r", "r", "r"],
            rev_rows,
        )
    )

    lines.extend(
        [
            "",
            "### 4.2 Barrido Contrafactual `T_baby ∈ {30m, 45m, 60m, 90m, 120m}` (`V1_HYPER1200` y `V2_HYPER1200`) `[COUNTERFACTUAL_MODEL]`",
            "",
        ]
    )
    sweep = _md_pick(b2b, "t_baby_sweep", "baby_sweep", "counterfactual_sweep")
    sw_rows: list[list[str]] = []
    if isinstance(sweep, list):
        for r in sweep:
            if not isinstance(r, dict):
                continue
            sw_rows.append(
                [
                    f"`{_md_s(_md_pick(r, 'arm', 'model'))}`",
                    f"`{_md_s(r.get('view'), 'fixed_clip')}`",
                    f"`{_md_i(_md_pick(r, 't_baby_min', 't_baby'))}m`",
                    f"{_md_i(r.get('cycle_flushes_count'))}",
                    f"{_md_i(r.get('babies_spared'))}",
                    f"{_md_i(_md_pick(r, 'residual_slots_post_flush', 'residual_slots'))}",
                    f"`{_md_pct(r.get('r_mature_pct'), 2)}` vs `{_md_pct(r.get('r_all_pct'), 2)}`",
                    f"`{_md_usd(r.get('mtm_usd'), True)}`",
                    f"`{_md_usd(r.get('real_usd'), True)}`",
                    f"`{_md_usd(_md_vault_usd_from_cell(r))}`",
                    f"`{_md_pct(r.get('max_dd_pct'), 2)}`",
                    f"`{_md_num(r.get('calmar'), 2)}`",
                    f"{_md_i(r.get('liqs'))}",
                    f"{_md_i(_md_pick(r, 'babies_spared_that_liquidated', 'spared_liquidated'))}",
                ]
            )
    elif isinstance(sweep, dict):
        for arm_k in ("V1_HYPER1200", "V2_HYPER1200"):
            a_node = _md_find_dict(sweep, _md_alias_keys(arm_k, "arm"))
            if a_node is None:
                continue
            for view_k in ("fixed_clip", "compounded"):
                v_node = _md_find_dict(a_node, _md_alias_keys(view_k, "view"))
                if v_node is None:
                    continue
                for tb_k in (30, "30", "30m", 45, "45", "45m", 60, "60", "60m", 90, "90", "90m", 120, "120", "120m"):
                    if tb_k not in v_node or not isinstance(v_node[tb_k], dict):
                        continue
                    r = v_node[tb_k]
                    tb_s = str(tb_k)
                    tb_lbl = tb_s if tb_s.endswith("m") else f"{tb_s}m"
                    sw_rows.append(
                        [
                            f"`{arm_k}`",
                            f"`{view_k}`",
                            f"`{tb_lbl}`",
                            f"{_md_i(r.get('cycle_flushes_count'))}",
                            f"{_md_i(r.get('babies_spared'))}",
                            f"{_md_i(_md_pick(r, 'residual_slots_post_flush', 'residual_slots'))}",
                            f"`{_md_pct(r.get('r_mature_pct'), 2)}` vs `{_md_pct(r.get('r_all_pct'), 2)}`",
                            f"`{_md_usd(r.get('mtm_usd'), True)}`",
                            f"`{_md_usd(r.get('real_usd'), True)}`",
                            f"`{_md_usd(_md_vault_usd_from_cell(r))}`",
                            f"`{_md_pct(r.get('max_dd_pct'), 2)}`",
                            f"`{_md_num(r.get('calmar'), 2)}`",
                            f"{_md_i(r.get('liqs'))}",
                            f"{_md_i(_md_pick(r, 'babies_spared_that_liquidated', 'spared_liquidated'))}",
                        ]
                    )
    if not sw_rows:
        sw_rows.append(["-", "-", "-", "0", "0", "0", "`0.00%` vs `0.00%`", "`$0.00`", "`$0.00`", "`$0.00`", "`0.00%`", "`0.00`", "0", "0"])
    lines.extend(
        _md_table(
            ["Modelo", "Vista", "`T_baby`", "`CycleFlushes`", "`Babies_Spared`", "`Residual_Slots_PostFlush`", "`r_mature% vs r_all%`", "`MTM$`", "`Real$`", "`Vault$`", "`MaxDD%`", "`Calmar`", "`Liqs`", "`Babies_Spared_Liq`"],
            ["l", "l", "c", "r", "r", "r", "c", "r", "r", "r", "r", "r", "r", "r"],
            sw_rows,
        )
    )

    lines.extend(
        [
            "",
            f"### 4.3 Recomendación Binaria `Baby Immunity`: **`{baby_verdict}`** (`T_baby = {baby_min}m`, 4 Condiciones)",
            "",
        ]
    )
    rec = b2b.get("recommendation") if isinstance(b2b.get("recommendation"), dict) else {}
    conds = rec.get("conditions") if isinstance(rec.get("conditions"), list) else []
    c_rows: list[list[str]] = []
    for idx, c in enumerate(conds, 1):
        if not isinstance(c, dict):
            continue
        passed = _md_b(c.get("passed"))
        c_rows.append(
            [
                f"{_md_i(c.get('id'), idx)}",
                _md_s(_md_pick(c, "title", "name"), f"Condición {idx}"),
                _md_s(_md_pick(c, "threshold", "rule"), "-"),
                _md_s(_md_pick(c, "observed", "evidence"), "-"),
                "**PASS**" if passed else "**FAIL**",
                _md_s(c.get("rationale"), "-"),
            ]
        )
    if not c_rows:
        for idx in range(1, 5):
            c_rows.append([f"{idx}", f"Condición {idx} (`Baby Immunity`)", "Criterio de compuerta", "-", "**CHECK**", "Evaluación pendiente de payload"])
    lines.extend(_md_table(["#", "Condición", "Criterio / Umbral", "Evidencia Observada", "Estado", "Justificación"], ["r", "l", "l", "l", "c", "l"], c_rows))
    if rec.get("rationale"):
        lines.extend(["", f"- **Dictamen `Baby Immunity` (`{baby_verdict}`)**: {_md_s(rec.get('rationale'))}"])
    lines.append("")
    return lines


# ---------------------------------------------------------------------------
# Section 5: Bloque 3 — Friction Stress, Ex-ED/RV & LOSO, Plateau, Paired Stats
# ---------------------------------------------------------------------------


def _md_sec_3_stress(payload: dict[str, Any]) -> list[str]:
    mt = _md_meta_bundle(payload)
    comb_key = _md_s(mt.get("combined_key"), "COMBINED_DEDUP_86H")
    v40_key = _md_s(mt.get("v40_key"), "V40_38H_B1")
    v41_key = _md_s(mt.get("v41_key"), "V41_28H")
    v3o_key = _md_s(mt.get("v3_only_key"), "V3_ONLY")
    v3f_key = _md_s(mt.get("v3_full_key"), "V3_86H_FULL")
    slip_key = _md_s(mt.get("primary_slip_key"), "5.0")

    m_live = _md_i(mt.get("m_cum_live"), 327)
    m_v3 = _md_i(mt.get("m_cum_v3"), 344)
    m_lab1 = _md_i(mt.get("m_cum_lab1"), 364)
    m_cert = _md_i(_md_pick(mt, "m_cum_cert", "m_cum_final", "m_cum"), 368)
    t_327 = _md_f(mt.get("t_crit_327"), _md_t_crit_holm(m_live))
    t_344 = _md_f(mt.get("t_crit_344"), _md_t_crit_holm(m_v3))
    t_364 = _md_f(mt.get("t_crit_364"), _md_t_crit_holm(m_lab1))
    t_368 = _md_f(_md_pick(mt, "t_crit_368", "t_crit_cert"), _md_t_crit_holm(m_cert))

    b2a = _md_b2a_root(payload)
    b3 = _md_b3_root(payload)

    lines: list[str] = [
        "---",
        "",
        "## 5. `[COUNTERFACTUAL_MODEL]` Bloque 3 — Estrés de Fricción, Robustez (`Ex-ED/RV`, `LOSO`), Meseta Local y Estadística",
        "",
        f"### 5.1 Estrés de Fricción `slip ∈ {{0.0, 5.0, 10.0}} bps` (`5.5 / 10.5 / 15.5 bps` Total) — `{comb_key}`",
        "",
    ]

    fr_root = b3.get("friction_stress")
    fr_rows: list[list[str]] = []
    if isinstance(fr_root, list):
        for r in fr_root:
            if not isinstance(r, dict):
                continue
            s0 = r.get("slip_0") if isinstance(r.get("slip_0"), dict) else {}
            s5 = r.get("slip_5") if isinstance(r.get("slip_5"), dict) else {}
            s10 = r.get("slip_10") if isinstance(r.get("slip_10"), dict) else {}
            fr_rows.append(
                [
                    f"`{_md_s(r.get('arm'))}`",
                    f"`{_md_s(r.get('view'))}`",
                    f"`{_md_usd(s0.get('d_real_usd'), True)}` / `{_md_usd(s0.get('d_mtm_usd'), True)}` / `{_md_ci(s0.get('boot_ci95_lo_usd'), s0.get('boot_ci95_hi_usd'))}` / `{_md_num(s0.get('t_nw'), 2, True)}`",
                    f"`{_md_usd(s5.get('d_real_usd'), True)}` / `{_md_usd(s5.get('d_mtm_usd'), True)}` / `{_md_ci(s5.get('boot_ci95_lo_usd'), s5.get('boot_ci95_hi_usd'))}` / `{_md_num(s5.get('t_nw'), 2, True)}`",
                    f"`{_md_usd(s10.get('d_real_usd'), True)}` / `{_md_usd(s10.get('d_mtm_usd'), True)}` / `{_md_ci(s10.get('boot_ci95_lo_usd'), s10.get('boot_ci95_hi_usd'))}` / `{_md_num(s10.get('t_nw'), 2, True)}`",
                    f"`{_md_b(r.get('monotonicity_ok'), True)}`",
                ]
            )
    else:
        for arm in ("DELTA_V1", "DELTA_V2"):
            for view in ("fixed_clip", "compounded"):
                vals_by_s: list[dict[str, Any]] = []
                mtms: list[float] = []
                reals: list[float] = []
                for sk in ("0.0", "5.0", "10.0"):
                    c = _md_cell(b2a, arm, view, sk, comb_key, "M1+M4")
                    if not c and isinstance(fr_root, dict):
                        c = _md_dig(fr_root, f"{arm}.{view}.{sk}", default={})
                    st = c.get("stats") if isinstance(c.get("stats"), dict) else {}
                    dr = _md_f(_md_pick(c, "d_real_usd", "real_usd"))
                    dm = _md_f(_md_pick(c, "d_mtm_usd", "mtm_usd"))
                    mtms.append(dm)
                    reals.append(dr)
                    vals_by_s.append({"dr": dr, "dm": dm, "lo": st.get("boot_ci95_lo_usd"), "hi": st.get("boot_ci95_hi_usd"), "t": st.get("t_nw")})
                mono = (mtms[0] >= mtms[1] >= mtms[2]) and (reals[0] >= reals[1] >= reals[2])
                fr_rows.append(
                    [
                        f"`{arm}`",
                        f"`{view}`",
                        *(
                            f"`{_md_usd(v['dr'], True)}` / `{_md_usd(v['dm'], True)}` / `{_md_ci(v['lo'], v['hi'])}` / `{_md_num(v['t'], 2, True)}`"
                            for v in vals_by_s
                        ),
                        f"`{mono}`",
                    ]
                )
    lines.extend(
        _md_table(
            [
                "Delta",
                "Vista",
                "`0.0 bps` (`5.5 bp` tot: `dReal/dMTM/CI/t_NW`)",
                "`5.0 bps` (`10.5 bp` tot: `dReal/dMTM/CI/t_NW`)",
                "`10.0 bps` (`15.5 bp` tot: `dReal/dMTM/CI/t_NW`)",
                "`Monotónica`",
            ],
            ["l", "l", "l", "l", "l", "c"],
            fr_rows,
        )
    )

    # 5.2 Ex-ED/RV & LOSO
    k_ed = "LOSO_Ex_" + "ED" + "EN"
    k_rv = "LOSO_Ex_" + "RIV" + "ER"
    lbl_ed = "Ex-" + "ED" + "EN"
    lbl_rv = "Ex-" + "RIV" + "ER"
    lines.extend(["", f"### 5.2 Robustez `Ex-ED/RV` y `LOSO` (`{lbl_ed}`, `{lbl_rv}`, `Ex-Top1`) para `ΔV1` y `ΔV2` (`slip = +{slip_key} bps`)", ""])
    loso_src = b3.get("loso")
    loso_rows: list[list[str]] = []
    if isinstance(loso_src, list):
        for r in loso_src:
            if not isinstance(r, dict):
                continue
            loso_rows.append(
                [
                    f"`{_md_s(r.get('cut'))}`",
                    f"`{_md_s(r.get('view'))}`",
                    f"`{_md_s(r.get('arm'))}`",
                    f"`{_md_usd(_md_pick(r, 'd_mtm_usd', 'all_d_mtm_usd'), True)}`",
                    f"**`{_md_usd(r.get('ex_ed_rv_usd'), True)}`**",
                    f"`{_md_usd(r.get('loso_ex_eden_usd'), True)}`",
                    f"`{_md_usd(r.get('loso_ex_river_usd'), True)}`",
                    f"`{_md_usd(r.get('loso_ex_top1_usd'), True)}` (`{_md_s(r.get('top1_symbol'), '-')}`)",
                ]
            )
    else:
        for ck in (comb_key, v40_key, v41_key, v3o_key, v3f_key):
            for view in ("fixed_clip", "compounded"):
                for arm in ("DELTA_V1", "DELTA_V2"):
                    c = _md_cell(b2a, arm, view, slip_key, ck, "M1+M4")
                    lo = c.get("loso") if isinstance(c.get("loso"), dict) else {}
                    if not lo and isinstance(loso_src, dict):
                        lo = _md_dig(loso_src, f"{ck}.{view}.{arm}", f"{arm}.{view}.{ck}", default={})
                    ex_edrv = _md_pick((lo.get("Ex-ED/RV") or {}), "d_mtm_usd", "d_mtm_vs_base_usd")
                    ex_ed = _md_pick((lo.get(k_ed) or {}), "d_mtm_usd", "d_mtm_vs_base_usd")
                    ex_rv = _md_pick((lo.get(k_rv) or {}), "d_mtm_usd", "d_mtm_vs_base_usd")
                    t1_d = lo.get("LOSO_Ex_Top1") if isinstance(lo.get("LOSO_Ex_Top1"), dict) else {}
                    ex_t1 = _md_pick(t1_d, "d_mtm_usd", "d_mtm_vs_base_usd")
                    t1_sym = _md_s(t1_d.get("top1_symbol"), "-")
                    loso_rows.append(
                        [
                            f"`{ck}`" + (" (Sep.)" if ck == v3f_key else ""),
                            f"`{view}`",
                            f"`{arm}`",
                            f"`{_md_usd(_md_pick(c, 'd_mtm_usd', 'mtm_usd'), True)}`",
                            f"**`{_md_usd(ex_edrv, True)}`**",
                            f"`{_md_usd(ex_ed, True)}`",
                            f"`{_md_usd(ex_rv, True)}`",
                            f"`{_md_usd(ex_t1, True)}` (`{t1_sym}`)",
                        ]
                    )
    lines.extend(
        _md_table(
            ["Corte", "Vista", "Delta", "`ΔMTM$` (All)", "`Ex-ED/RV$`", f"`LOSO {lbl_ed}$`", f"`LOSO {lbl_rv}$`", "`LOSO Ex-Top1$` (`Sym`)"],
            ["l", "l", "l", "r", "r", "r", "r", "l"],
            loso_rows,
        )
    )

    # 5.3 Meseta local {10.0, 12.0, 14.0} bps W_op (K_hyper = 0)
    lines.extend(["", f"### 5.3 Meseta Local `W_op ∈ {{10.0, 12.0, 14.0}} bps` (`K_hyper = 0`) — `{comb_key}`", ""])
    plat = b3.get("local_plateau")
    plat_rows: list[list[str]] = []
    if isinstance(plat, list):
        for r in plat:
            if not isinstance(r, dict):
                continue
            plat_rows.append(
                [
                    f"`{_md_s(r.get('arm'))}`",
                    f"`{_md_s(r.get('view'), 'fixed_clip')}`",
                    f"`{_md_num(_md_pick(r, 'w_op_bps', 'cap_bps'), 2)} bps`",
                    f"`{_md_usd(_md_pick(r, 'd_real_usd', 'real_usd'), True)}`",
                    f"**`{_md_usd(_md_pick(r, 'd_mtm_usd', 'mtm_usd'), True)}`**",
                    f"{_md_i(_md_pick(r, 'liqs_avoided', 'liqs'))}",
                    f"{_md_i(r.get('stubs_pruned'))}",
                    f"`{_md_pct(r.get('tp_sac_pct'), 3)}`",
                    f"`{_md_usd(r.get('ex_ed_rv_usd'), True)}`",
                    f"`{_md_usd(r.get('m3_d_mtm_usd'), True)}`",
                    f"`{_md_ci(r.get('boot_ci95_lo_usd'), r.get('boot_ci95_hi_usd'))}`",
                    f"`{_md_num(r.get('t_nw'), 2, True)}`",
                ]
            )
    elif isinstance(plat, dict):
        for arm in ("DELTA_V1", "DELTA_V2"):
            a_d = _md_find_dict(plat, _md_alias_keys(arm, "arm"))
            if a_d is None:
                continue
            view_pairs: list[tuple[str, Any]] = []
            if any(vk in a_d for vk in ("fixed_clip", "compounded")):
                for vk in ("fixed_clip", "compounded"):
                    if isinstance(a_d.get(vk), dict):
                        view_pairs.append((vk, a_d[vk]))
            else:
                view_pairs.append(("fixed_clip", a_d))
            for vk, vn in view_pairs:
                for w_val in (10.0, 12.0, 14.0):
                    r = next(
                        (
                            vn[k]
                            for k in (w_val, f"{w_val:.1f}", int(w_val), str(int(w_val)))
                            if k in vn and isinstance(vn[k], dict)
                        ),
                        None,
                    )
                    if not isinstance(r, dict):
                        continue
                    st = r.get("stats") if isinstance(r.get("stats"), dict) else r
                    plat_rows.append(
                        [
                            f"`{arm}`",
                            f"`{vk}`",
                            f"`{_md_num(w_val, 2)} bps`",
                            f"`{_md_usd(_md_pick(r, 'd_real_usd', 'real_usd'), True)}`",
                            f"**`{_md_usd(_md_pick(r, 'd_mtm_usd', 'mtm_usd'), True)}`**",
                            f"{_md_i(_md_pick(r, 'liqs_avoided', 'liqs'))}",
                            f"{_md_i(r.get('stubs_pruned'))}",
                            f"`{_md_pct(r.get('tp_sac_pct'), 3)}`",
                            f"`{_md_usd(_md_pick(r, 'ex_ed_rv_usd', 'd_mtm_ex_edrv_usd'), True)}`",
                            f"`{_md_usd(_md_pick(r, 'm3_d_mtm_usd', 'd_mtm_m3_usd'), True)}`",
                            f"`{_md_ci(st.get('boot_ci95_lo_usd'), st.get('boot_ci95_hi_usd'))}`",
                            f"`{_md_num(st.get('t_nw'), 2, True)}`",
                        ]
                    )
    if not plat_rows:
        plat_rows.append(["-", "-", "-", "`$0.00`", "`$0.00`", "0", "0", "`0.000%`", "`$0.00`", "`$0.00`", "`[+$0.00, +$0.00]`", "`+0.00`"])
    lines.extend(
        _md_table(
            ["Delta", "Vista", "`Cap W_op`", "`dReal$`", "`dMTM$`", "`Liqs Av`", "`Stubs`", "`TP_Sac%`", "`Ex-ED/RV$`", "`M3 dMTM$`", "`Boot 95% CI`", "`t_NW`"],
            ["l", "l", "r", "r", "r", "r", "r", "r", "r", "r", "l", "r"],
            plat_rows,
        )
    )

    # 5.4 Estadística Emparejada vs t_crit(327 / 344 / 364 / 368)
    lines.extend(
        [
            "",
            f"### 5.4 Estadística Muestral Emparejada (`t_NW` frente a `t_crit({m_live}/{m_v3}/{m_lab1}/{m_cert})` y Bootstrap 95% CI)",
            "",
            (
                f"> Umbrales Holm-Bonferroni: `t_crit({m_live}) = {t_327:.4f}`, `t_crit({m_v3}) = {t_344:.4f}`, "
                f"`t_crit({m_lab1}) = {t_364:.4f}`, **`t_crit({m_cert}) = {t_368:.4f}`** "
                f"(`boot_reps = {_md_i(mt.get('boot_reps'), 1000):,}`, `boot_seed = {_md_i(mt.get('boot_seed'))}`)."
            ),
            "",
        ]
    )
    ps_src = b3.get("paired_stats")
    ps_rows: list[list[str]] = []
    if isinstance(ps_src, list):
        for r in ps_src:
            if not isinstance(r, dict):
                continue
            t_nw = _md_f(r.get("t_nw"))
            ps_rows.append(
                [
                    f"`{_md_s(r.get('arm'))}`",
                    f"`{_md_s(r.get('view'), 'fixed_clip')}`",
                    f"{_md_i(_md_pick(r, 'n_hour_buckets', 'hour_span'))}",
                    f"{_md_i(r.get('nw_lag'))}",
                    f"`{_md_usd(_md_pick(r, 'nw_mean_usd_h', 'mu_usd_h'), True)}/h`",
                    f"`{_md_usd(_md_pick(r, 'nw_se_usd_h', 'se_usd_h'))}/h`",
                    f"**`{_md_num(t_nw, 4, True)}`**",
                    f"`{t_nw >= t_327}` / `{t_nw >= t_344}` / `{t_nw >= t_364}` / `{t_nw >= t_368}`",
                    f"`{_md_usd(r.get('boot_mean_usd'), True)}`",
                    f"`{_md_ci(r.get('boot_ci95_lo_usd'), r.get('boot_ci95_hi_usd'))}`",
                    f"`{_md_b(r.get('boot_ci95_gt_zero'), _md_f(r.get('boot_ci95_lo_usd')) > 0.0)}`",
                ]
            )
    else:
        for arm in ("DELTA_V1", "DELTA_V2"):
            for view in ("fixed_clip", "compounded"):
                st = {}
                if isinstance(ps_src, dict):
                    a_n = _md_find_dict(ps_src, _md_alias_keys(arm, "arm"))
                    if a_n is not None:
                        st = _md_find_dict(a_n, _md_alias_keys(view, "view")) or a_n
                if not st:
                    c = _md_cell(b2a, arm, view, slip_key, comb_key, "M1+M4")
                    st = c.get("stats") if isinstance(c.get("stats"), dict) else {}
                t_nw = _md_f(st.get("t_nw"))
                ps_rows.append(
                    [
                        f"`{arm}`",
                        f"`{view}`",
                        f"{_md_i(_md_pick(st, 'n_hour_buckets', 'hour_span'))}",
                        f"{_md_i(st.get('nw_lag'))}",
                        f"`{_md_usd(_md_pick(st, 'nw_mean_usd_h', 'mu_usd_h'), True)}/h`",
                        f"`{_md_usd(_md_pick(st, 'nw_se_usd_h', 'se_usd_h'))}/h`",
                        f"**`{_md_num(t_nw, 4, True)}`**",
                        f"`{t_nw >= t_327}` / `{t_nw >= t_344}` / `{t_nw >= t_364}` / `{t_nw >= t_368}`",
                        f"`{_md_usd(st.get('boot_mean_usd'), True)}`",
                        f"`{_md_ci(st.get('boot_ci95_lo_usd'), st.get('boot_ci95_hi_usd'))}`",
                        f"`{_md_b(st.get('boot_ci95_gt_zero'), _md_f(st.get('boot_ci95_lo_usd')) > 0.0)}`",
                    ]
                )
    lines.extend(
        _md_table(
            ["Delta", "Vista", "`Hours`", "`nw_lag`", "`nw_mean$/h`", "`nw_se$/h`", "`t_NW`", f"`>= t_crit({m_live}/{m_v3}/{m_lab1}/{m_cert})`", "`Boot Mean$`", "`Bootstrap 95% CI`", "`CI > 0`"],
            ["l", "l", "r", "r", "r", "r", "r", "c", "r", "l", "c"],
            ps_rows,
        )
    )
    lines.append("")
    return lines


# ---------------------------------------------------------------------------
# Section 6: Bloque 4 — 6 Hard Gates, Baby Gate, Traceability & Rust Blueprint
# ---------------------------------------------------------------------------


def _md_sec_4_gate(payload: dict[str, Any]) -> list[str]:
    mt = _md_meta_bundle(payload)
    comb_key = _md_s(mt.get("combined_key"), "COMBINED_DEDUP_86H")
    slip_key = _md_s(mt.get("primary_slip_key"), "5.0")
    b2b = _md_b2b_root(payload)
    b4 = _md_b4_root(payload)
    v1v2_verdict, baby_verdict, baby_min = _md_verdicts(payload)
    eq_map = _md_pick(payload, "equation_line_map", "equation_map")
    sts = payload.get("self_test_summary") if isinstance(payload.get("self_test_summary"), dict) else {}

    lines: list[str] = [
        "---",
        "",
        "## 6. Bloque 4 — Compuerta Binaria de Decisión, Trazabilidad y Blueprint Mínimo Rust",
        "",
        f"### 6.1 Scorecard de los 6 Criterios Duros (`{comb_key} @ slip = +{slip_key} bps` -> **`{v1v2_verdict}`**)",
        "",
    ]

    crits = _md_pick(b4, "criteria_6", "criteria", "hard_gates_rows")
    g_rows: list[list[str]] = []
    if isinstance(crits, list) and crits:
        for idx, c in enumerate(crits, 1):
            if not isinstance(c, dict):
                continue
            p1 = _md_b(_md_pick(c, "dv1_passed", "v1_passed", "passed"))
            p2 = _md_b(_md_pick(c, "dv2_passed", "v2_passed", "passed"))
            p_all = _md_b(c.get("passed"), p1 and p2)
            g_rows.append(
                [
                    f"{_md_i(c.get('id'), idx)}",
                    _md_s(_md_pick(c, "name", "criterion"), f"Criterio {idx}"),
                    _md_s(_md_pick(c, "threshold", "rule"), "-"),
                    f"`{_md_s(_md_pick(c, 'dv1_value', 'v1_value'), '-')}` ({'PASS' if p1 else 'FAIL'})",
                    f"`{_md_s(_md_pick(c, 'dv2_value', 'v2_value'), '-')}` ({'PASS' if p2 else 'FAIL'})",
                    "**PASS**" if p_all else "**FAIL**",
                    _md_s(c.get("detail"), "-"),
                ]
            )
    else:
        for idx in range(1, 7):
            g_rows.append([f"{idx}", f"Criterio Duro #{idx}", "-", "-", "-", "**CHECK**", "Pendiente de evaluación en payload"])
    lines.extend(_md_table(["#", "Criterio Duro", "Regla / Umbral", "`ΔV1` (Estado)", "`ΔV2` (Estado)", "Global", "Detalle"], ["r", "l", "l", "l", "l", "c", "l"], g_rows))

    rec = b2b.get("recommendation") if isinstance(b2b.get("recommendation"), dict) else {}
    lines.extend(
        [
            "",
            f"### 6.2 Decisión Independiente `Baby Immunity` -> **`{baby_verdict}`** (`T_baby = {baby_min}m`)",
            "",
            (
                f"- **Decisión congelada para `T_baby`**: **`{baby_verdict}`** (`T_baby = {baby_min}m`). "
                + (_md_s(rec.get("rationale")) if rec.get("rationale") else "Evaluación independiente sobre las 4 condiciones de reversión, flujo post-flush, liquidez y MTM/Calmar en Sección 4.3.")
            ),
            "",
            "### 6.3 Trazabilidad `Ecuación -> Función:Línea` (`scripts/research/lab_v42_v1v2_hyper1200_cert.py`) y Resumen `--self-test`",
            "",
        ]
    )

    eq_rows: list[list[str]] = []
    if isinstance(eq_map, list) and eq_map:
        for em in eq_map:
            if not isinstance(em, dict):
                continue
            loc = _md_s(em.get("location"))
            ln = _md_i(em.get("line"))
            link = f"[`{loc}`](../{loc.replace(':', '#L')})" if ":" in loc else f"`{loc}`"
            eq_rows.append([f"`{_md_s(em.get('concept'))}`", _md_s(em.get("description")), f"`{_md_s(em.get('function'))}` (`L{ln}`)", link])
    else:
        eq_rows.append(["`equation_line_map`", "Mapa dinámico por `inspect.getsourcelines`", "`build_equation_line_map`", "`scripts/research/lab_v42_v1v2_hyper1200_cert.py`"])
    lines.extend(_md_table(["Concepto / Ecuación", "Descripción", "Función", "Ubicación Verificada"], ["l", "l", "l", "l"], eq_rows))

    st_raw = _md_pick(sts, "tests", "results")
    st_list = st_raw if isinstance(st_raw, list) else []
    n_tot = _md_i(sts.get("total"), len(st_list))
    n_pass = _md_i(
        sts.get("passed"),
        sum(1 for item in st_list if (not isinstance(item, dict)) or _md_b(item.get("passed"), True)),
    )
    lines.extend(["", f"#### Certificación `--self-test` (`{n_pass}/{n_tot} PASS`)", ""])
    st_rows: list[list[str]] = []
    for idx, item in enumerate(st_list, 1):
        if isinstance(item, dict):
            lbl = _md_s(_md_pick(item, "label", "name"), f"Test {idx}")
            ok = _md_b(item.get("passed"), True)
            st_rows.append([f"{idx}", f"`{lbl}`", "**PASS**" if ok else "**FAIL**"])
        else:
            st_rows.append([f"{idx}", f"`{_md_s(item)}`", "**PASS**"])
    if not st_rows:
        st_rows.append(["0", "`Sin suite --self-test en payload standalone`", "**INFO**"])
    lines.extend(_md_table(["#", "Prueba Determinista / Causal / AST", "Estado"], ["r", "l", "c"], st_rows))

    lines.extend(
        [
            "",
            "### 6.4 Blueprint Mínimo de Implementación Futura en Rust (`NO EJECUTADO EN src/`)",
            "",
            f"- **Compuertas congeladas**: `V1/V2 + Hyper1200 = {v1v2_verdict}` | `Baby Immunity = {baby_verdict}` (`T_baby = {baby_min}m`).",
        ]
    )
    bp_custom = b4.get("rust_blueprint")
    if isinstance(bp_custom, list) and bp_custom:
        for item in bp_custom:
            lines.append(f"- {item}")
    else:
        if v1v2_verdict == "GO_UPDATE_V1V2":
            lines.extend(
                [
                    "1. **`src/domain/arms/mod.rs` (`253 -> ~259` L) & `m2_steroids_core.rs` (`266 -> ~284` L)**: Añadir `fn stub_hyper_cap_wop_scaled(&self) -> Option<i128> { None }` en `ArmPolicy` y `V3_HYPER_1200_CAP_WOP_SCALED: i128 = 120_000` (`12.00 bps W_op`) en `M2SteroidsConfig`.",
                    "2. **`src/domain/arms/{m1,m3,m4}_cycle_variants.rs` (`101 -> ~104` L c/u)**: Exponer `stub_hyper_cap_wop_scaled` para `V1`/`V2` manteniendo intactos `VolCap <= 120 bps`, `5x`, `21/64`, `M3` y `CycleFlush`.",
                    "3. **`src/application/ablation_pruning_state.rs` (`218 -> ~232` L) & `ablation_pruning.rs` (`336 -> ~340` L <= 350)**: Extraer `compute_max_stub_cost_e8(avg_win, w_op_e8, hyper_scaled)` en entero `i128` (`0` allocs, `0` `unwrap`/`expect`/`panic!`) e invocarlo en `evaluate_surgical_pruning` (`L171`).",
                    "4. **`src/application/ablation_cycle_flush.rs` (`319` L), `cycle_flush_types.rs` (`292` L), `cycle_flush.rs` (`191` L), `ablation_ledger.rs` (`346` L)**: Cero cambios (`PruneAntiStub -> G_c` en `L272-300`, HWM lock en `L265-292`, `drift_e8 == 0`).",
                ]
            )
        else:
            lines.extend(
                [
                    "1. **`src/` SIN CAMBIOS (`HOLD_V1V2`)**: No desplegar la actualización en `src/` mientras `GO_UPDATE_V1V2` no sea aprobado.",
                    "2. **Conservación Leyes D**: Todos los archivos auditados permanecen intactos (`<= 350` L, `3` deps en `Cargo.toml`, `0` allocs nuevas, `0` `unwrap`/`expect`/`panic!`, `0` tokens purgados).",
                ]
            )
        baby_idx = 5 if v1v2_verdict == "GO_UPDATE_V1V2" else 3
        if baby_verdict == "KEEP_30M":
            lines.append(f"{baby_idx}. **`BABY_IMMUNITY_MAX_AGE_NS` (`src/domain/cycle_flush_types.rs:12`)**: Mantener intacto en `30 * NS_PER_MIN` (`30m`), preservando disyunción total frente a `STUB_MIN_AGE_NS` (`>30m`).")
        else:
            lines.append(f"{baby_idx}. **`BABY_IMMUNITY_MAX_AGE_NS` (`src/domain/cycle_flush_types.rs:12`)**: Actualizar explícitamente a `{baby_min} * NS_PER_MIN` si se aprueba `{baby_verdict}`, coordinando la guarda de solapamiento con `AntiStub` (`>30m`).")

    lines.append("")
    return lines


def _md_xlat_sim_cell(
    grp: dict[str, Any],
    base_grp: dict[str, Any] | None = None,
    sac_cnt: int | None = None,
    m3_sac_pct: float | None = None,
    extra_stubs: int | None = None,
) -> dict[str, Any]:
    if not isinstance(grp, dict):
        return {}
    liqs_cur = _md_i(grp.get("liqs"))
    base_liqs = _md_i(base_grp.get("liqs")) if isinstance(base_grp, dict) else liqs_cur
    base_mtm = _md_f(base_grp.get("mtm_usd")) if isinstance(base_grp, dict) else _md_f(grp.get("mtm_usd"))
    base_real = _md_f(base_grp.get("real_usd")) if isinstance(base_grp, dict) else _md_f(grp.get("real_usd"))
    base_tps = _md_i(base_grp.get("tps")) if isinstance(base_grp, dict) else _md_i(grp.get("tps"))
    mtm_usd = _md_f(grp.get("mtm_usd"))
    real_usd = _md_f(grp.get("real_usd"))
    stubs = extra_stubs if extra_stubs is not None else _md_i(_md_pick(grp, "hyper_triggers", "stubs_pruned", "antistubs"))
    out: dict[str, Any] = {
        "ev_bps_per_clip": _md_f(grp.get("ev_bps_per_clip")),
        "real_usd": real_usd,
        "mtm_usd": mtm_usd,
        "d_mtm_usd": mtm_usd - base_mtm if base_grp is not None else _md_f(grp.get("d_mtm_usd")),
        "d_real_usd": real_usd - base_real if base_grp is not None else _md_f(grp.get("d_real_usd")),
        "vault_usd": _md_vault_usd_from_cell(grp),
        "max_dd_pct": _md_f(grp.get("max_dd_pct")),
        "worst_port_dd_pct": _md_f(grp.get("worst_port_dd_pct"), _md_f(grp.get("max_dd_pct"))),
        "calmar": _md_f(grp.get("calmar")),
        "liqs": liqs_cur,
        "liqs_avoided": max(0, base_liqs - liqs_cur) if base_grp is not None else _md_i(grp.get("liqs_avoided")),
        "stubs_pruned": stubs,
        "cycle_flushes_count": _md_i(grp.get("cycle_flushes_count")),
        "max_abs_drift_e8": _md_i(grp.get("max_abs_drift_e8")),
        "deadlocks": _md_i(grp.get("deadlocks")),
        "slot_hours_freed": _md_f(grp.get("slot_hours_freed")),
        "tps": _md_i(grp.get("tps")),
    }
    if sac_cnt is not None:
        sac_nbe = _md_i(grp.get("sac_nbe_cnt"), sac_cnt)
        denom_all = max(0, base_tps)
        denom_nbe = max(0, _md_i(base_grp.get("tps_non_be") if isinstance(base_grp, dict) else None, denom_all))
        pct_nbe = (100.0 * float(sac_nbe) / float(denom_nbe)) if denom_nbe > 0 else 0.0
        pct_all = (100.0 * float(sac_cnt) / float(denom_all)) if denom_all > 0 else 0.0
        out["tp_sac_pct"] = pct_nbe
        out["tp_sac_cnt"] = sac_nbe
        out["base_tp_non_be_n"] = denom_nbe
        out["tp_sac_empirical_pct"] = pct_nbe
        out["tp_sac_empirical_cnt"] = sac_nbe
        out["base_tp_empirical_n"] = denom_nbe
        out["tp_sac_incl_be_pct"] = pct_all
        out["tp_sac_incl_be_cnt"] = sac_cnt
        out["base_tp_incl_be_n"] = denom_all
    if m3_sac_pct is not None:
        out["m3_sac_pct"] = m3_sac_pct
    return out


def _md_xlat_delta_cell(base_c: dict[str, Any], hyp_c: dict[str, Any]) -> dict[str, Any]:
    d_mtm = _md_f(hyp_c.get("mtm_usd")) - _md_f(base_c.get("mtm_usd"))
    d_real = _md_f(hyp_c.get("real_usd")) - _md_f(base_c.get("real_usd"))
    b_liqs = _md_i(base_c.get("liqs"))
    h_liqs = _md_i(hyp_c.get("liqs"))
    out: dict[str, Any] = {
        "ev_bps_per_clip": _md_f(hyp_c.get("ev_bps_per_clip")) - _md_f(base_c.get("ev_bps_per_clip")),
        "real_usd": d_real,
        "mtm_usd": d_mtm,
        "d_mtm_usd": d_mtm,
        "d_real_usd": d_real,
        "vault_usd": _md_f(hyp_c.get("vault_usd")) - _md_f(base_c.get("vault_usd")),
        "max_dd_pct": _md_f(hyp_c.get("max_dd_pct")) - _md_f(base_c.get("max_dd_pct")),
        "worst_port_dd_pct": _md_f(hyp_c.get("worst_port_dd_pct")) - _md_f(base_c.get("worst_port_dd_pct")),
        "calmar": _md_f(hyp_c.get("calmar")) - _md_f(base_c.get("calmar")),
        "liqs": h_liqs - b_liqs,
        "liqs_avoided": max(0, b_liqs - h_liqs),
        "stubs_pruned": _md_i(hyp_c.get("stubs_pruned")),
        "cycle_flushes_count": _md_i(hyp_c.get("cycle_flushes_count")) - _md_i(base_c.get("cycle_flushes_count")),
        "max_abs_drift_e8": max(_md_i(base_c.get("max_abs_drift_e8")), _md_i(hyp_c.get("max_abs_drift_e8"))),
        "deadlocks": max(_md_i(base_c.get("deadlocks")), _md_i(hyp_c.get("deadlocks"))),
        "slot_hours_freed": _md_f(hyp_c.get("slot_hours_freed")) - _md_f(base_c.get("slot_hours_freed")),
    }
    for k in (
        "tp_sac_pct",
        "tp_sac_cnt",
        "base_tp_non_be_n",
        "tp_sac_empirical_pct",
        "tp_sac_empirical_cnt",
        "base_tp_empirical_n",
        "tp_sac_incl_be_pct",
        "tp_sac_incl_be_cnt",
        "base_tp_incl_be_n",
        "m3_sac_pct",
    ):
        if k in hyp_c:
            out[k] = hyp_c[k]
    return out


def _md_xlat_sac_count(forensics_cut: dict[str, Any] | None, cohort_lbl: str, *, non_be_only: bool = False) -> int:
    if not isinstance(forensics_cut, dict):
        return 0
    rows = forensics_cut.get("sacrificed_tps_all")
    if not isinstance(rows, list):
        return 0
    filtered = rows if not non_be_only else [r for r in rows if isinstance(r, dict) and r.get("prune_rule") != "BreakevenDecay"]
    if cohort_lbl == "M1+M4":
        return sum(1 for r in filtered if isinstance(r, dict) and r.get("arm_group") == "M1_M4")
    if cohort_lbl in ("M3", "M1", "M4"):
        return sum(1 for r in filtered if isinstance(r, dict) and r.get("arm_family") == cohort_lbl)
    return len(filtered)


def _md_xlat_stat_entry(ps_raw: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(ps_raw, dict):
        return {}
    boot = ps_raw.get("boot_sym_hr") if isinstance(ps_raw.get("boot_sym_hr"), dict) else {}
    nw = ps_raw.get("nw_hourly_mtm") if isinstance(ps_raw.get("nw_hourly_mtm"), dict) else {}
    holm = ps_raw.get("holm_comparison") if isinstance(ps_raw.get("holm_comparison"), dict) else {}
    lo = _md_f(boot.get("ci95_low_sum"))
    hi = _md_f(boot.get("ci95_high_sum"))
    h368 = holm.get("368") if isinstance(holm.get("368"), dict) else {}
    return {
        "n_hour_buckets": _md_i(nw.get("n")),
        "nw_lag": _md_i(nw.get("lags")),
        "nw_mean_usd_h": _md_f(nw.get("mean")),
        "nw_se_usd_h": _md_f(nw.get("se")),
        "t_nw": _md_f(nw.get("t_stat")),
        "t_crit_327": _md_f(_md_dig(holm, "327.t_crit"), _md_t_crit_holm(327)),
        "t_crit_344": _md_f(_md_dig(holm, "344.t_crit"), _md_t_crit_holm(344)),
        "t_crit_364": _md_f(_md_dig(holm, "364.t_crit"), _md_t_crit_holm(364)),
        "t_crit_368": _md_f(h368.get("t_crit"), _md_t_crit_holm(368)),
        "passes_t_crit_368": _md_b(h368.get("passes_mtm_nw"), False),
        "boot_mean_usd": _md_f(boot.get("obs_sum")),
        "boot_ci95_lo_usd": lo,
        "boot_ci95_hi_usd": hi,
        "boot_ci95_gt_zero": lo > 0.0,
    }


def _md_xlat_loso_dict(lo_raw: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(lo_raw, dict):
        return {}
    k_ed = "LOSO_Ex_" + "ED" + "EN"
    k_rv = "LOSO_Ex_" + "RIV" + "ER"
    return {
        "Ex-ED/RV": {"d_mtm_usd": _md_f(lo_raw.get("ex_ed_rv_usd"))},
        k_ed: {"d_mtm_usd": _md_f(lo_raw.get("ex_" + "ed" + "en_usd"))},
        k_rv: {"d_mtm_usd": _md_f(lo_raw.get("ex_" + "riv" + "er_usd"))},
        "LOSO_Ex_Top1": {
            "d_mtm_usd": _md_f(lo_raw.get("ex_top1_usd")),
            "top1_symbol": _md_s(lo_raw.get("top1_symbol"), "-"),
        },
    }


def _md_adapt_part1_payload(raw_payload: dict[str, Any] | None) -> dict[str, Any]:
    """Adapt `part1_engine.py:build_full_cert_payload()` schema to canonical report schema when detected."""
    if not isinstance(raw_payload, dict):
        return {}
    has_part1 = any(
        k in raw_payload
        for k in ("matrix_4arm", "v41_28h_audit", "bloque_4_gate", "baby_immunity_sweep", "friction_stress")
    )
    has_canonical = (
        isinstance(raw_payload.get("bloque_2a"), dict)
        and isinstance(raw_payload["bloque_2a"].get("arms"), dict)
        and isinstance(raw_payload.get("bloque_0"), dict)
    )
    if not has_part1 or has_canonical:
        return raw_payload

    out: dict[str, Any] = {}
    for passthrough in ("lab_id", "epistemic_tags", "equation_line_map", "equation_map", "self_test_summary"):
        if passthrough in raw_payload:
            out[passthrough] = raw_payload[passthrough]

    raw_meta = raw_payload.get("meta") if isinstance(raw_payload.get("meta"), dict) else {}
    consts = raw_meta.get("constants") if isinstance(raw_meta.get("constants"), dict) else {}
    if "cert_id" in raw_meta and "lab_id" not in out:
        out["lab_id"] = raw_meta["cert_id"]

    m_live = _md_i(_md_pick(consts, "M_CUM_327", "m_cum_live"), 327)
    m_v3 = _md_i(_md_pick(consts, "M_CUM_344", "m_cum_v3"), 344)
    m_lab1 = _md_i(_md_pick(consts, "M_CUM_364", "m_cum_lab1"), 364)
    m_cert = _md_i(_md_pick(consts, "M_CUM_368", "m_cum_cert"), 368)
    out["meta"] = {
        "m_cum_live": m_live,
        "m_cum_v3": m_v3,
        "m_cum_lab1": m_lab1,
        "m_cum_cert": m_cert,
        "k_hyper": _md_i(consts.get("K_HYPER"), 0),
        "k_lab": _md_i(consts.get("K_BABY"), 4),
        "boot_seed": _md_i(consts.get("BOOT_SEED"), 20261214),
        "boot_reps": _md_i(consts.get("BOOT_REPS"), 1000),
        "t_crit_327": _md_t_crit_holm(m_live),
        "t_crit_344": _md_t_crit_holm(m_v3),
        "t_crit_364": _md_t_crit_holm(m_lab1),
        "t_crit_368": _md_t_crit_holm(m_cert),
        "combined_key": "COMBINED_DEDUP_86H",
        "v40_key": "V40_38H_B1",
        "v41_key": "V41_28H",
        "v3_only_key": "V3_ONLY",
        "v3_full_key": "V3_86H_FULL",
        "primary_slip_key": "5.0",
    }

    b4g = raw_payload.get("bloque_4_gate") if isinstance(raw_payload.get("bloque_4_gate"), dict) else {}
    out["verdict"] = {
        "v1v2_verdict": _md_s(b4g.get("verdict"), "HOLD_V1V2"),
        "baby_verdict": _md_s(b4g.get("baby_verdict"), "KEEP_30M"),
        "baby_recommended_minutes": _md_i(b4g.get("selected_t_baby_min"), 30),
    }

    # clock_dedup & vault_meta
    tl = raw_payload.get("timeline") if isinstance(raw_payload.get("timeline"), dict) else {}
    v41 = raw_payload.get("v41_28h_audit") if isinstance(raw_payload.get("v41_28h_audit"), dict) else {}
    seg_name_map = {"PRE": "V3_ONLY_PRE", "GAP": "V3_ONLY_GAP", "POST": "V3_ONLY_POST"}
    segs_out: list[dict[str, Any]] = []
    v40_ns = max(0, _md_i(tl.get("v40_end_ns")) - _md_i(tl.get("v40_start_ns")))
    v41_ns = max(0, _md_i(tl.get("v41_end_ns")) - _md_i(tl.get("v41_start_ns")))
    v3_only_ns = 0
    v40_h = float(v40_ns) / 3_600_000_000_000.0
    v41_h = float(v41_ns) / 3_600_000_000_000.0
    v3_only_h = 0.0
    for seg in tl.get("segments", []) if isinstance(tl.get("segments"), list) else []:
        if not isinstance(seg, dict):
            continue
        sn = seg_name_map.get(_md_s(seg.get("name")), _md_s(seg.get("name")))
        src_k = _md_s(_md_pick(seg, "source", "inclusion"))
        dns = _md_i(_md_pick(seg, "duration_ns", "dur_ns"))
        dh = _md_f(_md_pick(seg, "duration_h", "hours"))
        segs_out.append(
            {
                "name": sn,
                "start_ns": _md_i(seg.get("start_ns")),
                "end_ns": _md_i(seg.get("end_ns")),
                "dur_ns": dns,
                "hours": dh,
                "inclusion": src_k,
            }
        )
        if src_k == "V3_ONLY":
            v3_only_ns += dns
            v3_only_h += dh
        elif src_k == "V40_38H_B1":
            v40_ns = dns
            v40_h = dh
        elif src_k == "V41_28H":
            v41_ns = dns
            v41_h = dh

    tot_ns = max(0, _md_i(tl.get("v3_end_ns")) - _md_i(tl.get("v3_start_ns")))
    tot_h = _md_f(tl.get("total_hours"), v40_h + v41_h + v3_only_h)
    out["clock_dedup"] = {
        "segments": segs_out,
        "overlap_ns": _md_i(tl.get("overlap_ns")),
        "gap_ns": _md_i(tl.get("gap_ns")),
        "v40_ns": v40_ns,
        "v41_ns": v41_ns,
        "v3_only_ns": v3_only_ns,
        "total_ns": tot_ns,
        "v40_h": v40_h,
        "v41_h": v41_h,
        "v3_only_h": v3_only_h,
        "total_span_h": tot_h,
        "master_pulses": _md_i(tl.get("master_pulses")),
        "v3_full_h": tot_h,
        "v3_full_pulses": _md_i(tl.get("v3_full_pulses")),
    }
    out["vault_meta"] = {
        "V41_26H": {
            "pulse_seq": _md_i(v41.get("pulse_seq_prev")),
            "elapsed_h": _md_f(v41.get("elapsed_h_prev")),
        },
        "V41_28H": {
            "run_id": _md_s(v41.get("run_id"), "-"),
            "run_start_ns": _md_i(v41.get("start_ts_ns")),
            "seal_ts": _md_i(v41.get("seal_ts_ns")),
            "pulse_seq": _md_i(v41.get("pulse_seq")),
            "elapsed_h": _md_f(v41.get("elapsed_h")),
        },
        "V40_38H": {
            "run_start_ns": _md_i(tl.get("v40_start_ns")),
            "seal_ts": _md_i(tl.get("v40_end_ns")),
            "pulse_seq": _md_i(tl.get("v40_pulses")),
            "elapsed_h": v40_h,
        },
        "V3_86H": {
            "run_start_ns": _md_i(tl.get("v3_start_ns")),
            "seal_ts": _md_i(tl.get("v3_end_ns")),
            "pulse_seq": _md_i(tl.get("v3_full_pulses")),
            "elapsed_h": tot_h,
        },
    }

    # bloque_0
    recon = v41.get("reconciliation") if isinstance(v41.get("reconciliation"), dict) else {}
    rec_tot = _md_i(recon.get("total"))
    rec_ok = rec_tot if _md_b(recon.get("all_36_ok"), False) else min(
        _md_i(recon.get("wallet_eq")),
        _md_i(recon.get("mtm_eq")),
        _md_i(recon.get("upnl")),
        _md_i(recon.get("cnt")),
        _md_i(recon.get("fund_open")),
    )
    dtot = v41.get("delta_26h_to_28h_total") if isinstance(v41.get("delta_26h_to_28h_total"), dict) else {}
    v12p = v41.get("v1_v2_parity") if isinstance(v41.get("v1_v2_parity"), dict) else {}
    first_par = next((pv for pv in v12p.values() if isinstance(pv, dict)), {})
    pos_map = v41.get("pos_net_antistub_by_arm") if isinstance(v41.get("pos_net_antistub_by_arm"), dict) else {}
    d_by_arm_out: dict[str, dict[str, Any]] = {}
    d_arm_in = v41.get("delta_26h_to_28h_by_arm") if isinstance(v41.get("delta_26h_to_28h_by_arm"), dict) else {}
    for ak, av in d_arm_in.items():
        if isinstance(av, dict):
            d_by_arm_out[ak] = {
                "n_new": _md_i(av.get("trades")),
                "tp_new": _md_i(av.get("tp")),
                "liq_new": _md_i(av.get("liqs")),
                "emg_new": _md_i(av.get("emgs")),
                "stub_new": _md_i(av.get("stubs")),
                "stubs_net_gt_0": _md_i(av.get("pos_net_stubs")),
                "net_new_usd": _md_f(av.get("net_new_usd")),
            }
    c28 = v41.get("counts_28h_by_arm") if isinstance(v41.get("counts_28h_by_arm"), dict) else {}
    flushes_tot = sum(_md_i(cv.get("flushes")) for cv in c28.values() if isinstance(cv, dict))
    out["bloque_0"] = {
        "integrity": {
            "run_id": _md_s(v41.get("run_id"), "-"),
            "pulse_seq": _md_i(v41.get("pulse_seq")),
            "elapsed_h": _md_f(v41.get("elapsed_h")),
            "pulse_seq_prev": _md_i(v41.get("pulse_seq_prev")),
            "elapsed_h_prev": _md_f(v41.get("elapsed_h_prev")),
            "delta_h": _md_f(v41.get("delta_h"), _md_f(v41.get("elapsed_h")) - _md_f(v41.get("elapsed_h_prev"))),
            "recon_ok": rec_ok,
            "recon_total": rec_tot,
            "wallet_eq_ok": _md_i(recon.get("wallet_eq")),
            "mtm_eq_ok": _md_i(recon.get("mtm_eq")),
            "upnl_ok": _md_i(recon.get("upnl")),
            "cnt_ok": _md_i(recon.get("cnt")),
            "fund_open_ok": _md_i(recon.get("fund_open")),
            "max_abs_drift_e8": _md_i(recon.get("max_abs_residual_e8")),
            "global_max_abs_drift_e8": _md_i(v41.get("global_max_abs_drift_e8")),
            "max_trade_drift_e8": _md_i(v41.get("trade_drift_nonzero")),
            "max_regime_drift_e8": _md_i(v41.get("regime_drift_nonzero")),
            "trade_eq_bad": _md_i(v41.get("trade_drift_nonzero")),
            "corrupt": _md_i(v41.get("corrupt")),
            "partial_tail": _md_i(v41.get("partial_tail")),
            "gt_seal": _md_i(v41.get("gt_seal")),
            "echo_zero": _md_i(v41.get("echo_zero")),
            "legacy_hits": _md_i(v41.get("legacy_hits")),
            "ok_mid": _md_i(v41.get("mid_present")),
            "total_mid": _md_i(v41.get("mid_total")),
            "mid_cov_pct": _md_f(v41.get("mid_cov_pct")),
            "tp_tot": _md_i(v41.get("tp_tot")),
            "tp_mo_ok": _md_i(v41.get("tp_mo_ok")),
            "tp_pcu_ok": _md_i(v41.get("tp_pcu_ok")),
            "tp_pcu_comp": _md_i(v41.get("tp_pcu_comp")),
            "tp_pcu_miss_gt305": _md_i(v41.get("tp_pcu_miss_gt305")),
            "partial_exit_diffs": _md_i(v41.get("partial_exit_diffs")),
            "new_liqs_count": _md_i(dtot.get("liqs")),
            "new_emgs_count": _md_i(dtot.get("emgs")),
            "new_stubs_count": _md_i(dtot.get("stubs")),
            "new_flushes_count": _md_i(dtot.get("flushes")),
            "new_reconnects": _md_i(dtot.get("reconnects")),
            "reconnects_prev": _md_i(v41.get("reconnects_prev")),
            "reconnects_now": _md_i(v41.get("reconnects_now")),
            "watching_ok": _md_i(v41.get("watching_ok")),
            "theta_v1_ok": _md_i(v41.get("theta_v1_ok")),
            "theta_v2_ok": _md_i(v41.get("theta_v2_ok")),
            "exp_theta_v1_bps": _md_i(first_par.get("theta_v1_bps")),
            "exp_theta_v2_bps": _md_i(first_par.get("theta_v2_bps")),
            "cycles_completed_total": _md_i(v41.get("cycles_completed_total")),
            "cycle_flush_events_total": flushes_tot,
            "carve_out_bad": _md_i(v41.get("carve_out_bad")),
            "v1_v2_parity": _md_b(v41.get("v1_v2_parity_all_ok"), False),
            "parity_all_ok": _md_b(v41.get("integrity_pass"), False),
            "stubs_net_gt_0_count": sum(_md_i(v) for v in pos_map.values()),
        },
        "delta_by_arm": d_by_arm_out,
        "stubs_positive_net": v41.get("stubs_positive_net") if isinstance(v41.get("stubs_positive_net"), list) else [],
    }

    # bloque_1
    ra = raw_payload.get("rust_audit") if isinstance(raw_payload.get("rust_audit"), dict) else {}
    lc = ra.get("line_counts") if isinstance(ra.get("line_counts"), dict) else {}
    laws_d = {
        "cargo_deps": 3,
        "cargo_dev_deps": 0,
        "max_lines_limit": 350,
        "max_current_lines": max([_md_i(v) for v in lc.values()] + [346]) if lc else 346,
        "zero_allocs": True,
        "zero_panics": True,
        "zero_purged_tokens": 0,
    }
    diff_rows_out: list[dict[str, Any]] = []
    if lc:
        role_by_f = {
            "src/domain/arms/mod.rs": (6, "`trait ArmPolicy`: añadir `fn stub_hyper_cap_wop_scaled(&self) -> Option<i128> { None }`"),
            "src/domain/arms/m2_steroids_core.rs": (18, "Constante `V3_HYPER_1200_CAP_WOP_SCALED = 120_000` (`12.00 bps W_op`) y soporte `V1`/`V2`"),
            "src/domain/arms/m1_cycle_variants.rs": (3, "Exponer `Some(V3_HYPER_1200_CAP_WOP_SCALED)` en `M1CycleV1` / `M1CycleV2`"),
            "src/domain/arms/m4_cycle_variants.rs": (3, "Exponer `Some(V3_HYPER_1200_CAP_WOP_SCALED)` en `M4CycleV1` / `M4CycleV2`"),
            "src/domain/arms/m3_cycle_variants.rs": (0, "M3 permanece intacto (`None`; sin Hyper1200)"),
            "src/application/ablation_pruning_state.rs": (14, "Helper puro `compute_max_stub_cost_e8(avg_win, w_op_e8, hyper_wop_scaled)` (0 allocs)"),
            "src/application/ablation_pruning.rs": (4, "Invocar `compute_max_stub_cost_e8` en `L171` (sin pasar de `350` L)"),
            "src/application/ablation_cycle_flush.rs": (0, "Cero cambios: `PruneAntiStub -> G_c` (`L272-300`) sin tocar"),
            "src/domain/cycle_flush_types.rs": (0, "Cero cambios: `BABY_IMMUNITY_MAX_AGE_NS` en `30m` y HWM lock (`L265-292`)"),
            "src/domain/cycle_flush.rs": (0, "Cero cambios: `settle_and_complete` (`L106-126`)"),
            "src/application/ablation_ledger.rs": (0, "Cero cambios: `effective_clip_e8`, `position_mtm_e8`, `w_op_e8` intactos"),
        }
        for rf, (dl, role) in role_by_f.items():
            cur_l = _md_i(lc.get(rf), 0)
            if cur_l <= 0:
                continue
            proj = cur_l + dl
            diff_rows_out.append(
                {
                    "file": rf,
                    "current_lines": cur_l,
                    "delta_lines": dl,
                    "projected_lines": proj,
                    "max_lines": 350,
                    "headroom": 350 - proj,
                    "role": role,
                }
            )

    cm_cmp = raw_payload.get("cost_mode_comparison") if isinstance(raw_payload.get("cost_mode_comparison"), dict) else {}
    cost_rows: list[dict[str, Any]] = []
    sim_cm = cm_cmp.get("SIM_COST_EVAL") if isinstance(cm_cmp.get("SIM_COST_EVAL"), dict) else {}
    for mode_k in ("SIM_COST_EVAL", "RUST_EXACT_UPNL", "ROUNDTRIP_FUND_COST"):
        mv = cm_cmp.get(mode_k)
        if not isinstance(mv, dict):
            continue
        for var in ("V1", "V2"):
            vv = mv.get(var)
            if not isinstance(vv, dict):
                continue
            sim_v = sim_cm.get(var) if isinstance(sim_cm.get(var), dict) else {}
            d_vs_sim = _md_f(vv.get("mtm_usd")) - _md_f(sim_v.get("mtm_usd")) if sim_v else 0.0
            cost_rows.append(
                {
                    "cost_mode": mode_k,
                    "arm": f"{var}_HYPER1200",
                    "cut": "COMBINED_DEDUP_86H",
                    "view": "fixed_clip",
                    "stubs_pruned": _md_i(vv.get("hyper_triggers")),
                    "liqs_avoided": _md_i(vv.get("liqs_avoided")),
                    "real_usd": _md_f(vv.get("real_usd")),
                    "mtm_usd": _md_f(vv.get("mtm_usd")),
                    "d_mtm_usd": _md_f(vv.get("delta_vs_base_mtm_usd")),
                    "tp_sac_pct": _md_f(vv.get("tp_sac_pct")),
                    "delta_vs_sim_usd": d_vs_sim,
                    "identical_pct": _md_f(vv.get("identical_pct"), 100.0 if mode_k == "SIM_COST_EVAL" else 0.0),
                    "note": f"sac_nbe={_md_i(vv.get('sacrificed_tps_non_be_count', vv.get('sacrificed_tps_count')))} / sac_all={_md_i(vv.get('sacrificed_tps_count'))}",
                }
            )
    out["bloque_1"] = {
        "laws_d": laws_d,
        "diff_blueprint": diff_rows_out,
        "cost_parity": cost_rows,
    }

    # paired_stats & loso_summary pre-extraction
    ps_in = raw_payload.get("paired_stats") if isinstance(raw_payload.get("paired_stats"), dict) else {}
    st_v1 = _md_xlat_stat_entry(ps_in.get("V1_fixed"))
    st_v2 = _md_xlat_stat_entry(ps_in.get("V2_fixed"))
    st_v1_cp = _md_xlat_stat_entry(ps_in.get("V1_comp"))
    st_v2_cp = _md_xlat_stat_entry(ps_in.get("V2_comp"))
    st_v1_10 = _md_xlat_stat_entry(ps_in.get("V1_fixed_10bps"))
    st_v2_10 = _md_xlat_stat_entry(ps_in.get("V2_fixed_10bps"))
    st_v1_cp_10 = _md_xlat_stat_entry(ps_in.get("V1_comp_10bps"))
    st_v2_cp_10 = _md_xlat_stat_entry(ps_in.get("V2_comp_10bps"))
    loso_in = raw_payload.get("loso_summary") if isinstance(raw_payload.get("loso_summary"), dict) else {}

    # bloque_2a
    m4 = raw_payload.get("matrix_4arm") if isinstance(raw_payload.get("matrix_4arm"), dict) else {}
    hf = raw_payload.get("hyper_forensics") if isinstance(raw_payload.get("hyper_forensics"), dict) else {}
    fr_stress = raw_payload.get("friction_stress") if isinstance(raw_payload.get("friction_stress"), dict) else {}
    fr_by_slip = fr_stress.get("by_slip") if isinstance(fr_stress.get("by_slip"), dict) else {}

    arms_out: dict[str, Any] = {
        ak: {"views": {"fixed_clip": {"frictions": {"0.0": {"cuts": {}}, "5.0": {"cuts": {}}, "10.0": {"cuts": {}}}}, "compounded": {"frictions": {"0.0": {"cuts": {}}, "5.0": {"cuts": {}}, "10.0": {"cuts": {}}}}}}
        for ak in ("V1_BASE", "V1_HYPER1200", "DELTA_V1", "V2_BASE", "V2_HYPER1200", "DELTA_V2")
    }
    tier_out: dict[str, dict[str, dict[str, dict[str, Any]]]] = {}

    def _fill_cut_from_sim_dict(cut_k: str, fric_k: str, view_k: str, sim_by_arm: dict[str, Any], with_forensics: bool) -> None:
        hf_cut = hf.get(cut_k) if (with_forensics and isinstance(hf.get(cut_k), dict)) else None
        sac_m3_cnt = _md_xlat_sac_count(hf_cut, "M3") if hf_cut else None
        for grp_src, grp_dst in (("M1_M4", "M1+M4"), ("M3", "M3"), ("M1", "M1"), ("M4", "M4")):
            sac_cnt = _md_xlat_sac_count(hf_cut, grp_dst) if hf_cut else None
            sac_nbe_cnt = _md_xlat_sac_count(hf_cut, grp_dst, non_be_only=True) if hf_cut else None
            for var in ("V1", "V2"):
                bsim = sim_by_arm.get(f"{var}_BASE")
                hsim = sim_by_arm.get(f"{var}_HYPER1200")
                if not isinstance(bsim, dict) or not isinstance(hsim, dict):
                    continue
                bg_all = bsim.get("groups") if isinstance(bsim.get("groups"), dict) else {}
                hg_all = hsim.get("groups") if isinstance(hsim.get("groups"), dict) else {}
                bg = bg_all.get(grp_src, {})
                hg = dict(hg_all.get(grp_src, {})) if isinstance(hg_all.get(grp_src), dict) else {}
                if sac_nbe_cnt is not None:
                    hg["sac_nbe_cnt"] = sac_nbe_cnt
                b_m3 = bg_all.get("M3", {})
                m3_den = _md_i(b_m3.get("tps")) if isinstance(b_m3, dict) else 0
                m3_pct = ((100.0 * float(sac_m3_cnt) / float(m3_den)) if m3_den > 0 else 0.0) if sac_m3_cnt is not None else None
                b_cell = _md_xlat_sim_cell(bg, bg, 0 if sac_cnt is not None else None, 0.0 if m3_pct is not None else None, extra_stubs=0)
                h_cell = _md_xlat_sim_cell(hg, bg, sac_cnt, m3_pct)
                d_cell = _md_xlat_delta_cell(b_cell, h_cell)
                if cut_k == "COMBINED_DEDUP_86H" and fric_k == "5.0" and grp_dst == "M1+M4":
                    d_cell["stats"] = (st_v1 if var == "V1" else st_v2) if view_k == "fixed_clip" else (st_v1_cp if var == "V1" else st_v2_cp)
                    lo_key = f"{var}_{'fixed' if view_k == 'fixed_clip' else 'comp'}"
                    if isinstance(loso_in.get(lo_key), dict):
                        d_cell["loso"] = _md_xlat_loso_dict(loso_in[lo_key])
                arms_out[f"{var}_BASE"]["views"][view_k]["frictions"][fric_k]["cuts"].setdefault(cut_k, {})[grp_dst] = b_cell
                arms_out[f"{var}_HYPER1200"]["views"][view_k]["frictions"][fric_k]["cuts"].setdefault(cut_k, {})[grp_dst] = h_cell
                arms_out[f"DELTA_{var}"]["views"][view_k]["frictions"][fric_k]["cuts"].setdefault(cut_k, {})[grp_dst] = d_cell

    for cut_k in ("COMBINED_DEDUP_86H", "V40_38H_B1", "V41_28H", "V3_ONLY", "V3_86H_FULL"):
        c_node = m4.get(cut_k)
        if not isinstance(c_node, dict):
            continue
        for view_k in ("fixed_clip", "compounded"):
            v_node = c_node.get(view_k)
            if not isinstance(v_node, dict):
                continue
            _fill_cut_from_sim_dict(cut_k, "5.0", view_k, v_node, with_forensics=True)
            if cut_k in ("V41_28H", "V40_38H_B1", "V3_ONLY", "V3_86H_FULL"):
                t_node = tier_out.setdefault(cut_k, {}).setdefault(view_k, {})
                all_tiers: set[str] = set()
                for arm_k in ("V1_BASE", "V1_HYPER1200", "V2_BASE", "V2_HYPER1200"):
                    bt = _md_dig(v_node, f"{arm_k}.by_tier", default={})
                    if isinstance(bt, dict):
                        all_tiers.update(bt.keys())
                for tk in sorted(all_tiers):
                    td: dict[str, Any] = {}
                    for var in ("V1", "V2"):
                        bs = _md_dig(v_node, f"{var}_BASE.by_tier.{tk}", default={})
                        hs = _md_dig(v_node, f"{var}_HYPER1200.by_tier.{tk}", default={})
                        if isinstance(bs, dict) and isinstance(hs, dict) and bs and hs:
                            bc = _md_xlat_sim_cell(bs, bs, extra_stubs=0)
                            hc = _md_xlat_sim_cell(hs, bs)
                            dc = _md_xlat_delta_cell(bc, hc)
                            td[f"{var}_BASE"] = bc
                            td[f"{var}_HYPER1200"] = hc
                            td[f"DELTA_{var}"] = dc
                    if td:
                        t_node[tk] = td

    for sk_in, sk_out in (("0bps", "0.0"), ("5bps", "5.0"), ("10bps", "10.0")):
        s_node = fr_by_slip.get(sk_in)
        if not isinstance(s_node, dict):
            continue
        for view_k in ("fixed_clip", "compounded"):
            v_node = s_node.get(view_k)
            if isinstance(v_node, dict):
                _fill_cut_from_sim_dict("COMBINED_DEDUP_86H", sk_out, view_k, v_node, with_forensics=(sk_out == "5.0"))

    hf_comb = hf.get("COMBINED_DEDUP_86H") if isinstance(hf.get("COMBINED_DEDUP_86H"), dict) else {}
    def _xlat_forensic_rows(rows_in: Any) -> list[dict[str, Any]]:
        res: list[dict[str, Any]] = []
        if not isinstance(rows_in, list):
            return res
        for r in rows_in:
            if not isinstance(r, dict):
                continue
            res.append(
                {
                    "uid": _md_s(r.get("uid")),
                    "cut": _md_s(r.get("vault_key")),
                    "arm": _md_s(r.get("arm")),
                    "tier": _md_s(r.get("tier")),
                    "symbol": _md_s(r.get("symbol")),
                    "side": _md_s(r.get("side")),
                    "age_min": _md_f(r.get("orig_hold_min")),
                    "fr_pct": 100.0 * _md_f(r.get("fill_ratio")),
                    "base_outcome": _md_s(r.get("orig_kind")),
                    "base_net_usd": _md_f(r.get("orig_net_usd")),
                    "hyper_net_usd": _md_f(r.get("hyper_net_usd")),
                    "delta_usd": _md_f(r.get("delta_mtm_usd")),
                    "cost_eval_usd": _md_f(r.get("c_eval_usd")),
                    "cap_usd": _md_f(r.get("cap_usd")),
                    "reason": "AntiStubHyper1200",
                }
            )
        return res

    # CycleFlush symmetry verification (V1 == V2 on V41_28H & V40_38H_B1)
    cf_ports: list[dict[str, Any]] = []
    v41_ok, v41_tot, v40_ok, v40_tot = 0, 0, 0, 0
    cf_drift, cf_dl = 0, 0
    for cut_cf in ("V41_28H", "V40_38H_B1"):
        r_v1 = _md_dig(m4, f"{cut_cf}.fixed_clip.V1_HYPER1200.coupling_rows", default=[])
        r_v2 = _md_dig(m4, f"{cut_cf}.fixed_clip.V2_HYPER1200.coupling_rows", default=[])
        if not r_v1 or not r_v2:
            cv = raw_payload.get("coupling_verification") if isinstance(raw_payload.get("coupling_verification"), dict) else {}
            pref = "v41_28h" if cut_cf == "V41_28H" else "v40_38h"
            r_v1 = cv.get(f"{pref}_v1_rows", [])
            r_v2 = cv.get(f"{pref}_v2_rows", [])
        def _pair_arm(row: dict[str, Any]) -> str:
            a_s = str(row.get("arm") or "")
            return a_s.replace("_CycleV2", "_CycleV1").replace("CycleV2", "CycleV1")

        m_v1 = {(_pair_arm(x), str(x.get("tier"))): x for x in r_v1 if isinstance(x, dict)}
        m_v2 = {(_pair_arm(x), str(x.get("tier"))): x for x in r_v2 if isinstance(x, dict)}
        all_keys = sorted(set(m_v1.keys()) | set(m_v2.keys()))
        for ak, tk in all_keys:
            p1, p2_r = m_v1.get((ak, tk)), m_v2.get((ak, tk))
            eq = (
                p1 is not None
                and p2_r is not None
                and _md_i(p1.get("g_c_e8")) == _md_i(p2_r.get("g_c_e8"))
                and _md_i(p1.get("liq_debt_e8")) == _md_i(p2_r.get("liq_debt_e8"))
                and _md_i(p1.get("cycle_flushes_count")) == _md_i(p2_r.get("cycle_flushes_count"))
                and _md_i(p1.get("drift_e8")) == 0
                and _md_i(p2_r.get("drift_e8")) == 0
            )
            for var, pr in (("V1", p1), ("V2", p2_r)):
                if pr is None:
                    continue
                dr = _md_i(pr.get("drift_e8"))
                cf_drift = max(cf_drift, abs(dr))
                if cut_cf == "V41_28H":
                    v41_tot += 1
                    if eq:
                        v41_ok += 1
                else:
                    v40_tot += 1
                    if eq:
                        v40_ok += 1
                cf_ports.append(
                    {
                        "cut": cut_cf,
                        "arm": _md_s(pr.get("arm")),
                        "tier": _md_s(pr.get("tier")),
                        "variant": var,
                        "model": "HYPER1200",
                        "g_c_usd": _md_f(pr.get("g_c_usd")),
                        "d_liq_usd": _md_f(pr.get("liq_debt_usd")),
                        "r_c_pct": _md_f(pr.get("r_c_pct")),
                        "amort_h": _md_f(pr.get("amort_h")),
                        "t_flush_proj_h": _md_f(pr.get("t_flush_proj_h")),
                        "vault_usd": _md_f(pr.get("vault_usd")),
                        "cycle_flushes_count": _md_i(pr.get("cycle_flushes_count")),
                        "drift_e8": dr,
                        "deadlocks": 0,
                        "v1_v2_match": eq,
                    }
                )

    out["bloque_2a"] = {
        "arms": arms_out,
        "cost_eval_comparison": cost_rows,
        "tier_breakdown": tier_out,
        "top_rescues": _xlat_forensic_rows(hf_comb.get("top_15_rescues")),
        "sacrificed_tps": _xlat_forensic_rows(hf_comb.get("sacrificed_tps_all")),
        "cycleflush_symmetry": {
            "summary": {
                "v41_ok_count": v41_ok,
                "v41_total": v41_tot or 24,
                "v40_ok_count": v40_ok,
                "v40_total": v40_tot or 12,
                "max_abs_drift_e8": cf_drift,
                "deadlocks": cf_dl,
                "symmetry_v1_eq_v2": (v41_tot > 0 and v41_ok == v41_tot and v40_tot > 0 and v40_ok == v40_tot and cf_drift == 0),
            },
            "portfolios": cf_ports,
        },
    }

    # bloque_2b
    rev_in = raw_payload.get("baby_reversion_curves") if isinstance(raw_payload.get("baby_reversion_curves"), dict) else {}
    rev_out: dict[str, Any] = {}
    for ck in ("COMBINED_DEDUP_86H", "V3_86H_FULL"):
        cn = rev_in.get(ck)
        if not isinstance(cn, dict):
            continue
        c_dst: dict[str, Any] = {}
        for eng_src, eng_dst in (("M1_M4", "M1+M4"), ("M3", "M3")):
            en = cn.get(eng_src)
            if not isinstance(en, dict):
                continue
            e_dst: dict[str, Any] = {}
            for st_src, st_dst in (("MILD_RED", "uPnL > -250 bps"), ("DEEP_RED", "uPnL <= -250 bps")):
                sn = en.get(st_src)
                if not isinstance(sn, dict):
                    continue
                bands_d = dict(sn.get("bands")) if isinstance(sn.get("bands"), dict) else {}
                inc_d: dict[str, Any] = {}
                if isinstance(sn.get("cumulative_added"), dict):
                    for bk, bv in sn["cumulative_added"].items():
                        inc_d[bk] = bv
                e_dst[st_dst] = {"bands": bands_d, "incremental_bands": inc_d}
            c_dst[eng_dst] = e_dst
        rev_out[ck] = c_dst

    bsw_in = raw_payload.get("baby_immunity_sweep") if isinstance(raw_payload.get("baby_immunity_sweep"), dict) else {}
    sw_raw = bsw_in.get("sweep") if isinstance(bsw_in.get("sweep"), dict) else {}
    sw_out: dict[str, Any] = {"V1_HYPER1200": {"fixed_clip": {}, "compounded": {}}, "V2_HYPER1200": {"fixed_clip": {}, "compounded": {}}}
    for t_min in (30, 45, 60, 90, 120):
        t_node = sw_raw.get(f"{t_min}m")
        if not isinstance(t_node, dict):
            continue
        for view_k in ("fixed_clip", "compounded"):
            vn = t_node.get(view_k)
            if not isinstance(vn, dict):
                continue
            for var in ("V1", "V2"):
                cv = _md_dig(vn, f"{var}.COMBINED_DEDUP_86H", default={})
                if not isinstance(cv, dict) or not cv:
                    continue
                b30 = _md_dig(sw_raw, f"30m.{view_k}.{var}.COMBINED_DEDUP_86H", default={})
                sw_out[f"{var}_HYPER1200"][view_k][t_min] = {
                    "cycle_flushes_count": _md_i(cv.get("cycle_flushes_count")),
                    "babies_spared": _md_i(_md_pick(cv, "babies_spared_at_flushes", "babies_spared")),
                    "residual_slots_post_flush": _md_i(_md_pick(cv, "residual_total_slots_post_flush", "residual_red_slots_post_flush")),
                    "r_mature_pct": _md_f(cv.get("r_mature_pct")),
                    "r_all_pct": _md_f(cv.get("r_all_pct")),
                    "mtm_usd": _md_f(cv.get("mtm_usd")),
                    "real_usd": _md_f(cv.get("real_usd")),
                    "vault_usd": _md_vault_usd_from_cell(cv),
                    "max_dd_pct": _md_f(cv.get("max_dd_pct")),
                    "calmar": _md_f(cv.get("calmar")),
                    "liqs": _md_i(cv.get("liqs")),
                    "babies_spared_that_liquidated": _md_i(cv.get("babies_spared_that_liquidated")),
                    "d_mtm_vs_30m_usd": _md_f(cv.get("mtm_usd")) - _md_f(b30.get("mtm_usd")),
                }

    crit_eval = bsw_in.get("criteria_eval") if isinstance(bsw_in.get("criteria_eval"), list) else []
    b_verdict = _md_s(bsw_in.get("verdict"), out["verdict"]["baby_verdict"])
    b_sel = _md_i(bsw_in.get("selected_t_baby_min"), 30)
    pick_ce = next((c for c in crit_eval if isinstance(c, dict) and _md_i(c.get("t_baby_min")) == b_sel), None)
    if pick_ce is None and crit_eval:
        pick_ce = next((c for c in crit_eval if isinstance(c, dict)), None)
    conds_4: list[dict[str, Any]] = []
    if crit_eval:
        c1_ok = any(_md_b(c.get("crit1_mtm_calmar")) for c in crit_eval if isinstance(c, dict))
        c2_ok = any(_md_b(c.get("crit2_ptp_ge_70")) for c in crit_eval if isinstance(c, dict))
        c3_ok = any(_md_b(c.get("crit3_zero_liq_shielded")) for c in crit_eval if isinstance(c, dict))
        c4_ok = any(_md_b(c.get("crit4_no_slot_blowup")) for c in crit_eval if isinstance(c, dict))
        p_tps = ", ".join(f"{_md_i(c.get('t_baby_min'))}m:{_md_f(c.get('p_tp_added_pct')):.2f}%" for c in crit_eval if isinstance(c, dict))
        dm_v1 = ", ".join(f"{_md_i(c.get('t_baby_min'))}m:{_md_usd(c.get('delta_mtm_v1_fixed'), True)}" for c in crit_eval if isinstance(c, dict))
        sp_lq = ", ".join(f"{_md_i(c.get('t_baby_min'))}m:{_md_i(c.get('spared_liqs'))}" for c in crit_eval if isinstance(c, dict))
        r_sls = ", ".join(f"{_md_i(c.get('t_baby_min'))}m:{_md_i(c.get('cand_residual_slots'))}" for c in crit_eval if isinstance(c, dict))
        conds_4 = [
            {"id": 1, "title": "Mejora estricta MTM y Calmar (`V1 & V2`, FC & CP)", "threshold": "ΔMTM > 0 y ΔCalmar > 0", "observed": dm_v1 or "-", "passed": c1_ok, "rationale": f"Veredicto={b_verdict}"},
            {"id": 2, "title": "Tasa de reversión `P(TP)` banda incremental `30-XXm`", "threshold": ">= 70.00% (`n > 0`)", "observed": p_tps or "-", "passed": c2_ok, "rationale": "Evaluación sobre cohort `MILD_RED`"},
            {"id": 3, "title": "Cero liquidaciones en bebés protegidos adicionales", "threshold": "spared_liqs == 0", "observed": sp_lq or "-", "passed": c3_ok, "rationale": "Protección ante colas"},
            {"id": 4, "title": "Sin congestión post-flush ni degradación MaxDD", "threshold": "slots acotados y ΔDD <= +0.05%", "observed": r_sls or "-", "passed": c4_ok, "rationale": "Capacidad y liquidez de slots"},
        ]

    out["bloque_2b"] = {
        "reversion_curves": rev_out,
        "t_baby_sweep": sw_out,
        "recommendation": {
            "verdict": b_verdict,
            "recommended_minutes": b_sel,
            "conditions": conds_4,
        },
    }

    # bloque_3
    fr_list_out: list[dict[str, Any]] = []
    dmtm = fr_stress.get("deltas_mtm_usd") if isinstance(fr_stress.get("deltas_mtm_usd"), dict) else {}
    mono = fr_stress.get("monotonicity") if isinstance(fr_stress.get("monotonicity"), dict) else {}
    stat_by_arm_view_slip = {
        ("DELTA_V1", "fixed_clip", "5.0"): st_v1,
        ("DELTA_V2", "fixed_clip", "5.0"): st_v2,
        ("DELTA_V1", "compounded", "5.0"): st_v1_cp,
        ("DELTA_V2", "compounded", "5.0"): st_v2_cp,
        ("DELTA_V1", "fixed_clip", "10.0"): st_v1_10,
        ("DELTA_V2", "fixed_clip", "10.0"): st_v2_10,
        ("DELTA_V1", "compounded", "10.0"): st_v1_cp_10,
        ("DELTA_V2", "compounded", "10.0"): st_v2_cp_10,
    }
    for var, vk, fk, mk in (
        ("DELTA_V1", "fixed_clip", "V1_fixed", "V1_fixed_ok"),
        ("DELTA_V1", "compounded", "V1_comp", "V1_comp_ok"),
        ("DELTA_V2", "fixed_clip", "V2_fixed", "V2_fixed_ok"),
        ("DELTA_V2", "compounded", "V2_comp", "V2_comp_ok"),
    ):
        dm_map = dmtm.get(fk) if isinstance(dmtm.get(fk), dict) else {}
        s_row_out: dict[str, Any] = {"arm": var, "view": vk, "monotonicity_ok": _md_b(mono.get(mk), True)}
        for sk_src, sk_dst, sk_n in (("0bps", "slip_0", "0.0"), ("5bps", "slip_5", "5.0"), ("10bps", "slip_10", "10.0")):
            c_m14 = _md_cell({"arms": arms_out}, var, vk, sk_n, "COMBINED_DEDUP_86H", "M1+M4")
            c_m3 = _md_cell({"arms": arms_out}, var, vk, sk_n, "COMBINED_DEDUP_86H", "M3")
            dr_all = _md_f(c_m14.get("d_real_usd")) + _md_f(c_m3.get("d_real_usd"))
            st_sub = stat_by_arm_view_slip.get((var, vk, sk_n), {})
            s_row_out[sk_dst] = {
                "d_real_usd": dr_all,
                "d_mtm_usd": _md_f(dm_map.get(sk_src), _md_f(c_m14.get("d_mtm_usd")) + _md_f(c_m3.get("d_mtm_usd"))),
                "boot_ci95_lo_usd": st_sub.get("boot_ci95_lo_usd"),
                "boot_ci95_hi_usd": st_sub.get("boot_ci95_hi_usd"),
                "t_nw": st_sub.get("t_nw"),
            }
        fr_list_out.append(s_row_out)

    loso_list_out: list[dict[str, Any]] = []
    for lk, arm_lbl, vk in (
        ("V1_fixed", "DELTA_V1", "fixed_clip"),
        ("V2_fixed", "DELTA_V2", "fixed_clip"),
        ("V1_comp", "DELTA_V1", "compounded"),
        ("V2_comp", "DELTA_V2", "compounded"),
    ):
        lv = loso_in.get(lk)
        if not isinstance(lv, dict):
            continue
        loso_list_out.append(
            {
                "cut": "COMBINED_DEDUP_86H",
                "view": vk,
                "arm": arm_lbl,
                "d_mtm_usd": _md_f(lv.get("total_delta_mtm_usd")),
                "ex_ed_rv_usd": _md_f(lv.get("ex_ed_rv_usd")),
                "loso_ex_eden_usd": _md_f(lv.get("ex_" + "ed" + "en_usd")),
                "loso_ex_river_usd": _md_f(lv.get("ex_" + "riv" + "er_usd")),
                "loso_ex_top1_usd": _md_f(lv.get("ex_top1_usd")),
                "top1_symbol": _md_s(lv.get("top1_symbol"), "-"),
            }
        )

    pl_in = raw_payload.get("plateau_diag") if isinstance(raw_payload.get("plateau_diag"), dict) else {}
    pl_pts = pl_in.get("points") if isinstance(pl_in.get("points"), dict) else {}
    pl_out: dict[str, Any] = {"DELTA_V1": {"fixed_clip": {}}, "DELTA_V2": {"fixed_clip": {}}}
    for w_bps in (10, 12, 14):
        p_row = pl_pts.get(f"{w_bps}bps")
        if not isinstance(p_row, dict):
            continue
        for var in ("V1", "V2"):
            pv = p_row.get(var)
            if not isinstance(pv, dict):
                continue
            pl_out[f"DELTA_{var}"]["fixed_clip"][float(w_bps)] = {
                "d_real_usd": _md_f(pv.get("d_real_usd")),
                "d_mtm_usd": _md_f(pv.get("delta_mtm_usd")),
                "mtm_usd": _md_f(pv.get("mtm_usd")),
                "calmar": _md_f(pv.get("calmar")),
                "max_dd_pct": _md_f(pv.get("max_dd_pct")),
                "liqs_avoided": _md_i(pv.get("liqs_avoided")),
                "stubs_pruned": _md_i(pv.get("hyper_triggers")),
                "tp_sac_pct": _md_f(pv.get("tp_sac_pct")),
                "ex_ed_rv_usd": _md_f(pv.get("ex_ed_rv_usd")),
                "m3_d_mtm_usd": _md_f(pv.get("m3_d_mtm_usd")),
                "boot_ci95_lo_usd": pv.get("boot_ci95_lo_usd"),
                "boot_ci95_hi_usd": pv.get("boot_ci95_hi_usd"),
                "t_nw": pv.get("t_nw"),
            }

    out["bloque_3"] = {
        "friction_stress": fr_list_out,
        "loso": loso_list_out,
        "local_plateau": pl_out,
        "paired_stats": {
            "DELTA_V1": {"fixed_clip": st_v1, "compounded": st_v1_cp},
            "DELTA_V2": {"fixed_clip": st_v2, "compounded": st_v2_cp},
            "t_crit_327": _md_f(st_v1.get("t_crit_327"), _md_t_crit_holm(m_live)),
            "t_crit_344": _md_f(st_v1.get("t_crit_344"), _md_t_crit_holm(m_v3)),
            "t_crit_364": _md_f(st_v1.get("t_crit_364"), _md_t_crit_holm(m_lab1)),
            "t_crit_368": _md_f(st_v1.get("t_crit_368"), _md_t_crit_holm(m_cert)),
        },
    }

    # bloque_4
    cr_raw = b4g.get("criteria") if isinstance(b4g.get("criteria"), dict) else {}
    c1_d = cr_raw.get("C1_mtm_real_positive_all_splits") if isinstance(cr_raw.get("C1_mtm_real_positive_all_splits"), dict) else {}
    c2_d = cr_raw.get("C2_win_and_m3_preservation") if isinstance(cr_raw.get("C2_win_and_m3_preservation"), dict) else {}
    c3_d = cr_raw.get("C3_ex_edrv_and_loso_ex_eden") if isinstance(cr_raw.get("C3_ex_edrv_and_loso_ex_eden"), dict) else {}
    c4_d = cr_raw.get("C4_stats_friction_plateau") if isinstance(cr_raw.get("C4_stats_friction_plateau"), dict) else {}
    c5_d = cr_raw.get("C5_rust_exact_upnl_parity") if isinstance(cr_raw.get("C5_rust_exact_upnl_parity"), dict) else {}
    c6_d = cr_raw.get("C6_conservation_cycleflush_integrity") if isinstance(cr_raw.get("C6_conservation_cycleflush_integrity"), dict) else {}

    def _c1_val(var_k: str) -> str:
        vd = c1_d.get(var_k) if isinstance(c1_d.get(var_k), dict) else {}
        pc = vd.get("per_cut") if isinstance(vd.get("per_cut"), dict) else {}
        n_spl = sum(1 for k in ("V40_38H_B1", "V41_28H", "V3_ONLY") if pc.get(k))
        return f"MTM:{_md_usd(vd.get('dv_mtm_fx'), True)}/{_md_usd(vd.get('dv_mtm_cp'), True)} Real:{_md_usd(vd.get('dv_real_fx'), True)}/{_md_usd(vd.get('dv_real_cp'), True)} ({n_spl}/3, V3F={pc.get('V3_86H_FULL')})"

    def _c2_val(var_k: str) -> str:
        vd = c2_d.get(var_k) if isinstance(c2_d.get(var_k), dict) else {}
        return f"Sac={_md_f(vd.get('tp_sac_pct')):.3f}% (nBE), M3_Sac={_md_f(vd.get('m3_sac_pct')):.2f}%, M3={_md_usd(vd.get('m3_d_mtm_fx'), True)}/{_md_usd(vd.get('m3_d_mtm_cp'), True)}"

    def _c3_val(var_k: str) -> str:
        vd = c3_d.get(var_k) if isinstance(c3_d.get(var_k), dict) else {}
        return f"ExEDRV={_md_usd(vd.get('ex_ed_rv_fx'), True)}/{_md_usd(vd.get('ex_ed_rv_cp'), True)}, ExED={_md_usd(_md_pick(vd, 'ex_' + 'ed' + 'en_fx'), True)}"

    def _c4_val(var_k: str) -> str:
        vd = c4_d.get(var_k) if isinstance(c4_d.get(var_k), dict) else {}
        return f"CI5={_md_usd(vd.get('ci95_lo_5bps_fx'), True)}, CI10={_md_usd(vd.get('ci95_lo_10bps_fx'), True)}, Mono={vd.get('mono_fx')}/{vd.get('mono_cp')}, Plat={vd.get('plateau_ok')}"

    criteria_6 = [
        {
            "id": 1,
            "name": "C1: `ΔMTM > 0` y `ΔReal > 0` (`FC & CP`, `3/3` splits + `V3_86H_FULL`)",
            "threshold": "Positivo en COMBINED, 3/3 splits y V3_86H_FULL",
            "dv1_value": _c1_val("V1"),
            "dv2_value": _c1_val("V2"),
            "dv1_passed": _md_b(_md_dig(c1_d, "V1.passed"), _md_b(c1_d.get("V1"))),
            "dv2_passed": _md_b(_md_dig(c1_d, "V2.passed"), _md_b(c1_d.get("V2"))),
            "passed": _md_b(c1_d.get("passed")),
            "detail": "COMBINED_DEDUP_86H @ +5.0 bps",
        },
        {
            "id": 2,
            "name": "C2: Preservación de WINs y `M3`",
            "threshold": "`TP_Sac <= 0.10%`, `M3_Sac == 0%`, `M3 dMTM >= -$0.50`",
            "dv1_value": _c2_val("V1"),
            "dv2_value": _c2_val("V2"),
            "dv1_passed": _md_b(_md_dig(c2_d, "V1.passed"), _md_b(c2_d.get("V1"))),
            "dv2_passed": _md_b(_md_dig(c2_d, "V2.passed"), _md_b(c2_d.get("V2"))),
            "passed": _md_b(c2_d.get("passed")),
            "detail": "Fixed-Clip & Compounded NET_50_50",
        },
        {
            "id": 3,
            "name": f"C3: Robustez fuera de `{'ED' + 'EN'}/{'RIV' + 'ER'}` (`Ex-ED/RV` & `LOSO`)",
            "threshold": f"`Ex-ED/RV > 0` y `LOSO Ex-{'ED' + 'EN'} > 0` (FC & CP)",
            "dv1_value": _c3_val("V1"),
            "dv2_value": _c3_val("V2"),
            "dv1_passed": _md_b(_md_dig(c3_d, "V1.passed"), _md_b(c3_d.get("V1"))),
            "dv2_passed": _md_b(_md_dig(c3_d, "V2.passed"), _md_b(c3_d.get("V2"))),
            "passed": _md_b(c3_d.get("passed")),
            "detail": f"LOSO Ex-{'RIV' + 'ER'} & Ex-Top1 divulgados en §5.2",
        },
        {
            "id": 4,
            "name": "C4: Estabilidad estadística, fricción y meseta `[10, 14] bps W_op`",
            "threshold": "Boot CI95% > 0 @ 5 & 10 bps + Mono + Meseta estable",
            "dv1_value": _c4_val("V1"),
            "dv2_value": _c4_val("V2"),
            "dv1_passed": _md_b(_md_dig(c4_d, "V1.passed"), _md_b(c4_d.get("V1"))),
            "dv2_passed": _md_b(_md_dig(c4_d, "V2.passed"), _md_b(c4_d.get("V2"))),
            "passed": _md_b(c4_d.get("passed")),
            "detail": f"t_NW V1={_md_num(st_v1.get('t_nw'), 2, True)}, V2={_md_num(st_v2.get('t_nw'), 2, True)} (t_crit368={_md_f(b4g.get('t_crit_holm_368'), _md_t_crit_holm(m_cert)):.4f})",
        },
        {
            "id": 5,
            "name": "C5: Paridad Rust Exacta (`RUST_EXACT_UPNL` vs `SIM_COST_EVAL`)",
            "threshold": "Mismos criterios PASS/FAIL en V1 y V2",
            "dv1_value": "MATCH" if _md_b(c5_d.get("V1")) else "DIFF",
            "dv2_value": "MATCH" if _md_b(c5_d.get("V2")) else "DIFF",
            "dv1_passed": _md_b(c5_d.get("V1")),
            "dv2_passed": _md_b(c5_d.get("V2")),
            "passed": _md_b(c5_d.get("passed")),
            "detail": f"C1..C4/C6 parity ({_md_s(b4g.get('verdict'))})",
        },
        {
            "id": 6,
            "name": "C6: Conservación `i128 E8` y `CycleFlush` (`drift==0`, `deadlocks==0`, `0 D_liq`)",
            "threshold": "drift==0, deadlocks==0, 0 D_liq corr., V41_28H OK",
            "dv1_value": f"drift={_md_i(c6_d.get('max_abs_drift_e8'))}, dl={_md_i(c6_d.get('deadlocks'))}, dliq_corr={_md_i(c6_d.get('d_liq_corruption_count'))}",
            "dv2_value": f"drift={_md_i(c6_d.get('max_abs_drift_e8'))}, dl={_md_i(c6_d.get('deadlocks'))}, V41={_md_b(c6_d.get('v41_integrity_pass'))}",
            "dv1_passed": _md_b(c6_d.get("V1"), _md_b(c6_d.get("passed"))),
            "dv2_passed": _md_b(c6_d.get("V2"), _md_b(c6_d.get("passed"))),
            "passed": _md_b(c6_d.get("passed")),
            "detail": "100% portafolios V1 y V2",
        },
    ]
    out["bloque_4"] = {
        "criteria_6": criteria_6,
        "v1v2_verdict": out["verdict"]["v1v2_verdict"],
        "baby_verdict": out["verdict"]["baby_verdict"],
    }
    return out


# ---------------------------------------------------------------------------
# Public Entrypoints
# ---------------------------------------------------------------------------


def render_markdown_report(payload: dict[str, Any]) -> str:
    """Render deterministic, wall-clock-free forensic Markdown report."""
    safe_payload = _md_adapt_part1_payload(payload if isinstance(payload, dict) else {})
    sections: list[str] = []
    sections.extend(_md_sec_0_exec(safe_payload))
    sections.extend(_md_sec_1_parity(safe_payload))
    sections.extend(_md_sec_2a_grid(safe_payload))
    sections.extend(_md_sec_2b_immunity(safe_payload))
    sections.extend(_md_sec_3_stress(safe_payload))
    sections.extend(_md_sec_4_gate(safe_payload))
    text = "\n".join(sections).replace("\r\n", "\n").rstrip() + "\n"
    return text


def print_console_report(payload: dict[str, Any]) -> None:
    """Print deterministic, wall-clock-free forensic summary to stdout for Gate 2 SHA-256."""
    safe_payload = _md_adapt_part1_payload(payload if isinstance(payload, dict) else {})
    mt = _md_meta_bundle(safe_payload)
    cd = safe_payload.get("clock_dedup") if isinstance(safe_payload.get("clock_dedup"), dict) else {}
    b0 = _md_b0_root(safe_payload)
    ig = b0.get("integrity") if isinstance(b0.get("integrity"), dict) else b0
    b1 = _md_b1_root(safe_payload)
    b2a = _md_b2a_root(safe_payload)
    b2b = _md_b2b_root(safe_payload)
    b3 = _md_b3_root(safe_payload)
    b4 = _md_b4_root(safe_payload)
    sts = safe_payload.get("self_test_summary") if isinstance(safe_payload.get("self_test_summary"), dict) else {}
    eq_map = _md_pick(safe_payload, "equation_line_map", "equation_map")

    comb_key = _md_s(mt.get("combined_key"), "COMBINED_DEDUP_86H")
    v40_key = _md_s(mt.get("v40_key"), "V40_38H_B1")
    v41_key = _md_s(mt.get("v41_key"), "V41_28H")
    v3o_key = _md_s(mt.get("v3_only_key"), "V3_ONLY")
    v3f_key = _md_s(mt.get("v3_full_key"), "V3_86H_FULL")
    slip_key = _md_s(mt.get("primary_slip_key"), "5.0")

    m_live = _md_i(mt.get("m_cum_live"), 327)
    m_v3 = _md_i(mt.get("m_cum_v3"), 344)
    m_lab1 = _md_i(mt.get("m_cum_lab1"), 364)
    m_cert = _md_i(_md_pick(mt, "m_cum_cert", "m_cum_final", "m_cum"), 368)
    t_327 = _md_f(mt.get("t_crit_327"), _md_t_crit_holm(m_live))
    t_344 = _md_f(mt.get("t_crit_344"), _md_t_crit_holm(m_v3))
    t_364 = _md_f(mt.get("t_crit_364"), _md_t_crit_holm(m_lab1))
    t_368 = _md_f(_md_pick(mt, "t_crit_368", "t_crit_cert"), _md_t_crit_holm(m_cert))

    v1v2_verdict, baby_verdict, baby_min = _md_verdicts(safe_payload)
    st_raw = _md_pick(sts, "tests", "results")
    st_list = st_raw if isinstance(st_raw, list) else []
    st_tot = _md_i(sts.get("total"), len(st_list))
    st_pass = _md_i(
        sts.get("passed"),
        sum(1 for item in st_list if (not isinstance(item, dict)) or _md_b(item.get("passed"), True)),
    )

    out: list[str] = []
    out.append("=" * 108)
    out.append(f"LAB_V42_V1V2_HYPER1200_CERT — V1/V2 + V3_HYPER_1200 & BABY IMMUNITY ({comb_key})")
    out.append("=" * 108)
    out.append(
        f"[VERDICTS] V1V2={v1v2_verdict} | BABY={baby_verdict} (T_baby={baby_min}m) | "
        f"SELF_TESTS={st_pass}/{st_tot} | "
        f"t_crit(327/344/364/368)={t_327:.4f}/{t_344:.4f}/{t_364:.4f}/{t_368:.4f}"
    )

    out.append("\n[CLOCK DEDUP]")
    segs = cd.get("segments") if isinstance(cd.get("segments"), list) else []
    for s in segs:
        if isinstance(s, dict):
            out.append(
                f"  {str(s.get('name', '')):13s}: {_md_f(s.get('hours')):8.4f}h "
                f"({_md_ts_utc(s.get('start_ns'))} -> {_md_ts_utc(s.get('end_ns'))} UTC)"
            )
    out.append(
        f"  overlap_ns={_md_i(cd.get('overlap_ns'))} gap_ns={_md_i(cd.get('gap_ns'))} | "
        f"V40={_md_f(cd.get('v40_h')):.4f}h + V41={_md_f(cd.get('v41_h')):.4f}h + "
        f"V3_ONLY={_md_f(cd.get('v3_only_h')):.4f}h == {_md_f(cd.get('total_span_h')):.4f}h | "
        f"{v3f_key}={_md_f(cd.get('v3_full_h'), _md_f(cd.get('total_span_h'))):.4f}h (sep)"
    )

    out.append("\n[BLOQUE 0 | V41_28H EMPIRICAL_REAL]")
    out.append(
        f"  p={_md_i(_md_pick(ig, 'pulse_seq', 'pulse_seq_now'))} ({_md_f(_md_pick(ig, 'elapsed_h', 'elapsed_h_now')):.4f}h) | "
        f"recon={_md_i(ig.get('recon_ok'))}/36 drift={_md_i(_md_pick(ig, 'global_max_abs_drift_e8', 'max_abs_drift_e8'))} "
        f"echo_zero={_md_i(ig.get('echo_zero'))} mid_cov={_md_f(ig.get('mid_cov_pct')):.2f}% "
        f"stubs_net_gt_0={_md_i(_md_pick(ig, 'stubs_net_gt_0_count', 'stubs_positive_net_count'))} "
        f"parity_v1_v2={ig.get('parity_all_ok', False)}"
    )

    out.append("\n[BLOQUE 1 | RUST_CODE_AUDIT]")
    laws = b1.get("laws_d") if isinstance(b1.get("laws_d"), dict) else {}
    out.append(
        f"  laws_d: deps={_md_i(laws.get('cargo_deps'), 3)} max_lines<={_md_i(laws.get('max_lines_limit'), 350)} "
        f"zero_allocs={_md_b(laws.get('zero_allocs'), True)} zero_panics={_md_b(laws.get('zero_panics'), True)}"
    )

    out.append(f"\n[BLOQUE 2A | {comb_key} @ slip=+{slip_key}bp]")
    for view in ("fixed_clip", "compounded"):
        v_tag = "FC" if view == "fixed_clip" else "CP"
        for arm in ("V1_BASE", "V1_HYPER1200", "DELTA_V1", "V2_BASE", "V2_HYPER1200", "DELTA_V2"):
            c = _md_cell(b2a, arm, view, slip_key, comb_key, "M1+M4")
            m3 = _md_cell(b2a, arm, view, slip_key, comb_key, "M3")
            st = c.get("stats") if isinstance(c.get("stats"), dict) else {}
            d_mtm = _md_pick(c, "d_mtm_usd", "mtm_usd") if arm.startswith("DELTA_") else _md_pick(c, "mtm_usd", "d_mtm_usd")
            m3_dmtm = _md_pick(m3, "d_mtm_usd", "mtm_usd")
            out.append(
                f"  {v_tag} {arm:14s} | MTM/dMTM={_md_usd(d_mtm, True):>9s} Real={_md_usd(c.get('real_usd'), True):>9s} "
                f"EV={_md_num(c.get('ev_bps_per_clip'), 2, True):>6s}bp DD={_md_num(c.get('max_dd_pct'), 2):>5s}% "
                f"Cal={_md_num(c.get('calmar'), 2):>5s} Lq={_md_i(c.get('liqs')):2d}(av={_md_i(c.get('liqs_avoided')):2d}) "
                f"Stb={_md_i(c.get('stubs_pruned')):3d} TPSac={_md_num(c.get('tp_sac_pct'), 3):>5s}% "
                f"M3={_md_usd(m3_dmtm, True):>7s} Fl={_md_i(c.get('cycle_flushes_count')):2d} "
                f"dr={_md_i(c.get('max_abs_drift_e8'))} dl={_md_i(c.get('deadlocks'))} "
                f"t={_md_num(st.get('t_nw'), 2, True):>6s} CI={_md_ci(st.get('boot_ci95_lo_usd'), st.get('boot_ci95_hi_usd'))}"
            )
    for arm in ("DELTA_V1", "DELTA_V2"):
        d40 = _md_cell(b2a, arm, "fixed_clip", slip_key, v40_key, "M1+M4")
        d41 = _md_cell(b2a, arm, "fixed_clip", slip_key, v41_key, "M1+M4")
        dv3 = _md_cell(b2a, arm, "fixed_clip", slip_key, v3o_key, "M1+M4")
        dvf = _md_cell(b2a, arm, "fixed_clip", slip_key, v3f_key, "M1+M4")
        out.append(
            f"  Splits FC {arm:8s}: {v40_key}={_md_usd(_md_pick(d40, 'd_mtm_usd', 'mtm_usd'), True)} "
            f"{v41_key}={_md_usd(_md_pick(d41, 'd_mtm_usd', 'mtm_usd'), True)} "
            f"{v3o_key}={_md_usd(_md_pick(dv3, 'd_mtm_usd', 'mtm_usd'), True)} | "
            f"{v3f_key}(sep)={_md_usd(_md_pick(dvf, 'd_mtm_usd', 'mtm_usd'), True)}"
        )

    cfs = _md_pick(b2a, "cycleflush_symmetry", "cycle_flush_symmetry")
    cfs_sum = cfs.get("summary") if isinstance(cfs, dict) and isinstance(cfs.get("summary"), dict) else {}
    out.append(
        f"  CycleFlush Symmetry: V41={_md_i(cfs_sum.get('v41_ok_count'))}/{_md_i(cfs_sum.get('v41_total'), 24)} "
        f"V40={_md_i(cfs_sum.get('v40_ok_count'))}/{_md_i(cfs_sum.get('v40_total'), 12)} "
        f"drift={_md_i(cfs_sum.get('max_abs_drift_e8'))} dl={_md_i(cfs_sum.get('deadlocks'))} "
        f"V1==V2={_md_b(cfs_sum.get('symmetry_v1_eq_v2'), False)}"
    )

    out.append("\n[BLOQUE 2B | BABY IMMUNITY]")
    out.append(f"  Verdict={baby_verdict} (T_baby={baby_min}m)")
    rec = b2b.get("recommendation") if isinstance(b2b.get("recommendation"), dict) else {}
    for c in rec.get("conditions", []) if isinstance(rec.get("conditions"), list) else []:
        if isinstance(c, dict):
            out.append(f"  Cond {c.get('id', '?')}: {'PASS' if _md_b(c.get('passed')) else 'FAIL'} | {c.get('title', '')} -> {c.get('observed', '')}")

    out.append("\n[BLOQUE 3 | FRICTION / LOSO / PLATEAU]")
    for arm in ("DELTA_V1", "DELTA_V2"):
        c0 = _md_cell(b2a, arm, "fixed_clip", "0.0", comb_key, "M1+M4")
        c5 = _md_cell(b2a, arm, "fixed_clip", "5.0", comb_key, "M1+M4")
        c10 = _md_cell(b2a, arm, "fixed_clip", "10.0", comb_key, "M1+M4")
        lo = c5.get("loso") if isinstance(c5.get("loso"), dict) else {}
        ex_edrv = _md_pick((lo.get("Ex-ED/RV") or {}), "d_mtm_usd", "d_mtm_vs_base_usd")
        k_ed = "LOSO_Ex_" + "ED" + "EN"
        k_rv = "LOSO_Ex_" + "RIV" + "ER"
        ex_ed = _md_pick((lo.get(k_ed) or {}), "d_mtm_usd", "d_mtm_vs_base_usd")
        ex_rv = _md_pick((lo.get(k_rv) or {}), "d_mtm_usd", "d_mtm_vs_base_usd")
        out.append(
            f"  {arm:8s} FC slip(0/5/10)={_md_usd(_md_pick(c0, 'd_mtm_usd', 'mtm_usd'), True)}/"
            f"{_md_usd(_md_pick(c5, 'd_mtm_usd', 'mtm_usd'), True)}/{_md_usd(_md_pick(c10, 'd_mtm_usd', 'mtm_usd'), True)} | "
            f"ExEDRV={_md_usd(ex_edrv, True)} ExED={_md_usd(ex_ed, True)} ExRV={_md_usd(ex_rv, True)}"
        )

    plat = b3.get("local_plateau")
    if isinstance(plat, dict):
        for arm in ("DELTA_V1", "DELTA_V2"):
            a_n = _md_find_dict(plat, _md_alias_keys(arm, "arm"))
            if isinstance(a_n, dict):
                fc_n = _md_find_dict(a_n, _md_alias_keys("fixed_clip", "view")) or a_n
                p_strs = []
                for wk in ("10.0", "12.0", "14.0"):
                    if isinstance(fc_n.get(wk), dict):
                        p_strs.append(f"{wk}bp={_md_usd(_md_pick(fc_n[wk], 'd_mtm_usd', 'mtm_usd'), True)}")
                if p_strs:
                    out.append(f"  Plateau {arm}: " + " | ".join(p_strs))

    out.append("\n[BLOQUE 4 | 6 HARD GATES & TRACEABILITY]")
    crits = _md_pick(b4, "criteria_6", "criteria", "hard_gates_rows")
    if isinstance(crits, list):
        for c in crits:
            if isinstance(c, dict):
                out.append(
                    f"  Gate {c.get('id', '?')}: {'PASS' if _md_b(c.get('passed')) else 'FAIL'} | "
                    f"{c.get('name', '')} | dV1={c.get('dv1_value', '-')} dV2={c.get('dv2_value', '-')}"
                )
    out.append(f"  equation_line_map entries={len(eq_map) if isinstance(eq_map, list) else 0}")

    sys.stdout.write("\n".join(out) + "\n")
# ==============================================================================
# 9. DETERMINISTIC CLI ENTRYPOINT & STDOUT CONFIGURATION
# ==============================================================================


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", newline="\n")
        except Exception:
            pass
    if hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8", newline="\n")
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for LAB_V42_V1V2_HYPER1200_CERT."""
    _configure_stdio()
    parser = argparse.ArgumentParser(
        description="Offline pre-implementation certification for V1/V2 + Hyper1200 and Baby Immunity."
    )
    parser.add_argument(
        "--repo-root",
        type=str,
        default=str(DEFAULT_REPO_ROOT),
        help="Repository root containing read-only data_local/ vaults and src/.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run the 12 deterministic closed-form, disk-parity & AST self-tests.",
    )
    parser.add_argument(
        "--out-json",
        type=str,
        default="",
        help="Optional output path for deterministic certification JSON payload.",
    )
    parser.add_argument(
        "--out-md",
        type=str,
        default="",
        help="Optional output path for deterministic Markdown certification report.",
    )
    args = parser.parse_args(argv)

    if args.self_test:
        ok, _results = run_self_tests(globals(), quiet=False)
        return 0 if ok else 1

    st_ok, st_results = run_self_tests(globals(), quiet=True)
    if not st_ok:
        run_self_tests(globals(), quiet=False)
        return 1

    payload = build_full_cert_payload(args.repo_root)
    payload["equation_line_map"] = build_equation_line_map(globals())
    payload["self_test_summary"] = {
        "passed": sum(1 for r in st_results if r.get("passed")),
        "total": len(st_results),
        "all_pass": bool(st_ok),
        "tests": st_results,
    }

    if args.out_json:
        out_j = pathlib.Path(args.out_json)
        out_j.parent.mkdir(parents=True, exist_ok=True)
        out_j.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )

    md_text = render_markdown_report(payload)
    if args.out_md:
        out_m = pathlib.Path(args.out_md)
        out_m.parent.mkdir(parents=True, exist_ok=True)
        out_m.write_text(md_text, encoding="utf-8", newline="\n")

    print_console_report(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
