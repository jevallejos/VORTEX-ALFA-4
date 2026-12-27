"""Deterministic forensic Markdown report builder (<= 26 KiB) for VORTEX-ALFA-4.4 Vault 1/5 WIN."""

from __future__ import annotations

import math
from typing import Any

from . import (
    CLIP_DEN, CLIP_NUM, FAMILIES, K_BUDGET_SPENT, MAX_REPORT_BYTES, M_CUM_LIVE,
    OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, PROD_HOST_NO_TOUCH, SCHEMA_VERSION,
    STAGE_LABEL_DEFAULT, T_CRIT_V4, TIERS,
)

_FAM_ALL = ("ALL",) + FAMILIES
_SLICES = ("Full", "Ex-STRK", "Ex-THIN")
_DUEL_KEYS = ("V15_HWM", "V15_RAW", "V2_NOCYCLE_vs_REF_NOVAULT_HWM")
_AUTOPSY = (("cycle_v2", "CycleFlushV2"), ("ref_l2b", "Ref L2B (>=24h)"), ("ref_l2a", "Ref L2A (-9.45%)"))
_ALL_VARS = (
    "REF_ACTUAL", "REF_NOVAULT_V15_RAW", "REF_NOVAULT_V15_HWM", "REF_PURE_V15_RAW", "REF_PURE_V15_HWM",
    "REF_ACTUAL_R2D1_5BP", "REF_ACTUAL_R2D1_25BP", "REF_PURE_R2D1_5BP", "V2_ACTUAL",
    "V2_NOCYCLE_V15_RAW", "V2_NOCYCLE_V15_HWM", "V2_ACTUAL_R2D1_5BP", "V2_NOCYCLE_R2D1_5BP", "V2_NOCYCLE_R2D1_25BP",
)
_FAM_VARS = ("REF_ACTUAL", "REF_NOVAULT_V15_HWM", "REF_PURE_V15_RAW", "REF_PURE_V15_HWM", "V2_ACTUAL", "V2_NOCYCLE_V15_RAW", "V2_NOCYCLE_V15_HWM", "V2_NOCYCLE_R2D1_5BP")
_SCALE_ALL = _FAM_VARS
_SCALE_FAM = ("REF_ACTUAL", "REF_PURE_V15_HWM", "V2_ACTUAL", "V2_NOCYCLE_V15_HWM")
_MECH_ALL = ("REF_ACTUAL", "REF_PURE_V15_RAW", "REF_PURE_V15_HWM", "REF_PURE_PCT20_HWM", "REF_ACTUAL_R2D1_5BP", "V2_NOCYCLE_V15_RAW", "V2_NOCYCLE_V15_HWM", "V2_NOCYCLE_PCT20_HWM", "V2_NOCYCLE_R2D1_5BP")
_MECH_M4 = ("REF_ACTUAL", "REF_PURE_V15_RAW", "REF_PURE_V15_HWM", "V2_NOCYCLE_V15_RAW", "V2_NOCYCLE_V15_HWM")
_PROXY_ALL = ("REF_NOVAULT_V15_HWM", "REF_PURE_V15_RAW", "REF_PURE_V15_HWM", "V2_NOCYCLE_V15_RAW", "V2_NOCYCLE_V15_HWM")
_PROXY_FAM = ("REF_PURE_V15_HWM", "V2_NOCYCLE_V15_HWM")
_SHORT_VAR = {
    "REF_ACTUAL": "Ref_Actual", "REF_NOVAULT_V15_RAW": "Ref_NoV_V15R", "REF_NOVAULT_V15_HWM": "Ref_NoV_V15H",
    "REF_NOVAULT_PCT20_HWM": "Ref_NoV_P20H", "REF_PURE_V15_RAW": "Ref_Pure_V15R", "REF_PURE_V15_HWM": "Ref_Pure_V15H",
    "REF_PURE_PCT20_HWM": "Ref_Pure_P20H", "REF_ACTUAL_R2D1_5BP": "Ref_Act_R2_5", "REF_ACTUAL_R2D1_25BP": "Ref_Act_R2_25",
    "REF_PURE_R2D1_5BP": "Ref_Pure_R2_5", "V2_ACTUAL": "V2_Actual", "V2_NOCYCLE_V15_RAW": "V2_NC_V15R",
    "V2_NOCYCLE_V15_HWM": "V2_NC_V15H", "V2_NOCYCLE_PCT20_HWM": "V2_NC_P20H",
    "V2_ACTUAL_R2D1_5BP": "V2_Act_R2_5", "V2_NOCYCLE_R2D1_5BP": "V2_NC_R2_5", "V2_NOCYCLE_R2D1_25BP": "V2_NC_R2_25",
}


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


def _f(v: Any, nd: int = 2, sign: bool = False, na: str = "-") -> str:
    x = _num(v)
    if x is None:
        return na
    x = 0.0 if abs(x) < 0.5 * (10.0 ** (-nd)) else x
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"


def _usd(v: Any, sign: bool = False, nd: int = 2, na: str = "-") -> str:
    x = _num(v)
    if x is None:
        return na
    x = 0.0 if abs(x) < 0.5 * (10.0 ** (-nd)) else x
    return (f"+${x:,.{nd}f}" if x >= 0.0 else f"-${abs(x):,.{nd}f}") if sign else (f"-${abs(x):,.{nd}f}" if x < 0.0 else f"${x:,.{nd}f}")


def _pct(v: Any, nd: int = 2, sign: bool = False, na: str = "-") -> str:
    s = _f(v, nd, sign, na)
    return na if s == na else f"{s}%"


def _i(v: Any, na: str = "0") -> str:
    x = _num(v)
    return na if x is None else f"{int(round(x)):,}"


def _sc(v: Any) -> str:
    if v is None:
        return "-"
    if isinstance(v, float):
        return "-" if not math.isfinite(v) else f"{v:.4g}"
    return str(v)


def _tag_code(tag: Any) -> str:
    t = str(tag or "").upper()
    return next((c for k, c in (("EMPIRICAL", "EMP"), ("EXACT", "EXACT"), ("PROXY", "PROXY"), ("INFERENCE", "INF")) if k in t), "CF" if t else "-")


def _zero_cycle_info(raw: Any) -> tuple[int, list[str]]:
    if isinstance(raw, list):
        return len(raw), [str(x) for x in raw]
    if isinstance(raw, dict):
        pts = raw.get("portfolios")
        if isinstance(pts, list):
            return int(_num(raw.get("count")) or len(pts)), [str(x) for x in pts]
        items = [str(k) for k, v in raw.items() if v]
        return len(items), items
    return 0, []


def _parity_counts(mp: dict[str, Any]) -> tuple[int, int]:
    by_p = _d(mp.get("by_portfolio"))
    tot = len(by_p) if by_p else len(FAMILIES) * len(TIERS)
    if not by_p:
        return (tot if mp.get("all_12_exact_zero_diff") else 0), tot
    ok = sum(1 for v in by_p.values() if _d(v).get("exact_zero_diff") is True or _d(v).get("exact") is True or _num(_d(v).get("abs_diff_e8")) == 0.0 or _num(_d(v).get("diff_e8")) == 0.0)
    return ok, tot


def _lookup_t_nw6(paired: dict[str, Any], var: str, fam: str, scale: str = "All") -> str:
    if var in ("REF_ACTUAL", "V2_ACTUAL"):
        return "base"
    base, cand = ("REF_ACTUAL" if var.startswith("REF_") else "V2_ACTUAL"), {}
    for cid, entry in paired.items():
        ed, u = _d(entry), cid.upper()
        tr, ct = str(ed.get("treatment") or ""), str(ed.get("control") or "")
        if (tr == var and ct == base) or u in (f"{var}_VS_{base}", f"{var}_MINUS_{base}"):
            cand = ed
            break
        if not cand and (u.startswith(f"{var}_VS_") or u == var or tr == var):
            cand = ed
    sl = _d(_d(_d(_d(cand.get("by_family_scale_slice")).get(fam)).get(scale)).get("Full"))
    t = _num(sl.get("t_nw6"))
    return "-" if t is None else f"{t:+.2f}{'*' if sl.get('passes_t_crit') else ''}"


def _top_symbol(by_sym: dict[str, Any]) -> str:
    best = max(((abs(v), str(s), v) for s, raw in by_sym.items() for v in [(_num(_d(raw).get("delta_vs_actual_usd")) if isinstance(raw, dict) else _num(raw)) or 0.0]), default=None)
    return f"{best[1]} ({_usd(best[2], True)})" if best else "-"


def _sec1(p: dict[str, Any]) -> list[str]:
    eh, sa, sim = _d(p.get("epistemic_header")), _d(p.get("snapshot_audit")), _d(p.get("simulations_e8"))
    ev, mp = _d(_d(p.get("benchmarks_and_stats")).get("epistemic_verdict")), _d(sa.get("manual_v15_parity_1to1"))
    mp_ok, mp_tot = _parity_counts(mp)
    zc_cnt, zc_list = _zero_cycle_info(sa.get("zero_cycle_v2_portfolios"))
    stage = str(eh.get("stage_label") or STAGE_LABEL_DEFAULT)
    k_raw = _num(eh.get("k_budget_spent"))
    k_spent = int(k_raw) if k_raw is not None else K_BUDGET_SPENT
    m_cum, t_crit = int(_num(eh.get("m_cum_live")) or M_CUM_LIVE), _num(eh.get("t_crit")) or T_CRIT_V4
    cut_clt, cut_h = str(eh.get("official_cut_clt") or OFFICIAL_CUT_CLT), _num(eh.get("official_cut_hours")) or OFFICIAL_CUT_HOURS
    host, up_h = str(eh.get("prod_host_no_touch") or PROD_HOST_NO_TOUCH), _num(sa.get("uptime_h")) or 0.0
    d_sa, d_sim = int(_num(sa.get("global_max_abs_drift_e8")) or 0), int(_num(sim.get("global_max_abs_drift_e8")) or 0)
    sha = str(p.get("canonical_sha256") or eh.get("canonical_sha256") or "")
    av = _d(_d(_d(sim.get("by_family_scale")).get("ALL")).get("All"))
    ra, rp, va, vh, vr = (_d(av.get(k)) for k in ("REF_ACTUAL", "REF_PURE_V15_HWM", "V2_ACTUAL", "V2_NOCYCLE_V15_HWM", "V2_NOCYCLE_R2D1_5BP"))
    out = [
        f"# VORTEX-ALFA-4.4 — Offline Lab Simple + Vault 1/5 WIN (`{up_h:.2f}h`)", "",
        (f"> **Stage**: `{stage}` | **`K={k_spent}`** | **Corte**: `{cut_clt}` (`{cut_h:.0f}h`, faltan `{max(0.0, cut_h - up_h):.2f}h`) | "
         f"**`promotion_forbidden_lt_432h={eh.get('promotion_forbidden_lt_432h', True)}`** | **Zero-Touch**: `{host}` | "
         f"`M_cum_live={m_cum}` (`t_crit={t_crit:.4f}`) | `engine={sa.get('engine_version', '-')}` | `pulse={_i(sa.get('pulse_seq'))}` (`up={up_h:.2f}h`, `wall={_f(sa.get('wall_uptime_h'))}h`) | "
         f"`drift_e8={max(d_sa, d_sim)}` | `trunc={_i(sa.get('truncated_tail_lines'))}` | `corrupt={_i(sa.get('corrupt_mid_lines'))}`"
         + (f" | `SHA256={sha[:16]}`" if sha else f" | `schema={p.get('schema_version', SCHEMA_VERSION)}`")), "",
        f"## 1. Veredicto Ejecutivo Frio (`{stage} | K = {k_spent}`) & Ley de Conservacion (`E_MTM = OpW + VL + uPnL`)",
        "- **Etiquetas**: `[EMPIRICAL_REAL_90H]` telemetria viva; `[EXACT_REACCOUNTING_E8]` recontabilidad exacta `e8`; `[COUNTERFACTUAL_E8]` reversion `market_1m` (`CycleV2/L2B/L2A`) o `R2-D1`; `[MODEL_PROXY]` cota `clip=21/64*OpW` sin fills L2 FIFO sinteticos; `[INFERENCE]` `t_NW6` vs `t_crit`, `H1/H2`, `LOSO`.",
        f"- **Conservacion `E_MTM = OpW + VL + uPnL` `[EXACT_REACCOUNTING_E8]`**: `drift_e8={d_sa}/{d_sim}` (exacto 0). **Paridad `Manual` 1:1**: `{mp_ok}/{mp_tot}` (`all_12_exact_zero_diff={mp.get('all_12_exact_zero_diff')}`, `max_abs_diff_e8={_i(mp.get('max_abs_diff_e8'))}`). **`V2` `EXACT_ZERO_CYCLE_REACCOUNTING`**: **`{zc_cnt}/{len(FAMILIES) * len(TIERS)}`** (`0` flushes)." + (f" (`{', '.join(zc_list[:12])}`)" if zc_list else ""),
        f"- **Zero-Touch `{host}` `[INFERENCE]`**: `any_pass={ev.get('any_diff_passes_t_crit')}`, `max|t_NW6|={_f(ev.get('max_abs_t_nw6'), 4)}` (`{ev.get('max_abs_t_nw6_label', '-')}`) vs `t_crit={t_crit:.4f}`. Prohibido tocar `{host}` o promover `<{cut_h:.0f}h`.", "",
        "| Eje | Tag | Evidencia Fria (`ALL`, 12 portafolios/rama) |", "|---|---|---|",
        f"| Inferencia | `[INFERENCE]` | `any_pass={ev.get('any_diff_passes_t_crit')}`; `max|t_NW6|={_f(ev.get('max_abs_t_nw6'), 4)}` (`{ev.get('max_abs_t_nw6_label', '-')}`) < {t_crit:.4f}; `K={k_spent}` |",
        f"| Baselines Vivos | `[EMPIRICAL_REAL_90H]` | Ref_Actual {_usd(ra.get('e_mtm_net_usd'), True)} ({_pct(ra.get('e_mtm_pct_w0'), 2, True)}, VL {_usd(ra.get('vault_locked_usd'))}); V2_Actual {_usd(va.get('e_mtm_net_usd'), True)} ({_pct(va.get('e_mtm_pct_w0'), 2, True)}, VL {_usd(va.get('vault_locked_usd'))}) |",
        f"| Simple + V15_HWM | `[COUNTERFACTUAL_E8]` | V2_NC_V15H {_usd(vh.get('e_mtm_net_usd'), True)} (VL {_usd(vh.get('vault_locked_usd'))}, minOpW {_pct(vh.get('min_opw_pct_w0'), 1)}); Ref_Pure_V15H {_usd(rp.get('e_mtm_net_usd'), True)} (VL {_usd(rp.get('vault_locked_usd'))}) |",
        f"| Riesgo V15_RAW | `[EXACT_REACCOUNTING_E8]` | `decap_v15_raw={ev.get('decapitalization_detected_v15_raw')}`; peor `minOpW%`: V15_RAW={_pct(ev.get('v15_raw_worst_min_opw_pct'))} vs V15_HWM={_pct(ev.get('v15_hwm_worst_min_opw_pct'))} |",
        f"| Control R2-D1 5bp | `[COUNTERFACTUAL_E8]` | V2_NC_R2_5 {_usd(vr.get('e_mtm_net_usd'), True)} (VL {_usd(vr.get('vault_locked_usd'))}, taker {_usd(vr.get('taker_flush_fees_usd'))}) — barridos 0-open sin fee taker |",
    ]
    out += [f"| Veredicto `{k}` | `[INFERENCE]` | {(v if isinstance(v, str) else ', '.join(f'{sk}={_sc(sv)}' for sk, sv in _d(v).items())).replace('|', '/').replace(chr(10), ' ')} |" for k, v in list(_d(ev.get("verdicts")).items())[:8]]
    return out


def _sec2(p: dict[str, Any]) -> list[str]:
    bfs, paired = _d(_d(p.get("simulations_e8")).get("by_family_scale")), _d(_d(p.get("benchmarks_and_stats")).get("paired_differentials"))
    out = [
        "", "## 2. Matriz Completa por Familia (`M3`, `M5`, `M4`, `ALL`) y Escala (`Small` / `Large`)",
        "- `EMP`=`[EMPIRICAL_REAL_90H]`, `EXACT`=`[EXACT_REACCOUNTING_E8]`, `CF`=`[COUNTERFACTUAL_E8]`; `NoV`=NoVault(L2A ON), `Pure`=L2A OFF, `NC`=NoCycle, `V15R/H`=V15_RAW/HWM, `R2_5/25`=R2-D1 5/25bp; `t_NW6` `[INFERENCE]` vs baseline vivo (`*` si `|t|>=t_crit`).", "",
        "### 2.1 Matriz por Familia (`All` 4 Tiers)",
        "| Fam | Variante | Tag | E_MTM Net (%W0) | OpW | VL | uPnL | minOpW% | DD_M% | DD_Op% | TkrFl | t_NW6 |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for fam in _FAM_ALL:
        fvars = _d(_d(bfs.get(fam)).get("All"))
        for var in (_ALL_VARS if fam == "ALL" else _FAM_VARS):
            if r := _d(fvars.get(var)):
                out.append(f"| {fam} | {_SHORT_VAR.get(var, var)} | {_tag_code(r.get('epistemic_tag'))} | {_usd(r.get('e_mtm_net_usd'), True)} ({_pct(r.get('e_mtm_pct_w0'), 2, True)}) | {_usd(r.get('op_wallet_usd'))} | {_usd(r.get('vault_locked_usd'))} | {_usd(r.get('open_upnl_usd'), True)} | {_pct(r.get('min_opw_pct_w0'), 1)} | {_pct(r.get('max_dd_mtm_pct'), 2)} | {_pct(r.get('max_dd_opw_pct'), 2)} | {_usd(r.get('taker_flush_fees_usd'))} | {_lookup_t_nw6(paired, var, fam, 'All')} |")
    out += ["", "### 2.2 Escala (`Small` `T100+T200` vs `Large` `T1000+T2000`)",
            "| Fam | Variante | Small E_MTM (%W0) / VL / minOpW% / DD_M% | Large E_MTM (%W0) / VL / minOpW% / DD_M% | Sm-Lg pp | t6 S/L |", "|---|---|---|---|---:|---|"]
    for fam in _FAM_ALL:
        sm_m, lg_m = _d(_d(bfs.get(fam)).get("Small")), _d(_d(bfs.get(fam)).get("Large"))
        for var in (_SCALE_ALL if fam == "ALL" else _SCALE_FAM):
            rs, rl = _d(sm_m.get(var)), _d(lg_m.get(var))
            if rs or rl:
                ps, pl = _num(rs.get("e_mtm_pct_w0")), _num(rl.get("e_mtm_pct_w0"))
                gap = _f((ps - pl) if (ps is not None and pl is not None) else None, 2, True)
                s_s = f"{_usd(rs.get('e_mtm_net_usd'), True)} ({_pct(ps, 2, True)}) / {_usd(rs.get('vault_locked_usd'))} / {_pct(rs.get('min_opw_pct_w0'), 1)} / {_pct(rs.get('max_dd_mtm_pct'), 2)}"
                l_s = f"{_usd(rl.get('e_mtm_net_usd'), True)} ({_pct(pl, 2, True)}) / {_usd(rl.get('vault_locked_usd'))} / {_pct(rl.get('min_opw_pct_w0'), 1)} / {_pct(rl.get('max_dd_mtm_pct'), 2)}"
                out.append(f"| {fam} | {_SHORT_VAR.get(var, var)} | {s_s} | {l_s} | {gap} | {_lookup_t_nw6(paired, var, fam, 'Small')}/{_lookup_t_nw6(paired, var, fam, 'Large')} |")
    return out


def _sec3(p: dict[str, Any]) -> list[str]:
    ca, bs = _d(p.get("counterfactual_autopsy")), _d(p.get("benchmarks_and_stats"))
    duel, paired = _d(bs.get("direct_duel_v2_nocycle_vs_ref_pure")), _d(bs.get("paired_differentials"))
    t_crit = _num(_d(p.get("epistemic_header")).get("t_crit")) or T_CRIT_V4
    out = [
        "", "## 3. Autopsia Patas Revertidas (`CycleFlushV2`, `L2B`, `L2A`) & Duelo `V2_NoCycle_V15` vs `Ref_Pure_V15`", "",
        "### 3.1 Autopsia Contrafactual `market_1m` `[COUNTERFACTUAL_E8]`",
        "| Mecanismo | n | TP/BE/Liq/Op | Orig Net | CF Net | Delta vs Real | Fee Tkr | Incr Fund | Top Simb (Delta) |",
        "|---|---:|---|---:|---:|---:|---:|---:|---|",
    ]
    tot_i, tot_f, arm_notes, legs_show = [0] * 5, [0.0] * 5, [], []
    for key, label in _AUTOPSY:
        blk = _d(ca.get(key))
        s = _d(blk.get("summary"))
        iv = [int(_num(s.get(k)) or 0) for k in ("count", "hit_tp", "hit_be", "hit_liq", "open_eof")]
        fv = [_num(s.get(k)) or 0.0 for k in ("orig_net_usd", "cf_net_usd", "delta_vs_actual_usd", "orig_taker_fee_usd", "incr_funding_usd")]
        tot_i, tot_f = [a + b for a, b in zip(tot_i, iv)], [a + b for a, b in zip(tot_f, fv)]
        out.append(f"| {label} | {iv[0]} | {iv[1]}/{iv[2]}/{iv[3]}/{iv[4]} | {_usd(fv[0], True)} | {_usd(fv[1], True)} | **{_usd(fv[2], True)}** | {_usd(fv[3])} | {_usd(fv[4], True)} | {_top_symbol(_d(s.get('by_symbol')))} |")
        if by_arm := _d(s.get("by_arm")):
            arm_notes.append(f"{label} [" + ", ".join(f"{a}:{int(_num(_d(v).get('count')) or 0)} ({_usd(_d(v).get('delta_vs_actual_usd'), True)})" for a, v in sorted(by_arm.items())[:4]) + "]")
        raw_l = sorted((x for x in (blk.get("legs") or []) if isinstance(x, dict)), key=lambda x: abs(_num(x.get("delta_vs_actual_usd")) or 0.0), reverse=True)
        legs_show.extend((key, lg) for lg in raw_l[:(3 if key == "cycle_v2" else 2)])
    out.append(f"| **TOTAL** | {tot_i[0]} | {tot_i[1]}/{tot_i[2]}/{tot_i[3]}/{tot_i[4]} | {_usd(tot_f[0], True)} | {_usd(tot_f[1], True)} | **{_usd(tot_f[2], True)}** | {_usd(tot_f[3])} | {_usd(tot_f[4], True)} | - |")
    if arm_notes:
        out.append("- **Por Brazo**: " + "; ".join(arm_notes) + ".")
    if legs_show:
        out += ["", f"- **Patas Clave** (top `{min(len(legs_show), 6)}/{tot_i[0]}` por `|Delta|`):", "| Mec | Brazo:Tier | Trade | Simb (Side) | Outcome | Orig | CF | Delta |", "|---|---|---|---|---|---:|---:|---:|"]
        out += [f"| {mk} | {lg.get('arm', '-')}:{lg.get('tier', '-')} | {lg.get('trade_id', '-')} | {lg.get('symbol', '-')} ({lg.get('side', '-')}) | {lg.get('outcome', '-')} | {_usd(lg.get('orig_net_usd'), True)} | {_usd(lg.get('cf_net_usd'), True)} | {_usd(lg.get('delta_vs_actual_usd'), True)} |" for mk, lg in legs_show[:6]]
    out += ["", f"### 3.2 Duelo Directo `V2_NoCycle_V15` vs `Ref_Pure_V15` (`Full`, `Ex-STRK`, `Ex-THIN`) `[COUNTERFACTUAL_E8]` + `[INFERENCE]`",
            f"| Duelo | Fam/Esc | Corte | dE_MTM | dVL | t_NW6 (vs {t_crit:.2f}) | H1/H2 [Sign] | LOSO Peor (d$) |", "|---|---|---|---:|---:|---:|---|---|"]
    dshort = {"V15_HWM": "V15_HWM", "V15_RAW": "V15_RAW", "V2_NOCYCLE_vs_REF_NOVAULT_HWM": "V2NC_vs_NoV_H"}
    for dk in (list(_DUEL_KEYS) + [k for k in sorted(duel.keys()) if k not in _DUEL_KEYS])[:3]:
        if not (bfs_d := _d(_d(duel.get(dk)).get("by_family_scale_slice"))):
            continue
        rspec = ([("ALL", "All", sl) for sl in _SLICES] + [("ALL", "Small", "Full"), ("ALL", "Large", "Full"), ("M3", "All", "Full"), ("M3", "All", "Ex-STRK"), ("M5", "All", "Full"), ("M5", "All", "Ex-STRK")] + [("M4", "All", sl) for sl in _SLICES]) if dk == "V15_HWM" else ([("ALL", "All", sl) for sl in _SLICES] + [("M4", "All", "Full")])
        for fam, sc, sl in rspec:
            if r := _d(_d(_d(bfs_d.get(fam)).get(sc)).get(sl)):
                out.append(f"| {dshort.get(dk, dk)} | {fam}/{sc} | {sl} | {_usd(r.get('delta_e_mtm_usd'), True)} | {_usd(r.get('delta_vl_usd'), True)} | {_f(r.get('t_nw6'), 2, True)} ({'PASS' if r.get('passes_t_crit') else 'no'}) | {_usd(r.get('h1_usd'), True)}/{_usd(r.get('h2_usd'), True)} [{'EQ' if r.get('h1_h2_same_sign') else 'DIFF'}] | {r.get('loso_most_adverse_symbol', '-')} ({_usd(r.get('loso_most_adverse_delta_usd'), True)}) |")
    if paired:
        out += ["", "### 3.3 Diferenciales Pareados Clave (`ALL / All`, orden `|t_NW6|`) `[INFERENCE]`",
                "| Comparacion | dE_MTM Full | Ex-STRK | dVL | Tkr Saved | t_NW6 | H1/H2 | LOSO Peor (d$) |", "|---|---:|---:|---:|---:|---:|---|---|"]
        p_rank = sorted(paired.keys(), key=lambda c: (-abs(_num(_d(_d(_d(_d(_d(paired.get(c)).get("by_family_scale_slice")).get("ALL")).get("All")).get("Full")).get("t_nw6")) or 0.0), c))
        for cid in p_rank[:8]:
            asl = _d(_d(_d(_d(paired.get(cid)).get("by_family_scale_slice")).get("ALL")).get("All"))
            rf, rx = _d(asl.get("Full")), _d(asl.get("Ex-STRK"))
            if rf:
                out.append(f"| {cid} | {_usd(rf.get('delta_e_mtm_usd'), True)} | {_usd(rx.get('delta_e_mtm_usd'), True)} | {_usd(rf.get('delta_vl_usd'), True)} | {_usd(rf.get('taker_fee_saved_usd'), True)} | {_f(rf.get('t_nw6'), 2, True)} | {'EQ' if rf.get('h1_h2_same_sign') else 'DIFF'} | {rf.get('loso_most_adverse_symbol', '-')} ({_usd(rf.get('loso_most_adverse_delta_usd'), True)}) |")
    return out


def _sec4(p: dict[str, Any]) -> list[str]:
    sim, bs = _d(p.get("simulations_e8")), _d(p.get("benchmarks_and_stats"))
    bfs, byp = _d(sim.get("by_family_scale")), _d(sim.get("by_portfolio"))
    vmc, ev = _d(bs.get("vault_mechanism_comparison")), _d(bs.get("epistemic_verdict"))
    vmc_f, decap = _d(vmc.get("by_family")), _d(vmc.get("decapitalization_audit"))
    out = [
        "", "## 4. Analisis de Riesgo `Vault 1/5 WIN` (`V15_RAW` vs `V15_HWM` vs `PCT20` vs `Option A+` vs `R2-D1`) & `[MODEL_PROXY]`", "",
        "### 4.1 Mecanismos de Boveda (`ALL` y `M4` estres) `[EMPIRICAL_REAL_90H]` / `[COUNTERFACTUAL_E8]`",
        "| Fam | Mecanismo | VL (%W0) | VL/dia | VL_surv_liq | minOpW% | WinDep (Avg) | Skip<W0 (n/$) | DD_Op% |", "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    cv_notes: list[str] = []
    for fam, vlist in (("ALL", _MECH_ALL), ("M4", _MECH_M4)):
        s_m, v_m = _d(_d(bfs.get(fam)).get("All")), _d(vmc_f.get(fam))
        for var in vlist:
            r, rv = _d(s_m.get(var)), _d(v_m.get(var))
            if not r and not rv:
                continue
            vl, wd = _num(r.get("vault_locked_usd")), int(_num(r.get("win_deposits_cnt")) or 0)
            out.append(f"| {fam} | {_SHORT_VAR.get(var, var)} | {_usd(vl)} ({_pct(r.get('vl_pct_w0'), 2)}) | {_usd(r.get('vl_per_day_usd'))} | {_usd(r.get('vl_surviving_after_liq_usd'))} | {_pct(r.get('min_opw_pct_w0'), 1)} | {wd} ({_usd(vl / wd if (vl is not None and wd > 0) else None)}) | {int(_num(r.get('skipped_below_w0_cnt')) or 0)}/{_usd(r.get('skipped_usd'))} | {_pct(r.get('max_dd_opw_pct'), 2)} |")
            cv = next((_num(rv.get(ck)) for ck in ("deposit_cv", "vl_cv", "cv", "cv_pct", "deposit_std_usd") if _num(rv.get(ck)) is not None), None)
            if fam == "ALL" and cv is not None and ("V15_HWM" in var or "PCT20_HWM" in var):
                cv_notes.append(f"{_SHORT_VAR.get(var, var)}={cv:.3f}")
    m35 = [f"{f}: V15H VL={_usd(_d(_d(_d(bfs.get(f)).get('All')).get('V2_NOCYCLE_V15_HWM')).get('vault_locked_usd'))} vs P20H={_usd(_d(_d(_d(bfs.get(f)).get('All')).get('V2_NOCYCLE_PCT20_HWM')).get('vault_locked_usd'))}" for f in ("M3", "M5") if _d(_d(bfs.get(f)).get("All"))]
    out.append("- **V15_HWM vs 20% (`PCT20_HWM`) vs `Option A+` vs `R2-D1`**: `V15_HWM` agrupa 1/5 WIN (5x menos depositos que `PCT20_HWM` a tasa 20%, con piso `OpW>=W_0`); `Option A+` (`Ref_Actual`) barre excedente libre; `R2-D1` barre `0-open` con $0 fee taker." + (" CV: " + ", ".join(cv_notes) + "." if cv_notes else "") + (" " + "; ".join(m35) + "." if m35 else ""))
    decap_rows = sorted(
        [(m_r, str(pk), tp, _d(_d(pv).get(kr)), _d(_d(pv).get(kh)))
         for pk, pv in byp.items()
         for tp, kr, kh in (("V2_NC", "V2_NOCYCLE_V15_RAW", "V2_NOCYCLE_V15_HWM"), ("Ref_Pure", "REF_PURE_V15_RAW", "REF_PURE_V15_HWM"), ("Ref_NoV", "REF_NOVAULT_V15_RAW", "REF_NOVAULT_V15_HWM"))
         if (m_r := _num(_d(_d(pv).get(kr)).get("min_opw_pct_w0"))) is not None],
        key=lambda x: x[0],
    )
    below_w0 = [x for x in decap_rows if x[0] < 100.0]
    show_d = below_w0[:5] if below_w0 else decap_rows[:3]
    d_meta = ", ".join(f"{k}={_sc(v)}" for k, v in list(decap.items())[:4] if not isinstance(v, (dict, list)))
    out += ["", "### 4.2 Descapitalizacion Pasiva (`OpW < W_0`): `V15_RAW` vs `V15_HWM` `[EXACT_REACCOUNTING_E8]` / `[COUNTERFACTUAL_E8]`",
            f"- **Hallazgo**: `decap_v15_raw={ev.get('decapitalization_detected_v15_raw')}` (`{len(below_w0)}` casos `<100% W_0` bajo `V15_RAW`); peor `minOpW%`: `V15_RAW={_pct(ev.get('v15_raw_worst_min_opw_pct'))}` vs `V15_HWM={_pct(ev.get('v15_hwm_worst_min_opw_pct'))}`." + (f" Audit: `{d_meta}`." if d_meta else "")]
    if show_d:
        out += ["| Portafolio | Rama | RAW minOpW% | RAW OpW | HWM minOpW% | HWM OpW | HWM Skip (n/$) | VL_surv_liq |", "|---|---|---:|---:|---:|---:|---:|---:|"]
        out += [f"| {pk} | {tp} | **{_pct(m_r, 2)}** | {_usd(rr.get('op_wallet_usd'))} | {_pct(rh.get('min_opw_pct_w0'), 2)} | {_usd(rh.get('op_wallet_usd'))} | {int(_num(rh.get('skipped_below_w0_cnt')) or 0)}/{_usd(rh.get('skipped_usd'))} | {_usd(rh.get('vl_surviving_after_liq_usd'))} |" for m_r, pk, tp, rr, rh in show_d]
    cpb = _d(sim.get("compound_proxy_bounds"))
    cpb_f = _d(cpb.get("by_family")) if isinstance(cpb.get("by_family"), dict) else cpb
    out += ["", f"### 4.3 Cota de Re-Sizing Compuesto (`clip = {CLIP_NUM}/{CLIP_DEN} * OpW`) `[MODEL_PROXY]`",
            "- **Restriccion `[MODEL_PROXY]`**: Escalado lineal de `clip` con `OpW`; **ZERO fills L2 FIFO sinteticos** y sin alterar cola real de libro.",
            "| Fam | Variante | E_MTM Exacto | Proxy dE_MTM | E_MTM + Proxy | minOpW% |", "|---|---|---:|---:|---:|---:|"]
    for fam in _FAM_ALL:
        s_m, c_m = _d(_d(bfs.get(fam)).get("All")), _d(cpb_f.get(fam))
        for var in (_PROXY_ALL if fam == "ALL" else _PROXY_FAM):
            r, rc = _d(s_m.get(var)), _d(c_m.get(var))
            if r or rc:
                em = _num(r.get("e_mtm_net_usd"))
                pdlt = next((_num(x) for x in (rc.get("proxy_delta_e_mtm_usd"), rc.get("delta_e_mtm_usd"), r.get("proxy_delta_e_mtm_usd")) if _num(x) is not None), None)
                out.append(f"| {fam} | {_SHORT_VAR.get(var, var)} | {_usd(em, True)} | {_usd(pdlt, True)} | {_usd(em + pdlt if (em is not None and pdlt is not None) else None, True)} | {_pct(r.get('min_opw_pct_w0'), 1)} |")
    return out


def _sec5(p: dict[str, Any], vault_dir_rel: str, out_json_rel: str, out_md_rel: str) -> list[str]:
    eh = _d(p.get("epistemic_header"))
    stage, cut_clt = str(eh.get("stage_label") or STAGE_LABEL_DEFAULT), str(eh.get("official_cut_clt") or OFFICIAL_CUT_CLT)
    cut_h, t_crit = _num(eh.get("official_cut_hours")) or OFFICIAL_CUT_HOURS, _num(eh.get("t_crit")) or T_CRIT_V4
    host = str(eh.get("prod_host_no_touch") or PROD_HOST_NO_TOUCH)
    return [
        "", f"## 5. Recomendacion Fria de Arquitectura `VORTEX-ALFA-4.4` (Corte `{cut_h:.0f}h` `{cut_clt}`) & CLI Verbatim", "",
        f"- **Freeze `{host}` `[INFERENCE]`**: Zero-touch en produccion hasta `{cut_clt}` (`{cut_h:.0f}h`); prohibido promover variantes en `{stage}` (`K={int(_num(eh.get('k_budget_spent')) or 0)}`).",
        "- **Arquitectura Condicional `432h` `[INFERENCE]`**: (1) **Descartar `V15_RAW`** (descapitalizacion pasiva `OpW < W_0` en `M4`). (2) **Evaluar `Simple + V15_HWM` (piso `OpW >= W_0`)** junto a `PCT20_HWM` y `R2-D1` (0-open, $0 fee taker); apagar `CycleFlushV2`/`L2B` evita comisiones taker destructivas, mientras `L2A (-9.45%)` queda condicionado a cola extrema (`STRKUSDT`) en OOS ciego.",
        f"- **Gate Ciego `{cut_h:.0f}h`**: Promover solo si `|t_NW(lag=6)| >= {t_crit:.4f}` en `Full`, `Ex-STRK` y `Ex-THIN`, mismo signo `H1/H2`, `LOSO` consistente, `minOpW >= 100% W_0` y `drift_e8 == 0`.", "",
        f"### Comando CLI Verbatim Reutilizable (`90h` / `168h` / `432h`)",
        f"- **Artefactos**: `vault={vault_dir_rel}` | `json={out_json_rel}` | `md={out_md_rel}`.", "",
        "```powershell",
        f"python -B scripts/research/lab_v44_vault15_simple_runner.py --vault-dir {vault_dir_rel} --out-json {out_json_rel} --out-md {out_md_rel} --stage-label {stage}",
        "python -B scripts/research/lab_v44_vault15_simple_runner.py --vault-dir data_local/audit_v431_168h/vault_v4_168h --out-json data_local/audit_v431_168h/lab_v44_vault15_simple_168h_results.json --out-md DOCS/LAB_V44_VAULT15_SIMPLE_168H_REPORT.md --stage-label STAGE1_EXPLORATORY_168H",
        "python -B scripts/research/lab_v44_vault15_simple_runner.py --vault-dir data_local/audit_v431_432h/vault_v4_432h --out-json data_local/audit_v431_432h/lab_v44_vault15_simple_432h_results.json --out-md DOCS/LAB_V44_VAULT15_SIMPLE_432H_REPORT.md --stage-label STAGE2_BLIND_OOS_432H",
        "```",
    ]


def build_report_markdown(payload: dict[str, Any], vault_dir_rel: str, out_json_rel: str, out_md_rel: str) -> str:
    """Build deterministic <= 26 KiB forensic Markdown report from canonical payload."""
    p = _d(payload)
    md = "\n".join(_sec1(p) + _sec2(p) + _sec3(p) + _sec4(p) + _sec5(p, vault_dir_rel, out_json_rel, out_md_rel)).replace("\r\n", "\n") + "\n"
    raw_bytes = len(md.encode("utf-8"))
    assert raw_bytes <= MAX_REPORT_BYTES, f"Report bytes {raw_bytes} > MAX_REPORT_BYTES ({MAX_REPORT_BYTES})"
    return md
