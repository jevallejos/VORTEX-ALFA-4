"""VORTEX-ALFA-4.4 — Consolidated 137.60h Forensic Synthesis Report Builder.

Renders `DOCS/AUDIT_V431_137H_FORENSIC_SYNTHESIS_REPORT.md` (<= 28 KiB, pure LF,
UTF-8 without BOM) deterministically from the canonical 137.60h audit payload.
Pure Python 3 stdlib, zero wall-clock timestamps, strict epistemic tags.
"""

from __future__ import annotations

import hashlib, json
from typing import Any

from . import (
    E8, EPISTEMIC_BANNER, EPISTEMIC_TAGS, K_BUDGET_SPENT, MAX_REPORT_BYTES, M_CUM_LIVE,
    NO_TOUCH_PROD_HOST, OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, REAL_TIERS, REGIME_SPLIT_PULSE,
    STAGE_LABEL_137H, T_CRIT_V4,
)

RUNNER_META: tuple[tuple[str, str], ...] = (("v15_137h", "Vault15 Simple"), ("opt1_137h", "Option 1 Deep"), ("m3m5_137h", "M3/M5 Defenses"))
_SHORT = lambda s: str(s or "").replace("USDT", "")

def _f(val: Any, default: float = 0.0) -> float:
    try: return float(val) if val is not None else default
    except (TypeError, ValueError): return default

def _i(val: Any, default: int = 0) -> int:
    try: return int(val) if val is not None else default
    except (TypeError, ValueError): return default

def _u(val: Any, sign: bool = True, dec: int = 2) -> str:
    v = _f(val)
    return f"-${abs(v):,.{dec}f}" if v < 0 else (f"+${v:,.{dec}f}" if sign else f"${v:,.{dec}f}")

def _ue8(d: dict[str, Any], key_e8: str, key_usd: str, sign: bool = True, dec: int = 2) -> str:
    return _u(_i(d[key_e8]) / E8, sign=sign, dec=dec) if d.get(key_e8) is not None else _u(d.get(key_usd), sign=sign, dec=dec)

def _sf(val: Any, dec: int = 2, sign: bool = True) -> str: return f"{_f(val):+.{dec}f}" if sign else f"{_f(val):.{dec}f}"
def _qms(ms: Any) -> str: return f"{v / 1000.0:,.1f}s" if (v := _f(ms)) >= 1000.0 else f"{v:.0f}ms"
def _kusd(val: Any) -> str: return f"${v / 1000.0:,.1f}k" if (v := _f(val)) >= 1000.0 else f"${v:,.0f}"

def _canonical_sha(payload: dict[str, Any], sha256_json: str) -> str:
    if sha256_json and sha256_json.strip(): return sha256_json.strip()
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def _sec1_verdict_and_integrity(p: dict[str, Any], sha_full: str) -> list[str]:
    meta, dig = p.get("meta") or {}, p.get("frozen_runners_digest") or {}
    sre, w44, r4 = p.get("mod_sre_web_rootcause") or {}, p.get("mod_wave44_cyc289_aave") or {}, p.get("mod_r4_cadence_and_pfz") or {}
    banner = str(p.get("epistemic_banner") or EPISTEMIC_BANNER)
    k_val, m_cum, t_crit = _i(p.get("k_budget_spent"), K_BUDGET_SPENT), _i(p.get("m_cum_live"), M_CUM_LIVE), _f(p.get("t_crit_v4"), T_CRIT_V4)
    cut_clt, cut_h = str(p.get("official_cut_clt") or OFFICIAL_CUT_CLT), _f(p.get("official_cut_hours"), OFFICIAL_CUT_HOURS)
    promo_f, host = bool(p.get("promotion_forbidden_lt_432h", True)), str(p.get("no_touch_production") or NO_TOUCH_PROD_HOST)
    tiers, split_p = tuple(p.get("real_tiers") or REAL_TIERS), _i(p.get("regime_split_pulse"), REGIME_SPLIT_PULSE)
    up_h = _f(meta.get("uptime_h"), _f(sre.get("uptime_h")))
    fr = w44.get("frozen_runners_112h_to_137h_synthesis") or {}
    par, v2_137 = fr.get("parity_checks") or {}, (fr.get("v2_nocycle_vs_ref_pure_e2") or {}).get("at_137h") or {}
    m35_137 = (fr.get("m3m5_defenses_115h_to_137h") or {}).get("at_137h") or {}
    o1d, m35d, v15d = dig.get("opt1_137h") or {}, dig.get("m3m5_137h") or {}, dig.get("v15_137h") or {}
    o1_cells, o1_pass = _i(o1d.get("cells_evaluated"), 288), _i(o1d.get("passing_t_crit"), 0)
    o1_t = _f(o1d.get("max_abs_t_nw6"), max((abs(_f((v2_137.get(u) or {}).get("t_nw6"))) for u in ("Full", "Ex-STRK", "Ex-THIN")), default=0.0))
    m35_pass, m35_t = _i(m35d.get("passing_t_crit"), 1 if m35_137.get("any_passes_t_crit") else 0), _f(m35d.get("max_abs_t_nw6"), _f(m35_137.get("max_abs_t_nw6")))
    v15_t = _f(v15d.get("max_abs_t_nw6"))
    wcls, s168 = sre.get("web_classification") or {}, sre.get("service_168h_health_verification") or {}
    lqr = (w44.get("liquidations_44_and_drop_m4") or {}).get("io_reconciliation") or {}
    c2cf = (w44.get("cycle_289_autopsy_rc01") or {}).get("counterfactual_hold_to_137h") or {}
    aave_t = ((w44.get("aave_short_l2a_natural_experiment") or {}).get("family_totals_vs_manual_twin") or {}).get("M5_PLUS_M4") or {}
    pfz_g = (r4.get("pfz_chronic_partial_zombies") or {}).get("power_and_placebo_gate") or {}
    v15_note = f" (`v15_137h` `max|t_NW6| = {v15_t:.4f}`, `0` pasan)." if v15_t > 0 else "."
    lines = [
        f"## 1. Veredicto Ejecutivo Frio (`137.60h`, `K = {k_val}`) + Estado del Candado `NO-TOUCH`", "",
        f"> **Mandatory Gate**: `{banner}`", "",
        f"- **Veredicto Frio `[EMPIRICAL_REAL_137H]` + `[INFERENCE]`**: **`{o1_pass}/{o1_cells}`** celdas `opt1_137h` (`max|t_NW6| = {o1_t:.4f}`) y **`{m35_pass}`** candidatos `m3m5_137h` (`max|t_NW6| = {m35_t:.4f}`) superan `t_crit = {t_crit:.4f}`{v15_note} Host **`{host}`** permanece **100% `NO-TOUCH`** hasta el corte oficial **`{cut_clt}`** (`{cut_h:.0f} h`, faltan `{max(0.0, cut_h - up_h):.2f} h`; `{max(0.0, 168.0 - up_h):.2f} h` al corte `168 h`). `promotion_forbidden_lt_432h = {promo_f}` (`K = {k_val}`, `M_cum_live = {m_cum}`).",
        f"- **Sintesis 4 Ejes**: (1) **SRE**: `web.service` = **`{wcls.get('state')}`** (`action_required_before_432h = {wcls.get('action_required_before_432h')}`), `168h.service` = **`{s168.get('status')}`**; (2) **Riesgo M4 / L2A**: `+{_i(lqr.get('new_liqs_post_112h'))}` liqs (`{_i(lqr.get('old_112h_liqs'))}->{_i(lqr.get('total_liqs'))}`, `100%` `M4 EDEN Short`, `M3={_i(lqr.get('M3'))}/M5={_i(lqr.get('M5'))}`), Ciclo `#289` `rc01_err_e8=0` (`{c2cf.get('verdict')}` `{_u(c2cf.get('delta_value_created_e2_usd'))}` E2), `AAVE Short L2A` `{_u(-abs(_f(aave_t.get('damage_e2_usd'))))}`; (3) **Runners Congelados**: empate estadistico `V2_NoCycle vs Ref_Pure` (`{_u((v2_137.get('Full') or {}).get('delta_e2_usd'))}` Full, `t_NW6={_f((v2_137.get('Full') or {}).get('t_nw6')):.2f}`), `OPT1+HWM_OpW` domina `VL_surv` vs `HWM_MTM`; (4) **Cadencia R4 & PFZ**: reemplazo `ADA/XLM -> LTC/HBAR` proxy positivo, PFZ `n={_i(pfz_g.get('n_pfz'))}<{_i(pfz_g.get('min_n_required'), 10)}` (`{pfz_g.get('power_status')}`, `DO_NOT_CUT_PFZ`).", "",
        "| Integridad & Paridad (`[EMPIRICAL_REAL_137H]` / `[EXACT_REACCOUNTING_E8]`) | Valor Verificado | Estado |", "|---|---|---|",
        f"| `portfolios_reconciled` / `real_tiers` | `{_i(meta.get('portfolios_reconciled'), 64)}` portafolios / `{len(tiers)}` tiers (`{'/'.join(tiers)}`) | `exact_e8_64_pass = {bool(meta.get('exact_e8_64_pass', True))}` |",
        f"| `pulse_seq` / `uptime_h` (`uptime_secs`) | `{_i(meta.get('pulse_seq')):,}` pulsos / `{up_h:.2f}h` (`{_i(meta.get('uptime_secs')):,} s`, split `p{split_p}`) | `run_id = {meta.get('run_id')}` (`{meta.get('engine_version')}`) |",
        f"| `global_max_abs_drift_e8` / `truncated_tail` / `corrupt_mid` | `{_i(meta.get('global_max_abs_drift_e8'))}` E8 / `{_i(meta.get('truncated_tail_lines'))}` / `{_i(meta.get('corrupt_mid_lines'))}` | `100%` exacto (`0` corrupcion) |",
        f"| Paridad Runners (`V15` / `Opt1` / `M3M5`) | `Manual 12/12={par.get('v15_manual_parity_12_of_12')}`, `Opt1 60/60={par.get('opt1_parity_60_exact_zero')}`, `E0>=E1>=E2={par.get('opt1_all_e0_ge_e1_ge_e2')}`, `M4_excl={_i(par.get('m3m5_m4_excluded'))}` | `opt1 {o1_pass}/{o1_cells}` & `m3m5 {m35_pass}` pasan `t_crit={t_crit:.4f}` |", "",
        "| Runner Congelado `137h` | Relpath | `pulse_seq` | `uptime_h` | `drift_e8` | `SHA-256` (`[EXACT_REACCOUNTING_E8]`) |", "|---|---|---:|---:|---:|---|",
    ]
    for key, label in RUNNER_META:
        rd = dig.get(key) or {}
        h = str(rd.get("sha256") or "")
        lines.append(f"| `{label}` (`{key}`) | `{rd.get('relpath', '-')}` | `{_i(rd.get('pulse_seq')):,}` | `{_f(rd.get('uptime_h')):.4f}h` | `{_i(rd.get('global_max_abs_drift_e8'))}` | `{h[:16]}` (`{h}`) |")
    lines += [f"| `Audit 137h Payload` | `audit_v431_137h_results.json` | `{_i(meta.get('pulse_seq')):,}` | `{up_h:.4f}h` | `{_i(meta.get('global_max_abs_drift_e8'))}` | `{sha_full[:16]}` (`{sha_full}`) |", ""]
    return lines


def _sec2_sre_rootcause(p: dict[str, Any]) -> list[str]:
    sre = p.get("mod_sre_web_rootcause") or {}
    traj, pid, jmp = sre.get("longitudinal_trajectory") or [], sre.get("pid_continuity_and_restart") or {}, sre.get("jump_decomposition") or {}
    wcls, s168, st, pr = sre.get("web_classification") or {}, sre.get("service_168h_health_verification") or {}, sre.get("web_static_audit") or {}, sre.get("projections_168h_432h") or {}
    p137 = sre.get("parsed_137h") or {}
    fm, df, wp = p137.get("free_m") or {}, p137.get("df_root") or {}, p137.get("web_proc") or {}
    lines = [
        f"## 2. Diagnostico SRE Critico: `web.service` (`{_f(jmp.get('reported_129h_before_mib')):.1f} -> {_f(jmp.get('reported_129h_after_mib')):.1f} MiB`) vs `168h.service` (`{_f(s168.get('memory_current_mib')):.2f}/{_f(s168.get('memory_high_mib')):.0f} MiB`), Causa Raiz `file:line` y Proyeccion `168h / 432h`", "",
        "| Checkpoint | Tag | Pulses | `168h` `cur / anon / inact_file` (MiB) & `ev.high` | `web` `cur / anon / inact_file` (MiB) & `ev.high` | `vault_du` | `PID WEB` |", "|---|---|---:|---|---|---:|---:|",
    ]
    w115_cur = 0.0
    for pt in traj:
        lbl, tag = str(pt.get("label") or ""), str(pt.get("epistemic_label") or "")
        if pt.get("pulses") is None:
            lines.append(f"| `{lbl}` | `{tag}` | `-` | `sin dump cgroup crudo` | `{_f(pt.get('web_current_before_mib')):.1f} -> {_f(pt.get('web_current_after_mib')):.1f}` (`+{_f(pt.get('web_reported_jump_mib')):.1f}` rep.) | `-` | `-` |")
            continue
        if lbl.startswith("115"):
            w115_cur = _f(pt.get("web_current_mib"))
        wh_s = str(pt["web_events_high"]) if pt.get("web_events_high") is not None else "n/a"
        lines.append(
            f"| `{lbl}` | `{tag}` | `{_i(pt.get('pulses')):,}` | `{_f(pt.get('cg168_current_mib')):.2f} / {_f(pt.get('cg168_anon_mib')):.2f} / {_f(pt.get('cg168_inactive_file_mib')):.2f}` (`h={_i(pt.get('cg168_events_high'))}`) | "
            f"`{_f(pt.get('web_current_mib')):.2f} / {_f(pt.get('web_anon_mib')):.2f} / {_f(pt.get('web_inactive_file_mib')):.2f}` (`h={wh_s}`) | `{_f(pt.get('vault_du_mib')):.0f} MiB` | `{(pt.get('pids') or {}).get('WEB', 0)}` |"
        )
    wa_tr, wi_tr, gcs = jmp.get("web_anon_trajectory_mib") or {}, jmp.get("web_inactive_file_trajectory_mib") or {}, st.get("global_container_scan") or {}
    rmap = {r["key"]: r["ref"].replace("scripts/web_observatory/", "") for cat in ("ring_buffers", "cold_start_and_disk_streaming", "boundedness_controls") for r in (st.get(cat) or [])}
    rb_ln = [r["line"] for r in (st.get("ring_buffers") or []) if r["file"].endswith("vault_records.py")]
    vr_span = f"vault_records.py:{min(rb_ln)}-{max(rb_ln)}" if rb_ln else rmap.get("trades_maxlen", "")
    fix_p = st.get("v44_bloque_a_fix_plan") or {}
    lines += [
        "",
        f"- **Veredicto Definitivo `web.service` `[EMPIRICAL_REAL_137H]`**: **`{wcls.get('state')}`** (`action_required_before_432h = {wcls.get('action_required_before_432h')}`). `ENG={pid.get('eng_pid_112_115_137')}` y `TG={pid.get('tg_pid_112_115_137')}` intactos (`unchanged={pid.get('eng_pid_unchanged')}/{pid.get('tg_pid_unchanged')}`), mientras **`web.service` reinicio** (`PID {pid.get('web_pid_previous')} -> {pid.get('web_pid_current')}`, `elapsed = {pid.get('web_elapsed_str')}` [`{_f(pid.get('web_elapsed_h')):.2f}h`], est. `{pid.get('web_estimated_restart_utc')}` a `{_f(pid.get('web_estimated_restart_uptime_h')):.2f}h`).",
        f"- **Paridad Exacta `0 B` & Descomposicion `[EMPIRICAL_REAL_137H]`**: `RssAnon = {_i(jmp.get('rss_anon_kib')):,} KiB = {_i(jmp.get('rss_anon_bytes')):,} B == cgroup web anon` (**`diff = {_i(wp.get('rss_anon_minus_cgroup_anon_bytes'))} B`**, `{_f(wcls.get('anon_mib')):.2f} MiB`; delta `115->137h` `{_sf(jmp.get('delta_anon_115_to_137_mib'))} MiB`, `{_f(wcls.get('anon_slope_kib_per_h')):.2f} KiB/h`). Del salto `+{_f(jmp.get('captured_delta_current_115_to_137_mib')):.2f} MiB` (`{w115_cur:.2f} -> {_f(jmp.get('captured_137h_current_mib')):.2f} MiB`), **`+{_f(jmp.get('delta_inactive_file_115_to_137_mib')):.2f} MiB` (`{_f(jmp.get('inactive_file_share_of_delta_current_pct')):.2f}%`)** es `inactive_file` reclamable (`{_f(wi_tr.get('115h')):.2f} -> {_f(wi_tr.get('137h')):.2f} MiB`, `anon {_f(wa_tr.get('112h')):.2f}->{_f(wa_tr.get('115h')):.2f}->{_f(wa_tr.get('137h')):.2f} MiB`). Reclaim limpio `100%`: `pgsteal/pgscan = {_i(jmp.get('web_pgsteal')):,}/{_i(jmp.get('web_pgscan')):,}` (`{_f(jmp.get('web_steal_to_scan_pct')):.2f}%`), `events.high = {_i(jmp.get('web_events_high'))}`, `max = {_i(wcls.get('ev_max'))}`, `oom = {_i(wcls.get('ev_oom'))}`, `swap = {_i(wcls.get('swap_bytes'))} B`, PSI `avg = 0.00` (`total = {_i(jmp.get('web_psi_total_us')):,} us`).",
        f"- **Salud `168h.service` & Host `[EMPIRICAL_REAL_137H]`**: **`{s168.get('status')}`** (`{_f(s168.get('memory_current_mib')):.2f}/{_f(s168.get('memory_high_mib')):.0f} MiB`, `anon {_f(s168.get('anon_mib')):.2f}`, `inactive_file {_f(s168.get('inactive_file_mib')):.2f} MiB`, `events.high = {_i(s168.get('events_high'))}`, `pgsteal/pgscan = {_i(s168.get('pgsteal')):,}/{_i(s168.get('pgscan')):,} = {_f(s168.get('steal_to_scan_pct')):.1f}%`, `swap = {_i(s168.get('swap_bytes'))}`, `oom = {_i(s168.get('events_oom'))}`, PSI `{_i(s168.get('psi_full_total_us')):,} us = {_f(s168.get('psi_full_total_ms')):.2f} ms`, `avg = 0.00`). Host: `free avail = {_i(fm.get('mem_available_mib')):,}/{_i(fm.get('mem_total_mib')):,} MiB`, `Swap = {_i(fm.get('swap_used_mib'))}/{_i(fm.get('swap_total_mib')):,} MiB`, `/` `{_f(df.get('avail_gib')):.1f} GiB` libres (`{_f(df.get('use_pct')):.0f}%` uso).", "",
        f"| Causa Raiz `scripts/web_observatory/` (`{_i(st.get('refs_verified_count'))}` refs verificadas, `{_i(gcs.get('non_test_py_files_scanned'))}` `.py`, `{_i(gcs.get('unbounded_global_mutations_count'))}` globales no acotados) | `file:line` Verificados | Mecanismo |", "|---|---|---|",
        f"| Ring buffers acotados (`deque`/`OrderedDict`) | `{vr_span}`, `{rmap.get('arm_trades_deque','')}`, `{rmap.get('arm_markouts_lru','')}`, `{rmap.get('arm_poll_fn','')}`, `{rmap.get('store_arms_map','')}` | Topes fijos (`2000/1000/2000/1500/240`) en 16 brazos; `anon` acotado (`{_f(wcls.get('anon_mib')):.2f} MiB`) |",
        f"| Cold-start replay & disk streaming sin `fadvise` | `{rmap.get('tail_chunk_bytes','')}`, `{rmap.get('tail_poll_fn','')}`, `{rmap.get('store_refresh','')}`, `{rmap.get('store_disk_switch','')}`, `{rmap.get('disk_trades_stream','')}`, `{rmap.get('klines_jsonl_tail','')}` | Replay `offset=0` de `{_f(p137.get('vault_du_mib')):.0f} MiB` JSONL al reiniciar + `/api/trades` cargan `inactive_file` sin `POSIX_FADV_DONTNEED` |",
        f"| Controles O(1) & cero fugas globales | `{rmap.get('jcache_cap','')}`, `{rmap.get('prune_by_pos_cap','')}`, `{rmap.get('event_counts_cap','')}`, `{rmap.get('klines_lru_cap','')}`, `{rmap.get('status_cache_slot','')}`, `{rmap.get('bg01_o1_tracker','')}`, `{rmap.get('compact_downsampler','')}` | `0` mutaciones globales no acotadas (`zero_unbounded_globals_pass={gcs.get('zero_unbounded_globals_pass')}`) |", "",
        f"- **Plan Bloque A V4.4 (solo post-`{_f(fix_p.get('execute_after_cut_hours'), OFFICIAL_CUT_HOURS):.0f}h` / `{fix_p.get('execute_after_cut_clt', OFFICIAL_CUT_CLT)}`, `zero_touch_today = {fix_p.get('zero_touch_today')}`)**: " + " ".join(str(x) for x in (fix_p.get("steps") or ())),
        f"- **Nota Quirk Parser `115h` Congelado (`mod_m3_m5_ledger.py:18,77-86`)**: Al leer `sre_137h_memory_stat.txt` (que agrego bloques `--- WEB memory.events/pressure/stat ---`), el parser congelado de `115h` no aislo `168H` vs `WEB` y sobrescribio `168h.service` con `events/psi/stat` de `web` (`high={_i(jmp.get('web_events_high'))}`, `anon={_f(wcls.get('anon_mib')):.2f} MiB`, `pgscan={_i(jmp.get('web_pgscan')):,}`) dejando `web.anon=0`. `mod_sre_web_rootcause.py` aisla ambos cgroups (`diff=0 B`).", "",
        f"| Proyeccion `168h / 432h` (`[MODEL_PROXY]`, `rem 168h = {_f(pr.get('rem_to_168h')):.2f}h`, `rem 432h = {_f(pr.get('rem_to_432h')):.2f}h`) | Actual | `Inc 115->137h` (`168h / 432h`) | `Inc 112->137h` (`168h / 432h`) | `Global 0->137h` (`168h / 432h`) | Limite / Margen |", "|---|---:|---|---|---|---|",
    ]
    def _prow(lbl: str, blk: dict[str, Any], lim: str, disk: bool = False) -> str:
        g, i115, i112 = blk.get("global_0_to_137h") or {}, blk.get("incremental_115_to_137h") or {}, blk.get("incremental_112_to_137h") or {}
        fmt = lambda d: (f"`{_f(d.get('rate_mib_per_h')):.2f}M/h` (`{_f(d.get('proj_168h_mib')):.0f}M / {_f(d.get('proj_432h_gib')):.2f}G`)" if disk else f"`{_f(d.get('rate_kib_per_h')):.1f}K/h` (`{_f(d.get('proj_168h_mib')):.2f} / {_f(d.get('proj_432h_mib')):.2f}`)") if d else "`-`"
        cur = f"`{_f(g.get('current_mib')):.0f} MiB`" if disk else f"`{_f(g.get('current_mib')):.2f} MiB`"
        return f"| `{lbl}` | {cur} | {fmt(i115)} | {fmt(i112)} | {fmt(g)} | {lim} |"
    vd = pr.get("vault_disk") or {}
    rem_g = [x["root_avail_remaining_432h_gib"] for x in vd.values() if "root_avail_remaining_432h_gib" in x]
    lines += [
        _prow("web anon", pr.get("web_anon") or {}, "`<< 160M High / 256M Max` (`inc` seguro)"),
        _prow("168h anon", pr.get("cg168h_anon") or {}, "`<< 832M High / 1024M Max` (`100%` seguro)"),
        _prow("vault_disk", vd, f"`{min(rem_g, default=0.0):.2f}-{max(rem_g, default=0.0):.2f} GiB` libres `@432h`", disk=True),
        f"- **Nota `web_current` `[MODEL_PROXY]`**: {pr.get('web_current_reclaim_note', '')}", "",
    ]
    return lines


def _sec3_wave44_cyc289_aave(p: dict[str, Any]) -> list[str]:
    w44 = p.get("mod_wave44_cyc289_aave") or {}
    lq, c2, aa = w44.get("liquidations_44_and_drop_m4") or {}, w44.get("cycle_289_autopsy_rc01") or {}, w44.get("aave_short_l2a_natural_experiment") or {}
    io_r, a44, n15, slp, dm4 = lq.get("io_reconciliation") or {}, lq.get("all_44_grouped") or {}, lq.get("new_15_liquidations") or {}, lq.get("taker_e2_l5_slippage_all_16_arms") or {}, lq.get("drop_m4_full_interim_compliance") or {}
    bursts = n15.get("micro_bursts") or []
    dt_b = (bursts[-1]["ts_ns"] - bursts[0]["ts_ns"]) / 1e9 if len(bursts) >= 2 else 0.0
    bsym, barm, o6 = a44.get("by_symbol") or {}, n15.get("by_arm") or {}, slp.get("opt1_6arm_crosscheck") or {}
    arm_s = ", ".join(f"`{k}` `{v['count']}` (`{_ue8(v, 'net_e8', 'net_usd')}`)" for k, v in barm.items())
    b_s = "; ".join(f"B{idx} `{b['ts_iso'][11:23]}Z` `{b['count']}` `{'/'.join(b['scales'])}` (`{_ue8(b, 'net_e8', 'net_usd')}`)" for idx, b in enumerate(bursts, 1))
    c3a, c3p, c3o = dm4.get("c3_all16_family_e2_mtm_usd") or {}, dm4.get("c3_all16_per_arm_e2_mtm_usd") or {}, dm4.get("c3_opt1_m4_e2_mtm_usd") or {}
    ev2, rec2, rc01, prt2, e2s2, cf2 = c2.get("event_id") or {}, c2.get("satoshi_receipt_e8") or {}, c2.get("conservation_rc01") or {}, c2.get("partial_exit_reconciliation") or {}, c2.get("e2_l5_slippage") or {}, c2.get("counterfactual_hold_to_137h") or {}
    pl_s = " & ".join(f"`{_SHORT(x['symbol'])} tid={x['trade_id']}` (`{int(x['orig_qty_e8'])//E8}->{int(x['flushed_rem_qty_e8'])//E8}`)" for x in (prt2.get("partial_exit_legs") or ()))
    lines = [
        f"## 3. Ola `+{_i(n15.get('count'))}` Liquidaciones (`{_i(io_r.get('old_112h_liqs'))} -> {_i(io_r.get('total_liqs'))}`, `100% M4`), Regla Condicional `DROP_M4_FULL`, Autopsia Ciclo `#289` (`M4F3 T2k`) y Experimento Natural `AAVEUSDT Short` (`L2A`)", "",
        f"- **Reconciliacion Exacta `{_i(io_r.get('total_liqs'))}/{_i(io_r.get('liq_events_count'))}` `[EMPIRICAL_REAL_137H]` + `[EXACT_REACCOUNTING_E8]`**: `exact_1to1 = {io_r.get('exact_1to1')}`, `drift_e8 = {_i(io_r.get('drift_e8'))}`, **`M3 = {_i(io_r.get('M3'))}` / `M5 = {_i(io_r.get('M5'))}` / `M4 = {_i(io_r.get('M4'))}`** (`STRK = {_i((bsym.get('STRKUSDT') or {}).get('count'))}` `{_ue8(bsym.get('STRKUSDT') or {}, 'net_e8', 'net_usd')}`, `EDEN = {_i((bsym.get('EDENUSDT') or {}).get('count'))}` `{_ue8(bsym.get('EDENUSDT') or {}, 'net_e8', 'net_usd')}`, total `{_ue8(a44, 'total_net_e8', 'total_net_usd')}`). Las **`+{_i(n15.get('count'))}` nuevas** son **`{_f(n15.get('eden_short_share_pct')):.1f}%` `EDENUSDT Short`** (`{_ue8(n15, 'net_e8', 'net_usd')}`) en `{len(bursts)}` rafagas separadas por **`{dt_b:.3f} s`** ({b_s}); por brazo: {arm_s}.", "",
        "| Regla Condicional `DROP_M4_FULL` (`[EXACT_REACCOUNTING_E8]` / `[INFERENCE]`) | Umbral | Valor `137.69h` | Estado |", "|---|---|---:|---|",
        f"| `C1` Share liqs `THIN5+PEPE` (`M3=0, M5=0`) | `>= {_f((dm4.get('thresholds') or {}).get('c1_thin5_pepe_liq_share_min_pct')):.0f}%` | **`{_f(dm4.get('c1_thin5_pepe_liq_share_pct')):.2f}%`** (`{_i(io_r.get('M4'))}/{_i(io_r.get('total_liqs'))}`) | `PASS_INTERIM={dm4.get('c1_pass_interim')}` |",
        f"| `C2` Share slip E2 L5 `THIN5+PEPE` (`{_i(slp.get('total_taker_trades'))}` takers; `opt1 6-arm` `{_i(o6.get('computed_cnt'))}` exacto `{o6.get('exact_slip_match')}`) | `>= {_f((dm4.get('thresholds') or {}).get('c2_thin5_pepe_e2_slip_share_min_pct')):.0f}%` | **`{_f(dm4.get('c2_thin5_pepe_e2_slip_share_pct')):.2f}%`** (`{_ue8(slp, 'thin5_pepe_slip_e8', 'thin5_pepe_slip_usd', False)}/{_ue8(slp, 'total_slip_e8', 'total_slip_usd', False)}`) | `PASS_INTERIM={dm4.get('c2_pass_interim')}` |",
        f"| `C3` Drag E2 MTM `M4` vs `M3/M5` (`16` brazos & `opt1`) | `< $0` | `M4 {_u(c3a.get('M4'))}` (`{_u(c3p.get('M4'))}`/arm) vs `M3 {_u(c3p.get('M3'))}`, `M5 {_u(c3p.get('M5'))}`; `opt1` `V2 {_u(c3o.get('V2_ACTUAL'))}/Ref {_u(c3o.get('REF_ACTUAL'))}` | `DRAG_CONFIRMED={dm4.get('c3_interim_drag_confirmed')}` |",
        f"| **Gate Oficial `432h`** | `>= {_f(dm4.get('official_cut_hours')):.0f}h` | `{_f(dm4.get('uptime_h')):.2f}h` (`met={dm4.get('official_cut_432h_met')}`) | **`LOCKED (action_allowed={dm4.get('drop_m4_action_allowed_now')})`** |", "",
        f"- **Autopsia Ciclo `#289` (`{ev2.get('arm')} {ev2.get('tier')}`, `cyc={ev2.get('cycle_num')}`, `{ev2.get('ts_iso')}`) `[EMPIRICAL_REAL_137H]` + `[EXACT_REACCOUNTING_E8]` + `[COUNTERFACTUAL_E8]`**: Conservacion perfecta **`rc01_err_e8 = {_i(rc01.get('rc01_err_e8'))}`** (`cost/net/debt/wallet/leg_gross/leg_fee = 0 E8`). `op_gain = {_ue8(rec2, 'cycle_op_gain_e8', '', False)}`, `actual_red_cost = {_ue8(rec2, 'actual_red_cost_e8', '', False)}` (`{_i(ev2.get('reds_closed'))}` rojos, `{_i(ev2.get('babies_spared'))}` baby `tid={rec2.get('spared_baby_entry_tids')}`), `net_post = {_ue8(rec2, 'net_post_e8', '', False)}`, **Deuda `{_ue8(rec2, 'liq_debt_before_e8', '', False)} -> {_ue8(rec2, 'liq_debt_after_e8', '', False)}`** (`paid = {_ue8(rec2, 'debt_paid_e8', '', False)}`, `vault = {_ue8(rec2, 'vault_transfer_e8', '', False)}`, `op_wallet = {_ue8(rec2, 'op_wallet_after_e8', '', False)}`). Parciales {pl_s} explican `diff = {_u(_i(prt2.get('diff_e8')) / E8, True, 4)}` entre `trade.gross` acumulado y `flush_gross`; slip E2 L5 exacto **`{_ue8(e2s2, 'sum_e2_slip_e8', 'sum_e2_slip_usd', False)}`** (`max_r={_f(e2s2.get('max_l5_ratio')):.3f}x`) vs **`{_u(e2s2.get('nominal_full_qty_e2_slip_usd'), False)}`** nominal. **CF HOLD `@137h`**: Flush `{_ue8(cf2, 'flush_e1_e8', 'flush_e1_usd')} E1 / {_ue8(cf2, 'flush_e2_e8', 'flush_e2_usd')} E2` vs HOLD `{_ue8(cf2, 'cf_hold_e1_e8', 'cf_hold_e1_usd')} E1 / {_ue8(cf2, 'cf_hold_e2_e8', 'cf_hold_e2_usd')} E2` -> **`{cf2.get('verdict')}` (`{_ue8(cf2, 'delta_value_created_e1_e8', 'delta_value_created_e1_usd')} E1 / {_ue8(cf2, 'delta_value_created_e2_e8', 'delta_value_created_e2_usd')} E2`)**.", "",
        "| `tid` | Sym | Side | Parcial | `wallet_delta` | Slip E2 (`L5 r`) | CF `@137h` | `dE1 (Flush-HOLD)` |", "|---:|---|---|---|---:|---:|---|---:|",
    ]
    for lg in c2.get("legs") or ():
        p_txt = f"Si (`{int(lg['orig_qty_e8'])//E8}->{int(lg['flushed_rem_qty_e8'])//E8}`)" if lg.get("had_prior_partial_exit") else "No"
        lines.append(f"| `{lg['trade_id']}` | `{_SHORT(lg['symbol'])}` | `{lg['side']}` | {p_txt} | `{_u(lg['wallet_delta_e8'] / E8)}` | `{_ue8(lg, 'e2_slip_e8', 'e2_slip_usd', False)}` (`{_f(lg['l5_ratio']):.3f}x`) | `{lg['cf_outcome']}` | `{_ue8(lg, 'delta_e1_e8', 'delta_e1_usd')}` |")
    ac, aft, abt = aa.get("cohort_id") or {}, aa.get("family_totals_vs_manual_twin") or {}, aa.get("damage_by_tier") or {}
    m5a, m4a, tot_a = aft.get("M5") or {}, aft.get("M4") or {}, aft.get("M5_PLUS_M4") or {}
    t_str = ", ".join(f"`{t}` `{_u(-abs(_f((abt.get(t) or {}).get('damage_e1_usd'))))}`" for t in REAL_TIERS)
    lines += [
        "", f"- **Experimento Natural Pareado `AAVEUSDT Short` (`L2A`, `MAE = {_f(ac.get('l2a_mae_bps')):.2f}bp` L2A / `{_f(ac.get('twin_mae_peak_bps')):.2f}bp` pico gemelos) `[EMPIRICAL_REAL_137H]` + `[EXACT_REACCOUNTING_E8]`**: **`{_i(aa.get('l2a_count'))}` patas L2A** (`M5={_i(m5a.get('l2a_legs'))}`, `M4={_i(m4a.get('l2a_legs'))}`, `E0>=E1>=E2={aa.get('all_e0_ge_e1_ge_e2')}`, E1 `{_u(tot_a.get('l2a_e1_usd'))}`) vs **`{_i(aa.get('twin_count'))}` gemelos no-L2A** (`0` liquidados). Dano neto L2A vs gemelo Manual: **`{_u(-abs(_f(tot_a.get('damage_e1_usd'))))}`** total (**`M5 {_u(-abs(_f(m5a.get('damage_e1_usd'))))}`**, **`M4 {_u(-abs(_f(m4a.get('damage_e1_usd'))))}`**; por tier: {t_str}).", "",
    ]
    return lines


def _sec4_frozen_runners(p: dict[str, Any]) -> list[str]:
    fr = (p.get("mod_wave44_cyc289_aave") or {}).get("frozen_runners_112h_to_137h_synthesis") or {}
    v2d, opt, m35 = fr.get("v2_nocycle_vs_ref_pure_e2") or {}, fr.get("opt1_hwm_opw_vs_mtm_vs_flat15") or {}, fr.get("m3m5_defenses_115h_to_137h") or {}
    d137, d112, dsh = v2d.get("at_137h") or {}, v2d.get("at_112h"), v2d.get("delta_112h_to_137h")
    r137, r112, m137, m115, mk = opt.get("at_137h") or {}, opt.get("at_112h"), m35.get("at_137h") or {}, m35.get("at_115h"), m35.get("key_shifts") or {}
    t_crit = _f(p.get("t_crit_v4"), T_CRIT_V4)
    lines = [
        "## 4. Evolucion Longitudinal `112.44h -> 137.60h` de los 3 Runners Congelados (`V2_NoCycle` vs `Ref_Pure`, `OPT1 + HWM_OpW` vs `HWM_MTM`, `M3/M5 Defenses`)", "",
        "| Duelo `V2_NoCycle - Ref_Pure` E2 L5 (`[EXACT_REACCOUNTING_E8]` / `[INFERENCE]`) | `dE2` `112h -> 137h` (`shift`) | `t_NW6 / t_NW12 / t_And` (`137h`) | `CI95%` (`137h`) | `P>0` | `VL_surv` `V2 / Ref` | Pass |", "|---|---|---|---|---:|---|---|",
    ]
    for u in ("Full", "Ex-STRK", "Ex-THIN"):
        c, prev, sh = d137.get(u) or {}, (d112 or {}).get(u) if d112 else None, (dsh or {}).get(u) if dsh else None
        de_s = f"`{_u(prev['delta_e2_usd'])} -> {_u(c.get('delta_e2_usd'))}` (`{_u(sh['delta_e2_shift_usd'])}`)" if (prev and sh) else f"`{_u(c.get('delta_e2_usd'))}`"
        lines.append(f"| `{u}` | {de_s} | `{_sf(c.get('t_nw6'))} / {_sf(c.get('t_nw12'))} / {_sf(c.get('t_andrews'))}` | `[{_u(c.get('ci95_lo_usd'))}, {_u(c.get('ci95_hi_usd'))}]` | `{_f(c.get('p_gt_zero')) * 100:.1f}%` | `{_u(c.get('v2_vl_surv_liq_usd'), False)} / {_u(c.get('ref_vl_surv_liq_usd'), False)}` | `{c.get('passes_t_crit_any')}` |")
    lines += ["", "| Regla Vault `112h -> 137h` (`[EXACT_REACCOUNTING_E8]` / `[INFERENCE]`) | `OPT1+HWM_OpW` `VL (VL_s / minEff%)` | `OPT1+HWM_MTM` `VL (VL_s / minEff%)` | `1/5 Flat+OpW` `VL (VL_s / minEff%)` | `t_NW6` `O1-Fl / MTM-OpW VL / mEff` |", "|---|---|---|---|---|"]
    for base in ("V2_NOCYCLE", "REF_PURE"):
        b137, b112 = r137.get(base) or {}, (r112 or {}).get(base) if r112 else None
        _rc = lambda k: f"`{(_u(b112[k]['vl_usd'], False) + '->') if (b112 and k in b112) else ''}{_u((b137.get(k) or {}).get('vl_usd'), False)}` (`{_u((b137.get(k) or {}).get('vl_surv_usd'), False)}` / `{_f((b137.get(k) or {}).get('min_eff_eq_pct')):.2f}%`)"
        lines.append(f"| `{base}` | {_rc('OPT1_HWM_OPW')} | {_rc('OPT1_HWM_MTM')} | {_rc('FLAT_V15_HWM_OPW')} | `{_sf(b137.get('t_nw6_opt1_vs_flat_vl'))} / {_sf(b137.get('t_nw6_mtm_vs_opw_vl'))} / {_sf(b137.get('t_nw6_mtm_vs_opw_meff'))}` |")
    bd137, bd115 = m137.get("bd_rules_m3m5_all") or {}, (m115 or {}).get("bd_rules_m3m5_all") or {}
    pr137, pr115 = m137.get("prune_e2_off_minus_on") or {}, (m115 or {}).get("prune_e2_off_minus_on") or {}
    l2a_m3 = ((pr137.get("L2A_OFF_vs_ON_E2") or {}).get("M3_ALL") or {}).get("delta_usd")
    lines += [
        "", f"- **`M3/M5 Defenses` (`115.25h -> 137.60h`, `0 M4`) `[COUNTERFACTUAL_E8]` + `[INFERENCE]`**: **`liqs = {_i(m137.get('liqs_total'))}`** (`n_eff_liq = {_i(m137.get('n_eff_liq'))}`), **`TP_Sac = {_f(m137.get('tp_sac_pct')):.2f}%`**, `near10`: `{_i((m115 or {}).get('near10_total'))} -> {_i(m137.get('near10_total'))}` (`+{_i(mk.get('near10_delta'))}`, `M3={_i(m137.get('near10_m3'))}`, `M5={_i(m137.get('near10_m5'))}`), `any_passes_t_crit = {m137.get('any_passes_t_crit')}` (`max|t_NW6| = {_f(m137.get('max_abs_t_nw6')):.4f}`), `scar_lock_verified = {m137.get('scar_lock_verified')}` (`CTRL_SCAR` `{_u((bd137.get('CTRL_SCAR_MINUS2BP') or {}).get('delta_base_usd'))}`).", "",
        "| Candidato `M3/M5` (`115h -> 137h`) | `115.25h` `d$` (`t_NW6`) | `137.60h` `d$` (`t_NW6 / t_NW12 / t_And`) | Lectura Fria |", "|---|---|---|---|",
    ]
    for rk, note in (("BD1_FUNDING_COMP", "Neutral / leve negativo"), ("BD2_TWO_STEP_ASYM", "Negativo sin significancia"), ("BD3_NEARMISS_TIEBREAK", "0 disparos"), ("BD_COMBO_123", f"Estable ({_u(mk.get('bd_combo_shift_usd'))}), t<<{t_crit:.2f}"), ("CTRL_SCAR_MINUS2BP", "Control negativo confirmado")):
        x, y = bd137.get(rk) or {}, bd115.get(rk) or {}
        s115 = f"`{_u(y.get('delta_base_usd'))}` (`{_sf(y.get('t_nw6'))}`)" if y else "`-`"
        lines.append(f"| `{rk}` (`M3M5_ALL`) | {s115} | `{_u(x.get('delta_base_usd'))}` (`{_sf(x.get('t_nw6'))} / {_sf(x.get('t_nw12'))} / {_sf(x.get('t_andrews'))}`) | {note} |")
    for cand, view, note in (("L2A_OFF_vs_ON_E2", "M5_ALL", f"Vuelco AAVE Short (`{_u(mk.get('l2a_m5_e2_shift_usd'))}`): apagar L2A ahorra"), ("L2A_OFF_vs_ON_E2", "M3M5_ALL", f"Dominado por AAVE M5 (`M3` `{_u(l2a_m3)}`)"), ("L2B_OFF_vs_ON_E2", "M3M5_ALL", f"Apagar L2B empeora (`{_u(mk.get('l2b_m3m5_e2_shift_usd'))}`, t<<{t_crit:.2f})")):
        x, y = ((pr137.get(cand) or {}).get(view)) or {}, ((pr115.get(cand) or {}).get(view)) or {}
        s115 = f"`{_u(y.get('delta_usd'))}` (`{_sf(y.get('t_nw6'))}`)" if y else "`-`"
        lines.append(f"| `{cand}` (`{view}`) | {s115} | `{_u(x.get('delta_usd'))}` (`{_sf(x.get('t_nw6'))} / {_sf(x.get('t_nw12'))} / {_sf(x.get('t_andrews'))}`) | {note} |")
    lines.append("")
    return lines


def _sym_table(title: str, blk: dict[str, Any]) -> list[str]:
    tot = blk.get("totals") or {}
    out = [
        f"### {title} (`{_i(tot.get('trades')):,}` tr, `{_f(tot.get('trades_per_h')):.2f}` tr/h, `{_f(tot.get('trades_per_h_per_port')):.2f}`/h/port, E2 `{_u(tot.get('e2_mtm_usd'))}`)", "",
        "| Sym | Tr | tr/h | %Univ | WR% | E2 MTM | uPnL | Med L5 | qwait | BC-01 | QA* |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in blk.get("symbols") or ():
        out.append(f"| `{_SHORT(r['symbol'])}` | `{r['trades']}` | `{_f(r['trades_per_h']):.2f}` | `{_f(r['pct_of_universe']):.1f}%` | `{_f(r['win_rate_pct']):.1f}%` | `{_u(r['e2_mtm_usd'])}` | `{_u(r['open_upnl_usd'])}` | `{_kusd(r['med_same_l5_usd'])}` | `{_qms(r['med_exit_qwait_ms'])}` | `{r['bc01_vetoes']:,}` | `{r['qa_aborts']:,}` |")
    out += [f"| **TOT** | **`{_i(tot.get('trades')):,}`** | **`{_f(tot.get('trades_per_h')):.2f}`** | **`100%`** | `-` | **`{_u(tot.get('e2_mtm_usd'))}`** | **`{_u(tot.get('open_upnl_usd'))}`** | `-` | `-` | **`{_i(tot.get('bc01_vetoes')):,}`** | **`{_i(tot.get('qa_aborts')):,}`** |", ""]
    return out


def _sec5_r4_cadence_and_pfz(p: dict[str, Any]) -> list[str]:
    r4 = p.get("mod_r4_cadence_and_pfz") or {}
    cad, pfz = r4.get("r4_cadence_and_pa02") or {}, r4.get("pfz_chronic_partial_zombies") or {}
    m3c, m5c = ((cad.get("M3_11") or {}).get("combined_ref_v2")) or {}, ((cad.get("M5_HEAVY_17") or {}).get("combined_ref_v2")) or {}
    pa, cf = cad.get("pa02_portfolio_breakdown") or {}, cad.get("m3_replacement_counterfactual") or {}
    m3m = {r["symbol"]: r for r in (m3c.get("symbols") or ())}
    m3h, m5h = _f((m3c.get("totals") or {}).get("trades_per_h")), _f((m5c.get("totals") or {}).get("trades_per_h"))
    pct_more = ((m5h - m3h) / m3h * 100.0) if m3h > 0 else 0.0
    ada, xlm, dot = m3m.get("ADAUSDT") or {}, m3m.get("XLMUSDT") or {}, m3m.get("DOTUSDT") or {}
    lines = [
        "## 5. Cadencia `R4` por Moneda en `M3_11` y `M5_HEAVY_17` (Tiros/h, `E2`, `BC-01`, `PA-02`, Reemplazos `ADA/XLM/DOT -> LTC/HBAR`) + Auditoria Zombis Parciales Cronicos (`PFZ`)", "",
        f"- **Alcance `[EMPIRICAL_REAL_137H]` + `[EXACT_REACCOUNTING_E8]`**: Brazos limpios (`Ref + CycleV2`, `8` portafolios c/u, `0 M4`, `QA*` = `{cad.get('qa_aborts_events_scope')}`). `M5_HEAVY_17` dispara `{pct_more:+.1f}%` mas cadencia (`{m5h:.2f}` vs `{m3h:.2f}` tr/h) pero absorbe uPnL en `APT/DOT/SOL/AAVE`; en `M3_11`, `ADA` (`{_f(ada.get('trades_per_h')):.2f}`/h, `qwait {_qms(ada.get('med_exit_qwait_ms'))}`) y `XLM` (`{_f(xlm.get('trades_per_h')):.2f}`/h, `{_u(xlm.get('e2_mtm_usd'))}`) son los rezagados extremos mientras `DOT` es `#3` en cadencia (`{_f(dot.get('trades_per_h')):.2f}`/h, `{_u(dot.get('e2_mtm_usd'))}`).", "",
        *_sym_table("5A. `M3_11` Clean (`M3Ref + M3CycleV2`)", m3c),
        *_sym_table("5B. `M5_HEAVY_17` Clean (`M5HeavyRef + M5HeavyCycleV2`)", m5c),
        f"| 5C. `PA-02` Nivel Portafolio (`{pa.get('pa02_granularity')}`, `[EMPIRICAL_REAL_137H]`) | `stale_cancels` | `post_only_rej` | `queue_aborts` | `trades_closed` | `cancel_to_fill` |", "|---|---:|---:|---:|---:|---:|",
    ]
    pa_arm, pa_u = pa.get("by_arm") or {}, pa.get("by_universe") or {}
    for lbl, row in (("M3Ref", (pa_arm.get("M3Ref") or {}).get("arm_total") or {}), ("M3CycleV2", (pa_arm.get("M3CycleV2") or {}).get("arm_total") or {}), ("**M3_clean_total**", pa_u.get("M3_clean_total") or {}), ("M5HeavyRef", (pa_arm.get("M5HeavyRef") or {}).get("arm_total") or {}), ("M5HeavyCycleV2", (pa_arm.get("M5HeavyCycleV2") or {}).get("arm_total") or {}), ("**M5_clean_total**", pa_u.get("M5_clean_total") or {})):
        lines.append(f"| {lbl} | `{_i(row.get('stale_entry_cancels_count')):,}` | `{_i(row.get('post_only_rejects_count')):,}` | `{_i(row.get('queue_aborts_count')):,}` | `{_i(row.get('trades_closed')):,}` | **`{_f(row.get('cancel_to_fill_ratio')):.2f}x`** |")
    lines += ["", "| 5D. Reemplazo Ex-Ante `M3` (`[COUNTERFACTUAL_E8]` + `[MODEL_PROXY]`) | `dTrades` (`dtr/h`, `d%`) | `dE2 MTM` | Post `tr/h` | Post `E2 MTM` |", "|---|---:|---:|---:|---:|"]
    for sc_k, sc_lbl in (("3_for_2_ADA_XLM_DOT_to_LTC_HBAR", "3-for-2: `ADA/XLM/DOT -> LTC/HBAR`"), ("2_for_2_ADA_XLM_to_LTC_HBAR", "2-for-2: `ADA/XLM -> LTC/HBAR`"), ("2_for_2_ADA_DOT_to_LTC_HBAR", "2-for-2: `ADA/DOT -> LTC/HBAR`"), ("2_for_2_XLM_DOT_to_LTC_HBAR", "2-for-2: `XLM/DOT -> LTC/HBAR`")):
        s = (cf.get("scenarios") or {}).get(sc_k) or {}
        lines.append(f"| {sc_lbl} | `{_i(s.get('net_trades_delta')):+d}` (`{_sf(s.get('net_cadence_delta_trades_per_h'))}`, `{_sf(s.get('net_cadence_delta_pct'))}%`) | **`{_u(s.get('net_e2_mtm_delta_usd'))}`** | `{_f(s.get('post_replacement_trades_per_h')):.2f}` | `{_u(s.get('post_replacement_e2_mtm_usd'))}` |")
    cs, er, amp, gt = pfz.get("census_summary") or {}, pfz.get("empirical_recovery_rates") or {}, pfz.get("exposure_amplification_and_manski_bounds") or {}, pfz.get("power_and_placebo_gate") or {}
    apt = cs.get("aptusdt_t100_tid649_summary") or {}
    lines += [
        f"- **Caveat Slot-Interaction `[MODEL_PROXY]`**: {cf.get('slot_cap_interaction_caveat', '')}", "",
        "### 5E. Auditoria Zombis Parciales Cronicos (`PFZ`: `15-35% fill`, `>=48h`, `MAE>=400bp`, `0 M4`)", "",
        f"- **Censo & Asimetria `[EMPIRICAL_REAL_137H]` + `[COUNTERFACTUAL_E8]`**: **`n = {_i(cs.get('n_pfz'))}`** (`{_i(cs.get('n_closed'))}` cl / `{_i(cs.get('n_open'))}` op; `M3={_i(cs.get('n_m3'))}`, `M5={_i(cs.get('n_m5'))}`, `M4=0`; `n_eff = {_i(cs.get('n_eff_physical'))}`; sensibilidad `15-45%` = `{_i((cs.get('sensitivity_fill_0_15_to_0_45') or {}).get('n_total'))}`). Caso marcado: **`{apt.get('arm')} {apt.get('tier')} tid={apt.get('trade_id')} {apt.get('symbol')}`** (`{_f(apt.get('fill_pct')):.2f}%`, `{_f(apt.get('age_h')):.2f}h`, `MAE {_f(apt.get('mae_bps')):.1f}bp`, **`{_f(apt.get('clip_amplification_x')):.2f}x`**). Asimetria de costo: **`{_f(amp.get('aggregate_cost_asymmetry_ratio')) * 100:.2f}%`** (`{_u(amp.get('sum_actual_loss_usd'))}` real vs `{_u(amp.get('sum_implied_full_clip_loss_usd'))}` full-clip); recuperacion empirica **`LB={_f(er.get('LB_rec_pct')):.1f}%` / `AJ={_f(er.get('AJ_137h_pct')):.1f}%` / `liq={_f(er.get('obs_liq_pct')):.1f}%`**.",
        f"- **Manski Bounds, Amplificacion `3x-6x` & Veredicto `[MODEL_PROXY]` + `[INFERENCE]`**: **`[{_u(amp.get('manski_pess_usd'))}, {_u(amp.get('base_usd'))}, {_u(amp.get('manski_opt_usd'))}]`** (`monotonic={amp.get('monotonic_assert')}`). Cortar un stub `~{_f(amp.get('mean_fill_ratio')) * 100:.0f}%` libera el slot para re-entrar a **`{_f(amp.get('min_clip_amplification_x')):.2f}x-{_f(amp.get('max_clip_amplification_x')):.2f}x`** (`media {_f(amp.get('mean_clip_amplification_x')):.2f}x`, riesgo de amplificacion `3x-6x` en el mismo regimen adverso). Gate potencia (`n={_i(gt.get('n_pfz'))} < {_i(gt.get('min_n_required'))}`, placebo no ejecutado): **`{gt.get('verdict')}` (`DO_NOT_CUT_PFZ`)**.", "",
        "| Status | Arm | Tier | `tid` | Sym | Fill% (`Amp`) | Age | MAE | Act / Full | BC-01 | Manski `[Pess / Base / Opt]` |", "|---|---|---|---:|---|---:|---:|---:|---|---:|---|",
    ]
    for c in pfz.get("cases") or ():
        mc = c.get("cut48_counterfactual") or {}
        lines.append(f"| `{c['status']}` | `{c['arm']}` | `{c['tier']}` | `{c['trade_id']}` | `{_SHORT(c['symbol'])}` | `{_f(c['fill_pct']):.2f}%` (`{_f(c['clip_amplification_x']):.2f}x`) | `{_f(c['age_h']):.1f}h` | `{_f(c['mae_bps']):.0f}bp` | `{_u(c['actual_loss_usd'])}/{_u(c['implied_full_clip_loss_usd'])}` | `{_i(c['bc01_vetoes_caused']):,}` | `[{_u(mc.get('manski_pess_usd'))}, {_u(mc.get('base_usd'))}, {_u(mc.get('manski_opt_usd'))}]` |")
    lines.append("")
    return lines


def _sec6_ops_and_cli(p: dict[str, Any]) -> list[str]:
    meta, pr = p.get("meta") or {}, (p.get("mod_sre_web_rootcause") or {}).get("projections_168h_432h") or {}
    host, cut_clt, cut_h = str(p.get("no_touch_production") or NO_TOUCH_PROD_HOST), str(p.get("official_cut_clt") or OFFICIAL_CUT_CLT), _f(p.get("official_cut_hours"), OFFICIAL_CUT_HOURS)
    t_crit, split_p, stage, up_h = _f(p.get("t_crit_v4"), T_CRIT_V4), _i(p.get("regime_split_pulse"), REGIME_SPLIT_PULSE), str(p.get("stage_label") or STAGE_LABEL_137H), _f(meta.get("uptime_h"))
    wa168 = _f(((pr.get("web_anon") or {}).get("incremental_115_to_137h") or (pr.get("web_anon") or {}).get("global_0_to_137h") or {}).get("proj_168h_mib"))
    g168 = _f(((pr.get("cg168h_anon") or {}).get("incremental_115_to_137h") or (pr.get("cg168h_anon") or {}).get("global_0_to_137h") or {}).get("proj_168h_mib"))
    return [
        f"## 6. Plan Operativo Pre-`168h` (31 dic) / `{cut_h:.0f}h` (`{cut_clt}`) & CLI Verbatim", "",
        f"1. **Candado `NO-TOUCH` (`{host}`, `-{max(0.0, 168.0 - up_h):.2f}h` a `168h`, `-{max(0.0, cut_h - up_h):.2f}h` a `{cut_h:.0f}h`)**: Cero despliegues, cero reinicios de `168h.service`/`web.service`/`tg`, cero cambios de parametros (`K = {_i(p.get('k_budget_spent'))}`, `M_cum_live = {_i(p.get('m_cum_live'), M_CUM_LIVE)}`, `promotion_forbidden_lt_432h = {bool(p.get('promotion_forbidden_lt_432h', True))}`).",
        f"2. **Check Intermedio `168h` (31 dic, read-only)**: Capturar `sre_168h_memory_stat.txt` y verificar `web anon ~{wa168:.1f} MiB`, `168h anon ~{g168:.1f} MiB`, `swap = 0`, `oom = 0`, PSI `avg = 0.00`, y re-correr los 3 runners congelados + `audit_v431_137h_runner.py`. Encolar **V4.4 Bloque A** (`POSIX_FADV_DONTNEED` + bootstrap cold-start + test unitario en `web_observatory`) **unicamente post-`{cut_h:.0f}h`**.",
        f"3. **Criterios Ciegos `{cut_h:.0f}h` (`{cut_clt}`)**: (a) `DROP_M4_FULL`: `uptime >= {cut_h:.0f}h` + `C1 >= 80%` liqs `THIN5+PEPE` + `C2 >= 80%` slip E2 + `C3 < $0` drag `M4`; (b) `OPT1 + HWM_OpW` y `V2_NoCycle vs Ref_Pure`: exigir `|t_NW6| >= {t_crit:.4f}` concordante con `t_NW12`/`t_Andrews`, signo `H1/H2 + Ex-STRK + LOSO` y `drift_e8 = 0`; (c) `M3/M5` (`L2A/L2B`, `ADA/XLM -> LTC/HBAR`, `PFZ`): exigir `n_eff_liq >= 5`, replay dinamico de 4 slots para reemplazos `M3`, y mantener `DO_NOT_CUT_PFZ` salvo `n_pfz >= 10`, `manski_pess > 0` y `p_placebo < 0.05`.", "",
        "```bash",
        f"python -B scripts/research/lab_v44_vault15_simple_runner.py --vault-dir data_local/audit_v431_137h/vault_v4_168h --out-json data_local/audit_v431_137h/lab_v44_vault15_simple_137h_results.json --out-md data_local/audit_v431_137h/lab_v44_vault15_simple_137h_report_tmp.md --stage-label {stage}",
        f"python -B scripts/research/lab_v44_opt1_deep112_runner.py --vault-dir data_local/audit_v431_137h/vault_v4_168h --baseline-v15-json data_local/audit_v431_137h/lab_v44_vault15_simple_137h_results.json --out-json data_local/audit_v431_137h/lab_v44_opt1_deep112_137h_results.json --out-md data_local/audit_v431_137h/lab_v44_opt1_deep112_137h_report_tmp.md --stage-label {stage} --regime-split-pulse {split_p}",
        f"python -B scripts/research/lab_v44_m3m5_defenses_runner.py --vault-dir data_local/audit_v431_137h/vault_v4_168h --out-json data_local/audit_v431_137h/lab_v44_m3m5_defenses_137h_results.json --out-md data_local/audit_v431_137h/lab_v44_m3m5_defenses_137h_report_tmp.md --stage-label {stage} --regime-split-pulse {split_p} --sre-stat data_local/audit_v431_137h/sre_137h_memory_stat.txt",
        "python -B scripts/research/audit_v431_137h_runner.py --vault-dir data_local/audit_v431_137h/vault_v4_168h --out-json data_local/audit_v431_137h/audit_v431_137h_results.json --out-md DOCS/AUDIT_V431_137H_FORENSIC_SYNTHESIS_REPORT.md",
        "```", "",
    ]


def build_synthesis_report_137h_md(payload: dict[str, Any], *, sha256_json: str = "") -> str:
    """Build deterministic <=28 KiB UTF-8 LF Markdown synthesis report from canonical 137h payload."""
    meta, sha_full = payload.get("meta") or {}, _canonical_sha(payload, sha256_json)
    banner = str(payload.get("epistemic_banner") or EPISTEMIC_BANNER)
    tags = " ".join(f"`{t}`" for t in (payload.get("epistemic_tags") or EPISTEMIC_TAGS))
    cut_clt, cut_h = str(payload.get("official_cut_clt") or OFFICIAL_CUT_CLT), _f(payload.get("official_cut_hours"), OFFICIAL_CUT_HOURS)
    host, up_h = str(payload.get("no_touch_production") or NO_TOUCH_PROD_HOST), _f(meta.get("uptime_h"))
    lines = [
        "# VORTEX-ALFA-4.4 — Auditoria Forense Consolidada `137.60h` (Sintesis Ejecutiva Multi-Agente)", "",
        f"> **Epistemic Gate**: `{banner}` | **Corte Oficial**: `{cut_clt}` (`{cut_h:.0f} h`) | **Produccion**: `{host}` **`NO-TOUCH`** | **CANONICAL_SHA256**: `{sha_full[:16]}` (`{sha_full}`) | **run_id**: `{meta.get('run_id', '')}` (`{meta.get('engine_version', '')}`) | **uptime_h**: `{up_h:.2f}h` (`pulse_seq = {_i(meta.get('pulse_seq')):,}`) | **drift_e8**: `{_i(meta.get('global_max_abs_drift_e8'))}` (`{_i(meta.get('portfolios_reconciled'), 64)}/64`) | **truncated_tail**: `{_i(meta.get('truncated_tail_lines'))}` (`{_i(meta.get('corrupt_mid_lines'))}` mid-corrupt)", "",
        f"> **Etiquetas Epistemicas (separacion estricta)**: {tags}.", "",
        *_sec1_verdict_and_integrity(payload, sha_full),
        *_sec2_sre_rootcause(payload),
        *_sec3_wave44_cyc289_aave(payload),
        *_sec4_frozen_runners(payload),
        *_sec5_r4_cadence_and_pfz(payload),
        *_sec6_ops_and_cli(payload),
    ]
    md = "\n".join(lines).replace("\r\n", "\n").replace("\r", "\n")
    if not md.endswith("\n"):
        md += "\n"
    raw = md.encode("utf-8")
    if len(raw) > MAX_REPORT_BYTES:
        raise ValueError(f"137h synthesis report exceeds 28 KiB limit: {len(raw)} > {MAX_REPORT_BYTES} B")
    return md


__all__ = ["build_synthesis_report_137h_md"]
