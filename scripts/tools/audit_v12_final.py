#!/usr/bin/env python3
"""Deterministic read-only forensic audit for V1.2 72h capture (data_local/pilot72h_*).

Produces raw verified data for all 6 mandatory audits and the V1.3 quantitative annex:
  0. SHA-256 verification and strict E8 integer accounting reconciliation.
  1. Sub-second closes (hold < 1s) & Dual-Clock 4.0 ms verification.
  2. M2GreenOptSv UTC sessions, hourly trajectory, markout, fill-ratio curve,
     MaxDD across all 8 portfolios, PENDLEUSDT Short path, EOF MTM closes,
     and penultimate/last pulse MTM vs final EOF liquidation reconciliation.
  3. Funding erosion & net-loss closes in TakeProfitSv + C03 rollover check.
  4. Stub-fill slot hijacking (< 15% and < 25% of target clip).
  5. 12-symbol performance breakdown & physical separator correlations.
  6. M3 post-mortem (8,033 trades) & < $4.20 dynamic-clip shrinking explanation.
  7. V1.3 design annex: M2 MAE tail vs 2.31% BE, C01 imbalance & 3L/3S cap replay,
     and Opcion A+ accounting + Surgical Pruning Levels 0/1/2 + Strategy D.

Strictly pure Python 3 standard library, zero network calls, read-only on data_local.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

EXPECTED_ARTIFACTS: dict[str, tuple[int, str]] = {
    "pilot72h_events.jsonl": (
        53264313,
        "08bd6ae365411a29a6bd6b87b4a589e5a2c5a3f1640ed26bb2c60128fc725af1",
    ),
    "pilot72h_final_audit.txt": (
        16889,
        "c2b7f10902ae9b94a9453aee3d7f64f114c846246b9f10c896a10e2ca64e15bc",
    ),
    "pilot72h_summary.json": (
        12944,
        "b22c6f94e3a46d1d47c8a81b69c4b973b750c388ae1be1305110dba48aec2abc",
    ),
    "pilot72h_trades.jsonl": (
        3808038,
        "c2c8fe6d9c6b20118caab03cdf17cefd7cb398954481b5bb519336a282db6f6e",
    ),
}

ARMS_ORDER = [
    "M0Gen2Sv",
    "M1AntiLossSv",
    "M2GreenOptSv",
    "M3AntiLossSprtBounded",
]
ACTIVE_ARMS = ["M0Gen2Sv", "M1AntiLossSv", "M2GreenOptSv"]
TIERS_ORDER = ["Micro64", "Control2000"]
INITIAL_WALLET_E8 = {"Micro64": 6_400_000_000, "Control2000": 200_000_000_000}
TARGET_CLIP_E8 = {"Micro64": 2_100_000_000, "Control2000": 65_625_000_000}
DISCRETE_SWEEP_MIN_E8 = {"Micro64": 100_000_000, "Control2000": 2_000_000_000}

CUT_TIMESTAMPS_UTC = [
    dt.datetime(2026, 12, 8, 8, 0, 0, tzinfo=dt.timezone.utc),
    dt.datetime(2026, 12, 8, 16, 0, 0, tzinfo=dt.timezone.utc),
    dt.datetime(2026, 12, 9, 0, 0, 0, tzinfo=dt.timezone.utc),
    dt.datetime(2026, 12, 9, 8, 0, 0, tzinfo=dt.timezone.utc),
    dt.datetime(2026, 12, 9, 16, 0, 0, tzinfo=dt.timezone.utc),
]
CUT_NS = [int(x.timestamp() * 1_000_000_000) for x in CUT_TIMESTAMPS_UTC]

NAMED_SUBSEC_CASES = [
    ("M1AntiLossSv", "SOLUSDT", "Short", "12-08 19:06:11"),
    ("M2GreenOptSv", "LINKUSDT", "Long", "12-09 10:21:43"),
    ("M1AntiLossSv", "UNIUSDT", "Long", "12-09 15:00:42"),
    ("M2GreenOptSv", "SUIUSDT", "Short", "12-09 17:20:24"),
]


def ns_to_dt(ts_ns: int) -> dt.datetime:
    """Converts Unix nanosecond timestamp to timezone-aware UTC datetime."""
    return dt.datetime.fromtimestamp(ts_ns / 1_000_000_000.0, tz=dt.timezone.utc)


def fmt_utc(ts_ns: int, with_ns: bool = False) -> str:
    """Formats nanosecond timestamp in UTC."""
    sec, rem_ns = divmod(ts_ns, 1_000_000_000)
    base = dt.datetime.fromtimestamp(sec, tz=dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    if with_ns:
        return f"{base}.{rem_ns:09d}Z"
    return f"{base}Z"


def fmt_hms(secs: float) -> str:
    """Formats duration seconds into HHhMMmSSs matching Rust CLI telemetry."""
    total = int(max(0.0, secs))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}h{m:02d}m{s:02d}s"


def ring_quantile(vals: list[float], q: float) -> float:
    """Linear-interpolated quantile matching RingQuantileBuffer::quantile in ablation_metrics.rs."""
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = max(0.0, min(1.0, q)) * (len(s) - 1)
    lo = int(math.floor(idx))
    hi = min(int(math.ceil(idx)), len(s) - 1)
    return s[lo] + (idx - lo) * (s[hi] - s[lo])


def utc_session(ts_ns: int) -> str:
    """Maps UTC timestamp to fixed session bucket."""
    h = ns_to_dt(ts_ns).hour
    if 0 <= h < 8:
        return "00-08Z Asia"
    if 8 <= h < 13:
        return "08-13Z London"
    if 13 <= h < 21:
        return "13-21Z NY"
    return "21-24Z Post-NY"


def trade_notional_e8(t: dict[str, Any]) -> int:
    """Computes integer notional in E8 matching InstrumentSpecE8::notional_e8."""
    return (int(t["entry_px_e8"]) * int(t["qty_e8"])) // 100_000_000


def fill_ratio(t: dict[str, Any]) -> float:
    """Computes filled entry notional relative to tier target clip."""
    return trade_notional_e8(t) / float(TARGET_CLIP_E8[t["tier"]])


def pearson_corr(xs: list[float], ys: list[float]) -> float:
    """Computes Pearson linear correlation coefficient in pure stdlib."""
    n = len(xs)
    if n < 2:
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if dx <= 0.0 or dy <= 0.0:
        return 0.0
    return num / (dx * dy)


def rank_vector(vals: list[float]) -> list[float]:
    """Computes average fractional ranks (1-based) for Spearman correlation."""
    indexed = sorted(enumerate(vals), key=lambda p: p[1])
    ranks = [0.0] * len(vals)
    i = 0
    while i < len(indexed):
        j = i + 1
        while j < len(indexed) and indexed[j][1] == indexed[i][1]:
            j += 1
        avg_r = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[indexed[k][0]] = avg_r
        i = j
    return ranks


def spearman_corr(xs: list[float], ys: list[float]) -> float:
    """Computes Spearman rank correlation coefficient in pure stdlib."""
    return pearson_corr(rank_vector(xs), rank_vector(ys))


def sha256_file(path: Path) -> tuple[int, str]:
    """Computes exact byte length and SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            size += len(chunk)
            h.update(chunk)
    return size, h.hexdigest()


def verify_inputs_and_load(
    data_dir: Path,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    """Verifies SHA-256 hashes, loads pilot72h artifacts, and asserts 0-drift accounting."""
    hashes_report: dict[str, dict[str, Any]] = {}
    for fname, (exp_bytes, exp_sha) in EXPECTED_ARTIFACTS.items():
        fpath = data_dir / fname
        if not fpath.is_file():
            raise FileNotFoundError(f"Missing required artifact: {fpath}")
        obs_bytes, obs_sha = sha256_file(fpath)
        if obs_bytes != exp_bytes or obs_sha != exp_sha:
            raise ValueError(
                f"Integrity mismatch for {fname}: expected ({exp_bytes}, {exp_sha}), "
                f"got ({obs_bytes}, {obs_sha})"
            )
        hashes_report[fname] = {"bytes": obs_bytes, "sha256": obs_sha, "verified": True}

    summary = json.loads((data_dir / "pilot72h_summary.json").read_text(encoding="utf-8"))
    trades: list[dict[str, Any]] = []
    with (data_dir / "pilot72h_trades.jsonl").open("r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            t = json.loads(line)
            t["_idx"] = idx
            t["entry_ts_ns_est"] = int(t["ts_ns"]) - int(round(float(t["hold_secs"]) * 1_000_000_000.0))
            if int(t["gross_e8"]) - int(t["fees_e8"]) - int(t["funding_e8"]) != int(t["net_e8"]):
                raise AssertionError(f"Trade #{idx} accounting identity mismatch")
            if int(t["drift_e8"]) != 0:
                raise AssertionError(f"Trade #{idx} non-zero drift_e8={t['drift_e8']}")
            trades.append(t)

    pulses: list[dict[str, Any]] = []
    with (data_dir / "pilot72h_events.jsonl").open("r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            p = json.loads(line)
            p["_idx"] = idx
            for sn in p["snapshots"]:
                if int(sn["max_abs_drift_e8"]) != 0:
                    raise AssertionError(f"Pulse #{idx} non-zero drift in {sn['arm']} {sn['tier']}")
            pulses.append(p)

    if len(trades) != 10205:
        raise AssertionError(f"Expected 10205 trades, got {len(trades)}")
    if len(pulses) != 2522:
        raise AssertionError(f"Expected 2522 pulses, got {len(pulses)}")
    if int(summary["global_max_abs_drift_e8"]) != 0:
        raise AssertionError(f"Non-zero global_max_abs_drift_e8={summary['global_max_abs_drift_e8']}")

    by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for t in trades:
        by_arm_tier[(t["arm"], t["tier"])].append(t)

    for p in summary["portfolios"]:
        k = (p["arm"], p["tier"])
        sub = by_arm_tier[k]
        w0 = INITIAL_WALLET_E8[p["tier"]]
        sum_net = sum(int(t["net_e8"]) for t in sub)
        sum_fees = sum(int(t["fees_e8"]) for t in sub)
        sum_fund = sum(int(t["funding_e8"]) for t in sub)
        wins = sum(1 for t in sub if int(t["net_e8"]) > 0)
        losses = sum(1 for t in sub if int(t["net_e8"]) <= 0)
        if (
            len(sub) != int(p["trades_closed"])
            or wins != int(p["wins"])
            or losses != int(p["losses"])
            or sum_net != int(p["realized_net_e8"])
            or sum_fees != int(p["fees_e8"])
            or sum_fund != int(p["funding_e8"])
            or w0 + sum_net != int(p["wallet_e8"])
        ):
            raise AssertionError(f"Summary reconciliation failed for {k}")

    return hashes_report, summary, trades, pulses


def build_pulse_trajectories(
    trades: list[dict[str, Any]],
    pulses: list[dict[str, Any]],
    summary: dict[str, Any],
) -> tuple[
    dict[tuple[str, str, str, str, int], list[dict[str, Any]]],
    dict[int, tuple[str, str, str, str, int] | None],
    dict[str, dict[str, Any]],
    dict[str, Any],
]:
    """Matches open_positions trajectories in events.jsonl to trades and recovers tick sizes."""
    op_obs: dict[tuple[str, str, str, str, int], list[dict[str, Any]]] = defaultdict(list)
    marks_by_sym: dict[str, set[int]] = defaultdict(set)

    for p in pulses:
        pidx = p["_idx"]
        ts_ns = int(p["ts_ns"])
        for op in p.get("open_positions", []):
            k = (op["arm"], op["tier"], op["symbol"], op["side"], int(op["entry_ts_ns"]))
            sign = 1.0 if op["side"] == "Long" else -1.0
            epx = int(op["entry_px_e8"])
            mpx = int(op["mark_px_e8"])
            lpx = int(op["liq_px_e8"])
            marks_by_sym[op["symbol"]].add(mpx)
            ret_bps = sign * (mpx - epx) / epx * 10_000.0
            adv_bps = max(0.0, -ret_bps)
            dist_liq_pct = (
                ((mpx - lpx) / mpx * 100.0) if op["side"] == "Long" else ((lpx - mpx) / mpx * 100.0)
            )
            op_obs[k].append(
                {
                    "pulse_idx": pidx,
                    "ts_ns": ts_ns,
                    "qty_e8": int(op["qty_e8"]),
                    "entry_px_e8": epx,
                    "mark_px_e8": mpx,
                    "liq_px_e8": lpx,
                    "upnl_e8": int(op["upnl_e8"]),
                    "hold_secs": float(op["hold_secs"]),
                    "ret_bps": ret_bps,
                    "adv_bps": adv_bps,
                    "dist_liq_pct": dist_liq_pct,
                }
            )

    sym_props: dict[str, dict[str, Any]] = {}
    for sym, mset in sorted(marks_by_sym.items()):
        vals = sorted(mset)
        g = 0
        for v in vals:
            g = math.gcd(g, v)
        diffs = [vals[i + 1] - vals[i] for i in range(len(vals) - 1) if vals[i + 1] > vals[i]]
        min_d = min(diffs) if diffs else g
        med_px = vals[len(vals) // 2]
        sym_props[sym] = {
            "tick_size_e8": g,
            "min_diff_e8": min_d,
            "tick_size_usd": g / 1e8,
            "med_mark_px_usd": med_px / 1e8,
            "tick_bps": (g / med_px) * 10_000.0,
            "unique_marks": len(vals),
        }

    # Index open position keys by (arm, tier, symbol, side) for O(N) unambiguous matching
    keys_by_atss: dict[tuple[str, str, str, str], list[tuple[str, str, str, str, int]]] = defaultdict(list)
    for k in op_obs:
        keys_by_atss[(k[0], k[1], k[2], k[3])].append(k)

    trade_to_key: dict[int, tuple[str, str, str, str, int] | None] = {}
    key_match_count: Counter[tuple[str, str, str, str, int]] = Counter()
    mae_check: dict[tuple[str, str], dict[str, float]] = {}
    maes_by_at: dict[tuple[str, str], list[float]] = defaultdict(list)

    for t in trades:
        tid = t["_idx"]
        atss = (t["arm"], t["tier"], t["symbol"], t["side"])
        est_ets = int(t["entry_ts_ns_est"])
        xts = int(t["ts_ns"])
        matched: list[tuple[str, str, str, str, int]] = []
        for k in keys_by_atss.get(atss, []):
            if abs(k[4] - est_ets) <= 5_000_000 and xts >= k[4]:
                matched.append(k)
        if len(matched) > 1 and t["arm"] != "M3AntiLossSprtBounded":
            raise AssertionError(f"Ambiguous trajectory match for M0/M1/M2 trade #{tid}: {matched}")
        chosen = matched[0] if len(matched) == 1 else (min(matched, key=lambda x: abs(x[4] - est_ets)) if matched else None)
        trade_to_key[tid] = chosen
        if chosen is not None:
            key_match_count[chosen] += 1
            t["entry_ts_ns_exact"] = chosen[4]
        else:
            t["entry_ts_ns_exact"] = est_ets

        sign = 1.0 if t["side"] == "Long" else -1.0
        epx = int(t["entry_px_e8"])
        xpx = int(t["exit_px_e8"])
        exit_adv = max(0.0, -(sign * (xpx - epx) / epx * 10_000.0))
        best_adv = exit_adv
        if chosen is not None:
            for obs in op_obs[chosen]:
                if obs["adv_bps"] > best_adv:
                    best_adv = obs["adv_bps"]
        t["mae_1m_bps"] = best_adv
        maes_by_at[(t["arm"], t["tier"])].append(best_adv)

    # Verify 1:1 uniqueness for all M0/M1/M2 keys
    ambig_keys = [k for k, c in key_match_count.items() if c > 1 and k[0] != "M3AntiLossSprtBounded"]
    unmatched_keys = [k for k in op_obs if key_match_count[k] == 0 and k[0] != "M3AntiLossSprtBounded"]
    if ambig_keys or unmatched_keys:
        raise AssertionError(f"M0/M1/M2 key integrity error: ambig={len(ambig_keys)}, unm={len(unmatched_keys)}")

    for p in summary["portfolios"]:
        k = (p["arm"], p["tier"])
        if p["arm"] == "M3AntiLossSprtBounded":
            continue
        p95 = ring_quantile(maes_by_at[k], 0.95)
        p99 = ring_quantile(maes_by_at[k], 0.99)
        mae_check[f"{k[0]}|{k[1]}"] = {
            "mae_1m_p95": p95,
            "summary_mae_p95": float(p["mae_p95_bps"]),
            "diff_p95": p95 - float(p["mae_p95_bps"]),
            "mae_1m_p99": p99,
            "summary_mae_p99": float(p["mae_p99_bps"]),
            "diff_p99": p99 - float(p["mae_p99_bps"]),
        }

    meta = {
        "unique_open_pos_keys": len(op_obs),
        "m012_ambig_keys": len(ambig_keys),
        "m012_unmatched_keys": len(unmatched_keys),
        "mae_1m_vs_summary": mae_check,
    }
    return op_obs, trade_to_key, sym_props, meta


def audit_1_subsecond(trades: list[dict[str, Any]], summary: dict[str, Any]) -> dict[str, Any]:
    """Audit #1: Sub-second holds (< 1.0s) and Dual-Clock 4.0ms validation."""
    sum_map = {(p["arm"], p["tier"]): p for p in summary["portfolios"]}
    buckets_out: list[dict[str, Any]] = []
    m012_rows: list[dict[str, Any]] = []
    m3_shortest: list[dict[str, Any]] = []
    named_cases: list[dict[str, Any]] = []

    for arm in ARMS_ORDER:
        for tier in TIERS_ORDER:
            sub = [t for t in trades if t["arm"] == arm and t["tier"] == tier]
            lt1 = [t for t in sub if float(t["hold_secs"]) < 1.0]
            b_zero = [t for t in lt1 if float(t["hold_secs"]) == 0.0]
            b_lt4ms = [t for t in lt1 if 0.0 < float(t["hold_secs"]) < 0.004]
            b_4_100 = [t for t in lt1 if 0.004 <= float(t["hold_secs"]) < 0.1]
            b_100_1s = [t for t in lt1 if 0.1 <= float(t["hold_secs"]) < 1.0]
            min_hold_ms = min(float(t["hold_secs"]) * 1000.0 for t in sub)
            buckets_out.append(
                {
                    "arm": arm,
                    "tier": tier,
                    "n_total": len(sub),
                    "n_lt_1s": len(lt1),
                    "n_eq_0ns": len(b_zero),
                    "n_0_4ms": len(b_lt4ms),
                    "n_4_100ms": len(b_4_100),
                    "n_100_1000ms": len(b_100_1s),
                    "min_hold_ms": min_hold_ms,
                    "lt_1s_net_usd": sum(int(t["net_e8"]) for t in lt1) / 1e8,
                }
            )
            if arm != "M3AntiLossSprtBounded":
                for t in lt1:
                    row = {
                        "arm": arm,
                        "tier": tier,
                        "symbol": t["symbol"],
                        "side": t["side"],
                        "ts_ns": int(t["ts_ns"]),
                        "entry_ts_ns_est": int(t["entry_ts_ns_est"]),
                        "close_utc": fmt_utc(int(t["ts_ns"]), with_ns=True),
                        "hold_secs": float(t["hold_secs"]),
                        "hold_ms": float(t["hold_secs"]) * 1000.0,
                        "hold_ns": int(round(float(t["hold_secs"]) * 1_000_000_000.0)),
                        "notional_usd": trade_notional_e8(t) / 1e8,
                        "fill_ratio": fill_ratio(t),
                        "entry_px": int(t["entry_px_e8"]) / 1e8,
                        "exit_px": int(t["exit_px_e8"]) / 1e8,
                        "gross_usd": int(t["gross_e8"]) / 1e8,
                        "fees_usd": int(t["fees_e8"]) / 1e8,
                        "net_usd": int(t["net_e8"]) / 1e8,
                        "net_bps": float(t["net_bps"]),
                        "exit_reason": t["exit_reason"],
                    }
                    m012_rows.append(row)
                    for na, ns, nsd, npfx in NAMED_SUBSEC_CASES:
                        if arm == na and t["symbol"] == ns and t["side"] == nsd and npfx in row["close_utc"]:
                            named_cases.append(row)

    m3_lt1 = sorted(
        [t for t in trades if t["arm"] == "M3AntiLossSprtBounded" and float(t["hold_secs"]) < 1.0],
        key=lambda x: float(x["hold_secs"]),
    )
    for t in m3_lt1[:10]:
        m3_shortest.append(
            {
                "tier": t["tier"],
                "symbol": t["symbol"],
                "side": t["side"],
                "close_utc": fmt_utc(int(t["ts_ns"]), with_ns=True),
                "hold_ms": float(t["hold_secs"]) * 1000.0,
                "net_usd": int(t["net_e8"]) / 1e8,
                "net_bps": float(t["net_bps"]),
                "exit_reason": t["exit_reason"],
            }
        )

    m2_impact: dict[str, Any] = {}
    for tier in TIERS_ORDER:
        sub = [t for t in trades if t["arm"] == "M2GreenOptSv" and t["tier"] == tier]
        lt4 = [t for t in sub if float(t["hold_secs"]) < 0.004]
        lt1 = [t for t in sub if float(t["hold_secs"]) < 1.0]
        tp_sub = [t for t in sub if t["exit_reason"] == "TakeProfitSv"]
        tot_net = int(sum_map[("M2GreenOptSv", tier)]["realized_net_e8"])
        tp_net = sum(int(t["net_e8"]) for t in tp_sub)
        lt4_net = sum(int(t["net_e8"]) for t in lt4)
        lt1_net = sum(int(t["net_e8"]) for t in lt1)
        m2_impact[tier] = {
            "total_realized_net_usd": tot_net / 1e8,
            "tp_realized_net_usd": tp_net / 1e8,
            "lt_4ms_count": len(lt4),
            "lt_4ms_net_usd": lt4_net / 1e8,
            "lt_4ms_pct_of_realized_net": (lt4_net / tot_net * 100.0) if tot_net else 0.0,
            "lt_1s_count": len(lt1),
            "lt_1s_net_usd": lt1_net / 1e8,
            "lt_1s_pct_of_realized_net": (lt1_net / tot_net * 100.0) if tot_net else 0.0,
            "lt_1s_pct_of_tp_net": (lt1_net / tp_net * 100.0) if tp_net else 0.0,
        }

    return {
        "verdict": "LEGIT_SUBSECOND_WHIPSAW",
        "zero_ns_count_all_arms": sum(b["n_eq_0ns"] for b in buckets_out),
        "lt_4ms_count_all_arms": sum(b["n_0_4ms"] for b in buckets_out),
        "buckets": buckets_out,
        "m012_subsecond_trades": m012_rows,
        "named_4_cases": named_cases,
        "m3_shortest_10": m3_shortest,
        "m2_pnl_impact": m2_impact,
    }


def audit_2_m2_and_portfolio(
    trades: list[dict[str, Any]],
    pulses: list[dict[str, Any]],
    summary: dict[str, Any],
    op_obs: dict[tuple[str, str, str, str, int], list[dict[str, Any]]],
) -> dict[str, Any]:
    """Audit #2: M2 sessions, hourly breakdown, fill ratio, MaxDD, PENDLE, EOF, pulse vs EOF."""
    # 1. Sessions and hour-by-hour for M2 (Micro64 & Control2000)
    sessions_order = ["00-08Z Asia", "08-13Z London", "13-21Z NY", "21-24Z Post-NY"]
    m2_sessions: dict[str, list[dict[str, Any]]] = {}
    m2_hourly: dict[str, list[dict[str, Any]]] = {}

    for tier in TIERS_ORDER:
        m2_tr = [t for t in trades if t["arm"] == "M2GreenOptSv" and t["tier"] == tier]
        # Build pulse snapshots for M2 tier
        m2_snaps = []
        for p in pulses:
            sn = next(s for s in p["snapshots"] if s["arm"] == "M2GreenOptSv" and s["tier"] == tier)
            m2_snaps.append((int(p["ts_ns"]), sn))

        # Sessions
        sess_rows = []
        for sess in sessions_order:
            ent = [t for t in m2_tr if utc_session(int(t["entry_ts_ns_exact"])) == sess]
            cls = [t for t in m2_tr if utc_session(int(t["ts_ns"])) == sess]
            cls_tp = [t for t in cls if t["exit_reason"] == "TakeProfitSv"]
            cls_eof = [t for t in cls if t["exit_reason"] == "EndOfStreamMtm"]
            ps_sub = [sn for ts, sn in m2_snaps if utc_session(ts) == sess]
            upnls = [int(sn["unrealized_pnl_e8"]) / 1e8 for sn in ps_sub]
            maes = [float(t["mae_1m_bps"]) for t in cls]
            net_all = sum(int(t["net_e8"]) for t in cls) / 1e8
            net_tp = sum(int(t["net_e8"]) for t in cls_tp) / 1e8
            not_all = sum(trade_notional_e8(t) for t in cls)
            not_tp = sum(trade_notional_e8(t) for t in cls_tp)
            sess_rows.append(
                {
                    "session": sess,
                    "entries": len(ent),
                    "closes": len(cls),
                    "closes_tp": len(cls_tp),
                    "closes_eof": len(cls_eof),
                    "net_tp_usd": net_tp,
                    "net_all_usd": net_all,
                    "avg_bps_tp": (sum(int(t["net_e8"]) for t in cls_tp) / not_tp * 10000.0) if not_tp else 0.0,
                    "avg_bps_all": (sum(int(t["net_e8"]) for t in cls) / not_all * 10000.0) if not_all else 0.0,
                    "mean_trade_bps_all": statistics.fmean(float(t["net_bps"]) for t in cls) if cls else 0.0,
                    "mae_p95_1m": ring_quantile(maes, 0.95) if maes else 0.0,
                    "mae_max_1m": max(maes) if maes else 0.0,
                    "pulses_n": len(ps_sub),
                    "mo1s_cum_end": float(ps_sub[-1]["markout_1s_bps"]) if ps_sub else 0.0,
                    "mo5s_cum_end": float(ps_sub[-1]["markout_5s_bps"]) if ps_sub else 0.0,
                    "mo15s_cum_end": float(ps_sub[-1]["markout_15s_bps"]) if ps_sub else 0.0,
                    "upnl_mean_usd": statistics.fmean(upnls) if upnls else 0.0,
                    "upnl_min_usd": min(upnls) if upnls else 0.0,
                    "upnl_end_usd": upnls[-1] if upnls else 0.0,
                }
            )
        m2_sessions[tier] = sess_rows

        # Hour-by-hour UTC buckets
        hour_keys = sorted(
            {ns_to_dt(ts).strftime("%Y-%m-%d %HZ") for ts, _ in m2_snaps}
            | {ns_to_dt(int(t["ts_ns"])).strftime("%Y-%m-%d %HZ") for t in m2_tr}
        )
        hr_rows = []
        for hk in hour_keys:
            ent = [t for t in m2_tr if ns_to_dt(int(t["entry_ts_ns_exact"])).strftime("%Y-%m-%d %HZ") == hk]
            cls = [t for t in m2_tr if ns_to_dt(int(t["ts_ns"])).strftime("%Y-%m-%d %HZ") == hk]
            cls_tp = [t for t in cls if t["exit_reason"] == "TakeProfitSv"]
            cls_eof = [t for t in cls if t["exit_reason"] == "EndOfStreamMtm"]
            ps_sub = [sn for ts, sn in m2_snaps if ns_to_dt(ts).strftime("%Y-%m-%d %HZ") == hk]
            upnls = [int(sn["unrealized_pnl_e8"]) / 1e8 for sn in ps_sub]
            maes = [float(t["mae_1m_bps"]) for t in cls]
            not_all = sum(trade_notional_e8(t) for t in cls)
            not_tp = sum(trade_notional_e8(t) for t in cls_tp)
            hr_rows.append(
                {
                    "hour_utc": hk,
                    "entries": len(ent),
                    "closes_tp": len(cls_tp),
                    "closes_eof": len(cls_eof),
                    "net_tp_usd": sum(int(t["net_e8"]) for t in cls_tp) / 1e8,
                    "net_all_usd": sum(int(t["net_e8"]) for t in cls) / 1e8,
                    "avg_bps_tp": (sum(int(t["net_e8"]) for t in cls_tp) / not_tp * 10000.0) if not_tp else 0.0,
                    "avg_bps_all": (sum(int(t["net_e8"]) for t in cls) / not_all * 10000.0) if not_all else 0.0,
                    "mae_p95_1m": ring_quantile(maes, 0.95) if maes else 0.0,
                    "mae_max_1m": max(maes) if maes else 0.0,
                    "mo1s_cum": float(ps_sub[-1]["markout_1s_bps"]) if ps_sub else 0.0,
                    "mo5s_cum": float(ps_sub[-1]["markout_5s_bps"]) if ps_sub else 0.0,
                    "mo15s_cum": float(ps_sub[-1]["markout_15s_bps"]) if ps_sub else 0.0,
                    "upnl_mean_usd": statistics.fmean(upnls) if upnls else 0.0,
                    "upnl_min_usd": min(upnls) if upnls else 0.0,
                    "upnl_end_usd": upnls[-1] if ps_sub else 0.0,
                    "eq_mtm_end_usd": (int(ps_sub[-1]["equity_mtm_e8"]) / 1e8) if ps_sub else 0.0,
                }
            )
        m2_hourly[tier] = hr_rows

    # 2. Fill ratio curves (M0/M1/M2 Micro64 vs Control2000)
    fill_curves: list[dict[str, Any]] = []
    for arm in ACTIVE_ARMS:
        for tier in TIERS_ORDER:
            sub = [t for t in trades if t["arm"] == arm and t["tier"] == tier]
            ratios = [fill_ratio(t) for t in sub]
            tp_ratios = [fill_ratio(t) for t in sub if t["exit_reason"] == "TakeProfitSv"]
            eof_ratios = [fill_ratio(t) for t in sub if t["exit_reason"] == "EndOfStreamMtm"]
            n = len(ratios)
            fill_curves.append(
                {
                    "arm": arm,
                    "tier": tier,
                    "n": n,
                    "min": min(ratios),
                    "p10": ring_quantile(ratios, 0.10),
                    "p25": ring_quantile(ratios, 0.25),
                    "p50": ring_quantile(ratios, 0.50),
                    "mean": statistics.fmean(ratios),
                    "p75": ring_quantile(ratios, 0.75),
                    "p90": ring_quantile(ratios, 0.90),
                    "max": max(ratios),
                    "pct_ge_99": sum(1 for r in ratios if r >= 0.99) / n * 100.0,
                    "pct_lt_50": sum(1 for r in ratios if r < 0.50) / n * 100.0,
                    "pct_lt_15": sum(1 for r in ratios if r < 0.15) / n * 100.0,
                    "tp_mean_fill_ratio": statistics.fmean(tp_ratios) if tp_ratios else 0.0,
                    "eof_mean_fill_ratio": statistics.fmean(eof_ratios) if eof_ratios else 0.0,
                    "total_filled_notional_usd": sum(trade_notional_e8(t) for t in sub) / 1e8,
                    "total_target_notional_usd": n * TARGET_CLIP_E8[tier] / 1e8,
                }
            )

    # 3. Divergence decomposition Micro64 vs Control2000 in M2
    m2_div: dict[str, Any] = {}
    for tier in TIERS_ORDER:
        w0 = INITIAL_WALLET_E8[tier] / 1e8
        sub = [t for t in trades if t["arm"] == "M2GreenOptSv" and t["tier"] == tier]
        tp = [t for t in sub if t["exit_reason"] == "TakeProfitSv"]
        eof = [t for t in sub if t["exit_reason"] == "EndOfStreamMtm"]
        tp_net = sum(int(t["net_e8"]) for t in tp) / 1e8
        eof_net = sum(int(t["net_e8"]) for t in eof) / 1e8
        tot_net = tp_net + eof_net
        m2_div[tier] = {
            "w0_usd": w0,
            "tp_n": len(tp),
            "tp_net_usd": tp_net,
            "tp_ret_pct": tp_net / w0 * 100.0,
            "tp_mean_fill_ratio": statistics.fmean(fill_ratio(t) for t in tp),
            "tp_notional_usd": sum(trade_notional_e8(t) for t in tp) / 1e8,
            "tp_bps_weighted": sum(int(t["net_e8"]) for t in tp) / sum(trade_notional_e8(t) for t in tp) * 10000.0,
            "eof_n": len(eof),
            "eof_net_usd": eof_net,
            "eof_ret_pct": eof_net / w0 * 100.0,
            "eof_mean_fill_ratio": statistics.fmean(fill_ratio(t) for t in eof),
            "eof_notional_usd": sum(trade_notional_e8(t) for t in eof) / 1e8,
            "eof_bps_weighted": sum(int(t["net_e8"]) for t in eof) / sum(trade_notional_e8(t) for t in eof) * 10000.0,
            "total_net_usd": tot_net,
            "total_ret_pct": tot_net / w0 * 100.0,
        }

    # 4. MaxDD peak-to-valley across [W0] + 2522 pulses + EOF for all 8 portfolios
    sum_map = {(p["arm"], p["tier"]): p for p in summary["portfolios"]}
    first_ts = int(pulses[0]["ts_ns"])
    eof_ts = max(int(t["ts_ns"]) for t in trades)
    maxdd_rows: list[dict[str, Any]] = []
    for arm in ARMS_ORDER:
        for tier in TIERS_ORDER:
            w0_e8 = INITIAL_WALLET_E8[tier]
            series = [(first_ts, w0_e8)]
            for p in pulses:
                sn = next(s for s in p["snapshots"] if s["arm"] == arm and s["tier"] == tier)
                series.append((int(p["ts_ns"]), int(sn["equity_mtm_e8"])))
            series_no_eof = list(series)
            series.append((eof_ts, int(sum_map[(arm, tier)]["equity_mtm_e8"])))

            def calc_dd(pts: list[tuple[int, int]]) -> tuple[int, float, tuple[int, int], tuple[int, int]]:
                peak = pts[0]
                best_dd_e8 = 0
                best_dd_pct = 0.0
                best_pair = (pts[0], pts[0])
                for pt in pts[1:]:
                    if pt[1] > peak[1]:
                        peak = pt
                    dd_e8 = peak[1] - pt[1]
                    dd_pct = (dd_e8 / peak[1] * 100.0) if peak[1] > 0 else 0.0
                    if dd_e8 > best_dd_e8:
                        best_dd_e8 = dd_e8
                        best_dd_pct = dd_pct
                        best_pair = (peak, pt)
                return best_dd_e8, best_dd_pct, best_pair[0], best_pair[1]

            dd_e8, dd_pct, pk, vl = calc_dd(series)
            dd_ne_e8, dd_ne_pct, _, _ = calc_dd(series_no_eof)
            maxdd_rows.append(
                {
                    "arm": arm,
                    "tier": tier,
                    "max_dd_usd": dd_e8 / 1e8,
                    "max_dd_pct": dd_pct,
                    "peak_usd": pk[1] / 1e8,
                    "peak_utc": fmt_utc(pk[0]),
                    "valley_usd": vl[1] / 1e8,
                    "valley_utc": fmt_utc(vl[0]),
                    "max_dd_pulses_only_usd": dd_ne_e8 / 1e8,
                    "max_dd_pulses_only_pct": dd_ne_pct,
                }
            )

    # 5. PENDLEUSDT Short trajectory in M2 (Micro64 & Control2000)
    pendle_traj: dict[str, Any] = {}
    for tier in TIERS_ORDER:
        eof_t = next(
            t
            for t in trades
            if t["arm"] == "M2GreenOptSv"
            and t["tier"] == tier
            and t["symbol"] == "PENDLEUSDT"
            and t["side"] == "Short"
            and t["exit_reason"] == "EndOfStreamMtm"
        )
        keys = [
            k
            for k in op_obs
            if k[0] == "M2GreenOptSv"
            and k[1] == tier
            and k[2] == "PENDLEUSDT"
            and k[3] == "Short"
            and abs(k[4] - int(eof_t["entry_ts_ns_exact"])) <= 5_000_000
        ]
        if len(keys) != 1:
            raise AssertionError(f"Expected 1 M2 PENDLEUSDT Short EOF trajectory in {tier}, got {len(keys)}")
        k = keys[0]
        obs_list = op_obs[k]
        worst_mae_obs = max(obs_list, key=lambda o: o["adv_bps"])
        min_liq_obs = min(obs_list, key=lambda o: o["dist_liq_pct"])
        worst_upnl_obs = min(obs_list, key=lambda o: o["upnl_e8"])
        # Sample 2-hour milestones + extrema
        milestones = []
        last_m_h = -2.0
        for o in obs_list:
            h_el = o["hold_secs"] / 3600.0
            if h_el - last_m_h >= 4.0 or o is obs_list[0] or o is obs_list[-1]:
                milestones.append(
                    {
                        "utc": fmt_utc(o["ts_ns"]),
                        "hold_h": h_el,
                        "mark_px": o["mark_px_e8"] / 1e8,
                        "adv_bps": o["adv_bps"],
                        "dist_liq_pct": o["dist_liq_pct"],
                        "upnl_usd": o["upnl_e8"] / 1e8,
                    }
                )
                last_m_h = h_el
        pendle_traj[tier] = {
            "entry_utc": fmt_utc(k[4], with_ns=True),
            "entry_px": int(eof_t["entry_px_e8"]) / 1e8,
            "qty": int(eof_t["qty_e8"]) / 1e8,
            "notional_usd": trade_notional_e8(eof_t) / 1e8,
            "fill_ratio": fill_ratio(eof_t),
            "liq_px": obs_list[0]["liq_px_e8"] / 1e8,
            "n_pulse_obs": len(obs_list),
            "max_mae_1m_bps": worst_mae_obs["adv_bps"],
            "max_mae_utc": fmt_utc(worst_mae_obs["ts_ns"]),
            "max_mae_mark_px": worst_mae_obs["mark_px_e8"] / 1e8,
            "min_dist_liq_pct": min_liq_obs["dist_liq_pct"],
            "min_dist_liq_utc": fmt_utc(min_liq_obs["ts_ns"]),
            "worst_upnl_usd": worst_upnl_obs["upnl_e8"] / 1e8,
            "worst_upnl_utc": fmt_utc(worst_upnl_obs["ts_ns"]),
            "eof_close_utc": fmt_utc(int(eof_t["ts_ns"]), with_ns=True),
            "eof_hold_h": float(eof_t["hold_secs"]) / 3600.0,
            "eof_exit_px": int(eof_t["exit_px_e8"]) / 1e8,
            "eof_gross_usd": int(eof_t["gross_e8"]) / 1e8,
            "eof_fees_usd": int(eof_t["fees_e8"]) / 1e8,
            "eof_funding_cost_usd": int(eof_t["funding_e8"]) / 1e8,
            "eof_net_usd": int(eof_t["net_e8"]) / 1e8,
            "eof_net_bps": float(eof_t["net_bps"]),
            "milestones": milestones,
        }

    # 6. All EndOfStreamMtm trades in M0/M1/M2
    eof_rows: list[dict[str, Any]] = []
    for arm in ACTIVE_ARMS:
        for tier in TIERS_ORDER:
            sub = [t for t in trades if t["arm"] == arm and t["tier"] == tier and t["exit_reason"] == "EndOfStreamMtm"]
            for t in sorted(sub, key=lambda x: x["symbol"]):
                eof_rows.append(
                    {
                        "arm": arm,
                        "tier": tier,
                        "symbol": t["symbol"],
                        "side": t["side"],
                        "age_secs": float(t["hold_secs"]),
                        "age_h": float(t["hold_secs"]) / 3600.0,
                        "notional_usd": trade_notional_e8(t) / 1e8,
                        "fill_ratio": fill_ratio(t),
                        "entry_px": int(t["entry_px_e8"]) / 1e8,
                        "exit_px": int(t["exit_px_e8"]) / 1e8,
                        "gross_usd": int(t["gross_e8"]) / 1e8,
                        "fee_usd": int(t["fees_e8"]) / 1e8,
                        "funding_cost_usd": int(t["funding_e8"]) / 1e8,
                        "net_usd": int(t["net_e8"]) / 1e8,
                        "net_bps": float(t["net_bps"]),
                    }
                )

    # 7. Penultimate (#2521) & Last (#2522) pulse MTM vs EOF final wallet
    p_penult = pulses[-2]
    p_last = pulses[-1]
    mtm_vs_eof: list[dict[str, Any]] = []
    for arm in ARMS_ORDER:
        for tier in TIERS_ORDER:
            s_pen = next(s for s in p_penult["snapshots"] if s["arm"] == arm and s["tier"] == tier)
            s_last = next(s for s in p_last["snapshots"] if s["arm"] == arm and s["tier"] == tier)
            s_fin = sum_map[(arm, tier)]
            mid_non_eof = [
                t
                for t in trades
                if t["arm"] == arm
                and t["tier"] == tier
                and int(t["ts_ns"]) > int(p_last["ts_ns"])
                and t["exit_reason"] != "EndOfStreamMtm"
            ]
            eof_cnt = sum(
                1 for t in trades if t["arm"] == arm and t["tier"] == tier and t["exit_reason"] == "EndOfStreamMtm"
            )
            mtm_vs_eof.append(
                {
                    "arm": arm,
                    "tier": tier,
                    "penult_utc": fmt_utc(int(p_penult["ts_ns"])),
                    "penult_mtm_usd": int(s_pen["equity_mtm_e8"]) / 1e8,
                    "last_utc": fmt_utc(int(p_last["ts_ns"])),
                    "last_wallet_usd": int(s_last["wallet_e8"]) / 1e8,
                    "last_upnl_usd": int(s_last["unrealized_pnl_e8"]) / 1e8,
                    "last_mtm_usd": int(s_last["equity_mtm_e8"]) / 1e8,
                    "eof_utc": fmt_utc(eof_ts),
                    "eof_final_wallet_usd": int(s_fin["wallet_e8"]) / 1e8,
                    "diff_last_to_eof_usd": (int(s_fin["wallet_e8"]) - int(s_last["equity_mtm_e8"])) / 1e8,
                    "diff_penult_to_eof_usd": (int(s_fin["wallet_e8"]) - int(s_pen["equity_mtm_e8"])) / 1e8,
                    "mid_non_eof_closes": len(mid_non_eof),
                    "mid_non_eof_net_usd": sum(int(t["net_e8"]) for t in mid_non_eof) / 1e8,
                    "eof_closes_count": eof_cnt,
                }
            )

    return {
        "m2_sessions": m2_sessions,
        "m2_hourly": m2_hourly,
        "fill_ratio_curves": fill_curves,
        "m2_divergence_decomposition": m2_div,
        "max_dd_all_8": maxdd_rows,
        "pendle_m2_trajectory": pendle_traj,
        "eof_closes_m012": eof_rows,
        "pulse_mtm_vs_eof": mtm_vs_eof,
    }


def audit_3_funding(
    trades: list[dict[str, Any]],
    pulses: list[dict[str, Any]],
) -> dict[str, Any]:
    """Audit #3: Funding erosion & net losses in TakeProfitSv + C03 8h rollover audit."""
    tp_funding_rows: list[dict[str, Any]] = []
    tp_funding_summary: list[dict[str, Any]] = []

    for arm in ACTIVE_ARMS:
        sub = [
            t
            for t in trades
            if t["arm"] == arm and t["exit_reason"] == "TakeProfitSv" and int(t["funding_e8"]) != 0
        ]
        paid = [t for t in sub if int(t["funding_e8"]) > 0]
        rebate = [t for t in sub if int(t["funding_e8"]) < 0]
        net_loss = [t for t in sub if int(t["net_e8"]) <= 0]
        eroded_gt20 = []
        for t in paid:
            pre_fund = int(t["gross_e8"]) - int(t["fees_e8"])
            if pre_fund <= 0 or int(t["funding_e8"]) / pre_fund > 0.20:
                eroded_gt20.append(t)

        # Tier-wise and combined stats
        for tier in TIERS_ORDER:
            tsub = [t for t in sub if t["tier"] == tier]
            tpaid = [t for t in paid if t["tier"] == tier]
            treb = [t for t in rebate if t["tier"] == tier]
            tneg = [t for t in net_loss if t["tier"] == tier]
            tero = [t for t in eroded_gt20 if t["tier"] == tier]
            paid_not = sum(trade_notional_e8(t) for t in tpaid)
            all_not = sum(trade_notional_e8(t) for t in tsub)
            paid_e8 = sum(int(t["funding_e8"]) for t in tpaid)
            net_fund_e8 = sum(int(t["funding_e8"]) for t in tsub)
            tp_funding_summary.append(
                {
                    "arm": arm,
                    "tier": tier,
                    "n_tp_funding_nonzero": len(tsub),
                    "n_paid": len(tpaid),
                    "n_rebate": len(treb),
                    "n_net_loss": len(tneg),
                    "n_eroded_gt20pct": len(tero),
                    "funding_paid_usd": paid_e8 / 1e8,
                    "funding_paid_bps_on_paid": (paid_e8 / paid_not * 10000.0) if paid_not else 0.0,
                    "funding_net_cost_usd": net_fund_e8 / 1e8,
                    "funding_net_cost_bps": (net_fund_e8 / all_not * 10000.0) if all_not else 0.0,
                }
            )

        for t in sub:
            pre_fund_e8 = int(t["gross_e8"]) - int(t["fees_e8"])
            erosion_pct = (int(t["funding_e8"]) / pre_fund_e8 * 100.0) if pre_fund_e8 > 0 else 999.0
            enot_e8 = trade_notional_e8(t)
            tp_funding_rows.append(
                {
                    "arm": arm,
                    "tier": t["tier"],
                    "symbol": t["symbol"],
                    "side": t["side"],
                    "close_utc": fmt_utc(int(t["ts_ns"])),
                    "hold_h": float(t["hold_secs"]) / 3600.0,
                    "notional_usd": enot_e8 / 1e8,
                    "gross_usd": int(t["gross_e8"]) / 1e8,
                    "fees_usd": int(t["fees_e8"]) / 1e8,
                    "funding_cost_usd": int(t["funding_e8"]) / 1e8,
                    "funding_bps": int(t["funding_e8"]) / enot_e8 * 10000.0,
                    "net_usd": int(t["net_e8"]) / 1e8,
                    "net_bps": float(t["net_bps"]),
                    "erosion_pct": erosion_pct,
                    "is_net_loss": int(t["net_e8"]) <= 0,
                    "is_eroded_gt20pct": int(t["funding_e8"]) > 0 and erosion_pct > 20.0,
                }
            )

    # C03 verification across all pulses
    prev_fund: dict[tuple[str, str], int] = {}
    non_8h_jumps = []
    cut_pulse_indices: dict[int, int] = {}
    for p in pulses:
        pidx = p["_idx"]
        ts_ns = int(p["ts_ns"])
        d = ns_to_dt(ts_ns)
        for sn in p["snapshots"]:
            k = (sn["arm"], sn["tier"])
            cur_f = int(sn["funding_e8"])
            if k in prev_fund and cur_f != prev_fund[k]:
                # Match to nearest cut_ns within [0, 120s]
                matched_cut = [i for i, cns in enumerate(CUT_NS) if 0 <= ts_ns - cns <= 120_000_000_000]
                if not matched_cut:
                    non_8h_jumps.append({"pulse_idx": pidx, "utc": fmt_utc(ts_ns), "arm": k[0], "tier": k[1], "df": cur_f - prev_fund[k]})
                else:
                    cut_pulse_indices[matched_cut[0]] = pidx
            prev_fund[k] = cur_f

    cut_anomalies = []
    for t in trades:
        if t["arm"] == "M3AntiLossSprtBounded":
            continue
        ets = int(t["entry_ts_ns_exact"])
        xts = int(t["ts_ns"])
        crossed = sum(1 for cns in CUT_NS if ets <= cns <= xts)
        if (crossed > 0 and int(t["funding_e8"]) == 0) or (crossed == 0 and int(t["funding_e8"]) != 0):
            cut_anomalies.append(
                {
                    "arm": t["arm"],
                    "tier": t["tier"],
                    "symbol": t["symbol"],
                    "side": t["side"],
                    "cuts_crossed": crossed,
                    "funding_e8": int(t["funding_e8"]),
                }
            )

    c03_cuts_detail = []
    for ci, pidx in sorted(cut_pulse_indices.items()):
        cns = CUT_NS[ci]
        p_prev = pulses[pidx - 1]
        p_cur = pulses[pidx]
        for arm in ACTIVE_ARMS:
            for tier in TIERS_ORDER:
                sn_p = next(s for s in p_prev["snapshots"] if s["arm"] == arm and s["tier"] == tier)
                sn_c = next(s for s in p_cur["snapshots"] if s["arm"] == arm and s["tier"] == tier)
                df = int(sn_c["funding_e8"]) - int(sn_p["funding_e8"])
                ops_cur = [
                    op
                    for op in p_cur["open_positions"]
                    if op["arm"] == arm and op["tier"] == tier and int(op["entry_ts_ns"]) <= cns
                ]
                cur_keys = {(op["symbol"], op["side"], int(op["entry_ts_ns"])) for op in ops_cur}
                ops_prev = {
                    (op["symbol"], op["side"], int(op["entry_ts_ns"])): op
                    for op in p_prev["open_positions"]
                    if op["arm"] == arm and op["tier"] == tier
                }
                signed_not_e8 = 0.0
                for op in ops_cur:
                    # Use qty from p_prev if partial exit occurred after cns (when entry existed in p_prev)
                    pk = (op["symbol"], op["side"], int(op["entry_ts_ns"]))
                    q = int(ops_prev[pk]["qty_e8"]) if pk in ops_prev else int(op["qty_e8"])
                    sign = 1.0 if op["side"] == "Long" else -1.0
                    signed_not_e8 += sign * (int(op["mark_px_e8"]) * q / 1e8)
                for pk, op in ops_prev.items():
                    if pk not in cur_keys:
                        closed_after = any(
                            t["arm"] == arm
                            and t["tier"] == tier
                            and t["symbol"] == op["symbol"]
                            and t["side"] == op["side"]
                            and abs(int(op["entry_ts_ns"]) - int(t["entry_ts_ns_exact"])) <= 5_000_000
                            and int(t["ts_ns"]) >= cns
                            for t in trades
                        )
                        if closed_after:
                            sign = 1.0 if op["side"] == "Long" else -1.0
                            signed_not_e8 += sign * (int(op["mark_px_e8"]) * int(op["qty_e8"]) / 1e8)
                imp_bps = (df / signed_not_e8 * 10000.0) if abs(signed_not_e8) > 1e6 else 0.0
                c03_cuts_detail.append(
                    {
                        "cut_utc": CUT_TIMESTAMPS_UTC[ci].strftime("%Y-%m-%d %H:%MZ"),
                        "pulse_idx": pidx,
                        "arm": arm,
                        "tier": tier,
                        "obs_df_usd": df / 1e8,
                        "exp_1bp_usd": signed_not_e8 * 0.0001 / 1e8,
                        "implied_rate_bps": imp_bps,
                    }
                )

    return {
        "tp_funding_summary": tp_funding_summary,
        "tp_funding_trades": tp_funding_rows,
        "c03_non_8h_jumps": non_8h_jumps,
        "c03_trade_vs_cut_anomalies": cut_anomalies,
        "c03_cuts_detail": c03_cuts_detail,
    }


def audit_4_stubs(trades: list[dict[str, Any]]) -> dict[str, Any]:
    """Audit #4: Stub-fill slot hijacking (< 15% and < 25% of target clip)."""
    summary_rows: list[dict[str, Any]] = []
    top10_by_arm_tier: dict[str, list[dict[str, Any]]] = {}
    all_stubs_15: list[dict[str, Any]] = []

    for arm in ACTIVE_ARMS:
        for tier in TIERS_ORDER:
            sub = [t for t in trades if t["arm"] == arm and t["tier"] == tier]
            tot_sh = sum(float(t["hold_secs"]) for t in sub) / 3600.0
            s15 = [t for t in sub if fill_ratio(t) < 0.15]
            s25 = [t for t in sub if fill_ratio(t) < 0.25]
            sh15 = sum(float(t["hold_secs"]) for t in s15) / 3600.0
            sh25 = sum(float(t["hold_secs"]) for t in s25) / 3600.0
            summary_rows.append(
                {
                    "arm": arm,
                    "tier": tier,
                    "n_total": len(sub),
                    "total_slot_hours": tot_sh,
                    "n_lt_15pct": len(s15),
                    "slot_hours_lt_15pct": sh15,
                    "pct_slot_hours_lt_15pct": (sh15 / tot_sh * 100.0) if tot_sh > 0 else 0.0,
                    "net_usd_lt_15pct": sum(int(t["net_e8"]) for t in s15) / 1e8,
                    "n_lt_25pct": len(s25),
                    "slot_hours_lt_25pct": sh25,
                    "pct_slot_hours_lt_25pct": (sh25 / tot_sh * 100.0) if tot_sh > 0 else 0.0,
                    "net_usd_lt_25pct": sum(int(t["net_e8"]) for t in s25) / 1e8,
                }
            )
            ranked = sorted(s15, key=lambda x: float(x["hold_secs"]), reverse=True)
            rows_fmt = []
            for t in ranked:
                r = {
                    "arm": arm,
                    "tier": tier,
                    "symbol": t["symbol"],
                    "side": t["side"],
                    "fill_ratio": fill_ratio(t),
                    "notional_usd": trade_notional_e8(t) / 1e8,
                    "hold_secs": float(t["hold_secs"]),
                    "hold_h": float(t["hold_secs"]) / 3600.0,
                    "hold_hms": fmt_hms(float(t["hold_secs"])),
                    "net_usd": int(t["net_e8"]) / 1e8,
                    "net_bps": float(t["net_bps"]),
                    "exit_reason": t["exit_reason"],
                    "close_utc": fmt_utc(int(t["ts_ns"])),
                }
                rows_fmt.append(r)
                all_stubs_15.append(r)
            top10_by_arm_tier[f"{arm}|{tier}"] = rows_fmt[:10]

    all_stubs_15.sort(key=lambda x: x["hold_secs"], reverse=True)
    return {
        "summary": summary_rows,
        "top10_global_lt_15pct": all_stubs_15[:10],
        "top10_by_arm_tier": top10_by_arm_tier,
    }


def audit_5_symbols(
    trades: list[dict[str, Any]],
    sym_props: dict[str, dict[str, Any]],
    duration_hours: float,
) -> dict[str, Any]:
    """Audit #5: 12-symbol breakdown for M2 (plus M0/M1 summary) & physical correlations."""
    symbols = sorted(sym_props.keys())
    tables_by_arm_tier: dict[str, list[dict[str, Any]]] = {}
    corrs: dict[str, dict[str, float]] = {}

    for arm in ACTIVE_ARMS:
        for tier in TIERS_ORDER:
            rows = []
            for sym in symbols:
                sub = [t for t in trades if t["arm"] == arm and t["tier"] == tier and t["symbol"] == sym]
                tp = [t for t in sub if t["exit_reason"] == "TakeProfitSv"]
                eof = [t for t in sub if t["exit_reason"] == "EndOfStreamMtm"]
                holds = [float(t["hold_secs"]) for t in sub]
                maes = [float(t["mae_1m_bps"]) for t in sub]
                ratios = [fill_ratio(t) for t in sub]
                not_tp = sum(trade_notional_e8(t) for t in tp)
                net_tp = sum(int(t["net_e8"]) for t in tp)
                net_eof = sum(int(t["net_e8"]) for t in eof)
                sp = sym_props[sym]
                rows.append(
                    {
                        "symbol": sym,
                        "tick_bps": sp["tick_bps"],
                        "tick_size_usd": sp["tick_size_usd"],
                        "freq_per_h": len(sub) / duration_hours,
                        "n_total": len(sub),
                        "n_tp": len(tp),
                        "n_eof": len(eof),
                        "net_tp_usd": net_tp / 1e8,
                        "net_eof_usd": net_eof / 1e8,
                        "net_total_usd": (net_tp + net_eof) / 1e8,
                        "avg_bps_tp": (net_tp / not_tp * 10000.0) if not_tp else 0.0,
                        "hmed_secs": ring_quantile(holds, 0.50) if holds else 0.0,
                        "hp95_secs": ring_quantile(holds, 0.95) if holds else 0.0,
                        "mae95_1m_bps": ring_quantile(maes, 0.95) if maes else 0.0,
                        "max_mae_1m_bps": max(maes) if maes else 0.0,
                        "mean_fill_ratio": statistics.fmean(ratios) if ratios else 0.0,
                        "stub_count_lt_15pct": sum(1 for r in ratios if r < 0.15),
                    }
                )
            key = f"{arm}|{tier}"
            tables_by_arm_tier[key] = rows
            if arm == "M2GreenOptSv":
                ticks = [r["tick_bps"] for r in rows]
                freqs = [r["freq_per_h"] for r in rows]
                nets = [r["net_total_usd"] for r in rows]
                net_tps = [r["net_tp_usd"] for r in rows]
                avg_bps = [r["avg_bps_tp"] for r in rows]
                mfill = [r["mean_fill_ratio"] for r in rows]
                corrs[tier] = {
                    "pearson_tick_bps_vs_avg_bps_tp": pearson_corr(ticks, avg_bps),
                    "spearman_tick_bps_vs_avg_bps_tp": spearman_corr(ticks, avg_bps),
                    "pearson_tick_bps_vs_net_total_usd": pearson_corr(ticks, nets),
                    "spearman_tick_bps_vs_net_total_usd": spearman_corr(ticks, nets),
                    "pearson_tick_bps_vs_freq": pearson_corr(ticks, freqs),
                    "spearman_tick_bps_vs_freq": spearman_corr(ticks, freqs),
                    "pearson_freq_vs_net_tp_usd": pearson_corr(freqs, net_tps),
                    "spearman_freq_vs_net_tp_usd": spearman_corr(freqs, net_tps),
                    "pearson_freq_vs_net_total_usd": pearson_corr(freqs, nets),
                    "spearman_freq_vs_net_total_usd": spearman_corr(freqs, nets),
                    "pearson_tick_bps_vs_mean_fill": pearson_corr(ticks, mfill),
                }

    return {
        "symbol_static_props": sym_props,
        "tables_by_arm_tier": tables_by_arm_tier,
        "m2_correlations": corrs,
    }


def audit_6_m3_postmortem(
    trades: list[dict[str, Any]],
    pulses: list[dict[str, Any]],
) -> dict[str, Any]:
    """Audit #6: M3 8,033 trades breakdown by ExitReason and < $4.20 anomaly timeline."""
    m3_breakdown: dict[str, list[dict[str, Any]]] = {}
    for tier in TIERS_ORDER:
        sub = [t for t in trades if t["arm"] == "M3AntiLossSprtBounded" and t["tier"] == tier]
        n_tot = len(sub)
        by_r: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for t in sub:
            by_r[t["exit_reason"]].append(t)
        rows = []
        for reason, rsub in sorted(by_r.items(), key=lambda x: len(x[1]), reverse=True):
            holds = [float(t["hold_secs"]) for t in rsub]
            r_not = sum(trade_notional_e8(t) for t in rsub)
            r_net = sum(int(t["net_e8"]) for t in rsub)
            rows.append(
                {
                    "exit_reason": reason,
                    "n": len(rsub),
                    "pct": len(rsub) / n_tot * 100.0,
                    "gross_usd": sum(int(t["gross_e8"]) for t in rsub) / 1e8,
                    "fees_usd": sum(int(t["fees_e8"]) for t in rsub) / 1e8,
                    "funding_cost_usd": sum(int(t["funding_e8"]) for t in rsub) / 1e8,
                    "net_usd": r_net / 1e8,
                    "avg_bps_weighted": (r_net / r_not * 10000.0) if r_not else 0.0,
                    "mean_trade_bps": statistics.fmean(float(t["net_bps"]) for t in rsub),
                    "hmed_secs": ring_quantile(holds, 0.50),
                    "hp95_secs": ring_quantile(holds, 0.95),
                }
            )
        m3_breakdown[tier] = rows

    # Timeline 20:50Z -> EOF for M3 Micro64
    t_cut = int(dt.datetime(2026, 12, 9, 20, 50, 0, tzinfo=dt.timezone.utc).timestamp() * 1e9)
    late_pulses = []
    for p in pulses:
        if int(p["ts_ns"]) >= t_cut:
            sn = next(s for s in p["snapshots"] if s["arm"] == "M3AntiLossSprtBounded" and s["tier"] == "Micro64")
            ops = [op for op in p["open_positions"] if op["arm"] == "M3AntiLossSprtBounded" and op["tier"] == "Micro64"]
            late_pulses.append(
                {
                    "pulse_idx": p["_idx"],
                    "utc": fmt_utc(int(p["ts_ns"])),
                    "wallet_usd": int(sn["wallet_e8"]) / 1e8,
                    "equity_mtm_usd": int(sn["equity_mtm_e8"]) / 1e8,
                    "active_slots": int(sn["active_slots"]),
                    "resting_entries": int(sn["resting_entries"]),
                    "trades_closed": int(sn["trades_closed"]),
                    "skipped_min_notional_count": int(sn["skipped_min_notional_count"]),
                    "slot_cap_vetoes": int(sn["veto_breakdown"]["slot_cap"]),
                    "open_positions": [
                        {
                            "symbol": op["symbol"],
                            "side": op["side"],
                            "notional_usd": (int(op["entry_px_e8"]) * int(op["qty_e8"])) / 1e16,
                            "entry_utc": fmt_utc(int(op["entry_ts_ns"]), with_ns=True),
                        }
                        for op in ops
                    ],
                }
            )

    late_trades = []
    for t in trades:
        if t["arm"] == "M3AntiLossSprtBounded" and t["tier"] == "Micro64" and int(t["ts_ns"]) >= t_cut:
            late_trades.append(
                {
                    "entry_utc": fmt_utc(int(t["entry_ts_ns_exact"]), with_ns=True),
                    "close_utc": fmt_utc(int(t["ts_ns"]), with_ns=True),
                    "symbol": t["symbol"],
                    "side": t["side"],
                    "notional_usd": trade_notional_e8(t) / 1e8,
                    "margin_usd": trade_notional_e8(t) / 5e8,
                    "net_usd": int(t["net_e8"]) / 1e8,
                    "wallet_after_usd": int(t["wallet_after_e8"]) / 1e8,
                    "hold_secs": float(t["hold_secs"]),
                    "exit_reason": t["exit_reason"],
                }
            )

    return {
        "m3_breakdown": m3_breakdown,
        "m3_micro64_late_pulses": late_pulses,
        "m3_micro64_late_trades": late_trades,
    }


def annex_7_1_mae_tail(trades: list[dict[str, Any]]) -> dict[str, Any]:
    """Annex 7.1: M2 MAE_1m tail distribution vs 2.31% BE & counterfactual -350 bps stop."""
    thresholds = [200, 250, 300, 350, 400, 500]
    out: dict[str, Any] = {}
    for tier in TIERS_ORDER:
        sub = [t for t in trades if t["arm"] == "M2GreenOptSv" and t["tier"] == tier]
        n = len(sub)
        rows = []
        for thr in thresholds:
            hit = [t for t in sub if float(t["mae_1m_bps"]) >= thr]
            tp_hit = [t for t in hit if t["exit_reason"] == "TakeProfitSv"]
            eof_hit = [t for t in hit if t["exit_reason"] == "EndOfStreamMtm"]
            # Counterfactual impact of hard stop at -thr bps (exit taker 5.5 bps + entry 2.0 bps = -(thr+7.5) bps, minus funding)
            cf_delta_usd = 0.0
            for t in hit:
                enot = trade_notional_e8(t) / 1e8
                stop_net_usd = enot * (-(thr + 7.5) / 10000.0) - int(t["funding_e8"]) / 1e8
                actual_net_usd = int(t["net_e8"]) / 1e8
                cf_delta_usd += stop_net_usd - actual_net_usd
            rows.append(
                {
                    "threshold_bps": thr,
                    "n_hit": len(hit),
                    "rate_pct": len(hit) / n * 100.0,
                    "n_reverted_tp": len(tp_hit),
                    "tp_net_usd": sum(int(t["net_e8"]) for t in tp_hit) / 1e8,
                    "n_trapped_eof": len(eof_hit),
                    "eof_net_usd": sum(int(t["net_e8"]) for t in eof_hit) / 1e8,
                    "counterfactual_hard_stop_delta_usd": cf_delta_usd,
                }
            )
        ge200 = sorted(
            [
                {
                    "symbol": t["symbol"],
                    "side": t["side"],
                    "exit_reason": t["exit_reason"],
                    "mae_1m_bps": float(t["mae_1m_bps"]),
                    "hold_h": float(t["hold_secs"]) / 3600.0,
                    "notional_usd": trade_notional_e8(t) / 1e8,
                    "net_usd": int(t["net_e8"]) / 1e8,
                    "net_bps": float(t["net_bps"]),
                }
                for t in sub
                if float(t["mae_1m_bps"]) >= 200.0
            ],
            key=lambda x: x["mae_1m_bps"],
            reverse=True,
        )
        out[tier] = {"n_total": n, "be_350bps_pct": 2.31, "thresholds": rows, "trades_ge_200bps": ge200}
    return out


def annex_7_2_c01_imbalance(
    trades: list[dict[str, Any]],
    pulses: list[dict[str, Any]],
) -> dict[str, Any]:
    """Annex 7.2: Empirical C01 imbalance frequency & counterfactual 3L/3S hard cap."""
    out: dict[str, Any] = {}
    n_pulses = len(pulses)
    for tier in TIERS_ORDER:
        imbal_hist: Counter[int] = Counter()
        max_l = 0
        max_s = 0
        for p in pulses:
            sn = next(s for s in p["snapshots"] if s["arm"] == "M2GreenOptSv" and s["tier"] == tier)
            nl = int(sn["active_longs"])
            ns = int(sn["active_shorts"])
            imbal_hist[abs(nl - ns)] += 1
            max_l = max(max_l, nl)
            max_s = max(max_s, ns)

        # Sequential causal slot replay for hard 3L / 3S cap over observed M2 trades
        m2_tr = sorted(
            [t for t in trades if t["arm"] == "M2GreenOptSv" and t["tier"] == tier],
            key=lambda x: (int(x["entry_ts_ns_exact"]), int(x["ts_ns"])),
        )
        active_longs: list[int] = []
        active_shorts: list[int] = []
        kept_tp, kept_eof, blocked_tp, blocked_eof = [], [], [], []
        for t in m2_tr:
            ets = int(t["entry_ts_ns_exact"])
            xts = int(t["ts_ns"])
            active_longs = [ex for ex in active_longs if ex > ets]
            active_shorts = [ex for ex in active_shorts if ex > ets]
            if t["side"] == "Long":
                allowed = len(active_longs) < 3
            else:
                allowed = len(active_shorts) < 3
            if allowed:
                if t["side"] == "Long":
                    active_longs.append(xts)
                else:
                    active_shorts.append(xts)
                if t["exit_reason"] == "TakeProfitSv":
                    kept_tp.append(t)
                else:
                    kept_eof.append(t)
            else:
                if t["exit_reason"] == "TakeProfitSv":
                    blocked_tp.append(t)
                else:
                    blocked_eof.append(t)

        ge3 = sum(v for k, v in imbal_hist.items() if k >= 3)
        ge4 = sum(v for k, v in imbal_hist.items() if k >= 4)
        ge5 = sum(v for k, v in imbal_hist.items() if k >= 5)
        out[tier] = {
            "pulses_total": n_pulses,
            "max_n_long": max_l,
            "max_n_short": max_s,
            "histogram_abs_diff": {str(k): imbal_hist[k] for k in sorted(imbal_hist)},
            "pct_ge_3": ge3 / n_pulses * 100.0,
            "pct_ge_4": ge4 / n_pulses * 100.0,
            "pct_ge_5": ge5 / n_pulses * 100.0,
            "count_ge_3": ge3,
            "count_ge_4": ge4,
            "count_ge_5": ge5,
            "hard_3l_3s_replay": {
                "total_entries": len(m2_tr),
                "kept_n": len(kept_tp) + len(kept_eof),
                "kept_tp_n": len(kept_tp),
                "kept_eof_n": len(kept_eof),
                "kept_net_usd": (sum(int(t["net_e8"]) for t in kept_tp) + sum(int(t["net_e8"]) for t in kept_eof)) / 1e8,
                "blocked_n": len(blocked_tp) + len(blocked_eof),
                "blocked_tp_n": len(blocked_tp),
                "blocked_tp_net_usd": sum(int(t["net_e8"]) for t in blocked_tp) / 1e8,
                "blocked_eof_n": len(blocked_eof),
                "blocked_eof_net_usd": sum(int(t["net_e8"]) for t in blocked_eof) / 1e8,
                "blocked_total_net_usd": (sum(int(t["net_e8"]) for t in blocked_tp) + sum(int(t["net_e8"]) for t in blocked_eof)) / 1e8,
                "blocked_trades": [
                    {
                        "symbol": t["symbol"],
                        "side": t["side"],
                        "entry_utc": fmt_utc(int(t["entry_ts_ns_exact"])),
                        "exit_reason": t["exit_reason"],
                        "net_usd": int(t["net_e8"]) / 1e8,
                    }
                    for t in blocked_tp + blocked_eof
                ],
            },
        }
    return out


class OpcionAPlusLedger:
    """Exact E8 integer accounting simulator for Opcion A+ (zero-drift invariant)."""

    def __init__(self, tier: str, discrete_mode: bool) -> None:
        self.tier = tier
        self.discrete_mode = discrete_mode
        self.w0 = INITIAL_WALLET_E8[tier]
        self.op_wallet = self.w0
        self.sinking_fund = 0
        self.vault_pending = 0
        self.vault_locked = 0
        self.compound = 0
        self.deficit = 0
        self.realized_net = 0
        self.sweep_count = 0
        self.sweep_events: list[dict[str, Any]] = []
        self.max_drift = 0
        self.check_invariant()

    def w_op(self) -> int:
        return self.w0 + self.compound - self.deficit

    def b_mid(self) -> int:
        return (self.w_op() * 125) // 10_000

    def b_max(self) -> int:
        return (self.w_op() * 250) // 10_000

    def check_invariant(self) -> None:
        buckets_sum = (self.w0 - self.deficit) + self.compound + self.sinking_fund + self.vault_pending
        if buckets_sum != self.op_wallet:
            raise AssertionError(f"Bucket sum {buckets_sum} != op_wallet {self.op_wallet}")
        drift = abs((self.op_wallet + self.vault_locked - self.w0) - self.realized_net)
        if drift > self.max_drift:
            self.max_drift = drift
        if drift != 0:
            raise AssertionError(f"Opcion A+ drift != 0: {drift}")

    def apply_realized_delta(self, delta_e8: int) -> None:
        self.realized_net += delta_e8
        self.op_wallet += delta_e8
        if delta_e8 > 0:
            rem = delta_e8
            # Restore principal first if deficit > 0
            if self.deficit > 0:
                pay = min(rem, self.deficit)
                self.deficit -= pay
                rem -= pay
            # Step 1: B < B_mid (100% -> sinking_fund)
            bm = self.b_mid()
            if rem > 0 and self.sinking_fund < bm:
                x1 = min(rem, bm - self.sinking_fund)
                self.sinking_fund += x1
                rem -= x1
            # Step 2: B_mid <= B < B_max (50% -> sinking, 35% -> vault_pending, 15% -> compound)
            if rem > 0 and self.sinking_fund < self.b_max():
                # Binary search largest integer x2 in [0, rem] that keeps sinking_fund + s2 <= b_max(compound + c2)
                lo, hi, best_x = 0, rem, 0
                while lo <= hi:
                    mid = (lo + hi) // 2
                    s2 = (mid * 50) // 100
                    p2 = (mid * 35) // 100
                    c2 = mid - s2 - p2
                    b_after = self.sinking_fund + s2
                    bmax_after = ((self.w0 + self.compound + c2) * 250) // 10_000
                    if b_after <= bmax_after:
                        best_x = mid
                        lo = mid + 1
                    else:
                        hi = mid - 1
                if best_x > 0:
                    s2 = (best_x * 50) // 100
                    p2 = (best_x * 35) // 100
                    c2 = best_x - s2 - p2
                    self.sinking_fund += s2
                    self.vault_pending += p2
                    self.compound += c2
                    rem -= best_x
            # Step 3: B >= B_max (in V1.2 42h always Phase 1: vault_locked < W_0 -> 50% vp / 50% cmp)
            if rem > 0:
                if self.vault_locked < self.w0:
                    vp = rem // 2
                    cmp_add = rem - vp
                elif self.w_op() < self.w0 * 5:
                    vp = (rem * 35) // 100
                    cmp_add = rem - vp
                else:
                    vp = rem
                    cmp_add = 0
                self.vault_pending += vp
                self.compound += cmp_add
        elif delta_e8 < 0:
            loss = -delta_e8
            take_s = min(loss, self.sinking_fund)
            self.sinking_fund -= take_s
            loss -= take_s
            if loss > 0:
                take_c = min(loss, self.compound)
                self.compound -= take_c
                loss -= take_c
            if loss > 0:
                take_p = min(loss, self.vault_pending)
                self.vault_pending -= take_p
                loss -= take_p
            if loss > 0:
                self.deficit += loss
        self.check_invariant()

    def evaluate_mtm_sweep(self, upnl_e8: int, ts_ns: int, label: str) -> int:
        if self.op_wallet < self.w0 or self.deficit > 0 or self.vault_pending <= 0:
            return 0
        headroom = self.op_wallet + upnl_e8 - (self.w0 + self.compound)
        if headroom <= 0:
            return 0
        transfer_exact = min(self.vault_pending, headroom)
        if self.discrete_mode and transfer_exact < DISCRETE_SWEEP_MIN_E8[self.tier]:
            return 0
        if transfer_exact > 0:
            self.vault_pending -= transfer_exact
            self.vault_locked += transfer_exact
            self.op_wallet -= transfer_exact
            self.sweep_count += 1
            self.sweep_events.append(
                {
                    "utc": fmt_utc(ts_ns),
                    "label": label,
                    "transfer_usd": transfer_exact / 1e8,
                    "vault_locked_after_usd": self.vault_locked / 1e8,
                    "op_wallet_after_usd": self.op_wallet / 1e8,
                }
            )
            self.check_invariant()
        return transfer_exact

    def snapshot_dict(self) -> dict[str, Any]:
        return {
            "w0_usd": self.w0 / 1e8,
            "op_wallet_usd": self.op_wallet / 1e8,
            "sinking_fund_usd": self.sinking_fund / 1e8,
            "b_mid_usd": self.b_mid() / 1e8,
            "b_max_usd": self.b_max() / 1e8,
            "vault_pending_usd": self.vault_pending / 1e8,
            "vault_locked_usd": self.vault_locked / 1e8,
            "compound_usd": self.compound / 1e8,
            "deficit_usd": self.deficit / 1e8,
            "realized_net_usd": self.realized_net / 1e8,
            "sweep_count": self.sweep_count,
            "max_drift_e8": self.max_drift,
        }


def annex_7_3_opcion_a_and_pruning(
    trades: list[dict[str, Any]],
    pulses: list[dict[str, Any]],
    summary: dict[str, Any],
    op_obs: dict[tuple[str, str, str, str, int], list[dict[str, Any]]],
    trade_to_key: dict[int, tuple[str, str, str, str, int] | None],
) -> dict[str, Any]:
    """Annex 7.3: Opcion A+ accounting & Surgical Pruning Levels 0/1/2 + Strategy D on M2."""
    sum_map = {(p["arm"], p["tier"]): p for p in summary["portfolios"]}
    results: dict[str, Any] = {}

    for tier in TIERS_ORDER:
        w0_e8 = INITIAL_WALLET_E8[tier]
        c0_e8 = TARGET_CLIP_E8[tier]
        avg_w_e8 = int(round(float(sum_map[("M2GreenOptSv", tier)]["avg_win_usd"]) * 1e8))
        m2_tr = sorted(
            [t for t in trades if t["arm"] == "M2GreenOptSv" and t["tier"] == tier],
            key=lambda x: (int(x["ts_ns"]), x["_idx"]),
        )
        m2_tp_only = [t for t in m2_tr if t["exit_reason"] == "TakeProfitSv"]

        # Map trade id -> key and key -> trade
        key_to_trade: dict[tuple[str, str, str, str, int], dict[str, Any]] = {}
        for t in m2_tr:
            k = trade_to_key[t["_idx"]]
            if k is not None:
                key_to_trade[k] = t

        # Precompute M2 snapshots per pulse
        m2_pulse_snaps = [
            (
                p["_idx"],
                int(p["ts_ns"]),
                next(s for s in p["snapshots"] if s["arm"] == "M2GreenOptSv" and s["tier"] == tier),
                [op for op in p.get("open_positions", []) if op["arm"] == "M2GreenOptSv" and op["tier"] == tier],
            )
            for p in pulses
        ]

        # 1. Pure Opcion A+ overlay (no pruning): continuous vs discrete sweep, pre-EOF & post-EOF
        mode_out: dict[str, Any] = {}
        for discrete_flag, mode_name in [(False, "continuous_exact"), (True, "discrete_live_lot")]:
            led = OpcionAPlusLedger(tier, discrete_flag)
            t_ptr = 0
            pre_eof_snap: dict[str, Any] = {}
            for pidx, pts_ns, sn, _ in m2_pulse_snaps:
                while t_ptr < len(m2_tr) and int(m2_tr[t_ptr]["ts_ns"]) <= pts_ns:
                    led.apply_realized_delta(int(m2_tr[t_ptr]["net_e8"]))
                    t_ptr += 1
                led.evaluate_mtm_sweep(int(sn["unrealized_pnl_e8"]), pts_ns, f"pulse#{pidx}")
                if pidx == len(m2_pulse_snaps) - 1:
                    pre_eof_snap = led.snapshot_dict()
            # Apply remaining closes (including EOF)
            while t_ptr < len(m2_tr):
                led.apply_realized_delta(int(m2_tr[t_ptr]["net_e8"]))
                t_ptr += 1
            eof_ts = int(m2_tr[-1]["ts_ns"])
            led.evaluate_mtm_sweep(0, eof_ts, "EOF")
            post_eof_snap = led.snapshot_dict()
            mode_out[mode_name] = {
                "pre_eof_pulse2522": pre_eof_snap,
                "post_eof": post_eof_snap,
                "sweeps": led.sweep_events,
            }

        # 2. Level 0 — Anti-Stub (fill_ratio < 0.15, age > 1800s, cost <= 0.15 * AVG_W)
        lvl0_triggers = []
        lvl0_seen_keys: set[tuple[str, str, str, str, int]] = set()
        for pidx, pts_ns, _, ops in m2_pulse_snaps:
            for op in ops:
                k = (op["arm"], op["tier"], op["symbol"], op["side"], int(op["entry_ts_ns"]))
                if k in lvl0_seen_keys:
                    continue
                not_e8 = (int(op["entry_px_e8"]) * int(op["qty_e8"])) // 100_000_000
                fr = not_e8 / float(c0_e8)
                age_s = float(op["hold_secs"])
                cost_e8 = max(0, -int(op["upnl_e8"]))
                if fr < 0.15 and age_s > 1800.0 and cost_e8 <= 0.15 * avg_w_e8:
                    lvl0_seen_keys.add(k)
                    tr = key_to_trade[k]
                    lvl0_triggers.append(
                        {
                            "pulse_idx": pidx,
                            "trigger_utc": fmt_utc(pts_ns),
                            "symbol": op["symbol"],
                            "side": op["side"],
                            "fill_ratio": fr,
                            "notional_usd": not_e8 / 1e8,
                            "age_secs": age_s,
                            "cost_usd": cost_e8 / 1e8,
                            "limit_015_avg_w_usd": (0.15 * avg_w_e8) / 1e8,
                            "actual_exit_reason": tr["exit_reason"],
                            "actual_hold_h": float(tr["hold_secs"]) / 3600.0,
                            "saved_slot_h": max(0.0, float(tr["hold_secs"]) - age_s) / 3600.0,
                            "actual_net_usd": int(tr["net_e8"]) / 1e8,
                        }
                    )

        # Check all <15% stubs in M2 for comparison (why each did or did not trigger Level 0)
        lvl0_candidates_diag = []
        for t in m2_tr:
            fr = fill_ratio(t)
            if fr < 0.15:
                k = trade_to_key[t["_idx"]]
                max_cost_gt_1800 = None
                if k is not None:
                    after_30m = [o for o in op_obs[k] if o["hold_secs"] > 1800.0]
                    if after_30m:
                        max_cost_gt_1800 = min(max(0, -o["upnl_e8"]) for o in after_30m) / 1e8
                lvl0_candidates_diag.append(
                    {
                        "symbol": t["symbol"],
                        "side": t["side"],
                        "fill_ratio": fr,
                        "hold_h": float(t["hold_secs"]) / 3600.0,
                        "exit_reason": t["exit_reason"],
                        "net_usd": int(t["net_e8"]) / 1e8,
                        "min_cost_after_30m_usd": max_cost_gt_1800,
                        "triggered_lvl0": k in lvl0_seen_keys if k is not None else False,
                    }
                )

        # 3. Level 1 — Passive Breakeven-Decay (age > 8h & MAE > 120 bps -> +4bps+funding @ 12h, -10bps @ 24h)
        lvl1_eligible: list[dict[str, Any]] = []
        for k, obs_list in op_obs.items():
            if k[0] != "M2GreenOptSv" or k[1] != tier:
                continue
            tr = key_to_trade[k]
            sign = 1.0 if k[3] == "Long" else -1.0
            enot_e8 = trade_notional_e8(tr)
            # Estimate accrued funding_bps up to each pulse using cut timestamps
            run_mae = 0.0
            first_8h_idx = None
            first_12h_idx = None
            first_24h_idx = None
            touched_be4_after_8h = None
            touched_be4_after_12h = None
            touched_neg10_after_24h = None
            touched_neg10_net_after_24h = None
            max_ret_after_8h = -1e9
            max_ret_after_12h = -1e9
            max_ret_after_24h = -1e9
            for idx_o, o in enumerate(obs_list):
                run_mae = max(run_mae, o["adv_bps"])
                age_s = o["hold_secs"]
                # Accrued funding in bps at o['ts_ns']: ~ +1.00 bps * cuts_crossed * sign (exact ratio from trade if total cuts > 0)
                cuts_total = sum(1 for cns in CUT_NS if k[4] <= cns <= int(tr["ts_ns"]))
                cuts_now = sum(1 for cns in CUT_NS if k[4] <= cns <= o["ts_ns"])
                fund_bps_now = (
                    (int(tr["funding_e8"]) / enot_e8 * 10000.0) * (cuts_now / cuts_total)
                    if cuts_total > 0
                    else 0.0
                )
                target_be4 = 4.0 + fund_bps_now
                ret_net_be = o["ret_bps"]
                if age_s > 28800.0 and run_mae > 120.0:
                    if first_8h_idx is None:
                        first_8h_idx = idx_o
                    max_ret_after_8h = max(max_ret_after_8h, ret_net_be)
                    if touched_be4_after_8h is None and ret_net_be >= target_be4:
                        touched_be4_after_8h = fmt_utc(o["ts_ns"])
                if age_s > 43200.0 and run_mae > 120.0:
                    if first_12h_idx is None:
                        first_12h_idx = idx_o
                    max_ret_after_12h = max(max_ret_after_12h, ret_net_be)
                    if touched_be4_after_12h is None and ret_net_be >= target_be4:
                        touched_be4_after_12h = fmt_utc(o["ts_ns"])
                if age_s > 86400.0 and run_mae > 120.0:
                    if first_24h_idx is None:
                        first_24h_idx = idx_o
                    max_ret_after_24h = max(max_ret_after_24h, ret_net_be)
                    if touched_neg10_after_24h is None and ret_net_be >= -10.0:
                        touched_neg10_after_24h = fmt_utc(o["ts_ns"])
                    if touched_neg10_net_after_24h is None and (ret_net_be - 4.0 - fund_bps_now) >= -10.0:
                        touched_neg10_net_after_24h = fmt_utc(o["ts_ns"])
            if first_8h_idx is not None:
                lvl1_eligible.append(
                    {
                        "symbol": k[2],
                        "side": k[3],
                        "entry_utc": fmt_utc(k[4]),
                        "max_mae_1m_bps": run_mae,
                        "actual_exit_reason": tr["exit_reason"],
                        "actual_hold_h": float(tr["hold_secs"]) / 3600.0,
                        "actual_net_usd": int(tr["net_e8"]) / 1e8,
                        "eligible_gt_8h": first_8h_idx is not None,
                        "eligible_gt_12h": first_12h_idx is not None,
                        "eligible_gt_24h": first_24h_idx is not None,
                        "max_ret_after_8h_bps": max_ret_after_8h,
                        "touched_be4_after_8h_utc": touched_be4_after_8h,
                        "max_ret_after_12h_bps": max_ret_after_12h if first_12h_idx is not None else None,
                        "touched_be4_after_12h_utc": touched_be4_after_12h,
                        "max_ret_after_24h_bps": max_ret_after_24h if first_24h_idx is not None else None,
                        "touched_neg10_after_24h_utc": touched_neg10_after_24h,
                        "touched_neg10_net_after_24h_utc": touched_neg10_net_after_24h,
                    }
                )

        # 4. Level 2 — Surgical 1-by-1 Amputation (Base vs Sensitivity), coupled to Opcion A+ sinking_fund
        lvl2_results: dict[str, Any] = {}
        for variant_name, min_age_s, min_mae_bps in [
            ("base_6h_350bps", 21600.0, 350.0),
            ("sensitivity_4h_300bps", 14400.0, 300.0),
        ]:
            led_cf = OpcionAPlusLedger(tier, discrete_mode=False)
            pruned_keys: set[tuple[str, str, str, str, int]] = set()
            run_mae_by_key: dict[tuple[str, str, str, str, int], float] = defaultdict(float)
            pruned_events: list[dict[str, Any]] = []
            phys_blocked_events: dict[tuple[str, str, str, str, int], dict[str, Any]] = {}
            last_prune_ns = -1
            t_ptr = 0

            for pidx, pts_ns, sn, ops in m2_pulse_snaps:
                while t_ptr < len(m2_tr) and int(m2_tr[t_ptr]["ts_ns"]) <= pts_ns:
                    tk = trade_to_key[m2_tr[t_ptr]["_idx"]]
                    if tk is None or tk not in pruned_keys:
                        led_cf.apply_realized_delta(int(m2_tr[t_ptr]["net_e8"]))
                    t_ptr += 1

                # Evaluate physical & financial eligibility for open positions not yet pruned
                candidates = []
                for op in ops:
                    k = (op["arm"], op["tier"], op["symbol"], op["side"], int(op["entry_ts_ns"]))
                    if k in pruned_keys:
                        continue
                    sign = 1.0 if op["side"] == "Long" else -1.0
                    epx = int(op["entry_px_e8"])
                    mpx = int(op["mark_px_e8"])
                    lpx = int(op["liq_px_e8"])
                    adv_bps = max(0.0, -(sign * (mpx - epx) / epx * 10_000.0))
                    run_mae_by_key[k] = max(run_mae_by_key[k], adv_bps)
                    dist_liq_pct = (
                        ((mpx - lpx) / mpx * 100.0) if op["side"] == "Long" else ((lpx - mpx) / mpx * 100.0)
                    )
                    age_s = float(op["hold_secs"])
                    cost_e8 = max(0, -int(op["upnl_e8"]))
                    phys_ok = (age_s >= min_age_s and run_mae_by_key[k] >= min_mae_bps) or (dist_liq_pct <= 13.0)
                    if phys_ok:
                        cooldown_ok = (last_prune_ns < 0) or (pts_ns - last_prune_ns >= 900_000_000_000)
                        net_ok = (led_cf.realized_net - cost_e8) > 0
                        sf_ok = cost_e8 <= led_cf.sinking_fund
                        if cooldown_ok and net_ok and sf_ok:
                            candidates.append((dist_liq_pct, k, op, cost_e8, run_mae_by_key[k]))
                        elif k not in phys_blocked_events:
                            tr = key_to_trade[k]
                            phys_blocked_events[k] = {
                                "first_utc": fmt_utc(pts_ns),
                                "symbol": op["symbol"],
                                "side": op["side"],
                                "age_h": age_s / 3600.0,
                                "mae_1m_bps": run_mae_by_key[k],
                                "dist_liq_pct": dist_liq_pct,
                                "cost_usd": cost_e8 / 1e8,
                                "sinking_fund_usd": led_cf.sinking_fund / 1e8,
                                "realized_net_usd": led_cf.realized_net / 1e8,
                                "blocked_reason": (
                                    "cooldown"
                                    if not cooldown_ok
                                    else ("cost > sinking_fund" if not sf_ok else "net_post <= 0")
                                ),
                                "actual_exit_reason": tr["exit_reason"],
                                "actual_net_usd": int(tr["net_e8"]) / 1e8,
                            }

                if candidates:
                    candidates.sort(key=lambda c: c[0])  # smallest Dist_Liq %
                    dist_liq_pct, k, op, cost_e8, r_mae = candidates[0]
                    pruned_keys.add(k)
                    last_prune_ns = pts_ns
                    sf_before = led_cf.sinking_fund
                    rn_before = led_cf.realized_net
                    led_cf.apply_realized_delta(-cost_e8)
                    tr = key_to_trade[k]
                    pruned_events.append(
                        {
                            "pulse_idx": pidx,
                            "prune_utc": fmt_utc(pts_ns),
                            "symbol": op["symbol"],
                            "side": op["side"],
                            "age_h": float(op["hold_secs"]) / 3600.0,
                            "mae_1m_bps": r_mae,
                            "dist_liq_pct": dist_liq_pct,
                            "cost_usd": cost_e8 / 1e8,
                            "sinking_fund_before_usd": sf_before / 1e8,
                            "sinking_fund_after_usd": led_cf.sinking_fund / 1e8,
                            "realized_net_before_usd": rn_before / 1e8,
                            "realized_net_after_usd": led_cf.realized_net / 1e8,
                            "actual_exit_reason": tr["exit_reason"],
                            "actual_net_usd": int(tr["net_e8"]) / 1e8,
                            "counterfactual_delta_vs_actual_usd": (-cost_e8 - int(tr["net_e8"])) / 1e8,
                        }
                    )

                # Update open_upnl excluding pruned keys (approx by subtracting pruned open upnl from snapshot upnl)
                pruned_open_upnl = sum(
                    int(op["upnl_e8"])
                    for op in ops
                    if (op["arm"], op["tier"], op["symbol"], op["side"], int(op["entry_ts_ns"])) in pruned_keys
                )
                led_cf.evaluate_mtm_sweep(int(sn["unrealized_pnl_e8"]) - pruned_open_upnl, pts_ns, f"pulse#{pidx}")

            while t_ptr < len(m2_tr):
                tk = trade_to_key[m2_tr[t_ptr]["_idx"]]
                if tk is None or tk not in pruned_keys:
                    led_cf.apply_realized_delta(int(m2_tr[t_ptr]["net_e8"]))
                t_ptr += 1
            led_cf.evaluate_mtm_sweep(0, int(m2_tr[-1]["ts_ns"]), "EOF")

            lvl2_results[variant_name] = {
                "pruned_count": len(pruned_events),
                "pruned_events": pruned_events,
                "phys_qualified_but_blocked": list(phys_blocked_events.values()),
                "final_ledger_cf": led_cf.snapshot_dict(),
                "actual_final_net_usd": int(sum_map[("M2GreenOptSv", tier)]["realized_net_e8"]) / 1e8,
            }

        # 5. Strategy D (Optional): Equity Reset chronics-only (> 12h) when MTM_t >= W_0 * 1.015
        strat_d_thr_e8 = int(round(w0_e8 * 1.015))
        first_reset_pulse = None
        all_reset_pulses_n = 0
        for pidx, pts_ns, sn, ops in m2_pulse_snaps:
            if int(sn["equity_mtm_e8"]) >= strat_d_thr_e8:
                all_reset_pulses_n += 1
                if first_reset_pulse is None:
                    chronics = []
                    for op in ops:
                        if float(op["hold_secs"]) > 43200.0:
                            k = (op["arm"], op["tier"], op["symbol"], op["side"], int(op["entry_ts_ns"]))
                            tr = key_to_trade[k]
                            chronics.append(
                                {
                                    "symbol": op["symbol"],
                                    "side": op["side"],
                                    "age_h": float(op["hold_secs"]) / 3600.0,
                                    "cost_usd": max(0, -int(op["upnl_e8"])) / 1e8,
                                    "actual_exit_reason": tr["exit_reason"],
                                    "actual_net_usd": int(tr["net_e8"]) / 1e8,
                                }
                            )
                    first_reset_pulse = {
                        "pulse_idx": pidx,
                        "utc": fmt_utc(pts_ns),
                        "mtm_usd": int(sn["equity_mtm_e8"]) / 1e8,
                        "threshold_usd": strat_d_thr_e8 / 1e8,
                        "chronics_gt_12h": chronics,
                    }

        # Also list all M2 pulses where MTM >= W_0 * 1.015 AND there existed >= 1 chronic (> 12h)
        strat_d_with_chronics = []
        seen_chronic_keys: set[tuple[str, str, str, str, int]] = set()
        for pidx, pts_ns, sn, ops in m2_pulse_snaps:
            if int(sn["equity_mtm_e8"]) >= strat_d_thr_e8:
                for op in ops:
                    if float(op["hold_secs"]) > 43200.0:
                        k = (op["arm"], op["tier"], op["symbol"], op["side"], int(op["entry_ts_ns"]))
                        if k not in seen_chronic_keys:
                            seen_chronic_keys.add(k)
                            tr = key_to_trade[k]
                            strat_d_with_chronics.append(
                                {
                                    "first_pulse_idx": pidx,
                                    "first_utc": fmt_utc(pts_ns),
                                    "mtm_usd": int(sn["equity_mtm_e8"]) / 1e8,
                                    "symbol": op["symbol"],
                                    "side": op["side"],
                                    "age_h_at_trigger": float(op["hold_secs"]) / 3600.0,
                                    "cost_usd": max(0, -int(op["upnl_e8"])) / 1e8,
                                    "actual_exit_reason": tr["exit_reason"],
                                    "actual_net_usd": int(tr["net_e8"]) / 1e8,
                                }
                            )

        results[tier] = {
            "opcion_a_plus_overlay": mode_out,
            "level_0_anti_stub": {
                "triggers_count": len(lvl0_triggers),
                "triggers": lvl0_triggers,
                "all_lt_15pct_stubs_diag": lvl0_candidates_diag,
            },
            "level_1_passive_decay": {
                "eligible_gt_8h_count": len(lvl1_eligible),
                "eligible_gt_12h_count": sum(1 for x in lvl1_eligible if x["eligible_gt_12h"]),
                "eligible_gt_24h_count": sum(1 for x in lvl1_eligible if x["eligible_gt_24h"]),
                "items": lvl1_eligible,
            },
            "level_2_surgical_prune": lvl2_results,
            "strategy_d_equity_reset": {
                "threshold_usd": strat_d_thr_e8 / 1e8,
                "pulses_above_threshold": all_reset_pulses_n,
                "first_reset_pulse": first_reset_pulse,
                "unique_chronics_evacuable": strat_d_with_chronics,
            },
        }

    return results


def print_console_summary(report: dict[str, Any]) -> None:
    """Prints a concise human-readable verification summary to stdout."""
    meta = report["meta"]
    print(f"AUDIT_V12_FINAL | STATUS=PASS | DRIFT_E8={meta['global_max_abs_drift_e8']}")
    print(
        f"TRADES={meta['trades_total']} | PULSES={meta['pulses_total']} | "
        f"DURATION_H={meta['duration_hours']:.4f} | M012_AMBIG={meta['trajectory_meta']['m012_ambig_keys']}"
    )
    a1 = report["audit_1"]
    print(
        f"[AUDIT #1] Verdict={a1['verdict']} | eq_0ns={a1['zero_ns_count_all_arms']} | "
        f"lt_4ms={a1['lt_4ms_count_all_arms']} | "
        f"M2_Micro64_<1s={a1['m2_pnl_impact']['Micro64']['lt_1s_net_usd']:+.4f} "
        f"({a1['m2_pnl_impact']['Micro64']['lt_1s_pct_of_realized_net']:.2f}%) | "
        f"M2_Control2000_<1s={a1['m2_pnl_impact']['Control2000']['lt_1s_net_usd']:+.4f} "
        f"({a1['m2_pnl_impact']['Control2000']['lt_1s_pct_of_realized_net']:.2f}%)"
    )
    a2 = report["audit_2"]
    for t in TIERS_ORDER:
        d = a2["m2_divergence_decomposition"][t]
        print(
            f"[AUDIT #2] M2 {t:11s}: TP={d['tp_n']} (${d['tp_net_usd']:+.4f}, {d['tp_ret_pct']:+.2f}%) | "
            f"EOF={d['eof_n']} (${d['eof_net_usd']:+.4f}, {d['eof_ret_pct']:+.2f}%) | "
            f"TOTAL=${d['total_net_usd']:+.4f} ({d['total_ret_pct']:+.2f}%)"
        )
    a3 = report["audit_3"]
    print(
        f"[AUDIT #3] C03_non_8h_jumps={len(a3['c03_non_8h_jumps'])} | "
        f"C03_trade_anomalies={len(a3['c03_trade_vs_cut_anomalies'])}"
    )
    a4 = report["audit_4"]
    for r in a4["summary"]:
        if r["arm"] == "M2GreenOptSv":
            print(
                f"[AUDIT #4] M2 {r['tier']:11s}: stubs<15%={r['n_lt_15pct']} "
                f"({r['slot_hours_lt_15pct']:.2f}h/{r['total_slot_hours']:.2f}h="
                f"{r['pct_slot_hours_lt_15pct']:.2f}%), net=${r['net_usd_lt_15pct']:+.4f}"
            )
    a7 = report["annex_7"]
    for t in TIERS_ORDER:
        ov_c = a7["7_3_opcion_a_plus"][t]["opcion_a_plus_overlay"]["continuous_exact"]["post_eof"]
        ov_d = a7["7_3_opcion_a_plus"][t]["opcion_a_plus_overlay"]["discrete_live_lot"]["post_eof"]
        l2_b = a7["7_3_opcion_a_plus"][t]["level_2_surgical_prune"]["base_6h_350bps"]
        l2_s = a7["7_3_opcion_a_plus"][t]["level_2_surgical_prune"]["sensitivity_4h_300bps"]
        print(
            f"[ANNEX 7.3] {t:11s}: A+(cont) SF=${ov_c['sinking_fund_usd']:.4f} "
            f"VL=${ov_c['vault_locked_usd']:.4f} | A+(disc) VL=${ov_d['vault_locked_usd']:.4f} | "
            f"Lvl2_base={l2_b['pruned_count']} Lvl2_sens={l2_s['pruned_count']}"
        )


def run_audit(data_dir: Path) -> dict[str, Any]:
    """Executes the full deterministic V1.2 forensic audit pipeline."""
    hashes_report, summary, trades, pulses = verify_inputs_and_load(data_dir)
    op_obs, trade_to_key, sym_props, traj_meta = build_pulse_trajectories(trades, pulses, summary)

    t0_ns = min(int(t["entry_ts_ns_exact"]) for t in trades)
    t1_ns = max(int(t["ts_ns"]) for t in trades)
    duration_hours = (t1_ns - t0_ns) / 3.6e12

    report = {
        "meta": {
            "artifacts": hashes_report,
            "trades_total": len(trades),
            "pulses_total": len(pulses),
            "global_max_abs_drift_e8": int(summary["global_max_abs_drift_e8"]),
            "events_total": int(summary["events_total"]),
            "specs_loaded": int(summary["specs_loaded"]),
            "malformed_lines": int(summary["malformed_lines"]),
            "rtt_ms": float(summary["rtt_ms"]),
            "start_utc": fmt_utc(t0_ns, with_ns=True),
            "eof_utc": fmt_utc(t1_ns, with_ns=True),
            "duration_hours": duration_hours,
            "trajectory_meta": traj_meta,
        },
        "summary_portfolios": summary["portfolios"],
        "audit_1": audit_1_subsecond(trades, summary),
        "audit_2": audit_2_m2_and_portfolio(trades, pulses, summary, op_obs),
        "audit_3": audit_3_funding(trades, pulses),
        "audit_4": audit_4_stubs(trades),
        "audit_5": audit_5_symbols(trades, sym_props, duration_hours),
        "audit_6": audit_6_m3_postmortem(trades, pulses),
        "annex_7": {
            "7_1_mae_tail": annex_7_1_mae_tail(trades),
            "7_2_c01_imbalance": annex_7_2_c01_imbalance(trades, pulses),
            "7_3_opcion_a_plus": annex_7_3_opcion_a_and_pruning(trades, pulses, summary, op_obs, trade_to_key),
        },
    }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic V1.2 72h forensic audit")
    parser.add_argument("--data-dir", type=Path, default=Path("data_local"), help="Directory containing pilot72h_*")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional output path for full JSON dump")
    args = parser.parse_args(argv)

    report = run_audit(args.data_dir)
    print_console_summary(report)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"JSON_WRITTEN={args.json_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
