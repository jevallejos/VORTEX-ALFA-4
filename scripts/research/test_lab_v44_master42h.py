"""Deterministic QA & adversarial unit/integration tests for lab_v44_master42h."""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys
import tempfile
from typing import Any
import unittest

sys.dont_write_bytecode = True

RESEARCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = RESEARCH_DIR.parents[1]
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from lab_v44_master42h import (  # noqa: E402
    DEFAULT_T0_NS, E8, EIGHT_HOURS_NS, EXPECTED_STEPPER_TARGETS_BPS,
    MANUAL_ARMS, MASTER_SEED, T_CRIT_V4, TIER_W0_USD, TIERS,
)
from lab_v44_master42h.loader_42h import KEEP_EVENT_TYPES, stream_jsonl_forensic  # noqa: E402
from lab_v44_master42h.mod_a_health_rss_t0 import run_mod_a  # noqa: E402
from lab_v44_master42h.mod_b_cycles_v2_v3_stepper import run_mod_b  # noqa: E402
from lab_v44_master42h.mod_c_universe_strk_l2a import run_mod_c  # noqa: E402
from lab_v44_master42h.mod_d_pa01_queue_aborts import run_mod_d  # noqa: E402
from lab_v44_master42h.mod_e_zombies_bz02_r5 import run_mod_e  # noqa: E402
from lab_v44_master42h.mod_f_synthesis_stats import (  # noqa: E402
    block_bootstrap_ci, newey_west_tstat, run_mod_f,
)
from lab_v44_master42h.mod_g_report_builder import MAX_REPORT_BYTES  # noqa: E402
from lab_v44_master42h_runner import run_master_pipeline, sanitize_json  # noqa: E402

VAULT_42H = REPO_ROOT / "data_local" / "audit_v431_42h" / "vault_v4_168h"
R1_42H = REPO_ROOT / "data_local" / "audit_v431_42h" / "lab_v44_r1_42h_results.json"
R2_42H = REPO_ROOT / "data_local" / "audit_v431_42h" / "lab_v44_r2_42h_results.json"
R1_17H = REPO_ROOT / "data_local" / "audit_v43j_win_ceilings_17h" / "lab_v44_win_ceilings_results.json"
R2_19H = REPO_ROOT / "data_local" / "audit_v431_cycles_19h" / "lab_v44_cycles_results.json"
HOUR_NS = 3_600_000_000_000


def _base_dataset(uptime_h: float = 40.0, t0_run_ns: int = DEFAULT_T0_NS - 20 * HOUR_NS) -> dict[str, Any]:
    eof_ns = t0_run_ns + int(uptime_h * HOUR_NS)
    return {
        "meta": {
            "run_id": "synth_run", "engine_version": "v4.3.1", "pulse_seq": int(uptime_h * 60),
            "ts_ns": eof_ns, "uptime_secs": int(uptime_h * 3600), "uptime_h": uptime_h,
            "events_processed": 1000, "global_max_abs_drift_e8": 0, "total_open_positions": 0,
            "cycle_totals": {"global": 0, "by_arm": {}, "by_group": {}}, "arms_count": 16,
            "trades_count": 0, "duplicate_trade_keys": 0, "truncated_tail_lines": {},
            "total_truncated_tail_lines": 0, "corrupt_mid_lines": {},
            "first_ts_ns": t0_run_ns, "last_ts_ns": eof_ns,
        },
        "latest_state": {"engine_version": "v4.3.1", "snapshots": [], "open_positions": []},
        "disk_audit": {"uptime_h": uptime_h, "total_mib": 1.0, "proj_168h_mib": 4.2, "by_category": {}},
        "market_1m": {"pulses": [], "by_symbol": {}, "stats": {"oi_by_symbol": {}}},
        "trades": [], "trades_by_key": {}, "open_positions": [], "open_pos_by_key": {},
        "events_by_type": {k: [] for k in sorted(KEEP_EVENT_TYPES)}, "markout_keys": [],
        "event_counts": {}, "event_bytes": {},
        "queue_abort_stats": {"total": 0, "tier100": 0, "non_tier100": 0, "zero_cancelled": 0, "by_reason": {}},
        "slot_veto_counts": {}, "slot_veto_kinds": {}, "slot_veto_by_arm_kind": {}, "slot_veto_by_symbol": {},
        "feeder_rss_series": [], "feeder_stats": {"canonical_arm": "M3Ref", "canonical_rows": 0, "status_counts": {}, "reconnect_count": 0},
        "open_snaps": [], "regime_series": {}, "regime_drift_nonzero": 0,
    }


def _bar(ts_ns: int, mid: float, hi: float | None = None, lo: float | None = None, spread_bps: float = 2.0, l5_usd: float = 10000.0) -> dict[str, Any]:
    return {
        "pulse_seq": 1, "ts_ns": ts_ns, "min_idx": ts_ns // 60_000_000_000,
        "open_mid_e8": int(round(mid * E8)), "high_mid_e8": int(round((hi if hi is not None else mid) * E8)),
        "low_mid_e8": int(round((lo if lo is not None else mid) * E8)), "close_mid_e8": int(round(mid * E8)),
        "spread_bps": spread_bps, "spread_max_1m_bps": spread_bps, "sigma_60s_bps": 10.0,
        "min_bid_l5_e8": int(round(l5_usd * E8)), "min_ask_l5_e8": int(round(l5_usd * E8)),
        "close_oi_e8": int(100_000 * E8), "funding_rate_e8": 0, "buy_vol_1m_e8": 0, "sell_vol_1m_e8": 0, "max_hawkes_rho_1m": 0.5,
    }


class TestLabV44Master42h(unittest.TestCase):
    """Black-box synthetic + real 42h vault verification of all modules A..G + runner."""

    def test_a_loader_truncated_tail_and_mid_corrupt(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "tail.jsonl"
            p1.write_text('{"x": 1}\n{"x": 2}\n{"x": ', encoding="utf-8")
            st1: dict[str, int] = {}
            rows1 = [r for r, _ in stream_jsonl_forensic(p1, st1)]
            self.assertEqual(len(rows1), 2)
            self.assertEqual((st1["rows"], st1["trunc_tail"], st1["mid_bad"]), (2, 1, 0))

            p2 = Path(td) / "mid.jsonl"
            p2.write_text('{"x": 1}\n{bad_mid\n{"x": 3}\n{"x": ', encoding="utf-8")
            st2: dict[str, int] = {}
            rows2 = [r for r, _ in stream_jsonl_forensic(p2, st2)]
            self.assertEqual([r["x"] for r in rows2], [1, 3])
            self.assertEqual((st2["rows"], st2["trunc_tail"], st2["mid_bad"]), (2, 1, 1))

    def test_b_mod_a_rss_t0_and_ref_option_a_plus(self) -> None:
        ds = _base_dataset(uptime_h=40.0)
        t0_run = ds["meta"]["first_ts_ns"]
        # Linear leak on engine (+1000 KiB/h) vs flat plateau on feeder (+10 KiB/h)
        ds["feeder_rss_series"] = [(t0_run + h * HOUR_NS, "RSS_15M", 200_000 + 1000 * h, 50_000 + 10 * h) for h in range(41)]
        ds["feeder_stats"] = {"canonical_arm": "M3Ref", "canonical_rows": 41, "status_counts": {"RSS_15M": 41}, "reconnect_count": 0}
        # Locked Stepper targets on Manual arms + Ref Option A+ snapshot with omitted cycle_flush VL
        snaps = [{"arm": a, "tier": t, "target_bps": EXPECTED_STEPPER_TARGETS_BPS[t], "equity_mtm_e8": int(TIER_W0_USD[t] * E8),
                  "wallet_e8": int(TIER_W0_USD[t] * E8), "manual_reserve_e8": 0, "unrealized_pnl_e8": 0, "max_abs_drift_e8": 0,
                  "cycle_peak_realizable_gain_e8": 100, "cycle_min_realizable_gain_e8": 0, "cycle_peak_ts_ns": t0_run + 1}
                 for a in sorted(MANUAL_ARMS) for t in TIERS]
        snaps.append({"arm": "M4Ref", "tier": "Tier100", "target_bps": 0, "equity_mtm_e8": 10_300_000_000,
                      "wallet_e8": 10_100_000_000, "manual_reserve_e8": 0, "unrealized_pnl_e8": 0, "max_abs_drift_e8": 0,
                      "cycle_peak_realizable_gain_e8": 0, "cycle_min_realizable_gain_e8": 0, "cycle_peak_ts_ns": 0})
        ds["latest_state"]["snapshots"] = snaps
        ds["regime_series"][("M4Ref", "Tier100")] = [(1, t0_run + HOUR_NS, 10_300_000_000, 10_100_000_000, 200_000_000, 0, 0, 0)]
        ds["events_by_type"]["vault_sweep"] = [{"arm": "M4Ref", "tier": "Tier100", "vault_locked_after_e8": 200_000_000}]
        ds["events_by_type"]["manual_command_ack"] = [{"ts_ns": DEFAULT_T0_NS - 60_000_000_000, "action": "SetManualTarget"}]

        res_ok = run_mod_a(ds, t0_ns=DEFAULT_T0_NS)
        self.assertAlmostEqual(res_ok["rss_audit"]["engine_rss"]["full"]["slope_kib_per_h"], 1000.0, places=3)
        self.assertEqual(res_ok["rss_audit"]["engine_rss"]["diagnosis"], "LINEAR_DRIFT_LEAK_WARNING")
        self.assertAlmostEqual(res_ok["rss_audit"]["feeder_rss"]["full"]["slope_kib_per_h"], 10.0, places=3)
        self.assertEqual(res_ok["rss_audit"]["feeder_rss"]["diagnosis"], "FLAT_PLATEAU")
        self.assertTrue(res_ok["t0_stepper_hygiene"]["hygiene_pass"])
        dr = res_ok["telemetry_17"]["drift_e8"]
        self.assertEqual((dr["portfolios_accounting_exact"], dr["portfolios_total"]), (13, 13))
        self.assertEqual((dr["ref_vl_omitted_in_latest_cnt"], dr["ref_option_a_plus_sweeps_cnt"]), (1, 1))
        self.assertTrue(res_ok["telemetry_17"]["checks"]["DRIFT_ZERO"])

        ds["events_by_type"]["manual_command_ack"].append({"ts_ns": DEFAULT_T0_NS + 1, "action": "SetManualTarget"})
        res_bad = run_mod_a(ds, t0_ns=DEFAULT_T0_NS)
        self.assertFalse(res_bad["t0_stepper_hygiene"]["hygiene_pass"])
        self.assertEqual(res_bad["t0_stepper_hygiene"]["acks_post_t0"], 1)

    def test_c_mod_b_cyclev2_and_targetv3_identity(self) -> None:
        ds = _base_dataset(uptime_h=30.0)
        t0 = ds["meta"]["first_ts_ns"]
        ts_v2, ts_v3 = t0 + 25 * HOUR_NS, t0 + 10 * HOUR_NS
        ds["market_1m"]["by_symbol"]["SOLUSDT"] = [
            _bar(ts_v3 - 60_000_000_000, 100.0, 100.0, 99.0, 2.0, 50_000.0),
            _bar(ts_v3 + 60_000_000_000, 100.3, 100.5, 99.8, 2.0, 50_000.0),
        ]
        ds["events_by_type"]["cycle_flush"] = [
            {"variant": "V2", "arm": "M3CycleV2", "tier": "Tier100", "cycle_num": 1, "ts_ns": ts_v2, "cycle_elapsed_secs": 90000.0,
             "cycle_start_w_op_e8": 10_000_000_000, "g_cycle_e8": 100_000_000, "actual_red_cost_e8": 20_000_000,
             "taker_fee_paid_at_flush_e8": 2_000_000, "flush_gross_e8": -18_000_000, "net_post_e8": 80_000_000,
             "vault_transfer_e8": 40_000_000, "theta_pct": 11.0, "ratio_pct": 10.0, "reds_closed": 1, "babies_spared": 1,
             "open_count_at_flush": 2, "green_count_at_flush": 0, "cycle_peak_realizable_gain_e8": 100_000_000,
             "cycle_min_realizable_gain_e8": 0, "realizable_equity_e8": 10_080_000_000},
            {"variant": "V3", "arm": "M3TargetV3", "tier": "Tier100", "cycle_num": 1, "ts_ns": ts_v3, "target_bps": 100,
             "open_count_at_flush": 1, "reds_closed": 1, "green_count_at_flush": 0, "actual_red_cost_e8": 100_000_000,
             "taker_fee_paid_at_flush_e8": 5_000_000, "flush_gross_e8": -95_000_000, "vault_transfer_e8": 50_000_000},
        ]
        ds["trades"] = [
            {"arm": "M3CycleV2", "tier": "Tier100", "trade_id": 1, "symbol": "SOLUSDT", "side": "Long", "exit_reason": "CycleFlushV2",
             "first_fill_ts_ns": ts_v2 - 3600_000_000_000, "close_ts_ns": ts_v2, "net_e8": -20_000_000, "filled_notional_e8": 3_281_250_000},
            {"arm": "M3CycleV2", "tier": "Tier100", "trade_id": 2, "symbol": "SOLUSDT", "side": "Long", "exit_reason": "TakeProfitSv",
             "first_fill_ts_ns": ts_v2 - 600_000_000_000, "close_ts_ns": ts_v2 + 600_000_000_000, "net_e8": 50_000_000, "filled_notional_e8": 3_281_250_000},
            {"arm": "M3TargetV3", "tier": "Tier100", "trade_id": 10, "symbol": "SOLUSDT", "side": "Long", "exit_reason": "CycleTargetFlush",
             "entry_px_e8": 100 * E8, "exit_px_e8": 99 * E8, "tp_target_bps": 12.0, "filled_notional_e8": 100 * E8,
             "fee_in_e8": 2_000_000, "funding_e8": 0, "net_e8": -100_000_000, "first_fill_ts_ns": ts_v3 - 600_000_000_000, "close_ts_ns": ts_v3},
            {"arm": "M3Ref", "tier": "Tier100", "trade_id": 11, "symbol": "SOLUSDT", "side": "Long", "exit_reason": "TakeProfitSv",
             "entry_px_e8": 100 * E8, "exit_px_e8": 100_120_000_00, "filled_notional_e8": 100 * E8,
             "net_e8": 10_000_000, "first_fill_ts_ns": ts_v3 - 600_000_000_000, "close_ts_ns": ts_v3 + 60_000_000_000},
        ]
        ds["regime_series"][("M3TargetV3", "Tier100")] = [(1, ts_v3 - 60_000_000_000, 10_100_000_000, 0, 0, 0, 0, 0), (2, ts_v3, 10_000_000_000, 0, 0, 0, 0, 0), (3, ts_v3 + HOUR_NS, 9_950_000_000, 0, 0, 0, 0, 0)]
        ds["regime_series"][("M3Ref", "Tier100")] = [(1, ts_v3 - 60_000_000_000, 10_100_000_000, 0, 0, 0, 0, 0), (2, ts_v3, 10_100_000_000, 0, 0, 0, 0, 0), (3, ts_v3 + HOUR_NS, 10_110_000_000, 0, 0, 0, 0, 0)]

        res = run_mod_b(ds, t0_ns=DEFAULT_T0_NS)
        v2s = res["cycle_flush_v2_autopsy"]["summary"]
        self.assertEqual((v2s["v2_flush_count"], v2s["total_babies_spared"], v2s["spared_babies_verdict"]), (1, 1, "NET_HELPFUL"))
        self.assertTrue(v2s["bug04_all_w_base_gt_0"])
        v3_row = res["target_v3_enigma"]["pairs"]["M3TargetV3_vs_M3Ref"]["by_tier"][0]
        self.assertEqual(v3_row["balance_identity_err_usd"], 0.0)
        self.assertAlmostEqual(v3_row["pre_flush_delta_usd"] + v3_row["counterfactual_rebound"]["flush_legs_diff_vs_ref_usd"] + v3_row["post_flush_phase_divergence_usd"], v3_row["total_delta_usd"], places=4)
        self.assertEqual(v3_row["counterfactual_rebound"]["legs_touched_tp12_cnt"], 1)
        self.assertGreater(v3_row["counterfactual_rebound"]["counterfactual_rebound_missed_usd"], 0.0)

    def test_d_mod_c_strk_blackbox_and_l5_e2_breach(self) -> None:
        ds = _base_dataset(uptime_h=10.0)
        ts = ds["meta"]["first_ts_ns"] + HOUR_NS
        ds["market_1m"]["by_symbol"]["STRKUSDT"] = [_bar(ts, 0.06, spread_bps=10.0, l5_usd=1000.0)]
        tr = {"arm": "M4Ref", "family": "M4", "tier": "Tier2000", "trade_id": 7, "symbol": "STRKUSDT", "side": "Short",
              "exit_reason": "PruneEmergency", "close_ts_ns": ts, "filled_notional_e8": 65_625_000_000, "effective_clip_e8": 65_625_000_000,
              "exit_opp_l5_e8": 100_000_000_000, "exit_spread_byb_bps": 10.0, "net_e8": -5_000_000_000}
        ds["trades"], ds["trades_by_key"] = [tr], {("M4Ref", "Tier2000", 7): tr}
        ds["events_by_type"]["flight_blackbox_60s"] = [{"arm": "M4Ref", "family": "M4", "tier": "Tier2000", "trade_id": 7,
                                                        "trigger": "near_liq_10pct", "symbol": "STRKUSDT", "side": "Short", "ts_ns": ts, "mae_bps": 1500.0, "dist_liq_pct": 5.0, "samples": []}]
        ds["events_by_type"]["prune_action"] = [{"arm": "M4Ref", "tier": "Tier2000", "trade_id": 7, "rule": "Emergency",
                                                 "action": "emergency_taker_close", "symbol": "STRKUSDT", "side": "Short", "ts_ns": ts, "cost_e8": 5_000_000_000, "mae_bps": 1500.0, "dist_liq_pct": 5.0, "age_secs": 3600.0}]
        res = run_mod_c(ds)
        self.assertEqual(res["blackbox_and_strk_whiplash_autopsy"]["join_1to1_audit"]["matched_closed_events"], 1)
        pe = res["m4ref_small_vs_large_and_l2_audit"]["prune_emergency_audit"]
        self.assertTrue(pe["exact_1to1_match"])
        tot = pe["totals_all"]
        self.assertEqual(tot["e2_breach_count"], 1)
        self.assertGreater(tot["e2_extra_slip_usd"], 0.0)
        self.assertLess(tot["e2_stressed_usd"], tot["e1_actual_usd"])
        self.assertGreater(tot["e0_zero_slip_usd"], tot["e1_actual_usd"])

    def test_e_mod_d_pa01_sign_flip_and_relax_threshold(self) -> None:
        ds = _base_dataset(uptime_h=10.0)
        pa01 = [{"arm": "M3CycleV2", "tier": "Tier100", "symbol": "SOLUSDT", "side": "Long", "reason": "StaleBehindBbo",
                 "ts_ns": i, "wait_ms": 2000, "q_ratio": 0.5, "u_bps": 1.0, "would_fill_ms": None, "mo_5s_bbo_bps": 5.0, "mo_15s_bbo_bps": 10.0, "mfe_15s_bbo_bps": 10.0, "mae_15s_bbo_bps": 0.0} for i in range(15)]
        pa01 += [{"arm": "M3CycleV2", "tier": "Tier100", "symbol": "SOLUSDT", "side": "Long", "reason": "OracleToxic",
                  "ts_ns": 100 + i, "wait_ms": 200, "q_ratio": 0.2, "u_bps": -1.5, "would_fill_ms": 120, "mo_5s_bbo_bps": -2.0, "mo_15s_bbo_bps": -4.0, "mfe_15s_bbo_bps": 1.0, "mae_15s_bbo_bps": -15.0} for i in range(15)]
        ds["events_by_type"]["post_abort_15s"] = pa01
        r1 = run_mod_d(ds)
        ov, fa = r1["pa01_overview_and_stratification"]["overall"], r1["false_aborts_vs_adverse_selection_matrix"]
        self.assertGreater(ov["mo_15s_mean_bps"], 0.0)
        self.assertLess(ov["wf_mo_15s_mean_bps"], 0.0)
        self.assertEqual((fa["overall"]["ev_e0_bps"], fa["overall"]["ev_e1_bps"], fa["overall"]["ev_e2_bps"]), (-4.0, -8.0, -10.0))
        self.assertEqual(fa["overall"]["verdict"], "SCAR_LOCK_PROTECTIVE_ABORT")
        self.assertFalse(fa["summary_verdicts"]["any_relax_candidate_passed"])

        ds["events_by_type"]["post_abort_15s"] = [
            {"arm": "M3CycleV2", "tier": "Tier100", "symbol": "SOLUSDT", "side": "Long", "reason": "OracleToxic",
             "ts_ns": i, "wait_ms": 200, "q_ratio": 0.2, "u_bps": 1.0, "would_fill_ms": 100, "mo_5s_bbo_bps": 8.0, "mo_15s_bbo_bps": 12.0, "mfe_15s_bbo_bps": 14.0, "mae_15s_bbo_bps": -1.0} for i in range(20)
        ]
        r2 = run_mod_d(ds)
        fa2 = r2["false_aborts_vs_adverse_selection_matrix"]
        self.assertEqual(fa2["overall"]["verdict"], "RELAX_CANDIDATE_STAGE2")
        self.assertTrue(fa2["summary_verdicts"]["any_relax_candidate_passed"])

    def test_f_mod_e_bz02_false_cuts_and_r5_f15_invariants(self) -> None:
        ds = _base_dataset(uptime_h=12.0)
        t0 = ds["meta"]["first_ts_ns"]
        ds["market_1m"]["by_symbol"]["ADAUSDT"] = [
            _bar(t0 + EIGHT_HOURS_NS + 60_000_000_000, 100.0, hi=100.035, lo=99.9, spread_bps=2.0),
            _bar(t0 + EIGHT_HOURS_NS + 120_000_000_000, 100.05, hi=100.08, lo=99.9, spread_bps=2.0),
        ]
        # 5 short winning trades (5th win deposits $1.00 to F1/5) + 1 >=8h TP trade + 1 partial-fill high-veto trade
        trs = [{"arm": "M3Manual", "tier": "Tier100", "trade_id": i + 1, "symbol": "ADAUSDT", "side": "Long", "entry_px_e8": 100 * E8, "qty_e8": E8,
                "first_fill_ts_ns": t0 + i * 60_000_000_000, "close_ts_ns": t0 + (i + 1) * 60_000_000_000, "hold_ns": 60_000_000_000,
                "fee_in_e8": 0, "funding_e8": 0, "gross_e8": E8, "net_e8": E8, "fill_ratio": 1.0, "mae_bps": 5.0, "vetoes_caused_while_open": 0, "exit_reason": "TakeProfitSv"} for i in range(5)]
        trs.append({"arm": "M3Manual", "tier": "Tier100", "trade_id": 6, "symbol": "ADAUSDT", "side": "Long", "entry_px_e8": 100 * E8, "qty_e8": E8,
                    "first_fill_ts_ns": t0, "close_ts_ns": t0 + 9 * HOUR_NS, "hold_ns": 9 * HOUR_NS, "fee_in_e8": 20_000, "funding_e8": 50_000,
                    "gross_e8": 500_000, "net_e8": 410_000, "fill_ratio": 1.0, "mae_bps": 150.0, "vetoes_caused_while_open": 10,
                    "exit_reason": "TakeProfitSv", "best_bbo_after_8h_bps": 5.0, "be_near_miss_cnt": 1})
        trs.append({"arm": "M3Manual", "tier": "Tier100", "trade_id": 7, "symbol": "ADAUSDT", "side": "Long", "entry_px_e8": 100 * E8, "qty_e8": E8,
                    "first_fill_ts_ns": t0 + 10 * 60_000_000_000, "close_ts_ns": t0 + 9 * HOUR_NS, "hold_ns": 8 * HOUR_NS, "fee_in_e8": 20_000, "funding_e8": 50_000,
                    "gross_e8": -50_000_000, "net_e8": -50_070_000, "fill_ratio": 0.30, "mae_bps": 200.0, "vetoes_caused_while_open": 80,
                    "exit_reason": "TakeProfitSv", "best_bbo_after_8h_bps": -1.0, "be_near_miss_cnt": 0})
        ds["trades"] = trs
        ds["trades_by_key"] = {(t["arm"], t["tier"], t["trade_id"]): t for t in trs}
        ds["events_by_type"]["funding_settlement"] = [{"arm": "M3Manual", "tier": "Tier100", "trade_id": 6, "ts_ns": t0 + EIGHT_HOURS_NS + 60_000_000_000, "funding_cost_e8": 50_000}]
        ds["latest_state"]["snapshots"] = [{"arm": "M3Manual", "tier": "Tier100", "manual_reserve_e8": E8, "active_slots": 5}]

        e1, e2 = run_mod_e(ds), run_mod_e(ds)
        g2 = e1["bz02_breakeven_decay_counterfactual"]["counterfactual_grid"]["+2.0bp"]
        self.assertGreaterEqual(g2["false_cuts_on_eventual_tp4_cnt"], 1)
        man = e1["r5_fondo15_one_to_one_simulation"]["manual_arms_real"]
        man2 = e2["r5_fondo15_one_to_one_simulation"]["manual_arms_real"]
        self.assertEqual(man["vl_touched_usd"], 0.0)
        for rk, rv in man["rules"].items():
            self.assertEqual(rv["vl_touched_usd"], 0.0)
            self.assertLessEqual(rv["f15_spent_usd"], man["f15_total_budget_usd"] + 1e-9)
            self.assertEqual(rv["p_placebo"], man2["rules"][rk]["p_placebo"])

    def test_g_mod_f_nw_lag6_boot_loso_and_ex_strk(self) -> None:
        xs = [1.0, -0.5, 2.0, 0.25, -1.0, 0.75, 1.5, -0.25, 0.5, 1.25] * 4
        n, mu = len(xs), sum(xs) / len(xs)
        res = [x - mu for x in xs]
        lrv0 = sum(v * v for v in res) / n
        nw0 = newey_west_tstat(xs, lag=0)
        self.assertAlmostEqual(nw0["t_nw"], mu / math.sqrt(lrv0 / n), places=12)
        lrv6 = lrv0 + sum(2.0 * (1.0 - k / 7.0) * (sum(res[t] * res[t - k] for t in range(k, n)) / n) for k in range(1, 7))
        nw6 = newey_west_tstat(xs, lag=6)
        self.assertEqual(nw6["lag"], 6.0)
        self.assertAlmostEqual(nw6["t_nw"], mu / math.sqrt(max(lrv6, 0.0) / n), places=12)
        ci1, ci2 = block_bootstrap_ci(xs, block_len=5, n_boot=300, seed=MASTER_SEED), block_bootstrap_ci(xs, block_len=5, n_boot=300, seed=MASTER_SEED)
        self.assertEqual(ci1, ci2)
        self.assertLessEqual(ci1[0], ci1[1])

        ds = _base_dataset(uptime_h=2.0)
        t0 = ds["meta"]["first_ts_ns"]
        # M4Ref ends at -$200 net MTM (STRK -$250 closed+open, ADA +$50); M3Ref flat $0
        ds["regime_series"][("M4Ref", "Tier1000")] = [(i + 1, t0 + i * 60_000_000_000, int((1000.0 - 20.0 * (i + 1)) * E8), 0, 0, 0, 0, 0) for i in range(10)]
        ds["regime_series"][("M3Ref", "Tier1000")] = [(i + 1, t0 + i * 60_000_000_000, int(1000.0 * E8), 0, 0, 0, 0, 0) for i in range(10)]
        ds["trades"] = [
            {"arm": "M4Ref", "tier": "Tier1000", "trade_id": 1, "symbol": "STRKUSDT", "net_e8": -200 * E8},
            {"arm": "M4Ref", "tier": "Tier1000", "trade_id": 2, "symbol": "ADAUSDT", "net_e8": 50 * E8},
        ]
        ds["open_positions"] = [{"arm": "M4Ref", "tier": "Tier1000", "trade_id": 3, "symbol": "STRKUSDT", "upnl_e8": -48 * E8, "open_fee_e8": 1 * E8, "open_fund_e8": 1 * E8}]
        mf = run_mod_f(ds, None, None, None, None, {}, {}, {}, {}, {})
        json.dumps(mf, sort_keys=True, allow_nan=False)
        self.assertIsNone(mf["evolution_19h_to_cur"]["r1_17h_to_cur"]["baseline"])
        self.assertIsNone(mf["evolution_19h_to_cur"]["r2_19h_to_cur"]["baseline"])
        p = next(x for x in mf["global_inference_pairs"] if x["pair_id"] == "M4Ref-M3Ref")
        self.assertAlmostEqual(p["delta_e_mtm_usd"], -200.0, places=4)
        self.assertAlmostEqual(p["ex_strk_delta_usd"], 50.0, places=4)
        self.assertEqual((p["loso"]["n_symbols_evaluated"], p["loso"]["loso_worst_dropped_sym"], p["loso"]["loso_all_same_sign"]), (23, "STRKUSDT", False))
        self.assertAlmostEqual(p["loso"]["loso_max_delta_usd"], 50.0, places=4)

    def test_h_real_42h_pipeline_report_and_determinism(self) -> None:
        with self.assertRaises(ValueError):
            sanitize_json({"bad": float("nan")})
        with self.assertRaises(ValueError):
            sanitize_json({"bad": float("inf")})
        if not VAULT_42H.is_dir():
            self.skipTest("42h vault snapshot not present locally")
        with tempfile.TemporaryDirectory() as td:
            j1, m1 = Path(td) / "out1.json", Path(td) / "rep1.md"
            j2, m2 = Path(td) / "out2.json", Path(td) / "rep2.md"
            kw = dict(r1_json=R1_42H, r2_json=R2_42H, r1_baseline_json=R1_17H, r2_baseline_json=R2_19H)
            p1, sha1 = run_master_pipeline(VAULT_42H, j1, m1, **kw)
            _, sha2 = run_master_pipeline(VAULT_42H, j2, m2, **kw)
            self.assertEqual(sha1, sha2)
            md1_b, md2_b = m1.read_bytes(), m2.read_bytes()
            self.assertEqual(md1_b, md2_b)
            self.assertLessEqual(len(md1_b), MAX_REPORT_BYTES)
            self.assertFalse(md1_b.startswith(b"\xef\xbb\xbf"))
            self.assertNotIn(b"\r", md1_b)
            md_txt = md1_b.decode("utf-8")
            for idx in range(1, 9):
                self.assertIn(f"\n## {idx}. ", md_txt)
            for forbidden in ("NaN", "Infinity", "TODO", "TBD", "FIXME"):
                self.assertNotIn(forbidden, md_txt)

            t17 = p1["mod_a_health_rss_t0"]["telemetry_17"]
            self.assertTrue(t17["overall_pass"])
            self.assertEqual((t17["passed_count"], t17["total_checks"]), (17, 17))
            self.assertEqual(p1["meta"]["global_max_abs_drift_e8"], 0)
            self.assertEqual(p1["meta"]["total_truncated_tail_lines"], 0)
            self.assertTrue(p1["promotion_forbidden_lt_168h"])
            mf = p1["mod_f_synthesis_stats"]
            self.assertFalse(mf["epistemic_verdict"]["any_pair_passes_t_crit_lag6"])
            self.assertLess(mf["epistemic_verdict"]["max_abs_t_nw_lag6"], T_CRIT_V4)
            dm = mf["v44_decision_matrix"]
            self.assertEqual(dm["R1_WIN_CEILINGS"]["status"], "SCAR_LOCK_FALSIFIED")
            self.assertEqual(dm["R4_PA01_QUEUE_ABORTS"]["status"], "SCAR_LOCK_FALSIFIED")
            self.assertEqual(dm["R5_ZOMBIES_BZ02_F15"]["status"], "SCAR_LOCK_FALSIFIED")


if __name__ == "__main__":
    unittest.main()
