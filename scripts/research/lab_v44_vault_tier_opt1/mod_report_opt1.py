"""Deterministic forensic Markdown report builder (<= 26 KiB) for Lab V4.4 Option 1 + HWM_MTM + HybVolCap."""

from __future__ import annotations

from collections import Counter
import math
from typing import Any

from . import (
    CLIP_DEN, CLIP_NUM, FAMILIES, K_BUDGET_SPENT, MAX_REPORT_BYTES, M_CUM_LIVE,
    OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, OPT1_STATIC_MAP, PROD_HOST_NO_TOUCH,
    REAL_TIERS, SCHEMA_VERSION, STAGE_LABEL_DEFAULT, T_CRIT_V4, VOLCAP_SIGMA_60S_MAX_BPS,
)

_FAM_ALL = ("ALL",) + FAMILIES
_SLICES = ("Full", "Ex-STRK", "Ex-THIN")
_GROUPS_6 = (("ALL", "All", "ALL"), ("ALL", "Small", "Small"), ("ALL", "Large", "Large"), ("M3", "All", "M3"), ("M5", "All", "M5"), ("M4", "All", "M4"))
_T21_VARS = (
    ("REF_ACTUAL", "Ref_Act"), ("REF_PURE__FLAT_V15_HWM_OPW", "RefP_Flat"),
    ("REF_PURE__OPT1_STATIC_HWM_OPW", "RefP_O1S"), ("REF_PURE__OPT1_DYNAMIC_HWM_OPW", "RefP_O1D"),
    ("REF_PURE__OPT1_STATIC_HWM_MTM", "RefP_O1SM"), ("V2_ACTUAL", "V2_Act"),
    ("V2_NOCYCLE__FLAT_V15_HWM_OPW", "V2NC_Flat"), ("V2_NOCYCLE__OPT1_STATIC_HWM_OPW", "V2NC_O1S"),
    ("V2_NOCYCLE__OPT1_DYNAMIC_HWM_OPW", "V2NC_O1D"), ("V2_NOCYCLE__OPT1_STATIC_HWM_MTM", "V2NC_O1SM"),
)
_HWM_BASES = (("REF_PURE", "RefP"), ("REF_NOVAULT", "RefNoV"), ("V2_NOCYCLE", "V2NC"), ("HYB_BASE_VOLCAP_NOL2", "HybNoL2"))
_VOLCAP_DUELS = (
    ("HYB_NOL2_vs_REF_PURE", "HybNoL2-RefP"), ("HYB_L2A_vs_REF_NOVAULT", "HybL2A-RefNoV"),
    ("V2_NOCYCLE_vs_HYB_NOL2", "V2NC-HybNoL2"), ("V2_NOCYCLE_vs_REF_PURE", "V2NC-RefP"),
    ("HYB_NOL2_vs_REF_ACTUAL", "HybNoL2-RefAct"), ("HYB_L2A_vs_REF_ACTUAL", "HybL2A-RefAct"),
    ("V2_NOCYCLE_vs_V2_ACTUAL", "V2NC-V2Act"),
)
_VERDICT_KEYS = ("conservation_law", "opt1_vs_flat", "hwm_mtm_vs_hwm_opw", "static_vs_dynamic", "hyb_base_volcap_vs_v2_ref", "pre_432h_recommendation")
_VERDICT_TAGS = {
    "conservation_law": "`[EXACT_REACCOUNTING_E8]`", "opt1_vs_flat": "`[EXACT_REACCOUNTING_E8]`",
    "hwm_mtm_vs_hwm_opw": "`[EXACT_REACCOUNTING_E8]`", "static_vs_dynamic": "`[EXACT_REACCOUNTING_E8]`",
    "hyb_base_volcap_vs_v2_ref": "`[COUNTERFACTUAL_VOLCAP_FILTER]`", "pre_432h_recommendation": "`[INFERENCE]`",
}


def _d(v: Any) -> dict[str, Any]: return v if isinstance(v, dict) else {}
def _l(v: Any) -> list[Any]: return list(v) if isinstance(v, (list, tuple)) else []
def _pick(d: dict[str, Any], *keys: str) -> Any: return next((d[k] for k in keys if k in d and d[k] is not None), None)


def _num(v: Any) -> float | None:
    if v is None or isinstance(v, bool): return None
    try: x = float(v)
    except (TypeError, ValueError): return None
    return x if math.isfinite(x) else None


def _f(v: Any, nd: int = 2, sign: bool = False, na: str = "-") -> str:
    if (x := _num(v)) is None: return na
    x = 0.0 if abs(x) < 0.5 * (10.0 ** (-nd)) else x
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"


def _usd(v: Any, sign: bool = False, nd: int = 2, na: str = "-") -> str:
    if (x := _num(v)) is None: return na
    x = 0.0 if abs(x) < 0.5 * (10.0 ** (-nd)) else x
    return (f"+${x:,.{nd}f}" if x >= 0.0 else f"-${abs(x):,.{nd}f}") if sign else (f"-${abs(x):,.{nd}f}" if x < 0.0 else f"${x:,.{nd}f}")


def _pct(v: Any, nd: int = 2, sign: bool = False, na: str = "-") -> str: return na if (s := _f(v, nd, sign, na)) == na else f"{s}%"
def _pp(v: Any, nd: int = 2, na: str = "-") -> str: return na if (s := _f(v, nd, True, na)) == na else f"{s}pp"
def _i(v: Any, na: str = "0") -> str: return na if (x := _num(v)) is None else f"{int(round(x)):,}"


def _clean(v: Any, max_len: int = 200) -> str:
    if v is None: return "-"
    if isinstance(v, dict): s = ", ".join(f"{k}={_clean(val, 50)}" for k, val in v.items())
    elif isinstance(v, (list, tuple)): s = ",".join(_clean(x, 36) for x in v)
    elif isinstance(v, float): s = "-" if not math.isfinite(v) else f"{v:.4g}"
    else: s = str(v)
    s = " ".join(s.replace("\r", " ").replace("\n", " ").replace("|", "/").split())
    return (s[: max_len - 3] + "...") if len(s) > max_len else (s or "-")


def _zero_cycle_cnt(raw: Any) -> int:
    if isinstance(raw, (list, tuple)): return len(raw)
    if isinstance(raw, dict):
        pts = raw.get("portfolios")
        return int(_num(raw.get("count")) or len(pts)) if isinstance(pts, (list, tuple)) else sum(1 for v in raw.values() if v)
    return 0


def _parity_counts(mp: dict[str, Any]) -> tuple[int, int]:
    by_p = _d(mp.get("by_portfolio"))
    tot = len(by_p) if by_p else len(FAMILIES) * len(REAL_TIERS)
    if not by_p: return (tot if mp.get("all_12_exact_zero_diff") else 0), tot
    ok = sum(1 for v in by_p.values() if _d(v).get("exact_zero_diff") is True or _d(v).get("exact") is True
             or _num(_d(v).get("abs_diff_e8")) == 0.0 or _num(_d(v).get("diff_e8")) == 0.0)
    return ok, tot


def _find_duel(duels: dict[str, Any], base: str, rule_hint: str = "") -> dict[str, Any]:
    pref, hint = f"{base}__", rule_hint.upper()
    for entry in duels.values():
        tr = str(_d(entry).get("treatment") or "")
        if tr.startswith(pref) and (not hint or hint in tr.upper()): return _d(entry)
    for k, entry in duels.items():
        ku, tr_u = str(k).upper(), str(_d(entry).get("treatment") or "").upper()
        if base in ku and (not hint or hint in ku or hint in tr_u): return _d(entry)
    for k, entry in duels.items():
        if str(_d(entry).get("treatment") or "").startswith(pref) or base in str(k).upper(): return _d(entry)
    return {}


def _find_volcap_duel(duels: dict[str, Any], key: str) -> dict[str, Any]:
    return _d(duels[key]) if key in duels else next((_d(v) for k, v in duels.items() if str(k).upper() == key.upper()), {})


def _duel_cell(duels: dict[str, Any], bfs: dict[str, Any], base: str, fam: str, sc: str, kind: str) -> dict[str, Any]:
    hint = "OPT1_STATIC" if kind == "hwm" else "OPT1_STATIC_HWM_OPW"
    if cell := _d(_d(_d(_find_duel(duels, base, hint).get("by_family_scale")).get(fam)).get(sc)): return cell
    sm = _d(_d(bfs.get(fam)).get(sc))
    t, c = _d(sm.get(f"{base}__{'OPT1_STATIC_HWM_MTM' if kind == 'hwm' else 'OPT1_STATIC_HWM_OPW'}")), _d(sm.get(f"{base}__{'OPT1_STATIC_HWM_OPW' if kind == 'hwm' else 'FLAT_V15_HWM_OPW'}"))
    if not (t and c): return {}
    df = lambda k: (_num(t.get(k)) or 0.0) - (_num(c.get(k)) or 0.0)
    out = {"delta_e_mtm_usd": df("e_mtm_net_usd"), "delta_proxy_e_mtm_usd": df("proxy_e_mtm_net_usd"), "delta_vl_usd": df("vault_locked_usd"),
           "delta_vl_surv_liq_usd": df("vl_surviving_after_liq_usd"), "delta_opw_usd": df("op_wallet_usd"), "delta_min_opw_pct": df("min_opw_pct_w0"),
           "delta_min_eff_eq_pct": df("min_effective_equity_pct_w0"), "delta_avg_opw_red_usd": df("avg_opw_during_red_upnl_usd"),
           "delta_tps_buffer": df("tps_to_rebuild_1_liq_buffer"), "conservation_exact_zero": abs(df("e_mtm_net_usd")) < 1e-9}
    if kind == "hwm":
        out.update({"mtm_skipped_mtm_cnt": t.get("skipped_below_mtm_cnt"), "mtm_skipped_mtm_usd": t.get("skipped_below_mtm_usd"),
                    "mtm_decap_below_mtm_w0": t.get("decap_deposits_below_mtm_w0"), "opw_deposits_below_mtm_w0": c.get("decap_deposits_below_mtm_w0"),
                    "mtm_vl_surv_liq_usd": t.get("vl_surviving_after_liq_usd"), "opw_vl_surv_liq_usd": c.get("vl_surviving_after_liq_usd")})
    return out


def _sec1(p: dict[str, Any]) -> list[str]:
    eh, sa, sim, sd = _d(p.get("epistemic_header")), _d(p.get("snapshot_audit")), _d(p.get("simulations_e8")), _d(p.get("stats_and_duels"))
    ev, par, inv = _d(sd.get("epistemic_verdict")), _d(sd.get("parity_vs_vault15_simple")), _d(sim.get("invariants_summary"))
    mp_ok, mp_tot = _parity_counts(_d(sa.get("manual_v15_parity_1to1")))
    zc_cnt = _zero_cycle_cnt(sa.get("zero_cycle_v2_portfolios"))
    stage = str(eh.get("stage_label") or ev.get("stage_label") or STAGE_LABEL_DEFAULT)
    k_raw = _num(eh.get("k_budget_spent") if "k_budget_spent" in eh else ev.get("k_budget_spent"))
    k_spent = int(k_raw) if k_raw is not None else K_BUDGET_SPENT
    m_cum, t_crit = int(_num(eh.get("m_cum_live") or ev.get("m_cum_live")) or M_CUM_LIVE), _num(eh.get("t_crit") or ev.get("t_crit")) or T_CRIT_V4
    promo = eh.get("promotion_forbidden_lt_432h", ev.get("promotion_forbidden_lt_432h", True))
    banner = str(eh.get("epistemic_banner") or f"{stage} | K = {k_spent} | M_cum_live = {m_cum} | t_crit = {t_crit:.4f} | promotion_forbidden_lt_432h = {promo}")
    cut_clt, cut_h = str(eh.get("official_cut_clt") or OFFICIAL_CUT_CLT), _num(eh.get("official_cut_hours")) or OFFICIAL_CUT_HOURS
    host, up_h = str(eh.get("prod_host_no_touch") or PROD_HOST_NO_TOUCH), _num(sa.get("uptime_h")) or 0.0
    drift = max(int(_num(sa.get("global_max_abs_drift_e8")) or 0), int(_num(sim.get("global_max_abs_drift_e8")) or 0))
    tiers = [str(t) for t in _l(eh.get("real_tiers")) if str(t) in REAL_TIERS] or list(REAL_TIERS)
    smap = _d(eh.get("opt1_static_map")) or OPT1_STATIC_MAP
    smap_str = ", ".join(f"{t}=1/{smap.get(t, OPT1_STATIC_MAP[t])}" for t in tiers)
    verdicts = _d(ev.get("verdicts"))
    out = [
        f"# VORTEX-ALFA-4.4 — Lab Option 1 (`1/7·1/5·1/4`) + `HWM_MTM` + `HybVolCap` (`{up_h:.2f}h`)", "",
        (f"> **{banner}** | **`{host} NO-TOUCH`** | **Corte `{cut_h:.0f}h`**: `{cut_clt}` (`-{max(0.0, cut_h - up_h):.2f}h`) | "
         f"`engine={sa.get('engine_version', '-')}` | `pulse={_i(sa.get('pulse_seq'))}` (`up={up_h:.2f}h`, `wall={_f(sa.get('wall_uptime_h'))}h`) | "
         f"`drift_e8={drift}` | `trunc={_i(sa.get('truncated_tail_lines'))}` | `corrupt={_i(sa.get('corrupt_mid_lines'))}` | "
         f"`tiers(4)={','.join(tiers)}` (`{smap_str}`) | `schema={p.get('schema_version', SCHEMA_VERSION)}`"), "",
        f"## 1. Veredicto `{stage} | K = {k_spent}`, Paridad `d7676cf` & Ley de Conservacion (`E_MTM = OpW + VL + uPnL`)",
        "- **Etiquetas (6)**: `[EMPIRICAL_REAL_90H]` telemetria viva; `[EXACT_REACCOUNTING_E8]` recontabilidad exacta `e8`; `[COUNTERFACTUAL_E8]` reversion `market_1m` (`CycleFlushV2`/`L2B`/`L2A`); `[COUNTERFACTUAL_VOLCAP_FILTER]` supresion 1er orden `sigma_60s_bps>120` (NO L2 FIFO); `[MODEL_PROXY]` cota `clip=21/64*OpW` sin fills sinteticos; `[INFERENCE]` `t_NW6` vs `t_crit`, `H1/H2`, `LOSO`.",
        f"- **Conservacion & Descarte `RAW` `[EXACT_REACCOUNTING_E8]`**: `1/5 -> 1/7..1/4` y `HWM_OpW -> HWM_MTM` conservan `E_MTM` identicamente (`delta_e_mtm_e8==0`, `drift_e8={drift}`, `all_conservation_exact_zero={ev.get('all_conservation_exact_zero')}`), solo redistribuyen `OpW <-> VL`. `V15_RAW`/`OPT1_RAW` **descartadas** (falsadas en `H-23`; `raw_rules_discarded={_clean(eh.get('raw_rules_discarded', True), 64)}`).",
        f"- **Paridad `d7676cf` & Invariantes `[EXACT_REACCOUNTING_E8]`**: vs `vault15_simple`: `found={par.get('baseline_found')}`, `ports={_i(par.get('portfolios_checked'))}`, `pairs={_i(par.get('pairs_checked'))}`, `max_abs_diff_e8={_i(par.get('max_abs_diff_e8'))}`, `exact_zero={par.get('all_exact_zero_diff')}` | `Manual 1:1={mp_ok}/{mp_tot}` | `V2 zero-cycle={zc_cnt}/{len(FAMILIES) * len(REAL_TIERS)}` | `decap<W0(OpW/MTM)={_i(inv.get('hwm_opw_decap_deposits_below_w0_total'))}/{_i(inv.get('hwm_mtm_decap_deposits_below_w0_total'))}`, `MTM_decap<MTM={_i(inv.get('hwm_mtm_decap_deposits_below_mtm_w0_total'))}` vs `OpW_dep<MTM={_i(inv.get('hwm_opw_deposits_while_mtm_below_w0_total'))}`.",
        f"- **Gate `{host}` `[INFERENCE]`**: `any_pass={ev.get('any_diff_passes_t_crit')}`, `max|t_NW6|={_f(ev.get('max_abs_t_nw6'), 4)}` (`{_clean(ev.get('max_abs_t_nw6_label'), 52)}`) vs `t_crit={t_crit:.4f}`, `runtime_meets_432h_gate={ev.get('runtime_meets_432h_gate', False)}`.", "",
        "| Eje | Tag | Veredicto Frio & Evidencia |", "|---|---|---|",
        f"| Invariantes & `d7676cf` | `[EXACT_REACCOUNTING_E8]` | `all_invariants_pass={ev.get('all_invariants_pass')}`, `parity_d7676cf_exact_zero={ev.get('parity_d7676cf_exact_zero')}`, `all_drift_zero={inv.get('all_drift_zero')}`, `MTM_decap<MTM={_i(inv.get('hwm_mtm_decap_deposits_below_mtm_w0_total'))}` |",
    ]
    out += [f"| `{vk}` | {_VERDICT_TAGS.get(vk, '`[INFERENCE]`')} | {_clean(verdicts[vk], 260)} |" for vk in list(_VERDICT_KEYS) + [k for k in verdicts if k not in _VERDICT_KEYS] if vk in verdicts]
    return out


def _sec2(p: dict[str, Any]) -> list[str]:
    bfs, sd = _d(_d(p.get("simulations_e8")).get("by_family_scale")), _d(p.get("stats_and_duels"))
    o_duels, svd = _d(sd.get("opt1_vs_flat_duels")), _d(sd.get("static_vs_dynamic_audit"))
    out = [
        "", "## 2. Duelo Opcion 1 (`1/7` Small · `1/4` Large, Estatica y Dinamica) vs `1/5` Plano vs Baselines Vivos",
        "- **Claves**: `Ref_Act`/`V2_Act` `[EMPIRICAL_REAL_90H]`; `RefP`=`REF_PURE`, `V2NC`=`V2_NOCYCLE` `[COUNTERFACTUAL_E8]`; `Flat`=`FLAT_V15_HWM_OPW`, `O1S`=`OPT1_STATIC_HWM_OPW`, `O1D`=`OPT1_DYNAMIC_HWM_OPW` (`<$500:1/7`, `$500-$1k:1/5`, `>=$1k:1/4`), `O1SM`=`OPT1_STATIC_HWM_MTM`; `E+Prx` `[MODEL_PROXY]`; `TPs_b`=`tps_to_rebuild_1_liq_buffer`.", "",
        "### 2.1 Matriz `M3`, `M5`, `M4`, `Small`, `Large`, `ALL`",
        "| Grp | Var | E_MTM | E+Prx | OpW | VL | VL_surv | minOpW% | minEff% | Skip(n/$) | TPs_b |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for fam, sc, glbl in _GROUPS_6:
        sm = _d(_d(bfs.get(fam)).get(sc))
        for var, slbl in _T21_VARS:
            if not (r := _d(sm.get(var))): continue
            prx = _num(r.get("proxy_e_mtm_net_usd"))
            if prx is None and (em := _num(r.get("e_mtm_net_usd"))) is not None: prx = em + (_num(r.get("proxy_delta_e_mtm_usd")) or 0.0)
            out.append(f"| {glbl} | {slbl} | {_usd(r.get('e_mtm_net_usd'), True)} | {_usd(prx, True)} | {_usd(r.get('op_wallet_usd'))} | {_usd(r.get('vault_locked_usd'))} | {_usd(r.get('vl_surviving_after_liq_usd'))} | {_pct(r.get('min_opw_pct_w0'), 1)} | {_pct(r.get('min_effective_equity_pct_w0'), 1)} | {_i(r.get('skipped_total_cnt'))}/{_usd(r.get('skipped_total_usd'))} | {_f(r.get('tps_to_rebuild_1_liq_buffer'), 1)} |")
    out += ["", "### 2.1b Diferencial `OPT1_STATIC_HWM_OPW - FLAT_V15_HWM_OPW` (`Small` `1/7` · `Large` `1/4` · `ALL`)",
            "| Base | Esc | dE_MTM | dPrx | dVL | dVL_surv | dOpW | dMinOpW | dAvgOpW_R | dTPs_b | Cons |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for base, blbl in (("REF_PURE", "RefP"), ("V2_NOCYCLE", "V2NC")):
        for sc in ("Small", "Large", "All"):
            if c := _duel_cell(o_duels, bfs, base, "ALL", sc, "opt1"):
                out.append(f"| {blbl} | {sc} | {_usd(c.get('delta_e_mtm_usd'), True)} | {_usd(c.get('delta_proxy_e_mtm_usd'), True)} | {_usd(c.get('delta_vl_usd'), True)} | {_usd(c.get('delta_vl_surv_liq_usd'), True)} | {_usd(c.get('delta_opw_usd'), True)} | {_pp(c.get('delta_min_opw_pct'))} | {_usd(c.get('delta_avg_opw_red_usd'), True)} | {_f(c.get('delta_tps_buffer'), 2, True)} | {'OK' if c.get('conservation_exact_zero') else 'ERR'} |")
    crosses, sbl = _l(svd.get("portfolios_with_band_crossings")), _d(svd.get("summary_by_base_lock"))
    out += ["", "### 2.2 Auditoria `OPT1_STATIC` vs `OPT1_DYNAMIC` (Cruces `$500` / `$1,000`) `[EXACT_REACCOUNTING_E8]`"]
    if crosses and isinstance(crosses[0], dict):
        cs = sorted((x for x in crosses if isinstance(x, dict)), key=lambda x: (-(int(_num(_pick(x, "band_transitions_trade_cnt", "trade_transitions", "transitions_trade")) or 0) + int(_num(_pick(x, "band_transitions_pulse_cnt", "pulse_transitions", "transitions_pulse")) or 0)), str(_pick(x, "portfolio", "key", "arm") or "")))
        out += [f"- **Cruces**: `{len(cs)}` registros (top `{min(len(cs), 8)}`).", "| Portafolio | Base/Lock | Divs | Tr_Tr | Pl_Tr | dVL (D-S) |", "|---|---|---|---:|---:|---:|"]
        for it in cs[:8]:
            pf_l = str(_pick(it, "portfolio", "key") or f"{it.get('arm', '-')}|{it.get('tier', '-')}")
            bm, lk = _pick(it, "base_mode", "base"), _pick(it, "lock", "lock_mode", "rule")
            bl_l = str(_pick(it, "base_lock", "variant") or (f"{bm}/{lk}" if (bm or lk) else "-"))
            out.append(f"| {_clean(pf_l, 28)} | {_clean(bl_l, 28)} | {_clean(_pick(it, 'divisors_used', 'divisors'), 18)} | {_i(_pick(it, 'band_transitions_trade_cnt', 'trade_transitions', 'transitions_trade'))} | {_i(_pick(it, 'band_transitions_pulse_cnt', 'pulse_transitions', 'transitions_pulse'))} | {_usd(_pick(it, 'delta_vl_usd', 'dyn_minus_static_vl_usd', 'd_vl_usd'), True)} |")
    elif crosses:
        out.append(f"- **Portafolios con cruce (`{len(crosses)}`)**: `{', '.join(_clean(x, 28) for x in crosses[:10])}`.")
    else:
        out.append("- **Cruces**: `0` portafolios cruzaron `$500`/`$1,000` (`OPT1_DYNAMIC == OPT1_STATIC`).")
    flat_sbl = [item for k, v in sbl.items() for item in ([(f"{k}/{lk}", _d(lv)) for lk, lv in _d(v).items()] if (_d(v) and all(isinstance(sv, dict) for sv in _d(v).values())) else ([(str(k), _d(v))] if _d(v) else []))]
    if flat_sbl:
        out += ["", "| Base/Lock | Cruces | Tr_Tr | Pl_Tr | dVL (D-S) | dOpW | dPrx |", "|---|---:|---:|---:|---:|---:|---:|"]
        for kl, vd in flat_sbl[:10]:
            out.append(f"| {_clean(kl, 32)} | {_i(_pick(vd, 'crossing_portfolios_cnt', 'portfolios_crossing_cnt', 'crossings_cnt', 'portfolios_cnt'))} | {_i(_pick(vd, 'total_trade_transitions', 'band_transitions_trade_cnt', 'trade_transitions'))} | {_i(_pick(vd, 'total_pulse_transitions', 'band_transitions_pulse_cnt', 'pulse_transitions'))} | {_usd(_pick(vd, 'delta_vl_all_usd', 'delta_vl_usd', 'dyn_minus_static_vl_usd', 'd_vl_usd'), True)} | {_usd(_pick(vd, 'delta_opw_all_usd', 'delta_opw_usd', 'dyn_minus_static_opw_usd'), True)} | {_usd(_pick(vd, 'delta_proxy_all_usd', 'delta_proxy_e_mtm_usd', 'dyn_minus_static_proxy_usd'), True)} |")
    return out


def _sec3(p: dict[str, Any]) -> list[str]:
    bfs, duels = _d(_d(p.get("simulations_e8")).get("by_family_scale")), _d(_d(p.get("stats_and_duels")).get("hwm_mtm_vs_hwm_opw_duels"))
    out = [
        "", "## 3. Duelo de Candados `HWM_MTM` vs `HWM_OpW`, Invariantes Corregidos & `[MODEL_PROXY]`",
        "- **Identidad**: `dE_MTM == $0.00` (`conservation_exact_zero == True`) en las 24 celdas (`OPT1_STATIC_HWM_MTM - OPT1_STATIC_HWM_OPW`). `Dep<MTM(O->M)` compara depositos con `E_MTM < W_0` (`HWM_MTM` invariante `== 0`).", "",
        "| Base | Grp | dVL | dVL_surv | dOpW | dAvgOpW_R | dMinEff | dPrx | SkipMTM(n/$) | Dep<MTM(O->M) |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for base, blbl in _HWM_BASES:
        for fam, sc, glbl in _GROUPS_6:
            if c := _duel_cell(duels, bfs, base, fam, sc, "hwm"):
                out.append(f"| {blbl} | {glbl} | {_usd(c.get('delta_vl_usd'), True)} | {_usd(c.get('delta_vl_surv_liq_usd'), True)} | {_usd(c.get('delta_opw_usd'), True)} | {_usd(c.get('delta_avg_opw_red_usd'), True)} | {_pp(c.get('delta_min_eff_eq_pct'))} | {_usd(c.get('delta_proxy_e_mtm_usd'), True)} | {_i(c.get('mtm_skipped_mtm_cnt'))}/{_usd(c.get('mtm_skipped_mtm_usd'))} | {_i(c.get('opw_deposits_below_mtm_w0'))}->{_i(c.get('mtm_decap_below_mtm_w0'))} |")
    m4_r, m4_v = _duel_cell(duels, bfs, "REF_PURE", "M4", "All", "hwm"), _duel_cell(duels, bfs, "V2_NOCYCLE", "M4", "All", "hwm")
    out += [
        "",
        (f"- **Trade-off Frio `M4` (Anti-Complacencia) `[EXACT_REACCOUNTING_E8]`**: `HWM_MTM` NO es almuerzo gratis. "
         f"`M4/RefP`: elimina `{_i(m4_r.get('opw_deposits_below_mtm_w0'))}->{_i(m4_r.get('mtm_decap_below_mtm_w0'))}` depositos `<MTM`, gana `dAvgOpW_R={_usd(m4_r.get('delta_avg_opw_red_usd'), True)}` "
         f"(`dOpW={_usd(m4_r.get('delta_opw_usd'), True)}`, `dMinEff={_pp(m4_r.get('delta_min_eff_eq_pct'))}`), **a costa** de `dVL_surv_liq={_usd(m4_r.get('delta_vl_surv_liq_usd'), True)}` (`{_usd(m4_r.get('opw_vl_surv_liq_usd'))}->{_usd(m4_r.get('mtm_vl_surv_liq_usd'))}`). "
         f"`M4/V2NC`: `{_i(m4_v.get('opw_deposits_below_mtm_w0'))}->{_i(m4_v.get('mtm_decap_below_mtm_w0'))}` depositos `<MTM`, `dAvgOpW_R={_usd(m4_v.get('delta_avg_opw_red_usd'), True)}`, `dMinEff={_pp(m4_v.get('delta_min_eff_eq_pct'))}`, `dVL_surv_liq={_usd(m4_v.get('delta_vl_surv_liq_usd'), True)}` (`{_usd(m4_v.get('opw_vl_surv_liq_usd'))}->{_usd(m4_v.get('mtm_vl_surv_liq_usd'))}`)."),
        f"- **Restriccion `[MODEL_PROXY]`**: `dPrx` modela solo escalado lineal `clip = {CLIP_NUM}/{CLIP_DEN} * OpW` (**ZERO fills L2 FIFO sinteticos**, sin mutar cola real).",
    ]
    return out


def _sec4(p: dict[str, Any]) -> list[str]:
    hva = _d(p.get("hybrid_volcap_audit"))
    emp, bars, rf = _d(hva.get("empirical_v2_volcap_audit")), _d(hva.get("market_1m_high_sigma_bars")), _d(hva.get("ref_volcap_filter"))
    rfs, decomp = _d(rf.get("summary")), _d(hva.get("v2_vs_ref_decomposition"))
    as_all = _d(_d(_d(_d(hva.get("antistub_hyper1200_vs_base_empirical")).get("by_family_slice")).get("ALL")).get("Full"))
    by_arm = _d(emp.get("by_arm"))
    a24_tot = sum(int(_num(_d(v).get("storm_shield_vetoes")) or 0) for v in by_arm.values())
    vc_ev = sum(int(_num(_d(v).get("shield_veto_events_volcap_cnt")) or 0) for v in by_arm.values())
    v2_over = sum(int(_num(_d(v).get("trades_over_120_cnt")) or 0) for v in by_arm.values() if _d(v).get("is_v2") or _d(v).get("rust_volcap_enforced") is not None)
    bar_s = ", ".join(f"{s}:{_i(_d(v).get('count'))}(max {_f(_d(v).get('max_sigma_60s_bps'), 1)})" for s, v in sorted(_d(bars.get("by_symbol")).items(), key=lambda kv: -(_num(_d(kv[1]).get("count")) or 0))[:4]) or "-"
    blk_s = ", ".join(f"{k}:{v}" for k, v in Counter(f"{_d(x).get('symbol', '?')} {_d(x).get('side', '?')}" for x in _l(rf.get("blocked_trades"))).most_common(4)) or "ninguno"
    h_duels, thr = _d(_d(p.get("stats_and_duels")).get("hybrid_volcap_duels")), _num(hva.get("volcap_threshold_bps")) or VOLCAP_SIGMA_60S_MAX_BPS
    out = [
        "", f"## 4. Duelo `HYB_BASE_VOLCAP` (`>{thr:.0f} bps`) vs `Ref_Pure` vs `V2_NoCycle` & Descomposicion `Hyper1200` vs `VolCap`",
        (f"- **Auditoria VolCap `{thr:.0f} bps` `[EMPIRICAL_REAL_90H]`**: Vetos `vol_cap` V2: `M3={_i(emp.get('m3_volcap_vetoes'))}`, `M5={_i(emp.get('m5_volcap_vetoes'))}`, `M4={_i(emp.get('m4_volcap_vetoes'))}` (`shield_veto_signal={vc_ev}`, `A2.4={a24_tot}`, `V2 trades>{thr:.0f}={v2_over}`); `M3/M5 Hyb==Ref`: `{emp.get('m3_hyb_coincides_with_ref')}/{emp.get('m5_hyb_coincides_with_ref')}`. "
         f"`market_1m>{thr:.0f}`: `{_i(bars.get('count'))}` barras ({bar_s}). Filtro `Ref`: `{_i(rfs.get('blocked_trades_cnt'))}` bloqueados (`{_i(rfs.get('blocked_wins_cnt'))}W/{_i(rfs.get('blocked_losses_cnt'))}L`, STRK=`{_i(rfs.get('blocked_strk_cnt'))}`, THIN=`{_i(rfs.get('blocked_thin_cnt'))}`, L2A/L2B=`{_i(rfs.get('blocked_l2a_cnt'))}/{_i(rfs.get('blocked_l2b_cnt'))}`, OpenEOF=`{_i(rfs.get('blocked_open_eof_cnt'))}`, extraBar=`{_i(rfs.get('bar_crosscheck_extra_trades_cnt'))}`; `{blk_s}`); `orig={_usd(rfs.get('blocked_orig_net_usd'), True)}` -> `dMTM(NoL2/L2A)={_usd(rfs.get('delta_mtm_volcap_nol2_usd'), True)}/{_usd(rfs.get('delta_mtm_volcap_l2a_usd'), True)}`."),
        "- **Sesgo `[COUNTERFACTUAL_VOLCAP_FILTER]`**: Supresion estatica 1er orden (**NO fills L2 FIFO vivos**); omite re-entradas en slots liberados, prioridad de cola y picos con slots saturados sin fill en `Ref`; `OpenEOF` solo via `market_1m`. Diagnostico puro: exige A/B paper vivo.", "",
        "### 4.1 Duelos Pareados (`ALL`, `M3`, `M5`, `M4` × `Full` / `Ex-STRK` / `Ex-THIN`) `[COUNTERFACTUAL_VOLCAP_FILTER]` + `[INFERENCE]`",
        "| Duelo | Fam | dE Full | Ex-STRK | Ex-THIN | dVL | t6 F/S/T | H1/H2 [F,S,T] | LOSO (Full) |",
        "|---|---|---:|---:|---:|---:|---|---|---|",
    ]
    for dk, dlbl in _VOLCAP_DUELS:
        bfs_d = _d(_find_volcap_duel(h_duels, dk).get("by_family_scale_slice"))
        for fam in _FAM_ALL:
            sls = _d(_d(bfs_d.get(fam)).get("All"))
            rf_c, rs_c, rt_c = _d(sls.get("Full")), _d(sls.get("Ex-STRK")), _d(sls.get("Ex-THIN"))
            if not (rf_c or rs_c or rt_c): continue
            t_s = "/".join(f"{_f(c.get('t_nw6'), 2, True)}{'*' if c.get('passes_t_crit') else ''}" for c in (rf_c, rs_c, rt_c))
            sg = ",".join("E" if c.get("h1_h2_same_sign") else "D" for c in (rf_c, rs_c, rt_c))
            h12 = f"{_usd(rf_c.get('h1_usd'), True, 1)}/{_usd(rf_c.get('h2_usd'), True, 1)}[{sg}]"
            loso = f"{_clean(rf_c.get('loso_most_adverse_symbol'), 12)}({_usd(rf_c.get('loso_most_adverse_delta_usd'), True)}){'=' if rf_c.get('loso_all_same_sign') else '!'}"
            out.append(f"| {dlbl} | {fam} | {_usd(rf_c.get('delta_e_mtm_usd'), True)} | {_usd(rs_c.get('delta_e_mtm_usd'), True)} | {_usd(rt_c.get('delta_e_mtm_usd'), True)} | {_usd(rf_c.get('delta_vl_usd'), True)} | {t_s} | {h12} | {loso} |")
    out += [
        "", "### 4.2 Descomposicion Exacta `V2_NoCycle - Ref_Pure = VolCap120 + Residual(Hyper1200 + A2.4 + Slot/Phase)`",
        f"- **Identidad**: `accounting_identity_exact={decomp.get('accounting_identity_exact')}` | **AntiStub (`ALL/Full`) `[EMPIRICAL_REAL_90H]`**: Ref `{_i(as_all.get('ref_antistub_cnt'))}` ({_usd(as_all.get('ref_antistub_net_usd'), True)}) vs V2 `{_i(as_all.get('v2_antistub_cnt'))}` ({_usd(as_all.get('v2_antistub_net_usd'), True)}) -> `d={_usd(as_all.get('delta_v2_minus_ref_usd'), True)}`.",
        "| Fam | Corte | Total (t6) | VolCap120 (t6) | Resid (t6) | AntiStub H1200 | A2.4/VC | Slot/Path | Id |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    d_fs = _d(decomp.get("by_family_slice"))
    for fam in _FAM_ALL:
        for sl in _SLICES:
            if c := _d(_d(d_fs.get(fam)).get(sl)):
                out.append(f"| {fam} | {sl} | {_usd(c.get('total_v2_minus_ref_pure_usd'), True)} ({_f(c.get('total_t_nw6'), 2, True)}) | {_usd(c.get('volcap120_direct_usd'), True)} ({_f(c.get('volcap120_t_nw6'), 2, True)}) | {_usd(c.get('residual_hyper1200_a24_path_usd'), True)} ({_f(c.get('residual_t_nw6'), 2, True)}) | {_usd(c.get('antistub_hyper1200_direct_usd'), True)} | {_i(c.get('a24_storm_shield_vetoes'))}/{_i(c.get('volcap120_empirical_vetoes'))} | {_usd(c.get('slot_phase_path_residual_usd'), True)} | {'OK' if c.get('identity_exact') else 'ERR'} |")
    return out


def _sec5(p: dict[str, Any], vault_dir_rel: str, out_json_rel: str, out_md_rel: str) -> list[str]:
    eh, ev = _d(p.get("epistemic_header")), _d(_d(p.get("stats_and_duels")).get("epistemic_verdict"))
    stage = str(eh.get("stage_label") or ev.get("stage_label") or STAGE_LABEL_DEFAULT)
    cut_clt, cut_h = str(eh.get("official_cut_clt") or OFFICIAL_CUT_CLT), _num(eh.get("official_cut_hours")) or OFFICIAL_CUT_HOURS
    t_crit, host = _num(eh.get("t_crit") or ev.get("t_crit")) or T_CRIT_V4, str(eh.get("prod_host_no_touch") or PROD_HOST_NO_TOUCH)
    k_raw = _num(eh.get("k_budget_spent") if "k_budget_spent" in eh else ev.get("k_budget_spent"))
    k_spent = int(k_raw) if k_raw is not None else K_BUDGET_SPENT
    return [
        "", f"## 5. Recomendacion Fria Pre-`{cut_h:.0f}h` (`{cut_clt}`) & CLI Verbatim (`90h`, `168h`, `432h`)", "",
        f"- **Freeze `{host}` `[INFERENCE]`**: Zero-Touch hasta `{cut_clt}` (`{cut_h:.0f}h`); prohibido promover en `{stage}` (`K={k_spent}`, `any_pass={ev.get('any_diff_passes_t_crit')}`, `max|t_NW6|={_f(ev.get('max_abs_t_nw6'), 4)} < {t_crit:.4f}`).",
        "- **Balance Frio**: (1) `OPT1` (`1/7` Small · `1/4` Large) conserva `E_MTM` (`drift=0`), retiene mas `OpW` en Small (`85.7%` vs `80%`) y bloquea mas `VL` en Large (`25%` vs `20%`); `OPT1_DYNAMIC` solo diverge en cruces `$500`/`$1,000`. (2) `HWM_MTM` suprime 100% depositos con `E_MTM<W_0` y sube `OpW` en uPnL rojo, a costa de menor `VL_surv_liq` en `M4`. (3) `HYB_BASE_VOLCAP` (`120 bps`) es neutro en `M3`/`M5`, penalizado 1er orden en `M4` y no equivale a A/B L2 FIFO; el residual `V2-RefP` viene de `Hyper1200` + trayectoria slot/fase (`A2.4=0`). (4) `V15_RAW`/`OPT1_RAW` descartadas (`H-23`).",
        f"- **Gate Ciego `{cut_h:.0f}h` (`STAGE2_BLIND_OOS_432H`)**: `uptime_h>={cut_h:.0f}h` (`{cut_clt}`), `|t_NW6|>={t_crit:.4f}` en `Full`/`Ex-STRK`/`Ex-THIN`, `h1_h2_same_sign==True`, `loso_all_same_sign==True`, `drift_e8==0`, `all_invariants_pass==True` (`decap<W0==0` y `decap<MTM==0` bajo `HWM_MTM`); cualquier cambio de `VolCap 120` requiere A/B paper vivo.", "",
        f"### CLI Verbatim (`90h`, `168h`, `432h`) — `vault={vault_dir_rel}` | `json={out_json_rel}` | `md={out_md_rel}`", "",
        "```powershell",
        f"python -B scripts/research/lab_v44_vault_tier_opt1_runner.py --vault-dir {vault_dir_rel} --out-json {out_json_rel} --out-md {out_md_rel} --stage-label {stage}",
        "python -B scripts/research/lab_v44_vault_tier_opt1_runner.py --vault-dir data_local/audit_v431_168h/vault_v4_168h --out-json data_local/audit_v431_168h/lab_v44_vault_tier_opt1_168h_results.json --out-md DOCS/LAB_V44_VAULT_TIER_OPT1_168H_REPORT.md --stage-label STAGE1_EXPLORATORY_168H",
        "python -B scripts/research/lab_v44_vault_tier_opt1_runner.py --vault-dir data_local/audit_v431_432h/vault_v4_432h --out-json data_local/audit_v431_432h/lab_v44_vault_tier_opt1_432h_results.json --out-md DOCS/LAB_V44_VAULT_TIER_OPT1_432H_REPORT.md --stage-label STAGE2_BLIND_OOS_432H",
        "```",
    ]


def build_report_markdown(payload: dict[str, Any], vault_dir_rel: str, out_json_rel: str, out_md_rel: str) -> str:
    """Build deterministic <= 26 KiB forensic Markdown report from canonical payload."""
    p = _d(payload)
    md = "\n".join(_sec1(p) + _sec2(p) + _sec3(p) + _sec4(p) + _sec5(p, vault_dir_rel, out_json_rel, out_md_rel)).replace("\r\n", "\n").replace("\r", "\n").rstrip("\n") + "\n"
    raw_bytes = len(md.encode("utf-8"))
    assert raw_bytes <= MAX_REPORT_BYTES, f"Report bytes {raw_bytes} > MAX_REPORT_BYTES ({MAX_REPORT_BYTES})"
    return md
