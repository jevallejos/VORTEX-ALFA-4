"""Adversarial QA test suite for lab_exp05_m2l5 (5 pillars, stdlib-only)."""
from __future__ import annotations

import ast
import math
import os
import sys
import unittest

RESEARCH_DIR = os.path.dirname(os.path.abspath(__file__))
PKG_DIR = os.path.join(RESEARCH_DIR, "lab_exp05_m2l5")
RUNNER_PATH = os.path.join(RESEARCH_DIR, "lab_exp05_m2l5_runner.py")
TEST_PATH = os.path.abspath(__file__)

if RESEARCH_DIR not in sys.path:
    sys.path.insert(0, RESEARCH_DIR)

from lab_exp05_m2l5 import (
    CANDIDATE_IDS, DYN_CLEAN_14, E8, FSM_REL_BPS, FSM_TRIG_BPS,
    FSM_WARMUP_MIN, L5_CLEAN_13, THIN_5, UNIVERSE_18,
)
from lab_exp05_m2l5.loader_exp05_m2 import (
    ArmData, MarketSeries, OpenPosRec, TradeRec, make_synthetic_vault,
)
from lab_exp05_m2l5.mod_exp05_fsm import (
    NS_PER_MIN, build_symbol_fsm, eval_static_exp05, is_entry_blocked,
)
from lab_exp05_m2l5.mod_m2_universe_eval import compute_h43_09_metrics
from lab_exp05_m2l5.mod_stats_report import (
    MANDATORY_TAGS, check_finite_tree, render_markdown_report, t_crit_holm,
)
from lab_exp05_m2l5_runner import run_pipeline

PKG_FILES = (
    "__init__.py", "loader_exp05_m2.py", "mod_exp05_fsm.py",
    "mod_m2_universe_eval.py", "mod_stats_report.py",
)
LINE_LIMITS = {
    os.path.join(PKG_DIR, "__init__.py"): 40,
    os.path.join(PKG_DIR, "loader_exp05_m2.py"): 340,
    os.path.join(PKG_DIR, "mod_exp05_fsm.py"): 340,
    os.path.join(PKG_DIR, "mod_m2_universe_eval.py"): 340,
    os.path.join(PKG_DIR, "mod_stats_report.py"): 340,
    RUNNER_PATH: 280,
    TEST_PATH: 360,
}
INTERNAL_MODS = frozenset({
    "lab_exp05_m2l5", "loader_exp05_m2", "mod_exp05_fsm",
    "mod_m2_universe_eval", "mod_stats_report",
})
BANNED_MODS = frozenset({
    "urllib", "http", "socket", "subprocess", "ssl",
    "requests", "numpy", "pandas", "importlib",
})


def _source_files() -> tuple[str, ...]:
    return tuple(os.path.join(PKG_DIR, name) for name in PKG_FILES) + (RUNNER_PATH,)


def _forbidden_targets() -> tuple[str, ...]:
    return (
        "_".join(("lab", "v43", "antiliq")),
        "_".join(("lab", "v43", "iso", "deep")),
        "_".join(("lab", "fut01", "mtm", "cut")),
        "_".join(("CPE", "L1", "COLLAPSE")),
        "_".join(("CPE", "COMBO", "L1", "FLOW")),
        "_".join(("M3", "FAST", "DROP", "500", "15M")),
        "_".join(("M3", "SILENT", "GRINDER", "945")),
        "/".join(("src", "")),
        "/".join(("tests", "")),
        "/".join(("deploy", "")),
        "/".join(("target", "")),
        "/".join(("scripts", "tools")),
        "\\".join(("src", "")),
        "\\".join(("tests", "")),
        "\\".join(("deploy", "")),
        "".join(("Car", "go", ".")),
        "_".join(("web", "observatory")),
        "_".join(("live", "feeder", "bybit")),
        "_".join(("vortex", "alfa4", "telegram")),
    )


class TestLabExp05M2L5(unittest.TestCase):
    """Adversarial black-box verification of all 5 QA pillars."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.v421 = make_synthetic_vault("V421")
        cls.v5 = make_synthetic_vault("V5")
        cls.v41 = make_synthetic_vault("V41")
        cls.payload, cls.md_text = run_pipeline(cls.v421, cls.v5, cls.v41)

    def test_pillar1_ast_firewall_and_stdlib_only(self) -> None:
        actual_pkg_files = sorted(f for f in os.listdir(PKG_DIR) if f.endswith(".py"))
        self.assertEqual(actual_pkg_files, sorted(PKG_FILES))
        forbidden = _forbidden_targets()
        for path in _source_files():
            with open(path, "r", encoding="utf-8") as fh:
                src = fh.read()
            for token in forbidden:
                self.assertNotIn(token, src, f"Forbidden token {token!r} in {path}")
            tree = ast.parse(src, filename=path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        self.assertNotIn(top, BANNED_MODS, f"Banned import {top} in {path}")
                        self.assertTrue(
                            top in INTERNAL_MODS or top in sys.stdlib_module_names,
                            f"Non-stdlib import {top} in {path}",
                        )
                elif isinstance(node, ast.ImportFrom):
                    if node.level > 0:
                        if node.module:
                            top = node.module.split(".")[0]
                            self.assertIn(top, INTERNAL_MODS, f"Bad relative import {top}")
                    else:
                        self.assertIsNotNone(node.module)
                        top = node.module.split(".")[0]
                        self.assertNotIn(top, BANNED_MODS, f"Banned import {top} in {path}")
                        self.assertTrue(
                            top in INTERNAL_MODS or top in sys.stdlib_module_names,
                            f"Non-stdlib import {top} in {path}",
                        )
                elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    self.assertNotEqual(node.func.id, "__import__", f"Dynamic import in {path}")

    def test_pillar2_fsm_warmup_hysteresis_and_zero_lookahead(self) -> None:
        t0 = 1_760_000_000_000_000_000
        base = 10_000 * E8

        # Warmup (< 360 bars since p0) never blocks even on extreme swings.
        w_pulses = tuple(range(1, FSM_WARMUP_MIN + 1))
        w_ts = tuple(t0 + i * NS_PER_MIN for i in range(FSM_WARMUP_MIN))
        w_mids = tuple(
            base * 10 if i == 120 else (base // 10 if i == 240 else (base * 5 if i == 359 else base))
            for i in range(FSM_WARMUP_MIN)
        )
        w_tl = build_symbol_fsm(MarketSeries("TESTUSDT", w_pulses, w_ts, w_mids, (1000 * E8,) * FSM_WARMUP_MIN, 0))
        self.assertFalse(any(w_tl.short_blocked))
        self.assertFalse(any(w_tl.long_blocked))
        self.assertTrue(all(r is None for r in w_tl.ret_6h_bps))

        # Exact +-600 / +-300 bps trigger/release & hysteresis symmetry.
        n = 380
        pulses = tuple(range(1, n + 1))
        ts_ns = tuple(t0 + i * NS_PER_MIN for i in range(n))
        mids = [base] * n
        deltas_bps = {
            360: FSM_TRIG_BPS - 1,      # +599 -> not blocked
            361: FSM_TRIG_BPS,          # +600 -> short blocked
            362: FSM_REL_BPS + 1,       # +301 -> hysteresis holds short block
            363: FSM_REL_BPS,           # +300 -> short released
            364: -(FSM_TRIG_BPS - 1),   # -599 -> not blocked
            365: -FSM_TRIG_BPS,         # -600 -> long blocked
            366: -(FSM_REL_BPS + 1),    # -301 -> hysteresis holds long block
            367: -FSM_REL_BPS,          # -300 -> long released
        }
        for idx, bps in deltas_bps.items():
            mids[idx] = base + bps * E8
        tl = build_symbol_fsm(MarketSeries("HYSTUSDT", pulses, ts_ns, tuple(mids), (1000 * E8,) * n, 0))

        self.assertEqual((tl.short_blocked[360], tl.long_blocked[360], tl.ret_6h_bps[360]), (False, False, 599))
        self.assertEqual((tl.short_blocked[361], tl.long_blocked[361], tl.ret_6h_bps[361]), (True, False, 600))
        self.assertEqual((tl.short_blocked[362], tl.long_blocked[362], tl.ret_6h_bps[362]), (True, False, 301))
        self.assertEqual((tl.short_blocked[363], tl.long_blocked[363], tl.ret_6h_bps[363]), (False, False, 300))
        self.assertEqual((tl.long_blocked[364], tl.short_blocked[364], tl.ret_6h_bps[364]), (False, False, -599))
        self.assertEqual((tl.long_blocked[365], tl.short_blocked[365], tl.ret_6h_bps[365]), (True, False, -600))
        self.assertEqual((tl.long_blocked[366], tl.short_blocked[366], tl.ret_6h_bps[366]), (True, False, -301))
        self.assertEqual((tl.long_blocked[367], tl.short_blocked[367], tl.ret_6h_bps[367]), (False, False, -300))

        # Causal bar lookup <= entry_ts_ns (never peeks into future bar).
        self.assertEqual(is_entry_blocked(tl, ts_ns[0] - 1, "LONG"), (False, None))
        self.assertEqual(is_entry_blocked(tl, ts_ns[361], "SHORT"), (True, 600))
        self.assertEqual(is_entry_blocked(tl, ts_ns[362] + NS_PER_MIN - 1, "SHORT"), (True, 301))
        self.assertEqual(is_entry_blocked(tl, ts_ns[362] + NS_PER_MIN - 1, "LONG"), (False, 301))
        self.assertEqual(is_entry_blocked(tl, ts_ns[363], "SHORT"), (False, 300))
        self.assertEqual(is_entry_blocked(tl, ts_ns[366] + NS_PER_MIN - 1, "LONG"), (True, -301))
        self.assertEqual(is_entry_blocked(tl, ts_ns[367], "LONG"), (False, -300))

        # Zero-Lookahead Mutation Test: extreme 10x / 0.1x spikes strictly after t_k.
        for k in (361, 362, 365, 366):
            mut_mids = list(mids)
            for j in range(k + 1, n):
                mut_mids[j] = mids[j] * 10 if (j % 2 == 0) else max(1, mids[j] // 10)
            mut_tl = build_symbol_fsm(MarketSeries("HYSTUSDT", pulses, ts_ns, tuple(mut_mids), (1000 * E8,) * n, 0))
            self.assertEqual(mut_tl.short_blocked[: k + 1], tl.short_blocked[: k + 1])
            self.assertEqual(mut_tl.long_blocked[: k + 1], tl.long_blocked[: k + 1])
            self.assertEqual(mut_tl.ret_6h_bps[: k + 1], tl.ret_6h_bps[: k + 1])
            for side in ("LONG", "SHORT"):
                self.assertEqual(is_entry_blocked(mut_tl, ts_ns[k], side), is_entry_blocked(tl, ts_ns[k], side))
                self.assertEqual(
                    is_entry_blocked(mut_tl, ts_ns[k] + NS_PER_MIN - 1, side),
                    is_entry_blocked(tl, ts_ns[k] + NS_PER_MIN - 1, side),
                )

    def test_pillar3_conservation_manski_decomp_and_h43_09_math(self) -> None:
        p = self.payload
        self.assertEqual(p["max_abs_drift_e8"], 0)
        self.assertEqual(p["non_finite_float_count"], 0)

        dc = p["block1_v5_calibration"]["decomposition"]
        self.assertEqual(dc["decomposition_drift_e8"], 0)
        self.assertEqual(dc["delta_total_live_e8"], dc["delta_static_veto_e8"] + dc["delta_dynamic_slots_e8"])
        for seg in ("small", "large", "eden", "ex_eden", "strk", "ex_strk"):
            self.assertEqual(dc[seg]["delta_total_live_e8"], dc[seg]["delta_static_veto_e8"] + dc[seg]["delta_dynamic_slots_e8"])
        for a, b in (("small", "large"), ("eden", "ex_eden"), ("strk", "ex_strk")):
            for ck, tk in (("ctrl_e8", "ctrl_mtm_e8"), ("live_e8", "live_mtm_e8"), ("offline_e8", "offline_mtm_e8"), ("delta_total_live_e8", "delta_total_live_e8"), ("delta_static_veto_e8", "delta_static_veto_e8"), ("delta_dynamic_slots_e8", "delta_dynamic_slots_e8")):
                self.assertEqual(dc[a][ck] + dc[b][ck], dc[tk])

        b2 = p["block2_exp05_base"]
        self.assertEqual(b2["max_abs_drift_e8"], 0)
        b2_keys = (
            "base_rnet_e8", "base_upnl_e8", "base_mtm_e8", "delta_rnet_e8", "delta_upnl_e8",
            "delta_mtm_neu_e8", "cf_mtm_e8", "manski_opt_delta_e8", "trades_base",
            "trades_vetoed", "open_base", "open_vetoed", "liqs_base", "liqs_cf", "wins_base", "wins_vetoed",
        )
        for cand in b2["candidates"].values():
            pre, ov, tot, h1, h2 = cand["v421_pre_v5"], cand["v421_overlap_v5"], cand["v421_total"], cand["v421_h1"], cand["v421_h2"]
            for k in b2_keys:
                self.assertEqual(pre[k] + ov[k], tot[k])
                self.assertEqual(h1[k] + h2[k], tot[k])
            for ev_key in ("v421_pre_v5", "v421_overlap_v5", "v421_total", "v421_h1", "v421_h2", "v421_ref_total", "v41_total"):
                ev = cand[ev_key]
                self.assertLessEqual(ev["manski_pes_delta_e8"], ev["delta_mtm_neu_e8"])
                self.assertLessEqual(ev["delta_mtm_neu_e8"], ev["manski_opt_delta_e8"])

        b3 = p["block3_m2_universe"]
        self.assertEqual(b3["max_abs_drift_e8"], 0)
        w31 = b3["block3_1_v421_v41"]["windows"]
        for ck in w31["total"]:
            for k in ("mtm_raw_e8", "mtm_h43_09_real_e8", "rnet_e8", "rnet_h43_09_e8", "upnl_e8", "trades", "liqs"):
                self.assertEqual(w31["pre_v5"][ck][k] + w31["overlap_v5"][ck][k], w31["total"][ck][k])
                self.assertEqual(w31["h1"][ck][k] + w31["h2"][ck][k], w31["total"][ck][k])

        # Hand-test compute_h43_09_metrics: sub-1s cutoff (999 vs 1000) & exact integer clamp.
        t0 = 1_760_000_000_000_000_000
        mk_tr = lambda hm, pnl, ne8, l5: TradeRec(
            "A", "T100", "Small", "ADAUSDT", "LONG", t0, t0 + hm * 1_000_000,
            400, 401, pnl, ne8, ne8 // 5, False, pnl > 0, "TP", hm, l5, l5 // 5, 10,
        )
        trades = (
            mk_tr(999, 100_000_000, 200_000_000, 50_000_000),      # excluded <1s; clamped=25_000_000
            mk_tr(1000, 10_000_003, 300_000_000, 100_000_000),    # included; +3_333_334
            mk_tr(1000, -10_000_003, 300_000_000, 100_000_000),   # included; -3_333_334 (trunc toward 0)
            mk_tr(1200, 7_777_777, 300_000_000, 300_000_000),     # l5 == notional -> unclamped
            mk_tr(1500, 5_000_001, 300_000_000, 0),               # l5 == 0 -> clamped to 0
        )
        opens = (
            OpenPosRec("A", "T100", "Small", "ADAUSDT", "LONG", t0, 405, -2_000_005, 400_000_000, 80_000_000, 150_000_000),
        )  # clamped open: -(2_000_005 * 150_000_000 // 400_000_000) = -750_001
        arm = ArmData("A", ("T100",), {"T100": 100 * E8}, {"T100": "Small"}, trades, opens, {"T100": 112_777_778}, {"T100": -2_000_005}, {"T100": 110_777_773}, 0, {}, {})
        m = compute_h43_09_metrics(arm, frozenset({"ADAUSDT"}), 2.0)
        self.assertEqual(m["mtm_raw_e8"], 110_777_773)
        self.assertEqual(m["mtm_ex_sub1s_e8"], 10_777_773)
        self.assertEqual(m["mtm_l5_100_e8"], 25_000_000 + 7_777_777 - 750_001)
        self.assertEqual(m["mtm_h43_09_real_e8"], 7_777_777 - 750_001)
        self.assertIsInstance(m["mtm_h43_09_real_e8"], int)
        self.assertAlmostEqual(m["hold_lt_1s_pct"], 20.0)
        self.assertAlmostEqual(m["f_gt_l5_pct"], 80.0)

        # Verify Manski strict ordering on blocked open position.
        tl_blk = build_symbol_fsm(MarketSeries("ADAUSDT", tuple(range(1, 365)), tuple(t0 + i * NS_PER_MIN for i in range(364)), (100 * E8,) * 360 + (107 * E8,) * 4, (500 * E8,) * 364, 0))
        blk_arm = ArmData("B", ("T100",), {"T100": 100 * E8}, {"T100": "Small"}, (mk_tr(1500, 12 * E8, 100 * E8, 200 * E8),), (OpenPosRec("B", "T100", "Small", "ADAUSDT", "SHORT", t0 + 362 * NS_PER_MIN, 363, -4 * E8, 100 * E8, 20 * E8, 200 * E8),), {"T100": 12 * E8}, {"T100": -4 * E8}, {"T100": 8 * E8}, 0, {}, {})
        st = eval_static_exp05(blk_arm, {"ADAUSDT": tl_blk}, n_placebo=0)
        self.assertLess(st["manski_pes_delta_e8"], st["delta_mtm_neu_e8"])
        self.assertLess(st["delta_mtm_neu_e8"], st["manski_opt_delta_e8"])

    def test_pillar4_universe_holm_placebo_determinism_and_report_guard(self) -> None:
        self.assertEqual(L5_CLEAN_13 | THIN_5, UNIVERSE_18)
        self.assertEqual(len(L5_CLEAN_13 & THIN_5), 0)
        self.assertEqual(len(L5_CLEAN_13), 13)
        self.assertEqual(len(THIN_5), 5)
        self.assertEqual(len(DYN_CLEAN_14), 14)
        self.assertEqual(len(CANDIDATE_IDS), 6)

        inv_s2 = 1.0 / math.sqrt(2.0)
        for m_val, approx_z in {393: 4.2108, 399: 4.2142, 407: 4.2187, 413: 4.2220}.items():
            z = t_crit_holm(m_val, 0.01)
            self.assertAlmostEqual(z, approx_z, places=4)
            self.assertLessEqual(abs(math.erfc(z * inv_s2) - 0.01 / m_val), 1e-12)
        with self.assertRaises(ValueError):
            t_crit_holm(0)

        self.assertEqual(check_finite_tree(self.payload), 0)
        self.assertEqual(check_finite_tree({"a": [1.0, float("nan")], "b": (float("inf"), float("-inf"))}), 3)

        # Placebo 500x (seed=42) determinism across 2 independent pipeline runs.
        p2, md2 = run_pipeline(make_synthetic_vault("V421"), make_synthetic_vault("V5"), make_synthetic_vault("V41"))
        self.assertEqual(self.payload["block2_exp05_base"], p2["block2_exp05_base"])
        self.assertEqual(
            self.payload["block3_m2_universe"]["block3_1_v421_v41"]["placebo_500x"],
            p2["block3_m2_universe"]["block3_1_v421_v41"]["placebo_500x"],
        )
        self.assertEqual(self.md_text, md2)

        self.assertLessEqual(len(self.md_text.encode("utf-8")), 25600)
        for tag in MANDATORY_TAGS:
            self.assertIn(tag, self.md_text)

        bloated = dict(self.payload)
        bloated["provenance"] = [(f"fn_{i}", f"mod.py:{i}") for i in range(600)]
        bloated_md = render_markdown_report(bloated)
        self.assertLessEqual(len(bloated_md.encode("utf-8")), 25600)
        for tag in MANDATORY_TAGS:
            self.assertIn(tag, bloated_md)

    def test_pillar5_file_hygiene_gate(self) -> None:
        for path, max_lines in LINE_LIMITS.items():
            with open(path, "rb") as fh:
                raw = fh.read()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM found in {path}")
            self.assertNotIn(b"\r", raw, f"CR byte found in {path}")
            n_lines = len(raw.decode("utf-8").splitlines())
            self.assertLessEqual(n_lines, max_lines, f"{path} has {n_lines} > {max_lines} lines")

        for _, dirnames, _ in os.walk(RESEARCH_DIR):
            self.assertNotIn("__pycache__", dirnames)


if __name__ == "__main__":
    unittest.main()
