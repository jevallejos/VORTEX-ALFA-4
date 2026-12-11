#!/usr/bin/env python3
"""Pre-deployment E2E, anti-cross-contamination, 4 Leyes D, and Chaos certifier for VORTEX-ALFA-4.

Pure Python 3 stdlib (`--full` and `--offline-only`).
Cleans 100% of temporary directories under %TEMP%/TMPDIR on exit.
"""

from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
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
from typing import Any
import urllib.error
import urllib.request

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import live_feeder_bybit as feeder  # noqa: E402
from web_observatory import E8, M_CUM_V4, T_CRIT_V4, V4_ARMS  # noqa: E402

DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
EXPECTED_TIERS = ("Micro64", "Tier500", "Control2000")
EXPECTED_ARM_VAULTS = {vdir for _, vdir, *_ in V4_ARMS}
EXPECTED_REF_ARMS = {arm for arm, _, _, _, tr_on, *_ in V4_ARMS if tr_on}
EXPECTED_CYCLE_ARMS = {arm for arm, _, _, _, tr_on, *_ in V4_ARMS if not tr_on}
EXPECTED_UNIVERSE_COUNTS = {
    "M3_Ref": 12,
    "M1_Ref": 12,
    "M1_CycleV1": 12,
    "M1_CycleV2": 12,
    "M1_CycleV3": 12,
    "M4_Ref": 18,
    "M4_CycleV1": 18,
    "M4_CycleV2": 18,
    "M4_CycleV3": 18,
}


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
        ("sniper-" + "tokio(?!-v4)", r"sniper-" + r"tokio(?![-_]?v4)"),
    )
    return tuple((lbl, re.compile(pat)) for lbl, pat in specs)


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
        except Exception:
            pass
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
    assert len(ports) == 27, f"expected 27 portfolios, got {len(ports)}"
    for p in ports:
        op_e8 = int(p["op_wallet_e8"])
        up_e8 = int(p["upnl_e8"])
        vl_e8 = int(p["vault_locked_e8"])
        eq_e8 = int(p["e_total_mtm_e8"])
        assert eq_e8 == op_e8 + up_e8 + vl_e8, f"E_total_MTM_e8 mismatch on {p['arm']}/{p['tier']}"
        diff_usd = abs(float(p["equity_mtm_usd"]) - (float(p["op_wallet_usd"]) + float(p["upnl_usd"]) + float(p["vault_locked_usd"])))
        assert diff_usd < 1e-6, f"USD anti-double-count diff={diff_usd} on {p['arm']}/{p['tier']}"


def _validate_vaults(vault_dir: Path, expected_syms_present: bool = True) -> dict[str, Any]:
    sum_all_path = vault_dir / "summary_all.json"
    latest_path = vault_dir / "latest_state.json"
    assert sum_all_path.is_file(), f"missing {sum_all_path}"
    assert latest_path.is_file(), f"missing {latest_path}"
    sum_all = json.loads(sum_all_path.read_text(encoding="utf-8"))
    assert int(sum_all["global_max_abs_drift_e8"]) == 0
    arm_vaults = sum_all.get("arm_vaults") or []
    assert len(arm_vaults) == 9, f"expected 9 arm_vaults, got {len(arm_vaults)}"

    actual_dirs = {p.name for p in vault_dir.iterdir() if p.is_dir()}
    assert actual_dirs == EXPECTED_ARM_VAULTS, f"vault dirs mismatch: {actual_dirs}"

    regime_sym_counts: dict[str, int] = {}
    for _, vdir, *_ in V4_ARMS:
        vp = vault_dir / vdir
        for fn in ("trades.jsonl", "events.jsonl", "regime_1m.jsonl", "summary.json"):
            assert (vp / fn).is_file(), f"missing {vp / fn}"
        arm_sum = json.loads((vp / "summary.json").read_text(encoding="utf-8"))
        assert int(arm_sum["max_abs_drift_e8"]) == 0
        for ln in (vp / "trades.jsonl").read_text(encoding="utf-8").splitlines():
            if ln.strip():
                tr = json.loads(ln)
                assert tr["symbol"] != "BTCUSDT", f"BTCUSDT traded in {vdir}"
                assert tr["symbol"] != "DECOYUSDT", f"DECOYUSDT traded in {vdir}"
                assert int(tr["drift_e8"]) == 0
        reg_lines = [json.loads(ln) for ln in (vp / "regime_1m.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        if reg_lines:
            syms = [s["symbol"] for s in (reg_lines[-1].get("symbols") or [])]
            assert "BTCUSDT" not in syms, f"BTCUSDT found in {vdir} regime_1m"
            assert "DECOYUSDT" not in syms, f"DECOYUSDT found in {vdir} regime_1m"
            if expected_syms_present:
                assert len(syms) == EXPECTED_UNIVERSE_COUNTS[vdir], f"{vdir}: expected {EXPECTED_UNIVERSE_COUNTS[vdir]} symbols, got {len(syms)}"
            regime_sym_counts[vdir] = len(syms)
    return {"sum_all": sum_all, "regime_sym_counts": regime_sym_counts}


def run_cert_a() -> dict[str, Any]:
    """Cert A: Static V3 anti-cross-contamination audit + 4 Leyes D verification."""
    patterns = _v3_patterns()
    v3_hits: list[str] = []
    scan_roots = (REPO_ROOT / "src", REPO_ROOT / "scripts", REPO_ROOT / "deploy" / "v4", REPO_ROOT / "Cargo.toml")
    scanned_v3_files = 0
    for root in scan_roots:
        files = [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
        for path in files:
            scanned_v3_files += 1
            txt = path.read_text(encoding="utf-8", errors="replace")
            rel = path.relative_to(REPO_ROOT).as_posix()
            for idx, line in enumerate(txt.splitlines(), 1):
                for lbl, rx in patterns:
                    if rx.search(line):
                        v3_hits.append(f"{rel}:{idx}: {lbl}")

    assert not v3_hits, f"V3 contamination detected: {v3_hits[:10]}"

    rs_files = sorted((REPO_ROOT / "src").rglob("*.rs"))
    rs_counts = [(len(p.read_text(encoding="utf-8").splitlines()), p.relative_to(REPO_ROOT).as_posix()) for p in rs_files]
    max_lines, max_file = max(rs_counts)
    assert max_lines <= 350, f"Law 3 violation: {max_file} has {max_lines} > 350 lines"
    for lim, rel in ((180, "src/interfaces/cli.rs"), (250, "src/domain/volatility.rs"), (250, "src/domain/portfolio_metrics.rs")):
        cnt = dict((r, c) for c, r in rs_counts)[rel]
        assert cnt <= lim, f"Law 3 special cap violation: {rel} has {cnt} > {lim}"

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
        if any(part in {".git", "target"} for part in item.parts):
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
    dl_items = [p.relative_to(REPO_ROOT).as_posix() for p in dl.rglob("*")] if dl.exists() else []
    assert not dl_items, f"data_local/ is not empty: {dl_items}"

    return {
        "scanned_v3_files": scanned_v3_files,
        "v3_hits": 0,
        "src_rs_files": len(rs_files),
        "max_rs_lines": max_lines,
        "max_rs_file": max_file,
        "cargo_deps": deps,
        "cargo_dev_deps": len(dev_deps),
        "forbidden_src_tokens": 0,
        "text_files_utf8_lf_checked": text_files_checked,
        "pycache_dirs": 0,
        "data_local_items": 0,
    }


def run_cert_b(smoke_secs: float) -> dict[str, Any]:
    """Cert B: Live 24-symbol Bybit+Binance smoke capture -> release engine -> Web :8794 -> Telegram V4."""
    bin_path = _release_binary()
    expected_24 = set(feeder.resolve_symbols("v4"))
    assert len(expected_24) == 24

    with tempfile.TemporaryDirectory(prefix="va4_cert_b_") as tmp:
        tdir = Path(tmp)
        tape_path = tdir / "live_smoke_24.ndjson"
        vault_dir = tdir / "vault_v4"
        out_jsonl = tdir / "v4_smoke_events.jsonl"
        sum_json = tdir / "v4_smoke_summary.json"
        trades_jsonl = tdir / "v4_smoke_trades.jsonl"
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

        assert spec_syms == expected_24, f"missing specs: {expected_24 - spec_syms}"
        missing_book = sorted(sym for sym in expected_24 if book_counts[sym] <= 0)
        missing_bbo = sorted(sym for sym in expected_24 if bbo_counts[sym] <= 0)
        assert not missing_book, f"symbols missing Bybit BookL2: {missing_book}"
        assert not missing_bbo, f"symbols missing Binance OracleBbo: {missing_bbo}"

        with tape_path.open("rb") as stdin_fh:
            eng_proc = subprocess.run(
                [
                    str(bin_path), "paper-live-ablation", "--input", "-", "--rtt-ms", "4.0",
                    "--pulse-secs", "60", "--tiers", "64,500,2000",
                    "--vault-dir", str(vault_dir), "--out-jsonl", str(out_jsonl),
                    "--summary-json", str(sum_json), "--trades-jsonl", str(trades_jsonl),
                ],
                cwd=str(REPO_ROOT), stdin=stdin_fh, capture_output=True, text=True, timeout=120, check=False,
            )
        assert eng_proc.returncode == 0, f"release engine failed rc={eng_proc.returncode}: {eng_proc.stderr}"
        summary = json.loads(sum_json.read_text(encoding="utf-8"))
        assert int(summary["specs_loaded"]) == 24
        assert int(summary["malformed_lines"]) == 0
        assert int(summary["m_cum_ref"]) == M_CUM_V4
        assert int(summary["global_max_abs_drift_e8"]) == 0
        assert len(summary["portfolios"]) == 27
        v_check = _validate_vaults(vault_dir, expected_syms_present=True)

        port = _find_free_port()
        web_proc, base_url = _start_web_proc(vault_dir, port)
        try:
            for route in ("/", "/legacy", "/health", "/api/status", "/api/audit", "/api/audit?format=text"):
                code, _, _ = _http_get(base_url, route)
                assert code == 200, f"GET {route} returned {code}"
            status = json.loads(_http_get(base_url, "/api/status")[2])
            assert status["status"] == "FINAL_SUMMARY"
            assert int(status["m_cum"]) == M_CUM_V4 and abs(float(status["t_crit"]) - T_CRIT_V4) < 1e-6
            _assert_anti_double_count(status)
            for arm, *_ in V4_ARMS:
                c_tr, _, _ = _http_get(base_url, f"/api/vault/{arm}/trades?tier=Micro64")
                assert c_tr == 200, f"/api/vault/{arm}/trades returned {c_tr}"
            for sym, arm in (("ZETAUSDT", "M1CycleV3"), ("AAVEUSDT", "M4CycleV3")):
                c_kl, _, kl_b = _http_get(base_url, f"/api/klines?symbol={sym}&interval=5m&arm={arm}&tier=Micro64")
                assert c_kl == 200 and json.loads(kl_b)["symbol"] == sym
            for bad in (
                "/api/vault/ALL/trades?tier=Micro64",
                "/api/vault/M1CycleV3/trades?tier=Todos",
                "/api/klines?symbol=ALL&interval=5m&arm=M1CycleV3&tier=Micro64",
                "/api/trades?arm=Todos&tier=Micro64",
            ):
                b_code, _, _ = _http_get(base_url, bad)
                assert b_code == 400, f"expected 400 on {bad}, got {b_code}"
        finally:
            _stop_proc(web_proc)

        tg_cmd = [
            sys.executable, "-B", str(REPO_ROOT / "scripts" / "vortex_alfa4_telegram.py"),
            "--vault-dir", str(vault_dir), "--state-file", str(tg_state),
            "--heartbeat-secs", "1", "--dry-run", "--once",
        ]
        tg1 = subprocess.run(tg_cmd, cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, timeout=30, check=False)
        tg2 = subprocess.run(tg_cmd, cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, timeout=30, check=False)
        assert tg1.returncode == 0 and tg2.returncode == 0
        assert "[DRY-RUN TG]" in tg1.stdout and "RESUMEN FINAL EOF" in tg1.stdout
        assert "[DRY-RUN TG]" not in tg2.stdout, "Telegram pass 2 emitted duplicate messages!"

        spot_syms = {s: {"book": book_counts[s], "bbo": bbo_counts[s]} for s in ("BTCUSDT", "1000PEPEUSDT", "ZETAUSDT", "IOTXUSDT", "STRKUSDT", "EDENUSDT", "AAVEUSDT")}
        return {
            "smoke_secs": smoke_secs,
            "tape_events": total_events,
            "specs": len(spec_syms),
            "bybit_24_24": True,
            "binance_24_24": True,
            "min_book": min(book_counts[s] for s in expected_24),
            "min_bbo": min(bbo_counts[s] for s in expected_24),
            "spot_syms": spot_syms,
            "engine_events": summary["events_total"],
            "regime_sym_counts": v_check["regime_sym_counts"],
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
    syms_24 = list(feeder.resolve_symbols("v4"))
    base_specs = [_spec_event(s, i + 1) for i, s in enumerate(syms_24)]
    btc_spec = {"type": "OracleBbo", "recv_ns": 1_000_000_000, "exch_ns": 1_000_000_000, "symbol": "BTCUSDT", "bid_e8": 50_000 * E8, "ask_e8": 50_001 * E8, "bid_qty_e8": E8, "ask_qty_e8": E8}

    # Chaos 1: Corrupt lines + DECOYUSDT intruder + BTCUSDT bursts
    with tempfile.TemporaryDirectory(prefix="va4_chaos1_") as tmp:
        tdir = Path(tmp)
        tape_p, vault_d = tdir / "chaos1.ndjson", tdir / "vault"
        sum_p, ev_p, tr_p = tdir / "sum.json", tdir / "ev.jsonl", tdir / "tr.jsonl"
        c1_events = base_specs + [_spec_event("DECOYUSDT", 50), btc_spec]
        c1_events += _open_flow_events("DECOYUSDT", 40 * E8, 100_000, 1_000_000_000, 100 * E8)
        c1_events += _open_flow_events("BTCUSDT", 50_000 * E8, 10_000_000, 1_000_000_000, E8)
        c1_events += _open_flow_events("SOLUSDT", 100 * E8, 1_000_000, 1_000_000_000, 100 * E8)
        c1_events.append({"type": "BookL2", "recv_ns": 65_000_000_000, "exch_ns": 65_000_000_000, "symbol": "SOLUSDT", "bids": [[100 * E8, 10 * E8]], "asks": [[101 * E8, 10 * E8]]})
        c1_events.sort(key=lambda e: int(e["recv_ns"]))
        raw_lines = [json.dumps(e, separators=(",", ":")) for e in c1_events]
        bad_lines = ["{corrupt_json", '{"type":"BookL2","truncated":', "[1,2,3]", '{"type":"Spec"']
        raw_lines = raw_lines[:5] + bad_lines[:2] + raw_lines[5:12] + bad_lines[2:] + raw_lines[12:]
        tape_p.write_text("\n".join(raw_lines) + "\n", encoding="utf-8")

        p1 = subprocess.run(
            [str(bin_path), "paper-live-ablation", "--input", str(tape_p), "--rtt-ms", "4.0", "--pulse-secs", "30",
             "--tiers", "64,500,2000", "--vault-dir", str(vault_d), "--out-jsonl", str(ev_p),
             "--summary-json", str(sum_p), "--trades-jsonl", str(tr_p)],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60, check=False,
        )
        assert p1.returncode == 0, f"Chaos 1 failed rc={p1.returncode}: {p1.stderr}"
        s1 = json.loads(sum_p.read_text(encoding="utf-8"))
        assert int(s1["malformed_lines"]) == len(bad_lines)
        assert int(s1["global_max_abs_drift_e8"]) == 0
        _validate_vaults(vault_d, expected_syms_present=True)
        c1_res = {"rc": p1.returncode, "malformed_lines": s1["malformed_lines"], "drift_e8": s1["global_max_abs_drift_e8"], "decoy_btc_trades": 0}

    # Chaos 2: Abrupt EOF with open positions simultaneously in Ref AND Cycle arms
    with tempfile.TemporaryDirectory(prefix="va4_chaos2_") as tmp:
        tdir = Path(tmp)
        tape_p, vault_d = tdir / "chaos2.ndjson", tdir / "vault"
        sum_p, ev_p, tr_p = tdir / "sum.json", tdir / "ev.jsonl", tdir / "tr.jsonl"
        c2_events = base_specs + [btc_spec]
        c2_events += _open_flow_events("DOGEUSDT", 20_000_000, 10_000, 1_000_000_000, 1_000 * E8)
        c2_events += _open_flow_events("SOLUSDT", 100 * E8, 1_000_000, 1_000_000_000, 100 * E8)
        c2_events += _open_flow_events("ZETAUSDT", 5 * E8, 100_000, 1_000_000_000, 500 * E8)
        c2_events.sort(key=lambda e: int(e["recv_ns"]))
        tape_p.write_text("\n".join(json.dumps(e, separators=(",", ":")) for e in c2_events) + "\n", encoding="utf-8")

        p2 = subprocess.run(
            [str(bin_path), "paper-live-ablation", "--input", str(tape_p), "--rtt-ms", "0.0", "--pulse-secs", "30",
             "--tiers", "64,500,2000", "--vault-dir", str(vault_d), "--out-jsonl", str(ev_p),
             "--summary-json", str(sum_p), "--trades-jsonl", str(tr_p)],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=60, check=False,
        )
        assert p2.returncode == 0, f"Chaos 2 failed rc={p2.returncode}: {p2.stderr}"
        s2 = json.loads(sum_p.read_text(encoding="utf-8"))
        assert int(s2["global_max_abs_drift_e8"]) == 0
        assert all(int(p["active_slots"]) == 0 for p in s2["portfolios"]), "open positions left after EOF!"
        eof_arms: Counter[str] = Counter()
        for ln in tr_p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                tr = json.loads(ln)
                if tr["exit_reason"] == "EndOfStreamMtm":
                    eof_arms[tr["arm"]] += 1
        assert EXPECTED_REF_ARMS.issubset(eof_arms.keys()), f"missing EOF closes on Ref arms: {eof_arms}"
        assert EXPECTED_CYCLE_ARMS.issubset(eof_arms.keys()), f"missing EOF closes on Cycle arms: {eof_arms}"
        _validate_vaults(vault_d, expected_syms_present=True)
        c2_res = {"rc": p2.returncode, "eof_closes_total": sum(eof_arms.values()), "arms_with_eof_mtm": len(eof_arms), "open_positions_after": 0, "drift_e8": s2["global_max_abs_drift_e8"]}

    return c1_res, c2_res


def _run_chaos_3_and_4(bin_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    syms_24 = list(feeder.resolve_symbols("v4"))
    base_specs = [_spec_event(s, i + 1) for i, s in enumerate(syms_24)]
    btc_spec = {"type": "OracleBbo", "recv_ns": 1_000_000_000, "exch_ns": 1_000_000_000, "symbol": "BTCUSDT", "bid_e8": 50_000 * E8, "ask_e8": 50_001 * E8, "bid_qty_e8": E8, "ask_qty_e8": E8}

    # Chaos 3: Concurrent engine writes + 4 HTTP workers + sequential Telegram dry-run
    with tempfile.TemporaryDirectory(prefix="va4_chaos3_") as tmp:
        tdir = Path(tmp)
        vault_d = tdir / "vault"
        tg_state = tdir / "tg_state.json"
        sum_p, ev_p, tr_p = tdir / "sum.json", tdir / "ev.jsonl", tdir / "tr.jsonl"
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
            routes = ("/api/status", "/api/audit", "/api/vault/M1CycleV3/trades?tier=Micro64", "/api/klines?symbol=SOLUSDT&interval=5m&arm=M1CycleV3&tier=Micro64")
            idx = wid
            while not stop_ev.is_set():
                r = routes[idx % len(routes)]
                idx += 1
                try:
                    code, _, body = _http_get(base_url, r, timeout=3.0)
                    if code != 200:
                        with lock:
                            errors.append(f"HTTP {code} on {r}")
                    else:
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
                    [sys.executable, "-B", str(REPO_ROOT / "scripts" / "vortex_alfa4_telegram.py"),
                     "--vault-dir", str(vault_d), "--state-file", str(tg_state), "--heartbeat-secs", "1", "--dry-run", "--once"],
                    cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, timeout=20, check=False,
                )
                with lock:
                    tg_runs[0] += 1
                    if res.returncode != 0:
                        errors.append(f"TG rc={res.returncode}: {res.stderr}")
                time.sleep(0.25)

        eng_proc = subprocess.Popen(
            [str(bin_path), "paper-live-ablation", "--input", "-", "--rtt-ms", "4.0", "--pulse-secs", "1",
             "--tiers", "64,500,2000", "--vault-dir", str(vault_d), "--out-jsonl", str(ev_p),
             "--summary-json", str(sum_p), "--trades-jsonl", str(tr_p)],
            cwd=str(REPO_ROOT), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        try:
            with ExitStack() as stack:
                pool = stack.enter_context(ThreadPoolExecutor(max_workers=5))
                futs = [pool.submit(http_worker, i) for i in range(4)] + [pool.submit(tg_worker)]
                try:
                    assert eng_proc.stdin is not None
                    for ev in base_specs + [btc_spec] + _open_flow_events("SOLUSDT", 100 * E8, 1_000_000, 1_000_000_000, 100 * E8):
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
            fin = json.loads(_http_get(base_url, "/api/status")[2])
            assert fin["status"] == "FINAL_SUMMARY" and int(fin["global_max_abs_drift_e8"]) == 0
            _assert_anti_double_count(fin)
            _validate_vaults(vault_d, expected_syms_present=True)
            c3_res = {"rc": 0, "http_requests": http_reqs[0], "tg_polls": tg_runs[0], "errors": 0, "final_status": fin["status"], "drift_e8": 0}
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
    ap = argparse.ArgumentParser(description="VORTEX-ALFA-4 Pre-Deployment E2E + Chaos Certifier")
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
