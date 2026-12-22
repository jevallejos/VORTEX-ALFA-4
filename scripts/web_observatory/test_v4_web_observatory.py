#!/usr/bin/env python3
"""Stdlib-only unit & HTTP integration tests for VORTEX-ALFA-4.3 Web Observatory."""
from __future__ import annotations

from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import re
import sys
import tempfile
import threading
import tracemalloc
import unittest
import urllib.error
import urllib.request

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from web_observatory import CAUSAL_DIFF_SPECS, E8, M_CUM_V4, T_CRIT_V4, V4_ARMS, V4_DEFAULT_TIERS  # noqa: E402
from web_observatory.http_server import make_observatory_handler  # noqa: E402
from web_observatory.klines_cache import KlinesCache  # noqa: E402
from web_observatory.vault_store import VaultObservatoryStore  # noqa: E402
from web_observatory.vault_trades_query import VALID_SORT_BY  # noqa: E402

DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
BASE_TS_NS = 1_700_000_000_000_000_000


def _http_get(base_url: str, path: str) -> tuple[int, str, bytes]:
    req = urllib.request.Request(f"{base_url}{path}", method="GET")
    try:
        with DIRECT_OPENER.open(req, timeout=5.0) as resp:
            return resp.status, str(resp.headers.get("Content-Type") or ""), resp.read()
    except urllib.error.HTTPError as err:
        return err.code, str(err.headers.get("Content-Type") or ""), err.read()


def _http_post(base_url: str, path: str, payload: dict | str) -> tuple[int, bytes]:
    raw = payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(f"{base_url}{path}", data=raw, method="POST", headers={"Content-Type": "application/json"})
    try:
        with DIRECT_OPENER.open(req, timeout=5.0) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    txt = "\n".join(json.dumps(r, separators=(",", ":"), ensure_ascii=True) for r in rows)
    path.write_text((txt + "\n") if txt else "", encoding="utf-8")


def _tier_snap(arm: str, tier: str, usd: int, n_tr: int = 2) -> dict:
    w0 = usd * E8
    vl = (25 * E8) if ("Ref" not in arm and "Target01" not in arm) else 0
    net = 12 * E8
    op = w0 + net
    eq = op + vl
    return {
        "arm": arm, "tier": tier, "wallet_e8": op, "equity_mtm_e8": eq,
        "unrealized_pnl_e8": 0, "realized_net_e8": net, "fees_e8": E8, "funding_e8": 0,
        "max_abs_drift_e8": 0, "trades_closed": n_tr, "wins": n_tr, "losses": 0,
        "win_rate": 1.0, "avg_win_usd": 6.0, "avg_loss_usd": 0.0,
        "active_slots": 0, "active_longs": 0, "active_shorts": 0, "resting_entries": 0,
        "zombies_open": 0, "liquidations_count": 0, "queue_aborts_count": 0,
        "mae_p95_bps": 4.2, "mae_p99_bps": 5.5, "hold_median_secs": 30.0, "hold_p95_secs": 90.0,
        "markout_1s_bps": 0.4, "markout_5s_bps": 0.8, "markout_15s_bps": 1.2,
        "veto_breakdown": {
            "oracle": 1, "hawkes": 0, "friction": 0, "vol_cap": 2 if ("Ref" not in arm and "Target01" not in arm) else 0,
            "storm_shield": 1 if ("Fortress" in arm or arm in ("M4TargetV3", "M4TargetV4", "M4Manual")) else 0,
            "dir_drift": 1 if arm in ("M4TargetV3", "M4TargetV4", "M4Manual") else 0,
            "btc_guard": 0, "slot_cap": 0, "imbalance_penalty": 0,
        },
        "cycle_flush": None if "Ref" in arm else (
            {
                "variant": "TargetMtmAll", "cycle_state": "TARGET_ARMED", "cycle_elapsed_h": 4.0,
                "cycle_op_gain_e8": 5 * E8, "liq_debt_e8": 0, "debt_paid_e8": 0,
                "target_bps": (10 if tier in ("Tier100", "Tier200") else 7) if "Target01" in arm else (300 if arm == "M4TargetV4" and tier in ("Tier100", "Tier200") else 100),
                "cycle_start_w_op_e8": w0, "realizable_equity_e8": op, "g_min_e8": (usd // 100) * E8,
                "red_positions_count": 0, "babies_spared": 0, "red_close_cost_e8": 0,
                "ratio_pct": 0.0, "theta_pct": (0.10 if tier in ("Tier100", "Tier200") else 0.07) if "Target01" in arm else (3.0 if arm == "M4TargetV4" and tier in ("Tier100", "Tier200") else 1.0),
                "cycles_completed": 1, "limbo_hours": 0.0, "vault_locked_e8": vl, "w_op_e8": op,
            } if "Target" in arm else {
                "variant": "Manual" if "Manual" in arm else "V2",
                "cycle_state": "MANUAL" if "Manual" in arm else "WATCHING", "cycle_elapsed_h": 25.5,
                "cycle_op_gain_e8": 20 * E8, "liq_debt_e8": 0, "debt_paid_e8": 0,
                "g_min_e8": (usd // 100) * E8, "red_positions_count": 0, "babies_spared": 1,
                "red_close_cost_e8": 0, "ratio_pct": 0.0, "theta_pct": 11.0,
                "cycles_completed": 1, "limbo_hours": 0.0, "vault_locked_e8": vl, "w_op_e8": op,
            }
        ),
    }


def _make_trade(arm: str, tier: str, tid: int, sym: str, side: str, ts_off_s: int,
                *, qwait_ms: int = 120, exit_qwait_ms: int = 850, tfi: float = 0.25,
                sig15: float = 38.7, er5: float = 0.42, opp_l5: int = 987 * E8) -> dict:
    ts = BASE_TS_NS + ts_off_s * 1_000_000_000
    return {
        "trade_id": tid, "arm": arm, "tier": tier, "symbol": sym, "side": side,
        "signal_ts_ns": ts - 5_000_000_000, "order_sent_ts_ns": ts - 5_000_000_000,
        "first_fill_ts_ns": ts - 4_000_000_000, "last_fill_ts_ns": ts - 4_000_000_000,
        "close_ts_ns": ts, "ts_ns": ts, "hold_ns": 4_000_000_000, "hold_secs": 4.0,
        "qty_e8": 10 * E8, "entry_px_e8": 100 * E8, "exit_px_e8": 100 * E8 + 16_000_000,
        "filled_notional_e8": 1_000 * E8, "target_notional_e8": 1_000 * E8,
        "fill_ratio": 1.0, "is_stub_fill": False, "gross_e8": 160_000_000,
        "fee_in_e8": 0, "fee_out_e8": 0, "fees_e8": 0, "funding_e8": 0,
        "net_e8": 160_000_000, "net_bps": 16.0, "mfe_bps": 18.0, "mae_bps": 2.5,
        "min_dist_liq_pct": 19.2, "wallet_after_e8": 101_600_000_000,
        "drift_e8": 0, "exit_reason": "TakeProfitSv", "prune_rule": "None",
        "queue_wait_ms": qwait_ms, "exit_queue_wait_ms": exit_qwait_ms,
        "exit_tfi_10s": tfi, "exit_sigma_15m_bps": sig15,
        "exit_er_5m": er5, "exit_opp_l5_e8": opp_l5,
    }


def _make_bg01_event(arm: str, tid: int, sym: str, ts_off_s: int,
                     *, tp4: str = "hit_up", tp8: str = "hit_up", tp12: str = "timeout",
                     r5: str = "plus_b", r8: str = "plus_b", r10_15: str = "timeout",
                     r10_20: str = "plus_b", fh: str = "Plus20",
                     stop10_sp: float | None = None, stop10_l5: int | None = None,
                     exit_qwait_ms: int | None = None) -> dict:
    ev = {
        "event_type": "post_tp_first_hit_60s", "ts_ns": BASE_TS_NS + ts_off_s * 1_000_000_000,
        "arm": arm, "tier": "Tier100", "trade_id": tid, "symbol": sym, "side": "Long",
        "tp_target_bps": 16.0, "mo_5s_bps": 3.5, "mo_15s_bps": 6.0, "mo_60s_bps": 11.0,
        "post_mfe_60s_bps": 22.0, "post_mae_60s_bps": -4.0,
        "first_hit_10_20": fh, "first_hit_ms": 12_500, "eof_truncated": False,
        "tp_p4_hit": tp4, "tp_p4_ms": 2_000, "tp_p8_hit": tp8, "tp_p8_ms": 5_000,
        "tp_p12_hit": tp12, "tp_p12_ms": 60_000, "run_5_15_hit": r5, "run_5_15_ms": 8_000,
        "run_8_15_hit": r8, "run_8_15_ms": 10_000, "run_10_15_hit": r10_15, "run_10_15_ms": 60_000,
        "run_10_20_hit": r10_20, "run_10_20_ms": 12_500,
        "stop10_hit_spread_bps": stop10_sp, "stop10_hit_same_l5_e8": stop10_l5,
    }
    if exit_qwait_ms is not None:
        ev["exit_queue_wait_ms"] = exit_qwait_ms
    return ev


def _build_v43_vault(vault_dir: Path, *, trades_per_arm: int = 3, mkt_pulses: int = 4) -> None:
    tier_usd = {"Tier100": 100, "Tier200": 200, "Tier1000": 1000, "Tier2000": 2000}
    snaps = [_tier_snap(arm, t, tier_usd[t], trades_per_arm) for arm, *_ in V4_ARMS for t in V4_DEFAULT_TIERS]
    arm_vaults = []
    for arm, vdir, *_ in V4_ARMS:
        vp = vault_dir / vdir
        vp.mkdir(parents=True, exist_ok=True)
        sym = "LTCUSDT" if arm.startswith("M5") else ("EDENUSDT" if arm.startswith("M4") else "SOLUSDT")
        trs = [
            _make_trade(
                arm, "Tier100", i + 1, sym, "Long" if i % 2 == 0 else "Short", 20 + i * 15,
                qwait_ms=100 + i * 50, exit_qwait_ms=400 + i * 100 if i % 2 == 0 else 0,
                tfi=0.3 - 0.1 * (i % 3), sig15=35.0 + i, er5=0.5, opp_l5=(500 + i) * E8,
            )
            for i in range(trades_per_arm)
        ]
        _write_jsonl(vp / "trades.jsonl", trs)
        evs = [
            {"event_type": "feeder_status", "ts_ns": BASE_TS_NS + 5_000_000_000, "status": "HEALTH",
             "detail": "bybit=24", "engine_rss_kib": 12000, "feeder_rss_kib": 24000},
            _make_bg01_event(arm, 1, sym, 85, tp4="hit_up", tp8="hit_up", tp12="hit_entry",
                             r5="plus_b", r8="minus_a", r10_15="plus_b", r10_20="plus_b",
                             fh="Plus20", stop10_sp=None, stop10_l5=None, exit_qwait_ms=600),
            _make_bg01_event(arm, 2, sym, 150, tp4="hit_up", tp8="timeout", tp12="timeout",
                             r5="minus_a", r8="timeout", r10_15="timeout", r10_20="minus_a",
                             fh="Minus10", stop10_sp=6.25, stop10_l5=888 * E8, exit_qwait_ms=300),
        ]
        _write_jsonl(vp / "events.jsonl", evs)
        _write_jsonl(vp / "regime_1m.jsonl", [{
            "ts_ns": BASE_TS_NS + 60_000_000_000, "pulse_seq": 1, "btc_u_bps": 1.5,
            "tiers": [s for s in snaps if s["arm"] == arm],
        }])
        _write_jsonl(vp / "open_snap_15m.jsonl", [])
        asum = {
            "arm": arm, "max_abs_drift_e8": 0,
            "storm_shield_vetoes": 1 if ("Fortress" in arm or arm in ("M4TargetV3", "M4TargetV4", "M4Manual")) else 0,
            "vol_cap_vetoes": 2 if ("Ref" not in arm and "Target01" not in arm) else 0,
            "dir_drift_vetoes": 1 if arm in ("M4TargetV3", "M4TargetV4", "M4Manual") else 0,
            "tiers": [s for s in snaps if s["arm"] == arm],
        }
        (vp / "summary.json").write_text(json.dumps(asum), encoding="utf-8")
        arm_vaults.append(asum)

    _write_jsonl(vault_dir / "market_1m.jsonl", [
        {
            "ts_ns": BASE_TS_NS + (p + 1) * 60_000_000_000, "pulse_seq": p + 1, "btc_u_bps": 1.1,
            "symbols": [
                {"symbol": sym, "mid_e8": 100 * E8 + p * 10_000, "open_mid_e8": 100 * E8,
                 "high_mid_e8": 100 * E8 + 20_000, "low_mid_e8": 100 * E8 - 10_000,
                 "close_mid_e8": 100 * E8 + p * 10_000, "ticks_1m": 10,
                 "min_bid_l5_e8": 500 * E8, "min_ask_l5_e8": 500 * E8}
                for sym in ("BTCUSDT", "SOLUSDT", "LTCUSDT", "EDENUSDT")
            ],
        }
        for p in range(mkt_pulses)
    ])
    latest = {"run_id": "v4_run_1700000000000000000", "ts_ns": BASE_TS_NS + 180_000_000_000,
              "events_processed": 500, "pulse_seq": mkt_pulses, "global_max_abs_drift_e8": 0,
              "snapshots": snaps, "open_positions": []}
    (vault_dir / "latest_state.json").write_text(json.dumps(latest), encoding="utf-8")
    (vault_dir / "summary_all.json").write_text(json.dumps({
        "run_id": "v4_run_1700000000000000000", "global_max_abs_drift_e8": 0,
        "summary": {"events_total": 500, "portfolios": snaps, "global_max_abs_drift_e8": 0},
        "arm_vaults": arm_vaults,
    }), encoding="utf-8")


class TestWebObservatoryV43(unittest.TestCase):
    def _serve(self, vault_dir: Path, manual_cmd_dir: Path | None = None) -> tuple[str, VaultObservatoryStore]:
        store = VaultObservatoryStore(vault_dir=vault_dir)
        kcache = KlinesCache(store=store, offline=True)
        srv = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            make_observatory_handler(store, kcache, status_cache_ttl_s=0.0, manual_cmd_dir=manual_cmd_dir),
        )
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        return f"http://127.0.0.1:{srv.server_address[1]}", store

    def test_v43_endpoints_14x4_matrix_and_purged_http_400(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va43_web_") as tmp:
            vdir = Path(tmp)
            _build_v43_vault(vdir)
            base, _ = self._serve(vdir)

            for route in ("/", "/matrix", "/legacy", "/health", "/api/status", "/api/audit", "/api/audit?format=text"):
                code, _, _ = _http_get(base, route)
                self.assertEqual(code, 200, msg=f"{route} returned {code}")

            status = json.loads(_http_get(base, "/api/status")[2])
            self.assertEqual(status["m_cum_ref"], M_CUM_V4)
            self.assertEqual(M_CUM_V4, 342)
            self.assertAlmostEqual(float(status["t_crit_ref"]), T_CRIT_V4, places=6)
            self.assertAlmostEqual(T_CRIT_V4, 4.1793, places=4)
            self.assertEqual(status["active_arms"], [a for a, *_ in V4_ARMS])
            self.assertEqual(len(status["active_arms"]), 14)
            self.assertEqual(len(status["portfolios"]), 56)
            self.assertEqual(len(CAUSAL_DIFF_SPECS), 25)
            self.assertEqual(len(status["differentials"]), len(CAUSAL_DIFF_SPECS) * 4)
            self.assertEqual(sum(1 for p in status["portfolios"] if p.get("is_target")), 28)
            self.assertEqual(sum(1 for p in status["portfolios"] if p.get("is_manual")), 4)
            self.assertEqual(sum(1 for p in status["portfolios"] if p.get("uses_dir_drift")), 12)

            for arm, *_ in V4_ARMS:
                c_tr, _, tr_b = _http_get(base, f"/api/vault/{arm}/trades?tier=Tier100")
                self.assertEqual(c_tr, 200, msg=f"trades failed for {arm}")
                self.assertEqual(json.loads(tr_b)["arm"], arm)

            c_kl, _, kl_b = _http_get(base, "/api/klines?symbol=LTCUSDT&interval=5m&arm=M5HeavyCycleV2&tier=Tier100")
            self.assertEqual(c_kl, 200)
            self.assertEqual(json.loads(kl_b)["symbol"], "LTCUSDT")

            p_arm1 = "M1" + "Ref"
            p_arm2 = "M3Cycle" + "V1"
            p_sym = "ZETA" + "USDT"
            for bad in (
                f"/api/vault/{p_arm1}/trades?tier=Tier100",
                f"/api/vault/{p_arm2}/trades?tier=Tier100",
                "/api/vault/ALL/trades?tier=Tier100",
                "/api/vault/M3CycleV2/trades?tier=Todos",
                f"/api/klines?symbol={p_sym}&interval=5m&arm=M3CycleV2&tier=Tier100",
                f"/api/klines?symbol=SOLUSDT&interval=5m&arm={p_arm1}&tier=Tier100",
            ):
                code, _, _ = _http_get(base, bad)
                self.assertEqual(code, 400, msg=f"expected HTTP 400 on {bad}, got {code}")

    def test_bg01_1t_bg04_bg05_bg06_ui01_and_zero_external_cdns(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va43_web_bg_") as tmp:
            vdir = Path(tmp)
            _build_v43_vault(vdir)
            base, _ = self._serve(vdir)

            status = json.loads(_http_get(base, "/api/status")[2])
            bg = status["bg01_1t"]
            self.assertEqual(bg["total"], 28)
            self.assertEqual(bg["plus_b"], 14)
            self.assertEqual(bg["minus_a"], 14)
            self.assertEqual(set(bg["by_arm"].keys()), {a for a, *_ in V4_ARMS})
            bg04 = bg["bg04"]
            self.assertEqual(bg04["tp_p4_hit"]["count"], 28)
            self.assertEqual(bg04["tp_p8_hit"]["count"], 14)
            self.assertEqual(bg04["tp_p12_hit"]["count"], 0)
            self.assertEqual(bg04["run_5_15_hit"]["count"], 14)
            self.assertEqual(bg04["run_8_15_hit"]["count"], 0)
            self.assertEqual(bg04["run_10_15_hit"]["count"], 14)
            bg06 = bg["bg06"]
            self.assertEqual(bg06["stop10_hit_count"], 14)
            self.assertAlmostEqual(float(bg06["stop10_hit_spread_bps_avg"]), 6.25, places=3)
            self.assertAlmostEqual(float(bg06["stop10_hit_same_l5_e8_avg"]), float(888 * E8), places=1)
            self.assertAlmostEqual(float(bg06["exit_queue_wait_ms_avg"]), 450.0, places=2)

            audit_txt = _http_get(base, "/api/audit?format=text")[2].decode("utf-8")
            self.assertIn("BG01_1T[ALL]: n=28", audit_txt)
            for arm, *_ in V4_ARMS:
                self.assertIn(f"BG01_1T[{arm}]: n=2", audit_txt)
            self.assertIn("BG04(p4=28/100.0% p8=14/50.0% p12=0/0.0% r5=14/50.0% r8=0/0.0% r10=14/50.0%)", audit_txt)
            self.assertIn("BG06(stop10=14,spread=6.25bp,same_l5_e8=88800000000,exit_qwait=450.0ms)", audit_txt)

            tr_res = json.loads(_http_get(
                base, "/api/vault/M3CycleV2/trades?tier=Tier100&side=Long&sort_by=queue_wait_ms&sort_dir=asc"
            )[2])
            self.assertGreater(len(tr_res["items"]), 0)
            for row in tr_res["items"]:
                self.assertEqual(row["side"], "Long")
                for col in ("exit_tfi_10s", "exit_sigma_15m_bps", "exit_er_5m", "exit_opp_l5_e8", "exit_queue_wait_ms"):
                    self.assertIn(col, row)
                    self.assertIsNotNone(row[col])

            for route in ("/", "/matrix", "/legacy"):
                html = _http_get(base, route)[2].decode("utf-8")
                self.assertIsNone(
                    re.search(r"<(?:script|link)\b[^>]+(?:https?:)?//", html, re.I),
                    msg=f"external CDN tag detected in {route}",
                )
            dash_html = _http_get(base, "/")[2].decode("utf-8")
            for cid in ("trSym", "trSide", "trReason", "trPnl", "trStub", "trSize", "trHead"):
                self.assertIn(f'id="{cid}"', dash_html)
            for skey in sorted(VALID_SORT_BY):
                self.assertIn(f'data-sort="{skey}"', dash_html)

    def test_v41_v421_historical_vault_backward_compatibility(self) -> None:
        m1_arm, m1_dir = "M1" + "Ref", "M1_" + "Ref"
        m1_v2_arm, m1_v2_dir = "M1Cycle" + "V2", "M1_" + "CycleV2"
        v1_arm, v1_dir = "M3Cycle" + "V1", "M3_" + "CycleV1"
        leg_sym = "ZETA" + "USDT"
        leg_sym2 = "FIL" + "USDT"
        leg_diff1 = "m1_" + "v1_minus_m1_ref"
        leg_diff2 = "m3_" + "v1_minus_m3_ref"

        with tempfile.TemporaryDirectory(prefix="va43_hist_") as tmp:
            vdir = Path(tmp)
            snaps = [_tier_snap(a, t, 100 if t == "Tier100" else 2000, 1)
                     for a in (m1_arm, v1_arm) for t in ("Tier100", "Tier2000")]
            (vdir / m1_v2_dir).mkdir(parents=True, exist_ok=True)
            for arm, subdir in ((m1_arm, m1_dir), (v1_arm, v1_dir)):
                vp = vdir / subdir
                vp.mkdir(parents=True, exist_ok=True)
                _write_jsonl(vp / "trades.jsonl", [{
                    "trade_id": 1, "arm": arm, "tier": "Tier100", "symbol": leg_sym, "side": "Long",
                    "close_ts_ns": BASE_TS_NS + 20_000_000_000, "hold_secs": 5.0, "qty_e8": 10 * E8,
                    "entry_px_e8": 5 * E8, "exit_px_e8": 5 * E8 + 800_000, "net_e8": 8_000_000,
                    "net_bps": 16.0, "drift_e8": 0, "exit_reason": "TakeProfitSv",
                }])
                # Historical BG-01 missing BG-04/BG-06 keys
                _write_jsonl(vp / "events.jsonl", [{
                    "event_type": "post_tp_first_hit_60s", "ts_ns": BASE_TS_NS + 85_000_000_000,
                    "arm": arm, "tier": "Tier100", "trade_id": 1, "symbol": leg_sym, "side": "Long",
                    "first_hit_10_20": "Timeout", "first_hit_ms": 60_000, "mo_60s_bps": 1.0,
                }])
                reg_row = {
                    "ts_ns": BASE_TS_NS + 60_000_000_000, "pulse_seq": 1,
                    "tiers": [s for s in snaps if s["arm"] == arm],
                }
                if arm == v1_arm:
                    reg_row["symbols"] = [
                        {"symbol": leg_sym, "mid_e8": 5 * E8},
                        {"symbol": leg_sym2, "mid_e8": 2 * E8},
                    ]
                _write_jsonl(vp / "regime_1m.jsonl", [reg_row])
                _write_jsonl(vp / "open_snap_15m.jsonl", [])
                (vp / "summary.json").write_text(json.dumps({
                    "arm": arm, "max_abs_drift_e8": 0, "tiers": [s for s in snaps if s["arm"] == arm],
                }), encoding="utf-8")

            (vdir / "summary_all.json").write_text(json.dumps({
                "global_max_abs_drift_e8": 0, "summary": {"events_total": 10, "portfolios": snaps},
                "differentials": [
                    {"id": leg_diff1, "tier": "Tier100", "d_mtm_usd": 1.25},
                    {"id": leg_diff2, "tier": "Tier100", "d_mtm_usd": -0.5},
                ],
            }), encoding="utf-8")

            base, _ = self._serve(vdir)
            for route in ("/api/status", "/api/audit", "/api/audit?format=text",
                          f"/api/vault/{m1_arm}/trades?tier=Tier100",
                          f"/api/vault/{m1_v2_arm}/trades?tier=Tier100",
                          f"/api/vault/{v1_arm}/trades?tier=Tier100",
                          f"/api/klines?symbol={leg_sym}&interval=5m&arm={m1_arm}&tier=Tier100"):
                code, _, _ = _http_get(base, route)
                self.assertEqual(code, 200, msg=f"historical compat failed on {route}: {code}")

            kl2_code, _, kl2_bytes = _http_get(
                base, f"/api/klines?symbol={leg_sym2}&interval=1m&arm={v1_arm}&tier=Tier100"
            )
            self.assertEqual(kl2_code, 200, msg=f"historical regime-only klines failed: {kl2_code}")
            kl2 = json.loads(kl2_bytes)
            self.assertEqual(len(kl2["candles"]), 1)
            self.assertAlmostEqual(kl2["candles"][0]["c"], 2.0, places=4)

            st = json.loads(_http_get(base, "/api/status")[2])
            self.assertIn(m1_arm, st["active_arms"])
            self.assertIn(m1_v2_arm, st["active_arms"])
            self.assertIn(v1_arm, st["active_arms"])
            self.assertEqual(st["bg01_1t"]["total"], 2)
            self.assertEqual(st["bg01_1t"]["bg06"]["stop10_hit_count"], 0)
            self.assertIsNone(st["bg01_1t"]["bg06"]["exit_queue_wait_ms_avg"])

    def test_manual_cmd_endpoints_202_400_503(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va43_man_") as tmp:
            vdir, cdir = Path(tmp) / "vault", Path(tmp) / "cmds"
            _build_v43_vault(vdir)
            base_off, _ = self._serve(vdir)
            c503, _ = _http_post(base_off, "/api/manual/close-cycle", {"arm": "M4Manual", "tier": "Tier200"})
            self.assertEqual(c503, 503)
            base_on, _ = self._serve(vdir, manual_cmd_dir=cdir)
            for bad in ({"arm": "M3CycleV2", "tier": "Tier200"}, {"arm": "M4Manual", "tier": "Tier99"}):
                c400, _ = _http_post(base_on, "/api/manual/close-cycle", bad)
                self.assertEqual(c400, 400)
            c202, b202 = _http_post(base_on, "/api/manual/close-position", {"arm": "M4Manual", "tier": "Tier200", "symbol": "AAVEUSDT", "side": "Short", "trade_id": 7})
            self.assertEqual(c202, 202)
            c_cyc, b_cyc = _http_post(base_on, "/api/manual/close-cycle", {"arm": "M4Manual", "tier": "Tier200"})
            self.assertEqual(c_cyc, 202)
            for b in (b202, b_cyc):
                cid = json.loads(b)["cmd_id"]
                self.assertTrue((cdir / f"{cid}.json").is_file())
            self.assertEqual(len(list(cdir.glob("*.tmp"))), 0)

    def test_tracemalloc_vault_load_under_25_mib(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va43_mem_") as tmp:
            vdir = Path(tmp)
            _build_v43_vault(vdir, trades_per_arm=80, mkt_pulses=120)
            tracemalloc.start()
            try:
                store = VaultObservatoryStore(vault_dir=vdir)
                _ = store.get_audit_payload()
                _ = store.build_audit_text()
                for arm, *_ in V4_ARMS:
                    _ = store.get_arm_trades(arm, "Tier100", limit=50)
                kcache = KlinesCache(store=store, offline=True)
                _ = kcache.get_klines("SOLUSDT", "5m", "M3CycleV2", "Tier100")
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            peak_mib = peak / (1024.0 * 1024.0)
            print(f"[TRACEMALLOC] V4.3 Web Observatory peak={peak_mib:.3f} MiB (< 25 MiB limit)")
            self.assertLess(peak, 25 * 1024 * 1024)


if __name__ == "__main__":
    unittest.main(verbosity=2)
