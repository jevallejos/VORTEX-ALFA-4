"""Adversarial Black-Box Deterministic QA Suite for VORTEX-ALFA-4.4 Lab Option 1 + HWM_MTM."""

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

from lab_v44_vault_tier_opt1 import (  # noqa: E402
    BASELINE_VAULT15_JSON_REL,
    E8,
    K_BUDGET_SPENT,
    MAX_REPORT_BYTES,
    M_CUM_LIVE,
    OFFICIAL_CUT_HOURS,
    OPT1_BAND_HIGH_E8,
    OPT1_BAND_LOW_E8,
    OPT1_STATIC_MAP,
    PROD_HOST_NO_TOUCH,
    REAL_TIERS,
    RULE_SPECS,
    T_CRIT_V4,
    THIN_SYMBOLS,
    VAULT_RULES,
    resolve_opt1_divisor,
    sanitize_json,
)
from lab_v44_vault_tier_opt1.mod_sim_opt1_hwm import (  # noqa: E402
    apply_opt1_hwm_step,
    simulate_synthetic_opt1_ledger,
)

VAULT_90H_DIR = REPO_ROOT / "data_local" / "audit_v431_90h" / "vault_v4_168h"
BASELINE_JSON_PATH = REPO_ROOT / BASELINE_VAULT15_JSON_REL
FORBIDDEN_TIER = "Tier" + "500"


def _reject_non_finite_json(token: str) -> Any:
    raise ValueError(f"Non-finite JSON constant detected: {token}")


def _find_block(payload: dict[str, Any], preferred: tuple[str, ...], marker: str) -> dict[str, Any]:
    for key in preferred:
        blk = payload.get(key)
        if isinstance(blk, dict) and marker in blk:
            return blk
    for val in payload.values():
        if isinstance(val, dict) and marker in val:
            return val
    raise KeyError(f"Block containing '{marker}' not found in payload")


class TestOpt1HwmPureUnit(unittest.TestCase):
    """Pure deterministic synthetic & invariant unit tests (zero external I/O)."""

    def test_01_exact_e8_conservation_all_5_rules_and_rejections(self) -> None:
        trades = [
            {"ts_ns": 100, "net_e8": -6 * E8, "open_upnl_e8": -2 * E8},
            {"ts_ns": 200, "net_e8": 0, "open_upnl_e8": 0},
            {"ts_ns": 300, "net_e8": 2 * E8, "open_upnl_e8": 0},
            {"ts_ns": 400, "net_e8": 2 * E8, "open_upnl_e8": -1 * E8},
            {"ts_ns": 500, "net_e8": 2 * E8, "open_upnl_e8": 0},
            {"ts_ns": 600, "net_e8": 4 * E8, "open_upnl_e8": 0},
            {"ts_ns": 700, "net_e8": 3 * E8, "open_upnl_e8": 1 * E8},
            {"ts_ns": 800, "net_e8": 5 * E8, "open_upnl_e8": -3 * E8},
            {"ts_ns": 900, "net_e8": 2 * E8, "open_upnl_e8": 0},
            {"ts_ns": 1000, "net_e8": -1 * E8, "open_upnl_e8": 0},
            {"ts_ns": 1100, "net_e8": 3 * E8, "open_upnl_e8": 2 * E8},
        ]
        for tier, w0 in (("Tier100", 100 * E8), ("Tier1000", 1000 * E8)):
            for upnl in (0, -4_321_987, 9_876_543):
                emtm_seen: set[int] = set()
                by_rule: dict[str, dict[str, Any]] = {}
                for rule in VAULT_RULES:
                    res = simulate_synthetic_opt1_ledger(w0, tier, trades, rule, eof_upnl_e8=upnl)
                    by_rule[rule] = res
                    self.assertEqual(res["drift_e8"], 0, f"Drift != 0 for {tier}|{rule}")
                    self.assertEqual(res["op_wallet_e8"] + res["vault_locked_e8"] + upnl, res["e_mtm_e8"])
                    self.assertEqual(res["e_mtm_net_e8"], res["realized_net_e8"] + upnl)
                    self.assertEqual(res["win_total_cnt"], 8)
                    self.assertEqual(res["decap_deposits_below_w0"], 0)
                    emtm_seen.add(res["e_mtm_e8"])
                self.assertEqual(len(emtm_seen), 1, "All 5 rules must conserve identical E_MTM")
                if tier == "Tier100":
                    self.assertEqual(by_rule["OPT1_STATIC_HWM_OPW"]["win_deposits_cnt"], 1)  # 8 wins // 7 = 1
                    self.assertEqual(by_rule["FLAT_V15_HWM_OPW"]["win_deposits_cnt"], 1)     # 8 wins // 5 = 1
                else:
                    self.assertEqual(by_rule["OPT1_STATIC_HWM_OPW"]["win_deposits_cnt"], 2)  # 8 wins // 4 = 2
                    self.assertEqual(by_rule["FLAT_V15_HWM_OPW"]["win_deposits_cnt"], 1)     # 8 wins // 5 = 1
        # Invalid rules (including RAW variants) and invalid tiers must raise ValueError
        for bad_rule in ("V15_RAW", "OPT1_RAW", "INVALID_RULE"):
            with self.assertRaises(ValueError):
                apply_opt1_hwm_step(110 * E8, 0, 0, 100 * E8, 5 * E8, 4, "Tier100", bad_rule)
            with self.assertRaises(ValueError):
                simulate_synthetic_opt1_ledger(100 * E8, "Tier100", trades, bad_rule)
        for bad_tier in (FORBIDDEN_TIER, "Tier50", "Tier999"):
            with self.assertRaises(ValueError):
                apply_opt1_hwm_step(550 * E8, 0, 0, 500 * E8, 5 * E8, 4, bad_tier, "OPT1_STATIC_HWM_OPW")
            with self.assertRaises(ValueError):
                simulate_synthetic_opt1_ledger(500 * E8, bad_tier, trades, "OPT1_STATIC_HWM_OPW")

    def test_02_adversarial_hwm_mtm_vs_hwm_opw_and_post_liq_recovery(self) -> None:
        w0 = 1000 * E8
        # Case A: OpW = $1,050 > $1,000, open_upnl = -$120 -> E_MTM = $930 < $1,000 (4th win on Tier1000, div=4)
        st_mtm = apply_opt1_hwm_step(1050 * E8, 0, -120 * E8, w0, 20 * E8, 3, "Tier1000", "OPT1_STATIC_HWM_MTM")
        st_opw = apply_opt1_hwm_step(1050 * E8, 0, -120 * E8, w0, 20 * E8, 3, "Tier1000", "OPT1_STATIC_HWM_OPW")
        self.assertEqual(st_mtm["deposit_e8"], 0)
        self.assertEqual(st_mtm["skipped_mtm_cnt"], 1)
        self.assertEqual(st_mtm["skipped_mtm_e8"], 20 * E8)
        self.assertEqual(st_mtm["decap_below_mtm_w0"], 0)
        self.assertEqual(st_mtm["decap_below_w0"], 0)
        self.assertEqual(st_opw["deposit_e8"], 20 * E8)
        self.assertEqual(st_opw["skipped_mtm_cnt"], 0)
        self.assertEqual(st_opw["decap_below_mtm_w0"], 1)
        self.assertEqual(st_opw["decap_below_w0"], 0)

        # Ledger check for the same adversarial scenario (4 wins totaling +$50 with -$120 uPnL on 4th win)
        adv_trades = [
            {"ts_ns": 1, "net_e8": 10 * E8, "open_upnl_e8": 0},
            {"ts_ns": 2, "net_e8": 10 * E8, "open_upnl_e8": 0},
            {"ts_ns": 3, "net_e8": 10 * E8, "open_upnl_e8": 0},
            {"ts_ns": 4, "net_e8": 20 * E8, "open_upnl_e8": -120 * E8},  # OpW=1050, uPnL=-120 => E_MTM=930 < 1000
        ]
        led_mtm = simulate_synthetic_opt1_ledger(w0, "Tier1000", adv_trades, "OPT1_STATIC_HWM_MTM", eof_upnl_e8=-120 * E8)
        led_opw = simulate_synthetic_opt1_ledger(w0, "Tier1000", adv_trades, "OPT1_STATIC_HWM_OPW", eof_upnl_e8=-120 * E8)
        self.assertEqual(led_mtm["drift_e8"], 0)
        self.assertEqual(led_opw["drift_e8"], 0)
        self.assertEqual(led_mtm["e_mtm_e8"], led_opw["e_mtm_e8"])
        self.assertEqual(led_mtm["vault_locked_e8"], 0)
        self.assertEqual(led_mtm["skipped_below_mtm_cnt"], 1)
        self.assertEqual(led_mtm["decap_deposits_below_mtm_w0"], 0)
        self.assertEqual(led_opw["vault_locked_e8"], 20 * E8)
        self.assertEqual(led_opw["decap_deposits_below_mtm_w0"], 1)
        self.assertEqual(led_opw["decap_deposits_below_w0"], 0)

        # Case B: Post-liquidation recovery (OpW < W_0): BOTH locks enforce zero decapitalization below W_0
        rec_trades = [{"ts_ns": 1, "net_e8": -200 * E8, "open_upnl_e8": 0}] + [
            {"ts_ns": i + 2, "net_e8": 25 * E8, "open_upnl_e8": 0} for i in range(10)
        ]
        for rule in ("OPT1_STATIC_HWM_OPW", "OPT1_STATIC_HWM_MTM", "FLAT_V15_HWM_OPW"):
            r = simulate_synthetic_opt1_ledger(w0, "Tier1000", rec_trades, rule, eof_upnl_e8=0)
            self.assertEqual(r["drift_e8"], 0)
            self.assertEqual(r["decap_deposits_below_w0"], 0)
            self.assertGreaterEqual(r["skipped_below_opw_cnt"], 1)
            self.assertGreaterEqual(r["op_wallet_e8"], w0)
            if RULE_SPECS[rule][1] == "HWM_MTM":
                self.assertEqual(r["decap_deposits_below_mtm_w0"], 0)

    def test_03_dynamic_band_transitions_up_and_down_zero_double_deposit(self) -> None:
        # Exact threshold boundary verification
        self.assertEqual(resolve_opt1_divisor("Tier200", OPT1_BAND_LOW_E8 - 1, "DYNAMIC"), 7)
        self.assertEqual(resolve_opt1_divisor("Tier200", OPT1_BAND_LOW_E8, "DYNAMIC"), 5)
        self.assertEqual(resolve_opt1_divisor("Tier200", OPT1_BAND_HIGH_E8 - 1, "DYNAMIC"), 5)
        self.assertEqual(resolve_opt1_divisor("Tier200", OPT1_BAND_HIGH_E8, "DYNAMIC"), 4)

        w0 = 200 * E8
        # Start in <$500 (7) -> climb across $500 (5) -> climb across $1000 (4) -> drop to $700 (5) -> drop to $350 (7)
        trades = [
            {"ts_ns": 1, "net_e8": 50 * E8},   # OpW=250 (7), wsd=1
            {"ts_ns": 2, "net_e8": 50 * E8},   # OpW=300 (7), wsd=2
            {"ts_ns": 3, "net_e8": 50 * E8},   # OpW=350 (7), wsd=3
            {"ts_ns": 4, "net_e8": 50 * E8},   # OpW=400 (7), wsd=4
            {"ts_ns": 5, "net_e8": 150 * E8},  # OpW=550 (5), wsd=5>=5 -> 1 deposit(150), OpW=400, wsd=0
            {"ts_ns": 6, "net_e8": 200 * E8},  # OpW=600 (5), wsd=1
            {"ts_ns": 7, "net_e8": 200 * E8},  # OpW=800 (5), wsd=2
            {"ts_ns": 8, "net_e8": 250 * E8},  # OpW=1050 (4), wsd=3
            {"ts_ns": 9, "net_e8": 100 * E8},  # OpW=1150 (4), wsd=4>=4 -> 2nd deposit(100), OpW=1050, wsd=0
            {"ts_ns": 10, "net_e8": -350 * E8},  # OpW=700 (5), wsd=0 (no deposit)
            {"ts_ns": 11, "net_e8": -350 * E8},  # OpW=350 (7), wsd=0 (no deposit)
            {"ts_ns": 12, "net_e8": 10 * E8},  # OpW=360 (7), wsd=1 (no double deposit!)
        ]
        for rule in ("OPT1_DYNAMIC_HWM_OPW", "OPT1_DYNAMIC_HWM_MTM"):
            res = simulate_synthetic_opt1_ledger(w0, "Tier200", trades, rule, eof_upnl_e8=0)
            self.assertEqual(res["drift_e8"], 0)
            self.assertGreaterEqual(res["band_transitions_cnt"], 3)
            self.assertEqual(res["divisors_used"], [4, 5, 7])
            self.assertEqual(res["win_deposits_cnt"], 2)
            self.assertEqual(res["vault_locked_e8"], 250 * E8)
            self.assertEqual(res["wins_since_deposit"], 1)
            self.assertEqual(res["decap_deposits_below_w0"], 0)

    def test_04_sanitize_json_and_real_tiers_only(self) -> None:
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError):
                sanitize_json(bad)
            with self.assertRaises(ValueError):
                sanitize_json({"k": [1, {"v": bad}]})
        with self.assertRaises(TypeError):
            sanitize_json({"bad": object()})
        self.assertEqual(sanitize_json({"ok": [1, 2.5, True, None, "s"]})["ok"][1], 2.5)
        self.assertEqual(REAL_TIERS, ("Tier100", "Tier200", "Tier1000", "Tier2000"))
        self.assertNotIn(FORBIDDEN_TIER, REAL_TIERS)
        self.assertNotIn(FORBIDDEN_TIER, OPT1_STATIC_MAP)
        self.assertEqual(set(OPT1_STATIC_MAP.keys()), set(REAL_TIERS))


class TestOpt1HwmLive90hIntegration(unittest.TestCase):
    """Black-box live 90h parity, conservation, decomposition, anti-synthetic-tier & 2x SHA-256."""

    _tmp_dir: tempfile.TemporaryDirectory[str]
    summary1: dict[str, Any]
    summary2: dict[str, Any]
    json_bytes1: bytes
    json_bytes2: bytes
    md_bytes1: bytes
    md_bytes2: bytes
    payload: dict[str, Any]
    stats_blk: dict[str, Any]
    sim_blk: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        if not VAULT_90H_DIR.is_dir():
            raise unittest.SkipTest(f"Live 90h vault directory not found: {VAULT_90H_DIR}")
        from lab_v44_vault_tier_opt1_runner import run_pipeline  # noqa: E402

        cls._tmp_dir = tempfile.TemporaryDirectory()
        out_dir = Path(cls._tmp_dir.name)
        out_json = out_dir / "lab_v44_opt1_test.json"
        out_md = out_dir / "lab_v44_opt1_test.md"
        cls.summary1 = run_pipeline(VAULT_90H_DIR, out_json, out_md)
        cls.json_bytes1 = out_json.read_bytes()
        cls.md_bytes1 = out_md.read_bytes()
        cls.summary2 = run_pipeline(VAULT_90H_DIR, out_json, out_md)
        cls.json_bytes2 = out_json.read_bytes()
        cls.md_bytes2 = out_md.read_bytes()
        cls.payload = json.loads(cls.json_bytes1.decode("utf-8"), parse_constant=_reject_non_finite_json)
        cls.stats_blk = _find_block(cls.payload, ("stats_and_duels", "benchmarks_and_stats", "opt1_stats"), "parity_vs_vault15_simple")
        cls.sim_blk = _find_block(cls.payload, ("simulations_e8",), "by_portfolio")

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "_tmp_dir"):
            cls._tmp_dir.cleanup()

    def test_05_exact_satoshi_parity_vs_vault15_simple_baseline(self) -> None:
        if not BASELINE_JSON_PATH.is_file():
            self.skipTest(f"Baseline JSON not found: {BASELINE_JSON_PATH}")
        par = self.stats_blk["parity_vs_vault15_simple"]
        self.assertTrue(par["baseline_found"])
        self.assertEqual(par["portfolios_checked"], 24)
        self.assertEqual(par["max_abs_diff_e8"], 0)
        self.assertTrue(par["all_exact_zero_diff"])
        for lbl, rec in par["by_pair"].items():
            self.assertEqual(rec["max_abs_diff_e8"], 0, f"Parity diff for {lbl}")
            self.assertTrue(rec["exact"], f"Parity not exact for {lbl}")

    def test_06_zero_drift_zero_decap_and_exact_conservation_law(self) -> None:
        self.assertTrue(self.summary1.get("ok"))
        self.assertEqual(self.summary1["global_max_abs_drift_e8"], 0)
        self.assertEqual(self.sim_blk["global_max_abs_drift_e8"], 0)
        real_set = set(REAL_TIERS)
        for pkey, variants in self.sim_blk["by_portfolio"].items():
            _, tier = pkey.split("|", 1)
            self.assertIn(tier, real_set)
            for var, rec in variants.items():
                self.assertEqual(rec["drift_e8"], 0, f"Drift != 0 at {pkey}|{var}")
                rule = rec.get("rule")
                if rule in RULE_SPECS:
                    self.assertEqual(rec["decap_deposits_below_w0"], 0, f"OpW decap at {pkey}|{var}")
                    if RULE_SPECS[rule][1] == "HWM_MTM":
                        self.assertEqual(rec["decap_deposits_below_mtm_w0"], 0, f"MTM decap at {pkey}|{var}")
        for duel_grp in ("opt1_vs_flat_duels", "hwm_mtm_vs_hwm_opw_duels"):
            for dname, dentry in self.stats_blk[duel_grp].items():
                for fam, scs in dentry["by_family_scale"].items():
                    for sc, cell in scs.items():
                        self.assertEqual(cell["delta_e_mtm_e8"], 0, f"Conservation broken at {duel_grp}:{dname}|{fam}|{sc}")
                        self.assertTrue(cell["conservation_exact_zero"])

    def test_07_hybrid_volcap_decomposition_and_m3_m5_zero_vetoes(self) -> None:
        hva = self.payload["hybrid_volcap_audit"]
        decomp = hva["v2_vs_ref_decomposition"]
        self.assertTrue(decomp["accounting_identity_exact"])
        for fam, slcs in decomp["by_family_slice"].items():
            for slc, cell in slcs.items():
                self.assertEqual(cell["identity_diff_e8"], 0, f"Decomposition drift at {fam}|{slc}")
                self.assertTrue(cell["identity_exact"])
        emp = hva["empirical_v2_volcap_audit"]
        self.assertEqual(emp["m3_volcap_vetoes"], 0)
        self.assertEqual(emp["m5_volcap_vetoes"], 0)
        # LOSO slice exclusion check
        duel = self.stats_blk["hybrid_volcap_duels"]["V2_NOCYCLE_vs_REF_PURE"]["by_family_scale_slice"]
        self.assertNotEqual(duel["ALL"]["All"]["Ex-STRK"]["loso_most_adverse_symbol"], "STRKUSDT")
        self.assertNotIn(duel["ALL"]["All"]["Ex-THIN"]["loso_most_adverse_symbol"], THIN_SYMBOLS)

    def test_08_anti_synthetic_tier_firewall_and_2x_sha256_determinism(self) -> None:
        json_txt = self.json_bytes1.decode("utf-8")
        md_txt = self.md_bytes1.decode("utf-8")
        self.assertEqual(json_txt.count(FORBIDDEN_TIER), 0)
        self.assertEqual(md_txt.count(FORBIDDEN_TIER), 0)
        # 2x SHA-256 determinism & formatting hygiene
        self.assertEqual(self.summary1["sha256_json"], self.summary2["sha256_json"])
        self.assertEqual(self.summary1["sha256_md"], self.summary2["sha256_md"])
        self.assertEqual(self.json_bytes1, self.json_bytes2)
        self.assertEqual(self.md_bytes1, self.md_bytes2)
        self.assertLessEqual(len(self.md_bytes1), MAX_REPORT_BYTES)
        self.assertNotIn(b"\r", self.json_bytes1)
        self.assertNotIn(b"\r", self.md_bytes1)
        for bad_tok in ("NaN", "Infinity", "-Infinity"):
            self.assertNotIn(bad_tok, json_txt)
            self.assertNotIn(bad_tok, md_txt)
        # Epistemic firewall
        eh = self.payload["epistemic_header"]
        ev = self.stats_blk["epistemic_verdict"]
        for blk in (eh, ev):
            self.assertEqual(blk["k_budget_spent"], K_BUDGET_SPENT)
            self.assertEqual(blk["m_cum_live"], M_CUM_LIVE)
            self.assertAlmostEqual(blk["t_crit"], T_CRIT_V4, places=6)
            self.assertTrue(blk["promotion_forbidden_lt_432h"])
        self.assertEqual(eh["prod_host_no_touch"], PROD_HOST_NO_TOUCH)
        self.assertEqual(eh["official_cut_hours"], OFFICIAL_CUT_HOURS)
        self.assertFalse(ev["runtime_meets_432h_gate"])
        self.assertTrue(ev["all_conservation_exact_zero"])
        self.assertTrue(ev["all_invariants_pass"])


if __name__ == "__main__":
    unittest.main()
