"""Module 3 (112.44h Audit): V4.4 Leader Stress, Longitudinal 42h->112h, CRIT & Mechanisms."""

from __future__ import annotations

import math
from typing import Any

from lab_v44_master42h.loader_42h import round_clean, safe_float, safe_int

from . import (
    E8, INTERMEDIATE_CUT_HOURS, M_CUM_LIVE, NO_TOUCH_PROD_HOST,
    OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, T_CRIT_V4, usd_e8,
)

TIERS = ("Tier100", "Tier200", "Tier1000", "Tier2000")
TIER_W0_E8 = {t: w * E8 for t, w in (("Tier100", 100), ("Tier200", 200), ("Tier1000", 1000), ("Tier2000", 2000))}
MATRIX_SCOPES = (("ALL", "All"), ("M3", "All"), ("M5", "All"), ("M4", "All"), ("ALL", "Small"), ("ALL", "Large"))
OPT1_STRATS = (
    "REF_ACTUAL", "REF_PURE__OPT1_STATIC_HWM_OPW", "REF_PURE__OPT1_DYNAMIC_HWM_OPW", "REF_PURE__OPT1_STATIC_HWM_MTM",
    "REF_PURE__FLAT_V15_HWM_OPW", "V2_ACTUAL", "V2_NOCYCLE__OPT1_STATIC_HWM_OPW", "V2_NOCYCLE__OPT1_DYNAMIC_HWM_OPW",
    "V2_NOCYCLE__OPT1_STATIC_HWM_MTM", "V2_NOCYCLE__FLAT_V15_HWM_OPW",
    "HYB_BASE_VOLCAP_NOL2__OPT1_STATIC_HWM_OPW", "HYB_BASE_VOLCAP_L2A__OPT1_STATIC_HWM_OPW",
)
V15_STRATS = ("REF_ACTUAL", "REF_PURE_V15_HWM", "REF_PURE_V15_RAW", "REF_PURE_PCT20_HWM", "V2_ACTUAL", "V2_NOCYCLE_V15_HWM", "V2_NOCYCLE_V15_RAW", "V2_NOCYCLE_PCT20_HWM")
PARITY_PAIRS = (
    ("REF_ACTUAL", "REF_ACTUAL", "REF_ACTUAL"), ("V2_ACTUAL", "V2_ACTUAL", "V2_ACTUAL"),
    ("REF_PURE_FLAT_vs_V15_HWM", "REF_PURE_V15_HWM", "REF_PURE__FLAT_V15_HWM_OPW"),
    ("REF_NOVAULT_FLAT_vs_V15_HWM", "REF_NOVAULT_V15_HWM", "REF_NOVAULT__FLAT_V15_HWM_OPW"),
    ("V2_NOCYCLE_FLAT_vs_V15_HWM", "V2_NOCYCLE_V15_HWM", "V2_NOCYCLE__FLAT_V15_HWM_OPW"),
)
PARITY_FIELDS = ("e_mtm_e8", "e_mtm_net_e8", "op_wallet_e8", "vault_locked_e8", "realized_net_e8", "open_upnl_e8")


def _rc(val: Any, digits: int = 4) -> float:
    return round_clean(safe_float(val), digits)


def _scan_t_nw6(obj: Any, t_crit: float) -> tuple[int, int, float]:
    """Recursively count t_nw6 cells, passing count (>= t_crit), and max |t_nw6|."""
    if not isinstance(obj, (dict, list)):
        return 0, 0, 0.0
    tv = obj.get("t_nw6") if isinstance(obj, dict) else None
    is_num = isinstance(tv, (int, float)) and not isinstance(tv, bool) and math.isfinite(float(tv))
    at = abs(float(tv)) if is_num else 0.0
    cnt, passes, max_t = (1, int(at >= t_crit), at) if is_num else (0, 0, 0.0)
    for v in (obj.values() if isinstance(obj, dict) else obj):
        c, p, mt = _scan_t_nw6(v, t_crit)
        cnt, passes, max_t = cnt + c, passes + p, max(max_t, mt)
    return cnt, passes, round_clean(max_t, 4)


def _liqs_master(m: dict[str, Any]) -> int:
    tc = m.get("mod_c_universe_strk_l2a", {}).get("blackbox_and_strk_whiplash_autopsy", {}).get("trigger_counts") or {}
    return sum(safe_int(v) for k, v in tc.items() if str(k).startswith("isolated_liquidation|"))


def _srow(d90: dict[str, Any], d112: dict[str, Any], full: bool) -> dict[str, Any]:
    row = {"e_mtm_90h_usd": _rc(d90["e_mtm_net_usd"]), "e_mtm_112h_usd": _rc(d112["e_mtm_net_usd"]), "vl_112h_usd": _rc(d112["vault_locked_usd"]), "vl_surv_112h_usd": _rc(d112.get("vl_surviving_after_liq_usd")), "min_opw_pct_112h": _rc(d112["min_opw_pct_w0"])}
    if full:
        row.update({"delta_90_to_112_usd": _rc(safe_float(d112["e_mtm_net_usd"]) - safe_float(d90["e_mtm_net_usd"])), "vl_90h_usd": _rc(d90["vault_locked_usd"]), "vl_surv_90h_usd": _rc(d90.get("vl_surviving_after_liq_usd"))})
    return row


def _build_leader_stress(v15_90: dict[str, Any], v15_112: dict[str, Any], opt1_90: dict[str, Any], opt1_112: dict[str, Any], m88: dict[str, Any], m112: dict[str, Any]) -> dict[str, Any]:
    """Audit V4.4 provisional leader under +17 liqs, VL_surv, V2NC vs RefP reversal, and parity."""
    o90, o112 = opt1_90["simulations_e8"]["by_family_scale"], opt1_112["simulations_e8"]["by_family_scale"]
    v90, v112 = v15_90["simulations_e8"]["by_family_scale"], v15_112["simulations_e8"]["by_family_scale"]
    matrices = {f"{fam}_{sc}": {"opt1_strategies": {st: _srow(o90[fam][sc][st], o112[fam][sc][st], True) for st in OPT1_STRATS}, "v15_strategies": {st: _srow(v90[fam][sc][st], v112[fam][sc][st], False) for st in V15_STRATS}} for fam, sc in MATRIX_SCOPES}

    hwm_duels, all90, all112 = opt1_112["stats_and_duels"]["hwm_mtm_vs_hwm_opw_duels"], o90["ALL"]["All"], o112["ALL"]["All"]
    vl_by_base: dict[str, Any] = {}
    for base, pfx, dk in (("Ref_Pure", "REF_PURE__", "REF_PURE__OPT1_STATIC_MTM_vs_OPW"), ("V2_NoCycle", "V2_NOCYCLE__", "V2_NOCYCLE__OPT1_STATIC_MTM_vs_OPW")):
        mtm90, mtm112 = safe_float(all90[f"{pfx}OPT1_STATIC_HWM_MTM"]["vl_surviving_after_liq_usd"]), safe_float(all112[f"{pfx}OPT1_STATIC_HWM_MTM"]["vl_surviving_after_liq_usd"])
        da, variants = hwm_duels[dk]["by_family_scale"]["ALL"]["All"], {}
        for var in ("OPT1_STATIC_HWM_OPW", "OPT1_DYNAMIC_HWM_OPW", "FLAT_V15_HWM_OPW", "OPT1_STATIC_HWM_MTM"):
            s90, s112 = safe_float(all90[f"{pfx}{var}"]["vl_surviving_after_liq_usd"]), safe_float(all112[f"{pfx}{var}"]["vl_surviving_after_liq_usd"])
            variants[var] = {"vl_surv_90h_usd": _rc(s90), "vl_surv_112h_usd": _rc(s112), "delta_90_to_112_usd": _rc(s112 - s90), "vs_hwm_mtm_112h_usd": _rc(s112 - mtm112), "vl_total_112h_usd": _rc(all112[f"{pfx}{var}"]["vault_locked_usd"])}
        vl_by_base[base] = {"variants": variants, "hwm_mtm_90h_usd": _rc(mtm90), "hwm_mtm_112h_usd": _rc(mtm112), "mtm_skipped_cnt": safe_int(da["mtm_skipped_mtm_cnt"]), "mtm_skipped_usd": _rc(da["mtm_skipped_mtm_usd"]), "opw_deposits_below_mtm_w0": safe_int(da["opw_deposits_below_mtm_w0"])}

    duel90 = v15_90["benchmarks_and_stats"]["direct_duel_v2_nocycle_vs_ref_pure"]["V15_HWM"]["by_family_scale_slice"]
    duel112 = v15_112["benchmarks_and_stats"]["direct_duel_v2_nocycle_vs_ref_pure"]["V15_HWM"]["by_family_scale_slice"]
    fam_rev: dict[str, Any] = {}
    for fam in ("M3", "M5", "M4", "ALL"):
        rp112, v2112, ra112 = (safe_float(o112[fam]["All"][k]["e_mtm_net_usd"]) for k in ("REF_PURE__OPT1_STATIC_HWM_OPW", "V2_NOCYCLE__OPT1_STATIC_HWM_OPW", "REF_ACTUAL"))
        d112_f, d112_xs = duel112[fam]["All"]["Full"], duel112[fam]["All"]["Ex-STRK"]
        fam_rev[fam] = {
            "ref_pure_112h_usd": _rc(rp112), "v2_nocycle_112h_usd": _rc(v2112), "ref_actual_112h_usd": _rc(ra112),
            "v2_minus_ref_pure_90h_usd": _rc(duel90[fam]["All"]["Full"]["delta_e_mtm_usd"]), "v2_minus_ref_pure_112h_usd": _rc(d112_f["delta_e_mtm_usd"]),
            "v2_minus_ref_pure_112h_ex_strk_usd": _rc(d112_xs["delta_e_mtm_usd"]), "v2_minus_ref_pure_112h_ex_thin_usd": _rc(duel112[fam]["All"]["Ex-THIN"]["delta_e_mtm_usd"]),
            "t_nw6_112h_full": _rc(d112_f["t_nw6"]), "t_nw6_112h_ex_strk": _rc(d112_xs["t_nw6"]),
            "ref_pure_dominates_v2_nocycle": bool(rp112 > v2112), "ref_pure_dominates_ref_actual": bool(rp112 > ra112), "ref_actual_minus_ref_pure_112h_usd": _rc(ra112 - rp112),
        }

    da_all = opt1_112["hybrid_volcap_audit"]["v2_vs_ref_decomposition"]["by_family_slice"]["ALL"]
    decomp = {sl: {"volcap120_direct_usd": _rc(da_all[sl]["volcap120_direct_usd"]), "antistub_hyper1200_direct_usd": _rc(da_all[sl]["antistub_hyper1200_direct_usd"]), "slot_phase_path_residual_usd": _rc(da_all[sl]["slot_phase_path_residual_usd"]), "total_v2_minus_ref_pure_usd": _rc(da_all[sl]["total_v2_minus_ref_pure_usd"]), "identity_diff_e8": safe_int(da_all[sl]["identity_diff_e8"])} for sl in ("Full", "Ex-STRK", "Ex-THIN")}
    l2a90, l2b90 = v15_90["counterfactual_autopsy"]["ref_l2a"]["summary"], v15_90["counterfactual_autopsy"]["ref_l2b"]["summary"]
    l2a112, l2b112 = v15_112["counterfactual_autopsy"]["ref_l2a"]["summary"], v15_112["counterfactual_autopsy"]["ref_l2b"]["summary"]
    pdiffs = v15_112["benchmarks_and_stats"]["paired_differentials"]
    rp_ra, v2_v2a = pdiffs["REF_PURE_V15_HWM_vs_REF_ACTUAL"]["by_family_scale_slice"]["ALL"]["All"], pdiffs["V2_NOCYCLE_V15_HWM_vs_V2_ACTUAL"]["by_family_scale_slice"]["ALL"]["All"]["Full"]
    rp_flip = {
        "ref_pure_minus_ref_actual_90h_usd": _rc(safe_float(l2a90["delta_vs_actual_usd"]) + safe_float(l2b90["delta_vs_actual_usd"])),
        "ref_pure_minus_ref_actual_112h_usd": _rc(rp_ra["Full"]["delta_e_mtm_usd"]), "ref_pure_minus_ref_actual_112h_ex_strk_usd": _rc(rp_ra["Ex-STRK"]["delta_e_mtm_usd"]),
        "l2b_90h_usd": _rc(l2b90["delta_vs_actual_usd"]), "l2b_112h_usd": _rc(l2b112["delta_vs_actual_usd"]),
        "l2b_112h_by_arm_usd": {a: _rc(d["delta_vs_actual_usd"]) for a, d in sorted(l2b112["by_arm"].items())},
        "l2b_112h_open_eof": safe_int(l2b112["open_eof"]), "l2b_112h_count": safe_int(l2b112["count"]),
        "l2a_90h_usd": _rc(l2a90["delta_vs_actual_usd"]), "l2a_112h_usd": _rc(l2a112["delta_vs_actual_usd"]),
        "l2a_112h_by_symbol_usd": {s: _rc(d["delta_vs_actual_usd"]) for s, d in sorted(l2a112["by_symbol"].items())},
        "l2a_112h_hit_liq": safe_int(l2a112["hit_liq"]), "l2a_112h_count": safe_int(l2a112["count"]),
        "identity_diff_e8": (safe_int(l2a112["delta_vs_actual_e8"]) + safe_int(l2b112["delta_vs_actual_e8"])) - safe_int(rp_ra["Full"]["delta_e_mtm_e8"]),
        "v2_nocycle_minus_v2_actual_112h_usd": _rc(v2_v2a["delta_e_mtm_usd"]), "v2_nocycle_minus_v2_actual_t_nw6": _rc(v2_v2a["t_nw6"]),
    }

    rep_p, bp_v15, bp_opt = opt1_112["stats_and_duels"]["parity_vs_vault15_simple"], v15_112["simulations_e8"]["by_portfolio"], opt1_112["simulations_e8"]["by_portfolio"]
    indep_by_pair, indep_max, indep_checked = {}, 0, 0
    for label, kv, ko in PARITY_PAIRS:
        md, cnt = 0, 0
        for pk in sorted(set(bp_v15) & set(bp_opt)):
            if kv in bp_v15[pk] and ko in bp_opt[pk]:
                cnt += 1
                md = max([md, *(abs(safe_int(bp_v15[pk][kv][f]) - safe_int(bp_opt[pk][ko][f])) for f in PARITY_FIELDS if f in bp_v15[pk][kv] and f in bp_opt[pk][ko])])
        indep_by_pair[label] = {"portfolios_checked": cnt, "max_abs_diff_e8": md, "exact": md == 0}
        indep_max, indep_checked = max(indep_max, md), indep_checked + cnt
    bpath, l88, l112 = str(rep_p.get("baseline_path") or ""), _liqs_master(m88), _liqs_master(m112)
    dom = {f"ref_pure_leads_{f.lower()}_vs_v2_nocycle": fam_rev[f]["ref_pure_dominates_v2_nocycle"] for f in ("M3", "M5", "M4", "ALL")}
    dom["ref_pure_leads_m3_vs_ref_actual"] = fam_rev["M3"]["ref_pure_dominates_ref_actual"]
    return {
        "comparative_matrices": matrices,
        "vl_surviving_hwm_opw_vs_mtm": {"liqs_88h": l88, "liqs_112h": l112, "new_liqs_delta": l112 - l88, "by_base": vl_by_base},
        "ref_pure_vs_v2_nocycle_reversal": {"by_family": fam_rev, "decomposition_v2_minus_ref_pure": decomp, "ref_pure_vs_ref_actual_flip": rp_flip, "dominance_verdict": dom},
        "parity_audit_v15_vs_opt1_112h": {
            "reported_parity_exact_zero": bool(rep_p.get("all_exact_zero_diff")), "reported_max_abs_diff_e8": safe_int(rep_p.get("max_abs_diff_e8")),
            "reported_baseline_path": bpath, "stale_90h_baseline_confirmed": ("90h" in bpath.lower()),
            "independent_112h_exact_zero": indep_max == 0 and indep_checked > 0, "independent_112h_max_abs_diff_e8": indep_max,
            "independent_112h_pairs_checked": indep_checked, "independent_by_pair": indep_by_pair,
        },
    }


def _build_longitudinal(m42: dict[str, Any], m63: dict[str, Any], m88: dict[str, Any], m112: dict[str, Any], p63: dict[str, Any], p88: dict[str, Any], p112: dict[str, Any]) -> dict[str, Any]:
    """Build exact 4-checkpoint longitudinal progression (42.48h -> 63.18h -> 88.79h -> 112.44h)."""
    rows: list[dict[str, Any]] = []
    for label, m, p in (("42.48h", m42, None), ("63.18h", m63, p63), ("88.79h", m88, p88), ("112.44h", m112, p112)):
        meta, tel = m["meta"], m["mod_a_health_rss_t0"]["telemetry_17"]
        ev, dm = m["mod_f_synthesis_stats"]["epistemic_verdict"], m["mod_f_synthesis_stats"]["v44_decision_matrix"]
        gip = m["mod_f_synthesis_stats"]["global_inference_pairs"]
        pairs = gip if isinstance(gip, list) else list(gip.values())
        pe = m["mod_c_universe_strk_l2a"]["m4ref_small_vs_large_and_l2_audit"]["prune_emergency_audit"]
        l2a_m, l2b_m = (pe.get("by_action") or {}).get("emergency_taker_close") or {}, (pe.get("by_action") or {}).get("chronic_taker_close") or {}
        ap = p["mod_p1_antistub"]["antistub_join_and_population"] if p else None
        l2p = p["mod_p2_prune_emergency"]["l2a_vs_l2b_strict_audit"] if p else None
        rows.append({
            "checkpoint": label, "uptime_h": _rc(meta["uptime_h"]), "pulse_seq": safe_int(meta["pulse_seq"]), "trades_count": safe_int(meta["trades_count"]),
            "open_positions": safe_int(meta["total_open_positions"]), "cycles_global": safe_int((meta.get("cycle_totals") or {}).get("global")),
            "liqs_total": _liqs_master(m), "drift_e8": safe_int(meta["global_max_abs_drift_e8"]), "cert_passed": safe_int(tel["passed_count"]), "cert_total": safe_int(tel.get("total_checks", 17)),
            "r_verdicts": {k: {"status": dm[k]["status"], "summary": dm[k]["evidence_summary"]} for k in sorted(dm)},
            "antistub": {"count": safe_int(ap.get("closed_prune_antistub_cnt")), "net_usd": _rc((ap.get("closed_usd") or {}).get("net_usd"))} if ap else None,
            "prune_emergency": {
                "total_cnt": safe_int(pe.get("prune_action_emergency_count")), "l2a_cnt": safe_int(l2a_m.get("count")), "l2b_cnt": safe_int(l2b_m.get("count")),
                "l2a_e1_usd": _rc(l2a_m.get("e1_actual_usd")), "l2a_e2_usd": _rc(l2a_m.get("e2_stressed_usd")), "l2b_e1_usd": _rc(l2b_m.get("e1_actual_usd")), "l2b_e2_usd": _rc(l2b_m.get("e2_stressed_usd")),
                "pruning_lab_saved_e2": {"l2a_saved_e2_usd": _rc(l2p["L2A"].get("saved_vs_market_cf_e2_usd")), "l2b_saved_e2_usd": _rc(l2p["L2B"].get("saved_vs_market_cf_e2_usd"))} if l2p else None,
            },
            "max_abs_t_nw6": _rc(ev["max_abs_t_nw_lag6"]), "max_abs_t_nw6_pair": str(ev["max_abs_t_nw_lag6_pair_id"]),
            "max_abs_t_nw_auto": _rc(ev["max_abs_t_nw_auto"]), "pairs_total": len(pairs), "passing_t_crit_cnt": sum(1 for x in pairs if bool(x.get("passes_t_crit_lag6"))),
        })
    c88, c112 = rows[2], rows[3]
    return {
        "checkpoints": rows,
        "deltas_88h_to_112h": {
            "delta_uptime_h": _rc(c112["uptime_h"] - c88["uptime_h"]), "delta_pulse_seq": c112["pulse_seq"] - c88["pulse_seq"],
            "delta_trades": c112["trades_count"] - c88["trades_count"], "delta_open_positions": c112["open_positions"] - c88["open_positions"],
            "delta_cycles_global": c112["cycles_global"] - c88["cycles_global"], "delta_liqs": c112["liqs_total"] - c88["liqs_total"],
            "delta_prune_emergency": c112["prune_emergency"]["total_cnt"] - c88["prune_emergency"]["total_cnt"],
            "delta_antistub": (c112["antistub"]["count"] - c88["antistub"]["count"]) if c88["antistub"] and c112["antistub"] else 0,
            "delta_max_abs_t_nw6": _rc(c112["max_abs_t_nw6"] - c88["max_abs_t_nw6"]),
        },
    }


def _crit_snap(r: dict[str, Any]) -> dict[str, Any]:
    bo, sl, hh, lo, pl = r["budget_opw"], r["slices"], r["h1_h2"], r["loso"], r["placebo_500x"]
    return {
        "n": safe_int(bo["n_triggered"]), "liqs": safe_int(bo["true_positives_liq_avoided"]), "false_cut_pct": _rc(bo["false_cuts_recovered_pct"], 2),
        "dE0_usd": _rc(bo["delta_e0_usd"]), "dE1_usd": _rc(bo["delta_e1_usd"]), "dE2_usd": _rc(bo["delta_e2_usd"]), "net_dE2_with_slot_ev_usd": _rc(bo["net_delta_e2_with_slot_ev_usd"]),
        "ex_strk_dE2_usd": _rc(sl["Ex-STRK"]["delta_e2_usd"]), "ex_strk_net_slot_usd": _rc(sl["Ex-STRK"]["net_delta_e2_with_slot_ev_usd"]), "ex_thin_dE2_usd": _rc(sl["Ex-THIN"]["delta_e2_usd"]),
        "h1_dE2_usd": usd_e8(safe_int(hh["H1"]["delta_e2_e8"])), "h2_dE2_usd": usd_e8(safe_int(hh["H2"]["delta_e2_e8"])), "both_halves_positive_e2": bool(hh["both_halves_positive_e2"]),
        "loso_all_positive_e2": bool(lo["loso_all_positive_e2"]), "loso_min_dE2_usd": usd_e8(safe_int(lo["min_loso_delta_e2_e8"])), "loso_worst_symbol": lo.get("worst_removed_symbol"),
        "p_placebo_e2": _rc(pl["p_placebo_e2"]), "placebo_mean_dE2_usd": _rc(pl["placebo_mean_delta_e2_usd"]), "verdict": str(r["verdict"]), "gate_checks": dict(r["gate_checks"]),
    }


def _build_crit_rules(z92: dict[str, Any], z112: dict[str, Any]) -> dict[str, Any]:
    """Audit CRIT_1..CRIT_4 (92.32h -> 112.44h) with CRIT_3 & CRIT_2 zero-complacency spotlights."""
    c92, c112 = z92["critical_1to1"], z112["critical_1to1"]
    rules = {rk: {"h92": _crit_snap(c92["rules"][rk]), "h112": _crit_snap(c112["rules"][rk])} for rk in sorted(c112["rules"])}
    w92, w112 = c92["blackbox_waves_92h"], c112["blackbox_waves_92h"]
    c2_92, c2_112 = rules["CRIT_2_LIQ_NEAR_CONDITIONAL"]["h92"], rules["CRIT_2_LIQ_NEAR_CONDITIONAL"]["h112"]
    c3_92, c3_112 = rules["CRIT_3_PARTIAL_FILL_SATURATED"]["h92"], rules["CRIT_3_PARTIAL_FILL_SATURATED"]["h112"]
    return {
        "blackbox_waves": {"h92": dict(w92), "h112": dict(w112)}, "benchmarks_92h_vs_112h": {"h92": c92["benchmarks"], "h112": c112["benchmarks"]}, "rules": rules,
        "spotlights": {
            "CRIT_3": {
                "n_92_to_112": [c3_92["n"], c3_112["n"]], "dE2_92_to_112_usd": [c3_92["dE2_usd"], c3_112["dE2_usd"]], "p_placebo_92_to_112": [c3_92["p_placebo_e2"], c3_112["p_placebo_e2"]],
                "placebo_mean_dE2_92_to_112_usd": [c3_92["placebo_mean_dE2_usd"], c3_112["placebo_mean_dE2_usd"]],
                "placebo_flipped_neg_to_pos": bool(c3_92["placebo_mean_dE2_usd"] < 0 and c3_112["placebo_mean_dE2_usd"] > 0), "verdict_112h": c3_112["verdict"],
            },
            "CRIT_2": {
                "verdict_92_to_112": [c2_92["verdict"], c2_112["verdict"]], "n_92_to_112": [c2_92["n"], c2_112["n"]], "liqs_92_to_112": [c2_92["liqs"], c2_112["liqs"]],
                "dE2_92_to_112_usd": [c2_92["dE2_usd"], c2_112["dE2_usd"]], "p_placebo_112h": c2_112["p_placebo_e2"], "h1_h2_same_sign_112h": c2_112["both_halves_positive_e2"],
                "zero_complacency_blocks": {
                    "ex_strk_pure_dE2_usd": c2_112["ex_strk_dE2_usd"], "ex_strk_pure_dE2_negative": bool(c2_112["ex_strk_dE2_usd"] < 0),
                    "ex_strk_passed_only_via_slot_ev_usd": c2_112["ex_strk_net_slot_usd"], "loso_min_pure_dE2_usd": c2_112["loso_min_dE2_usd"], "loso_worst_symbol": c2_112["loso_worst_symbol"],
                    "n_eff_liq_waves": safe_int(w112["n_eff_liq_waves"]), "n_eff_ex_strk_liq_waves": safe_int(w112["n_eff_ex_strk_liq_waves"]),
                    "strk_share_of_liqs_pct": _rc(w112["strk_share_of_liqs_pct"], 2), "underpowered_warning": str(w112["warning"]),
                    "promotion_forbidden_lt_432h": bool(z112["epistemic_header"]["promotion_forbidden_lt_432h"]),
                },
            },
        },
    }


def _build_mechanisms(ds: dict[str, Any], m112: dict[str, Any], p112: dict[str, Any], opt1_90: dict[str, Any], opt1_112: dict[str, Any], ls88: dict[str, Any] | None) -> dict[str, Any]:
    """Audit V3/V4/T1 exact E8, VolCap 120 (88h->112h M4 Large jump), DirDrift, and StormShield A2.4."""
    snaps112 = list(ds["latest_state"]["snapshots"])
    smap112 = {(str(s["arm"]), str(s["tier"])): s for s in snaps112}
    smap88 = {(str(s["arm"]), str(s["tier"])): s for s in ls88["snapshots"]} if ls88 is not None else {}
    v4_v3: dict[str, Any] = {}
    for t in TIERS:
        s3, s4 = smap112[("M4TargetV3", t)], smap112[("M4TargetV4", t)]
        dm, dw = safe_int(s4["equity_mtm_e8"]) - safe_int(s3["equity_mtm_e8"]), safe_int(s4["wallet_e8"]) - safe_int(s3["wallet_e8"])
        v4_v3[t] = {"diff_mtm_e8": dm, "diff_mtm_usd": usd_e8(dm), "diff_wallet_e8": dw, "diff_wallet_usd": usd_e8(dw), "v3_cycles": safe_int(s3["cycles_completed"]), "v4_cycles": safe_int(s4["cycles_completed"])}
    sm_e8, lg_e8 = v4_v3["Tier100"]["diff_mtm_e8"] + v4_v3["Tier200"]["diff_mtm_e8"], v4_v3["Tier1000"]["diff_mtm_e8"] + v4_v3["Tier2000"]["diff_mtm_e8"]
    pmap = {str(p["pair_id"]): p for p in m112["mod_f_synthesis_stats"]["global_inference_pairs"]}
    arm_4t = lambda arm: {"mtm_net_usd": usd_e8(sum(safe_int(smap112[(arm, t)]["equity_mtm_e8"]) - TIER_W0_E8[t] for t in TIERS)), "cycles": sum(safe_int(smap112[(arm, t)]["cycles_completed"]) for t in TIERS), "liqs": sum(safe_int(smap112[(arm, t)]["liquidations_count"]) for t in TIERS)}
    v3_en = m112["mod_b_cycles_v2_v3_stepper"]["target_v3_enigma"]

    vc_arms = sorted({a for (a, _t), s in smap112.items() if safe_int((s.get("veto_breakdown") or {}).get("vol_cap")) > 0})
    vc_by_arm, vc_tot_88, vc_tot_112 = {}, 0, 0
    for arm in vc_arms:
        t_rows = {t: {"h88": safe_int((smap88[(arm, t)].get("veto_breakdown") or {}).get("vol_cap")) if (arm, t) in smap88 else None, "h112": safe_int((smap112[(arm, t)].get("veto_breakdown") or {}).get("vol_cap"))} for t in TIERS}
        for r in t_rows.values():
            r["delta"] = (r["h112"] - r["h88"]) if r["h88"] is not None else None
        a112, lg112 = sum(r["h112"] for r in t_rows.values()), t_rows["Tier1000"]["h112"] + t_rows["Tier2000"]["h112"]
        a88 = sum(r["h88"] for r in t_rows.values()) if ls88 is not None else None
        lg88 = (t_rows["Tier1000"]["h88"] + t_rows["Tier2000"]["h88"]) if ls88 is not None else None
        vc_by_arm[arm] = {"by_tier": t_rows, "large_88h": lg88, "large_112h": lg112, "large_delta": (lg112 - lg88) if lg88 is not None else None, "total_88h": a88, "total_112h": a112, "total_delta": (a112 - a88) if a88 is not None else None}
        vc_tot_112, vc_tot_88 = vc_tot_112 + a112, vc_tot_88 + (a88 or 0)
    o90_f3, o112_ev = opt1_90["hybrid_volcap_audit"]["empirical_v2_volcap_audit"]["by_arm"]["M4FortressV3"]["by_tier"], opt1_112["hybrid_volcap_audit"]["empirical_v2_volcap_audit"]
    dd_by_arm: dict[str, int] = {}
    a24_tot_112 = 0
    for s in snaps112:
        vb = s.get("veto_breakdown") or {}
        if safe_int(vb.get("dir_drift")) > 0:
            dd_by_arm[str(s["arm"])] = dd_by_arm.get(str(s["arm"]), 0) + safe_int(vb.get("dir_drift"))
        a24_tot_112 += safe_int(vb.get("storm_shield")) + safe_int(s.get("cycle_a24_vetoes"))
    dd_tot_112, dd_tot_88 = sum(dd_by_arm.values()), (sum(safe_int((s.get("veto_breakdown") or {}).get("dir_drift")) for s in ls88["snapshots"]) if ls88 is not None else None)
    p112_ex = p112["mod_p3_freeze_dirdrift_delta"]["exp05_dirdrift_and_a24_audit"]
    cf_dd = p112_ex["counterfactual_market_1m"]["all_1m_dedup"]
    return {
        "v3_v4_t1_audit": {
            "m4_v4_minus_v3_exact_e8": {"by_tier": v4_v3, "small_diff_e8": sm_e8, "small_diff_usd": usd_e8(sm_e8), "large_diff_e8": lg_e8, "large_diff_usd": usd_e8(lg_e8), "large_exact_zero": lg_e8 == 0, "total_4t_diff_e8": sm_e8 + lg_e8, "total_4t_diff_usd": usd_e8(sm_e8 + lg_e8)},
            "target_v3": {"grand_total_all_v3": v3_en["grand_total_all_v3"], "m3_vs_ref": v3_en["pairs"]["M3TargetV3_vs_M3Ref"]["aggregate_4tier"], "m5_vs_ref": v3_en["pairs"]["M5HeavyTargetV3_vs_M5HeavyRef"]["aggregate_4tier"], "arms_4t": {a: arm_4t(a) for a in ("M3TargetV3", "M5HeavyTargetV3", "M4TargetV3", "M4TargetV4")}},
            "target01": {"arms_4t": {a: arm_4t(a) for a in ("M3Target01", "M5HeavyTarget01", "M4Target01")}, "paired_diffs": {pid: {"delta_e_mtm_usd": _rc(pmap[pid]["delta_e_mtm_usd"]), "ex_strk_delta_usd": _rc(pmap[pid]["ex_strk_delta_usd"]), "t_nw_lag6": _rc(pmap[pid]["t_nw_lag6"])} for pid in ("M3T1-M3Ref", "M5T1-M5V2", "M4T1-M4Ref", "M4T1-M4V3") if pid in pmap}},
        },
        "volcap_120_audit": {
            "ls88_provided": ls88 is not None, "m4_arms_by_tier": vc_by_arm, "total_m4_volcap_88h": vc_tot_88 if ls88 is not None else None, "total_m4_volcap_112h": vc_tot_112,
            "total_m4_volcap_delta_88_to_112": (vc_tot_112 - vc_tot_88) if ls88 is not None else None, "m3_volcap_112h": safe_int(o112_ev["m3_volcap_vetoes"]), "m5_volcap_112h": safe_int(o112_ev["m5_volcap_vetoes"]),
            "m4_fortress_90h_to_112h_by_tier": {t: {"h90": safe_int(o90_f3[t]["vol_cap"]), "h112": safe_int(o112_ev["by_arm"]["M4FortressV3"]["by_tier"][t]["vol_cap"])} for t in TIERS},
            "m4_ref_trades_over_120_cnt": safe_int(o112_ev["by_arm"]["M4Ref"]["trades_over_120_cnt"]), "m4_fortress_trades_over_120_cnt": safe_int(o112_ev["by_arm"]["M4FortressV3"]["trades_over_120_cnt"]),
        },
        "dirdrift_exp05_audit": {
            "total_112h": dd_tot_112, "total_88h": dd_tot_88, "delta_88_to_112": (dd_tot_112 - dd_tot_88) if dd_tot_88 is not None else None, "by_arm_112h": dict(sorted(dd_by_arm.items())),
            "p112_events_1m_dedup": safe_int(cf_dd["events_count"]), "p112_tp12_missed_pct": _rc(cf_dd["tp12_missed_pct"], 2), "p112_cf_ev_avoided_4h_bps": _rc(cf_dd["cf_ev_avoided_bps"], 2), "p112_cf_ev_avoided_eof_bps": _rc(cf_dd["cf_ev_avoided_eof_bps"], 2),
        },
        "storm_shield_a24_audit": {"portfolios_audited": len(snaps112), "total_a24_vetoes": a24_tot_112, "all_64_zero": len(snaps112) == 64 and a24_tot_112 == 0, "p112_cross_check_total": safe_int(p112_ex["snapshot_veto_totals"]["storm_shield_a24_total"])},
    }


def _build_statistical_budget(ds: dict[str, Any], m42: dict[str, Any], m63: dict[str, Any], m88: dict[str, Any], m112: dict[str, Any], p112: dict[str, Any], v15_112: dict[str, Any], opt1_112: dict[str, Any], z112: dict[str, Any]) -> dict[str, Any]:
    """Verify statistical budget (K=0, M_cum=344, t_crit=4.1806), 0 passing pairs, and NO-TOUCH gate."""
    pairs112 = m112["mod_f_synthesis_stats"]["global_inference_pairs"]
    m_pass = sum(1 for p in pairs112 if abs(safe_float(p.get("t_nw_lag6"))) >= T_CRIT_V4)
    v15_cnt, v15_pass, v15_max = _scan_t_nw6(v15_112["benchmarks_and_stats"], T_CRIT_V4)
    opt_cnt, opt_pass, opt_max = _scan_t_nw6(opt1_112["stats_and_duels"], T_CRIT_V4)
    traj = [{"uptime_h": _rc(m["meta"]["uptime_h"]), "max_abs_t_nw6": _rc(m["mod_f_synthesis_stats"]["epistemic_verdict"]["max_abs_t_nw_lag6"]), "pair_id": str(m["mod_f_synthesis_stats"]["epistemic_verdict"]["max_abs_t_nw_lag6_pair_id"]), "max_abs_t_nw_auto": _rc(m["mod_f_synthesis_stats"]["epistemic_verdict"]["max_abs_t_nw_auto"])} for m in (m42, m63, m88, m112)]
    uptime_h = safe_float(ds["meta"]["uptime_h"])
    k_vals = [safe_int(p112.get("k_budget_spent")), *(safe_int(x["epistemic_header"].get("k_budget_spent")) for x in (v15_112, opt1_112, z112))]
    hosts = [str(x["epistemic_header"].get("prod_host_no_touch") or "") for x in (v15_112, opt1_112, z112)]
    return {
        "k_budget_spent": max(k_vals), "k_all_zero_verified": all(k == 0 for k in k_vals), "m_cum_live": M_CUM_LIVE, "t_crit": T_CRIT_V4,
        "master_pairs_passing": m_pass, "master_pairs_total": len(pairs112), "master_max_abs_t_nw6": traj[-1]["max_abs_t_nw6"], "master_max_abs_t_nw6_pair": traj[-1]["pair_id"], "master_max_abs_t_nw_auto": traj[-1]["max_abs_t_nw_auto"],
        "vault15_cells_passing": v15_pass, "vault15_cells_total": v15_cnt, "vault15_max_abs_t_nw6": v15_max, "vault15_max_label": str(v15_112["benchmarks_and_stats"]["epistemic_verdict"]["max_abs_t_nw6_label"]),
        "opt1_cells_passing": opt_pass, "opt1_cells_total": opt_cnt, "opt1_max_abs_t_nw6": opt_max, "opt1_max_label": str(opt1_112["stats_and_duels"]["epistemic_verdict"]["max_abs_t_nw6_label"]),
        "all_zero_passing_t_crit": (m_pass == 0 and v15_pass == 0 and opt_pass == 0), "max_abs_t_nw6_trajectory": traj, "uptime_h": _rc(uptime_h),
        "hours_remaining_to_168h": round_clean(max(0.0, INTERMEDIATE_CUT_HOURS - uptime_h), 2), "hours_remaining_to_432h": round_clean(max(0.0, OFFICIAL_CUT_HOURS - uptime_h), 2),
        "official_cut_clt": OFFICIAL_CUT_CLT, "official_cut_hours": OFFICIAL_CUT_HOURS, "promotion_forbidden_lt_432h": bool(uptime_h < OFFICIAL_CUT_HOURS),
        "no_touch_prod_host": NO_TOUCH_PROD_HOST, "no_touch_verified": all(h == NO_TOUCH_PROD_HOST for h in hosts) and all(k == 0 for k in k_vals),
    }


def run_mod_v44_leader_stress(ds: dict[str, Any], m42: dict[str, Any], m63: dict[str, Any], m88: dict[str, Any], m112: dict[str, Any], p63: dict[str, Any], p88: dict[str, Any], p112: dict[str, Any], v15_90: dict[str, Any], v15_112: dict[str, Any], opt1_90: dict[str, Any], opt1_112: dict[str, Any], z92: dict[str, Any], z112: dict[str, Any], ls88: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run Module 3: V4.4 Leader Stress-Test, 42h->112h Longitudinal, CRIT & Mechanisms Audit."""
    return {
        "module": "mod_v44_leader_stress",
        "leader_stress_112h": _build_leader_stress(v15_90, v15_112, opt1_90, opt1_112, m88, m112),
        "longitudinal_42h_to_112h": _build_longitudinal(m42, m63, m88, m112, p63, p88, p112),
        "crit_rules_92h_to_112h": _build_crit_rules(z92, z112),
        "mechanisms_audit_112h": _build_mechanisms(ds, m112, p112, opt1_90, opt1_112, ls88),
        "statistical_budget_and_no_touch": _build_statistical_budget(ds, m42, m63, m88, m112, p112, v15_112, opt1_112, z112),
    }
