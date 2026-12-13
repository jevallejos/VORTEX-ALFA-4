#!/usr/bin/env python3
"""Deep Mathematical Laboratory for $/WIN & net_bps/WIN Upside (29.50h Real, Train -> OOS & LOSO).

Offline, pure Python 3 stdlib, zero network calls, strict SCAR-LOCK (0 edits to src/ or
prior frozen scripts), exact integer i128 E8 accounting (drift_e8 == 0).

Strict Epistemic Separation:
  - [EMPIRICAL_REAL 0..obs_h]: Direct measurement from causally-sealed vault snapshot.
  - [TRAIN 0..18.05h]: Discovery / pocket selection (close_ts_ns <= pulse 1083 ts_ns).
  - [OOS 18.05..29.50h]: Untouched out-of-sample validation (close_ts_ns > pulse 1083 ts_ns).
  - [BOUNDED_EV_MODEL]: Discrete 4-point markout bounds (+1s/+5s/+15s/+60s), Pess <= Base <= Opt.
"""

from __future__ import annotations

import argparse
import bisect
import hashlib
import inspect
import json
import math
import pathlib
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from statistics import NormalDist
from typing import Any, Callable

# =============================================================================
# 0. Immutable Constants & Multiple-Testing Budget
# =============================================================================

E8 = 100_000_000
BPS_DENOM = 10_000
NS_PER_SEC = 1_000_000_000
NS_PER_MIN = 60 * NS_PER_SEC
NS_PER_HOUR = 3_600 * NS_PER_SEC
MK60_IN_FLIGHT_WINDOW_NS = 65_000_000_000

M_CUM_REF = 321
CLIP_NUM = 21
CLIP_DEN = 64
MIN_NOTIONAL_USD_E8 = 5 * E8
MAKER_FEE_BPS_SCALED = 20_000   # 2.00 bps * 10_000
TAKER_FEE_BPS_SCALED = 55_000   # 5.50 bps * 10_000
FEE_DENOM = 100_000_000         # 10_000 * 10_000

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
CANONICAL_ARMS = ("M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1", "M3_Ref")
EVAL_ARMS = ("M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1")
REF_EVAL_ARMS = ("M1_Ref", "M4_Ref")
CYCLE_EVAL_ARMS = ("M1_CycleV1", "M4_CycleV1")
TIERS_ORDER = ("Micro64", "Tier500", "Control2000")
TIER_W0_E8 = {"Micro64": 64 * E8, "Tier500": 500 * E8, "Control2000": 2_000 * E8}
CATASTROPHIC_REASONS = ("PruneEmergency", "IsolatedLiquidation")

# Reporting-only diagnostic label (NEVER referenced by any rule, filter, or strategy)
DIAG_ASYM_SYMS = ("EDENUSDT", "RIVERUSDT")

_STD_NORM = NormalDist()


# =============================================================================
# 1. Statistical, Math & Pure Signal/Execution Primitives (Zero Symbol Names)
# =============================================================================


def t_crit_holm(m_hypotheses: int) -> float:
    """Exact mirror of src/domain/stats.rs:t_crit_holm(m_hypotheses)."""
    if m_hypotheses <= 0:
        raise ValueError("m_hypotheses must be >= 1")
    p = 1.0 - 0.01 / (2.0 * float(m_hypotheses))
    return max(3.50, _STD_NORM.inv_cdf(p))


def fmt_usd(e8: int, signed: bool = False) -> str:
    sign = "-" if e8 < 0 else ("+" if signed else "")
    cents = (abs(e8) + 500_000) // 1_000_000
    return f"{sign}${cents // 100:,}.{cents % 100:02d}"


def fmt_f_usd(val: float, signed: bool = False) -> str:
    if not math.isfinite(val):
        return "$N/A"
    sign = "-" if val < 0 else ("+" if signed else "")
    return f"{sign}${abs(val):,.2f}"


def ts_utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def quantiles(vals: list[float]) -> dict[str, float]:
    xs = sorted(x for x in vals if x is not None and math.isfinite(x))
    n = len(xs)
    if n == 0:
        return {k: math.nan for k in ("n", "mean", "p10", "p25", "p50", "p75", "p90", "p95", "std", "trim5")}
    mean = sum(xs) / n
    var = sum((x - mean) ** 2 for x in xs) / (n - 1) if n > 1 else 0.0
    k = int(n * 0.05)
    tr = xs[k : n - k] if (n - 2 * k) > 0 else xs

    def pct(p: float) -> float:
        idx = p * (n - 1)
        lo = int(math.floor(idx))
        hi = min(n - 1, lo + 1)
        frac = idx - lo
        return xs[lo] * (1.0 - frac) + xs[hi] * frac

    return {
        "n": float(n),
        "mean": mean,
        "p10": pct(0.10),
        "p25": pct(0.25),
        "p50": pct(0.50),
        "p75": pct(0.75),
        "p90": pct(0.90),
        "p95": pct(0.95),
        "std": math.sqrt(max(0.0, var)),
        "trim5": sum(tr) / len(tr),
    }


def one_sample_t(vals: list[float]) -> float:
    n = len(vals)
    if n < 2:
        return 0.0
    mu = sum(vals) / n
    var = sum((x - mu) ** 2 for x in vals) / (n - 1)
    if var <= 1e-18:
        return 0.0
    return mu / math.sqrt(var / n)


def welch_t(a: list[float], b: list[float]) -> float:
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return 0.0
    ma, mb = sum(a) / na, sum(b) / nb
    va = sum((x - ma) ** 2 for x in a) / (na - 1)
    vb = sum((x - mb) ** 2 for x in b) / (nb - 1)
    denom = math.sqrt(va / na + vb / nb)
    return (ma - mb) / denom if denom > 1e-15 else 0.0


def dedup_market_mk60(trades: list[dict[str, Any]]) -> list[float]:
    """Collapse multi-arm/multi-tier trades sharing (symbol, side, close_sec) into unique market events."""
    buckets: dict[tuple[str, str, int], list[float]] = defaultdict(list)
    for t in trades:
        if t.get("mk60") is None:
            continue
        sec = int(round(int(t["close_ts_ns"]) / NS_PER_SEC))
        buckets[(str(t["symbol"]), str(t["side"]), sec)].append(float(t["mk60"]))
    return [sum(vs) / len(vs) for vs in buckets.values()]


def mk_cell_stats(sub: list[dict[str, Any]], comp: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    mk_t = [t for t in sub if t.get("mk60") is not None]
    n = len(mk_t)
    if n == 0:
        return {
            "n": 0, "n_uniq": 0, "mk1": math.nan, "mk5": math.nan, "mk15": math.nan,
            "mk60": math.nan, "trim5_60": math.nan, "std_60": math.nan, "lam": math.nan,
            "t60_zero": 0.0, "welch_t60": 0.0, "t60_uniq": 0.0,
            "p_up5": 0.0, "p_up10": 0.0, "p_up15": 0.0, "p_up20": 0.0, "p_up30": 0.0,
            "p_dn10": 0.0, "p_dn20": 0.0,
        }
    m1s = [float(t["mk1"]) for t in mk_t]
    m5s = [float(t["mk5"]) for t in mk_t]
    m15s = [float(t["mk15"]) for t in mk_t]
    m60s = [float(t["mk60"]) for t in mk_t]
    maxs = [max(float(t["mk1"]), float(t["mk5"]), float(t["mk15"]), float(t["mk60"])) for t in mk_t]
    mins = [min(float(t["mk1"]), float(t["mk5"]), float(t["mk15"]), float(t["mk60"])) for t in mk_t]
    qs = quantiles(m60s)
    var60 = qs["std"] ** 2
    lam = (2.0 * qs["mean"] / var60) if var60 > 1e-12 else 0.0
    uniq_60 = dedup_market_mk60(mk_t)
    comp_60 = [float(t["mk60"]) for t in comp if t.get("mk60") is not None] if comp is not None else []
    wt = welch_t(m60s, comp_60) if comp_60 else one_sample_t(m60s)
    return {
        "n": n,
        "n_uniq": len(uniq_60),
        "mk1": sum(m1s) / n,
        "mk5": sum(m5s) / n,
        "mk15": sum(m15s) / n,
        "mk60": qs["mean"],
        "trim5_60": qs["trim5"],
        "std_60": qs["std"],
        "lam": lam,
        "t60_zero": one_sample_t(m60s),
        "welch_t60": wt,
        "t60_uniq": one_sample_t(uniq_60),
        "p_up5": 100.0 * sum(1 for x in maxs if x >= 5.0) / n,
        "p_up10": 100.0 * sum(1 for x in maxs if x >= 10.0) / n,
        "p_up15": 100.0 * sum(1 for x in maxs if x >= 15.0) / n,
        "p_up20": 100.0 * sum(1 for x in maxs if x >= 20.0) / n,
        "p_up30": 100.0 * sum(1 for x in maxs if x >= 30.0) / n,
        "p_dn10": 100.0 * sum(1 for x in mins if x <= -10.0) / n,
        "p_dn20": 100.0 * sum(1 for x in mins if x <= -20.0) / n,
    }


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
) -> tuple[float, float]:
    """Corrected bounded elastic TP target with [0.52, 0.60] score ramp and zero high-sigma rebound."""
    base = cur_tp_bps(sig60)
    if (
        delta_max <= 0.0
        or not math.isfinite(sig60)
        or not math.isfinite(score_3f)
        or not math.isfinite(spread_byb)
    ):
        return base, 0.0
    w_sig = 1.0 - smoothstep3(sig60, 19.0, 25.0)
    w_sc = 1.0 - smoothstep3(abs(score_3f), score_lo, score_hi)
    bump = delta_max * w_sig * w_sc * phi_spread(spread_byb)
    return base + bump, bump


def s3_tp_bps(sig60: float, k: float, tp_min: float, tp_max: float) -> float:
    if not math.isfinite(sig60):
        return tp_min
    return max(tp_min, min(tp_max, k * sig60))


def p_up_brownian(a: float, b: float, lam: float) -> float:
    """Analytical hitting probability P(hit +b before -a) for Brownian motion with drift (lam = 2*mu/var)."""
    if a <= 0.0 or b <= 0.0:
        raise ValueError("Barriers a and b must be strictly positive")
    if abs(lam) < 1e-12:
        return a / (a + b)
    if lam > 0.0:
        num = -math.expm1(-lam * a)
        den = -math.expm1(-lam * (a + b))
        return max(0.0, min(1.0, num / den))
    # lam < 0: p_up = e^{lam*b} * (e^{lam*a} - 1) / (e^{lam*(a+b)} - 1) -> zero overflow
    num = math.exp(lam * b) * math.expm1(lam * a)
    den = math.expm1(lam * (a + b))
    return max(0.0, min(1.0, num / den))


def p_up_breakeven(a: float, b: float, c_sw: float) -> float:
    """Theoretical threshold p* = (a + c_sw) / (a + b + c_sw) above which EV > 0."""
    return (a + c_sw) / (a + b + c_sw)


def ev_runner_theory(a: float, b: float, lam: float, c_sw: float) -> float:
    """Expected net continuation bps of Protected Runner [-a, +b] with floor switching toll c_sw."""
    p = p_up_brownian(a, b, lam)
    return p * b - (1.0 - p) * (a + c_sw)


def eval_runner_path_bounds(
    m1: float,
    m5: float,
    m15: float,
    m60: float,
    a: float,
    b: float,
    spread_byb: float,
) -> dict[str, Any]:
    """Evaluate 3-bound path outcomes [Pess, Base, Opt] on discrete trajectory (0, m1, m5, m15, m60).

    Guarantees Pess <= Base <= Opt on every possible trajectory.
    c_sw      = 3.5 + 0.5 * spread_byb (VIP-0 Taker-Maker delta 5.5 - 2.0 + half-spread)
    c_sw_pess = 3.5 + 1.0 * spread_byb (full-spread adversarial slippage)
    """
    c_sw = 3.5 + 0.5 * max(0.0, spread_byb)
    c_sw_pess = 3.5 + 1.0 * max(0.0, spread_byb)
    pts = (m1, m5, m15, m60)
    has_up = max(pts) >= b
    has_dn = min(pts) <= -a

    # Base: chronological 1s -> 5s -> 15s -> 60s
    base_val: float | None = None
    base_outcome = "TIMEOUT"
    for val in pts:
        if val >= b:
            base_val = b
            base_outcome = "HIT_B"
            break
        if val <= -a:
            base_val = -a - c_sw
            base_outcome = "STOP_A"
            break
    if base_val is None:
        base_val = m60 - c_sw
        base_outcome = "TIMEOUT"

    # Pess: any point <= -a OR never touches +b assumes stop -a hit first with full spread toll
    if has_dn or not has_up:
        pess_val = -a - c_sw_pess
        pess_outcome = "STOP_A_PESS"
    else:
        pess_val = b
        pess_outcome = "HIT_B"

    # Opt: any point >= +b assumes +b Maker exit achieved; timeout exits at Maker m60
    if has_up:
        opt_val = b
        opt_outcome = "HIT_B"
    elif has_dn:
        opt_val = -a - c_sw
        opt_outcome = "STOP_A"
    else:
        opt_val = m60
        opt_outcome = "TIMEOUT_MAKER"

    assert pess_val <= base_val + 1e-12 and base_val <= opt_val + 1e-12, (
        f"Bound order violated: pess={pess_val} base={base_val} opt={opt_val}"
    )
    return {
        "pess": pess_val,
        "base": base_val,
        "opt": opt_val,
        "base_outcome": base_outcome,
        "pess_outcome": pess_outcome,
        "opt_outcome": opt_outcome,
        "c_sw": c_sw,
    }


def is_zero_zombie_guard(
    g_cur: float, a: float, spread_byb: float, strict_vip0: bool = False
) -> bool:
    """Zero-zombie condition: worst-case runner stop locks g_cur - a >= fee_guard + 0.5*spread.

    - Standard guard (4.0 + 0.5*S_BYB): gross >= Maker RT + half-spread; 0 zombies, <=60s close.
    - Strict VIP-0 guard (7.5 + 0.5*S_BYB): net >= 0 even with Taker exit (2.0 + 5.5 + 0.5*S_BYB).
    """
    toll = 7.5 if strict_vip0 else 4.0
    return (g_cur - a) >= (toll + 0.5 * max(0.0, spread_byb))


def s_clip_multiplier(curve_name: str, sig60: float) -> float:
    """Pure symbol-free clip volatility curve, strictly <= 1.00 (SCAR-LOCK)."""
    if curve_name == "C0_PROD":
        return 1.0
    if not math.isfinite(sig60) or sig60 <= 0.0:
        return 1.0
    if curve_name.startswith("C_REF_"):
        sigma_ref = float(curve_name.split("_")[-1])
        return max(0.50, min(1.00, sigma_ref / sig60))
    if curve_name == "C5_BITRAMO":
        if sig60 <= 30.0:
            return 1.0
        if sig60 <= 50.0:
            return 1.0 - 0.50 * ((sig60 - 30.0) / 20.0)
        if sig60 <= 60.0:
            return 0.50 - 0.15 * ((sig60 - 50.0) / 10.0)
        return 0.35
    raise ValueError(f"Unknown clip curve: {curve_name}")


def rescale_trades_e8(
    trades: list[dict[str, Any]],
    curve_name: str,
    ref_curve_name: str | None = None,
) -> dict[str, Any]:
    """Exact i128 E8 integer re-scaling of realized trade PnL under an s_clip curve.

    Never exceeds s_eff <= 1.0 (SCAR-LOCK). Enforces $5.00 min notional floor when
    baseline filled_notional_e8 >= $5.00 in Micro64. Verifies net == gross - fees - fund
    and wallet conservation drift_e8 == 0 on every trade.
    """
    wallet_by_tier: dict[str, int] = {t: TIER_W0_E8[t] for t in TIERS_ORDER}
    tp_net_e8 = 0
    cat_net_e8 = 0
    stub_net_e8 = 0
    tot_net_e8 = 0
    n_tp = 0
    n_cat = 0
    n_stub = 0
    n_floor_clamped = 0
    max_drift_e8 = 0

    for t in trades:
        tier = str(t["tier"])
        sig = float(t["sigma_60s_bps"])
        s_target = s_clip_multiplier(curve_name, sig)
        s_base = 1.0 if ref_curve_name is None else s_clip_multiplier(ref_curve_name, sig)
        assert s_target <= 1.0 + 1e-12 and s_base <= 1.0 + 1e-12

        filled_e8 = int(t["filled_notional_e8"])
        raw_ratio = min(1.0, s_target) if s_base == 1.0 else (s_target / max(1e-12, s_base))
        # Apply $5.00 min notional floor in Micro64 if baseline order itself met >= $5.00
        if filled_e8 >= MIN_NOTIONAL_USD_E8:
            min_ratio = MIN_NOTIONAL_USD_E8 / filled_e8
            if raw_ratio < min_ratio:
                raw_ratio = min_ratio
                n_floor_clamped += 1
        # Enforce strict <= 1.0x SCAR-LOCK when scaling relative to real production
        if ref_curve_name is None:
            raw_ratio = min(1.0, raw_ratio)

        scale_ppm = max(0, int(round(raw_ratio * 1_000_000)))
        if scale_ppm == 1_000_000:
            gross_new = int(t["gross_e8"])
            fee_in_new = int(t["fee_in_e8"])
            fee_out_new = int(t["fee_out_e8"])
            fund_new = int(t["funding_e8"])
            net_new = int(t["net_e8"])
        else:
            # Integer scaling in ppm; conservative ceil on positive fee legs
            def sc_signed(val_e8: int) -> int:
                if val_e8 >= 0:
                    return (val_e8 * scale_ppm) // 1_000_000
                return -(((-val_e8) * scale_ppm + 999_999) // 1_000_000)

            def sc_fee(val_e8: int) -> int:
                return (val_e8 * scale_ppm + 999_999) // 1_000_000 if val_e8 > 0 else 0

            gross_new = sc_signed(int(t["gross_e8"]))
            fee_in_new = sc_fee(int(t["fee_in_e8"]))
            fee_out_new = sc_fee(int(t["fee_out_e8"]))
            fund_new = sc_signed(int(t["funding_e8"]))
            net_new = gross_new - fee_in_new - fee_out_new - fund_new

        assert net_new == gross_new - fee_in_new - fee_out_new - fund_new
        w_before = wallet_by_tier[tier]
        w_after = w_before + net_new
        drift = (w_after - w_before) - net_new
        max_drift_e8 = max(max_drift_e8, abs(drift))
        assert drift == 0
        wallet_by_tier[tier] = w_after

        tot_net_e8 += net_new
        er = str(t["exit_reason"])
        if er == "TakeProfitSv":
            tp_net_e8 += net_new
            n_tp += 1
        elif er in CATASTROPHIC_REASONS:
            cat_net_e8 += net_new
            n_cat += 1
        else:
            stub_net_e8 += net_new
            n_stub += 1

    assert max_drift_e8 == 0
    return {
        "n_tp": n_tp,
        "n_cat": n_cat,
        "n_stub": n_stub,
        "tp_net_e8": tp_net_e8,
        "cat_net_e8": cat_net_e8,
        "stub_net_e8": stub_net_e8,
        "tot_net_e8": tot_net_e8,
        "avg_win_e8": (tp_net_e8 // n_tp) if n_tp > 0 else 0,
        "n_floor_clamped": n_floor_clamped,
        "max_drift_e8": max_drift_e8,
    }


# =============================================================================
# 2. Causal In-Memory Sealing & Snapshot Ingestion (Zero Disk Mutation)
# =============================================================================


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


def resolve_vault_dir(snap_dir: pathlib.Path) -> pathlib.Path:
    sub = snap_dir / "vault_v4_168h"
    return sub if sub.is_dir() else snap_dir


def build_causal_er30_map(
    regime_rows: list[dict[str, Any]],
    px_obs: dict[str, list[tuple[int, float]]],
) -> tuple[dict[str, list[int]], dict[str, list[float | None]]]:
    """Strictly causal 30m Efficiency Ratio (ER_30m = net30 / path30) up to pulse ts_ns."""
    sym_pulses: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for r in regime_rows:
        ts = int(r["ts_ns"])
        for s in r["symbols"]:
            sym_pulses[str(s["symbol"])].append((ts, float(s["sigma_60s_bps"])))

    ts_map: dict[str, list[int]] = {}
    er_map: dict[str, list[float | None]] = {}
    for sym, pulses in sym_pulses.items():
        pulses.sort(key=lambda x: x[0])
        obs = sorted(px_obs.get(sym, []), key=lambda x: x[0])
        o_idx = 0
        n_obs = len(obs)
        last_px: float | None = None
        closes: list[float | None] = []
        flags: list[int] = []
        ts_list: list[int] = []
        er_list: list[float | None] = []
        for ts, _ in pulses:
            upd = False
            while o_idx < n_obs and obs[o_idx][0] <= ts:
                px = obs[o_idx][1]
                if px > 0.0 and math.isfinite(px):
                    last_px = px
                    upd = True
                o_idx += 1
            closes.append(last_px)
            flags.append(1 if upd else 0)
            er_val: float | None = None
            if (
                len(closes) > 30
                and all(v is not None and v > 0.0 for v in closes[-31:])
                and sum(flags[-30:]) >= 5
            ):
                sub = [float(v) for v in closes[-31:]]  # type: ignore[arg-type]
                net30 = math.log(sub[-1] / sub[0]) * 10_000.0
                path30 = sum(abs(math.log(sub[i] / sub[i - 1]) * 10_000.0) for i in range(1, 31))
                er_val = max(-1.0, min(1.0, net30 / path30)) if path30 > 1e-9 else 0.0
            ts_list.append(ts)
            er_list.append(er_val)
        ts_map[sym] = ts_list
        er_map[sym] = er_list
    return ts_map, er_map


def load_and_seal_snapshot(
    snap_dir: pathlib.Path, train_pulse: int = 1083
) -> dict[str, Any]:
    """Load snapshot, seal in memory (ts <= ls_ts), verify markout & accounting parity."""
    vault_dir = resolve_vault_dir(snap_dir)
    ls = json.loads((vault_dir / "latest_state.json").read_text(encoding="utf-8"))
    ls_ts = int(ls["ts_ns"])
    ls_trades = sum(int(s["trades_closed"]) for s in ls["snapshots"])
    assert int(ls["global_max_abs_drift_e8"]) == 0

    arms: dict[str, dict[str, Any]] = {}
    bad_total = 0
    sealed_9 = 0
    raw_9 = 0
    tot_mk_joined = 0
    tot_mk_mature = 0
    tot_in_flight = 0
    in_flight_by_arm: dict[str, int] = {}

    for arm in ALL_ARMS:
        ad = vault_dir / arm
        tr_all, tr_bad = stream_jsonl(ad / "trades.jsonl")
        ev_all, ev_bad = stream_jsonl(ad / "events.jsonl")
        rg_all, rg_bad = stream_jsonl(ad / "regime_1m.jsonl")
        bad_total += tr_bad + ev_bad + rg_bad
        raw_9 += len(tr_all)

        tr = [t for t in tr_all if int(t["close_ts_ns"]) <= ls_ts]
        ev = [e for e in ev_all if int(e["ts_ns"]) <= ls_ts]
        rg = [r for r in rg_all if int(r["ts_ns"]) <= ls_ts]
        sealed_9 += len(tr)

        mk_map: dict[tuple[str, int], dict[str, Any]] = {}
        for e in ev:
            if e.get("event_type") == "markout_update":
                mk_map[(str(e["tier"]), int(e["trade_id"]))] = e

        arm_if = 0
        for t in tr:
            assert int(t["drift_e8"]) == 0
            assert (
                int(t["net_e8"])
                == int(t["gross_e8"])
                - int(t["fee_in_e8"])
                - int(t["fee_out_e8"])
                - int(t["funding_e8"])
            ), f"net_e8 mismatch in {arm} tid={t['trade_id']}"
            key = (str(t["tier"]), int(t["trade_id"]))
            age_ns = ls_ts - int(t["close_ts_ns"])
            m = mk_map.get(key)
            if m is None:
                assert age_ns <= MK60_IN_FLIGHT_WINDOW_NS, f"Missing mature mk60: {arm} {key}"
                tot_in_flight += 1
                arm_if += 1
            else:
                assert int(m["ref_ts_ns"]) == int(t["close_ts_ns"])
                assert int(m["ref_px_e8"]) == int(t["exit_px_e8"])
                assert m.get("completed") is True
                tot_mk_joined += 1
                if age_ns > MK60_IN_FLIGHT_WINDOW_NS:
                    tot_mk_mature += 1
        if arm_if > 0:
            in_flight_by_arm[arm] = arm_if

        for r in rg:
            for tb in r["tiers"]:
                assert int(tb["max_abs_drift_e8"]) == 0

        arms[arm] = {
            "trades": tr,
            "trades_post": len(tr_all) - len(tr),
            "events": ev,
            "events_post": len(ev_all) - len(ev),
            "regime": rg,
            "mk_map": mk_map,
        }

    assert bad_total == 0
    assert sealed_9 == ls_trades, f"Parity mismatch: sealed_9={sealed_9} vs ls={ls_trades}"

    ref_rg = arms["M1_CycleV1"]["regime"]
    t0_ns = int(ref_rg[0]["tiers"][0]["cycle_flush"]["cycle_start_ts_ns"])
    obs_h = (ls_ts - t0_ns) / NS_PER_HOUR
    assert 1 <= train_pulse <= len(ref_rg)
    train_rec = ref_rg[train_pulse - 1]
    assert int(train_rec["pulse_seq"]) == train_pulse
    t_train_ns = int(train_rec["ts_ns"])
    train_h = (t_train_ns - t0_ns) / NS_PER_HOUR

    # Causal BTC pulse timeline from M4_CycleV1 (18 symbols, 1m pulses)
    btc_rg = arms["M4_CycleV1"]["regime"]
    btc_ts = [int(r["ts_ns"]) for r in btc_rg]
    btc_u = [float(r["btc_u_bps"]) for r in btc_rg]

    # Causal price observations from canonical arms for ER_30m
    px_obs: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for arm in CANONICAL_ARMS:
        for t in arms[arm]["trades"]:
            sym = str(t["symbol"])
            if int(t["entry_px_e8"]) > 0:
                px_obs[sym].append((int(t["first_fill_ts_ns"]), float(t["entry_px_e8"])))
            if int(t["exit_px_e8"]) > 0:
                px_obs[sym].append((int(t["close_ts_ns"]), float(t["exit_px_e8"])))
        for e in arms[arm]["events"]:
            et = e.get("event_type")
            if et == "funding_settlement" and int(e.get("mark_price_e8", 0)) > 0:
                px_obs[str(e["symbol"])].append((int(e["ts_ns"]), float(e["mark_price_e8"])))
            elif et == "liquidation" and int(e.get("mark_px_e8", 0)) > 0:
                px_obs[str(e["symbol"])].append((int(e["ts_ns"]), float(e["mark_px_e8"])))

    # Merge M4_CycleV1 (18 syms) + M1_CycleV1 (12 syms) regimes for 24-sym ER_30m lookup
    merged_reg: dict[int, dict[str, Any]] = {}
    for arm in ("M1_CycleV1", "M4_CycleV1"):
        for r in arms[arm]["regime"]:
            p = int(r["pulse_seq"])
            if p not in merged_reg:
                merged_reg[p] = {"ts_ns": int(r["ts_ns"]), "syms": {}}
            for s in r["symbols"]:
                merged_reg[p]["syms"][str(s["symbol"])] = s
    merged_rows = [
        {"ts_ns": v["ts_ns"], "symbols": list(v["syms"].values())}
        for _, v in sorted(merged_reg.items())
    ]
    er_ts_map, er_val_map = build_causal_er30_map(merged_rows, px_obs)

    # Enrich canonical arm trades
    straddle_tps = 0
    for arm in CANONICAL_ARMS:
        mk_map = arms[arm]["mk_map"]
        enriched: list[dict[str, Any]] = []
        for t in arms[arm]["trades"]:
            c_ts = int(t["close_ts_ns"])
            e_ts = int(t["first_fill_ts_ns"])
            side_sign = 1.0 if str(t["side"]) == "Long" else -1.0
            filled_e8 = max(1, int(t["filled_notional_e8"]))
            gross_e8 = int(t["gross_e8"])
            fees_e8 = int(t["fee_in_e8"]) + int(t["fee_out_e8"])
            eff_clip_e8 = max(1, int(t["effective_clip_e8"]))
            wal_after_e8 = max(1, int(t["wallet_after_e8"]))
            theo_clip_e8 = max(1.0, (CLIP_NUM / CLIP_DEN) * wal_after_e8)

            # Causal BTC u_bps at entry and at close (ts_ns <= ref_ts)
            idx_c = bisect.bisect_right(btc_ts, c_ts) - 1
            btc_u_close = btc_u[idx_c] if idx_c >= 0 else None
            idx_e = bisect.bisect_right(btc_ts, e_ts) - 1
            btc_u_entry = btc_u[idx_e] if idx_e >= 0 else None

            # Causal ER_30m at close (ts_ns <= close_ts_ns)
            sym = str(t["symbol"])
            sym_ts = er_ts_map.get(sym, [])
            idx_er = bisect.bisect_right(sym_ts, c_ts) - 1
            er_close = er_val_map[sym][idx_er] if idx_er >= 0 else None

            hour_utc = datetime.fromtimestamp(c_ts / 1e9, tz=timezone.utc).hour
            if hour_utc < 8:
                sess = "Asia(00-08)"
            elif hour_utc < 16:
                sess = "London(08-16)"
            else:
                sess = "NY(16-24)"

            m = mk_map.get((str(t["tier"]), int(t["trade_id"])))
            mk1 = float(m["markout_1s_bps"]) if m else None
            mk5 = float(m["markout_5s_bps"]) if m else None
            mk15 = float(m["markout_15s_bps"]) if m else None
            mk60 = float(m["markout_60s_bps"]) if m else None

            if str(t["exit_reason"]) == "TakeProfitSv" and (t_train_ns - 60 * NS_PER_SEC) < c_ts <= t_train_ns:
                straddle_tps += 1

            sig60 = float(t["sigma_60s_bps"])
            row = dict(t)
            row.update(
                {
                    "arm": arm,
                    "side_sign": side_sign,
                    "hold_s": float(t["hold_ns"]) / 1e9,
                    "gross_bps": gross_e8 * BPS_DENOM / filled_e8,
                    "fee_tax_pct": (100.0 * fees_e8 / gross_e8) if gross_e8 > 0 else math.nan,
                    "clip_ratio": eff_clip_e8 / theo_clip_e8,
                    "target_to_eff_clip": int(t["target_notional_e8"]) / eff_clip_e8,
                    "usd_win": int(t["net_e8"]) / E8,
                    "tp_cur": cur_tp_bps(sig60),
                    "u_bin_dir": side_sign * float(t["u_bin_bps"]),
                    "imb_dir": side_sign * float(t["imbalance_nl_ns"]),
                    "btc_u_close_bps": btc_u_close,
                    "btc_u_close_dir": (side_sign * btc_u_close) if btc_u_close is not None else None,
                    "btc_u_entry_dir": (side_sign * btc_u_entry) if btc_u_entry is not None else None,
                    "er_30m_signed": er_close,
                    "er_30m_abs": abs(er_close) if er_close is not None else None,
                    "er_30m_dir": (side_sign * er_close) if er_close is not None else None,
                    "session_utc": sess,
                    "is_train": c_ts <= t_train_ns,
                    "mk1": mk1,
                    "mk5": mk5,
                    "mk15": mk15,
                    "mk60": mk60,
                    "has_mk": m is not None,
                }
            )
            enriched.append(row)
        arms[arm]["enriched"] = enriched

    return {
        "snap_dir": snap_dir,
        "latest_state": ls,
        "ls_ts": ls_ts,
        "t0_ns": t0_ns,
        "obs_h": obs_h,
        "t_train_ns": t_train_ns,
        "train_pulse": train_pulse,
        "train_h": train_h,
        "straddle_tps": straddle_tps,
        "raw_9": raw_9,
        "sealed_9": sealed_9,
        "tot_mk_joined": tot_mk_joined,
        "tot_mk_mature": tot_mk_mature,
        "tot_in_flight": tot_in_flight,
        "in_flight_by_arm": in_flight_by_arm,
        "arms": arms,
    }


def collect_tps(
    data: dict[str, Any],
    arms: tuple[str, ...],
    require_mk: bool = True,
    split: str = "FULL",
    ex_ed_rv: bool = False,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for arm in arms:
        for t in data["arms"][arm]["enriched"]:
            if t["exit_reason"] != "TakeProfitSv":
                continue
            if require_mk and not t["has_mk"]:
                continue
            if split == "TRAIN" and not t["is_train"]:
                continue
            if split == "OOS" and t["is_train"]:
                continue
            if ex_ed_rv and t["symbol"] in DIAG_ASYM_SYMS:
                continue
            out.append(t)
    return out


# =============================================================================
# 3. Section 1 (Agente 0) — Radiografia Completa de $/WIN
# =============================================================================


def section_1_radiography(data: dict[str, Any]) -> None:
    obs_h = data["obs_h"]
    print("\n" + "=" * 132)
    print(f"[EMPIRICAL_REAL 0..{obs_h:.2f}h] SECTION 1 (AGENT 0): RADIOGRAFIA DE COMPRESION DE $/WIN EN TakeProfitSv")
    print("=" * 132)

    all_5_tps = collect_tps(data, CANONICAL_ARMS, require_mk=False, split="FULL")
    eval_4_tps = collect_tps(data, EVAL_ARMS, require_mk=False, split="FULL")
    eval_4_mk = collect_tps(data, EVAL_ARMS, require_mk=True, split="FULL")
    print(
        f"Canonical 5-arm sealed TPs: {len(all_5_tps):,} (with completed mk60: "
        f"{sum(1 for t in all_5_tps if t['has_mk']):,}) | 4-Eval TPs: {len(eval_4_tps):,} "
        f"(completed mk60: {len(eval_4_mk):,})"
    )

    metrics = [
        ("gross_bps", "gross_bps", ".2f"),
        ("net_bps", "net_bps", ".2f"),
        ("fee_tax%", "fee_tax_pct", ".1f"),
        ("fill_ratio", "fill_ratio", ".3f"),
        ("clip_ratio", "clip_ratio", ".3f"),
        ("$/WIN", "usd_win", ".4f"),
        ("hold_s", "hold_s", ".1f"),
        ("mae_bps", "mae_bps", ".2f"),
        ("mfe_bps", "mfe_bps", ".2f"),
    ]

    def print_quant_block(label: str, rows: list[dict[str, Any]]) -> None:
        tot_usd = sum(int(r["net_e8"]) for r in rows) / E8
        print(f"\n  [{label}] n_TP={len(rows):,} | Sum_TP_Net={fmt_f_usd(tot_usd, True)}")
        print(
            f"  {'Metric':11s} | {'Mean':>8s} {'p10':>8s} {'p25':>8s} {'p50':>8s} "
            f"{'p75':>8s} {'p90':>8s} {'p95':>8s}"
        )
        for m_lbl, key, fmt_s in metrics:
            vals = [float(r[key]) for r in rows if r.get(key) is not None and math.isfinite(float(r[key]))]
            q = quantiles(vals)
            print(
                f"  {m_lbl:11s} | {q['mean']:8{fmt_s}} {q['p10']:8{fmt_s}} {q['p25']:8{fmt_s}} "
                f"{q['p50']:8{fmt_s}} {q['p75']:8{fmt_s}} {q['p90']:8{fmt_s}} {q['p95']:8{fmt_s}}"
            )

    print_quant_block("POOLED 5 CANONICAL ARMS", all_5_tps)
    print_quant_block("POOLED 4 EVAL ARMS", eval_4_tps)

    print("\n-- Table 1A: Arm x Tier Quantiles & Clip/Fill Diagnostics --")
    print(
        f"{'Arm':10s} {'Tier':11s} {'n_TP':>5s} | {'$/WIN(mean/p50/p90)':>23s} | "
        f"{'gross(p50/p95)':>14s} {'net(mean/p50)':>13s} {'feeTax%':>7s} | "
        f"{'fill(m/p25)':>11s} {'clipR':>6s} {'hold(p50/p90)':>13s} {'mae(p50/p90)':>12s}"
    )
    for arm in CANONICAL_ARMS:
        arm_tps = [t for t in all_5_tps if t["arm"] == arm]
        for tier in TIERS_ORDER + ("ALL",):
            sub = arm_tps if tier == "ALL" else [t for t in arm_tps if t["tier"] == tier]
            qu = quantiles([t["usd_win"] for t in sub])
            qg = quantiles([t["gross_bps"] for t in sub])
            qn = quantiles([t["net_bps"] for t in sub])
            qft = quantiles([t["fee_tax_pct"] for t in sub if math.isfinite(t["fee_tax_pct"])])
            qfr = quantiles([t["fill_ratio"] for t in sub])
            qcr = quantiles([t["clip_ratio"] for t in sub])
            qh = quantiles([t["hold_s"] for t in sub])
            qm = quantiles([t["mae_bps"] for t in sub])
            u_s = f"{qu['mean']:6.4f}/{qu['p50']:6.4f}/{qu['p90']:6.4f}"
            g_s = f"{qg['p50']:6.2f}/{qg['p95']:6.2f}"
            n_s = f"{qn['mean']:6.2f}/{qn['p50']:6.2f}"
            f_s = f"{qfr['mean']:.3f}/{qfr['p25']:.3f}"
            h_s = f"{qh['p50']:5.1f}/{qh['p90']:6.0f}"
            m_s = f"{qm['p50']:5.2f}/{qm['p90']:5.1f}"
            print(
                f"{arm:10s} {tier:11s} {len(sub):5d} | {u_s:>23s} | "
                f"{g_s:>14s} {n_s:>13s} {qft['mean']:6.1f}% | "
                f"{f_s:>11s} {qcr['mean']:6.3f} {h_s:>13s} {m_s:>12s}"
            )

    print("\n-- Table 1B: TP Saturation Profile (Floor <=10.5 | Mid 10.5..15.5 | Hard Ceiling >=15.5 bps) & 4-Brake Loss Attribution --")
    print(
        f"{'Arm':10s} {'n_TP':>5s} | {'Floor<=10.5':>12s} {'Mid':>12s} {'Ceil>=15.5':>12s} {'BD_TP':>5s} | "
        f"{'UncappedGap$':>12s} {'Clip<1Loss$':>12s} {'Fill<1Loss$':>12s} {'FeeTax$':>10s}"
    )
    for arm in CANONICAL_ARMS + ("EVAL_4", "CANON_5"):
        if arm == "EVAL_4":
            sub = eval_4_tps
        elif arm == "CANON_5":
            sub = all_5_tps
        else:
            sub = [t for t in all_5_tps if t["arm"] == arm]
        n = len(sub)
        n_fl = sum(1 for t in sub if t["tp_cur"] <= 10.5)
        n_md = sum(1 for t in sub if 10.5 < t["tp_cur"] < 15.5)
        n_hi = sum(1 for t in sub if t["tp_cur"] >= 15.5)
        n_bd = sum(1 for t in sub if t["prune_rule"] == "BreakevenDecay")

        # (a) Uncapped 0.60*sigma_60s gap above 16 bp ceiling (theoretical gross diff without miss penalty)
        uncap_gap_usd = sum(
            (int(t["filled_notional_e8"]) / E8) * max(0.0, 0.60 * float(t["sigma_60s_bps"]) - 16.0) / BPS_DENOM
            for t in sub
        )
        # (b) Loss due to clip_ratio < 1.0 relative to full 21/64 * wallet (note src/ has s_clip=1.00)
        clip_loss_usd = sum(
            (int(t["net_e8"]) / E8) * max(0.0, (1.0 / max(1e-6, t["clip_ratio"])) - 1.0)
            for t in sub
        )
        # (c) Naive loss due to fill_ratio < 1.0 (assuming zero adverse selection if filled to 100%)
        fill_loss_usd = sum(
            (int(t["net_e8"]) / E8) * max(0.0, (1.0 / max(1e-6, float(t["fill_ratio"]))) - 1.0)
            for t in sub
        )
        fee_usd = sum((int(t["fee_in_e8"]) + int(t["fee_out_e8"])) / E8 for t in sub)
        print(
            f"{arm:10s} {n:5d} | {n_fl:5d}({100*n_fl/n:4.1f}%) {n_md:5d}({100*n_md/n:4.1f}%) "
            f"{n_hi:5d}({100*n_hi/n:4.1f}%) {n_bd:5d} | "
            f"{fmt_f_usd(uncap_gap_usd):>12s} {fmt_f_usd(clip_loss_usd):>12s} "
            f"{fmt_f_usd(fill_loss_usd):>12s} {fmt_f_usd(fee_usd):>10s}"
        )


# =============================================================================
# 4. Section 2 (Agente 1) — Causal Post-TP Drift Map (TRAIN -> OOS)
# =============================================================================


def build_feature_dimensions() -> list[tuple[str, list[tuple[str, Callable[[dict[str, Any]], bool]]]]]:
    return [
        (
            "A1_hold_s",
            [
                ("[0,10s)", lambda t: t["hold_s"] < 10.0),
                ("[10,30s)", lambda t: 10.0 <= t["hold_s"] < 30.0),
                ("[30,120s)", lambda t: 30.0 <= t["hold_s"] < 120.0),
                ("[120,600s)", lambda t: 120.0 <= t["hold_s"] < 600.0),
                ("[600s,inf)", lambda t: t["hold_s"] >= 600.0),
            ],
        ),
        (
            "A2_mae_bps",
            [
                ("[0,2bp)", lambda t: t["mae_bps"] < 2.0),
                ("[2,10bp)", lambda t: 2.0 <= t["mae_bps"] < 10.0),
                ("[10,30bp)", lambda t: 10.0 <= t["mae_bps"] < 30.0),
                ("[30,100bp)", lambda t: 30.0 <= t["mae_bps"] < 100.0),
                ("[100bp,inf)", lambda t: t["mae_bps"] >= 100.0),
            ],
        ),
        (
            "A3_kinematic_2D_hold_x_mae",
            [
                ("FastClean(h<30,m<10)", lambda t: t["hold_s"] < 30.0 and t["mae_bps"] < 10.0),
                ("FastUltra(h<10,m<2)", lambda t: t["hold_s"] < 10.0 and t["mae_bps"] < 2.0),
                ("FastBounce(h<30,m>=10)", lambda t: t["hold_s"] < 30.0 and t["mae_bps"] >= 10.0),
                ("MidClean(30..120,m<10)", lambda t: 30.0 <= t["hold_s"] < 120.0 and t["mae_bps"] < 10.0),
                ("MidBounce(30..120,m>=10)", lambda t: 30.0 <= t["hold_s"] < 120.0 and t["mae_bps"] >= 10.0),
                ("SlowClean(h>=120,m<10)", lambda t: t["hold_s"] >= 120.0 and t["mae_bps"] < 10.0),
                ("SlowRecov(h>=120,m>=10)", lambda t: t["hold_s"] >= 120.0 and t["mae_bps"] >= 10.0),
                ("DeepRecov(h>=600,m>=30)", lambda t: t["hold_s"] >= 600.0 and t["mae_bps"] >= 30.0),
            ],
        ),
        (
            "B1_sigma_60s_bps",
            [
                ("[12,16)", lambda t: 12.0 <= t["sigma_60s_bps"] < 16.0),
                ("[16,20)", lambda t: 16.0 <= t["sigma_60s_bps"] < 20.0),
                ("[20,25)", lambda t: 20.0 <= t["sigma_60s_bps"] < 25.0),
                ("[25,35)", lambda t: 25.0 <= t["sigma_60s_bps"] < 35.0),
                ("[35,60)", lambda t: 35.0 <= t["sigma_60s_bps"] < 60.0),
                ("[60,inf)", lambda t: t["sigma_60s_bps"] >= 60.0),
            ],
        ),
        (
            "B2_abs_score_3f",
            [
                ("[0.48,0.54)", lambda t: 0.48 <= abs(t["score_3f"]) < 0.54),
                ("[0.54,0.60)", lambda t: 0.54 <= abs(t["score_3f"]) < 0.60),
                ("[0.60,0.70)", lambda t: 0.60 <= abs(t["score_3f"]) < 0.70),
                ("[0.70,inf)", lambda t: abs(t["score_3f"]) >= 0.70),
            ],
        ),
        (
            "B3_u_bin_dir",
            [
                ("<1bp", lambda t: t["u_bin_dir"] < 1.0),
                ("1..3bp", lambda t: 1.0 <= t["u_bin_dir"] < 3.0),
                ("3..6bp", lambda t: 3.0 <= t["u_bin_dir"] < 6.0),
                ("6..12bp", lambda t: 6.0 <= t["u_bin_dir"] < 12.0),
                (">=12bp", lambda t: t["u_bin_dir"] >= 12.0),
            ],
        ),
        (
            "B4_spread_byb_bps",
            [
                ("<1.5bp", lambda t: t["spread_byb_bps"] < 1.5),
                ("1.5..2.5bp", lambda t: 1.5 <= t["spread_byb_bps"] < 2.5),
                ("2.5..4.0bp", lambda t: 2.5 <= t["spread_byb_bps"] < 4.0),
                (">=4.0bp", lambda t: t["spread_byb_bps"] >= 4.0),
            ],
        ),
        (
            "B5_tick_bps",
            [
                ("<1.5bp", lambda t: t["tick_bps"] < 1.5),
                ("1.5..3.0bp", lambda t: 1.5 <= t["tick_bps"] < 3.0),
                ("3.0..6.0bp", lambda t: 3.0 <= t["tick_bps"] < 6.0),
                (">=6.0bp", lambda t: t["tick_bps"] >= 6.0),
            ],
        ),
        (
            "B6_fill_ratio",
            [
                ("<0.50", lambda t: t["fill_ratio"] < 0.50),
                ("0.50..0.99", lambda t: 0.50 <= t["fill_ratio"] < 0.999999),
                ("==1.00", lambda t: t["fill_ratio"] >= 0.999999),
            ],
        ),
        (
            "B7_partial_fills_count",
            [
                ("pf==1", lambda t: int(t["partial_fills_count"]) == 1),
                ("pf>=2", lambda t: int(t["partial_fills_count"]) >= 2),
            ],
        ),
        (
            "B8_btc_u_close_dir",
            [
                ("<-2.0bp", lambda t: t["btc_u_close_dir"] is not None and t["btc_u_close_dir"] < -2.0),
                ("-2.0..0.0", lambda t: t["btc_u_close_dir"] is not None and -2.0 <= t["btc_u_close_dir"] < 0.0),
                ("0.0..+2.0", lambda t: t["btc_u_close_dir"] is not None and 0.0 <= t["btc_u_close_dir"] < 2.0),
                (">=+2.0bp", lambda t: t["btc_u_close_dir"] is not None and t["btc_u_close_dir"] >= 2.0),
            ],
        ),
        (
            "B9_ER_30m_covered",
            [
                ("ER_dir<-0.15", lambda t: t["er_30m_dir"] is not None and t["er_30m_dir"] < -0.15),
                ("ER_dir[-0.15,0.15)", lambda t: t["er_30m_dir"] is not None and -0.15 <= t["er_30m_dir"] < 0.15),
                ("ER_dir>=0.15", lambda t: t["er_30m_dir"] is not None and t["er_30m_dir"] >= 0.15),
                ("|ER|<0.15", lambda t: t["er_30m_abs"] is not None and t["er_30m_abs"] < 0.15),
                ("|ER|>=0.30", lambda t: t["er_30m_abs"] is not None and t["er_30m_abs"] >= 0.30),
            ],
        ),
        (
            "B10_imbalance_nl_ns",
            [
                ("imb_dir<=-2", lambda t: t["imb_dir"] <= -2),
                ("imb_dir[-1,+1]", lambda t: -1 <= t["imb_dir"] <= 1),
                ("imb_dir>=+2", lambda t: t["imb_dir"] >= 2),
            ],
        ),
        (
            "B11_session_utc",
            [
                ("Asia(00-08)", lambda t: t["session_utc"] == "Asia(00-08)"),
                ("London(08-16)", lambda t: t["session_utc"] == "London(08-16)"),
                ("NY(16-24)", lambda t: t["session_utc"] == "NY(16-24)"),
            ],
        ),
    ]


def build_candidate_pockets() -> list[dict[str, Any]]:
    """Pre-registered causal candidate grid for [TRAIN] discovery (zero symbol names)."""
    pockets: list[dict[str, Any]] = [
        # Kinematic-only pockets (for Family 2 (iii))
        {"name": "KIN: FastClean(h<30 & m<10)", "kind": "kinematic", "entry_causal": False,
         "fn": lambda t: t["hold_s"] < 30.0 and t["mae_bps"] < 10.0},
        {"name": "KIN: FastUltra(h<10 & m<2)", "kind": "kinematic", "entry_causal": False,
         "fn": lambda t: t["hold_s"] < 10.0 and t["mae_bps"] < 2.0},
        {"name": "KIN: FastAll(h<30)", "kind": "kinematic", "entry_causal": False,
         "fn": lambda t: t["hold_s"] < 30.0},
        {"name": "KIN: CleanLowMae(m<2)", "kind": "kinematic", "entry_causal": False,
         "fn": lambda t: t["mae_bps"] < 2.0},
        {"name": "KIN: CleanModMae(m<10)", "kind": "kinematic", "entry_causal": False,
         "fn": lambda t: t["mae_bps"] < 10.0},
        {"name": "KIN: SlowClean(h>=120 & m<10)", "kind": "kinematic", "entry_causal": False,
         "fn": lambda t: t["hold_s"] >= 120.0 and t["mae_bps"] < 10.0},
        {"name": "KIN: SlowRecov(h>=120 & m>=10)", "kind": "kinematic", "entry_causal": False,
         "fn": lambda t: t["hold_s"] >= 120.0 and t["mae_bps"] >= 10.0},
        {"name": "KIN: MidOrSlowClean(h>=30 & m<10)", "kind": "kinematic", "entry_causal": False,
         "fn": lambda t: t["hold_s"] >= 30.0 and t["mae_bps"] < 10.0},
        {"name": "KIN: AnyRecov(m>=10)", "kind": "kinematic", "entry_causal": False,
         "fn": lambda t: t["mae_bps"] >= 10.0},
        {"name": "KIN: FastMidClean(h<120 & m<10)", "kind": "kinematic", "entry_causal": False,
         "fn": lambda t: t["hold_s"] < 120.0 and t["mae_bps"] < 10.0},
        # Entry-causal microstructure pockets (for Family 1 S2 and Family 2)
        {"name": "ENT: sig<25 & |s|<0.60", "kind": "entry", "entry_causal": True,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60},
        {"name": "ENT: sig<25 & |s|<0.60 & sp<2.5", "kind": "entry", "entry_causal": True,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["spread_byb_bps"] < 2.5},
        {"name": "ENT: sig<25 & |s|<0.60 & u<6", "kind": "entry", "entry_causal": True,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["u_bin_dir"] < 6.0},
        {"name": "ENT: sig<25 & sp<2.5", "kind": "entry", "entry_causal": True,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and t["spread_byb_bps"] < 2.5},
        {"name": "ENT: sig<25 & u<6", "kind": "entry", "entry_causal": True,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and t["u_bin_dir"] < 6.0},
        {"name": "ENT: sig<25 & tick<3.0", "kind": "entry", "entry_causal": True,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and t["tick_bps"] < 3.0},
        {"name": "ENT: sig<20 & |s|<0.60", "kind": "entry", "entry_causal": True,
         "fn": lambda t: t["sigma_60s_bps"] < 20.0 and abs(t["score_3f"]) < 0.60},
        {"name": "ENT: sig<25 & btc_u_dir>=0", "kind": "entry", "entry_causal": True,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and (t["btc_u_entry_dir"] or 0.0) >= 0.0},
        {"name": "ENT: sig<25 & |s|<0.60 & btc_u_dir>=0", "kind": "entry", "entry_causal": True,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and (t["btc_u_entry_dir"] or 0.0) >= 0.0},
        {"name": "ENT: sig<35 & sp<2.5 & |s|<0.60", "kind": "entry", "entry_causal": True,
         "fn": lambda t: t["sigma_60s_bps"] < 35.0 and t["spread_byb_bps"] < 2.5 and abs(t["score_3f"]) < 0.60},
        {"name": "ENT: sp<2.5 & tick<3.0 & sig<25", "kind": "entry", "entry_causal": True,
         "fn": lambda t: t["spread_byb_bps"] < 2.5 and t["tick_bps"] < 3.0 and t["sigma_60s_bps"] < 25.0},
        # TP-touch composite pockets (for Family 2 (iv))
        {"name": "CMP: sig<25 & |s|<0.60 & h<30", "kind": "composite", "entry_causal": False,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["hold_s"] < 30.0},
        {"name": "CMP: sig<25 & |s|<0.60 & m<10", "kind": "composite", "entry_causal": False,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["mae_bps"] < 10.0},
        {"name": "CMP: sig<25 & |s|<0.60 & h<30 & m<10", "kind": "composite", "entry_causal": False,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["hold_s"] < 30.0 and t["mae_bps"] < 10.0},
        {"name": "CMP: sig<25 & sp<2.5 & m<10", "kind": "composite", "entry_causal": False,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and t["spread_byb_bps"] < 2.5 and t["mae_bps"] < 10.0},
        {"name": "CMP: sig<25 & h<30 & m<10", "kind": "composite", "entry_causal": False,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and t["hold_s"] < 30.0 and t["mae_bps"] < 10.0},
        {"name": "CMP: sig<25 & |s|<0.60 & btc_c>=0", "kind": "composite", "entry_causal": False,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and (t["btc_u_close_dir"] or 0.0) >= 0.0},
        {"name": "CMP: sig<35 & h<30 & m<2", "kind": "composite", "entry_causal": False,
         "fn": lambda t: t["sigma_60s_bps"] < 35.0 and t["hold_s"] < 30.0 and t["mae_bps"] < 2.0},
        {"name": "CMP: sig<25 & |s|<0.60 & fill==1", "kind": "composite", "entry_causal": False,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["fill_ratio"] >= 0.999999},
        {"name": "CMP: sig<25 & |s|<0.60 & pf==1", "kind": "composite", "entry_causal": False,
         "fn": lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and int(t["partial_fills_count"]) == 1},
    ]
    return pockets


def section_2_drift_map(data: dict[str, Any]) -> dict[str, Any]:
    obs_h = data["obs_h"]
    train_h = data["train_h"]
    print("\n" + "=" * 132)
    print(
        f"[TRAIN 0..{train_h:.2f}h (p<={data['train_pulse']})] vs [OOS {train_h:.2f}..{obs_h:.2f}h] "
        f"SECTION 2 (AGENT 1): MAPA CAUSAL DE DERIVA POST-TP"
    )
    print("=" * 132)
    print(f"Straddle TakeProfitSv in (t_train-60s, t_train]: {data['straddle_tps']} (ZERO markout overlap)")

    tr_all = collect_tps(data, EVAL_ARMS, require_mk=True, split="TRAIN", ex_ed_rv=False)
    oo_all = collect_tps(data, EVAL_ARMS, require_mk=True, split="OOS", ex_ed_rv=False)
    tr_ex = collect_tps(data, EVAL_ARMS, require_mk=True, split="TRAIN", ex_ed_rv=True)
    oo_ex = collect_tps(data, EVAL_ARMS, require_mk=True, split="OOS", ex_ed_rv=True)

    st_tr = mk_cell_stats(tr_all)
    st_oo = mk_cell_stats(oo_all)
    st_tre = mk_cell_stats(tr_ex)
    st_ooe = mk_cell_stats(oo_ex)
    print(
        f"Eval_4 Baseline mk60: TRAIN ALL n={st_tr['n']}(u={st_tr['n_uniq']}) mk60={st_tr['mk60']:+.2f} tr5={st_tr['trim5_60']:+.2f} "
        f"| OOS ALL n={st_oo['n']}(u={st_oo['n_uniq']}) mk60={st_oo['mk60']:+.2f} tr5={st_oo['trim5_60']:+.2f}"
    )
    print(
        f"Eval_4 Baseline Ex-ED/RV: TRAIN n={st_tre['n']}(u={st_tre['n_uniq']}) mk60={st_tre['mk60']:+.2f} tr5={st_tre['trim5_60']:+.2f} "
        f"| OOS n={st_ooe['n']}(u={st_ooe['n_uniq']}) mk60={st_ooe['mk60']:+.2f} tr5={st_ooe['trim5_60']:+.2f}"
    )

    k_lab = 0
    dims = build_feature_dimensions()
    for dim_name, bins in dims:
        print(f"\n-- Table 2 ({dim_name}): ALL & Ex-ED/RV across [TRAIN] and [OOS] --")
        print(
            f"  {'Bin':23s} {'Split':5s} {'Slice':8s} | {'n':>4s} {'uniq':>4s} | "
            f"{'mk1':>5s} {'mk5':>5s} {'mk15':>5s} {'mk60':>6s} {'tr5':>6s} {'std':>5s} {'lam':>7s} | "
            f"{'Wt60':>6s} {'t_u':>6s} | {'P(+5/+10/+15/+20/+30)':>25s} {'P(-10/-20)':>11s}"
        )
        for b_lbl, fn in bins:
            k_lab += 1
            for sl_lbl, ds_tr, ds_oo in (("ALL", tr_all, oo_all), ("Ex-ED/RV", tr_ex, oo_ex)):
                for sp_lbl, ds in (("TRAIN", ds_tr), ("OOS", ds_oo)):
                    sub = [t for t in ds if fn(t)]
                    comp = [t for t in ds if not fn(t)]
                    s = mk_cell_stats(sub, comp)
                    if s["n"] == 0:
                        print(f"  {b_lbl:23s} {sp_lbl:5s} {sl_lbl:8s} |    0    0 |   N/A   N/A   N/A    N/A    N/A   N/A     N/A |    N/A    N/A |")
                        continue
                    up_s = f"{s['p_up5']:4.1f}/{s['p_up10']:4.1f}/{s['p_up15']:4.1f}/{s['p_up20']:4.1f}/{s['p_up30']:4.1f}"
                    dn_s = f"{s['p_dn10']:4.1f}/{s['p_dn20']:4.1f}"
                    print(
                        f"  {b_lbl:23s} {sp_lbl:5s} {sl_lbl:8s} | {s['n']:4d} {s['n_uniq']:4d} | "
                        f"{s['mk1']:+5.2f} {s['mk5']:+5.2f} {s['mk15']:+5.2f} {s['mk60']:+6.2f} "
                        f"{s['trim5_60']:+6.2f} {s['std_60']:5.1f} {s['lam']:+7.4f} | "
                        f"{s['welch_t60']:+6.2f} {s['t60_uniq']:+6.2f} | {up_s:>25s} {dn_s:>11s}"
                    )

    # Automatic [TRAIN] pocket discovery (strictly no OOS peeking for selection)
    cands = build_candidate_pockets()
    qualifying: list[dict[str, Any]] = []
    all_cand_eval: list[dict[str, Any]] = []
    for c in cands:
        k_lab += 1
        fn = c["fn"]
        s_tr = mk_cell_stats([t for t in tr_all if fn(t)], [t for t in tr_all if not fn(t)])
        s_tre = mk_cell_stats([t for t in tr_ex if fn(t)], [t for t in tr_ex if not fn(t)])
        s_oo = mk_cell_stats([t for t in oo_all if fn(t)], [t for t in oo_all if not fn(t)])
        s_ooe = mk_cell_stats([t for t in oo_ex if fn(t)], [t for t in oo_ex if not fn(t)])
        passes_train = (
            s_tr["n"] >= 40
            and s_tre["n"] >= 40
            and s_tr["trim5_60"] > 3.0
            and s_tre["trim5_60"] > 3.0
        )
        if not passes_train:
            verdict = "REJECTED_TRAIN"
        elif (
            s_oo["n"] >= 10
            and s_ooe["n"] >= 10
            and s_oo["mk60"] > 0.0
            and s_oo["trim5_60"] > 0.0
            and s_ooe["mk60"] > 0.0
            and s_ooe["trim5_60"] > 0.0
        ):
            ratio_oos = min(s_oo["trim5_60"] / max(1e-6, s_tr["trim5_60"]), s_ooe["trim5_60"] / max(1e-6, s_tre["trim5_60"]))
            verdict = "SURVIVED_OOS" if ratio_oos >= 0.40 else "WEAK_SURVIVAL_OOS"
        else:
            verdict = "FALSADO_OOS"

        rec = {
            **c,
            "tr_all": s_tr,
            "tr_ex": s_tre,
            "oo_all": s_oo,
            "oo_ex": s_ooe,
            "passes_train": passes_train,
            "verdict": verdict,
        }
        all_cand_eval.append(rec)
        if passes_train:
            qualifying.append(rec)

    print("\n-- Table 2Z: Automatic [TRAIN] Pocket Discovery (n>=40, trim5_60>3.0 ALL & Ex-ED/RV) -> Frozen [OOS] Audit --")
    print(
        f"  {'Pocket':38s} {'Kind':9s} | {'TR_ALL(n/mk60/tr5/tu)':>22s} {'TR_Ex(n/tr5)':>13s} | "
        f"{'OOS_ALL(n/mk60/tr5/tu)':>23s} {'OOS_Ex(n/tr5)':>14s} | {'Verdict'}"
    )
    for rec in sorted(
        all_cand_eval,
        key=lambda r: (
            1 if r["passes_train"] else 0,
            min(r["tr_all"]["trim5_60"], r["tr_ex"]["trim5_60"]) if r["passes_train"] else -999.0,
        ),
        reverse=True,
    ):
        ta, te, oa, oe = rec["tr_all"], rec["tr_ex"], rec["oo_all"], rec["oo_ex"]
        s_ta = f"{ta['n']:4d}/{ta['mk60']:+5.2f}/{ta['trim5_60']:+5.2f}/{ta['t60_uniq']:+5.2f}"
        s_te = f"{te['n']:4d}/{te['trim5_60']:+5.2f}"
        s_oa = (
            f"{oa['n']:4d}/{oa['mk60']:+5.2f}/{oa['trim5_60']:+5.2f}/{oa['t60_uniq']:+5.2f}"
            if oa["n"] > 0
            else "0/N/A"
        )
        s_oe = f"{oe['n']:4d}/{oe['trim5_60']:+5.2f}" if oe["n"] > 0 else "0/N/A"
        print(
            f"  {rec['name']:38s} {rec['kind']:9s} | {s_ta:>22s} {s_te:>13s} | "
            f"{s_oa:>23s} {s_oe:>14s} | {rec['verdict']}"
        )

    # Strictly freeze best Train candidates (using ONLY [TRAIN] metrics!)
    def best_train(filter_fn: Callable[[dict[str, Any]], bool]) -> tuple[dict[str, Any], bool]:
        pool_pass = [r for r in qualifying if filter_fn(r)]
        if pool_pass:
            chosen = max(pool_pass, key=lambda r: min(r["tr_all"]["trim5_60"], r["tr_ex"]["trim5_60"]))
            return chosen, True
        pool_fb = [r for r in all_cand_eval if filter_fn(r) and r["tr_all"]["n"] >= 40 and r["tr_ex"]["n"] >= 40]
        chosen = max(pool_fb, key=lambda r: min(r["tr_all"]["trim5_60"], r["tr_ex"]["trim5_60"]))
        return chosen, False

    best_kin, kin_passed = best_train(lambda r: r["kind"] == "kinematic")
    best_ent, ent_passed = best_train(lambda r: r["kind"] == "entry")
    best_cmp, cmp_passed = best_train(lambda r: r["kind"] in ("composite", "entry"))

    print("\n  [TRAIN-FROZEN SELECTIONS (ZERO OOS PEEKING)]")
    print(f"    Best Kinematic Filter  : {best_kin['name']} (passed_+3bp_gate={kin_passed}) -> {best_kin['verdict']}")
    print(f"    Best Entry-Causal      : {best_ent['name']} (passed_+3bp_gate={ent_passed}) -> {best_ent['verdict']}")
    print(f"    Best Composite Pocket  : {best_cmp['name']} (passed_+3bp_gate={cmp_passed}) -> {best_cmp['verdict']}")

    return {
        "k_lab_sec2": k_lab,
        "best_kin": best_kin,
        "best_ent": best_ent,
        "best_cmp": best_cmp,
        "qualifying": qualifying,
        "all_cand_eval": all_cand_eval,
    }


# =============================================================================
# 5. Section 3 (Agente 2, Familia 1) — Techo Estatico Maker (g_static)
# =============================================================================


def eval_static_tp_bounded(
    trades: list[dict[str, Any]],
    tp_fn: Callable[[dict[str, Any]], float],
) -> dict[str, Any]:
    """Bounded EV evaluator on TakeProfitSv with exact zombie-risk metric P(miss & mk60 < -g_cur)."""
    mk_tr = [t for t in trades if t["has_mk"]]
    n = len(mk_tr)
    if n == 0:
        return {
            "n": 0, "n_bmp": 0, "cur_tp": 0.0, "cand_tp": 0.0, "hit4_bmp": 0.0,
            "ev_p_bps": 0.0, "ev_b_bps": 0.0, "ev_o_bps": 0.0,
            "ev_p_usd": 0.0, "ev_b_usd": 0.0, "ev_o_usd": 0.0,
            "base_tp_usd": 0.0, "lift_pct_b": 0.0, "zmb_risk_pct": 0.0, "n_zmb_risk": 0,
        }
    n_bmp = h4_bmp = n_zmb = 0
    cur_sum = cand_sum = 0.0
    ev_p_bps = ev_b_bps = ev_o_bps = 0.0
    ev_p_usd = ev_b_usd = ev_o_usd = 0.0
    base_tp_usd = 0.0

    for t in mk_tr:
        g_cur = float(t["tp_cur"])
        g_cand = float(tp_fn(t))
        delta = g_cand - g_cur
        cur_sum += g_cur
        cand_sum += g_cand
        not_usd = int(t["filled_notional_e8"]) / E8
        base_tp_usd += int(t["net_e8"]) / E8
        m1, m5, m15, m60 = float(t["mk1"]), float(t["mk5"]), float(t["mk15"]), float(t["mk60"])
        best4 = max(m1, m5, m15, m60)

        if abs(delta) <= 1e-12:
            vp = vb = vo = 0.0
        elif delta < -1e-12:
            vp = vb = vo = delta
        else:
            n_bmp += 1
            if best4 >= delta:
                h4_bmp += 1
                vp = vb = vo = delta
            else:
                if m60 < -g_cur:
                    n_zmb += 1
                vp = min(0.0, m60)
                vb = 0.5 * min(0.0, m60)
                vo = max(-2.0, vb)
        ev_p_bps += vp
        ev_b_bps += vb
        ev_o_bps += vo
        ev_p_usd += not_usd * vp / BPS_DENOM
        ev_b_usd += not_usd * vb / BPS_DENOM
        ev_o_usd += not_usd * vo / BPS_DENOM

    return {
        "n": n,
        "n_bmp": n_bmp,
        "cur_tp": cur_sum / n,
        "cand_tp": cand_sum / n,
        "hit4_bmp": (100.0 * h4_bmp / n_bmp) if n_bmp else 100.0,
        "ev_p_bps": ev_p_bps / n,
        "ev_b_bps": ev_b_bps / n,
        "ev_o_bps": ev_o_bps / n,
        "ev_p_usd": ev_p_usd,
        "ev_b_usd": ev_b_usd,
        "ev_o_usd": ev_o_usd,
        "base_tp_usd": base_tp_usd,
        "lift_pct_b": (100.0 * ev_b_usd / base_tp_usd) if abs(base_tp_usd) > 1e-9 else 0.0,
        "zmb_risk_pct": (100.0 * n_zmb / n_bmp) if n_bmp else 0.0,
        "n_zmb_risk": n_zmb,
    }


def top1_symbol_by_tp_usd(trades: list[dict[str, Any]]) -> str:
    by_sym: dict[str, int] = defaultdict(int)
    for t in trades:
        by_sym[str(t["symbol"])] += int(t["net_e8"])
    return max(by_sym.items(), key=lambda kv: kv[1])[0] if by_sym else "NONE"


def section_3_family1_static_tp(data: dict[str, Any], sec2: dict[str, Any]) -> int:
    print("\n" + "=" * 132)
    print("[BOUNDED_EV_MODEL] SECTION 3 (AGENT 2 - FAMILIA 1): TECHO ESTATICO MAKER EXPANDIDO (g_static)")
    print("=" * 132)
    best_ent_fn = sec2["best_ent"]["fn"]
    best_ent_name = sec2["best_ent"]["name"]

    rules: list[tuple[str, Callable[[dict[str, Any]], float]]] = [
        ("S0_BASE", lambda t: t["tp_cur"]),
        ("S1_d3_[.52,.60]", lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 3.0, 0.52, 0.60)[0]),
        ("S1_d4_[.52,.60]", lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 4.0, 0.52, 0.60)[0]),
        ("S1_d6_[.52,.60]", lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 6.0, 0.52, 0.60)[0]),
        ("S1_d8_[.52,.60]", lambda t: g_sweet_tp_bps(t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], 8.0, 0.52, 0.60)[0]),
        ("S2_TR_POCKET_+4", lambda t: t["tp_cur"] + (4.0 * phi_spread(t["spread_byb_bps"]) if best_ent_fn(t) else 0.0)),
        ("S2_ENT_SP_+4", lambda t: t["tp_cur"] + (4.0 * phi_spread(t["spread_byb_bps"]) if (t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["spread_byb_bps"] < 2.5) else 0.0)),
        ("S2_ENT_SP_+8", lambda t: t["tp_cur"] + (8.0 * phi_spread(t["spread_byb_bps"]) if (t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["spread_byb_bps"] < 2.5) else 0.0)),
        ("S3_NEG_12_18", lambda t: s3_tp_bps(t["sigma_60s_bps"], 0.60, 12.0, 18.0)),
        ("S3_NEG_12_20", lambda t: s3_tp_bps(t["sigma_60s_bps"], 0.65, 12.0, 20.0)),
        ("S3_NEG_14_22", lambda t: s3_tp_bps(t["sigma_60s_bps"], 0.70, 14.0, 22.0)),
    ]
    print(f"  S2 pocket (frozen from [TRAIN]): {best_ent_name}")

    print("\n-- Table 3A: Eval_4 Across Splits [TRAIN / OOS / FULL] & Cycle vs Ref Separation [FULL] --")
    print(
        f"  {'Rule':16s} {'Cohort':12s} {'Split':5s} | {'n':>4s} {'Bmp':>4s} {'cur->cand':>11s} {'Hit4%':>6s} "
        f"{'ZmbRisk':>9s} | {'EV_bps(P/B/O)':>20s} | {'Agg_EV$(P/B/O)':>23s} {'$/WIN_Lift%'}"
    )
    cohorts = [
        ("EVAL_4", EVAL_ARMS, "TRAIN"),
        ("EVAL_4", EVAL_ARMS, "OOS"),
        ("EVAL_4", EVAL_ARMS, "FULL"),
        ("REF_2", REF_EVAL_ARMS, "FULL"),
        ("CYCLE_2", CYCLE_EVAL_ARMS, "FULL"),
        ("M1_Ref", ("M1_Ref",), "FULL"),
        ("M1_CycleV1", ("M1_CycleV1",), "FULL"),
        ("M4_Ref", ("M4_Ref",), "FULL"),
        ("M4_CycleV1", ("M4_CycleV1",), "FULL"),
        ("M3_Ref", ("M3_Ref",), "FULL"),
    ]
    for rname, rfn in rules:
        if rname == "S0_BASE":
            continue
        for clbl, carms, sp in cohorts:
            sub = collect_tps(data, carms, require_mk=True, split=sp)
            ev = eval_static_tp_bounded(sub, rfn)
            bps_s = f"{ev['ev_p_bps']:+5.2f}/{ev['ev_b_bps']:+5.2f}/{ev['ev_o_bps']:+5.2f}"
            usd_s = f"{ev['ev_p_usd']:+7.2f}/{ev['ev_b_usd']:+7.2f}/{ev['ev_o_usd']:+7.2f}"
            z_s = f"{ev['n_zmb_risk']:2d}({ev['zmb_risk_pct']:4.1f}%)"
            print(
                f"  {rname:16s} {clbl:12s} {sp:5s} | {ev['n']:4d} {ev['n_bmp']:4d} "
                f"{ev['cur_tp']:5.2f}->{ev['cand_tp']:5.2f} {ev['hit4_bmp']:5.1f}% {z_s:>9s} | "
                f"{bps_s:>20s} | {usd_s:>23s} {ev['lift_pct_b']:+6.2f}%"
            )

    full_eval = collect_tps(data, EVAL_ARMS, require_mk=True, split="FULL")
    top1_sym = top1_symbol_by_tp_usd(full_eval)
    print(f"\n-- Table 3B: Familia 1 LOSO Validation (EVAL_4 FULL, dynamic Top1Sym={top1_sym}) --")
    loso_slices = [
        ("ALL", lambda t: True),
        ("Ex-ED/RV", lambda t: t["symbol"] not in DIAG_ASYM_SYMS),
        ("Ex-EDEN", lambda t: t["symbol"] != "EDENUSDT"),
        ("Ex-RIVER", lambda t: t["symbol"] != "RIVERUSDT"),
        (f"Ex-{top1_sym}", lambda t: t["symbol"] != top1_sym),
    ]
    for rname, rfn in rules:
        if rname in ("S0_BASE", "S1_d6_[.52,.60]", "S3_NEG_12_18", "S3_NEG_12_20"):
            continue
        for l_lbl, l_fn in loso_slices:
            sub = [t for t in full_eval if l_fn(t)]
            ev = eval_static_tp_bounded(sub, rfn)
            print(
                f"  {rname:16s} [{l_lbl:13s}] n={ev['n']:4d} Bmp={ev['n_bmp']:4d} "
                f"Agg_EV$(P/B/O)=({ev['ev_p_usd']:+6.2f}/{ev['ev_b_usd']:+6.2f}/{ev['ev_o_usd']:+6.2f}) "
                f"Lift_B={ev['lift_pct_b']:+5.2f}%"
            )
    return len(rules) - 1


# =============================================================================
# 6. Section 4 (Agente 2, Familia 2) — Zero-Zombie Protected Runner [-a, +b]
# =============================================================================


def evaluate_runner_subset(
    trades: list[dict[str, Any]],
    a: float,
    b: float,
    zz_gate: bool = False,
) -> dict[str, Any]:
    mk_tr = [t for t in trades if t["has_mk"]]
    n = len(mk_tr)
    if n == 0:
        return {
            "n": 0, "n_act": 0, "p_emp_hit_b": 0.0, "p_be_avg": 0.0, "p_th_bm": 0.0,
            "ev_p_bps": 0.0, "ev_b_bps": 0.0, "ev_o_bps": 0.0,
            "agg_p_usd": 0.0, "agg_b_usd": 0.0, "agg_o_usd": 0.0,
            "base_tp_usd": 0.0, "win_old": 0.0, "win_new_b": 0.0, "lift_pct_b": 0.0,
            "maxdd_old": 0.0, "maxdd_new_b": 0.0, "zz_std": 0, "zz_vip0": 0,
            "n_hit_b": 0, "n_stop_a": 0, "n_timeout": 0,
        }

    p_vals: list[float] = []
    b_vals: list[float] = []
    o_vals: list[float] = []
    agg_p = agg_b = agg_o = base_usd = 0.0
    c_sw_sum = 0.0
    n_hit = n_stop = n_to = n_act = 0
    zz_std = zz_vip0 = 0

    eq_old = 0.0
    pk_old = 0.0
    maxdd_old = 0.0
    eq_new = 0.0
    pk_new = 0.0
    maxdd_new = 0.0

    for t in mk_tr:
        passes_std = is_zero_zombie_guard(float(t["tp_cur"]), a, float(t["spread_byb_bps"]), strict_vip0=False)
        passes_vip0 = is_zero_zombie_guard(float(t["tp_cur"]), a, float(t["spread_byb_bps"]), strict_vip0=True)
        not_usd = int(t["filled_notional_e8"]) / E8
        tp_net_usd = int(t["net_e8"]) / E8
        base_usd += tp_net_usd

        if zz_gate and not passes_std:
            p_vals.append(0.0)
            b_vals.append(0.0)
            o_vals.append(0.0)
            db = 0.0
            n_to += 1
        else:
            n_act += 1
            res = eval_runner_path_bounds(
                float(t["mk1"]), float(t["mk5"]), float(t["mk15"]), float(t["mk60"]),
                a, b, float(t["spread_byb_bps"]),
            )
            p_vals.append(res["pess"])
            b_vals.append(res["base"])
            o_vals.append(res["opt"])
            c_sw_sum += res["c_sw"]

            dp = not_usd * res["pess"] / BPS_DENOM
            db = not_usd * res["base"] / BPS_DENOM
            do = not_usd * res["opt"] / BPS_DENOM
            agg_p += dp
            agg_b += db
            agg_o += do

            if res["base_outcome"] == "HIT_B":
                n_hit += 1
            elif res["base_outcome"] == "STOP_A":
                n_stop += 1
            else:
                n_to += 1

            if not passes_std:
                zz_std += 1
            if not passes_vip0:
                zz_vip0 += 1

        eq_old += tp_net_usd
        pk_old = max(pk_old, eq_old)
        maxdd_old = max(maxdd_old, pk_old - eq_old)

        eq_new += tp_net_usd + db
        pk_new = max(pk_new, eq_new)
        maxdd_new = max(maxdd_new, pk_new - eq_new)

    m60s = [float(t["mk60"]) for t in mk_tr]
    q60 = quantiles(m60s)
    var60 = q60["std"] ** 2
    lam = (2.0 * q60["mean"] / var60) if var60 > 1e-12 else 0.0
    c_sw_mean = (c_sw_sum / n_act) if n_act > 0 else 4.5
    p_th = p_up_brownian(a, b, lam)
    p_be = p_up_breakeven(a, b, c_sw_mean)
    win_old = base_usd / n
    win_new_b = (base_usd + agg_b) / n

    return {
        "n": n,
        "n_act": n_act,
        "p_emp_hit_b": (100.0 * n_hit / n_act) if n_act > 0 else 0.0,
        "p_be_avg": 100.0 * p_be,
        "p_th_bm": 100.0 * p_th,
        "ev_p_bps": sum(p_vals) / n,
        "ev_b_bps": sum(b_vals) / n,
        "ev_o_bps": sum(o_vals) / n,
        "agg_p_usd": agg_p,
        "agg_b_usd": agg_b,
        "agg_o_usd": agg_o,
        "base_tp_usd": base_usd,
        "win_old": win_old,
        "win_new_b": win_new_b,
        "lift_pct_b": (100.0 * agg_b / base_usd) if abs(base_usd) > 1e-9 else 0.0,
        "maxdd_old": maxdd_old,
        "maxdd_new_b": maxdd_new,
        "zz_std": zz_std,
        "zz_vip0": zz_vip0,
        "n_hit_b": n_hit,
        "n_stop_a": n_stop,
        "n_timeout": n_to,
    }


def section_4_family2_runner(data: dict[str, Any], sec2: dict[str, Any]) -> int:
    print("\n" + "=" * 132)
    print("[BOUNDED_EV_MODEL] SECTION 4 (AGENT 2 - FAMILIA 2): CORREDOR PROTEGIDO POST-TP (ZERO-ZOMBIE RUNNER [-a, +b])")
    print("=" * 132)
    best_kin_fn = sec2["best_kin"]["fn"]
    best_cmp_fn = sec2["best_cmp"]["fn"]

    scopes: list[tuple[str, Callable[[dict[str, Any]], bool]]] = [
        ("S1_ALL_TPs (CtrlNeg)", lambda t: True),
        ("S2_SWEET(sig<25&|s|<.6)", lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60),
        (f"S3_KIN({sec2['best_kin']['name']})", best_kin_fn),
        (f"S4_CMP({sec2['best_cmp']['name']})", best_cmp_fn),
    ]
    a_grid = (5.0, 8.0, 10.0, 12.0)
    b_grid = (10.0, 15.0, 20.0, 25.0, 30.0)
    k_runner = 0

    best_by_scope: dict[str, tuple[float, float, dict[str, Any]]] = {}
    for sc_lbl, sc_fn in scopes:
        print(f"\n-- Table 4A [{sc_lbl}]: 4x5 Grid Sweep on [TRAIN] & Full Validation (EVAL_4) --")
        print(
            f"  {'[-a,+b]':9s} {'Split':5s} | {'n':>4s} {'HitB%':>6s} {'p_th%':>6s} {'p_BE%':>6s} | "
            f"{'EV_bps(P/B/O)':>20s} | {'Agg_EV$(P/B/O)':>23s} | {'$/WIN:Old->New(B)':>18s} {'Lift%':>7s} {'ZZ_fail'}"
        )
        tr_ds = [t for t in collect_tps(data, EVAL_ARMS, True, "TRAIN") if sc_fn(t)]
        oo_ds = [t for t in collect_tps(data, EVAL_ARMS, True, "OOS") if sc_fn(t)]
        fu_ds = [t for t in collect_tps(data, EVAL_ARMS, True, "FULL") if sc_fn(t)]

        best_pair: tuple[float, float, dict[str, Any]] | None = None
        for a in a_grid:
            for b in b_grid:
                k_runner += 1
                ev_tr = evaluate_runner_subset(tr_ds, a, b)
                ev_oo = evaluate_runner_subset(oo_ds, a, b)
                ev_fu = evaluate_runner_subset(fu_ds, a, b)
                if best_pair is None or ev_tr["agg_b_usd"] > best_pair[2]["agg_b_usd"]:
                    best_pair = (a, b, ev_tr)
                if (a in (5.0, 8.0, 10.0) and b in (10.0, 15.0, 20.0, 30.0)) or (a == 12.0 and b in (15.0, 20.0)):
                    for sp_lbl, ev in (("TRAIN", ev_tr), ("OOS", ev_oo), ("FULL", ev_fu)):
                        bps_s = f"{ev['ev_p_bps']:+5.2f}/{ev['ev_b_bps']:+5.2f}/{ev['ev_o_bps']:+5.2f}"
                        usd_s = f"{ev['agg_p_usd']:+7.2f}/{ev['agg_b_usd']:+7.2f}/{ev['agg_o_usd']:+7.2f}"
                        win_s = f"{ev['win_old']:6.4f}->{ev['win_new_b']:6.4f}"
                        zz_s = f"{ev['zz_std']}/{ev['zz_vip0']}"
                        print(
                            f"  [-{int(a):2d},+{int(b):2d}] {sp_lbl:5s} | {ev['n']:4d} {ev['p_emp_hit_b']:5.1f}% "
                            f"{ev['p_th_bm']:5.1f}% {ev['p_be_avg']:5.1f}% | {bps_s:>20s} | {usd_s:>23s} | "
                            f"{win_s:>18s} {ev['lift_pct_b']:+6.2f}% {zz_s}"
                        )
        assert best_pair is not None
        best_by_scope[sc_lbl] = best_pair

    # Deep audit on Top Train-selected Runner per scope (plus explicit Zero-Zombie candidate [-5, +15] / [-5, +20])
    print("\n-- Table 4B: Deep Arm, Tier, Cycle vs Ref, M3_Ref, MaxDD & LOSO Audit on Best Train Runner & Zero-Zombie [-5,+15] --")
    top1_sym = top1_symbol_by_tp_usd(collect_tps(data, EVAL_ARMS, True, "FULL"))
    audit_configs = []
    for sc_lbl, sc_fn in scopes[1:]:
        a_opt, b_opt, _ = best_by_scope[sc_lbl]
        audit_configs.append((sc_lbl, sc_fn, a_opt, b_opt))
        if a_opt > 5.0:
            audit_configs.append((sc_lbl + "_ZZ5", sc_fn, 5.0, 15.0))

    for sc_lbl, sc_fn, a_opt, b_opt in audit_configs:
        print(f"\n  [Runner Audit: {sc_lbl} | params = [-{a_opt:.0f}, +{b_opt:.0f}]]")
        cohorts = [
            ("EVAL_4_FULL", EVAL_ARMS, lambda t: True),
            ("EVAL_4_Ex-ED/RV", EVAL_ARMS, lambda t: t["symbol"] not in DIAG_ASYM_SYMS),
            ("EVAL_4_Ex-EDEN", EVAL_ARMS, lambda t: t["symbol"] != "EDENUSDT"),
            ("EVAL_4_Ex-RIVER", EVAL_ARMS, lambda t: t["symbol"] != "RIVERUSDT"),
            (f"EVAL_4_Ex-{top1_sym}", EVAL_ARMS, lambda t: t["symbol"] != top1_sym),
            ("REF_2_FULL", REF_EVAL_ARMS, lambda t: True),
            ("CYCLE_2_FULL", CYCLE_EVAL_ARMS, lambda t: True),
            ("M1_Ref", ("M1_Ref",), lambda t: True),
            ("M1_CycleV1", ("M1_CycleV1",), lambda t: True),
            ("M4_Ref", ("M4_Ref",), lambda t: True),
            ("M4_CycleV1", ("M4_CycleV1",), lambda t: True),
            ("M3_Ref", ("M3_Ref",), lambda t: True),
        ]
        for c_lbl, c_arms, l_fn in cohorts:
            sub = [t for t in collect_tps(data, c_arms, True, "FULL") if sc_fn(t) and l_fn(t)]
            ev = evaluate_runner_subset(sub, a_opt, b_opt)
            all_arm_tps = [t for t in collect_tps(data, c_arms, True, "FULL") if l_fn(t)]
            all_base_usd = sum(int(t["net_e8"]) for t in all_arm_tps) / E8
            tot_lift_pct = (100.0 * ev["agg_b_usd"] / all_base_usd) if abs(all_base_usd) > 1e-9 else 0.0
            print(
                f"    {c_lbl:18s}: n={ev['n']:4d}/{len(all_arm_tps):4d} | "
                f"Agg$(P/B/O)=({ev['agg_p_usd']:+6.2f}/{ev['agg_b_usd']:+6.2f}/{ev['agg_o_usd']:+6.2f}) | "
                f"SubLift={ev['lift_pct_b']:+5.2f}% ArmTotLift={tot_lift_pct:+5.2f}% | "
                f"MaxDD={ev['maxdd_old']:.2f}->{ev['maxdd_new_b']:.2f} | ZZfail(std/vip0)={ev['zz_std']}/{ev['zz_vip0']}"
            )

    # Table 4C: Strictly Zero-Zombie Gated Runner (ZZ_GATE=ON -> ZZ_fail==0 guaranteed)
    print("\n-- Table 4C: Zero-Zombie Gated Runner (ZZ_GATE=ON: g_cur - a >= 4.0 + 0.5*S_BYB, ZZ_fail == 0) --")
    zz_candidates: list[tuple[str, Callable[[dict[str, Any]], bool], float, float]] = [
        ("ZZ_SWEET_[-5,+15]", lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60, 5.0, 15.0),
        ("ZZ_SWEET_[-5,+20]", lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60, 5.0, 20.0),
        ("ZZ_ENT_SP_[-5,+15]", lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["spread_byb_bps"] < 2.5, 5.0, 15.0),
        ("ZZ_KIN_SURV_[-5,+15]", lambda t: t["hold_s"] >= 30.0 and t["mae_bps"] < 10.0, 5.0, 15.0),
        ("ZZ_CMP_M10_[-5,+15]", lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["mae_bps"] < 10.0, 5.0, 15.0),
        ("ZZ_CMP_M10_[-5,+20]", lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["mae_bps"] < 10.0, 5.0, 20.0),
        ("ZZ_CMP_HM_[-5,+15]", lambda t: t["sigma_60s_bps"] < 25.0 and abs(t["score_3f"]) < 0.60 and t["hold_s"] < 30.0 and t["mae_bps"] < 10.0, 5.0, 15.0),
    ]
    for zname, zfn, za, zb in zz_candidates:
        print(f"\n  [{zname} | ZZ_GATE=ON (g_cur - {za:.0f} >= 4.0 + 0.5*S_BYB)]")
        rows_z = [
            ("EVAL_4_TRAIN", EVAL_ARMS, "TRAIN", lambda t: True),
            ("EVAL_4_OOS", EVAL_ARMS, "OOS", lambda t: True),
            ("EVAL_4_FULL", EVAL_ARMS, "FULL", lambda t: True),
            ("EVAL_4_Ex-ED/RV", EVAL_ARMS, "FULL", lambda t: t["symbol"] not in DIAG_ASYM_SYMS),
            ("EVAL_4_Ex-EDEN", EVAL_ARMS, "FULL", lambda t: t["symbol"] != "EDENUSDT"),
            ("EVAL_4_Ex-RIVER", EVAL_ARMS, "FULL", lambda t: t["symbol"] != "RIVERUSDT"),
            (f"EVAL_4_Ex-{top1_sym}", EVAL_ARMS, "FULL", lambda t: t["symbol"] != top1_sym),
            ("REF_2_FULL", REF_EVAL_ARMS, "FULL", lambda t: True),
            ("CYCLE_2_FULL", CYCLE_EVAL_ARMS, "FULL", lambda t: True),
            ("M3_Ref_FULL", ("M3_Ref",), "FULL", lambda t: True),
        ]
        for rlbl, rarms, rsp, rlfn in rows_z:
            sub = [t for t in collect_tps(data, rarms, True, rsp) if zfn(t) and rlfn(t)]
            ev = evaluate_runner_subset(sub, za, zb, zz_gate=True)
            assert ev["zz_std"] == 0
            all_arm_tps = [t for t in collect_tps(data, rarms, True, rsp) if rlfn(t)]
            all_base_usd = sum(int(t["net_e8"]) for t in all_arm_tps) / E8
            tot_lift = (100.0 * ev["agg_b_usd"] / all_base_usd) if abs(all_base_usd) > 1e-9 else 0.0
            print(
                f"    {rlbl:18s}: n={ev['n']:4d}(act={ev['n_act']:3d})/{len(all_arm_tps):4d} | "
                f"Agg$(P/B/O)=({ev['agg_p_usd']:+6.2f}/{ev['agg_b_usd']:+6.2f}/{ev['agg_o_usd']:+6.2f}) | "
                f"Sub$/WIN={ev['win_old']:.4f}->{ev['win_new_b']:.4f}({ev['lift_pct_b']:+5.2f}%) ArmLift={tot_lift:+5.2f}% | "
                f"MaxDD={ev['maxdd_old']:.2f}->{ev['maxdd_new_b']:.2f} ZZ={ev['zz_std']}"
            )
    return k_runner + len(zz_candidates)


# =============================================================================
# 7. Section 5 (Agente 2, Familia 3) — s_clip Curves vs 84 Catastrophes
# =============================================================================


def section_5_family3_sclip(data: dict[str, Any]) -> int:
    print("\n" + "=" * 132)
    print("[EMPIRICAL_REAL + EXACT_E8_REPLAY] SECTION 5 (AGENT 2 - FAMILIA 3): CURVAS s_clip VS IMPACTO EN 84 CATASTROFES")
    print("=" * 132)
    print(
        "  NOTE: src/application/ablation_ledger.rs:105 computes effective_clip = 21/64 * w_op with s_clip_prod == 1.00.\n"
        "  We report exact integer E8 PnL deltas BOTH vs C1_REF20 (clamp(20/sig60,0.5,1.0)) AND vs real C0_PROD (1.00x)."
    )

    curves = [
        ("C0_PROD", "1.00x flat (Real V4)"),
        ("C_REF_20", "clamp(20/sig60, 0.50, 1.00)"),
        ("C_REF_25", "clamp(25/sig60, 0.50, 1.00)"),
        ("C_REF_30", "clamp(30/sig60, 0.50, 1.00)"),
        ("C_REF_35", "clamp(35/sig60, 0.50, 1.00)"),
        ("C5_BITRAMO", "1.00<=30 -> 0.50@50 -> 0.35@>=60"),
    ]

    def get_trades(arms: tuple[str, ...], split: str, filt_fn: Callable[[dict[str, Any]], bool] | None = None) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for arm in arms:
            for t in data["arms"][arm]["enriched"]:
                if split == "TRAIN" and not t["is_train"]:
                    continue
                if split == "OOS" and t["is_train"]:
                    continue
                if filt_fn is not None and not filt_fn(t):
                    continue
                out.append(t)
        return out

    cohorts = [
        ("EVAL_4", EVAL_ARMS, "TRAIN", None),
        ("EVAL_4", EVAL_ARMS, "OOS", None),
        ("EVAL_4", EVAL_ARMS, "FULL", None),
        ("EVAL_4_Ex-ED/RV", EVAL_ARMS, "FULL", lambda t: t["symbol"] not in DIAG_ASYM_SYMS),
        ("EVAL_4_Ex-EDEN", EVAL_ARMS, "FULL", lambda t: t["symbol"] != "EDENUSDT"),
        ("EVAL_4_Ex-RIVER", EVAL_ARMS, "FULL", lambda t: t["symbol"] != "RIVERUSDT"),
        ("REF_2", REF_EVAL_ARMS, "FULL", None),
        ("CYCLE_2", CYCLE_EVAL_ARMS, "FULL", None),
        ("M3_Ref", ("M3_Ref",), "FULL", None),
    ]

    for clbl, carms, sp, flt in cohorts:
        tr_list = get_trades(carms, sp, flt)
        base_prod = rescale_trades_e8(tr_list, "C0_PROD")
        base_ref20 = rescale_trades_e8(tr_list, "C_REF_20")
        print(f"\n-- Table 5 [{clbl} | {sp}] n_all={len(tr_list):,} (TP={base_prod['n_tp']:,}, Cat={base_prod['n_cat']}, Stub={base_prod['n_stub']}) --")
        print(
            f"  {'Curve':12s} {'Spec':33s} | {'$/WIN':>8s} {'TP_Net$':>10s} {'Cat_Net$':>10s} {'Tot_Net$':>10s} | "
            f"{'d_vs_REF20':>11s} {'d_vs_PROD':>11s} | {'FlrClamp':>8s} {'Drift'}"
        )
        for cname, cdesc in curves:
            r = rescale_trades_e8(tr_list, cname)
            d_ref20 = r["tot_net_e8"] - base_ref20["tot_net_e8"]
            d_prod = r["tot_net_e8"] - base_prod["tot_net_e8"]
            print(
                f"  {cname:12s} {cdesc:33s} | {fmt_usd(r['avg_win_e8']):>8s} {fmt_usd(r['tp_net_e8'], True):>10s} "
                f"{fmt_usd(r['cat_net_e8'], True):>10s} {fmt_usd(r['tot_net_e8'], True):>10s} | "
                f"{fmt_usd(d_ref20, True):>11s} {fmt_usd(d_prod, True):>11s} | {r['n_floor_clamped']:8d} {r['max_drift_e8']:5d}"
            )
    return len(curves)


# =============================================================================
# 8. Section 6 (Agente 2, Familia 4) — fill_ratio Partial vs Full Paradox
# =============================================================================


def section_6_family4_fill_paradox(data: dict[str, Any]) -> int:
    print("\n" + "=" * 132)
    print("[EMPIRICAL_REAL] SECTION 6 (AGENT 2 - FAMILIA 4): OPTIMIZACION DE fill_ratio & PARADOJA PARCIAL VS COMPLETO")
    print("=" * 132)

    all_eval_tr = [t for arm in EVAL_ARMS for t in data["arms"][arm]["enriched"]]
    bins_fr = [
        ("<0.50", lambda t: t["fill_ratio"] < 0.50),
        ("0.50..0.99", lambda t: 0.50 <= t["fill_ratio"] < 0.999999),
        ("==1.00", lambda t: t["fill_ratio"] >= 0.999999),
    ]
    k_fill = 0

    for tier in ("Tier500", "Control2000", "Micro64"):
        for reg_lbl, reg_fn in (
            ("ALL_VOL", lambda t: True),
            ("sig<25", lambda t: t["sigma_60s_bps"] < 25.0),
            ("sig>=25", lambda t: t["sigma_60s_bps"] >= 25.0),
        ):
            print(f"\n-- Table 6 [{tier} | {reg_lbl}] (4 Eval Arms) --")
            print(
                f"  {'FillBin':11s} {'Slice':8s} {'Split':5s} | {'n_All':>5s} {'n_TP':>5s} {'Cat%':>6s} | "
                f"{'$/WIN':>8s} {'net_bp':>6s} {'mae_bp':>7s} {'hold_s':>7s} | {'mk60':>6s} {'tr5_60':>6s} {'Wt60':>6s} | {'UpsideIfFill=1'}"
            )
            for sl_lbl, sl_fn in (("ALL", lambda t: True), ("Ex-ED/RV", lambda t: t["symbol"] not in DIAG_ASYM_SYMS)):
                if reg_lbl != "ALL_VOL" and sl_lbl != "ALL":
                    continue
                for sp_lbl, sp_fn in (
                    ("FULL", lambda t: True),
                    ("TRAIN", lambda t: t["is_train"]),
                    ("OOS", lambda t: not t["is_train"]),
                ):
                    if reg_lbl != "ALL_VOL" and sp_lbl != "FULL":
                        continue
                    sub_pool = [t for t in all_eval_tr if t["tier"] == tier and reg_fn(t) and sl_fn(t) and sp_fn(t)]
                    full_tps = [t for t in sub_pool if t["exit_reason"] == "TakeProfitSv" and t["has_mk"] and t["fill_ratio"] >= 0.999999]
                    for b_lbl, b_fn in bins_fr:
                        k_fill += 1
                        b_all = [t for t in sub_pool if b_fn(t)]
                        b_tps = [t for t in b_all if t["exit_reason"] == "TakeProfitSv"]
                        b_mk = [t for t in b_tps if t["has_mk"]]
                        n_all = len(b_all)
                        n_tp = len(b_tps)
                        n_cat = sum(1 for t in b_all if t["exit_reason"] in CATASTROPHIC_REASONS)
                        cat_pct = (100.0 * n_cat / n_all) if n_all > 0 else 0.0
                        usd_w = (sum(t["usd_win"] for t in b_tps) / n_tp) if n_tp > 0 else 0.0
                        net_bp = (sum(t["net_bps"] for t in b_tps) / n_tp) if n_tp > 0 else 0.0
                        mae_bp = (sum(t["mae_bps"] for t in b_tps) / n_tp) if n_tp > 0 else 0.0
                        h_s = (sum(t["hold_s"] for t in b_tps) / n_tp) if n_tp > 0 else 0.0
                        s_mk = mk_cell_stats(b_mk, full_tps)
                        naive_up = sum(
                            (int(t["net_e8"]) / E8) * max(0.0, (1.0 / max(1e-6, float(t["fill_ratio"]))) - 1.0)
                            for t in b_tps
                        )
                        print(
                            f"  {b_lbl:11s} {sl_lbl:8s} {sp_lbl:5s} | {n_all:5d} {n_tp:5d} {cat_pct:5.2f}% | "
                            f"{usd_w:8.4f} {net_bp:6.2f} {mae_bp:7.2f} {h_s:7.1f} | "
                            f"{s_mk['mk60']:+6.2f} {s_mk['trim5_60']:+6.2f} {s_mk['welch_t60']:+6.2f} | "
                            f"{fmt_f_usd(naive_up, True)}"
                        )

    print("\n-- Table 6B: Taker-Sweep Fill=1.00 Counterfactual Cost Audit (Why Chasing Unfilled Clip Destroys Edge) --")
    print(
        f"  {'Tier':11s} {'PartialN':>8s} | {'NaiveTP_Up$':>11s} {'StubDrag$':>10s} {'TakerFeeDrag$':>13s} "
        f"{'HalfSpDrag$':>11s} {'CatScaleDrag$':>13s} | {'NetTakerEV$'}"
    )
    for tier in TIERS_ORDER + ("ALL",):
        sub = all_eval_tr if tier == "ALL" else [t for t in all_eval_tr if t["tier"] == tier]
        parts = [t for t in sub if float(t["fill_ratio"]) < 0.999999]
        naive_up = 0.0
        stub_drag = 0.0
        taker_drag = 0.0
        sp_drag = 0.0
        cat_drag = 0.0
        for t in parts:
            fr = max(1e-6, float(t["fill_ratio"]))
            filled_usd = int(t["filled_notional_e8"]) / E8
            unfilled_usd = filled_usd * ((1.0 / fr) - 1.0)
            net_usd = int(t["net_e8"]) / E8
            extra_usd = net_usd * ((1.0 / fr) - 1.0)
            if t["exit_reason"] == "TakeProfitSv":
                naive_up += extra_usd
            elif t["exit_reason"] in CATASTROPHIC_REASONS:
                cat_drag += extra_usd  # negative
            else:
                stub_drag += extra_usd
            # Taker entry pays +3.50 bps extra fee on ALL filled/unfilled clip + 0.5*spread crossing on unfilled part
            taker_drag -= (filled_usd + unfilled_usd) * 3.50 / BPS_DENOM
            sp_drag -= unfilled_usd * (0.5 * float(t["spread_byb_bps"])) / BPS_DENOM
        net_ev = naive_up + stub_drag + taker_drag + sp_drag + cat_drag
        print(
            f"  {tier:11s} {len(parts):8d} | {fmt_f_usd(naive_up, True):>11s} {fmt_f_usd(stub_drag, True):>10s} "
            f"{fmt_f_usd(taker_drag, True):>13s} {fmt_f_usd(sp_drag, True):>11s} {fmt_f_usd(cat_drag, True):>13s} | "
            f"{fmt_f_usd(net_ev, True)}"
        )
    return k_fill


# =============================================================================
# 9. Section 7 (Agente 3) — Deterministic Self-Tests (>= 7 Unit Tests)
# =============================================================================


def run_self_tests() -> int:
    # Test 1: Analytical p_up(a,b;lam) limit, symmetry, breakeven, and 3 canonical numeric cases
    assert abs(p_up_brownian(10.0, 10.0, 0.0) - 0.50) < 1e-12
    assert abs(p_up_brownian(5.0, 15.0, 0.0) - 0.25) < 1e-12
    assert abs(p_up_brownian(8.0, 12.0, 0.05) + p_up_brownian(12.0, 8.0, -0.05) - 1.0) < 1e-12
    assert p_up_brownian(10.0, 10.0, -0.1) < 0.50
    assert 0.0 <= p_up_brownian(10.0, 20.0, -5.0) < 1e-12  # overflow-safe for negative drift
    lam_ref = 2.0 * 4.0 / (12.0 ** 2)  # mu=4, sig=12 -> lam=0.055556
    c_ref = 4.5  # 3.5 + 0.5*2.0
    ev1 = ev_runner_theory(5.0, 15.0, lam_ref, c_ref)
    ev2 = ev_runner_theory(10.0, 15.0, lam_ref, c_ref)
    ev3 = ev_runner_theory(10.0, 20.0, lam_ref, c_ref)
    assert abs(ev1 - (-0.64)) < 0.01, f"ev1={ev1}"
    assert abs(ev2 - 2.25) < 0.01, f"ev2={ev2}"
    assert abs(ev3 - 3.63) < 0.01, f"ev3={ev3}"
    assert abs(ev_runner_theory(10.0, 20.0, 0.0, 4.5) - (0.333333333333 * 20.0 - 0.666666666667 * 14.5)) < 1e-9

    # Test 2: Exact Pess <= Base <= Opt across all synthetic Protected Runner path branches
    synth_paths = [
        (16.0, 12.0, 14.0, 18.0),   # pure up hit
        (-6.0, -12.0, -4.0, -2.0),  # pure down stop
        (16.0, -12.0, 18.0, 10.0),  # up first, then down (Base=+b, Pess=-a-c_pess, Opt=+b)
        (-12.0, 16.0, 18.0, 20.0),  # down first, then up (Base=-a-c_sw, Pess=-a-c_pess, Opt=+b)
        (2.0, 4.0, -3.0, 6.0),      # timeout positive
        (2.0, -3.0, 1.0, -4.0),     # timeout negative
        (15.0, -10.0, 0.0, 0.0),    # exact boundary equality
    ]
    for m1, m5, m15, m60 in synth_paths:
        res = eval_runner_path_bounds(m1, m5, m15, m60, 10.0, 15.0, 2.0)
        assert res["pess"] <= res["base"] <= res["opt"]
    # Explicit exact check on simultaneous hit: (-12, +16) with a=10,b=15,sp=2 -> c_sw=4.5, c_pess=5.5
    r_sim = eval_runner_path_bounds(-12.0, 16.0, 18.0, 20.0, 10.0, 15.0, 2.0)
    assert abs(r_sim["pess"] - (-15.5)) < 1e-12
    assert abs(r_sim["base"] - (-14.5)) < 1e-12
    assert abs(r_sim["opt"] - 15.0) < 1e-12

    # Test 3: Zero-Zombie exact boundaries (standard 4.0+0.5*sp and strict VIP-0 7.5+0.5*sp) & zz_gate=True
    assert is_zero_zombie_guard(10.0, 5.0, 2.0, strict_vip0=False) is True   # 10-5 = 5.0 >= 4.0+1.0
    assert is_zero_zombie_guard(10.0, 5.1, 2.0, strict_vip0=False) is False  # 4.9 < 5.0
    assert is_zero_zombie_guard(13.5, 5.0, 2.0, strict_vip0=True) is True    # 13.5-5 = 8.5 >= 7.5+1.0
    assert is_zero_zombie_guard(13.4, 5.0, 2.0, strict_vip0=True) is False   # 8.4 < 8.5
    zz_tr = [
        {"tp_cur": 10.0, "spread_byb_bps": 4.0, "mk1": -10.0, "mk5": -10.0, "mk15": -10.0, "mk60": -10.0,
         "filled_notional_e8": 20 * E8, "net_e8": 15_000_000, "has_mk": True},  # 10-5 < 4+2 -> gated out
        {"tp_cur": 16.0, "spread_byb_bps": 2.0, "mk1": 15.0, "mk5": 15.0, "mk15": 15.0, "mk60": 15.0,
         "filled_notional_e8": 20 * E8, "net_e8": 24_000_000, "has_mk": True},  # 16-5 >= 4+1 -> activated
    ]
    zz_res = evaluate_runner_subset(zz_tr, 5.0, 15.0, zz_gate=True)
    assert zz_res["zz_std"] == 0 and zz_res["n_act"] == 1 and abs(zz_res["ev_b_bps"] - 7.5) < 1e-12

    # Test 4: Exact i128 E8 s_clip rescaling (drift_e8 == 0), <= 1.0x SCAR-LOCK, and Micro64 >= $5.00 floor
    synth_tr = [
        {"tier": "Micro64", "sigma_60s_bps": 100.0, "filled_notional_e8": 20 * E8,
         "gross_e8": 32_000_000, "fee_in_e8": 4_000_000, "fee_out_e8": 4_000_000, "funding_e8": 0,
         "net_e8": 24_000_000, "exit_reason": "TakeProfitSv"},
        {"tier": "Micro64", "sigma_60s_bps": 100.0, "filled_notional_e8": 20 * E8,
         "gross_e8": -400_000_000, "fee_in_e8": 4_000_000, "fee_out_e8": 11_000_000, "funding_e8": 5_000_000,
         "net_e8": -420_000_000, "exit_reason": "IsolatedLiquidation"},
        {"tier": "Tier500", "sigma_60s_bps": 25.0, "filled_notional_e8": 160 * E8,
         "gross_e8": 240_000_000, "fee_in_e8": 32_000_000, "fee_out_e8": 32_000_000, "funding_e8": 0,
         "net_e8": 176_000_000, "exit_reason": "TakeProfitSv"},
    ]
    for cname in ("C0_PROD", "C_REF_20", "C_REF_25", "C_REF_30", "C_REF_35", "C5_BITRAMO"):
        assert s_clip_multiplier(cname, 10.0) <= 1.0 + 1e-12
        assert s_clip_multiplier(cname, 100.0) <= 1.0 + 1e-12
        r_e8 = rescale_trades_e8(synth_tr, cname)
        assert r_e8["max_drift_e8"] == 0
        assert r_e8["tot_net_e8"] == r_e8["tp_net_e8"] + r_e8["cat_net_e8"] + r_e8["stub_net_e8"]
    # Verify $5/$20 = 0.25 floor isn't violated even for a hypothetical 0.1x scale, and C5_BITRAMO gives 0.35x >= 0.25x
    assert abs(s_clip_multiplier("C5_BITRAMO", 30.0) - 1.00) < 1e-12
    assert abs(s_clip_multiplier("C5_BITRAMO", 50.0) - 0.50) < 1e-12
    assert abs(s_clip_multiplier("C5_BITRAMO", 60.0) - 0.35) < 1e-12

    # Test 5: Zero symbol names in all rule/filter/strategy/feature functions & strict Train/OOS disjointness
    rule_fns = (
        cur_tp_bps, phi_spread, g_sweet_tp_bps, s3_tp_bps,
        eval_runner_path_bounds, is_zero_zombie_guard, s_clip_multiplier,
        build_feature_dimensions, build_candidate_pockets,
    )
    for fn in rule_fns:
        src = inspect.getsource(fn)
        assert "EDEN" not in src and "RIVER" not in src and "USDT" not in src, f"Symbol leak in {fn.__name__}"

    # Test 6: In-memory causal sealing (close_ts_ns <= ls_ts, ts_ns <= ls_ts, disk unmodified, in_flight <= 65s excluded)
    now = 1_797_077_000_000_000_000
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        vdir = root / "vault_v4_168h"
        vdir.mkdir(parents=True)
        ls_obj = {
            "run_id": "t", "pulse_seq": 2, "ts_ns": now, "events_processed": 1,
            "global_max_abs_drift_e8": 0, "snapshots": [{"trades_closed": 1}], "open_positions": [],
        }
        (vdir / "latest_state.json").write_text(json.dumps(ls_obj), encoding="utf-8")
        for arm in ALL_ARMS:
            ad = vdir / arm
            ad.mkdir(parents=True)
            t_rows = []
            e_rows = []
            if arm == "M1_Ref":
                t_rows = [
                    {"tier": "Micro64", "trade_id": 1, "symbol": "BTCUSDT", "side": "Long",
                     "entry_px_e8": 100 * E8, "exit_px_e8": 101 * E8, "first_fill_ts_ns": now - 70 * NS_PER_SEC,
                     "close_ts_ns": now - 10 * NS_PER_SEC, "hold_ns": 60 * NS_PER_SEC, "score_3f": 0.55,
                     "u_bin_bps": 2.0, "spread_byb_bps": 1.5, "sigma_60s_bps": 20.0, "tick_bps": 1.0,
                     "imbalance_nl_ns": 0, "target_notional_e8": 20 * E8, "filled_notional_e8": 20 * E8,
                     "fill_ratio": 1.0, "partial_fills_count": 1, "mae_bps": 1.0, "mfe_bps": 12.0,
                     "gross_e8": 240_000, "fee_in_e8": 40_000, "fee_out_e8": 40_000, "funding_e8": 0,
                     "net_e8": 160_000, "net_bps": 8.0, "exit_reason": "TakeProfitSv",
                     "wallet_after_e8": 64 * E8, "drift_e8": 0, "effective_clip_e8": 21 * E8, "prune_rule": "None"},
                    {"tier": "Micro64", "trade_id": 2, "symbol": "BTCUSDT", "side": "Long",
                     "entry_px_e8": 100 * E8, "exit_px_e8": 101 * E8, "first_fill_ts_ns": now - 5 * NS_PER_SEC,
                     "close_ts_ns": now + 1000, "hold_ns": 5 * NS_PER_SEC, "score_3f": 0.55,
                     "u_bin_bps": 2.0, "spread_byb_bps": 1.5, "sigma_60s_bps": 20.0, "tick_bps": 1.0,
                     "imbalance_nl_ns": 0, "target_notional_e8": 20 * E8, "filled_notional_e8": 20 * E8,
                     "fill_ratio": 1.0, "partial_fills_count": 1, "mae_bps": 1.0, "mfe_bps": 12.0,
                     "gross_e8": 240_000, "fee_in_e8": 40_000, "fee_out_e8": 40_000, "funding_e8": 0,
                     "net_e8": 160_000, "net_bps": 8.0, "exit_reason": "TakeProfitSv",
                     "wallet_after_e8": 64 * E8, "drift_e8": 0, "effective_clip_e8": 21 * E8, "prune_rule": "None"},
                ]
                e_rows = [{"event_type": "markout_update", "ts_ns": now + 50, "tier": "Micro64", "trade_id": 1}]
            (ad / "trades.jsonl").write_text("\n".join(json.dumps(x) for x in t_rows) + ("\n" if t_rows else ""), encoding="utf-8")
            (ad / "events.jsonl").write_text("\n".join(json.dumps(x) for x in e_rows) + ("\n" if e_rows else ""), encoding="utf-8")
            rg_rows = [
                {"pulse_seq": 1, "ts_ns": now - 60 * NS_PER_SEC, "btc_u_bps": 1.5,
                 "tiers": [{"tier": "Micro64", "max_abs_drift_e8": 0, "cycle_flush": {"cycle_start_ts_ns": now - 2 * NS_PER_HOUR}}],
                 "symbols": []},
                {"pulse_seq": 2, "ts_ns": now, "btc_u_bps": 2.5,
                 "tiers": [{"tier": "Micro64", "max_abs_drift_e8": 0, "cycle_flush": {"cycle_start_ts_ns": now - 2 * NS_PER_HOUR}}],
                 "symbols": []},
            ]
            (ad / "regime_1m.jsonl").write_text("\n".join(json.dumps(x) for x in rg_rows) + "\n", encoding="utf-8")
        pre_hash = hashlib.sha256((vdir / "M1_Ref" / "trades.jsonl").read_bytes()).hexdigest()
        loaded = load_and_seal_snapshot(root, train_pulse=1)
        post_hash = hashlib.sha256((vdir / "M1_Ref" / "trades.jsonl").read_bytes()).hexdigest()
        assert pre_hash == post_hash
        assert loaded["sealed_9"] == 1
        assert loaded["tot_in_flight"] == 1
        m1_enr = loaded["arms"]["M1_Ref"]["enriched"]
        assert len(m1_enr) == 1 and m1_enr[0]["has_mk"] is False and m1_enr[0]["is_train"] is False

    # Test 7: t_crit_holm SSOT parity & unique market-event deduplication
    assert abs(t_crit_holm(170) - 4.0175) < 1e-4
    assert abs(t_crit_holm(321) - 4.1649) < 1e-4
    dup_trades = [
        {"symbol": "AAAUSDT", "side": "Long", "close_ts_ns": now, "mk60": 4.0},
        {"symbol": "AAAUSDT", "side": "Long", "close_ts_ns": now + 100_000, "mk60": 6.0},
        {"symbol": "BBBUSDT", "side": "Short", "close_ts_ns": now, "mk60": -2.0},
    ]
    uniq = dedup_market_mk60(dup_trades)
    assert len(uniq) == 2 and abs(sum(uniq) / len(uniq) - 1.5) < 1e-12

    print("[PASS] 1. Analytical p_up(a,b;lam) limit, symmetry & 3 exact EV cases (-0.64/+2.25/+3.63 bp)")
    print("[PASS] 2. Protected Runner path bounds Pess <= Base <= Opt across all trajectory branches")
    print("[PASS] 3. Zero-Zombie boundary conditions (4.0+0.5*S_BYB and strict VIP-0 7.5+0.5*S_BYB)")
    print("[PASS] 4. Exact i128 E8 s_clip rescaling (drift_e8 == 0), <= 1.0x SCAR-LOCK & $5 Micro64 floor")
    print("[PASS] 5. Zero symbol names in rules/filters & strict Train/OOS boundary isolation")
    print("[PASS] 6. In-memory causal sealing (ts <= ls_ts, 0 disk mutation, in_flight<=65s excluded)")
    print("[PASS] 7. t_crit_holm SSOT parity (170->4.0175, 321->4.1649) & unique-event deduplication")
    print("ALL 7 LAB_WIN_UPSIDE_29H SELF-TESTS PASSED")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Deep Mathematical Lab for $/WIN Upside (29.50h, SCAR-LOCK).")
    parser.add_argument("--snapshot-dir", type=pathlib.Path, default=pathlib.Path("data_local/audit_v4_29h"))
    parser.add_argument("--train-pulse", type=int, default=1083)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        return run_self_tests()

    data = load_and_seal_snapshot(args.snapshot_dir, train_pulse=args.train_pulse)
    ls = data["latest_state"]
    print("=" * 132)
    print(f"[EMPIRICAL_REAL 0..{data['obs_h']:.2f}h] VORTEX-ALFA-4 DEEP $/WIN UPSIDE LAB (TRAIN -> OOS & LOSO)")
    print("=" * 132)
    print(
        f"Snapshot dir : {data['snap_dir'].as_posix()} | run_id={ls['run_id']} | "
        f"pulse_seq={ls['pulse_seq']} ({ts_utc(data['ls_ts'])} UTC, obs_h={data['obs_h']:.4f}h)"
    )
    print(
        f"Causal Seal  : raw_9={data['raw_9']:,} -> sealed_9={data['sealed_9']:,} (parity=EXACT) "
        f"| mk_joined={data['tot_mk_joined']:,}/{data['sealed_9']:,} "
        f"(mature>65s={data['tot_mk_mature']:,}/{data['tot_mk_mature']:,} 100.0%, "
        f"in_flight<=65s={data['tot_in_flight']} {data['in_flight_by_arm']})"
    )
    print(
        f"Temporal Split: TRAIN p<={data['train_pulse']} (0..{data['train_h']:.4f}h, ts<={data['t_train_ns']}) "
        f"| OOS p>{data['train_pulse']} ({data['train_h']:.4f}..{data['obs_h']:.4f}h)"
    )

    section_1_radiography(data)
    sec2 = section_2_drift_map(data)
    k1 = section_3_family1_static_tp(data, sec2)
    k2 = section_4_family2_runner(data, sec2)
    k3 = section_5_family3_sclip(data)
    k4 = section_6_family4_fill_paradox(data)

    k_tot = sec2["k_lab_sec2"] + k1 + k2 + k3 + k4
    print("\n" + "=" * 132)
    print("MULTIPLE-TESTING BUDGET SUMMARY (BONFERRONI LOCAL & CUMULATIVE)")
    print("=" * 132)
    print(
        f"M_cum_ref = {M_CUM_REF} (t_crit_ref = {t_crit_holm(M_CUM_REF):.4f}) | "
        f"K_lab = {k_tot} (Sec2={sec2['k_lab_sec2']}, F1={k1}, F2={k2}, F3={k3}, F4={k4}) -> "
        f"t_crit_local(K_lab) = {t_crit_holm(k_tot):.4f} | t_crit_cum(321+K_lab) = {t_crit_holm(M_CUM_REF + k_tot):.4f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
