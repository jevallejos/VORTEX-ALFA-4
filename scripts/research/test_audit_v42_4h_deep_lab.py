"""Deterministic black-box unit and red-team tests for VORTEX-ALFA-4.2 Deep Lab."""

from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from typing import Any

sys.dont_write_bytecode = True

_SCRIPT_DIR = Path(__file__).resolve().parent
_CLI_PATH = _SCRIPT_DIR / "audit_v42_4h_deep_lab.py"
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from lab_v42_4h import loader, mod_a24_liqs, mod_chassis_e8, mod_depth_slots

_NS_MIN = mod_a24_liqs.STORM_SHIELD_BUCKET_NS
_E8 = loader.E8_SCALE


def _build_24_symbols() -> tuple[str, ...]:
    syms = sorted({s for group in loader.UNIVERSES.values() for s in group} | {"BTCUSDT"})
    if len(syms) != mod_chassis_e8.EXPECTED_MARKET_SYMBOLS:
        raise AssertionError(f"Expected 24 symbols, got {len(syms)}")
    return tuple(syms)


_SYMBOLS_24 = _build_24_symbols()


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, separators=(",", ":")))
            fh.write("\n")


def _write_json(path: Path, obj: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=2)
        fh.write("\n")


def _mk_market_symbol_entry(
    symbol: str,
    mid_e8: int = 10_000 * _E8,
    high_mid_e8: int | None = None,
    low_mid_e8: int | None = None,
    close_mid_e8: int | None = None,
    min_l1_depth_e8: int = 500 * _E8,
    sigma_60s_bps: float = 12.0,
) -> dict[str, Any]:
    return {
        "symbol": symbol,
        "mid_e8": mid_e8,
        "open_mid_e8": mid_e8,
        "high_mid_e8": mid_e8 if high_mid_e8 is None else high_mid_e8,
        "low_mid_e8": mid_e8 if low_mid_e8 is None else low_mid_e8,
        "close_mid_e8": mid_e8 if close_mid_e8 is None else close_mid_e8,
        "min_l1_depth_e8": min_l1_depth_e8,
        "spread_bps": 2.0,
        "spread_max_1m_bps": 3.0,
        "spread_bin_bps": 2.0,
        "sigma_60s_bps": sigma_60s_bps,
        "ticks_1m": 100,
    }


def _create_clean_snapshot_fixture(
    root: Path,
    *,
    num_pulses: int = 2,
    l1_depths_usd: list[int] | None = None,
    clip_by_tier_e8: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Create a minimal, exact-reconciling 11-arm x 4-tier synthetic snapshot."""
    pulses: list[dict[str, Any]] = []
    for seq in range(1, num_pulses + 1):
        l1_usd = l1_depths_usd[(seq - 1) % len(l1_depths_usd)] if l1_depths_usd else 500
        pulses.append(
            {
                "pulse_seq": seq,
                "ts_ns": seq * _NS_MIN,
                "btc_u_bps": 0.5,
                "symbols": [
                    _mk_market_symbol_entry(sym, min_l1_depth_e8=l1_usd * _E8)
                    for sym in _SYMBOLS_24
                ],
            }
        )
    _write_jsonl(root / "market_1m.jsonl", pulses)

    last_seq = num_pulses
    last_ts = last_seq * _NS_MIN

    # Exact E8 sample trade on M1Ref / Tier100:
    # net_e8 = gross_e8 - fee_in_e8 - fee_out_e8 - funding_e8
    trade_gross = 1_500_000
    trade_fee_in = 100_000
    trade_fee_out = 100_000
    trade_funding = 50_000
    trade_net = trade_gross - trade_fee_in - trade_fee_out - trade_funding
    sample_trade = {
        "trade_id": 1,
        "arm": "M1Ref",
        "tier": "Tier100",
        "symbol": "DOGEUSDT",
        "side": "Long",
        "exit_reason": "TakeProfit",
        "signal_ts_ns": _NS_MIN,
        "first_fill_ts_ns": _NS_MIN + 1_000_000_000,
        "close_ts_ns": _NS_MIN + 50_000_000_000,
        "hold_ns": 49_000_000_000,
        "first_be_touch_ts_ns": _NS_MIN + 10_000_000_000,
        "reached_non_stub_ts_ns": _NS_MIN + 1_000_000_000,
        "last_fill_ts_ns": _NS_MIN + 1_000_000_000,
        "tp_placed_ts_ns": _NS_MIN + 2_000_000_000,
        "upnl_at_30m_bps": None,
        "fr_at_30m_bps": None,
        "is_stub_fill": False,
        "mfe_bps": 18.5,
        "mae_bps": -5.0,
        "gross_e8": trade_gross,
        "fee_in_e8": trade_fee_in,
        "fee_out_e8": trade_fee_out,
        "funding_e8": trade_funding,
        "net_e8": trade_net,
        "drift_e8": 0,
    }

    open_positions = [
        {
            "arm": "M1Ref",
            "tier": "Tier100",
            "symbol": "EDENUSDT",
            "side": "Short",
            "entry_ts_ns": _NS_MIN + 5_000_000_000,
            "qty_e8": 10 * _E8,
            "entry_px_e8": 1 * _E8,
            "mark_px_e8": 1 * _E8,
            "upnl_e8": -250_000,
            "is_baby": False,
        },
        {
            "arm": "M3Ref",
            "tier": "Tier200",
            "symbol": "ADAUSDT",
            "side": "Long",
            "entry_ts_ns": _NS_MIN + 5_000_000_000,
            "qty_e8": 20 * _E8,
            "entry_px_e8": 1 * _E8,
            "mark_px_e8": 1 * _E8,
            "upnl_e8": 400_000,
            "is_baby": True,
        },
    ]

    snapshots: list[dict[str, Any]] = []
    for arm in loader.ARMS_ORDER:
        arm_dir = root / loader.ARM_VAULT_DIRS[arm]
        arm_trades = [sample_trade] if arm == "M1Ref" else []
        arm_events = (
            [
                {
                    "event_type": "queue_abort",
                    "reason": "spread_spike",
                    "cancelled_orders": 2,
                    "ts_ns": _NS_MIN + 30_000_000_000,
                }
            ]
            if arm == "M1Ref"
            else []
        )
        arm_open_last = [
            {
                "tier": p["tier"],
                "symbol": p["symbol"],
                "side": p["side"],
                "upnl_e8": p["upnl_e8"],
                "is_baby": p["is_baby"],
            }
            for p in open_positions
            if p["arm"] == arm
        ]

        regime_rows: list[dict[str, Any]] = []
        for seq in range(1, num_pulses + 1):
            tiers_row: list[dict[str, Any]] = []
            for tier in loader.TIERS_ORDER:
                cap = loader.TIER_CAPITAL_E8[tier]
                clip_e8 = (
                    clip_by_tier_e8[tier]
                    if clip_by_tier_e8 and tier in clip_by_tier_e8
                    else cap
                )
                if seq < last_seq:
                    r_net, u_pnl, t_cnt = 0, 0, 0
                else:
                    r_net = trade_net if (arm == "M1Ref" and tier == "Tier100") else 0
                    u_pnl = sum(
                        p["upnl_e8"] for p in arm_open_last if p["tier"] == tier
                    )
                    t_cnt = 1 if (arm == "M1Ref" and tier == "Tier100") else 0
                wal = cap + r_net
                eq = wal + u_pnl
                tiers_row.append(
                    {
                        "tier": tier,
                        "wallet_e8": wal,
                        "equity_mtm_e8": eq,
                        "upnl_e8": u_pnl,
                        "trades_closed": t_cnt,
                        "max_abs_drift_e8": 0,
                        "effective_clip_e8": clip_e8,
                        "vol_cap_vetoes": 0,
                        "storm_shield_vetoes": 0,
                    }
                )
            regime_rows.append(
                {"pulse_seq": seq, "ts_ns": seq * _NS_MIN, "tiers": tiers_row}
            )

        for tier in loader.TIERS_ORDER:
            cap = loader.TIER_CAPITAL_E8[tier]
            r_net = trade_net if (arm == "M1Ref" and tier == "Tier100") else 0
            u_pnl = sum(p["upnl_e8"] for p in arm_open_last if p["tier"] == tier)
            wal = cap + r_net
            eq = wal + u_pnl
            fees = (
                (trade_fee_in + trade_fee_out)
                if (arm == "M1Ref" and tier == "Tier100")
                else 0
            )
            funding = trade_funding if (arm == "M1Ref" and tier == "Tier100") else 0
            t_cnt = 1 if (arm == "M1Ref" and tier == "Tier100") else 0
            slots = sum(1 for p in arm_open_last if p["tier"] == tier)
            snapshots.append(
                {
                    "arm": arm,
                    "tier": tier,
                    "wallet_e8": wal,
                    "equity_mtm_e8": eq,
                    "unrealized_pnl_e8": u_pnl,
                    "realized_net_e8": r_net,
                    "fees_e8": fees,
                    "funding_e8": funding,
                    "max_abs_drift_e8": 0,
                    "trades_closed": t_cnt,
                    "active_slots": slots,
                    "veto_breakdown": {
                        "storm_shield": 0,
                        "vol_cap": 0,
                        "slot_cap": 0,
                    },
                }
            )

        _write_jsonl(arm_dir / "regime_1m.jsonl", regime_rows)
        _write_jsonl(
            arm_dir / "open_snap_15m.jsonl",
            [{"pulse_seq": last_seq, "ts_ns": last_ts, "positions": arm_open_last}],
        )
        _write_jsonl(arm_dir / "trades.jsonl", arm_trades)
        _write_jsonl(arm_dir / "events.jsonl", arm_events)

    latest_state = {
        "run_id": "synthetic_test_run",
        "pulse_seq": last_seq,
        "ts_ns": last_ts,
        "global_max_abs_drift_e8": 0,
        "snapshots": snapshots,
        "open_positions": open_positions,
    }
    _write_json(root / "latest_state.json", latest_state)
    return latest_state


class TestStormShieldReplica(unittest.TestCase):
    """Black-box unit tests for A2.4 StormShieldReplica hysteresis and boundaries."""

    def test_warmup_n4_119_never_activates(self) -> None:
        ss = mod_a24_liqs.StormShieldReplica()
        for m in range(119):
            ss.observe_tick("EDENUSDT", m * _NS_MIN, 90.0, pulse_seq=m + 1)
        ss.flush_closed_before(120 * _NS_MIN, pulse_seq=120)
        snap = ss.state_snapshot("EDENUSDT")
        self.assertEqual(snap["n4"], 119)
        self.assertFalse(ss.is_active("EDENUSDT"))
        self.assertFalse(snap["crossed_72"])
        self.assertIsNone(snap["max_med_4h"])
        self.assertAlmostEqual(snap["max_med_4h_all"], 90.0, places=5)

    def test_activation_threshold_71_995_vs_72_00(self) -> None:
        ss = mod_a24_liqs.StormShieldReplica()
        for m in range(120):
            val = 71.99 if m < 60 else 72.00
            ss.observe_tick("EDENUSDT", m * _NS_MIN, val, pulse_seq=m + 1)
        ss.flush_closed_before(120 * _NS_MIN, pulse_seq=120)
        snap_pre = ss.state_snapshot("EDENUSDT")
        self.assertEqual(snap_pre["n4"], 120)
        self.assertLess(snap_pre["med_4h"], 72.0)
        self.assertFalse(ss.is_active("EDENUSDT"))
        self.assertFalse(snap_pre["crossed_72"])

        # Uniform 71.99 across 120 buckets also remains inactive.
        ss_low = mod_a24_liqs.StormShieldReplica()
        for m in range(120):
            ss_low.observe_tick("EDENUSDT", m * _NS_MIN, 71.99, pulse_seq=m + 1)
        ss_low.flush_closed_before(120 * _NS_MIN)
        self.assertFalse(ss_low.is_active("EDENUSDT"))

        # Bucket 120 with 72.00 shifts median of 121 items to exact 72.00 upon close.
        ss.observe_tick("EDENUSDT", 120 * _NS_MIN, 72.00, pulse_seq=121)
        self.assertFalse(ss.is_active("EDENUSDT"))
        ss.flush_closed_before(121 * _NS_MIN, pulse_seq=121)
        snap_post = ss.state_snapshot("EDENUSDT")
        self.assertEqual(snap_post["n4"], 121)
        self.assertEqual(snap_post["med_4h"], 72.0)
        self.assertTrue(ss.is_active("EDENUSDT"))
        self.assertTrue(snap_post["crossed_72"])
        self.assertEqual(snap_post["first_cross_pulse_seq"], 121)

    def test_release_hysteresis_40_005_vs_40_00(self) -> None:
        ss = mod_a24_liqs.StormShieldReplica()
        for m in range(120):
            ss.observe_tick("EDENUSDT", m * _NS_MIN, 75.0, pulse_seq=m + 1)
        ss.flush_closed_before(120 * _NS_MIN, pulse_seq=120)
        self.assertTrue(ss.is_active("EDENUSDT"))

        # Feed 120 closed buckets: 60 x 40.01 + 60 x 40.00 -> med_2h == 40.005 > 40.00.
        for m in range(120, 240):
            val = 40.01 if m < 180 else 40.00
            ss.observe_tick("EDENUSDT", m * _NS_MIN, val, pulse_seq=m + 1)
        ss.flush_closed_before(240 * _NS_MIN, pulse_seq=240)
        snap_hold = ss.state_snapshot("EDENUSDT")
        self.assertGreater(snap_hold["med_2h"], 40.0)
        self.assertTrue(ss.is_active("EDENUSDT"))
        self.assertIsNone(snap_hold["active_windows"][0][1])

        # Bucket 240 drops oldest 40.01 from 2h window -> med_2h == 40.00 <= 40.00 -> release.
        ss.observe_tick("EDENUSDT", 240 * _NS_MIN, 40.00, pulse_seq=241)
        self.assertTrue(ss.is_active("EDENUSDT"))
        ss.flush_closed_before(241 * _NS_MIN, pulse_seq=241)
        snap_rel = ss.state_snapshot("EDENUSDT")
        self.assertLessEqual(snap_rel["med_2h"], 40.0)
        self.assertFalse(ss.is_active("EDENUSDT"))
        self.assertIsNotNone(snap_rel["active_windows"][0][1])

    def test_zero_lookahead_open_bucket_and_flush(self) -> None:
        ss = mod_a24_liqs.StormShieldReplica()
        for m in range(119):
            ss.observe_tick("SYM_A", m * _NS_MIN, 80.0, pulse_seq=m + 1)
            ss.observe_tick("SYM_B", m * _NS_MIN, 80.0, pulse_seq=m + 1)

        # Minute 119 open bucket: neither symbol has reached n4=120 yet.
        ss.observe_tick("SYM_A", 119 * _NS_MIN + 1_000, 72.0, pulse_seq=120)
        ss.observe_tick("SYM_B", 119 * _NS_MIN + 2_000, 72.0, pulse_seq=120)
        self.assertEqual(ss.state_snapshot("SYM_A")["n4"], 119)
        self.assertFalse(ss.is_active("SYM_A"))

        # Flushing within the same open minute bucket does nothing.
        ss.flush_symbol_before("SYM_A", 119 * _NS_MIN + 59_000_000_000)
        self.assertEqual(ss.state_snapshot("SYM_A")["n4"], 119)
        self.assertFalse(ss.is_active("SYM_A"))

        # Flushing only SYM_A at minute 120 leaves SYM_B open.
        ss.flush_symbol_before("SYM_A", 120 * _NS_MIN, pulse_seq=120)
        self.assertEqual(ss.state_snapshot("SYM_A")["n4"], 120)
        self.assertTrue(ss.is_active("SYM_A"))
        self.assertEqual(ss.state_snapshot("SYM_B")["n4"], 119)
        self.assertFalse(ss.is_active("SYM_B"))

        # Observing minute 120 on SYM_B commits 119 and holds 120 open;
        # flush_closed_before(120 * _NS_MIN) does not commit bucket 120.
        ss.observe_tick("SYM_B", 120 * _NS_MIN, 10.0, pulse_seq=121)
        self.assertEqual(ss.state_snapshot("SYM_B")["n4"], 120)
        self.assertTrue(ss.is_active("SYM_B"))
        ss.flush_closed_before(120 * _NS_MIN)
        self.assertEqual(ss.state_snapshot("SYM_B")["n4"], 120)

    def test_rejects_nonfinite_negative_and_out_of_order(self) -> None:
        ss = mod_a24_liqs.StormShieldReplica()
        ss.observe_tick("SYM", 5 * _NS_MIN, 55.0, pulse_seq=1)
        # Non-finite and negative sigmas in the same bucket must not overwrite 55.0 or max_sig.
        for bad_sigma in (math.nan, math.inf, -math.inf, -0.001):
            ss.observe_tick("SYM", 5 * _NS_MIN + 10_000, bad_sigma, pulse_seq=1)
        # Float32 overflow (1e39 -> +inf in f32) must not enter cur_sig/ring either.
        ss.observe_tick("SYM", 5 * _NS_MIN + 20_000, 1e39, pulse_seq=1)
        # Negative ts_ns and out-of-order past bucket must be ignored.
        ss.observe_tick("SYM", -1, 99.0, pulse_seq=1)
        ss.observe_tick("SYM", 4 * _NS_MIN, 99.0, pulse_seq=1)
        # Close bucket 5: only the single valid 55.0 sample is pushed.
        ss.flush_closed_before(6 * _NS_MIN, pulse_seq=2)
        snap = ss.state_snapshot("SYM")
        self.assertEqual(snap["n4"], 1)
        self.assertEqual(snap["med_4h"], 55.0)

        # Bucket 6 containing ONLY invalid values pushes nothing on close; max_sig excludes nan/inf/neg.
        ss2 = mod_a24_liqs.StormShieldReplica()
        ss2.observe_tick("SYM", 5 * _NS_MIN, 55.0, pulse_seq=1)
        for idx, bad_sigma in enumerate((math.nan, math.inf, -math.inf, -5.0)):
            ss2.observe_tick("SYM", 5 * _NS_MIN + 100 + idx, bad_sigma, pulse_seq=1)
        ss2.flush_closed_before(6 * _NS_MIN, pulse_seq=2)
        self.assertEqual(ss2.state_snapshot("SYM")["max_sigma_60s_bps"], 55.0)
        for idx, bad_sigma in enumerate((math.nan, math.inf, -math.inf, -5.0, 1e39)):
            ss2.observe_tick("SYM", 6 * _NS_MIN + idx, bad_sigma, pulse_seq=3)
        ss2.flush_closed_before(7 * _NS_MIN, pulse_seq=4)
        self.assertEqual(ss2.state_snapshot("SYM")["n4"], 1)

    def test_max_symbols_24_cap(self) -> None:
        self.assertEqual(mod_a24_liqs.STORM_SHIELD_MAX_SYMBOLS, 24)
        ss = mod_a24_liqs.StormShieldReplica()
        for m in range(125):
            ts = m * _NS_MIN
            for i in range(24):
                ss.observe_tick(f"SYM_{i:02d}", ts, 85.0 if i == 0 else 10.0, pulse_seq=m + 1)
            ss.observe_tick("SYM_24_OVERFLOW", ts, 95.0, pulse_seq=m + 1)
        ss.flush_closed_before(125 * _NS_MIN, pulse_seq=126)

        self.assertTrue(ss.is_active("SYM_00"))
        self.assertEqual(ss.state_snapshot("SYM_23")["n4"], 125)
        overflow = ss.state_snapshot("SYM_24_OVERFLOW")
        self.assertEqual(overflow["n4"], 0)
        self.assertFalse(ss.is_active("SYM_24_OVERFLOW"))
        self.assertEqual(overflow["last_minute_bucket"], mod_a24_liqs.I64_MIN)


class TestA24Verdict(unittest.TestCase):
    """Black-box tests for deterministic evaluate_a24_verdict outcomes."""

    def test_verdict_wiring_bug_cases(self) -> None:
        v_bad_wire = mod_a24_liqs.evaluate_a24_verdict(
            {"EDENUSDT": {"crossed_72": False, "max_med_4h_all": 20.0}},
            [],
            0,
            {"wiring_ok": False, "error": "missing gate"},
        )
        self.assertEqual(v_bad_wire["verdict"], "A24_WIRING_BUG")

        for arm in ("M1FortressV3", "M4FortressV3"):
            v_zero_veto = mod_a24_liqs.evaluate_a24_verdict(
                {"EDENUSDT": {"crossed_72": True}},
                [{"arm": arm, "symbol": "EDENUSDT", "while_active": True}],
                0,
                {"wiring_ok": True},
            )
            self.assertEqual(v_zero_veto["verdict"], "A24_WIRING_BUG")

    def test_verdict_design_expected_cases(self) -> None:
        v_warmup = mod_a24_liqs.evaluate_a24_verdict(
            {"EDENUSDT": {"crossed_72": False, "max_med_4h_all": 75.0, "max_med_4h": 56.3}},
            [{"arm": "M1FortressV3", "symbol": "EDENUSDT", "while_active": True}],
            0,
            {"wiring_ok": True},
        )
        self.assertEqual(v_warmup["verdict"], "A24_DESIGN_EXPECTED")

        v_vetoed = mod_a24_liqs.evaluate_a24_verdict(
            {"EDENUSDT": {"crossed_72": True}},
            [{"arm": "M4FortressV3", "symbol": "EDENUSDT", "while_active": True}],
            3,
            {"wiring_ok": True},
        )
        self.assertEqual(v_vetoed["verdict"], "A24_DESIGN_EXPECTED")

        v_non_fortress = mod_a24_liqs.evaluate_a24_verdict(
            {"EDENUSDT": {"crossed_72": True}},
            [
                {"arm": "M1CycleV1", "symbol": "EDENUSDT", "while_active": True},
                {"arm": "M1FortressV3", "symbol": "EDENUSDT", "while_active": False},
            ],
            0,
            {"wiring_ok": True},
        )
        self.assertEqual(v_non_fortress["verdict"], "A24_DESIGN_EXPECTED")


class TestLoaderSafetyAndQuantiles(unittest.TestCase):
    """Black-box tests for iter_jsonl_safe and quantile_sorted."""

    def test_iter_jsonl_safe_truncation_and_blank_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "tail.jsonl"
            p.write_text(
                '\n{"seq": 1}\n  \n{"seq": 2}\n{"seq": 3, "trunc": ',
                encoding="utf-8",
                newline="\n",
            )
            stats: dict[str, int] = {}
            rows = list(loader.iter_jsonl_safe(p, stats=stats))
            self.assertEqual(rows, [{"seq": 1}, {"seq": 2}])
            self.assertEqual(stats["lines_ok"], 2)
            self.assertEqual(stats["truncated_tail_lines"], 1)
            self.assertEqual(stats["mid_corrupt_lines"], 0)

            p_empty = Path(tmp) / "empty.jsonl"
            p_empty.write_text("\n   \n", encoding="utf-8", newline="\n")
            st_empty: dict[str, int] = {}
            self.assertEqual(list(loader.iter_jsonl_safe(p_empty, stats=st_empty)), [])
            self.assertEqual(st_empty, {"lines_ok": 0, "truncated_tail_lines": 0, "mid_corrupt_lines": 0})

    def test_iter_jsonl_safe_mid_corruption_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p_bad = Path(tmp) / "mid_bad.jsonl"
            p_bad.write_text('{"a": 1}\n{corrupt\n{"b": 2}\n', encoding="utf-8", newline="\n")
            st_bad: dict[str, int] = {}
            with self.assertRaises(ValueError):
                list(loader.iter_jsonl_safe(p_bad, stats=st_bad))
            self.assertEqual(st_bad["lines_ok"], 1)
            self.assertEqual(st_bad["mid_corrupt_lines"], 1)

            p_nondict = Path(tmp) / "mid_list.jsonl"
            p_nondict.write_text('{"a": 1}\n[1, 2, 3]\n{"b": 2}\n', encoding="utf-8", newline="\n")
            st_nd: dict[str, int] = {}
            with self.assertRaises(ValueError):
                list(loader.iter_jsonl_safe(p_nondict, stats=st_nd))
            self.assertEqual(st_nd["mid_corrupt_lines"], 1)

    def test_quantile_sorted_exact_r7_and_bounds(self) -> None:
        self.assertIsNone(loader.quantile_sorted([], 0.5))
        self.assertEqual(loader.quantile_sorted([42.0], 0.1), 42.0)
        self.assertAlmostEqual(loader.quantile_sorted([10.0, 20.0, 30.0], 0.25) or 0.0, 15.0, places=12)
        vals = [100.0, 200.0, 300.0, 400.0, 500.0]
        self.assertAlmostEqual(loader.quantile_sorted(vals, 0.10) or 0.0, 140.0, places=12)
        self.assertAlmostEqual(loader.quantile_sorted(vals, 0.50) or 0.0, 300.0, places=12)
        self.assertAlmostEqual(loader.quantile_sorted(vals, 0.90) or 0.0, 460.0, places=12)
        with self.assertRaises(ValueError):
            loader.quantile_sorted(vals, -0.01)
        with self.assertRaises(ValueError):
            loader.quantile_sorted(vals, 1.01)


class TestChassisE8AndInvariants(unittest.TestCase):
    """Exact integer E8 reconciliation, open_snap_15m, and Phase 3A invariant tests."""

    def test_chassis_e8_clean_11_arm_4_tier_fixture_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _create_clean_snapshot_fixture(root)
            res = mod_chassis_e8.run(root)

            self.assertTrue(res["passed"], msg=f"Unexpected failures: {res['failures']}")
            self.assertEqual(res["status"], "PASS")
            rec = res["e8_reconciliation"]
            self.assertTrue(rec["passed"])
            self.assertEqual(rec["portfolios_checked"], 44)
            self.assertEqual(rec["computed_max_abs_drift_e8"], 0)
            self.assertEqual(rec["reported_global_max_abs_drift_e8"], 0)

            osr = res["open_snap_reconciliation"]
            self.assertTrue(osr["passed"])
            self.assertEqual(osr["max_abs_upnl_diff_e8"], 0)
            self.assertEqual(osr["mismatch_count"], 0)
            self.assertEqual(osr["is_baby_count"], 1)

            p3a = res["phase3a_invariants"]
            self.assertTrue(p3a["regime_symbols_absent"]["passed"])
            self.assertTrue(p3a["post_close_update"]["passed"])
            self.assertTrue(p3a["echo_zero"]["passed"])
            self.assertEqual(p3a["echo_zero"]["queue_abort_total"], 1)
            self.assertTrue(p3a["market_mid_e8_coverage"]["passed"])
            self.assertEqual(p3a["market_mid_e8_coverage"]["coverage_pct"], 100.0)
            self.assertTrue(p3a["pulse_seq_continuity"]["passed"])

    def test_chassis_e8_drift_and_open_snap_mismatch_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "eq_drift"
            latest = _create_clean_snapshot_fixture(root)
            latest["snapshots"][0]["equity_mtm_e8"] += 1
            _write_json(root / "latest_state.json", latest)
            res_eq = mod_chassis_e8.run(root)
            self.assertFalse(res_eq["passed"])
            self.assertFalse(res_eq["e8_reconciliation"]["passed"])
            self.assertGreaterEqual(res_eq["e8_reconciliation"]["computed_max_abs_drift_e8"], 1)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "trade_drift"
            _create_clean_snapshot_fixture(root)
            t_path = root / loader.ARM_VAULT_DIRS["M1Ref"] / "trades.jsonl"
            trades = list(loader.iter_jsonl_safe(t_path))
            trades[0]["drift_e8"] = 1
            _write_jsonl(t_path, trades)
            res_tr = mod_chassis_e8.run(root)
            self.assertFalse(res_tr["passed"])
            self.assertFalse(res_tr["e8_reconciliation"]["passed"])
            self.assertGreaterEqual(res_tr["e8_reconciliation"]["computed_max_abs_drift_e8"], 1)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "open_snap_mismatch"
            _create_clean_snapshot_fixture(root)
            os_path = root / loader.ARM_VAULT_DIRS["M1Ref"] / "open_snap_15m.jsonl"
            snaps = list(loader.iter_jsonl_safe(os_path))
            snaps[0]["positions"][0]["upnl_e8"] += 1
            _write_jsonl(os_path, snaps)
            res_os = mod_chassis_e8.run(root)
            self.assertFalse(res_os["passed"])
            osr = res_os["open_snap_reconciliation"]
            self.assertFalse(osr["passed"])
            self.assertGreaterEqual(osr["max_abs_upnl_diff_e8"], 1)
            self.assertGreaterEqual(osr["mismatch_count"], 1)

    def test_chassis_phase3a_invariants_fail_on_violations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "reg_symbols"
            _create_clean_snapshot_fixture(root)
            r_path = root / loader.ARM_VAULT_DIRS["M1Ref"] / "regime_1m.jsonl"
            rows = list(loader.iter_jsonl_safe(r_path))
            rows[0]["symbols"] = []
            _write_jsonl(r_path, rows)
            res_sym = mod_chassis_e8.run(root)
            self.assertFalse(res_sym["passed"])
            self.assertFalse(res_sym["phase3a_invariants"]["regime_symbols_absent"]["passed"])
            self.assertEqual(res_sym["phase3a_invariants"]["regime_symbols_absent"]["occurrences"], 1)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "echo_zero"
            _create_clean_snapshot_fixture(root)
            e_path = root / loader.ARM_VAULT_DIRS["M1Ref"] / "events.jsonl"
            evs = list(loader.iter_jsonl_safe(e_path))
            evs.append({"event_type": "queue_abort", "reason": "stale", "cancelled_orders": 0, "ts_ns": 70_000_000_000})
            _write_jsonl(e_path, evs)
            res_ez = mod_chassis_e8.run(root)
            self.assertFalse(res_ez["passed"])
            self.assertFalse(res_ez["phase3a_invariants"]["echo_zero"]["passed"])
            self.assertEqual(res_ez["phase3a_invariants"]["echo_zero"]["echo_zero_count"], 1)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "post_close"
            _create_clean_snapshot_fixture(root)
            e_path = root / loader.ARM_VAULT_DIRS["M1Ref"] / "events.jsonl"
            evs = list(loader.iter_jsonl_safe(e_path))
            evs.append({"event_type": "post_close_update", "ts_ns": 70_000_000_000})
            _write_jsonl(e_path, evs)
            t_path = root / loader.ARM_VAULT_DIRS["M1Ref"] / "trades.jsonl"
            trades = list(loader.iter_jsonl_safe(t_path))
            trades[0]["last_fill_ts_ns"] = trades[0]["close_ts_ns"] + 1
            _write_jsonl(t_path, trades)
            res_pc = mod_chassis_e8.run(root)
            self.assertFalse(res_pc["passed"])
            pc = res_pc["phase3a_invariants"]["post_close_update"]
            self.assertFalse(pc["passed"])
            self.assertEqual(pc["post_close_events"], 1)
            self.assertEqual(pc["trade_violations"].get("last_fill_ts_ns_gt_close"), 1)


class TestDepthSlotsAndCounterfactuals(unittest.TestCase):
    """Black-box tests for L1 depth saturation and slot_veto_signal counterfactuals."""

    def test_compute_slot_veto_counterfactual_boundaries(self) -> None:
        bars_long = [
            loader.MarketBar(1, 1, 10000, 10000, 10150, 9890, 10050, 1000, 1.0, 1.0, 1.0, 10.0, 10)
        ]
        cf_long = mod_depth_slots.compute_slot_veto_counterfactual("Long", 10000, bars_long)
        self.assertEqual(cf_long["n_bars"], 1)
        self.assertAlmostEqual(cf_long["mfe_bps"], 150.0, places=12)
        self.assertAlmostEqual(cf_long["mae_bps"], -110.0, places=12)
        self.assertAlmostEqual(cf_long["close_ret_bps"], 50.0, places=12)
        self.assertTrue(cf_long["missed_mfe_ge14"])
        self.assertTrue(cf_long["dodged_mae_le_neg100"])
        self.assertTrue(cf_long["both_triggered"])

        # Exact Long thresholds: 14.0 / -100.0 trigger; 13.0 / -99.0 do not.
        bars_edge = [
            loader.MarketBar(1, 1, 10000, 10000, 10014, 9900, 10000, 1000, 1.0, 1.0, 1.0, 10.0, 10)
        ]
        cf_edge = mod_depth_slots.compute_slot_veto_counterfactual("Long", 10000, bars_edge)
        self.assertTrue(cf_edge["missed_mfe_ge14"])
        self.assertTrue(cf_edge["dodged_mae_le_neg100"])
        bars_miss = [
            loader.MarketBar(1, 1, 10000, 10000, 10013, 9901, 10000, 1000, 1.0, 1.0, 1.0, 10.0, 10)
        ]
        cf_miss = mod_depth_slots.compute_slot_veto_counterfactual("Long", 10000, bars_miss)
        self.assertFalse(cf_miss["missed_mfe_ge14"])
        self.assertFalse(cf_miss["dodged_mae_le_neg100"])

        bars_short = [
            loader.MarketBar(1, 1, 10000, 10000, 10120, 9995, 10080, 1000, 1.0, 1.0, 1.0, 10.0, 10)
        ]
        cf_short = mod_depth_slots.compute_slot_veto_counterfactual("Short", 10000, bars_short)
        self.assertAlmostEqual(cf_short["mfe_bps"], 5.0, places=12)
        self.assertAlmostEqual(cf_short["mae_bps"], -120.0, places=12)
        self.assertAlmostEqual(cf_short["close_ret_bps"], -80.0, places=12)
        self.assertFalse(cf_short["missed_mfe_ge14"])
        self.assertTrue(cf_short["dodged_mae_le_neg100"])
        self.assertFalse(cf_short["both_triggered"])

        bars_short_both = [
            loader.MarketBar(1, 1, 10000, 10000, 10100, 9986, 9990, 1000, 1.0, 1.0, 1.0, 10.0, 10)
        ]
        cf_sb = mod_depth_slots.compute_slot_veto_counterfactual("Short", 10000, bars_short_both)
        self.assertTrue(cf_sb["both_triggered"])

        cf_empty = mod_depth_slots.compute_slot_veto_counterfactual("Long", 10000, [])
        self.assertEqual(cf_empty["n_bars"], 0)
        self.assertIsNone(cf_empty["mfe_bps"])
        self.assertIsNone(cf_empty["mae_bps"])
        self.assertIsNone(cf_empty["close_ret_bps"])
        self.assertFalse(cf_empty["missed_mfe_ge14"])

        for kwargs in (
            {"side": "Buy", "entry_mid_e8": 10000},
            {"side": "Long", "entry_mid_e8": 0},
            {"side": "Short", "entry_mid_e8": -50},
            {"side": "Long", "entry_mid_e8": True},
            {"side": "Long", "entry_mid_e8": 100.5},
        ):
            with self.assertRaises(ValueError):
                mod_depth_slots.compute_slot_veto_counterfactual(
                    kwargs["side"], kwargs["entry_mid_e8"], bars_long
                )

    def test_mod_depth_slots_saturation_and_counterfactual_window(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 5 pulses with L1 depth [100, 200, 300, 400, 500] USD and Tier100 clip = 100 USD.
            latest = _create_clean_snapshot_fixture(
                root,
                num_pulses=5,
                l1_depths_usd=[100, 200, 300, 400, 500],
                clip_by_tier_e8={"Tier100": 100 * _E8},
            )
            # Override market_1m bars for ADAUSDT so pulse 1 spikes high (must be excluded by ts_ns+1)
            # and pulses 2..5 stay flat at +10 bps (<14 bps) so missed_mfe_ge14 must be False.
            m_path = root / "market_1m.jsonl"
            pulses = list(loader.iter_jsonl_safe(m_path))
            for idx, p in enumerate(pulses):
                for s in p["symbols"]:
                    if s["symbol"] == "ADAUSDT":
                        s["mid_e8"] = 10_000
                        s["open_mid_e8"] = 10_000
                        s["high_mid_e8"] = 10_500 if idx == 0 else 10_010
                        s["low_mid_e8"] = 9_500 if idx == 0 else 9_995
                        s["close_mid_e8"] = 10_005
            _write_jsonl(m_path, pulses)

            # Inject 1 slot_veto_signal at pulse 1 (ts_ns = 1 * _NS_MIN) in M3Ref.
            ev_path = root / loader.ARM_VAULT_DIRS["M3Ref"] / "events.jsonl"
            _write_jsonl(
                ev_path,
                [
                    {
                        "event_type": "slot_veto_signal",
                        "arm": "M3Ref",
                        "tier": "Tier100",
                        "symbol": "ADAUSDT",
                        "side": "Long",
                        "veto_kind": "slot_cap",
                        "ts_ns": 1 * _NS_MIN,
                        "mid_e8": 10_000,
                        "open_slots": 3,
                        "open_same_side": 2,
                        "score_3f": 1.25,
                        "sigma_60s_bps": 15.0,
                    }
                ],
            )
            for snap in latest["snapshots"]:
                if snap["arm"] == "M3Ref" and snap["tier"] == "Tier100":
                    snap["veto_breakdown"]["slot_cap"] = 1
            _write_json(root / "latest_state.json", latest)

            market = loader.load_market_1m(root)
            res = mod_depth_slots.run(root, market, latest)

            # Single symbol (5 bars [100..500]): p10=140.0, p50=300.0.
            ada = res["l1_saturation"]["m3_standard12_spotlight"]["by_symbol"]["ADAUSDT"]
            self.assertAlmostEqual(ada["p10_l1_usd"], 140.0, places=9)
            self.assertAlmostEqual(ada["p50_l1_usd"], 300.0, places=9)
            self.assertAlmostEqual(ada["W_cap_p10_25pct_usd"], 35.0, places=9)
            self.assertAlmostEqual(ada["W_cap_p50_25pct_usd"], 75.0, places=9)
            self.assertAlmostEqual(ada["W_cap_p10_100pct_usd"], 140.0, places=9)

            # Exact >100% and >25% L1 saturation: clip=100 vs [100,200,300,400,500] -> 0% and 60%.
            t100 = ada["tiers"]["Tier100"]
            self.assertAlmostEqual(t100["pct_sym_min_gt_100pct_l1"], 0.0, places=9)
            self.assertAlmostEqual(t100["pct_sym_min_gt_25pct_l1"], 60.0, places=9)

            # Pooled STANDARD_12 (60 bars = 12 symbols x 5 bars): p10=100.0, p50=300.0.
            std12 = res["l1_saturation"]["by_universe_tier"]["STANDARD_12"]
            self.assertEqual(std12["symbol_minutes"], 60)
            self.assertAlmostEqual(std12["p10_l1_usd"], 100.0, places=9)
            self.assertAlmostEqual(std12["p50_l1_usd"], 300.0, places=9)

            # Signal-minute bar (pulse 1) was excluded by ts_ns+1 window -> mfe=10 bps (<14), mae=-5 bps (>-100).
            cf5 = res["slot_veto_audit"]["counterfactual_by_horizon"]["5m"]
            self.assertEqual(cf5["total_events"], 1)
            self.assertEqual(cf5["evaluated_count"], 1)
            self.assertEqual(cf5["missed_mfe_ge14_count"], 0)
            self.assertEqual(cf5["dodged_mae_le_neg100_count"], 0)
            self.assertAlmostEqual(cf5["mfe_bps"]["p50"], 10.0, places=9)
            self.assertAlmostEqual(cf5["mae_bps"]["p50"], -5.0, places=9)


class TestCliSelfTest(unittest.TestCase):
    """End-to-end subprocess check for CLI --self-test."""

    def test_cli_self_test_exits_zero(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-B", str(_CLI_PATH), "--self-test"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            msg=f"CLI --self-test failed (rc={proc.returncode}): stderr={proc.stderr}",
        )
        self.assertIn("SELF-TEST PASS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
