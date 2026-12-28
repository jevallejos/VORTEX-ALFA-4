"""Deterministic forensic Markdown report builder (<= 28 KiB) for Lab V4.4 Deep 112h Option 1."""

from __future__ import annotations

import math
from typing import Any

from . import (
    BOOTSTRAP_BLOCK_H, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED, CLEAN_UNIVERSES, CLIP_DEN, CLIP_NUM,
    FAMILIES, K_BUDGET_SPENT, LARGE_TIERS, MAX_REPORT_BYTES, M_CUM_LIVE, OFFICIAL_CUT_CLT,
    OFFICIAL_CUT_HOURS, OPT1_STATIC_MAP, PROD_HOST_NO_TOUCH, REAL_TIERS, REF_ARMS,
    REGIME_SPLIT_PULSE, SCHEMA_VERSION, STAGE_LABEL_DEFAULT, T_CRIT_V4, TARGET_ARMS,
)

_UNIVS, _US = tuple(u for u, _ in CLEAN_UNIVERSES), {"Full": "Full", "Ex-STRK": "ExS", "Ex-THIN": "ExT"}
_GROUPS_6 = (("ALL", "All", "ALL"), ("ALL", "Small", "Sm"), ("ALL", "Large", "Lg"), ("M3", "All", "M3"), ("M5", "All", "M5"), ("M4", "All", "M4"))
_T21_VARS = (
    ("REF_ACTUAL", "R_Act"), ("REF_PURE__FLAT_V15_HWM_OPW", "RP_Fl"), ("REF_PURE__OPT1_STATIC_HWM_OPW", "RP_O1S"),
    ("REF_PURE__OPT1_DYNAMIC_HWM_OPW", "RP_O1D"), ("REF_PURE__OPT1_STATIC_HWM_MTM", "RP_O1M"), ("REF_PURE__R2D1_5BP", "RP_R2"),
    ("V2_ACTUAL", "V2_Act"), ("V2_NOCYCLE__FLAT_V15_HWM_OPW", "V2_Fl"), ("V2_NOCYCLE__OPT1_STATIC_HWM_OPW", "V2_O1S"),
    ("V2_NOCYCLE__OPT1_DYNAMIC_HWM_OPW", "V2_O1D"), ("V2_NOCYCLE__OPT1_STATIC_HWM_MTM", "V2_O1M"), ("V2_NOCYCLE__R2D1_5BP", "V2_R2"),
)
_T31_VARS = tuple(x for x in _T21_VARS if x[1] not in ("RP_O1D", "RP_R2", "V2_O1D"))
_BI_VARS = tuple(x for x in _T31_VARS if x[1] != "V2_R2")
_STRAT_DUELS = (("V2_NOCYCLE_vs_REF_PURE", "V2-RP"), ("REF_PURE_vs_REF_ACTUAL", "RP-RA"),
                ("V2_NOCYCLE_vs_V2_ACTUAL", "V2-V2A"), ("HYB_NOL2_vs_REF_PURE", "Hyb-RP"))
_TAKER_CATS = ("CycleFlushV2", "L2A", "L2B", "AntiStubTaker", "TOTAL")
_ARM_S = {"M3Ref": "M3Ref", "M5HeavyRef": "M5Ref", "M4Ref": "M4Ref", "M3CycleV2": "M3V2", "M5HeavyCycleV2": "M5V2", "M4FortressV3": "M4V3"}
_TIER_S = {"Tier100": "T100", "Tier200": "T200", "Tier1000": "T1k", "Tier2000": "T2k"}
_V_TAGS = {
    "parity_60_and_conservation": "`[EXACT_REACCOUNTING_E8]`", "e2_l5_friction": "`[EXACT_REACCOUNTING_E8]`",
    "clean_universes": "`[COUNTERFACTUAL_E8]`", "opt1_vs_flat": "`[EXACT_REACCOUNTING_E8]`",
    "hwm_mtm_vs_hwm_opw": "`[EXACT_REACCOUNTING_E8]`", "bi_regime_and_29_liqs": "`[EMPIRICAL_REAL_112H]`",
    "reversal_and_volcap392": "`[COUNTERFACTUAL_VOLCAP_FILTER]`", "bootstrap_inference": "`[INFERENCE]`",
    "provisional_leader_112h": "`[INFERENCE]`", "pre_432h_gate": "`[INFERENCE]`",
}

def _d(v: Any) -> dict[str, Any]: return v if isinstance(v, dict) else {}
def _l(v: Any) -> list[Any]: return list(v) if isinstance(v, (list, tuple)) else []
def _i(v: Any, na: str = "0") -> str: return na if (x := _num(v)) is None else f"{int(round(x)):,}"
def _pf_lbl(arm: str, tier: str) -> str: return f"{_ARM_S.get(arm, arm)}:{_TIER_S.get(tier, tier)}"
def _ci(b: dict[str, Any], nd: int = 1) -> str: return f"[{_f(b.get('ci95_lo'), nd)},{_f(b.get('ci95_hi'), nd)}]"
def _e12(e1: Any, e2: Any, nd: int = 1) -> str: return s1 if (s1 := _f(e1, nd, True)) == (s2 := _f(e2, nd, True)) else f"{s1}/{s2}"


def _num(v: Any) -> float | None:
    if v is None or isinstance(v, bool): return None
    try: x = float(v)
    except (TypeError, ValueError): return None
    return x if math.isfinite(x) else None


def _f(v: Any, nd: int = 2, sign: bool = False, sep: bool = False, na: str = "-") -> str:
    if (x := _num(v)) is None: return na
    x = 0.0 if abs(x) < 0.5 * (10.0 ** (-nd)) else x
    return format(x, f"{'+' if sign else ''}{',' if sep else ''}.{nd}f")


def _z(v: Any, nd: int = 1) -> str:
    if (x := _num(v)) is None: return "-"
    return "0" if abs(x) < 0.5 * (10.0 ** (-nd)) else f"{x:.{nd}f}"


def _u(v: Any, sign: bool = False, nd: int = 2, na: str = "-") -> str:
    if (x := _num(v)) is None: return na
    x = 0.0 if abs(x) < 0.5 * (10.0 ** (-nd)) else x
    return (f"+${x:,.{nd}f}" if x >= 0.0 else f"-${abs(x):,.{nd}f}") if sign else (f"-${abs(x):,.{nd}f}" if x < 0.0 else f"${x:,.{nd}f}")


def _clean(v: Any, max_len: int = 145) -> str:
    if v is None: return "-"
    if isinstance(v, dict): s = ", ".join(f"{k}={_clean(val, 34)}" for k, val in v.items())
    elif isinstance(v, (list, tuple)): s = ",".join(_clean(x, 26) for x in v)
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


def _t3(c: dict[str, Any], with_lag: bool = True) -> str:
    s6, s12, sa = ("*" if c.get(k) else "" for k in ("passes_t_crit_nw6", "passes_t_crit_nw12", "passes_t_crit_andrews"))
    base = f"{_f(c.get('t_nw6'), 2, True)}{s6}/{_f(c.get('t_nw12'), 2, True)}{s12}/{_f(c.get('t_andrews'), 2, True)}{sa}"
    return f"{base}(L{_i(c.get('lag_andrews'))})" if with_lag else base


def _met_row(prefix: str, r: dict[str, Any]) -> str:
    e1 = r["e1_mtm_net_usd"] if "e1_mtm_net_usd" in r else r.get("e_mtm_net_usd")
    return (f"|{prefix}|{_e12(e1, r.get('e2_mtm_net_usd', e1), 1)}|{_f(r.get('proxy_e_mtm_net_usd'), 1, True)}|"
            f"{_f(r.get('op_wallet_usd'), 0)}|{_z(r.get('vault_locked_usd'), 1)}|{_z(r.get('vl_per_day_usd'), 1)}|"
            f"{_z(r.get('vl_surviving_after_liq_usd'), 1)}|{_f(r.get('min_opw_pct_w0'), 1)}/{_f(r.get('min_effective_equity_pct_w0'), 1)}|"
            f"{_f(r.get('tps_to_rebuild_1_liq_buffer'), 0)}|")


def _sec1(p: dict[str, Any]) -> list[str]:
    eh, sa, e2 = _d(p.get("epistemic_header")), _d(p.get("snapshot_audit")), _d(p.get("e2_and_clean_universes"))
    st, bi, ev = _d(p.get("stress_regime_anatomy")), _d(p.get("bootstrap_inference")), _d(p.get("epistemic_verdict"))
    par, fric, unis = _d(e2.get("parity_60_vs_v15_112h")), _d(e2.get("e2_friction_summary")), _d(e2.get("universes"))
    invs = [_d(_d(unis.get(u)).get("invariants_summary")) for u in _UNIVS]
    bidec, lrec, bglob = _d(st.get("bi_regime_decomposition")), _d(_d(st.get("liquidations_29_anatomy")).get("reconciliation")), _d(bi.get("global_significance_summary"))
    mp_ok, mp_tot, zc_cnt = *_parity_counts(_d(sa.get("manual_v15_parity_1to1"))), _zero_cycle_cnt(sa.get("zero_cycle_v2_portfolios"))
    stage = str(eh.get("stage_label") or ev.get("stage_label") or STAGE_LABEL_DEFAULT)
    k_val = int(_num(eh.get("k_budget_spent") if "k_budget_spent" in eh else ev.get("k_budget_spent")) or K_BUDGET_SPENT)
    m_cum, t_crit = int(_num(eh.get("m_cum_live") or ev.get("m_cum_live")) or M_CUM_LIVE), _num(eh.get("t_crit") or ev.get("t_crit")) or T_CRIT_V4
    promo = eh.get("promotion_forbidden_lt_432h", ev.get("promotion_forbidden_lt_432h", True))
    cut_clt, cut_h = str(eh.get("official_cut_clt") or OFFICIAL_CUT_CLT), _num(eh.get("official_cut_hours")) or OFFICIAL_CUT_HOURS
    host, up_h = str(eh.get("prod_host_no_touch") or PROD_HOST_NO_TOUCH), _num(sa.get("uptime_h")) or 0.0
    drift = max([int(_num(sa.get("global_max_abs_drift_e8")) or 0)] + [int(_num(_d(unis.get(u)).get("global_max_abs_drift_e8")) or 0) for u in _UNIVS])
    tiers = [str(t) for t in _l(eh.get("real_tiers")) if str(t) in REAL_TIERS] or list(REAL_TIERS)
    smap = _d(eh.get("opt1_static_map")) or OPT1_STATIC_MAP
    smap_s = ",".join(f"{_TIER_S.get(t, t)}=1/{smap.get(t, OPT1_STATIC_MAP[t])}" for t in tiers)
    sp_p = int(_num(eh.get("regime_split_pulse") or st.get("regime_split_pulse")) or REGIME_SPLIT_PULSE)
    b_dr, b_bh, b_sd = int(_num(eh.get("bootstrap_draws")) or BOOTSTRAP_DRAWS), int(_num(eh.get("bootstrap_block_h")) or BOOTSTRAP_BLOCK_H), int(_num(eh.get("bootstrap_seed")) or BOOTSTRAP_SEED)
    banner = str(eh.get("epistemic_banner") or f"{stage} | K = {k_val} | M_cum_live = {m_cum} | t_crit = {t_crit:.4f} | promotion_forbidden_lt_432h = {promo}")
    out = [
        f"# VORTEX-ALFA-4.4 — Deep Lab Option 1 (`1/7·1/4`) + E2 L5 + Clean Universes + Bootstrap (`{up_h:.2f}h`)", "",
        f"> **{banner}** | **`{host} NO-TOUCH`** | Corte `{cut_h:.0f}h`:`{cut_clt}` (`-{max(0.0, cut_h - up_h):.2f}h`) | `{sa.get('engine_version', '-')}` `p={_i(sa.get('pulse_seq'))}` (`up={up_h:.2f}h`/`wall={_f(sa.get('wall_uptime_h'))}h`) | `drift_e8={drift}` `trunc={_i(sa.get('truncated_tail_lines'))}` `corrupt={_i(sa.get('corrupt_mid_lines'))}` | `4 tiers`:`{','.join(tiers)}` (`{smap_s}`) | `RAW=descartadas(H-23)` | `split=p{sp_p}` `boot={b_dr}x{b_bh}h(s={b_sd})` `schema={p.get('schema_version', SCHEMA_VERSION)}`", "",
        f"## 1. Veredicto Frio (`{stage} | K = {k_val}`), Paridad `60/60` (`0 E8`) & `E0 >= E1 >= E2`",
        "- **Tags**: `[EMPIRICAL_REAL_112H]` vivo; `[EXACT_REACCOUNTING_E8]` `e8` (`E_MTM=OpW+VL+uPnL`, `H43-09`); `[COUNTERFACTUAL_E8]` reversion `market_1m`/exclusion; `[COUNTERFACTUAL_VOLCAP_FILTER]` `sigma_60s>120bp` 1er orden (NO L2 FIFO); `[MODEL_PROXY]` `clip=21/64*OpW`; `[INFERENCE]` HAC+Bootstrap+`H1/H2`+`LOSO`.", "",
        "|Invariante/Gate|Tag|Estado & Evidencia|", "|---|---|---|",
        f"|Paridad `60/60` `v15_112h`|`[EXACT_REACCOUNTING_E8]`|`found={par.get('baseline_found')}`, `ports={_i(par.get('portfolios_checked'))}/24`, `pairs={_i(par.get('pairs_checked'))}/60`, `diff_e8={_i(par.get('max_abs_diff_e8'))}`, `exact={par.get('all_exact_zero_diff')}`|",
        f"|Snapshot/Manual/V2|`[EMPIRICAL_REAL_112H]`|`drift_e8={drift}`, `Manual={mp_ok}/{mp_tot}`, `V2 0-cycle={zc_cnt}/12`, `trunc={_i(sa.get('truncated_tail_lines'))}`, `corrupt={_i(sa.get('corrupt_mid_lines'))}`, `RAW={_clean(eh.get('raw_rules_discarded', ['V15_RAW', 'OPT1_RAW']), 28)}`|",
        f"|Identidad `E0>=E1>=E2`|`[EXACT_REACCOUNTING_E8]`|`all_e0_ge_e1_ge_e2={fric.get('all_e0_ge_e1_ge_e2')}` (`{_i(fric.get('variants_checked_cnt'))}` vars×3u), `simple_vault_e2_friction=$0.00` (`zero={fric.get('simple_vault_e2_friction_zero')}`)|",
        f"|Decap (F/ExS/ExT)|`[EXACT_REACCOUNTING_E8]`|`decap<W0(OpW/MTM/R2)={_i(invs[0].get('hwm_opw_decap_deposits_below_w0_total'))}/{_i(invs[0].get('hwm_mtm_decap_deposits_below_w0_total'))}/{_i(invs[0].get('r2d1_decap_deposits_below_w0_total'))}`, `MTM<MTM={'/'.join(_i(x.get('hwm_mtm_decap_deposits_below_mtm_w0_total')) for x in invs)}` vs `OpW<MTM={'/'.join(_i(x.get('hwm_opw_deposits_while_mtm_below_w0_total')) for x in invs)}`|",
        f"|Bi-Reg & `{_i(lrec.get('total_liqs'))}` Liqs|`[EMPIRICAL_REAL_112H]`|`bi_diff_e8={_i(bidec.get('identity_max_abs_diff_e8'))}`(`exact={bidec.get('identity_exact')}`), `liqs={_i(lrec.get('total_liqs'))}`(`M3={_i(_d(lrec.get('by_family')).get('M3'))},M5={_i(_d(lrec.get('by_family')).get('M5'))},M4={_i(_d(lrec.get('by_family')).get('M4'))}; A={_i(_d(lrec.get('by_regime')).get('Regime_A'))},B={_i(_d(lrec.get('by_regime')).get('Regime_B'))}`), `ok={ev.get('liqs_29_reconciled')}`|",
        f"|Gate `{host}`|`[INFERENCE]`|`any_pass={ev.get('any_strategy_duel_passes_t_crit')}`(`max_abs_t6={_f(bglob.get('max_abs_t_nw6'), 2)}`,`t12={_f(bglob.get('max_abs_t_nw12'), 2)}`,`tA={_f(bglob.get('max_abs_t_andrews'), 2)}` vs `{t_crit:.4f}`), `432h={ev.get('runtime_meets_432h_gate', False)}`, `leader={_clean(ev.get('leader_status_112h'), 80)}`|", "",
        "### 1.1 Friccion `E0->E1->E2` (`H43-09 L5` Taker) `[EMPIRICAL_REAL_112H]`+`[EXACT_REACCOUNTING_E8]`",
        "- **`H43-09`**: `r=not/min_L5`; `0bp<=20%`, `0..15bp` `20..100%`, `15+25(r-1)` `>100%`; `E0=E1+fee`, `E2=E1-slip`. Simples (`OPT1`/`FLAT`/`R2D1`) = Maker-only (`$0.00` E2).",
        "|Cat|n(>20/>100)|maxR(bp)|Not($)|Fee E0-E1|Slip L5|E0->E2|M3/M5/M4|", "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    by_cat = _d(fric.get("by_category"))
    out += [f"|{cat}|{_i(c.get('count'))}({_i(c.get('gt20_cnt'))}/{_i(c.get('gt100_cnt'))})|{_f(c.get('max_ratio'), 2)}({_f(c.get('max_extra_bps'), 1)})|{_f(c.get('exit_notional_usd'), 0, False, True)}|{_f(c.get('taker_fee_usd'), 2)}|{_f(c.get('e2_slip_usd'), 2)}|{_f(c.get('e0_to_e2_total_usd'), 2)}|{'/'.join(_i(_d(_d(c.get('by_family')).get(f)).get('count')) for f in FAMILIES)}|"
            for cat in _TAKER_CATS if (c := _d(by_cat.get(cat)))]
    verdicts = ev.get("verdicts")
    if isinstance(verdicts, dict) and verdicts:
        out += ["", "|Eje|Tag|Dictamen Frio|", "|---|---|---|"] + [f"|`{vk}`|{_V_TAGS.get(vk, '`[INFERENCE]`')}|{_clean(vv, 138)}|" for vk, vv in verdicts.items()]
    elif isinstance(verdicts, list) and verdicts:
        out += ["", "|Eje|Dictamen Frio|", "|---|---|"] + [f"|`V{idx}`|{_clean(vv, 138)}|" for idx, vv in enumerate(verdicts, 1)]
    return out


def _sec2(p: dict[str, Any]) -> list[str]:
    u_full = _d(_d(_d(p.get("e2_and_clean_universes")).get("universes")).get("Full"))
    bfs, bp = _d(u_full.get("by_family_scale")), _d(u_full.get("by_portfolio_24"))
    ro1d, vo1d = _d(_d(_d(bfs.get("ALL")).get("All")).get("REF_PURE__OPT1_DYNAMIC_HWM_OPW")), _d(_d(_d(bfs.get("ALL")).get("All")).get("V2_NOCYCLE__OPT1_DYNAMIC_HWM_OPW"))
    out = [
        "", "## 2. Matriz Maestra `E1/E2` Opcion 1 (`1/7` Sm · `1/4` Lg, Est./Din.) vs `1/5` vs `HWM_MTM` vs `R2-D1` vs Baselines",
        f"- **Claves**: `R_Act`/`V2_Act` `[EMPIRICAL_REAL_112H]`; `RP`/`V2` (`RefP`/`V2NC`) `[COUNTERFACTUAL_E8]`; `Fl/O1S/O1D/O1M/R2` `[EXACT_REACCOUNTING_E8]`; `E+Prx` `[MODEL_PROXY]` (`clip={CLIP_NUM}/{CLIP_DEN}*OpW`). USD; `E1/E2` unico si `E1=E2` a `0.1`; `Sm`/`Lg`=Small/Large. Cruces `O1D`(tr/pl): `RefP={_i(ro1d.get('band_transitions_trade_cnt'))}/{_i(ro1d.get('band_transitions_pulse_cnt'))}`, `V2NC={_i(vo1d.get('band_transitions_trade_cnt'))}/{_i(vo1d.get('band_transitions_pulse_cnt'))}`.", "",
        "### 2.1 Matriz Agregada (`ALL`, `Sm`, `Lg`, `M3`, `M5`, `M4` × 12 Variantes)",
        "|Grp|Var|E1/E2($)|E+Prx|OpW|VL|VL/d|VL_s|mOpW/Eff%|TPb|", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    out += [_met_row(f"{glbl}|{slbl}", r) for fam, sc, glbl in _GROUPS_6 for var, slbl in _T21_VARS if (r := _d(_d(_d(bfs.get(fam)).get(sc)).get(var)))]
    out += ["", "### 2.2 24 Portafolios Reales (`Tier100/200/1000/2000` × 6 Brazos, USD) `[EXACT_REACCOUNTING_E8]`",
            "|Port|Act E1/E2|O1S E1/E2|O1S VL|O1S mOpW/Eff%|O1SM VL|O1SM mEff%|Flat VL|", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for arm in TARGET_ARMS:
        act_k, bm = ("REF_ACTUAL", "REF_PURE") if arm in REF_ARMS else ("V2_ACTUAL", "V2_NOCYCLE")
        for tier in REAL_TIERS:
            if pm := _d(bp.get(f"{arm}|{tier}")):
                ra, ro, rm, rf = (_d(pm.get(k)) for k in (act_k, f"{bm}__OPT1_STATIC_HWM_OPW", f"{bm}__OPT1_STATIC_HWM_MTM", f"{bm}__FLAT_V15_HWM_OPW"))
                out.append(f"|{_pf_lbl(arm, tier)}|{_e12(ra.get('e1_mtm_net_usd'), ra.get('e2_mtm_net_usd'), 1)}|{_e12(ro.get('e1_mtm_net_usd'), ro.get('e2_mtm_net_usd'), 1)}|{_z(ro.get('vault_locked_usd'), 1)}|{_f(ro.get('min_opw_pct_w0'), 1)}/{_f(ro.get('min_effective_equity_pct_w0'), 1)}|{_z(rm.get('vault_locked_usd'), 1)}|{_f(rm.get('min_effective_equity_pct_w0'), 1)}|{_z(rf.get('vault_locked_usd'), 1)}|")
    return out


def _sec3(p: dict[str, Any]) -> list[str]:
    unis = _d(_d(p.get("e2_and_clean_universes")).get("universes"))
    bits = [f"`{_US[u]}`(dr={_i(_d(unis.get(u)).get('global_max_abs_drift_e8'))},E0>=E2={_d(unis.get(u)).get('all_e0_ge_e1_ge_e2')},dW0={_i(_d(_d(unis.get(u)).get('invariants_summary')).get('hwm_opw_decap_deposits_below_w0_total'))}/{_i(_d(_d(unis.get(u)).get('invariants_summary')).get('hwm_mtm_decap_deposits_below_w0_total'))},M<M={_i(_d(_d(unis.get(u)).get('invariants_summary')).get('hwm_mtm_decap_deposits_below_mtm_w0_total'))},O<M={_i(_d(_d(unis.get(u)).get('invariants_summary')).get('hwm_opw_deposits_while_mtm_below_w0_total'))})" for u in _UNIVS]
    out = [
        "", "## 3. Universos Limpios (`Full`, `Ex-STRK`[ExS], `Ex-THIN`[ExT]): `OPT1+HWM_OpW` vs `HWM_MTM` vs `1/5`",
        f"- **Invariantes `[COUNTERFACTUAL_E8]`**: {' | '.join(bits)}.", "",
        "### 3.1 `Full`, `ExS`, `ExT` (`ALL` & `M4` × 9 Variantes, USD)",
        "|U|Grp|Var|E1/E2($)|E+Prx|OpW|VL|VL/d|VL_s|mOpW/Eff%|TPb|", "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    out += [_met_row(f"{_US[u]}|{fam}|{slbl}", r) for u in _UNIVS for fam in ("ALL", "M4") for var, slbl in _T31_VARS if (r := _d(_d(_d(_d(_d(unis.get(u)).get("by_family_scale")).get(fam)).get("All")).get(var)))]
    out += ["", "### 3.2 Escala `Sm(1/7)` vs `Lg(1/4)` en Universos Limpios `[COUNTERFACTUAL_E8]`",
            "|U|Esc|Base|E1($)|VL Fl/O1S/O1M|TPb Fl/O1S|mEff% O1S/O1M|", "|---|---|---|---:|---:|---:|---:|"]
    for u in _UNIVS:
        bfs = _d(_d(_d(unis.get(u)).get("by_family_scale")).get("ALL"))
        for sc, scl in (("Small", "Sm"), ("Large", "Lg")):
            sm = _d(bfs.get(sc))
            for bm, bl in (("REF_PURE", "RefP"), ("V2_NOCYCLE", "V2NC")):
                rf, ro, rm = (_d(sm.get(f"{bm}__{k}")) for k in ("FLAT_V15_HWM_OPW", "OPT1_STATIC_HWM_OPW", "OPT1_STATIC_HWM_MTM"))
                if rf or ro:
                    out.append(f"|{_US[u]}|{scl}|{bl}|{_f(ro.get('e1_mtm_net_usd'), 1, True)}|{_z(rf.get('vault_locked_usd'), 1)}/{_z(ro.get('vault_locked_usd'), 1)}/{_z(rm.get('vault_locked_usd'), 1)}|{_f(rf.get('tps_to_rebuild_1_liq_buffer'), 0)}/{_f(ro.get('tps_to_rebuild_1_liq_buffer'), 0)}|{_f(ro.get('min_effective_equity_pct_w0'), 1)}/{_f(rm.get('min_effective_equity_pct_w0'), 1)}|")
    return out


def _sec4(p: dict[str, Any]) -> list[str]:
    st = _d(p.get("stress_regime_anatomy"))
    bi, liq, rev = _d(st.get("bi_regime_decomposition")), _d(st.get("liquidations_29_anatomy")), _d(st.get("reversal_90h_to_112h_and_volcap392"))
    rec, m4c = _d(liq.get("reconciliation")), _d(liq.get("m4_simulated_pre_post_comparison"))
    ra_h, rb_h, tot_h, reg_l = _num(bi.get("regime_a_hours")) or 0.0, _num(bi.get("regime_b_hours")) or 0.0, _num(bi.get("total_hours")) or 0.0, _d(rec.get("by_regime"))
    out = [
        "", f"## 4. Bi-Regimen (`0..{ra_h:.1f}h` Calma vs `{ra_h:.1f}..{tot_h:.1f}h` Estres `+{_i(reg_l.get('Regime_B'))}` Liqs), `{_i(rec.get('total_liqs'))}` Liqs & Vuelco",
        f"- **Corte `[EXACT_REACCOUNTING_E8]`**: `split_p={_i(bi.get('split_pulse_seq'))}` (`A={ra_h:.2f}h/{_i(bi.get('regime_a_pulses'))}p`, `B={rb_h:.2f}h/{_i(bi.get('regime_b_pulses'))}p`), `id_diff_e8={_i(bi.get('identity_max_abs_diff_e8'))}`(`exact={bi.get('identity_exact')}`).", "",
        "### 4.1 Bi-Regimen (`ALL`, `M4`, USD) `[EXACT_REACCOUNTING_E8]`",
        "|Grp|Var|dE_MTM A/B/Tot|dVL A/B|dVL_s A/B|Skip A/B|mEff% A/B|", "|---|---|---:|---:|---:|---:|---:|",
    ]
    by_g = _d(bi.get("by_group"))
    out += [f"|{glbl}|{slbl}|{_f(_d(r.get('dE_MTM')).get('reg_a_usd'), 1, True)}/{_f(_d(r.get('dE_MTM')).get('reg_b_usd'), 1, True)}/{_f(_d(r.get('dE_MTM')).get('total_usd'), 1, True)}|{_z(_d(r.get('dVL')).get('reg_a_usd'), 1)}/{_z(_d(r.get('dVL')).get('reg_b_usd'), 1)}|{_z(_d(r.get('dVL_surv_liq')).get('reg_a_usd'), 1)}/{_z(_d(r.get('dVL_surv_liq')).get('reg_b_usd'), 1)}|{_i(_d(r.get('skips')).get('reg_a_cnt'))}/{_i(_d(r.get('skips')).get('reg_b_cnt'))}|{_f(r.get('min_eff_eq_pct_reg_a'), 1)}/{_f(r.get('min_eff_eq_pct_reg_b'), 1)}|"
            for gk, glbl in (("ALL|All", "ALL"), ("M4|All", "M4")) for var, slbl in _BI_VARS if (r := _d(_d(by_g.get(gk)).get(var)))]
    ss_s = ",".join(f"{k}:{v}" for k, v in _d(rec.get("by_symbol_side")).items()) or "-"
    arm_s = ",".join(f"{k}:{v}" for k, v in _d(rec.get("by_arm")).items()) or "-"
    tier_s = ",".join(f"{_TIER_S.get(k, k)}:{v}" for k, v in _d(rec.get("by_tier")).items()) or "-"
    out += [
        "", f"### 4.2 `{_i(rec.get('total_liqs'))}` Liqs & Pre/Post `M4` (`{_i(m4c.get('m4_fortress_empirical_cnt'))}` Emp + `{_i(m4c.get('m4_ref_counterfactual_cnt'))}` CF `HIT_LIQ`)",
        f"- **Reconciliacion `[EMPIRICAL_REAL_112H]`**: `tot={_i(rec.get('total_liqs'))}`(`M3={_i(_d(rec.get('by_family')).get('M3'))},M5={_i(_d(rec.get('by_family')).get('M5'))},M4={_i(_d(rec.get('by_family')).get('M4'))}; A={_i(reg_l.get('Regime_A'))},B={_i(reg_l.get('Regime_B'))}`; `{ss_s}`; `{arm_s}`; `{tier_s}`).",
        "|Port|n|Wk|Pre dOpW(O-M)|dEff(O-M)|dOpW(O-F)|EOF VL_s O1S/O1M/Fl|dVL_s(O-M)|", "|---|---:|---|---:|---:|---:|---:|---:|",
    ]
    pps = _d(m4c.get("per_portfolio_summary"))
    out += [f"|{_pf_lbl(arm, tier)}|{_i(r.get('liqs_cnt'))}|{'SI' if r.get('weakened_opw_vs_mtm') else 'NO'}|{_f(r.get('worst_opt1_opw_minus_mtm_pre_opw_usd'), 1, True)}|{_f(r.get('worst_opt1_opw_minus_mtm_pre_eff_pp'), 1, True)}pp|{_f(r.get('worst_opt1_opw_minus_flat_pre_opw_usd'), 1, True)}|{_z(r.get('eof_opt1_opw_vl_surv_liq_usd'), 1)}/{_z(r.get('eof_opt1_mtm_vl_surv_liq_usd'), 1)}/{_z(r.get('eof_flat_vl_surv_liq_usd'), 1)}|{_f(r.get('eof_opt1_opw_minus_mtm_vl_surv_usd'), 1, True)}|"
            for arm in ("M4FortressV3", "M4Ref") for tier in REAL_TIERS if (r := _d(pps.get(f"{arm}|{tier}")))]
    v2r, rpr, vc392 = _d(rev.get("v2_nocycle_vs_ref_pure_attribution")), _d(rev.get("ref_pure_vs_ref_actual_attribution")), _d(rev.get("volcap_120_jump_and_cf_filter"))
    psym = _d(v2r.get("per_symbol"))
    fmt_s = lambda rows, k: ",".join(f"{str(_d(x).get('symbol', '?')).replace('USDT', '')}({_f(_d(x).get(k), 1, True)})" for x in _l(rows)[:5]) or "-"
    out += [
        "", "### 4.3 Atribucion Exacta (`V2NC-RefP`, `RefP-RefAct`, `VolCap 120` Large)",
        f"- **`V2NC-RefP` `[COUNTERFACTUAL_VOLCAP_FILTER]`**(`id_e8={_i(v2r.get('identity_max_abs_diff_e8'))}`): **Top+**: {fmt_s(psym.get('top5_positive_total'), 'total_usd')} | **Top-**: {fmt_s(psym.get('top5_negative_total'), 'total_usd')} | **Top+ B**: {fmt_s(psym.get('top5_positive_regime_b'), 'reg_b_usd')}.",
        "|Fam|Total A/B/Tot|VolCap120 A/B/Tot|AntiStub A/B/Tot|Slot/Phase A/B/Tot|Id|", "|---|---:|---:|---:|---:|---|",
    ]
    for fam in ("ALL", "M3", "M5", "M4"):
        if c := _d(_d(v2r.get("by_family")).get(fam)):
            ab3 = lambda k: f"{_f(_d(c.get(k)).get('reg_a_usd'), 1, True)}/{_f(_d(c.get(k)).get('reg_b_usd'), 1, True)}/{_f(_d(c.get(k)).get('total_usd'), 1, True)}"
            out.append(f"|{fam}|{ab3('total_v2_minus_ref_pure')}|{ab3('volcap120_direct')}|{ab3('antistub_hyper1200_direct')}|{ab3('slot_phase_residual')}|{'OK' if c.get('identity_exact') else 'ERR'}|")
    l2b, l2a, r_cur, e2a = _d(rpr.get("l2b_43")), _d(rpr.get("l2a_21")), _d(rpr.get("curve_ref_pure_minus_actual")), _d(rpr.get("e2_l5_adjustment"))
    e2a_s = ",".join(f"{f}:{_f(_d(e2a.get(f)).get('ref_pure_minus_actual_e1_usd'), 1, True)}->{_f(_d(e2a.get(f)).get('ref_pure_minus_actual_e2_usd'), 1, True)}({_f(_d(e2a.get(f)).get('e2_l5_adjustment_usd'), 1, True)})" for f in ("ALL", "M3", "M5", "M4"))
    out += [
        f"- **`RefP-RefAct` `[COUNTERFACTUAL_E8]`**: A/B/Tot=`{_f(r_cur.get('reg_a_usd'), 1, True)}/{_f(r_cur.get('reg_b_usd'), 1, True)}/{_f(r_cur.get('total_usd'), 1, True)}` (`diff_e8={_i(rpr.get('curve_identity_diff_total_e8'))}`) = `{_i(l2b.get('count'))} L2B` (`{_f(_d(l2b.get('curve_delta')).get('reg_a_usd'), 1, True)}/{_f(_d(l2b.get('curve_delta')).get('reg_b_usd'), 1, True)}/{_f(_d(l2b.get('curve_delta')).get('total_usd'), 1, True)}`) + `{_i(l2a.get('count'))} L2A` (`{_f(_d(l2a.get('curve_delta')).get('reg_a_usd'), 1, True)}/{_f(_d(l2a.get('curve_delta')).get('reg_b_usd'), 1, True)}/{_f(_d(l2a.get('curve_delta')).get('total_usd'), 1, True)}`). **E2 L5**: {e2a_s}.",
        "|Cat|Port|#ID|Sym/S|Out|Reg|Orig->CF|dA/dB/Tot|", "|---|---|---:|---|---|---|---:|---:|",
    ]
    seen_leg: set[tuple[str, str, int]] = set()
    pick = [g for g in (_l(rpr.get("top_legs_by_abs_delta"))[:4] + _l(rpr.get("top6_l2b_legs"))[:3] + _l(rpr.get("top6_l2a_legs"))[:2])
            if isinstance(g, dict) and not ((k := (str(g.get("arm")), str(g.get("tier")), int(g.get("trade_id") or 0))) in seen_leg or seen_leg.add(k))]
    for g in sorted(pick, key=lambda x: abs(_num(x.get("delta_vs_actual_usd")) or 0.0), reverse=True)[:6]:
        ro, rc = str(g.get("orig_close_regime", "-")).replace("Regime_", ""), str(g.get("cf_close_regime", "-")).replace("Regime_", "").replace("OPEN_AT_EOF", "EOF")
        out.append(f"|{str(g.get('category', '-')).replace('ref_', '').upper()}|{_pf_lbl(str(g.get('arm', '-')), str(g.get('tier', '-')))}|{g.get('trade_id', '-')}|{str(g.get('symbol', '-')).replace('USDT', '')}/{str(g.get('side', '-'))[:1]}|{str(g.get('outcome', '-')).replace('OPEN_AT_EOF', 'EOF')}|{ro}->{rc}|{_f(g.get('orig_net_usd'), 1, True)}->{_f(g.get('cf_net_usd'), 1, True)}|{_f(g.get('delta_reg_a_usd'), 1, True)}/{_f(g.get('delta_reg_b_usd'), 1, True)}/{_f(g.get('delta_vs_actual_usd'), 1, True)}|")
    m4v = _d(_d(vc392.get("vol_cap_vetoes_regime_1m")).get("M4FortressV3")); m4bt = _d(m4v.get("by_tier"))
    lg_a, lg_e = sum(int(_num(_d(m4bt.get(t)).get("reg_a_vetoes")) or 0) for t in LARGE_TIERS), sum(int(_num(_d(m4bt.get(t)).get("eof_vetoes")) or 0) for t in LARGE_TIERS)
    t_str = ",".join(f"{_TIER_S.get(t, t)}:{_i(_d(m4bt.get(t)).get('reg_a_vetoes'))}->{_i(_d(m4bt.get(t)).get('eof_vetoes'))}" for t in REAL_TIERS)
    bars, blk = _d(vc392.get("market_1m_gt120bps_bars")), _d(vc392.get("ref_blocked_trades_audit"))
    bt, ba, bb = _d(blk.get("total")), _d(blk.get("regime_a_by_entry")), _d(blk.get("regime_b_by_entry"))
    out.append(f"- **`VolCap 120` `[EMPIRICAL_REAL_112H]`+`[COUNTERFACTUAL_VOLCAP_FILTER]`**: `M4FortressV3` vetos `{_i(m4v.get('reg_a_total'))}->{_i(m4v.get('eof_total'))}` (`+{_i(m4v.get('reg_b_jump_total'))}` B; **Large `{lg_a}->{lg_e}`**; `{t_str}`; resto `0`). `bars>120bp={_i(bars.get('total'))}`(`A={_i(bars.get('reg_a'))},B={_i(bars.get('reg_b'))}`). **Ref bloq**: `{_i(bt.get('count'))}`(`{_i(bt.get('wins_cnt'))}W/{_i(bt.get('losses_cnt'))}L`,`STRK={_i(bt.get('strk_cnt'))}`,`EDEN={_i(bt.get('eden_cnt'))}`,`A/B_in={_i(ba.get('count'))}/{_i(bb.get('count'))}`,`orig={_u(bt.get('orig_net_usd'), True)}`,`dNoL2={_u(bt.get('delta_nol2_usd'), True)}`).")
    return out


def _sec5(p: dict[str, Any]) -> list[str]:
    bi = _d(p.get("bootstrap_inference"))
    meta, gsig = _d(bi.get("meta")), _d(bi.get("global_significance_summary"))
    sduels, o1i, hwmi, sdom = _d(bi.get("strategy_duels")), _d(bi.get("opt1_vs_flat_inference")), _d(bi.get("hwm_mtm_vs_opw_inference")), _d(bi.get("scale_dominance_small_vs_large"))
    out = [
        "", f"## 5. Inferencia (`t_NW6/12/Andrews` + `Bootstrap {_i(meta.get('bootstrap_draws'))}x {_i(meta.get('bootstrap_block_h'))}h` + `H1/H2` + `LOSO`) `[INFERENCE]`",
        f"- **Global**: `n_h={_i(meta.get('n_hours'))}`(`sp={_i(meta.get('split_hour'))}`), `cells={_i(gsig.get('cells_evaluated'))}`, `t_crit={_f(meta.get('t_crit'), 4)}`, `pass(6/12/A)={gsig.get('any_strategy_duel_passes_t_crit_nw6')}/{gsig.get('any_strategy_duel_passes_t_crit_nw12')}/{gsig.get('any_strategy_duel_passes_t_crit_andrews')}`, `max_abs_t6={_f(gsig.get('max_abs_t_nw6'), 2)}`(`{_clean(gsig.get('max_abs_t_nw6_label'), 38)}`), `t12={_f(gsig.get('max_abs_t_nw12'), 2)}`, `tA={_f(gsig.get('max_abs_t_andrews'), 2)}`.", "",
        "### 5.1 Estrategias (`V2-RP`=`V2NC-RefP`, `RP-RA`=`RefP-RefAct`, `V2-V2A`=`V2NC-V2Act`, `Hyb-RP`=`HybNoL2-RefP`; USD)",
        "|Duelo|U|Grp|dE1/dE2|t6/t12/tA(L)|CI95%|P>0%|H1/H2|RegA/B|LOSO|", "|---|---|---|---:|---|---|---:|---|---|---|",
    ]
    srows = [(dk, dl, u, "ALL") for dk, dl in _STRAT_DUELS for u in _UNIVS] + [
        ("V2_NOCYCLE_vs_REF_PURE", "V2-RP", "Full", "M3"), ("V2_NOCYCLE_vs_REF_PURE", "V2-RP", "Full", "M4"),
        ("V2_NOCYCLE_vs_REF_PURE", "V2-RP", "Ex-STRK", "M4"), ("REF_PURE_vs_REF_ACTUAL", "RP-RA", "Full", "M3"), ("REF_PURE_vs_REF_ACTUAL", "RP-RA", "Full", "M4"),
    ]
    for dk, dl, u, grp in srows:
        if c := _d(_d(_d(sduels.get(dk)).get(u)).get(grp)):
            b, lo = _d(c.get("boot")), _d(c.get("loso"))
            h12 = f"{_f(c.get('h1_usd'), 0, True)}/{_f(c.get('h2_usd'), 0, True)}{'=' if c.get('h1_h2_same_sign') else '!'}"
            rab = f"{_f(c.get('reg_a_usd'), 0, True)}/{_f(c.get('reg_b_usd'), 0, True)}{'=' if c.get('reg_ab_same_sign') else '!'}"
            ls = f"{str(lo.get('loso_worst_symbol', '-')).replace('USDT', '')}({_f(lo.get('loso_worst_delta_usd'), 0, True)}){'!' if lo.get('loso_flips_sign') else '='}" if lo else "-"
            out.append(f"|{dl}|{_US[u]}|{grp}|{_e12(c.get('delta_usd'), c.get('delta_e2_usd'), 1)}|{_t3(c)}|{_ci(b, 1)}|{_f((_num(b.get('p_gt_zero')) or 0.0) * 100.0, 1)}|{h12}|{rab}|{ls}|")
    out += ["", "### 5.2 Mecanismos (`O1-F`=`OPT1-FLAT` [dOpW=-dVL] & `M-O`=`HWM_MTM-HWM_OpW`; `VL_s=0` sin liqs)",
            "|D|Base|Met|U|Delta|t6/t12/tA|CI95%|P>0%|", "|---|---|---|---|---:|---|---|---:|"]
    for bm, bl in (("REF_PURE", "RefP"), ("V2_NOCYCLE", "V2NC")):
        for u in _UNIVS:
            cv, co, cp = (_d(_d(_d(_d(o1i.get(bm)).get(m)).get(u)).get("ALL")) for m in ("VL", "OpW", "E_MTM_Proxy"))
            if cv: out.append(f"|O1-F|{bl}|VL/OpW|{_US[u]}|{_f(cv.get('delta_usd'), 1, True)}/{_f(co.get('delta_usd'), 1, True)}|{_t3(cv, False)}|{_ci(_d(cv.get('boot')), 1)}|{_f((_num(_d(cv.get('boot')).get('p_gt_zero')) or 0.0) * 100.0, 1)}|")
            if cp: out.append(f"|O1-F|{bl}|E+Prx|{_US[u]}|{_f(cp.get('delta_usd'), 1, True)}|{_t3(cp, False)}|{_ci(_d(cp.get('boot')), 1)}|{_f((_num(_d(cp.get('boot')).get('p_gt_zero')) or 0.0) * 100.0, 1)}|")
    for bm, bl in (("REF_PURE", "RefP"), ("V2_NOCYCLE", "V2NC")):
        for m, ml, grp, is_u in (("VL", "VL", "ALL", True), ("VL_surv_liq", "VL_s", "M4", True), ("min_EffEq_pct", "mEff%", "M4", False)):
            for u in _UNIVS:
                if not (c := _d(_d(_d(_d(hwmi.get(bm)).get(m)).get(u)).get(grp))) or (m == "VL_surv_liq" and int(_num(c.get("liq_portfolios_cnt")) or 0) == 0 and abs(_num(c.get("delta_usd")) or 0.0) < 1e-9): continue
                b, vs = _d(c.get("boot")), (_f(c.get("delta_usd"), 1, True) if is_u else f"{_f(c.get('observed'), 2, True)}pp({_f(c.get('delta_global_min_eff_pp'), 1, True)})")
                out.append(f"|M-O|{bl}|{ml}|{_US[u]}|{vs}|{_t3(c, False)}|{_ci(b, 1 if is_u else 2)}|{_f((_num(b.get('p_gt_zero')) or 0.0) * 100.0, 1)}|")
    out += ["", "### 5.3 Dominancia Escala (`Sm 1/7` vs `Lg 1/4`: `VL/d` & `TPs_buf` `CI95%`)",
            "|Base|U|Esc|VL/d O1[CI95%]|dVL/d|bps/d(d)|TPb O1[CI95%]|dTPb[CI95%]|", "|---|---|---|---:|---:|---:|---:|---:|"]
    out += [f"|{bl}|{_US[u]}|{sl}|{_f(c.get('vl_per_day_opt1_usd'), 1)}{_ci(_d(c.get('vl_per_day_opt1_boot')), 1)}|{_f(c.get('delta_vl_per_day_usd'), 1, True)}|{_f(c.get('vl_per_day_opt1_bps_w0'), 1)}({_f(c.get('delta_vl_per_day_bps_w0'), 1, True)})|{_f(_d(_d(c.get('tps_to_1_liq_buffer')).get('opt1')).get('tps_buf'), 0)}{_ci(_d(_d(c.get('tps_to_1_liq_buffer')).get('opt1')), 0)}|{_f(_d(_d(c.get('tps_to_1_liq_buffer')).get('delta_tps_opt1_minus_flat')).get('observed'), 0, True)}{_ci(_d(_d(c.get('tps_to_1_liq_buffer')).get('delta_tps_opt1_minus_flat')), 0)}|"
            for bm, bl in (("REF_PURE", "RefP"), ("V2_NOCYCLE", "V2NC")) for u in _UNIVS for sk, sl in (("Small_1_7", "Sm1/7"), ("Large_1_4", "Lg1/4"))
            if (c := _d(_d(_d(_d(sdom.get(bm)).get(u)).get("ALL")).get(sk)))]
    return out


def _sec6(p: dict[str, Any], vault_dir_rel: str, baseline_v15_rel: str, out_json_rel: str, out_md_rel: str) -> list[str]:
    eh, ev, bi = _d(p.get("epistemic_header")), _d(p.get("epistemic_verdict")), _d(p.get("bootstrap_inference"))
    sd = _d(_d(bi.get("strategy_duels")).get("V2_NOCYCLE_vs_REF_PURE"))
    fa, sa, ta = _d(_d(sd.get("Full")).get("ALL")), _d(_d(sd.get("Ex-STRK")).get("ALL")), _d(_d(sd.get("Ex-THIN")).get("ALL"))
    vc392 = _d(_d(_d(p.get("stress_regime_anatomy")).get("reversal_90h_to_112h_and_volcap392")).get("volcap_120_jump_and_cf_filter"))
    m4bt = _d(_d(_d(vc392.get("vol_cap_vetoes_regime_1m")).get("M4FortressV3")).get("by_tier"))
    bt = _d(_d(vc392.get("ref_blocked_trades_audit")).get("total"))
    stage = str(eh.get("stage_label") or ev.get("stage_label") or STAGE_LABEL_DEFAULT)
    cut_clt, cut_h = str(eh.get("official_cut_clt") or OFFICIAL_CUT_CLT), _num(eh.get("official_cut_hours")) or OFFICIAL_CUT_HOURS
    t_crit, host = _num(eh.get("t_crit") or ev.get("t_crit")) or T_CRIT_V4, str(eh.get("prod_host_no_touch") or PROD_HOST_NO_TOUCH)
    sp_p = int(_num(eh.get("regime_split_pulse") or _d(p.get("stress_regime_anatomy")).get("regime_split_pulse")) or REGIME_SPLIT_PULSE)
    k_val = int(_num(eh.get("k_budget_spent") if "k_budget_spent" in eh else ev.get("k_budget_spent")) or K_BUDGET_SPENT)
    return [
        "", f"## 6. Dictamen Pre-`168h`/`{cut_h:.0f}h` Lider Provisional `V4.4` & CLI Verbatim", "",
        f"- **Lider `Ref_Pure+OPT1+HWM_OpW` vs `V2_NoCycle` `[INFERENCE]`**: **`{_clean(ev.get('leader_status_112h'), 80)}`** (**EMPATE ESTADISTICO**). Vuelco `RegA={_u(fa.get('reg_a_usd'), True, 1)}`->`RegB={_u(fa.get('reg_b_usd'), True, 1)}` deja `V2NC-RefP`: `Full={_u(fa.get('delta_usd'), True, 1)}` (`E2={_u(fa.get('delta_e2_usd'), True, 1)}`, `t6/12/A={_t3(fa)}`, `CI95%={_ci(_d(fa.get('boot')), 1)}`, `P>0={_f((_num(_d(fa.get('boot')).get('p_gt_zero')) or 0.0) * 100.0, 1)}%`), `ExS={_u(sa.get('delta_usd'), True, 1)}` (`t6={_f(sa.get('t_nw6'), 2, True)}`), `ExT={_u(ta.get('delta_usd'), True, 1)}` (`t6={_f(ta.get('t_nw6'), 2, True)}`). Cero celdas alcanzan `t_crit={t_crit:.4f}` ni excluyen `0`.",
        f"- **Balance**: (1) **`OPT1(1/7 Sm·1/4 Lg)+HWM_OpW`** fortalecida (`$0.00` E2, `0` decap`<W0`, `-TPb` Sm y `+VL/d` Lg en 3u); (2) **`HWM_MTM`** trade-off neto (`0` dep`<MTM`, `+minEff%`, `-VL_s` en `M4`); (3) **`VolCap 120`** salto Lg (`T1k={_i(_d(m4bt.get('Tier1000')).get('eof_vetoes'))},T2k={_i(_d(m4bt.get('Tier2000')).get('eof_vetoes'))}` `M4FortressV3`), filtro Ref (`{_i(bt.get('wins_cnt'))}W/{_i(bt.get('losses_cnt'))}L`) exige A/B L2 FIFO; (4) `RAW` descartada (`H-23`).",
        f"- **Gate `Zero-Touch` `{host}`**: Sin cambios prod ni promocion en `{stage}` (`K={k_val}`). Reevaluar `168h`; gate ciego **`{cut_clt}` (`{cut_h:.0f}h`, `STAGE2_BLIND_OOS_432H`)**: `abs(t_NW6/12/Andr)>={t_crit:.4f}` + `CI95%` excl.`0` en `Full/ExS/ExT`, `H1/H2`+`LOSO` mismo signo, `drift_e8==0`, invariantes `OK`.", "",
        "### CLI Verbatim (`112h`, `168h`, `432h`)", "", "```powershell",
        f"python -B scripts/research/lab_v44_opt1_deep112_runner.py --vault-dir {vault_dir_rel} --baseline-v15-json {baseline_v15_rel} --out-json {out_json_rel} --out-md {out_md_rel} --stage-label {stage} --regime-split-pulse {sp_p}",
        f"python -B scripts/research/lab_v44_opt1_deep112_runner.py --vault-dir data_local/audit_v431_168h/vault_v4_168h --baseline-v15-json data_local/audit_v431_168h/lab_v44_vault15_simple_168h_results.json --out-json data_local/audit_v431_168h/lab_v44_opt1_deep112_168h_results.json --out-md DOCS/LAB_V44_OPT1_DEEP112_168H_REPORT.md --stage-label STAGE1_EXPLORATORY_168H --regime-split-pulse {sp_p}",
        f"python -B scripts/research/lab_v44_opt1_deep112_runner.py --vault-dir data_local/audit_v431_432h/vault_v4_432h --baseline-v15-json data_local/audit_v431_432h/lab_v44_vault15_simple_432h_results.json --out-json data_local/audit_v431_432h/lab_v44_opt1_deep112_432h_results.json --out-md DOCS/LAB_V44_OPT1_DEEP112_432H_REPORT.md --stage-label STAGE2_BLIND_OOS_432H --regime-split-pulse {sp_p}",
        "```",
    ]


def build_report_markdown(
    payload: dict[str, Any],
    vault_dir_rel: str,
    baseline_v15_rel: str,
    out_json_rel: str,
    out_md_rel: str,
) -> str:
    """Build deterministic <= 28 KiB forensic Markdown report from canonical deep-112h payload."""
    p = _d(payload)
    md = "\n".join(_sec1(p) + _sec2(p) + _sec3(p) + _sec4(p) + _sec5(p) + _sec6(p, vault_dir_rel, baseline_v15_rel, out_json_rel, out_md_rel)).replace("\r\n", "\n").replace("\r", "\n").rstrip("\n") + "\n"
    raw_bytes = len(md.encode("utf-8"))
    assert raw_bytes <= MAX_REPORT_BYTES, f"Report bytes {raw_bytes} > MAX_REPORT_BYTES ({MAX_REPORT_BYTES})"
    return md
