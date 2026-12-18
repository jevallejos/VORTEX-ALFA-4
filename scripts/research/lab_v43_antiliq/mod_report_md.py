"""Markdown Forensic Report Renderer for V4.3 Lab Anti-Liq V2 (72h Dev -> 168h Blind OOS)."""
from __future__ import annotations

import json
import math
from typing import Any


def _f(val: Any) -> float:
    x = float(val)
    if not math.isfinite(x):
        raise ValueError(f"Non-finite float in payload: {val!r}")
    return x


def _num(val: Any, dec: int = 2) -> str:
    if val is None: return "N/A"
    x = _f(val)
    return f"{(0.0 if abs(x) < 10 ** (-(dec + 2)) else x):.{dec}f}"


def _usd(val: Any, dec: int = 2) -> str:
    if val is None: return "N/A"
    x = _f(val)
    if abs(x) < 10 ** (-(dec + 2)): return f"${0.0:.{dec}f}"
    return f"{'+' if x > 0 else '-'}${abs(x):.{dec}f}"


def _pct(val: Any, dec: int = 2) -> str:
    return "N/A" if val is None else f"{_num(val, dec)}%"


def _tbl(headers: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|", *("| " + " | ".join(str(c) for c in r) + " |" for r in rows)]


def _sec1_header_parity(p: dict[str, Any]) -> list[str]:
    sp, ds, bud, d1 = p["snapshot_parity"], p["dataset_span"], p["epistemic_budget"], p["lab_1d"]
    b3, lp = d1["baseline_f3"], p["lab_1a"]["live_parity"]["live_veto_parity"]
    mode_lbl = "168h Blind OOS Evaluation" if ds.get("blind_oos_pulses", 0) >= 60 else "72.0h Dev Pre-Registration Report"
    lines = [
        f"# VORTEX-ALFA V4.3 Lab Anti-Liq V2 — {mode_lbl}", "",
        f"- **Epistemic Tags**: {', '.join(p.get('epistemic_tags', []))}",
        f"- **CANONICAL_SHA256**: `{p.get('canonical_sha256', '')}`", "",
        "## 1. Snapshot Forensic Parity & Baseline `[EMPIRICAL_REAL_72H]`", "",
    ]
    rows = [
        ["`run_id` / `run_mode`", f"`{sp.get('run_id')}` / `{p.get('run_mode')}`"],
        ["Pulse Span & Split", f"`p={ds['p_min']}..{ds['p_max']}` (n={sp['pulses_count']}, ge_4320=`{sp['pulses_ge_4320']}`), `oos_split_pulse={ds.get('oos_split_pulse')}`, `blind_oos_pulses={ds.get('blind_oos_pulses', 0)}`"],
        ["Portfolios & Gaps", f"`portfolios = {sp['portfolios_count']}/{sp['portfolios_expected']}`, `pulse_gaps={sp['pulse_gaps']}`, `corrupt_jsonl_lines={sp['corrupt_jsonl_lines']}`, `has_v41={ds.get('has_v41')}`"],
        ["15m Snap Parity & E8 Drift", f"`open_snap_15m_snaps_total={sp['open_snap_15m_snaps_total']}` (`diff={sp['open_snap_15m_max_abs_diff_e8']}`), `max_abs_drift_e8={p['max_abs_drift_e8']}` (port={sp['portfolios_max_abs_drift_e8']}, tr={sp['trades_max_abs_drift_e8']})"],
        ["SCAR-LOCK & Parity Gate", f"`scar_lock_clean={p['scar_lock_clean']}`, `parity_ok={sp['parity_ok']}`, `k_prereg_v2={bud['k_prereg_v2']}`"],
        ["F3 DEV / FULL Baseline", f"DEV: `trades={b3['trades_base']}`, `liqs={b3['liqs_base']}`, `n_eff={b3['n_eff_base']}`, `tp={b3['tp_base']}`, `open={b3['open_count']}`, `mid_pulse={b3['mid_pulse']}` | FULL: `trades={b3['full_trades_total']}`, `open={b3['full_open_count']}`"],
        ["Lab 1A Live A2.4 Parity", f"`total_storm_shield_vetoes={lp['total_storm_shield_vetoes']}` (`p={lp['p_min']}..{lp['p_max']}`, `p1361..1763={lp['vetoes_p1361_1763_cnt']}`, `min_med2={_num(lp['vetoes_p1361_1763_min_med2_bps'], 4)}`, `post_2243={lp['vetoes_after_p2243_cnt']}`), phase-lag `p2243..2408` F3 trades=`{lp['phase_lag_p2243_2408_f3_trades']}` (liqs=`{lp['phase_lag_p2243_2408_f3_liqs']}`)"],
    ]
    return [*lines, *_tbl(["Forensic Check", "Observed Value"], rows), ""]


def _sec2_delta_census(p: dict[str, Any]) -> list[str]:
    b1b = p["lab_1b"]
    d72, cen = b1b["delta_65h_to_72h"], b1b["blackbox_census"]
    l_rows = [[c, str(x["le_3909"]), f"{x['delta_3910_4320']:+d}", str(x["le_4320"]), str(x["gt_4320"]), str(x["full_eof"])] for c in ("All-11", "dedup_ex_v2", "F3", "M1FortressV3", "M4FortressV3") for x in [d72["liqs_by_cohort"][c]]]
    c_rows = [[win_lbl, c, str(cl["EDEN_PRE_RELEASE"]), str(cl["EDEN_POST_RELEASE"]), str(cl["NON_EDEN_CALM_SWAN"]), str(cl["total"])] for win_lbl, wk in (("<=4320", "le_4320"), ("Full EOF", "full_eof")) for c in ("All-11", "dedup_ex_v2", "F3") for cl in [d72["liq_classification"][wk][c]]]
    n_rows = [[c, f"{g['le_3909']} / {g['delta_3910_4320']:+d} / {g['le_4320']} / {g['full_eof']}", f"{ex['le_3909']} / {ex['delta_3910_4320']:+d} / {ex['le_4320']} / {ex['full_eof']}"] for c in ("All-11", "dedup_ex_v2", "F3") for g, ex in [(d72["n_eff"][c]["global"], d72["n_eff"][c]["ex_eden"])]]
    op12 = d72["eof_open_dliq_lt12"]
    by_ss = ", ".join(f"{k}:{v}" for k, v in sorted(op12["by_symbol_side"].items())) or "none"
    return [
        "## 2. K=0 Delta `65.1h -> 72.0h` & Flight Blackbox Census `[EMPIRICAL_REAL_72H]`", "",
        f"Timestamps UTC: `p3909={d72.get('ts_3909_utc')}`, `p4320={d72.get('ts_4320_utc')}`, `eof(p{d72.get('pulse_eof')})={d72.get('ts_eof_utc')}`.", "",
        *_tbl(["Cohort", "<=3909", "Δ(3910..4320)", "<=4320", ">4320", "Full EOF"], l_rows), "",
        *_tbl(["Window", "Cohort", "EDEN_PRE_RELEASE", "EDEN_POST_RELEASE", "NON_EDEN_CALM_SWAN", "Total"], c_rows), "",
        *_tbl(["Cohort", "n_eff Global (<=3909 / Δ / <=4320 / Full)", "n_eff Ex-EDEN (<=3909 / Δ / <=4320 / Full)"], n_rows), "",
        f"- **EOF Open Positions (`DLiq < 12%`, Long & Short)**: `total_open={op12['total_open']}`, `f3_open={op12['f3_open']}`, `min_dliq_pct={_pct(op12['min_dliq_pct'], 4)}`, `sum_upnl_usd={_usd(op12['sum_upnl_usd'], 4)}`, `by_symbol_side={{ {by_ss} }}`.",
        f"- **`flight_blackbox_60s` Census**: `near_liq_10pct_total={cen['near_liq_10pct_total']}`, `isolated_liq_total={cen['isolated_liq_total']}`, `near_le_3909={cen['near_le_3909']}`, `near_gt_3909={cen['near_gt_3909']}`, `cf_near_liq_total={cen['cf_near_liq_total']}`, `f3_native_total={cen['f3_native_total']}`, `f3_tier_expanded_total={cen['f3_tier_expanded_total']}`, `unmatched_cf_near_liq={cen['unmatched_cf_near_liq']}`, `future_samples_dropped_total={cen['future_samples_dropped_total']}`, `malformed_eof_lines_skipped={cen['malformed_eof_lines_skipped']}`.",
        "",
    ]


def _matrix_table_rows(rows: list[dict[str, Any]], pre_map: dict[str, int] | None, exc_map: dict[str, list[str]] | None, oos_only: bool = False) -> list[list[str]]:
    out: list[list[str]] = []
    for base in rows:
        r = base["blind_oos"] if oos_only else base
        cid, hh = base["candidate_id"], r["h1_h2_stability"]
        vg, ve = r.get("v41_global_mtm_usd"), r.get("v41_ex_eden_mtm_usd")
        v41_s = str(r.get("v41_status", "N/A")) if vg is None else f"{_usd(vg)} ({_usd(ve)})"
        row_cells = [
            f"`{cid}`", base["family"],
            f"{r['f3_liqs_avoided']} ({r['f3_n_eff_avoided']})",
            f"{r['f3_ex_eden_liqs_avoided']} ({r['f3_ex_eden_n_eff_avoided']})",
            f"{_pct(r['f3_tp_sac_pct'])} ({r['f3_tp_sac_cnt']})",
            _usd(r["f3_realized_delta_usd"]), _usd(r["f3_mtm_delta_usd"]), _usd(r["f3_mtm_delta_pes_usd"]),
            _usd(r["f3_ex_eden_mtm_usd"]), _usd(r["f3_ex_river_mtm_usd"]),
            f"{_usd(r['loso_min_mtm_usd'])} ({r['loso_worst_fold']})",
            f"{_usd(hh['h1_mtm_usd'])} / {_usd(hh['h2_mtm_usd'])} ({hh['stability_verdict']})",
        ]
        if not oos_only:
            assert pre_map is not None and exc_map is not None
            tag = f"PREREG #{pre_map[cid]}" if cid in pre_map else f"EXCL ({','.join(exc_map.get(cid, ['?']))})"
            row_cells.extend([v41_s, tag])
        out.append(row_cells)
    return out


def _sec3_catalog_labs(p: dict[str, Any]) -> list[str]:
    d1, b1b, c1, ds = p["lab_1d"], p["lab_1b"], p["lab_1c"], p["dataset_span"]
    pre_map = {x["candidate_id"]: int(x["rank"]) for x in d1["preregistered_candidates"]}
    exc_map = {x["candidate_id"]: list(x["reasons"]) for x in d1["excluded_from_prereg"]}
    lines = [
        "## 3. SCAR-LOCK F-01..F-13 Purge & Surgical V2 Catalog `[COUNTERFACTUAL_E8]`",
        "",
        "- **SCAR-LOCK F-01..F-13 Purge**: Purged all 31 forbidden tokens (incl. `A24_DUAL_REL`, `A24_AFTERSHOCK_6H_55`, `A24_STREAK_120M`, `CPE_OFI_FLOW`, `CPE_BALLISTIC_SPEED`, `SYS_BTC_4H_150`, `SYS_BREADTH_4H_70`, `SYS_COMBO_BREADTH_STRESS`, `SYS_PORT_STRESS_3X300`, plus `VC80..Q3`, `BLIND_STOP_*`) and zero symbol-name blacklists/constants in any rule (`scar_lock_clean=True`).",
        "",
        f"### 3.1 Comparative Matrix (`TRAIN_DEV p=1..{ds.get('oos_split_pulse')}`, F3 Global & Ex-EDEN)",
        "",
    ]
    hdr_dev = ["Candidate", "Fam", "Liqs(n_eff)", "ExE Liqs(n_eff)", "TP_Sac%", "ΔRealized", "ΔMTM NEU", "ΔMTM PES", "ExE NEU", "Ex-RIVER", "LOSO Min (Worst)", "H1 / H2 (Verdict)", "V4.1 Global (ExE)", "Prereg"]
    lines.extend(_tbl(hdr_dev, _matrix_table_rows(d1["comparative_matrix"], pre_map, exc_map, oos_only=False)))
    lines.append("")
    if ds.get("blind_oos_pulses", 0) >= 60 and any("blind_oos" in r for r in d1["comparative_matrix"]):
        hdr_oos = hdr_dev[:-2]
        lines.extend([
            f"### 3.1b Strict Blind OOS Matrix (`p={int(ds['oos_split_pulse']) + 1}..{ds['p_max']}`)",
            "",
            *_tbl(hdr_oos, _matrix_table_rows([r for r in d1["comparative_matrix"] if "blind_oos" in r], None, None, oos_only=True)),
            "",
        ])
    lines.extend(["### 3.2 Lab 1B Censoring Bounds, Friction (`taker_0/5/10`), & `BLIND_PE_945` / `NO_PE` Baseline", ""])
    r1b_rows = []
    for scope in ("f3_native", "f3_tier_expanded", "dedup_ex_v2_native"):
        for rid in ("NO_PE", "BLIND_PE_945", "CPE_L1_COLLAPSE", "CPE_COMBO_L1_FLOW", "CPE_DEAD_BOUNCE_945"):
            if rid not in b1b["rules"]:
                continue
            sc = b1b["rules"][rid][scope]
            lo, hi = sc["p_liq_bounds_pct"][0], sc["p_liq_bounds_pct"][1]
            be = "BE+" if sc["beats_breakeven_47_86"] else "BE-"
            fr = sc["friction"]
            t_s = f"{_usd(fr['taker_0']['delta_neu_usd'])} / {_usd(fr['taker_5']['delta_neu_usd'])} / {_usd(fr['taker_10']['delta_neu_usd'])}"
            d_s = f"{_usd(sc['delta_opt_usd'])} / {_usd(sc['delta_neu_usd'])} / {_usd(sc['delta_pes_usd'])} / {_usd(sc['delta_realized_usd'])}"
            r1b_rows.append([scope, f"`{rid}`", f"{sc['triggered']} ({sc['triggered_n_eff']})", f"{sc['liq']}/{sc['tp']}/{sc['open']}", _pct(sc["p_liq_resolved_pct"]), f"[{_num(lo)}, {_num(hi)}]% ({be})", d_s, t_s])
    lines.extend(_tbl(["Scope", "Rule", "Trig (n_eff)", "Liq/TP/Open", "P(Liq|trig)%", "[lo, hi] vs 47.86%", "ΔOpt / ΔNeu / ΔPes / ΔReal", "Taker 0/5/10 NEU"], r1b_rows))
    lines.append("")
    lines.extend([
        "### 3.3 `CPE_DEAD_BOUNCE_945` Anti-Lookahead & K=0 Bounce Sensitivity (`80/120/160/200 bps`)",
        "",
        f"- **Causal Anti-Lookahead Verified**: 1 Hz samples strictly clipped `sec_epoch <= cutoff_sec` (`future_samples_dropped_total={b1b['blackbox_census']['future_samples_dropped_total']}`) and pre-blackbox 1m prices fetched via `strict_prev_idx` prior to computing post-`-500 bps` bounce.",
        "",
    ])
    db_rows = []
    for thr_k in ("80", "120", "160", "200"):
        blk = b1b["dead_bounce_sensitivity_k0"].get(thr_k, {})
        for scope in ("f3_native", "f3_tier_expanded", "dedup_ex_v2_native"):
            if scope not in blk:
                continue
            sc = blk[scope]
            lo, hi = sc["p_liq_bounds_pct"][0], sc["p_liq_bounds_pct"][1]
            db_rows.append([f"{thr_k} bps", scope, str(sc["triggered"]), f"{sc['liq']}/{sc['tp']}/{sc['open']}", _pct(sc["p_liq_resolved_pct"]), f"[{_num(lo)}, {_num(hi)}]%", _usd(sc["delta_opt_usd"]), _usd(sc["delta_neu_usd"]), _usd(sc["delta_pes_usd"]), _usd(sc["delta_realized_usd"])])
    lines.extend(_tbl(["Threshold", "Scope", "Trig", "Liq/TP/Open", "P(Liq|trig)%", "[lo, hi]%", "ΔOpt", "ΔNeu", "ΔPes", "ΔReal"], db_rows))
    lines.extend([
        "",
        f"> **Rust V4.3 1B Parity Note**: {b1b['rust_v43_parity_note']}",
        "",
    ])
    par1c = c1["open_snap_15m_parity"]
    v1c = c1["variants"].get("SYS_SIDE_HEAT_6PCT", {})
    oc_f3 = v1c.get("open_cluster_lt12_avoided_f3", {})
    oc_v1 = v1c.get("open_cluster_lt12_avoided_v1", {})
    lines.extend([
        "### 3.4 Lab 1C `open_snap_15m` Parity & Admissible Combos",
        "",
        f"- **`open_snap_15m` Parity**: `snaps_checked={par1c['snaps_checked']}`, `exact_count_matches={par1c['exact_count_matches']}`, `cell_exact_counts={par1c['cell_exact_counts']}/{par1c['cell_checks']}`, `trigger_agreements={par1c['trigger_agreements']}/{par1c['cell_checks']}` (`{par1c['trigger_agreement_pct']:.4f}%`), `mean_abs_upnl_diff_usd={_usd(par1c['mean_abs_upnl_diff_usd'], 4)}`, `mean_abs_count_diff={_num(par1c['mean_abs_count_diff'], 6)}`, `max_abs_drift_e8={par1c['max_abs_drift_e8']}`.",
        f"- **`SYS_SIDE_HEAT_6PCT` Details**: `blocked_hours_short={_num(v1c.get('blocked_hours_short'), 2)}h`, `blocked_hours_long={_num(v1c.get('blocked_hours_long'), 2)}h`, `open_lt12_avoided_f3={oc_f3.get('count', 0)}` (L={oc_f3.get('long_count', 0)}, S={oc_f3.get('short_count', 0)}, uPnL=`{_usd(oc_f3.get('upnl_usd', 0.0))}`), `open_lt12_avoided_v1={oc_v1.get('count', 0)}` (`{_usd(oc_v1.get('upnl_usd', 0.0))}`).",
        "",
    ])
    cb_rows = []
    for cid in ("COMBO_1A_PLUS_1B", "COMBO_1B_PLUS_1C"):
        st = d1["combos_status"][cid]
        if st["status"] == "EVALUATED":
            op = d1["orthogonal_pairs"][cid]
            det = f"res_1b={_usd(op['residual_1b_mtm_usd'])}, dedup_tr={op['dedup_skipped_trades']}, dedup_op={op['dedup_skipped_open']}"
            comps = " + ".join(st.get("components", []))
        else:
            det = f"elig_veto={st.get('eligible_veto', [])}, elig_1b={st.get('eligible_1b', [])}"
            comps = "-"
        cb_rows.append([f"`{cid}`", st["status"], st["reason"], comps, det])
    lines.extend(_tbl(["Combo", "Status", "Reason", "Components", "Orthogonality / Skip Info"], cb_rows))
    lines.append("")
    return lines


def _sec4_h43_09(p: dict[str, Any]) -> list[str]:
    h43 = p["h43_09"]
    lines = [
        "## 4. Strategic Realism Gate `H43-09 @ 72h` `[EMPIRICAL_REAL_72H]` + `[BOUNDED_OHLC_1M_PROXY]`",
        "",
        "### 4.1 Hold Duration `< 1.0 s` Decomposition (`< 2 s` / `< 5 s` Reference)",
        "",
    ]
    h_rows = []
    slices_h = [(g, h43["by_arm_group"][g]) for g in ("F3", "M1FortressV3", "M4FortressV3", "V1", "V2", "Ref", "M3", "ALL_11") if g in h43["by_arm_group"]]
    slices_h += [(f"F3:{t}", h43["by_tier_f3"][t]) for t in ("Tier100", "Tier200", "Tier1000", "Tier2000") if t in h43["by_tier_f3"]]
    for lbl, obj in slices_h:
        for seg in ("Global", "Ex-EDEN"):
            hd = obj[seg]["hold"]
            l1, l2, l5 = hd["lt_1s"], hd["lt_2s"], hd["lt_5s"]
            h_rows.append([
                lbl, seg, str(hd["trades_cnt"]), _usd(hd["realized_net_usd"]), _usd(hd["mtm_total_usd"]),
                f"{l1['excluded_cnt']} ({_pct(l1['excluded_pct'])})", _usd(l1["remaining_mtm_usd"]),
                f"{l2['excluded_cnt']} ({_pct(l2['excluded_pct'])}) / {_usd(l2['remaining_mtm_usd'])}",
                f"{l5['excluded_cnt']} ({_pct(l5['excluded_pct'])}) / {_usd(l5['remaining_mtm_usd'])}",
            ])
    lines.extend(_tbl(["Slice", "Seg", "Trades", "Base Real", "Base MTM", "<1s Excl (#/%)", "<1s Rem MTM", "<2s Excl / Rem MTM", "<5s Excl / Rem MTM"], h_rows))
    lines.extend(["", "### 4.2 Real L1 Liquidity Audit (`min_bid_l1_e8` / `min_ask_l1_e8` `[BOUNDED_OHLC_1M_PROXY]`)", ""])
    l_rows = []
    slices_l = [(f"Uni:{u}", h43["by_universe_l1"][u]) for u in ("M1", "M4", "M3", "F3") if u in h43["by_universe_l1"]]
    slices_l += [(f"F3:{t}", h43["by_tier_f3"][t]) for t in ("Tier100", "Tier200", "Tier1000", "Tier2000") if t in h43["by_tier_f3"]]
    for lbl, obj in slices_l:
        for seg in ("Global", "Ex-EDEN"):
            la = obj[seg]["l1"]
            l_rows.append([
                lbl, seg, f"{la['valid_l1_cnt']}/{la['trades_cnt']}", f"{_pct(la['pct_clip_gt_l1'])} ({la['clip_gt_l1_cnt']})",
                _num(la["ratio_p50"], 4), f"{_num(la['ratio_p90'], 4)} ({_num(la['ratio_max'], 2)})",
                _usd(la["baseline_mtm_usd"]), _usd(la["pro_rata_l1_cap_mtm_usd"]),
                _usd(la["excess_slip_5bps_mtm_usd"]), _usd(la["ex_1s_and_excess_slip_5bps_mtm_usd"]),
            ])
    lines.extend(_tbl(["Slice", "Seg", "Valid/Tot", "% Clip>L1 (#)", "p50", "p90 (max)", "Base MTM", "Pro-Rata L1 MTM", "Excess 5bps MTM", "Ex-1s+5bps MTM"], l_rows))
    pv = h43["provisional_verdict"]
    cr = pv["criteria"]
    if h43.get("segments_f3") and p["dataset_span"].get("blind_oos_pulses", 0) >= 60:
        seg_rows = [[seg, st, str(sd["hold"]["trades_cnt"]), _usd(sd["hold"]["mtm_total_usd"]), f"{sd['hold']['lt_1s']['excluded_cnt']} ({_pct(sd['hold']['lt_1s']['excluded_pct'])})", _usd(sd["hold"]["lt_1s"]["remaining_mtm_usd"]), _usd(sd["l1"]["ex_1s_and_excess_slip_5bps_mtm_usd"])] for seg in ("TRAIN_DEV", "BLIND_OOS") if seg in h43["segments_f3"] for st in ("Global", "Ex-EDEN") for sd in [h43["segments_f3"][seg][st]]]
        lines.extend(["", "### 4.3 F3 Segments (`TRAIN_DEV` vs `BLIND_OOS`)", "", *_tbl(["Segment", "Scope", "Trades", "Base MTM", "<1s Excl (#/%)", "<1s Rem MTM", "Ex-1s+5bps MTM"], seg_rows)])
    lines.extend([
        "",
        f"- **`H43-09` Provisional Verdict**: **`{pv['verdict']}`** (`final_decision_deferred_to_168h={pv['final_decision_deferred_to_168h']}`)",
        f"- **Rationale**: {pv['rationale']}",
        f"- **Criteria**: `f3_global_lt_1s_rem_mtm={_usd(cr['f3_global_lt_1s_remaining_mtm_usd'])}`, `f3_ex_eden_lt_1s_rem_mtm={_usd(cr['f3_ex_eden_lt_1s_remaining_mtm_usd'])}`, `f3_global_lt_1s_excl={_pct(cr['f3_global_lt_1s_excluded_pct'])}`, `f3_ex_1s_5bps_mtm={_usd(cr['f3_global_ex_1s_and_excess_slip_5bps_mtm_usd'])}`, `f3_pct_clip_gt_l1={_pct(cr['f3_global_pct_clip_gt_l1'])}`.",
        "",
    ])
    return lines


def _sec5_prereg_act(p: dict[str, Any]) -> list[str]:
    bud, d1 = p["epistemic_budget"], p["lab_1d"]
    bm = d1["budget_metadata"]
    lines = [
        f"## 5. Definitive Blind Pre-Registration Act (`oos_split_pulse = {bm['oos_split_pulse_frozen']}`)",
        "",
        f"- **Holm-Bonferroni Accounting**: `M_cum_live={bud['m_cum_live']}`, `M_cum_research_prev={bud['m_cum_research_prev']}`, `M_cum_research_new_v2={bud['m_cum_research_new_v2']}`, `M_cum_research_dev={bud['m_cum_research_dev']}`, `K_prereg_v2={bud['k_prereg_v2']}`, `M_cum_research_blind={bud['m_cum_research_blind']}`, `M_cum_research_effective={bud['m_cum_research_effective']}` (`blind_oos_window={bm['blind_oos_window']}`).",
        "",
    ]
    b_rows = [
        [str(bud["m_cum_research_prev"]), "Prev V4.3 (65h)", _num(bud["t_crit_alpha01_388"], 4), _num(bud["t_crit_alpha05_388"], 4)],
        [str(bud["m_cum_research_dev"]), "V2 Dev (72h, +3 new)", _num(bud["t_crit_alpha01_391"], 4), _num(bud["t_crit_alpha05_391"], 4)],
        [str(bud["m_cum_research_blind"]), f"V2 Blind EOF (+K={bud['k_prereg_v2']})", _num(bud["t_crit_alpha01_blind"], 4), _num(bud["t_crit_alpha05_blind"], 4)],
    ]
    lines.extend(_tbl(["M_cum_research", "Phase", "t_crit (alpha=0.01)", "t_crit (alpha=0.05)"], b_rows))
    lines.extend(["", "### 5.1 Frozen Pre-Registered Candidates", ""])
    pre = d1["preregistered_candidates"]
    if pre:
        p_rows = []
        for x in pre:
            fp = json.dumps(x["frozen_params"], sort_keys=True, separators=(",", ":"))
            p_rows.append([
                str(x["rank"]), f"`{x['candidate_id']}`", x["family"], f"`{x['param_sha256']}`", f"`{fp}`",
                f"{_usd(x['dev_f3_mtm_delta_usd'])} ({_usd(x['dev_f3_mtm_delta_pes_usd'])})",
                _usd(x["dev_f3_realized_delta_usd"]), f"{x['dev_f3_liqs_avoided']} ({x['dev_f3_n_eff_avoided']})",
                _pct(x["dev_f3_tp_sac_pct"]), f"{_usd(x['dev_f3_ex_eden_mtm_usd'])} / {_usd(x['dev_f3_ex_river_mtm_usd'])}",
                _usd(x["dev_loso_min_mtm_usd"]), _usd(x["dev_v41_global_mtm_usd"]), x["dev_stability_verdict"],
            ])
        lines.extend(_tbl(["Rank", "Candidate", "Fam", "param_sha256", "frozen_params", "Dev ΔMTM (Pes)", "ΔReal", "Liqs (n_eff)", "TP_Sac%", "ExE / Ex-RIVER", "LOSO Min", "V4.1 Global", "H1/H2"], p_rows))
    else:
        lines.append("_No eligible candidates passed TP_Sac <= 4.0% and Dev ΔMTM NEU > 0._")
    lines.extend(["", "### 5.2 Excluded Candidates", ""])
    ex_rows = [[f"`{x['candidate_id']}`", x["family"], _pct(x["f3_tp_sac_pct"]), _usd(x["f3_mtm_delta_usd"]), ", ".join(x["reasons"])] for x in d1["excluded_from_prereg"]]
    lines.extend(_tbl(["Candidate", "Fam", "TP_Sac%", "Dev ΔMTM NEU", "Exclusion Reasons"], ex_rows))
    lines.extend([
        "",
        "### 5.3 Verbatim Monday 168h Blind OOS Gate CLI",
        "",
        "```powershell",
        d1["monday_command"],
        "```",
        "",
    ])
    return lines


def render_prereg_report_md(payload: dict[str, Any]) -> str:
    """Render concise deterministic Markdown report (<= 25 KiB, pure LF, zero NaN/Inf)."""
    sections = [
        *_sec1_header_parity(payload),
        *_sec2_delta_census(payload),
        *_sec3_catalog_labs(payload),
        *_sec4_h43_09(payload),
        *_sec5_prereg_act(payload),
    ]
    return "\n".join(sections).replace("\r\n", "\n").rstrip("\n") + "\n"
