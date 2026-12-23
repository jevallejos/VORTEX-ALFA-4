"""Status payload enrichment, heatmap builder, and /api/audit JSON projection for V4.3 observatory."""
from __future__ import annotations

from typing import Any

from . import (
    ARM_META, E8, M_CUM_V4, TARGET_BPS_BY_ARM, T_CRIT_V4, V4_ARMS, V4_DEFAULT_TIERS, V4_TIERS,
    compute_cycle_totals,
)
from .vault_history import (
    arm_badge_any, is_fortress_any, is_manual_any, is_target01_any, is_target_any, sort_arms_canonical,
    synth_arm_meta, target_bps_any, universe_any, uses_dir_drift_any,
    uses_storm_shield_any,
)
from .vault_io import _f, _i

_TIER_META_MAP = {t: (lbl, usd) for t, lbl, usd in V4_TIERS}


def _arm_meta(arm: str, store: Any) -> tuple[str, str, str, bool, str, str]:
    if arm in ARM_META:
        return ARM_META[arm]
    return synth_arm_meta(arm, store.vault_dir_for(arm) if store is not None else "")


def _enrich_status(raw: dict[str, Any], store: Any = None) -> dict[str, Any]:
    """Return status payload enriched with V4.3 UI/API aliases and dynamic NxT heatmap without mutating input."""
    out = dict(raw)
    ports: list[dict[str, Any]] = []
    for p in raw.get("portfolios") or ():
        row = dict(p)
        arm = str(row.get("arm") or "")
        tier_s = str(row.get("tier") or "")
        if arm:
            row.setdefault("vault_dir", _arm_meta(arm, store)[0])
            row.setdefault("is_fortress", is_fortress_any(arm))
            row.setdefault("is_target", is_target_any(arm))
            row.setdefault("is_target01", is_target01_any(arm))
            row.setdefault("is_manual", is_manual_any(arm))
            row.setdefault("uses_storm_shield", uses_storm_shield_any(arm))
            row.setdefault("uses_dir_drift", uses_dir_drift_any(arm))
            row.setdefault("arm_badge", arm_badge_any(arm))
            tbps = _i(row.get("target_bps")) or (target_bps_any(arm, tier_s) or 0)
            row["target_bps"] = tbps
            row.setdefault("target_pct", round(tbps / 100.0, 2) if tbps > 0 else 0.0)
        mr_e8 = _i(row.get("manual_reserve_e8"))
        row.setdefault("manual_reserve_e8", mr_e8)
        row.setdefault("manual_reserve_usd", round(mr_e8 / E8, 4))
        row.setdefault("manual_win_mod5", _i(row.get("manual_win_mod5")))
        row.setdefault("e_total_mtm_usd", row.get("equity_mtm_usd", 0.0))
        row.setdefault("e_mtm_pct_w0", row.get("mtm_pct", 0.0))
        row.setdefault("realized_net_usd", row.get("net_usd", 0.0))
        row.setdefault("liquidations", row.get("liquidations_count", 0))
        vb = row.get("vetoes") if isinstance(row.get("vetoes"), dict) else {}
        row.setdefault("vol_cap_vetoes", _i(vb.get("vol_cap")))
        row.setdefault("storm_shield_vetoes", _i(vb.get("storm_shield")))
        row.setdefault("dir_drift_vetoes", _i(vb.get("dir_drift")))
        act_l = _i(row.get("active_longs") if row.get("active_longs") is not None else row.get("active_long"))
        act_s = _i(row.get("active_shorts") if row.get("active_shorts") is not None else row.get("active_short"))
        row["active_longs"], row["active_shorts"] = act_l, act_s
        row.setdefault("active_slots", act_l + act_s)
        w0_fb = _TIER_META_MAP[tier_s][1] * E8 if tier_s in _TIER_META_MAP else 0
        w0_e8 = _i(row["w0_e8"]) if row.get("w0_e8") is not None else w0_fb
        w_op_e8 = _i(row["w_op_e8"]) if row.get("w_op_e8") is not None else w0_e8
        cf = row.get("cycle_flush") if isinstance(row.get("cycle_flush"), dict) else {}
        cs_e8 = _i(row["cycle_start_w_op_e8"]) if row.get("cycle_start_w_op_e8") is not None else 0
        if cs_e8 <= 0 and cf.get("cycle_start_w_op_e8") is not None:
            cs_e8 = _i(cf["cycle_start_w_op_e8"])
        cs_u = _f(row["cycle_start_w_op_usd"]) if row.get("cycle_start_w_op_usd") is not None else 0.0
        if cs_e8 <= 0 and cs_u > 0.0:
            cs_e8 = _i(round(cs_u * E8))
        if cs_e8 <= 0:
            cs_e8 = max(w0_e8, w_op_e8)
        if row.get("cycle_start_w_op_e8") is None or _i(row.get("cycle_start_w_op_e8")) <= 0:
            row["cycle_start_w_op_e8"] = cs_e8
        if row.get("cycle_start_w_op_usd") is None or _f(row.get("cycle_start_w_op_usd")) <= 0.0:
            row["cycle_start_w_op_usd"] = cs_e8 / E8
        net_fb_e8 = _i(row["realized_net_e8"]) if row.get("realized_net_e8") is not None else _i(round(_f(row.get("realized_net_usd")) * E8))
        cyc_net_fb = _i(round(_f(row["cycle_realized_net_usd"]) * E8)) if row.get("cycle_realized_net_usd") is not None else net_fb_e8
        if row.get("cycle_realized_net_e8") is None:
            row["cycle_realized_net_e8"] = cyc_net_fb
        if row.get("cycle_realized_net_usd") is None:
            row["cycle_realized_net_usd"] = _i(row["cycle_realized_net_e8"]) / E8
        if row.get("cycle_mtm_pct") is None:
            row["cycle_mtm_pct"] = round(_f(row.get("e_mtm_pct_w0")), 4)
        if row.get("cycle_trades_closed") is None:
            row["cycle_trades_closed"] = _i(row.get("trades_closed"))
        if row.get("cycle_win_rate_pct") is None:
            row["cycle_win_rate_pct"] = round(_f(row.get("win_rate_pct")), 1)
        if row.get("cycle_liquidations") is None:
            row["cycle_liquidations"] = _i(row.get("liquidations"))
        if row.get("cycle_a24_vetoes") is None:
            row["cycle_a24_vetoes"] = _i(row.get("storm_shield_vetoes"))
        if row.get("cycle_dd_vetoes") is None:
            row["cycle_dd_vetoes"] = _i(row.get("dir_drift_vetoes"))
        ports.append(row)

    active_order = [a for a, *_ in V4_ARMS]
    raw_active_arms = raw.get("active_arms")
    if raw_active_arms:
        active_arms = sort_arms_canonical(set(raw_active_arms), active_order)
    else:
        present = {str(p.get("arm") or "") for p in ports if p.get("arm")}
        active_arms = sort_arms_canonical(present, active_order) if present else active_order

    active_set = set(raw.get("active_tiers") or V4_DEFAULT_TIERS)
    active_tiers = [t for t, _, _ in V4_TIERS if t in active_set] or list(V4_DEFAULT_TIERS)
    by_key = {(p["arm"], p["tier"]): p for p in ports}
    ts_cands = [_i(p.get("ts_ns")) for p in ports]
    ts_cands.extend(_i(v.get("latest_ts_ns")) for v in (raw.get("vaults_health") or ()))

    heatmap: list[dict[str, Any]] = []
    arms_meta: list[dict[str, Any]] = []
    for arm in active_arms:
        vdir, short, label, tr_on, univ_name, cyc_var = _arm_meta(arm, store)
        is_fort, is_tgt, is_tgt01, is_man = is_fortress_any(arm), is_target_any(arm), is_target01_any(arm), is_manual_any(arm)
        uses_ss, uses_dd, badge = uses_storm_shield_any(arm), uses_dir_drift_any(arm), arm_badge_any(arm)
        cells = []
        for tier in active_tiers:
            _, usd = _TIER_META_MAP[tier]
            usd_f = float(usd)
            p = by_key.get((arm, tier)) or {}
            tbps = _i(p.get("target_bps")) or (target_bps_any(arm, tier) or 0)
            usd_e8 = usd * E8
            c_cs_e8 = _i(p["cycle_start_w_op_e8"]) if p.get("cycle_start_w_op_e8") is not None and _i(p["cycle_start_w_op_e8"]) > 0 else usd_e8
            c_cs_usd = round(_f(p["cycle_start_w_op_usd"]), 4) if p.get("cycle_start_w_op_usd") is not None and _f(p["cycle_start_w_op_usd"]) > 0.0 else round(c_cs_e8 / E8, 4)
            c_net_e8 = _i(p["cycle_realized_net_e8"]) if p.get("cycle_realized_net_e8") is not None else _i(p.get("realized_net_e8"))
            c_net_usd = round(_f(p["cycle_realized_net_usd"]), 4) if p.get("cycle_realized_net_usd") is not None else round(c_net_e8 / E8, 4)
            c_mtm = round(_f(p["cycle_mtm_pct"]), 4) if p.get("cycle_mtm_pct") is not None else round(_f(p.get("e_mtm_pct_w0")), 4)
            c_tr = _i(p["cycle_trades_closed"]) if p.get("cycle_trades_closed") is not None else _i(p.get("trades_closed"))
            c_wr = round(_f(p["cycle_win_rate_pct"]), 1) if p.get("cycle_win_rate_pct") is not None else round(_f(p.get("win_rate_pct")), 1)
            c_liq = _i(p["cycle_liquidations"]) if p.get("cycle_liquidations") is not None else _i(p.get("liquidations"))
            c_a24 = _i(p["cycle_a24_vetoes"]) if p.get("cycle_a24_vetoes") is not None else _i(p.get("storm_shield_vetoes"))
            c_dd = _i(p["cycle_dd_vetoes"]) if p.get("cycle_dd_vetoes") is not None else _i(p.get("dir_drift_vetoes"))
            cells.append({
                "tier": tier, "op_wallet_usd": round(_f(p.get("op_wallet_usd"), usd_f), 4),
                "vault_locked_usd": round(_f(p.get("vault_locked_usd")), 4),
                "realized_net_usd": round(_f(p.get("realized_net_usd")), 4),
                "e_total_mtm_usd": round(_f(p.get("e_total_mtm_usd"), usd_f), 4),
                "e_mtm_pct_w0": round(_f(p.get("e_mtm_pct_w0")), 4),
                "upnl_usd": round(_f(p.get("upnl_usd")), 4), "upnl_pct_cap": round(_f(p.get("upnl_pct_cap")), 4),
                "trades_closed": _i(p.get("trades_closed")), "win_rate_pct": round(_f(p.get("win_rate_pct")), 1),
                "active_slots": _i(p.get("active_slots")), "active_longs": _i(p.get("active_longs")), "active_shorts": _i(p.get("active_shorts")),
                "liquidations": _i(p.get("liquidations")), "drift_e8": _i(p.get("max_abs_drift_e8")),
                "cycle_state": str(p.get("cycle_state") or ("N/A (Ref)" if not cyc_var else ("MANUAL" if is_man else ("TARGET_ARMED" if is_tgt else "LOCKED_24H")))),
                "cycle_op_gain_usd": round(_f(p.get("cycle_op_gain_usd")), 4), "liq_debt_usd": round(_f(p.get("liq_debt_usd")), 4),
                "babies_spared": _i(p.get("babies_spared")), "ratio_pct": round(_f(p.get("ratio_pct")), 2),
                "theta_pct": round(_f(p.get("theta_pct")), 2), "cycles_completed": _i(p.get("cycles_completed")),
                "vol_cap_vetoes": _i(p.get("vol_cap_vetoes")), "storm_shield_vetoes": _i(p.get("storm_shield_vetoes")),
                "dir_drift_vetoes": _i(p.get("dir_drift_vetoes")), "target_bps": tbps,
                "target_pct": round(tbps / 100.0, 2) if tbps > 0 else 0.0,
                "cycle_start_w_op_e8": c_cs_e8, "cycle_start_w_op_usd": c_cs_usd,
                "cycle_realized_net_e8": c_net_e8, "cycle_realized_net_usd": c_net_usd,
                "cycle_mtm_pct": c_mtm, "cycle_trades_closed": c_tr, "cycle_win_rate_pct": c_wr,
                "cycle_liquidations": c_liq, "cycle_a24_vetoes": c_a24, "cycle_dd_vetoes": c_dd,
                "realizable_equity_usd": round(_f(p.get("realizable_equity_usd"), usd_f), 4),
                "vault_swept_usd": round(_f(p.get("vault_swept_usd")), 4), "closed_positions": _i(p.get("closed_positions")),
                "manual_reserve_e8": _i(p.get("manual_reserve_e8")), "manual_reserve_usd": round(_f(p.get("manual_reserve_usd")), 4),
                "manual_win_mod5": _i(p.get("manual_win_mod5")),
                "is_fortress": is_fort, "is_target": is_tgt, "is_target01": is_tgt01, "is_manual": is_man,
                "uses_storm_shield": uses_ss, "uses_dir_drift": uses_dd, "arm_badge": badge,
            })
        heatmap.append({
            "arm": arm, "short": short, "label": label, "vault_dir": vdir, "cycle_variant": cyc_var,
            "is_fortress": is_fort, "is_target": is_tgt, "is_target01": is_tgt01, "is_manual": is_man,
            "uses_storm_shield": uses_ss, "uses_dir_drift": uses_dd, "arm_badge": badge, "cells": cells,
        })
        arms_meta.append({
            "arm": arm, "vault_dir": vdir, "short": short, "label": label,
            "treasury_enabled": tr_on, "universe_name": univ_name, "cycle_variant": cyc_var,
            "is_fortress": is_fort, "is_target": is_tgt, "is_target01": is_tgt01, "is_manual": is_man,
            "uses_storm_shield": uses_ss, "uses_dir_drift": uses_dd,
            "target_bps_by_tier": TARGET_BPS_BY_ARM.get(arm, {}), "arm_badge": badge, "symbols": list(universe_any(arm)),
        })

    out["portfolios"] = ports
    out["active_arms"] = active_arms
    out["active_tiers"] = active_tiers
    out["matrix_dims"] = {"arms": len(active_arms), "tiers": len(active_tiers), "portfolios": len(active_arms) * len(active_tiers)}
    out["uptime_secs"] = _i(raw.get("uptime_secs")) if raw.get("uptime_secs") is not None else round(_f(raw.get("elapsed_h")) * 3600.0)
    out["unlimited_runtime"] = bool(raw.get("unlimited_runtime", True))
    out["global_drain_mode"] = bool(raw.get("global_drain_mode", False))
    out["total_open_positions"] = _i(raw.get("total_open_positions")) if raw.get("total_open_positions") is not None else sum(_i(p.get("active_slots")) for p in ports)
    out["cycle_totals"] = compute_cycle_totals(ports, raw.get("cycle_totals"))
    out["m_cum"] = raw.get("m_cum_ref", M_CUM_V4)
    out["t_crit"] = raw.get("t_crit_ref", T_CRIT_V4)
    out["server_health"] = raw.get("health", {})
    out["universes"] = {a: list(universe_any(a)) for a in active_arms}
    out["arms_meta"] = arms_meta
    out["tiers_meta"] = [
        {"tier": t, "label": _TIER_META_MAP[t][0], "w0_usd": float(_TIER_META_MAP[t][1]), "w0_e8": _TIER_META_MAP[t][1] * E8}
        for t in active_tiers
    ]
    out["ts_ns"] = max(ts_cands, default=0)
    out["heatmap"] = heatmap
    return out


def _build_audit_json(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "classification": raw.get("classification"), "m_cum": raw.get("m_cum_ref", M_CUM_V4), "t_crit": raw.get("t_crit_ref", T_CRIT_V4),
        "m_cum_ref": raw.get("m_cum_ref", M_CUM_V4), "t_crit_ref": raw.get("t_crit_ref", T_CRIT_V4),
        "active_arms": raw.get("active_arms"), "active_tiers": raw.get("active_tiers"), "run_id": raw.get("run_id"),
        "status": raw.get("status"), "utc_now": raw.get("utc_now"), "events_processed": raw.get("events_processed"),
        "global_max_abs_drift_e8": raw.get("global_max_abs_drift_e8"), "vaults_health": raw.get("vaults_health"),
        "differentials": raw.get("differentials"), "goal_100_to_150": raw.get("goal_100_to_150"),
        "feeder_health": raw.get("feeder_health"), "post_close_summary": raw.get("post_close_summary"),
        "mid_e8_coverage": raw.get("mid_e8_coverage"), "l5_bv01_present": raw.get("l5_bv01_present"),
        "l5_bv01_total": raw.get("l5_bv01_total"), "rss_kib": raw.get("rss_kib"),
        "bg01_events": raw.get("bg01_events"), "bg01_1t": raw.get("bg01_1t"), "flight_bb": raw.get("flight_bb"),
        "summary_meta": {
            "mode": raw.get("mode"), "status": raw.get("status"), "run_id": raw.get("run_id"),
            "pulses": raw.get("pulses"), "pulse_seq": raw.get("pulse_seq"), "elapsed_h": raw.get("elapsed_h"),
            "target_h": raw.get("target_h"), "progress_pct": raw.get("progress_pct"),
            "uptime_secs": raw.get("uptime_secs"), "unlimited_runtime": raw.get("unlimited_runtime"),
            "global_drain_mode": raw.get("global_drain_mode"), "total_open_positions": raw.get("total_open_positions"),
            "cycle_totals": raw.get("cycle_totals"), "banner": raw.get("banner"),
        },
        "uptime_secs": raw.get("uptime_secs"), "unlimited_runtime": raw.get("unlimited_runtime"),
        "global_drain_mode": raw.get("global_drain_mode"), "total_open_positions": raw.get("total_open_positions"),
        "cycle_totals": raw.get("cycle_totals"),
        "server_health": raw.get("health"), "health": raw.get("health"),
    }
