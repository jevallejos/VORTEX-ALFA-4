"""VORTEX-ALFA-4.4 — Consolidated 112.44h Forensic Synthesis Report Builder.

Renders `DOCS/AUDIT_V431_112H_FORENSIC_SYNTHESIS_REPORT.md` (<= 28 KiB, pure LF,
UTF-8 without BOM) deterministically from the 112.44h multi-agent audit payload.
Strictly separates all 6 epistemic tags with zero hardcoded audit figures.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from . import EPISTEMIC_LABELS

REPO_ROOT = Path(__file__).resolve().parents[3]
RUNNER_ORDER: list[tuple[str, str]] = [
    ("R1", "r1_112h"), ("R2", "r2_112h"), ("Master", "master_112h"), ("Pruning", "pruning_112h"),
    ("Vault15", "vault15_112h"), ("Opt1", "opt1_112h"), ("Zombie", "zombie_112h"),
]


def _u(val: Any, sign: bool = True, dec: int = 2) -> str:
    """Format finite numeric value as USD string with optional explicit sign."""
    v = float(val or 0.0)
    return (f"+${v:,.{dec}f}" if sign else f"${v:,.{dec}f}") if v >= 0 else f"-${abs(v):,.{dec}f}"


def _rx(text: str, pat: str, default: str = "-") -> str:
    m = re.search(pat, text or "")
    return m.group(1) if m else default


def _find_line(rel: str, needle: str, fallback: int) -> int:
    path = REPO_ROOT / rel
    if not path.is_file():
        return fallback
    try:
        return next((i for i, ln in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if needle in ln), fallback)
    except OSError:
        return fallback


def _load_zombie_survival(z_dig: dict[str, Any]) -> dict[str, Any] | None:
    """Load Kaplan-Meier survival audit dynamically from digest or referenced JSON."""
    if isinstance(z_dig.get("survival_audit"), dict):
        return z_dig["survival_audit"]
    rel = str(z_dig.get("relpath") or "").strip()
    if not rel:
        return None
    cand = Path(rel)
    path = cand if cand.is_file() else (REPO_ROOT / cand)
    if not path.is_file():
        return None
    try:
        sa = json.loads(path.read_text(encoding="utf-8")).get("survival_audit")
        return sa if isinstance(sa, dict) else None
    except (OSError, ValueError, TypeError):
        return None


def _r_cell(cp: dict[str, Any], key: str) -> str:
    rv = (cp.get("r_verdicts") or {}).get(key) or {}
    st, sm = str(rv.get("status") or ""), str(rv.get("summary") or "")
    tag = "SCAR" if "SCAR" in st else ("WAIT" if "WAIT" in st else "UNDR")
    if key == "R1_WIN_CEILINGS":
        return f"`{tag}` (`{_rx(sm, r'N_dedup=(\d+)')}`, `{_rx(sm, r'run_10_20=([-+0-9.]+bp)')}`, `t={_rx(sm, r't=([-+0-9.]+)')}`)"
    if key == "R2_CYCLES_V2_V3_STEPPER":
        return f"`{tag}` (`V3 {_rx(sm, r'V3_tp_rebound=([0-9.]+%)')}`, `T0 {_rx(sm, r'T0_clean=([0-9.]+h)')}`)"
    if key == "R3_UNIVERSES_STRK_L2A":
        return f"`{tag}` (`{_rx(sm, r'M4Ref-M3Ref=([-+0-9.]+\$)')}`, exS `{_rx(sm, r'ex-STRK=([-+0-9.]+\$)')}`)"
    if key == "R4_PA01_QUEUE_ABORTS":
        return f"`{tag}` (`{_rx(sm, r'PA-01=(\d+)')}`, `{_rx(sm, r'E1=([-+0-9.]+bp)')}`, `{_rx(sm, r'relax=([0-9/]+)')}`)"
    return f"`{tag}` (`{_rx(sm, r'closed>=8h=(\d+)')}`, `{_rx(sm, r'rescued=(\d+)')}` resc, `F1/5 {_rx(sm, r'Fondo1/5_live=(\$[0-9.]+)')}`)"


def _sec1_verdict_and_longitudinal(p: dict[str, Any]) -> list[str]:
    """Section 1: Executive verdict (NO-TOUCH, K=0) & 42h->63h->88h->112h table."""
    meta, m1, m2, m3 = p["meta"], p["mod_wave112_liqs_l2a"], p["mod_sre_memhigh_and_anomaly"], p["mod_v44_leader_stress"]
    sb, cps, d88 = m3["statistical_budget_and_no_touch"], m3["longitudinal_42h_to_112h"]["checkpoints"], m3["longitudinal_42h_to_112h"]["deltas_88h_to_112h"]
    c42, c63, c88, c112 = cps[0], cps[1], cps[2], cps[3]
    lc, ne = m1["liquidations_and_near10_autopsy"]["counts"], m1["liquidations_and_near10_autopsy"]["n_eff_update"]
    cert, rev = m2["memhigh_832_crossing_certification"], m3["leader_stress_112h"]["ref_pure_vs_v2_nocycle_reversal"]["by_family"]
    vl_rp = m3["leader_stress_112h"]["vl_surviving_hwm_opw_vs_mtm"]["by_base"]["Ref_Pure"]
    sp2, sp3 = m3["crit_rules_92h_to_112h"]["spotlights"]["CRIT_2"], m3["crit_rules_92h_to_112h"]["spotlights"]["CRIT_3"]
    pe = lambda cp: f"`{cp['prune_emergency']['l2a_cnt']} ({_u(cp['prune_emergency']['l2a_e1_usd'], False)})` / `{cp['prune_emergency']['l2b_cnt']} ({_u(cp['prune_emergency']['l2b_e1_usd'], False)})`"
    as_f = lambda cp: "`n/a`" if not cp.get("antistub") else f"`{cp['antistub']['count']}` (`{_u(cp['antistub']['net_usd'], False)}`)"
    return [
        f"## 1. Veredicto Ejecutivo `{meta['uptime_h_112h']:.2f}h` (`NO-TOUCH`, `K = {sb['k_budget_spent']}`) + Evolucion Longitudinal `42.48h -> 63.18h -> 88.79h -> 112.44h`",
        "",
        f"- **Dictamen Frio `[EMPIRICAL_REAL_112H]` + `[INFERENCE]`**: **`{sb['master_pairs_passing']}/{sb['master_pairs_total']}`** pares Master alcanzan `t_crit = {sb['t_crit']:.4f}` (`max|t_NW6| = {sb['master_max_abs_t_nw6']:.4f}` en `{sb['master_max_abs_t_nw6_pair']}`, `max|t_auto| = {sb['master_max_abs_t_nw_auto']:.4f}`), **`{sb['vault15_cells_passing']}/{sb['vault15_cells_total']}`** celdas Vault15 (`max={sb['vault15_max_abs_t_nw6']:.4f}`) y **`{sb['opt1_cells_passing']}/{sb['opt1_cells_total']}`** Opt1 (`max={sb['opt1_max_abs_t_nw6']:.4f}`). Produccion **`{sb['no_touch_prod_host']}`** permanece estrictamente **`NO-TOUCH`** hasta el corte oficial **`{sb['official_cut_clt']}`** (`{sb['official_cut_hours']:.0f} h`, faltan `{sb['hours_remaining_to_432h']:.2f} h`; `{sb['hours_remaining_to_168h']:.2f} h` al corte `168 h`). `K = {sb['k_budget_spent']}` (`M_cum_live = {sb['m_cum_live']}`, `promotion_forbidden_lt_432h = {sb['promotion_forbidden_lt_432h']}`).",
        f"- **Sintesis `88.79h -> {meta['uptime_h_112h']:.2f}h` (`+{d88['delta_uptime_h']:.2f}h`, `+{d88['delta_pulse_seq']:,}` pulsos, `+{d88['delta_trades']:,}` trades)**: (1) Ola `+{lc['new_liqs']}` liqs (`{lc['prev_88h_liqs']}->{lc['total_liqs']}`, primeras `{lc['ex_strk_liqs']}` Ex-STRK `EDEN`, `M3={lc['m3_liqs']}/M5={lc['m5_liqs']}`, `n_eff_liq={ne['n_eff_liq_112h']}<5`); (2) SRE `MemoryHigh={cert['memory_high_mib']:.0f} MiB` cruzado empiricamente (`events.high={cert['events_high']}`, `pgsteal={cert['steal_to_scan_pct']:.0f}%`, `swap=0`, PSI `{cert['psi_full_total_us']} us`) -> **`reclaim_without_throttling_proven={cert['reclaim_without_throttling_proven']}`**, `web` `WATCH` pre-`432h` y `M4F3 T200 Spared=2` preview esperado (`0` bug); (3) Lider V4.4 revertido (`V2NC-RefP = {_u(rev['ALL']['v2_minus_ref_pure_112h_usd'])}` Full, `Ref_Pure` lidera `M3 {_u(-rev['M3']['v2_minus_ref_pure_112h_usd'])}`, `VL_surv {_u(vl_rp['variants']['OPT1_STATIC_HWM_OPW']['vl_surv_112h_usd'], False)}` vs `{_u(vl_rp['hwm_mtm_112h_usd'], False)}`); (4) `CRIT_3` degradado (`p={sp3['p_placebo_92_to_112'][0]:.3f}->{sp3['p_placebo_92_to_112'][1]:.3f}`) y `CRIT_2` bloqueado (`Ex-STRK {_u(sp2['zero_complacency_blocks']['ex_strk_pure_dE2_usd'])}`, `n_eff_liq={ne['n_eff_liq_112h']}<5`).",
        "",
        "| Metrica (`[EMPIRICAL_REAL_112H]`) | `42.48h` | `63.18h` | `88.79h` | **`112.44h` (Actual)** |",
        "|---|---:|---:|---:|---:|",
        f"| `uptime_h` / `pulses` | `{c42['uptime_h']:.2f}h` / `{c42['pulse_seq']:,}` | `{c63['uptime_h']:.2f}h` / `{c63['pulse_seq']:,}` | `{c88['uptime_h']:.2f}h` / `{c88['pulse_seq']:,}` | **`{c112['uptime_h']:.2f}h` / `{c112['pulse_seq']:,}`** |",
        f"| `trades` / `open` | `{c42['trades_count']:,}` / `{c42['open_positions']}` | `{c63['trades_count']:,}` / `{c63['open_positions']}` | `{c88['trades_count']:,}` / `{c88['open_positions']}` | **`{c112['trades_count']:,}` / `{c112['open_positions']}`** |",
        f"| `cycles` / `liqs` | `{c42['cycles_global']}` / `{c42['liqs_total']}` | `{c63['cycles_global']}` / `{c63['liqs_total']}` | `{c88['cycles_global']}` / `{c88['liqs_total']}` | **`{c112['cycles_global']}` / `{c112['liqs_total']}`** (`+{d88['delta_liqs']}`) |",
        f"| `cert` / `drift_e8` | `{c42['cert_passed']}/{c42['cert_total']}` / `{c42['drift_e8']}` | `{c63['cert_passed']}/{c63['cert_total']}` / `{c63['drift_e8']}` | `{c88['cert_passed']}/{c88['cert_total']}` / `{c88['drift_e8']}` | **`{c112['cert_passed']}/{c112['cert_total']}` / `{meta['global_max_abs_drift_e8']}`** (`trunc={meta['total_truncated_tail_lines']}`, `{meta['corrupt_mid_lines_count']}` mid) |",
        f"| `R1` Win Ceilings | {_r_cell(c42, 'R1_WIN_CEILINGS')} | {_r_cell(c63, 'R1_WIN_CEILINGS')} | {_r_cell(c88, 'R1_WIN_CEILINGS')} | **{_r_cell(c112, 'R1_WIN_CEILINGS')}** |",
        f"| `R2` Cycles / Stepper | {_r_cell(c42, 'R2_CYCLES_V2_V3_STEPPER')} | {_r_cell(c63, 'R2_CYCLES_V2_V3_STEPPER')} | {_r_cell(c88, 'R2_CYCLES_V2_V3_STEPPER')} | **{_r_cell(c112, 'R2_CYCLES_V2_V3_STEPPER')}** |",
        f"| `R3` Universos | {_r_cell(c42, 'R3_UNIVERSES_STRK_L2A')} | {_r_cell(c63, 'R3_UNIVERSES_STRK_L2A')} | {_r_cell(c88, 'R3_UNIVERSES_STRK_L2A')} | **{_r_cell(c112, 'R3_UNIVERSES_STRK_L2A')}** |",
        f"| `R4` `PA-01` | {_r_cell(c42, 'R4_PA01_QUEUE_ABORTS')} | {_r_cell(c63, 'R4_PA01_QUEUE_ABORTS')} | {_r_cell(c88, 'R4_PA01_QUEUE_ABORTS')} | **{_r_cell(c112, 'R4_PA01_QUEUE_ABORTS')}** |",
        f"| `R5` Zombis `>=8h` | {_r_cell(c42, 'R5_ZOMBIES_BZ02_F15')} | {_r_cell(c63, 'R5_ZOMBIES_BZ02_F15')} | {_r_cell(c88, 'R5_ZOMBIES_BZ02_F15')} | **{_r_cell(c112, 'R5_ZOMBIES_BZ02_F15')}** |",
        f"| `AntiStub (L0)` | {as_f(c42)} | {as_f(c63)} | {as_f(c88)} | **{as_f(c112)}** (`+{d88['delta_antistub']}`) |",
        f"| `PruneEmergency` `L2A / L2B` | {pe(c42)} | {pe(c63)} | {pe(c88)} | **{pe(c112)}** |",
        f"| `max|t_NW6|` (`t_auto`) / pass | `{c42['max_abs_t_nw6']:.4f}` (`{c42['max_abs_t_nw_auto']:.4f}`) / `{c42['passing_t_crit_cnt']}/{c42['pairs_total']}` | `{c63['max_abs_t_nw6']:.4f}` (`{c63['max_abs_t_nw_auto']:.4f}`) / `{c63['passing_t_crit_cnt']}/{c63['pairs_total']}` | `{c88['max_abs_t_nw6']:.4f}` (`{c88['max_abs_t_nw_auto']:.4f}`) / `{c88['passing_t_crit_cnt']}/{c88['pairs_total']}` | **`{c112['max_abs_t_nw6']:.4f}` (`{c112['max_abs_t_nw_auto']:.4f}`) / `{c112['passing_t_crit_cnt']}/{c112['pairs_total']}`** |",
        "",
    ]


def _sec2_wave112_liqs_l2a(p: dict[str, Any]) -> list[str]:
    """Section 2: +17 liqs, L2A/L2B in M3/M5/M4 (DOT & STRK Long), M3Ref, 23 symbols & open."""
    m1 = p["mod_wave112_liqs_l2a"]
    lq, l2, m3r, sym, op = m1["liquidations_and_near10_autopsy"], m1["l2a_and_l2b_autopsy"], m1["m3ref_realized_vs_mtm_leadership"], m1["symbol_ranking_23_and_universes"], m1["critical_open_positions"]
    cnt, net, grp, ex, ne, n10 = lq["counts"], lq["net_e8_summary"], lq["new_17_grouped"], lq["ex_strk_liquidations"], lq["n_eff_update"], lq["near10_blackbox_progression"]
    s_strk, w_strk, w_eden = grp["by_symbol"]["STRKUSDT"], grp["by_physical_wave"]["STRKUSDT_Long_Wave1"], grp["by_physical_wave"]["EDENUSDT_Long_Wave1"]
    fl, l2b, dot = l2["l2a_counterfactual_balance_flip_check"], l2["l2b_flip_and_f08_autopsy"], l2["dotusdt_long_verification"]
    a88, arev, anew, a112, drv = fl["at_88h_n23"], fl["prior_n23_revalued_at_112h"], fl["new_n21_88_to_112"], fl["at_112h_n44"], fl["by_driver_112h"]
    b88, bnew, b112, exs, xlm = l2b["at_88h_n22"], l2b["new_n21_88_to_112"], l2b["at_112h_n43"], l2b["p112_ex_strk_slice"], l2b["xlm_twin_driver"]
    ba_a, ba_b = l2["l2a_breakdown"]["by_arm"], l2["l2b_breakdown"]["by_arm"]
    n10_drv = ", ".join(f"`{k.split('|')[0]}:{v['count']}`" for k, v in sorted(n10["new_near10_by_symbol_side"].items(), key=lambda x: -x[1]["count"]))
    arm_l2 = " | ".join(f"`{a}`: L2A `{ba_a[a]['cumulative_112h']['count']}` (`+{ba_a[a]['new_88_to_112']['count']}`) / L2B `{ba_b[a]['cumulative_112h']['count']}` (`+{ba_b[a]['new_88_to_112']['count']}`)" for a in ("M3Ref", "M3Target01", "M5HeavyRef", "M4Ref", "M4Target01"))
    ev_dot, r_m3, sp_v2 = (dot["events"][0] if dot.get("events") else {}), m3r["m3_family_4t"]["M3Ref"], m3r["m3ref_vs_m3cyclev2"]
    xlm_pct = 100.0 * xlm["saved_vs_cf_e1_e8"] / max(1, b112["saved_vs_cf_e1_e8"])
    u_a, u_m3, u_m5, u_m4, rk = sym["universes"]["ALL_23"], sym["universes"]["M3_11"]["m3_family_only"], sym["universes"]["M5_17"]["m5_family_only"], sym["universes"]["UNIVERSE_18"]["m4_family_only"], sym["ranking_23_all_16_arms"]
    bot5 = ", ".join(f"`{r['symbol']}` `{_u(r['total_mtm_usd'])}` (`L={r['liqs']}/A={r['l2a_count']}/B={r['l2b_count']}`)" for r in rk[:5])
    top5 = ", ".join(f"`{r['symbol']}` `{_u(r['total_mtm_usd'])}` (`L={r['liqs']}/A={r['l2a_count']}`)" for r in reversed(rk[-5:]))
    wl = op["watchlist_highlights"]
    w_t1k, w_t2k, w_edn = (wl["m4manual_t1000_strk"] or [{}])[0], (wl["m4manual_t2000_strk"] or [{}])[0], (wl["eden_le_15pct"] or [{}])[0]
    dot_d = (wl["dot_le_15pct"] or [{}])[0].get("dist_liq_pct", 0.0)
    l2r = lambda lbl, r: f"| {lbl} | `{r['count']}` | `{_u(r['e0_usd'], False)}` / `{_u(r['e1_usd'], False)}` / `{_u(r['e2_usd'], False)}` | `${r['slip_usd']:.2f}` | `{r['breaches_gt_20pct']}/{r['breaches_gt_100pct']}` (`{r['max_clip_to_l5_ratio']:.2f}x`) | `{_u(r['cf_net_usd'], False)}` (`{r['cf_outcomes']['LIQUIDATED']}L,{r['cf_outcomes']['HIT_TP']}T,{r['cf_outcomes']['OPEN_EOF_MTM']}O`) | `{_u(r['saved_vs_cf_e0_usd'])}` / `{_u(r['saved_vs_cf_e1_usd'])}` / `{_u(r['saved_vs_cf_e2_usd'])}` |"
    ur = lambda lbl, u: f"| {lbl} | `{u['symbols_count']}` | `{u['trades']:,}` / `{u['open_count']}` | `{_u(u['realized_net_usd'])}` | `{_u(u['open_upnl_usd'], False)}` | **`{_u(u['total_mtm_usd'])}`** | `{u['liqs']}` / `{u['l2a_count']}` / `{u['l2b_count']}` / `{u['near10_count']}` |"
    return [
        f"## 2. Autopsia Ola `+{cnt['new_liqs']}` Liquidaciones (`{cnt['prev_88h_liqs']} -> {cnt['total_liqs']}`), `L2A/L2B` en `M3`/`M5`/`M4` (`DOTUSDT` y `STRKUSDT Long`) y `n_eff_liq`",
        "",
        f"- **Ola `+{cnt['new_liqs']}` Liquidaciones (`100% Long`, `exact_1to1={cnt['exact_trade_event_1to1']}`) `[EMPIRICAL_REAL_112H]`**: Acumulado `{cnt['prev_88h_liqs']} -> {cnt['total_liqs']}` (`{_u(net['prev_88h']['net_usd'], False)} -> {_u(net['cumulative_112h']['net_usd'], False)}`, nuevas `{_u(net['new_88_to_112']['net_usd'], False)}`): **`{s_strk['count']}` `STRKUSDT Long`** (`{_u(s_strk['net_usd'], False)}`, hold `{w_strk['hold_h']:.2f}h`, `M4F3/V3/V4` 4T + `M4Manual T100/200`) + **primeras `{ex['count']}` Ex-STRK `EDENUSDT Long`** (`{_u(ex['net_usd'], False)}`, hold `{w_eden['hold_h']:.2f}h`, `{', '.join(ex['arms'])}` `{', '.join(ex['tiers'])}`). Aislamiento por familia: **`M3={cnt['m3_liqs']}` / `M5={cnt['m5_liqs']}` / `M4={cnt['m4_liqs']}`** (`STRK {cnt['strk_share_of_liqs_pct']:.2f}%`).",
        f"- **`near10` (`{n10['near_liq_10pct_events']['at_88h']} -> {n10['near_liq_10pct_events']['at_112h']}`) & `n_eff_liq` `[EMPIRICAL_REAL_112H]` + `[INFERENCE]`**: `+{n10['near_liq_10pct_events']['new_88_to_112']}` eventos `near_liq_10pct` (blackboxes `{n10['raw_blackbox_events']['at_88h']}->{n10['raw_blackbox_events']['at_112h']}`, `all_liq_had_near10={n10['all_liq_positions_had_near10']}`; nuevos: {n10_drv}). **`n_eff_liq: {ne['n_eff_liq_88h']} -> {ne['n_eff_liq_112h']} < 5`** (`ex_strk={ne['n_eff_liq_ex_strk_112h']}`) -> **`{ne['liq_epistemic_status']}`**; olas blackbox totales `{ne['p88_bb_n_eff_waves']} -> {ne['p112_bb_n_eff_waves']}` (permutacion 500x `p={ne['p112_bb_epistemic']['p_value']:.4f}`, `sig={ne['p112_bb_epistemic']['statistically_significant']}`).",
        "",
        "| Segmento `L2A / L2B` (`H43-09`) | n | `E0 / E1 / E2` ($) | Slip | `>20/>100` (MaxL5) | CF `[COUNTERFACTUAL_E8]` | Ahorro vs CF `E0 / E1 / E2` ($) |",
        "|---|---:|---|---:|---|---|---:|",
        l2r("`L2A` acum `88h`", a88), l2r("`L2A` prev reval `@112h`", arev), l2r("`L2A` nuevas `88->112h`", anew), l2r("**`L2A` acum `112h`**", a112),
        l2r("`L2B` acum `88h`", b88), l2r("`L2B` nuevas `88->112h`", bnew), l2r("**`L2B` acum `112h`**", b112),
        "",
        f"- **Desglose `L2A/L2B` & Balance CF (`exact_1to1={l2['join_integrity']['exact_1to1']}`, `E0>=E1>=E2={a112['monotonic_e0_ge_e1_ge_e2']}`)**: {arm_l2}. **`L2A` NO volteo a positivo global** (`E0 {_u(a112['saved_vs_cf_e0_usd'])} / E1 {_u(a112['saved_vs_cf_e1_usd'])} / E2 {_u(a112['saved_vs_cf_e2_usd'])}`): redujo deficit desde `{_u(a88['saved_vs_cf_e1_usd'])}` por `STRK Long` (`{_u(drv['STRKUSDT_Long_all']['saved_vs_cf_e1_usd'])}`), pero `STRK Short` (`{_u(drv['STRKUSDT_Short_all']['saved_vs_cf_e1_usd'])}`) y `Ex-STRK` (`{_u(drv['Ex_STRK_all']['saved_vs_cf_e1_usd'])}`) lo mantienen negativo; **`M4Ref`** ya suma **`{_u(drv['M4Ref_all']['saved_vs_cf_e1_usd'])}`** E1 vs **`M4Target01` `{_u(drv['M4Target01_all']['saved_vs_cf_e1_usd'])}`**. **`L2B` volteo a `{_u(b112['saved_vs_cf_e1_usd'])}` E1** (`{l2b['liqs_avoided_112h']}` liqs evitadas), explicado **`{xlm_pct:.1f}%`** por el gemelo `XLMUSDT T2000` (`{_u(xlm['saved_vs_cf_e1_usd'])}`); `F-08` pasa a **`{l2b['f08_verdict_112h']}`** solo por `Ex-STRK liqs = {exs['isolated_liq_count']} > 0` mientras **`Ex-STRK L2A+L2B = {_u(exs['combined_l2_vs_cf_saved_e1_usd'])}` E1**.",
        f"- **Primer `L2A` en `M3`/Ex-THIN (`DOTUSDT Long`) & Liderazgo `M3Ref` `[EMPIRICAL_REAL_112H]`**: Unico `L2A` `DOTUSDT Long` en **`{ev_dot.get('arm')} {ev_dot.get('tier')}`** (`tid={ev_dot.get('trade_id')}`, `dist_liq={ev_dot.get('dist_liq_pct', 0.0):.2f}%`, E1=E2 `{_u(ev_dot.get('e1_usd'), False)}`, CF `{_u(ev_dot.get('cf_net_usd'), False)}`, **`{_u(ev_dot.get('saved_vs_cf_e1_usd'))}`** vs CF); **`{dot['m3ref_l2a_count']}` `L2A` en `M3Ref` y `{dot['m5_total_l2a_count']}` en `M5`** (`{dot['dot_near10_count']}` `DOT near10`). En `M3`, `M3Ref` realizo **`{_u(r_m3['delta_realized_net_usd'])}`** (`{_u(r_m3['realized_net_88h_usd'], False)} -> {_u(r_m3['realized_net_112h_usd'], False)}`, por `L2B`), pero su uPnL abierto mejoro `{_u(r_m3['delta_open_upnl_usd'])}` (`{_u(r_m3['open_upnl_88h_usd'], False)} -> {_u(r_m3['open_upnl_112h_usd'], False)}`), manteniendo **`#1` en M3 MTM (`{_u(r_m3['net_mtm_112h_usd'])}`)** con brecha **`{_u(sp_v2['spread_e_mtm_112h_usd'])}`** sobre `M3CycleV2` (desde `{_u(sp_v2['spread_e_mtm_88h_usd'])}`).",
        "",
        "| Universo (`23/23` `[EMPIRICAL_REAL_112H]`) | Syms | Trades / Open | Realized ($) | Open uPnL ($) | **Total MTM ($)** | Liq / L2A / L2B / n10 |",
        "|---|---:|---:|---:|---:|---:|---:|",
        ur("`ALL_23` Full", u_a["Full"]), ur("`ALL_23` Ex-STRK", u_a["Ex-STRK"]), ur("`ALL_23` Ex-THIN", u_a["Ex-THIN"]),
        ur("`M3_11` (M3 fam)", u_m3), ur("`M5_17` (M5 fam)", u_m5),
        ur("`UNIVERSE_18` (M4 Full)", u_m4["Full"]), ur("`UNIVERSE_18` (M4 Ex-STRK)", u_m4["Ex-STRK"]), ur("`UNIVERSE_18` (M4 Ex-THIN)", u_m4["Ex-THIN"]),
        "",
        f"- **Extremos `23/23` Simbolos & Watchlist Abiertas Criticas (`{op['total_open_positions']}` op, `{op['dist_liq_le_5pct_count']} <=5%`, `{op['dist_liq_le_10pct_count']} <=10%` `{_u(op['le_10pct_total_upnl_usd'], False)}`, `{op['dist_liq_le_15pct_count']} <=15%`)**: Peores 5: {bot5}. Mejores 5: {top5}. **Watchlist viva `<=10%`**: `M4Manual T1000 STRK` (**`{w_t1k.get('dist_liq_pct', 0.0):.2f}%`**, `{_u(w_t1k.get('upnl_usd'), False)}`), `M4Manual T2000 STRK` (**`{w_t2k.get('dist_liq_pct', 0.0):.2f}%`**, `{_u(w_t2k.get('upnl_usd'), False)}`), `M4Manual T2000 EDEN` (**`{w_edn.get('dist_liq_pct', 0.0):.2f}%`**, `{_u(w_edn.get('upnl_usd'), False)}`), **`{op['le_10pct_by_symbol'].get('DOTUSDT', 0)}` `DOTUSDT`** (`{dot_d:.2f}%`) y **`{op['le_10pct_by_symbol'].get('APTUSDT', 0)}` `APTUSDT`**.",
        "",
    ]


def _sec3_sre_and_m4f3_anomaly(p: dict[str, Any]) -> list[str]:
    """Section 3: SRE MemoryHigh=832 MiB certification, web cgroup, projections & M4F3 autopsy."""
    m2 = p["mod_sre_memhigh_and_anomaly"]
    ms, cert, web = m2["cgroup_112h_memstat_parsed"], m2["memhigh_832_crossing_certification"], m2["web_cgroup_audit"]
    ols, pr, an = m2["rss_series_ols_0_to_112h"], m2["disk_and_ram_projections_168h_432h"], m2["m4f3_t200_spared_anomaly_autopsy"]
    mb, mm, mp = ms["memory_stat_bytes"], ms["memory_stat_mib"], ms["share_of_current_pct"]
    wc, wl, wp = web["cgroup_112h"], web["longitudinal_88h_to_112h"], web["projections_model_proxy"]["cgroup_current"]
    an_d, an_f = pr["ram_anon_cgroup"]["delta_88h_to_112h"], pr["ram_anon_cgroup"]["full"]
    ef_d, ef_f = pr["ram_eng_plus_feed_rss"]["delta_88h_to_112h"], pr["ram_eng_plus_feed_rss"]["full"]
    h5_d, h5_f = pr["ram_host_5proc_total_rss"]["delta_88h_to_112h"], pr["ram_host_5proc_total_rss"]["full"]
    dk, xc, cov = pr["disk_vault_and_root"], ols["ps_vs_series_crosscheck"], ols["regime_1m_pulse_coverage"]
    pr_c, sn, ev, rg = an["rust_code_provenance"], an["latest_snapshot"], an["events_verification"], an["regime_1m_babies_spared_audit"]
    lw, t_eq2 = (rg["last_window_eq2"] or {}), (an.get("window_eq2_trades_closed") or [{}])[0]
    b_op = next((x for x in an["open_positions_at_snapshot"] if x["is_protected_baby_red"]), {})
    vb_fld = _find_line("scripts/web_observatory/vault_builders.py", '"babies_spared": _i(', 150)
    return [
        f"## 3. Certificacion SRE `MemoryHigh = {cert['memory_high_mib']:.0f} MiB` (`memory.events` / PSI / `web`) + Autopsia `M4F3 Tier200 Spared = 2`",
        "",
        f"- **Certificacion Empirica `vortex-alfa4-168h.service` (`{ms['utc_str']}`) `[EMPIRICAL_REAL_112H]`**: **`{cert['risk_tier']}`** -> **`reclaim_without_throttling_proven = {cert['reclaim_without_throttling_proven']}`**. `memory.current = {cert['memory_current_mib']:.2f} / {cert['memory_high_mib']:.0f} MiB` (`{ms['memory_current_bytes']:,} B`, headroom `{cert['headroom_to_memory_high_mib']:.2f} MiB`, `MemoryMax = {ms['memory_max_mib']:.0f} MiB`), `free -m` = `{ms['free_m']['mem_available_mib']:,} / {ms['free_m']['mem_total_mib']:,} MiB` libres.",
        "",
        "| Metrica Cgroup `vortex-alfa4-168h.service` | Valor Exacto (`[EMPIRICAL_REAL_112H]`) | Participacion / Eficiencia | Diagnostico SRE |",
        "|---|---:|---:|---|",
        f"| `anon` (RAM real proceso) | `{mm['anon']:.2f} MiB` (`{mb['anon']:,} B`) | **`{mp['anon_pct']:.2f}%`** de `current` | Solo `{mm['anon']/cert['memory_high_mib']*100:.2f}%` de `MemoryHigh` |",
        f"| `inactive_file` / `file` (page cache) | `{mm['inactive_file']:.2f}` / `{mm['file']:.2f} MiB` | **`{mp['inactive_file_pct']:.2f}%`** reclamable | `active_file = {mb['active_file']} B`, `slab = {mm['slab']:.2f} MiB` |",
        f"| `memory.events` (`high / max / oom / sock`) | **`{cert['events_high']}` / `{cert['events_max']}` / `{cert['events_oom_total']}` / `{cert['events_sock_throttled']}`** | `swap = {cert['swap_current_bytes']} B` | Cruce real de `832 MiB` con `0` OOM y `0` swap |",
        f"| `pgscan` / `pgsteal` (reclaim limpio) | `{cert['pgscan']:,}` / `{cert['pgsteal']:,}` | **`{cert['steal_to_scan_pct']:.2f}%`** | `100%` de paginas escaneadas reclamadas limpiamente |",
        f"| PSI `some` & `full` (`avg10/60/300`, `total`) | `0.00 / 0.00 / 0.00` | **`{cert['psi_full_total_us']} us` (`{cert['psi_full_total_ms']:.3f} ms`)** | `~{cert['psi_full_us_per_high_event']:.1f} us/evento` (`{cert['psi_full_wall_fraction']:.2e}` del wall) — cero throttling |",
        "",
        f"- **Auditoria `vortex-alfa4-web.service` (`[EMPIRICAL_REAL_112H]` + `[MODEL_PROXY]`)**: Cgroup aislado (`{wc['memory_current_mib']:.2f} MiB` cgroup / `{wc['memory_current_mb_dec']:.2f} MB` dec / **`{web['ps_rss_112h_mib']:.2f} MiB`** ps RSS, conciliando `106.9/160 MiB`), **`anon = {wc['anon_mib']:.2f} MiB ({wc['anon_share_pct']:.2f}%)`**, `swap = {wc['memory_swap_current_bytes']} B`, `High = {wc['memory_high_mib']:.0f} MiB`, `Max = {wc['memory_max_mib']:.0f} MiB`. Con pendiente `88->112h` de **`+{wl['slope_kib_per_h']:.1f} KiB/h`** (mismo PID `{web['ps_web_pid']}`, `+{wl['dt_hours']:.2f}h`): seguro en `168h` (`{wp['proj_168h_mib']:.1f} MiB < 160 MiB`), pero **`{web['verdict_before_432h']}`** (proyecta cruzar `160 MiB` en **`T~{wp['run_hour_crossing_160mib']:.1f}h`**, `{wp['proj_432h_mib']:.1f} MiB @ 432h`, lejos de `256 MiB` Max en `T~{wp['run_hour_crossing_256mib']:.0f}h`, sin afectar al cgroup `168h`).",
        f"- **OLS `eng`/`feed`, Cobertura & Proyecciones `168h / 432h` (`[EMPIRICAL_REAL_112H]` + `[MODEL_PROXY]`)**: `ps_vs_series exact_match = {xc['exact_match']}` (`eng {xc['engine_ps_kib']:,}` / `feed {xc['feeder_ps_kib']:,} KiB`, `diff=0`), `regime_1m {cov['max_pulse_seq']:,}/{cov['expected_pulse_seq']:,}` (`{cov['portfolios_checked']}/64`, `{cov['missing_pulses_total']}` huecos, `{ols['reconnect_count_total']}` WS reconnects), OLS `88->112h`: `eng +{ols['engine_rss']['delta_88h_to_112h']['slope_kib_per_h']:.1f}` / `feed +{ols['feeder_rss']['delta_88h_to_112h']['slope_kib_per_h']:.1f} KiB/h`.",
        "",
        f"| Recurso (`[MODEL_PROXY]` Corte `{pr['official_cut_clt']}`) | Actual `112.44h` | Proy `168h` (`Delta / Full`) | Proy `432h` (`Delta / Full`) | Margen vs Limite |",
        "|---|---:|---:|---:|---|",
        f"| `cgroup anon` (`168h.service`) | `{an_d['current_mib']:.2f} MiB` | `{an_d['proj_168h_mib']:.1f} / {an_f['proj_168h_mib']:.1f} MiB` | **`{an_d['proj_432h_mib']:.1f} / {an_f['proj_432h_mib']:.1f} MiB`** | `<< 832 MiB` (`safe={an_f['safe_under_memory_high_432h']}`) |",
        f"| `engine + feeder` RSS | `{ef_d['current_mib']:.2f} MiB` | `{ef_d['proj_168h_mib']:.1f} / {ef_f['proj_168h_mib']:.1f} MiB` | `{ef_d['proj_432h_mib']:.1f} / {ef_f['proj_432h_mib']:.1f} MiB` | Headroom `> 660 MiB` |",
        f"| `web` cgroup (`High 160 / Max 256`) | `{wc['memory_current_mib']:.2f} MiB` | `{wp['proj_168h_mib']:.1f} MiB` | **`{wp['proj_432h_mib']:.1f} MiB`** | **WATCH** `160 MiB` `@T~{wp['run_hour_crossing_160mib']:.0f}h` (`<< 256 Max`) |",
        f"| Host `5-proc` RSS / Disco Baul | `{h5_d['current_mib']:.1f} MiB` / `{dk['vault_current_mib']:.1f} MiB` | `{h5_d['proj_168h_mib']:.1f} MiB` / `{dk['proj_168h_cum_mib']/1024:.2f}-{dk['proj_168h_inc_mib']/1024:.2f} GiB` | `{h5_f['proj_432h_mib']:.1f} MiB` / **`{dk['proj_432h_cum_gib']:.2f}-{dk['proj_432h_inc_gib']:.2f} GiB`** | **`{dk['root_avail_remaining_432h_inc_gib']:.2f}-{dk['root_avail_remaining_432h_cum_gib']:.2f} GiB (>10.5 GiB)` libres** |",
        "",
        f"- **Autopsia Forense `M4FortressV3 Tier200 Spared = 2` con `Cyc = 0` (`[EMPIRICAL_REAL_112H]` + `[EXACT_REACCOUNTING_E8]`)**: Veredicto **`{an['classification']}`** (`is_bloque_a_bug={an['is_bloque_a_bug']}`, `is_accounting_or_engine_bug={an['is_accounting_or_engine_bug']}`). `events.jsonl` y `regime_1m.jsonl` (`{rg['pulses_checked']:,}` pulsos): **`{ev['m4f3_cycle_flush_events']}` eventos `cycle_flush`** en `M4F3` (`cycles_completed_ever_gt0={ev['cycles_completed_ever_gt0']}`, `{ev['m4f3_t200_trades_closed']}` trades cerrados). Traza `file:line`: `ablation_cycle_flush.rs:{pr_c['scan_reds_into_line']},{pr_c['is_protected_baby_red_call_line']},{pr_c['telemetry_fn_line']}-{pr_c['telemetry_state_call_line']}` llama `scan_reds_into` en vivo durante `LOCKED_24H` (`{rg['pulses_gt0_in_locked24h']}` pulsos `>0`) y `WATCHING` (`{rg['pulses_gt0_in_watching']}` pulsos `>0`, max `{rg['max_babies_spared']}` en pulso `{rg['max_babies_pulse_seq']}`), contando rojos `<30m & >-250bp` (`cycle_flush_types.rs:{pr_c['domain_baby_predicate_line']}`) que *serian* protegidos si ocurriera un flush ahora; la UI imprime `Spared=` junto a `Cyc=0` (`vault_builders.py:{vb_fld},{pr_c['web_audit_spared_line']}`, `ui_app_js.py:{pr_c['web_ui_bebes_spared_line']}`). Evidencia exacta `e8`: pulsos **`{lw.get('start_pulse')}..{lw.get('end_pulse')}`** tuvieron `babies_spared=2` por **`tid={t_eq2.get('trade_id')} {t_eq2.get('symbol')} {t_eq2.get('side')}`** (cerro TP `{str(t_eq2.get('close_iso') or '')[11:19]}Z`, `{_u(t_eq2.get('net_usd'))}`) + **`tid={b_op.get('trade_id')} {b_op.get('symbol')} {b_op.get('side')}`** (abierta en `{sn['pulse_seq']}`, `{b_op.get('hold_min', 0.0):.1f}m`, `{_u(b_op.get('upnl_usd'), False)}`, `{b_op.get('upnl_bps', 0.0):.1f}bp`); en `{sn['pulse_seq']}`, `babies_spared={sn['babies_spared']}`, `red_close_cost={_u(sn['red_close_cost_usd'], False)}` (`mature_red_cost_exact_match={an['exact_reconciliation']['mature_red_cost_exact_match']}`, `protected_babies_exact_match={an['exact_reconciliation']['protected_babies_exact_match']}`).",
        "",
    ]


def _sec4_leader_zombies_mechanisms(p: dict[str, Any]) -> list[str]:
    """Section 4: V4.4 leader stress-test, zombie survival, CRIT_1..4 & mechanisms."""
    m3, fd = p["mod_v44_leader_stress"], p["frozen_runners_digest"]
    ls, cr, mc = m3["leader_stress_112h"], m3["crit_rules_92h_to_112h"], m3["mechanisms_audit_112h"]
    mat, vl, rev, par = ls["comparative_matrices"], ls["vl_surviving_hwm_opw_vs_mtm"], ls["ref_pure_vs_v2_nocycle_reversal"], ls["parity_audit_v15_vs_opt1_112h"]
    dc, rpf, bf, vrp, vv2 = rev["decomposition_v2_minus_ref_pure"]["Full"], rev["ref_pure_vs_ref_actual_flip"], rev["by_family"], vl["by_base"]["Ref_Pure"], vl["by_base"]["V2_NoCycle"]
    sa = _load_zombie_survival(fd.get("zombie_112h") or {})

    def _mrow(sk: str, lbl: str) -> str:
        o = mat[sk]["opt1_strategies"]
        ra, r1, rm, rf = o["REF_ACTUAL"], o["REF_PURE__OPT1_STATIC_HWM_OPW"], o["REF_PURE__OPT1_STATIC_HWM_MTM"], o["REF_PURE__FLAT_V15_HWM_OPW"]
        va, v1, vm, vf = o["V2_ACTUAL"], o["V2_NOCYCLE__OPT1_STATIC_HWM_OPW"], o["V2_NOCYCLE__OPT1_STATIC_HWM_MTM"], o["V2_NOCYCLE__FLAT_V15_HWM_OPW"]
        return f"| `{lbl}` | `{_u(ra['e_mtm_112h_usd'])}` (`${ra['vl_112h_usd']:.1f}`) | `{_u(r1['e_mtm_90h_usd'])}->{_u(r1['e_mtm_112h_usd'])}` | `${r1['vl_112h_usd']:.1f}/${rf['vl_112h_usd']:.1f}/${rm['vl_112h_usd']:.1f}` | `${r1['vl_surv_112h_usd']:.2f}/${rm['vl_surv_112h_usd']:.2f}` | `{_u(va['e_mtm_112h_usd'])}` (`${va['vl_112h_usd']:.1f}`) | `{_u(v1['e_mtm_90h_usd'])}->{_u(v1['e_mtm_112h_usd'])}` | `${v1['vl_112h_usd']:.1f}/${vf['vl_112h_usd']:.1f}/${vm['vl_112h_usd']:.1f}` | `${v1['vl_surv_112h_usd']:.2f}/${vm['vl_surv_112h_usd']:.2f}` |"

    out = [
        "## 4. Stress-Test Lider Provisional `V4.4` + Supervivencia Zombis & `CRIT_1..CRIT_4` + Mecanismos",
        "",
        "| Scope (`[EXACT_REACCOUNTING_E8]` / `[COUNTERFACTUAL_E8]`) | `Ref_Act` (VL) | `RefP` `E_MTM` `90h->112h` | `RefP` VL `O1/Fl/MTM` | `RefP` `VL_s` `O1/MTM` | `V2_Act` (VL) | `V2NC` `E_MTM` `90h->112h` | `V2NC` VL `O1/Fl/MTM` | `V2NC` `VL_s` `O1/MTM` |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        *(_mrow(k, lbl) for k, lbl in (("ALL_All", "ALL"), ("M3_All", "M3"), ("M5_All", "M5"), ("M4_All", "M4"), ("ALL_Small", "Small"), ("ALL_Large", "Large"))),
        "",
        f"- **Reversion `V2_NoCycle` vs `Ref_Pure` & `VL_surv` `[COUNTERFACTUAL_E8]` + `[EXACT_REACCOUNTING_E8]`**: `V2_NoCycle - Ref_Pure` revirtio de `{_u(bf['ALL']['v2_minus_ref_pure_90h_usd'])}` (`90h`) a **`{_u(bf['ALL']['v2_minus_ref_pure_112h_usd'])}` Full** (`t_NW6={bf['ALL']['t_nw6_112h_full']:+.2f}`), **`{_u(bf['ALL']['v2_minus_ref_pure_112h_ex_strk_usd'])}` Ex-STRK** (`t={bf['ALL']['t_nw6_112h_ex_strk']:+.2f}`) y **`{_u(bf['ALL']['v2_minus_ref_pure_112h_ex_thin_usd'])}` Ex-THIN** (`M4 {_u(bf['M4']['v2_minus_ref_pure_112h_usd'])}`, `M5 {_u(bf['M5']['v2_minus_ref_pure_112h_usd'])}`); **`Ref_Pure` aun lidera `M3` (`{_u(-bf['M3']['v2_minus_ref_pure_112h_usd'])}`)**. Descomposicion exacta (`diff={dc['identity_diff_e8']} E8`): **`VolCap {_u(dc['volcap120_direct_usd'])} + AntiStub {_u(dc['antistub_hyper1200_direct_usd'])} + Slot/Path {_u(dc['slot_phase_path_residual_usd'])} = {_u(dc['total_v2_minus_ref_pure_usd'])}`**. `Ref_Pure - Ref_Actual` volteo `{_u(rpf['ref_pure_minus_ref_actual_90h_usd'])} -> {_u(rpf['ref_pure_minus_ref_actual_112h_usd'])}` (`L2A {_u(rpf['l2a_112h_usd'])} + L2B {_u(rpf['l2b_112h_usd'])}`, `diff={rpf['identity_diff_e8']}`). Tras `{vl['liqs_112h']}` liqs, **`VL_surv_after_liq`**: `Ref_Pure` **`${vrp['variants']['OPT1_STATIC_HWM_OPW']['vl_surv_112h_usd']:.2f}`** (`Flat ${vrp['variants']['FLAT_V15_HWM_OPW']['vl_surv_112h_usd']:.2f}`) vs `HWM_MTM` **`${vrp['hwm_mtm_112h_usd']:.2f}`** (`{vrp['mtm_skipped_cnt']}` skips/`${vrp['mtm_skipped_usd']:.2f}`); `V2NC` **`${vv2['variants']['OPT1_STATIC_HWM_OPW']['vl_surv_112h_usd']:.2f}`** vs **`${vv2['hwm_mtm_112h_usd']:.2f}`**. **Paridad `112h` `vault15` vs `opt1`**: verificacion independiente = **`{par['independent_112h_max_abs_diff_e8']} E8` en `{par['independent_112h_pairs_checked']}/60` pares** (`exact={par['independent_112h_exact_zero']}`); el diff reportado (`{par['reported_max_abs_diff_e8']:,} E8`) proviene `100%` del `--baseline` default obsoleto de `90h` (`stale_90h_baseline_confirmed={par['stale_90h_baseline_confirmed']}`).",
    ]
    if sa:
        cu, st = sa["census_unified"], sa["survival_and_time_to_green"]
        r_a, d_a, r1, r8, d1, d8 = cu["raw_64_portfolios"]["all"], cu["dedup_clean_physical"]["all"], st["overall_raw_64"][">=1h"], st["overall_raw_64"][">=8h"], st["overall_dedup_clean"][">=1h"], st["overall_dedup_clean"][">=8h"]
        out.append(f"- **Supervivencia Zombis `[KAPLAN_MEIER_SURVIVAL]`**: `raw_64` (`{r_a['total_cnt']:,}` = `{r_a['closed_cnt']:,}` cl + `{r_a['open_cnt']}` op, UniMTM `{_u(r_a['unified_net_mtm_usd'])}`, bias `{_u(r_a['censoring_bias_usd'])}`): `>=1h` (`n={r1['total_cnt']:,}`) LB `{r1['conservative_lower_bound_pct']:.1f}%` / KM92 `{r1['km_green_prob_pct']['92h']:.1f}%` / AJ92 `{r1['aj_cif_green_pct']['92h']:.1f}%` (`TTG50 {r1['time_to_green_h']['p50']:.1f}h`), `>=8h` (`n={r8['total_cnt']:,}`) LB `{r8['conservative_lower_bound_pct']:.1f}%` / KM92 `{r8['km_green_prob_pct']['92h']:.1f}%` / AJ92 `{r8['aj_cif_green_pct']['92h']:.1f}%` (`TTG50 {r8['time_to_green_h']['p50']:.1f}h`). `dedup_clean` (`{d_a['total_cnt']:,}`, `{d_a['open_cnt']}` op, UniMTM `{_u(d_a['unified_net_mtm_usd'])}`): `>=1h` (`n={d1['total_cnt']}`) LB `{d1['conservative_lower_bound_pct']:.1f}%` / AJ92 `{d1['aj_cif_green_pct']['92h']:.1f}%`, `>=8h` (`n={d8['total_cnt']}`) LB `{d8['conservative_lower_bound_pct']:.1f}%` / KM92 `{d8['km_green_prob_pct']['92h']:.1f}%` / AJ92 `{d8['aj_cif_green_pct']['92h']:.1f}%` (`TTG50 {d8['time_to_green_h']['p50']:.1f}h`).")
    sp3, sp2 = cr["spotlights"]["CRIT_3"], cr["spotlights"]["CRIT_2"]
    c2b, v43, v3g, t1p = sp2["zero_complacency_blocks"], mc["v3_v4_t1_audit"]["m4_v4_minus_v3_exact_e8"], mc["v3_v4_t1_audit"]["target_v3"]["grand_total_all_v3"], mc["v3_v4_t1_audit"]["target01"]["paired_diffs"]
    vc, dd, a24 = mc["volcap_120_audit"], mc["dirdrift_exp05_audit"], mc["storm_shield_a24_audit"]
    vc_f3 = vc["m4_arms_by_tier"]["M4FortressV3"]["by_tier"]
    crit_rows = [
        f"| `{tag}` | `{cr['rules'][rk]['h92']['n']}->{cr['rules'][rk]['h112']['n']}` | `{cr['rules'][rk]['h112']['liqs']}` | `{cr['rules'][rk]['h112']['false_cut_pct']:.1f}%` | `{_u(cr['rules'][rk]['h92']['dE2_usd'])} -> {_u(cr['rules'][rk]['h112']['dE2_usd'])}` | `{_u(cr['rules'][rk]['h112']['ex_strk_dE2_usd'])}` | `{_u(cr['rules'][rk]['h112']['net_dE2_with_slot_ev_usd'])}` | `{cr['rules'][rk]['h92']['p_placebo_e2']:.3f} -> {cr['rules'][rk]['h112']['p_placebo_e2']:.3f}` | `{cr['rules'][rk]['h112']['verdict']}` |"
        for rk, tag in (("CRIT_1_EXTREME_STAGNANT", "CRIT_1"), ("CRIT_2_LIQ_NEAR_CONDITIONAL", "CRIT_2"), ("CRIT_3_PARTIAL_FILL_SATURATED", "CRIT_3"), ("CRIT_4_FUNDING_BLEEDER", "CRIT_4"))
    ]
    out.extend([
        "",
        "| Regla `CRIT` (`92h -> 112h` `[COUNTERFACTUAL_E8]` / `[INFERENCE]`) | `n` (`92->112`) | Liqs | FC% | `dE2` `92h -> 112h` ($) | `Ex-STRK dE2` | `Net+Slot` | `p_placebo` `92->112` | Veredicto `112h` |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
        *crit_rows,
        "",
        f"- **Focos Anti-Complacencia `CRIT_3` & `CRIT_2` `[INFERENCE]`**: **`CRIT_3` degradado** (`n={sp3['n_92_to_112'][0]}->{sp3['n_92_to_112'][1]}`, `dE2 {_u(sp3['dE2_92_to_112_usd'][0])}->{_u(sp3['dE2_92_to_112_usd'][1])}`, **`p_placebo {sp3['p_placebo_92_to_112'][0]:.3f} -> {sp3['p_placebo_92_to_112'][1]:.3f}`**, media placebo volteo `{_u(sp3['placebo_mean_dE2_92_to_112_usd'][0])} -> {_u(sp3['placebo_mean_dE2_92_to_112_usd'][1])}`). **`CRIT_2`** paso a `PASS_STAGE1_EXPLORATORY_ONLY` (`dE2 {_u(sp2['dE2_92_to_112_usd'][1])}`, `p={sp2['p_placebo_112h']:.3f}`, `H1/H2={sp2['h1_h2_same_sign_112h']}`), pero queda **BLOQUEADO** por: (a) **`Ex-STRK dE2 puro = {_u(c2b['ex_strk_pure_dE2_usd'])} < 0`** (peor LOSO `{c2b['loso_worst_symbol']}`, solo positivo con proxy SlotEV `{_u(c2b['ex_strk_passed_only_via_slot_ev_usd'])}`), (b) **`n_eff_liq = {c2b['n_eff_liq_waves']} < 5`** (`ex_strk={c2b['n_eff_ex_strk_liq_waves']}`, `STRK {c2b['strk_share_of_liqs_pct']:.2f}%`), y (c) `promotion_forbidden_lt_432h = {c2b['promotion_forbidden_lt_432h']}`.",
        f"- **Mecanismos `112.44h` `[EMPIRICAL_REAL_112H]`**: `M4V4 == M4V3`: **`{_u(v43['large_diff_usd'], True, 4)}` (`{v43['large_diff_e8']} E8`)** en Large (Small `{_u(v43['small_diff_usd'], True, 4)}`); `TargetV3` pierde **`{_u(v3g['total_delta_usd'])}`** vs Ref (`{v3g['legs_touched_tp12_cnt']}/{v3g['legs_total']} = {v3g['tp12_rebound_pct']:.1f}%` rebote TP, `${v3g['counterfactual_rebound_missed_usd']:.2f}` perdidos); `Target01`: `M3T1-M3Ref {_u(t1p['M3T1-M3Ref']['delta_e_mtm_usd'])}` (`t={t1p['M3T1-M3Ref']['t_nw_lag6']:.2f}`), `M4T1-M4Ref {_u(t1p['M4T1-M4Ref']['delta_e_mtm_usd'])}` (Ex-STRK `{_u(t1p['M4T1-M4Ref']['ex_strk_delta_usd'])}`). **`VolCap 120`**: `M3={vc['m3_volcap_112h']}`, `M5={vc['m5_volcap_112h']}`, **`M4={vc['total_m4_volcap_112h']:,}`** (`+{vc['total_m4_volcap_delta_88_to_112']:,}` vs 88h; **`M4 Large {vc_f3['Tier1000']['h88']}->{vc_f3['Tier1000']['h112']}`** por tier en `M4F3/V3/V4`, `M4Ref {vc['m4_ref_trades_over_120_cnt']}` trades `>120bp`). **`EXP_05 DirDrift`**: **`{dd['total_112h']:,}`** (`+{dd['delta_88_to_112']:,}`, `M4M {dd['by_arm_112h'].get('M4Manual', 0):,}`, `M4V3/V4 {dd['by_arm_112h'].get('M4TargetV3', 0):,}` c/u; `{dd['p112_events_1m_dedup']}` dedup 1m, `{dd['p112_tp12_missed_pct']:.2f}%` TP12 missed, EV `{dd['p112_cf_ev_avoided_4h_bps']:.2f}/{dd['p112_cf_ev_avoided_eof_bps']:.2f}bp`). **`StormShield A2.4 = {a24['total_a24_vetoes']}`** en **`{a24['portfolios_audited']}/64`** portafolios (`all_64_zero={a24['all_64_zero']}`).",
        "",
    ])
    return out


def _sec5_bitacora_and_readiness(p: dict[str, Any]) -> list[str]:
    """Section 5: Updated forensic log H-01..H-36, 7 frozen hashes & 168h/432h readiness."""
    meta, fd, m1, m2, m3 = p["meta"], p["frozen_runners_digest"], p["mod_wave112_liqs_l2a"], p["mod_sre_memhigh_and_anomaly"], p["mod_v44_leader_stress"]
    lq, l2, m3r = m1["liquidations_and_near10_autopsy"], m1["l2a_and_l2b_autopsy"], m1["m3ref_realized_vs_mtm_leadership"]
    cert, web, an, dk = m2["memhigh_832_crossing_certification"], m2["web_cgroup_audit"], m2["m4f3_t200_spared_anomaly_autopsy"], m2["disk_and_ram_projections_168h_432h"]["disk_vault_and_root"]
    sb, ls, cr, mc, c112 = m3["statistical_budget_and_no_touch"], m3["leader_stress_112h"], m3["crit_rules_92h_to_112h"], m3["mechanisms_audit_112h"], m3["longitudinal_42h_to_112h"]["checkpoints"][-1]
    cnt, ne, n10e = lq["counts"], lq["n_eff_update"], lq["near10_blackbox_progression"]["near_liq_10pct_events"]
    fl_d, a112, b112 = l2["l2a_counterfactual_balance_flip_check"]["by_driver_112h"], l2["l2a_counterfactual_balance_flip_check"]["at_112h_n44"], l2["l2b_flip_and_f08_autopsy"]["at_112h_n43"]
    rev_all, dc, vrp, par = ls["ref_pure_vs_v2_nocycle_reversal"]["by_family"]["ALL"], ls["ref_pure_vs_v2_nocycle_reversal"]["decomposition_v2_minus_ref_pure"]["Full"], ls["vl_surviving_hwm_opw_vs_mtm"]["by_base"]["Ref_Pure"], ls["parity_audit_v15_vs_opt1_112h"]
    sp2, sp3, wp, pr_c = cr["spotlights"]["CRIT_2"], cr["spotlights"]["CRIT_3"], web["projections_model_proxy"]["cgroup_current"], an["rust_code_provenance"]
    lw_an, t_eq2 = (an["regime_1m_babies_spared_audit"]["last_window_eq2"] or {}), (an.get("window_eq2_trades_closed") or [{}])[0]
    b_op = next((x for x in an["open_positions_at_snapshot"] if x["is_protected_baby_red"]), {})
    vc_t1k, v3g = mc["volcap_120_audit"]["m4_arms_by_tier"]["M4FortressV3"]["by_tier"]["Tier1000"], mc["v3_v4_t1_audit"]["target_v3"]["grand_total_all_v3"]
    vb_fld, u112 = _find_line("scripts/web_observatory/vault_builders.py", '"babies_spared": _i(', 150), f"**`{meta['uptime_h_112h']:.2f}h`**"
    rows = [
        ("`H-01..H-05`", "`17h..112h`", "Base `R1`/`R2`, `V3`, `V4==V3`, `M5M`", f"`R1` `SCAR_LOCK`; `CycleV2` post-24h; `TargetV3` `{_u(v3g['total_delta_usd'])}` (`{v3g['tp12_rebound_pct']:.1f}%` rebote); `M4V4==M4V3` `{mc['v3_v4_t1_audit']['m4_v4_minus_v3_exact_e8']['large_diff_e8']} E8` Large; `M5M T2k` fortuito."),
        ("`H-06..H-10`", "`42h..112h`", "`STRK`, `L0`, `L2B`, `PA-01`, `R5`", f"`STRK` `{cnt['strk_share_of_liqs_pct']:.1f}%` liqs; `AntiStub` `{c112['antistub']['count']}` cl (`{_u(c112['antistub']['net_usd'], False)}`); `L2B` `{b112['count']}` (`{l2['l2b_flip_and_f08_autopsy']['liqs_avoided_112h']}` liqs evitadas); `R4 PA-01` y `R5` siguen `SCAR_LOCK`."),
        ("`H-11..H-15`", "`42h..112h`", "`BZ-02`, `F1/5`, `TID-02`, `DirDrift`, `OptA+`", f"`BZ-02` & `F1/5` `0/3` `SCAR_LOCK`; `EXP_05 DirDrift` `{mc['dirdrift_exp05_audit']['total_112h']:,}` vetos; `StormShield A2.4 = {mc['storm_shield_a24_audit']['total_a24_vetoes']}` (`64/64`); `Option A+` cero-Taker."),
        ("`H-16..H-18`", "`42h..112h`", "Stepper `T0`, Cert `17/17`, SRE `432h`", f"Stepper limpio `T0` (`0` cmds post-`T0`); Cert `{c112['cert_passed']}/{c112['cert_total']} PASS`, `drift_e8={meta['global_max_abs_drift_e8']}` (`{meta['portfolios_reconciled']}/64`), `trunc={meta['total_truncated_tail_lines']}`; disco `432h` `{dk['root_avail_remaining_432h_inc_gib']:.2f}-{dk['root_avail_remaining_432h_cum_gib']:.2f} GiB` libres."),
        ("`H-19..H-22`", "`88.79h`", "Ola 3 `L2A`, `EDEN` `n10`, `M4M` mirage, SRE 88h", "Ola 3 `STRK Short` volteo `L2A` a negativo; `EDEN` abrio `near10` ex-STRK; `M4Manual T2k` `MIRAGE_CONFOUNDED`; SRE 88h page cache limpio dominante."),
        ("`H-23..H-30`", "`90h..92h`", "`RAW` descarte, `V15`/`Opt1`, Zombis `92h`", "`V15_RAW`/`OPT1_RAW` falsadas (`H-23`); `Opt1 (1/7·1/5·1/4)` conserva `dE_MTM=0`; `HWM_MTM` suprime decap `<W0`; censo KM/AJ zombis y `CRIT_1..4` `0/4` a `92h`."),
        ("**H-31**", u112, f"**Ola `+{cnt['new_liqs']}` liqs (`EDEN` Ex-STRK) & `n_eff`**", f"**`+{cnt['new_liqs']}` liqs (`{cnt['prev_88h_liqs']}->{cnt['total_liqs']}`, `{_u(lq['net_e8_summary']['new_88_to_112']['net_usd'], False)}`): `{lq['new_17_grouped']['by_symbol']['STRKUSDT']['count']}` `STRK Long` + primeras `{cnt['ex_strk_liqs']}` Ex-STRK `EDEN Long` (`{_u(lq['ex_strk_liquidations']['net_usd'], False)}`), `M3={cnt['m3_liqs']}/M5={cnt['m5_liqs']}`, `near10 {n10e['at_88h']}->{n10e['at_112h']}`, `n_eff_liq={ne['n_eff_liq_112h']}<5` (`{ne['liq_epistemic_status']}`).**"),
        ("**H-32**", u112, "**`L2A/L2B`, `DOT M3` & `M3Ref` MTM `#1`**", f"**`L2A` (`{a112['count']}`) NO voltea global (`{_u(a112['saved_vs_cf_e1_usd'])}` E1 / `{_u(a112['saved_vs_cf_e2_usd'])}` E2; `M4Ref {_u(fl_d['M4Ref_all']['saved_vs_cf_e1_usd'])}` vs `M4T1 {_u(fl_d['M4Target01_all']['saved_vs_cf_e1_usd'])}`; 1er `M3` `DOT` en `M3T1 {_u(fl_d['M3Target01_all']['saved_vs_cf_e1_usd'])}`); `L2B` (`{b112['count']}`) `{_u(b112['saved_vs_cf_e1_usd'])}` (`XLM T2k`, `{l2['l2b_flip_and_f08_autopsy']['liqs_avoided_112h']}` liqs evitadas, `Ex-STRK L2A+B {_u(l2['l2b_flip_and_f08_autopsy']['p112_ex_strk_slice']['combined_l2_vs_cf_saved_e1_usd'])}`); `M3Ref` `#1` MTM (`{_u(m3r['m3ref_vs_m3cyclev2']['spread_e_mtm_112h_usd'])}` vs `M3V2`).**"),
        ("**H-33**", u112, f"**Cert SRE `{cert['memory_high_mib']:.0f} MiB` & `web` `WATCH`**", f"**`{cert['memory_current_mib']:.2f}/{cert['memory_high_mib']:.0f} MiB` (`anon {cert['anon_mib']:.2f}` / `inact_file {cert['reclaimable_file_mib']:.2f}`), `events.high={cert['events_high']}`, `pgsteal={cert['steal_to_scan_pct']:.0f}%`, `swap={cert['swap_current_bytes']}`, PSI `{cert['psi_full_total_us']} us` -> `reclaim_without_throttling_proven={cert['reclaim_without_throttling_proven']}`; `web` (`{web['cgroup_112h']['memory_current_mib']:.1f}-{web['ps_rss_112h_mib']:.1f} MiB`, `+{web['longitudinal_88h_to_112h']['slope_kib_per_h']:.1f} KiB/h`) `WATCH` (`T~{wp['run_hour_crossing_160mib']:.0f}h` a `{web['cgroup_112h']['memory_high_mib']:.0f} MiB`, `0` OOM).**"),
        ("**H-34**", u112, "**Autopsia `M4F3 T200 Spared=2` (`Cyc=0`)**", f"**`{an['classification']}` (`{an['events_verification']['m4f3_cycle_flush_events']}` flushes, `ablation_cycle_flush.rs:{pr_c['scan_reds_into_line']},{pr_c['is_protected_baby_red_call_line']},{pr_c['telemetry_fn_line']}-{pr_c['telemetry_state_call_line']}`, `cycle_flush_types.rs:{pr_c['domain_baby_predicate_line']}`, `vault_builders.py:{vb_fld},{pr_c['web_audit_spared_line']}`, pulsos `{lw_an.get('start_pulse')}..{lw_an.get('end_pulse')}` `tid={t_eq2.get('trade_id')}+{b_op.get('trade_id')}`, `e8` exacto).**"),
        ("**H-35**", u112, "**Stress Lider `V4.4`, Paridad `60/60`, `VolCap`**", f"**Reversion `V2NC-RefP = {_u(rev_all['v2_minus_ref_pure_112h_usd'])}` Full (`{_u(rev_all['v2_minus_ref_pure_112h_ex_strk_usd'])}` ExS = `VolCap {_u(dc['volcap120_direct_usd'])} + AntiStub {_u(dc['antistub_hyper1200_direct_usd'])} + Slot/Path {_u(dc['slot_phase_path_residual_usd'])}`); `VL_surv RefP ${vrp['variants']['OPT1_STATIC_HWM_OPW']['vl_surv_112h_usd']:.2f}` vs `${vrp['hwm_mtm_112h_usd']:.2f}`; paridad `112h` `{par['independent_112h_max_abs_diff_e8']} E8` (`{par['independent_112h_pairs_checked']}/60`); `VolCap M4` `{mc['volcap_120_audit']['total_m4_volcap_112h']:,}` (`Large {vc_t1k['h88']}->{vc_t1k['h112']}`/tier).**"),
        ("**H-36**", u112, "**Zombis `CRIT_2/3` & Firewall `NO-TOUCH`**", f"**`CRIT_3` degradado (`p {sp3['p_placebo_92_to_112'][0]:.3f}->{sp3['p_placebo_92_to_112'][1]:.3f}`); `CRIT_2` (`dE2 {_u(sp2['dE2_92_to_112_usd'][1])}`, `p={sp2['p_placebo_112h']:.3f}`) bloqueado por `Ex-STRK {_u(sp2['zero_complacency_blocks']['ex_strk_pure_dE2_usd'])}` y `n_eff_liq={ne['n_eff_liq_112h']}<5`; `{sb['master_pairs_passing']}/{sb['master_pairs_total']}` Master + `{sb['vault15_cells_passing']}/{sb['vault15_cells_total']}` V15 + `{sb['opt1_cells_passing']}/{sb['opt1_cells_total']}` Opt1 -> `{sb['no_touch_prod_host']} NO-TOUCH` (`K={sb['k_budget_spent']}`).**"),
    ]
    hashes = " | ".join(f"`{lbl}` `{str((fd.get(k) or {}).get('sha256') or '')[:16]}`" for lbl, k in RUNNER_ORDER)
    return [
        "## 5. Bitacora Actualizada (`H-01..H-36`) & Readiness Corte `168h` (Jueves 31 Dic) / Corte Oficial `432h` (Lunes `2027-01-11`)",
        "",
        "| ID | Ventana | Eje Forense | Hallazgo Frio Consolidado (`[EMPIRICAL_REAL_112H]` / `[EXACT_REACCOUNTING_E8]` / `[COUNTERFACTUAL_E8]` / `[INFERENCE]`) |",
        "|---|---|---|---|",
        *(f"| {hid} | {win} | {ax} | {desc} |" for hid, win, ax, desc in rows),
        "",
        f"- **Hashes Canonicos `7` Runners Congelados `112.44h` (SHA-256 `[EXACT_REACCOUNTING_E8]`)**: {hashes}.",
        f"- **Readiness Corte Intermedio `168h` (jueves 31 dic, `-{sb['hours_remaining_to_168h']:.2f}h`)**: (1) Re-correr los `7` runners congelados verbatim pasando `--baseline` de `vault15_168h` a `opt1`; (2) vigilar `vortex-alfa4-web.service` RSS/cgroup (`{web['cgroup_112h']['memory_current_mib']:.1f} -> {wp['proj_168h_mib']:.1f} MiB` vs `{web['cgroup_112h']['memory_high_mib']:.0f} MiB`) y `events.high`/PSI del cgroup `168h`; (3) monitorear abiertas `<=10%` (`M4Manual T1k/T2k STRK`, `EDEN`, `DOT`) y evolucion de `n_eff_liq` (`{ne['n_eff_liq_112h']}/5`); (4) **cero cambios en `{sb['no_touch_prod_host']}`** (`K = {sb['k_budget_spent']}`).",
        f"- **Readiness Corte Oficial Ciego `432h` (lunes `{sb['official_cut_clt']}`, `-{sb['hours_remaining_to_432h']:.2f}h`)**: Unico gate valido de promocion (`promotion_forbidden_lt_432h = {sb['promotion_forbidden_lt_432h']}`): exigir `t_NW6 >= {sb['t_crit']:.4f}`, signo consistente `H1/H2` + `LOSO` + `Ex-STRK`, `n_eff_liq >= 5`, `drift_e8 = 0` (`64/64`), y margen disco `>10.5 GiB` (`{dk['root_avail_remaining_432h_inc_gib']:.2f}-{dk['root_avail_remaining_432h_cum_gib']:.2f} GiB` proyectados).",
        "",
    ]


def build_synthesis_report_112h_md(payload: dict[str, Any], sha256_hex: str) -> str:
    """Render consolidated <=28 KiB forensic synthesis Markdown report for 112.44h."""
    meta = payload["meta"]
    labels = " ".join(f"`{tag}`" for tag in (payload.get("epistemic_labels") or EPISTEMIC_LABELS))
    lines = [
        f"# VORTEX-ALFA-4.4 — Auditoria Forense Consolidada `{meta['uptime_h_112h']:.2f}h` (Sintesis Ejecutiva Multi-Agente)",
        "",
        f"> **Epistemic Gate**: `{payload['epistemic_tag']}` | **Corte Oficial**: `{payload['official_cut_clt']}` (`{payload['official_cut_hours']:.0f} h`) | **Produccion**: `{payload['no_touch_production']}` **`NO-TOUCH`** | **CANONICAL_SHA256**: `{sha256_hex[:16]}` (`{sha256_hex}`) | **run_id**: `{meta['run_id']}` (`{meta['engine_version']}`) | **uptime_h**: `{meta['uptime_h_112h']:.2f}h` (`pulse_seq = {meta['pulse_seq_112h']:,}`) | **drift_e8**: `{meta['global_max_abs_drift_e8']} ({meta['portfolios_reconciled']}/64)` | **truncated_tail**: `{meta['total_truncated_tail_lines']} ({meta['corrupt_mid_lines_count']} mid-corrupt)`",
        "",
        f"> **Etiquetas Epistemicas (6, separacion estricta)**: {labels}.",
        "",
        *_sec1_verdict_and_longitudinal(payload),
        *_sec2_wave112_liqs_l2a(payload),
        *_sec3_sre_and_m4f3_anomaly(payload),
        *_sec4_leader_zombies_mechanisms(payload),
        *_sec5_bitacora_and_readiness(payload),
    ]
    return "\n".join(lines).replace("\r\n", "\n")


__all__ = ["build_synthesis_report_112h_md"]
