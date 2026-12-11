#!/usr/bin/env python3
"""Offline HTTP & HTML integration suite for the VORTEX-ALFA-4 9-Vault Web Observatory.

Verifies:
- CLI --port 8794 default, --vault-dir, and --offline-klines flags
- Rich 9-vault x 3-tier (Micro64, Tier500, Control2000) live ThreadingHTTPServer endpoints:
  /, /legacy, /health, /api/status, /api/audit, /api/audit?format=text,
  /api/vault/<arm>/{trades,events,fifo}, /api/klines, /api/trades
- Option A+ 1.75% / 3.50% bounds on Ref arms, live cycle_flush telemetry & event filtering,
  8 causal differentials x 3 tiers = 24, anti-double-count E_total_MTM = OpWallet + uPnL + VaultLocked,
  strict HTTP 400 rejection on aggregate ALL/Todos queries
- HTML audit on / & /legacy: 9 arms in <select>, zero ALL/Todos, zero external CDNs,
  <canvas> elements, no stale 1.25%/2.50% text, no legacy -tg unit text
- Release binary 24-symbol --tiers 64,500,2000 E2E -> live Web Observatory verification

Pure Python 3 stdlib (`unittest`). Zero network calls.
"""

from __future__ import annotations

from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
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

import vortex_paper_ablation_web as web  # noqa: E402
from web_observatory import CAUSAL_DIFF_PAIRS, E8, M_CUM_V4, V4_ARMS, V4_DEFAULT_TIERS  # noqa: E402
from test_v4_integration import _make_24_symbol_tape, _release_binary  # noqa: E402


_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _http_get(base_url: str, path: str) -> tuple[int, str, bytes]:
    req = urllib.request.Request(f"{base_url}{path}", method="GET")
    try:
        with _DIRECT_OPENER.open(req, timeout=5.0) as resp:
            return resp.status, str(resp.headers.get("Content-Type") or ""), resp.read()
    except urllib.error.HTTPError as err:
        return err.code, str(err.headers.get("Content-Type") or ""), err.read()


def _tier_w0_usd(tier: str) -> int:
    return {"Micro64": 64, "Tier500": 500, "Control2000": 2000}[tier]


def _seed_rich_9_vault_fixture(vault_dir: Path) -> None:
    """Populate realistic 9-vault x 3-tier JSONL + latest_state telemetry without network."""
    base_ns = 1_770_000_000_000_000_000
    snapshots: list[dict] = []
    open_positions: list[dict] = []

    for arm_idx, (arm, vdir, _short, _label, tr_on, _univ, cyc_var) in enumerate(V4_ARMS):
        ap = vault_dir / vdir
        ap.mkdir(parents=True, exist_ok=True)
        tier_regimes: list[dict] = []
        tr_lines: list[str] = []
        ev_lines: list[str] = []

        for t_idx, tier in enumerate(V4_DEFAULT_TIERS):
            w0_e8 = _tier_w0_usd(tier) * E8
            if arm == "M1CycleV3" and tier == "Micro64":
                # Deliberate anti-double-count case: OpWallet=$70, uPnL=$10, VaultLocked=$20 -> E_MTM=$100
                op_w_e8 = 70 * E8
                upnl_e8 = 10 * E8
                vl_e8 = 20 * E8
                # Deliberately inflated snapshot field to verify store recomputes Op + uPnL + VL cleanly
                raw_eq_snap_e8 = 999 * E8
                w_op_e8 = 72 * E8
            else:
                op_w_e8 = w0_e8 + (arm_idx + 1) * 50_000_000
                upnl_e8 = (t_idx + 1) * 25_000_000
                vl_e8 = (arm_idx + 1) * 30_000_000 if (tr_on or cyc_var) else 0
                raw_eq_snap_e8 = op_w_e8 + upnl_e8 + vl_e8
                w_op_e8 = w0_e8 + (vl_e8 // 2)

            cyc_obj = None
            if cyc_var:
                cyc_obj = {
                    "variant": cyc_var,
                    "cycle_state": "ARMED" if arm == "M1CycleV3" else ("HOLDING_POST_24H" if tier == "Micro64" else "LOCKED_24H"),
                    "cycle_elapsed_h": 26.5 + arm_idx * 0.25,
                    "cycle_realized_net_e8": 450_000_000,
                    "g_min_e8": (w0_e8 * 10) // 100,
                    "red_positions_count": 1 if tier == "Micro64" else 0,
                    "red_close_cost_e8": 40_000_000 if tier == "Micro64" else 0,
                    "ratio_pct": 8.88 if tier == "Micro64" else 0.0,
                    "theta_pct": 12.50,
                    "r_min_bps": 720 if cyc_var == "V3" else None,
                    "entry_freeze": (arm == "M1CycleV3" and tier == "Micro64"),
                    "cycles_completed": 2 if tier == "Micro64" else 1,
                    "limbo_hours": 0.75 if arm == "M1CycleV1" else 0.0,
                    "w_op_e8": w_op_e8,
                    "vault_locked_e8": vl_e8,
                }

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
                "active_slots": 1 if tier == "Micro64" else 0,
                "active_longs": 1 if tier == "Micro64" else 0,
                "active_shorts": 0,
                "resting_entries": 0,
                "zombies_open": 0,
                "liquidations_count": 1 if arm == "M1Ref" and tier == "Tier500" else 0,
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
                "veto_breakdown": {"oracle": 4, "hawkes": 1, "friction": 2, "btc_guard": 0, "slot_cap": 0, "imbalance_penalty": 0},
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
                        "run_id": "v4_test_run",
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
                        "fill_ratio": 0.85 if tier != "Micro64" else 1.0,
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
            if cyc_var:
                ev_lines.append(
                    json.dumps(
                        {
                            "event_type": "cycle_flush",
                            "ts_ns": close_ts + 1_000_000_000,
                            "arm": arm,
                            "tier": tier,
                            "variant": cyc_var,
                            "cycle_num": 1,
                            "cycle_elapsed_secs": 93_600.0,
                            "g_cycle_e8": 450_000_000,
                            "actual_red_cost_e8": 40_000_000,
                            "net_post_e8": 410_000_000,
                            "vault_transfer_e8": 185_000_000,
                            "capital_retained_e8": 225_000_000,
                            "op_wallet_after_e8": op_w_e8,
                            "vault_locked_after_e8": vl_e8,
                            "reds_closed": 1,
                            "maker_fills": 1,
                            "taker_fills": 0,
                            "theta_pct": 12.5,
                            "ratio_pct": 8.88,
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
                "tier": "Micro64",
                "symbol": "SOLUSDT",
                "side": "Long",
                "qty_e8": 200_000_000,
                "entry_px_e8": 100 * E8,
                "mark_px_e8": 105 * E8,
                "tp_px_e8": 106 * E8,
                "sl_px_e8": None,
                "liq_px_e8": 80_500_000_00,
                "upnl_e8": 10_00_000_000,
                "hold_secs": 120.0,
                "entry_ts_ns": base_ns + 10_000_000_000,
            }
        )

        reg_records = [
            json.dumps(
                {
                    "pulse_seq": pseq + 1,
                    "ts_ns": base_ns + pseq * 300_000_000_000,
                    "arm": arm,
                    "tiers": tier_regimes,
                    "btc_u_bps": 0.4,
                    "symbols": [
                        {"symbol": "SOLUSDT", "mark_px_e8": (100 + pseq * 2) * E8, "bin_spread_bps": 1.0},
                        {"symbol": "1000PEPEUSDT", "mark_px_e8": 1_234 + pseq * 5, "bin_spread_bps": 2.0},
                    ],
                }
            )
            for pseq in range(4)
        ]
        (ap / "trades.jsonl").write_text("\n".join(tr_lines) + "\n", encoding="utf-8")
        (ap / "events.jsonl").write_text("\n".join(ev_lines) + "\n", encoding="utf-8")
        (ap / "regime_1m.jsonl").write_text("\n".join(reg_records) + "\n", encoding="utf-8")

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

    def test_live_9_vault_3_tier_http_endpoints_and_html_audit(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va4_web_obs_") as tmp:
            vdir = Path(tmp) / "vault_v4"
            _seed_rich_9_vault_fixture(vdir)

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

                # 2. /api/status (9x3=27 portfolios, 8x3=24 diffs, Option A+ 1.75%/3.50%, cycle_flush, anti-double-count)
                code, _ct, body = _http_get(base_url, "/api/status")
                self.assertEqual(code, 200)
                st = json.loads(body)
                self.assertEqual(st["status"], "PULSE")
                self.assertEqual(st["m_cum"], 321)
                self.assertEqual(st["m_cum_ref"], 321)
                self.assertAlmostEqual(st["t_crit"], 4.1649, places=4)
                self.assertEqual(st["active_tiers"], ["Micro64", "Tier500", "Control2000"])
                self.assertEqual(st["global_max_abs_drift_e8"], 0)
                self.assertEqual(len(st["portfolios"]), 27)
                self.assertEqual(len(st["heatmap"]), 9)
                self.assertEqual(len(st["heatmap_9x3"]), 9)
                for row in st["heatmap"]:
                    self.assertEqual(len(row["cells"]), 3)
                self.assertEqual(len(st["differentials"]), len(CAUSAL_DIFF_PAIRS) * 3)
                self.assertEqual(len(st["differentials"]), 24)

                # Anti-double-count & Option A+ bounds
                by_key = {(p["arm"], p["tier"]): p for p in st["portfolios"]}
                m1_v3_64 = by_key[("M1CycleV3", "Micro64")]
                self.assertAlmostEqual(m1_v3_64["op_wallet_usd"], 70.0, places=4)
                self.assertAlmostEqual(m1_v3_64["upnl_usd"], 10.0, places=4)
                self.assertAlmostEqual(m1_v3_64["vault_locked_usd"], 20.0, places=4)
                self.assertAlmostEqual(m1_v3_64["e_total_mtm_usd"], 100.0, places=4)
                self.assertEqual(m1_v3_64["cycle_state"], "ARMED")
                self.assertTrue(m1_v3_64["entry_freeze"])
                self.assertIsNotNone(m1_v3_64["cycle_flush"])
                self.assertAlmostEqual(m1_v3_64["theta_pct"], 12.50, places=2)
                self.assertAlmostEqual(m1_v3_64["ratio_pct"], 8.88, places=2)
                self.assertAlmostEqual(m1_v3_64["r_min_pct"], 7.20, places=2)

                m1_ref_64 = by_key[("M1Ref", "Micro64")]
                self.assertEqual(m1_ref_64["b_mid_e8"], (m1_ref_64["w_op_e8"] * 175) // 10_000)
                self.assertEqual(m1_ref_64["b_max_e8"], (m1_ref_64["w_op_e8"] * 350) // 10_000)

                # 3. /api/audit (JSON + text)
                code, _ct, body = _http_get(base_url, "/api/audit")
                self.assertEqual(code, 200)
                aud = json.loads(body)
                self.assertEqual(aud["classification"], "DIAGNOSTIC_ABLATION_ONLY")
                self.assertEqual(aud["m_cum"], 321)
                self.assertEqual(len(aud["differentials"]), 24)
                self.assertEqual(len(aud["vaults_health"]), 9)
                self.assertEqual(
                    set(aud["server_health"]["services"].keys()),
                    {"vortex-alfa4-168h.service", "vortex-alfa4-web.service", "vortex-alfa4-tg.service"},
                )

                code, _ct, body = _http_get(base_url, "/api/audit?format=text")
                self.assertEqual(code, 200)
                aud_txt = body.decode("utf-8")
                self.assertIn("=== VORTEX-ALFA-4 FORENSIC AUDIT (DIAGNOSTIC_ABLATION_ONLY) ===", aud_txt)
                self.assertIn("vortex-alfa4-tg.service", aud_txt)
                self.assertIn("MATRIZ 27 PORTAFOLIOS (9 BRAZOS x 3 TIERS)", aud_txt)
                for arm, *_ in V4_ARMS:
                    self.assertIn(arm, aud_txt)

                # 4. /api/vault/<arm>/{trades,events,fifo} & /api/klines & /api/trades
                code, _ct, body = _http_get(base_url, "/api/vault/M1CycleV3/trades?tier=Micro64")
                self.assertEqual(code, 200)
                tr_res = json.loads(body)
                self.assertEqual(tr_res["arm"], "M1CycleV3")
                self.assertEqual(tr_res["tier"], "Micro64")
                self.assertEqual(tr_res["total_matched"], 1)
                self.assertAlmostEqual(tr_res["items"][0]["markout_15s_bps"], 2.2, places=2)

                code, _ct, body = _http_get(base_url, "/api/vault/M1CycleV3/events?tier=Micro64&event_type=cycle_flush")
                self.assertEqual(code, 200)
                ev_res = json.loads(body)
                self.assertEqual(ev_res["arm"], "M1CycleV3")
                self.assertEqual(ev_res["total_matched"], 1)
                self.assertEqual(ev_res["items"][0]["event_type"], "cycle_flush")
                self.assertEqual(ev_res["items"][0]["variant"], "V3")

                code, _ct, body = _http_get(base_url, "/api/vault/M1CycleV3/fifo")
                self.assertEqual(code, 200)
                fifo_res = json.loads(body)
                self.assertEqual(fifo_res["arm"], "M1CycleV3")
                self.assertEqual([t["tier"] for t in fifo_res["tiers"]], ["Micro64", "Tier500", "Control2000"])

                code, _ct, body = _http_get(base_url, "/api/klines?symbol=SOLUSDT&interval=5m&arm=M1CycleV3&tier=Micro64")
                self.assertEqual(code, 200)
                kl = json.loads(body)
                self.assertEqual(kl["source"], "vault_offline_fallback")
                self.assertGreaterEqual(len(kl["candles"]), 1)
                self.assertIsNotNone(kl["overlays"]["open_position"])
                self.assertAlmostEqual(kl["overlays"]["entry_px"], 100.0, places=4)

                code, _ct, body = _http_get(base_url, "/api/trades?arm=M4CycleV1&tier=Tier500")
                self.assertEqual(code, 200)
                g_tr = json.loads(body)
                self.assertEqual(g_tr["arm"], "M4CycleV1")
                self.assertEqual(g_tr["tier"], "Tier500")
                self.assertEqual(g_tr["total_matched"], 1)

                # 5. Strict HTTP 400 on ALL/Todos across all scoped endpoints
                bad_urls = (
                    "/api/vault/ALL/trades?tier=Micro64",
                    "/api/vault/Todos/trades?tier=Micro64",
                    "/api/vault/M1CycleV3/trades?tier=ALL",
                    "/api/vault/M1CycleV3/trades?tier=Todos",
                    "/api/vault/M1CycleV3/trades?tier=Micro64&symbol=ALL",
                    "/api/vault/M1CycleV3/trades?tier=Micro64&reason=Todos",
                    "/api/vault/M1CycleV3/events?tier=ALL",
                    "/api/vault/M1CycleV3/events?tier=Micro64&event_type=Todos",
                    "/api/vault/Todos/fifo",
                    "/api/klines?symbol=ALL&interval=5m&arm=M1CycleV3&tier=Micro64",
                    "/api/klines?symbol=SOLUSDT&interval=ALL&arm=M1CycleV3&tier=Micro64",
                    "/api/klines?symbol=SOLUSDT&interval=5m&arm=ALL&tier=Micro64",
                    "/api/klines?symbol=SOLUSDT&interval=5m&arm=M1CycleV3&tier=Todos",
                    "/api/trades?arm=ALL&tier=Micro64",
                    "/api/trades?arm=M1CycleV3&tier=Todos",
                )
                for bad in bad_urls:
                    b_code, _ct, _b = _http_get(base_url, bad)
                    self.assertEqual(b_code, 400, msg=f"expected HTTP 400 for {bad}, got {b_code}")

                # 6. HTML audit on / and /legacy
                legacy_tg_unit = "vortex-ablation-" + "tg"
                for route in ("/", "/legacy"):
                    h_code, h_ct, h_bytes = _http_get(base_url, route)
                    self.assertEqual(h_code, 200)
                    self.assertIn("text/html", h_ct)
                    html = h_bytes.decode("utf-8")

                    for arm, *_ in V4_ARMS:
                        self.assertIn(f'<option value="{arm}"', html, msg=f"missing {arm} option in {route}")
                    for bad_opt in ('value="ALL"', 'value="Todos"', 'value="todas"', 'value="*"'):
                        self.assertNotIn(bad_opt, html, msg=f"forbidden aggregate option {bad_opt} in {route}")

                    # Zero external CDNs
                    ext_tags = re.findall(r'<(?:script|link)\b[^>]*(?:src|href)\s*=\s*["\']https?://', html, re.I)
                    self.assertEqual(ext_tags, [], msg=f"external CDN tags found in {route}: {ext_tags}")
                    self.assertNotIn("1.25%", html)
                    self.assertNotIn("2.50%", html)
                    self.assertNotIn(legacy_tg_unit, html)

                code_dash, _ct, dash_bytes = _http_get(base_url, "/")
                self.assertEqual(code_dash, 200)
                dash_html = dash_bytes.decode("utf-8")
                for canvas_id in ("ohlcCanvas", "fifoCanvas", "goalCanvas"):
                    self.assertIn(f'id="{canvas_id}"', dash_html)
                self.assertIn("1.75%", dash_html)
                self.assertIn("3.50%", dash_html)
            finally:
                srv.shutdown()
                srv.server_close()

    def test_release_binary_24_sym_e2e_feeds_live_observatory(self) -> None:
        bin_path = _release_binary()
        tape_events = _make_24_symbol_tape()

        with tempfile.TemporaryDirectory(prefix="va4_e2e_obs_") as tmp:
            tdir = Path(tmp)
            tape_p = tdir / "tape24.ndjson"
            vault_dir = tdir / "vault_v4"
            sum_p = tdir / "summary.json"
            out_p = tdir / "events.jsonl"
            trd_p = tdir / "trades.jsonl"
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
                    "64,500,2000",
                    "--vault-dir",
                    str(vault_dir),
                    "--out-jsonl",
                    str(out_p),
                    "--summary-json",
                    str(sum_p),
                    "--trades-jsonl",
                    str(trd_p),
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
                code, _ct, body = _http_get(base_url, "/api/status")
                self.assertEqual(code, 200)
                st = json.loads(body)
                self.assertEqual(st["status"], "FINAL_SUMMARY")
                self.assertEqual(st["m_cum"], M_CUM_V4)
                self.assertEqual(st["global_max_abs_drift_e8"], 0)
                self.assertEqual(len(st["portfolios"]), 27)
                self.assertEqual(len(st["differentials"]), 24)
                self.assertEqual(len(st["vaults_health"]), 9)

                code, _ct, body = _http_get(base_url, "/api/audit?format=text")
                self.assertEqual(code, 200)
                self.assertIn("VORTEX-ALFA-4 FORENSIC AUDIT", body.decode("utf-8"))

                code, _ct, body = _http_get(base_url, "/api/vault/M1CycleV3/trades?tier=Micro64")
                self.assertEqual(code, 200)
                self.assertGreaterEqual(json.loads(body)["total_matched"], 1)

                code, _ct, body = _http_get(base_url, "/api/vault/M4CycleV2/fifo")
                self.assertEqual(code, 200)
                self.assertEqual(len(json.loads(body)["tiers"]), 3)
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
