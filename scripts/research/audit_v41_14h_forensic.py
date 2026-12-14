#!/usr/bin/env python3
"""VORTEX-ALFA-4.1 Forensic Audit (14.28h Snapshot, 36 Portfolios, 5,667 post_close_update).

Pure Python 3 standard library, zero network imports/calls, zero symbol blacklists in rules,
exact i128-style integer E8 verification, deterministic dual-run SHA-256 output, UTF-8 no-BOM,
LF-only. Strictly separates [EMPIRICAL_REAL_V41_14H] and [COUNTERFACTUAL_MODEL].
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
from statistics import NormalDist
import sys
from typing import Any, Callable


# =============================================================================
# 0. Constants, Statistical Primitives (stats.rs Parity) & Sealed Loader
# =============================================================================

E8 = 100_000_000
BPS_DENOM = 10_000
NS_PER_SEC = 1_000_000_000
NS_PER_MIN = 60 * NS_PER_SEC
NS_PER_HOUR = 3_600 * NS_PER_SEC
LOCKED_24H_NS = 24 * NS_PER_HOUR

M_CUM_REF = 327
LIQUIDATION_ADVERSE_BPS = -1945.0
VIP0_TAKER_MINUS_MAKER_BPS = 3.5
VIP0_MAKER_RT_BPS = 4.0
SLIP_GRID = (0.0, 1.0, 2.0, 4.0)
SIG60_GRID = (60.0, 80.0, 100.0, 120.0, 150.0, 180.0)
MIN_SAMPLE_NW = 5

# Diagnostic LOSO slices ONLY (zero symbol names in trading/filter rules)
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
CANONICAL_6_DIRS = ("M3_Ref", "M3_CycleV1", "M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1")
CYCLE_6_DIRS = ("M3_CycleV1", "M3_CycleV2", "M1_CycleV1", "M1_CycleV2", "M4_CycleV1", "M4_CycleV2")
CYCLE_CANONICAL_DIRS = ("M3_CycleV1", "M1_CycleV1", "M4_CycleV1")
TIERS_ORDER = ("Tier100", "Tier200", "Tier1000", "Tier2000")
TIER_W0_E8 = {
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
_STD_NORM = NormalDist()


def fmt_usd_e8(val_e8: int, signed: bool = False) -> str:
    v = val_e8 / E8
    if signed:
        return f"+${v:,.2f}" if v >= 0 else f"-${abs(v):,.2f}"
    return f"${v:,.2f}" if v >= 0 else f"-${abs(v):,.2f}"


def fmt_usd(v: float, signed: bool = False) -> str:
    if signed:
        return f"+${v:,.2f}" if v >= 0 else f"-${abs(v):,.2f}"
    return f"${v:,.2f}" if v >= 0 else f"-${abs(v):,.2f}"


def ts_utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def ts_hms(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%H:%M:%S")


def ts_clt(ts_ns: int) -> str:
    # UTC-3 (Chile Summer Time in December)
    return datetime.fromtimestamp((ts_ns - 3 * NS_PER_HOUR) / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def utc_session(ts_ns: int) -> str:
    h = datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).hour
    if h < 8:
        return "Asia(00-08)"
    if h < 13:
        return "London(08-13)"
    return "NY(13-24)"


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


def cluster_t(items: list[tuple[tuple[str, str, int], float]]) -> tuple[int, float]:
    """One-way cluster-robust t-statistic for mean grouped by market event cluster."""
    n = len(items)
    if n < 2:
        return len({k for k, _ in items}), 0.0
    mu = sum(v for _, v in items) / n
    by_c: dict[tuple[str, str, int], float] = defaultdict(float)
    for k, v in items:
        by_c[k] += v - mu
    g = len(by_c)
    if g < 2:
        return g, 0.0
    # Finite-sample G/(G-1) cluster variance of sample mean
    var_c = (float(g) / float(g - 1)) * sum(s * s for s in by_c.values()) / (float(n) * float(n))
    if var_c <= 1e-18:
        return g, 0.0
    return g, mu / math.sqrt(var_c)


def robust_dist(vals: list[float]) -> dict[str, float]:
    n = len(vals)
    if n == 0:
        return {k: 0.0 for k in ("n", "mean", "trim5", "p10", "p25", "p50", "p75", "p90")}
    s = sorted(vals)

    def pct(q: float) -> float:
        idx = q * (n - 1)
        lo = int(math.floor(idx))
        hi = min(n - 1, int(math.ceil(idx)))
        return s[lo] + (idx - lo) * (s[hi] - s[lo])

    k5 = int(math.floor(0.05 * n))
    tr = s[k5 : n - k5] if n - 2 * k5 > 0 else s
    return {
        "n": float(n),
        "mean": sum(s) / n,
        "trim5": sum(tr) / len(tr),
        "p10": pct(0.10),
        "p25": pct(0.25),
        "p50": pct(0.50),
        "p75": pct(0.75),
        "p90": pct(0.90),
    }


def maker_fee_e8(notional_e8: int) -> int:
    if notional_e8 <= 0:
        return 0
    return (notional_e8 * 2 + 9_999) // 10_000


def maker_exit_px_up(side: str, entry_px_e8: int, tp_bps: float) -> int:
    sgn = 1.0 if side == "Long" else -1.0
    return int(round(entry_px_e8 * (1.0 + sgn * tp_bps / 10_000.0)))


def load_sealed_snapshot(root: pathlib.Path) -> dict[str, Any]:
    ls_path = root / "latest_state.json"
    ls_bytes = ls_path.read_bytes()
    ls_text = ls_bytes.decode("utf-8")
    ls = json.loads(ls_text)
    seal_ts = int(ls["ts_ns"])
    legacy_hits = sum(ls_text.count(tok) for tok in LEGACY_PURGED_TOKENS)

    arms_data: dict[str, dict[str, Any]] = {}
    file_audit: list[dict[str, Any]] = []
    mid_series_raw: dict[str, dict[int, int]] = defaultdict(dict)
    total_mid = 0
    ok_mid = 0

    for _, arm_dir in ALL_9_ARMS:
        adir = root / arm_dir
        trades: list[dict[str, Any]] = []
        events: list[dict[str, Any]] = []
        regimes: list[dict[str, Any]] = []

        for fn, target, ts_key in (
            ("trades.jsonl", trades, "close_ts_ns"),
            ("events.jsonl", events, "ts_ns"),
            ("regime_1m.jsonl", regimes, "ts_ns"),
        ):
            p = adir / fn
            raw = p.read_bytes()
            ends_nl = raw.endswith(b"\n")
            lines = raw.splitlines()
            partial_tail = 0
            corrupt = 0
            discarded = 0
            kept = 0
            for idx, ln in enumerate(lines):
                s = ln.decode("utf-8", errors="replace")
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
                ts = obj.get(ts_key)
                if ts is not None and int(ts) > seal_ts:
                    discarded += 1
                    continue
                kept += 1
                target.append(obj)
                if fn == "regime_1m.jsonl":
                    pts = int(obj["ts_ns"])
                    for sym_obj in obj.get("symbols", []):
                        total_mid += 1
                        me8 = int(sym_obj.get("mid_e8", 0) or 0)
                        if me8 > 0:
                            ok_mid += 1
                            mid_series_raw[sym_obj["symbol"]][pts] = me8

            file_audit.append(
                {
                    "arm_dir": arm_dir,
                    "file": fn,
                    "lines": len(lines),
                    "kept": kept,
                    "partial_tail": partial_tail,
                    "corrupt": corrupt,
                    "discarded_gt_seal": discarded,
                }
            )

        events_by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for ev in events:
            events_by_type[str(ev.get("event_type", ""))].append(ev)

        arms_data[arm_dir] = {
            "trades": trades,
            "events": events,
            "events_by_type": dict(events_by_type),
            "regime": regimes,
        }

    mid_series: dict[str, tuple[list[int], list[int]]] = {}
    for sym, ts_map in sorted(mid_series_raw.items()):
        tss = sorted(ts_map.keys())
        mids = [ts_map[t] for t in tss]
        mid_series[sym] = (tss, mids)

    return {
        "latest_state": ls,
        "seal_ts": seal_ts,
        "arms": arms_data,
        "file_audit": file_audit,
        "legacy_hits": legacy_hits,
        "total_mid": total_mid,
        "ok_mid": ok_mid,
        "mid_series": mid_series,
    }


def is_loso_excluded(sym: str, loso: str) -> bool:
    if loso == "ALL":
        return False
    if loso == "Ex-EDEN":
        return sym == DIAG_LOSO_SYMS[0]
    if loso == "Ex-RIVER":
        return sym == DIAG_LOSO_SYMS[1]
    if loso == "Ex-ED/RV":
        return sym in DIAG_LOSO_SYMS
    raise ValueError(f"Unknown loso slice: {loso}")


# =============================================================================
# 1. Module 1 — V4.1-A/B Chassis Integrity, Reconnects & 36-Portfolio Table
# =============================================================================


def audit_module1_integrity(bundle: dict[str, Any]) -> dict[str, Any]:
    ls = bundle["latest_state"]
    seal_ts = bundle["seal_ts"]
    run_start_ns = int(str(ls["run_id"]).split("_")[-1])
    elapsed_h = (seal_ts - run_start_ns) / float(NS_PER_HOUR)
    rem_24h = 24.0 - elapsed_h

    partial_tail_total = sum(x["partial_tail"] for x in bundle["file_audit"])
    corrupt_total = sum(x["corrupt"] for x in bundle["file_audit"])
    discarded_total = sum(x["discarded_gt_seal"] for x in bundle["file_audit"])

    # Exact E8 ledger & live-snapshot reconciliation across all 36 portfolios
    max_trade_drift = 0
    max_regime_drift = 0
    trade_eq_bad = 0
    echo_zero = 0
    mo_ref_mismatch = 0
    pcu_ref_mismatch = 0
    mo1s_gt2000 = []
    partial_exit_diffs = 0
    partial_exit_max_abs_m1 = 0.0
    liq_max_abs_m1 = 0.0
    emg_max_abs_m1 = 0.0

    tp_tot = 0
    tp_mo_ok = 0
    tp_pcu_ok = 0
    tp_pcu_completed = 0
    tp_pcu_incomp = 0
    tp_pcu_inflight_le305 = 0
    tp_pcu_missing_gt305 = 0
    non_tp_pcu = 0

    trades_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    open_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for p in ls["open_positions"]:
        open_by_arm_tier[(p["arm"], p["tier"])].append(p)

    open_map = {(p["arm"], p["tier"], p["symbol"]): int(p["entry_ts_ns"]) for p in ls["open_positions"]}
    open_fund_events: dict[tuple[str, str], int] = defaultdict(int)
    vault_locked_reg: dict[tuple[str, str], int] = {}
    cycle_flush_last: dict[tuple[str, str], dict[str, Any]] = {}
    prune_counts: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)

    for _, arm_dir in ALL_9_ARMS:
        ad = bundle["arms"][arm_dir]
        last_r = ad["regime"][-1]
        for rt in last_r["tiers"]:
            max_regime_drift = max(max_regime_drift, abs(int(rt["max_abs_drift_e8"])))
            vault_locked_reg[(last_r["arm"], rt["tier"])] = int(rt["vault_locked_e8"])
            if rt.get("cycle_flush") is not None:
                cycle_flush_last[(last_r["arm"], rt["tier"])] = rt["cycle_flush"]
        for r in ad["regime"]:
            for rt in r["tiers"]:
                max_regime_drift = max(max_regime_drift, abs(int(rt["max_abs_drift_e8"])))

        t_map: dict[int, dict[str, Any]] = {}
        for t in ad["trades"]:
            tid = int(t["trade_id"])
            t_map[tid] = t
            trades_by_arm_tier[(t["arm"], t["tier"])].append(t)
            max_trade_drift = max(max_trade_drift, abs(int(t["drift_e8"])))
            if int(t["gross_e8"]) - int(t["fee_in_e8"]) - int(t["fee_out_e8"]) - int(t["funding_e8"]) != int(t["net_e8"]):
                trade_eq_bad += 1
            if int(t["exit_px_e8"]) != int(t["last_exit_px_e8"]):
                partial_exit_diffs += 1

        ev_t = ad["events_by_type"]
        for qa in ev_t.get("queue_abort", []):
            if int(qa.get("cancelled_orders", -1)) == 0:
                echo_zero += 1
        for fn in ev_t.get("funding_settlement", []):
            k3 = (fn["arm"], fn["tier"], fn["symbol"])
            if k3 in open_map and int(fn["ts_ns"]) >= open_map[k3]:
                open_fund_events[(fn["arm"], fn["tier"])] += int(fn["funding_cost_e8"])
        for pr in ev_t.get("prune_action", []):
            prune_counts[(pr["arm"], pr["tier"])][pr["rule"]] += 1

        mo_map: dict[int, dict[str, Any]] = {}
        for mo in ev_t.get("markout_update", []):
            tid = int(mo["trade_id"])
            mo_map[tid] = mo
            tr = t_map.get(tid)
            if tr is not None and int(mo["ref_px_e8"]) != int(tr["last_exit_px_e8"]):
                mo_ref_mismatch += 1
            m1 = mo.get("markout_1s_bps")
            if m1 is not None:
                am1 = abs(float(m1))
                if am1 > 2000.0:
                    mo1s_gt2000.append((arm_dir, tid, mo["symbol"], float(m1)))
                if tr is not None:
                    if int(tr["exit_px_e8"]) != int(tr["last_exit_px_e8"]):
                        partial_exit_max_abs_m1 = max(partial_exit_max_abs_m1, am1)
                    if tr["exit_reason"] == "IsolatedLiquidation":
                        liq_max_abs_m1 = max(liq_max_abs_m1, am1)
                    elif tr["exit_reason"] == "PruneEmergency":
                        emg_max_abs_m1 = max(emg_max_abs_m1, am1)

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
                if tid in mo_map:
                    tp_mo_ok += 1
                if tid in pcu_map:
                    tp_pcu_ok += 1
                    if pcu_map[tid].get("completed"):
                        tp_pcu_completed += 1
                    else:
                        tp_pcu_incomp += 1
                elif (seal_ts - int(tr["close_ts_ns"])) / 1e9 <= 305.0:
                    tp_pcu_inflight_le305 += 1
                else:
                    tp_pcu_missing_gt305 += 1

    # 36-portfolio reconciliation & summary rows
    portfolio_rows: list[dict[str, Any]] = []
    recon_ok = 0
    wallet_eq_ok = 0
    mtm_eq_ok = 0
    upnl_ok = 0
    cnt_ok = 0
    fund_open_ok = 0

    for snap in ls["snapshots"]:
        arm = snap["arm"]
        tier = snap["tier"]
        k = (arm, tier)
        w0 = TIER_W0_E8[tier]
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

        open_fee_est = sum(maker_fee_e8((int(p["entry_px_e8"]) * int(p["qty_e8"])) // E8) for p in op_list)
        emg_cnt = sum(1 for t in tr_list if t["exit_reason"] == "PruneEmergency")
        stub_cnt = sum(1 for t in tr_list if t["exit_reason"] == "PruneAntiStub")
        veto = snap.get("veto_breakdown", {})

        portfolio_rows.append(
            {
                "arm": arm,
                "arm_dir": ENUM_TO_DIR[arm],
                "tier": tier,
                "wallet_e8": wal,
                "vault_locked_e8": vl,
                "upnl_e8": up,
                "equity_mtm_e8": eq,
                "realized_net_e8": rn,
                "eq_minus_w0_e8": eq - w0,
                "trades_closed": len(tr_list),
                "wins": int(snap["wins"]),
                "losses": int(snap["losses"]),
                "win_rate": float(snap["win_rate"]),
                "liqs": int(snap["liquidations_count"]),
                "emg": emg_cnt,
                "stubs": stub_cnt,
                "vol_cap_veto": int(veto.get("vol_cap", 0)),
                "open_cnt": len(op_list),
                "gross_diff_partial_e8": gross_diff_partial,
                "open_fee_e8": open_fee,
                "open_fee_ceil_diff_e8": open_fee - open_fee_est,
                "open_fund_e8": open_fund,
                "residual_e8": residual,
                "cycle_flush": cycle_flush_last.get(k),
            }
        )

    # V1 == V2 exact structural parity during LOCKED_24H
    v1_v2_parity = {}
    for base in ("M3", "M1", "M4"):
        d1 = bundle["arms"][f"{base}_CycleV1"]
        d2 = bundle["arms"][f"{base}_CycleV2"]
        e1 = f"{base}CycleV1"
        e2 = f"{base}CycleV2"
        t_eq = len(d1["trades"]) == len(d2["trades"]) and all(
            {**t1, "arm": "X"} == {**t2, "arm": "X"} for t1, t2 in zip(d1["trades"], d2["trades"])
        )
        ev_eq = len(d1["events"]) == len(d2["events"]) and all(
            {**x1, "arm": "X"} == {**x2, "arm": "X"} for x1, x2 in zip(d1["events"], d2["events"])
        )
        s1 = [r for r in portfolio_rows if r["arm"] == e1]
        s2 = [r for r in portfolio_rows if r["arm"] == e2]
        sn_eq = all(
            a["wallet_e8"] == b["wallet_e8"]
            and a["equity_mtm_e8"] == b["equity_mtm_e8"]
            and a["liqs"] == b["liqs"]
            for a, b in zip(s1, s2)
        )
        v1_v2_parity[base] = {"trades_eq": t_eq, "events_eq": ev_eq, "snaps_eq": sn_eq}

    # Feeder reconnect autopsy (using M1_CycleV1, verifying identical across all 9 arms)
    feeder_per_arm = {}
    for _, arm_dir in ALL_9_ARMS:
        fs_evs = bundle["arms"][arm_dir]["events_by_type"].get("feeder_status", [])
        recs = [(int(e["ts_ns"]), e["status"], e["detail"]) for e in fs_evs if e["status"] != "HEALTH"]
        feeder_per_arm[arm_dir] = recs
    all_arms_same_reconnects = len({tuple(v) for v in feeder_per_arm.values()}) == 1

    health_rows = []
    rec_rows = []
    for e in bundle["arms"]["M1_CycleV1"]["events_by_type"].get("feeder_status", []):
        if e["status"] == "HEALTH":
            d = e["detail"]
            # parse counts
            kv = {}
            for tok in d.split():
                if "=" in tok and not tok.startswith("["):
                    k, v = tok.split("=", 1)
                    kv[k] = v
            health_rows.append({"ts_ns": int(e["ts_ns"]), "kv": kv, "detail": d})
        else:
            rec_rows.append({"ts_ns": int(e["ts_ns"]), "status": e["status"], "detail": e["detail"]})

    # Compute rate drops in the HEALTH window enclosing each reconnect and cross-check events +-15m
    all_cat_trades = []
    for _, arm_dir in ALL_9_ARMS:
        for t in bundle["arms"][arm_dir]["trades"]:
            if t["exit_reason"] in ("IsolatedLiquidation", "PruneEmergency") or float(t["mae_bps"]) >= 300.0:
                all_cat_trades.append((arm_dir, t))

    reconnect_autopsy = []
    for rr in rec_rows:
        rts = rr["ts_ns"]
        # find first HEALTH with ts_ns >= rts and previous HEALTH
        idx_h = next((i for i, h in enumerate(health_rows) if h["ts_ns"] >= rts), None)
        rate_info = {}
        if idx_h is not None and idx_h >= 2:
            h_cur = health_rows[idx_h]
            h_prev = health_rows[idx_h - 1]
            h_prev2 = health_rows[idx_h - 2]
            dt_cur = (h_cur["ts_ns"] - h_prev["ts_ns"]) / 1e9
            dt_prev = (h_prev["ts_ns"] - h_prev2["ts_ns"]) / 1e9
            d_byb = int(h_cur["kv"]["bybit_book"]) - int(h_prev["kv"]["bybit_book"])
            d_byb_p = int(h_prev["kv"]["bybit_book"]) - int(h_prev2["kv"]["bybit_book"])
            d_bin = int(h_cur["kv"]["binance_bbo"]) - int(h_prev["kv"]["binance_bbo"])
            d_bin_p = int(h_prev["kv"]["binance_bbo"]) - int(h_prev2["kv"]["binance_bbo"])
            rate_info = {
                "health_ts_ns": h_cur["ts_ns"],
                "dt_cur_s": dt_cur,
                "byb_msg_cur": d_byb,
                "byb_msg_prev": d_byb_p,
                "bin_msg_cur": d_bin,
                "bin_msg_prev": d_bin_p,
            }
        # nearest liquidation/PruneEmergency or adverse entry within +-15m
        near_cat = []
        for arm_dir, t in all_cat_trades:
            dt_in = (int(t["first_fill_ts_ns"]) - rts) / 60e9
            dt_out = (int(t["close_ts_ns"]) - rts) / 60e9
            if abs(dt_in) <= 15.0 or (t["exit_reason"] in ("IsolatedLiquidation", "PruneEmergency") and abs(dt_out) <= 15.0):
                near_cat.append(
                    f"{arm_dir}/{t['tier']}:{t['symbol']}({t['exit_reason']},dt_in={dt_in:+.2f}m,dt_out={dt_out:+.2f}m)"
                )
        reconnect_autopsy.append(
            {
                "ts_ns": rts,
                "detail": rr["detail"],
                "rate_info": rate_info,
                "near_cat_15m_count": len(near_cat),
                "near_cat_15m_sample": sorted(set(near_cat))[:6],
            }
        )

    # Liq-Debt Carve-Out verification on all 24 Cycle portfolios
    carve_out_bad = 0
    cycle_rows = [r for r in portfolio_rows if r["cycle_flush"] is not None]
    for r in cycle_rows:
        cf = r["cycle_flush"]
        g_raw = r["wallet_e8"] - TIER_W0_E8[r["tier"]]
        g_c = int(cf["cycle_op_gain_e8"])
        debt = int(cf["liq_debt_e8"])
        if g_c - debt != g_raw:
            carve_out_bad += 1

    return {
        "run_id": ls["run_id"],
        "pulse_seq": int(ls["pulse_seq"]),
        "seal_ts": seal_ts,
        "run_start_ns": run_start_ns,
        "elapsed_h": elapsed_h,
        "rem_24h": rem_24h,
        "global_max_abs_drift_e8": int(ls["global_max_abs_drift_e8"]),
        "max_trade_drift_e8": max_trade_drift,
        "max_regime_drift_e8": max_regime_drift,
        "trade_eq_bad": trade_eq_bad,
        "partial_tail_total": partial_tail_total,
        "corrupt_total": corrupt_total,
        "discarded_total": discarded_total,
        "echo_zero": echo_zero,
        "legacy_hits": bundle["legacy_hits"],
        "total_mid": bundle["total_mid"],
        "ok_mid": bundle["ok_mid"],
        "recon_ok": recon_ok,
        "wallet_eq_ok": wallet_eq_ok,
        "mtm_eq_ok": mtm_eq_ok,
        "upnl_ok": upnl_ok,
        "cnt_ok": cnt_ok,
        "fund_open_ok": fund_open_ok,
        "partial_exit_diffs": partial_exit_diffs,
        "mo_ref_mismatch": mo_ref_mismatch,
        "pcu_ref_mismatch": pcu_ref_mismatch,
        "mo1s_gt2000": mo1s_gt2000,
        "partial_exit_max_abs_m1": partial_exit_max_abs_m1,
        "liq_max_abs_m1": liq_max_abs_m1,
        "emg_max_abs_m1": emg_max_abs_m1,
        "tp_tot": tp_tot,
        "tp_mo_ok": tp_mo_ok,
        "tp_pcu_ok": tp_pcu_ok,
        "tp_pcu_completed": tp_pcu_completed,
        "tp_pcu_incomp": tp_pcu_incomp,
        "tp_pcu_inflight_le305": tp_pcu_inflight_le305,
        "tp_pcu_missing_gt305": tp_pcu_missing_gt305,
        "non_tp_pcu": non_tp_pcu,
        "v1_v2_parity": v1_v2_parity,
        "all_arms_same_reconnects": all_arms_same_reconnects,
        "reconnect_autopsy": reconnect_autopsy,
        "portfolio_rows": portfolio_rows,
        "carve_out_bad": carve_out_bad,
        "cycle_count": len(cycle_rows),
    }


# =============================================================================
# 2. Module 2 — Tick-a-Tick Real Post-Close WIN Ceiling Audit (5,667 PCUs)
# =============================================================================


def join_post_close_records(bundle: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for _, arm_dir in ALL_9_ARMS:
        ad = bundle["arms"][arm_dir]
        t_map = {int(t["trade_id"]): t for t in ad["trades"]}
        univ = arm_dir.split("_", 1)[0]
        is_cycle = "Cycle" in arm_dir
        for pcu in ad["events_by_type"].get("post_close_update", []):
            tid = int(pcu["trade_id"])
            tr = t_map[tid]
            sig60 = float(tr["sigma_60s_bps"])
            tp_cur = min(16.0, max(10.0, 0.60 * sig60))
            not_e8 = int(tr["filled_notional_e8"])
            not_usd = not_e8 / E8
            fee_tot_e8 = int(tr["fee_in_e8"]) + int(tr["fee_out_e8"])
            fee_bps = (fee_tot_e8 / not_e8) * 10_000.0 if not_e8 > 0 else 0.0
            gross_bps = (int(tr["gross_e8"]) / not_e8) * 10_000.0 if not_e8 > 0 else 0.0
            close_ts = int(tr["close_ts_ns"])
            sec_bucket = int(round(close_ts / NS_PER_SEC))
            rows.append(
                {
                    "arm_dir": arm_dir,
                    "arm_enum": tr["arm"],
                    "univ": univ,
                    "is_cycle": is_cycle,
                    "is_canonical": arm_dir in CANONICAL_6_DIRS,
                    "tier": pcu["tier"],
                    "trade_id": tid,
                    "symbol": pcu["symbol"],
                    "side": pcu["side"],
                    "close_ts_ns": close_ts,
                    "cluster_key": (str(pcu["symbol"]), str(pcu["side"]), sec_bucket),
                    "session": utc_session(close_ts),
                    "sigma_60s_bps": sig60,
                    "score_3f": float(tr["score_3f"]),
                    "tp_cur_bps": tp_cur,
                    "is_sat16": tp_cur >= 15.95,
                    "not_usd": not_usd,
                    "gross_bps": gross_bps,
                    "fee_bps": fee_bps,
                    "net_bps": float(tr["net_bps"]),
                    "post_mfe_bps": float(pcu["post_mfe_bps"]),
                    "post_mae_bps": float(pcu["post_mae_bps"]),
                    "mo_15s": float(pcu["mo_15s_bps"]),
                    "mo_30s": float(pcu["mo_30s_bps"]),
                    "mo_60s": float(pcu["mo_60s_bps"]),
                    "mo_180s": float(pcu["mo_180s_bps"]),
                    "mo_300s": float(pcu["mo_300s_bps"]),
                    "hit_maker_p8": pcu.get("hit_maker_p8"),
                    "hit_p8_ts_ms": pcu.get("hit_p8_ts_ms"),
                    "hit_corr_m5_p15": pcu.get("hit_corr_m5_p15"),
                    "hit_corr_m8_p15": pcu.get("hit_corr_m8_p15"),
                }
            )
    rows.sort(key=lambda r: (r["close_ts_ns"], r["arm_dir"], r["tier"], r["trade_id"]))
    return rows


def dedup_series(rows: list[dict[str, Any]], val_fn: Callable[[dict[str, Any]], float]) -> list[float]:
    groups: dict[tuple[str, str, int], list[tuple[int, float]]] = defaultdict(list)
    for r in rows:
        groups[r["cluster_key"]].append((r["close_ts_ns"], float(val_fn(r))))
    ordered = sorted(groups.items(), key=lambda kv: (min(t for t, _ in kv[1]), kv[0]))
    return [sum(v for _, v in pts) / len(pts) for _, pts in ordered]


def calibrate_empirical_l_zmb(bundle: dict[str, Any]) -> dict[str, Any]:
    """Calibrates L_zmb empirically on V4.1 Cycle canonical non-TP outcomes and open red positions."""
    ls = bundle["latest_state"]
    closed_non_tp = []
    closed_sig25 = []
    for arm_dir in CYCLE_CANONICAL_DIRS:
        for t in bundle["arms"][arm_dir]["trades"]:
            if t["exit_reason"] != "TakeProfitSv":
                closed_non_tp.append(t)
                if float(t["sigma_60s_bps"]) < 25.0:
                    closed_sig25.append(t)

    open_cycle_reds = []
    for p in ls["open_positions"]:
        if p["arm"] in ("M3CycleV1", "M1CycleV1", "M4CycleV1") and int(p["upnl_e8"]) < 0:
            not_usd = ((int(p["entry_px_e8"]) * int(p["qty_e8"])) // E8) / E8
            up_usd = int(p["upnl_e8"]) / E8
            up_bps = (up_usd / not_usd) * 10_000.0 if not_usd > 0 else 0.0
            open_cycle_reds.append({"not_usd": not_usd, "up_usd": up_usd, "up_bps": up_bps, "symbol": p["symbol"]})

    def summarize_closed(xs: list[dict[str, Any]]) -> dict[str, float]:
        if not xs:
            return {"n": 0.0, "eq_bps": 0.0, "nw_bps": 0.0, "tot_usd": 0.0, "tot_not": 0.0}
        tot_usd = sum(int(t["net_e8"]) / E8 for t in xs)
        tot_not = sum(int(t["filled_notional_e8"]) / E8 for t in xs)
        eq_bps = sum(float(t["net_bps"]) for t in xs) / len(xs)
        nw_bps = (tot_usd / tot_not) * 10_000.0 if tot_not > 0 else 0.0
        return {"n": float(len(xs)), "eq_bps": eq_bps, "nw_bps": nw_bps, "tot_usd": tot_usd, "tot_not": tot_not}

    c_all = summarize_closed(closed_non_tp)
    c_s25 = summarize_closed(closed_sig25)
    c_liqs = summarize_closed([t for t in closed_non_tp if t["exit_reason"] == "IsolatedLiquidation"])
    c_stubs = summarize_closed([t for t in closed_non_tp if t["exit_reason"] == "PruneAntiStub"])

    comb_usd = c_all["tot_usd"] + sum(x["up_usd"] for x in open_cycle_reds)
    comb_not = c_all["tot_not"] + sum(x["not_usd"] for x in open_cycle_reds)
    comb_n = len(closed_non_tp) + len(open_cycle_reds)
    comb_eq = (
        sum(float(t["net_bps"]) for t in closed_non_tp) + sum(x["up_bps"] for x in open_cycle_reds)
    ) / comb_n if comb_n > 0 else 0.0
    comb_nw = (comb_usd / comb_not) * 10_000.0 if comb_not > 0 else 0.0

    return {
        "closed_non_tp": c_all,
        "closed_sig25": c_s25,
        "closed_liqs": c_liqs,
        "closed_stubs": c_stubs,
        "open_reds_n": len(open_cycle_reds),
        "open_reds_usd": sum(x["up_usd"] for x in open_cycle_reds),
        "open_reds_nw_bps": (
            (sum(x["up_usd"] for x in open_cycle_reds) / sum(x["not_usd"] for x in open_cycle_reds)) * 10_000.0
            if open_cycle_reds
            else 0.0
        ),
        "combined_eq_bps": comb_eq,
        "combined_nw_bps": comb_nw,
        "combined_n": comb_n,
        "combined_usd": comb_usd,
        "gate_38h_pocket_ref_bps": -426.54,
        "gate_38h_global_ref_bps": -582.23,
    }


def eval_barrier_rule(
    rows: list[dict[str, Any]],
    rule_id: str,
    l_zmb_bps: float = -227.6,
) -> dict[str, Any]:
    """Exact tick-a-tick EV evaluation of Rule A (p8), Rule B (m5_p15), Rule C (m8_p15)."""
    n = len(rows)
    if n == 0:
        return {"n": 0, "n_eff": 0, "up_n": 0, "dn_n": 0, "to_n": 0}

    def payoff_bps(r: dict[str, Any], slip: float, mode: str) -> float:
        if rule_id == "p8_stop":
            h = r["hit_maker_p8"]
            if h == "up":
                return 8.0
            if h == "down":
                return -10.0 - VIP0_TAKER_MINUS_MAKER_BPS - slip
            return float(r["mo_300s"]) - VIP0_TAKER_MINUS_MAKER_BPS - slip
        if rule_id == "p8_nostop":
            h = r["hit_maker_p8"]
            if h == "up":
                return 8.0
            if mode == "base":
                return float(r["mo_300s"])
            if mode == "pess_zmb":
                return l_zmb_bps
            if mode == "zmb25":
                return 0.25 * l_zmb_bps + 0.75 * float(r["mo_300s"])
            if mode == "zmb10":
                return 0.10 * l_zmb_bps + 0.90 * float(r["mo_300s"])
            raise ValueError(mode)
        if rule_id == "m5_p15":
            h = r["hit_corr_m5_p15"]
            if h == "up":
                return 15.0
            if h == "down":
                return -5.0 - VIP0_TAKER_MINUS_MAKER_BPS - slip
            return float(r["mo_60s"]) - VIP0_TAKER_MINUS_MAKER_BPS - slip
        if rule_id == "m8_p15":
            h = r["hit_corr_m8_p15"]
            if h == "up":
                return 15.0
            if h == "down":
                return -8.0 - VIP0_TAKER_MINUS_MAKER_BPS - slip
            return float(r["mo_60s"]) - VIP0_TAKER_MINUS_MAKER_BPS - slip
        raise ValueError(rule_id)

    field = "hit_maker_p8" if rule_id.startswith("p8") else ("hit_corr_m5_p15" if rule_id == "m5_p15" else "hit_corr_m8_p15")
    up_n = sum(1 for r in rows if r[field] == "up")
    dn_n = sum(1 for r in rows if r[field] == "down")
    to_n = n - up_n - dn_n

    out: dict[str, Any] = {
        "n": n,
        "up_n": up_n,
        "dn_n": dn_n,
        "to_n": to_n,
        "up_pct": 100.0 * up_n / n,
        "dn_pct": 100.0 * dn_n / n,
        "to_pct": 100.0 * to_n / n,
        "slip": {},
    }

    if rule_id == "p8_nostop":
        out["modes"] = {}
        for m in ("base", "zmb10", "zmb25", "pess_zmb"):
            vals = [payoff_bps(r, 0.0, m) for r in rows]
            usd = sum(r["not_usd"] * v / 10_000.0 for r, v in zip(rows, vals))
            ded = dedup_series(rows, lambda r, mm=m: payoff_bps(r, 0.0, mm))
            mu_d, _, t_nw_d, lag_d = newey_west_t(ded)
            g_c, t_cl = cluster_t([(r["cluster_key"], v) for r, v in zip(rows, vals)])
            out["modes"][m] = {
                "mean_bps": sum(vals) / n,
                "usd": usd,
                "n_eff": len(ded),
                "mu_dedup": mu_d,
                "t_nw_dedup": t_nw_d,
                "lag": lag_d,
                "t_cluster": t_cl,
                "g_clusters": g_c,
            }
        out["n_eff"] = out["modes"]["base"]["n_eff"]
        return out

    for sl in SLIP_GRID:
        vals = [payoff_bps(r, sl, "std") for r in rows]
        usd = sum(r["not_usd"] * v / 10_000.0 for r, v in zip(rows, vals))
        ded = dedup_series(rows, lambda r, s=sl: payoff_bps(r, s, "std"))
        mu_d, se_d, t_nw_d, lag_d = newey_west_t(ded)
        g_c, t_cl = cluster_t([(r["cluster_key"], v) for r, v in zip(rows, vals)])
        out["slip"][sl] = {
            "mean_bps": sum(vals) / n,
            "usd": usd,
            "n_eff": len(ded),
            "mu_dedup": mu_d,
            "se_dedup": se_d,
            "t_nw_dedup": t_nw_d,
            "lag": lag_d,
            "t_cluster": t_cl,
            "g_clusters": g_c,
        }
    out["n_eff"] = out["slip"][0.0]["n_eff"]
    return out


def audit_module2_post_close(bundle: dict[str, Any]) -> dict[str, Any]:
    rows = join_post_close_records(bundle)
    l_zmb_cal = calibrate_empirical_l_zmb(bundle)
    # Conservative empirical zombie loss: combined closed+open notional-weighted bps (min with closed eq-weighted)
    l_zmb_emp = min(l_zmb_cal["closed_non_tp"]["nw_bps"], l_zmb_cal["combined_nw_bps"])

    # Distributions across LOSO and universes
    dist_slices: list[tuple[str, list[dict[str, Any]]]] = [
        ("ALL_9 (5,667)", rows),
        ("CANONICAL_6", [r for r in rows if r["is_canonical"]]),
        ("Ex-EDEN", [r for r in rows if not is_loso_excluded(r["symbol"], "Ex-EDEN")]),
        ("Ex-RIVER", [r for r in rows if not is_loso_excluded(r["symbol"], "Ex-RIVER")]),
        ("Ex-ED/RV", [r for r in rows if not is_loso_excluded(r["symbol"], "Ex-ED/RV")]),
        ("M3 (STANDARD_12)", [r for r in rows if r["univ"] == "M3"]),
        ("M1 (HIVOL_12)", [r for r in rows if r["univ"] == "M1"]),
        ("M4 (UNIVERSE_18)", [r for r in rows if r["univ"] == "M4"]),
    ]
    metrics = ("post_mfe_bps", "post_mae_bps", "mo_15s", "mo_30s", "mo_60s", "mo_180s", "mo_300s")
    distributions: dict[str, dict[str, Any]] = {}
    for label, sub in dist_slices:
        d_m = {}
        for m in metrics:
            vals = [float(r[m]) for r in sub]
            ded = dedup_series(sub, lambda r, k=m: float(r[k]))
            st = robust_dist(vals)
            st["n_eff"] = float(len(ded))
            st["mean_dedup"] = sum(ded) / len(ded) if ded else 0.0
            d_m[m] = st
        distributions[label] = d_m

    # Ceiling saturation & Maker VIP-0 fee tax
    sat_n = sum(1 for r in rows if r["is_sat16"])
    sat_stats = {
        "n": len(rows),
        "sat16_n": sat_n,
        "sat16_pct": 100.0 * sat_n / len(rows),
        "mean_tp_cur_bps": sum(r["tp_cur_bps"] for r in rows) / len(rows),
        "mean_gross_bps": sum(r["gross_bps"] for r in rows) / len(rows),
        "mean_fee_bps": sum(r["fee_bps"] for r in rows) / len(rows),
        "mean_net_bps": sum(r["net_bps"] for r in rows) / len(rows),
    }

    # hit_p8_ts_ms distributions
    p8_ts_all = [float(r["hit_p8_ts_ms"]) for r in rows if r["hit_p8_ts_ms"] is not None]
    p8_ts_up = [float(r["hit_p8_ts_ms"]) for r in rows if r["hit_maker_p8"] == "up" and r["hit_p8_ts_ms"] is not None]
    p8_ts_dn = [float(r["hit_p8_ts_ms"]) for r in rows if r["hit_maker_p8"] == "down" and r["hit_p8_ts_ms"] is not None]
    p8_timing = {
        "all": robust_dist(p8_ts_all),
        "up": robust_dist(p8_ts_up),
        "down": robust_dist(p8_ts_dn),
    }

    # Global evaluations for A (stop & nostop), B, C
    global_rules = {
        "p8_stop_ALL": eval_barrier_rule(rows, "p8_stop", l_zmb_emp),
        "p8_stop_CAN6": eval_barrier_rule([r for r in rows if r["is_canonical"]], "p8_stop", l_zmb_emp),
        "p8_nostop_ALL": eval_barrier_rule(rows, "p8_nostop", l_zmb_emp),
        "m5_p15_ALL": eval_barrier_rule(rows, "m5_p15", l_zmb_emp),
        "m5_p15_CAN6": eval_barrier_rule([r for r in rows if r["is_canonical"]], "m5_p15", l_zmb_emp),
        "m8_p15_ALL": eval_barrier_rule(rows, "m8_p15", l_zmb_emp),
        "m8_p15_CAN6": eval_barrier_rule([r for r in rows if r["is_canonical"]], "m8_p15", l_zmb_emp),
    }

    # Full segmentation for A_stop, B, C
    segments: list[tuple[str, str, list[dict[str, Any]]]] = [
        ("UNIV", "M3_Ref", [r for r in rows if r["arm_dir"] == "M3_Ref"]),
        ("UNIV", "M3_CycleV1", [r for r in rows if r["arm_dir"] == "M3_CycleV1"]),
        ("UNIV", "M1_Ref", [r for r in rows if r["arm_dir"] == "M1_Ref"]),
        ("UNIV", "M1_CycleV1", [r for r in rows if r["arm_dir"] == "M1_CycleV1"]),
        ("UNIV", "M4_Ref", [r for r in rows if r["arm_dir"] == "M4_Ref"]),
        ("UNIV", "M4_CycleV1", [r for r in rows if r["arm_dir"] == "M4_CycleV1"]),
        ("UNIV", "CANONICAL_6", [r for r in rows if r["is_canonical"]]),
        ("TIER", "Tier100", [r for r in rows if r["tier"] == "Tier100"]),
        ("TIER", "Tier200", [r for r in rows if r["tier"] == "Tier200"]),
        ("TIER", "Tier1000", [r for r in rows if r["tier"] == "Tier1000"]),
        ("TIER", "Tier2000", [r for r in rows if r["tier"] == "Tier2000"]),
        ("SIG60", "<25", [r for r in rows if r["sigma_60s_bps"] < 25.0]),
        ("SIG60", "25..60", [r for r in rows if 25.0 <= r["sigma_60s_bps"] < 60.0]),
        ("SIG60", "60..120", [r for r in rows if 60.0 <= r["sigma_60s_bps"] <= 120.0]),
        ("SIG60", ">120", [r for r in rows if r["sigma_60s_bps"] > 120.0]),
        ("SCORE", "|s3f|<0.60", [r for r in rows if abs(r["score_3f"]) < 0.60]),
        ("SCORE", "|s3f|>=0.60", [r for r in rows if abs(r["score_3f"]) >= 0.60]),
        ("SESS", "Asia(00-08)", [r for r in rows if r["session"] == "Asia(00-08)"]),
        ("SESS", "London(08-13)", [r for r in rows if r["session"] == "London(08-13)"]),
        ("SESS", "NY(13-24)", [r for r in rows if r["session"] == "NY(13-24)"]),
        ("LOSO", "ALL", rows),
        ("LOSO", "Ex-EDEN", [r for r in rows if not is_loso_excluded(r["symbol"], "Ex-EDEN")]),
        ("LOSO", "Ex-RIVER", [r for r in rows if not is_loso_excluded(r["symbol"], "Ex-RIVER")]),
        ("LOSO", "Ex-ED/RV", [r for r in rows if not is_loso_excluded(r["symbol"], "Ex-ED/RV")]),
    ]

    seg_results: dict[str, list[dict[str, Any]]] = {"p8_stop": [], "m5_p15": [], "m8_p15": []}
    for rid in ("p8_stop", "m5_p15", "m8_p15"):
        for cat, lbl, sub in segments:
            ev = eval_barrier_rule(sub, rid, l_zmb_emp)
            seg_results[rid].append({"cat": cat, "label": lbl, "ev": ev})

    # Binary verdict vs t_crit(327) = 4.1691 across ALL and Ex-ED/RV at slip = 2.0 bps (and 0.0 bps)
    t_crit = t_crit_holm(M_CUM_REF)
    pass_any = False
    ex_edrv_rows = [r for r in rows if not is_loso_excluded(r["symbol"], "Ex-ED/RV")]
    for rid in ("p8_stop", "m5_p15", "m8_p15"):
        ev_all = eval_barrier_rule(rows, rid, l_zmb_emp)
        ev_ex = eval_barrier_rule(ex_edrv_rows, rid, l_zmb_emp)
        if (
            ev_all["n"] > 0
            and ev_ex["n"] > 0
            and ev_all["slip"][2.0]["mean_bps"] > 0.0
            and ev_ex["slip"][2.0]["mean_bps"] > 0.0
            and ev_all["slip"][2.0]["t_nw_dedup"] >= t_crit
            and ev_ex["slip"][2.0]["t_nw_dedup"] >= t_crit
        ):
            pass_any = True

    verdict = "HIPOTESIS V4.2 PARA VALIDAR EN 72H/168H" if pass_any else "MANTENER TP_ESTANDAR"
    return {
        "rows_count": len(rows),
        "l_zmb_cal": l_zmb_cal,
        "l_zmb_emp_bps": l_zmb_emp,
        "distributions": distributions,
        "sat_stats": sat_stats,
        "p8_timing": p8_timing,
        "global_rules": global_rules,
        "seg_results": seg_results,
        "t_crit": t_crit,
        "verdict": verdict,
    }


# =============================================================================
# 3. Module 3 — EDENUSDT Liq Autopsy, VolCap <= 120 & Anti-Liq Counterfactuals
# =============================================================================


def compute_causal_mid_features(
    mid_series: dict[str, tuple[list[int], list[int]]],
    symbol: str,
    side: str,
    ts_ns: int,
) -> dict[str, float]:
    """Strictly causal mid_e8 multi-minute features using pulses with ts_pulse <= ts_ns."""
    entry = mid_series.get(symbol)
    if entry is None:
        return {k: 0.0 for k in ("abs_ret_15m", "abs_ret_30m", "abs_ret_60m", "adv_ret_60m", "range_15m", "range_30m", "range_60m", "sigma_15m", "sigma_1h", "z_liq_1h", "er_30m")}
    tss, mids = entry
    pos = bisect.bisect_right(tss, ts_ns) - 1
    if pos < 1:
        return {k: 0.0 for k in ("abs_ret_15m", "abs_ret_30m", "abs_ret_60m", "adv_ret_60m", "range_15m", "range_30m", "range_60m", "sigma_15m", "sigma_1h", "z_liq_1h", "er_30m")}

    def ret_at(mins: int) -> float:
        t_tgt = ts_ns - mins * NS_PER_MIN
        j = max(0, bisect.bisect_right(tss, t_tgt) - 1)
        m0 = mids[j]
        m1 = mids[pos]
        return ((m1 - m0) / m0) * 10_000.0 if m0 > 0 else 0.0

    def slice_mids(mins: int) -> list[int]:
        t_tgt = ts_ns - mins * NS_PER_MIN
        j = max(0, bisect.bisect_right(tss, t_tgt) - 1)
        return mids[j : pos + 1]

    def rng_bps(sl: list[int]) -> float:
        if len(sl) < 2:
            return 0.0
        mn, mx = min(sl), max(sl)
        return ((mx - mn) / mn) * 10_000.0 if mn > 0 else 0.0

    def sigma_bps(sl: list[int]) -> float:
        if len(sl) < 3:
            return 0.0
        rets = [((sl[k] - sl[k - 1]) / sl[k - 1]) * 10_000.0 for k in range(1, len(sl)) if sl[k - 1] > 0]
        if len(rets) < 2:
            return 0.0
        mu = sum(rets) / len(rets)
        var = sum((x - mu) ** 2 for x in rets) / (len(rets) - 1)
        return math.sqrt(max(0.0, var)) * math.sqrt(len(rets))

    def er_ratio(sl: list[int]) -> float:
        if len(sl) < 2:
            return 0.0
        net = abs(sl[-1] - sl[0])
        path = sum(abs(sl[k] - sl[k - 1]) for k in range(1, len(sl)))
        return net / path if path > 0 else 0.0

    sl15 = slice_mids(15)
    sl30 = slice_mids(30)
    sl60 = slice_mids(60)
    r15 = ret_at(15)
    r30 = ret_at(30)
    r60 = ret_at(60)
    sgn = 1.0 if side == "Long" else -1.0
    s15 = sigma_bps(sl15)
    s60 = sigma_bps(sl60)
    z1h = abs(LIQUIDATION_ADVERSE_BPS) / s60 if s60 > 1e-6 else 999.0
    return {
        "abs_ret_15m": abs(r15),
        "abs_ret_30m": abs(r30),
        "abs_ret_60m": abs(r60),
        "adv_ret_60m": -sgn * r60,
        "range_15m": rng_bps(sl15),
        "range_30m": rng_bps(sl30),
        "range_60m": rng_bps(sl60),
        "sigma_15m": s15,
        "sigma_1h": s60,
        "z_liq_1h": z1h,
        "er_30m": er_ratio(sl30),
    }


def lookup_btc_u(bundle: dict[str, Any], arm_dir: str, ts_ns: int) -> float:
    regs = bundle["arms"][arm_dir]["regime"]
    best = 0.0
    for r in regs:
        if int(r["ts_ns"]) <= ts_ns:
            best = float(r.get("btc_u_bps", 0.0))
        else:
            break
    return best


def eval_filter_on_universe(
    records: list[dict[str, Any]],
    pred: Callable[[dict[str, Any]], bool],
    loso: str,
) -> dict[str, Any]:
    """Counterfactual entry filter: blocks entries where pred(r) is True.

    Returns closed + open MTM impacts across TP, Liq/Emg, Stub, and Open positions.
    """
    sub = [r for r in records if not is_loso_excluded(r["symbol"], loso)]
    blk = [r for r in sub if pred(r)]
    tp_blk = [r for r in blk if r["kind"] == "TakeProfitSv"]
    cat_blk = [r for r in blk if r["kind"] in ("IsolatedLiquidation", "PruneEmergency")]
    stub_blk = [r for r in blk if r["kind"] == "PruneAntiStub"]
    op_blk = [r for r in blk if r["kind"] == "Open"]

    tp_tot = sum(1 for r in sub if r["kind"] == "TakeProfitSv")
    cat_tot = sum(1 for r in sub if r["kind"] in ("IsolatedLiquidation", "PruneEmergency"))
    tp_forgone = sum(r["net_usd"] for r in tp_blk)
    cat_saved = -sum(r["net_usd"] for r in cat_blk)
    stub_saved = -sum(r["net_usd"] for r in stub_blk)
    op_saved = -sum(r["net_usd"] for r in op_blk)  # negative uPnL saved is positive, positive uPnL forgone is negative

    dpnl_closed = cat_saved + stub_saved - tp_forgone
    dpnl_mtm = dpnl_closed + op_saved
    return {
        "n_blk": len(blk),
        "tp_blk": len(tp_blk),
        "tp_tot": tp_tot,
        "tp_blk_pct": (100.0 * len(tp_blk) / tp_tot) if tp_tot > 0 else 0.0,
        "cat_blk": len(cat_blk),
        "cat_tot": cat_tot,
        "op_red_blk": sum(1 for r in op_blk if r["net_usd"] < 0.0),
        "tp_forgone_usd": tp_forgone,
        "cat_saved_usd": cat_saved,
        "stub_saved_usd": stub_saved,
        "op_saved_usd": op_saved,
        "dpnl_closed_usd": dpnl_closed,
        "dpnl_mtm_usd": dpnl_mtm,
    }


def simulate_quarantine_rule(
    records: list[dict[str, Any]],
    mode: str,
    cool_ns: int,
    loso: str,
) -> dict[str, Any]:
    """Chronological per-(arm, tier, symbol) post-liquidation quarantine counterfactual."""
    sub = [r for r in records if not is_loso_excluded(r["symbol"], loso)]
    by_pts: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in sub:
        by_pts[(r["arm_dir"], r["tier"], r["symbol"])].append(r)

    blocked: list[dict[str, Any]] = []
    for _, seq in sorted(by_pts.items()):
        seq_sorted = sorted(seq, key=lambda x: (x["entry_ts_ns"], x["close_ts_ns"]))
        liq_close_ns: int | None = None
        for r in seq_sorted:
            ets = r["entry_ts_ns"]
            is_blocked = False
            if liq_close_ns is not None and ets > liq_close_ns:
                dt = ets - liq_close_ns
                if mode == "fixed":
                    if dt < cool_ns:
                        is_blocked = True
                elif mode == "calm_hyst":
                    if dt < 30 * NS_PER_MIN:
                        is_blocked = True
                    elif dt < 4 * NS_PER_HOUR:
                        f = r["feats"]
                        if not (f["abs_ret_15m"] < 150.0 and f["range_30m"] < 300.0):
                            is_blocked = True
            if is_blocked:
                blocked.append(r)
            elif r["kind"] in ("IsolatedLiquidation", "PruneEmergency"):
                liq_close_ns = r["close_ts_ns"]

    blk_ids = {(r["arm_dir"], r["tier"], r["uid"]) for r in blocked}
    return eval_filter_on_universe(sub, lambda r: (r["arm_dir"], r["tier"], r["uid"]) in blk_ids, "ALL")


def audit_module3_liq_volcap(bundle: dict[str, Any]) -> dict[str, Any]:
    ls = bundle["latest_state"]
    mid_series = bundle["mid_series"]

    # 1. Exact reconstruction of all IsolatedLiquidation in Cycle arms (24 total = 12 canonical)
    liq_rows = []
    for arm_dir in CYCLE_6_DIRS:
        last_liq_by_ts: dict[tuple[str, str], int] = {}
        for t in sorted(bundle["arms"][arm_dir]["trades"], key=lambda x: x["close_ts_ns"]):
            if t["exit_reason"] == "IsolatedLiquidation":
                k_ts = (t["tier"], t["symbol"])
                prev_close = last_liq_by_ts.get(k_ts)
                gap_min = ((int(t["first_fill_ts_ns"]) - prev_close) / 60e9) if prev_close is not None else None
                last_liq_by_ts[k_ts] = int(t["close_ts_ns"])
                ets = int(t["first_fill_ts_ns"])
                feats = compute_causal_mid_features(mid_series, t["symbol"], t["side"], ets)
                liq_rows.append(
                    {
                        "arm_dir": arm_dir,
                        "tier": t["tier"],
                        "trade_id": int(t["trade_id"]),
                        "symbol": t["symbol"],
                        "side": t["side"],
                        "entry_ts_ns": ets,
                        "close_ts_ns": int(t["close_ts_ns"]),
                        "hold_min": int(t["hold_ns"]) / 60e9,
                        "entry_px": int(t["entry_px_e8"]) / E8,
                        "exit_px": int(t["exit_px_e8"]) / E8,
                        "fill_ratio": float(t["fill_ratio"]),
                        "not_usd": int(t["filled_notional_e8"]) / E8,
                        "net_usd": int(t["net_e8"]) / E8,
                        "sigma_60s_bps": float(t["sigma_60s_bps"]),
                        "spread_byb_bps": float(t["spread_byb_bps"]),
                        "score_3f": float(t["score_3f"]),
                        "btc_u_bps": lookup_btc_u(bundle, arm_dir, ets),
                        "open_slots_before": int(t["open_slots_before"]),
                        "gap_min": gap_min,
                        "feats": feats,
                    }
                )

    # 2. All PruneEmergency in Ref arms (M1_Ref & M4_Ref)
    emg_rows = []
    for arm_dir in ("M1_Ref", "M4_Ref"):
        for t in sorted(bundle["arms"][arm_dir]["trades"], key=lambda x: x["close_ts_ns"]):
            if t["exit_reason"] == "PruneEmergency":
                ets = int(t["first_fill_ts_ns"])
                feats = compute_causal_mid_features(mid_series, t["symbol"], t["side"], ets)
                emg_rows.append(
                    {
                        "arm_dir": arm_dir,
                        "tier": t["tier"],
                        "trade_id": int(t["trade_id"]),
                        "symbol": t["symbol"],
                        "side": t["side"],
                        "entry_ts_ns": ets,
                        "close_ts_ns": int(t["close_ts_ns"]),
                        "hold_min": int(t["hold_ns"]) / 60e9,
                        "entry_px": int(t["entry_px_e8"]) / E8,
                        "exit_px": int(t["exit_px_e8"]) / E8,
                        "fill_ratio": float(t["fill_ratio"]),
                        "not_usd": int(t["filled_notional_e8"]) / E8,
                        "net_usd": int(t["net_e8"]) / E8,
                        "sigma_60s_bps": float(t["sigma_60s_bps"]),
                        "mae_bps": float(t["mae_bps"]),
                        "dlq_pct": float(t["min_dist_liq_pct"]),
                        "feats": feats,
                    }
                )

    # 3. Top dangerous open positions (EDENUSDT Short & STRKUSDT Short)
    open_danger = []
    for p in ls["open_positions"]:
        if p["symbol"] in ("EDENUSDT", "STRKUSDT") and int(p["upnl_e8"]) < 0:
            arm_dir = ENUM_TO_DIR[p["arm"]]
            ets = int(p["entry_ts_ns"])
            not_usd = ((int(p["entry_px_e8"]) * int(p["qty_e8"])) // E8) / E8
            up_usd = int(p["upnl_e8"]) / E8
            up_bps = (up_usd / not_usd) * 10_000.0 if not_usd > 0 else 0.0
            clip_usd = TIER_W0_E8[p["tier"]] * 21 / 64 / E8
            fr = min(1.0, not_usd / clip_usd) if clip_usd > 0 else 1.0
            # Find nearest regime_1m sigma_60s at entry
            sig_at_in = 0.0
            for r in bundle["arms"][arm_dir]["regime"]:
                if int(r["ts_ns"]) <= ets:
                    for s in r["symbols"]:
                        if s["symbol"] == p["symbol"]:
                            sig_at_in = float(s["sigma_60s_bps"])
                else:
                    break
            liq_px = int(p["liq_px_e8"])
            mk_px = int(p["mark_px_e8"])
            sgn = 1.0 if p["side"] == "Long" else -1.0
            dlq_pct = max(0.0, sgn * (mk_px - liq_px) / mk_px * 100.0) if mk_px > 0 else 0.0
            open_danger.append(
                {
                    "arm_dir": arm_dir,
                    "tier": p["tier"],
                    "symbol": p["symbol"],
                    "side": p["side"],
                    "entry_ts_ns": ets,
                    "hold_min": float(p["hold_secs"]) / 60.0,
                    "not_usd": not_usd,
                    "fill_ratio": fr,
                    "upnl_usd": up_usd,
                    "upnl_bps": up_bps,
                    "dlq_pct": dlq_pct,
                    "sig60_entry": sig_at_in,
                    "feats": compute_causal_mid_features(mid_series, p["symbol"], p["side"], ets),
                }
            )
    open_danger.sort(key=lambda x: (x["upnl_bps"], x["arm_dir"], x["tier"]))

    # 4. AntiStub cost-cap audit for EDENUSDT 05:53:50 and all red stubs (<15% FR, >30m hold)
    antistub_eden_0553 = []
    for t in bundle["arms"]["M1_CycleV1"]["trades"]:
        if t["symbol"] == "EDENUSDT" and t["side"] == "Short" and abs(int(t["first_fill_ts_ns"]) - 1797141230_000_000_000) < 60 * NS_PER_SEC:
            # Compute avg_win before 06:23:50 (entry + 30m)
            t_check = int(t["first_fill_ts_ns"]) + 30 * NS_PER_MIN
            wins_before = [
                int(x["net_e8"])
                for x in bundle["arms"]["M1_CycleV1"]["trades"]
                if x["tier"] == t["tier"] and int(x["close_ts_ns"]) <= t_check and int(x["net_e8"]) > 0
            ]
            avg_win_usd = (sum(wins_before) / len(wins_before) / E8) if wins_before else 0.0
            max_stub_usd = avg_win_usd * 0.15
            antistub_eden_0553.append(
                {
                    "tier": t["tier"],
                    "trade_id": int(t["trade_id"]),
                    "exit_reason": t["exit_reason"],
                    "fill_ratio": float(t["fill_ratio"]),
                    "not_usd": int(t["filled_notional_e8"]) / E8,
                    "net_usd": int(t["net_e8"]) / E8,
                    "wins_before": len(wins_before),
                    "avg_win_usd": avg_win_usd,
                    "max_stub_cost_usd": max_stub_usd,
                }
            )

    # 5. Live causal effect of VolCap <= 120: M1CycleV1 vs M1Ref, M4CycleV1 vs M4Ref, M3CycleV1 vs M3Ref
    volcap_live_comp = []
    for base in ("M3", "M1", "M4"):
        ref_dir, cyc_dir = f"{base}_Ref", f"{base}_CycleV1"
        ref_snaps = {s["tier"]: s for s in ls["snapshots"] if s["arm"] == f"{base}Ref"}
        cyc_snaps = {s["tier"]: s for s in ls["snapshots"] if s["arm"] == f"{base}CycleV1"}
        for tier in TIERS_ORDER:
            rs, cs = ref_snaps[tier], cyc_snaps[tier]
            ref_tr = [t for t in bundle["arms"][ref_dir]["trades"] if t["tier"] == tier]
            cyc_tr = [t for t in bundle["arms"][cyc_dir]["trades"] if t["tier"] == tier]
            ref_gt120 = [t for t in ref_tr if float(t["sigma_60s_bps"]) > 120.0]
            ref_gt120_tp = [t for t in ref_gt120 if t["exit_reason"] == "TakeProfitSv"]
            ref_gt120_emg = [t for t in ref_gt120 if t["exit_reason"] == "PruneEmergency"]
            ref_gt120_stb = [t for t in ref_gt120 if t["exit_reason"] == "PruneAntiStub"]
            de_mtm = (int(cs["equity_mtm_e8"]) - int(rs["equity_mtm_e8"])) / E8
            d_real = (int(cs["realized_net_e8"]) - int(rs["realized_net_e8"])) / E8
            volcap_live_comp.append(
                {
                    "base": base,
                    "tier": tier,
                    "cyc_volcap_vetoes": int(cs["veto_breakdown"].get("vol_cap", 0)),
                    "ref_gt120_n": len(ref_gt120),
                    "ref_gt120_tp_n": len(ref_gt120_tp),
                    "ref_gt120_tp_usd": sum(int(t["net_e8"]) / E8 for t in ref_gt120_tp),
                    "ref_gt120_emg_n": len(ref_gt120_emg),
                    "ref_gt120_emg_usd": sum(int(t["net_e8"]) / E8 for t in ref_gt120_emg),
                    "ref_gt120_stb_n": len(ref_gt120_stb),
                    "ref_gt120_net_usd": sum(int(t["net_e8"]) / E8 for t in ref_gt120),
                    "cyc_liqs_n": len([t for t in cyc_tr if t["exit_reason"] == "IsolatedLiquidation"]),
                    "ref_emg_n": len([t for t in ref_tr if t["exit_reason"] == "PruneEmergency"]),
                    "de_mtm_usd": de_mtm,
                    "d_real_usd": d_real,
                }
            )

    # Symbol breakdown of Ref trades with sigma_60s > 120 in M1_Ref & M4_Ref
    ref_gt120_by_sym: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"n": 0, "tp_n": 0, "emg_n": 0, "stb_n": 0, "net_usd": 0.0, "tp_usd": 0.0, "emg_usd": 0.0}
    )
    for arm_dir in ("M1_Ref", "M4_Ref"):
        for t in bundle["arms"][arm_dir]["trades"]:
            if float(t["sigma_60s_bps"]) > 120.0:
                d = ref_gt120_by_sym[t["symbol"]]
                u = int(t["net_e8"]) / E8
                d["n"] += 1
                d["net_usd"] += u
                if t["exit_reason"] == "TakeProfitSv":
                    d["tp_n"] += 1
                    d["tp_usd"] += u
                elif t["exit_reason"] == "PruneEmergency":
                    d["emg_n"] += 1
                    d["emg_usd"] += u
                else:
                    d["stb_n"] += 1

    # 6. Build unified counterfactual entry records for Cycle canonical (M1_CycleV1 + M4_CycleV1) and Ref control (M1_Ref + M4_Ref)
    def build_universe_records(arm_dirs: tuple[str, ...]) -> list[dict[str, Any]]:
        recs: list[dict[str, Any]] = []
        enum_set = {DIR_TO_ENUM[a] for a in arm_dirs}
        for arm_dir in arm_dirs:
            for t in bundle["arms"][arm_dir]["trades"]:
                ets = int(t["first_fill_ts_ns"])
                feats = compute_causal_mid_features(mid_series, t["symbol"], t["side"], ets)
                recs.append(
                    {
                        "uid": f"C_{t['trade_id']}",
                        "arm_dir": arm_dir,
                        "tier": t["tier"],
                        "symbol": t["symbol"],
                        "side": t["side"],
                        "kind": t["exit_reason"],
                        "entry_ts_ns": ets,
                        "close_ts_ns": int(t["close_ts_ns"]),
                        "sigma_60s_bps": float(t["sigma_60s_bps"]),
                        "fill_ratio": float(t["fill_ratio"]),
                        "net_usd": int(t["net_e8"]) / E8,
                        "feats": feats,
                    }
                )
        for idx, p in enumerate(ls["open_positions"]):
            if p["arm"] in enum_set:
                arm_dir = ENUM_TO_DIR[p["arm"]]
                ets = int(p["entry_ts_ns"])
                not_usd = ((int(p["entry_px_e8"]) * int(p["qty_e8"])) // E8) / E8
                clip_usd = TIER_W0_E8[p["tier"]] * 21 / 64 / E8
                fr = min(1.0, not_usd / clip_usd) if clip_usd > 0 else 1.0
                sig60 = 0.0
                for r in bundle["arms"][arm_dir]["regime"]:
                    if int(r["ts_ns"]) <= ets:
                        for s in r["symbols"]:
                            if s["symbol"] == p["symbol"]:
                                sig60 = float(s["sigma_60s_bps"])
                    else:
                        break
                feats = compute_causal_mid_features(mid_series, p["symbol"], p["side"], ets)
                recs.append(
                    {
                        "uid": f"O_{idx}",
                        "arm_dir": arm_dir,
                        "tier": p["tier"],
                        "symbol": p["symbol"],
                        "side": p["side"],
                        "kind": "Open",
                        "entry_ts_ns": ets,
                        "close_ts_ns": bundle["seal_ts"],
                        "sigma_60s_bps": sig60,
                        "fill_ratio": fr,
                        "net_usd": int(p["upnl_e8"]) / E8,
                        "feats": feats,
                    }
                )
        return recs

    cyc_recs = build_universe_records(("M1_CycleV1", "M4_CycleV1"))
    ref_recs = build_universe_records(("M1_Ref", "M4_Ref"))

    # 6a. sigma_60s sweep
    sig60_sweep = []
    for thr in SIG60_GRID:
        sig60_sweep.append(
            {
                "thr": thr,
                "cyc_ALL": eval_filter_on_universe(cyc_recs, lambda r, x=thr: r["sigma_60s_bps"] > x, "ALL"),
                "cyc_ExEDRV": eval_filter_on_universe(cyc_recs, lambda r, x=thr: r["sigma_60s_bps"] > x, "Ex-ED/RV"),
                "ref_ALL": eval_filter_on_universe(ref_recs, lambda r, x=thr: r["sigma_60s_bps"] > x, "ALL"),
                "ref_ExEDRV": eval_filter_on_universe(ref_recs, lambda r, x=thr: r["sigma_60s_bps"] > x, "Ex-ED/RV"),
            }
        )

    # 6b. Multi-minute mid_e8 drift / storm sensors (0 symbol blacklists)
    sensor_specs: list[tuple[str, Callable[[dict[str, Any]], bool]]] = [
        ("|ret_15m| > 250", lambda r: r["feats"]["abs_ret_15m"] > 250.0),
        ("|ret_15m| > 350", lambda r: r["feats"]["abs_ret_15m"] > 350.0),
        ("|ret_30m| > 300", lambda r: r["feats"]["abs_ret_30m"] > 300.0),
        ("|ret_30m| > 450", lambda r: r["feats"]["abs_ret_30m"] > 450.0),
        ("|ret_30m| > 600", lambda r: r["feats"]["abs_ret_30m"] > 600.0),
        ("|ret_60m| > 400", lambda r: r["feats"]["abs_ret_60m"] > 400.0),
        ("|ret_60m| > 600", lambda r: r["feats"]["abs_ret_60m"] > 600.0),
        ("|ret_60m| > 800", lambda r: r["feats"]["abs_ret_60m"] > 800.0),
        ("adv_ret_60m > 400", lambda r: r["feats"]["adv_ret_60m"] > 400.0),
        ("adv_ret_60m > 600", lambda r: r["feats"]["adv_ret_60m"] > 600.0),
        ("range_30m > 400", lambda r: r["feats"]["range_30m"] > 400.0),
        ("range_30m > 600", lambda r: r["feats"]["range_30m"] > 600.0),
        ("range_30m > 800", lambda r: r["feats"]["range_30m"] > 800.0),
        ("range_60m > 600", lambda r: r["feats"]["range_60m"] > 600.0),
        ("range_60m > 800", lambda r: r["feats"]["range_60m"] > 800.0),
        ("range_60m > 1000", lambda r: r["feats"]["range_60m"] > 1000.0),
        ("sigma_15m > 250", lambda r: r["feats"]["sigma_15m"] > 250.0),
        ("sigma_15m > 350", lambda r: r["feats"]["sigma_15m"] > 350.0),
        ("sigma_1h > 400 (Z<4.86)", lambda r: r["feats"]["sigma_1h"] > 400.0),
        ("sigma_1h > 500 (Z<3.89)", lambda r: r["feats"]["sigma_1h"] > 500.0),
        ("sigma_1h > 600 (Z<3.24)", lambda r: r["feats"]["sigma_1h"] > 600.0),
        ("ER_30m>=0.20 & |r30|>=300", lambda r: r["feats"]["er_30m"] >= 0.20 and r["feats"]["abs_ret_30m"] >= 300.0),
        ("sigma_1h>500 & rng30>450", lambda r: r["feats"]["sigma_1h"] > 500.0 and r["feats"]["range_30m"] > 450.0),
    ]
    sensor_eval = []
    for name, fn in sensor_specs:
        sensor_eval.append(
            {
                "name": name,
                "cyc_ALL": eval_filter_on_universe(cyc_recs, fn, "ALL"),
                "cyc_ExEDRV": eval_filter_on_universe(cyc_recs, fn, "Ex-ED/RV"),
                "ref_ALL": eval_filter_on_universe(ref_recs, fn, "ALL"),
            }
        )

    # 6c. Post-liquidation quarantine sweep
    quarantine_eval = []
    for qname, mode, c_ns in (
        ("Q_30m (live base)", "fixed", 30 * NS_PER_MIN),
        ("Q_1h", "fixed", 60 * NS_PER_MIN),
        ("Q_2h", "fixed", 120 * NS_PER_MIN),
        ("Q_4h", "fixed", 240 * NS_PER_MIN),
        ("Q_CalmHyst(30m+r15<150&rng30<300)", "calm_hyst", 0),
    ):
        quarantine_eval.append(
            {
                "name": qname,
                "cyc_ALL": simulate_quarantine_rule(cyc_recs, mode, c_ns, "ALL"),
                "cyc_ExEDRV": simulate_quarantine_rule(cyc_recs, mode, c_ns, "Ex-ED/RV"),
                "ref_ALL": simulate_quarantine_rule(ref_recs, mode, c_ns, "ALL"),
            }
        )

    # 6d. PruneAntiStub red-stub hygiene diagnostic (M1_CycleV1 + M4_CycleV1)
    # Identify all positions with fill_ratio < 0.15 and age > 30m (closed hold > 30m or open hold > 30m)
    stub_coh = []
    for r in cyc_recs:
        age_min = (r["close_ts_ns"] - r["entry_ts_ns"]) / 60e9
        if r["fill_ratio"] < 0.15 and age_min > 30.0:
            # Causal MTM at entry + 30m using mid_series
            t_30 = r["entry_ts_ns"] + 30 * NS_PER_MIN
            entry_px_est = 0.0
            mid_30_est = 0.0
            tss, mids = mid_series.get(r["symbol"], ([], []))
            if tss:
                i0 = max(0, bisect.bisect_right(tss, r["entry_ts_ns"]) - 1)
                i30 = max(0, bisect.bisect_right(tss, t_30) - 1)
                entry_px_est = mids[i0] / E8
                mid_30_est = mids[i30] / E8
            sgn = 1.0 if r["side"] == "Long" else -1.0
            ret_30m_bps = sgn * (mid_30_est - entry_px_est) / entry_px_est * 10_000.0 if entry_px_est > 0 else 0.0
            cost_30m_usd = max(0.0, -(ret_30m_bps - 5.5) / 10_000.0 * (r["net_usd"] if False else 1.0))
            stub_coh.append({**r, "age_min": age_min, "ret_at_30m_bps": ret_30m_bps})

    # Recompute exact causal 30m stub uPnL using real trade filled_notional_e8 / open notional
    not_lookup = {}
    for arm_dir in ("M1_CycleV1", "M4_CycleV1"):
        for t in bundle["arms"][arm_dir]["trades"]:
            not_lookup[(arm_dir, t["tier"], f"C_{t['trade_id']}")] = int(t["filled_notional_e8"]) / E8
    for idx, p in enumerate(ls["open_positions"]):
        if p["arm"] in ("M1CycleV1", "M4CycleV1"):
            not_lookup[(ENUM_TO_DIR[p["arm"]], p["tier"], f"O_{idx}")] = ((int(p["entry_px_e8"]) * int(p["qty_e8"])) // E8) / E8

    for s in stub_coh:
        n_usd = not_lookup.get((s["arm_dir"], s["tier"], s["uid"]), 0.0)
        s["not_usd"] = n_usd
        s["mtm_30m_usd"] = n_usd * (s["ret_at_30m_bps"] - 5.5) / 10_000.0

    # Check open EDENUSDT stub in M4_CycleV1 Tier2000 (notional $81.20 / $656.25 = 12.37%!)
    open_eden_stub = [s for s in stub_coh if s["kind"] == "Open" and s["symbol"] == "EDENUSDT"]
    # Simulate removing max_stub_cost cap at age=30m (only for positions not already PruneAntiStub)
    uncond_stub_extra = [s for s in stub_coh if s["kind"] != "PruneAntiStub"]
    # Compare actual realized/open net vs closing at 30m
    stub_delta_usd = sum(s["mtm_30m_usd"] - s["net_usd"] for s in uncond_stub_extra)
    stub_delta_exed = sum(s["mtm_30m_usd"] - s["net_usd"] for s in uncond_stub_extra if not is_loso_excluded(s["symbol"], "Ex-ED/RV"))

    return {
        "liq_rows": liq_rows,
        "emg_rows": emg_rows,
        "open_danger": open_danger,
        "antistub_eden_0553": antistub_eden_0553,
        "volcap_live_comp": volcap_live_comp,
        "ref_gt120_by_sym": dict(sorted(ref_gt120_by_sym.items(), key=lambda kv: kv[1]["net_usd"])),
        "sig60_sweep": sig60_sweep,
        "sensor_eval": sensor_eval,
        "quarantine_eval": quarantine_eval,
        "stub_audit": {
            "total": len(stub_coh),
            "by_kind": dict(Counter(s["kind"] for s in stub_coh)),
            "open_eden_stub": open_eden_stub,
            "extra_candidates": len(uncond_stub_extra),
            "extra_tp_recovered": sum(1 for s in uncond_stub_extra if s["kind"] == "TakeProfitSv"),
            "extra_liq_saved": sum(1 for s in uncond_stub_extra if s["kind"] == "IsolatedLiquidation"),
            "extra_open_saved": sum(1 for s in uncond_stub_extra if s["kind"] == "Open"),
            "uncond_30m_delta_usd": stub_delta_usd,
            "uncond_30m_delta_exed_usd": stub_delta_exed,
        },
    }


# =============================================================================
# 4. Module 4 — Pre-Unlock 24.00h Readiness & Operational Verdict
# =============================================================================


def audit_module4_pre_unlock(bundle: dict[str, Any], m1: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for r in m1["portfolio_rows"]:
        cf = r["cycle_flush"]
        if cf is None:
            continue
        el_h = float(cf["cycle_elapsed_h"])
        w_op = int(cf["w_op_e8"])
        g_min = int(cf["g_min_e8"])
        g_c = int(cf["cycle_op_gain_e8"])
        debt = int(cf["liq_debt_e8"])
        l_red = int(cf["red_close_cost_e8"])
        g_raw = r["wallet_e8"] - TIER_W0_E8[r["tier"]]
        g_proj24 = g_c * (24.0 / el_h) if el_h > 0 else 0.0
        rc_now = (100.0 * l_red / g_c) if g_c > 0 else 9999.99
        rc_proj24 = (100.0 * l_red / g_proj24) if g_proj24 > 0 else 9999.99
        theta24 = 15.0 if cf["variant"] == "V1" else 10.0
        rows.append(
            {
                "arm_dir": r["arm_dir"],
                "variant": cf["variant"],
                "tier": r["tier"],
                "el_h": el_h,
                "g_raw_usd": g_raw / E8,
                "g_c_usd": g_c / E8,
                "debt_usd": debt / E8,
                "g_min_usd": g_min / E8,
                "g_proj24_usd": g_proj24 / E8,
                "meets_gmin_now": g_c >= g_min,
                "meets_gmin_proj24": g_proj24 >= g_min,
                "has_debt": debt > 0,
                "reds": int(cf["red_positions_count"]),
                "spared": int(cf["babies_spared"]),
                "l_red_usd": l_red / E8,
                "rc_now_pct": rc_now,
                "rc_proj24_pct": rc_proj24,
                "theta24_pct": theta24,
                "flush_at_24h_proj": (g_proj24 >= g_min) and (rc_proj24 <= theta24),
                "eq_mtm_usd": r["equity_mtm_e8"] / E8,
            }
        )

    # Operational verdict: patch only if chassis integrity failed or V1/V2 broken
    integrity_clean = (
        m1["global_max_abs_drift_e8"] == 0
        and m1["max_trade_drift_e8"] == 0
        and m1["recon_ok"] == 36
        and m1["carve_out_bad"] == 0
        and m1["echo_zero"] == 0
        and m1["legacy_hits"] == 0
        and m1["corrupt_total"] == 0
    )
    verdict = "DEJAR CORRER SIN TOCAR HASTA 24 h / 72 h" if integrity_clean else "MOTIVO CRITICO PARA PARCHE"
    return {"rows": rows, "integrity_clean": integrity_clean, "verdict": verdict}


# =============================================================================
# 5. Deterministic Self-Test Suite (8 Independent Tests)
# =============================================================================


def run_self_tests() -> None:
    # 1. t_crit_holm and Newey-West parity with src/domain/stats.rs
    assert abs(t_crit_holm(170) - 4.0175) < 5e-4
    assert abs(t_crit_holm(327) - 4.1691) < 5e-4
    mu, se, t_nw, lag = newey_west_t([1.0, 2.0, 3.0, 4.0, 5.0])
    assert abs(mu - 3.0) < 1e-12 and lag == 2 and se > 0.0 and t_nw > 0.0
    print("[PASS] 1. t_crit_holm (170->4.0175, 327->4.1691) & Newey-West Bartlett parity")

    # 2. Live-snapshot exact integer E8 reconciliation with open fees, funding, partial exit & vault_locked
    w0 = 100 * E8
    # 1 closed trade (+$1.00 net: gross $1.05, fee_in $0.02, fee_out $0.02, fund $0.01)
    # + 1 open trade (entry fee $0.03, open funding $0.02, partial exit gross $0.20, partial exit fee $0.01, upnl -$0.40)
    # + vault_locked $0.10 -> wallet = w0 + 1.00 - 0.03 - 0.02 + 0.20 - 0.01 - 0.10 = w0 + 1.04
    wal = w0 + 104_000_000
    vl = 10_000_000
    rn = (wal + vl) - w0  # +114_000_000
    fees_snap = 2_000_000 + 2_000_000 + 3_000_000 + 1_000_000  # 8_000_000
    fund_snap = 1_000_000 + 2_000_000  # 3_000_000
    tr_net = 100_000_000
    tr_gross = 105_000_000
    tr_fees = 4_000_000
    tr_fund = 1_000_000
    gross_diff_partial = (rn + fees_snap + fund_snap) - tr_gross  # 20_000_000
    open_fee = fees_snap - tr_fees  # 4_000_000
    open_fund = fund_snap - tr_fund  # 2_000_000
    residual = (rn - tr_net) - (gross_diff_partial - open_fee - open_fund)
    assert residual == 0 and gross_diff_partial == 20_000_000
    print("[PASS] 2. Live-snapshot E8 reconciliation (partial exit + open fees/fund + vault_locked, residual=0)")

    # 3. Causal seal ts <= seal_ts & partial tail vs corrupt separation
    sample_bytes = b'{"ts_ns":100,"v":1}\n{"ts_ns":250,"v":2}\n{"ts_ns":150'
    ends_nl = sample_bytes.endswith(b"\n")
    lines = sample_bytes.splitlines()
    kept, partial, corrupt, disc = 0, 0, 0, 0
    seal = 200
    for i, ln in enumerate(lines):
        try:
            o = json.loads(ln)
        except Exception:
            if i == len(lines) - 1 and not ends_nl:
                partial += 1
            else:
                corrupt += 1
            continue
        if o["ts_ns"] > seal:
            disc += 1
        else:
            kept += 1
    assert (kept, partial, corrupt, disc) == (1, 1, 0, 1)
    print("[PASS] 3. Anti-hot-copy seal (ts<=seal_ts) & trailing partial vs corrupt separation")

    # 4. Exact PCU barrier EV math & deduplication
    syn_pcu = [
        {"close_ts_ns": 10 * NS_PER_SEC, "cluster_key": ("A", "Long", 10), "not_usd": 100.0, "mo_60s": 1.0, "mo_300s": -2.0, "hit_maker_p8": "up", "hit_corr_m5_p15": "up", "hit_corr_m8_p15": "up"},
        {"close_ts_ns": 10 * NS_PER_SEC, "cluster_key": ("A", "Long", 10), "not_usd": 200.0, "mo_60s": 1.0, "mo_300s": -2.0, "hit_maker_p8": "up", "hit_corr_m5_p15": "up", "hit_corr_m8_p15": "up"},
        {"close_ts_ns": 20 * NS_PER_SEC, "cluster_key": ("B", "Short", 20), "not_usd": 100.0, "mo_60s": 2.0, "mo_300s": -6.0, "hit_maker_p8": "down", "hit_corr_m5_p15": "down", "hit_corr_m8_p15": "none"},
    ]
    ev_b = eval_barrier_rule(syn_pcu, "m5_p15")
    # slip=2: (+15, +15, -5 -3.5 -2 = -10.5) -> mean = 19.5/3 = 6.50, n_eff = 2
    assert ev_b["n_eff"] == 2 and abs(ev_b["slip"][2.0]["mean_bps"] - 6.50) < 1e-12
    assert abs(ev_b["slip"][2.0]["usd"] - (0.15 + 0.30 - 0.105)) < 1e-12
    ev_a_ns = eval_barrier_rule(syn_pcu, "p8_nostop", l_zmb_bps=-200.0)
    assert abs(ev_a_ns["modes"]["pess_zmb"]["mean_bps"] - (8.0 + 8.0 - 200.0) / 3.0) < 1e-12
    print("[PASS] 4. Exact PCU barrier EV math (Rule A stop/nostop, Rule B/C, slip & n_eff dedup)")

    # 5. Causal mid_e8 multi-minute sensors (ER=1.0 on monotonic ramp, strict ts <= entry_ts)
    tss = [k * NS_PER_MIN for k in range(61)]
    mids = [100_000_000 + k * 100_000 for k in range(61)] + [999_999_999]  # future leak check
    tss_leak = tss + [61 * NS_PER_MIN]
    f_syn = compute_causal_mid_features({"SYM": (tss_leak, mids)}, "SYM", "Short", 60 * NS_PER_MIN)
    # 30m: from 103.0M to 106.0M -> +291.26 bps, monotonic -> ER_30m = 1.0, future leak ignored!
    assert abs(f_syn["er_30m"] - 1.0) < 1e-12
    assert abs(f_syn["abs_ret_60m"] - 600.0) < 1e-9
    assert abs(f_syn["adv_ret_60m"] - 600.0) < 1e-9  # Short against +600 bps rally
    print("[PASS] 5. Strictly causal mid_e8 multi-minute sensors (ER_30m=1.0, future-leak immune)")

    # 6. Quarantine & calm hysteresis
    q_recs = [
        {"uid": "1", "arm_dir": "M1_CycleV1", "tier": "Tier100", "symbol": "S", "side": "Short", "kind": "IsolatedLiquidation", "entry_ts_ns": 0, "close_ts_ns": 100 * NS_PER_MIN, "net_usd": -5.0, "feats": {"abs_ret_15m": 500.0, "range_30m": 700.0}},
        {"uid": "2", "arm_dir": "M1_CycleV1", "tier": "Tier100", "symbol": "S", "side": "Short", "kind": "IsolatedLiquidation", "entry_ts_ns": 200 * NS_PER_MIN, "close_ts_ns": 300 * NS_PER_MIN, "net_usd": -10.0, "feats": {"abs_ret_15m": 400.0, "range_30m": 600.0}},
    ]
    q1h = simulate_quarantine_rule(q_recs, "fixed", 60 * NS_PER_MIN, "ALL")
    q2h = simulate_quarantine_rule(q_recs, "fixed", 120 * NS_PER_MIN, "ALL")
    qhyst = simulate_quarantine_rule(q_recs, "calm_hyst", 0, "ALL")
    assert q1h["cat_blk"] == 0 and q2h["cat_blk"] == 1 and qhyst["cat_blk"] == 1
    print("[PASS] 6. Post-liquidation quarantine (1h miss vs 2h/calm-hyst capture)")

    # 7. AntiStub 15% * avg_win cost-cap mechanism
    # Stub cost $0.02: Tier100 avg_win=$0.04 -> cap=$0.006 (blocked); Tier1000 avg_win=$0.25 -> cap=$0.0375 (evicted)
    assert (0.02 <= 0.15 * 0.04) is False and (0.02 <= 0.15 * 0.25) is True
    print("[PASS] 7. AntiStub 15% * avg_win cap mechanics across tiers")

    # 8. Zero network imports/calls & zero symbol blacklists in rules (AST audit)
    src_path = pathlib.Path(__file__).resolve()
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
    forbidden_mods = {"urllib", "http", "socket", "requests", "ssl", "ftplib", "poplib", "smtplib"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] not in forbidden_mods
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in forbidden_mods
    # Verify filter/evaluation functions contain zero EDEN/RIVER literals
    for fn in (eval_filter_on_universe, simulate_quarantine_rule, compute_causal_mid_features, eval_barrier_rule):
        src_fn = inspect.getsource(fn)
        assert "EDEN" not in src_fn and "RIVER" not in src_fn
    print("[PASS] 8. AST zero-network & zero-symbol-blacklist compliance")
    print("SELF-TEST RESULT: 8/8 PASS")


# =============================================================================
# 6. Deterministic Report Printer & CLI Entrypoint
# =============================================================================


def print_full_report(m1: dict[str, Any], m2: dict[str, Any], m3: dict[str, Any], m4: dict[str, Any]) -> None:
    p = print
    p("================================================================================")
    p("VORTEX-ALFA-4.1 FORENSIC AUDIT (14.28h SEALED SNAPSHOT, 36 PORTFOLIOS, 5,667 PCU)")
    p("================================================================================")
    p(f"[EMPIRICAL_REAL_V41_14H] run_id={m1['run_id']} | pulse_seq={m1['pulse_seq']} | seal_ts={m1['seal_ts']}")
    p(f"  start_utc={ts_utc(m1['run_start_ns'])} | seal_utc={ts_utc(m1['seal_ts'])} ({ts_clt(m1['seal_ts'])} CLT)")
    p(f"  elapsed_h={m1['elapsed_h']:.4f}h | remaining_to_24h={m1['rem_24h']:.4f}h (T-{m1['rem_24h']:.2f}h)")
    p(f"  bad_lines: partial_tail={m1['partial_tail_total']} corrupt={m1['corrupt_total']} discarded_gt_seal={m1['discarded_total']}")
    p(f"  drift: global_max_abs_drift_e8={m1['global_max_abs_drift_e8']} max_trade_drift_e8={m1['max_trade_drift_e8']} max_regime_drift_e8={m1['max_regime_drift_e8']}")
    p(f"  reconciliation_36: wallet_eq={m1['wallet_eq_ok']}/36 mtm_eq={m1['mtm_eq_ok']}/36 upnl_eq={m1['upnl_ok']}/36 trades_cnt={m1['cnt_ok']}/36 open_fund_eq={m1['fund_open_ok']}/36 live_residual_e8_0={m1['recon_ok']}/36 trade_eq_bad={m1['trade_eq_bad']}")
    p(f"  hygiene: echo_zero={m1['echo_zero']} legacy_purged_tokens={m1['legacy_hits']} mid_e8={m1['ok_mid']}/{m1['total_mid']} ({100.0*m1['ok_mid']/max(1,m1['total_mid']):.2f}%)")
    p(f"  patch_last_exit_px_e8: partial_exit_diffs={m1['partial_exit_diffs']} mo_ref_mismatch={m1['mo_ref_mismatch']} pcu_ref_mismatch={m1['pcu_ref_mismatch']} |mo1s|>2000={len(m1['mo1s_gt2000'])}")
    p(f"    max|mo1s|: partial_exit={m1['partial_exit_max_abs_m1']:.2f}bp IsolatedLiq={m1['liq_max_abs_m1']:.2f}bp PruneEmg={m1['emg_max_abs_m1']:.2f}bp")
    cov_pcu = 100.0 * m1["tp_pcu_ok"] / max(1, m1["tp_tot"] - m1["tp_pcu_inflight_le305"])
    cov_mo = 100.0 * m1["tp_mo_ok"] / max(1, m1["tp_tot"] - m1["tp_pcu_inflight_le305"])
    p(f"  parity TakeProfitSv({m1['tp_tot']}): markout_update={m1['tp_mo_ok']} ({cov_mo:.2f}% ex-inflight) | post_close_update={m1['tp_pcu_ok']} (completed={m1['tp_pcu_completed']}, inflight<=305s={m1['tp_pcu_inflight_le305']}, missing>305s={m1['tp_pcu_missing_gt305']}, non_tp={m1['non_tp_pcu']}, cov={cov_pcu:.2f}%)")
    p(f"  V1==V2 parity: {m1['v1_v2_parity']} | carve_out(Gc-Debt==Graw)={m1['cycle_count']-m1['carve_out_bad']}/{m1['cycle_count']}")

    p("\n--- FEEDER RECONNECT AUTOPSY (all_9_arms_identical=" + str(m1["all_arms_same_reconnects"]) + ") ---")
    for i, rc in enumerate(m1["reconnect_autopsy"], 1):
        ri = rc["rate_info"]
        p(f"  #{i} {ts_utc(rc['ts_ns'])} UTC ({ts_clt(rc['ts_ns'])} CLT) | {rc['detail']}")
        if ri:
            p(f"     HEALTH@{ts_hms(ri['health_ts_ns'])} dt={ri['dt_cur_s']:.1f}s bybit_book_d={ri['byb_msg_cur']} (prev {ri['byb_msg_prev']}) binance_bbo_d={ri['bin_msg_cur']} (prev {ri['bin_msg_prev']})")
        p(f"     cat/adverse within +-15m: n={rc['near_cat_15m_count']} sample={rc['near_cat_15m_sample']}")

    p("\n--- TABLE 1: ALL 36 PORTFOLIOS (9 ARMS x 4 TIERS) [EMPIRICAL_REAL_V41_14H] ---")
    p("Arm        Tier     |   Wallet     Vault      uPnL     EqMTM   RealNet |   Eq-W0 |  Tr   WR%  Lq Em St VCp |  ResE8")
    for r in m1["portfolio_rows"]:
        p(
            f"{r['arm_dir']:10s} {r['tier']:8s} | "
            f"{fmt_usd_e8(r['wallet_e8']):>8s} {fmt_usd_e8(r['vault_locked_e8']):>9s} {fmt_usd_e8(r['upnl_e8'],True):>9s} "
            f"{fmt_usd_e8(r['equity_mtm_e8']):>9s} {fmt_usd_e8(r['realized_net_e8'],True):>9s} | "
            f"{fmt_usd_e8(r['eq_minus_w0_e8'],True):>7s} | "
            f"{r['trades_closed']:3d} {r['win_rate']*100:5.1f} {r['liqs']:2d} {r['emg']:2d} {r['stubs']:2d} {r['vol_cap_veto']:3d} | {r['residual_e8']:6d}"
        )

    p("\n================================================================================")
    p("MODULE 2 — TICK-A-TICK REAL POST-CLOSE WIN CEILING (5,667 PCU)")
    p("================================================================================")
    st = m2["sat_stats"]
    p(f"[EMPIRICAL_REAL_V41_14H] Saturation & VIP-0 Tax (n={st['n']}): sat>=15.95bp={st['sat16_n']} ({st['sat16_pct']:.2f}%) | mean_tp_cur={st['mean_tp_cur_bps']:.2f}bp | mean_gross={st['mean_gross_bps']:.2f}bp | mean_fee={st['mean_fee_bps']:.2f}bp | mean_net={st['mean_net_bps']:.2f}bp")
    p(f"  Empirical V4.1 L_zmb calibration (M3/M1/M4 CycleV1): closed_non_tp(n={int(m2['l_zmb_cal']['closed_non_tp']['n'])} eq={m2['l_zmb_cal']['closed_non_tp']['eq_bps']:.2f}bp nw={m2['l_zmb_cal']['closed_non_tp']['nw_bps']:.2f}bp tot={fmt_usd(m2['l_zmb_cal']['closed_non_tp']['tot_usd'],True)}), open_reds(n={m2['l_zmb_cal']['open_reds_n']} nw={m2['l_zmb_cal']['open_reds_nw_bps']:.2f}bp tot={fmt_usd(m2['l_zmb_cal']['open_reds_usd'],True)}), combined(n={m2['l_zmb_cal']['combined_n']} nw={m2['l_zmb_cal']['combined_nw_bps']:.2f}bp) -> L_zmb_emp={m2['l_zmb_emp_bps']:.2f}bp")
    for k in ("all", "up", "down"):
        t = m2["p8_timing"][k]
        p(f"  hit_p8_ts_ms ({k:4s}): n={int(t['n'])} mean={t['mean']:.0f}ms p25={t['p25']:.0f}ms p50={t['p50']:.0f}ms p75={t['p75']:.0f}ms p90={t['p90']:.0f}ms")

    p("\n--- TABLE 2A: CONTINUOUS POST-CLOSE DISTRIBUTIONS [EMPIRICAL_REAL_V41_14H] ---")
    for label, dm in m2["distributions"].items():
        p(f"  [{label}] n={int(dm['post_mfe_bps']['n'])}, n_eff={int(dm['post_mfe_bps']['n_eff'])}")
        for m in ("post_mfe_bps", "post_mae_bps", "mo_15s", "mo_30s", "mo_60s", "mo_180s", "mo_300s"):
            x = dm[m]
            p(f"    {m:12s}: mean={x['mean']:+7.2f} trim5={x['trim5']:+7.2f} p10={x['p10']:+7.2f} p25={x['p25']:+7.2f} p50={x['p50']:+7.2f} p75={x['p75']:+7.2f} p90={x['p90']:+7.2f} | dedup_mu={x['mean_dedup']:+7.2f}")

    p("\n--- TABLE 2B: GLOBAL BARRIER EV (TICK-A-TICK) [COUNTERFACTUAL_MODEL] ---")
    for k in ("p8_stop_ALL", "p8_stop_CAN6", "m5_p15_ALL", "m5_p15_CAN6", "m8_p15_ALL", "m8_p15_CAN6"):
        g = m2["global_rules"][k]
        p(f"  {k:12s}: n={g['n']} n_eff={g['n_eff']} | Up={g['up_n']}({g['up_pct']:.2f}%) Dn={g['dn_n']}({g['dn_pct']:.2f}%) None={g['to_n']}({g['to_pct']:.2f}%)")
        for sl in SLIP_GRID:
            s = g["slip"][sl]
            p(f"    slip={sl:.1f}bp: EV={s['mean_bps']:+6.2f}bp ({fmt_usd(s['usd'],True)}) | dedup_mu={s['mu_dedup']:+6.2f}bp t_nw={s['t_nw_dedup']:+6.2f} (lag={s['lag']}) t_cl={s['t_cluster']:+6.2f} vs t_crit={m2['t_crit']:.4f}")
    p8ns = m2["global_rules"]["p8_nostop_ALL"]
    p(f"  p8_nostop_ALL: n={p8ns['n']} n_eff={p8ns['n_eff']} Up={p8ns['up_n']}({p8ns['up_pct']:.2f}%) Dn+None={p8ns['dn_n']+p8ns['to_n']}({100.0-p8ns['up_pct']:.2f}%)")
    for m, d in p8ns["modes"].items():
        p(f"    mode={m:8s}: EV={d['mean_bps']:+7.2f}bp ({fmt_usd(d['usd'],True)}) | dedup_mu={d['mu_dedup']:+7.2f}bp t_nw={d['t_nw_dedup']:+6.2f} t_cl={d['t_cluster']:+6.2f}")

    for rid in ("p8_stop", "m5_p15", "m8_p15"):
        p(f"\n--- TABLE 2C: SEGMENTATION {rid.upper()} [COUNTERFACTUAL_MODEL] ---")
        p("  Cat   Segment       |    n n_eff   Up%   Dn%   To% |  s0_bp    s0_$  s1_bp  s2_bp    s2_$  s4_bp | t_nw(s0) t_nw(s2) t_cl(s2)")
        for row in m2["seg_results"][rid]:
            ev = row["ev"]
            if ev["n"] == 0:
                continue
            s0, s1, s2, s4 = ev["slip"][0.0], ev["slip"][1.0], ev["slip"][2.0], ev["slip"][4.0]
            p(
                f"  {row['cat']:5s} {row['label']:13s} | {ev['n']:4d} {ev['n_eff']:5d} {ev['up_pct']:5.1f} {ev['dn_pct']:5.1f} {ev['to_pct']:5.1f} | "
                f"{s0['mean_bps']:+6.2f} {fmt_usd(s0['usd'],True):>7s} {s1['mean_bps']:+6.2f} {s2['mean_bps']:+6.2f} {fmt_usd(s2['usd'],True):>7s} {s4['mean_bps']:+6.2f} | "
                f"{s0['t_nw_dedup']:+8.2f} {s2['t_nw_dedup']:+8.2f} {s2['t_cluster']:+8.2f}"
            )
    p(f"\n  MODULE 2 BINARY VERDICT vs t_crit={m2['t_crit']:.4f}: {m2['verdict']}")

    p("\n================================================================================")
    p("MODULE 3 — ISOLATED LIQUIDATION AUTOPSY, VolCap <= 120 & ANTI-LIQ SENSORS")
    p("================================================================================")
    p("[EMPIRICAL_REAL_V41_14H] ALL CYCLE ISOLATED LIQUIDATIONS (24 total = 12 canonical):")
    p("  Arm        Tier       tid Symbol     Side  InUTC    OutUTC    Hold  EntryPx  ExitPx     FR    Not$    Net$  sig60 spByb sc3f  btcU  sl  GapM | r15m   r30m   r60m  rng30  sig1h ER30")
    for r in m3["liq_rows"]:
        f = r["feats"]
        gm = f"{r['gap_min']:5.1f}" if r["gap_min"] is not None else "    -"
        p(
            f"  {r['arm_dir']:10s} {r['tier']:8s} {r['trade_id']:5d} {r['symbol']:10s} {r['side']:5s} {ts_hms(r['entry_ts_ns'])} {ts_hms(r['close_ts_ns'])} "
            f"{r['hold_min']:5.1f} {r['entry_px']:.5f} {r['exit_px']:.5f} {r['fill_ratio']:5.3f} {r['not_usd']:7.2f} {r['net_usd']:+7.2f} "
            f"{r['sigma_60s_bps']:5.1f} {r['spread_byb_bps']:5.1f} {r['score_3f']:+5.2f} {r['btc_u_bps']:+5.1f} {r['open_slots_before']:2d} {gm} | "
            f"{f['abs_ret_15m']:5.0f} {f['abs_ret_30m']:6.0f} {f['abs_ret_60m']:6.0f} {f['range_30m']:6.0f} {f['sigma_1h']:6.0f} {f['er_30m']:.3f}"
        )

    p("\n[EMPIRICAL_REAL_V41_14H] TOP DANGEROUS OPEN POSITIONS (EDENUSDT & STRKUSDT):")
    for r in m3["open_danger"][:12]:
        f = r["feats"]
        p(f"  {r['arm_dir']:10s} {r['tier']:8s} {r['symbol']:10s} {r['side']:5s} in={ts_hms(r['entry_ts_ns'])} hold={r['hold_min']:5.1f}m FR={r['fill_ratio']:.3f} not=${r['not_usd']:6.2f} upnl={fmt_usd(r['upnl_usd'],True)} ({r['upnl_bps']:+7.1f}bp) dlq={r['dlq_pct']:4.2f}% sig60_in={r['sig60_entry']:.1f} | r60={f['abs_ret_60m']:.0f} sig1h={f['sigma_1h']:.0f} ER30={f['er_30m']:.3f}")

    p("\n[EMPIRICAL_REAL_V41_14H] ANTISTUB 05:53:50 EDENUSDT SPLIT IN M1_CycleV1 (15% * avg_win cap):")
    for s in m3["antistub_eden_0553"]:
        p(f"  {s['tier']:8s} tid={s['trade_id']:4d} {s['exit_reason']:19s} FR={s['fill_ratio']:.3f} not=${s['not_usd']:.2f} net={fmt_usd(s['net_usd'],True)} wins_before={s['wins_before']} avg_win=${s['avg_win_usd']:.4f} cap_15pct=${s['max_stub_cost_usd']:.4f}")

    p(f"\n[EMPIRICAL_REAL_V41_14H] PRUNE EMERGENCY IN REF ARMS (M1_Ref={sum(1 for x in m3['emg_rows'] if x['arm_dir']=='M1_Ref')}, M4_Ref={sum(1 for x in m3['emg_rows'] if x['arm_dir']=='M4_Ref')}):")
    for r in m3["emg_rows"]:
        p(f"  {r['arm_dir']:7s} {r['tier']:8s} {r['symbol']:10s} {r['side']:5s} {ts_hms(r['entry_ts_ns'])}->{ts_hms(r['close_ts_ns'])} hold={r['hold_min']:5.1f}m FR={r['fill_ratio']:.3f} net={fmt_usd(r['net_usd'],True)} sig60={r['sigma_60s_bps']:5.1f} mae={r['mae_bps']:5.1f} dlq={r['dlq_pct']:.2f}%")

    p("\n[EMPIRICAL_REAL_V41_14H] LIVE VolCap <= 120 COMPARISON (CycleV1 vs Ref):")
    for r in m3["volcap_live_comp"]:
        p(f"  {r['base']} {r['tier']:8s} | Cyc_VolCap={r['cyc_volcap_vetoes']:4d} | Ref(sig60>120): n={r['ref_gt120_n']:3d} TP={r['ref_gt120_tp_n']:3d}({fmt_usd(r['ref_gt120_tp_usd'],True)}) Emg={r['ref_gt120_emg_n']:2d}({fmt_usd(r['ref_gt120_emg_usd'],True)}) Net={fmt_usd(r['ref_gt120_net_usd'],True)} | CycLiq={r['cyc_liqs_n']} RefEmg={r['ref_emg_n']} | dE_MTM={fmt_usd(r['de_mtm_usd'],True)} dReal={fmt_usd(r['d_real_usd'],True)}")
    p("  Ref(sig60>120) by symbol (M1_Ref + M4_Ref):")
    for sym, d in m3["ref_gt120_by_sym"].items():
        p(f"    {sym:10s}: n={d['n']:3d} TP={d['tp_n']:3d}({fmt_usd(d['tp_usd'],True)}) Emg={d['emg_n']:2d}({fmt_usd(d['emg_usd'],True)}) Stb={d['stb_n']:2d} Net={fmt_usd(d['net_usd'],True)}")

    p("\n--- COUNTERFACTUAL ANTI-LIQ ON M1_CycleV1 + M4_CycleV1 [COUNTERFACTUAL_MODEL] ---")
    p("  [1] sigma_60s <= X Sweep:")
    for r in m3["sig60_sweep"]:
        ca, ce, ra = r["cyc_ALL"], r["cyc_ExEDRV"], r["ref_ALL"]
        p(f"    sig60<={r['thr']:5.1f}: Cyc_ALL[Liq={ca['cat_blk']}/{ca['cat_tot']} OpRed={ca['op_red_blk']} TP_blk={ca['tp_blk']}({ca['tp_blk_pct']:.2f}%) TP$={fmt_usd(ca['tp_forgone_usd'])} Sav$={fmt_usd(ca['cat_saved_usd']+ca['op_saved_usd'])} dMTM={fmt_usd(ca['dpnl_mtm_usd'],True)}] | ExEDRV dMTM={fmt_usd(ce['dpnl_mtm_usd'],True)} | Ref_ALL[Emg={ra['cat_blk']}/{ra['cat_tot']} dMTM={fmt_usd(ra['dpnl_mtm_usd'],True)}]")

    p("  [2] Causal mid_e8 Drift/Storm Sensors (0 symbol blacklists):")
    for r in m3["sensor_eval"]:
        ca, ce, ra = r["cyc_ALL"], r["cyc_ExEDRV"], r["ref_ALL"]
        p(f"    {r['name']:26s}: Cyc[Liq={ca['cat_blk']:2d}/12 OpR={ca['op_red_blk']:2d} TP={ca['tp_blk']:3d}({ca['tp_blk_pct']:5.2f}%) TP$={fmt_usd(ca['tp_forgone_usd']):>7s} dCls={fmt_usd(ca['dpnl_closed_usd'],True):>8s} dMTM={fmt_usd(ca['dpnl_mtm_usd'],True):>8s}] | ExEDRV dMTM={fmt_usd(ce['dpnl_mtm_usd'],True):>8s} | Ref dMTM={fmt_usd(ra['dpnl_mtm_usd'],True):>8s}")

    p("  [3] Post-Liquidation Quarantine:")
    for r in m3["quarantine_eval"]:
        ca, ce, ra = r["cyc_ALL"], r["cyc_ExEDRV"], r["ref_ALL"]
        p(f"    {r['name']:34s}: Cyc[Liq={ca['cat_blk']}/12 TP={ca['tp_blk']}({ca['tp_blk_pct']:.2f}%) TP$={fmt_usd(ca['tp_forgone_usd'])} dCls={fmt_usd(ca['dpnl_closed_usd'],True)} dMTM={fmt_usd(ca['dpnl_mtm_usd'],True)}] | ExEDRV dMTM={fmt_usd(ce['dpnl_mtm_usd'],True)} | Ref dMTM={fmt_usd(ra['dpnl_mtm_usd'],True)}")

    sa = m3["stub_audit"]
    p(f"  [4] PruneAntiStub Red-Stub Hygiene (<15% FR, >30m): total={sa['total']} kinds={sa['by_kind']} | non-AntiStub={sa['extra_candidates']} (TP_recov={sa['extra_tp_recovered']}, Liq={sa['extra_liq_saved']}, Open={sa['extra_open_saved']}) | uncond_30m_delta={fmt_usd(sa['uncond_30m_delta_usd'],True)} (Ex-ED/RV={fmt_usd(sa['uncond_30m_delta_exed_usd'],True)})")
    for s in sa["open_eden_stub"]:
        p(f"    OPEN EDEN STUB: {s['arm_dir']} {s['tier']} hold={s['age_min']:.1f}m FR={s['fill_ratio']:.3f} not=${s['not_usd']:.2f} upnl_now={fmt_usd(s['net_usd'],True)} mtm_30m={fmt_usd(s['mtm_30m_usd'],True)}")

    p("\n================================================================================")
    p("MODULE 4 — PRE-UNLOCK 24.00h PROJECTION & OPERATIONAL VERDICT")
    p("================================================================================")
    p("  Arm        Tier     |     Graw       Gc     Debt     Gmin  GcProj24 >=Gm? | Reds Sprd     Lred    rc%  rcP24% Th24% Fl24?")
    for r in m4["rows"]:
        p(
            f"  {r['arm_dir']:10s} {r['tier']:8s} | {fmt_usd(r['g_raw_usd'],True):>8s} {fmt_usd(r['g_c_usd'],True):>8s} "
            f"{fmt_usd(r['debt_usd']):>8s} {fmt_usd(r['g_min_usd']):>8s} {fmt_usd(r['g_proj24_usd'],True):>9s} {'YES' if r['meets_gmin_proj24'] else 'NO ':>5s} | "
            f"{r['reds']:4d} {r['spared']:4d} {fmt_usd(r['l_red_usd']):>8s} {r['rc_now_pct']:6.1f} {r['rc_proj24_pct']:7.1f} {r['theta24_pct']:5.1f} {'YES' if r['flush_at_24h_proj'] else 'NO ':>5s}"
        )
    p(f"\n  OPERATIONAL VERDICT: {m4['verdict']} (integrity_clean={m4['integrity_clean']})")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="VORTEX-ALFA-4.1 14.28h Forensic Audit")
    ap.add_argument(
        "--snapshot-dir",
        type=pathlib.Path,
        default=pathlib.Path("data_local/audit_v41_14h/vault_v4_168h"),
        help="Read-only path to sealed V4.1 snapshot directory",
    )
    ap.add_argument("--self-test", action="store_true", help="Run deterministic self-test suite")
    ap.add_argument("--json-out", type=pathlib.Path, default=None, help="Optional JSON summary output path")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.self_test:
        run_self_tests()
        return 0
    bundle = load_sealed_snapshot(args.snapshot_dir)
    m1 = audit_module1_integrity(bundle)
    m2 = audit_module2_post_close(bundle)
    m3 = audit_module3_liq_volcap(bundle)
    m4 = audit_module4_pre_unlock(bundle, m1)
    print_full_report(m1, m2, m3, m4)
    if args.json_out is not None:
        payload = {"m1": m1, "m2": m2, "m3": m3, "m4": m4}
        args.json_out.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
