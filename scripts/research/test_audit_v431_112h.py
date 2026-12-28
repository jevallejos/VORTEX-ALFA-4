#!/usr/bin/env python3
"""Black-box deterministic QA test suite for VORTEX-ALFA-4.4 112.44h Forensic Audit.

Verifies exact i128 E8 64/64 reconciliation, 29 liqs & DOTUSDT L2A, SRE MemoryHigh=832 MiB
certification + web watch, M4F3 Tier200 Spared=2 autopsy, 7 frozen 112h JSONs & parity,
K=0 epistemic firewall + NaN/Inf rejection, and 2x SHA-256 runner determinism (<=28 KiB MD).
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

from lab_v44_112h_audit import (  # noqa: E402
    MAX_REPORT_BYTES, M_CUM_LIVE, NO_TOUCH_PROD_HOST, OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS,
    SCHEMA_VERSION, STAGE_LABEL_112H, T_CRIT_V4, eval_h43_09_e2_stress, sanitize_json,
)
from lab_v44_112h_audit.mod_sre_memhigh_and_anomaly import (  # noqa: E402
    assess_memhigh_crossing_112h, parse_sre_112h_memstat, run_mod_sre_memhigh_and_anomaly,
)
from lab_v44_112h_audit.mod_v44_leader_stress import run_mod_v44_leader_stress  # noqa: E402
from lab_v44_112h_audit.mod_wave112_liqs_l2a import run_mod_wave112_liqs_l2a  # noqa: E402
from lab_v44_master42h.loader_42h import load_vault_dataset  # noqa: E402

D42, D63, D88 = (REPO_ROOT / "data_local" / f"audit_v431_{h}" for h in ("42h", "63h", "88h"))
D90, D92, D112 = (REPO_ROOT / "data_local" / f"audit_v431_{h}" for h in ("90h", "92h", "112h"))
VAULT_112H, MEMSTAT_112H, MEMSTAT_88H = D112 / "vault_v4_168h", D112 / "sre_112h_memory_stat.txt", D88 / "sre_88h_memory_stat.txt"
RUST_CYCLE_FLUSH = REPO_ROOT / "src" / "application" / "ablation_cycle_flush.rs"

FROZEN_112H_FILES: dict[str, Path] = {
    k: D112 / fname for k, fname in (
        ("r1_112h", "lab_v44_r1_112h_results.json"), ("r2_112h", "lab_v44_r2_112h_results.json"),
        ("master_112h", "lab_v44_master_112h_results.json"), ("pruning_112h", "lab_v44_pruning_audit_112h_results.json"),
        ("vault15_112h", "lab_v44_vault15_simple_112h_results.json"), ("opt1_112h", "lab_v44_vault_tier_opt1_112h_results.json"),
        ("zombie_112h", "lab_v44_zombie_audit_112h_results.json"),
    )
}

PROV_FILE_NEEDLES: tuple[tuple[str, Path, str], ...] = (
    ("scan_reds_into_line", RUST_CYCLE_FLUSH, "fn scan_reds_into("),
    ("is_protected_baby_red_call_line", RUST_CYCLE_FLUSH, "is_protected_baby_red("),
    ("telemetry_fn_line", RUST_CYCLE_FLUSH, "pub fn telemetry("),
    ("telemetry_scan_call_line", RUST_CYCLE_FLUSH, "Self::scan_reds_into(l, b, ts, None)"),
    ("telemetry_state_call_line", RUST_CYCLE_FLUSH, "self.state.telemetry(ts, w, v, mature, babies, l_mat)"),
    ("event_babies_spared_line", RUST_CYCLE_FLUSH, "babies_spared: self.flush_babies_spared"),
    ("domain_cycle_flush_telemetry_line", REPO_ROOT / "src/domain/cycle_flush.rs", "pub fn telemetry("),
    ("domain_baby_predicate_line", REPO_ROOT / "src/domain/cycle_flush_types.rs", "pub fn is_protected_baby_red("),
    ("policy_ops_snapshot_telemetry_line", REPO_ROOT / "src/application/ablation_policy_ops.rs", "c.telemetry(&self.ledger"),
    ("web_audit_spared_line", REPO_ROOT / "scripts/web_observatory/vault_builders.py", "Spared={p['babies_spared']}"),
    ("web_ui_bebes_spared_line", REPO_ROOT / "scripts/web_observatory/ui_app_js.py", "Bebes spared:"),
)

RUNNER_META_KEYS = (
    "run_id", "engine_version", "uptime_h_42h", "uptime_h_63h", "uptime_h_88h", "uptime_h_112h",
    "pulse_seq_42h", "pulse_seq_63h", "pulse_seq_88h", "pulse_seq_112h", "ts_ns_88h", "ts_ns_112h",
)


def _load_json(path: Path) -> dict[str, Any]: return json.loads(path.read_text(encoding="utf-8"))
def _sha256_file(path: Path) -> str: return hashlib.sha256(path.read_bytes()).hexdigest()
def _reject_json_const(tok: str) -> Any: raise ValueError(f"Non-finite JSON constant: {tok}")


def _synthetic_112h_memstat_txt(
    *, cur_b: int = 871_571_456, high_b: int = 872_415_232, swap_b: int = 0,
    ev_high: int = 20, ev_oom: int = 0, ev_max: int = 0, ev_sock: int = 0,
    psi_some_avg10: float = 0.0, psi_full_avg10: float = 0.0, psi_total: int = 500,
    anon_b: int = 78_057_472, file_b: int = 769_273_856, inact_file_b: int = 769_118_208,
    pgscan: int = 10_000, pgsteal: int = 10_000,
    web_cur_b: int = 83_886_080, web_high_b: int = 167_772_160, web_swap_b: int = 0, web_anon_b: int = 75_497_472,
) -> str:
    """Build deterministic synthetic 112h cgroup v2 memory/events/PSI capture."""
    return (
        "=== SRE MEMORY.STAT, EVENTS & PSI CHECK (SYNTHETIC) ===\n"
        "UTC: 2026-12-28 20:28:29 UTC\nMARKET_1M_PULSES: 6746\nPIDS_BEFORE: ENG=1001 WEB=1002 TG=1003\n"
        "--- CGROUP 168H: /sys/fs/cgroup/system.slice/vortex-alfa4-168h.service ---\n"
        f"memory.current={cur_b}\nmemory.high={high_b}\nmemory.max=1073741824\nmemory.swap.current={swap_b}\n"
        "--- 168H memory.events ---\n"
        f"low 0\nhigh {ev_high}\nmax {ev_max}\noom {ev_oom}\noom_kill 0\noom_group_kill 0\nsock_throttled {ev_sock}\n"
        "--- 168H memory.pressure ---\n"
        f"some avg10={psi_some_avg10:.2f} avg60=0.00 avg300=0.00 total={psi_total}\n"
        f"full avg10={psi_full_avg10:.2f} avg60=0.00 avg300=0.00 total={psi_total}\n"
        "--- 168H memory.stat (key fields) ---\n"
        f"anon {anon_b}\nfile {file_b}\nkernel_stack 81920\npagetables 401408\nsock 0\n"
        f"inactive_file {inact_file_b}\nactive_file 0\nslab 23344600\npgscan {pgscan}\npgsteal {pgsteal}\n"
        "--- CGROUP WEB: /sys/fs/cgroup/system.slice/vortex-alfa4-web.service ---\n"
        f"memory.current={web_cur_b}\nmemory.high={web_high_b}\nmemory.max=268435456\nmemory.swap.current={web_swap_b}\n"
        f"anon {web_anon_b}\nfile 8000000\ninactive_file 8000000\nslab 81416\n"
        "--- free -m ---\nMem: 1905 488 57 2 1432 1416\nSwap: 2047 0 2047\n"
        "--- df -h / ---\n/dev/root 19G 6.2G 13G 34% /\n"
        "--- ps RSS (KiB) ---\n 1002 90000 180000 151700 /usr/bin/python3 scripts/vortex_paper_ablation_web.py\n"
        "--- vault_v4_168h size ---\n802M\t/home/ubuntu/vortex-alfa-4/data_local/vault_v4_168h\n"
    )


class TestAdversarialBlackBoxUnits(unittest.TestCase):
    """Fast deterministic unit & synthetic SRE edge-case tests without vault reload."""

    def test_sanitize_json_rejects_nan_inf_and_h43_09_piecewise(self) -> None:
        """Verify strict NaN/Inf/type rejection and H43-09 L5 slippage formula."""
        for bad_val in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError):
                sanitize_json({"nested": [1, {"x": bad_val}]})
        with self.assertRaises(TypeError):
            sanitize_json({"unsupported": {1, 2}})
        ok = {"k": 0, "m": M_CUM_LIVE, "t": T_CRIT_V4, "flags": [True, None, "ok"]}
        self.assertEqual(sanitize_json(ok), ok)
        self.assertEqual(eval_h43_09_e2_stress(200_000_000, 1_000_000_000), (0.2, 0.0, 0, False, False))
        r, bps, slip, g20, g100 = eval_h43_09_e2_stress(600_000_000, 1_000_000_000)
        self.assertAlmostEqual(r, 0.6, places=6)
        self.assertAlmostEqual(bps, 2.0, places=6)
        self.assertEqual((slip, g20, g100), (120_000, True, False))
        self.assertEqual(eval_h43_09_e2_stress(100_000_000_000, 1_000_000_000), (100.0, 500.0, 5_000_000_000, True, True))
        self.assertEqual(eval_h43_09_e2_stress(0, 100), (0.0, 0.0, 0, False, False))

    def test_sre_memstat_parser_real_112h_and_synthetic_classifier(self) -> None:
        """Verify real 112h memory.stat/events/PSI and synthetic edge-case classifications."""
        real = parse_sre_112h_memstat(MEMSTAT_112H.read_text(encoding="utf-8"))
        self.assertEqual((real["memory_events"]["high"], real["memory_events"]["oom"], real["memory_swap_current_bytes"]), (35, 0, 0))
        self.assertEqual((real["reclaim_counters"]["pgscan"], real["reclaim_counters"]["pgsteal"]), (17298, 17298))
        for grp in ("some", "full"):
            self.assertEqual(tuple(real["memory_pressure"][grp][k] for k in ("avg10", "avg60", "avg300", "total_us")), (0.0, 0.0, 0.0, 747))
        self.assertGreater(real["cgroup_web"]["anon_share_pct"], 85.0)
        cert = assess_memhigh_crossing_112h(real, {"uptime_secs": 404_768})
        self.assertEqual((cert["reclaim_without_throttling_proven"], cert["risk_tier"], cert["web_cgroup_status"]), (True, "HEALTHY_EMPIRICAL_RECLAIM_PROVEN", "WATCH_WEB_ANON_DOMINATED"))
        # Synthetic edge cases: healthy reclaim, pre-crossing, PSI throttle, low steal ratio, swap/OOM, web breach
        c_ok = assess_memhigh_crossing_112h(parse_sre_112h_memstat(_synthetic_112h_memstat_txt()))
        self.assertEqual((c_ok["reclaim_without_throttling_proven"], c_ok["risk_tier"], c_ok["web_cgroup_status"]), (True, "HEALTHY_EMPIRICAL_RECLAIM_PROVEN", "HEALTHY_WEB_CGROUP"))
        c_pre = assess_memhigh_crossing_112h(parse_sre_112h_memstat(_synthetic_112h_memstat_txt(ev_high=0, pgscan=0, pgsteal=0, psi_total=0)))
        self.assertEqual((c_pre["reclaim_without_throttling_proven"], c_pre["cgroup_168h_tier"]), (False, "PRE_CROSSING_PAGE_CACHE_DOMINATED"))
        for kw in ({"psi_some_avg10": 1.25}, {"pgscan": 10_000, "pgsteal": 5_000}):
            c_deg = assess_memhigh_crossing_112h(parse_sre_112h_memstat(_synthetic_112h_memstat_txt(**kw)))
            self.assertEqual((c_deg["reclaim_without_throttling_proven"], c_deg["cgroup_168h_tier"]), (False, "DEGRADED_PSI_THROTTLING_OR_INEFFICIENT_RECLAIM"))
        for kw in ({"swap_b": 1_048_576}, {"ev_oom": 1}):
            c_crit = assess_memhigh_crossing_112h(parse_sre_112h_memstat(_synthetic_112h_memstat_txt(**kw)))
            self.assertEqual((c_crit["reclaim_without_throttling_proven"], c_crit["risk_tier"]), (False, "CRITICAL_SWAP_OOM_OR_ANON_PRESSURE"))
        for kw in ({"web_cur_b": 167_772_160}, {"web_swap_b": 4096}):
            c_web = assess_memhigh_crossing_112h(parse_sre_112h_memstat(_synthetic_112h_memstat_txt(**kw)))
            self.assertEqual((c_web["web_cgroup_status"], c_web["risk_tier"]), ("CRITICAL_WEB_SWAP_OR_HIGH_BREACHED", "CRITICAL_WEB_SWAP_OR_HIGH_BREACHED"))


class TestLive112hModulesAudit(unittest.TestCase):
    """Cached deterministic forensic checks across all three Wave 1 modules on 112.44h data."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.ds = load_vault_dataset(VAULT_112H)
        m42, m63 = _load_json(D42 / "lab_v44_master42h_results.json"), _load_json(D63 / "lab_v44_master_63h_results.json")
        m88, m112 = _load_json(D88 / "lab_v44_master_88h_results.json"), _load_json(FROZEN_112H_FILES["master_112h"])
        p63, p88, p112 = _load_json(D63 / "lab_v44_pruning_audit_63h_results.json"), _load_json(D88 / "lab_v44_pruning_audit_88h_results.json"), _load_json(FROZEN_112H_FILES["pruning_112h"])
        v15_90, v15_112 = _load_json(D90 / "lab_v44_vault15_simple_90h_results.json"), _load_json(FROZEN_112H_FILES["vault15_112h"])
        opt1_90, opt1_112 = _load_json(D90 / "lab_v44_vault_tier_opt1_90h_results.json"), _load_json(FROZEN_112H_FILES["opt1_112h"])
        z92, z112, ls88 = _load_json(D92 / "lab_v44_zombie_audit_92h_results.json"), _load_json(FROZEN_112H_FILES["zombie_112h"]), _load_json(D88 / "vault_v4_168h" / "latest_state.json")
        cls.mod1 = run_mod_wave112_liqs_l2a(cls.ds, m88, m112, p88, p112, z112)
        cls.mod2 = run_mod_sre_memhigh_and_anomaly(cls.ds, VAULT_112H, MEMSTAT_112H, MEMSTAT_88H, p112, RUST_CYCLE_FLUSH)
        cls.mod3 = run_mod_v44_leader_stress(cls.ds, m42, m63, m88, m112, p63, p88, p112, v15_90, v15_112, opt1_90, opt1_112, z92, z112, ls88)

    def test_01_exact_i128_e8_reconciliation_64_portfolios(self) -> None:
        """Verify 0-drift 64/64 portfolio accounting, 0 corrupt mid lines, and finite outputs."""
        meta, snaps = self.ds["meta"], self.ds["latest_state"]["snapshots"]
        self.assertEqual((meta["global_max_abs_drift_e8"], len(snaps), self.ds["regime_drift_nonzero"]), (0, 64, 0))
        self.assertEqual(max(abs(int(s.get("max_abs_drift_e8", 0))) for s in snaps), 0)
        self.assertEqual((meta["total_truncated_tail_lines"], len(meta["corrupt_mid_lines"]), meta["duplicate_trade_keys"]), (0, 0, 0))
        cov = self.mod2["rss_series_ols_0_to_112h"]["regime_1m_pulse_coverage"]
        self.assertEqual((cov["complete_0_to_max_pass"], cov["max_pulse_seq"]), (True, 6746))
        for mod in (self.mod1, self.mod2, self.mod3):
            sanitize_json(mod)

    def test_02_liqs_29_near10_dot_l2a_and_m3ref(self) -> None:
        """Verify exact 29 liqs (12+17), n_eff=3<5, near10 44->90, DOT M3 L2A, and M3Ref lead."""
        liq = self.mod1["liquidations_and_near10_autopsy"]
        cnt = liq["counts"]
        self.assertEqual((cnt["total_liqs"], cnt["liq_events_count"], cnt["exact_trade_event_1to1"]), (29, 29, True))
        self.assertEqual((cnt["m3_liqs"], cnt["m5_liqs"], cnt["m4_liqs"]), (0, 0, 29))
        self.assertEqual((cnt["prev_88h_liqs"], cnt["new_liqs"], cnt["ex_strk_liqs"]), (12, 17, 3))
        new_sym, new_side = liq["new_17_grouped"]["by_symbol"], liq["new_17_grouped"]["by_side"]
        self.assertEqual((new_sym["STRKUSDT"]["count"], new_sym["EDENUSDT"]["count"]), (14, 3))
        self.assertEqual((list(new_side.keys()), new_side["Long"]["count"], liq["ex_strk_liquidations"]["symbols"]), (["Long"], 17, ["EDENUSDT"]))
        neff = liq["n_eff_update"]
        self.assertEqual((neff["n_eff_liq_112h"], neff["liq_underpowered_lt_5"]), (3, True))
        self.assertLess(neff["n_eff_liq_112h"], 5)
        n10 = liq["near10_blackbox_progression"]["near_liq_10pct_events"]
        self.assertEqual((n10["at_88h"], n10["new_88_to_112"], n10["at_112h"]), (44, 46, 90))

        l2 = self.mod1["l2a_and_l2b_autopsy"]
        self.assertTrue(l2["join_integrity"]["exact_1to1"])
        dot = l2["dotusdt_long_verification"]
        self.assertEqual((dot["first_m3_l2a_confirmed"], dot["l2a_count"], dot["m3ref_l2a_count"], dot["m3target01_l2a_count"], dot["m5_total_l2a_count"]),
                         (True, 1, 0, 1, 0))
        ev0 = dot["events"][0]
        self.assertEqual((ev0["arm"], ev0["tier"], ev0["symbol"], ev0["side"]), ("M3Target01", "Tier1000", "DOTUSDT", "Long"))
        flip = l2["l2a_counterfactual_balance_flip_check"]
        self.assertEqual((flip["at_112h_n44"]["monotonic_e0_ge_e1_ge_e2"], flip["cumulative_flipped_positive_e1"]), (True, False))
        self.assertLess(flip["at_112h_n44"]["saved_vs_cf_e1_e8"], 0)
        self.assertGreater(flip["by_driver_112h"]["M4Ref_all"]["saved_vs_cf_e1_e8"], 0)
        self.assertLess(flip["by_driver_112h"]["M4Target01_all"]["saved_vs_cf_e1_e8"], 0)
        self.assertTrue(all(flip["p88_p112_exact_e8_match"].values()))
        m3 = self.mod1["m3ref_realized_vs_mtm_leadership"]
        self.assertEqual((m3["m3ref_still_leads_m3"], m3["m3_mtm_ranking_112h"][0]["arm"]), (True, "M3Ref"))

    def test_03_sre_live_112h_reclaim_and_web_432h_watch(self) -> None:
        """Verify live 112h SRE MemoryHigh=832 MiB certification and web cgroup 432h watch."""
        cert = self.mod2["memhigh_832_crossing_certification"]
        self.assertEqual((cert["events_high"], cert["events_oom_total"], cert["swap_current_bytes"]), (35, 0, 0))
        self.assertEqual((cert["pgscan"], cert["pgsteal"], cert["steal_to_scan_pct"]), (17298, 17298, 100.0))
        self.assertEqual((cert["psi_avgs_exact_zero"], cert["psi_some_total_us"], cert["psi_full_total_us"], cert["reclaim_without_throttling_proven"]),
                         (True, 747, 747, True))
        web = self.mod2["web_cgroup_audit"]
        self.assertGreater(web["cgroup_112h"]["anon_share_pct"], 85.0)
        self.assertGreater(web["longitudinal_88h_to_112h"]["slope_kib_per_h"], 0.0)
        wproj = web["projections_model_proxy"]["cgroup_current"]
        self.assertEqual((wproj["risks_touching_160mib_before_432h"], wproj["risks_touching_256mib_before_432h"], web["verdict_before_432h"]),
                         (True, False, "WATCH_MAY_TOUCH_160MIB_HIGH_BEFORE_432H_NO_OOM_RISK"))
        self.assertTrue(self.mod2["disk_and_ram_projections_168h_432h"]["disk_vault_and_root"]["safe_disk_margin_gt_10gib_at_432h"])

    def test_04_m4f3_t200_spared_2_forensic_autopsy(self) -> None:
        """Verify M4F3 Tier200 Spared=2 is live preview (0 flushes, Cyc=0) with exact e8 & Rust lines."""
        anom = self.mod2["m4f3_t200_spared_anomaly_autopsy"]
        self.assertEqual((anom["events_verification"]["m4f3_cycle_flush_events"], anom["latest_snapshot"]["cycles_completed"],
                          anom["events_verification"]["cycles_completed_ever_gt0"]), (0, 0, False))
        self.assertEqual((anom["is_bloque_a_bug"], anom["is_accounting_or_engine_bug"], anom["classification"]),
                         (False, False, "EXPECTED_BEHAVIOR_LIVE_WATCHING_PREVIEW_WITH_UI_LABEL_AMBIGUITY"))
        self.assertEqual((anom["exact_reconciliation"]["mature_red_cost_exact_match"], anom["exact_reconciliation"]["protected_babies_exact_match"]),
                         (True, True))

        ops = [o for o in self.ds["latest_state"]["open_positions"] if o["arm"] == "M4FortressV3" and o["tier"] == "Tier200"]
        babies, matures = [o for o in ops if o["symbol"] == "EDENUSDT"], [o for o in ops if o["symbol"] != "EDENUSDT"]
        self.assertEqual((len(ops), len(matures), len(babies)), (5, 4, 1))
        self.assertEqual(sum(-int(o["upnl_e8"]) for o in matures), anom["latest_snapshot"]["red_close_cost_e8"])
        self.assertEqual(sum(int(o["upnl_e8"]) for o in ops), anom["latest_snapshot"]["unrealized_pnl_e8"])

        prov = anom["rust_code_provenance"]
        for key, fpath, needle in PROV_FILE_NEEDLES:
            self.assertTrue(fpath.is_file(), f"Missing provenance file: {fpath}")
            lineno = prov.get(key)
            self.assertIsInstance(lineno, int, f"Missing line number for {key}")
            lines = fpath.read_text(encoding="utf-8").splitlines()
            self.assertTrue(1 <= lineno <= len(lines))
            self.assertIn(needle, lines[lineno - 1], f"{key} line {lineno} mismatch in {fpath.name}")

    def test_05_seven_frozen_112h_jsons_parity_crit_and_mechanisms(self) -> None:
        """Verify all 7 frozen 112h JSONs, 60/60 exact parity, CRIT_2/3, V4==V3, A2.4=0, VolCap 392."""
        for k, path in FROZEN_112H_FILES.items():
            self.assertTrue(path.is_file(), f"Missing frozen JSON: {k}")
            self.assertEqual(len(_sha256_file(path)), 64)
            sanitize_json(_load_json(path))

        par = self.mod3["leader_stress_112h"]["parity_audit_v15_vs_opt1_112h"]
        self.assertEqual((par["independent_112h_exact_zero"], par["independent_112h_max_abs_diff_e8"], par["independent_112h_pairs_checked"]),
                         (True, 0, 60))
        spot = self.mod3["crit_rules_92h_to_112h"]["spotlights"]
        self.assertGreater(spot["CRIT_3"]["p_placebo_92_to_112"][1], 0.30)
        self.assertEqual(spot["CRIT_3"]["verdict_112h"], "REJECT_FAILS_E2_GATE")
        c2b = spot["CRIT_2"]["zero_complacency_blocks"]
        self.assertLess(c2b["ex_strk_pure_dE2_usd"], 0.0)
        self.assertTrue(c2b["ex_strk_pure_dE2_negative"] and c2b["n_eff_liq_waves"] < 5)

        mech = self.mod3["mechanisms_audit_112h"]
        v4v3 = mech["v3_v4_t1_audit"]["m4_v4_minus_v3_exact_e8"]
        self.assertEqual((v4v3["large_exact_zero"], v4v3["large_diff_e8"]), (True, 0))
        a24 = mech["storm_shield_a24_audit"]
        self.assertEqual((a24["all_64_zero"], a24["portfolios_audited"], a24["total_a24_vetoes"]), (True, 64, 0))
        vc = mech["volcap_120_audit"]
        self.assertEqual((vc["m3_volcap_112h"], vc["m5_volcap_112h"]), (0, 0))
        for arm in ("M4FortressV3", "M4TargetV3", "M4TargetV4"):
            self.assertEqual((vc["m4_arms_by_tier"][arm]["by_tier"]["Tier1000"]["delta"],
                              vc["m4_arms_by_tier"][arm]["by_tier"]["Tier2000"]["delta"]), (392, 392))
        self.assertEqual(vc["m4_arms_by_tier"]["M4Manual"]["large_delta"], 392)

    def test_06_epistemic_firewall_k0_no_touch_and_t_crit(self) -> None:
        """Verify K=0 budget, M_cum=344, t_crit=4.1806, 0/17 passing pairs, and NO-TOUCH gate."""
        bud = self.mod3["statistical_budget_and_no_touch"]
        self.assertEqual((bud["k_budget_spent"], bud["k_all_zero_verified"], bud["m_cum_live"], bud["t_crit"]),
                         (0, True, M_CUM_LIVE, T_CRIT_V4))
        self.assertEqual((bud["promotion_forbidden_lt_432h"], bud["official_cut_hours"], bud["official_cut_clt"]),
                         (True, OFFICIAL_CUT_HOURS, OFFICIAL_CUT_CLT))
        self.assertEqual((bud["no_touch_prod_host"], bud["no_touch_verified"]), (NO_TOUCH_PROD_HOST, True))
        self.assertEqual((bud["master_pairs_total"], bud["master_pairs_passing"], bud["all_zero_passing_t_crit"]), (17, 0, True))
        self.assertLess(bud["master_max_abs_t_nw6"], T_CRIT_V4)


class TestWave3RunnerDeterminismAndContract(unittest.TestCase):
    """End-to-end 2x SHA-256 determinism, <=28 KiB MD cap, and frozen Wave 3 runner contract."""

    def test_07_runner_2x_sha256_determinism_md_cap_and_contract(self) -> None:
        """Execute audit_v431_112h_runner.main twice into temp dirs without touching DOCS/data_local."""
        runner = importlib.import_module("audit_v431_112h_runner")
        self.assertTrue(callable(getattr(runner, "main", None)) and callable(getattr(runner, "run_112h_audit_pipeline", None)))

        with tempfile.TemporaryDirectory() as td:
            j1, m1 = Path(td) / "audit_112h_1.json", Path(td) / "report_112h_1.md"
            j2, m2 = Path(td) / "audit_112h_2.json", Path(td) / "report_112h_2.md"
            with contextlib.redirect_stdout(io.StringIO()):
                rc1 = runner.main(["--out-json", str(j1), "--out-md", str(m1)])
                rc2 = runner.main(["--out-json", str(j2), "--out-md", str(m2)])
            self.assertEqual((rc1, rc2), (0, 0))

            jb1, jb2, mb1, mb2 = j1.read_bytes(), j2.read_bytes(), m1.read_bytes(), m2.read_bytes()
            self.assertEqual(hashlib.sha256(jb1).hexdigest(), hashlib.sha256(jb2).hexdigest())
            self.assertEqual(hashlib.sha256(mb1).hexdigest(), hashlib.sha256(mb2).hexdigest())
            self.assertEqual((jb1, mb1), (jb2, mb2))
            self.assertTrue(0 < len(mb1) <= MAX_REPORT_BYTES)
            for raw in (jb1, mb1):
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
                self.assertNotIn(b"\r\n", raw)
            mb1.decode("utf-8")

            p = json.loads(jb1.decode("utf-8"), parse_constant=_reject_json_const)
            sanitize_json(p)
            self.assertEqual((p["schema_version"], p["stage_label"], p["k_budget_spent"], p["m_cum_live"], p["t_crit_v4"]),
                             (SCHEMA_VERSION, STAGE_LABEL_112H, 0, M_CUM_LIVE, T_CRIT_V4))
            self.assertEqual((p["official_cut_clt"], p["official_cut_hours"], p["promotion_forbidden_lt_432h"], p["no_touch_production"]),
                             (OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, True, NO_TOUCH_PROD_HOST))
            self.assertTrue(p["epistemic_tag"] and p["epistemic_labels"])

            meta = p["meta"]
            for req in RUNNER_META_KEYS:
                self.assertIn(req, meta)
            self.assertEqual((meta["global_max_abs_drift_e8"], meta["portfolios_reconciled"], meta["exact_e8_64_pass"],
                              meta["total_truncated_tail_lines"], meta["corrupt_mid_lines_count"]), (0, 64, True, 0, 0))

            digest = p["frozen_runners_digest"]
            for k, path in FROZEN_112H_FILES.items():
                self.assertIn(k, digest)
                self.assertTrue(digest[k]["relpath"])
                self.assertEqual(digest[k]["sha256"], _sha256_file(path))
            for mod_k in ("mod_wave112_liqs_l2a", "mod_sre_memhigh_and_anomaly", "mod_v44_leader_stress"):
                self.assertIn(mod_k, p)


if __name__ == "__main__":
    unittest.main(verbosity=2)
