"""Deterministic JSON assembly, Markdown forensic report, and console output."""

from __future__ import annotations

from datetime import datetime, timezone
import math
import sys
from typing import Any

from . import (
    DEEP_L5_USD, EXTRA_6, FAMOUS_HEAVY_15, G8_MAX_ABS_RET_24H_PCT, G8_SIGMA_HIGH_MULT,
    G8_SIGMA_LOW_MULT, KLINE_LIMIT_1H, K_BUDGET_SPENT, L5_DEFAULT_INTERVAL_S,
    L5_DEFAULT_ROUNDS, M3_11, MAX_ABS_FUNDING_BPS, MAX_NOTIONAL_AND_STEP_USD,
    MAX_SPREAD_BIN_FLOOR_BPS, MAX_SPREAD_BIN_HARD_CAP_BPS, MAX_SPREAD_BYB_BPS,
    MAX_TICK_BPS, MAX_TRACKED_SYMS, MIN_BIN_VOL24H_USDT, MIN_BYB_VOL24H_USDT,
    MIN_FUNDING_INTERVAL_HOURS, MIN_MED_L5_USD, MIN_TICK_BPS, M_CUM_RESEARCH,
    SPREAD_BIN_TICK_MULT, STRICT_MAJOR_TICK_BPS, T2000_CLIP_USD,
)
from .gates_math import (
    MIN_BIN_VOL24H_SOFT_USDT, MIN_BYB_VOL24H_SOFT_USDT, VALID_SCAN_MODES,
)

sys.dont_write_bytecode = True
M_CUM_RESEARCH_M5 = 421
MD_MAX_BYTES_M5 = 24_576


def _fmt_usd(val: float | None) -> str:
    if val is None:
        return "N/A"
    if abs(val) >= 1_000_000_000.0:
        return f"${val / 1_000_000_000.0:.2f}B"
    if abs(val) >= 1_000_000.0:
        return f"${val / 1_000_000.0:.1f}M"
    return f"${val:,.0f}"


def _fmt_num(val: float | None, dec: int = 2) -> str:
    return f"{val:.{dec}f}" if val is not None else "N/A"


def _pf(val: bool | None) -> str:
    return "PASS" if val is True else ("FAIL" if val is False else "-")


def _tick_step(r: dict[str, Any]) -> tuple[str, str]:
    return (
        f"{_fmt_num(r.get('tick_bps_byb'), 2)}/{_fmt_num(r.get('tick_bps_bin'), 2)}",
        f"{_fmt_num(r.get('qty_step_usd_byb'), 2)}/{_fmt_num(r.get('qty_step_usd_bin'), 2)}",
    )


def _l5_gk_corr(r: dict[str, Any]) -> str:
    return (
        f"{_fmt_usd(r.get('med_min_l5_usd'))}|{_fmt_num(r.get('l5_to_t2000_clip'), 1)}x|"
        f"{_fmt_num(r.get('gk_sigma_1h_med_bps'), 2)}|{_fmt_num(r.get('max_abs_ret_24h_7d_pct'), 2)}%|"
        f"{_fmt_num(r.get('mean_corr_with_m3_11'), 3)}"
    )


def ortho_score(row: dict[str, Any]) -> float:
    """Composite Ranking B score: log(med_min_l5_usd) * (1 - mean_corr_with_m3_11)."""
    l5 = float(row.get("med_min_l5_usd") or 0.0)
    corr = float(row.get("mean_corr_with_m3_11") or 0.0)
    return math.log(l5) * (1.0 - corr) if l5 > 1.0 else 0.0


def build_report_payload(
    *, source: str, counts: dict[str, int], eval_map: dict[str, dict[str, Any]],
    m3_11_med_sigma: float | None, ranked_deep: list[dict[str, Any]],
    ranked_ortho: list[dict[str, Any]], portfolios: dict[str, dict[str, Any]],
    verdict: str, l5_meta: dict[str, Any], api_stats: dict[str, int],
    mode: str = "legacy-dual", m5_selection: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble full JSON-serializable audit output."""
    if mode not in VALID_SCAN_MODES:
        raise ValueError(f"Unsupported scan mode {mode!r}; expected one of {VALID_SCAN_MODES}")
    neg_syms = ["PENDLEUSDT"] + list(EXTRA_6)
    near_miss_g3 = sorted(
        [
            dict(r) for r in eval_map.values()
            if r.get("g1_pass") and r.get("g2_pass") and r.get("g4_pass") and r.get("g5_pass")
            and r.get("g6_pass") is True and r.get("g7_pass") and r.get("g8_pass") is True and not r.get("g3_pass")
        ],
        key=lambda r: (-(r.get("med_min_l5_usd") or 0.0), r["symbol"]),
    )
    gates_spec: dict[str, Any] = {
        "g1_dual_trading": "Bybit LinearPerpetual Trading + Binance PERPETUAL TRADING, != BTCUSDT, non-stablecoin",
        "g2_vol24h_min_usd": {"binance": MIN_BIN_VOL24H_USDT, "bybit": MIN_BYB_VOL24H_USDT},
        "g3_max_notional_and_step_usd": MAX_NOTIONAL_AND_STEP_USD,
        "g4_spread_cap_bps": {"bybit_max": MAX_SPREAD_BYB_BPS, "binance_floor": MAX_SPREAD_BIN_FLOOR_BPS, "binance_hard_cap": MAX_SPREAD_BIN_HARD_CAP_BPS, "binance_tick_mult": SPREAD_BIN_TICK_MULT},
        "g5_tick_bps_range": [MIN_TICK_BPS, MAX_TICK_BPS],
        "g5_strict_major_2bp": STRICT_MAJOR_TICK_BPS,
        "g6_bybit_l5": {"min_med_min_l5_usd": MIN_MED_L5_USD, "deep_20k_flag_usd": DEEP_L5_USD, "t2000_clip_usd": T2000_CLIP_USD, "rounds_default": L5_DEFAULT_ROUNDS, "interval_s_default": L5_DEFAULT_INTERVAL_S},
        "g7_funding": {"max_abs_rate_bps": MAX_ABS_FUNDING_BPS, "min_interval_hours": MIN_FUNDING_INTERVAL_HOURS},
        "g8_heavy_profile": {"klines_1h_bars": KLINE_LIMIT_1H, "sigma_low_mult": G8_SIGMA_LOW_MULT, "sigma_high_mult": G8_SIGMA_HIGH_MULT, "max_abs_ret_24h_7d_pct": G8_MAX_ABS_RET_24H_PCT},
        "max_tracked_syms": MAX_TRACKED_SYMS,
    }
    if mode == "m5-heavy-bybit":
        gates_spec.update({
            "g2_vol24h_soft_min_usd": {"binance": MIN_BIN_VOL24H_SOFT_USDT, "bybit": MIN_BYB_VOL24H_SOFT_USDT},
            "g3_mode": "bybit_only",
            "g5_mode": "bybit_0.5_4.0_plus_binance_oracle_le_4.0",
        })

    band = [round(G8_SIGMA_LOW_MULT * m3_11_med_sigma, 4), round(G8_SIGMA_HIGH_MULT * m3_11_med_sigma, 4)] if m3_11_med_sigma is not None else None
    payload: dict[str, Any] = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "lab_id": "LAB_V43_M5_HEAVY_WEEKDAY_SCAN" if mode == "m5-heavy-bybit" else "LAB_V43_M4_HEAVY_SCAN",
        "source": source, "k_budget_spent": K_BUDGET_SPENT,
        "m_cum_research": M_CUM_RESEARCH_M5 if mode == "m5-heavy-bybit" else M_CUM_RESEARCH,
        "backtest_pnl_run": False, "verdict": verdict, "n_new_pass": len(ranked_deep),
        "gates_spec": gates_spec, "api_stats": api_stats, "l5_sampling_meta": l5_meta, "counts": counts,
        "m3_11_baseline": {
            "m3_11_med_gk_sigma_1h_bps": round(m3_11_med_sigma, 4) if m3_11_med_sigma is not None else None,
            "g8_sigma_band_bps": band, "rows": [eval_map[s] for s in M3_11 if s in eval_map],
        },
        "negative_controls": {"pendle_and_extra6": [eval_map[s] for s in neg_syms if s in eval_map]},
        "famous_heavy_15_autopsy": [eval_map[s] for s in FAMOUS_HEAVY_15 if s in eval_map],
        "near_miss_g3_only": near_miss_g3, "new_candidates_all_pass_deep": ranked_deep,
        "new_candidates_all_pass_ortho": ranked_ortho, "portfolio_comparisons": portfolios,
        "all_evaluated": {s: eval_map[s] for s in sorted(eval_map) if eval_map[s].get("g6_pass") is not None or eval_map[s].get("g8_pass") is not None},
    }
    if mode == "m5-heavy-bybit":
        payload["scan_mode"] = mode
        payload["m5_selection"] = m5_selection
    return payload


def _gate_table_md(rows: list[dict[str, Any]], *, include_rank: bool = False, compact: bool = False) -> list[str]:
    pad, end = ("", "|") if compact else (" ", " |")
    rk = f"Rank{pad}|{pad}" if include_rank else ""
    hdr = f"|{pad}{rk}Symbol{pad}|{pad}G1..G5/G7{pad}|{pad}G6(L5){pad}|{pad}G8{pad}|{pad}All8{pad}|{pad}Vol24h Byb{pad}|{pad}Tick(Byb/Bin){pad}|{pad}Step*Px(Byb/Bin){pad}|{pad}MinNot(Bin){pad}|{pad}Med Min L5{pad}|{pad}L5/Clip{pad}|{pad}GK1h(bps){pad}|{pad}Max24h%{pad}|{pad}Corr M3{pad}|{pad}Failed Gates{end}"
    rsep = f"---:{pad}|{pad}" if include_rank else ""
    sep = f"|{pad}{rsep}" + f"{pad}|{pad}".join(["---"] * 5 + ["---:"] * 9 + ["---"]) + end
    lines = [hdr, sep]
    for r in rows:
        tick_s, step_s = _tick_step(r)
        fails = ("," if compact else ", ").join(r.get("failed_gates") or []) or "-"
        pre = f"|{pad}{r.get('rank', '-')}{pad}" if include_rank else ""
        tail = _l5_gk_corr(r).replace("|", f"{pad}|{pad}")
        lines.append(
            f"{pre}|{pad}{r['symbol']}{pad}|{pad}{'PASS' if r.get('passed_fast_g1_g5_g7') else 'FAIL'}{pad}|{pad}"
            f"{_pf(r.get('g6_pass'))}{pad}|{pad}{_pf(r.get('g8_pass'))}{pad}|{pad}"
            f"{'PASS' if r.get('passed_all_8') else 'FAIL'}{pad}|{pad}{_fmt_usd(r.get('vol24h_byb'))}{pad}|{pad}"
            f"{tick_s}{pad}|{pad}{step_s}{pad}|{pad}{_fmt_usd(r.get('min_notional_bin'))}{pad}|{pad}{tail}{pad}|{pad}`{fails}`{end}"
        )
    return lines


def _geom_table_md(portfolios: dict[str, dict[str, Any]], *, compact: bool = False) -> list[str]:
    p, e = ("", "|") if compact else (" ", " |")
    lines = [
        f"|{p}Portfolio{p}|{p}N{p}|{p}Common 1h Bars{p}|{p}Mean Pairwise Rho{p}|{p}N_eff Pairwise{p}|{p}N_eff Eigen (Jacobi){p}|{p}WS Union (+BTC){p}|{p}Fits <=24{e}",
        f"|{p}---{p}|{p}---:{p}|{p}---:{p}|{p}---:{p}|{p}---:{p}|{p}---:{p}|{p}---:{p}|{p}:---:{e}",
    ]
    for name, pg in portfolios.items():
        lines.append(
            f"|{p}{name}{p}|{p}{pg['n_symbols']}{p}|{p}{pg['common_bars']}{p}|{p}{_fmt_num(pg['mean_pairwise_corr'], 4)}{p}|{p}"
            f"{_fmt_num(pg['n_eff_pairwise'], 4)}{p}|{p}{_fmt_num(pg['n_eff_eigen'], 4)}{p}|{p}"
            f"{pg['ws_union_with_btc']}{p}|{p}{'PASS' if pg['fits_max_tracked_syms_24'] else 'FAIL'}{e}"
        )
    return lines


def _m5_audit_md(m5_sel: dict[str, Any]) -> list[str]:
    lines = [
        "|Sym|Audit Role|G1|G2|G3_Byb|G4|G5|G6|G7|G8|All8|VolByb|TickByb|StepUsdByb|MinNotByb|MedL5|L5/Clip|GK1h|Max24h%|CorrM3|Failed|",
        "|---|---|---|---|---|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for sym, key, flag_k in [("AAVEUSDT", "aave_audit", "m5_core_pass"), ("DOTUSDT", "dot_audit", "in_m3_11_core")]:
        a = m5_sel.get(key) or {"symbol": sym}
        status = f"{'PASS' if a.get(flag_k) else 'FAIL'}({flag_k}={a.get(flag_k)})"
        gates = "|".join(_pf(a.get(k)) for k in ("g1_pass", "g2_pass", "g3_bybit_only_ok", "g4_pass", "g5_pass", "g6_pass", "g7_pass", "g8_pass"))
        fails = ",".join(a.get("failed_gates") or []) or "-"
        lines.append(
            f"|{a.get('symbol', sym)}|{status}|{gates}|{'PASS' if a.get('passed_all_8') else 'FAIL'}|"
            f"{_fmt_usd(a.get('vol24h_byb'))}|{_fmt_num(a.get('tick_bps_byb'), 2)}|{_fmt_num(a.get('qty_step_usd_byb'), 2)}|"
            f"{_fmt_usd(a.get('min_notional_byb'))}|{_l5_gk_corr(a)}|`{fails}`|"
        )
    return lines


def _m5_table_c_md(rows: list[dict[str, Any]]) -> list[str]:
    if not rows:
        return ["*(none)*"]
    hdr = "|Rank|Sym|Disp|VolByb|Tick(B/N)|Step*Px(B/N)|MinNotBin|MedL5|L5/Clip|GK1h|Max24h%|CorrM3|Ortho|Grazed/Fail|"
    sep = "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"
    return [hdr, sep, *(
        f"|{r.get('rank', '-')}|{r['symbol']}|{r.get('m5_disposition', '-')}|{_fmt_usd(r.get('vol24h_byb'))}|"
        f"{_tick_step(r)[0]}|{_tick_step(r)[1]}|{_fmt_usd(r.get('min_notional_bin'))}|{_l5_gk_corr(r)}|"
        f"{_fmt_num(r.get('ortho_score'), 4)}|{','.join(r.get('grazed_gates') or []) or '-'}|"
        for r in rows
    )]


def _m5_table_d_md(m5_rows: list[dict[str, Any]], obs_rows: list[dict[str, Any]]) -> list[str]:
    lines = ["|Sym|List|Role/Grazed|MedL5|L5/Clip|GK1h|Max24h%|Corr M3|Tick(B/N)|Step*Px(B/N)|", "|---|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for lst, rows in [("M5_HEAVY_FINAL", m5_rows), ("OBSERVE_ONLY", obs_rows)]:
        for r in rows:
            t_s, s_s = _tick_step(r)
            gz = ",".join(r.get("grazed_gates") or [])
            role = (f"{r.get('m5_role', '-')}" + (f"({gz})" if gz else "")) if lst == "M5_HEAVY_FINAL" else (gz or "-")
            lines.append(f"|{r['symbol']}|{lst}|{role}|{_l5_gk_corr(r)}|{t_s}|{s_s}|")
    return lines


def _m5_notes_lines(m5_sel: dict[str, Any]) -> list[str]:
    fam = m5_sel.get("famous_heavy_excluded_g6_g8") or []
    fam_s = "; ".join(f"{r['symbol']}({','.join(t for t in (r.get('failed_gates') or []) if t.startswith(('g6_', 'g8_')))})" for r in fam) or "none"
    nm = m5_sel.get("near_miss_g2_strict_only") or []
    nm_s = "; ".join(f"{r['symbol']}(VolByb={_fmt_usd(r.get('vol24h_byb'))},L5={_fmt_usd(r.get('med_min_l5_usd'))},Ortho={_fmt_num(r.get('ortho_score'), 3)})" for r in nm) or "none"
    return [f"- `FAMOUS_HEAVY_15` excluded by G6/G8 ({len(fam)}): {fam_s}", f"- `G2_SOFT_ONLY` near-misses ({len(nm)}): {nm_s}"]


def _render_m5(report: dict[str, Any], *, markdown: bool) -> str:
    c, m3 = report["counts"], report["m3_11_baseline"]
    band, m5 = m3.get("g8_sigma_band_bps") or [None, None], report.get("m5_selection") or {}
    neg_rows = sorted(report["negative_controls"]["pendle_and_extra6"], key=lambda r: (0 if r["symbol"] == "AAVEUSDT" else 1))
    cand_rows = list(m5.get("new_candidates_g6_g8_bybit") or [])
    m5_final, obs_final, union_24 = m5.get("m5_heavy_final") or [], m5.get("observe_only_final") or [], m5.get("rust_feeder_union_24") or []

    def _assemble(c_rows: list[dict[str, Any]], trunc_n: int = 0) -> str:
        funnel_md = [
            "|Metric|Count|Notes|", "|---|---:|---|",
            f"|Bybit / Binance / Dual|`{c['bybit_linear_perps']} / {c['binance_usdt_perps']} / {c['dual_venue_intersection']}`|Active USDT perps|",
            f"|G1 / G2 strict / G2 soft|`{c['passed_g1']}` / `{c['passed_g2']}` / `{c.get('passed_g2_soft', 0)}`|G2 soft: Bin>=$25M & Byb>=$10M|",
            f"|G3 (Bybit-only) / G4|`{c['passed_g3']}` / `{c['passed_g4']}`|Notional & Step*Px <= $5.50 Byb|",
            f"|G5 (Byb+BinOracle) / Fast|`{c['passed_g5']}` / `{c['passed_fast_g1_g5_g7']}`|Byb[0.5,4.0], Bin(0,4.0], +G7|",
            f"|G6 (L5) / G8 (168h)|`{c['passed_g6']}/{c['l5_g6_evaluated']}` / `{c['passed_g8']}/{c['klines_g8_evaluated']}`|M3 med={m3['m3_11_med_gk_sigma_1h_bps']}bps {band}|",
            f"|All 8 / New strict / G6+G8 pool|`{c['passed_all_8']}` / `{c['new_candidates_pass_count']}` / `{c.get('new_candidates_g6_g8_count', len(cand_rows))}`|M3={c['m3_11_passed_count']}, API_429={report['api_stats']['http_429_count']}|",
        ]
        geom_md = _geom_table_md(report["portfolio_comparisons"], compact=True)
        lists = [
            f"- `M5_HEAVY_FINAL` ({len(m5_final)}): `{','.join(m5_final) or 'none'}`",
            f"- `OBSERVE_ONLY` ({len(obs_final)}): `{','.join(obs_final) or 'none'}`",
            f"- `RUST_FEEDER_UNION_24` ({len(union_24)}): `{','.join(union_24)}`",
        ]
        c_note = [f"*[Truncated {trunc_n} lowest-priority Table (c) rows to fit <=24 KiB]*"] if trunc_n else []
        if markdown:
            return "\n".join([
                "# LAB_V43_M5_HEAVY_WEEKDAY_SCAN_REPORT", "",
                f"> **UTC**: `{report['generated_utc']}` | **Source**: `{report['source']}` | **K**: `{report['k_budget_spent']}` (`M_cum_research = {report['m_cum_research']}`) | **API_429**: `{report['api_stats']['http_429_count']}` | **Verdict**: **`{report['verdict']}`**",
                "", "## 1. Gate Funnel", "", *funnel_md,
                "", "## 2. AAVEUSDT & DOTUSDT Audit", "", *_m5_audit_md(m5),
                "", "## 3. Table (a): M3_11 Baseline (11 Pairs)", "", *_gate_table_md(m3["rows"], compact=True),
                "", "## 4. Table (b): AAVEUSDT & Negative Control (PENDLEUSDT + EXTRA_6)", "", *_gate_table_md(neg_rows, compact=True),
                "", "## 5. Table (c): Non-M4 Bybit G6 + G8 Candidates", "", *_m5_table_c_md(c_rows), *c_note, "", *_m5_notes_lines(m5),
                "", "## 6. Table (d): Closed Final Lists (M5_HEAVY_FINAL & OBSERVE_ONLY)", "", *_m5_table_d_md(m5.get("m5_heavy_rows") or [], m5.get("observe_only_rows") or []), "", *lists,
                "", "## 7. Portfolio Geometry", "", *geom_md, "",
            ])
        return "\n".join([
            f"=== LAB_V43_M5_HEAVY_WEEKDAY_SCAN ({report['generated_utc']}) | source={report['source']} ===",
            f"FUNNEL: byb={c['bybit_linear_perps']} bin={c['binance_usdt_perps']} dual={c['dual_venue_intersection']} "
            f"g1={c['passed_g1']} g2={c['passed_g2']} g2_soft={c.get('passed_g2_soft', 0)} g3(byb)={c['passed_g3']} g4={c['passed_g4']} "
            f"g5(byb+ora)={c['passed_g5']} fast={c['passed_fast_g1_g5_g7']} g6={c['passed_g6']}/{c['l5_g6_evaluated']} "
            f"g8={c['passed_g8']}/{c['klines_g8_evaluated']} all8={c['passed_all_8']} (m3={c['m3_11_passed_count']}, new={c['new_candidates_pass_count']}, g6g8={c.get('new_candidates_g6_g8_count', len(c_rows))})",
            f"M3_11_MED_GK={m3['m3_11_med_gk_sigma_1h_bps']} | BAND={band} | API_429={report['api_stats']['http_429_count']} | M_cum_research={report['m_cum_research']} | VERDICT={report['verdict']}",
            "", "--- AAVEUSDT & DOTUSDT AUDIT ---", *_m5_audit_md(m5),
            "", "--- TABLE (a): M3_11 ---", *_gate_table_md(m3["rows"], compact=True),
            "", "--- TABLE (b): AAVEUSDT & NEGATIVE CONTROL (PENDLE + EXTRA_6) ---", *_gate_table_md(neg_rows, compact=True),
            "", "--- TABLE (c): NON-M4 BYBIT G6 + G8 POOL ---", *_m5_table_c_md(c_rows), *_m5_notes_lines(m5),
            "", "--- TABLE (d): CLOSED FINAL LISTS ---", *_m5_table_d_md(m5.get("m5_heavy_rows") or [], m5.get("observe_only_rows") or []), *lists,
            "", "--- PORTFOLIO GEOMETRY ---", *geom_md,
        ])

    text = _assemble(cand_rows)
    if markdown:
        keep = len(cand_rows)
        while keep > 0 and len(text.encode("utf-8")) > MD_MAX_BYTES_M5:
            keep -= 1
            text = _assemble(cand_rows[:keep], len(cand_rows) - keep)
    return text


def render_markdown_report(report: dict[str, Any]) -> str:
    """Render forensic Markdown report for DOCS/."""
    if report.get("scan_mode") == "m5-heavy-bybit":
        return _render_m5(report, markdown=True)
    c, m3 = report["counts"], report["m3_11_baseline"]
    band = m3.get("g8_sigma_band_bps") or [None, None]
    none_msg = ["*No non-M3_11 candidates passed all 8 physical gates strictly.*"]
    lines: list[str] = [
        "# LAB_V43_M4_HEAVY_UNIVERSE_SCAN_REPORT", "",
        f"> **Generated (UTC)**: `{report['generated_utc']}` | **Source**: `{report['source']}` | "
        f"**Budget**: `K = {report['k_budget_spent']}` (`M_cum_research = {report['m_cum_research']}` untouched, `0` PnL backtest) | "
        f"**Verdict**: **`{report['verdict']}`** (`n_new_pass = {report['n_new_pass']}`)", "",
        "## 1. Gate Funnel & Sampling Telemetry", "", "| Metric | Count | Notes |", "|---|---:|---|",
        f"| Bybit Linear Perps / Binance USDT-M Perps | `{c['bybit_linear_perps']} / {c['binance_usdt_perps']}` | Dual-venue intersection: `{c['dual_venue_intersection']}` |",
        f"| Passed G1 (Dual Trading, != BTC, Non-Stable) | `{c['passed_g1']}` | Regex + stablecoin set |",
        f"| Passed G1..G2 (Vol24h Bin>=$50M & Byb>=$20M) | `{c['passed_g2']}` | Both venues liquid |",
        f"| Passed G1..G3 (Notional & Step*Px <= $5.50 both) | `{c['passed_g3']}` | Includes Binance `MIN_NOTIONAL` |",
        f"| Passed G1..G4 (Spread <= cap both venues) | `{c['passed_g4']}` | 1-tick aligned BBO cap |",
        f"| Passed G1..G5 (Tick [0.50, 4.00] bps both) | `{c['passed_g5']}` | `strict<=2bp` flagged separately |",
        f"| Passed G1..G5 + G7 (|Funding|<=10bp & Int>=4h) | `{c['passed_fast_g1_g5_g7']}` | Fast-filter survivors |",
        f"| Passed G6 (Bybit L5 Med >= $5,000, 5 rounds) | `{c['passed_g6']} / {c['l5_g6_evaluated']}` | Evaluated on G1..G5 + diagnostic block |",
        f"| Passed G8 (GK 1h in [0.45x, 1.50x] M3 & Max24h < 15%) | `{c['passed_g8']} / {c['klines_g8_evaluated']}` | M3_11 med GK = `{m3['m3_11_med_gk_sigma_1h_bps']}` bps, band `{band}` |",
        f"| **Passed All 8 Gates (G1..G8)** | **`{c['passed_all_8']}`** | **`M3_11` = `{c['m3_11_passed_count']}`, New candidates = `{c['new_candidates_pass_count']}`** |", "",
        f"- API telemetry: requests=`{report['api_stats']['requests']}`, retries=`{report['api_stats']['retries']}`, "
        f"http_429=`{report['api_stats']['http_429_count']}`, L5 wall=`{report['l5_sampling_meta']['total_wall_s']}s`.", "",
        "## 2. Positive Control (`M3_11` Baseline)", "", *_gate_table_md(m3["rows"]), "",
        "## 3. Negative Control (`PENDLEUSDT` + `EXTRA_6` Current M4 Additions)", "", *_gate_table_md(report["negative_controls"]["pendle_and_extra6"]), "",
        "## 4. Autopsy of 15 Famous Heavy Coins", "", *_gate_table_md(report["famous_heavy_15_autopsy"]), "",
        "## 5. New Candidates Passing 100% of G1..G8", "", "### 5.1 Ranking A (`HEAVY_DEEP` — `med_min_l5_usd` desc)", "",
        *(_gate_table_md(report["new_candidates_all_pass_deep"], include_rank=True) if report["new_candidates_all_pass_deep"] else none_msg), "",
        "### 5.2 Ranking B (`HEAVY_ORTHO` — `log(med_min_l5_usd) * (1 - corr_M3_11)` desc)", "",
        *(_gate_table_md(report["new_candidates_all_pass_ortho"], include_rank=True) if report["new_candidates_all_pass_ortho"] else none_msg), "",
        "## 6. Portfolio Geometry (`N_eff_eigen` via Pure-Stdlib Jacobi & WS `<= 24` Cap)", "",
        *_geom_table_md(report["portfolio_comparisons"], compact=False),
    ]
    if report.get("near_miss_g3_only"):
        lines.extend(["", "## 7. Diagnostic Near-Misses (Passed G1,G2,G4..G8; Failed Only G3)", "", *_gate_table_md(report["near_miss_g3_only"])])
    lines.extend(["", f"## Verdict: `{report['verdict']}`", ""])
    return "\n".join(lines) + "\n"


def render_console_summary(report: dict[str, Any]) -> str:
    """Render concise deterministic stdout summary across Controls, Famous 15, Passers, and N_eff."""
    if report.get("scan_mode") == "m5-heavy-bybit":
        return _render_m5(report, markdown=False)
    c, m3 = report["counts"], report["m3_11_baseline"]
    out = [
        f"=== LAB_V43_M4_HEAVY_SCAN ({report['generated_utc']}) | source={report['source']} ===",
        f"FUNNEL: byb={c['bybit_linear_perps']} bin={c['binance_usdt_perps']} dual={c['dual_venue_intersection']} g1={c['passed_g1']} g2={c['passed_g2']} g3={c['passed_g3']} g4={c['passed_g4']} g5={c['passed_g5']} fast(g1-5+g7)={c['passed_fast_g1_g5_g7']} g6={c['passed_g6']}/{c['l5_g6_evaluated']} g8={c['passed_g8']}/{c['klines_g8_evaluated']} all8={c['passed_all_8']} (m3={c['m3_11_passed_count']}, new={c['new_candidates_pass_count']})",
        f"M3_11_MED_GK_SIGMA_1H_BPS={m3['m3_11_med_gk_sigma_1h_bps']} | BAND={m3['g8_sigma_band_bps']} | API_429={report['api_stats']['http_429_count']} | VERDICT={report['verdict']}", "",
        "--- POSITIVE CONTROL: M3_11 ---", *_gate_table_md(m3["rows"]), "",
        "--- NEGATIVE CONTROL: PENDLE + EXTRA_6 ---", *_gate_table_md(report["negative_controls"]["pendle_and_extra6"]), "",
        "--- AUTOPSY: FAMOUS_HEAVY_15 ---", *_gate_table_md(report["famous_heavy_15_autopsy"]), "",
        "--- NEW CANDIDATES PASS ALL G1..G8 (RANKING A: HEAVY_DEEP) ---", *(_gate_table_md(report["new_candidates_all_pass_deep"], include_rank=True) or ["(none)"]), "",
        "--- NEW CANDIDATES PASS ALL G1..G8 (RANKING B: HEAVY_ORTHO) ---", *(_gate_table_md(report["new_candidates_all_pass_ortho"], include_rank=True) or ["(none)"]), "",
        "--- PORTFOLIO GEOMETRY (N_eff_eigen & WS <= 24) ---",
        *(f"{n}: N={pg['n_symbols']} bars={pg['common_bars']} rho={pg['mean_pairwise_corr']} neff_pair={pg['n_eff_pairwise']} neff_eigen={pg['n_eff_eigen']} ws_union={pg['ws_union_with_btc']} fits_24={pg['fits_max_tracked_syms_24']}" for n, pg in report["portfolio_comparisons"].items()),
    ]
    return "\n".join(out)
