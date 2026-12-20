"""Deterministic Markdown report generator and formula-line auditor for LAB-FUT-01."""
from __future__ import annotations

import inspect
from pathlib import Path
from typing import Any

from . import (
    BANDS_BPS, K_FUT01, M_CUM_AFTER, M_CUM_BEFORE,
    M_CUM_V5, PRE_V5_MAX_PULSE, SCALE, SURGICAL_POLICIES,
)

_BLOCK_A_ORDER: tuple[tuple[str, str], ...] = (
    ("V5_62H_EXP05", "V5_62H_EXP05 [EMPIRICAL_REAL_V5_62H]"),
    ("V5_62H_CTRL", "V5_62H_CTRL [EMPIRICAL_REAL_V5_62H]"),
    ("V421_134H_F3_PRE_V5", "V421_F3_PreV5 (p<=4320) [EMPIRICAL_REAL_V4_134H]"),
    ("V421_134H_F3_OVERLAP_V5", "V421_F3_OverlapV5 (p>4320) [EMPIRICAL_REAL_V4_134H]"),
    ("V421_134H_F3_TOTAL", "V421_F3_Total [EMPIRICAL_REAL_V4_134H]"),
    ("V421_134H_M3_DIAG", "V421_M3_CycleV1 [EMPIRICAL_REAL_V4_134H]"),
    ("V41_EOF_42H", "V41_EOF_42H [BOUNDED_L5_PROXY_FROM_V5]"),
)
_FORMULA_LABELS: dict[str, str] = {
    "simulate_portfolio": "Portfolio replay + MTM band trigger + direct E8 counterfactual",
    "calc_convex_l5_friction_e8": "Convex L5 liquidity sweep friction & regime addon",
    "pos_mark_upnl_e8": "Exact E8 mark-to-market unrealized PnL",
    "lookup_market": "Causal market mark/L5/spread lookup",
    "_build_cut_detail": "Cut counterfactual, Manski bounds, slot-veto & amputation tags",
    "_compute_max_dd_bps": "Integer bps peak-to-trough drawdown along equity curve",
    "_select_snap": "Open position mark/L5/uPnL/notional snapshot",
    "_build_placebo": "L5_Base mature-red placebo pool builder",
    "t_crit_holm": "Holm-Bonferroni two-sided z critical (erfc bisection)",
    "compute_param_sha256": "Canonical parameter freeze SHA-256",
    "count_non_finite": "Recursive NaN/Inf audit",
    "run_placebo_500x": "500x matched-cut pulse-sampling placebo test",
    "evaluate_corpus": "Corpus counterfactual evaluation (L5 regimes, ablations, LOSO)",
    "evaluate_all_verdicts": "Preregistered gate verifier G1..G7 & verdict classifier",
}


def _usd(e8: int | float) -> str:
    return f"{e8 / SCALE:+.2f}"


def _usd0(e8: int | float) -> str:
    return f"{e8 / SCALE:.2f}"


def _short_cand(key: str) -> str:
    return key.replace("POL_B1_RED_60M", "B1").replace("POL_B2_RED_30M", "B2").replace("POL_A_FULL", "A")


def _bget(d: dict[Any, Any], band: int, default: Any = None) -> Any:
    return d[band] if band in d else d.get(str(band), default)


def collect_formula_audit() -> list[dict[str, Any]]:
    """Inspect key formulas in mod_surgical_engine and mod_stats_falsifier via getsourcelines."""
    from . import mod_stats_falsifier as sf
    from . import mod_surgical_engine as se

    audit: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _add(mod_tag: str, fn: Any) -> None:
        key = f"{mod_tag}.{fn.__name__}"
        if key in seen or not inspect.isfunction(fn):
            return
        seen.add(key)
        lines, start = inspect.getsourcelines(fn)
        fname = Path(inspect.getsourcefile(fn) or "<unknown>").name
        rel = f"scripts/research/lab_fut01_mtm_cut/{fname}"
        audit.append({
            "formula": _FORMULA_LABELS.get(fn.__name__, fn.__name__.lstrip("_").replace("_", " ")),
            "symbol": key, "file": rel, "line": start,
            "end_line": start + len(lines) - 1, "loc": f"{rel}:{start}",
        })

    se_funcs = sorted(
        (fn for _, fn in inspect.getmembers(se, inspect.isfunction) if fn.__module__ == se.__name__),
        key=lambda f: inspect.getsourcelines(f)[1],
    )
    if hasattr(se, "simulate_portfolio"):
        _add("mod_surgical_engine", se.simulate_portfolio)
    for fn in se_funcs[:11]:
        _add("mod_surgical_engine", fn)
    for name in ("t_crit_holm", "compute_param_sha256", "count_non_finite", "run_placebo_500x", "evaluate_corpus", "evaluate_all_verdicts"):
        if hasattr(sf, name):
            _add("mod_stats_falsifier", getattr(sf, name))
    return audit


def _sec_header(meta: dict[str, Any]) -> list[str]:
    return [
        "# LAB-FUT-01: Surgical MTM Ceiling Cut Report",
        "",
        "## 0. Zero-Peeking, Multiple-Testing & Epistemic Audit",
        f"- **Budget & Holm-Bonferroni**: `K_fut01={meta.get('k_budget_spent', K_FUT01)}`, "
        f"`M_cum_research={meta.get('m_cum_before', M_CUM_BEFORE)}->{meta.get('m_cum_after', M_CUM_AFTER)}` "
        f"(`t_crit_holm(407, 0.01)={meta.get('t_crit_holm_407', 0.0):.4f}`, "
        f"proj `409={meta.get('t_crit_holm_409', 0.0):.4f}`, `410={meta.get('t_crit_holm_410', 0.0):.4f}`); "
        f"`M_cum_v5={meta.get('m_cum_v5', M_CUM_V5)}` untouched.",
        f"- **Clock Separation**: V4.2.1 split at `PRE_V5_MAX_PULSE={PRE_V5_MAX_PULSE}` (`Pre-V5 p<=4320` vs `Overlap-V5 p>4320`).",
        f"- **Invariants**: `max_abs_drift_e8={meta.get('max_abs_drift_e8', 0)}`, "
        f"`track_ab_zero_peeking_pass={meta.get('track_ab_zero_peeking_pass', True)}`, "
        f"`non_finite_float_count={meta.get('non_finite_float_count', 0)}`.",
        f"- **L5 Note**: {str(meta.get('l5_proxy_note', 'L5 medians frozen from V5 empirical fills')).rstrip('.')}.",
        "- **Epistemic Tags**: `[EMPIRICAL_REAL_V5_62H]` `[EMPIRICAL_REAL_V4_134H]` "
        "`[COUNTERFACTUAL_E8_DIRECT]` `[BOUNDED_L5_PROXY_FROM_V5]` `[BOUNDED_SLOT_DIAG]` `[MANSKI_CENSORED_BOUNDS]` `[PLACEBO_500X]`.",
        "",
    ]


def _sec_block_a(health: dict[str, Any], block_a: dict[str, Any]) -> list[str]:
    lines = [
        "## 1. Block A: Corpus Health, Peaks, % Time Red & First-Crossing Anatomy",
        "",
        "### 1.1 Vault Health & Conservation",
        "| Vault | Files | Corrupt | PartialEOF | Gaps | MaxDrift_E8 | Pulses | Hours |",
        "|---|---:|---:|---:|---:|---:|---|---:|",
    ]
    for vk, h in health.items():
        found = h.get("arm_files", h.get("files_found", 0))
        exp = h.get("expected_arm_files", h.get("files_expected"))
        files = f"{found}/{exp}" if exp is not None else str(found)
        rng = f"{h.get('min_pulse', 0)}..{h.get('max_pulse', 0)}"
        lines.append(
            f"| {h.get('vault_label', vk)} | {files} | {h.get('corrupt_jsonl_lines', 0)} | "
            f"{h.get('trailing_eof_partial_lines', 0)} | {h.get('pulse_gaps', 0)} | "
            f"{h.get('max_abs_drift_e8', 0)} | {rng} | {h.get('hours', 0.0):.1f} |"
        )
    lines += [
        "",
        "### 1.2 Peaks & % Time Red Across Corpora",
        "| Corpus / Slice [Tag] | Hrs | Ports | Agg/MaxPeak% | Agg/MinEnd% | Agg/MaxTimeRed% |",
        "|---|---:|---:|---|---|---|",
    ]
    for bkey, blabel in _BLOCK_A_ORDER:
        sec = block_a.get(bkey)
        if not sec:
            continue
        if "aggregate" in sec:
            agg, by_p = sec["aggregate"], sec.get("by_portfolio", {})
            n = len(by_p)
            hrs = sec.get("hours", agg.get("pulses_count", 0) / 60.0)
            p_max = max((v.get("peak_mtm_pct", 0.0) for v in by_p.values()), default=agg.get("peak_mtm_pct", 0.0))
            e_min = min((v.get("end_mtm_pct", 0.0) for v in by_p.values()), default=agg.get("end_mtm_pct", 0.0))
            r_max = max((v.get("pct_time_red", 0.0) for v in by_p.values()), default=agg.get("pct_time_red", 0.0))
            lines.append(
                f"| {blabel} | {hrs:.1f} | {n} | {agg.get('peak_mtm_pct',0.0):.2f}%/{p_max:.2f}% | "
                f"{agg.get('end_mtm_pct',0.0):.2f}%/{e_min:.2f}% | {agg.get('pct_time_red',0.0):.1f}%/{r_max:.1f}% |"
            )
        else:
            tiers = sec.get("tiers", [])
            n = len(tiers)
            p_med, p_max = (sorted(t["peak_mtm_pct"] for t in tiers)[n // 2], max(t["peak_mtm_pct"] for t in tiers)) if n else (0.0, 0.0)
            e_min, e_med = (min(t["end_mtm_pct"] for t in tiers), sorted(t["end_mtm_pct"] for t in tiers)[n // 2]) if n else (0.0, 0.0)
            r_avg, r_max = (sum(t["pct_time_red"] for t in tiers) / n, max(t["pct_time_red"] for t in tiers)) if n else (0.0, 0.0)
            lines.append(f"| {blabel} | {sec.get('hours', 0.0):.1f} | {n} | {p_med:.2f}%/{p_max:.2f}% | {e_med:.2f}%/{e_min:.2f}% | {r_avg:.1f}%/{r_max:.1f}% |")
    lines += [
        "",
        "### 1.3 First-Crossing Anatomy by MTM Band",
        "| Slice | Band | Cross | PortMinSum | 1stPulse (Port) | Open/Grn/Bab<30/R30-60/R>=60 | MatureRed$ | Max/WAvg(N/L5) |",
        "|---|---:|---:|---:|---|---|---:|---|",
    ]
    for bkey, _ in _BLOCK_A_ORDER:
        sec = block_a.get(bkey)
        if not sec:
            continue
        short_s = bkey.replace("V421_134H_", "V4_").replace("_TOTAL", "_TOT").replace("_OVERLAP_V5", "_OVLP").replace("_M3_DIAG", "_M3_CycleV1")
        by_p = sec.get("by_portfolio", {})
        tiers = sec.get("tiers", [])
        for band in BANDS_BPS:
            if "aggregate" in sec:
                tot_min = sum(float(_bget(pm.get("minutes_above_band", {}), band, 0.0)) for pm in by_p.values())
                crossed = [
                    (int(fc["first_cross_pulse"]), pk, fc)
                    for pk, pm in by_p.items()
                    if (fc := _bget(pm.get("first_crossings", {}), band)) is not None
                ]
                n_total = len(by_p)
            else:
                tot_min = sum(float(_bget(t.get("bands", {}), band, {}).get("minutes_above", 0.0)) for t in tiers)
                crossed = [
                    (int(bd["first_cross_pulse"]), f"{t.get('arm','')}|{t.get('tier','')}", bd)
                    for t in tiers
                    if (bd := _bget(t.get("bands", {}), band, {})).get("first_cross_pulse") is not None
                ]
                n_total = len(tiers)
            if crossed:
                crossed.sort(key=lambda x: (x[0], x[1]))
                fc_p, fp_lbl, fbd = crossed[0]
                fp_str = f"p{fc_p}({fp_lbl})"
                comp = f"{fbd.get('n_open',0)}/{fbd.get('n_green',0)}/{fbd.get('n_babies_lt30m',0)}/{fbd.get('n_red_30_60m',0)}/{fbd.get('n_red_ge60m',0)}"
                mat_r = _usd0(fbd.get("mature_red_notional_e8", 0))
                nl5 = f"{fbd.get('max_notional_over_l5',0.0):.2f}/{fbd.get('wavg_notional_over_l5',0.0):.2f}"
            else:
                fp_str, comp, mat_r, nl5 = "-", "-", "0.00", "-"
            lines.append(f"| {short_s} | {band} | {len(crossed)}/{n_total} | {tot_min:.0f}m | {fp_str} | {comp} | {mat_r} | {nl5} |")
    exp = block_a.get("V5_62H_EXP05") or {}
    if exp.get("by_portfolio"):
        items = sorted(
            exp["by_portfolio"].items(),
            key=lambda kv: (0 if _bget(kv[1].get("first_crossings", {}), 100) else 1, -kv[1].get("peak_mtm_pct", 0.0)),
        )[:14]
        lines += [
            "",
            "### 1.4 V5_62H_EXP05 Portfolio Breakdown [EMPIRICAL_REAL_V5_62H]",
            "| Portfolio | PeakMTM% | EndMTM% | TimeRed% | Min@100 | 1st@100 | Min@150 | Min@200 | Min@300 |",
            "|---|---:|---:|---:|---:|---|---:|---:|---:|",
        ]
        for pk, pm in items:
            m_map, f_map = pm.get("minutes_above_band", {}), pm.get("first_crossings", {})
            fc100 = _bget(f_map, 100)
            lines.append(
                f"| {pk} | {pm.get('peak_mtm_pct',0.0):.2f}% | {pm.get('end_mtm_pct',0.0):.2f}% | {pm.get('pct_time_red',0.0):.1f}% | "
                f"{_bget(m_map,100,0):.0f}m | {'p'+str(fc100['first_cross_pulse']) if fc100 else '-'} | "
                f"{_bget(m_map,150,0):.0f}m | {_bget(m_map,200,0):.0f}m | {_bget(m_map,300,0):.0f}m |"
            )
    lines.append("")
    return lines


def _sec_primary(exp05: dict[str, Any]) -> list[str]:
    ctrl, pol_a, cands = exp05["ctrl_hold"], exp05["pol_a_full"], exp05["candidates"]
    lines = [
        "## 2. Primary V5_62H_EXP05: Direct Counterfactual & Sensitivity",
        "Legend: `A=POL_A_FULL`, `B1=POL_B1_RED_60M`, `B2=POL_B2_RED_30M`. Tags: `[COUNTERFACTUAL_E8_DIRECT]` `[BOUNDED_L5_PROXY_FROM_V5]`.",
        "",
        "### 2.1 Master Comparative Table (Direct_E8_NoSlotBonus)",
        "| Policy@Band | Cuts/Pos | Base$ | Stress25$ | Hard50$ | dRNet$ | dLiq | dMaxDD% | AmpTP(#/%) | AmpBE# | Coma# | Sweep$ |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|",
        "| CTRL_HOLD@100 | 0/0 | +0.00 | +0.00 | +0.00 | +0.00 | 0 | +0.00% | 0/0.00% | 0 | 0 | 0.00 |",
    ]
    for band in BANDS_BPS:
        pa = _bget(pol_a, band, {})
        s25, h50 = pa.get("l5_stress_25", {}), pa.get("l5_hard_50", {})
        lines.append(
            f"| A@{band} | {pa['n_cuts']}/{pa['n_pos_cut']} | {_usd(pa['delta_mtm_neu_e8'])} | "
            f"{_usd(s25.get('delta_mtm_neu_e8',0))} | {_usd(h50.get('delta_mtm_neu_e8',0))} | {_usd(pa['delta_rnet_e8'])} | "
            f"{pa['delta_liqs']} | {pa['delta_max_dd_pct']:+.2f}% | {pa['amputated_tp_cnt']}/{pa['amputated_tp_pct']:.2f}% | "
            f"{pa['amputated_be_decay_cnt']} | {pa['cold_start_coma_ports']} | {_usd0(pa['sweep_friction_e8'])} |"
        )
    for policy in SURGICAL_POLICIES:
        for band in BANDS_BPS:
            c = cands[f"{policy}@{band}"]
            b, s25, h50 = c["l5_base"], c["l5_stress_25"], c["l5_hard_50"]
            lines.append(
                f"| {_short_cand(c['key'])} | {b['n_cuts']}/{b['n_pos_cut']} | {_usd(b['delta_mtm_neu_e8'])} | "
                f"{_usd(s25['delta_mtm_neu_e8'])} | {_usd(h50['delta_mtm_neu_e8'])} | {_usd(b['delta_rnet_e8'])} | "
                f"{b['delta_liqs']} | {b['delta_max_dd_pct']:+.2f}% | {b['amputated_tp_cnt']}/{b['amputated_tp_pct']:.2f}% | "
                f"{b['amputated_be_decay_cnt']} | {b['cold_start_coma_ports']} | {_usd0(b['sweep_friction_e8'])} |"
            )
    lines += [
        f"_CTRL_HOLD baseline_: `end_mtm=${_usd0(ctrl['end_mtm_e8'])}`, `end_rnet=${_usd0(ctrl['end_realized_net_e8'])}`, "
        f"`liqs={ctrl['n_liqs']}`, `maxDD={ctrl['max_dd_pct']:.2f}%`, `TPs={ctrl['ctrl_tp_cnt']}`.",
        "",
        "### 2.2 Ablations, Splits, Bounded Slot, Manski & Placebo 500x",
        "Tags: `[BOUNDED_SLOT_DIAG]` `[MANSKI_CENSORED_BOUNDS]` `[PLACEBO_500X]`.",
        "| Cand | CD_4H$ | H43-09$ | ExEDEN$ | ExSTRK$ | LOSOmin(Sym) | Sm/Lg$ | C13/T5$ | Slot$ | Manski[P,N,O]$ | Plcb p/z |",
        "|---|---:|---:|---:|---:|---|---|---|---:|---|---|",
    ]
    for policy in SURGICAL_POLICIES:
        for band in BANDS_BPS:
            c = cands[f"{policy}@{band}"]
            b, (m_p, m_n, m_o), pl = c["l5_base"], c["manski_e8"], c["placebo"]
            wsym = (c.get("loso_worst_symbol") or "-").replace("USDT", "")
            lines.append(
                f"| {_short_cand(c['key'])} | {_usd(c['cd_4h']['delta_mtm_neu_e8'])} | {_usd(c['h43_09']['delta_mtm_neu_e8'])} | "
                f"{_usd(c['ex_eden']['delta_mtm_neu_e8'])} | {_usd(c['ex_strk']['delta_mtm_neu_e8'])} | {_usd(c['loso_min_e8'])}({wsym}) | "
                f"{_usd(c['small_delta_neu_e8'])}/{_usd(c['large_delta_neu_e8'])} | "
                f"{_usd(c['clean13_delta_neu_e8'])}/{_usd(c['thin5_delta_neu_e8'])} | {_usd(b['slot_bonus_e8'])} | "
                f"[{_usd(m_p)},{_usd(m_n)},{_usd(m_o)}] | {pl['p_placebo']:.4f}/{pl['z_placebo']:+.2f} |"
            )
    lines.append("")
    return lines


def _sec_cross_and_verdict(corpora: dict[str, Any], verdicts: dict[str, Any], audit: list[dict[str, Any]]) -> list[str]:
    ctrl_keys = ("V5_62H_CTRL", "V421_134H_F3_PRE_V5", "V421_134H_F3_OVERLAP_V5", "V421_134H_F3", "V41_EOF_42H")
    lines = [
        "## 3. Cross-Corpus Control Summary (L5_Base Cuts / dMTM$)",
        "| Cand | V5_62H_CTRL | V421_F3_PreV5 | V421_F3_OverlapV5 | V421_F3_Total | V41_EOF_42H |",
        "|---|---|---|---|---|---|",
    ]
    for policy in SURGICAL_POLICIES:
        for band in BANDS_BPS:
            key = f"{policy}@{band}"
            cells = [
                f"{corpora[ck]['candidates'][key]['l5_base']['n_cuts']}/{_usd(corpora[ck]['candidates'][key]['l5_base']['delta_mtm_neu_e8'])}"
                if ck in corpora else "-"
                for ck in ctrl_keys
            ]
            lines.append(f"| {_short_cand(key)} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## 4. Preregistered Gates G1..G7 & Final Verdict",
        "| Cand | G1 | G2 | G3 | G4 | G5 | G6 | G7 | Verdict | param_sha256[:16] |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    c_verdicts = verdicts["candidates"]
    for policy in SURGICAL_POLICIES:
        for band in BANDS_BPS:
            key = f"{policy}@{band}"
            cv = c_verdicts[key]
            row = " | ".join("PASS" if cv["gates"][f"G{i}"] else "FAIL" for i in range(1, 8))
            lines.append(f"| {_short_cand(key)} | {row} | {cv['verdict']} | `{cv['param_sha256'][:16]}` |")
    best, overall, frozen_sha = verdicts["best_candidate"], verdicts["overall_verdict"], verdicts.get("frozen_param_sha256")
    sha_note = (
        f"`{frozen_sha}` (frozen `{verdicts.get('frozen_policy')}@{verdicts.get('frozen_band_bps')}`)"
        if frozen_sha else f"NONE (best=`{_short_cand(best)}`, sha256=`{c_verdicts[best]['param_sha256']}`)"
    )
    lines += ["", f"- **OVERALL VERDICT**: **{overall}**", f"- **Frozen `param_sha256`**: {sha_note}", "- **OOS Blind Test Dates**: `21-dic 22:15 CLT` & `22-dic 21:59 CLT`.", "", "## 5. Formula -> Source Location Audit", "| Formula | Symbol | Location |", "|---|---|---|"]
    lines.extend(f"| {item['formula']} | `{item['symbol']}` | `{item['loc']}` |" for item in audit)
    lines.append("")
    return lines


def render_report_md(payload: dict[str, Any]) -> str:
    """Render deterministic LAB-FUT-01 Markdown report guaranteed <= 25,600 bytes."""
    audit = payload.get("formula_audit") or collect_formula_audit()
    parts = _sec_header(payload.get("meta", {})) + _sec_block_a(payload.get("health", {}), payload.get("block_a", {}))
    if "V5_62H_EXP05" in payload.get("corpora", {}):
        parts.extend(_sec_primary(payload["corpora"]["V5_62H_EXP05"]))
    parts.extend(_sec_cross_and_verdict(payload.get("corpora", {}), payload["verdicts"], audit))
    md = "\n".join(parts).rstrip("\n") + "\n"
    assert len(md.encode("utf-8")) <= 25600, f"Report exceeds 25600 bytes: {len(md.encode('utf-8'))}"
    return md
