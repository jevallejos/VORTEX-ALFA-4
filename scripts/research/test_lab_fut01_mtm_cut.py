"""Independent black-box adversarial QA suite for LAB-FUT-01."""
from __future__ import annotations

import ast
import contextlib
from dataclasses import asdict
import io
import math
from pathlib import Path
import sys
import unittest

_RESEARCH_DIR = Path(__file__).resolve().parent
if str(_RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(_RESEARCH_DIR))

from lab_fut01_mtm_cut import SCALE  # noqa: E402
from lab_fut01_mtm_cut.loader_fut01 import (  # noqa: E402
    PortfolioData, PositionRec, PulseRec, build_synthetic_bundle,
)
from lab_fut01_mtm_cut.mod_stats_falsifier import (  # noqa: E402
    count_non_finite, evaluate_corpus, run_placebo_500x, t_crit_holm,
)
from lab_fut01_mtm_cut.mod_surgical_engine import (  # noqa: E402
    calc_convex_l5_friction_e8, pos_mark_upnl_e8, simulate_portfolio,
)
import lab_fut01_mtm_cut_runner as runner  # noqa: E402

_PKG_DIR = _RESEARCH_DIR / "lab_fut01_mtm_cut"
_REPO_ROOT = _RESEARCH_DIR.parent.parent
_DEFAULT_MEDS = {"__GLOBAL__": (10_000 * SCALE, 10_000 * SCALE, 4 * SCALE)}


def _mk_pos(
    pid: str, sym: str, side: str, open_ts: int, close_ts: int, open_p: int, close_p: int,
    entry_px: int = 100 * SCALE, qty_e8: int = SCALE, real_pnl_e8: int = 0,
    exit_reason: str = "OPEN_EOF", margin_e8: int = 20 * SCALE,
) -> PositionRec:
    notl = (qty_e8 * entry_px) // SCALE
    dur_ms = max(0, (close_ts - open_ts) * 1000) if close_ts >= 0 else 0
    return PositionRec(
        pid, sym, side, open_ts, close_ts, open_p, close_p, entry_px, qty_e8,
        notl, margin_e8, 0, real_pnl_e8, 0, exit_reason, dur_ms, 0 <= dur_ms < 1000 and close_ts >= 0,
    )


def _build_consistent_pf(
    pulse_times: list[tuple[int, int]], positions: list[PositionRec],
    marks_by_pulse: dict[int, dict[str, int]], w_0_e8: int = 1000 * SCALE,
) -> PortfolioData:
    g_med = _DEFAULT_MEDS["__GLOBAL__"]
    mkt: dict[int, dict[str, tuple[int, int, int, int]]] = {}
    last_px: dict[str, int] = {}
    pulses: list[PulseRec] = []
    for p, ts_s in pulse_times:
        last_px.update(marks_by_pulse.get(p, {}))
        mkt[p] = {sym: (px, *g_med) for sym, px in last_px.items()}
        realized = w_0_e8 + sum(
            pos.real_net_pnl_e8 for pos in positions if pos.close_ts_s != -1 and pos.close_ts_s <= ts_s
        )
        upnl = sum(
            pos_mark_upnl_e8(pos, last_px.get(pos.symbol, pos.entry_price_e8))
            for pos in positions
            if pos.open_ts_s <= ts_s and (pos.close_ts_s == -1 or pos.close_ts_s > ts_s)
        )
        pulses.append(PulseRec(p, ts_s, realized, 0, upnl, realized + upnl, 0))
    last_p = pulse_times[-1][0]
    final_pos = [
        PositionRec(
            pos.pos_id, pos.symbol, pos.side, pos.open_ts_s, -1, pos.open_pulse, -1,
            pos.entry_price_e8, pos.qty_e8, pos.notional_e8, pos.margin_e8, pos.entry_fee_e8, 0,
            pos_mark_upnl_e8(pos, mkt.get(last_p, {}).get(pos.symbol, (pos.entry_price_e8,))[0]),
            "OPEN_EOF", pos.duration_ms, False,
        ) if pos.close_ts_s == -1 else pos
        for pos in positions
    ]
    return PortfolioData(
        "SYNTH_QA", "QA_ARM", "Tier1000", w_0_e8, False, pulses, final_pos,
        [], "[TEST_FIXTURE]", False, 150, 300, mkt, _DEFAULT_MEDS,
    )


def _forbidden_track_ab_tokens() -> tuple[str, ...]:
    return (
        "lab_v43_" + "antiliq",
        "lab_v43_" + "iso_deep",
        "LAB_V43_" + "ANTILIQ",
        "LAB_V43_" + "ISO_DEEP",
        "CPE_" + "L1_COLLAPSE",
        "CPE_" + "COMBO_L1_FLOW",
        "M3_" + "FAST_DROP_500_15M",
        "M3_" + "SILENT_GRINDER_945",
    )


class TestLabFut01MtmCut(unittest.TestCase):
    """Nine independent black-box adversarial QA gates for LAB-FUT-01."""

    def test_ast_firewall_pure_stdlib_zero_network(self) -> None:
        files = sorted(_PKG_DIR.glob("*.py")) + [_RESEARCH_DIR / "lab_fut01_mtm_cut_runner.py"]
        self.assertEqual(len(files), 6)
        allowed = sys.stdlib_module_names | {"lab_fut01_mtm_cut"}
        banned = {
            "socket", "ssl", "http", "urllib", "ftplib", "smtplib", "poplib", "imaplib",
            "telnetlib", "xmlrpc", "subprocess", "urllib3", "requests", "numpy", "pandas", "scipy",
        }
        forbidden = _forbidden_track_ab_tokens()
        for fp in files:
            src = fp.read_text(encoding="utf-8")
            tree = ast.parse(src, filename=str(fp))
            for tok in forbidden:
                self.assertNotIn(tok, src, f"{fp.name} leaked {tok}")
            for node in ast.walk(tree):
                tops: list[str] = []
                if isinstance(node, ast.Import):
                    tops = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    if node.level > 0:
                        self.assertEqual(fp.parent, _PKG_DIR)
                    elif node.module:
                        tops = [node.module.split(".")[0]]
                for top in tops:
                    self.assertIn(top, allowed)
                    self.assertNotIn(top, banned)
                txt = (
                    node.id if isinstance(node, ast.Name)
                    else node.attr if isinstance(node, ast.Attribute)
                    else node.value if isinstance(node, ast.Constant) and isinstance(node.value, str)
                    else ""
                )
                for tok in forbidden:
                    self.assertNotIn(tok, txt)
        doc = _REPO_ROOT / "DOCS" / "LAB_FUT01_MTM_SURGICAL_CUT_REPORT.md"
        if doc.is_file():
            raw = doc.read_bytes()
            self.assertLessEqual(len(raw), 25600)
            txt = raw.decode("utf-8")
            for tok in forbidden:
                self.assertNotIn(tok, txt)

    def test_e8_conservation_multi_cycle_debt_and_vault_lock(self) -> None:
        w0 = 1000 * SCALE
        pts = [(p, p * 60) for p in range(1, 101)]
        marks = {1: {"BTCUSDT": 90 * SCALE, "ETHUSDT": 105 * SCALE}}
        pos = [
            _mk_pos("win1", "BTCUSDT", "LONG", 60, 300, 1, 5, real_pnl_e8=5 * SCALE, exit_reason="TakeProfit"),
            _mk_pos("liq1", "BTCUSDT", "LONG", 360, 600, 6, 10, real_pnl_e8=-50 * SCALE, exit_reason="IsolatedLiquidation"),
            _mk_pos("win2", "BTCUSDT", "LONG", 660, 2100, 11, 35, real_pnl_e8=75 * SCALE, exit_reason="TakeProfit"),
            _mk_pos("red1", "BTCUSDT", "LONG", 120, 5400, 2, 90, real_pnl_e8=-15 * SCALE, exit_reason="StopLoss"),
            _mk_pos("red2", "ETHUSDT", "SHORT", 2160, -1, 36, -1),
            _mk_pos("win3", "BTCUSDT", "LONG", 2400, 4200, 40, 70, real_pnl_e8=45 * SCALE, exit_reason="TakeProfit"),
        ]
        pf = _build_consistent_pf(pts, pos, marks, w_0_e8=w0)
        ctrl = simulate_portfolio(pf, "CTRL_HOLD", 100, cooldown="KEEP_30M")
        sim_mid = simulate_portfolio(pf, "POL_B2_RED_30M", 100, cooldown="KEEP_30M", pulse_window=(1, 45))
        sim = simulate_portfolio(pf, "POL_B2_RED_30M", 100, cooldown="KEEP_30M")
        self.assertEqual(sim_mid.n_cuts, 1)
        self.assertGreater(sim_mid.end_op_wallet_e8, w0)
        self.assertEqual(sim_mid.end_vault_locked_e8, 0)
        self.assertEqual((sim.n_liqs, sim.n_cuts, sim.end_op_wallet_e8, sim.max_abs_drift_e8), (1, 2, w0, 0))
        self.assertGreater(sim.end_vault_locked_e8, 0)
        self.assertEqual(sim.end_op_wallet_e8 + sim.end_vault_locked_e8 - w0, sim.end_realized_net_e8)
        self.assertEqual(sum(d.delta_neu_e8 for d in sim.cut_details), sim.end_mtm_e8 - ctrl.end_mtm_e8)

    def test_hwm_ratchet_anti_f10(self) -> None:
        w0 = 1000 * SCALE
        pts = [(p, p * 60) for p in range(1, 111)]
        marks = {1: {"BTCUSDT": 95 * SCALE, "ETHUSDT": 95 * SCALE}}
        pos = [
            _mk_pos("red1", "BTCUSDT", "LONG", 60, -1, 1, -1),
            _mk_pos("win1", "BTCUSDT", "LONG", 120, 2100, 2, 35, real_pnl_e8=35 * SCALE, exit_reason="TakeProfit"),
            _mk_pos("red2", "ETHUSDT", "LONG", 1800, -1, 30, -1),
            _mk_pos("loss1", "BTCUSDT", "LONG", 2160, 2400, 36, 40, real_pnl_e8=-40 * SCALE, exit_reason="StopLoss"),
            _mk_pos("win2", "BTCUSDT", "LONG", 2460, 4200, 41, 70, real_pnl_e8=55 * SCALE, exit_reason="TakeProfit"),
            _mk_pos("win3", "BTCUSDT", "LONG", 4300, 5400, 72, 90, real_pnl_e8=20 * SCALE, exit_reason="TakeProfit"),
        ]
        pf = _build_consistent_pf(pts, pos, marks, w_0_e8=w0)
        s_c1 = simulate_portfolio(pf, "POL_B2_RED_30M", 200, pulse_window=(1, 38))
        s_dd = simulate_portfolio(pf, "POL_B2_RED_30M", 200, pulse_window=(1, 45))
        s_mid = simulate_portfolio(pf, "POL_B2_RED_30M", 200, pulse_window=(1, 80))
        s_full = simulate_portfolio(pf, "POL_B2_RED_30M", 200)
        self.assertEqual(s_c1.n_cuts, 1)
        self.assertLess(s_dd.end_mtm_e8, w0)
        self.assertGreater(s_c1.final_w_cycle_e8, (w0 * 10200) // 10000)
        self.assertGreater(s_mid.end_mtm_e8, (w0 * 10200) // 10000)
        self.assertEqual(s_mid.n_cuts, 1)
        self.assertEqual([d.cut_pulse for d in s_full.cut_details], [35, 90])
        self.assertGreaterEqual(s_c1.final_w_cycle_e8, w0)
        self.assertEqual(s_dd.final_w_cycle_e8, s_c1.final_w_cycle_e8)
        self.assertEqual(s_mid.final_w_cycle_e8, s_c1.final_w_cycle_e8)
        self.assertGreater(s_full.final_w_cycle_e8, s_c1.final_w_cycle_e8)

    def test_baby_immunity_and_zero_green_cuts(self) -> None:
        pts = [(p, p * 60) for p in range(1, 131)]
        marks = {
            1: {"BTCUSDT": 100 * SCALE, "ETHUSDT": 99 * SCALE, "SOLUSDT": 99 * SCALE, "XRPUSDT": 99 * SCALE},
            121: {"BTCUSDT": 105 * SCALE},
        }
        t_cross = 121 * 60
        pos = [
            _mk_pos("win0", "BTCUSDT", "LONG", 60, t_cross, 1, 121, real_pnl_e8=50 * SCALE, exit_reason="TakeProfit"),
            _mk_pos("green", "BTCUSDT", "LONG", t_cross - 7200, -1, 1, -1),
            _mk_pos("baby", "ETHUSDT", "LONG", t_cross - 1799, -1, 92, -1),
            _mk_pos("mid", "SOLUSDT", "LONG", t_cross - 1800, -1, 91, -1),
            _mk_pos("mature", "XRPUSDT", "LONG", t_cross - 3600, -1, 61, -1),
        ]
        pf = _build_consistent_pf(pts, pos, marks, w_0_e8=1000 * SCALE)
        b1 = simulate_portfolio(pf, "POL_B1_RED_60M", 100)
        b2 = simulate_portfolio(pf, "POL_B2_RED_30M", 100)
        pa = simulate_portfolio(pf, "POL_A_FULL", 100)
        self.assertEqual({d.pos_id for d in b1.cut_details}, {"mature"})
        self.assertEqual({d.pos_id for d in b2.cut_details}, {"mid", "mature"})
        self.assertEqual({d.pos_id for d in pa.cut_details}, {"green", "baby", "mid", "mature"})

    def test_anti_mirage_cash_lock(self) -> None:
        l_red = 10 * SCALE
        c_sweep = calc_convex_l5_friction_e8("BTCUSDT", "LONG", 90 * SCALE, 10_000 * SCALE, 4 * SCALE, "L5_Base")[0]
        pts = [(p, p * 60) for p in range(1, 70)]
        marks = {1: {"BTCUSDT": 90 * SCALE, "ETHUSDT": 100 * SCALE}, 61: {"ETHUSDT": 120 * SCALE}}
        for bump, exp_cuts, exp_coma in ((0, 0, True), (1, 1, False)):
            pos = [
                _mk_pos("win0", "BTCUSDT", "LONG", 60, 120, 1, 2, real_pnl_e8=l_red + c_sweep + bump, exit_reason="TakeProfit"),
                _mk_pos("mature_red", "BTCUSDT", "LONG", 60, -1, 1, -1),
                _mk_pos("green_baby", "ETHUSDT", "LONG", 3540, -1, 59, -1),
            ]
            pf = _build_consistent_pf(pts, pos, marks, w_0_e8=1000 * SCALE)
            for pol in ("POL_B1_RED_60M", "POL_B2_RED_30M"):
                sim = simulate_portfolio(pf, pol, 150)
                self.assertEqual(sim.n_cuts, exp_cuts)
                self.assertIs(sim.cold_start_coma, exp_coma)

    def test_closed_form_l5_holm_and_manski(self) -> None:
        l5, spr = 100 * SCALE, 4 * SCALE
        expected = [
            ("BTCUSDT", 50 * SCALE, "L5_Base", 50_000_000, 875_000_000, 4_375_000),
            ("BTCUSDT", 50 * SCALE, "L5_Stress_25", 50_000_000, 1_875_000_000, 9_375_000),
            ("EDENUSDT", 50 * SCALE, "L5_Stress_25", 50_000_000, 3_375_000_000, 16_875_000),
            ("EDENUSDT", 50 * SCALE, "L5_Hard_50", 50_000_000, 5_875_000_000, 29_375_000),
            ("BTCUSDT", 250 * SCALE, "L5_Base", 250_000_000, 3_250_000_000, 81_250_000),
            ("BTCUSDT", 250 * SCALE, "L5_Stress_25", 250_000_000, 4_250_000_000, 106_250_000),
            ("EDENUSDT", 250 * SCALE, "L5_Stress_25", 250_000_000, 5_750_000_000, 143_750_000),
            ("BTCUSDT", 250 * SCALE, "L5_Hard_50", 250_000_000, 8_250_000_000, 206_250_000),
        ]
        for sym, notl, reg, exp_rho, exp_bps, exp_cost in expected:
            self.assertEqual(calc_convex_l5_friction_e8(sym, "LONG", notl, l5, spr, reg), (exp_cost, exp_bps, exp_rho))
        with self.assertRaises(ValueError):
            calc_convex_l5_friction_e8("BTCUSDT", "LONG", 50 * SCALE, l5, spr, "BAD_REGIME")
        zs = [t_crit_holm(m, 0.01) for m in (393, 399, 407)]
        for m, z in zip((393, 399, 407), zs):
            self.assertLess(abs(math.erfc(z / math.sqrt(2.0)) - 0.01 / m), 1e-12)
        self.assertTrue(zs[0] < zs[1] < zs[2])
        bundle = build_synthetic_bundle()
        ev = evaluate_corpus("V5_62H_EXP05", bundle.corpora["V5_62H_EXP05"], None, True)
        for cand in ev["candidates"].values():
            p, n, o = cand["manski_e8"]
            self.assertLessEqual(p, n)
            self.assertLessEqual(n, o)
            self.assertGreater(cand["l5_base"]["eof_censored_cnt"], 0)

    def test_zero_lookahead_future_mutation(self) -> None:
        pf_a = build_synthetic_bundle().corpora["V5_62H_EXP05"][0]
        for pol in ("POL_B1_RED_60M", "POL_B2_RED_30M", "POL_A_FULL"):
            sim_a = simulate_portfolio(pf_a, pol, 100)
            self.assertGreater(sim_a.n_cuts, 0)
            cut_p = sim_a.cut_details[0].cut_pulse
            cut_idx = next(i for i, pr in enumerate(pf_a.pulses) if pr.pulse == cut_p)
            cut_ts = pf_a.pulses[cut_idx].ts_s
            mut_pulses = [
                pr if pr.pulse <= cut_p else PulseRec(
                    pr.pulse, pr.ts_s, pr.op_wallet_e8 * 10, pr.vault_locked_e8 + 99 * SCALE,
                    -pr.open_upnl_e8 * 10, pr.op_wallet_e8 * 10 + 99 * SCALE - pr.open_upnl_e8 * 10, 0,
                ) for pr in pf_a.pulses
            ]
            mut_mkt = {
                p: (row if p <= cut_p else {s: (v[0] * 10, v[1], v[2], v[3]) for s, v in row.items()})
                for p, row in pf_a.market_by_pulse.items()
            }
            mut_pos = [
                pos if (pos.close_ts_s != -1 and pos.close_ts_s <= cut_ts) else PositionRec(
                    pos.pos_id, pos.symbol, pos.side, pos.open_ts_s,
                    (cut_ts + 180 if pos.close_ts_s == -1 else pos.close_ts_s + 60),
                    pos.open_pulse, (cut_p + 3 if pos.close_pulse == -1 else pos.close_pulse + 1),
                    pos.entry_price_e8, pos.qty_e8, pos.notional_e8, pos.margin_e8, pos.entry_fee_e8,
                    -pos.real_net_pnl_e8 * 10 - 5 * SCALE, -pos.eof_upnl_e8 * 10,
                    "IsolatedLiquidation", pos.duration_ms + 60_000, pos.is_sub1s,
                ) for pos in pf_a.positions
            ] + [_mk_pos("fut_new", "BTCUSDT", "LONG", cut_ts + 60, cut_ts + 120, cut_p + 1, cut_p + 2, real_pnl_e8=-99 * SCALE, exit_reason="StopLoss")]
            mut_veto = [v for v in pf_a.slot_veto_pulses if v <= cut_p] + [cut_p + 1, cut_p + 2]
            pf_b = PortfolioData(
                pf_a.corpus_id, pf_a.arm, pf_a.tier, pf_a.w_0_e8, pf_a.is_small, mut_pulses, mut_pos,
                mut_veto, pf_a.l5_proxy_tag, pf_a.entry_fee_booked_at_open,
                pf_a.median_tp_roi_bps, pf_a.median_trade_dur_s, mut_mkt, pf_a.l5_medians,
            )
            sim_b = simulate_portfolio(pf_b, pol, 100)
            self.assertEqual(sim_a.cut_details[0].cut_pulse, sim_b.cut_details[0].cut_pulse)
            self.assertEqual(sim_a.cut_details[0].cut_net_e8, sim_b.cut_details[0].cut_net_e8)
            self.assertEqual(sim_a.cut_details[0].friction_e8, sim_b.cut_details[0].friction_e8)
            self.assertEqual(sim_a.equity_curve_e8[: cut_idx + 1], sim_b.equity_curve_e8[: cut_idx + 1])

    def test_placebo_500x_determinism_and_cd_4h_boundary(self) -> None:
        pfs = build_synthetic_bundle().corpora["V5_62H_EXP05"]
        sims = [simulate_portfolio(pf, "POL_B1_RED_60M", 100, collect_placebo=True) for pf in pfs]
        pl1 = run_placebo_500x(pfs, sims, "POL_B1_RED_60M", seed=42)
        pl2 = run_placebo_500x(pfs, sims, "POL_B1_RED_60M", seed=42)
        self.assertEqual(pl1, pl2)
        self.assertEqual(pl1["n_runs"], 500)
        self.assertGreater(pl1["total_cuts"], 0)
        t_cut = 3660
        pts = [(1, 60), (2, 1800), (3, t_cut), (4, t_cut + 60), (5, t_cut + 14399), (6, t_cut + 14400), (7, t_cut + 14460), (8, t_cut + 14520)]
        pos = [
            _mk_pos("win0", "BTCUSDT", "LONG", 60, t_cut, 1, 3, real_pnl_e8=50 * SCALE, exit_reason="TakeProfit"),
            _mk_pos("cut_long", "BTCUSDT", "LONG", 60, -1, 1, -1),
            _mk_pos("opp_60", "BTCUSDT", "SHORT", t_cut + 60, t_cut + 14460, 4, 7, real_pnl_e8=30 * SCALE, exit_reason="TakeProfit"),
            _mk_pos("supp_14399", "BTCUSDT", "LONG", t_cut + 14399, t_cut + 14460, 5, 7, real_pnl_e8=50 * SCALE, exit_reason="TakeProfit"),
            _mk_pos("allow_14400", "BTCUSDT", "LONG", t_cut + 14400, t_cut + 14520, 6, 8, real_pnl_e8=70 * SCALE, exit_reason="TakeProfit"),
        ]
        pf = _build_consistent_pf(pts, pos, {1: {"BTCUSDT": 90 * SCALE}}, w_0_e8=1000 * SCALE)
        s_keep = simulate_portfolio(pf, "POL_B1_RED_60M", 100, cooldown="KEEP_30M")
        s_cd4h = simulate_portfolio(pf, "POL_B1_RED_60M", 100, cooldown="CD_4H")
        self.assertEqual(s_keep.end_realized_net_e8 - s_cd4h.end_realized_net_e8, 50 * SCALE)
        self.assertEqual(s_keep.end_mtm_e8 - s_cd4h.end_mtm_e8, 50 * SCALE)

    def test_hygiene_and_self_test_runner(self) -> None:
        limits = {
            _PKG_DIR / "__init__.py": 40, _PKG_DIR / "loader_fut01.py": 340,
            _PKG_DIR / "mod_surgical_engine.py": 340, _PKG_DIR / "mod_stats_falsifier.py": 340,
            _PKG_DIR / "mod_report_fut01.py": 340, _RESEARCH_DIR / "lab_fut01_mtm_cut_runner.py": 280,
            Path(__file__).resolve(): 360,
        }
        for fp, max_lines in limits.items():
            raw = fp.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM in {fp.name}")
            self.assertNotIn(b"\r", raw, f"CR in {fp.name}")
            self.assertLessEqual(len(raw.decode("utf-8").splitlines()), max_lines, fp.name)
        self.assertEqual(list(_RESEARCH_DIR.rglob("__pycache__")), [])
        self.assertEqual(count_non_finite({"a": 1.0, "b": [2.5, 3]}), 0)
        self.assertEqual(count_non_finite({"nan": float("nan"), "inf": [float("inf"), -float("inf")]}), 3)
        self.assertEqual(count_non_finite(asdict(build_synthetic_bundle())), 0)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = runner.main(["--self-test"])
        self.assertEqual(rc, 0)
        self.assertIn("SELF_TEST_EXIT=0", buf.getvalue())
        self.assertEqual(list(_RESEARCH_DIR.rglob("__pycache__")), [])


if __name__ == "__main__":
    unittest.main()
