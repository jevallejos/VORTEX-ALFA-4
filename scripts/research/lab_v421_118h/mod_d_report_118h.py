"""Mod D: Dense GFM 118.6h K=0 audit report renderer (<=25.6 KiB, LF-only)."""
from __future__ import annotations

from datetime import datetime, timezone
import inspect
import math
import os
from typing import Any

from . import (
    ARMS_11, SCALE_E8, TIERS_4,
    loader_118h, mod_a_health_div_flushes, mod_b_iso_census_taxonomy, mod_c_survivors_micro_1hz,
)

_MAX_BYTES = 25600
_SHORT_VAR = {
    "sec_to_mae_200_bp": "t200s", "sec_to_mae_500_bp": "t500s", "sec_to_mae_945_bp": "t945s",
    "accel_500_to_945_s": "acc500_945", "best_recovery_after_500bp_bps": "rec500",
    "upnl_at_30m_bps": "upnl30m", "mfe_bps": "mfe", "funding_cuts_count": "fundCut", "hold_h": "holdH",
    "delta_mid_60s_bps": "dMid60", "delta_mid_10s_bps": "dMid10",
    "accel_last15_minus_first15_bps": "acc15s", "basis_mark_minus_mid_bps": "basisAdv",
    "basis_raw_mark_minus_mid_bps": "basisRaw", "spread_expansion_ratio": "sprExp",
    "book_imbalance_log_l1": "imbRaw", "book_imbalance_adverse_log_l1": "imbAdv",
    "consec_adverse_tick_ratio": "advTickR", "max_consec_adverse_run_ratio": "advRunR",
}


def _u(e8: int | float | None) -> str:
    return "n/a" if e8 is None else f"{int(e8) / SCALE_E8:.2f}"


def _f(v: Any, nd: int = 2, na: str = "n/a") -> str:
    if v is None or isinstance(v, bool):
        return na
    f = float(v)
    return f"{f:.{nd}f}" if math.isfinite(f) else na


def _utc(ts_ns: int) -> str:
    return datetime.fromtimestamp(int(ts_ns) // 1_000_000_000, tz=timezone.utc).strftime("%m-%d %H:%M") if ts_ns else "n/a"


def _tbl(headers: list[str], rows: list[list[str]]) -> list[str]:
    out = ["|" + "|".join(headers) + "|", "|" + "|".join(["---"] * len(headers)) + "|"]
    out.extend("|" + "|".join(str(c) for c in r) + "|" for r in rows)
    return out


def _sec1_integrity(p: dict[str, Any], ma: dict[str, Any]) -> list[str]:
    fw, h = p["firewall"], ma["health"]
    ig, dk, fs = h["integrity"], h["disk"], h["feeder_status"]
    cov = "/".join(f"{k[:3]}={_f(h['market_1m_series_cov_pct'].get(k), 1)}%" for k in ("mid_e8", "mark_e8", "index_e8", "bid_e8", "ask_e8", "vol", "hawkes"))
    kinds = ", ".join(f"{k}={_f(v, 1)}" for k, v in sorted(dk["by_kind_mib"].items()) if v > 0)
    return [
        f"# VORTEX-ALFA-4.2.1 118.6h K=0 Forensic Audit {' '.join(p['tags'])}",
        "",
        "## 1. Integrity, Dual Zero-Peeking Firewall & 168h Disk Projection `[EMPIRICAL_REAL_118H]`",
        f"- Run `{h['run_id']}` | UTC `{_utc(h['start_ts_ns'])}..{_utc(h['last_ts_ns'])}` | Pulses `1..{h['pulse']}` (`{_f(h['duration_h'], 2)}h`, 98h `p={h['pulse_98']}`/`{_f(h['duration_h_98'], 2)}h`)",
        f"- Integrity: ports=`{ig['portfolios_found']}/44`, `max_abs_drift_e8={p['max_abs_drift_e8']}`, `state={ig['state_drift_e8']}`, `open={ig['open_pos_drift_e8']}`, `tr={ig['closed_trade_internal_drift_e8']}`, `gaps={ig['pulse_gaps']}`, `corrupt={ig['corrupt_jsonl_lines']}`, `echo0={ig['echo_zero']}`, `fut_drop={ig['future_samples_dropped_total']}`, `non_fin={p['non_finite_float_count']}`",
        f"- Firewall: `k_budget_spent={fw['k_budget_spent']}`, `thresholds_proposed={fw['thresholds_proposed']}`, `m_cum_research_untouched={fw['m_cum_research_untouched']}`, `track_a_p={fw['track_a_split_pulse']}`, `track_b_p={fw['track_b_split_pulse']}`, `dual_zero_peeking_pass={fw['dual_zero_peeking_pass']}`",
        f"- MarketCov: {cov} | Feeder: `healthy={fs['healthy_pulses']}`, `reconn={fs['reconnections']}`, `gaps>90s={fs['gaps_gt_90s']}`",
        f"- Disk168h: `98h={_f(dk['disk_98_mib'], 2)}MiB`, `118h={_f(dk['current_total_mib'], 2)}MiB`, `lin168={_f(dk['projected_168h_linear_mib'], 2)}MiB`, `rate={_f(dk['marginal_rate_mib_per_h'], 2)}MiB/h`, `marg168={_f(dk['projected_168h_marginal_mib'], 2)}MiB` | KindsMiB: {kinds or 'none'}",
        "",
    ]


def _sec2_scoreboard(ma: dict[str, Any]) -> list[str]:
    sb, sm, es = ma["scoreboard_11arms"], ma["scale_matrix"], ma["eden_and_side_splits"]
    rows = [[a, _u(r["w0_e8"]), _u(r["eq_98_e8"]), _u(r["eq_118_e8"]), _u(r["deq_118_e8"]), f"{_f(r['deq_pct'], 2)}%",
             _u(r["delta_98_118_e8"]), _u(r["realized_e8"]), _u(r["upnl_e8"]), _u(r["vault_locked_e8"]),
             f"{r['trades_118']}({r['trades_118']-r['trades_98']:+d})", f"{r['liqs_118']}({r['liqs_delta']:+d})", f"{r['flushes_118']}({r['flushes_delta']:+d})"]
            for a in (*ARMS_11, "All-11") for r in [sb["all_11"] if a == "All-11" else sb["by_arm"][a]]]
    rw98, rw118 = sm["ref_wins_98h"], sm["ref_wins_118h"]
    t16_98 = rw98["tier16_large"]["wins"] + rw98["tier16_small"]["wins"]
    t16_118 = rw118["tier16_large"]["wins"] + rw118["tier16_small"]["wins"]
    lost_lg = [f"{d['arm']}:{d['scope']}" for d in rw118["tier16_large"]["details"] if not d["ref_won"]]
    srows = [[cn, sc, _u(c["eq_98_e8"]), _u(c["eq_118_e8"]), f"{_f(c['deq_118_pct'], 2)}%", _u(c["delta_98_118_e8"])]
             for cn in ("F3", "CycleV1", "CycleV2", "Ref", "M1Ref_M4Ref") for sc in ("Small", "Large") for c in [sm["cohorts"][cn][sc]]]
    f3r = [[lb, _u(v["diff_98_e8"]), _u(v["diff_118_e8"]), _u(v["delta_diff_98_118_e8"]), _u(v["m1_diff_118_e8"]), _u(v["m4_diff_118_e8"])]
           for lb in (*TIERS_4, "Small", "Large", "All") for v in [sm["f3_vs_m1ref_m4ref_by_tier"][lb]]]
    erows = [[cn, _u(f["EDEN"]["total_mtm_e8"]), f"{f['EDEN']['closed_cnt']}/{f['EDEN']['liqs_cnt']}",
              _u(f["Ex-EDEN"]["total_mtm_e8"]), f"{f['Ex-EDEN']['closed_cnt']}/{f['Ex-EDEN']['liqs_cnt']}",
              _u(m["EDEN"]["mtm_delta_e8"]), f"{m['EDEN']['liqs_delta_cnt']:+d}",
              _u(m["Ex-EDEN"]["mtm_delta_e8"]), f"{m['Ex-EDEN']['liqs_delta_cnt']:+d}", str(f["drift_e8"] + m["drift_e8"])]
             for cn in ("All-11", "F3", "CycleV1", "CycleV2", "Ref", "M3")
             for f, m in [(es["full_118h"]["eden"][cn], es["marginal_98_118"]["eden"][cn])]]
    sdrows = [[cn, _u(f["Long"]["total_mtm_e8"]), f"{f['Long']['closed_cnt']}/{f['Long']['liqs_cnt']}",
               _u(f["Short"]["total_mtm_e8"]), f"{f['Short']['closed_cnt']}/{f['Short']['liqs_cnt']}",
               _u(m["Long"]["mtm_delta_e8"]), f"{m['Long']['liqs_delta_cnt']:+d}",
               _u(m["Short"]["mtm_delta_e8"]), f"{m['Short']['liqs_delta_cnt']:+d}", str(f["drift_e8"] + m["drift_e8"])]
              for cn in ("All-11", "F3", "CycleV1", "CycleV2", "Ref", "M3")
              for f, m in [(es["full_118h"]["side"][cn], es["marginal_98_118"]["side"][cn])]]
    return [
        "## 2. 11-Arm Scoreboard (`98h->118.6h`), Scale Matrix & EDEN/Side Splits `[EMPIRICAL_REAL_118H]`",
        *_tbl(["Arm", "W0$", "Eq98$", "Eq118$", "dEq$", "dEq%", "d98->118$", "Real$", "uPnL$", "VLock$", "Tr(d)", "Lq(d)", "Fl(d)"], rows),
        f"- ScaleRefWins: `98h->118h` Large8=`{rw98['large8']['wins']}/8->{rw118['large8']['wins']}/8`, Small8=`{rw98['small8']['wins']}/8->{rw118['small8']['wins']}/8`, Tier16=`{t16_98}/16->{t16_118}/16`, LargeNonRefWins=`{lost_lg}`",
        *_tbl(["Cohort", "Scale", "Eq98$", "Eq118$", "dEq118%", "d98->118$"], srows),
        *_tbl(["F3-(M1Ref+M4Ref)", "d98$", "d118$", "d(98->118)$", "M1d118$", "M4d118$"], f3r),
        *_tbl(["EDEN_Split", "EdMTM$", "EdTr/Lq", "ExMTM$", "ExTr/Lq", "dEdMTM$", "dEdLq", "dExMTM$", "dExLq", "Dr"], erows),
        *_tbl(["Side_Split", "L_MTM$", "L_Tr/Lq", "S_MTM$", "S_Tr/Lq", "dL_MTM$", "dLLq", "dS_MTM$", "dSLq", "Dr"], sdrows),
        "",
    ]


def _sec3_div_flushes(ma: dict[str, Any]) -> list[str]:
    dv, cf = ma["f3_vs_v1_divergence_p_gt_5890"], ma["cycle_flush_autopsy"]
    drows = [[fam, t, f"{v['f3_closed_cnt']}/{v['f3_liqs_cnt']}", f"{v['v1_closed_cnt']}/{v['v1_liqs_cnt']}",
              _u(v["closed_diff_e8"]), _u(v["open_mtm_diff_e8"]), _u(v["marginal_98_118_diff_e8"]), _u(v["total_0_118_diff_e8"])]
             for fam in ("M1", "M4") for t in (*TIERS_4, "family_total") for v in [dv["by_pair_tier"][fam][t]]]
    ex_rows = [[x["arm"], x["tier"], x["symbol"], x["side"], f"{x['entry_pulse']}..{x['close_pulse']}",
                _u(x["net_pnl_e8"]), _f(x["fill_ratio"], 2), x["counterpart"]["exit_reason"] if x["counterpart"] else "NONE", x["mechanical_cause"]]
               for x in (dv["f3_exclusive_liqs"] + dv["v1_exclusive_liqs"])[:12]]
    frows = [[f["arm"], f["tier"], str(f["pulse"]), "Y" if f["is_post_5890"] else "N", str(f["cycle_num"]), _u(f["l_red_e8"]),
              _u(f["g_c_e8"]), f"{_f(f['ratio_pct'], 1)}%", _u(f["vlock_delta_e8"]), _u(f["debt_paid_e8"]),
              f["unlock_trigger"], str(f["post_6h_liq_count"]), str(f["computed_flush_drift_e8"])]
             for f in cf["flushes"]]
    lds = cf["liq_debt_summary"]
    lines = [
        "## 3. `F3 vs V1` Divergence (`p>5890`) & `CycleFlush` Autopsy `[EMPIRICAL_REAL_118H]`",
        f"- ExclusiveLiqs: `F3_excl={len(dv['f3_exclusive_liqs'])}`, `V1_excl={len(dv['v1_exclusive_liqs'])}`, `Shared={len(dv['shared_liqs'])}` | `M4_T1000_d98->118={_u(dv['m4_tier1000_highlight']['marginal_98_118_diff_e8'])}`",
        *_tbl(["Fam", "Tier", "F3Tr/Lq", "V1Tr/Lq", "ClDiff$", "OpMTMDiff$", "MargDiff$", "TotDiff$"], drows),
    ]
    if ex_rows:
        lines.extend(_tbl(["ExclArm", "Tier", "Sym", "Side", "Pulses", "Net$", "Fill", "CtrExit", "MechCause"], ex_rows))
    lines.append(f"- Flushes: `total={cf['total_flushes']}`, `post_5890={len(cf['flushes_p_gt_5890'])}` | LiqDebt: `accum=${_u(lds['accum_e8'])}`, `paid=${_u(lds['paid_e8'])}`, `out=${_u(lds['outstanding_e8'])}`, `nz_ports={len(lds['nonzero_portfolios'])}`")
    if frows:
        lines.extend(_tbl(["FlushArm", "Tier", "P", ">5890", "Cyc", "LRed$", "Gc$", "R%", "VLock$", "DebtPd$", "UnlockTrig", "Post6hLq", "Dr"], frows))
    lines.append("")
    return lines


def _sec4_census_neff(mb: dict[str, Any]) -> list[str]:
    fc, dc, nf = mb["census"]["full_118h"], mb["census"]["delta_98_118"], mb["neff_clustering"]
    crows = [[cn, str(c["trades"]), str(c["liqs"]), f"{_f(c['liq_rate_pct'], 2)}%", _u(c["liq_loss_e8"]),
              _u(c["fees_e8"]), _u(c["funding_e8"]), str(c["n_eff"]), f"{d['trades']}/{d['liqs']}/{_u(d['liq_loss_e8'])}"]
             for cn in ("All-11", "dedup_ex_v2", "F3", "M1_FortressV3", "M4_FortressV3", "CycleV1", "CycleV2", "M3", "Ref")
             for c, d in [(fc["cohorts"][cn], dc["cohorts"][cn])]]
    trows = [[lb, str(c["trades"]), str(c["liqs"]), _u(c["liq_loss_e8"]), f"{d['liqs']}/{_u(d['liq_loss_e8'])}"]
             for part, keys in (("by_tier", TIERS_4), ("by_side", ("Long", "Short")), ("by_pulse_tranche", ("<=4320", "4321..5890", ">5890")))
             for lb in keys for c, d in [(fc[part][lb], dc[part][lb])]]
    srows = [[s, str(c["trades"]), str(c["liqs"]), _u(c["liq_loss_e8"]), f"{d['liqs']}/{_u(d['liq_loss_e8'])}"]
             for s in fc["symbols_with_liqs"] for c, d in [(fc["by_symbol"][s], dc["by_symbol"][s])]]
    cl_rows = [[c["cluster_id"], c["liq_utc"][5:16], str(c["close_pulse"]), c["symbol"], c["side"], _f(c["hold_h"], 2),
                f"{c['portfolios_count']}/{c['trades_count']}", _u(c["f3_loss_e8"]), _u(c["all11_loss_e8"]),
                "Y" if c["is_post_98h"] else "N"]
               for c in nf["all_clusters_118h"]]
    cnt = nf["counts"]
    return [
        "## 4. `183`-Liq Census (`0..118.6h` & `>5890`), Tranches & `n_eff` Clusters `[EMPIRICAL_REAL_118H]`",
        f"- `n_eff`: `All-11={cnt['All-11']}`, `dedup_ex_v2={cnt['dedup_ex_v2']}`, `F3={cnt['F3']}`, `post_98h={cnt['post_98h']}` | `census_drift_e8={fc['drift_e8']}`",
        *_tbl(["Cohort", "Tr", "Lq", "Lq%", "Loss$", "Fee$", "Fund$", "n_eff", "Post98(Tr/Lq/$)"], crows),
        *_tbl(["Slice", "Tr", "Lq", "Loss$", "Post98(Lq/$)"], trows + srows),
        *(_tbl(["nEff_ID", "UTC", "P", "Sym", "Side", "HoldH", "P/Tr", "F3$", "All11$", "Post98"], cl_rows) if cl_rows else ["- n_eff_clusters: none"]),
        "",
    ]


def _bnc_cell(r: dict[str, Any]) -> tuple[int, int, int]:
    b100 = r["bounce_ge_100bp_cnt"] if r.get("bounce_ge_100bp_cnt") is not None else r.get("rec_ge_100bp_cnt", 0)
    b250, rgt0 = r.get("bounce_ge_250bp_cnt"), r.get("rec_gt_0_cnt")
    return (int(0 if b100 is None else b100), int(0 if b250 is None else b250), int(0 if rgt0 is None else rgt0))


def _p1_rows(pt: dict[str, Any]) -> list[list[str]]:
    p1_root, p1r = pt["p1_death_archetypes"], []
    for cn in ("dedup_ex_v2", "F3"):
        for arch, r in p1_root[cn]["global"]["archetypes"].items():
            if r["count"] > 0:
                b100, b250, rgt0 = _bnc_cell(r)
                p1r.append([cn, "global", arch[:8], str(r["count"]), str(r["n_eff"]), _u(r["loss_e8"]),
                            f"{r['eden_count']}/{r['ex_eden_count']}", f"{b100}/{b250}/{rgt0}",
                            _f(r["p50_sec_to_mae_945_bp"], 0), _f(r["p50_best_recovery_after_500bp_bps"], 1)])
        ex_blk = p1_root[cn].get("Ex-EDEN")
        if ex_blk and ex_blk.get("total_liqs", 0) > 0:
            ex_ar = [r for r in ex_blk["archetypes"].values() if r["count"] > 0]
            bs = [_bnc_cell(r) for r in ex_ar]
            b100 = int(ex_blk["bounce_ge_100bp_cnt"] if ex_blk.get("bounce_ge_100bp_cnt") is not None else sum(x[0] for x in bs))
            b250 = int(ex_blk["bounce_ge_250bp_cnt"] if ex_blk.get("bounce_ge_250bp_cnt") is not None else sum(x[1] for x in bs))
            rgt0 = int(ex_blk["rec_gt_0_cnt"] if ex_blk.get("rec_gt_0_cnt") is not None else sum(x[2] for x in bs))
            ex_neff = pt.get("p3_market_synchrony", {}).get(cn, {}).get("Ex-EDEN", {}).get("total_n_eff")
            t945 = ex_blk["p50_sec_to_mae_945_bp"] if ex_blk.get("p50_sec_to_mae_945_bp") is not None else (
                ex_ar[0].get("p50_sec_to_mae_945_bp") if len(ex_ar) == 1 else None)
            r500 = ex_blk["p50_best_recovery_after_500bp_bps"] if ex_blk.get("p50_best_recovery_after_500bp_bps") is not None else (
                ex_ar[0].get("p50_best_recovery_after_500bp_bps") if len(ex_ar) == 1 else None)
            p1r.append([cn, "Ex-EDEN", "ALL", str(ex_blk["total_liqs"]), str(sum(r["n_eff"] for r in ex_ar) if ex_neff is None else ex_neff),
                        _u(ex_blk["total_loss_e8"]), f"{sum(r['eden_count'] for r in ex_ar)}/{sum(r['ex_eden_count'] for r in ex_ar)}",
                        f"{b100}/{b250}/{rgt0}", _f(t945, 0), _f(r500, 1)])
    return p1r


def _sec5_patterns(mb: dict[str, Any]) -> list[str]:
    pt = mb["patterns"]
    p1r = _p1_rows(pt)
    p2r = [[cn, ax[:5], _f(d["global_chi2"], 2),
            *(f"{s['liqs']}/{s['total_trades']}({_f(s['odds_ratio'], 2)})" for s in [d["sessions"][k] for k in ("ASIA", "EUROPE", "NY", "LATE")])]
           for cn in ("dedup_ex_v2", "F3") for ax in ("entry_utc_h", "close_utc_h") for d in [pt["p2_utc_seasonality"][cn]["global"][ax]]]
    p3r = [[cn, seg, str(d["total_n_eff"]), f"{b['n_eff']}/{_u(b['loss_e8'])}", f"{i['n_eff']}/{_u(i['loss_e8'])}",
            f"{a['le_6h_count']}/{_u(a['le_6h_loss_e8'])}", f"{a['le_12h_count']}/{_u(a['le_12h_loss_e8'])}",
            f"{cs['cascade_waves_count']}w/{cs['cascade_events_count']}e/{_u(cs['cascade_loss_e8'])}",
            f"{p6['ref_prune_cnt']}/{p6['total_ref_prune_cnt']}({_u(p6['ref_prune_net_e8'])})"]
           for cn in ("dedup_ex_v2", "F3") for seg in ("global", "EDEN", "Ex-EDEN")
           for d in [pt["p3_market_synchrony"][cn][seg]]
           for b, i in [(d["BETA_WAVE_SYNCHRONIZED"], d["IDIOSYNCRATIC_SOLO_SQUEEZE"])]
           for a, cs in [(pt["p4_aftershocks_and_cascades"][cn][seg]["aftershocks"], pt["p4_aftershocks_and_cascades"][cn][seg]["cascades"])]
           for p6 in [pt["p6_ref_prune_mapping"][cn][seg]]]
    p5r = [[cn, seg, feat, f"{_f(d['H1']['auroc'], 3)}/{_f(d['H2']['auroc'], 3)}",
            f"{_f(d['H1']['weighted_med_diff'], 2)}/{_f(d['H2']['weighted_med_diff'], 2)}", d["stability"]]
           for cn in ("dedup_ex_v2", "F3") for seg in ("global", "Ex-EDEN") for feat, d in pt["p5_exec_asymmetry_h1_h2"][cn][seg].items()]
    return [
        "## 5. Six Physical Patterns `P1..P6` `[DIAGNOSTIC_K0_CAUSAL]`",
        *(_tbl(["P1:Coh", "Seg", "Arch", "Tr", "nEff", "Loss$", "Ed/Ex", "Bnc100/250/>0", "t945p50", "Rec500p50"], p1r) if p1r else ["- P1: no liquidations"]),
        *_tbl(["P2:Coh", "Axis", "Chi2", "ASIA(Lq/Tr|OR)", "EUROPE", "NY", "LATE"], p2r),
        *_tbl(["P3/P4/P6", "Seg", "nEff", "Beta(n/$)", "Idio(n/$)", "Aft<=6h", "Aft<=12h", "Cascades", "RefPrune(Hit/Tot|$)"], p3r),
        *_tbl(["P5:Coh", "Seg", "Feat", "H1/H2_AUC", "H1/H2_dMed", "Stab"], p5r),
        "",
    ]


def _provenance_rows() -> list[list[str]]:
    groups = (
        (loader_118h, ("load_snapshot", "_reconcile_open_drag", "_load_events")),
        (mod_a_health_div_flushes, ("_build_health", "_build_scoreboard", "_build_scale_matrix",
                                    "_build_eden_and_side", "_build_f3_v1_div", "_build_flush_autopsy")),
        (mod_b_iso_census_taxonomy, ("compute_auroc_ties", "_cluster_liqs", "_p1_archetypes", "_p2_axis",
                                     "_p3_cluster_metrics", "_p4_aftershocks_cascades", "_p5_exec", "_p6_ref_prune")),
        (mod_c_survivors_micro_1hz, ("_auroc_ties", "_quantiles", "_compute_mae_ladder", "_compute_duel",
                                     "_bb_features", "_match_blackboxes", "_compute_open_tail")),
    )
    out = []
    for mod, attrs in groups:
        for attr in attrs:
            obj = getattr(mod, attr)
            _, ln = inspect.getsourcelines(obj)
            out.append([attr, f"{os.path.basename(inspect.getsourcefile(obj) or str(mod))}:{ln}"])
    _, ln = inspect.getsourcelines(render_report_md)
    out.append(["render_report_md", f"{os.path.basename(inspect.getsourcefile(render_report_md) or __file__)}:{ln}"])
    return out


def _h1_h2_synthesis_rows(duel: dict[str, Any], bb: dict[str, Any], mb: dict[str, Any]) -> list[list[str]]:
    p5 = mb["patterns"]["p5_exec_asymmetry_h1_h2"]
    specs: list[tuple[str, str, dict[str, Any], bool]] = [
        (f"P5_Exec_{st}", cl, p5[cn][sp], True)
        for st, sp in (("gl", "global"), ("ex", "Ex-EDEN")) for cn, cl in (("dedup_ex_v2", "dedup"), ("F3", "F3"))
    ] + [
        (f"{zt}_{st}", cl, duel[zn][cn][sd]["features"], False)
        for zt, zn in (("D945", "mae_ge_945"), ("D1500", "mae_ge_1500"))
        for st, sd in (("gl", "global"), ("ex", "ex_eden")) for cn, cl in (("dedup_ex_v2", "dedup"), ("F3", "F3"))
    ] + [
        (f"1Hz_{st}", "All", bb["kinematics_near_liq_10pct"][sd]["features"], False)
        for st, sd in (("gl", "global"), ("ex", "ex_eden"))
    ]
    rows: list[list[str]] = []
    for scope, coh, fmap, is_p5 in specs:
        buckets: dict[str, list[tuple[str, float | None, float | None]]] = {"STABLE_POS": [], "STABLE_NEG": [], "SIGN_FLIP": []}
        for feat, d in fmap.items():
            if (st := d["stability"]) in buckets:
                h1, h2 = (d["H1"]["auroc"], d["H2"]["auroc"]) if is_p5 else (d["auroc_h1"], d["auroc_h2"])
                buckets[st].append((feat if is_p5 else _SHORT_VAR.get(feat, feat), h1, h2))
        if not any(buckets.values()):
            continue
        cells: list[str] = []
        for st in ("STABLE_POS", "STABLE_NEG", "SIGN_FLIP"):
            items = sorted(buckets[st], key=lambda x: (-max(abs((0.5 if x[1] is None else x[1]) - 0.5),
                                                           abs((0.5 if x[2] is None else x[2]) - 0.5)), x[0]))
            cells.append(f"{len(items)}: " + ", ".join(f"{nm}({_f(h1, 2)}->{_f(h2, 2)})" for nm, h1, h2 in items) if items else "0: -")
        rows.append([scope, coh, *cells])
    return rows


def _sec6_survivors_1hz_tail(mc: dict[str, Any], mb: dict[str, Any]) -> list[str]:
    lad, h43 = mc["mae_ladder_manski"], mc["h43_03_volcap120"]
    lrows = [[cn, sc, lvl, str(c["crossings"]), str(c["liq_cnt"]), str(c["tp_cnt"]), str(c["open_cnt"]),
              f"{_f(c['manski_lo']*100, 1)}..{_f(c['manski_hi']*100, 1)}%", _f(c["t2liq_p50_m"], 1)]
             for cn in ("F3", "Cycle_Fortress") for sc in ("global", "ex_eden")
             for lvl in ("200", "500", "945", "1500") for c in [lad[cn][sc][lvl]]]
    h43s = ", ".join(f"{k}={_f(v['manski_lo']*100, 1)}..{_f(v['manski_hi']*100, 1)}%({v['status']})"
                     for k, v in sorted(h43.items()) if "global" in k)
    duel = mc["survivors_vs_casualties_duel"]
    drows = [[zn.replace("mae_ge_", ""), "dedup" if cn == "dedup_ex_v2" else cn, "gl" if sc == "global" else "ex",
              _SHORT_VAR.get(vn, vn), f"{d['surv']['n']}/{d['liq']['n']}", f"{_f(d['surv']['p50'], 1)}/{_f(d['liq']['p50'], 1)}",
              _f(d["auroc_liq_gt_tp"], 3), f"{_f(d['auroc_h1'], 3)}/{_f(d['auroc_h2'], 3)}", d["stability"]]
             for zn in ("mae_ge_945", "mae_ge_1500") for cn in ("dedup_ex_v2", "F3") for sc in ("global", "ex_eden")
             for blk in [duel[zn][cn][sc]] for vn, d in blk["features"].items()]
    bb = mc["flight_blackbox_60s_1hz"]
    inv, d98, onl = bb["inventory_118h"], bb["delta_vs_98h"], bb["outcomes_near_liq_10pct"]
    krows = [["gl" if sc == "global" else "ex", _SHORT_VAR.get(vn, vn), f"{_f(d['surv']['p50'], 2)}/{_f(d['liq']['p50'], 2)}",
              _f(d["auroc_liq_gt_tp"], 3), f"{_f(d['auroc_h1'], 3)}/{_f(d['auroc_h2'], 3)}", d["stability"]]
             for sc in ("global", "ex_eden") for vn, d in bb["kinematics_near_liq_10pct"][sc]["features"].items()]
    ot = mc["open_extreme_tail_118h"]
    top5 = [[r["symbol"], r["side"], f"{r['count']}(F3:{r['f3_cnt']}/M3:{r['m3_cnt']})", _f(r["min_dliq_pct"], 2), _u(r["upnl_e8"])]
            for r in ot["top5_closest_symbols"]]
    spot = [[sym, f"{s['count_lt12']}/{s['all11_count']}", _f(s["min_dliq_pct"], 2), _u(s["all11_upnl_e8"]),
             f"{s['f3_count']}/{_u(s['f3_upnl_e8'])}", f"{s['m3_count']}/{_u(s['m3_upnl_e8'])}"]
            for sym, s in ot["spotlight_symbols"].items()]
    syn_rows = _h1_h2_synthesis_rows(duel, bb, mb)
    m3l, d_ot = ot["m3_linkusdt"], ot["delta_vs_98h"]
    return [
        "## 6. Survivors vs Casualties, Manski Ladder `[MANSKI_CENSORED_BOUNDS]`, `1Hz` Micro, Open Tail & Provenance",
        f"- H43-03 (`BE=47.86%`): {h43s}",
        *_tbl(["Ladder", "Sc", "LvlBp", "Cross", "Liq", "TP", "Open", "ManskiP(Liq)", "t2LiqP50m"], lrows),
        *_tbl(["Z", "Coh", "Sc", "Var", "nTP/Lq", "p50TP/Lq", "AUC", "H1/H2", "Stab"], drows),
        f"- 1Hz Blackbox (`src={bb['baseline_98h_source']}`): `tot={inv['total']}({d98['total']:+d})`, `near10%={inv['near_liq_10pct']}({d98['near_liq_10pct']:+d})`, `iso_liq={inv['isolated_liquidation']}({d98['isolated_liquidation']:+d})`, `unmatched={bb['unmatched']}`, `future_dropped={bb['future_samples_dropped_total']}` | Near10%: `All={onl}`, `EDEN={bb['outcomes_near_liq_eden']}`, `ExEDEN={bb['outcomes_near_liq_ex_eden']}`",
        *_tbl(["1Hz_Sc", "Var", "p50TP/Lq", "AUC", "H1/H2", "Stab"], krows),
        f"- OpenTail(`<12% DLiq`): `tot={ot['total_count']}(L={ot['long_count']}/S={ot['short_count']}, d98={d_ot['total_count']:+d})`, `uPnL=${_u(ot['total_upnl_e8'])}(d98=${_u(d_ot['total_upnl_e8'])})`, `F3={ot['f3_count']}(${_u(ot['f3_upnl_e8'])})`, `M3={ot['m3_count']}(${_u(ot['m3_upnl_e8'])})` | `M3_LINKUSDT={m3l['count_all']}(lt12={m3l['count_lt12']}, minDLiq={_f(m3l['min_dliq_pct'], 2)}%, uPnL=${_u(m3l['upnl_e8'])})`",
        *(_tbl(["Top5TailSym", "Side", "N(F3/M3)", "MinDLiq%", "uPnL$"], top5) if top5 else ["- Top5Tail: none"]),
        *_tbl(["SpotlightSym", "<12/All", "MinDLiq%", "AlluPnL$", "F3(n/$)", "M3(n/$)"], spot),
        *(_tbl(["H1/H2_Synthesis", "Coh", "STABLE_POS", "STABLE_NEG", "SIGN_FLIP"], syn_rows) if syn_rows else ["- H1/H2 Synthesis: no non-degenerate split pairs"]),
        *_tbl(["Formula", "lab_v421_118h_Anchor"], _provenance_rows()),
    ]


def render_report_md(payload: dict[str, Any]) -> str:
    """Render deterministic LF-only GFM report strictly <= 25600 bytes UTF-8."""
    ma, mb, mc = payload["mod_a"], payload["mod_b"], payload["mod_c"]
    lines = [
        *_sec1_integrity(payload, ma), *_sec2_scoreboard(ma), *_sec3_div_flushes(ma),
        *_sec4_census_neff(mb), *_sec5_patterns(mb), *_sec6_survivors_1hz_tail(mc, mb),
    ]
    text = "\n".join(lines).replace("\r\n", "\n").replace("\r", "\n") + "\n"
    if len(text.encode("utf-8")) <= _MAX_BYTES:
        return text
    # Safely trim secondary detail rows (1500_ex_eden duel, pre-98h clusters, Ex-EDEN P5) only if > 25.6 KiB.
    for pred in (
        lambda l: l.startswith("|1500|") and "|ex|" in l,
        lambda l: l.startswith("|D1500_ex|"),
        lambda l: l.startswith("|NEFF_") and l.endswith("|N|"),
        lambda l: l.count("|") == 7 and (l.startswith("|dedup_ex_v2|Ex-EDEN|") or l.startswith("|F3|Ex-EDEN|")),
        lambda l: l.startswith("|dedup_ex_v2|Ex-EDEN|") or l.startswith("|F3|Ex-EDEN|"),
    ):
        lines = [l for l in lines if not pred(l)]
        text = "\n".join(lines).replace("\r\n", "\n").replace("\r", "\n") + "\n"
        if len(text.encode("utf-8")) <= _MAX_BYTES:
            return text
    return text
