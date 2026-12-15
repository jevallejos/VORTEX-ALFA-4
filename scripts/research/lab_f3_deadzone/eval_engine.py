"""E8 counterfactual evaluation engine for Lab Express F3 (Offline / Read-Only)."""

from __future__ import annotations

import bisect
from collections import defaultdict
import pathlib
import sys
from typing import Any

_RESEARCH_DIR = pathlib.Path(__file__).resolve().parent.parent
if str(_RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(_RESEARCH_DIR))

import lab_v42_v3_fortress_lab2 as lab2  # noqa: E402
from lab_f3_deadzone import BLIND_KEY, COMBINED_KEY, CUT_ORDER  # noqa: E402
from lab_f3_deadzone.shields_f3 import ARM_ORDER, ARM_SPECS, CANDIDATE_ORDER, apply_shield_to_cut  # noqa: E402

C0_ARM, C1_ARM = "C0_V1_HYPER", "C1_F3_LIVE_A24"
V41_CUT_KEY, V42_CUT_KEY = "V41_EOF_42H", "V42_4H"
V41_PRE_KEY, V41_BLIND_KEY = "V41_PRE_38H", "V41_BLIND_38_42H"
VIEW_FLAGS: tuple[tuple[str, bool], ...] = (("fixed_clip", False), ("compounded", True))
ALL_METRIC_VIEWS: tuple[str, ...] = (*CUT_ORDER, V41_PRE_KEY, V41_BLIND_KEY, BLIND_KEY, COMBINED_KEY)


def combine_4cuts_disjoint(
    cut_order: tuple[str, ...] | list[str],
    cut_sim_map: dict[str, dict[str, Any]],
    cut_ctx_map: dict[str, dict[str, Any]],
    bounds: dict[str, Any],
) -> dict[str, Any]:
    """Combine disjoint 4-cut simulation results while skipping V3_ONLY overlaps."""
    return lab2._combine_disjoint_sim_results(
        list(cut_order), cut_sim_map, cut_ctx_map,
        int(bounds["v40_s"]), int(bounds["v40_e"]), int(bounds["v41_s"]), int(bounds["v41_e"]),
    )


def _build_slice_dict(
    curve_usd: float, recs: list[dict[str, Any]], liqs: int, max_drift: int, vlt_e8: int,
) -> dict[str, Any]:
    cnts = lab2._count_outcomes(recs)
    curve_e8 = int(round(curve_usd * lab2.E8))
    new_e8 = sum(int(r["net_e8"]) for r in recs)
    slot_ns = sum(int(r.get("hold_ns", max(0, int(r["close_ts_ns"]) - int(r["first_fill_ts_ns"])))) for r in recs)
    return {
        **cnts, "liqs": int(liqs),
        "curve_mtm_usd": float(curve_usd), "curve_mtm_e8": curve_e8,
        "mtm_usd": float(curve_usd), "mtm_e8": curve_e8,
        "new_entries_mtm_e8": new_e8, "new_entries_mtm_usd": float(new_e8) / float(lab2.E8),
        "slot_ns": slot_ns, "slot_hours": float(slot_ns) / float(lab2.NS_PER_HOUR),
        "max_abs_drift_e8": int(max_drift), "vault_locked_e8": int(vlt_e8), "recs": recs,
    }


def slice_v41_and_build_blind_8h(
    v41_sim: dict[str, Any], v41_ctx: dict[str, Any], v42_sim: dict[str, Any], t_lab3_cut_ns: int,
) -> dict[str, Any]:
    """Slice V41_EOF_42H at Lab3 cutoff and merge V41 blind tail with V42_4H into BLIND_NEW_8H."""
    grid: list[int] = v41_ctx["grid"]
    cut_ns = int(t_lab3_cut_ns)
    gi_cut = bisect.bisect_right(grid, cut_ns) - 1
    assert 0 <= gi_cut < len(grid) and int(grid[gi_cut]) <= cut_ns, f"Lab3 cutoff {cut_ns} out of grid"

    v41_curve = v41_sim["agg_pnl_curve_usd"]
    pre_curve, full_curve = float(v41_curve[gi_cut]), float(v41_curve[-1])
    v41_blind_curve = full_curve - pre_curve
    assert abs((pre_curve + v41_blind_curve) - full_curve) < 1e-9

    v41_recs, v42_recs = v41_sim["recs"], v42_sim["recs"]
    pre_recs = [r for r in v41_recs if int(r["signal_ts_ns"]) <= cut_ns]
    v41_blind_recs = [r for r in v41_recs if int(r["signal_ts_ns"]) > cut_ns]
    blind_recs = v41_blind_recs + list(v42_recs)

    pre_liqs = sum(1 for r in v41_recs if r.get("kind") == "IsolatedLiquidation" and int(r["close_ts_ns"]) <= cut_ns)
    v41_b_liq_recs = [r for r in v41_recs if r.get("kind") == "IsolatedLiquidation" and int(r["close_ts_ns"]) > cut_ns]
    v41_b_liqs = len(v41_b_liq_recs)
    v42_liqs = sum(1 for r in v42_recs if r.get("kind") == "IsolatedLiquidation")

    v41_d, v42_d = int(v41_sim["max_abs_drift_e8"]), int(v42_sim["max_abs_drift_e8"])
    v41_v, v42_v = int(v41_sim["vault_locked_e8"]), int(v42_sim["vault_locked_e8"])

    pre_d = _build_slice_dict(pre_curve, pre_recs, pre_liqs, v41_d, v41_v)
    v41_b_d = _build_slice_dict(v41_blind_curve, v41_blind_recs, v41_b_liqs, v41_d, v41_v)
    v41_b_d["liqs_pre_entry"] = sum(1 for r in v41_b_liq_recs if int(r["signal_ts_ns"]) <= cut_ns)
    v41_b_d["liqs_new_entry"] = sum(1 for r in v41_b_liq_recs if int(r["signal_ts_ns"]) > cut_ns)

    blind_d = _build_slice_dict(
        v41_blind_curve + float(v42_sim["mtm_usd"]), blind_recs, v41_b_liqs + v42_liqs, max(v41_d, v42_d), v42_v
    )
    blind_d["liqs_pre_entry"] = v41_b_d["liqs_pre_entry"]
    blind_d["liqs_new_entry"] = v41_b_d["liqs_new_entry"] + v42_liqs
    blind_d["v41_blind_curve_mtm_usd"] = v41_blind_curve
    blind_d["v42_mtm_usd"] = float(v42_sim["mtm_usd"])

    return {"gi_cut": gi_cut, "t_lab3_cut_ns": cut_ns, V41_PRE_KEY: pre_d, V41_BLIND_KEY: v41_b_d, BLIND_KEY: blind_d}


def _compute_pair_diff_metrics(
    cand_m: dict[str, Any], c0_m: dict[str, Any], c1_m: dict[str, Any],
    cand_recs: list[dict[str, Any]], c0_recs: list[dict[str, Any]], c1_recs: list[dict[str, Any]],
    cand_slot_h: float, c0_slot_h: float, c1_slot_h: float,
) -> dict[str, Any]:
    """Compute paired MTM, liquidation, TP sacrifice, and slot-hour diffs vs C0 and C1."""
    cand_e8 = int(cand_m["mtm_e8"] if "mtm_e8" in cand_m else cand_m["curve_mtm_e8"])
    c0_e8 = int(c0_m["mtm_e8"] if "mtm_e8" in c0_m else c0_m["curve_mtm_e8"])
    c1_e8 = int(c1_m["mtm_e8"] if "mtm_e8" in c1_m else c1_m["curve_mtm_e8"])
    d_c0_e8, d_c1_e8 = cand_e8 - c0_e8, cand_e8 - c1_e8
    sac_c0 = lab2._compute_tp_sac_vs_bench(c0_recs, cand_recs)
    sac_c1 = lab2._compute_tp_sac_vs_bench(c1_recs, cand_recs)
    return {
        "d_mtm_vs_c0_e8": d_c0_e8, "d_mtm_vs_c0_usd": float(d_c0_e8) / float(lab2.E8),
        "d_mtm_vs_c1_e8": d_c1_e8, "d_mtm_vs_c1_usd": float(d_c1_e8) / float(lab2.E8),
        "liqs_avoided_vs_c0": int(c0_m["liqs"]) - int(cand_m["liqs"]),
        "liqs_avoided_vs_c1": int(c1_m["liqs"]) - int(cand_m["liqs"]),
        "tp_sac_cnt_vs_c0": int(sac_c0["tp_sac_cnt"]), "tp_sac_pct_vs_c0": float(sac_c0["tp_sac_pct"]),
        "tp_sac_cnt_vs_c1": int(sac_c1["tp_sac_cnt"]), "tp_sac_pct_vs_c1": float(sac_c1["tp_sac_pct"]),
        "slot_h_freed_vs_c0": float(c0_slot_h) - float(cand_slot_h),
        "slot_h_freed_vs_c1": float(c1_slot_h) - float(cand_slot_h),
    }


def _extract_p_slot_pressure(slot_veto_summary: dict[str, Any] | None) -> float:
    if not slot_veto_summary:
        return 0.0
    if slot_veto_summary.get("p_slot_pressure") is not None:
        return max(0.0, min(1.0, float(slot_veto_summary["p_slot_pressure"])))
    for key in (COMBINED_KEY, "combined", "summary", "overall"):
        sub = slot_veto_summary.get(key)
        if isinstance(sub, dict) and sub.get("p_slot_pressure") is not None:
            return max(0.0, min(1.0, float(sub["p_slot_pressure"])))
    return 0.0


def _aggregate_shield_summary(per_cut_tel: dict[str, dict[str, Any]]) -> dict[str, Any]:
    lc = {"a24_only": 0, "extra_only": 0, "both": 0, "total_vetoed": 0, "total_entries": 0}
    blk = tot = lv = 0
    for ck in CUT_ORDER:
        t = per_cut_tel[ck]
        for k in lc:
            lc[k] += int(t["layer_counts"][k])
        blk += int(t["time_blocked"]["blocked_sym_mins"])
        tot += int(t["time_blocked"]["total_sym_mins"])
        lv += int(t["lookahead_violations"])
    return {
        "layer_counts": lc,
        "time_blocked": {"blocked_sym_mins": blk, "total_sym_mins": tot, "pct_time_blocked": (100.0 * float(blk) / float(tot)) if tot > 0 else 0.0},
        "lookahead_violations": lv,
    }


def _build_veto_impact_models(
    cand_comb: dict[str, Any], c0_comb_sim: dict[str, Any], c1_comb_sim: dict[str, Any], p_slot_pressure: float,
) -> dict[str, Any]:
    c1_slot_h = float(c1_comb_sim["slot_ns"]) / float(lab2.NS_PER_HOUR)
    c0_slot_h = float(c0_comb_sim["slot_ns"]) / float(lab2.NS_PER_HOUR)
    clean_ev_c1 = max(0.0, float(c1_comb_sim["mtm_usd"]) / c1_slot_h) if c1_slot_h > 0.0 else 0.0
    clean_ev_c0 = max(0.0, float(c0_comb_sim["mtm_usd"]) / c0_slot_h) if c0_slot_h > 0.0 else 0.0
    off_c1 = float(cand_comb["slot_h_freed_vs_c1"]) * p_slot_pressure * clean_ev_c1
    off_c0 = float(cand_comb["slot_h_freed_vs_c0"]) * p_slot_pressure * clean_ev_c0
    return {
        "direct": {
            "tag": "[DIRECT_COUNTERFACTUAL]", "binding_for_gates": True, "substitute_trades": 0,
            "d_mtm_vs_c1_usd": float(cand_comb["d_mtm_vs_c1_usd"]),
            "d_mtm_vs_c0_usd": float(cand_comb["d_mtm_vs_c0_usd"]),
        },
        "bounded_slot_offset": {
            "tag": "[BOUNDED_SLOT_OFFSET]", "binding_for_gates": False, "p_slot_pressure": p_slot_pressure,
            "clean_ev_per_slot_hour": clean_ev_c1, "clean_ev_per_slot_hour_c0": clean_ev_c0,
            "slot_h_freed_vs_c1": float(cand_comb["slot_h_freed_vs_c1"]),
            "slot_h_freed_vs_c0": float(cand_comb["slot_h_freed_vs_c0"]),
            "offset_vs_c1_usd": off_c1, "offset_vs_c0_usd": off_c0,
            "d_mtm_vs_c1_usd": float(cand_comb["d_mtm_vs_c1_usd"]) + off_c1,
            "d_mtm_vs_c0_usd": float(cand_comb["d_mtm_vs_c0_usd"]) + off_c0,
        },
    }


def _prepare_cohorts(cuts: dict[str, dict[str, Any]], cut_ctx_map: dict[str, dict[str, Any]]) -> tuple[Any, ...]:
    shield_tel: dict[str, dict[str, Any]] = defaultdict(dict)
    antistub_cohorts: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(dict)
    prepared_cohorts: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    prep_cache: dict[tuple[str, str, tuple[str, ...]], tuple[list[dict[str, Any]], dict[str, Any]]] = {}
    lookahead_total = 0

    for ck in CUT_ORDER:
        cut, ctx = cuts[ck], cut_ctx_map[ck]
        raw_main = list(cut["base_main"])
        for arm_name in ARM_ORDER:
            spec = ARM_SPECS[arm_name]
            assert str(spec.get("engine", "CYCLE_V1")) == "CYCLE_V1" and not bool(spec.get("no_vault", False))
            sh_res = apply_shield_to_cut(arm_name, raw_main, cut)
            lookahead_total += int(sh_res["lookahead_violations"])
            shield_tel[arm_name][ck] = {k: sh_res[k] for k in ("vetoed_by_uid", "layer_counts", "time_blocked", "lookahead_violations")}
            kept = sh_res["kept_recs"]
            rule = str(spec.get("antistub", "V3_HYPER_1200"))
            ckey = (ck, rule, tuple(str(r["uid"]) for r in kept))
            if ckey not in prep_cache:
                a_recs = lab2.apply_antistub_e8(kept, ctx["ticks_e8_by_sym"], ctx["ticks_ts_by_sym"], ctx["sym_fund_rows"], ctx["sym_fund_ts"], rule, 30, lab2.ANTISTUB_V3_SLIP_EXTRA_BPS)
                prep_cache[ckey] = (a_recs, lab2._build_prepared_cohort(a_recs, ctx["sym_px_e8_grid"], ctx["expected_portfolios_main"]))
            antistub_cohorts[arm_name][ck], prepared_cohorts[arm_name][ck] = prep_cache[ckey]
    return dict(shield_tel), dict(antistub_cohorts), dict(prepared_cohorts), lookahead_total


def _check_friction_monotonicity(frictions_out: dict[str, Any]) -> list[str]:
    fails: list[str] = []
    for ck in (*CUT_ORDER, COMBINED_KEY):
        mtm_seq = [int(frictions_out[fk]["cuts"][ck]["mtm_e8"]) for fk in lab2.FRICTION_ORDER]
        real_seq = [int(frictions_out[fk]["cuts"][ck]["real_e8"]) for fk in lab2.FRICTION_ORDER]
        if not (mtm_seq[0] >= mtm_seq[1] >= mtm_seq[2] >= mtm_seq[3]):
            fails.append(f"{ck}:mtm:{mtm_seq}")
        if not (real_seq[0] >= real_seq[1] >= real_seq[2] >= real_seq[3]):
            fails.append(f"{ck}:real:{real_seq}")
    return fails


def evaluate_all_arms(
    ds: dict[str, Any], slot_veto_summary: dict[str, Any] | None = None, primary_friction: str = "taker_5",
) -> dict[str, Any]:
    """Evaluate all 8 F3 arms across 2 views x 4 frictions on the 104h deduplicated timeline."""
    assert primary_friction in lab2.FRICTION_SCENARIOS, f"Unknown friction: {primary_friction}"
    cuts, bounds, t_lab3_cut_ns = ds["cuts"], ds["bounds"], int(ds["t_lab3_cut_ns"])
    cut_ctx_map = {ck: cuts[ck]["cut_ctx"] for ck in CUT_ORDER}
    view_spans_h = {
        **{ck: float(cuts[ck]["span_h"]) for ck in CUT_ORDER},
        V41_PRE_KEY: float(ds["v41_pre_h"]), V41_BLIND_KEY: float(ds["v41_blind_span_h"]),
        BLIND_KEY: float(ds["blind_new_span_h"]), COMBINED_KEY: sum(float(cuts[ck]["span_h"]) for ck in CUT_ORDER),
    }

    shield_tel, antistub_cohorts, prepared_cohorts, lookahead_total = _prepare_cohorts(cuts, cut_ctx_map)
    shield_summary = {arm: _aggregate_shield_summary(shield_tel[arm]) for arm in ARM_ORDER}

    fk_order = (primary_friction,) + tuple(fk for fk in lab2.FRICTION_ORDER if fk != primary_friction)
    sim_cache: dict[tuple[str, str, str], dict[str, dict[str, Any]]] = {}
    comb_cache: dict[tuple[str, str, str], dict[str, Any]] = {}
    slices_cache: dict[tuple[str, str, str], dict[str, Any]] = {}
    combined_recs: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    blind_recs: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    v41_pre_recs: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    global_max_drift = double_prune_v = realized_mismatches = 0

    for arm_name in ARM_ORDER:
        sim_spec = {**ARM_SPECS[arm_name], "engine": "CYCLE_V1", "no_vault": False}
        for v_name, is_comp in VIEW_FLAGS:
            for fk in fk_order:
                exit_fee = int(lab2.FRICTION_SCENARIOS[fk]["exit_fee_bps_scaled"])
                prim_cuts = sim_cache.get((arm_name, v_name, primary_friction))
                per_cut: dict[str, dict[str, Any]] = {}
                for ck in CUT_ORDER:
                    if prim_cuts is not None and fk != primary_friction:
                        pm = prim_cuts[ck]
                        if int(pm["unit_prunes_count"]) == 0 and int(pm["cycle_flushes_count"]) == 0:
                            per_cut[ck] = pm
                            continue
                    ctx = cut_ctx_map[ck]
                    sr = lab2.simulate_arm_on_cut(sim_spec, antistub_cohorts[arm_name][ck], ctx, exit_fee, compounded=is_comp, expected_portfolios=ctx["expected_portfolios_main"], prepared_cohort=prepared_cohorts[arm_name][ck])
                    global_max_drift = max(global_max_drift, int(sr["max_abs_drift_e8"]))
                    double_prune_v += int(len({str(r["uid"]) for r in sr["recs"]}) != len(sr["recs"]))
                    realized_mismatches += int(sum(int(r["real_e8"]) for r in sr["recs"]) != int(sr["real_e8"]))
                    per_cut[ck] = sr

                sim_cache[(arm_name, v_name, fk)] = per_cut
                comb_sr = combine_4cuts_disjoint(CUT_ORDER, per_cut, cut_ctx_map, bounds)
                comb_cache[(arm_name, v_name, fk)] = comb_sr
                combined_recs[(arm_name, v_name, fk)] = comb_sr["recs"]
                sl = slice_v41_and_build_blind_8h(per_cut[V41_CUT_KEY], cut_ctx_map[V41_CUT_KEY], per_cut[V42_CUT_KEY], t_lab3_cut_ns)
                slices_cache[(arm_name, v_name, fk)] = sl
                blind_recs[(arm_name, v_name, fk)], v41_pre_recs[(arm_name, v_name, fk)] = sl[BLIND_KEY]["recs"], sl[V41_PRE_KEY]["recs"]

    p_slot_pressure = _extract_p_slot_pressure(slot_veto_summary)
    arms_out, mono_details, mono_all = {}, {}, True

    for arm_name in ARM_ORDER:
        views_out: dict[str, Any] = {}
        for v_name, _ in VIEW_FLAGS:
            frictions_out: dict[str, Any] = {}
            for fk in lab2.FRICTION_ORDER:
                a_sim, c0_s, c1_s = sim_cache[(arm_name, v_name, fk)], sim_cache[(C0_ARM, v_name, fk)], sim_cache[(C1_ARM, v_name, fk)]
                a_cb, c0_cb, c1_cb = comb_cache[(arm_name, v_name, fk)], comb_cache[(C0_ARM, v_name, fk)], comb_cache[(C1_ARM, v_name, fk)]
                a_sl, c0_sl, c1_sl = slices_cache[(arm_name, v_name, fk)], slices_cache[(C0_ARM, v_name, fk)], slices_cache[(C1_ARM, v_name, fk)]

                cuts_out: dict[str, Any] = {}
                for ck, sm, sm0, sm1 in [*((ck, a_sim[ck], c0_s[ck], c1_s[ck]) for ck in CUT_ORDER), (COMBINED_KEY, a_cb, c0_cb, c1_cb)]:
                    m_c = lab2._build_cohort_metrics(sm, sm0, view_spans_h[ck])
                    m0 = lab2._build_cohort_metrics(sm0, sm0, view_spans_h[ck])
                    m1 = lab2._build_cohort_metrics(sm1, sm0, view_spans_h[ck])
                    m_c.update(_compute_pair_diff_metrics(m_c, m0, m1, sm["recs"], sm0["recs"], sm1["recs"], m_c["slot_hours"], m0["slot_hours"], m1["slot_hours"]))
                    cuts_out[ck] = m_c

                for sk in (V41_PRE_KEY, V41_BLIND_KEY, BLIND_KEY):
                    sc, s0, s1 = a_sl[sk], c0_sl[sk], c1_sl[sk]
                    entry = {k: v for k, v in sc.items() if k != "recs"}
                    entry["usd_per_hour"] = float(sc["curve_mtm_usd"]) / view_spans_h[sk] if view_spans_h[sk] > 0.0 else 0.0
                    entry.update(_compute_pair_diff_metrics(sc, s0, s1, sc["recs"], s0["recs"], s1["recs"], sc["slot_hours"], s0["slot_hours"], s1["slot_hours"]))
                    cuts_out[sk] = entry

                frictions_out[fk] = {"exit_fee_bps_scaled": int(lab2.FRICTION_SCENARIOS[fk]["exit_fee_bps_scaled"]), "label": str(lab2.FRICTION_SCENARIOS[fk]["label"]), "cuts": cuts_out}

            mono_fails = _check_friction_monotonicity(frictions_out)
            mono_all = mono_all and not mono_fails
            mono_details[f"{arm_name}|{v_name}"] = {"passed": not mono_fails, "failures": mono_fails}
            veto_models = _build_veto_impact_models(frictions_out[primary_friction]["cuts"][COMBINED_KEY], comb_cache[(C0_ARM, v_name, primary_friction)], comb_cache[(C1_ARM, v_name, primary_friction)], p_slot_pressure)
            frictions_out[primary_friction]["veto_impact_models"] = veto_models
            views_out[v_name] = {"frictions": frictions_out, "veto_impact_models": veto_models}

        arms_out[arm_name] = {"spec": dict(ARM_SPECS[arm_name]), "is_control": bool(ARM_SPECS[arm_name]["is_control"]), "views": views_out}

    assert global_max_drift == 0, f"Non-zero drift_e8={global_max_drift}"
    assert lookahead_total == 0, f"Lookahead violations={lookahead_total}"
    assert double_prune_v == 0 and realized_mismatches == 0, f"Accounting error: double={double_prune_v}, real={realized_mismatches}"
    assert mono_all, f"Friction monotonicity failed: {mono_details}"

    return {
        "meta": {
            "arm_order": list(ARM_ORDER), "candidate_order": list(CANDIDATE_ORDER), "c0_arm": C0_ARM, "c1_arm": C1_ARM,
            "arm_specs": {a: dict(ARM_SPECS[a]) for a in ARM_ORDER},
            "friction_scenarios": {k: dict(v) for k, v in lab2.FRICTION_SCENARIOS.items()},
            "friction_order": list(lab2.FRICTION_ORDER), "primary_friction": primary_friction,
            "cuts": list(CUT_ORDER), "all_views": list(ALL_METRIC_VIEWS),
            "combined_key": COMBINED_KEY, "blind_key": BLIND_KEY, "v41_pre_key": V41_PRE_KEY, "v41_blind_key": V41_BLIND_KEY,
            "t_lab3_cut_ns": t_lab3_cut_ns, "t_lab3_cut_utc": ds.get("t_lab3_cut_utc", lab2.ts_utc(t_lab3_cut_ns)),
            "view_spans_h": view_spans_h, "combined_span_h": view_spans_h[COMBINED_KEY], "p_slot_pressure": p_slot_pressure,
        },
        "arms": arms_out, "shield_telemetry": shield_tel, "shield_summary": shield_summary,
        "sim_cache": sim_cache, "combined_recs": combined_recs, "blind_recs": blind_recs, "v41_pre_recs": v41_pre_recs,
        "cut_ctx_map": cut_ctx_map, "antistub_cohorts": antistub_cohorts, "prepared_cohorts": prepared_cohorts,
        "invariants": {
            "max_abs_drift_e8": global_max_drift, "drift_zero_all": global_max_drift == 0,
            "lookahead_violations_total": lookahead_total, "double_prune_violations": double_prune_v,
            "realized_sum_mismatches": realized_mismatches,
            "no_vault_false_all": all(not bool(ARM_SPECS[a].get("no_vault", False)) for a in ARM_ORDER),
            "m3_frozen_all": all(bool(ARM_SPECS[a].get("m3_frozen", True)) for a in ARM_ORDER),
            "friction_monotonicity_all": mono_all, "friction_monotonicity_by_arm_view": mono_details,
        },
    }
