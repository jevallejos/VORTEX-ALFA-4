"""Deterministic JSON assembly, Markdown forensic report, and console output."""

from __future__ import annotations

from datetime import datetime, timezone
import math
import sys
from typing import Any

from . import (
    DEEP_L5_USD,
    EXTRA_6,
    FAMOUS_HEAVY_15,
    G8_MAX_ABS_RET_24H_PCT,
    G8_SIGMA_HIGH_MULT,
    G8_SIGMA_LOW_MULT,
    HIVOL_12,
    KLINE_LIMIT_1H,
    K_BUDGET_SPENT,
    L5_DEFAULT_INTERVAL_S,
    L5_DEFAULT_ROUNDS,
    M3_11,
    MAX_ABS_FUNDING_BPS,
    MAX_NOTIONAL_AND_STEP_USD,
    MAX_SPREAD_BIN_FLOOR_BPS,
    MAX_SPREAD_BIN_HARD_CAP_BPS,
    MAX_SPREAD_BYB_BPS,
    MAX_TICK_BPS,
    MAX_TRACKED_SYMS,
    MIN_BIN_VOL24H_USDT,
    MIN_BYB_VOL24H_USDT,
    MIN_FUNDING_INTERVAL_HOURS,
    MIN_MED_L5_USD,
    MIN_TICK_BPS,
    M_CUM_RESEARCH,
    ORACLE_SYMBOL,
    SPREAD_BIN_TICK_MULT,
    STANDARD_12,
    STRICT_MAJOR_TICK_BPS,
    T2000_CLIP_USD,
)

sys.dont_write_bytecode = True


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
    if val is True:
        return "PASS"
    if val is False:
        return "FAIL"
    return "-"


def ortho_score(row: dict[str, Any]) -> float:
    """Composite Ranking B score: log(med_min_l5_usd) * (1 - mean_corr_with_m3_11)."""
    l5 = float(row.get("med_min_l5_usd") or 0.0)
    corr = float(row.get("mean_corr_with_m3_11") or 0.0)
    if l5 <= 1.0:
        return 0.0
    return math.log(l5) * (1.0 - corr)


def build_report_payload(
    *,
    source: str,
    counts: dict[str, int],
    eval_map: dict[str, dict[str, Any]],
    m3_11_med_sigma: float | None,
    ranked_deep: list[dict[str, Any]],
    ranked_ortho: list[dict[str, Any]],
    portfolios: dict[str, dict[str, Any]],
    verdict: str,
    l5_meta: dict[str, Any],
    api_stats: dict[str, int],
) -> dict[str, Any]:
    """Assemble full JSON-serializable audit output."""
    neg_syms = ["PENDLEUSDT"] + list(EXTRA_6)
    near_miss_g3 = [
        dict(row)
        for row in eval_map.values()
        if row.get("g1_pass")
        and row.get("g2_pass")
        and row.get("g4_pass")
        and row.get("g5_pass")
        and row.get("g6_pass") is True
        and row.get("g7_pass")
        and row.get("g8_pass") is True
        and not row.get("g3_pass")
    ]
    near_miss_g3.sort(key=lambda r: (-(r.get("med_min_l5_usd") or 0.0), r["symbol"]))

    return {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "lab_id": "LAB_V43_M4_HEAVY_SCAN",
        "source": source,
        "k_budget_spent": K_BUDGET_SPENT,
        "m_cum_research": M_CUM_RESEARCH,
        "backtest_pnl_run": False,
        "verdict": verdict,
        "n_new_pass": len(ranked_deep),
        "gates_spec": {
            "g1_dual_trading": "Bybit LinearPerpetual Trading + Binance PERPETUAL TRADING, != BTCUSDT, non-stablecoin",
            "g2_vol24h_min_usd": {"binance": MIN_BIN_VOL24H_USDT, "bybit": MIN_BYB_VOL24H_USDT},
            "g3_max_notional_and_step_usd": MAX_NOTIONAL_AND_STEP_USD,
            "g4_spread_cap_bps": {
                "bybit_max": MAX_SPREAD_BYB_BPS,
                "binance_floor": MAX_SPREAD_BIN_FLOOR_BPS,
                "binance_hard_cap": MAX_SPREAD_BIN_HARD_CAP_BPS,
                "binance_tick_mult": SPREAD_BIN_TICK_MULT,
            },
            "g5_tick_bps_range": [MIN_TICK_BPS, MAX_TICK_BPS],
            "g5_strict_major_2bp": STRICT_MAJOR_TICK_BPS,
            "g6_bybit_l5": {
                "min_med_min_l5_usd": MIN_MED_L5_USD,
                "deep_20k_flag_usd": DEEP_L5_USD,
                "t2000_clip_usd": T2000_CLIP_USD,
                "rounds_default": L5_DEFAULT_ROUNDS,
                "interval_s_default": L5_DEFAULT_INTERVAL_S,
            },
            "g7_funding": {
                "max_abs_rate_bps": MAX_ABS_FUNDING_BPS,
                "min_interval_hours": MIN_FUNDING_INTERVAL_HOURS,
            },
            "g8_heavy_profile": {
                "klines_1h_bars": KLINE_LIMIT_1H,
                "sigma_low_mult": G8_SIGMA_LOW_MULT,
                "sigma_high_mult": G8_SIGMA_HIGH_MULT,
                "max_abs_ret_24h_7d_pct": G8_MAX_ABS_RET_24H_PCT,
            },
            "max_tracked_syms": MAX_TRACKED_SYMS,
        },
        "api_stats": api_stats,
        "l5_sampling_meta": l5_meta,
        "counts": counts,
        "m3_11_baseline": {
            "m3_11_med_gk_sigma_1h_bps": round(m3_11_med_sigma, 4) if m3_11_med_sigma is not None else None,
            "g8_sigma_band_bps": (
                [round(G8_SIGMA_LOW_MULT * m3_11_med_sigma, 4), round(G8_SIGMA_HIGH_MULT * m3_11_med_sigma, 4)]
                if m3_11_med_sigma is not None
                else None
            ),
            "rows": [eval_map[s] for s in M3_11 if s in eval_map],
        },
        "negative_controls": {
            "pendle_and_extra6": [eval_map[s] for s in neg_syms if s in eval_map],
        },
        "famous_heavy_15_autopsy": [eval_map[s] for s in FAMOUS_HEAVY_15 if s in eval_map],
        "near_miss_g3_only": near_miss_g3,
        "new_candidates_all_pass_deep": ranked_deep,
        "new_candidates_all_pass_ortho": ranked_ortho,
        "portfolio_comparisons": portfolios,
        "all_evaluated": {s: eval_map[s] for s in sorted(eval_map) if eval_map[s].get("g6_pass") is not None or eval_map[s].get("g8_pass") is not None},
    }


def _gate_table_md(rows: list[dict[str, Any]], *, include_rank: bool = False) -> list[str]:
    hdr = "| " + ("Rank | " if include_rank else "") + "Symbol | G1..G5/G7 | G6(L5) | G8 | All8 | Vol24h Byb | Tick(Byb/Bin) | Step*Px(Byb/Bin) | MinNot(Bin) | Med Min L5 | L5/Clip | GK1h(bps) | Max24h% | Corr M3 | Failed Gates |"
    sep = "| " + ("---: | " if include_rank else "") + "--- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |"
    lines = [hdr, sep]
    for r in rows:
        fast_ok = "PASS" if r.get("passed_fast_g1_g5_g7") else "FAIL"
        tick_s = f"{_fmt_num(r.get('tick_bps_byb'), 2)}/{_fmt_num(r.get('tick_bps_bin'), 2)}"
        step_s = f"{_fmt_num(r.get('qty_step_usd_byb'), 2)}/{_fmt_num(r.get('qty_step_usd_bin'), 2)}"
        fails = ", ".join(r.get("failed_gates") or []) or "-"
        prefix = f"| {r.get('rank', '-')} " if include_rank else ""
        lines.append(
            f"{prefix}| {r['symbol']} | {fast_ok} | {_pf(r.get('g6_pass'))} | {_pf(r.get('g8_pass'))} | "
            f"{'PASS' if r.get('passed_all_8') else 'FAIL'} | {_fmt_usd(r.get('vol24h_byb'))} | "
            f"{tick_s} | {step_s} | {_fmt_usd(r.get('min_notional_bin'))} | "
            f"{_fmt_usd(r.get('med_min_l5_usd'))} | {_fmt_num(r.get('l5_to_t2000_clip'), 1)}x | "
            f"{_fmt_num(r.get('gk_sigma_1h_med_bps'), 2)} | {_fmt_num(r.get('max_abs_ret_24h_7d_pct'), 2)}% | "
            f"{_fmt_num(r.get('mean_corr_with_m3_11'), 3)} | `{fails}` |"
        )
    return lines


def render_markdown_report(report: dict[str, Any]) -> str:
    """Render forensic Markdown report for DOCS/LAB_V43_M4_HEAVY_UNIVERSE_SCAN_REPORT.md."""
    c = report["counts"]
    m3 = report["m3_11_baseline"]
    band = m3.get("g8_sigma_band_bps") or [None, None]
    lines: list[str] = [
        "# LAB_V43_M4_HEAVY_UNIVERSE_SCAN_REPORT",
        "",
        f"> **Generated (UTC)**: `{report['generated_utc']}` | **Source**: `{report['source']}` | "
        f"**Budget**: `K = {report['k_budget_spent']}` (`M_cum_research = {report['m_cum_research']}` untouched, `0` PnL backtest) | "
        f"**Verdict**: **`{report['verdict']}`** (`n_new_pass = {report['n_new_pass']}`)",
        "",
        "## 1. Gate Funnel & Sampling Telemetry",
        "",
        "| Metric | Count | Notes |",
        "|---|---:|---|",
        f"| Bybit Linear Perps / Binance USDT-M Perps | `{c['bybit_linear_perps']} / {c['binance_usdt_perps']}` | Dual-venue intersection: `{c['dual_venue_intersection']}` |",
        f"| Passed G1 (Dual Trading, != BTC, Non-Stable) | `{c['passed_g1']}` | Regex + stablecoin set |",
        f"| Passed G1..G2 (Vol24h Bin>=$50M & Byb>=$20M) | `{c['passed_g2']}` | Both venues liquid |",
        f"| Passed G1..G3 (Notional & Step*Px <= $5.50 both) | `{c['passed_g3']}` | Includes Binance `MIN_NOTIONAL` |",
        f"| Passed G1..G4 (Spread <= cap both venues) | `{c['passed_g4']}` | 1-tick aligned BBO cap |",
        f"| Passed G1..G5 (Tick [0.50, 4.00] bps both) | `{c['passed_g5']}` | `strict<=2bp` flagged separately |",
        f"| Passed G1..G5 + G7 (|Funding|<=10bp & Int>=4h) | `{c['passed_fast_g1_g5_g7']}` | Fast-filter survivors |",
        f"| Passed G6 (Bybit L5 Med >= $5,000, 5 rounds) | `{c['passed_g6']} / {c['l5_g6_evaluated']}` | Evaluated on G1..G5 + diagnostic block |",
        f"| Passed G8 (GK 1h in [0.45x, 1.50x] M3 & Max24h < 15%) | `{c['passed_g8']} / {c['klines_g8_evaluated']}` | M3_11 med GK = `{m3['m3_11_med_gk_sigma_1h_bps']}` bps, band `{band}` |",
        f"| **Passed All 8 Gates (G1..G8)** | **`{c['passed_all_8']}`** | **`M3_11` = `{c['m3_11_passed_count']}`, New candidates = `{c['new_candidates_pass_count']}`** |",
        "",
        f"- API telemetry: requests=`{report['api_stats']['requests']}`, retries=`{report['api_stats']['retries']}`, "
        f"http_429=`{report['api_stats']['http_429_count']}`, L5 wall=`{report['l5_sampling_meta']['total_wall_s']}s`.",
        "",
        "## 2. Positive Control (`M3_11` Baseline)",
        "",
        *_gate_table_md(m3["rows"]),
        "",
        "## 3. Negative Control (`PENDLEUSDT` + `EXTRA_6` Current M4 Additions)",
        "",
        *_gate_table_md(report["negative_controls"]["pendle_and_extra6"]),
        "",
        "## 4. Autopsy of 15 Famous Heavy Coins",
        "",
        *_gate_table_md(report["famous_heavy_15_autopsy"]),
        "",
        "## 5. New Candidates Passing 100% of G1..G8",
        "",
        "### 5.1 Ranking A (`HEAVY_DEEP` — `med_min_l5_usd` desc)",
        "",
        *(
            _gate_table_md(report["new_candidates_all_pass_deep"], include_rank=True)
            if report["new_candidates_all_pass_deep"]
            else ["*No non-M3_11 candidates passed all 8 physical gates strictly.*"]
        ),
        "",
        "### 5.2 Ranking B (`HEAVY_ORTHO` — `log(med_min_l5_usd) * (1 - corr_M3_11)` desc)",
        "",
        *(
            _gate_table_md(report["new_candidates_all_pass_ortho"], include_rank=True)
            if report["new_candidates_all_pass_ortho"]
            else ["*No non-M3_11 candidates passed all 8 physical gates strictly.*"]
        ),
        "",
        "## 6. Portfolio Geometry (`N_eff_eigen` via Pure-Stdlib Jacobi & WS `<= 24` Cap)",
        "",
        "| Portfolio | N | Common 1h Bars | Mean Pairwise Rho | N_eff Pairwise | N_eff Eigen (Jacobi) | WS Union (+BTC) | Fits <=24 |",
        "|---|---:|---:|---:|---:|---:|---:|:---:|",
    ]
    for name, pg in report["portfolio_comparisons"].items():
        lines.append(
            f"| {name} | {pg['n_symbols']} | {pg['common_bars']} | {_fmt_num(pg['mean_pairwise_corr'], 4)} | "
            f"{_fmt_num(pg['n_eff_pairwise'], 4)} | {_fmt_num(pg['n_eff_eigen'], 4)} | "
            f"{pg['ws_union_with_btc']} | {'PASS' if pg['fits_max_tracked_syms_24'] else 'FAIL'} |"
        )
    if report.get("near_miss_g3_only"):
        lines.extend(["", "## 7. Diagnostic Near-Misses (Passed G1,G2,G4..G8; Failed Only G3)", ""])
        lines.extend(_gate_table_md(report["near_miss_g3_only"]))
    lines.extend(["", f"## Verdict: `{report['verdict']}`", ""])
    return "\n".join(lines) + "\n"


def render_console_summary(report: dict[str, Any]) -> str:
    """Render concise deterministic stdout summary across Controls, Famous 15, Passers, and N_eff."""
    c = report["counts"]
    m3 = report["m3_11_baseline"]
    out = [
        f"=== LAB_V43_M4_HEAVY_SCAN ({report['generated_utc']}) | source={report['source']} ===",
        f"FUNNEL: byb={c['bybit_linear_perps']} bin={c['binance_usdt_perps']} dual={c['dual_venue_intersection']} "
        f"g1={c['passed_g1']} g2={c['passed_g2']} g3={c['passed_g3']} g4={c['passed_g4']} g5={c['passed_g5']} "
        f"fast(g1-5+g7)={c['passed_fast_g1_g5_g7']} g6={c['passed_g6']}/{c['l5_g6_evaluated']} "
        f"g8={c['passed_g8']}/{c['klines_g8_evaluated']} all8={c['passed_all_8']} (m3={c['m3_11_passed_count']}, new={c['new_candidates_pass_count']})",
        f"M3_11_MED_GK_SIGMA_1H_BPS={m3['m3_11_med_gk_sigma_1h_bps']} | BAND={m3['g8_sigma_band_bps']} | "
        f"API_429={report['api_stats']['http_429_count']} | VERDICT={report['verdict']}",
        "",
        "--- POSITIVE CONTROL: M3_11 ---",
        *_gate_table_md(m3["rows"]),
        "",
        "--- NEGATIVE CONTROL: PENDLE + EXTRA_6 ---",
        *_gate_table_md(report["negative_controls"]["pendle_and_extra6"]),
        "",
        "--- AUTOPSY: FAMOUS_HEAVY_15 ---",
        *_gate_table_md(report["famous_heavy_15_autopsy"]),
        "",
        "--- NEW CANDIDATES PASS ALL G1..G8 (RANKING A: HEAVY_DEEP) ---",
        *(_gate_table_md(report["new_candidates_all_pass_deep"], include_rank=True) or ["(none)"]),
        "",
        "--- NEW CANDIDATES PASS ALL G1..G8 (RANKING B: HEAVY_ORTHO) ---",
        *(_gate_table_md(report["new_candidates_all_pass_ortho"], include_rank=True) or ["(none)"]),
        "",
        "--- PORTFOLIO GEOMETRY (N_eff_eigen & WS <= 24) ---",
    ]
    for name, pg in report["portfolio_comparisons"].items():
        out.append(
            f"{name}: N={pg['n_symbols']} bars={pg['common_bars']} rho={pg['mean_pairwise_corr']} "
            f"neff_pair={pg['n_eff_pairwise']} neff_eigen={pg['n_eff_eigen']} "
            f"ws_union={pg['ws_union_with_btc']} fits_24={pg['fits_max_tracked_syms_24']}"
        )
    return "\n".join(out)
