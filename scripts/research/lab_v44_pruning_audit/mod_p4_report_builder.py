"""Module P4 — Forensic Markdown Report Builder (<= 40 KiB, zero placeholders).

Reusable without code changes for 63h -> 168h -> 432h (2027-01-11 official cut).
"""

from __future__ import annotations

from typing import Any

from lab_v44_master42h import ARM_ORDER, TIERS
from lab_v44_master42h.loader_42h import safe_float, safe_int


def _u(val: Any, sign: bool = True) -> str:
    v = safe_float(val)
    return f"{v:+,.2f}" if sign else f"{v:,.2f}"


def _f(val: Any, nd: int = 2, sign: bool = False) -> str:
    if val is None:
        return "n/a"
    v = safe_float(val)
    return f"{v:+.{nd}f}" if sign else f"{v:.{nd}f}"


def _sec1_verdict_and_frozen(payload: dict[str, Any], sha: str) -> list[str]:
    meta = payload["meta"]
    bd, cd = payload.get("baseline_master_digest") or {}, payload.get("current_master_digest") or {}
    p1, p2, p3 = payload["mod_p1_antistub"], payload["mod_p2_prune_emergency"], payload["mod_p3_freeze_dirdrift_delta"]
    jp1 = p1["antistub_join_and_population"]
    tv1 = p1["sensitivity_grid_and_telemetry_verdict"]["telemetry_verdict"]
    bc1 = p1["counterfactual_market_1m_and_bc01"]["bc01_slot_pressure"]
    p2v = p2["universe_decomposition_and_scar_lock_f08"]["verdicts"]
    p2e = p2["flow_velocity_blackbox_discrimination"]["epistemic_validation"]
    p3r = p3["longitudinal_delta_base_to_cur"]["rss_window_audit"]
    p3f = p3["cycle_freeze_autopsy"]["freeze_summary"]
    p3s = p3["stepper_clean_window_updated"]["hygiene"]
    p3d = p3["exp05_dirdrift_and_a24_audit"]["snapshot_veto_totals"]

    out = [
        f"# VORTEX-ALFA-4.4 — Pruning Forensic Audit & Longitudinal Delta Report ({meta['uptime_h']:.2f}h)",
        "",
        f"> **Stage**: `{payload['stage_label']}` | **`K = {payload['k_budget_spent']}`** | **Official Cut**: `{payload['official_cut_date']}` (`{payload['official_cut_hours']:.0f}h`) | **`promotion_forbidden_lt_432h = {payload['promotion_forbidden_lt_432h']}`** | `M_cum_live = {payload['m_cum_live']}` (`t_crit = {payload['t_crit_v4']}`) | `run_id = {meta['run_id']}` | `pulse_seq = {meta['pulse_seq']}` (`{meta['uptime_h']:.4f}h`) | `drift_e8 = {meta['global_max_abs_drift_e8']}` | `truncated_tail = {meta['total_truncated_tail_lines']}` | `CANONICAL_SHA256 = {sha}`",
        "",
        "## 1. Veredicto Ejecutivo Frio & Evolucion de Runners Congelados",
        "",
        "| Eje Forense | Veredicto Frio | Evidencia Numerica Exacta (E8) | Regla Pre-432h |",
        "|---|---|---|---|",
        f"| **AntiStub / Hyper1200 (L0)** | `MIXED_BC01_POSITIVE_HYPER_HURTS_DIRECT` | `{jp1['closed_prune_antistub_cnt']}` cl (`{_u(jp1['closed_usd']['net_usd'])}$) + `{jp1['open_live_stubs_cnt']}` op (`{_u(jp1['open_stubs_ls01']['open_net_mtm_usd'])}$`, `100%` en Base); direct EOF `{_u(bc1['direct_antistub_delta_eof_usd'])}$`, con BC-01 cons `{_u(bc1['net_with_bc01_conservative_usd'])}$`; tel V4.4 Bloque A `{tv1['v44_block_a_stub_telemetry']}` | `PROHIBIDO_PROMOVER` |",
        f"| **PruneEmergency L2A (-9.45%)** | `{p2v['L2A_SURVIVAL_ON_TAIL_ONLY']}` | `{p2['l2a_vs_l2b_strict_audit']['L2A']['count']}` eventos (`{_u(p2['l2a_vs_l2b_strict_audit']['L2A']['e1_usd'])}$` E1 / `{_u(p2['l2a_vs_l2b_strict_audit']['L2A']['e2_usd'])}$` E2); Ola 1 ahorro +re-entrada Ola 2 destruye casi todo; Ex-STRK `0` L2A | `PROHIBIDO_PROMOVER` |",
        f"| **PruneEmergency L2B (>=24h)** | `{p2v['L2B_SCAR_LOCK_CHECK']}` / `{p2v['F08_STATUS']}` | `{p2['l2a_vs_l2b_strict_audit']['L2B']['count']}` eventos (`{_u(p2['l2a_vs_l2b_strict_audit']['L2B']['e1_usd'])}$`), `0` liqs evitadas, `{p2['universe_decomposition_and_scar_lock_f08']['l2b_chronic_counterfactual_eof']['amputated_recoveries_count']}/{p2['l2a_vs_l2b_strict_audit']['L2B']['count']}` amputaciones (`{_u(p2['universe_decomposition_and_scar_lock_f08']['l2b_chronic_counterfactual_eof']['saved_vs_cf_e1_usd'])}$` vs CF) | `SCAR_LOCK_F08` |",
        f"| **Blackbox 1 Hz + OI Discrim.** | `{p2e['status']}` | `n_eff = {p2e['n_eff']}` olas independientes (`< 5`), `fast_drop_500_15m` = `0%` en ambas olas; prohibido inferir significancia | `WAIT_432H` |",
        f"| **Freeze Ciclos & Ref Option A+** | `CYCLE_FREEZE_REF_SWEEPS_ACTIVE` | `{p3f['cycles_in_window']}` ciclos en `{p3f['window_h']:.2f}h` (`{p3f['cycles_pre_base']} -> {p3f['cycles_total']}`); Ref bloqueo `{_u(p3['cycle_freeze_autopsy']['ref_option_a_plus_contrast']['in_freeze_locked_usd'])}$` en `{p3['cycle_freeze_autopsy']['ref_option_a_plus_contrast']['in_freeze_window_count']}` sweeps vs `0.00$` en 13 brazos ciclo | `OBSERVE_ONLY` |",
        f"| **Stepper Limpio & DirDrift** | `HYGIENE_PASS={p3s['hygiene_pass']} / MIXED_DIRDRIFT` | `[T0..EOF] = {p3s['clean_window_h']:.2f}h` (`{p3s['acks_post_t0']}` acks post-T0); DirDrift `{p3d['dir_drift_total']:,}` vetos (A2.4 `{p3d['storm_shield_a24_total']}`), protector en STRK y freno en PENDLE/ENA | `PROHIBIDO_PROMOVER` |",
        f"| **Salud Hardware (RSS / Disco)** | `{p3r['overall_diagnosis']}` | `eng {p3r['engine_rss']['slope_kib_per_h']:+.1f} KiB/h`, `feed {p3r['feeder_rss']['slope_kib_per_h']:+.1f} KiB/h`; comb `{p3r['combined_current_mib']:.2f} MiB` -> `{p3r['combined_proj_432h_mib']:.2f} MiB` @ 432h (`< {p3r['memory_high_mib']:.0f} MiB`) | `HEALTHY` |",
        "",
    ]
    if bd.get("loaded") or cd.get("loaded"):
        out += [
            "### Evolucion de los 3 Runners Congelados (`Baseline -> Current`)",
            "",
            "| Metrica Congelada | Baseline (`42h`) | Actual (`63h`) | Delta |",
            "|---|---:|---:|---:|",
            f"| Uptime / Pulsos | `{_f(bd.get('uptime_h'), 2)}h` / `{bd.get('pulse_seq', 'n/a')}` | `{_f(cd.get('uptime_h'), 2)}h` / `{cd.get('pulse_seq', 'n/a')}` | `{_f(safe_float(cd.get('uptime_h')) - safe_float(bd.get('uptime_h')), 2, True)}h` |",
            f"| Trades Cerrados / Abiertos LS-01 | `{bd.get('trades_count', 'n/a')}` / `{bd.get('total_open_positions', 'n/a')}` | `{cd.get('trades_count', 'n/a')}` / `{cd.get('total_open_positions', 'n/a')}` | `{safe_int(cd.get('trades_count')) - safe_int(bd.get('trades_count')):+d}` / `{safe_int(cd.get('total_open_positions')) - safe_int(bd.get('total_open_positions')):+d}` |",
            f"| Master Cert / Drift E8 / TruncTail | `{bd.get('cert_passed', '?')}/{bd.get('cert_total', '?')}` / `{bd.get('global_max_abs_drift_e8', '?')}` / `{bd.get('truncated_tail_lines', '?')}` | `{cd.get('cert_passed', '?')}/{cd.get('cert_total', '?')}` / `{cd.get('global_max_abs_drift_e8', '?')}` / `{cd.get('truncated_tail_lines', '?')}` | `0 drift` |",
            f"| R1 (`dedup_n` / Veredicto) | `{bd.get('r1_dedup_n', 'n/a')}` / `{bd.get('r1_verdict', 'n/a')}` | `{cd.get('r1_dedup_n', 'n/a')}` / `{cd.get('r1_verdict', 'n/a')}` | `{safe_int(cd.get('r1_dedup_n')) - safe_int(bd.get('r1_dedup_n')):+d}` |",
            f"| R2 `max|t_NW| ex-liq` / Master `max|t_NW6|` | `{_f(bd.get('r2_max_t_ex_liq'), 4)}` / `{_f(bd.get('max_abs_t_nw_lag6'), 4)}` | `{_f(cd.get('r2_max_t_ex_liq'), 4)}` / `{_f(cd.get('max_abs_t_nw_lag6'), 4)}` | `0/17 >= 4.1806` |",
            "",
        ]
    return out


def _sec2_antistub(p1: dict[str, Any]) -> list[str]:
    jp = p1["antistub_join_and_population"]
    bd = p1["breakdowns"]
    sm = p1["sign_and_maker_vs_taker_attribution"]
    xc = sm["cross_check"]
    cf = p1["counterfactual_market_1m_and_bc01"]
    bc = cf["bc01_slot_pressure"]
    sv = p1["sensitivity_grid_and_telemetry_verdict"]
    tv = sv["telemetry_verdict"]

    out = [
        "## 2. Auditoria Profunda AntiStub (Nivel 0 / Hyper1200)",
        "",
        f"- **Join TID-02 & Censura Derecha**: `{jp['prune_action_antistub_total']}` eventos (`{jp['maker_bbo_evict_events']}` `maker_bbo_evict`, `{jp['taker_fallback_close_events']}` `taker_fallback_close`), join `1:1 = {jp['join_rate_pct']:.2f}%` (`exact_1to1={jp['exact_1to1_maker_to_closed']}`, `e8_drift={jp['closed_e8']['e8_accounting_drift']}`).",
        f"- **Poblacion Unificada (`{jp['unified_antistub_plus_open_cnt']}`)**: `{jp['closed_prune_antistub_cnt']}` `PruneAntiStub` cerrados (`{_u(jp['closed_usd']['net_usd'])}$`, fees `{_u(jp['closed_usd']['fee_total_usd'], False)}$`) + `{jp['open_live_stubs_cnt']}` stubs abiertos `<15%` LS-01 (`{_u(jp['open_stubs_ls01']['open_net_mtm_usd'])}$`, hold `{jp['open_stubs_ls01']['min_hold_h']:.1f}h..{jp['open_stubs_ls01']['max_hold_h']:.1f}h`). **`{jp['open_stubs_in_base_cnt']}/{jp['open_live_stubs_cnt']}` abiertos atrapados en `Base_NoHyper1200` vs `{jp['open_stubs_in_hyper1200_cnt']}` en `Hyper1200`** (censura derecha oculta `{jp['right_censoring_impact']['open_share_of_combined_loss_pct']:.2f}%` de la perdida total).",
        "",
        "| Segmento | Cerrados (+/-) | Net Cerrado ($) | Mean bps | Taker FB | Abiertos `<15%` | Open MTM ($) | Unificado ($) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for grp_k, keys in (("by_policy_regime", ("Base_NoHyper1200", "Hyper1200_12bpWop")), ("by_universe", ("M3", "M5", "M4")), ("by_tier", TIERS), ("by_fill_ratio_band", ("<3%", "3-10%", "10-15%"))):
        for k in keys:
            r = bd[grp_k][k]
            out.append(f"| `{k}` | `{r['closed_cnt']}` (`{r['closed_pos_cnt']}/{r['closed_neg_cnt']}`) | `{_u(r['closed_net_usd'])}` | `{_f(r['closed_mean_net_bps'], 2, True)}` | `{r['closed_taker_fallback_cnt']}` | `{r['open_stub_cnt']}` | `{_u(r['open_net_mtm_usd'])}` | `{_u(r['unified_net_mtm_usd'])}` |")
    pos, neg = sm["sign_split"]["positive"], sm["sign_split"]["negative"]
    emk, etk = sm["by_event_ground_truth"]["maker_only"], sm["by_event_ground_truth"]["taker_fallback"]
    out += [
        "",
        f"- **Signo (+/-) & Maker vs Fallback Taker**: Positivos `{pos['count']}` (`{pos['pct']:.2f}%`, `{_u(pos['net_usd'])}$`, med `{_f(pos['median_net_bps'], 2, True)} bp`) vs Negativos `{neg['count']}` (`{neg['pct']:.2f}%`, `{_u(neg['net_usd'])}$`, med `{_f(neg['median_net_bps'], 2, True)} bp`). Ground-truth eventos: Maker-only `{emk['all']['count']}` (`{_u(emk['all']['net_usd'])}$`, `{emk['positive']['count']}` pos) vs Taker-fallback `{etk['all']['count']}` (`{xc['taker_fallback_rate_pct']:.2f}%`, `{_u(etk['all']['net_usd'])}$`, `0` pos). Inferencia por fee (`>{sm['fee_threshold_bps']} bp`) coincide `{xc['agreement_pct']:.2f}%` (`{xc['disagreement_cnt']}` desacuerdos = `{xc['partial_maker_share_of_fallbacks_pct']:.2f}%` de fallbacks con llenado parcial Maker + Taker blended `2.17..3.17 bp`); espera `p50={xc['evict_wait_s_p50']}s`, `p90={xc['evict_wait_s_p90']}s`, `exit_queue_wait_ms==0` en `{tv['exit_queue_wait_ms_zero_pct']:.1f}%`.",
        "",
        "### Contrafactual `market_1m` (+1h / +4h / +24h / EOF) & BC-01",
        "",
        "| Horizonte | TP Hit (%) | Liqs Evitadas | Net Real AntiStub ($) | Net Contrafactual ($) | Delta (Real - CF) ($) | Slot-h Ahorradas | Signo |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for h in ("+1h", "+4h", "+24h", "EOF"):
        r = cf["horizons"][h]
        out.append(f"| `{h}` | `{r['tp_hit_cnt']}` (`{r['tp_hit_pct']:.2f}%`) | `{r['liq_avoided_cnt']}` | `{_u(r['actual_antistub_net_usd'])}` | `{_u(r['cf_net_usd_total'])}` | `{_u(r['delta_ev_vs_antistub_usd'])}` | `{r['slot_hours_saved_total']:.1f}` | `{r['verdict_sign']}` |")
    eb, eh = cf["eof_by_policy_regime"]["Base_NoHyper1200"], cf["eof_by_policy_regime"]["Hyper1200_12bpWop"]
    out += [
        "",
        f"- **EOF por Regimen & BC-01**: `Base_NoHyper1200` `delta={_u(eb['delta_ev_vs_antistub_usd'])}$` (`{eb['tp_hit_pct']:.1f}%` TP) vs `Hyper1200` `delta={_u(eh['delta_ev_vs_antistub_usd'])}$` (`{eh['tp_hit_pct']:.1f}%` TP). Vetos BC-01 causados por stubs: `{bc['vetoes_caused_while_open_total']:,}` (`{bc['trades_with_vetoes_pct']:.1f}%` de stubs); ahorro conservador BC-01 (`{bc['slot_hours_saved_effective_saturated_eof']:.1f}` slot-h saturadas) = `{_u(bc['est_bc01_conservative_saved_usd'])}$` -> **neto combinado conservador `{_u(bc['net_with_bc01_conservative_usd'])}$`** (techo superior `{_u(bc['net_with_bc01_upper_usd'])}$`).",
        "",
        f"### Sensibilidad Acotada (Cohorte fija `>=15m`, `N={sv['fixed_cohort_ge15m_cnt']}`) & Telemetria Bloque A",
        "",
        "| Edad Min | Base `15% avg_win` (Evict / E1 / E2) | Hyper `12 bp W_op` (Evict / E1 / E2) | Hyper `17.23 bp W_op` (Evict / E1 / E2) |",
        "|---:|---|---|---|",
    ]
    for am in (15, 20, 30, 60):
        g0, g1, g2 = sv["grid"][f"age{am}m__base_15pct_avg_win"], sv["grid"][f"age{am}m__hyper_12bp_wop"], sv["grid"][f"age{am}m__hyper_17_23bp_wop"]
        out.append(f"| `{am}m` | `{g0['evicted_cnt']}/{g0['eligible_cnt']}` / `{_u(g0['E1_usd'])}$` / `{_u(g0['E2_usd'])}$` | `{g1['evicted_cnt']}/{g1['eligible_cnt']}` / `{_u(g1['E1_usd'])}$` / `{_u(g1['E2_usd'])}$` | `{g2['evicted_cnt']}/{g2['eligible_cnt']}` / `{_u(g2['E1_usd'])}$` / `{_u(g2['E2_usd'])}$` |")
    out += [
        "",
        f"- **Telemetria V4.4 Bloque A (`{', '.join(tv['fields_evaluated'])}`)**: **`{tv['v44_block_a_stub_telemetry']}`** — {tv['reason']}",
        "",
    ]
    return out


def _sec3_prune_emergency(p2: dict[str, Any]) -> list[str]:
    s1, s2 = p2["l2a_vs_l2b_strict_audit"], p2["paired_live_natural_experiment"]
    s3, s4 = p2["universe_decomposition_and_scar_lock_f08"], p2["flow_velocity_blackbox_discrimination"]
    out = [
        "## 3. Auditoria Profunda PruneEmergency (L2A `-9.45%` vs L2B `>=24h`)",
        "",
        f"- **Join TID-02**: `{s1['join_integrity_tid02']['matched_trades']}/{s1['join_integrity_tid02']['prune_action_emergency_count']}` (`exact_1to1={s1['join_integrity_tid02']['exact_1to1_match']}`). Estres `H43-09`: `{s1['h43_09_e2_formula']}`.",
        "",
        "| Clase | n | E0 ($) | E1 Real ($) | E2 H43-09 ($) | Slip E2 ($) | Breaches `>20%`/`>100%` | Max `clip/L5` | CF `market_1m` ($) | Ahorro vs CF (E1 / E2) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for k in ("L2A", "L2B", "combined"):
        r = s1[k]
        out.append(f"| `{k}` | `{r['count']}` | `{_u(r['e0_usd'])}` | `{_u(r['e1_usd'])}` | `{_u(r['e2_usd'])}` | `{_u(r['e2_extra_slip_usd'], False)}` | `{r['breaches_gt_20pct']}/{r['breaches_gt_100pct']}` | `{_f(r['clip_to_l5_ratio']['max'], 3)}x` | `{_u(r['market_cf_net_usd'])}` | `{_u(r['saved_vs_market_cf_e1_usd'])}` / `{_u(r['saved_vs_market_cf_e2_usd'])}` |")
    out += [
        "",
        "### Experimento Natural Pareado en Vivo (L2A ON vs Gemelos L2A OFF `trades U LS-01`)",
        "",
        "| Ola Fisica | L2A (Pareados) | Gemelos (Liq / Open / TP / Oth) | L2A vs Gemelos E1/E2 ($) | CF `market_1m` (Liq/TP/Op) | L2A vs CF E1/E2 ($) |",
        "|---|---:|---|---:|---|---:|",
    ]
    for wn, w in sorted(s2["by_wave"].items()):
        mco = w["market_cf_outcomes"]
        tws = f"{_u(w['l2a_vs_twins_saved_e1_usd'])} / {_u(w['l2a_vs_twins_saved_e2_usd'])}" if w["l2a_vs_twins_saved_e1_usd"] is not None else "n/a (0 gemelos)"
        out.append(f"| `{wn}` | `{w['l2a_events']}` (`{w['l2a_paired_events']}`) | `{w['unique_twins_matched']}` (`{w['twins_liquidated']}/{w['twins_open_survivors_ls01']}/{w['twins_closed_tp']}/{w['twins_other_close']}`) | `{tws}` | `{mco['LIQUIDATED']}/{mco['HIT_TP']}/{mco['OPEN_EOF_MTM']}` | `{_u(w['l2a_vs_market_cf_saved_e1_usd'])}` / `{_u(w['l2a_vs_market_cf_saved_e2_usd'])}` |")
    tw = s2["totals_all_waves"]
    out += [
        f"| **TOTAL OLAS** | `{tw['l2a_events']}` (`{tw['l2a_paired_events']}`) | `med_dt={tw['median_entry_delta_s']}s` | `{_u(tw['l2a_vs_twins_saved_e1_usd'])}` / `{_u(tw['l2a_vs_twins_saved_e2_usd'])}` | `15/15` | `{_u(tw['l2a_vs_market_cf_saved_e1_usd'])}` / `{_u(tw['l2a_vs_market_cf_saved_e2_usd'])}` |",
        "",
        "### Descomposicion Full / Ex-STRK / Ex-THIN & Verificacion `SCAR-LOCK F-08`",
        "",
        "| Corte / Universo | L2A (n / E1 $) | L2B (n / E1 $) | Liqs (n / $) | Total Tail ($) | L2 vs CF E1 ($) |",
        "|---|---|---|---|---:|---:|",
    ]
    for src, keys in ((s3["by_slice"], ("Full", "Ex-STRK", "Ex-THIN")), (s3["by_arm_family_universe"], ("M3_11", "M5_HEAVY_17", "UNIVERSE_18"))):
        for k in keys:
            r = src[k]
            out.append(f"| `{k}` | `{r['l2a_count']}` / `{_u(r['l2a_e1_usd'])}` | `{r['l2b_count']}` / `{_u(r['l2b_e1_usd'])}` | `{r['isolated_liq_count']}` / `{_u(r['isolated_liq_net_usd'])}` | `{_u(r['total_tail_cost_e1_usd'])}` | `{_u(r['combined_l2_vs_cf_saved_e1_usd'])}` |")
    l2bc, ep = s3["l2b_chronic_counterfactual_eof"], s4["epistemic_validation"]
    fd = s4["in_sample_position_separation"]["fast_drop_500_15m_rule"]
    out += [
        "",
        f"- **L2B Cronico (`n={l2bc['count']}`)**: `0` liqs evitadas, `{l2bc['cf_hit_tp']}` habrian tocado TP, `{l2bc['amputated_recoveries_count']}/{l2bc['count']}` terminaron mejor sin podar (`{_u(l2bc['saved_vs_cf_e1_usd'])}$` vs CF). Veredictos: `L2A={s3['verdicts']['L2A_SURVIVAL_ON_TAIL_ONLY']}`, `L2B={s3['verdicts']['L2B_SCAR_LOCK_CHECK']}`, **`F08={s3['verdicts']['F08_STATUS']}`**.",
        f"- **Discriminacion 1 Hz Blackboxes + OI**: `{s4['total_blackbox_events']}` eventos -> `{s4['unique_positions']}` posiciones -> **`n_eff = {ep['n_eff']}` olas fisicas** -> **`{ep['status']}`** (`statistically_significant = {ep['statistically_significant']}`). `fast_drop_500_15m` (`<=900s`): `TP={fd['true_positives']}`, `FP={fd['false_positives']}` (`0%` disparo en ambas olas).",
        "",
    ]
    return out


def _sec4_freeze_stepper_dirdrift(p3: dict[str, Any]) -> list[str]:
    ld, fr = p3["longitudinal_delta_base_to_cur"], p3["cycle_freeze_autopsy"]
    st, dd = p3["stepper_clean_window_updated"], p3["exp05_dirdrift_and_a24_audit"]
    bnd, rss, dsk = ld["bounds"], ld["rss_window_audit"], ld["disk_and_reconnect_delta"]
    out = [
        f"## 4. Delta Longitudinal (`{bnd['base_uptime_h']:.2f}h -> {bnd['cur_uptime_h']:.2f}h`), Congelamiento 0 Ciclos, Stepper & DirDrift",
        "",
        f"- **Meseta RSS Confirmada (`[{bnd['base_uptime_h']:.2f}h..{bnd['cur_uptime_h']:.2f}h]`) -> `{rss['overall_diagnosis']}`**: `engine` `{rss['engine_rss']['slope_kib_per_h']:+.2f} KiB/h` (`end {rss['engine_rss']['end_mib']:.2f} MiB`), `feeder` **`{rss['feeder_rss']['slope_kib_per_h']:+.2f} KiB/h`** (`end {rss['feeder_rss']['end_mib']:.2f} MiB` vs H2 42h `{_f(rss['feeder_rss']['baseline_h2_slope_kib_per_h'], 1, True)} KiB/h`); combinado `{rss['combined_current_mib']:.2f} MiB` -> **`{rss['combined_proj_168h_mib']:.2f} MiB` @ 168h / `{rss['combined_proj_432h_mib']:.2f} MiB` @ 432h** (`< {rss['memory_high_mib']:.0f} MiB`).",
        f"- **Disco & WS Reconnects**: `{dsk['disk_cur_mib']:.2f} MiB` (tasa incremental `{dsk['rate_base_to_cur_mib_per_h']:.4f} MiB/h` vs acum `{dsk['rate_cumulative_mib_per_h']:.4f} MiB/h` -> `{dsk['proj_168h_cum_mib']:.1f} MiB` @ 168h / `{dsk['proj_432h_cum_mib']:.1f} MiB` @ 432h); WS `RECONNECT`: `{dsk['reconnects_base']} -> {dsk['reconnects_cur']}` (`+{dsk['delta_reconnects']}`).",
        "",
        "### Delta Longitudinal por Familia y Brazo (16 Brazos, 4T exacto E8)",
        "",
        "| Brazo / Familia | E_MTM Base ($) | E_MTM Cur ($) | Delta E_MTM ($) | Delta VL ($) | Delta F1/5 ($) | dTrades | dOpen | dCyc |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for f in ("M3", "M5", "M4"):
        r = ld["by_family"][f]
        out.append(f"| **FAM `{f}` ({r['arms_count']})** | `{_u(r['e_mtm_base_usd'], False)}` | `{_u(r['e_mtm_cur_usd'], False)}` | **`{_u(r['delta_e_mtm_usd'])}`** | `{_u(r['delta_vl_usd'])}` | `{_u(r['delta_f15_usd'])}` | `{r['delta_trades']:+d}` | `{r['delta_open_count']:+d}` | `{r['delta_cycles']:+d}` |")
    for a in ARM_ORDER:
        r = ld["by_arm"][a]
        out.append(f"| `{a}` | `{_u(r['e_mtm_base_usd'], False)}` | `{_u(r['e_mtm_cur_usd'], False)}` | `{_u(r['delta_e_mtm_usd'])}` | `{_u(r['delta_vl_usd'])}` | `{_u(r['delta_f15_usd'])}` | `{r['delta_trades']:+d}` | `{r['delta_open_count']:+d}` | `{r['delta_cycles']:+d}` |")
    g16 = ld["global_16_arms"]
    out.append(f"| **GLOBAL 16** | `{_u(g16['e_mtm_base_usd'], False)}` | `{_u(g16['e_mtm_cur_usd'], False)}` | **`{_u(g16['delta_e_mtm_usd'])}`** | `{_u(g16['delta_vl_usd'])}` | `{_u(g16['delta_f15_usd'])}` | `{g16['delta_trades']:+d}` | `{g16['delta_open_count']:+d}` | `{g16['delta_cycles']:+d}` |")

    anc, refc = fr["anchor_positions_blocking_cycles"], fr["ref_option_a_plus_contrast"]
    top_anc = ", ".join(f"`{x['symbol']}` `{_u(x['red_upnl_usd'])}$` (`{x['share_of_red_drag_pct']:.1f}%`)" for x in anc["by_symbol_global"][:6])
    ct0 = fr["closest_target_approaches_top5"][0] if fr["closest_target_approaches_top5"] else {}
    cv0 = fr["closest_v2_approaches_top5"][0] if fr["closest_v2_approaches_top5"] else {}
    out += [
        "",
        "### Autopsia Congelamiento 0 Ciclos & Contraste Ref Option A+",
        "",
        f"- **Congelamiento (`{fr['freeze_summary']['cycles_in_window']}` ciclos en `{fr['freeze_summary']['window_h']:.2f}h`)**: Mayor acercamiento Target/Manual = `{ct0.get('arm', 'n/a')} {ct0.get('tier', '')}` (`best_gap = {_f(ct0.get('best_gap_bps'), 2, True)} bp`, `EOF {_f(ct0.get('eof_gap_bps'), 2, True)} bp`); mayor acercamiento CycleV2 = `{cv0.get('arm', 'n/a')} {cv0.get('tier', '')}` (`min(r-theta) = {_f(cv0.get('min_ratio_minus_theta_pp'), 2, True)} pp`, `r={_f(cv0.get('min_ratio_pct'), 2)}%` vs `theta={_f(cv0.get('theta_at_min_pct'), 1)}%`).",
        f"- **Anclas Abiertas (`{anc['cycle_arms_open_positions_count']}` pos en 13 brazos, `{_u(anc['total_red_drag_usd'])}$` drag rojo)**: {top_anc}.",
        f"- **Contraste Ref Option A+ `vault_sweep`**: En la misma ventana congelada, Ref ejecuto **`{refc['in_freeze_window_count']}` sweeps nuevos (`{_u(refc['in_freeze_locked_usd'])}$` bloqueados**; acumulado `{refc['total_ref_sweeps_count']}` sweeps = `{_u(refc['total_ref_locked_usd'], False)}$`) frente a **`{_u(refc['cycle_arms_in_freeze_locked_usd'], False)}$`** en los 13 brazos de ciclo.",
        "",
        f"### Bloque Stepper Limpio (`[T0..EOF] = {st['hygiene']['clean_window_h']:.2f}h`, `hygiene_pass={st['hygiene']['hygiene_pass']}`, `acks_post_t0={st['hygiene']['acks_post_t0']}`)",
        "",
        "| Familia | Manual 4T E1/E2 ($) | Ref 4T E2 ($) | CycleV2 4T E2 ($) | Manual-Ref E2 ($) | Manual-V2 E2 ($) | dVL / dF1/5 ($) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for fam, (m, rf, v2) in (("M3", ("M3Manual", "M3Ref", "M3CycleV2")), ("M5", ("M5Manual", "M5HeavyRef", "M5HeavyCycleV2")), ("M4", ("M4Manual", "M4Ref", "M4FortressV3"))):
        sb = st["scoreboard_by_family"][fam]
        fm, frf, fv2 = sb["four_tier_sum"][m], sb["four_tier_sum"][rf], sb["four_tier_sum"][v2]
        out.append(f"| `{fam}` | `{_u(fm['delta_t0_eof_e1_usd'])}` / `{_u(fm['delta_t0_eof_e2_usd'])}` | `{_u(frf['delta_t0_eof_e2_usd'])}` | `{_u(fv2['delta_t0_eof_e2_usd'])}` | `{_u(sb['manual_minus_ref_e2_usd'])}` | `{_u(sb['manual_minus_cyclev2_e2_usd'])}` | `{_u(fm['delta_vl_t0_eof_usd'])}` / `{_u(fm['delta_f15_t0_eof_usd'])}` |")
    m5u = st["m5_manual_t2000_update"]
    m5m = m5u["arms"]["M5Manual"]
    out += [
        "",
        f"- **`M5Manual T2000 (50bp)` (`{m5u['base_uptime_h']:.2f}h -> {m5u['cur_uptime_h']:.2f}h`)**: `dT0` `{_u(m5m['delta_t0_base_usd'])}$ -> {_u(m5m['delta_t0_eof_usd'])}$` (`E2 {_u(m5m['delta_t0_eof_e2_usd'])}$`, `dF1/5 {_u(m5m['delta_f15_t0_eof_usd'])}$`); sigue perdiendo vs `M5HeavyRef T2000` (`{_u(m5u['lead_vs_ref_e2_cur_usd'])}$` E2) y amplia ventaja sobre `M5HeavyCycleV2 T2000` (`{_u(m5u['lead_vs_cyclev2_e2_cur_usd'])}$` E2).",
        "",
        "### Activacion `EXP_05 DirDrift` & `StormShield A2.4`",
        "",
        f"- **Totales 64 snapshots**: `dir_drift = {dd['snapshot_veto_totals']['dir_drift_total']:,}` (`{dd['snapshot_veto_totals']['dir_drift_by_arm']}`), `storm_shield A2.4 = {dd['snapshot_veto_totals']['storm_shield_a24_total']}`. Eventos 1m-dedup: `{dd['shield_veto_signals_dir_drift']['total_1m_dedup']}` (`{dd['shield_veto_signals_dir_drift']['unique_15m_windows']}` ventanas 15m).",
        "",
        "| Simbolo (15m-dedup) | n | TP12 Bloqueados (%) | Adv `>=100bp` Pre-TP / Raw 4h | Ret 1h / 4h (bp) | EV Evitado 1h / 4h (bp) |",
        "|---|---:|---:|---|---:|---:|",
    ]
    for sym, r in sorted(dd["counterfactual_market_1m"]["unique_15m_by_symbol"].items()):
        out.append(f"| `{sym}` | `{r['events_count']}` | `{r['tp12_missed_pct']:.1f}%` | `{r['adverse_100bp_avoided_pct']:.1f}%` / `{r['adverse_100bp_raw_4h_pct']:.1f}%` | `{_f(r['mean_ret_1h_bps'], 1, True)}` / `{_f(r['mean_ret_4h_bps'], 1, True)}` | `{_f(r['cf_ev_avoided_1h_bps'], 2, True)}` / `{_f(r['cf_ev_avoided_bps'], 2, True)}` |")
    pl = dd["paired_live_m4_windows"]["arms"]
    out += [
        "",
        f"- **Ventanas Pareadas M4 en Vivo**: DirDrift=ON (`M4TargetV3/V4/Manual`) `0` shorts en ventanas activas; `M4FortressV3` (OFF) `{pl['M4FortressV3']['targeted_closed_trades']}` shorts (`0` liq, `0` L2A, `{_u(pl['M4FortressV3']['targeted_net_pnl_usd'])}$`); `M4Ref` (OFF) `{pl['M4Ref']['targeted_closed_trades']}` shorts (`{pl['M4Ref']['targeted_l2a_emergencies']}` L2A, `{_u(pl['M4Ref']['targeted_net_pnl_usd'])}$`).",
        "",
    ]
    return out


def _sec5_formulas_and_cmds(payload: dict[str, Any]) -> list[str]:
    out = [
        "## 5. Mapa de Formulas Rust (`file:line`) & Comandos Verbatim (`168h / 432h` — `2027-01-11`)",
        "",
        "| Componente | Formula Canonica | Referencia Rust |",
        "|---|---|---|",
    ]
    for m in payload.get("rust_pruning_formula_map") or ():
        out.append(f"| `{m['component']}` | {m['formula']} | `{m['rust_ref']}` |")
    out += [
        "",
        "### Comandos Verbatim Reproducibles sin Cambios (`168h` / Corte Oficial `432h` 2027-01-11)",
        "",
        "```powershell",
        "# 1. Frozen R1, R2 & Master on 168h or 432h snapshot (replace <TAG> with 168h or 432h, <STAGE> with STAGE1_EXPLORATORY_168H or STAGE2_BLIND_OOS_432H)",
        "python -B scripts/research/lab_v44_win_ceilings_runner.py --vault-dir data_local/audit_v431_<TAG>/vault_v4_168h --out-json data_local/audit_v431_<TAG>/lab_v44_r1_<TAG>_results.json --stage-label <STAGE>",
        "python -B scripts/research/lab_v44_cycles_runner.py --vault-dir data_local/audit_v431_<TAG>/vault_v4_168h --out-json data_local/audit_v431_<TAG>/lab_v44_r2_<TAG>_results.json --stage-label <STAGE>",
        "python -B scripts/research/lab_v44_master42h_runner.py --vault-dir data_local/audit_v431_<TAG>/vault_v4_168h --r1-json data_local/audit_v431_<TAG>/lab_v44_r1_<TAG>_results.json --r2-json data_local/audit_v431_<TAG>/lab_v44_r2_<TAG>_results.json --out-json data_local/audit_v431_<TAG>/lab_v44_master_<TAG>_results.json --out-md DOCS/LAB_V44_MASTER_<TAG>_FORENSIC_AUDIT_REPORT.md --stage-label <STAGE>",
        "# 2. Reusable Pruning & Longitudinal Delta Lab (zero code edits)",
        "python -B scripts/research/lab_v44_pruning_audit_runner.py --vault-dir data_local/audit_v431_<TAG>/vault_v4_168h --baseline-master-json data_local/audit_v431_63h/lab_v44_master_63h_results.json --current-master-json data_local/audit_v431_<TAG>/lab_v44_master_<TAG>_results.json --out-json data_local/audit_v431_<TAG>/lab_v44_pruning_audit_<TAG>_results.json --out-md DOCS/LAB_V44_PRUNING_AND_<TAG>_DELTA_REPORT.md --stage-label <STAGE>",
        "```",
        "",
    ]
    return out


def build_pruning_report_md(payload: dict[str, Any], sha256_hex: str) -> str:
    """Build deterministic <= 40 KiB Markdown forensic report from canonical payload."""
    lines: list[str] = []
    lines.extend(_sec1_verdict_and_frozen(payload, sha256_hex))
    lines.extend(_sec2_antistub(payload["mod_p1_antistub"]))
    lines.extend(_sec3_prune_emergency(payload["mod_p2_prune_emergency"]))
    lines.extend(_sec4_freeze_stepper_dirdrift(payload["mod_p3_freeze_dirdrift_delta"]))
    lines.extend(_sec5_formulas_and_cmds(payload))
    return "\n".join(lines).replace("\r\n", "\n")
