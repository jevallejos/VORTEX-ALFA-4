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

sys.dont_write_bytecode = True
REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from web_observatory import CAUSAL_DIFF_SPECS, E8, M_CUM_V4, T_CRIT_V4, V4_ARMS  # noqa: E402
from web_observatory._test_v43_fixtures import (  # noqa: E402
    BASE_TS_NS, _build_v43_vault, _http_get, _http_post, _tier_snap, _write_jsonl,
)
from web_observatory.http_server import make_observatory_handler  # noqa: E402
from web_observatory.klines_cache import KlinesCache  # noqa: E402
from web_observatory.vault_store import VaultObservatoryStore  # noqa: E402
from web_observatory.vault_trades_query import VALID_SORT_BY  # noqa: E402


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

    def test_v43_endpoints_16x4_matrix_and_purged_http_400(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va43_web_") as tmp:
            vdir = Path(tmp)
            _build_v43_vault(vdir)
            base, _ = self._serve(vdir)

            for route in ("/", "/matrix", "/legacy", "/health", "/api/status", "/api/audit", "/api/audit?format=text"):
                code, _, _ = _http_get(base, route)
                self.assertEqual(code, 200, msg=f"{route} returned {code}")

            status = json.loads(_http_get(base, "/api/status")[2])
            self.assertEqual(status["m_cum_ref"], M_CUM_V4)
            self.assertEqual(M_CUM_V4, 344)
            self.assertAlmostEqual(float(status["t_crit_ref"]), T_CRIT_V4, places=6)
            self.assertAlmostEqual(T_CRIT_V4, 4.1806, places=4)
            self.assertEqual(status["active_arms"], [a for a, *_ in V4_ARMS])
            self.assertEqual(len(status["active_arms"]), 16)
            self.assertEqual(len(status["portfolios"]), 64)
            self.assertEqual(len(CAUSAL_DIFF_SPECS), 29)
            self.assertEqual(len(status["differentials"]), len(CAUSAL_DIFF_SPECS) * 4)
            self.assertEqual(sum(1 for p in status["portfolios"] if p.get("is_target")), 28)
            self.assertEqual(sum(1 for p in status["portfolios"] if p.get("is_manual")), 12)
            self.assertEqual(sum(1 for p in status["portfolios"] if p.get("uses_dir_drift")), 12)

            for arm, *_ in V4_ARMS:
                c_tr, _, tr_b = _http_get(base, f"/api/vault/{arm}/trades?tier=Tier100")
                self.assertEqual(c_tr, 200, msg=f"trades failed for {arm}")
                self.assertEqual(json.loads(tr_b)["arm"], arm)

            c_kl, _, kl_b = _http_get(base, "/api/klines?symbol=LTCUSDT&interval=5m&arm=M5HeavyCycleV2&tier=Tier100")
            self.assertEqual(c_kl, 200)
            self.assertEqual(json.loads(kl_b)["symbol"], "LTCUSDT")

            p_arm1, p_arm2, p_sym = "M1" + "Ref", "M3Cycle" + "V1", "ZETA" + "USDT"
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
            self.assertEqual(bg["total"], 32)
            self.assertEqual(bg["plus_b"], 16)
            self.assertEqual(bg["minus_a"], 16)
            self.assertEqual(set(bg["by_arm"].keys()), {a for a, *_ in V4_ARMS})
            bg04 = bg["bg04"]
            self.assertEqual(bg04["tp_p4_hit"]["count"], 32)
            self.assertEqual(bg04["tp_p8_hit"]["count"], 16)
            self.assertEqual(bg04["tp_p12_hit"]["count"], 0)
            self.assertEqual(bg04["run_5_15_hit"]["count"], 16)
            self.assertEqual(bg04["run_8_15_hit"]["count"], 0)
            self.assertEqual(bg04["run_10_15_hit"]["count"], 16)
            bg06 = bg["bg06"]
            self.assertEqual(bg06["stop10_hit_count"], 16)
            self.assertAlmostEqual(float(bg06["stop10_hit_spread_bps_avg"]), 6.25, places=3)
            self.assertAlmostEqual(float(bg06["stop10_hit_same_l5_e8_avg"]), float(888 * E8), places=1)
            self.assertAlmostEqual(float(bg06["exit_queue_wait_ms_avg"]), 450.0, places=2)

            audit_txt = _http_get(base, "/api/audit?format=text")[2].decode("utf-8")
            self.assertIn("BG01_1T[ALL]: n=32", audit_txt)
            for arm, *_ in V4_ARMS:
                self.assertIn(f"BG01_1T[{arm}]: n=2", audit_txt)
            self.assertIn("BG04(p4=32/100.0% p8=16/50.0% p12=0/0.0% r5=16/50.0% r8=0/0.0% r10=16/50.0%)", audit_txt)
            self.assertIn("BG06(stop10=16,spread=6.25bp,same_l5_e8=88800000000,exit_qwait=450.0ms)", audit_txt)

            tr_res = json.loads(_http_get(base, "/api/vault/M3CycleV2/trades?tier=Tier100&side=Long&sort_by=queue_wait_ms&sort_dir=asc")[2])
            self.assertGreater(len(tr_res["items"]), 0)
            for row in tr_res["items"]:
                self.assertEqual(row["side"], "Long")
                for col in ("exit_tfi_10s", "exit_sigma_15m_bps", "exit_er_5m", "exit_opp_l5_e8", "exit_queue_wait_ms"):
                    self.assertIn(col, row)
                    self.assertIsNotNone(row[col])

            for route in ("/", "/matrix", "/legacy"):
                html = _http_get(base, route)[2].decode("utf-8")
                self.assertIsNone(re.search(r"<(?:script|link)\b[^>]+(?:https?:)?//", html, re.I), msg=f"external CDN tag detected in {route}")
            dash_html = _http_get(base, "/")[2].decode("utf-8")
            for cid in ("trSym", "trSide", "trReason", "trPnl", "trStub", "trSize", "trHead"):
                self.assertIn(f'id="{cid}"', dash_html)
            for skey in sorted(VALID_SORT_BY):
                self.assertIn(f'data-sort="{skey}"', dash_html)

    def test_v41_v421_historical_vault_backward_compatibility(self) -> None:
        m1_arm, m1_dir = "M1" + "Ref", "M1_" + "Ref"
        m1_v2_arm, m1_v2_dir = "M1Cycle" + "V2", "M1_" + "CycleV2"
        v1_arm, v1_dir = "M3Cycle" + "V1", "M3_" + "CycleV1"
        leg_sym, leg_sym2 = "ZETA" + "USDT", "FIL" + "USDT"
        leg_diff1, leg_diff2 = "m1_" + "v1_minus_m1_ref", "m3_" + "v1_minus_m3_ref"

        with tempfile.TemporaryDirectory(prefix="va43_hist_") as tmp:
            vdir = Path(tmp)
            snaps = [_tier_snap(a, t, 100 if t == "Tier100" else 2000, 1) for a in (m1_arm, v1_arm) for t in ("Tier100", "Tier2000")]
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
                reg_row = {"ts_ns": BASE_TS_NS + 60_000_000_000, "pulse_seq": 1, "tiers": [s for s in snaps if s["arm"] == arm]}
                if arm == v1_arm:
                    reg_row["symbols"] = [{"symbol": leg_sym, "mid_e8": 5 * E8}, {"symbol": leg_sym2, "mid_e8": 2 * E8}]
                _write_jsonl(vp / "regime_1m.jsonl", [reg_row])
                _write_jsonl(vp / "open_snap_15m.jsonl", [])
                (vp / "summary.json").write_text(json.dumps({"arm": arm, "max_abs_drift_e8": 0, "tiers": [s for s in snaps if s["arm"] == arm]}), encoding="utf-8")

            (vdir / "summary_all.json").write_text(json.dumps({
                "global_max_abs_drift_e8": 0, "summary": {"events_total": 10, "portfolios": snaps},
                "differentials": [{"id": leg_diff1, "tier": "Tier100", "d_mtm_usd": 1.25}, {"id": leg_diff2, "tier": "Tier100", "d_mtm_usd": -0.5}],
            }), encoding="utf-8")

            base, _ = self._serve(vdir)
            for route in (
                "/api/status", "/api/audit", "/api/audit?format=text",
                f"/api/vault/{m1_arm}/trades?tier=Tier100", f"/api/vault/{m1_v2_arm}/trades?tier=Tier100",
                f"/api/vault/{v1_arm}/trades?tier=Tier100", f"/api/klines?symbol={leg_sym}&interval=5m&arm={m1_arm}&tier=Tier100",
            ):
                code, _, _ = _http_get(base, route)
                self.assertEqual(code, 200, msg=f"historical compat failed on {route}: {code}")

            kl2_code, _, kl2_bytes = _http_get(base, f"/api/klines?symbol={leg_sym2}&interval=1m&arm={v1_arm}&tier=Tier100")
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
