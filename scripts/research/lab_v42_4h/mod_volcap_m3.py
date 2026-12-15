"""Forensic diagnostic module for VolCap, Liquidations, Feeder, and M3 Tier2000."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from .loader import (
    ARMS_ORDER, E8_SCALE, TIERS_ORDER, UNIVERSES, MarketIndex,
    e8_to_usd, iter_arm_jsonl, merge_stats, ns_to_utc, quantile_sorted,
)

_RE_RECON = re.compile(
    r"^(?P<stream>\S+)\s+reconnects_bbo=(?P<bbo>\d+)\s+reconnects_trade=(?P<trade>\d+)\s+backoff=(?P<backoff>[0-9.]+)s$"
)
_RE_HEALTH = re.compile(r"reconnects=\(bybit:(?P<bybit>\d+),binance_bbo:(?P<bbo>\d+),binance_trade:(?P<trade>\d+)\)")
_M1_M4_PAIRS = (("M1Ref", "M1CycleV1"), ("M4Ref", "M4CycleV1"))
_M3_ARMS = ("M3Ref", "M3CycleV1", "M3CycleV2")


def _e8(val_e8: int) -> dict[str, int | float]:
    return {"e8": int(val_e8), "usd": e8_to_usd(int(val_e8))}


def _tkey(row: dict[str, Any]) -> tuple[str, str, int]:
    return (str(row["symbol"]), str(row["side"]), int(row["signal_ts_ns"]))


def _first_gt(bars: list[Any], ref_ts: int, thresh: float) -> float | None:
    return next(((b.ts_ns - ref_ts) / 60e9 for b in bars if b.sigma_60s_bps > thresh), None)


def _op_brief(p: dict[str, Any]) -> dict[str, Any]:
    return {"symbol": p["symbol"], "side": p["side"], "entry_utc": ns_to_utc(int(p["entry_ts_ns"])),
            "qty_e8": int(p["qty_e8"]), "upnl": _e8(int(p["upnl_e8"]))}


def _analyze_market_sigma(market: MarketIndex) -> dict[str, Any]:
    """Summarize market_1m symbol-minutes with sigma_60s_bps > 120 / > 72 bps."""
    sym_rows, gt120, gt72, tot = [], 0, 0, 0
    for sym, bars in sorted(market.by_symbol.items()):
        tot += len(bars)
        b72, b120 = [b for b in bars if b.sigma_60s_bps > 72.0], [b for b in bars if b.sigma_60s_bps > 120.0]
        gt72, gt120 = gt72 + len(b72), gt120 + len(b120)
        if b72 or b120:
            pk = max(bars, key=lambda b: b.sigma_60s_bps)
            sym_rows.append({
                "symbol": sym, "count_gt120": len(b120), "count_gt72": len(b72),
                "max_sigma_60s_bps": pk.sigma_60s_bps, "peak_pulse": pk.pulse_seq, "peak_utc": ns_to_utc(pk.ts_ns),
                "first_gt120_pulse": b120[0].pulse_seq if b120 else None, "first_gt120_utc": ns_to_utc(b120[0].ts_ns) if b120 else None,
                "first_gt72_pulse": b72[0].pulse_seq if b72 else None, "first_gt72_utc": ns_to_utc(b72[0].ts_ns) if b72 else None,
                "universes": [u for u, s in UNIVERSES.items() if sym in s],
            })
    sym_rows.sort(key=lambda r: (-r["max_sigma_60s_bps"], r["symbol"]))
    by_sym = {r["symbol"]: r for r in sym_rows}
    univ_split = {}
    for uname, syms in UNIVERSES.items():
        s120 = [s for s in syms if s in by_sym and by_sym[s]["count_gt120"] > 0]
        s72 = [s for s in syms if s in by_sym and by_sym[s]["count_gt72"] > 0]
        univ_split[uname] = {
            "symbol_minutes_gt120": sum(by_sym[s]["count_gt120"] for s in s120), "distinct_symbols_gt120": len(s120), "symbols_gt120": s120,
            "symbol_minutes_gt72": sum(by_sym[s]["count_gt72"] for s in s72), "distinct_symbols_gt72": len(s72), "symbols_gt72": s72,
        }
    return {"total_pulses": len(market.pulses), "total_symbol_minutes": tot, "gt120_symbol_minutes": gt120,
            "gt72_symbol_minutes": gt72, "distinct_symbols_gt120": sum(1 for r in sym_rows if r["count_gt120"] > 0),
            "distinct_symbols_gt72": len(sym_rows), "symbols_exceeding_72": sym_rows, "universe_split": univ_split}


def _audit_volcap_counters(snap_map: dict[tuple[str, str], dict[str, Any]], regime_final: dict[tuple[str, str], int],
                           milestone_5318: dict[str, Any] | None) -> dict[str, Any]:
    """Cross-check latest_state veto_breakdown.vol_cap against final regime_1m."""
    per_arm = {arm: {t: int(snap_map[(arm, t)]["veto_breakdown"]["vol_cap"]) for t in TIERS_ORDER} for arm in ARMS_ORDER}
    mismatches = [{"arm": a, "tier": t, "snap": per_arm[a][t], "regime": regime_final[(a, t)]}
                  for a in ARMS_ORDER for t in TIERS_ORDER if per_arm[a][t] != regime_final[(a, t)]]
    return {"latest_state_vol_cap_sum": sum(v for d in per_arm.values() for v in d.values()),
            "regime_final_vol_cap_sum": sum(regime_final.values()), "matches_all_44": not mismatches, "mismatches": mismatches,
            "nonzero_arm_tiers_count": sum(1 for d in per_arm.values() for v in d.values() if v > 0),
            "per_arm_tier_vol_cap": per_arm, "milestone_5318": milestone_5318}


def _attribute_pair_tier(ref_s: dict[str, Any], v1_s: dict[str, Any],
                         ref_tr: list[dict[str, Any]], v1_tr: list[dict[str, Any]]) -> dict[str, Any]:
    """Decompose exact E8 deltas between Ref and CycleV1 for a single tier."""
    rmap, vmap = {_tkey(t): t for t in ref_tr}, {_tkey(t): t for t in v1_tr}
    if len(rmap) != len(ref_tr) or len(vmap) != len(v1_tr):
        raise ValueError("Duplicate (symbol, side, signal_ts_ns) in tier trades")
    labels = {"liq_emg": "isolated_liq_vs_prune_emergency", "liq_only": "isolated_liq_standalone",
              "emg_other": "prune_emergency_other_or_antistub", "volcap": "volcap_vetoed_gt120_foregone",
              "ref_other": "other_ref_only", "v1_other": "other_v1_only", "common": "other_common_trade_diffs"}
    sums, cnts, vc_trades = {k: 0 for k in labels}, {k: 0 for k in labels}, []
    for k, r in rmap.items():
        rn = int(r["net_e8"])
        if k not in vmap:
            if float(r["sigma_60s_bps"]) > 120.0:
                sums["volcap"], cnts["volcap"] = sums["volcap"] - rn, cnts["volcap"] + 1
                vc_trades.append({"symbol": r["symbol"], "side": r["side"], "signal_utc": ns_to_utc(r["signal_ts_ns"]),
                                  "sigma_60s_bps": float(r["sigma_60s_bps"]), "ref_net_e8": rn, "ref_net_usd": e8_to_usd(rn)})
            else:
                b = "emg_other" if r["exit_reason"] == "PruneEmergency" else "ref_other"
                sums[b], cnts[b] = sums[b] - rn, cnts[b] + 1
        else:
            v, diff = vmap[k], int(vmap[k]["net_e8"]) - rn
            if v["exit_reason"] == "IsolatedLiquidation" and r["exit_reason"] == "PruneEmergency":
                b = "liq_emg"
            elif r["exit_reason"] == "PruneEmergency" or v["exit_reason"] != r["exit_reason"]:
                b = "emg_other"
            elif diff != 0:
                b = "common"
            else:
                continue
            sums[b], cnts[b] = sums[b] + diff, cnts[b] + 1
    for k, v in vmap.items():
        if k not in rmap:
            b = "liq_only" if v["exit_reason"] == "IsolatedLiquidation" else "v1_other"
            sums[b], cnts[b] = sums[b] + int(v["net_e8"]), cnts[b] + 1
    d_eq, d_wal = int(v1_s["equity_mtm_e8"]) - int(ref_s["equity_mtm_e8"]), int(v1_s["wallet_e8"]) - int(ref_s["wallet_e8"])
    d_rnet, d_upnl = int(v1_s["realized_net_e8"]) - int(ref_s["realized_net_e8"]), int(v1_s["unrealized_pnl_e8"]) - int(ref_s["unrealized_pnl_e8"])
    closed_d = sum(int(t["net_e8"]) for t in v1_tr) - sum(int(t["net_e8"]) for t in ref_tr)
    open_adj = d_rnet - closed_d
    comps = {labels[k]: {"count": cnts[k], **_e8(sums[k])} for k in labels}
    comps["volcap_vetoed_gt120_foregone"]["trades"] = vc_trades
    return {"trades_closed_ref": int(ref_s["trades_closed"]), "trades_closed_v1": int(v1_s["trades_closed"]),
            "equity_mtm_delta": _e8(d_eq), "wallet_delta": _e8(d_wal), "realized_net_delta": _e8(d_rnet),
            "unrealized_pnl_delta": _e8(d_upnl), "closed_trades_net_delta": _e8(closed_d),
            "open_realized_adjustment": _e8(open_adj), "components": comps,
            "reconciled": sum(sums.values()) == closed_d and (closed_d + open_adj + d_upnl) == d_eq}


def _analyze_pair_attribution(snap_map: dict[tuple[str, str], dict[str, Any]],
                              trades_by_arm_tier: dict[tuple[str, str], list[dict[str, Any]]]) -> dict[str, Any]:
    """Build 4-tier E8/USD attribution for M1Ref vs M1CycleV1 and M4Ref vs M4CycleV1."""
    out: dict[str, Any] = {}
    dkeys = ("equity_mtm_delta", "wallet_delta", "realized_net_delta", "unrealized_pnl_delta", "closed_trades_net_delta", "open_realized_adjustment")
    for ref_arm, v1_arm in _M1_M4_PAIRS:
        tiers_out, tot_comp, tots = {}, {}, {k: 0 for k in dkeys}
        for tier in TIERS_ORDER:
            res = _attribute_pair_tier(snap_map[(ref_arm, tier)], snap_map[(v1_arm, tier)], trades_by_arm_tier[(ref_arm, tier)], trades_by_arm_tier[(v1_arm, tier)])
            tiers_out[tier] = res
            for k in tots:
                tots[k] += res[k]["e8"]
            for ck, cv in res["components"].items():
                tot_comp[ck] = tot_comp.get(ck, 0) + int(cv["e8"])
        out[f"{ref_arm}_vs_{v1_arm}"] = {
            "tiers": tiers_out,
            "total_4_tiers": {**{k: _e8(v) for k, v in tots.items()}, "components": {k: _e8(v) for k, v in tot_comp.items()},
                              "reconciled": (tots["closed_trades_net_delta"] + tots["open_realized_adjustment"] + tots["unrealized_pnl_delta"]) == tots["equity_mtm_delta"]},
        }
    return out


def _analyze_liquidations(market: MarketIndex, liq_trades: list[dict[str, Any]]) -> dict[str, Any]:
    """Measure entry sigma and elapsed minutes to >72/>120 bps on all liquidations."""
    records, cohorts = [], {}
    for t in liq_trades:
        sym, sig_ts, fill_ts, close_ts = str(t["symbol"]), int(t["signal_ts_ns"]), int(t["first_fill_ts_ns"]), int(t["close_ts_ns"])
        entry_sig, bars = float(t["sigma_60s_bps"]), market.by_symbol.get(sym, [])
        last_ts = bars[-1].ts_ns if bars else close_ts
        from_fill, from_sig = market.slice_window(sym, fill_ts, last_ts), market.slice_window(sym, sig_ts, last_ts)
        hold_bars, bar_fill = market.slice_window(sym, fill_ts, close_ts), market.bar_at_or_before(sym, fill_ts)
        m_f72, m_f120 = _first_gt(from_fill, fill_ts, 72.0), _first_gt(from_fill, fill_ts, 120.0)
        is_calm = entry_sig <= 72.0 and (m_f72 is None or m_f72 >= 15.0)
        records.append({
            "arm": t["arm"], "tier": t["tier"], "symbol": sym, "side": t["side"], "trade_id": int(t["trade_id"]),
            "signal_ts_ns": sig_ts, "signal_utc": ns_to_utc(sig_ts), "first_fill_ts_ns": fill_ts, "first_fill_utc": ns_to_utc(fill_ts),
            "close_ts_ns": close_ts, "close_utc": ns_to_utc(close_ts), "hold_mins": (close_ts - fill_ts) / 60e9,
            "entry_sigma_60s_bps": entry_sig, "market_bar_at_or_before_fill_sigma_bps": bar_fill.sigma_60s_bps if bar_fill else None,
            "mins_fill_to_gt72": m_f72, "mins_fill_to_gt120": m_f120,
            "mins_signal_to_gt72": _first_gt(from_sig, sig_ts, 72.0), "mins_signal_to_gt120": _first_gt(from_sig, sig_ts, 120.0),
            "max_hold_sigma_60s_bps": max(b.sigma_60s_bps for b in hold_bars) if hold_bars else None,
            "net": _e8(int(t["net_e8"])), "classification": "CALM_SWAN" if is_calm else "HOT_ENTRY",
            "volcap_sub120_late_spike": entry_sig <= 120.0 and m_f120 is not None and m_f120 >= 15.0,
        })
        cohorts.setdefault((sym, str(t["side"]), fill_ts, close_ts, entry_sig), []).append(f"{t['arm']}/{t['tier']}")
    return {
        "total_liquidations": len(records), "calm_swan_count": sum(1 for r in records if r["classification"] == "CALM_SWAN"),
        "hot_entry_count": sum(1 for r in records if r["classification"] == "HOT_ENTRY"),
        "volcap_sub120_late_spike_count": sum(1 for r in records if r["volcap_sub120_late_spike"]),
        "cohorts": [{"symbol": k[0], "side": k[1], "first_fill_utc": ns_to_utc(k[2]), "close_utc": ns_to_utc(k[3]),
                     "entry_sigma_60s_bps": k[4], "arm_tiers": v, "count": len(v)} for k, v in sorted(cohorts.items(), key=lambda x: x[0][2])],
        "records": records,
    }


def _analyze_feeder(snapshot_dir: str | Path, market: MarketIndex, io_stats: dict[str, int],
                    m3_prune_evs: list[dict[str, Any]]) -> dict[str, Any]:
    """Audit feeder_status RECONNECT/HEALTH across all arms and ticks_1m continuity."""
    recons, health_summary, raw_recon, tot_health = {}, {}, 0, 0
    for arm in ARMS_ORDER:
        st, hc, first_ts, last_ts, last_detail = {}, 0, None, None, ""
        for ev in iter_arm_jsonl(snapshot_dir, arm, "events.jsonl", stats=st):
            et = ev.get("event_type")
            if arm == "M3CycleV1" and et == "prune_action" and ev.get("tier") == "Tier2000":
                m3_prune_evs.append({"ts_ns": int(ev["ts_ns"]), "utc": ns_to_utc(int(ev["ts_ns"]), subsec=True),
                                     "symbol": ev.get("symbol"), "rule": ev.get("rule"), "action": ev.get("action"),
                                     "cost": _e8(int(ev["cost_e8"])), "fill_ratio": ev.get("fill_ratio")})
            if et != "feeder_status":
                continue
            status, ts_ns, detail = str(ev.get("status", "")), int(ev["ts_ns"]), str(ev.get("detail", ""))
            if status == "HEALTH":
                hc, tot_health = hc + 1, tot_health + 1
                first_ts, last_ts, last_detail = (ts_ns if first_ts is None else first_ts), ts_ns, detail
            elif status == "RECONNECT":
                raw_recon += 1
                recons.setdefault((ts_ns, status, detail), []).append(arm)
        merge_stats(io_stats, st)
        hm = _RE_HEALTH.search(last_detail)
        health_summary[arm] = {
            "health_count": hc, "first_utc": ns_to_utc(first_ts) if first_ts else None,
            "last_utc": ns_to_utc(last_ts) if last_ts else None,
            "final_reconnects": {k: int(v) for k, v in hm.groupdict().items()} if hm else None,
        }
    max_p, unique_evs = market.pulses[-1]["pulse_seq"] if market.pulses else 0, []
    for (ts_ns, status, detail), arms in sorted(recons.items()):
        nearest = min(market.pulses, key=lambda p: abs(int(p["ts_ns"]) - ts_ns))
        nps, rm = int(nearest["pulse_seq"]), _RE_RECON.match(detail)
        lo_p, hi_p = max(1, nps - 2), min(max_p, nps + 2)
        by_p, sym_ticks, zero_gaps = {p: [] for p in range(lo_p, hi_p + 1)}, {}, []
        for sym, bars in market.by_symbol.items():
            for b in bars:
                if lo_p <= b.pulse_seq <= hi_p:
                    by_p[b.pulse_seq].append(b.ticks_1m)
                    sym_ticks.setdefault(sym, {})[b.pulse_seq] = b.ticks_1m
                    if b.ticks_1m == 0:
                        zero_gaps.append({"pulse_seq": b.pulse_seq, "symbol": sym})
        min_ratio = min((sym_ticks[s][nps] / ((sym_ticks[s][nps - 2] + sym_ticks[s][nps - 1]) / 2.0)
                         for s in sym_ticks if {nps - 2, nps - 1, nps} <= sym_ticks[s].keys()), default=None)
        unique_evs.append({
            "ts_ns": ts_ns, "utc": ns_to_utc(ts_ns, subsec=True), "status": status, "detail": detail,
            "stream": rm.group("stream") if rm else None, "backoff_s": float(rm.group("backoff")) if rm else None,
            "reconnects_bbo": int(rm.group("bbo")) if rm else None, "reconnects_trade": int(rm.group("trade")) if rm else None,
            "arms_present_count": len(arms), "cross_arm_parity": len(arms) == len(ARMS_ORDER),
            "nearest_pulse_seq": nps, "nearest_pulse_utc": ns_to_utc(int(nearest["ts_ns"])),
            "offset_from_pulse_secs": (ts_ns - int(nearest["ts_ns"])) / 1e9,
            "zero_tick_gaps_count": len(zero_gaps), "zero_tick_gaps": zero_gaps, "min_symbol_tick_ratio_vs_pre2m": min_ratio,
            "window_ticks_1m": [{"pulse_seq": p, "symbol_count": len(v), "min_ticks": min(v) if v else 0,
                                 "median_ticks": quantile_sorted(sorted(v), 0.5), "max_ticks": max(v) if v else 0, "total_ticks": sum(v)}
                                for p, v in sorted(by_p.items())],
        })
    return {"total_health_events": tot_health, "reconnect_events_raw": raw_recon, "unique_reconnect_events_count": len(unique_evs),
            "all_11_arms_parity": all(e["cross_arm_parity"] for e in unique_evs), "health_summary": health_summary, "reconnect_events": unique_evs}


def _analyze_m3_tier2000(
    snap_map: dict[tuple[str, str], dict[str, Any]], open_map: dict[tuple[str, str], list[dict[str, Any]]],
    m3_trades: dict[str, list[dict[str, Any]]], m3_p251: dict[str, dict[str, Any]], prune_evs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Isolate M3 Tier2000 trade #17 divergence and exact E8 accounting bridge."""
    s_ref, s_v1, s_v2 = (snap_map[(a, "Tier2000")] for a in _M3_ARMS)
    t_ref, t_v1, t_v2 = (m3_trades[a] for a in _M3_ARMS)
    rmap = {_tkey(t): t for t in t_ref}
    v1_only = [(i, t) for i, t in enumerate(t_v1, 1) if _tkey(t) not in rmap]
    if len(v1_only) != 1:
        raise ValueError(f"Expected 1 extra trade in M3CycleV1 Tier2000, got {len(v1_only)}")
    t_idx, tr = v1_only[0]
    op_ref = {(p["symbol"], p["side"], int(p["entry_ts_ns"])): p for p in open_map[("M3Ref", "Tier2000")]}
    op_v1 = {(p["symbol"], p["side"], int(p["entry_ts_ns"])): p for p in open_map[("M3CycleV1", "Tier2000")]}
    matched_open = op_ref[(tr["symbol"], tr["side"], int(tr["first_fill_ts_ns"]))]
    ref_only_ops = [op_ref[k] for k in sorted(set(op_ref) - set(op_v1))]
    v1_only_ops = [op_v1[k] for k in sorted(set(op_v1) - set(op_ref))]

    d_eq = int(s_v1["equity_mtm_e8"]) - int(s_ref["equity_mtm_e8"])
    d_wal, d_rnet = int(s_v1["wallet_e8"]) - int(s_ref["wallet_e8"]), int(s_v1["realized_net_e8"]) - int(s_ref["realized_net_e8"])
    d_upnl = int(s_v1["unrealized_pnl_e8"]) - int(s_ref["unrealized_pnl_e8"])
    tr_net, tr_fin = int(tr["net_e8"]), int(tr["fee_in_e8"])
    tr_inc_wal = int(tr["gross_e8"]) - int(tr["fee_out_e8"]) + int(tr["funding_e8"])
    ref_xlm = [p for p in ref_only_ops if p["symbol"] == "XLMUSDT"][0]
    ref_xlm_fee = (int(ref_xlm["entry_px_e8"]) * int(ref_xlm["qty_e8"]) // E8_SCALE) * 2 // 10_000
    ref_open_fees = int(s_ref["fees_e8"]) - sum(int(x["fee_in_e8"]) + int(x["fee_out_e8"]) for x in t_ref)
    v1_open_fees = int(s_v1["fees_e8"]) - sum(int(x["fee_in_e8"]) + int(x["fee_out_e8"]) for x in t_v1)
    v1_new_fees = (tr_fin + ref_xlm_fee) - (ref_open_fees - v1_open_fees)
    v1_new_net = d_rnet - tr_inc_wal - ref_xlm_fee
    p251_r, p251_v = m3_p251["M3Ref"], m3_p251["M3CycleV1"]
    v1_v2_eq = (int(s_v1["equity_mtm_e8"]) == int(s_v2["equity_mtm_e8"])
                and int(s_v1["realized_net_e8"]) == int(s_v2["realized_net_e8"])
                and int(s_v1["unrealized_pnl_e8"]) == int(s_v2["unrealized_pnl_e8"])
                and [int(x["net_e8"]) for x in t_v1] == [int(x["net_e8"]) for x in t_v2])
    return {
        "v1_v2_identical_balances_and_trades": v1_v2_eq,
        "deltas_v1_vs_ref_final_p258": {
            "trades_closed_ref": int(s_ref["trades_closed"]), "trades_closed_v1": int(s_v1["trades_closed"]),
            "equity_mtm_delta": _e8(d_eq), "wallet_delta": _e8(d_wal), "realized_net_delta": _e8(d_rnet), "unrealized_pnl_delta": _e8(d_upnl)},
        "deltas_v1_vs_ref_pulse_251": {
            "pulse_seq": 251, "utc": ns_to_utc(int(p251_r["ts_ns"])),
            "equity_mtm_delta": _e8(int(p251_v["equity_mtm_e8"]) - int(p251_r["equity_mtm_e8"])),
            "realized_net_delta": _e8(int(p251_v["wallet_e8"]) - int(p251_r["wallet_e8"])),
            "unrealized_pnl_delta": _e8(int(p251_v["upnl_e8"]) - int(p251_r["upnl_e8"]))},
        "isolated_extra_trade": {
            "chronological_index_in_v1": t_idx, "trade_id": int(tr["trade_id"]), "symbol": tr["symbol"], "side": tr["side"],
            "signal_ts_ns": int(tr["signal_ts_ns"]), "signal_utc": ns_to_utc(int(tr["signal_ts_ns"])),
            "first_fill_ts_ns": int(tr["first_fill_ts_ns"]), "first_fill_utc": ns_to_utc(int(tr["first_fill_ts_ns"])),
            "close_ts_ns": int(tr["close_ts_ns"]), "close_utc": ns_to_utc(int(tr["close_ts_ns"])),
            "exit_reason": tr["exit_reason"], "prune_rule": tr["prune_rule"], "fill_ratio": float(tr["fill_ratio"]),
            "gross": _e8(int(tr["gross_e8"])), "fee_in": _e8(tr_fin), "fee_out": _e8(int(tr["fee_out_e8"])),
            "funding": _e8(int(tr["funding_e8"])), "net": _e8(tr_net), "prune_actions": prune_evs},
        "matched_ref_open_position": {**_op_brief(matched_open), "entry_ts_ns": int(matched_open["entry_ts_ns"]),
                                      "entry_px_e8": int(matched_open["entry_px_e8"]), "mark_px_e8": int(matched_open["mark_px_e8"]),
                                      "upnl_avoided_direct": _e8(-int(matched_open["upnl_e8"]))},
        "slot_cascade_open_positions": {"ref_only": [_op_brief(p) for p in ref_only_ops], "v1_only": [_op_brief(p) for p in v1_only_ops]},
        "accounting_bridge": {
            "trade_61_incremental_wallet_hit": _e8(tr_inc_wal), "ref_xlm_entry_fee_avoided_by_v1": _e8(ref_xlm_fee),
            "v1_new_pendle_partial_tp_net": _e8(v1_new_net), "v1_new_pendle_partial_tp_gross": _e8(v1_new_net + v1_new_fees),
            "v1_new_pendle_open_fees": _e8(v1_new_fees), "reconciled_realized_net_delta": _e8(tr_inc_wal + ref_xlm_fee + v1_new_net),
            "reconciled_equity_mtm_delta": _e8(d_rnet + d_upnl),
            "reconciled_to_zero_e8": (tr_inc_wal + ref_xlm_fee + v1_new_net) == d_rnet and (d_rnet + d_upnl) == d_eq},
    }


def run(snapshot_dir: str | Path, market: MarketIndex, latest_state: dict[str, Any]) -> dict[str, Any]:
    """Run all four VolCap, Liquidation, Feeder, and M3 Tier2000 forensic audits."""
    io_stats: dict[str, int] = {}
    snap_map = {(s["arm"], s["tier"]): s for s in latest_state["snapshots"]}
    open_map: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for pos in latest_state["open_positions"]:
        open_map.setdefault((pos["arm"], pos["tier"]), []).append(pos)
    pair_arms = {a for pair in _M1_M4_PAIRS for a in pair}
    pair_trades: dict[tuple[str, str], list[dict[str, Any]]] = {(a, t): [] for a in pair_arms for t in TIERS_ORDER}
    m3_trades: dict[str, list[dict[str, Any]]] = {a: [] for a in _M3_ARMS}
    liq_trades, regime_final, milestone_5318, m3_p251, m3_prune_evs = [], {}, None, {}, []
    for arm in ARMS_ORDER:
        st, last_row = {}, None
        for row in iter_arm_jsonl(snapshot_dir, arm, "regime_1m.jsonl", stats=st):
            last_row, ps = row, int(row["pulse_seq"])
            if milestone_5318 is None and arm == "M1CycleV1" and int(row["tiers"][0]["vol_cap_vetoes"]) == 5318:
                milestone_5318 = {"pulse_seq": ps, "utc": ns_to_utc(int(row["ts_ns"])),
                                  "per_gated_arm_tier_vol_cap": 5318, "gated_arm_tiers": 24, "implied_sum_across_24": 5318 * 24}
            if ps == 251 and arm in ("M3Ref", "M3CycleV1"):
                m3_p251[arm] = {**[t for t in row["tiers"] if t["tier"] == "Tier2000"][0], "ts_ns": int(row["ts_ns"])}
        merge_stats(io_stats, st)
        if last_row is None:
            raise ValueError(f"Empty regime_1m.jsonl for {arm}")
        regime_final.update({(arm, t["tier"]): int(t["vol_cap_vetoes"]) for t in last_row["tiers"]})
        st = {}
        for row in iter_arm_jsonl(snapshot_dir, arm, "trades.jsonl", stats=st):
            if row.get("exit_reason") == "IsolatedLiquidation":
                liq_trades.append(row)
            if arm in pair_arms:
                pair_trades[(arm, row["tier"])].append(row)
            if arm in m3_trades and row.get("tier") == "Tier2000":
                m3_trades[arm].append(row)
        merge_stats(io_stats, st)
    feeder = _analyze_feeder(snapshot_dir, market, io_stats, m3_prune_evs)
    return {
        "volcap_attribution": {"market_sigma_breakdown": _analyze_market_sigma(market),
                               "volcap_counter_audit": _audit_volcap_counters(snap_map, regime_final, milestone_5318),
                               "arm_pair_attribution": _analyze_pair_attribution(snap_map, pair_trades)},
        "liquidation_timing": _analyze_liquidations(market, liq_trades), "feeder_audit": feeder,
        "m3_tier2000_isolation": _analyze_m3_tier2000(snap_map, open_map, m3_trades, m3_p251, m3_prune_evs),
        "io_stats": io_stats}
