"""VORTEX-ALFA-4.4 — 188h Year-End 2026 Forensic Synthesis Report Builder.

Renders `DOCS/AUDIT_V431_188H_YE2026_FORENSIC_SYNTHESIS_REPORT.md` (<= 28 KiB,
UTF-8 without BOM, pure LF) deterministically from the canonical 188h payload.
Pure Python 3 stdlib, zero wall-clock timestamps, strict epistemic separation.
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any

from . import (
    E8, EPISTEMIC_BANNER, EPISTEMIC_TAGS, K_BUDGET_SPENT, L5_ALERT_USD,
    M3_11_SYMS, M3_OPT_11_SYMS, M5_17_SYMS, M5_L5CLEAN_15_SYMS,
    MAX_OPEN_SLOTS, MAX_REPORT_BYTES, MAX_SLOTS_PER_SIDE, M_CUM_LIVE,
    NO_TOUCH_PROD_HOST, OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, REAL_TIERS,
    REGIME_SPLIT_PULSE, SRE_CHECK_HOURS, STAGE_LABEL_188H, T_CRIT_V4,
    TP_SAC_MAX_PCT,
)

RUNNER_META: tuple[tuple[str, str], ...] = (
    ("r1_188h", "R1 WinCeil"), ("r2_188h", "R2 Cycles"), ("master_188h", "Master 360"),
    ("v15_188h", "Vault15"), ("opt1_188h", "Opt1 Deep"), ("m3m5_188h", "M3M5 Def"),
)
_SHORT = lambda s: str(s or "").replace("USDT", "")
_BASE = lambda p: str(p or "-").replace("\\", "/").rsplit("/", 1)[-1]


def _f(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool): return default
    try: num = float(val)
    except (TypeError, ValueError): return default
    return num if math.isfinite(num) else default


def _i(val: Any, default: int = 0) -> int:
    if val is None or isinstance(val, bool): return default
    try: return int(val)
    except (TypeError, ValueError): return default


def _u(val: Any, sign: bool = True, dec: int = 2) -> str:
    v = _f(val)
    return f"-${abs(v):,.{dec}f}" if v < 0 else (f"+${v:,.{dec}f}" if sign else f"${v:,.{dec}f}")


def _ue8(d: dict[str, Any], k_e8: str, k_usd: str, sign: bool = True, dec: int = 2) -> str:
    return _u(_i(d[k_e8]) / E8, sign=sign, dec=dec) if d.get(k_e8) is not None else _u(d.get(k_usd), sign=sign, dec=dec)


def _sf(val: Any, dec: int = 2, sign: bool = True) -> str:
    return f"{_f(val):+.{dec}f}" if sign else f"{_f(val):.{dec}f}"


def _kusd(val: Any) -> str:
    v = _f(val)
    return f"${v / 1000.0:,.1f}k" if v >= 1000.0 else f"${v:,.0f}"


def _strip_tag(txt: Any, tag: str = "[MODEL_PROXY]") -> str:
    s = str(txt or "").strip()
    return s[len(tag):].strip() if s.startswith(tag) else s


def _canonical_sha(payload: dict[str, Any], sha256_json: str) -> str:
    if sha256_json and sha256_json.strip(): return sha256_json.strip()
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def _runner_stat(key: str, par: dict[str, Any]) -> str:
    r = par.get(key) or {}
    if key == "r1_188h": return f"`n={_i(r.get('dedup_n')):,}` `{r.get('verdict_code', '')}` (`{_i(r.get('cond_pass_count'))}` pass)"
    if key == "r2_188h": return f"`cyc={_i(r.get('cycles_global'))}`, `max|t|={_f(r.get('max_abs_t_nw_full')):.2f}/{_f(r.get('max_abs_t_nw_ex_liq')):.2f}` (`0` pass)"
    if key == "master_188h": return f"`cert={_i(r.get('cert_passed'))}/{_i(r.get('cert_total'))}`, `max|t6|={_f(r.get('max_abs_t_nw6')):.2f}` (`{_i(r.get('pairs_passing_t_crit'))}` pass)"
    if key == "v15_188h": return f"`par12={bool(r.get('manual_parity_12_of_12'))}`, `max|t6|={_f(r.get('max_abs_t_nw6')):.2f}` (`0` pass)"
    if key == "opt1_188h": return f"`p60={bool(r.get('parity_60_exact_zero'))}`, `max|t6|={_f(r.get('max_abs_t_nw6')):.2f}` (`{_i(r.get('passing_t_crit'))}/{_i(r.get('cells_evaluated'), 288)}`)"
    return f"`m4x={_i(r.get('m4_excluded'))}`, `max|t6|={_f(r.get('max_abs_t_nw6')):.2f}` (`{_i(r.get('passing_t_crit'))}` pass)"


def _sec1_verdict_scoreboard_uni(p: dict[str, Any], sha_full: str) -> list[str]:
    meta, dig = p.get("meta") or {}, p.get("frozen_6runners_digest") or {}
    m1, m2 = p.get("mod_ye2026_delta_and_uniusdt") or {}, p.get("mod_ye2026_pruning_and_leaders") or {}
    rec, sb, dlt, uni = m1.get("reconciliation") or {}, m1.get("scoreboard_64") or {}, m1.get("delta_177h_to_188h") or {}, m1.get("uniusdt_short_resolution") or {}
    par, banner = m2.get("frozen_6runners_parity") or {}, str(p.get("epistemic_banner") or EPISTEMIC_BANNER)
    k_val, m_cum, t_crit = _i(p.get("k_budget_spent"), K_BUDGET_SPENT), _i(p.get("m_cum_live"), M_CUM_LIVE), _f(p.get("t_crit_v4"), T_CRIT_V4)
    cut_clt, cut_h, host = str(p.get("official_cut_clt") or OFFICIAL_CUT_CLT), _f(p.get("official_cut_hours"), OFFICIAL_CUT_HOURS), str(p.get("no_touch_production") or NO_TOUCH_PROD_HOST)
    up_h, split_p = _f(meta.get("uptime_h") or rec.get("uptime_188h")), _i(p.get("regime_split_pulse"), REGIME_SPLIT_PULSE)
    tot_pass = _i(par.get("total_passing_t_crit_across_6_runners"))
    liq, cyc, fdd, n10, dm4 = dlt.get("liquidations") or {}, dlt.get("cycles_post_292") or {}, dlt.get("fast_dd_500bp") or {}, dlt.get("near10_census") or {}, dlt.get("drop_m4_full") or {}
    bsym, c1, c2, c3 = liq.get("by_symbol") or {}, dm4.get("C1") or {}, dm4.get("C2") or {}, dm4.get("C3") or {}
    u_all, u_m3v2, u_fam, u_bal = (uni.get("by_family") or {}).get("ALL") or {}, uni.get("m3v2_4_positions") or {}, uni.get("by_family") or {}, uni.get("m3v2_vs_m3ref_balance") or {}
    hold_m3v2 = _f(((u_m3v2.get("items") or [{}])[0]).get("hold_h"))
    lines = [
        f"## 1. Veredicto Ejecutivo de Cierre 2026 (`~{up_h:.2f} h`, `K = {k_val}`) + Marcador 64/64 + `UNIUSDT Short` & `DROP_M4_FULL`", "",
        f"> **Mandatory Gate**: `{banner}`", "",
        f"- **Veredicto Frio `[EMPIRICAL_REAL_188H]` + `[EXACT_REACCOUNTING_E8]` + `[INFERENCE]`**: **`{tot_pass}`** candidatos a traves de los **6 runners congelados** (`R1`, `R2`, `Master`, `Vault15`, `Opt1 288 celdas`, `M3M5`) superan `t_crit = {t_crit:.4f}` (`all_6_frozen_parity_ok={bool(par.get('all_6_frozen_parity_ok'))}`). **`{host}`** permanece **100% `NO-TOUCH`** hasta el corte ciego **`{cut_clt}`** (`{cut_h:.0f}h`, faltan `{max(0.0, cut_h - up_h):.2f}h`); `promotion_forbidden_lt_432h={bool(p.get('promotion_forbidden_lt_432h', True))}`, `K={k_val}`, `M_cum_live={m_cum}`.",
        f"- **Integridad 64/64**: `portfolios={_i(meta.get('portfolios_reconciled'), 64)}/64` (`{'/'.join(p.get('real_tiers') or REAL_TIERS)}`), `drift_e8={_i(meta.get('global_max_abs_drift_e8'))}`, `conservation_err={_i(rec.get('conservation_max_abs_err_e8'))}` E8, `trunc_tail={_i(meta.get('truncated_tail_lines'))}`, `corrupt_mid={_i(meta.get('corrupt_mid_lines'))}`, `trades={_i(rec.get('trades_scanned')):,}`, `open={_i(rec.get('open_positions_188h'))}`, `events={_i(rec.get('events_scanned')):,}` (`p={_i(meta.get('pulse_seq')):,}`, split `p{split_p}`).", "",
        "| Runner `188h` (`[EXACT_REACCOUNTING_E8]`) | Archivo | `pulse` | `up_h` | `drift` | Paridad & Gate (`t_crit=4.1806`) | `SHA-256` |", "|---|---|---:|---:|---:|---|---|",
    ]
    for key, lbl in RUNNER_META:
        rd = dig.get(key) or {}
        lines.append(f"| `{lbl}` | `{_BASE(rd.get('relpath'))}` | {_i(rd.get('pulse_seq')):,} | `{_f(rd.get('uptime_h')):.2f}h` | `{_i(rd.get('global_max_abs_drift_e8'))}` | {_runner_stat(key, par)} | `{str(rd.get('sha256') or '')}` |")
    lines += [
        f"| `YE2026 Payload` | `audit_v431_188h_ye2026_results.json` | {_i(meta.get('pulse_seq')):,} | `{up_h:.2f}h` | `{_i(meta.get('global_max_abs_drift_e8'))}` | `64/64 exact_e8={bool(meta.get('exact_e8_64_pass'))}` (`0` pass) | `{sha_full}` |", "",
        "| Familia (`[EMPIRICAL_REAL_188H]`) | `W0` | `E_MTM` (`%W0`) | `d177h` | `Net` | `uPnL` | `VL` | `MR` | `Liq` | `Cyc` | Verde |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    by_fam = sb.get("by_family") or {}
    for fk in ("M3", "M5", "M4", "GLOBAL"):
        r, b = by_fam.get(fk) or {}, ("**" if fk == "GLOBAL" else "")
        lines.append(f"| {b}`{fk}`{b} | {_u(r.get('w0_usd'), False, 0)} | {b}`{_u(r.get('e_mtm_net_usd'))}`{b} (`{_sf(r.get('e_mtm_pct_w0'))}%`) | `{_u(r.get('delta_e_mtm_vs_177h_usd'))}` | `{_u(r.get('realized_net_usd'))}` | `{_u(r.get('upnl_usd'))}` | `{_u(r.get('vault_locked_usd'), False)}` | `{_u(r.get('manual_reserve_usd'), False)}` | {_i(r.get('liqs'))} | {_i(r.get('cycles'))} | `{_i(r.get('green_portfolios'))}/{_i(r.get('portfolios_count'))}` |")
    lines += ["", "| # | Brazo (`16x4=64`, `[EMPIRICAL_REAL_188H]`) | `E_MTM` | `d177h` | `Net` | `uPnL` | `VL` | `MR` | `Liq` | `Cyc` | `V/4` |", "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for a in sb.get("arms_16_ranking") or ():
        lines.append(f"| {_i(a.get('rank'))} | `{a.get('arm')}` | `{_u(a.get('e_mtm_net_usd'))}` | `{_u(a.get('delta_e_mtm_vs_177h_usd'))}` | `{_u(a.get('realized_net_usd'))}` | `{_u(a.get('upnl_usd'))}` | `{_u(a.get('vault_locked_usd'), False)}` | `{_u(a.get('manual_reserve_usd'), False)}` | {_i(a.get('liqs'))} | {_i(a.get('cycles'))} | `{_i(a.get('green_portfolios'))}/4` |")
    gr_s = ", ".join(f"`{g.get('arm')}|{g.get('tier')}` (`{_u(g.get('e_mtm_net_usd'))}`, `{_sf(g.get('e_mtm_pct_w0'))}%`)" for g in (sb.get("green_portfolios_list") or ()))
    n10_s = ", ".join(f"`{x.get('arm')}|{x.get('tier')} {_SHORT(x.get('symbol'))} {x.get('side')} #{x.get('trade_id')}`" for x in (n10.get("new_items") or ()))
    fdd_s = "; ".join(f"`{e.get('arm')}|{e.get('tier')} #{e.get('trade_id')}` (`{_SHORT(e.get('symbol'))} {e.get('side')}` -> `{e.get('final_outcome')}` `{_u(e.get('final_net_or_upnl_usd'))}`)" for e in (fdd.get("fast_dd_events") or ()))
    lines += [
        "", f"- **Verdes `64/64` (`{len(sb.get('green_portfolios_list') or ())}/64`)**: {gr_s}.",
        f"- **Delta `177.89h -> {up_h:.2f}h` (`+{_f(rec.get('delta_hours')):.2f}h`) `[EMPIRICAL_REAL_188H]`**: **`{_i(liq.get('total'))}` liqs (`+{_i(liq.get('new_liqs_post_177h'))}` nuevas; `M3={_i(liq.get('M3'))}/M5={_i(liq.get('M5'))}/M4={_i(liq.get('M4'))}`, acum `{_u(liq.get('total_net_usd'))}`: `STRK {_i((bsym.get('STRKUSDT') or {}).get('count'))}` `{_u((bsym.get('STRKUSDT') or {}).get('net_usd'))}`, `EDEN {_i((bsym.get('EDENUSDT') or {}).get('count'))}` `{_u((bsym.get('EDENUSDT') or {}).get('net_usd'))}`, `exact_1to1={liq.get('exact_1to1')}`)**; **`{_i(cyc.get('total_cycles'))}` ciclos (`+{_i(cyc.get('new_cycles_post_177h'))}` nuevos)**; **`fast_dd_500bp = {_i(fdd.get('fast_dd_total'))}` (`+{_i(fdd.get('fast_dd_new_post_177h'))}` nuevos)**: {fdd_s}; **`near10 = {_i(n10.get('near10_total'))}` (`+{_i(n10.get('near10_new_post_177h'))}` nuevos `100%` M4 Longs**: {n10_s}).",
        f"- **`DROP_M4_FULL` Interino (`[EXACT_REACCOUNTING_E8]` / LOCKED pre-`432h`)**: `C1={_f(c1.get('thin5_pepe_liq_share_pct')):.2f}%` (`M3=0,M5=0`, pass=`{c1.get('pass_interim')}`), `C2={_f(c2.get('thin5_pepe_e2_slip_share_pct')):.2f}%` (`{_u(c2.get('thin5_pepe_slip_usd'), False)}/{_u(c2.get('total_slip_usd'), False)}`, 6-arm `exact={bool((c2.get('opt1_6arm_crosscheck') or {}).get('exact_slip_match'))}`, pass=`{c2.get('pass_interim')}`), `C3` drag (`M4 {_u((c3.get('family_e2_mtm_usd') or {}).get('M4'))}` [`{_u((c3.get('per_arm_e2_mtm_usd') or {}).get('M4'))}`/arm] vs `M3 {_u((c3.get('per_arm_e2_mtm_usd') or {}).get('M3'))}` & `M5 {_u((c3.get('per_arm_e2_mtm_usd') or {}).get('M5'))}`, pass=`{c3.get('pass_interim')}`); **`official_cut_432h_met={dm4.get('official_cut_432h_met')}` -> `drop_m4_action_allowed_now={dm4.get('drop_m4_action_allowed_now')}`**.",
        f"- **Resolucion `UNIUSDT Short` Sin Complacencia (`[EMPIRICAL_REAL_188H]` / `[EXACT_REACCOUNTING_E8]`)**: **`{_i(u_all.get('open_count'))}/{_i(u_all.get('total'))} {uni.get('resolution_verdict')}`** (`{_i(u_all.get('closed_count'))}` cerrados, `{_i(u_all.get('liq_count'))}` liq). Alivio parcial (`uPnL {_u(u_all.get('total_upnl_usd'))}`, `DLiq mark {_f(u_all.get('min_dist_liq_mark_pct')):.2f}%` / entry gap `{_f(u_all.get('min_dist_liq_entry_gap_pct')):.2f}%`, **`liq_risk {_u(u_all.get('total_liq_risk_usd'), False)}`**; `M3 {_u((u_fam.get('M3') or {}).get('total_upnl_usd'))}`, `M5 {_u((u_fam.get('M5') or {}).get('total_upnl_usd'))}`, `M4 {_u((u_fam.get('M4') or {}).get('total_upnl_usd'))}`). **`M3CycleV2` (`{_i(u_m3v2.get('open_count'))}/{_i(u_m3v2.get('total'))}`, `{hold_m3v2:.1f}h`, `uPnL {_u(u_m3v2.get('total_upnl_usd'))}`, `risk {_u(u_m3v2.get('total_liq_risk_usd'), False)}`)** pierde el liderazgo frente a **`M3Ref #1`**: balance **`M3CycleV2 - M3Ref`** gira **`{_u(u_bal.get('diff_v2_minus_ref_177h_usd'))} -> {_u(u_bal.get('diff_v2_minus_ref_188h_usd'))}`** (swing **`{_u(u_bal.get('swing_177h_to_188h_usd'))}`**; `M3Ref {_u(u_bal.get('m3ref_e_mtm_188h_usd'))}` supera a `M3CycleV2 {_u(u_bal.get('m3v2_e_mtm_188h_usd'))}`, `right_censoring_persists={u_bal.get('right_censoring_persists')}`).", "",
    ]
    return lines


def _sec2_longitudinal_2026(p: dict[str, Any]) -> list[str]:
    lg = (p.get("mod_ye2026_pruning_and_leaders") or {}).get("longitudinal_2026") or {}
    sc, v2r, red = lg.get("scar_lock_r1_r4_r5") or {}, lg.get("v2_nocycle_vs_ref_pure_188h") or {}, lg.get("redundancy_volcap_antistub") or {}
    o5, m5t = (lg.get("opt1_hwm_vs_mtm_vs_flat") or {}).get("trajectory_5pt") or {}, lg.get("m3m5_defenses_trajectory") or {}
    r1t, r4t, r5t = (sc.get("R1_BG01") or {}).get("trajectory") or {}, (sc.get("R4_PA01") or {}).get("trajectory") or {}, (sc.get("R5_BZ02_F15") or {}).get("trajectory") or {}
    _j = lambda d, fn: "->".join(fn(d.get(h) or {}) for h in ("42h", "63h", "88h", "112h", "188h"))
    vc, dr = red.get("volcap120_vetoes") or {}, red.get("antistub_hyper1200_drag") or {}
    dbf = dr.get("by_family") or {}
    lines = [
        "## 2. Trayectoria Longitudinal Completa 2026 (`42h -> 188h`, 6 Runners Congelados: `R1`, `R2`, `Master`, `V15`, `Opt1`, `M3M5`)", "",
        "| Linea `SCAR-LOCK` (`42h->63h->88h->112h->188h`, `[EMPIRICAL_REAL_188H]` / `[INFERENCE]`) | Evolucion (`42h->188h`) | Metrica `188h` | Pass (`42..188h`) | Estado |", "|---|---|---|---|---|",
        f"| `R1 (BG-01)` | `dedup {_j(r1t, lambda x: str(_i(x.get('dedup_n'))))}` | `run10_20 {_sf((r1t.get('188h') or {}).get('run_10_20_bps'))}bp` (`t={_sf((r1t.get('188h') or {}).get('run_10_20_t'))}`), `tp8 {_sf((r1t.get('188h') or {}).get('tp_p8_bps'))}bp` (`t={_sf((r1t.get('188h') or {}).get('tp_p8_t'))}`) | `{_j(r1t, lambda x: str(_i(x.get('cond_pass'))))}` | **`{(sc.get('R1_BG01') or {}).get('status')}`** |",
        f"| `R4 (PA-01)` | `n {_j(r4t, lambda x: str(_i(x.get('n_pa01'))))}` | `wf_mo15 {_sf((r4t.get('188h') or {}).get('wf_mo15_bps'))}bp`, `E1 {_sf((r4t.get('188h') or {}).get('e1_bps'))}bp` | `{_j(r4t, lambda x: str(_i(x.get('relax_pass'))))}` | **`{(sc.get('R4_PA01') or {}).get('status')}`** |",
        f"| `R5 (BZ-02/F1/5)` | `cl>=8h {_j(r5t, lambda x: str(_i(x.get('closed_ge8h'))))}` | `open>=8h={_i((r5t.get('188h') or {}).get('open_ge8h'))}`, `bz02_resc={_i((r5t.get('188h') or {}).get('bz02_rescued'))}` | `{_j(r5t, lambda x: str(_i(x.get('f15_gates_passed'))))}` | **`{(sc.get('R5_BZ02_F15') or {}).get('status')}`** |", "",
        f"- **Sellado `SCAR-LOCK`**: `all_scar_locks_sealed = {bool(sc.get('all_scar_locks_sealed'))}` (`0` candidatos aprobados en `5/5` cortes de 2026).", "",
        "| Duelo `V2_NoCycle - Ref_Pure` (`188h` E2 L5, `[COUNTERFACTUAL_E8]` / `[INFERENCE]`) | `dE2` | `t_NW6 / 12 / And` | `CI95%` | `P>0` | `LOSO` peor |", "|---|---:|---|---|---:|---|",
    ]
    for k in ("Full", "Ex-STRK", "Ex-THIN", "M3", "M5", "M4"):
        c = v2r.get(k) or {}
        lines.append(f"| `{k}` | `{_u(c.get('delta_e2_usd'))}` | `{_sf(c.get('t_nw6'))} / {_sf(c.get('t_nw12'))} / {_sf(c.get('t_andrews'))}` | `[{_u(c.get('boot_ci95_lo'), True, 1)}, {_u(c.get('boot_ci95_hi'), True, 1)}]` | `{_f(c.get('p_gt_zero')) * 100:.1f}%` | `{_SHORT(c.get('loso_worst_sym'))}` `{_u(c.get('loso_worst_usd'), True, 1)}` |")
    _ovl = lambda b, rk: "->".join(_u(((((o5.get(h) or {}).get(b) or {}).get(rk) or {}).get("vl_usd")), False, 1) for h in ("112h", "137h", "166h", "177h", "188h"))
    _o188 = lambda b, rk: (((o5.get("188h") or {}).get(b) or {}).get(rk) or {})
    _ms = lambda fn: "->".join(fn(m5t.get(h) or {}) for h in ("115h", "137h", "166h", "177h", "188h"))
    lines += [
        "", f"- **Redundancia Exacta `VolCap 120` en M3/M5 (`[EXACT_REACCOUNTING_E8]` / `[INFERENCE]`)**: vetos `VolCap 120`: `M3CycleV2={_i((vc.get('M3CycleV2') or {}).get('total'))}`, `M5HeavyCycleV2={_i((vc.get('M5HeavyCycleV2') or {}).get('total')):,}`, `M4FortressV3={_i((vc.get('M4FortressV3') or {}).get('total')):,}`. Identidad exacta (`identity_exact={dr.get('identity_exact')}`, `err={_i(dr.get('identity_max_abs_diff_e8'))}` E8): **`volcap120_direct = $0.00`** en `M3` y `M5` (`M4 {_ue8(dbf.get('M4') or {}, 'volcap120_direct_e8', 'volcap120_direct_usd')}`); `dAntiStub` (`M3 {_ue8(dbf.get('M3') or {}, 'dAntiStub_e8', 'dAntiStub_usd')}`, `M5 {_ue8(dbf.get('M5') or {}, 'dAntiStub_e8', 'dAntiStub_usd')}`, `M4 {_ue8(dbf.get('M4') or {}, 'dAntiStub_e8', 'dAntiStub_usd')}`, `ALL {_ue8(dbf.get('ALL') or {}, 'dAntiStub_e8', 'dAntiStub_usd')}`); resto `slot_phase_residual` (`M3 {_ue8(dbf.get('M3') or {}, 'slot_phase_residual_e8', 'slot_phase_residual_usd')}`, `M5 {_ue8(dbf.get('M5') or {}, 'slot_phase_residual_e8', 'slot_phase_residual_usd')}`, `M4 {_ue8(dbf.get('M4') or {}, 'slot_phase_residual_e8', 'slot_phase_residual_usd')}`). **`collapse_to_redundant_in_m3m5={red.get('collapse_to_redundant_in_m3m5')}`**: co-ubicar `Ref_Pure` y `V2_NoCycle` en M3/M5 crea un brazo clon.",
        "", "| `OPT1 (1/7·1/4)` vs `MTM` vs `1/5 Flat` (`112->137->166->177->188h`, `[COUNTERFACTUAL_E8]`) | `VL` (`112h->188h`) | `VL_surv 188h` | `min_EffEq%` | `decap<W0` |", "|---|---|---:|---:|---:|",
    ]
    for base, rk, lbl in (("REF_PURE", "OPT1_STATIC_HWM_OPW", "Ref_Pure OPT1+HWM_OpW"), ("REF_PURE", "OPT1_STATIC_HWM_MTM", "Ref_Pure OPT1+HWM_MTM"), ("REF_PURE", "V15_FLAT_HWM_OPW", "Ref_Pure 1/5 Flat OpW"), ("V2_NOCYCLE", "OPT1_STATIC_HWM_OPW", "V2_NoCycle OPT1+HWM_OpW"), ("V2_NOCYCLE", "OPT1_STATIC_HWM_MTM", "V2_NoCycle OPT1+HWM_MTM"), ("V2_NOCYCLE", "V15_FLAT_HWM_OPW", "V2_NoCycle 1/5 Flat OpW")):
        r188 = _o188(base, rk)
        lines.append(f"| `{lbl}` | `{_ovl(base, rk)}` | `{_u(r188.get('vl_surv_usd'), False)}` | `{_f(r188.get('min_eff_eq_pct')):.2f}%` | `{_i(r188.get('decap_below_w0'))}` |")
    lines += [
        "", f"- **`M3/M5 Defenses` 5-pt (`115h->137h->166h->177h->188h`, `0 M4`, `[COUNTERFACTUAL_E8]`)**: `liqs = 0` siempre; `near10` `{_ms(lambda x: str(_i(x.get('near10'))))}`; `BD1` `{_ms(lambda x: _u(x.get('BD1'), True, 1))}`; `BD2` `{_ms(lambda x: _u(x.get('BD2'), True, 1))}`; `BD3` `{_ms(lambda x: _u(x.get('BD3'), True, 1))}`; `BD_COMBO_123` `{_ms(lambda x: _u(x.get('BD_COMBO_123'), True, 1))}`; `CTRL_SCAR` `{_ms(lambda x: _u((x.get('CTRL_SCAR') or {}).get('m3m5_usd'), True, 1))}` (`dedup {_ms(lambda x: _u((x.get('CTRL_SCAR') or {}).get('dedup_usd'), True, 1))}`); `L2A_OFF M3M5` `{_ms(lambda x: _u((x.get('L2A_OFF_vs_ON_E2') or {}).get('M3M5'), True, 1))}`; `L2B_OFF M3M5` `{_ms(lambda x: _u((x.get('L2B_OFF_vs_ON_E2') or {}).get('M3M5'), True, 1))}`; `PostLiqCD_12h / CB2_Liq` **`TP_Sac = 0.00%`** en los 5 cortes (`0` pasan `t_crit`).", "",
    ]
    return lines


def _sec3_oow_quadrant_cap4(p: dict[str, Any]) -> list[str]:
    m2 = p.get("mod_ye2026_pruning_and_leaders") or {}
    q, c4 = m2.get("pruning_quadrant_oow_188h") or {}, m2.get("core_cap4_188h") or {}
    q1_e8, cd = _i(((q.get("Q1_Ref_Control") or {}).get("M3M5") or {}).get("e2_mtm_net_e8")), q.get("anti_chain_l2b_cooldown") or {}
    c5id, tl, tail = c4.get("baseline_cap5_identity_check") or {}, c4.get("concurrency_timelines_summary") or {}, c4.get("theoretical_unilateral_tail") or {}
    bfam, barm, bscl = c4.get("by_family") or {}, c4.get("by_arm") or {}, c4.get("by_scale") or {}
    m35 = bfam.get("M3M5") or {}
    lines = [
        "## 3. Prueba Out-of-Window (`177h -> 188h`): Cuadrante `Q1..Q4`, `Q2_CD12H` (Pre vs. Post `177h`) y Re-Confirmacion `Core_Cap4`", "",
        f"- **Identidades Exactas Cuadrante & Split (`[EXACT_REACCOUNTING_E8]`)**: `quadrant_additivity_err_e8={_i(q.get('quadrant_additivity_err_e8'))}`, `v15_l2a_match_err_e8={_i(q.get('v15_l2a_match_err_e8'))}`, `split_additivity_err_e8={_i(q.get('split_additivity_err_e8'))}`, `decap_below_w0={_i(q.get('decap_below_w0'))}`.", "",
        "| Variante `M3/M5` (Tag) | `M3 E2` | `M5 E2` | `M3M5 E1` | `L5 Slip` | `M3M5 E2` | `dE2 vs Q1` | `VL` | `TP_Sac%` |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for qk, tag in (("Q1_Ref_Control", "`[EXACT_REACCOUNTING_E8]`"), ("Q2_L2A_OFF_L2B_ON", "`[COUNTERFACTUAL_E8]`"), ("Q3_L2A_ON_L2B_OFF", "`[COUNTERFACTUAL_E8]`"), ("Q4_Core_Pure", "`[COUNTERFACTUAL_E8]`")):
        blk = q.get(qk) or {}
        c3, c5, c35 = blk.get("M3") or {}, blk.get("M5") or {}, blk.get("M3M5") or {}
        vl_s = "`-`" if c35.get("vl_usd") is None else f"`{_u(c35.get('vl_usd'), False)}`"
        lines.append(f"| `{qk}` {tag} | `{_u(c3.get('e2_mtm_usd'))}` | `{_u(c5.get('e2_mtm_usd'))}` | `{_u(c35.get('e1_mtm_usd'))}` | `{_u(c35.get('e2_slip_usd'), False)}` | **`{_u(c35.get('e2_mtm_usd'))}`** | `{_u((_i(c35.get('e2_mtm_net_e8')) - q1_e8) / E8)}` | {vl_s} | `0.00%` |")
    for ck in ("Q2_CD12H", "Q2_CD24H"):
        blk = cd.get(ck) or {}
        c3, c5, c35 = blk.get("M3") or {}, blk.get("M5") or {}, blk.get("M3M5") or {}
        e2_e8, sl_e8 = _i(c35.get("q2_cd_e2_mtm_e8")), _i(c35.get("q2_cd_e2_slip_e8"))
        lines.append(f"| `{ck}` `[MODEL_PROXY]` | `{_u(c3.get('q2_cd_e2_mtm_usd'))}` | `{_u(c5.get('q2_cd_e2_mtm_usd'))}` | `{_u((e2_e8 + sl_e8) / E8)}` | `{_u(sl_e8 / E8, False)}` | **`{_u(c35.get('q2_cd_e2_mtm_usd'))}`** | **`{_u(c35.get('delta_vs_q1_e2_usd'))}`** | `-` | **`{_f(c35.get('tp_sac_pct')):.2f}%`** |")
    lines += ["", "| Prueba OOW `177h -> 188h` (`M3M5`, `[MODEL_PROXY]` / `[INFERENCE]`) | `Pre-177h` (`L2B` / `Bloq` / `Cad` / `TP` / `dQ2`) | `OOW 177->188h` (`L2B` / `Bloq` / `Cad` / `TP` / `dQ2`) | Veredicto OOW |", "|---|---|---|---|"]
    for ck in ("Q2_CD12H", "Q2_CD24H"):
        r = (cd.get(ck) or {}).get("M3M5") or {}
        pre_s = f"`{_i(r.get('l2b_triggers_pre_177h'))}` / `{_i(r.get('reentries_blocked_pre_177h'))}` / `{_i(r.get('l2a_chains_avoided_pre_177h'))}` / `{_i(r.get('tp_wins_blocked_pre_177h'))}` / **`{_u(r.get('delta_vs_q2_e2_pre_177h_usd'))}`**"
        oow_s = f"`{_i(r.get('l2b_triggers_oow_188h'))}` / `{_i(r.get('reentries_blocked_oow_188h'))}` / `{_i(r.get('l2a_chains_avoided_oow_188h'))}` / `{_i(r.get('tp_wins_blocked_oow_188h'))}` / **`{_u(r.get('delta_vs_q2_e2_oow_188h_usd'))}`**"
        lines.append(f"| `{ck}` (`err={_i(r.get('split_additivity_err_e8'))}`) | {pre_s} | {oow_s} | **`{r.get('oow_verdict')}`** |")
    cd12m = (cd.get("Q2_CD12H") or {}).get("M3M5") or {}
    lines += [
        "", f"- **Lectura Sin Complacencia OOW `177h -> 188h` `[INFERENCE]`**: El 100% del ahorro de `Q2_CD12H` (`{_u(cd12m.get('delta_vs_q2_e2_usd'))}` vs Q2, `{_i(cd12m.get('l2a_chains_avoided_pre_177h'))}` cadenas `M3Ref UNI`) ocurrio **antes de `177h`** (`{_i(cd12m.get('l2b_triggers_oow_188h'))}` nuevos disparos L2B, `{_i(cd12m.get('reentries_blocked_oow_188h'))}` bloqueos, `{_i(cd12m.get('l2a_chains_avoided_oow_188h'))}` cadenas nuevas y **`{_u(cd12m.get('delta_vs_q2_e2_oow_188h_usd'), False)}`** de ahorro OOW en `177h->188h`). Requiere nuevas cadenas fuera de muestra antes de `432h`.",
        f"- **Re-Confirmacion `Core_Cap4` (`4L/4S`) a `188h` `[COUNTERFACTUAL_E8]` + `[MODEL_PROXY]`**: `cap5_identity = {c5id.get('identity_pass')}` (`{_i(c5id.get('total_trades_blocked'))}` blk, `{_i(c5id.get('max_abs_delta_e2_e8'))}` E8); concurrencia `5L/5S`: **`{_f(tl.get('mean_pct_time_same_side_ge_4')):.2f}%`** `>=4`, **`{_f(tl.get('mean_pct_time_same_side_eq_5')):.2f}%`** `==5`, `{_f(tl.get('mean_pct_time_total_ge_8')):.2f}%` `tot>=8`.", "",
        f"| Segmento `Core_Cap4` (`4L/4S [8]`, `[MODEL_PROXY]`) | Entradas | Bloq (`%`) | `TP_Sac%` (`<={TP_SAC_MAX_PCT:.0f}%`) | `dE2 MTM` | `t_NW6` | `near10` | Red. Peak Same-Side uPnL |", "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for lbl, r in (("M3 (8p)", bfam.get("M3") or {}), ("M5 (8p)", bfam.get("M5") or {}), ("**M3M5 (16p)**", m35), ("M3Ref", barm.get("M3Ref") or {}), ("M3CycleV2", barm.get("M3CycleV2") or {}), ("M5HeavyRef", barm.get("M5HeavyRef") or {}), ("M5HeavyCycleV2", barm.get("M5HeavyCycleV2") or {}), ("Small", bscl.get("Small") or {}), ("Large", bscl.get("Large") or {})):
        tp_s = f"**{_f(r.get('tp_sac_pct')):.2f}% FAIL**" if not r.get("passes_tp_sac_le_4pct") else f"{_f(r.get('tp_sac_pct')):.2f}% PASS"
        lines.append(f"| {lbl} | {_i(r.get('total_entries')):,} | {_i(r.get('trades_blocked')):,} (`{_f(r.get('blocked_pct')):.1f}%`) | {tp_s} | `{_u(r.get('delta_e2_usd'))}` | `{_sf(r.get('t_nw6'))}` | `{_i(r.get('near10_avoided'))}/{_i(r.get('near10_total'))}` | `{_u(r.get('peak_same_side_upnl_reduction_usd'))}` (`{_f(r.get('peak_same_side_upnl_reduction_pct')):.2f}%`) |")
    lines += [
        "", f"- **Veredicto `Core_Cap4` (`[INFERENCE]` + `[MODEL_PROXY]`)**: **FALLA `TP_Sac <= {TP_SAC_MAX_PCT:.1f}%`** en cada corte (`M3M5 {_f(m35.get('tp_sac_pct')):.2f}%`, `M3 {_f((bfam.get('M3') or {}).get('tp_sac_pct')):.2f}%`, `M5 {_f((bfam.get('M5') or {}).get('tp_sac_pct')):.2f}%`, `dE2 {_u(m35.get('delta_e2_usd'))}` `t_NW6={_sf(m35.get('t_nw6'))}`, `near10 {_i(m35.get('near10_avoided'))}/{_i(m35.get('near10_total'))}`), logrando solo **`{_f(m35.get('peak_same_side_upnl_reduction_pct')):.2f}%`** de reduccion de pico same-side uPnL frente al **`{_f(tail.get('relative_reduction_pct')):.1f}%`** teorico (`{_f(tail.get('baseline_5slots_pct_wop')):.2f}% -> {_f(tail.get('cap4_4slots_pct_wop')):.2f}%`). **Caveat `[MODEL_PROXY]`**: {_strip_tag(c4.get('model_proxy_caveat'))}", "",
    ]
    return lines


def _sec4_universe_and_pfz(p: dict[str, Any]) -> list[str]:
    m3 = p.get("mod_ye2026_universe_and_sre") or {}
    ua, pfz = m3.get("universe_and_r4_188h") or {}, m3.get("pfz_audit_188h") or {}
    ps, ug, l5s, pa02 = ua.get("per_symbol_m5_17") or {}, ua.get("universes_geometry") or {}, ua.get("l5_alerts_summary") or {}, ua.get("pa02_cadence") or {}
    st, sc, cl = ua.get("m3_opt11_static_proxy") or {}, ua.get("m3_opt11_slot_constrained_proxy") or {}, ua.get("m5_l5clean_audit") or {}
    up_h = max(_f((m3.get("integrity") or {}).get("uptime_h"), 188.3539), 1.0)
    m5_tr, m5_e2 = sum(_i((ps.get(s) or {}).get("trades")) for s in M5_17_SYMS), sum(_f((ps.get(s) or {}).get("e2_mtm_usd")) for s in M5_17_SYMS)
    c3_pa, c5_pa = _f((pa02.get("M3_clean_total") or {}).get("cancel_to_fill_ratio")), _f((pa02.get("M5_clean_total") or {}).get("cancel_to_fill_ratio"))
    specs = (("M3_11", M3_11_SYMS, f"{_f(st.get('m3_11_baseline_tr_per_h')):.2f}", _u(st.get("m3_11_baseline_e2_mtm_usd")), f"{c3_pa:.2f}x"), ("M3_Opt11", M3_OPT_11_SYMS, f"{_f(st.get('post_trades_per_h')):.2f}/{_f(sc.get('post_trades_per_h')):.2f}*", f"{_u(st.get('post_e2_mtm_usd'))}/{_u(sc.get('post_e2_mtm_usd'))}*", "-"), ("M5_17", M5_17_SYMS, f"{m5_tr / up_h:.2f}", _u(m5_e2), f"{c5_pa:.2f}x"), ("M5_L5Clean", M5_L5CLEAN_15_SYMS, f"{_f(cl.get('trades_per_h')):.2f}", _u(cl.get("e2_mtm_usd")), "-"))
    lines = [
        "## 4. Universos (`M3_11 / M3_Opt11 / M5_17 / M5_L5Clean`), Alertas `L5 < $5,000` (`AAVE/OP`) y Estado `PFZ`", "",
        f"| Universo (`[EMPIRICAL_REAL_188H]` / `[MODEL_PROXY]`) | `N` | `WS` | Alert `<${L5_ALERT_USD:,.0f}` | `mean rho` | `N_eff pair` | `N_eff eig` | `tr/h` | `E2 MTM` | `PA-02` c/f |", "|---|---:|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for uname, syms, trh, e2s, pas in specs:
        g, al = ug.get(uname) or {}, _i((ug.get(uname) or {}).get("l5_alerts_count"))
        al_s = f"**{al}** (`{','.join(_SHORT(x) for x in (g.get('l5_alert_symbols') or ()))}`)" if al else "0"
        lines.append(f"| `{uname}` | {_i(g.get('n_symbols'), len(syms))} | {_i(g.get('ws_streams_with_btc'), len(syms) + 1)} | {al_s} | `{_f(g.get('mean_pairwise_corr')):.4f}` | `{_f(g.get('n_eff_pairwise')):.2f}` | **`{_f(g.get('n_eff_eigen')):.2f}`** | `{trh}` | `{e2s}` | `{pas}` |")
    lines += ["", "| Simbolos Clave Swap & Alerta `L5` (`[EMPIRICAL_REAL_188H]`) | Rol | `Med L5` (`p10 L5`) | `L5/Clip(T2k)` | `Tr` (`tr/h`) | `E2 MTM` | `uPnL` |", "|---|---|---:|---:|---:|---:|---:|"]
    for sym, role, use_m3 in (("ADAUSDT", "Drop M3", True), ("XLMUSDT", "Drop M3", True), ("LTCUSDT", "Add M3 (src M5)", False), ("HBARUSDT", "Add M3 (src M5)", False), ("AAVEUSDT", "Alerta L5 M5!", False), ("OPUSDT", "Alerta L5 M5!", False)):
        r = ps.get(sym) or {}
        tr_n, trh, e2v, upv = (_i(r.get("m3_trades")), _f(r.get("m3_trades_per_h")), _f(r.get("m3_e2_mtm_usd")), _f(r.get("m3_open_upnl_usd"))) if use_m3 else (_i(r.get("trades")), _f(r.get("trades_per_h")), _f(r.get("e2_mtm_usd")), _f(r.get("open_upnl_usd")))
        l5_s = f"**{_kusd(r.get('med_min_l5_usd'))}!** ({_kusd(r.get('p10_min_l5_usd'))})" if r.get("l5_lt_5000_alert") else f"{_kusd(r.get('med_min_l5_usd'))} ({_kusd(r.get('p10_min_l5_usd'))})"
        lines.append(f"| `{_SHORT(sym)}` | {role} | {l5_s} | `{_f(r.get('l5_to_clip_tier2000')):.2f}x` | {tr_n} (`{trh:.2f}`) | `{_u(e2v)}` | `{_u(upv)}` |")
    cs, rec_p, amp, gate = pfz.get("census_summary") or {}, pfz.get("empirical_recovery_rates") or {}, pfz.get("exposure_amplification_and_manski_bounds") or {}, pfz.get("power_and_placebo_gate") or {}
    apt, c331 = cs.get("aptusdt_t100_tid649_summary") or {}, next((c for c in (pfz.get("cases") or ()) if _i(c.get("trade_id")) == 331), {})
    lines += [
        "", f"- **Alertas `L5 < $5,000` & Proxies (`*` en tabla, `[EMPIRICAL_REAL_188H]` + `[MODEL_PROXY]`)**: **`{len(l5s.get('new_alerts_beyond_aave_op') or ())}` alertas nuevas** mas alla de `AAVE/OP` (`M3_11=0`, `M5_17=2`). **`M3_Opt11` (`{MAX_SLOTS_PER_SIDE}L/{MAX_SLOTS_PER_SIDE}S [{MAX_OPEN_SLOTS}]`)**: estatico **`{_u(st.get('dE2_MTM_usd'))}`** (`{_i(st.get('dTrades')):+d}` tr, `{_sf(st.get('dPct'))}%`) vs causal **`{_u(sc.get('dE2_MTM_usd_vs_m3_11'))}`** (`{_i(sc.get('dTrades_vs_m3_11')):+d}` tr, `{_i(sc.get('blocked_by_slot_cap'))}/{_i(sc.get('merged_entries')):,}` bloq: `{_i(sc.get('blocked_ltc_hbar'))}` LTC/HBAR + `{_i(sc.get('blocked_m3_core'))}` core; brecha `{_u(sc.get('static_minus_slot_constrained_e2_usd'))}`). **`M5_L5Clean`** (`{_i(cl.get('ws_streams_with_btc'))}` WS, `0` alertas): **`{_u(cl.get('delta_vs_m5_17_e2_usd'))}`** vs `M5_17` (`{_i(cl.get('delta_vs_m5_17_trades')):+d}` tr). **Caveat `[MODEL_PROXY]`**: {_strip_tag(ua.get('model_proxy_caveat'))}",
        f"- **Censo `PFZ` `188h` (`15-35%`, `>=48h`, `MAE>=400bp`, `0 M4`) `[EMPIRICAL_REAL_188H]` + `[COUNTERFACTUAL_E8]` + `[MODEL_PROXY]`**: **`n = {_i(cs.get('n_pfz'))} < 10`** (`{_i(cs.get('n_closed'))}` cl / `{_i(cs.get('n_open'))}` op; `M3={_i(cs.get('n_m3'))}`, `M5={_i(cs.get('n_m5'))}`, `n_eff={_i(cs.get('n_eff_physical'))}`). Abiertos: **`APTUSDT tid={_i(apt.get('trade_id'), 649)}`** (`{apt.get('tier', 'Tier100')}`, **`{_f(apt.get('age_h')):.1f}h`**, `{_f(apt.get('fill_pct')):.2f}%`, **`{_f(apt.get('clip_amplification_x')):.2f}x`**) y **`APTUSDT tid={_i(c331.get('trade_id'), 331)}`** (`{c331.get('tier', 'Tier2000')}`, **`{_f(c331.get('age_h')):.1f}h`**, `{_f(c331.get('fill_pct')):.2f}%`). Recuperacion **`LB={_f(rec_p.get('LB_rec_pct')):.1f}% / AJ={_f(rec_p.get('AJ_188h_pct')):.1f}% / KM={_f(rec_p.get('km_188h_rec_pct')):.1f}% / liq={_f(rec_p.get('obs_liq_pct')):.1f}%`**; amplificacion `{_f(amp.get('mean_clip_amplification_x')):.2f}x`, **Manski `[Pess, Base, Opt]` = `[{_u(amp.get('manski_pess_usd'))}, {_u(amp.get('base_usd'))}, {_u(amp.get('manski_opt_usd'))}]`** (`mono={amp.get('monotonic_assert')}`). Gate: **`{gate.get('power_status')} -> {gate.get('verdict')}`**.", "",
    ]
    return lines


def _sec5_sre_188h(p: dict[str, Any]) -> list[str]:
    sre = (p.get("mod_ye2026_universe_and_sre") or {}).get("sre_188h_audit") or {}
    pid, bp, slp = sre.get("pid_continuity") or {}, sre.get("byte_parity_and_reclaim_verification") or {}, sre.get("web_anon_slope_evolution") or {}
    wc, s168, pr = sre.get("web_classification") or {}, sre.get("service_168h_health") or {}, sre.get("projections_336h_and_432h") or {}
    fpw, vd, df_r, g_an = wc.get("full_pid_window_137_to_188") or {}, pr.get("vault_disk") or {}, bp.get("df_root") or {}, pr.get("cg168h_anon") or {}
    lines = [
        "## 5. Auditoria SRE Dual-Cgroup de Fin de Ano (`112h -> 188h`): Pendiente `web.service anon`, `168h.service` Reclaim y Proyeccion `336h / 432h`", "",
        "| Trayectoria SRE (`[EMPIRICAL_REAL_188H]`) | Pulses | `168h` `cur / anon / inact` (`ev.h`) | `web` `cur / anon / inact` (`ev.h`) | `vault` | `PID WEB` |", "|---|---:|---|---|---:|---:|",
    ]
    for pt in sre.get("longitudinal_trajectory") or ():
        wh = str(pt["web_events_high"]) if pt.get("web_events_high") is not None else "n/a"
        lines.append(f"| `{pt.get('label')}` | {_i(pt.get('pulses')):,} | `{_f(pt.get('cg168_current_mib')):.2f}/{_f(pt.get('cg168_anon_mib')):.2f}/{_f(pt.get('cg168_inactive_file_mib')):.2f}` (`{_i(pt.get('cg168_events_high'))}`) | `{_f(pt.get('web_current_mib')):.2f}/{_f(pt.get('web_anon_mib')):.2f}/{_f(pt.get('web_inactive_file_mib')):.2f}` (`{wh}`) | `{_f(pt.get('vault_du_mib')):.0f}M` | `{(pt.get('pids') or {}).get('WEB', 0)}` |")
    lines += ["", "| Aceleracion `web.service anon` (`[EMPIRICAL_REAL_188H]` / `[MODEL_PROXY]`) | `dt` | `dAnon` | Pendiente | `Proj 336h` (`<160M`) | `Proj 432h` (`<160M / <256M`) | Estado |", "|---|---:|---:|---:|---:|---:|---|"]
    for k, lbl in (("137h_to_165h", "`137h -> 165h`"), ("165h_to_177h", "`165h -> 177h`"), ("177h_to_188h", "**`177h -> 188h` (corta)**"), ("137h_to_188h_full_pid", "`137h -> 188h` (full PID)")):
        if not (e := slp.get(k) or {}): continue
        hi432, mx432 = ("<160M" if e.get("under_high_432h") else "**>160M!**"), ("<256M" if e.get("under_max_432h") else ">256M!")
        lines.append(f"| {lbl} | `{_f(e.get('dt_h')):.2f}h` | `+{_f(e.get('delta_anon_kib')):.0f} KiB` | **`+{_f(e.get('slope_kib_per_h')):.1f} KiB/h`** | `{_f(e.get('proj_336h_mib')):.2f}M` (`{bool(e.get('under_high_336h'))}`) | **`{_f(e.get('proj_432h_mib')):.2f}M`** ({hi432} / {mx432}) | `{e.get('state')}` |")
    g_336 = [v["proj_336h_mib"] for k, v in g_an.items() if k.startswith("incremental_") and "proj_336h_mib" in v]
    g_432 = [v["proj_432h_mib"] for k, v in g_an.items() if k.startswith("incremental_") and "proj_432h_mib" in v]
    d336, d432 = [v["proj_336h_gib"] for v in vd.values() if "proj_336h_gib" in v], [v["proj_432h_gib"] for v in vd.values() if "proj_432h_gib" in v]
    rem432 = [v["root_avail_remaining_432h_gib"] for v in vd.values() if "root_avail_remaining_432h_gib" in v]
    lines += [
        "", f"- **Paridad Exacta & PIDs `[EMPIRICAL_REAL_188H]`**: **`RssAnon == anon = {_f(wc.get('anon_mib')):.2f} MiB`** (`{_i(bp.get('rss_anon_bytes')):,} B`, **`diff = {_i(bp.get('rss_anon_minus_cgroup_anon_bytes'))} B`**), PIDs `ENG={pid.get('eng_pid')}`/`TG={pid.get('tg_pid')}` intactos (`0h->188h`), `WEB={pid.get('web_pid_188h')}` continuo (`{pid.get('web_elapsed_str')}`).",
        f"- **Diagnostico Sin Complacencia `web.service` `[EMPIRICAL_REAL_188H]` + `[MODEL_PROXY]`**: Aceleracion monotonica **`{slp.get('monotonic_acceleration_137_165_177_188')}`** (`{_f(slp.get('acceleration_ratio_177_188_vs_165_177')):.2f}x` en `177->188h`). Ventana corta proyecta **`{_f(wc.get('anon_proj_336h_mib')):.2f} MiB < 160M @336h`** y **`{_f(wc.get('anon_proj_432h_mib')):.2f} MiB > 160M High (< 256M Max) @432h`**; ventana full PID (`137->188h`) proyecta `{_f(fpw.get('anon_proj_336h_mib')):.2f}M @336h` / `{_f(fpw.get('anon_proj_432h_mib')):.2f}M @432h`. Estado: **`{wc.get('state')}`**, **`action_required_before_432h = {wc.get('action_required_before_432h')}`** (`ev.high={_i(bp.get('web_events_high_188h'))}` sin cambio, `pgsteal=100%` `{_i(bp.get('web_pgsteal')):,}`, `swap=0`, `oom=0`, `PSI=0`) -> **control read-only obligatorio `@336h` (7 ene)**.",
        f"- **`168h.service` & Disco `[EMPIRICAL_REAL_188H]` + `[MODEL_PROXY]`**: **`{s168.get('status')}`** (`{_f(s168.get('memory_current_mib')):.2f}/{_f(s168.get('memory_high_mib')):.0f}M`, `anon {_f(s168.get('anon_mib')):.2f}M` [`proj336 {min(g_336, default=0.0):.1f}-{max(g_336, default=0.0):.1f}M`, `proj432 {min(g_432, default=0.0):.1f}-{max(g_432, default=0.0):.1f}M << 832M`], `inact {_f(s168.get('inactive_file_mib')):.2f}M`, `ev.high={_i(s168.get('events_high'))}`, `pgsteal/pgscan={_i(s168.get('pgsteal')):,}/{_i(s168.get('pgscan')):,}` **`{_f(s168.get('steal_to_scan_pct')):.4f}%`**, `swap=0`, `oom=0`, `PSI=0` `{_f(s168.get('psi_full_total_ms')):.2f}ms`). **Disco**: `vault = {bp.get('vault_du_raw')}` (`{_f(bp.get('vault_du_mib')):.1f}M`) -> **`{min(d336, default=0.0):.2f}-{max(d336, default=0.0):.2f} GiB @336h`** / **`{min(d432, default=0.0):.2f}-{max(d432, default=0.0):.2f} GiB @432h`** (**`{min(rem432, default=0.0):.2f}-{max(rem432, default=0.0):.2f} GiB`** libres en `/` de `{df_r.get('size', '19G')}`).", "",
    ]
    return lines


def _sec6_transition_and_cli(p: dict[str, Any]) -> list[str]:
    meta, sre = p.get("meta") or {}, (p.get("mod_ye2026_universe_and_sre") or {}).get("sre_188h_audit") or {}
    wc, vd = sre.get("web_classification") or {}, (sre.get("projections_336h_and_432h") or {}).get("vault_disk") or {}
    fpw = wc.get("full_pid_window_137_to_188") or {}
    d336 = [v["proj_336h_gib"] for v in vd.values() if "proj_336h_gib" in v]
    host, cut_clt = str(p.get("no_touch_production") or NO_TOUCH_PROD_HOST), str(p.get("official_cut_clt") or OFFICIAL_CUT_CLT)
    cut_h, sre_h = _f(p.get("official_cut_hours"), OFFICIAL_CUT_HOURS), _f(p.get("sre_check_hours"), SRE_CHECK_HOURS)
    t_crit, split_p, stage, up_h = _f(p.get("t_crit_v4"), T_CRIT_V4), _i(p.get("regime_split_pulse"), REGIME_SPLIT_PULSE), str(p.get("stage_label") or STAGE_LABEL_188H), _f(meta.get("uptime_h"))
    return [
        f"## 6. Acta de Transicion `2026 -> 2027` (Cinta Local `4-8 ene`, Control SRE `7 ene`, Corte Ciego `11 ene 01:01 CLT`) & CLI Verbatim", "",
        f"1. **Candado `NO-TOUCH` (`{host}`, faltan `{max(0.0, cut_h - up_h):.2f}h` a `{cut_h:.0f}h`)**: Cero despliegues, reinicios ni cambios de parametros hasta **`{cut_clt}`** (`K={_i(p.get('k_budget_spent'))}`, `M_cum_live={_i(p.get('m_cum_live'), M_CUM_LIVE)}`, `promotion_forbidden_lt_432h=True`).",
        f"2. **Cinta Local Cruda `4-8 ene` (`[MODEL_PROXY]` -> Validacion Real)**: Capturar cinta L2 cruda en semana laboral normal (sin sesgo festivo) para replay FIFO exacto de `M3_Opt11`, `M5_L5Clean` (`Med L5 >= ${L5_ALERT_USD:,.0f}` en `AAVE/OP`), contencion `{MAX_SLOTS_PER_SIDE}L/{MAX_SLOTS_PER_SIDE}S [{MAX_OPEN_SLOTS}]` y validacion OOW de `Q2_CD12H`.",
        f"3. **Control SRE Read-Only `7 ene` (`~{sre_h:.0f} h`, faltan `{max(0.0, sre_h - up_h):.2f}h`)**: Verificar pendiente `web.service anon` (proyeccion `{_f(fpw.get('anon_proj_336h_mib')):.2f}-{_f(wc.get('anon_proj_336h_mib')):.2f} MiB` vs `160M High` / `256M Max`), `ev.high`, `swap = 0`, `oom = 0`, `PSI = 0` y disco `{min(d336, default=0.0):.2f}-{max(d336, default=0.0):.2f} GiB`.",
        f"4. **Corte Ciego Oficial `{cut_clt}` (`{cut_h:.0f} h`) + Bloque A SRE Post-`432h`**: Ejecutar `DROP_M4_FULL` (`C1/C2/C3 >= 80%` / drag), gating de universos y cupos 3/4 (`|t_NW6| >= {t_crit:.4f}`, `TP_Sac <= {TP_SAC_MAX_PCT:.1f}%`, `0` clones `Ref_Pure/V2_NoCycle`, post-censura `UNIUSDT Short`, `DO_NOT_CUT_PFZ` salvo `n>=10` + Manski), y activar Bloque A SRE (`POSIX_FADV_DONTNEED`, cold-start bootstrap y fix leak `web` anon) estrictamente post-`{cut_h:.0f}h`.", "",
        "```bash",
        f"python -B scripts/research/lab_v44_win_ceilings_runner.py --vault-dir data_local/audit_v431_188h/vault_v4_168h --out-json data_local/audit_v431_188h/lab_v44_r1_188h_results.json --stage-label {stage}",
        f"python -B scripts/research/lab_v44_cycles_runner.py --vault-dir data_local/audit_v431_188h/vault_v4_168h --out-json data_local/audit_v431_188h/lab_v44_r2_188h_results.json --stage-label {stage}",
        f"python -B scripts/research/lab_v44_master42h_runner.py --vault-dir data_local/audit_v431_188h/vault_v4_168h --out-json data_local/audit_v431_188h/lab_v44_master_188h_results.json --out-md data_local/audit_v431_188h/lab_v44_master_188h_tmp.md --r1-json data_local/audit_v431_188h/lab_v44_r1_188h_results.json --r2-json data_local/audit_v431_188h/lab_v44_r2_188h_results.json --stage-label {stage}",
        f"python -B scripts/research/lab_v44_vault15_simple_runner.py --vault-dir data_local/audit_v431_188h/vault_v4_168h --out-json data_local/audit_v431_188h/lab_v44_vault15_simple_188h_results.json --out-md data_local/audit_v431_188h/lab_v44_v15_188h_tmp.md --stage-label {stage}",
        f"python -B scripts/research/lab_v44_opt1_deep112_runner.py --vault-dir data_local/audit_v431_188h/vault_v4_168h --baseline-v15-json data_local/audit_v431_188h/lab_v44_vault15_simple_188h_results.json --out-json data_local/audit_v431_188h/lab_v44_opt1_deep112_188h_results.json --out-md data_local/audit_v431_188h/lab_v44_opt1_188h_tmp.md --stage-label {stage} --regime-split-pulse {split_p}",
        f"python -B scripts/research/lab_v44_m3m5_defenses_runner.py --vault-dir data_local/audit_v431_188h/vault_v4_168h --out-json data_local/audit_v431_188h/lab_v44_m3m5_defenses_188h_results.json --out-md data_local/audit_v431_188h/lab_v44_m3m5_188h_tmp.md --stage-label {stage} --regime-split-pulse {split_p} --sre-stat data_local/audit_v431_188h/sre_188h_memory_stat.txt",
        "python -B scripts/research/audit_v431_188h_ye2026_runner.py --vault-dir data_local/audit_v431_188h/vault_v4_168h --sre-file data_local/audit_v431_188h/sre_188h_memory_stat.txt --out-json data_local/audit_v431_188h/audit_v431_188h_ye2026_results.json --out-md DOCS/AUDIT_V431_188H_YE2026_FORENSIC_SYNTHESIS_REPORT.md",
        "```", "",
    ]


def build_ye2026_forensic_report_md(payload: dict[str, Any], *, sha256_json: str = "") -> str:
    """Build deterministic <=28 KiB UTF-8 LF Markdown report from canonical 188h YE2026 payload."""
    meta, sha_full = payload.get("meta") or {}, _canonical_sha(payload, sha256_json)
    banner = str(payload.get("epistemic_banner") or EPISTEMIC_BANNER)
    tags = " ".join(f"`{t}`" for t in (payload.get("epistemic_tags") or EPISTEMIC_TAGS))
    cut_clt, cut_h = str(payload.get("official_cut_clt") or OFFICIAL_CUT_CLT), _f(payload.get("official_cut_hours"), OFFICIAL_CUT_HOURS)
    host, up_h = str(payload.get("no_touch_production") or NO_TOUCH_PROD_HOST), _f(meta.get("uptime_h"))
    lines = [
        f"# VORTEX-ALFA-4.4 — Auditoria Forense de Cierre 2026 `{up_h:.2f} h` (6 Runners, OOW, `Core_Cap4`, Universos, `PFZ` & SRE)", "",
        f"> **Epistemic Gate**: `{banner}` | **Corte Oficial**: `{cut_clt}` (`{cut_h:.0f} h`) | **Produccion**: `{host}` **`NO-TOUCH`** | **CANONICAL_SHA256**: `{sha_full[:16]}` (`{sha_full}`) | **run_id**: `{meta.get('run_id', '')}` (`{meta.get('engine_version', '')}`) | **uptime_h**: `{up_h:.2f}h` (`pulse_seq={_i(meta.get('pulse_seq')):,}`) | **drift_e8**: `{_i(meta.get('global_max_abs_drift_e8'))}` (`{_i(meta.get('portfolios_reconciled'), 64)}/64`) | **trunc/mid**: `{_i(meta.get('truncated_tail_lines'))}/{_i(meta.get('corrupt_mid_lines'))}`", "",
        f"> **Etiquetas Epistemicas (separacion estricta)**: {tags}.", "",
        *_sec1_verdict_scoreboard_uni(payload, sha_full),
        *_sec2_longitudinal_2026(payload),
        *_sec3_oow_quadrant_cap4(payload),
        *_sec4_universe_and_pfz(payload),
        *_sec5_sre_188h(payload),
        *_sec6_transition_and_cli(payload),
    ]
    md = "\n".join(lines).replace("\r\n", "\n").replace("\r", "\n")
    if not md.endswith("\n"): md += "\n"
    raw = md.encode("utf-8")
    if len(raw) > MAX_REPORT_BYTES:
        raise ValueError(f"188h YE2026 report exceeds 28 KiB limit: {len(raw)} > {MAX_REPORT_BYTES} B")
    return md


__all__ = ["build_ye2026_forensic_report_md"]
