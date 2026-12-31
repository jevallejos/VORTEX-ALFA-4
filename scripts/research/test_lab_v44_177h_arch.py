#!/usr/bin/env python3
"""Black-box adversarial QA suite for VORTEX-ALFA-4.4 177h Exploratory Architecture Exercise (K=0).

Covers 7 pillars: (1) 166h->177h delta, 69/69 liqs, UNIUSDT Short & DROP_M4_FULL gate; (2) pruning
quadrant E8 additivity, Q2_CD12H/24H, frozen 177h parity & Ref/V2 redundancy; (3) Core_Cap4 causal
unit+live tests; (4) universe swap rigor, M3/M5 isolation, N_eff & L5; (5) matrix scorecard & 3x3
redundancy; (6) dual-cgroup SRE 177h parser & classifier; (7) K=0 firewall & 2x SHA-256 runner.
"""
from __future__ import annotations

import contextlib, hashlib, importlib, io, json, math, sys, tempfile, unittest
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True
RESEARCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = RESEARCH_DIR.parents[1]
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from lab_v44_177h_arch_exercise import (  # noqa: E402
    DEFAULT_PATHS, K_BUDGET_SPENT, M3_11_SYMS, M3_OPT_11_SYMS, M5_17_SYMS, M5_L5CLEAN_15_SYMS,
    MAX_REPORT_BYTES, MAX_WS_STREAMS, M_CUM_LIVE, NO_TOUCH_PROD_HOST, NS_PER_SEC,
    PROMOTION_FORBIDDEN_LT_432H, REAL_TIERS, SCHEMA_VERSION, STAGE_LABEL_177H, T_CRIT_V4,
    eval_h43_09_l5_e2, sanitize_json,
)
from lab_v44_177h_arch_exercise.mod_cap4_and_universe_slots import run_mod_cap4_and_universe_slots, simulate_cap_causal  # noqa: E402
from lab_v44_177h_arch_exercise.mod_delta177_and_pruning_quadrant import run_mod_delta177_and_pruning_quadrant  # noqa: E402
from lab_v44_177h_arch_exercise.mod_matrix_scorecard_and_sre import (  # noqa: E402
    build_matrix_scorecard, check_clone_redundancy, classify_web_memory_state,
    compute_t_crit, parse_sre_memstat, run_mod_matrix_scorecard_and_sre,
)

MIB, FORBIDDEN_TIER = 1_048_576, "Tier" + "500"
P = {k: REPO_ROOT / v for k, v in DEFAULT_PATHS.items()}
VAULT_177H, SRE_177H = P["vault_177h"], P["sre_177h"]
M4_FORBIDDEN_ARM_TOKENS: tuple[str, ...] = (
    "M4Ref", "M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Target01", "M4Manual",
    "M4_Ref", "M4_FortressV3", "M4_TargetV3", "M4_TargetV4", "M4_Target01", "M4_Manual",
)


def _reject_json_const(tok: str) -> Any: raise ValueError(f"Non-finite JSON constant: {tok}")


def _syn_pos(tid: int, side: str, entry_s: int, end_s: int, *, net_e8: int = 100_000_000, sym: str = "SOLUSDT") -> dict[str, Any]:
    return {"trade_id": tid, "side": side, "symbol": sym, "is_open": False, "entry_ts_ns": entry_s * NS_PER_SEC,
            "end_ts_ns": end_s * NS_PER_SEC, "net_e8": net_e8, "e2_slip_e8": 0, "is_tp_win": True, "is_near10": False}


def _syn_web_cg(*, cur_mib: float = 105.0, anon_mib: float = 100.0, swap_b: int = 0, ev_high: int = 235, ev_max: int = 0, ev_oom: int = 0) -> dict[str, Any]:
    return {
        "memory_current_bytes": int(round(cur_mib * MIB)), "memory_swap_current_bytes": swap_b,
        "memory_events": {"low": 0, "high": ev_high, "max": ev_max, "oom": ev_oom, "oom_kill": 0, "oom_group_kill": 0},
        "memory_stat": {"anon": int(round(anon_mib * MIB)), "file": 2 * MIB, "inactive_file": 2 * MIB, "pgscan": 45_235, "pgsteal": 45_235},
    }


def _collect_arm_values(obj: Any, out: list[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "arm" and isinstance(v, str): out.append(v)
            elif k == "arms" and isinstance(v, list): out.extend(x for x in v if isinstance(x, str))
            else: _collect_arm_values(v, out)
    elif isinstance(obj, list):
        for item in obj: _collect_arm_values(item, out)


class TestLive177hArchExercise(unittest.TestCase):
    """Tests 1-6: Cached live 177h forensic, causal simulator, scorecard & SRE checks."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.mod1 = run_mod_delta177_and_pruning_quadrant(
            VAULT_177H, P["v15_177h"], P["opt1_177h"], P["m3m5_177h"], vault_165h_ls=P["vault_165h_ls"],
            opt1_112h_json=P["opt1_112h"], opt1_137h_json=P["opt1_137h"], opt1_165h_json=P["opt1_165h"],
            m3m5_115h_json=P["m3m5_115h"], m3m5_137h_json=P["m3m5_137h"], m3m5_165h_json=P["m3m5_165h"],
        )
        cls.mod2 = run_mod_cap4_and_universe_slots(VAULT_177H)
        cls.mod3 = run_mod_matrix_scorecard_and_sre(
            VAULT_177H, SRE_177H, sre_165h_path=P["sre_165h"], sre_137h_path=P["sre_137h"],
            sre_115h_path=P["sre_115h"], sre_112h_path=P["sre_112h"],
        )

    def test_01_delta177_reconciliation_uniusdt_and_drop_m4(self) -> None:
        d1 = self.mod1["delta_166h_to_177h"]
        rec, liqs, uni, dm4 = d1["reconciliation"], d1["liquidations"], d1["uniusdt_short_resolution"], d1["drop_m4_full"]
        self.assertEqual((rec["portfolios_reconciled"], rec["drift_e8"], rec["max_abs_drift_e8"], rec["corrupt_mid_lines"], rec["corrupt_mid"], rec["arms_scanned"]), (64, 0, 0, 0, 0, 16))
        self.assertTrue(rec["pulse_seq_177h"] >= 10500 and rec["pulse_seq_177h"] > rec["pulse_seq_165h"] and rec["uptime_177h"] >= 177.0 and rec["delta_hours"] > 0.0)

        self.assertEqual((liqs["total"], liqs["M3"], liqs["M5"], liqs["M4"], liqs["old_165h_liqs"], liqs["new_liqs_post_165h"], liqs["exact_1to1"], liqs["drift_e8"]), (69, 0, 0, 69, 59, 10, True, 0))
        self.assertEqual(len(liqs["new_items"]), 10)
        self.assertTrue(all(x["symbol"] == "STRKUSDT" and x["side"] == "Short" and x["family"] == "M4" for x in liqs["new_items"]))
        self.assertEqual((sum(v["count"] for v in liqs["by_symbol"].values()), sum(v["net_e8"] for v in liqs["by_symbol"].values())), (69, liqs["total_net_e8"]))

        m3v2, uall = uni["m3v2_4_positions"], uni["by_family"]["ALL"]
        self.assertEqual((m3v2["total"], m3v2["open_count"], m3v2["liq_count"], m3v2["closed_count"], len(m3v2["items"])), (4, 4, 0, 0, 4))
        self.assertEqual((uall["total"], uall["open_count"], uall["liq_count"], uall["closed_count"], uni["resolution_verdict"]), (37, 37, 0, 0, "STILL_OPEN_RIGHT_CENSORED"))
        self.assertEqual(sum(uni["by_family"][f]["total"] for f in ("M3", "M5", "M4")), 37)
        self.assertTrue(m3v2["max_mae_bps"] > 1300.0 and uall["max_mae_bps"] > 1300.0)
        for it in m3v2["items"]:
            self.assertEqual(it["status"], "STILL_OPEN")
            self.assertTrue(it["mae_bps"] > 1300.0 and math.isfinite(it["dist_liq_pct_entry_gap"]) and it["dist_liq_pct_entry_gap"] > 0.0)
            self.assertTrue(math.isfinite(it["dist_liq_pct_mark"]) and it["dist_liq_pct_mark"] > 0.0)

        self.assertEqual((dm4["C1"]["thin5_pepe_liq_share_pct"], dm4["C1"]["m3_zero"], dm4["C1"]["m5_zero"], dm4["C1"]["pass_interim"]), (100.0, True, True, True))
        self.assertTrue(dm4["C2"]["thin5_pepe_e2_slip_share_pct"] > 80.0 and dm4["C2"]["pass_interim"] and dm4["C2"]["opt1_6arm_crosscheck"]["exact_slip_match"])
        self.assertTrue(dm4["C3"]["pass_interim"] and dm4["C3"]["family_e2_mtm_usd"]["M4"] < 0.0 and dm4["C3"]["per_arm_e2_mtm_usd"]["M4"] < min(dm4["C3"]["per_arm_e2_mtm_usd"]["M3"], dm4["C3"]["per_arm_e2_mtm_usd"]["M5"]))
        self.assertEqual((dm4["official_cut_432h_met"], dm4["drop_m4_action_allowed_now"]), (False, False))
        self.assertLess(dm4["uptime_h"], dm4["official_cut_hours"])

    def test_02_pruning_quadrant_frozen_parity_and_ref_v2_redundancy(self) -> None:
        q, fp, red = self.mod1["pruning_quadrant_m3_m5"], self.mod1["frozen_runners_parity_177h"], self.mod1["ref_pure_vs_v2_nocycle_redundancy"]
        self.assertEqual((q["v15_l2a_match_err_e8"], q["quadrant_additivity_err_e8"]), (0, 0))
        q1, q2, q3, q4 = q["Q1_Ref_Control"], q["Q2_L2A_OFF_L2B_ON"], q["Q3_L2A_ON_L2B_OFF"], q["Q4_Core_Pure"]
        for metric in ("e1_mtm_net_e8", "e2_mtm_net_e8"):
            for f in ("M3", "M5", "M3M5"):
                self.assertEqual(q4[f][metric] - q1[f][metric], (q2[f][metric] - q1[f][metric]) + (q3[f][metric] - q1[f][metric]), (metric, f))
            for qblk in (q1, q2, q3, q4):
                self.assertEqual(qblk["M3"][metric] + qblk["M5"][metric], qblk["M3M5"][metric], metric)

        cd12, cd24 = q["anti_chain_l2b_cooldown"]["Q2_CD12H"], q["anti_chain_l2b_cooldown"]["Q2_CD24H"]
        self.assertEqual((cd12["M3"]["l2a_chains_avoided"], cd12["M3M5"]["l2a_chains_avoided"], len(cd12["M3"]["l2a_chains_details"])), (3, 3, 3))
        self.assertTrue(all(c["arm"] == "M3Ref" and c["symbol"] == "UNIUSDT" and c["side"] == "Short" for c in cd12["M3"]["l2a_chains_details"]))
        for f in ("M3", "M5", "M3M5"):
            self.assertLessEqual(cd12[f]["tp_sac_pct"], 4.0, f)
            self.assertGreaterEqual(cd24[f]["reentries_blocked"], cd12[f]["reentries_blocked"], f)
            self.assertGreaterEqual(cd24[f]["l2a_chains_avoided"], cd12[f]["l2a_chains_avoided"], f)
        self.assertTrue(all(q4[f]["decap_deposits_below_w0"] == 0 for f in ("M3", "M5", "M3M5")))
        pl = q4["post_liq_cd_and_cb2liq"]
        self.assertEqual((pl["liqs_m3m5"], pl["cb_2liq_tp_sac_pct"], pl["post_liq_cd_12h_tp_sac_pct"], pl["all_zero_sacrifice"]), (0, 0.0, 0.0, True))

        self.assertEqual(
            (fp["v15_drift_e8"], fp["v15_manual_parity_12_of_12"], fp["v15_manual_max_abs_diff_e8"],
             fp["opt1_drift_zero"], fp["opt1_parity_60_exact_zero"], fp["opt1_all_e0_ge_e1_ge_e2"],
             fp["m3m5_drift_e8"], fp["m3m5_m4_excluded"], fp["m3m5_corrupt_mid"], fp["t_crit_v4"], fp["all_frozen_parity_ok"]),
            (0, True, 0, True, True, True, 0, 0, 0, 4.1806, True),
        )
        self.assertEqual((fp["opt1_passing_t_crit"], fp["opt1_any_passes_t_crit"], fp["m3m5_passing_t_crit"], fp["m3m5_any_passes_t_crit"]), (0, False, 0, False))

        ad, vc = red["antistub_hyper1200_drag"], red["volcap120_vetoes"]
        self.assertEqual((ad["identity_exact"], ad["identity_max_abs_diff_e8"]), (True, 0))
        for f in ("M3", "M5", "M4", "ALL"):
            d = ad["by_family"][f]
            self.assertTrue(d["identity_exact"], f)
            self.assertEqual(d["dAntiStub_e8"] + d["volcap120_direct_e8"] + d["slot_phase_residual_e8"], d["total_v2_minus_ref_pure_e8"], f)
        self.assertEqual((vc["m3_volcap_zero"], vc["m3_volcap_direct_zero"], vc["m5_volcap_direct_zero"], red["redundancy_verdict"]["collapse_to_redundant_in_m3m5"]), (True, True, True, True))
        self.assertTrue(all(not d["passes_t_crit_any"] and abs(float(d["t_nw6"])) < T_CRIT_V4 for d in red["duel_177h"].values()))
        evo = red["evolution_4pt"]
        self.assertEqual(list(evo["opt1_112h_to_177h"]), ["112h", "137h", "166h", "177h"])
        self.assertEqual(list(evo["m3m5_115h_to_177h"]), ["115h", "137h", "166h", "177h"])
        self.assertTrue(all(isinstance(v, dict) for v in (*evo["opt1_112h_to_177h"].values(), *evo["m3m5_115h_to_177h"].values())))

    def test_03_core_cap4_causal_simulator_unit_and_live(self) -> None:
        r6 = simulate_cap_causal([_syn_pos(i, "Long", 10, 100) for i in range(1, 7)], max_per_side=4, max_total=8)
        self.assertEqual((r6["admitted_entries"], r6["trades_blocked"], r6["max_observed_long"], r6["max_observed_same_side"], r6["max_observed_total"], r6["blocked_trade_ids"]), (4, 2, 4, 4, 4, [5, 6]))
        mix9 = [_syn_pos(i, "Long", 10, 100) for i in range(1, 5)] + [_syn_pos(i, "Short", 10, 100) for i in range(5, 9)] + [_syn_pos(9, "Long", 10, 100)]
        r9 = simulate_cap_causal(mix9, max_per_side=4, max_total=8)
        self.assertEqual((r9["admitted_entries"], r9["trades_blocked"], r9["max_observed_long"], r9["max_observed_short"], r9["max_observed_total"], r9["blocked_trade_ids"]), (8, 1, 4, 4, 8, [9]))
        rtot = simulate_cap_causal([_syn_pos(i, "Long", 10, 100) for i in range(1, 4)] + [_syn_pos(i, "Short", 10, 100) for i in range(4, 8)], max_per_side=4, max_total=6)
        self.assertEqual((rtot["admitted_entries"], rtot["trades_blocked"], rtot["max_observed_same_side"], rtot["max_observed_total"]), (6, 1, 3, 6))
        rb = simulate_cap_causal([_syn_pos(i, "Long", 10, 50) for i in range(1, 5)] + [_syn_pos(5, "Long", 50, 90)], max_per_side=4, max_total=8)
        self.assertEqual((rb["admitted_entries"], rb["trades_blocked"], rb["max_observed_same_side"], rb["delta_e2_e8"]), (5, 0, 4, 0))
        nob = [_syn_pos(i, "Long", 10, 50) for i in range(1, 5)] + [_syn_pos(5, "Long", 20, 200)] + [_syn_pos(i, "Long", 50, 100) for i in range(6, 10)]
        rn = simulate_cap_causal(nob, max_per_side=4, max_total=8)
        self.assertEqual((rn["admitted_entries"], rn["trades_blocked"], rn["blocked_trade_ids"], rn["max_observed_same_side"]), (8, 1, [5], 4))
        r5 = simulate_cap_causal([_syn_pos(i, "Long", 10, 100) for i in range(1, 6)], max_per_side=5, max_total=10)
        self.assertEqual((r5["admitted_entries"], r5["trades_blocked"], r5["delta_e2_e8"], r5["max_observed_same_side"]), (5, 0, 0, 5))

        integ, c4 = self.mod2["integrity"], self.mod2["cap4_slot_contention_sim"]
        self.assertEqual((integ["m4_rows_excluded_assertion"], integ["drift_e8"], integ["corrupt_mid"], integ["portfolios_loaded"]), (0, 0, 0, 16))
        self.assertEqual(c4["baseline_cap5_identity_check"], {"total_trades_blocked": 0, "max_abs_delta_e2_e8": 0, "identity_pass": True})
        self.assertEqual(len(c4["by_portfolio_16"]), 16)
        for pk, p in c4["by_portfolio_16"].items():
            self.assertTrue(p["max_observed_same_side"] <= 4 and p["max_observed_total"] <= 8, pk)
            self.assertEqual((p["admitted_entries"] + p["trades_blocked"], p["cap_e2_e8"] - p["baseline_e2_e8"]), (p["total_entries"], p["delta_e2_e8"]), pk)
        self.assertEqual((c4["passes_tp_sac_le_4pct"], c4["passes_tp_sac_le_4pct_by_family"]), (False, {"M3": False, "M5": False, "M3M5": False}))
        for f in ("M3", "M5", "M3M5"):
            bf = c4["by_family"][f]
            self.assertTrue(bf["tp_sac_pct"] > 4.0 and bf["peak_same_side_upnl_reduction_usd"] > 0.0 and bf["peak_same_side_upnl_reduction_pct"] > 0.0, f)
        tail = c4["theoretical_unilateral_tail"]
        self.assertEqual((tail["baseline_5slots_pct_wop"], tail["cap4_4slots_pct_wop"], tail["relative_reduction_pct"]), (-32.8125, -26.25, 20.0))
        self.assertIn("[MODEL_PROXY]", c4["model_proxy_caveat"])

    def test_04_universe_coin_swap_rigor_neff_l5_and_proxy(self) -> None:
        self.assertEqual(self.mod2["integrity"]["m4_rows_excluded_assertion"], 0)
        blob, arms_seen = json.dumps(self.mod2, sort_keys=True, allow_nan=False), []
        for m4_tok in M4_FORBIDDEN_ARM_TOKENS:
            self.assertNotIn(m4_tok, blob, f"M4 token {m4_tok} leaked into mod2")
        _collect_arm_values(self.mod2, arms_seen)
        self.assertTrue(all(not a.startswith("M4") for a in arms_seen))
        self.assertTrue(all(not pk.startswith("M4") for pk in self.mod2["cap4_slot_contention_sim"]["by_portfolio_16"]))

        u = self.mod2["universe_rigor_audit"]
        ug = u["universes_geometry"]
        for uname, syms in (("M3_11", M3_11_SYMS), ("M3_Opt11", M3_OPT_11_SYMS), ("M5_17", M5_17_SYMS), ("M5_L5Clean", M5_L5CLEAN_15_SYMS)):
            g, n = ug[uname], len(syms)
            self.assertEqual((g["n_symbols"], set(g["symbols"])), (n, set(syms)), uname)
            self.assertTrue(1.0 <= g["n_eff_pairwise"] <= n and 1.0 <= g["n_eff_eigen"] <= n and g["common_1h_bars"] >= 170, uname)

        self.assertEqual((ug["M5_17"]["l5_alerts_count"], set(ug["M5_17"]["l5_alert_symbols"])), (2, {"AAVEUSDT", "OPUSDT"}))
        self.assertTrue(u["per_symbol_m5_17"]["AAVEUSDT"]["med_min_l5_usd"] < 5000.0 and u["per_symbol_m5_17"]["OPUSDT"]["med_min_l5_usd"] < 5000.0)
        for uname in ("M3_11", "M3_Opt11", "M5_L5Clean"):
            self.assertEqual((ug[uname]["l5_alerts_count"], ug[uname]["l5_alert_symbols"]), (0, []), uname)
        self.assertEqual(u["m5_l5clean_audit"]["l5_alerts_count"], 0)

        st, sl = u["m3_opt11_static_proxy"], u["m3_opt11_slot_constrained_proxy"]
        self.assertEqual(st["m3_11_baseline_trades"] + st["dTrades"], sl["merged_entries"])
        self.assertEqual((sl["admitted_trades"] + sl["blocked_by_slot_cap"], sl["blocked_ltc_hbar"] + sl["blocked_m3_core"], len(sl["by_arm_tier_pair"])), (sl["merged_entries"], sl["blocked_by_slot_cap"], 8))
        self.assertTrue("[MODEL_PROXY]" in u["model_proxy_caveat"] and "[MODEL_PROXY]" in self.mod2["epistemic_tags"])

    def test_05_matrix_scorecard_arithmetic_ws18_and_3x3_redundancy(self) -> None:
        self.assertEqual((compute_t_crit(344), T_CRIT_V4), (4.1806, 4.1806))
        self.assertTrue(compute_t_crit(344) < compute_t_crit(360) < compute_t_crit(500))
        sc = self.mod3["matrix_scorecard_v44"]
        self.assertEqual(sc, build_matrix_scorecard(self.mod3["sre_177h_verification"], self.mod3["sre_177h_verification"]["uptime_h"]))

        archs = sc["architectures"]
        for aid, arms, p4, p5, ws, ws_cln in (
            ("V431_CURRENT_16", 16, 64, 80, 24, 24), ("MATRIX_2X4_8", 8, 32, 40, 18, 16),
            ("MATRIX_3X3_9", 9, 36, 45, 18, 16), ("MATRIX_2X3_6", 6, 24, 30, 18, 16),
        ):
            a = archs[aid]
            self.assertEqual((a["arms_count"], a["portfolios_4t"], a["portfolios_5t"], a["ws_streams"], a["ws_streams_if_m5_l5clean"], a["ws_streams_within_limit"]), (arms, p4, p5, ws, ws_cln, True), aid)
            self.assertTrue(a["portfolios_4t"] == 4 * arms and a["portfolios_5t"] == 5 * arms and a["ws_streams"] <= MAX_WS_STREAMS, aid)

        a33 = archs["MATRIX_3X3_9"]
        self.assertTrue(len(a33["redundancy_flags"]) > 0 and any("DUPLICATE_REF_CONTROL" in f for f in a33["redundancy_flags"]))
        self.assertTrue(a33["redundancy_penalty"] < 0.0 and a33["score_breakdown"]["redundancy_penalty_pts"] < 0.0)
        for aid in ("MATRIX_2X4_8", "MATRIX_2X3_6"):
            self.assertEqual((archs[aid]["redundancy_flags"], archs[aid]["redundancy_count"], archs[aid]["redundancy_penalty"]), ([], 0, 0.0), aid)
            self.assertGreater(archs[aid]["score_breakdown"]["score_100"], a33["score_breakdown"]["score_100"], aid)
        self.assertEqual([r["arch_id"] for r in sc["ranking"][:3]], ["MATRIX_2X4_8", "MATRIX_2X3_6", "MATRIX_3X3_9"])
        self.assertTrue(sc["all_blocked_until_432h"] and sc["t_crit_matches_ssot"])

        self.assertEqual(len(check_clone_redundancy(["Ref_Control", "Ref_Pure", "V2_NoCycle", "Core_Cap4"])), 1)
        self.assertEqual(len(check_clone_redundancy(["RefPure (M3)", "V2NoCycle (M3)"])), 1)
        self.assertEqual(check_clone_redundancy(["Ref_Control", "Core_Pure", "Core_Cap4", "Core_V44_Slot4"]), [])

    def test_06_sre_177h_dual_cgroup_parser_and_invariants(self) -> None:
        parsed = parse_sre_memstat(SRE_177H.read_text(encoding="utf-8"))
        c168, cweb, wp = parsed["cgroup_168h"], parsed["cgroup_web"], parsed["web_proc"]
        self.assertEqual((parsed["market_1m_pulses"], parsed["pids_before"]), (10672, {"ENG": 204524, "WEB": 277809, "TG": 204545}))
        cg_tup = lambda c: (
            c["memory_current_bytes"], c["memory_stat"]["anon"], c["memory_stat"]["inactive_file"],
            c["memory_events"]["high"], c["memory_stat"]["pgscan"], c["memory_stat"]["pgsteal"],
            c["memory_swap_current_bytes"], c["memory_events"]["oom"], c["memory_events"]["max"],
        )
        self.assertEqual(cg_tup(c168), (869838848, 79790080, 764862464, 668, 148787, 148786, 0, 0, 0))
        self.assertEqual(cg_tup(cweb), (106573824, 106110976, 45056, 235, 45235, 45235, 0, 0, 0))
        self.assertTrue(c168["cgroup_path"] != cweb["cgroup_path"] and all(a != b for a, b in zip(cg_tup(c168)[:6], cg_tup(cweb)[:6])))
        self.assertEqual((wp["pid"], wp["rss_anon_kib"], wp["rss_anon_bytes"], cweb["memory_stat"]["anon"], wp["rss_anon_minus_cgroup_anon_bytes"], wp["rss_anon_matches_cgroup_anon"]), (277809, 103624, 106110976, 106110976, 0, True))
        for cg in (c168, cweb):
            self.assertGreaterEqual(cg["memory_stat"]["steal_to_scan_pct"], 99.99)
            self.assertTrue(all(cg["memory_pressure"][s][k] == 0.0 for s in ("some", "full") for k in ("avg10", "avg60", "avg300")))

        sre = self.mod3["sre_177h_verification"]
        traj, bp = sre["longitudinal_trajectory"], sre["byte_parity_and_reclaim_verification"]
        hrs = [x["uptime_h"] for x in traj]
        self.assertTrue(len(traj) == 5 and all(hrs[i] < hrs[i + 1] for i in range(4)) and hrs[0] < 113.0 and hrs[-1] >= 177.0)
        self.assertEqual((bp["rss_anon_minus_cgroup_anon_bytes"], bp["rss_anon_matches_cgroup_anon"], bp["web_swap_bytes"], bp["web_events_max"], bp["web_events_oom"], bp["web_psi_avgs_exact_zero"]), (0, True, 0, 0, 0, True))
        self.assertEqual((sre["service_168h_health"]["status"], sre["service_168h_health"]["action_required_before_432h"], sre["web_classification"]["action_required_before_432h"]), ("HEALTHY_EMPIRICAL_RECLAIM_PROVEN", False, False))

        r_safe = classify_web_memory_state(_syn_web_cg(cur_mib=105.0, anon_mib=100.0), anon_slope_kib_per_h=40.0, current_uptime_h=177.8869)
        r_wsl = classify_web_memory_state(_syn_web_cg(anon_mib=101.0), anon_slope_kib_per_h=200.0, current_uptime_h=177.8869)
        r_wpr = classify_web_memory_state(_syn_web_cg(anon_mib=140.0), anon_slope_kib_per_h=100.0, current_uptime_h=177.8869)
        self.assertEqual((r_safe["state"], r_safe["action_required_before_432h"]), ("PAGE_CACHE_RECLAIMABLE_SAFE", False))
        self.assertEqual((r_wsl["state"], r_wsl["action_required_before_432h"]), ("ANON_LEAK_WATCH_BELOW_MAX", False))
        self.assertEqual((r_wpr["state"], r_wpr["action_required_before_432h"]), ("ANON_LEAK_WATCH_BELOW_MAX", False))
        self.assertTrue(160.0 <= r_wpr["anon_proj_432h_mib"] < 256.0)
        for lbl, kw, slp in (
            ("oom", {"ev_oom": 1}, 0.0), ("max", {"ev_max": 1}, 0.0), ("swap", {"swap_b": 4096}, 0.0),
            ("anon_ge_160", {"anon_mib": 160.0, "cur_mib": 170.0}, 0.0), ("proj432_ge_256", {"anon_mib": 155.0, "cur_mib": 165.0}, 450.0),
        ):
            res = classify_web_memory_state(_syn_web_cg(**kw), anon_slope_kib_per_h=slp, current_uptime_h=177.8869)
            self.assertEqual((res["state"], res["action_required_before_432h"]), ("ANON_OOM_RISK_BEFORE_432H", True), lbl)
        for name, mod in (("mod1", self.mod1), ("mod2", self.mod2), ("mod3", self.mod3)):
            txt = json.dumps(mod, sort_keys=True, allow_nan=False)
            self.assertNotIn(FORBIDDEN_TIER, txt, name)
            json.loads(txt, parse_constant=_reject_json_const)


class TestWave3Runner177hContract(unittest.TestCase):
    """Test 7: K=0 epistemic firewall, NaN/Inf rejection & Wave 3 runner 2x SHA-256 determinism."""

    def test_07_epistemic_firewall_nan_inf_and_runner_2x_sha256(self) -> None:
        self.assertEqual((SCHEMA_VERSION, STAGE_LABEL_177H, K_BUDGET_SPENT, M_CUM_LIVE, T_CRIT_V4), ("lab_v44_177h_arch_v1", "STAGE1_EXPLORATORY_177H_EXERCISE", 0, 344, 4.1806))
        self.assertEqual((PROMOTION_FORBIDDEN_LT_432H, NO_TOUCH_PROD_HOST, REAL_TIERS), (True, "sniper-tokio-4", ("Tier100", "Tier200", "Tier1000", "Tier2000")))
        self.assertNotIn(FORBIDDEN_TIER, REAL_TIERS)
        py_files = sorted((RESEARCH_DIR / "lab_v44_177h_arch_exercise").glob("*.py"))
        self.assertGreaterEqual(len(py_files), 4)
        for pyf in py_files:
            self.assertNotIn(FORBIDDEN_TIER, pyf.read_text(encoding="utf-8"), pyf.name)
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError): sanitize_json({"nested": [1, {"v": bad}]})
        for bad_obj in ({1, 2}, object()):
            with self.assertRaises(TypeError): sanitize_json({"bad": bad_obj})
        grid = [eval_h43_09_l5_e2(int(frac * 1_000_000_000), 1_000_000_000) for frac in (0.1, 0.2, 0.6, 1.0, 1.5, 3.0)]
        self.assertTrue(grid[1][2] == 0 and grid[2][2] == 450_000 and grid[4][2] == 4_125_000 and all(grid[i][2] <= grid[i + 1][2] for i in range(len(grid) - 1)))

        runner = importlib.import_module("lab_v44_177h_arch_runner")
        self.assertTrue(callable(getattr(runner, "main", None)))
        with tempfile.TemporaryDirectory() as td:
            j1, m1, j2, m2 = Path(td) / "arch_177h_1.json", Path(td) / "report_177h_1.md", Path(td) / "arch_177h_2.json", Path(td) / "report_177h_2.md"
            with contextlib.redirect_stdout(io.StringIO()):
                rc1 = runner.main(["--vault-dir", str(VAULT_177H), "--sre-file", str(SRE_177H), "--out-json", str(j1), "--out-md", str(m1)])
                rc2 = runner.main(["--vault-dir", str(VAULT_177H), "--sre-file", str(SRE_177H), "--out-json", str(j2), "--out-md", str(m2)])
            self.assertEqual((rc1, rc2), (0, 0))
            jb1, jb2, mb1, mb2 = j1.read_bytes(), j2.read_bytes(), m1.read_bytes(), m2.read_bytes()
            self.assertEqual((hashlib.sha256(jb1).hexdigest(), hashlib.sha256(mb1).hexdigest(), jb1, mb1), (hashlib.sha256(jb2).hexdigest(), hashlib.sha256(mb2).hexdigest(), jb2, mb2))
            self.assertTrue(0 < len(mb1) <= MAX_REPORT_BYTES and all(not raw.startswith(b"\xef\xbb\xbf") and b"\r\n" not in raw for raw in (jb1, mb1)))
            jtxt, mtxt = jb1.decode("utf-8"), mb1.decode("utf-8")
            self.assertTrue(FORBIDDEN_TIER not in jtxt and FORBIDDEN_TIER not in mtxt)
            p = json.loads(jtxt, parse_constant=_reject_json_const)
            sanitize_json(p)
            self.assertEqual((p["stage_label"], p["k_budget_spent"], p["promotion_forbidden_lt_432h"]), ("STAGE1_EXPLORATORY_177H_EXERCISE", 0, True))
            meta = p["meta"]
            self.assertEqual((meta["global_max_abs_drift_e8"], meta["portfolios_reconciled"], meta["corrupt_mid_lines"]), (0, 64, 0))
            for opt_k, opt_v in (("schema_version", SCHEMA_VERSION), ("m_cum_live", M_CUM_LIVE), ("t_crit_v4", T_CRIT_V4), ("real_tiers", list(REAL_TIERS))):
                if opt_k in p: self.assertEqual(p[opt_k], opt_v, opt_k)
            for mod_k in ("mod_delta177_and_pruning_quadrant", "mod_cap4_and_universe_slots", "mod_matrix_scorecard_and_sre"):
                self.assertIsInstance(p.get(mod_k), dict, mod_k)


if __name__ == "__main__":
    unittest.main(verbosity=2)
