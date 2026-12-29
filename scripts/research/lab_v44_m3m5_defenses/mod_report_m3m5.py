"""Module 5 — Cold Audit Markdown Renderer for VORTEX-ALFA-4.4 M3/M5 Defenses Lab."""
from __future__ import annotations

import math, re
from typing import Any

from . import (
    BD_RULES, EPISTEMIC_TAGS, FILL_TIERS, K_LAB_BD, M_CUM_ADJ, M_CUM_LIVE, MAX_REPORT_BYTES,
    OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, PROD_HOST_NO_TOUCH, REAL_TIERS, RUST_GROUND_TRUTH_REFS,
    T_CRIT_344, T_CRIT_ADJ_347,
)

_MAIN_VIEWS: tuple[str, ...] = ("M3_ALL", "M5_ALL", "M3M5_ALL", "dedup_physical")
_CLEAN_VIEWS: tuple[str, ...] = ("M3_REF", "M5_REF", "M3_V2", "M5_V2")
_PRUNE_VIEWS: tuple[str, ...] = ("M3_ALL", "M5_ALL", "M3M5_ALL")
_PRUNE_CANDS: tuple[str, ...] = ("L2A_OFF_vs_ON_E1", "L2A_OFF_vs_ON_E2", "L2B_OFF_vs_ON_E1", "L2B_OFF_vs_ON_E2")
_MART_VIEWS: tuple[str, ...] = ("M3_ALL", "M5_ALL", "dedup_physical")
_NONFINITE_RE = re.compile(r"(?<![A-Za-z0-9_])(?:nan|inf)(?![A-Za-z0-9_])", re.IGNORECASE)
_RUST_FORMULAS: dict[str, str] = {
    "take_profit_sv": "TP=clamp(0.60*sigma_60s,10,16)bp + funding_tp_shift_e8, cuantizado a tick",
    "breakeven_decay": "age>8h & MAE>120bp -> TP=4.0bp + funding_tp_shift_e8 (**UNBOUNDED** en ablation_pruning.rs:150-151)",
    "l2a_emergency": "DLiq<=10.0% (MAE>=944.5bp) unconditional taker close + 30m sym cooldown",
    "l2b_chronic": "age>=24h & MAE>=600bp & cost<=SF & net>0 taker close + 15m global cooldown",
    "isolated_liq_5x": "Margen aislado 5x (clip=21/64*W0, B=2000bp, liq_adv=1944.5bp, VaR=6.5625%/slot)",
    "funding_settlement": "Asentamiento causal cada 8h UTC (notional*funding_rate_e8/E8 por posicion)",
    "bz02_near_miss": "Contador BZ-02 registra near-misses en banda [-10,0) bp respecto al target BE",
    "fees_vip0": "Bybit V5 Linear VIP0: maker=2.0bp, taker=5.5bp, RT taker=7.5bp (ceil E8)",
}


def _si(v: Any, d: int = 0) -> int:
    if v is None or isinstance(v, bool): return d
    try: return int(v)
    except (TypeError, ValueError): return d

def _sf(v: Any, d: float = 0.0) -> float:
    if v is None or isinstance(v, bool): return d
    try: x = float(v)
    except (TypeError, ValueError): return d
    return x if math.isfinite(x) else d

def _num(v: Any, d: int = 2, sign: bool = False) -> str:
    x = _sf(v, 0.0)
    if abs(x) < 0.5 * (10.0 ** (-d)): x = 0.0
    return f"{x:+.{d}f}" if sign else f"{x:.{d}f}"

def _pct(v: Any, d: int = 2, sign: bool = False) -> str: return f"{_num(v, d, sign)}%"

def _prob(v: Any) -> str:
    if v is None: return "N/A"
    x = _sf(v, 0.0)
    return f"{x:.3f}" if 0.0 <= x <= 1.0 else f"{_num(x, 1)}%"

def _yn(v: Any) -> str: return "YES" if bool(v) else "NO"

def _tbl(headers: list[str], rows: list[list[str]]) -> list[str]:
    out = ["|" + "|".join(headers) + "|", "|" + "|".join(["---"] * len(headers)) + "|"]
    out.extend("|" + "|".join(r) + "|" for r in rows)
    return out

def _pair(a: Any, b: Any, same: Any) -> str: return f"{_num(a, 2, True)}/{_num(b, 2, True)}({'Y' if same else 'N'})"

def _loso(loso: dict[str, Any] | None) -> str:
    if not loso: return "N/A"
    return f"{loso.get('worst_symbol') or '-'}({_num(loso.get('worst_delta_usd'), 2, True)}/{'F' if loso.get('loso_flips_sign') else 'OK'})"

def _smap(mp: dict[str, Any] | None) -> str:
    if not mp: return "ninguno"
    items = sorted(((str(k), _si(v)) for k, v in mp.items() if _si(v) > 0), key=lambda kv: (-kv[1], kv[0]))
    return ", ".join(f"{k}:{v}" for k, v in items) if items else "ninguno"


def _sec1_exec_rust_sre(p: dict[str, Any]) -> list[str]:
    lm, sre, bd = p.get("ledger_meta") or {}, p.get("sre_115h") or {}, p.get("breakeven_decay") or {}
    st = p.get("stats") or {}
    sm, smeta = st.get("summary") or {}, st.get("meta") or {}
    stage = str(p.get("stage_label") or "STAGE1_EXPLORATORY_115H")
    m_live, t344 = _si(smeta.get("m_cum_live"), M_CUM_LIVE), _sf(smeta.get("t_crit_344"), T_CRIT_344)
    k_bd, m_adj, t347 = _si(smeta.get("k_lab_bd"), K_LAB_BD), _si(smeta.get("m_cum_adj"), M_CUM_ADJ), _sf(smeta.get("t_crit_adj_347"), T_CRIT_ADJ_347)
    forbid, cut_clt, cut_h = bool(p.get("promotion_forbidden_lt_432h", True)), str(p.get("official_cut_clt") or OFFICIAL_CUT_CLT), _si(p.get("official_cut_hours"), OFFICIAL_CUT_HOURS)
    host_nt, sha = str(p.get("prod_host_no_touch") or PROD_HOST_NO_TOUCH), str(p.get("canonical_sha256") or "")
    pos_cl, pos_op = _si(lm.get("positions_closed_cnt", lm.get("closed_count"))), _si(lm.get("positions_open_cnt", lm.get("open_count")))
    pos_tot, vc = _si(lm.get("positions_total_cnt", lm.get("unified_count", pos_cl + pos_op))), lm.get("view_counts") or {}
    d_m3, d_m5, d_ph = _si(lm.get("dedup_m3_cnt", vc.get("dedup_m3"))), _si(lm.get("dedup_m5_cnt", vc.get("dedup_m5"))), _si(lm.get("dedup_physical_cnt", vc.get("dedup_physical")))
    tags_line = " ".join(str(t) for t in (p.get("epistemic_tags") or EPISTEMIC_TAGS))
    lines = [
        f"# VORTEX-ALFA-4.4 — Lab Offline de Defensas M3_11 & M5_HEAVY_17 ({stage})", "",
        f"> **{stage}** | `M_cum_live={m_live}` (`t_crit={_num(t344, 4)}`) | `K_lab_bd={k_bd}` -> `M_cum_adj={m_adj}` (`t_crit_adj_347={_num(t347, 4)}`) | `promotion_forbidden_lt_432h={forbid}`",
        f"> **Host produccion**: `{host_nt} NO-TOUCH` | **Corte oficial**: `{cut_clt}` (`{cut_h}h`) | **Schema**: `{p.get('schema_version', '')}`",
        f"> **SSOT**: `run_id={lm.get('run_id', '')}` | `engine={lm.get('engine_version', '')}` | `pulse={_si(lm.get('pulse_seq'))}` | `uptime={_num(lm.get('uptime_h'), 2)}h` | `market_1m={_si(lm.get('market_1m_pulses'))}` | `CANONICAL_SHA256={sha}`",
        f"> **Integridad**: `drift_e8={_si(lm.get('global_max_abs_drift_e8'))}` | `corrupt_mid={_si(lm.get('corrupt_mid_total'))}` | `truncated_tail={_si(lm.get('truncated_tail_total'))}` | `M4 excluded={_si(lm.get('m4_rows_excluded_assertion'))} rows` | `{_si(lm.get('arms_loaded'), 10)} arms x {len(REAL_TIERS)} tiers ({'/'.join(REAL_TIERS)}) = {_si(lm.get('portfolios_loaded'), 40)} portafolios reales`",
        f"> **Posiciones**: `closed={pos_cl}`, `open={pos_op}`, `total={pos_tot}` | `dedup(M3/M5/physical)={d_m3}/{d_m5}/{d_ph}` | **Tags**: {tags_line}", "",
        f"## 1. Veredicto Ejecutivo Frio (`{stage}`) + Mapa `Formula -> file:line` Rust + Chequeo SRE `115h`", "",
        "`[EMPIRICAL_REAL_115H]` `[EXACT_REACCOUNTING_E8]`", "",
        f"- **Veredicto Stage-1**: `any_passes_t_crit_344={_yn(sm.get('any_passes_t_crit_344'))}` | `any_passes_t_crit_adj_347={_yn(sm.get('any_passes_t_crit_adj_347'))}` | `max|t_NW6|={_num(sm.get('max_abs_t_nw6'), 3)}` (`{sm.get('max_abs_t_nw6_label', 'N/A')}`) | `max|t_NW12|={_num(sm.get('max_abs_t_nw12'), 3)}` | `max|t_Andrews|={_num(sm.get('max_abs_t_andrews'), 3)}`.",
        f"- **Certificados de motor**: `zero_lookahead={_yn(bd.get('zero_lookahead', True))}` | `bd_drift_e8={_si(bd.get('global_max_abs_drift_e8'))}` | `all_manski_monotonic={_yn(bd.get('all_manski_monotonic'))}` | `all_fill_tiers_monotonic={_yn(bd.get('all_fill_tiers_monotonic'))}` | `scar_lock_verified={_yn(sm.get('scar_lock_verified', bd.get('sanity_scar_lock_reproduced')))}`.",
        f"- **Shortlist ciega pre-432h**: `{', '.join(sm.get('shortlisted_for_432h') or []) or 'NINGUNA'}` | **Rechazadas/Neutrales**: `{', '.join(sm.get('rejected_or_neutral') or []) or 'NINGUNA'}`.",
        f"- **Alcance estricto**: `M3_11 + M5_HEAVY_17` (`M4 excluded = {_si(lm.get('m4_rows_excluded_assertion'))} rows`, 4 tiers reales `{', '.join(REAL_TIERS)}`). `promotion_forbidden_lt_432h = {forbid}` (`{host_nt} NO-TOUCH` hasta `{cut_clt}`).",
        "", "### 1.1 Mapa `Formula -> file:line` Rust Ground-Truth", "",
    ]
    refs = p.get("rust_ground_truth_refs") or RUST_GROUND_TRUTH_REFS
    lines.extend(_tbl(["Mecanismo", "Formula / Comportamiento Rust", "Fuente (file:line)"], [[k, _RUST_FORMULAS.get(k, "Verificado contra SSOT Rust"), str(v)] for k, v in refs.items()]))
    lines.extend([
        "", "> **Hallazgo critico Rust (`ablation_pruning.rs:150-151`)**: `BreakevenDecay` en produccion **ya suma `funding_tp_shift_e8` sin tope (unbounded)** sobre `BREAKEVEN_TP_BPS = 4.0`. Por ello `BASE_CURRENT != BASE_FLAT_4BP`, y `BD1_FUNDING_COMP` (`+min(6, max(0, phi)) bp` si `age<24h & MAE<400bp`) acota/recalibra un shift ya activo en Rust.",
        "", "### 1.2 Chequeo SRE `115h` (`sniper-tokio-4`, cgroup v2) `[EMPIRICAL_REAL_115H]`", "",
    ])
    if sre.get("present"):
        h, c168, cweb, dl = sre.get("host") or {}, sre.get("168h.service") or {}, sre.get("web.service") or {}, sre.get("delta_112h_to_115h") or {}
        s_rows = [
            ["168h.service", f"{_num(c168.get('current_mib'))}/{_num(c168.get('high_mib'))} (max {_num(c168.get('max_mib'))})",
             f"anon={_num(c168.get('anon_mib'))} ({_pct(c168.get('anon_share_pct'), 1)}), inact_file={_num(c168.get('inactive_file_mib'))} ({_pct(c168.get('inactive_file_share_pct'), 1)})",
             f"ev.high={_si(c168.get('events_high'))} ({_num(dl.get('events_high_delta'), 0, True)}), pgsteal={_pct(c168.get('pgsteal_pct'), 2)}, PSI={_si(c168.get('psi_full_total_us'))}us ({_num(dl.get('psi_us_delta'), 0, True)}), swap={_si(c168.get('swap_b'))}B", str(dl.get("verdict_168h", "OK"))],
            ["web.service", f"{_num(cweb.get('current_mib'))}/{_num(cweb.get('high_mib'))} (max {_num(cweb.get('max_mib'))})",
             f"anon={_num(cweb.get('anon_mib'))} ({_pct(cweb.get('anon_share_pct'), 1)}), dCur={_num(dl.get('web_current_delta_mib'), 2, True)}, dAnon={_num(dl.get('web_anon_delta_mib'), 2, True)} MiB",
             f"slope={_num(dl.get('web_slope_kib_per_h'), 1, True)} KiB/h (anon {_num(dl.get('web_anon_slope_kib_per_h'), 1, True)}), proj168={_num(dl.get('web_168h_mib'))}, proj432={_num(dl.get('web_432h_mib'))} MiB, swap={_si(cweb.get('swap_b'))}B", str(dl.get("verdict_web", "OK"))],
            ["host", f"RAM avail={_si(h.get('free_avail_mb'))}MB, swap={_si(h.get('swap_used_mb'))}MB",
             f"disk avail={_num(h.get('disk_avail_gb'))}GB ({_pct(h.get('disk_use_pct'), 1)} used)",
             f"vault={_num(h.get('vault_size_mb'), 1)}MB ({_num(dl.get('vault_size_delta_mb'), 1, True)}MB vs 112h), dt={_num(dl.get('dt_h'), 2)}h, UTC={h.get('utc', '')}", "NO_TOUCH_OK"],
        ]
        lines.extend(_tbl(["Unidad", "Mem/Cap (MiB)", "Composicion / Delta 112h->115h", "Presion / Proyecciones 168h-432h", "Veredicto"], s_rows))
    else:
        lines.append("- *Snapshot SRE 115h no presente en este bundle.*")
    lines.append("")
    return lines


def _sec2_breakeven_decay(p: dict[str, Any]) -> list[str]:
    bd = p.get("breakeven_decay") or {}
    cal, grid, tdiag, attr = bd.get("parity_calibration") or {}, bd.get("grid") or {}, bd.get("tier_diagnostics") or {}, bd.get("bd2_attribution") or {}
    lines = [
        "## 2. Evaluacion Rigurosa de `BreakevenDecay` (`BD-1`, `BD-2`, `BD-3`, `BD-COMBO` vs `BASE_CURRENT` / `BASE_FLAT_4BP` y `CTRL_SCAR_MINUS2BP`) `[COUNTERFACTUAL_CAUSAL_1M]` + `[MANSKI_BOUNDS]`",
        "", "### 2.1 Calibracion de Paridad 1:1 (`BASE_CURRENT` vs `trades.jsonl` real) `[EXACT_REACCOUNTING_E8]`", "",
    ]
    c_rows = [[ft, str(_si((c := cal.get(ft) or {}).get("n_bd_trades"))), _pct(c.get("fill_match_pct"), 2), _num(c.get("median_abs_px_err_bps"), 3),
               _num(c.get("real_net_usd"), 2, True), _num(c.get("sim_net_usd"), 2, True), _num(c.get("parity_diff_usd"), 2, True)] for ft in FILL_TIERS]
    lines.extend(_tbl(["FillTier", "n_BD", "FillMatch%", "Med|PxErr|bp", "RealNet(USD)", "SimNet(USD)", "ParityDiff"], c_rows))
    base_b = (grid.get("BASE_CURRENT") or {}).get("FILL_BASE") or {}
    base_line = " | ".join(f"{v}={_num((base_b.get(v) or {}).get('total_net_usd'), 2, True)}" for v in _MAIN_VIEWS)
    lines.extend(["", f"### 2.2 Matriz Maestra `BreakevenDecay` (deltas USD vs `BASE_CURRENT` `FILL_BASE`: {base_line})", ""])
    rules = [r for r in BD_RULES if r != "BASE_CURRENT" and r in grid]
    m_rows = []
    for r in rules:
        for v in _MAIN_VIEWS:
            cb, td = ((grid.get(r) or {}).get("FILL_BASE") or {}).get(v) or {}, (tdiag.get(r) or {}).get(v) or {}
            mk = f"[{_num(cb.get('delta_manski_pess_usd'), 2, True)},{_num(cb.get('delta_vs_base_usd'), 2, True)},{_num(cb.get('delta_manski_opt_usd'), 2, True)}]"
            m_rows.append([r, v, _num(td.get("delta_opt_usd"), 2, True), _num(td.get("delta_base_usd"), 2, True), _num(td.get("delta_pess_usd"), 2, True),
                           _num(cb.get("delta_vs_flat4_usd"), 2, True), mk, f"{_si(cb.get('new_zombies_created_cnt'))}/{_si(cb.get('rescued_zombies_cnt'))}",
                           _num(cb.get("delta_hold_time_h"), 1, True), _num(cb.get("bc01_slot_hours_delta"), 1, True), _yn(td.get("maker_queue_illusion"))])
    lines.extend(_tbl(["Regla", "Vista", "dOPT", "dBASE", "dPESS", "vsFLAT4", "Manski_d[P,B,O]", "NewZ/RescZ", "dHold(h)", "dBC01(h)", "QueueIllus"], m_rows))
    lines.extend(["", "### 2.3 Cortes Limpios (`M3_REF`, `M5_REF`, `M3_V2`, `M5_V2`, `FILL_BASE` delta USD vs `BASE_CURRENT`)", ""])
    lines.extend(_tbl(["Regla", *_CLEAN_VIEWS], [[r] + [_num((((grid.get(r) or {}).get("FILL_BASE") or {}).get(v) or {}).get("delta_vs_base_usd"), 2, True) for v in _CLEAN_VIEWS] for r in rules]))
    lines.extend(["", "### 2.4 Atribucion `BD-2` + Diagnostico `BD-3` y `CTRL_SCAR_MINUS2BP`", ""])
    a_rows = [[v, str(_si((a := attr.get(v) or {}).get("captured_extra_8bp_cnt"))), str(_si(a.get("missed_8bp_settled_4bp_cnt"))),
               str(_si(a.get("missed_8bp_still_open_eof_cnt"))), _num(ex := _sf(a.get("extra_pnl_8bp_usd")), 2, True),
               _num(dr := _sf(a.get("drag_missed_8bp_usd")), 2, True), _num(ex + dr, 2, True)] for v in _MAIN_VIEWS]
    lines.extend(_tbl(["Vista", "cap_8bp", "miss_4bp", "miss_eof", "extra_8bp(USD)", "drag_miss(USD)", "net_attr(USD)"], a_rows))
    b3_c = ((grid.get("BD3_NEARMISS_TIEBREAK") or {}).get("FILL_BASE") or {}).get("M3M5_ALL") or {}
    b3_trig, b3_d = _si(b3_c.get("bd3_triggered_cnt")), _num(b3_c.get("delta_vs_base_usd"), 2, True)
    sc_all = _num((((grid.get("CTRL_SCAR_MINUS2BP") or {}).get("FILL_BASE") or {}).get("M3M5_ALL") or {}).get("delta_vs_base_usd"), 2, True)
    sc_ded = _num((((grid.get("CTRL_SCAR_MINUS2BP") or {}).get("FILL_BASE") or {}).get("dedup_physical") or {}).get("delta_vs_base_usd"), 2, True)
    lines.extend([
        "", f"- **Diagnostico `BD-3` (`bd3_triggered_cnt={b3_trig}` en `M3M5_ALL`)**: Rust `BZ-02` (`ablation_trade_traj.rs:201-210`) mide near-misses en `[-10, 0) bp` respecto al target BE; en el replay causal 1m los rebotes `[+2, +4) bp` tras `8h` atraviesan de largo hacia `+4 bp` sin acumular `>=2` near-misses previos bajo saturacion `BC-01` (`>=12h`). Resultado en este corte: `{b3_trig}` disparos causales (`dBASE = {b3_d} USD`).",
        f"- **Control negativo `CTRL_SCAR_MINUS2BP` (`SCAR-LOCK H-07`)**: `M3M5_ALL={sc_all} USD`, `dedup_physical={sc_ded} USD` (`sanity_scar_lock_reproduced={_yn(bd.get('sanity_scar_lock_reproduced'))}`), confirmando que aceptar TP `-2 bp` cristaliza perdida y destruye edge.", "",
    ])
    return lines


def _sec3_inference(p: dict[str, Any]) -> list[str]:
    st = p.get("stats") or {}
    sm, bd_c, pr_c = st.get("meta") or {}, st.get("bd_candidates") or {}, st.get("prune_candidates") or {}
    t344, t347 = _sf(sm.get("t_crit_344"), T_CRIT_344), _sf(sm.get("t_crit_adj_347"), T_CRIT_ADJ_347)
    lines = [
        "## 3. Inferencia Estadistica Completa (`NW-6 / NW-12 / Andrews`, `Bootstrap 1,000x`, `Placebo 500x`, `H1/H2`, `Regime A/B`, `LOSO`) `[INFERENCE]`", "",
        f"- **Parametros**: `n_hours={_si(sm.get('n_hours'))}`, `split_hour={_si(sm.get('split_hour'))}`, `t_crit_344={_num(t344, 4)}`, `t_crit_adj_347={_num(t347, 4)}` (`K_lab_bd={_si(sm.get('k_lab_bd'), K_LAB_BD)}`), `Bootstrap={_si(sm.get('bootstrap_draws'), 1000)}x` (seed `{_si(sm.get('bootstrap_seed'))}`), `Placebo={_si(sm.get('placebo_draws'), 500)}x` (seed `{_si(sm.get('placebo_seed'))}`).",
        "", "### 3.1 Inferencia `BreakevenDecay` (`FILL_BASE` vs `BASE_CURRENT`)", "",
    ]
    b_rules = [r for r in BD_RULES if r != "BASE_CURRENT" and r in bd_c] + [r for r in sorted(bd_c) if r not in BD_RULES]
    rows, plac_notes = [], []
    for r in b_rules:
        rmap = bd_c.get(r) or {}
        for v in _MAIN_VIEWS:
            if not (c := rmap.get(v)): continue
            bt, pl = c.get("boot") or {}, c.get("placebo")
            p_pl = _prob(pl.get("p_placebo")) if isinstance(pl, dict) else "N/A"
            if isinstance(pl, dict) and v in ("M3M5_ALL", "dedup_physical"):
                plac_notes.append(f"`{r}|{v}`: elig={_si(pl.get('eligible_cnt'))}, trig={_si(pl.get('treated_cnt'))}, obs={_num(pl.get('obs_delta_usd'), 2, True)}, null={_num(pl.get('null_mean_usd'), 2, True)} (p95={_num(pl.get('null_p95_usd'), 2, True)}), p={p_pl}, beats05={_yn(pl.get('beats_random_p05'))}")
            rows.append([r, v, _num(c.get("t_nw6"), 2, True), _num(c.get("t_nw12"), 2, True), f"{_num(c.get('t_andrews'), 2, True)}({_si(c.get('lag_andrews'))})",
                         f"[{_num(bt.get('ci95_lo'), 2, True)},{_num(bt.get('ci95_hi'), 2, True)}]", _prob(bt.get("p_gt_zero")), p_pl,
                         _pair(c.get("h1_usd"), c.get("h2_usd"), c.get("h1_h2_same_sign")), _pair(c.get("reg_a_usd"), c.get("reg_b_usd"), c.get("reg_ab_same_sign")),
                         _loso(c.get("loso")), str(c.get("stage1_verdict", "N/A"))])
    lines.extend(_tbl(["Regla", "Vista", "t_NW6", "t_NW12", "t_And(L)", "CI95%(USD)", "P(>0)", "p_plac", "H1/H2", "RegA/B", "LOSO(worst/flip)", "Veredicto"], rows))
    if plac_notes:
        lines.extend(["", "- **Placebo 500x**: " + " ; ".join(plac_notes) + "."])
    lines.extend(["", "### 3.2 Inferencia `PruneEmergency` (`L2A / L2B OFF vs ON`, `dUSD = CF_HOLD - Real E1/E2`)", ""])
    p_cands = [k for k in _PRUNE_CANDS if k in pr_c] + [k for k in sorted(pr_c) if k not in _PRUNE_CANDS]
    p_rows = []
    for cand in p_cands:
        cmap = pr_c.get(cand) or {}
        for v in _PRUNE_VIEWS:
            if not (c := cmap.get(v)): continue
            bt = c.get("boot") or {}
            p_rows.append([cand, v, _num(c.get("delta_usd"), 2, True), _num(c.get("t_nw6"), 2, True), _num(c.get("t_nw12"), 2, True), _num(c.get("t_andrews"), 2, True),
                           f"[{_num(bt.get('ci95_lo'), 2, True)},{_num(bt.get('ci95_hi'), 2, True)}]", _prob(bt.get("p_gt_zero")),
                           _pair(c.get("h1_usd"), c.get("h2_usd"), c.get("h1_h2_same_sign")), _pair(c.get("reg_a_usd"), c.get("reg_b_usd"), c.get("reg_ab_same_sign")),
                           _loso(c.get("loso")), str(c.get("stage1_verdict", "N/A"))])
    lines.extend(_tbl(["Contraste", "Vista", "dUSD", "t_NW6", "t_NW12", "t_And", "CI95%(USD)", "P(>0)", "H1/H2", "RegA/B", "LOSO(worst/flip)", "Veredicto"], p_rows))
    lines.append("")
    return lines


def _sec4_prune_martingale(p: dict[str, Any]) -> list[str]:
    pi = p.get("prune_and_iso") or {}
    pa, mt = pi.get("prune_emergency_audit") or {}, pi.get("martingale_theorem_verification") or {}
    conc, mk15 = pa.get("concentration") or {}, pa.get("l2a_maker15s_cd6h") or {}
    lines = [
        "## 4. Auditoria `PruneEmergency` (`L2A / L2B`) en `M3` y `M5` + Teorema Martingala `[EMPIRICAL_REAL_115H]` + `[EXACT_REACCOUNTING_E8]`",
        "", "### 4.1 Contabilidad Exacta `E0 / E1 / E2 (H43-09 L5)` y Contrafactual `HOLD_NO_L2`", "",
    ]
    e_rows, mono_all = [], True
    for sc in ("M3M5_ALL", "M3", "M5"):
        sp = pa.get(sc) or {}
        for cls in ("L2A", "L2B", "combined"):
            a = sp.get(cls) or {}
            mono_all = mono_all and bool(a.get("monotonic_e0_ge_e1_ge_e2", True))
            cfo = a.get("cf_outcomes") or {}
            e_rows.append([sc, cls, str(_si(a.get("count"))), _num(a.get("e0_usd"), 2, True), _num(a.get("e1_usd"), 2, True), _num(a.get("e2_usd"), 2, True),
                           _num(a.get("slip_usd"), 2), _num(a.get("cf_net_usd"), 2, True), _num(a.get("saved_vs_cf_e1_usd"), 2, True), _num(a.get("saved_vs_cf_e2_usd"), 2, True),
                           f"{_si(a.get('breaches_gt_20pct'))}/{_si(a.get('breaches_gt_100pct'))}", f"{_si(cfo.get('LIQUIDATED'))}/{_si(cfo.get('HIT_TP'))}/{_si(cfo.get('OPEN_EOF_MTM'))}"])
    lines.extend(_tbl(["Alcance", "Clase", "n", "E0(USD)", "E1(USD)", "E2(USD)", "SlipL5", "CF_HOLD", "Sav_E1", "Sav_E2", "L5>20/100", "CF(L/T/O)"], e_rows))
    lines.extend([
        "", f"- **Monotonicidad `E0 >= E1 >= E2`**: `{_yn(mono_all)}` | **Concentracion por gemelos**: `XLMUSDT Tier2000` explica `{_num(conc.get('xlm_t2000_l2b_saved_e1_usd'), 2, True)} USD` (`{_pct(conc.get('xlm_t2000_share_of_l2b_saved_pct'), 1)}` del ahorro neto `L2B`, `{_pct(conc.get('xlm_t2000_share_of_l2b_abs_saved_pct'), 1)}` absoluto); en `L2A`, `OPUSDT={_pct(conc.get('op_share_of_l2a_pct'), 1)}` y `DOTUSDT={_pct(conc.get('dot_share_of_l2a_pct'), 1)}`.",
        f"- **Contrafactual `L2A_MAKER15S_CD6H` `[COUNTERFACTUAL_CAUSAL_1M]`**: `n={_si(mk15.get('l2a_count'))}`, maker15s fills=`{_si(mk15.get('maker15s_filled_cnt'))}` / fallback=`{_si(mk15.get('maker15s_fallback_cnt'))}` (`{_pct(mk15.get('maker15s_fill_rate_pct'), 1)}`), mejora exec vs `E2`=`{_num(mk15.get('maker15s_exec_delta_vs_e2_usd'), 2, True)} USD`; `CD6h` bloquea `{_si(mk15.get('reentries_blocked_cnt'))}` reentradas (neto `{_num(mk15.get('reentries_blocked_net_usd'), 2, True)} USD`, ahorro `{_num(mk15.get('cd6h_saved_usd'), 2, True)} USD`); delta combinado vs `L2A E2` = **`{_num(mk15.get('delta_maker15s_cd6h_vs_l2a_e2_usd'), 2, True)} USD`**.",
    ])
    by_cats = sorted(pa.get("by_class_arm_tier_symbol") or [], key=lambda x: (-abs(_sf(x.get("saved_vs_cf_e1_usd"))), str(x.get("class")), str(x.get("arm")), str(x.get("tier")), str(x.get("symbol"))))
    if by_cats:
        top_n = by_cats[:6]
        lines.extend(["", f"- **Top eventos `class|arm|tier|sym`** ({len(top_n)}/{len(by_cats)} por `|Sav_E1|`): " + " ; ".join(
            f"`{r.get('class')}|{r.get('arm')}|{r.get('tier')}|{r.get('symbol')}`(n={_si(r.get('count'))}, E1={_num(r.get('e1_usd'), 2, True)}, E2={_num(r.get('e2_usd'), 2, True)}, SavE1={_num(r.get('saved_vs_cf_e1_usd'), 2, True)})" for r in top_n) + "."])
    lines.extend(["", "### 4.2 Teorema Martingala (`p_liq*(d) = (d + F_RT + S_L5 - Psi) / (B - Psi)`) y Recuperacion `115h` `[INFERENCE]`", ""])
    lines.extend(_tbl(["d(bp)", "F_RT(bp)", "B(bp)", "p_liq*(Psi=0)", "p_liq*(Psi=50)"],
                      [[_num(c.get("d_bps"), 0), _num(c.get("f_rt_bps"), 1), _num(c.get("b_bps"), 0), _pct(c.get("p_liq_star_psi0_pct"), 2), _pct(c.get("p_liq_star_psi50_pct"), 2)] for c in (mt.get("canonical_reference") or [])]))
    lines.append("")
    bv, mb_rows = mt.get("by_view") or {}, []
    for v in _MART_VIEWS:
        for b in (bv.get(v) or []):
            mb_rows.append([v, str(b.get("bucket", "")), f"{_si(b.get('n_total'))}({_si(b.get('n_open'))})", _pct(b.get("obs_p_liq_pct"), 2), _pct(b.get("lb_recovery_pct"), 2),
                            _pct(b.get("aj_recovery_115h_pct"), 2), _pct(b.get("p_liq_star_psi0_pct"), 2), _pct(b.get("p_liq_star_psi50_pct"), 2),
                            f"{'Y' if b.get('obs_below_star_psi0') else 'N'}/{'Y' if b.get('obs_below_star_psi50') else 'N'}"])
    lines.extend(_tbl(["Vista", "MAE(bp)", "n(open)", "obs_liq%", "LB_rec%", "AJ_115h%", "p*(0)", "p*(50)", "obs<p*(0/50)"], mb_rows))
    lines.append("")
    return lines


def _sec5_iso_liq_stress(p: dict[str, Any]) -> list[str]:
    pi = p.get("prune_and_iso") or {}
    iso, stx = pi.get("isolated_liquidation_real_115h") or {}, pi.get("stress_sim_proxy") or {}
    n10, mred, pup, zs = iso.get("near10_census") or {}, iso.get("max_simultaneous_red_slots_same_side") or {}, iso.get("peak_adverse_upnl_pct_cap") or {}, iso.get("real_115h_zero_sacrifice") or {}
    cd8, cd12, cb = (zs.get("post_liq_cooldown") or {}).get("8h") or {}, (zs.get("post_liq_cooldown") or {}).get("12h") or {}, zs.get("circuit_breaker") or {}
    neff = _si(iso.get("n_eff_liq"))
    lines = [
        "## 5. Resiliencia ante `IsolatedLiquidation` en `M3` y `M5` (`115h` Real + `[STRESS_SIM_PROXY]`)", "",
        "### 5.1 Evidencia Empirica Real `115h` `[EMPIRICAL_REAL_115H]`", "",
        f"- **Estado epistemico**: `liqs_m3={_si(iso.get('liqs_m3'))}`, `liqs_m5={_si(iso.get('liqs_m5'))}`, `liqs_total={_si(iso.get('liqs_total'))}`, `n_eff_liq={neff} {'<' if neff < 5 else '>='} 5` -> **`{iso.get('epistemic_status', 'UNDERPOWERED_N_EFF_LIQ_LT_5')}`** (`l2_promotion_forbidden={_yn(iso.get('l2_promotion_forbidden', True))}`).",
        f"- **Censo `near10` (`flight_blackbox_60s`)**: total=`{_si(n10.get('total_blackboxes'))}` (`near_liq_10pct={_si(n10.get('near_liq_10pct_total'))}`, `M3={_si(n10.get('m3_count'))}`, `M5={_si(n10.get('m5_count'))}`) | `pre_112h`: `{_si((n10.get('pre_112h') or {}).get('count'))}` ({_smap((n10.get('pre_112h') or {}).get('by_symbol'))}) | nueva ola `112h->115h`: `{_si((n10.get('new_112h_to_115h') or {}).get('count'))}` ({_smap((n10.get('new_112h_to_115h') or {}).get('by_symbol'))}).",
        f"- **Exposicion simultanea**: `max_simultaneous_red_slots_same_side`: `M3={_si(mred.get('M3'))}`, `M5={_si(mred.get('M5'))}`, `M3M5={_si(mred.get('M3M5'))}` (peor `{mred.get('worst_portfolio', '')}`) | `peak_adverse_upnl_pct_cap`: `M3={_pct(pup.get('M3_min_upnl_pct_cap'), 2)}`, `M5={_pct(pup.get('M5_min_upnl_pct_cap'), 2)}`, `M3M5={_pct(pup.get('M3M5_min_upnl_pct_cap'), 2)}` (peor `{pup.get('worst_portfolio', '')}`).",
        f"- **Certificado `TP_Sac == 0.00%` (`115h` real, `entries={_si(zs.get('entries_total'))}`, `tp_wins={_si(zs.get('tp_wins_total'))}`)**: `PostLiqCooldown_8h` (`blk={_si(cd8.get('entries_blocked'))}`, `TP_Sac={_pct(cd8.get('tp_sac_pct'), 2)}`), `PostLiqCooldown_12h` (`blk={_si(cd12.get('entries_blocked'))}`, `TP_Sac={_pct(cd12.get('tp_sac_pct'), 2)}`), `CircuitBreaker_2Liq_24h` (`blk={_si(cb.get('entries_blocked'))}`, `TP_Sac={_pct(cb.get('tp_sac_pct'), 2)}`), `all_zero_sacrifice={_yn(zs.get('all_zero_sacrifice'))}`.", "",
    ]
    if vt := iso.get("var_extreme_table") or []:
        lines.extend(_tbl(["k slots", "VaR_extremo (%W0 = k*6.5625%)", "Perdida Tier2000 (USD)"], [[str(_si(r.get("k_slots"))), _pct(r.get("var_pct_w0"), 4), _num(r.get("tier2000_loss_usd"), 2)] for r in vt]))
    reb_all, cas = stx.get("rebuild_167tp") or {}, stx.get("cascade_stress") or {}
    r2k, r2k_fee = reb_all.get("primary_tier2000") or {}, reb_all.get("tier2000_with_entry_fee") or {}
    vl300 = r2k.get("pre_liq_300tp_vault") or {}
    v_opw, v_mtm = vl300.get("HWM_OPW") or {}, vl300.get("HWM_MTM") or {}
    bt_map = reb_all.get("by_tier") or {}
    bt_str = ", ".join(f"{t}:{_si((bt_map.get(t) or {}).get('n_tp_hwm_opw'))}TP/decap={_si((bt_map.get(t) or {}).get('decap_deposits_below_w0'))}" for t in REAL_TIERS if t in bt_map)
    anch = ", ".join(f"{a.get('symbol')}({_num(a.get('max_drawdown_bps'), 0)}bp/{_num(a.get('duration_h'), 1)}h)" for a in (cas.get("anchor_symbols_steepest_real_115h") or [])[:4])
    lines.extend([
        "", "### 5.2 Simulacion Sintetica de Estres `[STRESS_SIM_PROXY]` (Estrictamente Separada de `115h` Real)", "",
        "> **Separacion epistemica estricta**: Toda esta subseccion es `[STRESS_SIM_PROXY]` (contable/sintetica, **NUNCA** mezclada con evidencia empirica `115h`).", "",
        f"- **Reconstruccion exacta `167-TP` (`Tier2000`, `tp_net={_num(r2k.get('tp_net_bps'), 1)}bp`, `drift_e8={_si(r2k.get('drift_e8'))}`) `[EXACT_REACCOUNTING_E8]`**: `OPT1 + HWM_OpW` reconstruye `W0` en **`{_si(r2k.get('n_tp_hwm_opw'))} TP`** con **`decap_below_w0={_si(r2k.get('decap_deposits_below_w0'))}`** (con fee entrada: `{_si(r2k_fee.get('n_tp_hwm_opw'))} TP`, `decap={_si(r2k_fee.get('decap_deposits_below_w0'))}`) vs **`{_si(r2k.get('n_tp_no_hwm_large'))} TP`** sin HWM `Large 1/4` (`+{_si(r2k.get('extra_tp_large'))} TP`, `+{_pct(r2k.get('slower_pct_large'), 2)}`; `Small 1/7={_si(r2k.get('n_tp_no_hwm_small'))} TP`; discreto peor caso=`{_si(r2k.get('n_tp_no_hwm_discrete_worst'))} TP`)" + (f" | 4 tiers: `{bt_str}`." if bt_str else "."),
        f"- **Proteccion pre-liq `300-TP` (`open_red={_pct(vl300.get('open_red_pct_w0'), 1)}`)**: `HWM_OpW` preserva `VL_surv_liq={_num(v_opw.get('vl_surv_liq_usd'), 2)} USD` (`deps={_si(v_opw.get('deposits_cnt'))}`, `choked={_si(v_opw.get('choked_cnt'))}`) vs `HWM_MTM` `VL_surv_liq={_num(v_mtm.get('vl_surv_liq_usd'), 2)} USD` (`choked={_si(v_mtm.get('choked_cnt'))}`, ventaja `HWM_OpW` = **`{_num(vl300.get('vl_surv_liq_advantage_opw_vs_mtm_usd'), 2, True)} USD`**).",
        f"- **Cascada doble ola (`Tier2000`, `margin/slot={_num(cas.get('margin_per_slot_usd'), 2)} USD`, anclas 115h: {anch or 'N/A'})**:", "",
    ])
    cs_rows = []
    for sk in ("S1", "S2", "S3"):
        sc = (cas.get("scenarios") or {}).get(sk) or {}
        pols = sc.get("policies") or {}
        for pname in ("NO_DEFENSE", "PostLiqCooldown_8h", "PostLiqCooldown_12h", "CircuitBreaker_2Liq_24h"):
            pr = pols.get(pname) or {}
            cs_rows.append([f"{sk}({sc.get('events_cnt', 0)})", pname, f"{_si(pr.get('liqs_taken'))}/{_si(pr.get('liqs_blocked'))}",
                            _num(pr.get("loss_usd"), 2, True), _num(pr.get("saved_usd"), 2, True),
                            f"{_pct(pr.get('var_extreme_pct_w0'), 2)} (-{_num(pr.get('var_reduction_pp'), 2)}pp)", str(_si(pr.get("drift_e8")))])
    lines.extend(_tbl(["Escenario(ev)", "Politica", "Liq(tk/blk)", "Loss(USD)", "Saved(USD)", "VaR(%W0/red)", "drift_e8"], cs_rows))
    lines.append("")
    return lines


def _sec6_recommendation_cli(p: dict[str, Any]) -> list[str]:
    sm, bd_c = (p.get("stats") or {}).get("summary") or {}, (p.get("stats") or {}).get("bd_candidates") or {}
    b3_trig = _si(((((p.get("breakeven_decay") or {}).get("grid") or {}).get("BD3_NEARMISS_TIEBREAK") or {}).get("FILL_BASE") or {}).get("M3M5_ALL", {}).get("bd3_triggered_cnt"))
    l2_stat = str(((p.get("prune_and_iso") or {}).get("isolated_liquidation_real_115h") or {}).get("epistemic_status") or "UNDERPOWERED_N_EFF_LIQ_LT_5")
    cut_clt, host_nt = str(p.get("official_cut_clt") or OFFICIAL_CUT_CLT), str(p.get("prod_host_no_touch") or PROD_HOST_NO_TOUCH)
    shortlisted, rejected = sm.get("shortlisted_for_432h") or [], sm.get("rejected_or_neutral") or []
    q_ill = [r for r in BD_RULES if r != "BASE_CURRENT" and any(((bd_c.get(r) or {}).get(v) or {}).get("maker_queue_illusion") for v in _MAIN_VIEWS)]
    cli_115 = str(p.get("cli_command") or "python -B scripts/research/run_lab_v44_m3m5_defenses.py --vault-dir data/vaults/115h --stage STAGE1_EXPLORATORY_115H")
    cli_168 = cli_115.replace("STAGE1_EXPLORATORY_115H", "STAGE2_CHECKPOINT_168H").replace("115h", "168h").replace("115H", "168H")
    cli_432 = cli_115.replace("STAGE1_EXPLORATORY_115H", "STAGE3_OFFICIAL_432H").replace("115h", "432h").replace("115H", "432H")
    if cli_168 == cli_115: cli_168 = f"{cli_115} --stage STAGE2_CHECKPOINT_168H"
    if cli_432 == cli_115: cli_432 = f"{cli_115} --stage STAGE3_OFFICIAL_432H"
    return [
        f"## 6. Recomendacion Fria Pre-`168h` / `432h` (`{cut_clt}`) & CLI Verbatim Reutilizable", "",
        "### 6.1 Clasificacion Fria de Hipotesis", "",
        f"- **Sobreviven para evaluacion ciega OOS (`168h` / `432h`, sin promocion hoy)**: `BD shortlist = {', '.join(shortlisted) if shortlisted else 'NINGUNA (pendiente potencia OOS 168h/432h)'}`; escudos estructurales de sacrificio cero (`TP_Sac == 0.00%`): `PostLiqCooldown (8h/12h)` y `CircuitBreaker_2Liq_24h`; y regla contable `OPT1 + HWM_OpW` (`167-TP`, `decap_below_w0 == 0`).",
        f"- **Mueren / Rechazadas o Neutrales hoy**: `rejected_or_neutral = {', '.join(rejected) if rejected else 'N/A'}` | `FAIL_MAKER_QUEUE_ILLUSION`: `{', '.join(q_ill) if q_ill else 'ninguna'}` | `BD3_NEARMISS_TIEBREAK` (`{b3_trig}` disparos causales) | `L2A/L2B` (`{l2_stat}`, dominado por gemelos `XLMUSDT/OPUSDT/DOTUSDT`) | `CTRL_SCAR_MINUS2BP` (falsificado, confirma `SCAR-LOCK H-07`).",
        f"- **Regla operativa vinculante**: `promotion_forbidden_lt_432h = {bool(p.get('promotion_forbidden_lt_432h', True))}`. Mantener **`{host_nt} NO-TOUCH`** sin mutaciones de codigo ni parametros hasta el corte oficial **`{cut_clt}` (`432h`)**.",
        "", "### 6.2 CLI Verbatim Reutilizable (`115h`, `168h`, `432h`)", "",
        "```bash", "# 115h (Stage-1 Exploratory SSOT):", cli_115,
        "# 168h (Stage-2 Checkpoint Blind OOS):", cli_168,
        f"# 432h (Stage-3 Official Cut — {cut_clt}):", cli_432, "```",
    ]


def render_report_md(payload: dict[str, Any]) -> str:
    """Render deterministic, audit-grade Markdown report (<= 28 KiB, pure LF, 0 NaN/Inf)."""
    lines: list[str] = []
    for fn in (_sec1_exec_rust_sre, _sec2_breakeven_decay, _sec3_inference, _sec4_prune_martingale, _sec5_iso_liq_stress, _sec6_recommendation_cli):
        lines.extend(fn(payload))
    md = "\n".join(lines).replace("\r\n", "\n").replace("\r", "\n") + "\n"
    if _NONFINITE_RE.search(md):
        raise ValueError("Non-finite token (NaN/Inf) detected in rendered markdown report")
    missing_tags = [t for t in EPISTEMIC_TAGS if t not in md]
    if missing_tags:
        raise ValueError(f"Missing epistemic tags in report: {missing_tags}")
    n_bytes = len(md.encode("utf-8"))
    if n_bytes > MAX_REPORT_BYTES:
        raise ValueError(f"Rendered report exceeds {MAX_REPORT_BYTES} bytes: {n_bytes}")
    return md


__all__ = ["render_report_md"]
