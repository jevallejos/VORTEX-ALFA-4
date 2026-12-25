"""Module B — Cycle Flush Anatomy (RC-01), Fondo 1/5 Stepper & RC-02 Extrema."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from . import ARM_FAMILY, ARM_ORDER, CYCLE_V2_ARMS, E8, REF_ARMS, TIERS, TIER_W0_USD
from .loader_v431 import safe_float, safe_int

NON_REF_ARMS: tuple[str, ...] = tuple(a for a in ARM_ORDER if a not in REF_ARMS)
MANUAL_ARM_ORDER: tuple[str, ...] = ("M3Manual", "M5Manual", "M4Manual")
HIGHLIGHT_MACRO_ARMS: frozenset[str] = frozenset({
    "M3CycleV2", "M3TargetV3", "M5HeavyCycleV2", "M5HeavyTargetV3",
    "M4FortressV3", "M4TargetV3", "M4TargetV4",
})
ACK_KEYS: tuple[str, ...] = ("ManualPositionClose", "ManualCycleFlush", "SetManualTarget", "other")
DIAG_FIELDS: tuple[str, ...] = (
    "arm", "tier", "peak_bps_wbase", "bps_short_of_target",
    "peak_t_plus_h", "cycle_min_realizable_gain_usd", "current_cycle_mtm_pct",
)
EPS_GAIN_USD = 1e-6


def _r(val: float, nd: int = 4) -> float:
    return round(val, nd) if math.isfinite(val) else 0.0


def _pct(num: float, den: float, nd: int = 2) -> float | None:
    return _r(100.0 * num / den, nd) if den > 0.0 and math.isfinite(num) and math.isfinite(den) else None


def _mean(vals: list[float], nd: int = 4) -> float | None:
    return _r(sum(vals) / len(vals), nd) if vals else None


def _quantile(vals: list[float], q: float, nd: int = 4) -> float | None:
    if not vals:
        return None
    s = sorted(vals)
    pos = max(0.0, min(1.0, q)) * (len(s) - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(s) - 1)
    return _r(s[lo] + (s[hi] - s[lo]) * (pos - lo), nd)


def _snap_vl_usd(snap: dict[str, Any]) -> float:
    return safe_int((snap.get("cycle_flush") or {}).get("vault_locked_e8")) / E8


def _sum_usd(rows: list[dict[str, Any]], key: str) -> float:
    return sum(safe_int(r.get(key)) for r in rows) / E8


def _open_contrib(rows: list[dict[str, Any]], tot_np_usd: float) -> dict[str, Any]:
    np_u = _sum_usd(rows, "net_post_e8")
    return {
        "count": len(rows), "net_post_usd": _r(np_u, 4), "net_post_share_pct": _pct(np_u, tot_np_usd, 2),
        "vault_transfer_usd": _r(_sum_usd(rows, "vault_transfer_e8"), 4),
        "taker_fee_usd": _r(_sum_usd(rows, "taker_fee_paid_at_flush_e8"), 4),
    }


def _agg_flush_group(rows: list[dict[str, Any]], uptime_days: float, vl_latest_usd: float | None, realized_net_usd: float | None, extra: dict[str, Any]) -> dict[str, Any]:
    """Compute exact RC-01 flush decomposition, open-leg split, and vault efficiency."""
    n = len(rows)
    intervals_min = [safe_float(r.get("cycle_elapsed_secs")) / 60.0 for r in rows]
    z_rows = [r for r in rows if safe_int(r.get("open_count_at_flush")) == 0]
    g_rows = [r for r in rows if safe_int(r.get("open_count_at_flush")) > 0]
    n_z, n_g = len(z_rows), len(g_rows)
    open_cnts = [safe_int(r.get("open_count_at_flush")) for r in rows]
    legs_tot = sum(open_cnts)
    fg_u, rc_u, tf_u = _sum_usd(rows, "flush_gross_e8"), _sum_usd(rows, "actual_red_cost_e8"), _sum_usd(rows, "taker_fee_paid_at_flush_e8")
    op_u, np_u, vt_u, cr_u = _sum_usd(rows, "cycle_op_gain_e8"), _sum_usd(rows, "net_post_e8"), _sum_usd(rows, "vault_transfer_e8"), _sum_usd(rows, "capital_retained_e8")
    max_err_e8 = max(
        (abs((safe_int(r.get("flush_gross_e8")) - safe_int(r.get("taker_fee_paid_at_flush_e8")))
             - (safe_int(r.get("net_post_e8")) - safe_int(r.get("cycle_op_gain_e8")))) for r in rows),
        default=0,
    )
    vl_cmp = vl_latest_usd if vl_latest_usd is not None else vt_u
    return {
        **extra, "cyc_count": n, "cycles_per_day": _r(n / uptime_days, 3),
        "mean_interval_min": _mean(intervals_min, 2), "median_interval_min": _quantile(intervals_min, 0.5, 2),
        "zero_open_count": n_z, "zero_open_pct": _pct(n_z, n, 2),
        "ge1_open_count": n_g, "ge1_open_pct": _pct(n_g, n, 2),
        "open_count_mean": _r(legs_tot / n, 3) if n > 0 else 0.0, "open_count_max": max(open_cnts, default=0),
        "ge1_open_count_mean": _r(legs_tot / n_g, 3) if n_g > 0 else 0.0,
        "reds_closed_total": sum(safe_int(r.get("reds_closed")) for r in rows),
        "greens_closed_total": sum(safe_int(r.get("green_count_at_flush")) for r in rows),
        "open_legs_closed_total": legs_tot,
        "rc01_ticket_usd": {
            "flush_gross_usd": _r(fg_u, 4), "actual_red_cost_usd": _r(rc_u, 4), "taker_fee_usd": _r(tf_u, 4),
            "cycle_op_gain_usd": _r(op_u, 4), "net_post_usd": _r(np_u, 4), "vault_transfer_usd": _r(vt_u, 4),
            "capital_retained_usd": _r(cr_u, 4), "rc01_identity_max_abs_err_e8": max_err_e8,
            "taker_fee_pct_of_net_post": _pct(tf_u, np_u, 2), "taker_fee_pct_of_vl": _pct(tf_u, vt_u, 2),
        },
        "vault_efficiency": {
            "vault_locked_latest_usd": _r(vl_latest_usd, 4) if vl_latest_usd is not None else None,
            "realized_net_usd": _r(realized_net_usd, 4) if realized_net_usd is not None else None,
            "vault_eff_vs_realized_pct": _pct(vl_cmp, realized_net_usd, 2) if realized_net_usd is not None else None,
            "vault_eff_vs_net_post_pct": _pct(vt_u, np_u, 2), "vault_eff_vs_op_gain_pct": _pct(vt_u, op_u, 2),
        },
        "zero_open_contrib": _open_contrib(z_rows, np_u),
        "ge1_open_contrib": _open_contrib(g_rows, np_u),
    }


def _build_flush_decomposition(flushes: list[dict[str, Any]], snaps_by_key: dict[tuple[str, str], dict[str, Any]], uptime_days: float) -> dict[str, Any]:
    """Build Section 1 decomposition across global, family, arm, arm-tier, and target_bps."""
    by_at: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    by_arm: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_fam: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_tbps: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for f in flushes:
        arm, tier = str(f.get("arm") or ""), str(f.get("tier") or "")
        by_at[(arm, tier)].append(f); by_arm[arm].append(f)
        by_fam[str(f.get("family") or ARM_FAMILY.get(arm, ""))].append(f)
        by_tbps[safe_int(f.get("target_bps"))].append(f)

    non_ref = [snaps_by_key[(a, t)] for a in NON_REF_ARMS for t in TIERS if (a, t) in snaps_by_key]
    flushed_sn = [s for s in non_ref if (str(s.get("arm")), str(s.get("tier"))) in by_at]
    vl_all_e8 = sum(safe_int((s.get("cycle_flush") or {}).get("vault_locked_e8")) for s in non_ref)
    vt_all_e8 = sum(safe_int(f.get("vault_transfer_e8")) for f in flushes)
    real_non_ref = sum(safe_int(s.get("realized_net_e8")) for s in non_ref) / E8
    real_flushed = sum(safe_int(s.get("realized_net_e8")) for s in flushed_sn) / E8

    global_blk = _agg_flush_group(
        flushes, uptime_days, vl_all_e8 / E8, real_non_ref,
        {"scope": "global", "flushed_portfolios_count": len(flushed_sn),
         "zero_flush_non_ref_portfolios_count": len(non_ref) - len(flushed_sn),
         "flushed_vl_vs_latest_vl_diff_e8": vt_all_e8 - vl_all_e8},
    )
    global_blk["vault_efficiency"]["flushed_29_realized_net_usd"] = _r(real_flushed, 4)
    global_blk["vault_efficiency"]["vault_eff_vs_flushed_29_realized_pct"] = _pct(vl_all_e8 / E8, real_flushed, 2)

    def _sn_agg(rows: list[dict[str, Any]], sns: list[dict[str, Any]], ex: dict[str, Any]) -> dict[str, Any]:
        return _agg_flush_group(rows, uptime_days, sum(_snap_vl_usd(s) for s in sns), sum(safe_int(s.get("realized_net_e8")) for s in sns) / E8, ex)

    fam_rows = [_sn_agg(by_fam.get(fam, []), fsn, {"family": fam, "non_ref_portfolios": len(fsn)})
                for fam in ("M3", "M5", "M4") for fsn in ([s for s in non_ref if ARM_FAMILY.get(str(s.get("arm"))) == fam],)]
    arm_rows = [_sn_agg(by_arm.get(arm, []), asn, {"family": ARM_FAMILY[arm], "arm": arm, "portfolios_flushed": sum(1 for t in TIERS if (arm, t) in by_at)})
                for arm in NON_REF_ARMS for asn in ([snaps_by_key[(arm, t)] for t in TIERS if (arm, t) in snaps_by_key],)]
    at_rows = [
        _agg_flush_group(by_at[(arm, tier)], uptime_days, _snap_vl_usd(s) if s else None,
                         safe_int(s.get("realized_net_e8")) / E8 if s else None, {"family": ARM_FAMILY[arm], "arm": arm, "tier": tier})
        for arm in NON_REF_ARMS for tier in TIERS if (arm, tier) in by_at for s in (snaps_by_key.get((arm, tier)),)
    ]
    tbps_rows = [_agg_flush_group(by_tbps[tb], uptime_days, None, None, {"target_bps": tb}) for tb in sorted(by_tbps)]
    return {"global": global_blk, "by_family": fam_rows, "by_arm": arm_rows, "by_arm_tier": at_rows, "by_target_bps": tbps_rows}


def _manual_rollup(f15: float, vl: float, real: float, cyc: int, acks: dict[str, int], reimb: float, extra: dict[str, Any]) -> dict[str, Any]:
    return {
        **extra, "manual_reserve_usd": _r(f15, 4), "vault_locked_usd": _r(vl, 4),
        "protected_total_usd": _r(f15 + vl, 4), "realized_net_usd": _r(real, 4),
        "f15_pct_of_realized": _pct(f15, real, 2), "protected_pct_of_realized": _pct(f15 + vl, real, 2),
        "cycles_completed": cyc, "ack_counts": acks, "reserve_reimbursed_usd": _r(reimb, 4),
    }


def _build_manual_stepper(dataset: dict[str, Any], snaps_by_key: dict[tuple[str, str], dict[str, Any]]) -> dict[str, Any]:
    """Build Section 2 Fondo 1/5 accounting and chronological SetManualTarget Stepper timeline."""
    first_ts = safe_int(dataset["meta"].get("first_ts_ns"))
    acks = sorted(
        dataset["events_by_type"]["manual_command_ack"],
        key=lambda a: (safe_int(a.get("ts_ns")), str(a.get("arm") or ""), str(a.get("tier") or "")),
    )
    ack_by_at: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: {k: 0 for k in ACK_KEYS})
    reimb_by_at: dict[tuple[str, str], int] = defaultdict(int)
    seq_by_at: dict[tuple[str, str], list[int]] = defaultdict(list)
    timeline: list[dict[str, Any]] = []
    for a in acks:
        arm, tier, act = str(a.get("arm") or ""), str(a.get("tier") or ""), str(a.get("action") or "other")
        ack_by_at[(arm, tier)][act if act in ACK_KEYS[:-1] else "other"] += 1
        reimb_by_at[(arm, tier)] += safe_int(a.get("reserve_reimbursed_e8"))
        if act == "SetManualTarget":
            tb, ts_ns = safe_int(a.get("target_bps_after")), safe_int(a.get("ts_ns"))
            seq_by_at[(arm, tier)].append(tb)
            timeline.append({
                "ts_ns": ts_ns, "t_plus_min": _r((ts_ns - first_ts) / 60_000_000_000.0, 2),
                "family": ARM_FAMILY.get(arm, ""), "arm": arm, "tier": tier, "target_bps_after": tb,
                "cycles_completed": safe_int(a.get("cycles_completed")),
                "manual_reserve_after_usd": _r(safe_int(a.get("manual_reserve_after_e8")) / E8, 4),
            })

    by_at_rows, by_arm_rows = [], []
    tot_f15 = tot_vl = tot_real = tot_reimb = 0.0
    tot_cyc, tot_acks = 0, {k: 0 for k in ACK_KEYS}
    for arm in MANUAL_ARM_ORDER:
        a_f15 = a_vl = a_real = a_reimb = 0.0
        a_cyc, a_acks = 0, {k: 0 for k in ACK_KEYS}
        for tier in TIERS:
            s = snaps_by_key.get((arm, tier)) or {}
            f15, vl = safe_int(s.get("manual_reserve_e8")) / E8, _snap_vl_usd(s)
            real, cyc = safe_int(s.get("realized_net_e8")) / E8, safe_int(s.get("cycles_completed"))
            reimb, cnts, seq = reimb_by_at[(arm, tier)] / E8, dict(ack_by_at[(arm, tier)]), seq_by_at[(arm, tier)]
            a_f15 += f15; a_vl += vl; a_real += real; a_cyc += cyc; a_reimb += reimb
            for k in ACK_KEYS:
                a_acks[k] += cnts[k]
            row = _manual_rollup(f15, vl, real, cyc, cnts, reimb, {"family": ARM_FAMILY[arm], "arm": arm, "tier": tier})
            row.update({
                "manual_win_mod5": safe_int(s.get("manual_win_mod5")),
                "final_target_bps": safe_int(s.get("target_bps")),
                "stepper_summary": {
                    "steps_count": len(seq), "initial_target_bps": seq[0] if seq else None,
                    "intermediate_target_bps": seq[1:-1] if len(seq) > 2 else [],
                    "final_target_bps": seq[-1] if seq else None, "path": " -> ".join(str(x) for x in seq),
                },
            })
            by_at_rows.append(row)
        tot_f15 += a_f15; tot_vl += a_vl; tot_real += a_real; tot_cyc += a_cyc; tot_reimb += a_reimb
        for k in ACK_KEYS:
            tot_acks[k] += a_acks[k]
        by_arm_rows.append(_manual_rollup(a_f15, a_vl, a_real, a_cyc, a_acks, a_reimb, {"family": ARM_FAMILY[arm], "arm": arm}))
    totals = _manual_rollup(tot_f15, tot_vl, tot_real, tot_cyc, tot_acks, tot_reimb, {"scope": "manual_all"})
    return {"totals": totals, "by_arm": by_arm_rows, "by_arm_tier": by_at_rows, "stepper_timeline": timeline}


def _rc02_closed_stats(rows: list[dict[str, Any]], extra: dict[str, Any]) -> dict[str, Any]:
    """Compute RC-02 1 Hz extrema, Pain/Gain ratio, and target overshoot on closed cycles."""
    peaks, mins, pains, overs = [], [], [], []
    for r in rows:
        pk_e8, mn_e8 = safe_int(r.get("cycle_peak_realizable_gain_e8")), safe_int(r.get("cycle_min_realizable_gain_e8"))
        gain_u = safe_int(r.get("net_post_e8")) / E8
        w0_e8 = int(round(TIER_W0_USD.get(str(r.get("tier") or ""), 100.0) * E8))
        w_base_e8 = max(w0_e8, safe_int(r.get("cycle_start_w_op_e8")))
        tgt_gain_e8 = (w_base_e8 * safe_int(r.get("target_bps"))) // 10_000
        peaks.append(pk_e8 / E8)
        mins.append(mn_e8 / E8)
        pains.append(abs(mn_e8 / E8) / max(gain_u, EPS_GAIN_USD))
        overs.append((pk_e8 - tgt_gain_e8) / max(w_base_e8, 1) * 10_000.0)
    return {
        **extra, "cyc_count": len(rows),
        "peak_realizable_gain_usd": {"mean": _mean(peaks, 4), "median": _quantile(peaks, 0.5, 4), "max": _r(max(peaks), 4) if peaks else None},
        "min_realizable_gain_usd": {"mean": _mean(mins, 4), "median": _quantile(mins, 0.5, 4), "worst": _r(min(mins), 4) if mins else None},
        "pain_gain_ratio": {"median": _quantile(pains, 0.5, 3), "mean": _mean(pains, 3), "p90": _quantile(pains, 0.9, 3), "max": _r(max(pains), 3) if pains else None},
        "peak_overshoot_bps": {"median": _quantile(overs, 0.5, 3), "mean": _mean(overs, 3), "max": _r(max(overs), 3) if overs else None},
    }


def _build_rc02_active_and_stuck(dataset: dict[str, Any], snaps_by_key: dict[tuple[str, str], dict[str, Any]]) -> dict[str, Any]:
    """Audit RC-02 1 Hz extrema and target near-misses across all 52 non-Ref snapshots."""
    first_ts = safe_int(dataset["meta"].get("first_ts_ns"))
    all_52: list[dict[str, Any]] = []
    for arm in NON_REF_ARMS:
        for tier in TIERS:
            s = snaps_by_key.get((arm, tier))
            if not s:
                continue
            cf = s.get("cycle_flush") or {}
            w0_u = TIER_W0_USD[tier]
            w_base_u = max(w0_u, safe_int(s.get("cycle_start_w_op_e8")) / E8)
            pk_u, mn_u = safe_int(s.get("cycle_peak_realizable_gain_e8")) / E8, safe_int(s.get("cycle_min_realizable_gain_e8")) / E8
            pk_ts, raw_tbps, cyc = safe_int(s.get("cycle_peak_ts_ns")), safe_int(s.get("target_bps")), safe_int(s.get("cycles_completed"))
            eff_tbps = 100 if arm in CYCLE_V2_ARMS else raw_tbps
            pk_bps = pk_u / w_base_u * 10_000.0
            all_52.append({
                "family": ARM_FAMILY[arm], "arm": arm, "tier": tier,
                "is_highlight_macro": arm in HIGHLIGHT_MACRO_ARMS, "is_stuck_zero_cyc": cyc == 0,
                "cycles_completed": cyc, "active_cycle_elapsed_h": _r(safe_float(cf.get("cycle_elapsed_h")), 3),
                "w0_usd": w0_u, "cycle_start_w_op_usd": _r(w_base_u, 4),
                "cycle_peak_realizable_gain_usd": _r(pk_u, 4), "peak_pct_w0": _r(100.0 * pk_u / w0_u, 4),
                "peak_bps_wbase": _r(pk_bps, 2), "target_bps_raw": raw_tbps, "target_bps": eff_tbps,
                "target_ref_kind": "CycleV2_Gmin_100bp" if arm in CYCLE_V2_ARMS else "TargetMtmAll_bps",
                "pct_of_target_reached": _pct(pk_bps, float(eff_tbps), 2), "bps_short_of_target": _r(eff_tbps - pk_bps, 2),
                "peak_t_plus_h": _r(max(0.0, (pk_ts - first_ts) / 3_600_000_000_000.0), 3) if pk_ts > 0 else None,
                "cycle_min_realizable_gain_usd": _r(mn_u, 4), "current_cycle_mtm_pct": _r(safe_float(s.get("cycle_mtm_pct")), 4),
                "vault_locked_usd": _r(_snap_vl_usd(s), 4),
            })

    stuck_zero = [r for r in all_52 if r["is_stuck_zero_cyc"]]
    v3_100 = sorted([r for r in stuck_zero if r["arm"] in ("M3TargetV3", "M5HeavyTargetV3", "M4TargetV3", "M4TargetV4") and r["target_bps"] == 100], key=lambda r: r["bps_short_of_target"])
    v4_300 = sorted([r for r in stuck_zero if r["arm"] == "M4TargetV4" and r["target_bps"] == 300], key=lambda r: r["bps_short_of_target"])
    v2_breached = [r for r in stuck_zero if r["arm"] in CYCLE_V2_ARMS and r["bps_short_of_target"] <= 0.0]
    pick = lambda rows: [{k: r[k] for k in DIAG_FIELDS} for r in rows]
    return {
        "all_52_non_ref": all_52, "highlight_macro_targets": [r for r in all_52 if r["is_highlight_macro"]],
        "stuck_zero_cyc": stuck_zero,
        "near_miss_diagnosis": {
            "v3_100bp_zero_cyc_count": len(v3_100),
            "v3_100bp_closest_short_bps": v3_100[0]["bps_short_of_target"] if v3_100 else None,
            "v3_100bp_closest_portfolio": f"{v3_100[0]['arm']}:{v3_100[0]['tier']}" if v3_100 else None,
            "v3_100bp_zero_cyc_detail": pick(v3_100), "v4_300bp_zero_cyc_count": len(v4_300),
            "v4_300bp_zero_cyc_detail": pick(v4_300), "cyclev2_breached_100bp_locked_24h": pick(v2_breached),
        },
    }


def run_mod_b(dataset: dict[str, Any]) -> dict[str, Any]:
    """Execute Module B forensic anatomy: RC-01 flushes, Fondo 1/5 Stepper, RC-02 extrema."""
    flushes = list(dataset["events_by_type"]["cycle_flush"])
    uptime_secs = max(safe_int(dataset["meta"].get("uptime_secs")), 1)
    uptime_days = uptime_secs / 86_400.0
    snaps = dataset["latest_state"].get("snapshots") or []
    snaps_by_key = {(str(s.get("arm") or ""), str(s.get("tier") or "")): s for s in snaps}
    by_arm_fl: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for f in flushes:
        by_arm_fl[str(f.get("arm") or "")].append(f)
    return {
        "meta": {
            "uptime_secs": uptime_secs, "uptime_h": _r(uptime_secs / 3600.0, 4),
            "uptime_days": _r(uptime_days, 4), "total_cycle_flushes": len(flushes),
            "manual_acks_total": len(dataset["events_by_type"]["manual_command_ack"]),
            "non_ref_portfolios": sum(1 for a in NON_REF_ARMS for t in TIERS if (a, t) in snaps_by_key),
        },
        "flush_decomposition": _build_flush_decomposition(flushes, snaps_by_key, uptime_days),
        "manual_fondo_and_stepper": _build_manual_stepper(dataset, snaps_by_key),
        "rc02_closed_cycles": {
            "global": _rc02_closed_stats(flushes, {"scope": "global"}),
            "by_arm": [_rc02_closed_stats(by_arm_fl[a], {"family": ARM_FAMILY[a], "arm": a}) for a in NON_REF_ARMS if by_arm_fl.get(a)],
        },
        "rc02_active_and_stuck": _build_rc02_active_and_stuck(dataset, snaps_by_key),
    }
