"""Deterministic forensic Markdown report builder (<=32 KiB) for VORTEX-ALFA-4.4 R1."""

from __future__ import annotations

import math
from typing import Any

from . import (
    CANONICAL_ARMS, CLIP_FRACTION, INCR_TAKER_FEE_BPS, MAKER_FEE_BPS, MATRIX_A_SPECS,
    MATRIX_B_SPECS, RUST_FORMULA_MAP, SCHEMA_VERSION, TAKER_FEE_BPS, TIER_CLIP_USD, TIERS,
)

MAX_REPORT_BYTES = 32 * 1024
_VIEWS = ("DEDUP_PHYSICAL",) + CANONICAL_ARMS
_MAT_A = tuple(s[0] for s in MATRIX_A_SPECS)
_MAT_B = tuple(s[0] for s in MATRIX_B_SPECS)
_FAM_ORDER = ("M3_11", "M5_HEAVY_17", "UNIVERSE_18", "ALL_TP")


def _d(v: Any) -> dict[str, Any]:
    return v if isinstance(v, dict) else {}


def _g(d: Any, *paths: str, default: Any = None) -> Any:
    """Return first non-None value matching any dotted path in dict d."""
    if not isinstance(d, dict):
        return default
    for p in paths:
        cur: Any = d
        for k in p.split("."):
            cur = cur[k] if (isinstance(cur, dict) and k in cur) else None
            if cur is None:
                break
        if cur is not None:
            return cur
    return default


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


def _i(v: Any, na: str = "0") -> str:
    x = _num(v)
    return na if x is None else str(int(round(x)))


def _pct(v: Any, d: int = 2, scale100: bool = False, na: str = "-") -> str:
    x = _num(v)
    if x is None:
        return na
    return f"{(x * 100.0 if scale100 else x):.{d}f}%"


def _ci(inf: dict[str, Any]) -> str:
    lo = _num(_g(inf, "boot_e1.ci95_lo", "boot.ci95_lo", "ci95_lo"))
    hi = _num(_g(inf, "boot_e1.ci95_hi", "boot.ci95_hi", "ci95_hi"))
    return "-" if (lo is None or hi is None) else f"[{lo:+.2f},{hi:+.2f}]"


def _sec1_verdict(res: dict[str, Any], sha256_hex: str) -> list[str]:
    meta, verd = _d(res.get("meta")), _d(_d(res.get("mod_d")).get("verdict"))
    ja, sc, m1 = _d(meta.get("join_audit")), _d(meta.get("sample_counts")), _d(meta.get("market_1m_l5_coverage"))
    corrupt_n = sum(int(v) for v in _d(meta.get("corrupt_mid_lines")).values() if _num(v) is not None)
    up_h = _num(meta.get("uptime_h")) or 0.0
    sha_s = f"`{sha256_hex[:16]}`" if sha256_hex else "`N/A`"
    lines = [
        "# VORTEX-ALFA-4.4 (Linea R1) — Informe Forense Win Ceilings (`TakeProfitSv`)",
        "",
        f"> **Stage**: `{res.get('stage_label', 'STAGE1_DEV_DIAGNOSTIC_17H')}` | **Schema**: `{res.get('schema_version', SCHEMA_VERSION)}` | **Snapshot**: `{res.get('snapshot_relpath', 'N/A')}` | **SHA-256**: {sha_s} | **Gate**: `PROHIBIDO PROMOVER < 168h` (`uptime_h={up_h:.2f}h`)",
        "",
        "## 1. Veredicto Ejecutivo Frio (`Stage-1 ~17h`, Prohibido Promover `< 168h`)",
        f"- **Veredicto Global**: `{verd.get('code', 'UNDETERMINED')}` | **Incondicional**: `{verd.get('unconditional_verdict', 'N/A')}` | **Condicional (6 Reglas)**: `{verd.get('conditional_verdict', 'N/A')}` | **Prereg Pass**: `{verd.get('prereg_candidates', [])}`.",
        f"- **Racional**: {verd.get('rationale', 'Stage-1 < 168h diagnostic only.')}",
        f"- **Contraste SCAR-LOCK F-07**: {verd.get('scar_lock_f07_contrast', 'SCAR-LOCK F-07 contraste no disponible.')}",
        "",
        "| Metrica Forense | Valor | Metrica Anti-Inflacion / BG-01 | Valor |",
        "|---|---|---|---|",
        f"| `run_id` / `pulse_seq` | `{meta.get('run_id', 'N/A')}` / `{_i(meta.get('pulse_seq'))}` | `N` raw TP (todos tiers, 16 arms) | `{_i(sc.get('raw_tp_all_tiers'))}` |",
        f"| `uptime_h` / `events` | `{_f(up_h, 2)}h` / `{_i(meta.get('events_processed'))}` | `N` raw BG-01 (16 arms `Tier100`) | `{_i(sc.get('raw_bg01_16arms'))}` |",
        f"| `drift_e8` (global / trades!=0) | `{_i(meta.get('global_max_abs_drift_e8'))}` / `{_i(meta.get('trades_drift_nonzero'))}` | `N` 3-fam canon (suma / dedup) | `{_i(sc.get('canonical_3fam_sum'))}` / `{_i(sc.get('canonical_3fam_dedup'))}` |",
        f"| `join_rate_pct` (`BG-01`) | `{_f(ja.get('join_rate_pct'), 2)}%` (`{_i(ja.get('matched_bg01'))}/{_i(ja.get('total_t100_tp'))}`, fb=`{_i(ja.get('fallback_matched'))}`, orph=`{_i(ja.get('orphan_bg01'))}`) | `N` `DEDUP_PHYSICAL` (exact / 1s) | `{_i(sc.get('dedup_physical_exact'))}` / `{_i(sc.get('dedup_physical_1s'))}` |",
        f"| `truncated_tail` / `corrupt_mid` | `{_i(meta.get('total_truncated_tail_lines'))}` / `{corrupt_n}` (`eof_trunc={_i(ja.get('eof_truncated_bg01'))}`) | `inflation_ratio` (16-arm / dedup) | `{_f(sc.get('inflation_ratio_16arms_vs_dedup'), 3)}x` |",
        f"| `BV-01 L5 coverage` | `{_f(m1.get('coverage_pct'), 2)}%` (`{_i(m1.get('l5_positive'))}/{_i(m1.get('total_rows'))}`, `{_i(m1.get('symbols_count'))}` syms) | `med stop10_spread` / `open_pos` | `{_f(meta.get('global_median_stop10_spread_bps'), 2)} bps` / `{_i(meta.get('total_open_positions'))}` |",
        "",
        "### 1.1 Consistencia Cruzada `ALL_16_ARMS_AUDIT`",
        "| Arm | Fam | Tot | TP_All | TP_T100 | BG01 | Join% | NetBps | TpBps | Clmp16% | R1020 +b/-a/TO% | dR1020pp | dTpBps |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|",
    ]
    arms = _d(res.get("all_16_arms_audit"))
    for an in sorted(arms, key=lambda k: (0 if k in CANONICAL_ARMS else 1, str(_d(arms[k]).get("family", "")), k)):
        a = _d(arms[an])
        rs = f"{_f(a.get('r1020_plus_b_pct'), 1)}/{_f(a.get('r1020_minus_a_pct'), 1)}/{_f(a.get('r1020_timeout_pct'), 1)}"
        lines.append(f"| `{an}` | `{a.get('family', '?')}` | {_i(a.get('total_trades'))} | {_i(a.get('tp_all_tiers'))} | {_i(a.get('tp_tier100'))} | {_i(a.get('bg01_matched'))} | {_pct(a.get('join_rate_pct'), 1)} | {_f(a.get('mean_net_bps'), 2, True)} | {_f(a.get('mean_tp_target_bps'), 2)} | {_pct(a.get('clamped16_pct'), 1)} | `{rs}` | {_f(a.get('delta_r1020_plus_b_vs_canon_pp'), 2, True)} | {_f(a.get('delta_tp_target_vs_canon_bps'), 3, True)} |")
    return lines + [""]


def _sec2_rust(res: dict[str, Any]) -> list[str]:
    fmap = res.get("rust_formula_map") or list(RUST_FORMULA_MAP)
    lines = [
        "## 2. Auditoria Exacta de Codigo Rust (`formula -> file:line`)",
        "",
        "- **`TakeProfitSv`, Tick/Post-Only, VIP-0 Fees & Clip Sizing**:",
        "$$\\text{tp\\_bps}=\\operatorname{clamp}(0.60\\,\\sigma_{60\\text{s}},\\ 10,\\ 16),\\quad r=\\operatorname{round}\\!\\left(P_{\\text{ent}}(1+s\\cdot\\tfrac{\\text{tp\\_bps}}{10^4})\\right)\\xrightarrow{\\pm\\text{fund},\\ \\text{quantize},\\ \\text{post-only}} P_{\\text{tp}}$$",
        f"$$\\text{{Maker}}={MAKER_FEE_BPS:.1f}\\,\\text{{bps}},\\ \\text{{Taker}}={TAKER_FEE_BPS:.1f}\\,\\text{{bps}}\\ (\\Delta_{{\\text{{taker}}}}=+{INCR_TAKER_FEE_BPS:.1f}\\,\\text{{bps}}),\\ \\text{{clip}}=\\tfrac{{21}}{{64}}W_{{\\text{{op}}}}={CLIP_FRACTION:.6f}\\,W_{{\\text{{op}}}},\\ \\text{{lev}}=5\\times$$",
        "- **`BG-01..BG-06` BBO Ejecutable & Sensores Causales** (`exec_px = bid` Long / `ask` Short, $s\\in\\{+1,-1\\}$):",
        "$$d_{\\text{tp}}=s\\frac{\\text{exec\\_px}-P_{\\text{exit}}}{P_{\\text{exit}}}10^4,\\quad d_{\\text{ent}}=s\\frac{\\text{exec\\_px}-P_{\\text{ent}}}{P_{\\text{ent}}}10^4,\\quad \\text{TFI}_{10\\text{s}}=\\operatorname{clamp}_{[-1,1]}\\!\\left(\\frac{V_b-V_s}{V_b+V_s}\\right)$$",
        "$$\\sigma_{15\\text{m}}=10^4\\sqrt{\\sum_{k=1}^{15}\\!\\left(\\ln\\tfrac{P_k}{P_{k-1}}\\right)^{\\!2}},\\quad \\text{ER}_{5\\text{m}}=\\frac{|P_t-P_{t-5}|}{\\sum_{j=1}^5|P_{t-5+j}-P_{t-6+j}|},\\quad \\text{stop10\\_spread}=\\frac{2\\cdot 10^4(A-B)}{A+B}\\Big|_{d_{\\text{tp}}\\le -10}$$",
        "- **Friccion `E0/E1/E2` y `BG-06`**: `exit_opp_l5_e8` (`ask` Long / `bid` Short), `stop10_hit_same_l5_e8` (`bid` Long / `ask` Short), `exit_queue_wait_ms` (solo Maker TP FIFO). `E0`: slip `0` + `+3.5` Taker en stop/TO; `E1`: `+0.5*spread` Taker slip ($p^*_{E1}=((1-p_{\\text{TO}})L_{\\text{eff}}-p_{\\text{TO}}V_{\\text{TO}})/(W+L_{\\text{eff}})$); `E2`: `+1.0*spread + 1.5` bps stress slip.",
        "",
        "| Componente | Formula Exacta | Referencia Rust (`file:line`) |",
        "|---|---|---|",
    ]
    for it in fmap:
        row = _d(it)
        lines.append(f"| **{row.get('component', '')}** | `{row.get('formula', '')}` | `{row.get('rust_ref', '')}` |")
    return lines + [""]


def _sec3_unconditional(res: dict[str, Any]) -> list[str]:
    mod_a, mod_d = _d(res.get("mod_a")), _d(res.get("mod_d"))
    tpd = _d(mod_a.get("tp_distribution"))
    by_fam, by_tier = _d(tpd.get("by_family")), _d(tpd.get("by_tier"))
    lines = [
        "## 3. Distribucion Real de `TakeProfitSv` & Analisis Incondicional Matriz A/B (`E0/E1/E2`)",
        "",
        "### 3.1 Distribucion `TakeProfitSv` / `BG-03` por Familia y Tier",
        "| Grupo | n | TP p10 | TP p50 | TP p90 | TP Mean | Clamp16% | Overshoot | Hold p50(s) | Sub1s% | ExitQ p50(ms) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for fk in [k for k in _FAM_ORDER if k in by_fam] + [k for k in sorted(by_fam) if k not in _FAM_ORDER]:
        r, tp = _d(by_fam[fk]), _d(_d(by_fam[fk]).get("tp_target_bps"))
        lines.append(f"| `{fk}` | {_i(r.get('n'))} | {_f(tp.get('p10'))} | {_f(tp.get('p50'))} | {_f(tp.get('p90'))} | {_f(tp.get('mean'))} | {_pct(_g(r, 'bg03_causes.clamped_16_pct', 'clamped_16_pct'), 1)} | {_f(_g(r, 'exit_overshoot_bps.mean'), 2, True)} | {_f(_g(r, 'hold_secs.p50'), 1)} | {_pct(r.get('sub1s_pct'), 1)} | {_f(_g(r, 'exit_queue_wait_ms.p50'), 0)} |")
    for tk in TIERS:
        if tk in by_tier:
            r = _d(by_tier[tk])
            lines.append(f"| `{tk}` | {_i(r.get('n'))} | - | `{_f(r.get('p50_net_bps'))}n` | - | {_f(r.get('mean_tp_target_bps'))} | {_pct(r.get('clamped_16_pct'), 1)} | `{_f(r.get('mean_net_bps'), 2, True)}n` | {_f(r.get('p50_hold_secs'), 1)} | {_pct(r.get('sub1s_pct'), 1)} | {_f(r.get('p50_exit_queue_wait_ms'), 0)} |")
    lines += [
        "_Nota Tiers_: sufijo `n` denota `p50_net_bps` y `mean_net_bps` reales por tier.",
        "",
        "### 3.2 Matriz A (`tp_p4/p8/p12`) & Matriz B (`run_5_15..10_20`) Incondicional (`E0/E1/E2`)",
        "| Vista | Mec | n | p_up | p_fail | p_TO | p*(E1) | E0(bps) | E1(bps) | E2(bps) | dUSD(T100) | 95% Boot CI(E1) | t_NW |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|",
    ]
    views = _d(mod_a.get("unconditional_views"))
    unc_i, fam_i = _d(mod_d.get("unconditional_inference")), _d(mod_d.get("family_inference"))
    for vn in _VIEWS:
        vo = _d(views.get(vn))
        vs = vn.replace("DEDUP_PHYSICAL", "DEDUP").replace("_CycleV2", "").replace("_FortressV3", "F3").replace("_Heavy", "H")
        for mat_k, mechs in (("matrix_a", _MAT_A), ("matrix_b", _MAT_B)):
            for mk in mechs:
                c = _d(_d(vo.get(mat_k)).get(mk))
                mods = _d(c.get("models"))
                m0, m1, m2 = _d(mods.get("E0")), _d(mods.get("E1")), _d(mods.get("E2"))
                inf = _d(unc_i.get(mk)) if vn == "DEDUP_PHYSICAL" else _d(_d(fam_i.get(vn)).get(mk))
                lines.append(f"| `{vs}` | `{mk}` | {_i(c.get('n'))} | {_pct(c.get('p_up'), 1, True)} | {_pct(c.get('p_fail'), 1, True)} | {_pct(c.get('p_to'), 1, True)} | {_pct(m1.get('p_star_total'), 1, True)} | {_f(m0.get('delta_ev_bps'), 2, True)} | {_f(m1.get('delta_ev_bps'), 2, True)} | {_f(m2.get('delta_ev_bps'), 2, True)} | {_f(m1.get('delta_usd_t100'), 2, True)} | `{_ci(inf)}` | {_f(_g(inf, 'nw_e1.t_stat'), 2, True)} |")
    dedup_v, d1s = _d(views.get("DEDUP_PHYSICAL")), _d(views.get("DEDUP_PHYSICAL_1S"))
    lines += ["", "### 3.3 Sensibilidad Timeout (`DEDUP_PHYSICAL`, `Delta_EV E1` bps)", "| Mecanismo | Measured E1 | Pessimistic E1 | Neutral E1 | Optimistic E1 | `DEDUP_1S` E1 |", "|---|---:|---:|---:|---:|---:|"]
    for mat_k, mechs in (("matrix_a", _MAT_A), ("matrix_b", _MAT_B)):
        for mk in mechs:
            ts = _d(_g(dedup_v, f"{mat_k}.{mk}.timeout_sensitivity"))
            lines.append(f"| `{mk}` | {_f(ts.get('measured_e1'), 2, True)} | {_f(ts.get('pessimistic_e1'), 2, True)} | {_f(ts.get('neutral_e1'), 2, True)} | {_f(ts.get('optimistic_e1'), 2, True)} | {_f(_g(d1s, f'{mat_k}.{mk}.models.E1.delta_ev_bps'), 2, True)} |")
    return lines + [""]


def _sec4_conditional(res: dict[str, Any]) -> list[str]:
    mod_b, mod_d = _d(res.get("mod_b")), _d(res.get("mod_d"))
    sa, td = _d(mod_b.get("sign_alignment_audit")), _d(mod_b.get("trade_dynamics_regimes"))
    sl, ss = _d(sa.get("Long")), _d(sa.get("Short"))
    h_s = ", ".join(f"`{b.get('bucket')}`(n={_i(b.get('n'))}, E1={_f(_g(b,'by_cell.run_10_20.e1_bps'),1,True)})" for b in (td.get("hold_secs") or ()))
    m_s = ", ".join(f"`{b.get('bucket')}`(n={_i(b.get('n'))}, E1={_f(_g(b,'by_cell.run_10_20.e1_bps'),1,True)})" for b in (td.get("mae_bps") or ()))
    lines = [
        "## 4. Analisis Condicional (`BG-05/02/03/06`, `BV-03`) & Evaluacion de las 6 Reglas Pre-Especificadas",
        f"- **Sign-Alignment (Long vs Short)**: Long `n={_i(sl.get('n'))}` (`raw_tfi={_f(sl.get('mean_raw_exit_tfi_10s'),3,True)}`, `corr_raw/signed_mo60={_f(sl.get('corr_raw_tfi_mo60'),3,True)}/{_f(sl.get('corr_signed_tfi_mo60'),3,True)}`); Short `n={_i(ss.get('n'))}` (`raw/signed_tfi={_f(ss.get('mean_raw_exit_tfi_10s'),3,True)}/{_f(ss.get('mean_signed_exit_tfi_10s'),3,True)}`, `corr_raw/signed_mo60={_f(ss.get('corr_raw_tfi_mo60'),3,True)}/{_f(ss.get('corr_signed_tfi_mo60'),3,True)}`).",
        f"- **Dinamica de Trade (`run_10_20 E1`)**: Hold [{h_s or '-'}]; MAE [{m_s or '-'}].",
        "",
        "### 4.1 Top 12 Features Causales (`run_10_20` & `tp_p8`, Cuantil Top vs Bottom `E1`)",
        "| Feature | Sensor | AUC(R1020) | RB(R1020) | AUC(TP8) | RB(TP8) | TopQ(R1020) | BotQ(R1020) | Top-Bot |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for u in (mod_b.get("univariate_features") or ())[:12]:
        r = _d(u)
        a10, a8 = _d(_g(r, "auc_by_cell.run_10_20")), _d(_g(r, "auc_by_cell.tp_p8"))
        qs = r.get("quantiles_run_10_20") if isinstance(r.get("quantiles_run_10_20"), list) else []
        qb, qt = (_num(_d(qs[0]).get("delta_ev_e1_bps")), _num(_d(qs[-1]).get("delta_ev_e1_bps"))) if qs else (None, None)
        sp = (qt - qb) if (qt is not None and qb is not None) else None
        lines.append(f"| `{r.get('feature', '')}` | `{r.get('sensor_group', '')}` | {_f(a10.get('auc'), 3)} | {_f(a10.get('rank_biserial'), 3, True)} | {_f(a8.get('auc'), 3)} | {_f(a8.get('rank_biserial'), 3, True)} | {_f(qt, 2, True)} | {_f(qb, 2, True)} | {_f(sp, 2, True)} |")
    lines += [
        "",
        "### 4.2 Evaluacion de las 6 Reglas Pre-Especificadas (`run_10_20` y `tp_p8`)",
        "| Rule | Tgt | Cov% | n | E0 | E1 | E2 | H1/H2(E1) | LOSOmin | ExEDEN | ExSTRK | ExSub1s | t_NW | p_plcb | p_Holm | Gate |",
        "|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    ci_root = _d(mod_d.get("conditional_rules_inference"))
    for robj in (mod_b.get("candidate_rules") or ()):
        r, rid = _d(robj), str(_d(robj).get("rule_id", ""))
        for tgt in ("run_10_20", "tp_p8"):
            bc, inf = _d(_g(r, f"by_cell.{tgt}")), _d(_g(ci_root, f"{tgt}.{rid}"))
            gate = "PASS" if inf.get("passes_stage1_prereg") is True else "FAIL"
            lines.append(f"| `{rid}` | `{tgt}` | {_pct(r.get('coverage_pct'), 1)} | {_i(bc.get('n', r.get('n_triggered')))} | {_f(bc.get('e0_bps'), 2, True)} | {_f(bc.get('e1_bps'), 2, True)} | {_f(bc.get('e2_bps'), 2, True)} | `{_f(bc.get('h1_e1_bps'), 1, True)}/{_f(bc.get('h2_e1_bps'), 1, True)}` | {_f(bc.get('loso_min_e1_bps'), 2, True)} | {_f(bc.get('ex_eden_e1_bps'), 2, True)} | {_f(bc.get('ex_strk_e1_bps'), 2, True)} | {_f(bc.get('ex_sub1s_e1_bps'), 2, True)} | {_f(_g(inf, 'nw.t_stat'), 2, True)} | {_f(_g(inf, 'placebo_1000x.p_placebo_ge'), 4)} | {_f(inf.get('p_holm_placebo'), 4)} | `{gate}` |")
    return lines + [""]


def _sec5_friction_tails_loso(res: dict[str, Any]) -> list[str]:
    mc = _d(res.get("mod_c"))
    l5, zmb = _d(mc.get("l5_tier_audit")), _d(_g(mc, "zombie_tail_f07_audit.dedup_physical"))
    s10_bt, opp_bt = _d(_g(l5, "stop10_same_l5.by_tier")), _d(_g(l5, "exit_opp_l5.by_tier"))
    h43, syms, utc = _d(mc.get("h43_09_sub1s_ablation")), _d(mc.get("symbol_loso_decomposition")), _d(mc.get("utc_hour_decomposition"))
    lines = [
        "## 5. Auditoria de Liquidez L5 (`BG-06`) Multi-Tier (`$100..$2000`), Cola Zombi (`F-07`), `H43-09` (`< 1s`) & Simbolo/UTC",
        "",
        "### 5.1 Liquidez L5 Multi-Tier (`stop10_same_l5` & `exit_opp_l5`)",
        f"- `stop10_same_l5`: `n={_i(_g(l5,'stop10_same_l5.n_stop10'))}` (`{_pct(_g(l5,'stop10_same_l5.pct_of_dedup'),1)}` dedup), L5 `p50=${_f(_g(l5,'stop10_same_l5.distribution_usd.p50'),0)}`, `min=${_f(_g(l5,'stop10_same_l5.distribution_usd.min'),0)}`; `exit_opp_l5`: `n={_i(_g(l5,'exit_opp_l5.n_eval'))}`, L5 `p50=${_f(_g(l5,'exit_opp_l5.distribution_usd.p50'),0)}`, `min=${_f(_g(l5,'exit_opp_l5.distribution_usd.min'),0)}`.",
        "| Tier | Clip(`$`) | Stop10 >20% | Stop10 >100% | Stop10 Max% | OppL5 >20% | OppL5 >100% | OppL5 Max% |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for t in TIERS:
        a, b = _d(s10_bt.get(t)), _d(opp_bt.get(t))
        lines.append(f"| `{t}` | {_f(a.get('clip_usd', TIER_CLIP_USD[t]), 2)} | {_pct(a.get('gt_20pct_l5_pct'), 2)} | {_pct(a.get('gt_100pct_l5_pct'), 2)} | {_pct(a.get('max_clip_to_l5_pct'), 1)} | {_pct(b.get('gt_20pct_l5_pct'), 2)} | {_pct(b.get('gt_100pct_l5_pct'), 2)} | {_pct(b.get('max_clip_to_l5_pct'), 1)} |")
    he, mae, tor = _d(zmb.get("matrix_a_revert_to_entry_pct")), _d(zmb.get("post_mae_60s_dist")), _d(zmb.get("timeout_mo60_risk"))
    hd = _d(h43.get("DEDUP_PHYSICAL"))
    hc_r, hc_t = _d(_g(hd, "cells.run_10_20")), _d(_g(hd, "cells.tp_p8"))
    n_all, n_sub = int(_num(hd.get("n_all")) or 0), int(_num(hd.get("n_sub1s")) or 0)
    lines += [
        "",
        "### 5.2 Cola Zombi (`F-07`) vs `TP_0` Garantizado, `H43-09` (`< 1s`) y Simbolos Toxicos",
        f"- **Cola Zombi (`F-07`)**: `TP_0` garantizado=`{_f(zmb.get('mean_guaranteed_tp0_net_bps'),2,True)} bps`; `hit_entry%` (`tp_p4/p8/p12`)=`{_pct(he.get('tp_p4'),1)}`/`{_pct(he.get('tp_p8'),1)}`/`{_pct(he.get('tp_p12'),1)}`; `post_mae_60s` (`p50/p10/p05/min`)=`{_f(mae.get('p50'),1)}`/`{_f(mae.get('p10'),1)}`/`{_f(mae.get('p05'),1)}`/`{_f(mae.get('min'),1)} bps` (`<= -20/-50/-100 bps`: `{_pct(zmb.get('pct_mae_le_m20'),1)}` / `{_pct(zmb.get('pct_mae_le_m50'),1)}` / `{_pct(zmb.get('pct_mae_le_m100'),1)}`); Timeout (`n={_i(tor.get('n_to'))}`) negativo tras `E1` Taker=`{_pct(tor.get('pct_negative_after_e1_taker'),1)}` (bruto `{_pct(tor.get('pct_negative_gross'),1)}`).",
        "| Ablacion / Cohorte | n | R1020 E1(bps) | TP_p8 E1(bps) | Detalle |",
        "|---|---:|---:|---:|---|",
        f"| `H43-09 ALL (DEDUP)` | {n_all} | {_f(hc_r.get('all_e1_bps'), 2, True)} | {_f(hc_t.get('all_e1_bps'), 2, True)} | `sub1s={n_sub} ({_pct(hd.get('sub1s_pct'),1)})` |",
        f"| `H43-09 EX_SUB1S` | {n_all - n_sub} | {_f(hc_r.get('ex_sub1s_e1_bps'), 2, True)} | {_f(hc_t.get('ex_sub1s_e1_bps'), 2, True)} | `delta={_f(hc_r.get('delta_ex_vs_all_bps'),2,True)}/{_f(hc_t.get('delta_ex_vs_all_bps'),2,True)} bps` |",
    ]
    tx = _d(syms.get("toxic_exclusions"))
    for lbl, tk in (("Ex-EDEN", "EX_EDENUSDT"), ("Ex-STRK", "EX_STRKUSDT"), ("Ex-1000PEPE", "EX_1000PEPEUSDT"), ("Ex-Toxic3", "EX_TOXIC3")):
        o = _d(tx.get(tk))
        lines.append(f"| `{lbl}` | {_i(o.get('n'))} | {_f(o.get('r1020_e1_bps'), 2, True)} | {_f(o.get('tp_p8_e1_bps'), 2, True)} | `r1020+b={_pct(o.get('r1020_plus_b_pct'),1)}, tp12={_f(o.get('tp_p12_e1_bps'),2,True)}` |")
    lines += [
        "",
        "### 5.3 Top 12 Simbolos (LOSO) & Concentracion UTC",
        "| Symbol | n | Share% | NetBps | Clamp16% | R1020 +b% | R1020 E1 | TP8 E1 | LOSO R1020 | LOSO TP8 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in (syms.get("by_symbol") or ())[:12]:
        sr = _d(s)
        lines.append(f"| `{sr.get('symbol', '')}` | {_i(sr.get('n'))} | {_pct(sr.get('share_pct'), 1)} | {_f(sr.get('mean_net_bps'), 2, True)} | {_pct(sr.get('clamped16_pct'), 1)} | {_pct(sr.get('r1020_plus_b_pct'), 1)} | {_f(sr.get('r1020_e1_bps'), 2, True)} | {_f(sr.get('tp_p8_e1_bps'), 2, True)} | {_f(sr.get('loso_r1020_e1_bps'), 2, True)} | {_f(sr.get('loso_tp_p8_e1_bps'), 2, True)} |")
    by_h = utc.get("by_hour") if isinstance(utc.get("by_hour"), list) else []
    uc = _d(utc.get("concentration"))
    hhi = sum(((_num(_d(h).get("share_pct")) or 0.0) / 100.0) ** 2 for h in by_h)
    best_h = max(by_h, key=lambda h: (_num(_d(h).get("r1020_e1_bps")) or -1e9), default={}) if by_h else {}
    worst_h = min(by_h, key=lambda h: (_num(_d(h).get("r1020_e1_bps")) or 1e9), default={}) if by_h else {}
    lines.append(f"- **Concentracion UTC**: activas=`{_i(uc.get('active_hours'))}/24`, peak=`{_i(uc.get('max_hour_utc'))}:00 UTC` (`{_i(uc.get('max_hour_n'))}`, `{_pct(uc.get('max_hour_share_pct'),1)}`), top-3=`{_pct(uc.get('top3_hours_share_pct'),1)}`, `HHI={hhi:.4f}`, mejor/peor hora `R1020 E1`=`{_i(best_h.get('utc_hour'),'-')}h` (`{_f(best_h.get('r1020_e1_bps'),2,True)}`) / `{_i(worst_h.get('utc_hour'),'-')}h` (`{_f(worst_h.get('r1020_e1_bps'),2,True)}`).")
    return lines + [""]


def _sec6_power(res: dict[str, Any]) -> list[str]:
    pa = _d(_d(res.get("mod_d")).get("power_analysis"))
    fam_pa = _d(pa.get("by_family_run_10_20_e1"))
    rows_spec = [
        ("DEDUP_PHYSICAL (run_10_20)", _d(pa.get("dedup_run_10_20_e1"))),
        ("DEDUP_PHYSICAL (tp_p8)", _d(pa.get("dedup_tp_p8_e1"))),
        *((f"{arm} (run_10_20)", _d(fam_pa.get(arm))) for arm in CANONICAL_ARMS),
    ]
    lines = [
        "## 6. Potencia Estadistica (`N_min` y Horas `V4.3-J`) & Hoja de Ruta Examen Ciego (`>= 168h`)",
        "",
        "| Vista (`alpha=0.01`, `power=80%`) | n | Tr/h | Std(bps) | `N_min` (+1/+2/+3 bps) | Horas (+1/+2/+3 bps) | `MDE_17h` | `MDE_168h` |",
        "|---|---:|---:|---:|---|---|---:|---:|",
    ]
    for lbl, p in rows_spec:
        bd = _d(p.get("by_delta_bps"))
        ns = "/".join(_i(_g(bd, f"{k}.n_min"), "-") for k in ("1", "2", "3"))
        hs = "/".join(_f(_g(bd, f"{k}.est_hours"), 0) for k in ("1", "2", "3"))
        lines.append(f"| `{lbl}` | {_i(p.get('current_n'))} | {_f(p.get('rate_per_h'), 1)} | {_f(p.get('std_bps'), 2)} | `{ns}` | `{hs}h` | {_f(p.get('mde_current_bps'), 2)} | {_f(p.get('mde_168h_bps'), 2)} |")
    return lines + [
        "",
        "### 6.1 Comando CLI Verbatim Examen Ciego (`>= 168h`) y Gates Pre-Registrados",
        "```bash",
        "python scripts/research/lab_v44_win_ceilings_runner.py \\",
        "  --vault-dir data_local/audit_v43j_win_ceilings_168h/vault_v4_168h \\",
        "  --out-json data_local/audit_v43j_win_ceilings_168h/lab_v44_win_ceilings_168h_results.json \\",
        "  --out-md DOCS/LAB_V44_R1_WIN_CEILINGS_168H_BLIND_REPORT.md \\",
        "  --stage-label STAGE2_BLIND_OOS_168H",
        "```",
        "- **Gates Pre-Registrados (`>= 168h`)**: (1) Ventana continua `>= 168.0h`, `drift_e8 = 0`, `corrupt_mid = 0`, `join_rate >= 99%`; (2) `0` re-tuning sobre el snapshot ciego (mismas 6 reglas congeladas); (3) `Delta_EV E1 > 0` y `E2 >= 0` en `DEDUP_PHYSICAL` con `95% Block Boot CI > 0`, `p_Holm <= 0.01` y `p_placebo(1000x) <= 0.01`; (4) `H1 > 0 && H2 > 0`, `LOSO_min > 0`, `Ex-EDEN > 0`, `Ex-STRK > 0`, `Ex-sub1s > 0`; (5) Friccion L5 (`% > 20% L5` acotada en tiers objetivo) y cola zombi (`F-07`) estrictamente controlada sin degradar tail MAE.",
        "",
    ]


def build_forensic_report_md(res: dict[str, Any], sha256_hex: str = "") -> str:
    """Build deterministic <=32 KiB forensic Markdown report for VORTEX-ALFA-4.4 R1."""
    parts = _sec1_verdict(res, sha256_hex) + _sec2_rust(res) + _sec3_unconditional(res) + _sec4_conditional(res) + _sec5_friction_tails_loso(res) + _sec6_power(res)
    md = "\n".join(parts).replace("\r\n", "\n").rstrip("\n") + "\n"
    if len(md.encode("utf-8")) > MAX_REPORT_BYTES:
        raise ValueError(f"Forensic Markdown report exceeds 32 KiB limit: {len(md.encode('utf-8'))} B")
    return md
