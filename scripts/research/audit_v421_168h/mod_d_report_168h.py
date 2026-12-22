"""Module D: Compact Markdown Report Renderer (<= 36,864 UTF-8 bytes) for 168h EOF Audit."""
from __future__ import annotations

import math
from typing import Any

from . import TIERS_4, count_non_finite, e8_to_usd

MAX_REPORT_BYTES = 36864


def _f(val: Any) -> float:
    x = float(val)
    if not math.isfinite(x): raise ValueError(f"Non-finite float in report payload: {val!r}")
    return x


def _num(val: Any, dec: int = 2) -> str:
    if val is None: return "N/A"
    x = _f(val)
    return f"{(0.0 if abs(x) < 10 ** (-(dec + 2)) else x):.{dec}f}"


def _snum(val: Any, dec: int = 2) -> str:
    if val is None: return "N/A"
    x = _f(val)
    return f"{0.0:.{dec}f}" if abs(x) < 10 ** (-(dec + 2)) else f"{'+' if x > 0 else '-'}{abs(x):.{dec}f}"


def _e8(val_e8: Any, dec: int = 2, signed: bool = False) -> str:
    if val_e8 is None: return "N/A"
    x = float(int(val_e8)) / 100_000_000.0
    return _snum(x, dec) if signed else _num(x, dec)


def _pct(val: Any, dec: int = 2, signed: bool = False) -> str:
    return "N/A" if val is None else f"{(_snum(val, dec) if signed else _num(val, dec))}%"


def _tbl(hdrs: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(hdrs) + " |", "|" + "|".join(["---"] * len(hdrs)) + "|", *("| " + " | ".join(str(c) for c in r) + " |" for r in rows)]


def _sec_header(p: dict[str, Any]) -> list[str]:
    b, tags = p["epistemic_budget"], " ".join(p.get("epistemic_tags", ()))
    rows = [
        ["Live EOF (`M_cum_live`)", f"`{b['m_cum_live']}`", "0", f"`{_num(b['t_crit_live'], 4)}`", "Baseline live 168h"],
        ["Prev Research (`M_cum_prev`)", f"`{b['m_cum_research_prev']}`", "0", f"`{_num(b['t_crit_prev'], 4)}`", "Prior V4.3 pre-EOF budget"],
        ["+Track A Blind (`p=4321..10079`)", f"`{b['m_cum_after_1a']}`", f"`+{b['k_track_a']}`", f"`{_num(b['t_crit_after_1a'], 4)}`", "`CPE_L1_COLLAPSE`, `CPE_COMBO_L1_FLOW`"],
        ["+Track B Blind (`p>5890`)", f"`{b['m_cum_after_1b']}`", f"`+{b['k_track_b_blind']}`", f"`{_num(b['t_crit_after_1b'], 4)}`", "`M3_FAST_DROP_500_15M`"],
        ["Block 2 Forensics (`K=0`)", f"`{b['m_cum_after_1b']}`", f"`+{b['k_block2_diag']}`", f"`{_num(b['t_crit_after_1b'], 4)}`", "M3/M3_11, H43-09, NW-1h, sprExp, H43-03"],
        ["+Block 3 Cycles (`K=5`)", f"`{b['m_cum_research_post_eof']}`", f"`+{b['k_cycles']}`", f"`{_num(b['t_crit_post_eof'], 4)}`", "9 configs (5 `K=1` + 4 `K=0` diag)"],
    ]
    return [
        "# VORTEX-ALFA-4.2.1 168.00h EOF Forensic Master Audit", "",
        f"- **Schema / Tags**: `{p.get('schema_version', '')}` | {tags}",
        f"- **Invariants**: `max_abs_drift_e8={p['max_abs_drift_e8']}`, `non_finite={p.get('non_finite_float_count', 0)}`", "",
        "## Epistemic Budget (SCAR-LOCK `alpha=0.01`)", "",
        *_tbl(["Stage", "M_cum", "Delta_K", "t_crit", "Scope"], rows), "",
    ]


def _sec_block0(a: dict[str, Any]) -> list[str]:
    ig, fd, dk = a["integrity"], a["integrity"]["feeder"], a["integrity"]["disk"]
    near = fd["liqs_within_60s_of_reconnect"]
    i_rows = [
        ["`run_id` / Parity", f"`{ig['run_id']}` / `summary_parity={ig['summary_parity_ok']}`, `portfolios={ig['portfolios_reconciled']}`"],
        ["Conservation & EOS", f"`drift={ig['max_abs_drift_e8']}`, `eos_open={ig['eos_open_positions']}`, `eos_upnl={_e8(ig['eos_upnl_e8'])}`, `eos_trades={ig['eos_trades_count']}` (`pre_eos_open={ig['pre_eos_open_count']}`)"],
        ["Data Cleanliness", f"`corrupt={ig['corrupt_jsonl_lines']}`, `non_finite={ig['non_finite_float_count']}`, `mkt_gaps={ig['market_pulse_gaps']}`, `reg_gaps={ig['regime_pulse_gaps']}`, `future_bb_drop={ig['future_samples_dropped_total']}`"],
        ["Span & Disk", f"`pulses={ig['pulses_count']}` (`{ig['p_min']}..{ig['p_max']}`), `dur={_num(ig['duration_mkt_h'], 2)}h/{_num(ig['duration_eof_h'], 2)}h`, `disk={_num(dk['total_mib'], 2)} MiB ({_num(dk['total_gib'], 4)} GiB)`"],
        ["Feeder & Liqs", f"`reconnects={fd['reconnect_total']}` (`{fd['bybit_reconnects']}/{fd['binance_bbo_reconnects']}/{fd['binance_trade_reconnects']}`, `health={fd['health_pulses']}`), `liqs_pm60s={near['count']}/{ig['total_liqs']}` (`n_eff900={ig['neff_900_all11']}`, `n_eff1800={ig['neff_1800_all11']}`)"],
    ]
    sha_rows = [[f"`{k}`", f"`{v}`"] for k, v in sorted(ig.get("frozen_sha256", {}).items())]
    sb_rows = [[r["arm"], r["tier"], _e8(r["equity_mtm_e8"]), _pct(r["delta_pct"], 2, True), _e8(r["realized_net_e8"], 2, True),
                _e8(r["eos_mtm_pnl_e8"], 2, True), _e8(r["vault_locked_e8"]), f"{_e8(r['liq_debt_accum_e8'])}/{_e8(r['liq_debt_paid_e8'])}/{_e8(r['liq_debt_out_e8'])}",
                str(r["liqs"]), str(r["n_eff"]), str(r["flushes"]), str(r["trades"]), _pct(r["win_rate_pct"])] for r in a["scoreboard_44"]]
    c_rows = [[k, str(c["portfolios_count"]), _e8(c["w0_e8"], 0), _e8(c["equity_mtm_e8"]), _pct(c["delta_pct"], 2, True),
               _e8(c["realized_net_e8"], 2, True), _e8(c["eos_mtm_pnl_e8"], 2, True), _e8(c["vault_locked_e8"]),
               f"{_e8(c['liq_debt_accum_e8'])}/{_e8(c['liq_debt_paid_e8'])}/{_e8(c['liq_debt_out_e8'])}",
               f"{c['liqs']}({c['n_eff']})", str(c["flushes"]), str(c["trades"]), _pct(c["win_rate_pct"])] for k, c in a["cohort_totals"].items()]
    si_rows = [[arm, f"{_e8(sm['eq_e8'])} ({_pct(sm['delta_pct'], 2, True)}/{_snum(sm['vs_ref_pct'])}%)",
                f"{_e8(lg['eq_e8'])} ({_pct(lg['delta_pct'], 2, True)}/{_snum(lg['vs_ref_pct'])}%)",
                f"{_e8(al['eq_e8'])} ({_pct(al['delta_pct'], 2, True)}/{_e8(al['vs_ref_e8'], 2, True)})",
                f"{al['liqs']}/{al['flushes']}/{_e8(al['vault_locked_e8'])}"]
               for uname in ("M1", "M4", "M3") for u in (a["scale_inversion"][uname],)
               for arm in u["arms"] for sm, lg, al in ((u["by_arm"][arm]["Small"], u["by_arm"][arm]["Large"], u["by_arm"][arm]["All"]),)]
    ed_rows = [[c, f"{x['EDEN']['trades']}/{x['EDEN']['liqs']}/{x['EDEN']['eos']} ({_e8(x['EDEN']['net_e8'], 2, True)})",
                f"{x['Ex-EDEN']['trades']}/{x['Ex-EDEN']['liqs']}/{x['Ex-EDEN']['eos']} ({_e8(x['Ex-EDEN']['net_e8'], 2, True)})",
                _e8(x["total_net_e8"], 2, True), str(x["drift_e8"])] for c, x in a["splits"]["eden_vs_ex_eden"].items()]
    ls_rows = [[c, f"{x['Long']['trades']}/{x['Long']['liqs']}/{x['Long']['eos']} ({_e8(x['Long']['net_e8'], 2, True)})",
                f"{x['Short']['trades']}/{x['Short']['liqs']}/{x['Short']['eos']} ({_e8(x['Short']['net_e8'], 2, True)})",
                _e8(x["total_net_e8"], 2, True), str(x["drift_e8"])] for c, x in a["splits"]["long_vs_short"].items()]
    sp_rows = [[k, str(v["count"]), _snum(v["net_usd"]), str(v["liqs"]), str(v["eos"]),
                ", ".join(f"{er}:{d['count']}({_snum(e8_to_usd(d['net_e8']))})" for er, d in v["by_exit_reason"].items())] for k, v in a["spotlight"].items()]
    v_rows = [[fam, lbl, _e8(d["eq_v1_e8"]), _e8(d["eq_v2_e8"]), _e8(-d["diff_e8"], 2, True), f"{d['flushes_v1']}/{d['flushes_v2']}",
               f"{_e8(d['vl_v1_e8'])}/{_e8(d['vl_v2_e8'])}", f"{d['liqs_v1']}/{d['liqs_v2']}"]
              for fam in ("M1", "M3", "M4") for lbl in (*TIERS_4, "Total") for d in (a["v1_vs_v2_duel"][fam][lbl],)]
    ag = a["v1_vs_v2_duel"]["aggregate"]
    v_rows.append(["AGG", "All12", _e8(ag["eq_v1_e8"]), _e8(ag["eq_v2_e8"]), _e8(-ag["diff_e8"], 2, True), f"{ag['flushes_v1']}/{ag['flushes_v2']}", f"{_e8(ag['vl_v1_e8'])}/{_e8(ag['vl_v2_e8'])}", f"{ag['liqs_v1']}/{ag['liqs_v2']}"])
    return [
        "## Block 0: EOF Integrity & 44-Portfolio Scoreboard `[EMPIRICAL_REAL_168H]`", "",
        *_tbl(["Check", "Observed Value"], i_rows), "",
        "### Frozen Research Script SHA-256", "",
        *(_tbl(["Path", "SHA-256"], sha_rows) if sha_rows else ["_No frozen scripts indexed._"]), "",
        "### 44-Portfolio EOF Scoreboard ($)", "",
        *_tbl(["Arm", "Tier", "Eq_MTM", "Delta%", "RealNet", "EOS_PnL", "VL", "Debt(A/P/O)", "Liqs", "n_eff", "Fl", "Tr", "WR%"], sb_rows), "",
        "### Cohort Totals ($)", "",
        *_tbl(["Cohort", "n", "W0", "Eq_MTM", "Delta%", "RealNet", "EOS_PnL", "VL", "Debt(A/P/O)", "Liq(n_eff)", "Fl", "Tr", "WR%"], c_rows), "",
        "### Scale Inversion (`Small8` vs `Large8` & Ref vs Cycle/F3, $)", "",
        *_tbl(["Arm", "Small Eq (Δ%/vsRef)", "Large Eq (Δ%/vsRef)", "All Eq (Δ%/vsRef$)", "Liqs/Fl/VL$"], si_rows), "",
        "### Splits (`EDEN vs Ex-EDEN` & `Long vs Short`, `drift=0`, $)", "",
        *_tbl(["Cohort", "EDEN (Tr/L/EOS Net)", "Ex-EDEN (Tr/L/EOS Net)", "TotalNet", "Drift"], ed_rows), "",
        *_tbl(["Cohort", "Long (Tr/L/EOS Net)", "Short (Tr/L/EOS Net)", "TotalNet", "Drift"], ls_rows), "",
        "### Spotlight & V1 vs V2 Duel ($)", "",
        *_tbl(["Spotlight", "Tr", "Net($)", "Liqs", "EOS", "Exit Reasons"], sp_rows), "",
        *_tbl(["Fam", "Tier", "EqV1($)", "EqV2($)", "V2-V1($)", "Fl1/2", "VL1/VL2($)", "L1/2"], v_rows), "",
    ]


def _sec_block1(b: dict[str, Any]) -> list[str]:
    ta = b["track_a_blind_summary"]
    lines = ["## Block 1: Track A Blind (`K=2`), Track B (`K=1`) & Watch (`K=0`)", "", "### Track A Blind OOS (`p=4321..10079`, `K=2`)"]
    if not ta.get("available"):
        lines.extend(["", f"- `available=False`, `verdict={ta.get('verdict')}`, `k_track_a={ta.get('k_track_a_frozen')}`", ""])
    else:
        ta_rows = [[f"`{cid}`", f"{r['triggered']} ({r['liq']}/{r['tp']}/{r['other']}/{r['open']})",
                    f"{_pct(r['p_liq_resolved_pct'])} (>{_num(r['be_945_pct'])}%={r['beats_be_47_86']})",
                    f"{_snum(r['f3_realized_delta_usd'])} / {_snum(r['f3_mtm_delta_usd'])} / {_snum(r['f3_mtm_delta_pes_usd'])}",
                    f"{_snum(ts.get('taker_0'))}/{_snum(ts.get('taker_5'))}/{_snum(ts.get('taker_10'))}",
                    _snum(r["f3_ex_eden_mtm_usd"]), f"{_snum(r['loso_min_mtm_usd'])} ({r['loso_worst_fold']})",
                    _pct(r["f3_tp_sac_pct"], 4), r["verdict"]]
                   for cid, r in ta["rules"].items() for ts in (r.get("taker_sensitivity") or {},)]
        lines.extend(["", f"- **Overall Track A**: `{ta['verdict']}` (`k_track_a_frozen={ta['k_track_a_frozen']}`, runner `k_prereg_v2={ta['k_prereg_v2_runner']}`: {ta['k_prereg_artifact_note']})", "",
                      *_tbl(["Rule", "Trig(L/TP/O/Op)", "P(Liq|res) vs 47.86%", "F3 Real/MTM/Pes($)", "Taker0/5/10($)", "Ex-EDEN($)", "LOSO_min($)", "TP_Sac%", "Verdict"], ta_rows), ""])
    tb, wt = b["track_b_fast_drop_500_15m"], b["watch_conditional_k0"]
    em_rows, f3_rows, cv_rows, sg_rows, cd_rows = [], [], [], [], []
    for wlbl, wk in ((f"Blind(p>{tb['split_pulse']})", "blind_gt_5890"), ("Full(168h)", "full_168h")):
        w = tb[wk]
        for mode, frs in (("Taker_Pure", ("Base", "Stress_25", "Stress_50")), ("MakerFirst15s_Taker", ("Base", "Stress_25", "Stress_50")), ("Maker_100pct", ("Base",))):
            for fn in frs:
                mobj = w["execution_modes"][mode] if mode == "Maker_100pct" else w["execution_modes"][mode][fn]
                em_rows.append([wlbl, f"{mode}{'[PROXY]' if '15s' in mode else ''}", fn, *[f"{mobj[c]['n_cuts']}/{mobj[c]['liqs_avoided']}/{_e8(mobj[c]['delta_mtm_e8'], 2, True)}/{_pct(mobj[c]['p_liq_cond_pct'])}" for c in ("F3", "dedup_ex_v2", "all_cf")]])
        fp, pl = w["f3_primary"], w["placebo_500x"]
        f3_rows.append([wlbl, f"{_pct(fp['p_liq_cond_pct'])} (BE {_num(fp['be_base_pct'])}/{_num(fp['be_stress25_1944_pct'])}%)",
                        f"{_e8(fp['ex_eden_mtm_e8'], 2, True)} (Mk15s {_e8(w['maker_first_15s_f3_ex_eden_e8'], 2, True)})",
                        f"{_e8(fp['loso_min_e8'], 2, True)} ({fp['loso_worst_sym']})", f"{_pct(fp['tp_sac_pct'], 3)}/{_pct(fp['ex_eden_tp_sac_pct'], 3)}",
                        f"{_e8(fp['h1_e8'], 2, True)}/{_e8(fp['h2_e8'], 2, True)}", f"p={_num(pl['p_placebo'], 4)} z={_num(pl['z_placebo'], 2)} ({pl['ge_count']}/500)", w["verdict"]])
        for mname in ("Baseline", "Route_LiqDebt"):
            cv = w["cycle_flush_carveout"][mname]
            cv_rows.append([wlbl, mname, str(cv["eligible_count"]), _e8(cv["total_g_c_e8"]), _e8(cv["total_debt_before_e8"]),
                            _e8(cv["total_debt_paid_e8"]), _e8(cv["total_debt_after_e8"]), _e8(cv["total_vlock_delta_e8"]), _e8(cv["total_retain_e8"]), str(cv["max_abs_drift_e8"])])
        sg, m1 = wt[wk]["M3_SILENT_GRINDER_945"], wt[wk]["M1_CD_4H"]
        for ck in ("f3_native", "f3_tier_expanded", "dedup_ex_v2_native", "all_cf_native"):
            sb, s25, s50 = sg[ck]["Base"], sg[ck]["Stress_25"], sg[ck]["Stress_50"]
            sg_rows.append([wlbl, ck, str(sb["n_cuts"]), str(sb["liqs_avoided"]), f"{_e8(sb['delta_mtm_e8'], 2, True)} / {_e8(s25['delta_mtm_e8'], 2, True)} / {_e8(s50['delta_mtm_e8'], 2, True)}", _pct(sb["tp_sac_pct"], 3)])
        for ck in ("F3", "dedup_ex_v2", "all_cf"):
            mc = m1[ck]
            cd_rows.append([wlbl, ck, str(mc["n_vetoes"]), str(mc["liqs_avoided"]), _e8(mc["delta_mtm_e8"], 2, True), _e8(mc.get("ex_eden_mtm_e8"), 2, True) if ck == "F3" else "N/A", _pct(mc["tp_sac_pct"], 3)])
    lines.extend([
        "### Track B `M3_FAST_DROP_500_15M` (`K_blind=1`, `[BOUNDED_OHLC_1M_PROXY]`)", "",
        *_tbl(["Win", "Mode", "Fric", "F3 (Cuts/Liq/dMTM$/PLiq%)", "dedup_ex_v2", "all_cf"], em_rows), "",
        *_tbl(["Win", "P(Liq|trig) vs BE", "Ex-EDEN($)", "LOSO_min($)", "TP_Sac(G/ExE)", "H1/H2($)", "Placebo 500x", "Verdict"], f3_rows), "",
        *_tbl(["Win", "CarveOut Mode", "Elig", "G_c($)", "Debt0($)", "Paid($)", "Debt1($)", "dVL($)", "Ret($)", "Drift"], cv_rows), "",
        "### `WATCH_CONDITIONAL` (`K=0`)", "",
        *_tbl(["Win", "SilentGrinder945 Cohort", "Cuts", "Liqs", "dMTM Base/S25/S50($)", "TP_Sac%"], sg_rows), "",
        *_tbl(["Win", "M1_CD_4H Cohort", "Vetoes", "Liqs", "dMTM($)", "Ex-EDEN($)", "TP_Sac%"], cd_rows), "",
    ])
    return lines


def _sec_block2(a: dict[str, Any], b: dict[str, Any]) -> list[str]:
    au = a["m3_autopsy"]
    sym_rows = [[s, *(f"{d[ar]['count']}/{d[ar]['liqs']}/{d[ar]['eos_cnt']} ({_e8(d[ar]['net_e8'], 2, True)})" for ar in ("M3_CycleV1", "M3_CycleV2", "M3_Ref"))]
                for s in au["sorted_symbols"] for d in (au["by_symbol"][s],)]
    m311 = au["m3_11"]
    m311_rows = [[t, str(d["trades"]), str(d["liqs"]), str(d["eos_cnt"]), _snum(d["net_usd"]), _pct(d["delta_pct"], 2, True)] for t in TIERS_4 for d in (m311["by_tier"][t],)]
    m311_rows.append(["TOTAL", str(m311["trades"]), str(m311["liqs"]), str(m311["eos_cnt"]), _snum(m311["net_usd"]), _pct(m311["delta_pct"], 2, True)])
    loso_str = ", ".join(f"{s}:{_snum(d['remaining_net_usd'])}" for s, d in sorted(m311["loso"]["loso_by_symbol"].items()))
    l5 = a["h43_09_l5_proxy"]
    l5_rows = [[k, str(r["baseline_trades"]), _snum(r["baseline_net_usd"]), f"{r['lt_1s_excluded_cnt']} ({_e8(r['lt_1s_excluded_net_e8'], 2, True)})",
                f"{r['ex_1s_trades']} ({_snum(r['ex_1s_net_usd'])})", f"{_snum(r['cap_100pct_usd'])} ({r['cap_100pct_clipped_cnt']})",
                f"{_snum(r['cap_20pct_usd'])} ({r['cap_20pct_clipped_cnt']})"] for k in ("M3", "M3_11", "M4_F3", "M4_V1", "M1_F3") for r in (l5[k],)]
    nw = a["newey_west_1h"]
    nw_rows = [[k, str(r["n_hours"]), _snum(r.get("cum_net_usd")), _pct(r.get("cum_return_pct"), 2, True), _num(r.get("ann_sharpe")), _num(r.get("t_ols"), 4),
                f"{_num(r.get('t_nw_lag3'), 4)}/{_num(r.get('t_nw_lag6'), 4)}/{_num(r.get('t_nw_lag12'), 4)}",
                f"[{_num(bb['ci95_cum_168h_pct'][0])}%,{_num(bb['ci95_cum_168h_pct'][1])}%] P>0={_num(bb['prob_gt_0'], 3)}" if (bb := r.get("block_bootstrap_4h")) else "N/A"]
               for k in ("M3_CycleV1", "M3_11", "M3_Ref", "M3_V1_minus_M3_Ref") for r in (nw[k],)]
    vc = a["m3_t2k_volcap_anomaly"]
    j_str = "; ".join(f"{j['arm']}|{j['tier']}@p{j['pulse']}:{j['prev_vc']}->{j['new_vc']}(z={j['zombies']})" for j in vc["volcap_jumps"]) or "none"
    je_str = ", ".join(f"{k}:{v['shield_vol_cap']}/{v['slot_veto_signal']}" for k, v in vc.get("jump_event_counts", {}).items()) or "none"
    ms_str = ", ".join(f"{k}={_num(v['max_sigma_60s_bps'])}({v['symbol']})" for k, v in vc["max_sigma_60s_bps"].items())
    op_str = ", ".join(f"{t}:{len(v)}" for t, v in vc["m3_cycle_v1_open_at_7966"].items())
    sp = b["sprexp_polarity_audit_1hz"]
    sp_rows = [[tk, sc, f"{d['n_total']}({d['n_liq']}/{d['n_tp']})", _num(d["pearson_v4_vs_v5"], 4), _num(ft["sprExp_v4"]["auroc"], 4),
                _num(ft["sprExp_v5_ratio"]["auroc"], 4), _num(ft["imbAdv_mean"]["auroc"], 4), _num(ft["imbAdv_p90"]["auroc"], 4), _num(ft["basisAdv"]["auroc"], 4)]
               for tk in ("near_liq_10pct", "all_triggers") for sc in ("global", "ex_eden", "h1_le_5040", "h2_gt_5040")
               for d in (sp[tk][sc],) for ft in (d["features"],)]
    g_nl = sp["near_liq_10pct"]["global"]["features"]
    h3 = b["h43_03_volcap120_945"]
    h3_rows = [[c, sc, str(d["crossings"]), f"{d['liq_cnt']}/{d['tp_cnt']}/{d['flush_cnt']}/{d['eos_cnt']}(<10:{d['eos_dliq_lt10_cnt']})",
                _pct(d["p_liq_pct"]), f"[{_num(d['manski_bounds_with_eos'][0])}%,{_num(d['manski_bounds_with_eos'][1])}%]", d["verdict"]]
               for c in ("F3", "Cycle_Fortress") for sc in ("global", "ex_eden") for d in (h3[c][sc],)]
    return [
        "## Block 2: M3/M3_11 Autopsy, H43-09 L5, NW-1h, VolCap, sprExp & H43-03", "",
        f"### M3 12-Symbol Attribution & M3_11 Ex-PENDLE (`LOSO_min=${_snum(m311['loso_min_usd'])} ex-{m311['loso_worst_symbol']}`)", "",
        *_tbl(["Symbol", "M3_CycleV1 (Tr/L/EOS Net$)", "M3_CycleV2", "M3_Ref"], sym_rows), "",
        *_tbl(["M3_11 Tier", "Tr", "Liqs", "EOS", "Net($)", "Delta%"], m311_rows), "",
        f"- **M3_11 11-Coin LOSO ($)**: `{loso_str}`", "",
        f"### H43-09 L5 Realism `{l5['epistemic_tag']}` ($)", "",
        *_tbl(["Slice", "BaseTr", "BaseNet($)", "<1s Excl", "Ex-1s Tr(Net$)", "Cap100%(Clip)", "Cap20%(Clip)"], l5_rows), "",
        f"- **M1_F3 5xL1 Fallback**: `ex1s_5xL1_100%={_snum(l5['M1_F3']['ex_1s_l5_with_m1_l1_5x_usd'])}`, `20%={_e8(l5['M1_F3']['ex_1s_l5_with_m1_l1_5x_20pct_e8'], 2, True)}`", "",
        "### Newey-West HAC 1h (`lag=3/6/12`) & 4h Block Bootstrap (`t_crit_329=4.1705`)", "",
        *_tbl(["Series", "H", "Net($)", "Ret%", "Sharpe", "t_OLS", "t_NW (3/6/12)", "4h Boot CI95"], nw_rows), "",
        "### `M3 Tier2000 VolCap=0` Anomaly", "",
        f"- **Jumps**: `{j_str}` | **Events(vc/slot)**: `{je_str}` | **Peak sigma_60s**: `{ms_str}` | **Open@7966**: `{op_str}`",
        f"- **Proof**: {vc['explanation']}", "",
        "### Pedido #8 `sprExp` Polarity & 1Hz Audit", "",
        f"- **Matched**: `{sp['matched_total']}/{sp['total_blackboxes']}` (`unmatched={sp['unmatched']}`, `future_dropped={sp['future_samples_dropped']}`); **V4**: `2*floor(mid*spr/20000)/1e8` last10/first10 vs **V5**: `spread_bps` last10/first10. Global `near_liq_10pct` P50 (Liq vs TP): V4 `{_num(g_nl['sprExp_v4']['liq_p50'], 4)}` vs `{_num(g_nl['sprExp_v4']['tp_p50'], 4)}`, V5 `{_num(g_nl['sprExp_v5_ratio']['liq_p50'], 4)}` vs `{_num(g_nl['sprExp_v5_ratio']['tp_p50'], 4)}`.", "",
        *_tbl(["Trigger", "Scope", "n(Liq/TP)", "r(V4,V5)", "AUROC V4", "AUROC V5", "imbMean", "imbP90", "basisAdv"], sp_rows), "",
        "### H43-03 (`-945 bps`, BE `47.86%`) Resolution", "",
        *_tbl(["Cohort", "Scope", "Cross", "L/TP/Fl/EOS(<10%DLiq)", "P(Liq)%", "Manski Bounds", "Verdict"], h3_rows), "",
    ]


def _sec_block3(c: dict[str, Any]) -> list[str]:
    cal = c["calibration_vs_live"]
    cal_rows = [[r["arm"], r["tier"], _e8(r["obs_eq_mtm_e8"]), _e8(r["sim_eq_mtm_e8"]), _e8(r["eq_diff_e8"], 2, True), f"{r['obs_liqs']}/{r['sim_liqs']}", f"{r['obs_flushes']}/{r['sim_flushes']}"] for r in cal["rows"]]
    cal_rows.append(["TOTAL", "All20", "-", "-", _snum(cal["total"]["eq_diff_usd"]), str(cal["total"]["liq_diff"]), str(cal["total"]["flush_diff"])])
    c_rows, arm_rows = [], []
    for d in (*c["candidates"].values(), c["m3_negative_diag"]):
        pl, ba = d["placebo_500x"], d["by_arm"]
        lbl = f"{d['name']} {d['diag_tag']}" if d["k_budget"] == 0 and d["name"] != "BASE_V2_35" else d["name"]
        c_rows.append([lbl, str(d["k_budget"]), f"{_e8(d['delta_e_mtm_base_e8'], 2, True)}/{_e8(d['delta_e_mtm_stress25_e8'], 2, True)}",
                       _e8(d["delta_rnet_base_e8"], 2, True), str(d["delta_liqs"]), str(d["delta_flushes"]), f"{d['amputated_be_tp']}({_num(d['bps_ceded'], 1)})",
                       _e8(d["ex_eden_base_e8"], 2, True), _e8(d["ex_thin5_base_e8"], 2, True), f"{_e8(d['loso_min_base_e8'], 2, True)}({d['worst_sym']})",
                       f"{_e8(d['small_base_e8'], 2, True)}/{_e8(d['large_base_e8'], 2, True)}", f"{_num(pl['p_placebo'], 4)}/{_num(pl['z_placebo'], 2)}", d["verdict"]])
        arm_rows.append([d["name"], *(_e8(ba[ak]["delta_e_mtm_base_e8"], 2, True) if ak in ba else "-" for ak in ("M3_CycleV1", "M3_11", "M4_CycleV2", "M4_FortressV3", "M1_CycleV2", "M1_FortressV3"))])
    p2, p3 = c["candidates"]["CE_P1_P2_MAKER100"]["p2_details"], c["candidates"]["CE_P1_P2_P3_WHALE"]["p3_details"]
    p2f, p2a, ds_st = p2["filled_orig_fate"], p2["armed_orig_fate"], c["candidates"]["DESTRABADOR_1A1_48H_STRICT"]["rule_stats"]
    dc_st = c["candidates"]["DESTRABADOR_1A1_48H_CARVEOUT"]["rule_stats"]
    return [
        f"## Block 3: Cycle & Escape Duel (`K_cycles={c['k_cycles_used']}`, `m_cum={c['m_cum_post_eof']}`, `drift={c['max_abs_drift_e8']}`)", "",
        "### Calibration (`BASE_V2_35` vs Live EOF `20` Portfolios, $)", "",
        *_tbl(["Arm", "Tier", "ObsEq($)", "SimEq($)", "Diff($)", "Liq(O/S)", "Fl(O/S)"], cal_rows), "",
        "### 9-Config Cycle & Escape Duel + M3 Negative Diag ($)", "",
        *_tbl(["Config", "K", "dMTM Base/S25", "dRNet", "dLiq", "dFl", "AmpTP(bps)", "Ex-EDEN", "Ex-THIN5", "LOSO_min", "Sm/Lg", "Plac p/z", "Verdict"], c_rows), "",
        f"- **P2 Maker-100 (`CE_P1_P2_MAKER100`)**: `armed={p2['n_armed']}` (orig `liq={_pct(p2a['liq_pct'])}`, `be_tp={_pct(p2a['be_tp_pct'])}`, `fl_eos={_pct(p2a['flush_eos_pct'])}`), `filled={p2['n_filled_at_m100']}` (orig `liq={_pct(p2f['liq_pct'])}`, `be_tp={_pct(p2f['be_tp_pct'])}`, `fl_eos={_pct(p2f['flush_eos_pct'])}`).",
        f"- **P3 Whale (`CE_P1_P2_P3_WHALE`)**: `partial_flushes={p3['partial_flushes']}`, `reds_closed={p3['reds_closed']}`, `warm_spared={p3['warm_spared']}`, spared `{p3['spared_outcomes']}`.",
        f"- **Destrabador**: Strict `cuts={ds_st['destr_cuts']}`/`cd4h={ds_st['vetoes_cd4h']}` (M3 neg diag `dMTM=${_e8(c['m3_negative_diag']['delta_e_mtm_base_e8'], 2, True)}`), CarveOut `cuts={dc_st['destr_cuts']}`/`cd4h={dc_st['vetoes_cd4h']}`.", "",
        "### Block 3 Per-Arm `Delta_E_MTM Base` ($)", "",
        *_tbl(["Config", "M3_CycleV1", "M3_11", "M4_CycleV2", "M4_FortressV3", "M1_CycleV2", "M1_FortressV3"], arm_rows), "",
    ]


def _sec_dictamen(d: dict[str, Any]) -> list[str]:
    h9, cy, df, mx = d["h43_09"], d["cycle_verdict"], d["defense_1b"], d["v43_matrix_recommendation"]
    rows = [
        ["H43-09 (L5 + Stat)", f"`{h9['verdict']}`", f"M3_11 `{h9['m3_11_l5_realism']}` (`${_snum(h9['m3_11_cap20_usd'])}`, `clip={h9['m3_11_clipped_20pct']}`), `t_NW6={_num(h9['m3_11_t_nw_lag6'], 4)}`, thin fail=`{h9['thin_universes_failed']}` (`M4_F3=${_snum(h9['m4_f3_cap100_usd'])}`, `M1_5xL1=${_snum(h9['m1_f3_m1_5xl1_usd'])}`)"],
        ["Cycle V1 vs V2 + Blk 3", f"`{cy['winner_cycle']}` / `{cy['keep_baseline']}`", f"V2-V1 M1/M3/M4: `{_snum(cy['m1_v2_minus_v1_usd'])}` / `{_snum(cy['m3_v2_minus_v1_usd'])}` / `{_snum(cy['m4_v2_minus_v1_usd'])}`; passing=`{cy['block3_passing_upgrades']}`; rejected=`{len(cy['rejected_k5'])}`"],
        ["Defense 1B", f"`{df['verdict']}`", f"TrackA=`{df['track_a_verdict']}`, TrackB=`{df['track_b_verdict']}`, Watch K=0=`{df['watch_conditional_k0']}`"],
        ["V4.3 Matrix", f"`{mx['primary_decision']}`", f"Keep `{mx['recommended_matrix']}`; retire `{mx['retired_arms']}`"],
    ]
    return ["## Dictamen Final Integrado Fase 4.3-C", "", *_tbl(["Dimension", "Binary Verdict", "Quantitative Grounding"], rows), "", f"- **Rationale**: {mx['rationale']}"]


def render_master_report_md(payload: dict[str, Any]) -> str:
    """Render compact 168h EOF forensic master report strictly <= 36,864 UTF-8 bytes."""
    if (nf := count_non_finite(payload)) != 0: raise ValueError(f"Non-finite floats in payload: {nf}")
    lines = [*_sec_header(payload), *_sec_block0(payload["mod_a"]), *_sec_block1(payload["mod_b"]), *_sec_block2(payload["mod_a"], payload["mod_b"]), *_sec_block3(payload["mod_c"]), *_sec_dictamen(payload["dictamen_fase_43c"])]
    md = ("\n".join(lines).rstrip("\n") + "\n").replace("\r\n", "\n").replace("\r", "\n")
    b_len = len(md.encode("utf-8"))
    if b_len > MAX_REPORT_BYTES: raise ValueError(f"Rendered report exceeds MAX_REPORT_BYTES ({b_len} > {MAX_REPORT_BYTES})")
    return md
