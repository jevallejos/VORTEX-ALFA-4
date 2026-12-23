"""Portfolio row, open position, and plain-text forensic audit builders for V4.3 observatory."""
from __future__ import annotations

from typing import Any

from . import (
    ARM_META, E8_F, format_tier_label, tier_w0_e8,
)
from .bg01_metrics import format_bg01_audit_lines
from .vault_arm_cache import _ArmVaultCache
from .vault_history import (
    arm_badge_any, is_fortress_any, is_manual_any, is_target01_any, is_target_any, synth_arm_meta,
    target_bps_any, uses_dir_drift_any, uses_storm_shield_any,
)
from .vault_records import _PRUNE_LVL, _VETO_KEYS, _f, _i


def _build_portfolio_row(
    arm: str, tier: str, row: dict[str, Any] | None, sum_tr: dict[str, Any] | None,
    reg_tr: dict[str, Any] | None, tr_row: dict[str, Any] | None,
    cache: _ArmVaultCache, slots: tuple[int, int], ts_ns: int,
) -> dict[str, Any]:
    _, short, label, tr_on, _, cyc_var = ARM_META[arm] if arm in ARM_META else synth_arm_meta(arm, cache.vdir)
    w0_e8, has_data, r = tier_w0_e8(tier), row is not None, row or {}
    op_w = _i(r["wallet_e8"]) if r.get("wallet_e8") is not None else w0_e8
    upnl, eq_snap = _i(r.get("unrealized_pnl_e8")), _i(r.get("equity_mtm_e8"))
    pick = lambda k, tk=None: next(
        (s[key] for s, key in ((sum_tr, k), (reg_tr, k), (tr_row, tk or k), (r, k)) if s is not None and s.get(key) is not None),
        None,
    )
    raw_cf = r.get("cycle_flush") or (reg_tr or {}).get("cycle_flush") or (sum_tr or {}).get("cycle_flush")
    cf: dict[str, Any] = raw_cf if isinstance(raw_cf, dict) else {}
    mr_raw = pick("manual_reserve_e8")
    mr_e8 = _i(mr_raw if mr_raw is not None else cf.get("manual_reserve_e8"))
    mw_raw = pick("manual_win_mod5")
    mw_mod5 = _i(mw_raw if mw_raw is not None else cf.get("manual_win_mod5"))
    is_target = is_target_any(arm)
    is_target01 = is_target01_any(arm)
    is_manual = is_manual_any(arm)
    uses_ss = uses_storm_shield_any(arm)
    uses_dd = uses_dir_drift_any(arm)
    if tr_on:
        vl = _i(vr) if (vr := pick("vault_locked_e8")) is not None else (max(0, eq_snap - op_w - upnl - mr_e8) if has_data else 0)
        sf, vp, comp = _i(pick("sinking_fund_e8", "sinking_fund_after_e8")), _i(pick("vault_pending_e8")), _i(pick("compound_e8"))
        w_op = w0_e8 + comp
        eff_clip = ec if (ec := _i(pick("effective_clip_e8"))) > 0 else (w_op * 21) // 64
        deficit = _i(ed) if (ed := pick("deficit_e8")) is not None else max(0, w0_e8 + comp + sf + vp - op_w)
        exp_ph = str(pick("treasury_phase") or "")
        phase = exp_ph if exp_ph and exp_ph != "None" else ("HouseMoney" if vl >= w0_e8 else "Payback")
        sweeps = _i(sum_tr["sweeps_count"]) if sum_tr and sum_tr.get("sweeps_count") is not None else cache.sweep_counts.get(tier, 0)
    elif cyc_var:
        vl = _i(cf["vault_locked_e8"]) if cf.get("vault_locked_e8") is not None else (max(0, eq_snap - op_w - upnl - mr_e8) if has_data else 0)
        sf = vp = deficit = sweeps = 0
        w_op = _i(cf["w_op_e8"]) if cf.get("w_op_e8") is not None else (w0_e8 + _i(pick("compound_e8")))
        comp = _i(pick("compound_e8")) if pick("compound_e8") is not None else max(0, w_op - w0_e8)
        eff_clip = ec if (ec := _i(pick("effective_clip_e8"))) > 0 else (w_op * 21) // 64
        phase = str(cf.get("cycle_state") or ("MANUAL" if is_manual else ("TARGET_ARMED" if is_target else "LOCKED_24H")))
    else:
        vl = sf = vp = comp = deficit = sweeps = 0
        w_op, eff_clip, phase = w0_e8, (w0_e8 * 21) // 64, "None"

    p_as, p_bd, p_em = (
        _i(sum_tr[k]) if sum_tr and sum_tr.get(k) is not None else d
        for k, d in zip(("prunes_anti_stub", "prunes_breakeven_decay", "prunes_emergency"), cache.prune_counts.get(tier, [0, 0, 0]))
    )
    e_tot, net_e8, fees_e8, fund_e8 = op_w + upnl + vl + mr_e8, _i(r.get("realized_net_e8")), _i(r.get("fees_e8")), _i(r.get("funding_e8"))
    vb = r.get("veto_breakdown") if isinstance(r.get("veto_breakdown"), dict) else {}
    vetoes_dict = {k: _i(vb.get(k)) for k in _VETO_KEYS}
    ss_raw = vb.get("storm_shield")
    if ss_raw is None:
        ss_raw = pick("storm_shield_vetoes")
    storm_shield_vetoes = _i(ss_raw)
    vetoes_dict["storm_shield"] = storm_shield_vetoes
    dd_raw = vb.get("dir_drift")
    if dd_raw is None:
        dd_raw = pick("dir_drift_vetoes")
    dir_drift_vetoes = _i(dd_raw)
    vetoes_dict["dir_drift"] = dir_drift_vetoes
    vc_raw = vb.get("vol_cap")
    if vc_raw is None:
        vc_raw = pick("vol_cap_vetoes")
    vol_cap_vetoes = _i(vc_raw)
    vetoes_dict["vol_cap"] = vol_cap_vetoes
    act_l, act_s = slots if (slots[0] or slots[1]) else (_i(r.get("active_longs")), _i(r.get("active_shorts")))
    is_fortress = is_fortress_any(arm)
    arm_badge = arm_badge_any(arm)

    cyc_op_e8 = _i(cf["cycle_op_gain_e8"]) if cf.get("cycle_op_gain_e8") is not None else _i(cf.get("cycle_realized_net_e8"))
    liq_debt_e8 = _i(cf.get("liq_debt_e8"))
    debt_paid_e8 = _i(cf["debt_paid_e8"]) if cf.get("debt_paid_e8") is not None else _i(cf.get("liq_debt_paid_e8"))
    g_min_e8 = _i(cf.get("g_min_e8"))
    red_cost_e8 = _i(cf.get("red_close_cost_e8"))
    target_bps = _i(cf["target_bps"]) if cf.get("target_bps") is not None else (target_bps_any(arm, tier) or 0)
    target_pct = round(target_bps / 100.0, 2) if target_bps > 0 else 0.0
    target_e8 = _i(cf["target_e8"]) if cf.get("target_e8") is not None else ((w_op * target_bps) // 10_000 if target_bps > 0 else 0)
    cs_r = _i(r["cycle_start_w_op_e8"]) if r.get("cycle_start_w_op_e8") is not None else 0
    cs_cf = _i(cf["cycle_start_w_op_e8"]) if cf.get("cycle_start_w_op_e8") is not None else 0
    cs_u_r = _f(r["cycle_start_w_op_usd"]) if r.get("cycle_start_w_op_usd") is not None else 0.0
    if cs_r > 0:
        cycle_start_w_op_e8 = cs_r
    elif cs_cf > 0:
        cycle_start_w_op_e8 = cs_cf
    elif cs_u_r > 0.0:
        cycle_start_w_op_e8 = _i(round(cs_u_r * E8_F))
    else:
        cycle_start_w_op_e8 = max(w0_e8, w_op)
    cycle_start_w_op_usd = cs_u_r if cs_u_r > 0.0 else (cycle_start_w_op_e8 / E8_F)
    realizable_equity_e8 = _i(cf["realizable_equity_e8"]) if cf.get("realizable_equity_e8") is not None else (op_w + upnl)
    vault_swept_e8 = _i(cf["vault_swept_e8"]) if cf.get("vault_swept_e8") is not None else _i(cf.get("vault_transfer_e8"))
    closed_positions = _i(cf["closed_positions"]) if cf.get("closed_positions") is not None else _i(cf.get("reds_closed"))
    cycles_target_flush = _i(cf["cycles_target_flush"]) if cf.get("cycles_target_flush") is not None else cache.target_flush_counts.get(tier, 0)

    out: dict[str, Any] = {
        "arm": arm, "short": short, "label": label, "tier": tier, "tier_label": format_tier_label(tier),
        "treasury_enabled": tr_on, "has_data": has_data, "ts_ns": ts_ns,
        "w0_e8": w0_e8, "w_op_e8": w_op, "op_wallet_e8": op_w, "wallet_usd": op_w / E8_F,
        "upnl_e8": upnl, "upnl_pct_cap": (upnl / max(1, w_op)) * 100.0,
        "vault_locked_e8": vl, "e_total_mtm_e8": e_tot, "equity_mtm_usd": e_tot / E8_F,
        "mtm_pct": ((e_tot - w0_e8) / max(1, w0_e8)) * 100.0,
        "sinking_fund_e8": sf, "vault_pending_e8": vp, "compound_e8": comp, "deficit_e8": deficit,
        "effective_clip_e8": eff_clip, "b_mid_e8": (w_op * 175) // 10_000, "b_max_e8": (w_op * 350) // 10_000,
        "min_sweep_lot_e8": w0_e8 // 100 if w0_e8 >= 100 else 1,
        "treasury_phase": phase, "sweeps_count": sweeps,
        "prunes_anti_stub": p_as, "prunes_breakeven_decay": p_bd, "prunes_emergency": p_em,
        "realized_net_e8": net_e8, "net_usd": net_e8 / E8_F, "fees_usd": fees_e8 / E8_F,
        "funding_usd": fund_e8 / E8_F, "gross_usd": (net_e8 + fees_e8 + fund_e8) / E8_F,
        "active_long": act_l, "active_short": act_s, "vetoes": vetoes_dict,
        "vol_cap_vetoes": vol_cap_vetoes, "storm_shield_vetoes": storm_shield_vetoes,
        "dir_drift_vetoes": dir_drift_vetoes,
        "is_fortress": is_fortress, "is_target": is_target, "is_target01": is_target01, "is_manual": is_manual,
        "uses_storm_shield": uses_ss, "uses_dir_drift": uses_dd, "arm_badge": arm_badge,
        "manual_reserve_e8": mr_e8, "manual_reserve_usd": mr_e8 / E8_F, "manual_win_mod5": mw_mod5,
        "cycle_variant": cyc_var or str(cf.get("variant") or ""),
        "cycle_engine_variant": str(cf.get("variant") or cyc_var),
        "cycle_state": str(cf.get("cycle_state") or ("N/A (Ref)" if not cyc_var else ("MANUAL" if is_manual else ("TARGET_ARMED" if is_target else "LOCKED_24H")))),
        "cycle_elapsed_h": round(_f(cf.get("cycle_elapsed_h")), 2),
        "target_bps": target_bps, "target_pct": target_pct,
        "target_e8": target_e8, "target_usd": target_e8 / E8_F,
        "cycle_start_w_op_e8": cycle_start_w_op_e8, "cycle_start_w_op_usd": cycle_start_w_op_usd,
        "realizable_equity_e8": realizable_equity_e8, "realizable_equity_usd": realizable_equity_e8 / E8_F,
        "liq_debt_paid_e8": debt_paid_e8, "liq_debt_paid_usd": debt_paid_e8 / E8_F,
        "vault_swept_e8": vault_swept_e8, "vault_swept_usd": vault_swept_e8 / E8_F,
        "closed_positions": closed_positions, "cycles_target_flush": cycles_target_flush,
        "cycle_op_gain_e8": cyc_op_e8,
        "cycle_op_gain_usd": cyc_op_e8 / E8_F,
        "liq_debt_e8": liq_debt_e8,
        "liq_debt_usd": liq_debt_e8 / E8_F,
        "debt_paid_e8": debt_paid_e8,
        "debt_paid_usd": debt_paid_e8 / E8_F,
        "babies_spared": _i(cf.get("babies_spared")),
        "g_min_e8": g_min_e8,
        "g_min_usd": g_min_e8 / E8_F,
        "red_positions_count": _i(cf.get("red_positions_count")),
        "red_close_cost_e8": red_cost_e8,
        "red_close_cost_usd": red_cost_e8 / E8_F,
        "ratio_pct": _f(cf.get("ratio_pct")),
        "theta_pct": _f(cf.get("theta_pct")),
        "cycles_completed": _i(cf["cycles_completed"]) if cf.get("cycles_completed") is not None else cache.cycle_flush_counts.get(tier, 0),
        "limbo_hours": round(_f(cf.get("limbo_hours")), 3),
        "cycle_flush": cf if cf else None,
    }
    for k in ("w0", "w_op", "op_wallet", "upnl", "vault_locked", "e_total_mtm", "sinking_fund", "vault_pending", "compound", "deficit", "effective_clip"):
        out[f"{k}_usd"] = out[f"{k}_e8"] / E8_F
    for k in ("trades_closed", "wins", "losses", "zombies_open", "liquidations_count", "queue_aborts_count", "tranche_collapse_count", "skipped_min_notional_count", "max_abs_drift_e8"):
        out[k] = _i(r.get(k))
    for dst, src, mul in (
        ("win_rate_pct", "win_rate", 100.0), ("avg_win_usd", "avg_win_usd", 1.0),
        ("avg_loss_usd", "avg_loss_usd", 1.0), ("mae_p95_bps", "mae_p95_bps", 1.0),
        ("mae_p99_bps", "mae_p99_bps", 1.0), ("hold_med_secs", "hold_median_secs", 1.0),
        ("hold_p95_secs", "hold_p95_secs", 1.0), ("markout_1s_bps", "markout_1s_bps", 1.0),
        ("markout_5s_bps", "markout_5s_bps", 1.0), ("markout_15s_bps", "markout_15s_bps", 1.0),
    ):
        out[dst] = _f(r.get(src)) * mul
    if r.get("cycle_realized_net_e8") is not None:
        cyc_net_e8 = _i(r["cycle_realized_net_e8"])
    elif r.get("cycle_realized_net_usd") is not None:
        cyc_net_e8 = _i(round(_f(r["cycle_realized_net_usd"]) * E8_F))
    else:
        cyc_net_e8 = net_e8
    out["cycle_realized_net_e8"] = cyc_net_e8
    out["cycle_realized_net_usd"] = _f(r["cycle_realized_net_usd"]) if r.get("cycle_realized_net_usd") is not None else (cyc_net_e8 / E8_F)
    out["cycle_mtm_pct"] = round(_f(r["cycle_mtm_pct"]), 4) if r.get("cycle_mtm_pct") is not None else round(out["mtm_pct"], 4)
    out["cycle_trades_closed"] = _i(r["cycle_trades_closed"]) if r.get("cycle_trades_closed") is not None else out["trades_closed"]
    out["cycle_win_rate_pct"] = round(_f(r["cycle_win_rate_pct"]), 1) if r.get("cycle_win_rate_pct") is not None else round(out["win_rate_pct"], 1)
    liqs_glob = out["liquidations_count"] if r.get("liquidations_count") is not None else _i(r.get("liquidations"))
    out["cycle_liquidations"] = _i(r["cycle_liquidations"]) if r.get("cycle_liquidations") is not None else liqs_glob
    out["cycle_a24_vetoes"] = _i(r["cycle_a24_vetoes"]) if r.get("cycle_a24_vetoes") is not None else storm_shield_vetoes
    out["cycle_dd_vetoes"] = _i(r["cycle_dd_vetoes"]) if r.get("cycle_dd_vetoes") is not None else dir_drift_vetoes
    return out


def _build_open_position(
    row: dict[str, Any], arm: str, tier: str, port: dict[str, Any], cache: _ArmVaultCache,
) -> dict[str, Any]:
    sym, side = str(row.get("symbol") or "").upper(), str(row.get("side") or "")
    qty_e8, entry_e8, mark_e8, liq_e8, upnl_e8 = (
        _i(row.get("qty_e8")), _i(row.get("entry_px_e8")), _i(row.get("mark_px_e8")),
        _i(row.get("liq_px_e8")), _i(row.get("upnl_e8")),
    )
    notional_e8_i = (entry_e8 * qty_e8) // 100_000_000
    entry_px, mark_px, liq_px = entry_e8 / E8_F, mark_e8 / E8_F, liq_e8 / E8_F
    margin_e8, sign = notional_e8_i // 5, (1.0 if side == "Long" else -1.0)
    dliq = (((mark_px - liq_px) / mark_px * 100.0) if side == "Long" else ((liq_px - mark_px) / mark_px * 100.0)) if (mark_px > 0 and liq_px > 0) else None
    mae_bps = _f(row["mae_bps"]) if row.get("mae_bps") is not None else (max(0.0, -sign * ((mark_px - entry_px) / entry_px) * 10_000.0) if (entry_px > 0 and mark_px > 0) else 0.0)
    eff_clip, hold_secs, entry_ts_ns, pr_on = port["effective_clip_e8"], _f(row.get("hold_secs")), _i(row.get("entry_ts_ns")), (port["treasury_enabled"] or bool(port["cycle_variant"]))
    fill_ratio = _f(row["fill_ratio"]) if row.get("fill_ratio") is not None else (min(1.0, notional_e8_i / max(1, eff_clip)) if eff_clip > 0 else 1.0)
    ev_p, p_state = cache.prune_by_pos.get((tier, sym, side)), str(row.get("prune_state") or "")
    if not p_state:
        if ev_p is not None and ev_p[0] >= entry_ts_ns:
            p_state = _PRUNE_LVL.get(ev_p[1], ev_p[1] or "Pruned")
        elif pr_on and hold_secs >= 28_800 and mae_bps > 120.0:
            p_state = "Nivel 1 @ 8h"
        elif pr_on and fill_ratio < 0.15 and hold_secs > 1800:
            p_state = "Nivel 0"
        else:
            p_state = "Normal"
    pos_out = {
        "arm": arm, "tier": tier, "symbol": sym, "side": side,
        "qty": qty_e8 / E8_F, "qty_e8": qty_e8, "entry_px": entry_px, "mark_px": mark_px, "liq_px": liq_px,
        "notional_usd": notional_e8_i / E8_F, "margin_usd": margin_e8 / E8_F,
        "tp_px": (_i(row["tp_px_e8"]) / E8_F) if row.get("tp_px_e8") is not None else None,
        "sl_px": (_i(row["sl_px_e8"]) / E8_F) if row.get("sl_px_e8") is not None else None,
        "dist_liq_pct": round(dliq, 2) if dliq is not None else None,
        "upnl_e8": upnl_e8, "upnl_usd": upnl_e8 / E8_F,
        "w_op_usd": port["w_op_usd"],
        "upnl_pct_cap": round((upnl_e8 / port["w_op_e8"]) * 100.0, 4) if port["w_op_e8"] > 0 else 0.0,
        "upnl_pct_price": round((upnl_e8 / notional_e8_i) * 100.0, 4) if notional_e8_i > 0 else 0.0,
        "upnl_roi_5x_pct": round((upnl_e8 / margin_e8) * 100.0, 3) if margin_e8 > 0 else 0.0,
        "mae_bps": round(mae_bps, 2), "fill_ratio": round(fill_ratio, 4),
        "prune_state": p_state, "hold_secs": hold_secs, "entry_ts_ns": entry_ts_ns,
    }
    if is_manual_any(arm) or any(row.get(k) is not None for k in ("close_cost_taker_e8", "manual_reserve_e8", "reserve_covered", "reserve_shortfall_e8")):
        mr_e8 = _i(row["manual_reserve_e8"]) if row.get("manual_reserve_e8") is not None else _i(port.get("manual_reserve_e8"))
        cc_e8 = _i(row["close_cost_taker_e8"]) if row.get("close_cost_taker_e8") is not None else max(0, -upnl_e8)
        cov = bool(row["reserve_covered"]) if row.get("reserve_covered") is not None else (cc_e8 <= mr_e8)
        sf_e8 = _i(row["reserve_shortfall_e8"]) if row.get("reserve_shortfall_e8") is not None else max(0, cc_e8 - mr_e8)
        pos_out.update({
            "close_cost_taker_e8": cc_e8, "close_cost_taker_usd": cc_e8 / E8_F,
            "reserve_covered": cov, "reserve_shortfall_e8": sf_e8, "reserve_shortfall_usd": sf_e8 / E8_F,
            "manual_reserve_e8": mr_e8, "manual_reserve_usd": mr_e8 / E8_F,
        })
    return pos_out


def build_audit_text(d: dict[str, Any]) -> str:
    """Build complete V4.3 CycleV2 & Fortress V3 (and historical V4.1/V4.2.1) forensic plain-text audit report."""
    h = d["health"]
    active_arms = list(d.get("active_arms") or ())
    n_a = len(active_arms)
    n_t = len(d["active_tiers"])
    fh, pc, mc = d["feeder_health"], d["post_close_summary"], d["mid_e8_coverage"]
    l5_p, l5_t = _i(d.get("l5_bv01_present")), _i(d.get("l5_bv01_total"))
    rss = d.get("rss_kib") or {}
    eng_r, feed_r = _i(rss.get("engine_rss_kib")), _i(rss.get("feeder_rss_kib"))
    bg = d.get("bg01_events") or {}
    bg1t = d.get("bg01_1t") or {}
    fbb = d.get("flight_bb") or {}
    svcs_txt = " | ".join(
        f"{k}={v.get('state', 'unknown')}({v.get('mem_mib', 0.0)}MiB)"
        for k, v in (h.get("services") or {}).items()
    )
    u_mins = max(0, _i(d.get("uptime_secs")) // 60)
    u_d, u_rem = divmod(u_mins, 1440)
    u_h, u_m = divmod(u_rem, 60)
    cyc_g = _i((d.get("cycle_totals") or {}).get("global"))
    drain_s = "ON" if d.get("global_drain_mode") else "OFF"
    lines = [
        f"=== VORTEX-ALFA-4.3 FORENSIC AUDIT ({d['classification']}) ===",
        f"UTC: {d['utc_now']} | MODE: {d['mode']} | STATUS: {d['status']} | RUN: {d['run_id']}",
        f"UPTIME: {u_d}d {u_h:02d}h {u_m:02d}m (CONTINUO) | DRAIN_MODE: {drain_s} (open={_i(d.get('total_open_positions'))}) | CYCLES_GLOBAL: {cyc_g} | PULSES: {d['pulses']} | EVENTS: {d['events_processed']:,} | DRIFT_E8: {d['global_max_abs_drift_e8']} | M_cum={d['m_cum_ref']} | t_crit={d['t_crit_ref']}",
        f"HOST_RAM: {h['host_ram_avail_mb']:.0f}/{h['host_ram_total_mb']:.0f}MB | DISK_FREE: {h['disk_free_gb']}/{h['disk_total_gb']}GB ({h['disk_used_pct']}% used) | SERVICES: {svcs_txt}",
        f"FEEDER: status={fh['last_status'] or '-'} last_utc={fh['last_utc']} reconnects={fh['reconnects_count']} events={fh['events_count']} | POST_CLOSE: {pc['completed']}/{pc['total']} p8_up={pc['hit_p8_up']} ({pc['hit_p8_up_pct']}%) avgMFE={pc['avg_post_mfe_bps']:+.2f}bp | MID_E8 ({mc.get('source', '-')}): {mc['present']}/{mc['total']} ({mc['coverage_pct']}%)",
        f"V43_TELEMETRY: L5_BV01={l5_p}/{l5_t} | rss_kib(eng={eng_r},feed={feed_r}) | BG01_1T={_i(bg.get('total'))} (+B={_i(bg.get('plus_b', bg.get('plus20')))}/-A={_i(bg.get('minus_a', bg.get('minus10')))}/to={_i(bg.get('timeout'))}) | flight_bb(fast500={_i(fbb.get('fast_dd_500bp'))},near10={_i(fbb.get('near_liq_10pct'))},liq={_i(fbb.get('isolated_liquidation'))})",
        *format_bg01_audit_lines(bg1t, active_arms),
        "",
        "=== [1/4] META $100 -> $150 (Tier100, +50.00%) ===",
    ]
    lines += [
        f"{a['short']:5s} {a['arm']:15s} | E_MTM=${a['current_e_mtm_usd']:7.4f} (Op=${a['op_wallet_usd']:7.4f} uPnL={a['upnl_usd']:+7.4f} VL=${a['vault_locked_usd']:6.4f}) | Peak=${a['peak_e_mtm_usd']:7.4f} | Prog={a['progress_pct']:+6.2f}% | Hit150={a['hit_150']} ({a['first_hit_150_utc'] or '-'}) | ETA={a['eta_hours']}h"
        for a in d["goal_100_to_150"]["arms"]
    ]
    lines += ["", f"=== [2/4] MATRIZ {len(d['portfolios'])} PORTAFOLIOS ({n_a} BRAZOS x {n_t} TIERS) ==="]
    lines += [
        f"{p['short']:5s} {p['tier']:10s} | Op=${p['op_wallet_usd']:9.4f} VL=${p['vault_locked_usd']:8.4f} E_MTM=${p['e_total_mtm_usd']:9.4f} ({p['mtm_pct']:+6.2f}%) | uPnL={p['upnl_usd']:+8.4f} ({p['upnl_pct_cap']:+5.2f}%Cap) | Net={p['net_usd']:+8.4f} | {p['cycle_state']:12s} Cyc={p['cycles_completed']} Tgt={p['target_bps']}bp Gc=${p['cycle_op_gain_usd']:+7.2f} Debt=${p['liq_debt_usd']:6.2f}/Paid=${p['debt_paid_usd']:6.2f} Spared={p['babies_spared']} r={p['ratio_pct']:.2f}%/th={p['theta_pct']:.2f}% VolCap={p['vol_cap_vetoes']} StormShield={p['storm_shield_vetoes']} DirDrift={p['dir_drift_vetoes']} T={p['trades_closed']} {p['wins']}/{p['losses']} L={p['liquidations_count']} D={p['max_abs_drift_e8']}"
        + (f" F1/5=${p.get('manual_reserve_usd', 0.0):.4f}({p.get('manual_win_mod5', 0)}/5)" if p.get("is_manual") or p.get("arm") == "M4Manual" else "")
        for p in d["portfolios"]
    ]
    lines += ["", "=== [3/4] DIFERENCIALES CAUSALES V4.3 ==="]
    lines += [
        f"{df['tier']:10s} | {df.get('id') or df['pair']:32s} | {df['pair']:24s} | dE_MTM={df['d_mtm_usd']:+9.4f} | dNet={df['d_net_usd']:+9.4f} | dVL={df['d_vault_locked_usd']:+8.4f} | dMAE95={df['d_mae95_bps']:+6.1f} | dLiq={df['d_liq']:+d}"
        for df in d["differentials"]
    ]
    lines += ["", f"=== [4/4] POSICIONES ABIERTAS ({len(d['open_positions'])}) & VAULTS ==="]
    lines += [
        f"{op['arm']:12s} {op['tier']:10s} {op['symbol']:12s} {op['side']:5s} | uPnL={op['upnl_usd']:+8.4f} ({op['upnl_pct_cap']:+5.2f}%Cap / {op['upnl_pct_price']:+5.2f}%Px / {op['upnl_roi_5x_pct']:+6.2f}%ROI5x) | DLiq={op['dist_liq_pct']}% MAE={op['mae_bps']:.1f}bp Fill={op['fill_ratio']*100:.1f}% | {op['prune_state']}"
        for op in d["open_positions"][:30]
    ]
    lines += [
        f"VAULT {vh['short']:5s} ({vh['vault_dir']:17s}): trades={vh['trades_count']} events={vh['events_count']} reg={vh['regime_pulses']} pc={vh['post_close_count']} qa={vh['queue_abort_count']} sv={vh['slot_veto_count']} ss={vh['storm_shield_vetoes']} dd={vh['dir_drift_vetoes']} btc_u={vh['latest_btc_u_bps']:+.2f}bp mb={vh['files_mb']}"
        for vh in d["vaults_health"]
    ]
    return "\n".join(lines) + "\n"
