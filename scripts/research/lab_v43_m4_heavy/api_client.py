"""Read-only public REST client for Bybit V5 Linear and Binance USDT-M Futures."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import sys
import threading
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

from . import KLINE_LIMIT_1H, L5_ORDERBOOK_LIMIT

sys.dont_write_bytecode = True

BYBIT_BASE = "https://api.bybit.com"
BINANCE_BASE = "https://fapi.binance.com"
USER_AGENT = "vortex-alfa-v43-m4-heavy-scan"


class ApiTelemetry:
    """Thread-safe counter for HTTP requests, retries, and HTTP 429 hits."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests = 0
        self.retries = 0
        self.http_429_count = 0
        self.errors = 0

    def inc(self, field: str, delta: int = 1) -> None:
        with self._lock:
            setattr(self, field, getattr(self, field) + delta)

    def as_dict(self) -> dict[str, int]:
        with self._lock:
            return {
                "requests": self.requests,
                "retries": self.retries,
                "http_429_count": self.http_429_count,
                "errors": self.errors,
            }


class RateLimiter:
    """Thread-safe minimum-interval pacing gate to prevent HTTP 429 bursts."""

    def __init__(self, min_interval_s: float) -> None:
        self._min_interval_s = max(0.0, float(min_interval_s))
        self._lock = threading.Lock()
        self._next_ts = 0.0

    def wait(self) -> None:
        if self._min_interval_s <= 0.0:
            return
        with self._lock:
            now = time.monotonic()
            if now < self._next_ts:
                time.sleep(self._next_ts - now)
                now = time.monotonic()
            self._next_ts = now + self._min_interval_s


def http_get_json(
    url: str,
    *,
    timeout: float = 20.0,
    max_retries: int = 4,
    limiter: RateLimiter | None = None,
    telemetry: ApiTelemetry | None = None,
) -> Any:
    """Fetch JSON over HTTPS with conservative backoff and 429 tracking."""
    last_err: Exception | None = None
    for attempt in range(max_retries):
        if limiter is not None:
            limiter.wait()
        if telemetry is not None:
            telemetry.inc("requests")
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code == 429 and telemetry is not None:
                telemetry.inc("http_429_count")
            if exc.code in (429, 500, 502, 503, 504) and attempt + 1 < max_retries:
                if telemetry is not None:
                    telemetry.inc("retries")
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                try:
                    wait_s = float(retry_after) if retry_after else (0.75 * (2**attempt))
                except ValueError:
                    wait_s = 0.75 * (2**attempt)
                time.sleep(max(0.25, min(15.0, wait_s)))
                continue
            if telemetry is not None:
                telemetry.inc("errors")
            raise
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_err = exc
            if attempt + 1 < max_retries:
                if telemetry is not None:
                    telemetry.inc("retries")
                time.sleep(0.75 * (2**attempt))
                continue
            if telemetry is not None:
                telemetry.inc("errors")
            raise
    if telemetry is not None:
        telemetry.inc("errors")
    raise RuntimeError(f"GET {url} failed: {last_err}")


def fetch_bybit_instruments(telemetry: ApiTelemetry | None = None) -> list[dict[str, Any]]:
    """Paginate Bybit V5 linear instruments-info."""
    items: list[dict[str, Any]] = []
    cursor = ""
    while True:
        params = {"category": "linear", "limit": "1000"}
        if cursor:
            params["cursor"] = cursor
        qs = urllib.parse.urlencode(params)
        payload = http_get_json(f"{BYBIT_BASE}/v5/market/instruments-info?{qs}", telemetry=telemetry)
        if payload.get("retCode") != 0:
            raise RuntimeError(
                f"Bybit instruments retCode={payload.get('retCode')}: {payload.get('retMsg')}"
            )
        res = payload.get("result") or {}
        items.extend(res.get("list") or [])
        nxt = str(res.get("nextPageCursor") or "").strip()
        if not nxt:
            break
        cursor = nxt
    return items


def fetch_live_snapshots(telemetry: ApiTelemetry | None = None) -> dict[str, Any]:
    """Fetch initial instrument metadata, 24h tickers, funding, and BBOs from both venues."""
    byb_inst = fetch_bybit_instruments(telemetry=telemetry)
    byb_tick_resp = http_get_json(
        f"{BYBIT_BASE}/v5/market/tickers?category=linear", telemetry=telemetry
    )
    if byb_tick_resp.get("retCode") != 0:
        raise RuntimeError(f"Bybit tickers retCode={byb_tick_resp.get('retCode')}")
    byb_tickers = (byb_tick_resp.get("result") or {}).get("list") or []
    bin_exch = http_get_json(f"{BINANCE_BASE}/fapi/v1/exchangeInfo", telemetry=telemetry)
    bin_24h = http_get_json(f"{BINANCE_BASE}/fapi/v1/ticker/24hr", telemetry=telemetry)
    bin_bbo = http_get_json(f"{BINANCE_BASE}/fapi/v1/ticker/bookTicker", telemetry=telemetry)
    return {
        "bybit_instruments": byb_inst,
        "bybit_tickers": byb_tickers,
        "binance_exchange_info": bin_exch,
        "binance_ticker_24hr": bin_24h,
        "binance_book_ticker": bin_bbo,
    }


def fetch_bybit_orderbook(
    symbol: str,
    *,
    limit: int = L5_ORDERBOOK_LIMIT,
    limiter: RateLimiter | None = None,
    telemetry: ApiTelemetry | None = None,
) -> dict[str, Any]:
    """Fetch one L50 orderbook snapshot from Bybit V5."""
    qs = urllib.parse.urlencode({"category": "linear", "symbol": symbol, "limit": str(limit)})
    payload = http_get_json(
        f"{BYBIT_BASE}/v5/market/orderbook?{qs}", limiter=limiter, telemetry=telemetry
    )
    if payload.get("retCode") != 0:
        raise RuntimeError(
            f"Bybit orderbook {symbol} retCode={payload.get('retCode')}: {payload.get('retMsg')}"
        )
    return payload.get("result") or {}


def sample_bybit_l5_rounds(
    symbols: list[str],
    *,
    rounds: int = 5,
    interval_s: float = 10.0,
    request_delay_ms: int = 40,
    max_workers: int = 4,
    telemetry: ApiTelemetry | None = None,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    """Sample Bybit L50 orderbooks across `rounds` rounds spaced `interval_s` seconds apart."""
    unique_syms = sorted(set(symbols))
    rounds_map: dict[str, list[dict[str, Any]]] = {sym: [] for sym in unique_syms}
    limiter = RateLimiter(request_delay_ms / 1000.0)
    round_logs: list[dict[str, Any]] = []
    wall_start = time.monotonic()

    for r_idx in range(rounds):
        t0 = time.monotonic()
        ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        ok_cnt = 0
        err_syms: list[str] = []
        with ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
            futs = {
                pool.submit(
                    fetch_bybit_orderbook,
                    sym,
                    limit=L5_ORDERBOOK_LIMIT,
                    limiter=limiter,
                    telemetry=telemetry,
                ): sym
                for sym in unique_syms
            }
            for fut in as_completed(futs):
                sym = futs[fut]
                try:
                    ob = fut.result()
                    rounds_map[sym].append(ob)
                    ok_cnt += 1
                except Exception:
                    err_syms.append(sym)
        elapsed = time.monotonic() - t0
        round_logs.append(
            {
                "round": r_idx + 1,
                "utc": ts_utc,
                "ok_count": ok_cnt,
                "error_count": len(err_syms),
                "error_symbols": sorted(err_syms),
                "round_fetch_s": round(elapsed, 3),
            }
        )
        if r_idx + 1 < rounds:
            sleep_s = max(0.0, interval_s - elapsed)
            if sleep_s > 0.0:
                time.sleep(sleep_s)

    meta = {
        "rounds_requested": rounds,
        "interval_s": interval_s,
        "symbols_sampled": len(unique_syms),
        "total_wall_s": round(time.monotonic() - wall_start, 3),
        "round_logs": round_logs,
    }
    return rounds_map, meta


def fetch_bybit_klines_1h(
    symbol: str,
    *,
    limit: int = KLINE_LIMIT_1H,
    limiter: RateLimiter | None = None,
    telemetry: ApiTelemetry | None = None,
) -> list[list[Any]]:
    """Fetch 1h OHLCV klines from Bybit V5."""
    qs = urllib.parse.urlencode(
        {"category": "linear", "symbol": symbol, "interval": "60", "limit": str(limit)}
    )
    payload = http_get_json(
        f"{BYBIT_BASE}/v5/market/kline?{qs}", limiter=limiter, telemetry=telemetry
    )
    if payload.get("retCode") != 0:
        raise RuntimeError(
            f"Bybit kline {symbol} retCode={payload.get('retCode')}: {payload.get('retMsg')}"
        )
    return (payload.get("result") or {}).get("list") or []


def fetch_bybit_klines_batch(
    symbols: list[str],
    *,
    limit: int = KLINE_LIMIT_1H,
    request_delay_ms: int = 40,
    max_workers: int = 4,
    telemetry: ApiTelemetry | None = None,
) -> tuple[dict[str, list[list[Any]]], dict[str, str]]:
    """Batch-fetch 168h Bybit 1h klines with conservative pacing."""
    unique_syms = sorted(set(symbols))
    limiter = RateLimiter(request_delay_ms / 1000.0)
    klines_map: dict[str, list[list[Any]]] = {}
    errors: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
        futs = {
            pool.submit(
                fetch_bybit_klines_1h,
                sym,
                limit=limit,
                limiter=limiter,
                telemetry=telemetry,
            ): sym
            for sym in unique_syms
        }
        for fut in as_completed(futs):
            sym = futs[fut]
            try:
                klines_map[sym] = fut.result()
            except Exception as exc:
                errors[sym] = str(exc)
    return klines_map, errors
