#!/usr/bin/env python3
"""Pre-deployment E2E, anti-cross-contamination, 4 Leyes D, BG-01..06, and Chaos certifier for VORTEX-ALFA-4.3.

Pure Python 3 stdlib (`--full` and `--offline-only`).
Cleans 100% of temporary directories under %TEMP%/TMPDIR on exit and preserves data_local/audit_v4*.
"""

from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import ctypes
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import tomllib
import tracemalloc
from typing import Any
import urllib.error
import urllib.request

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import live_feeder_bybit as feeder  # noqa: E402
from web_observatory import CAUSAL_DIFF_SPECS, E8, M_CUM_V4, T_CRIT_V4, V4_ARMS  # noqa: E402
from web_observatory.klines_cache import KlinesCache  # noqa: E402
from web_observatory.vault_store import VaultObservatoryStore  # noqa: E402

DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
EXPECTED_TIERS = ("Tier100", "Tier200", "Tier1000", "Tier2000")
EXPECTED_ARM_VAULTS = {vdir for _, vdir, *_ in V4_ARMS}
EXPECTED_REF_ARMS = {arm for arm, _, _, _, tr_on, *_ in V4_ARMS if tr_on}
EXPECTED_CYCLE_ARMS = {arm for arm, _, _, _, tr_on, *_ in V4_ARMS if not tr_on}
PURGED_M1_SYMS = ("FIL" + "USDT", "IOTX" + "USDT", "NMR" + "USDT", "RIVER" + "USDT", "ZETA" + "USDT")


def _v3_patterns() -> tuple[tuple[str, re.Pattern[str]], ...]:
    """Construct forbidden ALFA-3 / V3 patterns via concatenation to avoid self-matching."""
    specs = (
        ("176.34." + "1.60", re.escape("176.34." + "1.60")),
        ("vortex-ablation-" + "64u", re.escape("vortex-ablation-" + "64u")),
        ("vortex-ablation-" + "168h", re.escape("vortex-ablation-" + "168h")),
        ("vortex-ablation-" + "web", re.escape("vortex-ablation-" + "web")),
        ("vortex-ablation-" + "tg", re.escape("vortex-ablation-" + "tg")),
        ("vortex-ablation-" + "72h", re.escape("vortex-ablation-" + "72h")),
        ("87" + "93", r"(?<![0-9])87" + r"93(?![0-9])"),
        ("deploy/" + "v13", re.escape("deploy/" + "v13")),
        ("PAPER-LAB-" + "64U", re.escape("PAPER-LAB-" + "64U")),
        ("pilot" + "168h_", re.escape("pilot" + "168h_")),
        ("pilot" + "72h_", re.escape("pilot" + "72h_")),
        ("M0_" + "Gen2Sv", re.escape("M0_" + "Gen2Sv")),
        ("M2_" + "GreenOptSv", re.escape("M2_" + "GreenOptSv")),
        ("M0" + "Gen2Sv", re.escape("M0" + "Gen2Sv")),
        ("M2" + "GreenOptSv", re.escape("M2" + "GreenOptSv")),
        ("M0_" + "GEN2_SV", re.escape("M0_" + "GEN2_SV")),
        ("M2_" + "GREEN_OPT_SV", re.escape("M2_" + "GREEN_OPT_SV")),
        ("M3_ANTILOSS_" + "SPRT_BOUNDED", re.escape("M3_ANTILOSS_" + "SPRT_BOUNDED")),
        ("M1_" + "HiVol", re.escape("M1_" + "HiVol")),
        ("M3_" + "M2Steroids12", re.escape("M3_" + "M2Steroids12")),
        ("M4_" + "18Coins", re.escape("M4_" + "18Coins")),
        ("vault_" + "168h", re.escape("vault_" + "168h")),
        ("v13_" + "run_", re.escape("v13_" + "run_")),
        ("vortex_paper_ablation_" + "telegram", re.escape("vortex_paper_ablation_" + "telegram")),
        ("VORTEX-ALFA-" + "3", re.escape("VORTEX-ALFA-" + "3")),
        ("sniper-" + "tokio(?!-v?4)", r"sniper-" + r"tokio(?![-_]?v?4)"),
    )
    return tuple((lbl, re.compile(pat)) for lbl, pat in specs)


def _v40_patterns() -> tuple[tuple[str, re.Pattern[str]], ...]:
    """Construct purged V4.0 / legacy patterns via concatenation to avoid self-matching."""
    specs = (
        ("Micro" + "64", r"\b" + "Micro" + r"64\b"),
        ("Tier" + "500", r"\b" + "Tier" + r"500\b"),
        ("Control" + "2000", r"\b" + "Control" + r"2000\b"),
        ("M1Cycle" + "V3", r"\b" + "M1Cycle" + r"V3\b"),
        ("M4Cycle" + "V3", r"\b" + "M4Cycle" + r"V3\b"),
        ("CycleFlush" + "V3", r"\b" + "CycleFlush" + r"V3\b"),
        ("ARM" + "ED", r"\b" + "AR" + r"MED\b"),
        ("DIS" + "AR" + "MED", r"\b" + "DIS" + "AR" + r"MED\b"),
        ("Execu" + "tingMaker", r"\b" + "Execu" + r"tingMaker\b"),
        ("EXECUTING_" + "MAKER", r"\b" + "EXECUTING_" + r"MAKER\b"),
        ("THETA_V3_" + "UNIT_PER_BPS", r"\b" + "THETA_V3_" + r"UNIT_PER_BPS\b"),
        ("entry_" + "freeze", r"\b" + "entry_" + r"freeze\b"),
        ("r_min_" + "pct", r"\b" + "r_min_" + r"pct\b"),
        ("M2" + "GreenOptSv", r"\b" + "M2" + r"GreenOptSv\b"),
        ("M0" + "Gen2Sv", r"\b" + "M0" + r"Gen2Sv\b"),
    )
    return tuple((lbl, re.compile(pat)) for lbl, pat in specs)


def _hardcode_matrix_patterns() -> tuple[tuple[str, re.Pattern[str]], ...]:
    """Construct forbidden 9x4/10x4 / 36/40-portfolio hardcode patterns via concatenation."""
    specs = (
        ("9x4/10x4", re.compile(r"(?:9|10)\s*[x×]\s*4", re.I)),
        ("9/10&times;4", re.compile(r"(?:9|10)&times;4", re.I)),
        ("9/10 arms/brazos", re.compile(r"\b(?:9|10)\s+(?:arms|brazos)\b", re.I)),
        ("9/10-vault/arm", re.compile(r"\b(?:9|10)-(?:vaults?|arms?)\b", re.I)),
        ("9/10 vaults/baules", re.compile(r"\b(?:9|10)\s+(?:vaults?|baules|baúles)\b", re.I)),
        ("36/40 portfolios", re.compile(r"\b(?:36|40)\s+(?:portfolios|portafolios)\b", re.I)),
    )
    return specs


def _v43_purged_patterns() -> tuple[tuple[str, re.Pattern[str]], ...]:
    """Construct purged M1 / CycleV1 / M1-coin regexes via concatenation."""
    toks = (
        "M1" + "Ref", "M1_" + "Ref", "M1" + "CycleV1", "M1_" + "CycleV1",
        "M1" + "CycleV2", "M1_" + "CycleV2", "M1" + "FortressV3", "M1_" + "FortressV3",
        "M3" + "CycleV1", "M3_" + "CycleV1", "M4" + "CycleV1", "M4_" + "CycleV1",
        "M4" + "CycleV2", "M4_" + "CycleV2", "CycleFlush" + "V1", "theta_v1_" + "bps",
        "HIVOL" + "_12", *PURGED_M1_SYMS,
    )
    return tuple((t, re.compile(r"\b" + re.escape(t) + r"\b")) for t in toks)


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _release_binary() -> Path:
    names = ("vortex-alfa.exe", "vortex-alfa") if os.name == "nt" else ("vortex-alfa",)
    for name in names:
        cand = REPO_ROOT / "target" / "release" / name
        if cand.is_file():
            return cand
    raise FileNotFoundError("Release binary target/release/vortex-alfa(.exe) not found")


def _find_git_bash() -> str:
    if os.name == "nt":
        for cand in (
            r"C:\Program Files\Git\bin\bash.exe",
            r"C:\Program Files\Git\usr\bin\bash.exe",
            r"C:\Program Files (x86)\Git\bin\bash.exe",
        ):
            if Path(cand).is_file():
                return cand
    found = shutil.which("bash")
    if found:
        return found
    raise FileNotFoundError("bash executable not found for deploy/v4 validation")


def _http_get(base_url: str, path: str, timeout: float = 5.0) -> tuple[int, str, bytes]:
    req = urllib.request.Request(f"{base_url}{path}", method="GET")
    try:
        with DIRECT_OPENER.open(req, timeout=timeout) as resp:
            return resp.status, str(resp.headers.get("Content-Type") or ""), resp.read()
    except urllib.error.HTTPError as err:
        return err.code, str(err.headers.get("Content-Type") or ""), err.read()


def _wait_web_ready(proc: subprocess.Popen[str], base_url: str, timeout_s: float = 15.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            stderr = proc.stderr.read() if proc.stderr else ""
            raise RuntimeError(f"Web Observatory exited early rc={proc.returncode}: {stderr}")
        try:
            code, _, body = _http_get(base_url, "/health", timeout=1.5)
            if code == 200 and json.loads(body).get("ok") is True:
                return
        except (urllib.error.URLError, OSError, ValueError, TimeoutError):
            time.sleep(0.1)
            continue
        time.sleep(0.1)
    raise TimeoutError(f"Web Observatory did not become ready at {base_url} within {timeout_s}s")


def _stop_proc(proc: subprocess.Popen[Any]) -> None:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5.0)


def _process_rss_mib(proc: subprocess.Popen[Any]) -> float:
    """Measure live OS resident memory (RSS / WorkingSetSize) of child process in MiB."""
    if proc.poll() is not None:
        raise RuntimeError(f"Cannot measure RSS of exited process pid={proc.pid}")
    if os.name == "nt":
        from ctypes import wintypes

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

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.CloseHandle.restype = wintypes.BOOL

        get_mem = (
            k32.K32GetProcessMemoryInfo
            if hasattr(k32, "K32GetProcessMemoryInfo")
            else ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
        )
        get_mem.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessMemoryCounters), wintypes.DWORD]
        get_mem.restype = wintypes.BOOL

        handle = k32.OpenProcess(0x1000 | 0x0010, False, int(proc.pid))
        if not handle:
            handle = k32.OpenProcess(0x0400 | 0x0010, False, int(proc.pid))
        if not handle:
            raise OSError(ctypes.get_last_error(), f"OpenProcess failed for pid={proc.pid}")
        try:
            pmc = _ProcessMemoryCounters()
            pmc.cb = ctypes.sizeof(pmc)
            if not get_mem(handle, ctypes.byref(pmc), pmc.cb):
                raise OSError(ctypes.get_last_error(), f"GetProcessMemoryInfo failed for pid={proc.pid}")
            return float(pmc.WorkingSetSize) / (1024.0 * 1024.0)
        finally:
            k32.CloseHandle(handle)

    status_path = Path(f"/proc/{proc.pid}/status")
    for line in status_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("VmRSS:"):
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                return float(int(parts[1])) / 1024.0
    raise RuntimeError(f"VmRSS not found in {status_path}")


def _start_web_proc(vault_dir: Path, port: int) -> tuple[subprocess.Popen[str], str]:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.Popen(
        [
            sys.executable,
            "-B",
            str(REPO_ROOT / "scripts" / "vortex_paper_ablation_web.py"),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--vault-dir",
            str(vault_dir),
            "--offline-klines",
        ],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    base_url = f"http://127.0.0.1:{port}"
    try:
        _wait_web_ready(proc, base_url)
    except Exception:
        _stop_proc(proc)
        raise
    return proc, base_url


def _assert_anti_double_count(status_payload: dict[str, Any]) -> None:
    ports = status_payload.get("portfolios") or []
    expected_n = len(V4_ARMS) * len(EXPECTED_TIERS)
    assert len(ports) == expected_n, f"expected {expected_n} portfolios, got {len(ports)}"
    assert set(status_payload.get("active_tiers") or ()) == set(EXPECTED_TIERS)
    for p in ports:
        op_e8 = int(p["op_wallet_e8"])
        up_e8 = int(p["upnl_e8"])
        vl_e8 = int(p["vault_locked_e8"])
        mr_e8 = int(p.get("manual_reserve_e8") or 0)
        eq_e8 = int(p["e_total_mtm_e8"])
        assert eq_e8 == op_e8 + up_e8 + vl_e8 + mr_e8, f"E_total_MTM_e8 mismatch on {p['arm']}/{p['tier']}"
        diff_usd = abs(
            float(p["equity_mtm_usd"])
            - (
                float(p["op_wallet_usd"])
                + float(p["upnl_usd"])
                + float(p["vault_locked_usd"])
                + float(p.get("manual_reserve_usd") or 0.0)
            )
        )
        assert diff_usd < 1e-6, f"USD anti-double-count diff={diff_usd} on {p['arm']}/{p['tier']}"


def _validate_bg_sensors_and_trades(tr: dict[str, Any], vdir: str) -> None:
    """Validate BG-05 & BG-06 fields and finite bounds on closed trade JSON."""
    tfi = float(tr["exit_tfi_10s"])
    er = float(tr["exit_er_5m"])
    s15 = float(tr["exit_sigma_15m_bps"])
    opp = int(tr["exit_opp_l5_e8"])
    eqw = int(tr["exit_queue_wait_ms"])
    assert -1.0 - 1e-6 <= tfi <= 1.0 + 1e-6, f"{vdir}: exit_tfi_10s out of [-1,1]: {tfi}"
    assert 0.0 - 1e-6 <= er <= 1.0 + 1e-6, f"{vdir}: exit_er_5m out of [0,1]: {er}"
    assert s15 >= 0.0 and opp >= 0 and eqw >= 0, f"{vdir}: negative BG-05/06 metric in {tr}"


def _validate_vaults(
    vault_dir: Path,
    *,
    expected_syms_present: bool = True,
    require_feeder_status: bool = False,
    check_mid_e8: bool = True,
    require_market_pulses: bool = False,
    expect_no_post_close: bool = False,
    require_bg01_all_arms: bool = False,
) -> dict[str, Any]:
    sum_all_path = vault_dir / "summary_all.json"
    latest_path = vault_dir / "latest_state.json"
    market_path = vault_dir / "market_1m.jsonl"
    assert sum_all_path.is_file(), f"missing {sum_all_path}"
    assert latest_path.is_file(), f"missing {latest_path}"
    assert market_path.is_file(), f"missing {market_path}"
    sum_all = json.loads(sum_all_path.read_text(encoding="utf-8"))
    assert int(sum_all["global_max_abs_drift_e8"]) == 0
    arm_vaults = sum_all.get("arm_vaults") or []
    assert len(arm_vaults) == len(V4_ARMS) == 16, f"expected 16 arm_vaults, got {len(arm_vaults)}"

    actual_dirs = {p.name for p in vault_dir.iterdir() if p.is_dir()}
    assert actual_dirs == EXPECTED_ARM_VAULTS, f"vault dirs mismatch: {actual_dirs}"

    mkt_lines = [json.loads(ln) for ln in market_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if require_market_pulses:
        assert len(mkt_lines) > 0, "expected non-empty market_1m.jsonl"
    mkt_sym_count = 0
    for mr in mkt_lines:
        syms = [str(s.get("symbol") or "") for s in (mr.get("symbols") or ())]
        assert "DECOYUSDT" not in syms, "DECOYUSDT found in market_1m.jsonl"
        for ps in PURGED_M1_SYMS:
            assert ps not in syms, f"purged M1 symbol {ps} found in market_1m.jsonl"
        if expected_syms_present and syms:
            assert len(syms) == 24 and "BTCUSDT" in syms, (
                f"expected 24 specs (incl. BTCUSDT) in market_1m.jsonl, got {len(syms)}"
            )
            assert set(syms) == {"BTCUSDT"} | set(feeder.V43_OPERABLE_SYMBOLS)
        if check_mid_e8:
            for sr in mr.get("symbols") or ():
                assert sr.get("mid_e8") is not None and int(sr["mid_e8"]) > 0, f"bad mid_e8 in market_1m.jsonl: {sr}"
                for oh_k in ("open_mid_e8", "high_mid_e8", "low_mid_e8", "close_mid_e8"):
                    assert sr.get(oh_k) is not None and int(sr[oh_k]) > 0, f"missing {oh_k} in market_1m.jsonl: {sr}"
        mkt_sym_count = max(mkt_sym_count, len(syms))

    regime_pulses_counts: dict[str, int] = {}
    feeder_counts: dict[str, int] = {}
    post_close_counts: dict[str, int] = {}
    bg01_counts: dict[str, int] = {}
    echo_zero_total = 0

    for _, vdir, *_ in V4_ARMS:
        vp = vault_dir / vdir
        for fn in ("trades.jsonl", "events.jsonl", "regime_1m.jsonl", "open_snap_15m.jsonl", "summary.json"):
            assert (vp / fn).is_file(), f"missing {vp / fn}"
        arm_sum = json.loads((vp / "summary.json").read_text(encoding="utf-8"))
        assert int(arm_sum["max_abs_drift_e8"]) == 0
        assert len(arm_sum["tiers"]) == 4, f"{vdir}: expected 4 tiers, got {len(arm_sum['tiers'])}"
        assert {t["tier"] for t in arm_sum["tiers"]} == set(EXPECTED_TIERS)

        for ln in (vp / "trades.jsonl").read_text(encoding="utf-8").splitlines():
            if ln.strip():
                tr = json.loads(ln)
                assert tr["symbol"] != "BTCUSDT", f"BTCUSDT traded in {vdir}"
                assert tr["symbol"] != "DECOYUSDT", f"DECOYUSDT traded in {vdir}"
                assert tr["symbol"] not in PURGED_M1_SYMS, f"purged M1 coin traded in {vdir}"
                assert int(tr["drift_e8"]) == 0
                _validate_bg_sensors_and_trades(tr, vdir)

        fs_cnt = 0
        pc_cnt = 0
        bg_cnt = 0
        for ln in (vp / "events.jsonl").read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            ev = json.loads(ln)
            et = ev.get("event_type")
            if et == "feeder_status":
                fs_cnt += 1
            elif et == "post_close_update":
                pc_cnt += 1
            elif et == "post_tp_first_hit_60s":
                bg_cnt += 1
                assert ev.get("tier") == "Tier100", f"{vdir}: non-Tier100 BG-01 {ev}"
                for k in ("tp_p4_hit", "tp_p8_hit", "tp_p12_hit", "run_5_15_hit", "run_8_15_hit", "run_10_15_hit", "run_10_20_hit", "stop10_hit_spread_bps", "stop10_hit_same_l5_e8"):
                    assert k in ev, f"{vdir}: BG-01 missing key {k}"
            elif et == "queue_abort" and int(ev.get("cancelled_orders") or 0) == 0:
                echo_zero_total += 1
        assert echo_zero_total == 0, f"echo_zero queue_abort detected in {vdir}"
        if require_feeder_status:
            assert fs_cnt > 0, f"expected feeder_status > 0 in {vdir}"
        if expect_no_post_close:
            assert pc_cnt == 0, f"expected 0 post_close_update with --no-post-close-telemetry in {vdir}, got {pc_cnt}"
        if require_bg01_all_arms:
            assert bg_cnt > 0, f"expected >= 1 Tier100 BG-01 event in {vdir}"
        feeder_counts[vdir] = fs_cnt
        post_close_counts[vdir] = pc_cnt
        bg01_counts[vdir] = bg_cnt

        reg_lines = [json.loads(ln) for ln in (vp / "regime_1m.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        for rr in reg_lines:
            assert "symbols" not in rr, f"legacy symbols key found in V4.3 {vdir}/regime_1m.jsonl"
        regime_pulses_counts[vdir] = len(reg_lines)

    return {
        "sum_all": sum_all,
        "market_1m_pulses": len(mkt_lines),
        "market_1m_syms": mkt_sym_count,
        "regime_pulses_counts": regime_pulses_counts,
        "feeder_status_counts": feeder_counts,
        "post_close_counts": post_close_counts,
        "bg01_counts": bg01_counts,
        "echo_zero_count": echo_zero_total,
    }


def _run_cert_a_target_and_exp05_e2e(bin_path: Path, syms_24: list[str]) -> dict[str, Any]:
    """Verify release-binary TargetMtmAll (+1%/+3% Tier100..2000) and EXP_05 DirDrift drain-only E2E."""
    evs: list[dict[str, Any]] = [_spec_event(s, i + 1) for i, s in enumerate(syms_24)]
    evs += _seed_all_book_mids(syms_24, ts_ns=900_000_000)
    evs.append({"type": "OracleBbo", "recv_ns": 1_000_000_000, "exch_ns": 1_000_000_000,
                "symbol": "BTCUSDT", "bid_e8": 50_000 * E8, "ask_e8": 50_001 * E8, "bid_qty_e8": E8, "ask_qty_e8": E8})
    # Open SOLUSDT Long at 100*E8 across all 10 arms + pump to 105*E8 (~+1.60% net equity after fees -> fires +1% TargetV3 & M4TargetV4 Tier1000/2000, holds M4TargetV4 Tier100/200 at +3%!)
    evs += _open_flow_events("SOLUSDT", 100 * E8, 100_000, 1_000_000_000, 1_000 * E8)
    evs.append({"type": "BookL2", "recv_ns": 8_000_000_000, "exch_ns": 8_000_000_000,
                "symbol": "SOLUSDT", "bids": [[105 * E8, 1_000 * E8]], "asks": [[105 * E8 + 100_000, 1_000 * E8]]})
    # Pump further to 112*E8 (~+3.6% -> fires M4TargetV4 Tier100/200 as well)
    evs.append({"type": "BookL2", "recv_ns": 70_000_000_000, "exch_ns": 70_000_000_000,
                "symbol": "SOLUSDT", "bids": [[112 * E8, 1_000 * E8]], "asks": [[112 * E8 + 100_000, 1_000 * E8]]})
    evs.sort(key=lambda e: int(e["recv_ns"]))

    with tempfile.TemporaryDirectory(prefix="va43d_tgt_") as tmp:
        tdir = Path(tmp)
        tape_p, vault_d = tdir / "tgt.ndjson", tdir / "vault"
        sum_p, out_p = tdir / "summary.json", tdir / "events.jsonl"
        tape_p.write_text("\n".join(json.dumps(e, separators=(",", ":")) for e in evs) + "\n", encoding="utf-8")
        proc = subprocess.run(
            [str(bin_path), "paper-live-ablation", "--input", str(tape_p), "--rtt-ms", "0.0",
             "--pulse-secs", "30", "--tiers", "100,200,1000,2000", "--vault-dir", str(vault_d),
             "--out-jsonl", str(out_p), "--summary-json", str(sum_p), "--no-post-close-telemetry"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60, check=False,
        )
        assert proc.returncode == 0, f"Target E2E rc={proc.returncode}: {proc.stderr}"
        summary = json.loads(sum_p.read_text(encoding="utf-8"))
        assert int(summary["global_max_abs_drift_e8"]) == 0 and len(summary["portfolios"]) == 64
        target_flushes = 0
        t01_flushes = 0
        for p in summary["portfolios"]:
            cf = p.get("cycle_flush")
            if p["arm"] in ("M3TargetV3", "M5HeavyTargetV3", "M4TargetV3", "M4TargetV4"):
                assert cf is not None and cf["variant"] == "TargetMtmAll"
                assert int(cf["cycles_completed"]) == 1, f"{p['arm']}/{p['tier']}: expected 1 Target flush, got {cf}"
                assert int(p["active_slots"]) == 0 and int(cf["vault_locked_e8"]) > 0
                target_flushes += 1
            elif p["arm"] in ("M3Target01", "M5HeavyTarget01", "M4Target01"):
                assert cf is not None and cf["variant"] == "TargetMtmAll"
                assert int(cf["cycles_completed"]) == 1, f"{p['arm']}/{p['tier']}: expected 1 Target01 flush, got {cf}"
                assert int(p["active_slots"]) == 0 and int(cf["vault_locked_e8"]) > 0, f"{p['arm']}/{p['tier']}: Target01 must sweep NET_50_50 to VaultLocked"
                assert int(p["wallet_e8"]) > 0
                t01_flushes += 1
            elif p["arm"] in ("M3Manual", "M5Manual", "M4Manual"):
                assert cf is not None and cf["variant"] == "Manual"
                assert int(cf["cycles_completed"]) == 0, f"{p['arm']} must NEVER auto-Target-flush: {cf}"
        assert target_flushes == 16 and t01_flushes == 12, f"expected 16+12 TargetMtmAll portfolios flushed, got {target_flushes}+{t01_flushes}"
        for vdir in ("M3_TargetV3", "M3_Target01", "M5_Heavy_TargetV3", "M5_Heavy_Target01", "M4_TargetV3", "M4_TargetV4", "M4_Target01"):
            trs = [json.loads(ln) for ln in (vault_d / vdir / "trades.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
            ct_trs = [tr for tr in trs if tr["exit_reason"] == "CycleTargetFlush"]
            assert len(ct_trs) == 4 and all(int(tr["exit_queue_wait_ms"]) == 0 and int(tr["drift_e8"]) == 0 for tr in ct_trs), f"{vdir}: CycleTargetFlush mismatch"
        return {"target_mtm_flushes": target_flushes, "target01_flushes": t01_flushes}


def _run_cert_a_offline_e2e() -> dict[str, Any]:
    """Run synthetic 24-symbol V4.3 E2E verifying 16x4=64 matrix, M_cum=344, BG-01/04/05/06, TargetMtmAll, and tracemalloc < 25 MiB."""
    bin_path = _release_binary()
    syms_24 = list(feeder.resolve_symbols("v43"))
    assert len(syms_24) == 24 and set(syms_24) == {"BTCUSDT"} | set(feeder.V43_OPERABLE_SYMBOLS)
    evs: list[dict[str, Any]] = [_spec_event(s, i + 1) for i, s in enumerate(syms_24)]
    evs += _seed_all_book_mids(syms_24, ts_ns=900_000_000)
    evs.append({"type": "OracleBbo", "recv_ns": 1_000_000_000, "exch_ns": 1_000_000_000,
                "symbol": "BTCUSDT", "bid_e8": 50_000 * E8, "ask_e8": 50_001 * E8, "bid_qty_e8": E8, "ask_qty_e8": E8})
    evs.append({"type": "feeder_status", "recv_ns": 1_100_000_000, "exch_ns": 1_100_000_000,
                "status": "HEALTH", "detail": "cert_a_offline"})
    for sym, px, tk, qty in (("SOLUSDT", 100 * E8, 1_000_000, 100 * E8), ("DOGEUSDT", 20_000_000, 10_000, 1_000 * E8)):
        evs += _open_flow_events(sym, px, tk, 1_000_000_000, qty)
        tp_px = px + (px * 16) // 10_000
        evs.append({"type": "BookL2", "recv_ns": 7_000_000_000, "exch_ns": 7_000_000_000,
                    "symbol": sym, "bids": [[tp_px - tk, qty]], "asks": [[tp_px, qty]]})
        evs.append({"type": "Trade", "recv_ns": 7_100_000_000, "exch_ns": 7_100_000_000,
                    "symbol": sym, "side": "Long", "price_e8": tp_px + tk, "qty_e8": qty * 20})
        evs.append({"type": "BookL2", "recv_ns": 69_000_000_000, "exch_ns": 69_000_000_000,
                    "symbol": sym, "bids": [[tp_px, qty]], "asks": [[tp_px + tk, qty]]})
    evs.sort(key=lambda e: int(e["recv_ns"]))

    with tempfile.TemporaryDirectory(prefix="va43_certa_") as tmp:
        tdir = Path(tmp)
        tape_p, vault_d = tdir / "tape24.ndjson", tdir / "vault"
        sum_p, out_p = tdir / "summary.json", tdir / "events.jsonl"
        tape_p.write_text("\n".join(json.dumps(e, separators=(",", ":")) for e in evs) + "\n", encoding="utf-8")
        proc = subprocess.run(
            [str(bin_path), "paper-live-ablation", "--input", str(tape_p), "--rtt-ms", "0.0",
             "--pulse-secs", "30", "--tiers", "100,200,1000,2000", "--vault-dir", str(vault_d),
             "--out-jsonl", str(out_p), "--summary-json", str(sum_p), "--no-post-close-telemetry"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60, check=False,
        )
        assert proc.returncode == 0, f"Cert A offline run failed rc={proc.returncode}: {proc.stderr}"
        summary = json.loads(sum_p.read_text(encoding="utf-8"))
        assert int(summary["specs_loaded"]) == 24 and int(summary["m_cum_ref"]) == 344
        assert int(summary["global_max_abs_drift_e8"]) == 0 and len(summary["portfolios"]) == 64
        assert len(CAUSAL_DIFF_SPECS) == 29
        for dk, *_ in CAUSAL_DIFF_SPECS:
            assert dk in summary and len(summary[dk]) == 4, f"missing causal diff {dk}"
        v_rep = _validate_vaults(
            vault_d, expected_syms_present=True, require_feeder_status=True, check_mid_e8=True,
            require_market_pulses=True, expect_no_post_close=True, require_bg01_all_arms=True,
        )
        tgt_rep = _run_cert_a_target_and_exp05_e2e(bin_path, syms_24)
        tracemalloc.start()
        try:
            store = VaultObservatoryStore(vault_dir=vault_d)
            _ = store.get_audit_payload()
            _ = store.build_audit_text()
            for arm, *_ in V4_ARMS:
                _ = store.get_arm_trades(arm, "Tier100", limit=50)
            _ = KlinesCache(store=store, offline=True).get_klines("SOLUSDT", "5m", "M3CycleV2", "Tier100")
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        peak_mib = round(peak / (1024.0 * 1024.0), 3)
        assert peak < 25 * 1024 * 1024, f"Web Observatory tracemalloc peak {peak_mib} MiB >= 25 MiB"
        return {"portfolios": 64, "m_cum_ref": 344, "bg01_counts": v_rep["bg01_counts"], **tgt_rep, "tracemalloc_peak_mib": peak_mib}


def run_cert_a() -> dict[str, Any]:
    """Cert A: Static V3/V4.0/M1/CycleV1 purge audit, line-count caps, 4 Leyes D, and offline BG E2E."""
    assert M_CUM_V4 == 344, f"expected M_CUM_V4=344, got {M_CUM_V4}"
    assert abs(T_CRIT_V4 - 4.1806) < 1e-6, f"expected T_CRIT_V4=4.1806, got {T_CRIT_V4}"

    patterns = _v3_patterns()
    v3_hits: list[str] = []
    research_dir = REPO_ROOT / "scripts" / "research"
    scan_roots = (REPO_ROOT / "src", REPO_ROOT / "scripts", REPO_ROOT / "deploy" / "v4", REPO_ROOT / "Cargo.toml")
    scanned_v3_files = 0
    for root in scan_roots:
        files = [root] if root.is_file() else sorted(
            p for p in root.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and research_dir not in p.parents
        )
        for path in files:
            scanned_v3_files += 1
            txt = path.read_text(encoding="utf-8", errors="replace")
            rel = path.relative_to(REPO_ROOT).as_posix()
            for idx, line in enumerate(txt.splitlines(), 1):
                for lbl, rx in patterns:
                    if rx.search(line):
                        v3_hits.append(f"{rel}:{idx}: {lbl}")

    assert not v3_hits, f"V3 contamination detected: {v3_hits[:10]}"

    v40_pats = _v40_patterns()
    v40_targets: list[Path] = []
    for sub in ("src", "scripts", "deploy/v4"):
        base = REPO_ROOT / sub
        v40_targets.extend(
            sorted(
                p for p in base.rglob("*")
                if p.is_file() and "__pycache__" not in p.parts and research_dir not in p.parents
            )
        )
    v40_hits: list[str] = []
    for path in v40_targets:
        txt = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(REPO_ROOT).as_posix()
        for idx, line in enumerate(txt.splitlines(), 1):
            for lbl, rx in v40_pats:
                if rx.search(line):
                    v40_hits.append(f"{rel}:{idx}: {lbl}")
    assert not v40_hits, f"V4.0/legacy contamination detected: {v40_hits[:10]}"

    hc_pats = _hardcode_matrix_patterns()
    hc_targets: list[Path] = [
        REPO_ROOT / "scripts" / "vortex_alfa4_telegram.py",
        REPO_ROOT / "scripts" / "vortex_paper_ablation_web.py",
    ]
    for sub in ("scripts/web_observatory", "deploy/v4"):
        hc_targets.extend(
            sorted(p for p in (REPO_ROOT / sub).rglob("*") if p.is_file() and "__pycache__" not in p.parts)
        )
    hc_hits: list[str] = []
    for path in hc_targets:
        txt = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(REPO_ROOT).as_posix()
        for idx, line in enumerate(txt.splitlines(), 1):
            for lbl, rx in hc_pats:
                if rx.search(line):
                    hc_hits.append(f"{rel}:{idx}: {lbl}")
    assert not hc_hits, f"Hardcoded 9x4/10x4/36/40 references detected: {hc_hits[:10]}"

    purge_pats = _v43_purged_patterns()
    purge_targets = (
        sorted((REPO_ROOT / "src").rglob("*.rs"))
        + [
            REPO_ROOT / "scripts" / "live_feeder_bybit.py",
            REPO_ROOT / "scripts" / "vortex_alfa4_telegram.py",
            REPO_ROOT / "scripts" / "vortex_paper_ablation_web.py",
        ]
        + sorted(p for p in (REPO_ROOT / "deploy" / "v4").rglob("*") if p.is_file())
        + sorted(
            p for p in (REPO_ROOT / "scripts" / "web_observatory").glob("*.py")
            if p.name != "vault_history.py"
        )
    )
    purge_hits: list[str] = []
    for path in purge_targets:
        txt = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(REPO_ROOT).as_posix()
        for idx, line in enumerate(txt.splitlines(), 1):
            for lbl, rx in purge_pats:
                if rx.search(line):
                    purge_hits.append(f"{rel}:{idx}: {lbl}")
    assert not purge_hits, f"Purged M1/CycleV1/M1-coin tokens found: {purge_hits[:10]}"

    web_py_files = (
        sorted((REPO_ROOT / "scripts" / "web_observatory").glob("*.py"))
        + [REPO_ROOT / "scripts" / "vortex_paper_ablation_web.py"]
    )
    web_py_counts = [(len(p.read_text(encoding="utf-8").splitlines()), p.relative_to(REPO_ROOT).as_posix()) for p in web_py_files]
    max_web_lines, max_web_file = max(web_py_counts)
    assert max_web_lines <= 450, f"Web Python cap violation: {max_web_file} has {max_web_lines} > 450 lines"

    rs_files = sorted((REPO_ROOT / "src").rglob("*.rs"))
    rs_counts = [(len(p.read_text(encoding="utf-8").splitlines()), p.relative_to(REPO_ROOT).as_posix()) for p in rs_files]
    max_lines, max_file = max(rs_counts)
    assert max_lines <= 350, f"Law 3 violation: {max_file} has {max_lines} > 350 lines"

    cargo = tomllib.loads((REPO_ROOT / "Cargo.toml").read_text(encoding="utf-8"))
    deps = list((cargo.get("dependencies") or {}).keys())
    dev_deps = list((cargo.get("dev-dependencies") or {}).keys())
    assert len(deps) == 3 and not dev_deps, f"Law 2 violation: deps={deps}, dev_deps={dev_deps}"

    forbid = ("unsafe", "unwrap(", "expect(", "panic!(", "todo!(", "unimplemented!(", "allow(dead_code)")
    forbid_hits: list[str] = []
    for p in rs_files:
        rel = p.relative_to(REPO_ROOT).as_posix()
        for idx, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if ln.strip() == "#![forbid(unsafe_code)]":
                continue
            for tok in forbid:
                if tok in ln:
                    forbid_hits.append(f"{rel}:{idx}:{tok}")
    assert not forbid_hits, f"Law 4 forbidden tokens in src/: {forbid_hits}"

    text_exts = {".rs", ".py", ".sh", ".service", ".md", ".toml", ".json", ".ps1"}
    enc_errors: list[str] = []
    pycache_dirs: list[str] = []
    text_files_checked = 0
    for item in sorted(REPO_ROOT.rglob("*")):
        if any(part in {".git", "target", "data_local"} for part in item.parts):
            continue
        if item.is_dir() and item.name == "__pycache__":
            pycache_dirs.append(item.relative_to(REPO_ROOT).as_posix())
            continue
        if item.is_file() and (item.suffix in text_exts or item.name in {".gitignore", ".gitattributes"}):
            text_files_checked += 1
            raw = item.read_bytes()
            rel = item.relative_to(REPO_ROOT).as_posix()
            if raw.startswith(b"\xef\xbb\xbf"):
                enc_errors.append(f"{rel}:BOM")
            if b"\r\n" in raw:
                enc_errors.append(f"{rel}:CRLF")
            try:
                raw.decode("utf-8")
            except UnicodeDecodeError:
                enc_errors.append(f"{rel}:INVALID_UTF8")

    assert not enc_errors, f"Encoding/LF errors: {enc_errors[:10]}"
    assert not pycache_dirs, f"__pycache__ directories found: {pycache_dirs}"

    dl = REPO_ROOT / "data_local"
    allowed_dl_prefixes = ("audit_v3_", "audit_v4_", "audit_v41_", "audit_v42_", "audit_v421_", "audit_v43_", "audit_v431_", "audit_v43j_", "vault_v4")
    if dl.exists():
        audit_dirs = sorted(p.name for p in dl.iterdir() if p.is_dir() and p.name.startswith(allowed_dl_prefixes))
        unexpected = [p.name for p in dl.iterdir() if not (p.is_dir() and p.name.startswith(allowed_dl_prefixes))]
    else:
        audit_dirs, unexpected = [], []
    assert not unexpected, f"unexpected items in data_local/: {unexpected}"

    offline_e2e = _run_cert_a_offline_e2e()

    return {
        "scanned_v3_files": scanned_v3_files,
        "v3_hits": 0,
        "v40_targets_checked": len(v40_targets),
        "v40_hits": 0,
        "hardcode_matrix_hits": 0,
        "v43_purge_hits": 0,
        "web_py_files": len(web_py_files),
        "max_web_py_lines": max_web_lines,
        "max_web_py_file": max_web_file,
        "src_rs_files": len(rs_files),
        "max_rs_lines": max_lines,
        "max_rs_file": max_file,
        "cargo_deps": deps,
        "cargo_dev_deps": len(dev_deps),
        "forbidden_src_tokens": 0,
        "text_files_utf8_lf_checked": text_files_checked,
        "pycache_dirs": 0,
        "data_local_audit_dirs": audit_dirs,
        "data_local_unexpected": 0,
        "offline_e2e": offline_e2e,
    }


def run_cert_b(smoke_secs: float) -> dict[str, Any]:
    """Cert B: Live 24-symbol Bybit+Binance smoke capture -> release engine (24p) -> Web :8794 (RSS) -> Telegram Tier100."""
    bin_path = _release_binary()
    expected_24 = set(feeder.resolve_symbols("v43"))
    assert len(expected_24) == 24

    with tempfile.TemporaryDirectory(prefix="va4_cert_b_") as tmp:
        tdir = Path(tmp)
        tape_path = tdir / "live_smoke_24.ndjson"
        vault_dir = tdir / "vault_v4"
        out_jsonl = tdir / "v4_smoke_events.jsonl"
        sum_json = tdir / "v4_smoke_summary.json"
        tg_state = tdir / "v4_tg_state.json"

        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        rec_proc = subprocess.run(
            [
                sys.executable, "-B", str(REPO_ROOT / "scripts" / "tools" / "record_raw_tape.py"),
                "--output", str(tape_path), "--no-gzip", "--universe", "v4",
                "--max-secs", f"{smoke_secs:.1f}", "--min-free-gb", "0.1",
            ],
            cwd=str(REPO_ROOT), env=env, capture_output=True, text=True,
            timeout=max(120, int(smoke_secs) + 120), check=False,
        )
        assert rec_proc.returncode == 0, f"live recorder failed rc={rec_proc.returncode}: {rec_proc.stderr}"

        ver_proc = subprocess.run(
            [sys.executable, "-B", str(REPO_ROOT / "scripts" / "tools" / "record_raw_tape.py"), "--verify", str(tape_path)],
            cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, timeout=60, check=False,
        )
        assert ver_proc.returncode == 0, f"tape verify failed: {ver_proc.stdout} {ver_proc.stderr}"
        ver_rep = json.loads(ver_proc.stdout)
        assert ver_rep["ok"] is True and int(ver_rep["malformed_lines"]) == 0

        spec_syms: set[str] = set()
        book_counts: Counter[str] = Counter()
        bbo_counts: Counter[str] = Counter()
        feeder_status_tape = 0
        total_events = 0
        with tape_path.open("r", encoding="utf-8") as fh:
            for ln in fh:
                s = ln.strip()
                if not s:
                    continue
                ev = json.loads(s)
                total_events += 1
                et, sym = ev.get("type"), str(ev.get("symbol") or "")
                if et == "Spec":
                    spec_syms.add(sym)
                elif et == "BookL2":
                    book_counts[sym] += 1
                elif et == "OracleBbo":
                    bbo_counts[sym] += 1
                elif et == "feeder_status":
                    feeder_status_tape += 1

        assert spec_syms == expected_24, f"missing specs: {expected_24 - spec_syms}"
        missing_book = sorted(sym for sym in expected_24 if book_counts[sym] <= 0)
        missing_bbo = sorted(sym for sym in expected_24 if bbo_counts[sym] <= 0)
        assert not missing_book, f"symbols missing Bybit BookL2: {missing_book}"
        assert not missing_bbo, f"symbols missing Binance OracleBbo: {missing_bbo}"
        assert feeder_status_tape > 0, "expected feeder_status > 0 during live capture"

        with tape_path.open("rb") as stdin_fh:
            eng_proc = subprocess.run(
                [
                    str(bin_path), "paper-live-ablation", "--input", "-", "--rtt-ms", "4.0",
                    "--pulse-secs", "60", "--tiers", "100,200,1000,2000",
                    "--vault-dir", str(vault_dir), "--out-jsonl", str(out_jsonl),
                    "--summary-json", str(sum_json), "--no-post-close-telemetry",
                ],
                cwd=str(REPO_ROOT), stdin=stdin_fh, capture_output=True, text=True, timeout=120, check=False,
            )
        assert eng_proc.returncode == 0, f"release engine failed rc={eng_proc.returncode}: {eng_proc.stderr}"
        summary = json.loads(sum_json.read_text(encoding="utf-8"))
        assert int(summary["specs_loaded"]) == 24
        assert int(summary["malformed_lines"]) == 0
        assert int(summary["m_cum_ref"]) == M_CUM_V4 == 344
        assert int(summary["global_max_abs_drift_e8"]) == 0
        assert len(summary["portfolios"]) == 64
        v_check = _validate_vaults(vault_dir, expected_syms_present=True, require_feeder_status=True, check_mid_e8=True, require_market_pulses=True, expect_no_post_close=True)

        port = _find_free_port()
        web_proc, base_url = _start_web_proc(vault_dir, port)
        try:
            for route in ("/", "/matrix", "/legacy", "/health", "/api/status", "/api/audit", "/api/audit?format=text"):
                code, _, _ = _http_get(base_url, route)
                assert code == 200, f"GET {route} returned {code}"
            status = json.loads(_http_get(base_url, "/api/status")[2])
            assert status["status"] == "FINAL_SUMMARY"
            assert int(status["m_cum"]) == 344 and abs(float(status["t_crit"]) - 4.1806) < 1e-6
            assert "goal_100_to_150" in status and len(status["goal_100_to_150"]["arms"]) == 16
            assert status["feeder_health"]["events_count"] > 0
            assert status["mid_e8_coverage"]["source"] == "market_1m.jsonl"
            assert status["mid_e8_coverage"]["coverage_pct"] == 100.0
            _assert_anti_double_count(status)
            for arm, *_ in V4_ARMS:
                c_tr, _, _ = _http_get(base_url, f"/api/vault/{arm}/trades?tier=Tier100")
                assert c_tr == 200, f"/api/vault/{arm}/trades returned {c_tr}"
            for sym, arm in (("LTCUSDT", "M5HeavyCycleV2"), ("AAVEUSDT", "M4FortressV3")):
                c_kl, _, kl_b = _http_get(base_url, f"/api/klines?symbol={sym}&interval=5m&arm={arm}&tier=Tier100")
                assert c_kl == 200 and json.loads(kl_b)["symbol"] == sym
            purged_arm = "M1" + "Ref"
            purged_tier = "Micro" + "64"
            for bad in (
                "/api/vault/ALL/trades?tier=Tier100",
                "/api/vault/M3CycleV2/trades?tier=Todos",
                "/api/klines?symbol=ALL&interval=5m&arm=M3CycleV2&tier=Tier100",
                "/api/trades?arm=Todos&tier=Tier100",
                f"/api/vault/{purged_arm}/trades?tier=Tier100",
                f"/api/vault/M3CycleV2/trades?tier={purged_tier}",
                f"/api/klines?symbol={PURGED_M1_SYMS[4]}&interval=5m&arm=M3CycleV2&tier=Tier100",
            ):
                b_code, _, _ = _http_get(base_url, bad)
                assert b_code == 400, f"expected 400 on {bad}, got {b_code}"

            web_rss_mib = round(_process_rss_mib(web_proc), 2)
            assert 0.0 < web_rss_mib < 160.0, f"Web Observatory RSS out of bounds: {web_rss_mib} MiB"
        finally:
            _stop_proc(web_proc)

        tg_cmd = [
            sys.executable, "-B", str(REPO_ROOT / "scripts" / "vortex_alfa4_telegram.py"),
            "--vault-dir", str(vault_dir), "--state-file", str(tg_state),
            "--tiers", "Tier200", "--tp-tier", "Tier200", "--heartbeat-secs", "0", "--dry-run", "--once",
        ]
        tg1 = subprocess.run(tg_cmd, cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, encoding="utf-8", timeout=30, check=False)
        tg2 = subprocess.run(tg_cmd, cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, encoding="utf-8", timeout=30, check=False)
        assert tg1.returncode == 0 and tg2.returncode == 0
        assert "HEARTBEAT" not in tg1.stdout and "RESUMEN FINAL EOF" not in tg1.stdout
        for leak in ("Tier100", "Tier1000", "Tier2000", "$100", "$1,000", "$2,000"):
            assert leak not in tg1.stdout, f"Tier leak {leak!r} in Tier200 Telegram output"
        assert "[DRY-RUN TG]" not in tg2.stdout, "Telegram pass 2 emitted duplicate messages!"

        spot_syms = {
            s: {"book": book_counts[s], "bbo": bbo_counts[s]}
            for s in ("BTCUSDT", "1000PEPEUSDT", "SOLUSDT", "LTCUSDT", "STRKUSDT", "EDENUSDT", "AAVEUSDT")
        }
        return {
            "smoke_secs": smoke_secs,
            "tape_events": total_events,
            "feeder_status_tape": feeder_status_tape,
            "specs": len(spec_syms),
            "bybit_24_24": True,
            "binance_24_24": True,
            "min_book": min(book_counts[s] for s in expected_24),
            "min_bbo": min(bbo_counts[s] for s in expected_24),
            "spot_syms": spot_syms,
            "engine_events": summary["events_total"],
            "portfolios": len(summary["portfolios"]),
            "m_cum_ref": summary["m_cum_ref"],
            "market_1m_pulses": v_check["market_1m_pulses"],
            "regime_pulses_counts": v_check["regime_pulses_counts"],
            "feeder_status_vault_min": min(v_check["feeder_status_counts"].values()),
            "post_close_events_total": sum(v_check["post_close_counts"].values()),
            "echo_zero_count": v_check["echo_zero_count"],
            "mid_e8_coverage_pct": status["mid_e8_coverage"]["coverage_pct"],
            "web_rss_mib": web_rss_mib,
            "drift_e8": summary["global_max_abs_drift_e8"],
            "tg_pass1_msgs": tg1.stdout.count("[DRY-RUN TG]"),
            "tg_pass2_msgs": tg2.stdout.count("[DRY-RUN TG]"),
        }


def _spec_event(sym: str, ts_ns: int = 1) -> dict[str, Any]:
    if sym == "1000PEPEUSDT":
        tick, step, mqty = 100, 100 * E8, 100 * E8
    elif sym == "DOGEUSDT":
        tick, step, mqty = 10_000, E8, E8
    elif sym == "BTCUSDT":
        tick, step, mqty = 10_000_000, 100_000, 100_000
    else:
        tick, step, mqty = 100_000, 10_000_000, 10_000_000
    return {
        "type": "Spec", "recv_ns": ts_ns, "exch_ns": ts_ns, "symbol": sym,
        "tick_size_e8": tick, "qty_step_e8": step, "min_order_qty_e8": mqty,
        "min_notional_e8": 5 * E8, "funding_interval_mins": 480,
    }


def _seed_all_book_mids(syms: list[str], ts_ns: int = 900_000_000) -> list[dict[str, Any]]:
    overrides = {
        "SOLUSDT": (100 * E8, 1_000_000, 100 * E8),
        "LTCUSDT": (100 * E8, 1_000_000, 100 * E8),
        "DOGEUSDT": (20_000_000, 10_000, 1_000 * E8),
        "1000PEPEUSDT": (1_000_000, 100, 50_000 * E8),
        "BTCUSDT": (50_000 * E8, 10_000_000, E8),
    }
    out: list[dict[str, Any]] = []
    for idx, sym in enumerate(syms):
        if sym in overrides:
            px, tick, qty = overrides[sym]
        else:
            px, tick, qty = (10 + (idx % 20)) * E8, 100_000, 100 * E8
        out.append({"type": "BookL2", "recv_ns": ts_ns + idx, "exch_ns": ts_ns + idx, "symbol": sym, "bids": [[px, qty]], "asks": [[px + tick, qty]]})
    return out


def _open_flow_events(sym: str, px: int, tick: int, t0: int, q0: int) -> list[dict[str, Any]]:
    delta = max(tick, px // 500)
    q1 = q0 * 2
    return [
        {"type": "OracleBbo", "recv_ns": t0, "exch_ns": t0, "symbol": sym, "bid_e8": px, "ask_e8": px + tick, "bid_qty_e8": q0, "ask_qty_e8": q0},
        {"type": "BookL2", "recv_ns": t0, "exch_ns": t0, "symbol": sym, "bids": [[px, q0]], "asks": [[px + tick, q0]]},
        {"type": "BookL2", "recv_ns": t0 + 1_000_000_000, "exch_ns": t0 + 1_000_000_000, "symbol": sym, "bids": [[px + delta, q0]], "asks": [[px + delta + tick, q0]]},
        {"type": "BookL2", "recv_ns": t0 + 2_000_000_000, "exch_ns": t0 + 2_000_000_000, "symbol": sym, "bids": [[px, q0]], "asks": [[px + tick, q0]]},
        {"type": "OracleBbo", "recv_ns": t0 + 2_000_000_000, "exch_ns": t0 + 2_000_000_000, "symbol": sym, "bid_e8": px, "ask_e8": px + tick, "bid_qty_e8": q0, "ask_qty_e8": q0},
        {"type": "OracleBbo", "recv_ns": t0 + 4_005_000_000, "exch_ns": t0 + 4_005_000_000, "symbol": sym, "bid_e8": px + delta, "ask_e8": px + delta + tick, "bid_qty_e8": q0, "ask_qty_e8": q0},
        {"type": "OracleTrade", "recv_ns": t0 + 4_010_000_000, "exch_ns": t0 + 4_010_000_000, "symbol": sym, "side": "Long", "price_e8": px + delta, "qty_e8": q0 // 2},
        {"type": "BookL2", "recv_ns": t0 + 4_020_000_000, "exch_ns": t0 + 4_020_000_000, "symbol": sym, "bids": [[px, q1]], "asks": [[px + tick, E8]]},
        {"type": "Trade", "recv_ns": t0 + 4_030_000_000, "exch_ns": t0 + 4_030_000_000, "symbol": sym, "side": "Short", "price_e8": px, "qty_e8": q1 + q0},
    ]


def _run_chaos_1_and_2(bin_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    syms_24 = list(feeder.resolve_symbols("v43"))
    base_specs = [_spec_event(s, i + 1) for i, s in enumerate(syms_24)]
    base_mids = _seed_all_book_mids(syms_24, ts_ns=900_000_000)
    btc_spec = {"type": "OracleBbo", "recv_ns": 1_000_000_000, "exch_ns": 1_000_000_000, "symbol": "BTCUSDT", "bid_e8": 50_000 * E8, "ask_e8": 50_001 * E8, "bid_qty_e8": E8, "ask_qty_e8": E8}
    fs_ev = {"type": "feeder_status", "recv_ns": 1_100_000_000, "exch_ns": 1_100_000_000, "status": "HEALTH", "detail": "chaos_ok"}

    # Chaos 1: Corrupt lines + DECOYUSDT intruder + BTCUSDT bursts + passive TP -> BG-01 all 10 arms
    with tempfile.TemporaryDirectory(prefix="va4_chaos1_") as tmp:
        tdir = Path(tmp)
        tape_p, vault_d = tdir / "chaos1.ndjson", tdir / "vault"
        sum_p, ev_p = tdir / "sum.json", tdir / "ev.jsonl"
        c1_events = base_specs + base_mids + [_spec_event("DECOYUSDT", 50), btc_spec, fs_ev]
        c1_events += _open_flow_events("DECOYUSDT", 40 * E8, 100_000, 1_000_000_000, 100 * E8)
        c1_events += _open_flow_events("BTCUSDT", 50_000 * E8, 10_000_000, 1_000_000_000, E8)
        c1_events += _open_flow_events("SOLUSDT", 100 * E8, 1_000_000, 1_000_000_000, 100 * E8)
        c1_events.append({"type": "BookL2", "recv_ns": 7_000_000_000, "exch_ns": 7_000_000_000, "symbol": "SOLUSDT", "bids": [[100 * E8 + 1_500_000, 10 * E8]], "asks": [[100 * E8 + 16_000_000, 10 * E8]]})
        c1_events.append({"type": "Trade", "recv_ns": 7_100_000_000, "exch_ns": 7_100_000_000, "symbol": "SOLUSDT", "side": "Long", "price_e8": 100 * E8 + 18_000_000, "qty_e8": 2_000 * E8})
        c1_events.append({"type": "BookL2", "recv_ns": 69_000_000_000, "exch_ns": 69_000_000_000, "symbol": "SOLUSDT", "bids": [[100 * E8, 10 * E8]], "asks": [[101 * E8, 10 * E8]]})
        c1_events.sort(key=lambda e: int(e["recv_ns"]))
        raw_lines = [json.dumps(e, separators=(",", ":")) for e in c1_events]
        bad_lines = ["{corrupt_json", '{"type":"BookL2","truncated":', "[1,2,3]", '{"type":"Spec"']
        raw_lines = raw_lines[:5] + bad_lines[:2] + raw_lines[5:12] + bad_lines[2:] + raw_lines[12:]
        tape_p.write_text("\n".join(raw_lines) + "\n", encoding="utf-8")

        p1 = subprocess.run(
            [str(bin_path), "paper-live-ablation", "--input", str(tape_p), "--rtt-ms", "4.0", "--pulse-secs", "30",
             "--tiers", "100,200,1000,2000", "--vault-dir", str(vault_d), "--out-jsonl", str(ev_p),
             "--summary-json", str(sum_p), "--no-post-close-telemetry"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60, check=False,
        )
        assert p1.returncode == 0, f"Chaos 1 failed rc={p1.returncode}: {p1.stderr}"
        s1 = json.loads(sum_p.read_text(encoding="utf-8"))
        assert int(s1["malformed_lines"]) == len(bad_lines)
        assert int(s1["m_cum_ref"]) == 344
        assert len(s1["portfolios"]) == 64
        assert int(s1["global_max_abs_drift_e8"]) == 0
        v1 = _validate_vaults(vault_d, expected_syms_present=True, require_feeder_status=True, check_mid_e8=True, require_market_pulses=True, expect_no_post_close=True, require_bg01_all_arms=True)
        c1_res = {
            "rc": p1.returncode,
            "malformed_lines": s1["malformed_lines"],
            "portfolios": len(s1["portfolios"]),
            "market_1m_pulses": v1["market_1m_pulses"],
            "post_close_total": sum(v1["post_close_counts"].values()),
            "bg01_total": sum(v1["bg01_counts"].values()),
            "drift_e8": s1["global_max_abs_drift_e8"],
            "echo_zero": v1["echo_zero_count"],
            "decoy_btc_trades": 0,
        }

    # Chaos 2: Abrupt EOF with open positions simultaneously in 3 Ref AND 7 non-Ref arms across M3/M5/M4
    with tempfile.TemporaryDirectory(prefix="va4_chaos2_") as tmp:
        tdir = Path(tmp)
        tape_p, vault_d = tdir / "chaos2.ndjson", tdir / "vault"
        sum_p, ev_p = tdir / "sum.json", tdir / "ev.jsonl"
        c2_events = base_specs + base_mids + [btc_spec, fs_ev]
        c2_events += _open_flow_events("DOGEUSDT", 20_000_000, 10_000, 1_000_000_000, 1_000 * E8)
        c2_events += _open_flow_events("SOLUSDT", 100 * E8, 1_000_000, 1_000_000_000, 100 * E8)
        c2_events += _open_flow_events("LTCUSDT", 100 * E8, 1_000_000, 1_000_000_000, 100 * E8)
        c2_events += _open_flow_events("EDENUSDT", 5 * E8, 100_000, 1_000_000_000, 500 * E8)
        c2_events.sort(key=lambda e: int(e["recv_ns"]))
        tape_p.write_text("\n".join(json.dumps(e, separators=(",", ":")) for e in c2_events) + "\n", encoding="utf-8")

        p2 = subprocess.run(
            [str(bin_path), "paper-live-ablation", "--input", str(tape_p), "--rtt-ms", "0.0", "--pulse-secs", "30",
             "--tiers", "100,200,1000,2000", "--vault-dir", str(vault_d), "--out-jsonl", str(ev_p),
             "--summary-json", str(sum_p)],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60, check=False,
        )
        assert p2.returncode == 0, f"Chaos 2 failed rc={p2.returncode}: {p2.stderr}"
        s2 = json.loads(sum_p.read_text(encoding="utf-8"))
        assert int(s2["global_max_abs_drift_e8"]) == 0
        assert len(s2["portfolios"]) == 64
        assert all(int(p["active_slots"]) == 0 for p in s2["portfolios"]), "open positions left after EOF!"
        eof_arms: Counter[str] = Counter()
        for arm, vdir, *_ in V4_ARMS:
            for ln in (vault_d / vdir / "trades.jsonl").read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    tr = json.loads(ln)
                    if tr["exit_reason"] == "EndOfStreamMtm":
                        assert int(tr["exit_queue_wait_ms"]) == 0, f"{vdir}: EOF MTM exit_queue_wait_ms != 0"
                        eof_arms[arm] += 1
        assert EXPECTED_REF_ARMS.issubset(eof_arms.keys()), f"missing EOF closes on Ref arms: {eof_arms}"
        assert EXPECTED_CYCLE_ARMS.issubset(eof_arms.keys()), f"missing EOF closes on Cycle/Target/Manual arms: {eof_arms}"
        assert len(eof_arms) == 16, f"expected 16/16 arms with EndOfStreamMtm, got {eof_arms}"
        _validate_vaults(vault_d, expected_syms_present=True, require_feeder_status=True, check_mid_e8=True, require_market_pulses=False, expect_no_post_close=False)
        c2_res = {
            "rc": p2.returncode,
            "eof_closes_total": sum(eof_arms.values()),
            "arms_with_eof_mtm": len(eof_arms),
            "open_positions_after": 0,
            "drift_e8": s2["global_max_abs_drift_e8"],
        }

    return c1_res, c2_res


def _run_chaos_3_and_4(bin_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    syms_24 = list(feeder.resolve_symbols("v43"))
    base_specs = [_spec_event(s, i + 1) for i, s in enumerate(syms_24)]
    base_mids = _seed_all_book_mids(syms_24, ts_ns=900_000_000)
    btc_spec = {"type": "OracleBbo", "recv_ns": 1_000_000_000, "exch_ns": 1_000_000_000, "symbol": "BTCUSDT", "bid_e8": 50_000 * E8, "ask_e8": 50_001 * E8, "bid_qty_e8": E8, "ask_qty_e8": E8}
    fs_ev = {"type": "feeder_status", "recv_ns": 1_100_000_000, "exch_ns": 1_100_000_000, "status": "HEALTH", "detail": "chaos3_ok"}

    # Chaos 3: Concurrent engine writes + 4 HTTP workers (V4.3 routes) + sequential Telegram dry-run (Tier100, hb=0)
    with tempfile.TemporaryDirectory(prefix="va4_chaos3_") as tmp:
        tdir = Path(tmp)
        vault_d = tdir / "vault"
        tg_state = tdir / "tg_state.json"
        sum_p, ev_p = tdir / "sum.json", tdir / "ev.jsonl"
        port = _find_free_port()
        web_proc, base_url = _start_web_proc(vault_d, port)
        stop_ev = threading.Event()
        errors: list[str] = []
        http_reqs = [0]
        tg_runs = [0]
        lock = threading.Lock()
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        def http_worker(wid: int) -> None:
            routes = (
                "/",
                "/matrix",
                "/legacy",
                "/api/status",
                "/api/audit",
                "/api/audit?format=text",
                "/api/vault/M4FortressV3/trades?tier=Tier100",
                "/api/klines?symbol=SOLUSDT&interval=5m&arm=M4FortressV3&tier=Tier100",
            )
            idx = wid
            while not stop_ev.is_set():
                r = routes[idx % len(routes)]
                idx += 1
                try:
                    code, _, body = _http_get(base_url, r, timeout=3.0)
                    if code != 200:
                        with lock:
                            errors.append(f"HTTP {code} on {r}")
                    elif r.startswith("/api/") and "format=text" not in r:
                        json.loads(body)
                    with lock:
                        http_reqs[0] += 1
                except Exception as exc:
                    with lock:
                        errors.append(f"HTTP err {r}: {exc}")
                time.sleep(0.02)

        def tg_worker() -> None:
            while not stop_ev.is_set():
                res = subprocess.run(
                    [
                        sys.executable, "-B", str(REPO_ROOT / "scripts" / "vortex_alfa4_telegram.py"),
                        "--vault-dir", str(vault_d), "--state-file", str(tg_state),
                        "--tiers", "Tier200", "--tp-tier", "Tier200", "--heartbeat-secs", "0", "--dry-run", "--once",
                    ],
                    cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, timeout=20, check=False,
                )
                with lock:
                    tg_runs[0] += 1
                    if res.returncode != 0:
                        errors.append(f"TG rc={res.returncode}: {res.stderr}")
                    elif "HEARTBEAT" in res.stdout or "RESUMEN FINAL EOF" in res.stdout:
                        errors.append(f"TG unexpected summary in Tier200/hb=0 mode: {res.stdout[:200]}")
                time.sleep(0.25)

        eng_proc = subprocess.Popen(
            [str(bin_path), "paper-live-ablation", "--input", "-", "--rtt-ms", "4.0", "--pulse-secs", "1",
             "--tiers", "100,200,1000,2000", "--vault-dir", str(vault_d), "--out-jsonl", str(ev_p),
             "--summary-json", str(sum_p), "--no-post-close-telemetry"],
            cwd=str(REPO_ROOT), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        try:
            with ExitStack() as stack:
                pool = stack.enter_context(ThreadPoolExecutor(max_workers=5))
                futs = [pool.submit(http_worker, i) for i in range(4)] + [pool.submit(tg_worker)]
                try:
                    assert eng_proc.stdin is not None
                    init_evs = sorted(
                        base_specs + base_mids + [btc_spec, fs_ev] + _open_flow_events("SOLUSDT", 100 * E8, 1_000_000, 1_000_000_000, 100 * E8),
                        key=lambda e: int(e["recv_ns"]),
                    )
                    for ev in init_evs:
                        eng_proc.stdin.write(json.dumps(ev, separators=(",", ":")) + "\n")
                    eng_proc.stdin.flush()
                    for sec in range(6, 12):
                        ev = {"type": "BookL2", "recv_ns": sec * 1_000_000_000, "exch_ns": sec * 1_000_000_000, "symbol": "SOLUSDT",
                              "bids": [[100 * E8 + (sec % 2) * 100_000, 10 * E8]], "asks": [[100 * E8 + 200_000, 10 * E8]]}
                        eng_proc.stdin.write(json.dumps(ev, separators=(",", ":")) + "\n")
                        eng_proc.stdin.flush()
                        time.sleep(0.35)
                    eng_proc.stdin.close()
                    _, eng_err = eng_proc.communicate(timeout=30)
                    assert eng_proc.returncode == 0, f"Chaos 3 engine rc={eng_proc.returncode}: {eng_err}"
                    assert "os error 5" not in eng_err and "PermissionDenied" not in eng_err
                finally:
                    stop_ev.set()
                    for f in futs:
                        f.result(timeout=25)
            assert not errors, f"Chaos 3 concurrent errors: {errors[:5]}"
            for route in ("/", "/matrix", "/legacy", "/api/status"):
                r_code, _, _ = _http_get(base_url, route)
                assert r_code == 200, f"Chaos 3 final GET {route} returned {r_code}"
            fin = json.loads(_http_get(base_url, "/api/status")[2])
            assert fin["status"] == "FINAL_SUMMARY" and int(fin["m_cum"]) == 344 and int(fin["global_max_abs_drift_e8"]) == 0
            assert len(fin["portfolios"]) == 64
            assert int(fin["post_close_summary"]["total"]) == 0
            assert fin["mid_e8_coverage"]["source"] == "market_1m.jsonl"
            _assert_anti_double_count(fin)
            _validate_vaults(vault_d, expected_syms_present=True, require_feeder_status=True, check_mid_e8=True, require_market_pulses=True, expect_no_post_close=True)
            tracemalloc.start()
            try:
                _ = VaultObservatoryStore(vault_dir=vault_d).get_audit_payload()
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            c3_peak_mib = round(peak / (1024.0 * 1024.0), 3)
            assert peak < 25 * 1024 * 1024, f"Chaos 3 tracemalloc peak {c3_peak_mib} MiB >= 25 MiB"
            c3_res = {
                "rc": 0,
                "http_requests": http_reqs[0],
                "tg_polls": tg_runs[0],
                "errors": 0,
                "final_status": fin["status"],
                "m_cum": fin["m_cum"],
                "portfolios": len(fin["portfolios"]),
                "post_close_total": fin["post_close_summary"]["total"],
                "mid_source": fin["mid_e8_coverage"]["source"],
                "tracemalloc_peak_mib": c3_peak_mib,
                "drift_e8": 0,
            }
        finally:
            _stop_proc(web_proc)

    # Chaos 4: deploy/v4 bash -n + --dry-run + real git archive cleanliness
    bash_exe = _find_git_bash()
    for sh_name in ("install_v4_tokio.sh", "run_v4_168h.sh", "run_v4_web.sh"):
        syn = subprocess.run([bash_exe, "-n", f"deploy/v4/{sh_name}"], cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert syn.returncode == 0, f"bash -n {sh_name} failed: {syn.stderr}"
    dry = subprocess.run([bash_exe, "deploy/v4/install_v4_tokio.sh", "--dry-run", "--repo-dir", ".", "--skip-build"],
                         cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
    assert dry.returncode == 0, f"install_v4_tokio.sh --dry-run failed: {dry.stderr}"

    with tempfile.TemporaryDirectory(prefix="va4_chaos4_") as tmp:
        tar_path = Path(tmp) / "vortex_v4.tar.gz"
        arc = subprocess.run(["git", "archive", "--format=tar.gz", "--output", str(tar_path), "HEAD"],
                             cwd=str(REPO_ROOT), capture_output=True, text=True, check=False)
        assert arc.returncode == 0 and tar_path.is_file(), f"git archive failed: {arc.stderr}"
        with tarfile.open(tar_path, "r:gz") as tf:
            names = tf.getnames()
        bad_arc = [n for n in names if n == ".env" or n.endswith("/.env") or n.startswith(("data_local", "target/", "target\\")) or "__pycache__" in n]
        assert not bad_arc, f"git archive contains forbidden entries: {bad_arc}"
        c4_res = {"bash_syntax_ok": 3, "installer_dry_run_rc": dry.returncode, "git_archive_entries": len(names), "forbidden_archive_entries": 0}

    return c3_res, c4_res


def run_cert_c() -> dict[str, Any]:
    bin_path = _release_binary()
    c1, c2 = _run_chaos_1_and_2(bin_path)
    c3, c4 = _run_chaos_3_and_4(bin_path)
    return {"chaos_1": c1, "chaos_2": c2, "chaos_3": c3, "chaos_4": c4}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="VORTEX-ALFA-4.3 Pre-Deployment E2E + Chaos Certifier")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--full", action="store_true", help="Run Cert A + live Cert B (180s) + Cert C (Chaos 1-4)")
    mode.add_argument("--offline-only", action="store_true", help="Run offline Cert A + Cert C (Chaos 1-4) only")
    ap.add_argument("--smoke-secs", type=float, default=180.0, help="Live capture duration in seconds for Cert B (default: 180.0)")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    run_full = bool(args.full) or not bool(args.offline_only)
    report: dict[str, Any] = {"mode": "full" if run_full else "offline-only", "cert_a": run_cert_a()}
    print(f"[CERT A PASS] {json.dumps(report['cert_a'], ensure_ascii=True)}")
    if run_full:
        report["cert_b"] = run_cert_b(args.smoke_secs)
        print(f"[CERT B PASS] {json.dumps(report['cert_b'], ensure_ascii=True)}")
    report["cert_c"] = run_cert_c()
    print(f"[CERT C PASS] {json.dumps(report['cert_c'], ensure_ascii=True)}")
    print(f"[CERTIFY V4 SUMMARY] {json.dumps(report, ensure_ascii=True)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
