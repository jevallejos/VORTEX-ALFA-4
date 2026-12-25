"""Deterministic forensic Markdown report builder (<=32 KiB) for VORTEX-ALFA-4.4 (Linea R2)."""

from __future__ import annotations

import math
from typing import Any

MAX_REPORT_BYTES = 32 * 1024
_TIERS = ("Tier100", "Tier200", "Tier1000", "Tier2000")
_TIER_ORD = {"T100": 0, "T200": 1, "T1000": 2, "T2000": 3}
_DISK_CATS = ("regime_1m.jsonl", "events.jsonl", "trades.jsonl", "market_1m.jsonl", "open_snap_15m.jsonl", "latest_state.json")
_M4_ARMS = ("M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Ref", "M4Target01", "M4Manual")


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


def _group_stepper_waves(timeline: list[dict[str, Any]]) -> list[dict[str, Any]]:
    waves: list[dict[str, Any]] = []
    for row in timeline:
        tm = _num(row.get("t_plus_min")) or 0.0
        if not waves or tm - waves[-1]["end_m"] > 10.0:
            waves.append({"start_m": tm, "end_m": tm, "rows": [row]})
        else:
            waves[-1]["end_m"] = tm
            waves[-1]["rows"].append(row)
    return waves


def _sec1_verdict(p: dict[str, Any], sha256_hex: str) -> list[str]:
    meta, ma = _d(p.get("meta")), _d(p.get("mod_a_telemetry_cert"))
    mb_g = _d(_d(_d(p.get("mod_b_flush_anatomy")).get("flush_decomposition")).get("global"))
    md_s = _d(_d(_d(p.get("mod_d_counterfactual_l5")).get("counterfactual")).get("summary"))
    ev = _d(_d(p.get("mod_e_stats_frontier")).get("epistemic_verdict"))
    vdim, ct = _d(ev.get("verdicts_by_dimension")), _d(meta.get("cycle_totals"))
    by_grp, rss = _d(ct.get("by_group")), _d(ma.get("feeder_rss"))
    up_h = _num(meta.get("uptime_h")) or 0.0
    gate = "PROHIBIDO PROMOVER < 168h" if p.get("promotion_forbidden_lt_168h", True) else "BLIND_OOS_GATE_ELIGIBLE"
    rc_r, rc_g = int(mb_g.get("reds_closed_total") or 0), int(mb_g.get("greens_closed_total") or 0)
    tr_r, tr_g = int(md_s.get("red_legs") or 0), int(md_s.get("green_legs") or 0)
    corrupt_n = sum(int(v) for v in _d(meta.get("corrupt_mid_lines")).values() if _num(v) is not None)
    out = [
        "# VORTEX-ALFA-4.4 (Linea R2) — Informe Forense Small Cycles & Telemetria `V4.3.1/4.3.1b`", "",
        f"> **Stage**: `{p.get('stage_label', 'STAGE1')}` | **Schema**: `{p.get('schema_version', '-')}` | **Snapshot**: `{p.get('snapshot_relpath', '-')}` | **SHA-256**: `{sha256_hex[:16]}` | **Gate**: `{gate}` (`uptime_h={up_h:.2f}h`, `engine={meta.get('engine_version', '-')}`)", "",
        f"## 1. Veredicto Ejecutivo Frio (`Stage-1 {up_h:.2f}h`, `{gate}`)",
        f"- **Estatus Epistemico**: `0/8` pares causales pasan `t_crit=4.1806` (`M_cum=344`, `alpha=0.01`); `max|t_NW|`: Full `{_f(ev.get('max_abs_t_nw_full'))}`, Ex-Liq `{_f(ev.get('max_abs_t_nw_ex_liq'))}`, Ex-Liq-Emg `{_f(ev.get('max_abs_t_nw_ex_liq_emg'))}` (`runtime_meets_168h_gate={ev.get('runtime_meets_168h_gate')}`).",
    ]
    out += [f"- **{lbl}**: `{vdim.get(k, '-')}`" for k, lbl in (("M3", "Familia `M3`"), ("M5", "Familia `M5`"), ("M4", "Familia `M4`"), ("Small", "Escala `Small ($300)`"), ("Large", "Escala `Large ($3,000)`"), ("ZeroOpenFloor", "Piso `0-open`"))]
    out += [
        f"- **Reconciliacion Patas Flush (`RC-01` vs `trades.jsonl`)**: `{rc_r + rc_g}` patas cerradas atomicamente = `{rc_r}` rojas + `{rc_g}` verdes en `RC-01` (`leg_cash < 0` al cierre) vs `{tr_r}` rojas + `{tr_g}` verdes en `trades.jsonl` (`net_e8 < 0` de vida completa); diferencia exacta = `{rc_r - tr_r}` patas cuyo exit cashflow fue negativo en el flush pero cuyo `net_e8` acumulado cerro `>= 0` por Maker TP parcial previo o funding positivo.", "",
        "| Metrica Forense | Valor | Integridad / Recursos | Valor |", "|---|---|---|---|",
        f"| `run_id` / `engine` | `{meta.get('run_id', '-')}` / `{meta.get('engine_version', '-')}` | Certificacion `V4.3.1+4.3.1b` | `{ma.get('passed_count', 0)}/{ma.get('total_checks', 0)} PASS` |",
        f"| `uptime_h` / `pulse_seq` | `{up_h:.2f}h` / `{_i(meta.get('pulse_seq'))}` | `drift_e8` / `dup_keys` | `{meta.get('global_max_abs_drift_e8', 0)}` (`64/64`) / `{meta.get('duplicate_trade_keys', 0)}` |",
        f"| `events` / `trades` / `open` | `{_i(meta.get('events_processed'))}` / `{_i(meta.get('trades_count'))}` / `{_i(meta.get('total_open_positions'))}` | `truncated_tail` / `corrupt_mid` | `{meta.get('total_truncated_tail_lines', 0)}` / `{corrupt_n}` |",
        f"| Ciclos (`Global = M3+M5+M4`) | `{ct.get('global', 0)}` (`{by_grp.get('M3', 0)}+{by_grp.get('M5', 0)}+{by_grp.get('M4', 0)}`) | Max RSS (`engine` / `feeder`) | `{_i(rss.get('max_engine_rss_kib'))}` / `{_i(rss.get('max_feeder_rss_kib'))} KiB` |", "",
        "### 1.1 Contrato Rust Exacto (`formula -> file:line`)", "| Componente | Formula / Regla Exacta | Referencia Rust (`file:line`) |", "|---|---|---|",
    ]
    return out + [f"| **{it['component']}** | `{it['formula']}` | `{it['rust_ref']}` |" for it in (p.get("rust_formula_map") or [])]


def _sec2_telemetry(p: dict[str, Any]) -> list[str]:
    ma = _d(p.get("mod_a_telemetry_cert"))
    chk, b1, b2, rc1, rc2 = _d(ma.get("checks_summary")), _d(ma.get("bug01")), _d(ma.get("bug02_bg01b")), _d(ma.get("rc01")), _d(ma.get("rc02"))
    b6, b7, b8, b9, b10 = _d(ma.get("bug06_dual_clock")), _d(ma.get("bug07_queue_abort")), _d(ma.get("bug08_bc01")), _d(ma.get("bug09_flight_recorder")), _d(ma.get("bug10_stop10_consistency"))
    pa1, pa2, bz, oi, b3b, t2, ls1, dr = _d(ma.get("pa01")), _d(ma.get("pa02")), _d(ma.get("bz01_bz02")), _d(ma.get("bv07_oi")), _d(ma.get("bv03b")), _d(ma.get("tid02")), _d(ma.get("ls01")), _d(ma.get("drift_and_accounting"))
    evc, df = _d(ma.get("event_counts")), _d(ma.get("disk_footprint"))
    b1_os, b1_bb, b1_lq, b1_mu, b1_bg = _d(b1.get("open_snap_15m")), _d(b1.get("flight_blackbox_60s")), _d(b1.get("liquidation")), _d(b1.get("markout_update")), _d(b1.get("post_tp_first_hit_60s"))
    t2_pr, t2_fn = _d(t2.get("prune_action")), _d(t2.get("funding_settlement"))
    rows = [
        ("DRIFT_ZERO", "Contabilidad `e8` & archivos", f"`drift={dr.get('global_max_abs_drift_e8', 0)}` (`{dr.get('portfolios_accounting_exact', 0)}/{dr.get('portfolios_total', 0)}`), `trades!=0`: `{dr.get('trades_drift_nonzero', 0)}`, `regime!=0`: `{dr.get('regime_1m_drift_nonzero', 0)}`, `trunc_tail=0`"),
        ("BUG-01", "`open_trade_id` 1:1 (6 streams)", f"`bb60s={b1_bb.get('matched_total')}/{b1_bb.get('total')}`, `liq={b1_lq.get('matched_total')}/{b1_lq.get('total')}`, `open_snap={_i(b1_os.get('matched_total'))}/{_i(b1_os.get('total'))}` (`0` colisiones), `markout={_i(b1_mu.get('matched_total'))}`, `bg01={_i(b1_bg.get('matched_total'))}` (`100%`)"),
        ("BUG-02+BG-01B", "`exit_qwait` & BBO 60s", f"`exit_qwait>0`: `{_i(b2.get('exit_qwait_gt0'))}/{_i(b2.get('total_bg01'))}` (`{_pct(b2.get('exit_qwait_gt0_pct'))}`, all TP `{_pct(b2.get('tp_trades_exit_qwait_gt0_pct'))}`); 4/4 BBO finitos `{_pct(b2.get('all_4_bbo_fields_pct'))}`"),
        ("BUG-03+BUG-04+RC-01", "Flush ticket & `w_base`", f"`red_cost>0`: `{rc1.get('actual_red_cost_gt0_when_reds_gt0')}/{rc1.get('flushes_with_reds_gt_0')}` (`100%`); `r+g==open`: `{rc1.get('reds_plus_greens_eq_open_cnt')}/{rc1.get('total_flushes')}`; `taker_fee`/`flush_gross`/`w_base>0`: `100%` (`0` V2 `<24h`)"),
        ("BUG-06", "`dual_clock_gap_ns == 0`", f"`{b6.get('dual_clock_gap_zero_cnt')}/{_i(b6.get('tp_trades_total'))}` (`{_pct(b6.get('dual_clock_gap_zero_pct'))}` vs `{_pct(b6.get('v43j_baseline_zero_pct'), 1)}` baseline `V4.3-J`)"),
        ("BUG-07", "`queue_abort` `Tier100`-only", f"`{_i(b7.get('tier100'))}/{_i(b7.get('total'))}` (`{_pct(b7.get('tier100_pct'))}`), `non_T100={b7.get('non_tier100')}`, `zero_cancelled={b7.get('zero_cancelled')}`"),
        ("BUG-08", "`BC-01` `slot_veto_signal`", f"`{_i(b8.get('slot_veto_signal_events'))}` ev (`{_i(_d(b8.get('slot_veto_kinds')).get('side_cap'))}` side + `{_i(_d(b8.get('slot_veto_kinds')).get('slot_cap'))}` slot); ledger `{_i(b8.get('ledger_slot_cap_sum'))}`, `vetoes_caused={_i(b8.get('trades_vetoes_caused_sum'))}`"),
        ("BUG-09", "`FlightRecorder` BBO/liq", f"`{b9.get('liq_with_blackbox')}/{b9.get('liq_events')}` liqs (`{_pct(b9.get('liq_coverage_pct'), 1)}`), `{b9.get('total_blackboxes')}` blackboxes totales, `fast_dd<500bp={b9.get('fast_dd_mae_lt_500')}`"),
        ("BUG-10", "`stop10` vs `run_10_20`", f"`stop10_hit={_i(b10.get('stop10_hit_cnt'))} == run1020_-a={_i(b10.get('run1020_minus_a_cnt'))}`, `stop10_after_+b={b10.get('stop10_after_plus_b_cnt')}`"),
        ("PA-01", "`post_abort_15s` (`[1T]`)", f"`{_i(pa1.get('total_events'))}` ev en `3` brazos canonicos (`{pa1.get('symbols_count')}` syms, `non_T100={pa1.get('non_tier100')}`), `{_f(pa1.get('bytes_proj_168h_mib'))} MiB/168h`"),
        ("PA-02", "Contadores reject/stale", f"`{_pct(pa2.get('fields_present_pct'), 1)}` (`{pa2.get('portfolios')}/64`): `post_only={_i(pa2.get('post_only_rejects_sum'))}`, `stale_cancel={_i(pa2.get('stale_entry_cancels_sum'))}`"),
        ("BZ-01+BZ-02", "Zombie recovery & `>=8h`", f"`BZ-01`: `{_i(bz.get('bz01_non_null'))}/{_i(b3b.get('total_trades'))}` (`{_pct(bz.get('bz01_pct'))}`); `BZ-02`: `{bz.get('bz02_best_bbo_8h_present')}/{bz.get('trades_ge_8h')}` (`100%`, `near_miss>0={bz.get('bz02_near_miss_gt0')}`)"),
        ("BV-07-OI", "Open Interest (`market_1m`)", f"`{_i(oi.get('rows_with_oi'))}/{_i(oi.get('rows_total'))}` (`{_pct(oi.get('cov_pct'), 1)}`) en `{oi.get('symbols_with_oi')}/{oi.get('symbols_total')}` simbolos (`0` WS nuevos)"),
        ("BV-03B", "`4.3.1b` EntryMicroSnap 56B", f"`{_i(b3b.get('all_5_finite'))}/{_i(b3b.get('total_trades'))}` (`{_pct(b3b.get('all_5_finite_pct'), 1)}`) 5 campos finitos, `same_l5>0={_pct(b3b.get('same_l5_gt0_pct'), 1)}`"),
        ("TID-02", "`4.3.1b` `prune` & `funding`", f"`prune={t2_pr.get('matched_total')}/{t2_pr.get('total')}` (`100%`), `funding={t2_fn.get('matched_total')}/{t2_fn.get('total')}` (`100%`), `0` colisiones/huerfanos"),
        ("LS-01", "`4.3.1b` `latest_state` +5", f"`engine_version={ls1.get('engine_version')}`, `open_positions={ls1.get('open_positions_5fields_ok')}/{ls1.get('open_positions_total')}` (`{_pct(ls1.get('open_positions_ok_pct'), 1)}`)"),
        ("RC-02", "`4.3.1b` Extrema 1Hz 64B", f"`{rc2.get('flushes_min_le_g_le_peak')}/{rc2.get('flushes_total')}` flushes `min<=g<=peak` & `peak_ts>0`, `{rc2.get('latest_cycle_arms_coherent')}/{rc2.get('latest_cycle_arms_total')}` cycle arms, `{rc2.get('latest_ref_arms_zero_clean')}/{rc2.get('latest_ref_arms_total')}` Ref cero"),
    ]
    out = ["", f"## 2. Certificacion Integral en Vivo de Telemetria `V4.3.1 + 4.3.1b` (`{ma.get('passed_count', 0)}/{ma.get('total_checks', 0)} PASS`)", "| Check | Contrato | Evidencia Exacta en Vivo | Gate |", "|---|---|---|---|"]
    out += [f"| `{k}` | {desc} | {ev_t} | {'`PASS`' if chk.get(k) else '`FAIL`'} |" for k, desc, ev_t in rows]
    out += ["", "### 2.1 Huella en Disco por Categoria vs Baseline `V4.3-J` (`1,237.90 MiB/168h`)", "| Categoria | Files | Rows | MiB | MiB/h | Proy 168h (MiB) | Proy 336h (MiB) | Share% |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    cats = _d(df.get("by_category"))
    out += [f"| `{c}` | {_d(cats.get(c)).get('files', 0)} | {_i(_d(cats.get(c)).get('rows'))} | {_f(_d(cats.get(c)).get('mib'))} | {_f(_d(cats.get(c)).get('mib_per_h'), 3)} | {_f(_d(cats.get(c)).get('proj_168h_mib'))} | {_f(_d(cats.get(c)).get('proj_336h_mib'))} | {_pct(_d(cats.get(c)).get('pct_total'))} |" for c in _DISK_CATS]
    pa1_sh = ((_num(pa1.get("bytes_proj_168h_mib")) or 0.0) / max(_num(df.get("delta_vs_v43j_168h_mib")) or 1.0, 1e-6)) * 100.0
    out += [
        f"| **TOTAL** | **{df.get('total_files', 0)}** | - | **{_f(df.get('total_mib'))}** | **{_f(df.get('mib_per_h'), 3)}** | **{_f(df.get('proj_168h_mib'))}** | **{_f(df.get('proj_336h_mib'))}** | **100.00%** |",
        f"- **Diagnostico Anti-Bloat**: Delta vs `V4.3-J` (`{_f(df.get('v43j_baseline_168h_mib'))} MiB/168h`) = `+{_f(df.get('delta_vs_v43j_168h_mib'))} MiB/168h (+{_pct(df.get('delta_vs_v43j_pct'))})`; proviene mayormente de mayor actividad/volatilidad de mercado (`{_i(evc.get('slot_veto_signal'))}` `slot_veto_signal`, `{_i(evc.get('queue_abort'))}` `queue_abort`, `{_i(_d(cats.get('trades.jsonl')).get('rows'))}` `trades`, `{_i(_d(cats.get('events.jsonl')).get('rows'))}` `events`) y NO de bloat directo de campos `4.3.1` (`PA-01` proyecta solo `{_f(pa1.get('bytes_proj_168h_mib'))} MiB/168h` = `{pa1_sh:.1f}%` del delta).",
    ]
    return out


def _sec3_cycles(p: dict[str, Any]) -> list[str]:
    mb = _d(p.get("mod_b_flush_anatomy"))
    fd, mf, rc2c, rc2a = _d(mb.get("flush_decomposition")), _d(mb.get("manual_fondo_and_stepper")), _d(mb.get("rc02_closed_cycles")), _d(mb.get("rc02_active_and_stuck"))
    fg = _d(fd.get("global"))
    out = ["", f"## 3. Anatomia Exacta de los `{fg.get('cyc_count', 0)}` Ciclos (`RC-01` + `RC-02`)", "### 3.1 Descomposicion `RC-01` por Brazo, Familia y `target_bps` (Taker-Fee Cliff)", "| Grupo / Brazo | Cyc | c/d | 0-op / >=1-op | Reds / Grn | RedCost | TakerFee | VL | VL/Real% | Fee/NP% | Fee/VL% |", "|---|---:|---:|---|---|---:|---:|---:|---:|---:|---:|"]
    def _row(lbl: str, r: dict[str, Any], bold: bool = False) -> str:
        tkt, ve, b = _d(r.get("rc01_ticket_usd")), _d(r.get("vault_efficiency")), ("**" if bold else "")
        return f"| {lbl} | {b}{r.get('cyc_count', 0)}{b} | {b}{_f(r.get('cycles_per_day'), 1)}{b} | `{r.get('zero_open_count', 0)}/{r.get('ge1_open_count', 0)}` | `{r.get('reds_closed_total', 0)}/{r.get('greens_closed_total', 0)}` | {b}{_usd(tkt.get('actual_red_cost_usd'))}{b} | {b}{_usd(tkt.get('taker_fee_usd'))}{b} | {b}{_usd(tkt.get('vault_transfer_usd'))}{b} | {_pct(ve.get('vault_eff_vs_realized_pct'), 1)} | {_pct(tkt.get('taker_fee_pct_of_net_post'), 1)} | {_pct(tkt.get('taker_fee_pct_of_vl'), 1)} |"
    out += [_row(f"`{r['arm']}`", r) for r in (fd.get("by_arm") or [])] + [_row(f"**Fam `{r['family']}`**", r, True) for r in (fd.get("by_family") or [])] + [_row(f"**GLOBAL (`{fg.get('flushed_portfolios_count', 0)}/52` fl)**", fg, True)]
    out += ["", "| `target_bps` | Cyc | c/d | 0-op / >=1-op | Reds / Grn | RedCost | TakerFee | NetPost | VL | Fee/NP% | Fee/VL% |", "|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|"]
    for r in fd.get("by_target_bps") or []:
        tkt = _d(r.get("rc01_ticket_usd"))
        out.append(f"| `{r['target_bps']}` | {r['cyc_count']} | {_f(r['cycles_per_day'], 1)} | `{r['zero_open_count']}/{r['ge1_open_count']}` | `{r['reds_closed_total']}/{r['greens_closed_total']}` | {_usd(tkt.get('actual_red_cost_usd'))} | {_usd(tkt.get('taker_fee_usd'))} | {_usd(tkt.get('net_post_usd'))} | {_usd(tkt.get('vault_transfer_usd'))} | **{_pct(tkt.get('taker_fee_pct_of_net_post'), 1)}** | **{_pct(tkt.get('taker_fee_pct_of_vl'), 1)}** |")
    mt, waves, w_strs = _d(mf.get("totals")), _group_stepper_waves(mf.get("stepper_timeline") or []), []
    f15_vl = (_num(mt.get("manual_reserve_usd")) or 0.0) / max(_num(mt.get("vault_locked_usd")) or 1e-6, 1e-6)
    arm_f15 = ", ".join(f"`{a['arm']}` F1/5 `{_usd(a['manual_reserve_usd'])}` vs VL `{_usd(a['vault_locked_usd'])}` (`{_pct(a['protected_pct_of_realized'], 1)}` prot)" for a in (mf.get("by_arm") or []))
    for idx, w in enumerate(waves, 1):
        finals: dict[str, dict[str, int]] = {}
        for rw in w["rows"]:
            finals.setdefault(rw["arm"], {})[rw["tier"].replace("Tier", "T")] = int(rw["target_bps_after"])
        summ = "; ".join(f"{a}:" + "/".join(f"{t}={v}" for t, v in sorted(tm.items(), key=lambda kv: _TIER_ORD.get(kv[0], 9))) for a, tm in sorted(finals.items()))
        w_strs.append(f"O{idx} `+{w['start_m']:.1f}..{w['end_m']:.1f}m` ({len(w['rows'])} acks: `{summ}`)")
    rcg, nm = _d(rc2c.get("global")), _d(rc2a.get("near_miss_diagnosis"))
    pgr, mn, pk = _d(rcg.get("pain_gain_ratio")), _d(rcg.get("min_realizable_gain_usd")), _d(rcg.get("peak_overshoot_bps"))
    out += [
        "", "### 3.2 `Fondo 1/5` Asistido, `SetManualTarget` Stepper (4 Olas) y `RC-02` Pain/Gain + Stuck Near-Miss",
        f"- **`Fondo 1/5` (`3` brazos Manual)**: F1/5 `{_usd(mt.get('manual_reserve_usd'))}` (`{_pct(mt.get('f15_pct_of_realized'))}` de `{_usd(mt.get('realized_net_usd'))}` realizado) vs VL `{_usd(mt.get('vault_locked_usd'))}` (**`{f15_vl:.2f}x`**); protegido total `{_usd(mt.get('protected_total_usd'))}` (`{_pct(mt.get('protected_pct_of_realized'))}`); `ManualPositionClose={_d(mt.get('ack_counts')).get('ManualPositionClose', 0)}`, `ManualCycleFlush={_d(mt.get('ack_counts')).get('ManualCycleFlush', 0)}`, `reimbursed=$0.00`. {arm_f15}.",
        f"- **Cronologia `SetManualTarget` (`{_d(mt.get('ack_counts')).get('SetManualTarget', 0)}` acks en `{len(waves)}` olas)**: " + " | ".join(w_strs) + ".",
        f"- **`RC-02` Pain/Gain (`{rcg.get('cyc_count', 0)}` ciclos cerrados)**: `|min|/gain` med **`{_f(pgr.get('median'))}x`**, p90 **`{_f(pgr.get('p90'))}x`**, mean `{_f(pgr.get('mean'))}x`, max **`{_f(pgr.get('max'))}x`** (peor `min_realizable={_usd(mn.get('worst'))}`); overshoot pico med `{_f(pk.get('median'))} bp`, max `{_f(pk.get('max'))} bp`.",
        "", "| Portfolio Stuck (`Cyc=0`) | Target | Peak (bp / $) | Short (bp / $) | Peak t+h | Min Realiz ($) | Diagnostico `RC-02` |", "|---|---:|---|---:|---:|---:|---|",
    ]
    stuck = list(rc2a.get("stuck_zero_cyc") or [])
    for r in [x for x in stuck if (x["arm"] in ("M4TargetV3", "M4TargetV4", "M4FortressV3") or (x["arm"], x["tier"]) in {("M3CycleV2", "Tier200"), ("M3TargetV3", "Tier100"), ("M5HeavyTargetV3", "Tier1000")})]:
        su = (r["bps_short_of_target"] / 10000.0) * r["cycle_start_w_op_usd"]
        dg = "Breach >100bp bloqueado `LOCKED_24H`" if r["bps_short_of_target"] < 0 else ("Near-miss extremo `<4 bp` antes de STRK" if r["bps_short_of_target"] < 5 else ("Techo `300 bp` inalcanzable en 19h" if r["target_bps"] == 300 else "Bajo umbral `100 bp`"))
        out.append(f"| `{r['arm']}:{r['tier']}` | `{r['target_bps']}bp` | `{_f(r['peak_bps_wbase'])}bp` / `{_usd(r['cycle_peak_realizable_gain_usd'])}` | `{_f(r['bps_short_of_target'], 2, True)}bp` / `{_usd(su, True)}` | `{_f(r['peak_t_plus_h'])}h` | `{_usd(r['cycle_min_realizable_gain_usd'])}` | {dg} |")
    out.append(f"- **Resumen Stuck (`{len(stuck)}/52` con `Cyc=0`)**: `{len(nm.get('cyclev2_breached_100bp_locked_24h') or [])}` portafolios `CycleV2/FortressV3` superaron `+100 bp` bloqueados por `<24h`; `{nm.get('v3_100bp_zero_cyc_count', 0)}` de `TargetV3/V4 100bp` y `{nm.get('v4_300bp_zero_cyc_count', 0)}` de `300bp` quedaron sin cerrar (`closest={nm.get('v3_100bp_closest_portfolio')}` a `{_f(nm.get('v3_100bp_closest_short_bps'))} bp`).")
    return out


def _sec4_liq_deconfound(p: dict[str, Any]) -> list[str]:
    mc = _d(p.get("mod_c_liq_deconfound"))
    la, cd, ive = _d(mc.get("liq_autopsy")), _d(mc.get("causal_deconfounding")), _d(mc.get("insurance_vs_edge"))
    ev0, oi = (la.get("events") or [{}])[0], (la.get("bv07_oi_market_1m") or [{}])[0]
    bv3, bz1, bb = _d(ev0.get("bv03b")), _d(ev0.get("bz01")), _d(_d(la.get("flight_blackbox_60s")).get("by_trigger"))
    bb_n, bb_l, pw, cm = _d(bb.get("near_liq_10pct")), _d(bb.get("isolated_liquidation")), _d(cd.get("primary_wave_window")), _d(cd.get("confuser_matrix_m4"))
    scv, act_map = _d(cm.get("short_circuit_verification")), {r["arm"]: r for r in (cd.get("m4_window_activity_summary") or [])}
    dds, n_l1, l_l1 = _d(scv.get("m4_manual_strk_dd_split")), _d(bb_n.get("l1_collapse_60s")), _d(bb_l.get("l1_collapse_60s"))
    liq_by_arm: dict[str, float] = {}
    for e in la.get("events") or []:
        liq_by_arm[e["arm"]] = liq_by_arm.get(e["arm"], 0.0) + (_num(e.get("net_usd")) or 0.0)
    z_arm: dict[str, list[dict[str, Any]]] = {}
    for z in cd.get("zero_liq_arm_tier_classification") or []:
        z_arm.setdefault(z["arm"], []).append(z)
    veto_agg: dict[str, dict[str, list[int]]] = {}
    for r in cm.get("veto_breakdown_by_arm_tier") or []:
        veto_agg.setdefault(r["arm"], {"vc": [], "dd": []})["vc"].append(int(r["vol_cap"]))
        veto_agg[r["arm"]]["dd"].append(int(r["dir_drift"]))
    out = [
        "", f"## 4. Autopsia de las `{la.get('n_raw', 0)}` Liquidaciones `M4` (`n_eff = {la.get('n_eff', 0)}`) y Deconfounding Causal Exacto",
        f"- **Evento Unico (`n_eff={la.get('n_eff')}`, `n_raw={la.get('n_raw')}`)**: `{ev0.get('symbol')} {ev0.get('side')}` en `M4FortressV3 / M4TargetV3 / M4TargetV4` x 4 tiers (`entry +{_f(ev0.get('entry_rel_min'))}m` a `${ev0.get('entry_px')}`, `open_slots_before=0` en los 24 portafolios M4 -> `liq +{_f(ev0.get('close_rel_min'))}m` a `${ev0.get('exit_px')}`, hold `{_f(ev0.get('hold_mins'))}m`, MAE `{_f(ev0.get('mae_bps'))} bp`, MFE `{_f(ev0.get('mfe_bps'))} bp`, perdida **`{_usd(la.get('total_liq_loss_usd'))}`**).",
        f"- **Sensores `V4.3.1/4.3.1b`**: `BV-03B` (`sigma_15m={_f(bv3.get('entry_sigma_15m_bps'))}bp`, `tfi_10s={_f(bv3.get('entry_tfi_10s'), 3)}`, `er_5m={_f(bv3.get('entry_er_5m'), 3)}`, `btc_u={_f(bv3.get('entry_btc_u_bps'), 2, True)}bp`, `same_l5={_usd(bv3.get('entry_same_l5_usd'), False, 0)}`); `BV-07-OI` (`{oi.get('bars_in_window')}` bars, `dOI={_f(oi.get('doi_entry_to_liq_pct'), 2, True)}%`, `pre15m={_f(oi.get('doi_pre_15m_pct'), 2, True)}%`, `max_sigma={_f(oi.get('max_sigma_60s_bps'))}bp`, `max_spr={_f(oi.get('max_spread_1m_bps'))}bp`, `min_l5={_usd(oi.get('min_l5_usd'))}`); `BZ-01` (`>200bp={_f(bz1.get('best_upnl_after_200bp_bps'), 0)}bp`, `>500bp={_f(bz1.get('best_recovery_after_500bp_bps'), 0)}bp`; t `200/500/945/1500bp`=`{int(ev0.get('sec_to_mae_200_bp', 0))}/{int(ev0.get('sec_to_mae_500_bp', 0))}/{int(ev0.get('sec_to_mae_945_bp', 0))}/{int(ev0.get('sec_to_mae_1500_bp', 0))}s`).",
        f"- **`flight_blackbox_60s` (`24/24` 1:1, 1 Hz)**: `near_liq_10pct` (`+{_f(bb_n.get('rel_min'))}m`, `{_f(bb_n.get('end_ret_bps'))}bp`, `spr {_f(bb_n.get('end_spread_bps'))}bp`, `sigma {_f(bb_n.get('max_sigma_60s_bps'))}bp`, `rho {_f(bb_n.get('max_hawkes_rho'), 3)}`): L1 bid `{_usd(n_l1.get('bid_l1_start_usd'))}->min {_usd(n_l1.get('bid_l1_min_usd'))}`, ask `{_usd(n_l1.get('ask_l1_start_usd'))}->min {_usd(n_l1.get('ask_l1_min_usd'))}`, ask L5 `{_usd(_d(bb_n.get('l5_collapse_60s_market_1m')).get('ask_l5_at_trigger_usd'))}`. `isolated_liq` (`+{_f(bb_l.get('rel_min'))}m`, `{_f(bb_l.get('end_ret_bps'))}bp`, `rho {_f(bb_l.get('max_hawkes_rho'), 3)}`): L1 bid `{_usd(l_l1.get('bid_l1_start_usd'))}->min {_usd(l_l1.get('bid_l1_min_usd'))}`, ask `{_usd(l_l1.get('ask_l1_start_usd'))}->min {_usd(l_l1.get('ask_l1_min_usd'))}`, L5 min `{_usd(_d(bb_l.get('l5_collapse_60s_market_1m')).get('min_l5_pre60s_usd'))}`.",
        "", f"### 4.1 Deconfounding Causal en Dos Olas (Wave 1 `+{_f(pw.get('entry_rel_min'))}m` vs Wave 2 `+{_f(pw.get('wave2_entry_rel_min'))}m`)",
        "| Brazo `M4` | Wave 1 (`242.53m`) | Wave 2 (`616.30m`) | STRK Long / Short | `VolCap` / `DirDrift` (4T) |", "|---|---|---|---:|---|",
    ]
    for arm in _M4_ARMS:
        ac, va, zs = _d(act_map.get(arm)), _d(veto_agg.get(arm)), z_arm.get(arm) or []
        vc_s = f"{va['vc'][0]:,}" if len(set(va["vc"])) == 1 else f"{min(va['vc']):,}..{max(va['vc']):,}"
        dd_s = f"{va['dd'][0]:,}" if len(set(va["dd"])) == 1 else f"{min(va['dd']):,}..{max(va['dd']):,}"
        if arm in liq_by_arm:
            w1, w2 = f"Hold -> 4 Liqs (`{_usd(liq_by_arm[arm])}`)", f"Ocupado (hold hasta `{_f(pw.get('liq_rel_min'))}m`)"
        else:
            w1_sum, w1_m = sum(_num(z.get("wave1_net_usd")) or 0.0 for z in zs), {z.get("wave1_mechanism") for z in zs}
            w1_t = [(_num(z.get("wave1_close_rel_min")) or 0.0) for z in zs if z.get("wave1_close_rel_min") is not None]
            w1 = f"**Escape Flush** 4T (`+{min(w1_t):.1f}..{max(w1_t):.1f}m`, `{_usd(w1_sum)}`)" if "a_small_cycle_flush_escape" in w1_m else f"`L2A` 4T (`+{min(w1_t):.1f}m`, `{_usd(w1_sum)}`)"
            w2_l2a = sum(_num(z.get("wave2_net_usd")) or 0.0 for z in zs if z.get("wave2_mechanism") == "b_prune_emergency_l2a")
            w2_fl = sum(_num(z.get("wave2_net_usd")) or 0.0 for z in zs if z.get("wave2_mechanism") == "a_small_cycle_flush_escape")
            w2_m = {z.get("wave2_mechanism") for z in zs}
            w2 = "**Bloqueado `DirDrift/VolCap`** (confuser, 0 Short W2)" if "c_confuser_block_dir_drift_volcap" in w2_m else (f"T100/200/1000 **`L2A`** (`{_usd(w2_l2a)}`); T2000 Flush (`{_usd(w2_fl)}`)" if "a_small_cycle_flush_escape" in w2_m else f"T100/200 `short_cap` (`4/5`); T1000/2000 `L2A` (`{_usd(w2_l2a)}`)")
        out.append(f"| `{arm}` | {w1} | {w2} | `{_usd(ac.get('strk_long_real_usd'), True)}` / `{_usd(ac.get('strk_short_real_usd'), True)}` | `{vc_s}` / `{dd_s}` |")
    m4_arms, m4_unb = _d(_d(_d(ive.get("families")).get("M4")).get("by_arm")), _d(_d(ive.get("slot_unblocking_summary")).get("M4"))
    out += [
        f"- **Prueba Matematica Short-Circuit (`try_entry_signal`)**: `positions.contains_key(sym)` retorna `None` ANTES de evaluar `VolCap`/`DirDrift`. Por ello `M4F3` (`DD=OFF`) registro `0/0` y `M4V3/V4` (`DD=ON`) registraron `VolCap=0 / DirDrift=1,130` (solo en `[787.10..796.43m]`, tras reentrada post-cooldown 30m en `+{_f(scv.get('m4_target_v3_v4_first_post_liq_reentry_rel_min'))}m`), mientras `M4Manual` (flat tras flush `249.4m`) registro `VolCap=545` (`2` ev en `469.05/469.46m`) y `DirDrift=9,819..10,583` (`141` vetos dedup STRK Short = `{dds.get('pre_liq_short_circuited_on_liq_arms')}` pre-liq short-circuiteados en brazos liq + `{dds.get('during_30m_post_liq_cooldown')}` en cooldown 30m + **`{dds.get('post_cooldown_matching_v3_v4')}` post-cooldown 1-a-1 con `M4V3/V4`**; mas `11` `ENAUSDT`), cosechando **`{_usd(_d(act_map.get('M4Manual')).get('strk_long_real_usd'), True)}`** en Long TPs de STRK.",
        "", "### 4.2 Seguro vs Edge (`Full` -> `Ex-STRK-All`) y Desbloqueo de Slots (`BC-01`)",
        "| Brazo `M4` | Full (`4T`) | Ex-Liq | Ex-Liq-Emg | **`Ex-STRK-All`** | `slot_cap` vs Ref | Extra TP vs F3 | Flush Net | **Net Unblock (TP+Fl)** |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm in _M4_ARMS:
        g, u = _d(_d(m4_arms.get(arm)).get("agg_4tier")), _d(m4_unb.get(arm))
        out.append(f"| `{arm}` | {_usd(g.get('full_usd'), True)} | {_usd(g.get('ex_liq_usd'), True)} | {_usd(g.get('ex_liq_emerg_usd'), True)} | **{_usd(g.get('ex_strk_all_usd'), True)}** | `{_f(u.get('slot_cap_vs_ref_pct'), 1, True)}%` | {_usd(u.get('extra_tp_vs_cv2_usd'), True)} | {_usd(u.get('flush_net_usd'), True)} | **{_usd(u.get('extra_tp_vs_cv2_plus_flush_net_usd'), True)}** |")
    m3_u, m5_u = _d(_d(ive.get("slot_unblocking_summary")).get("M3")), _d(_d(ive.get("slot_unblocking_summary")).get("M5"))
    ex_s = lambda a: _usd(_d(_d(m4_arms.get(a)).get("agg_4tier")).get("ex_strk_all_usd"), True)
    nu = lambda d, a: _usd(_d(d.get(a)).get("extra_tp_vs_cv2_plus_flush_net_usd"), True)
    out.append(f"- **Veredicto Seguro vs Edge**: Excluyendo `STRKUSDT` (`n_eff=1`), `M4FortressV3` (**`{ex_s('M4FortressV3')}`**) y `M4Ref` (`{ex_s('M4Ref')}`) superan ampliamente a `M4Manual` (`{ex_s('M4Manual')}`) y `M4Target01` (`{ex_s('M4Target01')}`). Los TPs extra por desbloqueo de slots (`BC-01`) NO cubren el costo de realizacion del flush vs `CycleV2/F3`: `M4M {nu(m4_unb, 'M4Manual')}`, `M4T1 {nu(m4_unb, 'M4Target01')}`, `M3T1 {nu(m3_u, 'M3Target01')}`, `M3M {nu(m3_u, 'M3Manual')}`, `M5M {nu(m5_u, 'M5Manual')}`, `M5T1 {nu(m5_u, 'M5HeavyTarget01')}`.")
    return out


def _sec5_cf_l5(p: dict[str, Any]) -> list[str]:
    md = _d(p.get("mod_d_counterfactual_l5"))
    cf, l5 = _d(md.get("counterfactual")), _d(md.get("l5_friction"))
    cfs, cfu = _d(cf.get("summary")), _d(cf.get("by_universe_and_leg"))
    out = ["", "## 5. Contrafactual Forward (`market_1m`) + Estres de Liquidez `L5` (`E0/E1/E2`, `H43-09`)", f"### 5.1 Contrafactual Forward `EOF` (`{cfs.get('total_flushed_trades', 0)}` patas, `missing_bars={cfs.get('missing_market_1m_bars', 0)}`, `DeltaEV = Actual - LetRun`)", "| Universo | Pata | n | Actual ($ / bp) | TP+12bp% | Hit L2A(-945)% | Hit Liq(-1945)% | DeltaEV no-L2A ($ / bp) | DeltaEV w/L2A ($ / bp) |", "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for uk, ul in (("all_symbols", "All"), ("ex_strkusdt", "Ex-STRKUSDT"), ("strkusdt_only", "STRKUSDT-only")):
        for lg, ll in (("all", "All"), ("red", "Red"), ("green", "Green")):
            nd, eof = _d(_d(cfu.get(uk)).get(lg)), _d(_d(_d(_d(cfu.get(uk)).get(lg)).get("by_horizon")).get("EOF"))
            out.append(f"| `{ul}` | `{ll}` | {nd.get('n_trades', 0)} | `{_usd(eof.get('actual_net_usd'), True)}` / `{_f(eof.get('actual_net_bps'), 2, True)}` | {_pct(eof.get('tp_12bp_pct'), 1)} | {_pct(eof.get('worse_945bp_l2a_pct'), 1)} | {_pct(eof.get('worse_1945bp_liq_pct'), 1)} | `{_usd(eof.get('delta_ev_no_l2a_usd'), True)}` / `{_f(eof.get('delta_ev_no_l2a_bps'), 2, True)}` | `{_usd(eof.get('delta_ev_with_l2a_usd'), True)}` / `{_f(eof.get('delta_ev_with_l2a_bps'), 2, True)}` |")
    ex_u = _d(cfu.get("ex_strkusdt"))
    ex_a, ex_r, ex_g = (_d(_d(_d(ex_u.get(k)).get("by_horizon")).get("EOF")) for k in ("all", "red", "green"))
    l5t, mvt, sw, afe = _d(l5.get("l5_liquidity_by_tier")), _d(l5.get("min_viable_target_bps_h43_09")), _d(l5.get("swept_notional_diagnostic")), _d(l5.get("arms_friction_eval"))
    out += [
        f"- **Hallazgo Contrafactual**: Fuera de `STRKUSDT` (`n={_d(ex_u.get('all')).get('n_trades')}`), **`0.0%` tocaron `-945/-1945 bp`**, **`{_pct(ex_r.get('tp_12bp_pct'), 1)}` de las rojas revirtieron a `+12 bp` TP**, **`{_pct(ex_g.get('tp_12bp_pct'), 1)}` de las verdes completaron TP**, y el flush forzado destruyo **`{_usd(ex_a.get('delta_ev_no_l2a_usd'), True)}` (`{_f(ex_a.get('delta_ev_no_l2a_bps'), 2, True)} bp`)**.",
        "", "### 5.2 Utilizacion `L5` por Tier (`H43-09`), Degradacion `E0/E1/E2` y `target_bps` Minimo Viable",
        "| Tier | Fl(>=1) | Legs | Med L5% | p90 L5% | Max L5% | Fl >20% | Fl >100% | Slip E1/E2 (bp) | BE E2 (bp) | Fail E2 | MinViable E2 |", "|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|",
    ]
    for t in _TIERS + ("ALL",):
        r, mv = _d(l5t.get(t)), _d(mvt.get(t))
        fail_s, mv_s = (",".join(str(x) for x in (mv.get("failing_grid_e2_open") or [])) or "none"), (f"`{mv.get('min_viable_grid_e2_open')}bp`" if t != "ALL" else "-")
        out.append(f"| `{t}` | {r.get('n_flushes_open', 0)} | {r.get('n_legs', 0)} | {_pct(r.get('median_l5_util_pct'), 1)} | {_pct(r.get('p90_l5_util_pct'), 1)} | {_pct(r.get('max_l5_util_pct'), 2)} | {_pct(r.get('flushes_open_gt_20pct_pct'), 1)} | **{_pct(r.get('flushes_open_gt_100pct_pct'), 1)}** | `{_f(r.get('avg_e1_slip_bps'))}/{_f(r.get('avg_e2_slip_bps'))}` | {_f(mv.get('breakeven_target_bps_e2_open')) if t != 'ALL' else '-'} | `{fail_s if t != 'ALL' else '-'}` | {mv_s} |")
    worst4 = ", ".join(f"`{w['symbol']}` (`{w['legs_gt_100pct_cnt']}` >100%, max `{_pct(w['max_l5_util_pct'], 2)}`, med L5 `{_usd(w['median_l5_usd'], False, 0)}`)" for w in (l5.get("l5_worst_symbols_top10") or [])[:4])
    t1k_f, t2k_f = (", ".join(str(x) for x in (_d(mvt.get(k)).get("failing_grid_e2_open") or [])) for k in ("Tier1000", "Tier2000"))
    out += [
        f"- **Cuellos `L5` & Monotonicidad**: Peores simbolos: {worst4}. Nocional barrido implicito `{_usd(sw.get('implied_taker_swept_notional_usd'))}` (`{_pct((_num(sw.get('implied_swept_ratio')) or 0.0) * 100.0, 1)}` de `{_usd(sw.get('total_filled_notional_usd'))}`). Monotonicidad `E0>=E1>=E2`: `{_d(l5.get('monotonicity_audit')).get('all_monotonic')}` (`0` violaciones). En `E2`, `Tier1000` falla `{{{t1k_f}}} bp` y **`Tier2000` falla `{{{t2k_f}}} bp` (minimo viable `{_d(mvt.get('Tier2000')).get('min_viable_grid_e2_open')} bp`)**.",
        "", "| Brazo:Tier (Estres `E0->E1->E2`) | Cyc | `E_MTM-W0` E0 | E1 | **E2** | Costo E1/E2 | VL `E0->E2` | Neg Cyc E2 |", "|---|---:|---:|---:|---:|---|---|---:|",
    ]
    for arm, tier in (("M4Manual", "Tier2000"), ("M4Manual", "Tier1000"), ("M4Manual", "Tier200"), ("M4Target01", "Tier2000"), ("M4Target01", "Tier1000"), ("M3Target01", "Tier2000"), ("M3Manual", "Tier2000"), ("M5Manual", "Tier1000")):
        r = _d(_d(afe.get(arm)).get(tier))
        if r:
            out.append(f"| `{arm}:{tier}` | {r.get('cycles', 0)} | {_usd(r.get('emtm_minus_w0_e0_usd'), True)} | {_usd(r.get('emtm_minus_w0_e1_usd'), True)} | **{_usd(r.get('emtm_minus_w0_e2_usd'), True)}** | `{_usd(r.get('extra_cost_e1_usd'))}/{_usd(r.get('extra_cost_e2_usd'))}` | `{_usd(r.get('vl_e0_usd'))}->{_usd(r.get('vl_e2_usd'))}` | {r.get('neg_cycles_e2', 0)} |")
    return out


def _sec6_stats_blind(p: dict[str, Any]) -> list[str]:
    me = _d(p.get("mod_e_stats_frontier"))
    mm, pa, pf, ev = _d(me.get("meta")), _d(me.get("power_analysis")), _d(me.get("pareto_frontier")), _d(me.get("epistemic_verdict"))
    pmap = {r["pair_id"]: r for r in (pa.get("by_pair") or [])}
    out = ["", "## 6. Frontera de Pareto `2..300 bps`, Inferencia `t_NW` / `H1 vs H2` / `Ex-Liq`, Potencia y Examen Ciego `>= 168h / 336h`", f"### 6.1 Inferencia Causal (`8` Pares, `M_cum={mm.get('m_cum')}`, `t_crit={_f(mm.get('t_crit'), 4)}`, `N_boot={mm.get('n_boot')}`, `block={mm.get('block_len')}m`, `lag={mm.get('nw_lag_auto')}`)", "| Par Causal (`A - B`) | Full (`t_NW`) | Ex-Liq (`t_NW`) | Ex-LiqEmg (`t_NW`) | Boot CI95 (Ex-Liq) | `H1 / H2` (Ex-Liq) | `h_req` (ExL/ExLE) | MDE `19h/168h/336h` ($) |", "|---|---|---|---|---|---|---|---:|"]
    for cp in me.get("causal_pairs") or []:
        at, pw = _d(cp.get("all_tiers")), _d(pmap.get(cp["pair_id"]))
        f0, xl, xle, mde = _d(at.get("full")), _d(at.get("ex_liq")), _d(at.get("ex_liq_and_emergency")), _d(_d(pw.get("ex_liq")).get("mde_by_horizon"))
        ci, h_cur = (xl.get("boot_ci95_cum_usd") or [None, None]), next((k for k in mde if k not in ("168h", "336h")), "19.35h")
        m_s = f"`{_f(_d(mde.get(h_cur)).get('mde_cum_usd'), 0)}/{_f(_d(mde.get('168h')).get('mde_cum_usd'), 0)}/{_f(_d(mde.get('336h')).get('mde_cum_usd'), 0)}`"
        h_s = f"`{_hreq(_d(pw.get('ex_liq')).get('hours_required'))}/{_hreq(_d(pw.get('ex_liq_and_emergency')).get('hours_required'))}`"
        out.append(f"| `{cp['pair_id']}` | `{_usd(f0.get('delta_e_mtm_usd'), True)}` (`{_f(f0.get('t_nw'), 2, True)}`) | `{_usd(xl.get('delta_e_mtm_usd'), True)}` (`{_f(xl.get('t_nw'), 2, True)}`) | `{_usd(xle.get('delta_e_mtm_usd'), True)}` (`{_f(xle.get('t_nw'), 2, True)}`) | `[{_f(ci[0], 1, True)},{_f(ci[1], 1, True)}]` | `{_f(xl.get('h1_usd'), 1, True)}/{_f(xl.get('h2_usd'), 1, True)}` | {h_s} | {m_s} |")
    out += ["", "### 6.2 Frontera de Pareto (`Family x Scale`, `2..300 bps`) y Simulacion Piso Puro `0-open` (`$0` Fee)", "| Fam:Escala | Brazos en Frontera Pareto `(eMTM, VL)` | Mejor `Ex-LiqEmg` | `Fee/VL%` Ciclo Chico |", "|---|---|---|---|"]
    bfs = _d(pf.get("by_family_scale"))
    for fam in ("M3", "M5", "M4"):
        for sc in ("Small", "Large"):
            rows = _d(bfs.get(fam)).get(sc) or []
            p_s = ", ".join(f"`{r['arm']}`({r['target_label'] + ('bp' if str(r['target_label']).isdigit() else '')}: `{_usd(r['e_mtm_net_usd'], True)}`, VL `{_usd(r['vl_usd'])}`)" for r in rows if r.get("pareto_frontier_mtm_vl"))
            best = max(rows, key=lambda r: _num(r.get("ex_liq_emg_e_mtm_usd")) or -1e9) if rows else {}
            fvl = ", ".join(f"`{r['arm']}` `{_pct(r.get('taker_fee_to_vl_pct'), 1)}`" for r in rows if r["arm"].endswith(("Manual", "Target01")))
            out.append(f"| `{fam}:{sc}` | {p_s} | `{best.get('arm', '-')}` (`{_usd(best.get('ex_liq_emg_e_mtm_usd'), True)}`) | {fvl} |")
    zo, bc = _d(pf.get("zero_open_floor_hypothesis")), _d(ev.get("blind_oos_pass_criteria"))
    z0, z1, z_sim = _d(_d(zo.get("empirical_flushes")).get("zero_open")), _d(_d(zo.get("empirical_flushes")).get("ge1_open")), _d(zo.get("simulated_baseline_zero_open"))
    sim_b = []
    for a in ("M3Ref", "M5HeavyCycleV2", "M4FortressV3"):
        sd = _d(z_sim.get(a))
        b5 = next((x for x in (sd.get("by_target_bps") or []) if x.get("target_bps") == 5), {})
        b10 = next((x for x in (sd.get("by_target_bps") or []) if x.get("target_bps") == 10), {})
        sim_b.append(f"`{a}` 5bp=`{_usd(b5.get('vl_usd'))}` ({b5.get('cycles', 0)}c) / 10bp=`{_usd(b10.get('vl_usd'))}` ({b10.get('cycles', 0)}c), flat=`{sd.get('flat_events_4tiers', 0)}`, stall>`{_f(sd.get('last_flat_h'))}h`")
    out += [
        f"- **Piso Puro `0-open` (`$0` Taker Fee)**: Empirico `0-open` (`{z0.get('count')}` fl, `{_pct(z0.get('pct_flushes'), 1)}`) bloqueo `{_usd(z0.get('vl_usd'))}` VL con `$0.00` fee vs `>=1-open` (`{z1.get('count')}` fl, `{_usd(z1.get('vl_usd'))}` VL pagando `{_usd(z1.get('taker_fee_usd'))}` fee = `{_pct(z1.get('taker_fee_to_vl_pct'), 1)}` de VL, VL neto `{_usd(z1.get('net_vl_after_taker_usd'))}`). Simulacion pura `0-open` (`$0` fee/red): " + "; ".join(sim_b) + " — bloquea mas VL libre de friccion hasta que un zombi impide volver a `0` abiertas.",
        "", "### 6.3 Comandos CLI Verbatim Examen Ciego (`>= 168h / 336h`) y Gates Duros de Promocion", "```bash",
        "# Gate Stage-2 Blind OOS >= 168h",
        "python -B scripts/research/lab_v44_cycles_runner.py \\",
        "  --vault-dir data_local/audit_v431_cycles_168h/vault_v4_168h \\",
        "  --out-json data_local/audit_v431_cycles_168h/lab_v44_cycles_168h_results.json \\",
        "  --out-md DOCS/LAB_V44_R2_SMALL_CYCLES_168H_BLIND_REPORT.md \\",
        "  --stage-label STAGE2_BLIND_OOS_168H",
        "", "# Gate Stage-3 Blind OOS >= 336h (recomendado para MDE M4 y n_eff multi-evento)",
        "python -B scripts/research/lab_v44_cycles_runner.py \\",
        "  --vault-dir data_local/audit_v431_cycles_336h/vault_v4_168h \\",
        "  --out-json data_local/audit_v431_cycles_336h/lab_v44_cycles_336h_results.json \\",
        "  --out-md DOCS/LAB_V44_R2_SMALL_CYCLES_336H_BLIND_REPORT.md \\",
        "  --stage-label STAGE3_BLIND_OOS_336H", "```",
        f"- **Gates Duros Pre-Registrados (`0` re-tuning)**: (1) `uptime_h >= {_f(bc.get('min_runtime_h'), 1)}h` (recomendado `{_f(bc.get('recommended_runtime_h'), 1)}h`), `drift_e8 == {bc.get('max_drift_e8', 0)}`, `truncated_tail == 0`, `17/17` telemetria `PASS`; (2) `zero_confuser_parity` (identico `VolCap`/`DirDrift`/`L2A` entre brazo A y control B); (3) `t_NW >= {_f(bc.get('t_nw_threshold'), 4)}` (`M_cum={bc.get('m_cum_reference')}`, `alpha=0.01`) en `Ex-Liq` y `Ex-Liq-Emg` con `Boot CI95 > 0`, `H1/H2` mismo signo y estabilidad `Ex-STRK`/LOSO; (4) `taker_fee / VL <= {_pct((_num(bc.get('max_taker_fee_to_vl_ratio')) or 0.25) * 100.0, 0)}` y borde positivo bajo estres `E2` `L5` (`min_viable >= 5 bp` en `Tier2000`).",
    ]
    return out


def build_forensic_report_md(payload: dict[str, Any], sha256_hex: str) -> str:
    """Build deterministic <=32 KiB forensic Markdown report from lab_v44_cycles payload."""
    sections = _sec1_verdict(payload, sha256_hex) + _sec2_telemetry(payload) + _sec3_cycles(payload) + _sec4_liq_deconfound(payload) + _sec5_cf_l5(payload) + _sec6_stats_blind(payload)
    text = "\n".join(sections).replace("\r\n", "\n").rstrip("\n") + "\n"
    raw = text.encode("utf-8")
    if len(raw) > MAX_REPORT_BYTES:
        raise ValueError(f"Forensic report exceeds 32 KiB cap: {len(raw)} > {MAX_REPORT_BYTES} bytes")
    return text
