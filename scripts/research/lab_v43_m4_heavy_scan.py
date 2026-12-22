#!/usr/bin/env python3
"""LAB_V43_M4_HEAVY_SCAN: Ex-ante 8-gate audit for M4 heavy-coin mutation.

K = 0 (M_cum_research = 413 untouched), zero PnL backtest, pure Python 3 stdlib.
"""

from __future__ import annotations

import argparse, json, statistics, sys
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True
RESEARCH_DIR = Path(__file__).resolve().parent
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from lab_v43_m4_heavy import (  # noqa: E402
    DIAGNOSTIC_AUDIT_SYMBOLS, EXTRA_6, FAMOUS_HEAVY_15, L5_DEFAULT_INTERVAL_S,
    L5_DEFAULT_ROUNDS, M3_11, MAX_TRACKED_SYMS, ORACLE_SYMBOL, STANDARD_12,
)
from lab_v43_m4_heavy.api_client import (  # noqa: E402
    ApiTelemetry, fetch_bybit_klines_batch, fetch_live_snapshots, sample_bybit_l5_rounds,
)
from lab_v43_m4_heavy.gates_math import (  # noqa: E402
    VALID_SCAN_MODES, classify_verdict, compute_l5_metrics, compute_portfolio_geometry,
    evaluate_fast_gates, evaluate_g8, is_binance_eligible_inst, is_bybit_eligible_inst, parse_klines_1h_metrics,
)
from lab_v43_m4_heavy.reporting import (  # noqa: E402
    M_CUM_RESEARCH_M5, build_report_payload, ortho_score, render_console_summary, render_markdown_report,
)
from lab_v43_m4_heavy.selftest_fixture import build_selftest_fixture  # noqa: E402

_DISPOSITION_TIER = {"M5_HEAVY_NEW": 0, "STRICT_PASS_OVERFLOW": 1, "OBSERVE_ONLY": 2, "OBSERVE_POOL_OVERFLOW": 3, "FAIL_G3_BYBIT": 4}
_AUDIT_KEYS = (
    "g1_pass", "g2_pass", "g3_pass", "g4_pass", "g5_pass", "g6_pass", "g7_pass", "g8_pass",
    "g3_bybit_only_ok", "vol24h_byb", "tick_bps_byb", "qty_step_usd_byb", "min_notional_byb",
    "med_min_l5_usd", "l5_to_t2000_clip", "gk_sigma_1h_med_bps", "max_abs_ret_24h_7d_pct", "mean_corr_with_m3_11",
)


def _write_lf_utf8(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def _grazed_gates(row: dict[str, Any]) -> list[str]:
    gz = [] if row.get("g2_pass") else ["G2_SOFT_ONLY" if row.get("g2_soft_only") else "G2"]
    if not row.get("g3_bybit_only_ok"):
        gz.append("G3_BYB")
    return gz + [tag for key, tag in (("g4_pass", "G4"), ("g5_pass", "G5"), ("g7_pass", "G7")) if not row.get(key)]


def _audit_entry(symbol: str, ev: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    return {
        "symbol": symbol, **extra, **{k: ev.get(k) for k in _AUDIT_KEYS},
        "passed_all_8": bool(ev.get("passed_all_8")), "failed_gates": list(ev.get("failed_gates") or []),
    }


def _rank_rows(rows: list[dict[str, Any]], key_fn: Any) -> list[dict[str, Any]]:
    ranked = sorted(rows, key=key_fn)
    for idx, r in enumerate(ranked, start=1):
        r["rank"] = idx
    return ranked


def select_m5_heavy_universe(eval_map: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Select closed M5_HEAVY_FINAL (<= 17), OBSERVE_ONLY, and RUST_FEEDER_UNION_24 (<= 24) lists."""
    m4_set, m3_set = set(STANDARD_12) | set(EXTRA_6), set(M3_11)
    fixed_base = {ORACLE_SYMBOL} | m4_set
    new_slot_cap = MAX_TRACKED_SYMS - len(fixed_base)

    aave_ev = eval_map.get("AAVEUSDT") or {}
    aave_core_ok = bool(
        aave_ev.get("g1_pass") and aave_ev.get("g3_bybit_only_ok")
        and aave_ev.get("g6_pass") is True and aave_ev.get("g7_pass") and aave_ev.get("g8_pass") is True
    )
    aave_audit = _audit_entry("AAVEUSDT", aave_ev, {"m5_core_pass": aave_core_ok, "included_in_m5_heavy": aave_core_ok})
    dot_audit = _audit_entry("DOTUSDT", eval_map.get("DOTUSDT") or {}, {"in_m3_11_core": True})

    cands: list[dict[str, Any]] = []
    for sym, ev in sorted(eval_map.items()):
        if sym != ORACLE_SYMBOL and sym not in m4_set and ev.get("g1_pass") and ev.get("g6_pass") is True and ev.get("g8_pass") is True:
            row = dict(ev)
            row["ortho_score"] = round(ortho_score(row), 4)
            row["grazed_gates"] = _grazed_gates(row)
            row["failed_only_g2_strict_floor"] = bool(
                row.get("g2_soft_only") and row.get("g3_pass") and row.get("g4_pass") and row.get("g5_pass") and row.get("g7_pass")
            )
            cands.append(row)

    strict_new_pass = _rank_rows(
        [dict(r) for r in cands if r.get("passed_all_8")],
        lambda r: (-ortho_score(r), -(r.get("med_min_l5_usd") or 0.0), r["symbol"]),
    )
    k_new = min(new_slot_cap, len(strict_new_pass))
    m5_new_selected = [r["symbol"] for r in strict_new_pass[:k_new]]

    observe_pool = sorted(
        [dict(r) for r in cands if not r.get("passed_all_8") and r.get("g3_bybit_only_ok")],
        key=lambda r: (
            0 if r.get("g7_pass") else 1, 0 if r["grazed_gates"] in (["G2_SOFT_ONLY"], ["G2"]) else 1,
            len(r["grazed_gates"]), -ortho_score(r), -(r.get("med_min_l5_usd") or 0.0), r["symbol"],
        ),
    )
    observe_only_rows = observe_pool[:max(0, new_slot_cap - k_new)]
    for idx, r in enumerate(observe_only_rows, start=1):
        r["rank"], r["m5_disposition"] = idx, "OBSERVE_ONLY"
    observe_only_final = [r["symbol"] for r in observe_only_rows]

    new_set, obs_set = set(m5_new_selected), set(observe_only_final)
    for r in cands:
        sym = r["symbol"]
        r["m5_disposition"] = (
            "M5_HEAVY_NEW" if sym in new_set else
            "STRICT_PASS_OVERFLOW" if r.get("passed_all_8") else
            "OBSERVE_ONLY" if sym in obs_set else
            "OBSERVE_POOL_OVERFLOW" if r.get("g3_bybit_only_ok") else "FAIL_G3_BYBIT"
        )
    for r in strict_new_pass:
        r["m5_disposition"] = "M5_HEAVY_NEW" if r["symbol"] in new_set else "STRICT_PASS_OVERFLOW"

    new_candidates_g6_g8_bybit = _rank_rows(
        cands, lambda r: (_DISPOSITION_TIER[r["m5_disposition"]], -ortho_score(r), -(r.get("med_min_l5_usd") or 0.0), r["symbol"]),
    )
    near_miss_g2_strict_only = [dict(r) for r in new_candidates_g6_g8_bybit if r.get("failed_only_g2_strict_floor")]
    famous_heavy_excluded_g6_g8 = [
        dict(eval_map[s]) for s in FAMOUS_HEAVY_15
        if s in eval_map and (eval_map[s].get("g6_pass") is False or eval_map[s].get("g8_pass") is False)
    ]

    m5_core = list(M3_11) + (["AAVEUSDT"] if aave_core_ok else [])
    m5_heavy_final = m5_core + m5_new_selected
    assert len(m5_heavy_final) <= 17, len(m5_heavy_final)
    rust_feeder_union_24 = sorted(fixed_base | set(m5_heavy_final) | set(observe_only_final))
    assert len(rust_feeder_union_24) <= MAX_TRACKED_SYMS, len(rust_feeder_union_24)

    m5_heavy_rows = [
        {
            **dict(eval_map.get(sym) or {"symbol": sym}),
            "m5_role": "CORE_M3_11" if sym in m3_set else ("CORE_AAVE" if sym == "AAVEUSDT" else "NEW_M5"),
            "ortho_score": round(ortho_score(eval_map.get(sym) or {}), 4),
            "grazed_gates": _grazed_gates(eval_map.get(sym) or {}),
        }
        for sym in m5_heavy_final
    ]
    verdict = (
        "GO_M5_HEAVY_FULL_QUOTA" if k_new == new_slot_cap else
        "GO_M5_HEAVY_PARTIAL_PLUS_OBSERVE" if k_new > 0 else
        "OBSERVE_ONLY_FALLBACK" if observe_only_final else "NO_GO_EXCHANGE_BOTTLENECK"
    )
    return {
        "verdict": verdict, "new_slot_cap": new_slot_cap, "fixed_base": sorted(fixed_base),
        "aave_audit": aave_audit, "dot_audit": dot_audit, "m5_core": m5_core,
        "m5_new_selected": m5_new_selected, "m5_heavy_final": m5_heavy_final, "m5_heavy_rows": m5_heavy_rows,
        "observe_only_final": observe_only_final, "observe_only_rows": observe_only_rows,
        "rust_feeder_union_24": rust_feeder_union_24, "strict_new_pass": strict_new_pass,
        "new_candidates_g6_g8_bybit": new_candidates_g6_g8_bybit,
        "near_miss_g2_strict_only": near_miss_g2_strict_only, "famous_heavy_excluded_g6_g8": famous_heavy_excluded_g6_g8,
    }


def run_scan(
    snapshots: dict[str, Any], *, orderbook_rounds_map: dict[str, list[dict[str, Any]]] | None = None,
    klines_map: dict[str, list[list[Any]]] | None = None, l5_rounds: int = L5_DEFAULT_ROUNDS,
    l5_interval_s: float = L5_DEFAULT_INTERVAL_S, request_delay_ms: int = 40, max_workers: int = 4,
    telemetry: ApiTelemetry | None = None, source: str = "live_bybit_v5_and_binance_usdm", mode: str = "legacy-dual",
) -> dict[str, Any]:
    """Execute the complete 8-gate ex-ante physical scan and portfolio geometry audit."""
    if mode not in VALID_SCAN_MODES:
        raise ValueError(f"Unsupported scan mode {mode!r}; expected one of {VALID_SCAN_MODES}")
    telemetry = telemetry or ApiTelemetry()
    byb_inst_map = {str(x["symbol"]): x for x in snapshots.get("bybit_instruments", []) if x.get("symbol")}
    byb_tick_map = {str(x["symbol"]): x for x in snapshots.get("bybit_tickers", []) if x.get("symbol")}
    bin_syms = (snapshots.get("binance_exchange_info") or {}).get("symbols") or []
    bin_inst_map = {str(x["symbol"]): x for x in bin_syms if x.get("symbol")}
    bin_24h_map = {str(x["symbol"]): x for x in snapshots.get("binance_ticker_24hr", []) if x.get("symbol")}
    bin_bbo_map = {str(x["symbol"]): x for x in snapshots.get("binance_book_ticker", []) if x.get("symbol")}

    all_symbols = sorted(set(byb_inst_map) | set(bin_inst_map))
    eval_map = {
        s: evaluate_fast_gates(s, byb_inst_map.get(s), byb_tick_map.get(s), bin_inst_map.get(s), bin_24h_map.get(s), bin_bbo_map.get(s), mode=mode)
        for s in all_symbols
    }
    g1_g5_syms = [s for s in all_symbols if eval_map[s]["passed_g1_to_g5"]]
    m5_soft_syms = [s for s in all_symbols if eval_map[s]["g1_pass"] and eval_map[s]["g2_soft_pass"]] if mode == "m5-heavy-bybit" else []
    l5_targets = sorted(s for s in (set(g1_g5_syms) | set(m5_soft_syms) | set(DIAGNOSTIC_AUDIT_SYMBOLS)) - {ORACLE_SYMBOL} if s in byb_inst_map)

    if orderbook_rounds_map is not None:
        ob_map, l5_meta = orderbook_rounds_map, {"rounds_requested": l5_rounds, "interval_s": 0.0, "symbols_sampled": len(l5_targets), "total_wall_s": 0.0, "round_logs": []}
    else:
        ob_map, l5_meta = sample_bybit_l5_rounds(l5_targets, rounds=l5_rounds, interval_s=l5_interval_s, request_delay_ms=request_delay_ms, max_workers=max_workers, telemetry=telemetry)

    g1_g7_syms: list[str] = []
    for sym in l5_targets:
        ev, l5_res = eval_map[sym], compute_l5_metrics(ob_map.get(sym, []))
        ev.update(l5_res)
        if not l5_res["g6_pass"] and l5_res.get("g6_fail_reason"):
            ev["failed_gates"].append(l5_res["g6_fail_reason"])
        if ev["passed_fast_g1_g5_g7"] and ev["g6_pass"]:
            g1_g7_syms.append(sym)

    g6_ok_syms = {s for s in l5_targets if eval_map[s].get("g6_pass") is True}
    kline_targets = sorted(s for s in ({ORACLE_SYMBOL} | set(DIAGNOSTIC_AUDIT_SYMBOLS) | (g6_ok_syms if mode == "m5-heavy-bybit" else set(g1_g7_syms))) if s in byb_inst_map)
    kl_raw = klines_map if klines_map is not None else fetch_bybit_klines_batch(kline_targets, request_delay_ms=request_delay_ms, max_workers=max_workers, telemetry=telemetry)[0]

    parsed_klines = {sym: parse_klines_1h_metrics(kl_raw.get(sym, [])) for sym in kline_targets}
    btc_returns = (parsed_klines.get(ORACLE_SYMBOL) or {}).get("returns_by_ts") or {}
    m3_returns_map = {sym: (parsed_klines.get(sym) or {}).get("returns_by_ts") or {} for sym in M3_11}
    m3_sigmas = [parsed_klines[s]["gk_sigma_1h_med_bps"] for s in M3_11 if s in parsed_klines and parsed_klines[s].get("gk_sigma_1h_med_bps") is not None]
    m3_11_med_sigma = float(statistics.median(m3_sigmas)) if m3_sigmas else None

    for sym in kline_targets:
        if sym != ORACLE_SYMBOL and sym in eval_map:
            ev = eval_map[sym]
            g8_res = evaluate_g8(parsed_klines.get(sym), m3_11_med_sigma, btc_returns, m3_returns_map, sym)
            ev.update(g8_res)
            ev["failed_gates"].extend(g8_res["g8_fail_reasons"])
            ev["passed_all_8"] = bool(ev["passed_fast_g1_g5_g7"] and ev["g6_pass"] is True and ev["g8_pass"] is True)
            if mode == "m5-heavy-bybit":
                ev["failed_only_g2_strict_floor"] = bool(
                    ev.get("g1_pass") and ev.get("g2_soft_only") and ev.get("g3_pass") and ev.get("g4_pass")
                    and ev.get("g5_pass") and ev.get("g6_pass") is True and ev.get("g7_pass") and ev.get("g8_pass") is True
                )

    all_returns_map = {sym: km["returns_by_ts"] for sym, km in parsed_klines.items() if km.get("returns_by_ts")}
    counts: dict[str, int] = {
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
    }
    portfolios: dict[str, dict[str, Any]] = {
        "M3_11": compute_portfolio_geometry(list(M3_11), all_returns_map),
        "M4_CURRENT_18": compute_portfolio_geometry(list(STANDARD_12) + list(EXTRA_6), all_returns_map),
    }

    if mode == "m5-heavy-bybit":
        m5_sel = select_m5_heavy_universe(eval_map)
        portfolios["M5_HEAVY_FINAL"] = compute_portfolio_geometry(m5_sel["m5_heavy_final"], all_returns_map)
        ranked_ortho = m5_sel["strict_new_pass"]
        ranked_deep = _rank_rows([dict(r) for r in ranked_ortho], lambda r: (-(r.get("med_min_l5_usd") or 0.0), r["symbol"]))
        verdict = m5_sel["verdict"]
        counts.update({
            "passed_g2_soft": sum(1 for e in eval_map.values() if e["g1_pass"] and e["g2_soft_pass"]),
            "new_candidates_pass_count": len(ranked_ortho),
            "new_candidates_g6_g8_count": len(m5_sel["new_candidates_g6_g8_bybit"]),
        })
    else:
        m5_sel, m3_set = None, set(M3_11)
        new_pass = [dict(eval_map[s]) for s in sorted(eval_map) if eval_map[s].get("passed_all_8") and s not in m3_set]
        ranked_deep = _rank_rows(new_pass, lambda r: (-(r.get("med_min_l5_usd") or 0.0), r["symbol"]))
        ranked_ortho = _rank_rows([dict(r) for r in new_pass], lambda r: (-ortho_score(r), r["symbol"]))
        for r in ranked_ortho:
            r["ortho_score"] = round(ortho_score(r), 4)
        deep_syms, ortho_syms = [r["symbol"] for r in ranked_deep], [r["symbol"] for r in ranked_ortho]
        k6, k7 = min(6, len(deep_syms)), min(7, len(deep_syms))
        for tag, syms in ((f"M4_HEAVY_DEEP_TOP{k6}", deep_syms[:k6]), (f"M4_HEAVY_DEEP_TOP{k7}", deep_syms[:k7]),
                          (f"M4_HEAVY_ORTHO_TOP{k6}", ortho_syms[:k6]), (f"M4_HEAVY_ORTHO_TOP{k7}", ortho_syms[:k7])):
            portfolios[tag] = compute_portfolio_geometry(list(M3_11) + syms, all_returns_map)
        verdict = classify_verdict(len(ranked_deep))
        counts["new_candidates_pass_count"] = len(ranked_deep)

    return build_report_payload(
        source=source, counts=counts, eval_map=eval_map, m3_11_med_sigma=m3_11_med_sigma,
        ranked_deep=ranked_deep, ranked_ortho=ranked_ortho, portfolios=portfolios,
        verdict=verdict, l5_meta=l5_meta, api_stats=telemetry.as_dict(), mode=mode, m5_selection=m5_sel,
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Ex-ante 8-gate M4/M5 heavy-coin universe scanner")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--self-test", action="store_true", help="Run 100%% offline deterministic self-test")
    src.add_argument("--live", action="store_true", help="Run single live read-only Bybit+Binance scan")
    src.add_argument("--offline-fixture", type=Path, default=None, help="Run against saved JSON fixture")
    ap.add_argument("--mode", choices=VALID_SCAN_MODES, default="legacy-dual", help="Scan mode")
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
        report = run_scan(fx["snapshots"], orderbook_rounds_map=fx["orderbook_rounds_map"], klines_map=fx["klines_map"], l5_rounds=5, l5_interval_s=0.0, source="offline_selftest_fixture", mode=args.mode)
        if args.mode == "legacy-dual":
            assert report["verdict"] == "GO_M4_HEAVY_CANDIDATE", report["verdict"]
            assert report["n_new_pass"] == 8, report["n_new_pass"]
            assert report["k_budget_spent"] == 0 and report["m_cum_research"] == 413
    elif args.offline_fixture is not None:
        fx = json.loads(args.offline_fixture.read_text(encoding="utf-8"))
        report = run_scan(fx["snapshots"], orderbook_rounds_map=fx.get("orderbook_rounds_map"), klines_map=fx.get("klines_map"), l5_rounds=args.l5_rounds, l5_interval_s=args.l5_interval_s, source="offline_fixture", mode=args.mode)
    else:
        tel = ApiTelemetry()
        report = run_scan(fetch_live_snapshots(telemetry=tel), l5_rounds=args.l5_rounds, l5_interval_s=args.l5_interval_s, request_delay_ms=args.request_delay_ms, max_workers=args.max_workers, telemetry=tel, source="live_bybit_v5_and_binance_usdm", mode=args.mode)
    if args.mode == "m5-heavy-bybit":
        m5 = report["m5_selection"]
        assert report["k_budget_spent"] == 0 and report["m_cum_research"] == M_CUM_RESEARCH_M5
        assert len(m5["m5_heavy_final"]) <= 17 and len(m5["rust_feeder_union_24"]) <= MAX_TRACKED_SYMS
    if args.out_json is not None:
        _write_lf_utf8(args.out_json, json.dumps(report, indent=2) + "\n")
    if args.out_md is not None:
        _write_lf_utf8(args.out_md, render_markdown_report(report))
    print(render_console_summary(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
