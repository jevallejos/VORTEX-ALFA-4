#!/usr/bin/env python3
"""Black-box adversarial QA test suite for VORTEX-ALFA-4.4 88.79h Forensic Delta Audit.

Verifies exact i128 E8 parity, E0>=E1>=E2 monotonicity, SRE cgroup v2 risk classification,
K=0 epistemic firewall, truncated JSONL tail tolerance, and 2x SHA-256 determinism.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from typing import Any

sys.dont_write_bytecode = True

RESEARCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = RESEARCH_DIR.parents[1]
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from audit_v431_88h_delta_runner import run_88h_delta_pipeline  # noqa: E402
from lab_v44_88h_delta import (  # noqa: E402
    MAX_REPORT_BYTES, MEMORY_HIGH_MIB, M_CUM_LIVE, NO_TOUCH_PROD_HOST,
    OFFICIAL_CUT_HOURS, T_CRIT_V4, eval_h43_09_e2_stress, sanitize_json,
)
from lab_v44_88h_delta.mod_sre_memstat import assess_memory_high_risk, parse_memory_stat_txt  # noqa: E402
from lab_v44_master42h.loader_42h import stream_jsonl_forensic  # noqa: E402

D88 = REPO_ROOT / "data_local" / "audit_v431_88h"
D63 = REPO_ROOT / "data_local" / "audit_v431_63h"
D42 = REPO_ROOT / "data_local" / "audit_v431_42h"
MEMSTAT_TXT = D88 / "sre_88h_memory_stat.txt"
HAS_REPORT_MOD = (RESEARCH_DIR / "lab_v44_88h_delta" / "mod_report_88h.py").is_file()


def _synthetic_memstat_txt(
    *, cur_b: int, high_b: int = 872_415_232, swap_b: int = 0, anon_b: int = 75_640_832,
    file_b: int = 649_003_008, inact_file_b: int = 648_822_784, slab_b: int = 19_618_952,
) -> str:
    """Build deterministic synthetic cgroup v2 memory.stat capture for adversarial testing."""
    return "\n".join([
        "=== SRE MEMORY.STAT & HARDWARE CHECK (SYNTHETIC) ===",
        "UTC: 2026-12-27 21:00:00 UTC",
        "PIDS_BEFORE: ENG=1001 WEB=1002 TG=1003",
        "CGROUP: /sys/fs/cgroup/system.slice/vortex-alfa4-168h.service",
        f"memory.current={cur_b}", f"memory.high={high_b}", "memory.max=1073741824",
        f"memory.swap.current={swap_b}",
        "--- memory.stat (key fields) ---",
        f"anon {anon_b}", f"file {file_b}", "kernel_stack 81920", "pagetables 397312",
        "sock 3997696", f"inactive_file {inact_file_b}", "active_file 4096", f"slab {slab_b}",
        "--- free -m ---",
        "               total        used        free      shared  buff/cache   available",
        "Mem:            1905         503          44           2        1419        1401",
        "Swap:           2047           0        2047",
        "--- df -h / ---",
        "Filesystem      Size  Used Avail Use% Mounted on",
        "/dev/root        19G  6.0G   13G  33% /",
        "--- ps RSS (KiB) ---",
        " 1001  3800  7960 319648 /bin/bash /home/ubuntu/vortex-alfa-4/deploy/v4/run_v4_168h.sh",
        "--- vault_v4_168h size ---",
        "620M\t/home/ubuntu/vortex-alfa-4/data_local/vault_v4_168h",
    ]) + "\n"


class TestAdversarialBlackBoxUnits(unittest.TestCase):
    """Fast deterministic unit & adversarial tests without vault reload."""

    def test_eval_h43_09_e2_stress_piecewise_and_guards(self) -> None:
        """Verify H43-09 piecewise slippage formula across all regimes, cap, and zero guards."""
        r, bps, slip, gt20, gt100 = eval_h43_09_e2_stress(200_000_000, 1_000_000_000)
        self.assertAlmostEqual(r, 0.20, places=6)
        self.assertEqual((bps, slip, gt20, gt100), (0.0, 0, False, False))

        r, bps, slip, gt20, gt100 = eval_h43_09_e2_stress(600_000_000, 1_000_000_000)
        self.assertAlmostEqual(r, 0.60, places=6)
        self.assertAlmostEqual(bps, 2.0, places=6)
        self.assertEqual((slip, gt20, gt100), (120_000, True, False))

        r, bps, slip, gt20, gt100 = eval_h43_09_e2_stress(1_000_000_000, 1_000_000_000)
        self.assertAlmostEqual(bps, 4.0, places=6)
        self.assertEqual((slip, gt20, gt100), (400_000, True, False))

        r, bps, slip, gt20, gt100 = eval_h43_09_e2_stress(2_000_000_000, 1_000_000_000)
        self.assertAlmostEqual(r, 2.0, places=6)
        self.assertAlmostEqual(bps, 25.0, places=6)
        self.assertEqual((slip, gt20, gt100), (5_000_000, True, True))

        r, bps, slip, gt20, gt100 = eval_h43_09_e2_stress(100_000_000_000, 1_000_000_000)
        self.assertEqual(bps, 500.0)
        self.assertEqual((slip, gt20, gt100), (5_000_000_000, True, True))

        for bad in ((0, 100), (-50, 100), (100, 0), (100, -10)):
            self.assertEqual(eval_h43_09_e2_stress(*bad), (0.0, 0.0, 0, False, False))

    def test_sanitize_json_rejects_nan_inf_and_invalid_types(self) -> None:
        """Verify sanitize_json fails closed on NaN, +Inf, -Inf, and unsupported types."""
        for bad_val in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError):
                sanitize_json({"nested": [1, {"x": bad_val}]})
        with self.assertRaises(TypeError):
            sanitize_json({"bad_set": {1, 2}})
        ok = {"a": 1, "b": 2.5, "c": [True, None, "ok"]}
        self.assertEqual(sanitize_json(ok), ok)

    def test_truncated_jsonl_tail_tolerance_vs_mid_corruption(self) -> None:
        """Verify stream_jsonl_forensic isolates trailing partial line vs mid-file corruption."""
        with tempfile.TemporaryDirectory() as td:
            p_tail = Path(td) / "tail_trunc.jsonl"
            p_tail.write_bytes(b'{"a":1}\n{"a":2}\n{"a":3, "trun')
            st_tail: dict[str, int] = {}
            rows_tail = [obj for obj, _ in stream_jsonl_forensic(p_tail, st_tail)]
            self.assertEqual(rows_tail, [{"a": 1}, {"a": 2}])
            self.assertEqual((st_tail["rows"], st_tail["trunc_tail"], st_tail["mid_bad"]), (2, 1, 0))

            p_mid = Path(td) / "mid_corrupt.jsonl"
            p_mid.write_bytes(b'{"a":1}\n{BROKEN_MID\n{"a":2}\n')
            st_mid: dict[str, int] = {}
            rows_mid = [obj for obj, _ in stream_jsonl_forensic(p_mid, st_mid)]
            self.assertEqual(rows_mid, [{"a": 1}, {"a": 2}])
            self.assertEqual((st_mid["rows"], st_mid["trunc_tail"], st_mid["mid_bad"]), (2, 0, 1))

    def test_sre_memstat_real_and_adversarial_classifier(self) -> None:
        """Verify real 88h memory.stat parsing and all adversarial SRE risk tiers."""
        mib = 1_048_576
        real = parse_memory_stat_txt(MEMSTAT_TXT.read_text(encoding="utf-8"))
        self.assertEqual(real["memory_swap_current_bytes"], 0)
        self.assertLess(real["memory_stat_mib"]["anon"], 100.0)
        self.assertGreater(real["memory_stat_mib"]["inactive_file"], 600.0)
        real_risk = assess_memory_high_risk(real, None)
        self.assertEqual(real_risk["risk_tier"], "LOW_RISK_CLEAN_PAGE_CACHE_DOMINATED")
        self.assertEqual(real_risk["expected_kernel_action_at_832mib"], "CLEAN_INACTIVE_FILE_RECLAIM_ZERO_SWAP_ZERO_THROTTLE")
        self.assertIsNone(real_risk["hours_until_page_cache_touches_high"])
        self.assertFalse(real_risk["reclaim_without_throttling_proven"])
        self.assertEqual(real_risk["epistemic_label"], "[MODEL_PROXY]")

        # Case 1: Swap > 0 -> CRITICAL_SWAP_OR_ANON_PRESSURE
        p_swap = parse_memory_stat_txt(_synthetic_memstat_txt(cur_b=714 * mib, swap_b=1_048_576))
        self.assertEqual(assess_memory_high_risk(p_swap)["risk_tier"], "CRITICAL_SWAP_OR_ANON_PRESSURE")

        # Case 2: anon >= 75% of MemoryHigh (832 MiB * 0.75 = 624 MiB) -> CRITICAL_SWAP_OR_ANON_PRESSURE
        p_anon_hi = parse_memory_stat_txt(_synthetic_memstat_txt(
            cur_b=750 * mib, swap_b=0, anon_b=630 * mib, file_b=100 * mib, inact_file_b=100 * mib,
        ))
        self.assertEqual(assess_memory_high_risk(p_anon_hi)["risk_tier"], "CRITICAL_SWAP_OR_ANON_PRESSURE")

        # Case 3: anon = 50% of MemoryHigh (416 MiB), swap=0 -> ELEVATED_ANON_USAGE
        p_anon_50 = parse_memory_stat_txt(_synthetic_memstat_txt(
            cur_b=750 * mib, swap_b=0, anon_b=416 * mib, file_b=310 * mib, inact_file_b=310 * mib,
        ))
        self.assertEqual(assess_memory_high_risk(p_anon_50)["risk_tier"], "ELEVATED_ANON_USAGE")

        # Case 4: Low reclaimable share (< 30%), low anon, swap=0 -> ELEVATED_ANON_USAGE
        p_low_recl = parse_memory_stat_txt(_synthetic_memstat_txt(
            cur_b=700 * mib, swap_b=0, anon_b=100 * mib, file_b=150 * mib, inact_file_b=150 * mib, slab_b=400 * mib,
        ))
        r_low_recl = assess_memory_high_risk(p_low_recl, {"vault_growth_mib_per_h": 6.0})
        self.assertEqual(r_low_recl["risk_tier"], "ELEVATED_ANON_USAGE")
        self.assertLess(r_low_recl["reclaimable_share_of_current_pct"], 30.0)
        self.assertAlmostEqual(r_low_recl["hours_until_page_cache_touches_high"], (MEMORY_HIGH_MIB - 700.0) / 6.0, places=2)


class TestLive88hDeltaPipelineDeterminismAndInvariants(unittest.TestCase):
    """End-to-end 2x SHA-256 determinism & forensic invariants on the frozen 88.79h vault."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.td1, cls.td2 = tempfile.TemporaryDirectory(), tempfile.TemporaryDirectory()
        j1, j2 = Path(cls.td1.name) / "delta_1.json", Path(cls.td2.name) / "delta_2.json"
        m1 = (Path(cls.td1.name) / "report_1.md") if HAS_REPORT_MOD else None
        m2 = (Path(cls.td2.name) / "report_2.md") if HAS_REPORT_MOD else None
        args = (
            D88 / "vault_v4_168h", D42 / "lab_v44_master42h_results.json",
            D63 / "lab_v44_master_63h_results.json", D88 / "lab_v44_master_88h_results.json",
            D63 / "lab_v44_pruning_audit_63h_results.json", D88 / "lab_v44_pruning_audit_88h_results.json",
            D88 / "lab_v44_r1_88h_results.json", D88 / "lab_v44_r2_88h_results.json", MEMSTAT_TXT,
        )
        cls.payload1, cls.sha_json_1, cls.sha_md_1 = run_88h_delta_pipeline(*args, j1, m1)
        cls.payload2, cls.sha_json_2, cls.sha_md_2 = run_88h_delta_pipeline(*args, j2, m2)
        cls.json_bytes_1, cls.json_bytes_2 = j1.read_bytes(), j2.read_bytes()
        cls.md_bytes_1 = m1.read_bytes() if m1 is not None else None
        cls.md_bytes_2 = m2.read_bytes() if m2 is not None else None

    @classmethod
    def tearDownClass(cls) -> None:
        cls.td1.cleanup()
        cls.td2.cleanup()

    def test_01_two_x_sha256_determinism_and_hygiene(self) -> None:
        """Verify bit-identical 2x SHA-256 JSON (and MD when report builder exists) with pure LF."""
        self.assertEqual(self.sha_json_1, self.sha_json_2)
        self.assertEqual(self.json_bytes_1, self.json_bytes_2)
        self.assertNotIn(b"\r\n", self.json_bytes_1)
        self.assertFalse(self.json_bytes_1.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(sanitize_json(self.payload1), self.payload2)
        json.loads(self.json_bytes_1.decode("utf-8"))
        if HAS_REPORT_MOD:
            self.assertIsNotNone(self.sha_md_1)
            self.assertEqual(self.sha_md_1, self.sha_md_2)
            self.assertEqual(self.md_bytes_1, self.md_bytes_2)
            assert self.md_bytes_1 is not None
            self.assertLessEqual(len(self.md_bytes_1), MAX_REPORT_BYTES)
            self.assertNotIn(b"\r\n", self.md_bytes_1)
            self.assertFalse(self.md_bytes_1.startswith(b"\xef\xbb\xbf"))

    def test_02_exact_i128_e8_parity_and_64_portfolio_reconciliation(self) -> None:
        """Verify 0-drift 64-portfolio accounting, TID-02, L2A+L2B 1:1, RC-01, and V4==V3 identity."""
        meta = self.payload1["meta"]
        self.assertEqual(meta["global_max_abs_drift_e8"], 0)
        self.assertEqual(meta["portfolios_reconciled"], 64)
        self.assertTrue(meta["exact_e8_64_pass"])
        self.assertEqual(meta["total_truncated_tail_lines"], 8)
        self.assertEqual(meta["corrupt_mid_lines_count"], 0)

        w3_npa = self.payload1["mod_w3_l2a_strk"]["new_prune_actions_63_to_88"]
        self.assertTrue(w3_npa["tid02_exact_1to1"])
        self.assertEqual(w3_npa["unmatched_count"], 0)
        self.assertTrue(w3_npa["sign_convention_verified"])

        m4 = self.payload1["mod_m4m_unfreeze_opta"]
        b_l2a = m4["deconfounding_m4manual_t2000"]["b_l2a_absence_vs_m4ref"]
        self.assertTrue(b_l2a["m4ref_l2a_plus_l2b_reconciles_1to1"])
        self.assertEqual(b_l2a["m4ref_l2a_total"]["count_4t"], 12)
        self.assertEqual(b_l2a["m4ref_l2b_chronic_separate"]["count_4t"], 8)
        self.assertEqual(b_l2a["m4ref_prune_emergency_total_4t"], 20)

        c27_28 = m4["m4manual_t2000_cycles_27_28"]
        self.assertTrue(c27_28["all_rc01_identities_exact"])
        self.assertEqual(c27_28["new_cycles_count"], 2)
        self.assertEqual(len(c27_28["cycles"]), 2)
        for cyc in c27_28["cycles"]:
            self.assertTrue(cyc["rc01_identity_exact"])
            self.assertEqual(cyc["rc01_diff_e8"], 0)

        v4v3 = m4["v4_vs_v3_and_sec33_dossier"]["v4_vs_v3_longitudinal"]
        self.assertTrue(v4v3["large_tiers_exact_identity"])
        self.assertEqual(v4v3["by_tier"]["Tier1000"]["diff_v4_minus_v3_e8"], 0)
        self.assertEqual(v4v3["by_tier"]["Tier2000"]["diff_v4_minus_v3_e8"], 0)

    def test_03_strict_monotonicity_e0_ge_e1_ge_e2(self) -> None:
        """Verify E0 >= E1 >= E2 and exact H43-09 slip parity on every event, leg, and aggregate."""
        w3 = self.payload1["mod_w3_l2a_strk"]
        npa = w3["new_prune_actions_63_to_88"]
        for key in ("L2A", "L2B", "combined"):
            agg = npa[key]
            self.assertGreaterEqual(agg["e0_e8"], agg["e1_e8"])
            self.assertGreaterEqual(agg["e1_e8"], agg["e2_e8"])
            self.assertTrue(agg["monotonic_e0_ge_e1_ge_e2"])
            self.assertEqual(agg["e1_e8"] - agg["e2_e8"], agg["slip_e8"])

        self.assertGreater(len(npa["itemized"]), 0)
        for ev in npa["itemized"]:
            self.assertGreaterEqual(ev["e0_e8"], ev["e1_e8"])
            self.assertGreaterEqual(ev["e1_e8"], ev["e2_e8"])
            self.assertTrue(ev["monotonic_e0_ge_e1_ge_e2"])
            _, _, slip_exp, _, _ = eval_h43_09_e2_stress(ev["exit_notional_e8"], ev["min_exit_l5_e8"])
            self.assertEqual(ev["e1_e8"] - ev["e2_e8"], ev["slip_e8"])
            self.assertEqual(ev["slip_e8"], slip_exp)

        w3_l5 = w3["wave3_e0_e1_e2_l5_stress"]
        self.assertTrue(w3_l5["monotonic_pass"])
        self.assertGreaterEqual(w3_l5["e0_e8"], w3_l5["e1_e8"])
        self.assertGreaterEqual(w3_l5["e1_e8"], w3_l5["e2_e8"])
        self.assertEqual(len(w3_l5["per_event"]), 8)
        for ev in w3_l5["per_event"]:
            self.assertGreaterEqual(ev["e0_e8"], ev["e1_e8"])
            self.assertGreaterEqual(ev["e1_e8"], ev["e2_e8"])
            self.assertTrue(ev["monotonic_e0_ge_e1_ge_e2"])
            _, _, slip_exp, _, _ = eval_h43_09_e2_stress(ev["exit_notional_e8"], ev["min_exit_l5_e8"])
            self.assertEqual(ev["e1_e8"] - ev["e2_e8"], ev["slip_e8"])
            self.assertEqual(ev["slip_e8"], slip_exp)

        fl = self.payload1["mod_m4m_unfreeze_opta"]["flush_l5_stress_e0_e1_e2_and_cf"]
        for key in ("cyc27", "cyc28", "combined"):
            agg = fl[key]
            self.assertGreaterEqual(agg["e0_e8"], agg["e1_e8"])
            self.assertGreaterEqual(agg["e1_e8"], agg["e2_e8"])
            self.assertTrue(agg["e0_ge_e1_ge_e2"])
            self.assertEqual(agg["e1_e8"] - agg["e2_e8"], agg["slip_e8"])
        for fld in ("e0_e8", "e1_e8", "e2_e8", "slip_e8", "legs_count"):
            self.assertEqual(fl["cyc27"][fld] + fl["cyc28"][fld], fl["combined"][fld])
        self.assertEqual(len(fl["legs"]), 8)
        for leg in fl["legs"]:
            self.assertGreaterEqual(leg["e0_e8"], leg["e1_e8"])
            self.assertGreaterEqual(leg["e1_e8"], leg["e2_e8"])
            self.assertTrue(leg["e0_ge_e1_ge_e2"])
            _, _, slip_exp, _, _ = eval_h43_09_e2_stress(leg["notional_e8"], leg["min_exit_l5_e8"])
            self.assertEqual(leg["e1_e8"] - leg["e2_e8"], leg["slip_e8"])
            self.assertEqual(leg["slip_e8"], slip_exp)

    def test_04_sre_live_88h_memstat_crosscheck_and_projections(self) -> None:
        """Verify live 88h cgroup memory.stat, ps cross-check, regime pulses, and 432h margins."""
        sre = self.payload1["mod_sre_memstat"]
        parsed = sre["cgroup_memory_stat_parsed"]
        self.assertEqual(parsed["memory_swap_current_bytes"], 0)
        self.assertLess(parsed["memory_stat_mib"]["anon"], 100.0)
        self.assertGreater(parsed["memory_stat_mib"]["inactive_file"], 600.0)
        risk = sre["memory_high_832_risk_assessment"]
        self.assertEqual(risk["risk_tier"], "LOW_RISK_CLEAN_PAGE_CACHE_DOMINATED")
        self.assertFalse(risk["reclaim_without_throttling_proven"])
        ols = sre["rss_series_ols_0_to_88h"]
        self.assertTrue(ols["ps_vs_series_crosscheck"]["exact_match"])
        self.assertTrue(ols["regime_1m_pulse_coverage"]["complete_0_to_max_pass"])
        self.assertEqual(ols["regime_1m_pulse_coverage"]["max_pulse_seq"], 5327)
        proj = sre["disk_and_ram_projections_168h_432h"]
        self.assertTrue(proj["disk_vault_and_root"]["safe_disk_margin_gt_10gib_at_432h"])
        for grp in ("ram_anon_cgroup", "ram_eng_plus_feed_rss"):
            for slope_k in ("full", "h2", "delta_63h_to_88h"):
                self.assertTrue(proj[grp][slope_k]["safe_under_memory_high_432h"])
                self.assertTrue(proj[grp][slope_k]["safe_under_memory_max_432h"])

    def test_05_epistemic_firewall_k0_and_falsified_lines_lock(self) -> None:
        """Verify K=0 budget, M_cum=344, t_crit=4.1806, 432h gate, n_eff<5, and zero reversal."""
        p = self.payload1
        self.assertEqual(p["k_budget_spent"], 0)
        self.assertEqual(p["m_cum_live"], M_CUM_LIVE)
        self.assertEqual(p["t_crit_v4"], T_CRIT_V4)
        self.assertIs(p["promotion_forbidden_lt_432h"], True)
        self.assertEqual(p["official_cut_hours"], OFFICIAL_CUT_HOURS)
        self.assertEqual(p["no_touch_production"], NO_TOUCH_PROD_HOST)
        neff = p["mod_w3_l2a_strk"]["n_eff_and_l2b_f08_update"]
        self.assertLess(neff["n_eff_88h"], 5)
        self.assertEqual(neff["status"], "UNDERPOWERED_N_EFF_LT_5")
        self.assertIs(p["mod_m4m_unfreeze_opta"]["falsified_lines_r1_r4_r5_check"]["any_reversal_sign"], False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
