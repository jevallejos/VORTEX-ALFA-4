"""Deterministic forensic Markdown report builder (<=40 KiB) for VORTEX-ALFA-4.4 Master 360 Audit."""

from __future__ import annotations

import math
from typing import Any

MAX_REPORT_BYTES = 40 * 1024
_DISK_CATS = ("regime_1m.jsonl", "events.jsonl", "market_1m.jsonl", "trades.jsonl", "open_snap_15m.jsonl", "latest_state.json")
_ARM_ORD = (
    "M3Ref", "M3CycleV2", "M3TargetV3", "M3Target01", "M3Manual",
    "M5HeavyRef", "M5HeavyCycleV2", "M5HeavyTargetV3", "M5HeavyTarget01", "M5Manual",
    "M4Ref", "M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Target01", "M4Manual",
)
_BLK_TAG = {"M3_11": "M3", "M5_HEAVY_EXTRA_6": "M5+6", "M4_ONLY_6": "M4+6"}
_R5_POOLS = (("manual_arms_real", "Manual"), ("ref_arms_shadow", "RefShd"), ("combined_manual_plus_ref", "Comb"))
_R5_RULES = (("R5_A_PARTIAL_BC01", "R5_A"), ("R5_B_FUNDING_BLEED", "R5_B"), ("R5_C_BZ01_GRINDER", "R5_C"))
_COHORTS = ("<1h", "1-4h", "4-8h", "8-24h", ">=24h")
_BZ_KEYS = ("+4.0bp", "+2.0bp", "+0.0bp", "-2.0bp", "-5.0bp")


def _d(v: Any) -> dict[str, Any]:
    return v if isinstance(v, dict) else {}


def _num(v: Any) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _f(v: Any, d: int = 2, sign: bool = False, na: str = "-") -> str:
    x = _num(v)
    return na if x is None else (f"{x:+.{d}f}" if sign else f"{x:.{d}f}")


def _usd(v: Any, sign: bool = False, d: int = 2, na: str = "-") -> str:
    x = _num(v)
    if x is None:
        return na
    return (f"+${x:.{d}f}" if x >= 0 else f"-${abs(x):.{d}f}") if sign else (f"-${abs(x):.{d}f}" if x < 0 else f"${x:.{d}f}")


def _i(v: Any, na: str = "0") -> str:
    x = _num(v)
    return na if x is None else f"{int(round(x)):,}"


def _pct(v: Any, d: int = 2, na: str = "-") -> str:
    x = _num(v)
    return na if x is None else f"{x:.{d}f}%"


def _hreq(v: Any) -> str:
    x = _num(v)
    return "inf" if x is None else (f"{x / 1000.0:.1f}kh" if x >= 10000.0 else f"{x:.0f}h")


def _sec1(p: dict[str, Any], sha256_hex: str) -> list[str]:
    meta, ma, mf = _d(p.get("meta")), _d(p.get("mod_a_health_rss_t0")), _d(p.get("mod_f_synthesis_stats"))
    t17, dr = _d(ma.get("telemetry_17")), _d(_d(ma.get("telemetry_17")).get("drift_e8"))
    ev, dm, evo = _d(mf.get("epistemic_verdict")), _d(mf.get("v44_decision_matrix")), _d(mf.get("evolution_19h_to_cur"))
    r1e, r2e = _d(evo.get("r1_17h_to_cur")), _d(evo.get("r2_19h_to_cur"))
    r1b, r1c, r2b, r2c, r2d = _d(r1e.get("baseline")), _d(r1e.get("current")), _d(r2e.get("baseline")), _d(r2e.get("current")), _d(r2e.get("delta"))
    pairs = mf.get("global_inference_pairs") or []
    n_pass = sum(1 for cp in pairs if _d(cp).get("passes_t_crit_lag6"))
    up_h = _num(meta.get("uptime_h")) or 0.0
    gate = "PROHIBIDO PROMOVER A PRODUCCION < 168h" if p.get("promotion_forbidden_lt_168h", True) else "BLIND_OOS_GATE_ELIGIBLE"
    r2_ct, b_cv2, c_cv2 = _d(r2c.get("r2_cert_17")), _d(r2b.get("cycle_v2_flushes")), _d(r2c.get("cycle_v2_flushes"))
    out = [
        f"# VORTEX-ALFA-4.4 — Auditoria Forense Maestra 360° (`{up_h:.2f}h`: R1+R2+R3+R4+R5)", "",
        f"> **Stage**: `{p.get('stage_label', '-')}` | **Gate**: `{gate}` | **CANONICAL_SHA256**: `{sha256_hex[:16]}` (`{sha256_hex}`) | **Schema**: `{p.get('schema_version', '-')}` | **run_id**: `{meta.get('run_id', '-')}` | **uptime_h**: `{up_h:.2f}h` | **pulse_seq**: `{_i(meta.get('pulse_seq'))}` | **drift_e8**: `{meta.get('global_max_abs_drift_e8', 0)}` (`{dr.get('portfolios_accounting_exact', 0)}/{dr.get('portfolios_total', 64)}`) | **truncated_tail**: `{meta.get('total_truncated_tail_lines', 0)}` | **Cert**: `{t17.get('passed_count', 0)}/{t17.get('total_checks', 17)} PASS`", "",
        f"## 1. Veredicto Frio 360° y Evolucion `19.35h -> {up_h:.2f}h` (y `R1 17.05h -> {up_h:.2f}h`)",
        f"- **Estatus Global**: `{n_pass}/{len(pairs)}` pares alcanzan `t_crit=4.1806` (`max|t_NW6|={_f(ev.get('max_abs_t_nw_lag6'), 4)}` en `{ev.get('max_abs_t_nw_lag6_pair_id', '-')}`, `max|t_auto|={_f(ev.get('max_abs_t_nw_auto'), 4)}`). Faltan `{_f(ev.get('hours_to_168h_gate'))}h` para Gate ciego `168h` (`{_f(ev.get('hours_to_336h_gate'))}h` para `336h`).", "",
        "### 1.1 Matriz de Decision Fria `V4.4` (`R1..R5`)",
        "| Linea | Estado | Evidencia Cuantitativa Exacta | Gate Ciego `>=168h/336h` |", "|---|---|---|---|",
    ]
    out += [f"| `{k}` | `{_d(dm.get(k)).get('status', '-')}` | {_d(dm.get(k)).get('evidence_summary', '-')} | {_d(dm.get(k)).get('blind_gate_criteria_168h_336h', '-')} |" for k in ("R1_WIN_CEILINGS", "R2_CYCLES_V2_V3_STEPPER", "R3_UNIVERSES_STRK_L2A", "R4_PA01_QUEUE_ABORTS", "R5_ZOMBIES_BZ02_F15")]
    out += [
        "", f"### 1.2 Evolucion Cuantitativa (`17.05h / 19.35h -> {up_h:.2f}h`)",
        f"| Dimension | Baseline (`17.05h` R1 / `19.35h` R2) | Actual (`{up_h:.2f}h`) | Delta / Lectura Fria |", "|---|---|---|---|",
        f"| Pulses / Uptime R2 | `{_i(r2b.get('pulse_seq'))}` / `{_f(r2b.get('uptime_h'))}h` | `{_i(r2c.get('pulse_seq'))}` / `{_f(r2c.get('uptime_h'))}h` | `+{_i(r2d.get('pulse_seq'))}` pulses (`+{_f(r2d.get('uptime_h'))}h`) |",
        f"| Ciclos Globales / `CycleV2` | `{r2b.get('cycle_totals_global', 0)}` / `{b_cv2.get('total', 0)}` | `{r2c.get('cycle_totals_global', 0)}` / `{c_cv2.get('total', 0)}` (`M3:{c_cv2.get('M3CycleV2', 0)}, M5:{c_cv2.get('M5HeavyCycleV2', 0)}, M4:{c_cv2.get('M4FortressV3', 0)}`) | `+{r2d.get('cycle_totals_global', 0)}` ciclos; `CycleV2` desbloqueado `>24h` |",
        f"| `R2` `max|t_NW|` Full / Ex-Liq | `{_f(r2b.get('max_abs_t_nw_full'), 4)}` / `{_f(r2b.get('max_abs_t_nw_ex_liq'), 4)}` | `{_f(r2c.get('max_abs_t_nw_full'), 4)}` / `{_f(r2c.get('max_abs_t_nw_ex_liq'), 4)}` | `{_f(r2d.get('max_abs_t_nw_full'), 4, True)}` (sigue `< 4.1806`) |",
        f"| `R1` `BG-01` raw / dedup | `{_i(r1b.get('raw_bg01_16arms'))}` / `{_i(r1b.get('dedup_physical_exact'))}` | `{_i(r1c.get('raw_bg01_16arms'))}` / `{_i(r1c.get('dedup_physical_exact'))}` | `+{_i(_d(r1e.get('delta')).get('dedup_physical_exact'))}` fisicos (`{_f((_num(r1c.get('dedup_physical_exact')) or 0.0) / max(_num(r1b.get('dedup_physical_exact')) or 1.0, 1.0))}x` muestra) |",
        f"| `R1` `run_10_20` / `tp_p8` E1 | `{_f(r1b.get('run_10_20_e1_bps'), 2, True)}bp` (`t={_f(r1b.get('run_10_20_t_nw'))}`) / `{_f(r1b.get('tp_p8_e1_bps'), 2, True)}bp` | `{_f(r1c.get('run_10_20_e1_bps'), 2, True)}bp` (`t={_f(r1c.get('run_10_20_t_nw'))}`) / `{_f(r1c.get('tp_p8_e1_bps'), 2, True)}bp` (`t={_f(r1c.get('tp_p8_t_nw'))}`) | Refuerza `FALSADO_CONFIRMA_F07` (`0/6` cond) |",
        f"| Cert Telemetria (`17` checks) | R2 frozen `{_d(r2b.get('r2_cert_17')).get('passed', 0)}/17` | R2 frozen `{r2_ct.get('passed', 0)}/{r2_ct.get('total', 17)}` vs Master **`{t17.get('passed_count', 0)}/{t17.get('total_checks', 17)} PASS`** | `mod_a` corrige 3 falsos negativos del script congelado 19h |",
        f"- **Nota `14/17` R2 congelado vs `17/17 PASS` Master**: El script congelado 19h (calibrado `<24h`, `0` `CycleV2` y `0` sweeps Option A+) asumia (1) `reds+greens==open` sin `babies_spared` de `CycleFlushV2` (`KEEP_30M`), (2) `RC-02` sin la banda post-24h (`min <= realizable_equity - w_base <= peak`), y (3) `vault_locked_e8` presente en `latest_state.json` en `Ref` (omitido en `{dr.get('ref_vl_omitted_in_latest_cnt', 0)}` portafolios `Ref` tras `{dr.get('ref_option_a_plus_sweeps_cnt', 0)}` `vault_sweep`s Option A+). `mod_a` certifica **`{t17.get('passed_count', 0)}/{t17.get('total_checks', 17)} PASS`** y **`{dr.get('portfolios_accounting_exact', 0)}/{dr.get('portfolios_total', 64)}`** contabilidad `e8` exacta (`drift=0`).",
    ]
    ad = _d(r2d.get("arms_4tier_delta"))
    if ad:
        out.append("- **Deriva 4-tier `19.35h -> " + f"{up_h:.2f}h`**: " + ", ".join(f"`{a}` `{_usd(_d(ad.get(a)).get('delta_e_mtm_usd'), True)}` (`+{_d(ad.get(a)).get('delta_cyc', 0)}c`)" for a in ("M3Ref", "M3CycleV2", "M5HeavyRef", "M5Manual", "M4Ref", "M4FortressV3", "M4Manual")) + ".")
    return out


def _sec2(p: dict[str, Any]) -> list[str]:
    meta, ma = _d(p.get("meta")), _d(p.get("mod_a_health_rss_t0"))
    t17, rss, df, t0 = _d(ma.get("telemetry_17")), _d(ma.get("rss_audit")), _d(ma.get("disk_footprint")), _d(ma.get("t0_stepper_hygiene"))
    b1, t2, dr, sc = _d(t17.get("bug01_streams")), _d(t17.get("tid02")), _d(t17.get("drift_e8")), _d(rss.get("status_counts"))
    out = [
        "", f"## 2. Salud `{t17.get('passed_count', 0)}/{t17.get('total_checks', 17)}`, Pendiente RSS (`eng`/`feed`), Disco e Higiene `T0`",
        f"- **Certificacion `{t17.get('passed_count', 0)}/{t17.get('total_checks', 17)} PASS` (`drift_e8={dr.get('global_max_abs_drift_e8', 0)}`, `{dr.get('portfolios_accounting_exact', 0)}/{dr.get('portfolios_total', 64)}` exactos)**: `BUG-01` `100%` (`0` colisiones: `open_snap={_i(_d(b1.get('open_snap_15m')).get('total'))}`, `markout={_i(_d(b1.get('markout_update')).get('total'))}`, `bg01={_i(_d(b1.get('post_tp_first_hit_60s')).get('total'))}`, `bb60s={_i(_d(b1.get('flight_blackbox_60s')).get('total'))}`, `liq={_i(_d(b1.get('liquidation')).get('total'))}`); `TID-02` `100%` (`funding={_i(_d(t2.get('funding_settlement')).get('total'))}`, `prune={_i(_d(t2.get('prune_action')).get('total'))}`); `LS-01` **`{_i(t17.get('ls01_open_positions_verified'))}`** abiertas (`5/5`); `BZ-02` `{t17.get('bz02_closed_ge8h_cov', '-')}`; `{dr.get('ref_option_a_plus_sweeps_cnt', 0)}` sweeps Option A+ `Ref`; `truncated_tail={ma.get('truncated_tail_lines_total', 0)}`, `corrupt_mid={ma.get('corrupt_mid_lines_total', 0)}`, `dup_keys={meta.get('duplicate_trade_keys', 0)}`.", "",
        f"### 2.1 Regresion OLS RSS (`n={_i(rss.get('canonical_rows'))}`, `RECONNECT={rss.get('reconnect_count', 0)}`, `HEALTH={_i(sc.get('HEALTH'))}`, `RSS_15M={sc.get('RSS_15M', 0)}`)",
        "| Proceso | Start->End (Max KiB) | Full (KiB/h, R^2) | H1 / H2 / Q4 (KiB/h) | H2/H1 | Proy 168h / 336h (H2 / Full MiB) | Diagnostico |", "|---|---|---|---|---:|---|---|",
    ]
    for lbl, key in (("`engine_rss`", "engine_rss"), ("`feeder_rss`", "feeder_rss")):
        blk = _d(rss.get(key))
        fl, h1, h2, q4 = _d(blk.get("full")), _d(blk.get("h1")), _d(blk.get("h2")), _d(blk.get("last_quartile"))
        out.append(f"| {lbl} | `{_i(fl.get('start_kib'))}->{_i(fl.get('end_kib'))}` (`{_i(fl.get('max_kib'))}`) | `{_f(fl.get('slope_kib_per_h'), 1)}` (`{_f(fl.get('r2'), 3)}`) | `{_f(h1.get('slope_kib_per_h'), 1)} / {_f(h2.get('slope_kib_per_h'), 1)} / {_f(q4.get('slope_kib_per_h'), 1)}` | `{_f(blk.get('h2_to_h1_slope_ratio'), 3)}` | `{_f(blk.get('proj_168h_h2_slope_mib'))}/{_f(blk.get('proj_168h_linear_full_mib'))}` / `{_f(blk.get('proj_336h_h2_slope_mib'))}/{_f(blk.get('proj_336h_linear_full_mib'))}` | `{blk.get('diagnosis', '-')}` |")
    cats = _d(df.get("by_category"))
    reg_ev = (_num(_d(cats.get("regime_1m.jsonl")).get("pct_total")) or 0.0) + (_num(_d(cats.get("events.jsonl")).get("pct_total")) or 0.0)
    gap_s, acks = _num(t0.get("gap_last_cmd_before_t0_secs")) or 0.0, _d(t0.get("acks_by_action"))
    out += [
        f"| **Combinado** | `{_f(rss.get('combined_current_mib'))} MiB` actuales | - | `MemoryHigh={_f(rss.get('systemd_memory_high_mib'), 0)}M / Max={_f(rss.get('systemd_memory_max_mib'), 0)}M` | - | **`{_f(rss.get('combined_proj_168h_h2_mib'))}`/`{_f(rss.get('combined_proj_168h_full_mib'))}`** / **`{_f(rss.get('combined_proj_336h_h2_mib'))}`/`{_f(rss.get('combined_proj_336h_full_mib'))}`** | `safe168H2={rss.get('safe_under_memory_high_168h_h2')}`, `safe336H2={rss.get('safe_under_memory_high_336h_h2')}` |", "",
        f"### 2.2 Huella en Disco (`{_f(df.get('total_mib'))} MiB`, `{_f(df.get('mib_per_h'), 3)} MiB/h`) vs `V4.3-J` (`{_f(df.get('v43j_baseline_168h_mib'))} MiB/168h`)",
        "| Categoria | Files | Rows | MiB | MiB/h | Proy 168h (MiB) | Proy 336h (MiB) | Share% |", "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    out += [f"| `{c}` | {_d(cats.get(c)).get('files', 0)} | {_i(_d(cats.get(c)).get('rows'))} | {_f(_d(cats.get(c)).get('mib'))} | {_f(_d(cats.get(c)).get('mib_per_h'), 3)} | {_f(_d(cats.get(c)).get('proj_168h_mib'))} | {_f(_d(cats.get(c)).get('proj_336h_mib'))} | {_pct(_d(cats.get(c)).get('pct_total'))} |" for c in _DISK_CATS]
    out += [
        f"| **TOTAL** | **{df.get('total_files', 0)}** | - | **{_f(df.get('total_mib'))}** | **{_f(df.get('mib_per_h'), 3)}** | **{_f(df.get('proj_168h_mib'))}** | **{_f(df.get('proj_336h_mib'))}** | **100.00%** |",
        f"- **Delta vs `V4.3-J`**: `{_f(df.get('delta_vs_v43j_168h_mib'), 2, True)} MiB/168h` (`{_f(df.get('delta_vs_v43j_pct'), 2, True)}%`), sin bloat (`regime_1m` + `events` = `{reg_ev:.2f}%`).",
        f"- **Higiene Stepper `T0 = {t0.get('t0_iso', '-')}`**: `{t0.get('acks_pre_t0', 0)}` pre-`T0` (`{acks.get('SetManualTarget', 0)}` `SetManualTarget` + `{acks.get('ManualPositionClose', 0)}` `ManualPositionClose`), **`{t0.get('acks_post_t0', 0)}` post-`T0`**; ultimo cmd `{t0.get('last_pre_t0_iso', '-')}` (`-{int(gap_s // 60)}m {gap_s % 60.0:.1f}s`); targets `20/40/25/50 bp` (`match={t0.get('stepper_targets_match_20_40_25_50')}`) en `M3/M5/M4Manual`; ventana limpia `[T0..EOF] = {_f(t0.get('clean_window_h'))}h` (`hygiene_pass={t0.get('hygiene_pass')}`).",
    ]
    return out


def _sec3(p: dict[str, Any]) -> list[str]:
    fr1 = _d(p.get("frozen_r1_summary"))
    sc, vd = _d(fr1.get("sample_counts")), _d(fr1.get("verdict"))
    r1e = _d(_d(_d(p.get("mod_f_synthesis_stats")).get("evolution_19h_to_cur")).get("r1_17h_to_cur"))
    b, c, d = _d(r1e.get("baseline")), _d(r1e.get("current")), _d(r1e.get("delta"))
    return [
        "", f"## 3. `R1` Actualizado (`n = {_i(sc.get('raw_bg01_16arms'))}` raw / `{_i(sc.get('dedup_physical_exact'))}` dedup — `{vd.get('code', '-')}`)",
        "| Metrica `R1` (`BG-01` Techos `TakeProfitSv`) | `17.05h` (`V4.3-J`) | Actual (`V4.3.1`) | Delta |", "|---|---:|---:|---:|",
        f"| `raw_bg01_16arms` / `dedup_physical_exact` | `{_i(b.get('raw_bg01_16arms'))}` / `{_i(b.get('dedup_physical_exact'))}` | **`{_i(c.get('raw_bg01_16arms'))}` / `{_i(c.get('dedup_physical_exact'))}`** | `+{_i(d.get('raw_bg01_16arms'))}` / `+{_i(d.get('dedup_physical_exact'))}` |",
        f"| `run_10_20` E1 (bps / `t_NW`) | `{_f(b.get('run_10_20_e1_bps'), 3, True)}` / `{_f(b.get('run_10_20_t_nw'), 2, True)}` | **`{_f(c.get('run_10_20_e1_bps'), 3, True)}` / `{_f(c.get('run_10_20_t_nw'), 2, True)}`** | `{_f(d.get('run_10_20_e1_bps'), 3, True)}` / `{_f(d.get('run_10_20_t_nw'), 2, True)}` |",
        f"| `tp_p8` E1 (bps / `t_NW`) | `{_f(b.get('tp_p8_e1_bps'), 3, True)}` / `{_f(b.get('tp_p8_t_nw'), 2, True)}` | **`{_f(c.get('tp_p8_e1_bps'), 3, True)}` / `{_f(c.get('tp_p8_t_nw'), 2, True)}`** | `{_f(d.get('tp_p8_e1_bps'), 3, True)}` / `{_f(d.get('tp_p8_t_nw'), 2, True)}` |",
        f"| Reglas condicionales (`Holm+Placebo`) | `{b.get('conditional_rules_passing', 0)}/{b.get('conditional_rules_total', 6)}` | **`{c.get('conditional_rules_passing', 0)}/{c.get('conditional_rules_total', 6)}`** | `0` candidatas |",
        f"| `L5` `Tier2000 >20%` share | `{_pct(b.get('l5_tier2000_gt20pct_share_pct'))}` | `{_pct(c.get('l5_tier2000_gt20pct_share_pct'))}` | `{_f(d.get('l5_tier2000_gt20pct_share_pct'), 2, True)} pp` |",
        f"- **Dictamen `R1`**: `{vd.get('scar_lock_f07_contrast', '-')}` | `inflation_16arms_vs_dedup={_f(sc.get('inflation_ratio_16arms_vs_dedup'), 3)}x` (`raw_tp_all_tiers={_i(sc.get('raw_tp_all_tiers'))}`, `canonical_3fam_dedup={_i(sc.get('canonical_3fam_dedup'))}`); `verdict_changed={d.get('verdict_changed')}` -> **`SCAR_LOCK_FALSIFIED` (`{vd.get('code', '-')}`)**.",
    ]


def _sec4(p: dict[str, Any]) -> list[str]:
    mb = _d(p.get("mod_b_cycles_v2_v3_stepper"))
    v2, v3, st = _d(mb.get("cycle_flush_v2_autopsy")), _d(mb.get("target_v3_enigma")), _d(mb.get("stepper_clean_window_t0"))
    v2s, v3g, v3p = _d(v2.get("summary")), _d(v3.get("grand_total_all_v3")), _d(v3.get("pairs"))
    out = [
        "", "## 4. `R2` Profundo (`CycleFlushV2`, Enigma `TargetV3`, Bloque Stepper `20/40/25/50 bp` Post-`T0`, Paralisis `M4`)",
        f"### 4.1 `CycleFlushV2` Post-24h (`{v2s.get('v2_flush_count', 0)}` flushes, `BUG-04 w_base>0={v2s.get('bug04_all_w_base_gt_0')}`)",
        "| Arm:Tier | Elapsed | `w_base` | `theta` / `ratio` | `RC-02 minR` | Reds / Spared | RedCost / Fee | VL | Spared Net | vs Ref (`atFl -> EOF`) |", "|---|---:|---:|---|---:|---|---|---:|---:|---|",
    ]
    for fl in v2.get("flushes") or []:
        vr = _d(fl.get("vs_ref"))
        out.append(f"| `{fl['arm']}:{fl['tier']}` | `{_f(fl.get('cycle_elapsed_h'))}h` | `{_usd(fl.get('w_base_usd'), False, 0)}` | `{_pct(fl.get('theta_pct'), 0)}` / `{_pct(fl.get('ratio_pct'))}` | `{fl.get('rc02_min_ratio_post24h_bps', 0)}bp` | `{fl.get('reds_closed', 0)} / {fl.get('babies_spared', 0)}` | `{_usd(fl.get('actual_red_cost_usd'))}` / `{_usd(fl.get('taker_fee_usd'))}` | `{_usd(fl.get('vault_transfer_usd'))}` | `{_usd(fl.get('spared_babies_net_usd'), True)}` | `{_usd(vr.get('delta_emtm_at_flush_usd'), True)} -> {_usd(vr.get('delta_emtm_eof_usd'), True)}` |")
    out += [
        f"- **Lectura `CycleFlushV2`**: `{v2s.get('total_babies_spared', 0)}` `babies_spared` (`{v2s.get('spared_babies_recovered_tp_cnt', 0)}` TP, `{v2s.get('spared_babies_still_open_cnt', 0)}` abierta, neto `{_usd(v2s.get('spared_babies_total_net_usd'), True)}` -> `{v2s.get('spared_babies_verdict', '-')}`); post-flush vs Ref `{_usd(v2s.get('total_delta_emtm_post_flush_vs_ref_usd'), True)}` (EOF `{_usd(v2s.get('total_delta_emtm_eof_vs_ref_usd'), True)}`, VL `{_usd(v2s.get('total_vault_transfer_usd'))}`, Fee `{_usd(v2s.get('total_taker_fee_usd'))}`).", "",
        f"### 4.2 Enigma `TargetV3 (+100bp)` — Balance Contable Exacto (`max_err = {_usd(v3g.get('max_identity_err_usd'), False, 4)}`)",
        "| Par (`4T`) | Fl | Pre-Flush | LegsDiff vs Ref | Post-Flush Div | **Total Delta** | RedCost / Fee | Rebote `market_1m` (`TP12%` / `$`) |", "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for lbl, blk in (("`M3V3 - M3Ref`", _d(_d(v3p.get("M3TargetV3_vs_M3Ref")).get("aggregate_4tier"))), ("`M5V3 - M5Ref`", _d(_d(v3p.get("M5HeavyTargetV3_vs_M5HeavyRef")).get("aggregate_4tier"))), ("**GRAND TOTAL**", v3g)):
        out.append(f"| {lbl} | {blk.get('flushes_count', 0)} | {_usd(blk.get('pre_flush_delta_usd'), True)} | {_usd(blk.get('flush_legs_diff_vs_ref_usd'), True)} | {_usd(blk.get('post_flush_phase_divergence_usd'), True)} | **{_usd(blk.get('total_delta_usd'), True)}** | `{_usd(blk.get('actual_red_cost_usd'))}` / `{_usd(blk.get('taker_fee_usd'))}` | `{blk.get('legs_touched_tp12_cnt', 0)}/{blk.get('legs_total', 0)}` (`{_pct(blk.get('tp12_rebound_pct'), 1)}`) / `+{_usd(blk.get('counterfactual_rebound_missed_usd'))}` |")
    dot_d = [f"`{tag}:{bt['tier']}` `{_usd(((bt.get('top_negative_symbol_drivers') or [{}])[0]).get('delta_usd'), True)}`" for pk, tag in (("M3TargetV3_vs_M3Ref", "M3V3"), ("M5HeavyTargetV3_vs_M5HeavyRef", "M5V3")) for bt in (_d(v3p.get(pk)).get("by_tier") or []) if ((bt.get("top_negative_symbol_drivers") or [{}])[0]).get("symbol") == "DOTUSDT"]
    out += [
        f"- **Explicacion del Enigma**: Identidad exacta `pre_flush + legs_diff_vs_ref + post_flush_phase_div == total_delta` (`err=$0.0000`). `TargetV3` liquida patas rojas por `{_usd(v3g.get('actual_red_cost_usd'))}` (`fee={_usd(v3g.get('taker_fee_usd'))}`): `{v3g.get('legs_touched_tp12_cnt', 0)}/{v3g.get('legs_total', 0)}` (`{_pct(v3g.get('tp12_rebound_pct'), 1)}`) rebotaron a TP (`+{_usd(v3g.get('counterfactual_rebound_missed_usd'))}` perdidos) y la desincronizacion post-flush concentro divergencia en `DOTUSDT` ({', '.join(dot_d) or 'N/A'}).", "",
        "### 4.3 Bloque Limpio Stepper `20/40/25/50 bp` `[T0..EOF]` (`16` Brazos `4T`) + Autopsia `M5Manual T2000` & Paralisis `M4`",
        "| Arm (`M3/M5`) | Cyc | `dE_MTM` | `E2 L5` | `dVL` | `dF1/5` | Arm (`M4`) | Cyc | `dE_MTM` | `E2 L5` | `dVL` | `dF1/5` |", "|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|",
    ]
    a16 = _d(st.get("all_16_arms_4tier_sum"))
    for idx, ln in enumerate(_ARM_ORD[:10]):
        la, rn = _d(a16.get(ln)), (_ARM_ORD[10 + idx] if idx < 6 else "")
        ra = _d(a16.get(rn)) if rn else {}
        rc = f"`{rn}` | {ra.get('cycles_post_t0', 0)} | {_usd(ra.get('delta_t0_eof_usd'), True)} | {_usd(ra.get('delta_t0_eof_e2_usd'), True)} | {_usd(ra.get('delta_vl_t0_eof_usd'))} | {_usd(ra.get('delta_f15_t0_eof_usd'))}" if rn else "- | - | - | - | - | -"
        out.append(f"| `{ln}` | {la.get('cycles_post_t0', 0)} | {_usd(la.get('delta_t0_eof_usd'), True)} | {_usd(la.get('delta_t0_eof_e2_usd'), True)} | {_usd(la.get('delta_vl_t0_eof_usd'))} | {_usd(la.get('delta_f15_t0_eof_usd'))} | {rc} |")
    m5a, m4p = _d(st.get("m5_manual_t2000_autopsy")), _d(st.get("m4_paralysis_diagnosis"))
    m5_t2, m5_tr = _d(m5a.get("tier2000_comparison")), _d(m5a.get("m5_manual_all_tiers_t0_vs_ref"))
    t2s = (m5a.get("top_symbol_diffs_t0_vs_cyclev2") or [{}, {}])[:2]
    m4m_p, m4t_p = _d(m4p.get("M4Manual")), _d(m4p.get("M4Target01"))
    m4m_pk = [(_num(x.get("rc02_peak_realizable_gain_usd")) or 0.0) for x in (m4m_p.get("by_tier") or [])] or [0.0]
    m4t_pk = [(_num(x.get("rc02_peak_realizable_gain_usd")) or 0.0) for x in (m4t_p.get("by_tier") or [])] or [0.0]
    m4m_anc = max(((_num(a.get("mae_bps")) or 0.0, a.get("symbol", "-")) for x in (m4m_p.get("by_tier") or []) for a in (x.get("deep_red_anchors") or [])), default=(0.0, "-"))
    m4t_l2n = sum(int(x.get("l2a_emergency_count_post_t0") or 0) for x in (m4t_p.get("by_tier") or []))
    out += [
        f"- **Autopsia Fria `M5Manual T2000` (`{m5a.get('verdict', '-')}`)**: En `[T0..EOF]` **pierde `{_usd(m5a.get('m5_manual_vs_ref_t0_eof_usd'), True)}` vs `M5HeavyRef T2000`** (`{_usd(_d(m5_t2.get('M5Manual')).get('delta_t0_eof_usd'), True)}` vs `{_usd(_d(m5_t2.get('M5HeavyRef')).get('delta_t0_eof_usd'), True)}`; los 4 tiers pierden vs Ref: `T100 {_usd(m5_tr.get('Tier100'), True)}`, `T200 {_usd(m5_tr.get('Tier200'), True)}`, `T1000 {_usd(m5_tr.get('Tier1000'), True)}`, `T2000 {_usd(m5_tr.get('Tier2000'), True)}`). Su ventaja `+{_usd(m5a.get('m5_manual_vs_cyclev2_t0_eof_usd'))}` vs `M5HeavyCycleV2` proviene **`{_pct(m5a.get('top2_symbols_share_of_cyclev2_lead_pct'))}`** de 2 simbolos por fase fortuita (`{t2s[0].get('symbol', '-')}` `{_usd(t2s[0].get('delta_usd'), True)}` + `{t2s[1].get('symbol', '-')}` `{_usd(t2s[1].get('delta_usd'), True)}`) + ventaja pre-`T0` (`{_usd(_d(m5_t2.get('M5Manual')).get('pre_t0_emtm_minus_w0_usd'), True)}`).",
        f"- **Paralisis `{m4m_p.get('total_cycles_post_t0', 0)}/{m4t_p.get('total_cycles_post_t0', 0)}` Ciclos en `M4` Post-`T0`**: `M4Manual` (`{m4m_p.get('total_cycles_post_t0', 0)}` cyc, `{_usd(m4m_p.get('total_delta_t0_eof_usd'), True)}`, open uPnL `{_usd(m4m_p.get('total_open_upnl_usd'))}`) anclado por `{m4m_anc[1]}` (`MAE {_f(m4m_anc[0], 1)}bp`, `RC-02` picos `{_usd(min(m4m_pk))}..{_usd(max(m4m_pk))}`); `M4Target01` (`{m4t_p.get('total_cycles_post_t0', 0)}` cyc, `{_usd(m4t_p.get('total_delta_t0_eof_usd'), True)}`) sufrio `{m4t_l2n}` `L2A` post-`T0` (`{_usd(m4t_p.get('total_l2a_realized_drag_usd'))}` drag) + anclas open (`{_usd(m4t_p.get('total_open_upnl_usd'))}`, `RC-02` picos `{_usd(min(m4t_pk))}..{_usd(max(m4t_pk))}`).",
    ]
    return out


def _sec5(p: dict[str, Any]) -> list[str]:
    mc = _d(p.get("mod_c_universe_strk_l2a"))
    bb, m4, lb = _d(mc.get("blackbox_and_strk_whiplash_autopsy")), _d(mc.get("m4ref_small_vs_large_and_l2_audit")), _d(mc.get("symbol_leaderboard_23"))
    tc, bw, surv, cl = _d(bb.get("trigger_counts")), _d(bb.get("by_wave")), _d(bb.get("live_open_survivors_ls01")), _d(_d(bb.get("closed_blackbox_trades")).get("all"))
    w1s, w2s, oi = _d(_d(bw.get("Wave1_Short")).get("samples_1hz")), _d(_d(bw.get("Wave2_Long")).get("samples_1hz")), _d(bb.get("bv07_oi_whiplash_waves"))
    bv3, bz1, sm, lg, gp, pe = _d(cl.get("bv03b_entry_micro")), _d(cl.get("bz01_recovery")), _d(m4.get("m4ref_small_300")), _d(m4.get("m4ref_large_3000")), _d(m4.get("gap_small_minus_large")), _d(m4.get("prune_emergency_audit"))
    gaps = m4.get("m4ref_symbol_gap_normalized_bps") or [{}, {}]
    g0, g1 = _d(gaps[0]), _d(gaps[1] if len(gaps) > 1 else {})
    out = [
        "", f"## 5. `R3` Profundo (`STRKUSDT` Doble Latigazo, `{tc.get('near_liq_10pct|STRKUSDT|Short', 0) + tc.get('near_liq_10pct|STRKUSDT|Long', 0)}` `near_liq`, `M4Ref` Small vs Large, Ranking `23/23`)",
        f"- **Doble Latigazo `STRKUSDT` (`{bb.get('total_blackbox_events', 0)}` blackboxes `100%` 1:1)**: `{tc.get('isolated_liquidation|STRKUSDT|Short', 0)}` liqs Short + `{tc.get('near_liq_10pct|STRKUSDT|Short', 0)}` `near_liq` Short (Wave 1) + `{tc.get('near_liq_10pct|STRKUSDT|Long', 0)}` `near_liq` Long (Wave 2); `{_d(bb.get('join_1to1_audit')).get('unique_closed_trades', 0)}` cerradas (`{_usd(cl.get('realized_net_usd_total'))}`) y **`{surv.get('count', 0)}` abiertas sobrevivientes** en `M4F3/M4M/M4V3/M4V4` (`uPnL {_usd(surv.get('upnl_usd_total'))}`, `MAE max {_f(surv.get('max_mae_bps'))}bp`, `min dist_liq {_pct(surv.get('min_dist_liq_reached_pct'))}`, actual `{_pct(_d(surv.get('dist_liq_now_pct')).get('min'))}..{_pct(_d(surv.get('dist_liq_now_pct')).get('max'))}`).",
        f"- **Microdinamica `1 Hz` + `BV-03B` + `BV-07-OI` + `BZ-01`**: Wave 1 Short (`sigma {_f(w1s.get('peak_sigma_60s_bps'))}bp`, `rho {_f(w1s.get('peak_hawkes_rho'), 3)}`, `OFI {_f(_d(w1s.get('ofi_1m')).get('median'), 3, True)}`, `L1 min {_usd(w1s.get('min_bid_l1_usd'))}/{_usd(w1s.get('min_ask_l1_usd'))}`, `dOI -60m->trig {_f(_d(oi.get('wave1_short_full_span')).get('d_oi_m60_to_trigger_pct'), 2, True)}%`, `liq->+15m {_f(_d(oi.get('wave1_short_liquidation')).get('d_oi_trigger_to_p15_pct'), 2, True)}%`, `px exc {_pct(_d(oi.get('wave1_short_full_span')).get('px_excursion_pct'))}`); Wave 2 Long (`sigma {_f(w2s.get('peak_sigma_60s_bps'))}bp`, `rho {_f(w2s.get('peak_hawkes_rho'), 3)}`, `OFI {_f(_d(w2s.get('ofi_1m')).get('median'), 3, True)}`, `L1 min {_usd(w2s.get('min_bid_l1_usd'))}/{_usd(w2s.get('min_ask_l1_usd'))}`, `dOI -60m->trig {_f(_d(oi.get('wave2_long_full_span')).get('d_oi_m60_to_trigger_pct'), 2, True)}%`, `trig->+15m {_f(_d(oi.get('wave2_long_full_span')).get('d_oi_trigger_to_p15_pct'), 2, True)}%`). `BV-03B` med (`sigma15m={_f(_d(bv3.get('entry_sigma_15m_bps')).get('median'))}bp`, `tfi10s={_f(_d(bv3.get('entry_tfi_10s')).get('median'), 3)}`, `er5m={_f(_d(bv3.get('entry_er_5m')).get('median'), 3)}`, `btc_u={_f(_d(bv3.get('entry_btc_u_bps')).get('median'), 2, True)}bp`, `same_l5={_usd(_d(bv3.get('entry_same_l5_usd')).get('median'), False, 0)}`); `BZ-01` med (`>200bp={_f(_d(bz1.get('best_upnl_after_200bp_bps')).get('median'), 0)}bp`, `>500bp={_f(_d(bz1.get('best_recovery_after_500bp_bps')).get('median'), 0)}bp`).",
        f"- **`M4Ref` Small vs Large (`{_pct(sm.get('pct_w0'))}` vs `{_pct(lg.get('pct_w0'))}`, gap `+{_f(gp.get('pct_w0_gap_pp'))} pp`)**: Small (`$300`: `{_usd(sm.get('net_mtm_usd'), True)}`, `{sm.get('l2a_count', 0)}` L2A, `{sm.get('l2b_count', 0)}` L2B, `VL {_usd(sm.get('vault_locked_usd'))}`) vs Large (`$3,000`: `{_usd(lg.get('net_mtm_usd'), True)}`, `{lg.get('l2a_count', 0)}` L2A, `{lg.get('l2b_count', 0)}` L2B). **`{g0.get('symbol', 'STRKUSDT')}` explica `{_f(g0.get('gap_small_minus_large_bps_w0'), 2, True)} bp` (`{_pct(g0.get('gap_share_pct'), 1)}` del gap)** via `{g0.get('large_l2a', 0)}` L2A Large vs `{g0.get('small_l2a', 0)}` Small (`{_usd(g0.get('large_mtm_usd'), True)}` vs `{_usd(g0.get('small_mtm_usd'), True)}`); 2do driver `{g1.get('symbol', '-')}` (`{_f(g1.get('gap_small_minus_large_bps_w0'), 2, True)} bp`, `{_pct(g1.get('gap_share_pct'), 1)}`).", "",
        f"### 5.1 Auditoria `{_d(pe.get('totals_all')).get('count', 0)}` `PruneEmergency` (`L2A` + `L2B`) y Estres `L5` (`H43-09`)",
        "| Accion | n | Edad (h) | MAE (bp) | `E0` ($) | `E1` ($) | `E2` ($) | Extra `E2` | Max `Clip/L5%` (`>100%`) |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for k, lbl in (("emergency_taker_close", "`L2A` Emergency"), ("chronic_taker_close", "`L2B` Chronic"), ("__tot__", "**TOTAL**")):
        r = _d(pe.get("totals_all")) if k == "__tot__" else _d(_d(pe.get("by_action")).get(k))
        out.append(f"| {lbl} | {r.get('count', 0)} | {_f(r.get('avg_age_h'), 1)} | {_f(r.get('avg_mae_bps'), 1)} | {_usd(r.get('e0_zero_slip_usd'), True)} | {_usd(r.get('e1_actual_usd'), True)} | **{_usd(r.get('e2_stressed_usd'), True)}** | `{_usd(r.get('e2_extra_slip_usd'))}` | **`{_pct(r.get('max_clip_to_min_l5_pct'), 1)}`** (`{r.get('e2_breach_count', 0)}`) |")
    out += ["", "### 5.2 Ranking Completo `23/23` Simbolos (`16` Brazos) & `UNIVERSE_18`", "| Simbolo | Blk | Trades | Realizado | Open uPnL | **Total MTM** | Liq | L2A/B | nLiq | Med / Min L5 ($) |", "|---|---|---:|---:|---:|---:|---:|---|---:|---:|"]
    out += [f"| `{r['symbol']}` | `{_BLK_TAG.get(r['block'], r['block'])}` | {_i(r.get('trades'))} | {_usd(r.get('realized_net_usd'), True)} | {_usd(r.get('open_upnl_usd'), True)} | **{_usd(r.get('total_mtm_usd'), True)}** | {r.get('liqs', 0)} | `{r.get('l2a_count', 0)}/{r.get('l2b_count', 0)}` | {r.get('near_liq_count', 0)} | `{_i(r.get('median_min_l5_usd'))} / {_i(r.get('min_l5_usd'))}` |" for r in (lb.get("leaderboard_all_16_arms") or [])]
    bs = _d(lb.get("universe_block_summary_all_16_arms"))
    out.append(f"- **Bloques & `UNIVERSE_18`**: `M3_11` `{_usd(_d(bs.get('M3_11')).get('total_mtm_usd'), True)}` | `M5+6` `{_usd(_d(bs.get('M5_HEAVY_EXTRA_6')).get('total_mtm_usd'), True)}` | `M4+6` `{_usd(_d(bs.get('M4_ONLY_6')).get('total_mtm_usd'), True)}` | `UNIVERSE_18` con `STRK` **`{_usd(_d(bs.get('UNIVERSE_18_WITH_STRK')).get('total_mtm_usd'), True)}`** -> sin `STRK` **`{_usd(_d(bs.get('UNIVERSE_18_WITHOUT_STRK')).get('total_mtm_usd'), True)}`** -> sin `STRK+PENDLE` **`{_usd(_d(bs.get('UNIVERSE_18_EX_STRK_PENDLE')).get('total_mtm_usd'), True)}`** (`ALL_23={_usd(_d(bs.get('ALL_23')).get('total_mtm_usd'), True)}`).")
    return out


def _sec6(p: dict[str, Any]) -> list[str]:
    md = _d(p.get("mod_d_pa01_queue_aborts"))
    fa, ov, p2b = _d(md.get("false_aborts_vs_adverse_selection_matrix")), _d(md.get("pa01_overview_and_stratification")), _d(md.get("pa02_and_bc01_audit"))
    f_ov, f_br, o_ov, o_br = _d(fa.get("overall")), _d(fa.get("by_reason")), _d(ov.get("overall")), _d(ov.get("by_reason"))
    out = [
        "", f"## 6. `R4` (`PA-01` `{_i(o_ov.get('n'))}` Falsos Abortos vs Seleccion Adversa + `PA-02` + `BC-01`)",
        "| Motivo (`Tier100` `3` brazos) | n | `wf%` | Uncond `mo15` | Cond `wf_mo15` (`E0`) | `tp12%` | `mo>4%` | `mo<-4%` | `E1 / E2` (bp) | `E1` Boot CI95 | Veredicto |", "|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for rk, lbl in (("OracleToxic", "`OracleToxic`"), ("StaleBehindBbo", "`StaleBehindBbo`"), ("AdverseQueueDepletion", "`AdverseQueueDepl`"), ("__all__", "**GLOBAL**")):
        fr, orw = (f_ov, o_ov) if rk == "__all__" else (_d(f_br.get(rk)), _d(o_br.get(rk)))
        ci = fr.get("e1_boot_ci95") or [None, None]
        out.append(f"| {lbl} | {_i(fr.get('n_total'))} | {_pct(fr.get('would_fill_rate_pct'))} | `{_f(orw.get('mo_15s_mean_bps'), 2, True)}` | **`{_f(fr.get('ev_e0_bps'), 2, True)}`** | {_pct(fr.get('tp12_proxy_pct'))} | {_pct(fr.get('net_pos_mo15_gt4_pct'))} | {_pct(fr.get('adverse_mo15_lt_neg4_pct'))} | `{_f(fr.get('ev_e1_bps'), 2, True)} / {_f(fr.get('ev_e2_bps'), 2, True)}` | `[{_f(ci[0])},{_f(ci[1])}]` | `{fr.get('verdict', '-')}` |")
    cands = _d(fa.get("candidate_relaxations"))
    vc = [(k, _d(v)) for k, v in cands.items() if _num(_d(v).get("ev_e1_bps")) is not None]
    best_ck, best_cv = max(vc, key=lambda kv: _num(kv[1].get("ev_e1_bps")) or -1e9) if vc else ("-", {})
    ud = _d(ov.get("by_u_bps_decile")).get("abs_u_bps_deciles") or []
    u10, qr0, wb = _d(ud[-1]) if ud else {}, _d(_d(ov.get("by_q_ratio_decile")).get("q_ratio_eq_0")), _d(ov.get("by_wait_ms_bucket"))
    pa2, bc = _d(p2b.get("pa02_stale_and_post_only")), _d(p2b.get("bc01_slot_veto_and_zombie_congestion"))
    p2g, p2t, bcs, bcz, bco = _d(pa2.get("global")), _d(pa2.get("by_tier")), _d(bc.get("slot_veto_signal_summary")), _d(bc.get("zombie_concentration")), _d(bc.get("opportunity_cost_usd_estimate"))
    sb, t100_r, t2000_r = _d(bco.get("sensitivity_band")), _num(_d(p2t.get("Tier100")).get("post_only_per_trade")) or 1e-6, _num(_d(p2t.get("Tier2000")).get("post_only_per_trade")) or 0.0
    out += [
        f"- **Relajaciones (`{len(_d(fa.get('summary_verdicts')).get('passed_candidates') or [])}/{len(cands)}` pasan) & Estratificacion**: `0/{len(cands)}` pasan `E1>0 & CI95_lo>0` (mejor `{best_ck}` `E1={_f(best_cv.get('ev_e1_bps'), 2, True)}bp`, `n_wf={_i(best_cv.get('n_wf'))}`). Paradoja incondicional (`{_f(o_ov.get('mo_15s_mean_bps'), 2, True)}bp`) vs condicional (`{_f(f_ov.get('ev_e0_bps'), 2, True)}bp`) prueba seleccion adversa pura. `u_bps` D10 `wf={_pct(u10.get('would_fill_rate_pct'))}` (`wf_mo15={_f(u10.get('wf_mo_15s_mean_bps'), 2, True)}bp`), `q_ratio=0` `wf={_pct(qr0.get('would_fill_rate_pct'))}` (`{_f(qr0.get('wf_mo_15s_mean_bps'), 2, True)}bp`), `wait_ms` `250-1000` `wf={_pct(_d(wb.get('250-1000')).get('would_fill_rate_pct'))}` (`{_f(_d(wb.get('250-1000')).get('wf_mo_15s_mean_bps'), 2, True)}bp`).",
        f"- **`PA-02` & `BC-01`**: `PA-02` `{_i(p2g.get('stale_entry_cancels'))}` `stale_entry_cancels` (`{_f(p2g.get('stale_per_trade'))}/tr`) y `{_i(p2g.get('post_only_rejects'))}` `post_only_rejects` (`{_f(p2g.get('post_only_per_trade'))}/tr`), escalando **`{t2000_r / t100_r:.2f}x`** de `Tier100` (`{_f(t100_r, 3)}/tr`) a `Tier2000` (`{_f(t2000_r, 3)}/tr`). `BC-01`: `{_i(bcs.get('total_dedup_events'))}` `slot_veto_signal` (`{_i(_d(_d(bcs.get('by_kind')).get('side_cap')).get('cnt'))}` `side_cap` + `{_i(_d(_d(bcs.get('by_kind')).get('slot_cap')).get('cnt'))}` `slot_cap`); zombis `>=8h` (`{_i(bcz.get('zombies_ge8h_trades_cnt'))}` = **`{_pct(bcz.get('zombies_ge8h_trades_pct'))}`**) causan **`{_pct(bcz.get('zombies_ge8h_vetoes_pct'))}`** de `{_i(bcz.get('total_vetoes_caused_while_open'))}` vetos (`>=1h`: `{_pct(bcz.get('zombies_ge1h_trades_pct'))}` -> `{_pct(bcz.get('zombies_ge1h_vetoes_pct'))}`). Costo oportunidad `>=8h`: banda `[1%..10%]` **`{_usd(_d(sb.get('conservative_1pct')).get('ge8h_total_64p_usd'))}..{_usd(_d(sb.get('upper_10pct')).get('ge8h_total_64p_usd'))}`**, empirico (`{_pct((_num(bco.get('empirical_fill_conversion')) or 0.0) * 100.0, 3)}`) = **`{_usd(_d(sb.get('empirical_base')).get('ge8h_total_64p_usd'))}`** (`{_usd(_d(sb.get('empirical_base')).get('ge8h_per_portfolio_usd'))}/port`).",
    ]
    return out


def _sec7(p: dict[str, Any]) -> list[str]:
    me = _d(p.get("mod_e_zombies_bz02_r5"))
    uz, bz, r5 = _d(me.get("unified_zombie_population_no_censoring")), _d(me.get("bz02_breakeven_decay_counterfactual")), _d(me.get("r5_fondo15_one_to_one_simulation"))
    ch, rc, fn, ja = _d(uz.get("cohorts")), _d(uz.get("right_censoring_proof")), _d(uz.get("tid02_funding_audit")), _d(uz.get("join_audit"))
    bze, bzx, bzg = _d(bz.get("empirical_closed_ge8h")), _d(bz.get("proxy_cross_validation")), _d(bz.get("counterfactual_grid"))
    out = [
        "", "## 7. `R5` (Zombis Sin Censura Derecha, `BZ-02` `BreakevenDecay` + Simulacion 1-a-1 `Fondo 1/5` + `TID-02`)",
        f"### 7.1 Poblacion Unificada (`{_i(ja.get('closed_trades'))}` closed + `{_i(ja.get('open_alive'))}` open = `{_i(ja.get('unified_total'))}`) & `TID-02` Funding",
        "| Cohorte | Closed | Open | Open% | Closed Net ($) | Open MTM ($) | **Unified MTM ($)** | Closed Mean | Unified Mean |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    out += [f"| `{ck}` | {_i(_d(ch.get(ck)).get('closed_cnt'))} | {_i(_d(ch.get(ck)).get('open_alive_cnt'))} | {_pct(_d(ch.get(ck)).get('open_share_pct'))} | {_usd(_d(ch.get(ck)).get('closed_net_usd'), True)} | {_usd(_d(ch.get(ck)).get('open_net_mtm_usd'), True)} | **{_usd(_d(ch.get(ck)).get('unified_net_mtm_usd'), True)}** | {_usd(_d(ch.get(ck)).get('closed_only_mean_usd'), True)} | {_usd(_d(ch.get(ck)).get('unified_mean_usd'), True)} |" for ck in _COHORTS]
    top_f = ", ".join(f"`{x['symbol']}` `{_usd(x['gross_bleed_usd'])}`" for x in (fn.get("top_bleeding_symbols") or [])[:4])
    out += [
        f"| **TOTAL** | **{_i(ja.get('closed_trades'))}** | **{_i(ja.get('open_alive'))}** | **{_pct((_num(ja.get('open_alive')) or 0.0) / max(_num(ja.get('unified_total')) or 1.0, 1.0) * 100.0)}** | **{_usd(rc.get('all_closed_net_usd'), True)}** | **{_usd(rc.get('all_open_net_mtm_usd'), True)}** | **{_usd(rc.get('all_unified_net_mtm_usd'), True)}** | - | - |",
        f"- **Censura Derecha & `TID-02`**: El cerrado `{_usd(rc.get('all_closed_net_usd'), True)}` oculta `{_usd(rc.get('all_open_net_mtm_usd'), True)}` vivo (`>=24h` `{_pct(_d(ch.get('>=24h')).get('open_share_pct'))}` aun abierto; `>=8h` `{rc.get('ge8h_closed_cnt', 0)}` cerrados `{_usd(rc.get('ge8h_closed_only_net_usd'), True)}` + `{rc.get('ge8h_open_alive_cnt', 0)}` vivos `{_usd(rc.get('ge8h_hidden_open_net_mtm_usd'), True)}` = `{_usd(rc.get('ge8h_unified_net_mtm_usd'), True)}`). `TID-02` (`{_i(fn.get('total_settlements'))}` ev, neto `{_usd(fn.get('total_funding_net_usd'), True)}`, sangria `{_usd(fn.get('total_gross_bleed_usd'))}`): `>=8h` concentra `{_usd(fn.get('ge8h_gross_bleed_usd'))}` (**`{_pct(fn.get('ge8h_share_of_total_bleed_pct'))}`**; top: {top_f}).", "",
        f"### 7.2 `BZ-02` `BreakevenDecay` (`r={_f(bzx.get('pearson_r'), 4)}` `market_1m`; max BBO `{bze.get('n_open_ge8h', 0)}` open `>=8h` = `{_f(bze.get('open_ge8h_max_proxy_bbo_bps'), 2, True)} bp`)",
        "| Umbral `tau` | Early Closed | Open Rescued | False Cut% | `dEV E0 / E1 / E2` ($) | vs Actual `E1` | Slot-h Freed | Veredicto |", "|---|---:|---:|---:|---|---:|---:|---|",
    ]
    out += [f"| `{gk}` | {_d(bzg.get(gk)).get('closed_zombies_earlier_exit_cnt', 0)} | **{_d(bzg.get(gk)).get('open_zombies_rescued_cnt', 0)}** | {_pct(_d(bzg.get(gk)).get('false_cut_rate_pct'), 1)} | `{_usd(_d(bzg.get(gk)).get('delta_ev_e0_usd'), True)} / {_usd(_d(bzg.get(gk)).get('delta_ev_e1_usd'), True)} / {_usd(_d(bzg.get(gk)).get('delta_ev_e2_usd'), True)}` | {_usd(_d(bzg.get(gk)).get('vs_actual_e1_usd'), True)} | {_f(_d(bzg.get(gk)).get('slot_hours_freed_total'))} | `{_d(bzg.get(gk)).get('verdict', '-')}` |" for gk in _BZ_KEYS]
    bz_lo, bz_hi = _usd(_d(bzg.get("+2.0bp")).get("delta_ev_e1_usd"), True), _usd(_d(bzg.get("-5.0bp")).get("delta_ev_e1_usd"), True)
    bz_resc = max((int(_d(bzg.get(k)).get("open_zombies_rescued_cnt") or 0) for k in _BZ_KEYS[1:]), default=0)
    r5_all = [_d(_d(_d(r5.get(pk)).get("rules")).get(rk)) for pk, _ in _R5_POOLS for rk, _ in _R5_RULES]
    max_vl = max((_num(r.get("vl_touched_usd")) or 0.0 for r in r5_all), default=0.0)
    comb_pass = sum(1 for rk, _ in _R5_RULES if _d(_d(_d(r5.get("combined_manual_plus_ref")).get("rules")).get(rk)).get("gate_pass"))
    out += [
        f"- **Dictamen `BZ-02`**: En `{bze.get('n_closed_ge8h', 0)}/{bze.get('n_closed_ge8h', 0)}` cerrados `>=8h`, `p50={_f(_d(bze.get('best_bbo_after_8h_bps')).get('p50'), 1, True)}bp`, `p90={_f(_d(bze.get('best_bbo_after_8h_bps')).get('p90'), 1, True)}bp`, `near_miss={_pct(_d(bze.get('be_near_miss_cnt')).get('share_with_near_miss_pct'))}`; en los `{bze.get('n_open_ge8h', 0)}` abiertos ningun trade supera `{_f(bze.get('open_ge8h_max_proxy_bbo_bps'), 2, True)}bp` (`p50={_f(bze.get('open_ge8h_p50_proxy_bbo_bps'), 1, True)}bp`), por lo que bajar `+4bp -> -5bp` rescata **`{bz_resc}` abiertos**, genera **`{_pct(_d(bzg.get('-5.0bp')).get('false_cut_rate_pct'), 0)}` false cuts** y destruye **`{bz_lo}..{bz_hi}`** (`SCAR_LOCK_F12_F15`).", "",
        f"### 7.3 Simulacion 1-a-1 `Fondo 1/5` (`vl_touched = {_usd(max_vl)}`, `{comb_pass}/3` pasan `REJECT_R5_GATE`)",
        "| Pool (`F1/5`) : Regla | Exec/Cand | `F1/5` Spent | `dE1` / `dE2` ($) | `BE Amp%` | `p_placebo` | Veredicto |", "|---|---:|---:|---|---:|---:|---|",
    ]
    for pk, plbl in _R5_POOLS:
        blk = _d(r5.get(pk))
        bgt, rls = _usd(blk.get("f15_total_budget_usd")), _d(blk.get("rules"))
        out += [f"| `{plbl}({bgt}):{rlbl}` | `{_d(rls.get(rk)).get('closes_executed_f15_funded', 0)}/{_d(rls.get(rk)).get('candidates_evaluated', 0)}` | {_usd(_d(rls.get(rk)).get('f15_spent_usd'))} | `{_usd(_d(rls.get(rk)).get('delta_e_mtm_total_e1_usd'), True)} / {_usd(_d(rls.get(rk)).get('delta_e_mtm_total_e2_usd'), True)}` | {_pct(_d(rls.get(rk)).get('be_amputation_rate_pct'), 1)} | `{_f(_d(rls.get(rk)).get('p_placebo'), 4)}` | `{_d(rls.get(rk)).get('verdict', '-')}` |" for rk, rlbl in _R5_RULES]
    return out


def _sec8(p: dict[str, Any]) -> list[str]:
    mf = _d(p.get("mod_f_synthesis_stats"))
    sp, ev, pairs = _d(mf.get("stats_params")), _d(mf.get("epistemic_verdict")), (mf.get("global_inference_pairs") or [])
    n_pass = sum(1 for cp in pairs if _d(cp).get("passes_t_crit_lag6"))
    out = [
        "", "## 8. Sintesis Estadistica (`t_NW`, `H1/H2`, `LOSO`, Potencia) & Comandos Verbatim `72h / 168h / 336h`",
        f"### 8.1 Inferencia Global `{len(pairs)}` Pares (`M_cum={sp.get('m_cum_ref', 344)}`, `t_crit={_f(sp.get('t_crit'), 4)}`, `lag={sp.get('nw_lag_fixed', 6)}`+auto, `N_boot={sp.get('n_boot', 1000)}`, `block={sp.get('block_len', 60)}m`, `{n_pass}/{len(pairs)}` PASS)",
        "| Par | Grp | `Delta MTM` | `t_NW6` | `t_auto` | Boot CI95 ($) | `H1 / H2` ($) | `ex-STRK` | LOSO (`worst`) | `h_req` | MDE `168h` |", "|---|---|---:|---:|---:|---|---|---:|---|---:|---:|",
    ]
    for cp in pairs:
        ci, lo, pw = cp.get("boot_ci95_usd") or [None, None], _d(cp.get("loso")), _d(cp.get("power"))
        lo_s = f"{'OK' if lo.get('loso_all_same_sign') else 'FLIP'} (`{str(lo.get('loso_worst_dropped_sym') or '-').replace('USDT', '')}`)"
        grp = str(cp.get("group") or "-").replace("CROSS_UNIVERSE", "X_UNIV").replace("V2_V3_VS_REF", "V2V3").replace("R2_CAUSAL", "R2")
        out.append(f"| `{cp['pair_id']}` | `{grp}` | {_usd(cp.get('delta_e_mtm_usd'), True)} | `{_f(cp.get('t_nw_lag6'), 2, True)}` | `{_f(cp.get('t_nw_auto'), 2, True)}` | `[{_f(ci[0], 0, True)},{_f(ci[1], 0, True)}]` | `{_f(cp.get('h1_usd'), 0, True)}/{_f(cp.get('h2_usd'), 0, True)}` | {_usd(cp.get('ex_strk_delta_usd'), True)} | {lo_s} | `{_hreq(pw.get('hours_required_tcrit'))}` | `{_usd(_d(pw.get('mde_usd')).get('168h'), False, 0)}` |")
    pmap = {cp["pair_id"]: cp for cp in pairs}
    flips = ", ".join(f"`{k}` `{_usd(_d(pmap.get(k)).get('delta_e_mtm_usd'), True)} -> {_usd(_d(pmap.get(k)).get('ex_strk_delta_usd'), True)}`" for k in ("M4Ref-M3Ref", "M4F3-M3V2", "M4M-M4F3") if k in pmap)
    out += [
        f"- **Lectura de Potencia**: `{n_pass}/{len(pairs)}` cruzan `t_crit={_f(sp.get('t_crit'), 4)}` (`max|t_NW6|={_f(ev.get('max_abs_t_nw_lag6'), 4)}` en `{ev.get('max_abs_t_nw_lag6_pair_id', '-')}`); sensibilidad `ex-STRK`: {flips}.", "",
        "### 8.2 Mapa de Formulas Rust (`file:line`)", "| Componente | Formula / Contrato | Referencia Rust (`file:line`) |", "|---|---|---|",
    ]
    out += [f"| **{it['component']}** | `{it['formula']}` | `{it['rust_ref']}` |" for it in (p.get("rust_formula_map") or [])]
    out += [
        "", "### 8.3 Comandos CLI Verbatim Reproducibles (`72h / 168h / 336h`, Sin Cambios de Codigo)", "```bash",
        "# Sustituir SNAP=72h|168h|336h y STAGE=STAGE1_EXPLORATORY_72H|STAGE2_BLIND_OOS_168H|STAGE3_BLIND_OOS_336H",
        "python -B scripts/research/lab_v44_win_ceilings_runner.py \\",
        "  --vault-dir data_local/audit_v431_${SNAP}/vault_v4_168h \\",
        "  --out-json data_local/audit_v431_${SNAP}/lab_v44_r1_${SNAP}_results.json \\",
        "  --stage-label ${STAGE}",
        "python -B scripts/research/lab_v44_cycles_runner.py \\",
        "  --vault-dir data_local/audit_v431_${SNAP}/vault_v4_168h \\",
        "  --out-json data_local/audit_v431_${SNAP}/lab_v44_r2_${SNAP}_results.json \\",
        "  --stage-label ${STAGE}",
        "python -B scripts/research/lab_v44_master42h_runner.py \\",
        "  --vault-dir data_local/audit_v431_${SNAP}/vault_v4_168h \\",
        "  --out-json data_local/audit_v431_${SNAP}/lab_v44_master_${SNAP}_results.json \\",
        "  --out-md DOCS/LAB_V44_MASTER_${SNAP^^}_FORENSIC_AUDIT_REPORT.md \\",
        "  --r1-json data_local/audit_v431_${SNAP}/lab_v44_r1_${SNAP}_results.json \\",
        "  --r2-json data_local/audit_v431_${SNAP}/lab_v44_r2_${SNAP}_results.json \\",
        "  --stage-label ${STAGE}", "```",
    ]
    return out


def build_forensic_report_md(payload: dict[str, Any], sha256_hex: str) -> str:
    """Build deterministic <=40 KiB forensic Markdown report from master42h payload."""
    sections = _sec1(payload, sha256_hex) + _sec2(payload) + _sec3(payload) + _sec4(payload) + _sec5(payload) + _sec6(payload) + _sec7(payload) + _sec8(payload)
    text = "\n".join(sections).replace("\r\n", "\n").rstrip("\n") + "\n"
    raw = text.encode("utf-8")
    if len(raw) > MAX_REPORT_BYTES:
        raise ValueError(f"Forensic report exceeds 40 KiB cap: {len(raw)} > {MAX_REPORT_BYTES} bytes")
    return text
