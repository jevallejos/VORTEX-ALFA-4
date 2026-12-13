#!/usr/bin/env python3
"""Offline read-only cross-audit of VORTEX-ALFA-3 forensic findings on VORTEX-ALFA-4.

Strictly SCAR-LOCK & stdlib-only:
- Zero network calls, zero mutation of `data_local/`, `src/`, or frozen scripts.
- O(1)-RAM streaming scanner for `queue_abort` (`echo_zero`) and `feeder_status` on large JSONL.
- Causal in-memory sealing (`close_ts_ns <= ls_ts`, `ts_ns <= ls_ts`) on `audit_v4_29h/`.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
import pathlib
import re
from statistics import NormalDist
import sys
import tempfile
from typing import Any

E8 = 100_000_000
BPS_DENOM = 10_000.0
NS_PER_SEC = 1_000_000_000
NS_PER_HOUR = 3_600 * NS_PER_SEC
MK60_IN_FLIGHT_WINDOW_NS = 65_000_000_000

ALL_ARMS: tuple[str, ...] = (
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
CANONICAL_ARMS: tuple[str, ...] = (
    "M3_Ref",
    "M1_Ref",
    "M1_CycleV1",
    "M4_Ref",
    "M4_CycleV1",
)
PARITY_ARMS: tuple[str, ...] = ("M3_Ref", "M1_Ref", "M4_Ref")
DIR_TO_ENUM: dict[str, str] = {a: a.replace("_", "") for a in ALL_ARMS}
ENUM_TO_DIR: dict[str, str] = {v: k for k, v in DIR_TO_ENUM.items()}
TIERS_ORDER: tuple[str, ...] = ("Micro64", "Tier500", "Control2000")
TIER_W0_E8: dict[str, int] = {
    "Micro64": 64 * E8,
    "Tier500": 500 * E8,
    "Control2000": 2_000 * E8,
}
EXIT_REASONS_ORDER: tuple[str, ...] = (
    "TakeProfitSv",
    "PruneAntiStub",
    "PruneEmergency",
    "IsolatedLiquidation",
)


def parse_universes_rs(path: pathlib.Path) -> dict[str, tuple[str, ...]]:
    """Extract exact symbol arrays directly from `src/domain/arms/universes.rs`."""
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
        syms = tuple(re.findall(r'"([A-Z0-9]+)"', m.group(1)))
        out[name] = syms
    if len(out["STANDARD_12"]) != 12 or len(out["EXTRA_6"]) != 6:
        raise ValueError("Unexpected universe size in universes.rs")
    if len(out["HIVOL_12"]) != 12 or len(out["UNIVERSE_18"]) != 18:
        raise ValueError("Unexpected HIVOL_12 or UNIVERSE_18 size in universes.rs")
    s12, e6, u18 = set(out["STANDARD_12"]), set(out["EXTRA_6"]), set(out["UNIVERSE_18"])
    if not s12.isdisjoint(e6):
        raise ValueError(f"STANDARD_12 and EXTRA_6 overlap unexpectedly: {s12 & e6}")
    if (s12 | e6) != u18:
        raise ValueError("UNIVERSE_18 != STANDARD_12 | EXTRA_6")
    return out


def resolve_vault_dir(snap_dir: pathlib.Path) -> pathlib.Path:
    sub = snap_dir / "vault_v4_168h"
    return sub if sub.is_dir() else snap_dir


def ns_to_utc_str(ts_ns: int) -> str:
    dt = datetime.fromtimestamp(ts_ns / NS_PER_SEC, tz=timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M:%S UTC")


def t_crit_holm(m_cum: int) -> float:
    """Exact mirror of `t_crit_holm` in `src/domain/stats.rs` (alpha = 0.01, floor = 3.50)."""
    if m_cum <= 0:
        raise ValueError("m_cum must be positive")
    z = NormalDist().inv_cdf(1.0 - 0.01 / (2.0 * float(m_cum)))
    return max(3.50, z)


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


def trimmed_mean(vals: list[float], frac: float = 0.05) -> float:
    if not vals:
        return math.nan
    s = sorted(vals)
    k = int(len(s) * frac)
    core = s[k : len(s) - k] if (len(s) - 2 * k) > 0 else s
    return float(sum(core) / len(core))


def stats_summary(vals: list[float]) -> dict[str, float]:
    n = len(vals)
    if n == 0:
        return {
            "n": 0,
            "mean": math.nan,
            "p25": math.nan,
            "p50": math.nan,
            "p75": math.nan,
            "iqr": math.nan,
            "trim5": math.nan,
        }
    p25 = quantile_linear(vals, 0.25)
    p50 = quantile_linear(vals, 0.50)
    p75 = quantile_linear(vals, 0.75)
    return {
        "n": float(n),
        "mean": float(sum(vals) / n),
        "p25": p25,
        "p50": p50,
        "p75": p75,
        "iqr": p75 - p25,
        "trim5": trimmed_mean(vals, 0.05),
    }


def dedup_rows_by_close_sec(
    rows: list[dict[str, Any]],
) -> tuple[int, int, float, list[dict[str, Any]]]:
    """Group multi-tier co-occurring closes by `(symbol, side, close_ts_ns // 1e9)`."""
    buckets: dict[tuple[str, str, int], list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        sec = int(r["close_ts_ns"]) // NS_PER_SEC
        buckets[(str(r["symbol"]), str(r["side"]), sec)].append(r)
    deduped: list[dict[str, Any]] = []
    for k in sorted(buckets):
        grp = buckets[k]
        mk60s = [float(x["mk60"]) for x in grp if x.get("mk60") is not None]
        deduped.append(
            {
                "symbol": k[0],
                "side": k[1],
                "sec": k[2],
                "mk60": (sum(mk60s) / len(mk60s)) if mk60s else None,
                "mfe_bps": sum(float(x["mfe_bps"]) for x in grp) / len(grp),
                "mae_bps": sum(float(x["mae_bps"]) for x in grp) / len(grp),
                "has_non_tp": any(str(x["exit_reason"]) != "TakeProfitSv" for x in grp),
                "n_tiers": len(grp),
            }
        )
    n_raw = len(rows)
    n_eff = len(deduped)
    infl = (float(n_raw) / float(n_eff)) if n_eff > 0 else math.nan
    return n_raw, n_eff, infl, deduped


def stream_events_audit(snap_dir: pathlib.Path, arms: tuple[str, ...] = ALL_ARMS) -> dict[str, Any]:
    """Strictly O(1)-RAM streaming scan over `*/events.jsonl` sealed at `latest_state.ts_ns`."""
    vault_dir = resolve_vault_dir(snap_dir)
    ls = json.loads((vault_dir / "latest_state.json").read_text(encoding="utf-8"))
    ls_ts = int(ls["ts_ns"])
    snap_qa_by_arm: dict[str, int] = defaultdict(int)
    for s in ls.get("snapshots", []):
        snap_qa_by_arm[str(s["arm"])] += int(s.get("queue_aborts_count", 0))

    per_arm: dict[str, dict[str, Any]] = {}
    totals = {
        "sealed_events": 0,
        "trailing_events": 0,
        "bytes_sealed": 0,
        "qa_total": 0,
        "qa_zero": 0,
        "qa_pos": 0,
        "qa_zero_bytes": 0,
        "qa_pos_bytes": 0,
        "feeder_status": 0,
        "other_events": 0,
        "ledger_qa_total": sum(snap_qa_by_arm.values()),
    }
    by_reason: dict[str, dict[str, int]] = defaultdict(lambda: {"zero": 0, "pos": 0})

    for arm in arms:
        ev_path = vault_dir / arm / "events.jsonl"
        if not ev_path.is_file():
            continue
        arm_st = {
            "sealed_events": 0,
            "trailing_events": 0,
            "bytes_sealed": 0,
            "qa_total": 0,
            "qa_zero": 0,
            "qa_pos": 0,
            "qa_zero_bytes": 0,
            "qa_pos_bytes": 0,
            "feeder_status": 0,
            "other_events": 0,
            "ledger_qa": snap_qa_by_arm.get(DIR_TO_ENUM.get(arm, arm), 0),
        }
        with ev_path.open("rb") as fh:
            for raw in fh:
                rec = json.loads(raw)
                if int(rec.get("ts_ns", 0)) > ls_ts:
                    arm_st["trailing_events"] += 1
                    continue
                blen = len(raw)
                arm_st["sealed_events"] += 1
                arm_st["bytes_sealed"] += blen
                et = rec.get("event_type")
                if et == "queue_abort":
                    arm_st["qa_total"] += 1
                    cnt = int(rec.get("cancelled_orders", -1))
                    rsn = str(rec.get("reason", "UNKNOWN"))
                    if cnt == 0:
                        arm_st["qa_zero"] += 1
                        arm_st["qa_zero_bytes"] += blen
                        by_reason[rsn]["zero"] += 1
                    elif cnt >= 1:
                        arm_st["qa_pos"] += 1
                        arm_st["qa_pos_bytes"] += blen
                        by_reason[rsn]["pos"] += 1
                elif et == "feeder_status":
                    arm_st["feeder_status"] += 1
                else:
                    arm_st["other_events"] += 1
        per_arm[arm] = arm_st
        for k in (
            "sealed_events",
            "trailing_events",
            "bytes_sealed",
            "qa_total",
            "qa_zero",
            "qa_pos",
            "qa_zero_bytes",
            "qa_pos_bytes",
            "feeder_status",
            "other_events",
        ):
            totals[k] += arm_st[k]

    qa_tot = totals["qa_total"]
    b_tot = totals["bytes_sealed"]
    totals["echo_zero_pct"] = (100.0 * totals["qa_zero"] / qa_tot) if qa_tot > 0 else 0.0
    totals["mb_sealed"] = b_tot / 1e6
    totals["mb_qa_zero"] = totals["qa_zero_bytes"] / 1e6
    totals["pct_bytes_saveable"] = (100.0 * totals["qa_zero_bytes"] / b_tot) if b_tot > 0 else 0.0
    return {
        "snap_dir": str(snap_dir),
        "ls_ts": ls_ts,
        "pulse_seq": int(ls.get("pulse_seq", 0)),
        "per_arm": per_arm,
        "totals": totals,
        "by_reason": {k: dict(v) for k, v in sorted(by_reason.items())},
    }


def load_and_seal_29h(snap_dir: pathlib.Path) -> dict[str, Any]:
    """Load and causally seal `audit_v4_29h` in memory without touching disk."""
    vault_dir = resolve_vault_dir(snap_dir)
    ls = json.loads((vault_dir / "latest_state.json").read_text(encoding="utf-8"))
    ls_ts = int(ls["ts_ns"])
    if int(ls.get("global_max_abs_drift_e8", -1)) != 0:
        raise AssertionError("latest_state.json global_max_abs_drift_e8 != 0")

    t0_ns: int | None = None
    m1_reg = vault_dir / "M1_CycleV1" / "regime_1m.jsonl"
    if m1_reg.is_file():
        with m1_reg.open("r", encoding="utf-8") as fh:
            first_line = fh.readline().strip()
            if first_line:
                r0 = json.loads(first_line)
                t0_ns = int(r0["tiers"][0]["cycle_flush"]["cycle_start_ts_ns"])

    arms_data: dict[str, dict[str, Any]] = {}
    tot_sealed_trades = 0
    tot_trailing_trades = 0
    tot_trailing_events = 0
    max_trade_drift_e8 = 0
    cycle_flush_events = 0
    queue_abort_events = 0
    feeder_status_events = 0

    for arm in ALL_ARMS:
        adir = vault_dir / arm
        if not adir.is_dir():
            continue
        trades: list[dict[str, Any]] = []
        trade_map: dict[tuple[str, int], dict[str, Any]] = {}
        with (adir / "trades.jsonl").open("r", encoding="utf-8") as fh:
            for line in fh:
                t = json.loads(line)
                if int(t["close_ts_ns"]) > ls_ts:
                    tot_trailing_trades += 1
                    continue
                d_e8 = abs(int(t["drift_e8"]))
                max_trade_drift_e8 = max(max_trade_drift_e8, d_e8)
                if d_e8 != 0:
                    raise AssertionError(f"Non-zero trade drift_e8 in {arm}: {d_e8}")
                expected_net = (
                    int(t["gross_e8"])
                    - int(t["fee_in_e8"])
                    - int(t["fee_out_e8"])
                    - int(t["funding_e8"])
                )
                if int(t["net_e8"]) != expected_net:
                    raise AssertionError(f"Trade net_e8 conservation mismatch in {arm}: {t['trade_id']}")
                trades.append(t)
                trade_map[(str(t["tier"]), int(t["trade_id"]))] = t

        mk_map: dict[tuple[str, int], dict[str, Any]] = {}
        ev_counts: Counter[str] = Counter()
        funding_by_key: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        with (adir / "events.jsonl").open("r", encoding="utf-8") as fh:
            for line in fh:
                e = json.loads(line)
                if int(e.get("ts_ns", 0)) > ls_ts:
                    tot_trailing_events += 1
                    continue
                et = str(e.get("event_type", ""))
                ev_counts[et] += 1
                if et == "markout_update":
                    mk_map[(str(e["tier"]), int(e["trade_id"]))] = e
                elif et == "funding_settlement":
                    funding_by_key[(str(e["tier"]), str(e["symbol"]))].append(e)
                elif et == "cycle_flush":
                    cycle_flush_events += 1
                elif et == "queue_abort":
                    queue_abort_events += 1
                elif et == "feeder_status":
                    feeder_status_events += 1

        tot_sealed_trades += len(trades)
        arms_data[arm] = {
            "trades": trades,
            "trade_map": trade_map,
            "mk_map": mk_map,
            "ev_counts": ev_counts,
            "funding_by_key": funding_by_key,
        }

    ls_trades = sum(int(s["trades_closed"]) for s in ls["snapshots"])
    if tot_sealed_trades != ls_trades:
        raise AssertionError(f"Sealed trades {tot_sealed_trades} != latest_state {ls_trades}")

    if t0_ns is None:
        all_ts = [int(t["signal_ts_ns"]) for ad in arms_data.values() for t in ad["trades"]]
        t0_ns = min(all_ts) if all_ts else ls_ts

    return {
        "vault_dir": vault_dir,
        "ls": ls,
        "ls_ts": ls_ts,
        "t0_ns": t0_ns,
        "obs_h": (ls_ts - t0_ns) / NS_PER_HOUR,
        "pulse_seq": int(ls["pulse_seq"]),
        "run_id": str(ls["run_id"]),
        "tot_sealed_trades": tot_sealed_trades,
        "tot_trailing_trades": tot_trailing_trades,
        "tot_trailing_events": tot_trailing_events,
        "max_trade_drift_e8": max_trade_drift_e8,
        "cycle_flush_events": cycle_flush_events,
        "queue_abort_events": queue_abort_events,
        "feeder_status_events": feeder_status_events,
        "arms": arms_data,
    }


def audit_markouts_29h(sealed: dict[str, Any]) -> dict[str, Any]:
    """Block 1: Cross-symbol markout corruption (>2000 / >500 bps) & VWAP artifact audit."""
    ls_ts = int(sealed["ls_ts"])
    ls = sealed["ls"]
    total_mu = 0
    mature_missing = 0
    in_flight_missing = 0
    join_mismatches = 0
    gt2000_count = 0
    gt500_count = 0
    tp_gt2000 = 0
    tp_gt500 = 0
    by_arm_reason: dict[str, dict[str, dict[str, int]]] = {}
    outliers: list[dict[str, Any]] = []
    class_counts: Counter[str] = Counter()

    for arm in ALL_ARMS:
        if arm not in sealed["arms"]:
            continue
        ad = sealed["arms"][arm]
        arm_enum = DIR_TO_ENUM[arm]
        tmap = ad["trade_map"]
        mk_map = ad["mk_map"]
        reason_stats: dict[str, dict[str, int]] = defaultdict(
            lambda: {"total": 0, "gt500": 0, "gt2000": 0}
        )

        for key, tr in tmap.items():
            if key not in mk_map:
                age_ns = ls_ts - int(tr["close_ts_ns"])
                if age_ns > MK60_IN_FLIGHT_WINDOW_NS:
                    mature_missing += 1
                else:
                    in_flight_missing += 1

        for key, mu in mk_map.items():
            total_mu += 1
            tr = tmap.get(key)
            if tr is None:
                join_mismatches += 1
                continue
            if (
                str(mu["arm"]) != arm_enum
                or str(mu["symbol"]) != str(tr["symbol"])
                or str(mu["side"]) != str(tr["side"])
                or int(mu["ref_ts_ns"]) != int(tr["close_ts_ns"])
                or int(mu["ref_px_e8"]) != int(tr["exit_px_e8"])
                or mu.get("completed") is not True
            ):
                join_mismatches += 1

            rsn = str(tr["exit_reason"])
            mo_vals = [
                mu.get("markout_1s_bps"),
                mu.get("markout_5s_bps"),
                mu.get("markout_15s_bps"),
                mu.get("markout_60s_bps"),
            ]
            abs_vals = [abs(float(v)) for v in mo_vals if v is not None]
            mx = max(abs_vals) if abs_vals else 0.0
            reason_stats[rsn]["total"] += 1
            if mx > 500.0:
                reason_stats[rsn]["gt500"] += 1
                gt500_count += 1
                if rsn == "TakeProfitSv":
                    tp_gt500 += 1
            if mx > 2000.0:
                reason_stats[rsn]["gt2000"] += 1
                gt2000_count += 1
                if rsn == "TakeProfitSv":
                    tp_gt2000 += 1

            if mx > 500.0:
                ep = int(tr["entry_px_e8"])
                xp = int(mu["ref_px_e8"])
                mae = float(tr["mae_bps"])
                vwap_dist_bps = abs(xp - ep) / float(ep) * BPS_DENOM if ep > 0 else 0.0
                mo1 = float(mo_vals[0]) if mo_vals[0] is not None else 0.0
                if mx > 2000.0:
                    cls = "CROSS_SYMBOL_CORRUPT_GT2000"
                elif rsn in ("IsolatedLiquidation", "PruneEmergency") and (
                    vwap_dist_bps < 0.7 * mae
                ):
                    cls = "VWAP_PARTIAL_EXIT_ARTIFACT"
                elif rsn == "TakeProfitSv" and abs(mo1) < 500.0:
                    cls = "REAL_VOL_MOVE_TP"
                else:
                    cls = "CROSS_SYMBOL_CANDIDATE"
                class_counts[cls] += 1
                outliers.append(
                    {
                        "max_abs_bps": mx,
                        "arm": arm,
                        "tier": str(tr["tier"]),
                        "trade_id": int(tr["trade_id"]),
                        "symbol": str(tr["symbol"]),
                        "side": str(tr["side"]),
                        "exit_reason": rsn,
                        "entry_px_e8": ep,
                        "ref_px_e8": xp,
                        "vwap_dist_bps": vwap_dist_bps,
                        "mae_bps": mae,
                        "partial_fills_count": int(tr["partial_fills_count"]),
                        "mo1": float(mo_vals[0]),
                        "mo5": float(mo_vals[1]),
                        "mo15": float(mo_vals[2]),
                        "mo60": float(mo_vals[3]),
                        "classification": cls,
                    }
                )
        by_arm_reason[arm] = {k: dict(v) for k, v in sorted(reason_stats.items())}

    if mature_missing != 0 or join_mismatches != 0:
        raise AssertionError(
            f"Markout integrity error: mature_missing={mature_missing}, join_mismatches={join_mismatches}"
        )

    outliers.sort(key=lambda r: (-r["max_abs_bps"], r["arm"], r["tier"], r["trade_id"]))
    dedup_outliers: list[dict[str, Any]] = []
    seen_sig: set[tuple[Any, ...]] = set()
    for row in outliers:
        sig = (
            row["tier"],
            row["symbol"],
            row["side"],
            row["exit_reason"],
            row["ref_px_e8"],
            round(row["mo1"], 4),
        )
        if sig not in seen_sig:
            seen_sig.add(sig)
            dedup_outliers.append(row)

    ls_mk_finite = all(
        math.isfinite(float(s["markout_1s_bps"]))
        and math.isfinite(float(s["markout_5s_bps"]))
        and math.isfinite(float(s["markout_15s_bps"]))
        and max(
            abs(float(s["markout_1s_bps"])),
            abs(float(s["markout_5s_bps"])),
            abs(float(s["markout_15s_bps"])),
        )
        < 100.0
        for s in ls["snapshots"]
    )
    return {
        "total_mu": total_mu,
        "mature_missing": mature_missing,
        "in_flight_missing": in_flight_missing,
        "join_mismatches": join_mismatches,
        "gt2000_count": gt2000_count,
        "gt500_count": gt500_count,
        "tp_gt2000": tp_gt2000,
        "tp_gt500": tp_gt500,
        "class_counts": dict(sorted(class_counts.items())),
        "by_arm_reason": by_arm_reason,
        "top10_raw": outliers[:10],
        "top10_dedup": dedup_outliers[:10],
        "ls_mk_clean_under_100bps": ls_mk_finite,
        "global_max_abs_drift_e8": int(ls["global_max_abs_drift_e8"]),
    }


def _open_fund_for_positions(
    ad: dict[str, Any],
    ops: list[dict[str, Any]],
    ls_ts: int,
) -> dict[tuple[str, str], int]:
    """Attribute open-position funding in `events.jsonl` by `(tier, symbol)` since `entry_ts_ns`."""
    out: dict[tuple[str, str], int] = {}
    for p in ops:
        key = (str(p["tier"]), str(p["symbol"]))
        ent_ts = int(p["entry_ts_ns"])
        evs = [
            e
            for e in ad["funding_by_key"].get(key, [])
            if ent_ts <= int(e["ts_ns"]) <= ls_ts
        ]
        out[key] = int(evs[-1]["cumulative_position_funding_e8"]) if evs else 0
    return out


def _sub_bucket_metrics(
    trades: list[dict[str, Any]],
    ops: list[dict[str, Any]],
    open_fund_map: dict[tuple[str, str], int],
    allowed_syms: set[str],
) -> dict[str, Any]:
    sub_tr = [t for t in trades if str(t["symbol"]) in allowed_syms]
    sub_op = [p for p in ops if str(p["symbol"]) in allowed_syms]
    rc = Counter(str(t["exit_reason"]) for t in sub_tr)
    closed_net_e8 = sum(int(t["net_e8"]) for t in sub_tr)
    open_upnl_e8 = sum(int(p["upnl_e8"]) for p in sub_op)
    open_fund_e8 = sum(open_fund_map.get((str(p["tier"]), str(p["symbol"])), 0) for p in sub_op)
    eq_l0_e8 = closed_net_e8 + open_upnl_e8
    eq_fund_adj_e8 = eq_l0_e8 - open_fund_e8
    return {
        "n_trades": len(sub_tr),
        "tp": rc.get("TakeProfitSv", 0),
        "stub": rc.get("PruneAntiStub", 0),
        "emg": rc.get("PruneEmergency", 0),
        "liq": rc.get("IsolatedLiquidation", 0),
        "closed_net_e8": closed_net_e8,
        "zombies": len(sub_op),
        "open_upnl_e8": open_upnl_e8,
        "open_fund_e8": open_fund_e8,
        "eq_l0_e8": eq_l0_e8,
        "eq_fund_adj_e8": eq_fund_adj_e8,
    }


def audit_spillover_e6_on_s12(
    sealed: dict[str, Any],
    universes: dict[str, tuple[str, ...]],
) -> dict[str, Any]:
    """Block 3.1: Spillover of `EXTRA_6` over `STANDARD_12` in `M4_Ref` & `M4_CycleV1` vs `M3_Ref`."""
    s12 = set(universes["STANDARD_12"])
    e6 = set(universes["EXTRA_6"])
    u18 = set(universes["UNIVERSE_18"])
    ls = sealed["ls"]
    ls_ts = int(sealed["ls_ts"])

    snaps = {(str(s["arm"]), str(s["tier"])): s for s in ls["snapshots"]}
    ops_by_at: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for p in ls["open_positions"]:
        ops_by_at[(str(p["arm"]), str(p["tier"]))].append(p)

    target_arms = ("M3_Ref", "M4_Ref", "M4_CycleV1")
    arm_tier_data: dict[tuple[str, str], dict[str, Any]] = {}
    open_fund_check_max_diff = 0

    for arm in target_arms:
        aenum = DIR_TO_ENUM[arm]
        ad = sealed["arms"][arm]
        all_ops_arm = [p for p in ls["open_positions"] if str(p["arm"]) == aenum]
        open_fund_map = _open_fund_for_positions(ad, all_ops_arm, ls_ts)
        for tier in TIERS_ORDER:
            s = snaps[(aenum, tier)]
            tr_t = [t for t in ad["trades"] if str(t["tier"]) == tier]
            op_t = ops_by_at[(aenum, tier)]
            snap_open_fund = int(s["funding_e8"]) - sum(int(t["funding_e8"]) for t in tr_t)
            attr_open_fund = sum(
                open_fund_map.get((tier, str(p["symbol"])), 0) for p in op_t
            )
            open_fund_check_max_diff = max(
                open_fund_check_max_diff, abs(snap_open_fund - attr_open_fund)
            )
            vb = s.get("veto_breakdown", {})
            arm_tier_data[(arm, tier)] = {
                "slot_cap": int(vb.get("slot_cap", 0)),
                "imbalance_penalty": int(vb.get("imbalance_penalty", 0)),
                "snap_realized_net_e8": int(s["realized_net_e8"]),
                "snap_eq_minus_w0_e8": int(s["equity_mtm_e8"]) - TIER_W0_E8[tier],
                "snap_open_upnl_e8": int(s["unrealized_pnl_e8"]),
                "snap_open_fund_e8": snap_open_fund,
                "attr_open_fund_e8": attr_open_fund,
                "s12": _sub_bucket_metrics(tr_t, op_t, open_fund_map, s12),
                "e6": _sub_bucket_metrics(tr_t, op_t, open_fund_map, e6),
                "total": _sub_bucket_metrics(tr_t, op_t, open_fund_map, u18),
            }

    for arm in target_arms:
        agg_keys = ("s12", "e6", "total")
        agg_entry: dict[str, Any] = {
            "slot_cap": sum(arm_tier_data[(arm, t)]["slot_cap"] for t in TIERS_ORDER),
            "imbalance_penalty": sum(
                arm_tier_data[(arm, t)]["imbalance_penalty"] for t in TIERS_ORDER
            ),
            "snap_realized_net_e8": sum(
                arm_tier_data[(arm, t)]["snap_realized_net_e8"] for t in TIERS_ORDER
            ),
            "snap_eq_minus_w0_e8": sum(
                arm_tier_data[(arm, t)]["snap_eq_minus_w0_e8"] for t in TIERS_ORDER
            ),
            "snap_open_upnl_e8": sum(
                arm_tier_data[(arm, t)]["snap_open_upnl_e8"] for t in TIERS_ORDER
            ),
            "snap_open_fund_e8": sum(
                arm_tier_data[(arm, t)]["snap_open_fund_e8"] for t in TIERS_ORDER
            ),
            "attr_open_fund_e8": sum(
                arm_tier_data[(arm, t)]["attr_open_fund_e8"] for t in TIERS_ORDER
            ),
        }
        for ak in agg_keys:
            agg_entry[ak] = {
                fld: sum(arm_tier_data[(arm, t)][ak][fld] for t in TIERS_ORDER)
                for fld in arm_tier_data[(arm, "Micro64")][ak]
            }
        arm_tier_data[(arm, "AGG")] = agg_entry

    comparisons: dict[str, dict[str, Any]] = {}
    for tier in TIERS_ORDER + ("AGG",):
        m3 = arm_tier_data[("M3_Ref", tier)]
        row: dict[str, Any] = {}
        for m4_arm in ("M4_Ref", "M4_CycleV1"):
            m4 = arm_tier_data[(m4_arm, tier)]
            n_m3 = m3["s12"]["n_trades"]
            n_m4_s12 = m4["s12"]["n_trades"]
            pct_red = (100.0 * (n_m4_s12 - n_m3) / n_m3) if n_m3 > 0 else math.nan
            slot_ratio = (
                (m4["slot_cap"] / m3["slot_cap"]) if m3["slot_cap"] > 0 else math.nan
            )
            row[m4_arm] = {
                "slot_cap_ratio": slot_ratio,
                "s12_trades_delta": n_m4_s12 - n_m3,
                "s12_trades_pct_delta": pct_red,
                "s12_closed_net_delta_e8": m4["s12"]["closed_net_e8"]
                - m3["s12"]["closed_net_e8"],
                "s12_eq_l0_delta_e8": m4["s12"]["eq_l0_e8"] - m3["s12"]["eq_l0_e8"],
                "s12_eq_fund_adj_delta_e8": m4["s12"]["eq_fund_adj_e8"]
                - m3["s12"]["eq_fund_adj_e8"],
                "total_eq_l0_delta_e8": m4["total"]["eq_l0_e8"] - m3["total"]["eq_l0_e8"],
                "total_snap_eq_delta_e8": m4["snap_eq_minus_w0_e8"]
                - m3["snap_eq_minus_w0_e8"],
            }
        comparisons[tier] = row

    return {
        "open_fund_check_max_diff_e8": open_fund_check_max_diff,
        "cycle_flush_events": sealed["cycle_flush_events"],
        "arm_tier": arm_tier_data,
        "comparisons": comparisons,
    }


def _enrich_arm_rows(
    ad: dict[str, Any],
    corrupt_gt2000_keys: set[tuple[str, int]] | None = None,
) -> list[dict[str, Any]]:
    mk_map = ad["mk_map"]
    bad = corrupt_gt2000_keys or set()
    rows: list[dict[str, Any]] = []
    for t in ad["trades"]:
        key = (str(t["tier"]), int(t["trade_id"]))
        if key in bad:
            continue
        m = mk_map.get(key)
        mk60 = (
            float(m["markout_60s_bps"])
            if (m is not None and m.get("markout_60s_bps") is not None)
            else None
        )
        rows.append(
            {
                "tier": str(t["tier"]),
                "trade_id": int(t["trade_id"]),
                "symbol": str(t["symbol"]),
                "side": str(t["side"]),
                "close_ts_ns": int(t["close_ts_ns"]),
                "sig60": float(t["sigma_60s_bps"]),
                "abs_s3f": abs(float(t["score_3f"])),
                "exit_reason": str(t["exit_reason"]),
                "mfe_bps": float(t["mfe_bps"]),
                "mae_bps": float(t["mae_bps"]),
                "net_e8": int(t["net_e8"]),
                "mk60": mk60,
            }
        )
    return rows


def _summarize_cell(rows: list[dict[str, Any]]) -> dict[str, Any]:
    rows_mk = [r for r in rows if r["mk60"] is not None]
    raw_mk = [float(r["mk60"]) for r in rows_mk]
    raw_mfe = [float(r["mfe_bps"]) for r in rows]
    raw_mae = [float(r["mae_bps"]) for r in rows]
    non_tp = sum(1 for r in rows if r["exit_reason"] != "TakeProfitSv")

    n_raw_tr, n_eff_tr, infl_tr, ded_tr = dedup_rows_by_close_sec(rows)
    n_raw_mk, n_eff_mk, infl_mk, ded_mk = dedup_rows_by_close_sec(rows_mk)
    ded_mk60 = [float(d["mk60"]) for d in ded_mk if d["mk60"] is not None]
    ded_mfe = [float(d["mfe_bps"]) for d in ded_tr]
    ded_mae = [float(d["mae_bps"]) for d in ded_tr]
    ded_non_tp = sum(1 for d in ded_tr if d["has_non_tp"])

    return {
        "n_trades": len(rows),
        "n_mk60": len(rows_mk),
        "n_eff_trades": n_eff_tr,
        "n_eff_mk60": n_eff_mk,
        "infl_trades": infl_tr,
        "infl_mk60": infl_mk,
        "non_tp_count": non_tp,
        "non_tp_rate_pct": (100.0 * non_tp / len(rows)) if rows else math.nan,
        "ded_non_tp_rate_pct": (100.0 * ded_non_tp / n_eff_tr) if n_eff_tr else math.nan,
        "raw_mk60": stats_summary(raw_mk),
        "ded_mk60": stats_summary(ded_mk60),
        "raw_mfe_p90": quantile_linear(raw_mfe, 0.90),
        "ded_mfe_p90": quantile_linear(ded_mfe, 0.90),
        "raw_mae_mean": (sum(raw_mae) / len(raw_mae)) if raw_mae else math.nan,
        "raw_mae_p95": quantile_linear(raw_mae, 0.95),
        "ded_mae_mean": (sum(ded_mae) / len(ded_mae)) if ded_mae else math.nan,
        "ded_mae_p95": quantile_linear(ded_mae, 0.95),
    }


def audit_glosten_milgrom_and_m3_dedup(sealed: dict[str, Any]) -> dict[str, Any]:
    """Block 3.2: 2x2 Glosten-Milgrom grid & M3_Ref deduplicated median/IQR."""
    cells: list[tuple[str, Any]] = [
        ("sig<25 & |s|<0.60", lambda r: r["sig60"] < 25.0 and r["abs_s3f"] < 0.60),
        ("sig<25 & |s|>=0.60", lambda r: r["sig60"] < 25.0 and r["abs_s3f"] >= 0.60),
        ("sig>=25 & |s|<0.60", lambda r: r["sig60"] >= 25.0 and r["abs_s3f"] < 0.60),
        ("sig>=25 & |s|>=0.60", lambda r: r["sig60"] >= 25.0 and r["abs_s3f"] >= 0.60),
    ]
    grid_tp: dict[str, dict[str, Any]] = {}
    extreme_all_clean: dict[str, Any] = {}
    m3_all_clean: dict[str, Any] = {}

    for arm in CANONICAL_ARMS:
        rows_all = _enrich_arm_rows(sealed["arms"][arm])
        rows_tp = [r for r in rows_all if r["exit_reason"] == "TakeProfitSv"]
        grid_tp[arm] = {"ALL": _summarize_cell(rows_tp)}
        for clbl, cfn in cells:
            grid_tp[arm][clbl] = _summarize_cell([r for r in rows_tp if cfn(r)])
        extreme_all_clean[arm] = _summarize_cell(
            [r for r in rows_all if r["sig60"] >= 25.0 and r["abs_s3f"] >= 0.60]
        )
        if arm == "M3_Ref":
            m3_all_clean["ALL"] = _summarize_cell(rows_all)
            for clbl, cfn in cells:
                m3_all_clean[clbl] = _summarize_cell([r for r in rows_all if cfn(r)])

    m3_ex_tp = grid_tp["M3_Ref"]["sig>=25 & |s|>=0.60"]
    m3_ex_all = extreme_all_clean["M3_Ref"]
    m3_tp_all = grid_tp["M3_Ref"]["ALL"]
    freeze_m3_nogo = (
        m3_ex_tp["raw_mk60"]["p50"] <= 0.0
        and m3_ex_tp["ded_mk60"]["p50"] <= 0.0
        and m3_tp_all["ded_mk60"]["p50"] < 2.0
    )
    return {
        "cells": [c[0] for c in cells],
        "grid_tp": grid_tp,
        "extreme_all_clean": extreme_all_clean,
        "m3_all_clean": m3_all_clean,
        "m3_freeze_nogo_confirmed": freeze_m3_nogo,
        "m3_extreme_tp_p50_raw": m3_ex_tp["raw_mk60"]["p50"],
        "m3_extreme_tp_p50_ded": m3_ex_tp["ded_mk60"]["p50"],
        "m3_extreme_all_p50_ded": m3_ex_all["ded_mk60"]["p50"],
    }


def audit_structural_parity(sealed: dict[str, Any]) -> dict[str, Any]:
    """Block 3.3: Clean parity table for `M3_Ref`, `M1_Ref`, `M4_Ref` & `M_cum` budget."""
    ls = sealed["ls"]
    snaps = {(str(s["arm"]), str(s["tier"])): s for s in ls["snapshots"]}
    rows: dict[tuple[str, str], dict[str, Any]] = {}

    for arm in PARITY_ARMS:
        aenum = DIR_TO_ENUM[arm]
        tr_arm = sealed["arms"][arm]["trades"]
        for tier in TIERS_ORDER:
            s = snaps[(aenum, tier)]
            tr_t = [t for t in tr_arm if str(t["tier"]) == tier]
            rc = Counter(str(t["exit_reason"]) for t in tr_t)
            vb = s.get("veto_breakdown", {})
            w0 = TIER_W0_E8[tier]
            wl = int(s["wallet_e8"])
            eq = int(s["equity_mtm_e8"])
            rn = int(s["realized_net_e8"])
            upnl = int(s["unrealized_pnl_e8"])
            vl_e8 = (w0 + rn) - wl
            rows[(arm, tier)] = {
                "trades": int(s["trades_closed"]),
                "tp": rc.get("TakeProfitSv", 0),
                "stub": rc.get("PruneAntiStub", 0),
                "emg": rc.get("PruneEmergency", 0),
                "liq": rc.get("IsolatedLiquidation", 0),
                "win_rate_pct": float(s["win_rate"]) * 100.0,
                "realized_net_usd": rn / E8,
                "zombies": int(s["zombies_open"]),
                "open_upnl_usd": upnl / E8,
                "eq_minus_w0_usd": (eq - w0) / E8,
                "vault_locked_usd": vl_e8 / E8,
                "qa_ledger": int(s["queue_aborts_count"]),
                "slot_cap_vetoes": int(vb.get("slot_cap", 0)),
                "drift_e8": int(s["max_abs_drift_e8"]),
            }
        t_tot = sum(rows[(arm, t)]["trades"] for t in TIERS_ORDER)
        tp_tot = sum(rows[(arm, t)]["tp"] for t in TIERS_ORDER)
        wins_tot = sum(int(snaps[(aenum, t)]["wins"]) for t in TIERS_ORDER)
        rows[(arm, "AGG")] = {
            "trades": t_tot,
            "tp": tp_tot,
            "stub": sum(rows[(arm, t)]["stub"] for t in TIERS_ORDER),
            "emg": sum(rows[(arm, t)]["emg"] for t in TIERS_ORDER),
            "liq": sum(rows[(arm, t)]["liq"] for t in TIERS_ORDER),
            "win_rate_pct": (100.0 * wins_tot / t_tot) if t_tot else 0.0,
            "realized_net_usd": sum(rows[(arm, t)]["realized_net_usd"] for t in TIERS_ORDER),
            "zombies": sum(rows[(arm, t)]["zombies"] for t in TIERS_ORDER),
            "open_upnl_usd": sum(rows[(arm, t)]["open_upnl_usd"] for t in TIERS_ORDER),
            "eq_minus_w0_usd": sum(rows[(arm, t)]["eq_minus_w0_usd"] for t in TIERS_ORDER),
            "vault_locked_usd": sum(rows[(arm, t)]["vault_locked_usd"] for t in TIERS_ORDER),
            "qa_ledger": sum(rows[(arm, t)]["qa_ledger"] for t in TIERS_ORDER),
            "slot_cap_vetoes": sum(rows[(arm, t)]["slot_cap_vetoes"] for t in TIERS_ORDER),
            "drift_e8": max(rows[(arm, t)]["drift_e8"] for t in TIERS_ORDER),
        }

    m_budget = {
        "M_170_base": {"m": 170, "t_crit": t_crit_holm(170)},
        "M_321_v40": {"m": 321, "t_crit": t_crit_holm(321)},
        "M_327_v41_live": {"m": 327, "t_crit": t_crit_holm(327)},
        "M_587_offline_win_upside": {"m": 587, "t_crit": t_crit_holm(587)},
    }
    return {"rows": rows, "m_budget": m_budget}


def format_report(
    universes: dict[str, tuple[str, ...]],
    sealed: dict[str, Any],
    b1: dict[str, Any],
    b2_29: dict[str, Any],
    b2_18: dict[str, Any] | None,
    b2_14: dict[str, Any] | None,
    b2_19: dict[str, Any] | None,
    b3_spill: dict[str, Any],
    b3_gm: dict[str, Any],
    b3_par: dict[str, Any],
) -> str:
    lines: list[str] = []
    lines.append("=" * 92)
    lines.append("VORTEX-ALFA-4 :: CROSS-AUDIT REPORT (V3 FORENSIC FINDINGS -> V4, SCAR-LOCK)")
    lines.append("=" * 92)
    lines.append(
        f"[EMPIRICAL_REAL] Snapshot 29h: run_id={sealed['run_id']} | pulse_seq={sealed['pulse_seq']} "
        f"| obs_h={sealed['obs_h']:.4f}h"
    )
    lines.append(
        f"[EMPIRICAL_REAL] UTC Window  : {ns_to_utc_str(sealed['t0_ns'])} .. "
        f"{ns_to_utc_str(sealed['ls_ts'])}"
    )
    lines.append(
        f"[EMPIRICAL_REAL] Sealed 29h  : trades={sealed['tot_sealed_trades']:,} "
        f"(trimmed_trailing_trades={sealed['tot_trailing_trades']}, "
        f"trimmed_trailing_events={sealed['tot_trailing_events']}, "
        f"max_drift_e8={sealed['max_trade_drift_e8']}, cycle_flush_events={sealed['cycle_flush_events']})"
    )

    lines.append("\n--- [BLOCK 1] CROSS-SYMBOL MARKOUT CORRUPTION & VWAP ARTIFACT AUDIT (audit_v4_29h) ---")
    lines.append(
        f"Joined markout_update={b1['total_mu']:,} | join_mismatches={b1['join_mismatches']} "
        f"| mature_missing={b1['mature_missing']} | in_flight<=65s={b1['in_flight_missing']}"
    )
    lines.append(
        f"Threshold >2,000 bps: total={b1['gt2000_count']} (TakeProfitSv={b1['tp_gt2000']}) | "
        f"Threshold >500 bps: total={b1['gt500_count']} (TakeProfitSv={b1['tp_gt500']})"
    )
    lines.append(
        f"Outlier classification (>500 bps): {b1['class_counts']} | "
        f"latest_state post-entry markouts <100bps={b1['ls_mk_clean_under_100bps']} | "
        f"global_drift_e8={b1['global_max_abs_drift_e8']}"
    )
    lines.append("Arm x ExitReason (gt2000 / gt500 / total):")
    for arm in ALL_ARMS:
        st = b1["by_arm_reason"].get(arm, {})
        parts = [
            f"{rsn}={st[rsn]['gt2000']}/{st[rsn]['gt500']}/{st[rsn]['total']}"
            for rsn in EXIT_REASONS_ORDER
            if rsn in st
        ]
        lines.append(f"  {arm:10s}: " + " | ".join(parts))
    lines.append("Top-10 worst raw outliers (>500 bps):")
    for i, r in enumerate(b1["top10_raw"], 1):
        lines.append(
            f"  {i:2d}. {r['arm']:10s} {r['tier']:11s} tid={r['trade_id']:4d} "
            f"{r['symbol']:10s} {r['side']:5s} {r['exit_reason']:19s} "
            f"ep={r['entry_px_e8']} ref={r['ref_px_e8']} mae={r['mae_bps']:.1f} "
            f"mo=({r['mo1']:+.1f},{r['mo5']:+.1f},{r['mo15']:+.1f},{r['mo60']:+.1f}) "
            f"[{r['classification']}]"
        )

    lines.append("\n--- [BLOCK 2] STREAMING O(1) RAM AUDIT: echo_zero (queue_abort) & feeder_status ---")
    for label, b2 in (
        ("audit_v4_29h (LITE)", b2_29),
        ("audit_v4_18h (PRIMARY FULL)", b2_18),
        ("audit_v4_14h (SECONDARY FULL)", b2_14),
        ("audit_v4_19h (SECONDARY FULL)", b2_19),
    ):
        if b2 is None:
            lines.append(f"  {label}: [MISSING]")
            continue
        t = b2["totals"]
        lines.append(
            f"  {label:30s}: pulse={b2['pulse_seq']:4d} sealed_ev={t['sealed_events']:,} "
            f"qa={t['qa_total']:,} qa0={t['qa_zero']:,} qa>=1={t['qa_pos']:,} "
            f"echo0={t['echo_zero_pct']:.2f}% ledger_qa={t['ledger_qa_total']:,} "
            f"fs={t['feeder_status']} save_MB={t['mb_qa_zero']:.2f}/{t['mb_sealed']:.2f} "
            f"({t['pct_bytes_saveable']:.2f}%)"
        )
        if b2["by_reason"]:
            lines.append(f"    by_reason={b2['by_reason']}")
    if b2_18 is not None:
        lines.append("  Per-arm breakdown in audit_v4_18h:")
        for arm in ALL_ARMS:
            st = b2_18["per_arm"].get(arm)
            if not st:
                continue
            pct = (100.0 * st["qa_zero"] / st["qa_total"]) if st["qa_total"] else 0.0
            lines.append(
                f"    {arm:10s}: qa={st['qa_total']:6d} qa0={st['qa_zero']:6d} "
                f"qa>=1={st['qa_pos']:5d} ({pct:5.2f}% echo0) ledger_qa={st['ledger_qa']:5d} "
                f"save_MB={st['qa_zero_bytes']/1e6:5.2f}/{st['bytes_sealed']/1e6:5.2f}"
            )

    lines.append("\n--- [BLOCK 3.1] SPILLOVER EXTRA_6 -> STANDARD_12 (audit_v4_29h) ---")
    lines.append(
        f"STANDARD_12 ({len(universes['STANDARD_12'])}): {', '.join(universes['STANDARD_12'])}"
    )
    lines.append(
        f"EXTRA_6     ({len(universes['EXTRA_6'])}): {', '.join(universes['EXTRA_6'])}"
    )
    lines.append(
        f"Open funding attribution max diff_e8 = {b3_spill['open_fund_check_max_diff_e8']} | "
        f"CycleFlush events @29.50h = {b3_spill['cycle_flush_events']} ([UNKNOWN hasta 56h])"
    )
    for tier in TIERS_ORDER + ("AGG",):
        lines.append(f"  [{tier}]")
        for arm in ("M3_Ref", "M4_Ref", "M4_CycleV1"):
            d = b3_spill["arm_tier"][(arm, tier)]
            s12b, e6b, totb = d["s12"], d["e6"], d["total"]
            lines.append(
                f"    {arm:10s} slot_cap={d['slot_cap']:6d} (imb={d['imbalance_penalty']:5d}) | "
                f"S12: n={s12b['n_trades']:4d} (TP/St/Em/Lq={s12b['tp']}/{s12b['stub']}/{s12b['emg']}/{s12b['liq']}) "
                f"Net=${s12b['closed_net_e8']/E8:+7.2f} Z={s12b['zombies']:2d} uPnL=${s12b['open_upnl_e8']/E8:+7.2f} "
                f"OpFund=${s12b['open_fund_e8']/E8:+6.3f} EqAdj=${s12b['eq_fund_adj_e8']/E8:+7.2f} | "
                f"E6: n={e6b['n_trades']:4d} (TP/St/Em/Lq={e6b['tp']}/{e6b['stub']}/{e6b['emg']}/{e6b['liq']}) "
                f"Net=${e6b['closed_net_e8']/E8:+7.2f} Z={e6b['zombies']:2d} uPnL=${e6b['open_upnl_e8']/E8:+7.2f} "
                f"OpFund=${e6b['open_fund_e8']/E8:+6.3f} EqAdj=${e6b['eq_fund_adj_e8']/E8:+7.2f} | "
                f"SnapEq-W0=${d['snap_eq_minus_w0_e8']/E8:+7.2f}"
            )
        for m4_arm in ("M4_Ref", "M4_CycleV1"):
            c = b3_spill["comparisons"][tier][m4_arm]
            lines.append(
                f"    Delta {m4_arm:10s} vs M3_Ref: slot_cap_ratio={c['slot_cap_ratio']:.3f}x | "
                f"S12_trades={c['s12_trades_delta']:+d} ({c['s12_trades_pct_delta']:+.2f}%) | "
                f"S12_ClosedNet=${c['s12_closed_net_delta_e8']/E8:+.2f} | "
                f"S12_EqL0=${c['s12_eq_l0_delta_e8']/E8:+.2f} | "
                f"S12_EqFundAdj=${c['s12_eq_fund_adj_delta_e8']/E8:+.2f} | "
                f"Total_SnapEq=${c['total_snap_eq_delta_e8']/E8:+.2f}"
            )

    lines.append("\n--- [BLOCK 3.2] GLOSTEN-MILGROM 2x2 & M3_REF DEDUP (MEDIAN / IQR / n_eff) ---")
    lines.append("  2x2 Grid (TakeProfitSv, all 5 canonical arms):")
    for arm in CANONICAL_ARMS:
        lines.append(f"    [{arm} TP-only]")
        for clbl in ("ALL",) + tuple(b3_gm["cells"]):
            c = b3_gm["grid_tp"][arm][clbl]
            rm, dm = c["raw_mk60"], c["ded_mk60"]
            lines.append(
                f"      {clbl:20s}: n_mk={c['n_mk60']:4d} n_eff={c['n_eff_mk60']:4d} "
                f"(infl={c['infl_mk60']:.2f}x) | RAW mean={rm['mean']:+5.2f} p50={rm['p50']:+5.2f} "
                f"IQR={rm['iqr']:5.2f} tr5={rm['trim5']:+5.2f} | "
                f"DED mean={dm['mean']:+5.2f} p50={dm['p50']:+5.2f} [{dm['p25']:+5.2f},{dm['p75']:+5.2f}] IQR={dm['iqr']:5.2f}"
            )
    lines.append("  M3_Ref full breakdown (TP-only vs ALL-clean, Raw vs Dedup n_eff):")
    for grp_lbl, src_map in (("TP-only", b3_gm["grid_tp"]["M3_Ref"]), ("ALL-clean", b3_gm["m3_all_clean"])):
        lines.append(f"    [{grp_lbl}]")
        for clbl in ("ALL",) + tuple(b3_gm["cells"]):
            c = src_map[clbl]
            rm, dm = c["raw_mk60"], c["ded_mk60"]
            lines.append(
                f"      {clbl:20s}: n_raw={c['n_trades']:3d} n_eff={c['n_eff_trades']:3d} "
                f"(infl={c['infl_trades']:.2f}x) nonTP={c['non_tp_rate_pct']:4.1f}% | "
                f"RAW mean={rm['mean']:+5.2f} p50={rm['p50']:+5.2f} IQR=[{rm['p25']:+5.2f},{rm['p75']:+5.2f}]({rm['iqr']:.2f}) tr5={rm['trim5']:+5.2f} | "
                f"DED p50={dm['p50']:+5.2f} IQR=[{dm['p25']:+5.2f},{dm['p75']:+5.2f}]({dm['iqr']:.2f}) tr5={dm['trim5']:+5.2f} | "
                f"mfe90={c['raw_mfe_p90']:.1f} mae(m/95)={c['raw_mae_mean']:.1f}/{c['raw_mae_p95']:.1f}"
            )
    lines.append("  Extreme Cell (sig60>=25 & |s_3f|>=0.60) across 5 canonical arms (TP-only & ALL-clean):")
    for grp_lbl, fetcher in (
        ("TP-only", lambda arm: b3_gm["grid_tp"][arm]["sig>=25 & |s|>=0.60"]),
        ("ALL-clean", lambda arm: b3_gm["extreme_all_clean"][arm]),
    ):
        lines.append(f"    [{grp_lbl}]")
        for arm in CANONICAL_ARMS:
            c = fetcher(arm)
            rm, dm = c["raw_mk60"], c["ded_mk60"]
            lines.append(
                f"      {arm:10s}: n_tr={c['n_trades']:4d} n_mk={c['n_mk60']:4d} n_eff={c['n_eff_mk60']:4d} "
                f"(infl={c['infl_mk60']:.2f}x) nonTP={c['non_tp_rate_pct']:4.1f}% | "
                f"RAW mean={rm['mean']:+5.2f} p50={rm['p50']:+5.2f} IQR={rm['iqr']:5.2f} tr5={rm['trim5']:+5.2f} | "
                f"DED mean={dm['mean']:+5.2f} p50={dm['p50']:+5.2f} [{dm['p25']:+5.2f},{dm['p75']:+5.2f}] IQR={dm['iqr']:5.2f} tr5={dm['trim5']:+5.2f} | "
                f"mfe90={c['raw_mfe_p90']:.1f} mae={c['raw_mae_mean']:.1f}/{c['raw_mae_p95']:.1f}"
            )
    lines.append(
        f"  VERDICT M3_Ref FREEZE (NO-GO to touch TP in V4.1): {b3_gm['m3_freeze_nogo_confirmed']} "
        f"(extreme p50 raw={b3_gm['m3_extreme_tp_p50_raw']:+.2f}, ded={b3_gm['m3_extreme_tp_p50_ded']:+.2f}, "
        f"ALL-clean ded={b3_gm['m3_extreme_all_p50_ded']:+.2f})"
    )

    lines.append("\n--- [BLOCK 3.3] STRUCTURAL PARITY (M3_Ref / M1_Ref / M4_Ref @ 29.50h) & M_cum ---")
    for arm in PARITY_ARMS:
        for tier in TIERS_ORDER + ("AGG",):
            r = b3_par["rows"][(arm, tier)]
            lines.append(
                f"  {arm:7s} {tier:11s}: Tr={r['trades']:4d} ({r['tp']}/{r['stub']}/{r['emg']}/{r['liq']}) "
                f"WR={r['win_rate_pct']:5.1f}% Net=${r['realized_net_usd']:+7.2f} Z={r['zombies']:2d} "
                f"uPnL=${r['open_upnl_usd']:+7.2f} Eq-W0=${r['eq_minus_w0_usd']:+7.2f} "
                f"Vault=${r['vault_locked_usd']:5.2f} QA_ld={r['qa_ledger']:6d} SlotCap={r['slot_cap_vetoes']:6d} "
                f"drift={r['drift_e8']}"
            )
    mb = b3_par["m_budget"]
    lines.append(
        f"  M_cum Budget: M=170 -> t={mb['M_170_base']['t_crit']:.4f} | "
        f"V4.0 M=321 -> t={mb['M_321_v40']['t_crit']:.4f} | "
        f"V4.1 planned M=327 -> t={mb['M_327_v41_live']['t_crit']:.4f} (~4.170) | "
        f"Offline+K_lab M=587 -> t={mb['M_587_offline_win_upside']['t_crit']:.4f}"
    )
    lines.append("  V3 live tick parity: [UNKNOWN_NO_V3_LOCAL_VAULT]")
    return "\n".join(lines)


def _sha256_tree(root: pathlib.Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def run_self_tests(universes_rs: pathlib.Path) -> int:
    """Run >= 6 deterministic unit tests covering all blocks and invariants."""
    passed = 0

    # Test 1: Cross-symbol (>2000), VWAP partial-exit artifact (>500, <2000), & real vol TP
    synth_sealed = {
        "ls_ts": 200_000_000_000,
        "ls": {
            "global_max_abs_drift_e8": 0,
            "snapshots": [
                {"markout_1s_bps": 1.2, "markout_5s_bps": 2.3, "markout_15s_bps": 3.4}
            ],
        },
        "arms": {
            "M1_Ref": {
                "trade_map": {
                    ("Micro64", 1): {
                        "tier": "Micro64",
                        "trade_id": 1,
                        "symbol": "EDENUSDT",
                        "side": "Long",
                        "entry_px_e8": 10_000_000,
                        "exit_px_e8": 10_015_000,
                        "close_ts_ns": 10_000_000_000,
                        "mae_bps": 5.0,
                        "partial_fills_count": 1,
                        "exit_reason": "TakeProfitSv",
                    },
                    ("Micro64", 2): {
                        "tier": "Micro64",
                        "trade_id": 2,
                        "symbol": "SOLUSDT",
                        "side": "Long",
                        "entry_px_e8": 10_000_000_000,
                        "exit_px_e8": 9_100_000_000,
                        "close_ts_ns": 20_000_000_000,
                        "mae_bps": 910.0,
                        "partial_fills_count": 1,
                        "exit_reason": "PruneEmergency",
                    },
                    ("Tier500", 3): {
                        "tier": "Tier500",
                        "trade_id": 3,
                        "symbol": "EDENUSDT",
                        "side": "Short",
                        "entry_px_e8": 8_000_000,
                        "exit_px_e8": 8_100_000,
                        "close_ts_ns": 30_000_000_000,
                        "mae_bps": 1950.0,
                        "partial_fills_count": 3,
                        "exit_reason": "IsolatedLiquidation",
                    },
                    ("Micro64", 4): {
                        "tier": "Micro64",
                        "trade_id": 4,
                        "symbol": "EDENUSDT",
                        "side": "Long",
                        "entry_px_e8": 10_000_000,
                        "exit_px_e8": 10_015_000,
                        "close_ts_ns": 40_000_000_000,
                        "mae_bps": 12.0,
                        "partial_fills_count": 1,
                        "exit_reason": "TakeProfitSv",
                    },
                },
                "mk_map": {
                    ("Micro64", 1): {
                        "arm": "M1Ref",
                        "tier": "Micro64",
                        "trade_id": 1,
                        "symbol": "EDENUSDT",
                        "side": "Long",
                        "ref_ts_ns": 10_000_000_000,
                        "ref_px_e8": 10_015_000,
                        "markout_1s_bps": 1.0,
                        "markout_5s_bps": 2.0,
                        "markout_15s_bps": 3.0,
                        "markout_60s_bps": 4.0,
                        "completed": True,
                    },
                    ("Micro64", 2): {
                        "arm": "M1Ref",
                        "tier": "Micro64",
                        "trade_id": 2,
                        "symbol": "SOLUSDT",
                        "side": "Long",
                        "ref_ts_ns": 20_000_000_000,
                        "ref_px_e8": 9_100_000_000,
                        "markout_1s_bps": 9500.0,
                        "markout_5s_bps": 9400.0,
                        "markout_15s_bps": 9300.0,
                        "markout_60s_bps": 9200.0,
                        "completed": True,
                    },
                    ("Tier500", 3): {
                        "arm": "M1Ref",
                        "tier": "Tier500",
                        "trade_id": 3,
                        "symbol": "EDENUSDT",
                        "side": "Short",
                        "ref_ts_ns": 30_000_000_000,
                        "ref_px_e8": 8_100_000,
                        "markout_1s_bps": -1800.0,
                        "markout_5s_bps": -1790.0,
                        "markout_15s_bps": -1780.0,
                        "markout_60s_bps": -1770.0,
                        "completed": True,
                    },
                    ("Micro64", 4): {
                        "arm": "M1Ref",
                        "tier": "Micro64",
                        "trade_id": 4,
                        "symbol": "EDENUSDT",
                        "side": "Long",
                        "ref_ts_ns": 40_000_000_000,
                        "ref_px_e8": 10_015_000,
                        "markout_1s_bps": 80.0,
                        "markout_5s_bps": 120.0,
                        "markout_15s_bps": 240.0,
                        "markout_60s_bps": 620.0,
                        "completed": True,
                    },
                },
            }
        },
    }
    res1 = audit_markouts_29h(synth_sealed)
    assert res1["gt2000_count"] == 1 and res1["tp_gt2000"] == 0
    assert res1["gt500_count"] == 3 and res1["tp_gt500"] == 1
    assert res1["class_counts"] == {
        "CROSS_SYMBOL_CORRUPT_GT2000": 1,
        "REAL_VOL_MOVE_TP": 1,
        "VWAP_PARTIAL_EXIT_ARTIFACT": 1,
    }
    passed += 1
    print("[PASS 1/6] test_cross_symbol_and_vwap_detector")

    # Test 2: Streaming O(1) echo_zero & feeder_status + Test 4: Causal sealing non-mutation
    with tempfile.TemporaryDirectory() as tmp:
        tdir = pathlib.Path(tmp)
        vdir = tdir / "vault_v4_168h"
        (vdir / "M1_Ref").mkdir(parents=True)
        (vdir / "M1_CycleV1").mkdir(parents=True)
        ls_obj = {
            "run_id": "test_run",
            "pulse_seq": 10,
            "ts_ns": 1_000,
            "global_max_abs_drift_e8": 0,
            "snapshots": [
                {"arm": "M1Ref", "tier": "Micro64", "trades_closed": 1, "queue_aborts_count": 3},
                {"arm": "M1CycleV1", "tier": "Micro64", "trades_closed": 0, "queue_aborts_count": 0},
            ],
            "open_positions": [],
        }
        (vdir / "latest_state.json").write_text(json.dumps(ls_obj), encoding="utf-8")
        tr_ok = {
            "trade_id": 1, "arm": "M1Ref", "tier": "Micro64", "symbol": "EDENUSDT", "side": "Long",
            "entry_px_e8": 100, "exit_px_e8": 101, "signal_ts_ns": 100, "close_ts_ns": 900,
            "gross_e8": 10, "fee_in_e8": 1, "fee_out_e8": 1, "funding_e8": 0, "net_e8": 8,
            "drift_e8": 0, "sigma_60s_bps": 30.0, "score_3f": 0.7, "mfe_bps": 10.0, "mae_bps": 1.0,
            "exit_reason": "TakeProfitSv",
        }
        tr_tail = dict(tr_ok, trade_id=2, close_ts_ns=1_500)
        (vdir / "M1_Ref" / "trades.jsonl").write_text(
            json.dumps(tr_ok) + "\n" + json.dumps(tr_tail) + "\n", encoding="utf-8"
        )
        (vdir / "M1_CycleV1" / "trades.jsonl").write_text("", encoding="utf-8")
        ev_lines = [
            json.dumps({"event_type": "queue_abort", "ts_ns": 500, "cancelled_orders": 0, "reason": "OracleToxic"}),
            json.dumps({"event_type": "queue_abort", "ts_ns": 600, "cancelled_orders": 0, "reason": "OracleToxic"}),
            json.dumps({"event_type": "queue_abort", "ts_ns": 700, "cancelled_orders": 0, "reason": "AdverseQueueDepletion"}),
            json.dumps({"event_type": "queue_abort", "ts_ns": 800, "cancelled_orders": 3, "reason": "OracleToxic"}),
            json.dumps({"event_type": "feeder_status", "ts_ns": 900, "status": "OK"}),
            json.dumps({"event_type": "queue_abort", "ts_ns": 1_200, "cancelled_orders": 0, "reason": "OracleToxic"}),
        ]
        (vdir / "M1_Ref" / "events.jsonl").write_text("\n".join(ev_lines) + "\n", encoding="utf-8")
        (vdir / "M1_CycleV1" / "events.jsonl").write_text("", encoding="utf-8")
        before_hashes = _sha256_tree(tdir)
        b2 = stream_events_audit(tdir, arms=("M1_Ref", "M1_CycleV1"))
        after_hashes = _sha256_tree(tdir)
        assert before_hashes == after_hashes
        assert b2["totals"]["qa_total"] == 4
        assert b2["totals"]["qa_zero"] == 3
        assert b2["totals"]["qa_pos"] == 1
        assert math.isclose(b2["totals"]["echo_zero_pct"], 75.0, rel_tol=1e-12)
        assert b2["totals"]["feeder_status"] == 1
        assert b2["totals"]["trailing_events"] == 1
        passed += 1
        print("[PASS 2/6] test_streaming_o1_echo_zero")

        sealed_tmp = load_and_seal_29h(tdir)
        assert sealed_tmp["tot_sealed_trades"] == 1
        assert sealed_tmp["tot_trailing_trades"] == 1
        assert sealed_tmp["tot_trailing_events"] == 1
        assert _sha256_tree(tdir) == before_hashes
        passed += 1
        print("[PASS 3/6] test_causal_sealing_in_memory")

    # Test 4: Median, IQR, Trim5, and deduplication n_eff
    dup_rows = [
        {"symbol": "ADAUSDT", "side": "Long", "close_ts_ns": 10_100_000_000, "mk60": -4.0, "mfe_bps": 12.0, "mae_bps": 2.0, "exit_reason": "TakeProfitSv"},
        {"symbol": "ADAUSDT", "side": "Long", "close_ts_ns": 10_200_000_000, "mk60": -2.0, "mfe_bps": 12.0, "mae_bps": 2.0, "exit_reason": "TakeProfitSv"},
        {"symbol": "ADAUSDT", "side": "Long", "close_ts_ns": 10_300_000_000, "mk60": 0.0, "mfe_bps": 12.0, "mae_bps": 2.0, "exit_reason": "TakeProfitSv"},
        {"symbol": "SOLUSDT", "side": "Short", "close_ts_ns": 20_500_000_000, "mk60": 10.0, "mfe_bps": 15.0, "mae_bps": 5.0, "exit_reason": "TakeProfitSv"},
        {"symbol": "DOTUSDT", "side": "Long", "close_ts_ns": 30_500_000_000, "mk60": 6.0, "mfe_bps": 11.0, "mae_bps": 3.0, "exit_reason": "TakeProfitSv"},
    ]
    n_raw, n_eff, infl, ded = dedup_rows_by_close_sec(dup_rows)
    assert n_raw == 5 and n_eff == 3 and math.isclose(infl, 5.0 / 3.0)
    st_ded = stats_summary([float(d["mk60"]) for d in ded])
    # Deduplicated values sorted: [-2.0, 6.0, 10.0] -> p25=2.0, p50=6.0, p75=8.0, iqr=6.0
    assert math.isclose(st_ded["p25"], 2.0)
    assert math.isclose(st_ded["p50"], 6.0)
    assert math.isclose(st_ded["p75"], 8.0)
    assert math.isclose(st_ded["iqr"], 6.0)
    assert math.isclose(trimmed_mean([-100.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 1000.0], 0.05), 9.5)
    passed += 1
    print("[PASS 4/6] test_median_iqr_trim5_and_dedup_neff")

    # Test 5: Dynamic universes.rs parsing
    u = parse_universes_rs(universes_rs)
    assert len(u["STANDARD_12"]) == 12 and len(u["EXTRA_6"]) == 6
    assert "EDENUSDT" in u["EXTRA_6"] and "ADAUSDT" in u["STANDARD_12"]
    passed += 1
    print("[PASS 5/6] test_universes_rs_parsing")

    # Test 6: Exact t_crit_holm(M) budget values
    assert abs(t_crit_holm(170) - 4.0175) < 5e-5
    assert abs(t_crit_holm(321) - 4.1649) < 5e-5
    assert abs(t_crit_holm(327) - 4.1691) < 5e-5
    assert round(t_crit_holm(327), 2) == 4.17
    assert abs(t_crit_holm(587) - 4.3006) < 5e-5
    passed += 1
    print("[PASS 6/6] test_t_crit_holm_exact")
    print(f"ALL {passed}/6 SELF-TESTS PASSED")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Cross-audit V3 findings on VORTEX-ALFA-4 (SCAR-LOCK)")
    ap.add_argument("--snap-29h", type=pathlib.Path, default=pathlib.Path("data_local/audit_v4_29h"))
    ap.add_argument("--snap-18h", type=pathlib.Path, default=pathlib.Path("data_local/audit_v4_18h"))
    ap.add_argument("--snap-14h", type=pathlib.Path, default=pathlib.Path("data_local/audit_v4_14h"))
    ap.add_argument("--snap-19h", type=pathlib.Path, default=pathlib.Path("data_local/audit_v4_19h"))
    ap.add_argument(
        "--universes-rs",
        type=pathlib.Path,
        default=pathlib.Path("src/domain/arms/universes.rs"),
    )
    ap.add_argument("--json-out", type=pathlib.Path, default=None)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        return run_self_tests(args.universes_rs)

    universes = parse_universes_rs(args.universes_rs)
    sealed = load_and_seal_29h(args.snap_29h)
    b1 = audit_markouts_29h(sealed)
    b2_29 = stream_events_audit(args.snap_29h)
    b2_18 = stream_events_audit(args.snap_18h) if args.snap_18h.is_dir() else None
    b2_14 = stream_events_audit(args.snap_14h) if args.snap_14h.is_dir() else None
    b2_19 = stream_events_audit(args.snap_19h) if args.snap_19h.is_dir() else None
    b3_spill = audit_spillover_e6_on_s12(sealed, universes)
    b3_gm = audit_glosten_milgrom_and_m3_dedup(sealed)
    b3_par = audit_structural_parity(sealed)

    report = format_report(
        universes, sealed, b1, b2_29, b2_18, b2_14, b2_19, b3_spill, b3_gm, b3_par
    )
    print(report)

    if args.json_out is not None:
        payload = {
            "universes": {k: list(v) for k, v in universes.items()},
            "sealed_meta": {
                k: sealed[k]
                for k in (
                    "ls_ts",
                    "t0_ns",
                    "obs_h",
                    "pulse_seq",
                    "run_id",
                    "tot_sealed_trades",
                    "tot_trailing_trades",
                    "tot_trailing_events",
                    "max_trade_drift_e8",
                    "cycle_flush_events",
                    "queue_abort_events",
                    "feeder_status_events",
                )
            },
            "block1_markouts": b1,
            "block2_echo_zero": {
                "29h": b2_29,
                "18h": b2_18,
                "14h": b2_14,
                "19h": b2_19,
            },
            "block3_spillover": {
                "open_fund_check_max_diff_e8": b3_spill["open_fund_check_max_diff_e8"],
                "cycle_flush_events": b3_spill["cycle_flush_events"],
                "arm_tier": {
                    f"{a}::{t}": v for (a, t), v in b3_spill["arm_tier"].items()
                },
                "comparisons": b3_spill["comparisons"],
            },
            "block3_glosten_milgrom": b3_gm,
            "block3_parity": {
                "rows": {f"{a}::{t}": v for (a, t), v in b3_par["rows"].items()},
                "m_budget": b3_par["m_budget"],
            },
        }
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
