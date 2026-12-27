"""Adversarial Black-Box Deterministic QA Suite for VORTEX-ALFA-4.4 Lab Vault 1/5 WIN."""

from __future__ import annotations

import json
import math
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

from lab_v44_vault15_simple import (  # noqa: E402
    E8,
    K_BUDGET_SPENT,
    MANUAL_ARMS,
    MAX_REPORT_BYTES,
    M_CUM_LIVE,
    OFFICIAL_CUT_HOURS,
    PROD_HOST_NO_TOUCH,
    T_CRIT_V4,
    THIN_SYMBOLS,
    TIERS,
    sanitize_json,
)
from lab_v44_vault15_simple.mod_sim_vault15 import (  # noqa: E402
    V15_RULES,
    apply_vault15_step,
    simulate_synthetic_ledger,
)
from lab_v44_vault15_simple.mod_stats_benchmarks import (  # noqa: E402
    hourly_returns_from_curve,
    newey_west_tstat_lag,
)
from lab_v44_vault15_simple.mod_stream_ledger import read_jsonl_safe  # noqa: E402
from lab_v44_vault15_simple_runner import run_pipeline  # noqa: E402

VAULT_90H_DIR = REPO_ROOT / "data_local" / "audit_v431_90h" / "vault_v4_168h"


def _reject_non_finite_json(token: str) -> Any:
    raise ValueError(f"Non-finite JSON constant detected: {token}")


class TestVault15PureUnit(unittest.TestCase):
    """Pure deterministic synthetic & analytical unit tests (zero I/O)."""

    def test_01_exact_i128_e8_conservation_all_rules_and_clamp(self) -> None:
        w0 = 100 * E8
        # Includes loss, zero tie (must not count as win), 4 small wins, 5th win crossing W0 (partial clamp),
        # another loss, and 5th win above W0 (full deposit).
        trades = [
            {"ts_ns": 100, "net_e8": -5 * E8},
            {"ts_ns": 200, "net_e8": 0},
            {"ts_ns": 300, "net_e8": 1 * E8},
            {"ts_ns": 400, "net_e8": 1 * E8},
            {"ts_ns": 500, "net_e8": 1 * E8},
            {"ts_ns": 600, "net_e8": 1 * E8},
            {"ts_ns": 700, "net_e8": 4 * E8},  # 5th win: OpW=103 > 100, avail=3 < cand=4 -> partial clamp!
            {"ts_ns": 800, "net_e8": -2 * E8},
            {"ts_ns": 900, "net_e8": 5 * E8},
            {"ts_ns": 1000, "net_e8": 1 * E8},
            {"ts_ns": 1100, "net_e8": 1 * E8},
            {"ts_ns": 1200, "net_e8": 1 * E8},
            {"ts_ns": 1300, "net_e8": 2 * E8},  # 10th win: OpW=108 > 100, full deposit=2
        ]
        for upnl in (0, -3_456_789, 7_654_321):
            emtm_seen: set[int] = set()
            results: dict[str, dict[str, Any]] = {}
            for rule in sorted(V15_RULES):
                res = simulate_synthetic_ledger(w0, trades, rule, eof_upnl_e8=upnl)
                results[rule] = res
                self.assertEqual(res["drift_e8"], 0, f"Non-zero drift for {rule}")
                self.assertEqual(res["op_wallet_e8"] + res["vault_locked_e8"] + upnl, res["e_mtm_e8"])
                self.assertEqual(res["e_mtm_net_e8"], res["realized_net_e8"] + upnl)
                self.assertEqual(res["win_total_cnt"], 10)  # net_e8 == 0 tie excluded
                emtm_seen.add(res["e_mtm_e8"])
            self.assertEqual(len(emtm_seen), 1, "All 4 vault rules must conserve identical E_MTM")
            # Partial clamp verification on V15_HWM vs V15_RAW
            hwm, raw = results["V15_HWM"], results["V15_RAW"]
            self.assertEqual(hwm["clamped_partial_cnt"], 1)
            self.assertEqual(hwm["skipped_e8"], 1 * E8)
            self.assertEqual(hwm["vault_locked_e8"], 5 * E8)  # 3 clamped + 2 full
            self.assertEqual(raw["vault_locked_e8"], 6 * E8)  # 4 full + 2 full
            self.assertGreater(hwm["op_wallet_e8"], raw["op_wallet_e8"])
            self.assertGreaterEqual(results["V15_PCT20_HWM"]["op_wallet_e8"], w0)
        # Direct step boundary & invalid rule check
        self.assertEqual(apply_vault15_step(103 * E8, w0, 4 * E8, 4, "V15_HWM"), (5, 3 * E8, 0, 1, 1 * E8))
        self.assertEqual(apply_vault15_step(100 * E8, w0, 0, 4, "V15_HWM"), (4, 0, 0, 0, 0))
        with self.assertRaises(ValueError):
            apply_vault15_step(w0, w0, E8, 0, "INVALID_RULE")
        with self.assertRaises(ValueError):
            simulate_synthetic_ledger(w0, trades, "INVALID_RULE")

    def test_02_adversarial_passive_decapitalization_stress(self) -> None:
        w0 = 100 * E8
        trades = [{"ts_ns": 1, "net_e8": -15 * E8}] + [
            {"ts_ns": i + 2, "net_e8": 1 * E8} for i in range(15)
        ]
        raw = simulate_synthetic_ledger(w0, trades, "V15_RAW", eof_upnl_e8=0)
        hwm = simulate_synthetic_ledger(w0, trades, "V15_HWM", eof_upnl_e8=0)
        # V15_RAW transfers 3 wins (wins #5, #10, #15) while OpW < W0 -> passive decapitalization
        self.assertEqual(raw["win_deposits_cnt"], 3)
        self.assertEqual(raw["vault_locked_e8"], 3 * E8)
        self.assertLess(raw["min_opw_pct_w0"], 100.0)
        self.assertEqual(raw["op_wallet_e8"], 97 * E8)
        self.assertLess(raw["op_wallet_e8"], w0)
        # V15_HWM skips all 3 deposits while OpW <= W0 -> full OpW recovery to W0
        self.assertGreaterEqual(hwm["skipped_below_w0_cnt"], 2)
        self.assertEqual(hwm["skipped_below_w0_cnt"], 3)
        self.assertEqual(hwm["skipped_e8"], 3 * E8)
        self.assertEqual(hwm["vault_locked_e8"], 0)
        self.assertEqual(hwm["op_wallet_e8"], w0)
        # Exact zero drift and identical E_MTM conservation
        self.assertEqual(raw["drift_e8"], 0)
        self.assertEqual(hwm["drift_e8"], 0)
        self.assertEqual(raw["e_mtm_e8"], hwm["e_mtm_e8"])
        self.assertEqual(raw["e_mtm_e8"], w0)

    def test_05_sanitize_json_rejects_nan_and_inf(self) -> None:
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError):
                sanitize_json(bad)
            with self.assertRaises(ValueError):
                sanitize_json({"nested": [1, {"x": bad}]})
        with self.assertRaises(TypeError):
            sanitize_json({"bad_type": object()})
        clean = sanitize_json({"ok": [1, 2.5, True, None, "txt"]})
        self.assertEqual(clean["ok"][1], 2.5)

    def test_06_jsonl_truncated_tail_tolerance_and_corrupt_mid_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            # Case A: truncated tail only -> tolerated (truncated_tail == 1, corrupt_mid == 0)
            p_trunc = td / "trunc.jsonl"
            p_trunc.write_bytes(b'{"a": 1}\n{"a": 2}\n{"a": 3, "cut')
            recs, tt, cm = read_jsonl_safe(p_trunc)
            self.assertEqual(len(recs), 2)
            self.assertEqual((tt, cm), (1, 0))
            # Case B: interior corrupt line -> flagged (corrupt_mid == 1, truncated_tail == 0)
            p_mid = td / "mid.jsonl"
            p_mid.write_bytes(b'{"a": 1}\n{BROKEN_JSON\n{"a": 3}\n')
            recs, tt, cm = read_jsonl_safe(p_mid)
            self.assertEqual(len(recs), 2)
            self.assertEqual((tt, cm), (0, 1))
            # Case C: both interior corruption and truncated tail
            p_both = td / "both.jsonl"
            p_both.write_bytes(b'{"a": 1}\n[1,2,3]\n{"a": 2}\n{"tail_cut": ')
            recs, tt, cm = read_jsonl_safe(p_both)
            self.assertEqual(len(recs), 2)
            self.assertEqual((tt, cm), (1, 1))

    def test_08_newey_west_lag6_analytical_and_hourly_conservation(self) -> None:
        xs = [1.2, 2.5, -0.4, 3.1, 1.8, 0.7, 2.9, -0.8, 3.6, 2.1, 1.4, -0.2, 2.8, 1.9, 0.5, 3.3]
        got = newey_west_tstat_lag(xs, lag=6)
        n = len(xs)
        mu = sum(xs) / n
        res = [x - mu for x in xs]
        lrv = sum(v * v for v in res) / n
        for k in range(1, 7):
            lrv += 2.0 * (1.0 - k / 7.0) * (sum(res[t] * res[t - k] for t in range(k, n)) / n)
        se = math.sqrt(max(lrv, 0.0)) / math.sqrt(n)
        t_exp = mu / se
        p_exp = math.erfc(abs(t_exp) / math.sqrt(2.0))
        self.assertEqual(got["n"], n)
        self.assertEqual(got["lag"], 6)
        self.assertAlmostEqual(got["se_hac"], round(se, 6), places=9)
        self.assertAlmostEqual(got["t_nw6"], round(t_exp, 4), places=9)
        self.assertAlmostEqual(got["p_two_sided"], round(p_exp, 6), places=9)
        # Antisymmetry & edge cases
        neg = newey_west_tstat_lag([-x for x in xs], lag=6)
        self.assertAlmostEqual(neg["t_nw6"], -got["t_nw6"], places=9)
        self.assertEqual(newey_west_tstat_lag([1.0, 2.0, 3.0, 4.0], lag=6)["lag"], 3)
        self.assertEqual(newey_west_tstat_lag([5.0] * 12, lag=6)["t_nw6"], 0.0)
        self.assertEqual(newey_west_tstat_lag([], lag=6)["p_two_sided"], 1.0)
        self.assertEqual(newey_west_tstat_lag([42.0], lag=6)["t_nw6"], 0.0)
        # Exact integer telescoping conservation for hourly_returns_from_curve
        for n_pts, n_hrs in ((5401, 90), (5400, 90), (125, 5), (10, 90), (1, 1)):
            curve = [(i * 19_876) - ((i % 11) * 4_321) for i in range(n_pts)]
            hrs = hourly_returns_from_curve(curve, n_hrs)
            self.assertEqual(len(hrs), n_hrs)
            self.assertTrue(all(isinstance(v, int) for v in hrs))
            self.assertEqual(sum(hrs), curve[-1])
        self.assertEqual(hourly_returns_from_curve([], 4), [0, 0, 0, 0])
        self.assertEqual(hourly_returns_from_curve([1, 2, 3], 0), [])


class TestVault15Live90hIntegration(unittest.TestCase):
    """Black-box live 90h snapshot parity, zero-cycle exactness, firewall & 2x SHA-256 determinism."""

    _tmp_dir: tempfile.TemporaryDirectory[str]
    summary1: dict[str, Any]
    summary2: dict[str, Any]
    json_bytes1: bytes
    json_bytes2: bytes
    md_bytes1: bytes
    md_bytes2: bytes
    payload: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        if not VAULT_90H_DIR.is_dir():
            raise unittest.SkipTest(f"Live 90h vault directory not found: {VAULT_90H_DIR}")
        cls._tmp_dir = tempfile.TemporaryDirectory()
        out_dir = Path(cls._tmp_dir.name)
        out_json = out_dir / "lab_v44_vault15_test.json"
        out_md = out_dir / "lab_v44_vault15_test.md"
        cls.summary1 = run_pipeline(VAULT_90H_DIR, out_json, out_md)
        cls.json_bytes1 = out_json.read_bytes()
        cls.md_bytes1 = out_md.read_bytes()
        cls.summary2 = run_pipeline(VAULT_90H_DIR, out_json, out_md)
        cls.json_bytes2 = out_json.read_bytes()
        cls.md_bytes2 = out_md.read_bytes()
        cls.payload = json.loads(cls.json_bytes1.decode("utf-8"), parse_constant=_reject_non_finite_json)

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "_tmp_dir"):
            cls._tmp_dir.cleanup()

    def test_03_manual_1to1_rust_parity_12_of_12(self) -> None:
        mp = self.payload["snapshot_audit"]["manual_v15_parity_1to1"]
        self.assertTrue(mp["all_12_exact_zero_diff"])
        self.assertEqual(mp["max_abs_diff_e8"], 0)
        self.assertEqual(mp["corrupt_mid"], 0)
        by_p = mp["by_portfolio"]
        self.assertEqual(len(by_p), len(MANUAL_ARMS) * len(TIERS))
        for arm in MANUAL_ARMS:
            for tier in TIERS:
                rec = by_p[f"{arm}|{tier}"]
                self.assertEqual(rec["diff_e8"], 0, f"Parity diff for {arm}|{tier}")
                self.assertEqual(rec["sim_reserve_e8"], rec["rust_reserve_e8"])
                self.assertEqual(rec["sim_win_mod5"], rec["rust_win_mod5"])

    def test_04_zero_cycle_v2_exactness_consistency(self) -> None:
        zc = self.payload["snapshot_audit"]["zero_cycle_v2_portfolios"]
        self.assertEqual(len(zc), 9, f"Expected 9/12 zero-cycle V2 portfolios, got {len(zc)}: {zc}")
        by_p = self.payload["simulations_e8"]["by_portfolio"]
        for pkey in zc:
            act = by_p[pkey]["V2_ACTUAL"]
            self.assertEqual(act["taker_flush_fees_e8"], 0)
            for var in ("V2_NOCYCLE_V15_RAW", "V2_NOCYCLE_V15_HWM"):
                rec = by_p[pkey][var]
                self.assertEqual(rec["e_mtm_net_e8"], act["e_mtm_net_e8"], f"{pkey}|{var} E_MTM mismatch")
                self.assertEqual(rec["taker_flush_fees_e8"], 0)
                self.assertEqual(rec["epistemic_tag"], "[EXACT_REACCOUNTING_E8]")
                self.assertEqual(rec["drift_e8"], 0)
                self.assertEqual(rec["reverted_legs_cnt"], 0)

    def test_07_epistemic_firewall_zero_drift_and_2x_sha256_determinism(self) -> None:
        # 2x SHA-256 bit-for-bit determinism & formatting hygiene
        self.assertEqual(self.summary1["sha256_json"], self.summary2["sha256_json"])
        self.assertEqual(self.summary1["sha256_md"], self.summary2["sha256_md"])
        self.assertEqual(self.json_bytes1, self.json_bytes2)
        self.assertEqual(self.md_bytes1, self.md_bytes2)
        self.assertLessEqual(len(self.md_bytes1), MAX_REPORT_BYTES)
        self.assertNotIn(b"\r", self.json_bytes1)
        self.assertNotIn(b"\r", self.md_bytes1)
        md_txt = self.md_bytes1.decode("utf-8")
        for forbidden in ("NaN", "Infinity", "-Infinity"):
            self.assertNotIn(forbidden, md_txt)
        # Epistemic firewall checks
        eh = self.payload["epistemic_header"]
        ev = self.payload["benchmarks_and_stats"]["epistemic_verdict"]
        for blk in (eh, ev):
            self.assertEqual(blk["k_budget_spent"], K_BUDGET_SPENT)
            self.assertEqual(blk["m_cum_live"], M_CUM_LIVE)
            self.assertAlmostEqual(blk["t_crit"], T_CRIT_V4, places=6)
            self.assertTrue(blk["promotion_forbidden_lt_432h"])
        self.assertEqual(eh["prod_host_no_touch"], PROD_HOST_NO_TOUCH)
        self.assertEqual(eh["official_cut_hours"], OFFICIAL_CUT_HOURS)
        self.assertFalse(ev["runtime_meets_432h_gate"])
        # Global & per-portfolio exact zero drift + zero mid-file corruption
        sa = self.payload["snapshot_audit"]
        sim = self.payload["simulations_e8"]
        self.assertEqual(sa["global_max_abs_drift_e8"], 0)
        self.assertEqual(sa["corrupt_mid_lines"], 0)
        self.assertEqual(sim["global_max_abs_drift_e8"], 0)
        for pkey, variants in sim["by_portfolio"].items():
            for var, rec in variants.items():
                self.assertEqual(rec["drift_e8"], 0, f"Drift != 0 at {pkey}|{var}")
        # Slice LOSO exclusion invariant (Ex-STRK never picks STRKUSDT; Ex-THIN never picks THIN_SYMBOLS)
        duel_hwm = self.payload["benchmarks_and_stats"]["direct_duel_v2_nocycle_vs_ref_pure"]["V15_HWM"]["by_family_scale_slice"]
        self.assertNotEqual(duel_hwm["ALL"]["All"]["Ex-STRK"]["loso_most_adverse_symbol"], "STRKUSDT")
        self.assertNotIn(duel_hwm["ALL"]["All"]["Ex-THIN"]["loso_most_adverse_symbol"], THIN_SYMBOLS)


if __name__ == "__main__":
    unittest.main()
