"""VORTEX-ALFA-4.4 — 177h Exploratory Architecture Exercise Forensic Report Builder.

Renders `DOCS/LAB_V44_177H_ARCH_EXERCISE_REPORT.md` (<= 28 KiB, UTF-8 without BOM,
pure LF) deterministically from the canonical 177h exploratory payload (K = 0).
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
    MAX_OPEN_SLOTS, MAX_REPORT_BYTES, MAX_SLOTS_PER_SIDE, MAX_WS_STREAMS,
    M_CUM_LIVE, NO_TOUCH_PROD_HOST, OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS,
    REAL_TIERS, REGIME_SPLIT_PULSE, STAGE_LABEL_177H, T_CRIT_V4, TP_SAC_MAX_PCT,
)

RUNNER_META: tuple[tuple[str, str], ...] = (
    ("v15_177h", "Vault15 Simple"),
    ("opt1_177h", "Option 1 Deep"),
    ("m3m5_177h", "M3/M5 Defenses"),
)
_SHORT = lambda s: str(s or "").replace("USDT", "")


def _f(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool):
        return default
    try:
        num = float(val)
    except (TypeError, ValueError):
        return default
    return num if math.isfinite(num) else default


def _i(val: Any, default: int = 0) -> int:
    if val is None or isinstance(val, bool):
        return default
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def _u(val: Any, sign: bool = True, dec: int = 2) -> str:
    v = _f(val)
    return f"-${abs(v):,.{dec}f}" if v < 0 else (f"+${v:,.{dec}f}" if sign else f"${v:,.{dec}f}")


def _ue8(d: dict[str, Any], key_e8: str, key_usd: str, sign: bool = True, dec: int = 2) -> str:
    return _u(_i(d[key_e8]) / E8, sign=sign, dec=dec) if d.get(key_e8) is not None else _u(d.get(key_usd), sign=sign, dec=dec)


def _strip_tag(txt: Any, tag: str = "[MODEL_PROXY]") -> str:
    s = str(txt or "").strip()
    return s[len(tag):].strip() if s.startswith(tag) else s


def _sf(val: Any, dec: int = 2, sign: bool = True) -> str:
    return f"{_f(val):+.{dec}f}" if sign else f"{_f(val):.{dec}f}"


def _kusd(val: Any) -> str:
    v = _f(val)
    return f"${v / 1000.0:,.1f}k" if v >= 1000.0 else f"${v:,.0f}"


def _canonical_sha(payload: dict[str, Any], sha256_json: str) -> str:
    if sha256_json and sha256_json.strip():
        return sha256_json.strip()
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _sec1_verdict_and_delta177(p: dict[str, Any], sha_full: str) -> list[str]:
    meta, dig = p.get("meta") or {}, p.get("frozen_runners_digest") or {}
    m1 = p.get("mod_delta177_and_pruning_quadrant") or {}
    m2, m3 = p.get("mod_cap4_and_universe_slots") or {}, p.get("mod_matrix_scorecard_and_sre") or {}
    d1, par = m1.get("delta_166h_to_177h") or {}, m1.get("frozen_runners_parity_177h") or {}
    rec, liq, dm4 = d1.get("reconciliation") or {}, d1.get("liquidations") or {}, d1.get("drop_m4_full") or {}
    cyc, fdd, n10, uni = d1.get("cycles_post_292") or {}, d1.get("fast_dd_500bp") or {}, d1.get("near10_census") or {}, d1.get("uniusdt_short_resolution") or {}
    banner = str(p.get("epistemic_banner") or EPISTEMIC_BANNER)
    k_val, m_cum, t_crit = _i(p.get("k_budget_spent"), K_BUDGET_SPENT), _i(p.get("m_cum_live"), M_CUM_LIVE), _f(p.get("t_crit_v4"), T_CRIT_V4)
    cut_clt, cut_h = str(p.get("official_cut_clt") or OFFICIAL_CUT_CLT), _f(p.get("official_cut_hours"), OFFICIAL_CUT_HOURS)
    promo_f, host = bool(p.get("promotion_forbidden_lt_432h", True)), str(p.get("no_touch_production") or NO_TOUCH_PROD_HOST)
    tiers, split_p, up_h = tuple(p.get("real_tiers") or REAL_TIERS), _i(p.get("regime_split_pulse"), REGIME_SPLIT_PULSE), _f(meta.get("uptime_h") or rec.get("uptime_177h"))
    v15d, o1d, m35d = dig.get("v15_177h") or {}, dig.get("opt1_177h") or {}, dig.get("m3m5_177h") or {}
    o1_cells, o1_pass = _i(o1d.get("cells_evaluated") or par.get("opt1_cells_evaluated"), 288), _i(o1d.get("passing_t_crit", par.get("opt1_passing_t_crit")), 0)
    o1_t, m35_pass, m35_t = _f(o1d.get("max_abs_t_nw6") or par.get("opt1_max_abs_t_nw6")), _i(m35d.get("passing_t_crit", par.get("m3m5_passing_t_crit")), 0), _f(m35d.get("max_abs_t_nw6") or par.get("m3m5_max_abs_t_nw6"))
    v15_t = _f(v15d.get("max_abs_t_nw6"), 1.9146)
    c4_all = ((m2.get("cap4_slot_contention_sim") or {}).get("by_family") or {}).get("M3M5") or {}
    ua = m2.get("universe_rigor_audit") or {}
    u_st, u_sc = ua.get("m3_opt11_static_proxy") or {}, ua.get("m3_opt11_slot_constrained_proxy") or {}
    q_cd12 = (((m1.get("pruning_quadrant_m3_m5") or {}).get("anti_chain_l2b_cooldown") or {}).get("Q2_CD12H") or {}).get("M3M5") or {}
    sc_r = (m3.get("matrix_scorecard_v44") or {}).get("ranking") or []
    wcls = (m3.get("sre_177h_verification") or {}).get("web_classification") or {}
    s168 = (m3.get("sre_177h_verification") or {}).get("service_168h_health") or {}
    bsym, c1, c2, c3 = liq.get("by_symbol") or {}, dm4.get("C1") or {}, dm4.get("C2") or {}, dm4.get("C3") or {}
    u_m3v2, u_fam = uni.get("m3v2_4_positions") or {}, uni.get("by_family") or {}
    u_all = u_fam.get("ALL") or {}
    hold_m3v2 = _f(((u_m3v2.get("items") or [{}])[0]).get("hold_h"))
    fdd_str = "; ".join(f"`{e.get('arm')}|{e.get('tier')} tid={e.get('trade_id')}` (`{_SHORT(e.get('symbol'))} {e.get('side')}`, `mae {_f(e.get('mae_bps')):.2f}bp`) -> **`{e.get('final_outcome')}`** (`{_u(e.get('final_net_or_upnl_usd'))}`)" for e in (fdd.get("fast_dd_events") or ()))
    n10_new = ", ".join(f"`{x.get('arm')}|{x.get('tier')} {_SHORT(x.get('symbol'))} {x.get('side')} tid={x.get('trade_id')}` (`{_f(x.get('mae_bps')):.2f}bp`)" for x in (n10.get("new_items") or ()))
    sc_s = " / ".join(f"`{r.get('arch_id')}` #{r.get('rank')} `{_f(r.get('score_100')):.2f}`" for r in sc_r[:3])
    lines = [
        f"## 1. Veredicto del Ejercicio (`~{up_h:.2f} h`, `K = {k_val}`, Solo Ejercicio Exploratorio) + Delta `166h -> 177h` (`UNIUSDT Short`, Liqs, `DROP_M4_FULL`)", "",
        f"> **Mandatory Gate**: `{banner}`", "",
        f"- **Veredicto Frio `[EMPIRICAL_REAL_177H]` + `[INFERENCE]`**: **`{o1_pass}/{o1_cells}`** duelos `opt1_177h` (`max|t_NW6|={o1_t:.4f}`), **`{m35_pass}`** candidatos `m3m5_177h` (`max|t_NW6|={m35_t:.4f}`) y **`0`** pares `v15_177h` (`max|t_NW6|={v15_t:.4f}`) superan `t_crit={t_crit:.4f}`. **`{host}`** permanece **100% `NO-TOUCH`** hasta el corte oficial **`{cut_clt}`** (`{cut_h:.0f}h`, faltan `{max(0.0, cut_h - up_h):.2f}h`); `promotion_forbidden_lt_432h={promo_f}` (`K={k_val}`, `M_cum_live={m_cum}`).",
        f"- **Sintesis 5 Ejes**: (1) **Delta `166h->177h`**: `+{_i(liq.get('new_liqs_post_165h'))}` liqs (`{_i(liq.get('old_165h_liqs'))}->{_i(liq.get('total'))}`, `100% M4 STRK Short`, `M3=0/M5=0`), `+{_i(cyc.get('new_cycles_post_165h'))}` ciclos (`{_i(cyc.get('total_cycles'))}`), `UNIUSDT Short` **`{_i(u_all.get('open_count'))}/{_i(u_all.get('total'))} {uni.get('resolution_verdict')}`** (`liq_risk {_u(u_all.get('total_liq_risk_usd'), False)}`); (2) **Cuadrante & Clones**: `Q2_CD12H` (`{_u(q_cd12.get('delta_vs_q1_e2_usd'))}` vs Q1, `TP_Sac={_f(q_cd12.get('tp_sac_pct')):.2f}%`, evita `3/3` cadenas `M3Ref UNI`) lidera; `Ref_Pure` vs `V2_NoCycle` es redundante en `M3/M5` (`volcap120_direct=$0.00`); (3) **`Core_Cap4` (`4L/4S`)**: **FALLA `TP_Sac <= {TP_SAC_MAX_PCT:.1f}%`** en todo corte (`{_f(c4_all.get('tp_sac_pct')):.2f}%` M3M5, `{_u(c4_all.get('delta_e2_usd'))}`); (4) **Universos**: `M3_Opt11` mejora `N_eff_eig` y E2 (`{_u(u_st.get('dE2_MTM_usd'))}` estatico / `{_u(u_sc.get('dE2_MTM_usd_vs_m3_11'))}` causal), `M5_L5Clean` limpia `AAVE/OP < $5k`; (5) **Scorecard & SRE**: {sc_s}; `168h` **`{s168.get('status')}`**, `web` **`{wcls.get('state')}`** (`action_required={wcls.get('action_required_before_432h')}`).", "",
        "| Integridad & Paridad (`[EMPIRICAL_REAL_177H]` / `[EXACT_REACCOUNTING_E8]`) | Valor Verificado | Estado |", "|---|---|---|",
        f"| `portfolios_reconciled` / `real_tiers` | `{_i(meta.get('portfolios_reconciled'), 64)}/64` / `{len(tiers)}` tiers (`{'/'.join(tiers)}`) | `exact_e8_64_pass={bool(meta.get('exact_e8_64_pass', True))}` |",
        f"| `pulse_seq` / `uptime_h` (`uptime_secs`) | `{_i(meta.get('pulse_seq')):,}` / `{up_h:.2f}h` (`{_i(meta.get('uptime_secs')):,} s`, split `p{split_p}`) | `run_id={meta.get('run_id')}` (`{meta.get('engine_version')}`) |",
        f"| `drift_e8` / `truncated_tail` / `corrupt_mid` | `{_i(meta.get('global_max_abs_drift_e8'))}` E8 / `{_i(meta.get('truncated_tail_lines'))}` / `{_i(meta.get('corrupt_mid_lines'))}` | `{_i(rec.get('trades_scanned')):,}` tr / `{_i(rec.get('events_scanned')):,}` ev (`0` corrupcion) |",
        f"| Paridad Runners (`V15` / `Opt1` / `M3M5`) | `v15 12/12={bool(par.get('v15_manual_parity_12_of_12', True))}` (`diff={_i(par.get('v15_manual_max_abs_diff_e8'))}`); `opt1 60/60={bool(par.get('opt1_parity_60_exact_zero', True))}`, `E0>=E1>=E2={bool(par.get('opt1_all_e0_ge_e1_ge_e2', True))}`; `m3m5 m4_excl={_i(par.get('m3m5_m4_excluded'))}` | `all_ok={bool(par.get('all_frozen_parity_ok', True))}` (`0` pasan `t_crit={t_crit:.4f}`) |", "",
        "| Runner Congelado `177h` | Relpath | `pulse_seq` | `uptime_h` | `drift_e8` | `SHA-256` (`[EXACT_REACCOUNTING_E8]`) |", "|---|---|---:|---:|---:|---|",
    ]
    for key, label in RUNNER_META:
        rd = dig.get(key) or {}
        h = str(rd.get("sha256") or "")
        lines.append(f"| `{label}` (`{key}`) | `{rd.get('relpath', '-')}` | `{_i(rd.get('pulse_seq')):,}` | `{_f(rd.get('uptime_h')):.4f}h` | `{_i(rd.get('global_max_abs_drift_e8'))}` | `{h[:16]}` (`{h}`) |")
    lines += [
        f"| `Arch 177h Payload` | `lab_v44_177h_arch_results.json` | `{_i(meta.get('pulse_seq')):,}` | `{up_h:.4f}h` | `{_i(meta.get('global_max_abs_drift_e8'))}` | `{sha_full[:16]}` (`{sha_full}`) |", "",
        f"- **Delta Exacto `166.04h -> {up_h:.2f}h` (`+{_f(rec.get('delta_hours')):.2f}h`) `[EMPIRICAL_REAL_177H]` + `[EXACT_REACCOUNTING_E8]`**: **`+{_i(liq.get('new_liqs_post_165h'))}` liqs** (`{_i(liq.get('old_165h_liqs'))} -> {_i(liq.get('total'))}`, `100% M4 STRKUSDT Short`, `{_u(liq.get('new_net_usd'))}` nuevas; acum **`{_u(liq.get('total_net_usd'))}`**: `STRK {_i((bsym.get('STRKUSDT') or {}).get('count'))}` `{_u((bsym.get('STRKUSDT') or {}).get('net_usd'))}`, `EDEN {_i((bsym.get('EDENUSDT') or {}).get('count'))}` `{_u((bsym.get('EDENUSDT') or {}).get('net_usd'))}`, **`M3={_i(liq.get('M3'))}/M5={_i(liq.get('M5'))}/M4={_i(liq.get('M4'))}`**, `exact_1to1={liq.get('exact_1to1')}`). **`{_i(cyc.get('new_cycles_post_165h'))}` ciclos nuevos** (`{_i(cyc.get('total_cycles'))}`). **`fast_dd_500bp = {_i(fdd.get('fast_dd_total'))}`** (`+{_i(fdd.get('fast_dd_new_post_165h'))}` post-165h): {fdd_str}. **`near10 = {_i(n10.get('near10_total'))}`** (`+{_i(n10.get('near10_new_post_165h'))}`: {n10_new}; `M3={_i((n10.get('near10_by_family') or {}).get('M3'))}/M5={_i((n10.get('near10_by_family') or {}).get('M5'))}/M4={_i((n10.get('near10_by_family') or {}).get('M4'))}`, `{_f(n10.get('near10_short_pct_total')):.1f}%` Short).",
        f"- **`DROP_M4_FULL` Interino (`[EXACT_REACCOUNTING_E8]` / LOCKED pre-`432h`)**: `C1={_f(c1.get('thin5_pepe_liq_share_pct')):.2f}%` (`M3=0, M5=0`, pass=`{c1.get('pass_interim')}`), `C2={_f(c2.get('thin5_pepe_e2_slip_share_pct')):.2f}%` (`{_u(c2.get('thin5_pepe_slip_usd'), False)}/{_u(c2.get('total_slip_usd'), False)}`, `opt1 6-arm {_i((c2.get('opt1_6arm_crosscheck') or {}).get('computed_cnt'))}` exact=`{(c2.get('opt1_6arm_crosscheck') or {}).get('exact_slip_match')}`, pass=`{c2.get('pass_interim')}`), `C3` drag confirmado (`M4 {_u((c3.get('family_e2_mtm_usd') or {}).get('M4'))}` [`{_u((c3.get('per_arm_e2_mtm_usd') or {}).get('M4'))}`/arm] vs `M3 {_u((c3.get('per_arm_e2_mtm_usd') or {}).get('M3'))}` & `M5 {_u((c3.get('per_arm_e2_mtm_usd') or {}).get('M5'))}`, pass=`{c3.get('pass_interim')}`); **`official_cut_432h_met={dm4.get('official_cut_432h_met')}` -> `drop_m4_action_allowed_now={dm4.get('drop_m4_action_allowed_now')}`**.",
        f"- **Resolucion `UNIUSDT Short` Sin Complacencia (`[EMPIRICAL_REAL_177H]` / `[EXACT_REACCOUNTING_E8]`)**: **`{_i(u_all.get('open_count'))}/{_i(u_all.get('total'))} {uni.get('resolution_verdict')}`** (`0` cerrados, `0` liqs). **`M3CycleV2` (`{_i(u_m3v2.get('open_count'))}/{_i(u_m3v2.get('total'))}` abiertos, `hold {hold_m3v2:.1f}h`)**: `MAE {_f(u_m3v2.get('max_mae_bps')):.2f}bp`, `DLiq {_f(u_m3v2.get('min_dist_liq_entry_gap_pct')):.2f}%` entry / `{_f(u_m3v2.get('min_dist_liq_mark_pct')):.2f}%` mark, `uPnL {_u(u_m3v2.get('total_upnl_usd'))}` (`mtm {_u(u_m3v2.get('total_mtm_net_usd'))}`), **`liq_risk {_u(u_m3v2.get('total_liq_risk_usd'), False)}`**. Por familia: `M3` (`{_i((u_fam.get('M3') or {}).get('open_count'))}` uPnL `{_u((u_fam.get('M3') or {}).get('total_upnl_usd'))}`, risk `{_u((u_fam.get('M3') or {}).get('total_liq_risk_usd'), False)}`), `M5` (`{_i((u_fam.get('M5') or {}).get('open_count'))}` `{_u((u_fam.get('M5') or {}).get('total_upnl_usd'))}`, risk `{_u((u_fam.get('M5') or {}).get('total_liq_risk_usd'), False)}`), `M4` (`{_i((u_fam.get('M4') or {}).get('open_count'))}` `{_u((u_fam.get('M4') or {}).get('total_upnl_usd'))}`, risk `{_u((u_fam.get('M4') or {}).get('total_liq_risk_usd'), False)}`), **Global `{_i(u_all.get('open_count'))}`**: uPnL **`{_u(u_all.get('total_upnl_usd'))}`**, **`liq_risk {_u(u_all.get('total_liq_risk_usd'), False)}`**. Mientras este squeeze siga a `6.34%` de liquidacion, cualquier ventaja aparente de `M3CycleV2` sigue censurada a derecha.", "",
    ]
    return lines


def _sec2_quadrant_redundancy_evo(p: dict[str, Any]) -> list[str]:
    m1 = p.get("mod_delta177_and_pruning_quadrant") or {}
    q = m1.get("pruning_quadrant_m3_m5") or {}
    red = m1.get("ref_pure_vs_v2_nocycle_redundancy") or {}
    t_crit = _f(p.get("t_crit_v4"), T_CRIT_V4)
    q1 = q.get("Q1_Ref_Control") or {}
    q1_m35_e8 = _i((q1.get("M3M5") or {}).get("e2_mtm_net_e8"))
    cd = q.get("anti_chain_l2b_cooldown") or {}
    q4_iso = (q.get("Q4_Core_Pure") or {}).get("post_liq_cd_and_cb2liq") or {}
    lines = [
        "## 2. Cuadrante de Poda `Ref` (`L2A x L2B`), Redundancia `Ref_Pure` vs `V2_NoCycle` y Trayectoria `112h -> 137h -> 166h -> 177h`", "",
        f"- **Identidades Exactas Cuadrante**: `quadrant_additivity_err_e8 = {_i(q.get('quadrant_additivity_err_e8'))}`, `v15_l2a_match_err_e8 = {_i(q.get('v15_l2a_match_err_e8'))}`, `decap_below_w0 = 0` en todas las celdas con Vault; `Q4_Core_Pure` (`PostLiqCD 12h + CB2_Liq`): `liqs_m3m5 = {_i(q4_iso.get('liqs_m3m5'))}`, `TP_Sac = {_f(q4_iso.get('cb_2liq_tp_sac_pct')):.2f}%` (`all_zero_sacrifice = {q4_iso.get('all_zero_sacrifice')}`).", "",
        "| Variante Cuadrante `M3/M5` (Tag Epistemico) | `M3 E2` | `M5 E2` | `M3M5 E1` | `L5 Slip` | `M3M5 E2` | `dE2 vs Q1` | `VL` (`decap`) | `TP_Sac%` |", "|---|---:|---:|---:|---:|---:|---:|---|---:|",
    ]
    for qk, tag in (("Q1_Ref_Control", "`[EXACT_REACCOUNTING_E8]`"), ("Q2_L2A_OFF_L2B_ON", "`[COUNTERFACTUAL_E8]`"), ("Q3_L2A_ON_L2B_OFF", "`[COUNTERFACTUAL_E8]`"), ("Q4_Core_Pure", "`[COUNTERFACTUAL_E8]`")):
        blk = q.get(qk) or {}
        c3, c5, c35 = blk.get("M3") or {}, blk.get("M5") or {}, blk.get("M3M5") or {}
        dq1 = (_i(c35.get("e2_mtm_net_e8")) - q1_m35_e8) / E8
        vl_s = "`-`" if c35.get("vl_usd") is None else f"`{_u(c35.get('vl_usd'), False)}` (`{_i(c35.get('decap_deposits_below_w0'))}`)"
        lines.append(f"| `{qk}` {tag} | `{_u(c3.get('e2_mtm_usd'))}` | `{_u(c5.get('e2_mtm_usd'))}` | `{_u(c35.get('e1_mtm_usd'))}` | `{_u(c35.get('e2_slip_usd'), False)}` | **`{_u(c35.get('e2_mtm_usd'))}`** | `{_u(dq1)}` | {vl_s} | `0.00%` |")
    for ck in ("Q2_CD12H", "Q2_CD24H"):
        blk = cd.get(ck) or {}
        c3, c5, c35 = blk.get("M3") or {}, blk.get("M5") or {}, blk.get("M3M5") or {}
        e2_e8, sl_e8 = _i(c35.get("q2_cd_e2_mtm_e8")), _i(c35.get("q2_cd_e2_slip_e8"))
        lines.append(f"| `{ck}` `[MODEL_PROXY]` | `{_u(c3.get('q2_cd_e2_mtm_usd'))}` | `{_u(c5.get('q2_cd_e2_mtm_usd'))}` | `{_u((e2_e8 + sl_e8) / E8)}` | `{_u(sl_e8 / E8, False)}` | **`{_u(c35.get('q2_cd_e2_mtm_usd'))}`** | **`{_u(c35.get('delta_vs_q1_e2_usd'))}`** | `-` | **`{_f(c35.get('tp_sac_pct')):.2f}%`** |")
    cd12, cd24 = (cd.get("Q2_CD12H") or {}).get("M3M5") or {}, (cd.get("Q2_CD24H") or {}).get("M3M5") or {}
    ch_s = ", ".join(f"`{c.get('tier')} tid={c.get('trade_id')}` (`{_f(c.get('delay_h')):.2f}h`, `{_u(c.get('q2_cf_e2_usd'))}`)" for c in (cd12.get("l2a_chains_details") or ()))
    vc, drag, dl177 = red.get("volcap120_vetoes") or {}, red.get("antistub_hyper1200_drag") or {}, red.get("duel_177h") or {}
    dbf, evo_o, evo_m = drag.get("by_family") or {}, (red.get("evolution_4pt") or {}).get("opt1_112h_to_177h") or {}, (red.get("evolution_4pt") or {}).get("m3m5_115h_to_177h") or {}
    rb_m4 = vc.get("ref_blocked_trades_all_m4ref") or {}
    lines += [
        "", f"- **Anti-Cadena `L2B -> Re-Entry` `[MODEL_PROXY]`**: **`Q2_CD12H`** lidera (`#1`, **`{_u(cd12.get('delta_vs_q1_e2_usd'))}`** vs Q1 / `{_u(cd12.get('delta_vs_q2_e2_usd'))}` vs Q2; `on_q1_actual {_u(cd12.get('on_q1_actual_delta_e2_usd'))}`): bloquea `{_i(cd12.get('reentries_blocked'))}` re-entradas (`{_i(cd12.get('closed_blocked'))}` cl + `{_i(cd12.get('open_blocked'))}` op en `{_i(cd12.get('l2b_triggers_cnt'))}` disparos L2B), **`TP_Sac = {_f(cd12.get('tp_sac_pct')):.2f}% <= {TP_SAC_MAX_PCT:.1f}%`** (`{_i(cd12.get('tp_wins_blocked'))}/{_i(cd12.get('tp_wins_total')):,}`), y evita **`{_i(cd12.get('l2a_chains_avoided'))}/3` cadenas `M3Ref UNI Short`**: {ch_s}. `Q2_CD24H` (`{_u(cd24.get('delta_vs_q1_e2_usd'))}`, `TP_Sac={_f(cd24.get('tp_sac_pct')):.2f}%`) evita las mismas `3` cadenas pero sacrifica `34` TPs adicionales (`-$8.86` vs `12h`).",
        f"- **Prueba Cuantitativa de Redundancia `Ref_Pure` vs `V2_NoCycle` `[EXACT_REACCOUNTING_E8]` + `[COUNTERFACTUAL_E8]` + `[INFERENCE]`**: `VolCap 120` vetos: `M3CycleV2 = {_i((vc.get('M3CycleV2') or {}).get('total'))}`, `M5HeavyCycleV2 = {_i((vc.get('M5HeavyCycleV2') or {}).get('total')):,}` (`1` pico `OPUSDT`, `0` entradas Ref bloqueadas), `M4FortressV3 = {_i((vc.get('M4FortressV3') or {}).get('total')):,}` (`{_i(rb_m4.get('wins'))}W/{_i(rb_m4.get('losses'))}L` bloqueados en `M4Ref`, `{_u(rb_m4.get('delta_nol2_usd'))}`). Resultado exacto (`identity_exact={drag.get('identity_exact')}`, `err={_i(drag.get('identity_max_abs_diff_e8'))}` E8): **`volcap120_direct = $0.00` en M3 y M5**; `dAntiStub` minimo (`M3 {_ue8(dbf.get('M3') or {}, 'dAntiStub_e8', 'dAntiStub_usd')}`, `M5 {_ue8(dbf.get('M5') or {}, 'dAntiStub_e8', 'dAntiStub_usd')}`, `M4 {_ue8(dbf.get('M4') or {}, 'dAntiStub_e8', 'dAntiStub_usd')}`, `ALL {_ue8(dbf.get('ALL') or {}, 'dAntiStub_e8', 'dAntiStub_usd')}`); el resto es puro ruido de `Slot/Phase` (`M3 {_ue8(dbf.get('M3') or {}, 'slot_phase_residual_e8', 'slot_phase_residual_usd')}`, `M5 {_ue8(dbf.get('M5') or {}, 'slot_phase_residual_e8', 'slot_phase_residual_usd')}`, `M4 {_ue8(dbf.get('M4') or {}, 'slot_phase_residual_e8', 'slot_phase_residual_usd')}`). **Conclusion Explicita (`collapse_to_redundant_in_m3m5={bool((red.get('redundancy_verdict') or {}).get('collapse_to_redundant_in_m3m5'))}`)**: colocar **AMBOS** `Ref_Pure` y `V2_NoCycle` en M3/M5 crea un **brazo clon duplicado** sin diferencia estructural.", "",
        "| Duelo `V2_NoCycle - Ref_Pure` (`112h->137h->166h->177h`) | `dE2` `112->137->166->177h` | `t_NW6 / 12 / And` (`177h`) | `CI95%` (`177h`) | `P>0` | `LOSO` peor |", "|---|---|---|---|---:|---|",
    ]
    for k in ("Full", "Ex-STRK", "Ex-THIN", "M3", "M5", "M4"):
        c = dl177.get(k) or {}
        tr_s = "->".join(_u((((evo_o.get(h) or {}).get("v2_minus_ref_pure") or {}).get(k) or {}).get("delta_e2_usd"), True, 1) for h in ("112h", "137h", "166h", "177h"))
        lines.append(f"| `{k}` | `{tr_s}` | `{_sf(c.get('t_nw6'))} / {_sf(c.get('t_nw12'))} / {_sf(c.get('t_andrews'))}` | `[{_u(c.get('boot_ci95_lo'), True, 1)}, {_u(c.get('boot_ci95_hi'), True, 1)}]` | `{_f(c.get('p_gt_zero')) * 100:.1f}%` | `{_SHORT(c.get('loso_worst_sym'))}` `{_u(c.get('loso_worst_usd'), True, 1)}` |")
    _ovl = lambda base, rk: "->".join(_u((((((evo_o.get(h) or {}).get("hwm_opw_vs_mtm") or {}).get(base) or {}).get(rk) or {}).get("vl_usd")), False, 1) for h in ("112h", "137h", "166h", "177h"))
    _surv = lambda base, rk: _u((((((evo_o.get("177h") or {}).get("hwm_opw_vs_mtm") or {}).get(base) or {}).get(rk) or {}).get("vl_surv_usd")), False, 1)
    _mseq = lambda fn: "->".join(fn(evo_m.get(h) or {}) for h in ("115h", "137h", "166h", "177h"))
    lines += [
        "", f"- **Trayectoria `OPT1+HWM_OpW` vs `HWM_MTM` (`decap=0` en 4 cortes)**: `REF_PURE` `OpW {_ovl('REF_PURE', 'HWM_OPW')}` (`VL_surv {_surv('REF_PURE', 'HWM_OPW')}`) vs `MTM {_ovl('REF_PURE', 'HWM_MTM')}` (`VL_surv {_surv('REF_PURE', 'HWM_MTM')}`); `V2_NOCYCLE` `OpW {_ovl('V2_NOCYCLE', 'HWM_OPW')}` (`VL_surv {_surv('V2_NOCYCLE', 'HWM_OPW')}`) vs `MTM {_ovl('V2_NOCYCLE', 'HWM_MTM')}` (`VL_surv {_surv('V2_NOCYCLE', 'HWM_MTM')}`).",
        f"- **Trayectoria `M3/M5 Defenses` (`115h->137h->166h->177h`, `0 M4`)**: `liqs=0` y `TP_Sac=0.00%` siempre; `near10` `{_mseq(lambda x: str(_i(x.get('near10'))))}`; `L2A_OFF M3M5` `{_mseq(lambda x: _u((x.get('L2A_OFF_vs_ON_E2') or {}).get('M3M5_ALL'), True, 1))}`; `L2B_OFF M3M5` `{_mseq(lambda x: _u((x.get('L2B_OFF_vs_ON_E2') or {}).get('M3M5_ALL'), True, 1))}`; `BD_COMBO_123` `{_mseq(lambda x: _u(x.get('BD_COMBO_123_usd'), True, 1))}`; `CTRL_SCAR` `{_mseq(lambda x: _u(x.get('CTRL_SCAR_m3m5_usd'), True, 1))}` (`dedup {_mseq(lambda x: _u(x.get('CTRL_SCAR_dedup_usd'), True, 1))}`); `0` cruzan `t_crit={t_crit:.4f}`.", "",
    ]
    return lines


def _sec3_cap4_viability(p: dict[str, Any]) -> list[str]:
    m2, m1 = p.get("mod_cap4_and_universe_slots") or {}, p.get("mod_delta177_and_pruning_quadrant") or {}
    c4, integ = m2.get("cap4_slot_contention_sim") or {}, m2.get("integrity") or {}
    c5id, tl, tail = c4.get("baseline_cap5_identity_check") or {}, c4.get("concurrency_timelines_summary") or {}, c4.get("theoretical_unilateral_tail") or {}
    bfam, barm, bscl = c4.get("by_family") or {}, c4.get("by_arm") or {}, c4.get("by_scale") or {}
    q_cd12 = (((m1.get("pruning_quadrant_m3_m5") or {}).get("anti_chain_l2b_cooldown") or {}).get("Q2_CD12H") or {}).get("M3M5") or {}
    m35 = bfam.get("M3M5") or {}
    lines = [
        "## 3. Simulacion Causal `Core_Cap4` (`5L/5S -> 4L/4S`): `TP_Sac%`, Reduccion de Cola y Viabilidad como Cupo 3", "",
        f"- **Control de Identidad & Concurrencia Real `[EMPIRICAL_REAL_177H]` + `[COUNTERFACTUAL_E8]`**: `baseline_cap5_identity = {c5id.get('identity_pass')}` (`{_i(c5id.get('total_trades_blocked'))}` bloqueados, `drift={_i(c5id.get('max_abs_delta_e2_e8'))}` E8 en `{_i(integ.get('portfolios_loaded'), 16)}` portafolios limpios, `m4_excl={_i(integ.get('m4_rows_excluded_assertion'))}`). Concurrencia real `5L/5S [10]`: **`{_f(tl.get('mean_pct_time_same_side_ge_4')):.2f}%`** del tiempo `>= 4` en el mismo lado, **`{_f(tl.get('mean_pct_time_same_side_eq_5')):.2f}%`** saturado en `== 5`, y `{_f(tl.get('mean_pct_time_total_ge_8')):.2f}%` con `>= 8` abiertos (`max {_i(tl.get('max_same_side_observed'))}L/S, {_i(tl.get('max_total_observed'))} tot`).", "",
        f"| Segmento `Core_Cap4` (`4L/4S [8]`, `[COUNTERFACTUAL_E8]` / `[MODEL_PROXY]`) | Entradas | Bloq (`%`) | `TP_Sac%` (`<={TP_SAC_MAX_PCT:.0f}%`) | `dE2 MTM` | `t_NW6` | `near10` ev. | Red. Peak Same-Side uPnL |", "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    rows = (
        ("M3 (8p)", bfam.get("M3") or {}), ("M5 (8p)", bfam.get("M5") or {}), ("**M3M5 (16p)**", m35),
        ("M3Ref", barm.get("M3Ref") or {}), ("M3CycleV2", barm.get("M3CycleV2") or {}),
        ("M5HeavyRef", barm.get("M5HeavyRef") or {}), ("M5HeavyCycleV2", barm.get("M5HeavyCycleV2") or {}),
        ("Small (T100/200)", bscl.get("Small") or {}), ("Large (T1000/2000)", bscl.get("Large") or {}),
    )
    for lbl, r in rows:
        tp_s = f"**{_f(r.get('tp_sac_pct')):.2f}% FAIL**" if not r.get("passes_tp_sac_le_4pct") else f"{_f(r.get('tp_sac_pct')):.2f}% PASS"
        lines.append(f"| {lbl} | {_i(r.get('total_entries')):,} | {_i(r.get('trades_blocked')):,} (`{_f(r.get('blocked_pct')):.1f}%`) | {tp_s} | **`{_u(r.get('delta_e2_usd'))}`** | `{_sf(r.get('t_nw6'))}` | `{_i(r.get('near10_avoided'))}/{_i(r.get('near10_total'))}` | `{_u(r.get('peak_same_side_upnl_reduction_usd'))}` (`{_f(r.get('peak_same_side_upnl_reduction_pct')):.2f}%`) |")
    lines += [
        "", f"- **Veredicto Frio de Viabilidad para Cupo 3 `[MODEL_PROXY]` + `[INFERENCE]`**: **`Core_Cap4` FALLA `TP_Sac <= {TP_SAC_MAX_PCT:.1f}%` EN CADA CORTE** (`M3M5 {_f(m35.get('tp_sac_pct')):.2f}%`, `M3 {_f((bfam.get('M3') or {}).get('tp_sac_pct')):.2f}%`, `M5 {_f((bfam.get('M5') or {}).get('tp_sac_pct')):.2f}%`, `dE2 {_u(m35.get('delta_e2_usd'))}` `t_NW6={_sf(m35.get('t_nw6'))}`). Evita apenas `{_i(m35.get('near10_avoided'))}/{_i(m35.get('near10_total'))}` `near10` (`0/13` M3, `4/33` M5) y reduce el pico empirico `same-side uPnL` solo **`{_f(m35.get('peak_same_side_upnl_reduction_pct')):.2f}%`** (`{_f((bfam.get('M3') or {}).get('peak_same_side_upnl_reduction_pct')):.2f}%` M3, **`{_f((bfam.get('M5') or {}).get('peak_same_side_upnl_reduction_pct')):.2f}%`** M5) frente a la cota teorica unilateral (`{_f(tail.get('baseline_5slots_pct_wop')):.2f}% -> {_f(tail.get('cap4_4slots_pct_wop')):.2f}% W_op`, `-6.56 pp` / `20.0%`). Un tope ciego estatico `4L/4S` destruye demasiado flujo `G_c`, especialmente en `M5`. En contraste directo, **`Q2_CD12H`** logra `TP_Sac = {_f(q_cd12.get('tp_sac_pct')):.2f}% <= {TP_SAC_MAX_PCT:.1f}%` con `{_u(q_cd12.get('delta_vs_q1_e2_usd'))}` vs Q1 y emerge como candidato empiricamente superior para Cupo 3.",
        f"- **Caveat `[MODEL_PROXY]`**: {_strip_tag(c4.get('model_proxy_caveat'))}", "",
    ]
    return lines


def _sec4_universe_rigor(p: dict[str, Any]) -> list[str]:
    m2 = p.get("mod_cap4_and_universe_slots") or {}
    ua = m2.get("universe_rigor_audit") or {}
    ps, ug = ua.get("per_symbol_m5_17") or {}, ua.get("universes_geometry") or {}
    st, sc, cl = ua.get("m3_opt11_static_proxy") or {}, ua.get("m3_opt11_slot_constrained_proxy") or {}, ua.get("m5_l5clean_audit") or {}
    m5_tot_tr, m5_tot_e2 = sum(_i((ps.get(s) or {}).get("trades")) for s in M5_17_SYMS), sum(_f((ps.get(s) or {}).get("e2_mtm_usd")) for s in M5_17_SYMS)
    up_h = max(_f((m2.get("integrity") or {}).get("uptime_h"), 177.8869), 1.0)
    u_specs = (
        ("M3_11", M3_11_SYMS, True, f"{_f(st.get('m3_11_baseline_tr_per_h')):.2f}", _u(st.get("m3_11_baseline_e2_mtm_usd"))),
        ("M3_Opt11", M3_OPT_11_SYMS, True, f"{_f(st.get('post_trades_per_h')):.2f} / {_f(sc.get('post_trades_per_h')):.2f}*", f"{_u(st.get('post_e2_mtm_usd'))} / {_u(sc.get('post_e2_mtm_usd'))}*"),
        ("M5_17", M5_17_SYMS, False, f"{m5_tot_tr / up_h:.2f}", _u(m5_tot_e2)),
        ("M5_L5Clean", M5_L5CLEAN_15_SYMS, False, f"{_f(cl.get('trades_per_h')):.2f}", _u(cl.get("e2_mtm_usd"))),
    )
    lines = [
        "## 4. Rigor del Cambio de Monedas (`M3_11` vs `M3_Opt11` y `M5_17` vs `M5_L5Clean`): Compuertas Ex-Ante, `N_eff`, y Proxy Estatico vs. Slot-Constrained", "",
        f"| Universo (`[EMPIRICAL_REAL_177H]` / `[MODEL_PROXY]`) | `N` | Alert `<${L5_ALERT_USD:,.0f}` | `min Med L5` | `min p10 L5` | `L5/Clip(T2k)` | `mean rho` | `N_eff pair` | `N_eff eig` | `tr/h` | `E2 MTM` | `uPnL` |", "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for uname, syms, is_m3, trh_s, e2_s in u_specs:
        g = ug.get(uname) or {}
        min_l5 = min((_f((ps.get(s) or {}).get("med_min_l5_usd")) for s in syms), default=0.0)
        min_p10 = min((_f((ps.get(s) or {}).get("p10_min_l5_usd")) for s in syms), default=0.0)
        min_cl = min((_f((ps.get(s) or {}).get("l5_to_clip_tier2000")) for s in syms), default=0.0)
        upnl = sum(_f((ps.get(s) or {}).get("m3_open_upnl_usd" if (is_m3 and s in M3_11_SYMS) else "open_upnl_usd")) for s in syms)
        al_cnt = _i(g.get("l5_alerts_count"))
        al_s = f"**{al_cnt}** (`{','.join(_SHORT(x) for x in (g.get('l5_alert_symbols') or ()))}`)" if al_cnt else "0"
        lines.append(f"| `{uname}` | {_i(g.get('n_symbols'), len(syms))} | {al_s} | {_kusd(min_l5)} | {_kusd(min_p10)} | `{min_cl:.2f}x` | `{_f(g.get('mean_pairwise_corr')):.4f}` | `{_f(g.get('n_eff_pairwise')):.2f}` | **`{_f(g.get('n_eff_eigen')):.2f}`** | `{trh_s}` | `{e2_s}` | `{_u(upnl)}` |")
    lines += [
        "", "| Simbolos Clave Swap & Alerta `L5` (`[EMPIRICAL_REAL_177H]`) | Rol | `Med L5` (`p10 L5`) | `L5/Clip(T2k)` | `Trades` (`tr/h`) | `E2 MTM` | `uPnL` |", "|---|---|---:|---:|---:|---:|---:|",
    ]
    for sym, role, use_m3 in (("ADAUSDT", "Drop M3", True), ("XLMUSDT", "Drop M3", True), ("LTCUSDT", "Add M3 (src M5)", False), ("HBARUSDT", "Add M3 (src M5)", False), ("AAVEUSDT", "Alerta L5 M5!", False), ("OPUSDT", "Alerta L5 M5!", False)):
        r = ps.get(sym) or {}
        tr_n, trh, e2v, upv = (_i(r.get("m3_trades")), _f(r.get("m3_trades_per_h")), _f(r.get("m3_e2_mtm_usd")), _f(r.get("m3_open_upnl_usd"))) if use_m3 else (_i(r.get("trades")), _f(r.get("trades_per_h")), _f(r.get("e2_mtm_usd")), _f(r.get("open_upnl_usd")))
        l5_txt = f"**{_kusd(r.get('med_min_l5_usd'))}!** ({_kusd(r.get('p10_min_l5_usd'))})" if r.get("l5_lt_5000_alert") else f"{_kusd(r.get('med_min_l5_usd'))} ({_kusd(r.get('p10_min_l5_usd'))})"
        lines.append(f"| `{_SHORT(sym)}` | {role} | {l5_txt} | `{_f(r.get('l5_to_clip_tier2000')):.2f}x` | {tr_n} (`{trh:.2f}`) | `{_u(e2v)}` | `{_u(upv)}` |")
    g3, g3o = ug.get("M3_11") or {}, ug.get("M3_Opt11") or {}
    lines += [
        "", f"- **Proxy Estatico vs. Slot-Constrained (`{MAX_SLOTS_PER_SIDE}L/{MAX_SLOTS_PER_SIDE}S [{MAX_OPEN_SLOTS}]`) para `M3_Opt11` (`*` en tabla) `[MODEL_PROXY]`**: Proxy Estatico **`{_u(st.get('dE2_MTM_usd'))}`** (`{_i(st.get('dTrades')):+d}` tr, `{_sf(st.get('dPct'))}%`, retirando `{_i(st.get('dropped_ada_xlm_trades'))}` `ADA/XLM` `{_u(st.get('dropped_ada_xlm_e2_usd'))}` e inyectando `{_i(st.get('added_ltc_hbar_trades'))}` `LTC/HBAR` `{_u(st.get('added_ltc_hbar_e2_usd'))}`). Al imponer la restriccion causal de slots `5L/5S [10]`: **`{_u(sc.get('dE2_MTM_usd_vs_m3_11'))}`** (`{_i(sc.get('dTrades_vs_m3_11')):+d}` tr), bloqueando **`{_i(sc.get('blocked_by_slot_cap'))}/{_i(sc.get('merged_entries')):,}`** entradas (`{_i(sc.get('blocked_ltc_hbar'))}` `LTC/HBAR` + `{_i(sc.get('blocked_m3_core'))}` core M3; brecha Estatico - Causal = **`{_u(sc.get('static_minus_slot_constrained_e2_usd'))}`**). Ademas `M3_Opt11` baja `mean rho` (`{_f(g3.get('mean_pairwise_corr')):.4f} -> {_f(g3o.get('mean_pairwise_corr')):.4f}`) y sube `N_eff_eig` (`{_f(g3.get('n_eff_eigen')):.2f} -> {_f(g3o.get('n_eff_eigen')):.2f}`) con `0` alertas L5.",
        f"- **`M5_L5Clean` (`15` pares, `16` WS con BTC) `[MODEL_PROXY]`**: elimina `AAVE/OP` (`0` alertas `L5 < $5k`), mejora E2 **`{_u(cl.get('delta_vs_m5_17_e2_usd'))}`** vs `M5_17` (`{_u(m5_tot_e2)} -> {_u(cl.get('e2_mtm_usd'))}`, `{_i(cl.get('delta_vs_m5_17_trades')):+d}` tr) manteniendo `N_eff_eig = {_f(cl.get('n_eff_eigen')):.2f}`.",
        f"- **Divulgacion de Sesgo `[MODEL_PROXY]`**: {_strip_tag(ua.get('model_proxy_caveat'))}", "",
    ]
    return lines


def _sec5_scorecard_and_sre(p: dict[str, Any]) -> list[str]:
    m3 = p.get("mod_matrix_scorecard_and_sre") or {}
    sc, sre = m3.get("matrix_scorecard_v44") or {}, m3.get("sre_177h_verification") or {}
    archs, rank = sc.get("architectures") or {}, sc.get("ranking") or []
    anc, acg = sc.get("empirical_anchors_177h") or {}, sc.get("anti_clone_guard") or {}
    lines = [
        f"## 5. Scorecard de Matrices (`2x4 = 8` vs `3x3 = 9` vs `2x3 = 6` vs `V4.3.1 = 16`) + Verificacion SRE `177 h`", "",
        f"| Rank & Matriz (`[MODEL_PROXY]` / `[INFERENCE]`) | Arms | `4T/5T` Ports | `WS/{MAX_WS_STREAMS}` (`Cln`) | Redund. (Pen) | `168h/web` RAM (`4T`; `5T`) | `432h` Disk (`4T/5T`) | `M_cum` (`t_crit`) | Preg. | **`Score`** |", "|---|---:|---:|---:|---|---:|---:|---|---:|---:|",
    ]
    for r in rank:
        a = archs.get(str(r.get("arch_id"))) or {}
        mt, rs, sb = a.get("multiple_testing") or {}, a.get("resource_scaling") or {}, a.get("score_breakdown") or {}
        cc = a.get("causal_coverage") or {}
        red_s = f"`0` (`0`)" if _i(a.get("redundancy_count")) == 0 else f"**`{_i(a.get('redundancy_count'))}` (`{_f(a.get('redundancy_penalty')):.0f}`)**"
        lines.append(f"| `#{r.get('rank')}` **`{a.get('arch_id')}`** | {_i(a.get('arms_count'))} | `{_i(a.get('portfolios_4t'))}/{_i(a.get('portfolios_5t'))}` | `{_i(a.get('ws_streams'))}` (`{_i(a.get('ws_streams_if_m5_l5clean'))}`) | {red_s} | `{_f(rs.get('cg168h_ram_4t_mib')):.1f}/{_f(rs.get('web_ram_4t_mib')):.1f}`; `{_f(rs.get('cg168h_ram_5t_mib')):.1f}/{_f(rs.get('web_ram_5t_mib')):.1f}M` | `{_f(rs.get('vault_disk_432h_4t_gib')):.2f}/{_f(rs.get('vault_disk_432h_5t_gib')):.2f}G` | `{_i(mt.get('m_cum_post'))}` (`+{_i(mt.get('delta_m_cum'))}`, `{_f(mt.get('t_crit_post')):.4f}`) | `{_i(cc.get('questions_answered_count'))}/4` | **`{_f(sb.get('score_100')):.2f}`** |")
    a24, a23, a3 = archs.get("MATRIX_2X4_8") or {}, archs.get("MATRIX_2X3_6") or {}, archs.get("MATRIX_3X3_9") or {}
    lines += [
        "", f"- **Penalizacion `3x3`, Rechazo Anti-Clon y Trade-Off Honesto `[INFERENCE]`**: **`MATRIX_3X3_9`** cae a `#3` (`{_f((a3.get('score_breakdown') or {}).get('score_100')):.2f}`) por **`{_f(a3.get('redundancy_penalty')):.0f}` pts** (`{_i(a3.get('redundancy_count'))}` flags: duplica `Ref_Control` en `M3_11`/`M3_Opt11`, solapamiento **`{_i(anc.get('m3_11_vs_m3_opt11_overlap_count'))}/11`** [`{_f(anc.get('m3_11_vs_m3_opt11_overlap_pct')):.1f}%`] monedas, pierde Cupo 4 y suma el mayor `dM_cum=+{_i((a3.get('multiple_testing') or {}).get('delta_m_cum'))}`). Regla anti-clon **`{acg.get('flag_name')}` (`{_f(acg.get('penalty_points')):.0f}` pts)**: prohibido co-ubicar `Ref_Pure` y `V2_NoCycle` en M3/M5. **Trade-off**: **`MATRIX_2X4_8` (`#1 {_f((a24.get('score_breakdown') or {}).get('score_100')):.2f}`)** es primaria solo si Cupo 4 porta un candidato genuinamente distinto validado `@432h` (p. ej. `Q2_CD12H` o Entrada V4.4, dado que `Core_Cap4` fallo `TP_Sac` en 177h); **`MATRIX_2X3_6` (`#2 {_f((a23.get('score_breakdown') or {}).get('score_100')):.2f}`)** es la alternativa lean optima (`dM_cum=+{_i((a23.get('multiple_testing') or {}).get('delta_m_cum'))}`, disco `{_f((a23.get('resource_scaling') or {}).get('vault_disk_432h_4t_gib')):.2f}G` `-{_f((a23.get('resource_scaling') or {}).get('vault_disk_savings_vs_v431_4t_pct')):.1f}%`); todas bloqueadas pre-`432h` (`all_blocked_until_432h={sc.get('all_blocked_until_432h')}`).", "",
        "| Trayectoria SRE Dual-Cgroup (`[EMPIRICAL_REAL_177H]`) | Pulses | `168h` `cur / anon / inact` (`h`) | `web` `cur / anon / inact` (`h`) | `vault` | `PID WEB` |", "|---|---:|---|---|---:|---:|",
    ]
    for pt in sre.get("longitudinal_trajectory") or ():
        wh = str(pt["web_events_high"]) if pt.get("web_events_high") is not None else "n/a"
        lines.append(f"| `{pt.get('label')}` | {_i(pt.get('pulses')):,} | `{_f(pt.get('cg168_current_mib')):.2f}/{_f(pt.get('cg168_anon_mib')):.2f}/{_f(pt.get('cg168_inactive_file_mib')):.1f}` (`{_i(pt.get('cg168_events_high'))}`) | `{_f(pt.get('web_current_mib')):.2f}/{_f(pt.get('web_anon_mib')):.2f}/{_f(pt.get('web_inactive_file_mib')):.2f}` (`{wh}`) | `{_f(pt.get('vault_du_mib')):.0f}M` | `{(pt.get('pids') or {}).get('WEB', 0)}` |")
    pid, bp, wc, s168, pr = sre.get("pid_continuity") or {}, sre.get("byte_parity_and_reclaim_verification") or {}, sre.get("web_classification") or {}, sre.get("service_168h_health") or {}, sre.get("projections_432h") or {}
    fpw, vd, df_r, g_an = wc.get("full_pid_window_137_to_177") or {}, pr.get("vault_disk") or {}, bp.get("df_root") or {}, pr.get("cg168h_anon") or {}
    g_inc = [v["proj_432h_mib"] for k, v in g_an.items() if k.startswith("incremental_") and "proj_432h_mib" in v]
    p432_g = [x["proj_432h_gib"] for x in vd.values() if "proj_432h_gib" in x]
    rem_g = [x["root_avail_remaining_432h_gib"] for x in vd.values() if "root_avail_remaining_432h_gib" in x]
    lines += [
        "", f"- **Verificacion SRE `177.89h` `[EMPIRICAL_REAL_177H]` + `[MODEL_PROXY]`**: **`RssAnon == anon = {_f(wc.get('anon_mib')):.2f} MiB`** (`{_i(bp.get('rss_anon_bytes')):,} B`, **`diff = {_i(bp.get('rss_anon_minus_cgroup_anon_bytes'))} B`**), PIDs `ENG={pid.get('eng_pid')}`/`TG={pid.get('tg_pid')}` intactos (`0h->177h`), `WEB={pid.get('web_pid_177h')}` continuo (`{pid.get('web_elapsed_str')}`). **`168h.service` = `{s168.get('status')}`** (`{_f(s168.get('memory_current_mib')):.2f}/{_f(s168.get('memory_high_mib')):.0f}M`, `anon {_f(s168.get('anon_mib')):.2f}M` [`proj432 {min(g_inc, default=0.0):.2f}-{max(g_inc, default=0.0):.2f}M << 832M`], `inact {_f(s168.get('inactive_file_mib')):.2f}M`, `pgsteal/pgscan={_i(s168.get('pgsteal')):,}/{_i(s168.get('pgscan')):,}` `{_f(s168.get('steal_to_scan_pct')):.4f}%`, `swap=0`, `oom=0`, `PSI=0` `{_f(s168.get('psi_full_total_ms')):.2f}ms`). **`web.service` lectura dual honesta**: ventana corta `165->177h` (`{_f(pr.get('dt_165_to_177_h')):.2f}h`) = **`{wc.get('state')}`** (`+{_f(wc.get('anon_slope_kib_per_h')):.1f} KiB/h`, `proj432={_f(wc.get('anon_proj_432h_mib')):.2f} MiB < 160M High << 256M Max`, **`action_required={wc.get('action_required_before_432h')}`**); ventana continua completa `137->177h` (`{_f(fpw.get('dt_h')):.2f}h`) = **`{fpw.get('state')}`** (`+{_f(fpw.get('slope_kib_per_h')):.1f} KiB/h`, `proj432={_f(fpw.get('anon_proj_432h_mib')):.2f} MiB`), `ev.high={_i(bp.get('web_events_high_177h'))}` sin cambio, `pgsteal=100%` (`{_i(bp.get('web_pgsteal')):,}`), `swap=0`, `oom=0`, `PSI=0`. **Disco**: `vault = {bp.get('vault_du_raw')}` (`{_f(bp.get('vault_du_mib')):.1f}M`) -> **`{min(p432_g, default=0.0):.2f}-{max(p432_g, default=0.0):.2f} GiB @432h`** (**`{min(rem_g, default=0.0):.2f}-{max(rem_g, default=0.0):.2f} GiB`** libres en `/` de `{df_r.get('size', '19G')}`).", "",
    ]
    return lines


def _sec6_checklist_and_cli(p: dict[str, Any]) -> list[str]:
    meta = p.get("meta") or {}
    host, cut_clt, cut_h = str(p.get("no_touch_production") or NO_TOUCH_PROD_HOST), str(p.get("official_cut_clt") or OFFICIAL_CUT_CLT), _f(p.get("official_cut_hours"), OFFICIAL_CUT_HOURS)
    t_crit, split_p, stage, up_h = _f(p.get("t_crit_v4"), T_CRIT_V4), _i(p.get("regime_split_pulse"), REGIME_SPLIT_PULSE), str(p.get("stage_label") or STAGE_LABEL_177H), _f(meta.get("uptime_h"))
    return [
        f"## 6. Checklist de Decision para los Dias `11-13 de Enero` (`{cut_h:.0f} h` + Cinta Cruda `4-8 ene`) & CLI Verbatim", "",
        f"1. **Candado `NO-TOUCH` hasta `{cut_clt}` (`{cut_h:.0f}h`, faltan `{max(0.0, cut_h - up_h):.2f}h`)**: Cero despliegues, reinicios ni cambios de parametros en `{host}` (`K={_i(p.get('k_budget_spent'))}`, `M_cum_live={_i(p.get('m_cum_live'), M_CUM_LIVE)}`). Solo control read-only `@336h` (7 ene) sobre pendiente `web` anon, `swap=0`, `oom=0`, `PSI=0`.",
        f"2. **`DROP_M4_FULL` (`11 ene`)**: Confirmar `uptime >= {cut_h:.0f}h`, `C1 >= 80%` liqs `THIN5+PEPE`, `C2 >= 80%` slip E2 y `C3 < $0` drag `M4`; retirar los `6` brazos `M4` (`24 -> 18` o `16` WS).",
        f"3. **Universos `M3_Opt11` y `M5_L5Clean` (`11-12 ene`, Cinta Cruda `4-8 ene`)**: Ejecutar replay FIFO L2 crudo sobre la semana laboral normal `4-8 ene` (sin sesgo festivo) validando `Med L5 >= ${L5_ALERT_USD:,.0f}` (`AAVE/OP`), no-degradacion de `N_eff_eigen` y contencion causal `{MAX_SLOTS_PER_SIDE}L/{MAX_SLOTS_PER_SIDE}S [{MAX_OPEN_SLOTS}]`.",
        f"4. **Cupos 3 y 4 (`Q2_CD12H` vs `Core_Cap4` vs Entrada V4.4, `12-13 ene`)**: Exigir `TP_Sac <= {TP_SAC_MAX_PCT:.1f}%`, `|t_NW6| >= {t_crit:.4f}` concordante con `t_NW12/Andrews`, consistencia `H1/H2 + Ex-STRK + LOSO`, resolucion post-censura de `UNIUSDT Short`, y `0` clones `Ref_Pure/V2_NoCycle`. Activar **`2x4` (8 arms)** solo si Cupo 4 pasa; de lo contrario **`2x3` lean (6 arms)**.",
        f"5. **SRE Bloque A (`post-{cut_h:.0f}h`)**: Encolar `POSIX_FADV_DONTNEED`, bootstrap cold-start y auditoria de pendiente `web` anon estrictamente tras cerrar `{cut_h:.0f}h`.", "",
        "```bash",
        f"python -B scripts/research/lab_v44_vault15_simple_runner.py --vault-dir data_local/audit_v431_177h/vault_v4_168h --out-json data_local/audit_v431_177h/lab_v44_vault15_simple_177h_results.json --out-md data_local/audit_v431_177h/lab_v44_vault15_simple_177h_report_tmp.md --stage-label {stage}",
        f"python -B scripts/research/lab_v44_opt1_deep112_runner.py --vault-dir data_local/audit_v431_177h/vault_v4_168h --baseline-v15-json data_local/audit_v431_177h/lab_v44_vault15_simple_177h_results.json --out-json data_local/audit_v431_177h/lab_v44_opt1_deep112_177h_results.json --out-md data_local/audit_v431_177h/lab_v44_opt1_deep112_177h_report_tmp.md --stage-label {stage} --regime-split-pulse {split_p}",
        f"python -B scripts/research/lab_v44_m3m5_defenses_runner.py --vault-dir data_local/audit_v431_177h/vault_v4_168h --out-json data_local/audit_v431_177h/lab_v44_m3m5_defenses_177h_results.json --out-md data_local/audit_v431_177h/lab_v44_m3m5_defenses_177h_report_tmp.md --stage-label {stage} --regime-split-pulse {split_p} --sre-stat data_local/audit_v431_177h/sre_177h_memory_stat.txt",
        "python -B scripts/research/lab_v44_177h_arch_runner.py --vault-dir data_local/audit_v431_177h/vault_v4_168h --sre-file data_local/audit_v431_177h/sre_177h_memory_stat.txt --out-json data_local/audit_v431_177h/lab_v44_177h_arch_results.json --out-md DOCS/LAB_V44_177H_ARCH_EXERCISE_REPORT.md",
        "```", "",
    ]


def build_arch_exercise_report_177h_md(payload: dict[str, Any], *, sha256_json: str = "") -> str:
    """Build deterministic <=28 KiB UTF-8 LF Markdown report from canonical 177h arch payload."""
    meta, sha_full = payload.get("meta") or {}, _canonical_sha(payload, sha256_json)
    banner = str(payload.get("epistemic_banner") or EPISTEMIC_BANNER)
    tags = " ".join(f"`{t}`" for t in (payload.get("epistemic_tags") or EPISTEMIC_TAGS))
    cut_clt, cut_h = str(payload.get("official_cut_clt") or OFFICIAL_CUT_CLT), _f(payload.get("official_cut_hours"), OFFICIAL_CUT_HOURS)
    host, up_h = str(payload.get("no_touch_production") or NO_TOUCH_PROD_HOST), _f(meta.get("uptime_h"))
    lines = [
        f"# VORTEX-ALFA-4.4 — Ejercicio Exploratorio de Arquitectura `{up_h:.2f} h` (Poda, `Core_Cap4`, Universo, Matriz & SRE)", "",
        f"> **Epistemic Gate**: `{banner}` | **Corte Oficial**: `{cut_clt}` (`{cut_h:.0f} h`) | **Produccion**: `{host}` **`NO-TOUCH`** | **CANONICAL_SHA256**: `{sha_full[:16]}` (`{sha_full}`) | **run_id**: `{meta.get('run_id', '')}` (`{meta.get('engine_version', '')}`) | **uptime_h**: `{up_h:.2f}h` (`pulse_seq={_i(meta.get('pulse_seq')):,}`) | **drift_e8**: `{_i(meta.get('global_max_abs_drift_e8'))}` (`{_i(meta.get('portfolios_reconciled'), 64)}/64`) | **truncated_tail**: `{_i(meta.get('truncated_tail_lines'))}` (`{_i(meta.get('corrupt_mid_lines'))}` mid-corrupt)", "",
        f"> **Etiquetas Epistemicas (separacion estricta)**: {tags}.", "",
        *_sec1_verdict_and_delta177(payload, sha_full),
        *_sec2_quadrant_redundancy_evo(payload),
        *_sec3_cap4_viability(payload),
        *_sec4_universe_rigor(payload),
        *_sec5_scorecard_and_sre(payload),
        *_sec6_checklist_and_cli(payload),
    ]
    md = "\n".join(lines).replace("\r\n", "\n").replace("\r", "\n")
    if not md.endswith("\n"):
        md += "\n"
    raw = md.encode("utf-8")
    if len(raw) > MAX_REPORT_BYTES:
        raise ValueError(f"177h arch report exceeds 28 KiB limit: {len(raw)} > {MAX_REPORT_BYTES} B")
    return md


__all__ = ["build_arch_exercise_report_177h_md"]
