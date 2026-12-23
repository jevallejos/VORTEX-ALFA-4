#!/usr/bin/env python3
"""Offline HTTP, HTML & bounded-RAM integration suite for the VORTEX-ALFA-4.3 Web Observatory.

Verifies:
- CLI --port 8794 default, --vault-dir, and --offline-klines flags
- Rich 10-vault x 4-tier (Tier100..Tier2000 = 40 portfolios) live ThreadingHTTPServer endpoints:
  /, /matrix, /legacy, /health, /api/status, /api/audit, /api/audit?format=text,
  /api/vault/<arm>/{trades,events,fifo}, /api/klines, /api/trades
- V4.3-D contracts: M3->M5->M4 ordering, M_cum=338, t_crit=4.1766, goal_100_to_150 (10 arms),
  68 differentials (17 pairs x 4 tiers), CycleV2, TargetMtmAll (+1.0%/+3.0%), EXP_05 DirDrift, Fortress V3 (A2.4), market_1m.jsonl native OHLC,
  V4.1 (9-vault) & V4.2.1 (11-vault) retrocompat, storm_shield_vetoes, % Cap, anti-double-count
  E_total_MTM = OpWallet + uPnL + VaultLocked, strict HTTP 400 on ALL/Todos & purged arms/coins
- HTML audit on /, /matrix (100vw x 100vh, requestFullscreen, inline-flex pairs, deep-link), /legacy
- Bounded RAM & streaming ingestion (tracemalloc cur < 25 MiB & peak < 25 MiB on 10x4=40)
- Release binary 24-symbol --tiers 100,200,1000,2000 E2E -> live Web Observatory + PilotStateStore

Pure Python 3 stdlib (`unittest`). Zero network calls.
"""

from __future__ import annotations

from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import tracemalloc
import unittest
import urllib.error
import urllib.request

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _d in (SCRIPTS_DIR, TOOLS_DIR):
    if str(_d) not in sys.path:
        sys.path.insert(0, str(_d))

import live_feeder_bybit as feeder  # noqa: E402
import vortex_paper_ablation_web as web  # noqa: E402
from web_observatory import (  # noqa: E402
    CAUSAL_DIFF_PAIRS, E8, FORTRESS_ARMS, GOAL_START_USD, GOAL_TARGET_USD,
    M_CUM_V4, T_CRIT_V4, V4_ARMS, V4_DEFAULT_TIERS, is_fortress_arm,
)
from web_observatory.klines_cache import _iter_jsonl_tail  # noqa: E402
from test_v4_integration import _make_24_symbol_tape, _release_binary  # noqa: E402


_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_LEGACY_V40_REGEXES = tuple(
    re.compile(r"\b" + tok + r"\b")
    for tok in (
        "Micro" + "64",
        "Tier" + "500",
        "Control" + "2000",
        "M1Cycle" + "V3",
        "M4Cycle" + "V3",
        "CycleFlush" + "V3",
        "AR" + "MED",
        "DIS" + "AR" + "MED",
        "Execu" + "tingMaker",
        "EXECUTING_" + "MAKER",
        "THETA_V3_" + "UNIT_PER_BPS",
        "entry_" + "freeze",
        "r_min_" + "pct",
        "M2" + "GreenOptSv",
        "M0" + "Gen2Sv",
    )
)


def _http_get(base_url: str, path: str) -> tuple[int, str, bytes]:
    req = urllib.request.Request(f"{base_url}{path}", method="GET")
    try:
        with _DIRECT_OPENER.open(req, timeout=5.0) as resp:
            return resp.status, str(resp.headers.get("Content-Type") or ""), resp.read()
    except urllib.error.HTTPError as err:
        return err.code, str(err.headers.get("Content-Type") or ""), err.read()


def _http_post(base_url: str, path: str, payload: dict | str) -> tuple[int, bytes]:
    raw = payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(f"{base_url}{path}", data=raw, method="POST", headers={"Content-Type": "application/json"})
    try:
        with _DIRECT_OPENER.open(req, timeout=5.0) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()


def _tier_w0_usd(tier: str) -> int:
    return {"Tier100": 100, "Tier200": 200, "Tier1000": 1000, "Tier2000": 2000}[tier]


def _seed_rich_16_vault_fixture(vault_dir: Path) -> None:
    """Populate realistic 16-vault x 4-tier V4.3 JSONL (with root market_1m.jsonl) + latest_state."""
    base_ns = 1_770_000_000_000_000_000
    snapshots: list[dict] = []
    open_positions: list[dict] = []

    for arm_idx, (arm, vdir, _short, _label, tr_on, _univ, cyc_var) in enumerate(V4_ARMS):
        ap = vault_dir / vdir
        ap.mkdir(parents=True, exist_ok=True)
        is_fort = is_fortress_arm(arm)
        tier_regimes: list[dict] = []
        tr_lines: list[str] = []
        ev_lines: list[str] = [
            json.dumps(
                {
                    "event_type": "feeder_status",
                    "ts_ns": base_ns + 50_000_000_000 + arm_idx,
                    "arm": arm,
                    "status": "RECONNECT" if arm_idx == 0 else "HEALTH",
                    "detail": "bybit_linear=ok binance_bbo=ok",
                }
            )
        ]

        for t_idx, tier in enumerate(V4_DEFAULT_TIERS):
            w0_e8 = _tier_w0_usd(tier) * E8
            is_t01 = "Target01" in arm
            if arm == "M3CycleV2" and tier == "Tier100":
                op_w_e8 = 120 * E8
                upnl_e8 = 10 * E8
                vl_e8 = 20 * E8
                raw_eq_snap_e8 = 999 * E8
                w_op_e8 = 125 * E8
            else:
                op_w_e8 = w0_e8 + (arm_idx + 1) * 50_000_000
                upnl_e8 = (t_idx + 1) * 25_000_000
                vl_e8 = (arm_idx + 1) * 30_000_000 if ((tr_on or cyc_var) and not is_t01) else 0
                raw_eq_snap_e8 = op_w_e8 + upnl_e8 + vl_e8
                w_op_e8 = w0_e8 + (vl_e8 // 2)

            cyc_obj = None
            is_tgt = str(cyc_var or "").startswith("TargetMtmAll")
            tgt_bps = ((10 if tier in ("Tier100", "Tier200") else 7) if is_t01 else (300 if arm == "M4TargetV4" and tier in ("Tier100", "Tier200") else 100)) if is_tgt else 0
            dd_cnt = 2 if arm in ("M4TargetV3", "M4TargetV4", "M4Manual") else 0
            if is_tgt:
                cyc_obj = {
                    "variant": "TargetMtmAll",
                    "cycle_state": "TARGET_ARMED",
                    "cycle_elapsed_h": 4.0 + arm_idx * 0.25,
                    "cycle_op_gain_e8": 250_000_000,
                    "liq_debt_e8": 0,
                    "debt_paid_e8": 0,
                    "babies_spared": 0,
                    "g_min_e8": (w0_e8 * tgt_bps) // 10_000,
                    "red_positions_count": 1 if tier == "Tier100" else 0,
                    "red_close_cost_e8": 0,
                    "ratio_pct": 0.0,
                    "theta_pct": tgt_bps / 100.0,
                    "cycles_completed": 1,
                    "limbo_hours": 0.0,
                    "target_bps": tgt_bps,
                    "cycle_start_w_op_e8": w0_e8,
                    "target_e8": w0_e8 + (w0_e8 * tgt_bps) // 10_000,
                    "realizable_equity_e8": op_w_e8 + upnl_e8,
                    "closed_positions": 2 if tier == "Tier100" else 0,
                    "w_op_e8": w_op_e8,
                    "vault_locked_e8": vl_e8,
                }
            elif cyc_var:
                cf_var = "Manual" if arm in ("M3Manual", "M5Manual", "M4Manual") else "V2"
                cyc_obj = {
                    "variant": cf_var,
                    "cycle_state": "MANUAL" if arm in ("M3Manual", "M5Manual", "M4Manual") else ("WATCHING" if arm in ("M3CycleV2", "M4FortressV3") else "LOCKED_24H"),
                    "cycle_elapsed_h": 26.5 + arm_idx * 0.25,
                    "cycle_op_gain_e8": 450_000_000,
                    "liq_debt_e8": 50_000_000 if (arm == "M3CycleV2" and tier == "Tier100") else 0,
                    "debt_paid_e8": 25_000_000 if (arm == "M3CycleV2" and tier == "Tier100") else 0,
                    "babies_spared": 3 if tier == "Tier100" else 0,
                    "g_min_e8": (w0_e8 * 10) // 100,
                    "red_positions_count": 1 if tier == "Tier100" else 0,
                    "red_close_cost_e8": 40_000_000 if tier == "Tier100" else 0,
                    "ratio_pct": 8.88 if tier == "Tier100" else 0.0,
                    "theta_pct": 12.50,
                    "cycles_completed": 2 if tier == "Tier100" else 1,
                    "limbo_hours": 0.75 if arm == "M3CycleV2" else 0.0,
                    "w_op_e8": w_op_e8,
                    "vault_locked_e8": vl_e8,
                }

            ss_cnt = 3 if is_fort else 0
            snap_row = {
                "arm": arm,
                "tier": tier,
                "wallet_e8": op_w_e8,
                "equity_mtm_e8": raw_eq_snap_e8,
                "unrealized_pnl_e8": upnl_e8,
                "realized_net_e8": op_w_e8 - w0_e8 + vl_e8,
                "fees_e8": 15_000_000,
                "funding_e8": -2_000_000,
                "max_abs_drift_e8": 0,
                "trades_closed": 4 + arm_idx,
                "wins": 3,
                "losses": 1 + arm_idx,
                "win_rate": 3.0 / float(4 + arm_idx),
                "avg_win_usd": 0.45,
                "avg_loss_usd": -0.12,
                "active_slots": 1 if tier == "Tier100" else 0,
                "active_longs": 1 if tier == "Tier100" else 0,
                "active_shorts": 0,
                "resting_entries": 0,
                "zombies_open": 0,
                "liquidations_count": 1 if arm == "M3Ref" and tier == "Tier200" else 0,
                "queue_aborts_count": 2,
                "tranche_collapse_count": 0,
                "skipped_min_notional_count": 0,
                "mae_p95_bps": 12.5 + arm_idx,
                "mae_p99_bps": 18.0 + arm_idx,
                "hold_median_secs": 35.0,
                "hold_p95_secs": 120.0,
                "markout_1s_bps": 0.75,
                "markout_5s_bps": 1.25,
                "markout_15s_bps": 2.10,
                "vault_locked_e8": vl_e8,
                "compound_e8": max(0, w_op_e8 - w0_e8),
                "effective_clip_e8": (w_op_e8 * 21) // 64,
                "treasury_phase": "HouseMoney" if tr_on else ("None" if not cyc_var else cyc_obj["cycle_state"]),
                "sinking_fund_e8": 25_000_000 if tr_on else 0,
                "vault_pending_e8": 5_000_000 if tr_on else 0,
                "sweeps_count": 2 if tr_on else 0,
                "veto_breakdown": {
                    "oracle": 4,
                    "hawkes": 1,
                    "friction": 2,
                    "vol_cap": 7,
                    "storm_shield": ss_cnt,
                    "dir_drift": dd_cnt,
                    "btc_guard": 0,
                    "slot_cap": 0,
                    "imbalance_penalty": 0,
                },
            }
            if cyc_obj is not None:
                snap_row["cycle_flush"] = cyc_obj
            snapshots.append(snap_row)

            reg_tier = {
                "tier": tier,
                "wallet_e8": op_w_e8,
                "equity_mtm_e8": op_w_e8 + upnl_e8 + vl_e8,
                "unrealized_pnl_e8": upnl_e8,
                "realized_net_e8": op_w_e8 - w0_e8 + vl_e8,
                "vault_locked_e8": vl_e8,
                "compound_e8": max(0, w_op_e8 - w0_e8),
                "effective_clip_e8": (w_op_e8 * 21) // 64,
                "sinking_fund_e8": 25_000_000 if tr_on else 0,
                "vault_pending_e8": 5_000_000 if tr_on else 0,
                "treasury_phase": snap_row["treasury_phase"],
                "vol_cap_vetoes": 7,
                "storm_shield_vetoes": ss_cnt,
                "dir_drift_vetoes": dd_cnt,
                "sweeps_count": 2 if tr_on else 0,
            }
            if cyc_obj is not None:
                reg_tier["cycle_flush"] = cyc_obj
            tier_regimes.append(reg_tier)

            tid = (arm_idx + 1) * 100 + t_idx + 1
            close_ts = base_ns + (t_idx + 1) * 300_000_000_000
            tr_lines.append(
                json.dumps(
                    {
                        "run_id": "v42_test_run",
                        "trade_id": tid,
                        "arm": arm,
                        "tier": tier,
                        "symbol": "SOLUSDT",
                        "side": "Long",
                        "qty_e8": 100_000_000,
                        "entry_px_e8": 100 * E8,
                        "exit_px_e8": 100 * E8 + 20_000_000,
                        "first_fill_ts_ns": close_ts - 45_000_000_000,
                        "close_ts_ns": close_ts,
                        "hold_ns": 45_000_000_000,
                        "fill_ratio": 0.85 if tier != "Tier100" else 1.0,
                        "is_stub_fill": False,
                        "gross_e8": 20_000_000,
                        "fee_in_e8": -200_000,
                        "fee_out_e8": -200_000,
                        "funding_e8": 0,
                        "net_e8": 20_400_000,
                        "net_bps": 20.4,
                        "exit_reason": "TakeProfitSv",
                        "wallet_after_e8": op_w_e8,
                        "drift_e8": 0,
                        "vault_locked_e8": vl_e8,
                        "prune_rule": "None",
                    }
                )
            )
            ev_lines.append(
                json.dumps(
                    {
                        "event_type": "markout_update",
                        "ts_ns": close_ts + 60_000_000_000,
                        "arm": arm,
                        "tier": tier,
                        "trade_id": tid,
                        "symbol": "SOLUSDT",
                        "side": "Long",
                        "ref_ts_ns": close_ts,
                        "ref_px_e8": 100 * E8 + 20_000_000,
                        "markout_1s_bps": 0.8,
                        "markout_5s_bps": 1.4,
                        "markout_15s_bps": 2.2,
                        "markout_60s_bps": 3.1,
                        "completed": True,
                    }
                )
            )
            ev_lines.append(
                json.dumps(
                    {
                        "event_type": "post_close_update",
                        "ts_ns": close_ts + 300_000_000_000,
                        "arm": arm,
                        "tier": tier,
                        "trade_id": tid,
                        "symbol": "SOLUSDT",
                        "side": "Long",
                        "ref_ts_ns": close_ts,
                        "ref_px_e8": 100 * E8 + 20_000_000,
                        "post_mfe_bps": 11.5,
                        "post_mae_bps": -2.5,
                        "hit_maker_p8": "up",
                        "completed": True,
                    }
                )
            )
            ev_lines.append(
                json.dumps(
                    {
                        "event_type": "queue_abort",
                        "ts_ns": close_ts - 10_000_000_000,
                        "arm": arm,
                        "tier": tier,
                        "symbol": "SOLUSDT",
                        "reason": "PriceDrift",
                        "cancelled_orders": 2,
                    }
                )
            )
            ev_lines.append(
                json.dumps(
                    {
                        "event_type": "slot_veto_signal",
                        "ts_ns": close_ts - 5_000_000_000,
                        "arm": arm,
                        "tier": tier,
                        "symbol": "SOLUSDT",
                        "side": "Long",
                        "veto_kind": "slot_cap",
                        "open_slots": 6,
                    }
                )
            )
            ev_lines.append(
                json.dumps(
                    {
                        "event_type": "flight_blackbox_60s",
                        "ts_ns": close_ts - 2_000_000_000,
                        "arm": arm,
                        "tier": tier,
                        "symbol": "SOLUSDT",
                        "side": "Long",
                        "trigger": "near_liq_10pct",
                        "entry_px_e8": 100 * E8,
                        "mark_px_e8": 90_555_000_00,
                        "mae_bps": 944.5,
                        "dist_liq_pct": 10.0,
                        "samples": [
                            {
                                "sec_epoch": 1_770_000_000 + s_idx,
                                "mid_e8": 100 * E8 - s_idx * 1_000_000,
                                "mark_e8": 100_050_000_00 - s_idx * 1_000_000,
                                "bid_l1_e8": 500 * E8,
                                "ask_l1_e8": 480 * E8,
                                "buy_vol_1s_e8": 20 * E8,
                                "sell_vol_1s_e8": 15 * E8,
                                "spread_bps": 1.2,
                                "sigma_60s_bps": 12.0 + s_idx * 0.1,
                                "hawkes_rho": 0.42,
                            }
                            for s_idx in range(60)
                        ],
                    }
                )
            )
            ev_lines.append(
                json.dumps(
                    {
                        "event_type": "shield_veto_signal",
                        "ts_ns": close_ts - 1_000_000_000,
                        "arm": arm,
                        "tier": tier,
                        "symbol": "SOLUSDT",
                        "side": "Long",
                        "layer": "storm_shield" if is_fort else "vol_cap",
                        "mid_e8": 100 * E8,
                        "mark_e8": 100_050_000_00,
                        "sigma_60s_bps": 85.0,
                        "med_4h_bps": 75.0,
                        "med_2h_bps": 45.0,
                        "spread_bps": 1.2,
                        "min_bid_l1_e8": 500 * E8,
                        "min_ask_l1_e8": 480 * E8,
                    }
                )
            )
            if cyc_var:
                ev_lines.append(
                    json.dumps(
                        {
                            "event_type": "cycle_flush",
                            "ts_ns": close_ts + 1_000_000_000,
                            "arm": arm,
                            "tier": tier,
                            "variant": "TargetMtmAll" if is_tgt else "V2",
                            "cycle_num": 1,
                            "cycle_elapsed_secs": 3_600.0 if is_tgt else 93_600.0,
                            "g_cycle_e8": 450_000_000,
                            "cycle_op_gain_e8": 450_000_000,
                            "actual_red_cost_e8": 0 if is_tgt else 40_000_000,
                            "net_post_e8": 450_000_000 if is_tgt else 410_000_000,
                            "liq_debt_e8": 50_000_000 if (not is_tgt and tier == "Tier100") else 0,
                            "debt_paid_e8": 25_000_000 if (not is_tgt and tier == "Tier100") else 0,
                            "vault_transfer_e8": 192_500_000,
                            "vault_swept_e8": 192_500_000 if is_tgt else 0,
                            "capital_retained_e8": 192_500_000,
                            "op_wallet_after_e8": op_w_e8,
                            "vault_locked_after_e8": vl_e8,
                            "reds_closed": 1,
                            "babies_spared": 0 if is_tgt else (3 if tier == "Tier100" else 0),
                            "taker_fills": 1 if is_tgt else 0,
                            "target_bps": tgt_bps if is_tgt else 0,
                            "cycle_start_w_op_e8": w0_e8 if is_tgt else 0,
                            "realizable_equity_e8": op_w_e8 if is_tgt else 0,
                            "theta_pct": (tgt_bps / 100.0) if is_tgt else 12.5,
                            "ratio_pct": 0.0 if is_tgt else 8.88,
                            "drift_e8": 0,
                        }
                    )
                )
            elif tr_on:
                ev_lines.append(
                    json.dumps(
                        {
                            "event_type": "vault_sweep",
                            "ts_ns": close_ts + 1_000_000_000,
                            "arm": arm,
                            "tier": tier,
                            "amount_e8": 100_000_000,
                            "op_wallet_after_e8": op_w_e8,
                            "vault_pending_after_e8": 5_000_000,
                            "vault_locked_after_e8": vl_e8,
                            "phase_after": "HouseMoney",
                        }
                    )
                )

        open_positions.append(
            {
                "arm": arm,
                "tier": "Tier100",
                "symbol": "SOLUSDT",
                "side": "Long",
                "qty_e8": 200_000_000,
                "entry_px_e8": 100 * E8,
                "mark_px_e8": 105 * E8 if arm != "M4FortressV3" else 97_920_000_00,
                "tp_px_e8": 106 * E8,
                "sl_px_e8": None,
                "liq_px_e8": 80_500_000_00,
                "upnl_e8": -416_000_000 if arm == "M4FortressV3" else 10_000_000_000,
                "hold_secs": 120.0,
                "entry_ts_ns": base_ns + 10_000_000_000,
            }
        )

        # V4.2.1 stripped regime_1m.jsonl (NO symbols key!)
        reg_records = [
            json.dumps(
                {
                    "pulse_seq": pseq + 1,
                    "ts_ns": base_ns + pseq * 300_000_000_000,
                    "arm": arm,
                    "tiers": tier_regimes,
                    "btc_u_bps": 0.4,
                }
            )
            for pseq in range(4)
        ]
        (ap / "trades.jsonl").write_text("\n".join(tr_lines) + "\n", encoding="utf-8")
        (ap / "events.jsonl").write_text("\n".join(ev_lines) + "\n", encoding="utf-8")
        (ap / "regime_1m.jsonl").write_text("\n".join(reg_records) + "\n", encoding="utf-8")
        (ap / "open_snap_15m.jsonl").write_text(
            json.dumps({"pulse_seq": 15, "ts_ns": base_ns + 900_000_000_000, "arm": arm, "positions": []}) + "\n",
            encoding="utf-8",
        )

    # V4.2.1 unified root market_1m.jsonl with distinct OHLC 1m wicks
    mkt_records = []
    for pseq in range(4):
        sol_o = (100 + pseq * 2) * E8
        sol_h = sol_o + 2_000_000
        sol_l = sol_o - 1_500_000
        sol_c = sol_o + 500_000
        pepe_o = 1_234 + pseq * 10
        mkt_records.append(
            json.dumps(
                {
                    "pulse_seq": pseq + 1,
                    "ts_ns": base_ns + pseq * 60_000_000_000,
                    "btc_u_bps": 0.4,
                    "symbols": [
                        {
                            "symbol": "SOLUSDT",
                            "mid_e8": sol_c,
                            "open_mid_e8": sol_o,
                            "high_mid_e8": sol_h,
                            "low_mid_e8": sol_l,
                            "close_mid_e8": sol_c,
                            "close_mark_e8": sol_c + 5_000_000,
                            "close_index_e8": sol_c,
                            "max_abs_basis_1m_bps": 5.0,
                            "funding_rate_e8": 10_000,
                            "min_bid_l1_e8": 500 * E8,
                            "min_ask_l1_e8": 480 * E8,
                            "buy_vol_1m_e8": 1_200 * E8,
                            "sell_vol_1m_e8": 900 * E8,
                            "max_hawkes_rho_1m": 0.42,
                            "min_l1_depth_e8": 500 * E8,
                            "spread_bps": 1.0,
                            "spread_max_1m_bps": 2.5,
                            "spread_bin_bps": 1.0,
                            "sigma_60s_bps": 12.0,
                            "ticks_1m": 10 + pseq,
                        },
                        {
                            "symbol": "1000PEPEUSDT",
                            "mid_e8": pepe_o + 2,
                            "open_mid_e8": pepe_o,
                            "high_mid_e8": pepe_o + 5,
                            "low_mid_e8": pepe_o - 3,
                            "close_mid_e8": pepe_o + 2,
                            "close_mark_e8": pepe_o + 3,
                            "close_index_e8": pepe_o + 1,
                            "max_abs_basis_1m_bps": 4.0,
                            "funding_rate_e8": 10_000,
                            "min_bid_l1_e8": 200 * E8,
                            "min_ask_l1_e8": 190 * E8,
                            "buy_vol_1m_e8": 600 * E8,
                            "sell_vol_1m_e8": 450 * E8,
                            "max_hawkes_rho_1m": 0.35,
                            "min_l1_depth_e8": 200 * E8,
                            "spread_bps": 2.0,
                            "spread_max_1m_bps": 3.0,
                            "spread_bin_bps": 2.0,
                            "sigma_60s_bps": 18.0,
                            "ticks_1m": 8 + pseq,
                        },
                    ],
                }
            )
        )
    (vault_dir / "market_1m.jsonl").write_text("\n".join(mkt_records) + "\n", encoding="utf-8")

    (vault_dir / "latest_state.json").write_text(
        json.dumps(
            {
                "run_id": f"v4_run_{base_ns}",
                "pulse_seq": 4,
                "ts_ns": base_ns + 960_000_000_000,
                "events_processed": 54321,
                "global_max_abs_drift_e8": 0,
                "snapshots": snapshots,
                "open_positions": open_positions,
            }
        ),
        encoding="utf-8",
    )


class TestV4WebObservatory(unittest.TestCase):
    def test_cli_defaults_port_8794_and_flags(self) -> None:
        args_def = web.parse_args([])
        self.assertEqual(args_def.host, "127.0.0.1")
        self.assertEqual(args_def.port, 8794)
        self.assertEqual(args_def.vault_dir, "")
        self.assertFalse(args_def.offline_klines)

        args_v4 = web.parse_args(["--vault-dir", "/tmp/v4_vault", "--offline-klines"])
        self.assertEqual(args_v4.vault_dir, "/tmp/v4_vault")
        self.assertTrue(args_v4.offline_klines)
        self.assertEqual(args_v4.port, 8794)

    def test_live_16_vault_4_tier_http_endpoints_and_html_audit(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va43_web_obs_") as tmp:
            vdir = Path(tmp) / "vault_v4"
            _seed_rich_16_vault_fixture(vdir)

            store = web.VaultObservatoryStore(vault_dir=vdir)
            kcache = web.KlinesCache(vault_dir=vdir, store=store, offline=True)
            srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_observatory_handler(store, kcache))
            port = int(srv.server_address[1])
            base_url = f"http://127.0.0.1:{port}"
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            try:
                # 1. /health
                code, _ct, body = _http_get(base_url, "/health")
                self.assertEqual(code, 200)
                self.assertEqual(json.loads(body), {"ok": True})

                # 2. /api/status (16x4=64 portfolios, 29x4=116 diffs, M3->M5->M4 order, market_1m.jsonl, storm_shield)
                code, _ct, body = _http_get(base_url, "/api/status")
                self.assertEqual(code, 200)
                st = json.loads(body)
                self.assertEqual(st["status"], "PULSE")
                self.assertEqual(st["m_cum"], 344)
                self.assertEqual(st["m_cum_ref"], 344)
                self.assertAlmostEqual(st["t_crit"], 4.1806, places=4)
                expected_order = [a for a, *_ in V4_ARMS]
                self.assertEqual(st["active_arms"], expected_order)
                self.assertEqual(st["active_tiers"], ["Tier100", "Tier200", "Tier1000", "Tier2000"])
                self.assertEqual(st["matrix_dims"], {"arms": 16, "tiers": 4, "portfolios": 64})
                self.assertEqual(st["global_max_abs_drift_e8"], 0)
                self.assertEqual(len(st["portfolios"]), 64)
                self.assertEqual([r["arm"] for r in st["heatmap"]], expected_order)
                self.assertNotIn("heatmap_9x3", st)
                for row in st["heatmap"]:
                    self.assertEqual(len(row["cells"]), 4)
                    for cell in row["cells"]:
                        self.assertIn("upnl_pct_cap", cell)
                        self.assertIn("storm_shield_vetoes", cell)
                self.assertEqual(len(st["differentials"]), len(CAUSAL_DIFF_PAIRS) * 4)
                self.assertEqual(len(st["differentials"]), 116)

                goal = st["goal_100_to_150"]
                self.assertEqual(goal["start_usd"], GOAL_START_USD)
                self.assertEqual(goal["target_usd"], GOAL_TARGET_USD)
                self.assertEqual(goal["tier"], "Tier100")
                self.assertEqual([a["arm"] for a in goal["arms"]], expected_order)
                self.assertEqual(len(goal["arms"]), 16)
                m3_goal = next(a for a in goal["arms"] if a["arm"] == "M3CycleV2")
                self.assertAlmostEqual(m3_goal["current_e_mtm_usd"], 150.0, places=4)
                self.assertTrue(m3_goal["hit_150"])

                self.assertGreaterEqual(st["feeder_health"]["events_count"], 1)
                self.assertEqual(st["feeder_health"]["reconnects_count"], 1)
                self.assertEqual(st["post_close_summary"]["total"], 64)
                self.assertEqual(st["post_close_summary"]["completed"], 64)
                self.assertEqual(st["mid_e8_coverage"]["source"], "market_1m.jsonl")
                self.assertEqual(st["mid_e8_coverage"]["market_1m_pulses"], 4)
                self.assertEqual(st["mid_e8_coverage"]["coverage_pct"], 100.0)
                self.assertEqual([v["arm"] for v in st["vaults_health"]], expected_order)
                self.assertEqual(len(st["vaults_health"]), 16)
                for vh in st["vaults_health"]:
                    for req_k in (
                        "post_close_count", "queue_abort_count", "slot_veto_count",
                        "storm_shield_vetoes", "feeder_status_count", "feeder_reconnects",
                    ):
                        self.assertIn(req_k, vh)
                    self.assertEqual(vh["post_close_count"], 4)
                    self.assertEqual(vh["queue_abort_count"], 4)
                    self.assertEqual(vh["slot_veto_count"], 4)
                    self.assertEqual(vh["feeder_status_count"], 1)
                    self.assertIn("open_snap_15m_jsonl", vh["files_mb"])

                # Anti-double-count, Fortress A2.4 vetoes, % Cap on open positions
                by_key = {(p["arm"], p["tier"]): p for p in st["portfolios"]}
                for p in st["portfolios"]:
                    for req_k in (
                        "cycle_op_gain_e8", "cycle_op_gain_usd", "liq_debt_e8", "liq_debt_usd",
                        "debt_paid_e8", "debt_paid_usd", "babies_spared", "ratio_pct", "theta_pct",
                        "cycles_completed", "vault_locked_e8", "limbo_hours",
                        "vol_cap_vetoes", "storm_shield_vetoes", "is_fortress", "arm_badge",
                    ):
                        self.assertIn(req_k, p)
                    self.assertIn("vol_cap", p["vetoes"])
                    self.assertIn("storm_shield", p["vetoes"])
                    self.assertEqual(p["vetoes"]["vol_cap"], 7)
                    expected_ss = 3 if p["arm"] in FORTRESS_ARMS else 0
                    self.assertEqual(p["storm_shield_vetoes"], expected_ss)
                    self.assertEqual(p["vetoes"]["storm_shield"], expected_ss)
                    self.assertNotIn("entry_" + "freeze", p)
                    self.assertNotIn("r_min_" + "pct", p)

                f3_op = next(op for op in st["open_positions"] if op["arm"] == "M4FortressV3" and op["tier"] == "Tier100")
                self.assertIn("upnl_pct_cap", f3_op)
                self.assertLess(f3_op["upnl_pct_cap"], 0.0)

                m3_v2_100 = by_key[("M3CycleV2", "Tier100")]
                self.assertAlmostEqual(m3_v2_100["op_wallet_usd"], 120.0, places=4)
                self.assertAlmostEqual(m3_v2_100["upnl_usd"], 10.0, places=4)
                self.assertAlmostEqual(m3_v2_100["vault_locked_usd"], 20.0, places=4)
                self.assertAlmostEqual(m3_v2_100["e_total_mtm_usd"], 150.0, places=4)
                self.assertEqual(m3_v2_100["cycle_state"], "WATCHING")
                self.assertAlmostEqual(m3_v2_100["cycle_op_gain_usd"], 4.5, places=4)
                self.assertAlmostEqual(m3_v2_100["liq_debt_usd"], 0.5, places=4)
                self.assertAlmostEqual(m3_v2_100["debt_paid_usd"], 0.25, places=4)
                self.assertEqual(m3_v2_100["babies_spared"], 3)
                self.assertAlmostEqual(m3_v2_100["theta_pct"], 12.50, places=2)
                self.assertAlmostEqual(m3_v2_100["ratio_pct"], 8.88, places=2)
                self.assertAlmostEqual(m3_v2_100["limbo_hours"], 0.75, places=2)

                m3_ref_100 = by_key[("M3Ref", "Tier100")]
                self.assertEqual(m3_ref_100["b_mid_e8"], (m3_ref_100["w_op_e8"] * 175) // 10_000)
                self.assertEqual(m3_ref_100["b_max_e8"], (m3_ref_100["w_op_e8"] * 350) // 10_000)

                # 3. /api/audit (JSON + text)
                code, _ct, body = _http_get(base_url, "/api/audit")
                self.assertEqual(code, 200)
                aud = json.loads(body)
                self.assertEqual(aud["classification"], "DIAGNOSTIC_ABLATION_ONLY")
                self.assertEqual(aud["m_cum"], 344)
                self.assertAlmostEqual(aud["t_crit"], 4.1806, places=4)
                self.assertEqual(aud["active_arms"], expected_order)
                self.assertEqual(len(aud["differentials"]), 116)
                self.assertEqual(len(aud["vaults_health"]), 16)
                self.assertEqual(aud["mid_e8_coverage"]["source"], "market_1m.jsonl")
                self.assertEqual(
                    set(aud["server_health"]["services"].keys()),
                    {"vortex-alfa4-168h.service", "vortex-alfa4-web.service", "vortex-alfa4-tg.service"},
                )

                code, _ct, body = _http_get(base_url, "/api/audit?format=text")
                self.assertEqual(code, 200)
                aud_txt = body.decode("utf-8")
                self.assertIn("=== VORTEX-ALFA-4.3 FORENSIC AUDIT (DIAGNOSTIC_ABLATION_ONLY) ===", aud_txt)
                self.assertIn("M_cum=344 | t_crit=4.1806", aud_txt)
                self.assertIn("vortex-alfa4-tg.service", aud_txt)
                self.assertIn("MATRIZ 64 PORTAFOLIOS (16 BRAZOS x 4 TIERS)", aud_txt)
                self.assertIn("VolCap=", aud_txt)
                self.assertIn("StormShield=", aud_txt)
                for arm, *_ in V4_ARMS:
                    self.assertIn(arm, aud_txt)
                sec1 = aud_txt.split("=== [1/4]")[1].split("=== [2/4]")[0]
                sec2 = aud_txt.split("=== [2/4]")[1].split("=== [3/4]")[0]
                sec3 = aud_txt.split("=== [3/4]")[1].split("=== [4/4]")[0]
                pos1 = [sec1.index(a) for a in expected_order]
                self.assertEqual(pos1, sorted(pos1))
                pos2 = [sec2.index(f"{sh:5s} Tier100") for _, _, sh, *_ in V4_ARMS]
                self.assertEqual(pos2, sorted(pos2))
                pos3 = [sec3.index(f"| {lbl:24s}") for lbl, _, _ in CAUSAL_DIFF_PAIRS]
                self.assertEqual(pos3, sorted(pos3))

                # 4. /api/vault/<arm>/{trades,events,fifo} & native OHLC /api/klines & /api/trades
                code, _ct, body = _http_get(base_url, "/api/vault/M4FortressV3/trades?tier=Tier100")
                self.assertEqual(code, 200)
                tr_res = json.loads(body)
                self.assertEqual(tr_res["arm"], "M4FortressV3")
                self.assertEqual(tr_res["tier"], "Tier100")
                self.assertEqual(tr_res["total_matched"], 1)
                self.assertAlmostEqual(tr_res["items"][0]["markout_15s_bps"], 2.2, places=2)

                code, _ct, body = _http_get(base_url, "/api/vault/M4FortressV3/events?tier=Tier100&event_type=cycle_flush")
                self.assertEqual(code, 200)
                ev_res = json.loads(body)
                self.assertEqual(ev_res["arm"], "M4FortressV3")
                self.assertEqual(ev_res["total_matched"], 1)
                self.assertEqual(ev_res["items"][0]["event_type"], "cycle_flush")
                self.assertEqual(ev_res["items"][0]["variant"], "V2")

                # Discarded queue_abort / slot_veto_signal / flight_blackbox_60s / shield_veto_signal keep counts while returning empty items
                for d_et in ("queue_abort", "slot_veto_signal", "flight_blackbox_60s", "shield_veto_signal"):
                    code, _ct, body = _http_get(base_url, f"/api/vault/M4FortressV3/events?tier=Tier100&event_type={d_et}")
                    self.assertEqual(code, 200)
                    d_res = json.loads(body)
                    self.assertEqual(d_res["total_matched"], 1)
                    self.assertEqual(d_res["items"], [])

                code, _ct, body = _http_get(base_url, "/api/vault/M4FortressV3/fifo")
                self.assertEqual(code, 200)
                fifo_res = json.loads(body)
                self.assertEqual(fifo_res["arm"], "M4FortressV3")
                self.assertEqual([t["tier"] for t in fifo_res["tiers"]], ["Tier100", "Tier200", "Tier1000", "Tier2000"])

                # 1m klines from market_1m.jsonl MUST preserve distinct OHLC wicks (h > c > l)
                code, _ct, body = _http_get(base_url, "/api/klines?symbol=SOLUSDT&interval=1m&arm=M4FortressV3&tier=Tier100")
                self.assertEqual(code, 200)
                kl = json.loads(body)
                self.assertEqual(kl["source"], "vault_offline_fallback")
                self.assertEqual(len(kl["candles"]), 4)
                c0 = kl["candles"][0]
                self.assertAlmostEqual(c0["o"], 100.0, places=4)
                self.assertAlmostEqual(c0["h"], 100.02, places=4)
                self.assertAlmostEqual(c0["l"], 99.985, places=4)
                self.assertAlmostEqual(c0["c"], 100.005, places=4)
                self.assertIsNotNone(kl["overlays"]["open_position"])
                self.assertAlmostEqual(kl["overlays"]["entry_px"], 100.0, places=4)

                code, _ct, body = _http_get(base_url, "/api/trades?arm=M5HeavyCycleV2&tier=Tier200")
                self.assertEqual(code, 200)
                g_tr = json.loads(body)
                self.assertEqual(g_tr["arm"], "M5HeavyCycleV2")
                self.assertEqual(g_tr["tier"], "Tier200")
                self.assertEqual(g_tr["total_matched"], 1)

                # 5. Strict HTTP 400 on ALL/Todos, purged V4.0 tokens, and purged V4.3 arms/coins
                purged_arm1 = "M1Cycle" + "V3"
                purged_arm2 = "M4Cycle" + "V3"
                purged_tier1 = "Micro" + "64"
                purged_tier2 = "Tier" + "500"
                purged_tier3 = "Control" + "2000"
                purged_v43_arms = (
                    "M1" + "Ref", "M1" + "CycleV1", "M1" + "CycleV2", "M1" + "FortressV3",
                    "M3" + "CycleV1", "M4" + "CycleV1", "M4" + "CycleV2",
                )
                purged_coin = "ZETA" + "USDT"
                bad_urls = [
                    "/api/vault/ALL/trades?tier=Tier100",
                    "/api/vault/Todos/trades?tier=Tier100",
                    "/api/vault/M3CycleV2/trades?tier=ALL",
                    "/api/vault/M3CycleV2/trades?tier=Todos",
                    "/api/vault/M3CycleV2/trades?tier=Tier100&symbol=ALL",
                    "/api/vault/M3CycleV2/trades?tier=Tier100&reason=Todos",
                    "/api/vault/M3CycleV2/events?tier=ALL",
                    "/api/vault/M3CycleV2/events?tier=Tier100&event_type=Todos",
                    "/api/vault/Todos/fifo",
                    "/api/klines?symbol=ALL&interval=5m&arm=M3CycleV2&tier=Tier100",
                    "/api/klines?symbol=SOLUSDT&interval=ALL&arm=M3CycleV2&tier=Tier100",
                    "/api/klines?symbol=SOLUSDT&interval=5m&arm=ALL&tier=Tier100",
                    "/api/klines?symbol=SOLUSDT&interval=5m&arm=M3CycleV2&tier=Todos",
                    "/api/trades?arm=ALL&tier=Tier100",
                    "/api/trades?arm=M3CycleV2&tier=Todos",
                    f"/api/vault/{purged_arm1}/trades?tier=Tier100",
                    f"/api/vault/{purged_arm2}/fifo",
                    f"/api/vault/M3CycleV2/trades?tier={purged_tier1}",
                    f"/api/vault/M3CycleV2/events?tier={purged_tier2}",
                    f"/api/trades?arm=M3Ref&tier={purged_tier3}",
                    f"/api/klines?symbol={purged_coin}&interval=5m&arm=M3CycleV2&tier=Tier100",
                ]
                for p_arm in purged_v43_arms:
                    bad_urls.extend([
                        f"/api/vault/{p_arm}/trades?tier=Tier100",
                        f"/api/vault/{p_arm}/fifo",
                        f"/api/trades?arm={p_arm}&tier=Tier100",
                        f"/api/klines?symbol=SOLUSDT&interval=5m&arm={p_arm}&tier=Tier100",
                    ])
                for bad in bad_urls:
                    b_code, _ct, _b = _http_get(base_url, bad)
                    self.assertEqual(b_code, 400, msg=f"expected HTTP 400 for {bad}, got {b_code}")

                # 6. HTML audit on /, /matrix, and /legacy
                legacy_tg_unit = "vortex-ablation-" + "tg"
                for route in ("/", "/matrix", "/legacy"):
                    h_code, h_ct, h_bytes = _http_get(base_url, route)
                    self.assertEqual(h_code, 200)
                    self.assertIn("text/html", h_ct)
                    html = h_bytes.decode("utf-8")

                    ext_tags = re.findall(r'<(?:script|link)\b[^>]*(?:src|href)\s*=\s*["\']https?://', html, re.I)
                    self.assertEqual(ext_tags, [], msg=f"external CDN tags found in {route}: {ext_tags}")
                    self.assertNotIn("1.25%", html)
                    self.assertNotIn("2.50%", html)
                    self.assertNotIn(legacy_tg_unit, html)
                    for hc_pat in (
                        r"(?:9|10)\s*[x×]\s*4",
                        r"(?:9|10)&times;4",
                        r"\b(?:9|10)\s+(?:arms|brazos)\b",
                        r"\b(?:36|40)\s+(?:portfolios|portafolios)\b",
                    ):
                        self.assertIsNone(re.search(hc_pat, html, re.I), msg=f"hardcode {hc_pat} in {route}")
                    for rx in _LEGACY_V40_REGEXES:
                        self.assertIsNone(rx.search(html), msg=f"purged V4.0 token {rx.pattern} found in {route}")
                    for req_tok in (
                        'id="uptimeDhm"',
                        'id="uptimeLivePill"',
                        'id="cycGlobalBadge"',
                        'id="btnDrainMode"',
                        'id="drainBanner"',
                        "MODE-DRAIN: OFF",
                        "UPTIME CONTINUO",
                        "VORTEX-ALFA-4.3 | M_cum=344 | t_crit=4.1806",
                        "upnlVsNetInfo",
                    ):
                        self.assertIn(req_tok, html, msg=f"missing {req_tok} in {route}")
                    for removed_168h in ('id="timeBarTrack"', "AVANCE PILOTO 168H", 'id="timeMilestone"'):
                        self.assertNotIn(removed_168h, html, msg=f"168h bar {removed_168h} should be removed in {route}")
                    self.assertGreater(
                        html.index('id="btnDrainMode"'),
                        html.index("</header>"),
                        msg=f"operator bar must appear below </header> in {route}",
                    )
                    # M3 -> M5 -> M4 order in ARMS_ORDER across all pages
                    m3r_pos = html.index('"M3Ref"')
                    m3v2_pos = html.index('"M3CycleV2"')
                    m3v3_pos = html.index('"M3TargetV3"')
                    m3m_pos = html.index('"M3Manual"')
                    m5r_pos = html.index('"M5HeavyRef"')
                    m5v2_pos = html.index('"M5HeavyCycleV2"')
                    m5v3_pos = html.index('"M5HeavyTargetV3"')
                    m5m_pos = html.index('"M5Manual"')
                    m4r_pos = html.index('"M4Ref"')
                    m4f3_pos = html.index('"M4FortressV3"')
                    m4v3_pos = html.index('"M4TargetV3"')
                    m4v4_pos = html.index('"M4TargetV4"')
                    m4m_pos = html.index('"M4Manual"')
                    self.assertLess(m3r_pos, m3v2_pos)
                    self.assertLess(m3v2_pos, m3v3_pos)
                    self.assertLess(m3v3_pos, m3m_pos)
                    self.assertLess(m3m_pos, m5r_pos)
                    self.assertLess(m5r_pos, m5v2_pos)
                    self.assertLess(m5v2_pos, m5v3_pos)
                    self.assertLess(m5v3_pos, m5m_pos)
                    self.assertLess(m5m_pos, m4r_pos)
                    self.assertLess(m4r_pos, m4f3_pos)
                    self.assertLess(m4f3_pos, m4v3_pos)
                    self.assertLess(m4v3_pos, m4v4_pos)
                    self.assertLess(m4v4_pos, m4m_pos)

                for route in ("/", "/legacy"):
                    _, _, h_bytes = _http_get(base_url, route)
                    html = h_bytes.decode("utf-8")
                    for arm, *_ in V4_ARMS:
                        self.assertIn(f'<option value="{arm}"', html, msg=f"missing {arm} option in {route}")
                    for tier in V4_DEFAULT_TIERS:
                        self.assertIn(f'<option value="{tier}"', html, msg=f"missing {tier} option in {route}")
                    for bad_opt in ('value="ALL"', 'value="Todos"', 'value="todas"', 'value="*"'):
                        self.assertNotIn(bad_opt, html, msg=f"forbidden aggregate option {bad_opt} in {route}")
                    self.assertIn("Matriz de Mando ↗", html, msg=f"missing matrix button in {route}")
                    self.assertIn("openMatrixWindow()", html)
                    self.assertIn('Posiciones Abiertas (<span id="openCnt">0/10</span>)', html, msg=f"missing 0/10 slot cap in {route}")
                    self.assertIn("MAX_TOTAL_SLOTS = 10", html, msg=f"missing MAX_TOTAL_SLOTS in {route}")
                    self.assertIn(">% Cap</th>", html, msg=f"missing % Cap column in {route}")
                    # Verify M3 -> M5 -> M4 order in <select> options
                    self.assertLess(html.index('<option value="M3Ref"'), html.index('<option value="M3CycleV2"'))
                    self.assertLess(html.index('<option value="M3CycleV2"'), html.index('<option value="M3TargetV3"'))
                    self.assertLess(html.index('<option value="M3TargetV3"'), html.index('<option value="M3Manual"'))
                    self.assertLess(html.index('<option value="M3Manual"'), html.index('<option value="M5HeavyRef"'))
                    self.assertLess(html.index('<option value="M5HeavyRef"'), html.index('<option value="M5HeavyCycleV2"'))
                    self.assertLess(html.index('<option value="M5HeavyCycleV2"'), html.index('<option value="M5HeavyTargetV3"'))
                    self.assertLess(html.index('<option value="M5HeavyTargetV3"'), html.index('<option value="M5Manual"'))
                    self.assertLess(html.index('<option value="M5Manual"'), html.index('<option value="M4Ref"'))
                    self.assertLess(html.index('<option value="M4Ref"'), html.index('<option value="M4FortressV3"'))
                    self.assertLess(html.index('<option value="M4FortressV3"'), html.index('<option value="M4TargetV3"'))
                    self.assertLess(html.index('<option value="M4TargetV3"'), html.index('<option value="M4TargetV4"'))
                    self.assertLess(html.index('<option value="M4TargetV4"'), html.index('<option value="M4Manual"'))

                code_dash, _ct, dash_bytes = _http_get(base_url, "/")
                self.assertEqual(code_dash, 200)
                dash_html = dash_bytes.decode("utf-8")
                for canvas_id in ("ohlcCanvas", "fifoCanvas", "goalCanvas"):
                    self.assertIn(f'id="{canvas_id}"', dash_html)
                self.assertIn("1.75%", dash_html)
                self.assertIn("3.50%", dash_html)
                self.assertIn("URLSearchParams", dash_html)
                self.assertNotIn('id="hmBody"', dash_html, msg="old inline matrix table must be moved out of Tab 1 to /matrix")

                # /matrix fullscreen audit
                m_code, _ct, m_bytes = _http_get(base_url, "/matrix")
                self.assertEqual(m_code, 200)
                mx_html = m_bytes.decode("utf-8")
                for tok in (
                    "width: 100vw", "min-height: 100vh", "requestFullscreen", "exitFullscreen",
                    "Pantalla Completa (F11)", "DRIFT_E8", 'id="mxClock"', 'id="mxDim"',
                    "upnl_pct_cap", "A2.4", "storm_shield_vetoes", "V3 Fortress", "V2+",
                    "openDetail(", "display: inline-flex; align-items: baseline; gap: 5px;",
                    "mx-hd-l", "mx-hd-r", "mx-wal-top", "font-size: 14px",
                    "justify-content: space-between; align-items: baseline;", ">OpW<", ">Vault<",
                    "font-variant-numeric: tabular-nums", "#070c17", "#0f172a", "#34d399", "#fbbf24", "#f87171", "#38bdf8",
                ):
                    self.assertIn(tok, mx_html, msg=f"missing {tok} in /matrix")
                for bad_mw in ("max-width: 18", "max-width: 14", "max-width: 12", "max-width: 960px"):
                    self.assertNotIn(bad_mw, mx_html)
                self.assertNotRegex(mx_html, r"max-width:\s*\d+px")
            finally:
                srv.shutdown()
                srv.server_close()

    def test_v41_9_vault_retrocompat_without_market_1m(self) -> None:
        """Verify 9-vault V4.1 retrocompat without market_1m.jsonl, Fix W1 (regime-only symbol), & Fix W2 (empty dir)."""
        base_ns = 1_770_000_000_000_000_000
        m1_ref, m1_v1, m1_v2 = "M1" + "Ref", "M1" + "CycleV1", "M1" + "CycleV2"
        m3_v1, m4_v1, m4_v2 = "M3" + "CycleV1", "M4" + "CycleV1", "M4" + "CycleV2"
        zeta_sym = "ZETA" + "USDT"
        v41_arms = (
            (m1_ref, "M1_" + "Ref"),
            (m1_v1, "M1_" + "CycleV1"),
            (m1_v2, "M1_" + "CycleV2"),
            ("M3Ref", "M3_Ref"),
            (m3_v1, "M3_" + "CycleV1"),
            ("M3CycleV2", "M3_CycleV2"),
            ("M4Ref", "M4_Ref"),
            (m4_v1, "M4_" + "CycleV1"),
            (m4_v2, "M4_" + "CycleV2"),
        )
        self.assertEqual(len(v41_arms), 9)
        with tempfile.TemporaryDirectory(prefix="va41_retro_") as tmp:
            vdir = Path(tmp) / "vault_v41"
            snapshots = []
            for arm, vd in v41_arms:
                ap = vdir / vd
                ap.mkdir(parents=True, exist_ok=True)
                tier_regs = []
                for tier in V4_DEFAULT_TIERS:
                    w0_e8 = _tier_w0_usd(tier) * E8
                    snapshots.append({
                        "arm": arm, "tier": tier, "wallet_e8": w0_e8, "equity_mtm_e8": w0_e8,
                        "unrealized_pnl_e8": 0, "realized_net_e8": 0, "max_abs_drift_e8": 0,
                    })
                    tier_regs.append({"tier": tier, "wallet_e8": w0_e8, "upnl_e8": 0, "vault_locked_e8": 0})
                (ap / "regime_1m.jsonl").write_text(
                    json.dumps({
                        "pulse_seq": 1, "ts_ns": base_ns + 60_000_000_000, "arm": arm, "btc_u_bps": 0.2,
                        "tiers": tier_regs,
                        "symbols": [
                            {"symbol": "SOLUSDT", "mid_e8": 100 * E8},
                            {"symbol": "DOGEUSDT", "mid_e8": 20_000_000},
                            {"symbol": zeta_sym, "mid_e8": 5 * E8},
                        ],
                    }) + "\n",
                    encoding="utf-8",
                )
            (vdir / ("M1_" + "Ref") / "trades.jsonl").write_text(
                "\n".join([
                    json.dumps({
                        "trade_id": 1, "arm": m1_ref, "tier": "Tier100", "symbol": "SOLUSDT", "side": "Long",
                        "qty_e8": E8, "entry_px_e8": 100 * E8, "exit_px_e8": 101 * E8,
                        "close_ts_ns": base_ns + 1_000_000_000, "hold_ns": 10_000_000_000,
                        "fill_ratio": 1.0, "gross_e8": 10_000_000, "fee_in_e8": 100_000, "fee_out_e8": 100_000,
                        "funding_e8": 0, "net_e8": 9_800_000, "net_bps": 9.8, "exit_reason": "TakeProfitSv",
                        "wallet_after_e8": 100 * E8, "drift_e8": 0,
                    }),
                    json.dumps({
                        "trade_id": 2, "arm": m1_ref, "tier": "Tier100", "symbol": "DOGEUSDT", "side": "Short",
                        "qty_e8": E8, "entry_px_e8": 20_000_000, "exit_px_e8": 19_000_000,
                        "close_ts_ns": base_ns + 2_000_000_000, "hold_ns": 15_000_000_000,
                        "fill_ratio": 0.5, "gross_e8": 5_000_000, "fee_in_e8": 50_000, "fee_out_e8": 50_000,
                        "funding_e8": 0, "net_e8": 4_900_000, "net_bps": 4.9, "exit_reason": "CycleFlush",
                        "wallet_after_e8": 100 * E8, "drift_e8": 0,
                    }),
                ]) + "\n",
                encoding="utf-8",
            )
            (vdir / "latest_state.json").write_text(
                json.dumps({"run_id": "v41_retro", "pulse_seq": 1, "ts_ns": base_ns + 60_000_000_000, "events_processed": 100, "global_max_abs_drift_e8": 0, "snapshots": snapshots}),
                encoding="utf-8",
            )

            store = web.VaultObservatoryStore(vault_dir=vdir)
            kcache = web.KlinesCache(vault_dir=vdir, store=store, offline=True)
            srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_observatory_handler(store, kcache))
            base_url = f"http://127.0.0.1:{srv.server_address[1]}"
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            try:
                st = json.loads(_http_get(base_url, "/api/status")[2])
                self.assertEqual(len(st["active_arms"]), 9)
                self.assertEqual(st["active_arms"], [a for a, _ in v41_arms])
                self.assertEqual(len(st["portfolios"]), 36)
                self.assertEqual(len(st["heatmap"]), 9)
                self.assertEqual(len(st["differentials"]), 32)
                self.assertEqual(len(st["vaults_health"]), 9)
                self.assertEqual(st["mid_e8_coverage"]["source"], "regime_1m.jsonl")
                self.assertEqual(st["mid_e8_coverage"]["coverage_pct"], 100.0)

                c_sol, _, b_sol = _http_get(base_url, f"/api/klines?symbol=SOLUSDT&interval=1m&arm={m1_ref}&tier=Tier100")
                self.assertEqual(c_sol, 200)
                kl_sol = json.loads(b_sol)
                self.assertEqual(len(kl_sol["candles"]), 1)
                self.assertAlmostEqual(kl_sol["candles"][0]["c"], 100.0, places=4)

                # Fix W1: symbol present ONLY in regime_1m.jsonl (not in trades.jsonl) must resolve HTTP 200
                c_zeta, _, b_zeta = _http_get(base_url, f"/api/klines?symbol={zeta_sym}&interval=1m&arm={m1_ref}&tier=Tier100")
                self.assertEqual(c_zeta, 200, msg=f"W1 regime-only klines failed: {c_zeta}")
                kl_zeta = json.loads(b_zeta)
                self.assertEqual(len(kl_zeta["candles"]), 1)
                self.assertAlmostEqual(kl_zeta["candles"][0]["c"], 5.0, places=4)

                for sd in ("asc", "desc"):
                    c_tr, _, b_tr = _http_get(base_url, f"/api/vault/{m1_ref}/trades?tier=Tier100&sort_by=queue_wait_ms&sort_dir={sd}")
                    self.assertEqual(c_tr, 200)
                    tr_d = json.loads(b_tr)
                    self.assertEqual(tr_d["filtered_total"], 2)
                    self.assertIsNone(tr_d["items"][0]["queue_wait_ms"])
            finally:
                srv.shutdown()
                srv.server_close()

            # Sub-case 2: WAITING mode without latest_state.json where M1_CycleV2 is an empty directory (mkdir only)
            vdir_wait = Path(tmp) / "vault_v41_waiting"
            for arm, vd in v41_arms:
                (vdir_wait / vd).mkdir(parents=True, exist_ok=True)
            (vdir_wait / "unrelated_notes").mkdir(parents=True, exist_ok=True)
            store_w = web.VaultObservatoryStore(vault_dir=vdir_wait)
            kcache_w = web.KlinesCache(vault_dir=vdir_wait, store=store_w, offline=True)
            srv_w = ThreadingHTTPServer(("127.0.0.1", 0), web.make_observatory_handler(store_w, kcache_w))
            base_w = f"http://127.0.0.1:{srv_w.server_address[1]}"
            th_w = threading.Thread(target=srv_w.serve_forever, daemon=True)
            th_w.start()
            try:
                st_empty = json.loads(_http_get(base_w, "/api/status")[2])
                self.assertEqual(st_empty["status"], "WAITING")
                self.assertEqual(len(st_empty["active_arms"]), 9)
                self.assertEqual(st_empty["active_arms"], [a for a, _ in v41_arms])
                self.assertIn(m1_v2, st_empty["active_arms"])
                self.assertEqual(len(st_empty["portfolios"]), 36)
                self.assertEqual(len(st_empty["vaults_health"]), 9)
            finally:
                srv_w.shutdown()
                srv_w.server_close()

    def test_ram_bounds_streaming_and_status_cache_ttl(self) -> None:
        syms_24 = list(feeder.resolve_symbols("v4"))
        self.assertEqual(len(syms_24), 24)
        base_ns = 1_770_000_000_000_000_000

        with tempfile.TemporaryDirectory(prefix="va43_ram_bounds_") as tmp:
            vdir = Path(tmp) / "vault_ram"
            for _, vd, *_ in V4_ARMS:
                (vdir / vd).mkdir(parents=True, exist_ok=True)
            ap = vdir / "M3_CycleV2"

            # 1. Generate heavy synthetic load: 5,000 trades, 25,000 queue_abort, 5,000 post_close_update,
            #    2,500 markout_update, 1,500 cycle_flush, and 2,500 regime_1m pulses x 24 symbols with mid_e8.
            with (ap / "trades.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
                for i in range(1, 5001):
                    tier = V4_DEFAULT_TIERS[i % 4]
                    sym = syms_24[i % 24]
                    ts = base_ns + i * 1_000_000_000
                    fh.write(
                        json.dumps(
                            {
                                "trade_id": i,
                                "arm": "M3CycleV2",
                                "tier": tier,
                                "symbol": sym,
                                "side": "Long" if i % 2 == 0 else "Short",
                                "qty_e8": 100_000_000,
                                "entry_px_e8": 100 * E8,
                                "exit_px_e8": 100_100_000_00,
                                "first_fill_ts_ns": ts - 10_000_000_000,
                                "close_ts_ns": ts,
                                "hold_ns": 10_000_000_000,
                                "fill_ratio": 0.9,
                                "gross_e8": 10_000_000,
                                "fee_in_e8": -100_000,
                                "fee_out_e8": -100_000,
                                "funding_e8": 0,
                                "net_e8": 10_200_000,
                                "net_bps": 10.2,
                                "exit_reason": "TakeProfitSv",
                                "wallet_after_e8": _tier_w0_usd(tier) * E8 + 10_200_000,
                                "drift_e8": 0,
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )

            with (ap / "events.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
                for i in range(25_000):
                    tier = V4_DEFAULT_TIERS[i % 4]
                    fh.write(
                        json.dumps(
                            {
                                "event_type": "queue_abort",
                                "ts_ns": base_ns + i * 1_000_000,
                                "arm": "M3CycleV2",
                                "tier": tier,
                                "symbol": syms_24[i % 24],
                                "reason": "PriceDrift",
                                "cancelled_orders": 1,
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
                for i in range(5_000):
                    tier = V4_DEFAULT_TIERS[i % 4]
                    fh.write(
                        json.dumps(
                            {
                                "event_type": "post_close_update",
                                "ts_ns": base_ns + i * 10_000_000,
                                "arm": "M3CycleV2",
                                "tier": tier,
                                "trade_id": (i % 5000) + 1,
                                "symbol": syms_24[i % 24],
                                "side": "Long",
                                "post_mfe_bps": 9.0,
                                "post_mae_bps": -1.5,
                                "hit_maker_p8": "up",
                                "completed": True,
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
                for i in range(10_000):
                    tier = V4_DEFAULT_TIERS[i % 4]
                    fh.write(
                        json.dumps(
                            {
                                "event_type": "slot_veto_signal",
                                "ts_ns": base_ns + i * 5_000_000,
                                "arm": "M3CycleV2",
                                "tier": tier,
                                "symbol": syms_24[i % 24],
                                "side": "Long",
                                "veto_kind": "slot_cap",
                                "open_slots": 6,
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
                for i in range(1, 2_501):
                    fh.write(
                        json.dumps(
                            {
                                "event_type": "markout_update",
                                "ts_ns": base_ns + i * 20_000_000,
                                "arm": "M3CycleV2",
                                "tier": "Tier100",
                                "trade_id": i,
                                "symbol": syms_24[i % 24],
                                "markout_1s_bps": 0.5,
                                "markout_5s_bps": 1.0,
                                "markout_15s_bps": 1.5,
                                "markout_60s_bps": 2.0,
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
                for i in range(1, 1_501):
                    fh.write(
                        json.dumps(
                            {
                                "event_type": "cycle_flush",
                                "ts_ns": base_ns + i * 1_000_000_000,
                                "arm": "M3CycleV2",
                                "tier": "Tier100",
                                "variant": "V2",
                                "cycle_num": i,
                                "cycle_op_gain_e8": 500_000_000,
                                "actual_red_cost_e8": 50_000_000,
                                "net_post_e8": 450_000_000,
                                "vault_transfer_e8": 225_000_000,
                                "capital_retained_e8": 225_000_000,
                                "op_wallet_after_e8": 10_225_000_000,
                                "vault_locked_after_e8": 225_000_000,
                                "reds_closed": 1,
                                "babies_spared": 1,
                                "taker_fills": 0,
                                "theta_pct": 15.0,
                                "ratio_pct": 10.0,
                                "drift_e8": 0,
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
                bb_samples = [
                    {
                        "sec_epoch": 1_770_000_000 + s_idx,
                        "mid_e8": 100 * E8 + s_idx * 100_000,
                        "mark_e8": 100_050_000_00 + s_idx * 100_000,
                        "bid_l1_e8": 500 * E8,
                        "ask_l1_e8": 480 * E8,
                        "buy_vol_1s_e8": 20 * E8,
                        "sell_vol_1s_e8": 15 * E8,
                        "spread_bps": 1.2,
                        "sigma_60s_bps": 12.0,
                        "hawkes_rho": 0.42,
                    }
                    for s_idx in range(60)
                ]
                for i in range(500):
                    tier = V4_DEFAULT_TIERS[i % 4]
                    fh.write(
                        json.dumps(
                            {
                                "event_type": "flight_blackbox_60s",
                                "ts_ns": base_ns + i * 25_000_000,
                                "arm": "M3CycleV2",
                                "tier": tier,
                                "symbol": syms_24[i % 24],
                                "side": "Long",
                                "trigger": "near_liq_10pct",
                                "entry_px_e8": 100 * E8,
                                "mark_px_e8": 90_555_000_00,
                                "mae_bps": 944.5,
                                "dist_liq_pct": 10.0,
                                "samples": bb_samples,
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
                for i in range(5_000):
                    tier = V4_DEFAULT_TIERS[i % 4]
                    fh.write(
                        json.dumps(
                            {
                                "event_type": "shield_veto_signal",
                                "ts_ns": base_ns + i * 5_000_000,
                                "arm": "M3CycleV2",
                                "tier": tier,
                                "symbol": syms_24[i % 24],
                                "side": "Long",
                                "layer": "storm_shield" if i % 2 == 0 else "vol_cap",
                                "mid_e8": 100 * E8,
                                "mark_e8": 100_050_000_00,
                                "sigma_60s_bps": 85.0,
                                "med_4h_bps": 75.0,
                                "med_2h_bps": 45.0,
                                "spread_bps": 1.2,
                                "min_bid_l1_e8": 500 * E8,
                                "min_ask_l1_e8": 480 * E8,
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )

            with (ap / "regime_1m.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
                for p in range(1, 2_501):
                    ts_ns = base_ns + p * 60_000_000_000
                    fh.write(
                        json.dumps(
                            {
                                "pulse_seq": p,
                                "ts_ns": ts_ns,
                                "arm": "M3CycleV2",
                                "btc_u_bps": 0.5,
                                "tiers": [
                                    {
                                        "tier": "Tier100",
                                        "wallet_e8": 10_000_000_000 + p * 100_000,
                                        "upnl_e8": 0,
                                        "vault_locked_e8": 50_000_000,
                                    }
                                ],
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )

            with (vdir / "market_1m.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
                sym_payload = [
                    {
                        "symbol": s,
                        "mid_e8": (100 + idx) * E8,
                        "open_mid_e8": (100 + idx) * E8,
                        "high_mid_e8": (100 + idx) * E8 + 500_000,
                        "low_mid_e8": (100 + idx) * E8 - 500_000,
                        "close_mid_e8": (100 + idx) * E8,
                        "close_mark_e8": (100 + idx) * E8 + 5_000_000,
                        "close_index_e8": (100 + idx) * E8 + 1_000_000,
                        "max_abs_basis_1m_bps": 5.0,
                        "funding_rate_e8": 10_000,
                        "min_bid_l1_e8": 500 * E8,
                        "min_ask_l1_e8": 480 * E8,
                        "buy_vol_1m_e8": 1_200 * E8,
                        "sell_vol_1m_e8": 900 * E8,
                        "max_hawkes_rho_1m": 0.42,
                        "ticks_1m": 5,
                    }
                    for idx, s in enumerate(syms_24)
                ]
                for p in range(1, 2_501):
                    ts_ns = base_ns + p * 60_000_000_000
                    fh.write(
                        json.dumps(
                            {
                                "pulse_seq": p,
                                "ts_ns": ts_ns,
                                "btc_u_bps": 0.5,
                                "symbols": sym_payload,
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )

            snaps = [
                {
                    "arm": arm,
                    "tier": tier,
                    "wallet_e8": _tier_w0_usd(tier) * E8,
                    "equity_mtm_e8": _tier_w0_usd(tier) * E8,
                    "unrealized_pnl_e8": 0,
                    "realized_net_e8": 0,
                    "max_abs_drift_e8": 0,
                }
                for arm, *_ in V4_ARMS
                for tier in V4_DEFAULT_TIERS
            ]
            (vdir / "latest_state.json").write_text(
                json.dumps(
                    {
                        "run_id": "v42_ram",
                        "pulse_seq": 2500,
                        "ts_ns": base_ns + 2500 * 60_000_000_000,
                        "events_processed": 44_000,
                        "global_max_abs_drift_e8": 0,
                        "snapshots": snaps,
                    }
                ),
                encoding="utf-8",
            )

            # 2. Measure RAM under tracemalloc during massive streaming ingestion (6x4=24)
            tracemalloc.start()
            try:
                store = web.VaultObservatoryStore(vault_dir=vdir)
                payload = store.get_audit_payload(force_health=True)
                cur_bytes, peak_bytes = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()

            cur_mib = cur_bytes / (1024.0 * 1024.0)
            peak_mib = peak_bytes / (1024.0 * 1024.0)
            print(f"[RAM_BOUNDS] cur_mib={cur_mib:.3f} MiB peak_mib={peak_mib:.3f} MiB")
            self.assertLess(cur_mib, 25.0, msg=f"tracemalloc current heap too high: {cur_mib:.3f} MiB")
            self.assertLess(peak_mib, 25.0, msg=f"tracemalloc peak heap too high: {peak_mib:.3f} MiB")

            c = store._arms["M3CycleV2"]
            self.assertEqual(c.trades_total, 5_000)
            self.assertLessEqual(len(c.trades), 2_000)
            self.assertEqual(len(c.trades), 2_000)
            self.assertLessEqual(len(c.events), 1_000)
            self.assertEqual(len(c.events), 1_000)
            self.assertLessEqual(len(c.regime_history), 1_500)
            self.assertEqual(len(c.regime_history), 1_500)
            self.assertLessEqual(len(c.tier100_series), 600)
            m3_goal = next(a for a in payload["goal_100_to_150"]["arms"] if a["arm"] == "M3CycleV2")
            self.assertLessEqual(len(m3_goal["mtm_series"]), 300)
            self.assertLessEqual(len(c.markouts_by_tid), 2_000)
            self.assertEqual(len(c.markouts_by_tid), 2_000)
            self.assertEqual(
                [
                    e
                    for e in c.events
                    if e.event_type
                    in (
                        "queue_abort",
                        "post_close_update",
                        "markout_update",
                        "slot_veto_signal",
                        "flight_blackbox_60s",
                        "shield_veto_signal",
                    )
                ],
                [],
            )
            self.assertEqual(sum(cnt for (_, et), cnt in c.event_counts.items() if et == "queue_abort"), 25_000)
            self.assertEqual(sum(cnt for (_, et), cnt in c.event_counts.items() if et == "post_close_update"), 5_000)
            self.assertEqual(sum(cnt for (_, et), cnt in c.event_counts.items() if et == "slot_veto_signal"), 10_000)
            self.assertEqual(sum(cnt for (_, et), cnt in c.event_counts.items() if et == "flight_blackbox_60s"), 500)
            self.assertEqual(sum(cnt for (_, et), cnt in c.event_counts.items() if et == "shield_veto_signal"), 5_000)
            self.assertEqual(payload["post_close_summary"]["total"], 5_000)
            self.assertEqual(payload["mid_e8_coverage"]["source"], "market_1m.jsonl")
            self.assertEqual(payload["mid_e8_coverage"]["present"], 60_000)
            self.assertEqual(payload["mid_e8_coverage"]["total"], 60_000)

            # Verify KlinesCache 1 MiB tail reader on market_1m.jsonl & 128 LRU cap
            mkt_size = (vdir / "market_1m.jsonl").stat().st_size
            self.assertGreater(mkt_size, 1024 * 1024)
            tail_rows = list(_iter_jsonl_tail(vdir / "market_1m.jsonl"))
            self.assertGreater(len(tail_rows), 0)
            self.assertLess(len(tail_rows), 2_500)

            kcache = web.KlinesCache(vault_dir=vdir, store=store, offline=True, max_entries=128)
            for idx_k in range(150):
                sym = syms_24[idx_k % 24]
                iv = ("1m", "5m", "15m", "1h")[(idx_k // 24) % 4]
                tier = V4_DEFAULT_TIERS[(idx_k // 96) % 4]
                kcache.get_klines(sym, iv, "M3CycleV2", tier, limit=30)
            self.assertLessEqual(len(kcache._cache), 128)

            # 3. Verify /api/status 2.0s TTL cache + immediate invalidation on summary_all.json appearance
            spy_calls = {"n": 0}
            orig_get_audit = store.get_audit_payload

            def _wrapped_get_audit(force_health: bool = False):
                spy_calls["n"] += 1
                return orig_get_audit(force_health=force_health)

            store.get_audit_payload = _wrapped_get_audit  # type: ignore[method-assign]
            srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_observatory_handler(store, kcache, status_cache_ttl_s=2.0))
            base_url = f"http://127.0.0.1:{srv.server_address[1]}"
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            try:
                t0 = time.monotonic()
                c1, _, b1 = _http_get(base_url, "/api/status")
                c2, _, b2 = _http_get(base_url, "/api/status")
                dt = time.monotonic() - t0
                self.assertEqual(c1, 200)
                self.assertEqual(c2, 200)
                self.assertLess(dt, 0.5)
                self.assertEqual(b1, b2)
                self.assertEqual(spy_calls["n"], 1, msg="expected /api/status TTL cache hit on second call")

                # Write summary_all.json immediately -> stat invalidation must bypass 2.0s TTL
                (vdir / "summary_all.json").write_text(
                    json.dumps(
                        {
                            "run_id": "v43_ram",
                            "global_max_abs_drift_e8": 0,
                            "arm_vaults": [],
                            "summary": {
                                "classification": "DIAGNOSTIC_ABLATION_ONLY",
                                "m_cum_ref": 344,
                                "events_total": 44_000,
                                "global_max_abs_drift_e8": 0,
                                "portfolios": snaps,
                            },
                        }
                    ),
                    encoding="utf-8",
                )
                c3, _, b3 = _http_get(base_url, "/api/status")
                self.assertEqual(c3, 200)
                self.assertEqual(spy_calls["n"], 2, msg="expected immediate cache invalidation when summary_all.json appeared")
                fin_st = json.loads(b3)
                self.assertEqual(fin_st["status"], "FINAL_SUMMARY")
                self.assertEqual(len(fin_st["portfolios"]), 64)
            finally:
                srv.shutdown()
                srv.server_close()

    def test_release_binary_24_sym_e2e_feeds_live_observatory_and_pilot_store(self) -> None:
        bin_path = _release_binary()
        tape_events = _make_24_symbol_tape()

        with tempfile.TemporaryDirectory(prefix="va4_e2e_obs_") as tmp:
            tdir = Path(tmp)
            tape_p = tdir / "tape24.ndjson"
            vault_dir = tdir / "vault_v4"
            sum_p = tdir / "summary.json"
            out_p = tdir / "events.jsonl"
            tape_p.write_text(
                "\n".join(json.dumps(ev, separators=(",", ":"), ensure_ascii=True) for ev in tape_events) + "\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    str(bin_path),
                    "paper-live-ablation",
                    "--input",
                    str(tape_p),
                    "--rtt-ms",
                    "0.0",
                    "--pulse-secs",
                    "30",
                    "--tiers",
                    "100,200,1000,2000",
                    "--vault-dir",
                    str(vault_dir),
                    "--out-jsonl",
                    str(out_p),
                    "--summary-json",
                    str(sum_p),
                    "--no-post-close-telemetry",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f"stderr={proc.stderr}")

            store = web.VaultObservatoryStore(vault_dir=vault_dir)
            kcache = web.KlinesCache(vault_dir=vault_dir, store=store, offline=True)
            srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_observatory_handler(store, kcache))
            base_url = f"http://127.0.0.1:{srv.server_address[1]}"
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            try:
                c_mx, _, _ = _http_get(base_url, "/matrix")
                self.assertEqual(c_mx, 200)

                code, _ct, body = _http_get(base_url, "/api/status")
                self.assertEqual(code, 200)
                st = json.loads(body)
                self.assertEqual(st["status"], "FINAL_SUMMARY")
                self.assertEqual(st["m_cum"], M_CUM_V4)
                self.assertEqual(st["m_cum"], 344)
                self.assertAlmostEqual(st["t_crit"], T_CRIT_V4, places=4)
                self.assertEqual(st["global_max_abs_drift_e8"], 0)
                self.assertEqual(len(st["portfolios"]), 64)
                self.assertEqual(len(st["differentials"]), 116)
                self.assertEqual(len(st["vaults_health"]), 16)
                self.assertGreater(st["feeder_health"]["events_count"], 0)
                self.assertEqual(st["post_close_summary"]["total"], 0)
                self.assertEqual(st["mid_e8_coverage"]["source"], "market_1m.jsonl")
                self.assertEqual(st["mid_e8_coverage"]["coverage_pct"], 100.0)

                code, _ct, body = _http_get(base_url, "/api/audit?format=text")
                self.assertEqual(code, 200)
                self.assertIn("VORTEX-ALFA-4.3 FORENSIC AUDIT", body.decode("utf-8"))

                code, _ct, body = _http_get(base_url, "/api/vault/M3CycleV2/trades?tier=Tier100")
                self.assertEqual(code, 200)
                self.assertGreaterEqual(json.loads(body)["total_matched"], 1)

                code, _ct, body = _http_get(base_url, "/api/vault/M4FortressV3/fifo")
                self.assertEqual(code, 200)
                self.assertEqual(len(json.loads(body)["tiers"]), 4)
            finally:
                srv.shutdown()
                srv.server_close()

            pilot = web.PilotStateStore(sum_p, out_p, None)
            p_snap = pilot.snapshot(force_health=True)
            self.assertEqual(p_snap["status"], "FINAL_SUMMARY")
            self.assertEqual(p_snap["m_cum_ref"], 344)
            self.assertEqual(p_snap["global_max_abs_drift_e8"], 0)
            self.assertEqual(len(p_snap["portfolios"]), 12)
            self.assertEqual(len(p_snap["differentials"]), 8)

    def test_live_feeder_ticker_mark_and_index_price_carryover(self) -> None:
        class _CaptureOut:
            def __init__(self) -> None:
                self.events: list[dict] = []

            def emit(self, obj: dict, flush: bool = True) -> bool:
                self.events.append(obj)
                return True

        out = _CaptureOut()
        health = feeder.FeederHealth()
        sym_set = frozenset(("SOLUSDT", "EDENUSDT"))
        tickers = {s: feeder.TickerState() for s in sym_set}
        t0 = 1_770_000_000_000_000_000

        # 1. Snapshot with markPrice + indexPrice
        feeder.handle_bybit_ticker(
            {
                "topic": "tickers.SOLUSDT",
                "type": "snapshot",
                "ts": 1_770_000_000_000,
                "data": {
                    "symbol": "SOLUSDT",
                    "fundingRate": "0.0001",
                    "nextFundingTime": "1770003600000",
                    "markPrice": "100.50",
                    "indexPrice": "100.25",
                },
            },
            t0,
            tickers,
            out,  # type: ignore[arg-type]
            health,
            symbol_set=sym_set,
        )
        self.assertEqual(len(out.events), 1)
        self.assertEqual(out.events[0]["mark_price_e8"], 10_050_000_000)
        self.assertEqual(out.events[0]["index_price_e8"], 10_025_000_000)
        self.assertFalse(out.events[0]["is_settlement"])

        # 2. Partial delta without indexPrice preserves carryover on markPrice update
        t1 = t0 + feeder.FUNDING_THROTTLE_NS
        feeder.handle_bybit_ticker(
            {
                "topic": "tickers.SOLUSDT",
                "type": "delta",
                "ts": 1_770_000_001_000,
                "data": {"symbol": "SOLUSDT", "markPrice": "100.60"},
            },
            t1,
            tickers,
            out,  # type: ignore[arg-type]
            health,
            symbol_set=sym_set,
        )
        self.assertEqual(len(out.events), 2)
        self.assertEqual(out.events[1]["mark_price_e8"], 10_060_000_000)
        self.assertEqual(out.events[1]["index_price_e8"], 10_025_000_000)

        # 3. indexPrice-only delta after throttle emits updated index_price_e8 with mark carryover
        t2 = t1 + feeder.FUNDING_THROTTLE_NS
        feeder.handle_bybit_ticker(
            {
                "topic": "tickers.SOLUSDT",
                "type": "delta",
                "ts": 1_770_000_002_000,
                "data": {"symbol": "SOLUSDT", "indexPrice": "100.30"},
            },
            t2,
            tickers,
            out,  # type: ignore[arg-type]
            health,
            symbol_set=sym_set,
        )
        self.assertEqual(len(out.events), 3)
        self.assertEqual(out.events[2]["mark_price_e8"], 10_060_000_000)
        self.assertEqual(out.events[2]["index_price_e8"], 10_030_000_000)

        # 4. Rollover settlement emits both mark_price_e8 and carryover index_price_e8
        t3 = t2 + 500_000_000
        feeder.handle_bybit_ticker(
            {
                "topic": "tickers.SOLUSDT",
                "type": "delta",
                "ts": 1_770_003_600_000,
                "data": {
                    "symbol": "SOLUSDT",
                    "fundingRate": "0.0002",
                    "nextFundingTime": "1770032400000",
                    "markPrice": "100.70",
                },
            },
            t3,
            tickers,
            out,  # type: ignore[arg-type]
            health,
            symbol_set=sym_set,
        )
        self.assertEqual(len(out.events), 4)
        self.assertTrue(out.events[3]["is_settlement"])
        self.assertEqual(out.events[3]["mark_price_e8"], 10_070_000_000)
        self.assertEqual(out.events[3]["index_price_e8"], 10_030_000_000)

        # 5. Symbol without indexPrice emits 0 on regular update and rollover settlement
        feeder.handle_bybit_ticker(
            {
                "topic": "tickers.EDENUSDT",
                "type": "snapshot",
                "ts": 1_770_000_000_000,
                "data": {
                    "symbol": "EDENUSDT",
                    "fundingRate": "-0.0001",
                    "nextFundingTime": "1770003600000",
                    "markPrice": "1.25",
                },
            },
            t0,
            tickers,
            out,  # type: ignore[arg-type]
            health,
            symbol_set=sym_set,
        )
        self.assertEqual(len(out.events), 5)
        self.assertEqual(out.events[4]["symbol"], "EDENUSDT")
        self.assertEqual(out.events[4]["mark_price_e8"], 125_000_000)
        self.assertEqual(out.events[4]["index_price_e8"], 0)
        self.assertFalse(out.events[4]["is_settlement"])

        feeder.handle_bybit_ticker(
            {
                "topic": "tickers.EDENUSDT",
                "type": "delta",
                "ts": 1_770_003_600_000,
                "data": {
                    "symbol": "EDENUSDT",
                    "fundingRate": "0.0001",
                    "nextFundingTime": "1770032400000",
                    "markPrice": "1.26",
                },
            },
            t1,
            tickers,
            out,  # type: ignore[arg-type]
            health,
            symbol_set=sym_set,
        )
        self.assertEqual(len(out.events), 6)
        self.assertTrue(out.events[5]["is_settlement"])
        self.assertEqual(out.events[5]["mark_price_e8"], 126_000_000)
        self.assertEqual(out.events[5]["index_price_e8"], 0)
        self.assertEqual(health.bybit_funding, 6)

    def test_ui01_full_history_filters_sorting_and_http400(self) -> None:
        """Verify UI-01 full-history filtering, 13-column global sorting across pages & >2000 trades, BG-05/06 cols, and HTTP 400 guards."""
        base_ns = 1_770_000_000_000_000_000
        reasons = (
            "TakeProfitSv", "BreakevenDecay", "CycleFlush", "IsolatedLiquidation",
            "PruneAntiStub", "PruneEmergency", "EofMtm",
        )
        syms = ("SOLUSDT", "LTCUSDT", "DOGEUSDT", "1000PEPEUSDT")
        with tempfile.TemporaryDirectory(prefix="va43_ui01_") as tmp:
            vdir = Path(tmp) / "vault_ui01"
            for _, vd, *_ in V4_ARMS:
                (vdir / vd).mkdir(parents=True, exist_ok=True)
            ap = vdir / "M3_CycleV2"
            rows: list[dict] = []
            for idx in range(120):
                tid = idx + 1
                ts_ns = base_ns + (idx // 3) * 10_000_000_000
                sym = syms[idx % len(syms)]
                side = "Long" if idx % 2 == 0 else "Short"
                rsn = reasons[idx % len(reasons)]
                if idx % 15 == 0:
                    net_e8 = 0
                elif idx % 3 == 0:
                    net_e8 = -(idx + 1) * 1_000_000
                else:
                    net_e8 = (idx + 1) * 1_500_000
                is_stub = (idx % 5 == 0)
                fill_r = 0.08 + (idx % 4) * 0.01 if is_stub else 0.35 + (idx % 65) * 0.01
                q_wait = None if idx in (7, 42) else ((120 - idx) * 15)
                rows.append({
                    "trade_id": tid, "arm": "M3CycleV2", "tier": "Tier100",
                    "symbol": sym, "side": side,
                    "qty_e8": 100_000_000, "entry_px_e8": 100 * E8, "exit_px_e8": 100 * E8 + 500_000,
                    "first_fill_ts_ns": ts_ns - 5_000_000_000, "close_ts_ns": ts_ns,
                    "hold_ns": (5 + ((119 - idx) * 2)) * 1_000_000_000,
                    "fill_ratio": round(fill_r, 4), "is_stub_fill": is_stub,
                    "gross_e8": net_e8 + 500_000, "fee_in_e8": ((idx % 9) + 1) * 50_000,
                    "fee_out_e8": ((idx % 7) + 1) * 50_000, "funding_e8": 0,
                    "net_e8": net_e8, "net_bps": round((net_e8 / E8) * 12.0, 2),
                    "mfe_bps": round(5.0 + ((idx * 17) % 120), 2),
                    "mae_bps": round(1.0 + ((idx * 13) % 95), 2),
                    "exit_reason": rsn, "wallet_after_e8": 100 * E8 + net_e8, "drift_e8": 0,
                    "queue_wait_ms": q_wait, "l1_ratio_at_fill": 0.42,
                    "vetoes_caused_while_open": idx % 4, "tp_clamped_16": 1 if idx % 3 == 0 else 0,
                    "age_at_max_mae_s": 10 + (idx % 30),
                    "exit_tfi_10s": round(-0.5 + (idx % 10) * 0.1, 2),
                    "exit_sigma_15m_bps": round(25.0 + idx * 0.25, 2),
                    "exit_er_5m": round(0.1 + (idx % 9) * 0.1, 2),
                    "exit_opp_l5_e8": (400 + idx) * E8,
                    "exit_queue_wait_ms": 150 + idx * 5,
                })
            # Guarantee one extreme net outlier buried on early pages in default ts-desc order
            rows[5]["net_e8"] = -900_000_000
            rows[5]["net_bps"] = -250.0
            rows[5]["mae_bps"] = 890.0
            rows[5]["mfe_bps"] = 199.5
            rows[5]["gross_e8"] = -899_500_000
            (ap / "trades.jsonl").write_text(
                "\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n",
                encoding="utf-8",
            )
            (vdir / "latest_state.json").write_text(
                json.dumps({
                    "run_id": "v43_ui01", "pulse_seq": 1, "ts_ns": base_ns + 500_000_000_000,
                    "events_processed": 120, "global_max_abs_drift_e8": 0,
                    "snapshots": [{"arm": "M3CycleV2", "tier": "Tier100", "wallet_e8": 100 * E8, "equity_mtm_e8": 100 * E8, "unrealized_pnl_e8": 0, "realized_net_e8": 0, "max_abs_drift_e8": 0}],
                }),
                encoding="utf-8",
            )

            store = web.VaultObservatoryStore(vault_dir=vdir)
            kcache = web.KlinesCache(vault_dir=vdir, store=store, offline=True)
            srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_observatory_handler(store, kcache))
            base_url = f"http://127.0.0.1:{srv.server_address[1]}"
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            try:
                # 1. Combined filters over >1 page
                c, _, b = _http_get(base_url, "/api/vault/M3CycleV2/trades?tier=Tier100&side=long&pnl=pos&stub=exclude&limit=10&offset=0")
                self.assertEqual(c, 200)
                d = json.loads(b)
                self.assertEqual(d["unfiltered_total"], 120)
                self.assertLess(d["filtered_total"], 120)
                self.assertEqual(d["total"], d["filtered_total"])
                self.assertEqual(len(d["items"]), min(10, d["filtered_total"]))
                self.assertEqual(d["applied_filters"], {"symbol": "", "side": "Long", "reason": "", "pnl": "pos", "stub": "exclude"})
                self.assertEqual(set(d["available_reasons"]), set(reasons))
                for s in syms:
                    self.assertIn(s, d["available_symbols"])
                for it in d["items"]:
                    self.assertEqual(it["side"], "Long")
                    self.assertGreater(it["net_e8"], 0)
                    self.assertFalse(it["is_stub_fill"])
                    for k in (
                        "queue_wait_ms", "l1_ratio_at_fill", "vetoes_caused_while_open",
                        "tp_clamped_16", "age_at_max_mae_s",
                        "exit_tfi_10s", "exit_sigma_15m_bps", "exit_er_5m",
                        "exit_opp_l5_e8", "exit_queue_wait_ms",
                    ):
                        self.assertIn(k, it)
                        if k.startswith("exit_"):
                            self.assertIsNotNone(it[k])

                for pnl_f, pred in (("neg", lambda x: x["net_e8"] < 0), ("zero", lambda x: x["net_e8"] == 0)):
                    c, _, b = _http_get(base_url, f"/api/vault/M3CycleV2/trades?tier=Tier100&pnl={pnl_f}&limit=200")
                    self.assertEqual(c, 200)
                    res = json.loads(b)
                    self.assertGreater(res["filtered_total"], 0)
                    self.assertTrue(all(pred(x) for x in res["items"]))

                c, _, b = _http_get(base_url, "/api/vault/M3CycleV2/trades?tier=Tier100&stub=only&exit_reason=TakeProfitSv")
                self.assertEqual(c, 200)
                res_s = json.loads(b)
                self.assertTrue(all(x["is_stub_fill"] and x["exit_reason"] == "TakeProfitSv" for x in res_s["items"]))

                # 2. Global sort across all 13 whitelist columns (both asc & desc)
                sort_extractors = {
                    "ts": lambda x: x["ts_ns"],
                    "symbol": lambda x: x["symbol"],
                    "side": lambda x: x["side"],
                    "fill_ratio": lambda x: x["fill_ratio"],
                    "gross": lambda x: x["gross_usd"],
                    "fees": lambda x: x["fees_usd"],
                    "net_bps": lambda x: x["net_bps"],
                    "net": lambda x: x["net_e8"],
                    "hold_s": lambda x: x["hold_secs"],
                    "reason": lambda x: x["exit_reason"],
                    "mae_bps": lambda x: x["mae_bps"],
                    "mfe_bps": lambda x: x["mfe_bps"],
                    "queue_wait_ms": lambda x: x["queue_wait_ms"],
                }
                for col, ext in sort_extractors.items():
                    c_d, _, b_d = _http_get(base_url, f"/api/vault/M3CycleV2/trades?tier=Tier100&sort_by={col}&sort_dir=desc&limit=10&offset=0")
                    c_a, _, b_a = _http_get(base_url, f"/api/vault/M3CycleV2/trades?tier=Tier100&sort_by={col}&sort_dir=asc&limit=10&offset=0")
                    self.assertEqual(c_d, 200, msg=col)
                    self.assertEqual(c_a, 200, msg=col)
                    dd, da = json.loads(b_d), json.loads(b_a)
                    vals_d = [ext(it) for it in dd["items"] if ext(it) is not None]
                    vals_a = [ext(it) for it in da["items"] if ext(it) is not None]
                    self.assertEqual(vals_d, sorted(vals_d, reverse=True), msg=f"desc order failed for {col}")
                    self.assertEqual(vals_a, sorted(vals_a), msg=f"asc order failed for {col}")

                # Confirm extreme row from early history (page 12 in default ts desc) moves to row 0 on sort_by=net&sort_dir=asc
                default_p0 = json.loads(_http_get(base_url, "/api/vault/M3CycleV2/trades?tier=Tier100&limit=10&offset=0")[2])
                self.assertNotIn(6, [it["trade_id"] for it in default_p0["items"]])
                net_asc_p0 = json.loads(_http_get(base_url, "/api/vault/M3CycleV2/trades?tier=Tier100&sort_by=net&sort_dir=asc&limit=10&offset=0")[2])
                self.assertEqual(net_asc_p0["items"][0]["trade_id"], 6)
                mae_desc_p0 = json.loads(_http_get(base_url, "/api/vault/M3CycleV2/trades?tier=Tier100&sort_by=mae_bps&sort_dir=desc&limit=10&offset=0")[2])
                self.assertEqual(mae_desc_p0["items"][0]["trade_id"], 6)
                # Deterministic tie-break on equal ts_ns: trade_id desc vs asc
                ts_desc_0 = default_p0["items"][:3]
                self.assertEqual([it["trade_id"] for it in ts_desc_0], [120, 119, 118])
                # queue_wait_ms None safety: 2 rows with None must trail at end in both asc and desc
                q_all_a = json.loads(_http_get(base_url, "/api/vault/M3CycleV2/trades?tier=Tier100&sort_by=queue_wait_ms&sort_dir=asc&limit=120")[2])
                self.assertIsNone(q_all_a["items"][-1]["queue_wait_ms"])
                self.assertIsNone(q_all_a["items"][-2]["queue_wait_ms"])

                # 3. HTTP 400 validation errors
                for bad in (
                    "/api/vault/M3CycleV2/trades?tier=Tier100&side=ALL",
                    "/api/vault/M3CycleV2/trades?tier=Tier100&side=Buy",
                    "/api/vault/M3CycleV2/trades?tier=Tier100&pnl=all",
                    "/api/vault/M3CycleV2/trades?tier=Tier100&pnl=invalid",
                    "/api/vault/M3CycleV2/trades?tier=Tier100&stub=yes",
                    "/api/vault/M3CycleV2/trades?tier=Tier100&sort_by=unknown_col",
                    "/api/vault/M3CycleV2/trades?tier=Tier100&sort_dir=up",
                    "/api/vault/M3CycleV2/trades?tier=Tier100&reason=Todos",
                    "/api/vault/M3CycleV2/trades?tier=Tier100&exit_reason=ALL",
                    "/api/vault/M3CycleV2/trades?tier=Tier100&reason=TakeProfitSv&exit_reason=CycleFlush",
                    "/api/trades?arm=M3CycleV2&tier=Tier100&sort_by=bad",
                ):
                    b_code, _, _ = _http_get(base_url, bad)
                    self.assertEqual(b_code, 400, msg=f"expected HTTP 400 on {bad}, got {b_code}")

                # 4. Full-history disk fallback when trades_total > _TRADES_MAXLEN (2400 > 2000)
                ap_ref = vdir / "M3_Ref"
                with (ap_ref / "trades.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
                    for i in range(1, 2401):
                        ts_i = base_ns + i * 1_000_000_000
                        is_early_liq = (i == 1)
                        fh.write(json.dumps({
                            "trade_id": i, "arm": "M3Ref", "tier": "Tier100",
                            "symbol": "SOLUSDT", "side": "Short" if is_early_liq else "Long",
                            "qty_e8": 100_000_000, "entry_px_e8": 100 * E8, "exit_px_e8": 100 * E8,
                            "first_fill_ts_ns": ts_i - 5_000_000_000, "close_ts_ns": ts_i, "hold_ns": 5_000_000_000,
                            "fill_ratio": 1.0, "is_stub_fill": False,
                            "gross_e8": -999_000_000 if is_early_liq else 10_000_000,
                            "fee_in_e8": 0, "fee_out_e8": 0, "funding_e8": 0,
                            "net_e8": -999_000_000 if is_early_liq else 10_000_000,
                            "net_bps": -900.0 if is_early_liq else 10.0,
                            "exit_reason": "IsolatedLiquidation" if is_early_liq else "TakeProfitSv",
                            "wallet_after_e8": 100 * E8, "drift_e8": 0,
                        }, separators=(",", ":")) + "\n")
                res_liq = json.loads(_http_get(base_url, "/api/vault/M3Ref/trades?tier=Tier100&reason=IsolatedLiquidation")[2])
                self.assertEqual(len(store._arms["M3Ref"].trades), 2000)
                self.assertEqual(store._arms["M3Ref"].trades_total, 2400)
                self.assertEqual(res_liq["unfiltered_total"], 2400)
                self.assertEqual(res_liq["filtered_total"], 1)
                self.assertEqual(res_liq["items"][0]["trade_id"], 1)
                res_net_asc = json.loads(_http_get(base_url, "/api/vault/M3Ref/trades?tier=Tier100&sort_by=net&sort_dir=asc&limit=5")[2])
                self.assertEqual(res_net_asc["items"][0]["trade_id"], 1)
            finally:
                srv.shutdown()
                srv.server_close()

    def test_ui01_html_controls_aria_sort_tab4_and_legacy(self) -> None:
        """Verify UI-01 filter controls, Limpiar filtros, aria-sort headers, 0 CDNs, and 0 ALL/Todos on / and /legacy."""
        with tempfile.TemporaryDirectory(prefix="va43_ui01_html_") as tmp:
            vdir = Path(tmp) / "vault_html"
            _seed_rich_16_vault_fixture(vdir)
            store = web.VaultObservatoryStore(vault_dir=vdir)
            kcache = web.KlinesCache(vault_dir=vdir, store=store, offline=True)
            srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_observatory_handler(store, kcache))
            base_url = f"http://127.0.0.1:{srv.server_address[1]}"
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            try:
                for route, ids, clear_id, head_id in (
                    ("/", ("trSym", "trSide", "trReason", "trPnl", "trStub", "trSize"), "btnTrClear", "trHead"),
                    ("/legacy", ("fSym", "fSide", "fReason", "fPnl", "fStub", "fSize"), "btnLegClear", "legTrHead"),
                ):
                    code, _, body = _http_get(base_url, route)
                    self.assertEqual(code, 200)
                    html = body.decode("utf-8")
                    self.assertNotRegex(html, r"https?://", msg=f"external URL found in {route}")
                    for cid in ids:
                        self.assertIn(f'id="{cid}"', html, msg=f"missing filter control {cid} in {route}")
                    self.assertIn(f'id="{clear_id}"', html)
                    self.assertIn(">Limpiar filtros</button>", html)
                    self.assertIn(f'<tr id="{head_id}">', html)
                    self.assertIn('data-sort="ts" aria-sort="descending"', html)
                    self.assertIn('data-sort="net" aria-sort="none"', html)
                    self.assertIn('data-sort="reason" aria-sort="none"', html)
                    self.assertIn("filtrados (de", html)
                    for bad_opt in ('value="ALL"', 'value="Todos"', 'value="todas"', 'value="*"'):
                        self.assertNotIn(bad_opt, html)
            finally:
                srv.shutdown()
                srv.server_close()

    def test_v43_telemetry_bv01_bv06_bg01_bv04_and_ram_under_25_mib(self) -> None:
        """Verify BV-01 L5, BV-06 RSS, BG-01 [1T] + BG-04/06, BV-04 fast-skip & tracemalloc peak < 25 MiB."""
        base_ns = 1_770_000_000_000_000_000
        syms_24 = list(feeder.resolve_symbols("v4"))
        with tempfile.TemporaryDirectory(prefix="va43_tel_ram_") as tmp:
            vdir = Path(tmp) / "vault_v43"
            for _, vd, *_ in V4_ARMS:
                (vdir / vd).mkdir(parents=True, exist_ok=True)
            ap_f3 = vdir / "M4_FortressV3"
            ap_v2 = vdir / "M3_CycleV2"

            # 1. market_1m.jsonl with 600 non-null L5 rows and 400 null carryover rows (total 1000)
            with (vdir / "market_1m.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
                for p in range(1, 51):
                    ts_ns = base_ns + p * 60_000_000_000
                    sym_rows = []
                    for idx, s in enumerate(syms_24[:20]):
                        has_l5 = (idx < 12)
                        sym_rows.append({
                            "symbol": s, "mid_e8": (100 + idx) * E8,
                            "open_mid_e8": (100 + idx) * E8, "high_mid_e8": (100 + idx) * E8,
                            "low_mid_e8": (100 + idx) * E8, "close_mid_e8": (100 + idx) * E8,
                            "min_bid_l5_e8": 5_000 * E8 if has_l5 else None,
                            "min_ask_l5_e8": 4_900 * E8 if has_l5 else None,
                            "ticks_1m": 5 if has_l5 else 0,
                        })
                    fh.write(json.dumps({"pulse_seq": p, "ts_ns": ts_ns, "btc_u_bps": 0.2, "symbols": sym_rows}, separators=(",", ":")) + "\n")

            # 2. Heavy BG-01/04/06 (3,000) + flight_blackbox_60s (1,000 x 60 samples) + feeder_status BV-06
            bb_samples = [
                {
                    "sec_epoch": 1_770_000_000 + si, "mid_e8": 100 * E8, "mark_e8": 100 * E8,
                    "bid_l1_e8": 500 * E8, "ask_l1_e8": 500 * E8,
                    "buy_vol_1s_e8": 10 * E8, "sell_vol_1s_e8": 10 * E8,
                    "spread_bps": 1.0, "sigma_60s_bps": 15.0, "hawkes_rho": 0.3,
                }
                for si in range(60)
            ]
            hits = ("Plus20", "Minus10", "Timeout")
            trigs = ("fast_dd_500bp", "near_liq_10pct", "isolated_liquidation")
            with (ap_f3 / "events.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
                for idx, st_nm in enumerate(("STARTUP", "HEALTH", "RSS_15M", "SHUTDOWN")):
                    fh.write(json.dumps({
                        "event_type": "feeder_status", "ts_ns": base_ns + (idx + 1) * 1_000_000_000,
                        "arm": "M4FortressV3", "status": st_nm, "detail": "ok",
                        "engine_rss_kib": 40_000 + idx * 2_000 + 2_128,
                        "feeder_rss_kib": 25_000 + idx * 2_000 + 240,
                    }, separators=(",", ":")) + "\n")
                for i in range(3000):
                    is_m10 = (hits[i % 3] == "Minus10")
                    fh.write(json.dumps({
                        "event_type": "post_tp_first_hit_60s", "ts_ns": base_ns + 10_000_000_000 + i,
                        "arm": "M4FortressV3", "tier": "Tier100", "trade_id": i + 1,
                        "symbol": syms_24[i % 24], "side": "Long", "tp_target_bps": 12.0,
                        "mo_5s_bps": 2.0, "mo_15s_bps": 4.0, "mo_60s_bps": 6.0,
                        "post_mfe_60s_bps": 21.0, "post_mae_60s_bps": -3.0,
                        "first_hit_10_20": hits[i % 3], "first_hit_ms": 1200 + (i % 500), "eof_truncated": False,
                        "tp_p4_hit": "hit_up" if i % 2 == 0 else "timeout",
                        "tp_p8_hit": "hit_up" if i % 3 == 0 else "timeout",
                        "tp_p12_hit": "hit_up" if i % 6 == 0 else "timeout",
                        "run_5_15_hit": "plus_b" if i % 2 == 0 else "minus_a",
                        "run_8_15_hit": "plus_b" if i % 3 == 0 else "timeout",
                        "run_10_15_hit": "plus_b" if i % 5 == 0 else "timeout",
                        "stop10_hit_spread_bps": 2.5 if is_m10 else None,
                        "stop10_hit_same_l5_e8": (400 * E8) if is_m10 else None,
                        "exit_queue_wait_ms": 120 + (i % 3) * 30,
                    }, separators=(",", ":")) + "\n")
            with (ap_v2 / "events.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
                for i in range(1000):
                    fh.write(json.dumps({
                        "event_type": "flight_blackbox_60s", "ts_ns": base_ns + 20_000_000_000 + i,
                        "arm": "M3CycleV2", "tier": V4_DEFAULT_TIERS[i % 4], "trade_id": i + 1,
                        "symbol": syms_24[i % 24], "side": "Short", "trigger": trigs[i % 3],
                        "entry_px_e8": 100 * E8, "mark_px_e8": 95 * E8, "mae_bps": 520.0,
                        "dist_liq_pct": 12.0, "samples": bb_samples,
                    }, separators=(",", ":")) + "\n")

            snaps = [
                {
                    "arm": arm, "tier": tier, "wallet_e8": _tier_w0_usd(tier) * E8,
                    "equity_mtm_e8": _tier_w0_usd(tier) * E8, "unrealized_pnl_e8": 0,
                    "realized_net_e8": 0, "max_abs_drift_e8": 0,
                }
                for arm, *_ in V4_ARMS for tier in V4_DEFAULT_TIERS
            ]
            (vdir / "latest_state.json").write_text(json.dumps({
                "run_id": "v43_tel", "pulse_seq": 50, "ts_ns": base_ns + 3_000_000_000_000,
                "events_processed": 4004, "global_max_abs_drift_e8": 0, "snapshots": snaps,
            }), encoding="utf-8")

            tracemalloc.start()
            try:
                store = web.VaultObservatoryStore(vault_dir=vdir)
                payload = store.get_audit_payload(force_health=True)
                cur_b, peak_b = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            cur_mib = cur_b / (1024.0 * 1024.0)
            peak_mib = peak_b / (1024.0 * 1024.0)
            print(f"[RAM_BOUNDS_V43] cur_mib={cur_mib:.3f} MiB peak_mib={peak_mib:.3f} MiB")
            self.assertLess(cur_mib, 25.0)
            self.assertLess(peak_mib, 25.0)

            self.assertEqual(payload["l5_bv01_present"], 600)
            self.assertEqual(payload["l5_bv01_total"], 1000)
            self.assertEqual(payload["rss_kib"], {"engine_rss_kib": 48128, "feeder_rss_kib": 31240})
            self.assertEqual(payload["bg01_events"], {
                "total": 3000, "plus20": 1000, "minus10": 1000, "timeout": 1000,
                "plus_b": 1000, "minus_a": 1000,
            })
            bg1t = payload["bg01_1t"]
            self.assertEqual(bg1t["total"], 3000)
            self.assertEqual(bg1t["plus_b"], 1000)
            self.assertEqual(bg1t["minus_a"], 1000)
            self.assertEqual(bg1t["timeout"], 1000)
            self.assertEqual(bg1t["bg04"]["tp_p4_hit"]["count"], 1500)
            self.assertEqual(bg1t["bg04"]["tp_p8_hit"]["count"], 1000)
            self.assertEqual(bg1t["bg04"]["tp_p12_hit"]["count"], 500)
            self.assertEqual(bg1t["bg04"]["run_5_15_hit"]["count"], 1500)
            self.assertEqual(bg1t["bg04"]["run_8_15_hit"]["count"], 1000)
            self.assertEqual(bg1t["bg04"]["run_10_15_hit"]["count"], 600)
            self.assertEqual(bg1t["bg06"]["stop10_hit_count"], 1000)
            self.assertAlmostEqual(float(bg1t["bg06"]["stop10_hit_spread_bps_avg"]), 2.5, places=3)
            self.assertAlmostEqual(float(bg1t["bg06"]["stop10_hit_same_l5_e8_avg"]), float(400 * E8), places=1)
            self.assertAlmostEqual(float(bg1t["bg06"]["exit_queue_wait_ms_avg"]), 150.0, places=2)
            self.assertEqual(payload["flight_bb"], {"total": 1000, "fast_dd_500bp": 334, "near_liq_10pct": 333, "isolated_liquidation": 333})

            # Fast-skip invariants
            c_f3 = store._arms["M4FortressV3"]
            c_v2 = store._arms["M3CycleV2"]
            self.assertEqual(c_f3.bg01_post_tp_count, 3000)
            self.assertLessEqual(len(c_f3.bg01_recent), 25)
            self.assertEqual([e for e in c_f3.events if e.event_type == "post_tp_first_hit_60s"], [])
            self.assertEqual([e for e in c_v2.events if e.event_type == "flight_blackbox_60s"], [])

            kcache = web.KlinesCache(vault_dir=vdir, store=store, offline=True)
            srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_observatory_handler(store, kcache))
            base_url = f"http://127.0.0.1:{srv.server_address[1]}"
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            try:
                st = json.loads(_http_get(base_url, "/api/status")[2])
                aud = json.loads(_http_get(base_url, "/api/audit")[2])
                aud_txt = _http_get(base_url, "/api/audit?format=text")[2].decode("utf-8")
                for obj in (st, aud):
                    self.assertEqual(obj["l5_bv01_present"], 600)
                    self.assertEqual(obj["l5_bv01_total"], 1000)
                    self.assertEqual(obj["rss_kib"], {"engine_rss_kib": 48128, "feeder_rss_kib": 31240})
                    self.assertEqual(obj["bg01_events"]["total"], 3000)
                    self.assertEqual(obj["bg01_1t"]["total"], 3000)
                    self.assertEqual(obj["flight_bb"]["fast_dd_500bp"], 334)
                self.assertIn("L5_BV01=600/1000", aud_txt)
                self.assertIn("rss_kib(eng=48128,feed=31240)", aud_txt)
                self.assertIn("BG01_1T=3000 (+B=1000/-A=1000/to=1000)", aud_txt)
                self.assertIn("BG01_1T[ALL]: n=3000", aud_txt)
                self.assertIn("BG04(", aud_txt)
                self.assertIn("BG06(", aud_txt)
                self.assertIn("flight_bb(fast500=334,near10=333,liq=333)", aud_txt)
                ev_bg = json.loads(_http_get(base_url, "/api/vault/M4FortressV3/events?tier=Tier100&event_type=post_tp_first_hit_60s")[2])
                self.assertEqual(ev_bg["total_matched"], 3000)
                self.assertEqual(ev_bg["items"], [])
            finally:
                srv.shutdown()
                srv.server_close()

    def test_retrocompat_v41_v421_zero_errors_and_sort_none_safe(self) -> None:
        """Verify 11-vault V4.2.1 legacy vault without V4.3 fields loads cleanly and sorts safely on None fields."""
        base_ns = 1_770_000_000_000_000_000
        m1_ref, m1_v1, m1_v2 = "M1" + "Ref", "M1" + "CycleV1", "M1" + "CycleV2"
        m1_f3, m3_v1, m4_v1, m4_v2 = "M1" + "FortressV3", "M3" + "CycleV1", "M4" + "CycleV1", "M4" + "CycleV2"
        v421_arms = (
            (m1_ref, "M1_" + "Ref"),
            (m1_v1, "M1_" + "CycleV1"),
            (m1_v2, "M1_" + "CycleV2"),
            (m1_f3, "M1_" + "FortressV3"),
            ("M3Ref", "M3_Ref"),
            (m3_v1, "M3_" + "CycleV1"),
            ("M3CycleV2", "M3_CycleV2"),
            ("M4Ref", "M4_Ref"),
            (m4_v1, "M4_" + "CycleV1"),
            (m4_v2, "M4_" + "CycleV2"),
            ("M4FortressV3", "M4_FortressV3"),
        )
        self.assertEqual(len(v421_arms), 11)
        with tempfile.TemporaryDirectory(prefix="va43_retro_v421_") as tmp:
            vdir = Path(tmp) / "vault_v421"
            for arm, vd in v421_arms:
                ap = vdir / vd
                ap.mkdir(parents=True, exist_ok=True)
                (ap / "events.jsonl").write_text(
                    json.dumps({"event_type": "feeder_status", "ts_ns": base_ns, "arm": arm, "status": "HEALTH", "detail": "v421"}) + "\n",
                    encoding="utf-8",
                )
            (vdir / ("M1_" + "Ref") / "trades.jsonl").write_text(
                "\n".join([
                    json.dumps({
                        "trade_id": 1, "arm": m1_ref, "tier": "Tier100", "symbol": "SOLUSDT", "side": "Long",
                        "qty_e8": E8, "entry_px_e8": 100 * E8, "exit_px_e8": 101 * E8,
                        "close_ts_ns": base_ns + 1_000_000_000, "hold_ns": 10_000_000_000,
                        "fill_ratio": 1.0, "gross_e8": 10_000_000, "fee_in_e8": 100_000, "fee_out_e8": 100_000,
                        "funding_e8": 0, "net_e8": 9_800_000, "net_bps": 9.8, "exit_reason": "TakeProfitSv",
                        "wallet_after_e8": 100 * E8, "drift_e8": 0,
                    }),
                    json.dumps({
                        "trade_id": 2, "arm": m1_ref, "tier": "Tier100", "symbol": "DOGEUSDT", "side": "Short",
                        "qty_e8": E8, "entry_px_e8": 20_000_000, "exit_px_e8": 19_000_000,
                        "close_ts_ns": base_ns + 2_000_000_000, "hold_ns": 15_000_000_000,
                        "fill_ratio": 0.5, "gross_e8": 5_000_000, "fee_in_e8": 50_000, "fee_out_e8": 50_000,
                        "funding_e8": 0, "net_e8": 4_900_000, "net_bps": 4.9, "exit_reason": "CycleFlush",
                        "wallet_after_e8": 100 * E8, "drift_e8": 0,
                    }),
                ]) + "\n",
                encoding="utf-8",
            )
            (vdir / ("M1_" + "FortressV3") / "trades.jsonl").write_text(
                json.dumps({
                    "trade_id": 10, "arm": m1_f3, "tier": "Tier100", "symbol": "SOLUSDT", "side": "Long",
                    "qty_e8": E8, "entry_px_e8": 100 * E8, "exit_px_e8": 102 * E8,
                    "close_ts_ns": base_ns + 3_000_000_000, "hold_ns": 20_000_000_000,
                    "fill_ratio": 1.0, "gross_e8": 20_000_000, "fee_in_e8": 100_000, "fee_out_e8": 100_000,
                    "funding_e8": 0, "net_e8": 19_800_000, "net_bps": 19.8, "exit_reason": "TakeProfitSv",
                    "wallet_after_e8": 100 * E8, "drift_e8": 0,
                }) + "\n",
                encoding="utf-8",
            )
            (vdir / "market_1m.jsonl").write_text(
                json.dumps({
                    "pulse_seq": 1, "ts_ns": base_ns + 60_000_000_000, "btc_u_bps": 0.1,
                    "symbols": [{"symbol": "SOLUSDT", "mid_e8": 100 * E8, "open_mid_e8": 100 * E8, "high_mid_e8": 100 * E8, "low_mid_e8": 100 * E8, "close_mid_e8": 100 * E8, "ticks_1m": 3}],
                }) + "\n",
                encoding="utf-8",
            )
            snaps = [{"arm": a, "tier": t, "wallet_e8": _tier_w0_usd(t) * E8, "equity_mtm_e8": _tier_w0_usd(t) * E8, "unrealized_pnl_e8": 0, "realized_net_e8": 0, "max_abs_drift_e8": 0} for a, _ in v421_arms for t in V4_DEFAULT_TIERS]
            (vdir / "latest_state.json").write_text(json.dumps({"run_id": "v421_retro", "pulse_seq": 1, "ts_ns": base_ns + 60_000_000_000, "events_processed": 10, "global_max_abs_drift_e8": 0, "snapshots": snaps}), encoding="utf-8")

            store = web.VaultObservatoryStore(vault_dir=vdir)
            kcache = web.KlinesCache(vault_dir=vdir, store=store, offline=True)
            srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_observatory_handler(store, kcache))
            base_url = f"http://127.0.0.1:{srv.server_address[1]}"
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            try:
                st = json.loads(_http_get(base_url, "/api/status")[2])
                self.assertEqual(len(st["active_arms"]), 11)
                self.assertEqual(len(st["portfolios"]), 44)
                self.assertEqual(len(st["heatmap"]), 11)
                self.assertEqual(len(st["vaults_health"]), 11)
                self.assertEqual(st["l5_bv01_present"], 0)
                self.assertEqual(st["l5_bv01_total"], 1)
                self.assertEqual(st["rss_kib"], {"engine_rss_kib": 0, "feeder_rss_kib": 0})
                self.assertEqual(st["bg01_events"]["total"], 0)
                aud_txt = _http_get(base_url, "/api/audit?format=text")[2].decode("utf-8")
                self.assertIn("L5_BV01=0/1", aud_txt)
                self.assertIn("rss_kib(eng=0,feed=0)", aud_txt)
                self.assertIn("BG01_1T=0", aud_txt)
                for sd in ("asc", "desc"):
                    c_tr, _, b_tr = _http_get(base_url, f"/api/vault/{m1_ref}/trades?tier=Tier100&sort_by=queue_wait_ms&sort_dir={sd}")
                    self.assertEqual(c_tr, 200)
                    tr_d = json.loads(b_tr)
                    self.assertEqual(tr_d["filtered_total"], 2)
                    self.assertIsNone(tr_d["items"][0]["queue_wait_ms"])
                c_f3, _, b_f3 = _http_get(base_url, f"/api/vault/{m1_f3}/trades?tier=Tier100")
                self.assertEqual(c_f3, 200)
                self.assertEqual(json.loads(b_f3)["filtered_total"], 1)
            finally:
                srv.shutdown()
                srv.server_close()

    def test_v43_d_target_v3_v4_cycle_target_flush_and_exp05_dir_drift_telemetry(self) -> None:
        """Verify TargetMtmAll (+1%/+3%), CycleTargetFlush events/trades, EXP_05 dir_drift telemetry & tracemalloc < 25 MiB."""
        with tempfile.TemporaryDirectory(prefix="va43d_obs_") as tmp:
            vdir = Path(tmp) / "vault_v43d"
            _seed_rich_16_vault_fixture(vdir)

            # Inject EXP_05 dir_drift shield_veto_signal + CycleTargetFlush trade on M4_TargetV3 & M4_TargetV4
            base_ns = 1_770_000_000_000_000_000
            for arm, sub in (("M4TargetV3", "M4_TargetV3"), ("M4TargetV4", "M4_TargetV4")):
                ev_p = vdir / sub / "events.jsonl"
                with ev_p.open("a", encoding="utf-8", newline="\n") as fh:
                    fh.write(
                        json.dumps(
                            {
                                "event_type": "shield_veto_signal",
                                "ts_ns": base_ns + 500_000_000_000,
                                "arm": arm,
                                "tier": "Tier100",
                                "symbol": "SOLUSDT",
                                "side": "Short",
                                "layer": "dir_drift",
                                "mid_e8": 106 * E8,
                                "mark_e8": 106 * E8,
                                "sigma_60s_bps": 14.0,
                                "med_4h_bps": 18.0,
                                "med_2h_bps": 12.0,
                                "spread_bps": 1.1,
                                "min_bid_l1_e8": 500 * E8,
                                "min_ask_l1_e8": 480 * E8,
                                "dir_drift_6h_bps": 642.5,
                            }
                        )
                        + "\n"
                    )
                tr_p = vdir / sub / "trades.jsonl"
                with tr_p.open("a", encoding="utf-8", newline="\n") as fh:
                    fh.write(
                        json.dumps(
                            {
                                "run_id": "v43d_test",
                                "trade_id": 9901,
                                "arm": arm,
                                "tier": "Tier100",
                                "symbol": "SOLUSDT",
                                "side": "Long",
                                "qty_e8": 100_000_000,
                                "entry_px_e8": 100 * E8,
                                "exit_px_e8": 104 * E8,
                                "close_ts_ns": base_ns + 505_000_000_000,
                                "hold_ns": 120_000_000_000,
                                "fill_ratio": 1.0,
                                "is_stub_fill": False,
                                "gross_e8": 400_000_000,
                                "fee_in_e8": 200_000,
                                "fee_out_e8": 550_000,
                                "funding_e8": 0,
                                "net_e8": 399_250_000,
                                "net_bps": 399.25,
                                "exit_reason": "CycleTargetFlush",
                                "wallet_after_e8": 10_399_250_000,
                                "drift_e8": 0,
                                "exit_queue_wait_ms": 0,
                                "prune_rule": "None",
                            }
                        )
                        + "\n"
                    )

            tracemalloc.start()
            try:
                store = web.VaultObservatoryStore(vault_dir=vdir)
                kcache = web.KlinesCache(vault_dir=vdir, store=store, offline=True)
                srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_observatory_handler(store, kcache, status_cache_ttl_s=0.0))
                base_url = f"http://127.0.0.1:{srv.server_address[1]}"
                th = threading.Thread(target=srv.serve_forever, daemon=True)
                th.start()
                try:
                    st = json.loads(_http_get(base_url, "/api/status")[2])
                    by_key = {(p["arm"], p["tier"]): p for p in st["portfolios"]}
                    self.assertEqual(sum(1 for p in st["portfolios"] if p.get("is_target")), 28)
                    self.assertEqual(sum(1 for p in st["portfolios"] if p.get("is_manual")), 12)
                    self.assertEqual(sum(1 for p in st["portfolios"] if p.get("uses_dir_drift")), 12)
                    for p in st["portfolios"]:
                        if p["arm"] in ("M3TargetV3", "M5HeavyTargetV3", "M4TargetV3"):
                            self.assertTrue(p["is_target"])
                            self.assertEqual(p["target_bps"], 100)
                            self.assertAlmostEqual(p["target_pct"], 1.0, places=3)
                            self.assertEqual(p["cycle_state"], "TARGET_ARMED")
                        elif p["arm"] == "M4TargetV4":
                            self.assertTrue(p["is_target"])
                            exp_bps = 300 if p["tier"] in ("Tier100", "Tier200") else 100
                            self.assertEqual(p["target_bps"], exp_bps)
                            self.assertEqual(p["cycle_state"], "TARGET_ARMED")
                        elif p["arm"] in ("M3Target01", "M5HeavyTarget01", "M4Target01"):
                            self.assertTrue(p["is_target"])
                            self.assertTrue(p["is_target01"])
                            exp_bps = 10 if p["tier"] in ("Tier100", "Tier200") else 7
                            self.assertEqual(p["target_bps"], exp_bps)
                            self.assertEqual(p["cycle_state"], "TARGET_ARMED")
                        else:
                            self.assertFalse(p["is_target"])
                        self.assertEqual(p["is_manual"], p["arm"] in ("M3Manual", "M5Manual", "M4Manual"))
                        if p["arm"] in ("M4TargetV3", "M4TargetV4", "M4Manual"):
                            self.assertTrue(p["uses_dir_drift"])
                            self.assertEqual(p["dir_drift_vetoes"], 2)
                            self.assertEqual(p["vetoes"]["dir_drift"], 2)
                        else:
                            self.assertFalse(p["uses_dir_drift"])
                            self.assertEqual(p["dir_drift_vetoes"], 0)

                    self.assertEqual(by_key[("M4TargetV4", "Tier100")]["target_bps"], 300)
                    self.assertEqual(by_key[("M4TargetV4", "Tier1000")]["target_bps"], 100)
                    vh_map = {vh["arm"]: vh for vh in st["vaults_health"]}
                    for arm in ("M4TargetV3", "M4TargetV4"):
                        self.assertGreaterEqual(vh_map[arm]["shield_dir_drift_signals"], 1)
                        self.assertAlmostEqual(float(vh_map[arm]["last_dir_drift_6h_bps"]), 642.5, places=1)
                        tr_f = json.loads(_http_get(base_url, f"/api/vault/{arm}/trades?tier=Tier100&reason=CycleTargetFlush")[2])
                        self.assertEqual(tr_f["total_matched"], 1)
                        self.assertEqual(tr_f["items"][0]["exit_queue_wait_ms"], 0)
                        ev_f = json.loads(_http_get(base_url, f"/api/vault/{arm}/events?tier=Tier100&event_type=cycle_flush")[2])
                        self.assertEqual(ev_f["total_matched"], 1)
                        self.assertEqual(ev_f["items"][0]["variant"], "TargetMtmAll")

                    dash_html = _http_get(base_url, "/")[2].decode("utf-8")
                    self.assertIn("TargetMtmAll", dash_html)
                    aud_txt = _http_get(base_url, "/api/audit?format=text")[2].decode("utf-8")
                    self.assertIn("M_cum=344 | t_crit=4.1806", aud_txt)
                    self.assertIn("MATRIZ 64 PORTAFOLIOS (16 BRAZOS x 4 TIERS)", aud_txt)
                finally:
                    srv.shutdown()
                    srv.server_close()
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            self.assertLess(peak, 25 * 1024 * 1024)

    def test_manual_e2e_http_queue_release_binary_and_hard_lock(self) -> None:
        """Full live E2E: HTTP POST /api/manual/* -> atomic queue -> release vortex-alfa -> latest_state.json + hard lock."""
        bin_path = _release_binary()
        tape_events = _make_24_symbol_tape()
        # Keep only Spec + initial BookL2 + open_flow for SOLUSDT + open_flow for ADAUSDT, avoiding close before manual cmd
        base_specs = [e for e in tape_events if e["type"] in ("Spec", "feeder_status")][:25]
        # Deterministic open on AAVEUSDT & SOLUSDT at t=1s..15s
        def _open_evs(sym: str, px: int, t0: int) -> list[dict]:
            tk = 100_000
            q0 = 1_000 * E8
            q1 = 5_000 * E8
            jmp = px // 500
            obump = px // 250
            return [
                {"type": "OracleBbo", "recv_ns": t0, "exch_ns": t0, "symbol": sym, "bid_e8": px, "ask_e8": px + tk, "bid_qty_e8": q0, "ask_qty_e8": q0},
                {"type": "BookL2", "recv_ns": t0, "exch_ns": t0, "symbol": sym, "bids": [[px, q0]], "asks": [[px + tk, q0]]},
                {"type": "BookL2", "recv_ns": t0 + 1_000_000_000, "exch_ns": t0 + 1_000_000_000, "symbol": sym, "bids": [[px + jmp, q0]], "asks": [[px + jmp + tk, q0]]},
                {"type": "BookL2", "recv_ns": t0 + 2_000_000_000, "exch_ns": t0 + 2_000_000_000, "symbol": sym, "bids": [[px, q0]], "asks": [[px + tk, q0]]},
                {"type": "OracleBbo", "recv_ns": t0 + 2_000_000_000, "exch_ns": t0 + 2_000_000_000, "symbol": sym, "bid_e8": px, "ask_e8": px + tk, "bid_qty_e8": q0, "ask_qty_e8": q0},
                {"type": "OracleBbo", "recv_ns": t0 + 5_005_000_000, "exch_ns": t0 + 5_005_000_000, "symbol": sym, "bid_e8": px + obump, "ask_e8": px + obump + tk, "bid_qty_e8": q0, "ask_qty_e8": q0},
                {"type": "OracleTrade", "recv_ns": t0 + 5_010_000_000, "exch_ns": t0 + 5_010_000_000, "symbol": sym, "side": "Long", "price_e8": px + obump, "qty_e8": 500 * E8},
                {"type": "BookL2", "recv_ns": t0 + 5_020_000_000, "exch_ns": t0 + 5_020_000_000, "symbol": sym, "bids": [[px, q1]], "asks": [[px + tk, E8]]},
                {"type": "Trade", "recv_ns": t0 + 5_030_000_000, "exch_ns": t0 + 5_030_000_000, "symbol": sym, "side": "Short", "price_e8": px, "qty_e8": q1 + q0},
                {"type": "OracleBbo", "recv_ns": t0 + 5_040_000_000, "exch_ns": t0 + 5_040_000_000, "symbol": sym, "bid_e8": px, "ask_e8": px + tk, "bid_qty_e8": q0, "ask_qty_e8": q0},
                {"type": "BookL2", "recv_ns": t0 + 5_050_000_000, "exch_ns": t0 + 5_050_000_000, "symbol": sym, "bids": [[px, q0]], "asks": [[px + tk, q0]]},
            ]

        with tempfile.TemporaryDirectory(prefix="va43e_man_e2e_") as tmp:
            tdir = Path(tmp)
            vault_dir, cmd_dir = tdir / "vault", tdir / "cmds"
            sum_p, ev_p = tdir / "summary.json", tdir / "events.jsonl"
            store = web.VaultObservatoryStore(vault_dir=vault_dir)
            kcache = web.KlinesCache(vault_dir=vault_dir, store=store, offline=True)
            srv_no = ThreadingHTTPServer(("127.0.0.1", 0), web.make_observatory_handler(store, kcache, status_cache_ttl_s=0.0))
            base_no = f"http://127.0.0.1:{srv_no.server_address[1]}"
            th_no = threading.Thread(target=srv_no.serve_forever, daemon=True)
            th_no.start()
            try:
                c503, _ = _http_post(base_no, "/api/manual/close-cycle", {"arm": "M4Manual", "tier": "Tier200"})
                self.assertEqual(c503, 503)
            finally:
                srv_no.shutdown()
                srv_no.server_close()

            srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_observatory_handler(store, kcache, status_cache_ttl_s=0.0, manual_cmd_dir=cmd_dir))
            base_url = f"http://127.0.0.1:{srv.server_address[1]}"
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            eng_proc = subprocess.Popen(
                [
                    str(bin_path), "paper-live-ablation", "--input", "-", "--rtt-ms", "0.0",
                    "--pulse-secs", "1", "--tiers", "200", "--vault-dir", str(vault_dir),
                    "--manual-cmd-dir", str(cmd_dir), "--out-jsonl", str(ev_p),
                    "--summary-json", str(sum_p), "--no-post-close-telemetry",
                ],
                cwd=str(REPO_ROOT), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            try:
                assert eng_proc.stdin is not None
                syms24 = list(feeder.resolve_symbols("v43"))
                init_evs = [{"type": "Spec", "recv_ns": i + 1, "exch_ns": i + 1, "symbol": s, "tick_size_e8": 100_000, "qty_step_e8": 100_000, "min_order_qty_e8": 100_000, "min_notional_e8": 5 * E8, "funding_interval_mins": 480} for i, s in enumerate(syms24)]
                init_evs.append({"type": "OracleBbo", "recv_ns": 500, "exch_ns": 500, "symbol": "BTCUSDT", "bid_e8": 50_000 * E8, "ask_e8": 50_001 * E8, "bid_qty_e8": E8, "ask_qty_e8": E8})
                init_evs.append({"type": "BookL2", "recv_ns": 600, "exch_ns": 600, "symbol": "BTCUSDT", "bids": [[50_000 * E8, E8]], "asks": [[50_001 * E8, E8]]})
                init_evs += _open_evs("AAVEUSDT", 100 * E8, 10 * 1_000_000_000)
                init_evs += _open_evs("SOLUSDT", 100 * E8, 25 * 1_000_000_000)
                init_evs.append({"type": "BookL2", "recv_ns": 33_000_000_000, "exch_ns": 33_000_000_000, "symbol": "AAVEUSDT", "bids": [[101 * E8, 100 * E8]], "asks": [[101 * E8 + 100_000, 100 * E8]]})
                init_evs.append({"type": "BookL2", "recv_ns": 34_000_000_000, "exch_ns": 34_000_000_000, "symbol": "BTCUSDT", "bids": [[50_000 * E8, E8]], "asks": [[50_001 * E8, E8]]})
                init_evs.sort(key=lambda e: int(e["recv_ns"]))
                for ev in init_evs:
                    eng_proc.stdin.write(json.dumps(ev, separators=(",", ":")) + "\n")
                eng_proc.stdin.flush()

                deadline = time.time() + 10.0
                while time.time() < deadline:
                    if (vault_dir / "latest_state.json").is_file():
                        st = json.loads(_http_get(base_url, "/api/status")[2])
                        m_open = [p for p in st.get("open_positions", []) if p["arm"] == "M4Manual" and p["tier"] == "Tier200"]
                        if {p["symbol"] for p in m_open} == {"AAVEUSDT", "SOLUSDT"}:
                            break
                    time.sleep(0.05)

                # Hard lock: POST on automatic arms rejected with 400 and 0 queued files
                for bad_arm in ("M3CycleV2", "M4TargetV3"):
                    c400, _ = _http_post(base_url, "/api/manual/close-position", {"arm": bad_arm, "tier": "Tier200", "symbol": "AAVEUSDT", "side": "Long"})
                    self.assertEqual(c400, 400)
                self.assertEqual(list(cmd_dir.glob("*.json")), [])

                # 1-by-1 ManualPositionClose via HTTP POST 202 -> release engine closes ONLY AAVEUSDT in M4Manual Tier200
                c202, b202 = _http_post(base_url, "/api/manual/close-position", {"arm": "M4Manual", "tier": "Tier200", "symbol": "AAVEUSDT", "side": "Long"})
                self.assertEqual(c202, 202)
                cid1 = json.loads(b202)["cmd_id"]
                self.assertTrue((cmd_dir / f"{cid1}.json").is_file())
                eng_proc.stdin.write(json.dumps({"type": "BookL2", "recv_ns": 36_000_000_000, "exch_ns": 36_000_000_000, "symbol": "BTCUSDT", "bids": [[50_000 * E8, E8]], "asks": [[50_001 * E8, E8]]}) + "\n")
                eng_proc.stdin.flush()

                deadline = time.time() + 10.0
                while time.time() < deadline:
                    if not (cmd_dir / f"{cid1}.json").exists():
                        st = json.loads(_http_get(base_url, "/api/status")[2])
                        m_open = [p["symbol"] for p in st.get("open_positions", []) if p["arm"] == "M4Manual" and p["tier"] == "Tier200"]
                        if m_open == ["SOLUSDT"]:
                            break
                    time.sleep(0.05)
                self.assertEqual([p["symbol"] for p in st.get("open_positions", []) if p["arm"] == "M4Manual" and p["tier"] == "Tier200"], ["SOLUSDT"])
                self.assertEqual({p["symbol"] for p in st.get("open_positions", []) if p["arm"] == "M4FortressV3" and p["tier"] == "Tier200"}, {"AAVEUSDT", "SOLUSDT"})

                # ManualCycleFlush via HTTP POST 202 -> release engine closes remaining SOLUSDT & increments cycles_completed
                c_cyc, b_cyc = _http_post(base_url, "/api/manual/close-cycle", {"arm": "M4Manual", "tier": "Tier200"})
                self.assertEqual(c_cyc, 202)
                cid2 = json.loads(b_cyc)["cmd_id"]
                self.assertTrue((cmd_dir / f"{cid2}.json").is_file())
                eng_proc.stdin.write(json.dumps({"type": "BookL2", "recv_ns": 38_000_000_000, "exch_ns": 38_000_000_000, "symbol": "BTCUSDT", "bids": [[50_000 * E8, E8]], "asks": [[50_001 * E8, E8]]}) + "\n")
                eng_proc.stdin.flush()
                eng_proc.stdin.close()
                _, err_out = eng_proc.communicate(timeout=30)
                self.assertEqual(eng_proc.returncode, 0, msg=err_out)
                self.assertEqual(list(cmd_dir.glob("*.json")), [])

                summary = json.loads(sum_p.read_text(encoding="utf-8"))
                self.assertEqual(summary["global_max_abs_drift_e8"], 0)
                man_trs = [json.loads(ln) for ln in (vault_dir / "M4_Manual" / "trades.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
                self.assertTrue(any(tr["symbol"] == "AAVEUSDT" and tr["exit_reason"] == "ManualPositionClose" and tr["drift_e8"] == 0 for tr in man_trs))
                self.assertTrue(any(tr["symbol"] == "SOLUSDT" and tr["exit_reason"] == "ManualCycleFlush" and tr["drift_e8"] == 0 for tr in man_trs))
                man_evs = [json.loads(ln) for ln in (vault_dir / "M4_Manual" / "events.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
                self.assertTrue(any(ev.get("event_type") == "cycle_flush" and ev.get("variant") == "Manual" for ev in man_evs))
                ack_ids = {ev.get("cmd_id") for ev in man_evs if ev.get("event_type") == "manual_command_ack"}
                self.assertEqual(ack_ids, {cid1, cid2})
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
