"""Thread-safe V4.3 vault observatory store, streaming market reader, and host health collector."""
from __future__ import annotations

from collections import deque
from pathlib import Path
import sys
import threading
import time
from typing import Any

from . import (
    ARM_META, E8_F, V4_ARMS, V4_DEFAULT_TIERS, V4_TIERS,
    is_forbidden_all, norm_tier_or_empty,
    resolve_arm_strict, resolve_tier_strict,
)
from .goal_metrics import compress_compact_series, tier100_compact_from_tier
from .vault_arm_cache import _ArmVaultCache
from .vault_builders import _build_open_position, _build_portfolio_row, build_audit_text
from .vault_history import (
    _V4_SVCS, collect_server_health as _collect_server_health, dir_from_canon,
    discover_vault_arms, ensure_arm_cache, resolve_historical_arm, universe_any,
)
from .vault_payload import assemble_audit_payload
from .vault_records import (
    HEALTH_TTL_SECS, MIB, TARGET_HOURS, _MID_SYM_MAXLEN,
    _EventRec, _FifoAccum, _JsonlTail, _MarketBar1m, _RegimePoint, _TradeRec,
    _f, _i, _opt_f, _opt_i, _quantile, _read_json_cached,
)
from .vault_trades_query import query_arm_trades


class VaultObservatoryStore:
    """Isolated V4.3 CycleV2 & Fortress V3 observatory store (plus V4.1/V4.2.1 retrocompat)."""

    def __init__(
        self, vault_dir: Path | None = None, summary_path: Path | None = None,
        events_path: Path | None = None, trades_path: Path | None = None,
    ) -> None:
        self.vault_dir = Path(vault_dir) if vault_dir else None
        self.summary_path = Path(summary_path) if summary_path else None
        self.events_path = Path(events_path) if events_path else None
        self.trades_path = Path(trades_path) if trades_path else None
        self._lock = threading.Lock()
        self._arms = {a: _ArmVaultCache(a, vd) for a, vd, *_ in V4_ARMS}
        self._hist_arms: dict[str, _ArmVaultCache] = {}
        self._jcache: dict[str, tuple[tuple[int, int, int], dict[str, Any]]] = {}
        self._mkt_tail = _JsonlTail()
        self._market_bars_by_sym: dict[str, deque[_MarketBar1m]] = {}
        self._market_pulses = self._market_first_ts_ns = self._market_last_ts_ns = 0
        self._market_last_btc_u_bps = 0.0
        self._market_mid_present = self._market_mid_slots = 0
        self._market_l5_bv01_present = self._market_l5_bv01_total = 0
        self._market_file_present = False
        self._leg_ev_tail, self._leg_tr_tail = _JsonlTail(), _JsonlTail()
        self._leg_pulse: dict[str, Any] | None = None
        self._leg_first_ts_ns = self._leg_pulses = 0
        self._health_ts, self._health_cache, self._last_mode = 0.0, {}, ""
        self._last_active_arms: list[str] = [a for a, *_ in V4_ARMS]
        self._last_active_tiers: list[str] = list(V4_DEFAULT_TIERS)

    def _reset_market(self) -> None:
        self._market_bars_by_sym.clear()
        self._market_pulses = self._market_first_ts_ns = self._market_last_ts_ns = 0
        self._market_last_btc_u_bps = 0.0
        self._market_mid_present = self._market_mid_slots = 0
        self._market_l5_bv01_present = self._market_l5_bv01_total = 0
        self._market_file_present = False

    def _ingest_market(self, row: dict[str, Any]) -> None:
        self._market_file_present = True
        self._market_pulses += 1
        ts_ns = _i(row.get("ts_ns"))
        if ts_ns > 0:
            if self._market_first_ts_ns == 0 or ts_ns < self._market_first_ts_ns:
                self._market_first_ts_ns = ts_ns
            if ts_ns > self._market_last_ts_ns:
                self._market_last_ts_ns = ts_ns
        self._market_last_btc_u_bps = _f(row.get("btc_u_bps"))
        ts_ms = ts_ns // 1_000_000
        sym_cnt = mid_present = l5_present = 0
        for s_row in row.get("symbols") or ():
            if not isinstance(s_row, dict):
                continue
            sym_cnt += 1
            if s_row.get("min_bid_l5_e8") is not None and s_row.get("min_ask_l5_e8") is not None:
                l5_present += 1
            c_raw = s_row.get("close_mid_e8") if s_row.get("close_mid_e8") is not None else s_row.get("mid_e8")
            c_e8 = _i(c_raw)
            o_e8 = _i(s_row.get("open_mid_e8")) or c_e8
            h_e8 = _i(s_row.get("high_mid_e8")) or max(o_e8, c_e8)
            l_e8 = _i(s_row.get("low_mid_e8")) or min(o_e8, c_e8)
            if c_e8 > 0 and o_e8 > 0 and h_e8 > 0 and l_e8 > 0:
                mid_present += 1
                if ts_ms > 0 and (sym_s := str(s_row.get("symbol") or "").upper()):
                    sym_i = sys.intern(sym_s)
                    dq = self._market_bars_by_sym.get(sym_i)
                    if dq is None:
                        dq = deque(maxlen=_MID_SYM_MAXLEN)
                        self._market_bars_by_sym[sym_i] = dq
                    dq.append(
                        _MarketBar1m(
                            ts_ms=ts_ms, open_px=o_e8 / E8_F,
                            high_px=max(o_e8, h_e8, l_e8, c_e8) / E8_F,
                            low_px=min(o_e8, h_e8, l_e8, c_e8) / E8_F,
                            close_px=c_e8 / E8_F,
                            min_l1_depth_usd=_i(s_row.get("min_l1_depth_e8")) / E8_F,
                            spread_max_1m_bps=_f(s_row.get("spread_max_1m_bps")),
                            sigma_60s_bps=_f(s_row.get("sigma_60s_bps")),
                            ticks_1m=_i(s_row.get("ticks_1m")),
                        )
                    )
        self._market_mid_present += mid_present
        self._market_mid_slots += sym_cnt
        self._market_l5_bv01_present += l5_present
        self._market_l5_bv01_total += sym_cnt

    def _all_arms(self) -> dict[str, _ArmVaultCache]:
        return {**self._arms, **self._hist_arms} if self._hist_arms else self._arms

    def _ensure_arm(self, raw_arm: Any) -> str:
        return ensure_arm_cache(raw_arm, self._arms, self._hist_arms, _ArmVaultCache)

    def _detect_mode(self) -> str:
        vd = self.vault_dir
        if vd is not None and ((vd / "latest_state.json").is_file() or (vd / "summary_all.json").is_file() or any((vd / c.vdir).is_dir() for c in self._all_arms().values())):
            return "vault_v4"
        if any(p is not None and p.is_file() for p in (self.summary_path, self.events_path, self.trades_path)):
            return "legacy"
        return "vault_v4" if vd is not None else "legacy"

    def _reset_leg_events(self) -> None:
        self._leg_pulse = None
        self._leg_first_ts_ns = self._leg_pulses = 0
        for c in self._all_arms().values():
            c.tier100_series.clear()

    def _ingest_leg_event(self, row: dict[str, Any]) -> None:
        self._leg_pulse = row
        self._leg_pulses += 1
        ts_ns = _i(row.get("ts_ns"))
        if ts_ns > 0 and (self._leg_first_ts_ns == 0 or ts_ns < self._leg_first_ts_ns):
            self._leg_first_ts_ns = ts_ns
        for sn in row.get("snapshots") or ():
            if isinstance(sn, dict) and (arm := self._ensure_arm(sn.get("arm"))) and norm_tier_or_empty(sn.get("tier")) == "Tier100":
                c = self._all_arms()[arm]
                pt = tier100_compact_from_tier(ts_ns, sn)
                if c.tier100_series and pt[0] == c.tier100_series[-1][0]:
                    c.tier100_series[-1] = pt
                else:
                    c.tier100_series.append(pt)
                if len(c.tier100_series) > 600:
                    c.tier100_series = compress_compact_series(c.tier100_series, 300)

    def _reset_leg_trades(self) -> None:
        for c in self._all_arms().values():
            c._reset_trades()

    def _ingest_leg_trade(self, row: dict[str, Any]) -> None:
        if arm := self._ensure_arm(row.get("arm")):
            self._all_arms()[arm].ingest_trade(row)

    def _refresh_unlocked(self) -> tuple[str, dict[str, Any] | None, dict[str, Any] | None, dict[str, dict[str, Any]]]:
        if self.vault_dir is not None:
            discover_vault_arms(self.vault_dir, self._arms, self._hist_arms, _ArmVaultCache)
        mode = self._detect_mode()
        if self._last_mode and mode != self._last_mode:
            self._arms = {a: _ArmVaultCache(a, vd) for a, vd, *_ in V4_ARMS}
            self._hist_arms.clear()
            self._mkt_tail = _JsonlTail()
            self._reset_market()
            self._leg_pulse = None
            self._leg_first_ts_ns = self._leg_pulses = 0
            self._leg_ev_tail, self._leg_tr_tail = _JsonlTail(), _JsonlTail()
            if self.vault_dir is not None:
                discover_vault_arms(self.vault_dir, self._arms, self._hist_arms, _ArmVaultCache)
        self._last_mode = mode
        if mode == "vault_v4" and self.vault_dir is not None:
            latest = _read_json_cached(self._jcache, "latest", self.vault_dir / "latest_state.json")
            sum_all = _read_json_cached(self._jcache, "sum_all", self.vault_dir / "summary_all.json")
            for sn in (latest or {}).get("snapshots") or ():
                if isinstance(sn, dict):
                    self._ensure_arm(sn.get("arm"))
            s_in = (sum_all or {}).get("summary") or {}
            for sn in s_in.get("portfolios") or (sum_all or {}).get("portfolios") or (sum_all or {}).get("snapshots") or ():
                if isinstance(sn, dict):
                    self._ensure_arm(sn.get("arm"))
            mkt_path = self.vault_dir / "market_1m.jsonl"
            self._mkt_tail.poll(mkt_path, on_row=self._ingest_market, on_reset=self._reset_market)
            if mkt_path.is_file():
                self._market_file_present = True
            av_map = {a: av for av in (sum_all or {}).get("arm_vaults") or () if isinstance(av, dict) and (a := self._ensure_arm(av.get("arm")))}
            for arm, c in self._all_arms().items():
                c.poll(self.vault_dir)
                if arm not in av_map and (arm_s := _read_json_cached(self._jcache, f"sum:{arm}", self.vault_dir / c.vdir / "summary.json")):
                    av_map[arm] = arm_s
            return mode, latest, sum_all, av_map
        sum_leg = _read_json_cached(self._jcache, "leg_sum", self.summary_path)
        self._leg_ev_tail.poll(self.events_path, on_row=self._ingest_leg_event, on_reset=self._reset_leg_events)
        self._leg_tr_tail.poll(self.trades_path, on_row=self._ingest_leg_trade, on_reset=self._reset_leg_trades)
        return mode, self._leg_pulse, sum_leg, {}

    def resolve_arm(self, raw_arm: Any) -> str:
        """Resolve active V4.3 arm, or historical arm discovered in an open historical vault."""
        try:
            return resolve_arm_strict(raw_arm)
        except ValueError:
            with self._lock:
                self._refresh_unlocked()
                hist = dict(self._hist_arms)
            return resolve_historical_arm(raw_arm, hist)

    def vault_dir_for(self, canon_arm: str) -> str:
        """Return isolated vault subdirectory name for an active or historical arm."""
        if canon_arm in ARM_META:
            return ARM_META[canon_arm][0]
        if (c := self._hist_arms.get(canon_arm)) is not None:
            return c.vdir
        return dir_from_canon(canon_arm)

    def has_historical_symbol(self, canon_arm: str, sym: str) -> bool:
        """Return True when viewing a historical vault and sym exists in its records/market."""
        with self._lock:
            self._refresh_unlocked()
            if not self._hist_arms:
                return False
            all_arms = self._all_arms()
            if sym in universe_any(canon_arm) or sym in self._market_bars_by_sym:
                return True
            return any(sym in c.seen_symbols or sym in c.mid_history_by_sym for c in all_arms.values())

    def _get_health(self, force: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        if force or not self._health_cache or (now - self._health_ts) >= HEALTH_TTL_SECS:
            self._health_cache = _collect_server_health(self.vault_dir or (self.events_path.parent if self.events_path else Path.cwd()))
            self._health_ts = now
        return self._health_cache

    def get_audit_payload(self, force_health: bool = False) -> dict[str, Any]:
        """Return isolated NxT portfolios, differentials, V4.3 telemetry, open positions, and vault health."""
        with self._lock:
            mode, latest, sum_all, av_map = self._refresh_unlocked()
            mkt_state = {
                "file_present": self._market_file_present,
                "pulses": self._market_pulses,
                "first_ts_ns": self._market_first_ts_ns,
                "last_ts_ns": self._market_last_ts_ns,
                "last_btc_u_bps": self._market_last_btc_u_bps,
                "mid_present": self._market_mid_present,
                "mid_slots": self._market_mid_slots,
                "l5_present": self._market_l5_bv01_present,
                "l5_total": self._market_l5_bv01_total,
                "bars_by_sym": {k: list(v) for k, v in self._market_bars_by_sym.items()},
            }
            payload, active_arms, active_tiers = assemble_audit_payload(
                mode=mode, vault_dir=self.vault_dir, arms=self._all_arms(),
                latest=latest, sum_all=sum_all, av_map=av_map,
                market_state=mkt_state,
                leg_first_ts_ns=self._leg_first_ts_ns, leg_pulses=self._leg_pulses,
            )
            self._last_active_arms = list(active_arms)
            self._last_active_tiers = list(active_tiers)
        payload["health"] = self._get_health(force=force_health)
        return payload

    def snapshot(self, force_health: bool = False) -> dict[str, Any]:
        """Alias for get_audit_payload."""
        return self.get_audit_payload(force_health=force_health)

    def get_arm_trades(
        self, arm: str, tier: str, limit: int = 100, offset: int = 0,
        symbol: str = "", reason: str = "", *,
        exit_reason: str = "", side: str = "", pnl: str = "", stub: str = "",
        sort_by: str = "ts", sort_dir: str = "desc",
    ) -> dict[str, Any]:
        """Query 100% of closed trades isolated to one (arm, tier) with UI-01 filters and sorting."""
        canon_arm, canon_tier = self.resolve_arm(arm), resolve_tier_strict(tier)
        with self._lock:
            mode, _, _, _ = self._refresh_unlocked()
            c = self._all_arms()[canon_arm]
            use_disk = c.trades_total > len(c.trades)
            tier_tr = [] if use_disk else [t for t in c.trades if t.tier == canon_tier]
            markouts = dict(c.markouts_by_tid)
            if mode == "vault_v4" and self.vault_dir is not None:
                disk_path: Path | None = self.vault_dir / c.vdir / "trades.jsonl"
                legacy_arm = False
            else:
                disk_path = self.trades_path
                legacy_arm = True
        return query_arm_trades(
            canon_arm, canon_tier, tier_tr, markouts,
            use_disk_stream=use_disk, disk_path=disk_path, legacy_filter_arm=legacy_arm,
            limit=limit, offset=offset, symbol=symbol, reason=reason,
            exit_reason=exit_reason, side=side, pnl=pnl, stub=stub,
            sort_by=sort_by, sort_dir=sort_dir,
        )

    def get_arm_events(self, arm: str, tier: str, limit: int = 100, event_type: str = "") -> dict[str, Any]:
        """Query Cycle-Flush, Option A+, Feeder, and Pruning events isolated to one (arm, tier)."""
        canon_arm, canon_tier = self.resolve_arm(arm), resolve_tier_strict(tier)
        if event_type.strip() and is_forbidden_all(event_type):
            raise ValueError(f"forbidden event_type filter: {event_type!r}")
        et_f = event_type.strip()
        lim = min(max(1, _i(limit, 100)), 1000)
        with self._lock:
            self._refresh_unlocked()
            c = self._all_arms()[canon_arm]
            counts = {et: cnt for (t, et), cnt in c.event_counts.items() if t == canon_tier or (et == "feeder_status" and not t)}
            if et_f in (
                "queue_abort", "post_close_update", "markout_update",
                "slot_veto_signal", "flight_blackbox_60s", "shield_veto_signal", "post_tp_first_hit_60s",
            ):
                return {
                    "arm": canon_arm, "tier": canon_tier, "total_matched": counts.get(et_f, 0),
                    "counts_by_type": counts, "available_types": sorted(counts), "items": [],
                }
            if et_f == "feeder_status":
                matched = sorted(c.feeder_events, key=lambda e: e.ts_ns, reverse=True)
                total_matched = counts.get("feeder_status", len(matched))
            else:
                matched = sorted(
                    (e for e in c.events if e.tier == canon_tier and e.event_type != "feeder_status" and (not et_f or e.event_type == et_f)),
                    key=lambda e: e.ts_ns, reverse=True,
                )
                total_matched = len(matched)
            items = [e.to_dict() for e in matched[:lim]]
        return {
            "arm": canon_arm, "tier": canon_tier, "total_matched": total_matched,
            "counts_by_type": counts, "available_types": sorted(counts), "items": items,
        }

    def get_arm_fifo_curve(self, arm: str) -> dict[str, Any]:
        """Return active-tier FIFO fill-ratio curve for a single arm using incremental accumulators."""
        canon_arm = self.resolve_arm(arm)
        with self._lock:
            mode, latest, sum_all, av_map = self._refresh_unlocked()
            c = self._all_arms()[canon_arm]
            av = av_map.get(canon_arm) if mode == "vault_v4" else None
            snap_src = (sum_all.get("summary") or {}).get("portfolios") or sum_all.get("portfolios") or [] if sum_all else ((latest or {}).get("snapshots") or [])
            snap_tiers = {t for r in snap_src if isinstance(r, dict) and (t := norm_tier_or_empty(r.get("tier")))}
            fallback_tiers = list(self._last_active_tiers)
            fifo_snap = {
                t: (acc.trades, acc.sum_fill, acc.stubs, acc.fulls, acc.tp_n, acc.sum_tp_bps, acc.net_usd, list(acc.sample))
                for t, acc in c.fifo_by_tier.items()
            }
        curve = {norm_tier_or_empty(r.get("tier")): r for r in (av or {}).get("fill_ratio_curve") or () if isinstance(r, dict)}
        tier_set = (snap_tiers or set(fallback_tiers)) | set(curve) | set(fifo_snap)
        rows = []
        for tier, lbl, usd in [x for x in V4_TIERS if x[0] in tier_set]:
            b, acc_t = curve.get(tier), fifo_snap.get(tier)
            n = _i(b["trades"]) if b else (acc_t[0] if acc_t else 0)
            frs = acc_t[7] if acc_t else []
            stubs = _i(b["stub_fills_lt_15pct"]) if b else (acc_t[2] if acc_t else 0)
            fulls = _i(b["full_fills_ge_99pct"]) if b else (acc_t[3] if acc_t else 0)
            mean_fr = _f(b["mean_fill_ratio"]) if b else ((acc_t[1] / acc_t[0]) if (acc_t and acc_t[0] > 0) else 0.0)
            tp_avg = round(acc_t[5] / acc_t[4], 2) if (acc_t and acc_t[4] > 0) else 0.0
            net_u = round(acc_t[6], 4) if acc_t else 0.0
            rows.append({
                "tier": tier, "tier_label": lbl, "w0_usd": usd, "trades_closed": n,
                "mean_fill_ratio": round(mean_fr, 4),
                "p10_fill_ratio": round(_f(b["p10_fill_ratio"]) if b else _quantile(frs, 0.10), 4),
                "p50_fill_ratio": round(_f(b["p50_fill_ratio"]) if b else _quantile(frs, 0.50), 4),
                "p90_fill_ratio": round(_f(b["p90_fill_ratio"]) if b else _quantile(frs, 0.90), 4),
                "stub_fills_lt_15pct": stubs, "full_fills_ge_99pct": fulls,
                "stub_pct_lt15": round((stubs / n) * 100.0, 2) if n > 0 else 0.0,
                "avg_bps_tp": tp_avg, "net_usd": net_u,
            })
        return {"arm": canon_arm, "tiers": rows}

    def get_klines_context(self, arm: str, tier: str, symbol: str) -> dict[str, Any]:
        """Return live position, trade markers, mid_bars (market_1m), mid_points, and price_points."""
        canon_arm, canon_tier = self.resolve_arm(arm), resolve_tier_strict(tier)
        sym = str(symbol or "").strip().upper()
        if not sym or is_forbidden_all(sym):
            raise ValueError(f"invalid symbol: {symbol!r}")
        payload = self.get_audit_payload()
        open_pos = next((p for p in payload["open_positions"] if p["arm"] == canon_arm and p["tier"] == canon_tier and p["symbol"] == sym), None)
        with self._lock:
            c = self._all_arms()[canon_arm]
            trades = sorted([t for t in c.trades if t.tier == canon_tier and t.symbol == sym], key=lambda t: t.ts_ns)[-200:]
            evs = [e for e in c.events if e.tier == canon_tier and e.symbol == sym]
            mkt_bars = list(self._market_bars_by_sym.get(sym) or ())
            if mkt_bars:
                mid_bars = [(b.ts_ms, b.open_px, b.high_px, b.low_px, b.close_px, float(b.ticks_1m)) for b in mkt_bars]
                mid_pts = [(b.ts_ms, b.close_px) for b in mkt_bars]
            else:
                mid_bars, mid_pts = [], list(c.mid_history_by_sym.get(sym) or ())
        markers, pts = [], []
        for t in trades:
            t0_ms = (t.first_fill_ts_ns // 1_000_000) if t.first_fill_ts_ns > 0 else (t.ts_ns // 1_000_000)
            t1_ms = t.ts_ns // 1_000_000
            markers.append({
                "trade_id": t.trade_id, "side": t.side, "entry_ts_ms": t0_ms, "exit_ts_ms": t1_ms,
                "entry_px": t.entry_px, "exit_px": t.exit_px, "net_usd": t.net_usd,
                "net_bps": t.net_bps, "exit_reason": t.exit_reason, "fill_ratio": t.fill_ratio,
            })
            if t0_ms > 0 and t.entry_px > 0:
                pts.append((t0_ms, t.entry_px))
            if t1_ms > 0 and t.exit_px > 0:
                pts.append((t1_ms, t.exit_px))
        for ev in evs:
            if ev.ts_ns > 0 and ev.mark_price_e8 and ev.mark_price_e8 > 0:
                pts.append((ev.ts_ns // 1_000_000, ev.mark_price_e8 / E8_F))
        if open_pos is not None and open_pos["mark_px"] > 0:
            pts.append((int(time.time() * 1000), open_pos["mark_px"]))
        pts.sort(key=lambda x: x[0])
        return {
            "arm": canon_arm, "tier": canon_tier, "symbol": sym,
            "in_arm_universe": sym in universe_any(canon_arm),
            "open_position": open_pos, "trade_markers": markers,
            "mid_bars": mid_bars, "mid_points": mid_pts, "price_points": pts,
        }

    def build_audit_text(self) -> str:
        """Build complete V4.3 CycleV2 & Fortress V3 (and historical V4.1/V4.2.1) forensic plain-text audit report."""
        return build_audit_text(self.get_audit_payload(force_health=True))


__all__ = [
    "HEALTH_TTL_SECS", "MIB", "TARGET_HOURS", "VaultObservatoryStore",
    "_ArmVaultCache", "_EventRec", "_FifoAccum", "_JsonlTail",
    "_MarketBar1m", "_RegimePoint", "_TradeRec", "_V4_SVCS",
    "_build_open_position", "_build_portfolio_row", "_collect_server_health",
    "_f", "_i", "_opt_f", "_opt_i", "_quantile", "_read_json_cached", "build_audit_text",
]
