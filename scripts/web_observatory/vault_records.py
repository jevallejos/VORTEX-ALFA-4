"""Lightweight bounded-RAM record types, JSONL tailer, and numeric parsers for V4.3 observatory vaults."""
from __future__ import annotations

from collections import deque
import json
from pathlib import Path
import sys
from typing import Any, Callable

from . import E8_F

HEALTH_TTL_SECS, TARGET_HOURS, MIB = 10.0, 168.0, 1024.0 * 1024.0
_PRUNE_LVL = {
    "AntiStub": "Nivel 0 (AntiStub)",
    "BreakevenDecay": "Nivel 1 (BreakevenDecay)",
    "Emergency": "Nivel 2 (Emergency)",
}
_VETO_KEYS = ("oracle", "hawkes", "friction", "vol_cap", "storm_shield", "dir_drift", "btc_guard", "slot_cap", "imbalance_penalty")
_MK_KEYS = ("markout_1s_bps", "markout_5s_bps", "markout_15s_bps", "markout_60s_bps")
_TRADES_MAXLEN = 2000
_EVENTS_MAXLEN = 1000
_MARKOUTS_MAXLEN = 2000
_REGIME_MAXLEN = 1500
_MID_SYM_MAXLEN = 240
_FEEDER_MAXLEN = 20
_BG01_RECENT_MAXLEN = 25
_EVENT_OPT_SLOTS = (
    "cycle_op_gain_e8", "liq_debt_e8", "debt_paid_e8", "babies_spared", "g_cycle_e8",
    "actual_red_cost_e8", "net_post_e8", "vault_transfer_e8", "capital_retained_e8",
    "op_wallet_after_e8", "vault_locked_after_e8", "reds_closed", "taker_fills",
    "theta_pct", "ratio_pct", "drift_e8", "variant", "cycle_num", "rule", "action",
    "target_bps", "target_e8", "cycle_start_w_op_e8", "realizable_equity_e8",
    "closed_positions", "vault_swept_e8", "liq_debt_paid_e8",
    "cost_e8", "sinking_fund_e8", "mae_bps", "amount_e8", "vault_pending_after_e8",
    "phase_after", "mark_price_e8", "funding_cost_e8", "margin_lost_e8", "net_e8",
    "trade_id", "status", "detail", "engine_rss_kib", "feeder_rss_kib",
    "cmd_id", "requested_arm", "closed_count", "exit_px_e8", "realized_net_e8", "cooldown_until_ns", "cycles_completed",
    "reserve_reimbursed_e8", "manual_reserve_after_e8", "required_reserve_e8", "available_reserve_e8",
)


def _i(v: Any, d: int = 0) -> int:
    try:
        return int(v) if v is not None else d
    except (TypeError, ValueError):
        return d


def _f(v: Any, d: float = 0.0) -> float:
    try:
        x = float(v) if v is not None else d
        return x if x == x and x not in (float("inf"), float("-inf")) else d
    except (TypeError, ValueError):
        return d


def _opt_i(v: Any) -> int | None:
    return _i(v) if v is not None else None


def _opt_f(v: Any) -> float | None:
    if v is None:
        return None
    try:
        x = float(v)
        return x if x == x and x not in (float("inf"), float("-inf")) else None
    except (TypeError, ValueError):
        return None


def _opt_intern(v: Any) -> str | None:
    return sys.intern(str(v)) if v is not None else None


def _quantile(vals: list[float], q: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = max(0.0, min(1.0, q)) * (len(s) - 1)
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
    try:
        st = path.stat()
        sig = (st.st_mtime_ns, st.st_size, getattr(st, "st_ino", 0))
        if (hit := cache.get(key)) and hit[0] == sig:
            return hit[1]
        raw = path.read_text(encoding="utf-8", errors="replace").strip()
        if raw and isinstance(obj := json.loads(raw), dict):
            cache[key] = (sig, obj)
            return obj
    except (OSError, ValueError, TypeError):
        pass
    return hit[1] if (hit := cache.get(key)) else None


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
            sig = (st.st_mtime_ns, st.st_size, getattr(st, "st_ino", 0))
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


class _TradeRec:
    """Compact slotted closed trade record supporting V4.1, V4.2.1, and V4.3 telemetry fields."""

    __slots__ = (
        "trade_id", "arm", "tier", "symbol", "side", "ts_ns", "first_fill_ts_ns",
        "hold_secs", "fees_usd", "fee_in_usd", "fee_out_usd", "net_e8", "drift_e8",
        "exit_reason", "prune_rule", "fill_ratio", "is_stub_fill", "qty",
        "entry_px", "exit_px", "gross_usd", "funding_usd", "net_usd",
        "wallet_after_usd", "vault_locked_usd", "sinking_fund_after_usd",
        "net_bps", "mfe_bps", "mae_bps", "min_dist_liq_pct", "score_3f",
        "u_bin_bps", "spread_bin_bps", "spread_byb_bps", "sigma_60s_bps",
        "queue_wait_ms", "l1_ratio_at_fill", "vetoes_caused_while_open",
        "tp_clamped_16", "age_at_max_mae_s",
        "exit_tfi_10s", "exit_sigma_15m_bps", "exit_er_5m",
        "exit_opp_l5_e8", "exit_queue_wait_ms",
    )

    def __init__(self, row: dict[str, Any], arm: str, tier: str) -> None:
        fees_e8 = _i(row["fees_e8"]) if row.get("fees_e8") is not None else _i(row.get("fee_in_e8")) + _i(row.get("fee_out_e8"))
        self.trade_id: int = _i(row.get("trade_id"))
        self.arm: str = sys.intern(arm)
        self.tier: str = sys.intern(tier)
        self.symbol: str = sys.intern(str(row.get("symbol") or "").upper())
        self.side: str = sys.intern(str(row.get("side") or ""))
        self.ts_ns: int = _i(row.get("close_ts_ns") or row.get("ts_ns"))
        self.first_fill_ts_ns: int = _i(row.get("first_fill_ts_ns"))
        self.hold_secs: float = _f(row["hold_secs"]) if row.get("hold_secs") is not None else _i(row.get("hold_ns")) / 1e9
        self.fees_usd: float = fees_e8 / E8_F
        self.fee_in_usd: float = (_i(row.get("fee_in_e8")) / E8_F) if row.get("fee_in_e8") is not None else (fees_e8 / (2.0 * E8_F))
        self.fee_out_usd: float = (_i(row.get("fee_out_e8")) / E8_F) if row.get("fee_out_e8") is not None else (fees_e8 / (2.0 * E8_F))
        self.net_e8: int = _i(row.get("net_e8"))
        self.drift_e8: int = _i(row.get("drift_e8"))
        self.exit_reason: str = sys.intern(str(row.get("exit_reason") or ""))
        self.prune_rule: str = sys.intern(str(row.get("prune_rule") or "None"))
        self.fill_ratio: float = _f(row.get("fill_ratio"), 1.0)
        self.is_stub_fill: bool = bool(row.get("is_stub_fill", False))
        self.qty: float = _i(row.get("qty_e8")) / E8_F
        self.entry_px: float = _i(row.get("entry_px_e8")) / E8_F
        self.exit_px: float = _i(row.get("exit_px_e8")) / E8_F
        self.gross_usd: float = _i(row.get("gross_e8")) / E8_F
        self.funding_usd: float = _i(row.get("funding_e8")) / E8_F
        self.net_usd: float = self.net_e8 / E8_F
        self.wallet_after_usd: float = _i(row.get("wallet_after_e8")) / E8_F
        self.vault_locked_usd: float = _i(row.get("vault_locked_e8")) / E8_F
        self.sinking_fund_after_usd: float = _i(row.get("sinking_fund_after_e8")) / E8_F
        self.net_bps: float = _f(row.get("net_bps"))
        self.mfe_bps: float = _f(row.get("mfe_bps"))
        self.mae_bps: float = _f(row.get("mae_bps"))
        self.min_dist_liq_pct: float = _f(row.get("min_dist_liq_pct"))
        self.score_3f: float = _f(row.get("score_3f"))
        self.u_bin_bps: float = _f(row.get("u_bin_bps"))
        self.spread_bin_bps: float = _f(row.get("spread_bin_bps"))
        self.spread_byb_bps: float = _f(row.get("spread_byb_bps"))
        self.sigma_60s_bps: float = _f(row.get("sigma_60s_bps"))
        self.queue_wait_ms: int | None = _opt_i(row.get("queue_wait_ms"))
        self.l1_ratio_at_fill: float | None = _opt_f(row.get("l1_ratio_at_fill"))
        self.vetoes_caused_while_open: int | None = _opt_i(row.get("vetoes_caused_while_open"))
        raw_tc = row.get("tp_clamped_16")
        self.tp_clamped_16: int | None = _opt_i(int(raw_tc)) if raw_tc is not None else None
        self.age_at_max_mae_s: int | None = _opt_i(row.get("age_at_max_mae_s"))
        self.exit_tfi_10s: float | None = _opt_f(row.get("exit_tfi_10s"))
        self.exit_sigma_15m_bps: float | None = _opt_f(row.get("exit_sigma_15m_bps"))
        self.exit_er_5m: float | None = _opt_f(row.get("exit_er_5m"))
        self.exit_opp_l5_e8: int | None = _opt_i(row.get("exit_opp_l5_e8"))
        self.exit_queue_wait_ms: int | None = _opt_i(row.get("exit_queue_wait_ms"))

    def to_dict(self, mk_tuple: tuple[float | None, float | None, float | None, float | None] | None = None) -> dict[str, Any]:
        mk = mk_tuple or (None, None, None, None)
        return {
            "trade_id": self.trade_id, "arm": self.arm, "tier": self.tier, "symbol": self.symbol, "side": self.side,
            "ts_ns": self.ts_ns, "close_ts_ns": self.ts_ns, "first_fill_ts_ns": self.first_fill_ts_ns,
            "hold_secs": self.hold_secs, "fees_usd": self.fees_usd, "fee_in_usd": self.fee_in_usd,
            "fee_out_usd": self.fee_out_usd, "net_e8": self.net_e8, "drift_e8": self.drift_e8,
            "exit_reason": self.exit_reason, "prune_rule": self.prune_rule,
            "fill_ratio": self.fill_ratio, "is_stub_fill": self.is_stub_fill,
            "qty": self.qty, "entry_px": self.entry_px, "exit_px": self.exit_px,
            "gross_usd": self.gross_usd, "funding_usd": self.funding_usd, "net_usd": self.net_usd,
            "wallet_after_usd": self.wallet_after_usd, "vault_locked_usd": self.vault_locked_usd,
            "sinking_fund_after_usd": self.sinking_fund_after_usd,
            "net_bps": self.net_bps, "mfe_bps": self.mfe_bps, "mae_bps": self.mae_bps,
            "min_dist_liq_pct": self.min_dist_liq_pct, "score_3f": self.score_3f,
            "u_bin_bps": self.u_bin_bps, "spread_bin_bps": self.spread_bin_bps,
            "spread_byb_bps": self.spread_byb_bps, "sigma_60s_bps": self.sigma_60s_bps,
            "queue_wait_ms": self.queue_wait_ms, "l1_ratio_at_fill": self.l1_ratio_at_fill,
            "vetoes_caused_while_open": self.vetoes_caused_while_open,
            "tp_clamped_16": self.tp_clamped_16, "age_at_max_mae_s": self.age_at_max_mae_s,
            "exit_tfi_10s": self.exit_tfi_10s,
            "exit_sigma_15m_bps": self.exit_sigma_15m_bps,
            "exit_er_5m": self.exit_er_5m,
            "exit_opp_l5_e8": self.exit_opp_l5_e8,
            "exit_queue_wait_ms": self.exit_queue_wait_ms,
            "markout_1s_bps": mk[0], "markout_5s_bps": mk[1], "markout_15s_bps": mk[2], "markout_60s_bps": mk[3],
        }


class _EventRec:
    """Compact slotted vault event record."""

    __slots__ = ("arm", "tier", "event_type", "symbol", "side", "ts_ns") + _EVENT_OPT_SLOTS

    def __init__(self, row: dict[str, Any], arm: str, tier: str, et: str, sym: str, ts_ns: int) -> None:
        self.arm: str = sys.intern(arm)
        self.tier: str = sys.intern(tier)
        self.event_type: str = sys.intern(et)
        self.symbol: str = sys.intern(sym)
        self.side: str = sys.intern(str(row.get("side") or ""))
        self.ts_ns: int = ts_ns
        self.cycle_op_gain_e8 = _opt_i(row.get("cycle_op_gain_e8"))
        self.liq_debt_e8 = _opt_i(row.get("liq_debt_e8"))
        self.debt_paid_e8 = _opt_i(row.get("debt_paid_e8"))
        self.babies_spared = _opt_i(row.get("babies_spared"))
        self.g_cycle_e8 = _opt_i(row.get("g_cycle_e8"))
        self.actual_red_cost_e8 = _opt_i(row.get("actual_red_cost_e8"))
        self.net_post_e8 = _opt_i(row.get("net_post_e8"))
        self.vault_transfer_e8 = _opt_i(row.get("vault_transfer_e8"))
        self.capital_retained_e8 = _opt_i(row.get("capital_retained_e8"))
        self.op_wallet_after_e8 = _opt_i(row.get("op_wallet_after_e8"))
        self.vault_locked_after_e8 = _opt_i(row.get("vault_locked_after_e8"))
        self.reds_closed = _opt_i(row.get("reds_closed"))
        self.taker_fills = _opt_i(row.get("taker_fills"))
        self.theta_pct = _opt_f(row.get("theta_pct"))
        self.ratio_pct = _opt_f(row.get("ratio_pct"))
        self.drift_e8 = _opt_i(row.get("drift_e8"))
        self.variant = _opt_intern(row.get("variant"))
        self.cycle_num = _opt_i(row.get("cycle_num"))
        self.rule = _opt_intern(row.get("rule"))
        self.action = _opt_intern(row.get("action"))
        self.target_bps = _opt_i(row.get("target_bps"))
        self.target_e8 = _opt_i(row.get("target_e8"))
        self.cycle_start_w_op_e8 = _opt_i(row.get("cycle_start_w_op_e8"))
        self.realizable_equity_e8 = _opt_i(row.get("realizable_equity_e8"))
        self.closed_positions = _opt_i(row.get("closed_positions"))
        self.vault_swept_e8 = _opt_i(row.get("vault_swept_e8"))
        self.liq_debt_paid_e8 = _opt_i(row.get("liq_debt_paid_e8"))
        self.cost_e8 = _opt_i(row.get("cost_e8"))
        sf_raw = row.get("sinking_fund_e8") if row.get("sinking_fund_e8") is not None else row.get("sinking_fund_after_e8")
        self.sinking_fund_e8 = _opt_i(sf_raw)
        self.mae_bps = _opt_f(row.get("mae_bps"))
        self.amount_e8 = _opt_i(row.get("amount_e8"))
        self.vault_pending_after_e8 = _opt_i(row.get("vault_pending_after_e8"))
        self.phase_after = _opt_intern(row.get("phase_after"))
        mp_raw = row.get("mark_price_e8") if row.get("mark_price_e8") is not None else row.get("mark_px_e8")
        self.mark_price_e8 = _opt_i(mp_raw)
        self.funding_cost_e8 = _opt_i(row.get("funding_cost_e8"))
        self.margin_lost_e8 = _opt_i(row.get("margin_lost_e8"))
        self.net_e8 = _opt_i(row.get("net_e8"))
        self.trade_id = _opt_i(row.get("trade_id"))
        self.status = _opt_intern(row.get("status"))
        self.detail = str(row["detail"]) if row.get("detail") is not None else None
        self.engine_rss_kib = _opt_i(row.get("engine_rss_kib"))
        self.feeder_rss_kib = _opt_i(row.get("feeder_rss_kib"))
        self.cmd_id = _opt_intern(row.get("cmd_id"))
        self.requested_arm = _opt_intern(row.get("requested_arm"))
        self.closed_count = _opt_i(row.get("closed_count"))
        self.exit_px_e8 = _opt_i(row.get("exit_px_e8"))
        self.realized_net_e8 = _opt_i(row.get("realized_net_e8"))
        self.cooldown_until_ns = _opt_i(row.get("cooldown_until_ns"))
        self.cycles_completed = _opt_i(row.get("cycles_completed"))
        self.reserve_reimbursed_e8 = _opt_i(row.get("reserve_reimbursed_e8"))
        self.manual_reserve_after_e8 = _opt_i(row.get("manual_reserve_after_e8"))
        self.required_reserve_e8 = _opt_i(row.get("required_reserve_e8"))
        self.available_reserve_e8 = _opt_i(row.get("available_reserve_e8"))

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "arm": self.arm, "tier": self.tier, "event_type": self.event_type, "ts_ns": self.ts_ns,
        }
        if self.symbol:
            out["symbol"] = self.symbol
        if self.side:
            out["side"] = self.side
        for slot in _EVENT_OPT_SLOTS:
            if (val := getattr(self, slot)) is not None:
                out[slot] = val
        return out


class _MarketBar1m:
    __slots__ = (
        "ts_ms", "open_px", "high_px", "low_px", "close_px",
        "min_l1_depth_usd", "spread_max_1m_bps", "sigma_60s_bps", "ticks_1m",
    )

    def __init__(
        self,
        ts_ms: int,
        open_px: float,
        high_px: float,
        low_px: float,
        close_px: float,
        min_l1_depth_usd: float,
        spread_max_1m_bps: float,
        sigma_60s_bps: float,
        ticks_1m: int,
    ) -> None:
        self.ts_ms = ts_ms
        self.open_px = open_px
        self.high_px = high_px
        self.low_px = low_px
        self.close_px = close_px
        self.min_l1_depth_usd = min_l1_depth_usd
        self.spread_max_1m_bps = spread_max_1m_bps
        self.sigma_60s_bps = sigma_60s_bps
        self.ticks_1m = ticks_1m


class _RegimePoint:
    __slots__ = ("pulse_seq", "ts_s", "btc_u_bps", "mid_present", "symbols_count")

    def __init__(self, pulse_seq: int, ts_s: int, btc_u_bps: float, mid_present: int, symbols_count: int) -> None:
        self.pulse_seq = pulse_seq
        self.ts_s = ts_s
        self.btc_u_bps = btc_u_bps
        self.mid_present = mid_present
        self.symbols_count = symbols_count


class _FifoAccum:
    __slots__ = ("trades", "sum_fill", "stubs", "fulls", "tp_n", "sum_tp_bps", "net_usd", "sample")

    def __init__(self) -> None:
        self.trades: int = 0
        self.sum_fill: float = 0.0
        self.stubs: int = 0
        self.fulls: int = 0
        self.tp_n: int = 0
        self.sum_tp_bps: float = 0.0
        self.net_usd: float = 0.0
        self.sample: deque[float] = deque(maxlen=512)

    def record(self, fill_ratio: float, exit_reason: str, net_bps: float, net_usd: float) -> None:
        self.trades += 1
        self.sum_fill += fill_ratio
        if fill_ratio < 0.15:
            self.stubs += 1
        if fill_ratio >= 0.99:
            self.fulls += 1
        if exit_reason == "TakeProfitSv":
            self.tp_n += 1
            self.sum_tp_bps += net_bps
        self.net_usd += net_usd
        self.sample.append(fill_ratio)
