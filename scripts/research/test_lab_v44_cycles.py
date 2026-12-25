"""Black-box deterministic QA suite for VORTEX-ALFA-4.4 (Linea R2) Small Cycles Lab."""

from __future__ import annotations

import copy
import hashlib
import json
import math
import random
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

RESEARCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = RESEARCH_DIR.parents[1]
if str(RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(RESEARCH_DIR))

from lab_v44_cycles import ARM_ID_TO_DIR, ARM_ORDER, E8, REF_ARMS, TIER_W0_USD, TIERS  # noqa: E402
from lab_v44_cycles.loader_v431 import load_vault_dataset, stream_jsonl_forensic  # noqa: E402
from lab_v44_cycles.mod_a_telemetry_cert import run_mod_a  # noqa: E402
from lab_v44_cycles.mod_b_flush_anatomy import run_mod_b  # noqa: E402
from lab_v44_cycles.mod_d_counterfactual_l5 import compute_leg_friction_bps, run_mod_d  # noqa: E402
from lab_v44_cycles.mod_e_stats_frontier import block_bootstrap_ci, newey_west_tstat, run_mod_e  # noqa: E402
from lab_v44_cycles_runner import run_lab_pipeline, sanitize_json  # noqa: E402

REAL_VAULT_DIR = REPO_ROOT / "data_local" / "audit_v431_cycles_19h" / "vault_v4_168h"
T0_NS = 1_798_000_000_000_000_000
MIN_NS = 60_000_000_000


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)
    path.write_bytes(text.encode("utf-8"))


def _build_synthetic_vault(vault_dir: Path) -> None:
    """Create a complete 16-arm x 4-tier synthetic vault with exact zero-drift accounting."""
    vault_dir.mkdir(parents=True, exist_ok=True)
    m1_rows = [{
        "pulse_seq": p, "ts_ns": T0_NS + p * MIN_NS, "btc_u_bps": 0.5,
        "symbols": [
            {"symbol": "BTCUSDT", "open_mid_e8": 50000 * E8, "high_mid_e8": 50100 * E8, "low_mid_e8": 49900 * E8, "close_mid_e8": 50000 * E8, "spread_bps": 2.0, "spread_max_1m_bps": 2.5, "sigma_60s_bps": 8.0, "min_bid_l5_e8": 25000 * E8, "min_ask_l5_e8": 25000 * E8, "close_oi_e8": 1000000 * E8},
            {"symbol": "STRKUSDT", "open_mid_e8": 5500000, "high_mid_e8": 6700000, "low_mid_e8": 5500000, "close_mid_e8": 5500000 + p * 120000, "spread_bps": 3.0, "spread_max_1m_bps": 4.0, "sigma_60s_bps": 20.0, "min_bid_l5_e8": 8000 * E8, "min_ask_l5_e8": 8000 * E8, "close_oi_e8": 500000 * E8},
        ],
    } for p in range(1, 11)]
    _write_jsonl(vault_dir / "market_1m.jsonl", m1_rows)

    snaps: list[dict[str, Any]] = []
    for arm in ARM_ORDER:
        ap = vault_dir / ARM_ID_TO_DIR[arm]
        ap.mkdir(parents=True, exist_ok=True)
        is_ref = arm in REF_ARMS
        tr_rows, ev_rows, os_rows = [], [], []
        if arm == "M3Ref":
            tr_rows.append({"trade_id": 1, "arm": arm, "tier": "Tier100", "symbol": "BTCUSDT", "side": "Long", "qty_e8": 100000, "entry_px_e8": 50000 * E8, "exit_px_e8": 50060 * E8, "first_fill_ts_ns": T0_NS + MIN_NS, "close_ts_ns": T0_NS + 2 * MIN_NS, "hold_ns": MIN_NS, "dual_clock_gap_ns": MIN_NS, "filled_notional_e8": 50 * E8, "fee_in_e8": 100000, "fee_out_e8": 100000, "funding_e8": 0, "gross_e8": 600000, "net_e8": 400000, "exit_reason": "TakeProfitSv", "wallet_after_e8": 100 * E8 + 400000, "drift_e8": 0, "tp_target_bps": 12.0, "exit_queue_wait_ms": 120, "open_slots_before": 0, "entry_tfi_10s": 0.1, "entry_er_5m": 0.2, "entry_sigma_15m_bps": 15.0, "entry_btc_u_bps": 0.5, "entry_same_l5_usd": 25000.0, "best_upnl_after_max_mae_bps": 5.0})
            ev_rows = [
                {"event_type": "markout_update", "arm": arm, "tier": "Tier100", "trade_id": 1, "symbol": "BTCUSDT", "side": "Long", "completed": True},
                {"event_type": "post_tp_first_hit_60s", "arm": arm, "tier": "Tier100", "trade_id": 1, "symbol": "BTCUSDT", "side": "Long", "exit_queue_wait_ms": 120, "ret_60s_bbo_bps": 1.0, "end_60s_spread_bps": 2.0, "post_mfe_60s_bbo_bps": 3.0, "post_mae_60s_bbo_bps": -1.0, "run_10_20_hit": "none", "stop10_hit_spread_bps": None},
                {"event_type": "prune_action", "arm": arm, "tier": "Tier100", "trade_id": 1, "symbol": "BTCUSDT", "side": "Long", "rule": "AntiStub", "action": "maker_bbo_evict", "cost_e8": 0},
                {"event_type": "funding_settlement", "arm": arm, "tier": "Tier100", "trade_id": 2, "symbol": "BTCUSDT", "amount_e8": 0},
            ]
            os_rows = [{"pulse_seq": 5, "positions": [{"tier": "Tier100", "trade_id": 2, "symbol": "BTCUSDT", "side": "Long", "age_s": 120.0, "upnl_e8": 500000}]}]
        elif arm == "M3Target01":
            tr_rows = [{"trade_id": 1, "arm": arm, "tier": "Tier100", "symbol": "BTCUSDT", "side": "Long", "qty_e8": 100000, "entry_px_e8": 50000 * E8, "exit_px_e8": 49960 * E8, "first_fill_ts_ns": T0_NS + MIN_NS, "close_ts_ns": T0_NS + 5 * MIN_NS, "hold_ns": 4 * MIN_NS, "dual_clock_gap_ns": 4 * MIN_NS, "filled_notional_e8": 50 * E8, "fee_in_e8": 50000, "fee_out_e8": 50000, "funding_e8": 0, "gross_e8": -400000, "net_e8": -500000, "exit_reason": "CycleTargetFlush", "wallet_after_e8": 100 * E8 + 500000, "drift_e8": 0, "tp_target_bps": 12.0, "open_slots_before": 0, "entry_tfi_10s": 0.1, "entry_er_5m": 0.2, "entry_sigma_15m_bps": 15.0, "entry_btc_u_bps": 0.5, "entry_same_l5_usd": 25000.0, "best_upnl_after_max_mae_bps": 2.0}]
            ev_rows = [{"event_type": "cycle_flush", "ts_ns": T0_NS + 5 * MIN_NS, "arm": arm, "tier": "Tier100", "variant": "TargetMtmAll", "cycle_num": 1, "cycle_elapsed_secs": 300.0, "g_cycle_e8": 1000000, "cycle_op_gain_e8": 1500000, "actual_red_cost_e8": 500000, "net_post_e8": 1000000, "liq_debt_e8": 0, "debt_paid_e8": 0, "vault_transfer_e8": 500000, "capital_retained_e8": 500000, "op_wallet_after_e8": 100 * E8 + 500000, "vault_locked_after_e8": 500000, "reds_closed": 1, "green_count_at_flush": 0, "open_count_at_flush": 1, "taker_fee_paid_at_flush_e8": 100000, "flush_gross_e8": -400000, "target_bps": 10, "cycle_start_w_op_e8": 100 * E8, "cycle_peak_realizable_gain_e8": 1200000, "cycle_peak_ts_ns": T0_NS + 5 * MIN_NS, "cycle_min_realizable_gain_e8": -200000, "drift_e8": 0}]
        elif arm == "M4FortressV3":
            tr_rows = [{"trade_id": 1, "arm": arm, "tier": "Tier100", "symbol": "STRKUSDT", "side": "Short", "qty_e8": 500 * E8, "entry_px_e8": 5500000, "exit_px_e8": 6600000, "first_fill_ts_ns": T0_NS + 2 * MIN_NS, "close_ts_ns": T0_NS + 8 * MIN_NS, "hold_ns": 6 * MIN_NS, "dual_clock_gap_ns": 6 * MIN_NS, "filled_notional_e8": 2750000000, "fee_in_e8": 55000, "fee_out_e8": 150000, "funding_e8": 0, "gross_e8": -550000000, "net_e8": -550205000, "exit_reason": "IsolatedLiquidation", "wallet_after_e8": 100 * E8 - 550205000, "drift_e8": 0, "mae_bps": 2000.0, "mfe_bps": 0.0, "open_slots_before": 0, "entry_tfi_10s": 0.0, "entry_er_5m": 0.3, "entry_sigma_15m_bps": 30.0, "entry_btc_u_bps": 0.1, "entry_same_l5_usd": 8000.0, "best_upnl_after_max_mae_bps": 0.0}]
            ev_rows = [
                {"event_type": "liquidation", "ts_ns": T0_NS + 8 * MIN_NS, "arm": arm, "tier": "Tier100", "trade_id": 1, "symbol": "STRKUSDT", "side": "Short", "net_e8": -550205000, "margin_lost_e8": 550000000},
                {"event_type": "flight_blackbox_60s", "ts_ns": T0_NS + 8 * MIN_NS, "arm": arm, "tier": "Tier100", "trade_id": 1, "symbol": "STRKUSDT", "side": "Short", "trigger": "isolated_liquidation", "entry_px_e8": 5500000, "mae_bps": 2000.0, "dist_liq_pct": 0.0, "samples": [{"sec_epoch": 1, "mid_e8": 6500000, "spread_bps": 3.0, "sigma_60s_bps": 20.0, "hawkes_rho": 0.5, "bid_l1_e8": 1000 * E8, "ask_l1_e8": 1000 * E8}]},
            ]
        _write_jsonl(ap / "trades.jsonl", tr_rows)
        _write_jsonl(ap / "events.jsonl", ev_rows)
        _write_jsonl(ap / "open_snap_15m.jsonl", os_rows)

        rg_rows: list[dict[str, Any]] = []
        for p in range(1, 11):
            tiers_p = []
            for t in TIERS:
                w0_e8 = int(TIER_W0_USD[t] * E8)
                wal, vl, f15, upnl = w0_e8, 0, 0, 0
                if arm == "M3Ref" and t == "Tier100":
                    wal, upnl = w0_e8 + (400000 if p >= 2 else 0), (500000 if p >= 4 else 0)
                elif arm == "M3Target01" and t == "Tier100":
                    wal, vl = w0_e8 + (500000 if p >= 5 else 0), (500000 if p >= 5 else 0)
                elif arm == "M3Manual" and t == "Tier100":
                    wal, f15, upnl = w0_e8 + 400000, 1000000, -200000
                elif arm == "M4FortressV3" and t == "Tier100":
                    wal, upnl = (w0_e8 - 550205000, 0) if p >= 8 else (w0_e8, -(p - 1) * 70000000 if p >= 2 else 0)
                tiers_p.append({"tier": t, "wallet_e8": wal, "vault_locked_e8": vl, "manual_reserve_e8": f15, "upnl_e8": upnl, "equity_mtm_e8": wal + vl + f15 + upnl, "max_abs_drift_e8": 0})
            rg_rows.append({"pulse_seq": p, "ts_ns": T0_NS + p * MIN_NS, "tiers": tiers_p})
        _write_jsonl(ap / "regime_1m.jsonl", rg_rows)

        for t_row in rg_rows[-1]["tiers"]:
            t, w0_e8 = t_row["tier"], int(TIER_W0_USD[t_row["tier"]] * E8)
            snaps.append({
                "arm": arm, "tier": t, "wallet_e8": t_row["wallet_e8"], "equity_mtm_e8": t_row["equity_mtm_e8"],
                "unrealized_pnl_e8": t_row["upnl_e8"], "realized_net_e8": t_row["wallet_e8"] - w0_e8 + t_row["vault_locked_e8"] + t_row["manual_reserve_e8"],
                "manual_reserve_e8": t_row["manual_reserve_e8"], "max_abs_drift_e8": 0,
                "cycles_completed": 1 if (arm == "M3Target01" and t == "Tier100") else 0,
                "liquidations_count": 1 if (arm == "M4FortressV3" and t == "Tier100") else 0,
                "target_bps": 0 if is_ref else (10 if arm.endswith("Target01") else 5), "cycle_start_w_op_e8": w0_e8,
                "cycle_mtm_pct": 0.0, "stale_entry_cancels_count": 0, "post_only_rejects_count": 0,
                "cycle_peak_realizable_gain_e8": 0 if is_ref else 100000, "cycle_min_realizable_gain_e8": 0 if is_ref else -50000,
                "cycle_peak_ts_ns": 0 if is_ref else (T0_NS + 5 * MIN_NS),
                "cycle_flush": {"vault_locked_e8": t_row["vault_locked_e8"], "cycle_elapsed_h": 0.1667},
                "veto_breakdown": {"vol_cap": 0, "dir_drift": 0, "storm_shield": 0, "slot_cap": 0},
            })

    latest = {
        "run_id": "syn_v44_test", "engine_version": "v4.3.1", "pulse_seq": 10, "uptime_secs": 600,
        "events_processed": 100, "global_max_abs_drift_e8": 0, "total_open_positions": 1,
        "cycle_totals": {"global": 1, "by_group": {"M3": 1, "M5": 0, "M4": 0}, "by_arm": {a: (1 if a == "M3Target01" else 0) for a in ARM_ORDER}},
        "snapshots": snaps,
        "open_positions": [{"arm": "M3Ref", "tier": "Tier100", "trade_id": 2, "symbol": "BTCUSDT", "side": "Long", "upnl_e8": 500000, "entry_ts_ns": T0_NS + 4 * MIN_NS, "open_fund_e8": 0, "open_fee_e8": 10000, "fill_ratio_bps": 10000, "mae_bps": 5.0}],
    }
    (vault_dir / "latest_state.json").write_bytes((json.dumps(latest, sort_keys=True) + "\n").encode("utf-8"))


class TestSyntheticAndUnitInvariants(unittest.TestCase):
    """Black-box unit and synthetic-vault tests for all V4.4 R2 invariants."""

    def test_accounting_and_zero_drift_synthetic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vdir = Path(tmp) / "vault"
            _build_synthetic_vault(vdir)
            ds = load_vault_dataset(vdir)
            snaps = ds["latest_state"]["snapshots"]
            self.assertEqual(len(snaps), 64)
            for s in snaps:
                vl = (s.get("cycle_flush") or {}).get("vault_locked_e8", 0)
                self.assertEqual(s["wallet_e8"] + vl + s["manual_reserve_e8"] + s["unrealized_pnl_e8"], s["equity_mtm_e8"])
            dr = run_mod_a(ds)["drift_and_accounting"]
            self.assertTrue(dr["pass"])
            self.assertEqual((dr["portfolios_accounting_exact"], dr["global_max_abs_drift_e8"], dr["trades_drift_nonzero"], dr["regime_1m_drift_nonzero"]), (64, 0, 0, 0))

    def test_bug01_tid02_and_collision_injection_synthetic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vdir = Path(tmp) / "vault"
            _build_synthetic_vault(vdir)
            ds = load_vault_dataset(vdir)
            ma = run_mod_a(ds)
            self.assertTrue(ma["bug01"]["pass"])
            self.assertTrue(ma["tid02"]["pass"])
            for k in ("flight_blackbox_60s", "open_snap_15m", "liquidation", "markout_update", "post_tp_first_hit_60s"):
                self.assertEqual(ma["bug01"][k]["false_collisions"], 0)
                self.assertEqual(ma["bug01"][k]["join_rate_pct"], 100.0)
            for k in ("prune_action", "funding_settlement"):
                self.assertEqual(ma["tid02"][k]["false_collisions"], 0)
                self.assertEqual(ma["tid02"][k]["join_rate_pct"], 100.0)
            # Negative test: corrupt symbol on flight_blackbox_60s and prune_action -> must detect false collision.
            bad = copy.deepcopy(ds)
            bad["events_by_type"]["flight_blackbox_60s"][0]["symbol"] = "ETHUSDT"
            bad["events_by_type"]["prune_action"][0]["symbol"] = "SOLUSDT"
            ma_bad = run_mod_a(bad)
            self.assertFalse(ma_bad["bug01"]["pass"])
            self.assertGreater(ma_bad["bug01"]["flight_blackbox_60s"]["false_collisions"], 0)
            self.assertFalse(ma_bad["tid02"]["pass"])
            self.assertGreater(ma_bad["tid02"]["prune_action"]["false_collisions"], 0)

    def test_rc01_and_rc02_invariants_synthetic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vdir = Path(tmp) / "vault"
            _build_synthetic_vault(vdir)
            ds = load_vault_dataset(vdir)
            ma, mb = run_mod_a(ds), run_mod_b(ds)
            self.assertTrue(ma["rc01"]["pass"])
            self.assertTrue(ma["rc02"]["pass"])
            self.assertEqual(ma["rc02"]["latest_ref_arms_zero_clean"], 12)
            self.assertEqual(mb["flush_decomposition"]["global"]["rc01_ticket_usd"]["rc01_identity_max_abs_err_e8"], 0)

    def test_friction_monotonicity_and_l5_sensitivity(self) -> None:
        for sp, not_u, l5_u, oc in ((2.0, 50.0, 50000.0, 1), (3.5, 650.0, 400.0, 4), (5.0, 1000.0, 0.0, 8)):
            e0, e1, e2 = compute_leg_friction_bps(sp, not_u, l5_u, oc)
            self.assertEqual(e0, 0.0)
            self.assertLessEqual(e0, e1)
            self.assertLessEqual(e1, e2)
            self.assertTrue(all(math.isfinite(x) for x in (e0, e1, e2)))
        # Strictly increasing cost as notional/L5 increases (normal -> thin -> zero L5).
        _, e1_lo, e2_lo = compute_leg_friction_bps(2.0, 100.0, 50000.0, 2)
        _, e1_hi, e2_hi = compute_leg_friction_bps(2.0, 100.0, 50.0, 2)
        _, e1_z, e2_z = compute_leg_friction_bps(2.0, 100.0, 0.0, 2)
        self.assertLess(e1_lo, e1_hi)
        self.assertLess(e2_lo, e2_hi)
        self.assertGreater(e1_z, 0.0)
        self.assertGreater(e2_z, e1_z)
        # Strictly increasing E2 as open_cnt grows from 1 to 8.
        e2_seq = [compute_leg_friction_bps(2.0, 500.0, 5000.0, oc)[2] for oc in range(1, 9)]
        self.assertEqual(e2_seq, sorted(e2_seq))
        self.assertLess(e2_seq[0], e2_seq[-1])

    def test_newey_west_hac_and_block_bootstrap(self) -> None:
        self.assertEqual(newey_west_tstat([])["t_nw"], 0.0)
        self.assertEqual(newey_west_tstat([3.0])["t_nw"], 0.0)
        self.assertEqual(newey_west_tstat([2.5] * 40)["t_nw"], 0.0)
        # Exact analytical NW HAC verification on 8-point series (L = floor(4*(8/100)^(2/9)) = 2).
        toy = [1.0, 2.0, 3.0, 2.0, 1.0, 2.0, 3.0, 2.0]
        nw_toy = newey_west_tstat(toy)
        e = [x - 2.0 for x in toy]
        g0 = sum(v * v for v in e) / 8.0
        g1 = sum(e[t] * e[t - 1] for t in range(1, 8)) / 8.0
        g2 = sum(e[t] * e[t - 2] for t in range(2, 8)) / 8.0
        lrv_exp = g0 + 2.0 * (2.0 / 3.0) * g1 + 2.0 * (1.0 / 3.0) * g2
        self.assertEqual(int(nw_toy["lag"]), 2)
        self.assertAlmostEqual(nw_toy["s_hac"], math.sqrt(lrv_exp), places=12)
        self.assertAlmostEqual(nw_toy["t_nw"], 2.0 / math.sqrt(lrv_exp / 8.0), places=12)
        # Positive AR(1) autocorrelation: se_hac must exceed se_iid substantially.
        rng = random.Random(2026)
        ar = [0.0]
        for _ in range(999):
            ar.append(0.7 * ar[-1] + rng.gauss(0.15, 1.0))
        nw_ar = newey_west_tstat(ar)
        mu = sum(ar) / len(ar)
        se_iid = math.sqrt(sum((x - mu) ** 2 for x in ar) / (len(ar) ** 2))
        self.assertGreater(nw_ar["se_hac"], se_iid * 1.5)
        ci1 = block_bootstrap_ci(ar, block_len=30, n_boot=500, seed=4402026)
        ci2 = block_bootstrap_ci(ar, block_len=30, n_boot=500, seed=4402026)
        self.assertEqual(ci1, ci2)
        self.assertLess(ci1[0], sum(ar))
        self.assertGreater(ci1[1], sum(ar))

    def test_stream_jsonl_forensic_truncated_tail_and_mid_corrupt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p_tail = Path(tmp) / "tail.jsonl"
            p_tail.write_bytes(b'{"k": 1}\n{"k": 2}\n{"k": ')
            st_tail: dict[str, int] = {}
            rows_tail = [r for r, _ in stream_jsonl_forensic(p_tail, st_tail)]
            self.assertEqual(rows_tail, [{"k": 1}, {"k": 2}])
            self.assertEqual((st_tail["rows"], st_tail["trunc_tail"], st_tail["mid_bad"]), (2, 1, 0))
            p_mid = Path(tmp) / "mid.jsonl"
            p_mid.write_bytes(b'{"k": 1}\n{corrupt\n{"k": 3}\n')
            st_mid: dict[str, int] = {}
            rows_mid = [r for r, _ in stream_jsonl_forensic(p_mid, st_mid)]
            self.assertEqual(rows_mid, [{"k": 1}, {"k": 3}])
            self.assertEqual((st_mid["rows"], st_mid["trunc_tail"], st_mid["mid_bad"]), (2, 0, 1))

    def test_sanitize_json_rejects_nan_and_inf(self) -> None:
        for bad in (float("nan"), float("inf"), float("-inf"), {"nested": [1.0, float("nan")]}):
            with self.assertRaises(ValueError):
                sanitize_json(bad)
        self.assertEqual(sanitize_json({"a": (1, 2.5, True, None)}), {"a": [1, 2.5, True, None]})

    def test_pipeline_two_pass_sha256_determinism_synthetic(self) -> None:
        tmp_path: Path
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            vdir = tmp_path / "vault"
            _build_synthetic_vault(vdir)
            o1, o2 = tmp_path / "run1.json", tmp_path / "run2.json"
            p1, sha1 = run_lab_pipeline(vdir, o1)
            p2, sha2 = run_lab_pipeline(vdir, o2)
            self.assertEqual(len(sha1), 64)
            self.assertEqual(sha1, sha2)
            self.assertEqual(o1.read_bytes(), o2.read_bytes())
            self.assertEqual(p1["meta"]["global_max_abs_drift_e8"], 0)
            self.assertEqual(p2["mod_d_counterfactual_l5"]["l5_friction"]["monotonicity_audit"]["violations_count"], 0)
        self.assertFalse(tmp_path.exists())


@unittest.skipUnless(REAL_VAULT_DIR.is_dir(), "19.35h V4.3.1 live vault snapshot not present")
class TestRealSnapshot19hAudit(unittest.TestCase):
    """Black-box regression tests cached over the real 19.35h V4.3.1 live snapshot."""

    ds: dict[str, Any]
    mod_a: dict[str, Any]
    mod_b: dict[str, Any]
    mod_d: dict[str, Any]
    mod_e: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.ds = load_vault_dataset(REAL_VAULT_DIR)
        cls.mod_a = run_mod_a(cls.ds)
        cls.mod_b = run_mod_b(cls.ds)
        cls.mod_d = run_mod_d(cls.ds)
        cls.mod_e = run_mod_e(cls.ds)

    def test_real_64_portfolios_exact_accounting_and_zero_drift(self) -> None:
        snaps = self.ds["latest_state"]["snapshots"]
        self.assertEqual(len(snaps), 64)
        for s in snaps:
            vl = (s.get("cycle_flush") or {}).get("vault_locked_e8", 0)
            self.assertEqual(s["wallet_e8"] + vl + s["manual_reserve_e8"] + s["unrealized_pnl_e8"], s["equity_mtm_e8"])
        dr = self.mod_a["drift_and_accounting"]
        self.assertTrue(dr["pass"])
        self.assertEqual((dr["global_max_abs_drift_e8"], dr["trades_drift_nonzero"], dr["regime_1m_drift_nonzero"], dr["portfolios_accounting_exact"]), (0, 0, 0, 64))

    def test_real_bug01_tid02_rc01_rc02_certification(self) -> None:
        self.assertTrue(all(self.mod_a[k]["pass"] for k in ("bug01", "tid02", "rc01", "rc02")) and self.mod_a["overall_pass"])
        self.assertEqual(self.mod_a["rc02"]["latest_ref_arms_zero_clean"], 12)
        gb = self.mod_b["flush_decomposition"]["global"]
        self.assertEqual((gb["rc01_ticket_usd"]["rc01_identity_max_abs_err_e8"], gb["flushed_vl_vs_latest_vl_diff_e8"]), (0, 0))

    def test_real_mod_d_friction_monotonicity_e0_e1_e2(self) -> None:
        l5 = self.mod_d["l5_friction"]
        self.assertTrue(l5["monotonicity_audit"]["all_monotonic"])
        self.assertEqual(l5["monotonicity_audit"]["violations_count"], 0)
        for tiers_map in l5["arms_friction_eval"].values():
            for row in tiers_map.values():
                self.assertGreaterEqual(row["emtm_minus_w0_e0_usd"], row["emtm_minus_w0_e1_usd"])
                self.assertGreaterEqual(row["emtm_minus_w0_e1_usd"], row["emtm_minus_w0_e2_usd"])
                self.assertGreaterEqual(row["vl_e0_usd"], row["vl_e1_usd"])
                self.assertGreaterEqual(row["vl_e1_usd"], row["vl_e2_usd"])

    def test_real_mod_e_determinism_and_epistemic_verdict(self) -> None:
        mod_e_2 = run_mod_e(self.ds)
        h1 = hashlib.sha256(json.dumps(sanitize_json(self.mod_e), sort_keys=True, allow_nan=False).encode("utf-8")).hexdigest()
        h2 = hashlib.sha256(json.dumps(sanitize_json(mod_e_2), sort_keys=True, allow_nan=False).encode("utf-8")).hexdigest()
        self.assertEqual(h1, h2)
        ev = self.mod_e["epistemic_verdict"]
        self.assertEqual(ev["stage"], "STAGE1_EXPLORATORY_19H")
        self.assertTrue(ev["promotion_forbidden_lt_168h"])
        self.assertFalse(ev["any_pair_passes_t_crit_full"])
        self.assertFalse(ev["any_pair_passes_t_crit_ex_liq"])


if __name__ == "__main__":
    unittest.main()
