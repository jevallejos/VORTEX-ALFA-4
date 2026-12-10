"""Thread-safe LRU Bybit V5 linear OHLC kline cache with deterministic vault fallback."""
from __future__ import annotations

from collections import OrderedDict
import json
from pathlib import Path
import threading
import time
from typing import Any
import urllib.parse
import urllib.request

from . import E8_F, UNIVERSES, is_forbidden_all, resolve_arm_strict, resolve_tier_strict, vault_dir_for_arm
from .vault_store import VaultObservatoryStore, _f, _i

_INTERVALS: dict[str, tuple[str, int, float]] = {
    "1m": ("1", 60_000, 15.0),
    "5m": ("5", 300_000, 30.0),
    "15m": ("15", 900_000, 60.0),
    "1h": ("60", 3_600_000, 120.0),
}
_ALLOWED_SYMBOLS: frozenset[str] = frozenset().union(*UNIVERSES.values(), {"BTCUSDT"})
_MAX_SCAN_BYTES = 8 * 1024 * 1024


def _px_keys(row: dict[str, Any], fkeys: tuple[str, ...], e8keys: tuple[str, ...]) -> float:
    for k in fkeys:
        if (px := _f(row.get(k))) > 0.0:
            return px
    for k in e8keys:
        if (raw := _i(row.get(k))) > 0:
            return raw / E8_F
    return 0.0


def _read_jsonl_tail(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    out: list[dict[str, Any]] = []
    try:
        sz = path.stat().st_size
        with path.open("rb") as fh:
            if sz > _MAX_SCAN_BYTES:
                fh.seek(sz - _MAX_SCAN_BYTES)
                fh.readline()
            for ln in fh:
                if s := ln.decode("utf-8", errors="replace").strip():
                    try:
                        if isinstance(obj := json.loads(s), dict):
                            out.append(obj)
                    except ValueError:
                        pass
    except OSError:
        return []
    return out


def _ts_ms(row: dict[str, Any], *ns_keys: str) -> int:
    for k in ns_keys:
        if (ns := _i(row.get(k))) > 0:
            return ns // 1_000_000
    return max(0, _i(row.get("ts_ms")))


def _bucketize(points: list[tuple[int, float]], bucket_ms: int, limit: int) -> list[dict[str, Any]]:
    valid = [(tms, px) for tms, px in points if tms > 0 and px > 0.0]
    if not valid:
        return []
    valid.sort(key=lambda item: item[0])
    buckets: dict[int, list[Any]] = {}
    for tms, px in valid:
        b = (tms // bucket_ms) * bucket_ms
        if (cur := buckets.get(b)) is None:
            buckets[b] = [px, px, px, px, 1]
        else:
            cur[1] = max(cur[1], px)
            cur[2] = min(cur[2], px)
            cur[3] = px
            cur[4] += 1
    return [{"t": b, "o": v[0], "h": v[1], "l": v[2], "c": v[3], "v": float(v[4])} for b, v in sorted(buckets.items())][-limit:]


class KlinesCache:
    """Thread-safe Bybit V5 linear kline cache with deterministic vault offline fallback."""

    def __init__(
        self, vault_dir: Path | None = None, store: VaultObservatoryStore | None = None,
        offline: bool = False, max_entries: int = 128, bybit_timeout_s: float = 3.0,
    ) -> None:
        self.vault_dir = Path(vault_dir) if vault_dir else (store.vault_dir if store else None)
        self.store = store
        self.offline = bool(offline)
        self.max_entries = max(1, int(max_entries))
        self.bybit_timeout_s = max(0.2, float(bybit_timeout_s))
        self._lock = threading.Lock()
        self._cache: OrderedDict[tuple[str, str, int], tuple[float, list[dict[str, Any]]]] = OrderedDict()

    def _fetch_bybit(self, sym: str, bybit_iv: str, limit: int) -> list[dict[str, Any]]:
        query = urllib.parse.urlencode({"category": "linear", "symbol": sym, "interval": bybit_iv, "limit": limit})
        req = urllib.request.Request(f"https://api.bybit.com/v5/market/kline?{query}", headers={"User-Agent": "VORTEX-ALFA-3/1.3"})
        with urllib.request.urlopen(req, timeout=self.bybit_timeout_s) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
        if not isinstance(payload, dict) or payload.get("retCode") != 0:
            return []
        candles: list[dict[str, Any]] = []
        for row in (payload.get("result") or {}).get("list") or ():
            if not isinstance(row, (list, tuple)) or len(row) < 6:
                continue
            tms = _i(row[0])
            o, h, l, c, v = _f(row[1]), _f(row[2]), _f(row[3]), _f(row[4]), _f(row[5], -1.0)
            if tms > 0 and o > 0 and h > 0 and l > 0 and c > 0 and v >= 0.0:
                candles.append({"t": tms, "o": o, "h": h, "l": l, "c": c, "v": v})
        candles.sort(key=lambda item: item["t"])
        return candles[-limit:]

    def _offline_candles(
        self, canon_arm: str, sym: str, bucket_ms: int, limit: int,
        ctx: dict[str, Any], open_pos: dict[str, Any] | None,
    ) -> list[dict[str, Any]]:
        points: list[tuple[int, float]] = []
        arm_dir = (self.vault_dir / vault_dir_for_arm(canon_arm)) if self.vault_dir is not None else None
        if arm_dir is not None:
            for rec in _read_jsonl_tail(arm_dir / "regime_1m.jsonl"):
                if (tms := _ts_ms(rec, "ts_ns")) <= 0:
                    continue
                for s_row in rec.get("symbols") or ():
                    if isinstance(s_row, dict) and str(s_row.get("symbol") or "").upper() == sym:
                        if (px := _px_keys(s_row, ("mark_px", "mid_px", "close", "px", "price"), ("mark_px_e8", "mid_px_e8", "mark_price_e8", "close_e8", "px_e8"))) > 0.0:
                            points.append((tms, px))
        for pt in ctx.get("price_points") or ():
            if isinstance(pt, (list, tuple)) and len(pt) >= 2 and (tms := _i(pt[0])) > 0 and (px := _f(pt[1])) > 0.0:
                points.append((tms, px))

        candles = _bucketize(points, bucket_ms, limit)
        if not candles and arm_dir is not None:
            for ev in _read_jsonl_tail(arm_dir / "events.jsonl"):
                if str(ev.get("symbol") or "").upper() == sym and (tms := _ts_ms(ev, "ts_ns", "ref_ts_ns")) > 0:
                    if (px := _px_keys(ev, ("mark_px", "ref_px"), ("ref_px_e8", "mark_price_e8", "mark_px_e8", "entry_px_e8"))) > 0.0:
                        points.append((tms, px))
            for tr in _read_jsonl_tail(arm_dir / "trades.jsonl"):
                if str(tr.get("symbol") or "").upper() != sym:
                    continue
                for ts_keys, pk_f, pk_e8 in ((("first_fill_ts_ns", "close_ts_ns", "ts_ns"), ("entry_px",), ("entry_px_e8",)), (("close_ts_ns", "ts_ns"), ("exit_px",), ("exit_px_e8",))):
                    if (tms := _ts_ms(tr, *ts_keys)) > 0 and (px := _px_keys(tr, pk_f, pk_e8)) > 0.0:
                        points.append((tms, px))
            candles = _bucketize(points, bucket_ms, limit)

        if not candles and self.store is not None:
            now_ms = int(time.time() * 1000)
            for p in self.store.get_audit_payload().get("open_positions") or ():
                if str(p.get("symbol") or "").upper() != sym:
                    continue
                ets = _i(p.get("entry_ts_ns")) // 1_000_000
                if (epx := _f(p.get("entry_px"))) > 0.0:
                    points.append((ets if ets > 0 else now_ms, epx))
                if (mpx := _f(p.get("mark_px"))) > 0.0:
                    points.append((now_ms, mpx))
            candles = _bucketize(points, bucket_ms, limit)

        if open_pos is not None and len(points) <= 1:
            epx, mpx = _f(open_pos.get("entry_px")), _f(open_pos.get("mark_px"))
            if epx > 0.0 and mpx > 0.0:
                now_ms = int(time.time() * 1000)
                ets = _i(open_pos.get("entry_ts_ns")) // 1_000_000
                synth = [(ets if ets > 0 else now_ms, epx)] + ([] if points else [(now_ms, mpx)])
                candles = _bucketize(synth + points, bucket_ms, limit)
        return candles

    def get_klines(self, symbol: str, interval: str, arm: str, tier: str, limit: int = 120) -> dict[str, Any]:
        """Return validated OHLC candles (Bybit V5 cached or deterministic vault fallback) plus overlays."""
        canon_arm, canon_tier = resolve_arm_strict(arm), resolve_tier_strict(tier)
        iv = str(interval or "").strip()
        if is_forbidden_all(iv) or iv not in _INTERVALS:
            raise ValueError(f"unsupported kline interval: {interval!r}")
        sym = str(symbol or "").strip().upper()
        if is_forbidden_all(sym) or not (sym.isascii() and sym.isalnum()) or sym not in _ALLOWED_SYMBOLS:
            raise ValueError(f"unknown or forbidden symbol: {symbol!r}")
        lim = max(1, min(500, 120 if limit is None else int(limit)))

        ctx = self.store.get_klines_context(canon_arm, canon_tier, sym) if self.store is not None else {}
        open_pos, markers = ctx.get("open_position"), list(ctx.get("trade_markers") or ())
        bybit_iv, bucket_ms, ttl = _INTERVALS[iv]
        candles: list[dict[str, Any]] = []
        source, cached = "vault_offline_fallback", False

        if not self.offline:
            key, now = (sym, iv, lim), time.monotonic()
            with self._lock:
                hit = self._cache.get(key)
                if hit is not None and (now - hit[0]) < ttl:
                    self._cache.move_to_end(key)
                    candles, source, cached = [dict(c) for c in hit[1]], "bybit_v5", True
                elif hit is not None:
                    del self._cache[key]
            if not candles:
                try:
                    if fetched := self._fetch_bybit(sym, bybit_iv, lim):
                        with self._lock:
                            self._cache[key] = (time.monotonic(), fetched)
                            self._cache.move_to_end(key)
                            while len(self._cache) > self.max_entries:
                                self._cache.popitem(last=False)
                        candles, source, cached = [dict(c) for c in fetched], "bybit_v5", False
                except Exception:
                    candles = []

        if not candles:
            candles, source, cached = self._offline_candles(canon_arm, sym, bucket_ms, lim, ctx, open_pos), "vault_offline_fallback", False

        return {
            "symbol": sym, "interval": iv, "arm": canon_arm, "tier": canon_tier, "source": source, "cached": cached, "candles": candles,
            "overlays": {
                "open_position": open_pos, "entry_px": open_pos["entry_px"] if open_pos else None,
                "tp_px": open_pos.get("tp_px") if open_pos else None, "sl_px": open_pos.get("sl_px") if open_pos else None,
                "liq_px": open_pos.get("liq_px") if open_pos else None, "trade_markers": markers,
            },
            "trade_markers": markers,
        }
