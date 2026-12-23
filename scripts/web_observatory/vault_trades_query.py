"""Full-history filtering, strict validation, and deterministic global sorting for closed arm trades (UI-01)."""
from __future__ import annotations

from collections import defaultdict
import heapq
import json
from pathlib import Path
from typing import Any

from . import is_forbidden_all, norm_tier_or_empty
from .vault_history import canon_from_token, universe_any
from .vault_records import _TradeRec, _i

_MAX_STREAM_TOPK = 5000

VALID_SORT_BY: frozenset[str] = frozenset({
    "ts", "symbol", "side", "fill_ratio", "gross", "fees",
    "net_bps", "net", "hold_s", "reason", "mae_bps", "mfe_bps", "queue_wait_ms",
})
VALID_SORT_DIR: frozenset[str] = frozenset({"desc", "asc"})


def normalize_side_filter(raw: str) -> str:
    """Validate and normalize side filter ('', 'Long', 'Short'); raises ValueError on invalid input."""
    s = str(raw or "").strip()
    if not s:
        return ""
    low = s.lower()
    if low == "long":
        return "Long"
    if low == "short":
        return "Short"
    raise ValueError(f"invalid side filter: {raw!r}")


def normalize_pnl_filter(raw: str) -> str:
    """Validate and normalize pnl filter ('', 'pos', 'neg', 'zero'); raises ValueError on invalid input."""
    s = str(raw or "").strip()
    if not s:
        return ""
    low = s.lower()
    if low in ("pos", "neg", "zero"):
        return low
    raise ValueError(f"invalid pnl filter: {raw!r}")


def normalize_stub_filter(raw: str) -> str:
    """Validate and normalize stub filter ('', 'only', 'exclude'); raises ValueError on invalid input."""
    s = str(raw or "").strip()
    if not s:
        return ""
    low = s.lower()
    if low in ("only", "exclude"):
        return low
    raise ValueError(f"invalid stub filter: {raw!r}")


def normalize_sort_by(raw: str) -> str:
    """Validate sort_by against strict UI-01 whitelist; raises ValueError on invalid input."""
    s = str(raw or "").strip()
    if not s:
        return "ts"
    if s in VALID_SORT_BY:
        return s
    raise ValueError(f"invalid sort_by: {raw!r}")


def normalize_sort_dir(raw: str) -> str:
    """Validate sort_dir ('desc' | 'asc'); raises ValueError on invalid input."""
    s = str(raw or "").strip()
    if not s:
        return "desc"
    low = s.lower()
    if low in VALID_SORT_DIR:
        return low
    raise ValueError(f"invalid sort_dir: {raw!r}")


def resolve_reason_filter(reason: str, exit_reason: str) -> str:
    """Resolve reason / exit_reason query parameters and reject aggregate wildcards."""
    ra = str(reason or "").strip()
    rb = str(exit_reason or "").strip()
    if ra and rb and ra != rb:
        raise ValueError(f"conflicting reason and exit_reason filters: {ra!r} vs {rb!r}")
    val = ra or rb
    if val and is_forbidden_all(val):
        raise ValueError(f"forbidden aggregate reason filter: {val!r}")
    return val


def _matches_raw(
    row: dict[str, Any], sym_f: str, side_f: str, rsn_f: str, pnl_f: str, stub_f: str,
) -> bool:
    if sym_f and str(row.get("symbol") or "").upper() != sym_f:
        return False
    if side_f and str(row.get("side") or "") != side_f:
        return False
    if rsn_f and str(row.get("exit_reason") or "") != rsn_f:
        return False
    if pnl_f:
        net_e8 = _i(row.get("net_e8"))
        if pnl_f == "pos" and net_e8 <= 0:
            return False
        if pnl_f == "neg" and net_e8 >= 0:
            return False
        if pnl_f == "zero" and net_e8 != 0:
            return False
    if stub_f:
        is_stub = bool(row.get("is_stub_fill", False))
        if stub_f == "only" and not is_stub:
            return False
        if stub_f == "exclude" and is_stub:
            return False
    return True


def _matches_rec(
    t: _TradeRec, sym_f: str, side_f: str, rsn_f: str, pnl_f: str, stub_f: str,
) -> bool:
    if sym_f and t.symbol != sym_f:
        return False
    if side_f and t.side != side_f:
        return False
    if rsn_f and t.exit_reason != rsn_f:
        return False
    if pnl_f:
        if pnl_f == "pos" and t.net_e8 <= 0:
            return False
        if pnl_f == "neg" and t.net_e8 >= 0:
            return False
        if pnl_f == "zero" and t.net_e8 != 0:
            return False
    if stub_f:
        if stub_f == "only" and not t.is_stub_fill:
            return False
        if stub_f == "exclude" and t.is_stub_fill:
            return False
    return True


def _sort_value(t: _TradeRec, sort_by: str) -> Any:
    if sort_by == "ts":
        return t.ts_ns
    if sort_by == "symbol":
        return t.symbol
    if sort_by == "side":
        return t.side
    if sort_by == "fill_ratio":
        return t.fill_ratio
    if sort_by == "gross":
        return t.gross_usd
    if sort_by == "fees":
        return t.fees_usd
    if sort_by == "net_bps":
        return t.net_bps
    if sort_by == "net":
        return t.net_e8
    if sort_by == "hold_s":
        return t.hold_secs
    if sort_by == "reason":
        return t.exit_reason
    if sort_by == "mae_bps":
        return t.mae_bps
    if sort_by == "mfe_bps":
        return t.mfe_bps
    if sort_by == "queue_wait_ms":
        return t.queue_wait_ms
    return t.ts_ns


class _AggState:
    """Single-pass closed-trade summary accumulator (totals, by_reason, by_symbol)."""

    __slots__ = ("total", "tot_w", "tg", "tf", "tfn", "tn", "by_rsn", "by_sym")

    def __init__(self) -> None:
        self.total = 0
        self.tot_w = 0
        self.tg = self.tf = self.tfn = self.tn = 0.0
        self.by_rsn: dict[str, list[Any]] = defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0, 0.0])
        self.by_sym: dict[str, list[Any]] = defaultdict(lambda: [0, 0, 0.0, 0.0, 0.0])

    def add(self, t: _TradeRec) -> None:
        self.total += 1
        w = 1 if t.net_e8 > 0 else 0
        self.tot_w += w
        self.tg += t.gross_usd
        self.tf += t.fees_usd
        self.tfn += t.funding_usd
        self.tn += t.net_usd
        rk = self.by_rsn[t.exit_reason or "-"]
        rk[0] += 1; rk[1] += t.gross_usd; rk[2] += t.fees_usd; rk[3] += t.net_usd; rk[4] += t.net_bps; rk[5] += t.hold_secs
        sk = self.by_sym[t.symbol or "-"]
        sk[0] += 1; sk[1] += w; sk[2] += t.gross_usd; sk[3] += t.fees_usd; sk[4] += t.net_usd


class _HeapItem:
    """Bounded min-heap wrapper evicting worst item first under desc/asc sort order."""

    __slots__ = ("key", "seq", "rec", "desc")

    def __init__(self, key: tuple[Any, ...], seq: int, rec: _TradeRec, desc: bool) -> None:
        self.key = key
        self.seq = seq
        self.rec = rec
        self.desc = desc

    def __lt__(self, other: _HeapItem) -> bool:
        if self.key != other.key:
            return (self.key < other.key) if self.desc else (self.key > other.key)
        return self.seq > other.seq


def _push_topk(heap: list[_HeapItem], item: _HeapItem, k: int) -> None:
    if k <= 0:
        return
    if len(heap) < k:
        heapq.heappush(heap, item)
    else:
        heapq.heappushpop(heap, item)


def _stream_trades_from_disk(
    disk_path: Path, canon_arm: str, canon_tier: str, legacy_filter_arm: bool,
    sym_f: str, side_f: str, rsn_f: str, pnl_f: str, stub_f: str,
    sort_by_n: str, reverse: bool, off: int, k: int, *, use_topk: bool,
) -> tuple[list[_TradeRec], int, set[str], set[str], _AggState]:
    agg = _AggState()
    matched: list[_TradeRec] = []
    non_none_heap: list[_HeapItem] = []
    none_heap: list[_HeapItem] = []
    unfiltered_total = 0
    sym_set: set[str] = set()
    rsn_set: set[str] = set()
    seq = 0
    try:
        with disk_path.open("rb") as fh:
            for raw_ln in fh:
                s = raw_ln.strip()
                if not s:
                    continue
                try:
                    row = json.loads(s.decode("utf-8", errors="replace"))
                except ValueError:
                    continue
                if not isinstance(row, dict):
                    continue
                if legacy_filter_arm and canon_from_token(str(row.get("arm") or "")) != canon_arm:
                    continue
                if norm_tier_or_empty(row.get("tier")) != canon_tier:
                    continue
                unfiltered_total += 1
                if sym := str(row.get("symbol") or "").upper():
                    sym_set.add(sym)
                if rsn := str(row.get("exit_reason") or ""):
                    rsn_set.add(rsn)
                if _matches_raw(row, sym_f, side_f, rsn_f, pnl_f, stub_f):
                    t = _TradeRec(row, canon_arm, canon_tier)
                    if use_topk:
                        agg.add(t)
                        val = _sort_value(t, sort_by_n)
                        if val is None:
                            _push_topk(none_heap, _HeapItem((t.ts_ns, t.trade_id), seq, t, reverse), k)
                        else:
                            _push_topk(non_none_heap, _HeapItem((val, t.ts_ns, t.trade_id), seq, t, reverse), k)
                        seq += 1
                    else:
                        matched.append(t)
    except OSError:
        return [], 0, set(), set(), _AggState()
    if use_topk:
        non_none_sorted = [it.rec for it in sorted(non_none_heap, reverse=True)]
        need_none = max(0, k - len(non_none_sorted))
        none_sorted = [it.rec for it in sorted(none_heap, reverse=True)[:need_none]] if need_none else []
        return (non_none_sorted + none_sorted)[off:k], unfiltered_total, sym_set, rsn_set, agg
    page_recs, full_agg = _sort_and_slice_full(matched, sort_by_n, reverse, off, k)
    return page_recs, unfiltered_total, sym_set, rsn_set, full_agg


def _sort_and_slice_full(
    matched: list[_TradeRec], sort_by_n: str, reverse: bool, off: int, k: int,
) -> tuple[list[_TradeRec], _AggState]:
    agg = _AggState()
    non_none: list[tuple[Any, _TradeRec]] = []
    none_recs: list[_TradeRec] = []
    for t in matched:
        agg.add(t)
        val = _sort_value(t, sort_by_n)
        if val is None:
            none_recs.append(t)
        else:
            non_none.append((val, t))
    non_none.sort(key=lambda item: (item[0], item[1].ts_ns, item[1].trade_id), reverse=reverse)
    none_recs.sort(key=lambda t: (t.ts_ns, t.trade_id), reverse=reverse)
    ordered = [item[1] for item in non_none] + none_recs
    return ordered[off:k], agg


def query_arm_trades(
    canon_arm: str,
    canon_tier: str,
    tier_trades_mem: list[_TradeRec],
    markouts: dict[int, tuple[float | None, float | None, float | None, float | None]],
    *,
    use_disk_stream: bool,
    disk_path: Path | None,
    legacy_filter_arm: bool,
    limit: int = 100,
    offset: int = 0,
    symbol: str = "",
    reason: str = "",
    exit_reason: str = "",
    side: str = "",
    pnl: str = "",
    stub: str = "",
    sort_by: str = "ts",
    sort_dir: str = "desc",
) -> dict[str, Any]:
    """Filter and sort 100% of closed trade history for one (arm, tier) prior to pagination."""
    if symbol.strip() and is_forbidden_all(symbol):
        raise ValueError("forbidden aggregate filter in arm trades query")
    sym_f = symbol.strip().upper()
    rsn_f = resolve_reason_filter(reason, exit_reason)
    side_f = normalize_side_filter(side)
    pnl_f = normalize_pnl_filter(pnl)
    stub_f = normalize_stub_filter(stub)
    sort_by_n = normalize_sort_by(sort_by)
    sort_dir_n = normalize_sort_dir(sort_dir)

    off, lim = max(0, _i(offset)), min(max(1, _i(limit, 100)), 1000)
    k = off + lim
    reverse = sort_dir_n == "desc"

    if use_disk_stream and disk_path is not None and disk_path.is_file():
        page_recs, unfiltered_total, sym_set, rsn_set, agg = _stream_trades_from_disk(
            disk_path, canon_arm, canon_tier, legacy_filter_arm,
            sym_f, side_f, rsn_f, pnl_f, stub_f, sort_by_n, reverse, off, k,
            use_topk=(k <= _MAX_STREAM_TOPK),
        )
    else:
        unfiltered_total = len(tier_trades_mem)
        sym_set = {t.symbol for t in tier_trades_mem if t.symbol}
        rsn_set = {t.exit_reason for t in tier_trades_mem if t.exit_reason}
        matched = [t for t in tier_trades_mem if _matches_rec(t, sym_f, side_f, rsn_f, pnl_f, stub_f)]
        page_recs, agg = _sort_and_slice_full(matched, sort_by_n, reverse, off, k)

    total = agg.total
    return {
        "arm": canon_arm, "tier": canon_tier,
        "total": total, "total_matched": total,
        "filtered_total": total, "unfiltered_total": unfiltered_total,
        "limit": lim, "offset": off,
        "sort_by": sort_by_n, "sort_dir": sort_dir_n,
        "applied_filters": {
            "symbol": sym_f, "side": side_f, "reason": rsn_f, "pnl": pnl_f, "stub": stub_f,
        },
        "available_symbols": sorted(set(universe_any(canon_arm)) | sym_set),
        "available_reasons": sorted(rsn_set),
        "totals": {
            "n": total, "wins": agg.tot_w, "losses": total - agg.tot_w,
            "wr_pct": round(100.0 * agg.tot_w / total, 1) if total else 0.0,
            "gross_usd": round(agg.tg, 4), "fees_usd": round(agg.tf, 4),
            "funding_usd": round(agg.tfn, 4), "net_usd": round(agg.tn, 4),
        },
        "by_reason": [
            {"exit_reason": r, "n": v[0], "gross_usd": round(v[1], 4), "fees_usd": round(v[2], 4), "net_usd": round(v[3], 4), "avg_bps": round(v[4] / v[0], 2) if v[0] else 0.0, "avg_hold_secs": round(v[5] / v[0], 1) if v[0] else 0.0}
            for r, v in sorted(agg.by_rsn.items(), key=lambda kv: kv[1][3])
        ],
        "by_symbol": [
            {"symbol": s, "n": v[0], "wins": v[1], "losses": v[0] - v[1], "wr_pct": round(100.0 * v[1] / v[0], 1) if v[0] else 0.0, "gross_usd": round(v[2], 4), "fees_usd": round(v[3], 4), "net_usd": round(v[4], 4)}
            for s, v in sorted(agg.by_sym.items(), key=lambda kv: kv[1][4])
        ],
        "items": [t.to_dict(markouts.get(t.trade_id)) for t in page_recs],
    }
