"""Shared streaming JSONL/JSON loader and canonical V4.2 constants."""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Iterator, NamedTuple

E8_SCALE: int = 100_000_000
M_CUM_LIVE: int = 329

ARMS_ORDER: tuple[str, ...] = (
    "M1Ref",
    "M1CycleV1",
    "M1CycleV2",
    "M1FortressV3",
    "M3Ref",
    "M3CycleV1",
    "M3CycleV2",
    "M4Ref",
    "M4CycleV1",
    "M4CycleV2",
    "M4FortressV3",
)

ARM_VAULT_DIRS: dict[str, str] = {
    "M1Ref": "M1_Ref",
    "M1CycleV1": "M1_CycleV1",
    "M1CycleV2": "M1_CycleV2",
    "M1FortressV3": "M1_FortressV3",
    "M3Ref": "M3_Ref",
    "M3CycleV1": "M3_CycleV1",
    "M3CycleV2": "M3_CycleV2",
    "M4Ref": "M4_Ref",
    "M4CycleV1": "M4_CycleV1",
    "M4CycleV2": "M4_CycleV2",
    "M4FortressV3": "M4_FortressV3",
}

TIERS_ORDER: tuple[str, ...] = ("Tier100", "Tier200", "Tier1000", "Tier2000")

TIER_CAPITAL_E8: dict[str, int] = {
    "Tier100": 100 * E8_SCALE,
    "Tier200": 200 * E8_SCALE,
    "Tier1000": 1000 * E8_SCALE,
    "Tier2000": 2000 * E8_SCALE,
}

UNIVERSES: dict[str, tuple[str, ...]] = {
    "HIVOL_12": (
        "1000PEPEUSDT", "ALGOUSDT", "DOGEUSDT", "EDENUSDT", "ENAUSDT", "FILUSDT",
        "IOTXUSDT", "NMRUSDT", "RIVERUSDT", "STRKUSDT", "UNIUSDT", "ZETAUSDT",
    ),
    "STANDARD_12": (
        "ADAUSDT", "AVAXUSDT", "DOGEUSDT", "DOTUSDT", "LINKUSDT", "NEARUSDT",
        "PENDLEUSDT", "SOLUSDT", "SUIUSDT", "UNIUSDT", "XLMUSDT", "XRPUSDT",
    ),
    "UNIVERSE_18": (
        "1000PEPEUSDT", "AAVEUSDT", "ADAUSDT", "ALGOUSDT", "AVAXUSDT", "DOGEUSDT",
        "DOTUSDT", "EDENUSDT", "ENAUSDT", "LINKUSDT", "NEARUSDT", "PENDLEUSDT",
        "SOLUSDT", "STRKUSDT", "SUIUSDT", "UNIUSDT", "XLMUSDT", "XRPUSDT",
    ),
}

ARM_UNIVERSE: dict[str, str] = {
    "M1Ref": "HIVOL_12",
    "M1CycleV1": "HIVOL_12",
    "M1CycleV2": "HIVOL_12",
    "M1FortressV3": "HIVOL_12",
    "M3Ref": "STANDARD_12",
    "M3CycleV1": "STANDARD_12",
    "M3CycleV2": "STANDARD_12",
    "M4Ref": "UNIVERSE_18",
    "M4CycleV1": "UNIVERSE_18",
    "M4CycleV2": "UNIVERSE_18",
    "M4FortressV3": "UNIVERSE_18",
}


class MarketBar(NamedTuple):
    """Single 1-minute symbol bar from market_1m.jsonl."""

    pulse_seq: int
    ts_ns: int
    mid_e8: int
    open_mid_e8: int
    high_mid_e8: int
    low_mid_e8: int
    close_mid_e8: int
    min_l1_depth_e8: int
    spread_bps: float
    spread_max_1m_bps: float
    spread_bin_bps: float
    sigma_60s_bps: float
    ticks_1m: int


@dataclass
class MarketIndex:
    """Indexed market_1m bars by symbol sorted chronologically."""

    pulses: list[dict[str, Any]]
    by_symbol: dict[str, list[MarketBar]]
    ts_by_symbol: dict[str, list[int]]
    stats: dict[str, int]
    duration_hours: float

    def slice_window(
        self, symbol: str, start_ts_ns: int, end_ts_ns: int
    ) -> list[MarketBar]:
        """Return bars for symbol with start_ts_ns <= ts_ns <= end_ts_ns."""
        bars = self.by_symbol.get(symbol, [])
        if not bars:
            return []
        ts_list = self.ts_by_symbol[symbol]
        lo = bisect_left(ts_list, start_ts_ns)
        hi = bisect_right(ts_list, end_ts_ns)
        return bars[lo:hi]

    def bar_at_or_before(self, symbol: str, ts_ns: int) -> MarketBar | None:
        """Return latest bar for symbol with bar.ts_ns <= ts_ns, or None."""
        bars = self.by_symbol.get(symbol, [])
        if not bars:
            return None
        ts_list = self.ts_by_symbol[symbol]
        idx = bisect_right(ts_list, ts_ns) - 1
        if idx < 0:
            return None
        return bars[idx]


def _init_stats(stats: dict[str, int] | None) -> dict[str, int]:
    target = stats if stats is not None else {}
    target.setdefault("lines_ok", 0)
    target.setdefault("truncated_tail_lines", 0)
    target.setdefault("mid_corrupt_lines", 0)
    return target


def merge_stats(dst: dict[str, int], src: dict[str, int]) -> dict[str, int]:
    """Accumulate JSONL parser counters from src into dst."""
    _init_stats(dst)
    for key in ("lines_ok", "truncated_tail_lines", "mid_corrupt_lines"):
        dst[key] += int(src.get(key, 0))
    return dst


def _parse_json_obj(raw: str) -> dict[str, Any]:
    obj = json.loads(raw)
    if not isinstance(obj, dict):
        raise ValueError(f"Expected JSON object, got {type(obj).__name__}")
    return obj


def iter_jsonl_safe(
    path: str | Path, stats: dict[str, int] | None = None
) -> Iterator[dict[str, Any]]:
    """Stream JSONL objects; discard truncated EOF line, fail hard on mid-file corruption."""
    counters = _init_stats(stats)
    pending_lineno: int | None = None
    pending_raw: str | None = None

    with Path(path).open("r", encoding="utf-8") as fh:
        for lineno, raw in enumerate(fh, start=1):
            stripped = raw.strip()
            if not stripped:
                continue
            if pending_raw is not None:
                try:
                    obj = _parse_json_obj(pending_raw)
                except Exception as exc:
                    counters["mid_corrupt_lines"] += 1
                    raise ValueError(
                        f"Mid-file corrupt JSONL at {path}:{pending_lineno}: {exc}"
                    ) from exc
                counters["lines_ok"] += 1
                yield obj
            pending_lineno = lineno
            pending_raw = stripped

    if pending_raw is not None:
        try:
            obj = _parse_json_obj(pending_raw)
        except Exception:
            counters["truncated_tail_lines"] += 1
            return
        counters["lines_ok"] += 1
        yield obj


def arm_file_path(snapshot_dir: str | Path, arm: str, filename: str) -> Path:
    """Resolve arm vault file path from canonical arm name."""
    vault_dir = ARM_VAULT_DIRS.get(arm)
    if vault_dir is None:
        raise KeyError(f"Unknown arm: {arm}")
    return Path(snapshot_dir) / vault_dir / filename


def iter_arm_jsonl(
    snapshot_dir: str | Path,
    arm: str,
    filename: str,
    stats: dict[str, int] | None = None,
) -> Iterator[dict[str, Any]]:
    """Stream a JSONL file from an arm's vault directory."""
    return iter_jsonl_safe(arm_file_path(snapshot_dir, arm, filename), stats=stats)


def load_latest_state(snapshot_dir: str | Path) -> dict[str, Any]:
    """Load and return latest_state.json as a parsed dict."""
    path = Path(snapshot_dir) / "latest_state.json"
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"latest_state.json is not a JSON object: {path}")
    return data


def load_market_1m(snapshot_dir: str | Path) -> MarketIndex:
    """Stream market_1m.jsonl into a symbol-indexed MarketIndex."""
    stats: dict[str, int] = {}
    pulses: list[dict[str, Any]] = []
    by_symbol: dict[str, list[MarketBar]] = {}
    path = Path(snapshot_dir) / "market_1m.jsonl"

    for row in iter_jsonl_safe(path, stats=stats):
        pulse_seq = int(row["pulse_seq"])
        ts_ns = int(row["ts_ns"])
        btc_u_bps = float(row["btc_u_bps"])
        syms = row.get("symbols", [])
        pulses.append(
            {
                "pulse_seq": pulse_seq,
                "ts_ns": ts_ns,
                "btc_u_bps": btc_u_bps,
                "symbol_count": len(syms),
            }
        )
        for s in syms:
            sym = str(s["symbol"])
            bar = MarketBar(
                pulse_seq=pulse_seq,
                ts_ns=ts_ns,
                mid_e8=int(s["mid_e8"]),
                open_mid_e8=int(s["open_mid_e8"]),
                high_mid_e8=int(s["high_mid_e8"]),
                low_mid_e8=int(s["low_mid_e8"]),
                close_mid_e8=int(s["close_mid_e8"]),
                min_l1_depth_e8=int(s["min_l1_depth_e8"]),
                spread_bps=float(s["spread_bps"]),
                spread_max_1m_bps=float(s["spread_max_1m_bps"]),
                spread_bin_bps=float(s["spread_bin_bps"]),
                sigma_60s_bps=float(s["sigma_60s_bps"]),
                ticks_1m=int(s["ticks_1m"]),
            )
            by_symbol.setdefault(sym, []).append(bar)

    ts_by_symbol: dict[str, list[int]] = {}
    for sym, bars in by_symbol.items():
        bars.sort(key=lambda b: b.ts_ns)
        ts_by_symbol[sym] = [b.ts_ns for b in bars]

    duration_hours = (
        (pulses[-1]["ts_ns"] - pulses[0]["ts_ns"]) / 3_600_000_000_000.0
        if len(pulses) >= 2
        else 0.0
    )
    return MarketIndex(
        pulses=pulses,
        by_symbol=by_symbol,
        ts_by_symbol=ts_by_symbol,
        stats=stats,
        duration_hours=duration_hours,
    )


def ns_to_utc(ts_ns: int, subsec: bool = False) -> str:
    """Convert nanosecond epoch timestamp to ISO-8601 UTC string."""
    sec, rem_ns = divmod(int(ts_ns), 1_000_000_000)
    dt = datetime.fromtimestamp(sec, tz=timezone.utc)
    if subsec:
        dt = dt.replace(microsecond=rem_ns // 1_000)
        return dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def e8_to_usd(val_e8: int) -> float:
    """Convert E8 fixed-point integer to float USD for reporting."""
    return int(val_e8) / E8_SCALE


def quantile_sorted(sorted_vals: list[float] | tuple[float, ...], q: float) -> float | None:
    """Compute R-7 linear quantile from an already-sorted sequence."""
    if not (0.0 <= q <= 1.0):
        raise ValueError(f"Quantile q out of [0, 1]: {q}")
    n = len(sorted_vals)
    if n == 0:
        return None
    if n == 1:
        return float(sorted_vals[0])
    pos = q * (n - 1)
    lo = int(pos)
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return float(sorted_vals[lo]) * (1.0 - frac) + float(sorted_vals[hi]) * frac


def sha256_file(path: str | Path) -> str:
    """Compute lowercase hex SHA-256 digest of a file in 64 KiB chunks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()
