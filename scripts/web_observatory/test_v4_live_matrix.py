#!/usr/bin/env python3
"""1 Hz RAM live_matrix.json, /api/matrix, /matrix anti-flicker, tooltips & tracemalloc tests."""
from __future__ import annotations

import gzip
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import tracemalloc
import unittest
import urllib.request

sys.dont_write_bytecode = True
_SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from web_observatory import E8, M_CUM_V4, T_CRIT_V4, V4_ARMS, V4_DEFAULT_TIERS  # noqa: E402
from web_observatory.http_server import make_observatory_handler  # noqa: E402
from web_observatory.klines_cache import KlinesCache  # noqa: E402
from web_observatory.live_matrix_reader import LiveMatrixReader  # noqa: E402
from web_observatory.ui_matrix import render_matrix_html  # noqa: E402
from web_observatory.vault_store import VaultObservatoryStore  # noqa: E402

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_TIER_USD = {"Tier100": 100, "Tier200": 200, "Tier1000": 1000, "Tier2000": 2000}


def _http_get(base_url: str, path: str, accept_encoding: str = "identity") -> tuple[int, dict[str, str], bytes]:
    req = urllib.request.Request(f"{base_url}{path}", method="GET", headers={"Accept-Encoding": accept_encoding})
    with _OPENER.open(req, timeout=5.0) as resp:
        return resp.status, {k: str(v) for k, v in resp.headers.items()}, resp.read()


def _build_live_matrix_payload(*, status: str = "RUNNING", live_seq: int = 1, pulse_seq: int = 0) -> dict:
    ts_ns = 1_770_000_002_000_000_000 + live_seq * 1_000_000_000
    ports = []
    for a_idx, (arm, *_rest) in enumerate(V4_ARMS):
        for t_idx, tier in enumerate(V4_DEFAULT_TIERS):
            w0_e8 = _TIER_USD[tier] * E8
            op_e8 = w0_e8 + (a_idx + 1) * 1_000_000
            upnl_e8, vl_e8 = (t_idx + 1) * 500_000 * live_seq, (250_000 if a_idx % 2 == 1 else 0)
            ports.append({
                "arm": arm, "tier": tier, "w0_e8": w0_e8, "w_op_e8": w0_e8 + vl_e8,
                "op_wallet_e8": op_e8, "vault_locked_e8": vl_e8, "upnl_e8": upnl_e8,
                "manual_reserve_e8": 0, "manual_reserve_usd": 0.0, "manual_win_mod5": 0,
                "e_total_mtm_e8": op_e8 + upnl_e8 + vl_e8, "realized_net_e8": op_e8 - w0_e8 + vl_e8,
                "max_abs_drift_e8": 0, "trades_closed": a_idx + t_idx, "win_rate_pct": 60.0,
                "active_slots": 1, "active_longs": 1, "active_shorts": 0, "zombies_open": 0,
                "liquidations": 0, "vol_cap_vetoes": 1, "storm_shield_vetoes": 0,
                "dir_drift_vetoes": 0, "target_bps": 100 if "Target" in arm else 0,
            })
    return {
        "schema_version": 1, "run_id": "v4_run_live_test", "status": status,
        "classification": "DIAGNOSTIC_ABLATION_ONLY", "m_cum_ref": M_CUM_V4, "t_crit_ref": T_CRIT_V4,
        "live_seq": live_seq, "pulse_seq": pulse_seq, "ts_ns": ts_ns,
        "wall_ts_ms": int(time.time() * 1000), "elapsed_h": 0.25, "target_h": 168.0,
        "progress_pct": 0.1, "events_processed": 100 + live_seq, "global_max_abs_drift_e8": 0,
        "portfolios": ports,
    }


def _seed_vault_latest_state(vault_dir: Path) -> list[dict]:
    vault_dir.mkdir(parents=True, exist_ok=True)
    for _arm, vdir, *_rest in V4_ARMS:
        (vault_dir / vdir).mkdir(parents=True, exist_ok=True)
    snaps = [
        {
            "arm": arm, "tier": tier, "wallet_e8": _TIER_USD[tier] * E8,
            "equity_mtm_e8": _TIER_USD[tier] * E8, "unrealized_pnl_e8": 0,
            "realized_net_e8": 0, "max_abs_drift_e8": 0,
        }
        for arm, *_rest in V4_ARMS for tier in V4_DEFAULT_TIERS
    ]
    (vault_dir / "latest_state.json").write_text(
        json.dumps({
            "run_id": "v4_run_fb", "pulse_seq": 1, "ts_ns": 1_770_000_060_000_000_000,
            "events_processed": 500, "global_max_abs_drift_e8": 0, "snapshots": snaps, "open_positions": [],
        }),
        encoding="utf-8",
    )
    return snaps


def _write_live_file(path: Path, text: str, age_s: float = 0.0) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")
    ts = time.time() - age_s
    os.utime(path, (ts, ts))


def _start_server(vault_dir: Path, live_path: Path, spy_calls: list[int] | None = None, fail_on_vault: bool = False):
    store = VaultObservatoryStore(vault_dir=vault_dir)
    if spy_calls is not None:
        orig_get_audit = store.get_audit_payload

        def _wrapped_get_audit(force_health: bool = False):
            spy_calls[0] += 1
            if fail_on_vault:
                raise AssertionError("vault store.get_audit_payload called during valid ram_1hz")
            return orig_get_audit(force_health=force_health)

        store.get_audit_payload = _wrapped_get_audit  # type: ignore[method-assign]
    kcache = KlinesCache(vault_dir=vault_dir, store=store, offline=True)
    handler = make_observatory_handler(store, kcache, status_cache_ttl_s=2.0, live_matrix_path=live_path)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, handler, f"http://127.0.0.1:{srv.server_address[1]}"


class TestV4LiveMatrix(unittest.TestCase):
    def test_api_matrix_ram_1hz_cache_and_zero_vault_reads(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va43f_cache_") as tmp:
            tdir = Path(tmp)
            vault_dir, live_path = tdir / "vault", tdir / "live_matrix.json"
            vault_dir.mkdir(parents=True, exist_ok=True)
            _write_live_file(live_path, json.dumps(_build_live_matrix_payload(live_seq=7)))

            calls = [0]
            srv, handler, base_url = _start_server(vault_dir, live_path, spy_calls=calls, fail_on_vault=True)
            try:
                for _ in range(2):
                    code, hdrs, body = _http_get(base_url, "/api/matrix")
                    self.assertEqual(code, 200)
                    self.assertEqual(hdrs.get("Cache-Control"), "no-store")
                    data = json.loads(body)
                    self.assertEqual(data["live_source"], "ram_1hz")
                    self.assertEqual(data["live_seq"], 7)
                    self.assertEqual(len(data["portfolios"]), 64)
                    for p in data["portfolios"]:
                        self.assertEqual(
                            p["e_total_mtm_e8"],
                            p["op_wallet_e8"] + p["upnl_e8"] + p["vault_locked_e8"] + int(p.get("manual_reserve_e8") or 0),
                        )
                    self.assertEqual(len(data["arms_meta"]), 16)
                    self.assertTrue(all("symbols" not in m for m in data["arms_meta"]))
                self.assertEqual(calls[0], 0)
                self.assertEqual(handler.live_reader.parse_count, 1)

                _write_live_file(live_path, json.dumps(_build_live_matrix_payload(live_seq=8)), age_s=-2.0)
                code2, _hdrs2, body2 = _http_get(base_url, "/api/matrix")
                self.assertEqual(code2, 200)
                self.assertEqual(json.loads(body2)["live_seq"], 8)
                self.assertEqual(handler.live_reader.parse_count, 2)
                self.assertEqual(calls[0], 0)
            finally:
                srv.shutdown()
                srv.server_close()

    def test_api_matrix_gzip_and_fallbacks(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va43f_fb_") as tmp:
            tdir = Path(tmp)
            vault_dir, live_path = tdir / "vault", tdir / "live_matrix.json"
            snaps = _seed_vault_latest_state(vault_dir)
            _write_live_file(live_path, json.dumps(_build_live_matrix_payload(live_seq=3)))

            srv, _handler, base_url = _start_server(vault_dir, live_path)
            try:
                c_plain, h_plain, b_plain = _http_get(base_url, "/api/matrix", accept_encoding="identity")
                c_gz, h_gz, b_gz = _http_get(base_url, "/api/matrix", accept_encoding="gzip")
                self.assertEqual((c_plain, c_gz), (200, 200))
                self.assertNotIn("Content-Encoding", h_plain)
                self.assertEqual(h_gz.get("Content-Encoding"), "gzip")
                self.assertEqual(h_gz.get("Vary"), "Accept-Encoding")
                self.assertLess(len(b_gz), len(b_plain))
                j_plain, j_gz = json.loads(b_plain), json.loads(gzip.decompress(b_gz))
                for obj in (j_plain, j_gz):
                    obj.pop("live_age_ms", None)
                self.assertEqual(j_gz, j_plain)

                # Fallback 1: corrupt JSON
                _write_live_file(live_path, "{corrupt_json", age_s=-1.0)
                d1 = json.loads(_http_get(base_url, "/api/matrix")[2])
                self.assertEqual((d1["live_source"], len(d1["portfolios"])), ("vault_fallback", 64))

                # Fallback 2: stale mtime (> 15s)
                _write_live_file(live_path, json.dumps(_build_live_matrix_payload(live_seq=4)), age_s=30.0)
                d2 = json.loads(_http_get(base_url, "/api/matrix")[2])
                self.assertEqual((d2["live_source"], len(d2["portfolios"])), ("vault_fallback", 64))

                # Fallback 3: missing file
                live_path.unlink()
                d3 = json.loads(_http_get(base_url, "/api/matrix")[2])
                self.assertEqual((d3["live_source"], len(d3["portfolios"])), ("vault_fallback", 64))

                # Fallback 4a: FINAL_SUMMARY status
                _write_live_file(live_path, json.dumps(_build_live_matrix_payload(status="FINAL_SUMMARY", live_seq=5)))
                d4a = json.loads(_http_get(base_url, "/api/matrix")[2])
                self.assertEqual((d4a["live_source"], len(d4a["portfolios"])), ("vault_fallback", 64))

                # Fallback 4b: summary_all.json EOF even while live_matrix.json says RUNNING
                _write_live_file(live_path, json.dumps(_build_live_matrix_payload(status="RUNNING", live_seq=6)), age_s=-2.0)
                (vault_dir / "summary_all.json").write_text(
                    json.dumps({
                        "run_id": "v4_run_eof", "global_max_abs_drift_e8": 0, "arm_vaults": [],
                        "summary": {"events_total": 900, "global_max_abs_drift_e8": 0, "portfolios": snaps},
                    }),
                    encoding="utf-8",
                )
                d4b = json.loads(_http_get(base_url, "/api/matrix")[2])
                self.assertEqual((d4b["live_source"], len(d4b["portfolios"])), ("vault_fallback", 64))
            finally:
                srv.shutdown()
                srv.server_close()

    def test_matrix_html_1hz_anti_flicker_tooltips_and_tracemalloc(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va43f_ui_") as tmp:
            tdir = Path(tmp)
            vault_dir, live_path = tdir / "vault", tdir / "live_matrix.json"
            _seed_vault_latest_state(vault_dir)
            _write_live_file(live_path, json.dumps(_build_live_matrix_payload(live_seq=9)))

            srv, _handler, base_url = _start_server(vault_dir, live_path)
            try:
                code, _hdrs, body = _http_get(base_url, "/matrix")
                self.assertEqual(code, 200)
                html = body.decode("utf-8")
                self.assertNotRegex(html, r"https?://")
                self.assertNotRegex(html, r"max-width:\s*\d+px")
                for tok in (
                    "Auto 1s: ON", "/api/matrix", "srcBadge", "1 Hz RAM", "60s Vault",
                    "mxArmTip", "MX.busy", "visibilitychange", "initArmTooltips",
                    "M3_11", "M5_HEAVY_17", "UNIVERSE_18", "VolCap 120", "Hyper1200",
                    "A2.4 (72/40)", "EXP_05 (6h)", "Poda L2A/L2B", "Telegram Tier200",
                ):
                    self.assertIn(tok, html)
                for arm, _vd, code_lbl, *_rest in V4_ARMS:
                    self.assertIn(arm, html)
                    self.assertIn(code_lbl, html)

                tracemalloc.start()
                try:
                    reader = LiveMatrixReader(live_path, vault_dir=vault_dir)
                    self.assertIsNotNone(reader.read_normalized())
                    d_ram = json.loads(_http_get(base_url, "/api/matrix")[2])
                    self.assertEqual(d_ram["live_source"], "ram_1hz")
                    live_path.unlink()
                    d_fb = json.loads(_http_get(base_url, "/api/matrix")[2])
                    self.assertEqual(d_fb["live_source"], "vault_fallback")
                    _ = render_matrix_html()
                    _, peak = tracemalloc.get_traced_memory()
                finally:
                    tracemalloc.stop()
                self.assertLess(peak, 25 * 1024 * 1024, msg=f"tracemalloc peak {peak} >= 25 MiB")
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
