"""VORTEX-ALFA-4.4 — Consolidated 88.79h Forensic Synthesis Report Builder.

Generates `DOCS/AUDIT_V431_88H_FORENSIC_SYNTHESIS_REPORT.md` (<= 28 KiB, pure LF,
UTF-8 without BOM) deterministically from the 88.79h delta audit JSON payload.
Strictly separates [EMPIRICAL_REAL_88H], [COUNTERFACTUAL_E8], [MODEL_PROXY],
and [INFERENCE] with zero placeholders and zero Gate-2 forbidden tokens.
"""

from __future__ import annotations

from typing import Any


def _usd(val: Any, sign: bool = True, dec: int = 2) -> str:
    """Format finite float as USD string with optional explicit sign."""
    v = float(val or 0.0)
    if sign:
        return f"+${v:,.{dec}f}" if v >= 0 else f"-${abs(v):,.{dec}f}"
    return f"${v:,.{dec}f}" if v >= 0 else f"-${abs(v):,.{dec}f}"


def _sec1_verdict_and_evolution(p: dict[str, Any]) -> list[str]:
    """Build Section 1: Cold executive verdict & 42.48h -> 63.18h -> 88.79h table."""
    fd = p["frozen_runners_digest"]
    m42, m63, m88 = fd["master_42h"], fd["master_63h"], fd["master_88h"]
    p63, p88 = fd["pruning_63h"], fd["pruning_88h"]
    fl = p["mod_m4m_unfreeze_opta"]["falsified_lines_r1_r4_r5_check"]
    r1_88, r4_88, r5_88 = (
        fl["r1_win_ceilings"]["h88"],
        fl["r4_pa01_queue_aborts"]["h88"],
        fl["r5_zombies_bz02_f15"]["h88"],
    )
    r4_63, r5_63 = fl["r4_pa01_queue_aborts"]["h63"], fl["r5_zombies_bz02_f15"]["h63"]
    up88 = float(m88["uptime_h"])
    rem_432 = float(p["official_cut_hours"]) - up88
    rem_168 = 168.0 - up88
    return [
        "## 1. Veredicto Ejecutivo `88.79h` (`NO-TOUCH`, `K = 0`) & Evolucion `42.48h -> 63.18h -> 88.79h`",
        "",
        f"- **Dictamen Frio `[EMPIRICAL_REAL_88H]` + `[INFERENCE]`**: **`{m88['passing_t_crit']}/17`** pares alcanzan `t_crit = {p['t_crit_v4']:.4f}` "
        f"(`max|t_NW6| = {m88['max_abs_t_nw_lag6']:.4f}` en `M3T1-M3Ref`, `max|t_auto| = {m88['max_abs_t_nw_auto']:.4f}`). "
        f"Produccion **`{p['no_touch_production']}`** permanece estrictamente **`NO-TOUCH`** hasta el corte oficial **`{p['official_cut_clt']}`** "
        f"(`{p['official_cut_hours']:.0f} h`, faltan `{rem_432:.2f} h`; `{rem_168:.2f} h` al chequeo intermedio `168 h`). `K = {p['k_budget_spent']}` (`M_cum_live = {p['m_cum_live']}`).",
        "- **Lectura Estrategica 63h -> 88h**: (1) Ola 3 `L2A` (`+8` `STRKUSDT Short`) revirtio `L2A` acumulado vs contrafactual de `+$25.46` a **`-$214.99`** E1; "
        "(2) `M4Manual T2000` desbloqueo `2` ciclos (`26 -> 28`) via rally `STRK`, pero su ventaja es un espejismo confundido (`MIRAGE`); "
        "(3) `Option A+` bloqueo `+$42.77` VL con `$0.00` Taker vs `0` flushes `CycleV2`; (4) SRE `memory.stat` confirma `86.6%` page cache limpio (`LOW_RISK`).",
        "",
        "| Dimension / Metrica (`[EMPIRICAL_REAL_88H]`) | `42.48h` (Base) | `63.18h` (Delta 1) | `88.79h` (Actual) | Lectura `42h -> 88h` |",
        "|---|---:|---:|---:|---|",
        f"| `uptime_h` / `pulses` | `{m42['uptime_h']:.2f}h` / `{m42['pulse_seq']:,}` | `{m63['uptime_h']:.2f}h` / `{m63['pulse_seq']:,}` | **`{m88['uptime_h']:.2f}h` / `{m88['pulse_seq']:,}`** | `+{m88['pulse_seq']-m63['pulse_seq']:,}` pulsos (`+25.60h`) |",
        f"| `trades` / `open_positions` | `{m42['trades_count']:,}` / `{m42['total_open_positions']}` | `{m63['trades_count']:,}` / `{m63['total_open_positions']}` | **`{m88['trades_count']:,}` / `{m88['total_open_positions']}`** | `+{m88['trades_count']-m63['trades_count']:,}` tr / `+{m88['total_open_positions']-m63['total_open_positions']}` op |",
        f"| `cycles_global` / `cert` | `{m42['cycles_global']}` / `{m42['cert_passed']}/{m42['cert_total']}` | `{m63['cycles_global']}` / `{m63['cert_passed']}/{m63['cert_total']}` | **`{m88['cycles_global']}` / `{m88['cert_passed']}/{m88['cert_total']} PASS`** | `+2` cyc (`M4Manual T2000`) |",
        f"| `drift_e8` / `truncated_tail` | `{m42['global_max_abs_drift_e8']}` / `{m42['truncated_tail_lines']}` | `{m63['global_max_abs_drift_e8']}` / `{m63['truncated_tail_lines']}` | **`{m88['global_max_abs_drift_e8']} (64/64)` / `{m88['truncated_tail_lines']} (0 mid)`** | Snapshot vivo tolerado |",
        f"| `R1` Win Ceilings (`dedup`) | `SCAR_LOCK` (`{m42['r1_dedup_n']:,}`, `-3.78bp`) | `SCAR_LOCK` (`{m63['r1_dedup_n']:,}`, `-3.59bp`) | **`SCAR_LOCK` (`{m88['r1_dedup_n']:,}`, `{r1_88['run_10_20_e1_bps']:.2f}bp`, `t={r1_88['run_10_20_t_nw']:.2f}`)** | `FALSADO_CONFIRMA_F07` (`0/6`) |",
        f"| `R2` Cycles / Stepper (`V3` reb) | `UNDERPOWERED` (`61.9%`, `T0 19.5h`) | `UNDERPOWERED` (`83.3%`, `T0 40.2h`) | **`UNDERPOWERED` (`92.9%`, `T0 65.8h`)** | `V3` empeora (`-$171.01`) |",
        f"| `R3` Universos (`M4R-M3R`) | `ALIVE_WAIT` (`-$221.33`, exS `+$31.39`) | `ALIVE_WAIT` (`-$217.80`, exS `+$1.57`) | **`ALIVE_WAIT` (`-$300.99`, exS `+$8.36`)** | `STRK` domina (`Sm-Lg +6.74pp`) |",
        f"| `R4` `PA-01` (`n`, `E1`, relax) | `SCAR_LOCK` (`11,496`, `-5.88bp`, `0/12`) | `SCAR_LOCK` (`{r4_63['n']:,}`, `{r4_63['e1_bps']:.2f}bp`, `0/12`) | **`SCAR_LOCK` (`{r4_88['n']:,}`, `{r4_88['e1_bps']:.2f}bp`, `{r4_88['relax_pass_str']}`)** | `PROTECTIVE_ABORT` firme |",
        f"| `R5` Zombis (`>=8h`, `F1/5`) | `SCAR_LOCK` (`439`, `0` resc, `$98.36`) | `SCAR_LOCK` (`{r5_63['closed_ge_8h']}`, `{r5_63['rescued']}` resc, `${r5_63['f15_live_usd']:.2f}`) | **`SCAR_LOCK` (`{r5_88['closed_ge_8h']}`, `{r5_88['rescued']}` resc, `${r5_88['f15_live_usd']:.2f}`)** | `100%` false cuts, `0/3` gates |",
        f"| `AntiStub (L0)` cl / op / EOF+BC01 | `n/a` (pre-pruning lab) | `{p63['antistub_closed']}` / `18` (`-$14.70` / `+$8.34`) | **`{p88['antistub_closed']}` / `17` (`+$0.83` / `+$21.59`)** | `MIXED_BC01_POS_HYPER_HURTS` |",
        f"| `PruneEmergency` `L2A / L2B` | `15 (-$395.50)` / `12 (-$33.77)` | `{p63['l2a_count']} ({_usd(p63['l2a_e1_usd'], False)})` / `{p63['l2b_count']} ({_usd(p63['l2b_e1_usd'], False)})` | **`{p88['l2a_count']} ({_usd(p88['l2a_e1_usd'], False)})` / `{p88['l2b_count']} ({_usd(p88['l2b_e1_usd'], False)})`** | L2A vs CF **`{_usd(p88['l2a_saved_vs_cf_e1_usd'])}`** |",
        "| Deltas Familia `M3 / M5 / M4` | Baseline `42.48h` | `-$38.92 / -$30.98 / -$123.38` (`-$193.28`) | **`-$59.17 / -$112.97 / -$169.87` (`-$342.01`)** | `M4` liderado por Ola 3 `L2A` |",
        f"| `max|t_NW6|` (`t_auto`) | `{m42['max_abs_t_nw_lag6']:.4f}` (`{m42['max_abs_t_nw_auto']:.4f}`) | `{m63['max_abs_t_nw_lag6']:.4f}` (`{m63['max_abs_t_nw_auto']:.4f}`) | **`{m88['max_abs_t_nw_lag6']:.4f}` (`{m88['max_abs_t_nw_auto']:.4f}`)** | **`0/17 >= 4.1806`** (`NO-TOUCH`) |",
        "",
    ]


def _sec2_w3_l2a_strk(p: dict[str, Any]) -> list[str]:
    """Build Section 2: Wave 3 L2A STRK autopsy, cooldown, siblings, L2B & n_eff."""
    w3 = p["mod_w3_l2a_strk"]
    ch = w3["wave3_strk_chronology"]
    sub = ch["by_subwave"]
    w3a, w3b, w3t = sub["wave3a_0548z"], sub["wave3b_0638z"], ch["wave3_total"]
    sf = ch["cumulative_l2a_sign_flip"]
    c63, p15, c88 = sf["at_63h_n15"], sf["prior_n15_revalued_at_88h"], sf["at_88h_n23"]
    ps = w3["paired_survivors_m4f3_v3_v4"]
    sibs, peers, cs = ps["l2a_off_siblings"], ps["l2a_on_peers"], ps["contrast_summary"]
    cd = w3["cooldown_30m_reentry_autopsy"]
    rt = cd["retrapped_0814z_long_highlight"]
    t1k_map = {x["arm"]: x for x in rt["t1000_positions"]}
    nf = w3["n_eff_and_l2b_f08_update"]
    eden = nf["eden_wave_summary"]
    u1 = w3["r3_u1_ex_strk_ex_thin_88h"]
    sm_lg = u1["m4ref_small_vs_large_gap"]
    w3_arm = ch["by_arm"]
    return [
        "## 2. Autopsia Quirurgica Ola 3 `L2A` (`STRKUSDT`), Cooldown `30m`, Supervivencia `M4F3/V3/V4`, `L2B` (`F-08`) & `n_eff`",
        "",
        f"- **Correccion Empirica de Lado `[EMPIRICAL_REAL_88H]`**: Los **`+{w3t['count']}`** nuevos disparos `L2A` de Ola 3 "
        f"(sub-ola 3A `05:48:09Z` `{w3a['count']}` ev + sub-ola 3B `06:38:16Z` `{w3b['count']}` ev; "
        f"`M4Ref={w3_arm['M4Ref']['count']}` [`{_usd(w3_arm['M4Ref']['e1_usd'], False)}` E1 / `{_usd(w3_arm['M4Ref']['e2_usd'], False)}` E2], "
        f"`M4Target01={w3_arm['M4Target01']['count']}` [`{_usd(w3_arm['M4Target01']['e1_usd'], False)}` E1 / `{_usd(w3_arm['M4Target01']['e2_usd'], False)}` E2]) "
        f"fueron **`100% STRKUSDT Short`** (`Short={ch['wave3_side_counts']['Short']}, Long={ch['wave3_side_counts']['Long']}`) durante un rally short-squeeze, **NO Long**. "
        f"Join `TID-02` `1:1 = True` (`unmatched=0`); verificacion `E0 >= E1 >= E2 = True` (`p88_crosscheck exact = {sf['p88_crosscheck']['exact_match_e1_e8']}`).",
        "",
        "| Segmento `L2A` (`H43-09`) | n | `E0` ($) | `E1` Real ($) | `E2` L5 ($) | Slip E2 | `>20% / >100%` (Max L5) | CF `[COUNTERFACTUAL_E8]` | Ahorro vs CF `E1 / E2` ($) |",
        "|---|---:|---:|---:|---:|---:|---|---:|---:|",
        f"| Sub-ola 3A (`05:48:09Z` Short) | `{w3a['count']}` | `{_usd(w3a['e0_usd'], False)}` | `{_usd(w3a['e1_usd'], False)}` | `{_usd(w3a['e2_usd'], False)}` | `${w3a['slip_usd']:.2f}` | `{w3a['breaches_gt_20pct']}/{w3a['breaches_gt_100pct']}` (`{w3a['max_clip_to_l5_ratio']:.3f}x`) | `{_usd(w3a['cf_net_usd'])}` (`6/6 TP`) | `{_usd(w3a['saved_vs_cf_e1_usd'])}` / `{_usd(w3a['saved_vs_cf_e2_usd'])}` |",
        f"| Sub-ola 3B (`06:38:16Z` Short) | `{w3b['count']}` | `{_usd(w3b['e0_usd'], False)}` | `{_usd(w3b['e1_usd'], False)}` | `{_usd(w3b['e2_usd'], False)}` | `${w3b['slip_usd']:.2f}` | `{w3b['breaches_gt_20pct']}/{w3b['breaches_gt_100pct']}` (`{w3b['max_clip_to_l5_ratio']:.3f}x`) | `{_usd(w3b['cf_net_usd'])}` (`2/2 TP`) | `{_usd(w3b['saved_vs_cf_e1_usd'])}` / `{_usd(w3b['saved_vs_cf_e2_usd'])}` |",
        f"| **Ola 3 Total (`63h -> 88h`)** | **`{w3t['count']}`** | **`{_usd(w3t['e0_usd'], False)}`** | **`{_usd(w3t['e1_usd'], False)}`** | **`{_usd(w3t['e2_usd'], False)}`** | **`${w3t['slip_usd']:.2f}`** | **`{w3t['breaches_gt_20pct']}/{w3t['breaches_gt_100pct']}` (`{w3t['max_clip_to_l5_ratio']:.3f}x`)** | **`{_usd(w3t['cf_net_usd'])}` (`8/8 TP`)** | **`{_usd(w3t['saved_vs_cf_e1_usd'])}` / `{_usd(w3t['saved_vs_cf_e2_usd'])}`** |",
        f"| Acum `63h` (`n=15`) | `{c63['count']}` | `{_usd(c63['e0_usd'], False)}` | `{_usd(c63['e1_usd'], False)}` | `{_usd(c63['e2_usd'], False)}` | `${c63['slip_usd']:.2f}` | `{c63['breaches_gt_20pct']}/{c63['breaches_gt_100pct']}` (`{c63['max_clip_to_l5_ratio']:.3f}x`) | `{_usd(c63['cf_net_usd'], False)}` (`5 TP,4 Liq`) | **`{_usd(c63['saved_vs_cf_e1_usd'])}`** / `{_usd(c63['saved_vs_cf_e2_usd'])}` |",
        f"| Prev `n=15` revaluado `@88h` | `{p15['count']}` | `{_usd(p15['e0_usd'], False)}` | `{_usd(p15['e1_usd'], False)}` | `{_usd(p15['e2_usd'], False)}` | `${p15['slip_usd']:.2f}` | `{p15['breaches_gt_20pct']}/{p15['breaches_gt_100pct']}` (`{p15['max_clip_to_l5_ratio']:.3f}x`) | `{_usd(p15['cf_net_usd'], False)}` (`6 TP,4 Liq`) | `{_usd(p15['saved_vs_cf_e1_usd'])}` / `{_usd(p15['saved_vs_cf_e2_usd'])}` |",
        f"| **Acum `88.79h` (`n=23`, FLIP)** | **`{c88['count']}`** | **`{_usd(c88['e0_usd'], False)}`** | **`{_usd(c88['e1_usd'], False)}`** | **`{_usd(c88['e2_usd'], False)}`** | **`${c88['slip_usd']:.2f}`** | **`{c88['breaches_gt_20pct']}/{c88['breaches_gt_100pct']}` (`{c88['max_clip_to_l5_ratio']:.3f}x`)** | **`{_usd(c88['cf_net_usd'], False)}` (`14 TP,4 Liq`)** | **`{_usd(c88['saved_vs_cf_e1_usd'])}` / `{_usd(c88['saved_vs_cf_e2_usd'])}`** |",
        "",
        f"- **Contraste Pareado en Vivo (`L2A OFF` vs `L2A ON`) `[EMPIRICAL_REAL_88H]`**: `M4FortressV3 / M4TargetV3 / M4TargetV4` (`L2A = OFF`) mantuvieron intacto el `STRK Long` del 24-Dic en **`{cs['siblings_total_open_longs']}/12`** portafolios (`MAE {sibs['M4FortressV3']['max_mae_bps']:,.1f} bp`, `min_dist_liq {sibs['M4FortressV3']['min_dist_liq_pct']:.2f}%`, actual `{sibs['M4FortressV3']['min_liq_dist_now_pct']:.2f}%`, **`{cs['siblings_new_liqs_63_to_88']}` liqs nuevas**), con delta 4T `63h->88h` medio de **`{_usd(cs['siblings_mean_delta_e_mtm_usd'])}`** (`M4F3 {_usd(sibs['M4FortressV3']['delta_e_mtm_63_to_88_usd'])}`, `M4V3 {_usd(sibs['M4TargetV3']['delta_e_mtm_63_to_88_usd'])}`, `M4V4 {_usd(sibs['M4TargetV4']['delta_e_mtm_63_to_88_usd'])}`) frente al derrumbe de `M4Ref` (**`{_usd(peers['M4Ref']['delta_e_mtm_63_to_88_usd'])}`**) y `M4Target01` (**`{_usd(peers['M4Target01']['delta_e_mtm_63_to_88_usd'])}`**) — ventaja pareada de `+$88.82` y `+$99.85` sin `L2A`.",
        f"- **Autopsia Cooldown `30m` & Re-atrapamiento `08:14:11Z` `[EMPIRICAL_REAL_88H]`**: Cooldown respetado **`100%`** (`{cd['slots_audited']}/8` slots, `min = {cd['min_reentry_delay_mins']:.2f}m`, `med = {cd['median_reentry_delay_mins']:.2f}m`). Post-cooldown cerraron **`{cd['post_cooldown_closed_count']}`** trades `STRK` rentables (**`{_usd(cd['post_cooldown_closed_net_usd'])}`**), pero el rebote re-atrapo **`{cd['post_cooldown_open_count']}`** abiertas (`{cd['post_cooldown_open_long_count']} Long / {cd['post_cooldown_open_short_count']} Short`, uPnL `{_usd(cd['post_cooldown_open_upnl_usd'], False)}`, neto post-cooldown `{_usd(cd['post_cooldown_net_mtm_usd'])}`): a las **`08:14:11Z`** cayeron `{rt['count']}` `STRKUSDT Long` (`{_usd(rt['sum_upnl_usd'], False)}` uPnL, `MAE {t1k_map['M4Ref']['mae_bps']:.1f} bp`, `min_dist_liq {t1k_map['M4Ref']['min_dist_liq_pct']:.2f}%`), destacando `M4Ref T1000` (`{_usd(t1k_map['M4Ref']['upnl_usd'], False)}`, `tid={t1k_map['M4Ref']['trade_id']}`) y `M4Target01 T1000` (`{_usd(t1k_map['M4Target01']['upnl_usd'], False)}`, `tid={t1k_map['M4Target01']['trade_id']}`).",
        f"- **Primer `near_liq` No-STRK (`EDENUSDT Long`) & `n_eff` `[EMPIRICAL_REAL_88H]` + `[INFERENCE]`**: `+{eden['blackbox_count']}` nuevas blackboxes `1 Hz` en **`{eden['symbol']} {eden['side']}`** (`16:30:44Z`, `Tier200` en `M4F3/V3/V4`, `peak_sigma_60s={eden['features_1hz']['peak_sigma_60s_bps']:.2f}bp`, `rho={eden['features_1hz']['peak_hawkes_rho']:.4f}`, `dOI_60m={eden['bv07_oi']['d_oi_m60_to_trig_pct']:+.2f}%`, `min_L1=${eden['features_1hz']['min_l1_usd']:.2f}`): **`{eden['survived_count']}/3` sobrevivieron** (`{eden['liquidations_count']}` liqs). Esto eleva `n_eff` de `{nf['n_eff_63h']} -> {nf['n_eff_88h']} < 5` (`uncensored={nf['n_eff_uncensored_88h']}`): sigue **`{nf['status']}`** `[INFERENCE]`.",
        f"- **`L2B` (`SCAR_LOCK_F08`) & `R3-U1` (`Full / Ex-STRK / Ex-THIN`)**: `L2B` pasa de `{nf['l2b_63h_count']} -> {nf['l2b_88h_count']}` (`+{nf['l2b_new_count']}` en `1000PEPEUSDT Long` `M4Ref T100/200` `-$2.04/-$4.06` y `APTUSDT Long` `M5HeavyRef T100/200` `-$0.39/-$0.39`; `{nf['l2b_liqs_avoided']}` liqs evitadas, E1 `{_usd(nf['l2b_e1_usd'], False)}`, **`{_usd(nf['l2b_saved_vs_cf_e1_usd'])}`** vs CF -> **`{nf['f08_status']}`**). En `R3-U1`: `ALL_23` pasa de `{_usd(u1['ALL_23']['Full']['total_mtm_usd'], False)}` (`Full`) a **`{_usd(u1['ALL_23']['Ex-STRK']['total_mtm_usd'])}`** (`Ex-STRK`) y **`{_usd(u1['ALL_23']['Ex-THIN']['total_mtm_usd'])}`** (`Ex-THIN`); `UNIVERSE_18 (M4)` pasa de `{_usd(u1['UNIVERSE_18']['m4_family']['Full']['total_mtm_usd'], False)}` a **`{_usd(u1['UNIVERSE_18']['m4_family']['Ex-STRK']['total_mtm_usd'])}`** (`Ex-STRK`) / **`{_usd(u1['UNIVERSE_18']['m4_family']['Ex-THIN']['total_mtm_usd'])}`** (`Ex-THIN`); `M4Ref-M3Ref` `{_usd(u1['pairs_88h']['M4Ref-M3Ref']['full_usd'])} -> {_usd(u1['pairs_88h']['M4Ref-M3Ref']['ex_strk_usd'])}` Ex-STRK (`{_usd(u1['pairs_88h']['M4Ref-M3Ref']['ex_thin_usd'])}` Ex-THIN); `M4F3-M3V2` `{_usd(u1['pairs_88h']['M4F3-M3V2']['full_usd'])} -> {_usd(u1['pairs_88h']['M4F3-M3V2']['ex_strk_usd'])}` Ex-STRK; gap `M4Ref` Sm-Lg `+{sm_lg['pct_w0_gap_pp']:.2f} pp` (`STRK` explica `{sm_lg['strk_gap_share_pct']:.1f}%`).",
        "",
    ]


def _sec3_m4m_opta_duel(p: dict[str, Any]) -> list[str]:
    """Build Section 3: M4Manual T2000 unfreeze, anti-mirage deconfounding & Option A+ duel."""
    m4 = p["mod_m4m_unfreeze_opta"]
    c27, c28 = m4["m4manual_t2000_cycles_27_28"]["cycles"]
    cwrap = m4["m4manual_t2000_cycles_27_28"]
    t1124 = m4["old_strk_long_tid1124_autopsy"]
    t2040 = t1124["tid_2040_open_88h"]
    fl5 = m4["flush_l5_stress_e0_e1_e2_and_cf"]
    f27, f28, fcomb = fl5["cyc27"], fl5["cyc28"], fl5["combined"]
    dc = m4["deconfounding_m4manual_t2000"]
    rd, da, db = dc["raw_differentials"], dc["a_wave1_liq_and_liq_debt"], dc["b_l2a_absence_vs_m4ref"]
    dv, dz = dc["c_exp05_dirdrift_and_volcap_vetoes"], dc["d_zero_liq_stepper_controls_and_ex_strk"]
    op = m4["option_a_plus_vs_cyclev2_delta"]
    cv2_top = op["cyclev2_freeze_diagnostics"]["closest_approaches_top5"][0]
    vs = m4["v4_vs_v3_and_sec33_dossier"]
    v43, sv3, st1 = vs["v4_vs_v3_longitudinal"], vs["sec33_v3_dossier"], vs["sec33_t1_dossier"]
    fl = m4["falsified_lines_r1_r4_r5_check"]
    return [
        "## 3. Desbloqueo `M4Manual T2000` (`Cyc 26 -> 28`), Deconfounding Anti-Espejismo & Duelo `Option A+` vs `CycleV2 / V3 / V4 / T1`",
        "",
        f"### 3.1 Anatomia `RC-01/02`, Destino `STRK Long tid=1124` & Estres `H43-09` (`all_rc01_exact = {cwrap['all_rc01_identities_exact']}`)",
        "",
        "| Ciclo (`M4Manual T2000`) | Hora UTC (Elapsed) | Reds | OpGain ($) | RedCost ($) | TakerFee | `dVL` ($) | `RC-02` Min / Peak | `E0 / E1 / E2` (`H43-09`) | Max L5 | CF `[COUNTERFACTUAL_E8]` (`E1 / E2`) |",
        "|---|---|---:|---:|---:|---:|---:|---|---|---:|---|",
        f"| **Cyc `#27`** | `06:35:00Z` (`{c27['cycle_elapsed_h']:.2f}h`) | `{c27['reds_closed']}` | `${c27['cycle_op_gain_usd']:.2f}` | `${c27['actual_red_cost_usd']:.2f}` | `${c27['taker_fee_paid_at_flush_usd']:.2f}` | **`+${c27['net_swept_to_vault_usd']:.4f}`** | `-$84.59 / +$10.31` | `-$78.44 / -$79.94 / -$88.04` | **`{f27['max_clip_to_l5_ratio']:.2f}x`** | `{_usd(f27['saved_vs_cf_e1_usd'])}` / `{_usd(f27['saved_vs_cf_e2_usd'])}` |",
        f"| **Cyc `#28`** | `11:05:32Z` (`{c28['cycle_elapsed_h']:.2f}h`) | `{c28['reds_closed']}` | `${c28['cycle_op_gain_usd']:.2f}` | `${c28['actual_red_cost_usd']:.2f}` | `${c28['taker_fee_paid_at_flush_usd']:.2f}` | **`+${c28['net_swept_to_vault_usd']:.4f}`** | `-$24.86 / +$10.07` | `-$6.26 / -$6.91 / -$7.01` | `{f28['max_clip_to_l5_ratio']:.2f}x` | `{_usd(f28['saved_vs_cf_e1_usd'])}` / `{_usd(f28['saved_vs_cf_e2_usd'])}` |",
        f"| **Total `27+28`** | `VL ${cwrap['vl_before_usd']:.2f}->${cwrap['vl_after_usd']:.2f}` | **`{fcomb['legs_count']}`** | `${c27['cycle_op_gain_usd']+c28['cycle_op_gain_usd']:.2f}` | `${c27['actual_red_cost_usd']+c28['actual_red_cost_usd']:.2f}` | `${c27['taker_fee_paid_at_flush_usd']+c28['taker_fee_paid_at_flush_usd']:.2f}` | **`+${cwrap['vl_delta_usd']:.4f}`** | `F1/5 ${cwrap['f15_63h_usd']:.2f}->${cwrap['f15_88h_usd']:.2f}` | **`{_usd(fcomb['e0_usd'], False)} / {_usd(fcomb['e1_usd'], False)} / {_usd(fcomb['e2_usd'], False)}`** | **`{fcomb['max_clip_to_l5_ratio']:.2f}x`** | **`{_usd(fcomb['saved_vs_cf_e1_usd'])}` / `{_usd(fcomb['saved_vs_cf_e2_usd'])}`** |",
        "",
        f"- **Autopsia `tid=1124` (`STRK Long`, `[EMPIRICAL_REAL_88H]`)**: Abierta el 24-Dic (`MAE {t1124['mae_bps']:,.1f} bp`, uPnL `{_usd(t1124['state_63h_exact']['upnl_usd'], False)}` a 63h, peor `-$80.77`), recupero `+$56.46` durante el short-squeeze de `STRK` y cerro en **Cyc `#27`** a **`{_usd(t1124['net_usd'], False)}`** (`hold {t1124['hold_h_at_close']:.2f}h`; resto de patas `#27`: `ALGO -$7.31`, `EDEN -$8.38`, `PENDLE -$21.14`, `SOL -$18.53`, `XLM -$7.90`); `tid=2005` (`08:14Z`) cerro en **Cyc `#28`** (`-$3.03` junto a `EDEN -$3.88`), pero el brazo quedo re-atrapado en **`STRK Long tid={t2040['trade_id']}`** (`11:33:15Z`, **`{_usd(t2040['upnl_usd'], False)}`** abierta, `MAE {t2040['mae_bps']:.1f} bp`). "
        f"En `H43-09`: **`{fcomb['breaches_gt_20pct']}/8 >20%`** y **`{fcomb['breaches_gt_100pct']}/8 >100%`** L5 (max **`{fcomb['max_clip_to_l5_ratio']:.2f}x`** en `PENDLEUSDT Long`, `-$21.14 -> -$28.81` E2, slip total `${fcomb['slip_usd']:.2f}`); el contrafactual forward (`2 TP, 6 Open`, `-$206.30`) ahorra **`{_usd(fcomb['saved_vs_cf_e1_usd'])}`** E1 / **`{_usd(fcomb['saved_vs_cf_e2_usd'])}`** E2 por timing del squeeze, no por alfa estructural.",
        "",
        f"### 3.2 Deconfounding Anti-Espejismo (`{dz['anti_mirage_verdict']}` `[INFERENCE]`)",
        "",
        "| Canal de Confusion (`[EMPIRICAL_REAL_88H]`) | `M4Manual - M4Ref` (`T2000 / 4T`) | `M4Manual - M4F3` (`T2000 / 4T`) | Mecanismo Exacto (`E8`) |",
        "|---|---:|---:|---|",
        f"| **Diferencial Bruto `88.79h`** | `{_usd(rd['m4manual_minus_m4ref']['t2000_88h_usd'])}` / `{_usd(rd['m4manual_minus_m4ref']['four_tier_88h_usd'])}` | `{_usd(rd['m4manual_minus_m4f3']['t2000_88h_usd'])}` / `{_usd(rd['m4manual_minus_m4f3']['four_tier_88h_usd'])}` | `t_NW6 = +1.00` / `+1.26` (`< 4.1806`) |",
        f"| (a) Ola 1 Liq / Liq-Debt | `$0` vs `$0` (`0` liqs) | **`{_usd(da['m4m_minus_m4f3_ex_liq_t2000_usd'])}` / `{_usd(da['m4m_minus_m4f3_ex_liq_4t_usd'])}`** (ex-liq) | `M4F3` cargo `${da['by_arm']['M4FortressV3']['liq_debt_t2000_usd']:.2f}` T2k / `${da['by_arm']['M4FortressV3']['liq_debt_4t_usd']:.2f}` 4T vs `$0` `M4M` |",
        f"| (b) Ausencia `L2A` (`M4Ref`) | **`{_usd(db['m4m_minus_m4ref_ex_l2a_t2000_usd'])}` / `{_usd(db['m4m_minus_m4ref_ex_l2a_4t_usd'])}`** (ex-L2A) | `n/a` (`M4F3 L2A=OFF`) | `M4Ref`: `{db['m4ref_l2a_total']['count_4t']}` L2A (`{_usd(db['m4ref_l2a_total']['net_4t_usd'], False)}`) + `{db['m4ref_l2b_chronic_separate']['count_4t']}` L2B (`{_usd(db['m4ref_l2b_chronic_separate']['net_4t_usd'], False)}`) |",
        f"| (c) `EXP_05 DirDrift` + `VolCap` | `+7,695` DirDrift 4T (`+3,680` T2k) | `+1,051` VolCap 4T (`+443` T2k) | `M4M` acum `{dv['m4manual_4t']['dir_drift_88h']:,}` DirDrift & `{dv['m4manual_4t']['vol_cap_88h']:,}` VolCap |",
        f"| (d) Controles Stepper Puros (`M3`/`M5`) | `M3M-M3R`: `{_usd(dz['m3manual_minus_m3ref']['full_4t_usd'])}` full / **`{_usd(dz['m3manual_minus_m3ref']['t0_eof_e2_4t_usd'])}`** T0 E2 | `M5M-M5R`: `{_usd(dz['m5manual_minus_m5heavyref']['full_4t_usd'])}` full / **`{_usd(dz['m5manual_minus_m5heavyref']['t0_eof_e2_4t_usd'])}`** T0 E2 | En `0` liqs / `0` L2A, Stepper pierde siempre |",
        f"| (e) Corte **`Ex-STRK` (`4T`)** | **`{_usd(dz['ex_strk_m4m_minus_m4ref']['ex_strk_delta_usd'])}`** (`STRK +$285.01`) | **`{_usd(dz['ex_strk_m4m_minus_m4f3']['ex_strk_delta_usd'])}`** (`STRK +$309.95`) | **Inversion total de signo sin `STRK`** |",
        "",
        "### 3.3 Duelo `Option A+` vs `CycleV2`, Redundancia `V4 == V3`, Dossier `V3/T1` & Confirmacion `R1/R4/R5`",
        "",
        f"- **Duelo `Option A+` vs `CycleV2` (`63h -> 88h`) `[EMPIRICAL_REAL_88H]`**: `Option A+` (`Ref`) ejecuto **`+{op['new_sweeps_count']}` sweeps** (`M5Ref T2k $20.25`, `M3Ref T200 $2.09`, `M3Ref T2k $20.43`) bloqueando **`+${op['new_vl_usd']:.4f}` VL** con **`$0.00` Taker** (acum **`{op['cumulative_sweeps_count']}` sweeps = `${op['cumulative_vl_usd']:.2f}` VL**), frente a **`{op['cyclev2_arms']['total_new_flushes_63h_to_88h']}` flushes nuevos** y **`dVL = $0.00`** en `CycleV2` (acum `3` flushes = `${op['cyclev2_arms']['total_vl_88h_usd']:.2f}`; mas cercano: `{cv2_top['arm']} {cv2_top['tier']}` `r = {cv2_top['min_ratio_pct']:.2f}%` vs `theta = {cv2_top['theta_at_min_pct']:.0f}%`, gap `+{cv2_top['min_ratio_minus_theta_pp']:.2f} pp`).",
        f"- **Redundancia `M4TargetV4 == M4TargetV3` & Dossier Sec. 3.3**: Tras `88.79h`, `M4V4 - M4V3 = +$0.0000` en Large (`Tier1000/2000` identicos bit-a-bit) y `0` ciclos en Small (`4T +${v43['four_tier_diff_v4_minus_v3_usd']:.4f}` -> `{v43['verdict']}`). `TargetV3` profundiza perdidas: `M3V3-M3Ref = {_usd(sv3['m3targetv3_minus_m3ref']['diff_4t_88h_usd'])}` (`t=-1.68`), `M5V3-M5Ref = {_usd(sv3['m5heavytargetv3_minus_m5heavyref']['diff_4t_88h_usd'])}` (`t=-1.13`), rebote **`{sv3['target_v3_rebound_grand_total']['legs_touched_tp_88h']}/{sv3['target_v3_rebound_grand_total']['legs_total']}` (`{sv3['target_v3_rebound_grand_total']['rebound_pct_88h']:.1f}%`)** = `${sv3['target_v3_rebound_grand_total']['rebound_missed_88h_usd']:.2f}` perdidos. `Target01`: `M3T1-M3Ref = {_usd(st1['m3target01_minus_m3ref']['diff_4t_88h_usd'])}` (`t=-2.35`), `M5T1-M5Ref = {_usd(st1['m5heavytarget01_minus_m5heavyref']['diff_4t_88h_usd'])}`, `M4T1-M4Ref = {_usd(st1['m4target01_minus_m4ref']['diff_4t_88h_usd'])}` (**`{_usd(st1['m4target01_minus_m4ref']['ex_strk_88h_usd'])}`** Ex-STRK).",
        f"- **Falsificacion `R1 / R4 / R5` (`{fl['overall_verdict']}`, `any_reversal = {fl['any_reversal_sign']}`)**: `R1` (`n={fl['r1_win_ceilings']['h88']['dedup_n']:,}`, `run_10_20 -3.18bp t=-6.60`, `tp_p8 -2.53bp t=-7.03`, `0/6`), `R4` (`PA-01 n={fl['r4_pa01_queue_aborts']['h88']['n']:,}`, `wf_mo15 -1.94bp`, `E1 -5.94bp`, `0/12`), `R5` (`>=8h n={fl['r5_zombies_bz02_f15']['h88']['closed_ge_8h']}`, `14` resc, `100%` false cuts, `F1/5 ${fl['r5_zombies_bz02_f15']['h88']['f15_live_usd']:.2f}`, `0/3`).",
        "",
    ]


def _sec4_sre_memstat(p: dict[str, Any]) -> list[str]:
    """Build Section 4: SRE cgroup memory.stat audit & 168h/432h projections."""
    sre = p["mod_sre_memstat"]
    ms = sre["cgroup_memory_stat_parsed"]
    mb, mm, mp = ms["memory_stat_bytes"], ms["memory_stat_mib"], ms["share_of_current_pct"]
    rk = sre["memory_high_832_risk_assessment"]
    pr = sre["disk_and_ram_projections_168h_432h"]
    ps = sre["ps_rss_breakdown"]
    ols = sre["rss_series_ols_0_to_88h"]
    xc = ols["ps_vs_series_crosscheck"]
    an_d, an_f = pr["ram_anon_cgroup"]["delta_63h_to_88h"], pr["ram_anon_cgroup"]["full"]
    ef_d, ef_f = pr["ram_eng_plus_feed_rss"]["delta_63h_to_88h"], pr["ram_eng_plus_feed_rss"]["full"]
    h5_d, h5_f = pr["ram_host_5proc_total_rss"]["delta_63h_to_88h"], pr["ram_host_5proc_total_rss"]["full"]
    dk = pr["disk_vault_and_root"]
    oth_b = mb["pagetables"] + mb["kernel_stack"] + mb["other_kernel_unaccounted_bytes"]
    oth_m = mm["pagetables"] + mm["kernel_stack"] + mm["other_kernel_unaccounted"]
    oth_p = mp["pagetables_pct"] + mp["kernel_stack_pct"] + mp["other_kernel_unaccounted_pct"]
    procs = {x["role"]: x for x in ps["processes"]}
    return [
        f"## 4. Auditoria SRE `memory.stat` (`{ms['memory_current_mib']:.2f} / {ms['memory_high_mib']:.0f} MiB`) & Proyecciones `168h / 432h`",
        "",
        f"- **Desglose Exacto Cgroup `vortex-alfa4-168h.service` (`{ms['utc_str']}`) `[EMPIRICAL_REAL_88H]`**: `MemoryHigh = {ms['memory_high_mib']:.0f} MiB`, `MemoryMax = {ms['memory_max_mib']:.0f} MiB`, `headroom = {rk['headroom_to_memory_high_mib']:.2f} MiB`; host `free -m` = `{ms['free_m']['mem_available_mib']:,} / {ms['free_m']['mem_total_mib']:,} MiB` libres, `swap = {ms['memory_swap_current_bytes']} B`.",
        "",
        "| Componente `memory.stat` | Bytes Exactos | MiB | `%` de `current` | Lectura Tecnica (`[EMPIRICAL_REAL_88H]`) |",
        "|---|---:|---:|---:|---|",
        f"| **`memory.current`** | **`{ms['memory_current_bytes']:,}`** | **`{ms['memory_current_mib']:.2f}`** | `100.00%` | `{ms['memory_current_mib']/ms['memory_high_mib']*100:.2f}%` de `MemoryHigh (832 MiB)` |",
        f"| `anon` (RAM real cgroup) | `{mb['anon']:,}` | **`{mm['anon']:.2f}`** | **`{mp['anon_pct']:.2f}%`** | Solo `{rk['anon_pct_of_memory_high']:.2f}%` de `832 MiB` |",
        f"| `file` (page cache total) | `{mb['file']:,}` | **`{mm['file']:.2f}`** | **`{mp['file_pct']:.2f}%`** | Cache limpia de escritura secuencial JSONL |",
        f"| `inactive_file` (reclamable) | `{mb['inactive_file']:,}` | **`{mm['inactive_file']:.2f}`** | **`{mp['inactive_file_pct']:.2f}%`** | **`= {ms['inactive_file_to_vault_exact_ratio']:.4f}x`** baul exacto (`{ms['vault_exact_mib']:.2f} MiB`) |",
        f"| `slab` / `sock` | `{mb['slab']:,}` / `{mb['sock']:,}` | `{mm['slab']:.2f}` / `{mm['sock']:.2f}` | `{mp['slab_pct']:.2f}%` / `{mp['sock_pct']:.2f}%` | Metadata FS + buffers TCP/WS |",
        f"| `pagetables+stack+other` | `{oth_b:,}` | `{oth_m:.2f}` | `{oth_p:.2f}%` | `active_file = {mb['active_file']:,} B` (`0.00%`) |",
        f"| **`memory.swap.current`** | **`{ms['memory_swap_current_bytes']}`** | **`0.00`** | `0.00%` | Cero swapping en cgroup y host |",
        "",
        f"- **Aislamiento Cgroup & Validacion `ps` vs Serie `[EMPIRICAL_REAL_88H]`**: El cgroup `168h` contiene exclusivamente `feeder ({procs['feeder']['rss_mib']:.2f} MiB) + engine ({procs['engine']['rss_mib']:.2f} MiB) + bash ({procs['bash_wrapper']['rss_mib']:.2f} MiB) =` **`{ps['cgroup_168h_3proc_rss_mib']:.2f} MiB`** ps RSS (`72.14 MiB` anon + `21.69 MiB` `.so`/bin compartidos). `web ({procs['web']['rss_mib']:.2f} MiB, High=160M)` y `telegram ({procs['telegram']['rss_mib']:.2f} MiB, High=96M)` corren en cgroups separados (`5-proc = {ps['total_5proc_rss_mib']:.2f} MiB`). Crosscheck `ps` vs `feeder_rss_series`: `eng {xc['engine_ps_kib']:,} KiB (diff={xc['engine_diff_kib']})`, `feed {xc['feeder_ps_kib']:,} KiB (diff={xc['feeder_diff_kib']})`, **`exact_match = {xc['exact_match']}`**; cobertura `regime_1m` `{ols['regime_1m_pulse_coverage']['max_pulse_seq']:,}/{ols['regime_1m_pulse_coverage']['expected_pulse_seq']:,}` (`64/64`, `0` huecos; `40` WS reconnects). OLS `63->88h`: `eng +{ols['engine_rss']['delta_63h_to_88h']['slope_kib_per_h']:.2f}`, `feed +{ols['feeder_rss']['delta_63h_to_88h']['slope_kib_per_h']:.2f} KiB/h` (`R^2={ols['feeder_rss']['delta_63h_to_88h']['r2']:.3f}`).",
        f"- **Veredicto de Riesgo `[MODEL_PROXY]`**: **`{rk['risk_tier']}`**. Al ritmo de escritura en disco (`{dk['rate_incremental_63_88_mib_per_h']:.2f}–{dk['rate_cumulative_mib_per_h']:.2f} MiB/h`), el page cache tocara `832 MiB` en **`~{rk['hours_until_page_cache_touches_high_cum_rate']:.2f}–{rk['hours_until_page_cache_touches_high']:.2f} h`**, momento en que Linux descartara `inactive_file` limpio con `0` swap (`{rk['expected_kernel_action_at_832mib']}`); sin embargo **`reclaim_without_throttling_proven = {rk['reclaim_without_throttling_proven']}`** hasta cruzar `832 MiB` empiricamente.",
        "",
        f"| Recurso (`[MODEL_PROXY]` Corte `{p['official_cut_clt']}`) | Actual `88.79h` | Proy `168h` (`Delta / Full`) | Proy `432h` (`Delta / Full`) | Margen vs Limite |",
        "|---|---:|---:|---:|---|",
        f"| `cgroup anon` (`vortex-alfa4-168h`) | `{an_d['current_mib']:.2f} MiB` | `{an_d['proj_168h_mib']:.1f} / {an_f['proj_168h_mib']:.1f} MiB` | **`{an_d['proj_432h_mib']:.1f} / {an_f['proj_432h_mib']:.1f} MiB`** | `<< 832 MiB` (`{an_d['pct_of_memory_high_432h']:.1f}%–{an_f['pct_of_memory_high_432h']:.1f}%`) |",
        f"| `engine + feeder` RSS | `{ef_d['current_mib']:.2f} MiB` | `{ef_d['proj_168h_mib']:.1f} / {ef_f['proj_168h_mib']:.1f} MiB` | `{ef_d['proj_432h_mib']:.1f} / {ef_f['proj_432h_mib']:.1f} MiB` | Headroom `637–690 MiB` |",
        f"| Host `5-proc` RSS total | `{h5_d['current_mib']:.2f} MiB` | `{h5_d['proj_168h_mib']:.1f} / {h5_f['proj_168h_mib']:.1f} MiB` | `{h5_d['proj_432h_mib']:.1f} / {h5_f['proj_432h_mib']:.1f} MiB` | `<< 1,905 MiB` RAM host |",
        f"| Disco Baul (`/` `13.0 GiB` libres) | `{dk['vault_current_mib']:.2f} MiB` | `{dk['proj_168h_inc_gib']:.2f} / {dk['proj_168h_cum_gib']:.2f} GiB` | **`{dk['proj_432h_inc_gib']:.2f} / {dk['proj_432h_cum_gib']:.2f} GiB`** | **`{dk['root_avail_remaining_432h_cum_gib']:.2f}–{dk['root_avail_remaining_432h_inc_gib']:.2f} GiB (> 10.6 GiB)` libres** |",
        "",
    ]


def _sec5_bitacora_and_integrity(p: dict[str, Any]) -> list[str]:
    """Build Section 5: Forensic log H-01..H-22 & frozen runner suite integrity."""
    fd = p["frozen_runners_digest"]
    rows = [
        ("H-01", "17h->88h", "`R1` Techos `TakeProfitSv` (`BG-01`)", "`SCAR_LOCK F-07`: `n=1,233` dedup, `run_10_20 -3.18bp (t=-6.60)`, `tp_p8 -2.53bp (t=-7.03)`, `0/6` cond."),
        ("H-02", "19h->88h", "`R2` Fee cliff & `CycleV2` post-24h", "Cliff `2bp` (`75.7%` NP / `151.4%` VL, min `5bp`); `CycleV2` `3` flushes, `4/4` `babies_spared` TP `+$0.73` (`NET_HELPFUL`)."),
        ("H-03", "42h->88h", "Enigma `TargetV3 (+100bp)`", "Pierde `-$82.69` M3 / `-$88.32` M5 (`-$171.01`); **`39/42` (`92.9%`)** patas rojas rebotaron a TP (`+$93.43` perdidos)."),
        ("H-04", "42h->88h", "Redundancia `M4TargetV4 == M4TargetV3`", "`+$0.0000` en Large (`T1k/T2k`) y `0` ciclos Small tras `88.79h` (`4T +$0.24`); redundancia longitudinal confirmada."),
        ("H-05", "42h->88h", "`M5Manual T2000` fortuito", "`FORTUITOUS_PHASE_AND_PRE_T0`: pierde `-$17.35` E2 vs `M5Ref T2k` post-`T0` (`+$5.87` vs `+$22.21`)."),
        ("H-06", "42h->88h", "`R3` `STRKUSDT` doble latigazo & Sm/Lg", "`12` liqs Short (`-$650.84`) + Wave 2 Long; `M4Ref` Sm-Lg `+6.74 pp` explicado `116.7%` por `STRK`."),
        ("H-07", "63h->88h", "`L0 AntiStub / Hyper1200` & `BC-01`", "`17/17` abiertos `<15%` en Base (`0` Hyper); EOF directo `+$0.83`, con `BC-01` `+$21.59`; Bloque A `JUSTIFIED`."),
        ("H-08", "63h->88h", "`L2B` cronico (`>=24h`) `SCAR-LOCK F-08`", "`22` eventos (`-$66.73`), `0` liqs evitadas, `-$19.14` vs CF -> `F08_CONFIRMED_EX_STRK_BLIND_L2_HURTS_ZERO_LIQS`."),
        ("H-09", "42h->88h", "`R4` `PA-01` + `PA-02` + `BC-01`", "`16,340` `PA-01` (`wf_mo15 -1.94bp`, `E1 -5.94bp`, `0/12` `PROTECTIVE_ABORT`); `PA-02` `4.63x`; `>=8h` `2.65% -> 57.4%` vetos."),
        ("H-10", "42h->88h", "`R5` Censura derecha en zombis", "Cerrado `+$1,489.23` oculta `-$2,796.22` vivo (`-$1,306.99` unificado); `>=24h` `78.85%` sigue abierto."),
        ("H-11", "42h->88h", "`BZ-02` `BreakevenDecay` (`F12/F15`)", "`541/541` cerrados, `14` abiertos rescatados, `100%` false cuts, destruye `-$9.31..-$74.49` (`SCAR_LOCK_F12_F15`)."),
        ("H-12", "42h->88h", "`Fondo 1/5` simulacion 1-a-1", "`0/3` reglas pasan `REJECT_R5_GATE` (`vl_touched = $0.00`, pool vivo `$141.27`)."),
        ("H-13", "42h->88h", "`TID-02` sangria de funding", "`4,909` eventos, sangria bruta `$34.18`; cohorte `>=8h` concentra `42.25%` (`$14.44`)."),
        ("H-14", "63h->88h", "`EXP_05 DirDrift` mixto & `A2.4 = 0`", "`61,680` vetos `DirDrift` (protege `STRK` `+19.57bp` 1h; frena `PENDLE/ENA` `-8.00bp`); `StormShield A2.4 = 0`."),
        ("H-15", "63h->88h", "`Option A+` sweeps cero-Taker", "`12` `vault_sweep`s = `$73.38` VL con `$0.00` Taker mientras `13` brazos ciclo sufren congelamiento por anclas."),
        ("H-16", "42h->88h", "Higiene Stepper `T0` (`20/40/25/50 bp`)", "`93` cmds pre-`T0`, `0` post-`T0`, `65.81h` limpias (`hygiene_pass=True`); `M3/M5` pierden `-$49.38/-$58.87` E2 vs Ref."),
        ("H-17", "19h->88h", "Cert `17/17` + `drift_e8 = 0`", "`64/64` reconciliacion exacta, `BUG-01/TID-02 100%`, `truncated_tail = 8` (`0` mid-corrupt)."),
        ("H-18", "42h->88h", "Presupuesto RSS & Disco `432h`", "OLS `eng +11.0` / `feed +143.6 KiB/h`; disco `6.17–6.96 MiB/h` -> `2.67–2.94 GiB @ 432h` (`> 10.6 GiB` libres)."),
        ("**H-19**", "**`88.79h`**", "**Ola 3 `L2A` (`STRK Short`) & Cooldown**", "**`8/8` `STRK Short` (`05:48Z/06:38Z`, `8/8 HIT_TP`, `-$207.82` E1 / `-$210.81` E2) voltean `L2A` acum `+$25.46 -> -$214.99` E1; cooldown `30m` (`min 32.47m`) re-atrapa `STRK Long` (`08:14Z`, `-$61.71`); `L2A=OFF` (`M4F3/V3/V4`) `0` liqs (`-$0.26`).**"),
        ("**H-20**", "**`88.79h`**", "**`EDENUSDT Long` primer `near_liq` ex-STRK**", "**`+3` blackboxes `16:30:44Z` (`M4F3/V3/V4 T200`, `3/3` sobrevivieron, `0` liqs) -> `n_eff: 2 -> 4 < 5` (`UNDERPOWERED_N_EFF_LT_5`).**"),
        ("**H-21**", "**`88.79h`**", "**Desbloqueo `M4Manual T2k` & Anti-Espejismo**", "**`Cyc #27/#28` (`VL $6.01->$16.20`, `F1/5 $30.18->$37.27`, `tid=1124 -$16.67`, `H43-09 8.10x` `PENDLE`, CF `+$119.45` E1) es `MIRAGE_CONFOUNDED` (ex-liq `-$8.29`, ex-L2A `-$140.60`, ex-STRK `-$101.55/-$58.47`).**"),
        ("**H-22**", "**`88.79h`**", "**SRE `memory.stat` `86.6%` page cache**", "**`714.48 MiB` cgroup = `618.77 MiB` `inactive_file` (`1.0001x` baul) + `72.14 MiB` `anon` (`10.1%`, `0` swap) -> `LOW_RISK_CLEAN_PAGE_CACHE_DOMINATED` (`~16.9–19.0h` a `832 MiB`, `proven=False`; `432h` anon `124–177 MiB`).**"),
    ]
    out = [
        "## 5. Bitacora Forense Actualizada (`H-01..H-22`) & Integridad Suite Congelada (`168h / 432h`)",
        "",
        "| ID | Ventana | Eje Forense | Hallazgo Frio Consolidado (`[EMPIRICAL_REAL_88H]` / `[COUNTERFACTUAL_E8]` / `[MODEL_PROXY]` / `[INFERENCE]`) |",
        "|---|---|---|---|",
    ]
    for hid, win, axis, desc in rows:
        wfmt = win if win.startswith("**") else f"`{win}`"
        out.append(f"| {hid} | {wfmt} | {axis} | {desc} |")
    out.extend([
        "",
        "### 5.1 Integridad de los 4 Runners Congelados (`996837e`) & Readiness `168h / 432h`",
        "",
        f"- **Confirmacion Verbatim `[EMPIRICAL_REAL_88H]`**: Los `4` runners congelados en el commit base `996837e` "
        f"(`lab_v44_win_ceilings_runner.py`, `lab_v44_cycles_runner.py`, `lab_v44_master42h_runner.py`, `lab_v44_pruning_audit_runner.py`) "
        f"corrieron **sin modificaciones** sobre el snapshot vivo `88.79h` (`drift_e8 = 0` `64/64`, `truncated_tail = 8` tolerados en cola, `0` mid-corrupt) "
        f"y permanecen listos verbatim —junto a `audit_v431_88h_delta_runner.py`— para la auditoria intermedia **`168h`** y el corte oficial **`432h` (`{p['official_cut_clt']}`)**.",
        f"- **Hashes Canonicos `88.79h` (SHA-256)**: `R1` `{fd['r1_88h']['sha256'][:16]}` | `R2` `{fd['r2_88h']['sha256'][:16]}` | "
        f"`Master 88h` `{fd['master_88h']['sha256'][:16]}` | `Pruning 88h` `{fd['pruning_88h']['sha256'][:16]}` | "
        f"`Master 63h` `{fd['master_63h']['sha256'][:16]}` | `Master 42h` `{fd['master_42h']['sha256'][:16]}`.",
        "",
    ])
    return out


def build_synthesis_report_88h_md(payload: dict[str, Any], sha256_hex: str) -> str:
    """Render consolidated <=28 KiB forensic synthesis Markdown report for 88.79h."""
    meta = payload["meta"]
    hdr = [
        "# VORTEX-ALFA-4.4 — Auditoria Forense Consolidada `88.79h` (Sintesis Ejecutiva Multi-Agente)",
        "",
        f"> **Epistemic Gate**: `{payload['epistemic_tag']}` | **Corte Oficial**: `{payload['official_cut_clt']}` (`{payload['official_cut_hours']:.0f} h`) | "
        f"**Produccion**: `{payload['no_touch_production']}` **`NO-TOUCH`** | **CANONICAL_SHA256**: `{sha256_hex[:16]}` (`{sha256_hex}`) | "
        f"**run_id**: `{meta['run_id']}` (`{meta['engine_version']}`) | **uptime_h**: `{meta['uptime_h_88h']:.2f}h` (`pulse_seq = {meta['pulse_seq_88h']:,}`) | "
        f"**drift_e8**: `{meta['global_max_abs_drift_e8']} ({meta['portfolios_reconciled']}/64)` | **truncated_tail**: `{meta['total_truncated_tail_lines']} ({meta['corrupt_mid_lines_count']} mid-corrupt)`",
        "",
    ]
    lines: list[str] = []
    lines.extend(hdr)
    lines.extend(_sec1_verdict_and_evolution(payload))
    lines.extend(_sec2_w3_l2a_strk(payload))
    lines.extend(_sec3_m4m_opta_duel(payload))
    lines.extend(_sec4_sre_memstat(payload))
    lines.extend(_sec5_bitacora_and_integrity(payload))
    return "\n".join(lines).replace("\r\n", "\n")


__all__ = ["build_synthesis_report_88h_md"]
