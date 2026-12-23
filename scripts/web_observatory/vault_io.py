"""Bounded-RAM JSON/JSONL streaming I/O, numeric guards, and tailers for V4.3 observatory vaults."""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
from typing import Any, Callable

HEALTH_TTL_SECS, TARGET_HOURS, MIB = 10.0, 168.0, 1024.0 * 1024.0
MAX_JCACHE_ENTRIES = 64


def _i(v: Any, d: int = 0) -> int:
    if v is None:
        return d
    try:
        return int(v)
    except (TypeError, ValueError, OverflowError):
        return d


def _f(v: Any, d: float = 0.0) -> float:
    if v is None:
        return d
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return d
    return x if math.isfinite(x) else d


def _opt_i(v: Any) -> int | None:
    return _i(v) if v is not None else None


def _opt_f(v: Any) -> float | None:
    if v is None:
        return None
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def _opt_intern(v: Any) -> str | None:
    return sys.intern(str(v)) if v is not None else None


def _quantile(vals: list[float], q: float) -> float:
    if not vals:
        return 0.0
    s = sorted(x for x in vals if math.isfinite(x))
    if not s:
        return 0.0
    qf = _f(q, 0.0)
    idx = max(0.0, min(1.0, qf)) * (len(s) - 1)
    lo = int(idx)
    return s[lo] + (idx - lo) * (s[min(len(s) - 1, lo + 1)] - s[lo])


def _read_json_cached(
    cache: dict[str, tuple[tuple[int, int, int], dict[str, Any]]],
    key: str,
    path: Path | None,
) -> dict[str, Any] | None:
    if path is None or not path.is_file():
        cache.pop(key, None)
        return None
    hit = cache.get(key)
    try:
        st = path.stat()
        sig = (st.st_mtime_ns, st.st_size, st.st_ino)
        if hit is not None and hit[0] == sig:
            return hit[1]
        raw = path.read_text(encoding="utf-8", errors="replace").strip()
        if raw:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                if key in cache:
                    del cache[key]
                while len(cache) >= MAX_JCACHE_ENTRIES:
                    cache.pop(next(iter(cache)))
                cache[key] = (sig, obj)
                return obj
    except (OSError, ValueError, TypeError):
        return hit[1] if hit is not None else None
    return hit[1] if hit is not None else None


class _JsonlTail:
    """Incremental line-buffered NDJSON file tailer with truncation/rotation reset."""

    __slots__ = ("offset", "partial", "sig")
    CHUNK_BYTES = 256 * 1024
    MAX_PARTIAL_BYTES = 4 * 1024 * 1024

    def __init__(self) -> None:
        self.offset: int = 0
        self.partial: bytes = b""
        self.sig: tuple[int, int, int] = (0, 0, 0)

    def poll(
        self,
        path: Path | None,
        on_row: Callable[[dict[str, Any]], None],
        on_reset: Callable[[], None] | None = None,
    ) -> bool:
        if path is None or not path.is_file():
            was = self.offset > 0 or bool(self.partial)
            self.offset, self.partial, self.sig = 0, b"", (0, 0, 0)
            if was and on_reset is not None:
                on_reset()
            return was
        try:
            st = path.stat()
            sig = (st.st_mtime_ns, st.st_size, st.st_ino)
            if sig == self.sig and st.st_size == self.offset:
                return False
            reset = st.st_size < self.offset or bool(sig[2] and self.sig[2] and sig[2] != self.sig[2])
            if reset:
                self.offset, self.partial = 0, b""
                if on_reset is not None:
                    on_reset()
            with path.open("rb") as fh:
                fh.seek(self.offset)
                while self.offset < st.st_size and (chunk := fh.read(self.CHUNK_BYTES)):
                    self.offset += len(chunk)
                    buf = self.partial + chunk
                    nl = buf.rfind(b"\n")
                    if nl == -1:
                        self.partial = buf if len(buf) <= self.MAX_PARTIAL_BYTES else b""
                        continue
                    complete = buf[:nl]
                    rem = buf[nl + 1:]
                    self.partial = rem if len(rem) <= self.MAX_PARTIAL_BYTES else b""
                    for raw_ln in complete.split(b"\n"):
                        s = raw_ln.strip()
                        if not s:
                            continue
                        try:
                            obj = json.loads(s.decode("utf-8", errors="replace"))
                        except ValueError:
                            continue
                        if isinstance(obj, dict):
                            on_row(obj)
            self.sig = sig
            return reset
        except OSError:
            return False
