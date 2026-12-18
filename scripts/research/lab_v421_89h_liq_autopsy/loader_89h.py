"""Forensic loader and schema prober for vault_v4_168h (89h audit)."""

from __future__ import annotations

import argparse, json, os, sys
from bisect import bisect_left, insort
from collections import Counter, defaultdict
from typing import Any, Iterator

E8 = 100_000_000
EXPECTED_PORTFOLIOS = 44
VOL_CAP_SIG60_BPS = 120.0
ENUM_KEYS = frozenset({
    "action", "arm", "cycle_state", "event_type", "exit_reason", "layer",
    "phase_after", "prune_rule", "reason", "rule", "run_id", "side",
    "status", "tier", "treasury_phase", "trigger", "variant", "veto_kind",
})
MKT_KEYS = (("open_e8", "open_mid_e8", int), ("high_e8", "high_mid_e8", int), ("low_e8", "low_mid_e8", int), ("close_e8", "close_mid_e8", int), ("mid_e8", "mid_e8", int), ("mark_e8", "close_mark_e8", int), ("sig60_bps", "sigma_60s_bps", float), ("max_abs_basis_1m_bps", "max_abs_basis_1m_bps", float), ("funding_rate_e8", "funding_rate_e8", int), ("hawkes_rho", "max_hawkes_rho_1m", float), ("spread_max_1m_bps", "spread_max_1m_bps", float))
MAE_MS = ((200, "sec_to_mae_200_bp"), (500, "sec_to_mae_500_bp"), (945, "sec_to_mae_945_bp"), (1500, "sec_to_mae_1500_bp"))


def _arm_info(arm: str) -> dict[str, Any]:
    is_f3, is_v1, is_v2, is_m3, is_ref = "FortressV3" in arm, "CycleV1" in arm, "CycleV2" in arm, arm.startswith("M3"), arm.endswith("Ref")
    fam = "M3" if is_m3 else "F3" if is_f3 else "CycleV1" if is_v1 else "CycleV2" if is_v2 else "Ref" if is_ref else "Other"
    return {"family": fam, "is_f3": is_f3, "is_v1": is_v1, "is_v2": is_v2, "is_m3": is_m3, "is_ref": is_ref, "is_dedup_ex_v2": not is_v2, "is_cycle_or_fortress": is_v1 or is_v2 or is_f3}


def _iter_jsonl(path: str, err: list[int]) -> Iterator[dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as fh:
        for raw in fh:
            if s := raw.strip():
                try:
                    yield json.loads(s)
                except json.JSONDecodeError:
                    err[0] += 1


def _pulse_of_ms(ts_ms: int, m_ts_ms: list[int], min_p: int, max_p: int) -> int:
    idx = bisect_left(m_ts_ms, ts_ms)
    return max_p if idx >= len(m_ts_ms) else max(min_p, min(max_p, idx + min_p))


def _rolling_med240(vals: list[float]) -> list[float]:
    win, q, out = [], [], []
    for v in vals:
        q.append(v)
        insort(win, v)
        if len(q) > 240:
            del win[bisect_left(win, q.pop(0))]
        n = len(win)
        m = n >> 1
        out.append(win[m] if (n & 1) else 0.5 * (win[m - 1] + win[m]))
    return out


def _collect_schema(obj: Any, path: str, types: dict[str, set[str]], enums: dict[str, Counter[str]]) -> None:
    types[path].add("null" if obj is None else type(obj).__name__)
    leaf = path.rsplit(".", 1)[-1].removesuffix("[]")
    if isinstance(obj, dict):
        for k in sorted(obj):
            _collect_schema(obj[k], f"{path}.{k}", types, enums)
    elif isinstance(obj, list):
        for item in obj[:60]:
            _collect_schema(item, f"{path}[]", types, enums)
    elif isinstance(obj, str) and leaf in ENUM_KEYS and len(obj) <= 64 and len(enums[path]) < 50:
        enums[path][obj] += 1


def probe_vault_schema(vault_dir: str) -> None:
    """Print structural-only metadata for vault_dir without raw records."""
    entries = sorted(os.listdir(vault_dir))
    top_dirs = [e for e in entries if os.path.isdir(os.path.join(vault_dir, e))]
    print(f"[VAULT] top_files={[e for e in entries if os.path.isfile(os.path.join(vault_dir, e))]} top_dirs({len(top_dirs)})={top_dirs}")
    with open(os.path.join(vault_dir, "latest_state.json"), "r", encoding="utf-8") as fh:
        st = json.load(fh)
    jt, je = defaultdict(set), defaultdict(Counter)
    _collect_schema(st, "$", jt, je)
    print(f"[JSON] latest_state.json keys={len(jt)} snapshots={len(st.get('snapshots', []))} open={len(st.get('open_positions', []))}")
    print("  schema:", {p: "|".join(sorted(jt[p])) for p in sorted(jt)})
    dir_files: dict[str, list[str]] = defaultdict(list)
    for d in top_dirs:
        for sub in sorted(os.listdir(os.path.join(vault_dir, d))):
            if sub.endswith(".jsonl") and os.path.isfile(sp := os.path.join(vault_dir, d, sub)):
                dir_files[sub].append(sp)
    for label, paths in [("market_1m.jsonl", [os.path.join(vault_dir, "market_1m.jsonl")])] + [(f"*/{k}", v) for k, v in sorted(dir_files.items())]:
        kinds, enums, err, lines = defaultdict(lambda: defaultdict(set)), defaultdict(Counter), [0], 0
        for fp in paths:
            for rec in _iter_jsonl(fp, err):
                lines += 1
                _collect_schema(rec, "$", kinds[str(rec.get("event_type", "record"))], enums)
        print(f"[JSONL] {label} files={len(paths)} lines={lines + err[0]} corrupt={err[0]}")
        for k in sorted(kinds):
            print(f"  <kind={k}> fields={len(kinds[k])} keys={sorted(kinds[k].keys())}")
        for p in sorted(enums):
            print(f"  enum {p}: {dict(sorted(enums[p].items()))}")


def _load_market_1m(path: str, err: list[int]) -> tuple[dict[str, dict[str, Any]], dict[str, list[float]], int, int, int]:
    pulses, ts_ms_list, sym_cols = [], [], defaultdict(lambda: defaultdict(list))
    gaps, prev_p = 0, None
    for rec in _iter_jsonl(path, err):
        p = int(rec["pulse_seq"])
        if prev_p is not None and p != prev_p + 1:
            gaps += abs(p - prev_p - 1)
        prev_p = p
        pulses.append(p)
        ts_ms_list.append(int(rec["ts_ns"]) // 1_000_000)
        for item in rec["symbols"]:
            c = sym_cols[item["symbol"]]
            for dst, src, fn in MKT_KEYS:
                c[dst].append(fn(item[src]))
            for dst, src in (("min_bid_l1_usd", "min_bid_l1_e8"), ("min_ask_l1_usd", "min_ask_l1_e8"), ("buy_vol_usd", "buy_vol_1m_e8"), ("sell_vol_usd", "sell_vol_1m_e8")):
                c[dst].append(int(item[src]) / E8)
    p_to_idx = {p: i for i, p in enumerate(pulses)}
    mkt = {sym: {"pulses": pulses, "pulse_to_idx": p_to_idx, "ts_ms": ts_ms_list, **c} for sym, c in sorted(sym_cols.items())}
    return mkt, {sym: _rolling_med240(c["sig60_bps"]) for sym, c in mkt.items()}, pulses[0], pulses[-1], gaps


def _build_a24_state(arm_meta: dict[str, dict[str, Any]], storm_p: dict[tuple[str, str], set[int]], vol_p: dict[tuple[str, str], set[int]], trade_p: dict[tuple[str, str], set[int]], max_p: int) -> tuple[dict[tuple[str, str], list[tuple[int, int]]], dict[tuple[str, str], list[int]]]:
    intervals, releases = {}, {}
    for (arm, sym), sp_set in sorted(storm_p.items()):
        if not arm_meta[arm]["is_f3"] or not sp_set:
            continue
        tp, vp, segs = trade_p.get((arm, sym), set()), vol_p.get((arm, sym), set()), []
        for p in sorted(sp_set):
            if segs and (p - segs[-1][1] <= 5 or (not any(segs[-1][1] < x < p for x in tp) and any(segs[-1][1] <= x <= p for x in vp))):
                segs[-1][1] = p
            else:
                segs.append([p, p])
        if segs[-1][1] >= max_p - 1 and max_p not in tp:
            segs[-1][1] = max_p
        intervals[(arm, sym)] = [(a, b) for a, b in segs]
        if rel := [b + 1 for _, b in segs if b < max_p]:
            releases[(arm, sym)] = rel
    return intervals, releases


def _link_flight(raw_bb: list[dict[str, Any]], trades: list[dict[str, Any]], open_positions: list[dict[str, Any]], arm_meta: dict[str, dict[str, Any]], m_ts_ms: list[int], min_p: int, max_p: int) -> tuple[list[dict[str, Any]], list[str], int]:
    t_idx, o_idx = defaultdict(list), defaultdict(list)
    for tr in trades:
        t_idx[(tr["arm"], tr["tier"], tr["symbol"], tr["side"])].append(tr)
    for op in open_positions:
        o_idx[(op["arm"], op["tier"], op["symbol"], op["side"])].append(op)
    flight, bb_fields, dropped = [], set(), 0
    for ev in raw_bb:
        arm, tier, sym, side = ev["arm"], ev["tier"], ev["symbol"], ev["side"]
        af, trig_ms, epx = arm_meta[arm], int(ev["ts_ns"]) // 1_000_000, int(ev["entry_px_e8"])
        matches = [x for x in t_idx[(arm, tier, sym, side)] if x["entry_price_e8"] == epx and x["entry_ts_ms"] - 10_000 <= trig_ms <= x["close_ts_ms"] + 10_000]
        if not matches:
            matches = [x for x in o_idx[(arm, tier, sym, side)] if x["entry_price_e8"] == epx and x["entry_ts_ms"] - 10_000 <= trig_ms]
        tid = matches[0]["trade_id"] if len(matches) == 1 else f"unmatched:{arm}:{tier}:{sym}:{trig_ms}"
        samples = []
        for sp in ev.get("samples", []):
            raw_keys = sorted(sp.keys())
            bb_fields.update(raw_keys)
            if (s_ms := int(sp["sec_epoch"]) * 1000) > trig_ms:
                dropped += 1
                continue
            mid_e8, mark_e8 = int(sp["mid_e8"]), int(sp["mark_e8"])
            buy_u, sell_u = int(sp["buy_vol_1s_e8"]) / E8, int(sp["sell_vol_1s_e8"]) / E8
            tot_u = buy_u + sell_u
            samples.append({"ts_ms": s_ms, "mid_e8": mid_e8, "mark_e8": mark_e8, "basis_bps": ((mark_e8 - mid_e8) / mid_e8 * 10_000.0) if mid_e8 > 0 else 0.0, "buy_vol_usd": buy_u, "sell_vol_usd": sell_u, "ofi": ((buy_u - sell_u) / tot_u) if tot_u > 0 else 0.0, "bid_l1_usd": int(sp["bid_l1_e8"]) / E8, "ask_l1_usd": int(sp["ask_l1_e8"]) / E8, "sigma_bps": float(sp["sigma_60s_bps"]), "spread_bps": float(sp["spread_bps"]), "hawkes_rho": float(sp["hawkes_rho"]), "raw_fields_present": raw_keys})
        flight.append({"event_type": ev["trigger"], "arm": arm, "arm_family": af["family"], "is_f3": af["is_f3"], "tier": tier, "portfolio_id": f"{arm}:{tier}", "trade_id": tid, "symbol": sym, "side": side, "trigger_ts_ms": trig_ms, "trigger_pulse": _pulse_of_ms(trig_ms, m_ts_ms, min_p, max_p), "samples": samples})
    flight.sort(key=lambda x: (x["trigger_ts_ms"], x["arm"], x["tier"], x["symbol"], x["trade_id"]))
    return flight, sorted(bb_fields), dropped


def load_vault(vault_dir: str) -> dict[str, Any]:
    """Load and reconcile all vault_v4_168h streams into normalized snapshot."""
    if not os.path.isdir(vault_dir):
        raise FileNotFoundError(f"Vault directory not found: {vault_dir}")
    with open(os.path.join(vault_dir, "latest_state.json"), "r", encoding="utf-8") as fh:
        st = json.load(fh)
    run_id, err = str(st["run_id"]), [0]
    market_1m, med4h_by_sym, min_p, max_p, p_gaps = _load_market_1m(os.path.join(vault_dir, "market_1m.jsonl"), err)
    symbols = sorted(market_1m.keys())
    m_ts_ms = market_1m[symbols[0]]["ts_ms"]
    t0_ns = int(run_id.split("_")[-1]) if run_id.startswith("v4_run_") else (m_ts_ms[0] - 60_000) * 1_000_000
    min_ts_ms, max_ts_ms = min(t0_ns // 1_000_000, m_ts_ms[0]), max(m_ts_ms[-1], int(st["ts_ns"]) // 1_000_000)
    snaps = st.get("snapshots", [])
    arms = sorted({s["arm"] for s in snaps})
    tiers = sorted({s["tier"] for s in snaps}, key=lambda t: int(t.removeprefix("Tier")))
    arm_meta = {a: _arm_info(a) for a in arms}
    max_drift_p = max([abs(int(st.get("global_max_abs_drift_e8", 0)))] + [abs(int(s["max_abs_drift_e8"])) for s in snaps])
    max_drift_t, last_reg, snap_open, liqs_by_key, storm_med4h = 0, {}, {}, {}, {}
    fund_ev_sum, t_cnt, t_liq_cnt = Counter(), Counter(), Counter()
    storm_p, vol_p, trade_p = defaultdict(set), defaultdict(set), defaultdict(set)
    raw_bb, trades = [], []
    aux: dict[str, list[dict[str, Any]]] = {k: [] for k in ("shield_vetoes", "vol_cap", "a24_blocks", "prune_actions", "breakeven_decay", "drawdown_ladder", "cycle_flushes", "vault_sweeps", "liquidations")}

    for d in sorted(x for x in os.listdir(vault_dir) if os.path.isdir(os.path.join(vault_dir, x))):
        ddir = os.path.join(vault_dir, d)
        prev_rp, last_r, last_o = min_p - 1, None, None
        for r in _iter_jsonl(os.path.join(ddir, "regime_1m.jsonl"), err):
            last_r, rp = r, int(r["pulse_seq"])
            if rp != prev_rp + 1:
                p_gaps += abs(rp - prev_rp - 1)
            prev_rp = rp
            for tr in r["tiers"]:
                max_drift_p = max(max_drift_p, abs(int(tr["max_abs_drift_e8"])), abs(int(tr["equity_mtm_e8"]) - (int(tr["wallet_e8"]) + int(tr["upnl_e8"]) + int(tr["vault_locked_e8"]))))
        if prev_rp != max_p:
            p_gaps += abs(max_p - prev_rp)
        for tr in (last_r["tiers"] if last_r else ()):
            last_reg[(last_r["arm"], tr["tier"])] = tr
        for o in _iter_jsonl(os.path.join(ddir, "open_snap_15m.jsonl"), err):
            last_o = o
        for p in (last_o.get("positions", []) if last_o else ()):
            snap_open[(str(last_o["arm"]), p["tier"], p["symbol"], p["side"], int(p["entry_px_e8"]), int(p["qty_e8"]))] = int(p["trade_id"])
        for ev in _iter_jsonl(os.path.join(ddir, "events.jsonl"), err):
            et, ts_ms = ev["event_type"], int(ev["ts_ns"]) // 1_000_000
            pulse = _pulse_of_ms(ts_ms, m_ts_ms, min_p, max_p)
            if et == "funding_settlement":
                fund_ev_sum[(ev["arm"], ev["tier"])] += int(ev["funding_cost_e8"])
            elif et == "liquidation":
                liqs_by_key[(ev["arm"], ev["tier"], str(ev["trade_id"]))] = ev
                aux["liquidations"].append({"arm": ev["arm"], "tier": ev["tier"], "trade_id": str(ev["trade_id"]), "symbol": ev["symbol"], "side": ev["side"], "ts_ms": ts_ms, "pulse": pulse, "entry_px_e8": int(ev["entry_px_e8"]), "mark_px_e8": int(ev["mark_px_e8"]), "qty_e8": int(ev["qty_e8"]), "margin_lost_e8": int(ev["margin_lost_e8"]), "net_e8": int(ev["net_e8"])})
            elif et == "flight_blackbox_60s":
                raw_bb.append(ev)
            elif et == "shield_veto_signal":
                layer = ev["layer"]
                sv = {"arm": ev["arm"], "tier": ev["tier"], "symbol": ev["symbol"], "side": ev["side"], "layer": layer, "ts_ms": ts_ms, "pulse": pulse, "med_2h_bps": float(ev["med_2h_bps"]), "med_4h_bps": float(ev["med_4h_bps"]), "sigma_60s_bps": float(ev["sigma_60s_bps"]), "spread_bps": float(ev["spread_bps"]), "min_bid_l1_usd": int(ev["min_bid_l1_e8"]) / E8, "min_ask_l1_usd": int(ev["min_ask_l1_e8"]) / E8}
                aux["shield_vetoes"].append(sv)
                if layer == "storm_shield":
                    storm_p[(ev["arm"], ev["symbol"])].add(pulse)
                    storm_med4h[(ev["arm"], ev["symbol"], pulse)] = sv["med_4h_bps"]
                    aux["a24_blocks"].append(sv)
                elif layer == "vol_cap":
                    vol_p[(ev["arm"], ev["symbol"])].add(pulse)
                    aux["vol_cap"].append(sv)
            elif et == "prune_action":
                pa = {"arm": ev["arm"], "tier": ev["tier"], "symbol": ev["symbol"], "side": ev["side"], "action": ev["action"], "rule": ev["rule"], "ts_ms": ts_ms, "pulse": pulse, "age_secs": float(ev["age_secs"]), "cost_e8": int(ev["cost_e8"]), "dist_liq_pct": float(ev["dist_liq_pct"]), "fill_ratio": float(ev["fill_ratio"]), "mae_bps": float(ev["mae_bps"])}
                aux["prune_actions"].append(pa)
                if ev["rule"] == "BreakevenDecay":
                    aux["breakeven_decay"].append(pa)
            elif et in ("cycle_flush", "vault_sweep"):
                aux["cycle_flushes" if et == "cycle_flush" else "vault_sweeps"].append({**ev, "ts_ms": ts_ms, "pulse": pulse})
        for t in _iter_jsonl(os.path.join(ddir, "trades.jsonl"), err):
            arm, tier, sym, tid = t["arm"], t["tier"], t["symbol"], str(t["trade_id"])
            af, epx, qty, fn = arm_meta[arm], int(t["entry_px_e8"]), int(t["qty_e8"]), int(t["filled_notional_e8"])
            gross, fin, fout, fund, net = int(t["gross_e8"]), int(t["fee_in_e8"]), int(t["fee_out_e8"]), int(t["funding_e8"]), int(t["net_e8"])
            max_drift_t = max(max_drift_t, abs(int(t["drift_e8"])), abs(net - (gross - fin - fout - fund)), abs(fn - ((qty * epx) // E8)))
            entry_ms, close_ms = int(t["first_fill_ts_ns"]) // 1_000_000, int(t["close_ts_ns"]) // 1_000_000
            entry_p, close_p = _pulse_of_ms(entry_ms, m_ts_ms, min_p, max_p), _pulse_of_ms(close_ms, m_ts_ms, min_p, max_p)
            trade_p[(arm, sym)].add(entry_p)
            hold_s, liq_ev = int(t["hold_ns"]) / 1_000_000_000.0, liqs_by_key.get((arm, tier, tid))
            t_cnt[(arm, tier)] += 1
            if t["exit_reason"] == "IsolatedLiquidation":
                t_liq_cnt[(arm, tier)] += 1
            trades.append({
                "trade_id": tid, "arm": arm, "arm_family": af["family"], "is_f3": af["is_f3"], "is_v1": af["is_v1"], "is_v2": af["is_v2"], "is_m3": af["is_m3"], "is_ref": af["is_ref"], "is_dedup_ex_v2": af["is_dedup_ex_v2"], "is_cycle_or_fortress": af["is_cycle_or_fortress"],
                "tier": tier, "portfolio_id": f"{arm}:{tier}", "symbol": sym, "side": t["side"], "entry_pulse": entry_p, "close_pulse": close_p, "entry_ts_ms": entry_ms, "close_ts_ms": close_ms, "hold_s": hold_s, "hold_h": hold_s / 3600.0, "exit_reason": t["exit_reason"],
                "entry_price_e8": epx, "close_price_e8": int(t["exit_px_e8"]), "liq_price_e8": None, "net_e8": net, "gross_e8": gross, "margin_e8": fn // 5, "margin_lost_e8": int(liq_ev["margin_lost_e8"]) if liq_ev else 0, "fees_e8": fin + fout, "funding_e8": fund,
                "fill_ratio": float(t["fill_ratio"]), "entry_sig60_bps": float(t["sigma_60s_bps"]), "a24_med4h_at_entry": med4h_by_sym[sym][entry_p - min_p] if sym in med4h_by_sym else None,
                "mae_bps": float(t["mae_bps"]), "mfe_bps": float(t["mfe_bps"]), "drawdown_milestones_ms": {bps: entry_ms + int(t[k]) * 1000 for bps, k in MAE_MS if t.get(k) is not None},
                "breakeven_decay_triggered": t.get("prune_rule") == "BreakevenDecay", "min_dist_liq_pct": float(t["min_dist_liq_pct"]), "filled_notional_e8": fn, "prune_rule": t["prune_rule"],
            })
    trades.sort(key=lambda x: (x["close_ts_ms"], x["entry_ts_ms"], x["arm"], x["tier"], x["trade_id"]))
    open_positions, open_upnl, open_slots = [], Counter(), Counter()
    for p in st.get("open_positions", []):
        arm, tier, sym, side = p["arm"], p["tier"], p["symbol"], p["side"]
        af, epx, mpx, lpx, qty, upnl = arm_meta[arm], int(p["entry_px_e8"]), int(p["mark_px_e8"]), int(p["liq_px_e8"]), int(p["qty_e8"]), int(p["upnl_e8"])
        entry_ms = int(p["entry_ts_ns"]) // 1_000_000
        open_upnl[(arm, tier)] += upnl
        open_slots[(arm, tier)] += 1
        sid = snap_open.get((arm, tier, sym, side, epx, qty))
        open_positions.append({
            "trade_id": str(sid) if sid is not None else f"open:{arm}:{tier}:{sym}:{entry_ms}", "arm": arm, "arm_family": af["family"], "is_f3": af["is_f3"], "is_dedup_ex_v2": af["is_dedup_ex_v2"], "is_cycle_or_fortress": af["is_cycle_or_fortress"],
            "tier": tier, "portfolio_id": f"{arm}:{tier}", "symbol": sym, "side": side, "entry_pulse": _pulse_of_ms(entry_ms, m_ts_ms, min_p, max_p), "entry_ts_ms": entry_ms, "hold_h": float(p["hold_secs"]) / 3600.0,
            "entry_price_e8": epx, "upnl_e8": upnl, "margin_e8": ((qty * epx) // E8) // 5, "dliq_pct": max(0.0, ((mpx - lpx) / epx * 100.0) if side == "Long" else ((lpx - mpx) / epx * 100.0)), "mae_bps": None, "drawdown_milestones_ms": {},
        })
    for s in snaps:
        k = (s["arm"], s["tier"])
        lr = last_reg.get(k, {})
        max_drift_p = max(max_drift_p, abs(int(s["equity_mtm_e8"]) - int(lr.get("equity_mtm_e8", s["equity_mtm_e8"]))), abs(int(s["unrealized_pnl_e8"]) - open_upnl[k]), abs(int(s["funding_e8"]) - fund_ev_sum[k]))
        if int(s["trades_closed"]) != t_cnt[k] or int(s["liquidations_count"]) != t_liq_cnt[k] or int(s["active_slots"]) != open_slots[k]:
            max_drift_p = max(max_drift_p, 1)
    flight_events, bb_fields, dropped = _link_flight(raw_bb, trades, open_positions, arm_meta, m_ts_ms, min_p, max_p)
    a24_intervals, a24_releases = _build_a24_state(arm_meta, storm_p, vol_p, trade_p, max_p)
    tiers_ok = all({s["tier"] for s in snaps if s["arm"] == a} == set(tiers) for a in arms) and len(tiers) == 4
    m1_m3_m4 = all(any(a.startswith(p) for a in arms) for p in ("M1", "M3", "M4"))
    max_drift = max(max_drift_p, max_drift_t)
    all_ok = len(snaps) == EXPECTED_PORTFOLIOS and tiers_ok and m1_m3_m4 and max_drift == 0 and p_gaps == 0 and err[0] == 0 and dropped == 0
    return {"meta": {"run_id": run_id, "min_pulse": min_p, "max_pulse": max_p, "mid_pulse": (min_p + max_p) // 2, "min_ts_ms": min_ts_ms, "max_ts_ms": max_ts_ms, "duration_h": (max_ts_ms - min_ts_ms) / 3_600_000.0, "arms": arms, "arm_families": arm_meta, "tiers": tiers, "symbols": symbols, "flight_sample_fields": bb_fields}, "integrity": {"portfolios_present": len(snaps), "portfolios_expected": EXPECTED_PORTFOLIOS, "tiers_per_arm_ok": tiers_ok, "m1_m3_m4_present": m1_m3_m4, "max_abs_drift_e8": max_drift, "max_abs_drift_e8_portfolios": max_drift_p, "max_abs_drift_e8_trades": max_drift_t, "pulse_gaps": p_gaps, "corrupt_jsonl_lines": err[0], "future_samples_dropped_total": dropped, "all_checks_pass": all_ok}, "trades": trades, "open_positions": open_positions, "market_1m": market_1m, "regime_1m": {"a24_intervals": a24_intervals, "a24_release_pulses": a24_releases, "vol_cap_pulses": dict(vol_p), "storm_med4h_exact": storm_med4h, "med4h_by_sym": med4h_by_sym, "min_pulse": min_p, "max_pulse": max_p}, "flight_events": flight_events, "aux_events": aux}


def get_regime_at(snap: dict[str, Any], arm: str, symbol: str, pulse: int) -> dict[str, Any]:
    """Return vol_cap_active, a24_blocked, a24_med4h_bps, sig60_bps at (arm, symbol, pulse)."""
    reg, af, m = snap["regime_1m"], snap["meta"]["arm_families"][arm], snap["market_1m"].get(symbol)
    sig60, med4h = None, reg["storm_med4h_exact"].get((arm, symbol, pulse))
    if m and pulse in m["pulse_to_idx"]:
        idx = m["pulse_to_idx"][pulse]
        sig60 = m["sig60_bps"][idx]
        if med4h is None and symbol in reg["med4h_by_sym"]:
            med4h = reg["med4h_by_sym"][symbol][idx]
    vc_active = (not af["is_m3"] and not af["is_ref"]) and (pulse in reg["vol_cap_pulses"].get((arm, symbol), set()) or (sig60 is not None and sig60 >= VOL_CAP_SIG60_BPS))
    a24_blocked = af["is_f3"] and any(a <= pulse <= b for a, b in reg["a24_intervals"].get((arm, symbol), []))
    return {"vol_cap_active": vc_active, "a24_blocked": a24_blocked, "a24_med4h_bps": med4h, "sig60_bps": sig60}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="89h vault loader and verifier")
    parser.add_argument("--probe-schema", metavar="VAULT_DIR")
    parser.add_argument("--verify", metavar="VAULT_DIR")
    args = parser.parse_args(argv)
    if args.probe_schema:
        probe_vault_schema(args.probe_schema)
        return 0
    if not args.verify:
        parser.print_help()
        return 1
    snap = load_vault(args.verify)
    meta, integ = snap["meta"], snap["integrity"]
    unmatched = sum(1 for fe in snap["flight_events"] if fe["trade_id"].startswith("unmatched:"))
    exits, bb_trig = Counter(t["exit_reason"] for t in snap["trades"]), Counter(fe["event_type"] for fe in snap["flight_events"])
    be_cnt, ms_cnt = sum(1 for t in snap["trades"] if t["breakeven_decay_triggered"]), sum(1 for t in snap["trades"] if t["drawdown_milestones_ms"])
    print("[META]", json.dumps({k: v for k, v in meta.items() if k != "arm_families"}, sort_keys=True))
    print("[ARM_FAMILIES]", json.dumps(meta["arm_families"], sort_keys=True))
    print("[INTEGRITY]", json.dumps(integ, sort_keys=True))
    print("[COUNTS]", f"trades={len(snap['trades'])} open={len(snap['open_positions'])} flight={len(snap['flight_events'])} unmatched_flight={unmatched} be_decay_trades={be_cnt} milestone_trades={ms_cnt}")
    print("[ENUMS]", f"exits={dict(sorted(exits.items()))} flight_triggers={dict(sorted(bb_trig.items()))} a24_releases={dict(snap['regime_1m']['a24_release_pulses'])} aux={ {k: len(v) for k, v in snap['aux_events'].items()} }")
    return 0 if (integ["all_checks_pass"] and unmatched == 0) else 2


if __name__ == "__main__":
    sys.exit(main())
