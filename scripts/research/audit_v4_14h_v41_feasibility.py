#!/usr/bin/env python3
"""Offline forensic audit and V4.1 feasibility study on data_local/audit_v4_14h/.

Pure Python 3.12 stdlib, zero network calls, zero mutations to workspace inputs,
100% deterministic output across repeated executions.
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import pathlib
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any

ARMS_ORDER = [
    "M3_Ref",
    "M1_Ref",
    "M1_CycleV1",
    "M1_CycleV2",
    "M1_CycleV3",
    "M4_Ref",
    "M4_CycleV1",
    "M4_CycleV2",
    "M4_CycleV3",
]
CANONICAL_ARMS = ["M3_Ref", "M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1"]
TIERS_ORDER = ["Micro64", "Tier500", "Control2000"]
TIER_W0_USD = {"Micro64": 64.0, "Tier500": 500.0, "Control2000": 2000.0}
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
ARM_ENUM_TO_DIR = {v: k for k, v in DIR_TO_ARM_ENUM.items()}


def ts_utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def ts_hms(ts_ns: int) -> str:
    return datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).strftime("%H:%M:%S")


def utc_session(ts_ns: int) -> str:
    hour = datetime.fromtimestamp(ts_ns / 1e9, tz=timezone.utc).hour
    if hour < 8:
        return "Asia(00-08)"
    if hour < 16:
        return "London(08-16)"
    return "NY(16-24)"


def smoothstep3(x: float, a: float, b: float) -> float:
    u = max(0.0, min(1.0, (x - a) / (b - a)))
    return u * u * (3.0 - 2.0 * u)


def cur_tp_bps(sig60: float) -> float:
    if not math.isfinite(sig60):
        return 10.0
    return max(10.0, min(16.0, 0.60 * sig60))


def f_acc_cost_bps(trade: dict[str, Any]) -> float:
    # In AblationLedger: funding_e8 > 0 is funding COST debited from net_e8.
    # funding_tp_shift_e8 only shifts TP when accrued_funding_cost_e8 > 0.
    fn = float(trade.get("funding_e8") or 0.0)
    notional = float(trade.get("filled_notional_e8") or 0.0)
    if fn <= 0.0 or notional <= 0.0:
        return 0.0
    return (fn / notional) * 10_000.0


def bell_tp_bps(
    sig60: float, score_3f: float, spread_byb: float, f_acc: float = 0.0
) -> tuple[float, float, float]:
    gamma = 0.60 + 0.35 * (1.0 - smoothstep3(sig60, 21.0, 28.0)) * (
        1.0 - smoothstep3(abs(score_3f), 0.56, 0.66)
    )
    phi_sp = 1.0 / (1.0 + 0.15 * max(0.0, spread_byb - 2.0))
    tp = max(13.0, min(22.0, gamma * sig60 * phi_sp + f_acc))
    return tp, gamma, phi_sp


def bell_tp_capped_bps(
    sig60: float, score_3f: float, spread_byb: float, f_acc: float = 0.0
) -> float:
    base = min(0.60 * sig60, 16.0)
    bump = (
        0.35
        * sig60
        * (1.0 - smoothstep3(sig60, 21.0, 28.0))
        * (1.0 - smoothstep3(abs(score_3f), 0.56, 0.66))
    )
    phi_sp = 1.0 / (1.0 + 0.15 * max(0.0, spread_byb - 2.0))
    return max(13.0, min(22.0, (base + bump) * phi_sp + f_acc))


def stat_summary(xs: list[float]) -> dict[str, float]:
    vals = sorted(x for x in xs if x is not None and math.isfinite(x))
    n = len(vals)
    if n == 0:
        return {
            "n": 0,
            "mean": 0.0,
            "trim5": 0.0,
            "med": 0.0,
            "p90": 0.0,
            "p95": 0.0,
            "se": 0.0,
            "var": 0.0,
        }
    mean = sum(vals) / n
    k = int(n * 0.05)
    tr = vals[k : n - k] if n - 2 * k > 0 else vals
    trim5 = sum(tr) / len(tr)
    med = vals[n // 2] if n % 2 == 1 else 0.5 * (vals[n // 2 - 1] + vals[n // 2])
    p90 = vals[int(0.90 * (n - 1))]
    p95 = vals[int(0.95 * (n - 1))]
    var = sum((x - mean) ** 2 for x in vals) / (n - 1) if n > 1 else 0.0
    se = math.sqrt(var / n) if n > 1 else 0.0
    return {
        "n": float(n),
        "mean": mean,
        "trim5": trim5,
        "med": med,
        "p90": p90,
        "p95": p95,
        "se": se,
        "var": var,
    }


def welch_t(a: list[float], b: list[float]) -> float:
    sa, sb = stat_summary(a), stat_summary(b)
    if sa["n"] < 2 or sb["n"] < 2:
        return 0.0
    denom = math.sqrt(sa["var"] / sa["n"] + sb["var"] / sb["n"])
    if denom <= 1e-12:
        return 0.0
    return (sa["mean"] - sb["mean"]) / denom


def fmt_val(val: float | None, w: int = 6, prec: int = 2, plus: bool = False) -> str:
    if val is None or not math.isfinite(val):
        return f"{'N/A':>{w}s}"
    spec = f"{w}.{prec}f" if not plus else f"+{w}.{prec}f"
    return format(val, spec)


def load_jsonl(path: pathlib.Path) -> tuple[list[dict[str, Any]], int, int]:
    rows: list[dict[str, Any]] = []
    bad = 0
    size_bytes = path.stat().st_size
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            try:
                rows.append(json.loads(s))
            except Exception:
                bad += 1
    return rows, bad, size_bytes


def load_snapshot(snap_dir: pathlib.Path) -> dict[str, Any]:
    vault_dir = snap_dir / "vault_v4_168h"
    summary_early = json.loads(
        (snap_dir / "v4_168h_summary.json").read_text(encoding="utf-8")
    )
    latest_state = json.loads(
        (vault_dir / "latest_state.json").read_text(encoding="utf-8")
    )
    global_trades_rows, global_trades_bad, global_trades_bytes = load_jsonl(
        snap_dir / "v4_168h_trades.jsonl"
    )

    arms_data: dict[str, dict[str, Any]] = {}
    for arm in ARMS_ORDER:
        ad = vault_dir / arm
        tr, tr_bad, tr_b = load_jsonl(ad / "trades.jsonl")
        ev, ev_bad, ev_b = load_jsonl(ad / "events.jsonl")
        rg, rg_bad, rg_b = load_jsonl(ad / "regime_1m.jsonl")
        mk_map: dict[tuple[str, int], dict[str, Any]] = {}
        ev_counts: Counter[str] = Counter()
        for e in ev:
            et = str(e.get("event_type", "UNKNOWN"))
            ev_counts[et] += 1
            if et == "markout_update":
                mk_map[(str(e["tier"]), int(e["trade_id"]))] = e
        arms_data[arm] = {
            "trades": tr,
            "events": ev,
            "regime": rg,
            "mk_map": mk_map,
            "ev_counts": ev_counts,
            "bad": {"trades": tr_bad, "events": ev_bad, "regime": rg_bad},
            "bytes": {"trades": tr_b, "events": ev_b, "regime": rg_b},
        }
    return {
        "snap_dir": snap_dir,
        "vault_dir": vault_dir,
        "summary_early": summary_early,
        "latest_state": latest_state,
        "global_trades_count": len(global_trades_rows),
        "global_trades_bad": global_trades_bad,
        "global_trades_bytes": global_trades_bytes,
        "arms": arms_data,
    }


def section_1_integrity(data: dict[str, Any]) -> None:
    print("=" * 100)
    print("[SECTION 1] SNAPSHOT INTEGRITY, INVENTORY & V1/V2/V3 EQUIVALENCE")
    print("=" * 100)
    se = data["summary_early"]
    ls = data["latest_state"]
    vault_dir = data["vault_dir"]
    ls_trades = sum(s["trades_closed"] for s in ls["snapshots"])
    vault_trades = sum(len(data["arms"][a]["trades"]) for a in ARMS_ORDER)
    print(
        f"Snapshot root       : {data['snap_dir'].as_posix()} | run_id={ls['run_id']}"
    )
    print(
        f"latest_state.json   : pulse_seq={ls['pulse_seq']} ts={ts_utc(ls['ts_ns'])} UTC "
        f"| events_processed={ls['events_processed']:,} | drift_e8={ls['global_max_abs_drift_e8']}"
    )
    print(
        f"Trade count cross   : latest_state={ls_trades} | sum(9 vaults)={vault_trades} "
        f"| v4_168h_trades.jsonl={data['global_trades_count']} (bad={data['global_trades_bad']}) "
        f"| open_positions={len(ls['open_positions'])}"
    )
    print(
        f"v4_168h_summary.json: NOTE startup-only artifact (events_total={se['events_total']}, "
        f"trades_closed={sum(p['trades_closed'] for p in se['portfolios'])}, "
        f"drift_e8={se['global_max_abs_drift_e8']}, m_cum_ref={se['m_cum_ref']}, rtt_ms={se['rtt_ms']})"
    )

    print("\n-- Table 1A: 9-Vault Inventory, Time Window, Bad Lines, Drift & Exit/Event Counts --")
    print(
        f"{'Arm':10s} {'TrL':>5s} {'EvL':>7s} {'RgL':>4s} {'Bad':>3s} {'Drift':>5s} "
        f"{'Window UTC':39s} {'DurH':>5s} | {'Exits (TP/Stub/Emg/Liq)':24s} | {'Events (QA/MK/FD/PR/LQ)'}"
    )
    for arm in ARMS_ORDER:
        ad = data["arms"][arm]
        tr, ev, rg = ad["trades"], ad["events"], ad["regime"]
        bad = sum(ad["bad"].values())
        max_drift = max((abs(int(t["drift_e8"])) for t in tr), default=0)
        ts_list = [int(t["close_ts_ns"]) for t in tr] + [int(r["ts_ns"]) for r in rg]
        t0, t1 = min(ts_list), max(ts_list)
        dur_h = (t1 - t0) / 3.6e12
        ex_c = Counter(str(t["exit_reason"]) for t in tr)
        ec = ad["ev_counts"]
        ex_str = (
            f"{ex_c.get('TakeProfitSv',0):4d}/{ex_c.get('PruneAntiStub',0):2d}/"
            f"{ex_c.get('PruneEmergency',0):2d}/{ex_c.get('IsolatedLiquidation',0):2d}"
        )
        ev_str = (
            f"{ec.get('queue_abort',0)}/{ec.get('markout_update',0)}/"
            f"{ec.get('funding_settlement',0)}/{ec.get('prune_action',0)}/{ec.get('liquidation',0)}"
        )
        win = f"{ts_utc(t0)}..{ts_hms(t1)}"
        print(
            f"{arm:10s} {len(tr):5d} {len(ev):7d} {len(rg):4d} {bad:3d} {max_drift:5d} "
            f"{win:39s} {dur_h:5.2f} | {ex_str:24s} | {ev_str}"
        )

    print("\n-- Table 1B: Cycle V1/V2/V3 Normalized Byte Equivalence & LOCKED_24H Verification --")
    for prefix in ["M1_Cycle", "M4_Cycle"]:
        tag = prefix.replace("_", "")
        eq_res = {}
        for fn in ["trades.jsonl", "events.jsonl", "regime_1m.jsonl"]:
            b1 = (vault_dir / f"{prefix}V1" / fn).read_text(encoding="utf-8").replace(
                f"{tag}V1", "ARM"
            )
            eq_res[fn] = [
                (
                    v,
                    b1
                    == (vault_dir / f"{prefix}{v}" / fn)
                    .read_text(encoding="utf-8")
                    .replace(f"{tag}{v}", "ARM"),
                )
                for v in ["V2", "V3"]
            ]
        phases = Counter()
        for v in ["V1", "V2", "V3"]:
            for r in data["arms"][f"{prefix}{v}"]["regime"]:
                for t in r["tiers"]:
                    phases[t["cycle_flush"]["cycle_state"]] += 1
        print(
            f"  {prefix}V1..V3: trades_eq={eq_res['trades.jsonl']} events_eq={eq_res['events.jsonl']} "
            f"regime_eq={eq_res['regime_1m.jsonl']} | cycle_phases={dict(phases)}"
        )

    print("\n-- Table 1C: 27-Portfolio Live Ledger Snapshot (pulse_seq=940, latest_state.json) --")
    print(
        f"{'Arm':10s} {'Tier':11s} {'W0':>5s} {'Wallet':>9s} {'EqMTM':>9s} {'uPnL':>8s} "
        f"{'SnapNet':>8s} {'TrNet':>8s} {'OpenFeeF':>8s} {'Tr':>4s} {'TP':>4s} {'St':>2s} "
        f"{'Em':>2s} {'Lq':>2s} {'Zm':>2s} {'Dr':>2s}"
    )
    snap_by_key = {(s["arm"], s["tier"]): s for s in ls["snapshots"]}
    for arm in ARMS_ORDER:
        enum_arm = DIR_TO_ARM_ENUM[arm]
        tr = data["arms"][arm]["trades"]
        for tier in TIERS_ORDER:
            s = snap_by_key[(enum_arm, tier)]
            w0 = TIER_W0_USD[tier]
            sub = [t for t in tr if t["tier"] == tier]
            tr_net = sum(int(t["net_e8"]) for t in sub) / 1e8
            snap_net = s["realized_net_e8"] / 1e8
            ex = Counter(t["exit_reason"] for t in sub)
            print(
                f"{arm:10s} {tier:11s} {w0:5.0f} {s['wallet_e8']/1e8:9.2f} "
                f"{s['equity_mtm_e8']/1e8:9.2f} {s['unrealized_pnl_e8']/1e8:+8.2f} "
                f"{snap_net:+8.2f} {tr_net:+8.2f} {snap_net-tr_net:+8.2f} "
                f"{s['trades_closed']:4d} {ex.get('TakeProfitSv',0):4d} "
                f"{ex.get('PruneAntiStub',0):2d} {ex.get('PruneEmergency',0):2d} "
                f"{s['liquidations_count']:2d} {s['zombies_open']:2d} {s['max_abs_drift_e8']:2d}"
            )


def section_2_markouts(data: dict[str, Any]) -> None:
    print("\n" + "=" * 100)
    print("[SECTION 2] MARKOUT AUDIT & SIGN INVERSION (9 ARMS x 3 TIERS x REGIMES x SESSIONS x SYMBOLS)")
    print("=" * 100)
    print("-- Join Integrity (trades.jsonl <-> markout_update in events.jsonl on (tier, trade_id)) --")
    for arm in ARMS_ORDER:
        ad = data["arms"][arm]
        tr, mk = ad["trades"], ad["mk_map"]
        joined = [t for t in tr if (t["tier"], t["trade_id"]) in mk]
        ts_ok = sum(1 for t in joined if mk[(t["tier"], t["trade_id"])]["ref_ts_ns"] == t["close_ts_ns"])
        px_ok = sum(1 for t in joined if mk[(t["tier"], t["trade_id"])]["ref_px_e8"] == t["exit_px_e8"])
        comp_ok = sum(1 for t in joined if mk[(t["tier"], t["trade_id"])].get("completed") is True)
        print(
            f"  {arm:10s}: trades={len(tr):4d} joined={len(joined):4d} "
            f"ref_ts==close_ts:{ts_ok:4d} ref_px==exit_px:{px_ok:4d} completed:{comp_ok:4d}"
        )

    print("\n-- Table 2A: All 9 Arms x 3 Tiers Markout Audit on TakeProfitSv --")
    print(
        f"{'Arm':10s} {'Tier':11s} {'n_TP':>4s} {'Net$':>8s} {'mk1s':>7s} {'mk5s':>7s} "
        f"{'mk15s':>7s} {'mk60s':>7s} {'trim5_60':>8s}"
    )
    for arm in ARMS_ORDER:
        ad = data["arms"][arm]
        mk = ad["mk_map"]
        tps = [t for t in ad["trades"] if t["exit_reason"] == "TakeProfitSv"]
        for tier in TIERS_ORDER:
            sub = [t for t in tps if t["tier"] == tier]
            m1 = [mk[(t["tier"], t["trade_id"])]["markout_1s_bps"] for t in sub]
            m5 = [mk[(t["tier"], t["trade_id"])]["markout_5s_bps"] for t in sub]
            m15 = [mk[(t["tier"], t["trade_id"])]["markout_15s_bps"] for t in sub]
            m60 = [mk[(t["tier"], t["trade_id"])]["markout_60s_bps"] for t in sub]
            net = sum(int(t["net_e8"]) for t in sub) / 1e8
            print(
                f"{arm:10s} {tier:11s} {len(sub):4d} {net:+8.2f} "
                f"{stat_summary(m1)['mean']:+7.2f} {stat_summary(m5)['mean']:+7.2f} "
                f"{stat_summary(m15)['mean']:+7.2f} {stat_summary(m60)['mean']:+7.2f} "
                f"{stat_summary(m60)['trim5']:+8.2f}"
            )

    print("\n-- Table 2B: Marginal & 2x2 Regime Sign Inversion (TakeProfitSv, ALL vs Ex-EDEN/RIVER) --")
    for arm in CANONICAL_ARMS:
        ad = data["arms"][arm]
        mk = ad["mk_map"]
        tps = [t for t in ad["trades"] if t["exit_reason"] == "TakeProfitSv"]
        for flt_lbl, flt in [
            ("ALL", lambda t: True),
            ("Ex-ED/RV", lambda t: t["symbol"] not in ("EDENUSDT", "RIVERUSDT")),
        ]:
            sub = [t for t in tps if flt(t)]
            s_lo = [mk[(t["tier"], t["trade_id"])] for t in sub if t["sigma_60s_bps"] < 25.0]
            s_hi = [mk[(t["tier"], t["trade_id"])] for t in sub if t["sigma_60s_bps"] >= 25.0]
            c_lo = [mk[(t["tier"], t["trade_id"])] for t in sub if abs(t["score_3f"]) < 0.60]
            c_hi = [mk[(t["tier"], t["trade_id"])] for t in sub if abs(t["score_3f"]) >= 0.60]
            t15_s = welch_t(
                [x["markout_15s_bps"] for x in s_lo], [x["markout_15s_bps"] for x in s_hi]
            )
            t60_s = welch_t(
                [x["markout_60s_bps"] for x in s_lo], [x["markout_60s_bps"] for x in s_hi]
            )
            t60_c = welch_t(
                [x["markout_60s_bps"] for x in c_lo], [x["markout_60s_bps"] for x in c_hi]
            )
            print(
                f"{arm:10s} [{flt_lbl:8s}] n={len(sub):4d} | "
                f"sig<25(n={len(s_lo):3d}) mk15={stat_summary([x['markout_15s_bps'] for x in s_lo])['mean']:+5.2f} "
                f"mk60={stat_summary([x['markout_60s_bps'] for x in s_lo])['mean']:+6.2f}(tr={stat_summary([x['markout_60s_bps'] for x in s_lo])['trim5']:+6.2f}) | "
                f"sig>=25(n={len(s_hi):4d}) mk15={stat_summary([x['markout_15s_bps'] for x in s_hi])['mean']:+5.2f} "
                f"mk60={stat_summary([x['markout_60s_bps'] for x in s_hi])['mean']:+6.2f}(tr={stat_summary([x['markout_60s_bps'] for x in s_hi])['trim5']:+6.2f}) "
                f"| Welch t15={t15_s:+.2f} t60={t60_s:+.2f}"
            )
            print(
                f"  Marginal |s|: |s|<0.60(n={len(c_lo):3d}) mk60={stat_summary([x['markout_60s_bps'] for x in c_lo])['mean']:+6.2f}"
                f"(tr={stat_summary([x['markout_60s_bps'] for x in c_lo])['trim5']:+6.2f}) | "
                f"|s|>=0.60(n={len(c_hi):3d}) mk60={stat_summary([x['markout_60s_bps'] for x in c_hi])['mean']:+6.2f}"
                f"(tr={stat_summary([x['markout_60s_bps'] for x in c_hi])['trim5']:+6.2f}) | Welch t60={t60_c:+.2f}"
            )
            for s_lbl, s_fn in [
                ("sig<25", lambda t: t["sigma_60s_bps"] < 25.0),
                ("sig>=25", lambda t: t["sigma_60s_bps"] >= 25.0),
            ]:
                for c_lbl, c_fn in [
                    ("|s|<0.60", lambda t: abs(t["score_3f"]) < 0.60),
                    ("|s|>=0.60", lambda t: abs(t["score_3f"]) >= 0.60),
                ]:
                    q = [t for t in sub if s_fn(t) and c_fn(t)]
                    if not q:
                        continue
                    q1 = [mk[(t["tier"], t["trade_id"])]["markout_1s_bps"] for t in q]
                    q5 = [mk[(t["tier"], t["trade_id"])]["markout_5s_bps"] for t in q]
                    q15 = [mk[(t["tier"], t["trade_id"])]["markout_15s_bps"] for t in q]
                    q60 = [mk[(t["tier"], t["trade_id"])]["markout_60s_bps"] for t in q]
                    print(
                        f"    2x2 {s_lbl:7s} x {c_lbl:9s}: n={len(q):3d} "
                        f"mk1={stat_summary(q1)['mean']:+5.2f} mk5={stat_summary(q5)['mean']:+5.2f} "
                        f"mk15={stat_summary(q15)['mean']:+5.2f} mk60={stat_summary(q60)['mean']:+6.2f} "
                        f"(trim5={stat_summary(q60)['trim5']:+6.2f}, SE={stat_summary(q60)['se']:.2f})"
                    )

    print("\n-- Table 2C: UTC Session Breakdown (TakeProfitSv, Ex-EDEN/RIVER) --")
    print(
        f"{'Arm':10s} {'Session':14s} {'n<25':>4s} {'mk15<25':>8s} {'mk60<25':>8s} "
        f"{'tr5<25':>7s} | {'n>=25':>5s} {'mk15>=25':>8s} {'mk60>=25':>8s} {'tr5>=25':>7s}"
    )
    for arm in CANONICAL_ARMS:
        ad = data["arms"][arm]
        mk = ad["mk_map"]
        tps = [
            t
            for t in ad["trades"]
            if t["exit_reason"] == "TakeProfitSv"
            and t["symbol"] not in ("EDENUSDT", "RIVERUSDT")
        ]
        for sess in ["Asia(00-08)", "London(08-16)", "NY(16-24)"]:
            ss = [t for t in tps if utc_session(int(t["close_ts_ns"])) == sess]
            lo = [mk[(t["tier"], t["trade_id"])] for t in ss if t["sigma_60s_bps"] < 25.0]
            hi = [mk[(t["tier"], t["trade_id"])] for t in ss if t["sigma_60s_bps"] >= 25.0]
            lo15 = stat_summary([x["markout_15s_bps"] for x in lo])["mean"] if lo else None
            lo60 = stat_summary([x["markout_60s_bps"] for x in lo])["mean"] if lo else None
            lo_tr = stat_summary([x["markout_60s_bps"] for x in lo])["trim5"] if lo else None
            hi15 = stat_summary([x["markout_15s_bps"] for x in hi])["mean"] if hi else None
            hi60 = stat_summary([x["markout_60s_bps"] for x in hi])["mean"] if hi else None
            hi_tr = stat_summary([x["markout_60s_bps"] for x in hi])["trim5"] if hi else None
            print(
                f"{arm:10s} {sess:14s} {len(lo):4d} {fmt_val(lo15,8,2,True)} "
                f"{fmt_val(lo60,8,2,True)} {fmt_val(lo_tr,7,2,True)} | "
                f"{len(hi):5d} {fmt_val(hi15,8,2,True)} {fmt_val(hi60,8,2,True)} {fmt_val(hi_tr,7,2,True)}"
            )

    print("\n-- Table 2D: Per-Symbol Markout Breakdown (Ref Arms: M1_Ref / M4_Ref / M3_Ref, TakeProfitSv) --")
    for arm in ["M1_Ref", "M4_Ref", "M3_Ref"]:
        ad = data["arms"][arm]
        mk = ad["mk_map"]
        tps = [t for t in ad["trades"] if t["exit_reason"] == "TakeProfitSv"]
        all_arm = ad["trades"]
        syms = sorted({t["symbol"] for t in all_arm})
        print(
            f"  [{arm}] ({len(syms)} active symbols): "
            f"{'Symbol':12s} {'n_TP':>4s} {'n_All':>5s} {'NetAll$':>8s} "
            f"{'n<25':>4s} {'mk60<25':>8s} {'n>=25':>5s} {'mk60>=25':>8s} {'All_mk60':>8s} {'tr5_60':>7s}"
        )
        for sym in syms:
            st_all = [t for t in all_arm if t["symbol"] == sym]
            st_tp = [t for t in tps if t["symbol"] == sym]
            lo = [mk[(t["tier"], t["trade_id"])]["markout_60s_bps"] for t in st_tp if t["sigma_60s_bps"] < 25.0]
            hi = [mk[(t["tier"], t["trade_id"])]["markout_60s_bps"] for t in st_tp if t["sigma_60s_bps"] >= 25.0]
            tot = [mk[(t["tier"], t["trade_id"])]["markout_60s_bps"] for t in st_tp]
            net_s = sum(int(t["net_e8"]) for t in st_all) / 1e8
            print(
                f"    {sym:12s} {len(st_tp):4d} {len(st_all):5d} {net_s:+8.2f} "
                f"{len(lo):4d} {fmt_val(stat_summary(lo)['mean'] if lo else None,8,2,True)} "
                f"{len(hi):5d} {fmt_val(stat_summary(hi)['mean'] if hi else None,8,2,True)} "
                f"{fmt_val(stat_summary(tot)['mean'] if tot else None,8,2,True)} "
                f"{fmt_val(stat_summary(tot)['trim5'] if tot else None,7,2,True)}"
            )


def section_3_bell_tp(data: dict[str, Any]) -> None:
    print("\n" + "=" * 100)
    print("[SECTION 3] BELL_MAKER_TP EVALUATION & HIGH-SIGMA REBOUND FALSIFICATION")
    print("=" * 100)
    print("-- Table 3A: Analytical Response Surface (g_cur vs g_bell vs diagnostic g_bell_capped, f_acc=0) --")
    print(
        f"{'sig60':>5s} {'sp_byb':>6s} {'phi_sp':>6s} {'g_cur':>6s} | "
        f"{'gamma(|s|=.50)':>14s} {'g_bell(.50)':>11s} {'g_cap(.50)':>10s} | "
        f"{'gamma(|s|=.70)':>14s} {'g_bell(.70)':>11s} {'g_cap(.70)':>10s}"
    )
    for sig in [12.0, 16.0, 20.0, 24.0, 28.0, 35.0, 50.0, 80.0]:
        for sp in [1.0, 3.0, 6.0]:
            b50, g50, phi = bell_tp_bps(sig, 0.50, sp, 0.0)
            c50 = bell_tp_capped_bps(sig, 0.50, sp, 0.0)
            b70, g70, _ = bell_tp_bps(sig, 0.70, sp, 0.0)
            c70 = bell_tp_capped_bps(sig, 0.70, sp, 0.0)
            print(
                f"{sig:5.0f} {sp:6.1f} {phi:6.3f} {cur_tp_bps(sig):6.2f} | "
                f"{g50:14.3f} {b50:11.2f} {c50:10.2f} | "
                f"{g70:14.3f} {b70:11.2f} {c70:10.2f}"
            )

    print("\n-- Table 3B: Empirical BELL_MAKER_TP Quadrant Comparison & 4-Pt Discrete LB Touch Rate --")
    print(
        "  NOTE: Hit_4pt_LB = 1 iff max(mk1s, mk5s, mk15s, mk60s) >= (tp_cand - tp_cur). "
        "Lower bound only (path peak between 1/5/15/60s unobserved without post_close_update)."
    )
    for arm in CANONICAL_ARMS:
        ad = data["arms"][arm]
        mk = ad["mk_map"]
        tps = [t for t in ad["trades"] if t["exit_reason"] == "TakeProfitSv"]
        for flt_lbl, flt in [
            ("Ex-ED/RV", lambda t: t["symbol"] not in ("EDENUSDT", "RIVERUSDT")),
            ("ALL", lambda t: True),
        ]:
            sub = [t for t in tps if flt(t)]
            f_pos_cnt = sum(1 for t in sub if f_acc_cost_bps(t) > 0.0)
            print(f"  [{arm} | {flt_lbl}] n_TP={len(sub)}, funded_cost_trades={f_pos_cnt}")
            for q_lbl, s_fn, c_fn in [
                ("sig<25  & |s|<0.60 ", lambda t: t["sigma_60s_bps"] < 25.0, lambda t: abs(t["score_3f"]) < 0.60),
                ("sig<25  & |s|>=0.60", lambda t: t["sigma_60s_bps"] < 25.0, lambda t: abs(t["score_3f"]) >= 0.60),
                ("sig>=25 & |s|<0.60 ", lambda t: t["sigma_60s_bps"] >= 25.0, lambda t: abs(t["score_3f"]) < 0.60),
                ("sig>=25 & |s|>=0.60", lambda t: t["sigma_60s_bps"] >= 25.0, lambda t: abs(t["score_3f"]) >= 0.60),
                ("OVERALL            ", lambda t: True, lambda t: True),
            ]:
                q = [t for t in sub if s_fn(t) and c_fn(t)]
                if not q:
                    continue
                cur_l, bel_l, cap_l = [], [], []
                hit_b, hit_c, neg60 = 0, 0, 0
                mk15_l, mk60_l = [], []
                for t in q:
                    sig, sc, sp = t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"]
                    fa = f_acc_cost_bps(t)
                    tc = cur_tp_bps(sig)
                    tb, _, _ = bell_tp_bps(sig, sc, sp, fa)
                    tcap = bell_tp_capped_bps(sig, sc, sp, fa)
                    cur_l.append(tc)
                    bel_l.append(tb)
                    cap_l.append(tcap)
                    m = mk[(t["tier"], t["trade_id"])]
                    mks = [
                        m["markout_1s_bps"],
                        m["markout_5s_bps"],
                        m["markout_15s_bps"],
                        m["markout_60s_bps"],
                    ]
                    best_mk = max(x for x in mks if x is not None)
                    if best_mk >= (tb - tc):
                        hit_b += 1
                    if best_mk >= (tcap - tc):
                        hit_c += 1
                    if m["markout_60s_bps"] < 0.0:
                        neg60 += 1
                    mk15_l.append(m["markout_15s_bps"])
                    mk60_l.append(m["markout_60s_bps"])
                n = len(q)
                mc = sum(cur_l) / n
                mb = sum(bel_l) / n
                mp = sum(cap_l) / n
                print(
                    f"    {q_lbl}: n={n:4d} cur={mc:5.2f} bell={mb:5.2f}({mb-mc:+5.2f}) "
                    f"cap={mp:5.2f}({mp-mc:+5.2f}) | mk15={stat_summary(mk15_l)['mean']:+5.2f} "
                    f"mk60={stat_summary(mk60_l)['mean']:+6.2f}(tr5={stat_summary(mk60_l)['trim5']:+6.2f}) "
                    f"| LB_hit_bell={100*hit_b/n:4.1f}% LB_hit_cap={100*hit_c/n:4.1f}% neg60={100*neg60/n:4.1f}%"
                )


def section_4_m3_audit(data: dict[str, Any]) -> None:
    print("\n" + "=" * 100)
    print("[SECTION 4] M3_Ref IN-PLACE AUDIT (STANDARD_12, 3 TIERS)")
    print("=" * 100)
    ad = data["arms"]["M3_Ref"]
    tr = ad["trades"]
    mk = ad["mk_map"]
    ls = data["latest_state"]
    m3_open = [p for p in ls["open_positions"] if p["arm"] == "M3Ref"]
    print(f"M3_Ref closed={len(tr)}, open_zombies={len(m3_open)} (symbols={Counter(p['symbol'] for p in m3_open)})")
    for tier in TIERS_ORDER + ["ALL"]:
        sub = tr if tier == "ALL" else [t for t in tr if t["tier"] == tier]
        z_sub = m3_open if tier == "ALL" else [p for p in m3_open if p["tier"] == tier]
        upnl = sum(int(p["upnl_e8"]) for p in z_sub) / 1e8
        net_usd = sum(int(t["net_e8"]) for t in sub) / 1e8
        tp_cur = [cur_tp_bps(t["sigma_60s_bps"]) for t in sub]
        gross_bps = [
            (1.0 if t["side"] == "Long" else -1.0)
            * (t["exit_px_e8"] - t["entry_px_e8"])
            / t["entry_px_e8"]
            * 10_000.0
            for t in sub
        ]
        tick_lift = [g - c for g, c in zip(gross_bps, tp_cur)]
        net_bps = [t["net_bps"] for t in sub]
        mfe = [t["mfe_bps"] for t in sub]
        mae = [t["mae_bps"] for t in sub]
        hold_s = [t["hold_ns"] / 1e9 for t in sub]
        fill_r = [t["fill_ratio"] for t in sub]
        sig60 = [t["sigma_60s_bps"] for t in sub]
        mk1 = [mk[(t["tier"], t["trade_id"])]["markout_1s_bps"] for t in sub]
        mk5 = [mk[(t["tier"], t["trade_id"])]["markout_5s_bps"] for t in sub]
        mk15 = [mk[(t["tier"], t["trade_id"])]["markout_15s_bps"] for t in sub]
        mk60 = [mk[(t["tier"], t["trade_id"])]["markout_60s_bps"] for t in sub]
        s_sig, s_tp, s_g = stat_summary(sig60), stat_summary(tp_cur), stat_summary(gross_bps)
        s_nb, s_mfe, s_mae = stat_summary(net_bps), stat_summary(mfe), stat_summary(mae)
        s_h, s_f = stat_summary(hold_s), stat_summary(fill_r)
        print(
            f"  [{tier:11s}] n={len(sub):3d} net=${net_usd:+6.2f} $/shot=${net_usd/len(sub):.4f} "
            f"open_zomb={len(z_sub)} open_upnl=${upnl:+.2f}"
        )
        print(
            f"    sig60: mean={s_sig['mean']:5.2f} med={s_sig['med']:5.2f} p90={s_sig['p90']:5.2f} p95={s_sig['p95']:5.2f} | "
            f"tp_cur: mean={s_tp['mean']:5.2f} med={s_tp['med']:5.2f}"
        )
        print(
            f"    gross: mean={s_g['mean']:5.2f} (tick_lift={sum(tick_lift)/len(tick_lift):+.2f}) | "
            f"net_bps: mean={s_nb['mean']:5.2f} trim5={s_nb['trim5']:5.2f} med={s_nb['med']:5.2f}"
        )
        print(
            f"    mfe  : mean={s_mfe['mean']:5.2f} med={s_mfe['med']:5.2f} | "
            f"mae: mean={s_mae['mean']:5.2f} trim5={s_mae['trim5']:5.2f} med={s_mae['med']:5.2f} p90={s_mae['p90']:6.2f} p95={s_mae['p95']:6.2f}"
        )
        print(
            f"    hold : mean={s_h['mean']:7.2f}s trim5={s_h['trim5']:6.2f}s med={s_h['med']:6.2f}s p90={s_h['p90']:7.2f}s p95={s_h['p95']:8.2f}s | "
            f"fill_ratio: mean={s_f['mean']:.3f} (<0.99:{sum(1 for x in fill_r if x<0.99)}/{len(sub)})"
        )
        print(
            f"    mk   : 1s={stat_summary(mk1)['mean']:+5.2f}(tr={stat_summary(mk1)['trim5']:+5.2f}) "
            f"5s={stat_summary(mk5)['mean']:+5.2f}(tr={stat_summary(mk5)['trim5']:+5.2f}) "
            f"15s={stat_summary(mk15)['mean']:+5.2f}(tr={stat_summary(mk15)['trim5']:+5.2f}) "
            f"60s={stat_summary(mk60)['mean']:+5.2f}(tr={stat_summary(mk60)['trim5']:+5.2f}, med={stat_summary(mk60)['med']:+5.2f})"
        )

    print("\n-- Table 4A: M3_Ref TakeProfitSv Incremental TP Ladder Sensitivity (n=162) --")
    tps = [t for t in tr if t["exit_reason"] == "TakeProfitSv"]
    print(
        f"{'TP_Rule':18s} {'MeanTP':>6s} {'Hit_5s':>7s} {'Hit_15s':>7s} {'Hit_60s':>7s} "
        f"{'Hit_4ptLB':>9s} {'Miss_Neg60':>10s} {'Miss_Mean60':>11s} {'Hit_Gain_bps':>12s}"
    )
    rules: list[tuple[str, list[float], list[float]]] = []
    for d in [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]:
        rules.append(
            (
                f"TP_cur +{d:.0f}bp",
                [cur_tp_bps(t["sigma_60s_bps"]) + d for t in tps],
                [d for _ in tps],
            )
        )
    bell_list = [
        bell_tp_bps(
            t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], f_acc_cost_bps(t)
        )[0]
        for t in tps
    ]
    rules.append(
        (
            "BELL_MAKER_TP",
            bell_list,
            [b - cur_tp_bps(t["sigma_60s_bps"]) for b, t in zip(bell_list, tps)],
        )
    )
    cap_list = [
        bell_tp_capped_bps(
            t["sigma_60s_bps"], t["score_3f"], t["spread_byb_bps"], f_acc_cost_bps(t)
        )
        for t in tps
    ]
    rules.append(
        (
            "BELL_CAPPED_DIAG",
            cap_list,
            [b - cur_tp_bps(t["sigma_60s_bps"]) for b, t in zip(cap_list, tps)],
        )
    )
    for rname, abs_tps, deltas in rules:
        h5 = h15 = h60 = h4 = miss_neg = miss_cnt = 0
        miss_mk60 = []
        hit_gains = []
        for t, d in zip(tps, deltas):
            m = mk[(t["tier"], t["trade_id"])]
            m1, m5, m15, m60 = (
                m["markout_1s_bps"],
                m["markout_5s_bps"],
                m["markout_15s_bps"],
                m["markout_60s_bps"],
            )
            if m5 >= d:
                h5 += 1
            if m15 >= d:
                h15 += 1
            if m60 >= d:
                h60 += 1
            best4 = max(m1, m5, m15, m60)
            if best4 >= d:
                h4 += 1
                hit_gains.append(max(0.0, d))
            else:
                miss_cnt += 1
                miss_mk60.append(m60)
                if m60 < 0.0:
                    miss_neg += 1
        n = len(tps)
        mean_tp = sum(abs_tps) / n
        miss_neg_pct = (100.0 * miss_neg / n)
        miss_mean = sum(miss_mk60) / len(miss_mk60) if miss_mk60 else 0.0
        avg_gain = sum(hit_gains) / n
        print(
            f"{rname:18s} {mean_tp:6.2f} {100*h5/n:6.1f}% {100*h15/n:6.1f}% "
            f"{100*h60/n:6.1f}% {100*h4/n:8.1f}% {miss_neg_pct:9.1f}% "
            f"{miss_mean:+11.2f} {avg_gain:+12.2f}"
        )


def build_causal_market_index(data: dict[str, Any]) -> dict[str, Any]:
    # Union of regime_1m from M1_CycleV1 (12 HiVol) + M4_CycleV1 (18 pairs) covers all 23 operable symbols.
    reg_sym: dict[str, dict[int, tuple[int, float, float, float]]] = defaultdict(dict)
    for arm in ["M1_CycleV1", "M4_CycleV1"]:
        for r in data["arms"][arm]["regime"]:
            p = int(r["pulse_seq"])
            ts = int(r["ts_ns"])
            for s in r["symbols"]:
                reg_sym[str(s["symbol"])][p] = (
                    ts,
                    float(s["sigma_60s_bps"]),
                    float(s["spread_bps"]),
                    float(s["spread_bin_bps"]),
                )

    # Strictly causal price observations across all canonical arms (entry, exit, funding mark, liq mark)
    px_obs: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for arm in CANONICAL_ARMS:
        for t in data["arms"][arm]["trades"]:
            if int(t["entry_px_e8"]) > 0:
                px_obs[t["symbol"]].append((int(t["first_fill_ts_ns"]), int(t["entry_px_e8"])))
            if int(t["exit_px_e8"]) > 0:
                px_obs[t["symbol"]].append((int(t["close_ts_ns"]), int(t["exit_px_e8"])))
        for e in data["arms"][arm]["events"]:
            et = e.get("event_type")
            if et == "funding_settlement" and int(e.get("mark_price_e8", 0)) > 0:
                px_obs[e["symbol"]].append((int(e["ts_ns"]), int(e["mark_price_e8"])))
            elif et == "liquidation" and int(e.get("mark_px_e8", 0)) > 0:
                px_obs[e["symbol"]].append((int(e["ts_ns"]), int(e["mark_px_e8"])))

    px_sorted: dict[str, list[tuple[int, int]]] = {}
    for sym, pts in px_obs.items():
        px_sorted[sym] = sorted(set(pts))

    # Build per-symbol pulse-aligned series with rolling Z_liq_rv1s, Kaufman ER_30m, range_60m, sigma_1h_bar
    series: dict[str, list[dict[str, Any]]] = {}
    ts_keys: dict[str, list[int]] = {}
    for sym, pmap in sorted(reg_sym.items()):
        pulses = sorted(pmap.items())
        sig_win: list[float] = []
        bar_closes: list[float | None] = []
        bar_distinct_flags: list[int] = []
        obs = px_sorted.get(sym, [])
        obs_idx = 0
        last_px: float | None = None
        arr: list[dict[str, Any]] = []
        tks: list[int] = []

        for p, (ts, sig60, sp_byb, sp_bin) in pulses:
            sig_win.append(sig60)
            if len(sig_win) > 60:
                sig_win.pop(0)
            rms = math.sqrt(sum(x * x for x in sig_win) / len(sig_win))
            sig1h_rv1s = rms * math.sqrt(60.0)
            z_liq_rv1s = 1944.5 / (sig1h_rv1s * math.sqrt(24.0)) if sig1h_rv1s > 0 else 999.0

            updated_in_bar = False
            while obs_idx < len(obs) and obs[obs_idx][0] <= ts:
                last_px = float(obs[obs_idx][1])
                obs_idx += 1
                updated_in_bar = True
            bar_closes.append(last_px)
            bar_distinct_flags.append(1 if updated_in_bar else 0)

            def kaufman_er(w: int) -> tuple[float | None, float | None, float | None, int]:
                if len(bar_closes) <= w:
                    return None, None, None, 0
                sub_p = bar_closes[-(w + 1) :]
                sub_f = bar_distinct_flags[-w:]
                if any(v is None or v <= 0 for v in sub_p):
                    return None, None, None, 0
                n_upd = sum(sub_f)
                p_vals = [float(v) for v in sub_p]  # type: ignore[arg-type]
                net_abs = abs(math.log(p_vals[-1] / p_vals[0])) * 10_000.0
                ret_signed = math.log(p_vals[-1] / p_vals[0]) * 10_000.0
                path = sum(
                    abs(math.log(p_vals[i] / p_vals[i - 1])) * 10_000.0
                    for i in range(1, len(p_vals))
                )
                rng = (max(p_vals) / min(p_vals) - 1.0) * 10_000.0
                er = (net_abs / path) if path > 1e-9 else 0.0
                return er, rng, ret_signed, n_upd

            er15, _, _, upd15 = kaufman_er(15)
            er30, rng30, ret30, upd30 = kaufman_er(30)
            er60, rng60, ret60, upd60 = kaufman_er(60)

            sig1h_bar = None
            z_liq_bar = None
            if len(bar_closes) > 60 and upd60 >= 5:
                sub60 = [float(v) for v in bar_closes[-61:]]  # type: ignore[arg-type]
                sq = sum((math.log(sub60[i] / sub60[i - 1]) * 10_000.0) ** 2 for i in range(1, 61))
                sig1h_bar = math.sqrt(sq)
                if sig1h_bar > 0:
                    z_liq_bar = 1944.5 / (sig1h_bar * math.sqrt(24.0))

            arr.append(
                {
                    "pulse_seq": p,
                    "ts_ns": ts,
                    "sig60": sig60,
                    "sp_byb": sp_byb,
                    "sp_bin": sp_bin,
                    "sig1h_rv1s": sig1h_rv1s,
                    "z_liq_rv1s": z_liq_rv1s,
                    "last_px_e8": last_px,
                    "er15": er15 if upd15 >= 4 else None,
                    "er30": er30 if upd30 >= 5 else None,
                    "rng30": rng30 if upd30 >= 5 else None,
                    "ret30": ret30 if upd30 >= 5 else None,
                    "er60": er60 if upd60 >= 5 else None,
                    "rng60": rng60 if upd60 >= 5 else None,
                    "ret60": ret60 if upd60 >= 5 else None,
                    "sig1h_bar": sig1h_bar,
                    "z_liq_bar": z_liq_bar,
                }
            )
            tks.append(ts)
        series[sym] = arr
        ts_keys[sym] = tks
    return {"series": series, "ts_keys": ts_keys, "px_sorted": px_sorted}


def lookup_causal(mkt: dict[str, Any], sym: str, ts_ns: int) -> dict[str, Any]:
    arr = mkt["series"][sym]
    tks = mkt["ts_keys"][sym]
    idx = bisect.bisect_right(tks, ts_ns) - 1
    if idx < 0:
        idx = 0
    return arr[idx]


def section_5_anti_liq(data: dict[str, Any], mkt: dict[str, Any]) -> None:
    print("\n" + "=" * 100)
    print("[SECTION 5] ANTI-LIQUIDATION AUTOPSY & PARETO FRONTIER (REALIZED + OPEN-ZOMBIE MTM)")
    print("=" * 100)

    # Microstructure RV1s vs 1m-bar volatility ratio check
    rv_ratios = []
    for sym, arr in mkt["series"].items():
        for r in arr:
            if r["sig1h_bar"] is not None and r["sig1h_bar"] > 0.5:
                rv_ratios.append(r["sig1h_rv1s"] / r["sig1h_bar"])
    sr_rat = stat_summary(rv_ratios)
    print(
        f"Microstructure noise ratio (sigma_1h_rv1s / sigma_1h_1m_bar, n={int(sr_rat['n'])}): "
        f"med={sr_rat['med']:.2f}x mean={sr_rat['mean']:.2f}x p90={sr_rat['p90']:.2f}x"
    )

    print("\n-- Table 5A: Minute-by-Minute Autopsy Milestones (RIVERUSDT Short & EDENUSDT Long) --")
    autopsy_targets = [
        (
            "RIVERUSDT Short | M1_CycleV1 Liq @ 14:40:35 (entry 13:34:10, M1_Ref PruneEmerg 14:22:11)",
            "RIVERUSDT",
            [t for t in data["arms"]["M1_CycleV1"]["trades"] if t["symbol"] == "RIVERUSDT" and t["exit_reason"] == "IsolatedLiquidation"][0],
            [-60, -30, -15, -5, -1, 0, 15, 30, 48, 66],
        ),
        (
            "EDENUSDT Long  | M4_CycleV1 Liq @ 21:00:12 (entry 11:09:20)",
            "EDENUSDT",
            [t for t in data["arms"]["M4_CycleV1"]["trades"] if t["symbol"] == "EDENUSDT" and t["exit_reason"] == "IsolatedLiquidation"][0],
            [-60, -30, -15, -5, -1, 0, 60, 180, 360, 540, 590],
        ),
    ]
    for title, sym, tr_ev, offsets_m in autopsy_targets:
        sig_ts = int(tr_ev["signal_ts_ns"])
        print(
            f"  {title}\n"
            f"    Entry micro: entry_px={tr_ev['entry_px_e8']/1e8:.5f} sig60={tr_ev['sigma_60s_bps']:.1f} "
            f"sp_byb={tr_ev['spread_byb_bps']:.2f} score={tr_ev['score_3f']:+.3f} mae={tr_ev['mae_bps']:.1f}bps"
        )
        print(
            f"    {'Offset':>7s} {'UTC':>9s} {'sig60':>6s} {'sp_byb':>6s} {'sig1h_rv':>8s} "
            f"{'Z_rv1s':>6s} {'ER_30m':>6s} {'rng60bp':>7s} {'Z_bar':>6s} {'px_e8':>11s}"
        )
        for om in offsets_m:
            q_ts = sig_ts + om * 60_000_000_000
            r = lookup_causal(mkt, sym, q_ts)
            px_s = f"{r['last_px_e8']/1e8:11.5f}" if r["last_px_e8"] else f"{'N/A':>11s}"
            print(
                f"    {om:+6d}m {ts_hms(r['ts_ns']):>9s} {r['sig60']:6.1f} {r['sp_byb']:6.2f} "
                f"{r['sig1h_rv1s']:8.1f} {r['z_liq_rv1s']:6.2f} "
                f"{fmt_val(r['er30'],6,2)} {fmt_val(r['rng60'],7,1)} "
                f"{fmt_val(r['z_liq_bar'],6,2)} {px_s}"
            )

    # Enrich closed trades and open positions with causal entry-time features
    ls = data["latest_state"]
    arm_data_enrich: dict[str, dict[str, Any]] = {}
    for arm in ["M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1"]:
        enum_arm = DIR_TO_ARM_ENUM[arm]
        tr_enr = []
        for t in data["arms"][arm]["trades"]:
            c = lookup_causal(mkt, t["symbol"], int(t["signal_ts_ns"]))
            tr_enr.append(
                {
                    "t": t,
                    "z_rv1s": c["z_liq_rv1s"],
                    "sig60_entry": float(t["sigma_60s_bps"]),
                    "sp_entry": float(t["spread_byb_bps"]),
                    "er30": c["er30"],
                    "rng60": c["rng60"],
                }
            )
        op_enr = []
        for p in ls["open_positions"]:
            if p["arm"] == enum_arm:
                c = lookup_causal(mkt, p["symbol"], int(p["entry_ts_ns"]))
                op_enr.append(
                    {
                        "p": p,
                        "z_rv1s": c["z_liq_rv1s"],
                        "sig60_entry": c["sig60"],
                        "sp_entry": c["sp_byb"],
                        "er30": c["er30"],
                        "rng60": c["rng60"],
                    }
                )
        arm_data_enrich[arm] = {"trades": tr_enr, "open": op_enr}

    # Check ER30 / rng60 coverage
    tot_tr = sum(len(v["trades"]) for v in arm_data_enrich.values())
    er_cov = sum(1 for v in arm_data_enrich.values() for x in v["trades"] if x["er30"] is not None)
    print(f"\nCausal ER_30m / range_60m coverage across 4 HiVol/18P arms: {er_cov}/{tot_tr} ({100*er_cov/tot_tr:.1f}%)")

    # Define counterfactual physical allow-entry rules
    rules = [
        ("BASELINE (No filter)", lambda r: True),
        ("Z_liq_rv1s >= 0.75", lambda r: r["z_rv1s"] >= 0.75),
        ("Z_liq_rv1s >= 0.85", lambda r: r["z_rv1s"] >= 0.85),
        ("Z_liq_rv1s >= 1.00", lambda r: r["z_rv1s"] >= 1.00),
        ("Z_liq_rv1s >= 1.25", lambda r: r["z_rv1s"] >= 1.25),
        ("Z_liq_rv1s >= 1.50", lambda r: r["z_rv1s"] >= 1.50),
        ("Z_liq_rv1s >= 2.00", lambda r: r["z_rv1s"] >= 2.00),
        ("Z_liq_rv1s >= 2.50", lambda r: r["z_rv1s"] >= 2.50),
        ("Z_liq_rv1s >= 3.00", lambda r: r["z_rv1s"] >= 3.00),
        ("sigma_60s <= 70 bps", lambda r: r["sig60_entry"] <= 70.0),
        ("sigma_60s <= 60 bps", lambda r: r["sig60_entry"] <= 60.0),
        ("sigma_60s <= 50 bps", lambda r: r["sig60_entry"] <= 50.0),
        ("sigma_60s <= 35 bps", lambda r: r["sig60_entry"] <= 35.0),
        ("sigma_60s <= 25 bps", lambda r: r["sig60_entry"] <= 25.0),
        ("spread_byb <= 4.0 bps", lambda r: r["sp_entry"] <= 4.0),
        ("spread_byb <= 3.0 bps", lambda r: r["sp_entry"] <= 3.0),
        ("NOT(ER30>=0.5 & rng>=300)", lambda r: not (r["er30"] is not None and r["rng60"] is not None and r["er30"] >= 0.50 and r["rng60"] >= 300.0)),
        ("rng60 <= 400 bps", lambda r: r["rng60"] is None or r["rng60"] <= 400.0),
        ("sig60<=60 & sp<=4.0", lambda r: r["sig60_entry"] <= 60.0 and r["sp_entry"] <= 4.0),
        ("sig60<=50 & sp<=4.0", lambda r: r["sig60_entry"] <= 50.0 and r["sp_entry"] <= 4.0),
        ("Z>=0.85 & sp<=4.0", lambda r: r["z_rv1s"] >= 0.85 and r["sp_entry"] <= 4.0),
        ("Z>=1.00 & sp<=4.0", lambda r: r["z_rv1s"] >= 1.00 and r["sp_entry"] <= 4.0),
        ("sig60<=60 & Z>=0.85", lambda r: r["sig60_entry"] <= 60.0 and r["z_rv1s"] >= 0.85),
        ("sig60<=60 & Z>=0.85 & sp<=4", lambda r: r["sig60_entry"] <= 60.0 and r["z_rv1s"] >= 0.85 and r["sp_entry"] <= 4.0),
    ]

    print("\n-- Table 5B: Counterfactual Entry-Gate Pareto Frontier (3 Tiers Summed per Arm) --")
    print(
        "  NOTE: Open zombies blocked via causal regime_1m match at entry_ts_ns; "
        "EqMTM_d$ = Realized_d$ - blocked_open_upnl$ (excludes open entry fees/funding)."
    )
    for arm in ["M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1"]:
        trs = arm_data_enrich[arm]["trades"]
        ops = arm_data_enrich[arm]["open"]
        cats_tot = sum(1 for x in trs if x["t"]["exit_reason"] in ("IsolatedLiquidation", "PruneEmergency"))
        tps_tot = sum(1 for x in trs if x["t"]["exit_reason"] == "TakeProfitSv")
        base_net = sum(int(x["t"]["net_e8"]) for x in trs) / 1e8
        base_upnl = sum(int(x["p"]["upnl_e8"]) for x in ops) / 1e8
        print(
            f"\n  [{arm}] Base: Cats={cats_tot}, TPs={tps_tot}, OpenZomb={len(ops)}, "
            f"TrNet=${base_net:+.2f}, Open_uPnL=${base_upnl:+.2f}"
        )
        print(
            f"  {'Rule':28s} {'CatAv':>7s} {'TP_Sac%':>8s} {'ZmbAv':>6s} "
            f"{'CfNet$':>8s} {'Real_d$':>8s} {'Open_d$':>8s} {'MTM_d$':>8s}"
        )
        for rname, rfn in rules:
            kept_t = [x for x in trs if rfn(x)]
            kept_o = [x for x in ops if rfn(x)]
            cat_kept = sum(1 for x in kept_t if x["t"]["exit_reason"] in ("IsolatedLiquidation", "PruneEmergency"))
            tp_kept = sum(1 for x in kept_t if x["t"]["exit_reason"] == "TakeProfitSv")
            cat_av = cats_tot - cat_kept
            tp_sac = tps_tot - tp_kept
            zmb_av = len(ops) - len(kept_o)
            cf_net = sum(int(x["t"]["net_e8"]) for x in kept_t) / 1e8
            cf_upnl = sum(int(x["p"]["upnl_e8"]) for x in kept_o) / 1e8
            real_d = cf_net - base_net
            open_d = cf_upnl - base_upnl
            mtm_d = real_d + open_d
            print(
                f"  {rname:28s} {f'{cat_av}/{cats_tot}':>7s} "
                f"{100*tp_sac/max(1,tps_tot):7.1f}% {f'{zmb_av}/{len(ops)}':>6s} "
                f"{cf_net:+8.2f} {real_d:+8.2f} {open_d:+8.2f} {mtm_d:+8.2f}"
            )

    print("\n-- Table 5B-Tier: Per-Tier Pareto Check for Top Composite Candidates vs Baseline --")
    top_rules = [
        ("BASELINE", lambda r: True),
        ("Z_liq_rv1s >= 1.00", lambda r: r["z_rv1s"] >= 1.00),
        ("sig60<=60 & sp<=4.0", lambda r: r["sig60_entry"] <= 60.0 and r["sp_entry"] <= 4.0),
        ("sig60<=60 & Z>=0.85 & sp<=4", lambda r: r["sig60_entry"] <= 60.0 and r["z_rv1s"] >= 0.85 and r["sp_entry"] <= 4.0),
    ]
    for arm in ["M1_Ref", "M1_CycleV1", "M4_Ref", "M4_CycleV1"]:
        trs = arm_data_enrich[arm]["trades"]
        ops = arm_data_enrich[arm]["open"]
        for tier in TIERS_ORDER:
            t_sub = [x for x in trs if x["t"]["tier"] == tier]
            o_sub = [x for x in ops if x["p"]["tier"] == tier]
            b_net = sum(int(x["t"]["net_e8"]) for x in t_sub) / 1e8
            b_upnl = sum(int(x["p"]["upnl_e8"]) for x in o_sub) / 1e8
            b_cats = sum(1 for x in t_sub if x["t"]["exit_reason"] in ("IsolatedLiquidation", "PruneEmergency"))
            parts = []
            for rname, rfn in top_rules[1:]:
                kt = [x for x in t_sub if rfn(x)]
                ko = [x for x in o_sub if rfn(x)]
                kc = sum(1 for x in kt if x["t"]["exit_reason"] in ("IsolatedLiquidation", "PruneEmergency"))
                cn = sum(int(x["t"]["net_e8"]) for x in kt) / 1e8
                cu = sum(int(x["p"]["upnl_e8"]) for x in ko) / 1e8
                mtm_d = (cn - b_net) + (cu - b_upnl)
                parts.append(f"{rname}:CatAv={b_cats-kc}/{b_cats},Net=${cn:+.2f},MTM_d=${mtm_d:+.2f}")
            print(f"  {arm:10s} {tier:11s} Base=${b_net:+.2f}(uPnL=${b_upnl:+.2f},Cat={b_cats}) | " + " | ".join(parts))

    print("\n-- Table 5C: Liquidity & Fill-Ratio Degradation (Tier500 & Control2000, M1_Ref + M4_Ref) --")
    for arm in ["M1_Ref", "M4_Ref"]:
        tr_big = [t for t in data["arms"][arm]["trades"] if t["tier"] in ("Tier500", "Control2000")]
        print(f"  [{arm} Tier500+Control2000] n={len(tr_big)}")
        for dim_name, buckets in [
            (
                "spread_byb_bps",
                [
                    ("sp <= 2.0", lambda t: t["spread_byb_bps"] <= 2.0),
                    ("2.0 < sp <= 3.0", lambda t: 2.0 < t["spread_byb_bps"] <= 3.0),
                    ("3.0 < sp <= 4.0", lambda t: 3.0 < t["spread_byb_bps"] <= 4.0),
                    ("sp > 4.0", lambda t: t["spread_byb_bps"] > 4.0),
                ],
            ),
            (
                "sigma_60s_bps",
                [
                    ("sig < 25", lambda t: t["sigma_60s_bps"] < 25.0),
                    ("25 <= sig < 50", lambda t: 25.0 <= t["sigma_60s_bps"] < 50.0),
                    ("50 <= sig < 70", lambda t: 50.0 <= t["sigma_60s_bps"] < 70.0),
                    ("sig >= 70", lambda t: t["sigma_60s_bps"] >= 70.0),
                ],
            ),
        ]:
            print(f"    By {dim_name}:")
            for blbl, bfn in buckets:
                sub = [t for t in tr_big if bfn(t)]
                if not sub:
                    continue
                fr = sum(t["fill_ratio"] for t in sub) / len(sub)
                part = 100.0 * sum(1 for t in sub if t["fill_ratio"] < 0.99) / len(sub)
                stub = 100.0 * sum(1 for t in sub if t["is_stub_fill"]) / len(sub)
                nb = sum(t["net_bps"] for t in sub) / len(sub)
                cats = sum(1 for t in sub if t["exit_reason"] in ("IsolatedLiquidation", "PruneEmergency"))
                net_d = sum(int(t["net_e8"]) for t in sub) / 1e8
                print(
                    f"      {blbl:16s} n={len(sub):4d} fill={fr:.3f} partial={part:5.1f}% "
                    f"stub={stub:4.1f}% net_bps={nb:+6.1f} cats={cats:2d} net=${net_d:+7.2f}"
                )


def section_6_deadlock_and_quarantine(data: dict[str, Any], mkt: dict[str, Any]) -> None:
    print("\n" + "=" * 100)
    print("[SECTION 6] G_CICLO DEADLOCK vs LIQ-DEBT CARVE-OUT & POST-LIQ HYSTERESIS QUARANTINE")
    print("=" * 100)
    print("-- Table 6A: G_ciclo Deadlock vs Liq-Debt Carve-Out at pulse_seq=940 --")
    print(
        f"{'Arm':10s} {'Tier':11s} {'W0':>5s} {'G_act$':>8s} {'LiqLoss$':>9s} {'L_red$':>8s} "
        f"{'RatioAct':>9s} {'AvgTP$':>7s} {'TPs2Rec':>7s} {'G_carve$':>9s} {'RatioCarv':>9s} {'Status_vs_35%cap'}"
    )
    for arm in ["M1_CycleV1", "M4_CycleV1"]:
        ad = data["arms"][arm]
        last_reg = ad["regime"][-1]
        tier_reg = {t["tier"]: t for t in last_reg["tiers"]}
        for tier in TIERS_ORDER:
            tr_tier = [t for t in ad["trades"] if t["tier"] == tier]
            liq_loss = sum(-int(t["net_e8"]) for t in tr_tier if t["exit_reason"] == "IsolatedLiquidation") / 1e8
            tp_wins = [int(t["net_e8"]) / 1e8 for t in tr_tier if t["exit_reason"] == "TakeProfitSv" and int(t["net_e8"]) > 0]
            avg_tp = sum(tp_wins) / len(tp_wins) if tp_wins else 0.01
            cf = tier_reg[tier]["cycle_flush"]
            w0 = TIER_W0_USD[tier]
            g_act = cf["cycle_realized_net_e8"] / 1e8
            l_red = cf["red_close_cost_e8"] / 1e8
            g_min_v1 = 0.01 * w0
            g_min_v3 = 0.015 * w0
            g_carve = g_act + liq_loss
            r_act_s = f"{100*l_red/g_act:8.1f}%" if g_act > 0 else "DEADLOCK "
            r_carv_s = f"{100*l_red/g_carve:8.1f}%" if g_carve > 0 else "DEADLOCK "
            tps_rec = ((g_min_v1 - g_act) / avg_tp) if g_act < g_min_v1 else 0.0
            if g_carve <= 0:
                status = "G_carve<=0"
            elif g_carve < g_min_v1:
                status = f"G_carve<Gmin(${g_min_v1:.2f})"
            elif (l_red / g_carve) <= 0.15:
                status = "FLUSH_READY_15%"
            elif (l_red / g_carve) <= 0.35:
                status = f"FLUSH_AT_CAP_35%(minG_V3=${g_min_v3:.2f})"
            else:
                need_g = l_red / 0.35
                status = f"UNBLOCKED(G>0,needs_${need_g:.2f}@35%)"
            print(
                f"{arm:10s} {tier:11s} {w0:5.0f} {g_act:+8.2f} {liq_loss:9.2f} {l_red:8.2f} "
                f"{r_act_s:>9s} {avg_tp:7.4f} {tps_rec:7.1f} {g_carve:+9.2f} {r_carv_s:>9s} {status}"
            )

    print("\n-- Table 6B: Post-Liquidation / Post-Emergency Hysteresis Quarantine Simulation --")
    ls = data["latest_state"]
    for arm, trigger_reasons in [
        ("M1_CycleV1", ("IsolatedLiquidation",)),
        ("M4_CycleV1", ("IsolatedLiquidation",)),
        ("M1_Ref", ("PruneEmergency",)),
        ("M4_Ref", ("PruneEmergency",)),
    ]:
        trs = sorted(data["arms"][arm]["trades"], key=lambda t: int(t["signal_ts_ns"]))
        enum_arm = DIR_TO_ARM_ENUM[arm]
        ops = [p for p in ls["open_positions"] if p["arm"] == enum_arm]
        # Find earliest trigger per symbol (causal)
        first_trig: dict[str, tuple[int, float]] = {}
        for t in trs:
            if t["exit_reason"] in trigger_reasons:
                sym = t["symbol"]
                cts = int(t["close_ts_ns"])
                if sym not in first_trig or cts < first_trig[sym][0]:
                    first_trig[sym] = (cts, float(t["sigma_60s_bps"]))
        # Compute hysteresis release ts per symbol: requires Z_liq_rv1s >= 1.0 and sig60 <= 40 for 30 consecutive pulses after tau_vol
        rel_hyst: dict[str, int] = {}
        for sym, (trig_ts, sig_ent) in first_trig.items():
            tau_h = max(6.0, min(24.0, 6.0 * sig_ent / 30.0))
            min_until = trig_ts + int(tau_h * 3_600_000_000_000)
            consec = 0
            rel_ts = trig_ts + 24 * 3_600_000_000_000
            for r in mkt["series"][sym]:
                if r["ts_ns"] >= min_until:
                    if r["z_liq_rv1s"] >= 1.0 and r["sig60"] <= 40.0:
                        consec += 1
                        if consec >= 30:
                            rel_ts = r["ts_ns"]
                            break
                    else:
                        consec = 0
            rel_hyst[sym] = rel_ts

        base_net = sum(int(t["net_e8"]) for t in trs) / 1e8
        base_upnl = sum(int(p["upnl_e8"]) for p in ops) / 1e8
        print(f"  [{arm}] Triggers={ {k: (ts_hms(v[0]), round(v[1],1)) for k,v in sorted(first_trig.items())} }")
        for mode, dur_fn in [
            ("Fixed 6h", lambda sym, trig_ts, sig: trig_ts + 6 * 3_600_000_000_000),
            ("Fixed 12h", lambda sym, trig_ts, sig: trig_ts + 12 * 3_600_000_000_000),
            ("Fixed 24h", lambda sym, trig_ts, sig: trig_ts + 24 * 3_600_000_000_000),
            ("Vol-scaled tau(6..24h) + Hyst(30m)", lambda sym, trig_ts, sig: rel_hyst[sym]),
        ]:
            blk_tr = 0
            blk_cat = 0
            kept_net = 0
            for t in trs:
                sym = t["symbol"]
                if sym in first_trig:
                    trig_ts, sig_ent = first_trig[sym]
                    until = dur_fn(sym, trig_ts, sig_ent)
                    sig_t = int(t["signal_ts_ns"])
                    if trig_ts <= sig_t < until:
                        blk_tr += 1
                        if t["exit_reason"] in ("IsolatedLiquidation", "PruneEmergency"):
                            blk_cat += 1
                        continue
                kept_net += int(t["net_e8"])
            blk_zmb = 0
            kept_upnl = 0
            for p in ops:
                sym = p["symbol"]
                if sym in first_trig:
                    trig_ts, sig_ent = first_trig[sym]
                    until = dur_fn(sym, trig_ts, sig_ent)
                    if trig_ts <= int(p["entry_ts_ns"]) < until:
                        blk_zmb += 1
                        continue
                kept_upnl += int(p["upnl_e8"])
            rd = kept_net / 1e8 - base_net
            ud = kept_upnl / 1e8 - base_upnl
            print(
                f"    {mode:34s}: blocked_tr={blk_tr:3d} blocked_cat={blk_cat:2d} "
                f"blocked_zmb={blk_zmb:2d} | Real_d=${rd:+7.2f} Open_d=${ud:+7.2f} MTM_d=${rd+ud:+7.2f}"
            )


def section_7_capacity(data: dict[str, Any]) -> None:
    print("\n" + "=" * 100)
    print("[SECTION 7] EMPIRICAL V4.1 CAPACITY PROJECTION (55 PORTFOLIOS: DISK, RAM & POST_CLOSE_UPDATE)")
    print("=" * 100)
    dur_h = 15.66  # verified from pulse 940 elapsed (~56400s)
    scale_168 = 168.0 / dur_h

    tot_tr_b = sum(data["arms"][a]["bytes"]["trades"] for a in ARMS_ORDER)
    tot_ev_b = sum(data["arms"][a]["bytes"]["events"] for a in ARMS_ORDER)
    tot_rg_b = sum(data["arms"][a]["bytes"]["regime"] for a in ARMS_ORDER)
    tot_tr_cnt = sum(len(data["arms"][a]["trades"]) for a in ARMS_ORDER)
    tot_qa_cnt = sum(data["arms"][a]["ev_counts"].get("queue_abort", 0) for a in ARMS_ORDER)
    tot_mk_cnt = sum(data["arms"][a]["ev_counts"].get("markout_update", 0) for a in ARMS_ORDER)
    tot_other_ev_cnt = sum(
        sum(v for k, v in data["arms"][a]["ev_counts"].items() if k not in ("queue_abort", "markout_update"))
        for a in ARMS_ORDER
    )

    # Empirical average line byte sizes
    sample_qa = len(json.dumps(next(e for e in data["arms"]["M1_Ref"]["events"] if e["event_type"] == "queue_abort"))) + 1
    sample_mk = len(json.dumps(next(e for e in data["arms"]["M1_Ref"]["events"] if e["event_type"] == "markout_update"))) + 1
    sample_tr = tot_tr_b / max(1, tot_tr_cnt)
    sample_reg_per_arm = tot_rg_b / 9.0

    # V4 (9x3=27) -> 168h empirical extrapolation
    mib = 1024 * 1024
    v4_168_tr = tot_tr_b * scale_168
    v4_168_ev = tot_ev_b * scale_168
    v4_168_rg = tot_rg_b * scale_168
    v4_168_glob_tr = data["global_trades_bytes"] * scale_168
    # Note: legacy v4_168h_events.jsonl in 168h: 10080 pulses * (~27 snapshots + ~153 open pos ~ 62 KiB)
    v4_168_glob_ev_est = 10_080 * 63_000

    # V4.1 (11 arms x 5 tiers = 55 portfolios) scaling:
    # - trades, markouts, post_close_update, v4_168h_trades scale by 55/27
    # - queue_abort (emitted once per arm per tick in step_arms) scales by 11/9
    # - regime_1m scales by 11/9 plus +2 tiers per pulse (~800 B/pulse)
    scale_port = 55.0 / 27.0
    scale_arm = 11.0 / 9.0
    v41_tr_cnt_168 = tot_tr_cnt * scale_168 * scale_port
    v41_168_tr = tot_tr_b * scale_168 * scale_port
    v41_168_qa = tot_qa_cnt * sample_qa * scale_168 * scale_arm
    v41_168_mk = tot_mk_cnt * sample_mk * scale_168 * scale_port
    v41_168_pcu = v41_tr_cnt_168 * 390.0  # ~390 B/line for post_close_update (+15..300s + MFE/MAE/hit_first)
    v41_168_other_ev = tot_other_ev_cnt * 240.0 * scale_168 * scale_port
    v41_168_ev = v41_168_qa + v41_168_mk + v41_168_pcu + v41_168_other_ev
    v41_168_rg = (sample_reg_per_arm * 11.0 + 11.0 * 940.0 * 800.0) * scale_168
    v41_168_glob_tr = data["global_trades_bytes"] * scale_168 * scale_port
    v41_168_glob_ev_est = 10_080 * 120_000  # 55 snapshots + ~310 open pos ~ 120 KiB/pulse

    v4_tot_vault = v4_168_tr + v4_168_ev + v4_168_rg
    v41_tot_vault = v41_168_tr + v41_168_ev + v41_168_rg
    v41_tot_all = v41_tot_vault + v41_168_glob_tr + v41_168_glob_ev_est

    print(
        f"Measured 15.66h (27p): trades={tot_tr_b/mib:.2f} MiB ({tot_tr_cnt} lines, {sample_tr:.0f} B/line), "
        f"events={tot_ev_b/mib:.2f} MiB (qa={tot_qa_cnt}, mk={tot_mk_cnt}, other={tot_other_ev_cnt}), "
        f"regime_1m={tot_rg_b/mib:.2f} MiB"
    )
    print(f"Extrapolated 168h V4  (27p) Vault-only : {v4_tot_vault/mib:7.1f} MiB "
          f"(trades={v4_168_tr/mib:.1f}, events={v4_168_ev/mib:.1f}, regime={v4_168_rg/mib:.1f}); "
          f"+ legacy sinks = {(v4_tot_vault+v4_168_glob_tr+v4_168_glob_ev_est)/mib:.1f} MiB")
    print(f"Projected    168h V4.1(55p) Vault-only : {v41_tot_vault/mib:7.1f} MiB "
          f"(trades={v41_168_tr/mib:.1f}, events={v41_168_ev/mib:.1f} [incl post_close_update={v41_168_pcu/mib:.1f}], "
          f"regime={v41_168_rg/mib:.1f})")
    print(f"Projected    168h V4.1(55p) With Legacy: {v41_tot_all/mib:7.1f} MiB "
          f"(v4_168h_trades={v41_168_glob_tr/mib:.1f} MiB + v4_168h_events={v41_168_glob_ev_est/mib:.1f} MiB) -> "
          f"{100.0 * v41_tot_all / (13 * 1024 * mib):.1f}% of 13 GiB disk")

    slot_bytes = 96
    per_sym_cap = 2048
    syms_24 = 24
    syms_64 = 64
    print("\n-- Zero-Alloc post_close_update Ring Sizing & t3.small (2048 MiB RAM) Budget --")
    print(
        f"  PostCloseSlot (#[repr(C)] Copy, f64): {slot_bytes} B/slot | "
        f"24 syms x {per_sym_cap} = {24*per_sym_cap*slot_bytes/mib:.2f} MiB | "
        f"64 syms x {per_sym_cap} = {64*per_sym_cap*slot_bytes/mib:.2f} MiB"
    )
    print(f"  Estimated 168h total closed trades (55p): {v41_tr_cnt_168:,.0f} (~{v41_tr_cnt_168/168:.1f} trades/h across 55p)")
    print("  Host RAM Budget (t3.small Unlimited = 2048 MiB):")
    print("    - OS + systemd + journald           : ~250 MiB")
    print("    - vortex-alfa4-168h (Rust + Feeder) : ~80-110 MiB RSS (cgroup MemoryHigh=640M / Max=1024M)")
    print("    - vortex-alfa4-tg                   : ~35 MiB RSS     (cgroup MemoryHigh=96M / Max=128M)")
    print("    - vortex-alfa4-web (UNMODIFIED V4)  : ~950-1150 MiB RSS + 250-500 MiB tail spike -> OOM @ MemoryMax=300M (NO-GO)")
    print("    - vortex-alfa4-web (REFACTORED V4.1): ~50-75 MiB RSS  (stream tail + interned slots) -> SAFE (GO)")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Offline deterministic forensic audit on VORTEX-ALFA-4 snapshot."
    )
    parser.add_argument(
        "--snapshot-dir",
        type=pathlib.Path,
        default=pathlib.Path("data_local/audit_v4_14h"),
        help="Path to downloaded snapshot directory",
    )
    args = parser.parse_args()
    data = load_snapshot(args.snapshot_dir)
    mkt = build_causal_market_index(data)
    section_1_integrity(data)
    section_2_markouts(data)
    section_3_bell_tp(data)
    section_4_m3_audit(data)
    section_5_anti_liq(data, mkt)
    section_6_deadlock_and_quarantine(data, mkt)
    section_7_capacity(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
