#!/usr/bin/env python3
"""O(1) memory bounds, disk-stream parity, and AST/CDN/encoding hygiene tests for V4.3 CLEAN-2."""
from __future__ import annotations

import ast
import asyncio
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import tracemalloc
import unittest

sys.dont_write_bytecode = True
REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import live_feeder_bybit as feeder  # noqa: E402
import vortex_alfa4_telegram as tg  # noqa: E402
from web_observatory import E8, V4_ARMS, V4_DEFAULT_TIERS  # noqa: E402
from web_observatory._test_v43_fixtures import BASE_TS_NS, _build_v43_vault, _make_trade, _write_jsonl  # noqa: E402
from web_observatory.klines_cache import KlinesCache  # noqa: E402
from web_observatory.vault_io import _read_json_cached  # noqa: E402
from web_observatory.vault_store import VaultObservatoryStore  # noqa: E402


def _ref_sort_trades(rows: list[dict], sort_by: str, sort_dir: str, offset: int, limit: int) -> list[int]:
    reverse = sort_dir == "desc"
    def val(r: dict):
        if sort_by == "net":
            return int(r["net_e8"])
        if sort_by == "symbol":
            return str(r["symbol"])
        return r.get("queue_wait_ms")
    non_none = [r for r in rows if val(r) is not None]
    is_none = [r for r in rows if val(r) is None]
    non_none.sort(key=lambda r: (val(r), int(r["close_ts_ns"]), int(r["trade_id"])), reverse=reverse)
    is_none.sort(key=lambda r: (int(r["close_ts_ns"]), int(r["trade_id"])), reverse=reverse)
    return [int(r["trade_id"]) for r in (non_none + is_none)[offset : offset + limit]]


class TestClean2O1Hygiene(unittest.TestCase):
    def test_telegram_o1_state_bounds_over_6000_keys_and_restart_dedup(self) -> None:
        st = tg.NotifierState()
        n_crit = 6600
        for i in range(n_crit):
            st.mark_key(f"crit_key_{i}")
        for i in range(720):
            st.note_prune_emg(f"prune_{i}", 1_000_000_000 + i * 1_000)
        canon_files = [
            f"{vdir}/{fn}"
            for _, vdir, *_ in tg.V4_ARMS
            for fn in ("events.jsonl", "trades.jsonl", "regime_1m.jsonl")
        ]
        for idx, ck in enumerate(canon_files):
            st.set_file_offset(ck, 1000 + idx)
            st.set_file_inode(ck, 2000 + idx)
        for i in range(320):
            st.set_file_offset(f"extra_vault_{i}/events.jsonl", 5000 + i)
            st.set_file_inode(f"extra_vault_{i}/events.jsonl", 9000 + i)

        with tempfile.TemporaryDirectory(prefix="va43_tg_o1_") as tmp:
            sp = Path(tmp) / "tg_state.json"
            st.save_atomic(sp)
            self.assertLess(sp.stat().st_size, 512 * 1024)
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["tg_state.json"])

            loaded = tg.NotifierState.load(sp)
            self.assertEqual(len(loaded.seen_critical_keys), tg.MAX_SEEN_CRITICAL_KEYS)
            self.assertEqual(tg.MAX_SEEN_CRITICAL_KEYS, 4096)
            self.assertLessEqual(len(loaded.recent_prune_emg_ts), tg.MAX_RECENT_PRUNE_EMG)
            self.assertLessEqual(len(loaded.file_offsets), tg.MAX_TRACKED_FILES)
            self.assertLessEqual(len(loaded.file_inodes), tg.MAX_TRACKED_FILES)

            for idx, ck in enumerate(canon_files):
                self.assertEqual(loaded.file_offsets.get(ck), 1000 + idx)
                self.assertEqual(loaded.file_inodes.get(ck), 2000 + idx)

            evict_cut = n_crit - tg.MAX_SEEN_CRITICAL_KEYS
            for i in range(evict_cut):
                self.assertFalse(loaded.has_key(f"crit_key_{i}"), msg=f"key {i} should be evicted FIFO")
            for i in range(evict_cut, n_crit):
                self.assertTrue(loaded.has_key(f"crit_key_{i}"), msg=f"key {i} should survive dedup")

    def test_feeder_o1_book_ticker_bounds_and_continuous_max_secs_zero(self) -> None:
        self.assertEqual(len(feeder.V43_SYMBOLS), 24)
        books = {s: feeder.OrderBookState() for s in feeder.V43_SYMBOLS}
        tickers = {s: feeder.TickerState() for s in feeder.V43_SYMBOLS}
        health = feeder.FeederHealth()
        out = feeder.NdjsonStdout(asyncio.Event())
        out._buf = io.BytesIO()
        sym_set = frozenset(feeder.V43_SYMBOLS)

        for i in range(1000):
            psym = f"PHANTOM{i}USDT"
            feeder.handle_bybit_orderbook(
                {"type": "snapshot", "ts": 1_700_000_000_000, "data": {"s": psym, "u": 1, "seq": 1, "b": [["10.0", "1.0"]], "a": [["10.1", "1.0"]]}},
                1_700_000_000_000_000_000, books, out, health, symbol_set=sym_set,
            )
            feeder.handle_bybit_ticker(
                {"ts": 1_700_000_000_000, "data": {"symbol": psym, "markPrice": "10.05", "indexPrice": "10.04", "fundingRate": "0.0001", "nextFundingTime": "1700028800000"}},
                1_700_000_000_000_000_000, tickers, out, health, symbol_set=sym_set,
            )

        bids_200 = [[f"{100.0 - 0.01 * k:.2f}", "10.0"] for k in range(200)]
        asks_200 = [[f"{100.05 + 0.01 * k:.2f}", "10.0"] for k in range(200)]
        feeder.handle_bybit_orderbook(
            {"type": "snapshot", "ts": 1_700_000_001_000, "data": {"s": "SOLUSDT", "u": 1, "seq": 1, "b": bids_200, "a": asks_200}},
            1_700_000_001_000_000_000, books, out, health, symbol_set=sym_set,
        )
        feeder.handle_bybit_ticker(
            {"ts": 1_700_000_001_000, "data": {"symbol": "SOLUSDT", "markPrice": "100.02", "indexPrice": "100.01", "fundingRate": "0.0001", "nextFundingTime": "1700028800000"}},
            1_700_000_001_000_000_000, tickers, out, health, symbol_set=sym_set,
        )

        self.assertEqual(len(books), 24)
        self.assertEqual(len(tickers), 24)
        self.assertGreater(len(books["SOLUSDT"].bids), 0)
        self.assertLessEqual(len(books["SOLUSDT"].bids), feeder.ORDERBOOK_MAX_LEVELS)
        self.assertLessEqual(len(books["SOLUSDT"].asks), feeder.ORDERBOOK_MAX_LEVELS)
        self.assertEqual(feeder.parse_args(["--max-secs", "0"]).max_secs, 0.0)

    def test_ast_hygiene_zero_bare_except_cdns_unused_imports_and_400l_cap(self) -> None:
        obs_files = sorted((REPO_ROOT / "scripts" / "web_observatory").glob("*.py"))
        prod_files = [
            REPO_ROOT / "scripts" / "live_feeder_bybit.py",
            REPO_ROOT / "scripts" / "vortex_alfa4_telegram.py",
            REPO_ROOT / "scripts" / "vortex_paper_ablation_web.py",
        ] + [p for p in obs_files if not p.name.startswith(("test_", "_test_"))]
        all_files = prod_files + [p for p in obs_files if p.name.startswith(("test_", "_test_"))]
        prod_set = set(prod_files)

        cdn_toks = ("c" + "dn", "un" + "pkg", "js" + "delivr", "cloud" + "flare", "google" + "apis", "g" + "static", "font" + "awesome", "boot" + "strap")
        rx_cdn_url = re.compile(r"(?:https?:)?//[^\s\"'<>]*(?:" + "|".join(cdn_toks) + r")", re.I)
        rx_cdn_tok = re.compile(r"|".join(cdn_toks), re.I)
        pytest_tok = "PYTEST_" + "CURRENT_TEST"

        for p in all_files:
            raw = p.read_bytes()
            rel = p.relative_to(REPO_ROOT).as_posix()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), msg=f"UTF-8 BOM in {rel}")
            self.assertNotIn(b"\r\n", raw, msg=f"CRLF in {rel}")
            txt = raw.decode("utf-8")
            if p.parent.name == "web_observatory" or p.name == "vortex_paper_ablation_web.py":
                n_lines = len(txt.splitlines())
                self.assertLessEqual(n_lines, 400, msg=f"{rel} has {n_lines} > 400 lines")
            self.assertIsNone(rx_cdn_url.search(txt), msg=f"external CDN URL in {rel}")

            tree = ast.parse(txt, filename=rel)
            doc_nodes = set()
            for n in ast.walk(tree):
                if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body:
                    first = n.body[0]
                    if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                        doc_nodes.add(first.value)
                if isinstance(n, ast.ExceptHandler):
                    self.assertIsNotNone(n.type, msg=f"bare except in {rel}:{n.lineno}")
                    self.assertFalse(len(n.body) == 1 and isinstance(n.body[0], ast.Pass), msg=f"silent pass except in {rel}:{n.lineno}")

            if p in prod_set:
                self.assertNotIn(pytest_tok, txt, msg=f"{pytest_tok} in production file {rel}")
                imported: dict[str, int] = {}
                used: set[str] = set()
                all_exports: set[str] = set()
                for n in tree.body:
                    if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__all__" for t in n.targets):
                        if isinstance(n.value, (ast.List, ast.Tuple)):
                            all_exports.update(el.value for el in n.value.elts if isinstance(el, ast.Constant) and isinstance(el.value, str))
                for n in ast.walk(tree):
                    if isinstance(n, ast.Import):
                        for al in n.names:
                            imported[al.asname or al.name.split(".")[0]] = n.lineno
                    elif isinstance(n, ast.ImportFrom) and n.module != "__future__":
                        for al in n.names:
                            if al.name != "*":
                                imported[al.asname or al.name] = n.lineno
                    elif isinstance(n, ast.Name):
                        used.add(n.id)
                    elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n not in doc_nodes:
                        self.assertIsNone(rx_cdn_tok.search(n.value), msg=f"CDN token in {rel}:{n.lineno}")
                unused = [f"{nm}@{ln}" for nm, ln in imported.items() if nm not in used and nm not in all_exports]
                self.assertEqual(unused, [], msg=f"unused imports in {rel}: {unused}")

    def test_web_observatory_o1_caches_disk_stream_parity_and_tracemalloc(self) -> None:
        syms4 = ("SOLUSDT", "DOGEUSDT", "AVAXUSDT", "ETHUSDT")
        reasons = ("TakeProfitSv", "StopLoss", "CycleFlush")
        raw_trades: list[dict] = []
        for i in range(5000):
            tr = _make_trade(
                "M3CycleV2", "Tier100", i + 1, syms4[i % 4], "Long" if i % 2 == 0 else "Short",
                20 + (i // 5) * 3, qwait_ms=10 + ((i * 37) % 900),
            )
            tr["exit_reason"] = reasons[i % 3]
            tr["net_e8"] = ((i % 19) - 9) * 10_000_000
            tr["net_bps"] = float((i % 19) - 9)
            if i % 7 == 0:
                tr["queue_wait_ms"] = None
            raw_trades.append(tr)

        with tempfile.TemporaryDirectory(prefix="va43_o1_web_") as tmp:
            vdir = Path(tmp)
            _build_v43_vault(vdir, trades_per_arm=2, mkt_pulses=1)
            m3_dir = vdir / "M3_CycleV2"
            _write_jsonl(m3_dir / "trades.jsonl", raw_trades)

            evs: list[dict] = []
            for i in range(800):
                evs.append({"event_type": "post_tp_first_hit_60s", "ts_ns": BASE_TS_NS + i, "arm": "M3CycleV2", "tier": "Tier100", "trade_id": i + 1, "symbol": "SOLUSDT", "side": "Long", "first_hit_10_20": "Plus20", "run_10_20_hit": "plus_b", "first_hit_ms": 1000})
            for i in range(400):
                evs.append({"event_type": "flight_blackbox_60s", "ts_ns": BASE_TS_NS + 2000 + i, "arm": "M3CycleV2", "tier": "Tier100", "trade_id": i + 1, "symbol": "SOLUSDT", "side": "Long", "trigger": "fast_dd_500bp"})
            for i in range(650):
                evs.append({"event_type": "prune_action", "ts_ns": BASE_TS_NS + 5000 + i, "arm": "M3CycleV2", "tier": V4_DEFAULT_TIERS[i % 4], "symbol": f"SYM{i:03d}USDT", "side": "Long" if i % 2 == 0 else "Short", "rule": "AntiStub"})
            for i in range(650):
                evs.append({"event_type": "vault_sweep", "ts_ns": BASE_TS_NS + 9000 + i, "arm": "M3CycleV2", "tier": "Tier100", "amount_e8": E8})
            _write_jsonl(m3_dir / "events.jsonl", evs)

            mkt_syms = ["BTCUSDT", "SOLUSDT", "LTCUSDT", "EDENUSDT"] + [f"EXTRA{k:03d}USDT" for k in range(206)]
            _write_jsonl(vdir / "market_1m.jsonl", [
                {
                    "ts_ns": BASE_TS_NS + (p + 1) * 60_000_000_000, "pulse_seq": p + 1, "btc_u_bps": 0.5,
                    "symbols": [{"symbol": s, "mid_e8": 100 * E8 + p, "open_mid_e8": 100 * E8, "high_mid_e8": 100 * E8 + p, "low_mid_e8": 100 * E8, "close_mid_e8": 100 * E8 + p, "ticks_1m": 5} for s in mkt_syms],
                }
                for p in range(400)
            ])

            tracemalloc.start()
            try:
                store = VaultObservatoryStore(vault_dir=vdir)
                _ = store.get_audit_payload()
                _ = store.build_audit_text()
                kcache = KlinesCache(store=store, offline=True, max_entries=6)
                for arm, *_ in V4_ARMS[:8]:
                    _ = kcache.get_klines("SOLUSDT", "5m", arm, "Tier100")
                for j in range(80):
                    _read_json_cached(store._jcache, f"extra_json_{j}", m3_dir / "summary.json")

                c = store._arms["M3CycleV2"]
                self.assertEqual(c.trades_total, 5000)
                self.assertLessEqual(len(store._market_bars_by_sym), 128)
                self.assertEqual(len(store._market_bars_by_sym), 128)
                self.assertLessEqual(len(store._jcache), 64)
                self.assertEqual(len(store._jcache), 64)
                self.assertLessEqual(len(c.trades), 2000)
                self.assertEqual(len(c.trades), 2000)
                self.assertLessEqual(len(c.events), 1000)
                self.assertEqual(len(c.events), 1000)
                self.assertLessEqual(len(c.prune_by_pos), 512)
                self.assertEqual(len(c.prune_by_pos), 512)
                self.assertLessEqual(len(kcache._cache), kcache.max_entries)
                self.assertEqual(len(kcache._cache), 6)

                for sby, sdir in (("net", "desc"), ("net", "asc"), ("symbol", "asc"), ("queue_wait_ms", "desc"), ("queue_wait_ms", "asc")):
                    for off, lim in ((17, 35), (4270, 40)):
                        got = store.get_arm_trades("M3CycleV2", "Tier100", limit=lim, offset=off, sort_by=sby, sort_dir=sdir)
                        self.assertEqual([int(it["trade_id"]) for it in got["items"]], _ref_sort_trades(raw_trades, sby, sdir, off, lim), msg=f"parity mismatch {sby}/{sdir} off={off}")
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            peak_mib = peak / (1024.0 * 1024.0)
            print(f"[TRACEMALLOC O1] peak={peak_mib:.3f} MiB (< 25 MiB)")
            self.assertLess(peak, 25 * 1024 * 1024)


if __name__ == "__main__":
    unittest.main(verbosity=2)
