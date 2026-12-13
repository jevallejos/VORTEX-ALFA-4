#!/usr/bin/env python3
"""Forensic 22h Delta, BreakevenDecay Rescue & Pre-Unlock 24h Audit (Pure Stdlib, Exact E8).

Read-only forensic extractor over a downloaded VORTEX-ALFA-4 snapshot (default:
data_local/audit_v4_22h), with an optional --seal-out flag to materialize a
causally-sealed (ts <= latest_state.ts_ns) mirror in scratch space without
mutating the original snapshot.

Strict Epistemic Separation:
  - [EMPIRICAL_REAL]: Direct measurement from snapshot JSON/JSONL files.
  - Zero new parameter fitting or data peeking over 18.05h..obs_h.
  - Zero network calls, UTF-8 no-BOM, LF-only, exact integer E8 arithmetic.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import shutil
import statistics
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any

E8 = 100_000_000
BPS_DENOM = 10_000
NS_PER_SEC = 1_000_000_000
NS_PER_MIN = 60 * NS_PER_SEC
NS_PER_HOUR = 3_600 * NS_PER_SEC
MK60_IN_FLIGHT_WINDOW_NS = 65_000_000_000
BABY_AGE_NS = 30 * NS_PER_MIN
BABY_UPNL_FLOOR_BPS = -250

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
CYCLE_ARMS = ("M1_CycleV1", "M4_CycleV1")
TIERS_ORDER = ("Micro64", "Tier500", "Control2000")
DIR_TO_ENUM = {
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
TIER_W0_E8 = {"Micro64": 64 * E8, "Tier500": 500 * E8, "Control2000": 2000 * E8}


def ts_utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def ts_hms(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%H:%M:%S")


def fmt_usd(e8: int, signed: bool = False) -> str:
    val = e8 / E8
    return f"${val:+,.2f}" if signed else f"${val:,.2f}"


def ratio_bps_ceil(loss_e8: int, g_e8: int) -> int:
    if loss_e8 <= 0:
        return 0
    if g_e8 <= 0:
        return 999_999
    return (loss_e8 * BPS_DENOM + g_e8 - 1) // g_e8


def trimmed_mean(vals: list[float], prop: float = 0.05) -> float:
    if not vals:
        return math.nan
    s = sorted(vals)
    k = int(len(s) * prop)
    if 2 * k >= len(s):
        return sum(s) / len(s)
    sub = s[k : len(s) - k]
    return sum(sub) / len(sub)


def is_baby_exempt(pos: dict[str, Any], now_ts_ns: int) -> tuple[bool, float, float]:
    age_ns = now_ts_ns - int(pos["entry_ts_ns"])
    not_e8 = abs(int(pos["qty_e8"]) * int(pos["entry_px_e8"])) // E8
    u_e8 = int(pos["upnl_e8"])
    upnl_bps = (u_e8 * BPS_DENOM) / not_e8 if not_e8 > 0 else -99_999.0
    exempt = age_ns < BABY_AGE_NS and upnl_bps > float(BABY_UPNL_FLOOR_BPS)
    return exempt, age_ns / NS_PER_MIN, upnl_bps


def load_jsonl(path: pathlib.Path) -> tuple[list[dict[str, Any]], list[str], int]:
    rows: list[dict[str, Any]] = []
    raw_lines: list[str] = []
    bad = 0
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            try:
                rows.append(json.loads(s))
                raw_lines.append(s)
            except Exception:
                bad += 1
    return rows, raw_lines, bad


def norm_non_qa_events(raw_lines: list[str], rows: list[dict[str, Any]], arm_tag: str) -> str:
    kept = [
        line.replace(arm_tag, "ARM")
        for line, obj in zip(raw_lines, rows)
        if obj.get("event_type") != "queue_abort"
    ]
    return "\n".join(kept)


def seal_snapshot_copy(
    snap_dir: pathlib.Path,
    seal_out: pathlib.Path,
    ls_ts: int,
    raw_data: dict[str, Any],
) -> dict[str, Any]:
    """Create a read-only causally-sealed mirror (ts <= latest_state.ts_ns)."""
    if seal_out.exists():
        shutil.rmtree(seal_out)
    vault_out = seal_out / "vault_v4_168h"
    vault_out.mkdir(parents=True, exist_ok=True)

    sum_src = snap_dir / "v4_168h_summary.json"
    if sum_src.exists():
        (seal_out / "v4_168h_summary.json").write_bytes(sum_src.read_bytes())

    ls_src = raw_data["vault_dir"] / "latest_state.json"
    (vault_out / "latest_state.json").write_bytes(ls_src.read_bytes())

    trimmed: dict[str, dict[str, int]] = {}
    sha_manifest: dict[str, str] = {}
    for arm in ALL_ARMS:
        arm_out = vault_out / arm
        arm_out.mkdir(parents=True, exist_ok=True)
        ad = raw_data["arms"][arm]
        trimmed[arm] = {}
        file_specs = [
            ("trades.jsonl", ad["trades_all"], ad["trades_raw"], "close_ts_ns"),
            ("events.jsonl", ad["events_all"], ad["events_raw"], "ts_ns"),
            ("regime_1m.jsonl", ad["regime_all"], ad["regime_raw"], "ts_ns"),
        ]
        for fname, objs, raws, ts_key in file_specs:
            kept_lines = [
                line for obj, line in zip(objs, raws) if int(obj[ts_key]) <= ls_ts
            ]
            trimmed[arm][fname] = len(raws) - len(kept_lines)
            out_path = arm_out / fname
            payload = ("\n".join(kept_lines) + "\n") if kept_lines else ""
            out_bytes = payload.encode("utf-8")
            out_path.write_bytes(out_bytes)
            sha_manifest[f"{arm}/{fname}"] = hashlib.sha256(out_bytes).hexdigest()[:16]
    return {"seal_out": str(seal_out), "trimmed": trimmed, "sha16": sha_manifest}


def load_bundle(snap_dir: pathlib.Path) -> dict[str, Any]:
    vault_dir = snap_dir / "vault_v4_168h"
    ls = json.loads((vault_dir / "latest_state.json").read_text(encoding="utf-8"))
    ls_ts = int(ls["ts_ns"])
    arms: dict[str, dict[str, Any]] = {}
    bad_total = 0
    for arm in ALL_ARMS:
        ad = vault_dir / arm
        tr, tr_raw, tr_bad = load_jsonl(ad / "trades.jsonl")
        ev, ev_raw, ev_bad = load_jsonl(ad / "events.jsonl")
        rg, rg_raw, rg_bad = load_jsonl(ad / "regime_1m.jsonl")
        bad_total += tr_bad + ev_bad + rg_bad
        tr_sealed = [t for t in tr if int(t["close_ts_ns"]) <= ls_ts]
        tr_post = [t for t in tr if int(t["close_ts_ns"]) > ls_ts]
        ev_sealed = [e for e in ev if int(e["ts_ns"]) <= ls_ts]
        ev_post = [e for e in ev if int(e["ts_ns"]) > ls_ts]
        rg_sealed = [r for r in rg if int(r["ts_ns"]) <= ls_ts]
        rg_post = [r for r in rg if int(r["ts_ns"]) > ls_ts]
        arms[arm] = {
            "trades_all": tr,
            "trades_raw": tr_raw,
            "trades": tr_sealed,
            "trades_post": tr_post,
            "events_all": ev,
            "events_raw": ev_raw,
            "events": ev_sealed,
            "events_post": ev_post,
            "regime_all": rg,
            "regime_raw": rg_raw,
            "regime": rg_sealed,
            "regime_post": rg_post,
            "bad": {"trades": tr_bad, "events": ev_bad, "regime": rg_bad},
        }
    t0_ns = int(arms["M1_CycleV1"]["regime"][0]["tiers"][0]["cycle_flush"]["cycle_start_ts_ns"])
    obs_h = (ls_ts - t0_ns) / NS_PER_HOUR
    return {
        "snap_dir": snap_dir,
        "vault_dir": vault_dir,
        "latest_state": ls,
        "ls_ts": ls_ts,
        "t0_ns": t0_ns,
        "obs_h": obs_h,
        "bad_total": bad_total,
        "arms": arms,
    }


def analyze_breakeven_decay(
    data: dict[str, Any], t_base_ns: int
) -> list[dict[str, Any]]:
    ls = data["latest_state"]
    ls_ts = data["ls_ts"]
    t0_ns = data["t0_ns"]
    records: list[dict[str, Any]] = []
    for arm in CANONICAL_ARMS:
        enum_arm = DIR_TO_ENUM[arm]
        tr_arm = data["arms"][arm]["trades"]
        op_arm = [p for p in ls["open_positions"] if p["arm"] == enum_arm]
        prs = [
            e
            for e in data["arms"][arm]["events"]
            if e.get("event_type") == "prune_action" and e.get("rule") == "BreakevenDecay"
        ]
        for pr in sorted(prs, key=lambda x: (int(x["ts_ns"]), str(x["tier"]), str(x["symbol"]))):
            p_ts = int(pr["ts_ns"])
            tier = str(pr["tier"])
            sym = str(pr["symbol"])
            side = str(pr["side"])
            matches_tr = [
                t
                for t in tr_arm
                if str(t["tier"]) == tier
                and str(t["symbol"]) == sym
                and str(t["side"]) == side
                and int(t["first_fill_ts_ns"]) <= p_ts <= int(t["close_ts_ns"])
            ]
            matches_op = [
                p
                for p in op_arm
                if str(p["tier"]) == tier
                and str(p["symbol"]) == sym
                and str(p["side"]) == side
                and int(p["entry_ts_ns"]) <= p_ts
            ]
            if matches_tr:
                t = matches_tr[0]
                er = str(t["exit_reason"])
                outcome = "FREE_RESCUE_TP" if er == "TakeProfitSv" else er
                net_e8 = int(t["net_e8"])
                close_h = (int(t["close_ts_ns"]) - t0_ns) / NS_PER_HOUR
                post_min = (int(t["close_ts_ns"]) - p_ts) / NS_PER_MIN
                dist_liq_pct = float(pr.get("dist_liq_pct", math.nan))
            elif matches_op:
                p = matches_op[0]
                outcome = "STILL_OPEN"
                net_e8 = int(p["upnl_e8"])
                close_h = (ls_ts - t0_ns) / NS_PER_HOUR
                post_min = (ls_ts - p_ts) / NS_PER_MIN
                mark = int(p["mark_px_e8"])
                liq = int(p["liq_px_e8"])
                dist_liq_pct = (abs(liq - mark) * 100.0 / mark) if mark > 0 else math.nan
            else:
                outcome = "UNMATCHED"
                net_e8 = 0
                close_h = math.nan
                post_min = math.nan
                dist_liq_pct = float(pr.get("dist_liq_pct", math.nan))
            records.append(
                {
                    "arm": arm,
                    "tier": tier,
                    "symbol": sym,
                    "side": side,
                    "prune_ts_ns": p_ts,
                    "prune_h": (p_ts - t0_ns) / NS_PER_HOUR,
                    "is_new_delta": p_ts > t_base_ns,
                    "cost_e8": int(pr.get("cost_e8", 0)),
                    "mae_bps": float(pr.get("mae_bps", 0.0)),
                    "outcome": outcome,
                    "net_or_upnl_e8": net_e8,
                    "close_or_obs_h": close_h,
                    "post_decay_min": post_min,
                    "dist_liq_pct": dist_liq_pct,
                }
            )
    return records


def audit_snapshot(snap_dir: pathlib.Path, baseline_pulse: int, seal_out: pathlib.Path | None) -> int:
    data = load_bundle(snap_dir)
    ls = data["latest_state"]
    ls_ts = data["ls_ts"]
    t0_ns = data["t0_ns"]
    obs_h = data["obs_h"]

    ref_reg = data["arms"]["M1_CycleV1"]["regime"]
    assert len(ref_reg) >= baseline_pulse, f"Need >= {baseline_pulse} pulses, got {len(ref_reg)}"
    base_rec = ref_reg[baseline_pulse - 1]
    assert int(base_rec["pulse_seq"]) == baseline_pulse
    t_base_ns = int(base_rec["ts_ns"])
    base_h = (t_base_ns - t0_ns) / NS_PER_HOUR

    print("=" * 124)
    print(f"[EMPIRICAL_REAL 0..{obs_h:.2f}h] VORTEX-ALFA-4 FORENSIC DELTA & PRE-UNLOCK 24H AUDIT")
    print("=" * 124)
    print(f"Snapshot dir       : {snap_dir.as_posix()} | run_id={ls['run_id']}")
    print(
        f"Snapshot cutoff    : pulse_seq={ls['pulse_seq']} ({ts_utc(ls_ts)} UTC, obs_h={obs_h:.4f}h) "
        f"| events={ls['events_processed']:,} | global_max_abs_drift_e8={ls['global_max_abs_drift_e8']}"
    )
    print(
        f"Baseline cutoff    : pulse_seq={baseline_pulse} ({ts_utc(t_base_ns)} UTC, base_h={base_h:.4f}h) "
        f"| delta_pulses=+{int(ls['pulse_seq']) - baseline_pulse} (+{obs_h - base_h:.4f}h)"
    )

    print("\n" + "-" * 124)
    print("SECTION 0: INTEGRITY, LITE CHECK, LIVE-COPY SKEW & CAUSAL SEAL VERIFICATION")
    print("-" * 124)
    ls_trades = sum(int(s["trades_closed"]) for s in ls["snapshots"])
    raw_trades = sum(len(data["arms"][a]["trades_all"]) for a in ALL_ARMS)
    sealed_trades = sum(len(data["arms"][a]["trades"]) for a in ALL_ARMS)
    qa_total = sum(
        1
        for a in ALL_ARMS
        for e in data["arms"][a]["events_all"]
        if e.get("event_type") == "queue_abort"
    )
    max_trade_drift = max(
        (abs(int(t["drift_e8"])) for a in ALL_ARMS for t in data["arms"][a]["trades_all"]),
        default=0,
    )
    max_reg_drift = max(
        (
            abs(int(tb["max_abs_drift_e8"]))
            for a in ALL_ARMS
            for r in data["arms"][a]["regime_all"]
            for tb in r["tiers"]
        ),
        default=0,
    )
    assert data["bad_total"] == 0
    assert int(ls["global_max_abs_drift_e8"]) == 0
    assert max_trade_drift == 0 and max_reg_drift == 0
    assert ls_trades == sealed_trades

    print(
        f"bad_lines={data['bad_total']} | max_trade_drift_e8={max_trade_drift} | max_reg_drift_e8={max_reg_drift} "
        f"| queue_abort_lines={qa_total} (expected 0 in LITE snapshot)"
    )
    print(
        f"Trades parity      : latest_state={ls_trades} | raw_vault={raw_trades} (skew={raw_trades - ls_trades:+d}) "
        f"| sealed_vault(ts<=ls_ts)={sealed_trades} (MATCH)"
    )

    for arm in ALL_ARMS:
        ad = data["arms"][arm]
        rg_last_ts = int(ad["regime_all"][-1]["ts_ns"])
        assert rg_last_ts == ls_ts, f"{arm} regime last ts mismatch"
        assert len(ad["events_post"]) == 0
        for t in ad["trades_post"]:
            ff_dt = (int(t["first_fill_ts_ns"]) - ls_ts) / 1e9
            cl_dt = (int(t["close_ts_ns"]) - ls_ts) / 1e9
            enum_arm = DIR_TO_ENUM[arm]
            op_match = [
                p
                for p in ls["open_positions"]
                if p["arm"] == enum_arm
                and p["tier"] == t["tier"]
                and p["symbol"] == t["symbol"]
                and p["side"] == t["side"]
                and int(p["entry_ts_ns"]) == int(t["first_fill_ts_ns"])
            ]
            print(
                f"  [LIVE_COPY_SKEW] {arm:10s} tid={t['trade_id']} {t['tier']:11s} {t['symbol']:10s} {t['side']:5s} "
                f"{t['exit_reason']} first_fill={ff_dt:+.2f}s close={cl_dt:+.2f}s net={fmt_usd(int(t['net_e8']), True)} "
                f"| in_latest_state_open={len(op_match)}"
            )

    tot_mk_joined = 0
    tot_mk_mature = 0
    tot_in_flight = 0
    for arm in ALL_ARMS:
        ad = data["arms"][arm]
        mk_map = {
            (str(e["tier"]), int(e["trade_id"])): e
            for e in ad["events"]
            if e.get("event_type") == "markout_update"
        }
        for t in ad["trades"]:
            key = (str(t["tier"]), int(t["trade_id"]))
            age_ns = ls_ts - int(t["close_ts_ns"])
            m = mk_map.get(key)
            if m is None:
                assert age_ns <= MK60_IN_FLIGHT_WINDOW_NS, f"Missing mature mk60: {arm} {key}"
                tot_in_flight += 1
            else:
                assert int(m["ref_ts_ns"]) == int(t["close_ts_ns"])
                assert int(m["ref_px_e8"]) == int(t["exit_px_e8"])
                assert m.get("completed") is True
                tot_mk_joined += 1
                if age_ns > MK60_IN_FLIGHT_WINDOW_NS:
                    tot_mk_mature += 1
    print(
        f"Markout parity     : {tot_mk_joined}/{sealed_trades} (mature>65s={tot_mk_mature}/{tot_mk_mature} 100.0%, "
        f"in_flight_mk60={tot_in_flight})"
    )

    for prefix in ("M1_Cycle", "M4_Cycle"):
        tag_arm = prefix.replace("_", "")
        b1_tr = "\n".join(data["arms"][f"{prefix}V1"]["trades_raw"]).replace(f"{tag_arm}V1", "ARM")
        b1_ev = norm_non_qa_events(
            data["arms"][f"{prefix}V1"]["events_raw"],
            data["arms"][f"{prefix}V1"]["events_all"],
            f"{tag_arm}V1",
        )
        tr_eq = []
        ev_eq = []
        for v in ("V2", "V3"):
            bx_tr = "\n".join(data["arms"][f"{prefix}{v}"]["trades_raw"]).replace(f"{tag_arm}{v}", "ARM")
            bx_ev = norm_non_qa_events(
                data["arms"][f"{prefix}{v}"]["events_raw"],
                data["arms"][f"{prefix}{v}"]["events_all"],
                f"{tag_arm}{v}",
            )
            tr_eq.append((v, b1_tr == bx_tr))
            ev_eq.append((v, b1_ev == bx_ev))
        assert all(ok for _, ok in tr_eq) and all(ok for _, ok in ev_eq)
        print(f"  {prefix}V1==V2==V3: trades_raw_eq={tr_eq} | events_non_qa_eq={ev_eq}")

    for arm in CYCLE_ARMS:
        enum_arm = DIR_TO_ENUM[arm]
        last_rg = data["arms"][arm]["regime"][-1]
        for tb in last_rg["tiers"]:
            tier = tb["tier"]
            l_red = int(tb["cycle_flush"]["red_close_cost_e8"])
            op_red = sum(
                -int(p["upnl_e8"])
                for p in ls["open_positions"]
                if p["arm"] == enum_arm and p["tier"] == tier and int(p["upnl_e8"]) < 0
            )
            assert l_red == op_red, f"L_red mismatch {arm} {tier}: {l_red} vs {op_red}"
    print("L_red parity       : sum(-open_red_upnl_e8) == red_close_cost_e8 (6/6 Cycle portfolios EXACT)")

    if seal_out is not None:
        sres = seal_snapshot_copy(snap_dir, seal_out, ls_ts, data)
        print(f"Sealed mirror out  : {sres['seal_out']}")
        trimmed_nz = {
            a: fdict
            for a, fdict in sres["trimmed"].items()
            if any(v > 0 for v in fdict.values())
        }
        print(f"Trimmed files      : {trimmed_nz}")

    print("\n" + "-" * 124)
    print(f"SECTION 1: DELTA {base_h:.2f}h (p={baseline_pulse}) -> {obs_h:.2f}h (p={ls['pulse_seq']}) [EMPIRICAL_REAL]")
    print("-" * 124)
    print("-- Table 1A: Arm-Level Closed Trade & Event Deltas --")
    print(
        f"{'Arm':10s} {'Tr@18h':>7s} {'Tr@22h':>7s} {'+Delta':>7s} | "
        f"{'Delta Exits (TP / Stub / Emg / Liq)':38s} | {'All Exits @22h (TP/Stub/Emg/Liq)':34s}"
    )
    for arm in ALL_ARMS:
        tr = data["arms"][arm]["trades"]
        tr_b = [t for t in tr if int(t["close_ts_ns"]) <= t_base_ns]
        tr_d = [t for t in tr if int(t["close_ts_ns"]) > t_base_ns]
        ex_d = Counter(t["exit_reason"] for t in tr_d)
        ex_a = Counter(t["exit_reason"] for t in tr)
        d_str = (
            f"{ex_d.get('TakeProfitSv',0):3d} / {ex_d.get('PruneAntiStub',0):2d} / "
            f"{ex_d.get('PruneEmergency',0):2d} / {ex_d.get('IsolatedLiquidation',0):2d}"
        )
        a_str = (
            f"{ex_a.get('TakeProfitSv',0):4d}/{ex_a.get('PruneAntiStub',0):2d}/"
            f"{ex_a.get('PruneEmergency',0):2d}/{ex_a.get('IsolatedLiquidation',0):2d}"
        )
        print(f"{arm:10s} {len(tr_b):7d} {len(tr):7d} {len(tr_d):+7d} | {d_str:38s} | {a_str}")

    print("\n-- Table 1B: 15 Canonical Arm x Tier Ledger Delta (p=1083 -> p=1355) --")
    print(
        f"{'Arm':10s} {'Tier':11s} | {'Wal@18h':>9s} {'Wal@22h':>9s} {'dWal':>8s} | "
        f"{'Eq@18h':>9s} {'Eq@22h':>9s} {'dEq':>8s} | {'uPnL@18h':>8s} {'uPnL@22h':>8s} | {'Zmb':>7s}"
    )
    for arm in CANONICAL_ARMS:
        r_b = data["arms"][arm]["regime"][baseline_pulse - 1]
        r_e = data["arms"][arm]["regime"][-1]
        for tier in TIERS_ORDER:
            tb = next(x for x in r_b["tiers"] if x["tier"] == tier)
            te = next(x for x in r_e["tiers"] if x["tier"] == tier)
            wb, we = int(tb["wallet_e8"]), int(te["wallet_e8"])
            eb, ee = int(tb["equity_mtm_e8"]), int(te["equity_mtm_e8"])
            ub, ue = int(tb["upnl_e8"]), int(te["upnl_e8"])
            zb, ze = int(tb["zombies_open"]), int(te["zombies_open"])
            print(
                f"{arm:10s} {tier:11s} | {fmt_usd(wb):>9s} {fmt_usd(we):>9s} {fmt_usd(we-wb,True):>8s} | "
                f"{fmt_usd(eb):>9s} {fmt_usd(ee):>9s} {fmt_usd(ee-eb,True):>8s} | "
                f"{fmt_usd(ub,True):>8s} {fmt_usd(ue,True):>8s} | {zb:2d}->{ze:2d}"
            )

    print("\n-- Table 1C: Itemized New Catastrophic Events (p > 1083, ts <= ls_ts) --")
    cat_reasons = {"PruneEmergency", "IsolatedLiquidation"}
    new_cats = []
    for arm in CANONICAL_ARMS:
        for t in data["arms"][arm]["trades"]:
            if int(t["close_ts_ns"]) > t_base_ns and t["exit_reason"] in cat_reasons:
                new_cats.append((arm, t))
    print(f"Total new catastrophic events across 5 canonical arms: {len(new_cats)}")
    for arm, t in sorted(new_cats, key=lambda x: (int(x[1]["close_ts_ns"]), x[0], x[1]["tier"])):
        op_h = (int(t["first_fill_ts_ns"]) - t0_ns) / NS_PER_HOUR
        cl_h = (int(t["close_ts_ns"]) - t0_ns) / NS_PER_HOUR
        sig60 = float(t["sigma_60s_bps"])
        sp = float(t["spread_byb_bps"])
        p1_cap = "P1_CAPTURED(sig>60)" if sig60 > 60.0 else "P1_ESCAPED(sig<=60)"
        print(
            f"  {arm:10s} {t['tier']:11s} {t['symbol']:10s} {t['side']:5s} {t['exit_reason']:19s} "
            f"open={op_h:6.3f}h close={cl_h:6.3f}h hold={cl_h-op_h:5.2f}h sig60={sig60:6.2f} sp={sp:5.2f} "
            f"net={fmt_usd(int(t['net_e8']),True):>7s} | {p1_cap}"
        )

    print("\n-- Table 1D: BreakevenDecay (@ 8h) Free-Rescue Audit (0..22.58h, Split <=18.05h vs >18.05h) --")
    decay_recs = analyze_breakeven_decay(data, t_base_ns)
    for rec in decay_recs:
        tag_new = "NEW>18h" if rec["is_new_delta"] else "PRE_18h"
        print(
            f"  [{tag_new}] {rec['arm']:10s} {rec['tier']:11s} {rec['symbol']:10s} {rec['side']:5s} "
            f"@ {rec['prune_h']:5.2f}h (mae={rec['mae_bps']:5.1f}bp) -> {rec['outcome']:15s} "
            f"{fmt_usd(rec['net_or_upnl_e8'],True):>8s} (t={rec['close_or_obs_h']:5.2f}h, "
            f"+{rec['post_decay_min']:5.1f}m post-decay)"
        )
    by_out = Counter(r["outcome"] for r in decay_recs)
    by_new = Counter(r["is_new_delta"] for r in decay_recs)
    tp_rescued_e8 = sum(r["net_or_upnl_e8"] for r in decay_recs if r["outcome"] == "FREE_RESCUE_TP")
    open_upnl_e8 = sum(r["net_or_upnl_e8"] for r in decay_recs if r["outcome"] == "STILL_OPEN")
    print(
        f"BreakevenDecay Summary: total={len(decay_recs)} (<=18h={by_new[False]}, >18h={by_new[True]}) | "
        f"outcomes={dict(by_out)} | TP_Rescued_Net={fmt_usd(tp_rescued_e8,True)} | Open_uPnL={fmt_usd(open_upnl_e8,True)}"
    )

    print("\n-- Table 1E: Updated M3_Ref (STANDARD_12) In-Place Audit @ 22.58h --")
    m3_tr = data["arms"]["M3_Ref"]["trades"]
    m3_mk = {
        (str(e["tier"]), int(e["trade_id"])): e
        for e in data["arms"]["M3_Ref"]["events"]
        if e.get("event_type") == "markout_update"
    }
    m3_open = [p for p in ls["open_positions"] if p["arm"] == "M3Ref"]
    for tier in TIERS_ORDER + ("ALL",):
        sub = m3_tr if tier == "ALL" else [t for t in m3_tr if t["tier"] == tier]
        z_sub = m3_open if tier == "ALL" else [p for p in m3_open if p["tier"] == tier]
        tps = [t for t in sub if t["exit_reason"] == "TakeProfitSv"]
        net_e8 = sum(int(t["net_e8"]) for t in sub)
        upnl_e8 = sum(int(p["upnl_e8"]) for p in z_sub)
        fill_mean = statistics.fmean(float(t["fill_ratio"]) for t in sub)
        holds = sorted(float(t["hold_ns"]) / 1e9 for t in sub)
        h_med = statistics.median(holds)
        h_p95 = holds[min(len(holds) - 1, int(0.95 * (len(holds) - 1)))]
        mk1 = [float(m3_mk[(t["tier"], int(t["trade_id"]))]["markout_1s_bps"]) for t in tps]
        mk5 = [float(m3_mk[(t["tier"], int(t["trade_id"]))]["markout_5s_bps"]) for t in tps]
        mk15 = [float(m3_mk[(t["tier"], int(t["trade_id"]))]["markout_15s_bps"]) for t in tps]
        mk60 = [float(m3_mk[(t["tier"], int(t["trade_id"]))]["markout_60s_bps"]) for t in tps]
        print(
            f"  M3_Ref [{tier:11s}] n={len(sub):3d}(TP={len(tps):3d}) Net={fmt_usd(net_e8,True):>7s} "
            f"Zomb={len(z_sub):2d}({fmt_usd(upnl_e8,True):>7s}) fill={fill_mean:.3f} "
            f"hold(med/p95)={h_med:.1f}s/{h_p95:.0f}s | mk1/5/15/60="
            f"{statistics.fmean(mk1):+.2f}/{statistics.fmean(mk5):+.2f}/{statistics.fmean(mk15):+.2f}/"
            f"{statistics.fmean(mk60):+.2f}(tr5={trimmed_mean(mk60):+.2f})"
        )

    print("\n" + "-" * 124)
    print(f"SECTION 2 & 3: LIVE WINDOW 18.00h..{obs_h:.2f}h & PRE-UNLOCK 24.00h RADIOGRAPHY (T-{24.0 - obs_h:.2f}h)")
    print("-" * 124)
    print("-- Table 2A: 6 Cycle Portfolios Evolution 18.05h -> 22.58h & Pre-Unlock 24h State --")
    print(
        f"{'Arm':10s} {'Tier':11s} | {'Wallet$':>9s} {'EqMTM$':>9s} {'G$':>8s} {'Gmin1':>6s} {'Gmin3':>6s} "
        f"{'Gc$':>8s} {'Debt$':>6s} {'L_red$':>8s} {'N(Mat)':>6s} {'L_mat$':>8s} | "
        f"{'r%':>7s} {'rc%':>6s} {'rmG%':>7s} {'rmGc%':>6s}"
    )
    pre_unlock_rows: list[dict[str, Any]] = []
    for arm in CYCLE_ARMS:
        enum_arm = DIR_TO_ENUM[arm]
        last_rg = data["arms"][arm]["regime"][-1]
        tr_arm = data["arms"][arm]["trades"]
        for tier in TIERS_ORDER:
            tb = next(x for x in last_rg["tiers"] if x["tier"] == tier)
            cf = tb["cycle_flush"]
            w_e8 = int(tb["wallet_e8"])
            eq_e8 = int(tb["equity_mtm_e8"])
            g_e8 = int(cf["cycle_realized_net_e8"])
            w_op_e8 = int(cf["w_op_e8"])
            gmin1_e8 = w_op_e8 // 100
            gmin3_e8 = (w_op_e8 * 150) // 10_000
            liq_debt_e8 = sum(
                -int(t["net_e8"])
                for t in tr_arm
                if t["tier"] == tier and t["exit_reason"] == "IsolatedLiquidation"
            )
            gc_e8 = g_e8 + liq_debt_e8
            l_e8 = int(cf["red_close_cost_e8"])
            n_red = int(cf["red_positions_count"])
            ops = [p for p in ls["open_positions"] if p["arm"] == enum_arm and p["tier"] == tier]
            l_mat_e8 = 0
            n_mat = 0
            l_bby_e8 = 0
            n_bby = 0
            for p in ops:
                u_e8 = int(p["upnl_e8"])
                if u_e8 < 0:
                    ex_bby, _, _ = is_baby_exempt(p, ls_ts)
                    if ex_bby:
                        l_bby_e8 += -u_e8
                        n_bby += 1
                    else:
                        l_mat_e8 += -u_e8
                        n_mat += 1
            r_bps = ratio_bps_ceil(l_e8, g_e8)
            rc_bps = ratio_bps_ceil(l_e8, gc_e8)
            rm_g_bps = ratio_bps_ceil(l_mat_e8, g_e8)
            rm_gc_bps = ratio_bps_ceil(l_mat_e8, gc_e8)
            print(
                f"{arm:10s} {tier:11s} | {fmt_usd(w_e8):>9s} {fmt_usd(eq_e8):>9s} {fmt_usd(g_e8,True):>8s} "
                f"{fmt_usd(gmin1_e8):>6s} {fmt_usd(gmin3_e8):>6s} {fmt_usd(gc_e8,True):>8s} "
                f"{fmt_usd(liq_debt_e8):>6s} {fmt_usd(l_e8):>8s} {n_red:2d}({n_mat:2d}) {fmt_usd(l_mat_e8):>8s} | "
                f"{r_bps/100:6.2f}% {rc_bps/100:5.2f}% {rm_g_bps/100:6.2f}% {rm_gc_bps/100:5.2f}%"
            )
            pre_unlock_rows.append(
                {
                    "arm": arm,
                    "tier": tier,
                    "g_e8": g_e8,
                    "gc_e8": gc_e8,
                    "gmin1_e8": gmin1_e8,
                    "gmin3_e8": gmin3_e8,
                    "l_e8": l_e8,
                    "l_mat_e8": l_mat_e8,
                    "n_red": n_red,
                    "n_mat": n_mat,
                    "n_bby": n_bby,
                    "r_bps": r_bps,
                    "rc_bps": rc_bps,
                    "rm_gc_bps": rm_gc_bps,
                }
            )

    print("\n-- Table 3B: Deterministic 24.00h Open Diagnosis (V1 @ 15.00% vs V2/V3 @ 10.00% vs 35.00% Cap) --")
    for row in pre_unlock_rows:
        g_e8 = row["g_e8"]
        gc_e8 = row["gc_e8"]
        l_e8 = row["l_e8"]
        l_mat_e8 = row["l_mat_e8"]
        # Max L allowed to hit 15% and 10% at constant G / Gc
        l_cap15_a = max(0, (g_e8 * 1500) // 10_000)
        l_cap10_a = max(0, (g_e8 * 1000) // 10_000)
        l_cap10_b = max(0, (gc_e8 * 1000) // 10_000)
        l_cap35_a = max(0, (g_e8 * 3500) // 10_000)
        l_cap35_b = max(0, (gc_e8 * 3500) // 10_000)
        need_v1 = max(0, l_e8 - l_cap15_a)
        need_v2a = max(0, l_e8 - l_cap10_a)
        need_v2b = max(0, l_mat_e8 - l_cap10_b)
        need_35a = max(0, l_e8 - l_cap35_a)
        need_35b = max(0, l_mat_e8 - l_cap35_b)
        v1_ok = g_e8 >= row["gmin1_e8"] and row["r_bps"] <= 1500 and row["n_red"] > 0
        v2a_ok = g_e8 >= row["gmin1_e8"] and row["r_bps"] <= 1000 and row["n_red"] > 0
        v3a_ok = g_e8 >= row["gmin3_e8"] and row["r_bps"] <= 1000 and row["n_red"] > 0
        v2b_ok = gc_e8 >= row["gmin1_e8"] and row["rm_gc_bps"] <= 1000 and row["n_mat"] > 0
        g_warn = "G<Gmin3" if g_e8 < row["gmin3_e8"] else ("G~Gmin1" if g_e8 < row["gmin1_e8"] * 2 else "G>=2xGmin")
        print(
            f"  {row['arm']:10s} {row['tier']:11s} [{g_warn:8s}] | "
            f"Fire24h(V1/V2A/V3A/V2B)=({v1_ok}/{v2a_ok}/{v3a_ok}/{v2b_ok}) | "
            f"UnwindNeeded_BlkA(15%={fmt_usd(need_v1)}, 10%={fmt_usd(need_v2a)}, 35%={fmt_usd(need_35a)}) | "
            f"BlkB_Mat(10%={fmt_usd(need_v2b)}, 35%={fmt_usd(need_35b)})"
        )

    print("\n-- Table 3C: Open Red Positions Concentration & Liquidation Tail Risk @ 22.58h (Cycle Arms) --")
    for arm in CYCLE_ARMS:
        enum_arm = DIR_TO_ENUM[arm]
        ops_red = [
            p for p in ls["open_positions"] if p["arm"] == enum_arm and int(p["upnl_e8"]) < 0
        ]
        by_sym: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for p in ops_red:
            by_sym[(str(p["symbol"]), str(p["side"]))].append(p)
        print(f"  [{arm}] total_red_positions={len(ops_red)}")
        for (sym, side), grp in sorted(by_sym.items(), key=lambda kv: sum(int(x["upnl_e8"]) for x in kv[1])):
            tot_u = sum(int(x["upnl_e8"]) for x in grp)
            tiers = [str(x["tier"])[0] for x in grp]
            ages_h = [(ls_ts - int(x["entry_ts_ns"])) / NS_PER_HOUR for x in grp]
            bby_flags = [is_baby_exempt(x, ls_ts)[0] for x in grp]
            dists = [
                (abs(int(x["liq_px_e8"]) - int(x["mark_px_e8"])) * 100.0 / int(x["mark_px_e8"]))
                for x in grp
                if int(x["mark_px_e8"]) > 0
            ]
            print(
                f"    {sym:12s} {side:5s} x{len(grp)} ({''.join(tiers):3s}) uPnL={fmt_usd(tot_u,True):>8s} "
                f"| age_h={min(ages_h):.2f}..{max(ages_h):.2f}h | dist_liq={min(dists):.2f}% | baby_exempt={any(bby_flags)}"
            )

    return 0


def run_self_tests() -> int:
    # 1. Exact ratio_bps_ceil
    assert ratio_bps_ceil(0, 100 * E8) == 0
    assert ratio_bps_ceil(15 * E8, 100 * E8) == 1500
    assert ratio_bps_ceil(15 * E8 + 1, 100 * E8) == 1501
    assert ratio_bps_ceil(1 * E8, 0) == 999_999

    # 2. Baby immunity boundary (<30m & uPnL > -250 bps)
    now = 1_797_050_000_000_000_000
    p_baby = {"entry_ts_ns": now - 10 * NS_PER_MIN, "qty_e8": E8, "entry_px_e8": 100 * E8, "upnl_e8": -2 * E8}
    p_crash = {"entry_ts_ns": now - 10 * NS_PER_MIN, "qty_e8": E8, "entry_px_e8": 100 * E8, "upnl_e8": -3 * E8}
    p_bound_age = {"entry_ts_ns": now - 30 * NS_PER_MIN, "qty_e8": E8, "entry_px_e8": 100 * E8, "upnl_e8": -E8 // 2}
    p_bound_bps = {"entry_ts_ns": now - 15 * NS_PER_MIN, "qty_e8": E8, "entry_px_e8": 100 * E8, "upnl_e8": -(250 * E8) // 100}
    assert is_baby_exempt(p_baby, now)[0] is True
    assert is_baby_exempt(p_crash, now)[0] is False
    assert is_baby_exempt(p_bound_age, now)[0] is False
    assert is_baby_exempt(p_bound_bps, now)[0] is False

    # 3. Causal seal mirror trims strictly > ls_ts
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        snap = root / "snap"
        vdir = snap / "vault_v4_168h"
        vdir.mkdir(parents=True)
        ls_obj = {"run_id": "test", "pulse_seq": 1, "ts_ns": now, "events_processed": 1, "global_max_abs_drift_e8": 0, "snapshots": [], "open_positions": []}
        (vdir / "latest_state.json").write_text(json.dumps(ls_obj), encoding="utf-8")
        for arm in ALL_ARMS:
            ad = vdir / arm
            ad.mkdir(parents=True)
            t_rows = [{"tier": "Micro64", "trade_id": 1, "close_ts_ns": now - 1000}]
            if arm == "M1_CycleV1":
                t_rows.append({"tier": "Micro64", "trade_id": 2, "close_ts_ns": now + 1})
            (ad / "trades.jsonl").write_text("\n".join(json.dumps(x) for x in t_rows) + "\n", encoding="utf-8")
            (ad / "events.jsonl").write_text(json.dumps({"event_type": "markout_update", "ts_ns": now}) + "\n", encoding="utf-8")
            (ad / "regime_1m.jsonl").write_text(
                json.dumps({"pulse_seq": 1, "ts_ns": now, "tiers": [{"tier": "Micro64", "cycle_flush": {"cycle_start_ts_ns": now - NS_PER_HOUR}}]}) + "\n",
                encoding="utf-8",
            )
        bundle = load_bundle(snap)
        sealed = root / "sealed"
        sres = seal_snapshot_copy(snap, sealed, now, bundle)
        assert sres["trimmed"]["M1_CycleV1"]["trades.jsonl"] == 1
        assert sres["trimmed"]["M4_CycleV1"]["trades.jsonl"] == 0
        sealed_lines = (sealed / "vault_v4_168h" / "M1_CycleV1" / "trades.jsonl").read_text(encoding="utf-8").splitlines()
        assert len(sealed_lines) == 1

    print("[PASS] 1. Exact ratio_bps_ceil")
    print("[PASS] 2. Baby Immunity exact boundaries (<30m & uPnL > -250 bps)")
    print("[PASS] 3. Causal seal mirror filtering (close_ts_ns <= latest_state.ts_ns)")
    print("ALL 3 AUDIT_V4_22H_DELTA SELF-TESTS PASSED")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Forensic 22h delta & pre-unlock 24h audit (read-only).")
    parser.add_argument("--snapshot-dir", type=pathlib.Path, default=pathlib.Path("data_local/audit_v4_22h"))
    parser.add_argument("--baseline-pulse", type=int, default=1083)
    parser.add_argument("--seal-out", type=pathlib.Path, default=None)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return run_self_tests()
    return audit_snapshot(args.snapshot_dir, args.baseline_pulse, args.seal_out)


if __name__ == "__main__":
    raise SystemExit(main())
