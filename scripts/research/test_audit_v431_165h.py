#!/usr/bin/env python3
"""Black-box adversarial QA test suite for VORTEX-ALFA-4.4 165h Forensic Audit.

Verifies dual-cgroup SRE 165h parser/reclaim/3-state classifier, 59/59 liqs + M4Manual T2000
first liq + DROP_M4_FULL gate, M3 Long reversion + V2-Ref decomposition + UNIUSDT L2A +
fast_dd_500bp/near10 shift, M4F3 cycles #289-#292 RC-01 conservation, strict M3/M5 isolation
in R4/L5/10-slot caveat/PFZ Manski, frozen 165h runner parity + 3-checkpoint evolution,
K=0 epistemic firewall + NaN/Inf rejection, and Wave 3 runner 2x SHA-256 determinism.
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

from lab_v44_165h_audit import (  # noqa: E402
    DEFAULT_PATHS, K_BUDGET_SPENT, M3_11_SYMS, M5_HEAVY_17_SYMS, MAX_REPORT_BYTES,
    M_CUM_LIVE, NO_TOUCH_PROD_HOST, PROMOTION_FORBIDDEN_LT_432H, REAL_TIERS,
    SCHEMA_VERSION, STAGE_LABEL_165H, T_CRIT_V4, eval_h43_09_l5_e2, sanitize_json,
)
from lab_v44_165h_audit.mod_m3_regime_flip_and_l2a import run_mod_m3_regime_flip_and_l2a  # noqa: E402
from lab_v44_165h_audit.mod_r4_pfz_and_sre_165h import (  # noqa: E402
    classify_web_memory_state, parse_sre_memstat, run_mod_r4_pfz_and_sre_165h,
)
from lab_v44_165h_audit.mod_wave59_cyc292_leaders import run_mod_wave59_cyc292_leaders  # noqa: E402

MIB, FORBIDDEN_TIER = 1_048_576, "Tier" + "500"
P = {k: REPO_ROOT / v for k, v in DEFAULT_PATHS.items()}
VAULT_165H, SRE_165H = P["vault_165h"], P["sre_165h"]
FROZEN_165H_FILES: dict[str, Path] = {k: P[k] for k in ("v15_165h", "opt1_165h", "m3m5_165h")}
M4_FORBIDDEN_ARM_TOKENS: tuple[str, ...] = (
    "M4Ref", "M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Target01", "M4Manual",
    "M4_Ref", "M4_FortressV3", "M4_TargetV3", "M4_TargetV4", "M4_Target01", "M4_Manual",
)
RC01_ERR_KEYS: tuple[str, ...] = (
    "err_cost_e8", "err_net_e8", "err_debt_e8", "err_wallet_e8", "err_leg_gross_e8", "err_leg_fee_e8", "rc01_err_e8",
)


def _reject_json_const(tok: str) -> Any: raise ValueError(f"Non-finite JSON constant: {tok}")
def _sha256_file(path: Path) -> str: return hashlib.sha256(path.read_bytes()).hexdigest()
def _load_json_strict(path: Path) -> dict[str, Any]:
    obj = json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_json_const)
    sanitize_json(obj)
    return obj


def _syn_web_cg(
    *, cur_mib: float = 115.0, anon_mib: float = 98.0, file_mib: float = 15.0, inact_mib: float = 15.0,
    swap_b: int = 0, ev_high: int = 235, ev_max: int = 0, ev_oom: int = 0, pgscan: int = 42_000, pgsteal: int = 42_000,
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


class TestLive165hModulesAudit(unittest.TestCase):
    """Tests 1-6: Cached real-data forensic checks across all three Wave 1 165h modules."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.mod_m3 = run_mod_m3_regime_flip_and_l2a(VAULT_165H, vault_137h_ls=P["vault_137h_ls"], opt1_165h_json=P["opt1_165h"])
        cls.mod_w59 = run_mod_wave59_cyc292_leaders(
            VAULT_165H, P["v15_165h"], P["opt1_165h"], P["m3m5_165h"], vault_137h_ls=P["vault_137h_ls"],
            opt1_112h_json=P["opt1_112h"], opt1_137h_json=P["opt1_137h"], m3m5_115h_json=P["m3m5_115h"], m3m5_137h_json=P["m3m5_137h"],
        )
        cls.mod_r4 = run_mod_r4_pfz_and_sre_165h(VAULT_165H, SRE_165H, sre_137h_path=P["sre_137h"], sre_115h_path=P["sre_115h"], sre_112h_path=P["sre_112h"])

    def test_01_sre_165h_dual_cgroup_parser_reclaim_and_3state_classifier(self) -> None:
        parsed = parse_sre_memstat(SRE_165H.read_text(encoding="utf-8"))
        c168, cweb, wp = parsed["cgroup_168h"], parsed["cgroup_web"], parsed["web_proc"]
        self.assertEqual((parsed["market_1m_pulses"], parsed["pids_before"]), (9961, {"ENG": 204524, "WEB": 277809, "TG": 204545}))
        cg_tuple = lambda c: (
            c["memory_current_bytes"], c["memory_stat"]["anon"], c["memory_stat"]["inactive_file"],
            c["memory_events"]["high"], c["memory_stat"]["pgscan"], c["memory_stat"]["pgsteal"],
            c["memory_swap_current_bytes"], c["memory_events"]["oom"], c["memory_events"]["max"],
        )
        self.assertEqual(cg_tuple(c168), (867196928, 79667200, 762445824, 556, 128095, 128094, 0, 0, 0))
        self.assertEqual(cg_tuple(cweb), (115965952, 103665664, 11866112, 235, 42345, 42345, 0, 0, 0))
        self.assertTrue(all(a != b for a, b in zip(cg_tuple(c168)[:6], cg_tuple(cweb)[:6])))
        self.assertEqual((wp["pid"], wp["rss_anon_kib"], wp["rss_file_kib"]), (277809, 101236, 13044))
        self.assertEqual((wp["rss_anon_kib"] * 1024, wp["rss_anon_bytes"], cweb["memory_stat"]["anon"]), (103665664, 103665664, 103665664))
        self.assertEqual((wp["rss_anon_matches_cgroup_anon"], wp["rss_anon_minus_cgroup_anon_bytes"]), (True, 0))

        sre = self.mod_r4["sre_165h_verification"]
        rd, wc, h168 = sre["reclaim_drop_verification"], sre["web_classification"], sre["service_168h_health_verification"]
        self.assertTrue(rd["page_cache_reclaim_drop_confirmed"] and rd["rss_anon_exact_byte_parity"] and rd["web_events_high_unchanged_since_137h"])
        self.assertTrue(rd["captured_165h_current_mib"] < rd["captured_137h_current_mib"] and rd["delta_current_137_to_165_mib"] < 0.0)
        self.assertTrue(rd["web_inactive_file_165h_mib"] < rd["web_inactive_file_137h_mib"] and rd["delta_inactive_file_137_to_165_mib"] < 0.0)
        self.assertEqual((rd["rss_anon_minus_cgroup_anon_bytes"], wc["state"], wc["action_required_before_432h"]), (0, "PAGE_CACHE_RECLAIMABLE_SAFE", False))
        self.assertEqual((h168["status"], h168["action_required_before_432h"]), ("HEALTHY_EMPIRICAL_RECLAIM_PROVEN", False))

        r_real = classify_web_memory_state(cweb, wp, anon_slope_kib_per_h=rd["anon_slope_137_to_165_kib_per_h"], current_uptime_h=166.0367)
        r_clean = classify_web_memory_state(_syn_web_cg(cur_mib=115.0, anon_mib=95.0), anon_slope_kib_per_h=40.0, current_uptime_h=166.0367)
        self.assertEqual((r_real["state"], r_real["action_required_before_432h"]), ("PAGE_CACHE_RECLAIMABLE_SAFE", False))
        self.assertEqual((r_clean["state"], r_clean["action_required_before_432h"]), ("PAGE_CACHE_RECLAIMABLE_SAFE", False))
        r_slope = classify_web_memory_state(_syn_web_cg(anon_mib=98.0), anon_slope_kib_per_h=200.0, current_uptime_h=166.0367)
        r_proj = classify_web_memory_state(_syn_web_cg(anon_mib=135.0), anon_slope_kib_per_h=120.0, current_uptime_h=166.0367)
        self.assertEqual((r_slope["state"], r_slope["action_required_before_432h"]), ("ANON_LEAK_WATCH_BELOW_MAX", False))
        self.assertEqual((r_proj["state"], r_proj["action_required_before_432h"]), ("ANON_LEAK_WATCH_BELOW_MAX", False))
        self.assertTrue(160.0 <= r_proj["anon_proj_432h_mib"] < 256.0)
        for label, cg_kw, slope in (
            ("oom", {"ev_oom": 1}, 0.0), ("max", {"ev_max": 1}, 0.0), ("swap", {"swap_b": 4096}, 0.0),
            ("anon_ge_160", {"anon_mib": 160.0, "cur_mib": 170.0}, 0.0), ("proj432_ge_256", {"anon_mib": 150.0, "cur_mib": 165.0}, 420.0),
        ):
            res = classify_web_memory_state(_syn_web_cg(**cg_kw), anon_slope_kib_per_h=slope, current_uptime_h=166.0367)
            self.assertEqual((res["state"], res["action_required_before_432h"]), ("ANON_OOM_RISK_BEFORE_432H", True), label)
            if label == "proj432_ge_256":
                self.assertGreaterEqual(res["anon_proj_432h_mib"], 256.0)

    def test_02_liqs_59_reconciliation_m4manual_first_liq_and_drop_m4(self) -> None:
        l59 = self.mod_w59["liquidations_59_and_drop_m4"]
        rec, n15, m4m, dm4 = l59["io_reconciliation"], l59["new_15_liquidations"], l59["m4manual_tier2000_first_liq"], l59["drop_m4_full_interim_compliance"]
        self.assertEqual((rec["total_liqs"], rec["liq_events_count"], rec["exact_1to1"], rec["old_137h_liqs"], rec["new_liqs_post_137h"]), (59, 59, True, 44, 15))
        self.assertEqual((rec["M3"], rec["M5"], rec["M4"], rec["drift_e8"], rec["corrupt_mid_lines"]), (0, 0, 59, 0, 0))
        self.assertEqual((n15["count"], len(n15["items"]), n15["strk_short_share_pct"], list(n15["by_symbol"]), list(n15["by_side"])), (15, 15, 100.0, ["STRKUSDT"], ["Short"]))
        self.assertTrue(all(x["symbol"] == "STRKUSDT" and x["side"] == "Short" for x in n15["items"]))
        self.assertEqual(
            (m4m["arm"], m4m["tier"], m4m["is_first_liq_in_arm_tier"], m4m["snapshot_liquidations_count"],
             m4m["trade_id"], m4m["symbol"], m4m["side"], m4m["net_e8"], m4m["liq_debt_e8"], m4m["debt_matches_abs_net_e8"]),
            ("M4Manual", "Tier2000", True, 1, 3317, "STRKUSDT", "Short", -13239569786, 13239569786, True),
        )
        self.assertTrue(l59["taker_e2_l5_slippage_all_16_arms"]["opt1_6arm_crosscheck"]["exact_slip_match"])
        self.assertEqual((dm4["c1_thin5_pepe_liq_share_pct"], dm4["c1_pass_interim"]), (100.0, True))
        self.assertTrue(dm4["c2_thin5_pepe_e2_slip_share_pct"] > 80.0 and dm4["c2_pass_interim"] and dm4["c3_interim_drag_confirmed"])
        self.assertEqual((dm4["official_cut_432h_met"], dm4["drop_m4_action_allowed_now"]), (False, False))

    def test_03_m3_reversion_decomposition_uniusdt_l2a_and_fast_dd_500bp(self) -> None:
        rev = self.mod_m3["m3_long_zombie_reversion"]
        csum, green = rev["cohort_137h_m3_longs"]["summary"], rev["turning_green_portfolios"]
        self.assertEqual((csum["total"], csum["closed"], csum["still_open"], csum["missing_count"]), (74, 39, 35, 0))
        self.assertEqual(csum["outcomes"], {"BreakevenDecay": 32, "L2A": 6, "L2B": 1, "STILL_OPEN": 35})
        for pk in ("M3CycleV2|Tier100", "M3CycleV2|Tier200"):
            self.assertTrue(green[pk]["equity_mtm_137h_pct"] < 0.0 < green[pk]["equity_mtm_165h_pct"] and green[pk]["turned_green_post_137h"] and green[pk]["is_green_165h"])
        self.assertTrue(green["M5HeavyCycleV2|Tier100"]["equity_mtm_165h_pct"] > 0.0 and green["M5HeavyCycleV2|Tier100"]["is_green_165h"])

        dec = self.mod_m3["m3_v2_minus_ref_decomposition"]
        bt = dec["by_tier"]
        self.assertTrue(dec["all_identities_exact"] and dec["opt1_e2_slip_crosscheck"]["exact_match"])
        for k in (*REAL_TIERS, "ALL"):
            r = bt[k]
            self.assertEqual((r["err_e8"], r["identity_exact"]), (0, True), k)
            self.assertEqual(r["diff_e1_e8"], r["a_l2_effect_on_v2_minus_ref_e8"] + r["antistub_hyper1200_diff_e8"] + r["cyclev2_flush_in_m3v2_e8"] + r["slot_phase_and_open_residual_e8"], k)
        self.assertTrue(bt["Tier100"]["diff_e1_e8"] > 0 and bt["Tier200"]["diff_e1_e8"] > 0 and bt["Tier1000"]["diff_e1_e8"] > 0 and bt["Tier2000"]["diff_e1_e8"] < 0)
        self.assertIn("NOT_PURE_MECHANICAL_EDGE_RIGHT_CENSORED", dec["verdict"])

        uni = self.mod_m3["uniusdt_short_l2a_and_new_l2a_experiment"]
        self.assertTrue(uni["all_e0_ge_e1_ge_e2"] and uni["all_manski_monotonic"] and len(uni["uniusdt_l2a_legs"]) == uni["uniusdt_short_summary"]["l2a_total_legs"])
        self.assertTrue(all(leg["e0_e8"] >= leg["e1_e8"] >= leg["e2_e8"] and leg["monotonic"] for leg in uni["uniusdt_l2a_legs"]))
        for blk in (uni["manski_bounds_cohort1_strict"]["by_family"], uni["manski_bounds_all22_chain_adjusted"]["by_family"]):
            for fk in ("M3", "M5", "M4", "ALL"):
                b = blk[fk]
                self.assertTrue(b["manski_pess_e8"] <= b["base_e8"] <= b["manski_opt_e8"] and b["monotonic"] and b["straddles_zero"] and b["manski_pess_e8"] <= 0 <= b["manski_opt_e8"], fk)
        self.assertTrue(all(p["manski_pess_e8"] <= p["base_e8"] <= p["manski_opt_e8"] and p["monotonic"] for p in uni["manski_bounds_cohort1_strict"]["pairs"]))

        bb = self.mod_m3["fast_dd_500bp_and_near10_shift"]
        fdd, n10 = bb["fast_dd_500bp"], bb["near_liq_10pct_shift"]
        self.assertEqual((fdd["count"], len(fdd["events"])), (2, 2))
        self.assertTrue(all(e["symbol"] == "STRKUSDT" and e["side"] == "Short" for e in fdd["events"]))
        self.assertEqual({(e["arm"], e["tier"], e["trade_id"], e["final_outcome"]) for e in fdd["events"]}, {("M4FortressV3", "Tier1000", 3190, "OPEN"), ("M4Ref", "Tier100", 4096, "L2A")})
        self.assertEqual((n10["pre_137h"], n10["new_post_137h"], n10["total"]), (178, 216, 394))
        self.assertGreater(n10["post_137h_short_pct"], n10["pre_137h_short_pct"])

    def test_04_m4f3_4_cycles_289_to_292_rc01_conservation(self) -> None:
        c4 = self.mod_w59["m4f3_cycles_289_to_292_rc01"]
        cycles, agg = c4["cycles"], c4["aggregate_4_cycles"]
        self.assertEqual((c4["global_cycle_numbers"], len(cycles), agg["cycles_count"], agg["all_rc01_err_e8"]), ([289, 290, 291, 292], 4, 4, 0))
        self.assertEqual(([c["event_id"]["global_cycle_num"] for c in cycles], [c["event_id"]["tier"] for c in cycles]), ([289, 290, 291, 292], ["Tier2000", "Tier1000", "Tier200", "Tier100"]))
        self.assertTrue(all(c["event_id"]["arm"] == "M4FortressV3" for c in cycles))
        for c in cycles:
            rc01, rcpt, cf = c["conservation_rc01"], c["satoshi_receipt_e8"], c["counterfactual_hold_to_165h"]
            self.assertTrue(all(rc01[k] == 0 for k in RC01_ERR_KEYS), c["event_id"])
            self.assertEqual((-rcpt["flush_gross_e8"] + rcpt["taker_fee_e8"], rcpt["op_gain_e8"] - rcpt["actual_red_cost_e8"]), (rcpt["actual_red_cost_e8"], rcpt["net_post_e8"]))
            self.assertEqual((rcpt["liq_debt_before_e8"] - rcpt["debt_paid_e8"], rcpt["wal_before_flush_e8"] - rcpt["op_wallet_after_e8"]), (rcpt["liq_debt_after_e8"], rcpt["actual_red_cost_e8"]))
            self.assertEqual((len(c["legs"]), sum(x["flush_gross_e8"] for x in c["legs"]), sum(x["flush_fee_e8"] for x in c["legs"])), (c["event_id"]["reds_closed"], rcpt["flush_gross_e8"], rcpt["taker_fee_e8"]))
            self.assertEqual(cf["verdict"], "CREATED_VALUE_AT_165H" if cf["delta_value_created_e2_e8"] > 0 else "DESTROYED_VALUE_AT_165H")
        self.assertEqual(agg["overall_verdict"], "CREATED_VALUE_AT_165H" if agg["delta_value_created_e2_e8"] > 0 else "DESTROYED_VALUE_AT_165H")

    def test_05_r4_m3m5_isolation_l5_alerts_10slots_caveat_and_pfz_manski(self) -> None:
        integ, r4, pfz = self.mod_r4["integrity"], self.mod_r4["r4_cadence_and_pa02"], self.mod_r4["pfz_chronic_partial_zombies"]
        self.assertEqual((integ["m4_rows_excluded_assertion"], integ["drift_e8"], integ["corrupt_mid"], integ["arms_loaded"], integ["portfolios_loaded"], integ["pulse_seq"]), (0, 0, 0, 10, 40, 9962))
        m3_syms = [r["symbol"] for r in r4["M3_11"]["combined_ref_v2"]["symbols"]]
        m5_syms = [r["symbol"] for r in r4["M5_HEAVY_17"]["combined_ref_v2"]["symbols"]]
        self.assertEqual((r4["M3_11"]["combined_ref_v2"]["symbols_count"], len(m3_syms), set(m3_syms)), (11, 11, set(M3_11_SYMS)))
        self.assertEqual((r4["M5_HEAVY_17"]["combined_ref_v2"]["symbols_count"], len(m5_syms), set(m5_syms)), (17, 17, set(M5_HEAVY_17_SYMS)))
        for name, block in (("r4_cadence_and_pa02", r4), ("pfz_chronic_partial_zombies", pfz)):
            blob, arms_seen = json.dumps(block, sort_keys=True), []
            for m4_tok in M4_FORBIDDEN_ARM_TOKENS:
                self.assertNotIn(m4_tok, blob, f"M4 arm token {m4_tok} leaked into {name}")
            _collect_arm_values(block, arms_seen)
            self.assertTrue(all(not a.startswith("M4") for a in arms_seen), f"M4 arm found in {name}")

        l5 = r4["l5_depth_alerts_lt_5000"]
        l5_det = {x["symbol"]: x["med_same_l5_usd"] for x in l5["M5_HEAVY_17_detail"]}
        self.assertTrue(l5["aaveusdt_and_opusdt_flagged"] and l5_det["AAVEUSDT"] < 5000.0 and l5_det["OPUSDT"] < 5000.0)
        m3cf = r4["m3_replacement_counterfactual"]
        cav = m3cf["slot_cap_interaction_caveat"]
        self.assertEqual((m3cf["max_open_slots"], m3cf["max_slots_per_side"]), (10, 5))
        self.assertTrue("10 slots" in cav and "5 por lado" in cav and "4-slot" not in cav.lower())

        census, cases, mb, gate = pfz["census_summary"], pfz["cases"], pfz["exposure_amplification_and_manski_bounds"], pfz["power_and_placebo_gate"]
        self.assertTrue(census["aptusdt_t100_tid649_flagged"] and census["aptusdt_t100_tid649_status"] in ("OPEN", "STILL_OPEN"))
        flagged = [c for c in cases if c["is_flagged_aptusdt_case"]]
        self.assertEqual(len(flagged), 1)
        apt = flagged[0]
        self.assertEqual((apt["arm"], apt["tier"], apt["trade_id"], apt["symbol"], apt["status"]), ("M5HeavyCycleV2", "Tier100", 649, "APTUSDT", "OPEN"))
        self.assertAlmostEqual(apt["fill_ratio"], 0.1863, delta=1e-3)
        for c in cases:
            self.assertTrue(c["fill_ratio"] > 0.0 and abs(c["clip_amplification_x"] - (1.0 / c["fill_ratio"])) < 1e-3)
            cf = c["cut48_counterfactual"]
            self.assertTrue(cf["manski_pess_e8"] <= cf["base_e8"] <= cf["manski_opt_e8"] and cf["monotonic_pess_le_base_le_opt"])
        self.assertTrue(mb["manski_pess_e8"] <= mb["base_e8"] <= mb["manski_opt_e8"] and mb["monotonic_assert"])
        self.assertEqual((census["n_pfz"], gate["power_status"], gate["placebo_executed"]), (6, "UNDERPOWERED_N_LT_10", False))
        self.assertIn("DO_NOT_CUT_PFZ", gate["verdict"])

    def test_06_frozen_165h_runners_parity_and_3point_evolution(self) -> None:
        loaded = {}
        for k, path in FROZEN_165H_FILES.items():
            self.assertTrue(path.is_file() and len(_sha256_file(path)) == 64, f"Bad frozen JSON: {path}")
            loaded[k] = _load_json_strict(path)
        v15, opt1, m3m5 = loaded["v15_165h"], loaded["opt1_165h"], loaded["m3m5_165h"]

        self.assertEqual((v15["snapshot_audit"]["pulse_seq"], v15["snapshot_audit"]["global_max_abs_drift_e8"], v15["simulations_e8"]["global_max_abs_drift_e8"]), (9962, 0, 0))
        mv = v15["snapshot_audit"]["manual_v15_parity_1to1"]
        self.assertEqual((mv["max_abs_diff_e8"], len(mv["by_portfolio"])), (0, 12))
        self.assertTrue(all(int(v["diff_e8"]) == 0 for v in mv["by_portfolio"].values()))
        m5m = mv["by_portfolio"]["M5Manual|Tier2000"]
        self.assertEqual((m5m["diff_e8"], m5m["rust_win_mod5"], m5m["sim_win_mod5"]), (0, 2, 1))
        self.assertEqual((opt1["snapshot_audit"]["pulse_seq"], opt1["snapshot_audit"]["global_max_abs_drift_e8"], opt1["stress_regime_anatomy"]["liquidations_29_anatomy"]["reconciliation"]["total_liqs"]), (9962, 0, 59))
        self.assertEqual((opt1["epistemic_verdict"]["all_drift_zero"], opt1["epistemic_verdict"]["parity_60_exact_zero"], opt1["epistemic_verdict"]["all_e0_ge_e1_ge_e2"]), (True, True, True))
        self.assertEqual((m3m5["ledger_meta"]["pulse_seq"], m3m5["ledger_meta"]["global_max_abs_drift_e8"], m3m5["ledger_meta"]["m4_rows_excluded_assertion"], m3m5["ledger_meta"]["corrupt_mid_total"]), (9962, 0, 0, 0))

        evo = self.mod_w59["frozen_runners_112h_137h_165h_evolution"]
        pc = evo["parity_checks"]
        self.assertEqual(
            (pc["v15_drift_e8"], pc["v15_manual_max_abs_diff_e8"], pc["v15_manual_reserve_12_of_12_exact_zero"],
             pc["opt1_drift_zero"], pc["opt1_parity_60_exact_zero"], pc["opt1_all_e0_ge_e1_ge_e2"],
             pc["m3m5_drift_e8"], pc["m3m5_m4_excluded"], pc["t_crit_v4"]),
            (0, 0, True, True, True, True, 0, 0, T_CRIT_V4),
        )
        for ck, src in (("at_112h", _load_json_strict(P["opt1_112h"])), ("at_137h", _load_json_strict(P["opt1_137h"])), ("at_165h", opt1)):
            self.assertEqual(evo["v2_nocycle_vs_ref_pure_e2"][ck]["universes"]["Full"]["delta_e2_usd"], src["bootstrap_inference"]["strategy_duels"]["V2_NOCYCLE_vs_REF_PURE"]["Full"]["ALL"]["delta_e2_usd"], ck)
            self.assertEqual(evo["opt1_hwm_opw_vs_mtm_vs_flat15"][ck]["decap_below_w0_total"], 0, ck)
        for ck, src in (("at_115h", _load_json_strict(P["m3m5_115h"])), ("at_137h", _load_json_strict(P["m3m5_137h"])), ("at_165h", m3m5)):
            self.assertEqual(evo["m3m5_defenses_evolution"][ck]["near10_total"], src["prune_and_iso"]["isolated_liquidation_real_115h"]["near10_census"]["near_liq_10pct_total"], ck)
        for name, mod in (("mod_m3", self.mod_m3), ("mod_w59", self.mod_w59), ("mod_r4", self.mod_r4)):
            txt = json.dumps(mod, sort_keys=True, allow_nan=False)
            self.assertNotIn(FORBIDDEN_TIER, txt, f"Forbidden tier found in {name}")
            json.loads(txt, parse_constant=_reject_json_const)


class TestWave3Runner165hContract(unittest.TestCase):
    """Test 7: K=0 epistemic firewall, NaN/Inf & L5 monotonicity, and 2x SHA-256 runner contract."""

    def test_07_epistemic_firewall_nan_inf_and_runner_2x_sha256_determinism(self) -> None:
        self.assertEqual((SCHEMA_VERSION, STAGE_LABEL_165H, K_BUDGET_SPENT, M_CUM_LIVE, T_CRIT_V4), ("audit_v431_165h_v1", "STAGE1_EXPLORATORY_165H", 0, 344, 4.1806))
        self.assertEqual((PROMOTION_FORBIDDEN_LT_432H, NO_TOUCH_PROD_HOST, REAL_TIERS), (True, "sniper-tokio-4", ("Tier100", "Tier200", "Tier1000", "Tier2000")))
        self.assertNotIn(FORBIDDEN_TIER, REAL_TIERS)
        for pyf in sorted((RESEARCH_DIR / "lab_v44_165h_audit").glob("*.py")):
            self.assertNotIn(FORBIDDEN_TIER, pyf.read_text(encoding="utf-8"), f"Forbidden tier in {pyf.name}")
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError): sanitize_json({"nested": [1, {"v": bad}]})
        for bad_obj in ({1, 2}, object()):
            with self.assertRaises(TypeError): sanitize_json({"bad": bad_obj})

        self.assertEqual((eval_h43_09_l5_e2(0, 1_000_000_000), eval_h43_09_l5_e2(200_000_000, 1_000_000_000)), ((0.0, 0.0, 0, False, False), (0.2, 0.0, 0, False, False)))
        r60, b60, s60, g20_60, g100_60 = eval_h43_09_l5_e2(600_000_000, 1_000_000_000)
        self.assertTrue(abs(r60 - 0.6) < 1e-6 and abs(b60 - 7.5) < 1e-6 and (s60, g20_60, g100_60) == (450_000, True, False))
        r150, b150, s150, g20_150, g100_150 = eval_h43_09_l5_e2(1_500_000_000, 1_000_000_000)
        self.assertTrue(abs(r150 - 1.5) < 1e-6 and abs(b150 - 27.5) < 1e-6 and (s150, g20_150, g100_150) == (4_125_000, True, True))
        grid = [eval_h43_09_l5_e2(int(frac * 1_000_000_000), 1_000_000_000) for frac in (0.1, 0.2, 0.6, 1.0, 1.5, 3.0)]
        self.assertTrue(all(grid[i][1] <= grid[i + 1][1] and grid[i][2] <= grid[i + 1][2] for i in range(len(grid) - 1)))

        runner = importlib.import_module("audit_v431_165h_runner")
        self.assertTrue(callable(getattr(runner, "main", None)))
        with tempfile.TemporaryDirectory() as td:
            j1, m1, j2, m2 = Path(td) / "audit_165h_1.json", Path(td) / "report_165h_1.md", Path(td) / "audit_165h_2.json", Path(td) / "report_165h_2.md"
            with contextlib.redirect_stdout(io.StringIO()):
                rc1 = runner.main(["--vault-dir", str(VAULT_165H), "--sre-file", str(SRE_165H), "--out-json", str(j1), "--out-md", str(m1)])
                rc2 = runner.main(["--vault-dir", str(VAULT_165H), "--sre-file", str(SRE_165H), "--out-json", str(j2), "--out-md", str(m2)])
            self.assertEqual((rc1, rc2), (0, 0))
            jb1, jb2, mb1, mb2 = j1.read_bytes(), j2.read_bytes(), m1.read_bytes(), m2.read_bytes()
            self.assertEqual((hashlib.sha256(jb1).hexdigest(), hashlib.sha256(mb1).hexdigest(), jb1, mb1), (hashlib.sha256(jb2).hexdigest(), hashlib.sha256(mb2).hexdigest(), jb2, mb2))
            self.assertTrue(0 < len(mb1) <= MAX_REPORT_BYTES and all(not raw.startswith(b"\xef\xbb\xbf") and b"\r\n" not in raw for raw in (jb1, mb1)))
            jtxt, mtxt = jb1.decode("utf-8"), mb1.decode("utf-8")
            self.assertTrue(FORBIDDEN_TIER not in jtxt and FORBIDDEN_TIER not in mtxt)
            p = json.loads(jtxt, parse_constant=_reject_json_const)
            sanitize_json(p)
            self.assertEqual(
                (p["schema_version"], p["stage_label"], p["k_budget_spent"], p["m_cum_live"], p["t_crit_v4"],
                 p["promotion_forbidden_lt_432h"], p["no_touch_production"], p["real_tiers"]),
                ("audit_v431_165h_v1", "STAGE1_EXPLORATORY_165H", 0, 344, 4.1806, True, "sniper-tokio-4",
                 ["Tier100", "Tier200", "Tier1000", "Tier2000"]),
            )
            meta, digest = p["meta"], p["frozen_runners_digest"]
            self.assertEqual((meta["global_max_abs_drift_e8"], meta["portfolios_reconciled"], meta["corrupt_mid_lines"], meta["pulse_seq"]), (0, 64, 0, 9962))
            for k in ("v15_165h", "opt1_165h", "m3m5_165h"):
                self.assertTrue(k in digest and isinstance(digest[k], dict) and digest[k]["sha256"] == _sha256_file(FROZEN_165H_FILES[k]), k)
            for mod_k in ("mod_m3_regime_flip_and_l2a", "mod_wave59_cyc292_leaders", "mod_r4_pfz_and_sre_165h"):
                self.assertIsInstance(p.get(mod_k), dict, mod_k)


if __name__ == "__main__":
    unittest.main(verbosity=2)
