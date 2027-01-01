#!/usr/bin/env python3
"""Black-box adversarial QA suite for VORTEX-ALFA-4.4 188h Year-End 2026 Forensic Audit (K=0).

Covers 7 pillars: (1) 64/64 reconciliation, 69/69 liqs, UNIUSDT Short & DROP_M4_FULL; (2) 6-runner
frozen parity & longitudinal 2026 scar-locks/redundancy; (3) Q1-Q4 E8 additivity, OOW 177h->188h
split & Core_Cap4 causal unit+live tests; (4) M3/M5 universes, L5 alerts, model proxy & PFZ census;
(5) dual-cgroup SRE 188h parser, 6-pt trajectory & web classifier; (6) K=0 firewall, NaN/Inf & zero
forbidden tier; (7) Wave 3 runner 2x SHA-256 determinism for JSON & Markdown.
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

from lab_v44_188h_ye2026 import (  # noqa: E402
    DEFAULT_PATHS, K_BUDGET_SPENT, M3_11_SYMS, M3_OPT_11_SYMS, M5_17_SYMS, M5_L5CLEAN_15_SYMS,
    MAX_REPORT_BYTES, M_CUM_LIVE, NO_TOUCH_PROD_HOST, NS_PER_SEC, PROMOTION_FORBIDDEN_LT_432H,
    REAL_TIERS, SCHEMA_VERSION, STAGE_LABEL_188H, T_CRIT_V4, eval_h43_09_l5_e2, sanitize_json,
)
from lab_v44_188h_ye2026.mod_ye2026_delta_and_uniusdt import run_mod_ye2026_delta_and_uniusdt  # noqa: E402
from lab_v44_188h_ye2026.mod_ye2026_pruning_and_leaders import run_mod_ye2026_pruning_and_leaders, simulate_cap_causal  # noqa: E402
from lab_v44_188h_ye2026.mod_ye2026_universe_and_sre import classify_web_memory_state, parse_sre_memstat, run_mod_ye2026_universe_and_sre  # noqa: E402

MIB, FORBIDDEN_TIER = 1_048_576, "Tier" + "500"
P = {k: REPO_ROOT / v for k, v in DEFAULT_PATHS.items()}
VAULT_188H, SRE_188H = P["vault_188h"], P["sre_188h"]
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


class TestLive188hYe2026Audit(unittest.TestCase):
    """Tests 1-6: Cached live 188h Year-End 2026 forensic, causal, universe, PFZ, SRE & firewall checks."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.mod1 = run_mod_ye2026_delta_and_uniusdt(VAULT_188H, P["opt1_188h"], vault_177h_ls=P["vault_177h_ls"], vault_165h_ls=P["vault_165h_ls"])
        cls.mod2 = run_mod_ye2026_pruning_and_leaders(VAULT_188H, P["r1_188h"], P["r2_188h"], P["master_188h"], P["v15_188h"], P["opt1_188h"], P["m3m5_188h"], vault_177h_ls=P["vault_177h_ls"])
        cls.mod3 = run_mod_ye2026_universe_and_sre(VAULT_188H, SRE_188H, sre_177h_path=P["sre_177h"], sre_165h_path=P["sre_165h"], sre_137h_path=P["sre_137h"], sre_115h_path=P["sre_115h"], sre_112h_path=P["sre_112h"])

    def test_01_reconciliation_64_liqs_uniusdt_and_drop_m4(self) -> None:
        rec, sb = self.mod1["reconciliation"], self.mod1["scoreboard_64"]
        dlt, uni = self.mod1["delta_177h_to_188h"], self.mod1["uniusdt_short_resolution"]
        self.assertEqual((rec["portfolios_reconciled"], rec["drift_e8"], rec["max_abs_drift_e8"], rec["conservation_max_abs_err_e8"], rec["corrupt_mid"], rec["corrupt_mid_lines"], rec["arms_scanned"]), (64, 0, 0, 0, 0, 0, 16))
        self.assertTrue(rec["pulse_seq_188h"] >= 11100 and rec["pulse_seq_188h"] == 11301 and rec["pulse_seq_188h"] > rec["pulse_seq_177h"] and rec["uptime_188h"] >= 188.0 and rec["delta_hours"] > 0.0)

        arms, bf = sb["arms_16_ranking"], sb["by_family"]
        self.assertEqual((len(arms), [r["rank"] for r in arms], len(sb["green_portfolios_list"])), (16, list(range(1, 17)), bf["GLOBAL"]["green_portfolios"]))
        self.assertTrue(all(arms[i]["e_mtm_net_e8"] >= arms[i + 1]["e_mtm_net_e8"] for i in range(15)))
        for k in ("arms_count", "portfolios_count", "e_mtm_net_e8", "realized_net_e8", "upnl_e8", "vault_locked_e8", "manual_reserve_e8", "liqs", "cycles", "green_portfolios", "trades_closed", "open_positions"):
            self.assertEqual(sum(bf[f][k] for f in ("M3", "M5", "M4")), bf["GLOBAL"][k], k)

        liqs, cyc, fdd, n10 = dlt["liquidations"], dlt["cycles_post_292"], dlt["fast_dd_500bp"], dlt["near10_census"]
        self.assertEqual((liqs["total"], liqs["M3"], liqs["M5"], liqs["M4"], liqs["old_177h_liqs"], liqs["new_liqs_post_177h"], liqs["exact_1to1"], liqs["drift_e8"], liqs["new_items"]), (69, 0, 0, 69, 69, 0, True, 0, []))
        self.assertEqual((sum(v["count"] for v in liqs["by_symbol"].values()), sum(v["net_e8"] for v in liqs["by_symbol"].values())), (69, liqs["total_net_e8"]))
        self.assertEqual((cyc["total_cycles"], cyc["cycles_up_to_177h"], cyc["new_cycles_post_177h"], cyc["new_cycles_items"]), (292, 292, 0, []))
        self.assertEqual((fdd["fast_dd_total"], fdd["fast_dd_pre_177h"], fdd["fast_dd_new_post_177h"], len(fdd["fast_dd_events"])), (2, 2, 0, 2))
        self.assertEqual((n10["near10_total"], n10["near10_pre_177h"], n10["near10_new_post_177h"], n10["near10_post_177h_by_family"], len(n10["new_items"])), (399, 395, 4, {"M3": 0, "M5": 0, "M4": 4}, 4))
        self.assertTrue(all(it["arm"].startswith("M4") and it["side"] == "Long" for it in n10["new_items"]) and n10["near10_short_pct_post_177h"] == 0.0)

        m3v2, ubf = uni["m3v2_4_positions"], uni["by_family"]
        self.assertEqual((ubf["M3"]["total"], ubf["M5"]["total"], ubf["M4"]["total"], ubf["ALL"]["total"], m3v2["total"], m3v2["open_count"], m3v2["liq_count"], len(m3v2["items"])), (12, 12, 13, 37, 4, 4, 0, 4))
        self.assertEqual((ubf["ALL"]["open_count"], ubf["ALL"]["liq_count"], ubf["ALL"]["closed_count"], uni["resolution_verdict"], uni["m3v2_vs_m3ref_balance"]["right_censoring_persists"]), (37, 0, 0, "STILL_OPEN_RIGHT_CENSORED", True))
        for it in m3v2["items"]:
            self.assertTrue(it["status"] == "STILL_OPEN" and it["mae_bps"] > 1300.0 and math.isfinite(it["dist_liq_pct_entry_gap"]) and it["dist_liq_pct_entry_gap"] > 0.0 and math.isfinite(it["dist_liq_pct_mark"]) and it["dist_liq_pct_mark"] > 0.0)

        dm4 = dlt["drop_m4_full"]
        self.assertEqual((dm4["C1"]["thin5_pepe_liq_share_pct"], dm4["C1"]["m3_zero"], dm4["C1"]["m5_zero"], dm4["C1"]["pass_interim"]), (100.0, True, True, True))
        self.assertTrue(dm4["C2"]["thin5_pepe_e2_slip_share_pct"] > 80.0 and dm4["C2"]["pass_interim"] and dm4["C2"]["opt1_6arm_crosscheck"]["exact_slip_match"])
        self.assertTrue(dm4["C3"]["pass_interim"] and dm4["C3"]["family_e2_mtm_usd"]["M4"] < 0.0 and dm4["C3"]["per_arm_e2_mtm_usd"]["M4"] < min(dm4["C3"]["per_arm_e2_mtm_usd"]["M3"], dm4["C3"]["per_arm_e2_mtm_usd"]["M5"]))
        self.assertEqual((dm4["official_cut_432h_met"], dm4["drop_m4_action_allowed_now"]), (False, False))
        self.assertLess(dm4["uptime_h"], dm4["official_cut_hours"])

    def test_02_parity_6_frozen_runners_and_longitudinal_scar_locks(self) -> None:
        fp, lng = self.mod2["frozen_6runners_parity"], self.mod2["longitudinal_2026"]
        r1, r2, mst, v15, o1, mm = fp["r1_188h"], fp["r2_188h"], fp["master_188h"], fp["v15_188h"], fp["opt1_188h"], fp["m3m5_188h"]
        self.assertEqual((fp["all_6_frozen_parity_ok"], fp["total_passing_t_crit_across_6_runners"], fp["t_crit_v4"]), (True, 0, 4.1806))
        self.assertEqual((r1["drift_e8"], r1["verdict_code"], r1["cond_pass_count"], r2["drift_e8"], r2["any_passes_t_crit"]), (0, "FALSADO_CONFIRMA_F07", 0, 0, False))
        self.assertEqual((mst["cert_passed"], mst["cert_total"], mst["cert_17_of_17"], mst["drift_e8"], mst["pairs_passing_t_crit"]), (17, 17, True, 0, 0))
        self.assertEqual((v15["drift_e8"], v15["manual_parity_12_of_12"], v15["manual_max_abs_diff_e8"], v15["any_passes_t_crit"]), (0, True, 0, False))
        self.assertEqual((o1["drift_zero"], o1["parity_60_exact_zero"], o1["all_e0_ge_e1_ge_e2"], o1["passing_t_crit"], o1["any_passes_t_crit"]), (True, True, True, 0, False))
        self.assertEqual((mm["drift_e8"], mm["corrupt_mid"], mm["m4_excluded"], mm["passing_t_crit"], mm["any_passes_t_crit"]), (0, 0, 0, 0, False))

        scar = lng["scar_lock_r1_r4_r5"]
        self.assertTrue(scar["all_scar_locks_sealed"])
        for sk, pk in (("R1_BG01", "cond_pass"), ("R4_PA01", "relax_pass"), ("R5_BZ02_F15", "f15_gates_passed")):
            self.assertEqual((scar[sk]["status"], list(scar[sk]["trajectory"])), ("SCAR_LOCK_FALSIFIED", ["42h", "63h", "88h", "112h", "188h"]), sk)
            self.assertTrue(all(pt is not None and pt[pk] == 0 for pt in scar[sk]["trajectory"].values()), sk)

        red = lng["redundancy_volcap_antistub"]
        ad, vc = red["antistub_hyper1200_drag"], red["volcap120_vetoes"]
        self.assertEqual((ad["identity_exact"], ad["identity_max_abs_diff_e8"], vc["m3_volcap_direct_zero"], vc["m5_volcap_direct_zero"], red["collapse_to_redundant_in_m3m5"]), (True, 0, True, True, True))
        for f in ("M3", "M5", "M4", "ALL"):
            d = ad["by_family"][f]
            self.assertTrue(d["identity_exact"], f)
            self.assertEqual(d["dAntiStub_e8"] + d["volcap120_direct_e8"] + d["slot_phase_residual_e8"], d["total_v2_minus_ref_pure_e8"], f)
        self.assertEqual((ad["by_family"]["M3"]["volcap120_direct_e8"], ad["by_family"]["M5"]["volcap120_direct_e8"]), (0, 0))
        self.assertTrue(all(not d["passes_t_crit_any"] and abs(float(d["t_nw6"])) < T_CRIT_V4 for d in lng["v2_nocycle_vs_ref_pure_188h"].values()))

        hwm = lng["opt1_hwm_vs_mtm_vs_flat"]
        self.assertEqual(list(hwm["trajectory_5pt"]), ["112h", "137h", "166h", "177h", "188h"])
        for lbl, pt in hwm["trajectory_5pt"].items():
            self.assertIsNotNone(pt, lbl)
            for base in ("REF_PURE", "V2_NOCYCLE"):
                self.assertEqual(pt[base]["OPT1_STATIC_HWM_OPW"]["decap_below_w0"], 0, (lbl, base))

        mtraj = lng["m3m5_defenses_trajectory"]
        self.assertEqual(list(mtraj), ["115h", "137h", "166h", "177h", "188h"])
        for lbl, pt in mtraj.items():
            self.assertEqual((pt["liqs"], pt["PostLiqCD_12h_tp_sac_pct"], pt["CB2_Liq_tp_sac_pct"]), (0, 0.0, 0.0), lbl)

    def test_03_quadrant_q1_q4_oow_split_and_core_cap4_causal(self) -> None:
        q = self.mod2["pruning_quadrant_oow_188h"]
        self.assertEqual((q["quadrant_additivity_err_e8"], q["v15_l2a_match_err_e8"], q["split_additivity_err_e8"], q["decap_below_w0"]), (0, 0, 0, 0))
        q1, q2, q3, q4 = q["Q1_Ref_Control"], q["Q2_L2A_OFF_L2B_ON"], q["Q3_L2A_ON_L2B_OFF"], q["Q4_Core_Pure"]
        for metric in ("e1_mtm_net_e8", "e2_mtm_net_e8"):
            for f in ("M3", "M5", "M3M5"):
                self.assertEqual(q4[f][metric] - q1[f][metric], (q2[f][metric] - q1[f][metric]) + (q3[f][metric] - q1[f][metric]), (metric, f))
            for qblk in (q1, q2, q3, q4):
                self.assertEqual(qblk["M3"][metric] + qblk["M5"][metric], qblk["M3M5"][metric], metric)
        pl = q4["post_liq_cd_and_cb2liq"]
        self.assertEqual((pl["liqs_m3m5"], pl["cb_2liq_tp_sac_pct"], pl["post_liq_cd_12h_tp_sac_pct"], pl["all_zero_sacrifice"]), (0, 0.0, 0.0, True))

        exp_oow = "CONCENTRATED_100PCT_IN_PRIOR_3_UNI_CHAINS_ZERO_NEW_OOW_CHAINS"
        cd12, cd24 = q["anti_chain_l2b_cooldown"]["Q2_CD12H"], q["anti_chain_l2b_cooldown"]["Q2_CD24H"]
        self.assertEqual(q["oow_verdict"], exp_oow)
        for ckey, cblk in (("Q2_CD12H", cd12), ("Q2_CD24H", cd24)):
            for f in ("M3", "M5", "M3M5"):
                r = cblk[f]
                self.assertEqual(r["split_additivity_err_e8"], 0, (ckey, f))
                self.assertEqual(r["delta_vs_q2_e2_pre_177h_e8"] + r["delta_vs_q2_e2_oow_188h_e8"], r["delta_vs_q2_e2_e8"], (ckey, f))
                self.assertEqual(r["reentries_blocked_pre_177h"] + r["reentries_blocked_oow_188h"], r["reentries_blocked"], (ckey, f))
                self.assertEqual(r["l2a_chains_avoided_pre_177h"] + r["l2a_chains_avoided_oow_188h"], r["l2a_chains_avoided"], (ckey, f))
                self.assertEqual((r["l2a_chains_avoided_oow_188h"], r["delta_vs_q2_e2_oow_188h_e8"], r["delta_vs_q2_e2_oow_188h_usd"]), (0, 0, 0.0), (ckey, f))
            self.assertEqual((cblk["M3"]["l2a_chains_avoided_pre_177h"], cblk["M3M5"]["l2a_chains_avoided_pre_177h"], cblk["M3M5"]["oow_verdict"]), (3, 3, exp_oow), ckey)
            self.assertTrue(len(cblk["M3"]["l2a_chains_details"]) == 3 and all(c["arm"] == "M3Ref" and c["symbol"] == "UNIUSDT" and c["side"] == "Short" and not c["is_oow_188h"] for c in cblk["M3"]["l2a_chains_details"]), ckey)
        for f in ("M3", "M5", "M3M5"):
            self.assertGreaterEqual(cd24[f]["reentries_blocked"], cd12[f]["reentries_blocked"], f)
            self.assertGreaterEqual(cd24[f]["l2a_chains_avoided"], cd12[f]["l2a_chains_avoided"], f)

        r6 = simulate_cap_causal([_syn_pos(i, "Long", 10, 100) for i in range(1, 7)], max_per_side=4, max_total=8)
        self.assertEqual((r6["admitted_entries"], r6["trades_blocked"], r6["max_observed_same_side"], r6["max_observed_total"], r6["blocked_trade_ids"]), (4, 2, 4, 4, [5, 6]))
        mix9 = [_syn_pos(i, "Long", 10, 100) for i in range(1, 5)] + [_syn_pos(i, "Short", 10, 100) for i in range(5, 9)] + [_syn_pos(9, "Long", 10, 100)]
        r9 = simulate_cap_causal(mix9, max_per_side=4, max_total=8)
        self.assertEqual((r9["admitted_entries"], r9["trades_blocked"], r9["max_observed_long"], r9["max_observed_short"], r9["max_observed_total"], r9["blocked_trade_ids"]), (8, 1, 4, 4, 8, [9]))
        rtot = simulate_cap_causal([_syn_pos(i, "Long", 10, 100) for i in range(1, 4)] + [_syn_pos(i, "Short", 10, 100) for i in range(4, 8)], max_per_side=4, max_total=6)
        self.assertEqual((rtot["admitted_entries"], rtot["trades_blocked"], rtot["max_observed_same_side"], rtot["max_observed_total"]), (6, 1, 3, 6))
        rb = simulate_cap_causal([_syn_pos(i, "Long", 10, 50) for i in range(1, 5)] + [_syn_pos(5, "Long", 50, 90)], max_per_side=4, max_total=8)
        self.assertEqual((rb["admitted_entries"], rb["trades_blocked"], rb["max_observed_same_side"], rb["delta_e2_e8"]), (5, 0, 4, 0))
        rn = simulate_cap_causal([_syn_pos(i, "Long", 10, 50) for i in range(1, 5)] + [_syn_pos(5, "Long", 20, 200)] + [_syn_pos(i, "Long", 50, 100) for i in range(6, 10)], max_per_side=4, max_total=8)
        self.assertEqual((rn["admitted_entries"], rn["trades_blocked"], rn["blocked_trade_ids"], rn["max_observed_same_side"]), (8, 1, [5], 4))
        r5 = simulate_cap_causal([_syn_pos(i, "Long", 10, 100) for i in range(1, 6)], max_per_side=5, max_total=10)
        self.assertEqual((r5["admitted_entries"], r5["trades_blocked"], r5["delta_e2_e8"], r5["max_observed_same_side"]), (5, 0, 0, 5))
        with self.assertRaises(ValueError): simulate_cap_causal([], max_per_side=-1, max_total=8)

        c4 = self.mod2["core_cap4_188h"]
        integ = c4["integrity"]
        self.assertEqual((integ["m4_rows_excluded_assertion"], integ["drift_e8"], integ["corrupt_mid"], integ["portfolios_loaded"]), (0, 0, 0, 16))
        self.assertEqual(c4["baseline_cap5_identity_check"], {"total_trades_blocked": 0, "max_abs_delta_e2_e8": 0, "identity_pass": True})
        self.assertEqual((len(c4["by_portfolio_16"]), c4["passes_tp_sac_le_4pct"], c4["passes_tp_sac_le_4pct_by_family"]), (16, False, {"M3": False, "M5": False, "M3M5": False}))
        for pk, p in c4["by_portfolio_16"].items():
            self.assertTrue(p["max_observed_same_side"] <= 4 and p["max_observed_total"] <= 8, pk)
            self.assertEqual((p["admitted_entries"] + p["trades_blocked"], p["cap_e2_e8"] - p["baseline_e2_e8"]), (p["total_entries"], p["delta_e2_e8"]), pk)
        for f in ("M3", "M5", "M3M5"):
            bf = c4["by_family"][f]
            self.assertTrue(bf["tp_sac_pct"] > 4.0 and bf["peak_same_side_upnl_reduction_usd"] > 0.0, f)
        self.assertIn("[MODEL_PROXY]", c4["model_proxy_caveat"])

    def test_04_universes_m3_m5_l5_alerts_model_proxy_and_pfz(self) -> None:
        integ, u, pfz = self.mod3["integrity"], self.mod3["universe_and_r4_188h"], self.mod3["pfz_audit_188h"]
        self.assertEqual((integ["m4_rows_excluded_assertion"], integ["drift_e8"], integ["corrupt_mid"], integ["portfolios_loaded"], integ["clean_portfolios_loaded"]), (0, 0, 0, 40, 16))
        for sec_name, sec in (("universe_and_r4_188h", u), ("pfz_audit_188h", pfz)):
            blob, arms_seen = json.dumps(sec, sort_keys=True, allow_nan=False), []
            for m4_tok in M4_FORBIDDEN_ARM_TOKENS:
                self.assertNotIn(m4_tok, blob, f"M4 token {m4_tok} leaked into {sec_name}")
            _collect_arm_values(sec, arms_seen)
            self.assertTrue(all(not a.startswith("M4") for a in arms_seen), sec_name)

        ug = u["universes_geometry"]
        for uname, syms in (("M3_11", M3_11_SYMS), ("M3_Opt11", M3_OPT_11_SYMS), ("M5_17", M5_17_SYMS), ("M5_L5Clean", M5_L5CLEAN_15_SYMS)):
            g, n = ug[uname], len(syms)
            self.assertEqual((g["n_symbols"], set(g["symbols"])), (n, set(syms)), uname)
            self.assertTrue(1.0 <= g["n_eff_pairwise"] <= n and 1.0 <= g["n_eff_eigen"] <= n and g["common_1h_bars"] >= 180, uname)
        self.assertEqual((ug["M5_17"]["l5_alerts_count"], set(ug["M5_17"]["l5_alert_symbols"]), u["l5_alerts_summary"]["new_alerts_beyond_aave_op"]), (2, {"AAVEUSDT", "OPUSDT"}, []))
        self.assertTrue(u["per_symbol_m5_17"]["AAVEUSDT"]["med_min_l5_usd"] < 5000.0 and u["per_symbol_m5_17"]["OPUSDT"]["med_min_l5_usd"] < 5000.0)
        for uname in ("M3_11", "M3_Opt11", "M5_L5Clean"):
            self.assertEqual((ug[uname]["l5_alerts_count"], ug[uname]["l5_alert_symbols"]), (0, []), uname)
        self.assertEqual((u["m5_l5clean_audit"]["l5_alerts_count"], u["m5_l5clean_audit"]["ws_streams_with_btc"]), (0, 16))
        self.assertTrue("[MODEL_PROXY]" in u["model_proxy_caveat"] and "[MODEL_PROXY]" in u["epistemic_tags"])

        st, sl = u["m3_opt11_static_proxy"], u["m3_opt11_slot_constrained_proxy"]
        self.assertEqual(st["m3_11_baseline_trades"] + st["dTrades"], sl["merged_entries"])
        self.assertEqual((sl["admitted_trades"] + sl["blocked_by_slot_cap"], sl["blocked_ltc_hbar"] + sl["blocked_m3_core"], len(sl["by_arm_tier_pair"])), (sl["merged_entries"], sl["blocked_by_slot_cap"], 8))

        cs, em, gate = pfz["census_summary"], pfz["exposure_amplification_and_manski_bounds"], pfz["power_and_placebo_gate"]
        self.assertEqual((cs["n_pfz"], cs["n_m3"], cs["n_m5"], cs["m4_rows_excluded_assertion"], cs["aptusdt_t100_tid649_flagged"], len(pfz["cases"])), (6, 0, 6, 0, True, 6))
        self.assertTrue(em["monotonic_assert"] and em["manski_pess_e8"] <= em["base_e8"] <= em["manski_opt_e8"])
        for c in pfz["cases"]:
            cf = c["cut48_counterfactual"]
            self.assertTrue(c["family"] == "M5" and cf["monotonic_pess_le_base_le_opt"] and cf["manski_pess_e8"] <= cf["base_e8"] <= cf["manski_opt_e8"])
            self.assertEqual(cf["cut48_e2_e8"] - cf["actual_e2_e8"], cf["base_e8"])
        self.assertEqual((gate["power_status"], gate["placebo_executed"], gate["verdict"]), ("UNDERPOWERED_N_LT_10", False, "DO_NOT_CUT_PFZ_AMPLIFICATION_RISK"))

    def test_05_sre_188h_dual_cgroup_parser_and_web_classifier(self) -> None:
        parsed = parse_sre_memstat(SRE_188H.read_text(encoding="utf-8"))
        c168, cweb, wp = parsed["cgroup_168h"], parsed["cgroup_web"], parsed["web_proc"]
        self.assertEqual((parsed["market_1m_pulses"], parsed["pids_before"]), (11301, {"ENG": 204524, "WEB": 277809, "TG": 204545}))
        cg_tup = lambda c: (
            c["memory_current_bytes"], c["memory_stat"]["anon"], c["memory_stat"]["inactive_file"],
            c["memory_events"]["high"], c["memory_stat"]["pgscan"], c["memory_stat"]["pgsteal"],
            c["memory_swap_current_bytes"], c["memory_events"]["oom"], c["memory_events"]["max"],
        )
        self.assertEqual(cg_tup(c168), (870645760, 81711104, 763420672, 804, 171992, 171991, 0, 0, 0))
        self.assertEqual(cg_tup(cweb), (110055424, 109576192, 45056, 235, 45235, 45235, 0, 0, 0))
        self.assertTrue(c168["cgroup_path"] != cweb["cgroup_path"] and all(a != b for a, b in zip(cg_tup(c168)[:6], cg_tup(cweb)[:6])))
        self.assertEqual((wp["pid"], wp["rss_anon_kib"], wp["rss_anon_bytes"], cweb["memory_stat"]["anon"], wp["rss_anon_minus_cgroup_anon_bytes"], wp["rss_anon_matches_cgroup_anon"]), (277809, 107008, 109576192, 109576192, 0, True))
        for cg in (c168, cweb):
            self.assertGreaterEqual(cg["memory_stat"]["steal_to_scan_pct"], 99.99)
            self.assertTrue(all(cg["memory_pressure"][s][k] == 0.0 for s in ("some", "full") for k in ("avg10", "avg60", "avg300")))

        sre = self.mod3["sre_188h_audit"]
        traj, bp, wcls, s168 = sre["longitudinal_trajectory"], sre["byte_parity_and_reclaim_verification"], sre["web_classification"], sre["service_168h_health"]
        hrs = [x["uptime_h"] for x in traj]
        self.assertTrue(len(traj) == 6 and all(hrs[i] < hrs[i + 1] for i in range(5)) and hrs[0] < 113.0 and hrs[-1] >= 188.0)
        self.assertEqual((bp["rss_anon_minus_cgroup_anon_bytes"], bp["rss_anon_matches_cgroup_anon"], bp["web_swap_bytes"], bp["web_events_max"], bp["web_events_oom"], bp["web_psi_avgs_exact_zero"], bp["web_events_high_unchanged_137_to_188"]), (0, True, 0, 0, 0, True, True))
        self.assertTrue(sre["web_anon_slope_evolution"]["acceleration_flag"])
        self.assertEqual((wcls["state"], wcls["action_required_before_432h"], wcls["under_high_at_336h"], wcls["under_high_at_432h"], wcls["under_max_at_432h"]), ("ANON_LEAK_WATCH_BELOW_MAX", False, True, False, True))
        self.assertTrue(wcls["anon_proj_336h_mib"] < 160.0 <= wcls["anon_proj_432h_mib"] < 256.0)
        self.assertEqual((s168["status"], s168["action_required_before_432h"]), ("HEALTHY_EMPIRICAL_RECLAIM_PROVEN", False))

        r_safe = classify_web_memory_state(_syn_web_cg(cur_mib=105.0, anon_mib=100.0), anon_slope_kib_per_h=40.0, current_uptime_h=188.3539)
        r_wsl = classify_web_memory_state(_syn_web_cg(anon_mib=101.0), anon_slope_kib_per_h=200.0, current_uptime_h=188.3539)
        r_wpr = classify_web_memory_state(_syn_web_cg(anon_mib=145.0), anon_slope_kib_per_h=100.0, current_uptime_h=188.3539)
        self.assertEqual((r_safe["state"], r_safe["action_required_before_432h"], r_safe["under_high_at_336h"], r_safe["under_high_at_432h"]), ("PAGE_CACHE_RECLAIMABLE_SAFE", False, True, True))
        self.assertEqual((r_wsl["state"], r_wsl["action_required_before_432h"]), ("ANON_LEAK_WATCH_BELOW_MAX", False))
        self.assertEqual((r_wpr["state"], r_wpr["action_required_before_432h"]), ("ANON_LEAK_WATCH_BELOW_MAX", False))
        self.assertTrue(160.0 <= r_wpr["anon_proj_432h_mib"] < 256.0)
        for lbl, kw, slp in (
            ("oom", {"ev_oom": 1}, 0.0), ("max", {"ev_max": 1}, 0.0), ("swap", {"swap_b": 4096}, 0.0),
            ("anon_ge_160", {"anon_mib": 160.0, "cur_mib": 170.0}, 0.0), ("proj432_ge_256", {"anon_mib": 155.0, "cur_mib": 165.0}, 500.0),
        ):
            res = classify_web_memory_state(_syn_web_cg(**kw), anon_slope_kib_per_h=slp, current_uptime_h=188.3539)
            self.assertEqual((res["state"], res["action_required_before_432h"]), ("ANON_OOM_RISK_BEFORE_432H", True), lbl)

    def test_06_epistemic_firewall_nan_inf_and_zero_forbidden_tier(self) -> None:
        self.assertEqual((SCHEMA_VERSION, STAGE_LABEL_188H, K_BUDGET_SPENT, M_CUM_LIVE, T_CRIT_V4), ("audit_v431_188h_ye2026_v1", "STAGE1_EXPLORATORY_188H_YE2026", 0, 344, 4.1806))
        self.assertEqual((PROMOTION_FORBIDDEN_LT_432H, NO_TOUCH_PROD_HOST, REAL_TIERS), (True, "sniper-tokio-4", ("Tier100", "Tier200", "Tier1000", "Tier2000")))
        self.assertNotIn(FORBIDDEN_TIER, REAL_TIERS)
        py_files = sorted((RESEARCH_DIR / "lab_v44_188h_ye2026").glob("*.py"))
        self.assertGreaterEqual(len(py_files), 4)
        for pyf in py_files:
            self.assertNotIn(FORBIDDEN_TIER, pyf.read_text(encoding="utf-8"), pyf.name)
        for name, mod in (("mod1", self.mod1), ("mod2", self.mod2), ("mod3", self.mod3)):
            txt = json.dumps(mod, sort_keys=True, allow_nan=False)
            self.assertNotIn(FORBIDDEN_TIER, txt, name)
            json.loads(txt, parse_constant=_reject_json_const)
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError): sanitize_json({"nested": [1, {"v": bad}]})
        for bad_obj in ({1, 2}, object()):
            with self.assertRaises(TypeError): sanitize_json({"bad": bad_obj})
        self.assertEqual(eval_h43_09_l5_e2(0, 1_000_000_000), (0.0, 0.0, 0, False, False))
        grid = [eval_h43_09_l5_e2(int(frac * 1_000_000_000), 1_000_000_000) for frac in (0.1, 0.2, 0.6, 1.0, 1.5, 3.0)]
        self.assertTrue(grid[1][2] == 0 and grid[2][2] == 450_000 and grid[4][2] == 4_125_000 and all(grid[i][2] <= grid[i + 1][2] for i in range(len(grid) - 1)))


class TestWave3Runner188hContract(unittest.TestCase):
    """Test 7: Wave 3 runner 2x SHA-256 byte determinism, payload schema & UTF-8/LF hygiene."""

    def test_07_runner_2x_sha256_determinism_json_and_md(self) -> None:
        runner = importlib.import_module("audit_v431_188h_ye2026_runner")
        self.assertTrue(callable(getattr(runner, "main", None)))
        with tempfile.TemporaryDirectory() as td:
            j1, m1, j2, m2 = Path(td) / "audit_188h_1.json", Path(td) / "report_188h_1.md", Path(td) / "audit_188h_2.json", Path(td) / "report_188h_2.md"
            with contextlib.redirect_stdout(io.StringIO()):
                rc1 = runner.main(["--vault-dir", str(VAULT_188H), "--sre-file", str(SRE_188H), "--out-json", str(j1), "--out-md", str(m1)])
                rc2 = runner.main(["--vault-dir", str(VAULT_188H), "--sre-file", str(SRE_188H), "--out-json", str(j2), "--out-md", str(m2)])
            self.assertEqual((rc1, rc2), (0, 0))
            jb1, jb2, mb1, mb2 = j1.read_bytes(), j2.read_bytes(), m1.read_bytes(), m2.read_bytes()
            self.assertEqual((hashlib.sha256(jb1).hexdigest(), hashlib.sha256(mb1).hexdigest(), jb1, mb1), (hashlib.sha256(jb2).hexdigest(), hashlib.sha256(mb2).hexdigest(), jb2, mb2))
            self.assertTrue(0 < len(mb1) <= MAX_REPORT_BYTES and all(not raw.startswith(b"\xef\xbb\xbf") and b"\r\n" not in raw for raw in (jb1, mb1)))
            jtxt, mtxt = jb1.decode("utf-8"), mb1.decode("utf-8")
            self.assertTrue(FORBIDDEN_TIER not in jtxt and FORBIDDEN_TIER not in mtxt)
            p = json.loads(jtxt, parse_constant=_reject_json_const)
            sanitize_json(p)
            self.assertEqual((p["stage_label"], p["k_budget_spent"], p["promotion_forbidden_lt_432h"]), ("STAGE1_EXPLORATORY_188H_YE2026", 0, True))
            meta = p["meta"]
            self.assertEqual((meta["global_max_abs_drift_e8"], meta["portfolios_reconciled"], meta["corrupt_mid_lines"]), (0, 64, 0))
            self.assertIsInstance(p.get("frozen_6runners_digest"), dict)
            for opt_k, opt_v in (("schema_version", SCHEMA_VERSION), ("m_cum_live", M_CUM_LIVE), ("t_crit_v4", T_CRIT_V4), ("real_tiers", list(REAL_TIERS))):
                if opt_k in p: self.assertEqual(p[opt_k], opt_v, opt_k)
            for mod_k in ("mod_ye2026_delta_and_uniusdt", "mod_ye2026_pruning_and_leaders", "mod_ye2026_universe_and_sre"):
                self.assertIsInstance(p.get(mod_k), dict, mod_k)


if __name__ == "__main__":
    unittest.main(verbosity=2)
