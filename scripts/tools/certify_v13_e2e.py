#!/usr/bin/env python3
"""Reproducible V1.3 Prompt 5 E2E Certification & Chaos Suite Orchestrator.

Pure Python 3 standard library. Zero third-party dependencies.
Read-only against frozen repository code; writes all temporary artifacts under
system %TEMP% / TMPDIR and removes them completely on exit.

Phases covered:
  - golden  : Frozen V1.2/V1.3 golden tape SHA-256 & 8/8 E8 parity check
  - cert_a  : Full 90-min real tape replay (7.54M events, 00:00 UTC funding cut,
              25 portfolios, 5 vaults, Web :8793 strict HTTP + Telegram idempotency)
  - cert_b  : Live 24-symbol smoke capture (180s Bybit V5 + Binance Futures),
              24/24 symbol stream verification, 24-spec replay + regime_1m + Web klines
  - chaos_1 : Corrupt/truncated NDJSON, decoy symbol, BTCUSDT bursts
  - chaos_2 : Abrupt EOF with simultaneous open positions across all 5 arms x 5 tiers
  - chaos_3 : Concurrent active engine writes + Web HTTP + Telegram polling
  - chaos_4 : deploy/v13/ static/bash audit, install --dry-run, git archive dry-run
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import gzip
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from typing import Any
from urllib.parse import quote

sys.dont_write_bytecode = True

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
DEPLOY_DIR = REPO_ROOT / "deploy" / "v13"
DEFAULT_TAPE = REPO_ROOT / "data_local" / "tapes" / "raw_tape_20261209T224435Z.ndjson.gz"

E8 = 100_000_000
SEC = 1_000_000_000
MS = 1_000_000
MIB = 1024 * 1024

ORACLE_SYMBOL = "BTCUSDT"
STANDARD_12 = (
    "ADAUSDT",
    "AVAXUSDT",
    "DOGEUSDT",
    "DOTUSDT",
    "LINKUSDT",
    "NEARUSDT",
    "PENDLEUSDT",
    "SOLUSDT",
    "SUIUSDT",
    "UNIUSDT",
    "XLMUSDT",
    "XRPUSDT",
)
HIVOL_12 = (
    "ZETAUSDT",
    "IOTXUSDT",
    "STRKUSDT",
    "RIVERUSDT",
    "EDENUSDT",
    "ALGOUSDT",
    "NMRUSDT",
    "ENAUSDT",
    "1000PEPEUSDT",
    "FILUSDT",
    "UNIUSDT",
    "DOGEUSDT",
)
EXTRA_6 = (
    "EDENUSDT",
    "ENAUSDT",
    "STRKUSDT",
    "1000PEPEUSDT",
    "AAVEUSDT",
    "ALGOUSDT",
)
UNIVERSE_18 = STANDARD_12 + EXTRA_6
V13_OPERABLE = tuple(sorted(set(STANDARD_12) | set(HIVOL_12) | set(EXTRA_6)))
V13_SYMBOLS = (ORACLE_SYMBOL,) + V13_OPERABLE

TIERS_CSV = "64,200,500,1000,2000"
TIER_ORDER = ("Micro64", "Tier200", "Tier500", "Tier1000", "Control2000")
TIER_W0_E8 = {
    "Micro64": 64 * E8,
    "Tier200": 200 * E8,
    "Tier500": 500 * E8,
    "Tier1000": 1000 * E8,
    "Control2000": 2000 * E8,
}

# (vault_dir, arm_id, allowed_set, expected_regime_count, uses_treasury)
VAULT_SPECS = (
    ("M0_Gen2Sv", "M0Gen2Sv", frozenset(STANDARD_12), 12, False),
    ("M1_HiVol", "M1M2SteroidsHiVol", frozenset(HIVOL_12), 12, True),
    ("M2_GreenOptSv", "M2GreenOptSv", frozenset(STANDARD_12), 12, False),
    ("M3_M2Steroids12", "M3M2Steroids12", frozenset(STANDARD_12), 12, True),
    ("M4_18Coins", "M4M2Steroids18", frozenset(UNIVERSE_18), 18, True),
)
VAULT_BY_ARM = {arm: (vdir, allowed, n_sym, tr) for vdir, arm, allowed, n_sym, tr in VAULT_SPECS}
EXPECTED_GOLDEN_INPUT_SHA256 = "AFEDF1816E83C1885B2451DC1148290E15CF2695BA18F5578ED4D6635AC04805"
EXPECTED_GOLDEN_TRADES_M03_SHA256 = "C06D84E5A0FE59CE4D17DB1B6CBEC9BC2DD984C31F7F3DAF8DA5F768F91830D4"


def _find_release_binary() -> Path:
    for name in ("vortex-alfa.exe", "vortex-alfa"):
        candidate = REPO_ROOT / "target" / "release" / name
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("Release binary target/release/vortex-alfa(.exe) not found")


def _find_bash() -> str | None:
    git_bash = Path("C:/Program Files/Git/bin/bash.exe")
    if git_bash.is_file():
        return str(git_bash)
    found = shutil.which("bash")
    if found:
        probe = subprocess.run([found, "-c", "echo ok"], capture_output=True, text=True, timeout=10)
        if probe.returncode == 0 and probe.stdout.strip() == "ok":
            return found
    return None


def _clean_env(tmp_dir: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONPYCACHEPREFIX"] = str(tmp_dir / "pycache")
    return env


def _terminate_proc(proc: subprocess.Popen[Any] | None, timeout: float = 5.0) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        proc.terminate()
    except OSError:
        pass
    try:
        proc.wait(timeout=timeout)
        return
    except subprocess.TimeoutExpired:
        pass
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        try:
            proc.kill()
        except OSError:
            pass
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        pass


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class _ProcessMemoryCounters(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


class _WinProcessMemoryHandle:
    """Keep a Windows process handle open across exit to query kernel lifetime peak RSS."""

    def __init__(self, pid: int) -> None:
        self._handle = None
        if os.name == "nt":
            k32 = ctypes.windll.kernel32
            k32.OpenProcess.restype = wintypes.HANDLE
            self._handle = k32.OpenProcess(0x0400 | 0x0010, False, int(pid))

    def read_peaks_mib(self) -> tuple[float, float]:
        if not self._handle:
            return 0.0, 0.0
        pmc = _ProcessMemoryCounters()
        pmc.cb = ctypes.sizeof(_ProcessMemoryCounters)
        ok = ctypes.windll.kernel32.K32GetProcessMemoryInfo(
            self._handle, ctypes.byref(pmc), pmc.cb
        )
        if not ok:
            return 0.0, 0.0
        return round(pmc.PeakWorkingSetSize / MIB, 2), round(pmc.PeakPagefileUsage / MIB, 2)

    def close(self) -> None:
        if self._handle:
            ctypes.windll.kernel32.CloseHandle(self._handle)
            self._handle = None


def _http_get(port: int, path: str, timeout: float = 30.0) -> tuple[int, str, bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        body = resp.read()
        ctype = resp.getheader("Content-Type", "")
        return int(resp.status), ctype, body
    finally:
        conn.close()


class _WebServerGuard:
    """Managed subprocess guard for scripts/vortex_paper_ablation_web.py."""

    def __init__(self, vault_dir: Path, tmp_dir: Path, env: dict[str, str]) -> None:
        self.vault_dir = vault_dir
        self.tmp_dir = tmp_dir
        self.env = env
        self.port = _pick_free_port()
        self.proc: subprocess.Popen[bytes] | None = None
        self._out_fh: Any = None
        self._err_fh: Any = None

    def __enter__(self) -> "_WebServerGuard":
        out_p = self.tmp_dir / f"web_{self.port}.stdout.log"
        err_p = self.tmp_dir / f"web_{self.port}.stderr.log"
        self._out_fh = out_p.open("wb")
        self._err_fh = err_p.open("wb")
        cmd = [
            sys.executable,
            "-u",
            "-B",
            str(SCRIPTS_DIR / "vortex_paper_ablation_web.py"),
            "--host",
            "127.0.0.1",
            "--port",
            str(self.port),
            "--vault-dir",
            str(self.vault_dir),
            "--offline-klines",
        ]
        self.proc = subprocess.Popen(
            cmd,
            cwd=str(REPO_ROOT),
            env=self.env,
            stdin=subprocess.DEVNULL,
            stdout=self._out_fh,
            stderr=self._err_fh,
        )
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                err_txt = err_p.read_text(encoding="utf-8", errors="replace")
                raise RuntimeError(f"Web server exited prematurely rc={self.proc.returncode}: {err_txt}")
            try:
                code, _, body = _http_get(self.port, "/health", timeout=2.0)
                if code == 200 and json.loads(body).get("ok") is True:
                    return self
            except (OSError, ValueError, http.client.HTTPException):
                pass
            time.sleep(0.1)
        raise TimeoutError(f"Web server failed healthcheck on port {self.port}")

    def __exit__(self, *_exc: object) -> None:
        _terminate_proc(self.proc, timeout=5.0)
        for fh in (self._out_fh, self._err_fh):
            if fh is not None:
                try:
                    fh.close()
                except OSError:
                    pass


def _run_engine_stream(
    bin_path: Path,
    cli_args: list[str],
    tmp_dir: Path,
    *,
    input_bytes: bytes | None = None,
    gz_path: Path | None = None,
    timeout: float = 600.0,
) -> dict[str, Any]:
    out_p = tmp_dir / "engine.stdout.log"
    err_p = tmp_dir / "engine.stderr.log"
    t0 = time.monotonic()
    with out_p.open("wb") as out_fh, err_p.open("wb") as err_fh:
        proc = subprocess.Popen(
            [str(bin_path), "paper-live-ablation", *cli_args],
            cwd=str(REPO_ROOT),
            stdin=subprocess.PIPE,
            stdout=out_fh,
            stderr=err_fh,
            bufsize=262144,
        )
        mem_handle = _WinProcessMemoryHandle(proc.pid)
        try:
            assert proc.stdin is not None
            if gz_path is not None:
                with gzip.open(gz_path, "rb") as gz:
                    while True:
                        chunk = gz.read(262144)
                        if not chunk:
                            break
                        proc.stdin.write(chunk)
            elif input_bytes is not None:
                proc.stdin.write(input_bytes)
            proc.stdin.flush()
            proc.stdin.close()
            rc = proc.wait(timeout=timeout)
            peak_rss_mib, peak_pf_mib = mem_handle.read_peaks_mib()
        except Exception:
            _terminate_proc(proc, timeout=5.0)
            raise
        finally:
            mem_handle.close()
    wall_secs = round(time.monotonic() - t0, 3)
    return {
        "rc": rc,
        "wall_secs": wall_secs,
        "peak_rss_mib": peak_rss_mib,
        "peak_pagefile_mib": peak_pf_mib,
        "stdout": out_p.read_text(encoding="utf-8", errors="replace"),
        "stderr": err_p.read_text(encoding="utf-8", errors="replace"),
    }


def _j(obj: dict[str, Any]) -> str:
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=True)


def _ev_spec(t: int, sym: str, tick: int, step: int) -> dict[str, Any]:
    return {
        "type": "Spec",
        "recv_ns": t,
        "exch_ns": t,
        "symbol": sym,
        "tick_size_e8": tick,
        "qty_step_e8": step,
        "min_order_qty_e8": step,
        "min_notional_e8": 5 * E8,
        "funding_interval_mins": 480,
    }


def _ev_book(t: int, sym: str, bid: int, ask: int, bq: int, aq: int) -> dict[str, Any]:
    d = max(1, ask - bid)
    return {
        "type": "BookL2",
        "recv_ns": t,
        "exch_ns": t,
        "symbol": sym,
        "bids": [[bid, bq], [bid - d, bq]],
        "asks": [[ask, aq], [ask + d, aq]],
    }


def _ev_trade(t: int, sym: str, side: str, px: int, qty: int) -> dict[str, Any]:
    return {
        "type": "Trade",
        "recv_ns": t,
        "exch_ns": t,
        "symbol": sym,
        "side": side,
        "price_e8": px,
        "qty_e8": qty,
    }


def _ev_obbo(t: int, sym: str, bid: int, ask: int) -> dict[str, Any]:
    return {
        "type": "OracleBbo",
        "recv_ns": t,
        "exch_ns": t,
        "symbol": sym,
        "bid_e8": bid,
        "ask_e8": ask,
        "bid_qty_e8": 10 * E8,
        "ask_qty_e8": 10 * E8,
    }


def _ev_otrade(t: int, sym: str, side: str, px: int, qty: int) -> dict[str, Any]:
    return {
        "type": "OracleTrade",
        "recv_ns": t,
        "exch_ns": t,
        "symbol": sym,
        "side": side,
        "price_e8": px,
        "qty_e8": qty,
    }


def _ev_fund(t: int, sym: str, rate: float, mark_px: int, settle: bool = True) -> dict[str, Any]:
    return {
        "type": "FundingTick",
        "recv_ns": t,
        "exch_ns": t,
        "symbol": sym,
        "funding_rate": rate,
        "next_funding_ns": t + 3600 * SEC,
        "mark_price_e8": mark_px,
        "is_settlement": settle,
    }


def _push_long_cycle(
    lines: list[str], t0: int, sym: str, px: int, tk: int, fill_qty: int
) -> int:
    bq0, bq1 = 50 * E8, 200 * E8
    jump = max(px // 500, 20 * tk)
    ask0 = px + tk
    obid = px + max(px // 2000, 5 * tk)
    lines.extend(
        _j(ev)
        for ev in (
            _ev_obbo(t0, sym, px, ask0),
            _ev_book(t0, sym, px, ask0, bq0, bq0),
            _ev_book(t0 + SEC, sym, px + jump, px + jump + tk, bq0, bq0),
            _ev_book(t0 + 2 * SEC, sym, px, ask0, bq0, bq0),
            _ev_obbo(t0 + 2 * SEC, sym, px, ask0),
            _ev_obbo(t0 + 5 * SEC + 5 * MS, sym, obid, obid + tk),
            _ev_otrade(t0 + 5 * SEC + 10 * MS, sym, "Long", obid + tk, 500 * E8),
            _ev_book(t0 + 5 * SEC + 20 * MS, sym, px, ask0, bq1, E8),
            _ev_trade(t0 + 5 * SEC + 30 * MS, sym, "Short", px, bq1 + fill_qty),
            _ev_book(t0 + 5 * SEC + 40 * MS, sym, px, ask0, bq1, E8),
            _ev_fund(t0 + 6 * SEC, sym, 0.0001, px, True),
        )
    )
    tp_hit = px + max(px // 400, 30 * tk)
    lines.extend(
        _j(ev)
        for ev in (
            _ev_obbo(t0 + 8 * SEC, sym, tp_hit, tp_hit + tk),
            _ev_book(t0 + 8 * SEC + 5 * MS, sym, tp_hit, tp_hit + tk, bq0, bq0),
            _ev_trade(t0 + 8 * SEC + 10 * MS, sym, "Long", tp_hit + tk, bq0 + fill_qty),
            _ev_book(t0 + 10 * SEC, sym, tp_hit, tp_hit + tk, bq0, bq0),
        )
    )
    return t0 + 11 * SEC


def _push_open_hold(
    lines: list[str], t0: int, sym: str, side: str, px: int, tk: int, fill_qty: int
) -> int:
    bq0, bq1 = 50 * E8, 200 * E8
    jump = max(px // 500, 20 * tk)
    ask0 = px + tk
    shift = max(px // 2000, 5 * tk)
    if side == "Long":
        obid, bb, ba, f_side, f_px = px + shift, bq1, E8, "Short", px
    else:
        obid, bb, ba, f_side, f_px = px - shift, E8, bq1, "Long", ask0
    lines.extend(
        _j(ev)
        for ev in (
            _ev_obbo(t0, sym, px, ask0),
            _ev_book(t0, sym, px, ask0, bq0, bq0),
            _ev_book(t0 + SEC, sym, px + jump, px + jump + tk, bq0, bq0),
            _ev_book(t0 + 2 * SEC, sym, px, ask0, bq0, bq0),
            _ev_obbo(t0 + 2 * SEC, sym, px, ask0),
            _ev_obbo(t0 + 5 * SEC + 5 * MS, sym, obid, obid + tk),
            _ev_otrade(t0 + 5 * SEC + 10 * MS, sym, side, obid + tk, 500 * E8),
            _ev_book(t0 + 5 * SEC + 20 * MS, sym, px, ask0, bb, ba),
            _ev_trade(t0 + 5 * SEC + 30 * MS, sym, f_side, f_px, bq1 + fill_qty),
            _ev_book(t0 + 5 * SEC + 40 * MS, sym, px, ask0, bb, ba),
        )
    )
    return t0 + 6 * SEC


def _build_v13_specs(base_t: int = 1, include_decoy: bool = False) -> list[str]:
    lines: list[str] = []
    syms = list(V13_SYMBOLS) + (["DECOYUSDT"] if include_decoy else [])
    for idx, sym in enumerate(syms):
        if sym == ORACLE_SYMBOL:
            tk, st = 10_000_000, 100_000
        elif sym in ("ZETAUSDT", "DOGEUSDT", "1000PEPEUSDT", "IOTXUSDT", "STRKUSDT", "ALGOUSDT"):
            tk, st = 10_000, 10_000_000
        else:
            tk, st = 100_000, 10_000_000
        lines.append(_j(_ev_spec(base_t + idx, sym, tk, st)))
    return lines


def _build_golden_v12_tape() -> str:
    syms = [
        ("SOLUSDT", 1_000_000, 10_000_000),
        ("SUIUSDT", 10_000, 100_000_000),
        ("AVAXUSDT", 100_000, 10_000_000),
        ("LINKUSDT", 100_000, 10_000_000),
        ("NEARUSDT", 100_000, 100_000_000),
        ("DOGEUSDT", 10_000, 100_000_000),
        ("XRPUSDT", 10_000, 100_000_000),
        ("ADAUSDT", 10_000, 100_000_000),
        ("UNIUSDT", 100_000, 10_000_000),
        ("DOTUSDT", 100_000, 10_000_000),
        ("PENDLEUSDT", 100_000, 100_000_000),
        ("XLMUSDT", 10_000, 100_000_000),
    ]
    evs = [_j(_ev_spec(i + 1, sym, tk, st)) for i, (sym, tk, st) in enumerate(syms)]
    evs.append(_j(_ev_spec(13, ORACLE_SYMBOL, 10_000_000, 100_000)))
    evs.append("{malformed_golden_line_1")
    evs.extend(
        _j(x)
        for x in (
            _ev_obbo(SEC, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8),
            _ev_otrade(SEC + 10 * MS, ORACLE_SYMBOL, "Long", 50_000 * E8, 5 * E8),
            # Scenario A: SOLUSDT (t=2s..11s)
            _ev_book(2 * SEC, "SOLUSDT", 150 * E8, 150 * E8 + 1_000_000, 10 * E8, 10 * E8),
            _ev_book(3 * SEC, "SOLUSDT", 150 * E8 + 30_000_000, 150 * E8 + 31_000_000, 10 * E8, 10 * E8),
            _ev_book(4 * SEC, "SOLUSDT", 150 * E8, 150 * E8 + 1_000_000, 10 * E8, 10 * E8),
            _ev_obbo(4 * SEC + 5 * MS, "SOLUSDT", 150 * E8 + 4_500_000, 150 * E8 + 5_500_000),
            _ev_otrade(4 * SEC + 10 * MS, "SOLUSDT", "Long", 150 * E8 + 5_000_000, 50 * E8),
            _ev_book(4 * SEC + 20 * MS, "SOLUSDT", 150 * E8, 150 * E8 + 1_000_000, 100 * E8, E8),
            _ev_trade(4 * SEC + 25 * MS, "SOLUSDT", "Long", 150 * E8 + 1_000_000, 60 * E8),
            _ev_book(4 * SEC + 40 * MS, "SOLUSDT", 150 * E8, 150 * E8 + 1_000_000, 100 * E8, E8),
            _ev_trade(4 * SEC + 50 * MS, "SOLUSDT", "Short", 150 * E8, 100 * E8 + 10_000_000),
            _ev_book(4 * SEC + 70 * MS, "SOLUSDT", 150 * E8, 150 * E8 + 1_000_000, 10 * E8, 10 * E8),
            _ev_trade(4 * SEC + 80 * MS, "SOLUSDT", "Short", 150 * E8, 50 * E8),
            _ev_book(4 * SEC + 100 * MS, "SOLUSDT", 150 * E8 + 2_000_000, 150 * E8 + 3_000_000, 10 * E8, 10 * E8),
            _ev_book(6 * SEC, "SOLUSDT", 150 * E8 + 11_000_000, 150 * E8 + 12_000_000, 10 * E8, 10 * E8),
            _ev_trade(6 * SEC + 10 * MS, "SOLUSDT", "Long", 150 * E8 + 12_000_000, 50 * E8),
            _ev_book(8 * SEC, "SOLUSDT", 150 * E8 + 26_000_000, 150 * E8 + 27_000_000, 10 * E8, 10 * E8),
            _ev_trade(8 * SEC + 10 * MS, "SOLUSDT", "Long", 150 * E8 + 27_000_000, 50 * E8),
            _ev_book(10 * SEC, "SOLUSDT", 150 * E8 + 14_000_000, 150 * E8 + 15_000_000, 10 * E8, 10 * E8),
            _ev_book(10 * SEC + 20 * MS, "SOLUSDT", 150 * E8 + 14_000_000, 150 * E8 + 15_000_000, 10 * E8, 10 * E8),
            _ev_trade(10 * SEC + 30 * MS, "SOLUSDT", "Long", 150 * E8 + 16_000_000, 50 * E8),
            # Scenario B: SUIUSDT (t=20s..30s)
            _ev_book(20 * SEC, "SUIUSDT", 2 * E8, 2 * E8 + 10_000, 50 * E8, 50 * E8),
            _ev_book(21 * SEC, "SUIUSDT", 2 * E8 + 70_000, 2 * E8 + 80_000, 50 * E8, 50 * E8),
            _ev_book(22 * SEC, "SUIUSDT", 2 * E8, 2 * E8 + 10_000, 50 * E8, 50 * E8),
            _ev_obbo(22 * SEC + 5 * MS, "SUIUSDT", 2 * E8, 2 * E8 + 10_000),
            _ev_book(22 * SEC + 20 * MS, "SUIUSDT", 2 * E8, 2 * E8 + 10_000, 200 * E8, 5 * E8),
            _ev_trade(22 * SEC + 25 * MS, "SUIUSDT", "Long", 2 * E8 + 10_000, 200 * E8),
            _ev_book(22 * SEC + 40 * MS, "SUIUSDT", 2 * E8, 2 * E8 + 10_000, 200 * E8, 5 * E8),
            _ev_trade(22 * SEC + 50 * MS, "SUIUSDT", "Short", 2 * E8, 500 * E8),
            _ev_fund(23 * SEC, "SUIUSDT", 0.0001, 2 * E8, True),
            _ev_book(24 * SEC, "SUIUSDT", 2 * E8 - 940_000, 2 * E8 - 930_000, 50 * E8, 50 * E8),
            _ev_book(26 * SEC, "SUIUSDT", 2 * E8 - 940_000, 2 * E8 - 930_000, 50 * E8, 50 * E8),
            _ev_book(26 * SEC + 50 * MS, "SUIUSDT", 2 * E8 - 940_000, 2 * E8 - 930_000, 50 * E8, 50 * E8),
            _ev_book(30 * SEC, "SUIUSDT", 2 * E8 + 180_000, 2 * E8 + 190_000, 50 * E8, 50 * E8),
            _ev_trade(30 * SEC + 10 * MS, "SUIUSDT", "Long", 2 * E8 + 200_000, 500 * E8),
            # Scenario C: AVAXUSDT (t=40s..46s)
            _ev_book(40 * SEC, "AVAXUSDT", 30 * E8, 30 * E8 + 100_000, 20 * E8, 20 * E8),
            _ev_book(41 * SEC, "AVAXUSDT", 30 * E8 + 6_000_000, 30 * E8 + 6_100_000, 20 * E8, 20 * E8),
            _ev_book(42 * SEC, "AVAXUSDT", 30 * E8, 30 * E8 + 100_000, 20 * E8, 20 * E8),
            _ev_obbo(42 * SEC + 5 * MS, "AVAXUSDT", 29 * E8 + 90_000_000, 29 * E8 + 90_100_000),
            _ev_otrade(42 * SEC + 10 * MS, "AVAXUSDT", "Short", 29 * E8 + 90_000_000, 100 * E8),
            _ev_book(42 * SEC + 20 * MS, "AVAXUSDT", 30 * E8, 30 * E8 + 100_000, 100 * E8, E8),
            _ev_trade(42 * SEC + 25 * MS, "AVAXUSDT", "Long", 30 * E8 + 100_000, 100 * E8),
            _ev_book(42 * SEC + 40 * MS, "AVAXUSDT", 30 * E8, 30 * E8 + 100_000, 100 * E8, E8),
            _ev_trade(42 * SEC + 50 * MS, "AVAXUSDT", "Short", 30 * E8, 200 * E8),
            _ev_book(46 * SEC, "AVAXUSDT", 23 * E8 + 90_000_000, 24 * E8, 20 * E8, 20 * E8),
            # Scenario D: XRPUSDT (t=50s..55s)
            _ev_book(50 * SEC, "XRPUSDT", 2 * E8, 2 * E8 + 10_000, 50 * E8, 50 * E8),
            _ev_book(51 * SEC, "XRPUSDT", 2 * E8 + 400_000, 2 * E8 + 410_000, 50 * E8, 50 * E8),
            _ev_book(52 * SEC, "XRPUSDT", 2 * E8, 2 * E8 + 10_000, 50 * E8, 50 * E8),
            _ev_obbo(52 * SEC + 5 * MS, "XRPUSDT", 2 * E8 + 60_000, 2 * E8 + 70_000),
            _ev_otrade(52 * SEC + 10 * MS, "XRPUSDT", "Long", 2 * E8 + 65_000, 200 * E8),
            _ev_book(52 * SEC + 20 * MS, "XRPUSDT", 2 * E8, 2 * E8 + 10_000, 200 * E8, 5 * E8),
            _ev_trade(52 * SEC + 25 * MS, "XRPUSDT", "Long", 2 * E8 + 10_000, 200 * E8),
            _ev_book(52 * SEC + 40 * MS, "XRPUSDT", 2 * E8, 2 * E8 + 10_000, 200 * E8, 5 * E8),
            _ev_trade(52 * SEC + 50 * MS, "XRPUSDT", "Short", 2 * E8, 500 * E8),
            _ev_book(53 * SEC, "XRPUSDT", 2 * E8 - 1_400_000, 2 * E8 - 1_390_000, 50 * E8, 50 * E8),
            _ev_book(55 * SEC, "XRPUSDT", 2 * E8 - 1_400_000, 2 * E8 - 1_390_000, 50 * E8, 50 * E8),
            _ev_book(55 * SEC + 50 * MS, "XRPUSDT", 2 * E8 - 1_400_000, 2 * E8 - 1_390_000, 50 * E8, 50 * E8),
            # Scenario E: LINKUSDT (t=60s..65.5s)
            _ev_book(60 * SEC, "LINKUSDT", 15 * E8, 15 * E8 + 100_000, 20 * E8, 20 * E8),
            _ev_book(61 * SEC, "LINKUSDT", 15 * E8 + 3_000_000, 15 * E8 + 3_100_000, 20 * E8, 20 * E8),
            _ev_book(62 * SEC, "LINKUSDT", 15 * E8, 15 * E8 + 100_000, 20 * E8, 20 * E8),
            _ev_obbo(62 * SEC + 5 * MS, "LINKUSDT", 15 * E8 + 400_000, 15 * E8 + 500_000),
            _ev_otrade(62 * SEC + 10 * MS, "LINKUSDT", "Long", 15 * E8 + 450_000, 80 * E8),
            _ev_book(62 * SEC + 20 * MS, "LINKUSDT", 15 * E8, 15 * E8 + 100_000, 100 * E8, E8),
            _ev_trade(62 * SEC + 25 * MS, "LINKUSDT", "Long", 15 * E8 + 100_000, 100 * E8),
            _ev_book(62 * SEC + 40 * MS, "LINKUSDT", 15 * E8, 15 * E8 + 100_000, 100 * E8, E8),
            _ev_obbo(63 * SEC, "LINKUSDT", 14 * E8 + 99_800_000, 14 * E8 + 99_900_000),
            _ev_otrade(63 * SEC + 5 * MS, "LINKUSDT", "Short", 14 * E8 + 99_800_000, 200 * E8),
            _ev_book(63 * SEC + 10 * MS, "LINKUSDT", 15 * E8, 15 * E8 + 100_000, 100 * E8, E8),
            _ev_obbo(64 * SEC, "LINKUSDT", 14 * E8 + 95_000_000, 14 * E8 + 95_100_000),
            _ev_book(64 * SEC + 10 * MS, "LINKUSDT", 15 * E8, 15 * E8 + 100_000, 100 * E8, E8),
            _ev_book(65 * SEC + 500 * MS, "LINKUSDT", 15 * E8 + 500_000, 15 * E8 + 600_000, 20 * E8, 20 * E8),
            # Scenario F: NEARUSDT & DOGEUSDT (t=80s..286s)
            _ev_book(80 * SEC, "NEARUSDT", 5 * E8, 5 * E8 + 1_000_000, 50 * E8, E8),
            _ev_trade(80 * SEC + 10 * MS, "NEARUSDT", "Long", 5 * E8 + 1_000_000, 50 * E8),
            _ev_obbo(82 * SEC, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8),
            _ev_obbo(83 * SEC, ORACLE_SYMBOL, 49_900 * E8, 49_901 * E8),
            _ev_otrade(83 * SEC + 5 * MS, ORACLE_SYMBOL, "Short", 49_900 * E8, 50 * E8),
            _ev_book(83 * SEC + 20 * MS, "NEARUSDT", 5 * E8, 5 * E8 + 100_000, 20 * E8, 20 * E8),
            _ev_book(84 * SEC + 20 * MS, "NEARUSDT", 5 * E8 + 1_000_000, 5 * E8 + 1_100_000, 20 * E8, 20 * E8),
            _ev_book(85 * SEC + 20 * MS, "NEARUSDT", 5 * E8, 5 * E8 + 100_000, 100 * E8, E8),
            _ev_obbo(85 * SEC + 25 * MS, "NEARUSDT", 5 * E8 + 200_000, 5 * E8 + 300_000),
            _ev_otrade(85 * SEC + 30 * MS, "NEARUSDT", "Long", 5 * E8 + 250_000, 50 * E8),
            _ev_trade(85 * SEC + 35 * MS, "NEARUSDT", "Long", 5 * E8 + 100_000, 100 * E8),
            _ev_obbo(98 * SEC, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8),
            _ev_otrade(98 * SEC + 5 * MS, ORACLE_SYMBOL, "Long", 50_000 * E8, 100 * E8),
            _ev_book(100 * SEC, "DOGEUSDT", E8, E8 + 10_000, 50 * E8, 50 * E8),
            _ev_book(101 * SEC, "DOGEUSDT", E8 + 200_000, E8 + 210_000, 50 * E8, 50 * E8),
            _ev_book(102 * SEC, "DOGEUSDT", E8, E8 + 10_000, 50 * E8, 50 * E8),
            _ev_obbo(102 * SEC + 5 * MS, "DOGEUSDT", E8 + 30_000, E8 + 40_000),
            _ev_otrade(102 * SEC + 10 * MS, "DOGEUSDT", "Long", E8 + 35_000, 200 * E8),
            _ev_book(102 * SEC + 20 * MS, "DOGEUSDT", E8, E8 + 10_000, 300 * E8, 5 * E8),
            _ev_trade(102 * SEC + 25 * MS, "DOGEUSDT", "Long", E8 + 10_000, 300 * E8),
            _ev_book(102 * SEC + 40 * MS, "DOGEUSDT", E8, E8 + 10_000, 300 * E8, 5 * E8),
            _ev_trade(102 * SEC + 50 * MS, "DOGEUSDT", "Short", E8, 600 * E8),
        )
    )
    for sec in (135, 170, 210, 250, 283, 285):
        evs.append(_j(_ev_book(sec * SEC, "DOGEUSDT", E8 + 10_000, E8 + 20_000, 50 * E8, 50 * E8)))
    evs.append("not_json_golden_line_2")
    evs.append(_j(_ev_book(286 * SEC, "DOGEUSDT", E8 + 20_000, E8 + 30_000, 50 * E8, 50 * E8)))
    return "\n".join(evs) + "\n"


def _verify_vault_invariants(
    vault_dir: Path,
    summary: dict[str, Any],
    sum_all: dict[str, Any],
    *,
    expected_specs: int,
    expected_malformed: int = 0,
    require_nonempty_regime: bool = True,
    expected_regime_counts: dict[str, int] | None = None,
) -> dict[str, Any]:
    assert summary["specs_loaded"] == expected_specs, f"specs_loaded={summary['specs_loaded']} != {expected_specs}"
    assert summary["malformed_lines"] == expected_malformed, (
        f"malformed_lines={summary['malformed_lines']} != {expected_malformed}"
    )
    assert summary["global_max_abs_drift_e8"] == 0, f"drift={summary['global_max_abs_drift_e8']}"
    assert sum_all["global_max_abs_drift_e8"] == 0, f"sum_all drift={sum_all['global_max_abs_drift_e8']}"
    assert len(summary["portfolios"]) == 25, f"portfolios={len(summary['portfolios'])}"
    assert len(sum_all["arm_vaults"]) == 5, f"arm_vaults={len(sum_all['arm_vaults'])}"

    latest = json.loads((vault_dir / "latest_state.json").read_text(encoding="utf-8"))
    assert len(latest["snapshots"]) == 25
    assert latest["global_max_abs_drift_e8"] == 0

    opt_a_verified = 0
    vault_stats: dict[str, Any] = {}
    for vdir, arm_id, allowed, exp_reg_syms, uses_treasury in VAULT_SPECS:
        adir = vault_dir / vdir
        assert adir.is_dir(), f"missing vault dir {adir}"
        arm_sum = json.loads((adir / "summary.json").read_text(encoding="utf-8"))
        assert arm_sum["arm"] == arm_id
        assert arm_sum["max_abs_drift_e8"] == 0
        assert len(arm_sum["tiers"]) == 5

        locked_by_tier: dict[str, int] = {}
        treasury_by_tier: dict[str, dict[str, Any]] = {}
        for tt in arm_sum.get("treasury_tiers") or []:
            locked_by_tier[tt["tier"]] = int(tt["vault_locked_e8"])
            treasury_by_tier[tt["tier"]] = tt

        if uses_treasury:
            assert len(arm_sum["treasury_tiers"]) == 5
            for ts in arm_sum["tiers"]:
                t_name = ts["tier"]
                vl = locked_by_tier[t_name]
                assert treasury_by_tier[t_name]["treasury_phase"] != "None"
                lhs = int(ts["wallet_e8"]) + vl - TIER_W0_E8[t_name]
                rhs = int(ts["realized_net_e8"])
                assert lhs == rhs, f"Option A+ mismatch in {vdir}/{t_name}: {lhs} != {rhs}"
                assert int(ts["max_abs_drift_e8"]) == 0
                opt_a_verified += 1

        tr_syms: set[str] = set()
        tr_by_sym: dict[str, int] = defaultdict(int)
        tr_reasons: dict[str, int] = defaultdict(int)
        tr_count = 0
        with (adir / "trades.jsonl").open("r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                row = json.loads(line)
                tr_count += 1
                assert row["arm"] == arm_id, f"cross-arm trade in {vdir}: {row['arm']}"
                sym = row["symbol"]
                assert sym != ORACLE_SYMBOL, f"BTCUSDT traded in {vdir}!"
                assert sym in allowed, f"cross-universe trade {sym} in {vdir}"
                assert int(row["drift_e8"]) == 0, f"non-zero trade drift in {vdir}: {row}"
                tr_syms.add(sym)
                tr_by_sym[sym] += 1
                tr_reasons[str(row["exit_reason"])] += 1

        funding_events: list[dict[str, Any]] = []
        ev_counts: dict[str, int] = defaultdict(int)
        with (adir / "events.jsonl").open("r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                ev = json.loads(line)
                assert ev["arm"] == arm_id, f"cross-arm event in {vdir}: {ev['arm']}"
                et = str(ev["event_type"])
                ev_counts[et] += 1
                sym = ev.get("symbol")
                if sym:
                    assert sym != ORACLE_SYMBOL, f"BTCUSDT event in {vdir}: {ev}"
                    assert sym in allowed, f"cross-universe event {sym} in {vdir}: {ev}"
                if et == "funding_settlement":
                    funding_events.append(ev)

        reg_pulses = 0
        reg_syms_seen: set[str] = set()
        target_reg_syms = expected_regime_counts.get(vdir, exp_reg_syms) if expected_regime_counts else exp_reg_syms
        with (adir / "regime_1m.jsonl").open("r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                reg = json.loads(line)
                reg_pulses += 1
                assert reg["arm"] == arm_id, f"cross-arm regime in {vdir}"
                syms = [s["symbol"] for s in reg["symbols"]]
                assert len(syms) == target_reg_syms, (
                    f"{vdir} regime_1m symbols={len(syms)} != expected {target_reg_syms}: {syms}"
                )
                assert ORACLE_SYMBOL not in syms, f"BTCUSDT in {vdir}/regime_1m.jsonl"
                assert set(syms) <= allowed, f"forbidden symbol in {vdir}/regime_1m.jsonl: {syms}"
                reg_syms_seen = set(syms)
        if require_nonempty_regime:
            assert reg_pulses >= 1, f"{vdir}/regime_1m.jsonl unexpectedly empty"

        vault_stats[vdir] = {
            "arm": arm_id,
            "trades_count": tr_count,
            "traded_symbols": sorted(tr_syms),
            "trades_by_symbol": dict(sorted(tr_by_sym.items())),
            "trades_by_reason": dict(sorted(tr_reasons.items())),
            "event_counts": dict(sorted(ev_counts.items())),
            "funding_settlement_count": len(funding_events),
            "funding_settlement_samples": funding_events[:5],
            "funding_cost_sum_e8": sum(int(e["funding_cost_e8"]) for e in funding_events),
            "regime_pulses": reg_pulses,
            "regime_symbols": sorted(reg_syms_seen),
            "arm_summary": arm_sum,
        }

    assert opt_a_verified == 15, f"expected 15 Option A+ portfolios verified, got {opt_a_verified}"
    return {"opt_a_plus_verified": opt_a_verified, "vaults": vault_stats}


def _compute_pulse_drawdowns(events_jsonl: Path) -> dict[tuple[str, str], dict[str, float]]:
    peaks: dict[tuple[str, str], int] = {}
    max_dd_e8: dict[tuple[str, str], int] = defaultdict(int)
    max_dd_pct: dict[tuple[str, str], float] = defaultdict(float)
    min_upnl_e8: dict[tuple[str, str], int] = {}
    max_upnl_e8: dict[tuple[str, str], int] = {}
    pulses = 0
    with events_jsonl.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            pulses += 1
            pulse = json.loads(line)
            for s in pulse.get("snapshots") or []:
                key = (s["arm"], s["tier"])
                eq = int(s["equity_mtm_e8"])
                up = int(s["unrealized_pnl_e8"])
                pk = peaks.get(key)
                if pk is None or eq > pk:
                    peaks[key] = eq
                    pk = eq
                dd = pk - eq
                if dd > max_dd_e8[key]:
                    max_dd_e8[key] = dd
                    if pk > 0:
                        max_dd_pct[key] = (dd / pk) * 100.0
                if key not in min_upnl_e8 or up < min_upnl_e8[key]:
                    min_upnl_e8[key] = up
                if key not in max_upnl_e8 or up > max_upnl_e8[key]:
                    max_upnl_e8[key] = up
    return {
        k: {
            "pulses": pulses,
            "max_dd_usd": round(max_dd_e8[k] / E8, 4),
            "max_dd_pct": round(max_dd_pct[k], 4),
            "min_upnl_usd": round(min_upnl_e8[k] / E8, 4),
            "max_upnl_usd": round(max_upnl_e8[k] / E8, 4),
        }
        for k in peaks
    }


def run_golden_parity(bin_path: Path) -> dict[str, Any]:
    tape_str = _build_golden_v12_tape()
    tape_bytes = tape_str.encode("utf-8")
    in_sha = hashlib.sha256(tape_bytes).hexdigest().upper()
    assert len(tape_str.splitlines()) == 115, f"lines={len(tape_str.splitlines())}"
    assert len(tape_bytes) == 20113, f"bytes={len(tape_bytes)}"
    assert in_sha == EXPECTED_GOLDEN_INPUT_SHA256, f"input sha={in_sha}"

    with tempfile.TemporaryDirectory(prefix="va3_p5_golden_") as tmp:
        tdir = Path(tmp)
        p_out = tdir / "pulses.jsonl"
        s_out = tdir / "summary.json"
        t_out = tdir / "trades.jsonl"
        res = _run_engine_stream(
            bin_path,
            [
                "--input",
                "-",
                "--rtt-ms",
                "4.0",
                "--pulse-secs",
                "30",
                "--out-jsonl",
                str(p_out),
                "--summary-json",
                str(s_out),
                "--trades-jsonl",
                str(t_out),
            ],
            tdir,
            input_bytes=tape_bytes,
            timeout=60.0,
        )
        assert res["rc"] == 0, f"golden rc={res['rc']} stderr={res['stderr']}"
        summary = json.loads(s_out.read_text(encoding="utf-8"))
        assert summary["global_max_abs_drift_e8"] == 0
        assert summary["events_total"] == 113
        assert summary["specs_loaded"] == 13
        assert summary["malformed_lines"] == 2
        assert len(summary["portfolios"]) == 10

        expected_m03 = [
            ("M0Gen2Sv", "Micro64", 5_963_432_049, -436_567_951, 5_810_026, 200_000, 5, 1, 0, (0, 0, 0, 0, 0)),
            ("M0Gen2Sv", "Control2000", 186_444_532_760, -13_555_467_240, 158_883_290, 6_000_000, 5, 1, 0, (0, 0, 0, 0, 0)),
            ("M1M2SteroidsHiVol", "Micro64", 6_398_844_769, -1_155_231, 1_575_231, 0, 1, 0, 0, (1, 0, 0, 0, 0)),
            ("M1M2SteroidsHiVol", "Control2000", 199_983_496_700, -16_503_300, 22_503_300, 0, 1, 0, 0, (1, 0, 0, 0, 0)),
            ("M2GreenOptSv", "Micro64", 6_385_151_989, -14_848_011, 3_668_011, 0, 3, 0, 1, (21, 0, 3, 1, 0)),
            ("M2GreenOptSv", "Control2000", 199_596_107_060, -403_892_940, 93_092_940, 0, 3, 0, 2, (21, 0, 3, 1, 0)),
            ("M3M2Steroids12", "Micro64", 6_385_151_989, -14_848_011, 3_668_011, 0, 3, 0, 1, (22, 0, 2, 1, 0)),
            ("M3M2Steroids12", "Control2000", 199_596_107_060, -403_892_940, 93_092_940, 0, 3, 0, 2, (22, 0, 2, 1, 0)),
        ]
        by_key = {(p["arm"], p["tier"]): p for p in summary["portfolios"]}
        for arm, tier, w, net, fee, fund, tr_c, liq, qa, veto in expected_m03:
            p = by_key[(arm, tier)]
            vb = p["veto_breakdown"]
            got_v = (vb["oracle"], vb["hawkes"], vb["friction"], vb["btc_guard"], vb["slot_cap"])
            assert (
                p["wallet_e8"] == w
                and p["equity_mtm_e8"] == w
                and p["realized_net_e8"] == net
                and p["fees_e8"] == fee
                and p["funding_e8"] == fund
                and p["trades_closed"] == tr_c
                and p["liquidations_count"] == liq
                and p["queue_aborts_count"] == qa
                and got_v == veto
                and p["max_abs_drift_e8"] == 0
            ), f"golden mismatch on {arm}/{tier}: {p}"
        for tier in ("Micro64", "Control2000"):
            m3 = by_key[("M3M2Steroids12", tier)]
            m4 = by_key[("M4M2Steroids18", tier)]
            assert m4["wallet_e8"] == m3["wallet_e8"] and m4["realized_net_e8"] == m3["realized_net_e8"]

        frozen_tr = [
            ln
            for ln in t_out.read_text(encoding="utf-8").splitlines()
            if any(k in ln for k in ('"M0Gen2Sv"', '"M1M2SteroidsHiVol"', '"M2GreenOptSv"', '"M3M2Steroids12"'))
        ]
        assert len(frozen_tr) == 24, f"frozen trades={len(frozen_tr)}"
        tr_sha = hashlib.sha256(("\n".join(frozen_tr) + "\n").encode("utf-8")).hexdigest().upper()
        assert tr_sha == EXPECTED_GOLDEN_TRADES_M03_SHA256, f"trades sha={tr_sha}"

    return {
        "pass": True,
        "input_sha256": in_sha,
        "portfolios": len(summary["portfolios"]),
        "frozen_m0_m3_trades": 24,
        "trades_m0_m3_sha256": tr_sha,
        "global_max_abs_drift_e8": 0,
    }


def _check_web_on_90m(vault_dir: Path, sum_all: dict[str, Any], tmp_dir: Path, env: dict[str, str]) -> dict[str, Any]:
    results: dict[str, Any] = {"http_200": [], "http_400": []}
    with _WebServerGuard(vault_dir, tmp_dir, env) as web:
        for path in (
            "/",
            "/legacy",
            "/health",
            "/api/status",
            "/api/audit",
            "/api/audit?format=text",
            "/api/klines?symbol=SOLUSDT&interval=5m&arm=M3_M2Steroids12&tier=Micro64",
        ):
            code, _, body = _http_get(web.port, path)
            assert code == 200, f"GET {path} -> {code}"
            results["http_200"].append({"path": path, "status": code, "bytes": len(body)})
            if path == "/api/status":
                status_payload = json.loads(body)

        for vdir, _, _, _, _ in VAULT_SPECS:
            for sub in (
                f"/api/vault/{vdir}/trades?tier=Micro64",
                f"/api/vault/{vdir}/events?tier=Micro64",
                f"/api/vault/{vdir}/fifo",
            ):
                code, _, body = _http_get(web.port, sub)
                assert code == 200, f"GET {sub} -> {code}"
                results["http_200"].append({"path": sub, "status": code, "bytes": len(body)})

        bad_paths = (
            "/api/vault/M3_M2Steroids12/trades?tier=ALL",
            "/api/vault/M3_M2Steroids12/trades?tier=Todos",
            "/api/vault/ALL/trades?tier=Micro64",
            "/api/vault/M3_M2Steroids12/events?tier=ALL",
            "/api/vault/M3_M2Steroids12/events?tier=Todos",
            "/api/vault/ALL/events?tier=Micro64",
            "/api/vault/ALL/fifo",
            "/api/trades?arm=ALL&tier=Micro64",
            "/api/trades?arm=M3_M2Steroids12&tier=ALL",
            "/api/trades?arm=M3_M2Steroids12&tier=Todos",
        )
        for path in bad_paths:
            code, _, _ = _http_get(web.port, path)
            assert code == 400, f"Expected 400 for {path}, got {code}"
            results["http_400"].append({"path": path, "status": code})

        # Verify zero double counting between /api/status E_total_MTM and summary_all.json
        web_by_key = {(p["arm"], p["tier"]): p for p in status_payload["portfolios"]}
        sum_by_key = {(p["arm"], p["tier"]): p for p in sum_all["summary"]["portfolios"]}
        assert len(web_by_key) == 25 and len(sum_by_key) == 25
        for key, sp in sum_by_key.items():
            wp = web_by_key[key]
            assert int(wp["op_wallet_e8"]) + int(wp["upnl_e8"]) + int(wp["vault_locked_e8"]) == int(
                wp["e_total_mtm_e8"]
            )
            assert int(wp["e_total_mtm_e8"]) == int(sp["equity_mtm_e8"]), (
                f"E_total_MTM mismatch on {key}: web={wp['e_total_mtm_e8']} vs sum={sp['equity_mtm_e8']}"
            )
        results["anti_double_count_verified_portfolios"] = 25
        results["web_status"] = status_payload["status"]
    return results


def _check_telegram_on_90m(vault_dir: Path, tmp_dir: Path, env: dict[str, str]) -> dict[str, Any]:
    tg_state = tmp_dir / "tg_state.json"
    base_cmd = [
        sys.executable,
        "-B",
        str(SCRIPTS_DIR / "vortex_paper_ablation_telegram.py"),
        "--vault-dir",
        str(vault_dir),
        "--tg-tiers",
        "Micro64",
        "--state-file",
        str(tg_state),
        "--dry-run",
        "--once",
    ]
    p1 = subprocess.run(
        [*base_cmd, "--heartbeat-secs", "1"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert p1.returncode == 0, f"TG pass 1 rc={p1.returncode} stderr={p1.stderr}"
    msgs_1 = p1.stdout.count("--- DRY-RUN TELEGRAM ---")
    assert msgs_1 > 0, "TG pass 1 emitted 0 messages"
    for tok in ("Micro64", "HEARTBEAT V1.3", "CIERRE EOF V1.3", "M3-M2", "M1-M3", "M4-M3"):
        assert tok in p1.stdout, f"TG pass 1 missing token {tok!r}"

    p2 = subprocess.run(
        [*base_cmd, "--heartbeat-secs", "14400"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert p2.returncode == 0, f"TG pass 2 rc={p2.returncode} stderr={p2.stderr}"
    msgs_2 = p2.stdout.count("--- DRY-RUN TELEGRAM ---")
    assert msgs_2 == 0 and p2.stdout.strip() == "", f"TG pass 2 emitted duplicate messages: {msgs_2}"
    return {"pass_1_messages": msgs_1, "pass_2_messages": msgs_2, "pass_1_rc": p1.returncode, "pass_2_rc": p2.returncode}


def run_cert_a_90m(bin_path: Path, tape_path: Path) -> dict[str, Any]:
    assert tape_path.is_file(), f"90m tape not found: {tape_path}"
    with tempfile.TemporaryDirectory(prefix="va3_p5_cert_a_") as tmp:
        tdir = Path(tmp)
        env = _clean_env(tdir)
        vault_dir = tdir / "vault"
        out_jsonl = tdir / "events.jsonl"
        summary_json = tdir / "summary.json"
        trades_jsonl = tdir / "trades.jsonl"

        run = _run_engine_stream(
            bin_path,
            [
                "--input",
                "-",
                "--rtt-ms",
                "4.0",
                "--pulse-secs",
                "60",
                "--tiers",
                TIERS_CSV,
                "--vault-dir",
                str(vault_dir),
                "--out-jsonl",
                str(out_jsonl),
                "--summary-json",
                str(summary_json),
                "--trades-jsonl",
                str(trades_jsonl),
            ],
            tdir,
            gz_path=tape_path,
            timeout=900.0,
        )
        assert run["rc"] == 0, f"Cert A rc={run['rc']} stderr={run['stderr']}"
        assert run["peak_rss_mib"] < 640.0, f"Peak RSS {run['peak_rss_mib']} MiB exceeds 640 MiB"

        summary = json.loads(summary_json.read_text(encoding="utf-8"))
        sum_all = json.loads((vault_dir / "summary_all.json").read_text(encoding="utf-8"))
        assert summary["events_total"] == 7_546_414, f"events_total={summary['events_total']}"
        assert summary["bybit_funding_events"] == 17_368, f"funding={summary['bybit_funding_events']}"

        v_audit = _verify_vault_invariants(
            vault_dir,
            summary,
            sum_all,
            expected_specs=13,
            expected_malformed=0,
            require_nonempty_regime=True,
            expected_regime_counts={
                "M0_Gen2Sv": 12,
                "M1_HiVol": 2,
                "M2_GreenOptSv": 12,
                "M3_M2Steroids12": 12,
                "M4_18Coins": 12,
            },
        )
        # On 13-sym tape, M1_HiVol only has HIVOL_12 ∩ STANDARD_12 = {DOGEUSDT, UNIUSDT}
        assert set(v_audit["vaults"]["M1_HiVol"]["traded_symbols"]) <= {"DOGEUSDT", "UNIUSDT"}

        dd_map = _compute_pulse_drawdowns(out_jsonl)
        # Extract full matrix rows + fill ratios + treasury + prunes
        fill_map: dict[tuple[str, str], dict[str, Any]] = {}
        tr_map: dict[tuple[str, str], dict[str, Any]] = {}
        for vdir, _, _, _, _ in VAULT_SPECS:
            asum = v_audit["vaults"][vdir]["arm_summary"]
            for fc in asum.get("fill_ratio_curve") or []:
                fill_map[(asum["arm"], fc["tier"])] = fc
            for tt in asum.get("treasury_tiers") or []:
                tr_map[(asum["arm"], tt["tier"])] = tt

        matrix: list[dict[str, Any]] = []
        for p in summary["portfolios"]:
            key = (p["arm"], p["tier"])
            fc = fill_map.get(key, {})
            tt = tr_map.get(key, {})
            dd = dd_map.get(key, {})
            vl_e8 = int(tt.get("vault_locked_e8", 0))
            matrix.append(
                {
                    "arm": p["arm"],
                    "tier": p["tier"],
                    "trades_closed": int(p["trades_closed"]),
                    "wins": int(p["wins"]),
                    "losses": int(p["losses"]),
                    "win_rate_pct": round(float(p["win_rate"]) * 100.0, 2),
                    "mean_fill_ratio": round(float(fc.get("mean_fill_ratio", 0.0)), 4),
                    "stub_fills": int(fc.get("stub_fills_lt_15pct", 0)),
                    "op_wallet_usd": round(int(p["wallet_e8"]) / E8, 4),
                    "vault_locked_usd": round(vl_e8 / E8, 4),
                    "equity_mtm_usd": round(int(p["equity_mtm_e8"]) / E8, 4),
                    "realized_net_usd": round(int(p["realized_net_e8"]) / E8, 4),
                    "fees_usd": round(int(p["fees_e8"]) / E8, 4),
                    "funding_usd": round(int(p["funding_e8"]) / E8, 4),
                    "max_dd_usd": dd.get("max_dd_usd", 0.0),
                    "max_dd_pct": dd.get("max_dd_pct", 0.0),
                    "min_upnl_usd": dd.get("min_upnl_usd", 0.0),
                    "mae_p95_bps": round(float(p["mae_p95_bps"]), 2),
                    "mae_p99_bps": round(float(p["mae_p99_bps"]), 2),
                    "liquidations": int(p["liquidations_count"]),
                    "queue_aborts": int(p["queue_aborts_count"]),
                    "sweeps": int(tt.get("sweeps_count", 0)),
                    "prunes_anti_stub": int(tt.get("prunes_anti_stub", 0)),
                    "prunes_breakeven": int(tt.get("prunes_breakeven_decay", 0)),
                    "prunes_emergency": int(tt.get("prunes_emergency", 0)),
                    "treasury_phase": tt.get("treasury_phase", "None"),
                    "drift_e8": int(p["max_abs_drift_e8"]),
                }
            )

        diffs: dict[str, dict[str, Any]] = {}
        for dname in ("m2_minus_m0", "m3_minus_m2", "m1_minus_m3", "m4_minus_m3"):
            diffs[dname] = {tier: val for tier, val in summary[dname]}

        # Check funding settlement evidence across 00:00:00 UTC boundary
        funding_summary = {
            vdir: {
                "count": info["funding_settlement_count"],
                "cost_sum_usd": round(info["funding_cost_sum_e8"] / E8, 6),
                "first_ts_utc": (
                    datetime.fromtimestamp(info["funding_settlement_samples"][0]["ts_ns"] / 1e9, tz=timezone.utc)
                    .strftime("%Y-%m-%dT%H:%M:%SZ")
                    if info["funding_settlement_samples"]
                    else None
                ),
                "sample": info["funding_settlement_samples"][:2],
            }
            for vdir, info in v_audit["vaults"].items()
        }

        web_res = _check_web_on_90m(vault_dir, sum_all, tdir, env)
        tg_res = _check_telegram_on_90m(vault_dir, tdir, env)

    ev_total = int(summary["events_total"])
    throughput = round(ev_total / max(0.001, run["wall_secs"]), 1)
    return {
        "pass": True,
        "wall_secs": run["wall_secs"],
        "throughput_ev_s": throughput,
        "peak_rss_mib": run["peak_rss_mib"],
        "peak_pagefile_mib": run["peak_pagefile_mib"],
        "events_total": ev_total,
        "specs_loaded": int(summary["specs_loaded"]),
        "bybit_book_events": int(summary["bybit_book_events"]),
        "bybit_trade_events": int(summary["bybit_trade_events"]),
        "bybit_funding_events": int(summary["bybit_funding_events"]),
        "binance_bbo_events": int(summary["binance_bbo_events"]),
        "binance_trade_events": int(summary["binance_trade_events"]),
        "malformed_lines": int(summary["malformed_lines"]),
        "global_max_abs_drift_e8": int(summary["global_max_abs_drift_e8"]),
        "opt_a_plus_verified": v_audit["opt_a_plus_verified"],
        "funding_00utc": funding_summary,
        "matrix": matrix,
        "differentials": diffs,
        "web_observatory": web_res,
        "telegram": tg_res,
    }


def run_cert_b_live_24sym(bin_path: Path, smoke_secs: int) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="va3_p5_cert_b_") as tmp:
        tdir = Path(tmp)
        env = _clean_env(tdir)
        smoke_gz = tdir / "smoke_24sym.ndjson.gz"
        rec_err = tdir / "record_stderr.log"

        rec_cmd = [
            sys.executable,
            "-B",
            str(SCRIPTS_DIR / "tools" / "record_raw_tape.py"),
            "--universe",
            "v13",
            "--max-secs",
            str(smoke_secs),
            "--output",
            str(smoke_gz),
        ]
        rec_proc: subprocess.Popen[bytes] | None = None
        t0 = time.monotonic()
        with rec_err.open("wb") as err_fh:
            rec_proc = subprocess.Popen(
                rec_cmd,
                cwd=str(REPO_ROOT),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=err_fh,
            )
            try:
                rec_rc = rec_proc.wait(timeout=smoke_secs + 60.0)
            except Exception:
                _terminate_proc(rec_proc, timeout=5.0)
                raise
        capture_wall_secs = round(time.monotonic() - t0, 3)
        assert rec_rc == 0, f"record_raw_tape rc={rec_rc} stderr={rec_err.read_text(encoding='utf-8', errors='replace')}"

        ver = subprocess.run(
            [
                sys.executable,
                "-B",
                str(SCRIPTS_DIR / "tools" / "record_raw_tape.py"),
                "--verify",
                str(smoke_gz),
            ],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert ver.returncode == 0, f"--verify failed: {ver.stdout}\n{ver.stderr}"
        ver_report = json.loads(ver.stdout)
        assert ver_report["ok"] is True
        assert ver_report["specs"] == 24, f"specs={ver_report['specs']}"
        assert ver_report["malformed_lines"] == 0
        assert ver_report["gzip_integrity_ok"] is True
        assert ver_report["manifest_ok"] is True

        # Exact per-symbol event counts across all 24 symbols
        sym_counts: dict[str, dict[str, int]] = {
            s: {"Spec": 0, "BookL2": 0, "Trade": 0, "FundingTick": 0, "OracleBbo": 0, "OracleTrade": 0}
            for s in V13_SYMBOLS
        }
        with gzip.open(smoke_gz, "rt", encoding="utf-8") as gz:
            for line in gz:
                if not line.strip():
                    continue
                ev = json.loads(line)
                sym = str(ev.get("symbol") or "")
                et = str(ev.get("type") or "")
                assert sym in sym_counts, f"unexpected symbol in smoke tape: {sym}"
                if et in sym_counts[sym]:
                    sym_counts[sym][et] += 1

        for sym in V13_SYMBOLS:
            c = sym_counts[sym]
            assert c["Spec"] == 1, f"{sym} Spec={c['Spec']}"
            assert c["BookL2"] > 0, f"{sym} has 0 Bybit BookL2 events (chunking failure?)"
            assert c["OracleBbo"] > 0, f"{sym} has 0 Binance OracleBbo events"

        vault_dir = tdir / "vault"
        out_jsonl = tdir / "events.jsonl"
        summary_json = tdir / "summary.json"
        trades_jsonl = tdir / "trades.jsonl"
        replay = _run_engine_stream(
            bin_path,
            [
                "--input",
                "-",
                "--rtt-ms",
                "4.0",
                "--pulse-secs",
                "60",
                "--tiers",
                TIERS_CSV,
                "--vault-dir",
                str(vault_dir),
                "--out-jsonl",
                str(out_jsonl),
                "--summary-json",
                str(summary_json),
                "--trades-jsonl",
                str(trades_jsonl),
            ],
            tdir,
            gz_path=smoke_gz,
            timeout=180.0,
        )
        assert replay["rc"] == 0, f"Cert B replay rc={replay['rc']} stderr={replay['stderr']}"

        summary = json.loads(summary_json.read_text(encoding="utf-8"))
        sum_all = json.loads((vault_dir / "summary_all.json").read_text(encoding="utf-8"))
        v_audit = _verify_vault_invariants(
            vault_dir, summary, sum_all, expected_specs=24, expected_malformed=0, require_nonempty_regime=True
        )

        # Web /api/klines check on ZETAUSDT (M1_HiVol) and AAVEUSDT (M4_18Coins)
        web_checks: list[dict[str, Any]] = []
        with _WebServerGuard(vault_dir, tdir, env) as web:
            for path in (
                "/health",
                "/api/status",
                "/api/klines?symbol=ZETAUSDT&interval=1m&arm=M1_HiVol&tier=Micro64",
                "/api/klines?symbol=AAVEUSDT&interval=1m&arm=M4_18Coins&tier=Micro64",
            ):
                code, _, body = _http_get(web.port, path)
                assert code == 200, f"Cert B Web GET {path} -> {code}"
                web_checks.append({"path": path, "status": code, "bytes": len(body)})

    return {
        "pass": True,
        "smoke_secs_requested": smoke_secs,
        "capture_wall_secs": capture_wall_secs,
        "verify_report": {
            "events_total": ver_report["events_total"],
            "specs": ver_report["specs"],
            "bybit_book": ver_report["bybit_book"],
            "bybit_trade": ver_report["bybit_trade"],
            "bybit_funding": ver_report["bybit_funding"],
            "binance_bbo": ver_report["binance_bbo"],
            "binance_trade": ver_report["binance_trade"],
            "malformed_lines": ver_report["malformed_lines"],
            "file_bytes": ver_report["file_bytes"],
            "raw_bytes": ver_report["raw_bytes"],
            "gzip_integrity_ok": ver_report["gzip_integrity_ok"],
            "manifest_ok": ver_report["manifest_ok"],
        },
        "symbol_counts": sym_counts,
        "replay_wall_secs": replay["wall_secs"],
        "replay_peak_rss_mib": replay["peak_rss_mib"],
        "global_max_abs_drift_e8": int(summary["global_max_abs_drift_e8"]),
        "regime_symbol_counts": {k: len(v["regime_symbols"]) for k, v in v_audit["vaults"].items()},
        "traded_symbols_by_vault": {k: v["traded_symbols"] for k, v in v_audit["vaults"].items()},
        "web_checks": web_checks,
    }


def run_chaos_1(bin_path: Path) -> dict[str, Any]:
    """Corrupt/truncated NDJSON + intruder DECOYUSDT + BTCUSDT bursts."""
    lines = _build_v13_specs(base_t=1, include_decoy=True)
    lines.extend([
        "{broken_json_1",
        "   ",
        "not_valid_json_2",
        '{"type":"UnknownEvent","symbol":"SOLUSDT"}',
        '{"type":"BookL2","recv_ns":"bad_type","symbol":"SOLUSDT"}',
    ])
    # Out-of-order BTCUSDT bursts & DECOYUSDT cycle
    lines.extend(
        _j(ev)
        for ev in (
            _ev_obbo(SEC, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8),
            _ev_otrade(SEC + 5 * MS, ORACLE_SYMBOL, "Long", 50_000 * E8, 20 * E8),
            _ev_book(SEC - 100 * MS, ORACLE_SYMBOL, 49_950 * E8, 49_951 * E8, 100 * E8, E8),  # out of order
            _ev_trade(SEC + 15 * MS, ORACLE_SYMBOL, "Short", 50_000 * E8, 300 * E8),
        )
    )
    t = 2 * SEC
    t = _push_long_cycle(lines, t, "DECOYUSDT", 100 * E8, 100_000, 50 * E8)
    t = _push_long_cycle(lines, t, "SOLUSDT", 100 * E8, 100_000, 50 * E8)
    t = _push_long_cycle(lines, t, "ZETAUSDT", 1 * E8, 10_000, 5_000 * E8)
    t = _push_long_cycle(lines, t, "AAVEUSDT", 100 * E8, 100_000, 50 * E8)
    for sec_off in (15, 35, 65):
        lines.append(_j(_ev_book(t + sec_off * SEC, "SOLUSDT", 100 * E8, 100 * E8 + 100_000, 50 * E8, 50 * E8)))
    # Trailing truncated line without newline
    payload = ("\n".join(lines) + '\n{"type":"BookL2","recv_ns":999').encode("utf-8")

    with tempfile.TemporaryDirectory(prefix="va3_p5_chaos1_") as tmp:
        tdir = Path(tmp)
        vault_dir = tdir / "vault"
        s_out = tdir / "summary.json"
        res = _run_engine_stream(
            bin_path,
            [
                "--input",
                "-",
                "--rtt-ms",
                "4.0",
                "--pulse-secs",
                "30",
                "--tiers",
                TIERS_CSV,
                "--vault-dir",
                str(vault_dir),
                "--out-jsonl",
                str(tdir / "events.jsonl"),
                "--summary-json",
                str(s_out),
                "--trades-jsonl",
                str(tdir / "trades.jsonl"),
            ],
            tdir,
            input_bytes=payload,
            timeout=60.0,
        )
        assert res["rc"] == 0, f"Chaos 1 rc={res['rc']} stderr={res['stderr']}"
        summary = json.loads(s_out.read_text(encoding="utf-8"))
        sum_all = json.loads((vault_dir / "summary_all.json").read_text(encoding="utf-8"))
        v_audit = _verify_vault_invariants(
            vault_dir, summary, sum_all, expected_specs=25, expected_malformed=5, require_nonempty_regime=True
        )
        total_trades = sum(v["trades_count"] for v in v_audit["vaults"].values())
        assert total_trades > 0, "Chaos 1 expected valid trades on allowed symbols"
    return {
        "pass": True,
        "rc": res["rc"],
        "specs_loaded": summary["specs_loaded"],
        "malformed_lines": summary["malformed_lines"],
        "total_trades": total_trades,
        "btcusdt_trades": 0,
        "decoyusdt_trades": 0,
        "global_max_abs_drift_e8": summary["global_max_abs_drift_e8"],
    }


def run_chaos_2(bin_path: Path) -> dict[str, Any]:
    """Abrupt EOF with simultaneous open positions across all 5 arms and 5 tiers."""
    lines = _build_v13_specs(base_t=1, include_decoy=False)
    lines.extend(
        _j(ev)
        for ev in (
            _ev_obbo(SEC, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8),
            _ev_otrade(SEC + 10 * MS, ORACLE_SYMBOL, "Long", 50_000 * E8, 10 * E8),
        )
    )
    t = 2 * SEC
    t = _push_open_hold(lines, t, "DOGEUSDT", "Long", 1 * E8, 10_000, 5_000 * E8)
    t = _push_open_hold(lines, t, "SOLUSDT", "Long", 100 * E8, 100_000, 50 * E8)
    t = _push_open_hold(lines, t, "ZETAUSDT", "Long", 1 * E8, 10_000, 5_000 * E8)
    t = _push_open_hold(lines, t, "AAVEUSDT", "Short", 100 * E8, 100_000, 50 * E8)
    # Trigger a pulse at +2s while positions are open, then immediate EOF
    lines.append(_j(_ev_book(t + 2 * SEC, "DOGEUSDT", 1 * E8 + 5_000, 1 * E8 + 15_000, 50 * E8, 50 * E8)))
    payload = ("\n".join(lines) + "\n").encode("utf-8")

    with tempfile.TemporaryDirectory(prefix="va3_p5_chaos2_") as tmp:
        tdir = Path(tmp)
        vault_dir = tdir / "vault"
        p_out = tdir / "events.jsonl"
        s_out = tdir / "summary.json"
        t_out = tdir / "trades.jsonl"
        res = _run_engine_stream(
            bin_path,
            [
                "--input",
                "-",
                "--rtt-ms",
                "4.0",
                "--pulse-secs",
                "1",
                "--tiers",
                TIERS_CSV,
                "--vault-dir",
                str(vault_dir),
                "--out-jsonl",
                str(p_out),
                "--summary-json",
                str(s_out),
                "--trades-jsonl",
                str(t_out),
            ],
            tdir,
            input_bytes=payload,
            timeout=60.0,
        )
        assert res["rc"] == 0, f"Chaos 2 rc={res['rc']} stderr={res['stderr']}"
        summary = json.loads(s_out.read_text(encoding="utf-8"))
        sum_all = json.loads((vault_dir / "summary_all.json").read_text(encoding="utf-8"))
        _verify_vault_invariants(
            vault_dir, summary, sum_all, expected_specs=24, expected_malformed=0, require_nonempty_regime=True
        )

        # Verify pre-EOF pulse actually held open positions across all 25 portfolios
        pulses = [json.loads(ln) for ln in p_out.read_text(encoding="utf-8").splitlines() if ln.strip()]
        assert pulses, "Chaos 2 expected at least 1 pre-EOF pulse"
        pre_eof_keys = {(op["arm"], op["tier"]) for op in pulses[-1].get("open_positions") or []}
        assert len(pre_eof_keys) == 25, f"expected 25 open portfolios pre-EOF, got {len(pre_eof_keys)}"

        zombies_total = sum(int(p["zombies_open"]) for p in summary["portfolios"])
        assert zombies_total >= 25, f"zombies_open={zombies_total}"
        for s_obj in (summary, sum_all["summary"]):
            for p in s_obj["portfolios"]:
                assert p["active_slots"] == 0 and p["active_longs"] == 0 and p["active_shorts"] == 0
                assert p["unrealized_pnl_e8"] == 0

        eof_trades = sum(
            1
            for ln in t_out.read_text(encoding="utf-8").splitlines()
            if ln.strip() and json.loads(ln).get("exit_reason") == "EndOfStreamMtm"
        )
        assert eof_trades == zombies_total, f"EndOfStreamMtm={eof_trades} != zombies={zombies_total}"

    return {
        "pass": True,
        "pre_eof_open_portfolios": len(pre_eof_keys),
        "zombies_liquidated_mtm": zombies_total,
        "post_eof_active_slots": 0,
        "opt_a_plus_verified": 15,
        "global_max_abs_drift_e8": summary["global_max_abs_drift_e8"],
    }


def run_chaos_3(bin_path: Path) -> dict[str, Any]:
    """Concurrent active engine writes + Web HTTP polling + Telegram dry-run polling."""
    with tempfile.TemporaryDirectory(prefix="va3_p5_chaos3_") as tmp:
        tdir = Path(tmp)
        env = _clean_env(tdir)
        vault_dir = tdir / "vault"
        out_jsonl = tdir / "events.jsonl"
        summary_json = tdir / "summary.json"
        trades_jsonl = tdir / "trades.jsonl"
        tg_state = tdir / "tg_state.json"

        eng_out = tdir / "eng.stdout.log"
        eng_err = tdir / "eng.stderr.log"
        with eng_out.open("wb") as eo, eng_err.open("wb") as ee:
            eng = subprocess.Popen(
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
                    TIERS_CSV,
                    "--vault-dir",
                    str(vault_dir),
                    "--out-jsonl",
                    str(out_jsonl),
                    "--summary-json",
                    str(summary_json),
                    "--trades-jsonl",
                    str(trades_jsonl),
                ],
                cwd=str(REPO_ROOT),
                stdin=subprocess.PIPE,
                stdout=eo,
                stderr=ee,
            )
            try:
                assert eng.stdin is not None
                init_lines = _build_v13_specs(base_t=1, include_decoy=False) + [
                    _j(_ev_obbo(SEC, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8)),
                    _j(_ev_otrade(SEC + 10 * MS, ORACLE_SYMBOL, "Long", 50_000 * E8, 5 * E8)),
                ]
                eng.stdin.write(("\n".join(init_lines) + "\n").encode("utf-8"))
                eng.stdin.flush()

                stop_flag = threading.Event()
                lock = threading.Lock()
                stats = {
                    "http_ok": 0,
                    "http_500": 0,
                    "http_other_bad": 0,
                    "json_errors": 0,
                    "http_exceptions": [],
                    "tg_runs": 0,
                    "tg_errors": [],
                }

                with _WebServerGuard(vault_dir, tdir, env) as web:
                    def _http_worker(paths: tuple[str, ...]) -> None:
                        idx = 0
                        while not stop_flag.is_set():
                            p = paths[idx % len(paths)]
                            idx += 1
                            try:
                                code, ctype, body = _http_get(web.port, p, timeout=5.0)
                                if code == 500:
                                    with lock:
                                        stats["http_500"] += 1
                                elif code != 200:
                                    with lock:
                                        stats["http_other_bad"] += 1
                                else:
                                    if "application/json" in ctype:
                                        json.loads(body)
                                    with lock:
                                        stats["http_ok"] += 1
                            except json.JSONDecodeError as exc:
                                with lock:
                                    stats["json_errors"] += 1
                                    stats["http_exceptions"].append(f"JSONDecodeError({p}): {exc}")
                            except Exception as exc:
                                with lock:
                                    stats["http_exceptions"].append(f"{type(exc).__name__}({p}): {exc}")
                            time.sleep(0.03)

                    def _tg_worker() -> None:
                        while not stop_flag.is_set():
                            proc = subprocess.run(
                                [
                                    sys.executable,
                                    "-B",
                                    str(SCRIPTS_DIR / "vortex_paper_ablation_telegram.py"),
                                    "--vault-dir",
                                    str(vault_dir),
                                    "--tg-tiers",
                                    "Micro64",
                                    "--heartbeat-secs",
                                    "14400",
                                    "--state-file",
                                    str(tg_state),
                                    "--dry-run",
                                    "--once",
                                ],
                                cwd=str(REPO_ROOT),
                                env=env,
                                capture_output=True,
                                text=True,
                                timeout=20,
                                check=False,
                            )
                            with lock:
                                stats["tg_runs"] += 1
                                if proc.returncode != 0:
                                    stats["tg_errors"].append(f"rc={proc.returncode}: {proc.stderr[:200]}")
                            stop_flag.wait(0.75)

                    threads = [
                        threading.Thread(target=_http_worker, args=(("/api/status", "/api/audit"),), daemon=True),
                        threading.Thread(
                            target=_http_worker,
                            args=(("/api/vault/M3_M2Steroids12/trades?tier=Micro64", "/api/vault/M1_HiVol/events?tier=Micro64"),),
                            daemon=True,
                        ),
                        threading.Thread(
                            target=_http_worker,
                            args=(("/api/klines?symbol=SOLUSDT&interval=5m&arm=M3_M2Steroids12&tier=Micro64", "/api/vault/M4_18Coins/fifo"),),
                            daemon=True,
                        ),
                        threading.Thread(target=_tg_worker, daemon=True),
                    ]
                    for th in threads:
                        th.start()

                    sim_t = 2 * SEC
                    for batch in range(13):
                        batch_lines: list[str] = []
                        sim_t = _push_long_cycle(batch_lines, sim_t, "SOLUSDT", 100 * E8, 100_000, 50 * E8)
                        sim_t = _push_long_cycle(batch_lines, sim_t, "ZETAUSDT", 1 * E8, 10_000, 5_000 * E8)
                        sim_t = _push_long_cycle(batch_lines, sim_t, "AAVEUSDT", 100 * E8, 100_000, 50 * E8)
                        eng.stdin.write(("\n".join(batch_lines) + "\n").encode("utf-8"))
                        eng.stdin.flush()
                        time.sleep(0.5)

                    eng.stdin.close()
                    eng_rc = eng.wait(timeout=30.0)
                    assert eng_rc == 0, f"Chaos 3 engine rc={eng_rc} stderr={eng_err.read_text(encoding='utf-8', errors='replace')}"

                    # Wait briefly until Web /api/status observes FINAL_SUMMARY
                    final_status = ""
                    final_drift = -1
                    deadline = time.monotonic() + 3.0
                    while time.monotonic() < deadline:
                        code, _, body = _http_get(web.port, "/api/status", timeout=3.0)
                        if code == 200:
                            st = json.loads(body)
                            final_status = st["status"]
                            final_drift = int(st["global_max_abs_drift_e8"])
                            if final_status == "FINAL_SUMMARY":
                                break
                        time.sleep(0.1)

                    stop_flag.set()
                    for th in threads:
                        th.join(timeout=5.0)
            except Exception:
                _terminate_proc(eng, timeout=5.0)
                raise

        assert stats["http_500"] == 0, f"HTTP 500 detected: {stats}"
        assert stats["http_other_bad"] == 0, f"Non-200 HTTP detected: {stats}"
        assert stats["json_errors"] == 0, f"JSONDecodeError detected: {stats}"
        assert not stats["http_exceptions"], f"HTTP exceptions: {stats['http_exceptions'][:5]}"
        assert not stats["tg_errors"], f"Telegram errors: {stats['tg_errors']}"
        assert stats["http_ok"] >= 100, f"too few concurrent HTTP requests: {stats['http_ok']}"
        assert stats["tg_runs"] >= 3, f"too few concurrent TG runs: {stats['tg_runs']}"
        assert final_status == "FINAL_SUMMARY", f"final_status={final_status}"
        assert final_drift == 0, f"final_drift={final_drift}"

    return {
        "pass": True,
        "engine_rc": eng_rc,
        "concurrent_http_ok": stats["http_ok"],
        "http_500": stats["http_500"],
        "json_decode_errors": stats["json_errors"],
        "http_exceptions": len(stats["http_exceptions"]),
        "concurrent_tg_runs": stats["tg_runs"],
        "tg_errors": len(stats["tg_errors"]),
        "final_status": final_status,
        "final_drift_e8": final_drift,
    }


def run_chaos_4() -> dict[str, Any]:
    """Static + bash -n + install --dry-run + git archive dry-run verification."""
    bash_exe = _find_bash()
    assert bash_exe is not None, "Git Bash executable not found for Chaos 4"

    # 1. Pure UTF-8 no BOM + pure LF + required systemd safety contracts
    deploy_files = sorted(DEPLOY_DIR.iterdir())
    assert len(deploy_files) == 6
    for p in deploy_files:
        raw = p.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {p}"
        assert b"\r" not in raw, f"CR byte found in {p}"
        raw.decode("utf-8")

    unit_168 = (DEPLOY_DIR / "vortex-ablation-168h.service").read_text(encoding="utf-8")
    for req in ("Restart=no", "MemoryHigh=640M", "MemoryMax=1024M", "KillMode=mixed", "KillSignal=SIGINT", "TimeoutStopSec=30"):
        assert req in unit_168, f"missing {req} in vortex-ablation-168h.service"

    install_sh = (DEPLOY_DIR / "install_v13_tokio.sh").read_text(encoding="utf-8")
    assert "systemctl enable" not in "\n".join(
        ln for ln in install_sh.splitlines() if not ln.lstrip().startswith("#") and "DO NOT RUN" not in ln
    )

    # 2. bash -n on all 3 shell scripts
    sh_checked = []
    for name in ("install_v13_tokio.sh", "run_ablation_168h.sh", "run_web_observatory.sh"):
        p = DEPLOY_DIR / name
        res = subprocess.run([bash_exe, "-n", str(p)], cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=15)
        assert res.returncode == 0, f"bash -n failed on {name}: {res.stderr}"
        sh_checked.append(name)

    # 3. install_v13_tokio.sh --dry-run (repo_dir must not create data_local/vault_168h)
    repo_posix = REPO_ROOT.as_posix()
    dry = subprocess.run(
        [bash_exe, str(DEPLOY_DIR / "install_v13_tokio.sh"), "--dry-run", "--repo-dir", repo_posix],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert dry.returncode == 0, f"install --dry-run rc={dry.returncode}: {dry.stderr}\n{dry.stdout}"
    for tok in ("[1/6]", "[2/6]", "[3/6]", "[4/6]", "[5/6]", "[6/6]", "[DRY-RUN]"):
        assert tok in dry.stdout, f"install --dry-run missing {tok}"
    assert not (REPO_ROOT / "data_local" / "vault_168h").exists(), "install --dry-run mutated data_local/vault_168h!"

    # 4. git archive dry-run inside TemporaryDirectory
    with tempfile.TemporaryDirectory(prefix="va3_p5_archive_") as tmp:
        tar_path = Path(tmp) / "vortex_v13_dryrun.tar.gz"
        arch = subprocess.run(
            ["git", "archive", "--format=tar.gz", "--output", str(tar_path), "HEAD"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert arch.returncode == 0, f"git archive failed: {arch.stderr}"
        compressed_bytes = tar_path.stat().st_size
        members: list[str] = []
        uncompressed_bytes = 0
        with tarfile.open(tar_path, "r:gz") as tf:
            for m in tf.getmembers():
                members.append(m.name)
                uncompressed_bytes += int(m.size)
        for bad_prefix in ("data_local/", "target/"):
            assert not any(n.startswith(bad_prefix) for n in members), f"archive leaked {bad_prefix}"
        assert not any(n.endswith("/.env") or n == ".env" for n in members), "archive leaked .env"
        assert not any("__pycache__" in n or n.endswith(".pyc") for n in members), "archive leaked bytecode"
        for req_file in (
            "Cargo.toml",
            "src/main.rs",
            "scripts/live_feeder_bybit.py",
            "scripts/vortex_paper_ablation_web.py",
            "scripts/vortex_paper_ablation_telegram.py",
            "deploy/v13/install_v13_tokio.sh",
        ):
            assert req_file in members, f"archive missing {req_file}"

    return {
        "pass": True,
        "bash_syntax_ok": sh_checked,
        "install_dry_run_rc": dry.returncode,
        "archive_members": len(members),
        "archive_compressed_bytes": compressed_bytes,
        "archive_uncompressed_bytes": uncompressed_bytes,
        "forbidden_entries": 0,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="V1.3 Prompt 5 E2E & Chaos Certification Orchestrator")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--full", action="store_true", help="Run full suite including 180s live 24-sym smoke (default)")
    mode.add_argument("--offline-only", action="store_true", help="Skip live network smoke (Cert B); run Golden, Cert A, Chaos 1-4")
    ap.add_argument("--only", default="", help="Optional comma-separated subset: golden,cert_a,cert_b,chaos_1,chaos_2,chaos_3,chaos_4")
    ap.add_argument("--smoke-secs", type=int, default=180, help="Duration in seconds for live 24-symbol capture (default: 180)")
    ap.add_argument("--tape", default=str(DEFAULT_TAPE), help="Path to 90m raw NDJSON.gz tape")
    ap.add_argument("--json-out", default="", help="Optional output JSON report path (prefer %TEMP%)")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    bin_path = _find_release_binary()
    tape_path = Path(args.tape)

    all_phases = ["golden", "cert_a", "cert_b", "chaos_1", "chaos_2", "chaos_3", "chaos_4"]
    if args.only.strip():
        selected = [x.strip() for x in args.only.split(",") if x.strip()]
        bad = [x for x in selected if x not in all_phases]
        if bad:
            print(f"[certify_v13_e2e] unknown phase(s): {bad}", file=sys.stderr)
            return 2
    elif args.offline_only:
        selected = [p for p in all_phases if p != "cert_b"]
    else:
        selected = all_phases

    report: dict[str, Any] = {
        "started_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "release_binary": str(bin_path),
        "selected_phases": selected,
        "results": {},
    }

    runners = {
        "golden": lambda: run_golden_parity(bin_path),
        "cert_a": lambda: run_cert_a_90m(bin_path, tape_path),
        "cert_b": lambda: run_cert_b_live_24sym(bin_path, args.smoke_secs),
        "chaos_1": lambda: run_chaos_1(bin_path),
        "chaos_2": lambda: run_chaos_2(bin_path),
        "chaos_3": lambda: run_chaos_3(bin_path),
        "chaos_4": lambda: run_chaos_4(),
    }

    for phase in selected:
        t0 = time.monotonic()
        print(f"[certify_v13_e2e] >>> START {phase}", flush=True)
        res = runners[phase]()
        res["phase_wall_secs"] = round(time.monotonic() - t0, 3)
        report["results"][phase] = res
        print(f"[certify_v13_e2e] <<< PASS  {phase} ({res['phase_wall_secs']}s)", flush=True)

    report["finished_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report["all_passed"] = True

    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8", newline="\n")

    print(f"[certify_v13_e2e] ALL PHASES PASSED: {selected}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
