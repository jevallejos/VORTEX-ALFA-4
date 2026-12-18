"""Module A: Exact E8 liquidation census, n_eff clustering, Pareto, and EOF risk."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

E8 = 100_000_000
MID_PULSE_SPLIT = 4320


def _utc_str(ts_ms: int) -> str:
    return datetime.fromtimestamp(ts_ms // 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def _quantile(sorted_vals: list[float], q: float) -> float | None:
    n = len(sorted_vals)
    if n == 0:
        return None
    idx = q * (n - 1)
    lo = int(idx)
    hi = min(lo + 1, n - 1)
    frac = idx - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _median(vals: list[float]) -> float | None:
    return _quantile(sorted(vals), 0.5)


def cluster_neff_events(liq_trades: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Cluster IsolatedLiquidation trades into independent n_eff crash events."""
    n = len(liq_trades)
    if n == 0:
        return []
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    by_ss: dict[tuple[str, str], list[int]] = defaultdict(list)
    for idx, t in enumerate(liq_trades):
        by_ss[(t["symbol"], t["side"])].append(idx)

    for idxs in by_ss.values():
        k = len(idxs)
        for p in range(k):
            ia = idxs[p]
            a_ent, a_cls = int(liq_trades[ia]["entry_ts_ms"]), int(liq_trades[ia]["close_ts_ms"])
            for q in range(p + 1, k):
                ib = idxs[q]
                b_ent, b_cls = int(liq_trades[ib]["entry_ts_ms"]), int(liq_trades[ib]["close_ts_ms"])
                if abs(a_cls - b_cls) <= 1_800_000 or (a_ent <= b_cls and b_ent <= a_cls):
                    ra, rb = find(ia), find(ib)
                    if ra != rb:
                        parent[rb] = ra

    groups: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for idx, t in enumerate(liq_trades):
        groups[find(idx)].append(t)
    clusters = [
        sorted(cl, key=lambda t: (t["close_ts_ms"], t["entry_ts_ms"], t["arm"], t["tier"], t["trade_id"]))
        for cl in groups.values()
    ]
    clusters.sort(key=lambda cl: (max(int(t["close_ts_ms"]) for t in cl), min(int(t["entry_ts_ms"]) for t in cl), cl[0]["symbol"], cl[0]["side"]))
    return clusters


def _cohort_stats(trades: list[dict[str, Any]]) -> dict[str, Any]:
    net_e8 = sum(int(t["net_e8"]) for t in trades)
    eden = [t for t in trades if t["symbol"] == "EDENUSDT"]
    ex_eden = [t for t in trades if t["symbol"] != "EDENUSDT"]
    c_le = sum(1 for t in trades if int(t["close_pulse"]) <= MID_PULSE_SPLIT)
    return {
        "count": len(trades), "count_le_4320": c_le, "count_gt_4320": len(trades) - c_le,
        "net_e8": net_e8, "loss_e8": -net_e8,
        "margin_lost_e8": sum(int(t["margin_lost_e8"]) for t in trades),
        "fees_e8": sum(int(t["fees_e8"]) for t in trades),
        "funding_e8": sum(int(t["funding_e8"]) for t in trades),
        "eden_count": len(eden), "eden_loss_e8": sum(-int(t["net_e8"]) for t in eden),
        "ex_eden_count": len(ex_eden), "ex_eden_loss_e8": sum(-int(t["net_e8"]) for t in ex_eden),
    }


def _slice_stats(sub: list[dict[str, Any]], extra: dict[str, Any] | None = None) -> dict[str, Any]:
    f3_sub = [t for t in sub if t["is_f3"]]
    net_e8 = sum(int(t["net_e8"]) for t in sub)
    row: dict[str, Any] = {
        "count": len(sub), "net_e8": net_e8, "loss_e8": -net_e8,
        "f3_count": len(f3_sub), "f3_loss_e8": sum(-int(t["net_e8"]) for t in f3_sub),
    }
    if extra:
        row.update(extra)
    return row


def _fill_stats(trades: list[dict[str, Any]]) -> dict[str, Any]:
    frs = sorted(float(t["fill_ratio"]) for t in trades)
    total = len(frs)
    ge90 = sum(1 for x in frs if x >= 0.90)
    mid = sum(1 for x in frs if 0.50 <= x < 0.90)
    lt50 = sum(1 for x in frs if x < 0.50)
    return {
        "total": total, "ge_90pct_count": ge90, "ge_90pct_pct": (100.0 * ge90 / total) if total else 0.0,
        "mid_50_90_count": mid, "lt_50pct_count": lt50, "lt_50pct_pct": (100.0 * lt50 / total) if total else 0.0,
        "p10": _quantile(frs, 0.10), "p50": _quantile(frs, 0.50), "p90": _quantile(frs, 0.90),
    }


def _ref_summary(pe: int, liq: int, oth: int, net_e8: int) -> str:
    if pe + liq + oth == 0:
        return "None"
    parts = [s for cond, s in ((pe, f"PruneEm({pe})"), (liq, f"Liq({liq})"), (oth, f"Other({oth})")) if cond]
    sign = "+" if net_e8 >= 0 else "-"
    return f"{'+'.join(parts)}:{sign}${abs(net_e8) / E8:,.0f}"


def _pareto(events: list[dict[str, Any]], loss_key: str, hit_key: str | None) -> dict[str, Any]:
    ranked = sorted((e for e in events if (e[hit_key] if hit_key else True)), key=lambda e: (-int(e[loss_key]), e["event_id"]))
    tot = sum(int(e[loss_key]) for e in ranked)
    t3, t5, t10 = (sum(int(e[loss_key]) for e in ranked[:k]) for k in (3, 5, 10))
    eden = sum(int(e[loss_key]) for e in ranked if e["symbol"] == "EDENUSDT")
    ex_eden = tot - eden
    pct = lambda v: (100.0 * v / tot) if tot else 0.0
    return {
        "n_eff_total": len(events), "n_eff_hit": len(ranked), "total_loss_e8": tot,
        "top3_loss_e8": t3, "top3_pct": pct(t3), "top5_loss_e8": t5, "top5_pct": pct(t5),
        "top10_loss_e8": t10, "top10_pct": pct(t10),
        "eden_loss_e8": eden, "eden_pct": pct(eden), "ex_eden_loss_e8": ex_eden, "ex_eden_pct": pct(ex_eden),
    }


def _open_extreme_risk(open_positions: list[dict[str, Any]]) -> dict[str, Any]:
    ext = [op for op in open_positions if float(op["dliq_pct"]) < 12.0]
    by_ss: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for op in ext:
        by_ss[(op["symbol"], op["side"])].append(op)
    rows = []
    for (sym, side), grp in by_ss.items():
        dliqs = [float(op["dliq_pct"]) for op in grp]
        rows.append({
            "symbol": sym, "side": side, "count": len(grp),
            "f3_count": sum(1 for op in grp if op["is_f3"]),
            "min_dliq_pct": min(dliqs), "max_dliq_pct": max(dliqs),
            "total_upnl_e8": sum(int(op["upnl_e8"]) for op in grp),
            "f3_upnl_e8": sum(int(op["upnl_e8"]) for op in grp if op["is_f3"]),
            "arms": sorted({op["arm"] for op in grp}),
        })
    rows.sort(key=lambda r: (r["min_dliq_pct"], r["symbol"], r["side"]))
    return {
        "total_count": len(ext), "f3_count": sum(1 for op in ext if op["is_f3"]),
        "long_count": sum(1 for op in ext if op["side"] == "Long"),
        "short_count": sum(1 for op in ext if op["side"] == "Short"),
        "total_upnl_e8": sum(int(op["upnl_e8"]) for op in ext),
        "f3_upnl_e8": sum(int(op["upnl_e8"]) for op in ext if op["is_f3"]),
        "by_symbol_side": rows,
    }


def run_mod_a(snap: dict[str, Any]) -> dict[str, Any]:
    """Compute exact liquidation census, n_eff clustering, Pareto, and EOF risk."""
    liq_trades = [t for t in snap["trades"] if t["exit_reason"] == "IsolatedLiquidation"]
    seen_keys: set[tuple[str, str, str]] = set()
    for t in liq_trades:
        k = (t["arm"], t["tier"], t["trade_id"])
        if k in seen_keys:
            raise ValueError(f"Duplicate composite trade key: {k}")
        seen_keys.add(k)

    cohorts = {
        "All-11": _cohort_stats(liq_trades),
        "dedup_ex_v2": _cohort_stats([t for t in liq_trades if t["is_dedup_ex_v2"]]),
        "F3": _cohort_stats([t for t in liq_trades if t["is_f3"]]),
        "M1FortressV3": _cohort_stats([t for t in liq_trades if t["arm"] == "M1FortressV3"]),
        "M4FortressV3": _cohort_stats([t for t in liq_trades if t["arm"] == "M4FortressV3"]),
        "CycleV1": _cohort_stats([t for t in liq_trades if t["is_v1"]]),
        "CycleV2": _cohort_stats([t for t in liq_trades if t["is_v2"]]),
        "M3": _cohort_stats([t for t in liq_trades if t["is_m3"]]),
        "Ref": _cohort_stats([t for t in liq_trades if t["is_ref"]]),
    }

    by_tier = {
        tier: _slice_stats(
            sub := [t for t in liq_trades if t["tier"] == tier],
            {
                "margin_lost_e8": sum(int(t["margin_lost_e8"]) for t in sub),
                "fees_e8": sum(int(t["fees_e8"]) for t in sub),
                "funding_e8": sum(int(t["funding_e8"]) for t in sub),
            },
        )
        for tier in snap["meta"]["tiers"]
    }

    sym_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for t in liq_trades:
        sym_groups[t["symbol"]].append(t)
    by_symbol = dict(sorted(
        ((sym, _slice_stats(sub, {"long_count": sum(1 for t in sub if t["side"] == "Long"), "short_count": sum(1 for t in sub if t["side"] == "Short")})) for sym, sub in sym_groups.items()),
        key=lambda kv: (-kv[1]["loss_e8"], kv[0]),
    ))
    by_side = {side: _slice_stats([t for t in liq_trades if t["side"] == side]) for side in ("Long", "Short")}
    fill_ratio_stats = {"All-11": _fill_stats(liq_trades), "F3": _fill_stats([t for t in liq_trades if t["is_f3"]])}

    ref_by_ss: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for t in snap["trades"]:
        if t["is_ref"]:
            ref_by_ss[(t["symbol"], t["side"])].append(t)

    f3_arms = [a for a, info in snap["meta"]["arm_families"].items() if info["is_f3"]]
    a24_intervals = snap["regime_1m"]["a24_intervals"]
    events_neff: list[dict[str, Any]] = []
    for idx, cl in enumerate(cluster_neff_events(liq_trades)):
        sym, side = cl[0]["symbol"], cl[0]["side"]
        first_ent_ms = min(int(t["entry_ts_ms"]) for t in cl)
        liq_ms = max(int(t["close_ts_ms"]) for t in cl)
        first_ent_p, liq_p = min(int(t["entry_pulse"]) for t in cl), max(int(t["close_pulse"]) for t in cl)
        f3_hit = any(t["is_f3"] for t in cl)
        avoided_a24 = (not f3_hit) and any(a <= liq_p and b >= first_ent_p for fa in f3_arms for a, b in a24_intervals.get((fa, sym), ()))
        f3_net = sum(int(t["net_e8"]) for t in cl if t["is_f3"])
        cyc_net = sum(int(t["net_e8"]) for t in cl if t["is_cycle_or_fortress"])
        all_net = sum(int(t["net_e8"]) for t in cl)
        ref_m = [rt for rt in ref_by_ss[(sym, side)] if int(rt["entry_ts_ms"]) <= liq_ms + 1_800_000 and int(rt["close_ts_ms"]) >= first_ent_ms - 300_000]
        pe = sum(1 for rt in ref_m if rt["exit_reason"] == "PruneEmergency")
        rl = sum(1 for rt in ref_m if rt["exit_reason"] == "IsolatedLiquidation")
        oth = len(ref_m) - pe - rl
        ref_net = sum(int(rt["net_e8"]) for rt in ref_m)
        events_neff.append({
            "event_id": f"NEFF_{idx + 1:02d}", "symbol": sym, "side": side,
            "first_entry_ts_ms": first_ent_ms, "liq_ts_ms": liq_ms,
            "first_entry_utc": _utc_str(first_ent_ms), "liq_utc": _utc_str(liq_ms),
            "first_entry_pulse": first_ent_p, "liq_pulse": liq_p,
            "hold_h_median": _median([float(t["hold_h"]) for t in cl]),
            "arms_hit": sorted({t["arm"] for t in cl}),
            "f3_hit": f3_hit, "v1_hit": any(t["is_v1"] for t in cl), "v2_hit": any(t["is_v2"] for t in cl),
            "f3_avoided_via_a24": avoided_a24,
            "n_portfolios_hit": len({t["portfolio_id"] for t in cl}), "n_trades_hit": len(cl),
            "trade_keys": [f"{t['arm']}|{t['tier']}|{t['trade_id']}" for t in cl],
            "f3_net_e8": f3_net, "f3_loss_e8": -f3_net, "f3_loss_usd": (-f3_net) / E8,
            "all_cycle_net_e8": cyc_net, "all_cycle_loss_e8": -cyc_net, "all_cycle_loss_usd": (-cyc_net) / E8,
            "all11_net_e8": all_net, "all11_loss_e8": -all_net, "all11_loss_usd": (-all_net) / E8,
            "margin_lost_e8": sum(int(t["margin_lost_e8"]) for t in cl),
            "fees_e8": sum(int(t["fees_e8"]) for t in cl), "funding_e8": sum(int(t["funding_e8"]) for t in cl),
            "ref_counterpart": {"prune_emergency_count": pe, "ref_liq_count": rl, "other_closed_count": oth, "ref_net_e8": ref_net, "ref_loss_usd": (-ref_net) / E8, "summary": _ref_summary(pe, rl, oth, ref_net)},
            "entry_sig60_bps": _median([float(t["entry_sig60_bps"]) for t in cl if t["entry_sig60_bps"] is not None]),
            "a24_med4h_at_entry": _median([float(t["a24_med4h_at_entry"]) for t in cl if t["a24_med4h_at_entry"] is not None]),
            "class_tag": "", "archetype": "",
        })

    all11_ev_net = sum(int(e["all11_net_e8"]) for e in events_neff)
    f3_ev_net = sum(int(e["f3_net_e8"]) for e in events_neff)
    all_eq = all11_ev_net == cohorts["All-11"]["net_e8"] and f3_ev_net == cohorts["F3"]["net_e8"] and sum(e["n_trades_hit"] for e in events_neff) == cohorts["All-11"]["count"]
    if not all_eq:
        raise AssertionError("Conservation check failed between events_neff and cohorts")
    return {
        "cohorts": cohorts, "by_tier": by_tier, "by_symbol": by_symbol, "by_side": by_side,
        "fill_ratio_stats": fill_ratio_stats, "events_neff": events_neff,
        "conservation": {"all11_events_net_e8": all11_ev_net, "all11_cohort_net_e8": cohorts["All-11"]["net_e8"], "f3_events_net_e8": f3_ev_net, "f3_cohort_net_e8": cohorts["F3"]["net_e8"], "all_equal": all_eq},
        "pareto": {"F3": _pareto(events_neff, "f3_loss_e8", "f3_hit"), "All-11": _pareto(events_neff, "all11_loss_e8", None)},
        "open_extreme_risk": _open_extreme_risk(snap["open_positions"]),
    }


def attach_class_tags_to_neff(mod_a: dict[str, Any], mod_b: dict[str, Any]) -> None:
    """Populate class_tag (and optional archetype) on events_neff from Module B output."""
    classes = mod_b.get("event_classifications", {})
    for ev in mod_a.get("events_neff", []):
        entry = classes.get(ev["event_id"], "")
        if isinstance(entry, dict):
            ev["class_tag"] = str(entry.get("class_tag", ""))
            if "archetype" in entry:
                ev["archetype"] = str(entry["archetype"])
        else:
            ev["class_tag"] = str(entry)
