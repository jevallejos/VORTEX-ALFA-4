#!/usr/bin/env python3
"""Offline HTTP integration & QA suite for the V1.3 5-vault Web Observatory (Prompt 4B).

Pure Python 3 stdlib (`unittest`, `http.server`, `urllib.request`, `html.parser`).
Zero external dependencies, zero live internet calls, `sys.dont_write_bytecode = True`.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

from datetime import datetime, timezone
from html.parser import HTMLParser
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import live_feeder_bybit as feeder  # noqa: E402
import vortex_paper_ablation_web as web  # noqa: E402
from web_observatory import V13_ARMS, V13_TIERS, tier_w0_e8  # noqa: E402
from web_observatory.http_server import make_observatory_handler  # noqa: E402
from web_observatory.klines_cache import KlinesCache  # noqa: E402
from web_observatory.vault_store import VaultObservatoryStore  # noqa: E402

TS_0 = 1_765_000_020_000_000_000
TS_1 = TS_0 + 60_000_000_000
TS_2 = TS_0 + 120_000_000_000  # Known $95 crossing timestamp for M3
TS_3 = TS_0 + 180_000_000_000
_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class _SelectAuditParser(HTMLParser):
    """Collect every <select> id and its child <option> (value, label) pairs."""

    def __init__(self) -> None:
        super().__init__()
        self.selects: dict[str, list[tuple[str, str]]] = {}
        self._cur_sel: str | None = None
        self._in_opt = False
        self._opt_val = ""
        self._opt_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        amap = dict(attrs)
        if tag == "select":
            self._cur_sel = str(amap.get("id") or f"anon_{len(self.selects)}")
            self.selects.setdefault(self._cur_sel, [])
        elif tag == "option" and self._cur_sel is not None:
            self._in_opt, self._opt_val, self._opt_buf = True, str(amap.get("value") or ""), []

    def handle_data(self, data: str) -> None:
        if self._in_opt:
            self._opt_buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "option" and self._in_opt and self._cur_sel is not None:
            self.selects[self._cur_sel].append((self._opt_val, "".join(self._opt_buf).strip()))
            self._in_opt = False
        elif tag == "select":
            self._cur_sel = None


def _http_get(base_url: str, path: str) -> tuple[int, str, str]:
    req = urllib.request.Request(f"{base_url}{path}", method="GET")
    try:
        with _LOCAL_OPENER.open(req, timeout=10) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        return err.code, err.headers.get("Content-Type", ""), err.read().decode("utf-8")


def _get_json(base_url: str, path: str, expected_code: int = 200) -> dict:
    code, ctype, body = _http_get(base_url, path)
    if code != expected_code:
        raise AssertionError(f"GET {path} -> HTTP {code} (expected {expected_code}): {body}")
    if "application/json" not in ctype:
        raise AssertionError(f"GET {path} unexpected Content-Type: {ctype!r}")
    return json.loads(body)


def _start_server(vault_dir: Path) -> tuple[ThreadingHTTPServer, threading.Thread, str]:
    store = VaultObservatoryStore(vault_dir=vault_dir)
    cache = KlinesCache(vault_dir=vault_dir, store=store, offline=True)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_observatory_handler(store, cache))
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    host, port = srv.server_address
    return srv, th, f"http://{host}:{port}"


def _stop_server(srv: ThreadingHTTPServer, th: threading.Thread) -> None:
    srv.shutdown()
    srv.server_close()
    th.join(timeout=5)


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    txt = "\n".join(json.dumps(r, separators=(",", ":")) for r in rows)
    path.write_text((txt + "\n") if txt else "", encoding="utf-8", newline="\n")


def _mk_trade(tid: int, tier: str, epx: int, xpx: int, t0: int, dt_s: int, fr: float, net: int, bps: float, rsn: str, pr: str, wal: int) -> dict:
    return {
        "trade_id": tid, "arm": "M3M2Steroids12", "tier": tier, "symbol": "SOLUSDT", "side": "Long",
        "qty_e8": 100_000_000, "entry_px_e8": epx, "exit_px_e8": xpx,
        "first_fill_ts_ns": t0, "close_ts_ns": t0 + dt_s * 1_000_000_000, "hold_ns": dt_s * 1_000_000_000,
        "fill_ratio": fr, "is_stub_fill": fr < 0.15, "gross_e8": net + 900_000,
        "fee_in_e8": 400_000, "fee_out_e8": 500_000, "funding_e8": 0, "net_e8": net, "net_bps": bps,
        "mfe_bps": 22.5, "mae_bps": 4.2, "exit_reason": rsn, "prune_rule": pr, "wallet_after_e8": wal, "drift_e8": 0,
    }


def _build_rich_5vault_fixture(vault_dir: Path) -> None:
    """Create realistic 5-vault x 5-tier PULSE fixture exercising all V1.3 features."""
    sol_px = [148.5, 150.2, 151.8, 153.0]
    m3_pts = [(6_800_000_000, 0, 200_000_000, 7_000_000_000), (7_800_000_000, 0, 1_000_000_000, 8_800_000_000),
              (8_000_000_000, 300_000_000, 1_200_000_000, 9_500_000_000), (8_000_000_000, 300_000_000, 1_200_000_000, 9_500_000_000)]
    snapshots: list[dict] = []

    for arm, vdir, _, _, tr_on, _ in V13_ARMS:
        vp = vault_dir / vdir
        vp.mkdir(parents=True, exist_ok=True)
        reg_rows: list[dict] = []
        for idx, ts in enumerate((TS_0, TS_1, TS_2, TS_3)):
            tiers_row: list[dict] = []
            for tier, _, _ in V13_TIERS:
                w0 = tier_w0_e8(tier)
                if tier == "Micro64" and arm == "M1M2SteroidsHiVol":
                    wal, upnl, vl, eq, comp, sf, vpend, ph = 8_000_000_000, -200_000_000, 1_200_000_000, 9_000_000_000, 1_600_000_000, 90_000_000, 40_000_000, "Payback"
                elif tier == "Micro64" and arm == "M3M2Steroids12":
                    wal, upnl, vl, eq = m3_pts[idx]
                    comp, sf, vpend, ph = 1_600_000_000, 80_000_000, 30_000_000, "Payback"
                elif tier == "Micro64" and arm == "M4M2Steroids18":
                    wal, upnl, vl, eq, comp, sf, vpend, ph = 7_000_000_000, 50_000_000, 200_000_000, 7_250_000_000, 400_000_000, 60_000_000, 20_000_000, "Payback"
                elif tier == "Micro64":
                    wal, upnl, vl, eq, comp, sf, vpend, ph = w0 + 100_000_000, 0, 0, w0 + 100_000_000, 0, 0, 0, "None"
                else:
                    vl = 300_000_000 if tr_on else 0
                    wal, upnl, eq = w0 + 150_000_000, 0, w0 + 150_000_000 + vl
                    comp, sf, vpend, ph = (100_000_000, 50_000_000, 20_000_000, "Payback") if tr_on else (0, 0, 0, "None")
                tiers_row.append({
                    "tier": tier, "wallet_e8": wal, "equity_mtm_e8": eq, "upnl_e8": upnl, "vault_locked_e8": vl,
                    "sinking_fund_e8": sf, "vault_pending_e8": vpend, "compound_e8": comp, "treasury_phase": ph,
                })
                if idx == 3:
                    snapshots.append({
                        "arm": arm, "tier": tier, "wallet_e8": wal, "equity_mtm_e8": eq, "unrealized_pnl_e8": upnl,
                        "realized_net_e8": (wal + vl) - w0, "fees_e8": 2_500_000, "funding_e8": -120_000, "max_abs_drift_e8": 0,
                        "trades_closed": 5, "wins": 4, "losses": 1, "win_rate": 0.8,
                        "liquidations_count": 1 if (arm == "M3M2Steroids12" and tier == "Micro64") else 0,
                        "compound_e8": comp, "sinking_fund_e8": sf, "vault_pending_e8": vpend, "treasury_phase": ph,
                    })
            reg_rows.append({"pulse_seq": idx + 1, "ts_ns": ts, "arm": arm, "btc_u_bps": 1.25, "tiers": tiers_row, "symbols": [{"symbol": "SOLUSDT", "mark_px": sol_px[idx]}]})
        _write_jsonl(vp / "regime_1m.jsonl", reg_rows)
        _write_jsonl(vp / "trades.jsonl", [])
        _write_jsonl(vp / "events.jsonl", [])

    m3_trades = [
        _mk_trade(301, "Micro64", 14_850_000_000, 14_920_000_000, TS_0, 30, 0.10, 300_000, 11.5, "PruneAntiStub", "AntiStub", 6_800_300_000),
        _mk_trade(302, "Micro64", 15_000_000_000, 15_180_000_000, TS_1, 45, 1.00, 17_100_000, 14.2, "TakeProfitSv", "None", 8_000_000_000),
        *[_mk_trade(tid, t, 15_000_000_000, 15_150_000_000, TS_1, 40, 0.99, 28_800_000, 12.0, "TakeProfitSv", "None", tier_w0_e8(t) + 150_000_000)
          for tid, t in enumerate(("Tier200", "Tier500", "Tier1000", "Control2000"), start=303)],
    ]
    _write_jsonl(vault_dir / "M3_M2Steroids12" / "trades.jsonl", m3_trades)
    _write_jsonl(vault_dir / "M3_M2Steroids12" / "events.jsonl", [
        {"event_type": "markout_update", "ts_ns": TS_1 + 105_000_000_000, "arm": "M3M2Steroids12", "tier": "Micro64", "trade_id": 302, "symbol": "SOLUSDT",
         "markout_1s_bps": 2.5, "markout_5s_bps": 4.1, "markout_15s_bps": 6.8, "markout_60s_bps": 9.3},
        {"event_type": "prune_action", "ts_ns": TS_0 + 29_000_000_000, "arm": "M3M2Steroids12", "tier": "Micro64", "symbol": "SOLUSDT", "side": "Long",
         "rule": "AntiStub", "action": "maker_bbo_evict", "cost_e8": 500_000, "sinking_fund_e8": 80_000_000, "mae_bps": 4.2},
        {"event_type": "vault_sweep", "ts_ns": TS_2 - 5_000_000_000, "arm": "M3M2Steroids12", "tier": "Micro64", "amount_e8": 200_000_000,
         "op_wallet_after_e8": 8_000_000_000, "vault_pending_after_e8": 30_000_000, "vault_locked_after_e8": 1_200_000_000, "phase_after": "Payback"},
        {"event_type": "liquidation", "ts_ns": TS_2 + 1_000_000_000, "arm": "M3M2Steroids12", "tier": "Micro64", "symbol": "DOGEUSDT", "side": "Short",
         "qty_e8": 500_000_000, "entry_px_e8": 20_000_000, "mark_px_e8": 24_000_000, "margin_lost_e8": 380_000_000, "net_e8": -400_000_000, "trade_id": 399},
        {"event_type": "funding_settlement", "ts_ns": TS_2 + 2_000_000_000, "arm": "M3M2Steroids12", "tier": "Micro64", "symbol": "SOLUSDT",
         "funding_rate": 0.0001, "mark_price_e8": 15_180_000_000, "funding_cost_e8": -120_000},
    ])
    open_positions = [
        {"arm": "M3M2Steroids12", "tier": "Micro64", "symbol": "SOLUSDT", "side": "Long", "qty_e8": 100_000_000,
         "entry_px_e8": 15_000_000_000, "mark_px_e8": 15_300_000_000, "tp_px_e8": 15_450_000_000, "liq_px_e8": 12_100_000_000,
         "upnl_e8": 300_000_000, "hold_secs": 60.0, "entry_ts_ns": TS_2},
        {"arm": "M1M2SteroidsHiVol", "tier": "Micro64", "symbol": "ZETAUSDT", "side": "Short", "qty_e8": 2_000_000_000,
         "entry_px_e8": 50_000_000, "mark_px_e8": 51_000_000, "tp_px_e8": 49_000_000, "liq_px_e8": 59_500_000,
         "upnl_e8": -200_000_000, "hold_secs": 45.0, "entry_ts_ns": TS_2},
    ]
    (vault_dir / "latest_state.json").write_text(
        json.dumps({"run_id": "v13_web_qa", "pulse_seq": 4, "ts_ns": TS_3, "events_processed": 12_345,
                    "global_max_abs_drift_e8": 0, "snapshots": snapshots, "open_positions": open_positions}) + "\n",
        encoding="utf-8", newline="\n",
    )


def _find_release_binary() -> Path:
    for name in ("vortex-alfa.exe", "vortex-alfa"):
        cand = REPO_ROOT / "target" / "release" / name
        if cand.is_file():
            return cand
    raise AssertionError("Release binary target/release/vortex-alfa(.exe) not found")


def _build_synthetic_24sym_stream() -> list[dict]:
    events: list[dict] = []
    base_ns, next_fund_ns = 1_765_000_000_000_000_000, 1_765_028_800_000_000_000
    specs = {
        "BTCUSDT": (5_000_000_000_000, 10_000_000, 100_000), "1000PEPEUSDT": (360_000, 100, 10_000_000_000),
        "SOLUSDT": (14_000_000_000, 1_000_000, 10_000_000), "ZETAUSDT": (50_000_000, 10_000, 100_000_000),
        "AAVEUSDT": (15_000_000_000, 1_000_000, 1_000_000),
    }
    for idx, sym in enumerate(feeder.V13_SYMBOLS):
        _, tick_e8, qty_e8 = specs.get(sym, (100_000_000, 10_000, 100_000_000))
        ts = base_ns + idx * 1_000_000
        events.append({"type": "Spec", "recv_ns": ts, "exch_ns": ts, "symbol": sym, "tick_size_e8": tick_e8,
                       "qty_step_e8": qty_e8, "min_order_qty_e8": qty_e8, "min_notional_e8": 500_000_000, "funding_interval_mins": 480})
    for sec in range(3):
        t_sec = base_ns + 100_000_000 + sec * 1_200_000_000
        for j, sym in enumerate(("BTCUSDT", "1000PEPEUSDT", "SOLUSDT", "ZETAUSDT", "AAVEUSDT")):
            px_e8, tick_e8, qty_e8 = specs[sym]
            ts, bid_e8, ask_e8 = t_sec + j * 10_000_000, px_e8 + sec * tick_e8, px_e8 + (sec + 1) * tick_e8
            events.append({"type": "OracleBbo", "recv_ns": ts, "exch_ns": ts, "symbol": sym, "bid_e8": bid_e8, "ask_e8": ask_e8, "bid_qty_e8": qty_e8 * 10, "ask_qty_e8": qty_e8 * 10})
            events.append({"type": "OracleTrade", "recv_ns": ts + 1_000_000, "exch_ns": ts + 1_000_000, "symbol": sym, "side": "Long" if sec % 2 == 0 else "Short", "price_e8": bid_e8, "qty_e8": qty_e8 * 5})
            if sym != "BTCUSDT":
                events.append({"type": "BookL2", "recv_ns": ts + 2_000_000, "exch_ns": ts + 2_000_000, "symbol": sym, "bids": [[bid_e8, qty_e8 * 20]], "asks": [[ask_e8, qty_e8 * 20]]})
                events.append({"type": "Trade", "recv_ns": ts + 3_000_000, "exch_ns": ts + 3_000_000, "symbol": sym, "side": "Long", "price_e8": ask_e8, "qty_e8": qty_e8 * 3})
                events.append({"type": "FundingTick", "recv_ns": ts + 4_000_000, "exch_ns": ts + 4_000_000, "symbol": sym, "funding_rate": 0.0001, "next_funding_ns": next_fund_ns, "mark_price_e8": bid_e8, "is_settlement": False})
    return events


class TestV13WebObservatoryIntegration(unittest.TestCase):
    """5-part offline HTTP integration & forensic math verification suite."""

    def test_1_cli_help_and_vault_dir_bridge(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS_DIR / "vortex_paper_ablation_web.py"), "--help"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=20, check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        help_txt = proc.stdout + "\n" + proc.stderr
        for flag in ("--vault-dir", "--offline-klines", "--host", "--port", "--summary-json", "--events-jsonl", "--trades-jsonl"):
            self.assertIn(flag, help_txt)
        parsed = web.parse_args(["--vault-dir", "data_local/vault_168h", "--offline-klines", "--port", "0"])
        self.assertEqual(parsed.vault_dir, "data_local/vault_168h")
        self.assertTrue(parsed.offline_klines)
        self.assertEqual(parsed.port, 0)

    def test_2_rich_5vault_http_200_and_strict_400(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va3_web_rich_") as tmp:
            vdir = Path(tmp) / "vault_168h"
            _build_rich_5vault_fixture(vdir)
            srv, th, base = _start_server(vdir)
            try:
                for p in ("/", "/legacy"):
                    code, ctype, html = _http_get(base, p)
                    self.assertEqual(code, 200)
                    self.assertIn("text/html", ctype)
                    self.assertIn("<!doctype html>", html.lower())

                self.assertEqual(_get_json(base, "/health"), {"ok": True})
                st = _get_json(base, "/api/status")
                self.assertEqual((len(st["portfolios"]), len(st["vaults_health"]), len(st["heatmap_5x5"])), (25, 5, 5))

                aud = _get_json(base, "/api/audit")
                self.assertEqual(aud["classification"], "DIAGNOSTIC_ABLATION_ONLY")
                self.assertEqual(aud["global_max_abs_drift_e8"], 0)
                t_code, t_ct, t_body = _http_get(base, "/api/audit?format=text")
                self.assertEqual(t_code, 200)
                self.assertIn("text/plain", t_ct)
                self.assertIn("VORTEX-ALFA-3 V1.3 FORENSIC AUDIT", t_body)

                tr = _get_json(base, "/api/vault/M3_M2Steroids12/trades?tier=Micro64")
                self.assertEqual((tr["arm"], tr["tier"], tr["total_matched"]), ("M3M2Steroids12", "Micro64", 2))
                tr_leg = _get_json(base, "/api/trades?arm=M3_M2Steroids12&tier=Micro64")
                self.assertEqual((tr_leg["total"], tr_leg["page"], tr_leg["start_rank"]), (2, 1, 1))
                evs = _get_json(base, "/api/vault/M3_M2Steroids12/events?tier=Micro64")
                self.assertEqual({e["event_type"] for e in evs["items"]}, {"vault_sweep", "prune_action", "liquidation", "funding_settlement"})
                evs_sw = _get_json(base, "/api/vault/M3_M2Steroids12/events?tier=Micro64&event_type=vault_sweep")
                self.assertEqual(evs_sw["total_matched"], 1)
                fifo = _get_json(base, "/api/vault/M3_M2Steroids12/fifo")
                self.assertEqual((len(fifo["tiers"]), fifo["tiers"][0]["stub_fills_lt_15pct"]), (5, 1))

                kl = _get_json(base, "/api/klines?symbol=SOLUSDT&interval=1m&arm=M3_M2Steroids12&tier=Micro64")
                self.assertEqual(kl["source"], "vault_offline_fallback")
                self.assertGreaterEqual(len(kl["candles"]), 3)
                ov = kl["overlays"]
                self.assertAlmostEqual(ov["entry_px"], 150.0, places=6)
                self.assertAlmostEqual(ov["tp_px"], 154.5, places=6)
                self.assertAlmostEqual(ov["liq_px"], 121.0, places=6)
                self.assertGreaterEqual(len(ov["trade_markers"]), 2)

                for bad in (
                    "/api/vault/M3_M2Steroids12/trades?tier=ALL", "/api/vault/M3_M2Steroids12/trades?tier=Todos",
                    "/api/vault/ALL/trades?tier=Micro64", "/api/vault/Todos/trades?tier=Micro64", "/api/vault/M3_M2Steroids12/trades",
                    "/api/vault/M3_M2Steroids12/events?tier=ALL", "/api/vault/M3_M2Steroids12/events?tier=Todos", "/api/vault/M3_M2Steroids12/events",
                    "/api/vault/ALL/fifo", "/api/vault/Todos/fifo",
                    "/api/klines?symbol=SOLUSDT&interval=1m&arm=M3_M2Steroids12&tier=ALL",
                    "/api/klines?symbol=SOLUSDT&interval=1m&arm=M3_M2Steroids12&tier=Todos",
                    "/api/klines?symbol=SOLUSDT&interval=1m&arm=ALL&tier=Micro64",
                    "/api/klines?symbol=SOLUSDT&interval=1m&arm=Todos&tier=Micro64",
                    "/api/klines?symbol=SOLUSDT&interval=1m&arm=M3_M2Steroids12",
                    "/api/klines?symbol=SOLUSDT&interval=7m&arm=M3_M2Steroids12&tier=Micro64",
                    "/api/klines?symbol=BADCOIN&interval=1m&arm=M3_M2Steroids12&tier=Micro64",
                    "/api/trades?arm=M3_M2Steroids12&tier=ALL", "/api/trades?arm=M3_M2Steroids12&tier=Todos",
                    "/api/trades?arm=ALL&tier=Micro64", "/api/trades?arm=Todos&tier=Micro64", "/api/trades?arm=M3_M2Steroids12",
                ):
                    self.assertIn("error", _get_json(base, bad, expected_code=400), msg=bad)
            finally:
                _stop_server(srv, th)

    def test_3_strict_html_audit_zero_all_zero_cdn_and_required_ui_tokens(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va3_web_html_") as tmp:
            vdir = Path(tmp) / "vault_168h"
            _build_rich_5vault_fixture(vdir)
            srv, th, base = _start_server(vdir)
            try:
                for route, arm_id, tier_id in (("/", "gArm", "gTier"), ("/legacy", "fArm", "fTier")):
                    code, _, html = _http_get(base, route)
                    self.assertEqual(code, 200)
                    parser = _SelectAuditParser()
                    parser.feed(html)
                    for sel_id, opts in parser.selects.items():
                        for val, lbl in opts:
                            for tok in ("all", "todos"):
                                self.assertNotIn(tok, val.lower(), msg=f"{route} #{sel_id} val={val!r}")
                                self.assertNotIn(tok, lbl.lower(), msg=f"{route} #{sel_id} lbl={lbl!r}")
                    self.assertEqual([v for v, _ in parser.selects[arm_id]], [a[0] for a in V13_ARMS])
                    self.assertEqual([v for v, _ in parser.selects[tier_id]], [t[0] for t in V13_TIERS])
                    lower_html = html.lower()
                    for cdn in ("http://", "https://", "fonts.googleapis", "unpkg.com", "jsdelivr", "cdnjs", "tailwindcss", "chart.js"):
                        self.assertNotIn(cdn, lower_html, msg=f"{route} leaked {cdn}")

                _, _, main_html = _http_get(base, "/")
                for tok in ("<canvas", "ohlcCanvas", "fifoCanvas", "goalCanvas", "% Cap", "% Precio", "% ROI 5x",
                            "B_mid", "B_max", "Payback", "Vault Pending", "Vault Locked", "$64", "$95",
                            "DIAGNOSTIC_ABLATION_ONLY", "314", "4.162"):
                    self.assertIn(tok, main_html, msg=f"/ missing {tok!r}")
            finally:
                _stop_server(srv, th)

    def test_4_anti_double_counting_dual_upnl_goal_and_markout_math(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va3_web_math_") as tmp:
            vdir = Path(tmp) / "vault_168h"
            _build_rich_5vault_fixture(vdir)
            srv, th, base = _start_server(vdir)
            try:
                st = _get_json(base, "/api/status")
                m1 = next(p for p in st["portfolios"] if p["arm"] == "M1M2SteroidsHiVol" and p["tier"] == "Micro64")
                self.assertEqual((m1["op_wallet_e8"], m1["upnl_e8"], m1["vault_locked_e8"], m1["e_total_mtm_e8"]),
                                 (8_000_000_000, -200_000_000, 1_200_000_000, 9_000_000_000))
                self.assertAlmostEqual(m1["e_total_mtm_usd"], 90.0, places=6)
                self.assertNotAlmostEqual(m1["e_total_mtm_usd"], 102.0, places=2)
                self.assertAlmostEqual(m1["upnl_pct_cap"], (m1["upnl_e8"] / m1["w_op_e8"]) * 100.0, places=6)
                self.assertAlmostEqual(m1["upnl_pct_cap"], -2.5, places=6)

                sol = next(p for p in st["open_positions"] if p["arm"] == "M3M2Steroids12" and p["symbol"] == "SOLUSDT")
                self.assertAlmostEqual(sol["upnl_pct_price"], round((300_000_000 / 15_000_000_000) * 100.0, 4), places=6)
                self.assertAlmostEqual(sol["upnl_roi_5x_pct"], round((300_000_000 / 3_000_000_000) * 100.0, 3), places=6)

                goal_arms = {a["arm"]: a for a in st["goal_64_to_95"]["arms"]}
                g_m3, g_m1 = goal_arms["M3M2Steroids12"], goal_arms["M1M2SteroidsHiVol"]
                self.assertTrue(g_m3["hit_95"])
                self.assertEqual(g_m3["first_hit_95_utc"], datetime.fromtimestamp(TS_2 / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"))
                self.assertEqual(g_m3["remaining_usd"], 0.0)
                self.assertFalse(g_m1["hit_95"])
                self.assertIsNone(g_m1["first_hit_95_utc"])
                self.assertEqual(g_m1["remaining_usd"], 5.0)

                by_tid = {x["trade_id"]: x for x in _get_json(base, "/api/vault/M3_M2Steroids12/trades?tier=Micro64")["items"]}
                self.assertTrue(by_tid[301]["is_stub_fill"])
                self.assertEqual((by_tid[302]["markout_1s_bps"], by_tid[302]["markout_5s_bps"], by_tid[302]["markout_15s_bps"], by_tid[302]["markout_60s_bps"]), (2.5, 4.1, 6.8, 9.3))
            finally:
                _stop_server(srv, th)

    def test_5_release_binary_24sym_e2e_to_live_web_observatory(self) -> None:
        bin_path = _find_release_binary()
        payload = "\n".join(json.dumps(ev, separators=(",", ":")) for ev in _build_synthetic_24sym_stream()) + "\n"
        with tempfile.TemporaryDirectory(prefix="va3_web_e2e_") as tmp:
            tdir = Path(tmp)
            vdir = tdir / "vault_168h"
            proc = subprocess.run(
                [str(bin_path), "paper-live-ablation", "--input", "-", "--rtt-ms", "4.0", "--pulse-secs", "1",
                 "--tiers", "64,200,500,1000,2000", "--vault-dir", str(vdir), "--out-jsonl", str(tdir / "events.jsonl"),
                 "--summary-json", str(tdir / "summary.json"), "--trades-jsonl", str(tdir / "trades.jsonl")],
                input=payload, cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60, check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertEqual(json.loads((vdir / "summary_all.json").read_text(encoding="utf-8"))["global_max_abs_drift_e8"], 0)

            srv, th, base = _start_server(vdir)
            try:
                code, _, html = _http_get(base, "/")
                self.assertEqual(code, 200)
                self.assertIn("VORTEX-ALFA-3 V1.3", html)
                st = _get_json(base, "/api/status")
                self.assertEqual((len(st["portfolios"]), len(st["vaults_health"]), st["global_max_abs_drift_e8"]), (25, 5, 0))
                aud = _get_json(base, "/api/audit")
                self.assertEqual((len(aud["vaults_health"]), aud["global_max_abs_drift_e8"]), (5, 0))
                tr = _get_json(base, "/api/vault/M3_M2Steroids12/trades?tier=Micro64")
                self.assertEqual((tr["arm"], tr["tier"]), ("M3M2Steroids12", "Micro64"))
                kl = _get_json(base, "/api/klines?symbol=SOLUSDT&interval=1m&arm=M3_M2Steroids12&tier=Micro64")
                self.assertEqual((kl["source"], kl["symbol"]), ("vault_offline_fallback", "SOLUSDT"))
            finally:
                _stop_server(srv, th)


if __name__ == "__main__":
    unittest.main(verbosity=2)
