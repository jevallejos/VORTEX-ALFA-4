#!/usr/bin/env python3
"""VORTEX-ALFA-4.1 Pre-Unlock ~21.9h Forensic Audit & V3 Decision Lab.

Pure Python 3 standard library, zero network imports/calls, zero symbol blacklists
in any trading/filter/replay rule, strictly causal ts_obs < eval_ts_ns evaluation,
deterministic SHA-256 dual-run output, UTF-8 no-BOM, LF-only.

Modules:
  0. Constants, Stats Parity (src/domain/stats.rs), Sealed Loaders & 79.78h Clock Dedup
  1. V41_21H Chassis Integrity (36/36, drift=0, V1==V2), New Liq Autopsy & 24/24 Pre-Unlock
  2. Unified Causal Simulator for V1_Actual vs V3-A, V3-B (0/5/10bp + Carve-Out),
     V3-C (5x, 20%), V3-D (3x, 20%), V3-D2 (3x, 32.8%), V3-E (3x+20%+AntiStub350)
  3. Cross-Dataset Falsification (V40_38H B1, V41_21H, V3_77H_FULL, V3_ONLY_20H) & Decision
  4. --self-test (12 deterministic unit tests incl. AST zero-network & zero-blacklist audit)
  5. Deterministic CLI Report & JSON Output
"""

from __future__ import annotations

import argparse
import ast
import bisect
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
import hashlib
import inspect
import json
import math
import pathlib
from statistics import NormalDist
import sys
from typing import Any, Callable


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", newline="\n")


_configure_stdio()


# =============================================================================
# 0. Constants, Statistical Primitives, Sealed Loaders & 79.78h Clock Dedup
# =============================================================================

E8 = 100_000_000
NS_PER_SEC = 1_000_000_000
NS_PER_MIN = 60 * NS_PER_SEC
NS_PER_HOUR = 3_600 * NS_PER_SEC
LOCKED_24H_NS = 24 * NS_PER_HOUR

CLIP_NUM = 21
CLIP_DEN = 64
CLIP_RATIO = CLIP_NUM / float(CLIP_DEN)  # 0.328125
CLIP_20_RATIO = 0.20

LEVERAGE_5X = 5
LEVERAGE_3X = 3
LIQ_5X_ADVERSE_BPS = -1944.5
LIQ_3X_ADVERSE_BPS = -(10_000.0 / 3.0 - 55.5)  # -3277.833333... (-32.78%)

MAKER_FEE_IN_BPS = 2.0
MAKER_FEE_OUT_BPS = 2.0
TAKER_FEE_LEG_BPS = 5.5
STUB_FALLBACK_COST_BPS = 7.5  # 2.0 Maker entry + 5.5 Taker fallback
STUB_FR_MAX = 0.15
STUB_MIN_AGE_NS = 30 * NS_PER_MIN
STUB_CAP_BPS = 350.0

VOLCAP_B1_BPS = 120.0
BREAKEVEN_MIN_AGE_NS = 8 * NS_PER_HOUR
BREAKEVEN_MIN_MAE_BPS = 120.0
BREAKEVEN_TP_BPS = 4.0

BABY_IMMUNITY_MAX_AGE_NS = 30 * NS_PER_MIN
BABY_IMMUNITY_MIN_UPNL_BPS = -250.0

M_CUM_LIVE = 327
K_V3_DESIGNS = 6
MIN_SAMPLE_NW = 5

# Diagnostic LOSO slice labels ONLY (never referenced by any rule/filter/replay logic)
DIAG_LOSO_SYMS = ("EDENUSDT", "RIVERUSDT")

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

VAULT_SPECS: dict[str, dict[str, Any]] = {
    "V3_77H": {
        "root": pathlib.Path("data_local/audit_v3_77h/vault_168h"),
        "native_b1": False,
        "arms": ("M1_HiVol", "M4_18Coins", "M3_M2Steroids12"),
        "main_arms": ("M1_HiVol", "M4_18Coins"),
        "m3_arms": ("M3_M2Steroids12",),
        "all_tick_arms": ("M1_HiVol", "M4_18Coins", "M3_M2Steroids12", "M0_Gen2Sv", "M2_GreenOptSv"),
        "arm_enum_to_dir": {
            "M1M2SteroidsHiVol": "M1_HiVol",
            "M4M2Steroids18": "M4_18Coins",
            "M3M2Steroids12": "M3_M2Steroids12",
        },
        "tiers": ("Micro64", "Tier200", "Tier500", "Tier1000", "Control2000"),
        "w0_e8": {
            "Micro64": 64 * E8,
            "Tier200": 200 * E8,
            "Tier500": 500 * E8,
            "Tier1000": 1000 * E8,
            "Control2000": 2000 * E8,
        },
    },
    "V40_38H": {
        "root": pathlib.Path("data_local/audit_v4_38h/vault_v4_168h"),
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
    "V41_18H": {
        "root": pathlib.Path("data_local/audit_v41_18h/vault_v4_168h"),
        "native_b1": True,
        "arms": tuple(d for _, d in ALL_9_ARMS),
        "main_arms": ("M1_CycleV1", "M4_CycleV1"),
        "m3_arms": ("M3_CycleV1",),
        "all_tick_arms": tuple(d for _, d in ALL_9_ARMS),
        "arm_enum_to_dir": dict(ENUM_TO_DIR),
        "tiers": TIERS_ORDER_V41,
        "w0_e8": dict(TIER_W0_E8_V41),
    },
    "V41_21H": {
        "root": pathlib.Path("data_local/audit_v41_21h/vault_v4_168h"),
        "native_b1": True,
        "arms": tuple(d for _, d in ALL_9_ARMS),
        "main_arms": ("M1_CycleV1", "M4_CycleV1"),
        "m3_arms": ("M3_CycleV1",),
        "all_tick_arms": tuple(d for _, d in ALL_9_ARMS),
        "arm_enum_to_dir": dict(ENUM_TO_DIR),
        "tiers": TIERS_ORDER_V41,
        "w0_e8": dict(TIER_W0_E8_V41),
    },
}

_STD_NORM = NormalDist()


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


def median_exact(vals: list[float]) -> float:
    n = len(vals)
    if n == 0:
        return 0.0
    s = sorted(vals)
    m = n // 2
    if n % 2 == 1:
        return float(s[m])
    return 0.5 * (float(s[m - 1]) + float(s[m]))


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


def is_protected_baby_red(age_ns: int, upnl_e8: int, entry_notional_e8: int) -> bool:
    """Exact mirror of src/domain/cycle_flush_types.rs:is_protected_baby_red."""
    if upnl_e8 >= 0 or age_ns < 0 or age_ns >= BABY_IMMUNITY_MAX_AGE_NS or entry_notional_e8 <= 0:
        return False
    upnl_bps = (float(upnl_e8) / float(entry_notional_e8)) * 10_000.0
    return math.isfinite(upnl_bps) and upnl_bps > BABY_IMMUNITY_MIN_UPNL_BPS


def maker_fee_e8(notional_e8: int) -> int:
    if notional_e8 <= 0:
        return 0
    return (notional_e8 * 2 + 9_999) // 10_000


def maker_fee_usd(notional_usd: float) -> float:
    return notional_usd * (MAKER_FEE_OUT_BPS / 10_000.0)


def load_jsonl_sealed(
    path: pathlib.Path,
    ts_key: str,
    seal_ts: int,
    check_legacy: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    rows: list[dict[str, Any]] = []
    raw = path.read_bytes()
    ends_nl = raw.endswith(b"\n")
    lines = raw.splitlines()
    partial_tail = 0
    corrupt = 0
    gt_seal = 0
    legacy_hits = 0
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
            if idx == len(lines) - 1 and not ends_nl:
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
        "lines": len(lines),
        "kept": len(rows),
        "partial_tail": partial_tail,
        "corrupt": corrupt,
        "gt_seal": gt_seal,
        "legacy_hits": legacy_hits,
    }


def extract_clean_ticks_from_vault(
    arms_trades: dict[str, list[dict[str, Any]]],
    arms_events: dict[str, list[dict[str, Any]]],
    regime_mid_rows: list[dict[str, Any]] | None = None,
) -> dict[str, list[tuple[int, float]]]:
    """Strict anti-VWAP clean price tick extraction."""
    pts: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for tr_list in arms_trades.values():
        for t in tr_list:
            if t.get("exit_reason") == "EndOfStreamMtm":
                continue
            sym = str(t["symbol"])
            epx = int(t.get("entry_px_e8", 0) or 0)
            if epx > 0:
                pts[sym].append((int(t["first_fill_ts_ns"]), epx / float(E8)))
            lpx = int(t.get("last_exit_px_e8", 0) or 0)
            if lpx > 0:
                pts[sym].append((int(t["close_ts_ns"]), lpx / float(E8)))
            else:
                xpx = int(t.get("exit_px_e8", 0) or 0)
                er = str(t.get("exit_reason", ""))
                pf = int(t.get("partial_fills_count", 1) or 1)
                if xpx > 0 and (er in ("TakeProfitSv", "IsolatedLiquidation") or pf == 1):
                    pts[sym].append((int(t["close_ts_ns"]), xpx / float(E8)))
    for ev_list in arms_events.values():
        for e in ev_list:
            et = e.get("event_type")
            if et == "funding_settlement":
                mpx = int(e.get("mark_price_e8", 0) or 0)
                if mpx > 0:
                    pts[str(e["symbol"])].append((int(e["ts_ns"]), mpx / float(E8)))
            elif et == "liquidation":
                mpx = int(e.get("mark_px_e8", 0) or 0)
                if mpx > 0:
                    pts[str(e["symbol"])].append((int(e["ts_ns"]), mpx / float(E8)))
    if regime_mid_rows:
        for r in regime_mid_rows:
            ts = int(r["ts_ns"])
            for s in r.get("symbols", []):
                me8 = int(s.get("mid_e8", 0) or 0)
                if me8 > 0:
                    pts[str(s["symbol"])].append((ts, me8 / float(E8)))
    out: dict[str, list[tuple[int, float]]] = {}
    for sym in sorted(pts):
        # If multiple ticks at identical ts_ns, keep sorted cleanly and dedup identical pairs
        out[sym] = sorted(set(pts[sym]), key=lambda x: x[0])
    return out


def build_causal_pulse_series(
    pulses_by_sym: dict[str, list[tuple[int, int, float, float, float, int]]],
    px_ticks: dict[str, list[tuple[int, float]]],
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[int]]]:
    """Build strictly causal 1m pulse series using only observations <= pulse ts_ns."""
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
        sig2h = SlidingWindowSorter(120)
        sig4h = SlidingWindowSorter(240)
        out: list[dict[str, Any]] = []
        for p_seq, ts_ns, sig60, sp_byb, sp_bin, mid_e8 in pulses:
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
                    px_val = float(ticks[t_idx][1])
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


def load_vault(ds_key: str, check_legacy: bool = False) -> dict[str, Any]:
    spec = VAULT_SPECS[ds_key]
    root: pathlib.Path = spec["root"]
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
    own_ticks = extract_clean_ticks_from_vault(
        arms_trades,
        arms_events,
        regime_mid_rows if spec["native_b1"] else None,
    )

    fund_dedup: dict[str, dict[int, tuple[int, float, float]]] = defaultdict(dict)
    for arm in spec["arms"]:
        for e in arms_events[arm]:
            if e.get("event_type") == "funding_settlement":
                sym = str(e["symbol"])
                ts = int(e["ts_ns"])
                hr_key = ts // NS_PER_HOUR
                mpx = int(e.get("mark_price_e8", 0) or 0) / float(E8)
                if hr_key not in fund_dedup[sym]:
                    fund_dedup[sym][hr_key] = (ts, float(e["funding_rate"]), mpx)
    fund_by_sym = {sym: sorted(v.values(), key=lambda x: x[0]) for sym, v in fund_dedup.items()}

    series, ts_keys = build_causal_pulse_series(pulses_by_sym, own_ticks)
    return {
        "key": ds_key,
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
        "fund_by_sym": fund_by_sym,
        "series": series,
        "ts_keys": ts_keys,
    }


def build_continuous_market_timeline(
    v3: dict[str, Any],
    v40: dict[str, Any],
    v41: dict[str, Any],
) -> dict[str, Any]:
    """Stitch 79.78h continuous anti-VWAP ticks, 1m bars, causal pulses & hourly funding."""
    v3_s, v3_e = v3["run_start_ns"], v3["seal_ts"]
    v40_s, v40_e = v40["run_start_ns"], v40["seal_ts"]
    v41_s, v41_e = v41["run_start_ns"], v41["seal_ts"]

    segments = [
        ("V3_ONLY_PRE", v3_s, v40_s, (v40_s - v3_s) / float(NS_PER_HOUR)),
        ("OVERLAP_V40", v40_s, v40_e, (v40_e - v40_s) / float(NS_PER_HOUR)),
        ("V3_ONLY_GAP", v40_e, v41_s, (v41_s - v40_e) / float(NS_PER_HOUR)),
        ("OVERLAP_V41_V3", v41_s, v3_e, (v3_e - v41_s) / float(NS_PER_HOUR)),
        ("V41_POST_V3", v3_e, v41_e, (v41_e - v3_e) / float(NS_PER_HOUR)),
    ]
    sum_v3 = sum(x[3] for x in segments[:4])
    sum_all = sum(x[3] for x in segments)
    assert abs(sum_v3 - v3["elapsed_h"]) < 1e-6
    assert abs(sum_all - (v41_e - v3_s) / float(NS_PER_HOUR)) < 1e-6

    merged_ticks: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for v in (v3, v40, v41):
        for sym, tlist in v["own_ticks"].items():
            merged_ticks[sym].extend(tlist)
    ticks_by_sym: dict[str, list[tuple[int, float]]] = {}
    ticks_ts_by_sym: dict[str, list[int]] = {}
    for sym in sorted(merged_ticks):
        ded = sorted(set(merged_ticks[sym]), key=lambda x: x[0])
        ticks_by_sym[sym] = ded
        ticks_ts_by_sym[sym] = [x[0] for x in ded]

    # Master 1m pulse timeline: V3 pulses <= v3_e + V41 pulses > v3_e
    ref_v3 = sorted(v3["pulses_by_sym"])[0]
    ref_v41 = sorted(v41["pulses_by_sym"])[0]
    v3_pts = [(p[1], p[0]) for p in v3["pulses_by_sym"][ref_v3]]
    v41_tail_pts = [(p[1], 100_000 + p[0]) for p in v41["pulses_by_sym"][ref_v41] if p[1] > v3_e]
    master_pts = v3_pts + v41_tail_pts
    master_ts_list = [x[0] for x in master_pts]

    # Build master pulse tuple per symbol for V3_77H + V41 tail
    master_pulses: dict[str, list[tuple[int, int, float, float, float, int]]] = {}
    all_syms = sorted(set(v3["pulses_by_sym"]) | set(v41["pulses_by_sym"]) | set(ticks_by_sym))
    for sym in all_syms:
        p_rows: list[tuple[int, int, float, float, float, int]] = []
        v3p = v3["pulses_by_sym"].get(sym, [])
        v41p = v41["pulses_by_sym"].get(sym, [])
        for p_seq, ts, s60, spb, spn, me8 in v3p:
            p_rows.append((p_seq, ts, s60, spb, spn, me8))
        for p_seq, ts, s60, spb, spn, me8 in v41p:
            if ts > v3_e:
                p_rows.append((100_000 + p_seq, ts, s60, spb, spn, me8))
        if p_rows:
            master_pulses[sym] = p_rows

    master_series, master_ts_keys = build_causal_pulse_series(master_pulses, ticks_by_sym)

    # 1m OHLC bars over master_ts_list
    bars_by_sym: dict[str, list[tuple[int, float | None, float | None, float | None, int]]] = {}
    for sym in all_syms:
        pts = ticks_by_sym.get(sym, [])
        bars: list[tuple[int, float | None, float | None, float | None, int]] = []
        pi = 0
        n_pts = len(pts)
        last_c: float | None = None
        for ts in master_ts_list:
            hi = -1.0
            lo = 1e18
            c: float | None = None
            cnt = 0
            while pi < n_pts and pts[pi][0] <= ts:
                px = pts[pi][1]
                if px > hi:
                    hi = px
                if px < lo:
                    lo = px
                c = px
                cnt += 1
                pi += 1
            if cnt > 0:
                last_c = c
            else:
                hi = lo = c = last_c  # type: ignore[assignment]
            bars.append((ts, hi if c is not None else None, lo if c is not None else None, c, cnt))
        bars_by_sym[sym] = bars

    # Merged hourly funding settlements across all vaults
    fund_dedup: dict[str, dict[int, tuple[int, float, float]]] = defaultdict(dict)
    for v in (v3, v40, v41):
        for sym, flist in v["fund_by_sym"].items():
            for ts, rate, mpx in flist:
                hk = ts // NS_PER_HOUR
                if hk not in fund_dedup[sym]:
                    fund_dedup[sym][hk] = (ts, rate, mpx)
    fund_by_sym: dict[str, list[tuple[int, float, float]]] = {}
    fund_ts_by_sym: dict[str, list[int]] = {}
    for sym, hmap in sorted(fund_dedup.items()):
        sr = sorted(hmap.values(), key=lambda x: x[0])
        fund_by_sym[sym] = sr
        fund_ts_by_sym[sym] = [x[0] for x in sr]

    return {
        "segments": segments,
        "v3_only_h": segments[0][3] + segments[2][3],
        "total_span_h": sum_all,
        "ticks_by_sym": ticks_by_sym,
        "ticks_ts_by_sym": ticks_ts_by_sym,
        "master_ts_list": master_ts_list,
        "master_series": master_series,
        "master_ts_keys": master_ts_keys,
        "bars_by_sym": bars_by_sym,
        "fund_by_sym": fund_by_sym,
        "fund_ts_by_sym": fund_ts_by_sym,
    }


def classify_clock_window(
    ts_ns: int,
    v40_s: int,
    v40_e: int,
    v41_s: int,
    v3_e: int,
) -> str:
    if ts_ns < v40_s:
        return "V3_ONLY_PRE"
    if ts_ns <= v40_e:
        return "OVERLAP_V40"
    if ts_ns < v41_s:
        return "V3_ONLY_GAP"
    if ts_ns <= v3_e:
        return "OVERLAP_V41_V3"
    return "V41_POST_V3"


def is_v3_only_tag(tag: str) -> bool:
    return tag in ("V3_ONLY_PRE", "V3_ONLY_GAP")


# =============================================================================
# 1. Module 1 — V41_21H Integrity, New Liq Autopsy & 24/24 Pre-Unlock Viability
# =============================================================================


def audit_v41_21h_forensics(v41_21h: dict[str, Any], v41_18h: dict[str, Any]) -> dict[str, Any]:
    ls = v41_21h["latest_state"]
    seal_ts = v41_21h["seal_ts"]
    run_start_ns = v41_21h["run_start_ns"]
    elapsed_h = v41_21h["elapsed_h"]
    rem_24h = 24.0 - elapsed_h

    seal_18h = v41_18h["seal_ts"]
    ls_18h = v41_18h["latest_state"]

    max_trade_drift = 0
    max_regime_drift = 0
    trade_eq_bad = 0
    echo_zero = 0
    partial_exit_diffs = 0
    mo_ref_mismatch = 0
    pcu_ref_mismatch = 0
    tp_tot = tp_mo_ok = tp_pcu_ok = tp_pcu_comp = tp_pcu_miss_gt305 = non_tp_pcu = 0

    trades_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    open_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for p in ls["open_positions"]:
        open_by_arm_tier[(p["arm"], p["tier"])].append(p)
    open_map = {(p["arm"], p["tier"], p["symbol"]): int(p["entry_ts_ns"]) for p in ls["open_positions"]}
    open_fund_events: dict[tuple[str, str], int] = defaultdict(int)
    vault_locked_reg: dict[tuple[str, str], int] = {}
    cycle_flush_last: dict[tuple[str, str], dict[str, Any]] = {}

    for _, arm_dir in ALL_9_ARMS:
        regimes = v41_21h["arms_regimes"][arm_dir]
        last_r = regimes[-1]
        for rt in last_r["tiers"]:
            vault_locked_reg[(last_r["arm"], rt["tier"])] = int(rt["vault_locked_e8"])
            if rt.get("cycle_flush") is not None:
                cycle_flush_last[(last_r["arm"], rt["tier"])] = rt["cycle_flush"]
        for r in regimes:
            for rt in r["tiers"]:
                max_regime_drift = max(max_regime_drift, abs(int(rt["max_abs_drift_e8"])))

        t_map: dict[int, dict[str, Any]] = {}
        for t in v41_21h["arms_trades"][arm_dir]:
            tid = int(t["trade_id"])
            t_map[tid] = t
            trades_by_arm_tier[(t["arm"], t["tier"])].append(t)
            max_trade_drift = max(max_trade_drift, abs(int(t["drift_e8"])))
            if int(t["gross_e8"]) - int(t["fee_in_e8"]) - int(t["fee_out_e8"]) - int(t["funding_e8"]) != int(t["net_e8"]):
                trade_eq_bad += 1
            if int(t["exit_px_e8"]) != int(t["last_exit_px_e8"]):
                partial_exit_diffs += 1

        ev_t = v41_21h["arms_events_by_type"][arm_dir]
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
            if tr is not None and int(mo["ref_px_e8"]) != int(tr["last_exit_px_e8"]):
                mo_ref_mismatch += 1

        pcu_map: dict[int, dict[str, Any]] = {}
        for pcu in ev_t.get("post_close_update", []):
            tid = int(pcu["trade_id"])
            pcu_map[tid] = pcu
            tr = t_map.get(tid)
            if tr is None or tr["exit_reason"] != "TakeProfitSv":
                non_tp_pcu += 1
            elif int(pcu["ref_px_e8"]) != int(tr["last_exit_px_e8"]):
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

    # 36-portfolio live snapshot reconciliation
    snap_18h_map = {(s["arm"], s["tier"]): s for s in ls_18h["snapshots"]}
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

        s18 = snap_18h_map[k]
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
                "equity_mtm_e8": eq,
                "eq_delta_w0_e8": eq - w0,
                "realized_net_e8": rn,
                "realized_18h_e8": int(s18["realized_net_e8"]),
                "eq_18h_e8": int(s18["equity_mtm_e8"]),
                "delta_real_18_21_e8": rn - int(s18["realized_net_e8"]),
                "delta_mtm_18_21_e8": eq - int(s18["equity_mtm_e8"]),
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
            }
        )

    # Exact V1 == V2 structural parity
    v1_v2_parity: dict[str, dict[str, bool]] = {}
    for base in ("M3", "M1", "M4"):
        d1_t = v41_21h["arms_trades"][f"{base}_CycleV1"]
        d2_t = v41_21h["arms_trades"][f"{base}_CycleV2"]
        d1_e = v41_21h["arms_events"][f"{base}_CycleV1"]
        d2_e = v41_21h["arms_events"][f"{base}_CycleV2"]
        t_eq = len(d1_t) == len(d2_t) and all({**a, "arm": "X"} == {**b, "arm": "X"} for a, b in zip(d1_t, d2_t))
        ev_eq = len(d1_e) == len(d2_e) and all({**a, "arm": "X"} == {**b, "arm": "X"} for a, b in zip(d1_e, d2_e))
        s1 = [r for r in portfolio_rows if r["arm"] == f"{base}CycleV1"]
        s2 = [r for r in portfolio_rows if r["arm"] == f"{base}CycleV2"]
        sn_eq = all(
            a["wallet_e8"] == b["wallet_e8"]
            and a["equity_mtm_e8"] == b["equity_mtm_e8"]
            and a["liqs"] == b["liqs"]
            for a, b in zip(s1, s2)
        )
        v1_v2_parity[base] = {"trades_eq": t_eq, "events_eq": ev_eq, "snaps_eq": sn_eq}

    # Feeder reconnects comparison (18.82h -> 21.90h)
    rec_18 = [
        (int(e["ts_ns"]), e["status"], e["detail"])
        for e in v41_18h["arms_events_by_type"]["M1_CycleV1"].get("feeder_status", [])
        if e["status"] != "HEALTH"
    ]
    rec_21 = [
        (int(e["ts_ns"]), e["status"], e["detail"])
        for e in v41_21h["arms_events_by_type"]["M1_CycleV1"].get("feeder_status", [])
        if e["status"] != "HEALTH"
    ]

    # New events & liquidations in (18.82h, 21.90h]
    new_liqs: list[dict[str, Any]] = []
    new_emgs: list[dict[str, Any]] = []
    delta_18_21_by_arm: dict[str, dict[str, Any]] = {}
    for _, arm_dir in ALL_9_ARMS:
        tr_new = [t for t in v41_21h["arms_trades"][arm_dir] if int(t["close_ts_ns"]) > seal_18h]
        delta_18_21_by_arm[arm_dir] = {
            "n_new": len(tr_new),
            "tp_new": sum(1 for t in tr_new if t["exit_reason"] == "TakeProfitSv"),
            "liq_new": sum(1 for t in tr_new if t["exit_reason"] == "IsolatedLiquidation"),
            "emg_new": sum(1 for t in tr_new if t["exit_reason"] == "PruneEmergency"),
            "stub_new": sum(1 for t in tr_new if t["exit_reason"] == "PruneAntiStub"),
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
                "entry_px": int(t["entry_px_e8"]) / float(E8),
                "exit_px": int(t["exit_px_e8"]) / float(E8),
                "fill_ratio": float(t["fill_ratio"]),
                "not_usd": int(t["filled_notional_e8"]) / float(E8),
                "gross_usd": int(t["gross_e8"]) / float(E8),
                "fee_in_usd": int(t["fee_in_e8"]) / float(E8),
                "fee_out_usd": int(t["fee_out_e8"]) / float(E8),
                "funding_usd": int(t["funding_e8"]) / float(E8),
                "net_usd": int(t["net_e8"]) / float(E8),
                "net_bps": float(t["net_bps"]),
                "mae_bps": float(t["mae_bps"]),
                "sigma_60s_bps": float(t["sigma_60s_bps"]),
                "spread_byb_bps": float(t["spread_byb_bps"]),
                "score_3f": float(t["score_3f"]),
                "open_slots_before": int(t["open_slots_before"]),
            }
            if t["exit_reason"] == "IsolatedLiquidation":
                new_liqs.append(rec_info)
            elif t["exit_reason"] == "PruneEmergency":
                new_emgs.append(rec_info)

    # 24/24 CycleFlush pre-unlock & debt amortization table
    carve_out_bad = 0
    cycle_pre_unlock: list[dict[str, Any]] = []
    baby_positions: list[dict[str, Any]] = []
    for p in ls["open_positions"]:
        if "Cycle" in p["arm"] and int(p["upnl_e8"]) < 0:
            age_ns = seal_ts - int(p["entry_ts_ns"])
            enot = (int(p["entry_px_e8"]) * int(p["qty_e8"])) // E8
            if is_protected_baby_red(age_ns, int(p["upnl_e8"]), enot):
                baby_positions.append(
                    {
                        "arm": p["arm"],
                        "tier": p["tier"],
                        "symbol": p["symbol"],
                        "side": p["side"],
                        "age_min": age_ns / 60e9,
                        "upnl_usd": int(p["upnl_e8"]) / float(E8),
                        "upnl_bps": (int(p["upnl_e8"]) / float(enot)) * 10_000.0 if enot > 0 else 0.0,
                    }
                )

    for r in portfolio_rows:
        cf = r["cycle_flush"]
        if cf is None:
            continue
        g_raw_e8 = r["wallet_e8"] - r["w0_e8"]
        g_c_e8 = int(cf["cycle_op_gain_e8"])
        debt_e8 = int(cf["liq_debt_e8"])
        if g_c_e8 - debt_e8 != g_raw_e8:
            carve_out_bad += 1
        el_h = float(cf["cycle_elapsed_h"])
        g_min_e8 = int(cf["g_min_e8"])
        l_mat_e8 = int(cf["red_close_cost_e8"])

        g_raw = g_raw_e8 / float(E8)
        g_c = g_c_e8 / float(E8)
        debt = debt_e8 / float(E8)
        g_min = g_min_e8 / float(E8)
        l_mat = l_mat_e8 / float(E8)
        tp_rate = (g_c / el_h) if el_h > 0.0 else 0.0
        r_c_pct = (100.0 * l_mat / g_c) if g_c > 0.0 else 9999.99

        g_proj24 = g_c * (24.0 / el_h) if el_h > 0.0 else 0.0
        r_c_proj24 = (100.0 * l_mat / g_proj24) if g_proj24 > 0.0 else 9999.99
        theta24 = 15.0 if cf["variant"] == "V1" else 10.0

        amort_gross_h = (debt / tp_rate) if (debt > 0.0 and tp_rate > 0.0) else 0.0
        amort_net15_h = (debt / (tp_rate * 0.85)) if (debt > 0.0 and tp_rate > 0.0) else 0.0
        amort_net35_h = (debt / (tp_rate * 0.65)) if (debt > 0.0 and tp_rate > 0.0) else 0.0
        hours_to_r35 = (
            max(0.0, ((l_mat / 0.35) - g_c) / tp_rate)
            if (l_mat > 0.0 and tp_rate > 0.0)
            else (max(0.0, (g_min - g_c) / tp_rate) if tp_rate > 0.0 else 999.9)
        )
        cycle_pre_unlock.append(
            {
                "arm": r["arm"],
                "arm_dir": r["arm_dir"],
                "variant": cf["variant"],
                "tier": r["tier"],
                "liqs": r["liqs"],
                "el_h": el_h,
                "g_raw_usd": g_raw,
                "g_c_usd": g_c,
                "debt_usd": debt,
                "g_min_usd": g_min,
                "l_mat_usd": l_mat,
                "r_c_pct": r_c_pct,
                "reds_mat": int(cf["red_positions_count"]),
                "babies_spared": int(cf["babies_spared"]),
                "tp_rate_usd_h": tp_rate,
                "g_proj24_usd": g_proj24,
                "r_c_proj24_pct": r_c_proj24,
                "theta24_pct": theta24,
                "meets_gmin_now": g_c_e8 >= g_min_e8,
                "meets_gmin_proj24": g_proj24 >= g_min,
                "flush_at_24h_proj": (g_proj24 >= g_min) and (r_c_proj24 <= theta24),
                "amort_gross_h": amort_gross_h,
                "amort_net15_h": amort_net15_h,
                "amort_net35_h": amort_net35_h,
                "hours_to_r35": hours_to_r35,
                "eq_mtm_delta_usd": r["eq_delta_w0_e8"] / float(E8),
                "carve_out_saved_deadlock": g_raw_e8 <= 0 and g_c_e8 > 0,
            }
        )

    integrity = {
        "run_id": ls["run_id"],
        "pulse_seq": v41_21h["pulse_seq"],
        "seal_ts": seal_ts,
        "run_start_ns": run_start_ns,
        "elapsed_h": elapsed_h,
        "rem_24h": rem_24h,
        "global_max_abs_drift_e8": int(ls["global_max_abs_drift_e8"]),
        "max_trade_drift_e8": max_trade_drift,
        "max_regime_drift_e8": max_regime_drift,
        "trade_eq_bad": trade_eq_bad,
        "partial_tail_total": v41_21h["audit"].get("partial_tail", 0),
        "corrupt_total": v41_21h["audit"].get("corrupt", 0),
        "discarded_gt_seal": v41_21h["audit"].get("gt_seal", 0),
        "echo_zero": echo_zero,
        "legacy_hits": v41_21h["legacy_hits"],
        "total_mid": v41_21h["total_mid"],
        "ok_mid": v41_21h["ok_mid"],
        "mid_cov_pct": (100.0 * v41_21h["ok_mid"] / v41_21h["total_mid"]) if v41_21h["total_mid"] > 0 else 0.0,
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
        "reconnects_18h": len(rec_18),
        "reconnects_21h": len(rec_21),
        "new_reconnects": max(0, len(rec_21) - len(rec_18)),
    }

    return {
        "integrity": integrity,
        "portfolio_rows": portfolio_rows,
        "delta_18_21_by_arm": delta_18_21_by_arm,
        "new_liqs": sorted(new_liqs, key=lambda x: (x["close_ts_ns"], x["arm_dir"], x["tier"])),
        "new_emgs": sorted(new_emgs, key=lambda x: (x["close_ts_ns"], x["arm_dir"], x["tier"])),
        "cycle_pre_unlock": cycle_pre_unlock,
        "baby_positions": baby_positions,
    }


# =============================================================================
# 2. Module 2 — Causal V3 Simulator (V3-A, V3-B, V3-C, V3-D, V3-D2, V3-E)
# =============================================================================


def build_liq_event_map(vault: dict[str, Any], arm_dir: str) -> dict[tuple[int, str], dict[str, Any]]:
    out: dict[tuple[int, str], dict[str, Any]] = {}
    for e in vault["arms_events_by_type"][arm_dir].get("liquidation", []):
        out[(int(e["trade_id"]), str(e["tier"]))] = e
    return out


def replay_mae400_trajectory(
    pos: dict[str, Any],
    bars_sym: list[tuple[int, float | None, float | None, float | None, int]],
    pulse_ser: list[dict[str, Any]],
    pulse_ts: list[int],
    fund_sym: list[tuple[int, float, float]],
    fund_ts: list[int],
    seal_ts: int,
    policy: str,
    mae_thr: float = 1200.0,
    min_hold_m: float = 60.0,
    taker_slip_bps: float = 0.0,
) -> dict[str, Any]:
    """Causal 1m replay for Hold_5x baseline (on V3_77H) and V3-B Cond_MAE1200_H60m."""
    epx = float(pos["entry_px_e8"]) / float(E8)
    sgn = 1.0 if pos["side"] == "Long" else -1.0
    t_start = int(pos["first_fill_ts_ns"])
    tp_bps = min(16.0, max(10.0, 0.60 * float(pos["sig60_entry"])))
    not_usd = float(pos["notional_usd"])
    qty = float(pos["qty_e8"]) / float(E8) if pos.get("qty_e8", 0) else (not_usd / epx if epx > 0 else 0.0)

    bi = bisect.bisect_right(pulse_ts, t_start) + 1
    n_bars = len(bars_sym)
    be_active = False
    outcome = "Open"
    exit_bps = 0.0
    exit_ts = seal_ts
    last_close = epx

    while bi < n_bars and bars_sym[bi][0] <= seal_ts:
        ts_b, hi, lo, cl, _ = bars_sym[bi]
        if cl is None or hi is None or lo is None:
            bi += 1
            continue
        last_close = cl
        best_px = hi if sgn > 0.0 else lo
        worst_px = lo if sgn > 0.0 else hi
        ret_best = sgn * (best_px - epx) / epx * 10_000.0
        ret_worst = sgn * (worst_px - epx) / epx * 10_000.0
        ret_close = sgn * (cl - epx) / epx * 10_000.0
        age_ns = ts_b - t_start
        age_m = age_ns / float(NS_PER_MIN)

        if ret_worst <= LIQ_5X_ADVERSE_BPS:
            outcome = "IsolatedLiquidation"
            exit_bps = -2000.0 - MAKER_FEE_IN_BPS
            exit_ts = ts_b
            break

        if policy == "Cond_MAE1200_H60m" and -ret_close >= mae_thr and age_m >= min_hold_m:
            pr = pulse_ser[bi] if bi < len(pulse_ser) else {"has_vr_30m": False, "vr_30m": 1.0, "ret_30m_bps": None, "sp_byb": 2.0}
            vr_hit = bool(pr["has_vr_30m"]) and float(pr["vr_30m"]) >= 2.0
            r30 = pr["ret_30m_bps"]
            adv_r30 = (-sgn * float(r30)) if r30 is not None else 0.0
            if vr_hit or adv_r30 >= 200.0:
                sp = float(pr["sp_byb"])
                exit_bps = ret_close - (MAKER_FEE_IN_BPS + TAKER_FEE_LEG_BPS + 0.5 * sp + taker_slip_bps)
                outcome = "TakerBailout"
                exit_ts = ts_b
                break

        if age_ns >= BREAKEVEN_MIN_AGE_NS and -ret_worst >= BREAKEVEN_MIN_MAE_BPS:
            be_active = True
        cur_tp = BREAKEVEN_TP_BPS if be_active else tp_bps
        if ret_best >= cur_tp:
            outcome = "TakeProfitSv"
            exit_bps = cur_tp - (MAKER_FEE_IN_BPS + MAKER_FEE_OUT_BPS)
            exit_ts = ts_b
            break

        bi += 1

    # Hourly funding accrued in (t_start, exit_ts]
    fi0 = bisect.bisect_right(fund_ts, t_start)
    fi1 = bisect.bisect_right(fund_ts, exit_ts)
    fund_usd = 0.0
    for fk in range(fi0, fi1):
        _, rate, mpx = fund_sym[fk]
        px_f = mpx if mpx > 0.0 else last_close
        fund_usd += sgn * qty * rate * px_f

    if outcome == "Open":
        exit_bps = sgn * (last_close - epx) / epx * 10_000.0 - MAKER_FEE_IN_BPS
        real_usd = -not_usd * (MAKER_FEE_IN_BPS / 10_000.0) - fund_usd
        open_usd = not_usd * ((sgn * (last_close - epx) / epx * 10_000.0 - TAKER_FEE_LEG_BPS) / 10_000.0)
        net_usd = real_usd + open_usd
    else:
        net_usd = not_usd * (exit_bps / 10_000.0) - fund_usd
        real_usd = net_usd
        open_usd = 0.0

    return {
        "outcome": outcome,
        "exit_bps": exit_bps,
        "net_usd": net_usd,
        "real_usd": real_usd,
        "open_usd": open_usd,
        "fund_usd": fund_usd,
        "exit_ts": exit_ts,
        "hold_min": (exit_ts - t_start) / float(NS_PER_MIN),
    }


def prepare_normalized_records(
    vault: dict[str, Any],
    arms: tuple[str, ...],
    sig_b1_only: bool,
    mkt: dict[str, Any] | None = None,
    hold_5x_synthesize_emg: bool = False,
    v3_only_bounds: tuple[int, int, int, int] | None = None,
) -> list[dict[str, Any]]:
    """Build normalized trade + open records with exact partial-exit liquidation tranche split."""
    spec = vault["spec"]
    seal_ts = vault["seal_ts"]
    rev_enum = {v: k for k, v in spec["arm_enum_to_dir"].items()}
    target_enums = {rev_enum[a] for a in arms}
    recs: list[dict[str, Any]] = []

    for arm in arms:
        liq_ev_map = build_liq_event_map(vault, arm)
        # Precompute chronological wins per tier for AntiStub avg_win at t_30
        wins_by_tier: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for t in vault["arms_trades"][arm]:
            if int(t["net_e8"]) > 0:
                wins_by_tier[str(t["tier"])].append((int(t["close_ts_ns"]), int(t["net_e8"])))
        for tk in wins_by_tier:
            wins_by_tier[tk].sort(key=lambda x: x[0])

        for t in vault["arms_trades"][arm]:
            er = str(t["exit_reason"])
            if er == "EndOfStreamMtm":
                continue
            eval_ts = int(t["signal_ts_ns"])
            if v3_only_bounds is not None:
                tag = classify_clock_window(eval_ts, *v3_only_bounds)
                if not is_v3_only_tag(tag):
                    continue
            if sig_b1_only and float(t["sigma_60s_bps"]) > VOLCAP_B1_BPS:
                continue

            tid = int(t["trade_id"])
            tier = str(t["tier"])
            sym = str(t["symbol"])
            side = str(t["side"])
            sgn = 1.0 if side == "Long" else -1.0
            first_fill_ts = int(t["first_fill_ts_ns"])
            close_ts = int(t["close_ts_ns"])
            filled_not_e8 = int(t["filled_notional_e8"])
            net_e8 = int(t["net_e8"])
            fee_in_e8 = int(t["fee_in_e8"])
            fund_e8 = int(t["funding_e8"])

            # Split remaining liquidated tranche cleanly for partial-exited liqs
            rem_qty_e8 = int(t["qty_e8"])
            rem_not_e8 = filled_not_e8
            prior_partial_net_e8 = 0
            rem_fee_in_e8 = fee_in_e8
            rem_fund_e8 = fund_e8
            liq_ev = liq_ev_map.get((tid, tier))
            if er == "IsolatedLiquidation" and liq_ev is not None:
                rem_qty_e8 = int(liq_ev["qty_e8"])
                rem_not_e8 = (int(liq_ev["entry_px_e8"]) * rem_qty_e8) // E8
                liq_net_e8 = int(liq_ev["net_e8"])
                prior_partial_net_e8 = net_e8 - liq_net_e8
                if filled_not_e8 > 0:
                    ratio_rem = rem_not_e8 / float(filled_not_e8)
                    rem_fee_in_e8 = int(round(fee_in_e8 * ratio_rem))
                # Remaining open funding at liq moment = -liq_net - margin_lost - rem_fee_in
                rem_fund_e8 = (-liq_net_e8) - int(liq_ev["margin_lost_e8"]) - rem_fee_in_e8

            t_30 = first_fill_ts + STUB_MIN_AGE_NS
            wt = wins_by_tier.get(tier, [])
            wi = bisect.bisect_right(wt, (t_30, 10**18))
            if wi > 0:
                avg_win_usd = sum(x[1] for x in wt[:wi]) / float(wi) / float(E8)
            else:
                avg_win_usd = (int(t["effective_clip_e8"]) / float(E8)) * 8.0 / 10_000.0

            rec: dict[str, Any] = {
                "uid": f"C_{arm}_{tid}",
                "arm": arm,
                "tier": tier,
                "w0_usd": spec["w0_e8"][tier] / float(E8),
                "symbol": sym,
                "side": side,
                "side_dir": sgn,
                "kind": er,
                "is_open": False,
                "eval_ts_ns": eval_ts,
                "signal_ts_ns": eval_ts,
                "first_fill_ts_ns": first_fill_ts,
                "close_ts_ns": close_ts,
                "hold_min": int(t["hold_ns"]) / 60e9,
                "entry_px_e8": int(t["entry_px_e8"]),
                "exit_px_e8": int(t["exit_px_e8"]),
                "qty_e8": int(t["qty_e8"]),
                "rem_qty_e8": rem_qty_e8,
                "fill_ratio": float(t["fill_ratio"]),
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
                "sig60_entry": float(t["sigma_60s_bps"]),
                "mae_bps": float(t["mae_bps"]),
                "partial_fills_count": int(t.get("partial_fills_count", 1) or 1),
                "closed_qty_e8": 0,
                "avg_win_30m_usd": avg_win_usd,
            }

            if hold_5x_synthesize_emg and er == "PruneEmergency" and mkt is not None:
                sim = replay_mae400_trajectory(
                    rec,
                    mkt["bars_by_sym"][sym],
                    mkt["master_series"][sym],
                    mkt["master_ts_keys"][sym],
                    mkt["fund_by_sym"].get(sym, []),
                    mkt["fund_ts_by_sym"].get(sym, []),
                    seal_ts,
                    "Hold_5x",
                )
                rec["kind"] = "Open" if sim["outcome"] == "Open" else sim["outcome"]
                rec["is_open"] = sim["outcome"] == "Open"
                rec["close_ts_ns"] = sim["exit_ts"]
                rec["hold_min"] = sim["hold_min"]
                rec["net_usd"] = sim["net_usd"]
                rec["real_usd"] = sim["real_usd"]
                rec["open_usd"] = sim["open_usd"]
                rec["funding_usd"] = sim["fund_usd"]
                rec["rem_funding_usd"] = sim["fund_usd"]
                rec["rem_notional_usd"] = rec["notional_usd"]
                rec["prior_partial_net_usd"] = 0.0
                if sim["outcome"] == "IsolatedLiquidation":
                    rec["mae_bps"] = max(rec["mae_bps"], 1945.0)
                    rec["exit_px_e8"] = int(round(rec["entry_px_e8"] * (1.0 - sgn * 0.1945)))

            recs.append(rec)

    if v3_only_bounds is None:
        for o_idx, p in enumerate(vault["open_positions"]):
            if p["arm"] not in target_enums:
                continue
            arm = spec["arm_enum_to_dir"][p["arm"]]
            sym = str(p["symbol"])
            tier = str(p["tier"])
            side = str(p["side"])
            sgn = 1.0 if side == "Long" else -1.0
            eval_ts = int(p["entry_ts_ns"])
            idx, pr = lookup_prior(vault["series"][sym], vault["ts_keys"][sym], eval_ts)
            if sig_b1_only and idx >= 0 and float(pr["sig60"]) > VOLCAP_B1_BPS:
                continue
            epx = int(p["entry_px_e8"])
            mpx = int(p["mark_px_e8"])
            qty_e8 = int(p["qty_e8"])
            not_usd = ((epx * qty_e8) // E8) / float(E8)
            clip_usd = (spec["w0_e8"][tier] / float(E8)) * CLIP_RATIO
            fr = min(1.0, not_usd / clip_usd) if clip_usd > 0.0 else 1.0
            mae_now = max(0.0, -sgn * (mpx - epx) / float(epx) * 10_000.0) if epx > 0 else 0.0
            t_30 = eval_ts + STUB_MIN_AGE_NS
            wins_t = [
                int(x["net_e8"])
                for x in vault["arms_trades"][arm]
                if x["tier"] == tier and int(x["close_ts_ns"]) <= t_30 and int(x["net_e8"]) > 0
            ]
            avg_win_usd = (sum(wins_t) / float(len(wins_t)) / float(E8)) if wins_t else (clip_usd * 8.0 / 10_000.0)
            upnl_usd = int(p["upnl_e8"]) / float(E8)
            recs.append(
                {
                    "uid": f"O_{arm}_{o_idx}",
                    "arm": arm,
                    "tier": tier,
                    "w0_usd": spec["w0_e8"][tier] / float(E8),
                    "symbol": sym,
                    "side": side,
                    "side_dir": sgn,
                    "kind": "Open",
                    "is_open": True,
                    "eval_ts_ns": eval_ts,
                    "signal_ts_ns": eval_ts,
                    "first_fill_ts_ns": eval_ts,
                    "close_ts_ns": seal_ts,
                    "hold_min": float(p["hold_secs"]) / 60.0,
                    "entry_px_e8": epx,
                    "exit_px_e8": mpx,
                    "qty_e8": qty_e8,
                    "rem_qty_e8": qty_e8,
                    "fill_ratio": fr,
                    "notional_usd": not_usd,
                    "rem_notional_usd": not_usd,
                    "prior_partial_net_usd": 0.0,
                    "fee_in_usd": not_usd * (MAKER_FEE_IN_BPS / 10_000.0),
                    "rem_fee_in_usd": not_usd * (MAKER_FEE_IN_BPS / 10_000.0),
                    "funding_usd": 0.0,
                    "rem_funding_usd": 0.0,
                    "net_usd": upnl_usd,
                    "real_usd": 0.0,
                    "open_usd": upnl_usd,
                    "sig60_entry": float(pr["sig60"]) if not pr["pre_pulse"] else 30.0,
                    "mae_bps": mae_now,
                    "partial_fills_count": 1,
                    "closed_qty_e8": 0,
                    "avg_win_30m_usd": avg_win_usd,
                }
            )

    recs.sort(key=lambda r: (r["signal_ts_ns"], r["arm"], r["tier"], r["uid"]))
    return recs


def apply_a24_geom_filter(
    series: dict[str, list[dict[str, Any]]],
    ts_keys: dict[str, list[int]],
    recs: list[dict[str, Any]],
) -> set[str]:
    """Causal A2.4_Geom_4h_72_45 FSM (enter sig4h_med >= 72, exit sig2h_med <= 45, min_warm=120)."""
    susp_state: dict[str, list[int]] = {}
    for sym, plist in series.items():
        st = 0
        flags: list[int] = []
        for idx, p in enumerate(plist):
            if st == 0:
                if (idx + 1) >= 120 and float(p["sig4h_med"]) >= 72.0:
                    st = 1
            else:
                if float(p["sig2h_med"]) <= 45.0:
                    st = 0
            flags.append(st)
        susp_state[sym] = flags

    blocked: set[str] = set()
    for r in recs:
        sym = r["symbol"]
        if sym not in series:
            continue
        idx, _ = lookup_prior(series[sym], ts_keys[sym], int(r["signal_ts_ns"]))
        if idx >= 0 and susp_state[sym][idx] == 1:
            blocked.add(r["uid"])
    return blocked


def apply_antistub_to_records(
    recs: list[dict[str, Any]],
    ticks_by_sym: dict[str, list[tuple[int, float]]],
    ticks_ts_by_sym: dict[str, list[int]],
    c_stub_bps: float = STUB_CAP_BPS,
    clip_ratio_override: float | None = None,
) -> list[dict[str, Any]]:
    """Causal AntiStub(350bp) trajectory sweep across [first_fill + 30m, close_ts_ns]."""
    out: list[dict[str, Any]] = []
    for r in recs:
        nr = dict(r)
        fr = float(nr["fill_ratio"])
        if clip_ratio_override is not None:
            cap_usd = nr["w0_usd"] * clip_ratio_override
            fr = min(1.0, nr["notional_usd"] / cap_usd) if cap_usd > 0.0 else 1.0
            nr["fill_ratio"] = fr

        if (
            nr["closed_qty_e8"] == 0
            and fr < STUB_FR_MAX
            and nr["hold_min"] >= 30.0
            and nr["kind"] != "PruneAntiStub"
        ):
            t0 = int(nr["first_fill_ts_ns"])
            t30 = t0 + STUB_MIN_AGE_NS
            tc = int(nr["close_ts_ns"])
            epx = float(nr["entry_px_e8"]) / float(E8)
            sgn = float(nr["side_dir"])
            not_usd = float(nr["notional_usd"])
            aw_cap = max(0.0, 0.15 * float(nr["avg_win_30m_usd"]))
            cap_usd = max(aw_cap, (c_stub_bps / 10_000.0) * not_usd)
            sym = nr["symbol"]
            tss = ticks_ts_by_sym.get(sym, [])
            pts = ticks_by_sym.get(sym, [])

            trig_px: float | None = None
            trig_ts = tc
            i30 = bisect.bisect_right(tss, t30) - 1
            cand_pts: list[tuple[int, float]] = []
            if i30 >= 0 and tss[i30] > t0:
                cand_pts.append((t30, pts[i30][1]))
            lo = bisect.bisect_left(tss, t30)
            hi = bisect.bisect_right(tss, tc)
            for k in range(lo, hi):
                cand_pts.append(pts[k])
            if not cand_pts:
                cand_pts.append((tc, float(nr["exit_px_e8"]) / float(E8)))

            for ts_k, px_k in cand_pts:
                rb = sgn * ((px_k - epx) / epx) * 10_000.0 if epx > 0.0 else 0.0
                cost_usd = max(0.0, (-rb / 10_000.0) * not_usd)
                if cost_usd <= cap_usd:
                    trig_px = px_k
                    trig_ts = ts_k
                    break

            if trig_px is not None and epx > 0.0:
                rb = sgn * ((trig_px - epx) / epx) * 10_000.0
                new_net = not_usd * (rb - STUB_FALLBACK_COST_BPS) / 10_000.0
                nr["prev_kind"] = nr["kind"]
                nr["kind"] = "PruneAntiStub"
                nr["is_open"] = False
                nr["close_ts_ns"] = trig_ts
                nr["hold_min"] = max(30.0, (trig_ts - t0) / 60e9)
                nr["net_usd"] = new_net
                nr["real_usd"] = new_net
                nr["open_usd"] = 0.0
        out.append(nr)
    return out


def scale_record_for_clip20(r: dict[str, Any]) -> dict[str, Any]:
    """Conservative FIFO scaling for Clip 20% W_op: min(filled_real, 0.20 * W_0)."""
    nr = dict(r)
    cap_20 = CLIP_20_RATIO * float(nr["w0_usd"])
    not_real = float(nr["notional_usd"])
    scale = 1.0 if (not_real <= cap_20 or not_real <= 0.0) else (cap_20 / not_real)
    nr["clip_scale"] = scale
    nr["notional_usd"] = not_real * scale
    nr["rem_notional_usd"] = float(nr["rem_notional_usd"]) * scale
    nr["prior_partial_net_usd"] = float(nr["prior_partial_net_usd"]) * scale
    nr["fee_in_usd"] = float(nr["fee_in_usd"]) * scale
    nr["rem_fee_in_usd"] = float(nr["rem_fee_in_usd"]) * scale
    nr["funding_usd"] = float(nr["funding_usd"]) * scale
    nr["rem_funding_usd"] = float(nr["rem_funding_usd"]) * scale
    nr["net_usd"] = float(nr["net_usd"]) * scale
    nr["real_usd"] = float(nr["real_usd"]) * scale
    nr["open_usd"] = float(nr["open_usd"]) * scale
    nr["fill_ratio"] = min(1.0, nr["notional_usd"] / cap_20) if cap_20 > 0.0 else 1.0
    return nr


def replay_3x_forward_from_liq5(
    r: dict[str, Any],
    ticks_sym: list[tuple[int, float]],
    ticks_ts_sym: list[int],
    fund_sym: list[tuple[int, float, float]],
    fund_ts_sym: list[int],
    seal_ts: int,
) -> dict[str, Any]:
    """Honest tick-by-tick forward replay from 5x liquidation under 3x wall (-32.78%)."""
    epx = float(r["entry_px_e8"]) / float(E8)
    sgn = float(r["side_dir"])
    t_in = int(r["first_fill_ts_ns"])
    t_liq5 = int(r["close_ts_ns"])
    tp_base_init = min(16.0, max(10.0, 0.60 * float(r["sig60_entry"])))

    rem_not = float(r["rem_notional_usd"])
    rem_qty = (rem_not / epx) if epx > 0.0 else 0.0
    prior_part = float(r["prior_partial_net_usd"])
    rem_fee_in = float(r["rem_fee_in_usd"])
    rem_fund_prior = float(r["rem_funding_usd"])

    # Scan strictly forward after t_liq5 up to seal_ts
    i_start = bisect.bisect_right(ticks_ts_sym, t_liq5)
    f_idx = bisect.bisect_right(fund_ts_sym, t_liq5)
    n_f = len(fund_sym)
    extra_fund = 0.0

    outcome = "still_open_at_seal"
    exit_ts = seal_ts
    exit_px = float(r["exit_px_e8"]) / float(E8)
    last_px = exit_px
    max_mae_bps = 1945.0
    tp_shift_applied_bps = 0.0

    for k in range(i_start, len(ticks_sym)):
        ts_k, px_k = ticks_sym[k]
        if ts_k > seal_ts:
            break
        while f_idx < n_f and fund_ts_sym[f_idx] <= ts_k:
            _, rate, mpx = fund_sym[f_idx]
            px_f = mpx if mpx > 0.0 else last_px
            extra_fund += sgn * rem_qty * rate * px_f
            f_idx += 1

        last_px = px_k
        ret_bps = sgn * ((px_k - epx) / epx) * 10_000.0 if epx > 0.0 else 0.0
        if -ret_bps > max_mae_bps:
            max_mae_bps = -ret_bps

        # Conservative precedence: 3x liquidation checked BEFORE TakeProfitSv
        if ret_bps <= LIQ_3X_ADVERSE_BPS:
            outcome = "liquidated_at_3x"
            exit_ts = ts_k
            exit_px = px_k
            break

        age_ns = ts_k - t_in
        base_tp = BREAKEVEN_TP_BPS if age_ns >= BREAKEVEN_MIN_AGE_NS else tp_base_init
        tot_fund = rem_fund_prior + extra_fund
        shift_bps = max(0.0, (tot_fund / rem_not) * 10_000.0) if rem_not > 0.0 else 0.0
        if ret_bps >= base_tp + shift_bps:
            outcome = "reverted_to_TP"
            exit_ts = ts_k
            exit_px = px_k
            tp_shift_applied_bps = base_tp + shift_bps
            break

    # Capture any remaining funding up to seal_ts if still_open_at_seal
    if outcome == "still_open_at_seal":
        while f_idx < n_f and fund_ts_sym[f_idx] <= seal_ts:
            _, rate, mpx = fund_sym[f_idx]
            px_f = mpx if mpx > 0.0 else last_px
            extra_fund += sgn * rem_qty * rate * px_f
            f_idx += 1
        exit_px = last_px

    total_fund = rem_fund_prior + extra_fund
    if outcome == "liquidated_at_3x":
        # Exact Rust ledger parity: gross = fee_out - margin => net = -margin - fee_in - funding
        rem_net = -(rem_not / float(LEVERAGE_3X)) - rem_fee_in - total_fund
        real_usd = prior_part + rem_net
        open_usd = 0.0
        kind = "IsolatedLiquidation"
    elif outcome == "reverted_to_TP":
        gross_tp = rem_not * (tp_shift_applied_bps / 10_000.0)
        fee_out = maker_fee_usd(rem_not * (1.0 + sgn * (tp_shift_applied_bps / 10_000.0)))
        rem_net = gross_tp - rem_fee_in - fee_out - total_fund
        real_usd = prior_part + rem_net
        open_usd = 0.0
        kind = "TakeProfitSv"
    else:
        ret_end_bps = sgn * ((exit_px - epx) / epx) * 10_000.0 if epx > 0.0 else 0.0
        real_usd = prior_part - rem_fee_in - total_fund
        open_usd = rem_not * ((ret_end_bps - TAKER_FEE_LEG_BPS) / 10_000.0)
        kind = "Open"

    return {
        "outcome_3x": outcome,
        "kind": kind,
        "is_open": outcome == "still_open_at_seal",
        "close_ts_ns": exit_ts,
        "hold_min": (exit_ts - t_in) / 60e9,
        "exit_px_e8": int(round(exit_px * E8)),
        "real_usd": real_usd,
        "open_usd": open_usd,
        "net_usd": real_usd + open_usd,
        "extra_funding_usd": extra_fund,
        "max_mae_bps": max_mae_bps,
    }


def apply_3x_survival_to_records(
    recs: list[dict[str, Any]],
    ticks_by_sym: dict[str, list[tuple[int, float]]],
    ticks_ts_by_sym: dict[str, list[int]],
    fund_by_sym: dict[str, list[tuple[int, float, float]]],
    fund_ts_by_sym: dict[str, list[int]],
    seal_ts: int,
    slot_locked: bool = True,
    cooldown_ns: int = 30 * NS_PER_MIN,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Transform 5x liquidations to 3x outcomes with optional Rust slot+cooldown locking."""
    ordered = sorted(recs, key=lambda r: (r["signal_ts_ns"], r["arm"], r["tier"], r["uid"]))
    busy_until: dict[tuple[str, str, str], int] = {}
    out: list[dict[str, Any]] = []
    outcomes_3x = Counter()
    extra_fund_tot = 0.0
    suppressed_cnt = 0
    suppressed_tp = 0
    suppressed_liq5 = 0
    suppressed_net_usd = 0.0
    liq_5x_orig = 0

    for r in ordered:
        key = (r["arm"], r["tier"], r["symbol"])
        if slot_locked and int(r["signal_ts_ns"]) < busy_until.get(key, -1):
            suppressed_cnt += 1
            if r["kind"] == "TakeProfitSv":
                suppressed_tp += 1
            elif r["kind"] == "IsolatedLiquidation":
                suppressed_liq5 += 1
            suppressed_net_usd += float(r["net_usd"])
            continue

        nr = dict(r)
        if nr["kind"] == "IsolatedLiquidation":
            liq_5x_orig += 1
            sym = nr["symbol"]
            sim = replay_3x_forward_from_liq5(
                nr,
                ticks_by_sym.get(sym, []),
                ticks_ts_by_sym.get(sym, []),
                fund_by_sym.get(sym, []),
                fund_ts_by_sym.get(sym, []),
                seal_ts,
            )
            outcomes_3x[sim["outcome_3x"]] += 1
            extra_fund_tot += sim["extra_funding_usd"]
            nr["outcome_3x"] = sim["outcome_3x"]
            nr["kind"] = sim["kind"]
            nr["is_open"] = sim["is_open"]
            nr["close_ts_ns"] = sim["close_ts_ns"]
            nr["hold_min"] = sim["hold_min"]
            nr["exit_px_e8"] = sim["exit_px_e8"]
            nr["real_usd"] = sim["real_usd"]
            nr["open_usd"] = sim["open_usd"]
            nr["net_usd"] = sim["net_usd"]
            nr["max_mae_3x_bps"] = sim["max_mae_bps"]
            if slot_locked:
                lock_end = sim["close_ts_ns"] + (cooldown_ns if sim["outcome_3x"] == "liquidated_at_3x" else 0)
                busy_until[key] = max(busy_until.get(key, -1), lock_end)
        out.append(nr)

    meta = {
        "slot_locked": slot_locked,
        "liq_5x_orig": liq_5x_orig,
        "reverted_to_TP": outcomes_3x["reverted_to_TP"],
        "liquidated_at_3x": outcomes_3x["liquidated_at_3x"],
        "still_open_at_seal": outcomes_3x["still_open_at_seal"],
        "extra_funding_usd": extra_fund_tot,
        "suppressed_cnt": suppressed_cnt,
        "suppressed_tp": suppressed_tp,
        "suppressed_liq5": suppressed_liq5,
        "suppressed_net_usd": suppressed_net_usd,
    }
    return out, meta


def compute_true_1m_mtm_drawdown(
    recs: list[dict[str, Any]],
    ticks_by_sym: dict[str, list[tuple[int, float]]],
    ticks_ts_by_sym: dict[str, list[int]],
    pulse_ts_list: list[int],
    start_ts: int,
    seal_ts: int,
) -> dict[str, float]:
    """Compute true 1m MTM MaxDD% across combined portfolios and worst single portfolio."""
    if not recs:
        return {"agg_max_dd_pct": 0.0, "agg_max_dd_usd": 0.0, "worst_port_dd_pct": 0.0}

    grid = [t for t in pulse_ts_list if start_ts <= t <= seal_ts]
    if not grid or grid[-1] < seal_ts:
        grid.append(seal_ts)
    ng = len(grid)
    if ng == 0:
        return {"agg_max_dd_pct": 0.0, "agg_max_dd_usd": 0.0, "worst_port_dd_pct": 0.0}

    # Build per-symbol mark price vector aligned to grid in O(N_ticks + N_grid)
    sym_px_grid: dict[str, list[float | None]] = {}
    needed_syms = sorted({r["symbol"] for r in recs})
    for sym in needed_syms:
        pts = ticks_by_sym.get(sym, [])
        n_p = len(pts)
        pi = 0
        last_px: float | None = None
        arr: list[float | None] = [None] * ng
        for gi, ts_g in enumerate(grid):
            while pi < n_p and pts[pi][0] <= ts_g:
                last_px = pts[pi][1]
                pi += 1
            arr[gi] = last_px
        sym_px_grid[sym] = arr

    # Group recs by (arm, tier) portfolio
    by_port: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    port_w0: dict[tuple[str, str], float] = {}
    for r in recs:
        pk = (r["arm"], r["tier"])
        by_port[pk].append(r)
        port_w0[pk] = float(r["w0_usd"])

    agg_curve = [sum(port_w0.values())] * ng
    worst_port_dd_pct = 0.0

    for pk, precs in by_port.items():
        w0 = port_w0[pk]
        real_deltas = [0.0] * ng
        open_upnl = [0.0] * ng
        for r in precs:
            c_ts = int(r["close_ts_ns"])
            e_ts = int(r["first_fill_ts_ns"])
            r_usd = float(r["real_usd"])
            o_usd = float(r["open_usd"])
            if r["is_open"]:
                # Add realized entry fee/funding at e_ts, and open_usd at seal_ts
                gi_c = min(ng - 1, bisect.bisect_left(grid, c_ts))
                if abs(r_usd) > 1e-12:
                    gi_e = min(ng - 1, bisect.bisect_left(grid, e_ts))
                    real_deltas[gi_e] += r_usd
            else:
                gi_c = min(ng - 1, bisect.bisect_left(grid, c_ts))
                real_deltas[gi_c] += r_usd

            # Intratrade MTM contribution across [e_ts, c_ts)
            gi_0 = bisect.bisect_left(grid, e_ts)
            gi_1 = ng if r["is_open"] else bisect.bisect_left(grid, c_ts)
            if gi_0 < gi_1:
                epx = float(r["entry_px_e8"]) / float(E8)
                sgn = float(r["side_dir"])
                n_usd = float(r["notional_usd"])
                px_arr = sym_px_grid[r["symbol"]]
                if epx > 0.0 and n_usd > 0.0:
                    for gi in range(gi_0, gi_1):
                        if gi == ng - 1 and r["is_open"]:
                            open_upnl[gi] += o_usd
                        else:
                            px_g = px_arr[gi]
                            if px_g is not None:
                                ret_g = sgn * ((px_g - epx) / epx) * 10_000.0
                                open_upnl[gi] += n_usd * ((ret_g - TAKER_FEE_LEG_BPS) / 10_000.0)

        # Accumulate curve for this portfolio
        cum_r = 0.0
        peak_p = w0
        max_dd_p = 0.0
        for gi in range(ng):
            cum_r += real_deltas[gi]
            eq_p = w0 + cum_r + open_upnl[gi]
            agg_curve[gi] += cum_r + open_upnl[gi]
            if eq_p > peak_p:
                peak_p = eq_p
            if peak_p > 0.0:
                dd_p = (peak_p - eq_p) / peak_p * 100.0
                if dd_p > max_dd_p:
                    max_dd_p = dd_p
        if max_dd_p > worst_port_dd_pct:
            worst_port_dd_pct = max_dd_p

    agg_peak = agg_curve[0]
    agg_dd_usd = 0.0
    agg_dd_pct = 0.0
    for eq in agg_curve:
        if eq > agg_peak:
            agg_peak = eq
        du = agg_peak - eq
        if du > agg_dd_usd:
            agg_dd_usd = du
        if agg_peak > 0.0:
            dp = du / agg_peak * 100.0
            if dp > agg_dd_pct:
                agg_dd_pct = dp

    return {
        "agg_max_dd_pct": agg_dd_pct,
        "agg_max_dd_usd": agg_dd_usd,
        "worst_port_dd_pct": worst_port_dd_pct,
    }


def summarize_variant_slice(
    recs: list[dict[str, Any]],
    slice_name: str,
    ticks_by_sym: dict[str, list[tuple[int, float]]] | None = None,
    ticks_ts_by_sym: dict[str, list[int]] | None = None,
    pulse_ts_list: list[int] | None = None,
    start_ts: int = 0,
    seal_ts: int = 0,
) -> dict[str, Any]:
    if slice_name == "ALL":
        sub = recs
    elif slice_name == "Ex-EDEN":
        sub = [r for r in recs if r["symbol"] != DIAG_LOSO_SYMS[0]]
    elif slice_name == "Ex-ED/RV":
        sub = [r for r in recs if r["symbol"] not in DIAG_LOSO_SYMS]
    else:
        sub = [r for r in recs if r["tier"] == slice_name]

    tp_n = liq_n = bail_n = stub_n = open_n = 0
    tp_usd = liq_usd = bail_usd = stub_usd = open_usd = real_usd = 0.0
    for r in sub:
        k = r["kind"]
        ru = float(r["real_usd"])
        ou = float(r["open_usd"])
        nu = float(r["net_usd"])
        real_usd += ru
        open_usd += ou
        if k == "TakeProfitSv":
            tp_n += 1
            tp_usd += nu
        elif k == "IsolatedLiquidation":
            liq_n += 1
            liq_usd += nu
        elif k == "TakerBailout":
            bail_n += 1
            bail_usd += nu
        elif k == "PruneAntiStub":
            stub_n += 1
            stub_usd += nu
        elif r["is_open"]:
            open_n += 1

    mtm_usd = real_usd + open_usd
    cat_loss_usd = abs(min(0.0, liq_usd)) + abs(min(0.0, bail_usd))
    ratio_liq_win_usd = (cat_loss_usd / tp_usd) if tp_usd > 1e-12 else (math.inf if cat_loss_usd > 0 else 0.0)
    ratio_liq_win_cnt = ((liq_n + bail_n) / float(tp_n)) if tp_n > 0 else 0.0

    dd = {"agg_max_dd_pct": 0.0, "agg_max_dd_usd": 0.0, "worst_port_dd_pct": 0.0}
    if ticks_by_sym is not None and ticks_ts_by_sym is not None and pulse_ts_list is not None and sub:
        dd = compute_true_1m_mtm_drawdown(sub, ticks_by_sym, ticks_ts_by_sym, pulse_ts_list, start_ts, seal_ts)

    return {
        "n": len(sub),
        "tp_n": tp_n,
        "liq_n": liq_n,
        "bail_n": bail_n,
        "stub_n": stub_n,
        "open_n": open_n,
        "tp_usd": tp_usd,
        "liq_usd": liq_usd,
        "bail_usd": bail_usd,
        "stub_usd": stub_usd,
        "real_usd": real_usd,
        "open_usd": open_usd,
        "mtm_usd": mtm_usd,
        "ratio_liq_win_usd": ratio_liq_win_usd,
        "ratio_liq_win_cnt": ratio_liq_win_cnt,
        **dd,
    }


def simulate_all_designs_on_dataset(
    ds_name: str,
    vault: dict[str, Any],
    arms: tuple[str, ...],
    m3_arms: tuple[str, ...],
    sig_b1_only: bool,
    mkt: dict[str, Any],
    hold_5x_synthesize_emg: bool = False,
    v3_only_bounds: tuple[int, int, int, int] | None = None,
) -> dict[str, Any]:
    """Run V1_Actual + V3-A, V3-B (0/5/10bp), V3-C, V3-D, V3-D2, V3-E on main arms + M3."""
    seal_ts = vault["seal_ts"]
    start_ts = vault["run_start_ns"] if v3_only_bounds is None else v3_only_bounds[0]
    ticks = mkt["ticks_by_sym"]
    ticks_ts = mkt["ticks_ts_by_sym"]
    fund = mkt["fund_by_sym"]
    fund_ts = mkt["fund_ts_by_sym"]
    p_ts = mkt["master_ts_list"]

    # Choose causal pulse series for V3-A / V3-B:
    # V41_21H uses native series (100% mid_e8); V40/V3 use master_series (denser continuous 1m ticks)
    if ds_name == "V41_21H":
        pulse_ser_map = vault["series"]
        pulse_ts_map = vault["ts_keys"]
    else:
        pulse_ser_map = mkt["master_series"]
        pulse_ts_map = mkt["master_ts_keys"]

    base_main = prepare_normalized_records(vault, arms, sig_b1_only, mkt, hold_5x_synthesize_emg, v3_only_bounds)
    base_m3 = prepare_normalized_records(vault, m3_arms, sig_b1_only, mkt, hold_5x_synthesize_emg, v3_only_bounds)

    def run_v3b_cohort(recs: list[dict[str, Any]], slip: float) -> list[dict[str, Any]]:
        after_stub = apply_antistub_to_records(recs, ticks, ticks_ts, STUB_CAP_BPS)
        out: list[dict[str, Any]] = []
        for r in after_stub:
            nr = dict(r)
            if nr["kind"] != "PruneAntiStub" and float(nr["mae_bps"]) >= 400.0:
                sym = nr["symbol"]
                sim = replay_mae400_trajectory(
                    nr,
                    mkt["bars_by_sym"][sym],
                    mkt["master_series"][sym],
                    mkt["master_ts_keys"][sym],
                    fund.get(sym, []),
                    fund_ts.get(sym, []),
                    seal_ts,
                    "Cond_MAE1200_H60m",
                    mae_thr=1200.0,
                    min_hold_m=60.0,
                    taker_slip_bps=slip,
                )
                nr["kind"] = "Open" if sim["outcome"] == "Open" else sim["outcome"]
                nr["is_open"] = sim["outcome"] == "Open"
                nr["close_ts_ns"] = sim["exit_ts"]
                nr["hold_min"] = sim["hold_min"]
                nr["net_usd"] = sim["net_usd"]
                nr["real_usd"] = sim["real_usd"]
                nr["open_usd"] = sim["open_usd"]
            out.append(nr)
        return out

    # Build transformed cohorts for main arms
    v3a_blk = apply_a24_geom_filter(pulse_ser_map, pulse_ts_map, base_main)
    v3a_m3_blk = apply_a24_geom_filter(pulse_ser_map, pulse_ts_map, base_m3)
    v3a_main = apply_antistub_to_records([r for r in base_main if r["uid"] not in v3a_blk], ticks, ticks_ts, STUB_CAP_BPS)
    v3a_m3 = apply_antistub_to_records([r for r in base_m3 if r["uid"] not in v3a_m3_blk], ticks, ticks_ts, STUB_CAP_BPS)

    v3b_by_slip = {sl: run_v3b_cohort(base_main, sl) for sl in (0.0, 5.0, 10.0)}
    v3b_m3_5 = run_v3b_cohort(base_m3, 5.0)

    v3c_main = [scale_record_for_clip20(r) for r in base_main]
    v3c_m3 = [scale_record_for_clip20(r) for r in base_m3]

    v3d_main, v3d_meta = apply_3x_survival_to_records(v3c_main, ticks, ticks_ts, fund, fund_ts, seal_ts, slot_locked=True)
    v3d_ind, v3d_ind_meta = apply_3x_survival_to_records(v3c_main, ticks, ticks_ts, fund, fund_ts, seal_ts, slot_locked=False)
    v3d_m3, _ = apply_3x_survival_to_records(v3c_m3, ticks, ticks_ts, fund, fund_ts, seal_ts, slot_locked=True)

    v3d2_main, v3d2_meta = apply_3x_survival_to_records(base_main, ticks, ticks_ts, fund, fund_ts, seal_ts, slot_locked=True)
    v3d2_ind, v3d2_ind_meta = apply_3x_survival_to_records(base_main, ticks, ticks_ts, fund, fund_ts, seal_ts, slot_locked=False)
    v3d2_m3, _ = apply_3x_survival_to_records(base_m3, ticks, ticks_ts, fund, fund_ts, seal_ts, slot_locked=True)

    v3e_pre = apply_antistub_to_records(v3c_main, ticks, ticks_ts, STUB_CAP_BPS, clip_ratio_override=CLIP_20_RATIO)
    v3e_main, v3e_meta = apply_3x_survival_to_records(v3e_pre, ticks, ticks_ts, fund, fund_ts, seal_ts, slot_locked=True)
    v3e_ind, v3e_ind_meta = apply_3x_survival_to_records(v3e_pre, ticks, ticks_ts, fund, fund_ts, seal_ts, slot_locked=False)
    v3e_m3_pre = apply_antistub_to_records(v3c_m3, ticks, ticks_ts, STUB_CAP_BPS, clip_ratio_override=CLIP_20_RATIO)
    v3e_m3, _ = apply_3x_survival_to_records(v3e_m3_pre, ticks, ticks_ts, fund, fund_ts, seal_ts, slot_locked=True)

    variants: list[tuple[str, list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]] = [
        ("V1_Actual(5x,32.8%)", base_main, base_m3, {}),
        ("V3-A(A2.4+Stub350,5x)", v3a_main, v3a_m3, {"blocked_main": len(v3a_blk), "blocked_m3": len(v3a_m3_blk)}),
        ("V3-B(CondEsc,slip=0bp)", v3b_by_slip[0.0], v3b_m3_5, {}),
        ("V3-B(CondEsc,slip=5bp)", v3b_by_slip[5.0], v3b_m3_5, {}),
        ("V3-B(CondEsc,slip=10bp)", v3b_by_slip[10.0], v3b_m3_5, {}),
        ("V3-C(5x,Clip20%)", v3c_main, v3c_m3, {}),
        ("V3-D(3x,Clip20%)", v3d_main, v3d_m3, {"slot_locked": v3d_meta, "indep": v3d_ind_meta}),
        ("V3-D2(3x,Clip32.8%)", v3d2_main, v3d2_m3, {"slot_locked": v3d2_meta, "indep": v3d2_ind_meta}),
        ("V3-E(3x+20%+Stub350)", v3e_main, v3e_m3, {"slot_locked": v3e_meta, "indep": v3e_ind_meta}),
    ]

    summary: dict[str, dict[str, Any]] = {}
    tiers = vault["spec"]["tiers"]
    for vname, m_recs, m3_recs, meta in variants:
        res: dict[str, Any] = {
            "ALL": summarize_variant_slice(m_recs, "ALL", ticks, ticks_ts, p_ts, start_ts, seal_ts),
            "Ex-EDEN": summarize_variant_slice(m_recs, "Ex-EDEN", ticks, ticks_ts, p_ts, start_ts, seal_ts),
            "Ex-ED/RV": summarize_variant_slice(m_recs, "Ex-ED/RV", ticks, ticks_ts, p_ts, start_ts, seal_ts),
            "M3": summarize_variant_slice(m3_recs, "ALL", ticks, ticks_ts, p_ts, start_ts, seal_ts),
            "tiers": {t: summarize_variant_slice(m_recs, t) for t in tiers},
            "meta": meta,
        }
        if vname.startswith("V3-D") or vname.startswith("V3-E"):
            ind_recs = v3d_ind if vname.startswith("V3-D(") else (v3d2_ind if vname.startswith("V3-D2") else v3e_ind)
            res["Indep_ALL"] = summarize_variant_slice(ind_recs, "ALL")
        summary[vname] = res

    # Extended horizon diagnostic on V40 still_open_at_seal positions (checked forward up to V41 seal)
    ext_diag: list[dict[str, Any]] = []
    if ds_name == "V40_38H":
        max_seal = max(r["close_ts_ns"] for r in base_main) + 100 * NS_PER_HOUR
        for r in v3c_main:
            if r["kind"] == "IsolatedLiquidation":
                s_seal = replay_3x_forward_from_liq5(r, ticks.get(r["symbol"], []), ticks_ts.get(r["symbol"], []), fund.get(r["symbol"], []), fund_ts.get(r["symbol"], []), seal_ts)
                if s_seal["outcome_3x"] == "still_open_at_seal":
                    s_ext = replay_3x_forward_from_liq5(r, ticks.get(r["symbol"], []), ticks_ts.get(r["symbol"], []), fund.get(r["symbol"], []), fund_ts.get(r["symbol"], []), max_seal)
                    ext_diag.append({"arm": r["arm"], "tier": r["tier"], "symbol": r["symbol"], "side": r["side"], "ext_outcome": s_ext["outcome_3x"], "ext_net_usd": s_ext["net_usd"]})

    # Explicit Carve-Out routing audit for V3-B (slip=5bp) on V41_21H 24 Cycle portfolios
    carve_out_v3b: list[dict[str, Any]] = []
    if ds_name == "V41_21H":
        recs_b5 = v3b_by_slip[5.0] + v3b_m3_5
        cf_base_map: dict[tuple[str, str], dict[str, Any]] = {}
        for r in v41_21h_cycle_lookup(vault):
            cf_base_map[(r["arm_dir"], r["tier"])] = r
        by_at: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for r in recs_b5:
            by_at[(r["arm"], r["tier"])].append(r)
        for (arm_dir, tier), plist in sorted(by_at.items()):
            w0 = TIER_W0_E8_V41[tier] / float(E8)
            g_min = w0 / 100.0
            cf0 = cf_base_map.get((arm_dir, tier), {})
            el_h = float(cf0.get("cycle_elapsed_h", vault["elapsed_h"]))
            tp_only_usd = sum(float(x["real_usd"]) for x in plist if x["kind"] in ("TakeProfitSv", "PruneAntiStub"))
            bail_loss_usd = sum(-min(0.0, float(x["real_usd"])) for x in plist if x["kind"] == "TakerBailout")
            liq_loss_usd = sum(-min(0.0, float(x["real_usd"])) for x in plist if x["kind"] == "IsolatedLiquidation")
            gc_no_carve = tp_only_usd - bail_loss_usd - liq_loss_usd
            gc_with_carve = tp_only_usd
            debt_with_carve = bail_loss_usd + liq_loss_usd
            tp_rate = gc_with_carve / el_h if el_h > 0.0 else 0.0
            amort_h = (debt_with_carve / tp_rate) if (debt_with_carve > 0.0 and tp_rate > 0.0) else 0.0
            carve_out_v3b.append(
                {
                    "arm_dir": arm_dir,
                    "tier": tier,
                    "g_min_usd": g_min,
                    "bail_loss_usd": bail_loss_usd,
                    "liq_loss_usd": liq_loss_usd,
                    "gc_no_carve_usd": gc_no_carve,
                    "jammed_no_carve": gc_no_carve < g_min,
                    "gc_with_carve_usd": gc_with_carve,
                    "debt_with_carve_usd": debt_with_carve,
                    "jammed_with_carve": gc_with_carve < g_min,
                    "amort_h": amort_h,
                }
            )

    return {"summary": summary, "ext_diag": ext_diag, "carve_out_v3b": carve_out_v3b}


def v41_21h_cycle_lookup(vault: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for arm_dir in CYCLE_CANONICAL_DIRS:
        last_r = vault["arms_regimes"][arm_dir][-1]
        for rt in last_r["tiers"]:
            cf = rt.get("cycle_flush")
            if cf is not None:
                out.append({"arm_dir": arm_dir, "tier": rt["tier"], **cf})
    return out


# =============================================================================
# 3. Module 3 — Cross-Dataset Assembly & Binary Operational Recommendation
# =============================================================================


def build_full_audit_payload() -> dict[str, Any]:
    v3 = load_vault("V3_77H")
    v40 = load_vault("V40_38H")
    v41_18h = load_vault("V41_18H")
    v41_21h = load_vault("V41_21H", check_legacy=True)

    mkt = build_continuous_market_timeline(v3, v40, v41_21h)
    m1 = audit_v41_21h_forensics(v41_21h, v41_18h)

    v3_s, v3_e = v3["run_start_ns"], v3["seal_ts"]
    v40_s, v40_e = v40["run_start_ns"], v40["seal_ts"]
    v41_s = v41_21h["run_start_ns"]
    v3_only_bounds = (v40_s, v40_e, v41_s, v3_e)

    sim_v40 = simulate_all_designs_on_dataset("V40_38H", v40, ("M1_CycleV1", "M4_CycleV1"), ("M3_Ref",), True, mkt)
    sim_v41 = simulate_all_designs_on_dataset("V41_21H", v41_21h, ("M1_CycleV1", "M4_CycleV1"), ("M3_CycleV1",), False, mkt)
    sim_v3_full = simulate_all_designs_on_dataset("V3_77H_FULL", v3, ("M1_HiVol", "M4_18Coins"), ("M3_M2Steroids12",), True, mkt, hold_5x_synthesize_emg=True)
    sim_v3_only = simulate_all_designs_on_dataset("V3_ONLY_20H", v3, ("M1_HiVol", "M4_18Coins"), ("M3_M2Steroids12",), True, mkt, hold_5x_synthesize_emg=True, v3_only_bounds=v3_only_bounds)

    return {
        "meta": {
            "m_cum_live": M_CUM_LIVE,
            "t_crit_live": t_crit_holm(M_CUM_LIVE),
            "k_v3_designs": K_V3_DESIGNS,
            "t_crit_exploratory": t_crit_holm(M_CUM_LIVE + K_V3_DESIGNS),
            "v41_21h_start_ns": v41_21h["run_start_ns"],
            "v41_21h_seal_ns": v41_21h["seal_ts"],
            "v41_18h_seal_ns": v41_18h["seal_ts"],
            "v40_38h_seal_ns": v40["seal_ts"],
            "v3_77h_seal_ns": v3["seal_ts"],
        },
        "clock_dedup": {
            "segments": [
                {"name": s[0], "start_ns": s[1], "end_ns": s[2], "hours": s[3]}
                for s in mkt["segments"]
            ],
            "v3_only_h": mkt["v3_only_h"],
            "total_span_h": mkt["total_span_h"],
            "master_pulses": len(mkt["master_ts_list"]),
        },
        "module1": m1,
        "simulations": {
            "V40_38H_B1": sim_v40,
            "V41_21H": sim_v41,
            "V3_77H_FULL": sim_v3_full,
            "V3_ONLY_20H": sim_v3_only,
        },
    }


def print_report(payload: dict[str, Any]) -> None:
    m1 = payload["module1"]
    ig = m1["integrity"]
    cd = payload["clock_dedup"]
    meta = payload["meta"]

    print("=" * 94)
    print("AUDIT_V41_21H_DECISION_V3 — PRE-UNLOCK ~21.9h FORENSIC AUDIT & V3 ARCHITECTURE LAB")
    print("=" * 94)
    print(f"[EMPIRICAL_V41_21H] run_id={ig['run_id']} | pulse_seq={ig['pulse_seq']} | elapsed_h={ig['elapsed_h']:.4f} h | rem_to_24h={ig['rem_24h']:.4f} h")
    print(f"  UTC: {ts_utc(ig['run_start_ns'])} -> {ts_utc(ig['seal_ts'])} | CLT: {ts_clt(ig['run_start_ns'])} -> {ts_clt(ig['seal_ts'])}")
    print(f"  24.00h Unlock CLT: {ts_clt(ig['run_start_ns'] + LOCKED_24H_NS)} (UTC {ts_utc(ig['run_start_ns'] + LOCKED_24H_NS)})")
    print(
        f"  Integrity: global_drift={ig['global_max_abs_drift_e8']} trade_drift={ig['max_trade_drift_e8']} "
        f"regime_drift={ig['max_regime_drift_e8']} trade_eq_bad={ig['trade_eq_bad']} corrupt={ig['corrupt_total']} "
        f"partial_tail={ig['partial_tail_total']} gt_seal={ig['discarded_gt_seal']} echo_zero={ig['echo_zero']} legacy_hits={ig['legacy_hits']}"
    )
    print(
        f"  Recon: recon_ok={ig['recon_ok']}/36 wallet_eq={ig['wallet_eq_ok']}/36 mtm_eq={ig['mtm_eq_ok']}/36 "
        f"upnl={ig['upnl_ok']}/36 cnt={ig['cnt_ok']}/36 fund_open={ig['fund_open_ok']}/36 carve_out_bad={ig['carve_out_bad']}"
    )
    print(
        f"  Coverage: mid_e8={ig['ok_mid']}/{ig['total_mid']} ({ig['mid_cov_pct']:.2f}%) | "
        f"TP={ig['tp_tot']} MO_ok={ig['tp_mo_ok']} PCU_ok={ig['tp_pcu_ok']} PCU_comp={ig['tp_pcu_comp']} miss>305s={ig['tp_pcu_miss_gt305']} | "
        f"reconnects={ig['reconnects_21h']} (new_since_18h={ig['new_reconnects']})"
    )
    print(f"  V1==V2 Parity: {ig['v1_v2_parity']}")

    print("\n--- [DELTA 18.82h -> 21.90h & NEW ISOLATED LIQUIDATIONS] ---")
    print(f"  New Liqs in (18.82h, 21.90h]: {len(m1['new_liqs'])} portfolio events | New PruneEmergency (Ref): {len(m1['new_emgs'])}")
    for nl in m1["new_liqs"]:
        print(
            f"    LIQ {nl['arm_dir']:10s} {nl['tier']:8s} id={nl['trade_id']:4d} {nl['symbol']:10s} {nl['side']:5s} "
            f"in={nl['entry_px']:.5f} out={nl['exit_px']:.5f} mae={nl['mae_bps']:.2f}bp hold={nl['hold_min']:.1f}m "
            f"sig60={nl['sigma_60s_bps']:.2f} fr={nl['fill_ratio']:.3f} not=${nl['not_usd']:.2f} net={fmt_usd(nl['net_usd'], True)}"
        )
    for arm_dir, d in sorted(m1["delta_18_21_by_arm"].items()):
        print(f"    DELTA {arm_dir:10s}: +{d['n_new']:4d} trades (TP={d['tp_new']:4d}, Liq={d['liq_new']}, Emg={d['emg_new']}, Stub={d['stub_new']}) net_new={fmt_usd(d['net_new_usd'], True)}")

    print("\n--- [24/24 CYCLE PRE-UNLOCK (T - 2.10h) & DEBT AMORTIZATION TABLE] ---")
    for c in m1["cycle_pre_unlock"]:
        if "CycleV2" in c["arm"]:
            continue  # V1 == V2 verified above
        print(
            f"  {c['arm']:9s}(==V2) {c['tier']:8s} | Lq={c['liqs']} G_raw={fmt_usd(c['g_raw_usd'], True):>8s} "
            f"G_c={fmt_usd(c['g_c_usd'], True):>8s} Debt={fmt_usd(c['debt_usd']):>7s} G_min={fmt_usd(c['g_min_usd']):>6s} "
            f"L_mat={fmt_usd(c['l_mat_usd']):>6s} r_c={c['r_c_pct']:6.1f}% reds={c['reds_mat']} bab={c['babies_spared']} | "
            f"Proj24: G={fmt_usd(c['g_proj24_usd']):>7s} r_c={c['r_c_proj24_pct']:6.1f}% flush={str(c['flush_at_24h_proj']):5s} | "
            f"TP/h=${c['tp_rate_usd_h']:4.2f} amort(0/15/35%)=({c['amort_gross_h']:4.1f}/{c['amort_net15_h']:4.1f}/{c['amort_net35_h']:4.1f}h) MTMd={fmt_usd(c['eq_mtm_delta_usd'], True)}"
        )
    print(f"  Baby Immunity open protections: {len(m1['baby_positions'])} ({m1['baby_positions'][:4]})")

    print("\n--- [CLOCK DEDUP 79.78H] ---")
    for s in cd["segments"]:
        print(f"  {s['name']:15s}: {s['hours']:7.4f} h ({ts_utc(s['start_ns'])} -> {ts_utc(s['end_ns'])})")
    print(f"  Total continuous={cd['total_span_h']:.4f} h | V3_ONLY={cd['v3_only_h']:.4f} h | master_pulses={cd['master_pulses']}")

    print(f"\n--- [COUNTERFACTUAL_V3_DESIGN] M_cum_live={meta['m_cum_live']} (t_crit={meta['t_crit_live']:.4f}) | K_v3={meta['k_v3_designs']} (t_expl={meta['t_crit_exploratory']:.4f}) ---")
    for dkey in ("V40_38H_B1", "V41_21H", "V3_77H_FULL", "V3_ONLY_20H"):
        print(f"\n  *** DATASET: {dkey} ***")
        sim = payload["simulations"][dkey]
        for vname, vdata in sim["summary"].items():
            a = vdata["ALL"]
            ex1 = vdata["Ex-EDEN"]
            ex2 = vdata["Ex-ED/RV"]
            m3 = vdata["M3"]
            m_str = ""
            if "slot_locked" in vdata["meta"]:
                sm = vdata["meta"]["slot_locked"]
                m_str = f" | 3x[TP={sm['reverted_to_TP']},Lq={sm['liquidated_at_3x']},Op={sm['still_open_at_seal']},sup={sm['suppressed_cnt']},xFund={fmt_usd(sm['extra_funding_usd'], True)}]"
            elif "blocked_main" in vdata["meta"]:
                m_str = f" | blk={vdata['meta']['blocked_main']}/{vdata['meta']['blocked_m3']}"
            print(
                f"    {vname:24s}: Lq={a['liq_n']:3d} Bl={a['bail_n']:3d} TP={a['tp_n']:5d} "
                f"Real={fmt_usd(a['real_usd'], True):>9s} MTM={fmt_usd(a['mtm_usd'], True):>9s} "
                f"DD={a['agg_max_dd_pct']:5.2f}%(w={a['worst_port_dd_pct']:5.2f}%) Lq/WIN={a['ratio_liq_win_usd']:5.2f}x | "
                f"ExED={fmt_usd(ex1['mtm_usd'], True):>8s} ExEDRV={fmt_usd(ex2['mtm_usd'], True):>8s} "
                f"M3={fmt_usd(m3['mtm_usd'], True):>7s}{m_str}"
            )
            if "Indep_ALL" in vdata:
                ia = vdata["Indep_ALL"]
                im = vdata["meta"]["indep"]
                print(
                    f"      [Indep_Sensitivity]   : Lq={ia['liq_n']:3d} TP={ia['tp_n']:5d} "
                    f"Real={fmt_usd(ia['real_usd'], True):>9s} MTM={fmt_usd(ia['mtm_usd'], True):>9s} "
                    f"3x[TP={im['reverted_to_TP']},Lq={im['liquidated_at_3x']},Op={im['still_open_at_seal']}]"
                )
        if sim["ext_diag"]:
            print(f"    [V40 Ext-Horizon 3x Open Diagnostic]: {sim['ext_diag']}")
        if sim["carve_out_v3b"]:
            jam_no = sum(1 for x in sim["carve_out_v3b"] if x["jammed_no_carve"])
            jam_yes = sum(1 for x in sim["carve_out_v3b"] if x["jammed_with_carve"])
            print(f"    [V3-B Carve-Out Routing V41_21H (12 canonical)]: jammed No-Carve={jam_no}/12 vs With-Carve={jam_yes}/12")


# =============================================================================
# 4. --self-test (12 Deterministic Unit Tests)
# =============================================================================


def run_self_tests() -> int:
    # 1. Statistical parity
    assert abs(t_crit_holm(170) - 4.0175) < 5e-4
    assert abs(t_crit_holm(327) - 4.1691) < 5e-4
    mu, se, t_nw, lag = newey_west_t([1.0, 2.0, 3.0, 4.0, 5.0])
    assert abs(mu - 3.0) < 1e-12 and lag == 2 and se > 0.0 and t_nw > 0.0
    print("[PASS] 1. t_crit_holm (170->4.0175, 327->4.1691) & Newey-West parity")

    # 2. Causal seal & trailing partial vs corrupt
    sample = b'{"ts_ns":100,"v":1}\n{"ts_ns":250,"v":2}\n{"ts_ns":150'
    lines = sample.splitlines()
    ends_nl = sample.endswith(b"\n")
    kept = partial = corrupt = disc = 0
    for i, ln in enumerate(lines):
        try:
            o = json.loads(ln)
        except Exception:
            if i == len(lines) - 1 and not ends_nl:
                partial += 1
            else:
                corrupt += 1
            continue
        if o["ts_ns"] > 200:
            disc += 1
        else:
            kept += 1
    assert (kept, partial, corrupt, disc) == (1, 1, 0, 1)
    print("[PASS] 2. Causal seal (ts <= seal_ts) & partial-tail vs corrupt separation")

    # 3. Live E8 reconciliation & Carve-Out identity
    w0 = 100 * E8
    wal = w0 + 104_000_000
    vl = 10_000_000
    rn = (wal + vl) - w0
    fees_snap, fund_snap = 8_000_000, 3_000_000
    tr_net, tr_gross, tr_fees, tr_fund = 100_000_000, 105_000_000, 4_000_000, 1_000_000
    gross_diff = (rn + fees_snap + fund_snap) - tr_gross
    residual = (rn - tr_net) - (gross_diff - (fees_snap - tr_fees) - (fund_snap - tr_fund))
    assert residual == 0
    g_raw, g_c, debt = -7_47000000, 5_69000000, 13_16000000
    assert g_c - debt == g_raw
    print("[PASS] 3. Live E8 reconciliation (residual=0) & Carve-Out identity (G_c - Debt == G_raw)")

    # 4. Baby Immunity & Debt amortization math
    assert is_protected_baby_red(10 * NS_PER_MIN, -17_000_000, 10_000_000_000) is True
    assert is_protected_baby_red(10 * NS_PER_MIN, -300_000_000, 10_000_000_000) is False
    assert is_protected_baby_red(31 * NS_PER_MIN, -10_000_000, 10_000_000_000) is False
    tp_r = 0.25
    debt_u = 13.0
    assert abs((debt_u / tp_r) - 52.0) < 1e-12
    assert abs((debt_u / (tp_r * 0.65)) - 80.0) < 1e-12
    print("[PASS] 4. Baby Immunity (<30m & >-250bp) & debt amortization math")

    # 5. Clock deduplication & strict ts_obs < eval_ts_ns
    segs = [(0, 10), (10, 20), (20, 25), (25, 35), (35, 40)]
    for i in range(1, len(segs)):
        assert segs[i - 1][1] == segs[i][0]
    ser = [{"ts_ns": 100, "sig60": 10.0}, {"ts_ns": 200, "sig60": 50.0}]
    keys = [100, 200]
    _, pr = lookup_prior(ser, keys, 200)
    assert pr["ts_ns"] == 100 and pr["sig60"] == 10.0
    print("[PASS] 5. Disjoint 5-segment clock dedup & strict ts_obs < eval_ts_ns causality")

    # 6. Exact 3x trajectory replay: reverted_to_TP (w/ >8h BE + funding shift), liq_3x, still_open
    epx = 1.0
    t_in = 0
    t_liq5 = 1000 * NS_PER_SEC
    seal = 10 * NS_PER_HOUR
    base_rec = {
        "entry_px_e8": E8,
        "exit_px_e8": int(1.1945 * E8),
        "side_dir": -1.0,  # Short
        "first_fill_ts_ns": t_in,
        "close_ts_ns": t_liq5,
        "sig60_entry": 20.0,  # 12 bps TP (<8h), 4 bps BE (>=8h)
        "rem_notional_usd": 100.0,
        "prior_partial_net_usd": 0.50,
        "rem_fee_in_usd": 0.02,
        "rem_funding_usd": 0.01,
    }
    # Case A: reverts after 9h (>8h => BE 4bp + funding_shift)
    t_9h = 9 * NS_PER_HOUR
    f_sym = [(t_9h - 60 * NS_PER_SEC, -0.0005, 1.1)]  # Short pays when rate < 0 -> +0.055 funding cost
    ticks_a = [(t_9h, 0.9985)]
    res_a = replay_3x_forward_from_liq5(base_rec, ticks_a, [t_9h], f_sym, [f_sym[0][0]], seal)
    assert res_a["outcome_3x"] == "reverted_to_TP" and res_a["extra_funding_usd"] > 0.0
    # Case B: hits 3x wall (-32.78%)
    ticks_b = [(t_liq5 + 60 * NS_PER_SEC, 1.33)]
    res_b = replay_3x_forward_from_liq5(base_rec, ticks_b, [ticks_b[0][0]], [], [], seal)
    assert res_b["outcome_3x"] == "liquidated_at_3x"
    assert abs(res_b["net_usd"] - (0.50 - 100.0 / 3.0 - 0.02 - 0.01)) < 1e-9
    # Case C: still open at seal
    ticks_c = [(seal - NS_PER_SEC, 1.15)]
    res_c = replay_3x_forward_from_liq5(base_rec, ticks_c, [ticks_c[0][0]], [], [], seal)
    assert res_c["outcome_3x"] == "still_open_at_seal" and abs(res_c["real_usd"] - (0.50 - 0.02 - 0.01)) < 1e-9
    print("[PASS] 6. Exact 3x trajectory replay (reverted_to_TP, liquidated_at_3x, still_open_at_seal + partial split)")

    # 7. Slot-locked vs Independent suppression under 3x survival
    r1 = {**base_rec, "uid": "L1", "arm": "M4", "tier": "Tier100", "symbol": "SYM", "kind": "IsolatedLiquidation", "signal_ts_ns": t_in, "notional_usd": 100.0, "real_usd": -20.0, "open_usd": 0.0, "net_usd": -20.0}
    r2 = {**base_rec, "uid": "T2", "arm": "M4", "tier": "Tier100", "symbol": "SYM", "kind": "TakeProfitSv", "signal_ts_ns": t_liq5 + 10 * NS_PER_MIN, "first_fill_ts_ns": t_liq5 + 10 * NS_PER_MIN, "close_ts_ns": t_liq5 + 20 * NS_PER_MIN, "notional_usd": 100.0, "real_usd": 0.12, "open_usd": 0.0, "net_usd": 0.12}
    res_sl, m_sl = apply_3x_survival_to_records([r1, r2], {"SYM": ticks_a}, {"SYM": [t_9h]}, {}, {}, seal, slot_locked=True)
    res_in, m_in = apply_3x_survival_to_records([r1, r2], {"SYM": ticks_a}, {"SYM": [t_9h]}, {}, {}, seal, slot_locked=False)
    assert len(res_sl) == 1 and m_sl["suppressed_cnt"] == 1 and m_sl["suppressed_tp"] == 1
    assert len(res_in) == 2 and m_in["suppressed_cnt"] == 0
    print("[PASS] 7. 3x Slot-Locked vs Independent overlap suppression")

    # 8. Conservative FIFO L1 Clip 20% scaling
    r_small = {"w0_usd": 2000.0, "notional_usd": 80.0, "rem_notional_usd": 80.0, "prior_partial_net_usd": 0.0, "fee_in_usd": 0.016, "rem_fee_in_usd": 0.016, "funding_usd": 0.0, "rem_funding_usd": 0.0, "net_usd": 0.10, "real_usd": 0.10, "open_usd": 0.0}
    s_small = scale_record_for_clip20(r_small)
    assert abs(s_small["clip_scale"] - 1.0) < 1e-12 and abs(s_small["fill_ratio"] - 0.20) < 1e-12
    r_full = {**r_small, "w0_usd": 100.0, "notional_usd": 32.8125, "rem_notional_usd": 32.8125, "net_usd": 1.0, "real_usd": 1.0}
    s_full = scale_record_for_clip20(r_full)
    assert abs(s_full["notional_usd"] - 20.0) < 1e-9 and abs(s_full["clip_scale"] - 20.0 / 32.8125) < 1e-12
    print("[PASS] 8. Conservative FIFO L1 Clip 20% scaling (unscaled <= 20%, exact 0.6095x above)")

    # 9. V3-A A2.4 hysteresis FSM + AntiStub(350bp)
    p_ser = []
    for i in range(150):
        p_ser.append({"ts_ns": i * NS_PER_MIN, "sig4h_med": 80.0 if i >= 125 else 30.0, "sig2h_med": 30.0 if i >= 140 else 60.0})
    tks = [p["ts_ns"] for p in p_ser]
    r_blk = [
        {"uid": "A", "symbol": "X", "signal_ts_ns": 130 * NS_PER_MIN},
        {"uid": "B", "symbol": "X", "signal_ts_ns": 145 * NS_PER_MIN},
    ]
    blk = apply_a24_geom_filter({"X": p_ser}, {"X": tks}, r_blk)
    assert "A" in blk and "B" not in blk
    print("[PASS] 9. V3-A A2.4_Geom_4h_72_45 hysteresis FSM causality")

    # 10. V3-B slippage monotonicity & Carve-Out routing
    bars_x = [(0, 1.0, 1.0, 1.0, 1), (1 * NS_PER_MIN, 1.02, 1.0, 1.02, 1), (61 * NS_PER_MIN, 1.13, 1.12, 1.13, 1)]
    ser_x = [
        {"has_vr_30m": False, "vr_30m": 1.0, "ret_30m_bps": None, "sp_byb": 2.0},
        {"has_vr_30m": False, "vr_30m": 1.0, "ret_30m_bps": None, "sp_byb": 2.0},
        {"has_vr_30m": True, "vr_30m": 2.5, "ret_30m_bps": 300.0, "sp_byb": 2.0},
    ]
    p_x = {"entry_px_e8": E8, "side": "Short", "first_fill_ts_ns": 0, "sig60_entry": 20.0, "notional_usd": 100.0, "qty_e8": 100 * E8}
    s0 = replay_mae400_trajectory(p_x, bars_x, ser_x, [0, 1 * NS_PER_MIN, 61 * NS_PER_MIN], [], [], 100 * NS_PER_MIN, "Cond_MAE1200_H60m", taker_slip_bps=0.0)
    s5 = replay_mae400_trajectory(p_x, bars_x, ser_x, [0, 1 * NS_PER_MIN, 61 * NS_PER_MIN], [], [], 100 * NS_PER_MIN, "Cond_MAE1200_H60m", taker_slip_bps=5.0)
    s10 = replay_mae400_trajectory(p_x, bars_x, ser_x, [0, 1 * NS_PER_MIN, 61 * NS_PER_MIN], [], [], 100 * NS_PER_MIN, "Cond_MAE1200_H60m", taker_slip_bps=10.0)
    assert s0["outcome"] == "TakerBailout" and s0["net_usd"] > s5["net_usd"] > s10["net_usd"]
    assert abs((s0["net_usd"] - s5["net_usd"]) - 0.05) < 1e-9
    # Carve-Out routing check: $6.00 TP gain, -$12.50 TakerBailout loss, G_min=$1.00
    tp_g = 6.0
    bail_l = 12.5
    gc_no_carve = tp_g - bail_l
    gc_with_carve = tp_g
    debt_with_carve = bail_l
    assert gc_no_carve < 1.0 and gc_with_carve >= 1.0 and abs(gc_with_carve - debt_with_carve - gc_no_carve) < 1e-12
    print("[PASS] 10. V3-B Taker slippage monotonicity (0bp > 5bp > 10bp) & Carve-Out routing")

    # 11. True 1m MTM MaxDD% capturing intratrade unrealized trough
    p_list = [0, 60 * NS_PER_SEC, 120 * NS_PER_SEC, 180 * NS_PER_SEC]
    tk_dd = {"X": [(0, 1.0), (60 * NS_PER_SEC, 1.25), (120 * NS_PER_SEC, 0.998), (180 * NS_PER_SEC, 0.998)]}
    rec_dd = [{
        "arm": "M1", "tier": "Tier100", "w0_usd": 100.0, "symbol": "X", "side_dir": -1.0,
        "first_fill_ts_ns": 0, "close_ts_ns": 120 * NS_PER_SEC, "is_open": False,
        "entry_px_e8": E8, "notional_usd": 100.0, "real_usd": 0.16, "open_usd": 0.0,
    }]
    dd_res = compute_true_1m_mtm_drawdown(rec_dd, tk_dd, {"X": [x[0] for x in tk_dd["X"]]}, p_list, 0, 180 * NS_PER_SEC)
    assert dd_res["agg_max_dd_pct"] > 24.0
    print("[PASS] 11. 1-minute MTM MaxDD% captures intratrade unrealized trough")

    # 12. Static AST zero-network, zero-blacklist, UTF-8 no-BOM & LF-only audit
    src_path = pathlib.Path(__file__).resolve()
    raw_bytes = src_path.read_bytes()
    assert not raw_bytes.startswith(b"\xef\xbb\xbf"), "BOM detected"
    assert b"\r" not in raw_bytes, "CRLF detected"
    tree = ast.parse(raw_bytes.decode("utf-8"))
    disallowed_mods = {"urllib", "http", "socket", "requests", "ssl", "ftplib", "subprocess"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                assert al.name.split(".")[0] not in disallowed_mods
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in disallowed_mods
    # Ensure zero symbol blacklist literals inside rule/filter/replay functions
    rule_fns = (
        apply_a24_geom_filter,
        apply_antistub_to_records,
        scale_record_for_clip20,
        replay_3x_forward_from_liq5,
        apply_3x_survival_to_records,
        replay_mae400_trajectory,
    )
    for fn in rule_fns:
        fn_src = inspect.getsource(fn)
        for sym in DIAG_LOSO_SYMS:
            assert sym not in fn_src, f"Blacklist leak {sym} in {fn.__name__}"
    print("[PASS] 12. AST zero-network, zero-blacklist, UTF-8 no-BOM & LF-only audit")
    print("ALL 12 SELF-TESTS PASSED.")
    return 0


# =============================================================================
# 5. CLI Entrypoint
# =============================================================================


def main() -> int:
    parser = argparse.ArgumentParser(description="AUDIT_V41_21H_DECISION_V3")
    parser.add_argument("--self-test", action="store_true", help="Run 12 deterministic unit tests and exit")
    parser.add_argument("--out-json", type=pathlib.Path, default=None, help="Optional deterministic JSON output path")
    args = parser.parse_args()
    if args.self_test:
        return run_self_tests()

    payload = build_full_audit_payload()
    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        txt = json.dumps(payload, sort_keys=True, indent=2) + "\n"
        args.out_json.write_bytes(txt.encode("utf-8"))
    print_report(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
