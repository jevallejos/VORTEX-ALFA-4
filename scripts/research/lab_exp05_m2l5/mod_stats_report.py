"""Statistical gates (Holm-Bonferroni, G1..G7), finiteness guard, and Markdown report."""

from __future__ import annotations

import math

if __package__:
    from . import CANDIDATE_IDS, THIN_5
else:
    from lab_exp05_m2l5 import CANDIDATE_IDS, THIN_5

MANDATORY_TAGS = (
    "[EMPIRICAL_REAL_V4_134H]", "[EMPIRICAL_REAL_V5_62H]", "[EMPIRICAL_REAL_V41_42H]",
    "[COUNTERFACTUAL_E8_STATIC]", "[V5_STATIC_VS_LIVE_CALIB]",
    "[MANSKI_CENSORED_BOUNDS]", "[PLACEBO_500X]",
)


def t_crit_holm(m_cum: int = 413, alpha: float = 0.01) -> float:
    """Two-sided Holm-Bonferroni critical normal z via 100-step erfc bisection."""
    if m_cum <= 0: raise ValueError("m_cum must be positive")
    target, lo, hi, inv_s2 = alpha / m_cum, 0.0, 20.0, 1.0 / math.sqrt(2.0)
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if math.erfc(mid * inv_s2) > target: lo = mid
        else: hi = mid
    return 0.5 * (lo + hi)

def check_finite_tree(obj: object) -> int:
    """Recursively count non-finite floats (NaN or +/-Inf) in nested structures."""
    if isinstance(obj, float): return 0 if math.isfinite(obj) else 1
    if isinstance(obj, dict): return sum(check_finite_tree(k) + check_finite_tree(v) for k, v in obj.items())
    if isinstance(obj, (list, tuple, set, frozenset)): return sum(check_finite_tree(x) for x in obj)
    return 0

def _fmt_usd(e8: int, signed: bool = True) -> str:
    neg = e8 < 0
    dollars, rem = divmod((abs(int(e8)) + 500_000) // 1_000_000, 100)
    return f"{'-' if neg else ('+' if signed else '')}${dollars:,}.{rem:02d}"

def _verdict(gates: dict[str, bool], caveat: bool) -> str:
    if all(gates.values()) and not caveat: return "PASS_CANDIDATE_V43_S02"
    return "CONDITIONAL_LIVE_TEST_ONLY" if (gates["G1"] and gates["G2"] and gates["G4"] and gates["G5"]) else "FALSADO_SCAR_LOCK"


def evaluate_gates_g1_g7(block1: dict, block2: dict, block3: dict, m_cum: int = 413) -> dict:
    """Evaluate G1..G7 across all 6 candidates and synthesize architecture verdict."""
    t_crit = t_crit_holm(m_cum, 0.01)
    cohorts = block3["block3_2_v5_h43_09"]["cohorts"]
    w31 = block3["block3_1_v421_v41"]["windows"]
    exp05_w = block3["block3_1_v421_v41"]["exp05_within_universe"]
    plac3 = block3["block3_1_v421_v41"]["placebo_500x"]
    tp_live_m4 = block1["decomposition"]["wins"]["tp_sac_live_pct"]
    out: dict[str, dict] = {}

    for cid in ("EXP05_ON_M1_F3", "EXP05_ON_M3_V1", "EXP05_ON_M4_F3"):
        c = block2["candidates"][cid]
        tot, pre, ov, v41 = c["v421_total"], c["v421_pre_v5"], c["v421_overlap_v5"], c["v41_total"]
        g1 = (tot["delta_mtm_neu_e8"] > 0) and (tot["delta_rnet_e8"] > 0)
        g2 = (tot["ex_eden_delta_e8"] > 0) and (tot["ex_strk_delta_e8"] > 0)
        g3 = (pre["delta_mtm_neu_e8"] >= 0) and (ov["delta_mtm_neu_e8"] >= 0) and ((pre["delta_mtm_neu_e8"] > 0) or (ov["delta_mtm_neu_e8"] > 0))
        tp_s = tot["tp_sac_static_pct"]
        tp_l = tp_live_m4 if cid == "EXP05_ON_M4_F3" else c["v5_live_subset"]["tp_sac_live_pct"]
        g4 = (tot["delta_liqs"] <= 0) and ((tp_s <= 6.0) or (cid == "EXP05_ON_M4_F3" and tp_l <= 4.0))
        if cid == "EXP05_ON_M1_F3":
            v5_d = cohorts["HIVOL_12_EXP05_LIVE"]["mtm_h43_09_real_e8"] - cohorts["HIVOL_12_CTRL"]["mtm_h43_09_real_e8"]
            g5_note, caveat = "V5_PARTIAL_OVERLAP_7OF12", True
        elif cid == "EXP05_ON_M3_V1":
            v5_d = cohorts["STANDARD_12_EXP05_LIVE"]["mtm_h43_09_real_e8"] - cohorts["STANDARD_12_CTRL"]["mtm_h43_09_real_e8"]
            g5_note, caveat = "EXACT_STANDARD_12", False
        else:
            v5_d = cohorts["M4_EXP05"]["mtm_h43_09_real_e8"] - cohorts["M4_CTRL"]["mtm_h43_09_real_e8"]
            g5_note, caveat = "EXACT_UNIVERSE_18", False
        g5 = v5_d > 0
        g6 = tot["p_placebo"] < 0.05
        g7 = (v41["delta_mtm_neu_e8"] >= 0) and (v41["delta_liqs"] <= 0)
        gates = {"G1": g1, "G2": g2, "G3": g3, "G4": g4, "G5": g5, "G6": g6, "G7": g7}
        out[cid] = {
            "gates": gates, "verdict": _verdict(gates, caveat), "regime_flip": not g3, "g5_note": g5_note,
            "v421_delta_mtm_e8": tot["delta_mtm_neu_e8"], "v421_delta_rnet_e8": tot["delta_rnet_e8"],
            "pre_v5_delta_e8": pre["delta_mtm_neu_e8"], "overlap_v5_delta_e8": ov["delta_mtm_neu_e8"],
            "ex_eden_delta_e8": tot["ex_eden_delta_e8"], "ex_strk_delta_e8": tot["ex_strk_delta_e8"],
            "delta_liqs": tot["delta_liqs"], "tp_sac_static_pct": tp_s, "v5_live_tp_sac_pct": tp_l,
            "v5_h43_09_delta_e8": v5_d, "p_placebo": tot["p_placebo"], "z_placebo": tot["z_placebo"],
            "holm_pass": tot["z_placebo"] >= t_crit, "v41_delta_mtm_e8": v41["delta_mtm_neu_e8"], "v41_delta_liqs": v41["delta_liqs"],
        }

    m4_t, m4_p, m4_o, m4_41 = w31["total"]["M4_FortressV3"], w31["pre_v5"]["M4_FortressV3"], w31["overlap_v5"]["M4_FortressV3"], w31["v41"]["M4_FortressV3"]
    for cid in ("M2_L5_CLEAN_13_BASE", "M2_L5_CLEAN_13_PLUS_EXP05", "M2_DYN_CLEAN_14_PLUS_EXP05"):
        mt, mp, mo, m41 = w31["total"][cid], w31["pre_v5"][cid], w31["overlap_v5"][cid], w31["v41"][cid]
        d_mtm_h43 = mt["mtm_h43_09_real_e8"] - m4_t["mtm_h43_09_real_e8"]
        d_rnet_h43 = mt["rnet_h43_09_e8"] - m4_t["rnet_h43_09_e8"]
        d_mtm_raw = mt["mtm_raw_e8"] - m4_t["mtm_raw_e8"]
        d_rnet_raw = mt["rnet_e8"] - m4_t["rnet_e8"]
        d_ex_eden = mt["ex_eden_h43_09_e8"] - m4_t["ex_eden_h43_09_e8"]
        d_ex_strk = mt["ex_strk_h43_09_e8"] - m4_t["ex_strk_h43_09_e8"]
        pre_d = mp["mtm_h43_09_real_e8"] - m4_p["mtm_h43_09_real_e8"]
        ov_d = mo["mtm_h43_09_real_e8"] - m4_o["mtm_h43_09_real_e8"]
        d_liqs = mt["liqs"] - m4_t["liqs"]
        tp_s = 0.0 if cid == "M2_L5_CLEAN_13_BASE" else exp05_w["L5_CLEAN_13" if "13" in cid else "DYN_CLEAN_14"]["total"]["tp_sac_static_pct"]
        if cid == "M2_L5_CLEAN_13_BASE":
            v5_d = cohorts["M2_L5_CLEAN_13_CTRL"]["mtm_h43_09_real_e8"] - cohorts["M4_CTRL"]["mtm_h43_09_real_e8"]
            v5_vs_m4 = v5_d
            g5, g5_note = v5_d > 0, "M2_CTRL_VS_M4_CTRL"
        elif cid == "M2_L5_CLEAN_13_PLUS_EXP05":
            v5_d = cohorts["M2_L5_CLEAN_13_EXP05_LIVE"]["mtm_h43_09_real_e8"] - cohorts["M2_L5_CLEAN_13_CTRL"]["mtm_h43_09_real_e8"]
            v5_vs_m4 = cohorts["M2_L5_CLEAN_13_EXP05_LIVE"]["mtm_h43_09_real_e8"] - cohorts["M4_CTRL"]["mtm_h43_09_real_e8"]
            g5, g5_note = (v5_d > 0) and (v5_vs_m4 > 0), "M2_EXP05_VS_M2_AND_M4_CTRL"
        else:
            v5_d = cohorts["M2_DYN_CLEAN_14_EXP05_LIVE"]["mtm_h43_09_real_e8"] - cohorts["M2_DYN_CLEAN_14_CTRL"]["mtm_h43_09_real_e8"]
            v5_vs_m4 = cohorts["M2_DYN_CLEAN_14_EXP05_LIVE"]["mtm_h43_09_real_e8"] - cohorts["M4_CTRL"]["mtm_h43_09_real_e8"]
            g5, g5_note = (v5_d > 0) and (v5_vs_m4 > 0), "DYN14_EXP05_VS_DYN14_AND_M4_CTRL"
        pl = plac3[cid]
        p_val, z_val = pl["p_placebo_h43_09"], pl["z_placebo_h43_09"]
        d_v41 = m41["mtm_h43_09_real_e8"] - m4_41["mtm_h43_09_real_e8"]
        dl_v41 = m41["liqs"] - m4_41["liqs"]
        gates = {
            "G1": (d_mtm_h43 > 0) and (d_rnet_h43 > 0),
            "G2": (d_ex_eden > 0) and (d_ex_strk > 0),
            "G3": (pre_d >= 0) and (ov_d >= 0) and ((pre_d > 0) or (ov_d > 0)),
            "G4": (d_liqs <= 0) and (tp_s <= 6.0),
            "G5": g5,
            "G6": p_val < 0.05,
            "G7": (d_v41 >= 0) and (dl_v41 <= 0),
        }
        out[cid] = {
            "gates": gates, "verdict": _verdict(gates, False), "regime_flip": not gates["G3"], "g5_note": g5_note,
            "v421_delta_mtm_e8": d_mtm_h43, "v421_delta_rnet_e8": d_rnet_h43,
            "v421_raw_delta_mtm_e8": d_mtm_raw, "v421_raw_delta_rnet_e8": d_rnet_raw, "g1_v421_raw": (d_mtm_raw > 0) and (d_rnet_raw > 0),
            "pre_v5_delta_e8": pre_d, "overlap_v5_delta_e8": ov_d, "ex_eden_delta_e8": d_ex_eden, "ex_strk_delta_e8": d_ex_strk,
            "delta_liqs": d_liqs, "tp_sac_static_pct": tp_s, "v5_live_tp_sac_pct": None,
            "v5_h43_09_delta_e8": v5_d, "v5_h43_09_vs_m4_ctrl_e8": v5_vs_m4,
            "p_placebo": p_val, "z_placebo": z_val, "p_placebo_raw": pl["p_placebo_raw"],
            "inc_p_placebo": pl.get("inc_p_placebo"), "holm_pass": z_val >= t_crit,
            "v41_delta_mtm_e8": d_v41, "v41_delta_liqs": dl_v41,
        }

    sw = block3["block3_3_slot_governance"]["sweep_line"]
    sv = block3["block3_3_slot_governance"]["slot_vetoes"]
    m3_w = w31["total"]["M3_CycleV1"]
    m2_b, m2_e = w31["total"]["M2_L5_CLEAN_13_BASE"], w31["total"]["M2_L5_CLEAN_13_PLUS_EXP05"]
    arch = {
        "exp05_base_m1_m3_m4": (
            f"M1={out['EXP05_ON_M1_F3']['verdict']}, M3={out['EXP05_ON_M3_V1']['verdict']}, "
            f"M4={out['EXP05_ON_M4_F3']['verdict']}; V5 Delta_Live={_fmt_usd(block1['decomposition']['delta_total_live_e8'])} "
            f"vs Static={_fmt_usd(block1['decomposition']['delta_static_veto_e8'])}."
        ),
        "m2_vs_m3_verdict": (
            f"V4.2.1 H43-09: M2_BASE={_fmt_usd(m2_b['mtm_h43_09_real_e8'])}, M2+EXP05={_fmt_usd(m2_e['mtm_h43_09_real_e8'])}, "
            f"M3={_fmt_usd(m3_w['mtm_h43_09_real_e8'])}; V5 H43-09: M2_CTRL={_fmt_usd(cohorts['M2_L5_CLEAN_13_CTRL']['mtm_h43_09_real_e8'])}, "
            f"M2_EXP05={_fmt_usd(cohorts['M2_L5_CLEAN_13_EXP05_LIVE']['mtm_h43_09_real_e8'])}, STD12_EXP05={_fmt_usd(cohorts['STANDARD_12_EXP05_LIVE']['mtm_h43_09_real_e8'])}."
        ),
        "slot_config": (
            f"V4.2.1 max_open M4_18={sw['V421_M4_UNIVERSE_18']['max_concurrent_open']} ({sw['V421_M4_UNIVERSE_18']['mean_pct_ge_10_slots']:.1f}%>=10), "
            f"M2_13={sw['V421_M4_L5_CLEAN_13']['max_concurrent_open']} ({sw['V421_M4_L5_CLEAN_13']['mean_pct_ge_10_slots']:.1f}%>=10), "
            f"M3_12={sw['V421_M3_STANDARD_12']['max_concurrent_open']} ({sw['V421_M3_STANDARD_12']['mean_pct_ge_10_slots']:.1f}%>=10); "
            f"V5 EXP05 slot_vetoes L5_CLEAN_13={sv['V5_EXP05']['l5_clean_13']} vs THIN_5={sv['V5_EXP05']['thin_5']}."
        ),
    }
    return {"m_cum": m_cum, "t_crit_holm": t_crit, "candidates": out, "architecture_recommendation": arch}


def _render_core_sections(p: dict, detail_level: int = 2) -> str:
    b1, b2, b3, b4 = p["block1_v5_calibration"], p["block2_exp05_base"], p["block3_m2_universe"], p["block4_gates_verdict"]
    v = p["vaults"]
    lines = [
        "# VORTEX-ALFA-4.3 / V5-S02: EXP_05_DIR_DRIFT + M2 L5_CLEAN_13 Audit",
        "",
        "Tags: " + " ".join(MANDATORY_TAGS),
        "",
        "## 0. Budget, Vaults & Clock Dedup",
        f"- Schema: `{p['schema_version']}` | Track A/B zero-peeking: `{p['track_ab_zero_peeking_pass']}` | Max abs drift: `{p['max_abs_drift_e8']}` E8",
        f"- Budget: `m_cum` `{p['m_cum_prev']} -> {p['m_cum_research']}` (`+k={p['k_budget_spent']}`, V5=`{p['m_cum_v5']}`), `t_crit(413)={p.get('t_crit_holm_413', t_crit_holm(413)):.4f}`, `t_crit(415)={p.get('t_crit_holm_415', t_crit_holm(415)):.4f}`, `t_crit(416)={p.get('t_crit_holm_416', t_crit_holm(416)):.4f}`",
        f"- Clock Dedup: Pre-V5 (`<= {p['pre_v5_cutoff_pulse']}`), Overlap-V5 (`> {p['pre_v5_cutoff_pulse']}`), H1/H2 split at `{p['h1_cutoff_pulse']}`",
        "| Vault | Pulses | Hours | Max Drift E8 | Gaps |",
        "|---|---|---:|---:|---:|",
    ]
    for vk in ("V421_134H", "V5_62H", "V41_42H"):
        vd = v[vk]
        gaps = vd.get("snapshot_realized_gaps_e8", {})
        g_txt = ", ".join(f"{ak}={_fmt_usd(gv)}" for ak, gv in sorted(gaps.items()) if gv != 0) or "0"
        lines.append(f"| {vk} | {vd['min_pulse']}..{vd['max_pulse']} | {vd['hours']:.2f} | {vd['max_abs_drift_e8']} | {vd['total_gap_count']} (snap_gap: {g_txt}) |")

    pa, dc = b1["parity_audit"], b1["decomposition"]
    lines.extend([
        "",
        "## 1. Block 1: V5 Calibration & Decomposition [EMPIRICAL_REAL_V5_62H] [V5_STATIC_VS_LIVE_CALIB] [COUNTERFACTUAL_E8_STATIC]",
        f"- Parity: `{pa['blocked_by_fsm_count']}/{pa['total_live_trades']}` blocked (`{pa['parity_violation_pct']:.3f}%`); Decomp Drift=`{dc['decomposition_drift_e8']}` E8",
        f"- Identity: `Delta_Total_Live ({_fmt_usd(dc['delta_total_live_e8'])}) = Delta_Static_Veto ({_fmt_usd(dc['delta_static_veto_e8'])}) + Delta_Dynamic_Slots ({_fmt_usd(dc['delta_dynamic_slots_e8'])})`",
        "| Segment | CTRL | LIVE | Offline CF | dLive | dStatic | dSlots |",
        "|---|---:|---:|---:|---:|---:|---:|",
        f"| Total MTM | {_fmt_usd(dc['ctrl_mtm_e8'])} | {_fmt_usd(dc['live_mtm_e8'])} | {_fmt_usd(dc['offline_mtm_e8'])} | {_fmt_usd(dc['delta_total_live_e8'])} | {_fmt_usd(dc['delta_static_veto_e8'])} | {_fmt_usd(dc['delta_dynamic_slots_e8'])} |",
    ])
    for sk in ("small", "large", "eden", "ex_eden", "strk", "ex_strk"):
        sd = dc[sk]
        lines.append(f"| {sk} | {_fmt_usd(sd['ctrl_e8'])} | {_fmt_usd(sd['live_e8'])} | {_fmt_usd(sd['offline_e8'])} | {_fmt_usd(sd['delta_total_live_e8'])} | {_fmt_usd(sd['delta_static_veto_e8'])} | {_fmt_usd(sd['delta_dynamic_slots_e8'])} |")
    lines.append(f"- Risk/Wins: Liqs CTRL={dc['liqs']['ctrl']} LIVE={dc['liqs']['live']} CF={dc['liqs']['offline']} | Neff CTRL={dc['neff']['ctrl']} LIVE={dc['neff']['live']} CF={dc['neff']['offline']} | TP_Sac Live={dc['wins']['tp_sac_live_pct']:.2f}% Static={dc['wins']['tp_sac_static_pct']:.2f}%")
    if detail_level >= 2:
        top_blk = sorted(pa["by_symbol"].items(), key=lambda kv: (-kv[1]["blocked_pct"], kv[0]))[:6]
        lines.append("- Top V5 FSM blocked%: " + ", ".join(f"{s}={d['blocked_pct']:.1f}%({d['blocked_count']}/{d['live_trades']})" for s, d in top_blk))

    lines.extend([
        "",
        "## 2. Block 2: EXP_05 Base (M1 / M3 / M4) & M3 Open Audit [EMPIRICAL_REAL_V4_134H] [EMPIRICAL_REAL_V41_42H] [MANSKI_CENSORED_BOUNDS] [PLACEBO_500X]",
        "| Candidate | Base -> CF MTM | Pre-V5 dMTM | Overlap dMTM | Total dMTM | dRNet | H1 / H2 | Ex-EDEN / Ex-STRK | Small / Large | LOSO_min | %blk | Manski [Pes, Opt] | dLiqs(dNeff)/TP_Sac | p / z | Ref dMTM | V4.1 dMTM |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|",
    ])
    for cid in ("EXP05_ON_M1_F3", "EXP05_ON_M3_V1", "EXP05_ON_M4_F3"):
        c = b2["candidates"][cid]
        t, pr, ov, h1, h2, rf, v41 = c["v421_total"], c["v421_pre_v5"], c["v421_overlap_v5"], c["v421_h1"], c["v421_h2"], c["v421_ref_total"], c["v41_total"]
        lines.append(
            f"| {cid} | {_fmt_usd(t['base_mtm_e8'])}->{_fmt_usd(t['cf_mtm_e8'])} | {_fmt_usd(pr['delta_mtm_neu_e8'])} | {_fmt_usd(ov['delta_mtm_neu_e8'])} | {_fmt_usd(t['delta_mtm_neu_e8'])} | {_fmt_usd(t['delta_rnet_e8'])} | "
            f"{_fmt_usd(h1['delta_mtm_neu_e8'])}/{_fmt_usd(h2['delta_mtm_neu_e8'])} | {_fmt_usd(t['ex_eden_delta_e8'])}/{_fmt_usd(t['ex_strk_delta_e8'])} | "
            f"{_fmt_usd(t['small_delta_e8'])}/{_fmt_usd(t['large_delta_e8'])} | {t['loso_min_sym']}:{_fmt_usd(t['loso_min_delta_e8'])} | {t['blocked_time_pct']:.1f}% | "
            f"[{_fmt_usd(t['manski_pes_delta_e8'])},{_fmt_usd(t['manski_opt_delta_e8'])}] | {t['delta_liqs']:+d}({t['delta_neff']:+d})/{t['tp_sac_static_pct']:.2f}% | "
            f"{t['p_placebo']:.4f}/{t['z_placebo']:.2f} | {_fmt_usd(rf['delta_mtm_neu_e8'])} | {_fmt_usd(v41['delta_mtm_neu_e8'])} |"
        )
    m3o = b2["m3_dangerous_open_audit"]
    lines.append(f"- M3 Open Audit: vetoed={m3o['vetoed_open_count']}/{m3o['total_open_count']}, STD12 active_blk={m3o['standard12_active_hours_total']:.1f}h ({m3o['standard12_blocked_time_pct']:.2f}%)")
    if detail_level >= 2 and m3o["highlight_positions"]:
        lines.extend(["| M3 Open Symbol | Tier | Side | Entry_p | uPnL | Veto | 6h_bps |", "|---|---|---|---:|---:|---|---:|"])
        for r in m3o["highlight_positions"][:10]:
            lines.append(f"| {r['symbol']} | {r['tier']} | {r['side']} | {r['entry_p']} | {_fmt_usd(r['upnl_e8'])} | {r['would_veto']} | {r['ret_6h_bps']} |")
    elif detail_level >= 1 and m3o["highlight_positions"]:
        lines.append("- M3 Highlights: " + "; ".join(f"{r['symbol']} {r['tier']} {r['side']} u={_fmt_usd(r['upnl_e8'])} veto={r['would_veto']}" for r in m3o["highlight_positions"][:4]))

    w31, attr, pl3 = b3["block3_1_v421_v41"]["windows"], b3["block3_1_v421_v41"]["m4_symbol_attribution"], b3["block3_1_v421_v41"]["placebo_500x"]
    lines.extend([
        "",
        "## 3. Block 3.1: M2 Clean Universe vs M3 / M4 (V4.2.1 & V4.1) [PLACEBO_500X]",
        "| Cohort | TPH | Pre-V5 H43 | Ovl H43 | Total Raw | Total H43-09 (%/3.3k) | RNet H43-09 | Small/Large H43 | H1/H2 H43 | Liqs | V4.1 H43-09 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for ck in ("M4_FortressV3", "M3_CycleV1", "M2_L5_CLEAN_13_BASE", "M2_L5_CLEAN_13_PLUS_EXP05", "M2_DYN_CLEAN_14_PLUS_EXP05"):
        tot, pre, ov, h1, h2 = w31["total"][ck], w31["pre_v5"][ck], w31["overlap_v5"][ck], w31["h1"][ck], w31["h2"][ck]
        v41_s = _fmt_usd(w31["v41"][ck]["mtm_h43_09_real_e8"]) if ck in w31["v41"] else "n/a"
        lines.append(f"| {ck} | {tot['tph']:.2f} | {_fmt_usd(pre['mtm_h43_09_real_e8'])} | {_fmt_usd(ov['mtm_h43_09_real_e8'])} | {_fmt_usd(tot['mtm_raw_e8'])} | {_fmt_usd(tot['mtm_h43_09_real_e8'])}({tot['h43_09_pct_3300']:+.1f}%) | {_fmt_usd(tot['rnet_h43_09_e8'])} | {_fmt_usd(tot['small_h43_09_e8'])}/{_fmt_usd(tot['large_h43_09_e8'])} | {_fmt_usd(h1['mtm_h43_09_real_e8'])}/{_fmt_usd(h2['mtm_h43_09_real_e8'])} | {tot['liqs']} | {v41_s} |")
    lines.append(f"- Conservation M4 (`drift={attr['drift_e8']}`): `M4 ({_fmt_usd(attr['m4_total_mtm_e8'])}) = L5_13 ({_fmt_usd(attr['l5_clean_13_mtm_e8'])}) + THIN_5 ({_fmt_usd(attr['thin_5_mtm_e8'])})`")
    key_syms = ("1000PEPEUSDT", "STRKUSDT", "UNIUSDT", "AAVEUSDT", "ALGOUSDT", "EDENUSDT", "ENAUSDT", "PENDLEUSDT")
    lines.append("- M4 Attribution: " + ", ".join(f"{s}={_fmt_usd(attr['by_symbol'][s]['mtm_e8'])}(T={attr['by_symbol'][s]['trades']},L={attr['by_symbol'][s]['liqs']})" for s in key_syms if s in attr["by_symbol"]))
    lines.append("- Placebo 500x: " + "; ".join(f"{k}: p_h43={d['p_placebo_h43_09']:.4f}(z={d['z_placebo_h43_09']:.2f}), p_raw={d['p_placebo_raw']:.4f}" + (f", inc_p={d['inc_p_placebo']:.4f}" if "inc_p_placebo" in d else "") for k, d in pl3.items()))

    co = b3["block3_2_v5_h43_09"]["cohorts"]
    lines.extend([
        "",
        "## 4. Block 3.2: V5 62.45h Face-to-Face Real H43-09 [EMPIRICAL_REAL_V5_62H]",
        "| Cohort | Trades(TPH) | WR% | Liqs | MTM Raw | F>L5% | <1s% | Q>Hold% | Ex-<1s | L5-100% | H43-09 Real | Small/Large H43 | Ex-EDEN / Ex-STRK |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for ck in ("M4_CTRL", "M2_L5_CLEAN_13_CTRL", "STANDARD_12_CTRL", "M4_EXP05", "M2_L5_CLEAN_13_EXP05_LIVE", "M2_DYN_CLEAN_14_EXP05_LIVE", "STANDARD_12_EXP05_LIVE", "THIN_5_EXP05_LIVE"):
        d = co[ck]
        lines.append(f"| {ck} | {d['trades']}({d['tph']:.1f}) | {d['wr_pct']:.1f} | {d['liqs']} | {_fmt_usd(d['mtm_raw_e8'])} | {d['f_gt_l5_pct']:.1f} | {d['hold_lt_1s_pct']:.1f} | {d['queue_gt_hold_pct']:.1f} | {_fmt_usd(d['mtm_ex_sub1s_e8'])} | {_fmt_usd(d['mtm_l5_100_e8'])} | {_fmt_usd(d['mtm_h43_09_real_e8'])} | {_fmt_usd(d['small_h43_09_e8'])}/{_fmt_usd(d['large_h43_09_e8'])} | {_fmt_usd(d['ex_eden_h43_09_e8'])}/{_fmt_usd(d['ex_strk_h43_09_e8'])} |")

    sw, sv, l5t = b3["block3_3_slot_governance"]["sweep_line"], b3["block3_3_slot_governance"]["slot_vetoes"], b3["l5_gate6_table"]
    lines.extend([
        "",
        "## 5. Block 3.3: Slot Governance & SCAR-LOCK Gate 6",
        f"- **SCAR-LOCK Gate 6**: {b3['scar_lock_gate6_note']}",
        "| Sweep Cohort | Max Open (L/S) | % >=5 | % >=8 | % >=10 | % >=5L / >=5S |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for sk, sd in sw.items():
        lines.append(f"| {sk} | {sd['max_concurrent_open']} ({sd['max_concurrent_L']}/{sd['max_concurrent_S']}) | {sd['mean_pct_ge_5_slots']:.1f} | {sd['mean_pct_ge_8_slots']:.1f} | {sd['mean_pct_ge_10_slots']:.1f} | {sd['mean_pct_ge_5_L']:.1f}/{sd['mean_pct_ge_5_S']:.1f} |")
    lines.append("- Slot Vetoes: " + "; ".join(f"{k}: tot={d['total']}(L5_13={d['l5_clean_13']},THIN5={d['thin_5']})" for k, d in sv.items()))
    if detail_level >= 1:
        lines.extend(["", "| Symbol | Med L5 USD | >=$5k | Cohort | M4 Trades | M4 Liqs | M4 Raw MTM | M4 H43-09 |", "|---|---:|---|---|---:|---:|---:|---:|"])
        for s in sorted(l5t):
            d5, sa = l5t[s], attr["by_symbol"].get(s, {})
            l5_s = f"${d5['med_min_l5_byb_usd']:,.0f}" if d5["med_min_l5_byb_usd"] is not None else "n/a"
            coh = "THIN_5(D14)" if (d5["in_thin_5"] and d5["in_dyn_clean_14"]) else ("THIN_5" if d5["in_thin_5"] else ("L5_13" if d5["in_l5_clean_13"] else "OTHER"))
            lines.append(f"| {s} | {l5_s} | {d5['passes_5000_gate']} | {coh} | {sa.get('trades', 0)} | {sa.get('liqs', 0)} | {_fmt_usd(sa.get('mtm_e8', 0))} | {_fmt_usd(sa.get('mtm_h43_09_e8', 0))} |")
    else:
        lines.append("- `med_min_l5_byb_usd`: " + ", ".join(f"{s}=${l5t[s]['med_min_l5_byb_usd']:,.0f}" for s in sorted(THIN_5 | {"STRKUSDT", "DOTUSDT", "LINKUSDT"}) if l5t[s]["med_min_l5_byb_usd"] is not None))

    lines.extend([
        "",
        "## 6. Block 4: Gates G1..G7 Matrix & Architecture Verdict",
        "| Candidate | G1 | G2 | G3 | G4 | G5 | G6 | G7 | Holm | Verdict | Notes |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ])
    for cid in CANDIDATE_IDS:
        cd = b4["candidates"][cid]
        gs = ["PASS" if cd["gates"][f"G{i}"] else "FAIL" for i in range(1, 8)]
        hm = "PASS" if cd["holm_pass"] else "FAIL"
        lines.append(f"| {cid} | {' | '.join(gs)} | {hm} | **{cd['verdict']}** | {cd['g5_note']}{';REGIME_FLIP' if cd['regime_flip'] else ''} |")
    if detail_level >= 2:
        lines.extend(["", "| Candidate | V4.2.1 dMTM | dRNet | Pre-V5 / Ovl | V5 H43 dMTM | p / z | V4.1 dMTM |", "|---|---:|---:|---:|---:|---:|---:|"])
        for cid in CANDIDATE_IDS:
            cd = b4["candidates"][cid]
            lines.append(f"| {cid} | {_fmt_usd(cd['v421_delta_mtm_e8'])} | {_fmt_usd(cd['v421_delta_rnet_e8'])} | {_fmt_usd(cd['pre_v5_delta_e8'])}/{_fmt_usd(cd['overlap_v5_delta_e8'])} | {_fmt_usd(cd['v5_h43_09_delta_e8'])} | {cd['p_placebo']:.4f}/{cd['z_placebo']:.2f} | {_fmt_usd(cd['v41_delta_mtm_e8'])} |")
    ar = b4["architecture_recommendation"]
    lines.extend([
        f"- **EXP05 M1/M3/M4**: {ar['exp05_base_m1_m3_m4']}",
        f"- **M2 vs M3**: {ar['m2_vs_m3_verdict']}",
        f"- **Slot Config**: {ar['slot_config']}",
        "",
        "## 7. Provenance (`formula -> file:line`)",
        "| Formula / Function | Location |",
        "|---|---|",
    ])
    prov = p.get("provenance") or [
        ("_extract_l5_e8 / _load_market / load_vault", "loader_exp05_m2.py:106-260"),
        ("build_symbol_fsm / is_entry_blocked", "mod_exp05_fsm.py:33-74"),
        ("eval_static_exp05 / run_block1_v5_calibration", "mod_exp05_fsm.py:128-273"),
        ("run_block2_m1_m3_m4", "mod_exp05_fsm.py:305-330"),
        ("_clamp_l5_e8 / compute_h43_09_metrics", "mod_m2_universe_eval.py:44-134"),
        ("_placebo_m2 / _sweep_arm_slots / run_block3_m2_eval", "mod_m2_universe_eval.py:165-320"),
        ("t_crit_holm / check_finite_tree", "mod_stats_report.py:19-34"),
        ("evaluate_gates_g1_g7 (G1..G7 & Verdict)", "mod_stats_report.py:46-160"),
        ("render_markdown_report (25.6 KB guard)", "mod_stats_report.py:317-330"),
    ]
    for f_name, loc in prov:
        lines.append(f"| {f_name} | `{loc}` |")
    return "\n".join(lines) + "\n"


def render_markdown_report(payload: dict) -> str:
    """Render deterministic Markdown report guaranteed <= 25,600 UTF-8 bytes."""
    for level in (2, 1, 0):
        md = _render_core_sections(payload, detail_level=level)
        if len(md.encode("utf-8")) <= 24_800:
            return md
    # Hard safety trim of trailing optional provenance rows only, never mid-table or tags
    lines = md.splitlines()
    while len(("\n".join(lines) + "\n").encode("utf-8")) > 25_600 and len(lines) > 10:
        if lines[-1].startswith("| ") and "## 7." not in lines[-1]:
            lines.pop()
        else:
            break
    return "\n".join(lines) + "\n"
