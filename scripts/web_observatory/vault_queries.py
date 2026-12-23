"""Query projection helpers (FIFO fill-ratio curve & klines context) for VaultObservatoryStore."""
from __future__ import annotations

import time
from typing import Any

from . import E8_F, V4_TIERS, norm_tier_or_empty
from .vault_history import universe_any
from .vault_io import _f, _i, _quantile
from .vault_records import _EventRec, _MarketBar1m, _TradeRec


def build_arm_fifo_curve(
    canon_arm: str,
    av: dict[str, Any] | None,
    snap_tiers: set[str],
    fallback_tiers: list[str],
    fifo_snap: dict[str, tuple[int, float, int, int, int, float, float, list[float]]],
) -> dict[str, Any]:
    """Build active-tier FIFO fill-ratio curve for a single arm from incremental accumulators."""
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


def build_klines_context(
    canon_arm: str,
    canon_tier: str,
    sym: str,
    open_pos: dict[str, Any] | None,
    trades: list[_TradeRec],
    evs: list[_EventRec],
    mkt_bars: list[_MarketBar1m],
    mid_hist: list[tuple[int, float]],
) -> dict[str, Any]:
    """Assemble live position, trade markers, mid_bars (market_1m), mid_points, and price_points."""
    if mkt_bars:
        mid_bars = [(b.ts_ms, b.open_px, b.high_px, b.low_px, b.close_px, float(b.ticks_1m)) for b in mkt_bars]
        mid_pts = [(b.ts_ms, b.close_px) for b in mkt_bars]
    else:
        mid_bars, mid_pts = [], mid_hist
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
