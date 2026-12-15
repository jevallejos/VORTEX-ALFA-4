"""Subagent D: Chassis 3A invariants, exact integer E8 reconciliation, and TradeTrajectory5."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from .loader import (
    ARMS_ORDER, ARM_VAULT_DIRS, M_CUM_LIVE, MarketIndex, TIERS_ORDER, TIER_CAPITAL_E8,
    e8_to_usd, iter_arm_jsonl, load_latest_state, load_market_1m, merge_stats, quantile_sorted,
)

THIRTY_MIN_NS: int = 1_800_000_000_000
EXPECTED_MARKET_SYMBOLS: int = 24
WEEK_HOURS: float = 168.0
BYTES_PER_MIB: float = float(1024 * 1024)
ARM_FAMILIES: tuple[str, ...] = ("M1", "M3", "M4")
TRAJ_TS_FIELDS: tuple[str, ...] = ("first_be_touch_ts_ns", "reached_non_stub_ts_ns", "last_fill_ts_ns", "tp_placed_ts_ns")
LOG_FILES: tuple[str, ...] = ("regime_1m.jsonl", "events.jsonl", "trades.jsonl", "open_snap_15m.jsonl")
E8_TRADE_FIELDS: tuple[str, ...] = ("gross_e8", "fee_in_e8", "fee_out_e8", "funding_e8", "net_e8")


def _q10_50_90(vals: list[float]) -> dict[str, float | None]:
    s = sorted(vals)
    return {"p10": quantile_sorted(s, 0.1), "p50": quantile_sorted(s, 0.5), "p90": quantile_sorted(s, 0.9)}


def _rate(cnt: int, total: int) -> float:
    return (cnt / float(total)) if total else 0.0


class _TrajBucket:
    """Accumulator for TradeTrajectory5 metrics across a trade slice."""

    def __init__(self) -> None:
        self.n = self.stubs = self.non_stubs = 0
        self.mfe: list[float] = []
        self.mae: list[float] = []
        self.be_s: list[float] = []
        self.u30: list[float] = []
        self.fr30: list[float] = []
        self.rns_s: list[float] = []
        self.rns_del_s: list[float] = []

    def add(self, tr: dict[str, Any]) -> None:
        """Record one closed trade into trajectory accumulators."""
        self.n += 1
        self.mfe.append(float(tr["mfe_bps"]))
        self.mae.append(float(tr["mae_bps"]))
        ff = int(tr["first_fill_ts_ns"])
        if tr.get("first_be_touch_ts_ns") is not None:
            self.be_s.append((int(tr["first_be_touch_ts_ns"]) - ff) / 1e9)
        if tr.get("upnl_at_30m_bps") is not None:
            self.u30.append(float(tr["upnl_at_30m_bps"]))
        if tr.get("fr_at_30m_bps") is not None:
            self.fr30.append(float(tr["fr_at_30m_bps"]))
        is_stub = bool(tr["is_stub_fill"])
        self.stubs += int(is_stub)
        rns = tr.get("reached_non_stub_ts_ns")
        if (not is_stub) and (rns is not None):
            self.non_stubs += 1
            dt = (int(rns) - ff) / 1e9
            self.rns_s.append(dt)
            if int(rns) > ff:
                self.rns_del_s.append(dt)

    def summarize(self) -> dict[str, Any]:
        """Compute summary counts, rates, and quantiles for this trade slice."""
        be, rns, d_rns = sorted(self.be_s), sorted(self.rns_s), sorted(self.rns_del_s)
        return {
            "closed_trades": self.n, "mfe_bps": _q10_50_90(self.mfe), "mae_bps": _q10_50_90(self.mae),
            "first_be_touch": {"count": len(be), "rate": _rate(len(be), self.n), "median_secs_from_first_fill": quantile_sorted(be, 0.5)},
            "upnl_at_30m_bps": {"count": len(self.u30), "rate": _rate(len(self.u30), self.n), **_q10_50_90(self.u30)},
            "fr_at_30m_bps": {"count": len(self.fr30), "rate": _rate(len(self.fr30), self.n), **_q10_50_90(self.fr30)},
            "stub_fill": {"count": self.stubs, "rate": _rate(self.stubs, self.n)},
            "reached_non_stub": {
                "count": self.non_stubs, "rate": _rate(self.non_stubs, self.n), "median_secs_from_first_fill": quantile_sorted(rns, 0.5),
                "delayed_transition_count": len(d_rns), "delayed_transition_rate": _rate(len(d_rns), self.n),
                "delayed_median_secs_from_first_fill": quantile_sorted(d_rns, 0.5),
            },
        }


def _check_market_invariants(market: MarketIndex) -> dict[str, Any]:
    """Verify 100% mid_e8 coverage across 24 symbols and 1..N pulse_seq continuity."""
    n = len(market.pulses)
    expected_seqs = list(range(1, n + 1))
    seq_gaps = sum(1 for i, p in enumerate(market.pulses, start=1) if int(p["pulse_seq"]) != i)
    bad_sym_cnt = sum(1 for p in market.pulses if int(p["symbol_count"]) != EXPECTED_MARKET_SYMBOLS)
    sym_seq_mis = sum(1 for bars in market.by_symbol.values() if [int(b.pulse_seq) for b in bars] != expected_seqs)
    valid_mid = sum(1 for bars in market.by_symbol.values() for b in bars if int(b.mid_e8) > 0)
    bad_mid = sum(1 for bars in market.by_symbol.values() for b in bars if int(b.mid_e8) <= 0)
    slots = n * EXPECTED_MARKET_SYMBOLS
    passed = (
        n > 0 and seq_gaps == 0 and bad_sym_cnt == 0 and len(market.by_symbol) == EXPECTED_MARKET_SYMBOLS
        and sym_seq_mis == 0 and bad_mid == 0 and valid_mid == slots
    )
    return {
        "pulse_count": n, "seq_gaps": seq_gaps, "distinct_symbols": len(market.by_symbol),
        "expected_symbols": EXPECTED_MARKET_SYMBOLS, "bad_pulse_symbol_count_rows": bad_sym_cnt,
        "symbol_seq_mismatches": sym_seq_mis, "expected_slots": slots, "valid_mid_slots": valid_mid,
        "bad_mid_slots": bad_mid, "coverage_pct": (100.0 * valid_mid / slots) if slots else 0.0, "passed": passed,
    }


def _disk_footprint(snapshot_dir: Path, duration_hours: float) -> dict[str, Any]:
    """Compute disk bytes, MB, MB/h, and 168h projections across file categories."""
    cat_bytes: dict[str, int] = {
        "market_1m.jsonl": (snapshot_dir / "market_1m.jsonl").stat().st_size,
        "latest_state.json": (snapshot_dir / "latest_state.json").stat().st_size,
        **{fn: sum((snapshot_dir / ARM_VAULT_DIRS[a] / fn).stat().st_size for a in ARMS_ORDER) for fn in LOG_FILES},
    }

    def fmt(nb: int) -> dict[str, Any]:
        mb = nb / BYTES_PER_MIB
        mb_hr = mb / duration_hours if duration_hours > 0.0 else 0.0
        p168 = mb_hr * WEEK_HOURS
        return {"bytes": int(nb), "mb": mb, "mb_per_hour": mb_hr, "projected_168h_mb": p168, "projected_168h_gb": p168 / 1024.0}

    cats = {k: fmt(v) for k, v in cat_bytes.items()}
    cats["total"] = fmt(sum(cat_bytes.values()))
    return {"duration_hours": duration_hours, "categories": cats}


def _scan_regime(snapshot_dir: Path, arm: str, parser_stats: dict[str, int]) -> tuple[dict[str, Any], dict[int, dict[str, int]]]:
    """Stream regime_1m.jsonl for one arm and collect pulse UPNL map and drift checks."""
    upnl_by_seq: dict[int, dict[str, int]] = {}
    rep_drift, eq_diff = dict.fromkeys(TIERS_ORDER, 0), dict.fromkeys(TIERS_ORDER, 0)
    pulses = seq_gaps = sym_occ = 0
    last_seq, last_tiers, st = None, {}, {}
    for idx, row in enumerate(iter_arm_jsonl(snapshot_dir, arm, "regime_1m.jsonl", st), start=1):
        pulses += 1
        sym_occ += int("symbols" in row)
        seq = int(row["pulse_seq"])
        seq_gaps += int(seq != idx)
        t_upnl, t_map = {}, {}
        for tr in row["tiers"]:
            tier, upnl_i = str(tr["tier"]), int(tr["upnl_e8"])
            t_map[tier], t_upnl[tier] = tr, upnl_i
            rep_drift[tier] = max(rep_drift[tier], abs(int(tr["max_abs_drift_e8"])))
            eq_diff[tier] = max(eq_diff[tier], abs(int(tr["equity_mtm_e8"]) - (int(tr["wallet_e8"]) + upnl_i)))
        upnl_by_seq[seq], last_seq, last_tiers = t_upnl, seq, t_map
    merge_stats(parser_stats, st)
    return {
        "pulses": pulses, "seq_gaps": seq_gaps, "symbols_field_occurrences": sym_occ, "last_pulse_seq": last_seq,
        "last_tiers": last_tiers, "reported_max_abs_drift_e8": rep_drift, "equity_identity_max_abs_diff_e8": eq_diff,
    }, upnl_by_seq


def _scan_open_snap(snapshot_dir: Path, arm: str, upnl_by_seq: dict[int, dict[str, int]], parser_stats: dict[str, int]) -> dict[str, Any]:
    """Stream open_snap_15m.jsonl and reconcile per-tier UPNL sums against regime_1m."""
    snaps = pos_cnt = baby_cnt = tier_chk = mis = mis_pulses = unk_tiers = max_d = 0
    st: dict[str, int] = {}
    for row in iter_arm_jsonl(snapshot_dir, arm, "open_snap_15m.jsonl", st):
        snaps += 1
        reg_upnl = upnl_by_seq.get(int(row["pulse_seq"]))
        sum_tier = dict.fromkeys(TIERS_ORDER, 0)
        for pos in row.get("positions", []):
            pos_cnt += 1
            baby_cnt += int(bool(pos["is_baby"]))
            tier = str(pos["tier"])
            if tier in sum_tier:
                sum_tier[tier] += int(pos["upnl_e8"])
            else:
                unk_tiers, mis = unk_tiers + 1, mis + 1
        if reg_upnl is None:
            mis_pulses, mis = mis_pulses + 1, mis + len(TIERS_ORDER)
            continue
        for tier in TIERS_ORDER:
            tier_chk += 1
            diff = abs(sum_tier[tier] - reg_upnl[tier])
            mis, max_d = mis + int(diff != 0), max(max_d, diff)
    merge_stats(parser_stats, st)
    return {
        "snapshots": snaps, "position_rows": pos_cnt, "baby_count": baby_cnt, "tier_checks": tier_chk,
        "mismatches": mis, "missing_regime_pulses": mis_pulses, "unknown_tier_positions": unk_tiers, "max_abs_upnl_diff_e8": max_d,
    }


def _scan_trades(
    snapshot_dir: Path, arm: str, parser_stats: dict[str, int],
    t_all: _TrajBucket, t_fam: dict[str, _TrajBucket], t_reason: dict[str, _TrajBucket],
) -> tuple[dict[str, dict[str, int]], Counter[str]]:
    """Stream trades.jsonl for E8 identity checks, post-close invariants, and trajectories."""
    keys = ("count", *E8_TRADE_FIELDS, "id_max_diff_e8", "rep_max_drift_e8")
    by_tier = {t: dict.fromkeys(keys, 0) for t in TIERS_ORDER}
    pc_viol: Counter[str] = Counter()
    fam, st = arm[:2], {}
    for tr in iter_arm_jsonl(snapshot_dir, arm, "trades.jsonl", st):
        agg = by_tier.setdefault(str(tr["tier"]), dict.fromkeys(keys, 0))
        agg["count"] += 1
        for fld in E8_TRADE_FIELDS:
            agg[fld] += int(tr[fld])
        g, fi, fo, fu, net = (int(tr[f]) for f in E8_TRADE_FIELDS)
        agg["id_max_diff_e8"] = max(agg["id_max_diff_e8"], abs(g - fi - fo - fu - net))
        agg["rep_max_drift_e8"] = max(agg["rep_max_drift_e8"], abs(int(tr["drift_e8"])))
        close_ns, hold_ns = int(tr["close_ts_ns"]), int(tr["hold_ns"])
        for fld in TRAJ_TS_FIELDS:
            if tr.get(fld) is not None and int(tr[fld]) > close_ns:
                pc_viol[f"{fld}_gt_close"] += 1
        for fld in ("upnl_at_30m_bps", "fr_at_30m_bps"):
            if hold_ns < THIRTY_MIN_NS and tr.get(fld) is not None:
                pc_viol[f"{fld}_populated_lt_30m"] += 1
        t_all.add(tr)
        t_fam[fam].add(tr)
        t_reason[str(tr["exit_reason"])].add(tr)
    merge_stats(parser_stats, st)
    return by_tier, pc_viol


def _scan_events(snapshot_dir: Path, arm: str, parser_stats: dict[str, int]) -> dict[str, Any]:
    """Stream events.jsonl for post_close and echo_zero invariant checks."""
    ev_cnt, qa_reasons, ez_reasons = Counter(), Counter(), Counter()
    pc_cnt, st = 0, {}
    for ev in iter_arm_jsonl(snapshot_dir, arm, "events.jsonl", st):
        et = str(ev.get("event_type", ""))
        ev_cnt[et] += 1
        pc_cnt += int("post_close" in et)
        if et == "queue_abort":
            reason = str(ev.get("reason", ""))
            qa_reasons[reason] += 1
            if int(ev.get("cancelled_orders", 0)) == 0:
                ez_reasons[reason] += 1
    merge_stats(parser_stats, st)
    return {"event_counts": ev_cnt, "post_close_events": pc_cnt, "queue_abort_by_reason": qa_reasons, "echo_zero_by_reason": ez_reasons}


def _reconcile_portfolios(latest_state: dict[str, Any], arm_scans: dict[str, dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Verify exact int E8 identities across snapshots, open_positions, trades, and regime_1m."""
    snaps = {(str(s["arm"]), str(s["tier"])): s for s in latest_state.get("snapshots", [])}
    open_upnl, open_cnt = defaultdict(int), defaultdict(int)
    for pos in latest_state.get("open_positions", []):
        k = (str(pos["arm"]), str(pos["tier"]))
        open_upnl[k] += int(pos["upnl_e8"])
        open_cnt[k] += 1

    rows, missing, max_drift = [], [], 0
    latest_seq = int(latest_state["pulse_seq"])
    for arm in ARMS_ORDER:
        reg, tr_tiers = arm_scans[arm]["regime"], arm_scans[arm]["trades_by_tier"]
        for tier in TIERS_ORDER:
            s = snaps.get((arm, tier))
            if s is None:
                missing.append(f"{arm}/{tier}")
                continue
            cap = TIER_CAPITAL_E8[tier]
            wal, eq, upnl = int(s["wallet_e8"]), int(s["equity_mtm_e8"]), int(s["unrealized_pnl_e8"])
            real, fees, fund = int(s["realized_net_e8"]), int(s["fees_e8"]), int(s["funding_e8"])
            s_drift, closed_n = abs(int(s["max_abs_drift_e8"])), int(s["trades_closed"])
            eq_d, wal_d = abs(eq - (wal + upnl)), abs(wal - (cap + real))
            upnl_d, slot_d = abs(upnl - open_upnl[(arm, tier)]), abs(int(s["active_slots"]) - open_cnt[(arm, tier)])
            rt = reg["last_tiers"].get(tier)
            last_d = max(
                abs((reg["last_pulse_seq"] or 0) - latest_seq), abs(int(rt["wallet_e8"]) - wal), abs(int(rt["equity_mtm_e8"]) - eq),
                abs(int(rt["upnl_e8"]) - upnl), abs(int(rt["trades_closed"]) - closed_n), abs(int(rt["max_abs_drift_e8"]) - s_drift),
            ) if rt else 1
            tr = tr_tiers[tier]
            tcnt_d, tid_d, trep_d = abs(closed_n - tr["count"]), tr["id_max_diff_e8"], tr["rep_max_drift_e8"]
            rrep_d, req_d = reg["reported_max_abs_drift_e8"][tier], reg["equity_identity_max_abs_diff_e8"][tier]
            p_drift = max(eq_d, wal_d, upnl_d, slot_d, last_d, tcnt_d, tid_d, trep_d, rrep_d, req_d, s_drift)
            max_drift = max(max_drift, p_drift)
            open_br, fee_br, fund_br = real - tr["net_e8"], fees - (tr["fee_in_e8"] + tr["fee_out_e8"]), fund - tr["funding_e8"]
            rows.append({
                "arm": arm, "tier": tier, "initial_capital_e8": cap, "wallet_e8": wal, "equity_mtm_e8": eq, "unrealized_pnl_e8": upnl,
                "realized_net_e8": real, "fees_e8": fees, "funding_e8": fund, "wallet_usd": e8_to_usd(wal), "equity_mtm_usd": e8_to_usd(eq),
                "trades_closed": closed_n, "open_positions_count": open_cnt[(arm, tier)], "closed_gross_e8": tr["gross_e8"],
                "closed_fee_in_e8": tr["fee_in_e8"], "closed_fee_out_e8": tr["fee_out_e8"], "closed_funding_e8": tr["funding_e8"],
                "closed_net_e8": tr["net_e8"], "open_bridge_e8": open_br, "fee_bridge_e8": fee_br, "funding_bridge_e8": fund_br,
                "partial_exit_bridge_e8": open_br + fee_br + fund_br, "equity_identity_diff_e8": eq_d, "wallet_identity_diff_e8": wal_d,
                "upnl_identity_diff_e8": upnl_d, "active_slots_diff": slot_d, "last_row_max_diff_e8": last_d, "trade_count_diff": tcnt_d,
                "trade_identity_max_abs_diff_e8": tid_d, "trade_reported_max_abs_drift_e8": trep_d, "regime_reported_max_abs_drift_e8": rrep_d,
                "regime_equity_identity_max_abs_diff_e8": req_d, "snapshot_reported_max_abs_drift_e8": s_drift, "portfolio_max_abs_drift_e8": p_drift,
            })
    rep_global = int(latest_state["global_max_abs_drift_e8"])
    passed = len(rows) == len(ARMS_ORDER) * len(TIERS_ORDER) and not missing and max_drift == 0 and rep_global == 0
    return rows, {"portfolios_checked": len(rows), "missing_portfolios": missing, "computed_max_abs_drift_e8": max_drift, "reported_global_max_abs_drift_e8": rep_global, "passed": passed}


def run(snapshot_dir: str | Path, market: MarketIndex | None = None, latest_state: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run Chassis 3A invariants, exact E8 reconciliation, and TradeTrajectory5 analysis."""
    root = Path(snapshot_dir)
    market = load_market_1m(root) if market is None else market
    latest_state = load_latest_state(root) if latest_state is None else latest_state
    parser_stats: dict[str, int] = {}
    merge_stats(parser_stats, market.stats)
    traj_all, traj_fam, traj_reason = _TrajBucket(), {f: _TrajBucket() for f in ARM_FAMILIES}, defaultdict(_TrajBucket)
    arm_scans: dict[str, dict[str, Any]] = {}
    reg_syms = reg_gaps = pc_events = snap_max_d = 0
    reg_pulses: dict[str, int] = {}
    snap_tot, trade_pc, ev_counts, qa_reasons, echo_zero = Counter(), Counter(), Counter(), Counter(), Counter()

    for arm in ARMS_ORDER:
        reg, upnl_by_seq = _scan_regime(root, arm, parser_stats)
        snap = _scan_open_snap(root, arm, upnl_by_seq, parser_stats)
        upnl_by_seq.clear()
        tr_tiers, pc_viol = _scan_trades(root, arm, parser_stats, traj_all, traj_fam, traj_reason)
        ev = _scan_events(root, arm, parser_stats)
        arm_scans[arm] = {"regime": reg, "open_snap": snap, "trades_by_tier": tr_tiers}
        reg_syms, reg_gaps, reg_pulses[arm] = reg_syms + reg["symbols_field_occurrences"], reg_gaps + reg["seq_gaps"], reg["pulses"]
        trade_pc.update(pc_viol)
        ev_counts.update(ev["event_counts"])
        qa_reasons.update(ev["queue_abort_by_reason"])
        echo_zero.update(ev["echo_zero_by_reason"])
        pc_events += ev["post_close_events"]
        for k in ("snapshots", "position_rows", "baby_count", "tier_checks", "mismatches"):
            snap_tot[k] += snap[k]
        snap_max_d = max(snap_max_d, snap["max_abs_upnl_diff_e8"])

    portfolios, e8_summary = _reconcile_portfolios(latest_state, arm_scans)
    mkt_check = _check_market_invariants(market)
    pc_total, ez_total = sum(trade_pc.values()) + pc_events, sum(echo_zero.values())
    snap_ok = snap_tot["mismatches"] == 0 and snap_max_d == 0
    failures = [msg for ok, msg in [
        (e8_summary["passed"], f"E8 reconciliation failed: computed={e8_summary['computed_max_abs_drift_e8']}, global={e8_summary['reported_global_max_abs_drift_e8']}"),
        (reg_syms == 0, f"regime_1m contains 'symbols' in {reg_syms} rows"),
        (pc_total == 0, f"post_close_update violations={pc_total}"),
        (ez_total == 0, f"echo_zero queue_abort events={ez_total}"),
        (mkt_check["passed"], "market_1m mid_e8 coverage or pulse_seq continuity failed"),
        (reg_gaps == 0, f"regime_1m pulse_seq gaps={reg_gaps}"),
        (snap_ok, f"open_snap_15m UPNL mismatch: mismatches={snap_tot['mismatches']}, max_diff={snap_max_d}"),
    ] if not ok]
    return {
        "tag": "[EMPIRICAL_REAL_4H]", "scar_lock": {"K": 0, "M_cum_live": M_CUM_LIVE},
        "passed": not failures, "status": "PASS" if not failures else "FAIL", "failures": failures,
        "e8_reconciliation": {**e8_summary, "portfolios": portfolios},
        "phase3a_invariants": {
            "regime_symbols_absent": {"occurrences": reg_syms, "passed": reg_syms == 0},
            "post_close_update": {"total_violations": pc_total, "trade_violations": dict(trade_pc), "post_close_events": pc_events, "passed": pc_total == 0},
            "echo_zero": {"echo_zero_count": ez_total, "echo_zero_by_reason": dict(echo_zero), "queue_abort_total": sum(qa_reasons.values()), "queue_abort_by_reason": dict(qa_reasons), "event_counts": dict(ev_counts), "passed": ez_total == 0},
            "market_mid_e8_coverage": mkt_check,
            "pulse_seq_continuity": {"market_pulses": mkt_check["pulse_count"], "market_seq_gaps": mkt_check["seq_gaps"], "regime_pulses_by_arm": reg_pulses, "regime_seq_gaps": reg_gaps, "total_seq_gaps": mkt_check["seq_gaps"] + reg_gaps, "passed": (mkt_check["seq_gaps"] + reg_gaps) == 0},
        },
        "disk_footprint": _disk_footprint(root, market.duration_hours),
        "open_snap_reconciliation": {
            "snapshots_checked": snap_tot["snapshots"], "position_rows": snap_tot["position_rows"],
            "is_baby_count": snap_tot["baby_count"], "is_baby_rate": _rate(snap_tot["baby_count"], snap_tot["position_rows"]),
            "tier_checks": snap_tot["tier_checks"], "mismatch_count": snap_tot["mismatches"],
            "max_abs_upnl_diff_e8": snap_max_d, "passed": snap_ok, "by_arm": {arm: arm_scans[arm]["open_snap"] for arm in ARMS_ORDER},
        },
        "trade_trajectory_5": {
            "overall": traj_all.summarize(),
            "by_arm_family": {fam: traj_fam[fam].summarize() for fam in ARM_FAMILIES},
            "by_exit_reason": {r: traj_reason[r].summarize() for r in sorted(traj_reason)},
        },
        "parser_stats": parser_stats,
    }
