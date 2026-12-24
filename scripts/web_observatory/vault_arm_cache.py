"""Per-arm incremental vault cache with fast-skip RAM protection for V4.3 telemetry."""
from __future__ import annotations

from collections import OrderedDict, defaultdict, deque
from pathlib import Path
import sys
from typing import Any

from . import E8_F, norm_tier_or_empty
from .bg01_metrics import Bg01Tracker, parse_run_10_20
from .goal_metrics import compress_compact_series, tier100_compact_from_tier
from .vault_records import (
    _BG01_RECENT_MAXLEN, _EVENTS_MAXLEN, _FEEDER_MAXLEN, _MARKOUTS_MAXLEN,
    _MAX_TRACKED_SYMBOLS, _MID_SYM_MAXLEN, _MK_KEYS, _REGIME_MAXLEN, _TRADES_MAXLEN,
    _EventRec, _FifoAccum, _JsonlTail, _RegimePoint, _TradeRec, _f, _i, _opt_f,
)

_MAX_PRUNE_BY_POS = 512
_MAX_EVENT_COUNT_KEYS = 256


class _ArmVaultCache:
    """Bounded-RAM streaming cache for a single isolated arm vault."""

    def __init__(self, arm: str, vdir: str) -> None:
        self.arm, self.vdir = sys.intern(arm), vdir
        self.tr_tail, self.ev_tail, self.reg_tail = _JsonlTail(), _JsonlTail(), _JsonlTail()
        self.trades: deque[_TradeRec] = deque(maxlen=_TRADES_MAXLEN)
        self.events: deque[_EventRec] = deque(maxlen=_EVENTS_MAXLEN)
        self.markouts_by_tid: OrderedDict[int, tuple[float | None, float | None, float | None, float | None]] = OrderedDict()
        self.regime_history: deque[_RegimePoint] = deque(maxlen=_REGIME_MAXLEN)
        self.tier100_series: list[tuple[int, float]] = []
        self.mid_history_by_sym: dict[str, deque[tuple[int, float]]] = {}
        self.feeder_events: deque[_EventRec] = deque(maxlen=_FEEDER_MAXLEN)
        self.feeder_last_ts_ns: int = 0
        self.feeder_last_status: str = ""
        self.feeder_last_detail: str = ""
        self.feeder_reconnects: int = 0
        self.last_engine_rss_kib: int = 0
        self.last_engine_rss_ts_ns: int = 0
        self.last_feeder_rss_kib: int = 0
        self.last_feeder_rss_ts_ns: int = 0
        self.latest_trade_by_tier: dict[str, dict[str, Any]] = {}
        self.fifo_by_tier: dict[str, _FifoAccum] = defaultdict(_FifoAccum)
        self.event_counts: dict[tuple[str, str], int] = defaultdict(int)
        self.sweep_counts: dict[str, int] = defaultdict(int)
        self.cycle_flush_counts: dict[str, int] = defaultdict(int)
        self.target_flush_counts: dict[str, int] = defaultdict(int)
        self.prune_counts: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
        self.prune_by_pos: dict[tuple[str, str, str], tuple[int, str]] = {}
        self.latest_regime: dict[str, Any] | None = None
        self.trades_total = self.events_total = self.regime_pulses = self.first_ts_ns = 0
        self.post_close_total = self.post_close_completed = 0
        self.post_close_hit_p8_up = self.post_close_hit_p8_down = 0
        self.post_close_sum_mfe = self.post_close_sum_mae = 0.0
        self.bg01_post_tp_count = self.bg01_plus20 = self.bg01_minus10 = self.bg01_timeout = 0
        self.bg01_recent: deque[dict[str, Any]] = deque(maxlen=_BG01_RECENT_MAXLEN)
        self.bg01_1t: Bg01Tracker = Bg01Tracker()
        self.seen_symbols: set[str] = set()
        self.flight_bb_total = self.flight_bb_fast500 = self.flight_bb_near10 = self.flight_bb_liq = 0
        self.shield_storm_count = self.shield_vol_cap_count = self.shield_dir_drift_count = 0
        self.last_dir_drift_6h_bps: float | None = None
        self.last_drain_ts_ns: int = 0
        self.last_drain_enabled: bool = False
        self.mid_e8_present_total = self.mid_e8_slots_total = 0

    def _note_ts(self, ts_ns: int) -> None:
        if ts_ns > 0 and (self.first_ts_ns == 0 or ts_ns < self.first_ts_ns):
            self.first_ts_ns = ts_ns

    def _reset_trades(self) -> None:
        self.trades.clear()
        self.latest_trade_by_tier.clear()
        self.fifo_by_tier.clear()
        self.trades_total = 0

    def _reset_events(self) -> None:
        for c in (
            self.events, self.markouts_by_tid, self.event_counts, self.sweep_counts,
            self.cycle_flush_counts, self.target_flush_counts, self.prune_counts,
            self.prune_by_pos, self.feeder_events, self.bg01_recent,
        ):
            c.clear()
        self.bg01_1t.reset()
        self.events_total = 0
        self.feeder_last_ts_ns = 0
        self.feeder_last_status = ""
        self.feeder_last_detail = ""
        self.feeder_reconnects = 0
        self.last_engine_rss_kib = self.last_engine_rss_ts_ns = 0
        self.last_feeder_rss_kib = self.last_feeder_rss_ts_ns = 0
        self.post_close_total = self.post_close_completed = 0
        self.post_close_hit_p8_up = self.post_close_hit_p8_down = 0
        self.post_close_sum_mfe = self.post_close_sum_mae = 0.0
        self.bg01_post_tp_count = self.bg01_plus20 = self.bg01_minus10 = self.bg01_timeout = 0
        self.flight_bb_total = self.flight_bb_fast500 = self.flight_bb_near10 = self.flight_bb_liq = 0
        self.shield_storm_count = self.shield_vol_cap_count = self.shield_dir_drift_count = 0
        self.last_dir_drift_6h_bps = None
        self.last_drain_ts_ns = 0
        self.last_drain_enabled = False

    def _reset_regime(self) -> None:
        self.latest_regime = None
        self.tier100_series.clear()
        self.regime_history.clear()
        self.mid_history_by_sym.clear()
        self.regime_pulses = 0
        self.mid_e8_present_total = self.mid_e8_slots_total = 0

    def ingest_trade(self, row: dict[str, Any]) -> None:
        tier = norm_tier_or_empty(row.get("tier"))
        if not tier:
            return
        rec = _TradeRec(row, self.arm, tier)
        self.trades.append(rec)
        if rec.symbol and len(self.seen_symbols) < _MAX_TRACKED_SYMBOLS:
            self.seen_symbols.add(rec.symbol)
        self.fifo_by_tier[tier].record(rec.fill_ratio, rec.exit_reason, rec.net_bps, rec.net_usd)
        self.latest_trade_by_tier[tier] = {
            k: row[k]
            for k in (
                "vault_locked_e8", "sinking_fund_after_e8", "vault_pending_e8",
                "compound_e8", "effective_clip_e8", "treasury_phase",
            )
            if k in row and row[k] is not None
        }
        self.trades_total += 1
        self._note_ts(rec.ts_ns)

    def ingest_event(self, row: dict[str, Any]) -> None:
        et = str(row.get("event_type") or "")
        tier = "" if et in ("feeder_status", "global_drain_mode_changed") else norm_tier_or_empty(row.get("tier"))
        ts_ns = _i(row.get("ts_ns"))
        self.events_total += 1
        self._note_ts(ts_ns)
        ec_key = (sys.intern(tier), sys.intern(et))
        if ec_key in self.event_counts or len(self.event_counts) < _MAX_EVENT_COUNT_KEYS:
            self.event_counts[ec_key] += 1

        if et == "global_drain_mode_changed":
            if ts_ns >= self.last_drain_ts_ns:
                self.last_drain_ts_ns = ts_ns
                self.last_drain_enabled = bool(row.get("enabled", False))
            return

        if et == "flight_blackbox_60s":
            self.flight_bb_total += 1
            trig = str(row.get("trigger") or "").strip()
            if trig == "fast_dd_500bp":
                self.flight_bb_fast500 += 1
            elif trig == "near_liq_10pct":
                self.flight_bb_near10 += 1
            elif trig == "isolated_liquidation":
                self.flight_bb_liq += 1
            return

        if et == "post_tp_first_hit_60s":
            self.bg01_post_tp_count += 1
            hit = str(row.get("first_hit_10_20") or row.get("run_10_20") or "").strip()
            outcome = parse_run_10_20(row)
            if outcome == "plus_b":
                self.bg01_plus20 += 1
            elif outcome == "minus_a":
                self.bg01_minus10 += 1
            elif outcome == "timeout":
                self.bg01_timeout += 1
            if tier == "Tier100":
                self.bg01_1t.record(row)
            self.bg01_recent.append({
                "ts_ns": ts_ns,
                "tier": tier,
                "trade_id": _i(row.get("trade_id")),
                "symbol": sys.intern(str(row.get("symbol") or "").upper()),
                "side": sys.intern(str(row.get("side") or "")),
                "first_hit_10_20": sys.intern(hit),
                "first_hit_ms": _i(row.get("first_hit_ms")),
                "mo_60s_bps": _opt_f(row.get("mo_60s_bps")),
            })
            return

        if et == "shield_veto_signal":
            layer = str(row.get("layer") or "").strip().lower().replace("_", "")
            if layer == "stormshield":
                self.shield_storm_count += 1
            elif layer == "volcap":
                self.shield_vol_cap_count += 1
            elif layer == "dirdrift":
                self.shield_dir_drift_count += 1
                if (dd_bps := _opt_f(row.get("dir_drift_6h_bps"))) is not None:
                    self.last_dir_drift_6h_bps = dd_bps
            return

        if et in ("queue_abort", "slot_veto_signal", "post_abort_15s"):
            return

        if et == "post_close_update":
            self.post_close_total += 1
            if bool(row.get("completed", False)):
                self.post_close_completed += 1
            hm = str(row.get("hit_maker_p8") or "").strip().lower()
            if hm == "up":
                self.post_close_hit_p8_up += 1
            elif hm == "down":
                self.post_close_hit_p8_down += 1
            self.post_close_sum_mfe += _f(row.get("post_mfe_bps"))
            self.post_close_sum_mae += _f(row.get("post_mae_bps"))
            return

        if et == "markout_update":
            if (tid := _i(row.get("trade_id"))) > 0:
                v0, v1, v2, v3 = (_opt_f(row.get(k)) for k in _MK_KEYS)
                mk = (
                    round(v0, 3) if v0 is not None else None,
                    round(v1, 3) if v1 is not None else None,
                    round(v2, 3) if v2 is not None else None,
                    round(v3, 3) if v3 is not None else None,
                )
                self.markouts_by_tid[tid] = mk
                self.markouts_by_tid.move_to_end(tid)
                while len(self.markouts_by_tid) > _MARKOUTS_MAXLEN:
                    self.markouts_by_tid.popitem(last=False)
            return

        sym = str(row.get("symbol") or "").upper()
        ev = _EventRec(row, self.arm, tier, et, sym, ts_ns)

        if et == "feeder_status":
            st_str = ev.status or ""
            if ts_ns >= self.feeder_last_ts_ns:
                self.feeder_last_ts_ns = ts_ns
                self.feeder_last_status = st_str
                self.feeder_last_detail = ev.detail or ""
            if row.get("engine_rss_kib") is not None and ts_ns >= self.last_engine_rss_ts_ns:
                self.last_engine_rss_kib = max(0, _i(row.get("engine_rss_kib")))
                self.last_engine_rss_ts_ns = ts_ns
            if row.get("feeder_rss_kib") is not None and ts_ns >= self.last_feeder_rss_ts_ns:
                self.last_feeder_rss_kib = max(0, _i(row.get("feeder_rss_kib")))
                self.last_feeder_rss_ts_ns = ts_ns
            if "RECONNECT" in st_str.upper():
                self.feeder_reconnects += 1
            self.feeder_events.append(ev)
            self.events.append(ev)
            return

        self.events.append(ev)
        if et == "vault_sweep" and tier:
            self.sweep_counts[tier] += 1
        elif et == "cycle_flush" and tier:
            self.cycle_flush_counts[tier] += 1
            var_norm = str(ev.variant or "").strip().lower().replace("_", "")
            if var_norm == "targetmtmall" or (var_norm != "manual" and _i(ev.target_bps) > 0):
                self.target_flush_counts[tier] += 1
        elif et == "prune_action" and tier:
            if (idx := {"AntiStub": 0, "BreakevenDecay": 1, "Emergency": 2}.get(ev.rule or "")) is not None:
                self.prune_counts[tier][idx] += 1
            pos_key = (tier, ev.symbol, ev.side)
            if pos_key not in self.prune_by_pos:
                while len(self.prune_by_pos) >= _MAX_PRUNE_BY_POS:
                    oldest_k = min(self.prune_by_pos, key=lambda k: self.prune_by_pos[k][0])
                    del self.prune_by_pos[oldest_k]
            self.prune_by_pos[pos_key] = (ts_ns, ev.rule or "Pruned")

    def ingest_regime(self, row: dict[str, Any]) -> None:
        pseq = _i(row.get("pulse_seq"))
        ts_ns = _i(row.get("ts_ns"))
        btc_u = _f(row.get("btc_u_bps"))
        self.regime_pulses += 1
        self._note_ts(ts_ns)
        syms = row.get("symbols") or ()
        sym_cnt = mid_present = 0
        ts_ms = ts_ns // 1_000_000
        for s_row in syms:
            if not isinstance(s_row, dict):
                continue
            sym_cnt += 1
            m_raw = s_row.get("mid_e8")
            if m_raw is not None and (m_e8 := _i(m_raw)) > 0:
                mid_present += 1
                if ts_ms > 0 and (sym_s := str(s_row.get("symbol") or "").upper()):
                    sym_i = sys.intern(sym_s)
                    dq = self.mid_history_by_sym.get(sym_i)
                    if dq is None and len(self.mid_history_by_sym) < _MAX_TRACKED_SYMBOLS:
                        dq = deque(maxlen=_MID_SYM_MAXLEN)
                        self.mid_history_by_sym[sym_i] = dq
                    if dq is not None:
                        dq.append((ts_ms, m_e8 / E8_F))
        self.mid_e8_present_total += mid_present
        self.mid_e8_slots_total += sym_cnt
        self.regime_history.append(_RegimePoint(pseq, ts_ns // 1_000_000_000, btc_u, mid_present, sym_cnt))
        self.latest_regime = {
            "pulse_seq": pseq, "ts_ns": ts_ns, "btc_u_bps": btc_u,
            "symbols_count": sym_cnt, "tiers": row.get("tiers") or (),
        }
        for tr in row.get("tiers") or ():
            if isinstance(tr, dict) and norm_tier_or_empty(tr.get("tier")) == "Tier100":
                pt = tier100_compact_from_tier(ts_ns, tr)
                if self.tier100_series and pt[0] == self.tier100_series[-1][0]:
                    self.tier100_series[-1] = pt
                else:
                    self.tier100_series.append(pt)
                if len(self.tier100_series) > 600:
                    self.tier100_series = compress_compact_series(self.tier100_series, 300)
                break

    def poll(self, vault_dir: Path) -> None:
        vp = vault_dir / self.vdir
        self.tr_tail.poll(vp / "trades.jsonl", on_row=self.ingest_trade, on_reset=self._reset_trades)
        self.ev_tail.poll(vp / "events.jsonl", on_row=self.ingest_event, on_reset=self._reset_events)
        self.reg_tail.poll(vp / "regime_1m.jsonl", on_row=self.ingest_regime, on_reset=self._reset_regime)
