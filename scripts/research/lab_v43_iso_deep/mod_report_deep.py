"""AST code provenance builder and deterministic forensic Markdown report generator."""

import ast
import os
from typing import Any

from . import CANDIDATE_IDS, E8, K_BUDGET_TRACK_B, M_CUM_AFTER, M_CUM_BEFORE, M_CUM_MONDAY_PROJ, OOS_SPLIT_PULSE_TRACK_B
from .mod_accounting_stats import t_crit_holm

PROVENANCE_TARGETS = (
    ("V4.2.1 Vault Snapshot Loader", "loader_deep.py", "load_v421_snapshot"),
    ("Block 0 (96->98h) Delta", "loader_deep.py", "compute_block0_delta"),
    ("M1/M2 Entry Cooldown & Cap", "mod_m1_m2_entry.py", "evaluate_m1_m2"),
    ("Break-Even Liq Prob (BE)", "mod_m3_m4_intratrade.py", "break_even_prob_bps"),
    ("Intra-Trade Cut E8 Simulator", "mod_m3_m4_intratrade.py", "simulate_cut_e8"),
    ("M3/M4/M5 Intra-Trade Evaluator", "mod_m3_m4_intratrade.py", "evaluate_m3_m4"),
    ("Holm Critical z Bisection", "mod_accounting_stats.py", "t_crit_holm"),
    ("CycleFlush Route_Gc/LiqDebt E8", "mod_accounting_stats.py", "simulate_cycle_flush_e8"),
    ("Placebo 500x Stratified Perm", "mod_accounting_stats.py", "run_placebo_500x"),
    ("Candidate LOSO & G1-G7 Gates", "mod_accounting_stats.py", "aggregate_candidate"),
)


def build_provenance_table(pkg_dir: str) -> list[dict[str, Any]]:
    """Use ast.parse on Track B modules to locate exact file:line for key functions."""
    fn_lines: dict[str, dict[str, int]] = {}
    for fname in ("loader_deep.py", "mod_m1_m2_entry.py", "mod_m3_m4_intratrade.py", "mod_accounting_stats.py"):
        fpath = os.path.join(pkg_dir, fname)
        if not os.path.isfile(fpath):
            continue
        with open(fpath, "r", encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=fname)
        fn_lines[fname] = {
            n.name: n.lineno for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
    rows: list[dict[str, Any]] = []
    for label, fname, func in PROVENANCE_TARGETS:
        lineno = fn_lines.get(fname, {}).get(func)
        rows.append({
            "formula": label, "function": func, "file": fname, "line": lineno,
            "ref": f"{fname}:{lineno}" if lineno is not None else f"{fname}:MISSING",
        })
    return rows


def _usd(val: int | float | None, signed: bool = True) -> str:
    if val is None:
        return "N/A"
    v = float(val) / float(E8)
    return f"{v:+.2f}" if signed else f"{v:.2f}"


def _pct(val: float | str | None, d: int = 2) -> str:
    if val is None:
        return "N/A"
    return val if isinstance(val, str) else f"{float(val):.{d}f}%"


def _cands_ordered(payload: dict[str, Any]) -> list[dict[str, Any]]:
    raw = payload.get("candidates", ())
    if isinstance(raw, dict):
        by_id = raw
    else:
        by_id = {c.get("cand_id", ""): c for c in raw if isinstance(c, dict)}
    ordered = [by_id[cid] for cid in CANDIDATE_IDS if cid in by_id]
    for cid, c in by_id.items():
        if cid not in CANDIDATE_IDS:
            ordered.append(c)
    return ordered


def _sec_header(payload: dict[str, Any]) -> list[str]:
    run_id = payload.get("run_id", "V43_TRACK_B_ISO_DEEP")
    integ = payload.get("integrity") or {}
    drift = integ.get("max_abs_drift_e8", integ.get("drift", 0))
    gaps = integ.get("pulse_gaps", integ.get("gaps", 0))
    corrupt = integ.get("corrupt_jsonl_lines", integ.get("corrupt", 0))
    fdrop = integ.get("future_samples_dropped_total", integ.get("future_dropped", 0))
    nf = integ.get("non_finite_float_count", integ.get("non_finite", 0))
    p_cnt = integ.get("portfolios_count", 44)
    p_exp = integ.get("expected_portfolios", 44)
    tc_b, tc_a, tc_m = t_crit_holm(M_CUM_BEFORE), t_crit_holm(M_CUM_AFTER), t_crit_holm(M_CUM_MONDAY_PROJ)
    return [
        f"# VORTEX-ALFA-4.3 Track B Deep Report (`{run_id}`)",
        "",
        f"- Window: `98.17h` (`p=1..{OOS_SPLIT_PULSE_TRACK_B}`) | `K_budget={K_BUDGET_TRACK_B}` | `oos_split_pulse={OOS_SPLIT_PULSE_TRACK_B}`",
        f"- Multiple Testing: `M_cum_research={M_CUM_BEFORE}->{M_CUM_AFTER}` (`t_crit({M_CUM_BEFORE})={tc_b:.4f}`, `t_crit({M_CUM_AFTER})={tc_a:.4f}`, Monday proj `{M_CUM_MONDAY_PROJ} -> {tc_m:.4f}`)",
        f"- Integrity: `portfolios={p_cnt}/{p_exp}`, `drift={drift}`, `gaps={gaps}`, `corrupt={corrupt}`, `future_dropped={fdrop}`, `non_finite={nf}`",
        "- Tags: `[EMPIRICAL_REAL_98H]` `[COUNTERFACTUAL_E8_DIRECT]` `[BOUNDED_1M_PROXY_V41]` `[MANSKI_CENSORED_BOUNDS]` `[PLACEBO_500X]`",
        "",
    ]


def _sec1_block0(b0: dict[str, Any]) -> list[str]:
    p96, p98 = b0.get("pulses_96h", (0, 0)), b0.get("pulses_98h", (0, 0))
    lines = [
        f"## 1. Block 0: 96.13h -> 98.17h Delta (`K=0`) `[EMPIRICAL_REAL_98H]`",
        f"- Pulses: `96h={p96[0]}..{p96[1]}` -> `98h={p98[0]}..{p98[1]}` | `M3_zero_liqs_98h={b0.get('m3_zero_liqs_98h', 'N/A')}`",
        "",
        "| Cohort | 96h EqMTM($) | 98h EqMTM($) | dEqMTM($) | dRealized($) | duPnL($) | dTrades | dLiq(dNeff) | dFlush |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    cohorts = b0.get("cohorts") or {}
    for cn in ("All-11", "F3", "M3", "CycleV1", "CycleV2", "Ref", "Small", "Large"):
        if cn not in cohorts:
            continue
        c = cohorts[cn]
        s96, s98 = c.get("96h", {}), c.get("98h", {})
        lines.append(
            f"| `{cn}` | {_usd(s96.get('eq_mtm_e8', 0), False)} | {_usd(s98.get('eq_mtm_e8', 0), False)} "
            f"| {_usd(c.get('delta_eq_mtm_e8', 0))} | {_usd(c.get('delta_realized_e8', 0))} | {_usd(c.get('delta_upnl_e8', 0))} "
            f"| {int(c.get('delta_trades', 0)):+d} | {int(c.get('delta_liqs', 0)):+d}({int(c.get('delta_neff', 0)):+d}) | {int(c.get('delta_flushes', 0)):+d} |"
        )
    new_liqs, new_fl = b0.get("new_liqs") or [], b0.get("new_flushes") or []
    lines.append(f"\n- New Liquidations (`p>{p96[1]}`): **{len(new_liqs)}**; New CycleFlushes: **{len(new_fl)}**")
    for lq in new_liqs[:20]:
        lines.append(f"  - Liq: `{lq.get('arm')}/{lq.get('tier')}` `{lq.get('symbol')} {lq.get('side')}` `p={lq.get('close_pulse')}` `net=${_usd(lq.get('realized_net_e8', 0))}` `neff={lq.get('neff_cluster_id')}`")
    for fl in new_fl[:20]:
        lines.append(f"  - Flush: `{fl.get('arm')}/{fl.get('tier')}` `p={fl.get('pulse')}` `Gc=${_usd(fl.get('g_c_e8', 0), False)}` `Lred=${_usd(fl.get('l_red_e8', 0), False)}` `VLock+=${_usd(fl.get('vault_locked_delta_e8', 0), False)}` `drift={fl.get('drift_e8', 0)}`")
    crit = b0.get("critical_positions") or {}
    lines.extend(["", "| Critical Group | 96h Open | 98h Open | Fates (open/liq/tp/prune/flush/oth) | Min dLiq 96h->98h | 96h uPnL($) | 98h uPnL($) | 98h Real($) |",
                  "|---|---:|---:|---|---|---:|---:|---:|"])
    for key, label in (("AAVEUSDT_Short", "AAVEUSDT Short"), ("UNIUSDT_Short", "UNIUSDT Short"), ("M3_LINKUSDT_Short", "M3 LINKUSDT Short")):
        g = crit.get(key) or {}
        ft = g.get("fates") or {}
        fstr = f"{ft.get('still_open',0)}/{ft.get('liq',0)}/{ft.get('tp',0)}/{ft.get('prune',0)}/{ft.get('flush',0)}/{ft.get('other',0)}"
        dl96 = f"{g['min_dliq_pct_96h']:.2f}%" if g.get("min_dliq_pct_96h") is not None else "N/A"
        dl98 = f"{g['min_dliq_pct_98h']:.2f}%" if g.get("min_dliq_pct_98h") is not None else "N/A"
        lines.append(f"| `{label}` | {g.get('count_96h',0)} | {g.get('count_98h_open',0)} | `{fstr}` | `{dl96}->{dl98}` | {_usd(g.get('upnl_e8_96h',0))} | {_usd(g.get('upnl_e8_98h',0))} | {_usd(g.get('realized_net_98h_e8',0))} |")
    lines.append("")
    return lines


def _sec2_master(cands: list[dict[str, Any]]) -> list[str]:
    lines = [
        "## 2. Master 8-Candidate Evaluation (`F3` Primary + Cross-Cohort)",
        "Tags: `[COUNTERFACTUAL_E8_DIRECT]` `[MANSKI_CENSORED_BOUNDS]` `[BOUNDED_1M_PROXY_V41]` `[PLACEBO_500X]`",
        "",
        "| Cand | Act | Liq(Neff) | TPSac% | Base MTM($) | Manski [Pes,Opt]($) | Base Real($) | S25 MTM($) | S50 MTM($) | Ex-EDEN($) | LOSO Min($) (Sym) | H1/H2 | Placebo p(z) | V4.1 42h($) | Verdict |",
        "|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---|---|---|---|",
    ]
    for c in cands:
        f3, pl, v41 = c["f3"], c["placebo"], c["v41"]
        b, s25, s50 = f3["by_friction"]["Base"], f3["by_friction"]["Stress_25"], f3["by_friction"]["Stress_50"]
        manski = f"[{_usd(b['delta_mtm_pes_e8'])},{_usd(b['delta_mtm_opt_e8'])}]"
        loso = f"{_usd(f3['loso_min_e8'])}({f3['loso_worst_symbol']})"
        h12 = f"{_usd(f3['h1_e8'])}/{_usd(f3['h2_e8'])}({f3['h1_h2_class']})"
        pstr = f"{pl['p_placebo']:.4f}({pl['z_placebo']:+.2f})"
        vstr = _usd(v41["v41_delta_mtm_neu_e8"]) if v41.get("supports_v41") else "N/A_42H"
        lines.append(
            f"| `{c['cand_id']}` | {b['n_actions']} | {b['liqs_avoided']}({b['neff_avoided']}) | {_pct(b['tp_sac_pct'])} "
            f"| {_usd(b['delta_mtm_neu_e8'])} | `{manski}` | {_usd(b['delta_realized_e8'])} | {_usd(s25['delta_mtm_neu_e8'])} | {_usd(s50['delta_mtm_neu_e8'])} "
            f"| {_usd(f3['ex_eden_mtm_neu_e8'])} | `{loso}` | `{h12}` | `{pstr}` | `{vstr}` | `{c['verdict']}` |"
        )
    lines.extend(["", "### Cohort Comparison: `dedup_ex_v2` (5 arms) & `All_Cycle_Fortress` (8 arms)",
                  "| Cand | dedup Base MTM($) | dedup Real($) | dedup Liq | dedup TPSac% | dedup S25($) | AllCF Base MTM($) | AllCF Real($) | AllCF Liq | AllCF TPSac% | AllCF S25($) |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"])
    for c in cands:
        d, a = c["cohorts"]["dedup_ex_v2"], c["cohorts"]["all_cycle_fortress"]
        db, ds, ab, as2 = d["Base"], d["Stress_25"], a["Base"], a["Stress_25"]
        lines.append(
            f"| `{c['cand_id']}` | {_usd(db['delta_mtm_neu_e8'])} | {_usd(db['delta_realized_e8'])} | {db['liqs_avoided']} | {_pct(db['tp_sac_pct'])} | {_usd(ds['delta_mtm_neu_e8'])} "
            f"| {_usd(ab['delta_mtm_neu_e8'])} | {_usd(ab['delta_realized_e8'])} | {ab['liqs_avoided']} | {_pct(ab['tp_sac_pct'])} | {_usd(as2['delta_mtm_neu_e8'])} |"
        )
    lines.append("")
    return lines


def _sec3_diagnostics(cands: list[dict[str, Any]], be_table: dict[str, Any], emp_calib: dict[str, Any]) -> list[str]:
    lines = ["## 3. Mechanistic & Stress Diagnostics", "### 3.1 Break-Even Derivation (`BE_500`, `BE_945`)"]
    if emp_calib:
        lines.append(f"- F3 Calib: `mean_liq_loss={emp_calib.get('mean_liq_loss_bps',0):.1f}bps` (`n={emp_calib.get('n_liq',0)}`), `mean_tp_gain={emp_calib.get('mean_tp_gain_bps',0):.1f}bps` (`n={emp_calib.get('n_tp',0)}`)")
    lines.extend(["| Scenario | L500 Base | L500 S25 | L500 S50 | L945 Base | L945 S25 | L945 S50 |", "|---|---:|---:|---:|---:|---:|---:|"])
    for scen in ("theo_5x_1944_5", "theo_5x_2000_13", "empirical_f3", "prompt_ref"):
        if isinstance(sub := be_table.get(scen), dict):
            l5, l9 = sub.get("L500", {}), sub.get("L945", {})
            lines.append(f"| `{scen}` | {l5.get('Base',0)*100:.2f}% | {l5.get('Stress_25',0)*100:.2f}% | {l5.get('Stress_50',0)*100:.2f}% | {l9.get('Base',0)*100:.2f}% | {l9.get('Stress_25',0)*100:.2f}% | {l9.get('Stress_50',0)*100:.2f}% |")
    lines.extend(["", "| Cut Rule | Key | n_cuts | Saved Liqs | Emp P(Liq\\|trig) | BE_Base | Edge vs BE |", "|---|---|---:|---:|---:|---:|---:|"])
    for c in cands:
        be = c["break_even"]
        if be.get("applies"):
            p_emp, p_be = be.get("p_liq_cond_pct") or 0.0, be.get("be_base_pct")
            edge = f"{p_emp - p_be:+.2f}pp" if p_be is not None else "N/A"
            lines.append(f"| `{c['cand_id']}` | `{be['rule_key']}` | {be['n_cuts']} | {be['saved_liq_count']} | {p_emp:.2f}% | {_pct(p_be)} | `{edge}` |")

    lines.extend(["", "### 3.2 WITH vs WITHOUT 4h Cooldown & False Alarm Asymmetry (`Small` vs `Large`)",
                  "| Cand | F3 WithCD MTM($) | F3 NoCD MTM($) | All NoCD MTM($) | Small/Large MTM($) | Small FA($) / Saved($) | Large FA($) / Saved($) | Large Gap Before->After($) | FAA Ratio (Small/Large) |",
                  "|---|---:|---:|---:|---|---|---|---|---|"])
    for c in cands:
        f3, b = c["f3"], c["f3"]["by_friction"]["Base"]
        sm, lg = f3["small"], f3["large"]
        ncd_f3 = (c.get("no_cd_f3") or {}).get("Base")
        ncd_all = (c.get("extra_diagnostics") or {}).get("no_cd_ablation_summary", {}).get("Base")
        faa = c.get("false_alarm_asymmetry") or {}
        faa_str = f"{(faa.get('Small') or {}).get('ratio',0):.2f}/{(faa.get('Large') or {}).get('ratio',0):.2f}" if faa else "N/A"
        gap_str = f"{_usd(f3['large_scale_gap_before_e8'])}->{_usd(f3['large_scale_gap_after_e8'])}"
        sm_lg = f"{_usd(sm['delta_mtm_neu_e8'])}/{_usd(lg['delta_mtm_neu_e8'])}"
        lines.append(
            f"| `{c['cand_id']}` | {_usd(b['delta_mtm_neu_e8'])} | {_usd(ncd_f3['delta_mtm_neu_e8']) if ncd_f3 else 'N/A'} "
            f"| {_usd(ncd_all['delta_mtm_neu_e8']) if ncd_all else 'N/A'} | `{sm_lg}` | `{_usd(sm['fa_loss_e8'], False)}/{_usd(sm['saved_liq_e8'], False)}` "
            f"| `{_usd(lg['fa_loss_e8'], False)}/{_usd(lg['saved_liq_e8'], False)}` | `{gap_str}` | `{faa_str}` |"
        )

    by_id = {c["cand_id"]: c for c in cands}
    lines.extend(["", "### 3.3 Microstructure & CycleFlush Routing (`Route_Gc` vs `Route_LiqDebt`)"])
    if g945 := by_id.get("M3_SILENT_GRINDER_945"):
        ed = g945.get("extra_diagnostics") or {}
        fn, fe = (ed.get("f3_native") or {}).get("Base", {}), (ed.get("f3_tier_expanded") or {}).get("Base", {})
        lines.append(f"- `M3_SILENT_GRINDER_945`: `dedup_300s_gap={ed.get('dedup_300s_gap',300)}s`, `raw_bb={ed.get('raw_passing_blackboxes',0)}`, `clusters_300s={ed.get('triggers_within_300s_same_ass',0)}`, `uid_dups={ed.get('uid_deduped_matches',0)}` | `f3_native(n={fn.get('n_effects',0)}, MTM=${_usd(fn.get('delta_mtm_neu_e8',0))})` vs `f3_tier_expanded(n={fe.get('n_effects',0)}, MTM=${_usd(fe.get('delta_mtm_neu_e8',0))})`")
    if z48 := by_id.get("M4_VET_ZOMBIE_48H_945"):
        ed = z48.get("extra_diagnostics") or {}
        lines.append(f"- `M4_VET_ZOMBIE_48H_945`: `be_decay>=48h F3={ed.get('be_decay_ge48h_total',0)} (All={ed.get('be_decay_ge48h_total_all',0)})`, `amputated F3={ed.get('be_decay_ge48h_amputated',0)} (All={ed.get('be_decay_ge48h_amputated_all',0)})`, `proxy_1m_F3={z48['f3'].get('proxy_1m_count',0)}`")
    lines.extend(["", "| Cand | Base Elig/Gc/Lred/DebtAfter/VLock+ | Route_Gc Elig/Gc/Lred/DebtAfter/VLock+ | Route_LiqDebt Elig/Gc/Lred/DebtAfter/VLock+ | CF Drift |",
                  "|---|---|---|---|---:|"])
    for c in cands:
        cf = c["cycle_flush"]
        cols = [f"{cf[m]['eligible_count']}/{_usd(cf[m]['total_g_c_e8'],False)}/{_usd(cf[m]['total_l_red_e8'],False)}/{_usd(cf[m]['total_liq_debt_after_e8'],False)}/{_usd(cf[m]['total_vlock_delta_e8'],False)}"
                for m in ("Baseline", "Route_Gc", "Route_LiqDebt")]
        lines.append(f"| `{c['cand_id']}` | `{cols[0]}` | `{cols[1]}` | `{cols[2]}` | {cf['max_abs_drift_e8']} |")
    lines.append("")
    return lines


def _sec4_gates(cands: list[dict[str, Any]]) -> list[str]:
    lines = ["## 4. Gates `G1..G7`, Pre-Registration Act & `SCAR-LOCK`",
             "| Cand | G1 | G2 | G3 | G4 | G5 | G6 | G7 | Drift | Verdict | Notes |",
             "|---|---|---|---|---|---|---|---|---:|---|---|"]
    for c in cands:
        g = c["gates"]
        g7s = "N/A_42H" if not c["supports_v41"] else ("PASS" if g["G7"] else "FAIL")
        gs = ["PASS" if g[f"G{i}"] else "FAIL" for i in range(1, 7)] + [g7s]
        note = ("H1_NEG_WARN:" + ",".join(c["fail_reasons"])) if c["h1_neg_warn"] else (",".join(c["fail_reasons"]) or "ALL_PASS")
        lines.append(f"| `{c['cand_id']}` | {' | '.join(gs)} | {c['f3']['max_abs_drift_e8']} | `{c['verdict']}` | `{note}` |")

    prereg = [c for c in cands if c["verdict"] == "PASS_PREREG_TRACK_B_5890"]
    watch = [c for c in cands if c["verdict"] == "WATCH_CONDITIONAL"]
    lines.extend(["", f"### Pre-Registration Act (`PASS_PREREG_TRACK_B_5890`, `oos_split_pulse={OOS_SPLIT_PULSE_TRACK_B}`)"])
    if prereg:
        for c in prereg:
            lines.append(f"- `{c['cand_id']}`: `param_sha256={c['param_sha256']}`")
    else:
        lines.append("- Pre-registered (`PASS_PREREG_TRACK_B_5890`): **0**.")
    lines.extend(["", "### Conditional Watch (`WATCH_CONDITIONAL` — Not Pre-Registered)"])
    for c in watch:
        lines.append(f"- `{c['cand_id']}` (fails `{','.join(c['fail_reasons'])}`): `param_sha256={c['param_sha256']}`")
    if not watch:
        lines.append("- None.")
    lines.extend(["", "### `SCAR-LOCK` Registry", "| Cand | Failed Gates | Empirical Reason |", "|---|---|---|"])
    for c in cands:
        if c["verdict"] == "FALSADO_SCAR_LOCK":
            b, f3, pl = c["f3"]["by_friction"]["Base"], c["f3"], c["placebo"]
            lines.append(f"| `{c['cand_id']}` | `{','.join(c['fail_reasons'])}` | `MTM=${_usd(b['delta_mtm_neu_e8'])}, ExEDEN=${_usd(f3['ex_eden_mtm_neu_e8'])}, LOSO=${_usd(f3['loso_min_e8'])}, p={pl['p_placebo']:.4f}` |")
    lines.append("")
    return lines


def _sec5_provenance(prov: list[dict[str, Any]]) -> list[str]:
    lines = ["## 5. Code Provenance (`formula -> file:line`)", "| Formula | Function | File:Line |", "|---|---|---|"]
    for row in prov:
        lines.append(f"| {row['formula']} | `{row['function']}` | `{row['ref']}` |")
    lines.append("")
    return lines


def render_markdown_report(payload: dict[str, Any]) -> str:
    """Render deterministic, compact forensic Track B report <= 25,600 UTF-8 bytes."""
    cands = _cands_ordered(payload)
    prov = payload.get("provenance") or build_provenance_table(os.path.dirname(__file__))
    lines = (
        _sec_header(payload)
        + _sec1_block0(payload.get("block0") or {})
        + _sec2_master(cands)
        + _sec3_diagnostics(cands, payload.get("be_table") or {}, payload.get("emp_calib") or {})
        + _sec4_gates(cands)
        + _sec5_provenance(prov)
    )
    md = "\n".join(lines).replace("\r\n", "\n")
    size = len(md.encode("utf-8"))
    if size > 25_600:
        raise ValueError(f"Report byte size {size} exceeds 25,600-byte ceiling")
    return md
