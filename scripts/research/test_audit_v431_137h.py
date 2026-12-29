#!/usr/bin/env python3
"""Black-box adversarial QA test suite for VORTEX-ALFA-4.4 137.60h Forensic Audit.

Verifies isolated 168h vs web SRE cgroup parsing + 3-state classifier + live web_observatory
file:line audit, 44/44 liqs & DROP_M4_FULL interim gate, Cycle #289 RC-01 exact conservation
& AAVEUSDT Short L2A natural experiment, strict M3/M5 isolation in R4 & PFZ + Manski bounds,
3 frozen 137h runner parity, K=0 epistemic firewall + NaN/Inf rejection, and 2x SHA-256
determinism & canonical contract of the Wave 3 CLI runner.
"""

from __future__ import annotations

import contextlib, hashlib, importlib, io, json, sys, tempfile, unittest
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

RESEARCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = RESEARCH_DIR.parents[1]
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from lab_v44_137h_audit import (  # noqa: E402
    DEFAULT_PATHS, K_BUDGET_SPENT, M3_11_SYMS, M5_HEAVY_17_SYMS, MAX_REPORT_BYTES,
    M_CUM_LIVE, NO_TOUCH_PROD_HOST, PROMOTION_FORBIDDEN_LT_432H, REAL_TIERS,
    SCHEMA_VERSION, STAGE_LABEL_137H, T_CRIT_V4, eval_h43_09_l5_e2, sanitize_json,
)
from lab_v44_137h_audit.mod_r4_cadence_and_pfz import run_mod_r4_cadence_and_pfz  # noqa: E402
from lab_v44_137h_audit.mod_sre_web_rootcause import (  # noqa: E402
    audit_web_observatory_static, classify_web_memory_state,
    parse_sre_137h_memstat, run_mod_sre_web_rootcause,
)
from lab_v44_137h_audit.mod_wave44_cyc289_aave import run_mod_wave44_cyc289_aave  # noqa: E402

MIB, FORBIDDEN_TIER = 1_048_576, "Tier" + "500"
P = {k: REPO_ROOT / v for k, v in DEFAULT_PATHS.items()}
VAULT_137H, SRE_137H, WEB_OBS_DIR = P["vault_137h"], P["sre_137h"], P["web_observatory_dir"]
FROZEN_137H_FILES: dict[str, Path] = {k: P[k] for k in ("v15_137h", "opt1_137h", "m3m5_137h")}

M4_FORBIDDEN_ARM_TOKENS: tuple[str, ...] = (
    "M4Ref", "M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Target01", "M4Manual",
    "M4_Ref", "M4_FortressV3", "M4_TargetV3", "M4_TargetV4", "M4_Target01", "M4_Manual",
)
KEY_STATIC_TOKENS: dict[str, str] = {
    "trades_maxlen": "_TRADES_MAXLEN =", "arm_markouts_lru": "self.markouts_by_tid: OrderedDict",
    "tail_poll_fn": "def poll(", "disk_trades_stream": "def _stream_trades_from_disk(",
    "jcache_cap": "MAX_JCACHE_ENTRIES =", "bg01_o1_tracker": "class Bg01Tracker:",
    "compact_downsampler": "def compress_compact_series(",
}


def _reject_json_const(tok: str) -> Any: raise ValueError(f"Non-finite JSON constant: {tok}")
def _sha256_file(path: Path) -> str: return hashlib.sha256(path.read_bytes()).hexdigest()
def _load_json_strict(path: Path) -> dict[str, Any]:
    obj = json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_json_const)
    sanitize_json(obj)
    return obj


def _syn_web_cg(
    *, cur_mib: float = 155.0, anon_mib: float = 95.0, file_mib: float = 59.0, inact_mib: float = 59.0,
    swap_b: int = 0, ev_high: int = 200, ev_max: int = 0, ev_oom: int = 0, pgscan: int = 30_000, pgsteal: int = 30_000,
) -> dict[str, Any]:
    return {
        "memory_current_bytes": int(round(cur_mib * MIB)), "memory_swap_current_bytes": swap_b,
        "memory_events": {"low": 0, "high": ev_high, "max": ev_max, "oom": ev_oom, "oom_kill": 0, "oom_group_kill": 0},
        "memory_stat": {"anon": int(round(anon_mib * MIB)), "file": int(round(file_mib * MIB)),
                        "inactive_file": int(round(inact_mib * MIB)), "pgscan": pgscan, "pgsteal": pgsteal},
    }


def _collect_arm_values(obj: Any, out: list[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "arm" and isinstance(v, str): out.append(v)
            elif k == "arms" and isinstance(v, list): out.extend(x for x in v if isinstance(x, str))
            else: _collect_arm_values(v, out)
    elif isinstance(obj, list):
        for item in obj: _collect_arm_values(item, out)


class TestSreAndStatic137h(unittest.TestCase):
    """Test 1: SRE real 137h parser isolation, adversarial 3-state classifier, and live web static refs."""

    def test_01_sre_parser_3state_classifier_and_live_web_static_audit(self) -> None:
        parsed = parse_sre_137h_memstat(SRE_137H.read_text(encoding="utf-8"))
        c168, cweb, wp = parsed["cgroup_168h"], parsed["cgroup_web"], parsed["web_proc"]
        self.assertEqual((parsed["market_1m_pulses"], parsed["pids_before"]), (8261, {"ENG": 204524, "WEB": 277809, "TG": 204545}))
        self.assertEqual(
            (c168["memory_current_bytes"], c168["memory_stat"]["anon"], c168["memory_stat"]["inactive_file"],
             c168["memory_events"]["high"], c168["memory_stat"]["pgscan"], c168["memory_stat"]["pgsteal"],
             c168["memory_swap_current_bytes"], c168["memory_events"]["oom"], c168["memory_events"]["max"]),
            (859136000, 79466496, 755003392, 244, 70233, 70233, 0, 0, 0),
        )
        self.assertEqual(
            (cweb["memory_current_bytes"], cweb["memory_stat"]["anon"], cweb["memory_stat"]["inactive_file"],
             cweb["memory_events"]["high"], cweb["memory_stat"]["pgscan"], cweb["memory_stat"]["pgsteal"],
             cweb["memory_swap_current_bytes"], cweb["memory_events"]["oom"], cweb["memory_events"]["max"]),
            (162263040, 100184064, 61681664, 235, 30157, 30157, 0, 0, 0),
        )
        self.assertTrue(
            c168["memory_current_bytes"] != cweb["memory_current_bytes"]
            and c168["memory_stat"]["anon"] != cweb["memory_stat"]["anon"]
            and c168["memory_events"]["high"] != cweb["memory_events"]["high"]
            and c168["memory_stat"]["pgscan"] != cweb["memory_stat"]["pgscan"]
        )
        # web_proc exact byte parity
        self.assertEqual((wp["pid"], wp["rss_anon_kib"], wp["rss_file_kib"]), (277809, 97836, 12980))
        self.assertEqual((wp["rss_anon_kib"] * 1024, wp["rss_anon_bytes"]), (100184064, cweb["memory_stat"]["anon"]))
        self.assertEqual((wp["rss_anon_matches_cgroup_anon"], wp["rss_anon_minus_cgroup_anon_bytes"]), (True, 0))

        # Adversarial 3-state classifier verification
        r_real = classify_web_memory_state(cweb, wp, anon_slope_kib_per_h=13.73, current_uptime_h=137.6861)
        r_clean = classify_web_memory_state(_syn_web_cg(cur_mib=162.0, anon_mib=82.0, file_mib=79.0, inact_mib=79.0), anon_slope_kib_per_h=12.0)
        self.assertEqual((r_real["state"], r_real["action_required_before_432h"]), ("PAGE_CACHE_RECLAIMABLE_SAFE", False))
        self.assertEqual((r_clean["state"], r_clean["action_required_before_432h"]), ("PAGE_CACHE_RECLAIMABLE_SAFE", False))

        r_slope = classify_web_memory_state(_syn_web_cg(anon_mib=95.0), anon_slope_kib_per_h=220.0, current_uptime_h=137.6861)
        r_proj = classify_web_memory_state(_syn_web_cg(anon_mib=135.0), anon_slope_kib_per_h=120.0, current_uptime_h=137.6861)
        self.assertEqual((r_slope["state"], r_slope["action_required_before_432h"]), ("ANON_LEAK_WATCH_BELOW_MAX", False))
        self.assertEqual((r_proj["state"], r_proj["action_required_before_432h"]), ("ANON_LEAK_WATCH_BELOW_MAX", False))
        self.assertTrue(160.0 <= r_proj["anon_proj_432h_mib"] < 256.0)

        for label, cg_kw, slope in (
            ("oom", {"ev_oom": 1}, 0.0), ("max", {"ev_max": 1}, 0.0), ("swap", {"swap_b": 4096}, 0.0),
            ("anon_ge_160", {"anon_mib": 160.0, "cur_mib": 170.0}, 0.0),
            ("proj432_ge_256", {"anon_mib": 150.0, "cur_mib": 165.0}, 400.0),
        ):
            res = classify_web_memory_state(_syn_web_cg(**cg_kw), anon_slope_kib_per_h=slope, current_uptime_h=137.6861)
            self.assertEqual((res["state"], res["action_required_before_432h"]), ("ANON_OOM_RISK_BEFORE_432H", True), label)
            if label == "proj432_ge_256":
                self.assertGreaterEqual(res["anon_proj_432h_mib"], 256.0)

        # Live scripts/web_observatory file:line verification on disk
        static = audit_web_observatory_static(WEB_OBS_DIR)
        self.assertTrue(static["all_refs_verified"] and static["global_container_scan"]["zero_unbounded_globals_pass"])
        self.assertGreaterEqual(static["refs_verified_count"], 20)
        all_refs = [*static["ring_buffers"], *static["cold_start_and_disk_streaming"], *static["boundedness_controls"]]
        self.assertEqual(len(all_refs), static["refs_verified_count"])
        file_cache, seen_keys = {}, set()
        for ref in all_refs:
            rel, lineno = ref["file"], ref["line"]
            if rel not in file_cache:
                fpath = REPO_ROOT / rel
                self.assertTrue(fpath.is_file(), f"Missing static ref file: {fpath}")
                file_cache[rel] = fpath.read_text(encoding="utf-8").splitlines()
            lines = file_cache[rel]
            self.assertTrue(1 <= lineno <= len(lines) and ref["excerpt"] in lines[lineno - 1], f"Ref mismatch {rel}:{lineno}")
            if ref["key"] in KEY_STATIC_TOKENS:
                seen_keys.add(ref["key"])
                self.assertIn(KEY_STATIC_TOKENS[ref["key"]], lines[lineno - 1])
        self.assertEqual(seen_keys, set(KEY_STATIC_TOKENS))


class TestLive137hModulesAudit(unittest.TestCase):
    """Tests 2-6: Cached real-data forensic checks across all three Wave 1 137.60h modules."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.mod_sre = run_mod_sre_web_rootcause(SRE_137H, WEB_OBS_DIR, P["sre_115h"], P["sre_112h"])
        cls.mod_w44 = run_mod_wave44_cyc289_aave(
            VAULT_137H, P["v15_137h"], P["opt1_137h"], P["m3m5_137h"],
            vault_112h_ls=P["vault_112h_ls"], opt1_112h_json=P["opt1_112h"], m3m5_115h_json=P["m3m5_115h"],
        )
        cls.mod_r4 = run_mod_r4_cadence_and_pfz(VAULT_137H)

    def test_02_liqs_44_reconciliation_and_drop_m4_interim(self) -> None:
        l44 = self.mod_w44["liquidations_44_and_drop_m4"]
        rec, new15, dm4 = l44["io_reconciliation"], l44["new_15_liquidations"], l44["drop_m4_full_interim_compliance"]
        self.assertEqual((rec["total_liqs"], rec["liq_events_count"], rec["exact_1to1"]), (44, 44, True))
        self.assertEqual((rec["M3"], rec["M5"], rec["M4"], rec["drift_e8"], rec["corrupt_mid_lines"]), (0, 0, 44, 0, 0))
        self.assertEqual((rec["old_112h_liqs"], rec["new_liqs_post_112h"]), (29, 15))
        self.assertEqual((new15["count"], new15["eden_short_share_pct"]), (15, 100.0))
        self.assertEqual((list(new15["by_symbol"].keys()), list(new15["by_side"].keys())), (["EDENUSDT"], ["Short"]))
        self.assertEqual((new15["by_scale"]["Large"]["count"], new15["by_scale"]["Small"]["count"]), (7, 8))
        bursts = new15["micro_bursts"]
        self.assertEqual((len(bursts), [b["count"] for b in bursts], [b["scales"] for b in bursts]), (2, [7, 8], [["Large"], ["Small"]]))
        self.assertTrue(all(b["symbols"] == ["EDENUSDT"] and b["sides"] == ["Short"] for b in bursts))
        self.assertEqual((dm4["c1_thin5_pepe_liq_share_pct"], dm4["c1_pass_interim"]), (100.0, True))
        self.assertGreater(dm4["c2_thin5_pepe_e2_slip_share_pct"], 80.0)
        self.assertTrue(dm4["c2_pass_interim"] and dm4["c3_interim_drag_confirmed"])
        self.assertEqual((dm4["official_cut_432h_met"], dm4["drop_m4_action_allowed_now"]), (False, False))

    def test_03_cycle_289_rc01_conservation_and_aave_l2a_experiment(self) -> None:
        c289 = self.mod_w44["cycle_289_autopsy_rc01"]
        ev, rcpt, rc01, cf = c289["event_id"], c289["satoshi_receipt_e8"], c289["conservation_rc01"], c289["counterfactual_hold_to_137h"]
        self.assertEqual((ev["arm"], ev["tier"], ev["reds_closed"], ev["babies_spared"], len(c289["legs"])), ("M4FortressV3", "Tier2000", 8, 1, 8))
        self.assertEqual(
            (rcpt["cycle_op_gain_e8"], rcpt["flush_gross_e8"], rcpt["taker_fee_paid_at_flush_e8"], rcpt["actual_red_cost_e8"],
             rcpt["net_post_e8"], rcpt["liq_debt_before_e8"], rcpt["liq_debt_after_e8"], rcpt["debt_paid_e8"]),
            (26385919343, -8990963000, 142517184, 9133480184, 17252439159, 37115940580, 19863501421, 17252439159),
        )
        self.assertEqual(-rcpt["flush_gross_e8"] + rcpt["taker_fee_paid_at_flush_e8"], rcpt["actual_red_cost_e8"])
        self.assertEqual(rcpt["cycle_op_gain_e8"] - rcpt["actual_red_cost_e8"], rcpt["net_post_e8"])
        self.assertEqual(rcpt["liq_debt_before_e8"] - rcpt["debt_paid_e8"], rcpt["liq_debt_after_e8"])
        self.assertTrue(all(rc01[k] == 0 for k in ("err_cost_e8", "err_net_e8", "err_debt_e8", "err_wallet_e8", "err_leg_gross_e8", "err_leg_fee_e8", "rc01_err_e8")))
        self.assertEqual(cf["verdict"], "DESTROYED_VALUE_AT_137H")
        self.assertLess(cf["delta_value_created_e2_e8"], 0)

        aave = self.mod_w44["aave_short_l2a_natural_experiment"]
        fam = aave["family_totals_vs_manual_twin"]
        self.assertEqual((aave["l2a_count"], fam["M5"]["l2a_legs"], fam["M4"]["l2a_legs"], aave["twin_count"]), (15, 8, 7, 27))
        self.assertEqual((aave["all_e0_ge_e1_ge_e2"], len(aave["l2a_legs"]), len(aave["twin_legs"])), (True, 15, 27))
        self.assertTrue(all(leg["e0_e8"] >= leg["e1_e8"] >= leg["e2_e8"] and leg["monotonic"] for leg in aave["l2a_legs"]))
        self.assertTrue(all(fam[f]["damage_e1_usd"] > 190.0 and fam[f]["damage_e2_usd"] > 190.0 for f in ("M5", "M4")))

    def test_04_r4_m3m5_isolation_pa02_pfz_manski_and_amplification(self) -> None:
        integ, r4, pfz = self.mod_r4["integrity"], self.mod_r4["r4_cadence_and_pa02"], self.mod_r4["pfz_chronic_partial_zombies"]
        self.assertEqual((integ["m4_rows_excluded_assertion"], integ["drift_e8"], integ["corrupt_mid"], integ["arms_loaded"], integ["portfolios_loaded"]), (0, 0, 0, 10, 40))
        m3_syms = [r["symbol"] for r in r4["M3_11"]["combined_ref_v2"]["symbols"]]
        m5_syms = [r["symbol"] for r in r4["M5_HEAVY_17"]["combined_ref_v2"]["symbols"]]
        self.assertEqual((r4["M3_11"]["combined_ref_v2"]["symbols_count"], len(m3_syms), set(m3_syms)), (11, 11, set(M3_11_SYMS)))
        self.assertEqual((r4["M5_HEAVY_17"]["combined_ref_v2"]["symbols_count"], len(m5_syms), set(m5_syms)), (17, 17, set(M5_HEAVY_17_SYMS)))

        for name, block in (("r4_cadence_and_pa02", r4), ("pfz_chronic_partial_zombies", pfz)):
            blob = json.dumps(block, sort_keys=True)
            for m4_tok in M4_FORBIDDEN_ARM_TOKENS:
                self.assertNotIn(m4_tok, blob, f"M4 arm token {m4_tok} leaked into {name}")
            arms_seen: list[str] = []
            _collect_arm_values(block, arms_seen)
            self.assertTrue(all(not a.startswith("M4") for a in arms_seen), f"M4 arm found in {name}")

        pa02 = r4["pa02_portfolio_breakdown"]
        self.assertEqual(pa02["pa02_granularity"], "PORTFOLIO_LEVEL_ONLY_IN_LATEST_STATE")
        self.assertTrue(all(pa02["by_arm"][a]["arm_total"]["cancel_to_fill_ratio"] > 0.0 for a in ("M3Ref", "M3CycleV2", "M5HeavyRef", "M5HeavyCycleV2")))
        self.assertTrue(all(pa02["by_universe"][u]["cancel_to_fill_ratio"] > 0.0 for u in ("M3_clean_total", "M5_clean_total")))

        census, cases, mb, gate = pfz["census_summary"], pfz["cases"], pfz["exposure_amplification_and_manski_bounds"], pfz["power_and_placebo_gate"]
        self.assertTrue(census["aptusdt_t100_tid649_flagged"])
        flagged = [c for c in cases if c["is_flagged_aptusdt_case"]]
        self.assertEqual(len(flagged), 1)
        apt = flagged[0]
        self.assertEqual((apt["arm"], apt["tier"], apt["trade_id"], apt["symbol"]), ("M5HeavyCycleV2", "Tier100", 649, "APTUSDT"))
        self.assertAlmostEqual(apt["fill_ratio"], 0.1863, delta=1e-3)
        for c in cases:
            self.assertGreater(c["fill_ratio"], 0.0)
            self.assertLess(abs(c["clip_amplification_x"] - (1.0 / c["fill_ratio"])), 1e-3)
            cf = c["cut48_counterfactual"]
            self.assertTrue(cf["manski_pess_e8"] <= cf["base_e8"] <= cf["manski_opt_e8"] and cf["monotonic_pess_le_base_le_opt"])
        self.assertTrue(mb["manski_pess_e8"] <= mb["base_e8"] <= mb["manski_opt_e8"] and mb["monotonic_assert"])
        self.assertLess(census["n_pfz"], 10)
        self.assertEqual((gate["power_status"], gate["placebo_executed"]), ("UNDERPOWERED_N_LT_10", False))

    def test_05_frozen_137h_runners_parity_and_coherence(self) -> None:
        loaded = {}
        for k, path in FROZEN_137H_FILES.items():
            self.assertTrue(path.is_file(), f"Missing frozen 137h JSON: {path}")
            self.assertEqual(len(_sha256_file(path)), 64)
            loaded[k] = _load_json_strict(path)
        v15, opt1, m3m5 = loaded["v15_137h"], loaded["opt1_137h"], loaded["m3m5_137h"]
        self.assertEqual((v15["snapshot_audit"]["global_max_abs_drift_e8"], v15["simulations_e8"]["global_max_abs_drift_e8"], v15["snapshot_audit"]["pulse_seq"]), (0, 0, 8261))
        self.assertTrue(v15["snapshot_audit"]["manual_v15_parity_1to1"]["all_12_exact_zero_diff"])
        self.assertEqual((opt1["snapshot_audit"]["global_max_abs_drift_e8"], opt1["snapshot_audit"]["pulse_seq"]), (0, 8261))
        self.assertEqual((opt1["epistemic_verdict"]["all_drift_zero"], opt1["epistemic_verdict"]["parity_60_exact_zero"], opt1["epistemic_verdict"]["all_e0_ge_e1_ge_e2"]), (True, True, True))
        self.assertEqual((m3m5["ledger_meta"]["global_max_abs_drift_e8"], m3m5["ledger_meta"]["pulse_seq"], m3m5["ledger_meta"]["m4_rows_excluded_assertion"]), (0, 8261, 0))

        syn = self.mod_w44["frozen_runners_112h_to_137h_synthesis"]
        pc = syn["parity_checks"]
        self.assertEqual(
            (pc["v15_drift_e8"], pc["v15_manual_parity_12_of_12"], pc["opt1_drift_zero"],
             pc["opt1_parity_60_exact_zero"], pc["opt1_all_e0_ge_e1_ge_e2"], pc["m3m5_drift_e8"], pc["m3m5_m4_excluded"], pc["t_crit_v4"]),
            (0, True, True, True, True, 0, 0, T_CRIT_V4),
        )
        self.assertEqual(syn["m3m5_defenses_115h_to_137h"]["at_137h"]["near10_total"], m3m5["prune_and_iso"]["isolated_liquidation_real_115h"]["near10_census"]["near_liq_10pct_total"])
        self.assertEqual(syn["v2_nocycle_vs_ref_pure_e2"]["at_137h"]["Full"]["delta_e2_usd"], opt1["bootstrap_inference"]["strategy_duels"]["V2_NOCYCLE_vs_REF_PURE"]["Full"]["ALL"]["delta_e2_usd"])

    def test_06_epistemic_firewall_forbidden_tier_and_nan_inf_rejection(self) -> None:
        self.assertEqual((SCHEMA_VERSION, STAGE_LABEL_137H, K_BUDGET_SPENT, M_CUM_LIVE, T_CRIT_V4), ("audit_v431_137h_v1", "STAGE1_EXPLORATORY_137H", 0, 344, 4.1806))
        self.assertEqual((PROMOTION_FORBIDDEN_LT_432H, NO_TOUCH_PROD_HOST, REAL_TIERS), (True, "sniper-tokio-4", ("Tier100", "Tier200", "Tier1000", "Tier2000")))
        self.assertNotIn(FORBIDDEN_TIER, REAL_TIERS)
        self.assertEqual((self.mod_sre["web_classification"]["state"], self.mod_sre["service_168h_health_verification"]["status"]), ("PAGE_CACHE_RECLAIMABLE_SAFE", "HEALTHY_EMPIRICAL_RECLAIM_PROVEN"))

        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError): sanitize_json({"nested": [1, {"v": bad}]})
        for bad_obj in ({1, 2}, object()):
            with self.assertRaises(TypeError): sanitize_json({"bad": bad_obj})

        self.assertEqual(eval_h43_09_l5_e2(0, 1_000_000_000), (0.0, 0.0, 0, False, False))
        self.assertEqual(eval_h43_09_l5_e2(200_000_000, 1_000_000_000), (0.2, 0.0, 0, False, False))
        r60, b60, s60, g20_60, g100_60 = eval_h43_09_l5_e2(600_000_000, 1_000_000_000)
        self.assertTrue(abs(r60 - 0.6) < 1e-6 and abs(b60 - 7.5) < 1e-6 and (s60, g20_60, g100_60) == (450_000, True, False))
        r150, b150, s150, g20_150, g100_150 = eval_h43_09_l5_e2(1_500_000_000, 1_000_000_000)
        self.assertTrue(abs(r150 - 1.5) < 1e-6 and abs(b150 - 27.5) < 1e-6 and (s150, g20_150, g100_150) == (4_125_000, True, True))
        grid = [eval_h43_09_l5_e2(int(frac * 1_000_000_000), 1_000_000_000) for frac in (0.1, 0.2, 0.6, 1.0, 1.5, 3.0)]
        self.assertTrue(all(grid[i][1] <= grid[i + 1][1] and grid[i][2] <= grid[i + 1][2] for i in range(len(grid) - 1)))

        for name, mod in (("mod_sre", self.mod_sre), ("mod_w44", self.mod_w44), ("mod_r4", self.mod_r4)):
            txt = json.dumps(mod, sort_keys=True, allow_nan=False)
            self.assertNotIn(FORBIDDEN_TIER, txt, f"Forbidden tier found in {name}")
            json.loads(txt, parse_constant=_reject_json_const)


class TestWave3RunnerDeterminismAndContract(unittest.TestCase):
    """Test 7: End-to-end 2x SHA-256 determinism, <=28 KiB MD cap, pure LF, and canonical contract."""

    def test_07_runner_2x_sha256_determinism_and_contract(self) -> None:
        runner = importlib.import_module("audit_v431_137h_runner")
        self.assertTrue(callable(getattr(runner, "main", None)))
        with tempfile.TemporaryDirectory() as td:
            j1, m1 = Path(td) / "audit_137h_1.json", Path(td) / "report_137h_1.md"
            j2, m2 = Path(td) / "audit_137h_2.json", Path(td) / "report_137h_2.md"
            with contextlib.redirect_stdout(io.StringIO()):
                rc1 = runner.main(["--vault-dir", str(VAULT_137H), "--sre-file", str(SRE_137H), "--out-json", str(j1), "--out-md", str(m1)])
                rc2 = runner.main(["--vault-dir", str(VAULT_137H), "--sre-file", str(SRE_137H), "--out-json", str(j2), "--out-md", str(m2)])
            self.assertEqual((rc1, rc2), (0, 0))
            jb1, jb2, mb1, mb2 = j1.read_bytes(), j2.read_bytes(), m1.read_bytes(), m2.read_bytes()
            self.assertEqual(hashlib.sha256(jb1).hexdigest(), hashlib.sha256(jb2).hexdigest())
            self.assertEqual(hashlib.sha256(mb1).hexdigest(), hashlib.sha256(mb2).hexdigest())
            self.assertEqual((jb1, mb1), (jb2, mb2))
            self.assertTrue(0 < len(mb1) <= MAX_REPORT_BYTES)
            for raw in (jb1, mb1):
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
                self.assertNotIn(b"\r\n", raw)

            jtxt, mtxt = jb1.decode("utf-8"), mb1.decode("utf-8")
            self.assertTrue(FORBIDDEN_TIER not in jtxt and FORBIDDEN_TIER not in mtxt)
            p = json.loads(jtxt, parse_constant=_reject_json_const)
            sanitize_json(p)
            self.assertEqual(
                (p["schema_version"], p["stage_label"], p["k_budget_spent"], p["m_cum_live"], p["t_crit_v4"],
                 p["promotion_forbidden_lt_432h"], p["no_touch_production"], p["real_tiers"]),
                ("audit_v431_137h_v1", "STAGE1_EXPLORATORY_137H", 0, 344, 4.1806, True, "sniper-tokio-4",
                 ["Tier100", "Tier200", "Tier1000", "Tier2000"]),
            )
            meta, digest = p["meta"], p["frozen_runners_digest"]
            self.assertEqual((meta["global_max_abs_drift_e8"], meta["portfolios_reconciled"], meta["corrupt_mid_lines"]), (0, 64, 0))
            for k in ("v15_137h", "opt1_137h", "m3m5_137h"):
                self.assertIn(k, digest)
                if isinstance(digest[k], dict) and "sha256" in digest[k]:
                    self.assertEqual(digest[k]["sha256"], _sha256_file(FROZEN_137H_FILES[k]))
            for mod_k in ("mod_sre_web_rootcause", "mod_wave44_cyc289_aave", "mod_r4_cadence_and_pfz"):
                self.assertIn(mod_k, p)


if __name__ == "__main__":
    unittest.main(verbosity=2)
