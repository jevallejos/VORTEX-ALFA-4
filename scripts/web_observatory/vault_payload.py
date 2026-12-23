"""Audit payload assembly for V4.3 observatory vaults, causal diffs, and telemetry counters."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import (
    ARM_META, CAUSAL_DIFF_SPECS, CLASSIFICATION, M_CUM_V4, T_CRIT_V4,
    UNIVERSES, V4_ARMS, V4_DEFAULT_TIERS, V4_TIERS, compute_cycle_totals, format_tier_label, norm_tier_or_empty,
)
from .bg01_metrics import aggregate_bg01_1t
from .goal_metrics import compute_goal_100_to_150, fmt_utc
from .vault_arm_cache import _ArmVaultCache
from .vault_builders import _build_open_position, _build_portfolio_row
from .vault_history import (
    arm_badge_any, build_historical_diffs, canon_from_token,
    is_fortress_any, is_manual_any, is_target01_any, is_target_any, sort_arms_canonical, synth_arm_meta,
    universe_any, uses_dir_drift_any, uses_storm_shield_any,
)
from .vault_records import MIB, TARGET_HOURS, _MarketBar1m, _f, _i


def assemble_audit_payload(
    *,
    mode: str,
    vault_dir: Path | None,
    arms: dict[str, _ArmVaultCache],
    latest: dict[str, Any] | None,
    sum_all: dict[str, Any] | None,
    av_map: dict[str, dict[str, Any]],
    market_state: dict[str, Any],
    leg_first_ts_ns: int,
    leg_pulses: int,
) -> tuple[dict[str, Any], list[str], list[str]]:
    """Build isolated NxT audit payload (excluding host health) and return active arms/tiers."""
    if sum_all is not None:
        status, raw_open, s_in = "FINAL_SUMMARY", [], (sum_all.get("summary") or {})
        raw_snaps = s_in.get("portfolios") or sum_all.get("portfolios") or sum_all.get("snapshots") or []
        ev_proc = _i(s_in.get("events_total") or sum_all.get("events_total") or sum_all.get("events_processed"))
        run_id = str(sum_all.get("run_id") or (latest or {}).get("run_id") or "")
        pulse_seq, last_ts_ns = _i((latest or {}).get("pulse_seq")), _i((latest or {}).get("ts_ns"))
        global_drift = _i(sum_all.get("global_max_abs_drift_e8") or s_in.get("global_max_abs_drift_e8"))
    elif latest is not None:
        status, raw_snaps, raw_open = "PULSE", latest.get("snapshots") or [], latest.get("open_positions") or []
        ev_proc, pulse_seq = _i(latest.get("events_processed")), _i(latest.get("pulse_seq"))
        last_ts_ns, run_id = _i(latest.get("ts_ns")), str(latest.get("run_id") or "")
        global_drift = _i(latest.get("global_max_abs_drift_e8"))
    else:
        has_dir = vault_dir is not None and (vault_dir.is_dir() or any((vault_dir / c.vdir).is_dir() for c in arms.values()))
        status, raw_snaps, raw_open, ev_proc, pulse_seq, last_ts_ns, run_id, global_drift = (
            ("WAITING" if has_dir else "OFFLINE"), [], [], 0, 0, 0, "", 0
        )

    def _resolve_arm(raw_arm: Any) -> str:
        c = canon_from_token(str(raw_arm or ""))
        return c if c in arms else ""

    present_tiers = {t for r in raw_snaps if isinstance(r, dict) and (t := norm_tier_or_empty(r.get("tier")))}
    active_tiers = [t for t, _, _ in V4_TIERS if t in present_tiers] or list(V4_DEFAULT_TIERS)
    present_arms = {a for r in raw_snaps if isinstance(r, dict) and (a := _resolve_arm(r.get("arm")))}
    if mode == "vault_v4" and vault_dir is not None:
        disk_arms = {a for a, c in arms.items() if (vault_dir / c.vdir).is_dir()}
        present_arms |= disk_arms
    active_order = [a for a, *_ in V4_ARMS]
    active_arms = sort_arms_canonical(present_arms, active_order)

    snap_by_key = {(a, t): r for r in raw_snaps if isinstance(r, dict) and (a := _resolve_arm(r.get("arm"))) and (t := norm_tier_or_empty(r.get("tier")))}
    slots: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    for p in raw_open:
        if isinstance(p, dict) and (a := _resolve_arm(p.get("arm"))) and (t := norm_tier_or_empty(p.get("tier"))):
            slots[(a, t)][0 if p.get("side") == "Long" else 1] += 1
    sum_tr = {(arm, t): tt for arm, av in av_map.items() for tt in av.get("treasury_tiers") or () if isinstance(tt, dict) and (t := norm_tier_or_empty(tt.get("tier")))}
    reg_tr = {
        (arm, t): rt for arm, c in arms.items()
        if (reg := c.latest_regime) and (latest is None or _i(reg.get("pulse_seq")) >= pulse_seq)
        for rt in reg.get("tiers") or () if isinstance(rt, dict) and (t := norm_tier_or_empty(rt.get("tier")))
    }
    portfolios = [
        _build_portfolio_row(
            arm, tier, snap_by_key.get((arm, tier)), sum_tr.get((arm, tier)),
            reg_tr.get((arm, tier)), arms[arm].latest_trade_by_tier.get(tier),
            arms[arm], (slots[(arm, tier)][0], slots[(arm, tier)][1]), last_ts_ns,
        )
        for arm in active_arms for tier in active_tiers
    ]
    by_key = {(p["arm"], p["tier"]): p for p in portfolios}
    open_pos = sorted(
        [
            _build_open_position(p, a, t, by_key[(a, t)], arms[a])
            for p in raw_open
            if isinstance(p, dict) and (a := _resolve_arm(p.get("arm")))
            and (t := norm_tier_or_empty(p.get("tier"))) and (a, t) in by_key
        ],
        key=lambda x: x["upnl_usd"],
    )
    diffs = [
        {
            "id": did, "pair": lbl, "arm_a": a, "arm_b": b, "tier": tier, "tier_label": format_tier_label(tier),
            "d_mtm_usd": round(pa["e_total_mtm_usd"] - pb["e_total_mtm_usd"], 4),
            "d_e_mtm_usd": round(pa["e_total_mtm_usd"] - pb["e_total_mtm_usd"], 4),
            "d_op_wallet_usd": round(pa["op_wallet_usd"] - pb["op_wallet_usd"], 4),
            "d_vault_locked_usd": round(pa["vault_locked_usd"] - pb["vault_locked_usd"], 4),
            "d_net_usd": round(pa["net_usd"] - pb["net_usd"], 4),
            "d_fees_usd": round(pa["fees_usd"] - pb["fees_usd"], 4),
            "d_mae95_bps": round(pa["mae_p95_bps"] - pb["mae_p95_bps"], 2),
            "d_mo15s_bps": round(pa["markout_15s_bps"] - pb["markout_15s_bps"], 2),
            "d_wr_pct": round(pa["win_rate_pct"] - pb["win_rate_pct"], 2),
            "d_liq": pa["liquidations_count"] - pb["liquidations_count"],
        }
        for tier in active_tiers for did, lbl, a, b in CAUSAL_DIFF_SPECS
        if (pa := by_key.get((a, tier))) and (pb := by_key.get((b, tier)))
    ]
    existing_diff_keys = {(d["arm_a"], d["arm_b"], d["tier"]) for d in diffs}
    diffs.extend(build_historical_diffs(active_arms, active_tiers, by_key, sum_all, existing_diff_keys, _resolve_arm))
    goal = compute_goal_100_to_150(
        vault_dir if mode == "vault_v4" else None,
        {k: v for k, v in by_key.items() if v["has_data"]},
        tier100_cache={a: list(c.tier100_series) for a, c in arms.items()},
        active_arms=active_arms,
    )

    _, eng_rss = max(((c.last_engine_rss_ts_ns, c.last_engine_rss_kib) for c in arms.values()), default=(0, 0))
    _, feed_rss = max(((c.last_feeder_rss_ts_ns, c.last_feeder_rss_kib) for c in arms.values()), default=(0, 0))
    rss_kib = {"engine_rss_kib": eng_rss, "feeder_rss_kib": feed_rss}
    bg01_1t = aggregate_bg01_1t(arms, active_arms)
    bg01_events = {
        "total": sum(arms[a].bg01_post_tp_count for a in active_arms if a in arms),
        "plus20": sum(arms[a].bg01_plus20 for a in active_arms if a in arms),
        "minus10": sum(arms[a].bg01_minus10 for a in active_arms if a in arms),
        "timeout": sum(arms[a].bg01_timeout for a in active_arms if a in arms),
        "plus_b": bg01_1t["plus_b"],
        "minus_a": bg01_1t["minus_a"],
    }
    flight_bb = {
        "total": sum(c.flight_bb_total for c in arms.values()),
        "fast_dd_500bp": sum(c.flight_bb_fast500 for c in arms.values()),
        "near_liq_10pct": sum(c.flight_bb_near10 for c in arms.values()),
        "isolated_liquidation": sum(c.flight_bb_liq for c in arms.values()),
    }
    mkt_present = bool(market_state["file_present"])
    l5_p = _i(market_state["l5_present"]) if mkt_present else 0
    l5_t = _i(market_state["l5_total"]) if mkt_present else 0

    best_fc = max(arms.values(), key=lambda c: (c.feeder_last_ts_ns, c.event_counts.get(("", "feeder_status"), 0)))
    feeder_health = {
        "last_ts_ns": best_fc.feeder_last_ts_ns, "last_utc": fmt_utc(best_fc.feeder_last_ts_ns),
        "last_status": best_fc.feeder_last_status, "last_detail": best_fc.feeder_last_detail,
        "reconnects_count": max((c.feeder_reconnects for c in arms.values()), default=0),
        "events_count": max((c.event_counts.get(("", "feeder_status"), 0) for c in arms.values()), default=0),
        "engine_rss_kib": eng_rss, "feeder_rss_kib": feed_rss,
        "recent": [e.to_dict() for e in list(best_fc.feeder_events)[-10:]],
    }

    pc_tot = sum(c.post_close_total for c in arms.values())
    pc_comp = sum(c.post_close_completed for c in arms.values())
    pc_up = sum(c.post_close_hit_p8_up for c in arms.values())
    pc_dn = sum(c.post_close_hit_p8_down for c in arms.values())
    pc_mfe = sum(c.post_close_sum_mfe for c in arms.values())
    pc_mae = sum(c.post_close_sum_mae for c in arms.values())
    post_close_summary = {
        "total": pc_tot, "completed": pc_comp, "hit_p8_up": pc_up, "hit_p8_down": pc_dn,
        "hit_p8_up_pct": round(100.0 * pc_up / pc_tot, 2) if pc_tot > 0 else 0.0,
        "avg_post_mfe_bps": round(pc_mfe / pc_tot, 3) if pc_tot > 0 else 0.0,
        "avg_post_mae_bps": round(pc_mae / pc_tot, 3) if pc_tot > 0 else 0.0,
    }

    bars_by_sym: dict[str, list[_MarketBar1m]] = market_state["bars_by_sym"]
    if mkt_present and market_state["mid_slots"] > 0:
        mid_pres, mid_slots, mid_src = _i(market_state["mid_present"]), _i(market_state["mid_slots"]), "market_1m.jsonl"
        sym_hist = sum(1 for q in bars_by_sym.values() if q)
    else:
        mid_pres = sum(arms[a].mid_e8_present_total for a in active_arms)
        mid_slots = sum(arms[a].mid_e8_slots_total for a in active_arms)
        mid_src = "regime_1m.jsonl"
        sym_hist = len({s for a in active_arms for s, q in arms[a].mid_history_by_sym.items() if q})
    mkt_file = (vault_dir / "market_1m.jsonl") if vault_dir is not None else None
    mkt_mb = round(mkt_file.stat().st_size / MIB, 2) if (mkt_file is not None and mkt_file.is_file()) else 0.0
    mid_e8_coverage = {
        "source": mid_src, "present": mid_pres, "total": mid_slots,
        "coverage_pct": round(100.0 * mid_pres / mid_slots, 2) if mid_slots > 0 else 0.0,
        "symbols_with_history": sym_hist, "market_1m_pulses": _i(market_state["pulses"]),
        "market_1m_mb": mkt_mb, "l5_bv01_present": l5_p, "l5_bv01_total": l5_t,
        "l5_bv01_pct": round(100.0 * l5_p / l5_t, 2) if l5_t > 0 else 0.0,
    }

    run_ts = int(run_id[7:]) if run_id.startswith("v4_run_") and run_id[7:].isdigit() else 0
    mkt_first_ts = _i(market_state["first_ts_ns"])
    mkt_last_ts = _i(market_state["last_ts_ns"])
    first_cands = (
        [c.first_ts_ns for c in arms.values() if c.first_ts_ns > 0]
        + ([mkt_first_ts] if mkt_first_ts > 0 else [])
        + ([leg_first_ts_ns] if leg_first_ts_ns > 0 else [])
        + ([run_ts] if run_ts > 0 else [])
    )
    first_ts = min(first_cands) if first_cands else last_ts_ns
    last_ts_ns = last_ts_ns or max([_i((c.latest_regime or {}).get("ts_ns")) for c in arms.values()] + [mkt_last_ts, 0])
    elapsed_h = max(0.0, (last_ts_ns - first_ts) / 3.6e12) if (first_ts > 0 and last_ts_ns >= first_ts) else 0.0
    uptime_secs = _i((latest or {}).get("uptime_secs"), int(max(0, (last_ts_ns - first_ts) // 1_000_000_000)) if (first_ts > 0 and last_ts_ns >= first_ts) else 0)
    drain_on = bool((latest or {}).get("global_drain_mode")) if (latest and latest.get("global_drain_mode") is not None) else max(
        ((c.last_drain_ts_ns, c.last_drain_enabled) for c in arms.values() if c.last_drain_ts_ns > 0),
        default=(0, False),
    )[1]
    total_open = _i((latest or {}).get("total_open_positions"), len(open_pos))
    cycle_totals = compute_cycle_totals(portfolios, (latest or {}).get("cycle_totals"))
    all_syms = sorted({*bars_by_sym.keys(), *UNIVERSES["M5_HEAVY_17"], *UNIVERSES["UNIVERSE_18"]})
    market_symbols = [
        {
            "symbol": sym,
            "bars_count": len(qs := bars_by_sym.get(sym) or ()),
            "last_mid": qs[-1].close_px if qs else 0.0,
            "spread_max_1m_bps": qs[-1].spread_max_1m_bps if qs else 0.0,
            "sigma_60s_bps": qs[-1].sigma_60s_bps if qs else 0.0,
            "min_l1_depth_usd": qs[-1].min_l1_depth_usd if qs else 0.0,
            "ticks_1m": qs[-1].ticks_1m if qs else 0,
            "last_ts_ms": qs[-1].ts_ms if qs else 0,
        }
        for sym in all_syms
    ]
    last_btc_u = _f(market_state["last_btc_u_bps"])

    vaults_health = [
        {
            "arm": arm, "vault_dir": vdir, "short": short, "label": label,
            "treasury_enabled": tr_on, "cycle_variant": cyc_var,
            "is_fortress": is_fortress_any(arm), "is_target": is_target_any(arm), "is_target01": is_target01_any(arm), "is_manual": is_manual_any(arm),
            "uses_storm_shield": uses_storm_shield_any(arm), "uses_dir_drift": uses_dir_drift_any(arm),
            "arm_badge": arm_badge_any(arm),
            "universe_name": univ, "universe_size": len(universe_any(arm)),
            "dir_exists": bool(vp and vp.is_dir()),
            "files_mb": {
                fn.replace(".", "_"): round((vp / fn).stat().st_size / MIB, 2) if (vp and (vp / fn).is_file()) else 0.0
                for fn in ("trades.jsonl", "events.jsonl", "regime_1m.jsonl", "open_snap_15m.jsonl", "summary.json")
            },
            "trades_count": c.trades_total, "events_count": c.events_total, "regime_pulses": c.regime_pulses,
            "latest_btc_u_bps": _f(reg.get("btc_u_bps")) if reg.get("btc_u_bps") is not None else last_btc_u,
            "latest_pulse_seq": _i(reg.get("pulse_seq")), "latest_ts_ns": _i(reg.get("ts_ns")),
            "symbols_count": _i(reg.get("symbols_count")),
            "max_abs_drift_e8": max((abs(by_key[(arm, t)]["max_abs_drift_e8"]) for t in active_tiers if (arm, t) in by_key), default=0),
            "post_close_count": c.post_close_total,
            "queue_abort_count": sum(cnt for (_, et), cnt in c.event_counts.items() if et == "queue_abort"),
            "slot_veto_count": sum(cnt for (_, et), cnt in c.event_counts.items() if et == "slot_veto_signal"),
            "storm_shield_vetoes": sum(by_key[(arm, t)]["storm_shield_vetoes"] for t in active_tiers if (arm, t) in by_key),
            "dir_drift_vetoes": sum(by_key[(arm, t)]["dir_drift_vetoes"] for t in active_tiers if (arm, t) in by_key) or _i((av_map.get(arm) or {}).get("dir_drift_vetoes")),
            "cycles_target_flush": sum(c.target_flush_counts.values()) or _i((av_map.get(arm) or {}).get("cycles_target_flush")),
            "shield_dir_drift_signals": c.shield_dir_drift_count,
            "last_dir_drift_6h_bps": c.last_dir_drift_6h_bps,
            "bg01_post_tp_count": c.bg01_post_tp_count,
            "flight_bb_count": c.flight_bb_total, "flight_bb_fast500": c.flight_bb_fast500,
            "flight_bb_near10": c.flight_bb_near10, "flight_bb_liq": c.flight_bb_liq,
            "mid_e8_present": c.mid_e8_present_total, "mid_e8_total": c.mid_e8_slots_total,
            "feeder_status_count": c.event_counts.get(("", "feeder_status"), 0),
            "feeder_reconnects": c.feeder_reconnects,
        }
        for arm in active_arms for vdir, short, label, tr_on, univ, cyc_var in (ARM_META[arm] if arm in ARM_META else synth_arm_meta(arm, arms[arm].vdir),)
        for c in (arms[arm],) for vp in ((vault_dir / vdir) if vault_dir is not None else None,)
        for reg in (c.latest_regime or {},)
    ]

    payload = {
        "mode": mode, "status": status, "classification": CLASSIFICATION,
        "m_cum_ref": M_CUM_V4, "t_crit_ref": T_CRIT_V4,
        "banner": f"VORTEX-ALFA-4.3 {CLASSIFICATION} ($0.00 | {len(active_arms)}x{len(active_tiers)} | M_cum={M_CUM_V4} | t_crit={T_CRIT_V4})",
        "active_arms": active_arms, "active_tiers": active_tiers, "run_id": run_id or "-",
        "manual_enabled": False,
        "utc_now": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "pulses": pulse_seq or max([c.regime_pulses for c in arms.values()] + [_i(market_state["pulses"]), leg_pulses]),
        "pulse_seq": pulse_seq, "elapsed_h": round(elapsed_h, 2), "target_h": 0.0,
        "progress_pct": 0.0,
        "uptime_secs": uptime_secs, "unlimited_runtime": True,
        "global_drain_mode": bool(drain_on), "total_open_positions": total_open,
        "cycle_totals": cycle_totals, "market_symbols": market_symbols,
        "events_processed": ev_proc,
        "global_max_abs_drift_e8": max([global_drift] + [abs(p["max_abs_drift_e8"]) for p in portfolios]),
        "portfolios": portfolios, "differentials": diffs, "open_positions": open_pos,
        "goal_100_to_150": goal, "feeder_health": feeder_health,
        "post_close_summary": post_close_summary, "mid_e8_coverage": mid_e8_coverage,
        "l5_bv01_present": l5_p, "l5_bv01_total": l5_t, "rss_kib": rss_kib,
        "bg01_events": bg01_events, "bg01_1t": bg01_1t, "flight_bb": flight_bb,
        "vaults_health": vaults_health,
    }
    return payload, active_arms, active_tiers
