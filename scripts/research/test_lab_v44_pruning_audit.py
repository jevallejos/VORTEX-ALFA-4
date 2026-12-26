"""Adversarial QA unit & real-vault integration tests for lab_v44_pruning_audit."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
import sys
import tempfile
from typing import Any
import unittest

sys.dont_write_bytecode = True

RESEARCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = RESEARCH_DIR.parents[1]
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from lab_v44_master42h import ARM_ID_TO_DIR, DEFAULT_T0_NS, E8, EXPECTED_STEPPER_TARGETS_BPS, MANUAL_ARMS, TIERS  # noqa: E402
from lab_v44_master42h.loader_42h import KEEP_EVENT_TYPES  # noqa: E402
from lab_v44_pruning_audit.mod_p1_antistub import run_mod_p1  # noqa: E402
from lab_v44_pruning_audit.mod_p2_prune_emergency import run_mod_p2  # noqa: E402
from lab_v44_pruning_audit.mod_p3_freeze_dirdrift_delta import run_mod_p3  # noqa: E402
from lab_v44_pruning_audit_runner import MAX_REPORT_BYTES, run_pruning_audit_pipeline, sanitize_json  # noqa: E402

VAULT_63H = REPO_ROOT / "data_local" / "audit_v431_63h" / "vault_v4_168h"
BASE_42H_JSON = REPO_ROOT / "data_local" / "audit_v431_42h" / "lab_v44_master42h_results.json"
CUR_63H_JSON = REPO_ROOT / "data_local" / "audit_v431_63h" / "lab_v44_master_63h_results.json"
MIN_NS, HOUR_NS = 60_000_000_000, 3_600_000_000_000


def _base_ds(uptime_h: float = 40.0, t0_run_ns: int = DEFAULT_T0_NS - 20 * HOUR_NS, pulse_seq: int | None = None) -> dict[str, Any]:
    eof_ns = t0_run_ns + int(uptime_h * HOUR_NS)
    return {
        "meta": {
            "run_id": "synth_pruning", "engine_version": "v4.3.1",
            "pulse_seq": pulse_seq if pulse_seq is not None else int(uptime_h * 60),
            "ts_ns": eof_ns, "uptime_secs": int(uptime_h * 3600), "uptime_h": uptime_h,
            "events_processed": 500, "global_max_abs_drift_e8": 0, "total_open_positions": 0,
            "cycle_totals": {"global": 0, "by_arm": {}, "by_group": {}}, "arms_count": 16,
            "trades_count": 0, "duplicate_trade_keys": 0, "truncated_tail_lines": {},
            "total_truncated_tail_lines": 0, "corrupt_mid_lines": {}, "first_ts_ns": t0_run_ns, "last_ts_ns": eof_ns,
        },
        "latest_state": {"engine_version": "v4.3.1", "snapshots": [], "open_positions": []},
        "disk_audit": {"uptime_h": uptime_h, "total_mib": 10.0, "mib_per_h": 0.25, "proj_168h_mib": 42.0, "by_category": {}},
        "market_1m": {"pulses": [], "by_symbol": {}, "stats": {"oi_by_symbol": {}}},
        "trades": [], "trades_by_key": {}, "open_positions": [], "open_pos_by_key": {},
        "events_by_type": {k: [] for k in sorted(KEEP_EVENT_TYPES)},
        "feeder_rss_series": [], "open_snaps": [], "regime_series": {}, "regime_drift_nonzero": 0,
    }


def _bar(ts_ns: int, mid: float, hi: float | None = None, lo: float | None = None, spread_bps: float = 2.0, l5_usd: float = 50_000.0) -> dict[str, Any]:
    return {
        "pulse_seq": 1, "ts_ns": ts_ns, "min_idx": ts_ns // MIN_NS,
        "open_mid_e8": int(round(mid * E8)), "high_mid_e8": int(round((hi if hi is not None else mid) * E8)),
        "low_mid_e8": int(round((lo if lo is not None else mid) * E8)), "close_mid_e8": int(round(mid * E8)),
        "spread_bps": spread_bps, "spread_max_1m_bps": spread_bps, "sigma_60s_bps": 10.0,
        "min_bid_l5_e8": int(round(l5_usd * E8)), "min_ask_l5_e8": int(round(l5_usd * E8)),
        "close_oi_e8": int(100_000 * E8), "funding_rate_e8": 0, "buy_vol_1m_e8": 0, "sell_vol_1m_e8": 0, "max_hawkes_rho_1m": 0.5,
    }


def _as_tr(arm: str, tid: int, sym: str, fr: float, xpx: int, gross: int, fout: int, fnd: int, t0: int, hold_m: int) -> dict[str, Any]:
    fin = 2_000_000
    net = gross - fin - fout - fnd
    return {
        "arm": arm, "family": "M3", "tier": "Tier100", "trade_id": tid, "symbol": sym, "side": "Long",
        "exit_reason": "PruneAntiStub", "fill_ratio": fr, "entry_px_e8": 100 * E8, "exit_px_e8": xpx,
        "qty_e8": E8, "filled_notional_e8": 100 * E8, "gross_e8": gross, "fee_in_e8": fin, "fee_out_e8": fout,
        "funding_e8": fnd, "net_e8": net, "net_bps": net / 1_000_000.0, "tp_target_bps": 12.0,
        "first_fill_ts_ns": t0, "close_ts_ns": t0 + hold_m * MIN_NS, "hold_ns": hold_m * MIN_NS, "exit_queue_wait_ms": 0,
    }


def _sync_keys(ds: dict[str, Any]) -> None:
    ds["trades_by_key"] = {(t["arm"], t["tier"], int(t["trade_id"])): t for t in ds["trades"]}
    ds["open_pos_by_key"] = {(o["arm"], o["tier"], int(o["trade_id"])): o for o in ds["open_positions"]}
    ds["meta"]["trades_count"], ds["meta"]["total_open_positions"] = len(ds["trades"]), len(ds["open_positions"])


class TestLabV44PruningAudit(unittest.TestCase):
    """Adversarial synthetic invariants + real 63h vault determinism checks."""

    def test_a_antistub_e8_sign_and_maker_taker_crosscheck(self) -> None:
        ds = _base_ds(uptime_h=6.0)
        t0 = ds["meta"]["first_ts_ns"]
        # 1) Pos Maker 2.0bp, 2) Neg Taker 5.5bp, 3) Neg blended 2.5bp + taker_fallback_close, 4) Live <15% stub in M3Ref
        ds["trades"] = [
            _as_tr("M3CycleV2", 1, "SOLUSDT", 0.05, 10_010_000_000, 10_000_000, 2_002_000, 0, t0, 35),
            _as_tr("M3CycleV2", 2, "SOLUSDT", 0.08, 9_990_000_000, -10_000_000, 5_494_500, 100_000, t0, 40),
            _as_tr("M3Ref", 3, "ADAUSDT", 0.12, 9_995_000_000, -5_000_000, 2_498_750, 0, t0, 45),
        ]
        ds["open_positions"] = [{
            "arm": "M3Ref", "tier": "Tier100", "trade_id": 4, "symbol": "ADAUSDT", "side": "Long",
            "fill_ratio_bps": 600, "entry_px_e8": 100 * E8, "qty_e8": E8, "tp_px_e8": 10_012_000_000,
            "upnl_e8": -3_000_000, "open_fee_e8": 200_000, "open_fund_e8": 50_000, "hold_secs": 7200.0, "entry_ts_ns": t0 + 10 * MIN_NS,
        }]
        ds["events_by_type"]["prune_action"] = [
            {"rule": "AntiStub", "action": "maker_bbo_evict", "arm": "M3CycleV2", "tier": "Tier100", "trade_id": 1, "ts_ns": t0 + 34 * MIN_NS},
            {"rule": "AntiStub", "action": "maker_bbo_evict", "arm": "M3CycleV2", "tier": "Tier100", "trade_id": 2, "ts_ns": t0 + 39 * MIN_NS},
            {"rule": "AntiStub", "action": "taker_fallback_close", "arm": "M3CycleV2", "tier": "Tier100", "trade_id": 2, "ts_ns": t0 + 40 * MIN_NS},
            {"rule": "AntiStub", "action": "maker_bbo_evict", "arm": "M3Ref", "tier": "Tier100", "trade_id": 3, "ts_ns": t0 + 44 * MIN_NS},
            {"rule": "AntiStub", "action": "taker_fallback_close", "arm": "M3Ref", "tier": "Tier100", "trade_id": 3, "ts_ns": t0 + 45 * MIN_NS},
        ]
        _sync_keys(ds)

        res = run_mod_p1(ds)
        jp, bd = res["antistub_join_and_population"], res["breakdowns"]
        sm, tv = res["sign_and_maker_vs_taker_attribution"], res["sensitivity_grid_and_telemetry_verdict"]["telemetry_verdict"]
        exp_net, exp_open_nm = 5_998_000 - 17_594_500 - 9_498_750, -3_250_000
        self.assertEqual((jp["closed_e8"]["e8_accounting_drift"], jp["closed_e8"]["net_e8"]), (0, exp_net))
        self.assertIs(type(jp["closed_e8"]["net_e8"]), int)
        self.assertTrue(jp["exact_1to1_maker_to_closed"])
        self.assertEqual((jp["open_live_stubs_cnt"], jp["open_stubs_in_base_cnt"], jp["open_stubs_in_hyper1200_cnt"]), (1, 1, 0))
        for grp in (bd["by_universe"], bd["by_policy_regime"], bd["by_arm"], bd["by_tier"], bd["by_fill_ratio_band"]):
            self.assertEqual(sum(v["closed_net_e8"] for v in grp.values()), exp_net)
            self.assertEqual(sum(v["open_net_mtm_e8"] for v in grp.values()), exp_open_nm)
            self.assertEqual(sum(v["unified_net_mtm_e8"] for v in grp.values()), exp_net + exp_open_nm)
            self.assertTrue(all(type(v["closed_net_e8"]) is int for v in grp.values()))
        self.assertEqual((sm["sign_split"]["positive"]["count"], sm["sign_split"]["negative"]["count"]), (1, 2))
        self.assertEqual((sm["cross_check"]["disagreement_cnt"], sm["cross_check"]["partial_maker_then_taker_fallback_cnt"]), (1, 1))
        self.assertEqual(sm["cross_check"]["partial_blended_fee_bps_range"], [2.5, 2.5])
        self.assertEqual(tv["v44_block_a_stub_telemetry"], "JUSTIFIED")

    def test_b_antistub_counterfactual_and_sensitivity(self) -> None:
        ds = _base_ds(uptime_h=3.0)
        t0 = ds["meta"]["first_ts_ns"]
        ds["market_1m"]["by_symbol"]["SOLUSDT"] = [_bar(t0 + m * MIN_NS, 99.98, hi=100.02, lo=99.94) for m in (15, 20, 30, 35)] + [_bar(t0 + 40 * MIN_NS, 100.18, hi=100.25, lo=100.0)]
        ds["market_1m"]["by_symbol"]["ADAUSDT"] = [_bar(t0 + m * MIN_NS, 99.96, hi=100.0, lo=99.92) for m in (15, 20, 30, 35)] + [_bar(t0 + 40 * MIN_NS, 79.0, hi=99.5, lo=78.0)]
        ds["trades"] = [
            _as_tr("M3CycleV2", 11, "SOLUSDT", 0.05, 9_998_000_000, -2_000_000, 2_000_000, 0, t0, 35),
            _as_tr("M3CycleV2", 12, "ADAUSDT", 0.08, 9_996_000_000, -4_000_000, 5_497_800, 0, t0, 35),
        ]
        _sync_keys(ds)

        res = run_mod_p1(ds)
        sanitize_json(res)
        for hz in ("+1h", "EOF"):
            h = res["counterfactual_market_1m_and_bc01"]["horizons"][hz]
            self.assertEqual((h["tp_hit_cnt"], h["liq_avoided_cnt"]), (1, 1))
        sv = res["sensitivity_grid_and_telemetry_verdict"]
        self.assertEqual((sv["fixed_cohort_ge15m_cnt"], len(sv["grid"])), (2, 12))
        for cell in sv["grid"].values():
            self.assertTrue(all(math.isfinite(cell[k]) for k in ("E0_usd", "E1_usd", "E2_usd")))
            self.assertLessEqual(cell["E2_e8"], cell["E1_e8"])

    def test_c_prune_emergency_l2a_vs_l2b_e2_and_paired_twins(self) -> None:
        ds = _base_ds(uptime_h=30.0)
        t0 = ds["meta"]["first_ts_ns"]
        ts_l2a, ts_l2b = t0 + 2 * HOUR_NS, t0 + 25 * HOUR_NS
        # STRKUSDT L5=$400 vs $656.25 exit notional -> ratio=1.64x (>100% H43-09 breach); ADAUSDT rebounds to TP
        ds["market_1m"]["by_symbol"]["STRKUSDT"] = [_bar(ts_l2a, 1.095, 1.10, 1.09, 5.0, 400.0), _bar(ts_l2a + HOUR_NS, 1.25, 1.26, 1.20, 5.0, 400.0)]
        ds["market_1m"]["by_symbol"]["ADAUSDT"] = [_bar(ts_l2b, 93.0, 93.5, 92.5, 2.0, 50_000.0), _bar(ts_l2b + 10 * MIN_NS, 100.3, 100.5, 93.0, 2.0, 50_000.0)]
        ds["trades"] = [
            {"arm": "M4Ref", "family": "M4", "tier": "Tier2000", "trade_id": 101, "symbol": "STRKUSDT", "side": "Short",
             "exit_reason": "PruneEmergency", "entry_px_e8": E8, "exit_px_e8": 109_375_000, "qty_e8": 600 * E8,
             "filled_notional_e8": 600 * E8, "gross_e8": -5_625_000_000, "fee_in_e8": 12_000_000, "fee_out_e8": 36_093_750,
             "funding_e8": 0, "net_e8": -5_673_093_750, "tp_target_bps": 12.0, "exit_opp_l5_e8": 40_000_000_000,
             "first_fill_ts_ns": t0, "close_ts_ns": ts_l2a},
            {"arm": "M4FortressV3", "family": "M4", "tier": "Tier2000", "trade_id": 201, "symbol": "STRKUSDT", "side": "Short",
             "exit_reason": "IsolatedLiquidation", "first_fill_ts_ns": t0 + MIN_NS, "close_ts_ns": ts_l2a + HOUR_NS, "net_e8": -12_000_000_000},
            {"arm": "M3Ref", "family": "M3", "tier": "Tier100", "trade_id": 102, "symbol": "ADAUSDT", "side": "Long",
             "exit_reason": "PruneEmergency", "entry_px_e8": 100 * E8, "exit_px_e8": 93 * E8, "qty_e8": E8,
             "filled_notional_e8": 100 * E8, "gross_e8": -700_000_000, "fee_in_e8": 2_000_000, "fee_out_e8": 5_115_000,
             "funding_e8": 0, "net_e8": -707_115_000, "tp_target_bps": 12.0, "exit_opp_l5_e8": 5_000_000_000_000,
             "first_fill_ts_ns": t0, "close_ts_ns": ts_l2b},
        ]
        ds["open_positions"] = [{
            "arm": "M4Manual", "tier": "Tier2000", "trade_id": 301, "symbol": "STRKUSDT", "side": "Short",
            "entry_ts_ns": t0 + 2 * MIN_NS, "upnl_e8": -2_000_000_000, "open_fee_e8": 12_000_000, "open_fund_e8": 0,
        }]
        ds["events_by_type"]["prune_action"] = [
            {"rule": "Emergency", "action": "emergency_taker_close", "arm": "M4Ref", "tier": "Tier2000", "trade_id": 101,
             "symbol": "STRKUSDT", "side": "Short", "ts_ns": ts_l2a, "cost_e8": 5_673_093_750, "mae_bps": 945.0, "dist_liq_pct": 9.8, "age_secs": 7200.0},
            {"rule": "Emergency", "action": "chronic_taker_close", "arm": "M3Ref", "tier": "Tier100", "trade_id": 102,
             "symbol": "ADAUSDT", "side": "Long", "ts_ns": ts_l2b, "cost_e8": 707_115_000, "mae_bps": 700.0, "dist_liq_pct": 12.5, "age_secs": 90000.0},
        ]
        _sync_keys(ds)

        res = run_mod_p2(ds)
        s1, s2, s3 = res["l2a_vs_l2b_strict_audit"], res["paired_live_natural_experiment"], res["universe_decomposition_and_scar_lock_f08"]
        self.assertTrue(s1["join_integrity_tid02"]["exact_1to1_match"])
        self.assertEqual((s1["L2A"]["count"], s1["L2B"]["count"]), (1, 1))
        self.assertEqual((s1["L2A"]["breaches_gt_20pct"], s1["L2A"]["breaches_gt_100pct"]), (1, 1))
        self.assertEqual((s1["combined"]["breaches_gt_20pct"], s1["combined"]["breaches_gt_100pct"]), (1, 1))
        self.assertTrue(s1["L2A"]["e2_e8"] < s1["L2A"]["e1_e8"] < s1["L2A"]["e0_e8"])
        self.assertEqual(s2["waves_count"], 1)
        w = next(iter(s2["by_wave"].values()))
        self.assertEqual((w["l2a_paired_events"], w["unique_twins_matched"], w["twins_liquidated"], w["twins_open_survivors_ls01"]), (1, 2, 1, 1))
        self.assertEqual(s3["l2b_chronic_counterfactual_eof"]["cf_hit_tp"], 1)
        self.assertEqual(s3["verdicts"]["F08_STATUS"], "F08_CONFIRMED_EX_STRK_BLIND_L2_HURTS_ZERO_LIQS")

    def test_d_blackbox_underpowered_vs_permutation_500x(self) -> None:
        def _mk_bb_ds(n_pairs: int) -> dict[str, Any]:
            ds = _base_ds(uptime_h=60.0)
            t0 = ds["meta"]["first_ts_ns"]
            for i in range(n_pairs):
                ts_l, ts_s, sym_l, sym_s = t0 + (2 * i + 1) * 8 * HOUR_NS, t0 + (2 * i + 2) * 8 * HOUR_NS, f"LIQ{i}USDT", f"SURV{i}USDT"
                ds["trades"].append({"arm": "M4FortressV3", "family": "M4", "tier": "Tier100", "trade_id": 10 + i,
                                     "symbol": sym_l, "side": "Short", "exit_reason": "IsolatedLiquidation",
                                     "sec_to_mae_500_bp": 300.0, "entry_er_5m": 0.8, "entry_sigma_15m_bps": 40.0})
                ds["open_positions"].append({"arm": "M4Manual", "tier": "Tier100", "trade_id": 50 + i,
                                             "symbol": sym_s, "side": "Short", "entry_ts_ns": ts_s - HOUR_NS, "entry_px_e8": 100 * E8})
                ds["events_by_type"]["flight_blackbox_60s"].extend([
                    {"arm": "M4FortressV3", "tier": "Tier100", "trade_id": 10 + i, "symbol": sym_l, "side": "Short", "trigger": "isolated_liquidation", "ts_ns": ts_l,
                     "samples": [{"spread_bps": 12.0, "sigma_60s_bps": 120.0 + i, "bid_l1_e8": 500 * E8, "ask_l1_e8": 500 * E8, "hawkes_rho": 4.0, "buy_vol_1s_e8": 100 * E8, "sell_vol_1s_e8": 10 * E8}]},
                    {"arm": "M4Manual", "tier": "Tier100", "trade_id": 50 + i, "symbol": sym_s, "side": "Short", "trigger": "near_liq_10pct", "ts_ns": ts_s,
                     "samples": [{"spread_bps": 2.0, "sigma_60s_bps": 12.0 + i, "bid_l1_e8": 5000 * E8, "ask_l1_e8": 5000 * E8, "hawkes_rho": 0.4, "buy_vol_1s_e8": 50 * E8, "sell_vol_1s_e8": 50 * E8}]},
                ])
            _sync_keys(ds)
            return ds

        ep2 = run_mod_p2(_mk_bb_ds(1))["flow_velocity_blackbox_discrimination"]["epistemic_validation"]
        self.assertEqual((ep2["status"], ep2["n_eff"], ep2["statistically_significant"]), ("UNDERPOWERED_N_EFF_LT_5", 2, False))
        ds6 = _mk_bb_ds(3)
        ep6_a = run_mod_p2(ds6)["flow_velocity_blackbox_discrimination"]["epistemic_validation"]
        ep6_b = run_mod_p2(ds6)["flow_velocity_blackbox_discrimination"]["epistemic_validation"]
        self.assertEqual((ep6_a["status"], ep6_a["n_eff"], ep6_a["permutation_runs"], ep6_a["observed_wave_acc"]), ("EVALUATED_PERMUTATION_500X", 6, 500, 1.0))
        self.assertEqual(ep6_a["p_value"], ep6_b["p_value"])

    def test_e_mod_p3_longitudinal_freeze_rss_and_dirdrift(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            vdir, t0_run = Path(td), DEFAULT_T0_NS - 2 * HOUR_NS
            ds = _base_ds(uptime_h=4.0, t0_run_ns=t0_run, pulse_seq=4)
            ds["market_1m"]["pulses"] = [{"pulse_seq": p, "ts_ns": t0_run + p * HOUR_NS} for p in range(1, 5)]
            ts_dd = t0_run + 3 * HOUR_NS
            ds["market_1m"]["by_symbol"]["STRKUSDT"] = [
                _bar(ts_dd, 100.0, 100.1, 99.9), _bar(ts_dd + 10 * MIN_NS, 105.0, 105.5, 100.2), _bar(ts_dd + 30 * MIN_NS, 106.0, 106.5, 104.5),
            ]
            for arm, is_v2 in (("M3CycleV2", True), ("M3Manual", False)):
                ap = vdir / ARM_ID_TO_DIR[arm]
                ap.mkdir(parents=True, exist_ok=True)
                rows = [json.dumps({"pulse_seq": p, "ts_ns": t0_run + p * HOUR_NS, "tiers": [{"tier": "Tier100", "cycle_flush": (
                    {"ratio_pct": 18.0, "theta_pct": 12.0, "ratio_bps": 1800, "cycle_op_gain_e8": 50_000_000, "g_min_e8": 100_000_000, "cycle_state": "ACTIVE", "cycle_elapsed_h": float(p), "red_positions_count": 1}
                    if is_v2 else {"realizable_equity_e8": 10_010_000_000, "target_e8": 10_020_000_000, "cycle_start_w_op_e8": 10_000_000_000, "target_bps": 20, "cycle_elapsed_h": float(p), "cycle_state": "OPEN", "red_positions_count": 1}
                )}]}) for p in range(1, 5)]
                (ap / "regime_1m.jsonl").write_text("\n".join(rows) + "\n", encoding="utf-8")

            ds["latest_state"]["snapshots"] = [
                {"arm": a, "tier": t, "target_bps": EXPECTED_STEPPER_TARGETS_BPS[t], "veto_breakdown": {"dir_drift": 0, "storm_shield": 0}}
                for a in sorted(MANUAL_ARMS) for t in TIERS
            ] + [{"arm": "M4TargetV3", "tier": "Tier100", "target_bps": 20, "veto_breakdown": {"dir_drift": 5, "storm_shield": 0}}]
            ds["feeder_rss_series"] = [(t0_run + p * HOUR_NS, "RSS_15M", 100_000 + 5 * p, 40_000 + 5 * p) for p in range(1, 5)]
            ds["events_by_type"]["manual_command_ack"] = [{"ts_ns": DEFAULT_T0_NS - MIN_NS, "action": "SetManualTarget"}]
            ds["events_by_type"]["cycle_flush"] = [{"arm": "M3Manual", "tier": "Tier100", "ts_ns": t0_run + HOUR_NS, "vault_transfer_e8": 10_000_000}]
            ds["events_by_type"]["vault_sweep"] = [{"arm": "M4Ref", "tier": "Tier100", "ts_ns": ts_dd, "amount_e8": 250_000_000, "vault_locked_after_e8": 250_000_000, "phase_after": "Steady"}]
            ds["events_by_type"]["shield_veto_signal"] = [{"layer": "dir_drift", "arm": "M4TargetV3", "symbol": "STRKUSDT", "side": "Short", "ts_ns": ts_dd, "mid_e8": 100 * E8, "dir_drift_6h_bps": 650.0}]
            ds["trades"] = [{"arm": "M4FortressV3", "family": "M4", "tier": "Tier100", "trade_id": 77, "symbol": "STRKUSDT", "side": "Short",
                             "exit_reason": "IsolatedLiquidation", "first_fill_ts_ns": ts_dd, "close_ts_ns": ts_dd + 20 * MIN_NS, "net_e8": -2_000_000_000, "mae_bps": 1950.0}]
            _sync_keys(ds)

            res = run_mod_p3(ds, vdir, None, None, t0_ns=DEFAULT_T0_NS)
            sanitize_json(res)
            fr, hyg, dd = res["cycle_freeze_autopsy"], res["stepper_clean_window_updated"]["hygiene"], res["exp05_dirdrift_and_a24_audit"]
            self.assertEqual((fr["freeze_summary"]["cycles_pre_base"], fr["freeze_summary"]["cycles_in_window"]), (1, 0))
            self.assertGreater(fr["ref_option_a_plus_contrast"]["in_freeze_locked_usd"], 0.0)
            self.assertEqual((fr["ref_option_a_plus_contrast"]["in_freeze_locked_usd"], fr["ref_option_a_plus_contrast"]["cycle_arms_in_freeze_locked_usd"]), (2.5, 0.0))
            self.assertIn("Tier100", fr["cycle_v2_arms"]["M3CycleV2"])
            self.assertIn("Tier100", fr["target_mtm_arms"]["M3Manual"])
            self.assertEqual((hyg["hygiene_pass"], hyg["acks_post_t0"]), (True, 0))
            self.assertEqual(res["longitudinal_delta_base_to_cur"]["rss_window_audit"]["overall_diagnosis"], "CONFIRMED_PLATEAU")
            self.assertEqual(dd["counterfactual_market_1m"]["all_1m_dedup"]["adverse_100bp_avoided_pct"], 100.0)
            self.assertGreater(dd["counterfactual_market_1m"]["all_1m_dedup"]["cf_ev_avoided_bps"], 0.0)
            self.assertEqual((dd["paired_live_m4_windows"]["arms"]["M4FortressV3"]["targeted_liqs"], dd["paired_live_m4_windows"]["arms"]["M4TargetV3"]["targeted_liqs"]), (1, 0))

    def test_f_runner_sanitize_and_real_63h_2x_sha256_determinism(self) -> None:
        for bad in (float("nan"), float("inf"), -float("inf")):
            with self.assertRaises(ValueError):
                sanitize_json({"bad": bad})
        if not VAULT_63H.is_dir():
            self.skipTest("63h vault snapshot not present locally")
        with tempfile.TemporaryDirectory() as td:
            j1, m1, j2, m2 = Path(td) / "out1.json", Path(td) / "rep1.md", Path(td) / "out2.json", Path(td) / "rep2.md"
            kw = dict(baseline_master_json=BASE_42H_JSON, current_master_json=CUR_63H_JSON)
            p1, sha1 = run_pruning_audit_pipeline(VAULT_63H, j1, m1, **kw)
            _, sha2 = run_pruning_audit_pipeline(VAULT_63H, j2, m2, **kw)
            self.assertEqual(sha1, sha2)
            self.assertEqual(j1.read_bytes(), j2.read_bytes())
            md1_b, md2_b = m1.read_bytes(), m2.read_bytes()
            self.assertEqual(md1_b, md2_b)
            self.assertLessEqual(len(md1_b), MAX_REPORT_BYTES)
            self.assertNotIn(b"\r\n", md1_b)
            self.assertNotIn(b"\r", md1_b)
            self.assertFalse(md1_b.startswith(b"\xef\xbb\xbf"))
            md_txt = md1_b.decode("utf-8")
            for idx in range(1, 6):
                self.assertIn(f"\n## {idx}. ", md_txt)
            self.assertIsNone(re.search(r"(?<![A-Za-z])(?:NaN|Inf|Infinity|TODO|TBD|FIXME)(?![A-Za-z])", md_txt))

            self.assertEqual((p1["meta"]["global_max_abs_drift_e8"], p1["meta"]["total_truncated_tail_lines"]), (0, 0))
            jp1 = p1["mod_p1_antistub"]["antistub_join_and_population"]
            self.assertEqual((jp1["closed_prune_antistub_cnt"], jp1["open_live_stubs_cnt"]), (374, 18))
            p2s = p1["mod_p2_prune_emergency"]["l2a_vs_l2b_strict_audit"]
            self.assertTrue(p2s["join_integrity_tid02"]["exact_1to1_match"])
            self.assertEqual((p2s["combined"]["count"], p2s["L2A"]["count"], p2s["L2B"]["count"]), (33, 15, 18))
            p3 = p1["mod_p3_freeze_dirdrift_delta"]
            self.assertEqual(p3["cycle_freeze_autopsy"]["freeze_summary"]["cycles_in_window"], 0)
            self.assertTrue(p3["stepper_clean_window_updated"]["hygiene"]["hygiene_pass"])
            self.assertEqual(p3["longitudinal_delta_base_to_cur"]["rss_window_audit"]["overall_diagnosis"], "CONFIRMED_PLATEAU")
            self.assertEqual((p1["promotion_forbidden_lt_432h"], p1["k_budget_spent"]), (True, 0))


if __name__ == "__main__":
    unittest.main()
