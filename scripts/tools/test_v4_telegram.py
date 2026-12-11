#!/usr/bin/env python3
"""100% offline unit and contract suite for scripts/vortex_alfa4_telegram.py.

Verifies:
- CycleFlushV1 / CycleFlushV2 / CycleFlushV3 alerts across all tiers ($64, $500, $2,000)
- V3 CycleFlex-Ratchet ARMED / DISARMED transitions (no duplicates, no false disarm on flush)
- IsolatedLiquidation (-19.45% 5x) across any of the 9 arms with cross-file dedup
- PruneEmergency (Level 2A / 2B) restricted to M3Ref / M1Ref / M4Ref with cross-file dedup
- VaultSweep on Ref arms + Meta $64 -> $95 anti-double-count E_total_MTM (single trigger)
- Anti-spam silence by default for TakeProfitSv & PruneAntiStub (+ --include-tp-arm/--tp-tier decoupled Micro64 live feed)
- 4h comparative heartbeat & EOF summary with all 9 arms and 6 cycle-vs-ref differentials
- Atomic state persistence, zero restart duplicates, secret redaction, HTTP 429 retry, and CLI modes

Pure Python 3 stdlib (`unittest`). Zero network calls.
"""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import vortex_alfa4_telegram as tg  # noqa: E402

SCALE_E8 = tg.SCALE_E8
BASE_NS = 1_770_000_000_000_000_000


def _append_jsonl(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(obj, separators=(",", ":"), ensure_ascii=True) + "\n")


def _init_vault_dirs(vault_dir: Path) -> None:
    for _, sub, _, _, _ in tg.V4_ARMS:
        (vault_dir / sub).mkdir(parents=True, exist_ok=True)


def _make_snapshots(overrides: dict[tuple[str, str], dict] | None = None) -> list[dict]:
    ov = overrides or {}
    snaps: list[dict] = []
    for arm, _, _, is_ref, cv in tg.V4_ARMS:
        for tier, w0_usd in (("Micro64", 64), ("Tier500", 500), ("Control2000", 2000)):
            base: dict = {
                "arm": arm,
                "tier": tier,
                "wallet_e8": w0_usd * SCALE_E8,
                "unrealized_pnl_e8": 0,
                "equity_mtm_e8": w0_usd * SCALE_E8,
                "vault_locked_e8": 0,
                "liquidations_count": 0,
                "max_abs_drift_e8": 0,
            }
            if not is_ref:
                base["cycle_flush"] = {
                    "variant": cv,
                    "cycle_state": "LOCKED_24H",
                    "cycle_elapsed_h": 12.0,
                    "ratio_pct": 0.0,
                    "theta_pct": 0.0,
                    "r_min_bps": None,
                    "entry_freeze": False,
                    "cycles_completed": 0,
                    "red_positions_count": 0,
                    "vault_locked_e8": 0,
                }
            patch_row = ov.get((arm, tier))
            if patch_row:
                cf_patch = patch_row.get("cycle_flush")
                base.update({k: v for k, v in patch_row.items() if k != "cycle_flush"})
                if isinstance(cf_patch, dict) and isinstance(base.get("cycle_flush"), dict):
                    base["cycle_flush"].update(cf_patch)
            snaps.append(base)
    return snaps


class TestV4Telegram(unittest.TestCase):
    def test_cycle_flush_v1_v2_v3_alerts_all_tiers(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v4_tg_cf_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)
            cases = [
                ("M1CycleV1", "M1_CycleV1", "V1", "Micro64", 1, 90_000.0, 200_000_000, 15_000_000),
                ("M4CycleV2", "M4_CycleV2", "V2", "Tier500", 2, 108_000.0, 800_000_000, 60_000_000),
                ("M1CycleV3", "M1_CycleV3", "V3", "Control2000", 3, 72_000.0, 25_000_000_000, 1_500_000_000),
            ]
            for idx, (arm, sub, cv, tier, cnum, el_s, g_e8, red_e8) in enumerate(cases):
                vt_e8 = g_e8 // 2
                cap_e8 = g_e8 - red_e8 - vt_e8
                _append_jsonl(
                    vdir / sub / "events.jsonl",
                    {
                        "event_type": "cycle_flush",
                        "ts_ns": BASE_NS + idx * 1000,
                        "arm": arm,
                        "tier": tier,
                        "variant": cv,
                        "cycle_num": cnum,
                        "cycle_elapsed_secs": el_s,
                        "g_cycle_e8": g_e8,
                        "actual_red_cost_e8": red_e8,
                        "net_post_e8": g_e8 - red_e8,
                        "vault_transfer_e8": vt_e8,
                        "capital_retained_e8": cap_e8,
                        "op_wallet_after_e8": tg.tier_w0_e8(tier) + cap_e8,
                        "vault_locked_after_e8": vt_e8,
                        "reds_closed": 2,
                        "maker_fills": 1,
                        "taker_fills": 1,
                        "theta_pct": 12.5,
                        "ratio_pct": (red_e8 / g_e8) * 100.0,
                        "drift_e8": 0,
                    },
                )

            sent: list[str] = []
            st = tg.NotifierState()
            n = tg.poll_once(vdir, st, tg.TelegramSender(dry_run=True, sink=sent.append), heartbeat_secs=0.0)
            self.assertEqual(n, 3)
            by_cf = {cv: next(m for m in sent if cv in m) for cv in ("CycleFlushV1", "CycleFlushV2", "CycleFlushV3")}
            self.assertIn("$64 Micro64", by_cf["CycleFlushV1"])
            self.assertIn("25.00h", by_cf["CycleFlushV1"])
            self.assertIn("50%", by_cf["CycleFlushV1"])
            self.assertIn("maker=1 / taker=1", by_cf["CycleFlushV1"])
            self.assertIn("drift_e8=0", by_cf["CycleFlushV1"])
            self.assertIn(tg.DEFAULT_TAG, by_cf["CycleFlushV1"])

            self.assertIn("$500 Tier500", by_cf["CycleFlushV2"])
            self.assertIn("30.00h", by_cf["CycleFlushV2"])

            self.assertIn("$2,000 Control2000", by_cf["CycleFlushV3"])
            self.assertIn("20.00h", by_cf["CycleFlushV3"])

    def test_v3_armed_disarmed_transitions_and_dedup(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v4_tg_v3_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)
            sent: list[str] = []
            st = tg.NotifierState()
            sender = tg.TelegramSender(dry_run=True, sink=sent.append)

            def _write_pulse(seq: int, state_m1: str, cyc_m1: int, freeze_m1: bool, state_m4: str = "WATCHING", cyc_m4: int = 0) -> None:
                snaps = _make_snapshots(
                    {
                        ("M1CycleV3", "Tier500"): {
                            "cycle_flush": {
                                "variant": "V3",
                                "cycle_state": state_m1,
                                "cycle_elapsed_h": 26.5,
                                "ratio_pct": 8.40,
                                "theta_pct": 11.75,
                                "r_min_bps": 840 if state_m1 == "ARMED" else None,
                                "entry_freeze": freeze_m1,
                                "cycles_completed": cyc_m1,
                                "red_positions_count": 2,
                            }
                        },
                        ("M4CycleV3", "Control2000"): {
                            "cycle_flush": {
                                "variant": "V3",
                                "cycle_state": state_m4,
                                "cycle_elapsed_h": 27.0,
                                "ratio_pct": 9.10,
                                "theta_pct": 12.00,
                                "r_min_bps": 910 if state_m4 == "ARMED" else None,
                                "entry_freeze": (state_m4 == "ARMED"),
                                "cycles_completed": cyc_m4,
                                "red_positions_count": 1,
                            }
                        },
                    }
                )
                for arm, sub, _, is_ref, _ in tg.V4_ARMS:
                    if not is_ref:
                        arm_tiers = [
                            {
                                "tier": r["tier"],
                                "wallet_e8": r["wallet_e8"],
                                "upnl_e8": r["unrealized_pnl_e8"],
                                "vault_locked_e8": r["vault_locked_e8"],
                                "cycle_flush": r["cycle_flush"],
                            }
                            for r in snaps
                            if r["arm"] == arm
                        ]
                        _append_jsonl(
                            vdir / sub / "regime_1m.jsonl",
                            {"pulse_seq": seq, "ts_ns": BASE_NS + seq * 60_000_000_000, "arm": arm, "tiers": arm_tiers},
                        )
                (vdir / "latest_state.json").write_text(
                    json.dumps({"run_id": "v4_v3_test", "pulse_seq": seq, "ts_ns": BASE_NS + seq * 60_000_000_000, "events_processed": seq * 100, "global_max_abs_drift_e8": 0, "snapshots": snaps}),
                    encoding="utf-8",
                )

            # 1. Transition WATCHING -> ARMED emits exactly 1 ARMED alert (deduped between regime_1m & latest_state)
            _write_pulse(1, "ARMED", 0, True)
            self.assertEqual(tg.poll_once(vdir, st, sender, heartbeat_secs=0.0), 1)
            self.assertIn("V3 ARMED", sent[-1])
            self.assertIn("8.40% vs theta_v3: 11.75%", sent[-1])
            self.assertIn("entry_freeze: ON", sent[-1])

            # 2. Staying ARMED emits 0 alerts
            _write_pulse(2, "ARMED", 0, True)
            self.assertEqual(tg.poll_once(vdir, st, sender, heartbeat_secs=0.0), 0)

            # 3. Disarming ARMED -> WATCHING in same cycle emits 1 DISARMED alert
            _write_pulse(3, "WATCHING", 0, False)
            self.assertEqual(tg.poll_once(vdir, st, sender, heartbeat_secs=0.0), 1)
            self.assertIn("V3 DISARMED", sent[-1])
            self.assertIn("entry_freeze: OFF", sent[-1])

            # 4. Arming M4CycleV3 then completing cycle (ARMED -> LOCKED_24H with cycles_completed+1) does NOT emit false DISARMED
            _write_pulse(4, "WATCHING", 0, False, state_m4="ARMED", cyc_m4=0)
            self.assertEqual(tg.poll_once(vdir, st, sender, heartbeat_secs=0.0), 1)
            self.assertIn("V3 ARMED", sent[-1])

            _write_pulse(5, "WATCHING", 0, False, state_m4="LOCKED_24H", cyc_m4=1)
            self.assertEqual(tg.poll_once(vdir, st, sender, heartbeat_secs=0.0), 0)

    def test_isolated_liquidation_any_arm_and_cross_file_dedup(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v4_tg_liq_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)

            # Arm 1: Cycle arm with BOTH events.jsonl liquidation and trades.jsonl IsolatedLiquidation (same trade_id -> 1 alert)
            _append_jsonl(
                vdir / "M4_CycleV1" / "events.jsonl",
                {
                    "event_type": "liquidation",
                    "ts_ns": BASE_NS + 100,
                    "arm": "M4CycleV1",
                    "tier": "Micro64",
                    "symbol": "DOGEUSDT",
                    "side": "Short",
                    "entry_px_e8": 20_000_000,
                    "mark_px_e8": 24_000_000,
                    "margin_lost_e8": 400_000_000,
                    "net_e8": -400_000_000,
                    "trade_id": 501,
                },
            )
            _append_jsonl(
                vdir / "M4_CycleV1" / "trades.jsonl",
                {
                    "trade_id": 501,
                    "arm": "M4CycleV1",
                    "tier": "Micro64",
                    "symbol": "DOGEUSDT",
                    "side": "Short",
                    "entry_px_e8": 20_000_000,
                    "exit_px_e8": 24_000_000,
                    "close_ts_ns": BASE_NS + 100,
                    "net_e8": -400_000_000,
                    "exit_reason": "IsolatedLiquidation",
                    "wallet_after_e8": 6_000_000_000,
                },
            )
            # Arm 2: Ref arm liquidation reported in trades.jsonl
            _append_jsonl(
                vdir / "M3_Ref" / "trades.jsonl",
                {
                    "trade_id": 9,
                    "arm": "M3Ref",
                    "tier": "Control2000",
                    "symbol": "SOLUSDT",
                    "side": "Long",
                    "entry_px_e8": 100 * SCALE_E8,
                    "exit_px_e8": 80_550_000_00,
                    "close_ts_ns": BASE_NS + 200,
                    "net_e8": -12_000_000_000,
                    "exit_reason": "IsolatedLiquidation",
                    "wallet_after_e8": 1880 * SCALE_E8,
                },
            )

            sent: list[str] = []
            st = tg.NotifierState()
            n = tg.poll_once(vdir, st, tg.TelegramSender(dry_run=True, sink=sent.append), heartbeat_secs=0.0)
            self.assertEqual(n, 2)
            m3_msg = next(m for m in sent if "M3R | M3Ref" in m)
            m4_msg = next(m for m in sent if "M4V1 | M4CycleV1" in m)
            self.assertIn("ISOLATED LIQUIDATION (-19.45% 5x)", m3_msg)
            self.assertIn("ISOLATED LIQUIDATION (-19.45% 5x)", m4_msg)

    def test_prune_emergency_level_2a_2b_ref_arms_and_dedup(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v4_tg_prune_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)

            # Level 2A on M1Ref (events + trades within 15s -> 1 alert)
            _append_jsonl(
                vdir / "M1_Ref" / "events.jsonl",
                {
                    "event_type": "prune_action",
                    "ts_ns": BASE_NS + 1_000_000_000,
                    "arm": "M1Ref",
                    "tier": "Micro64",
                    "symbol": "STRKUSDT",
                    "side": "Long",
                    "rule": "Emergency",
                    "action": "emergency_taker_close",
                    "cost_e8": 110_000_000,
                    "dist_liq_pct": 9.1,
                    "mae_bps": 1050.0,
                    "sinking_fund_e8": 30_000_000,
                },
            )
            _append_jsonl(
                vdir / "M1_Ref" / "trades.jsonl",
                {
                    "trade_id": 20,
                    "arm": "M1Ref",
                    "tier": "Micro64",
                    "symbol": "STRKUSDT",
                    "side": "Long",
                    "close_ts_ns": BASE_NS + 1_004_000_000,
                    "net_e8": -110_000_000,
                    "exit_reason": "PruneEmergency",
                    "wallet_after_e8": 62_900_000_00,
                },
            )
            # Level 2B on M4Ref + BreakevenDecay (silenced) + M3Ref PruneEmergency trade
            _append_jsonl(
                vdir / "M4_Ref" / "events.jsonl",
                {
                    "event_type": "prune_action",
                    "ts_ns": BASE_NS + 2_000_000_000,
                    "arm": "M4Ref",
                    "tier": "Tier500",
                    "symbol": "AAVEUSDT",
                    "side": "Short",
                    "rule": "Emergency",
                    "action": "chronic_taker_close",
                    "cost_e8": 450_000_000,
                    "dist_liq_pct": 12.4,
                    "mae_bps": 640.0,
                    "sinking_fund_e8": 500_000_000,
                },
            )
            _append_jsonl(
                vdir / "M4_Ref" / "events.jsonl",
                {
                    "event_type": "prune_action",
                    "ts_ns": BASE_NS + 2_500_000_000,
                    "arm": "M4Ref",
                    "tier": "Tier500",
                    "symbol": "LINKUSDT",
                    "side": "Long",
                    "rule": "BreakevenDecay",
                    "action": "requote_breakeven_tp",
                    "cost_e8": 0,
                },
            )
            _append_jsonl(
                vdir / "M3_Ref" / "trades.jsonl",
                {
                    "trade_id": 21,
                    "arm": "M3Ref",
                    "tier": "Control2000",
                    "symbol": "XRPUSDT",
                    "side": "Long",
                    "close_ts_ns": BASE_NS + 3_000_000_000,
                    "net_e8": -900_000_000,
                    "exit_reason": "PruneEmergency",
                    "sinking_fund_after_e8": 1_200_000_000,
                    "min_dist_liq_pct": 9.8,
                    "mae_bps": 990.0,
                    "wallet_after_e8": 1991 * SCALE_E8,
                },
            )

            sent: list[str] = []
            st = tg.NotifierState()
            n = tg.poll_once(vdir, st, tg.TelegramSender(dry_run=True, sink=sent.append), heartbeat_secs=0.0)
            self.assertEqual(n, 3)
            m1_msg = next(m for m in sent if "M1R | M1Ref" in m)
            m4_msg = next(m for m in sent if "M4R | M4Ref" in m)
            m3_msg = next(m for m in sent if "M3R | M3Ref" in m)
            self.assertIn("PRUNE EMERGENCY (Nivel 2A)", m1_msg)
            self.assertIn("PRUNE EMERGENCY (Nivel 2B)", m4_msg)
            self.assertIn("PRUNE EMERGENCY (Nivel 2A/2B)", m3_msg)

    def test_vault_sweep_and_goal_64_to_95_anti_double_count(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v4_tg_95_") as tmp:
            vdir = Path(tmp) / "vault"
            state_path = Path(tmp) / "state.json"
            _init_vault_dirs(vdir)

            _append_jsonl(
                vdir / "M4_Ref" / "events.jsonl",
                {
                    "event_type": "vault_sweep",
                    "ts_ns": BASE_NS + 100,
                    "arm": "M4Ref",
                    "tier": "Micro64",
                    "amount_e8": 64_000_000,
                    "op_wallet_after_e8": 64 * SCALE_E8,
                    "vault_pending_after_e8": 0,
                    "vault_locked_after_e8": 64_000_000,
                    "phase_after": "Payback",
                },
            )

            # Pulse 1: Op=$70 + uPnL=$4 + VL=$20 = $94.00, with poisoned equity_mtm_e8=$114 -> MUST NOT trigger $95!
            snaps_94 = _make_snapshots(
                {
                    ("M1CycleV3", "Micro64"): {
                        "wallet_e8": 70 * SCALE_E8,
                        "unrealized_pnl_e8": 4 * SCALE_E8,
                        "vault_locked_e8": 20 * SCALE_E8,
                        "equity_mtm_e8": 114 * SCALE_E8,
                        "cycle_flush": {"vault_locked_e8": 20 * SCALE_E8},
                    }
                }
            )
            (vdir / "latest_state.json").write_text(
                json.dumps({"run_id": "v4_95", "pulse_seq": 1, "ts_ns": BASE_NS + 200, "events_processed": 10, "global_max_abs_drift_e8": 0, "snapshots": snaps_94}),
                encoding="utf-8",
            )

            sent: list[str] = []
            st = tg.NotifierState()
            n1 = tg.poll_once(vdir, st, tg.TelegramSender(dry_run=True, sink=sent.append), heartbeat_secs=0.0)
            self.assertEqual(n1, 1)
            self.assertIn("VAULT SWEEP", sent[0])
            self.assertNotIn("META $64 -> $95", sent[0])

            # Pulse 2: Op=$70 + uPnL=$5 + VL=$20 = $95.00 exact (even with poisoned equity_mtm_e8=$999) -> triggers ONCE
            snaps_95 = _make_snapshots(
                {
                    ("M1CycleV3", "Micro64"): {
                        "wallet_e8": 70 * SCALE_E8,
                        "unrealized_pnl_e8": 5 * SCALE_E8,
                        "vault_locked_e8": 20 * SCALE_E8,
                        "equity_mtm_e8": 999 * SCALE_E8,
                        "cycle_flush": {"vault_locked_e8": 20 * SCALE_E8},
                    }
                }
            )
            (vdir / "latest_state.json").write_text(
                json.dumps({"run_id": "v4_95", "pulse_seq": 2, "ts_ns": BASE_NS + 300, "events_processed": 20, "global_max_abs_drift_e8": 0, "snapshots": snaps_95}),
                encoding="utf-8",
            )
            n2 = tg.poll_once(vdir, st, tg.TelegramSender(dry_run=True, sink=sent.append), heartbeat_secs=0.0)
            self.assertEqual(n2, 1)
            self.assertIn("META $64 -> $95 ALCANZADA", sent[1])
            self.assertIn("$95.0000", sent[1])
            st.save_atomic(state_path)

            # Pulse 3 after state reload ($98) -> does NOT re-trigger for M1CycleV3
            snaps_98 = _make_snapshots(
                {
                    ("M1CycleV3", "Micro64"): {
                        "wallet_e8": 72 * SCALE_E8,
                        "unrealized_pnl_e8": 6 * SCALE_E8,
                        "vault_locked_e8": 20 * SCALE_E8,
                        "equity_mtm_e8": 98 * SCALE_E8,
                        "cycle_flush": {"vault_locked_e8": 20 * SCALE_E8},
                    }
                }
            )
            (vdir / "latest_state.json").write_text(
                json.dumps({"run_id": "v4_95", "pulse_seq": 3, "ts_ns": BASE_NS + 400, "events_processed": 30, "global_max_abs_drift_e8": 0, "snapshots": snaps_98}),
                encoding="utf-8",
            )
            st_reloaded = tg.NotifierState.load(state_path)
            n3 = tg.poll_once(vdir, st_reloaded, tg.TelegramSender(dry_run=True, sink=sent.append), heartbeat_secs=0.0)
            self.assertEqual(n3, 0)

    def test_silence_take_profit_and_prune_antistub_default_and_opt_in(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v4_tg_sil_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)
            for idx, (arm, sub, _, _, _) in enumerate(tg.V4_ARMS):
                _append_jsonl(
                    vdir / sub / "trades.jsonl",
                    {
                        "trade_id": 100 + idx,
                        "arm": arm,
                        "tier": "Micro64",
                        "symbol": "SOLUSDT",
                        "side": "Long",
                        "entry_px_e8": 100 * SCALE_E8,
                        "exit_px_e8": 100_100_000_00,
                        "close_ts_ns": BASE_NS + idx * 1000,
                        "net_e8": 10_000_000,
                        "net_bps": 10.0,
                        "exit_reason": "TakeProfitSv",
                        "wallet_after_e8": 64_100_000_00,
                    },
                )
                _append_jsonl(
                    vdir / sub / "trades.jsonl",
                    {
                        "trade_id": 200 + idx,
                        "arm": arm,
                        "tier": "Micro64",
                        "symbol": "DOGEUSDT",
                        "side": "Short",
                        "close_ts_ns": BASE_NS + idx * 1000 + 500,
                        "net_e8": -500_000,
                        "exit_reason": "PruneAntiStub",
                        "wallet_after_e8": 64_095_000_00,
                    },
                )
                _append_jsonl(
                    vdir / sub / "events.jsonl",
                    {
                        "event_type": "prune_action",
                        "ts_ns": BASE_NS + idx * 1000 + 400,
                        "arm": arm,
                        "tier": "Micro64",
                        "symbol": "DOGEUSDT",
                        "side": "Short",
                        "rule": "AntiStub",
                        "action": "taker_fallback_close",
                        "cost_e8": 500_000,
                    },
                )

            sent_def: list[str] = []
            st_def = tg.NotifierState()
            n_def = tg.poll_once(vdir, st_def, tg.TelegramSender(dry_run=True, sink=sent_def.append), heartbeat_secs=0.0)
            self.assertEqual(n_def, 0)
            self.assertEqual(sent_def, [])

            sent_opt: list[str] = []
            st_opt = tg.NotifierState()
            n_opt = tg.poll_once(
                vdir,
                st_opt,
                tg.TelegramSender(dry_run=True, sink=sent_opt.append),
                heartbeat_secs=0.0,
                include_tp_arms={"M1CycleV3"},
                tp_tier="Micro64",
            )
            self.assertEqual(n_opt, 1)
            self.assertIn("🟢 WIN | M1V3 | M1CycleV3 ($64) | SOLUSDT Long", sent_opt[0])
            self.assertIn("Wallet: $64.1000 | Vault: $0.0000 | Neto: +$0.1000", sent_opt[0])
            self.assertIn("uPnL: +$0.0000 (+0.00%) | MTM: $64.1000 (+0.16%)", sent_opt[0])
            low_opt = sent_opt[0].lower()
            self.assertNotIn("razon", low_opt)
            self.assertNotIn("razón", low_opt)
            self.assertNotIn("drift", low_opt)
            self.assertNotIn("opt-in", low_opt)

    def test_include_tp_arm_all_and_tp_tier_micro64_decoupled_from_critical_tiers(self) -> None:
        all_9 = {arm for arm, *_ in tg.V4_ARMS}
        self.assertEqual(tg.parse_arm_set("ALL"), all_9)
        self.assertEqual(tg.parse_arm_set("all"), all_9)
        args_a = tg.parse_args(["--include-tp-arm", "ALL", "--tp-tier", "Micro64"])
        args_b = tg.parse_args(["--include-tp-arms", "ALL", "--tp-tier", "Micro64"])
        self.assertEqual(args_a.include_tp_arm, "ALL")
        self.assertEqual(args_b.include_tp_arm, "ALL")
        self.assertEqual(args_a.tp_tier, "Micro64")

        expected_short = {
            "M3Ref": "M3R",
            "M1Ref": "M1R",
            "M1CycleV1": "M1V1",
            "M1CycleV2": "M1V2",
            "M1CycleV3": "M1V3",
            "M4Ref": "M4R",
            "M4CycleV1": "M4V1",
            "M4CycleV2": "M4V2",
            "M4CycleV3": "M4V3",
        }

        with tempfile.TemporaryDirectory(prefix="v4_tg_all64_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)
            snaps = _make_snapshots(
                {
                    ("M1CycleV3", "Micro64"): {
                        "wallet_e8": 6_402_380_000,
                        "unrealized_pnl_e8": -14_200_000,
                        "vault_locked_e8": 0,
                        "equity_mtm_e8": 6_388_180_000,
                        "realized_net_e8": 2_380_000,
                    }
                }
            )
            (vdir / "latest_state.json").write_text(
                json.dumps({"run_id": "v4_live64", "pulse_seq": 5, "ts_ns": BASE_NS, "events_processed": 500, "global_max_abs_drift_e8": 0, "snapshots": snaps}),
                encoding="utf-8",
            )

            tid_seq = 1
            for arm, sub, _, _, _ in tg.V4_ARMS:
                # Normal TakeProfitSv across all 3 tiers + BreakevenDecay on Micro64 + PruneAntiStub on Micro64
                for tier, w_e8 in (("Micro64", 6_402_380_000), ("Tier500", 50_100_000_000), ("Control2000", 200_500_000_000)):
                    _append_jsonl(
                        vdir / sub / "trades.jsonl",
                        {
                            "trade_id": tid_seq,
                            "arm": arm,
                            "tier": tier,
                            "symbol": "EDENUSDT",
                            "side": "Short",
                            "entry_px_e8": 10_000_000,
                            "exit_px_e8": 9_988_000,
                            "close_ts_ns": BASE_NS + tid_seq * 100,
                            "hold_ns": 12_300_000_000,
                            "fee_in_e8": 0,
                            "fee_out_e8": 420_000,
                            "net_e8": 2_380_000,
                            "net_bps": 12.0,
                            "exit_reason": "TakeProfitSv",
                            "wallet_after_e8": w_e8,
                        },
                    )
                    tid_seq += 1
                _append_jsonl(
                    vdir / sub / "trades.jsonl",
                    {
                        "trade_id": tid_seq,
                        "arm": arm,
                        "tier": "Micro64",
                        "symbol": "DOGEUSDT",
                        "side": "Long",
                        "entry_px_e8": 15_000_000,
                        "exit_px_e8": 14_970_000,
                        "close_ts_ns": BASE_NS + tid_seq * 100,
                        "hold_secs": 33.4,
                        "fees_e8": 250_000,
                        "net_e8": -400_000,
                        "net_bps": -20.0,
                        "exit_reason": "BreakevenDecay",
                        "wallet_after_e8": 6_399_600_000,
                    },
                )
                tid_seq += 1
                _append_jsonl(
                    vdir / sub / "trades.jsonl",
                    {
                        "trade_id": tid_seq,
                        "arm": arm,
                        "tier": "Micro64",
                        "symbol": "XRPUSDT",
                        "side": "Short",
                        "close_ts_ns": BASE_NS + tid_seq * 100,
                        "net_e8": -100_000,
                        "exit_reason": "PruneAntiStub",
                        "wallet_after_e8": 6_399_500_000,
                    },
                )
                tid_seq += 1

            # Critical alerts on Tier500 and Control2000 MUST STILL FIRE despite --tp-tier Micro64
            _append_jsonl(
                vdir / "M4_CycleV2" / "events.jsonl",
                {
                    "event_type": "cycle_flush",
                    "ts_ns": BASE_NS + 90_000,
                    "arm": "M4CycleV2",
                    "tier": "Tier500",
                    "variant": "V2",
                    "cycle_num": 2,
                    "cycle_elapsed_secs": 90_000.0,
                    "g_cycle_e8": 1_000_000_000,
                    "actual_red_cost_e8": 100_000_000,
                    "net_post_e8": 900_000_000,
                    "vault_transfer_e8": 500_000_000,
                    "capital_retained_e8": 400_000_000,
                    "op_wallet_after_e8": 50_400_000_000,
                    "vault_locked_after_e8": 500_000_000,
                    "reds_closed": 1,
                    "maker_fills": 1,
                    "taker_fills": 0,
                    "theta_pct": 12.0,
                    "ratio_pct": 10.0,
                    "drift_e8": 0,
                },
            )
            _append_jsonl(
                vdir / "M1_Ref" / "trades.jsonl",
                {
                    "trade_id": 9991,
                    "arm": "M1Ref",
                    "tier": "Control2000",
                    "symbol": "AVAXUSDT",
                    "side": "Long",
                    "entry_px_e8": 20 * SCALE_E8,
                    "exit_px_e8": 16 * SCALE_E8,
                    "close_ts_ns": BASE_NS + 91_000,
                    "net_e8": -15_000_000_000,
                    "exit_reason": "IsolatedLiquidation",
                    "wallet_after_e8": 1850 * SCALE_E8,
                },
            )
            _append_jsonl(
                vdir / "M4_Ref" / "events.jsonl",
                {
                    "event_type": "prune_action",
                    "ts_ns": BASE_NS + 92_000,
                    "arm": "M4Ref",
                    "tier": "Tier500",
                    "symbol": "LINKUSDT",
                    "side": "Short",
                    "rule": "Emergency",
                    "action": "emergency_taker_close",
                    "cost_e8": 300_000_000,
                    "dist_liq_pct": 8.2,
                    "mae_bps": 1100.0,
                    "sinking_fund_e8": 120_000_000,
                },
            )

            sent: list[str] = []
            st = tg.NotifierState()
            n = tg.poll_once(
                vdir,
                st,
                tg.TelegramSender(dry_run=True, sink=sent.append),
                heartbeat_secs=0.0,
                tier_filter=tg.parse_tier_filter("ALL"),
                include_tp_arms=tg.parse_arm_set("ALL"),
                tp_tier="Micro64",
            )
            # 9 WIN (Micro64 TakeProfitSv) + 9 LOSS (Micro64 BreakevenDecay) + 3 criticals (CycleFlush Tier500 + Liq Control2000 + PruneEmergency Tier500) = 21
            self.assertEqual(n, 21)

            trade_msgs = [m for m in sent if ("🟢 WIN |" in m or "🔴 LOSS |" in m)]
            self.assertEqual(len(trade_msgs), 18)
            for arm, short in expected_short.items():
                self.assertTrue(
                    any(f"🟢 WIN | {short} | {arm} ($64) | EDENUSDT Short" in m for m in trade_msgs),
                    f"missing Micro64 WIN short label for {arm}",
                )
                self.assertTrue(
                    any(f"🔴 LOSS | {short} | {arm} ($64) | DOGEUSDT Long" in m for m in trade_msgs),
                    f"missing Micro64 LOSS short label for {arm}",
                )
            for m in trade_msgs:
                self.assertNotIn("($500)", m)
                self.assertNotIn("($2,000)", m)
                self.assertNotIn("PruneAntiStub", m)
                self.assertNotIn("XRPUSDT", m)
                low = m.lower()
                self.assertNotIn("razon", low)
                self.assertNotIn("razón", low)
                self.assertNotIn("drift", low)
                self.assertNotIn("opt-in", low)
                self.assertIn("Wallet: ", m)
                self.assertIn(" | Vault: ", m)
                self.assertIn(" | Neto: ", m)
                self.assertIn("uPnL: ", m)
                self.assertIn(" | MTM: ", m)

            m1v3_win = next(m for m in trade_msgs if "🟢 WIN | M1V3 | M1CycleV3 ($64) | EDENUSDT Short" in m)
            self.assertEqual(
                m1v3_win.splitlines(),
                [
                    tg.DEFAULT_TAG,
                    "🟢 WIN | M1V3 | M1CycleV3 ($64) | EDENUSDT Short",
                    "Entry: 0.10000 -> Exit: 0.09988 (+12.00 bps)",
                    "Neto: +$0.0238 | Fees: $0.0042 | Hold: 12.3s",
                    "Wallet: $64.0238 | Vault: $0.0000 | Neto: +$0.0238",
                    "uPnL: -$0.1420 (-0.22%) | MTM: $63.8818 (-0.18%)",
                ],
            )
            self.assertTrue(any("CYCLE FLUSH (CycleFlushV2 #2)" in m and "$500 Tier500" in m for m in sent))
            self.assertTrue(any("ISOLATED LIQUIDATION" in m and "$2,000 Control2000" in m for m in sent))
            self.assertTrue(any("PRUNE EMERGENCY" in m and "$500 Tier500" in m for m in sent))

    def test_trade_alert_anti_double_count_compound_and_offset_resume(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v4_tg_dc_off_") as tmp:
            vdir = Path(tmp) / "vault"
            state_path = Path(tmp) / "v4_tg_state.json"
            _init_vault_dirs(vdir)

            # Poisoned equity_mtm_e8 ($999) MUST be ignored when vault_locked_e8 + compound_e8 come from regime_1m / summary_all
            # OpWallet = $74.0000, VaultLocked = $10.0000, uPnL = -$4.0000, compound_e8 = $16.0000 -> w_op = $80.0000
            # uPnL % cap = -4 / 80 = -5.00% | E_total_MTM = 74 - 4 + 10 = $80.0000 (+25.00%) | Neto Realizado = 74 + 10 - 64 = +$20.0000
            snaps = _make_snapshots(
                {
                    ("M4CycleV3", "Micro64"): {
                        "wallet_e8": 74 * SCALE_E8,
                        "unrealized_pnl_e8": -4 * SCALE_E8,
                        "equity_mtm_e8": 999 * SCALE_E8,
                        "cycle_flush": {"variant": "V3", "vault_locked_e8": 10 * SCALE_E8, "compound_e8": 16 * SCALE_E8},
                    }
                }
            )
            (vdir / "latest_state.json").write_text(
                json.dumps({"run_id": "v4_dc", "pulse_seq": 12, "ts_ns": BASE_NS, "events_processed": 1200, "global_max_abs_drift_e8": 0, "snapshots": snaps}),
                encoding="utf-8",
            )
            _append_jsonl(
                vdir / "M4_CycleV3" / "regime_1m.jsonl",
                {
                    "pulse_seq": 12,
                    "ts_ns": BASE_NS,
                    "arm": "M4CycleV3",
                    "tiers": [
                        {
                            "tier": "Micro64",
                            "wallet_e8": 74 * SCALE_E8,
                            "upnl_e8": -4 * SCALE_E8,
                            "vault_locked_e8": 10 * SCALE_E8,
                            "compound_e8": 16 * SCALE_E8,
                        }
                    ],
                },
            )
            _append_jsonl(
                vdir / "M4_CycleV3" / "trades.jsonl",
                {
                    "trade_id": 1,
                    "arm": "M4CycleV3",
                    "tier": "Micro64",
                    "symbol": "AAVEUSDT",
                    "side": "Long",
                    "entry_px_e8": 200 * SCALE_E8,
                    "exit_px_e8": 201 * SCALE_E8,
                    "close_ts_ns": BASE_NS + 10,
                    "hold_ns": 10_000_000_000,
                    "fee_in_e8": 0,
                    "fee_out_e8": 500_000,
                    "net_e8": 50_000_000,
                    "net_bps": 25.0,
                    "exit_reason": "TakeProfitSv",
                    "wallet_after_e8": 74 * SCALE_E8,
                },
            )

            # Pass 1: default silent mode reads historical trade and advances trades_offset cleanly
            st1 = tg.NotifierState.load(state_path)
            sent1: list[str] = []
            self.assertEqual(tg.poll_once(vdir, st1, tg.TelegramSender(dry_run=True, sink=sent1.append), heartbeat_secs=0.0), 0)
            st1.save_atomic(state_path)

            # Pass 2: enable --include-tp-arm ALL --tp-tier Micro64 on existing state -> historical trade #1 MUST NOT re-send
            st2 = tg.NotifierState.load(state_path)
            sent2: list[str] = []
            self.assertEqual(
                tg.poll_once(
                    vdir,
                    st2,
                    tg.TelegramSender(dry_run=True, sink=sent2.append),
                    heartbeat_secs=0.0,
                    include_tp_arms=tg.parse_arm_set("ALL"),
                    tp_tier="Micro64",
                ),
                0,
            )

            # Pass 3: append new trade #2 -> fires once with exact non-double-counted 5 metrics
            _append_jsonl(
                vdir / "M4_CycleV3" / "trades.jsonl",
                {
                    "trade_id": 2,
                    "arm": "M4CycleV3",
                    "tier": "Micro64",
                    "symbol": "AAVEUSDT",
                    "side": "Long",
                    "entry_px_e8": 200 * SCALE_E8,
                    "exit_px_e8": 202 * SCALE_E8,
                    "close_ts_ns": BASE_NS + 20,
                    "hold_ns": 15_000_000_000,
                    "fee_in_e8": 0,
                    "fee_out_e8": 500_000,
                    "net_e8": 100_000_000,
                    "net_bps": 50.0,
                    "exit_reason": "TakeProfitSv",
                    "wallet_after_e8": 74 * SCALE_E8,
                },
            )
            n3 = tg.poll_once(
                vdir,
                st2,
                tg.TelegramSender(dry_run=True, sink=sent2.append),
                heartbeat_secs=0.0,
                include_tp_arms=tg.parse_arm_set("ALL"),
                tp_tier="Micro64",
            )
            self.assertEqual(n3, 1)
            self.assertIn("🟢 WIN | M4V3 | M4CycleV3 ($64) | AAVEUSDT Long", sent2[0])
            self.assertIn("Wallet: $74.0000 | Vault: $10.0000 | Neto: +$20.0000", sent2[0])
            self.assertIn("uPnL: -$4.0000 (-5.00%) | MTM: $80.0000 (+25.00%)", sent2[0])

            # Cold-start fallback without latest_state.json / regime_1m.jsonl / summary_all.json
            cold_dir = Path(tmp) / "cold_vault"
            _init_vault_dirs(cold_dir)
            _append_jsonl(
                cold_dir / "M1_Ref" / "trades.jsonl",
                {
                    "trade_id": 1,
                    "arm": "M1Ref",
                    "tier": "Micro64",
                    "symbol": "SOLUSDT",
                    "side": "Long",
                    "entry_px_e8": 100 * SCALE_E8,
                    "exit_px_e8": 100_120_000_00,
                    "close_ts_ns": BASE_NS + 5,
                    "hold_secs": 5.0,
                    "fees_e8": 120_000,
                    "net_e8": 1_680_000,
                    "net_bps": 11.96,
                    "exit_reason": "TakeProfitSv",
                    "wallet_after_e8": 6_401_680_000,
                },
            )
            cold_sent: list[str] = []
            self.assertEqual(
                tg.poll_once(
                    cold_dir,
                    tg.NotifierState(),
                    tg.TelegramSender(dry_run=True, sink=cold_sent.append),
                    heartbeat_secs=0.0,
                    include_tp_arms=tg.parse_arm_set("ALL"),
                    tp_tier="Micro64",
                ),
                1,
            )
            self.assertIn("🟢 WIN | M1R | M1Ref ($64) | SOLUSDT Long", cold_sent[0])
            self.assertIn("Wallet: $64.0168 | Vault: $0.0000 | Neto: +$0.0168", cold_sent[0])
            self.assertIn("uPnL: +$0.0000 (+0.00%) | MTM: $64.0168 (+0.03%)", cold_sent[0])

    def test_heartbeat_4h_and_eof_summary_with_9_arms_and_6_differentials(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v4_tg_hb_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)
            overrides = {
                ("M1Ref", "Micro64"): {"wallet_e8": 65 * SCALE_E8, "equity_mtm_e8": 66 * SCALE_E8, "vault_locked_e8": 1 * SCALE_E8},
                ("M1CycleV1", "Micro64"): {"wallet_e8": 67 * SCALE_E8, "unrealized_pnl_e8": 1 * SCALE_E8, "vault_locked_e8": 2 * SCALE_E8, "cycle_flush": {"vault_locked_e8": 2 * SCALE_E8, "cycle_state": "WATCHING", "cycle_elapsed_h": 28.0, "ratio_pct": 11.2, "theta_pct": 15.0, "cycles_completed": 1}},
                ("M1CycleV2", "Micro64"): {"wallet_e8": 66 * SCALE_E8, "unrealized_pnl_e8": 0, "vault_locked_e8": 1 * SCALE_E8, "cycle_flush": {"vault_locked_e8": 1 * SCALE_E8}},
                ("M1CycleV3", "Micro64"): {"wallet_e8": 68 * SCALE_E8, "unrealized_pnl_e8": 1 * SCALE_E8, "vault_locked_e8": 3 * SCALE_E8, "cycle_flush": {"vault_locked_e8": 3 * SCALE_E8}},
                ("M4Ref", "Micro64"): {"wallet_e8": 64 * SCALE_E8, "equity_mtm_e8": 65 * SCALE_E8, "vault_locked_e8": 1 * SCALE_E8},
                ("M4CycleV1", "Micro64"): {"wallet_e8": 66 * SCALE_E8, "vault_locked_e8": 1 * SCALE_E8, "cycle_flush": {"vault_locked_e8": 1 * SCALE_E8}},
                ("M4CycleV2", "Micro64"): {"wallet_e8": 67 * SCALE_E8, "vault_locked_e8": 2 * SCALE_E8, "cycle_flush": {"vault_locked_e8": 2 * SCALE_E8}},
                ("M4CycleV3", "Micro64"): {"wallet_e8": 69 * SCALE_E8, "vault_locked_e8": 2 * SCALE_E8, "cycle_flush": {"vault_locked_e8": 2 * SCALE_E8}},
            }
            snaps = _make_snapshots(overrides)
            (vdir / "latest_state.json").write_text(
                json.dumps({"run_id": "v4_hb", "pulse_seq": 40, "ts_ns": BASE_NS, "events_processed": 9999, "global_max_abs_drift_e8": 0, "snapshots": snaps}),
                encoding="utf-8",
            )

            sent: list[str] = []
            st = tg.NotifierState()
            sender = tg.TelegramSender(dry_run=True, sink=sent.append)

            # First heartbeat fires immediately (last_heartbeat_ts=0)
            self.assertEqual(tg.poll_once(vdir, st, sender, heartbeat_secs=14400.0, now_ts=100_000.0), 1)
            hb = sent[-1]
            self.assertIn("HEARTBEAT 4H", hb)
            for _, _, short, _, _ in tg.V4_ARMS:
                self.assertIn(short, hb)
            for lbl in ("M1CycleV1-M1Ref=+$4.00", "M1CycleV2-M1Ref=+$1.00", "M1CycleV3-M1Ref=+$6.00", "M4CycleV1-M4Ref=+$2.00", "M4CycleV2-M4Ref=+$4.00", "M4CycleV3-M4Ref=+$6.00"):
                self.assertIn(lbl, hb)

            # Before 14400s -> 0 messages; at +14400s -> 1 message
            self.assertEqual(tg.poll_once(vdir, st, sender, heartbeat_secs=14400.0, now_ts=114_399.0), 0)
            self.assertEqual(tg.poll_once(vdir, st, sender, heartbeat_secs=14400.0, now_ts=114_400.0), 1)

            # EOF summary fires ONCE and suppresses further heartbeats for the finished run
            (vdir / "summary_all.json").write_text(
                json.dumps({"run_id": "v4_hb", "global_max_abs_drift_e8": 0, "arm_vaults": [], "summary": {"classification": "DIAGNOSTIC_ABLATION_ONLY", "m_cum_ref": 321, "events_total": 9999, "global_max_abs_drift_e8": 0, "portfolios": snaps}}),
                encoding="utf-8",
            )
            self.assertEqual(tg.poll_once(vdir, st, sender, heartbeat_secs=14400.0, now_ts=130_000.0), 1)
            self.assertIn("RESUMEN FINAL EOF", sent[-1])
            self.assertIn("M_cum=321", sent[-1])
            self.assertEqual(tg.poll_once(vdir, st, sender, heartbeat_secs=14400.0, now_ts=160_000.0), 0)

    def test_restart_dedup_state_persistence_and_cli_modes(self) -> None:
        # 1. HTTP 429 retry + secret redaction using mocked urlopen
        fake_tok = "111222:TEST_BOT_TOKEN_DO_NOT_USE"
        fake_chat = "-10099887766"
        calls = {"n": 0}
        sleeps: list[float] = []

        class _OkResp:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *_a):
                return False

            def read(self) -> bytes:
                return b'{"ok":true}'

        def _fake_urlopen(req, timeout=15.0):
            calls["n"] += 1
            if calls["n"] == 1:
                raise urllib.error.HTTPError(
                    req.full_url,
                    429,
                    "Too Many Requests",
                    hdrs=None,
                    fp=io.BytesIO(b'{"ok":false,"parameters":{"retry_after":2}}'),
                )
            return _OkResp()

        sender_429 = tg.TelegramSender(
            token=fake_tok,
            chat_id=fake_chat,
            min_interval_secs=0.0,
            sleep_fn=sleeps.append,
            urlopen_fn=_fake_urlopen,
        )
        stderr_buf = io.StringIO()
        with patch.object(sys, "stderr", stderr_buf):
            self.assertTrue(sender_429.send(f"{tg.DEFAULT_TAG} test 429"))
        self.assertEqual(calls["n"], 2)
        self.assertEqual(sleeps, [2.5])
        self.assertNotIn(fake_tok, stderr_buf.getvalue())
        self.assertNotIn(fake_chat, stderr_buf.getvalue())

        # 2. Subprocess --self-test, --dry-run --once, and missing-env rejection
        res_st = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS_DIR / "vortex_alfa4_telegram.py"), "--self-test"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(res_st.returncode, 0, msg=res_st.stderr)
        self.assertIn("SELF-TEST PASS", res_st.stdout)

        with tempfile.TemporaryDirectory(prefix="v4_tg_cli_") as tmp:
            vdir = Path(tmp) / "vault"
            st_file = Path(tmp) / "state.json"
            _init_vault_dirs(vdir)
            _append_jsonl(
                vdir / "M1_CycleV3" / "events.jsonl",
                {
                    "event_type": "cycle_flush",
                    "ts_ns": BASE_NS + 1,
                    "arm": "M1CycleV3",
                    "tier": "Micro64",
                    "variant": "V3",
                    "cycle_num": 1,
                    "cycle_elapsed_secs": 86_400.0,
                    "g_cycle_e8": 500_000_000,
                    "actual_red_cost_e8": 0,
                    "net_post_e8": 500_000_000,
                    "vault_transfer_e8": 250_000_000,
                    "capital_retained_e8": 250_000_000,
                    "op_wallet_after_e8": 6_650_000_000,
                    "vault_locked_after_e8": 250_000_000,
                    "reds_closed": 0,
                    "maker_fills": 0,
                    "taker_fills": 0,
                    "theta_pct": 10.0,
                    "ratio_pct": 0.0,
                    "drift_e8": 0,
                },
            )
            env_clean = {k: v for k, v in os.environ.items() if k not in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")}

            # Live mode without env vars fails cleanly with exit 2
            res_noenv = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS_DIR / "vortex_alfa4_telegram.py"), "--vault-dir", str(vdir), "--state-file", str(st_file), "--once"],
                cwd=str(REPO_ROOT),
                env=env_clean,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(res_noenv.returncode, 2)

            # Dry-run once delivers alert and persists cursor; second run produces 0 duplicates
            res_dry1 = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS_DIR / "vortex_alfa4_telegram.py"), "--vault-dir", str(vdir), "--state-file", str(st_file), "--dry-run", "--once"],
                cwd=str(REPO_ROOT),
                env=env_clean,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(res_dry1.returncode, 0, msg=res_dry1.stderr)
            self.assertIn("CYCLE FLUSH (CycleFlushV3 #1)", res_dry1.stdout)
            self.assertTrue(st_file.is_file())

            res_dry2 = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS_DIR / "vortex_alfa4_telegram.py"), "--vault-dir", str(vdir), "--state-file", str(st_file), "--dry-run", "--once"],
                cwd=str(REPO_ROOT),
                env=env_clean,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(res_dry2.returncode, 0, msg=res_dry2.stderr)
            self.assertEqual(res_dry2.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
