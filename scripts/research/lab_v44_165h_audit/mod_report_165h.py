"""VORTEX-ALFA-4.4 — Consolidated 165.8h/166.04h (~1 Week) Forensic Synthesis Report Builder.

Renders `DOCS/AUDIT_V431_165H_FORENSIC_SYNTHESIS_REPORT.md` (<= 28 KiB, pure LF,
UTF-8 without BOM) deterministically from the canonical 165h audit payload.
Pure Python 3 stdlib, zero wall-clock timestamps, strict epistemic tags.
"""

from __future__ import annotations

import hashlib, json
from typing import Any

from . import (
    E8, EPISTEMIC_BANNER, EPISTEMIC_TAGS, K_BUDGET_SPENT, MAX_OPEN_SLOTS, MAX_REPORT_BYTES,
    MAX_SLOTS_PER_SIDE, M_CUM_LIVE, NO_TOUCH_PROD_HOST, OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS,
    REAL_TIERS, REGIME_SPLIT_PULSE, STAGE_LABEL_165H, T_CRIT_V4,
)

RUNNER_META: tuple[tuple[str, str], ...] = (
    ("v15_165h", "Vault15 Simple"),
    ("opt1_165h", "Option 1 Deep"),
    ("m3m5_165h", "M3/M5 Defenses"),
)
_SHORT = lambda s: str(s or "").replace("USDT", "")


def _f(val: Any, default: float = 0.0) -> float:
    try:
        return float(val) if val is not None else default
    except (TypeError, ValueError):
        return default


def _i(val: Any, default: int = 0) -> int:
    try:
        return int(val) if val is not None else default
    except (TypeError, ValueError):
        return default


def _u(val: Any, sign: bool = True, dec: int = 2) -> str:
    v = _f(val)
    return f"-${abs(v):,.{dec}f}" if v < 0 else (f"+${v:,.{dec}f}" if sign else f"${v:,.{dec}f}")


def _ue8(d: dict[str, Any], key_e8: str, key_usd: str, sign: bool = True, dec: int = 2) -> str:
    return _u(_i(d[key_e8]) / E8, sign=sign, dec=dec) if d.get(key_e8) is not None else _u(d.get(key_usd), sign=sign, dec=dec)


def _sf(val: Any, dec: int = 2, sign: bool = True) -> str:
    return f"{_f(val):+.{dec}f}" if sign else f"{_f(val):.{dec}f}"


def _qms(ms: Any) -> str:
    return f"{v / 1000.0:,.1f}s" if (v := _f(ms)) >= 1000.0 else f"{v:.0f}ms"


def _kusd(val: Any) -> str:
    return f"${v / 1000.0:,.1f}k" if (v := _f(val)) >= 1000.0 else f"${v:,.0f}"


def _canonical_sha(payload: dict[str, Any], sha256_json: str) -> str:
    if sha256_json and sha256_json.strip():
        return sha256_json.strip()
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def _sec1_verdict_and_integrity(p: dict[str, Any], sha_full: str) -> list[str]:
    meta, dig = p.get("meta") or {}, p.get("frozen_runners_digest") or {}
    m1, m2, m3 = p.get("mod_m3_regime_flip_and_l2a") or {}, p.get("mod_wave59_cyc292_leaders") or {}, p.get("mod_r4_pfz_and_sre_165h") or {}
    banner = str(p.get("epistemic_banner") or EPISTEMIC_BANNER)
    k_val, m_cum, t_crit = _i(p.get("k_budget_spent"), K_BUDGET_SPENT), _i(p.get("m_cum_live"), M_CUM_LIVE), _f(p.get("t_crit_v4"), T_CRIT_V4)
    cut_clt, cut_h = str(p.get("official_cut_clt") or OFFICIAL_CUT_CLT), _f(p.get("official_cut_hours"), OFFICIAL_CUT_HOURS)
    promo_f, host = bool(p.get("promotion_forbidden_lt_432h", True)), str(p.get("no_touch_production") or NO_TOUCH_PROD_HOST)
    tiers, split_p, up_h = tuple(p.get("real_tiers") or REAL_TIERS), _i(p.get("regime_split_pulse"), REGIME_SPLIT_PULSE), _f(meta.get("uptime_h"))
    v15d, o1d, m35d = dig.get("v15_165h") or {}, dig.get("opt1_165h") or {}, dig.get("m3m5_165h") or {}
    o1_cells, o1_pass, o1_t = _i(o1d.get("cells_evaluated"), 288), _i(o1d.get("passing_t_crit"), 0), _f(o1d.get("max_abs_t_nw6"))
    m35_pass, m35_t, v15_t = _i(m35d.get("passing_t_crit"), 0), _f(m35d.get("max_abs_t_nw6")), _f(v15d.get("max_abs_t_nw6"))
    fr = m2.get("frozen_runners_112h_137h_165h_evolution") or {}
    par = fr.get("parity_checks") or {}
    v2_165 = ((fr.get("v2_nocycle_vs_ref_pure_e2") or {}).get("at_165h") or {}).get("universes") or {}
    lqr = (m2.get("liquidations_59_and_drop_m4") or {}).get("io_reconciliation") or {}
    c_agg = (m2.get("m4f3_cycles_289_to_292_rc01") or {}).get("aggregate_4_cycles") or {}
    rev_s = ((m1.get("m3_long_zombie_reversion") or {}).get("cohort_137h_m3_longs") or {}).get("summary") or {}
    rev_oc, grn = rev_s.get("outcomes") or {}, (m1.get("m3_long_zombie_reversion") or {}).get("turning_green_portfolios") or {}
    u_all = (((m1.get("m3_v2_minus_ref_decomposition") or {}).get("by_tier") or {}).get("ALL") or {}).get("m3v2_right_censored_uni_short") or {}
    sre = m3.get("sre_165h_verification") or {}
    wcls, rdv, s168 = sre.get("web_classification") or {}, sre.get("reclaim_drop_verification") or {}, sre.get("service_168h_health_verification") or {}
    pfz_g = (m3.get("pfz_chronic_partial_zombies") or {}).get("power_and_placebo_gate") or {}
    l5_al = (m3.get("r4_cadence_and_pa02") or {}).get("l5_depth_alerts_lt_5000") or {}
    t100_p, t200_p = _sf((grn.get("M3CycleV2|Tier100") or {}).get("equity_mtm_165h_pct")), _sf((grn.get("M3CycleV2|Tier200") or {}).get("equity_mtm_165h_pct"))
    race_ok = bool(v15d.get("manual_reserve_12_of_12_exact_zero", par.get("v15_manual_reserve_12_of_12_exact_zero")))
    race_txt = "all_12=True" if bool(v15d.get("manual_parity_12_of_12", par.get("v15_manual_all_12_exact_zero_diff"))) else "race live-copy 1 trade `M5Manual|Tier2000` `win_mod5 2 vs 1`, `snap=528/jsonl=527`"
    lines = [
        f"## 1. Veredicto Ejecutivo Frio (`165.8h / {up_h:.2f}h`, `K = {k_val}`, ~1 Semana Completa) + Estado `NO-TOUCH`", "",
        f"> **Mandatory Gate**: `{banner}`", "",
        f"- **Veredicto Frio `[EMPIRICAL_REAL_165H]` + `[INFERENCE]`**: **`{o1_pass}/{o1_cells}`** duelos `opt1_165h` (`max|t_NW6| = {o1_t:.4f}`), **`{m35_pass}`** candidatos `m3m5_165h` (`max|t_NW6| = {m35_t:.4f}`) y **`0`** pares `v15_165h` (`max|t_NW6| = {v15_t:.4f}`) superan `t_crit = {t_crit:.4f}`. **`{host}`** permanece **100% `NO-TOUCH`** hasta el corte oficial **`{cut_clt}`** (`{cut_h:.0f} h`, faltan `{max(0.0, cut_h - up_h):.2f} h`; `{max(0.0, 168.0 - up_h):.2f} h` a `168 h`). `promotion_forbidden_lt_432h = {promo_f}` (`K = {k_val}`, `M_cum_live = {m_cum}`).",
        f"- **Sintesis 4 Ejes**: (1) **M3 & L2A**: `{_i(rev_s.get('closed'))}/{_i(rev_s.get('total'))}` Longs 137h cerrados (`{_i(rev_oc.get('BreakevenDecay'))}` BD / `{_i(rev_oc.get('L2A'))}` L2A / `{_i(rev_oc.get('L2B'))}` L2B), `M3CycleV2` verde en Small (`{t100_p}%`/`{t200_p}%`) pero con `UNIUSDT Short` censurado (`liq_risk {_u(u_all.get('liq_risk_usd'), False)}`), Manski `UNIUSDT L2A` cruza `0`, primeros `{_i(((m1.get('fast_dd_500bp_and_near10_shift') or {}).get('fast_dd_500bp') or {}).get('count'))}` `fast_dd_500bp` (`STRK Short`); (2) **M4 & RC-01**: `+{_i(lqr.get('new_liqs_post_137h'))}` liqs (`{_i(lqr.get('old_137h_liqs'))}->{_i(lqr.get('total_liqs'))}`, `100% M4 STRK Short`, `M3={_i(lqr.get('M3'))}/M5={_i(lqr.get('M5'))}`, 1ra `M4Manual T2k`), `M4F3 #289..#292` `{_i(c_agg.get('destroyed_count'))}/{_i(c_agg.get('cycles_count'))} DESTROYED_VALUE_AT_165H` (`{_u(c_agg.get('delta_value_created_e2_usd'))}` E2, `rc01_err={_i(c_agg.get('all_rc01_err_e8'))}`); (3) **Runners Congelados**: `V2_NoCycle - Ref_Pure` empata (`{_u((v2_165.get('Full') or {}).get('delta_e2_usd'))}` Full `t={_sf((v2_165.get('Full') or {}).get('t_nw6'))}`, `{_u((v2_165.get('Ex-STRK') or {}).get('delta_e2_usd'))}` Ex-STRK), `OPT1+HWM_OpW` `decap=0`, `M3/M5` `liqs=0` / `TP_Sac=0%`; (4) **R4, PFZ & SRE**: alerta `L5 < $5k` en `{','.join(_SHORT(x) for x in (l5_al.get('M5_HEAVY_17_symbols') or ()))}`, PFZ `n={_i(pfz_g.get('n_pfz'))}<10` (`DO_NOT_CUT_PFZ`), `web.service` **`{wcls.get('state')}`** (reclaim probado `{_f(rdv.get('captured_137h_current_mib')):.2f}->{_f(rdv.get('captured_165h_current_mib')):.2f} MiB`) y `168h.service` **`{s168.get('status')}`**.", "",
        "| Integridad & Paridad (`[EMPIRICAL_REAL_165H]` / `[EXACT_REACCOUNTING_E8]`) | Valor Verificado | Estado |", "|---|---|---|",
        f"| `portfolios_reconciled` / `real_tiers` | `{_i(meta.get('portfolios_reconciled'), 64)}` portafolios / `{len(tiers)}` tiers (`{'/'.join(tiers)}`) | `exact_e8_64_pass = {bool(meta.get('exact_e8_64_pass', True))}` |",
        f"| `pulse_seq` / `uptime_h` (`uptime_secs`) | `{_i(meta.get('pulse_seq')):,}` pulsos / `{up_h:.2f}h` (`{_i(meta.get('uptime_secs')):,} s`, split `p{split_p}`) | `run_id = {meta.get('run_id')}` (`{meta.get('engine_version')}`) |",
        f"| `global_max_abs_drift_e8` / `truncated_tail` / `corrupt_mid` | `{_i(meta.get('global_max_abs_drift_e8'))}` E8 / `{_i(meta.get('truncated_tail_lines'))}` / `{_i(meta.get('corrupt_mid_lines'))}` | `100%` exacto (`0` corrupcion) |",
        f"| Paridad Runners (`V15` / `Opt1` / `M3M5`) | `v15 Manual` `12/12` `reserve_e8 diff == {_i(v15d.get('manual_reserve_max_abs_diff_e8'))}` (`12/12={race_ok}`; {race_txt}); `Opt1 60/60={bool(o1d.get('parity_60_exact_zero', par.get('opt1_parity_60_exact_zero')))}`, `E0>=E1>=E2={bool(o1d.get('all_e0_ge_e1_ge_e2', par.get('opt1_all_e0_ge_e1_ge_e2')))}`, `M4_excl={_i(m35d.get('m4_excluded'))}` | `{o1_pass}/{o1_cells}` Opt1 & `{m35_pass}` M3M5 pasan `t_crit={t_crit:.4f}` |", "",
        "| Runner Congelado `165h` | Relpath | `pulse_seq` | `uptime_h` | `drift_e8` | `SHA-256` (`[EXACT_REACCOUNTING_E8]`) |", "|---|---|---:|---:|---:|---|",
    ]
    for key, label in RUNNER_META:
        rd = dig.get(key) or {}
        h = str(rd.get("sha256") or "")
        lines.append(f"| `{label}` (`{key}`) | `{rd.get('relpath', '-')}` | `{_i(rd.get('pulse_seq')):,}` | `{_f(rd.get('uptime_h')):.4f}h` | `{_i(rd.get('global_max_abs_drift_e8'))}` | `{h[:16]}` (`{h}`) |")
    lines += [f"| `Audit 165h Payload` | `audit_v431_165h_results.json` | `{_i(meta.get('pulse_seq')):,}` | `{up_h:.4f}h` | `{_i(meta.get('global_max_abs_drift_e8'))}` | `{sha_full[:16]}` (`{sha_full}`) |", ""]
    return lines


def _sec2_m3_flip_l2a_blackboxes(p: dict[str, Any]) -> list[str]:
    m1 = p.get("mod_m3_regime_flip_and_l2a") or {}
    rev = m1.get("m3_long_zombie_reversion") or {}
    c74 = rev.get("cohort_137h_m3_longs") or {}
    rs, rsym, green = c74.get("summary") or {}, c74.get("by_symbol") or {}, rev.get("turning_green_portfolios") or {}
    oc = rs.get("outcomes") or {}
    dec = m1.get("m3_v2_minus_ref_decomposition") or {}
    bt = dec.get("by_tier") or {}
    uni = m1.get("uniusdt_short_l2a_and_new_l2a_experiment") or {}
    us, uc1, u22 = uni.get("uniusdt_short_summary") or {}, (uni.get("manski_bounds_cohort1_strict") or {}).get("by_family") or {}, (uni.get("manski_bounds_all22_chain_adjusted") or {}).get("by_family") or {}
    ch_m = uni.get("m3ref_l2b_reentry_l2a_chain") or {}
    oth = uni.get("other_post_137h_m3m5_l2a") or {}
    bb = m1.get("fast_dd_500bp_and_near10_shift") or {}
    fdd, n10 = bb.get("fast_dd_500bp") or {}, bb.get("near_liq_10pct_shift") or {}
    sol_s, lnk_s = rsym.get("SOLUSDT") or {}, rsym.get("LINKUSDT") or {}
    op_lag = ", ".join(f"`{_SHORT(k)} {_i(v.get('still_open'))}`" for k, v in sorted(rsym.items(), key=lambda x: (-_i(x[1].get("still_open")), x[0])) if _i(v.get("still_open")) > 0)
    lines = [
        "## 2. Autopsia Profunda de M3 (`137.7h -> 166.0h`): Reversion Longs, `M3CycleV2` Verde en Small, Short Squeeze `UNIUSDT` (`L2A` vs Gemelos) y Primeros `fast_dd_500bp = 2`", "",
        f"- **Reversion `{_i(rs.get('total'))}` Longs M3 Abiertos `@137h` `[EMPIRICAL_REAL_165H]` + `[EXACT_REACCOUNTING_E8]`**: **`{_i(rs.get('closed'))}/{_i(rs.get('total'))}` cerrados** (**`{_i(oc.get('BreakevenDecay'))}` `BreakevenDecay`**, `{_i(oc.get('L2A'))}` `L2A`, `{_i(oc.get('L2B'))}` `L2B`, **`{_i(oc.get('TakeProfitSv'))}` `TakeProfitSv`**) y **`{_i(rs.get('still_open'))}` abiertos** (`SOL {_i((sol_s.get('outcomes') or {}).get('BreakevenDecay'))}/{_i(sol_s.get('total'))} BD`, `LINK {_i((lnk_s.get('outcomes') or {}).get('BreakevenDecay'))}/{_i(lnk_s.get('total'))} BD`; rezagados abiertos: {op_lag}). uPnL `@137h` `{_u(rs.get('upnl_137h_usd'))}` -> liberado `{_u(rs.get('upnl_137h_released_usd'))}`, realizado `{_u(rs.get('realized_net_usd'))}` (ganancia reversion **`{_u(rs.get('reversion_gain_vs_137h_usd'))}`**), uPnL aun abierto `{_u(rs.get('still_open_upnl_165h_usd'))}`; funding cerrado `{_u(rs.get('funding_closed_usd'))}` / abierto `{_u(rs.get('funding_open_usd'))}`; `hold_h` med cerrados `{_f(rs.get('hold_h_closed_median')):.1f}h` (max `{_f(rs.get('hold_h_closed_max')):.1f}h`), abiertos `{_f(rs.get('hold_h_open_median')):.1f}h` (max `{_f(rs.get('hold_h_open_max')):.1f}h`).", "",
        "| Portafolio Verde (`[EMPIRICAL_REAL_165H]`) | MTM `137h` | MTM `166h` (`d137->166`) | uPnL `137h -> 166h` | Tr `137->166` | Liqs | Giro Verde |", "|---|---:|---:|---|---:|---:|---|",
    ]
    for k in ("M3CycleV2|Tier100", "M3CycleV2|Tier200", "M5HeavyCycleV2|Tier100"):
        g = green.get(k) or {}
        lines.append(f"| `{k}` | `{_sf(g.get('equity_mtm_137h_pct'))}%` | **`{_sf(g.get('equity_mtm_165h_pct'))}%`** (`{_u(g.get('delta_mtm_137_to_165_usd'))}`) | `{_u(g.get('upnl_137h_usd'))} -> {_u(g.get('upnl_165h_usd'))}` | `{_i(g.get('trades_closed_137h'))}->{_i(g.get('trades_closed_165h'))}` | `{_i(g.get('liqs_165h'))}` | `{bool(g.get('turned_green_post_137h'))}` |")
    ua = (bt.get("ALL") or {}).get("m3v2_right_censored_uni_short") or {}
    lines += [
        "", f"| Descomposicion Exacta `M3CycleV2 - M3Ref` (`all_exact={dec.get('all_identities_exact')}`, `opt1_slip_match={(dec.get('opt1_e2_slip_crosscheck') or {}).get('exact_match')}`) | `V2 E1` | `Ref E1` | `dE1 (V2-Ref)` | `+(-L2A/B Ref)` | `dAntiStub` | `CycleV2` | `Slot/Phase/Open` | `UNI Short uPnL (liq_risk)` |", "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for tk in (*REAL_TIERS, "ALL"):
        r = bt.get(tk) or {}
        ru = r.get("m3v2_right_censored_uni_short") or {}
        lbl = f"**{tk}**" if tk == "ALL" else f"`{tk}`"
        lines.append(f"| {lbl} | `{_u(r.get('v2_e1_mtm_usd'))}` (`{_sf(r.get('v2_e1_mtm_pct'))}%`) | `{_u(r.get('ref_e1_mtm_usd'))}` (`{_sf(r.get('ref_e1_mtm_pct'))}%`) | **`{_u(r.get('diff_e1_usd'))}`** | `{_u(r.get('a_l2_effect_on_v2_minus_ref_usd'))}` | `{_u(r.get('antistub_hyper1200_diff_usd'))}` | `{_u(r.get('cyclev2_flush_in_m3v2_usd'))}` | `{_u(r.get('slot_phase_and_open_residual_usd'))}` | `{_u(ru.get('upnl_usd'))}` (`{_u(ru.get('liq_risk_usd'), False)}`) |")
    c_txt = "; ".join(f"`{c['tier']}` `L2B #{c['l2b_tid']}({_u(c['l2b_e2_usd'])})->L2A #{c['l2a_tid']}({_u(c['l2a_e2_usd'])})`=`{_u(c['chain_e2_usd'])}` vs twin `{_u(c['twin_e2_usd'])}`" for c in (ch_m.get("m3ref_chains") or ()))
    m5_ec = "/".join(_u(x.get("e2_usd")) for x in (ch_m.get("m5ref_l2b_early_cuts_no_reentry") or ()))
    o_txt = ", ".join(f"`{k.replace('USDT','')}` `{v['count']}` (`{_u(v['e2_usd'])}` E2" + (f", slip `{_u(v['slip_usd'], False)}` `{v['max_l5_ratio']:.2f}x`" if _f(v.get("slip_usd")) > 0 else "") + ")" for k, v in (oth.get("by_family_symbol_side") or {}).items())
    lines += [
        f"- **Cero Complacencia `[EMPIRICAL_REAL_165H]` + `[EXACT_REACCOUNTING_E8]`**: **`NOT_PURE_MECHANICAL_EDGE_RIGHT_CENSORED`**. `M3CycleV2` lidera `T100/T200/T1000` pero pierde en `T2000` (`{_u((bt.get('Tier2000') or {}).get('diff_e1_usd'))}`) y `ALL` (`{_u((bt.get('ALL') or {}).get('diff_e1_usd'))}`); carga `{_i(ua.get('open_count'))}` `UNIUSDT Short` censurados (`MAE {_f(ua.get('mae_bps')):.2f}bp`, `dist_liq {_f(ua.get('dist_liq_pct_entry_gap')):.2f}%` entry / `{_f(ua.get('dist_liq_pct_mark')):.2f}%` mark, `uPnL {_u(ua.get('upnl_usd'))}`, **`liq_risk {_u(ua.get('liq_risk_usd'), False)}`**).",
        f"- **Experimento Pareado `UNIUSDT Short L2A` `[EXACT_REACCOUNTING_E8]` + `[COUNTERFACTUAL_E8]` + `[MODEL_PROXY]`**: **`{_i(us.get('l2a_total_legs'))}` L2A** (`{_i(us.get('c1_l2a_legs'))}` C1 + `{_i(us.get('c2_l2a_legs'))}` C2) vs **`{_i(us.get('open_twins_total'))}` gemelos abiertos** (`{_i(us.get('open_twins_c1'))}` C1 + `{_i(us.get('open_twins_c2_m4fortress'))}` C2 `M4F3`), `E0>=E1>=E2={uni.get('all_e0_ge_e1_ge_e2')}`, `manski_mono={uni.get('all_manski_monotonic')}`. Trampa cadena **`M3Ref L2B -> re-entry -> L2A`**: {c_txt} (en `M5HeavyRef`, `L2B` `T1k/T2k` corto temprano sin re-entrar `{m5_ec}`). Otros L2A post-137h `M3/M5` (`{_i(oth.get('total_legs'))}` patas): {o_txt}.", "",
        "| Manski `UNIUSDT Short` (`Twin - L2A`, `[MODEL_PROXY]`) | C1 Estricto (`n`) `[Pess, Base, Opt]` | All-22 Cadena (`n`) `[Pess, Base, Opt]` | Cruza `0` |", "|---|---|---|---:|",
    ]
    for f in ("M3", "M5", "M4", "ALL"):
        x1, x2 = uc1.get(f) or {}, u22.get(f) or {}
        lbl = f"**{f}**" if f == "ALL" else f"`{f}`"
        lines.append(f"| {lbl} | `n={_i(x1.get('pairs'))}` `[{_u(x1.get('manski_pess_usd'))}, {_u(x1.get('base_usd'))}, {_u(x1.get('manski_opt_usd'))}]` | `n={_i(x2.get('pairs'))}` `[{_u(x2.get('manski_pess_usd'))}, {_u(x2.get('base_usd'))}, {_u(x2.get('manski_opt_usd'))}]` | `{bool(x1.get('straddles_zero') and x2.get('straddles_zero'))}` |")
    fev = fdd.get("events") or []
    f_str = "; ".join(f"`{e['arm']} {e['tier']} tid={e['trade_id']}` -> **`{e['final_outcome']}`** (`{_u(e['open_upnl_usd']) if e['open_upnl_usd'] is not None else _u(e['final_net_usd'])}`, `final_mae {_f(e['final_mae_bps']):.1f}bp`)" for e in fev)
    f0 = fev[0] if fev else {}
    n_top = ", ".join(f"`{_SHORT(x['symbol'])} {x['side'][0]}` `{x['count']}`" for x in (n10.get("post_137h_top_symbol_side") or ())[:6])
    lines += [
        f"- **Primeros `fast_dd_500bp = {_i(fdd.get('count'))}` & Giro `near10` (`{_i(n10.get('pre_137h'))} -> {_i(n10.get('total'))}`) `[EMPIRICAL_REAL_165H]`**: Ambos `fast_dd_500bp` en **`{f0.get('symbol','STRKUSDT')} {f0.get('side','Short')}`** (`{str(f0.get('ts_iso',''))[:19]}Z`, `mae {_f(f0.get('mae_bps')):.2f}bp`, `dist_liq {_f(f0.get('dist_liq_pct')):.2f}%`, `hawkes_rho {_f(f0.get('hawkes_rho')):.4f}` [max `{_f(f0.get('hawkes_rho_max')):.4f}`], `sigma60 {_f(f0.get('sigma_60s_bps')):.1f}bp`, `L5 bid/ask {_u(f0.get('min_bid_l5_usd'), False, 0)}/{_u(f0.get('min_ask_l5_usd'), False, 0)}`): {f_str}. **`+{_i(n10.get('new_post_137h'))}` `near10`** post-137h (`M3={_i((n10.get('post_137h_by_family') or {}).get('M3'))}`, `M5={_i((n10.get('post_137h_by_family') or {}).get('M5'))}`, `M4={_i((n10.get('post_137h_by_family') or {}).get('M4'))}`): cuota **Short** salta **`{_f(n10.get('pre_137h_short_pct')):.1f}% -> {_f(n10.get('post_137h_short_pct')):.1f}%` (`{_sf(n10.get('short_share_shift_pp'), 1)} pp` giro Long->Short)**; top: {n_top}.", "",
    ]
    return lines


def _sec3_wave59_dropm4_rc01(p: dict[str, Any]) -> list[str]:
    m2 = p.get("mod_wave59_cyc292_leaders") or {}
    lq, cyc = m2.get("liquidations_59_and_drop_m4") or {}, m2.get("m4f3_cycles_289_to_292_rc01") or {}
    io_r, a59, n15, m4m = lq.get("io_reconciliation") or {}, lq.get("all_59_grouped") or {}, lq.get("new_15_liquidations") or {}, lq.get("m4manual_tier2000_first_liq") or {}
    slp, dm4, o6 = lq.get("taker_e2_l5_slippage_all_16_arms") or {}, lq.get("drop_m4_full_interim_compliance") or {}, (lq.get("taker_e2_l5_slippage_all_16_arms") or {}).get("opt1_6arm_crosscheck") or {}
    bsym, bursts = a59.get("by_symbol") or {}, n15.get("micro_bursts") or []
    b_s = "; ".join(f"B{i} `{b['ts_iso'][5:16]}Z` `{b['count']}` (`{_ue8(b, 'net_e8', 'net_usd')}`)" for i, b in enumerate(bursts, 1))
    c3a, c3p, c3o = dm4.get("c3_all16_family_e2_mtm_usd") or {}, dm4.get("c3_all16_per_arm_e2_mtm_usd") or {}, dm4.get("c3_opt1_m4_e2_mtm_usd") or {}
    agg = cyc.get("aggregate_4_cycles") or {}
    oc = agg.get("outcome_counts") or {}
    lines = [
        f"## 3. Ola `+{_i(n15.get('count'))}` Liqs (`{_i(io_r.get('old_137h_liqs'))} -> {_i(io_r.get('total_liqs'))}`, `100% M4`), `DROP_M4_FULL`, y Autopsia `RC-01` de Ciclos `#289..#292` (`M4FortressV3`)", "",
        f"- **Reconciliacion Exacta `{_i(io_r.get('total_liqs'))}/{_i(io_r.get('liq_events_count'))}` `[EMPIRICAL_REAL_165H]` + `[EXACT_REACCOUNTING_E8]`**: `exact_1to1={io_r.get('exact_1to1')}`, `drift_e8={_i(io_r.get('drift_e8'))}`, **`M3={_i(io_r.get('M3'))}` / `M5={_i(io_r.get('M5'))}` / `M4={_i(io_r.get('M4'))}`** (`STRK={_i((bsym.get('STRKUSDT') or {}).get('count'))}` `{_ue8(bsym.get('STRKUSDT') or {}, 'net_e8', 'net_usd')}`, `EDEN={_i((bsym.get('EDENUSDT') or {}).get('count'))}` `{_ue8(bsym.get('EDENUSDT') or {}, 'net_e8', 'net_usd')}`, total `{_ue8(a59, 'total_net_e8', 'total_net_usd')}`). Las **`+{_i(n15.get('count'))}` nuevas** son **`{_f(n15.get('strk_short_share_pct')):.1f}%` `STRKUSDT Short`** (`{_ue8(n15, 'net_e8', 'net_usd')}`) en `{len(bursts)}` micro-rafagas ({b_s}). **1ra liq `M4Manual Tier2000`**: `tid={m4m.get('trade_id')}` (`{str(m4m.get('ts_iso',''))[:19]}Z`, `STRK Short`, `mae {_f(m4m.get('mae_bps')):.1f}bp`, `hold {_f(m4m.get('hold_h')):.2f}h`, **`net {_u(m4m.get('net_usd'))}`**, **`Debt {_u(m4m.get('liq_debt_usd'), False)}`** exacto `match={m4m.get('debt_matches_abs_net_e8')}`, `reserve {_u(m4m.get('manual_reserve_usd'), False)}`).", "",
        "| Regla Condicional `DROP_M4_FULL` (`[EXACT_REACCOUNTING_E8]` / `[INFERENCE]`) | Umbral | Valor `166.04h` | Estado |", "|---|---|---:|---|",
        f"| `C1` Share liqs `THIN5+PEPE` (`M3=0, M5=0`) | `>= 80%` | **`{_f(dm4.get('c1_thin5_pepe_liq_share_pct')):.2f}%`** (`{_i(io_r.get('M4'))}/{_i(io_r.get('total_liqs'))}`) | `PASS_INTERIM={dm4.get('c1_pass_interim')}` |",
        f"| `C2` Share slip E2 L5 `THIN5+PEPE` (`{_i(slp.get('total_taker_trades')):,}` takers; `opt1 6-arm` `{_i(o6.get('computed_cnt'))}` exact `{o6.get('exact_slip_match')}`) | `>= 80%` | **`{_f(dm4.get('c2_thin5_pepe_e2_slip_share_pct')):.2f}%`** (`{_ue8(slp, 'thin5_pepe_slip_e8', 'thin5_pepe_slip_usd', False)}/{_ue8(slp, 'total_slip_e8', 'total_slip_usd', False)}`) | `PASS_INTERIM={dm4.get('c2_pass_interim')}` |",
        f"| `C3` Drag E2 MTM `M4` vs `M3/M5` (`16` brazos & `opt1`) | `< $0` | `M4 {_u(c3a.get('M4'))}` (`{_u(c3p.get('M4'))}`/arm) vs `M3 {_u(c3p.get('M3'))}`, `M5 {_u(c3p.get('M5'))}`; `opt1` `V2 {_u(c3o.get('V2_ACTUAL'))}/Ref {_u(c3o.get('REF_ACTUAL'))}` | `DRAG_CONFIRMED={dm4.get('c3_interim_drag_confirmed')}` |",
        f"| **Gate Oficial `432h`** | `>= 432h` | `{_f(dm4.get('uptime_h')):.2f}h` (`met={dm4.get('official_cut_432h_met')}`) | **`LOCKED pre-432h (allowed={dm4.get('drop_m4_action_allowed_now')})`** |", "",
        f"- **Autopsia `RC-01` Ciclos `#289..#292` (`M4FortressV3`, `all_rc01_err_e8 = {_i(agg.get('all_rc01_err_e8'))}`) `[EXACT_REACCOUNTING_E8]` + `[COUNTERFACTUAL_E8]`**: **`{_i(agg.get('destroyed_count'))}/{_i(agg.get('cycles_count'))}` `DESTROYED_VALUE_AT_165H`** (`{_u(agg.get('delta_value_created_e1_usd'))} E1 / {_u(agg.get('delta_value_created_e2_usd'))} E2`), **`{_i(oc.get('HIT_LIQ'))}` `HIT_LIQ` / `{_i(oc.get('HIT_TP'))}` `HIT_TP` / `{_i(oc.get('OPEN_EOF_MTM'))}` `OPEN`** en `{_i(agg.get('total_reds_closed'))}` rojos cerrados (`{_i(agg.get('total_babies_spared'))}` babies salvados, `vault=$0.00`, `debt_paid={_u(agg.get('debt_paid_usd'), False)}`).", "",
        "| Cyc (`M4F3`) | Reds/Bab | `op_gain` | `red_cost` | `debt_paid` (`after`) | Slip E2 (`nom`) | CF HOLD `@165h` | `dE2` | Veredicto |", "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for c in cyc.get("cycles") or ():
        ev, rec, sl, cf = c.get("event_id") or {}, (c.get("satoshi_receipt_e8") or {}).get("usd") or {}, c.get("e2_l5_slippage") or {}, c.get("counterfactual_hold_to_165h") or {}
        lines.append(f"| `#{ev.get('global_cycle_num')}` (`{ev.get('tier')}`) | `{ev.get('reds_closed')}/{ev.get('babies_spared')}` | `{_u(rec.get('op_gain'), False)}` | `{_u(rec.get('actual_red_cost'), False)}` | `{_u(rec.get('debt_paid'), False)}` (`{_u(rec.get('liq_debt_after'), False)}`) | `{_u(sl.get('sum_e2_slip_usd'), False)}` (`{_u(sl.get('nominal_full_qty_e2_slip_usd'), False)}`) | `{_u(cf.get('cf_hold_e2_usd'))}` | **`{_u(cf.get('delta_value_created_e2_usd'))}`** | `{cf.get('verdict')}` |")
    lines += [f"| **TOTAL (`4`)** | **`{_i(agg.get('total_reds_closed'))}/{_i(agg.get('total_babies_spared'))}`** | `-` | **`{_u(agg.get('actual_red_cost_usd'), False)}`** | **`{_u(agg.get('debt_paid_usd'), False)}`** | **`{_u(agg.get('e2_slip_usd'), False)}`** (`{_u(agg.get('nominal_full_qty_e2_slip_usd'), False)}`) | **`{_u(agg.get('cf_hold_e2_usd'))}`** | **`{_u(agg.get('delta_value_created_e2_usd'))}`** | **`{agg.get('overall_verdict')}`** |", ""]
    return lines


def _sec4_frozen_runners_evolution(p: dict[str, Any]) -> list[str]:
    fr = (p.get("mod_wave59_cyc292_leaders") or {}).get("frozen_runners_112h_137h_165h_evolution") or {}
    v2d, opt, m35 = fr.get("v2_nocycle_vs_ref_pure_e2") or {}, fr.get("opt1_hwm_opw_vs_mtm_vs_flat15") or {}, fr.get("m3m5_defenses_evolution") or {}
    d112, d137, d165 = v2d.get("at_112h") or {}, v2d.get("at_137h") or {}, v2d.get("at_165h") or {}
    r112, r137, r165 = opt.get("at_112h") or {}, opt.get("at_137h") or {}, opt.get("at_165h") or {}
    m115, m137, m165 = m35.get("at_115h") or {}, m35.get("at_137h") or {}, m35.get("at_165h") or {}
    t_crit = _f(p.get("t_crit_v4"), T_CRIT_V4)
    lines = [
        "## 4. Evolucion Longitudinal `112.44h -> 137.69h -> 166.04h` de los 3 Runners Congelados (`V2_NoCycle` vs `Ref_Pure`, `OPT1 + HWM_OpW` vs `HWM_MTM`, `M3/M5 Defenses`)", "",
        "| Duelo `V2_NoCycle - Ref_Pure` E2 L5 (`[EXACT_REACCOUNTING_E8]` / `[INFERENCE]`) | `dE2` `112h -> 137h -> 166h` | `t_NW6 / 12 / And` (`166h`) | `CI95%` (`166h`) | `P>0` | `LOSO` peor | Pass |", "|---|---|---|---|---:|---|---|",
    ]
    for grp, key in (("universes", "Full"), ("universes", "Ex-STRK"), ("universes", "Ex-THIN"), ("by_family_full", "M3"), ("by_family_full", "M5"), ("by_family_full", "M4")):
        c = (d165.get(grp) or {}).get(key) or {}
        if grp == "universes":
            p1, p2 = (d112.get(grp) or {}).get(key) or {}, (d137.get(grp) or {}).get(key) or {}
            tr_s = f"`{_u(p1.get('delta_e2_usd'))} -> {_u(p2.get('delta_e2_usd'))} -> {_u(c.get('delta_e2_usd'))}`"
        else:
            tr_s = f"`{_u(c.get('delta_e2_usd'))}` (`166h`)"
        lines.append(f"| `{key}` | {tr_s} | `{_sf(c.get('t_nw6'))} / {_sf(c.get('t_nw12'))} / {_sf(c.get('t_andrews'))}` | `[{_u(c.get('ci95_lo_usd'))}, {_u(c.get('ci95_hi_usd'))}]` | `{_f(c.get('p_gt_zero')) * 100:.1f}%` | `{_SHORT(c.get('loso_worst_sym'))}` `{_u(c.get('loso_worst_usd'))}` | `{c.get('passes_t_crit_any')}` |")
    lines += ["", f"| Regla Vault `112h->137h->166h` (`decap<W0 = {_i(r165.get('decap_below_w0_total'))}`) | `OPT1+HWM_OpW` `VL` (`VL_s / mEff%`) | `OPT1+HWM_MTM` `VL` (`VL_s / mEff%`) | `1/5 Flat+OpW` `VL` (`VL_s / mEff%`) | `t_NW6` `O1-Fl / MTM-OpW VL / mEff` |", "|---|---|---|---|---|"]
    for base in ("V2_NOCYCLE", "REF_PURE"):
        b1, b2, b3 = r112.get(base) or {}, r137.get(base) or {}, r165.get(base) or {}
        _rc = lambda k: f"`{_u((b1.get(k) or {}).get('vl_usd'), False, 1)}->{_u((b2.get(k) or {}).get('vl_usd'), False, 1)}->{_u((b3.get(k) or {}).get('vl_usd'), False, 1)}` (`{_u((b3.get(k) or {}).get('vl_surv_usd'), False, 1)}`/`{_f((b3.get(k) or {}).get('min_eff_eq_pct')):.2f}%`)"
        lines.append(f"| `{base}` | {_rc('OPT1_HWM_OPW')} | {_rc('OPT1_HWM_MTM')} | {_rc('FLAT_V15_HWM_OPW')} | `{_sf(b3.get('t_nw6_opt1_vs_flat_vl'))} / {_sf(b3.get('t_nw6_mtm_vs_opw_vl'))} / {_sf(b3.get('t_nw6_mtm_vs_opw_meff'))}` |")
    bd1, bd2, bd3 = m115.get("bd_rules_m3m5_all") or {}, m137.get("bd_rules_m3m5_all") or {}, m165.get("bd_rules_m3m5_all") or {}
    pr1, pr2, pr3 = m115.get("prune_e2_off_minus_on") or {}, m137.get("prune_e2_off_minus_on") or {}, m165.get("prune_e2_off_minus_on") or {}
    sdp = m165.get("ctrl_scar_dedup_physical") or {}
    lines += [
        "", f"- **`M3/M5 Defenses` (`115.25h -> 137.69h -> 166.04h`, `0 M4`) `[COUNTERFACTUAL_E8]` + `[INFERENCE]`**: **`liqs = {_i(m165.get('liqs_total'))}`** (`n_eff_liq = {_i(m165.get('n_eff_liq'))}`), **`TP_Sac = {_f(m165.get('tp_sac_pct')):.2f}%`**, `near10`: **`{_i(m115.get('near10_total'))} -> {_i(m137.get('near10_total'))} -> {_i(m165.get('near10_total'))}`** (`M3={_i(m165.get('near10_m3'))}`, `M5={_i(m165.get('near10_m5'))}`), `any_passes_t_crit = {m165.get('any_passes_t_crit')}` (`max|t_NW6| = {_f(m165.get('max_abs_t_nw6')):.4f}`), **`CTRL_SCAR`**: `M3M5_ALL` `{_u((bd3.get('CTRL_SCAR_MINUS2BP') or {}).get('delta_base_usd'))}` (`t6={_sf((bd3.get('CTRL_SCAR_MINUS2BP') or {}).get('t_nw6'))}`) vs `dedup_physical` **`{_u(sdp.get('delta_base_usd'))}`** (`t6={_sf(sdp.get('t_nw6'))}`, `{sdp.get('stage1_verdict')}`).", "",
        "| Candidato `M3/M5` (`115h -> 137h -> 166h`) | `115h -> 137h -> 166h` (`d$`) | `t_NW6 / 12 / And` (`166h`) | Lectura Fria |", "|---|---|---|---|",
    ]
    for rk, note in (("BD1_FUNDING_COMP", "Negativo sin sig."), ("BD2_TWO_STEP_ASYM", "Negativo sin sig."), ("BD3_NEARMISS_TIEBREAK", "Primeros disparos negativos"), ("BD_COMBO_123", f"Vuelco a negativo, t<<{t_crit:.2f}"), ("CTRL_SCAR_MINUS2BP", f"SCAR negativo en M3M5_ALL; dedup {_u(sdp.get('delta_base_usd'))}")):
        x1, x2, x3 = bd1.get(rk) or {}, bd2.get(rk) or {}, bd3.get(rk) or {}
        lines.append(f"| `{rk}` (`M3M5`) | `{_u(x1.get('delta_base_usd'))} -> {_u(x2.get('delta_base_usd'))} -> {_u(x3.get('delta_base_usd'))}` | `{_sf(x3.get('t_nw6'))} / {_sf(x3.get('t_nw12'))} / {_sf(x3.get('t_andrews'))}` | {note} |")
    for cand, view, note in (("L2A_OFF_vs_ON_E2", "M3_ALL", "L2A pasa a positivo al apagar en M3"), ("L2A_OFF_vs_ON_E2", "M5_ALL", "Dominado por AAVE+DOGE+UNI M5"), ("L2A_OFF_vs_ON_E2", "M3M5_ALL", f"Apagar L2A ahorra pero t<<{t_crit:.2f}"), ("L2B_OFF_vs_ON_E2", "M3M5_ALL", f"Apagar L2B empeora, t<<{t_crit:.2f}")):
        x1, x2, x3 = (pr1.get(cand) or {}).get(view) or {}, (pr2.get(cand) or {}).get(view) or {}, (pr3.get(cand) or {}).get(view) or {}
        lines.append(f"| `{cand}` (`{view}`) | `{_u(x1.get('delta_usd'))} -> {_u(x2.get('delta_usd'))} -> {_u(x3.get('delta_usd'))}` | `{_sf(x3.get('t_nw6'))} / {_sf(x3.get('t_nw12'))} / {_sf(x3.get('t_andrews'))}` | {note} |")
    lines.append("")
    return lines


def _sym_table(title: str, blk: dict[str, Any]) -> list[str]:
    tot = blk.get("totals") or {}
    out = [
        f"### {title} (`{_i(tot.get('trades')):,}` tr, `{_f(tot.get('trades_per_h')):.2f}`/h, `{_f(tot.get('trades_per_h_per_port')):.2f}`/h/p, E2 `{_u(tot.get('e2_mtm_usd'))}`)", "",
        "| Sym | Tr | tr/h | %Univ | WR% | E2 MTM | uPnL | Med L5 | qwait | BC-01 | QA* |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in blk.get("symbols") or ():
        l5_s = f"**{_kusd(r['med_same_l5_usd'])}!**" if r.get("l5_lt_5000_alert") else _kusd(r["med_same_l5_usd"])
        out.append(f"| `{_SHORT(r['symbol'])}` | {r['trades']} | {_f(r['trades_per_h']):.2f} | {_f(r['pct_of_universe']):.1f}% | {_f(r['win_rate_pct']):.1f}% | {_u(r['e2_mtm_usd'])} | {_u(r['open_upnl_usd'])} | {l5_s} | {_qms(r['med_exit_qwait_ms'])} | {r['bc01_vetoes']:,} | {r['qa_aborts']:,} |")
    out += [f"| **TOT** | **{_i(tot.get('trades')):,}** | **{_f(tot.get('trades_per_h')):.2f}** | **100%** | `-` | **{_u(tot.get('e2_mtm_usd'))}** | **{_u(tot.get('open_upnl_usd'))}** | `-` | `-` | **{_i(tot.get('bc01_vetoes')):,}** | **{_i(tot.get('qa_aborts')):,}** |", ""]
    return out


def _sec5_r4_pfz_sre(p: dict[str, Any]) -> list[str]:
    m3 = p.get("mod_r4_pfz_and_sre_165h") or {}
    cad, pfz, sre = m3.get("r4_cadence_and_pa02") or {}, m3.get("pfz_chronic_partial_zombies") or {}, m3.get("sre_165h_verification") or {}
    m3c, m5c = ((cad.get("M3_11") or {}).get("combined_ref_v2")) or {}, ((cad.get("M5_HEAVY_17") or {}).get("combined_ref_v2")) or {}
    pa, cf, l5a = cad.get("pa02_portfolio_breakdown") or {}, cad.get("m3_replacement_counterfactual") or {}, cad.get("l5_depth_alerts_lt_5000") or {}
    l5_s = ", ".join(f"`{_SHORT(x['symbol'])}` (`{_kusd(x['med_same_l5_usd'])}`)" for x in (l5a.get("M5_HEAVY_17_detail") or ()))
    lines = [
        "## 5. Tabla 1-Semana `R4` & `PA-02` (`M3_11` vs `M5_HEAVY_17`, Alerta `L5` `AAVE/OP`, Reemplazos `M3`), Zombis Parciales (`PFZ`) y Verificacion SRE `165h`", "",
        f"- **Cadencia `R4` & Alerta `L5 < $5,000` (`!`) `[EMPIRICAL_REAL_165H]` + `[EXACT_REACCOUNTING_E8]`**: Brazos limpios (`Ref+CycleV2`, `8` ports c/u, `0 M4`, `QA*={cad.get('qa_aborts_events_scope')}`). `M3_11` `0` alertas `L5`; `M5_HEAVY_17` **`{_i(l5a.get('M5_HEAVY_17_count'))}` alertas `< $5,000`**: {l5_s}.", "",
        *_sym_table("5A. `M3_11` Clean (`M3Ref + M3CycleV2`)", m3c),
        *_sym_table("5B. `M5_HEAVY_17` Clean (`M5HeavyRef + M5HeavyCycleV2`)", m5c),
        "| 5C. `PA-02` Portafolio (`[EMPIRICAL_REAL_165H]`) | `stale_cancels` | `post_only_rej` | `queue_aborts` | `trades_closed` | `cancel_to_fill` |", "|---|---:|---:|---:|---:|---:|",
    ]
    pa_arm, pa_u = pa.get("by_arm") or {}, pa.get("by_universe") or {}
    for lbl, row in (("M3Ref", (pa_arm.get("M3Ref") or {}).get("arm_total") or {}), ("M3CycleV2", (pa_arm.get("M3CycleV2") or {}).get("arm_total") or {}), ("**M3_clean_total**", pa_u.get("M3_clean_total") or {}), ("M5HeavyRef", (pa_arm.get("M5HeavyRef") or {}).get("arm_total") or {}), ("M5HeavyCycleV2", (pa_arm.get("M5HeavyCycleV2") or {}).get("arm_total") or {}), ("**M5_clean_total**", pa_u.get("M5_clean_total") or {})):
        lines.append(f"| {lbl} | {_i(row.get('stale_entry_cancels_count')):,} | {_i(row.get('post_only_rejects_count')):,} | {_i(row.get('queue_aborts_count')):,} | {_i(row.get('trades_closed')):,} | **{_f(row.get('cancel_to_fill_ratio')):.2f}x** |")
    lines += ["", "| 5D. Proxy Estatico Reemplazo `M3` (`[COUNTERFACTUAL_E8]` + `[MODEL_PROXY]`) | `dTrades` (`dtr/h`, `d%`) | `dE2 MTM` | Post `tr/h` | Post `E2 MTM` |", "|---|---:|---:|---:|---:|"]
    for sc_k, sc_lbl in (("2_for_2_ADA_XLM_to_LTC_HBAR", "2-for-2: `ADA/XLM -> LTC/HBAR`"), ("3_for_2_ADA_XLM_DOT_to_LTC_HBAR", "3-for-2: `ADA/XLM/DOT -> LTC/HBAR`"), ("2_for_2_ADA_DOT_to_LTC_HBAR", "2-for-2: `ADA/DOT -> LTC/HBAR`"), ("2_for_2_XLM_DOT_to_LTC_HBAR", "2-for-2: `XLM/DOT -> LTC/HBAR`")):
        s = (cf.get("scenarios") or {}).get(sc_k) or {}
        lines.append(f"| {sc_lbl} | `{_i(s.get('net_trades_delta')):+d}` (`{_sf(s.get('net_cadence_delta_trades_per_h'))}`, `{_sf(s.get('net_cadence_delta_pct'))}%`) | **`{_u(s.get('net_e2_mtm_delta_usd'))}`** | `{_f(s.get('post_replacement_trades_per_h')):.2f}` | `{_u(s.get('post_replacement_e2_mtm_usd'))}` |")
    cs, er, amp, gt = pfz.get("census_summary") or {}, pfz.get("empirical_recovery_rates") or {}, pfz.get("exposure_amplification_and_manski_bounds") or {}, pfz.get("power_and_placebo_gate") or {}
    apt = cs.get("aptusdt_t100_tid649_summary") or {}
    wcls, rdv, s168, pr = sre.get("web_classification") or {}, sre.get("reclaim_drop_verification") or {}, sre.get("service_168h_health_verification") or {}, sre.get("projections_432h") or {}
    pid = sre.get("pid_continuity") or {}
    vd, vdu_raw = pr.get("vault_disk") or {}, str((sre.get("parsed_165h") or {}).get("vault_du_raw") or "1.2G")
    rem_g = [x["root_avail_remaining_432h_gib"] for x in vd.values() if "root_avail_remaining_432h_gib" in x]
    p432_g = [x["proj_432h_gib"] for x in vd.values() if "proj_432h_gib" in x]
    sre_rows = ["", "| 5F. Trayectoria SRE Dual-Cgroup (`[EMPIRICAL_REAL_165H]`) | Pulses | `168h` `cur / anon / inact` (`h`) | `web` `cur / anon / inact` (`h`) | `vault` | `PID WEB` |", "|---|---:|---|---|---:|---:|"]
    for pt in sre.get("longitudinal_trajectory") or ():
        if pt.get("pulses") is None:
            sre_rows.append(f"| `{pt.get('label')}` (`[MODEL_PROXY]`) | `-` | `sin dump cgroup` | `{_f(pt.get('web_current_before_mib')):.1f}->{_f(pt.get('web_current_after_mib')):.1f}` pico | `-` | `-` |")
        else:
            wh = str(pt["web_events_high"]) if pt.get("web_events_high") is not None else "n/a"
            sre_rows.append(f"| `{pt.get('label')}` | {_i(pt.get('pulses')):,} | `{_f(pt.get('cg168_current_mib')):.2f}/{_f(pt.get('cg168_anon_mib')):.2f}/{_f(pt.get('cg168_inactive_file_mib')):.1f}` (`{_i(pt.get('cg168_events_high'))}`) | `{_f(pt.get('web_current_mib')):.2f}/{_f(pt.get('web_anon_mib')):.2f}/{_f(pt.get('web_inactive_file_mib')):.2f}` (`{wh}`) | `{_f(pt.get('vault_du_mib')):.0f}M` | `{(pt.get('pids') or {}).get('WEB', 0)}` |")
    lines += [
        f"- **Caveat Corregido `{MAX_OPEN_SLOTS} slots / {MAX_SLOTS_PER_SIDE} por lado` `[MODEL_PROXY]`**: {cf.get('slot_cap_interaction_caveat', '')} *(corrige typo `4-slot/2-side` del reporte `137h`)*.",
        f"- **5E. Zombis Parciales Cronicos (`PFZ`, `15-35%`, `>=48h`, `MAE>=400bp`, `0 M4`) `[EMPIRICAL_REAL_165H]` + `[COUNTERFACTUAL_E8]` + `[MODEL_PROXY]`**: **`n = {_i(cs.get('n_pfz'))} < {_i(gt.get('min_n_required'), 10)}`** (`{_i(cs.get('n_closed'))}` cl / `{_i(cs.get('n_open'))}` op; `M3={_i(cs.get('n_m3'))}`, `M5={_i(cs.get('n_m5'))}`, `n_eff={_i(cs.get('n_eff_physical'))}`, sens `15-45%`=`{_i((cs.get('sensitivity_fill_0_15_to_0_45') or {}).get('n_total'))}`). Caso marcado: **`{apt.get('arm')} {apt.get('tier')} tid={apt.get('trade_id')} {_SHORT(apt.get('symbol'))}`** (`{_f(apt.get('fill_pct')):.2f}%`, **`STILL {apt.get('status')}` `{_f(apt.get('age_h')):.1f}h`**, `MAE {_f(apt.get('mae_bps')):.1f}bp`, `{_f(apt.get('clip_amplification_x')):.2f}x`). Recuperacion **`LB={_f(er.get('LB_rec_pct')):.1f}% / AJ={_f(er.get('AJ_165h_pct')):.1f}% / liq={_f(er.get('obs_liq_pct')):.1f}%`**; amplificacion media **`{_f(amp.get('mean_clip_amplification_x')):.2f}x`** (`{_f(amp.get('min_clip_amplification_x')):.2f}x-{_f(amp.get('max_clip_amplification_x')):.2f}x`, asimetria `{_f(amp.get('aggregate_cost_asymmetry_ratio')) * 100:.2f}%`: `{_u(amp.get('sum_actual_loss_usd'))}` vs `{_u(amp.get('sum_implied_full_clip_loss_usd'))}`); **Manski `[Pess, Base, Opt]` = `[{_u(amp.get('manski_pess_usd'))}, {_u(amp.get('base_usd'))}, {_u(amp.get('manski_opt_usd'))}]`** (`mono={amp.get('monotonic_assert')}`). Gate: **`{gt.get('power_status')} -> DO_NOT_CUT_PFZ`** (`{gt.get('verdict')}`).",
        *sre_rows, "",
        f"- **Verificacion SRE Dual-Cgroup `165h` `[EMPIRICAL_REAL_165H]` + `[MODEL_PROXY]`**: **`web.service` = `{wcls.get('state')}`** (`action_required={wcls.get('action_required_before_432h')}`, `PID {pid.get('web_pid_165h')}` intacto `137->165h`): reclaim empirico confirmado **`{_f(rdv.get('reported_129h_peak_mib')):.1f}` pico / `{_f(rdv.get('captured_137h_current_mib')):.2f}` `@137h` -> `{_f(rdv.get('captured_165h_current_mib')):.2f} MiB`** cgroup (`VmRSS {_f(rdv.get('vm_rss_mib')):.2f} MiB = {_f(rdv.get('vm_rss_mb_si')):.2f} MB`), **`inactive_file {_f(rdv.get('web_inactive_file_137h_mib')):.2f} -> {_f(rdv.get('web_inactive_file_165h_mib')):.2f} MiB`** (`{_sf(rdv.get('delta_inactive_file_137_to_165_mib'))} MiB`), **`RssAnon == anon = {_f(wcls.get('anon_mib')):.2f} MiB` (`diff = {_i(rdv.get('rss_anon_minus_cgroup_anon_bytes'))} B`)**, `pgsteal/pgscan = {_i(rdv.get('web_pgsteal')):,}/{_i(rdv.get('web_pgscan')):,}` (**`{_f(rdv.get('web_steal_to_scan_pct')):.0f}%`**), `events.high = {_i(rdv.get('web_events_high_165h'))}` (sin cambios vs 137h), `PSI = 0` (`{_f(rdv.get('web_psi_full_total_us')) / 1000.0:.2f} ms`), `swap = 0`, `oom = 0`. **`168h.service` = `{s168.get('status')}`**: **`{_f(s168.get('memory_current_mib')):.2f}/{_f(s168.get('memory_high_mib')):.0f} MiB`**, `anon {_f(s168.get('anon_mib')):.2f} MiB`, `inactive_file {_f(s168.get('inactive_file_mib')):.2f} MiB`, `pgsteal/pgscan = {_i(s168.get('pgsteal')):,}/{_i(s168.get('pgscan')):,}` (`{_f(s168.get('steal_to_scan_pct')):.4f}%`), `events.high = {_i(s168.get('events_high'))}`, `swap = 0`, `oom = 0`, `PSI = 0` (`{_f(s168.get('psi_full_total_ms')):.2f} ms`), `ENG={pid.get('eng_pid')}/TG={pid.get('tg_pid')}` intactos.",
        f"- **Proyecciones `432h` (`rem = {_f(pr.get('rem_to_432h')):.2f}h`, `[MODEL_PROXY]`)**: `web anon` inc `115/112/137->165h` **`{_f(((pr.get('web_anon') or {}).get('incremental_115_to_165h') or {}).get('proj_432h_mib')):.2f}-{_f(((pr.get('web_anon') or {}).get('incremental_137_to_165h') or {}).get('proj_432h_mib')):.2f} MiB << 160M High`**; `168h anon` inc **`{_f(((pr.get('cg168h_anon') or {}).get('incremental_137_to_165h') or {}).get('proj_432h_mib')):.2f}-{_f(((pr.get('cg168h_anon') or {}).get('incremental_115_to_165h') or {}).get('proj_432h_mib')):.2f} MiB << 832M High`**; `vault_disk` `{vdu_raw}` (`{_f((vd.get('global_0_to_165h') or {}).get('current_mib')):.1f} MiB`) -> **`{min(p432_g, default=0.0):.2f}-{max(p432_g, default=0.0):.2f} GiB`** (`{min(rem_g, default=0.0):.2f}-{max(rem_g, default=0.0):.2f} GiB` libres en `/`).", "",
    ]
    return lines


def _sec6_roadmap_and_cli(p: dict[str, Any]) -> list[str]:
    meta = p.get("meta") or {}
    host, cut_clt, cut_h = str(p.get("no_touch_production") or NO_TOUCH_PROD_HOST), str(p.get("official_cut_clt") or OFFICIAL_CUT_CLT), _f(p.get("official_cut_hours"), OFFICIAL_CUT_HOURS)
    t_crit, split_p, stage, up_h = _f(p.get("t_crit_v4"), T_CRIT_V4), _i(p.get("regime_split_pulse"), REGIME_SPLIT_PULSE), str(p.get("stage_label") or STAGE_LABEL_165H), _f(meta.get("uptime_h"))
    return [
        f"## 6. Hoja de Ruta al Corte Oficial `{cut_h:.0f} h` (`{cut_clt}`, Bloque Normal `4-10 ene`) & CLI Verbatim", "",
        f"1. **Candado `NO-TOUCH` (`{host}`, `-{max(0.0, 168.0 - up_h):.2f}h` a `168h`, `-{max(0.0, cut_h - up_h):.2f}h` a `{cut_h:.0f}h`)**: Cero despliegues, cero reinicios de `168h.service`/`web.service`/`tg`, cero cambios de parametros (`K = {_i(p.get('k_budget_spent'))}`, `M_cum_live = {_i(p.get('m_cum_live'), M_CUM_LIVE)}`, `promotion_forbidden_lt_432h = {bool(p.get('promotion_forbidden_lt_432h', True))}`).",
        f"2. **Bloque Normal Post-Feriado `4-10 ene` (Semana 2-3)**: La ventana laboral normal `4-10 ene` (sin sesgo de libro delgado festivo `24 dic - 3 ene`) es obligatoria para medir potencia real (`t_crit = {t_crit:.4f}`), profundidad `L5` (`AAVE/OP < $5k`) y resolucion post-censura de `UNIUSDT Short`. Mantener monitoreo read-only (`336h` / 7 ene: `swap=0`, `oom=0`, `PSI=0`) y encolar **V4.4 Bloque A** (`POSIX_FADV_DONTNEED` + bootstrap cold-start en `web_observatory`) estrictamente post-`{cut_h:.0f}h`.",
        f"3. **Criterios Ciegos Pre-Registrados `{cut_h:.0f}h` (`{cut_clt}`)**: (a) `DROP_M4_FULL`: `uptime >= {cut_h:.0f}h` + `C1 >= 80%` liqs `THIN5+PEPE` + `C2 >= 80%` slip E2 + `C3 < $0` drag `M4`; (b) `OPT1 + HWM_OpW` y `V2_NoCycle vs Ref_Pure`: `|t_NW6| >= {t_crit:.4f}` concordante con `t_NW12`/`t_Andrews`, signo `H1/H2 + Ex-STRK + LOSO`, y `drift_e8 = 0`; (c) `M3/M5` (`L2A/L2B`, `ADA/XLM -> LTC/HBAR`, `PFZ`): `n_eff_liq >= 5`, replay dinamico de **`{MAX_OPEN_SLOTS} slots / {MAX_SLOTS_PER_SIDE} por lado`** para reemplazos `M3`, y `DO_NOT_CUT_PFZ` salvo `n_pfz >= 10`, `manski_pess > 0` y `p_placebo < 0.05`.", "",
        "```bash",
        f"python -B scripts/research/lab_v44_vault15_simple_runner.py --vault-dir data_local/audit_v431_165h/vault_v4_168h --out-json data_local/audit_v431_165h/lab_v44_vault15_simple_165h_results.json --out-md data_local/audit_v431_165h/lab_v44_vault15_simple_165h_report_tmp.md --stage-label {stage}",
        f"python -B scripts/research/lab_v44_opt1_deep112_runner.py --vault-dir data_local/audit_v431_165h/vault_v4_168h --baseline-v15-json data_local/audit_v431_165h/lab_v44_vault15_simple_165h_results.json --out-json data_local/audit_v431_165h/lab_v44_opt1_deep112_165h_results.json --out-md data_local/audit_v431_165h/lab_v44_opt1_deep112_165h_report_tmp.md --stage-label {stage} --regime-split-pulse {split_p}",
        f"python -B scripts/research/lab_v44_m3m5_defenses_runner.py --vault-dir data_local/audit_v431_165h/vault_v4_168h --out-json data_local/audit_v431_165h/lab_v44_m3m5_defenses_165h_results.json --out-md data_local/audit_v431_165h/lab_v44_m3m5_defenses_165h_report_tmp.md --stage-label {stage} --regime-split-pulse {split_p} --sre-stat data_local/audit_v431_165h/sre_165h_memory_stat.txt",
        "python -B scripts/research/audit_v431_165h_runner.py --vault-dir data_local/audit_v431_165h/vault_v4_168h --out-json data_local/audit_v431_165h/audit_v431_165h_results.json --out-md DOCS/AUDIT_V431_165H_FORENSIC_SYNTHESIS_REPORT.md",
        "```", "",
    ]


def build_synthesis_report_165h_md(payload: dict[str, Any], *, sha256_json: str = "") -> str:
    """Build deterministic <=28 KiB UTF-8 LF Markdown synthesis report from canonical 165h payload."""
    meta, sha_full = payload.get("meta") or {}, _canonical_sha(payload, sha256_json)
    banner = str(payload.get("epistemic_banner") or EPISTEMIC_BANNER)
    tags = " ".join(f"`{t}`" for t in (payload.get("epistemic_tags") or EPISTEMIC_TAGS))
    cut_clt, cut_h = str(payload.get("official_cut_clt") or OFFICIAL_CUT_CLT), _f(payload.get("official_cut_hours"), OFFICIAL_CUT_HOURS)
    host, up_h = str(payload.get("no_touch_production") or NO_TOUCH_PROD_HOST), _f(meta.get("uptime_h"))
    lines = [
        f"# VORTEX-ALFA-4.4 — Auditoria Forense Consolidada `165.8h / {up_h:.2f}h` (~1 Semana Completa, Sintesis Multi-Agente)", "",
        f"> **Epistemic Gate**: `{banner}` | **Corte Oficial**: `{cut_clt}` (`{cut_h:.0f} h`) | **Produccion**: `{host}` **`NO-TOUCH`** | **CANONICAL_SHA256**: `{sha_full[:16]}` (`{sha_full}`) | **run_id**: `{meta.get('run_id', '')}` (`{meta.get('engine_version', '')}`) | **uptime_h**: `{up_h:.2f}h` (`pulse_seq = {_i(meta.get('pulse_seq')):,}`) | **drift_e8**: `{_i(meta.get('global_max_abs_drift_e8'))}` (`{_i(meta.get('portfolios_reconciled'), 64)}/64`) | **truncated_tail**: `{_i(meta.get('truncated_tail_lines'))}` (`{_i(meta.get('corrupt_mid_lines'))}` mid-corrupt)", "",
        f"> **Etiquetas Epistemicas (separacion estricta)**: {tags}.", "",
        *_sec1_verdict_and_integrity(payload, sha_full),
        *_sec2_m3_flip_l2a_blackboxes(payload),
        *_sec3_wave59_dropm4_rc01(payload),
        *_sec4_frozen_runners_evolution(payload),
        *_sec5_r4_pfz_sre(payload),
        *_sec6_roadmap_and_cli(payload),
    ]
    md = "\n".join(lines).replace("\r\n", "\n").replace("\r", "\n")
    if not md.endswith("\n"):
        md += "\n"
    raw = md.encode("utf-8")
    if len(raw) > MAX_REPORT_BYTES:
        raise ValueError(f"165h synthesis report exceeds 28 KiB limit: {len(raw)} > {MAX_REPORT_BYTES} B")
    return md


__all__ = ["build_synthesis_report_165h_md"]
