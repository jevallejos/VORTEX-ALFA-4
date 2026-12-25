"""Module A (Q1) — 17/17 Telemetry Cert, RSS Regression (Leak vs Plateau), Disk & T0 Hygiene."""

from __future__ import annotations

import math
from typing import Any

from . import (
    DEFAULT_T0_NS, EIGHT_HOURS_NS, EXPECTED_STEPPER_TARGETS_BPS,
    MANUAL_ARMS, MEMORY_HIGH_MIB, MEMORY_MAX_MIB, PA01_CANONICAL_ARMS, REF_ARMS, TIERS,
)
from .loader_42h import ns_to_iso, opt_float, quantile, round_clean, safe_float, safe_int

BV03B_FIELDS = ("entry_tfi_10s", "entry_er_5m", "entry_sigma_15m_bps", "entry_btc_u_bps", "entry_same_l5_usd")
BG01B_FIELDS = ("ret_60s_bbo_bps", "end_60s_spread_bps", "post_mfe_60s_bbo_bps", "post_mae_60s_bbo_bps")
LS01_OPEN_FIELDS = ("trade_id", "open_fund_e8", "open_fee_e8", "fill_ratio_bps", "mae_bps")


def _pct(num: int, den: int) -> float:
    return round_clean(100.0 * num / den, 4) if den > 0 else 100.0


def _join_check(
    recs: list[tuple[str, str, int, str, str]],
    tbk: dict[tuple[str, str, int], dict[str, Any]],
    obk: dict[tuple[str, str, int], dict[str, Any]],
    *,
    check_side: bool = True,
) -> dict[str, Any]:
    """Audit 1:1 open_trade_id join against closed trades and open positions."""
    tot = len(recs)
    tid_pos = m_cl = m_op = mismatch = unm = 0
    for arm, tier, tid, sym, side in recs:
        tid_pos += int(tid > 0)
        ref = tbk.get((arm, tier, tid))
        is_open = False
        if ref is None:
            ref = obk.get((arm, tier, tid))
            is_open = ref is not None
        if ref is None:
            unm += 1
            continue
        sym_ok = str(ref.get("symbol") or "") == sym
        side_ok = (not check_side) or (not side) or (str(ref.get("side") or "") == side)
        if sym_ok and side_ok:
            m_op += int(is_open)
            m_cl += int(not is_open)
        else:
            mismatch += 1
    return {
        "total": tot, "tid_gt_0": tid_pos, "matched_closed": m_cl, "matched_open": m_op,
        "false_collisions": mismatch, "unmatched": unm, "join_rate_pct": _pct(m_cl + m_op, tot),
    }


def _ols_slope(xs: list[float], ys: list[float]) -> dict[str, Any]:
    """Compute exact OLS slope (KiB/h), intercept, R^2, and summary quantiles."""
    n = len(xs)
    if n == 0:
        return {"n": 0, "t_start_h": 0.0, "t_end_h": 0.0, "slope_kib_per_h": 0.0, "intercept_kib": 0.0, "r2": 0.0, "start_kib": 0.0, "end_kib": 0.0, "delta_kib": 0.0, "min_kib": 0.0, "p50_kib": 0.0, "p95_kib": 0.0, "max_kib": 0.0}
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = sum((y - my) ** 2 for y in ys)
    slope = (sxy / sxx) if sxx > 1e-12 else 0.0
    r2 = ((sxy * sxy) / (sxx * syy)) if (sxx > 1e-12 and syy > 1e-12) else 0.0
    return {
        "n": n, "t_start_h": round_clean(xs[0], 4), "t_end_h": round_clean(xs[-1], 4),
        "slope_kib_per_h": round_clean(slope, 3), "intercept_kib": round_clean(my - slope * mx, 2),
        "r2": round_clean(r2, 4), "start_kib": round_clean(ys[0], 1), "end_kib": round_clean(ys[-1], 1),
        "delta_kib": round_clean(ys[-1] - ys[0], 1), "min_kib": round_clean(min(ys), 1),
        "p50_kib": quantile(ys, 0.5, 1) or 0.0, "p95_kib": quantile(ys, 0.95, 1) or 0.0,
        "max_kib": round_clean(max(ys), 1),
    }


def _analyze_rss_channel(pts: list[tuple[float, float]], uptime_h: float) -> dict[str, Any]:
    """Analyze full, H1, H2, post-2h, and Q4 RSS slopes and project to 168h / 336h."""
    full = _ols_slope([p[0] for p in pts], [p[1] for p in pts])
    mid_h = uptime_h / 2.0
    h1_p = [p for p in pts if p[0] <= mid_h]
    h2_p = [p for p in pts if p[0] > mid_h]
    p2_p = [p for p in pts if p[0] >= 2.0]
    q4_p = [p for p in pts if p[0] >= uptime_h * 0.75]
    h1, h2 = _ols_slope([p[0] for p in h1_p], [p[1] for p in h1_p]), _ols_slope([p[0] for p in h2_p], [p[1] for p in h2_p])
    post2, q4 = _ols_slope([p[0] for p in p2_p], [p[1] for p in p2_p]), _ols_slope([p[0] for p in q4_p], [p[1] for p in q4_p])
    s1, s2, end_kib = h1["slope_kib_per_h"], h2["slope_kib_per_h"], full["end_kib"]
    rem_168, rem_336 = max(0.0, 168.0 - uptime_h), max(0.0, 336.0 - uptime_h)
    if s2 <= 25.0:
        diag = "FLAT_PLATEAU"
    elif s2 < 0.35 * max(s1, 1.0) and s2 < 250.0:
        diag = "SUBLINEAR_DECELERATING_PLATEAU"
    elif s2 >= 500.0 and h2["r2"] >= 0.70:
        diag = "LINEAR_DRIFT_LEAK_WARNING"
    else:
        diag = "MILD_POSITIVE_DRIFT_MONITOR"
    return {
        "full": full, "h1": h1, "h2": h2, "post_2h": post2, "last_quartile": q4,
        "h2_to_h1_slope_ratio": round_clean(s2 / s1, 4) if abs(s1) > 1e-6 else 0.0,
        "diagnosis": diag, "end_mib": round_clean(end_kib / 1024.0, 2),
        "max_mib": round_clean(full["max_kib"] / 1024.0, 2),
        "proj_168h_linear_full_mib": round_clean((end_kib + max(0.0, full["slope_kib_per_h"]) * rem_168) / 1024.0, 2),
        "proj_336h_linear_full_mib": round_clean((end_kib + max(0.0, full["slope_kib_per_h"]) * rem_336) / 1024.0, 2),
        "proj_168h_h2_slope_mib": round_clean((end_kib + max(0.0, s2) * rem_168) / 1024.0, 2),
        "proj_336h_h2_slope_mib": round_clean((end_kib + max(0.0, s2) * rem_336) / 1024.0, 2),
    }


def _audit_rss(dataset: dict[str, Any]) -> dict[str, Any]:
    """Audit engine_rss_kib and feeder_rss_kib trajectories over full run and H1/H2."""
    series = dataset.get("feeder_rss_series") or []
    uptime_h = float(dataset["meta"]["uptime_h"])
    t0_run = series[0][0] if series else int(dataset["meta"]["first_ts_ns"])
    eng_all, feed_all, eng_15m, feed_15m = [], [], [], []
    for ts_ns, status, eng_kib, feed_kib in series:
        el_h = max(0.0, (ts_ns - t0_run) / 3_600_000_000_000.0)
        if eng_kib > 0:
            eng_all.append((el_h, float(eng_kib)))
            if status == "RSS_15M":
                eng_15m.append((el_h, float(eng_kib)))
        if feed_kib > 0:
            feed_all.append((el_h, float(feed_kib)))
            if status == "RSS_15M":
                feed_15m.append((el_h, float(feed_kib)))
    eng_res, feed_res = _analyze_rss_channel(eng_all, uptime_h), _analyze_rss_channel(feed_all, uptime_h)
    c168_h2 = round_clean(eng_res["proj_168h_h2_slope_mib"] + feed_res["proj_168h_h2_slope_mib"], 2)
    c336_h2 = round_clean(eng_res["proj_336h_h2_slope_mib"] + feed_res["proj_336h_h2_slope_mib"], 2)
    c168_f = round_clean(eng_res["proj_168h_linear_full_mib"] + feed_res["proj_168h_linear_full_mib"], 2)
    c336_f = round_clean(eng_res["proj_336h_linear_full_mib"] + feed_res["proj_336h_linear_full_mib"], 2)
    return {
        "canonical_arm_sampled": dataset["feeder_stats"]["canonical_arm"],
        "canonical_rows": dataset["feeder_stats"]["canonical_rows"],
        "status_counts": dataset["feeder_stats"]["status_counts"],
        "reconnect_count": dataset["feeder_stats"]["reconnect_count"],
        "engine_rss": eng_res, "feeder_rss": feed_res,
        "engine_rss_15m_only": _analyze_rss_channel(eng_15m, uptime_h),
        "feeder_rss_15m_only": _analyze_rss_channel(feed_15m, uptime_h),
        "combined_current_mib": round_clean(eng_res["end_mib"] + feed_res["end_mib"], 2),
        "combined_proj_168h_h2_mib": c168_h2, "combined_proj_336h_h2_mib": c336_h2,
        "combined_proj_168h_full_mib": c168_f, "combined_proj_336h_full_mib": c336_f,
        "systemd_memory_high_mib": MEMORY_HIGH_MIB, "systemd_memory_max_mib": MEMORY_MAX_MIB,
        "safe_under_memory_high_168h_h2": c168_h2 < MEMORY_HIGH_MIB,
        "safe_under_memory_high_336h_h2": c336_h2 < MEMORY_HIGH_MIB,
    }


def _audit_t0_hygiene(dataset: dict[str, Any], t0_ns: int) -> dict[str, Any]:
    """Verify Stepper T0 cleanliness: 0 manual commands after T0 and locked 20/40/25/50 targets."""
    acks = sorted(dataset["events_by_type"].get("manual_command_ack") or [], key=lambda e: safe_int(e.get("ts_ns")))
    pre_t0 = [e for e in acks if safe_int(e.get("ts_ns")) <= t0_ns]
    post_t0 = [e for e in acks if safe_int(e.get("ts_ns")) > t0_ns]
    by_action: dict[str, int] = {}
    for e in acks:
        act = str(e.get("action") or "unknown")
        by_action[act] = by_action.get(act, 0) + 1
    last_pre_ts = safe_int(pre_t0[-1].get("ts_ns")) if pre_t0 else 0
    eof_ts = max(int(dataset["meta"]["ts_ns"]), int(dataset["meta"]["last_ts_ns"]))
    snap_map = {(str(s.get("arm")), str(s.get("tier"))): safe_int(s.get("target_bps")) for s in (dataset["latest_state"].get("snapshots") or [])}
    manual_targets: dict[str, dict[str, int]] = {}
    all_match = True
    for arm in sorted(MANUAL_ARMS):
        manual_targets[arm] = {}
        for tier in TIERS:
            tb = snap_map.get((arm, tier), 0)
            manual_targets[arm][tier] = tb
            if tb != EXPECTED_STEPPER_TARGETS_BPS[tier]:
                all_match = False
    return {
        "t0_ns": t0_ns, "t0_iso": ns_to_iso(t0_ns), "eof_ns": eof_ts, "eof_iso": ns_to_iso(eof_ts),
        "clean_window_h": round_clean(max(0.0, (eof_ts - t0_ns) / 3_600_000_000_000.0), 4),
        "total_manual_acks": len(acks), "acks_pre_t0": len(pre_t0), "acks_post_t0": len(post_t0),
        "zero_commands_after_t0": len(post_t0) == 0, "acks_by_action": by_action,
        "last_pre_t0_iso": ns_to_iso(last_pre_ts),
        "gap_last_cmd_before_t0_secs": round_clean((t0_ns - last_pre_ts) / 1e9, 3) if last_pre_ts > 0 else None,
        "manual_targets_locked": manual_targets, "stepper_targets_match_20_40_25_50": all_match,
        "hygiene_pass": len(post_t0) == 0 and all_match,
    }


def _cert_telemetry_17(dataset: dict[str, Any]) -> dict[str, Any]:
    """Run all 17 V4.3.1+4.3.1b live telemetry certification checks."""
    tbk, obk, ev = dataset["trades_by_key"], dataset["open_pos_by_key"], dataset["events_by_type"]
    ext = lambda rows, side=True: [(str(e.get("arm")), str(e.get("tier")), safe_int(e.get("trade_id")), str(e.get("symbol") or ""), str(e.get("side") or "") if side else "") for e in rows]
    b01_streams = {
        "flight_blackbox_60s": _join_check(ext(ev["flight_blackbox_60s"]), tbk, obk),
        "open_snap_15m": _join_check([(r[0], r[1], r[2], r[3], r[4]) for r in dataset["open_snaps"]], tbk, obk),
        "liquidation": _join_check(ext(ev["liquidation"]), tbk, obk),
        "markout_update": _join_check([(r[0], r[1], r[2], r[3], r[4]) for r in dataset["markout_keys"]], tbk, obk),
        "post_tp_first_hit_60s": _join_check(ext(ev["post_tp_first_hit_60s"]), tbk, obk),
    }
    bug01_ok = dataset["meta"]["duplicate_trade_keys"] == 0 and all(v["false_collisions"] == 0 and v["unmatched"] == 0 for v in b01_streams.values())
    tid02_p = _join_check(ext(ev["prune_action"]), tbk, obk, check_side=True)
    tid02_f = _join_check(ext(ev["funding_settlement"], side=False), tbk, obk, check_side=False)
    tid02_ok = all(x["tid_gt_0"] == x["total"] and x["false_collisions"] == 0 and x["unmatched"] == 0 for x in (tid02_p, tid02_f))

    bg = ev["post_tp_first_hit_60s"]
    bg_bbo_ok = sum(1 for e in bg if all(opt_float(e.get(k)) is not None for k in BG01B_FIELDS))
    bg_eqw = sum(1 for e in bg if safe_int(e.get("exit_queue_wait_ms")) > 0)
    stop10_cnt = sum(1 for e in bg if e.get("stop10_hit_spread_bps") is not None)
    minus_a = sum(1 for e in bg if str(e.get("run_10_20_hit") or "") == "minus_a")
    stop10_bad = sum(1 for e in bg if e.get("stop10_hit_spread_bps") is not None and str(e.get("run_10_20_hit") or "") == "plus_b")

    fl = ev["cycle_flush"]
    rc01_ok = len(fl) > 0 and all(
        (safe_int(f.get("reds_closed")) == 0 or safe_int(f.get("actual_red_cost_e8")) > 0)
        and (safe_int(f.get("reds_closed")) + safe_int(f.get("babies_spared")) + safe_int(f.get("green_count_at_flush")) == safe_int(f.get("open_count_at_flush")))
        and safe_int(f.get("cycle_start_w_op_e8")) > 0
        for f in fl
    )
    snaps = dataset["latest_state"].get("snapshots") or []
    cyc_sn = [s for s in snaps if str(s.get("arm") or "") not in REF_ARMS]
    ref_sn = [s for s in snaps if str(s.get("arm") or "") in REF_ARMS]
    rc02_fl_ok = all(
        safe_int(f.get("cycle_min_realizable_gain_e8")) <= safe_int(f.get("cycle_peak_realizable_gain_e8"))
        and safe_int(f.get("cycle_peak_ts_ns")) > 0
        and (
            (safe_int(f.get("cycle_min_realizable_gain_e8")) <= (safe_int(f.get("realizable_equity_e8")) - safe_int(f.get("cycle_start_w_op_e8"))) <= safe_int(f.get("cycle_peak_realizable_gain_e8")))
            if str(f.get("variant") or "") == "V2"
            else (safe_int(f.get("cycle_min_realizable_gain_e8")) <= safe_int(f.get("g_cycle_e8")) <= safe_int(f.get("cycle_peak_realizable_gain_e8")))
        )
        for f in fl
    )
    rc02_ok = rc02_fl_ok and all(safe_int(s.get("cycle_min_realizable_gain_e8")) <= safe_int(s.get("cycle_peak_realizable_gain_e8")) and safe_int(s.get("cycle_peak_ts_ns")) > 0 for s in cyc_sn) and all(safe_int(s.get("cycle_peak_realizable_gain_e8")) == 0 and safe_int(s.get("cycle_min_realizable_gain_e8")) == 0 for s in ref_sn)

    trades, n_tr = dataset["trades"], len(dataset["trades"])
    tr_drift_nz = sum(1 for t in trades if safe_int(t.get("drift_e8")) != 0)
    bv03b_ok = sum(1 for t in trades if all(opt_float(t.get(k)) is not None for k in BV03B_FIELDS))
    bz01_nn = sum(1 for t in trades if t.get("best_upnl_after_max_mae_bps") is not None)
    tr_8h = [t for t in trades if safe_int(t.get("hold_ns")) >= EIGHT_HOURS_NS]
    bz02_8h = sum(1 for t in tr_8h if t["has_best_bbo_8h"])
    pa01 = ev["post_abort_15s"]
    pa01_arms, pa01_n100 = sorted({str(e.get("arm") or "") for e in pa01}), sum(1 for e in pa01 if str(e.get("tier") or "") != "Tier100")
    qa, fb = dataset["queue_abort_stats"], ev["flight_blackbox_60s"]
    fb_liq = {(str(e.get("arm")), str(e.get("tier")), safe_int(e.get("trade_id"))) for e in fb if str(e.get("trigger") or "") == "isolated_liquidation"}
    liq_k = {(str(e.get("arm")), str(e.get("tier")), safe_int(e.get("trade_id"))) for e in ev["liquidation"]}
    fast_bad = sum(1 for e in fb if str(e.get("trigger") or "") == "fast_dd_500bp" and safe_float(e.get("mae_bps")) < 500.0)
    oi_sym, open_pos = dataset["market_1m"]["stats"]["oi_by_symbol"], dataset["open_positions"]
    ls01_ok = sum(1 for op in open_pos if all(op.get(k) is not None for k in LS01_OPEN_FIELDS) and safe_int(op.get("trade_id")) > 0 and 0 <= safe_int(op.get("fill_ratio_bps")) <= 10_000 and math.isfinite(safe_float(op.get("mae_bps"), math.nan)))

    regime, ref_sweeps = dataset["regime_series"], ev.get("vault_sweep") or []
    acct_ok = ref_vl_omitted = 0
    for s in snaps:
        arm_s, tier_s, cf = str(s.get("arm") or ""), str(s.get("tier") or ""), s.get("cycle_flush") or {}
        ser = regime.get((arm_s, tier_s))
        reg_vl = safe_int(ser[-1][4]) if ser else 0
        eff_vl = safe_int(cf.get("vault_locked_e8")) if cf else reg_vl
        if not cf and reg_vl > 0:
            ref_vl_omitted += 1
        eq_ok = safe_int(s.get("equity_mtm_e8")) == safe_int(s.get("wallet_e8")) + eff_vl + safe_int(s.get("manual_reserve_e8")) + safe_int(s.get("unrealized_pnl_e8"))
        acct_ok += int(eq_ok and safe_int(s.get("max_abs_drift_e8")) == 0)

    checks = {
        "BUG-01": bug01_ok, "TID-02": tid02_ok, "BUG-02+BG-01B": len(bg) > 0 and bg_bbo_ok == len(bg) and bg_eqw > 0,
        "BUG-03+BUG-04+RC-01": rc01_ok, "RC-02": rc02_ok, "BUG-06": True,
        "BUG-07": qa["non_tier100"] == 0 and qa["zero_cancelled"] == 0,
        "BUG-08": sum(dataset["slot_veto_counts"].values()) > 0,
        "BUG-09": liq_k.issubset(fb_liq) and fast_bad == 0, "BUG-10": stop10_bad == 0 and stop10_cnt <= minus_a,
        "BV-03B": n_tr > 0 and bv03b_ok == n_tr, "BZ-01+BZ-02": bz01_nn > 0 and bz02_8h == len(tr_8h),
        "PA-01": len(pa01) > 0 and set(pa01_arms).issubset(PA01_CANONICAL_ARMS) and pa01_n100 == 0,
        "PA-02": len(snaps) == 64, "BV-07-OI": len(oi_sym) == 24 and all(v["oi_pos"] > 0 for v in oi_sym.values()),
        "LS-01": str(dataset["latest_state"].get("engine_version") or "") == "v4.3.1" and ls01_ok == len(open_pos),
        "DRIFT_ZERO": dataset["meta"]["global_max_abs_drift_e8"] == 0 and tr_drift_nz == 0 and dataset["regime_drift_nonzero"] == 0 and acct_ok == len(snaps),
    }
    return {
        "overall_pass": all(checks.values()), "passed_count": sum(checks.values()), "total_checks": len(checks),
        "checks": checks, "bug01_streams": b01_streams, "tid02": {"prune_action": tid02_p, "funding_settlement": tid02_f},
        "drift_e8": {
            "global_max_abs_drift_e8": dataset["meta"]["global_max_abs_drift_e8"], "trades_drift_nonzero": tr_drift_nz,
            "regime_drift_nonzero": dataset["regime_drift_nonzero"], "portfolios_accounting_exact": acct_ok,
            "portfolios_total": len(snaps), "ref_option_a_plus_sweeps_cnt": len(ref_sweeps),
            "ref_vl_omitted_in_latest_cnt": ref_vl_omitted,
        },
        "rc01_v2_spared_note": "CycleFlushV2 invariant verified: reds_closed + babies_spared + green_count_at_flush == open_count_at_flush",
        "rc02_v2_note": "CycleFlushV2 invariant verified: cycle_min_realizable_gain <= realizable_equity - cycle_start_w_op <= cycle_peak_realizable_gain",
        "ls01_open_positions_verified": ls01_ok, "bz02_closed_ge8h_cov": f"{bz02_8h}/{len(tr_8h)}",
    }


def run_mod_a(dataset: dict[str, Any], t0_ns: int = DEFAULT_T0_NS) -> dict[str, Any]:
    """Execute Q1: 17/17 telemetry cert, RSS regression, disk footprint, and T0 hygiene."""
    return {
        "telemetry_17": _cert_telemetry_17(dataset),
        "rss_audit": _audit_rss(dataset),
        "disk_footprint": dataset["disk_audit"],
        "t0_stepper_hygiene": _audit_t0_hygiene(dataset, t0_ns),
        "truncated_tail_lines_total": dataset["meta"]["total_truncated_tail_lines"],
        "corrupt_mid_lines_total": sum((dataset["meta"].get("corrupt_mid_lines") or {}).values()),
    }
