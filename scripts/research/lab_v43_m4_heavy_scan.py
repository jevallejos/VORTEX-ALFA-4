#!/usr/bin/env python3
"""LAB_V43_M4_HEAVY_SCAN: Ex-ante 8-gate audit for M4 heavy-coin mutation.

K = 0 (M_cum_research = 413 untouched), zero PnL backtest, pure Python 3 stdlib.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import sys
from typing import Any

sys.dont_write_bytecode = True

RESEARCH_DIR = Path(__file__).resolve().parent
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from lab_v43_m4_heavy import (  # noqa: E402
    DIAGNOSTIC_AUDIT_SYMBOLS,
    EXTRA_6,
    L5_DEFAULT_INTERVAL_S,
    L5_DEFAULT_ROUNDS,
    M3_11,
    ORACLE_SYMBOL,
    STANDARD_12,
)
from lab_v43_m4_heavy.api_client import (  # noqa: E402
    ApiTelemetry,
    fetch_bybit_klines_batch,
    fetch_live_snapshots,
    sample_bybit_l5_rounds,
)
from lab_v43_m4_heavy.gates_math import (  # noqa: E402
    classify_verdict,
    compute_l5_metrics,
    compute_portfolio_geometry,
    evaluate_fast_gates,
    evaluate_g8,
    is_binance_eligible_inst,
    is_bybit_eligible_inst,
    parse_klines_1h_metrics,
)
from lab_v43_m4_heavy.reporting import (  # noqa: E402
    build_report_payload,
    ortho_score,
    render_console_summary,
    render_markdown_report,
)
from lab_v43_m4_heavy.selftest_fixture import build_selftest_fixture  # noqa: E402


def _write_lf_utf8(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def run_scan(
    snapshots: dict[str, Any],
    *,
    orderbook_rounds_map: dict[str, list[dict[str, Any]]] | None = None,
    klines_map: dict[str, list[list[Any]]] | None = None,
    l5_rounds: int = L5_DEFAULT_ROUNDS,
    l5_interval_s: float = L5_DEFAULT_INTERVAL_S,
    request_delay_ms: int = 40,
    max_workers: int = 4,
    telemetry: ApiTelemetry | None = None,
    source: str = "live_bybit_v5_and_binance_usdm",
) -> dict[str, Any]:
    """Execute the complete 8-gate ex-ante physical scan and portfolio geometry audit."""
    telemetry = telemetry or ApiTelemetry()
    byb_inst_map = {str(x["symbol"]): x for x in snapshots.get("bybit_instruments", []) if x.get("symbol")}
    byb_tick_map = {str(x["symbol"]): x for x in snapshots.get("bybit_tickers", []) if x.get("symbol")}
    bin_syms = (snapshots.get("binance_exchange_info") or {}).get("symbols") or []
    bin_inst_map = {str(x["symbol"]): x for x in bin_syms if x.get("symbol")}
    bin_24h_map = {str(x["symbol"]): x for x in snapshots.get("binance_ticker_24hr", []) if x.get("symbol")}
    bin_bbo_map = {str(x["symbol"]): x for x in snapshots.get("binance_book_ticker", []) if x.get("symbol")}

    all_symbols = sorted(set(byb_inst_map) | set(bin_inst_map))
    eval_map: dict[str, dict[str, Any]] = {}
    g1_g5_syms: list[str] = []
    for sym in all_symbols:
        ev = evaluate_fast_gates(
            sym,
            byb_inst_map.get(sym),
            byb_tick_map.get(sym),
            bin_inst_map.get(sym),
            bin_24h_map.get(sym),
            bin_bbo_map.get(sym),
        )
        eval_map[sym] = ev
        if ev["passed_g1_to_g5"]:
            g1_g5_syms.append(sym)

    l5_targets = sorted(
        s
        for s in (set(g1_g5_syms) | set(DIAGNOSTIC_AUDIT_SYMBOLS)) - {ORACLE_SYMBOL}
        if s in byb_inst_map
    )
    if orderbook_rounds_map is not None:
        ob_map = orderbook_rounds_map
        l5_meta: dict[str, Any] = {
            "rounds_requested": l5_rounds,
            "interval_s": 0.0,
            "symbols_sampled": len(l5_targets),
            "total_wall_s": 0.0,
            "round_logs": [],
        }
    else:
        ob_map, l5_meta = sample_bybit_l5_rounds(
            l5_targets,
            rounds=l5_rounds,
            interval_s=l5_interval_s,
            request_delay_ms=request_delay_ms,
            max_workers=max_workers,
            telemetry=telemetry,
        )

    g1_g7_syms: list[str] = []
    for sym in l5_targets:
        ev = eval_map[sym]
        l5_res = compute_l5_metrics(ob_map.get(sym, []))
        ev.update(l5_res)
        if not l5_res["g6_pass"] and l5_res.get("g6_fail_reason"):
            ev["failed_gates"].append(l5_res["g6_fail_reason"])
        if ev["passed_fast_g1_g5_g7"] and ev["g6_pass"]:
            g1_g7_syms.append(sym)

    kline_targets = sorted(
        s
        for s in ({ORACLE_SYMBOL} | set(g1_g7_syms) | set(DIAGNOSTIC_AUDIT_SYMBOLS))
        if s in byb_inst_map
    )
    if klines_map is not None:
        kl_raw = klines_map
    else:
        kl_raw, _ = fetch_bybit_klines_batch(
            kline_targets,
            request_delay_ms=request_delay_ms,
            max_workers=max_workers,
            telemetry=telemetry,
        )

    parsed_klines = {sym: parse_klines_1h_metrics(kl_raw.get(sym, [])) for sym in kline_targets}
    btc_returns = (parsed_klines.get(ORACLE_SYMBOL) or {}).get("returns_by_ts") or {}
    m3_returns_map = {
        sym: (parsed_klines.get(sym) or {}).get("returns_by_ts") or {}
        for sym in M3_11
    }
    m3_sigmas = [
        parsed_klines[sym]["gk_sigma_1h_med_bps"]
        for sym in M3_11
        if sym in parsed_klines and parsed_klines[sym].get("gk_sigma_1h_med_bps") is not None
    ]
    m3_11_med_sigma = float(statistics.median(m3_sigmas)) if m3_sigmas else None

    for sym in kline_targets:
        if sym == ORACLE_SYMBOL or sym not in eval_map:
            continue
        ev = eval_map[sym]
        g8_res = evaluate_g8(parsed_klines.get(sym), m3_11_med_sigma, btc_returns, m3_returns_map, sym)
        ev.update(g8_res)
        ev["failed_gates"].extend(g8_res["g8_fail_reasons"])
        ev["passed_all_8"] = bool(ev["passed_fast_g1_g5_g7"] and ev["g6_pass"] is True and ev["g8_pass"] is True)

    all_returns_map = {sym: km["returns_by_ts"] for sym, km in parsed_klines.items() if km.get("returns_by_ts")}
    m3_set = set(M3_11)
    new_pass = [dict(eval_map[s]) for s in sorted(eval_map) if eval_map[s].get("passed_all_8") and s not in m3_set]

    ranked_deep = sorted(new_pass, key=lambda r: (-(r.get("med_min_l5_usd") or 0.0), r["symbol"]))
    for idx, row in enumerate(ranked_deep, start=1):
        row["rank"] = idx
    ranked_ortho = sorted([dict(r) for r in new_pass], key=lambda r: (-ortho_score(r), r["symbol"]))
    for idx, row in enumerate(ranked_ortho, start=1):
        row["rank"] = idx
        row["ortho_score"] = round(ortho_score(row), 4)

    deep_syms = [r["symbol"] for r in ranked_deep]
    ortho_syms = [r["symbol"] for r in ranked_ortho]
    k6, k7 = min(6, len(deep_syms)), min(7, len(deep_syms))
    portfolios: dict[str, dict[str, Any]] = {
        "M3_11": compute_portfolio_geometry(list(M3_11), all_returns_map),
        "M4_CURRENT_18": compute_portfolio_geometry(list(STANDARD_12) + list(EXTRA_6), all_returns_map),
        f"M4_HEAVY_DEEP_TOP{k6}": compute_portfolio_geometry(list(M3_11) + deep_syms[:k6], all_returns_map),
        f"M4_HEAVY_DEEP_TOP{k7}": compute_portfolio_geometry(list(M3_11) + deep_syms[:k7], all_returns_map),
        f"M4_HEAVY_ORTHO_TOP{k6}": compute_portfolio_geometry(list(M3_11) + ortho_syms[:k6], all_returns_map),
        f"M4_HEAVY_ORTHO_TOP{k7}": compute_portfolio_geometry(list(M3_11) + ortho_syms[:k7], all_returns_map),
    }

    counts = {
        "bybit_linear_perps": sum(1 for v in byb_inst_map.values() if is_bybit_eligible_inst(v)),
        "binance_usdt_perps": sum(1 for v in bin_inst_map.values() if is_binance_eligible_inst(v)),
        "dual_venue_intersection": len(set(byb_inst_map) & set(bin_inst_map)),
        "passed_g1": sum(1 for e in eval_map.values() if e["g1_pass"]),
        "passed_g2": sum(1 for e in eval_map.values() if e["g1_pass"] and e["g2_pass"]),
        "passed_g3": sum(1 for e in eval_map.values() if e["g1_pass"] and e["g2_pass"] and e["g3_pass"]),
        "passed_g4": sum(1 for e in eval_map.values() if e["g1_pass"] and e["g2_pass"] and e["g3_pass"] and e["g4_pass"]),
        "passed_g5": len(g1_g5_syms),
        "passed_fast_g1_g5_g7": sum(1 for e in eval_map.values() if e["passed_fast_g1_g5_g7"]),
        "l5_g6_evaluated": len(l5_targets),
        "passed_g6": sum(1 for s in l5_targets if eval_map[s].get("g6_pass") is True),
        "klines_g8_evaluated": len([s for s in kline_targets if s != ORACLE_SYMBOL]),
        "passed_g8": sum(1 for s in kline_targets if s != ORACLE_SYMBOL and eval_map.get(s, {}).get("g8_pass") is True),
        "passed_all_8": sum(1 for e in eval_map.values() if e.get("passed_all_8")),
        "m3_11_passed_count": sum(1 for s in M3_11 if eval_map.get(s, {}).get("passed_all_8")),
        "new_candidates_pass_count": len(ranked_deep),
    }

    return build_report_payload(
        source=source,
        counts=counts,
        eval_map=eval_map,
        m3_11_med_sigma=m3_11_med_sigma,
        ranked_deep=ranked_deep,
        ranked_ortho=ranked_ortho,
        portfolios=portfolios,
        verdict=classify_verdict(len(ranked_deep)),
        l5_meta=l5_meta,
        api_stats=telemetry.as_dict(),
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Ex-ante 8-gate M4 heavy-coin universe scanner")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test", action="store_true", help="Run 100%% offline deterministic self-test")
    mode.add_argument("--live", action="store_true", help="Run single live read-only Bybit+Binance scan")
    mode.add_argument("--offline-fixture", type=Path, default=None, help="Run against saved JSON fixture")
    ap.add_argument("--out-json", type=Path, default=None, help="Output JSON snapshot path")
    ap.add_argument("--out-md", type=Path, default=None, help="Output Markdown report path")
    ap.add_argument("--l5-rounds", type=int, default=L5_DEFAULT_ROUNDS)
    ap.add_argument("--l5-interval-s", type=float, default=L5_DEFAULT_INTERVAL_S)
    ap.add_argument("--request-delay-ms", type=int, default=40)
    ap.add_argument("--max-workers", type=int, default=4)
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args(argv)
    if args.self_test:
        fx = build_selftest_fixture()
        report = run_scan(
            fx["snapshots"],
            orderbook_rounds_map=fx["orderbook_rounds_map"],
            klines_map=fx["klines_map"],
            l5_rounds=5,
            l5_interval_s=0.0,
            source="offline_selftest_fixture",
        )
        assert report["verdict"] == "GO_M4_HEAVY_CANDIDATE", report["verdict"]
        assert report["n_new_pass"] == 8, report["n_new_pass"]
        assert report["k_budget_spent"] == 0 and report["m_cum_research"] == 413
    elif args.offline_fixture is not None:
        fx = json.loads(args.offline_fixture.read_text(encoding="utf-8"))
        report = run_scan(
            fx["snapshots"],
            orderbook_rounds_map=fx.get("orderbook_rounds_map"),
            klines_map=fx.get("klines_map"),
            l5_rounds=args.l5_rounds,
            l5_interval_s=args.l5_interval_s,
            source="offline_fixture",
        )
    else:
        telemetry = ApiTelemetry()
        snapshots = fetch_live_snapshots(telemetry=telemetry)
        report = run_scan(
            snapshots,
            l5_rounds=args.l5_rounds,
            l5_interval_s=args.l5_interval_s,
            request_delay_ms=args.request_delay_ms,
            max_workers=args.max_workers,
            telemetry=telemetry,
            source="live_bybit_v5_and_binance_usdm",
        )

    if args.out_json is not None:
        _write_lf_utf8(args.out_json, json.dumps(report, indent=2) + "\n")
    if args.out_md is not None:
        _write_lf_utf8(args.out_md, render_markdown_report(report))

    print(render_console_summary(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
