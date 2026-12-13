#!/usr/bin/env python3
"""Forensic Post-Unlock 24H Audit (~29.50h), Drought Autopsy (08:23 CLT / 11:23 UTC)
and Exact E8 L0 Reconciliation (Pure Python 3 Stdlib, Zero Network, Zero Prod Edits).

Strictly read-only over data_local/audit_v4_29h/ and data_local/audit_v4_22h/, with an
optional --seal-out flag to materialize a causally-sealed mirror (close_ts_ns <= ls_ts
and event ts_ns <= ls_ts) in scratch space without mutating the source snapshot.

Strict Epistemic Separation:
  - [EMPIRICAL_REAL 0..obs_h]: Direct measurement from sealed snapshot JSON/JSONL files.
  - Zero calibration or parameter tuning over 22.58h..obs_h.
  - Pure stdlib, UTF-8 without BOM, LF-only, exact integer i128 E8 arithmetic.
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

CLIP_NUM = 21
CLIP_DEN = 64
LEVERAGE_X = 5
MIN_CLIP_RATIO_V13 = 0.50  # src/domain/arms/m2_steroids_core.rs:16 V13_MIN_ENTRY_CLIP_RATIO
MAX_TOTAL_SLOTS = 10
V13_MAX_SAME_SIDE_SLOTS = 5
MIN_SIGMA_60S_BPS = 12.0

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
CYCLE_ALL_ARMS = (
    "M1_CycleV1",
    "M1_CycleV2",
    "M1_CycleV3",
    "M4_CycleV1",
    "M4_CycleV2",
    "M4_CycleV3",
)
CYCLE_CANONICAL_ARMS = ("M1_CycleV1", "M4_CycleV1")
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
TIER_W0_E8 = {"Micro64": 64 * E8, "Tier500": 500 * E8, "Control2000": 2_000 * E8}
STANDARD_12 = (
    "SOLUSDT",
    "SUIUSDT",
    "AVAXUSDT",
    "LINKUSDT",
    "NEARUSDT",
    "DOGEUSDT",
    "XRPUSDT",
    "ADAUSDT",
    "UNIUSDT",
    "DOTUSDT",
    "PENDLEUSDT",
    "XLMUSDT",
)
EXTRA_6 = ("EDENUSDT", "STRKUSDT", "ENAUSDT", "AAVEUSDT", "ALGOUSDT", "ZETAUSDT")


def ts_utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def ts_hms(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%H:%M:%S")


def fmt_usd(e8: int, signed: bool = False) -> str:
    sign = "-" if e8 < 0 else ("+" if signed else "")
    cents = (abs(e8) + 500_000) // 1_000_000
    return f"{sign}${cents // 100:,}.{cents % 100:02d}"


def fmt_usd4(e8: int, signed: bool = False) -> str:
    val = e8 / E8
    return f"${val:+,.4f}" if signed else f"${val:,.4f}"


def ratio_bps_ceil(loss_e8: int, g_e8: int) -> int | None:
    if g_e8 <= 0:
        return None
    if loss_e8 <= 0:
        return 0
    return (loss_e8 * BPS_DENOM + g_e8 - 1) // g_e8


def g_min_e8(w_op_e8: int, g_min_bps: int) -> int:
    return (w_op_e8 * g_min_bps) // BPS_DENOM if w_op_e8 > 0 else 0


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


def seal_snapshot_copy(
    snap_dir: pathlib.Path,
    seal_out: pathlib.Path,
    ls_ts: int,
    raw_data: dict[str, Any],
) -> dict[str, Any]:
    """Create a read-only causally-sealed mirror (close_ts_ns <= ls_ts & event ts_ns <= ls_ts)."""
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
            kept_lines = [line for obj, line in zip(objs, raws) if int(obj[ts_key]) <= ls_ts]
            trimmed[arm][fname] = len(raws) - len(kept_lines)
            out_path = arm_out / fname
            payload = ("\n".join(kept_lines) + "\n") if kept_lines else ""
            out_bytes = payload.encode("utf-8")
            out_path.write_bytes(out_bytes)
            sha_manifest[f"{arm}/{fname}"] = hashlib.sha256(out_bytes).hexdigest()[:16]
    return {"seal_out": str(seal_out), "trimmed": trimmed, "sha16": sha_manifest}


def reconcile_l0_exact_e8(data: dict[str, Any]) -> dict[str, Any]:
    """Exact integer E8 reconciliation between latest_state.json (EqMTM - W0) and L0 Base EqMTM.

    In ablation_ledger.rs, PortfolioLedger satisfies:
      EqMTM - W0 = (wallet_e8 + vault_locked_e8 - W0) + unrealized_pnl_e8
                 = realized_net_e8 + unrealized_pnl_e8   (drift_e8 == 0)
    Meanwhile, lab_integrated_v41_master.py computes L0 Base EqMTM as:
      L0 = sum(closed_trades.net_e8) + sum(open_positions.upnl_e8)
    Therefore:
      diff_e8 = (EqMTM - W0) - L0
              = gross_diff_e8 - open_fee_e8 - open_fund_e8
    where:
      gross_diff_e8 = (realized_net_e8 + fees_snap + fund_snap) - sum(closed.gross_e8)
      open_fee_e8   = fees_snap - sum(closed.fee_in_e8 + closed.fee_out_e8)
      open_fund_e8  = fund_snap - sum(closed.funding_e8)
    """
    ls = data["latest_state"]
    rows: list[dict[str, Any]] = []
    tot_eq_m_w0 = 0
    tot_l0 = 0
    tot_diff = 0
    tot_gross_diff = 0
    tot_open_fee = 0
    tot_open_fund = 0
    tot_vault = 0
    max_ledger_drift = 0

    for arm in EVAL_ARMS:
        enum_arm = DIR_TO_ENUM[arm]
        tr_arm = data["arms"][arm]["trades"]
        rg_last = data["arms"][arm]["regime"][-1]
        for tier in TIERS_ORDER:
            w0_e8 = TIER_W0_E8[tier]
            snap = next(s for s in ls["snapshots"] if s["arm"] == enum_arm and s["tier"] == tier)
            reg_t = next(x for x in rg_last["tiers"] if x["tier"] == tier)
            tr_t = [t for t in tr_arm if t["tier"] == tier]
            op_t = [p for p in ls["open_positions"] if p["arm"] == enum_arm and p["tier"] == tier]

            eq_e8 = int(snap["equity_mtm_e8"])
            wal_e8 = int(snap["wallet_e8"])
            vl_e8 = int(reg_t.get("vault_locked_e8", 0))
            rn_e8 = int(snap["realized_net_e8"])
            up_snap_e8 = int(snap["unrealized_pnl_e8"])
            fees_snap_e8 = int(snap["fees_e8"])
            fund_snap_e8 = int(snap["funding_e8"])

            # Verify exact ledger conservation on latest_state + regime vault_locked
            ledger_drift = abs((wal_e8 + vl_e8 - w0_e8) - rn_e8) + abs(
                (wal_e8 + vl_e8 + up_snap_e8) - eq_e8
            )
            max_ledger_drift = max(max_ledger_drift, ledger_drift)
            assert ledger_drift == 0, f"Ledger drift {arm} {tier}: {ledger_drift}"

            tr_net_e8 = sum(int(t["net_e8"]) for t in tr_t)
            tr_gross_e8 = sum(int(t["gross_e8"]) for t in tr_t)
            tr_fees_e8 = sum(int(t["fee_in_e8"]) + int(t["fee_out_e8"]) for t in tr_t)
            tr_fund_e8 = sum(int(t["funding_e8"]) for t in tr_t)
            op_upnl_e8 = sum(int(p["upnl_e8"]) for p in op_t)
            assert up_snap_e8 == op_upnl_e8, f"uPnL mismatch {arm} {tier}"

            eq_m_w0_e8 = eq_e8 - w0_e8
            l0_e8 = tr_net_e8 + op_upnl_e8
            diff_e8 = eq_m_w0_e8 - l0_e8

            cum_gross_e8 = rn_e8 + fees_snap_e8 + fund_snap_e8
            gross_diff_e8 = cum_gross_e8 - tr_gross_e8
            open_fee_e8 = fees_snap_e8 - tr_fees_e8
            open_fund_e8 = fund_snap_e8 - tr_fund_e8
            residual_e8 = diff_e8 - (gross_diff_e8 - open_fee_e8 - open_fund_e8)
            assert residual_e8 == 0, f"Reconcile residual {arm} {tier}: {residual_e8}"

            tot_eq_m_w0 += eq_m_w0_e8
            tot_l0 += l0_e8
            tot_diff += diff_e8
            tot_gross_diff += gross_diff_e8
            tot_open_fee += open_fee_e8
            tot_open_fund += open_fund_e8
            tot_vault += vl_e8

            rows.append(
                {
                    "arm": arm,
                    "tier": tier,
                    "eq_m_w0_e8": eq_m_w0_e8,
                    "l0_e8": l0_e8,
                    "diff_e8": diff_e8,
                    "gross_diff_e8": gross_diff_e8,
                    "open_fee_e8": open_fee_e8,
                    "open_fund_e8": open_fund_e8,
                    "vault_locked_e8": vl_e8,
                    "residual_e8": residual_e8,
                }
            )

    tot_res = tot_diff - (tot_gross_diff - tot_open_fee - tot_open_fund)
    assert tot_res == 0
    return {
        "rows": rows,
        "tot_eq_m_w0_e8": tot_eq_m_w0,
        "tot_l0_e8": tot_l0,
        "tot_diff_e8": tot_diff,
        "tot_gross_diff_e8": tot_gross_diff,
        "tot_open_fee_e8": tot_open_fee,
        "tot_open_fund_e8": tot_open_fund,
        "tot_vault_e8": tot_vault,
        "max_ledger_drift_e8": max_ledger_drift,
        "residual_e8": tot_res,
    }


def analyze_breakeven_decay(data: dict[str, Any], t_base_ns: int) -> list[dict[str, Any]]:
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
            elif matches_op:
                p = matches_op[0]
                outcome = "STILL_OPEN"
                net_e8 = int(p["upnl_e8"])
                close_h = (ls_ts - t0_ns) / NS_PER_HOUR
                post_min = (ls_ts - p_ts) / NS_PER_MIN
            else:
                outcome = "UNMATCHED"
                net_e8 = 0
                close_h = math.nan
                post_min = math.nan
            records.append(
                {
                    "arm": arm,
                    "tier": tier,
                    "symbol": sym,
                    "side": side,
                    "prune_ts_ns": p_ts,
                    "prune_h": (p_ts - t0_ns) / NS_PER_HOUR,
                    "is_new_delta": p_ts > t_base_ns,
                    "mae_bps": float(pr.get("mae_bps", 0.0)),
                    "outcome": outcome,
                    "net_or_upnl_e8": net_e8,
                    "close_or_obs_h": close_h,
                    "post_decay_min": post_min,
                }
            )
    return records


def settle_cycle_flush_e8(
    op_wallet_e8: int,
    vault_locked_e8: int,
    w0_e8: int,
    g_e8: int,
    reds_loss_e8: list[int],
) -> dict[str, int]:
    """Exact E8 CycleFlush settlement (50% Vault / r Reds / 50%-r Capital) with drift == 0."""
    l_close_e8 = sum(reds_loss_e8)
    assert l_close_e8 >= 0 and g_e8 > 0
    vault_transfer_e8 = g_e8 // 2
    net_post_e8 = g_e8 - vault_transfer_e8 - l_close_e8
    cap_retained_e8 = g_e8 - vault_transfer_e8 - l_close_e8
    new_op_wallet_e8 = op_wallet_e8 - l_close_e8 - vault_transfer_e8
    new_vault_e8 = vault_locked_e8 + vault_transfer_e8
    # Conservation: new_op_wallet + new_vault == op_wallet + vault_locked - l_close
    drift_e8 = (new_op_wallet_e8 + new_vault_e8) - (op_wallet_e8 + vault_locked_e8 - l_close_e8)
    assert drift_e8 == 0
    return {
        "l_close_e8": l_close_e8,
        "vault_transfer_e8": vault_transfer_e8,
        "cap_retained_e8": cap_retained_e8,
        "net_post_e8": net_post_e8,
        "new_op_wallet_e8": new_op_wallet_e8,
        "new_vault_e8": new_vault_e8,
        "new_w_op_e8": max(w0_e8, new_op_wallet_e8),
        "drift_e8": drift_e8,
    }


def section_0_integrity(
    data: dict[str, Any],
    data_22h: dict[str, Any] | None,
    baseline_pulse: int,
    seal_out: pathlib.Path | None,
) -> tuple[int, float]:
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

    print("=" * 128)
    print(f"[EMPIRICAL_REAL 0..{obs_h:.2f}h] VORTEX-ALFA-4 FORENSIC POST-UNLOCK 24H AUDIT & 08:23 CLT DROUGHT AUTOPSY")
    print("=" * 128)
    print(f"Snapshot dir       : {data['snap_dir'].as_posix()} | run_id={ls['run_id']}")
    print(
        f"Snapshot cutoff    : pulse_seq={ls['pulse_seq']} ({ts_utc(ls_ts)} UTC, obs_h={obs_h:.4f}h) "
        f"| events={ls['events_processed']:,} | global_max_abs_drift_e8={ls['global_max_abs_drift_e8']}"
    )
    print(
        f"Baseline cutoff    : pulse_seq={baseline_pulse} ({ts_utc(t_base_ns)} UTC, base_h={base_h:.4f}h) "
        f"| delta_pulses=+{int(ls['pulse_seq']) - baseline_pulse} (+{obs_h - base_h:.4f}h)"
    )

    print("\n" + "-" * 128)
    print("SECTION 0: INTEGRITY, LIVE-COPY SKEW, CAUSAL SEAL & EXACT L0 <-> latest_state.json RECONCILIATION")
    print("-" * 128)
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
        f"| sealed_vault(close_ts_ns<=ls_ts)={sealed_trades} (MATCH)"
    )

    for arm in ALL_ARMS:
        ad = data["arms"][arm]
        rg_last_ts = int(ad["regime_all"][-1]["ts_ns"])
        assert rg_last_ts == ls_ts, f"{arm} regime last ts mismatch"
        assert len(ad["regime_post"]) == 0
        for e in ad["events_post"]:
            dt_s = (int(e["ts_ns"]) - ls_ts) / 1e9
            print(
                f"  [LIVE_COPY_SKEW_EVENT] {arm:10s} {e['event_type']:14s} {e.get('tier',''):11s} "
                f"{e.get('symbol',''):10s} tid={e.get('trade_id','')} dt={dt_s:+.2f}s"
            )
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
                f"  [LIVE_COPY_SKEW_TRADE] {arm:10s} tid={t['trade_id']} {t['tier']:11s} {t['symbol']:10s} {t['side']:5s} "
                f"{t['exit_reason']} first_fill={ff_dt:+.2f}s close={cl_dt:+.2f}s net={fmt_usd(int(t['net_e8']), True)} "
                f"| in_latest_state_open={len(op_match)}"
            )

    tot_mk_joined = 0
    tot_mk_mature = 0
    tot_in_flight = 0
    in_flight_arms: dict[str, int] = {}
    for arm in ALL_ARMS:
        ad = data["arms"][arm]
        mk_map = {
            (str(e["tier"]), int(e["trade_id"])): e
            for e in ad["events"]
            if e.get("event_type") == "markout_update"
        }
        arm_if = 0
        for t in ad["trades"]:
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
            in_flight_arms[arm] = arm_if
    print(
        f"Markout parity     : {tot_mk_joined}/{sealed_trades} (mature>65s={tot_mk_mature}/{tot_mk_mature} 100.0%, "
        f"in_flight_mk60<=65s={tot_in_flight} {in_flight_arms})"
    )

    for arm in CYCLE_ALL_ARMS:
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
    print("L_red parity       : sum(-open_red_upnl_e8) == red_close_cost_e8 (18/18 Cycle portfolios EXACT)")

    if seal_out is not None:
        sres = seal_snapshot_copy(data["snap_dir"], seal_out, ls_ts, data)
        print(f"Sealed mirror out  : {sres['seal_out']}")
        trimmed_nz = {
            a: fdict
            for a, fdict in sres["trimmed"].items()
            if any(v > 0 for v in fdict.values())
        }
        print(f"Trimmed files      : {trimmed_nz}")

    print("\n-- Table 0A: Exact E8 Reconciliation of L0 Base EqMTM vs latest_state.json (4 Eval Arms = 12 Portfolios) --")
    print(
        "  Formula: diff = (EqMTM - W0) - (sum(closed.net) + sum(open.upnl)) = gross_diff_partial - open_entry_fees - open_funding (residual_e8 == 0)"
    )
    bundles_to_reconcile: list[tuple[str, dict[str, Any]]] = []
    if data_22h is not None:
        bundles_to_reconcile.append((f"22.58h (p={data_22h['latest_state']['pulse_seq']})", data_22h))
    bundles_to_reconcile.append((f"{obs_h:.2f}h (p={ls['pulse_seq']})", data))

    for label, bdl in bundles_to_reconcile:
        rec = reconcile_l0_exact_e8(bdl)
        print(
            f"\n  [{label}] Sum(EqMTM-W0)={fmt_usd4(rec['tot_eq_m_w0_e8'], True)} | L0={fmt_usd4(rec['tot_l0_e8'], True)} "
            f"| diff={fmt_usd4(rec['tot_diff_e8'], True)} | gross_diff={fmt_usd4(rec['tot_gross_diff_e8'], True)} "
            f"| -open_fee={fmt_usd4(-rec['tot_open_fee_e8'], True)} | -open_fund={fmt_usd4(-rec['tot_open_fund_e8'], True)} "
            f"| vault={fmt_usd4(rec['tot_vault_e8'])} | max_ledger_drift={rec['max_ledger_drift_e8']} | residual_e8={rec['residual_e8']}"
        )
        print(
            f"  {'Arm':10s} {'Tier':11s} | {'EqMTM-W0':>11s} {'L0_Base':>11s} {'diff':>10s} | "
            f"{'gross_diff':>10s} {'-open_fee':>10s} {'-open_fund':>11s} {'Vault$':>8s} {'res_e8':>6s}"
        )
        for row in rec["rows"]:
            print(
                f"  {row['arm']:10s} {row['tier']:11s} | {fmt_usd4(row['eq_m_w0_e8'], True):>11s} "
                f"{fmt_usd4(row['l0_e8'], True):>11s} {fmt_usd4(row['diff_e8'], True):>10s} | "
                f"{fmt_usd4(row['gross_diff_e8'], True):>10s} {fmt_usd4(-row['open_fee_e8'], True):>10s} "
                f"{fmt_usd4(-row['open_fund_e8'], True):>11s} {fmt_usd4(row['vault_locked_e8']):>8s} {row['residual_e8']:6d}"
            )

    return t_base_ns, base_h


def section_1_drought_autopsy(data: dict[str, Any]) -> None:
    ls = data["latest_state"]
    ls_ts = data["ls_ts"]
    t0_ns = data["t0_ns"]
    obs_h = data["obs_h"]

    print("\n" + "-" * 128)
    print(f"SECTION 1: FORENSIC AUTOPSY OF SHOT DROUGHT SINCE 08:23 CLT (11:23 UTC) [EMPIRICAL_REAL 0..{obs_h:.2f}h]")
    print("-" * 128)

    # 1.1 Pulse continuity across all 9 vaults
    print("-- Table 1A: Pulse Continuity Across All 9 Vaults (1m Regime Series) --")
    for arm in ALL_ARMS:
        rg = data["arms"][arm]["regime"]
        dts = [(int(rg[i]["ts_ns"]) - int(rg[i - 1]["ts_ns"])) / 1e9 for i in range(1, len(rg))]
        anomalies = [
            (rg[i]["pulse_seq"], ts_hms(int(rg[i]["ts_ns"])), dts[i - 1])
            for i in range(1, len(rg))
            if dts[i - 1] > 65.0 or dts[i - 1] < 55.0
        ]
        assert len(rg) == int(ls["pulse_seq"])
        print(
            f"  {arm:10s}: pulses={len(rg)} | dt(min/med/max)={min(dts):.2f}s/{statistics.median(dts):.2f}s/{max(dts):.2f}s "
            f"| gaps(>65s or <55s)={len(anomalies)}"
        )

    # 1.2 Trade cadence by 15-min buckets from 10:30 UTC to end
    t_1030 = int(datetime(2026, 12, 12, 10, 30, 0, tzinfo=timezone.utc).timestamp() * NS_PER_SEC)
    t_1123 = int(datetime(2026, 12, 12, 11, 23, 0, tzinfo=timezone.utc).timestamp() * NS_PER_SEC)
    t_0600 = int(datetime(2026, 12, 12, 6, 0, 0, tzinfo=timezone.utc).timestamp() * NS_PER_SEC)
    buckets = ("10:30", "10:45", "11:00", "11:15", "11:30", "11:45", "12:00")

    print("\n-- Table 1B: 15-Min Open & Close Cadence (10:30..12:11:37 UTC | 07:30..09:11:37 CLT) --")
    print(f"  {'Arm':10s} | {'OPENS (10:30..12:00 UTC)':45s} | {'CLOSES (10:30..12:00 UTC)':45s} | {'LastOpen':8s} {'LastClose':9s}")
    for arm in CANONICAL_ARMS + ("M1_CycleV3", "M4_CycleV3"):
        enum_arm = DIR_TO_ENUM[arm]
        tr = data["arms"][arm]["trades"]
        op_b: Counter[str] = Counter()
        cl_b: Counter[str] = Counter()
        all_open_ts = [int(t["first_fill_ts_ns"]) for t in tr] + [
            int(p["entry_ts_ns"]) for p in ls["open_positions"] if p["arm"] == enum_arm
        ]
        all_close_ts = [int(t["close_ts_ns"]) for t in tr]
        for ts in all_open_ts:
            if ts >= t_1030:
                dt = datetime.fromtimestamp(ts / 1e9, tz=timezone.utc)
                op_b[f"{dt.hour:02d}:{(dt.minute // 15) * 15:02d}"] += 1
        for ts in all_close_ts:
            if ts >= t_1030:
                dt = datetime.fromtimestamp(ts / 1e9, tz=timezone.utc)
                cl_b[f"{dt.hour:02d}:{(dt.minute // 15) * 15:02d}"] += 1
        op_s = " ".join(f"{k}:{op_b[k]:2d}" for k in buckets)
        cl_s = " ".join(f"{k}:{cl_b[k]:2d}" for k in buckets)
        print(f"  {arm:10s} | {op_s} | {cl_s} | {ts_hms(max(all_open_ts)):8s} {ts_hms(max(all_close_ts)):9s}")

    print("\n-- Table 1C: Per-(Arm x Tier) Activity >= 11:23:00 UTC (08:23:00 CLT) & Symbol Breakdown --")
    for arm in CANONICAL_ARMS:
        enum_arm = DIR_TO_ENUM[arm]
        tr = data["arms"][arm]["trades"]
        for tier in TIERS_ORDER:
            tr_t = [t for t in tr if t["tier"] == tier]
            op_t = [p for p in ls["open_positions"] if p["arm"] == enum_arm and p["tier"] == tier]
            cl_after = [t for t in tr_t if int(t["close_ts_ns"]) >= t_1123]
            op_after_closed = [t for t in tr_t if int(t["first_fill_ts_ns"]) >= t_1123]
            op_after_open = [p for p in op_t if int(p["entry_ts_ns"]) >= t_1123]
            syms_after = Counter([t["symbol"] for t in op_after_closed] + [p["symbol"] for p in op_after_open])
            last_op = max(
                [int(t["first_fill_ts_ns"]) for t in tr_t] + [int(p["entry_ts_ns"]) for p in op_t],
                default=0,
            )
            last_cl = max([int(t["close_ts_ns"]) for t in tr_t], default=0)
            snap = next(s for s in ls["snapshots"] if s["arm"] == enum_arm and s["tier"] == tier)
            print(
                f"  {arm:10s} {tier:11s} | slots={snap['active_slots']:2d}(L={snap['active_longs']},S={snap['active_shorts']}) "
                f"| >=11:23 open={len(op_after_closed)+len(op_after_open):2d} close={len(cl_after):2d} "
                f"| last_op={ts_hms(last_op)} last_cl={ts_hms(last_cl)} | syms={dict(syms_after)}"
            )

    # 1.3 Hypothesis (b): Free margin & passes_min_entry_clip exact check across all 27 portfolios
    print("\n-- Table 1D: Hypothesis (b) Margin Saturation & Slot Cap Audit @ 29.50h (All 27 Portfolios) --")
    print(
        f"  {'Arm':10s} {'Tier':11s} | {'Slots(L/S)':10s} {'Wallet$':>9s} {'LockedM$':>8s} {'FreeW$':>8s} "
        f"{'Clip$':>7s} {'MinReq$':>7s} {'ClipOK':>6s} {'SkipMin':>7s} | {'Trapped Open Symbols (Age_h)'}"
    )
    for arm in ALL_ARMS:
        enum_arm = DIR_TO_ENUM[arm]
        last_rg = data["arms"][arm]["regime"][-1]
        for tier in TIERS_ORDER:
            snap = next(s for s in ls["snapshots"] if s["arm"] == enum_arm and s["tier"] == tier)
            reg_t = next(x for x in last_rg["tiers"] if x["tier"] == tier)
            ops = [p for p in ls["open_positions"] if p["arm"] == enum_arm and p["tier"] == tier]
            locked_m_e8 = sum(
                (abs(int(p["qty_e8"]) * int(p["entry_px_e8"])) // E8) // LEVERAGE_X for p in ops
            )
            wal_e8 = int(snap["wallet_e8"])
            free_e8 = wal_e8 - locked_m_e8
            clip_e8 = int(reg_t["effective_clip_e8"])
            min_req_not_e8 = int(math.ceil(clip_e8 * MIN_CLIP_RATIO_V13))
            clip_ok = (free_e8 * LEVERAGE_X) >= min_req_not_e8
            assert int(snap["skipped_min_notional_count"]) == 0
            trapped = []
            for p in ops:
                age_h = (ls_ts - int(p["entry_ts_ns"])) / NS_PER_HOUR
                trapped.append(f"{p['symbol'].replace('USDT','')}{p['side'][0]}({age_h:.1f}h)")
            if arm in CANONICAL_ARMS or tier == "Micro64":
                sl_str = f"{snap['active_slots']:2d}({snap['active_longs']}/{snap['active_shorts']})"
                print(
                    f"  {arm:10s} {tier:11s} | {sl_str:10s} {fmt_usd(wal_e8):>9s} {fmt_usd(locked_m_e8):>8s} "
                    f"{fmt_usd(free_e8):>8s} {fmt_usd(clip_e8):>7s} {fmt_usd(min_req_not_e8):>7s} {str(clip_ok):>6s} "
                    f"{snap['skipped_min_notional_count']:7d} | {', '.join(trapped)}"
                )

    # 1.4 Hypothesis (d): Saturday volatility collapse (06:00..11:23 vs 11:23..12:11 UTC)
    print("\n-- Table 1E: Hypothesis (d) Saturday Volatility & Spread Audit (06:00-11:23 UTC vs 11:23-12:11 UTC) --")
    print(f"  Gate: MIN_SIGMA_60S_BPS = {MIN_SIGMA_60S_BPS:.1f} bps (src/domain/signals/ablation_signals.rs:13)")
    for arm_label, arm_key in (("HIVOL_12 (M1_Ref)", "M1_Ref"), ("UNIVERSE_18 (M4_Ref)", "M4_Ref")):
        prev_sig: dict[str, list[float]] = defaultdict(list)
        late_sig: dict[str, list[float]] = defaultdict(list)
        prev_sp: dict[str, list[float]] = defaultdict(list)
        late_sp: dict[str, list[float]] = defaultdict(list)
        for r in data["arms"][arm_key]["regime"]:
            ts = int(r["ts_ns"])
            if ts < t_0600:
                continue
            target_sig = late_sig if ts >= t_1123 else prev_sig
            target_sp = late_sp if ts >= t_1123 else prev_sp
            for sym_obj in r["symbols"]:
                sym = str(sym_obj["symbol"])
                target_sig[sym].append(float(sym_obj["sigma_60s_bps"]))
                target_sp[sym].append(float(sym_obj["spread_bps"]))
        print(f"\n  [{arm_label}] (prev_mins={len(next(iter(prev_sig.values())))}, late_mins={len(next(iter(late_sig.values())))})")
        print(
            f"  {'Symbol':13s} {'Set':6s} | {'PrevSigMean':>11s} {'Prev>=12%':>9s} {'PrevSpMed':>9s} | "
            f"{'LateSigMean':>11s} {'Late>=12%':>9s} {'LateSpMed':>9s} | {'LateTr(M1/M4_Ref)':17s}"
        )
        tr_m1_cnt = Counter(t["symbol"] for t in data["arms"]["M1_Ref"]["trades"] if int(t["first_fill_ts_ns"]) >= t_1123)
        tr_m4_cnt = Counter(t["symbol"] for t in data["arms"]["M4_Ref"]["trades"] if int(t["first_fill_ts_ns"]) >= t_1123)
        for sym in sorted(late_sig):
            ps = prev_sig[sym]
            lsig = late_sig[sym]
            p_pct = sum(1 for x in ps if x >= MIN_SIGMA_60S_BPS) * 100.0 / len(ps)
            l_pct = sum(1 for x in lsig if x >= MIN_SIGMA_60S_BPS) * 100.0 / len(lsig)
            tag_set = "STD12" if sym in STANDARD_12 else ("EXT6" if sym in EXTRA_6 else "HIVOL")
            print(
                f"  {sym:13s} {tag_set:6s} | {statistics.fmean(ps):11.2f} {p_pct:8.1f}% {statistics.median(prev_sp[sym]):9.2f} | "
                f"{statistics.fmean(lsig):11.2f} {l_pct:8.1f}% {statistics.median(late_sp[sym]):9.2f} | "
                f"{tr_m1_cnt.get(sym,0):4d} / {tr_m4_cnt.get(sym,0):4d}"
            )

    # 1.5 Non-markout critical events 10:30..12:12 UTC & Telegram silence explanation
    print("\n-- Table 1F: Critical Non-Markout Events (10:30..12:12 UTC) & Telegram Filter Audit --")
    ev_rows: list[tuple[int, str, dict[str, Any]]] = []
    for arm in CANONICAL_ARMS + ("M1_CycleV3", "M4_CycleV3"):
        for e in data["arms"][arm]["events"]:
            et = str(e.get("event_type"))
            if int(e["ts_ns"]) >= t_1030 and et not in ("markout_update", "funding_settlement"):
                ev_rows.append((int(e["ts_ns"]), arm, e))
    for ts, arm, e in sorted(ev_rows, key=lambda x: (x[0], x[1])):
        et = str(e.get("event_type"))
        val = e.get("amount_e8") or e.get("cost_e8") or e.get("net_e8") or 0
        print(
            f"  {ts_hms(ts)} UTC ({ts_hms(ts - 3*NS_PER_HOUR)} CLT) | {arm:10s} {str(e.get('tier','')):11s} "
            f"{et:15s} sym={str(e.get('symbol','')):10s} rule={str(e.get('rule','')):14s} val={fmt_usd(int(val))}"
        )


def section_2_delta_and_catastrophes(data: dict[str, Any], t_base_ns: int, base_h: float) -> None:
    ls = data["latest_state"]
    obs_h = data["obs_h"]
    t0_ns = data["t0_ns"]

    print("\n" + "-" * 128)
    print(f"SECTION 2: DELTA REAL {base_h:.2f}h (p=1355) -> {obs_h:.2f}h (p={ls['pulse_seq']}) [EMPIRICAL_REAL]")
    print("-" * 128)

    print("-- Table 2A: Arm-Level Closed Trade & Event Deltas (All 9 Arms) --")
    print(
        f"{'Arm':10s} {'Tr@22h':>7s} {'Tr@29h':>7s} {'+Delta':>7s} | "
        f"{'Delta Exits (TP / Stub / Emg / Liq / CF)':42s} | {'All Exits @29h (TP/Stub/Emg/Liq/CF)':36s} | {'Events (QA/MK/FD/PR/LQ/VS)'}"
    )
    for arm in ALL_ARMS:
        tr = data["arms"][arm]["trades"]
        tr_b = [t for t in tr if int(t["close_ts_ns"]) <= t_base_ns]
        tr_d = [t for t in tr if int(t["close_ts_ns"]) > t_base_ns]
        ex_d = Counter(t["exit_reason"] for t in tr_d)
        ex_a = Counter(t["exit_reason"] for t in tr)
        cf_d = sum(v for k, v in ex_d.items() if k.startswith("CycleFlush"))
        cf_a = sum(v for k, v in ex_a.items() if k.startswith("CycleFlush"))
        ec = Counter(e["event_type"] for e in data["arms"][arm]["events"])
        d_str = (
            f"{ex_d.get('TakeProfitSv',0):4d} / {ex_d.get('PruneAntiStub',0):2d} / "
            f"{ex_d.get('PruneEmergency',0):2d} / {ex_d.get('IsolatedLiquidation',0):2d} / {cf_d:2d}"
        )
        a_str = (
            f"{ex_a.get('TakeProfitSv',0):4d}/{ex_a.get('PruneAntiStub',0):2d}/"
            f"{ex_a.get('PruneEmergency',0):2d}/{ex_a.get('IsolatedLiquidation',0):2d}/{cf_a:2d}"
        )
        ev_str = (
            f"{ec.get('queue_abort',0)}/{ec.get('markout_update',0)}/"
            f"{ec.get('funding_settlement',0)}/{ec.get('prune_action',0)}/{ec.get('liquidation',0)}/{ec.get('vault_sweep',0)}"
        )
        print(f"{arm:10s} {len(tr_b):7d} {len(tr):7d} {len(tr_d):+7d} | {d_str:42s} | {a_str:36s} | {ev_str}")

    print("\n-- Table 2B: 9 Arms x 3 Tiers Ledger Delta (p=1355 -> p=1770, 27 Portfolios) --")
    print(
        f"{'Arm':10s} {'Tier':11s} | {'Wal@22h':>9s} {'Wal@29h':>9s} {'dWal':>8s} | "
        f"{'Eq@22h':>9s} {'Eq@29h':>9s} {'dEq':>8s} | {'uPnL@22h':>8s} {'uPnL@29h':>8s} | {'Vault$':>7s} {'Zmb':>7s}"
    )
    for arm in ALL_ARMS:
        r_b = next(r for r in data["arms"][arm]["regime"] if int(r["ts_ns"]) == t_base_ns)
        r_e = data["arms"][arm]["regime"][-1]
        for tier in TIERS_ORDER:
            tb = next(x for x in r_b["tiers"] if x["tier"] == tier)
            te = next(x for x in r_e["tiers"] if x["tier"] == tier)
            wb, we = int(tb["wallet_e8"]), int(te["wallet_e8"])
            eb, ee = int(tb["equity_mtm_e8"]), int(te["equity_mtm_e8"])
            ub, ue = int(tb["upnl_e8"]), int(te["upnl_e8"])
            vl = int(te.get("vault_locked_e8", 0))
            zb, ze = int(tb["zombies_open"]), int(te["zombies_open"])
            print(
                f"{arm:10s} {tier:11s} | {fmt_usd(wb):>9s} {fmt_usd(we):>9s} {fmt_usd(we-wb,True):>8s} | "
                f"{fmt_usd(eb):>9s} {fmt_usd(ee):>9s} {fmt_usd(ee-eb,True):>8s} | "
                f"{fmt_usd(ub,True):>8s} {fmt_usd(ue,True):>8s} | {fmt_usd(vl):>7s} {zb:2d}->{ze:2d}"
            )

    print("\n-- Table 2C: Itemized New Catastrophic Events (p > 1355, ts <= ls_ts) & Bidirectional Whip Audit --")
    cat_reasons = {"PruneEmergency", "IsolatedLiquidation"}
    new_cats = [
        (arm, t)
        for arm in CANONICAL_ARMS
        for t in data["arms"][arm]["trades"]
        if int(t["close_ts_ns"]) > t_base_ns and t["exit_reason"] in cat_reasons
    ]
    print(f"Total new catastrophic events across 5 canonical arms (22.58h..{obs_h:.2f}h): {len(new_cats)}")
    for arm, t in sorted(new_cats, key=lambda x: (int(x[1]["close_ts_ns"]), x[0], x[1]["tier"])):
        op_h = (int(t["first_fill_ts_ns"]) - t0_ns) / NS_PER_HOUR
        cl_h = (int(t["close_ts_ns"]) - t0_ns) / NS_PER_HOUR
        sig60 = float(t["sigma_60s_bps"])
        sp = float(t["spread_byb_bps"])
        p1_cap = "P1_CAPTURED(sig>60)" if sig60 > 60.0 else "P1_ESCAPED(sig<=60)"
        print(
            f"  {arm:10s} {t['tier']:11s} {t['symbol']:10s} {t['side']:5s} {t['exit_reason']:19s} "
            f"open={op_h:6.3f}h close={cl_h:6.3f}h({ts_hms(int(t['close_ts_ns']))}) hold={cl_h-op_h:5.2f}h "
            f"sig60={sig60:6.2f} sp={sp:5.2f} net={fmt_usd(int(t['net_e8']),True):>7s} | {p1_cap}"
        )

    # Descriptive post-14.3h repeat-symbol catastrophe count (zero parameter fitting)
    t_143 = t0_ns + int(14.3 * NS_PER_HOUR)
    whip_tot = 0
    whip_repeat = 0
    whip_opp_side = 0
    for arm in EVAL_ARMS:
        cats = sorted(
            [t for t in data["arms"][arm]["trades"] if t["exit_reason"] in cat_reasons],
            key=lambda x: int(x["close_ts_ns"]),
        )
        seen_by_tier_sym: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for c in cats:
            key = (str(c["tier"]), str(c["symbol"]))
            if int(c["close_ts_ns"]) > t_143:
                whip_tot += 1
                prevs = seen_by_tier_sym[key]
                if prevs:
                    whip_repeat += 1
                    if any(str(p["side"]) != str(c["side"]) for p in prevs):
                        whip_opp_side += 1
            seen_by_tier_sym[key].append(c)
    print(
        f"Descriptive Repeat-Symbol Whip (close > 14.30h): {whip_repeat}/{whip_tot} post-14.3h catastrophes "
        f"occurred in a (arm,tier,symbol) with prior catastrophe (opposite-side whip={whip_opp_side}/{whip_tot})"
    )

    print(f"\n-- Table 2D: BreakevenDecay (@ 8h) Free-Rescue Audit (0..{obs_h:.2f}h, Split <=22.58h vs >22.58h) --")
    decay_recs = analyze_breakeven_decay(data, t_base_ns)
    for rec in decay_recs:
        tag_new = "NEW>22h" if rec["is_new_delta"] else "PRE_22h"
        print(
            f"  [{tag_new}] {rec['arm']:10s} {rec['tier']:11s} {rec['symbol']:10s} {rec['side']:5s} "
            f"@ {rec['prune_h']:5.2f}h (mae={rec['mae_bps']:5.1f}bp) -> {rec['outcome']:19s} "
            f"{fmt_usd(rec['net_or_upnl_e8'],True):>8s} (t={rec['close_or_obs_h']:5.2f}h, +{rec['post_decay_min']:5.1f}m)"
        )
    by_out = Counter(r["outcome"] for r in decay_recs)
    by_new = Counter(r["is_new_delta"] for r in decay_recs)
    tp_rescued_e8 = sum(r["net_or_upnl_e8"] for r in decay_recs if r["outcome"] == "FREE_RESCUE_TP")
    open_upnl_e8 = sum(r["net_or_upnl_e8"] for r in decay_recs if r["outcome"] == "STILL_OPEN")
    print(
        f"BreakevenDecay Summary: total={len(decay_recs)} (<=22.58h={by_new[False]}, >22.58h={by_new[True]}) | "
        f"outcomes={dict(by_out)} | TP_Rescued_Net={fmt_usd(tp_rescued_e8,True)} | Open_uPnL={fmt_usd(open_upnl_e8,True)}"
    )

    print(f"\n-- Table 2E: Updated M3_Ref (STANDARD_12) In-Place Audit @ {obs_h:.2f}h --")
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


def section_3_post_unlock_24h(data: dict[str, Any]) -> None:
    ls = data["latest_state"]
    ls_ts = data["ls_ts"]
    t0_ns = data["t0_ns"]
    obs_h = data["obs_h"]
    t24_ns = t0_ns + 24 * NS_PER_HOUR

    print("\n" + "-" * 128)
    print(f"SECTION 3: FIRST EMPIRICAL POST-UNLOCK AUDIT (24.00h -> {obs_h:.2f}h) [EMPIRICAL_REAL]")
    print("-" * 128)

    print("-- Table 3A: LOCKED_24H -> WATCHING Transition & Real V1 vs V2 vs V3 Divergence (18 Cycle Portfolios) --")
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
        print(f"  {prefix}V1..V3: trades_raw_eq={tr_eq} | events_non_qa_eq={ev_eq}")

        for v in ("V1", "V2", "V3"):
            arm = f"{prefix}{v}"
            rg = data["arms"][arm]["regime"]
            first_watch = next(
                (r for r in rg if any(tb["cycle_flush"]["cycle_state"] != "LOCKED_24H" for tb in r["tiers"])),
                None,
            )
            fw_p = first_watch["pulse_seq"] if first_watch else None
            fw_h = ((int(first_watch["ts_ns"]) - t0_ns) / NS_PER_HOUR) if first_watch else math.nan
            cf_evs = [e for e in data["arms"][arm]["events"] if e.get("event_type") == "cycle_flush"]
            armed_m = sum(
                1
                for r in rg
                for tb in r["tiers"]
                if tb["cycle_flush"]["cycle_state"] == "ARMED"
            )
            freeze_m = sum(
                1
                for r in rg
                for tb in r["tiers"]
                if tb["cycle_flush"].get("entry_freeze") is True
            )
            last_th = [
                (tb["tier"], tb["cycle_flush"]["cycle_state"], tb["cycle_flush"]["theta_bps"])
                for tb in rg[-1]["tiers"]
            ]
            print(
                f"    {arm:10s}: first_non_locked=p{fw_p}({fw_h:.4f}h) | real_flushes={len(cf_evs)} "
                f"| armed_tier_mins={armed_m} | entry_freeze_mins={freeze_m} | end_theta={last_th}"
            )

    print("\n-- Table 3B: Live Post-24h Deadlock Audit (G <= 0 / G < G_min / r > 100%) vs Carve-Out + Baby Immunity --")
    print(
        f"{'Arm':10s} {'Tier':11s} | {'G@29h':>8s} {'Gmin1/3':>11s} {'Gc@29h':>8s} {'Debt$':>6s} {'L@29h':>7s} {'Lmat$':>7s} | "
        f"{'r%@29h':>7s} {'rc%@29h':>7s} {'rmGc%':>6s} | {'p24(G<=0|G<Gm1|G<Gm3|r>100|rc>100)':33s} | {'min_rc[>=24h]'}"
    )
    for arm in CYCLE_CANONICAL_ARMS:
        enum_arm = DIR_TO_ENUM[arm]
        arm_v3 = arm.replace("V1", "V3")
        rg1 = data["arms"][arm]["regime"]
        rg3 = data["arms"][arm_v3]["regime"]
        post24_1 = [r for r in rg1 if int(r["ts_ns"]) >= t24_ns]
        post24_3 = [r for r in rg3 if int(r["ts_ns"]) >= t24_ns]
        tr_arm = data["arms"][arm]["trades"]
        liqs = [t for t in tr_arm if t["exit_reason"] == "IsolatedLiquidation"]

        for tier in TIERS_ORDER:
            tb1 = next(x for x in rg1[-1]["tiers"] if x["tier"] == tier)
            cf1 = tb1["cycle_flush"]
            g_e8 = int(cf1["cycle_realized_net_e8"])
            w_op_e8 = int(cf1["w_op_e8"])
            gmin1_e8 = g_min_e8(w_op_e8, 100)
            gmin3_e8 = g_min_e8(w_op_e8, 150)
            debt_e8 = sum(-int(t["net_e8"]) for t in liqs if t["tier"] == tier)
            gc_e8 = g_e8 + debt_e8
            l_e8 = int(cf1["red_close_cost_e8"])

            ops = [p for p in ls["open_positions"] if p["arm"] == enum_arm and p["tier"] == tier]
            l_mat_e8 = sum(
                -int(p["upnl_e8"])
                for p in ops
                if int(p["upnl_e8"]) < 0 and not is_baby_exempt(p, ls_ts)[0]
            )
            r_bps = ratio_bps_ceil(l_e8, g_e8)
            rc_bps = ratio_bps_ceil(l_e8, gc_e8)
            rm_gc_bps = ratio_bps_ceil(l_mat_e8, gc_e8)

            g_le0 = g_lt1 = r_gt100 = rc_gt100 = 0
            min_rc_val: tuple[int, float] | None = None
            for r in post24_1:
                ts = int(r["ts_ns"])
                cf = next(x["cycle_flush"] for x in r["tiers"] if x["tier"] == tier)
                gr = int(cf["cycle_realized_net_e8"])
                lr = int(cf["red_close_cost_e8"])
                wopr = int(cf["w_op_e8"])
                dr = sum(-int(t["net_e8"]) for t in liqs if t["tier"] == tier and int(t["close_ts_ns"]) <= ts)
                gcr = gr + dr
                if gr <= 0:
                    g_le0 += 1
                if gr < g_min_e8(wopr, 100):
                    g_lt1 += 1
                rb = ratio_bps_ceil(lr, gr)
                if rb is None or rb > BPS_DENOM:
                    r_gt100 += 1
                rcb = ratio_bps_ceil(lr, gcr)
                if rcb is None or rcb > BPS_DENOM:
                    rc_gt100 += 1
                if rcb is not None:
                    h_at = (ts - t0_ns) / NS_PER_HOUR
                    if min_rc_val is None or rcb < min_rc_val[0]:
                        min_rc_val = (rcb, h_at)

            g_lt3 = sum(
                1
                for r in post24_3
                for x in r["tiers"]
                if x["tier"] == tier
                and int(x["cycle_flush"]["cycle_realized_net_e8"]) < int(x["cycle_flush"]["g_min_e8"])
            )
            r_s = f"{r_bps/100:.2f}%" if r_bps is not None else "DEAD(G<=0)"
            rc_s = f"{rc_bps/100:.2f}%" if rc_bps is not None else "DEAD"
            rm_s = f"{rm_gc_bps/100:.2f}%" if rm_gc_bps is not None else "DEAD"
            dead_s = f"{g_le0:3d}m|{g_lt1:3d}m|{g_lt3:3d}m|{r_gt100:3d}m|{rc_gt100:3d}m"
            min_s = f"{min_rc_val[0]/100:.2f}%@{min_rc_val[1]:.2f}h" if min_rc_val else "N/A"
            print(
                f"{arm:10s} {tier:11s} | {fmt_usd(g_e8,True):>8s} {fmt_usd(gmin1_e8):>5s}/{fmt_usd(gmin3_e8):>5s} "
                f"{fmt_usd(gc_e8,True):>8s} {fmt_usd(debt_e8):>6s} {fmt_usd(l_e8):>7s} {fmt_usd(l_mat_e8):>7s} | "
                f"{r_s:>7s} {rc_s:>7s} {rm_s:>6s} | {dead_s:33s} | {min_s}"
            )

    print("\n-- Table 3C: Open Red Positions Concentration @ 29.50h (Cycle Arms) --")
    for arm in CYCLE_CANONICAL_ARMS:
        enum_arm = DIR_TO_ENUM[arm]
        ops_red = [p for p in ls["open_positions"] if p["arm"] == enum_arm and int(p["upnl_e8"]) < 0]
        by_sym: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for p in ops_red:
            by_sym[(str(p["symbol"]), str(p["side"]))].append(p)
        print(f"  [{arm}] total_red_positions={len(ops_red)}")
        for (sym, side), grp in sorted(by_sym.items(), key=lambda kv: sum(int(x["upnl_e8"]) for x in kv[1])):
            tot_u = sum(int(x["upnl_e8"]) for x in grp)
            tiers = "".join(str(x["tier"])[0] for x in grp)
            ages_h = [(ls_ts - int(x["entry_ts_ns"])) / NS_PER_HOUR for x in grp]
            bby = [is_baby_exempt(x, ls_ts)[0] for x in grp]
            dists = [
                abs(int(x["liq_px_e8"]) - int(x["mark_px_e8"])) * 100.0 / int(x["mark_px_e8"])
                for x in grp
                if int(x["mark_px_e8"]) > 0
            ]
            print(
                f"    {sym:12s} {side:5s} x{len(grp)} ({tiers:3s}) uPnL={fmt_usd(tot_u,True):>8s} "
                f"| age_h={min(ages_h):.2f}..{max(ages_h):.2f}h | min_dist_liq={min(dists):.2f}% | baby={any(bby)}"
            )


def run_self_tests() -> int:
    # 1. Exact ratio_bps_ceil and g_min_e8
    assert ratio_bps_ceil(0, 100 * E8) == 0
    assert ratio_bps_ceil(15 * E8, 100 * E8) == 1500
    assert ratio_bps_ceil(15 * E8 + 1, 100 * E8) == 1501
    assert ratio_bps_ceil(1 * E8, 0) is None
    assert g_min_e8(64 * E8, 100) == 64_000_000
    assert g_min_e8(64 * E8, 150) == 96_000_000

    # 2. Baby immunity boundary (<30m & uPnL > -250 bps)
    now = 1_797_077_000_000_000_000
    p_baby = {"entry_ts_ns": now - 10 * NS_PER_MIN, "qty_e8": E8, "entry_px_e8": 100 * E8, "upnl_e8": -2 * E8}
    p_crash = {"entry_ts_ns": now - 10 * NS_PER_MIN, "qty_e8": E8, "entry_px_e8": 100 * E8, "upnl_e8": -3 * E8}
    p_bound_age = {"entry_ts_ns": now - 30 * NS_PER_MIN, "qty_e8": E8, "entry_px_e8": 100 * E8, "upnl_e8": -E8 // 2}
    p_bound_bps = {"entry_ts_ns": now - 15 * NS_PER_MIN, "qty_e8": E8, "entry_px_e8": 100 * E8, "upnl_e8": -(250 * E8) // 100}
    assert is_baby_exempt(p_baby, now)[0] is True
    assert is_baby_exempt(p_crash, now)[0] is False
    assert is_baby_exempt(p_bound_age, now)[0] is False
    assert is_baby_exempt(p_bound_bps, now)[0] is False

    # 3. Causal seal mirror trims BOTH trades (>ls_ts) and events (>ls_ts)
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        snap = root / "snap"
        vdir = snap / "vault_v4_168h"
        vdir.mkdir(parents=True)
        ls_obj = {
            "run_id": "test",
            "pulse_seq": 1,
            "ts_ns": now,
            "events_processed": 1,
            "global_max_abs_drift_e8": 0,
            "snapshots": [],
            "open_positions": [],
        }
        (vdir / "latest_state.json").write_text(json.dumps(ls_obj), encoding="utf-8")
        for arm in ALL_ARMS:
            ad = vdir / arm
            ad.mkdir(parents=True)
            t_rows = [{"tier": "Micro64", "trade_id": 1, "close_ts_ns": now - 1000, "drift_e8": 0}]
            e_rows = [{"event_type": "markout_update", "ts_ns": now}]
            if arm == "M1_Ref":
                t_rows.append({"tier": "Micro64", "trade_id": 2, "close_ts_ns": now + 1, "drift_e8": 0})
                e_rows.append({"event_type": "markout_update", "ts_ns": now + 50})
            (ad / "trades.jsonl").write_text("\n".join(json.dumps(x) for x in t_rows) + "\n", encoding="utf-8")
            (ad / "events.jsonl").write_text("\n".join(json.dumps(x) for x in e_rows) + "\n", encoding="utf-8")
            (ad / "regime_1m.jsonl").write_text(
                json.dumps(
                    {
                        "pulse_seq": 1,
                        "ts_ns": now,
                        "tiers": [{"tier": "Micro64", "max_abs_drift_e8": 0, "cycle_flush": {"cycle_start_ts_ns": now - NS_PER_HOUR}}],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
        bundle = load_bundle(snap)
        sealed = root / "sealed"
        sres = seal_snapshot_copy(snap, sealed, now, bundle)
        assert sres["trimmed"]["M1_Ref"]["trades.jsonl"] == 1
        assert sres["trimmed"]["M1_Ref"]["events.jsonl"] == 1
        assert sres["trimmed"]["M4_Ref"]["trades.jsonl"] == 0

    # 4. Exact L0 reconciliation identity with partial exit, open entry fee, open funding & vault_locked
    snaps = []
    open_pos = []
    arms_tr: dict[str, dict[str, Any]] = {}
    for arm in EVAL_ARMS:
        ea = DIR_TO_ENUM[arm]
        tr_list = []
        rg_tiers = []
        for tier in TIERS_ORDER:
            w0 = TIER_W0_E8[tier]
            if arm == "M4_Ref" and tier == "Tier500":
                # 1 closed trade (net = +2.00), 1 open partial-exit trade (+0.15 partial gross, -0.04 open fee, -0.10 open fund), vault_locked = 1.00
                tr_list.append(
                    {"tier": tier, "gross_e8": 220_000_000, "fee_in_e8": 10_000_000, "fee_out_e8": 10_000_000, "funding_e8": 0, "net_e8": 200_000_000}
                )
                open_pos.append({"arm": ea, "tier": tier, "upnl_e8": -50_000_000})
                vl = 100_000_000
                cum_gross = 220_000_000 + 15_000_000
                cum_fees = 20_000_000 + 4_000_000
                cum_fund = 10_000_000
                rn = cum_gross - cum_fees - cum_fund
                wal = w0 + rn - vl
                eq = wal + vl - 50_000_000
                snaps.append(
                    {
                        "arm": ea,
                        "tier": tier,
                        "wallet_e8": wal,
                        "equity_mtm_e8": eq,
                        "realized_net_e8": rn,
                        "unrealized_pnl_e8": -50_000_000,
                        "fees_e8": cum_fees,
                        "funding_e8": cum_fund,
                    }
                )
                rg_tiers.append({"tier": tier, "vault_locked_e8": vl})
            else:
                snaps.append(
                    {
                        "arm": ea,
                        "tier": tier,
                        "wallet_e8": w0,
                        "equity_mtm_e8": w0,
                        "realized_net_e8": 0,
                        "unrealized_pnl_e8": 0,
                        "fees_e8": 0,
                        "funding_e8": 0,
                    }
                )
                rg_tiers.append({"tier": tier, "vault_locked_e8": 0})
        arms_tr[arm] = {"trades": tr_list, "regime": [{"tiers": rg_tiers}]}
    syn_bundle = {"latest_state": {"snapshots": snaps, "open_positions": open_pos}, "arms": arms_tr}
    rec = reconcile_l0_exact_e8(syn_bundle)
    assert rec["residual_e8"] == 0 and rec["max_ledger_drift_e8"] == 0
    assert rec["tot_diff_e8"] == 15_000_000 - 4_000_000 - 10_000_000
    assert rec["tot_vault_e8"] == 100_000_000

    # 5. Exact E8 CycleFlush settlement (50% Vault / r Reds / 50%-r Capital) drift_e8 == 0
    stl = settle_cycle_flush_e8(110 * E8, 10 * E8, 100 * E8, 20 * E8, [2 * E8, 1 * E8])
    assert stl["vault_transfer_e8"] == 10 * E8
    assert stl["l_close_e8"] == 3 * E8
    assert stl["cap_retained_e8"] == 7 * E8
    assert stl["new_op_wallet_e8"] == 97 * E8
    assert stl["new_vault_e8"] == 20 * E8
    assert stl["drift_e8"] == 0

    print("[PASS] 1. Exact ratio_bps_ceil & g_min_e8 (V1/V2=1%, V3=1.5%)")
    print("[PASS] 2. Baby Immunity exact boundaries (<30m & uPnL > -250 bps)")
    print("[PASS] 3. Causal seal mirror filtering (trades close_ts_ns <= ls_ts AND events ts_ns <= ls_ts)")
    print("[PASS] 4. Exact L0 <-> latest_state.json E8 reconciliation (partial exit + open fees + funding + vault_locked, residual_e8 == 0)")
    print("[PASS] 5. Exact E8 CycleFlush settlement conservation (50%/r/(50%-r), drift_e8 == 0)")
    print("ALL 5 AUDIT_V4_29H_POST_UNLOCK SELF-TESTS PASSED")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Forensic post-unlock 24h & 08:23 CLT drought audit (read-only).")
    parser.add_argument("--snapshot-dir", type=pathlib.Path, default=pathlib.Path("data_local/audit_v4_29h"))
    parser.add_argument("--reconcile-22h", type=pathlib.Path, default=pathlib.Path("data_local/audit_v4_22h"))
    parser.add_argument("--baseline-pulse", type=int, default=1355)
    parser.add_argument("--seal-out", type=pathlib.Path, default=None)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return run_self_tests()

    data = load_bundle(args.snapshot_dir)
    data_22h = load_bundle(args.reconcile_22h) if args.reconcile_22h and args.reconcile_22h.exists() else None
    t_base_ns, base_h = section_0_integrity(data, data_22h, args.baseline_pulse, args.seal_out)
    section_1_drought_autopsy(data)
    section_2_delta_and_catastrophes(data, t_base_ns, base_h)
    section_3_post_unlock_24h(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
