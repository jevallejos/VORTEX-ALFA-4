#!/usr/bin/env python3
"""Adversarial QA & contract verification suite for V1.3 Prompt 4 (Integration & Deploy).

Pure Python 3 standard library (`unittest` + `unittest.mock`).
Zero network calls. Enforces `sys.dont_write_bytecode = True`.
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
DEPLOY_DIR = REPO_ROOT / "deploy" / "v13"

for _p in (str(SCRIPTS_DIR), str(TOOLS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import live_feeder_bybit as feeder  # noqa: E402
import record_raw_tape as rec  # noqa: E402
import vortex_paper_ablation_telegram as tg  # noqa: E402

E8 = 100_000_000
BASE_T0_MS = 1_765_000_000_000


class CapturingStdout:
    """In-memory replacement for NdjsonStdout (zero real stdout/network I/O)."""

    def __init__(self) -> None:
        self.broken_pipe = False
        self.events: list[dict] = []
        self.lines: list[str] = []

    def emit(self, obj: dict, flush: bool = True) -> bool:
        self.events.append(obj)
        self.lines.append(json.dumps(obj, separators=(",", ":"), ensure_ascii=True))
        return True

    def flush(self) -> None:
        return None


def _parse_rust_str_array(source_text: str, const_name: str) -> list[str]:
    pattern = rf"pub const {re.escape(const_name)}:\s*\[&str;\s*\d+\]\s*=\s*\[(.*?)\];"
    m = re.search(pattern, source_text, flags=re.DOTALL)
    if not m:
        raise AssertionError(f"Could not locate Rust const {const_name} in universes.rs")
    return re.findall(r'"([^"]+)"', m.group(1))


def _find_release_binary() -> Path:
    for name in ("vortex-alfa.exe", "vortex-alfa"):
        candidate = REPO_ROOT / "target" / "release" / name
        if candidate.is_file():
            return candidate
    raise AssertionError("Release binary target/release/vortex-alfa(.exe) not found")


def _find_bash_executable() -> str | None:
    git_bash = Path("C:/Program Files/Git/bin/bash.exe")
    if git_bash.is_file():
        return str(git_bash)
    found = shutil.which("bash")
    if found:
        # Guard against Windows System32 WSL stub when no distro is installed.
        probe = subprocess.run(
            [found, "-c", "echo ok"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if probe.returncode == 0 and probe.stdout.strip() == "ok":
            return found
    return None


def _run_python_help(script_path: Path) -> str:
    proc = subprocess.run(
        [sys.executable, "-B", str(script_path), "--help"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"--help failed for {script_path}: {proc.stderr}")
    return proc.stdout + "\n" + proc.stderr


def _mk_vault_trade(
    tid: int,
    arm: str,
    tier: str,
    sym: str,
    side: str,
    epx: int,
    xpx: int,
    net: int,
    bps: float,
    reason: str,
    wal: int,
    ts_ns: int = 1_765_000_000_000_000_000,
) -> str:
    return json.dumps(
        {
            "run_id": "v13_qa_run_4",
            "trade_id": tid,
            "arm": arm,
            "tier": tier,
            "symbol": sym,
            "side": side,
            "qty_e8": 100_000_000,
            "entry_px_e8": epx,
            "exit_px_e8": xpx,
            "close_ts_ns": ts_ns,
            "hold_ns": 31_400_000_000,
            "gross_e8": net + 900_000,
            "fee_in_e8": 500_000,
            "fee_out_e8": 400_000,
            "funding_e8": 0,
            "net_e8": net,
            "net_bps": bps,
            "exit_reason": reason,
            "wallet_after_e8": wal,
            "drift_e8": 0,
            "sinking_fund_after_e8": 3_250_000_000,
            "mae_bps": 640.0,
            "min_dist_liq_pct": 7.2,
        }
    )


class TestFeeder24SymbolParityAndWsSafeguards(unittest.TestCase):
    """Test 1: Feeder 24-symbol parity, chunked Bybit WS subs, Binance 1000PEPE, and recorder."""

    def test_v13_and_v12_universe_exact_parity_with_rust_and_json(self) -> None:
        universes_rs = (REPO_ROOT / "src" / "domain" / "arms" / "universes.rs").read_text(
            encoding="utf-8"
        )
        m_oracle = re.search(r'pub const ORACLE_SYMBOL:\s*&str\s*=\s*"([^"]+)";', universes_rs)
        self.assertIsNotNone(m_oracle)
        assert m_oracle is not None
        self.assertEqual(m_oracle.group(1), "BTCUSDT")

        rust_std12 = _parse_rust_str_array(universes_rs, "STANDARD_12")
        rust_hivol12 = _parse_rust_str_array(universes_rs, "HIVOL_12")
        rust_extra6 = _parse_rust_str_array(universes_rs, "EXTRA_6")
        rust_u18 = _parse_rust_str_array(universes_rs, "UNIVERSE_18")

        self.assertEqual(len(rust_std12), 12)
        self.assertEqual(len(rust_hivol12), 12)
        self.assertEqual(len(rust_extra6), 6)
        self.assertEqual(len(rust_u18), 18)
        for grp in (rust_std12, rust_hivol12, rust_extra6, rust_u18):
            self.assertNotIn("BTCUSDT", grp)
            self.assertEqual(len(grp), len(set(grp)))

        expected_tradeable = sorted(set(rust_std12) | set(rust_hivol12) | set(rust_extra6))
        self.assertEqual(len(expected_tradeable), 23)
        expected_24 = ["BTCUSDT"] + expected_tradeable

        ex_ante = json.loads(
            (REPO_ROOT / "DOCS" / "v13_extra6_universe_ex_ante.json").read_text(encoding="utf-8")
        )
        union_meta = ex_ante["union_all_universes"]
        self.assertEqual(union_meta["oracle_symbol"], "BTCUSDT")
        self.assertEqual(union_meta["tradeable_count"], 23)
        self.assertEqual(union_meta["total_count"], 24)
        self.assertEqual(union_meta["tradeable_symbols"], expected_tradeable)
        self.assertEqual(union_meta["all_feeder_symbols"], expected_24)

        self.assertEqual(list(feeder.V13_OPERABLE_SYMBOLS), expected_tradeable)
        self.assertEqual(list(feeder.V13_SYMBOLS), expected_24)
        self.assertEqual(list(feeder.ALL_SYMBOLS), expected_24)
        self.assertEqual(len(feeder.V13_SYMBOLS), 24)
        self.assertEqual(len(set(feeder.V13_SYMBOLS)), 24)

        self.assertEqual(list(feeder.STANDARD_12_SYMBOLS), rust_std12)
        self.assertEqual(list(feeder.V12_SYMBOLS), ["BTCUSDT"] + rust_std12)
        self.assertEqual(len(feeder.V12_SYMBOLS), 13)
        self.assertEqual(len(set(feeder.V12_SYMBOLS)), 13)

    def test_resolve_symbols_presets_dedup_oracle_and_errors(self) -> None:
        self.assertEqual(feeder.resolve_symbols("v13"), feeder.V13_SYMBOLS)
        self.assertEqual(len(feeder.resolve_symbols("v13")), 24)
        self.assertEqual(feeder.resolve_symbols("v12"), feeder.V12_SYMBOLS)
        self.assertEqual(len(feeder.resolve_symbols("v12")), 13)
        self.assertEqual(feeder.resolve_symbols("v13", ""), feeder.V13_SYMBOLS)
        self.assertEqual(feeder.resolve_symbols("v12", "   "), feeder.V12_SYMBOLS)

        resolved_custom = feeder.resolve_symbols("v13", "solusdt, ETHUSDT, solusdt")
        self.assertEqual(resolved_custom, ("BTCUSDT", "SOLUSDT", "ETHUSDT"))

        resolved_with_btc = feeder.resolve_symbols("v13", "ethusdt, btcusdt, ETHUSDT")
        self.assertEqual(resolved_with_btc, ("ETHUSDT", "BTCUSDT"))

        for bad_universe in ("", "v14", "all"):
            with self.assertRaises(ValueError):
                feeder.resolve_symbols(bad_universe)

        for bad_csv in ("SOLUSDT,,ETHUSDT", "SOLUSDT, ", "SOL-USDT", "1000PEPE$USDT", ","):
            with self.assertRaises(ValueError):
                feeder.resolve_symbols("v13", bad_csv)

    def test_bybit_subscribe_frames_chunking_v13_and_v12(self) -> None:
        frames = feeder.build_bybit_subscribe_frames(feeder.V13_SYMBOLS)
        self.assertEqual(len(frames), 8)
        self.assertEqual([len(f["args"]) for f in frames], [10, 10, 10, 10, 10, 10, 10, 2])

        all_topics: list[str] = []
        for frame in frames:
            self.assertEqual(frame["op"], "subscribe")
            args = frame["args"]
            self.assertIsInstance(args, list)
            self.assertLessEqual(len(args), 10)
            all_topics.extend(args)

        self.assertEqual(len(all_topics), 72)
        self.assertEqual(len(set(all_topics)), 72)
        expected_topics = {
            f"{prefix}.{sym}"
            for sym in feeder.V13_SYMBOLS
            for prefix in ("orderbook.50", "publicTrade", "tickers")
        }
        self.assertEqual(set(all_topics), expected_topics)

        frames_v12 = feeder.build_bybit_subscribe_frames(feeder.V12_SYMBOLS)
        self.assertEqual(len(frames_v12), 4)
        self.assertEqual([len(f["args"]) for f in frames_v12], [10, 10, 10, 9])

        with self.assertRaises(ValueError):
            feeder.build_bybit_subscribe_frames(feeder.V13_SYMBOLS, chunk_size=0)

    def test_mock_run_bybit_feed_8_chunks_delay_and_reconnect_rollover(self) -> None:
        t0_ms = BASE_T0_MS
        t1_ms = t0_ms + 4 * 3600 * 1000
        stop_event = asyncio.Event()
        out = CapturingStdout()
        health = feeder.FeederHealth()

        frame1 = json.dumps(
            {
                "topic": "tickers.1000PEPEUSDT",
                "ts": 1_000,
                "data": {
                    "symbol": "1000PEPEUSDT",
                    "fundingRate": "0.00025",
                    "nextFundingTime": str(t0_ms),
                    "markPrice": "0.00360",
                },
            }
        )
        frame2 = json.dumps(
            {
                "topic": "tickers.1000PEPEUSDT",
                "ts": 2_000,
                "data": {
                    "symbol": "1000PEPEUSDT",
                    "fundingRate": "-0.00015",
                    "nextFundingTime": str(t1_ms),
                    "markPrice": "0.00365",
                },
            }
        )
        frame3 = json.dumps(
            {
                "topic": "tickers.1000PEPEUSDT",
                "ts": 2_100,
                "data": {
                    "symbol": "1000PEPEUSDT",
                    "fundingRate": "-0.00015",
                    "nextFundingTime": str(t1_ms),
                    "markPrice": "0.00365",
                },
            }
        )

        sent_by_conn: list[list[dict]] = []
        delay_calls: list[float] = []

        class FakeWebSocket:
            conn_idx = 0

            def __init__(self, *_args: object, **_kwargs: object) -> None:
                FakeWebSocket.conn_idx += 1
                self.my_idx = FakeWebSocket.conn_idx
                self.step = 0
                self.subs: list[dict] = []
                sent_by_conn.append(self.subs)

            async def connect(self) -> None:
                return None

            async def send_text(self, text: str) -> None:
                payload = json.loads(text)
                if payload.get("op") == "subscribe":
                    self.subs.append(payload)

            async def recv_message(self, timeout: float = 60.0) -> str | None:
                self.step += 1
                if self.my_idx == 1:
                    if self.step == 1:
                        return frame1
                    raise ConnectionError("simulated ws drop across funding boundary")
                if self.step == 1:
                    return frame2
                if self.step == 2:
                    stop_event.set()
                    return frame3
                return None

            async def close(self) -> None:
                return None

        async def fake_wait_stop_or_backoff(ev: asyncio.Event, delay_s: float) -> bool:
            delay_calls.append(delay_s)
            return ev.is_set()

        ssl_ctx = feeder.ssl.create_default_context()
        with (
            patch.object(feeder, "StdlibWebSocket", FakeWebSocket),
            patch.object(feeder, "wait_stop_or_backoff", side_effect=fake_wait_stop_or_backoff),
        ):
            asyncio.run(
                feeder.run_bybit_feed(
                    ssl_ctx,
                    stop_event,
                    out,
                    health,
                    False,
                    symbols=feeder.V13_SYMBOLS,
                )
            )

        self.assertEqual(health.reconnect_bybit, 1)
        self.assertEqual(len(sent_by_conn), 2)
        for conn_subs in sent_by_conn:
            self.assertEqual(len(conn_subs), 8)
            self.assertEqual([len(f["args"]) for f in conn_subs], [10, 10, 10, 10, 10, 10, 10, 2])
            topics = [t for f in conn_subs for t in f["args"]]
            self.assertEqual(len(set(topics)), 72)

        sub_delays = [d for d in delay_calls if abs(d - feeder.BYBIT_SUBSCRIBE_DELAY_S) < 1e-12]
        self.assertEqual(len(sub_delays), 14)

        settlements = [e for e in out.events if e["type"] == "FundingTick" and e["is_settlement"]]
        self.assertEqual(len(settlements), 1)
        self.assertEqual(settlements[0]["symbol"], "1000PEPEUSDT")
        self.assertAlmostEqual(settlements[0]["funding_rate"], 0.00025, places=12)
        self.assertEqual(settlements[0]["next_funding_ns"], t0_ms * 1_000_000)

        post_roll = [
            e
            for e in out.events
            if e["type"] == "FundingTick"
            and not e["is_settlement"]
            and e["next_funding_ns"] == t1_ms * 1_000_000
        ]
        self.assertEqual(len(post_roll), 1)
        self.assertAlmostEqual(post_roll[0]["funding_rate"], -0.00015, places=12)

    def test_binance_stream_urls_and_1000pepeusdt_ingestion(self) -> None:
        bbo_url, trade_url = feeder.build_binance_stream_urls(feeder.V13_SYMBOLS)
        bbo_streams = bbo_url.split("streams=", 1)[1].split("/")
        trade_streams = trade_url.split("streams=", 1)[1].split("/")

        self.assertEqual(len(bbo_streams), 24)
        self.assertEqual(len(trade_streams), 24)
        self.assertLessEqual(len(bbo_streams), feeder.BINANCE_MAX_STREAMS_PER_CONN)
        self.assertLessEqual(len(trade_streams), feeder.BINANCE_MAX_STREAMS_PER_CONN)
        self.assertIn("1000pepeusdt@bookTicker", bbo_streams)
        self.assertIn("1000pepeusdt@aggTrade", trade_streams)
        for sym in feeder.V13_SYMBOLS:
            self.assertIn(f"{sym.lower()}@bookTicker", bbo_streams)
            self.assertIn(f"{sym.lower()}@aggTrade", trade_streams)

        with self.assertRaises(ValueError):
            feeder.build_binance_stream_urls(())
        with self.assertRaises(ValueError):
            feeder.build_binance_stream_urls([f"SYM{i}USDT" for i in range(201)])

        v13_set = frozenset(feeder.V13_SYMBOLS)
        out = CapturingStdout()
        health = feeder.FeederHealth()

        for raw_sym, ts_ms in (("1000pepeusdt", 1_765_000_001_000), ("1000PEPEUSDT", 1_765_000_002_000)):
            feeder.handle_binance_bbo(
                {
                    "stream": "1000pepeusdt@bookTicker",
                    "data": {
                        "s": raw_sym,
                        "b": "0.0035980",
                        "B": "50000",
                        "a": "0.0035990",
                        "A": "45000",
                        "T": ts_ms,
                    },
                },
                ts_ms * 1_000_000 + 500_000,
                out,
                health,
                symbol_set=v13_set,
            )
            feeder.handle_binance_trade(
                {
                    "stream": "1000pepeusdt@aggTrade",
                    "data": {
                        "s": raw_sym,
                        "p": "0.0035985",
                        "q": "12500",
                        "m": False,
                        "T": ts_ms + 10,
                    },
                },
                (ts_ms + 10) * 1_000_000 + 500_000,
                out,
                health,
                symbol_set=v13_set,
            )

        self.assertEqual(health.binance_bbo, 2)
        self.assertEqual(health.binance_trade, 2)
        bbo_evs = [e for e in out.events if e["type"] == "OracleBbo"]
        trd_evs = [e for e in out.events if e["type"] == "OracleTrade"]
        self.assertEqual(len(bbo_evs), 2)
        self.assertEqual(len(trd_evs), 2)
        for ev in bbo_evs + trd_evs:
            self.assertEqual(ev["symbol"], "1000PEPEUSDT")
        self.assertEqual(bbo_evs[0]["bid_e8"], 359_800)
        self.assertEqual(bbo_evs[0]["ask_e8"], 359_900)
        self.assertEqual(trd_evs[0]["side"], "Long")
        self.assertEqual(trd_evs[0]["price_e8"], 359_850)

    def test_record_raw_tape_forwards_universe_and_symbols_and_verifies(self) -> None:
        fake_feeder_src = """\
#!/usr/bin/env python3
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True

def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--max-secs", type=float, default=0.0)
    p.add_argument("--universe", default="v13")
    p.add_argument("--symbols", default="")
    p.add_argument("--marker", required=True)
    args = p.parse_args()
    Path(args.marker).write_text(
        json.dumps({"max_secs": args.max_secs, "universe": args.universe, "symbols": args.symbols}),
        encoding="utf-8",
    )
    events = [
        {"type": "Spec", "recv_ns": 1, "exch_ns": 1, "symbol": "BTCUSDT"},
        {"type": "Spec", "recv_ns": 2, "exch_ns": 2, "symbol": "SOLUSDT"},
        {"type": "BookL2", "recv_ns": 10, "exch_ns": 10, "symbol": "SOLUSDT", "bids": [[100, 1]], "asks": [[101, 1]]},
        {"type": "OracleBbo", "recv_ns": 11, "exch_ns": 11, "symbol": "BTCUSDT", "bid_e8": 900, "ask_e8": 901, "bid_qty_e8": 1, "ask_qty_e8": 1},
    ]
    out = sys.stdout.buffer
    for ev in events:
        out.write((json.dumps(ev, separators=(",", ":")) + "\\n").encode("utf-8"))
    out.flush()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
"""
        recorder_script = TOOLS_DIR / "record_raw_tape.py"
        with tempfile.TemporaryDirectory(prefix="va3_p4_rec_") as tmp:
            tdir = Path(tmp)
            feeder_path = tdir / "fake_universe_feeder.py"
            feeder_path.write_text(fake_feeder_src, encoding="utf-8", newline="\n")

            cases = [
                ("v12_case", ["--universe", "v12"], "v12", None),
                ("custom_case", ["--symbols", "BTCUSDT,SOLUSDT"], "custom", "BTCUSDT,SOLUSDT"),
            ]
            for name, u_flags, exp_universe, exp_symbols in cases:
                with self.subTest(case=name):
                    out_tape = tdir / f"{name}.ndjson.gz"
                    marker = tdir / f"{name}_marker.json"
                    proc = subprocess.run(
                        [
                            sys.executable,
                            "-B",
                            str(recorder_script),
                            "--output",
                            str(out_tape),
                            "--min-free-gb",
                            "0.01",
                            "--max-secs",
                            "5.0",
                            "--feeder-script",
                            str(feeder_path),
                            f"--feeder-arg=--marker={marker}",
                            *u_flags,
                        ],
                        cwd=str(REPO_ROOT),
                        capture_output=True,
                        text=True,
                        timeout=30,
                        check=False,
                    )
                    self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                    recorded_args = json.loads(marker.read_text(encoding="utf-8"))
                    if exp_symbols is None:
                        self.assertEqual(recorded_args["universe"], "v12")
                        self.assertEqual(recorded_args["symbols"], "")
                    else:
                        self.assertEqual(recorded_args["symbols"], exp_symbols)

                    meta = json.loads(Path(f"{out_tape}.meta.json").read_text(encoding="utf-8"))
                    self.assertEqual(meta["universe"], exp_universe)
                    if exp_symbols is None:
                        self.assertNotIn("symbols", meta)
                    else:
                        self.assertEqual(meta["symbols"], exp_symbols)
                    self.assertEqual(meta["events_total"], 4)
                    self.assertEqual(meta["malformed_lines"], 0)

                    ver = subprocess.run(
                        [sys.executable, "-B", str(recorder_script), "--verify", str(out_tape)],
                        cwd=str(REPO_ROOT),
                        capture_output=True,
                        text=True,
                        timeout=30,
                        check=False,
                    )
                    self.assertEqual(ver.returncode, 0, msg=ver.stdout + ver.stderr)
                    report = json.loads(ver.stdout)
                    self.assertTrue(report["ok"])
                    self.assertTrue(report["manifest_ok"])


class TestTelegramV13VaultAndCriticalAlerts(unittest.TestCase):
    """Test 2: Synthetic 5-vault / 25-portfolio Telegram filtering, critical alerts, $95 & EOF."""

    @staticmethod
    def _build_snapshots_25(
        micro_overrides: dict[str, tuple[int, int, int, int, int, int]],
    ) -> tuple[list[dict], dict[str, list[dict]]]:
        all_tiers = ("Micro64", "Tier200", "Tier500", "Tier1000", "Control2000")
        snapshots: list[dict] = []
        reg_by_arm: dict[str, list[dict]] = {}
        for canon_arm, _, _ in tg.V13_ARMS:
            reg_tiers: list[dict] = []
            for tier in all_tiers:
                if tier == "Micro64":
                    wal, upnl, vl, net, tr_c, liq_c = micro_overrides[canon_arm]
                else:
                    w0 = tg.tier_w0_e8(tier)
                    wal = w0 + (150_000_000 if canon_arm == "M3M2Steroids12" else 0)
                    upnl = 25_000_000 if canon_arm == "M4M2Steroids18" else 0
                    vl = 300_000_000 if canon_arm in ("M1M2SteroidsHiVol", "M3M2Steroids12") else 0
                    net = (wal + vl) - w0
                    tr_c = 4
                    liq_c = 1 if (canon_arm == "M0Gen2Sv" and tier == "Tier500") else 0
                eq_mtm = wal + vl + upnl
                snapshots.append(
                    {
                        "arm": canon_arm,
                        "tier": tier,
                        "wallet_e8": wal,
                        "equity_mtm_e8": eq_mtm,
                        "unrealized_pnl_e8": upnl,
                        "realized_net_e8": net,
                        "fees_e8": 2_000_000,
                        "funding_e8": 0,
                        "max_abs_drift_e8": 0,
                        "trades_closed": tr_c,
                        "wins": tr_c,
                        "losses": 0,
                        "liquidations_count": liq_c,
                    }
                )
                reg_tiers.append(
                    {
                        "tier": tier,
                        "wallet_e8": wal,
                        "equity_mtm_e8": eq_mtm,
                        "upnl_e8": upnl,
                        "vault_locked_e8": vl,
                    }
                )
            reg_by_arm[canon_arm] = reg_tiers
        return snapshots, reg_by_arm

    def test_v13_vault_critical_alerts_tier_suppression_anti_double_count_95_heartbeat_eof(self) -> None:
        with tempfile.TemporaryDirectory(prefix="va3_p4_tg_") as tmp:
            root = Path(tmp)
            vault_dir = root / "vault_168h"
            state_p = root / "tg_state.json"

            expected_dirs = ["M0_Gen2Sv", "M1_HiVol", "M2_GreenOptSv", "M3_M2Steroids12", "M4_18Coins"]
            self.assertEqual([vdir for _, vdir, _ in tg.V13_ARMS], expected_dirs)
            for vdir in expected_dirs:
                (vault_dir / vdir).mkdir(parents=True, exist_ok=True)
                (vault_dir / vdir / "trades.jsonl").write_text("", encoding="utf-8", newline="\n")
                (vault_dir / vdir / "events.jsonl").write_text("", encoding="utf-8", newline="\n")

            # M0: Liquidation on Tier500 in BOTH events.jsonl & trades.jsonl (deduped, includes wallet_after_e8),
            # plus fallback liquidation on Tier1000 in trades.jsonl only,
            # plus suppressed TakeProfitSv on Tier200 & Tier1000.
            (vault_dir / "M0_Gen2Sv" / "events.jsonl").write_text(
                json.dumps(
                    {
                        "event_type": "liquidation",
                        "ts_ns": 1_765_000_000_000_000_100,
                        "arm": "M0Gen2Sv",
                        "tier": "Tier500",
                        "symbol": "ZETAUSDT",
                        "side": "Short",
                        "qty_e8": 100_000_000,
                        "entry_px_e8": 50_000_000,
                        "mark_px_e8": 60_000_000,
                        "margin_lost_e8": 1_000_000_000,
                        "net_e8": -1_050_000_000,
                        "trade_id": 11,
                    }
                )
                + "\n",
                encoding="utf-8",
                newline="\n",
            )
            (vault_dir / "M0_Gen2Sv" / "trades.jsonl").write_text(
                "\n".join(
                    [
                        _mk_vault_trade(11, "M0Gen2Sv", "Tier500", "ZETAUSDT", "Short", 50_000_000, 60_000_000, -1_050_000_000, -1944.5, "IsolatedLiquidation", 48_950_000_000),
                        _mk_vault_trade(12, "M0Gen2Sv", "Tier200", "ADAUSDT", "Long", 50_000_000, 50_100_000, 100_000, 1.5, "TakeProfitSv", 20_000_100_000),
                        _mk_vault_trade(13, "M0Gen2Sv", "Tier1000", "LINKUSDT", "Short", 1_000_000_000, 999_000_000, 100_000, 1.2, "PruneAntiStub", 100_000_100_000),
                        _mk_vault_trade(14, "M0Gen2Sv", "Tier1000", "DOGEUSDT", "Long", 20_000_000, 16_000_000, -4_000_000_000, -1944.5, "IsolatedLiquidation", 96_000_000_000),
                    ]
                )
                + "\n",
                encoding="utf-8",
                newline="\n",
            )

            # M1: Emergency prune on Control2000 (events.jsonl + trade 50ms later -> deduped),
            # while AntiStub and BreakevenDecay events do NOT trigger critical alerts.
            (vault_dir / "M1_HiVol" / "events.jsonl").write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "event_type": "prune_action",
                                "ts_ns": 1_765_000_001_000_000_000,
                                "arm": "M1M2SteroidsHiVol",
                                "tier": "Tier500",
                                "symbol": "STRKUSDT",
                                "side": "Long",
                                "rule": "AntiStub",
                                "action": "maker_bbo_evict",
                                "cost_e8": 200_000,
                                "fill_ratio": 0.09,
                                "age_secs": 1850.0,
                                "mae_bps": 15.0,
                                "dist_liq_pct": 17.5,
                                "sinking_fund_e8": 100_000_000,
                            }
                        ),
                        json.dumps(
                            {
                                "event_type": "prune_action",
                                "ts_ns": 1_765_000_001_500_000_000,
                                "arm": "M1M2SteroidsHiVol",
                                "tier": "Tier1000",
                                "symbol": "IOTXUSDT",
                                "side": "Short",
                                "rule": "BreakevenDecay",
                                "action": "maker_bbo_evict",
                                "cost_e8": 100_000,
                                "fill_ratio": 0.80,
                                "age_secs": 4000.0,
                                "mae_bps": 45.0,
                                "dist_liq_pct": 16.0,
                                "sinking_fund_e8": 100_000_000,
                            }
                        ),
                        json.dumps(
                            {
                                "event_type": "prune_action",
                                "ts_ns": 1_765_000_002_000_000_000,
                                "arm": "M1M2SteroidsHiVol",
                                "tier": "Control2000",
                                "symbol": "1000PEPEUSDT",
                                "side": "Long",
                                "rule": "Emergency",
                                "action": "emergency_taker_close",
                                "cost_e8": 1_750_000_000,
                                "fill_ratio": 1.0,
                                "age_secs": 86_500.0,
                                "mae_bps": 640.0,
                                "dist_liq_pct": 7.2,
                                "sinking_fund_e8": 3_250_000_000,
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
                newline="\n",
            )
            (vault_dir / "M1_HiVol" / "trades.jsonl").write_text(
                "\n".join(
                    [
                        _mk_vault_trade(
                            21,
                            "M1M2SteroidsHiVol",
                            "Control2000",
                            "1000PEPEUSDT",
                            "Long",
                            360_000,
                            337_000,
                            -1_750_000_000,
                            -640.0,
                            "PruneEmergency",
                            198_250_000_000,
                            ts_ns=1_765_000_002_050_000_000,
                        ),
                        _mk_vault_trade(
                            22,
                            "M1M2SteroidsHiVol",
                            "Tier200",
                            "FILUSDT",
                            "Short",
                            40_000_000,
                            42_500_000,
                            -250_000_000,
                            -625.0,
                            "PruneEmergency",
                            17_500_000_000,
                            ts_ns=1_765_000_002_500_000_000,
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
                newline="\n",
            )

            # M2: Normal Micro64 TakeProfitSv allowed; Tier500 TakeProfitSv & Tier200 PruneAntiStub suppressed.
            (vault_dir / "M2_GreenOptSv" / "trades.jsonl").write_text(
                "\n".join(
                    [
                        _mk_vault_trade(31, "M2GreenOptSv", "Tier500", "UNIUSDT", "Long", 800_000_000, 801_000_000, 500_000, 8.0, "TakeProfitSv", 50_000_500_000),
                        _mk_vault_trade(32, "M2GreenOptSv", "Micro64", "SOLUSDT", "Long", 14_000_000_000, 14_020_000_000, 2_100_000, 12.5, "TakeProfitSv", 6_402_100_000),
                    ]
                )
                + "\n",
                encoding="utf-8",
                newline="\n",
            )

            # M3: VaultSweep across ALL 3 phases on non-Micro64 tiers (Payback, HouseMoney, FifoCap).
            (vault_dir / "M3_M2Steroids12" / "events.jsonl").write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "event_type": "vault_sweep",
                                "ts_ns": 1_765_000_003_000_000_000,
                                "arm": "M3M2Steroids12",
                                "tier": "Tier200",
                                "amount_e8": 500_000_000,
                                "op_wallet_after_e8": 20_500_000_000,
                                "vault_pending_after_e8": 100_000_000,
                                "vault_locked_after_e8": 500_000_000,
                                "phase_after": "Payback",
                            }
                        ),
                        json.dumps(
                            {
                                "event_type": "vault_sweep",
                                "ts_ns": 1_765_000_003_100_000_000,
                                "arm": "M3M2Steroids12",
                                "tier": "Tier1000",
                                "amount_e8": 2_000_000_000,
                                "op_wallet_after_e8": 102_000_000_000,
                                "vault_pending_after_e8": 0,
                                "vault_locked_after_e8": 3_000_000_000,
                                "phase_after": "HouseMoney",
                            }
                        ),
                        json.dumps(
                            {
                                "event_type": "vault_sweep",
                                "ts_ns": 1_765_000_003_200_000_000,
                                "arm": "M3M2Steroids12",
                                "tier": "Control2000",
                                "amount_e8": 4_000_000_000,
                                "op_wallet_after_e8": 204_000_000_000,
                                "vault_pending_after_e8": 0,
                                "vault_locked_after_e8": 12_000_000_000,
                                "phase_after": "FifoCap",
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
                newline="\n",
            )

            # M4: Normal Micro64 PruneAntiStub allowed; Control2000 TakeProfitSv suppressed.
            (vault_dir / "M4_18Coins" / "trades.jsonl").write_text(
                "\n".join(
                    [
                        _mk_vault_trade(41, "M4M2Steroids18", "Control2000", "AAVEUSDT", "Long", 15_000_000_000, 15_050_000_000, 5_000_000, 18.0, "TakeProfitSv", 200_005_000_000),
                        _mk_vault_trade(42, "M4M2Steroids18", "Micro64", "EDENUSDT", "Long", 10_300_000, 10_310_000, 50_000, 2.1, "PruneAntiStub", 6_400_050_000),
                    ]
                )
                + "\n",
                encoding="utf-8",
                newline="\n",
            )

            # Anti-double-counting proof:
            # - M1 Micro64: OpWallet=$80 + uPnL=-$2 + VaultLocked=$12 => equity_mtm=$90.00 (< $95, MUST NOT fire!)
            # - M3 Micro64: OpWallet=$80 + uPnL=+$3 + VaultLocked=$12 => equity_mtm=$95.00 (== $95, MUST fire once!)
            micro_metrics = {
                "M0Gen2Sv": (6_300_000_000, -100_000_000, 0, -200_000_000, 4, 0),
                "M1M2SteroidsHiVol": (8_000_000_000, -200_000_000, 1_200_000_000, 2_800_000_000, 10, 0),
                "M2GreenOptSv": (6_402_100_000, 10_000_000, 0, 2_100_000, 1, 0),
                "M3M2Steroids12": (8_000_000_000, 300_000_000, 1_200_000_000, 2_800_000_000, 15, 0),
                "M4M2Steroids18": (7_100_000_000, 50_000_000, 400_000_000, 1_100_000_000, 9, 0),
            }
            snapshots, reg_by_arm = self._build_snapshots_25(micro_metrics)
            self.assertEqual(len(snapshots), 25)

            for canon_arm, vdir, _ in tg.V13_ARMS:
                (vault_dir / vdir / "regime_1m.jsonl").write_text(
                    json.dumps(
                        {
                            "pulse_seq": 5,
                            "ts_ns": 1_765_000_005_000_000_000,
                            "arm": canon_arm,
                            "tiers": reg_by_arm[canon_arm],
                        }
                    )
                    + "\n",
                    encoding="utf-8",
                    newline="\n",
                )

            (vault_dir / "latest_state.json").write_text(
                json.dumps(
                    {
                        "run_id": "v13_qa_run_4",
                        "pulse_seq": 5,
                        "ts_ns": 1_765_000_005_000_000_000,
                        "events_processed": 77_777,
                        "global_max_abs_drift_e8": 0,
                        "snapshots": snapshots,
                        "open_positions": [],
                    }
                )
                + "\n",
                encoding="utf-8",
                newline="\n",
            )

            sent: list[str] = []
            sender = tg.TelegramSender("", "", 0.0, False, sink=lambda m: (sent.append(m), True)[1])
            args = tg.parse_args(["--vault-dir", str(vault_dir), "--tg-tiers", "Micro64", "--heartbeat-secs", "14400"])
            self.assertEqual(args.arms, tg.DEFAULT_V13_ARMS)
            allowed_arms = {tg.norm_arm(x) for x in args.arms.split(",")}
            tg_tiers = tg.parse_tier_filter(args.tg_tiers)
            self.assertEqual(tg_tiers, {"Micro64"})

            state = tg.NotifierState.load(state_p)
            state.last_heartbeat_ts = 1000.0  # within 14400s window at t=2000

            # Expected 10 alerts at t=2000:
            # 1. M0 Tier500 liquidation (deduped against trade_id=11, includes Wallet restante: $489.5000)
            # 2. M0 Tier1000 liquidation fallback from trades.jsonl
            # 3. M1 Control2000 prune_action Emergency (deduped against trade_id=21, includes Coste + SinkingFund)
            # 4. M1 Tier200 PruneEmergency fallback from trades.jsonl
            # 5. M2 Micro64 TakeProfitSv
            # 6-8. M3 vault_sweep Payback ($200), HouseMoney ($1,000), FifoCap ($2,000)
            # 9. M4 Micro64 PruneAntiStub
            # 10. M3 Micro64 $64->$95 crossing (M1 at $90.00 must NOT fire!)
            n1, hb1, eof1 = tg.process_vault_once(
                vault_dir, state_p, state, sender, tg.DEFAULT_TAG, allowed_arms, tg_tiers, 14400.0, now_ts=2000.0
            )
            self.assertEqual(n1, 10, msg=f"alerts={sent}")
            self.assertFalse(hb1)
            self.assertFalse(eof1)

            joined = "\n===\n".join(sent)
            self.assertIn("🚨 LIQUIDACIÓN AISLADA 5x | M0 | M0Gen2Sv ($500) | ZETAUSDT Short", joined)
            self.assertIn("Wallet restante: $489.5000", joined)
            self.assertIn("🚨 LIQUIDACIÓN AISLADA 5x | M0 | M0Gen2Sv ($1,000) | DOGEUSDT Long", joined)
            self.assertIn("🧯 PRUNE EMERGENCY (Nivel 2 1:1) | M1 | M1M2SteroidsHiVol ($2,000) | 1000PEPEUSDT Long", joined)
            self.assertIn("Coste: $17.5000 | SinkingFund: $32.5000", joined)
            self.assertIn("🧯 PRUNE EMERGENCY (Nivel 2 1:1) | M1 | M1M2SteroidsHiVol ($200) | FILUSDT Short", joined)
            self.assertIn("Wallet: $200.0000 | Vault: $3.0000 | Neto: +$3.0000", joined)
            self.assertIn("uPnL: +$0.0000 (+0.00%) | MTM: $203.0000 (+1.50%)", joined)
            self.assertIn("🟢 WIN | M2 | M2GreenOptSv ($64) | SOLUSDT Long", joined)
            self.assertIn("Wallet: $64.0210 | Vault: $0.0000 | Neto: +$0.0210", joined)
            self.assertIn("uPnL: +$0.1000 (+0.16%) | MTM: $64.1210 (+0.19%)", joined)
            self.assertIn("🏦 VAULT SWEEP (Opción A+) | M3 | M3M2Steroids12 ($200) | Fase: Payback", joined)
            self.assertIn("🏦 VAULT SWEEP (Opción A+) | M3 | M3M2Steroids12 ($1,000) | Fase: HouseMoney", joined)
            self.assertIn("🏦 VAULT SWEEP (Opción A+) | M3 | M3M2Steroids12 ($2,000) | Fase: FifoCap", joined)
            self.assertIn("🟢 WIN | M4 | M4M2Steroids18 ($64) | EDENUSDT Long", joined)
            self.assertIn("Wallet: $71.0000 | Vault: $4.0000 | Neto: +$11.0000", joined)
            self.assertIn("uPnL: +$0.5000 (+0.78%) | MTM: $75.5000 (+17.97%)", joined)
            self.assertNotIn("MTM: $79.5000", joined)
            for alert_msg in sent[:10]:
                low = alert_msg.lower()
                self.assertNotIn("razon", low)
                self.assertNotIn("razón", low)
                self.assertNotIn("drift", low)

            self.assertEqual(tg.format_arm_label("M0Gen2Sv"), "M0 | M0Gen2Sv")
            self.assertEqual(tg.format_arm_label("M1M2SteroidsHiVol"), "M1 | M1M2SteroidsHiVol")
            self.assertEqual(tg.format_arm_label("M2GreenOptSv"), "M2 | M2GreenOptSv")
            self.assertEqual(tg.format_arm_label("M3M2Steroids12"), "M3 | M3M2Steroids12")
            self.assertEqual(tg.format_arm_label("M4M2Steroids18"), "M4 | M4M2Steroids18")
            m1_idx = tg._build_v13_portfolio_index(
                [
                    {
                        "arm": "M1M2SteroidsHiVol",
                        "tier": "Micro64",
                        "wallet_e8": 8_000_000_000,
                        "equity_mtm_e8": 9_000_000_000,
                        "unrealized_pnl_e8": -200_000_000,
                        "realized_net_e8": 2_800_000_000,
                        "trades_closed": 10,
                        "liquidations_count": 0,
                        "max_abs_drift_e8": 0,
                    }
                ],
                {("M1M2SteroidsHiVol", "Micro64"): 1_200_000_000},
                {("M1M2SteroidsHiVol", "Micro64"): 1_600_000_000},
            )
            m1_win_trade = {
                "arm": "M1M2SteroidsHiVol",
                "tier": "Micro64",
                "symbol": "SOLUSDT",
                "side": "Long",
                "entry_px_e8": 14_210_000_000,
                "exit_px_e8": 14_227_000_000,
                "net_e8": 1_680_000,
                "net_bps": 11.96,
                "hold_secs": 42.1,
                "fees_e8": 840_000,
                "exit_reason": "TakeProfitSv",
                "wallet_after_e8": 8_000_000_000,
                "drift_e8": 0,
            }
            m1_win_msg = tg.format_trade_message(
                m1_win_trade, tg.DEFAULT_TAG, portfolio=m1_idx[("M1M2SteroidsHiVol", "Micro64")]
            )
            self.assertIn("🟢 WIN | M1 | M1M2SteroidsHiVol ($64) | SOLUSDT Long", m1_win_msg)
            self.assertIn("Wallet: $80.0000 | Vault: $12.0000 | Neto: +$28.0000", m1_win_msg)
            self.assertIn("uPnL: -$2.0000 (-2.50%) | MTM: $90.0000 (+40.62%)", m1_win_msg)
            self.assertNotIn("MTM: $102.0000", m1_win_msg)
            self.assertNotIn("razon", m1_win_msg.lower())
            self.assertNotIn("razón", m1_win_msg.lower())
            self.assertNotIn("drift", m1_win_msg.lower())

            m1_fb_msg = tg.format_trade_message(
                {**m1_win_trade, "wallet_after_e8": 6_401_680_000}, tg.DEFAULT_TAG
            )
            self.assertIn("Wallet: $64.0168 | Vault: $0.0000 | Neto: +$0.0168", m1_fb_msg)
            self.assertIn("uPnL: +$0.0000 (+0.00%) | MTM: $64.0168 (+0.03%)", m1_fb_msg)

            m1_min_msg = tg.format_trade_message(
                {"arm": "M1M2SteroidsHiVol", "tier": "Micro64", "symbol": "SOLUSDT", "side": "Long"},
                tg.DEFAULT_TAG,
            )
            self.assertIn("Wallet: $64.0000 | Vault: $0.0000 | Neto: +$0.0000", m1_min_msg)
            self.assertIn("uPnL: +$0.0000 (+0.00%) | MTM: $64.0000 (+0.00%)", m1_min_msg)

            # Also verify anti-double-counting holds directly when regime_1m vault_locked_map is empty.
            idx_fallback = tg._build_v13_portfolio_index(snapshots, {})
            self.assertEqual(idx_fallback[("M1M2SteroidsHiVol", "Micro64")]["vault_locked_e8"], 1_200_000_000)
            self.assertEqual(idx_fallback[("M1M2SteroidsHiVol", "Micro64")]["e_total_mtm_e8"], 9_000_000_000)

            # Suppressed normal closures and non-emergency prune events must be absent
            for suppressed_sym in ("ADAUSDT", "LINKUSDT", "STRKUSDT", "IOTXUSDT", "UNIUSDT", "AAVEUSDT"):
                self.assertNotIn(suppressed_sym, joined)

            # $64->$95 milestone check: M3 ($95.00) fires, M1 ($90.00) must NOT fire!
            self.assertIn("🎯 HITO $64 -> $95 ALCANZADO | M3 | M3M2Steroids12 ($64 Micro64)", joined)
            self.assertIn("E_total_MTM: $95.0000", joined)
            self.assertIn("OpWallet: $80.0000 | uPnL: +$3.0000 | VaultLocked: $12.0000", joined)
            self.assertNotIn("HITO $64 -> $95 ALCANZADO | M1 | M1M2SteroidsHiVol", joined)

            persisted = json.loads(state_p.read_text(encoding="utf-8"))
            self.assertEqual(persisted["hit_95_arms"], ["M3M2Steroids12"])

            # Pass 2 after full reload: still before 4h heartbeat -> 0 alerts, 0 hb
            state_reloaded = tg.NotifierState.load(state_p)
            n2, hb2, eof2 = tg.process_vault_once(
                vault_dir, state_p, state_reloaded, sender, tg.DEFAULT_TAG, allowed_arms, tg_tiers, 14400.0, now_ts=15000.0
            )
            self.assertEqual((n2, hb2, eof2), (0, False, False))
            self.assertEqual(len(sent), 10)

            # Pass 3 at t=15500 (>= 14400s since 1000s): triggers compact 5-arm 4h heartbeat
            n3, hb3, eof3 = tg.process_vault_once(
                vault_dir, state_p, state_reloaded, sender, tg.DEFAULT_TAG, allowed_arms, tg_tiers, 14400.0, now_ts=15500.0
            )
            self.assertEqual((n3, hb3, eof3), (0, True, False))
            self.assertEqual(len(sent), 11)
            hb_msg = sent[10]
            self.assertLessEqual(len(hb_msg), tg.MAX_TELEGRAM_CHARS)
            self.assertIn("📊 HEARTBEAT V1.3 | Run: v13_qa_run_4 | Ev: 77,777 | DriftMax: 0", hb_msg)
            self.assertIn("[Micro64 ($64)]", hb_msg)
            self.assertIn("[Control2000 ($2,000)]", hb_msg)
            for short in ("M0:", "M1:", "M2:", "M3:", "M4:"):
                self.assertIn(short, hb_msg)
            for pair in ("M3-M2", "M1-M3", "M4-M3"):
                self.assertIn(f"$64 {pair}:", hb_msg)
                self.assertIn(f"$2,000 {pair}:", hb_msg)
            self.assertIn("[Progreso $64 -> $95 (Micro64)]", hb_msg)
            self.assertIn("M1: $90.00/$95.00", hb_msg)
            self.assertIn("FALTA $5.00", hb_msg)
            self.assertIn("M3: $95.00/$95.00", hb_msg)
            self.assertIn("META ALCANZADA (+$0.00)", hb_msg)

            # Pass 4: write summary_all.json -> EOF report fires once and persists eof_run_id
            arm_vaults = []
            for canon_arm, vdir, _ in tg.V13_ARMS:
                arm_snaps = [s for s in snapshots if s["arm"] == canon_arm]
                tr_tiers = [
                    {
                        "tier": s["tier"],
                        "vault_locked_e8": s["equity_mtm_e8"] - s["wallet_e8"] - s["unrealized_pnl_e8"],
                    }
                    for s in arm_snaps
                ]
                arm_vaults.append(
                    {
                        "run_id": "v13_qa_run_4",
                        "arm": canon_arm,
                        "vault_dir": vdir,
                        "tiers": arm_snaps,
                        "treasury_tiers": tr_tiers,
                    }
                )
            (vault_dir / "summary_all.json").write_text(
                json.dumps(
                    {
                        "run_id": "v13_qa_run_4",
                        "global_max_abs_drift_e8": 0,
                        "arm_vaults": arm_vaults,
                        "summary": {
                            "events_total": 77_777,
                            "global_max_abs_drift_e8": 0,
                            "portfolios": snapshots,
                        },
                    }
                )
                + "\n",
                encoding="utf-8",
                newline="\n",
            )

            n4, hb4, eof4 = tg.process_vault_once(
                vault_dir, state_p, state_reloaded, sender, tg.DEFAULT_TAG, allowed_arms, tg_tiers, 14400.0, now_ts=15600.0
            )
            self.assertEqual((n4, hb4, eof4), (0, False, True))
            self.assertEqual(len(sent), 12)
            self.assertIn("🏁 CIERRE EOF V1.3 | Run: v13_qa_run_4 | Ev: 77,777 | GlobalDrift: 0", sent[11])
            self.assertLessEqual(len(sent[11]), tg.MAX_TELEGRAM_CHARS)

            state_final = tg.NotifierState.load(state_p)
            self.assertEqual(state_final.eof_run_id, "v13_qa_run_4")
            n5, hb5, eof5 = tg.process_vault_once(
                vault_dir, state_p, state_final, sender, tg.DEFAULT_TAG, allowed_arms, tg_tiers, 14400.0, now_ts=15700.0
            )
            self.assertEqual((n5, hb5, eof5), (0, False, False))
            self.assertEqual(len(sent), 12)


class TestDeployV13StaticAndCliContracts(unittest.TestCase):
    """Test 3: Static encoding, systemd hardening, .env safety, bash -n, and CLI flag parity."""

    EXPECTED_FILES = (
        "install_v13_tokio.sh",
        "run_ablation_168h.sh",
        "run_web_observatory.sh",
        "vortex-ablation-168h.service",
        "vortex-ablation-tg.service",
        "vortex-ablation-web.service",
    )

    def test_deploy_files_utf8_no_bom_zero_crlf_and_bash_syntax(self) -> None:
        actual = sorted(p.name for p in DEPLOY_DIR.iterdir() if p.is_file())
        self.assertEqual(actual, sorted(self.EXPECTED_FILES))

        for name in self.EXPECTED_FILES:
            raw = (DEPLOY_DIR / name).read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), msg=f"{name} has UTF-8 BOM")
            self.assertNotIn(b"\r", raw, msg=f"{name} contains CR/CRLF")
            raw.decode("utf-8")
            self.assertTrue(raw.endswith(b"\n"), msg=f"{name} missing trailing LF")

        bash_exe = _find_bash_executable()
        if bash_exe is not None:
            for sh_name in ("install_v13_tokio.sh", "run_ablation_168h.sh", "run_web_observatory.sh"):
                proc = subprocess.run(
                    [bash_exe, "-n", str(DEPLOY_DIR / sh_name)],
                    cwd=str(REPO_ROOT),
                    capture_output=True,
                    text=True,
                    timeout=15,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, msg=f"bash -n failed on {sh_name}: {proc.stderr}")

    def test_systemd_hardening_and_install_env_safety(self) -> None:
        svc_168 = (DEPLOY_DIR / "vortex-ablation-168h.service").read_text(encoding="utf-8")
        for needle in (
            "Restart=no",
            "MemoryHigh=640M",
            "MemoryMax=1024M",
            "KillSignal=SIGINT",
            "TimeoutStopSec=30",
            "KillMode=mixed",
            "Environment=PYTHONUNBUFFERED=1",
            "Environment=PYTHONDONTWRITEBYTECODE=1",
        ):
            self.assertIn(needle, svc_168)

        install_sh = (DEPLOY_DIR / "install_v13_tokio.sh").read_text(encoding="utf-8")
        self.assertIn("cargo build --release -j 1", install_sh)
        # Ensure .env is never overwritten/copied/echoed and `systemctl enable` is never executed.
        in_heredoc = False
        for line in install_sh.splitlines():
            stripped = line.strip()
            if in_heredoc:
                if stripped == "EOF":
                    in_heredoc = False
                continue
            if "cat <<'EOF'" in stripped or "cat <<EOF" in stripped:
                in_heredoc = True
                continue
            if stripped.startswith("#"):
                continue
            self.assertNotRegex(stripped, r"(>|>>|tee\s|cp\s|mv\s).*ENV_FILE")
            self.assertNotRegex(stripped, r"(>|>>|tee\s|cp\s|mv\s).*\.env\b")
            self.assertNotRegex(stripped, r"(cat|echo|printf).*\$(TELEGRAM_BOT_TOKEN|TELEGRAM_CHAT_ID)")
            self.assertNotRegex(stripped, r"systemctl\s+enable\b")
        self.assertIn("DO NOT RUN 'systemctl enable'", install_sh)

        for companion_svc in ("vortex-ablation-tg.service", "vortex-ablation-web.service"):
            svc_txt = (DEPLOY_DIR / companion_svc).read_text(encoding="utf-8")
            for needle in (
                "Environment=PYTHONUNBUFFERED=1",
                "Environment=PYTHONDONTWRITEBYTECODE=1",
                "NoNewPrivileges=true",
                "ProtectSystem=strict",
            ):
                self.assertIn(needle, svc_txt, msg=f"{companion_svc} missing {needle}")

    def test_cli_flags_match_rust_and_python_help(self) -> None:
        cli_rs = (REPO_ROOT / "src" / "interfaces" / "cli_paper_live.rs").read_text(encoding="utf-8")
        rust_flags = set(re.findall(r'"(--[a-z0-9-]+)"\s*=>', cli_rs))
        self.assertTrue(
            {"--input", "--rtt-ms", "--out-jsonl", "--summary-json", "--trades-jsonl", "--tiers", "--vault-dir", "--pulse-secs"}.issubset(
                rust_flags
            )
        )

        run_sh = (DEPLOY_DIR / "run_ablation_168h.sh").read_text(encoding="utf-8")
        self.assertIn("--input -", run_sh)
        m_eng = re.search(r'"\$BIN"\s+paper-live-ablation(.*?)<\s*"\$FIFO_PATH"', run_sh, flags=re.DOTALL)
        self.assertIsNotNone(m_eng)
        assert m_eng is not None
        eng_flags = set(re.findall(r"--[a-z0-9-]+", m_eng.group(1)))
        self.assertIn("--input", eng_flags)
        self.assertIn("--vault-dir", eng_flags)
        self.assertIn("--tiers", eng_flags)
        self.assertTrue(eng_flags.issubset(rust_flags), msg=f"Unexpected engine flags: {eng_flags - rust_flags}")

        feeder_help = _run_python_help(SCRIPTS_DIR / "live_feeder_bybit.py")
        m_feed = re.search(r'"\$PY"\s+-u\s+-B\s+"\$FEEDER"(.*?)>\s*"\$FIFO_PATH"', run_sh, flags=re.DOTALL)
        self.assertIsNotNone(m_feed)
        assert m_feed is not None
        feeder_flags = set(re.findall(r"--[a-z0-9-]+", m_feed.group(1)))
        self.assertIn("--universe", feeder_flags)
        for fl in feeder_flags:
            self.assertIn(fl, feeder_help, msg=f"Feeder flag {fl} missing from --help")

        tg_svc = (DEPLOY_DIR / "vortex-ablation-tg.service").read_text(encoding="utf-8")
        m_tg = re.search(r"^ExecStart=(.+)$", tg_svc, flags=re.MULTILINE)
        self.assertIsNotNone(m_tg)
        assert m_tg is not None
        tg_tokens = shlex.split(m_tg.group(1))
        tg_flags = [tok for tok in tg_tokens if tok.startswith("--")]
        tg_help = _run_python_help(SCRIPTS_DIR / "vortex_paper_ablation_telegram.py")
        self.assertIn("--vault-dir", tg_flags)
        for fl in tg_flags:
            self.assertIn(fl, tg_help, msg=f"Telegram flag {fl} missing from --help")

        web_sh = (DEPLOY_DIR / "run_web_observatory.sh").read_text(encoding="utf-8")
        web_help = _run_python_help(SCRIPTS_DIR / "vortex_paper_ablation_web.py")
        m_args = re.search(r"ARGS=\((.*?)\)", web_sh, flags=re.DOTALL)
        self.assertIsNotNone(m_args)
        assert m_args is not None
        unconditional_web_flags = set(re.findall(r"--[a-z0-9-]+", m_args.group(1)))
        for fl in unconditional_web_flags:
            self.assertIn(fl, web_help, msg=f"Web flag {fl} missing from --help")
        self.assertRegex(
            web_sh,
            re.compile(
                r'case\s+"\$HELP_OUT"\s+in\s*\*--vault-dir\*\).*?ARGS\+=\(--vault-dir\s+"\$VAULT_DIR"\)',
                flags=re.DOTALL,
            ),
            msg="run_web_observatory.sh must conditionally gate --vault-dir via --help inspection",
        )


class TestReleaseBinaryE2E24Symbols5Vaults(unittest.TestCase):
    """Test 4: Local E2E against target/release/vortex-alfa(.exe) + Telegram --dry-run --once."""

    @staticmethod
    def _build_synthetic_24sym_stream() -> list[dict]:
        events: list[dict] = []
        base_ns = 1_765_000_000_000_000_000
        custom_specs = {
            "BTCUSDT": (5_000_000_000_000, 10_000_000, 100_000),
            "1000PEPEUSDT": (360_000, 100, 10_000_000_000),
            "SOLUSDT": (14_000_000_000, 1_000_000, 10_000_000),
            "ZETAUSDT": (50_000_000, 10_000, 100_000_000),
            "AAVEUSDT": (15_000_000_000, 1_000_000, 1_000_000),
        }
        for idx, sym in enumerate(feeder.V13_SYMBOLS):
            _, tick_e8, qty_e8 = custom_specs.get(sym, (100_000_000, 10_000, 100_000_000))
            ts_ns = base_ns + idx * 1_000_000
            events.append(
                {
                    "type": "Spec",
                    "recv_ns": ts_ns,
                    "exch_ns": ts_ns,
                    "symbol": sym,
                    "tick_size_e8": tick_e8,
                    "qty_step_e8": qty_e8,
                    "min_order_qty_e8": qty_e8,
                    "min_notional_e8": 500_000_000,
                    "funding_interval_mins": 480,
                }
            )

        next_fund_ns = 1_765_028_800_000_000_000
        active_syms = ("BTCUSDT", "1000PEPEUSDT", "SOLUSDT", "ZETAUSDT", "AAVEUSDT")
        for sec in range(3):
            t_sec = base_ns + 100_000_000 + sec * 1_200_000_000
            for j, sym in enumerate(active_syms):
                px_e8, tick_e8, qty_e8 = custom_specs[sym]
                ts_ns = t_sec + j * 10_000_000
                bid_e8 = px_e8 + sec * tick_e8
                ask_e8 = bid_e8 + tick_e8
                events.append(
                    {
                        "type": "OracleBbo",
                        "recv_ns": ts_ns,
                        "exch_ns": ts_ns,
                        "symbol": sym,
                        "bid_e8": bid_e8,
                        "ask_e8": ask_e8,
                        "bid_qty_e8": qty_e8 * 10,
                        "ask_qty_e8": qty_e8 * 10,
                    }
                )
                events.append(
                    {
                        "type": "OracleTrade",
                        "recv_ns": ts_ns + 1_000_000,
                        "exch_ns": ts_ns + 1_000_000,
                        "symbol": sym,
                        "side": "Long" if sec % 2 == 0 else "Short",
                        "price_e8": bid_e8,
                        "qty_e8": qty_e8 * 5,
                    }
                )
                if sym != "BTCUSDT":
                    events.append(
                        {
                            "type": "BookL2",
                            "recv_ns": ts_ns + 2_000_000,
                            "exch_ns": ts_ns + 2_000_000,
                            "symbol": sym,
                            "bids": [[bid_e8, qty_e8 * 20], [bid_e8 - tick_e8, qty_e8 * 40]],
                            "asks": [[ask_e8, qty_e8 * 20], [ask_e8 + tick_e8, qty_e8 * 40]],
                        }
                    )
                    events.append(
                        {
                            "type": "Trade",
                            "recv_ns": ts_ns + 3_000_000,
                            "exch_ns": ts_ns + 3_000_000,
                            "symbol": sym,
                            "side": "Long",
                            "price_e8": ask_e8,
                            "qty_e8": qty_e8 * 3,
                        }
                    )
                    events.append(
                        {
                            "type": "FundingTick",
                            "recv_ns": ts_ns + 4_000_000,
                            "exch_ns": ts_ns + 4_000_000,
                            "symbol": sym,
                            "funding_rate": 0.0001,
                            "next_funding_ns": next_fund_ns,
                            "mark_price_e8": bid_e8,
                            "is_settlement": False,
                        }
                    )
        return events

    def test_release_binary_24_symbols_25_portfolios_5_vaults_and_telegram_dry_run(self) -> None:
        bin_path = _find_release_binary()
        ndjson_payload = "\n".join(
            json.dumps(ev, separators=(",", ":"), ensure_ascii=True)
            for ev in self._build_synthetic_24sym_stream()
        ) + "\n"

        with tempfile.TemporaryDirectory(prefix="va3_p4_e2e_") as tmp:
            tdir = Path(tmp)
            vault_dir = tdir / "vault_168h"
            out_jsonl = tdir / "pilot168h_events.jsonl"
            summary_json = tdir / "pilot168h_summary.json"
            trades_jsonl = tdir / "pilot168h_trades.jsonl"
            tg_state = tdir / "tg_state.json"

            proc = subprocess.run(
                [
                    str(bin_path),
                    "paper-live-ablation",
                    "--input",
                    "-",
                    "--rtt-ms",
                    "4.0",
                    "--pulse-secs",
                    "1",
                    "--tiers",
                    "64,200,500,1000,2000",
                    "--vault-dir",
                    str(vault_dir),
                    "--out-jsonl",
                    str(out_jsonl),
                    "--summary-json",
                    str(summary_json),
                    "--trades-jsonl",
                    str(trades_jsonl),
                ],
                input=ndjson_payload,
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f"stderr={proc.stderr}\nstdout={proc.stdout}")

            summary = json.loads(summary_json.read_text(encoding="utf-8"))
            self.assertEqual(summary["specs_loaded"], 24)
            self.assertEqual(len(summary["portfolios"]), 25)
            self.assertEqual(summary["malformed_lines"], 0)
            self.assertEqual(summary["global_max_abs_drift_e8"], 0)
            self.assertGreater(summary["bybit_book_events"], 0)
            self.assertGreater(summary["bybit_trade_events"], 0)
            self.assertGreater(summary["bybit_funding_events"], 0)
            self.assertGreater(summary["binance_bbo_events"], 0)
            self.assertGreater(summary["binance_trade_events"], 0)
            self.assertTrue(trades_jsonl.is_file())

            expected_vaults = ("M0_Gen2Sv", "M1_HiVol", "M2_GreenOptSv", "M3_M2Steroids12", "M4_18Coins")
            for vname in expected_vaults:
                vpath = vault_dir / vname
                self.assertTrue(vpath.is_dir(), msg=f"missing vault dir {vpath}")
                for fname in ("summary.json", "events.jsonl", "trades.jsonl", "regime_1m.jsonl"):
                    self.assertTrue((vpath / fname).is_file(), msg=f"missing {vpath / fname}")

            latest = json.loads((vault_dir / "latest_state.json").read_text(encoding="utf-8"))
            self.assertEqual(len(latest["snapshots"]), 25)
            self.assertEqual(latest["global_max_abs_drift_e8"], 0)

            sum_all = json.loads((vault_dir / "summary_all.json").read_text(encoding="utf-8"))
            self.assertEqual(len(sum_all["arm_vaults"]), 5)
            self.assertEqual(len(sum_all["summary"]["portfolios"]), 25)
            self.assertEqual(sum_all["global_max_abs_drift_e8"], 0)

            pulse_lines = [ln for ln in out_jsonl.read_text(encoding="utf-8").splitlines() if ln.strip()]
            self.assertGreaterEqual(len(pulse_lines), 1)

            tg_proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(SCRIPTS_DIR / "vortex_paper_ablation_telegram.py"),
                    "--vault-dir",
                    str(vault_dir),
                    "--tg-tiers",
                    "Micro64",
                    "--heartbeat-secs",
                    "1",
                    "--state-file",
                    str(tg_state),
                    "--dry-run",
                    "--once",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(tg_proc.returncode, 0, msg=f"stderr={tg_proc.stderr}\nstdout={tg_proc.stdout}")
            self.assertIn("HEARTBEAT V1.3", tg_proc.stdout)
            self.assertIn("CIERRE EOF V1.3", tg_proc.stdout)
            self.assertIn("M3-M2", tg_proc.stdout)
            self.assertTrue(tg_state.is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
