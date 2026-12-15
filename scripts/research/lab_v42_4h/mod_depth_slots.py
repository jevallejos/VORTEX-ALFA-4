"""L1 depth saturation and slot_veto_signal counterfactual diagnostics (K=0)."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

from .loader import (
    ARMS_ORDER, ARM_UNIVERSE, M_CUM_LIVE, TIERS_ORDER, TIER_CAPITAL_E8,
    UNIVERSES, MarketBar, MarketIndex, arm_file_path, e8_to_usd,
    iter_arm_jsonl, merge_stats, quantile_sorted,
)

HORIZONS_MIN: tuple[int, ...] = (5, 15, 30, 60)
_NS_PER_MIN: int = 60_000_000_000
_MFE_TARGET_BPS: float = 14.0
_MAE_STOP_BPS: float = -100.0
_UNIVERSE_ORDER: tuple[str, ...] = ("STANDARD_12", "HIVOL_12", "UNIVERSE_18")


def compute_slot_veto_counterfactual(
    side: str, entry_mid_e8: int, future_bars: list[Any]
) -> dict[str, Any]:
    """Compute bounded 1m OHLC counterfactual MFE/MAE/return in bps for a vetoed signal."""
    if side not in ("Long", "Short"):
        raise ValueError(f"Invalid side {side!r}; expected 'Long' or 'Short'")
    if isinstance(entry_mid_e8, bool):
        raise ValueError("entry_mid_e8 cannot be bool")
    entry = int(entry_mid_e8)
    if entry != entry_mid_e8 or entry <= 0:
        raise ValueError(f"entry_mid_e8 must be positive integer, got {entry_mid_e8!r}")
    if not future_bars:
        return {
            "n_bars": 0, "mfe_bps": None, "mae_bps": None, "close_ret_bps": None,
            "missed_mfe_ge14": False, "dodged_mae_le_neg100": False, "both_triggered": False,
        }

    max_high = max(int(b.high_mid_e8) for b in future_bars)
    min_low = min(int(b.low_mid_e8) for b in future_bars)
    last_close = int(future_bars[-1].close_mid_e8)
    scale = 10_000.0 / entry
    if side == "Long":
        mfe_bps, mae_bps, close_ret_bps = (max_high - entry) * scale, (min_low - entry) * scale, (last_close - entry) * scale
    else:
        mfe_bps, mae_bps, close_ret_bps = (entry - min_low) * scale, (entry - max_high) * scale, (entry - last_close) * scale
    missed, dodged = mfe_bps >= _MFE_TARGET_BPS, mae_bps <= _MAE_STOP_BPS
    return {
        "n_bars": len(future_bars), "mfe_bps": mfe_bps, "mae_bps": mae_bps,
        "close_ret_bps": close_ret_bps, "missed_mfe_ge14": missed,
        "dodged_mae_le_neg100": dodged, "both_triggered": missed and dodged,
    }


def _dist_summary(values: list[float]) -> dict[str, Any]:
    ordered = sorted(values)
    return {
        "count": len(ordered), "min": float(ordered[0]) if ordered else None,
        "p10": quantile_sorted(ordered, 0.10), "p25": quantile_sorted(ordered, 0.25),
        "p50": quantile_sorted(ordered, 0.50), "p90": quantile_sorted(ordered, 0.90),
    }


def _bars_distributions(bars: list[MarketBar]) -> dict[str, Any]:
    return {
        "min_l1_depth_usd": _dist_summary([e8_to_usd(b.min_l1_depth_e8) for b in bars]),
        "spread_bps": _dist_summary([float(b.spread_bps) for b in bars]),
        "ticks_1m": _dist_summary([float(b.ticks_1m) for b in bars]),
    }


def _build_l1_distributions(market: MarketIndex) -> dict[str, Any]:
    return {
        "evidence_tag": "[EMPIRICAL_REAL_4H]",
        "by_symbol": {s: _bars_distributions(market.by_symbol[s]) for s in sorted(market.by_symbol)},
        "by_universe": {
            u: _bars_distributions([b for s in UNIVERSES[u] for b in market.by_symbol.get(s, ())])
            for u in _UNIVERSE_ORDER
        },
    }


def _median_int_e8(vals: list[int]) -> int:
    if not vals:
        return 0
    ordered = sorted(vals)
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) % 2 == 1 else (ordered[mid - 1] + ordered[mid]) // 2


def _l1_e8_and_quantiles(bars: Iterable[MarketBar]) -> tuple[list[int], float | None, float | None]:
    l1_e8 = sorted(b.min_l1_depth_e8 for b in bars)
    l1_usd = [e8_to_usd(x) for x in l1_e8]
    return l1_e8, quantile_sorted(l1_usd, 0.10), quantile_sorted(l1_usd, 0.50)


def _saturation_metrics(
    clip_e8: int, tier_cap_e8: int, l1_e8_sorted: list[int],
    p10_l1_usd: float | None, p50_l1_usd: float | None,
) -> dict[str, Any]:
    clip_usd = e8_to_usd(clip_e8)
    ratio = clip_e8 / tier_cap_e8 if tier_cap_e8 > 0 else 0.0
    n = len(l1_e8_sorted)
    # Exact E8 int comparisons: clip > 0.25 * l1 iff 4 * clip > l1.
    gt_100 = (100.0 * sum(1 for x in l1_e8_sorted if clip_e8 > x) / n) if n else None
    gt_25 = (100.0 * sum(1 for x in l1_e8_sorted if clip_e8 * 4 > x) / n) if n else None
    return {
        "clip_usd": clip_usd, "clip_to_capital_ratio": ratio,
        "clip_to_p10_l1_ratio": (clip_usd / p10_l1_usd) if p10_l1_usd else None,
        "clip_to_p50_l1_ratio": (clip_usd / p50_l1_usd) if p50_l1_usd else None,
        "pct_sym_min_gt_100pct_l1": gt_100, "pct_sym_min_gt_25pct_l1": gt_25,
        "W_cap_p10_25pct_usd": (0.25 * p10_l1_usd / ratio) if (p10_l1_usd is not None and ratio > 0) else None,
        "W_cap_p50_25pct_usd": (0.25 * p50_l1_usd / ratio) if (p50_l1_usd is not None and ratio > 0) else None,
        "W_cap_p10_100pct_usd": (p10_l1_usd / ratio) if (p10_l1_usd is not None and ratio > 0) else None,
    }


def _sort_key_l1(row: dict[str, Any], sym: str) -> tuple[float, float, str]:
    p10 = row["p10_l1_usd"]
    p50 = row["p50_l1_usd"]
    return (float("inf") if p10 is None else p10, float("inf") if p50 is None else p50, sym)


def _analyze_l1_saturation(
    snapshot_dir: Path, market: MarketIndex
) -> tuple[dict[str, Any], dict[str, int]]:
    regime_stats: dict[str, int] = {}
    clips: dict[tuple[str, str], list[int]] = defaultdict(list)
    for arm in ARMS_ORDER:
        if not arm_file_path(snapshot_dir, arm, "regime_1m.jsonl").exists():
            continue
        arm_stats: dict[str, int] = {}
        for row in iter_arm_jsonl(snapshot_dir, arm, "regime_1m.jsonl", stats=arm_stats):
            for item in row.get("tiers", ()):
                clips[(arm, str(item["tier"]))].append(int(item["effective_clip_e8"]))
        merge_stats(regime_stats, arm_stats)

    clip_summary: dict[str, dict[str, Any]] = {}
    for arm in ARMS_ORDER:
        tmap = {}
        for tier in TIERS_ORDER:
            if not (raw := clips.get((arm, tier))):
                continue
            med_e8 = _median_int_e8(raw)
            tmap[tier] = {
                "count": len(raw), "tier_capital_usd": e8_to_usd(TIER_CAPITAL_E8[tier]),
                "min_clip_usd": e8_to_usd(min(raw)), "median_clip_usd": e8_to_usd(med_e8),
                "max_clip_usd": e8_to_usd(max(raw)), "latest_clip_usd": e8_to_usd(raw[-1]),
                "median_clip_to_capital_ratio": med_e8 / TIER_CAPITAL_E8[tier],
            }
        if tmap:
            clip_summary[arm] = tmap

    by_universe_tier: dict[str, Any] = {}
    univ_clips: dict[str, dict[str, int]] = {}
    for u_name in _UNIVERSE_ORDER:
        u_arms = [a for a in ARMS_ORDER if ARM_UNIVERSE[a] == u_name]
        l1_e8, p10_usd, p50_usd = _l1_e8_and_quantiles(
            b for s in UNIVERSES[u_name] for b in market.by_symbol.get(s, ())
        )
        t_dict, univ_clips[u_name] = {}, {}
        for tier in TIERS_ORDER:
            pooled = [c for a in u_arms for c in clips.get((a, tier), ())] or [
                c for a in ARMS_ORDER for c in clips.get((a, tier), ())
            ]
            clip_e8 = _median_int_e8(pooled)
            univ_clips[u_name][tier] = clip_e8
            t_dict[tier] = _saturation_metrics(clip_e8, TIER_CAPITAL_E8[tier], l1_e8, p10_usd, p50_usd)
        by_universe_tier[u_name] = {
            "symbol_minutes": len(l1_e8), "p10_l1_usd": p10_usd, "p50_l1_usd": p50_usd, "tiers": t_dict,
        }

    std_clips = univ_clips["STANDARD_12"]
    m3_by_sym: dict[str, Any] = {}
    for sym in UNIVERSES["STANDARD_12"]:
        l1_e8, p10_usd, p50_usd = _l1_e8_and_quantiles(market.by_symbol.get(sym, ()))
        per_tier = {
            t: _saturation_metrics(std_clips[t], TIER_CAPITAL_E8[t], l1_e8, p10_usd, p50_usd)
            for t in TIERS_ORDER
        }
        t100 = per_tier["Tier100"]
        m3_by_sym[sym] = {
            "p10_l1_usd": p10_usd, "p50_l1_usd": p50_usd, "tiers": per_tier,
            **{k: t100[k] for k in ("W_cap_p10_25pct_usd", "W_cap_p50_25pct_usd", "W_cap_p10_100pct_usd")},
        }

    ranked = sorted(m3_by_sym, key=lambda s: _sort_key_l1(m3_by_sym[s], s))
    top_bottlenecks = [
        {
            "symbol": s, "p10_l1_usd": m3_by_sym[s]["p10_l1_usd"], "p50_l1_usd": m3_by_sym[s]["p50_l1_usd"],
            "tier100_pct_gt_25pct_l1": m3_by_sym[s]["tiers"]["Tier100"]["pct_sym_min_gt_25pct_l1"],
            "tier100_pct_gt_100pct_l1": m3_by_sym[s]["tiers"]["Tier100"]["pct_sym_min_gt_100pct_l1"],
            "W_cap_p10_25pct_usd": m3_by_sym[s]["W_cap_p10_25pct_usd"],
        }
        for s in ranked
    ]
    return {
        "evidence_tag": "[EMPIRICAL_REAL_4H]", "clip_sizes_by_arm_tier": clip_summary, "by_universe_tier": by_universe_tier,
        "m3_standard12_spotlight": {
            "universe": "STANDARD_12", "arms": [a for a in ARMS_ORDER if ARM_UNIVERSE[a] == "STANDARD_12"],
            "by_symbol": m3_by_sym, "top_bottleneck_symbols": top_bottlenecks,
        },
    }, regime_stats


class _CfBucket:
    """Streaming accumulator for counterfactual outcomes at a single horizon."""

    def __init__(self) -> None:
        self.total = self.evaluated = self.empty = self.right_censored = self.m14 = self.d100 = self.both = 0
        self.mfes: list[float] = []
        self.maes: list[float] = []
        self.rets: list[float] = []

    def add(self, res: dict[str, Any], horizon_min: int) -> None:
        self.total += 1
        n_bars = int(res["n_bars"])
        self.right_censored += int(n_bars < horizon_min)
        if n_bars == 0:
            self.empty += 1
            return
        self.evaluated += 1
        self.mfes.append(float(res["mfe_bps"])); self.maes.append(float(res["mae_bps"])); self.rets.append(float(res["close_ret_bps"]))
        self.m14 += int(bool(res["missed_mfe_ge14"])); self.d100 += int(bool(res["dodged_mae_le_neg100"])); self.both += int(bool(res["both_triggered"]))

    def summarize(self, horizon_min: int) -> dict[str, Any]:
        def _p(vals: list[float]) -> dict[str, float | None]:
            s = sorted(vals)
            return {k: quantile_sorted(s, q) for k, q in (("p10", 0.10), ("p50", 0.50), ("p90", 0.90))}

        ev = self.evaluated
        return {
            "horizon_minutes": horizon_min, "total_events": self.total, "evaluated_count": ev,
            "empty_window_count": self.empty, "right_censored_count": self.right_censored,
            "right_censored_rate": (self.right_censored / self.total) if self.total else None,
            "missed_mfe_ge14_count": self.m14, "missed_mfe_ge14_rate": (self.m14 / ev) if ev else None,
            "dodged_mae_le_neg100_count": self.d100, "dodged_mae_le_neg100_rate": (self.d100 / ev) if ev else None,
            "both_triggered_count": self.both, "both_triggered_rate": (self.both / ev) if ev else None,
            "mfe_bps": _p(self.mfes), "mae_bps": _p(self.maes), "close_ret_bps": _p(self.rets),
        }


def _analyze_slot_vetoes(
    snapshot_dir: Path, market: MarketIndex, latest_state: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, int]]:
    events_stats: dict[str, int] = {}
    counts: dict[str, Counter[str]] = {k: Counter() for k in ("arm", "tier", "symbol", "side", "veto_kind")}
    by_arm_tier_kind: Counter[tuple[str, str, str]] = Counter()
    kind_feats: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    h_buckets = {h: _CfBucket() for h in HORIZONS_MIN}
    by_arm_h: dict[int, dict[str, _CfBucket]] = {h: defaultdict(_CfBucket) for h in (30, 60)}
    by_side_h: dict[int, dict[str, _CfBucket]] = {h: defaultdict(_CfBucket) for h in (30, 60)}

    for vault_arm in ARMS_ORDER:
        if not arm_file_path(snapshot_dir, vault_arm, "events.jsonl").exists():
            continue
        arm_stats: dict[str, int] = {}
        for row in iter_arm_jsonl(snapshot_dir, vault_arm, "events.jsonl", stats=arm_stats):
            if row.get("event_type") != "slot_veto_signal":
                continue
            arm, tier, sym = str(row["arm"]), str(row["tier"]), str(row["symbol"])
            side, v_kind = str(row["side"]), str(row["veto_kind"])
            ts_ns, mid_e8 = int(row["ts_ns"]), int(row["mid_e8"])
            for key, val in (("arm", arm), ("tier", tier), ("symbol", sym), ("side", side), ("veto_kind", v_kind)):
                counts[key][val] += 1
            by_arm_tier_kind[(arm, tier, v_kind)] += 1
            kf = kind_feats[v_kind]
            for fld in ("open_slots", "open_same_side", "score_3f", "sigma_60s_bps"):
                kf[fld].append(float(row[fld]))
            for h in HORIZONS_MIN:
                bars = market.slice_window(sym, ts_ns + 1, ts_ns + h * _NS_PER_MIN)
                res = compute_slot_veto_counterfactual(side, mid_e8, bars)
                h_buckets[h].add(res, h)
                if h in (30, 60):
                    by_arm_h[h][arm].add(res, h)
                    by_side_h[h][side].add(res, h)
        merge_stats(events_stats, arm_stats)

    feat_summary = {
        vk: {
            "count": counts["veto_kind"][vk],
            "open_slots_min": int(min(fd["open_slots"])), "open_slots_max": int(max(fd["open_slots"])),
            "open_same_side_min": int(min(fd["open_same_side"])), "open_same_side_max": int(max(fd["open_same_side"])),
            "score_3f_p50": quantile_sorted(sorted(fd["score_3f"]), 0.50),
            "sigma_60s_bps_p50": quantile_sorted(sorted(fd["sigma_60s_bps"]), 0.50),
        }
        for vk, fd in sorted(kind_feats.items())
    }
    comp_rows, tot_ls_slot_cap = [], 0
    for snap in latest_state.get("snapshots", ()):
        arm, tier = str(snap.get("arm", "")), str(snap.get("tier", ""))
        ls_sc = int(snap.get("veto_breakdown", {}).get("slot_cap", 0))
        tot_ls_slot_cap += ls_sc
        n_sc, n_side = by_arm_tier_kind.get((arm, tier, "slot_cap"), 0), by_arm_tier_kind.get((arm, tier, "side_cap"), 0)
        n_logged = n_sc + n_side
        comp_rows.append({
            "arm": arm, "tier": tier, "latest_state_slot_cap": ls_sc, "logged_slot_veto_signal": n_logged,
            "logged_slot_cap": n_sc, "logged_side_cap": n_side, "logged_to_latest_state_ratio": (n_logged / ls_sc) if ls_sc else None,
        })
    tot_events = sum(counts["veto_kind"].values())
    return {
        "evidence_tag": "[BOUNDED_OHLC_1M_PROXY]", "total_events": tot_events,
        "counts_by_arm": {a: counts["arm"][a] for a in ARMS_ORDER if counts["arm"][a]},
        "counts_by_tier": {t: counts["tier"][t] for t in TIERS_ORDER if counts["tier"][t]},
        "counts_by_symbol": dict(counts["symbol"].most_common()),
        "counts_by_side": dict(counts["side"]), "counts_by_veto_kind": dict(counts["veto_kind"]),
        "veto_kind_feature_summary": feat_summary,
        "latest_state_comparison": {
            "total_latest_state_slot_cap": tot_ls_slot_cap, "total_logged_slot_veto_signal": tot_events,
            "logged_to_latest_state_ratio": (tot_events / tot_ls_slot_cap) if tot_ls_slot_cap else None,
            "by_arm_tier": comp_rows,
        },
        "counterfactual_by_horizon": {f"{h}m": h_buckets[h].summarize(h) for h in HORIZONS_MIN},
        **{f"breakdown_{h}m": {
            "by_arm": {a: by_arm_h[h][a].summarize(h) for a in ARMS_ORDER if a in by_arm_h[h]},
            "by_side": {s: by_side_h[h][s].summarize(h) for s in ("Long", "Short") if s in by_side_h[h]},
        } for h in (30, 60)},
    }, events_stats


def run(snapshot_dir: str | Path, market: MarketIndex, latest_state: dict[str, Any]) -> dict[str, Any]:
    """Run L1 depth saturation and slot_veto_signal counterfactual diagnostics."""
    snap_path = Path(snapshot_dir)
    l1_dists = _build_l1_distributions(market)
    l1_sat, regime_stats = _analyze_l1_saturation(snap_path, market)
    slot_audit, events_stats = _analyze_slot_vetoes(snap_path, market, latest_state)
    return {
        "diagnostic_meta": {
            "module": "mod_depth_slots", "scar_lock_k": 0, "m_cum_live": M_CUM_LIVE,
            "snapshot_dir": str(snap_path), "duration_hours": market.duration_hours,
            "market_stats": dict(market.stats), "regime_stats": regime_stats, "events_stats": events_stats,
            "tags": {"l1_depth_and_saturation": "[EMPIRICAL_REAL_4H]", "slot_veto_counterfactual": "[BOUNDED_OHLC_1M_PROXY]"},
            "caveats": [
                "SCAR-LOCK (K=0, M_cum_live=329): pure diagnostic over ~4.28h; no tuning or live parameter changes implied.",
                "min_l1_depth_e8 captures the 1-minute minimum top-of-book L1 depth in USD*E8.",
                "OHLC 1m counterfactuals cannot observe intra-bar path ordering (MFE vs MAE precedence) or maker fill probability.",
            ],
        },
        "l1_distributions": l1_dists, "l1_saturation": l1_sat, "slot_veto_audit": slot_audit,
    }
