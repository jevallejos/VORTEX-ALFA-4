#!/usr/bin/env python3
"""100% offline deterministic unit tests for LAB_V43_M4_HEAVY_SCAN.

Zero network calls; pure Python 3 stdlib unittest.
"""

from __future__ import annotations

import json, math, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.dont_write_bytecode = True

RESEARCH_DIR = Path(__file__).resolve().parent
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from lab_v43_m4_heavy import MAX_TRACKED_SYMS  # noqa: E402
from lab_v43_m4_heavy.gates_math import (  # noqa: E402
    classify_verdict, compute_l5_metrics, compute_portfolio_geometry, effective_rank_neff_eigen,
    evaluate_fast_gates, evaluate_g8, garman_klass_var_bar, is_stablecoin_base,
    jacobi_eigenvalues_symmetric, parse_klines_1h_metrics,
)
from lab_v43_m4_heavy.selftest_fixture import (  # noqa: E402
    build_selftest_fixture, make_klines_bybit, make_orderbook_rounds, make_pair_records,
)
import lab_v43_m4_heavy_scan as scanner  # noqa: E402


class TestLabV43M4HeavyScan(unittest.TestCase):
    def test_g1_oracle_status_and_stablecoins(self) -> None:
        btc = make_pair_records("BTCUSDT", mark_px=60000.0, tick_byb=0.1, tick_bin=0.1, qty_step_byb=0.001, qty_step_bin=0.001)
        ev_btc = evaluate_fast_gates("BTCUSDT", btc["byb_inst"], btc["byb_tick"], btc["bin_inst"], btc["bin_24h"], btc["bin_bbo"])
        self.assertFalse(ev_btc["g1_pass"])
        self.assertIn("g1_oracle_symbol_excluded", ev_btc["failed_gates"])

        for sym, base in [("USDCUSDT", "USDC"), ("FDUSDUSDT", "FDUSD"), ("USDEUSDT", "USDE"), ("TUSDUSDT", "TUSD"), ("DAIUSDT", "DAI")]:
            self.assertTrue(is_stablecoin_base(base), sym)
            rec = make_pair_records(sym, base=base, mark_px=1.0, tick_byb=0.0001, tick_bin=0.0001)
            ev = evaluate_fast_gates(sym, rec["byb_inst"], rec["byb_tick"], rec["bin_inst"], rec["bin_24h"], rec["bin_bbo"])
            self.assertFalse(ev["g1_pass"], sym)
            self.assertIn("g1_stablecoin_excluded", ev["failed_gates"])

        self.assertFalse(is_stablecoin_base("SUI"))
        inv = make_pair_records("ATOMUSDT", byb_contract="InversePerpetual")
        ev_inv = evaluate_fast_gates("ATOMUSDT", inv["byb_inst"], inv["byb_tick"], inv["bin_inst"], inv["bin_24h"], inv["bin_bbo"])
        self.assertFalse(ev_inv["g1_pass"])
        self.assertIn("g1_bybit_not_trading_linear_usdt_perp", ev_inv["failed_gates"])

    def test_g2_dual_volume_thresholds(self) -> None:
        low_bin = make_pair_records("TESTAUSDT", vol24h_bin=49_999_999.0, vol24h_byb=25_000_000.0)
        ev_b = evaluate_fast_gates("TESTAUSDT", low_bin["byb_inst"], low_bin["byb_tick"], low_bin["bin_inst"], low_bin["bin_24h"], low_bin["bin_bbo"])
        self.assertFalse(ev_b["g2_pass"])
        self.assertIn("g2_vol24h_bin_lt_50m", ev_b["failed_gates"])

        low_byb = make_pair_records("TESTBUSDT", vol24h_bin=60_000_000.0, vol24h_byb=19_999_999.0)
        ev_y = evaluate_fast_gates("TESTBUSDT", low_byb["byb_inst"], low_byb["byb_tick"], low_byb["bin_inst"], low_byb["bin_24h"], low_byb["bin_bbo"])
        self.assertFalse(ev_y["g2_pass"])
        self.assertIn("g2_vol24h_byb_lt_20m", ev_y["failed_gates"])

        exact = make_pair_records("TESTCUSDT", vol24h_bin=50_000_000.0, vol24h_byb=20_000_000.0)
        ev_ok = evaluate_fast_gates("TESTCUSDT", exact["byb_inst"], exact["byb_tick"], exact["bin_inst"], exact["bin_24h"], exact["bin_bbo"])
        self.assertTrue(ev_ok["g2_pass"])

    def test_g3_quantization_both_venues_and_zec_link_failures(self) -> None:
        zec = make_pair_records("ZECUSDT", mark_px=400.0, tick_byb=0.05, tick_bin=0.05, qty_step_byb=0.1, qty_step_bin=0.01)
        ev_zec = evaluate_fast_gates("ZECUSDT", zec["byb_inst"], zec["byb_tick"], zec["bin_inst"], zec["bin_24h"], zec["bin_bbo"])
        self.assertFalse(ev_zec["g3_pass"])
        self.assertIn("g3_qty_step_byb_usd_gt_5.50", ev_zec["failed_gates"])

        link = make_pair_records("LINKUSDT", mark_px=12.0, tick_byb=0.001, tick_bin=0.001, qty_step_byb=0.1, qty_step_bin=0.01, min_notional_byb=5.0, min_notional_bin=20.0)
        ev_link = evaluate_fast_gates("LINKUSDT", link["byb_inst"], link["byb_tick"], link["bin_inst"], link["bin_24h"], link["bin_bbo"])
        self.assertFalse(ev_link["g3_pass"])
        self.assertTrue(ev_link["g3_bybit_only_ok"])
        self.assertIn("g3_min_notional_bin_gt_5.50", ev_link["failed_gates"])

        bin_step = make_pair_records("BINSTEPUSDT", mark_px=100.0, tick_byb=0.01, tick_bin=0.01, qty_step_byb=0.01, qty_step_bin=0.1)
        ev_bs = evaluate_fast_gates("BINSTEPUSDT", bin_step["byb_inst"], bin_step["byb_tick"], bin_step["bin_inst"], bin_step["bin_24h"], bin_step["bin_bbo"])
        self.assertFalse(ev_bs["g3_pass"])
        self.assertIn("g3_qty_step_bin_usd_gt_5.50", ev_bs["failed_gates"])

    def test_g4_and_g5_spread_and_tick_boundaries(self) -> None:
        eth = make_pair_records("ETHUSDT", mark_px=2000.0, tick_byb=0.01, tick_bin=0.01, qty_step_byb=0.01, qty_step_bin=0.001, min_notional_bin=5.0)
        ev_eth = evaluate_fast_gates("ETHUSDT", eth["byb_inst"], eth["byb_tick"], eth["bin_inst"], eth["bin_24h"], eth["bin_bbo"])
        self.assertFalse(ev_eth["g5_pass"])
        self.assertIn("g5_tick_bps_byb_outside_0.5_4.0", ev_eth["failed_gates"])
        self.assertIn("g5_tick_bps_bin_outside_0.5_4.0", ev_eth["failed_gates"])

        wide_tick = make_pair_records("WIDEUSDT", mark_px=10.0, tick_byb=0.0045, tick_bin=0.003, spread_bin_bps=3.0)
        ev_wt = evaluate_fast_gates("WIDEUSDT", wide_tick["byb_inst"], wide_tick["byb_tick"], wide_tick["bin_inst"], wide_tick["bin_24h"], wide_tick["bin_bbo"])
        self.assertFalse(ev_wt["g5_pass"])
        self.assertTrue(ev_wt["g4_pass"])

        strict_ok = make_pair_records("STRICTOKUSDT", mark_px=10.0, tick_byb=0.0015, tick_bin=0.0015, spread_bin_bps=1.8, spread_byb_bps=2.0)
        ev_s = evaluate_fast_gates("STRICTOKUSDT", strict_ok["byb_inst"], strict_ok["byb_tick"], strict_ok["bin_inst"], strict_ok["bin_24h"], strict_ok["bin_bbo"])
        self.assertTrue(ev_s["g4_pass"])
        self.assertTrue(ev_s["g5_pass"])
        self.assertTrue(ev_s["g5_strict_major_2bp"])

    def test_g6_l5_median_depth_and_thin5_rejection(self) -> None:
        pendle_obs = make_orderbook_rounds(l1_usd=100.0, l5_total_usd=400.0, rounds=5)
        res_pendle = compute_l5_metrics(pendle_obs)
        self.assertFalse(res_pendle["g6_pass"])
        self.assertEqual(res_pendle["g6_fail_reason"], "g6_med_min_l5_lt_5000")
        self.assertLess(res_pendle["med_min_l5_usd"], 5000.0)

        # Unsorted book inputs and 1 outlier round should be absorbed by median.
        rounds = make_orderbook_rounds(l1_usd=4_000.0, l5_total_usd=25_000.0, rounds=5)
        rounds[0]["b"].reverse()
        rounds[4] = {"b": [["10.0", "10.0"]], "a": [["10.01", "10.0"]]}
        res_deep = compute_l5_metrics(rounds)
        self.assertTrue(res_deep["g6_pass"])
        self.assertTrue(res_deep["g6_deep_20k"])
        self.assertGreater(res_deep["l5_to_t2000_clip"], 30.0)

        res_short = compute_l5_metrics(rounds[:2])
        self.assertFalse(res_short["g6_pass"])
        self.assertEqual(res_short["g6_fail_reason"], "g6_orderbook_rounds_lt_3")

    def test_g7_funding_rate_and_interval_hours(self) -> None:
        iotx = make_pair_records("IOTXUSDT", funding_rate=0.0001, funding_interval_hour=None, funding_interval_min=60)
        ev_iotx = evaluate_fast_gates("IOTXUSDT", iotx["byb_inst"], iotx["byb_tick"], iotx["bin_inst"], iotx["bin_24h"], iotx["bin_bbo"])
        self.assertFalse(ev_iotx["g7_pass"])
        self.assertEqual(ev_iotx["funding_interval_hours"], 1.0)
        self.assertIn("g7_funding_interval_lt_4h", ev_iotx["failed_gates"])

        high_fr = make_pair_records("HIGHFRUSDT", funding_rate=-0.0012, funding_interval_hour=8.0)
        ev_fr = evaluate_fast_gates("HIGHFRUSDT", high_fr["byb_inst"], high_fr["byb_tick"], high_fr["bin_inst"], high_fr["bin_24h"], high_fr["bin_bbo"])
        self.assertFalse(ev_fr["g7_pass"])
        self.assertIn("g7_abs_funding_gt_10bps", ev_fr["failed_gates"])

        ok_fr = make_pair_records("OKFRUSDT", funding_rate=0.0005, funding_interval_hour=None, funding_interval_min=240)
        ev_ok = evaluate_fast_gates("OKFRUSDT", ok_fr["byb_inst"], ok_fr["byb_tick"], ok_fr["bin_inst"], ok_fr["bin_24h"], ok_fr["bin_bbo"])
        self.assertTrue(ev_ok["g7_pass"])
        self.assertEqual(ev_ok["funding_interval_hours"], 4.0)

    def test_g8_reverse_klines_gk_sigma_and_24h_jump(self) -> None:
        self.assertEqual(garman_klass_var_bar(10.0, 10.0, 10.0, 10.0), 0.0)
        kl_rev = make_klines_bybit(ret_amp=0.004, phase=1, reverse_order=True)
        kl_fwd = list(reversed(kl_rev))
        m_rev = parse_klines_1h_metrics(kl_rev)
        m_fwd = parse_klines_1h_metrics(kl_fwd)
        self.assertEqual(m_rev["gk_sigma_1h_med_bps"], m_fwd["gk_sigma_1h_med_bps"])
        self.assertEqual(m_rev["max_abs_ret_24h_7d_pct"], m_fwd["max_abs_ret_24h_7d_pct"])
        self.assertTrue(m_rev["klines_complete"])

        btc_kl = parse_klines_1h_metrics(make_klines_bybit(ret_amp=0.003, phase=0))
        m3_med = m_rev["gk_sigma_1h_med_bps"]
        m3_map = {"ADAUSDT": m_rev["returns_by_ts"]}

        g8_ok = evaluate_g8(m_rev, m3_med, btc_kl["returns_by_ts"], m3_map, "NEWUSDT")
        self.assertTrue(g8_ok["g8_pass"])

        dead = parse_klines_1h_metrics(make_klines_bybit(ret_amp=0.0005, phase=2))
        g8_dead = evaluate_g8(dead, m3_med, btc_kl["returns_by_ts"], m3_map, "DEADUSDT")
        self.assertFalse(g8_dead["g8_pass"])
        self.assertIn("g8_gk_sigma_lt_0.45x_m3_med", g8_dead["g8_fail_reasons"])

        boom = parse_klines_1h_metrics(make_klines_bybit(ret_amp=0.004, phase=3, spike_pct=20.0))
        g8_boom = evaluate_g8(boom, m3_med, btc_kl["returns_by_ts"], m3_map, "BOOMUSDT")
        self.assertFalse(g8_boom["g8_pass"])
        self.assertIn("g8_max_24h_ret_ge_15pct", g8_boom["g8_fail_reasons"])

    def test_jacobi_eigensolver_and_neff_identities(self) -> None:
        eye4 = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]
        e_eye = jacobi_eigenvalues_symmetric(eye4)
        self.assertAlmostEqual(effective_rank_neff_eigen(e_eye), 4.0, places=9)

        rank1 = [[1.0 for _ in range(4)] for _ in range(4)]
        e_r1 = jacobi_eigenvalues_symmetric(rank1)
        self.assertAlmostEqual(e_r1[0], 4.0, places=9)
        self.assertAlmostEqual(sum(e_r1[1:]), 0.0, places=9)
        self.assertAlmostEqual(effective_rank_neff_eigen(e_r1), 1.0, places=9)

        rho = 0.5
        eq = [[1.0 if i == j else rho for j in range(4)] for i in range(4)]
        e_eq = jacobi_eigenvalues_symmetric(eq)
        expected_eigs = [1.0 + 3.0 * rho, 1.0 - rho, 1.0 - rho, 1.0 - rho]
        for got, exp in zip(e_eq, expected_eigs):
            self.assertAlmostEqual(got, exp, places=8)
        neff_eq = effective_rank_neff_eigen(e_eq)
        self.assertGreater(neff_eq, 1.0)
        self.assertLess(neff_eq, 4.0)

        # Dense 18x18 symmetric correlation matrix convergence and trace/Frobenius conservation
        n18 = 18
        dense18 = [
            [1.0 if i == j else (0.55 * math.cos(0.37 * (i - j)) + 0.15) for j in range(n18)]
            for i in range(n18)
        ]
        # Make strictly PSD via Gram matrix of normalized vectors + diagonal ridge
        vecs = [[math.sin((i + 1) * (k + 1) * 0.41) + 0.6 for k in range(6)] for i in range(n18)]
        norms = [math.sqrt(sum(v * v for v in vec)) for vec in vecs]
        dense18 = [
            [
                1.0 if i == j else 0.9 * sum(vecs[i][k] * vecs[j][k] for k in range(6)) / (norms[i] * norms[j])
                for j in range(n18)
            ]
            for i in range(n18)
        ]
        e18 = jacobi_eigenvalues_symmetric(dense18)
        self.assertAlmostEqual(sum(e18), float(n18), places=9)
        frob_sq = sum(dense18[i][j] ** 2 for i in range(n18) for j in range(n18))
        self.assertAlmostEqual(sum(lam * lam for lam in e18), frob_sq, places=7)
        neff18 = effective_rank_neff_eigen(e18)
        self.assertGreaterEqual(neff18, 1.0)
        self.assertLessEqual(neff18, float(n18))

    def test_zero_name_blacklist_invariance(self) -> None:
        names = ["EDENUSDT", "PENDLEUSDT", "ETHUSDT", "ZECUSDT", "IOTXUSDT", "FOOBARUSDT"]
        outcomes = []
        for nm in names:
            rec = make_pair_records(nm, mark_px=10.0, tick_byb=0.001, tick_bin=0.001)
            ev = evaluate_fast_gates(nm, rec["byb_inst"], rec["byb_tick"], rec["bin_inst"], rec["bin_24h"], rec["bin_bbo"])
            l5 = compute_l5_metrics(make_orderbook_rounds(l5_total_usd=25_000.0))
            kl = parse_klines_1h_metrics(make_klines_bybit(ret_amp=0.004, phase=1))
            g8 = evaluate_g8(kl, kl["gk_sigma_1h_med_bps"], kl["returns_by_ts"], {"ADAUSDT": kl["returns_by_ts"]}, nm)
            outcomes.append((ev["passed_fast_g1_g5_g7"], l5["g6_pass"], g8["g8_pass"], ev["failed_gates"]))
        for item in outcomes[1:]:
            self.assertEqual(item, outcomes[0])

    def test_verdicts_rankings_ws_cap_and_cli_selftest(self) -> None:
        self.assertEqual(classify_verdict(6), "GO_M4_HEAVY_CANDIDATE")
        self.assertEqual(classify_verdict(5), "PARTIAL_SMALL_POOL")
        self.assertEqual(classify_verdict(3), "PARTIAL_SMALL_POOL")
        self.assertEqual(classify_verdict(2), "NO_GO_EXCHANGE_BOTTLENECK")

        fx = build_selftest_fixture()
        rep = scanner.run_scan(
            fx["snapshots"],
            orderbook_rounds_map=fx["orderbook_rounds_map"],
            klines_map=fx["klines_map"],
            l5_rounds=5,
            l5_interval_s=0.0,
            source="unit_test_fixture",
        )
        self.assertEqual(rep["verdict"], "GO_M4_HEAVY_CANDIDATE")
        self.assertEqual(rep["n_new_pass"], 8)
        self.assertEqual(rep["k_budget_spent"], 0)
        self.assertEqual(rep["m_cum_research"], 413)
        self.assertFalse(rep["backtest_pnl_run"])
        self.assertEqual(rep["counts"]["m3_11_passed_count"], 11)
        m3_neff = rep["portfolio_comparisons"]["M3_11"]["n_eff_eigen"]
        m4_top6_neff = rep["portfolio_comparisons"]["M4_HEAVY_ORTHO_TOP6"]["n_eff_eigen"]
        self.assertGreater(m4_top6_neff, m3_neff)
        self.assertLessEqual(rep["portfolio_comparisons"]["M4_HEAVY_ORTHO_TOP6"]["ws_union_with_btc"], MAX_TRACKED_SYMS)
        self.assertTrue(rep["portfolio_comparisons"]["M4_HEAVY_ORTHO_TOP6"]["fits_max_tracked_syms_24"])

        # Subprocess --self-test with JSON & MD output check
        with tempfile.TemporaryDirectory() as td:
            out_json = Path(td) / "out.json"
            out_md = Path(td) / "out.md"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(RESEARCH_DIR / "lab_v43_m4_heavy_scan.py"),
                    "--self-test",
                    "--out-json",
                    str(out_json),
                    "--out-md",
                    str(out_md),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("VERDICT=GO_M4_HEAVY_CANDIDATE", proc.stdout)
            parsed = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(parsed["verdict"], "GO_M4_HEAVY_CANDIDATE")
            self.assertIn("LAB_V43_M4_HEAVY_UNIVERSE_SCAN_REPORT", out_md.read_text(encoding="utf-8"))
            self.assertNotIn(b"\r\n", out_json.read_bytes())
            self.assertNotIn(b"\r\n", out_md.read_bytes())

    def test_m5_mode_g3_g5_bybit_only_and_soft_g2(self) -> None:
        p = make_pair_records("SOL2USDT", mark_px=10.0, tick_byb=0.001, tick_bin=0.00015, qty_step_byb=0.1, qty_step_bin=1.2, min_notional_bin=20.0)
        args = ("SOL2USDT", p["byb_inst"], p["byb_tick"], p["bin_inst"], p["bin_24h"], p["bin_bbo"])
        ev_leg = evaluate_fast_gates(*args, mode="legacy-dual")
        self.assertFalse(ev_leg["g3_pass"] or ev_leg["g5_pass"])
        ev_m5 = evaluate_fast_gates(*args, mode="m5-heavy-bybit")
        self.assertTrue(ev_m5["g3_pass"] and ev_m5["g3_bybit_only_ok"] and not ev_m5["g3_dual_ok"])
        self.assertTrue(ev_m5["g5_pass"] and ev_m5["g5_bybit_only_ok"])
        self.assertEqual((ev_m5["min_notional_bin"], ev_m5["qty_step_usd_bin"]), (20.0, 12.0))
        for kw, flag, reason in [
            ({"tick_byb": 0.0002}, "g5_pass", "g5_tick_bps_byb_outside_0.5_4.0"),
            ({"tick_bin": 0.005}, "g5_pass", "g5_tick_bps_bin_oracle_gt_4.0"),
            ({"qty_step_byb": 0.6}, "g3_pass", "g3_qty_step_byb_usd_gt_5.50"),
        ]:
            bad = make_pair_records("BADUSDT", mark_px=10.0, **kw)
            ev_b = evaluate_fast_gates("BADUSDT", bad["byb_inst"], bad["byb_tick"], bad["bin_inst"], bad["bin_24h"], bad["bin_bbo"], mode="m5-heavy-bybit")
            self.assertFalse(ev_b[flag], reason)
            self.assertIn(reason, ev_b["failed_gates"])
        soft = make_pair_records("SOFTUSDT", vol24h_byb=12e6, vol24h_bin=30e6)
        ev_s = evaluate_fast_gates("SOFTUSDT", soft["byb_inst"], soft["byb_tick"], soft["bin_inst"], soft["bin_24h"], soft["bin_bbo"], mode="m5-heavy-bybit")
        self.assertTrue(not ev_s["g2_pass"] and ev_s["g2_soft_pass"] and ev_s["g2_soft_only"])

    def test_m5_mode_selector_cap_17_observe_fill_and_union_le_24(self) -> None:
        fx = build_selftest_fixture()
        rep = scanner.run_scan(fx["snapshots"], orderbook_rounds_map=fx["orderbook_rounds_map"], klines_map=fx["klines_map"], l5_rounds=5, l5_interval_s=0.0, source="m5_unit", mode="m5-heavy-bybit")
        m5 = rep["m5_selection"]
        self.assertEqual((rep["m_cum_research"], rep["k_budget_spent"], rep["verdict"]), (421, 0, "GO_M5_HEAVY_FULL_QUOTA"))
        self.assertLessEqual(len(m5["m5_heavy_final"]), 17)
        self.assertEqual((len(m5["m5_heavy_final"]), m5["observe_only_final"], len(m5["rust_feeder_union_24"])), (16, [], MAX_TRACKED_SYMS))
        self.assertTrue(rep["portfolio_comparisons"]["M5_HEAVY_FINAL"]["fits_max_tracked_syms_24"])

        base19 = {scanner.ORACLE_SYMBOL} | set(scanner.STANDARD_12) | set(scanner.EXTRA_6)
        snaps = {k: [x for x in v if x["symbol"] in base19 and x["symbol"] != "AAVEUSDT"] for k, v in fx["snapshots"].items() if k != "binance_exchange_info"}
        snaps["binance_exchange_info"] = {"symbols": [x for x in fx["snapshots"]["binance_exchange_info"]["symbols"] if x["symbol"] in base19 and x["symbol"] != "AAVEUSDT"]}
        ob2, kl2 = {k: v for k, v in fx["orderbook_rounds_map"].items() if k in base19}, {k: v for k, v in fx["klines_map"].items() if k in base19}
        for sym, rec, l5_u, fq in [
            ("AAVEUSDT", make_pair_records("AAVEUSDT", min_notional_bin=20.0), 25_000.0, 5),
            ("NEW1USDT", make_pair_records("NEW1USDT"), 70_000.0, 3), ("NEW2USDT", make_pair_records("NEW2USDT"), 60_000.0, 4),
            ("OBS1USDT", make_pair_records("OBS1USDT", vol24h_byb=12e6, vol24h_bin=30e6), 15_000.0, 5),
            ("OBS2USDT", make_pair_records("OBS2USDT", spread_byb_bps=4.5), 60_000.0, 6),
            ("OBS3USDT", make_pair_records("OBS3USDT", spread_byb_bps=4.5), 40_000.0, 6),
            ("OBS4USDT", make_pair_records("OBS4USDT", spread_byb_bps=4.5), 10_000.0, 6),
        ]:
            for k, rk in (("bybit_instruments", "byb_inst"), ("bybit_tickers", "byb_tick"), ("binance_ticker_24hr", "bin_24h"), ("binance_book_ticker", "bin_bbo")):
                snaps[k].append(rec[rk])
            snaps["binance_exchange_info"]["symbols"].append(rec["bin_inst"])
            ob2[sym], kl2[sym] = make_orderbook_rounds(l5_total_usd=l5_u), make_klines_bybit(ret_amp=0.004, phase=80, freq=fq)
        rep2 = scanner.run_scan(snaps, orderbook_rounds_map=ob2, klines_map=kl2, l5_rounds=5, l5_interval_s=0.0, source="m5_partial", mode="m5-heavy-bybit")
        m5_2 = rep2["m5_selection"]
        self.assertEqual(rep2["verdict"], "GO_M5_HEAVY_PARTIAL_PLUS_OBSERVE")
        self.assertTrue(m5_2["aave_audit"]["m5_core_pass"] and len(m5_2["m5_heavy_final"]) <= 17)
        self.assertEqual(m5_2["observe_only_final"], ["OBS1USDT", "OBS2USDT", "OBS3USDT"])
        self.assertEqual([r["grazed_gates"] for r in m5_2["observe_only_rows"]], [["G2_SOFT_ONLY"], ["G4"], ["G4"]])
        self.assertEqual(len(m5_2["rust_feeder_union_24"]), MAX_TRACKED_SYMS)
        self.assertTrue(base19.issubset(set(m5_2["rust_feeder_union_24"])))

        with tempfile.TemporaryDirectory() as td:
            oj, om = Path(td) / "m5.json", Path(td) / "m5.md"
            proc = subprocess.run([sys.executable, "-B", str(RESEARCH_DIR / "lab_v43_m4_heavy_scan.py"), "--self-test", "--mode", "m5-heavy-bybit", "--out-json", str(oj), "--out-md", str(om)], capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("VERDICT=GO_M5_HEAVY_FULL_QUOTA", proc.stdout)
            self.assertEqual(json.loads(oj.read_text(encoding="utf-8"))["scan_mode"], "m5-heavy-bybit")
            self.assertIn("LAB_V43_M5_HEAVY_WEEKDAY_SCAN_REPORT", om.read_text(encoding="utf-8"))
            self.assertLessEqual(len(om.read_bytes()), 24_576)
            self.assertTrue(b"\r\n" not in oj.read_bytes() and b"\r\n" not in om.read_bytes())


if __name__ == "__main__":
    unittest.main()
