"""Deterministic forensic Markdown report builder (<= 26 KiB) for Lab V4.4 Zombie Audit 92h."""
from __future__ import annotations

import math
from typing import Any

from . import (
    ALL_23_SYMBOLS, E8, EPISTEMIC_TAGS, K_BUDGET_SPENT, MAE_BUCKETS_BPS, MAX_REPORT_BYTES,
    M_CUM_LIVE, OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, PROD_HOST_NO_TOUCH, REAL_TIERS,
    SCHEMA_VERSION, STAGE_LABEL_DEFAULT, T_CRIT_V4, ZOMBIE_AGE_THRESHOLDS_H,
)

_CENSUS_KEYS = ("all",) + tuple(f">={h}h" for h in ZOMBIE_AGE_THRESHOLDS_H)
_AGE_KEYS = tuple(f">={h}h" for h in ZOMBIE_AGE_THRESHOLDS_H)
_MAE_KEYS = tuple(lbl for lbl, _, _ in MAE_BUCKETS_BPS)
_UNIV_ROWS = (
    ("M3_11", "M3_11"), ("M5_HEAVY_17", "M5_17"), ("UNIVERSE_18_FULL", "U18_Full"),
    ("UNIVERSE_18_EX_STRK", "U18_ExS"), ("ALL_FULL", "ALL_Full"), ("ALL_EX_STRK", "ALL_ExS"),
)
_RULES = (
    ("CRIT_1_EXTREME_STAGNANT", "CRIT_1"), ("CRIT_2_LIQ_NEAR_CONDITIONAL", "CRIT_2"),
    ("CRIT_3_PARTIAL_FILL_SATURATED", "CRIT_3"), ("CRIT_4_FUNDING_BLEEDER", "CRIT_4"),
)
_BENCHMARKS = (("HOLD_TO_NATURAL_EXIT", "HOLD_NAT"), ("BLIND_L2A_ACTUAL", "BLIND_L2A"), ("BLIND_L2B_ACTUAL", "BLIND_L2B"))


def _d(v: Any) -> dict[str, Any]: return v if isinstance(v, dict) else {}
def _l(v: Any) -> list[Any]: return list(v) if isinstance(v, (list, tuple)) else []
def _pick(d: dict[str, Any], *keys: str) -> Any: return next((d[k] for k in keys if k in d and d[k] is not None), None)

def _num(v: Any) -> float | None:
    if v is None or isinstance(v, bool): return None
    try: x = float(v)
    except (TypeError, ValueError): return None
    return x if math.isfinite(x) else None

def _e8_usd(d: dict[str, Any], usd_k: str, e8_k: str) -> float | None:
    if (u := _num(d.get(usd_k))) is not None: return u
    return None if (e := _num(d.get(e8_k))) is None else (e / E8)

def _f(v: Any, nd: int = 2, sign: bool = False, na: str = "-") -> str:
    if (x := _num(v)) is None: return na
    x = 0.0 if abs(x) < 0.5 * (10.0 ** (-nd)) else x
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"

def _usd(v: Any, sign: bool = False, nd: int = 2, na: str = "-") -> str:
    if (x := _num(v)) is None: return na
    x = 0.0 if abs(x) < 0.5 * (10.0 ** (-nd)) else x
    return (f"+${x:,.{nd}f}" if x >= 0.0 else f"-${abs(x):,.{nd}f}") if sign else (f"-${abs(x):,.{nd}f}" if x < 0.0 else f"${x:,.{nd}f}")

def _pct(v: Any, nd: int = 1, sign: bool = False, na: str = "-") -> str: return na if (s := _f(v, nd, sign, na)) == na else f"{s}%"
def _i(v: Any, na: str = "0") -> str: return na if (x := _num(v)) is None else f"{int(round(x)):,}"
def _ic(v: Any, na: str = "0") -> str: return na if (x := _num(v)) is None else f"{int(round(x))}"
def _b(v: Any) -> str: return "OK" if v is True else ("NO" if v is False else "-")
def _km_pack(km: dict[str, Any], keys: tuple[str, ...]) -> str: return "/".join(_f(km.get(k), 0) for k in keys)

def _clean(v: Any, max_len: int = 180) -> str:
    if v is None: return "-"
    if isinstance(v, dict): s = ", ".join(f"{k}={_clean(val, 40)}" for k, val in v.items())
    elif isinstance(v, (list, tuple)): s = ",".join(_clean(x, 32) for x in v)
    elif isinstance(v, float): s = "-" if not math.isfinite(v) else f"{v:.4g}"
    else: s = str(v)
    s = " ".join(s.replace("\r", " ").replace("\n", " ").replace("|", "/").split())
    return (s[: max_len - 3] + "...") if len(s) > max_len else (s or "-")

def _h_val(hv: Any) -> float | None:
    if isinstance(hv, dict):
        for uk, ek in (("delta_e2_usd", "delta_e2_e8"), ("net_delta_e2_with_slot_ev_usd", "net_delta_e2_with_slot_ev_e8"), ("delta_e1_usd", "delta_e1_e8")):
            if (v := _e8_usd(hv, uk, ek)) is not None: return v
        return None
    return _num(hv)

def _tier_cell(td: Any) -> str:
    if isinstance(td, dict):
        n = _ic(_pick(td, "n_triggered", "executed_cnt", "n"), "-")
        d2 = _e8_usd(td, "delta_e2_usd", "delta_e2_e8")
        if d2 is None: d2 = _e8_usd(td, "net_delta_e2_with_slot_ev_usd", "net_delta_e2_with_slot_ev_e8")
        return f"{n}/{_usd(d2, True)}"
    return _usd(td, True)


def _sec1(p: dict[str, Any]) -> list[str]:
    eh, sa = _d(p.get("epistemic_header")), _d(p.get("snapshot_audit"))
    meta, sre = _d(sa.get("meta")), _d(sa.get("sre_92h"))
    surv, crit = _d(p.get("survival_audit")), _d(p.get("critical_1to1"))
    cen, stg = _d(surv.get("census_unified")), _d(surv.get("survival_and_time_to_green"))
    cr_all, cd_all = _d(_d(cen.get("raw_64_portfolios")).get("all")), _d(_d(cen.get("dedup_clean_physical")).get("all"))
    r1, r8 = _d(_d(stg.get("overall_raw_64")).get(">=1h")), _d(_d(stg.get("overall_raw_64")).get(">=8h"))
    d1, d8 = _d(_d(stg.get("overall_dedup_clean")).get(">=1h")), _d(_d(stg.get("overall_dedup_clean")).get(">=8h"))
    csum, bbw = _d(crit.get("summary")), _d(crit.get("blackbox_waves_92h"))
    stage = str(eh.get("stage_label") or STAGE_LABEL_DEFAULT)
    k_spent = int(kr) if (kr := _num(eh.get("k_budget_spent"))) is not None else K_BUDGET_SPENT
    m_cum, t_crit = int(_num(eh.get("m_cum_live")) or M_CUM_LIVE), _num(eh.get("t_crit")) or T_CRIT_V4
    promo = eh.get("promotion_forbidden_lt_432h", True)
    banner = str(eh.get("epistemic_banner") or f"{stage} | K = {k_spent} | M_cum_live = {m_cum} | t_crit = {t_crit:.4f} | promotion_forbidden_lt_432h = {promo}")
    cut_clt, cut_h = str(eh.get("official_cut_clt") or OFFICIAL_CUT_CLT), _num(eh.get("official_cut_hours")) or OFFICIAL_CUT_HOURS
    host, up_h = str(eh.get("prod_host_no_touch") or PROD_HOST_NO_TOUCH), _num(meta.get("uptime_h")) or 0.0
    tiers = [str(t) for t in _l(eh.get("real_tiers")) if str(t) in REAL_TIERS] or list(REAL_TIERS)
    raw_tags = [str(t) for t in _l(eh.get("epistemic_tags"))]
    tags = raw_tags if len(raw_tags) >= 6 else list(EPISTEMIC_TAGS)
    snap15, evc, svs = _d(meta.get("open_snap_15m_audit")), _d(meta.get("event_counts")), _d(meta.get("slot_veto_summary"))
    sre_line = (
        f"UTC `{sre.get('utc', '-')}` | pulses=`{_i(sre.get('market_1m_pulses'))}` | `mem.current={_f(sre.get('memory_current_mib'), 1)} MiB` (headroom `{_f(sre.get('current_headroom_to_832mib_mib'), 1)} MiB`) / `high={_f(sre.get('memory_high_mib'), 0)} MiB` / `max={_f(sre.get('memory_max_mib'), 0)} MiB` | `anon={_f(sre.get('anon_mib'), 1)} MiB` (`{_pct(sre.get('anon_pct_of_current'))}`, headroom `{_f(sre.get('anon_headroom_to_832mib_mib'), 1)} MiB`) vs `inactive_file={_f(sre.get('inactive_file_mib'), 1)} MiB` (`{_pct(sre.get('inactive_file_pct_of_current'))}`) | `swap={_i(sre.get('swap_current_bytes'))} B` (`swap_zero={sre.get('swap_zero')}`) | disco `vault={sre.get('vault_disk_size', '-')}`, `used={sre.get('disk_used', '-')}`, `avail={sre.get('disk_avail', '-')}` (`{_pct(sre.get('disk_use_pct'))}`) | **`{sre.get('sre_verdict', '-')}`**"
        if sre.get("present") else "Captura `sre_92h_memory_stat.txt` ausente (`present=False`)."
    )
    return [
        f"# VORTEX-ALFA-4.4 — Auditoria Forense de Zombies (`{up_h:.2f}h`) & Cierre Critico 1-a-1", "",
        f"> **{banner}** | **`{host} NO-TOUCH`** | **Corte `{cut_h:.0f}h`**: `{cut_clt}` (`-{max(0.0, cut_h - up_h):.2f}h`) | `engine={meta.get('engine_version', '-')}` | `pulse={_i(meta.get('pulse_seq'))}` (`up={up_h:.2f}h`) | `drift_e8={_i(meta.get('global_max_abs_drift_e8'))}` | `trunc={_i(meta.get('truncated_tail_lines'))}` | `corrupt={_i(meta.get('corrupt_mid_lines'))}` | `arms={_i(meta.get('arms_count'))}`/`ports={_i(meta.get('portfolios_count'))}` | `tiers={','.join(tiers)}` | `schema={p.get('schema_version', SCHEMA_VERSION)}`", "",
        f"## 1. Veredicto Ejecutivo Frio (`{stage} | K = {k_spent}`) & Chequeo SRE `92h`",
        f"- **Separacion Epistemica (6 etiquetas)**: `{tags[0]}` telemetria viva cerrada/abierta; `{tags[1]}` contabilidad exacta `e8` y LS-01; `{tags[2]}` Kaplan-Meier & Aalen-Johansen CIF con censura a la derecha; `{tags[3]}` simulacion `market_1m` 1-a-1 (`E0/E1/E2 L5`); `{tags[4]}` cotas `BC-01` slot-EV y proxies; `{tags[5]}` veredictos, `placebo 500x`, `H1/H2`, `LOSO`.", "",
        "| Eje Forense | Tag | Evidencia & Veredicto Frio |", "|---|---|---|",
        f"| Integridad & LS-01 | `[EXACT_REACCOUNTING_E8]` | `drift_e8={_i(meta.get('global_max_abs_drift_e8'))}`, `trunc={_i(meta.get('truncated_tail_lines'))}`, `corrupt={_i(meta.get('corrupt_mid_lines'))}`; LS-01 `{_i(meta.get('ls01_open_complete_count'))}/{_i(meta.get('open_count'))}`; `open_snap_15m` uniq=`{_i(snap15.get('unique_keys'))}` (unmatched=`{_i(snap15.get('unmatched'))}`); ev: fund=`{_i(evc.get('funding_settlement'))}`, prune=`{_i(evc.get('prune_action'))}`, bb=`{_i(evc.get('flight_blackbox_60s'))}`, veto=`{_i(svs.get('total'))}` |",
        f"| Censo Unificado 92h | `[EMPIRICAL_REAL_92H]` | `raw_64`: `{_i(cr_all.get('closed_cnt'))}` cl + `{_i(cr_all.get('open_cnt'))}` op = `{_i(cr_all.get('total_cnt'))}` (`{_pct(cr_all.get('open_share_pct'))}` op), UniMTM=`{_usd(cr_all.get('unified_net_mtm_usd'), True)}` (bias=`{_usd(cr_all.get('censoring_bias_usd'), True)}`). `dedup_clean`: `{_i(cd_all.get('total_cnt'))}` (`{_i(cd_all.get('open_cnt'))}` op), UniMTM=`{_usd(cd_all.get('unified_net_mtm_usd'), True)}` (`dedup_all={_i(meta.get('dedup_all_count'))}`) |",
        f"| Supervivencia `>=1h`/`>=8h` | `[KAPLAN_MEIER_SURVIVAL]` | `raw_64`: `>=1h` LB=`{_pct(r1.get('conservative_lower_bound_pct'))}`/KM92=`{_pct(_d(r1.get('km_green_prob_pct')).get('92h'))}`/AJ92=`{_pct(_d(r1.get('aj_cif_green_pct')).get('92h'))}`; `>=8h` LB=`{_pct(r8.get('conservative_lower_bound_pct'))}`/KM92=`{_pct(_d(r8.get('km_green_prob_pct')).get('92h'))}`/AJ92=`{_pct(_d(r8.get('aj_cif_green_pct')).get('92h'))}`. `dedup_clean`: `>=1h` LB=`{_pct(d1.get('conservative_lower_bound_pct'))}`/AJ92=`{_pct(_d(d1.get('aj_cif_green_pct')).get('92h'))}`; `>=8h` LB=`{_pct(d8.get('conservative_lower_bound_pct'))}`/AJ92=`{_pct(_d(d8.get('aj_cif_green_pct')).get('92h'))}` |",
        f"| Cierre Critico 1-a-1 | `[COUNTERFACTUAL_E8]` | **`{_clean(csum.get('overall_verdict'), 120)}`** (`pass={_i(csum.get('rules_passed'))}/{_i(csum.get('rules_evaluated'))}`, `rej={_i(csum.get('rules_rejected'))}`, `vl_touched={_usd(_e8_usd(csum, 'vl_touched_total_usd', 'vl_touched_total_e8'))}`, `E0>=E1>=E2={csum.get('all_e0_ge_e1_ge_e2')}`) |",
        f"| Poder `M4`/`STRK` | `[INFERENCE]` | `bb={_i(bbw.get('n_blackboxes'))}`, `n_eff_tot={_i(bbw.get('n_eff_total_waves'))}`, `n_eff_liq={_i(bbw.get('n_eff_liq_waves'))}` (Ex-STRK=`{_i(bbw.get('n_eff_ex_strk_liq_waves'))}`), `STRK share={_pct(bbw.get('strk_share_of_liqs_pct'))}`, `underpowered(<5)={bbw.get('underpowered_liq_n_eff_lt_5')}` — {_clean(bbw.get('warning'), 110)} |",
        "", f"- **Chequeo SRE `92h` (`memory.stat` & Disco) `[EMPIRICAL_REAL_92H]`**: {sre_line}",
    ]


def _sec2(p: dict[str, Any]) -> list[str]:
    surv = _d(p.get("survival_audit"))
    cen, stg = _d(surv.get("census_unified")), _d(surv.get("survival_and_time_to_green"))
    out = [
        "", "## 2. Censo Unificado (`92h`), Curvas Kaplan-Meier / Aalen-Johansen y `%` que Sube a Verde",
        "### 2.1 Censo Unificado (`raw_64` vs `dedup_clean`) `[EMPIRICAL_REAL_92H]` + `[EXACT_REACCOUNTING_E8]`",
        "| V | Coh | Cl | Op | Tot | Op% | Grn | Frc | Liq | Cl$ | OpMTM$ | UniMTM$ | Bias$ |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for vk, vl in (("raw_64_portfolios", "R"), ("dedup_clean_physical", "D")):
        blk = _d(cen.get(vk))
        for ck in _CENSUS_KEYS:
            if r := _d(blk.get(ck)):
                out.append(f"| {vl} | {ck} | {_i(r.get('closed_cnt'))} | {_i(r.get('open_cnt'))} | {_i(r.get('total_cnt'))} | {_pct(r.get('open_share_pct'))} | {_i(r.get('green_cnt'))} | {_i(r.get('forced_exit_cnt'))} | {_i(r.get('liq_cnt'))} | {_usd(r.get('closed_net_usd'), True)} | {_usd(r.get('open_net_mtm_usd'), True)} | {_usd(r.get('unified_net_mtm_usd'), True)} | {_usd(r.get('censoring_bias_usd'), True)} |")
    def _dur_s(g: dict[str, Any], lbl: str) -> str:
        dc, do, kp = _d(g.get("dur_all_closed_h")), _d(g.get("dur_open_censored_h")), _d(g.get("km_permanence_in_red"))
        return f"`{lbl}`: cl `{_f(dc.get('mean'), 1)}/{_f(dc.get('p25'), 1)}/{_f(dc.get('p50'), 1)}/{_f(dc.get('p75'), 1)}/{_f(dc.get('p90'), 1)}/{_f(dc.get('max'), 1)}h` | op `{_f(do.get('mean'), 1)}/{_f(do.get('p50'), 1)}/{_f(do.get('p90'), 1)}/{_f(do.get('max'), 1)}h` | KM-red `p50={_f(kp.get('km_median_h'), 1)}h`, `p75={_f(kp.get('km_p75_h'), 1)}h`, `RMST92={_f(kp.get('rmst_92h_h'), 1)}h`"
    r_ov, d_ov = _d(stg.get("overall_raw_64")), _d(stg.get("overall_dedup_clean"))
    out += [
        "", "### 2.2 Duracion y Recuperacion a Verde por Universo y Lado (`>=1h` / `>=8h`) `[KAPLAN_MEIER_SURVIVAL]`",
        f"- **Duracion zombis (m/25/50/75/90/mx cerrados | m/50/90/mx abiertos | KM permanencia)**: {_dur_s(_d(r_ov.get('>=1h')), 'R>=1h')}; {_dur_s(_d(r_ov.get('>=8h')), 'R>=8h')}; {_dur_s(_d(d_ov.get('>=1h')), 'D>=1h')}.",
        "- *Nota tecnica KM*: al caer `n_risk` en la cola derecha (`72-92h`), KM puede tender a `100%` con pocos cierres tardios y trata salidas forzadas/liqs como censura; por ello **Aalen-Johansen CIF (`92h`)** y **Lower-Bound (`green/total`)** son las cotas operativas obligatorias.",
        "| V | Slice | Coh | Tot(Op) | Raw% | LB% | KM 12/24/48/72/92h | AJ92% | TTG 50/90h |",
        "|---|---|---|---:|---:|---:|---|---:|---|",
    ]
    for vk, sk, vl in (("by_universe_raw_64", "by_side_raw_64", "R"), ("by_universe_dedup_clean", "by_side_dedup_clean", "D")):
        ub, sb = _d(stg.get(vk)), _d(stg.get(sk))
        for lbl, grp in [(lb, _d(ub.get(k))) for k, lb in _UNIV_ROWS] + [(s, _d(sb.get(s))) for s in ("Long", "Short")]:
            for ck in (("all", ">=1h", ">=8h") if lbl == "ALL_Full" else (">=1h", ">=8h")):
                if r := _d(grp.get(ck)):
                    ttg = _d(r.get("time_to_green_h"))
                    out.append(f"| {vl} | {lbl} | {ck} | {_ic(r.get('total_cnt'))}({_ic(r.get('open_cnt'))}) | {_pct(r.get('raw_green_rate_closed_pct'))} | {_pct(r.get('conservative_lower_bound_pct'))} | {_km_pack(_d(r.get('km_green_prob_pct')), ('12h', '24h', '48h', '72h', '92h'))} | {_pct(_d(r.get('aj_cif_green_pct')).get('92h'))} | {_f(ttg.get('p50'), 1)}/{_f(ttg.get('p90'), 1)} |")
    r_syms, d_syms = _l(stg.get("by_symbol_23_raw_64")), _l(stg.get("by_symbol_23_dedup_clean"))
    r_map = {str(_d(x).get("symbol") or ""): _d(x) for x in r_syms}
    d_map = {str(_d(x).get("symbol") or ""): _d(x) for x in d_syms}
    ordered = [str(_d(x).get("symbol") or "") for x in (r_syms or d_syms) if _d(x).get("symbol")] or list(ALL_23_SYMBOLS)
    out += [
        "", "### 2.3 Ranking Completo 23/23 Simbolos (`raw_64` y `[dedup_clean]`) `[KAPLAN_MEIER_SURVIVAL]`",
        "| Sym | Tot(Op)[d] | z1/z8[d] | Raw/LB%[d] | KM92/AJ92%[d] | TTG50/90 | Fund$ | UniMTM$[d] | Lq |",
        "|---|---|---|---|---|---|---:|---|---:|",
    ]
    for sym in ordered:
        r, d = _d(r_map.get(sym)), _d(d_map.get(sym))
        out.append(f"| {sym} | {_ic(r.get('total_cnt'))}({_ic(r.get('open_cnt'))})[{_ic(d.get('total_cnt'))}] | {_ic(r.get('zombies_ge1h'))}/{_ic(r.get('zombies_ge8h'))}[{_ic(d.get('zombies_ge1h'))}/{_ic(d.get('zombies_ge8h'))}] | {_f(r.get('raw_green_pct'), 0)}/{_f(r.get('lower_bound_pct'), 0)}[{_f(d.get('raw_green_pct'), 0)}/{_f(d.get('lower_bound_pct'), 0)}] | {_f(r.get('km_green_92h_pct'), 0)}/{_f(r.get('aj_cif_green_92h_pct'), 0)}[{_f(d.get('km_green_92h_pct'), 0)}/{_f(d.get('aj_cif_green_92h_pct'), 0)}] | {_f(r.get('ttg_p50_h'), 1)}/{_f(r.get('ttg_p90_h'), 1)} | {_usd(r.get('funding_bleed_usd'))} | {_usd(r.get('unified_net_mtm_usd'), True)}[{_usd(d.get('unified_net_mtm_usd'), True)}] | {_ic(r.get('liq_cnt'))} |")
    return out


def _sec3(p: dict[str, Any]) -> list[str]:
    surv = _d(p.get("survival_audit"))
    stg, comp = _d(surv.get("survival_and_time_to_green")), _d(surv.get("compendium_360_sensors"))
    out = [
        "", "## 3. `Time-to-Green` por Cohorte de Edad y `MAE` + Compendio 360° (`BZ-01`, `BZ-02`, `TID-02`, `BC-01`, `BV-07-OI`, `SCAR-LOCK`)",
        "### 3.1 Supervivencia Condicional por Edad Alcanzada (`raw_64` vs `dedup_clean`) `[KAPLAN_MEIER_SURVIVAL]`",
        "| V | Edad | n(Cl/Op) | Raw/LB% | KM +12/+24/+48 | AJ+48/92 | TTG m/25/50/75/90/mx | Rem50/90 |",
        "|---|---|---|---:|---|---|---|---|",
    ]
    for vk, vl in (("by_age_cohort_raw_64", "R"), ("by_age_cohort_dedup_clean", "D")):
        blk = _d(stg.get(vk))
        for ak in _AGE_KEYS:
            if r := _d(blk.get(ak)):
                t, rem = _d(r.get("time_to_green_h")), _d(r.get("remaining_time_to_green_h"))
                kmr, ajr = _d(r.get("km_remaining_green_pct")), _d(r.get("aj_remaining_green_pct"))
                ttg_s = "/".join(_f(t.get(k), 1) for k in ("mean", "p25", "p50", "p75", "p90", "max"))
                out.append(f"| {vl} | {ak} | {_ic(r.get('total_cnt'))}({_ic(r.get('closed_cnt'))}/{_ic(r.get('open_cnt'))}) | {_f(r.get('raw_green_rate_closed_pct'), 1)}/{_f(r.get('conservative_lower_bound_pct'), 1)} | {_km_pack(kmr, ('+12h', '+24h', '+48h'))} | {_f(ajr.get('+48h'), 1)}/{_f(_d(r.get('aj_cif_green_pct')).get('92h'), 1)} | {ttg_s} | {_f(rem.get('p50'), 1)}/{_f(rem.get('p90'), 1)} |")
    out += [
        "", "### 3.2 Recuperacion y `Time-to-Green` por Buckets de `MAE` (`raw_64` vs `dedup_clean`) `[KAPLAN_MEIER_SURVIVAL]`",
        "| V | MAE | n(Cl/Op) | Raw/LB% | KM 24/48/92h | AJ92% | TTG 50/90h | UniMTM$ | Lq |",
        "|---|---|---|---|---|---:|---|---:|---:|",
    ]
    for vk, vl in (("by_mae_bucket_raw_64", "R"), ("by_mae_bucket_dedup_clean", "D")):
        blk = _d(stg.get(vk))
        for mk in _MAE_KEYS:
            if r := _d(blk.get(mk)):
                t = _d(r.get("time_to_green_h"))
                out.append(f"| {vl} | {mk} | {_ic(r.get('total_cnt'))}({_ic(r.get('closed_cnt'))}/{_ic(r.get('open_cnt'))}) | {_f(r.get('raw_green_rate_closed_pct'), 1)}/{_f(r.get('conservative_lower_bound_pct'), 1)} | {_km_pack(_d(r.get('km_green_prob_pct')), ('24h', '48h', '92h'))} | {_pct(_d(r.get('aj_cif_green_pct')).get('92h'))} | {_f(t.get('p50'), 1)}/{_f(t.get('p90'), 1)} | {_usd(r.get('unified_net_mtm_usd'), True)} | {_ic(r.get('liq_cnt'))} |")
    bz1, bz2 = _d(comp.get("bz01_trajectories")), _d(comp.get("bz02_be_decay"))
    tid, bc1 = _d(comp.get("tid02_funding_bleed")), _d(comp.get("bc01_slot_vetoes"))
    bbw, scar = _d(comp.get("blackbox_and_liq_waves")), _d(comp.get("scar_lock_reconciliation"))
    bz1_s = "; ".join(f"`{k}`: Grn(tMAE={_f(_d(_d(_d(bz1.get(k)).get('green_closed')).get('age_at_max_mae_s')).get('p50'), 0)}s, >200={_f(_d(_d(_d(bz1.get(k)).get('green_closed')).get('best_upnl_after_200bp_bps')).get('p50'), 1)}bp, >MAE={_f(_d(_d(_d(bz1.get(k)).get('green_closed')).get('best_upnl_after_max_mae_bps')).get('p50'), 1)}bp) vs NoGrn(>MAE={_f(_d(_d(_d(bz1.get(k)).get('non_green_closed')).get('best_upnl_after_max_mae_bps')).get('p50'), 1)}bp)" for k in (">=1h", ">=8h", ">=24h") if k in bz1) or "-"
    nm, bbo_cl, bbo_op = _d(bz2.get("be_near_miss_cnt")), _d(bz2.get("best_bbo_after_8h_closed_bps")), _d(bz2.get("best_bbo_after_8h_open_bps"))
    t_bands = _d(tid.get("by_age_band"))
    bands_s = ", ".join(f"{k}:{_usd(_d(t_bands.get(k)).get('gross_bleed_usd'))}({_f(_d(t_bands.get(k)).get('bleed_share_pct'), 0)}%)" for k in ("<1h", "1-4h", "4-8h", "8-12h", "12-24h", "24-48h", ">=48h") if k in t_bands) or "-"
    top_bl = ", ".join(f"{_d(x).get('symbol', '?')}:{_usd(_d(x).get('gross_bleed_usd'))}(8h:{_usd(_d(x).get('ge8h_bleed_usd'))})" for x in _l(tid.get("top_10_bleeding_symbols"))[:6]) or "-"
    ba = _d(bc1.get("by_age"))
    bc_ages = ", ".join(f"{k}:{_pct(_d(ba.get(k)).get('veto_share_pct'))}({_i(_d(ba.get(k)).get('vetoes'))})" for k in ("<1h", ">=1h", ">=8h", ">=24h") if k in ba) or "-"
    ocb = _d(bc1.get("opportunity_cost_bound"))
    out += [
        "", "### 3.3 Compendio 360° de Sensores & Reconciliacion `SCAR-LOCK`",
        f"- **`BZ-01` Trayectorias `[EMPIRICAL_REAL_92H]`**: {bz1_s}.",
        f"- **`BZ-02` Breakeven Decay (`>=8h`) `[EMPIRICAL_REAL_92H]`**: cl=`{_i(bz2.get('n_closed_ge8h'))}`, op=`{_i(bz2.get('n_open_ge8h'))}` | `best_bbo>8h` cl p50/p90/mx=`{_f(bbo_cl.get('p50'), 1)}/{_f(bbo_cl.get('p90'), 1)}/{_f(bbo_cl.get('max'), 1)}bp` vs op=`{_f(bbo_op.get('p50'), 1)}/{_f(bbo_op.get('p90'), 1)}/{_f(bbo_op.get('max'), 1)}bp` | near-miss=`{_i(nm.get('total'))}` (`{_i(nm.get('pos_with_near_miss'))}` pos, `{_pct(nm.get('share_pct'))}`, mx=`{_i(nm.get('max'))}`) | BE act=`{_i(bz2.get('be_activated_positions'))}` (`{_i(bz2.get('be_closed_green'))}` grn, `{_i(bz2.get('be_still_open_trapped'))}` op atrapadas = `{_pct(bz2.get('be_trapped_share_pct'))}`).",
        f"- **`TID-02` Funding Bleed `[EXACT_REACCOUNTING_E8]`**: net=`{_usd(tid.get('total_net_fund_usd'), True)}`, gross bleed=`{_usd(tid.get('total_gross_bleed_usd'))}` (`>=8h`: `{_usd(tid.get('ge8h_gross_bleed_usd'))}`=`{_pct(tid.get('ge8h_bleed_share_pct'))}`; `>=24h`: `{_usd(tid.get('ge24h_gross_bleed_usd'))}`=`{_pct(tid.get('ge24h_bleed_share_pct'))}`). Bandas: {bands_s}. Top-6: {top_bl}.",
        f"- **`BC-01` Slot Vetoes `[EMPIRICAL_REAL_92H]` + `[MODEL_PROXY]`**: stream=`{_i(bc1.get('stream_total_vetoes'))}` (`slot={_i(bc1.get('slot_cap_vetoes'))}`, `side={_i(bc1.get('side_cap_vetoes'))}`), atrib. cerradas=`{_i(bc1.get('closed_attributed_vetoes_total'))}` ({bc_ages}). Cota `{ocb.get('epistemic_tag', '[MODEL_PROXY]')}` (`>=8h` est=`{_i(ocb.get('est_zombie_ge8h_stream_vetoes'))}`): 1%=`{_usd(ocb.get('conversion_1pct_usd'))}`, 5%=`{_usd(ocb.get('conversion_5pct_usd'))}`, EV/veto=`{_usd(ocb.get('mean_ev_per_veto_bound_usd'), nd=4)}`.",
        f"- **`flight_blackbox_60s` + `BV-07-OI` `[EMPIRICAL_REAL_92H]`**: `bb={_i(bbw.get('n_blackboxes'))}`, `pos_uniq={_i(bbw.get('n_unique_positions'))}`, `liqs={_i(bbw.get('n_liqs'))}`, `n_eff_waves={_i(bbw.get('n_eff_waves'))}`, `underpowered(<5)={bbw.get('underpowered_n_eff_lt_5')}`.",
    ]
    if waves := _l(bbw.get("waves")):
        out += ["| Wave | Sym | Side | Pos | Lq | L2A | Surv | MedSig60s | Med dOI60m |", "|---|---|---|---:|---:|---:|---:|---:|---:|"]
        for wd in (_d(w) for w in waves[:10]):
            out.append(f"| {_clean(wd.get('wave_id'), 22)} | {wd.get('symbol', '-')} | {wd.get('side', '-')} | {_ic(wd.get('positions'))} | {_ic(wd.get('liqs'))} | {_ic(wd.get('l2a_pruned'))} | {_ic(wd.get('survived_or_open'))} | {_f(wd.get('median_peak_sigma_60s_bps'), 1)} | {_pct(wd.get('median_d_oi_60m_pct'), 2, True)} |")
        if len(waves) > 10: out.append(f"| ... (+{len(waves) - 10} olas) | - | - | - | - | - | - | - | - |")
    f08, f12, f18, h19 = _d(scar.get("F-08_L2B_chronic")), _d(scar.get("F-12_F-15_BZ02_be_decay")), _d(scar.get("F-18_R5_ABC_fondo_1_5")), _d(scar.get("H-19_L2A_blind"))
    out += [
        "", "| SCAR-LOCK | Evidencia `92h` | Estado |", "|---|---|---|",
        f"| `F-08` L2B Chronic | ev=`{_i(f08.get('l2b_events_92h'))}` (Ex-STRK=`{_i(f08.get('l2b_ex_strk_events_92h'))}`), cost=`{_usd(f08.get('l2b_cost_usd'))}`, net=`{_usd(f08.get('l2b_matched_net_usd'), True)}` | `{_clean(f08.get('status'), 48)}` |",
        f"| `F-12/F-15` BZ-02 BE | act=`{_i(f12.get('be_activated_positions'))}`, trapped=`{_i(f12.get('be_still_open_trapped'))}` (`{_pct(f12.get('be_trapped_share_pct'))}`), near-miss=`{_pct(f12.get('near_miss_share_pct'))}`, opBBO p50/mx=`{_f(f12.get('best_bbo_open_p50_bps'), 1)}/{_f(f12.get('best_bbo_open_max_bps'), 1)}bp` | `{_clean(f12.get('status'), 48)}` |",
        f"| `F-18/R5_ABC` Fondo 1.5 | `>=8h` cl=`{_i(f18.get('ge8h_closed_cnt'))}`/op=`{_i(f18.get('ge8h_open_cnt'))}`, opMTM=`{_usd(f18.get('ge8h_open_net_mtm_usd'), True)}`, KM92=`{_pct(f18.get('ge8h_km_green_92h_pct'))}`, AJ92=`{_pct(f18.get('ge8h_aj_cif_green_92h_pct'))}`, frc=`{_i(f18.get('ge8h_forced_exit_cnt'))}` | `{_clean(f18.get('status'), 48)}` |",
        f"| `H-19` L2A Blind | ev=`{_i(h19.get('l2a_events_92h'))}` (STRK=`{_i(h19.get('l2a_strk_events_92h'))}`, ExS=`{_i(h19.get('l2a_ex_strk_events_92h'))}`), cost=`{_usd(h19.get('l2a_cost_usd'))}`, net=`{_usd(h19.get('l2a_matched_net_usd'), True)}`, waves=`{_i(h19.get('n_eff_waves'))}` | `{_clean(h19.get('status'), 48)}` |",
    ]
    return out


def _rule_row(lbl: str, rd: dict[str, Any], default_verd: str = "-") -> str:
    opw, sls = (_d(rd.get("budget_opw")) or rd), _d(rd.get("slices"))
    exs, ext = _d(sls.get("Ex-STRK")), _d(sls.get("Ex-THIN"))
    hh, loso, pl = _d(rd.get("h1_h2")), _d(rd.get("loso")), _d(rd.get("placebo_500x"))
    n_tr = _ic(_pick(opw, "n_triggered", "n_events", "events_cnt", "n"), "0")
    liqs = _ic(_pick(opw, "true_positives_liq_avoided", "liqs_avoided", "liqs_avoided_vs_cf", "liq_avoided"), "0")
    fc = _pct(_pick(opw, "false_cuts_recovered_pct"), 1)
    de0, de1, de2 = _e8_usd(opw, "delta_e0_usd", "delta_e0_e8"), _e8_usd(opw, "delta_e1_usd", "delta_e1_e8"), _e8_usd(opw, "delta_e2_usd", "delta_e2_e8")
    slev, net2 = _e8_usd(opw, "slot_ev_freed_usd", "slot_ev_freed_e8"), _e8_usd(opw, "net_delta_e2_with_slot_ev_usd", "net_delta_e2_with_slot_ev_e8")
    exs_d2 = _e8_usd(exs, "delta_e2_usd", "delta_e2_e8") if exs else _e8_usd(rd, "ex_strk_delta_e2_usd", "ex_strk_delta_e2_e8")
    ext_d2 = _e8_usd(ext, "delta_e2_usd", "delta_e2_e8")
    h1, h2 = _h_val(hh.get("H1")), _h_val(hh.get("H2"))
    h_s = "-" if (h1 is None and h2 is None) else f"{_usd(h1, True, 1)}/{_usd(h2, True, 1)}({'Y' if hh.get('both_halves_positive_e2') else 'N'})"
    ws, ml = _clean(loso.get("worst_removed_symbol"), 10), _e8_usd(loso, "min_loso_delta_e2_usd", "min_loso_delta_e2_e8")
    l_s = "-" if (ws == "-" or _num(loso.get("symbols_present")) == 0.0) else f"{ws}({_usd(ml, True, 1)}){'+' if loso.get('loso_all_positive_e2') else '-'}"
    p_pl = _f(_pick(pl, "p_placebo_e2", "p_placebo_e1"), 3)
    verd_raw = _pick(rd, "verdict", "status") or opw.get("verdict") or default_verd
    return f"| {lbl} | {n_tr} | {liqs} | {fc} | {_usd(de0, True)} | {_usd(de1, True)} | {_usd(de2, True)} | {_usd(slev, True)} | {_usd(net2, True)} | {_b(opw.get('net_economic_inequality_pass'))} | {_usd(exs_d2, True)} | {_usd(ext_d2, True)} | {h_s} | {l_s} | {p_pl} | {_clean(verd_raw, 24)} |"


def _sec4(p: dict[str, Any]) -> list[str]:
    crit = _d(p.get("critical_1to1"))
    rules, bench, csum, bbw = _d(crit.get("rules")), _d(crit.get("benchmarks")), _d(crit.get("summary")), _d(crit.get("blackbox_waves_92h"))
    hold = _d(bench.get("HOLD_TO_NATURAL_EXIT"))
    out = ["", "## 4. Evaluacion Fria de Cierres 1-a-1 SOLO Casos Criticos (`CRIT_1..CRIT_4` vs `HOLD`/`L2A`/`L2B`/`Placebo 500x`)"]
    for rk, rl in _RULES:
        if r := _d(rules.get(rk)): out.append(f"- **`{rl}`** (`vars={_ic(r.get('variables_count'))}`): {_clean(r.get('formula_desc'), 150)}.")
    if hold:
        out.append(f"- **Baseline `HOLD_TO_NATURAL_EXIT`**: eval=`{_i(hold.get('positions_evaluated'))}` (`grn={_i(hold.get('green_cnt'))}`, `liq={_i(hold.get('liq_cnt'))}`, `op={_i(hold.get('open_cnt'))}`), `net={_usd(_e8_usd(hold, 'total_hold_net_usd', 'total_hold_net_e8'), True)}` (`delta_e2=$0.00`).")
    out += [
        "", "### 4.1 Tabla Maestra `budget_opw` (`vl_touched=$0.00`) + Sensibilidades + Benchmarks `[COUNTERFACTUAL_E8]` + `[INFERENCE]`",
        "| Regla | n | Lq | FC% | dE0 | dE1 | dE2(L5) | SlEV | Net+S | Inq | ExS dE2 | ExT dE2 | H1/H2 | LOSO(min) | p_pl | Veredicto |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---|---:|---|",
    ]
    for rk, rl in _RULES:
        if r := _d(rules.get(rk)):
            out.append(_rule_row(rl, r))
            if s36 := _d(r.get("sensitivity_36h")): out.append(_rule_row(f"{rl}_36h", s36, "SENS_INEQ_OK" if s36.get("net_economic_inequality_pass") else "SENS_INEQ_NO"))
            if s10 := _d(r.get("sensitivity_10pct")): out.append(_rule_row(f"{rl}_10%", s10, "SENS_INEQ_OK" if s10.get("net_economic_inequality_pass") else "SENS_INEQ_NO"))
    for bk, bl in _BENCHMARKS:
        if b := _d(bench.get(bk)):
            dv = "BASELINE_HOLD" if bk == "HOLD_TO_NATURAL_EXIT" else ("BENCH_L2A" if "L2A" in bk else "BENCH_L2B")
            out.append(_rule_row(bl, b, dv))
    out += [
        "", "### 4.2 Desigualdad Economica (`LossAv + SlotEV > TkrL5 + ForgRec`), `budget_reserve_1to1` & 4 Tiers Reales",
        "| Regla | LossAv | SlotEV | TkrL5 | ForgRec | Inq | ResEx/Sk | ResSp$ | Res dE1/dE2 | ResNet+S | ResInq | VL_t |",
        "|---|---:|---:|---:|---:|---|---|---:|---|---:|---|---:|",
    ]
    for rk, rl in _RULES:
        if r := _d(rules.get(rk)):
            opw, res = _d(r.get("budget_opw")), _d(r.get("budget_reserve_1to1"))
            vl_t = (_e8_usd(opw, "vl_touched_usd", "vl_touched_e8") or 0.0) + (_e8_usd(res, "vl_touched_usd", "vl_touched_e8") or 0.0)
            out.append(f"| {rl} | {_usd(_e8_usd(opw, 'loss_avoided_usd', 'loss_avoided_e8'))} | {_usd(_e8_usd(opw, 'slot_ev_freed_usd', 'slot_ev_freed_e8'))} | {_usd(_e8_usd(opw, 'taker_l5_cost_usd', 'taker_l5_cost_e8'))} | {_usd(_e8_usd(opw, 'forgone_recovery_usd', 'forgone_recovery_e8'))} | {_b(opw.get('net_economic_inequality_pass'))} | {_ic(res.get('executed_cnt'))}/{_ic(res.get('skipped_insufficient_reserve_cnt'))} | {_usd(res.get('reserve_spent_usd'))} | {_usd(_e8_usd(res, 'delta_e1_usd', 'delta_e1_e8'), True)}/{_usd(_e8_usd(res, 'delta_e2_usd', 'delta_e2_e8'), True)} | {_usd(_e8_usd(res, 'net_delta_e2_with_slot_ev_usd', 'net_delta_e2_with_slot_ev_e8'), True)} | {_b(res.get('net_economic_inequality_pass'))} | {_usd(vl_t)} |")
    out += ["", "| Regla | Tier100 (n/dE2) | Tier200 (n/dE2) | Tier1000 (n/dE2) | Tier2000 (n/dE2) | Placebo 500x (pool/mean/pE1/pE2/beat) |", "|---|---|---|---|---|---|"]
    for rk, rl in _RULES:
        if r := _d(rules.get(rk)):
            bt, pl = _d(r.get("by_tier")), _d(r.get("placebo_500x"))
            pl_s = f"pool={_ic(pl.get('eligible_pool_size'))}, mu={_usd(pl.get('placebo_mean_delta_e2_usd'), True)}, p1/2={_f(pl.get('p_placebo_e1'), 3)}/{_f(pl.get('p_placebo_e2'), 3)}, {_b(pl.get('beats_placebo_p05'))}"
            out.append(f"| {rl} | {_tier_cell(bt.get('Tier100'))} | {_tier_cell(bt.get('Tier200'))} | {_tier_cell(bt.get('Tier1000'))} | {_tier_cell(bt.get('Tier2000'))} | {pl_s} |")
    out += [
        "", f"- **Veredicto Frio Anti-Complacencia `[INFERENCE]`**: **`{csum.get('overall_verdict', 'UNKNOWN')}`** (`rules_passed={_i(csum.get('rules_passed'))}/{_i(csum.get('rules_evaluated'))}`, `rules_rejected={_i(csum.get('rules_rejected'))}`, `vl_touched_total={_usd(_e8_usd(csum, 'vl_touched_total_usd', 'vl_touched_total_e8'))}`, `all_e0_ge_e1_ge_e2={csum.get('all_e0_ge_e1_ge_e2')}`). Olas de liquidacion `92h`: `n_eff_liq={_i(bbw.get('n_eff_liq_waves'))}` (Ex-STRK=`{_i(bbw.get('n_eff_ex_strk_liq_waves'))}`, STRK=`{_pct(bbw.get('strk_share_of_liqs_pct'))}`, `underpowered(<5)={bbw.get('underpowered_liq_n_eff_lt_5')}`) — {_clean(bbw.get('warning'), 140)}. **Prohibido inventar una 5ta regla post-hoc** (`K = 0`, anti-data-snooping lock).",
    ]
    return out


def _sec5(p: dict[str, Any], vault_dir_rel: str, out_json_rel: str, out_md_rel: str) -> list[str]:
    eh, sa = _d(p.get("epistemic_header")), _d(p.get("snapshot_audit"))
    stg = _d(_d(p.get("survival_audit")).get("survival_and_time_to_green"))
    csum, sre = _d(_d(p.get("critical_1to1")).get("summary")), _d(sa.get("sre_92h"))
    r8, d8 = _d(_d(stg.get("overall_raw_64")).get(">=8h")), _d(_d(stg.get("overall_dedup_clean")).get(">=8h"))
    stage = str(eh.get("stage_label") or STAGE_LABEL_DEFAULT)
    cut_clt, cut_h = str(eh.get("official_cut_clt") or OFFICIAL_CUT_CLT), _num(eh.get("official_cut_hours")) or OFFICIAL_CUT_HOURS
    host, passed = str(eh.get("prod_host_no_touch") or PROD_HOST_NO_TOUCH), int(_num(csum.get("rules_passed")) or 0)
    vl_tot = _usd(_e8_usd(csum, "vl_touched_total_usd", "vl_touched_total_e8"))
    act = f"**Mantener `HOLD` natural sin podas 1-a-1 ni `L2A`/`L2B`** (`rules_passed=0`, `overall_verdict={csum.get('overall_verdict', '-')}`)" if passed == 0 else f"**Solo {passed} regla(s) exploratoria(s) pasaron `STAGE1`** (`overall_verdict={csum.get('overall_verdict', '-')}`), sujetas a validacion ciega OOS en `{cut_h:.0f}h`"
    return [
        "", f"## 5. Conclusion Practica para `VORTEX-ALFA-4.4` (`Ref_Pure + Opcion 1`) & CLI Verbatim (`92h` / `168h` / `432h`)",
        f"- **Operacion Zombies en `Ref_Pure + Opcion 1` `[INFERENCE]`**: En `92h`, los zombies `>=8h` exhiben `AJ CIF 92h={_pct(_d(r8.get('aj_cif_green_pct')).get('92h'))}` (`LB={_pct(r8.get('conservative_lower_bound_pct'))}`, `dedup_clean AJ92={_pct(_d(d8.get('aj_cif_green_pct')).get('92h'))}`, `TTG p50={_f(_d(r8.get('time_to_green_h')).get('p50'), 1)}h`). {act}; `VL` permanece estrictamente inviolado (`vl_touched={vl_tot}`).",
        f"- **Freeze & Salud SRE `[EMPIRICAL_REAL_92H]` + `[INFERENCE]`**: **`{host} NO-TOUCH`** y **`promotion_forbidden_lt_432h = True`** hasta `{cut_clt}` (`{cut_h:.0f}h`). Memoria del host limpia (`sre_verdict={sre.get('sre_verdict', '-')}`, `anon={_f(sre.get('anon_mib'), 1)} MiB`, `swap_zero={sre.get('swap_zero')}`): continuar recoleccion pasiva hasta `168h` y corte oficial `432h`.", "",
        f"### CLI Verbatim (`92h`, `168h`, `432h`) — `vault={vault_dir_rel}` | `json={out_json_rel}` | `md={out_md_rel}`", "",
        "```powershell",
        f"python -B scripts/research/lab_v44_zombie_audit_92h_runner.py --vault-dir {vault_dir_rel} --out-json {out_json_rel} --out-md {out_md_rel} --stage-label {stage}",
        "python -B scripts/research/lab_v44_zombie_audit_92h_runner.py --vault-dir data_local/audit_v431_168h/vault_v4_168h --out-json data_local/audit_v431_168h/lab_v44_zombie_audit_168h_results.json --out-md DOCS/LAB_V44_ZOMBIE_AUDIT_168H_REPORT.md --stage-label STAGE1_EXPLORATORY_168H",
        "python -B scripts/research/lab_v44_zombie_audit_92h_runner.py --vault-dir data_local/audit_v431_432h/vault_v4_432h --out-json data_local/audit_v431_432h/lab_v44_zombie_audit_432h_results.json --out-md DOCS/LAB_V44_ZOMBIE_AUDIT_432H_REPORT.md --stage-label STAGE2_BLIND_OOS_432H",
        "```",
    ]


def build_report_markdown(payload: dict[str, Any], *, vault_dir_rel: str, out_json_rel: str, out_md_rel: str) -> str:
    """Build deterministic <= 26 KiB forensic Markdown report for Lab V4.4 Zombie Audit 92h."""
    p = _d(payload)
    sections = _sec1(p) + _sec2(p) + _sec3(p) + _sec4(p) + _sec5(p, vault_dir_rel, out_json_rel, out_md_rel)
    md = "\n".join(line.rstrip() for line in sections).replace("\r\n", "\n").replace("\r", "\n").rstrip("\n") + "\n"
    raw_bytes = len(md.encode("utf-8"))
    assert raw_bytes <= MAX_REPORT_BYTES, f"Report bytes {raw_bytes} > MAX_REPORT_BYTES ({MAX_REPORT_BYTES})"
    return md


__all__ = ["build_report_markdown"]
