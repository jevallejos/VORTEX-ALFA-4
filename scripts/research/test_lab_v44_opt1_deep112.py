"""Adversarial Black-Box Deterministic QA Suite for VORTEX-ALFA-4.4 Deep 112.44h Option 1 Lab."""

from __future__ import annotations

import hashlib, json, math, sys, tempfile, unittest
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

RESEARCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = RESEARCH_DIR.parents[1]
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from lab_v44_opt1_deep112 import (  # noqa: E402
    BOOTSTRAP_BLOCK_H, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED, DEEP_VAULT_RULES, E8,
    K_BUDGET_SPENT, MAX_REPORT_BYTES, M_CUM_LIVE, OFFICIAL_CUT_HOURS, OPT1_STATIC_MAP,
    PROD_HOST_NO_TOUCH, REAL_TIERS, REGIME_SPLIT_PULSE, RULE_SPECS, SCHEMA_VERSION,
    STAGE_LABEL_DEFAULT, T_CRIT_V4, THIN_5_SYMS, eval_h43_09_l5_e2, sanitize_json,
)
from lab_v44_opt1_deep112.mod_bootstrap_inference import (  # noqa: E402
    circular_block_bootstrap, eval_series_inference, newey_west_hac,
)
from lab_v44_vault15_simple.mod_stream_ledger import read_jsonl_safe  # noqa: E402

VAULT_112H_DIR = REPO_ROOT / "data_local" / "audit_v431_112h" / "vault_v4_168h"
BASELINE_V15_112H_JSON = REPO_ROOT / "data_local" / "audit_v431_112h" / "lab_v44_vault15_simple_112h_results.json"
FORBIDDEN_TIER = "Tier" + "500"
EXPECTED_TOP_KEYS = {
    "schema_version", "epistemic_header", "snapshot_audit", "e2_and_clean_universes",
    "stress_regime_anatomy", "bootstrap_inference", "epistemic_verdict",
}
EXPECTED_UNIVERSES = ("Full", "Ex-STRK", "Ex-THIN")


def _reject_non_finite_json(token: str) -> Any:
    raise ValueError(f"Non-finite JSON constant detected: {token}")


def _assert_all_finite(obj: Any, path: str = "root") -> None:
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise AssertionError(f"Non-finite float at {path}: {obj!r}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_all_finite(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            _assert_all_finite(v, f"{path}[{i}]")


class TestOpt1Deep112PureUnits(unittest.TestCase):
    """Fast pure deterministic unit tests (zero external vault I/O)."""

    def test_01_h43_09_l5_e2_piecewise_formula(self) -> None:
        l5 = 1000 * E8
        for n_usd, exp_r, exp_bps, exp_gt20, exp_gt100 in (
            (100, 0.10, 0.0, False, False), (200, 0.20, 0.0, False, False),
            (600, 0.60, 7.5, True, False), (1000, 1.00, 15.0, True, False), (3000, 3.00, 65.0, True, True),
        ):
            notional = n_usd * E8
            ratio, bps, slip, gt20, gt100 = eval_h43_09_l5_e2(notional, l5)
            self.assertAlmostEqual(ratio, exp_r, places=12)
            self.assertAlmostEqual(bps, exp_bps, places=12)
            self.assertEqual(slip, 0 if exp_bps == 0.0 else int(round(notional * exp_bps / 10_000.0)))
            self.assertEqual((gt20, gt100), (exp_gt20, exp_gt100))
        for bad_n, bad_l5 in ((0, l5), (-50 * E8, l5), (500 * E8, 0), (500 * E8, -10 * E8), (0, 0)):
            self.assertEqual(eval_h43_09_l5_e2(bad_n, bad_l5), (0.0, 0.0, 0, False, False))
        prev_bps, prev_slip = -1.0, -1
        for n_usd in (50, 200, 250, 600, 1000, 1500, 3000):
            _, bps, slip, _, _ = eval_h43_09_l5_e2(n_usd * E8, l5)
            self.assertTrue(bps >= prev_bps and slip >= prev_slip)
            prev_bps, prev_slip = bps, slip

    def test_02_analytical_circular_block_bootstrap_and_newey_west_hac(self) -> None:
        xs = [2.5 + 0.4 * ((i % 4) - 1.5) for i in range(112)]
        b1 = circular_block_bootstrap(xs, block_len=6, n_draws=1000, seed=44112, stat="mean")
        b2 = circular_block_bootstrap(xs, block_len=6, n_draws=1000, seed=44112, stat="mean")
        b_alt = circular_block_bootstrap(xs, block_len=6, n_draws=1000, seed=44113, stat="mean")
        self.assertEqual(b1, b2)
        self.assertNotEqual(b1, b_alt)
        self.assertAlmostEqual(b1["observed"], 2.5, places=6)
        self.assertTrue(b1["ci95_lo"] <= 2.5 <= b1["ci95_hi"] and b1["ci95_excludes_zero"])
        self.assertEqual((b1["p_gt_zero"], b1["p_lt_zero"], b1["block_len"], b1["n_draws"], b1["seed"]), (1.0, 0.0, 6, 1000, 44112))
        b_sum = circular_block_bootstrap(xs, block_len=6, n_draws=1000, seed=44112, stat="sum")
        self.assertAlmostEqual(b_sum["observed"], 112 * 2.5, places=4)
        self.assertTrue(b_sum["ci95_lo"] <= 112 * 2.5 <= b_sum["ci95_hi"] and b_sum["ci95_excludes_zero"] and b_sum["p_gt_zero"] == 1.0)
        with self.assertRaises(ValueError):
            circular_block_bootstrap(xs, stat="median")
        # Closed-form lag=0 variance check + lag=6, lag=12, and Andrews auto lag
        nw0 = newey_west_hac(xs, lag=0)
        self.assertAlmostEqual(nw0["se_hac"], math.sqrt(sum((x - 2.5) ** 2 for x in xs) / len(xs)) / math.sqrt(len(xs)), places=5)
        for kw, exp_lag in (({"lag": 6}, 6), ({"lag": 12}, 12), ({"auto_andrews": True}, None)):
            res = newey_west_hac(xs, **kw)
            _assert_all_finite(res, f"nw_{kw}")
            self.assertEqual(res["n"], 112)
            self.assertAlmostEqual(res["mean"], 2.5, places=6)
            self.assertAlmostEqual(res["sum"], 280.0, places=4)
            self.assertTrue(res["t_stat"] > T_CRIT_V4 and res["passes_t_crit"] and res["p_two_sided"] < 1e-4)
            self.assertEqual(res["lag"], exp_lag) if exp_lag is not None else self.assertGreaterEqual(res["lag"], 0)
        ev = eval_series_inference(xs, split_hour=56, seed=44112, stat="mean")
        self.assertGreaterEqual(ev["lag_andrews"], 0)
        self.assertTrue(ev["passes_t_crit_nw6"] and ev["passes_t_crit_nw12"] and ev["passes_t_crit_andrews"])
        # Degenerate zero, constant, and empty series -> finite 0.0, zero NaN/Inf
        for deg in ([0.0] * 32, [3.75] * 32, []):
            for kw in ({"lag": 6}, {"lag": 12}, {"auto_andrews": True}):
                res = newey_west_hac(deg, **kw)
                _assert_all_finite(res, "nw_deg")
                self.assertEqual((res["se_hac"], res["t_stat"], res["passes_t_crit"]), (0.0, 0.0, False))
            b_deg = circular_block_bootstrap(deg, block_len=6, n_draws=200, seed=44112, stat="mean")
            _assert_all_finite(b_deg, "boot_deg")
            self.assertLessEqual(b_deg["ci95_lo"], b_deg["ci95_hi"])

    def test_03_jsonl_tail_tolerance_sanitize_json_and_anti_synthetic_tier(self) -> None:
        jsonl_cases = (
            ("tail.jsonl", '{"id": 1}\n{"id": 2}\n{"incomplete": 123', [1, 2], 1, 0),
            ("mid.jsonl", '{"id": 1}\n{"broken": \n{"id": 2}\n', [1, 2], 0, 1),
            ("both.jsonl", '{"id": 1}\n[1, 2, 3]\n{"id": 2}\n{"cut": ', [1, 2], 1, 1),
        )
        with tempfile.TemporaryDirectory() as td:
            for fname, body, exp_ids, exp_trunc, exp_mid in jsonl_cases:
                fp = Path(td) / fname
                fp.write_text(body, encoding="utf-8")
                recs, trunc_tail, corrupt_mid = read_jsonl_safe(fp)
                self.assertEqual(([r["id"] for r in recs], trunc_tail, corrupt_mid), (exp_ids, exp_trunc, exp_mid))
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError):
                sanitize_json(bad)
            with self.assertRaises(ValueError):
                sanitize_json({"outer": [1, {"nested": bad}]})
        for bad_obj in (object(), {1, 2}, complex(1.0, 2.0)):
            with self.assertRaises(TypeError):
                sanitize_json({"bad": bad_obj})
        self.assertEqual(sanitize_json({"ok": [1, 2.5, True, None, "s"]})["ok"][1], 2.5)
        self.assertEqual(REAL_TIERS, ("Tier100", "Tier200", "Tier1000", "Tier2000"))
        self.assertTrue(FORBIDDEN_TIER not in REAL_TIERS and FORBIDDEN_TIER not in OPT1_STATIC_MAP)
        self.assertEqual((set(OPT1_STATIC_MAP.keys()), "R2D1_5BP" in DEEP_VAULT_RULES, len(THIN_5_SYMS)), (set(REAL_TIERS), True, 5))


class TestOpt1Deep112LiveIntegration(unittest.TestCase):
    """Black-box live 112.44h parity, E2/conservation, invariants, anatomy, bootstrap & 2x SHA-256."""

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
        if not VAULT_112H_DIR.is_dir() or not BASELINE_V15_112H_JSON.is_file():
            raise unittest.SkipTest(f"Live 112h vault/baseline missing: {VAULT_112H_DIR}")
        from lab_v44_opt1_deep112_runner import run_pipeline  # noqa: E402

        cls._tmp_dir = tempfile.TemporaryDirectory()
        out_dir = Path(cls._tmp_dir.name)
        out_json, out_md = out_dir / "deep112_test.json", out_dir / "deep112_test.md"
        kw = {"vault_dir": VAULT_112H_DIR, "baseline_v15_json": BASELINE_V15_112H_JSON, "out_json": out_json,
              "out_md": out_md, "stage_label": STAGE_LABEL_DEFAULT, "regime_split_pulse": REGIME_SPLIT_PULSE}
        cls.summary1 = run_pipeline(**kw)
        cls.json_bytes1, cls.md_bytes1 = out_json.read_bytes(), out_md.read_bytes()
        cls.summary2 = run_pipeline(**kw)
        cls.json_bytes2, cls.md_bytes2 = out_json.read_bytes(), out_md.read_bytes()
        cls.payload = json.loads(cls.json_bytes1.decode("utf-8"), parse_constant=_reject_non_finite_json)

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "_tmp_dir"):
            cls._tmp_dir.cleanup()

    def _assert_boot_valid(self, boot: dict[str, Any], lbl: str) -> None:
        lo, hi, bm, se = float(boot["ci95_lo"]), float(boot["ci95_hi"]), float(boot["boot_mean"]), float(boot["boot_se"])
        self.assertTrue(all(math.isfinite(x) for x in (lo, hi, bm, se)), f"Non-finite boot at {lbl}")
        self.assertLessEqual(lo, hi, f"Inverted CI95 at {lbl}: {lo} > {hi}")
        self.assertGreaterEqual(se, 0.0, f"Negative boot_se at {lbl}")
        if "p_gt_zero" in boot:
            pg, pl = float(boot["p_gt_zero"]), float(boot["p_lt_zero"])
            self.assertTrue(0.0 <= pg <= 1.0 and 0.0 <= pl <= 1.0 and (pg + pl) <= 1.0 + 1e-9, f"Bad probs at {lbl}")

    def test_04_exact_60_of_60_satoshi_parity_vs_v15_112h(self) -> None:
        self.assertTrue(EXPECTED_TOP_KEYS.issubset(self.payload.keys()))
        self.assertEqual(self.payload["schema_version"], SCHEMA_VERSION)
        self.assertTrue(self.summary1["ok"] and self.summary1["parity_60_exact_zero"])
        par = self.payload["e2_and_clean_universes"]["parity_60_vs_v15_112h"]
        self.assertTrue(par["baseline_found"] and par["all_exact_zero_diff"])
        self.assertEqual((par["portfolios_checked"], par["pairs_checked"], par["max_abs_diff_e8"]), (24, 60, 0))
        self.assertEqual(len(par["by_pair"]), 5)
        for lbl, rec in par["by_pair"].items():
            self.assertEqual((rec["max_abs_diff_e8"], rec["exact"]), (0, True), f"Parity drift at {lbl}")

    def test_05_i128_e8_conservation_monotonic_e0_e1_e2_and_zero_vault_friction(self) -> None:
        e2_blk = self.payload["e2_and_clean_universes"]
        self.assertEqual(self.summary1["global_max_abs_drift_e8"], 0)
        self.assertTrue(self.summary1["all_e0_ge_e1_ge_e2"])
        self.assertEqual((self.payload["snapshot_audit"]["global_max_abs_drift_e8"], self.payload["snapshot_audit"]["corrupt_mid_lines"]), (0, 0))
        self.assertTrue(e2_blk["e2_friction_summary"]["all_e0_ge_e1_ge_e2"])
        self.assertTrue(e2_blk["e2_friction_summary"]["simple_vault_e2_friction_zero"])
        unis, simple_rules = e2_blk["universes"], frozenset(DEEP_VAULT_RULES)
        self.assertEqual(set(unis.keys()), set(EXPECTED_UNIVERSES))
        for u_name in EXPECTED_UNIVERSES:
            u = unis[u_name]
            self.assertEqual(u["global_max_abs_drift_e8"], 0)
            self.assertTrue(u["all_e0_ge_e1_ge_e2"] and u["invariants_summary"]["all_drift_zero"] and u["invariants_summary"]["all_e0_ge_e1_ge_e2"])
            self.assertEqual(len(u["by_portfolio_24"]), 24)
            for pkey, vmap in u["by_portfolio_24"].items():
                for var, rec in vmap.items():
                    self.assertEqual(rec["drift_e8"], 0, f"Drift != 0 at {u_name}|{pkey}|{var}")
                    self.assertTrue(rec["monotonic_e0_ge_e1_ge_e2"] and rec["e0_mtm_net_e8"] >= rec["e1_mtm_net_e8"] >= rec["e2_mtm_net_e8"])
                    self.assertEqual(rec["e0_mtm_net_e8"] - rec["e1_mtm_net_e8"], rec["e0_e1_taker_fee_e8"])
                    self.assertEqual(rec["e1_mtm_net_e8"] - rec["e2_mtm_net_e8"], rec["e1_e2_slip_e8"])
                    if rec["rule"] in simple_rules:
                        self.assertEqual((rec["vault_rule_e2_friction_e8"], rec["vault_rule_e2_friction_usd"]), (0, 0.0))
            for fam, sc_map in u["by_family_scale"].items():
                for sc, vmap in sc_map.items():
                    for var, cell in vmap.items():
                        self.assertEqual(cell["drift_e8"], 0, f"Cell drift at {u_name}|{fam}|{sc}|{var}")
                        self.assertTrue(cell["monotonic_e0_ge_e1_ge_e2"] and cell["e0_mtm_net_e8"] >= cell["e1_mtm_net_e8"] >= cell["e2_mtm_net_e8"])
                        if any(var.endswith(f"__{r}") for r in DEEP_VAULT_RULES):
                            self.assertEqual(cell["vault_rule_e2_friction_e8"], 0)

    def test_06_hard_invariants_zero_decap_and_anti_synthetic_tier(self) -> None:
        real_set, unis = frozenset(REAL_TIERS), self.payload["e2_and_clean_universes"]["universes"]
        for u_name in EXPECTED_UNIVERSES:
            inv = unis[u_name]["invariants_summary"]
            for k in ("hwm_opw_decap_deposits_below_w0_total", "hwm_mtm_decap_deposits_below_w0_total",
                      "hwm_mtm_decap_deposits_below_mtm_w0_total", "r2d1_decap_deposits_below_w0_total"):
                self.assertEqual(inv[k], 0, f"Invariant {k} != 0 in {u_name}")
            for pkey, vmap in unis[u_name]["by_portfolio_24"].items():
                self.assertIn(pkey.split("|", 1)[1], real_set)
                for var, rec in vmap.items():
                    self.assertIn(rec["tier"], real_set)
                    rule = rec["rule"]
                    if rule in RULE_SPECS:
                        self.assertEqual(rec["decap_deposits_below_w0"], 0, f"OpW decap at {u_name}|{pkey}|{var}")
                        if RULE_SPECS[rule][1] == "HWM_MTM":
                            self.assertEqual(rec["decap_deposits_below_mtm_w0"], 0, f"MTM decap at {u_name}|{pkey}|{var}")
                    elif rule == "R2D1_5BP":
                        self.assertEqual(rec["decap_deposits_below_w0"], 0, f"R2D1 decap at {u_name}|{pkey}|{var}")
        self.assertEqual(self.json_bytes1.decode("utf-8").count(FORBIDDEN_TIER), 0)
        self.assertEqual(self.md_bytes1.decode("utf-8").count(FORBIDDEN_TIER), 0)

    def test_07_bi_regime_identity_29_liqs_and_v2nc_refp_attribution(self) -> None:
        sra = self.payload["stress_regime_anatomy"]
        bi = sra["bi_regime_decomposition"]
        self.assertTrue(self.summary1["bi_regime_identity_exact"] and bi["identity_exact"])
        self.assertEqual(bi["identity_max_abs_diff_e8"], 0)
        self.assertGreater(len(bi["by_group"]), 0)
        for gkey, vmap in bi["by_group"].items():
            for var, rec in vmap.items():
                for mk in ("dE_MTM", "dVL", "dVL_surv_liq", "skips"):
                    m = rec[mk]
                    self.assertEqual((m["reg_a_e8"] + m["reg_b_e8"], m["diff_e8"]), (m["total_e8"], 0), f"Bi-regime diff at {gkey}|{var}|{mk}")
                sk = rec["skips"]
                self.assertEqual((sk["reg_a_cnt"] + sk["reg_b_cnt"], sk["diff_cnt"]), (sk["total_cnt"], 0))
        liqs = sra["liquidations_29_anatomy"]
        recon = liqs["reconciliation"]
        self.assertEqual((self.summary1["total_liqs"], recon["total_liqs"]), (29, 29))
        self.assertEqual((recon["by_family"]["M3"], recon["by_family"]["M5"], recon["by_family"]["M4"]), (0, 0, 29))
        self.assertEqual(recon["by_regime"], {"Regime_A": 12, "Regime_B": 17})
        self.assertEqual(recon["by_symbol_side"], {"STRKUSDT|Short": 12, "STRKUSDT|Long": 14, "EDENUSDT|Long": 3})
        sim_cmp = liqs["m4_simulated_pre_post_comparison"]
        self.assertEqual((sim_cmp["m4_fortress_empirical_cnt"], sim_cmp["m4_ref_counterfactual_cnt"], sim_cmp["events_cnt"]), (9, 6, 15))
        rev = sra["reversal_90h_to_112h_and_volcap392"]
        attr = rev["v2_nocycle_vs_ref_pure_attribution"]
        self.assertEqual((attr["identity_max_abs_diff_e8"], attr["identity_exact"]), (0, True))
        for fam, cell in attr["by_family"].items():
            self.assertEqual((cell["identity_diff_reg_a_e8"], cell["identity_diff_reg_b_e8"], cell["identity_diff_total_e8"], cell["identity_exact"]), (0, 0, 0, True), f"Attr diff at {fam}")
            parts = cell["volcap120_direct"]["total_e8"] + cell["antistub_hyper1200_direct"]["total_e8"] + cell["slot_phase_residual"]["total_e8"]
            self.assertEqual(parts, cell["total_v2_minus_ref_pure"]["total_e8"])
        self.assertIsInstance(rev["ref_pure_vs_ref_actual_attribution"], dict)
        self.assertIsInstance(rev["volcap_120_jump_and_cf_filter"], dict)

    def test_08_bootstrap_hac_live_sanity_and_loso_exclusions(self) -> None:
        bs = self.payload["bootstrap_inference"]
        meta, gss = bs["meta"], bs["global_significance_summary"]
        self.assertEqual((meta["bootstrap_seed"], meta["bootstrap_draws"], meta["bootstrap_block_h"]), (BOOTSTRAP_SEED, BOOTSTRAP_DRAWS, BOOTSTRAP_BLOCK_H))
        self.assertAlmostEqual(meta["t_crit"], T_CRIT_V4, places=6)
        self.assertFalse(gss["any_strategy_duel_passes_t_crit_nw6"] or gss["any_strategy_duel_passes_t_crit_nw12"] or gss["any_strategy_duel_passes_t_crit_andrews"])
        self.assertTrue(max(gss["max_abs_t_nw6"], gss["max_abs_t_nw12"], gss["max_abs_t_andrews"]) < T_CRIT_V4)
        checked = 0
        for dkey, u_map in bs["strategy_duels"].items():
            self.assertEqual(set(u_map.keys()), set(EXPECTED_UNIVERSES))
            for u_name, g_map in u_map.items():
                for grp, cell in g_map.items():
                    self.assertFalse(cell["passes_t_crit_any"], f"Passed t_crit at {dkey}|{u_name}|{grp}")
                    self.assertTrue(max(abs(cell["t_nw6"]), abs(cell["t_nw12"]), abs(cell["t_andrews"])) < T_CRIT_V4)
                    self._assert_boot_valid(cell["boot"], f"{dkey}|{u_name}|{grp}")
                    loso = cell["loso"]
                    if u_name == "Ex-STRK":
                        self.assertNotIn("STRKUSDT", (loso["loso_worst_symbol"], loso["loso_max_influence_symbol"]))
                    elif u_name == "Ex-THIN":
                        self.assertTrue(loso["loso_worst_symbol"] not in THIN_5_SYMS and loso["loso_max_influence_symbol"] not in THIN_5_SYMS)
                    checked += 1
        for blk_k in ("opt1_vs_flat_inference", "hwm_mtm_vs_opw_inference"):
            for bm, m_map in bs[blk_k].items():
                for ml, u_map in m_map.items():
                    for u_name, g_map in u_map.items():
                        for grp, cell in g_map.items():
                            self._assert_boot_valid(cell["boot"], f"{blk_k}|{bm}|{ml}|{u_name}|{grp}")
                            checked += 1
        for bm, u_map in bs["scale_dominance_small_vs_large"].items():
            for u_name, f_map in u_map.items():
                for fam, sc_map in f_map.items():
                    for sc, rec in sc_map.items():
                        for bk in ("vl_per_day_opt1_boot", "vl_per_day_flat_boot", "delta_vl_per_day_boot"):
                            self._assert_boot_valid(rec[bk], f"scale|{bm}|{u_name}|{fam}|{sc}|{bk}")
                        for tk in ("opt1", "flat", "delta_tps_opt1_minus_flat"):
                            self._assert_boot_valid(rec["tps_to_1_liq_buffer"][tk], f"tps|{bm}|{u_name}|{fam}|{sc}|{tk}")
                        checked += 1
        self.assertGreater(checked, 0)

    def test_09_epistemic_firewall_hygiene_and_2x_sha256_determinism(self) -> None:
        eh, ev = self.payload["epistemic_header"], self.payload["epistemic_verdict"]
        for blk in (eh, ev):
            self.assertEqual(blk["k_budget_spent"], K_BUDGET_SPENT)
            self.assertTrue(blk["promotion_forbidden_lt_432h"])
        self.assertEqual((eh["m_cum_live"], eh["official_cut_hours"], eh["prod_host_no_touch"]), (M_CUM_LIVE, OFFICIAL_CUT_HOURS, PROD_HOST_NO_TOUCH))
        self.assertAlmostEqual(eh["t_crit"], T_CRIT_V4, places=6)
        _assert_all_finite(self.payload, "payload")
        json_txt, md_txt = self.json_bytes1.decode("utf-8"), self.md_bytes1.decode("utf-8")
        json.loads(json_txt, parse_constant=_reject_non_finite_json)
        for bad_tok in ("NaN", "Infinity", "-Infinity"):
            self.assertTrue(bad_tok not in json_txt and bad_tok not in md_txt, f"Found {bad_tok}")
        self.assertFalse(self.json_bytes1.startswith(b"\xef\xbb\xbf") or self.md_bytes1.startswith(b"\xef\xbb\xbf"))
        self.assertTrue(b"\r" not in self.json_bytes1 and b"\r" not in self.md_bytes1)
        self.assertTrue(len(self.md_bytes1) <= MAX_REPORT_BYTES and self.summary1["out_md_bytes"] == len(self.md_bytes1))
        self.assertEqual(self.summary1["sha256_json"], hashlib.sha256(self.json_bytes1).hexdigest())
        self.assertEqual(self.summary1["sha256_md"], hashlib.sha256(self.md_bytes1).hexdigest())
        self.assertEqual((self.summary1["sha256_json"], self.summary1["sha256_md"]), (self.summary2["sha256_json"], self.summary2["sha256_md"]))
        self.assertEqual((self.json_bytes1, self.md_bytes1), (self.json_bytes2, self.md_bytes2))


if __name__ == "__main__":
    unittest.main()
