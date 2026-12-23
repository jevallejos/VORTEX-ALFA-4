#!/usr/bin/env python3
"""100% offline unit and contract suite for scripts/vortex_alfa4_telegram.py (V4.3 Fase 4.3-E).

Verifies:
- Default V4.3 Fase 4.3-E contract (--tiers Tier200, --tp-tier Tier200, --heartbeat-secs 0, --eof-summary False,
  --include-tp-arm M3CycleV2,M3TargetV3,M5HeavyCycleV2,M5HeavyTargetV3,M4FortressV3,M4TargetV3,M4TargetV4,M4Manual):
  all Tier200 alerts delivered across 11 vaults (M3->M5->M4 incl. CycleV2, TargetV3/V4, M4FortressV3 & M4Manual),
  0 Tier100/1000/2000 leaks, 0 Ref TP leaks, 0 periodic/EOF summaries
- CycleFlushV2, TargetMtmAll (+1.0% / +3.0% / Carve-Out & NET_50_50) & ManualCycleFlush / ManualPositionClose (cooldown 30m)
- IsolatedLiquidation (-19.45% 5x, LiqDebt acum) across any of the 11 arms with cross-file dedup
- PruneEmergency (Level 2A / 2B) restricted to M3Ref / M5HeavyRef / M4Ref with cross-file dedup
- VaultSweep on Ref + M4FortressV3 arms & Meta $200 -> $300 anti-double-count E_total_MTM (single trigger)
- TakeProfitSv (WIN) / BreakevenDecay (LOSS) / PruneAntiStub & slot_veto_signal/shield_veto_signal silence + dir_drift
- Explicit opt-in heartbeat & EOF summary (M_cum=339, 11 arms M3/M5/M4, dM3/dM5/dM4/dRef differentials)
- Atomic state persistence, zero restart duplicates, secret redaction, HTTP 429 retry, and --self-test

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
V43_TIERS = (("Tier100", 100), ("Tier200", 200), ("Tier1000", 1000), ("Tier2000", 2000))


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
        for tier, w0_usd in V43_TIERS:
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
                    "cycle_op_gain_e8": 0,
                    "liq_debt_e8": 0,
                    "debt_paid_e8": 0,
                    "babies_spared": 0,
                    "ratio_pct": 0.0,
                    "theta_pct": 0.0,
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
    def test_v43_defaults_and_tier200_isolation_zero_summaries(self) -> None:
        self.assertEqual(tg.DEFAULT_TAG, "🧬 [VORTEX-ALFA-4.3 | CICLOS $0]")
        self.assertEqual(tg.DEFAULT_TIERS, "Tier200")
        self.assertEqual(tg.DEFAULT_HEARTBEAT_SECS, 0.0)
        self.assertEqual(
            tg.DEFAULT_INCLUDE_TP_ARMS,
            "M3CycleV2,M3TargetV3,M5HeavyCycleV2,M5HeavyTargetV3,M4FortressV3,M4TargetV3,M4TargetV4,M4Manual",
        )
        self.assertEqual(tg.DEFAULT_TP_TIER, "Tier200")
        self.assertEqual(tg.M_CUM_V4, 344)
        self.assertEqual(len(tg.V4_ARMS), 16)
        self.assertEqual(
            [a for a, *_ in tg.V4_ARMS],
            [
                "M3Ref",
                "M3CycleV2",
                "M3TargetV3",
                "M3Target01",
                "M3Manual",
                "M5HeavyRef",
                "M5HeavyCycleV2",
                "M5HeavyTargetV3",
                "M5HeavyTarget01",
                "M5Manual",
                "M4Ref",
                "M4FortressV3",
                "M4TargetV3",
                "M4TargetV4",
                "M4Target01",
                "M4Manual",
            ],
        )

        args_def = tg.parse_args([])
        self.assertEqual(args_def.tiers, "Tier200")
        self.assertEqual(args_def.heartbeat_secs, 0.0)
        self.assertEqual(
            args_def.include_tp_arm,
            "M3CycleV2,M3TargetV3,M5HeavyCycleV2,M5HeavyTargetV3,M4FortressV3,M4TargetV3,M4TargetV4,M4Manual",
        )
        self.assertEqual(args_def.tp_tier, "Tier200")
        self.assertFalse(args_def.eof_summary)

        with tempfile.TemporaryDirectory(prefix="v43_tg_def_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)

            # Tier200 alerts across all categories and active V4.3 vaults (incl. M4Manual)
            _append_jsonl(
                vdir / "M3_CycleV2" / "events.jsonl",
                {
                    "event_type": "cycle_flush",
                    "ts_ns": BASE_NS + 100,
                    "arm": "M3CycleV2",
                    "tier": "Tier200",
                    "variant": "V2",
                    "cycle_num": 1,
                    "cycle_elapsed_secs": 93_600.0,
                    "cycle_op_gain_e8": 2_000_000_000,
                    "actual_red_cost_e8": 150_000_000,
                    "net_post_e8": 1_850_000_000,
                    "debt_paid_e8": 350_000_000,
                    "liq_debt_e8": 50_000_000,
                    "vault_transfer_e8": 750_000_000,
                    "capital_retained_e8": 1_100_000_000,
                    "op_wallet_after_e8": 21_100_000_000,
                    "vault_locked_after_e8": 750_000_000,
                    "reds_closed": 2,
                    "babies_spared": 3,
                    "taker_fills": 2,
                    "theta_pct": 11.0,
                    "ratio_pct": 7.5,
                    "drift_e8": 0,
                },
            )
            _append_jsonl(
                vdir / "M5_Heavy_CycleV2" / "events.jsonl",
                {
                    "event_type": "cycle_flush",
                    "ts_ns": BASE_NS + 150,
                    "arm": "M5HeavyCycleV2",
                    "tier": "Tier200",
                    "variant": "V2",
                    "cycle_num": 2,
                    "cycle_elapsed_secs": 90_000.0,
                    "cycle_op_gain_e8": 1_200_000_000,
                    "actual_red_cost_e8": 100_000_000,
                    "net_post_e8": 1_100_000_000,
                    "debt_paid_e8": 0,
                    "liq_debt_e8": 0,
                    "vault_transfer_e8": 550_000_000,
                    "capital_retained_e8": 550_000_000,
                    "op_wallet_after_e8": 20_550_000_000,
                    "vault_locked_after_e8": 550_000_000,
                    "reds_closed": 1,
                    "babies_spared": 1,
                    "taker_fills": 1,
                    "theta_pct": 11.0,
                    "ratio_pct": 8.33,
                    "drift_e8": 0,
                },
            )
            _append_jsonl(
                vdir / "M4_Manual" / "events.jsonl",
                {
                    "event_type": "cycle_flush",
                    "ts_ns": BASE_NS + 175,
                    "arm": "M4Manual",
                    "tier": "Tier200",
                    "variant": "Manual",
                    "cycle_num": 1,
                    "cycle_elapsed_secs": 3_600.0,
                    "cycle_op_gain_e8": 100_000_000,
                    "net_post_e8": 100_000_000,
                    "debt_paid_e8": 0,
                    "liq_debt_e8": 0,
                    "vault_transfer_e8": 50_000_000,
                    "capital_retained_e8": 50_000_000,
                    "op_wallet_after_e8": 20_050_000_000,
                    "vault_locked_after_e8": 50_000_000,
                    "closed_positions": 2,
                    "taker_fills": 2,
                    "drift_e8": 0,
                },
            )
            _append_jsonl(
                vdir / "M4_FortressV3" / "events.jsonl",
                {
                    "event_type": "liquidation",
                    "ts_ns": BASE_NS + 200,
                    "arm": "M4FortressV3",
                    "tier": "Tier200",
                    "symbol": "AVAXUSDT",
                    "side": "Long",
                    "entry_px_e8": 20 * SCALE_E8,
                    "mark_px_e8": 16_110_000_00,
                    "margin_lost_e8": 1_500_000_000,
                    "net_e8": -1_500_000_000,
                    "trade_id": 77,
                },
            )
            _append_jsonl(
                vdir / "M4_FortressV3" / "trades.jsonl",
                {
                    "trade_id": 77,
                    "arm": "M4FortressV3",
                    "tier": "Tier200",
                    "symbol": "AVAXUSDT",
                    "side": "Long",
                    "entry_px_e8": 20 * SCALE_E8,
                    "exit_px_e8": 16_110_000_00,
                    "close_ts_ns": BASE_NS + 200,
                    "net_e8": -1_500_000_000,
                    "exit_reason": "IsolatedLiquidation",
                    "wallet_after_e8": 18_500_000_000,
                },
            )
            _append_jsonl(
                vdir / "M5_Heavy_Ref" / "events.jsonl",
                {
                    "event_type": "prune_action",
                    "ts_ns": BASE_NS + 300,
                    "arm": "M5HeavyRef",
                    "tier": "Tier200",
                    "symbol": "INJUSDT",
                    "side": "Long",
                    "rule": "Emergency",
                    "action": "emergency_taker_close",
                    "cost_e8": 120_000_000,
                    "dist_liq_pct": 8.5,
                    "mae_bps": 1150.0,
                    "sinking_fund_e8": 30_000_000,
                },
            )
            _append_jsonl(
                vdir / "M3_Ref" / "events.jsonl",
                {
                    "event_type": "vault_sweep",
                    "ts_ns": BASE_NS + 400,
                    "arm": "M3Ref",
                    "tier": "Tier200",
                    "amount_e8": 100_000_000,
                    "op_wallet_after_e8": 20_100_000_000,
                    "vault_pending_after_e8": 0,
                    "vault_locked_after_e8": 100_000_000,
                    "phase_after": "Payback",
                },
            )
            _append_jsonl(
                vdir / "M4_FortressV3" / "trades.jsonl",
                {
                    "trade_id": 10,
                    "arm": "M4FortressV3",
                    "tier": "Tier200",
                    "symbol": "SOLUSDT",
                    "side": "Long",
                    "entry_px_e8": 100 * SCALE_E8,
                    "exit_px_e8": 101 * SCALE_E8,
                    "close_ts_ns": BASE_NS + 500,
                    "hold_ns": 8_500_000_000,
                    "fee_in_e8": 0,
                    "fee_out_e8": 400_000,
                    "net_e8": 12_000_000,
                    "net_bps": 12.0,
                    "exit_reason": "TakeProfitSv",
                    "wallet_after_e8": 20_012_000_000,
                },
            )
            _append_jsonl(
                vdir / "M4_Manual" / "trades.jsonl",
                {
                    "trade_id": 19,
                    "arm": "M4Manual",
                    "tier": "Tier200",
                    "symbol": "AAVEUSDT",
                    "side": "Short",
                    "entry_px_e8": 150 * SCALE_E8,
                    "exit_px_e8": 149 * SCALE_E8,
                    "close_ts_ns": BASE_NS + 520,
                    "hold_ns": 12_000_000_000,
                    "fee_in_e8": 0,
                    "fee_out_e8": 400_000,
                    "net_e8": 22_000_000,
                    "net_bps": 11.0,
                    "exit_reason": "ManualPositionClose",
                    "wallet_after_e8": 20_022_000_000,
                },
            )
            _append_jsonl(
                vdir / "M5_Heavy_CycleV2" / "trades.jsonl",
                {
                    "trade_id": 11,
                    "arm": "M5HeavyCycleV2",
                    "tier": "Tier200",
                    "symbol": "DOGEUSDT",
                    "side": "Short",
                    "entry_px_e8": 20_000_000,
                    "exit_px_e8": 20_040_000,
                    "close_ts_ns": BASE_NS + 550,
                    "hold_secs": 20.0,
                    "fees_e8": 200_000,
                    "net_e8": -400_000,
                    "net_bps": -10.0,
                    "exit_reason": "BreakevenDecay",
                    "wallet_after_e8": 19_999_600_000,
                },
            )
            # Ref TakeProfitSv & PruneAntiStub MUST be silenced by default DEFAULT_INCLUDE_TP_ARMS
            _append_jsonl(
                vdir / "M3_Ref" / "trades.jsonl",
                {
                    "trade_id": 12,
                    "arm": "M3Ref",
                    "tier": "Tier200",
                    "symbol": "LTCUSDT",
                    "side": "Long",
                    "entry_px_e8": 80 * SCALE_E8,
                    "exit_px_e8": 81 * SCALE_E8,
                    "close_ts_ns": BASE_NS + 575,
                    "hold_ns": 7_000_000_000,
                    "fee_in_e8": 0,
                    "fee_out_e8": 300_000,
                    "net_e8": 15_000_000,
                    "net_bps": 15.0,
                    "exit_reason": "TakeProfitSv",
                    "wallet_after_e8": 20_015_000_000,
                },
            )
            _append_jsonl(
                vdir / "M3_Ref" / "trades.jsonl",
                {
                    "trade_id": 13,
                    "arm": "M3Ref",
                    "tier": "Tier200",
                    "symbol": "ADAUSDT",
                    "side": "Long",
                    "close_ts_ns": BASE_NS + 600,
                    "net_e8": -100_000,
                    "exit_reason": "PruneAntiStub",
                    "wallet_after_e8": 20_014_900_000,
                },
            )

            # Out-of-scope Tier100 / Tier1000 / Tier2000 events & trades MUST produce ZERO alerts by default
            for idx_bad, (bad_tier, bad_sym) in enumerate(
                (("Tier100", "SUIUSDT"), ("Tier1000", "LINKUSDT"), ("Tier2000", "PENDLEUSDT"))
            ):
                _append_jsonl(
                    vdir / "M4_FortressV3" / "events.jsonl",
                    {
                        "event_type": "cycle_flush",
                        "ts_ns": BASE_NS + 1000 + idx_bad,
                        "arm": "M4FortressV3",
                        "tier": bad_tier,
                        "variant": "V2",
                        "cycle_num": 5,
                        "cycle_elapsed_secs": 90_000.0,
                        "cycle_op_gain_e8": 500_000_000,
                        "actual_red_cost_e8": 50_000_000,
                        "net_post_e8": 450_000_000,
                        "debt_paid_e8": 0,
                        "liq_debt_e8": 0,
                        "vault_transfer_e8": 225_000_000,
                        "capital_retained_e8": 225_000_000,
                        "op_wallet_after_e8": 20_225_000_000,
                        "vault_locked_after_e8": 225_000_000,
                        "reds_closed": 1,
                        "babies_spared": 0,
                        "taker_fills": 1,
                        "theta_pct": 11.0,
                        "ratio_pct": 10.0,
                        "drift_e8": 0,
                    },
                )
                _append_jsonl(
                    vdir / "M4_Ref" / "events.jsonl",
                    {
                        "event_type": "vault_sweep",
                        "ts_ns": BASE_NS + 1100 + idx_bad,
                        "arm": "M4Ref",
                        "tier": bad_tier,
                        "amount_e8": 200_000_000,
                        "op_wallet_after_e8": 20_200_000_000,
                        "vault_pending_after_e8": 0,
                        "vault_locked_after_e8": 200_000_000,
                        "phase_after": "Payback",
                    },
                )
                _append_jsonl(
                    vdir / "M5_Heavy_Ref" / "events.jsonl",
                    {
                        "event_type": "prune_action",
                        "ts_ns": BASE_NS + 1200 + idx_bad,
                        "arm": "M5HeavyRef",
                        "tier": bad_tier,
                        "symbol": bad_sym,
                        "side": "Short",
                        "rule": "Emergency",
                        "action": "chronic_taker_close",
                        "cost_e8": 100_000_000,
                        "dist_liq_pct": 10.0,
                        "mae_bps": 700.0,
                        "sinking_fund_e8": 50_000_000,
                    },
                )
                _append_jsonl(
                    vdir / "M5_Heavy_Ref" / "trades.jsonl",
                    {
                        "trade_id": 900 + idx_bad,
                        "arm": "M5HeavyRef",
                        "tier": bad_tier,
                        "symbol": bad_sym,
                        "side": "Long",
                        "entry_px_e8": 2 * SCALE_E8,
                        "exit_px_e8": 2_050_000_00,
                        "close_ts_ns": BASE_NS + 1300 + idx_bad,
                        "net_e8": 50_000_000,
                        "net_bps": 25.0,
                        "exit_reason": "TakeProfitSv",
                        "wallet_after_e8": 20_050_000_000,
                    },
                )
                _append_jsonl(
                    vdir / "M3_CycleV2" / "trades.jsonl",
                    {
                        "trade_id": 950 + idx_bad,
                        "arm": "M3CycleV2",
                        "tier": bad_tier,
                        "symbol": bad_sym,
                        "side": "Short",
                        "entry_px_e8": 1 * SCALE_E8,
                        "exit_px_e8": 1_194_500_00,
                        "close_ts_ns": BASE_NS + 1400 + idx_bad,
                        "net_e8": -5_000_000_000,
                        "exit_reason": "IsolatedLiquidation",
                        "wallet_after_e8": 15_000_000_000,
                    },
                )

            snaps = _make_snapshots(
                {
                    ("M3CycleV2", "Tier200"): {
                        "wallet_e8": 240 * SCALE_E8,
                        "unrealized_pnl_e8": 20 * SCALE_E8,
                        "vault_locked_e8": 40 * SCALE_E8,
                        "equity_mtm_e8": 999 * SCALE_E8,
                        "cycle_flush": {"variant": "V2", "vault_locked_e8": 40 * SCALE_E8},
                    },
                    ("M4FortressV3", "Tier200"): {
                        "cycle_flush": {"variant": "V2+A2.4", "liq_debt_e8": 1_500_000_000},
                    },
                }
            )
            (vdir / "latest_state.json").write_text(
                json.dumps(
                    {
                        "run_id": "v43_def",
                        "pulse_seq": 10,
                        "ts_ns": BASE_NS + 700,
                        "events_processed": 1234,
                        "global_max_abs_drift_e8": 0,
                        "snapshots": snaps,
                    }
                ),
                encoding="utf-8",
            )
            (vdir / "summary_all.json").write_text(
                json.dumps(
                    {
                        "run_id": "v43_def",
                        "global_max_abs_drift_e8": 0,
                        "arm_vaults": [],
                        "summary": {
                            "classification": "DIAGNOSTIC_ABLATION_ONLY",
                            "m_cum_ref": 344,
                            "events_total": 1300,
                            "global_max_abs_drift_e8": 0,
                            "portfolios": snaps,
                        },
                    }
                ),
                encoding="utf-8",
            )

            sent: list[str] = []
            st = tg.NotifierState()
            # Default args: tier_filter=None -> Tier200, heartbeat_secs=0.0, emit_eof_summary=False
            n = tg.poll_once(vdir, st, tg.TelegramSender(dry_run=True, sink=sent.append))
            self.assertEqual(n, 10, msg=f"expected 10 Tier200 alerts, got {n}: {sent}")
            joined = "\n".join(sent)
            for req in (
                tg.DEFAULT_TAG,
                "CycleFlushV2",
                "M3V2 | M3CycleV2 ($200 Tier200)",
                "M5V2 | M5HeavyCycleV2 ($200 Tier200)",
                "MANUAL CYCLE FLUSH (#1) | M4M | M4Manual ($200 Tier200)",
                "MANUAL POSITION CLOSE (1-a-1 | Cooldown 30m) | M4M | M4Manual ($200) | AAVEUSDT Short",
                "G_c: $20.0000",
                "debt_paid: $3.5000",
                "liq_debt: $0.5000",
                "to_vault",
                "babies_spared=3",
                "ISOLATED LIQUIDATION (-19.45% 5x) | M4F3 | M4FortressV3 ($200 Tier200) | AVAXUSDT Long",
                "LiqDebt acum: $15.0000",
                "PRUNE EMERGENCY (Nivel 2A) | M5R | M5HeavyRef ($200 Tier200) | INJUSDT Long",
                "VAULT SWEEP (Opcion A+) | M3R | M3Ref ($200 Tier200)",
                "🟢 WIN | M4F3 | M4FortressV3 ($200) | SOLUSDT Long",
                "🔴 LOSS | M5V2 | M5HeavyCycleV2 ($200) | DOGEUSDT Short",
                "META $200 -> $300 ALCANZADA | M3V2 | M3CycleV2 ($200 Tier200)",
            ):
                self.assertIn(req, joined)
            for forbidden in (
                "Tier100",
                "Tier1000",
                "Tier2000",
                "$100",
                "$1,000",
                "$2,000",
                "SUIUSDT",
                "LINKUSDT",
                "PENDLEUSDT",
                "LTCUSDT",
                "ADAUSDT",
                "PruneAntiStub",
                "HEARTBEAT",
                "RESUMEN FINAL EOF",
            ):
                self.assertNotIn(forbidden, joined)

    def test_cycle_flush_v2_alerts_all_tiers_with_explicit_all(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v43_tg_cf_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)
            cases = [
                ("M3CycleV2", "M3_CycleV2", "V2", "Tier100", 1, 90_000.0, 2_000_000_000, 150_000_000, 100_000_000, 3),
                ("M5HeavyCycleV2", "M5_Heavy_CycleV2", "V2", "Tier200", 2, 108_000.0, 3_000_000_000, 200_000_000, 50_000_000, 2),
                ("M4FortressV3", "M4_FortressV3", "V2", "Tier1000", 3, 72_000.0, 12_000_000_000, 800_000_000, 0, 1),
                ("M3CycleV2", "M3_CycleV2", "V2", "Tier2000", 4, 86_400.0, 25_000_000_000, 1_500_000_000, 250_000_000, 4),
            ]
            for idx, (arm, sub, cv, tier, cnum, el_s, g_e8, red_e8, dp_e8, sp) in enumerate(cases):
                net_post_e8 = g_e8 - red_e8
                rem_e8 = max(0, net_post_e8 - dp_e8)
                vt_e8 = rem_e8 // 2
                cap_e8 = rem_e8 - vt_e8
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
                        "cycle_op_gain_e8": g_e8,
                        "g_cycle_e8": g_e8,
                        "actual_red_cost_e8": red_e8,
                        "net_post_e8": net_post_e8,
                        "debt_paid_e8": dp_e8,
                        "liq_debt_e8": 0,
                        "vault_transfer_e8": vt_e8,
                        "capital_retained_e8": cap_e8,
                        "op_wallet_after_e8": tg.tier_w0_e8(tier) + cap_e8,
                        "vault_locked_after_e8": vt_e8,
                        "reds_closed": 2,
                        "babies_spared": sp,
                        "taker_fills": 2,
                        "theta_pct": 12.5,
                        "ratio_pct": (red_e8 / g_e8) * 100.0,
                        "drift_e8": 0,
                    },
                )

            sent_def: list[str] = []
            st_def = tg.NotifierState()
            n_def = tg.poll_once(vdir, st_def, tg.TelegramSender(dry_run=True, sink=sent_def.append))
            self.assertEqual(n_def, 1)
            self.assertIn("M5V2 | M5HeavyCycleV2", sent_def[0])
            self.assertIn("$200 Tier200", sent_def[0])
            self.assertIn("CycleFlushV2", sent_def[0])

            sent: list[str] = []
            st = tg.NotifierState()
            n = tg.poll_once(
                vdir,
                st,
                tg.TelegramSender(dry_run=True, sink=sent.append),
                heartbeat_secs=0.0,
                tier_filter=tg.parse_tier_filter("ALL"),
            )
            self.assertEqual(n, 4)
            msg_100 = next(m for m in sent if "M3V2 | M3CycleV2" in m and "$100 Tier100" in m)
            self.assertIn("CycleFlushV2", msg_100)
            self.assertIn("25.00h", msg_100)
            self.assertIn("G_c: $20.0000", msg_100)
            self.assertIn("debt_paid: $1.0000", msg_100)
            self.assertIn("50%", msg_100)
            self.assertIn("babies_spared=3 | taker=2 | drift_e8=0", msg_100)
            self.assertIn(tg.DEFAULT_TAG, msg_100)

            msg_200 = next(m for m in sent if "M5V2 | M5HeavyCycleV2" in m)
            self.assertIn("$200 Tier200", msg_200)
            self.assertIn("CycleFlushV2", msg_200)
            self.assertIn("30.00h", msg_200)

            msg_1k = next(m for m in sent if "M4F3 | M4FortressV3" in m)
            self.assertIn("$1,000 Tier1000", msg_1k)
            self.assertIn("CycleFlushV2", msg_1k)
            self.assertIn("20.00h", msg_1k)

            msg_2k = next(m for m in sent if "M3V2 | M3CycleV2" in m and "$2,000 Tier2000" in m)
            self.assertIn("CycleFlushV2", msg_2k)
            self.assertIn("24.00h", msg_2k)

    def test_isolated_liquidation_any_arm_and_cross_file_dedup(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v43_tg_liq_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)

            # Cycle arm with BOTH events.jsonl liquidation and trades.jsonl IsolatedLiquidation (same trade_id -> 1 alert)
            _append_jsonl(
                vdir / "M5_Heavy_CycleV2" / "events.jsonl",
                {
                    "event_type": "liquidation",
                    "ts_ns": BASE_NS + 100,
                    "arm": "M5HeavyCycleV2",
                    "tier": "Tier100",
                    "symbol": "DOGEUSDT",
                    "side": "Short",
                    "entry_px_e8": 20_000_000,
                    "mark_px_e8": 24_000_000,
                    "margin_lost_e8": 400_000_000,
                    "net_e8": -400_000_000,
                    "liq_debt_e8": 400_000_000,
                    "trade_id": 501,
                },
            )
            _append_jsonl(
                vdir / "M5_Heavy_CycleV2" / "trades.jsonl",
                {
                    "trade_id": 501,
                    "arm": "M5HeavyCycleV2",
                    "tier": "Tier100",
                    "symbol": "DOGEUSDT",
                    "side": "Short",
                    "entry_px_e8": 20_000_000,
                    "exit_px_e8": 24_000_000,
                    "close_ts_ns": BASE_NS + 100,
                    "net_e8": -400_000_000,
                    "exit_reason": "IsolatedLiquidation",
                    "wallet_after_e8": 9_600_000_000,
                },
            )
            # Ref arm liquidation on Tier2000 reported in trades.jsonl
            _append_jsonl(
                vdir / "M3_Ref" / "trades.jsonl",
                {
                    "trade_id": 9,
                    "arm": "M3Ref",
                    "tier": "Tier2000",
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
            n = tg.poll_once(
                vdir,
                st,
                tg.TelegramSender(dry_run=True, sink=sent.append),
                heartbeat_secs=0.0,
                tier_filter=tg.parse_tier_filter("ALL"),
            )
            self.assertEqual(n, 2)
            m3_msg = next(m for m in sent if "M3R | M3Ref" in m)
            m5_msg = next(m for m in sent if "M5V2 | M5HeavyCycleV2" in m)
            self.assertIn("ISOLATED LIQUIDATION (-19.45% 5x)", m3_msg)
            self.assertIn("$2,000 Tier2000", m3_msg)
            self.assertIn("LiqDebt acum:", m3_msg)
            self.assertIn("ISOLATED LIQUIDATION (-19.45% 5x)", m5_msg)
            self.assertIn("$100 Tier100", m5_msg)
            self.assertIn("LiqDebt acum: $4.0000", m5_msg)

    def test_prune_emergency_level_2a_2b_ref_arms_and_dedup(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v43_tg_prune_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)

            # Level 2A on M5HeavyRef (events + trades within 15s -> 1 alert)
            _append_jsonl(
                vdir / "M5_Heavy_Ref" / "events.jsonl",
                {
                    "event_type": "prune_action",
                    "ts_ns": BASE_NS + 1_000_000_000,
                    "arm": "M5HeavyRef",
                    "tier": "Tier100",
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
                vdir / "M5_Heavy_Ref" / "trades.jsonl",
                {
                    "trade_id": 20,
                    "arm": "M5HeavyRef",
                    "tier": "Tier100",
                    "symbol": "STRKUSDT",
                    "side": "Long",
                    "close_ts_ns": BASE_NS + 1_004_000_000,
                    "net_e8": -110_000_000,
                    "exit_reason": "PruneEmergency",
                    "wallet_after_e8": 9_890_000_000,
                },
            )
            # Level 2B on M4Ref + BreakevenDecay (silenced in events) + Cycle Emergency (ignored) + M3Ref fallback
            _append_jsonl(
                vdir / "M4_Ref" / "events.jsonl",
                {
                    "event_type": "prune_action",
                    "ts_ns": BASE_NS + 2_000_000_000,
                    "arm": "M4Ref",
                    "tier": "Tier1000",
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
                    "tier": "Tier1000",
                    "symbol": "LINKUSDT",
                    "side": "Long",
                    "rule": "BreakevenDecay",
                    "action": "requote_breakeven_tp",
                    "cost_e8": 0,
                },
            )
            _append_jsonl(
                vdir / "M3_CycleV2" / "events.jsonl",
                {
                    "event_type": "prune_action",
                    "ts_ns": BASE_NS + 2_700_000_000,
                    "arm": "M3CycleV2",
                    "tier": "Tier100",
                    "symbol": "ADAUSDT",
                    "side": "Long",
                    "rule": "Emergency",
                    "action": "emergency_taker_close",
                    "cost_e8": 50_000_000,
                },
            )
            _append_jsonl(
                vdir / "M3_Ref" / "trades.jsonl",
                {
                    "trade_id": 21,
                    "arm": "M3Ref",
                    "tier": "Tier2000",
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
            n = tg.poll_once(
                vdir,
                st,
                tg.TelegramSender(dry_run=True, sink=sent.append),
                heartbeat_secs=0.0,
                tier_filter=tg.parse_tier_filter("ALL"),
            )
            self.assertEqual(n, 3)
            m5_msg = next(m for m in sent if "M5R | M5HeavyRef" in m)
            m4_msg = next(m for m in sent if "M4R | M4Ref" in m)
            m3_msg = next(m for m in sent if "M3R | M3Ref" in m)
            self.assertIn("PRUNE EMERGENCY (Nivel 2A)", m5_msg)
            self.assertIn("PRUNE EMERGENCY (Nivel 2B)", m4_msg)
            self.assertIn("PRUNE EMERGENCY (Nivel 2A/2B)", m3_msg)
            joined = "\n".join(sent)
            self.assertNotIn("M3CycleV2", joined)
            self.assertNotIn("ADAUSDT", joined)
            self.assertNotIn("LINKUSDT", joined)

    def test_vault_sweep_and_goal_200_to_300_anti_double_count(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v43_tg_300_") as tmp:
            vdir = Path(tmp) / "vault"
            state_path = Path(tmp) / "state.json"
            _init_vault_dirs(vdir)

            for idx_sw, (arm, sub, phase) in enumerate(
                (
                    ("M3Ref", "M3_Ref", "Payback"),
                    ("M5HeavyRef", "M5_Heavy_Ref", "Payback"),
                    ("M4Ref", "M4_Ref", "Payback"),
                    ("M4FortressV3", "M4_FortressV3", "HouseMoney"),
                )
            ):
                _append_jsonl(
                    vdir / sub / "events.jsonl",
                    {
                        "event_type": "vault_sweep",
                        "ts_ns": BASE_NS + 100 + idx_sw,
                        "arm": arm,
                        "tier": "Tier200",
                        "amount_e8": 100_000_000,
                        "op_wallet_after_e8": 200 * SCALE_E8,
                        "vault_pending_after_e8": 0,
                        "vault_locked_after_e8": 100_000_000,
                        "phase_after": phase,
                    },
                )
            # Non-sweep CycleV2 vault_sweep event MUST be ignored
            _append_jsonl(
                vdir / "M3_CycleV2" / "events.jsonl",
                {
                    "event_type": "vault_sweep",
                    "ts_ns": BASE_NS + 150,
                    "arm": "M3CycleV2",
                    "tier": "Tier200",
                    "amount_e8": 50_000_000,
                    "op_wallet_after_e8": 200 * SCALE_E8,
                    "vault_pending_after_e8": 0,
                    "vault_locked_after_e8": 50_000_000,
                    "phase_after": "Payback",
                },
            )

            # Pulse 1: Op=$239 + uPnL=$20 + VL=$40 = $299.00, poisoned equity_mtm_e8=$999 -> MUST NOT trigger $300!
            snaps_299 = _make_snapshots(
                {
                    ("M3CycleV2", "Tier200"): {
                        "wallet_e8": 239 * SCALE_E8,
                        "unrealized_pnl_e8": 20 * SCALE_E8,
                        "vault_locked_e8": 40 * SCALE_E8,
                        "equity_mtm_e8": 999 * SCALE_E8,
                        "cycle_flush": {"variant": "V2", "vault_locked_e8": 40 * SCALE_E8},
                    }
                }
            )
            (vdir / "latest_state.json").write_text(
                json.dumps(
                    {
                        "run_id": "v43_300",
                        "pulse_seq": 1,
                        "ts_ns": BASE_NS + 200,
                        "events_processed": 10,
                        "global_max_abs_drift_e8": 0,
                        "snapshots": snaps_299,
                    }
                ),
                encoding="utf-8",
            )

            sent: list[str] = []
            st = tg.NotifierState()
            n1 = tg.poll_once(vdir, st, tg.TelegramSender(dry_run=True, sink=sent.append))
            self.assertEqual(n1, 4)
            for msg in sent:
                self.assertIn("VAULT SWEEP", msg)
                self.assertNotIn("META $200 -> $300", msg)
                self.assertNotIn("M3CycleV2", msg)
            joined_sw = "\n".join(sent)
            for arm_lbl in ("M3R | M3Ref", "M5R | M5HeavyRef", "M4R | M4Ref", "M4F3 | M4FortressV3"):
                self.assertIn(arm_lbl, joined_sw)

            # Pulse 2: Op=$240 + uPnL=$20 + VL=$40 = $300.00 exact (even with poisoned equity_mtm_e8=$999) -> triggers ONCE
            snaps_300 = _make_snapshots(
                {
                    ("M3CycleV2", "Tier200"): {
                        "wallet_e8": 240 * SCALE_E8,
                        "unrealized_pnl_e8": 20 * SCALE_E8,
                        "vault_locked_e8": 40 * SCALE_E8,
                        "equity_mtm_e8": 999 * SCALE_E8,
                        "cycle_flush": {"variant": "V2", "vault_locked_e8": 40 * SCALE_E8},
                    }
                }
            )
            (vdir / "latest_state.json").write_text(
                json.dumps(
                    {
                        "run_id": "v43_300",
                        "pulse_seq": 2,
                        "ts_ns": BASE_NS + 300,
                        "events_processed": 20,
                        "global_max_abs_drift_e8": 0,
                        "snapshots": snaps_300,
                    }
                ),
                encoding="utf-8",
            )
            n2 = tg.poll_once(vdir, st, tg.TelegramSender(dry_run=True, sink=sent.append))
            self.assertEqual(n2, 1)
            self.assertIn("META $200 -> $300 ALCANZADA", sent[4])
            self.assertIn("M3V2 | M3CycleV2", sent[4])
            self.assertIn("$300.0000", sent[4])
            self.assertIn("M3CycleV2", st.hit_300_arms)
            st.save_atomic(state_path)

            # Pulse 3 after state reload ($312) -> does NOT re-trigger for M3CycleV2
            snaps_312 = _make_snapshots(
                {
                    ("M3CycleV2", "Tier200"): {
                        "wallet_e8": 250 * SCALE_E8,
                        "unrealized_pnl_e8": 22 * SCALE_E8,
                        "vault_locked_e8": 40 * SCALE_E8,
                        "equity_mtm_e8": 312 * SCALE_E8,
                        "cycle_flush": {"variant": "V2", "vault_locked_e8": 40 * SCALE_E8},
                    }
                }
            )
            (vdir / "latest_state.json").write_text(
                json.dumps(
                    {
                        "run_id": "v43_300",
                        "pulse_seq": 3,
                        "ts_ns": BASE_NS + 400,
                        "events_processed": 30,
                        "global_max_abs_drift_e8": 0,
                        "snapshots": snaps_312,
                    }
                ),
                encoding="utf-8",
            )
            st_reloaded = tg.NotifierState.load(state_path)
            n3 = tg.poll_once(vdir, st_reloaded, tg.TelegramSender(dry_run=True, sink=sent.append))
            self.assertEqual(n3, 0)

    def test_include_tp_arm_all_and_none_plus_tp_tier_decoupled_from_criticals(self) -> None:
        all_16 = {arm for arm, *_ in tg.V4_ARMS}
        self.assertEqual(len(all_16), 16)
        self.assertEqual(tg.parse_arm_set("ALL"), all_16)
        self.assertEqual(tg.parse_arm_set("NONE"), set())
        args_a = tg.parse_args(["--include-tp-arm", "ALL", "--tp-tier", "Tier100"])
        args_b = tg.parse_args(["--include-tp-arms", "NONE", "--tp-tier", "Tier100"])
        self.assertEqual(args_a.include_tp_arm, "ALL")
        self.assertEqual(args_b.include_tp_arm, "NONE")

        expected_short = {
            "M3Ref": "M3R",
            "M3CycleV2": "M3V2",
            "M3TargetV3": "M3V3",
            "M3Target01": "M3T1",
            "M3Manual": "M3M",
            "M5HeavyRef": "M5R",
            "M5HeavyCycleV2": "M5V2",
            "M5HeavyTargetV3": "M5V3",
            "M5HeavyTarget01": "M5T1",
            "M5Manual": "M5M",
            "M4Ref": "M4R",
            "M4FortressV3": "M4F3",
            "M4TargetV3": "M4V3",
            "M4TargetV4": "M4V4",
            "M4Target01": "M4T1",
            "M4Manual": "M4M",
        }

        with tempfile.TemporaryDirectory(prefix="v43_tg_all100_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)
            snaps = _make_snapshots(
                {
                    ("M3CycleV2", "Tier100"): {
                        "wallet_e8": 10_023_800_000,
                        "unrealized_pnl_e8": -14_200_000,
                        "vault_locked_e8": 0,
                        "equity_mtm_e8": 10_009_600_000,
                        "realized_net_e8": 2_380_000,
                    }
                }
            )
            (vdir / "latest_state.json").write_text(
                json.dumps(
                    {
                        "run_id": "v43_live100",
                        "pulse_seq": 5,
                        "ts_ns": BASE_NS,
                        "events_processed": 500,
                        "global_max_abs_drift_e8": 0,
                        "snapshots": snaps,
                    }
                ),
                encoding="utf-8",
            )

            tid_seq = 1
            for arm, sub, _, _, _ in tg.V4_ARMS:
                for tier, w_e8 in (
                    ("Tier100", 10_023_800_000),
                    ("Tier200", 20_050_000_000),
                    ("Tier1000", 100_100_000_000),
                    ("Tier2000", 200_500_000_000),
                ):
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
                        "tier": "Tier100",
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
                        "wallet_after_e8": 9_999_600_000,
                    },
                )
                tid_seq += 1
                _append_jsonl(
                    vdir / sub / "trades.jsonl",
                    {
                        "trade_id": tid_seq,
                        "arm": arm,
                        "tier": "Tier100",
                        "symbol": "XRPUSDT",
                        "side": "Short",
                        "close_ts_ns": BASE_NS + tid_seq * 100,
                        "net_e8": -100_000,
                        "exit_reason": "PruneAntiStub",
                        "wallet_after_e8": 9_999_500_000,
                    },
                )
                tid_seq += 1

            # Critical alerts on Tier200 / Tier1000 / Tier2000 still fire when tier_filter=ALL
            _append_jsonl(
                vdir / "M5_Heavy_CycleV2" / "events.jsonl",
                {
                    "event_type": "cycle_flush",
                    "ts_ns": BASE_NS + 90_000,
                    "arm": "M5HeavyCycleV2",
                    "tier": "Tier1000",
                    "variant": "V2",
                    "cycle_num": 2,
                    "cycle_elapsed_secs": 90_000.0,
                    "cycle_op_gain_e8": 1_000_000_000,
                    "actual_red_cost_e8": 100_000_000,
                    "net_post_e8": 900_000_000,
                    "debt_paid_e8": 0,
                    "liq_debt_e8": 0,
                    "vault_transfer_e8": 450_000_000,
                    "capital_retained_e8": 450_000_000,
                    "op_wallet_after_e8": 100_450_000_000,
                    "vault_locked_after_e8": 450_000_000,
                    "reds_closed": 1,
                    "babies_spared": 2,
                    "taker_fills": 0,
                    "theta_pct": 12.0,
                    "ratio_pct": 10.0,
                    "drift_e8": 0,
                },
            )
            _append_jsonl(
                vdir / "M5_Heavy_Ref" / "trades.jsonl",
                {
                    "trade_id": 9991,
                    "arm": "M5HeavyRef",
                    "tier": "Tier2000",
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
                    "tier": "Tier200",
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
                tp_tier="Tier100",
            )
            # 13 non-Target01 WIN (Tier100) + 13 non-Target01 LOSS (Tier100) + 3 criticals = 29 (3 Target01 silently suppressed)
            self.assertEqual(n, 29)

            trade_msgs = [m for m in sent if ("🟢 WIN |" in m or "🔴 LOSS |" in m)]
            self.assertEqual(len(trade_msgs), 26)
            for arm, short in expected_short.items():
                if arm in tg.SILENCED_TARGET01_ARMS:
                    self.assertFalse(
                        any(arm in m or f"| {short} |" in m for m in sent),
                        f"SILENCED Target01 arm {arm} leaked alert",
                    )
                    continue
                self.assertTrue(
                    any(f"🟢 WIN | {short} | {arm} ($100) | EDENUSDT Short" in m for m in trade_msgs),
                    f"missing Tier100 WIN short label for {arm}",
                )
                self.assertTrue(
                    any(f"🔴 LOSS | {short} | {arm} ($100) | DOGEUSDT Long" in m for m in trade_msgs),
                    f"missing Tier100 LOSS short label for {arm}",
                )
            for m in trade_msgs:
                for other_usd in ("($200)", "($1,000)", "($2,000)"):
                    self.assertNotIn(other_usd, m)
                self.assertNotIn("PruneAntiStub", m)
                self.assertNotIn("XRPUSDT", m)
                self.assertIn("Wallet: ", m)
                self.assertIn(" | Vault: ", m)
                self.assertIn(" | Neto: ", m)
                self.assertIn("uPnL: ", m)
                self.assertIn(" | MTM: ", m)

            m3v2_win = next(m for m in trade_msgs if "🟢 WIN | M3V2 | M3CycleV2 ($100) | EDENUSDT Short" in m)
            self.assertEqual(
                m3v2_win.splitlines(),
                [
                    tg.DEFAULT_TAG,
                    "🟢 WIN | M3V2 | M3CycleV2 ($100) | EDENUSDT Short",
                    "Entry: 0.10000 -> Exit: 0.09988 (+12.00 bps)",
                    "Neto: +$0.0238 | Fees: $0.0042 | Hold: 12.3s",
                    "Wallet: $100.2380 | Vault: $0.0000 | Neto: +$0.0238",
                    "uPnL: -$0.1420 (-0.14%) | MTM: $100.0960 (+0.10%)",
                ],
            )
            self.assertTrue(any("CYCLE FLUSH (CycleFlushV2 #2)" in m and "$1,000 Tier1000" in m for m in sent))
            self.assertTrue(any("ISOLATED LIQUIDATION" in m and "$2,000 Tier2000" in m for m in sent))
            self.assertTrue(any("PRUNE EMERGENCY" in m and "$200 Tier200" in m for m in sent))

            # Verify --include-tp-arm NONE silences TakeProfitSv & BreakevenDecay
            _append_jsonl(
                vdir / "M3_Ref" / "trades.jsonl",
                {
                    "trade_id": 9999,
                    "arm": "M3Ref",
                    "tier": "Tier100",
                    "symbol": "SOLUSDT",
                    "side": "Long",
                    "entry_px_e8": 100 * SCALE_E8,
                    "exit_px_e8": 101 * SCALE_E8,
                    "close_ts_ns": BASE_NS + 100_000,
                    "net_e8": 5_000_000,
                    "net_bps": 5.0,
                    "exit_reason": "TakeProfitSv",
                    "wallet_after_e8": 10_028_800_000,
                },
            )
            sent_none: list[str] = []
            self.assertEqual(
                tg.poll_once(
                    vdir,
                    st,
                    tg.TelegramSender(dry_run=True, sink=sent_none.append),
                    include_tp_arms=tg.parse_arm_set("NONE"),
                ),
                0,
            )

    def test_trade_alert_anti_double_count_compound_and_offset_resume(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v43_tg_dc_off_") as tmp:
            vdir = Path(tmp) / "vault"
            state_path = Path(tmp) / "v4_tg_state.json"
            _init_vault_dirs(vdir)

            # Poisoned equity_mtm_e8 ($999) MUST be ignored
            # OpWallet = $230, VaultLocked = $20, uPnL = -$10, compound_e8 = $50 -> w_op = $250
            # uPnL % cap = -10 / 250 = -4.00% | E_total_MTM = 230 - 10 + 20 = $240.0000 (+20.00%) | Neto = 230 + 20 - 200 = +$50.0000
            snaps = _make_snapshots(
                {
                    ("M5HeavyCycleV2", "Tier200"): {
                        "wallet_e8": 230 * SCALE_E8,
                        "unrealized_pnl_e8": -10 * SCALE_E8,
                        "equity_mtm_e8": 999 * SCALE_E8,
                        "cycle_flush": {"variant": "V2", "vault_locked_e8": 20 * SCALE_E8, "compound_e8": 50 * SCALE_E8},
                    }
                }
            )
            (vdir / "latest_state.json").write_text(
                json.dumps(
                    {
                        "run_id": "v43_dc",
                        "pulse_seq": 12,
                        "ts_ns": BASE_NS,
                        "events_processed": 1200,
                        "global_max_abs_drift_e8": 0,
                        "snapshots": snaps,
                    }
                ),
                encoding="utf-8",
            )
            _append_jsonl(
                vdir / "M5_Heavy_CycleV2" / "regime_1m.jsonl",
                {
                    "pulse_seq": 12,
                    "ts_ns": BASE_NS,
                    "arm": "M5HeavyCycleV2",
                    "tiers": [
                        {
                            "tier": "Tier200",
                            "wallet_e8": 230 * SCALE_E8,
                            "upnl_e8": -10 * SCALE_E8,
                            "vault_locked_e8": 20 * SCALE_E8,
                            "compound_e8": 50 * SCALE_E8,
                        }
                    ],
                },
            )
            _append_jsonl(
                vdir / "M5_Heavy_CycleV2" / "trades.jsonl",
                {
                    "trade_id": 1,
                    "arm": "M5HeavyCycleV2",
                    "tier": "Tier200",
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
                    "wallet_after_e8": 230 * SCALE_E8,
                },
            )

            # Pass 1 with NONE advances trade cursor without emitting
            st1 = tg.NotifierState.load(state_path)
            sent1: list[str] = []
            self.assertEqual(
                tg.poll_once(
                    vdir,
                    st1,
                    tg.TelegramSender(dry_run=True, sink=sent1.append),
                    include_tp_arms=set(),
                ),
                0,
            )
            st1.save_atomic(state_path)

            # Pass 2: enable ALL on existing state -> historical trade #1 MUST NOT re-send
            st2 = tg.NotifierState.load(state_path)
            sent2: list[str] = []
            self.assertEqual(
                tg.poll_once(
                    vdir,
                    st2,
                    tg.TelegramSender(dry_run=True, sink=sent2.append),
                    include_tp_arms=tg.parse_arm_set("ALL"),
                    tp_tier="Tier200",
                ),
                0,
            )

            # Pass 3: append trade #2 -> fires once with exact non-double-counted 5 metrics
            _append_jsonl(
                vdir / "M5_Heavy_CycleV2" / "trades.jsonl",
                {
                    "trade_id": 2,
                    "arm": "M5HeavyCycleV2",
                    "tier": "Tier200",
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
                    "wallet_after_e8": 230 * SCALE_E8,
                },
            )
            n3 = tg.poll_once(
                vdir,
                st2,
                tg.TelegramSender(dry_run=True, sink=sent2.append),
                include_tp_arms=tg.parse_arm_set("ALL"),
                tp_tier="Tier200",
            )
            self.assertEqual(n3, 1)
            self.assertIn("🟢 WIN | M5V2 | M5HeavyCycleV2 ($200) | AAVEUSDT Long", sent2[0])
            self.assertIn("Wallet: $230.0000 | Vault: $20.0000 | Neto: +$50.0000", sent2[0])
            self.assertIn("uPnL: -$10.0000 (-4.00%) | MTM: $240.0000 (+20.00%)", sent2[0])

            # Cold-start fallback without latest_state.json / regime_1m.jsonl / summary_all.json (M4FortressV3 is in default DEFAULT_INCLUDE_TP_ARMS)
            cold_dir = Path(tmp) / "cold_vault"
            _init_vault_dirs(cold_dir)
            _append_jsonl(
                cold_dir / "M4_FortressV3" / "trades.jsonl",
                {
                    "trade_id": 1,
                    "arm": "M4FortressV3",
                    "tier": "Tier200",
                    "symbol": "SOLUSDT",
                    "side": "Long",
                    "entry_px_e8": 100 * SCALE_E8,
                    "exit_px_e8": 100_120_000_00,
                    "close_ts_ns": BASE_NS + 5,
                    "hold_secs": 5.0,
                    "fees_e8": 120_000,
                    "net_e8": 3_360_000,
                    "net_bps": 11.96,
                    "exit_reason": "TakeProfitSv",
                    "wallet_after_e8": 20_003_360_000,
                },
            )
            cold_sent: list[str] = []
            self.assertEqual(
                tg.poll_once(
                    cold_dir,
                    tg.NotifierState(),
                    tg.TelegramSender(dry_run=True, sink=cold_sent.append),
                ),
                1,
            )
            self.assertIn("🟢 WIN | M4F3 | M4FortressV3 ($200) | SOLUSDT Long", cold_sent[0])
            self.assertIn("Wallet: $200.0336 | Vault: $0.0000 | Neto: +$0.0336", cold_sent[0])
            self.assertIn("uPnL: +$0.0000 (+0.00%) | MTM: $200.0336 (+0.02%)", cold_sent[0])

    def test_fortress_v3_alerts_tier200_isolation_and_slot_veto_ignored(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v43_tg_f3_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)

            # Tier200 alerts for M4FortressV3 + slot_veto_signal/flight_blackbox_60s/shield_veto_signal noise + Tier100 leak guard
            _append_jsonl(
                vdir / "M4_FortressV3" / "events.jsonl",
                {"event_type": "slot_veto_signal", "ts_ns": BASE_NS + 5, "arm": "M4FortressV3", "tier": "Tier200", "symbol": "LINKUSDT"},
            )
            _append_jsonl(
                vdir / "M4_FortressV3" / "events.jsonl",
                {"event_type": "flight_blackbox_60s", "ts_ns": BASE_NS + 6, "arm": "M4FortressV3", "tier": "Tier200", "symbol": "LINKUSDT", "samples": []},
            )
            _append_jsonl(
                vdir / "M4_FortressV3" / "events.jsonl",
                {"event_type": "shield_veto_signal", "ts_ns": BASE_NS + 7, "arm": "M4FortressV3", "tier": "Tier200", "symbol": "LINKUSDT", "layer": "storm_shield"},
            )
            _append_jsonl(
                vdir / "M4_FortressV3" / "events.jsonl",
                {
                    "event_type": "cycle_flush", "ts_ns": BASE_NS + 100, "arm": "M4FortressV3", "tier": "Tier200",
                    "variant": "V2", "cycle_num": 1, "cycle_elapsed_secs": 90_000.0,
                    "cycle_op_gain_e8": 1_500_000_000, "actual_red_cost_e8": 100_000_000, "net_post_e8": 1_400_000_000,
                    "debt_paid_e8": 0, "liq_debt_e8": 0, "vault_transfer_e8": 700_000_000,
                    "capital_retained_e8": 700_000_000, "op_wallet_after_e8": 20_700_000_000,
                    "vault_locked_after_e8": 700_000_000, "reds_closed": 1, "babies_spared": 2,
                    "taker_fills": 1, "theta_pct": 11.0, "ratio_pct": 6.67, "drift_e8": 0,
                },
            )
            _append_jsonl(
                vdir / "M4_FortressV3" / "events.jsonl",
                {
                    "event_type": "vault_sweep", "ts_ns": BASE_NS + 150, "arm": "M4FortressV3", "tier": "Tier200",
                    "amount_e8": 100_000_000, "op_wallet_after_e8": 20_700_000_000,
                    "vault_pending_after_e8": 0, "vault_locked_after_e8": 800_000_000, "phase_after": "HouseMoney",
                },
            )
            _append_jsonl(
                vdir / "M4_FortressV3" / "trades.jsonl",
                {
                    "trade_id": 301, "arm": "M4FortressV3", "tier": "Tier200", "symbol": "AAVEUSDT", "side": "Long",
                    "entry_px_e8": 150 * SCALE_E8, "exit_px_e8": 151 * SCALE_E8, "close_ts_ns": BASE_NS + 200,
                    "hold_ns": 10_000_000_000, "fee_in_e8": 0, "fee_out_e8": 400_000,
                    "net_e8": 20_000_000, "net_bps": 15.0, "exit_reason": "TakeProfitSv", "wallet_after_e8": 20_020_000_000,
                },
            )
            _append_jsonl(
                vdir / "M4_FortressV3" / "trades.jsonl",
                {
                    "trade_id": 302, "arm": "M4FortressV3", "tier": "Tier200", "symbol": "STRKUSDT", "side": "Short",
                    "entry_px_e8": 1 * SCALE_E8, "exit_px_e8": 1_200_000_00, "close_ts_ns": BASE_NS + 300,
                    "net_e8": -1_000_000_000, "exit_reason": "IsolatedLiquidation", "wallet_after_e8": 19_020_000_000,
                },
            )
            # Ref TP MUST be silenced under DEFAULT_INCLUDE_TP_ARMS
            _append_jsonl(
                vdir / "M3_Ref" / "trades.jsonl",
                {
                    "trade_id": 303, "arm": "M3Ref", "tier": "Tier200", "symbol": "LTCUSDT", "side": "Long",
                    "entry_px_e8": 5 * SCALE_E8, "exit_px_e8": 5_050_000_00, "close_ts_ns": BASE_NS + 350,
                    "net_e8": 10_000_000, "net_bps": 10.0, "exit_reason": "TakeProfitSv", "wallet_after_e8": 20_010_000_000,
                },
            )
            # Tier100 Fortress MUST be silenced under strict Tier200
            _append_jsonl(
                vdir / "M4_FortressV3" / "trades.jsonl",
                {
                    "trade_id": 304, "arm": "M4FortressV3", "tier": "Tier100", "symbol": "SUIUSDT", "side": "Long",
                    "entry_px_e8": 10 * SCALE_E8, "exit_px_e8": 11 * SCALE_E8, "close_ts_ns": BASE_NS + 400,
                    "net_e8": 50_000_000, "net_bps": 10.0, "exit_reason": "TakeProfitSv", "wallet_after_e8": 10_050_000_000,
                },
            )
            snaps = _make_snapshots(
                {
                    ("M4FortressV3", "Tier200"): {
                        "wallet_e8": 260 * SCALE_E8, "unrealized_pnl_e8": 10 * SCALE_E8,
                        "vault_locked_e8": 30 * SCALE_E8, "equity_mtm_e8": 300 * SCALE_E8,
                        "cycle_flush": {"variant": "V2+A2.4", "vault_locked_e8": 30 * SCALE_E8},
                    }
                }
            )
            (vdir / "latest_state.json").write_text(
                json.dumps({"run_id": "v43_f3", "pulse_seq": 3, "ts_ns": BASE_NS + 500, "events_processed": 100, "global_max_abs_drift_e8": 0, "snapshots": snaps}),
                encoding="utf-8",
            )

            sent: list[str] = []
            st = tg.NotifierState()
            n = tg.poll_once(
                vdir,
                st,
                tg.TelegramSender(dry_run=True, sink=sent.append),
                tier_filter=tg.parse_tier_filter("Tier200"),
                include_tp_arms=tg.parse_arm_set(tg.DEFAULT_INCLUDE_TP_ARMS),
                tp_tier="Tier200",
            )
            self.assertEqual(n, 5, msg=f"expected 5 Fortress V3 Tier200 alerts, got {n}: {sent}")
            joined = "\n".join(sent)
            self.assertIn("CYCLE FLUSH (CycleFlushV2 #1) | M4F3 | M4FortressV3", joined)
            self.assertIn("VAULT SWEEP (Opcion A+) | M4F3 | M4FortressV3", joined)
            self.assertIn("🟢 WIN | M4F3 | M4FortressV3 ($200) | AAVEUSDT Long", joined)
            self.assertIn("ISOLATED LIQUIDATION (-19.45% 5x) | M4F3 | M4FortressV3 ($200 Tier200) | STRKUSDT Short", joined)
            self.assertIn("META $200 -> $300 ALCANZADA | M4F3 | M4FortressV3 ($200 Tier200)", joined)
            for forbidden in ("M3Ref", "Tier100", "SUIUSDT", "LTCUSDT", "LINKUSDT", "slot_veto_signal", "flight_blackbox_60s", "shield_veto_signal"):
                self.assertNotIn(forbidden, joined)

    def test_heartbeat_and_eof_summary_opt_in_16_arms_dm3_dm5_dm4(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v43_tg_hb_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)
            overrides = {
                ("M3Ref", "Tier100"): {"wallet_e8": 101 * SCALE_E8, "vault_locked_e8": 0},
                ("M3CycleV2", "Tier100"): {"wallet_e8": 103 * SCALE_E8, "vault_locked_e8": 1 * SCALE_E8, "cycle_flush": {"variant": "V2", "vault_locked_e8": 1 * SCALE_E8, "cycle_state": "WATCHING", "cycle_elapsed_h": 28.0, "ratio_pct": 11.2, "theta_pct": 15.0, "cycles_completed": 1}},
                ("M5HeavyRef", "Tier100"): {"wallet_e8": 101 * SCALE_E8, "vault_locked_e8": 1 * SCALE_E8},
                ("M5HeavyCycleV2", "Tier100"): {"wallet_e8": 104 * SCALE_E8, "vault_locked_e8": 2 * SCALE_E8, "cycle_flush": {"variant": "V2", "vault_locked_e8": 2 * SCALE_E8}},
                ("M4Ref", "Tier100"): {"wallet_e8": 100 * SCALE_E8, "vault_locked_e8": 0},
                ("M4FortressV3", "Tier100"): {"wallet_e8": 104 * SCALE_E8, "unrealized_pnl_e8": 1 * SCALE_E8, "vault_locked_e8": 2 * SCALE_E8, "cycle_flush": {"variant": "V2+A2.4", "vault_locked_e8": 2 * SCALE_E8}},
                ("M4Manual", "Tier100"): {"wallet_e8": 103 * SCALE_E8, "vault_locked_e8": 1 * SCALE_E8, "cycle_flush": {"variant": "Manual", "vault_locked_e8": 1 * SCALE_E8}},
            }
            snaps = _make_snapshots(overrides)
            (vdir / "latest_state.json").write_text(
                json.dumps(
                    {
                        "run_id": "v43_hb",
                        "pulse_seq": 40,
                        "ts_ns": BASE_NS,
                        "events_processed": 9999,
                        "global_max_abs_drift_e8": 0,
                        "snapshots": snaps,
                    }
                ),
                encoding="utf-8",
            )

            # Default heartbeat_secs=0.0 produces 0 summaries
            sent_zero: list[str] = []
            st_zero = tg.NotifierState()
            self.assertEqual(
                tg.poll_once(vdir, st_zero, tg.TelegramSender(dry_run=True, sink=sent_zero.append), heartbeat_secs=0.0, now_ts=100_000.0),
                0,
            )

            sent: list[str] = []
            st = tg.NotifierState()
            sender = tg.TelegramSender(dry_run=True, sink=sent.append)

            # Opt-in heartbeat fires immediately (last_heartbeat_ts=0) for ALL tiers (chunked if > MAX_TELEGRAM_CHARS)
            n_hb = tg.poll_once(
                vdir,
                st,
                sender,
                heartbeat_secs=14400.0,
                tier_filter=tg.parse_tier_filter("ALL"),
                now_ts=100_000.0,
            )
            self.assertGreaterEqual(n_hb, 1)
            self.assertLessEqual(n_hb, 4)
            for chunk in sent[-n_hb:]:
                self.assertLessEqual(len(chunk), tg.MAX_TELEGRAM_CHARS)
            hb = "\n".join(sent[-n_hb:])
            self.assertIn("HEARTBEAT", hb)
            for _, _, short, _, _ in tg.V4_ARMS:
                self.assertIn(short, hb)
            for tier_hdr in ("[$100 Tier100]", "[$200 Tier200]", "[$1,000 Tier1000]", "[$2,000 Tier2000]"):
                self.assertIn(tier_hdr, hb)
            for grp in ("dM3:", "dM5:", "dM4:", "dRef:"):
                self.assertIn(grp, hb)
            self.assertNotIn("dM1:", hb)
            self.assertLess(hb.index("dM3:"), hb.index("dM5:"))
            self.assertLess(hb.index("dM5:"), hb.index("dM4:"))
            self.assertLess(hb.index("dM4:"), hb.index("dRef:"))
            for lbl in (
                "M3CycleV2-M3Ref=+$3.00",
                "M5HeavyCycleV2-M5HeavyRef=+$4.00",
                "M5HeavyCycleV2-M3CycleV2=+$2.00",
                "M5HeavyRef-M3Ref=+$1.00",
                "M4FortressV3-M4Ref=+$7.00",
                "M4FortressV3-M3CycleV2=+$3.00",
                "M4Manual-M4Ref=+$4.00",
                "M4Manual-M4FortressV3=-$3.00",
                "M4Ref-M3Ref=-$1.00",
            ):
                self.assertIn(lbl, hb)

            self.assertEqual(
                tg.poll_once(vdir, st, sender, heartbeat_secs=14400.0, tier_filter=tg.parse_tier_filter("ALL"), now_ts=114_399.0),
                0,
            )
            n_hb2 = tg.poll_once(
                vdir, st, sender, heartbeat_secs=14400.0, tier_filter=tg.parse_tier_filter("ALL"), now_ts=114_400.0
            )
            self.assertGreaterEqual(n_hb2, 1)
            self.assertLessEqual(n_hb2, 4)

            # summary_all.json with emit_eof_summary=False emits 0 EOF summaries
            (vdir / "summary_all.json").write_text(
                json.dumps(
                    {
                        "run_id": "v43_hb",
                        "global_max_abs_drift_e8": 0,
                        "arm_vaults": [],
                        "summary": {
                            "classification": "DIAGNOSTIC_ABLATION_ONLY",
                            "m_cum_ref": 344,
                            "events_total": 9999,
                            "global_max_abs_drift_e8": 0,
                            "portfolios": snaps,
                        },
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(
                tg.poll_once(
                    vdir,
                    st,
                    sender,
                    heartbeat_secs=14400.0,
                    tier_filter=tg.parse_tier_filter("ALL"),
                    emit_eof_summary=False,
                    now_ts=130_000.0,
                ),
                0,
            )

            # Explicit emit_eof_summary=True fires ONCE with M_cum=339 and suppresses subsequent heartbeats
            n_eof = tg.poll_once(
                vdir,
                st,
                sender,
                heartbeat_secs=14400.0,
                tier_filter=tg.parse_tier_filter("ALL"),
                emit_eof_summary=True,
                now_ts=130_500.0,
            )
            self.assertGreaterEqual(n_eof, 1)
            self.assertLessEqual(n_eof, 4)
            eof_msg = "\n".join(sent[-n_eof:])
            self.assertIn("RESUMEN FINAL EOF", eof_msg)
            self.assertIn("M_cum=344", eof_msg)
            self.assertEqual(
                tg.poll_once(
                    vdir,
                    st,
                    sender,
                    heartbeat_secs=14400.0,
                    tier_filter=tg.parse_tier_filter("ALL"),
                    emit_eof_summary=True,
                    now_ts=160_000.0,
                ),
                0,
            )

    def test_restart_dedup_state_persistence_http429_redaction_and_cli_modes(self) -> None:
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

        with tempfile.TemporaryDirectory(prefix="v43_tg_cli_") as tmp:
            vdir = Path(tmp) / "vault"
            st_file = Path(tmp) / "state.json"
            _init_vault_dirs(vdir)
            _append_jsonl(
                vdir / "M3_CycleV2" / "events.jsonl",
                {
                    "event_type": "cycle_flush",
                    "ts_ns": BASE_NS + 1,
                    "arm": "M3CycleV2",
                    "tier": "Tier200",
                    "variant": "V2",
                    "cycle_num": 1,
                    "cycle_elapsed_secs": 86_400.0,
                    "cycle_op_gain_e8": 500_000_000,
                    "actual_red_cost_e8": 0,
                    "net_post_e8": 500_000_000,
                    "debt_paid_e8": 0,
                    "liq_debt_e8": 0,
                    "vault_transfer_e8": 250_000_000,
                    "capital_retained_e8": 250_000_000,
                    "op_wallet_after_e8": 20_250_000_000,
                    "vault_locked_after_e8": 250_000_000,
                    "reds_closed": 0,
                    "babies_spared": 0,
                    "taker_fills": 0,
                    "theta_pct": 10.0,
                    "ratio_pct": 0.0,
                    "drift_e8": 0,
                },
            )
            _append_jsonl(
                vdir / "M3_CycleV2" / "events.jsonl",
                {
                    "event_type": "cycle_flush",
                    "ts_ns": BASE_NS + 2,
                    "arm": "M3CycleV2",
                    "tier": "Tier2000",
                    "variant": "V2",
                    "cycle_num": 1,
                    "cycle_elapsed_secs": 86_400.0,
                    "cycle_op_gain_e8": 5_000_000_000,
                    "actual_red_cost_e8": 0,
                    "net_post_e8": 5_000_000_000,
                    "debt_paid_e8": 0,
                    "liq_debt_e8": 0,
                    "vault_transfer_e8": 2_500_000_000,
                    "capital_retained_e8": 2_500_000_000,
                    "op_wallet_after_e8": 202_500_000_000,
                    "vault_locked_after_e8": 2_500_000_000,
                    "reds_closed": 0,
                    "babies_spared": 0,
                    "taker_fills": 0,
                    "theta_pct": 10.0,
                    "ratio_pct": 0.0,
                    "drift_e8": 0,
                },
            )
            snaps = _make_snapshots()
            (vdir / "summary_all.json").write_text(
                json.dumps(
                    {
                        "run_id": "v43_cli",
                        "global_max_abs_drift_e8": 0,
                        "arm_vaults": [],
                        "summary": {"classification": "DIAGNOSTIC_ABLATION_ONLY", "m_cum_ref": 344, "events_total": 50, "global_max_abs_drift_e8": 0, "portfolios": snaps},
                    }
                ),
                encoding="utf-8",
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

            # Default dry-run once: Tier200 only, 0 Tier100/2000 leaks, 0 EOF summary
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
            self.assertIn("CYCLE FLUSH (CycleFlushV2 #1)", res_dry1.stdout)
            self.assertIn("M3V2 | M3CycleV2", res_dry1.stdout)
            self.assertIn("$200 Tier200", res_dry1.stdout)
            self.assertNotIn("Tier2000", res_dry1.stdout)
            self.assertNotIn("RESUMEN FINAL EOF", res_dry1.stdout)
            self.assertTrue(st_file.is_file())

            # Pass 2: 0 duplicates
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

            # Explicit --eof-summary --tiers ALL emits EOF summary with M_cum=339 and dM3/dM5/dM4/dRef once
            res_eof = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS_DIR / "vortex_alfa4_telegram.py"), "--vault-dir", str(vdir), "--state-file", str(st_file), "--tiers", "ALL", "--eof-summary", "--dry-run", "--once"],
                cwd=str(REPO_ROOT),
                env=env_clean,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(res_eof.returncode, 0, msg=res_eof.stderr)
            self.assertIn("RESUMEN FINAL EOF", res_eof.stdout)
            self.assertIn("M_cum=344", res_eof.stdout)
            self.assertIn("dM3:", res_eof.stdout)
            self.assertIn("dM5:", res_eof.stdout)
            self.assertIn("dM4:", res_eof.stdout)
            self.assertIn("dRef:", res_eof.stdout)
            self.assertNotIn("dM1:", res_eof.stdout)

    def test_target_v3_v4_manual_and_dir_drift_alerts_tier200(self) -> None:
        with tempfile.TemporaryDirectory(prefix="v43_tg_target_") as tmp:
            vdir = Path(tmp) / "vault"
            _init_vault_dirs(vdir)
            _append_jsonl(
                vdir / "M3_TargetV3" / "events.jsonl",
                {
                    "event_type": "cycle_flush",
                    "ts_ns": BASE_NS + 100,
                    "arm": "M3TargetV3",
                    "tier": "Tier200",
                    "variant": "TargetMtmAll",
                    "cycle_num": 1,
                    "cycle_elapsed_secs": 3_600.0,
                    "g_cycle_e8": 220_000_000,
                    "debt_paid_e8": 0,
                    "liq_debt_e8": 0,
                    "vault_transfer_e8": 110_000_000,
                    "capital_retained_e8": 110_000_000,
                    "op_wallet_after_e8": 20_110_000_000,
                    "vault_locked_after_e8": 110_000_000,
                    "reds_closed": 2,
                    "taker_fills": 2,
                    "target_bps": 100,
                    "cycle_start_w_op_e8": 20_000_000_000,
                    "realizable_equity_e8": 20_220_000_000,
                    "drift_e8": 0,
                },
            )
            _append_jsonl(
                vdir / "M4_TargetV4" / "events.jsonl",
                {
                    "event_type": "cycle_flush",
                    "ts_ns": BASE_NS + 200,
                    "arm": "M4TargetV4",
                    "tier": "Tier200",
                    "variant": "TargetMtmAll",
                    "cycle_num": 1,
                    "cycle_elapsed_secs": 7_200.0,
                    "g_cycle_e8": 620_000_000,
                    "debt_paid_e8": 20_000_000,
                    "liq_debt_e8": 0,
                    "vault_transfer_e8": 300_000_000,
                    "capital_retained_e8": 300_000_000,
                    "op_wallet_after_e8": 20_300_000_000,
                    "vault_locked_after_e8": 300_000_000,
                    "closed_positions": 0,
                    "taker_fills": 0,
                    "target_bps": 300,
                    "cycle_start_w_op_e8": 20_000_000_000,
                    "realizable_equity_e8": 20_620_000_000,
                    "drift_e8": 0,
                },
            )
            _append_jsonl(
                vdir / "M4_Manual" / "events.jsonl",
                {
                    "event_type": "cycle_flush",
                    "ts_ns": BASE_NS + 250,
                    "arm": "M4Manual",
                    "tier": "Tier200",
                    "variant": "Manual",
                    "cycle_num": 1,
                    "cycle_elapsed_secs": 3_600.0,
                    "cycle_op_gain_e8": 100_000_000,
                    "net_post_e8": 100_000_000,
                    "debt_paid_e8": 0,
                    "liq_debt_e8": 0,
                    "vault_transfer_e8": 50_000_000,
                    "capital_retained_e8": 50_000_000,
                    "op_wallet_after_e8": 20_050_000_000,
                    "vault_locked_after_e8": 50_000_000,
                    "closed_positions": 2,
                    "taker_fills": 2,
                    "cycle_start_w_op_e8": 20_000_000_000,
                    "realizable_equity_e8": 20_100_000_000,
                    "drift_e8": 0,
                },
            )
            _append_jsonl(
                vdir / "M4_TargetV3" / "events.jsonl",
                {
                    "event_type": "shield_veto_signal",
                    "ts_ns": BASE_NS + 300,
                    "arm": "M4TargetV3",
                    "tier": "Tier200",
                    "symbol": "SOLUSDT",
                    "side": "Short",
                    "layer": "dir_drift",
                    "dir_drift_6h_bps": 640.0,
                },
            )
            _append_jsonl(
                vdir / "M4_TargetV4" / "events.jsonl",
                {
                    "event_type": "dir_drift_veto",
                    "ts_ns": BASE_NS + 400,
                    "arm": "M4TargetV4",
                    "tier": "Tier200",
                    "symbol": "SOLUSDT",
                    "side": "Short",
                    "dir_drift_6h_bps": 645.25,
                    "sigma_60s_bps": 14.5,
                    "mid_e8": 10_645_000_000,
                    "dir_drift_vetoes": 3,
                },
            )
            for arm, sub, sym in (
                ("M3TargetV3", "M3_TargetV3", "SOLUSDT"),
                ("M5HeavyTargetV3", "M5_Heavy_TargetV3", "LTCUSDT"),
                ("M4TargetV3", "M4_TargetV3", "EDENUSDT"),
                ("M4TargetV4", "M4_TargetV4", "DOGEUSDT"),
            ):
                _append_jsonl(
                    vdir / sub / "trades.jsonl",
                    {
                        "trade_id": 800,
                        "arm": arm,
                        "tier": "Tier200",
                        "symbol": sym,
                        "side": "Long",
                        "entry_px_e8": 100 * SCALE_E8,
                        "exit_px_e8": 100_160_000_00,
                        "close_ts_ns": BASE_NS + 500,
                        "hold_secs": 8.0,
                        "fees_e8": 200_000,
                        "net_e8": 15_800_000,
                        "net_bps": 15.8,
                        "exit_reason": "TakeProfitSv",
                        "wallet_after_e8": 20_015_800_000,
                    },
                )
            _append_jsonl(
                vdir / "M4_Manual" / "trades.jsonl",
                {
                    "trade_id": 805,
                    "arm": "M4Manual",
                    "tier": "Tier200",
                    "symbol": "AAVEUSDT",
                    "side": "Short",
                    "entry_px_e8": 150 * SCALE_E8,
                    "exit_px_e8": 149 * SCALE_E8,
                    "close_ts_ns": BASE_NS + 550,
                    "hold_secs": 12.0,
                    "fees_e8": 400_000,
                    "net_e8": 22_000_000,
                    "net_bps": 11.0,
                    "exit_reason": "ManualPositionClose",
                    "wallet_after_e8": 20_022_000_000,
                },
            )

            sent: list[str] = []
            n = tg.poll_once(vdir, tg.NotifierState(), tg.TelegramSender(dry_run=True, sink=sent.append))
            self.assertEqual(n, 9, msg=f"expected 2 TargetMtmAll + 1 ManualCycleFlush + 1 dir_drift_veto + 4 Target TP WINs + 1 ManualPositionClose, got {n}: {sent}")
            joined = "\n".join(sent)
            self.assertIn("CYCLE TARGET FLUSH (TargetMtmAll #1 | +1.0% / 100bps) | M3V3 | M3TargetV3 ($200 Tier200)", joined)
            self.assertIn("CYCLE TARGET FLUSH (TargetMtmAll #1 | +3.0% / 300bps) | M4V4 | M4TargetV4 ($200 Tier200)", joined)
            self.assertIn("MANUAL CYCLE FLUSH (#1) | M4M | M4Manual ($200 Tier200)", joined)
            self.assertIn("MANUAL POSITION CLOSE (1-a-1 | Cooldown 30m) | M4M | M4Manual ($200) | AAVEUSDT Short", joined)
            self.assertIn("DIR DRIFT VETO (EXP_05 DirDrift) | M4V4 | M4TargetV4 ($200 Tier200) | SOLUSDT Short", joined)
            self.assertIn("dir_drift_6h_bps: +645.25 bps", joined)
            self.assertNotIn("shield_veto_signal", joined)
            for short, arm in (("M3V3", "M3TargetV3"), ("M5V3", "M5HeavyTargetV3"), ("M4V3", "M4TargetV3"), ("M4V4", "M4TargetV4")):
                self.assertIn(f"WIN | {short} | {arm} ($200)", joined)

    def test_systemd_tg_unit_execstart_silences_ref_and_includes_8_active_arms(self) -> None:
        import shlex

        unit_txt = (REPO_ROOT / "deploy" / "v4" / "vortex-alfa4-tg.service").read_text(encoding="utf-8")
        exec_line = next(ln for ln in unit_txt.splitlines() if ln.startswith("ExecStart="))
        tokens = shlex.split(exec_line[len("ExecStart="):])
        script_idx = next(i for i, tok in enumerate(tokens) if tok.endswith("vortex_alfa4_telegram.py"))
        args = tg.parse_args(tokens[script_idx + 1:])
        self.assertEqual(args.vault_dir, "data_local/vault_v4_168h")
        self.assertEqual(args.tiers, "Tier200")
        self.assertEqual(args.tp_tier, "Tier200")
        self.assertEqual(args.heartbeat_secs, 0.0)
        self.assertEqual(args.state_file, "data_local/v4_tg_state.json")
        self.assertFalse(args.eof_summary)
        tp_arms = tg.parse_arm_set(args.include_tp_arm)
        expected_8 = {
            "M3CycleV2",
            "M3TargetV3",
            "M5HeavyCycleV2",
            "M5HeavyTargetV3",
            "M4FortressV3",
            "M4TargetV3",
            "M4TargetV4",
            "M4Manual",
        }
        self.assertEqual(tp_arms, expected_8)
        self.assertEqual(len(tg.REF_ARMS), 3)
        self.assertEqual(tg.REF_ARMS, frozenset({"M3Ref", "M5HeavyRef", "M4Ref"}))
        self.assertEqual(tg.MANUAL_ARMS, frozenset({"M3Manual", "M5Manual", "M4Manual"}))
        self.assertEqual(tg.SILENCED_MANUAL_ARMS, frozenset({"M3Manual", "M5Manual"}))
        self.assertTrue(tp_arms.isdisjoint(tg.REF_ARMS | tg.SILENCED_TARGET01_ARMS | tg.SILENCED_MANUAL_ARMS))
        self.assertIn("global_drain_mode_changed", tg._IGNORED_EVENT_TYPES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
