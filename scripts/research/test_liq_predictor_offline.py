#!/usr/bin/env python3
"""Offline benchmark and mathematical audit for LIQ_HAZARD_DIR.

Causal directional liquidation-hazard predictor (Bachelier-Levy + signed
Kaufman SER_30m + 30-min hysteresis FSM) evaluated offline on a VORTEX-ALFA-4
snapshot without modifying any production source files.

Pure Python 3.12 stdlib, zero network calls, zero symbol blacklists,
strictly causal ts_ns <= t reconstruction, deterministic stdout.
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
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

EVAL_ARMS = ["M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1"]
CANONICAL_OBS_ARMS = ["M3_Ref", "M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1"]
TIERS_ORDER = ["Micro64", "Tier500", "Control2000"]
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
BARRIER_B_BPS = 1944.5
HORIZON_H = 24.0
KAPPAS = (0.30, 0.50)
P_ENTERS = (0.15, 0.25, 0.35, 0.50)
P_SYMS = (0.40, 0.55)


# =============================================================================
# Agent 1: Stochastic Physics (Overflow-Safe Bachelier-Levy) & Causal FSM
# =============================================================================


def erfcx(x: float) -> float:
    """Overflow-safe scaled complementary error function exp(x^2) * erfc(x).

    Uses a 25-term Laplace continued fraction for x >= 10.0, direct evaluation
    for -26.0 <= x < 10.0, and explicit NaN/Inf/underflow guards.
    """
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
    """First-passage probability P(max_{0<=t<=H} X_t >= B) for drifted Brownian motion.

    Uses the exact non-positive exponent factorization via erfcx(z) when z >= 0
    and the strictly negative exponent 2*mu*B/sigma^2 when z < 0.
    """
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
    """Shrunk directional adverse drift mu_adv(d) in bps/hour."""
    return kappa_mu * (ser_30m * ser_30m) * (-side_dir * ret_60m_bps)


def build_causal_symbol_series(
    pulses: list[tuple[int, int, float, float, float]],
    price_obs: list[tuple[int, float]],
) -> list[dict[str, Any]]:
    """Reconstruct strictly causal 1-min bars and 60-min estimators.

    Inputs:
      pulses: sorted [(pulse_seq, ts_ns, sigma_60s_bps, spread_byb_bps, spread_bin_bps)]
      price_obs: sorted [(ts_ns, price)]
    Contains zero symbol identifiers to guarantee structural blacklist immunity.
    """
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
            ser_30m_raw = (
                max(-1.0, min(1.0, net30 / path30)) if path30 > 1e-9 else 0.0
            )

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
    """Strictly causal ts <= ts_ns lookup; never clamps forward to future pulse_seq=1."""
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
    """Drain-only directional quarantine state machine with anti-flicker hysteresis."""

    p_enter: float
    p_sym: float
    exit_ratio: float = 0.5
    ser_exit_max: float = 0.35
    hysteresis_mins: int = 30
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
        # Drain-only invariant: never closes already-open positions.
        return False


def run_fsm_for_series(
    sym_series: list[dict[str, Any]],
    kappa_mu: float,
    p_enter: float,
    p_sym: float,
    hysteresis_mins: int = 30,
) -> list[dict[str, Any]]:
    """Run causal FSM step-by-step over a single symbol's pulse series."""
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


# =============================================================================
# Snapshot Ingestion & Causal Feature Precomputation
# =============================================================================


def ts_hms(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%H:%M:%S")


def ts_utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def load_jsonl(path: pathlib.Path) -> tuple[list[dict[str, Any]], int]:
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


def load_snapshot_bundle(snap_dir: pathlib.Path) -> dict[str, Any]:
    vault_dir = snap_dir / "vault_v4_168h"
    latest_state = json.loads(
        (vault_dir / "latest_state.json").read_text(encoding="utf-8")
    )
    reg_sym: dict[str, dict[int, tuple[int, float, float, float]]] = defaultdict(dict)
    px_obs: dict[str, list[tuple[int, float]]] = defaultdict(list)

    arms_trades: dict[str, list[dict[str, Any]]] = {}
    arms_events: dict[str, list[dict[str, Any]]] = {}
    bad_total = 0

    for arm in CANONICAL_OBS_ARMS:
        ad = vault_dir / arm
        tr, tr_bad = load_jsonl(ad / "trades.jsonl")
        ev, ev_bad = load_jsonl(ad / "events.jsonl")
        bad_total += tr_bad + ev_bad
        arms_trades[arm] = tr
        arms_events[arm] = ev
        for t in tr:
            if int(t["entry_px_e8"]) > 0:
                px_obs[str(t["symbol"])].append(
                    (int(t["first_fill_ts_ns"]), float(t["entry_px_e8"]))
                )
            if int(t["exit_px_e8"]) > 0:
                px_obs[str(t["symbol"])].append(
                    (int(t["close_ts_ns"]), float(t["exit_px_e8"]))
                )
        for e in ev:
            et = e.get("event_type")
            if et == "funding_settlement" and int(e.get("mark_price_e8", 0)) > 0:
                px_obs[str(e["symbol"])].append(
                    (int(e["ts_ns"]), float(e["mark_price_e8"]))
                )
            elif et == "liquidation" and int(e.get("mark_px_e8", 0)) > 0:
                px_obs[str(e["symbol"])].append(
                    (int(e["ts_ns"]), float(e["mark_px_e8"]))
                )

    for arm in ["M1_CycleV1", "M4_CycleV1"]:
        rg, rg_bad = load_jsonl(vault_dir / arm / "regime_1m.jsonl")
        bad_total += rg_bad
        for r in rg:
            p = int(r["pulse_seq"])
            ts = int(r["ts_ns"])
            for s in r["symbols"]:
                reg_sym[str(s["symbol"])][p] = (
                    ts,
                    float(s["sigma_60s_bps"]),
                    float(s["spread_bps"]),
                    float(s["spread_bin_bps"]),
                )

    # Check Cycle V1==V2==V3 equivalence dynamically
    cycle_eq: dict[str, bool] = {}
    for prefix in ["M1_Cycle", "M4_Cycle"]:
        tag = prefix.replace("_", "")
        b1_p = vault_dir / f"{prefix}V1" / "trades.jsonl"
        if b1_p.exists():
            b1 = b1_p.read_text(encoding="utf-8").replace(f"{tag}V1", "ARM")
            eq_all = True
            for v in ("V2", "V3"):
                vp = vault_dir / f"{prefix}{v}" / "trades.jsonl"
                if not vp.exists():
                    eq_all = False
                elif vp.read_text(encoding="utf-8").replace(f"{tag}{v}", "ARM") != b1:
                    eq_all = False
            cycle_eq[prefix] = eq_all

    series: dict[str, list[dict[str, Any]]] = {}
    ts_keys: dict[str, list[int]] = {}
    for sym in sorted(reg_sym):
        pulses = sorted(
            (p, vals[0], vals[1], vals[2], vals[3])
            for p, vals in reg_sym[sym].items()
        )
        obs = sorted(set(px_obs.get(sym, [])))
        ser = build_causal_symbol_series(pulses, obs)
        series[sym] = ser
        ts_keys[sym] = [int(r["ts_ns"]) for r in ser]

    # Pre-enrich closed trades and open positions across EVAL_ARMS
    items: list[dict[str, Any]] = []
    pre_pulse_cnt = 0
    for arm in EVAL_ARMS:
        enum_arm = DIR_TO_ARM_ENUM[arm]
        for t in arms_trades[arm]:
            sym = str(t["symbol"])
            sig_ts = int(t["signal_ts_ns"])
            sig60 = float(t["sigma_60s_bps"])
            sp_byb = float(t["spread_byb_bps"])
            rec = lookup_causal_record(
                series[sym], ts_keys[sym], sig_ts, sig60, sp_byb
            )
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
                    "symbol": sym,
                    "side": str(t["side"]),
                    "side_dir": d,
                    "ts_ns": sig_ts,
                    "close_ts_ns": int(t["close_ts_ns"]),
                    "pulse_idx": idx,
                    "net_usd": int(t["net_e8"]) / 1e8,
                    "upnl_usd": 0.0,
                    "exit_reason": str(t["exit_reason"]),
                    "mae_bps": float(t["mae_bps"]),
                    "sig60": sig60,
                    "sp_byb": sp_byb,
                    "z_rv1s": rec["z_liq_rv1s"],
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
                }
            )
        for p in latest_state["open_positions"]:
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
            upnl_usd = int(p["upnl_e8"]) / 1e8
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
                    "symbol": sym,
                    "side": str(p["side"]),
                    "side_dir": d,
                    "ts_ns": ent_ts,
                    "close_ts_ns": int(latest_state["ts_ns"]),
                    "pulse_idx": idx,
                    "net_usd": 0.0,
                    "upnl_usd": upnl_usd,
                    "exit_reason": "OPEN_ZOMBIE",
                    "mae_bps": abs(min(0.0, upnl_pct_not)) * 100.0,
                    "sig60": float(rec["sig60"]),
                    "sp_byb": float(rec["sp_byb"]),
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
                }
            )

    return {
        "snap_dir": snap_dir,
        "latest_state": latest_state,
        "series": series,
        "ts_keys": ts_keys,
        "items": items,
        "bad_total": bad_total,
        "pre_pulse_cnt": pre_pulse_cnt,
        "cycle_eq": cycle_eq,
    }


# =============================================================================
# Agent 2: Evaluation Helpers (Pareto, ROC/PR-AUC, Lead-Time, LOSO)
# =============================================================================


def fmt_num(val: float | None, w: int = 6, prec: int = 3, plus: bool = False) -> str:
    if val is None or not math.isfinite(val):
        return f"{'N/A':>{w}s}"
    spec = f"{w}.{prec}f" if not plus else f"+{w}.{prec}f"
    return format(val, spec)


def stat_vec(xs: list[float]) -> dict[str, float]:
    vals = sorted(x for x in xs if x is not None and math.isfinite(x))
    n = len(vals)
    if n == 0:
        return {"n": 0.0, "min": 0.0, "med": 0.0, "mean": 0.0, "p90": 0.0, "max": 0.0}
    med = vals[n // 2] if n % 2 == 1 else 0.5 * (vals[n // 2 - 1] + vals[n // 2])
    p90 = vals[int(0.90 * (n - 1))]
    return {
        "n": float(n),
        "min": vals[0],
        "med": med,
        "mean": sum(vals) / n,
        "p90": p90,
        "max": vals[-1],
    }


def compute_roc_pr_auc(y_true: list[int], scores: list[float]) -> tuple[float, float]:
    """Exact tie-aware trapezoidal ROC-AUC and step-wise Average Precision PR-AUC."""
    n = len(y_true)
    pos = sum(y_true)
    neg = n - pos
    if pos == 0 or neg == 0:
        return math.nan, math.nan
    pairs = sorted(zip(scores, y_true), key=lambda x: -x[0])
    tp = fp = 0
    prev_tp = prev_fp = 0
    roc_area = 0.0
    pr_ap = 0.0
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


def compute_binary_metrics(
    y_true: list[int], y_pred: list[int]
) -> dict[str, float]:
    tp = sum(1 for y, p in zip(y_true, y_pred) if y == 1 and p == 1)
    fp = sum(1 for y, p in zip(y_true, y_pred) if y == 0 and p == 1)
    fn = sum(1 for y, p in zip(y_true, y_pred) if y == 1 and p == 0)
    tn = sum(1 for y, p in zip(y_true, y_pred) if y == 0 and p == 0)
    pos = tp + fn
    neg = fp + tn
    rec = (tp / pos) if pos > 0 else math.nan
    prec = (tp / (tp + fp)) if (tp + fp) > 0 else 0.0
    fpr = (fp / neg) if neg > 0 else math.nan
    f1 = (2.0 * tp / (2.0 * tp + fp + fn)) if (2 * tp + fp + fn) > 0 else 0.0
    return {
        "tp": float(tp),
        "fp": float(fp),
        "pos": float(pos),
        "neg": float(neg),
        "recall": rec,
        "precision": prec,
        "fpr": fpr,
        "f1": f1,
    }


def make_fsm_bundle(
    series: dict[str, list[dict[str, Any]]],
    kappa_mu: float,
    p_enter: float,
    p_sym: float,
    hysteresis_mins: int = 30,
) -> dict[str, list[dict[str, Any]]]:
    return {
        sym: run_fsm_for_series(series[sym], kappa_mu, p_enter, p_sym, hysteresis_mins)
        for sym in sorted(series)
    }


def make_allow_fn(
    kind: str,
    param: Any,
    fsm_bundle: dict[str, list[dict[str, Any]]] | None = None,
):
    if kind == "M0":
        return lambda it: True
    if kind == "M1_sig60":
        th = float(param)
        return lambda it: it["sig60"] <= th
    if kind == "M1_zrv1s":
        th = float(param)
        return lambda it: it["z_rv1s"] >= th
    if kind == "M1_combo":
        sig_th, z_th = param
        return lambda it: (it["sig60"] <= sig_th) and (it["z_rv1s"] >= z_th)
    if kind in ("M2", "M3"):
        assert fsm_bundle is not None
        k_mu = float(param["kappa"])
        use_liq_guard = kind == "M3"

        def _allow(it: dict[str, Any]) -> bool:
            idx = it["pulse_idx"]
            if idx >= 0:
                frec = fsm_bundle[it["symbol"]][idx]
                ok = frec["allow_long"] if it["side"] == "Long" else frec["allow_short"]
                if not ok:
                    return False
            if use_liq_guard:
                if it["p_liq"][k_mu] >= 0.10 and it["sp_byb"] > 4.0:
                    return False
            return True

        return _allow
    raise ValueError(f"Unknown rule kind: {kind}")


def eval_arm_subset(
    items: list[dict[str, Any]], allow_fn: Any
) -> dict[str, float]:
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


def build_rule_catalog(
    series: dict[str, list[dict[str, Any]]]
) -> dict[str, Any]:
    """Precompute FSM bundles and allow functions for M0/M1/M2/M2_0m/M3."""
    fsm_30: dict[tuple[float, float, float], dict[str, list[dict[str, Any]]]] = {}
    fsm_0: dict[tuple[float, float, float], dict[str, list[dict[str, Any]]]] = {}
    for k in KAPPAS:
        for pe in P_ENTERS:
            for ps in P_SYMS:
                fsm_30[(k, pe, ps)] = make_fsm_bundle(series, k, pe, ps, 30)
                fsm_0[(k, pe, ps)] = make_fsm_bundle(series, k, pe, ps, 0)

    specs: list[dict[str, Any]] = [
        {"id": "M0", "group": "M0", "label": "M0: Baseline (No Filter)", "fn": make_allow_fn("M0", None)},
        {"id": "M1a", "group": "M1", "label": "M1a: sigma_60s <= 60", "fn": make_allow_fn("M1_sig60", 60.0)},
        {"id": "M1b", "group": "M1", "label": "M1b: Z_liq_rv1s >= 1.00", "fn": make_allow_fn("M1_zrv1s", 1.00)},
        {"id": "M1c", "group": "M1", "label": "M1c: sig60<=60 & Z>=1.00", "fn": make_allow_fn("M1_combo", (60.0, 1.00))},
    ]
    for k in KAPPAS:
        for pe in P_ENTERS:
            for ps in P_SYMS:
                cfg = {"kappa": k, "p_enter": pe, "p_sym": ps}
                specs.append(
                    {
                        "id": f"M2_k{k:.2f}_pe{pe:.2f}_ps{ps:.2f}",
                        "group": "M2",
                        "cfg": cfg,
                        "label": f"M2(k={k:.2f},Pe={pe:.2f},Ps={ps:.2f})",
                        "fn": make_allow_fn("M2", cfg, fsm_30[(k, pe, ps)]),
                    }
                )
    for k in KAPPAS:
        for pe in P_ENTERS:
            for ps in P_SYMS:
                cfg = {"kappa": k, "p_enter": pe, "p_sym": ps}
                specs.append(
                    {
                        "id": f"M2_0m_k{k:.2f}_pe{pe:.2f}_ps{ps:.2f}",
                        "group": "M2_0m",
                        "cfg": cfg,
                        "label": f"M2_0m(k={k:.2f},Pe={pe:.2f},Ps={ps:.2f})",
                        "fn": make_allow_fn("M2", cfg, fsm_0[(k, pe, ps)]),
                    }
                )
    for k in KAPPAS:
        for pe in P_ENTERS:
            for ps in P_SYMS:
                cfg = {"kappa": k, "p_enter": pe, "p_sym": ps}
                specs.append(
                    {
                        "id": f"M3_k{k:.2f}_pe{pe:.2f}_ps{ps:.2f}",
                        "group": "M3",
                        "cfg": cfg,
                        "label": f"M3(k={k:.2f},Pe={pe:.2f},Ps={ps:.2f})",
                        "fn": make_allow_fn("M3", cfg, fsm_30[(k, pe, ps)]),
                    }
                )
    return {
        "specs": specs,
        "by_id": {s["id"]: s for s in specs},
        "fsm_30": fsm_30,
        "fsm_0": fsm_0,
    }


def select_best_by_pareto(
    specs: list[dict[str, Any]], items: list[dict[str, Any]]
) -> dict[str, Any]:
    """Select best rule on pooled items: maximize CatAv first, then MTM_d$, then min TP_Sac%."""
    best_spec = specs[0]
    best_key: tuple[float, float, float] = (-1e18, -1e18, -1e18)
    for sp in specs:
        res = eval_arm_subset(items, sp["fn"])
        key = (res["cat_av"], res["mtm_d"], -res["tp_sac_pct"])
        if key > best_key:
            best_key = key
            best_spec = sp
    return best_spec


# =============================================================================
# Report Sections
# =============================================================================


def print_section_1_integrity(bundle: dict[str, Any]) -> None:
    print("=" * 108)
    print("[SECTION 1] SNAPSHOT INTEGRITY, CAUSAL 1M-BAR COVERAGE & MICROSTRUCTURE")
    print("=" * 108)
    ls = bundle["latest_state"]
    items = bundle["items"]
    closed = [it for it in items if it["kind"] == "closed"]
    opens = [it for it in items if it["kind"] == "open"]
    cov_cl = sum(1 for it in closed if it["has_1m_bars"])
    cov_op = sum(1 for it in opens if it["has_1m_bars"])
    print(f"Snapshot dir     : {bundle['snap_dir'].as_posix()} | run_id={ls['run_id']}")
    print(
        f"latest_state.json: pulse_seq={ls['pulse_seq']} ts={ts_utc(int(ls['ts_ns']))} UTC "
        f"| bad_lines={bundle['bad_total']} | drift_e8={ls['global_max_abs_drift_e8']}"
    )
    print(f"Cycle V1==V2==V3 : {bundle['cycle_eq']}")
    print(
        f"Eval sample (4a) : closed={len(closed)} (1m_bar_cov={cov_cl}/{len(closed)} "
        f"[{100.0*cov_cl/max(1,len(closed)):.1f}%]) | open={len(opens)} "
        f"(1m_bar_cov={cov_op}/{len(opens)}) | pre_pulse1={bundle['pre_pulse_cnt']}"
    )

    ratios: list[float] = []
    jrs: list[float] = []
    sers: list[float] = []
    upds: list[float] = []
    for sym in sorted(bundle["series"]):
        for r in bundle["series"][sym]:
            if r["has_1m_bars"]:
                ratios.append(r["sigma_1h_rv1s"] / r["sigma_1h_bar"])
                jrs.append(float(r["jump_ratio"]))
                sers.append(abs(float(r["ser_30m"])))
                upds.append(float(r["upd_60"]))
    sr = stat_vec(ratios)
    sj = stat_vec(jrs)
    ss = stat_vec(sers)
    su = stat_vec(upds)
    print(
        f"1m-bar valid pts : n={int(sr['n'])} | upd_60m med={su['med']:.0f} p90={su['p90']:.0f} "
        f"| sig_rv1s/sig_bar med={sr['med']:.2f}x mean={sr['mean']:.2f}x"
    )
    print(
        f"BNS jump & SER30 : BV_1h irregular jump_ratio med={sj['med']:.3f} p90={sj['p90']:.3f} "
        f"| |SER_30m| med={ss['med']:.3f} p90={ss['p90']:.3f}"
    )


def print_section_2_benchmarks(
    bundle: dict[str, Any], catalog: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    print("\n" + "=" * 108)
    print("[SECTION 2] BENCHMARKS M0 vs M1 vs M2 (HYST 30m) vs M2_0m (DIAG) vs M3 (+LIQ GUARD)")
    print("=" * 108)
    items = bundle["items"]
    by_arm = {a: [it for it in items if it["arm"] == a] for a in EVAL_ARMS}
    specs = catalog["specs"]

    m2_specs = [s for s in specs if s["group"] == "M2"]
    m2_0m_specs = [s for s in specs if s["group"] == "M2_0m"]
    m3_specs = [s for s in specs if s["group"] == "M3"]

    best_m2 = select_best_by_pareto(m2_specs, items)
    best_m2_0m = select_best_by_pareto(m2_0m_specs, items)
    best_m3 = select_best_by_pareto(m3_specs, items)

    print(
        f"Selected M2 (best Pareto full-sample): {best_m2['label']} | "
        f"M2_0m: {best_m2_0m['label']} | M3: {best_m3['label']}"
    )

    print("\n-- Table 2A: Arm-Level Pareto Frontier (All 3 Tiers Summed per Arm) --")
    hdr = (
        f"{'Rule':27s} | {'M1_Ref':28s} | {'M1_CycleV1':28s} | "
        f"{'M4_Ref':28s} | {'M4_CycleV1':28s}"
    )
    print(hdr)
    show_2a = (
        [s for s in specs if s["group"] in ("M0", "M1", "M2")]
        + [catalog["by_id"]["M2_0m_k0.30_pe0.50_ps0.40"], catalog["by_id"]["M2_0m_k0.30_pe0.35_ps0.40"]]
        + ([best_m2_0m] if best_m2_0m["id"] not in ("M2_0m_k0.30_pe0.50_ps0.40", "M2_0m_k0.30_pe0.35_ps0.40") else [])
        + [s for s in m3_specs if s["cfg"]["p_sym"] == 0.40]
        + ([best_m3] if best_m3["cfg"]["p_sym"] != 0.40 else [])
    )
    for sp in show_2a:
        parts = []
        for a in EVAL_ARMS:
            r = eval_arm_subset(by_arm[a], sp["fn"])
            parts.append(
                f"{int(r['cat_av']):2d}/{int(r['base_cat']):2d} "
                f"s={r['tp_sac_pct']:4.1f}% "
                f"R={r['real_d']:+6.1f} M={r['mtm_d']:+6.1f}"
            )
        print(f"{sp['label']:27s} | " + " | ".join(parts))

    print("\n-- Table 2B: Per-Tier Breakdown (Micro64, Tier500, Control2000) --")
    rep_ids = [
        "M0",
        "M1a",
        "M1b",
        "M2_k0.30_pe0.25_ps0.40",
        "M2_k0.30_pe0.35_ps0.40",
        best_m2["id"],
        best_m2_0m["id"],
        best_m3["id"],
    ]
    seen_ids: list[str] = []
    for rid in rep_ids:
        if rid not in seen_ids:
            seen_ids.append(rid)

    print(
        f"{'Arm':10s} {'Tier':11s} {'Rule':27s} | {'CatAv':>5s} {'LiqAv':>5s} "
        f"{'TP_Sac%':>7s} {'ZmbAv':>5s} {'Real_d$':>8s} {'Open_d$':>8s} {'MTM_d$':>8s}"
    )
    for a in EVAL_ARMS:
        for tier in TIERS_ORDER:
            sub = [it for it in by_arm[a] if it["tier"] == tier]
            for rid in seen_ids:
                sp = catalog["by_id"][rid]
                r = eval_arm_subset(sub, sp["fn"])
                print(
                    f"{a:10s} {tier:11s} {sp['label']:27s} | "
                    f"{int(r['cat_av']):2d}/{int(r['base_cat']):2d} "
                    f"{int(r['liq_av']):2d}/{int(r['base_liq']):2d} "
                    f"{r['tp_sac_pct']:6.1f}% "
                    f"{int(r['zmb_av']):2d}/{int(r['base_zmb']):2d} "
                    f"{r['real_d']:+8.2f} {r['open_d']:+8.2f} {r['mtm_d']:+8.2f}"
                )

    print("\n-- Table 2C: Subset (a) Causal 1m-Bar Covered vs Subset (b) Full Sample --")
    cov_items = [it for it in items if it["has_1m_bars"]]
    for sub_lbl, sub_items in [
        ("(a) 1m_bar_covered", cov_items),
        ("(b) Full_sample", items),
    ]:
        print(f"  [{sub_lbl}] total_items={len(sub_items)}")
        for rid in seen_ids:
            sp = catalog["by_id"][rid]
            parts = []
            for a in EVAL_ARMS:
                a_sub = [it for it in sub_items if it["arm"] == a]
                r = eval_arm_subset(a_sub, sp["fn"])
                parts.append(
                    f"{a}:{int(r['cat_av'])}/{int(r['base_cat'])} "
                    f"sac={r['tp_sac_pct']:4.1f}% M={r['mtm_d']:+6.1f}"
                )
            print(f"    {sp['label']:27s} | " + " | ".join(parts))

    return {"best_m2": best_m2, "best_m2_0m": best_m2_0m, "best_m3": best_m3}


def print_section_3_asymmetry(
    bundle: dict[str, Any],
    catalog: dict[str, Any],
    best_rules: dict[str, dict[str, Any]],
) -> None:
    print("\n" + "=" * 108)
    print("[SECTION 3] CRITICAL ASYMMETRY TEST (RIVERUSDT & EDENUSDT) & Control2000 SPOTLIGHT")
    print("=" * 108)
    items = bundle["items"]
    compare_ids = []
    for rid in [
        "M1a",
        "M1b",
        "M2_k0.30_pe0.25_ps0.40",
        "M2_k0.30_pe0.35_ps0.40",
        "M2_k0.30_pe0.50_ps0.40",
        best_rules["best_m2"]["id"],
        best_rules["best_m2_0m"]["id"],
        best_rules["best_m3"]["id"],
    ]:
        if rid not in compare_ids:
            compare_ids.append(rid)

    print("-- Table 3A: Directional Blocking Decomposition on RIVERUSDT & EDENUSDT --")
    print(
        f"{'Arm':10s} {'Symbol':9s} {'Rule':27s} | {'L_Blk':>7s} {'S_Blk':>7s} | "
        f"{'L_CatAv':>7s} {'S_CatAv':>7s} | {'L_MTM_d$':>8s} {'S_MTM_d$':>8s}"
    )
    targets = [
        ("M1_Ref", "RIVERUSDT"),
        ("M1_CycleV1", "RIVERUSDT"),
        ("M1_Ref", "EDENUSDT"),
        ("M1_CycleV1", "EDENUSDT"),
        ("M4_Ref", "EDENUSDT"),
        ("M4_CycleV1", "EDENUSDT"),
    ]
    for arm, sym in targets:
        l_items = [
            it for it in items if it["arm"] == arm and it["symbol"] == sym and it["side"] == "Long"
        ]
        s_items = [
            it for it in items if it["arm"] == arm and it["symbol"] == sym and it["side"] == "Short"
        ]
        for rid in compare_ids:
            sp = catalog["by_id"][rid]
            rl = eval_arm_subset(l_items, sp["fn"])
            rs = eval_arm_subset(s_items, sp["fn"])
            l_tot_c = sum(1 for x in l_items if x["kind"] == "closed")
            s_tot_c = sum(1 for x in s_items if x["kind"] == "closed")
            print(
                f"{arm:10s} {sym:9s} {sp['label']:27s} | "
                f"{int(rl['blk_closed']):3d}/{l_tot_c:3d} "
                f"{int(rs['blk_closed']):3d}/{s_tot_c:3d} | "
                f"{int(rl['cat_av']):3d}/{int(rl['base_cat']):3d} "
                f"{int(rs['cat_av']):3d}/{int(rs['base_cat']):3d} | "
                f"{rl['mtm_d']:+8.2f} {rs['mtm_d']:+8.2f}"
            )

    print("\n-- Table 3B: M1_CycleV1 Control2000 Spotlight (RIVERUSDT Long TPs vs Short Liq) --")
    c2_all = [
        it for it in items if it["arm"] == "M1_CycleV1" and it["tier"] == "Control2000"
    ]
    c2_rv_l = [it for it in c2_all if it["symbol"] == "RIVERUSDT" and it["side"] == "Long"]
    c2_rv_s = [it for it in c2_all if it["symbol"] == "RIVERUSDT" and it["side"] == "Short"]
    print(
        f"{'Rule':27s} | {'RV_L_TP_Kept':>12s} {'RV_S_LiqAv':>10s} "
        f"{'RV_L_d$':>8s} {'RV_S_d$':>8s} | {'C2_All_TP_Sac%':>14s} "
        f"{'C2_Real_d$':>10s} {'C2_MTM_d$':>10s}"
    )
    for rid in ["M0"] + compare_ids:
        sp = catalog["by_id"][rid]
        r_all = eval_arm_subset(c2_all, sp["fn"])
        r_rvl = eval_arm_subset(c2_rv_l, sp["fn"])
        r_rvs = eval_arm_subset(c2_rv_s, sp["fn"])
        tp_kept = int(r_rvl["base_tp"] - r_rvl["tp_sac"])
        print(
            f"{sp['label']:27s} | "
            f"{tp_kept:5d}/{int(r_rvl['base_tp']):2d}     "
            f"{int(r_rvs['liq_av']):4d}/{int(r_rvs['base_liq']):1d}     "
            f"{r_rvl['mtm_d']:+8.2f} {r_rvs['mtm_d']:+8.2f} | "
            f"{r_all['tp_sac_pct']:13.1f}% "
            f"{r_all['real_d']:+10.2f} {r_all['mtm_d']:+10.2f}"
        )


def print_section_4_tails_and_leadtime(
    bundle: dict[str, Any],
    catalog: dict[str, Any],
    best_rules: dict[str, dict[str, Any]],
) -> None:
    print("\n" + "=" * 108)
    print("[SECTION 4] TAIL PROXY BENCHMARK (TAIL_300 / TAIL_500 / CATASTROPHIC) & LEAD-TIME")
    print("=" * 108)
    items = bundle["items"]
    closed = [it for it in items if it["kind"] == "closed"]
    items_cov = [it for it in items if it["has_1m_bars"]]
    closed_cov = [it for it in closed if it["has_1m_bars"]]

    print("-- Table 4A: Continuous Score ROC-AUC & PR-AUC (1m-Bar Coverage vs Full Sample) --")
    print(
        f"{'Subset':17s} {'Score':22s} | "
        f"{'T300_ROC':>8s} {'T300_PR':>8s} | "
        f"{'T500_ROC':>8s} {'T500_PR':>8s} | "
        f"{'CAT_ROC':>8s} {'CAT_PR':>8s}"
    )
    score_defs = [
        ("P_liq(d, k=0.30)", lambda it: it["p_liq"][0.30]),
        ("P_liq(d, k=0.50)", lambda it: it["p_liq"][0.50]),
        ("P_0(mu=0, sig_eff)", lambda it: it["p_zero"]),
        ("sigma_60s_bps", lambda it: it["sig60"]),
        ("-Z_liq_rv1s", lambda it: -it["z_rv1s"]),
    ]
    for sub_lbl, s_all, s_cl in [
        ("(a) 1m_bar_cov", items_cov, closed_cov),
        ("(b) Full_sample", items, closed),
    ]:
        y300 = [1 if it["is_t300"] else 0 for it in s_all]
        y500 = [1 if it["is_t500"] else 0 for it in s_cl]
        ycat = [1 if it["is_cat"] else 0 for it in s_cl]
        print(
            f"  Prevalence {sub_lbl}: T300={sum(y300)}/{len(y300)} ({100*sum(y300)/len(y300):.2f}%), "
            f"T500={sum(y500)}/{len(y500)} ({100*sum(y500)/len(y500):.2f}%), "
            f"CAT={sum(ycat)}/{len(ycat)} ({100*sum(ycat)/len(ycat):.2f}%)"
        )
        for sc_name, sc_fn in score_defs:
            r3, p3 = compute_roc_pr_auc(y300, [sc_fn(it) for it in s_all])
            r5, p5 = compute_roc_pr_auc(y500, [sc_fn(it) for it in s_cl])
            rc, pc = compute_roc_pr_auc(ycat, [sc_fn(it) for it in s_cl])
            print(
                f"{sub_lbl:17s} {sc_name:22s} | "
                f"{fmt_num(r3,8,3)} {fmt_num(p3,8,3)} | "
                f"{fmt_num(r5,8,3)} {fmt_num(p5,8,3)} | "
                f"{fmt_num(rc,8,3)} {fmt_num(pc,8,3)}"
            )

    print("\n-- Table 4B: Operating-Point Recall / Precision / FPR / F1 --")
    op_rules: list[tuple[str, Any]] = [
        ("M1a: sig60 > 60", lambda it: not catalog["by_id"]["M1a"]["fn"](it)),
        ("M1b: Z_rv1s < 1.00", lambda it: not catalog["by_id"]["M1b"]["fn"](it)),
        ("Inst P_liq(0.30)>=0.25", lambda it: it["p_liq"][0.30] >= 0.25),
        ("Inst P_liq(0.30)>=0.35", lambda it: it["p_liq"][0.30] >= 0.35),
        ("Inst P_liq(0.30)>=0.50", lambda it: it["p_liq"][0.30] >= 0.50),
        ("Inst P_liq(0.50)>=0.35", lambda it: it["p_liq"][0.50] >= 0.35),
        (
            f"FSM {best_rules['best_m2']['label']}",
            lambda it: not best_rules["best_m2"]["fn"](it),
        ),
        (
            f"FSM {best_rules['best_m2_0m']['label']}",
            lambda it: not best_rules["best_m2_0m"]["fn"](it),
        ),
        (
            f"M3 {best_rules['best_m3']['label']}",
            lambda it: not best_rules["best_m3"]["fn"](it),
        ),
    ]
    print(
        f"{'Subset':15s} {'Detector':33s} | "
        f"{'T300 Rec/Prec/FPR/F1':23s} | "
        f"{'T500 Rec/Prec/FPR/F1':23s} | "
        f"{'CAT Rec/Prec/FPR':19s}"
    )
    for sub_lbl, s_all, s_cl in [
        ("(a) 1m_bar_cov", items_cov, closed_cov),
        ("(b) Full_sample", items, closed),
    ]:
        y300 = [1 if it["is_t300"] else 0 for it in s_all]
        y500 = [1 if it["is_t500"] else 0 for it in s_cl]
        ycat = [1 if it["is_cat"] else 0 for it in s_cl]
        for rname, blk_fn in op_rules:
            m3 = compute_binary_metrics(y300, [1 if blk_fn(it) else 0 for it in s_all])
            m5 = compute_binary_metrics(y500, [1 if blk_fn(it) else 0 for it in s_cl])
            mc = compute_binary_metrics(ycat, [1 if blk_fn(it) else 0 for it in s_cl])
            print(
                f"{sub_lbl:15s} {rname:33s} | "
                f"{m3['recall']:.2f}/{m3['precision']:.2f}/{m3['fpr']:.2f}/{m3['f1']:.2f}   | "
                f"{m5['recall']:.2f}/{m5['precision']:.2f}/{m5['fpr']:.2f}/{m5['f1']:.2f}   | "
                f"{mc['recall']:.2f}/{mc['precision']:.2f}/{mc['fpr']:.2f}"
            )

    print("\n-- Table 4C: Lead-Time (Minutes of Anticipation Before Catastrophic Entries & Closes) --")
    cats = [it for it in closed if it["is_cat"]]
    fsm_best = catalog["fsm_30"][
        (
            best_rules["best_m2"]["cfg"]["kappa"],
            best_rules["best_m2"]["cfg"]["p_enter"],
            best_rules["best_m2"]["cfg"]["p_sym"],
        )
    ]
    fsm_pe35 = catalog["fsm_30"][(0.30, 0.35, 0.40)]
    sensors_lt: list[tuple[str, Any]] = [
        ("M1a: sig60 > 60", lambda sym, d, idx: bundle["series"][sym][idx]["sig60"] > 60.0),
        ("M1b: Z_rv1s < 1.00", lambda sym, d, idx: bundle["series"][sym][idx]["z_liq_rv1s"] < 1.00),
        (
            "Inst P_liq(k=0.30)>=0.25",
            lambda sym, d, idx: p_liq_bachelier_levy(
                adverse_drift_bps_h(
                    d,
                    bundle["series"][sym][idx]["ser_30m"],
                    bundle["series"][sym][idx]["ret_60m_bps"],
                    0.30,
                ),
                bundle["series"][sym][idx]["sigma_eff"],
                HORIZON_H,
                BARRIER_B_BPS,
            )
            >= 0.25,
        ),
        (
            "Inst P_liq(k=0.30)>=0.35",
            lambda sym, d, idx: p_liq_bachelier_levy(
                adverse_drift_bps_h(
                    d,
                    bundle["series"][sym][idx]["ser_30m"],
                    bundle["series"][sym][idx]["ret_60m_bps"],
                    0.30,
                ),
                bundle["series"][sym][idx]["sigma_eff"],
                HORIZON_H,
                BARRIER_B_BPS,
            )
            >= 0.35,
        ),
        (
            "Inst P_liq(k=0.30)>=0.50",
            lambda sym, d, idx: p_liq_bachelier_levy(
                adverse_drift_bps_h(
                    d,
                    bundle["series"][sym][idx]["ser_30m"],
                    bundle["series"][sym][idx]["ret_60m_bps"],
                    0.30,
                ),
                bundle["series"][sym][idx]["sigma_eff"],
                HORIZON_H,
                BARRIER_B_BPS,
            )
            >= 0.50,
        ),
        (
            "M2(k=0.30,Pe=0.35,Ps=0.40)",
            lambda sym, d, idx: not (
                fsm_pe35[sym][idx]["allow_long"]
                if d > 0
                else fsm_pe35[sym][idx]["allow_short"]
            ),
        ),
        (
            best_rules["best_m2"]["label"],
            lambda sym, d, idx: not (
                fsm_best[sym][idx]["allow_long"]
                if d > 0
                else fsm_best[sym][idx]["allow_short"]
            ),
        ),
    ]

    print(
        f"{'Sensor':27s} | {'Caught':>7s} | {'EntryLead(med/mean/max)':24s} | "
        f"{'CloseLead(med/mean)':19s}"
    )
    for s_lbl, active_fn in sensors_lt:
        entry_leads: list[float] = []
        close_leads: list[float] = []
        caught = 0
        for it in cats:
            idx = it["pulse_idx"]
            sym = it["symbol"]
            d = it["side_dir"]
            if idx < 0:
                if s_lbl.startswith("M1a") and it["sig60"] > 60.0:
                    caught += 1
                    entry_leads.append(0.0)
                    close_leads.append((it["close_ts_ns"] - it["ts_ns"]) / 60e9)
                continue
            if active_fn(sym, d, idx):
                caught += 1
                k = idx
                while k > 0 and active_fn(sym, d, k - 1):
                    k -= 1
                start_ts = int(bundle["series"][sym][k]["ts_ns"])
                entry_leads.append(max(0.0, (it["ts_ns"] - start_ts) / 60e9))
                close_leads.append(max(0.0, (it["close_ts_ns"] - start_ts) / 60e9))
        se = stat_vec(entry_leads)
        sc = stat_vec(close_leads)
        print(
            f"{s_lbl:27s} | {caught:2d}/{len(cats):2d}   | "
            f"{se['med']:6.1f} / {se['mean']:6.1f} / {se['max']:6.1f}  | "
            f"{sc['med']:7.1f} / {sc['mean']:7.1f}"
        )

    # Canonical 2 liquidations exact lead-time milestones
    print("  Canonical Liquidations (Single-Event Trace):")
    for arm_t, sym_t in [("M1_CycleV1", "RIVERUSDT"), ("M4_CycleV1", "EDENUSDT")]:
        c_ev = [
            it
            for it in cats
            if it["arm"] == arm_t
            and it["symbol"] == sym_t
            and it["is_liq"]
            and it["tier"] == "Control2000"
        ]
        if not c_ev:
            continue
        it = c_ev[0]
        idx = it["pulse_idx"]
        d = it["side_dir"]
        parts = []
        for s_lbl, active_fn in sensors_lt:
            if idx >= 0 and active_fn(sym_t, d, idx):
                k = idx
                while k > 0 and active_fn(sym_t, d, k - 1):
                    k -= 1
                st_ts = int(bundle["series"][sym_t][k]["ts_ns"])
                e_m = (it["ts_ns"] - st_ts) / 60e9
                c_m = (it["close_ts_ns"] - st_ts) / 60e9
                parts.append(f"{s_lbl}:+{e_m:.1f}m(liq:+{c_m:.1f}m)")
            else:
                parts.append(f"{s_lbl}:MISS")
        print(
            f"    {arm_t} {sym_t} {it['side']} entry={ts_hms(it['ts_ns'])} "
            f"close={ts_hms(it['close_ts_ns'])}: " + " | ".join(parts)
        )


def print_section_5_loso(bundle: dict[str, Any], catalog: dict[str, Any]) -> dict[str, Any]:
    print("\n" + "=" * 108)
    print("[SECTION 5] LEAVE-ONE-SYMBOL-OUT (LOSO) VALIDATION (Ex-EDEN->EDEN & Ex-RIVER->RIVER)")
    print("=" * 108)
    items = bundle["items"]
    m2_specs = [s for s in catalog["specs"] if s["group"] == "M2"]
    m2_0m_specs = [s for s in catalog["specs"] if s["group"] == "M2_0m"]

    def select_f1_t500(specs_list: list[dict[str, Any]], train_closed: list[dict[str, Any]]) -> dict[str, Any]:
        y = [1 if it["is_t500"] else 0 for it in train_closed]
        best_s = specs_list[0]
        best_f1 = -1.0
        for sp in specs_list:
            pred = [0 if sp["fn"](it) else 1 for it in train_closed]
            f1 = compute_binary_metrics(y, pred)["f1"]
            if f1 > best_f1:
                best_f1 = f1
                best_s = sp
        return best_s

    loso_summary: dict[str, Any] = {}
    for hold_sym in ["EDENUSDT", "RIVERUSDT"]:
        train_all = [it for it in items if it["symbol"] != hold_sym]
        test_all = [it for it in items if it["symbol"] == hold_sym]
        train_cl = [it for it in train_all if it["kind"] == "closed"]
        test_cl = [it for it in test_all if it["kind"] == "closed"]
        test_cov_all = [it for it in test_all if it["has_1m_bars"]]
        test_cov_cl = [it for it in test_cl if it["has_1m_bars"]]

        sel_m2_par = select_best_by_pareto(m2_specs, train_all)
        sel_m2_f1 = select_f1_t500(m2_specs, train_cl)
        sel_0m_par = select_best_by_pareto(m2_0m_specs, train_all)
        sel_0m_f1 = select_f1_t500(m2_0m_specs, train_cl)

        print(f"\n-- LOSO Fold: Train=Ex-{hold_sym} -> Frozen Eval={hold_sym} --")
        print(
            f"  Frozen picks: M2_Pareto={sel_m2_par['label']} | M2_F1={sel_m2_f1['label']} | "
            f"M2_0m_Pareto={sel_0m_par['label']} | M2_0m_F1={sel_0m_f1['label']}"
        )
        print(
            f"  {'Model':42s} | {'CatAv':>6s} {'TP_Sac%':>7s} {'Real_d$':>8s} {'MTM_d$':>8s} | "
            f"{'T300(All) Rec/Pr/FPR/F1':23s} | {'T500(All) Rec/Pr/FPR/F1':23s} | "
            f"{'T300_F1(cov)/T500_F1(cov)':25s}"
        )

        fold_rows: dict[str, dict[str, float]] = {}
        y300_all = [1 if it["is_t300"] else 0 for it in test_all]
        y500_all = [1 if it["is_t500"] else 0 for it in test_cl]
        y300_cov = [1 if it["is_t300"] else 0 for it in test_cov_all]
        y500_cov = [1 if it["is_t500"] else 0 for it in test_cov_cl]

        candidates = [
            ("M1a: sig60 <= 60", catalog["by_id"]["M1a"]),
            ("M1b: Z_rv1s >= 1.00", catalog["by_id"]["M1b"]),
            (f"M2[Pareto]: {sel_m2_par['label']}", sel_m2_par),
            (f"M2[F1_T500]: {sel_m2_f1['label']}", sel_m2_f1),
            (f"M2_0m[Pareto]: {sel_0m_par['label']}", sel_0m_par),
            (f"M2_0m[F1_T500]: {sel_0m_f1['label']}", sel_0m_f1),
        ]
        for lbl, sp in candidates:
            pr = eval_arm_subset(test_all, sp["fn"])
            m3_a = compute_binary_metrics(
                y300_all, [0 if sp["fn"](it) else 1 for it in test_all]
            )
            m5_a = compute_binary_metrics(
                y500_all, [0 if sp["fn"](it) else 1 for it in test_cl]
            )
            m3_c = compute_binary_metrics(
                y300_cov, [0 if sp["fn"](it) else 1 for it in test_cov_all]
            )
            m5_c = compute_binary_metrics(
                y500_cov, [0 if sp["fn"](it) else 1 for it in test_cov_cl]
            )
            fold_rows[lbl] = {
                "cat_av": pr["cat_av"],
                "mtm_d": pr["mtm_d"],
                "tp_sac_pct": pr["tp_sac_pct"],
                "f1_300": m3_a["f1"],
                "f1_500": m5_a["f1"],
            }
            print(
                f"  {lbl:42s} | {int(pr['cat_av']):2d}/{int(pr['base_cat']):2d} "
                f"{pr['tp_sac_pct']:6.1f}% {pr['real_d']:+8.2f} {pr['mtm_d']:+8.2f} | "
                f"{m3_a['recall']:.2f}/{m3_a['precision']:.2f}/{m3_a['fpr']:.2f}/{m3_a['f1']:.2f}   | "
                f"{m5_a['recall']:.2f}/{m5_a['precision']:.2f}/{m5_a['fpr']:.2f}/{m5_a['f1']:.2f}   | "
                f"{m3_c['f1']:6.3f} / {m5_c['f1']:6.3f}"
            )
        m1a_r = fold_rows["M1a: sig60 <= 60"]
        m2_r = fold_rows[f"M2[Pareto]: {sel_m2_par['label']}"]
        m0_r = fold_rows[f"M2_0m[Pareto]: {sel_0m_par['label']}"]
        m2_pass = (
            m2_r["cat_av"] >= m1a_r["cat_av"]
            and m2_r["mtm_d"] > m1a_r["mtm_d"]
        )
        m0_pass = (
            m0_r["cat_av"] >= m1a_r["cat_av"]
            and m0_r["mtm_d"] > m1a_r["mtm_d"]
        )
        print(
            f"  Fold verdict ({hold_sym}): "
            f"M2_vs_M1a={'PASS' if m2_pass else 'FALSADO'} "
            f"(MTM_d {m2_r['mtm_d']:+.2f} vs {m1a_r['mtm_d']:+.2f}) | "
            f"M2_0m_vs_M1a={'PASS' if m0_pass else 'FALSADO'} "
            f"(MTM_d {m0_r['mtm_d']:+.2f} vs {m1a_r['mtm_d']:+.2f}, CatAv {int(m0_r['cat_av'])}/{int(m1a_r['cat_av'])})"
        )
        loso_summary[hold_sym] = {
            "m2_par": sel_m2_par,
            "m2_f1": sel_m2_f1,
            "m2_0m_par": sel_0m_par,
            "rows": fold_rows,
        }
    return loso_summary


def print_section_6_falsification(
    bundle: dict[str, Any],
    catalog: dict[str, Any],
    best_rules: dict[str, dict[str, Any]],
    loso: dict[str, Any],
) -> None:
    print("\n" + "=" * 108)
    print("[SECTION 6] ACTIVE FALSIFICATION SUMMARY (SCAR-LOCK)")
    print("=" * 108)
    items = bundle["items"]
    closed = [it for it in items if it["kind"] == "closed"]
    m1a = catalog["by_id"]["M1a"]
    m1b = catalog["by_id"]["M1b"]
    m2 = best_rules["best_m2"]
    m2_0m = best_rules["best_m2_0m"]
    m3 = best_rules["best_m3"]

    r_m1a = eval_arm_subset(items, m1a["fn"])
    r_m1b = eval_arm_subset(items, m1b["fn"])
    r_m2 = eval_arm_subset(items, m2["fn"])
    r_0m = eval_arm_subset(items, m2_0m["fn"])
    r_m3 = eval_arm_subset(items, m3["fn"])

    c2 = [it for it in items if it["arm"] == "M1_CycleV1" and it["tier"] == "Control2000"]
    c2_m1a = eval_arm_subset(c2, m1a["fn"])
    c2_m1b = eval_arm_subset(c2, m1b["fn"])
    c2_m2 = eval_arm_subset(c2, m2["fn"])
    c2_0m = eval_arm_subset(c2, m2_0m["fn"])

    y300 = [1 if it["is_t300"] else 0 for it in items]
    y500 = [1 if it["is_t500"] else 0 for it in closed]
    _, pr3_s60 = compute_roc_pr_auc(y300, [it["sig60"] for it in items])
    _, pr5_s60 = compute_roc_pr_auc(y500, [it["sig60"] for it in closed])
    _, pr3_p30 = compute_roc_pr_auc(y300, [it["p_liq"][0.30] for it in items])
    _, pr5_p30 = compute_roc_pr_auc(y500, [it["p_liq"][0.30] for it in closed])
    _, pr3_p50 = compute_roc_pr_auc(y300, [it["p_liq"][0.50] for it in items])
    _, pr5_p50 = compute_roc_pr_auc(y500, [it["p_liq"][0.50] for it in closed])

    pareto_beats = (
        r_m2["cat_av"] >= r_m1a["cat_av"]
        and r_m2["mtm_d"] > max(r_m1a["mtm_d"], r_m1b["mtm_d"])
        and r_m2["tp_sac_pct"] < min(r_m1a["tp_sac_pct"], r_m1b["tp_sac_pct"])
    )
    pr_beats = max(pr3_p30, pr3_p50) > pr3_s60 and max(pr5_p30, pr5_p50) > pr5_s60

    eden_r = loso["EDENUSDT"]["rows"]
    river_r = loso["RIVERUSDT"]["rows"]
    m2_eden_lbl = f"M2[Pareto]: {loso['EDENUSDT']['m2_par']['label']}"
    m2_river_lbl = f"M2[Pareto]: {loso['RIVERUSDT']['m2_par']['label']}"
    loso_beats = (
        eden_r[m2_eden_lbl]["mtm_d"] > eden_r["M1a: sig60 <= 60"]["mtm_d"]
        and river_r[m2_river_lbl]["mtm_d"] > river_r["M1a: sig60 <= 60"]["mtm_d"]
    )

    print(
        f"1. Pooled Pareto (4 arms): M1a MTM={r_m1a['mtm_d']:+.2f} (sac={r_m1a['tp_sac_pct']:.1f}%) "
        f"| M1b MTM={r_m1b['mtm_d']:+.2f} (sac={r_m1b['tp_sac_pct']:.1f}%) "
        f"| M2({m2['label']}) MTM={r_m2['mtm_d']:+.2f} (sac={r_m2['tp_sac_pct']:.1f}%) "
        f"| M3 MTM={r_m3['mtm_d']:+.2f} -> M2_BEATS_M1={pareto_beats}"
    )
    print(
        f"2. M1_CycleV1 Control2000: M1a MTM_d={c2_m1a['mtm_d']:+.2f} | M1b MTM_d={c2_m1b['mtm_d']:+.2f} "
        f"| M2 MTM_d={c2_m2['mtm_d']:+.2f} | Diag M2_0m MTM_d={c2_0m['mtm_d']:+.2f}"
    )
    print(
        f"3. Tail PR-AUC (Full): sig60 T300={pr3_s60:.3f}/T500={pr5_s60:.3f} vs "
        f"P_liq(0.30) {pr3_p30:.3f}/{pr5_p30:.3f}, P_liq(0.50) {pr3_p50:.3f}/{pr5_p50:.3f} "
        f"-> P_LIQ_BEATS_SIG60={pr_beats}"
    )
    print(
        f"4. LOSO MTM_d$: EDEN M1a={eden_r['M1a: sig60 <= 60']['mtm_d']:+.2f} vs "
        f"M2={eden_r[m2_eden_lbl]['mtm_d']:+.2f} | RIVER M1a={river_r['M1a: sig60 <= 60']['mtm_d']:+.2f} "
        f"vs M2={river_r[m2_river_lbl]['mtm_d']:+.2f} -> LOSO_BEATS={loso_beats}"
    )
    print(
        f"5. Diagnostic Hysteresis Ablation (0m vs 30m): M2_0m({m2_0m['label']}) pooled MTM={r_0m['mtm_d']:+.2f} "
        f"(sac={r_0m['tp_sac_pct']:.1f}%) vs M2(30m) MTM={r_m2['mtm_d']:+.2f} (sac={r_m2['tp_sac_pct']:.1f}%)"
    )
    overall_pass = pareto_beats and pr_beats and loso_beats
    verdict = "VALIDATED" if overall_pass else "FALSADO_VS_M1_SYMMETRIC"
    print(f"FINAL_LIQ_HAZARD_DIR_STATUS={verdict}")


# =============================================================================
# Agent 3: Adversarial & Red-Team Unit Tests (--self-test)
# =============================================================================


def test_bachelier_levy_accuracy_and_guards() -> None:
    # 1. erfcx continuity, asymptotic accuracy, and overflow safety
    assert abs(erfcx(0.0) - 1.0) < 1e-15
    left = erfcx(10.0 - 1e-9)
    right = erfcx(10.0 + 1e-9)
    assert abs(left - right) < 1e-8
    # Known asymptotic: erfcx(x) ~ 1 / (sqrt(pi) * x) for large x
    x_big = 1e4
    asym = 1.0 / (math.sqrt(math.pi) * x_big)
    val_big = erfcx(x_big)
    assert abs(val_big - asym) / asym < 1e-7
    val_100 = erfcx(1e100)
    asym_100 = 1.0 / (math.sqrt(math.pi) * 1e100)
    assert math.isfinite(val_100) and abs(val_100 - asym_100) / asym_100 < 1e-12
    assert math.isfinite(erfcx(1e308)) and erfcx(math.inf) == 0.0

    # 2. mu = 0 closed-form reflection identity: 2 * Phi(-B / (sigma * sqrt(H))) = erfc(B / (sigma*sqrt(2*H)))
    for sig in (50.0, 200.0, 400.0, 1000.0):
        p = p_liq_bachelier_levy(0.0, sig, HORIZON_H, BARRIER_B_BPS)
        ref = math.erfc(BARRIER_B_BPS / (sig * math.sqrt(2.0 * HORIZON_H)))
        assert abs(p - ref) < 1e-14

    # 3. Overflow-free extreme positive drift (naive exp(2*mu*B/sigma^2) overflows IEEE-754)
    for sig in (50.0, 200.0, 400.0):
        p = p_liq_bachelier_levy(5000.0, sig, HORIZON_H, BARRIER_B_BPS)
        assert math.isfinite(p) and not math.isnan(p)
        assert 0.999999 <= p <= 1.0

    # 4. Extreme negative drift asymptotic exp(-2|mu|B/sigma^2)
    p_neg = p_liq_bachelier_levy(-5000.0, 400.0, HORIZON_H, BARRIER_B_BPS)
    asym_neg = math.exp(2.0 * (-5000.0) * BARRIER_B_BPS / (400.0 * 400.0))
    assert math.isfinite(p_neg) and p_neg > 0.0
    assert abs(p_neg - asym_neg) / asym_neg < 1e-5
    p_neg_tiny = p_liq_bachelier_levy(-5000.0, 100.0, HORIZON_H, BARRIER_B_BPS)
    assert math.isfinite(p_neg_tiny) and 0.0 <= p_neg_tiny < 1e-30

    # 5. Continuity across z == 0 (mu = -B / H)
    mu_z0 = -BARRIER_B_BPS / HORIZON_H
    p_left = p_liq_bachelier_levy(mu_z0 - 1e-9, 300.0, HORIZON_H, BARRIER_B_BPS)
    p_right = p_liq_bachelier_levy(mu_z0 + 1e-9, 300.0, HORIZON_H, BARRIER_B_BPS)
    assert abs(p_left - p_right) < 1e-11

    # 6. Degenerate & non-finite guards
    assert p_liq_bachelier_levy(100.0, 0.0, 24.0, 1944.5) == 1.0
    assert p_liq_bachelier_levy(50.0, 0.0, 24.0, 1944.5) == 0.0
    assert p_liq_bachelier_levy(-10.0, -5.0, 24.0, 1944.5) == 0.0
    assert p_liq_bachelier_levy(math.nan, 300.0, 24.0, 1944.5) == 1.0
    assert p_liq_bachelier_levy(0.0, math.nan, 24.0, 1944.5) == 1.0
    assert p_liq_bachelier_levy(math.inf, 300.0, 24.0, 1944.5) == 1.0
    assert p_liq_bachelier_levy(-math.inf, 300.0, 24.0, 1944.5) == 0.0
    assert p_liq_bachelier_levy(0.0, 300.0, 0.0, 1944.5) == 0.0
    assert p_liq_bachelier_levy(0.0, 300.0, 24.0, 0.0) == 1.0

    # 7. Brownian-bridge Monte Carlo validation (N = 20,000, dt = 0.25h)
    rng = random.Random(20261211)
    n_paths = 20_000
    steps = 96
    dt = HORIZON_H / steps
    sig_mc = 300.0
    step_sd = sig_mc * math.sqrt(dt)
    var_dt = sig_mc * sig_mc * dt

    for mu_mc in (0.0, 100.0, -100.0):
        hits = 0
        for _ in range(n_paths):
            x = 0.0
            hit = False
            for _ in range(steps):
                x_next = x + mu_mc * dt + rng.gauss(0.0, step_sd)
                if x_next >= BARRIER_B_BPS:
                    hit = True
                    break
                # Exact Brownian-bridge exit probability conditional on x < B and x_next < B
                p_bridge = math.exp(
                    -2.0 * (BARRIER_B_BPS - x) * (BARRIER_B_BPS - x_next) / var_dt
                )
                if rng.random() < p_bridge:
                    hit = True
                    break
                x = x_next
            if hit:
                hits += 1
        p_mc = hits / n_paths
        se_mc = math.sqrt(p_mc * (1.0 - p_mc) / n_paths)
        p_an = p_liq_bachelier_levy(mu_mc, sig_mc, HORIZON_H, BARRIER_B_BPS)
        assert abs(p_an - p_mc) < 3.5 * se_mc + 1e-4, (
            f"MC mismatch mu={mu_mc}: an={p_an:.6f} mc={p_mc:.6f} se={se_mc:.6f}"
        )


def test_strict_causal_invariance() -> None:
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
    base_fsm = run_fsm_for_series(base_ser, 0.30, 0.25, 0.40, 30)
    base_tks = [int(r["ts_ns"]) for r in base_ser]

    for k_cut in (65, 100, 140):
        t_cut = pulses[k_cut][1]
        mut_pulses = [
            (p, ts, 9999.0 if ts > t_cut else s60, 50.0 if ts > t_cut else sp, sb)
            for (p, ts, s60, sp, sb) in pulses
            if ts <= t_cut or (p % 3 != 0)
        ]
        mut_obs = [
            (ots, val * 50.0 if ots > t_cut else val)
            for (ots, val) in obs_sorted
        ]
        mut_obs.append((t_cut + 1, px * 0.05))
        mut_obs = sorted(set(mut_obs))

        mut_ser = build_causal_symbol_series(mut_pulses, mut_obs)
        mut_fsm = run_fsm_for_series(mut_ser, 0.30, 0.25, 0.40, 30)

        for j in range(k_cut + 1):
            a, b = base_ser[j], mut_ser[j]
            for fld in ("sigma_1h_rv1s", "sigma_eff", "ser_30m", "ret_60m_bps"):
                assert a[fld] == b[fld] and abs(a[fld] - b[fld]) < 1e-15
            for opt_fld in ("sigma_1h_bar", "bv_1h_bps", "jump_ratio"):
                if a[opt_fld] is None:
                    assert b[opt_fld] is None
                else:
                    assert b[opt_fld] is not None and abs(a[opt_fld] - b[opt_fld]) < 1e-15
            assert base_fsm[j]["state"] == mut_fsm[j]["state"]
            assert abs(base_fsm[j]["p_long"] - mut_fsm[j]["p_long"]) < 1e-15
            assert abs(base_fsm[j]["p_short"] - mut_fsm[j]["p_short"]) < 1e-15

    # Pre-pulse lookup must not depend on future pulse 0
    pre_ts = t0 - 1_000
    pre_a = lookup_causal_record(base_ser, base_tks, pre_ts, 22.0, 1.5)
    mut_pulses_0 = [(1, t0, 5000.0, 99.0, 99.0)] + pulses[1:]
    mut_ser_0 = build_causal_symbol_series(mut_pulses_0, obs_sorted)
    mut_tks_0 = [int(r["ts_ns"]) for r in mut_ser_0]
    pre_b = lookup_causal_record(mut_ser_0, mut_tks_0, pre_ts, 22.0, 1.5)
    assert pre_a["sigma_eff"] == pre_b["sigma_eff"]
    assert pre_a["pre_pulse"] is True and pre_b["pre_pulse"] is True


def test_hysteresis_anti_flicker() -> None:
    fsm = DirectionalQuarantineFSM(p_enter=0.25, p_sym=0.40, hysteresis_mins=30)
    # Spike adverse to Short -> enters BLOCK_SHORT
    st = fsm.update(p_long=0.02, p_short=0.70, p_zero=0.15, ser_30m=0.75, mu_long=-50.0, mu_short=200.0)
    assert st == "BLOCK_SHORT"

    # 10-min dead-cat bounce calm window: must NOT lift quarantine
    for _ in range(10):
        st = fsm.update(p_long=0.05, p_short=0.05, p_zero=0.05, ser_30m=0.10, mu_long=-5.0, mu_short=5.0)
        assert st == "BLOCK_SHORT"
    assert fsm.calm_short_mins == 10

    # Brief flicker (|SER| >= 0.35): must reset calm counter
    st = fsm.update(p_long=0.05, p_short=0.05, p_zero=0.05, ser_30m=0.45, mu_long=-5.0, mu_short=5.0)
    assert st == "BLOCK_SHORT" and fsm.calm_short_mins == 0

    # 35 mins with P_short <= 0.5*P_enter BUT |SER|=0.40 >= 0.35: must stay blocked
    for _ in range(35):
        st = fsm.update(p_long=0.05, p_short=0.10, p_zero=0.10, ser_30m=0.40, mu_long=-5.0, mu_short=5.0)
        assert st == "BLOCK_SHORT" and fsm.calm_short_mins == 0

    # 29 consecutive calm minutes -> STILL blocked; 30th -> OPEN
    for _ in range(29):
        st = fsm.update(p_long=0.05, p_short=0.10, p_zero=0.10, ser_30m=0.20, mu_long=-5.0, mu_short=5.0)
        assert st == "BLOCK_SHORT"
    assert fsm.calm_short_mins == 29
    st = fsm.update(p_long=0.05, p_short=0.10, p_zero=0.10, ser_30m=0.20, mu_long=-5.0, mu_short=5.0)
    assert st == "OPEN" and fsm.calm_short_mins == 0


def test_drain_only_asymmetry_and_no_symbol_blacklist() -> None:
    fsm = DirectionalQuarantineFSM(p_enter=0.25, p_sym=0.40, hysteresis_mins=30)
    dummy_pos = {"side": "Short", "upnl_e8": -999_000_000_000}

    assert fsm.state == "OPEN"
    assert fsm.allow_entry("Long") and fsm.allow_entry("Short")
    assert fsm.should_force_close(dummy_pos) is False

    fsm.update(p_long=0.01, p_short=0.60, p_zero=0.15, ser_30m=0.70, mu_long=-100.0, mu_short=150.0)
    assert fsm.state == "BLOCK_SHORT"
    assert fsm.allow_entry("Long") is True
    assert fsm.allow_entry("Short") is False
    assert fsm.should_force_close(dummy_pos) is False

    fsm.update(p_long=0.60, p_short=0.01, p_zero=0.15, ser_30m=-0.70, mu_long=150.0, mu_short=-100.0)
    assert fsm.state == "BLOCK_BOTH"
    assert fsm.allow_entry("Long") is False and fsm.allow_entry("Short") is False
    assert fsm.should_force_close(dummy_pos) is False

    fsm2 = DirectionalQuarantineFSM(p_enter=0.25, p_sym=0.40, hysteresis_mins=30)
    fsm2.update(p_long=0.60, p_short=0.01, p_zero=0.15, ser_30m=-0.70, mu_long=150.0, mu_short=-100.0)
    assert fsm2.state == "BLOCK_LONG"
    assert fsm2.allow_entry("Long") is False and fsm2.allow_entry("Short") is True
    assert fsm2.should_force_close(dummy_pos) is False

    # Structural anti-blacklist verification: predictor functions accept zero symbol args
    sig_series = inspect.signature(build_causal_symbol_series)
    sig_fsm = inspect.signature(DirectionalQuarantineFSM.update)
    assert "symbol" not in sig_series.parameters
    assert "symbol" not in sig_fsm.parameters
    src_core = "\n".join(
        [
            inspect.getsource(erfcx),
            inspect.getsource(p_liq_bachelier_levy),
            inspect.getsource(build_causal_symbol_series),
            inspect.getsource(DirectionalQuarantineFSM),
        ]
    )
    for forbidden in ("EDENUSDT", "RIVERUSDT", "STRKUSDT", "ADAUSDT"):
        assert forbidden not in src_core


def run_self_tests() -> int:
    tests = [
        ("1. Bachelier-Levy Accuracy, Erfcx & Edge Guards", test_bachelier_levy_accuracy_and_guards),
        ("2. Strict Causal Invariance (Zero Look-Ahead)", test_strict_causal_invariance),
        ("3. Hysteresis Anti-Flicker (Dead-Cat Bounce)", test_hysteresis_anti_flicker),
        ("4. Drain-Only Asymmetry & No Symbol Blacklist", test_drain_only_asymmetry_and_no_symbol_blacklist),
    ]
    for name, fn in tests:
        fn()
        print(f"[PASS] {name}")
    print("ALL 4 SELF-TEST SUITES PASSED")
    return 0


def run_benchmark(snap_dir: pathlib.Path) -> int:
    bundle = load_snapshot_bundle(snap_dir)
    catalog = build_rule_catalog(bundle["series"])
    print_section_1_integrity(bundle)
    best_rules = print_section_2_benchmarks(bundle, catalog)
    print_section_3_asymmetry(bundle, catalog, best_rules)
    print_section_4_tails_and_leadtime(bundle, catalog, best_rules)
    loso = print_section_5_loso(bundle, catalog)
    print_section_6_falsification(bundle, catalog, best_rules, loso)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Offline deterministic benchmark and mathematical audit for LIQ_HAZARD_DIR."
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
        help="Run deterministic adversarial unit tests and exit",
    )
    args = parser.parse_args()
    if args.self_test:
        return run_self_tests()
    return run_benchmark(args.snapshot_dir)


if __name__ == "__main__":
    raise SystemExit(main())
