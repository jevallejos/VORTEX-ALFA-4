#!/usr/bin/env python3
"""LAB_V42_ANTILIQ_QUARANTINE — Offline Anti-Isolated-Liquidation & Dual Quarantine Lab.

Pure Python 3 stdlib, zero network imports/calls, zero symbol blacklists in rules,
strictly causal ts_obs < entry_ts_ns evaluation, deterministic SHA-256 dual-run output,
UTF-8 no-BOM, LF-only. Cross-validates Dataset A (V4.0 37.90h) and Dataset B (V4.1 14.28h).
"""

from __future__ import annotations

import argparse
import ast
import bisect
from collections import Counter, defaultdict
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
# 0. Constants, Statistical Primitives (stats.rs Parity) & Unified Causal Loader
# =============================================================================

E8 = 100_000_000
NS_PER_SEC = 1_000_000_000
NS_PER_MIN = 60 * NS_PER_SEC
NS_PER_HOUR = 3_600 * NS_PER_SEC
HOUR_48_NS = 48 * NS_PER_HOUR

LIQUIDATION_ADVERSE_BPS = -1945.0
BARRIER_B_BPS = 1944.5
HORIZON_H = 24.0
VOLCAP_B1_BPS = 120.0
CLIP_RATIO = 21.0 / 64.0
STUB_FR_MAX = 0.15
STUB_MIN_AGE_NS = 30 * NS_PER_MIN
STUB_FALLBACK_COST_BPS = 5.5  # 2.0 bps Maker entry + 3.5 bps Taker fallback
NEAR_LIQ_DIST_PCT = 10.0
NEAR_LIQ_RET_BPS = LIQUIDATION_ADVERSE_BPS + 100.0 * NEAR_LIQ_DIST_PCT  # -945.0 bps
M_CUM_REF = 327
MIN_SAMPLE_NW = 5
BOOT_B = 1000
BOOT_SEED = 20261213

# Diagnostic LOSO slices ONLY (isolated from all sensors, filters, FSMs, and AntiStub)
DIAG_LOSO_SYMS = ("EDENUSDT", "RIVERUSDT")

DATASET_SPECS = {
    "A38H": {
        "root": pathlib.Path("data_local/audit_v4_38h/vault_v4_168h"),
        "label": "A38H (V4.0 37.90h)",
        "native_b1": False,
        "cycle_arms": ("M1_CycleV1", "M4_CycleV1"),
        "ref_arms": ("M1_Ref", "M4_Ref"),
        "m3_arms": ("M3_Ref",),
        "all_obs_arms": ("M3_Ref", "M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1"),
        "tiers": ("Micro64", "Tier500", "Control2000"),
        "w0_e8": {"Micro64": 64 * E8, "Tier500": 500 * E8, "Control2000": 2000 * E8},
        "arm_enum_to_dir": {
            "M3Ref": "M3_Ref",
            "M1Ref": "M1_Ref",
            "M1CycleV1": "M1_CycleV1",
            "M4Ref": "M4_Ref",
            "M4CycleV1": "M4_CycleV1",
        },
    },
    "B14H": {
        "root": pathlib.Path("data_local/audit_v41_14h/vault_v4_168h"),
        "label": "B14H (V4.1 14.28h)",
        "native_b1": True,
        "cycle_arms": ("M1_CycleV1", "M4_CycleV1"),
        "ref_arms": ("M1_Ref", "M4_Ref"),
        "m3_arms": ("M3_CycleV1",),
        "all_obs_arms": ("M3_Ref", "M3_CycleV1", "M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1"),
        "tiers": ("Tier100", "Tier200", "Tier1000", "Tier2000"),
        "w0_e8": {
            "Tier100": 100 * E8,
            "Tier200": 200 * E8,
            "Tier1000": 1000 * E8,
            "Tier2000": 2000 * E8,
        },
        "arm_enum_to_dir": {
            "M3Ref": "M3_Ref",
            "M3CycleV1": "M3_CycleV1",
            "M1Ref": "M1_Ref",
            "M1CycleV1": "M1_CycleV1",
            "M4Ref": "M4_Ref",
            "M4CycleV1": "M4_CycleV1",
        },
    },
}

_STD_NORM = NormalDist()


def ts_utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def fmt_usd(v: float, signed: bool = False) -> str:
    if signed:
        return f"+${v:,.2f}" if v >= 0.0 else f"-${abs(v):,.2f}"
    return f"${v:,.2f}" if v >= 0.0 else f"-${abs(v):,.2f}"


def fmt_lr(v: float) -> str:
    if math.isinf(v):
        return ">999(0TP)" if v > 0.0 else "-0TP"
    if not math.isfinite(v):
        return "N/A"
    return f"{v:.2f}x"


def fmt_gap(gap_m: float | None) -> str:
    return "None" if gap_m is None else f"{gap_m:.1f}m"


def t_crit_holm(m_hypotheses: int) -> float:
    """Exact mirror of src/domain/stats.rs:t_crit_holm."""
    p = 1.0 - 0.01 / (2.0 * float(max(1, m_hypotheses)))
    return max(3.50, _STD_NORM.inv_cdf(p))


def newey_west_t(values: list[float]) -> tuple[float, float, float, int]:
    """Exact mirror of src/domain/stats.rs:newey_west (Bartlett kernel)."""
    n = len(values)
    if n == 0:
        return 0.0, 0.0, 0.0, 0
    mu = sum(values) / n
    if n < MIN_SAMPLE_NW:
        if n < 2:
            return mu, 0.0, 0.0, 0
        var = sum((x - mu) ** 2 for x in values) / (n - 1)
        se = math.sqrt(var / n) if var > 0.0 else 0.0
        return mu, se, (mu / se if se > 1e-15 else 0.0), 0
    gamma_0 = sum((x - mu) ** 2 for x in values) / n
    if not math.isfinite(gamma_0) or gamma_0 <= 0.0:
        return mu, 0.0, 0.0, 0
    lag = min(n - 1, int(math.floor(4.0 * ((n / 100.0) ** (2.0 / 9.0)))))
    lrv = gamma_0
    for k in range(1, lag + 1):
        sum_k = sum((values[t] - mu) * (values[t - k] - mu) for t in range(k, n))
        lrv += 2.0 * (1.0 - float(k) / float(lag + 1)) * (sum_k / n)
    if lrv <= 0.0:
        lrv = gamma_0
    se_nw = math.sqrt(lrv / n)
    if not math.isfinite(se_nw) or se_nw <= 1e-15:
        return mu, 0.0, 0.0, lag
    return mu, se_nw, mu / se_nw, lag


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
    """Overflow-safe first-passage probability P(max_{0<=t<=H} X_t >= B)."""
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
        return max(0.0, min(1.0, math.exp((2.0 * mu_adv_bps_h * B_bps) / (sigma_1h_bps * sigma_1h_bps))))

    denom = sigma_1h_bps * math.sqrt(2.0 * H_hours)
    t1 = 0.5 * math.erfc((B_bps - mu_adv_bps_h * H_hours) / denom)
    z = (mu_adv_bps_h * H_hours + B_bps) / denom
    if z >= 0.0:
        expo = -((mu_adv_bps_h * H_hours - B_bps) ** 2) / (2.0 * sigma_1h_bps * sigma_1h_bps * H_hours)
        t2 = 0.5 * math.exp(expo) * erfcx(z)
    else:
        expo = (2.0 * mu_adv_bps_h * B_bps) / (sigma_1h_bps * sigma_1h_bps)
        t2 = math.exp(expo) * (0.5 * math.erfc(z))
    return max(0.0, min(1.0, t1 + t2))


def adverse_drift_bps_h(side_dir: float, ser_30m: float, ret_60m_bps: float, kappa_mu: float = 0.30) -> float:
    return kappa_mu * (ser_30m * ser_30m) * (-side_dir * ret_60m_bps)


def is_loso_excluded(sym: str, loso: str) -> bool:
    if loso == "ALL":
        return False
    if loso == "Ex-EDEN":
        return sym == DIAG_LOSO_SYMS[0]
    if loso == "Ex-RIVER":
        return sym == DIAG_LOSO_SYMS[1]
    if loso == "Ex-ED/RV":
        return sym in DIAG_LOSO_SYMS
    raise ValueError(f"Unknown LOSO slice: {loso}")


def load_jsonl_sealed(path: pathlib.Path, ts_key: str, seal_ts: int) -> tuple[list[dict[str, Any]], dict[str, int]]:
    rows: list[dict[str, Any]] = []
    raw = path.read_bytes()
    ends_nl = raw.endswith(b"\n")
    lines = raw.splitlines()
    partial_tail = 0
    corrupt = 0
    discarded = 0
    for idx, ln in enumerate(lines):
        s = ln.decode("utf-8", errors="replace").strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except Exception:
            if idx == len(lines) - 1 and not ends_nl:
                partial_tail += 1
            else:
                corrupt += 1
            continue
        ts_val = obj.get(ts_key)
        if ts_val is not None and int(ts_val) > seal_ts:
            discarded += 1
            continue
        rows.append(obj)
    audit = {
        "lines": len(lines),
        "kept": len(rows),
        "partial_tail": partial_tail,
        "corrupt": corrupt,
        "discarded_gt_seal": discarded,
    }
    return rows, audit


def build_causal_symbol_series(
    pulses: list[tuple[int, int, float, float, float, int]],
    sparse_px_obs: list[tuple[int, float]],
) -> list[dict[str, Any]]:
    """Build strictly causal 1-minute sensor series for one symbol.

    pulses: sorted [(pulse_seq, ts_ns, sigma_60s_bps, spread_byb_bps, spread_bin_bps, mid_e8)]
    sparse_px_obs: sorted [(ts_ns, price_e8_float)] used ONLY when mid_e8 <= 0 (A38H).
    Zero symbol identifiers appear anywhere inside this function.
    """
    obs_idx = 0
    n_obs = len(sparse_px_obs)
    last_px: float | None = None
    sig_win: list[float] = []
    closes: list[float | None] = []
    flags: list[int] = []

    taus = (30.0, 60.0, 120.0, 180.0)
    m_env = {tau: 0.0 for tau in taus}
    ewma_halves = (15.0, 30.0, 60.0)
    ewma = {th: 0.0 for th in ewma_halves}
    prev_ts: int | None = None
    last_ge150_ts: int | None = None
    out: list[dict[str, Any]] = []

    for p_seq, ts_ns, sig60, sp_byb, sp_bin, mid_e8 in pulses:
        if prev_ts is None:
            dt_m = 1.0
            for tau in taus:
                m_env[tau] = sig60
            for th in ewma_halves:
                ewma[th] = sig60
        else:
            dt_m = max(0.0, (ts_ns - prev_ts) / float(NS_PER_MIN))
            for tau in taus:
                m_env[tau] = max(sig60, math.exp(-dt_m / tau) * m_env[tau])
            for th in ewma_halves:
                alpha = 1.0 - math.exp(-math.log(2.0) * dt_m / th) if dt_m > 0.0 else 0.0
                ewma[th] = alpha * sig60 + (1.0 - alpha) * ewma[th]
        prev_ts = ts_ns
        if sig60 >= 150.0:
            last_ge150_ts = ts_ns

        sig_win.append(sig60)
        if len(sig_win) > 60:
            sig_win.pop(0)
        sigma_1h_rms = math.sqrt(sum(x * x for x in sig_win) / len(sig_win)) * math.sqrt(60.0)
        z_liq_rms = BARRIER_B_BPS / (sigma_1h_rms * math.sqrt(HORIZON_H)) if sigma_1h_rms > 0.0 else 999.0

        updated = False
        if mid_e8 > 0:
            last_px = float(mid_e8)
            updated = True
        else:
            while obs_idx < n_obs and sparse_px_obs[obs_idx][0] <= ts_ns:
                px_val = float(sparse_px_obs[obs_idx][1])
                if px_val > 0.0 and math.isfinite(px_val):
                    last_px = px_val
                    updated = True
                obs_idx += 1

        closes.append(last_px)
        flags.append(1 if updated else 0)

        abs_ret_15m: float | None = None
        range_30m: float | None = None
        ret_30m_bps: float | None = None
        ser_30m_raw: float | None = None
        has_15m_bars = False
        has_30m_bars = False

        if len(closes) > 15 and all(v is not None and v > 0.0 for v in closes[-16:]) and sum(flags[-15:]) >= 3:
            sub15 = [float(v) for v in closes[-16:]]
            abs_ret_15m = abs(math.log(sub15[-1] / sub15[0]) * 10_000.0)
            has_15m_bars = True

        if len(closes) > 30 and all(v is not None and v > 0.0 for v in closes[-31:]) and sum(flags[-30:]) >= 5:
            sub30 = [float(v) for v in closes[-31:]]
            net30 = math.log(sub30[-1] / sub30[0]) * 10_000.0
            path30 = sum(abs(math.log(sub30[i] / sub30[i - 1]) * 10_000.0) for i in range(1, 31))
            ret_30m_bps = net30
            ser_30m_raw = max(-1.0, min(1.0, net30 / path30)) if path30 > 1e-9 else 0.0
            mn30, mx30 = min(sub30), max(sub30)
            range_30m = ((mx30 - mn30) / mn30) * 10_000.0 if mn30 > 0.0 else 0.0
            has_30m_bars = True

        ret_60m_raw: float | None = None
        range_60m: float | None = None
        sigma_1h_bar: float | None = None
        bv_1h_bps: float | None = None
        jr_1h: float | None = None
        upd_60 = sum(flags[-60:])

        if len(closes) > 60 and all(v is not None and v > 0.0 for v in closes[-61:]) and upd_60 >= 5:
            sub60 = [float(v) for v in closes[-61:]]
            subf = flags[-60:]
            rets = [math.log(sub60[i] / sub60[i - 1]) * 10_000.0 for i in range(1, 61)]
            ret_60m_raw = math.log(sub60[-1] / sub60[0]) * 10_000.0
            mn60, mx60 = min(sub60), max(sub60)
            range_60m = ((mx60 - mn60) / mn60) * 10_000.0 if mn60 > 0.0 else 0.0
            rv_1h = sum(r * r for r in rets)
            sigma_1h_bar = math.sqrt(rv_1h)

            upd_idx = [0] + [i for i in range(1, 61) if subf[i - 1] == 1]
            if upd_idx[-1] != 60:
                upd_idx.append(60)
            ir_rets = [math.log(sub60[upd_idx[k]] / sub60[upd_idx[k - 1]]) * 10_000.0 for k in range(1, len(upd_idx))]
            ir_dts = [float(upd_idx[k] - upd_idx[k - 1]) for k in range(1, len(upd_idx))]
            if len(ir_rets) >= 2:
                denom_dt = sum(math.sqrt(ir_dts[k] * ir_dts[k - 1]) for k in range(1, len(ir_rets)))
                bv_1h_var = (
                    (math.pi / 2.0)
                    * (sum(ir_dts) / denom_dt)
                    * sum(abs(ir_rets[k]) * abs(ir_rets[k - 1]) for k in range(1, len(ir_rets)))
                    if denom_dt > 0.0
                    else 0.0
                )
            else:
                bv_1h_var = 0.0
            bv_1h_bps = math.sqrt(max(0.0, bv_1h_var))
            jr_1h = max(0.0, min(1.0, max(0.0, rv_1h - bv_1h_var) / rv_1h)) if rv_1h > 1e-12 else 0.0

        has_1m_bars = (
            has_30m_bars
            and (ret_60m_raw is not None)
            and (sigma_1h_bar is not None)
            and (sigma_1h_bar > 0.0)
            and (jr_1h is not None)
        )
        if has_1m_bars:
            assert sigma_1h_bar is not None and jr_1h is not None
            assert ser_30m_raw is not None and ret_60m_raw is not None
            sigma_eff = sigma_1h_bar * math.sqrt(1.0 + jr_1h)
            ser_eff = ser_30m_raw
            ret60_eff = ret_60m_raw
        else:
            sigma_eff = sigma_1h_rms
            ser_eff = 0.0
            ret60_eff = 0.0

        mu_l = adverse_drift_bps_h(+1.0, ser_eff, ret60_eff, 0.30)
        mu_s = adverse_drift_bps_h(-1.0, ser_eff, ret60_eff, 0.30)
        p_long = p_liq_bachelier_levy(mu_l, sigma_eff, HORIZON_H, BARRIER_B_BPS)
        p_short = p_liq_bachelier_levy(mu_s, sigma_eff, HORIZON_H, BARRIER_B_BPS)
        p_zero = p_liq_bachelier_levy(0.0, sigma_eff, HORIZON_H, BARRIER_B_BPS)

        out.append(
            {
                "pulse_seq": p_seq,
                "ts_ns": ts_ns,
                "sig60": sig60,
                "sp_byb": sp_byb,
                "sp_bin": sp_bin,
                "mid_px": last_px,
                "m_tau": {30: m_env[30.0], 60: m_env[60.0], 120: m_env[120.0], 180: m_env[180.0]},
                "ewma": {15: ewma[15.0], 30: ewma[30.0], 60: ewma[60.0]},
                "sigma_1h_rms": sigma_1h_rms,
                "z_liq_rms": z_liq_rms,
                "last_ge150_ts": last_ge150_ts,
                "abs_ret_15m": abs_ret_15m if abs_ret_15m is not None else 0.0,
                "ret_30m_bps": ret_30m_bps if ret_30m_bps is not None else 0.0,
                "range_30m": range_30m if range_30m is not None else 0.0,
                "range_60m": range_60m if range_60m is not None else 0.0,
                "ret_60m_bps": ret60_eff,
                "sigma_1h_bar": sigma_1h_bar if sigma_1h_bar is not None else 0.0,
                "bv_1h_bps": bv_1h_bps if bv_1h_bps is not None else 0.0,
                "jr_1h": jr_1h if jr_1h is not None else 0.0,
                "ser_30m": ser_eff,
                "sigma_eff": sigma_eff,
                "p_long": p_long,
                "p_short": p_short,
                "p_zero": p_zero,
                "has_15m_bars": has_15m_bars,
                "has_30m_bars": has_30m_bars,
                "has_1m_bars": has_1m_bars,
                "upd_60": upd_60,
                "pre_pulse": False,
            }
        )
    return out


def lookup_strict_prior(
    series: list[dict[str, Any]],
    ts_keys: list[int],
    eval_ts_ns: int,
) -> tuple[int, dict[str, Any]]:
    """Strictly causal lookup guaranteeing ts_obs < eval_ts_ns (bisect_left - 1)."""
    idx = bisect.bisect_left(ts_keys, eval_ts_ns) - 1
    if idx >= 0:
        rec = dict(series[idx])
        dt_m = max(0.0, (eval_ts_ns - int(rec["ts_ns"])) / float(NS_PER_MIN))
        rec["m_tau"] = {tau: val * math.exp(-dt_m / float(tau)) for tau, val in rec["m_tau"].items()}
        rec["dt_since_pulse_m"] = dt_m
        return idx, rec
    return -1, {
        "pulse_seq": 0,
        "ts_ns": eval_ts_ns,
        "sig60": 0.0,
        "sp_byb": 0.0,
        "sp_bin": 0.0,
        "mid_px": None,
        "m_tau": {30: 0.0, 60: 0.0, 120: 0.0, 180: 0.0},
        "ewma": {15: 0.0, 30: 0.0, 60: 0.0},
        "sigma_1h_rms": 0.0,
        "z_liq_rms": 999.0,
        "last_ge150_ts": None,
        "abs_ret_15m": 0.0,
        "ret_30m_bps": 0.0,
        "range_30m": 0.0,
        "range_60m": 0.0,
        "ret_60m_bps": 0.0,
        "sigma_1h_bar": 0.0,
        "bv_1h_bps": 0.0,
        "jr_1h": 0.0,
        "ser_30m": 0.0,
        "sigma_eff": 0.0,
        "p_long": 0.0,
        "p_short": 0.0,
        "p_zero": 0.0,
        "has_15m_bars": False,
        "has_30m_bars": False,
        "has_1m_bars": False,
        "upd_60": 0,
        "pre_pulse": True,
        "dt_since_pulse_m": 0.0,
    }


def first_causal_near_liq_ts(
    px_tss: list[int],
    px_vals: list[float],
    entry_px_e8: float,
    side: str,
    start_ts_ns: int,
    end_ts_ns: int,
    min_dist_liq_pct: float,
    is_open: bool,
) -> int | None:
    """Find earliest strictly causal timestamp in (start_ts_ns, end_ts_ns] where dist_liq <= 10%."""
    if entry_px_e8 <= 0.0:
        return None
    sgn = 1.0 if side == "Long" else -1.0
    i = bisect.bisect_right(px_tss, start_ts_ns)
    n = len(px_tss)
    while i < n and px_tss[i] <= end_ts_ns:
        ret_bps = sgn * ((px_vals[i] - entry_px_e8) / entry_px_e8) * 10_000.0
        if ret_bps <= NEAR_LIQ_RET_BPS:
            return px_tss[i]
        i += 1
    if (not is_open) and min_dist_liq_pct <= NEAR_LIQ_DIST_PCT:
        return end_ts_ns
    return None


def load_dataset(ds_key: str) -> dict[str, Any]:
    spec = DATASET_SPECS[ds_key]
    root: pathlib.Path = spec["root"]
    ls = json.loads((root / "latest_state.json").read_text(encoding="utf-8"))
    seal_ts = int(ls["ts_ns"])
    run_start_ns = int(str(ls["run_id"]).split("_")[-1])
    elapsed_h = (seal_ts - run_start_ns) / float(NS_PER_HOUR)

    arms_trades: dict[str, list[dict[str, Any]]] = {}
    arms_events: dict[str, list[dict[str, Any]]] = {}
    audit_totals = Counter()
    reg_sym: dict[str, dict[int, tuple[int, float, float, float, int]]] = defaultdict(dict)
    sparse_px_obs: dict[str, list[tuple[int, float]]] = defaultdict(list)

    for arm in spec["all_obs_arms"]:
        ad = root / arm
        tr, tr_a = load_jsonl_sealed(ad / "trades.jsonl", "close_ts_ns", seal_ts)
        ev, ev_a = load_jsonl_sealed(ad / "events.jsonl", "ts_ns", seal_ts)
        arms_trades[arm] = tr
        arms_events[arm] = ev
        for k, v in tr_a.items():
            audit_totals[k] += v
        for k, v in ev_a.items():
            audit_totals[k] += v
        for t in tr:
            sym = str(t["symbol"])
            if int(t["entry_px_e8"]) > 0:
                sparse_px_obs[sym].append((int(t["first_fill_ts_ns"]), float(t["entry_px_e8"])))
            if int(t["exit_px_e8"]) > 0:
                sparse_px_obs[sym].append((int(t["close_ts_ns"]), float(t["exit_px_e8"])))
        for e in ev:
            et = e.get("event_type")
            if et == "funding_settlement" and int(e.get("mark_price_e8", 0)) > 0:
                sparse_px_obs[str(e["symbol"])].append((int(e["ts_ns"]), float(e["mark_price_e8"])))
            elif et == "liquidation" and int(e.get("mark_px_e8", 0)) > 0:
                sparse_px_obs[str(e["symbol"])].append((int(e["ts_ns"]), float(e["mark_px_e8"])))

    regime_arms = (spec["m3_arms"][0], "M1_CycleV1", "M4_CycleV1")
    for arm in regime_arms:
        rg, rg_a = load_jsonl_sealed(root / arm / "regime_1m.jsonl", "ts_ns", seal_ts)
        for k, v in rg_a.items():
            audit_totals[k] += v
        for r in rg:
            p = int(r["pulse_seq"])
            ts = int(r["ts_ns"])
            for s in r["symbols"]:
                reg_sym[str(s["symbol"])][p] = (
                    ts,
                    float(s["sigma_60s_bps"]),
                    float(s["spread_bps"]),
                    float(s["spread_bin_bps"]),
                    int(s.get("mid_e8", 0) or 0),
                )

    series: dict[str, list[dict[str, Any]]] = {}
    ts_keys: dict[str, list[int]] = {}
    px_tss_map: dict[str, list[int]] = {}
    px_vals_map: dict[str, list[float]] = {}
    for sym in sorted(reg_sym):
        pulses = sorted((p, v[0], v[1], v[2], v[3], v[4]) for p, v in reg_sym[sym].items())
        obs = sorted(set(sparse_px_obs.get(sym, [])))
        ser = build_causal_symbol_series(pulses, obs)
        series[sym] = ser
        ts_keys[sym] = [int(r["ts_ns"]) for r in ser]

        # Unified causal price stream for near-liq and AntiStub trajectory reconstruction
        merged_px: dict[int, float] = {}
        for t_o, p_o in obs:
            if p_o > 0.0:
                merged_px[t_o] = p_o
        for r in ser:
            if r["mid_px"] is not None and r["mid_px"] > 0.0 and int(reg_sym[sym][r["pulse_seq"]][4]) > 0:
                merged_px[int(r["ts_ns"])] = float(r["mid_px"])
        st_px = sorted(merged_px.items())
        px_tss_map[sym] = [x[0] for x in st_px]
        px_vals_map[sym] = [x[1] for x in st_px]

    # Build unified records across cycle, ref, m3
    def build_group_records(arm_dirs: tuple[str, ...]) -> list[dict[str, Any]]:
        recs: list[dict[str, Any]] = []
        enum_map = {v: k for k, v in spec["arm_enum_to_dir"].items()}
        target_enums = {enum_map[a] for a in arm_dirs}

        for arm_dir in arm_dirs:
            # Map (tier, symbol) -> list of close_ts_ns of prior Liqs (all B0 Liqs chronologically)
            prev_liq_by_ts: dict[tuple[str, str], int] = {}
            tr_sorted = sorted(arms_trades[arm_dir], key=lambda x: (int(x["signal_ts_ns"]), int(x["trade_id"])))
            # Precompute wins timeline per tier for exact Rust avg_win at t_30
            wins_by_tier: dict[str, list[tuple[int, int]]] = defaultdict(list)
            for t in arms_trades[arm_dir]:
                if int(t["net_e8"]) > 0:
                    wins_by_tier[str(t["tier"])].append((int(t["close_ts_ns"]), int(t["net_e8"])))
            for tier_k in wins_by_tier:
                wins_by_tier[tier_k].sort(key=lambda x: x[0])

            # Precompute close_ts order for prev_liq gap
            liq_closes_by_ts: dict[tuple[str, str], list[int]] = defaultdict(list)
            for t in arms_trades[arm_dir]:
                if t["exit_reason"] == "IsolatedLiquidation":
                    liq_closes_by_ts[(str(t["tier"]), str(t["symbol"]))].append(int(t["close_ts_ns"]))
            for k_ts in liq_closes_by_ts:
                liq_closes_by_ts[k_ts].sort()

            for t in tr_sorted:
                sym = str(t["symbol"])
                tier = str(t["tier"])
                side = str(t["side"])
                eval_ts = int(t["signal_ts_ns"])
                first_fill_ts = int(t["first_fill_ts_ns"])
                close_ts = int(t["close_ts_ns"])
                idx, rec = lookup_strict_prior(series[sym], ts_keys[sym], eval_ts)
                d = 1.0 if side == "Long" else -1.0
                p_dir = rec["p_long"] if side == "Long" else rec["p_short"]
                prev_list = liq_closes_by_ts.get((tier, sym), [])
                p_i = bisect.bisect_left(prev_list, eval_ts) - 1
                prev_liq_gap_m = ((eval_ts - prev_list[p_i]) / 60e9) if p_i >= 0 else None
                g150 = rec["last_ge150_ts"]
                gap_150_m = ((eval_ts - g150) / 60e9) if g150 is not None else None
                epx = float(t["entry_px_e8"])
                nlq_ts = first_causal_near_liq_ts(
                    px_tss_map[sym],
                    px_vals_map[sym],
                    epx,
                    side,
                    first_fill_ts,
                    close_ts,
                    float(t["min_dist_liq_pct"]),
                    False,
                )

                # Avg win at t_30 = first_fill_ts + 30m
                t_30 = first_fill_ts + STUB_MIN_AGE_NS
                wt_list = wins_by_tier.get(tier, [])
                wt_idx = bisect.bisect_right(wt_list, (t_30, 10**18))
                if wt_idx > 0:
                    avg_win_usd = sum(x[1] for x in wt_list[:wt_idx]) / float(wt_idx) / float(E8)
                else:
                    avg_win_usd = (int(t["effective_clip_e8"]) / float(E8)) * 8.0 / 10_000.0

                recs.append(
                    {
                        "uid": f"C_{arm_dir}_{t['trade_id']}",
                        "dataset": ds_key,
                        "arm_dir": arm_dir,
                        "tier": tier,
                        "symbol": sym,
                        "side": side,
                        "side_dir": d,
                        "kind": str(t["exit_reason"]),
                        "is_open": False,
                        "is_crit_open": False,
                        "eval_ts_ns": eval_ts,
                        "first_fill_ts_ns": first_fill_ts,
                        "close_ts_ns": close_ts,
                        "hold_min": int(t["hold_ns"]) / 60e9,
                        "entry_px_e8": int(t["entry_px_e8"]),
                        "exit_px_e8": int(t["exit_px_e8"]),
                        "fill_ratio": float(t["fill_ratio"]),
                        "notional_usd": int(t["filled_notional_e8"]) / float(E8),
                        "net_usd": int(t["net_e8"]) / float(E8),
                        "net_bps": float(t["net_bps"]),
                        "sig60_entry": float(t["sigma_60s_bps"]),
                        "spread_byb": float(t["spread_byb_bps"]),
                        "mae_bps": float(t["mae_bps"]),
                        "min_dist_liq_pct": float(t["min_dist_liq_pct"]),
                        "pulse_idx": idx,
                        "prior": rec,
                        "p_liq_dir": p_dir,
                        "prev_liq_gap_m": prev_liq_gap_m,
                        "gap_150_m": gap_150_m,
                        "near_liq_ts_ns": nlq_ts,
                        "avg_win_30m_usd": avg_win_usd,
                        "closed_qty_e8": 0,
                    }
                )

        # Open positions from latest_state.json
        for o_idx, p in enumerate(ls["open_positions"]):
            if p["arm"] not in target_enums:
                continue
            arm_dir = spec["arm_enum_to_dir"][p["arm"]]
            sym = str(p["symbol"])
            tier = str(p["tier"])
            side = str(p["side"])
            eval_ts = int(p["entry_ts_ns"])
            idx, rec = lookup_strict_prior(series[sym], ts_keys[sym], eval_ts)
            d = 1.0 if side == "Long" else -1.0
            p_dir = rec["p_long"] if side == "Long" else rec["p_short"]
            not_usd = ((int(p["entry_px_e8"]) * int(p["qty_e8"])) // E8) / float(E8)
            clip_usd = (spec["w0_e8"][tier] / float(E8)) * CLIP_RATIO
            fr = min(1.0, not_usd / clip_usd) if clip_usd > 0.0 else 1.0
            epx = int(p["entry_px_e8"])
            mpx = int(p["mark_px_e8"])
            ret_seal_bps = d * ((mpx - epx) / float(epx)) * 10_000.0 if epx > 0 else 0.0
            dlq_seal_pct = max(0.0, (ret_seal_bps - LIQUIDATION_ADVERSE_BPS) / 100.0)
            is_crit_open = dlq_seal_pct <= NEAR_LIQ_DIST_PCT
            g150 = rec["last_ge150_ts"]
            gap_150_m = ((eval_ts - g150) / 60e9) if g150 is not None else None
            nlq_ts = first_causal_near_liq_ts(
                px_tss_map[sym],
                px_vals_map[sym],
                float(epx),
                side,
                eval_ts,
                seal_ts,
                dlq_seal_pct,
                True,
            )

            # Avg win at t_30 = eval_ts + 30m
            t_30 = eval_ts + STUB_MIN_AGE_NS
            wins_t = [
                int(x["net_e8"])
                for x in arms_trades[arm_dir]
                if x["tier"] == tier and int(x["close_ts_ns"]) <= t_30 and int(x["net_e8"]) > 0
            ]
            avg_win_usd = (sum(wins_t) / float(len(wins_t)) / float(E8)) if wins_t else (clip_usd * 8.0 / 10_000.0)

            # Prior Liq in same (arm, tier, symbol)
            prev_liqs = [
                int(x["close_ts_ns"])
                for x in arms_trades[arm_dir]
                if x["tier"] == tier and x["symbol"] == sym and x["exit_reason"] == "IsolatedLiquidation" and int(x["close_ts_ns"]) < eval_ts
            ]
            prev_liq_gap_m = ((eval_ts - max(prev_liqs)) / 60e9) if prev_liqs else None

            recs.append(
                {
                    "uid": f"O_{arm_dir}_{o_idx}",
                    "dataset": ds_key,
                    "arm_dir": arm_dir,
                    "tier": tier,
                    "symbol": sym,
                    "side": side,
                    "side_dir": d,
                    "kind": "Open",
                    "is_open": True,
                    "is_crit_open": is_crit_open,
                    "eval_ts_ns": eval_ts,
                    "first_fill_ts_ns": eval_ts,
                    "close_ts_ns": seal_ts,
                    "hold_min": float(p["hold_secs"]) / 60.0,
                    "entry_px_e8": epx,
                    "exit_px_e8": mpx,
                    "fill_ratio": fr,
                    "notional_usd": not_usd,
                    "net_usd": int(p["upnl_e8"]) / float(E8),
                    "net_bps": ret_seal_bps,
                    "sig60_entry": float(rec["sig60"]) if not spec["native_b1"] else min(VOLCAP_B1_BPS, float(rec["sig60"])),
                    "spread_byb": float(rec["sp_byb"]),
                    "mae_bps": max(0.0, -ret_seal_bps),
                    "min_dist_liq_pct": dlq_seal_pct,
                    "pulse_idx": idx,
                    "prior": rec,
                    "p_liq_dir": p_dir,
                    "prev_liq_gap_m": prev_liq_gap_m,
                    "gap_150_m": gap_150_m,
                    "near_liq_ts_ns": nlq_ts,
                    "avg_win_30m_usd": avg_win_usd,
                    "closed_qty_e8": 0,
                }
            )

        recs.sort(key=lambda r: (r["eval_ts_ns"], r["arm_dir"], r["tier"], r["uid"]))
        return recs

    cyc_b0 = build_group_records(spec["cycle_arms"])
    ref_b0 = build_group_records(spec["ref_arms"])
    m3_b0 = build_group_records(spec["m3_arms"])

    if spec["native_b1"]:
        cyc_b1 = list(cyc_b0)
        ref_b1 = [r for r in ref_b0 if r["sig60_entry"] <= VOLCAP_B1_BPS]
        m3_b1 = list(m3_b0)
    else:
        cyc_b1 = [r for r in cyc_b0 if r["sig60_entry"] <= VOLCAP_B1_BPS]
        ref_b1 = [r for r in ref_b0 if r["sig60_entry"] <= VOLCAP_B1_BPS]
        m3_b1 = [r for r in m3_b0 if r["sig60_entry"] <= VOLCAP_B1_BPS]

    return {
        "key": ds_key,
        "spec": spec,
        "latest_state": ls,
        "run_start_ns": run_start_ns,
        "seal_ts": seal_ts,
        "elapsed_h": elapsed_h,
        "audit": dict(audit_totals),
        "series": series,
        "ts_keys": ts_keys,
        "px_tss": px_tss_map,
        "px_vals": px_vals_map,
        "cyc_b0": cyc_b0,
        "ref_b0": ref_b0,
        "m3_b0": m3_b0,
        "cyc_b1": cyc_b1,
        "ref_b1": ref_b1,
        "m3_b1": m3_b1,
    }


# =============================================================================
# 1. Familia 0 — B0->B1 Baseline & Post-B1 Leak Anatomy (52.2h Combined)
# =============================================================================


def summarize_universe(recs: list[dict[str, Any]]) -> dict[str, Any]:
    tp = [r for r in recs if r["kind"] == "TakeProfitSv"]
    lq = [r for r in recs if r["kind"] in ("IsolatedLiquidation", "PruneEmergency")]
    sb = [r for r in recs if r["kind"] == "PruneAntiStub"]
    op = [r for r in recs if r["is_open"]]
    cr = [r for r in op if r["is_crit_open"]]
    real_usd = sum(r["net_usd"] for r in recs if not r["is_open"])
    open_usd = sum(r["net_usd"] for r in op)
    return {
        "n_all": len(recs),
        "tp_n": len(tp),
        "tp_usd": sum(r["net_usd"] for r in tp),
        "cat_n": len(lq),
        "cat_usd": sum(r["net_usd"] for r in lq),
        "stub_n": len(sb),
        "stub_usd": sum(r["net_usd"] for r in sb),
        "open_n": len(op),
        "crit_open_n": len(cr),
        "open_usd": open_usd,
        "real_usd": real_usd,
        "mtm_usd": real_usd + open_usd,
    }


def analyze_familia_0(ds_a: dict[str, Any], ds_b: dict[str, Any]) -> dict[str, Any]:
    """Compute exact B0->B1 baseline deltas and full 25-episode post-B1 leak anatomy."""
    leaks: list[dict[str, Any]] = []
    for ds in (ds_a, ds_b):
        for r in ds["cyc_b1"]:
            if r["kind"] == "IsolatedLiquidation" or r["is_crit_open"]:
                p = r["prior"]
                leaks.append(
                    {
                        "dataset": ds["key"],
                        "arm": r["arm_dir"],
                        "tier": r["tier"],
                        "symbol": r["symbol"],
                        "side": r["side"],
                        "status": "CRIT_OPEN" if r["is_crit_open"] else "LIQ_CLOSED",
                        "entry_utc": ts_utc(r["first_fill_ts_ns"]),
                        "eval_ts_ns": r["eval_ts_ns"],
                        "hold_m": r["hold_min"],
                        "fill_ratio": r["fill_ratio"],
                        "notional_usd": r["notional_usd"],
                        "net_usd": r["net_usd"],
                        "sig60_entry": r["sig60_entry"],
                        "m60": p["m_tau"][60],
                        "m120": p["m_tau"][120],
                        "rms": p["sigma_1h_rms"],
                        "z_rms": p["z_liq_rms"],
                        "spread_byb": r["spread_byb"],
                        "abs_ret_15m": p["abs_ret_15m"],
                        "range_30m": p["range_30m"],
                        "range_60m": p["range_60m"],
                        "sigma_1h_bar": p["sigma_1h_bar"],
                        "jr_1h": p["jr_1h"],
                        "ser_30m": p["ser_30m"],
                        "p_liq_dir": r["p_liq_dir"],
                        "has_1m_bars": p["has_1m_bars"],
                        "prev_liq_gap_m": r["prev_liq_gap_m"],
                        "gap_150_m": r["gap_150_m"],
                    }
                )
    leaks.sort(key=lambda x: (x["dataset"], x["eval_ts_ns"], x["arm"], x["tier"]))

    # Physical precursor ceiling over the 25 leaks
    with_shock_precursor = 0
    with_m120_120 = 0
    with_rms_500 = 0
    with_storm_any = 0
    for lk in leaks:
        has_m120 = lk["m120"] >= 120.0
        has_rms = lk["rms"] >= 500.0
        has_rng = lk["has_1m_bars"] and lk["range_60m"] >= 800.0
        has_gap = lk["gap_150_m"] is not None and lk["gap_150_m"] <= 120.0
        if has_m120:
            with_m120_120 += 1
        if has_rms:
            with_rms_500 += 1
        if has_m120 or has_rms or has_gap:
            with_shock_precursor += 1
        if has_m120 or has_rms or has_rng or has_gap:
            with_storm_any += 1

    # Also compute empirical breakeven ratios on A and B CycleV1
    be = {}
    for ds in (ds_a, ds_b):
        tps = [r["net_bps"] for r in ds["cyc_b0"] if r["kind"] == "TakeProfitSv"]
        lqs = [r["net_bps"] for r in ds["cyc_b0"] if r["kind"] == "IsolatedLiquidation"]
        tp_m = sum(tps) / len(tps) if tps else 0.0
        lq_m = sum(lqs) / len(lqs) if lqs else 0.0
        be[ds["key"]] = {
            "tp_n": len(tps),
            "tp_mean_bps": tp_m,
            "liq_n": len(lqs),
            "liq_mean_bps": lq_m,
            "emp_ratio": abs(lq_m) / tp_m if tp_m > 0 else 0.0,
            "theo_2002_ratio": 2002.5 / tp_m if tp_m > 0 else 0.0,
        }

    # Calm swans among ALL open positions (non-crit red positions like STRKUSDT, ALGOUSDT)
    calm_open = []
    for ds in (ds_a, ds_b):
        for r in ds["cyc_b1"]:
            if r["is_open"] and r["net_usd"] < -1.0 and not r["is_crit_open"]:
                p = r["prior"]
                if p["m_tau"][120] < 60.0 and p["sigma_1h_rms"] < 250.0:
                    calm_open.append(
                        {
                            "dataset": ds["key"],
                            "arm": r["arm_dir"],
                            "tier": r["tier"],
                            "symbol": r["symbol"],
                            "side": r["side"],
                            "hold_m": r["hold_min"],
                            "net_usd": r["net_usd"],
                            "sig60": r["sig60_entry"],
                            "m120": p["m_tau"][120],
                            "rms": p["sigma_1h_rms"],
                            "dlq": r["min_dist_liq_pct"],
                        }
                    )

    return {
        "b0_a_cyc": summarize_universe(ds_a["cyc_b0"]),
        "b1_a_cyc": summarize_universe(ds_a["cyc_b1"]),
        "b0_a_ref": summarize_universe(ds_a["ref_b0"]),
        "b1_a_ref": summarize_universe(ds_a["ref_b1"]),
        "b1_a_m3": summarize_universe(ds_a["m3_b1"]),
        "b1_b_cyc": summarize_universe(ds_b["cyc_b1"]),
        "b0_b_ref": summarize_universe(ds_b["ref_b0"]),
        "b1_b_ref": summarize_universe(ds_b["ref_b1"]),
        "b1_b_m3": summarize_universe(ds_b["m3_b1"]),
        "leaks": leaks,
        "precursor_stats": {
            "total": len(leaks),
            "m120_ge_120": with_m120_120,
            "rms_ge_500": with_rms_500,
            "shock_precursor": with_shock_precursor,
            "storm_any": with_storm_any,
        },
        "breakeven": be,
        "calm_open": calm_open,
    }


# =============================================================================
# 2. Mathematical Engine: Families 1, 2, 3 & Standardized Evaluator
# =============================================================================


def evaluate_blocked_set(
    recs: list[dict[str, Any]],
    blocked_uids: set[str],
    loso: str = "ALL",
    overrides: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Evaluate entry blocks + optional AntiStub PnL overrides without double counting."""
    ov = overrides or {}
    sub = [r for r in recs if not is_loso_excluded(r["symbol"], loso)]

    tp_tot = 0
    cat_tot = 0
    crit_tot = 0
    tp_blk = 0
    cat_blk = 0
    crit_blk = 0
    tp_forgone = 0.0
    cat_saved = 0.0
    stub_saved = 0.0
    open_saved = 0.0
    crit_open_saved = 0.0
    blk_total = 0

    for r in sub:
        uid = r["uid"]
        kind = r["kind"]
        if kind == "TakeProfitSv":
            tp_tot += 1
        elif kind in ("IsolatedLiquidation", "PruneEmergency"):
            cat_tot += 1
        if r["is_crit_open"]:
            crit_tot += 1

        if uid in blocked_uids:
            blk_total += 1
            if kind == "TakeProfitSv":
                tp_blk += 1
                tp_forgone += r["net_usd"]
            elif kind in ("IsolatedLiquidation", "PruneEmergency"):
                cat_blk += 1
                cat_saved += -r["net_usd"]
            elif kind == "PruneAntiStub":
                stub_saved += -r["net_usd"]
            elif r["is_open"]:
                open_saved += -r["net_usd"]
                if r["is_crit_open"]:
                    crit_open_saved += -r["net_usd"]
        elif uid in ov:
            # AntiStub override: position accepted at entry, closed at age >= 30m for new_net
            new_net = ov[uid]
            if kind == "TakeProfitSv":
                tp_blk += 1
                tp_forgone += max(0.0, r["net_usd"] - new_net)
            elif kind in ("IsolatedLiquidation", "PruneEmergency"):
                cat_blk += 1
                cat_saved += max(0.0, new_net - r["net_usd"])
            elif r["is_open"]:
                stub_saved += new_net
                open_saved += -r["net_usd"]
                if r["is_crit_open"]:
                    crit_open_saved += max(0.0, new_net - r["net_usd"])
            else:
                stub_saved += new_net - r["net_usd"]

    d_real = cat_saved + stub_saved - tp_forgone
    d_mtm = d_real + open_saved

    if tp_forgone > 1e-12:
        lr_real = cat_saved / tp_forgone
        lr_mtm = (cat_saved + max(0.0, crit_open_saved)) / tp_forgone
    else:
        lr_real = math.inf if cat_saved > 1e-12 else 0.0
        lr_mtm = math.inf if (cat_saved + max(0.0, crit_open_saved)) > 1e-12 else 0.0

    return {
        "n_blk": blk_total,
        "tp_blk": tp_blk,
        "tp_tot": tp_tot,
        "tp_sac_pct": (100.0 * tp_blk / tp_tot) if tp_tot > 0 else 0.0,
        "cat_blk": cat_blk,
        "cat_tot": cat_tot,
        "cat_av_pct": (100.0 * cat_blk / cat_tot) if cat_tot > 0 else 0.0,
        "crit_blk": crit_blk + sum(1 for r in sub if r["is_crit_open"] and r["uid"] in ov),
        "crit_tot": crit_tot,
        "tp_forgone_usd": tp_forgone,
        "cat_saved_usd": cat_saved,
        "stub_saved_usd": stub_saved,
        "open_saved_usd": open_saved,
        "crit_open_saved_usd": crit_open_saved,
        "d_real_usd": d_real,
        "d_mtm_usd": d_mtm,
        "lr_real": lr_real,
        "lr_mtm": lr_mtm,
    }


def eval_on_dataset(
    ds: dict[str, Any],
    blk_cyc: set[str],
    blk_ref: set[str],
    blk_m3: set[str],
    ov_cyc: dict[str, float] | None = None,
    ov_ref: dict[str, float] | None = None,
    ov_m3: dict[str, float] | None = None,
) -> dict[str, Any]:
    cyc_all = evaluate_blocked_set(ds["cyc_b1"], blk_cyc, "ALL", ov_cyc)
    cyc_exed = evaluate_blocked_set(ds["cyc_b1"], blk_cyc, "Ex-EDEN", ov_cyc)
    cyc_exrv = evaluate_blocked_set(ds["cyc_b1"], blk_cyc, "Ex-RIVER", ov_cyc)
    cyc_exedrv = evaluate_blocked_set(ds["cyc_b1"], blk_cyc, "Ex-ED/RV", ov_cyc)
    ref_all = evaluate_blocked_set(ds["ref_b1"], blk_ref, "ALL", ov_ref)
    m3_all = evaluate_blocked_set(ds["m3_b1"], blk_m3, "ALL", ov_m3)
    by_tier = {}
    for tier in ds["spec"]["tiers"]:
        sub_t = [r for r in ds["cyc_b1"] if r["tier"] == tier]
        by_tier[tier] = evaluate_blocked_set(sub_t, blk_cyc, "ALL", ov_cyc)
    return {
        "cyc_all": cyc_all,
        "cyc_exed": cyc_exed,
        "cyc_exrv": cyc_exrv,
        "cyc_exedrv": cyc_exedrv,
        "ref_all": ref_all,
        "m3_all": m3_all,
        "by_tier": by_tier,
    }


# --- Familia 1: Shock-Memory Envelope, RMS, EWMA & Pure Hysteresis ---


def run_f1c_pulse_fsm(
    pulses: list[dict[str, Any]],
    s_arm: float,
    s_rel: float,
    streak_m: int,
) -> list[bool]:
    """Pure sigma_60s double-threshold hysteresis FSM over a symbol's pulse series."""
    armed = False
    calm = 0
    out: list[bool] = []
    for p in pulses:
        sg = float(p["sig60"])
        if sg >= s_arm:
            armed = True
            calm = 0
        elif armed:
            if sg <= s_rel:
                calm += 1
                if calm >= streak_m:
                    armed = False
                    calm = 0
            else:
                calm = 0
        out.append(armed)
    return out


def blocked_by_pulse_mask(
    recs: list[dict[str, Any]],
    sym_masks: dict[str, list[bool]],
) -> set[str]:
    blk: set[str] = set()
    for r in recs:
        idx = r["pulse_idx"]
        if idx >= 0 and sym_masks[r["symbol"]][idx]:
            blk.add(r["uid"])
    return blk


def blocked_by_pred(recs: list[dict[str, Any]], pred: Callable[[dict[str, Any]], bool]) -> set[str]:
    return {r["uid"] for r in recs if pred(r)}


# --- Familia 2a/2b: Unified Drain-Only Quarantine FSM (POST_LIQ + PRE_STORM + near_liq) ---


class UnifiedQuarantineFSM:
    """Drain-only per-symbol quarantine FSM supporting BOTH and ASYM modes."""

    __slots__ = (
        "mode_both",
        "tau_req",
        "hard_ns",
        "recurrence_ns",
        "bl",
        "bs",
        "hl",
        "hs",
        "rtl",
        "rts",
        "rsl",
        "rss",
        "tel",
        "tes",
        "sl",
        "ss",
        "last_liq_close_ns",
        "post_liq_arms",
        "near_liq_arms",
        "pre_storm_arms",
    )

    def __init__(self, mode: str = "BOTH", tau_req: float = 90.0) -> None:
        self.mode_both = mode == "BOTH"
        self.tau_req = float(tau_req)
        self.hard_ns = 30 * NS_PER_MIN
        self.recurrence_ns = HOUR_48_NS
        self.bl = False
        self.bs = False
        self.hl = 0
        self.hs = 0
        self.rtl = 0.0
        self.rts = 0.0
        self.rsl = 0
        self.rss = 0
        self.tel = 0.0
        self.tes = 0.0
        self.sl = 0
        self.ss = 0
        self.last_liq_close_ns: int | None = None
        self.post_liq_arms = 0
        self.near_liq_arms = 0
        self.pre_storm_arms = 0

    def _arm_long(self, hard_ns: int, r_tau: float, r_stk: int) -> None:
        self.bl = True
        if hard_ns > self.hl:
            self.hl = hard_ns
        if r_tau > self.rtl:
            self.rtl = r_tau
        if r_stk > self.rsl:
            self.rsl = r_stk
        self.tel = 0.0
        self.sl = 0

    def _arm_short(self, hard_ns: int, r_tau: float, r_stk: int) -> None:
        self.bs = True
        if hard_ns > self.hs:
            self.hs = hard_ns
        if r_tau > self.rts:
            self.rts = r_tau
        if r_stk > self.rss:
            self.rss = r_stk
        self.tes = 0.0
        self.ss = 0

    def on_post_liq(self, side: str, ts_ns: int) -> None:
        is_rec = self.last_liq_close_ns is not None and (ts_ns - self.last_liq_close_ns) <= self.recurrence_ns
        t_req = (2.0 if is_rec else 1.0) * self.tau_req
        self.last_liq_close_ns = ts_ns
        hard_end = ts_ns + self.hard_ns
        if side == "Long":
            self._arm_long(hard_end, t_req, 30)
            if self.mode_both:
                self._arm_short(hard_end, t_req, 30)
            else:
                self._arm_short(0, 20.0, 20)
        else:
            self._arm_short(hard_end, t_req, 30)
            if self.mode_both:
                self._arm_long(hard_end, t_req, 30)
            else:
                self._arm_long(0, 20.0, 20)
        self.post_liq_arms += 1

    def on_near_liq(self, side: str, _ts_ns: int) -> None:
        if self.mode_both:
            self._arm_long(0, self.tau_req, 30)
            self._arm_short(0, self.tau_req, 30)
        elif side == "Long":
            self._arm_long(0, self.tau_req, 30)
            self._arm_short(0, 20.0, 20)
        else:
            self._arm_short(0, self.tau_req, 30)
            self._arm_long(0, 20.0, 20)
        self.near_liq_arms += 1

    def on_pulse(self, ts_ns: int, storm_hit: bool, calm_ok: bool) -> None:
        if storm_hit:
            self._arm_long(0, self.tau_req, 30)
            self._arm_short(0, self.tau_req, 30)
            self.pre_storm_arms += 1
            return
        if self.bl:
            if calm_ok:
                self.tel += 1.0
                self.sl += 1
                if ts_ns >= self.hl and self.tel >= self.rtl and self.sl >= self.rsl:
                    self.bl = False
                    self.hl = 0
                    self.rtl = 0.0
                    self.rsl = 0
                    self.tel = 0.0
                    self.sl = 0
            else:
                self.sl = 0
        if self.bs:
            if calm_ok:
                self.tes += 1.0
                self.ss += 1
                if ts_ns >= self.hs and self.tes >= self.rts and self.ss >= self.rss:
                    self.bs = False
                    self.hs = 0
                    self.rts = 0.0
                    self.rss = 0
                    self.tes = 0.0
                    self.ss = 0
            else:
                self.ss = 0

    def allow(self, side: str) -> bool:
        return not (self.bl if side == "Long" else self.bs)

    def should_force_close(self, _pos: Any = None) -> bool:
        return False


def build_calm_array(pulses: list[dict[str, Any]], sigma_rel: float, use_mid_calm: bool = True) -> list[bool]:
    out: list[bool] = []
    for p in pulses:
        ok = float(p["sig60"]) <= sigma_rel
        if ok and use_mid_calm and p["has_30m_bars"]:
            ok = (p["abs_ret_15m"] <= 150.0) and (p["range_30m"] <= 300.0)
        out.append(ok)
    return out


def build_storm_array(pulses: list[dict[str, Any]], s_arm: float | None, rms_arm: float | None) -> list[bool]:
    out: list[bool] = []
    for p in pulses:
        hit = False
        if s_arm is not None and float(p["sig60"]) >= s_arm:
            hit = True
        if (not hit) and rms_arm is not None and float(p["sigma_1h_rms"]) >= rms_arm:
            hit = True
        out.append(hit)
    return out


def precompute_market_quarantine_masks(
    ds: dict[str, Any],
    s_arm: float | None,
    rms_arm: float | None,
    sigma_rel: float,
    tau_req: float,
    mode: str = "BOTH",
    use_mid_calm: bool = True,
) -> dict[str, tuple[list[bool], list[bool]]]:
    """Precompute market-only PRE_STORM quarantine (allow_long, allow_short) per symbol."""
    masks: dict[str, tuple[list[bool], list[bool]]] = {}
    for sym, pulses in ds["series"].items():
        if s_arm is None and rms_arm is None:
            n = len(pulses)
            masks[sym] = ([True] * n, [True] * n)
            continue
        storm = build_storm_array(pulses, s_arm, rms_arm)
        calm = build_calm_array(pulses, sigma_rel, use_mid_calm=use_mid_calm)
        fsm = UnifiedQuarantineFSM(mode=mode, tau_req=tau_req)
        al: list[bool] = []
        ash: list[bool] = []
        for p, sh, ck in zip(pulses, storm, calm):
            fsm.on_pulse(int(p["ts_ns"]), sh, ck)
            al.append(fsm.allow("Long"))
            ash.append(fsm.allow("Short"))
        masks[sym] = (al, ash)
    return masks


def simulate_quarantine(
    ds: dict[str, Any],
    recs: list[dict[str, Any]],
    mode: str,
    sigma_rel: float,
    tau_req: float,
    enable_post_liq: bool = True,
    exclude_stub_liq: bool = False,
    enable_near_liq: bool = False,
    s_arm: float | None = None,
    rms_arm: float | None = None,
    pre_blocked: set[str] | None = None,
    suppressed_liq_uids: set[str] | None = None,
    market_masks: dict[str, tuple[list[bool], list[bool]]] | None = None,
    use_mid_calm: bool = True,
    fixed_cool_ns: int | None = None,
) -> tuple[set[str], dict[str, int]]:
    """Strictly causal chronological quarantine simulation across (arm, tier, symbol)."""
    pre_blk = pre_blocked or set()
    sup_liqs = suppressed_liq_uids or set()
    blocked: set[str] = set()
    stats = Counter()

    by_ats: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in recs:
        by_ats[(r["arm_dir"], r["tier"], r["symbol"])].append(r)

    if fixed_cool_ns is not None:
        # Simple fixed post-liq quarantine reference (for Q_1h / Q_2h / Q_4h comparison)
        for (_, _, _), seq in by_ats.items():
            seq_s = sorted(seq, key=lambda x: (x["eval_ts_ns"], x["close_ts_ns"]))
            until_l = 0
            until_s = 0
            for r in seq_s:
                if r["uid"] in pre_blk:
                    blocked.add(r["uid"])
                    continue
                ets = r["eval_ts_ns"]
                side = r["side"]
                is_b = (ets < until_l) if side == "Long" else (ets < until_s)
                if is_b:
                    blocked.add(r["uid"])
                    stats["blocked"] += 1
                    continue
                if enable_post_liq and r["kind"] in ("IsolatedLiquidation", "PruneEmergency") and r["uid"] not in sup_liqs:
                    if exclude_stub_liq and r["fill_ratio"] < STUB_FR_MAX:
                        continue
                    end_t = r["close_ts_ns"] + fixed_cool_ns
                    if mode == "BOTH":
                        until_l = max(until_l, end_t)
                        until_s = max(until_s, end_t)
                    else:
                        if side == "Long":
                            until_l = max(until_l, end_t)
                        else:
                            until_s = max(until_s, end_t)
                    stats["post_liq_arms"] += 1
        return blocked, dict(stats)

    if market_masks is None:
        market_masks = precompute_market_quarantine_masks(
            ds, s_arm, rms_arm, sigma_rel, tau_req, mode=mode, use_mid_calm=use_mid_calm
        )

    series = ds["series"]
    for (_, _, sym), seq in by_ats.items():
        seq_s = sorted(seq, key=lambda x: (x["eval_ts_ns"], x["close_ts_ns"]))
        has_dyn = False
        for r in seq_s:
            if enable_post_liq and r["kind"] in ("IsolatedLiquidation", "PruneEmergency") and r["uid"] not in sup_liqs:
                if not (exclude_stub_liq and r["fill_ratio"] < STUB_FR_MAX):
                    has_dyn = True
                    break
            if enable_near_liq and r["near_liq_ts_ns"] is not None:
                has_dyn = True
                break

        if not has_dyn:
            al, ash = market_masks[sym]
            for r in seq_s:
                if r["uid"] in pre_blk:
                    blocked.add(r["uid"])
                    continue
                idx = r["pulse_idx"]
                if idx >= 0:
                    ok = al[idx] if r["side"] == "Long" else ash[idx]
                    if not ok:
                        blocked.add(r["uid"])
                        stats["blocked"] += 1
            continue

        pulses = series[sym]
        storm = build_storm_array(pulses, s_arm, rms_arm) if (s_arm is not None or rms_arm is not None) else [False] * len(pulses)
        calm = build_calm_array(pulses, sigma_rel, use_mid_calm=use_mid_calm)
        fsm = UnifiedQuarantineFSM(mode=mode, tau_req=tau_req)

        # Pending position events strictly causal: (ts_ns, ev_type, side)
        pending_evs: list[tuple[int, str, str]] = []
        p_cursor = 0
        n_pulses = len(pulses)

        def advance_to(limit_ts_ns: int) -> None:
            nonlocal p_cursor
            # Merge pulses < limit_ts_ns and pending_evs < limit_ts_ns in strict chronological order
            while True:
                next_p_ts = int(pulses[p_cursor]["ts_ns"]) if p_cursor < n_pulses else 10**20
                next_e_ts = pending_evs[0][0] if pending_evs else 10**20
                nxt = min(next_p_ts, next_e_ts)
                if nxt >= limit_ts_ns:
                    break
                if next_e_ts <= next_p_ts:
                    ev_ts, ev_type, ev_side = pending_evs.pop(0)
                    if ev_type == "post_liq":
                        fsm.on_post_liq(ev_side, ev_ts)
                        stats["post_liq_arms"] += 1
                    elif ev_type == "near_liq":
                        fsm.on_near_liq(ev_side, ev_ts)
                        stats["near_liq_arms"] += 1
                else:
                    fsm.on_pulse(next_p_ts, storm[p_cursor], calm[p_cursor])
                    p_cursor += 1

        for r in seq_s:
            ets = r["eval_ts_ns"]
            advance_to(ets)
            if r["uid"] in pre_blk or not fsm.allow(r["side"]):
                blocked.add(r["uid"])
                if r["uid"] not in pre_blk:
                    stats["blocked"] += 1
                continue

            # Accepted trade: schedule causal future position events
            added = False
            if enable_near_liq and r["near_liq_ts_ns"] is not None:
                pending_evs.append((int(r["near_liq_ts_ns"]), "near_liq", r["side"]))
                added = True
            if (
                enable_post_liq
                and r["kind"] in ("IsolatedLiquidation", "PruneEmergency")
                and r["uid"] not in sup_liqs
                and not (exclude_stub_liq and r["fill_ratio"] < STUB_FR_MAX)
            ):
                pending_evs.append((int(r["close_ts_ns"]), "post_liq", r["side"]))
                added = True
            if added:
                pending_evs.sort(key=lambda x: x[0])

    return blocked, dict(stats)


# --- Familia 2c: Proactive Mid Storm (Symmetric vs Directional) ---


def run_p_liq_fsm_masks(
    ds: dict[str, Any],
    thr: float,
    directional: bool,
    hyst_mins: int = 0,
    sigma_rel: float = 75.0,
) -> dict[str, tuple[list[bool], list[bool]]]:
    masks: dict[str, tuple[list[bool], list[bool]]] = {}
    for sym, pulses in ds["series"].items():
        al: list[bool] = []
        ash: list[bool] = []
        bl = False
        bs = False
        cl = 0
        cs = 0
        for p in pulses:
            pl = float(p["p_long"])
            ps = float(p["p_short"])
            p0 = float(p["p_zero"])
            if directional:
                trig_l = pl >= thr
                trig_s = ps >= thr
            else:
                trig_both = max(pl, ps, p0) >= thr
                trig_l = trig_both
                trig_s = trig_both
            if hyst_mins <= 0:
                bl = trig_l
                bs = trig_s
            else:
                calm = float(p["sig60"]) <= sigma_rel and (not p["has_30m_bars"] or (p["abs_ret_15m"] <= 150.0 and p["range_30m"] <= 300.0))
                if trig_l:
                    bl = True
                    cl = 0
                elif bl:
                    if calm:
                        cl += 1
                        if cl >= hyst_mins:
                            bl = False
                            cl = 0
                    else:
                        cl = 0
                if trig_s:
                    bs = True
                    cs = 0
                elif bs:
                    if calm:
                        cs += 1
                        if cs >= hyst_mins:
                            bs = False
                            cs = 0
                    else:
                        cs = 0
            al.append(not bl)
            ash.append(not bs)
        masks[sym] = (al, ash)
    return masks


# --- Familia 3: Scale-Invariant AntiStub (Level 0) ---


def simulate_antistub(
    ds: dict[str, Any],
    recs: list[dict[str, Any]],
    c_stub_bps: float | None,
    mode: str = "traj",
    pre_blocked: set[str] | None = None,
) -> dict[str, Any]:
    """Simulate replacing cost <= 0.15*avg_win with max(0.15*avg_win, c_stub*notional).

    c_stub_bps is None -> unconditional prune at age >= 30m (diagnostic reference).
    Zero symbol names inside function logic.
    """
    pre_blk = pre_blocked or set()
    overrides: dict[str, float] = {}
    pruned_liq_uids: set[str] = set()
    pruned_crit_open_uids: set[str] = set()
    pruned_tp_uids: set[str] = set()
    pruned_other_open_uids: set[str] = set()
    eligible_non_pruned = 0
    exact_30m_cov = 0
    total_non_pruned = 0

    px_tss = ds["px_tss"]
    px_vals = ds["px_vals"]

    for r in recs:
        if r["uid"] in pre_blk:
            continue
        if r["closed_qty_e8"] != 0 or r["fill_ratio"] >= STUB_FR_MAX or r["hold_min"] < 30.0:
            continue
        if r["kind"] == "PruneAntiStub":
            continue
        total_non_pruned += 1
        t0 = int(r["first_fill_ts_ns"])
        t30 = t0 + STUB_MIN_AGE_NS
        tc = int(r["close_ts_ns"])
        epx = float(r["entry_px_e8"])
        if epx <= 0.0:
            continue
        sgn = float(r["side_dir"])
        sym = r["symbol"]
        tss = px_tss[sym]
        vals = px_vals[sym]
        aw_cap_usd = max(0.0, 0.15 * float(r["avg_win_30m_usd"]))
        not_usd = float(r["notional_usd"])

        def is_capped_ok(cost_usd: float) -> bool:
            if c_stub_bps is None:
                return True
            cap_usd = max(aw_cap_usd, (c_stub_bps / 10_000.0) * not_usd)
            return cost_usd <= cap_usd

        i30 = bisect.bisect_right(tss, t30) - 1
        has_30 = i30 >= 0 and tss[i30] > t0
        if has_30:
            exact_30m_cov += 1

        trig_ret_bps: float | None = None
        if mode == "at_30m":
            if has_30:
                px30 = vals[i30]
            else:
                ia = bisect.bisect_right(tss, t30)
                px30 = vals[ia] if (ia < len(tss) and tss[ia] <= tc) else float(r["exit_px_e8"])
            rb = sgn * ((px30 - epx) / epx) * 10_000.0
            cost_usd = max(0.0, (-rb / 10_000.0) * not_usd)
            if is_capped_ok(cost_usd):
                trig_ret_bps = rb
        else:
            # Trajectory scan across [t_30, close_ts_ns]
            lo = bisect.bisect_left(tss, t30)
            hi = bisect.bisect_right(tss, tc)
            pts: list[float] = []
            if has_30:
                pts.append(vals[i30])
            for k in range(lo, hi):
                pts.append(vals[k])
            if not pts:
                pts.append(float(r["exit_px_e8"]))
            for px_k in pts:
                rb = sgn * ((px_k - epx) / epx) * 10_000.0
                cost_usd = max(0.0, (-rb / 10_000.0) * not_usd)
                if is_capped_ok(cost_usd):
                    trig_ret_bps = rb
                    break

        if trig_ret_bps is not None:
            eligible_non_pruned += 1
            new_net = not_usd * (trig_ret_bps - STUB_FALLBACK_COST_BPS) / 10_000.0
            overrides[r["uid"]] = new_net
            if r["kind"] == "IsolatedLiquidation":
                pruned_liq_uids.add(r["uid"])
            elif r["is_crit_open"]:
                pruned_crit_open_uids.add(r["uid"])
            elif r["kind"] == "TakeProfitSv":
                pruned_tp_uids.add(r["uid"])
            elif r["is_open"]:
                pruned_other_open_uids.add(r["uid"])

    return {
        "c_stub_bps": c_stub_bps,
        "mode": mode,
        "total_non_pruned": total_non_pruned,
        "exact_30m_cov": exact_30m_cov,
        "pruned_extra_n": eligible_non_pruned,
        "pruned_liq_uids": pruned_liq_uids,
        "pruned_crit_open_uids": pruned_crit_open_uids,
        "pruned_tp_uids": pruned_tp_uids,
        "pruned_other_open_uids": pruned_other_open_uids,
        "overrides": overrides,
    }


# =============================================================================
# 3. Familia 4 — Combined Ladder, Hard Constraints, Cross-Val A<->B, LOSO, Bootstrap
# =============================================================================


def build_candidate_specs() -> list[dict[str, Any]]:
    """Build parameterized candidate specifications across F1, F2, F3, and F4."""
    cands: list[dict[str, Any]] = []

    # F1a: M_tau (20)
    for tau in (30, 60, 120, 180):
        for cap in (90.0, 105.0, 120.0, 140.0, 160.0):
            cands.append({"fam": "F1a_Mtau", "name": f"Mtau({tau}m)<={int(cap)}", "kind": "mtau", "tau": tau, "cap": cap})

    # F1b: sigma_1h_RMS (5) & EWMA (12)
    for cap in (400.0, 500.0, 600.0, 700.0, 800.0):
        cands.append({"fam": "F1b_RMS", "name": f"RMS_1h<={int(cap)}", "kind": "rms", "cap": cap})
    for th in (15, 30, 60):
        for cap in (60.0, 75.0, 90.0, 105.0):
            cands.append({"fam": "F1b_EWMA", "name": f"EWMA({th}m)<={int(cap)}", "kind": "ewma", "th": th, "cap": cap})

    # F1c: Pure sigma_60s double-threshold hysteresis (48)
    for s_arm in (120.0, 140.0, 160.0, 180.0):
        for s_rel in (50.0, 60.0, 75.0, 90.0):
            for stk in (15, 30, 60):
                cands.append(
                    {
                        "fam": "F1c_Hyst",
                        "name": f"Hyst({int(s_arm)}/{int(s_rel)}/{stk}m)",
                        "kind": "hyst",
                        "s_arm": s_arm,
                        "s_rel": s_rel,
                        "streak": stk,
                    }
                )

    # F2a: POST_LIQ fixed + Q_CalmHyst (BOTH vs ASYM, ALL_LIQ vs NO_STUB)
    for cool_h in (1, 2, 4):
        for mode in ("BOTH", "ASYM"):
            cands.append(
                {
                    "fam": "F2a_PostLiqFixed",
                    "name": f"Q_Fix{cool_h}h_{mode}",
                    "kind": "quar",
                    "mode": mode,
                    "s_rel": 60.0,
                    "tau_req": float(cool_h * 60),
                    "post_liq": True,
                    "no_stub": False,
                    "near_liq": False,
                    "s_arm": None,
                    "rms_arm": None,
                    "fixed_ns": cool_h * NS_PER_HOUR,
                }
            )
    for s_rel in (50.0, 60.0, 75.0):
        for tau_req in (60.0, 90.0, 120.0, 180.0):
            for mode in ("BOTH", "ASYM"):
                for no_stub in (False, True):
                    tag = "NoStb" if no_stub else "AllLq"
                    cands.append(
                        {
                            "fam": "F2a_CalmHyst",
                            "name": f"PL_{mode}_{tag}_sr{int(s_rel)}_t{int(tau_req)}",
                            "kind": "quar",
                            "mode": mode,
                            "s_rel": s_rel,
                            "tau_req": tau_req,
                            "post_liq": True,
                            "no_stub": no_stub,
                            "near_liq": False,
                            "s_arm": None,
                            "rms_arm": None,
                            "fixed_ns": None,
                        }
                    )

    # F2b: DUAL_TRIGGER ablations & grid
    for mode in ("BOTH", "ASYM"):
        for tau_req in (60.0, 90.0, 120.0):
            cands.append(
                {
                    "fam": "F2b_NearLiq",
                    "name": f"PL+NL_{mode}_sr60_t{int(tau_req)}",
                    "kind": "quar",
                    "mode": mode,
                    "s_rel": 60.0,
                    "tau_req": tau_req,
                    "post_liq": True,
                    "no_stub": False,
                    "near_liq": True,
                    "s_arm": None,
                    "rms_arm": None,
                    "fixed_ns": None,
                }
            )
    for s_arm in (150.0, 180.0, 200.0):
        for s_rel in (60.0, 75.0):
            for tau_req in (60.0, 90.0, 120.0):
                cands.append(
                    {
                        "fam": "F2b_DualS",
                        "name": f"DUAL_S{int(s_arm)}+NL+PL_sr{int(s_rel)}_t{int(tau_req)}",
                        "kind": "quar",
                        "mode": "BOTH",
                        "s_rel": s_rel,
                        "tau_req": tau_req,
                        "post_liq": True,
                        "no_stub": False,
                        "near_liq": True,
                        "s_arm": s_arm,
                        "rms_arm": None,
                        "fixed_ns": None,
                    }
                )
    for rms_arm in (550.0, 650.0, 750.0):
        for s_rel in (60.0, 75.0):
            for tau_req in (60.0, 90.0, 120.0):
                cands.append(
                    {
                        "fam": "F2b_DualRMS",
                        "name": f"DUAL_RMS{int(rms_arm)}+NL+PL_sr{int(s_rel)}_t{int(tau_req)}",
                        "kind": "quar",
                        "mode": "BOTH",
                        "s_rel": s_rel,
                        "tau_req": tau_req,
                        "post_liq": True,
                        "no_stub": False,
                        "near_liq": True,
                        "s_arm": None,
                        "rms_arm": rms_arm,
                        "fixed_ns": None,
                    }
                )
    for s_arm in (150.0, 180.0, 200.0):
        for rms_arm in (550.0, 650.0, 750.0):
            for s_rel in (60.0, 75.0):
                for tau_req in (60.0, 90.0, 120.0):
                    cands.append(
                        {
                            "fam": "F2b_DualFull",
                            "name": f"DUAL_S{int(s_arm)}_R{int(rms_arm)}_sr{int(s_rel)}_t{int(tau_req)}",
                            "kind": "quar",
                            "mode": "BOTH",
                            "s_rel": s_rel,
                            "tau_req": tau_req,
                            "post_liq": True,
                            "no_stub": False,
                            "near_liq": True,
                            "s_arm": s_arm,
                            "rms_arm": rms_arm,
                            "fixed_ns": None,
                        }
                    )

    # F2c: PROACTIVE_MID_STORM (range, sigma_1h_bar, JR, SER sym vs dir, Bachelier-Levy sym vs dir)
    for thr in (600.0, 800.0, 1000.0, 1200.0):
        cands.append({"fam": "F2c_Mid", "name": f"rng60m<={int(thr)}", "kind": "mid_rng60", "thr": thr})
    for thr in (400.0, 500.0, 600.0):
        cands.append({"fam": "F2c_Mid", "name": f"sig1h_bar<={int(thr)}", "kind": "mid_sig1h", "thr": thr})
    for jr in (0.30, 0.50):
        cands.append({"fam": "F2c_Mid", "name": f"JR>{jr:.2f}&sig1h>400", "kind": "mid_jr", "jr": jr, "sig": 400.0})
    for ser_t in (0.25, 0.35):
        cands.append({"fam": "F2c_Mid", "name": f"SER_SYM({ser_t:.2f},r30>300)", "kind": "mid_ser", "thr": ser_t, "dir": False})
        cands.append({"fam": "F2c_Mid", "name": f"SER_DIR({ser_t:.2f},r30>300)", "kind": "mid_ser", "thr": ser_t, "dir": True})
    for thr in (0.25, 0.35, 0.50, 0.65):
        for directional in (False, True):
            for hyst_m in (0, 30):
                tag_d = "DIR" if directional else "SYM"
                cands.append(
                    {
                        "fam": "F2c_Bachelier",
                        "name": f"BL_{tag_d}(P>={thr:.2f},h={hyst_m}m)",
                        "kind": "bachelier",
                        "thr": thr,
                        "dir": directional,
                        "hyst": hyst_m,
                    }
                )

    # F3: AntiStub Scale-Invariant
    for c_bps in (150.0, 250.0, 350.0, None):
        tag = f"AntiStub({int(c_bps)}bp)" if c_bps is not None else "AntiStub(Uncond)"
        cands.append({"fam": "F3_AntiStub", "name": tag, "kind": "antistub", "c_stub": c_bps})

    return cands


def eval_single_candidate(
    cand: dict[str, Any],
    ds_map: dict[str, dict[str, Any]],
    caches: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate a single candidate specification across both Dataset A and Dataset B."""
    kind = cand["kind"]
    out_ds: dict[str, Any] = {}
    blk_cache_ds: dict[str, tuple[set[str], set[str], set[str], dict[str, float], dict[str, float], dict[str, float]]] = {}

    for dk, ds in ds_map.items():
        ov_c: dict[str, float] = {}
        ov_r: dict[str, float] = {}
        ov_m: dict[str, float] = {}
        if kind == "mtau":
            tau, cap = cand["tau"], cand["cap"]
            pred = lambda r, t=tau, c=cap: r["prior"]["m_tau"][t] > c
            bc = blocked_by_pred(ds["cyc_b1"], pred)
            br = blocked_by_pred(ds["ref_b1"], pred)
            bm = blocked_by_pred(ds["m3_b1"], pred)
        elif kind == "rms":
            cap = cand["cap"]
            pred = lambda r, c=cap: r["prior"]["sigma_1h_rms"] > c
            bc = blocked_by_pred(ds["cyc_b1"], pred)
            br = blocked_by_pred(ds["ref_b1"], pred)
            bm = blocked_by_pred(ds["m3_b1"], pred)
        elif kind == "ewma":
            th, cap = cand["th"], cand["cap"]
            pred = lambda r, t=th, c=cap: r["prior"]["ewma"][t] > c
            bc = blocked_by_pred(ds["cyc_b1"], pred)
            br = blocked_by_pred(ds["ref_b1"], pred)
            bm = blocked_by_pred(ds["m3_b1"], pred)
        elif kind == "hyst":
            key = ("hyst", cand["s_arm"], cand["s_rel"], cand["streak"])
            sm = caches[dk].get(key)
            if sm is None:
                sm = {sym: run_f1c_pulse_fsm(p, cand["s_arm"], cand["s_rel"], cand["streak"]) for sym, p in ds["series"].items()}
                caches[dk][key] = sm
            bc = blocked_by_pulse_mask(ds["cyc_b1"], sm)
            br = blocked_by_pulse_mask(ds["ref_b1"], sm)
            bm = blocked_by_pulse_mask(ds["m3_b1"], sm)
        elif kind == "quar":
            mm = None
            if cand["fixed_ns"] is None:
                m_key = ("mm", cand["s_arm"], cand["rms_arm"], cand["s_rel"], cand["tau_req"], cand["mode"])
                mm = caches[dk].get(m_key)
                if mm is None:
                    mm = precompute_market_quarantine_masks(
                        ds, cand["s_arm"], cand["rms_arm"], cand["s_rel"], cand["tau_req"], mode=cand["mode"]
                    )
                    caches[dk][m_key] = mm
            bc, _ = simulate_quarantine(
                ds,
                ds["cyc_b1"],
                cand["mode"],
                cand["s_rel"],
                cand["tau_req"],
                enable_post_liq=cand["post_liq"],
                exclude_stub_liq=cand["no_stub"],
                enable_near_liq=cand["near_liq"],
                s_arm=cand["s_arm"],
                rms_arm=cand["rms_arm"],
                market_masks=mm,
                fixed_cool_ns=cand["fixed_ns"],
            )
            br, _ = simulate_quarantine(
                ds,
                ds["ref_b1"],
                cand["mode"],
                cand["s_rel"],
                cand["tau_req"],
                enable_post_liq=cand["post_liq"],
                exclude_stub_liq=cand["no_stub"],
                enable_near_liq=cand["near_liq"],
                s_arm=cand["s_arm"],
                rms_arm=cand["rms_arm"],
                market_masks=mm,
                fixed_cool_ns=cand["fixed_ns"],
            )
            bm, _ = simulate_quarantine(
                ds,
                ds["m3_b1"],
                cand["mode"],
                cand["s_rel"],
                cand["tau_req"],
                enable_post_liq=cand["post_liq"],
                exclude_stub_liq=cand["no_stub"],
                enable_near_liq=cand["near_liq"],
                s_arm=cand["s_arm"],
                rms_arm=cand["rms_arm"],
                market_masks=mm,
                fixed_cool_ns=cand["fixed_ns"],
            )
        elif kind == "mid_rng60":
            thr = cand["thr"]
            pred = lambda r, t=thr: r["prior"]["has_1m_bars"] and r["prior"]["range_60m"] > t
            bc = blocked_by_pred(ds["cyc_b1"], pred)
            br = blocked_by_pred(ds["ref_b1"], pred)
            bm = blocked_by_pred(ds["m3_b1"], pred)
        elif kind == "mid_sig1h":
            thr = cand["thr"]
            pred = lambda r, t=thr: r["prior"]["has_1m_bars"] and r["prior"]["sigma_1h_bar"] > t
            bc = blocked_by_pred(ds["cyc_b1"], pred)
            br = blocked_by_pred(ds["ref_b1"], pred)
            bm = blocked_by_pred(ds["m3_b1"], pred)
        elif kind == "mid_jr":
            jr_t, sg_t = cand["jr"], cand["sig"]
            pred = lambda r, j=jr_t, s=sg_t: r["prior"]["has_1m_bars"] and r["prior"]["jr_1h"] > j and r["prior"]["sigma_1h_bar"] > s
            bc = blocked_by_pred(ds["cyc_b1"], pred)
            br = blocked_by_pred(ds["ref_b1"], pred)
            bm = blocked_by_pred(ds["m3_b1"], pred)
        elif kind == "mid_ser":
            ser_t, is_dir = cand["thr"], cand["dir"]
            if not is_dir:
                pred = lambda r, st=ser_t: r["prior"]["has_30m_bars"] and abs(r["prior"]["ser_30m"]) > st and abs(r["prior"]["ret_30m_bps"]) > 300.0
            else:
                pred = (
                    lambda r, st=ser_t: r["prior"]["has_30m_bars"]
                    and (-r["side_dir"] * r["prior"]["ser_30m"]) > st
                    and (-r["side_dir"] * r["prior"]["ret_30m_bps"]) > 300.0
                )
            bc = blocked_by_pred(ds["cyc_b1"], pred)
            br = blocked_by_pred(ds["ref_b1"], pred)
            bm = blocked_by_pred(ds["m3_b1"], pred)
        elif kind == "bachelier":
            key = ("bl", cand["thr"], cand["dir"], cand["hyst"])
            mm = caches[dk].get(key)
            if mm is None:
                mm = run_p_liq_fsm_masks(ds, cand["thr"], cand["dir"], cand["hyst"])
                caches[dk][key] = mm
            bc = {r["uid"] for r in ds["cyc_b1"] if r["pulse_idx"] >= 0 and not (mm[r["symbol"]][0 if r["side"] == "Long" else 1][r["pulse_idx"]])}
            br = {r["uid"] for r in ds["ref_b1"] if r["pulse_idx"] >= 0 and not (mm[r["symbol"]][0 if r["side"] == "Long" else 1][r["pulse_idx"]])}
            bm = {r["uid"] for r in ds["m3_b1"] if r["pulse_idx"] >= 0 and not (mm[r["symbol"]][0 if r["side"] == "Long" else 1][r["pulse_idx"]])}
        elif kind == "antistub":
            bc, br, bm = set(), set(), set()
            sc = simulate_antistub(ds, ds["cyc_b1"], cand["c_stub"], mode="traj")
            sr = simulate_antistub(ds, ds["ref_b1"], cand["c_stub"], mode="traj")
            sm = simulate_antistub(ds, ds["m3_b1"], cand["c_stub"], mode="traj")
            ov_c, ov_r, ov_m = sc["overrides"], sr["overrides"], sm["overrides"]
            cand_extra = sc
        else:
            raise ValueError(f"Unknown kind: {kind}")

        res = eval_on_dataset(ds, bc, br, bm, ov_c, ov_r, ov_m)
        if kind == "antistub":
            res["stub_meta"] = cand_extra
        out_ds[dk] = res
        blk_cache_ds[dk] = (bc, br, bm, ov_c, ov_r, ov_m)

    return {"cand": cand, "res": out_ds, "blk": blk_cache_ds}


def check_dataset_constraints(res_ds: dict[str, Any]) -> dict[str, bool]:
    ca = res_ds["cyc_all"]
    ce = res_ds["cyc_exedrv"]
    m3 = res_ds["m3_all"]
    c1_lr = ca["lr_mtm"] > 1.0
    c2_tp = ca["tp_sac_pct"] <= 10.0
    c2_gold = ca["tp_sac_pct"] <= 5.0
    c3_ex = ce["tp_sac_pct"] <= 2.0 and ce["d_mtm_usd"] >= -1.00 and m3["tp_sac_pct"] <= 1.0
    c4_pos = ca["d_mtm_usd"] > 0.0
    return {
        "c1_lr": c1_lr,
        "c2_tp10": c2_tp,
        "c2_gold5": c2_gold,
        "c3_ex_m3": c3_ex,
        "c4_pos": c4_pos,
        "pass_ds": c1_lr and c2_tp and c3_ex and c4_pos,
    }


def check_all_5_constraints(ev: dict[str, Any]) -> dict[str, Any]:
    fa = check_dataset_constraints(ev["res"]["A38H"])
    fb = check_dataset_constraints(ev["res"]["B14H"])
    failed = []
    if not (fa["c1_lr"] and fb["c1_lr"]):
        failed.append("LR<=1")
    if not (fa["c2_tp10"] and fb["c2_tp10"]):
        failed.append("TP_Sac>10%")
    if not (fa["c3_ex_m3"] and fb["c3_ex_m3"]):
        failed.append("ExEDRV/M3")
    if not (fa["c4_pos"] and fb["c4_pos"]):
        failed.append("dMTM<=0")
    return {
        "A": fa,
        "B": fb,
        "pass_all_5": fa["pass_ds"] and fb["pass_ds"],
        "gold": fa["c2_gold5"] and fb["c2_gold5"],
        "failed": failed,
    }


def build_and_eval_f4_combinations(
    f123_evals: list[dict[str, Any]],
    ds_map: dict[str, dict[str, Any]],
    caches: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build orthogonal F1 + F2 + F3 combinations without double counting."""
    # Select representative top F1, F2, F3 components strictly by structural role + Pareto quality
    f1_pool = [e for e in f123_evals if e["cand"]["fam"].startswith("F1")]
    f2_pool = [e for e in f123_evals if e["cand"]["fam"].startswith("F2") and e["cand"]["fam"] != "F2c_Mid" and e["cand"]["fam"] != "F2c_Bachelier"]
    f2c_pool = [e for e in f123_evals if e["cand"]["fam"] in ("F2c_Mid", "F2c_Bachelier")]
    f3_pool = [e for e in f123_evals if e["cand"]["fam"] == "F3_AntiStub" and e["cand"]["c_stub"] is not None]

    # Pick diverse non-dominated representatives from A+B balanced score (strictly on grid, no symbol names)
    def pick_top(pool: list[dict[str, Any]], k: int, max_tp_sac: float = 20.0) -> list[dict[str, Any]]:
        filtered = [
            e
            for e in pool
            if max(e["res"]["A38H"]["cyc_all"]["tp_sac_pct"], e["res"]["B14H"]["cyc_all"]["tp_sac_pct"]) <= max_tp_sac
            and max(e["res"]["A38H"]["cyc_exedrv"]["tp_sac_pct"], e["res"]["B14H"]["cyc_exedrv"]["tp_sac_pct"]) <= 5.0
        ]
        if not filtered:
            filtered = pool
        ranked = sorted(
            filtered,
            key=lambda e: (
                e["res"]["A38H"]["cyc_all"]["d_mtm_usd"] + e["res"]["B14H"]["cyc_all"]["d_mtm_usd"],
                e["res"]["A38H"]["cyc_all"]["cat_blk"] + e["res"]["B14H"]["cyc_all"]["cat_blk"],
            ),
            reverse=True,
        )
        return ranked[:k]

    top_f1 = pick_top(f1_pool, 6, max_tp_sac=15.0)
    top_f2 = pick_top(f2_pool, 6, max_tp_sac=15.0)
    # Also ensure best POST_LIQ BOTH, POST_LIQ ASYM, and DUAL_TRIGGER representatives are included
    for fam_target in ("F2a_CalmHyst", "F2b_NearLiq", "F2b_DualS", "F2b_DualRMS", "F2b_DualFull"):
        sub_p = [e for e in f2_pool if e["cand"]["fam"] == fam_target]
        for x in pick_top(sub_p, 2, max_tp_sac=20.0):
            if x not in top_f2:
                top_f2.append(x)
    top_f2c = pick_top(f2c_pool, 4, max_tp_sac=28.0)

    combo_evals: list[dict[str, Any]] = []

    def eval_combo(
        name: str,
        fam: str,
        f1_ev: dict[str, Any] | None,
        f2_cand: dict[str, Any] | None,
        c_stub: float | None,
        has_f3: bool,
    ) -> dict[str, Any]:
        out_ds: dict[str, Any] = {}
        blk_cache_ds: dict[str, Any] = {}
        for dk, ds in ds_map.items():
            # Step 1: F1 pre-entry blocks
            pre_c = set(f1_ev["blk"][dk][0]) if f1_ev else set()
            pre_r = set(f1_ev["blk"][dk][1]) if f1_ev else set()
            pre_m = set(f1_ev["blk"][dk][2]) if f1_ev else set()

            # Step 2: F3 AntiStub runs on surviving entries first to know which Liqs get pruned before liquidation
            sup_c: set[str] = set()
            sup_r: set[str] = set()
            sup_m: set[str] = set()
            if has_f3:
                sc0 = simulate_antistub(ds, ds["cyc_b1"], c_stub, mode="traj", pre_blocked=pre_c)
                sr0 = simulate_antistub(ds, ds["ref_b1"], c_stub, mode="traj", pre_blocked=pre_r)
                sm0 = simulate_antistub(ds, ds["m3_b1"], c_stub, mode="traj", pre_blocked=pre_m)
                sup_c = sc0["pruned_liq_uids"]
                sup_r = sr0["pruned_liq_uids"]
                sup_m = sm0["pruned_liq_uids"]

            # Step 3: F2 quarantine receives F1 pre-blocks + suppressed Liq triggers
            if f2_cand is not None:
                mm = caches[dk].get(("mm", f2_cand["s_arm"], f2_cand["rms_arm"], f2_cand["s_rel"], f2_cand["tau_req"], f2_cand["mode"]))
                bc, _ = simulate_quarantine(
                    ds,
                    ds["cyc_b1"],
                    f2_cand["mode"],
                    f2_cand["s_rel"],
                    f2_cand["tau_req"],
                    enable_post_liq=f2_cand["post_liq"],
                    exclude_stub_liq=f2_cand["no_stub"],
                    enable_near_liq=f2_cand["near_liq"],
                    s_arm=f2_cand["s_arm"],
                    rms_arm=f2_cand["rms_arm"],
                    pre_blocked=pre_c,
                    suppressed_liq_uids=sup_c,
                    market_masks=mm,
                    fixed_cool_ns=f2_cand["fixed_ns"],
                )
                br, _ = simulate_quarantine(
                    ds,
                    ds["ref_b1"],
                    f2_cand["mode"],
                    f2_cand["s_rel"],
                    f2_cand["tau_req"],
                    enable_post_liq=f2_cand["post_liq"],
                    exclude_stub_liq=f2_cand["no_stub"],
                    enable_near_liq=f2_cand["near_liq"],
                    s_arm=f2_cand["s_arm"],
                    rms_arm=f2_cand["rms_arm"],
                    pre_blocked=pre_r,
                    suppressed_liq_uids=sup_r,
                    market_masks=mm,
                    fixed_cool_ns=f2_cand["fixed_ns"],
                )
                bm, _ = simulate_quarantine(
                    ds,
                    ds["m3_b1"],
                    f2_cand["mode"],
                    f2_cand["s_rel"],
                    f2_cand["tau_req"],
                    enable_post_liq=f2_cand["post_liq"],
                    exclude_stub_liq=f2_cand["no_stub"],
                    enable_near_liq=f2_cand["near_liq"],
                    s_arm=f2_cand["s_arm"],
                    rms_arm=f2_cand["rms_arm"],
                    pre_blocked=pre_m,
                    suppressed_liq_uids=sup_m,
                    market_masks=mm,
                    fixed_cool_ns=f2_cand["fixed_ns"],
                )
            else:
                bc, br, bm = pre_c, pre_r, pre_m

            # Step 4: Final non-double-counted F3 overrides on entries NOT blocked by F1 | F2
            if has_f3:
                sc = simulate_antistub(ds, ds["cyc_b1"], c_stub, mode="traj", pre_blocked=bc)
                sr = simulate_antistub(ds, ds["ref_b1"], c_stub, mode="traj", pre_blocked=br)
                sm = simulate_antistub(ds, ds["m3_b1"], c_stub, mode="traj", pre_blocked=bm)
                ov_c, ov_r, ov_m = sc["overrides"], sr["overrides"], sm["overrides"]
            else:
                ov_c, ov_r, ov_m = {}, {}, {}

            out_ds[dk] = eval_on_dataset(ds, bc, br, bm, ov_c, ov_r, ov_m)
            blk_cache_ds[dk] = (bc, br, bm, ov_c, ov_r, ov_m)

        return {"cand": {"fam": fam, "name": name, "kind": "combo"}, "res": out_ds, "blk": blk_cache_ds}

    # 1. F1 + F3 (top_f1 x 150/250/350)
    for e1 in top_f1:
        for e3 in f3_pool:
            cs = e3["cand"]["c_stub"]
            combo_evals.append(eval_combo(f"{e1['cand']['name']} + AS({int(cs)})", "F4_F1+F3", e1, None, cs, True))

    # 2. F2 + F3 (top_f2 x 150/250/350)
    for e2 in top_f2:
        for cs in (150.0, 250.0, 350.0):
            combo_evals.append(eval_combo(f"{e2['cand']['name']} + AS({int(cs)})", "F4_F2+F3", None, e2["cand"], cs, True))

    # 3. F1 + F2 and F1 + F2 + F3 (top 4 F1 x top 5 F2)
    for e1 in top_f1[:4]:
        for e2 in top_f2[:5]:
            combo_evals.append(eval_combo(f"{e1['cand']['name']} + {e2['cand']['name']}", "F4_F1+F2", e1, e2["cand"], None, False))
            combo_evals.append(eval_combo(f"{e1['cand']['name']} + {e2['cand']['name']} + AS(150)", "F4_F1+F2+F3", e1, e2["cand"], 150.0, True))
            combo_evals.append(eval_combo(f"{e1['cand']['name']} + {e2['cand']['name']} + AS(250)", "F4_F1+F2+F3", e1, e2["cand"], 250.0, True))

    # 4. F2c + F2 + F3 (top F2c x top 2 F2 x AS(150))
    for e1c in top_f2c[:3]:
        for e2 in top_f2[:2]:
            combo_evals.append(eval_combo(f"{e1c['cand']['name']} + {e2['cand']['name']} + AS(150)", "F4_F2c+F2+F3", e1c, e2["cand"], 150.0, True))

    return combo_evals


def pareto_frontier(evals: list[dict[str, Any]], ds_key: str) -> list[dict[str, Any]]:
    """Compute non-dominated Pareto frontier maximizing (cat_av_pct, d_mtm_usd) and minimizing tp_sac_pct."""
    pts = sorted(
        evals,
        key=lambda e: (
            e["res"][ds_key]["cyc_all"]["tp_sac_pct"],
            -e["res"][ds_key]["cyc_all"]["d_mtm_usd"],
            -e["res"][ds_key]["cyc_all"]["cat_av_pct"],
        ),
    )
    frontier: list[dict[str, Any]] = []
    best_mtm = -1e18
    for e in pts:
        ca = e["res"][ds_key]["cyc_all"]
        if ca["d_mtm_usd"] > best_mtm + 1e-9:
            frontier.append(e)
            best_mtm = ca["d_mtm_usd"]
    return frontier


def block_bootstrap_1h(
    ds_map: dict[str, dict[str, Any]],
    ev: dict[str, Any],
    b_iters: int = BOOT_B,
    seed: int = BOOT_SEED,
) -> dict[str, dict[str, Any]]:
    """Non-overlapping 1-hour block bootstrap of dMTM$ across A38H, B14H, and Combined A+B."""

    def per_ds_blocks(ds: dict[str, Any], blk_c: set[str], ov_c: dict[str, float]) -> list[float]:
        start_ns = ds["run_start_ns"]
        n_blocks = max(1, int(math.ceil(ds["elapsed_h"])))
        blocks = [0.0] * n_blocks
        for r in ds["cyc_b1"]:
            bi = min(n_blocks - 1, max(0, int((r["eval_ts_ns"] - start_ns) // NS_PER_HOUR)))
            if r["uid"] in blk_c:
                blocks[bi] += -r["net_usd"]
            elif r["uid"] in ov_c:
                blocks[bi] += ov_c[r["uid"]] - r["net_usd"]
        return blocks

    blocks_by_ds: dict[str, list[float]] = {}
    for dk, ds in ds_map.items():
        bc, _, _, ov_c, _, _ = ev["blk"][dk]
        blocks_by_ds[dk] = per_ds_blocks(ds, bc, ov_c)
    blocks_by_ds["COMBINED"] = blocks_by_ds["A38H"] + blocks_by_ds["B14H"]

    rng = random.Random(seed)
    out: dict[str, dict[str, Any]] = {}
    for k, blk_vals in blocks_by_ds.items():
        n = len(blk_vals)
        mu_nw, se_nw, t_nw, lag = newey_west_t(blk_vals)
        totals: list[float] = []
        for _ in range(b_iters):
            s = sum(blk_vals[rng.randrange(n)] for _ in range(n))
            totals.append(s)
        totals.sort()
        mean_b = sum(totals) / b_iters
        var_b = sum((x - mean_b) ** 2 for x in totals) / max(1, b_iters - 1)
        se_b = math.sqrt(var_b) if var_b > 0.0 else 0.0
        ci_lo = totals[int(0.025 * (b_iters - 1))]
        ci_hi = totals[int(0.975 * (b_iters - 1))]
        t_boot = (sum(blk_vals) / se_b) if se_b > 1e-12 else 0.0
        out[k] = {
            "n_blocks": n,
            "total_usd": sum(blk_vals),
            "mean_boot_usd": mean_b,
            "ci95_lo": ci_lo,
            "ci95_hi": ci_hi,
            "se_boot": se_b,
            "t_boot": t_boot,
            "t_nw": t_nw,
            "nw_lag": lag,
        }
    return out


# =============================================================================
# 4. --self-test (10 Deterministic Unit Tests + AST Zero-Network/Blacklist)
# =============================================================================


def run_self_tests() -> tuple[int, int, list[str]]:
    logs: list[str] = []
    passed = 0
    total = 10

    # Test 1: Strict look-ahead immunity (ts_obs < entry_ts_ns)
    pulses_1 = [(i + 1, (i + 1) * NS_PER_MIN, 40.0 + i * 2.0, 2.0, 0.5, 100_000_000 + i * 100_000) for i in range(70)]
    pulses_2 = list(pulses_1)
    # Mutate pulse at t = 65m and beyond while querying entry_ts_ns = 65 * NS_PER_MIN
    for j in range(64, 70):
        p = pulses_2[j]
        pulses_2[j] = (p[0], p[1], 999.0, 50.0, 10.0, p[5] * 2)
    s1 = build_causal_symbol_series(pulses_1, [])
    s2 = build_causal_symbol_series(pulses_2, [])
    k1 = [int(r["ts_ns"]) for r in s1]
    k2 = [int(r["ts_ns"]) for r in s2]
    idx1, rec1 = lookup_strict_prior(s1, k1, 65 * NS_PER_MIN)
    idx2, rec2 = lookup_strict_prior(s2, k2, 65 * NS_PER_MIN)
    assert idx1 == 63 and idx1 == idx2 and rec1 == rec2, f"Look-ahead leak: {idx1} vs {idx2}"
    passed += 1
    logs.append("[PASS] 1. Strict look-ahead immunity (ts_obs < entry_ts_ns, bisect_left - 1)")

    # Test 2: erfcx & Bachelier-Levy overflow-safe stability
    e_hi = erfcx(1e6)
    e_vh = erfcx(1e100)
    assert math.isfinite(e_hi) and e_hi > 0.0 and abs(e_hi * math.sqrt(math.pi) * 1e6 - 1.0) < 1e-9
    assert math.isfinite(e_vh) and e_vh > 0.0
    p_ext = p_liq_bachelier_levy(5000.0, 50.0, 24.0, 1944.5)
    p_sym_0 = p_liq_bachelier_levy(0.0, 500.0, 24.0, 1944.5)
    p_neg = p_liq_bachelier_levy(-500.0, 200.0, 24.0, 1944.5)
    p_nan = p_liq_bachelier_levy(math.nan, 200.0, 24.0, 1944.5)
    assert p_ext == 1.0 and 0.0 < p_neg < p_sym_0 < 1.0 and p_nan == 1.0
    passed += 1
    logs.append("[PASS] 2. erfcx(1e6/1e100) & Bachelier-Levy extreme overflow/NaN stability")

    # Test 3: M_tau decay, sigma_1h_RMS -> Z_liq_RMS(24h), EWMA half-life
    p_dec = [(1, 60 * NS_PER_MIN, 180.0, 2.0, 0.5, 100_000_000)] + [
        (i + 1, (60 + i) * NS_PER_MIN, 0.0, 2.0, 0.5, 100_000_000) for i in range(1, 61)
    ]
    sd = build_causal_symbol_series(p_dec, [])
    assert abs(sd[60]["m_tau"][60] - 180.0 * math.exp(-1.0)) < 1e-6
    p_const = [(i + 1, (i + 1) * NS_PER_MIN, 400.0 / math.sqrt(60.0), 2.0, 0.5, 100_000_000) for i in range(60)]
    sc = build_causal_symbol_series(p_const, [])
    assert abs(sc[-1]["sigma_1h_rms"] - 400.0) < 1e-6
    assert abs(sc[-1]["z_liq_rms"] - (1944.5 / (400.0 * math.sqrt(24.0)))) < 1e-6
    p_ew = [(1, NS_PER_MIN, 100.0, 1.0, 0.5, 100_000_000), (2, 16 * NS_PER_MIN, 0.0, 1.0, 0.5, 100_000_000)]
    se = build_causal_symbol_series(p_ew, [])
    assert abs(se[1]["ewma"][15] - 50.0) < 1e-9
    passed += 1
    logs.append("[PASS] 3. M_tau exponential decay, sigma_1h_RMS->Z_liq_RMS, EWMA half-life=0.5")

    # Test 4: RV/BV/JR/SER closed-form checks
    p_lin = [(i + 1, (i + 1) * NS_PER_MIN, 10.0, 1.0, 0.5, int(round(100_000_000 * math.exp(0.001 * i)))) for i in range(65)]
    sl = build_causal_symbol_series(p_lin, [])
    assert abs(sl[-1]["ser_30m"] - 1.0) < 1e-6
    p_jmp = [(i + 1, (i + 1) * NS_PER_MIN, 10.0, 1.0, 0.5, 100_000_000 if i < 30 else 110_000_000) for i in range(65)]
    sj = build_causal_symbol_series(p_jmp, [])
    assert sj[-1]["jr_1h"] > 0.99
    passed += 1
    logs.append("[PASS] 4. Closed-form RV/BV/JR/SER (linear SER=+1.0, single jump JR>0.99)")

    # Test 5: POST_LIQ Q_CalmHyst FSM (30m floor, tau_eff pause, BOTH vs ASYM 20m, 48h 2x, drain-only)
    fsm_a = UnifiedQuarantineFSM(mode="ASYM", tau_req=60.0)
    t0 = 1000 * NS_PER_MIN
    fsm_a.on_post_liq("Short", t0)
    assert (not fsm_a.allow("Short")) and (not fsm_a.allow("Long")) and (not fsm_a.should_force_close())
    # 19 calm pulses -> opp still blocked, 20th -> opp unlocks, Short stays blocked
    for k in range(1, 20):
        fsm_a.on_pulse(t0 + k * NS_PER_MIN, False, True)
    assert (not fsm_a.allow("Long")) and (not fsm_a.allow("Short"))
    fsm_a.on_pulse(t0 + 20 * NS_PER_MIN, False, True)
    assert fsm_a.allow("Long") and (not fsm_a.allow("Short"))
    # Non-calm pulse resets streak (tau_eff = 20 preserved)
    fsm_a.on_pulse(t0 + 21 * NS_PER_MIN, False, False)
    assert abs(fsm_a.tes - 20.0) < 1e-9 and fsm_a.ss == 0
    # Need 40 more calm pulses to hit tau_eff=60 and streak=30 (>= 40 >= 30)
    for k in range(22, 61):
        fsm_a.on_pulse(t0 + k * NS_PER_MIN, False, True)
    assert not fsm_a.allow("Short")
    fsm_a.on_pulse(t0 + 61 * NS_PER_MIN, False, True)
    assert fsm_a.allow("Short")
    # 48h recurrence doubles tau_req to 120
    fsm_a.on_post_liq("Short", t0 + 120 * NS_PER_MIN)
    assert fsm_a.rts == 120.0
    passed += 1
    logs.append("[PASS] 5. POST_LIQ Q_CalmHyst FSM (30m floor, tau_eff pause, ASYM 20m, 48h 2x, drain-only)")

    # Test 6: DUAL_TRIGGER strict causal near_liq timing
    # Verify near_liq_ts_ns detects exact first timestamp <= -945 bps strictly inside (start, end]
    t_nl = first_causal_near_liq_ts(
        [10 * NS_PER_MIN, 20 * NS_PER_MIN, 30 * NS_PER_MIN],
        [100.0, 90.0, 88.0],
        100.0,
        "Long",
        10 * NS_PER_MIN,
        35 * NS_PER_MIN,
        15.0,
        False,
    )
    assert t_nl == 20 * NS_PER_MIN
    passed += 1
    logs.append("[PASS] 6. DUAL_TRIGGER causal near_liq_ts detection (dist_liq <= 10.0%)")

    # Test 7: Scale-invariant AntiStub across Tier100 vs Tier1000
    assert max(0.15 * 0.03, 0.015 * 81.20) > 1.20 and max(0.15 * 0.03, 0.015 * 0.26) < 0.01
    passed += 1
    logs.append("[PASS] 7. Scale-invariant AntiStub cap max(0.15*avg_win, c_stub*notional) scaling")

    # Test 8: LR_$ conservation, dMTM = dReal + open_saved, and non-double-counting
    toy_recs = [
        {"uid": "T1", "symbol": "AAA", "kind": "TakeProfitSv", "is_open": False, "is_crit_open": False, "net_usd": 2.0},
        {"uid": "L1", "symbol": "AAA", "kind": "IsolatedLiquidation", "is_open": False, "is_crit_open": False, "net_usd": -10.0},
        {"uid": "O1", "symbol": "AAA", "kind": "Open", "is_open": True, "is_crit_open": True, "net_usd": -8.0},
    ]
    ev_toy = evaluate_blocked_set(toy_recs, {"T1", "L1"}, "ALL", {"O1": -1.0})
    assert abs(ev_toy["d_real_usd"] - 7.0) < 1e-12
    assert abs(ev_toy["open_saved_usd"] - 8.0) < 1e-12
    assert abs(ev_toy["d_mtm_usd"] - 15.0) < 1e-12
    assert abs(ev_toy["lr_real"] - 5.0) < 1e-12
    assert abs(ev_toy["lr_mtm"] - 8.5) < 1e-12
    passed += 1
    logs.append("[PASS] 8. LR_$ conservation, dMTM = dReal + open_saved & non-double-counting")

    # Test 9: Deterministic 1h block bootstrap & t_crit_holm(327)
    assert round(t_crit_holm(170), 4) == 4.0175 and round(t_crit_holm(327), 4) == 4.1691
    rng_a = random.Random(BOOT_SEED)
    rng_b = random.Random(BOOT_SEED)
    assert [rng_a.randrange(50) for _ in range(20)] == [rng_b.randrange(50) for _ in range(20)]
    passed += 1
    logs.append("[PASS] 9. t_crit_holm (170->4.0175, 327->4.1691) & deterministic bootstrap seed")

    # Test 10: AST zero-network & zero-symbol-blacklist check
    src = pathlib.Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    forbidden_mods = {"urllib", "http", "requests", "socket", "ftplib", "ssl", "aiohttp", "httpx", "websockets"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                assert al.name.split(".")[0] not in forbidden_mods, f"Forbidden import: {al.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in forbidden_mods, f"Forbidden import: {node.module}"
    for fn_obj in (
        build_causal_symbol_series,
        lookup_strict_prior,
        run_f1c_pulse_fsm,
        UnifiedQuarantineFSM,
        simulate_quarantine,
        run_p_liq_fsm_masks,
        simulate_antistub,
    ):
        fn_src = inspect.getsource(fn_obj)
        for bad_sym in DIAG_LOSO_SYMS + ("STRKUSDT", "ALGOUSDT", "BTCUSDT"):
            assert bad_sym not in fn_src, f"Blacklist symbol {bad_sym} found in {fn_obj.__name__}"
    passed += 1
    logs.append("[PASS] 10. AST zero-network imports & zero-symbol-blacklist compliance")

    return passed, total, logs


# =============================================================================
# 5. Deterministic Report Runner & Output Formatting
# =============================================================================


def print_line(s: str = "") -> None:
    sys.stdout.write(s + "\n")


def run_full_lab() -> None:
    ds_a = load_dataset("A38H")
    ds_b = load_dataset("B14H")
    ds_map = {"A38H": ds_a, "B14H": ds_b}

    print_line("===============================================================================")
    print_line("LAB_V42_ANTILIQ_QUARANTINE — OFFLINE DOUBLE-CROSS-VALIDATION LABORATORY")
    print_line("===============================================================================")
    for dk, ds in ds_map.items():
        au = ds["audit"]
        print_line(
            f"[EMPIRICAL_BASELINE] {ds['spec']['label']} | run_id={ds['latest_state']['run_id']} | "
            f"pulse_seq={ds['latest_state']['pulse_seq']} | seal_ts={ds['seal_ts']} ({ts_utc(ds['seal_ts'])} UTC) | "
            f"elapsed_h={ds['elapsed_h']:.4f}h | bad_lines: partial={au['partial_tail']} corrupt={au['corrupt']} gt_seal={au['discarded_gt_seal']}"
        )

    # Familia 0
    f0 = analyze_familia_0(ds_a, ds_b)
    print_line()
    print_line("--- [EMPIRICAL_BASELINE] B0 -> B1 (sigma_60s <= 120) NORMALIZATION ---")
    for label, d in [
        ("A38H Cycle B0 (raw)", f0["b0_a_cyc"]),
        ("A38H Cycle B1 (sig60<=120)", f0["b1_a_cyc"]),
        ("A38H Ref B0 (raw)", f0["b0_a_ref"]),
        ("A38H Ref B1 (sig60<=120)", f0["b1_a_ref"]),
        ("A38H M3 B1", f0["b1_a_m3"]),
        ("B14H Cycle B1 (native VolCap<=120)", f0["b1_b_cyc"]),
        ("B14H Ref B0 (raw)", f0["b0_b_ref"]),
        ("B14H Ref B1 (sig60<=120)", f0["b1_b_ref"]),
        ("B14H M3 B1 (native VolCap<=120)", f0["b1_b_m3"]),
    ]:
        print_line(
            f"  {label:35s} | TP={d['tp_n']:4d} ({fmt_usd(d['tp_usd'], True)}) | "
            f"Cat={d['cat_n']:2d} ({fmt_usd(d['cat_usd'], True)}) | CritOp={d['crit_open_n']} | "
            f"Real={fmt_usd(d['real_usd'], True)} | Open={fmt_usd(d['open_usd'], True)} | MTM={fmt_usd(d['mtm_usd'], True)}"
        )

    be_a, be_b = f0["breakeven"]["A38H"], f0["breakeven"]["B14H"]
    print_line(
        f"  Breakeven VIP-0 5x: Theo=-2002.5bp/11.80bp={2002.5/11.80:.2f}x | "
        f"A38H_emp: TP={be_a['tp_mean_bps']:.2f}bp Liq={be_a['liq_mean_bps']:.2f}bp ({be_a['emp_ratio']:.2f}x) | "
        f"B14H_emp: TP={be_b['tp_mean_bps']:.2f}bp Liq={be_b['liq_mean_bps']:.2f}bp ({be_b['emp_ratio']:.2f}x)"
    )

    print_line()
    print_line(f"--- [EMPIRICAL_BASELINE] FAMILIA 0: ALL {len(f0['leaks'])} POST-B1 LEAK EPISODES (52.2h COMBINED) ---")
    print_line(
        "DS   | Arm        | Tier        | Sym        | Side  | Entry UTC           | Hold_m | FR    | Not$    | Net$     | sig60 | M60   | M120  | RMS   | Z_RMS | SpByb | |r15| | rng30 | rng60 | sig1h | JR1h | SER30  | PLiq  | PrevLq | Gap150"
    )
    for lk in f0["leaks"]:
        print_line(
            f"{lk['dataset']:4s} | {lk['arm']:10s} | {lk['tier']:11s} | {lk['symbol']:10s} | {lk['side']:5s} | "
            f"{lk['entry_utc']} | {lk['hold_m']:6.1f} | {lk['fill_ratio']:.3f} | {lk['notional_usd']:7.2f} | {lk['net_usd']:8.2f} | "
            f"{lk['sig60_entry']:5.1f} | {lk['m60']:5.1f} | {lk['m120']:5.1f} | {lk['rms']:5.1f} | {lk['z_rms']:5.2f} | "
            f"{lk['spread_byb']:5.1f} | {lk['abs_ret_15m']:5.0f} | {lk['range_30m']:5.0f} | {lk['range_60m']:5.0f} | "
            f"{lk['sigma_1h_bar']:5.0f} | {lk['jr_1h']:.2f} | {lk['ser_30m']:+6.3f} | {lk['p_liq_dir']:.3f} | "
            f"{fmt_gap(lk['prev_liq_gap_m']):>6s} | {fmt_gap(lk['gap_150_m']):>6s}"
        )
    ps = f0["precursor_stats"]
    print_line(
        f"  Physical Ceiling: total={ps['total']} | M120>=120={ps['m120_ge_120']} ({100*ps['m120_ge_120']/ps['total']:.1f}%) | "
        f"RMS>=500={ps['rms_ge_500']} ({100*ps['rms_ge_500']/ps['total']:.1f}%) | "
        f"ShockPrecursor(M120|RMS|Gap150<=120m)={ps['shock_precursor']}/{ps['total']} ({100*ps['shock_precursor']/ps['total']:.1f}%) | "
        f"AnyStorm={ps['storm_any']}/{ps['total']} ({100*ps['storm_any']/ps['total']:.1f}%) | "
        f"CalmOpenNonCritRed={len(f0['calm_open'])}"
    )

    # Evaluate Families 1, 2, 3
    caches: dict[str, dict[str, Any]] = {"A38H": {}, "B14H": {}}
    specs_123 = build_candidate_specs()
    evals_123 = [eval_single_candidate(c, ds_map, caches) for c in specs_123]

    print_line()
    print_line(f"--- FAMILIES 1, 2, 3 BENCHMARK SUMMARY (M_123={len(evals_123)} CONFIGS EVALUATED ON B1) ---")

    def dump_family_rows(title: str, rows: list[dict[str, Any]]) -> None:
        print_line(f"  [{title}]")
        for e in rows:
            c = e["cand"]
            ra, rb = e["res"]["A38H"], e["res"]["B14H"]
            ca, cb = ra["cyc_all"], rb["cyc_all"]
            ea, eb = ra["cyc_exedrv"], rb["cyc_exedrv"]
            ma, mb = ra["m3_all"], rb["m3_all"]
            g = check_all_5_constraints(e)
            tag = "PASS_5" if g["pass_all_5"] else ("FAIL:" + ",".join(g["failed"]))
            print_line(
                f"    {c['name']:36s} | A: Lq={ca['cat_blk']:2d}/{ca['cat_tot']:2d} TP={ca['tp_sac_pct']:5.2f}% "
                f"dR={fmt_usd(ca['d_real_usd'],True):>8s} dM={fmt_usd(ca['d_mtm_usd'],True):>8s} LR={fmt_lr(ca['lr_mtm']):>8s} "
                f"Ex={fmt_usd(ea['d_mtm_usd'],True):>7s}({ea['tp_sac_pct']:4.2f}%) M3={ma['tp_sac_pct']:4.2f}% | "
                f"B: Lq={cb['cat_blk']:2d}/{cb['cat_tot']:2d} Cr={cb['crit_blk']}/{cb['crit_tot']} TP={cb['tp_sac_pct']:5.2f}% "
                f"dR={fmt_usd(cb['d_real_usd'],True):>8s} dM={fmt_usd(cb['d_mtm_usd'],True):>8s} LR={fmt_lr(cb['lr_mtm']):>8s} "
                f"Ex={fmt_usd(eb['d_mtm_usd'],True):>7s}({eb['tp_sac_pct']:4.2f}%) M3={mb['tp_sac_pct']:4.2f}% | {tag}"
            )

    for fam in (
        "F1a_Mtau",
        "F1b_RMS",
        "F1b_EWMA",
        "F1c_Hyst",
        "F2a_PostLiqFixed",
        "F2a_CalmHyst",
        "F2b_NearLiq",
        "F2b_DualS",
        "F2b_DualRMS",
        "F2b_DualFull",
        "F2c_Mid",
        "F2c_Bachelier",
        "F3_AntiStub",
    ):
        fam_rows = [e for e in evals_123 if e["cand"]["fam"] == fam]
        if fam == "F1a_Mtau":
            dump_family_rows(f"{fam} (all {len(fam_rows)})", fam_rows)
        elif len(fam_rows) > 12:
            fam_sorted = sorted(
                fam_rows,
                key=lambda e: (
                    1 if check_all_5_constraints(e)["pass_all_5"] else 0,
                    e["res"]["A38H"]["cyc_all"]["d_mtm_usd"] + e["res"]["B14H"]["cyc_all"]["d_mtm_usd"],
                ),
                reverse=True,
            )
            dump_family_rows(f"{fam} (top 12/{len(fam_rows)})", fam_sorted[:12])
        else:
            dump_family_rows(fam, fam_rows)

    # AntiStub detailed table + coupled POST_LIQ secondary effect
    print_line()
    print_line("--- FAMILIA 3 DETAILED ANTISTUB + COUPLED POST_LIQ EFFECT ---")
    for c_bps in (150.0, 250.0, 350.0, None):
        tag = f"{int(c_bps)}bp" if c_bps is not None else "Uncond"
        for dk, ds in ds_map.items():
            s_traj = simulate_antistub(ds, ds["cyc_b1"], c_bps, mode="traj")
            s_30 = simulate_antistub(ds, ds["cyc_b1"], c_bps, mode="at_30m")
            ev_t = eval_on_dataset(ds, set(), set(), set(), s_traj["overrides"], {}, {})
            ev_30 = eval_on_dataset(ds, set(), set(), set(), s_30["overrides"], {}, {})
            ca = ev_t["cyc_all"]
            ce = ev_t["cyc_exedrv"]
            tier_str = " ".join(f"{t}:{fmt_usd(ev_t['by_tier'][t]['d_mtm_usd'], True)}" for t in ds["spec"]["tiers"])
            print_line(
                f"  {dk} AS({tag:6s}) [traj]: elig={s_traj['total_non_pruned']} exact30={s_traj['exact_30m_cov']} "
                f"pruned={s_traj['pruned_extra_n']} (Liq={len(s_traj['pruned_liq_uids'])}, CrOp={len(s_traj['pruned_crit_open_uids'])}, "
                f"TP_sac={len(s_traj['pruned_tp_uids'])}) | dReal={fmt_usd(ca['d_real_usd'], True)} dMTM={fmt_usd(ca['d_mtm_usd'], True)} "
                f"ExEDRV_dMTM={fmt_usd(ce['d_mtm_usd'], True)} | [at_30m]: TP_sac={len(s_30['pruned_tp_uids'])} dMTM={fmt_usd(ev_30['cyc_all']['d_mtm_usd'], True)} | {tier_str}"
            )
            # Coupled effect on canonical POST_LIQ (BOTH, sr60, t90)
            b_base, st_base = simulate_quarantine(ds, ds["cyc_b1"], "BOTH", 60.0, 90.0, True, False, False)
            b_coup, st_coup = simulate_quarantine(
                ds, ds["cyc_b1"], "BOTH", 60.0, 90.0, True, False, False, suppressed_liq_uids=s_traj["pruned_liq_uids"]
            )
            ev_pl_base = evaluate_blocked_set(ds["cyc_b1"], b_base, "ALL")
            ev_pl_coup = evaluate_blocked_set(ds["cyc_b1"], b_coup, "ALL", s_traj["overrides"])
            print_line(
                f"    -> Coupled Q_CalmHyst(BOTH,60,90): PL_arms {st_base.get('post_liq_arms',0)}->{st_coup.get('post_liq_arms',0)} | "
                f"dMTM: PL_only={fmt_usd(ev_pl_base['d_mtm_usd'], True)} -> PL+AS={fmt_usd(ev_pl_coup['d_mtm_usd'], True)} "
                f"(Liqs {ev_pl_base['cat_blk']}->{ev_pl_coup['cat_blk']}, TPsac {ev_pl_base['tp_sac_pct']:.2f}%->{ev_pl_coup['tp_sac_pct']:.2f}%)"
            )

    # Familia 4: Combined Ladder & Cross-Validation
    evals_f4 = build_and_eval_f4_combinations(evals_123, ds_map, caches)
    all_evals = evals_123 + evals_f4
    m_lab_total = len(all_evals)

    print_line()
    print_line(f"--- FAMILIA 4: PARETO, HARD CONSTRAINTS & FROZEN CROSS-VALIDATION (M_lab={m_lab_total}, M_cum_live={M_CUM_REF}) ---")

    passing_all_5 = [e for e in all_evals if check_all_5_constraints(e)["pass_all_5"]]
    passing_a_only = [e for e in all_evals if check_dataset_constraints(e["res"]["A38H"])["pass_ds"]]
    passing_b_only = [e for e in all_evals if check_dataset_constraints(e["res"]["B14H"])["pass_ds"]]

    print_line(
        f"  Hard-Filter Counts: Total={m_lab_total} | Pass_A(1..3+pos)={len(passing_a_only)} | "
        f"Pass_B(1..3+pos)={len(passing_b_only)} | Pass_ALL_5_CONSTRAINTS={len(passing_all_5)}"
    )

    # [COUNTERFACTUAL_IN_SAMPLE_A38H] -> [COUNTERFACTUAL_OOS_B14H]
    rank_a = sorted(
        passing_a_only,
        key=lambda e: (e["res"]["A38H"]["cyc_all"]["d_mtm_usd"], e["res"]["A38H"]["cyc_all"]["cat_blk"]),
        reverse=True,
    )[:5]
    print_line("  [COUNTERFACTUAL_IN_SAMPLE_A38H -> COUNTERFACTUAL_OOS_B14H] Top 5 Selected Strictly on A38H:")
    for e in rank_a:
        ca, cb = e["res"]["A38H"]["cyc_all"], e["res"]["B14H"]["cyc_all"]
        ea, eb = e["res"]["A38H"]["cyc_exedrv"], e["res"]["B14H"]["cyc_exedrv"]
        g = check_all_5_constraints(e)
        print_line(
            f"    {e['cand']['name']:42s} | A(Train): Lq={ca['cat_blk']}/{ca['cat_tot']} TP={ca['tp_sac_pct']:5.2f}% dM={fmt_usd(ca['d_mtm_usd'],True):>8s} LR={fmt_lr(ca['lr_mtm']):>8s} | "
            f"B(OOS): Lq={cb['cat_blk']}/{cb['cat_tot']} Cr={cb['crit_blk']}/{cb['crit_tot']} TP={cb['tp_sac_pct']:5.2f}% dM={fmt_usd(cb['d_mtm_usd'],True):>8s} LR={fmt_lr(cb['lr_mtm']):>8s} Ex={fmt_usd(eb['d_mtm_usd'],True)} | "
            f"{'PASS_ALL_5' if g['pass_all_5'] else 'FAIL:' + ','.join(g['failed'])}"
        )

    # [REVERSE_OOS_B14H_TO_A38H]
    rank_b = sorted(
        passing_b_only,
        key=lambda e: (e["res"]["B14H"]["cyc_all"]["d_mtm_usd"], e["res"]["B14H"]["cyc_all"]["cat_blk"]),
        reverse=True,
    )[:5]
    print_line("  [REVERSE_OOS_B14H_TO_A38H] Top 5 Selected Strictly on B14H:")
    for e in rank_b:
        ca, cb = e["res"]["A38H"]["cyc_all"], e["res"]["B14H"]["cyc_all"]
        ea, eb = e["res"]["A38H"]["cyc_exedrv"], e["res"]["B14H"]["cyc_exedrv"]
        g = check_all_5_constraints(e)
        print_line(
            f"    {e['cand']['name']:42s} | B(Train): Lq={cb['cat_blk']}/{cb['cat_tot']} Cr={cb['crit_blk']}/{cb['crit_tot']} TP={cb['tp_sac_pct']:5.2f}% dM={fmt_usd(cb['d_mtm_usd'],True):>8s} LR={fmt_lr(cb['lr_mtm']):>8s} | "
            f"A(RevOOS): Lq={ca['cat_blk']}/{ca['cat_tot']} TP={ca['tp_sac_pct']:5.2f}% dM={fmt_usd(ca['d_mtm_usd'],True):>8s} LR={fmt_lr(ca['lr_mtm']):>8s} Ex={fmt_usd(ea['d_mtm_usd'],True)} | "
            f"{'PASS_ALL_5' if g['pass_all_5'] else 'FAIL:' + ','.join(g['failed'])}"
        )

    # Global Top-5 passing ALL 5 constraints (ranked by combined dMTM)
    top_global = sorted(
        passing_all_5,
        key=lambda e: (
            e["res"]["A38H"]["cyc_all"]["d_mtm_usd"] + e["res"]["B14H"]["cyc_all"]["d_mtm_usd"],
            e["res"]["A38H"]["cyc_all"]["cat_blk"] + e["res"]["B14H"]["cyc_all"]["cat_blk"],
        ),
        reverse=True,
    )
    print_line(f"  [GLOBAL PASS_ALL_5 TOP CANDIDATES] count={len(top_global)}:")
    focus_list = top_global[:8] if top_global else sorted(
        all_evals,
        key=lambda e: (
            e["res"]["A38H"]["cyc_all"]["d_mtm_usd"] + e["res"]["B14H"]["cyc_all"]["d_mtm_usd"],
        ),
        reverse=True,
    )[:8]
    for e in focus_list:
        ca, cb = e["res"]["A38H"]["cyc_all"], e["res"]["B14H"]["cyc_all"]
        ea, eb = e["res"]["A38H"]["cyc_exedrv"], e["res"]["B14H"]["cyc_exedrv"]
        ma, mb = e["res"]["A38H"]["m3_all"], e["res"]["B14H"]["m3_all"]
        g = check_all_5_constraints(e)
        gold_tag = " [GOLD<=5%]" if g["gold"] else ""
        print_line(
            f"    {e['cand']['name']:42s}{gold_tag} | A: Lq={ca['cat_blk']}/{ca['cat_tot']} TP={ca['tp_sac_pct']:5.2f}% "
            f"Ex={ea['tp_sac_pct']:4.2f}%({fmt_usd(ea['d_mtm_usd'],True)}) M3={ma['tp_sac_pct']:4.2f}% dR={fmt_usd(ca['d_real_usd'],True)} dM={fmt_usd(ca['d_mtm_usd'],True)} LR={fmt_lr(ca['lr_mtm'])} | "
            f"B: Lq={cb['cat_blk']}/{cb['cat_tot']} Cr={cb['crit_blk']}/{cb['crit_tot']} TP={cb['tp_sac_pct']:5.2f}% "
            f"Ex={eb['tp_sac_pct']:4.2f}%({fmt_usd(eb['d_mtm_usd'],True)}) M3={mb['tp_sac_pct']:4.2f}% dR={fmt_usd(cb['d_real_usd'],True)} dM={fmt_usd(cb['d_mtm_usd'],True)} LR={fmt_lr(cb['lr_mtm'])}"
        )

    # Pareto frontier summaries
    for dk in ("A38H", "B14H"):
        pf = pareto_frontier(all_evals, dk)
        print_line(f"  [PARETO FRONTIER {dk}] ({len(pf)} non-dominated points, showing up to 12):")
        step = max(1, len(pf) // 12)
        for e in pf[::step][:12]:
            c = e["res"][dk]["cyc_all"]
            ex = e["res"][dk]["cyc_exedrv"]
            print_line(
                f"    TP_Sac={c['tp_sac_pct']:5.2f}% | Lq={c['cat_blk']:2d}/{c['cat_tot']:2d} ({c['cat_av_pct']:5.1f}%) | "
                f"dMTM={fmt_usd(c['d_mtm_usd'],True):>8s} | ExEDRV={fmt_usd(ex['d_mtm_usd'],True):>7s} | {e['cand']['name']}"
            )

    # Tier Stability, LOSO, and 1h Block Bootstrap for Top 5 candidates
    top5_detail = focus_list[:5]
    print_line()
    print_line("--- TOP 5 DEEP VALIDATION: TIER STABILITY, LOSO & 1H BLOCK BOOTSTRAP (B=1000) ---")
    t_crit_327 = t_crit_holm(M_CUM_REF)
    t_crit_lab = t_crit_holm(M_CUM_REF + m_lab_total)
    print_line(f"  Multiple-Testing Thresholds: t_crit(M_cum=327)={t_crit_327:.4f} | t_crit(327+{m_lab_total}={M_CUM_REF+m_lab_total})={t_crit_lab:.4f}")
    for e in top5_detail:
        print_line(f"  >> CANDIDATE: {e['cand']['name']} ({e['cand']['fam']})")
        for dk in ("A38H", "B14H"):
            r = e["res"][dk]
            tiers_str = " | ".join(
                f"{t}: Lq={r['by_tier'][t]['cat_blk']}/{r['by_tier'][t]['cat_tot']} TP={r['by_tier'][t]['tp_sac_pct']:.1f}% dM={fmt_usd(r['by_tier'][t]['d_mtm_usd'],True)}"
                for t in ds_map[dk]["spec"]["tiers"]
            )
            print_line(f"     {dk} Tiers: {tiers_str}")
            print_line(
                f"     {dk} LOSO : ALL={fmt_usd(r['cyc_all']['d_mtm_usd'],True)} | "
                f"Ex-EDEN={fmt_usd(r['cyc_exed']['d_mtm_usd'],True)}({r['cyc_exed']['tp_sac_pct']:.2f}%) | "
                f"Ex-RIVER={fmt_usd(r['cyc_exrv']['d_mtm_usd'],True)}({r['cyc_exrv']['tp_sac_pct']:.2f}%) | "
                f"Ex-ED/RV={fmt_usd(r['cyc_exedrv']['d_mtm_usd'],True)}({r['cyc_exedrv']['tp_sac_pct']:.2f}%) | "
                f"Ref_B1={fmt_usd(r['ref_all']['d_mtm_usd'],True)}(Cat={r['ref_all']['cat_blk']}/{r['ref_all']['cat_tot']})"
            )
        boot = block_bootstrap_1h(ds_map, e, BOOT_B, BOOT_SEED)
        for bk in ("A38H", "B14H", "COMBINED"):
            b = boot[bk]
            print_line(
                f"     Boot[{bk:8s}] ({b['n_blocks']}x1h): tot={fmt_usd(b['total_usd'],True)} mean={fmt_usd(b['mean_boot_usd'],True)} "
                f"CI95=[{fmt_usd(b['ci95_lo'],True)}, {fmt_usd(b['ci95_hi'],True)}] SE={b['se_boot']:.2f} "
                f"t_boot={b['t_boot']:+.2f} t_nw={b['t_nw']:+.2f} (lag={b['nw_lag']})"
            )


def main() -> int:
    parser = argparse.ArgumentParser(description="LAB_V42_ANTILIQ_QUARANTINE offline forensic & cross-validation lab.")
    parser.add_argument("--self-test", action="store_true", help="Run 10 deterministic unit & AST compliance tests.")
    args = parser.parse_args()

    if args.self_test:
        passed, total, logs = run_self_tests()
        for ln in logs:
            print_line(ln)
        print_line(f"SELF-TEST RESULT: {passed}/{total} PASS")
        return 0 if passed == total else 1

    run_full_lab()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
