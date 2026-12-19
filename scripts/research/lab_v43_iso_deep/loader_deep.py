"""Track B (V4.3) streaming E8 vault loader, schema inspector, and 96->98h delta."""
from __future__ import annotations
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
import json, math, os, statistics
from typing import Any, Iterator

from . import ALL_11_ARMS, BPS_DENOM, COHORT_CYCLE_V1, COHORT_CYCLE_V2, COHORT_F3, COHORT_M3, COHORT_REF, E8, LARGE_TIERS, NS_PER_SEC, SMALL_TIERS, TIERS

_TIER_W0_E8 = {"Tier100": 100 * E8, "Tier200": 200 * E8, "Tier1000": 1000 * E8, "Tier2000": 2000 * E8}
_ARM_NORM_MAP = {a.replace("_", "").lower(): a for a in ALL_11_ARMS}
_V41_ARMS = ("M1_Ref", "M1_CycleV1", "M1_CycleV2", "M3_Ref", "M3_CycleV1", "M3_CycleV2", "M4_Ref", "M4_CycleV1", "M4_CycleV2")
_NEFF_WINDOW_NS, _SENTINEL_U32 = 900 * NS_PER_SEC, 4_294_967_295

@dataclass(slots=True)
class TradeRec:
    uid: str; arm: str; tier: str; symbol: str; side: str; entry_ts_ns: int; close_ts_ns: int
    entry_pulse: int; close_pulse: int; entry_px_e8: int; exit_px_e8: int; qty_e8: int; notional_e8: int
    realized_net_e8: int; gross_pnl_e8: int; fees_e8: int; funding_e8: int; entry_fee_e8: int
    exit_reason: str; is_liq: bool; is_tp: bool; is_be_decay: bool; is_cycle_flush: bool; mae_bps: float
    sec_to_mae_200: int | None; sec_to_mae_500: int | None; sec_to_mae_945: int | None; sec_to_mae_1500: int | None
    is_open: bool; upnl_e8: int; dliq_pct: float; liq_px_e8: int; neff_cluster_id: str | None

@dataclass(slots=True)
class BarSeries:
    ts_ns: list[int]; pulse: list[int]; open_e8: list[int]; high_e8: list[int]; low_e8: list[int]; close_e8: list[int]

@dataclass(slots=True)
class BlackboxRec:
    arm: str; tier: str; symbol: str; side: str; trigger_kind: str; trigger_ts_ns: int; pulse: int
    trade_id: str; entry_ts_ns: int; n_causal_samples: int; future_samples_dropped: int
    peak_sigma_60s: float; same_side_l1_collapse_ratio_30s: float; monotonic_adverse_ticks_frac_10s: float

@dataclass(slots=True)
class PortfolioState:
    arm: str; tier: str; w0_e8: int; equity_mtm_e8: int; realized_e8: int; upnl_e8: int; vault_locked_e8: int
    liq_debt_accum_e8: int; liq_debt_paid_e8: int; liq_debt_outstanding_e8: int; g_c_e8: int
    flushes: int; liqs: int; trades: int; drift_e8: int

@dataclass(slots=True)
class SnapshotData:
    label: str; run_id: str; min_pulse: int; max_pulse: int; eof_ts_ns: int; start_ts_ns: int
    portfolios: dict[tuple[str, str], PortfolioState]; trades: list[TradeRec]; open_positions: list[TradeRec]
    bars_1m: dict[str, BarSeries]; open_snaps_15m: list[dict[str, Any]]; blackboxes: list[BlackboxRec]
    flush_events: list[dict[str, Any]]; integrity: dict[str, Any]
    neff_clusters: dict[str, dict[str, Any]]; emp_calib: dict[str, Any]

def norm_arm(raw: Any) -> str:
    return _ARM_NORM_MAP.get(str(raw).strip().replace("_", "").replace("-", "").lower(), str(raw).strip())

def norm_tier(raw: Any) -> str:
    if isinstance(raw, int):
        return f"Tier{raw}"
    s = str(raw).strip()
    return f"Tier{s}" if s.isdigit() else (f"Tier{s[4:].lstrip('_')}" if s.lower().startswith("tier") else s)

def norm_side(raw: Any) -> str:
    s = str(raw).strip().lower()
    return "Long" if s in ("long", "buy", "b", "1") else ("Short" if s in ("short", "sell", "s", "-1") else str(raw).strip())

def _schema_of(obj: Any) -> Any:
    return {k: _schema_of(obj[k]) for k in sorted(obj)} if isinstance(obj, dict) else ([_schema_of(obj[0])] if (isinstance(obj, list) and obj) else ([] if isinstance(obj, list) else type(obj).__name__))

def inspect_schema_keys(vault_dir: str) -> dict[str, Any]:
    """Return sorted key names and type names from first record of each stream and event type."""
    out, ads = {}, sorted(os.path.join(vault_dir, d) for d in os.listdir(vault_dir) if os.path.isdir(os.path.join(vault_dir, d)))
    for fn, paths in [(f, [os.path.join(vault_dir, f)]) for f in ("latest_state.json", "market_1m.jsonl")] + [(f, [os.path.join(a, f) for a in ads]) for f in ("trades.jsonl", "events.jsonl", "open_snap_15m.jsonl", "regime_1m.jsonl")]:
        for fp in paths:
            if os.path.isfile(fp):
                with open(fp, "r", encoding="utf-8") as fh:
                    raw = json.load(fh) if fn.endswith(".json") else (json.loads(ln) if (ln := next((x for x in fh if x.strip()), None)) else None)
                if raw is not None:
                    out[fn] = _schema_of(raw); break
    ev_types: dict[str, Any] = {}
    for ad in ads:
        if os.path.isfile(ep := os.path.join(ad, "events.jsonl")):
            with open(ep, "r", encoding="utf-8") as fh:
                for ln in fh:
                    if ln.strip() and isinstance((o := json.loads(ln)), dict) and (et := str(o.get("event_type", ""))) and et not in ev_types:
                        ev_types[et] = _schema_of(o)
    return {**out, "event_types": ev_types} if ev_types else out

def _iter_jsonl(path: str, stats: dict[str, int]) -> Iterator[dict[str, Any]]:
    def _bad(val: str) -> float:
        stats["non_finite_float_count"] += 1; return float(val)
    if not os.path.isfile(path):
        return
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            if s := line.strip():
                try:
                    if isinstance(obj := json.loads(s, parse_constant=_bad), dict):
                        yield obj
                    else:
                        stats["corrupt_jsonl_lines"] += 1
                except json.JSONDecodeError:
                    stats["corrupt_jsonl_lines"] += 1

def _read_last_jsonl(path: str) -> dict[str, Any] | None:
    if not os.path.isfile(path) or (sz := os.path.getsize(path)) == 0:
        return None
    with open(path, "rb") as fh:
        fh.seek(max(0, sz - 65536))
        for raw in reversed(fh.read().splitlines()):
            if s := raw.strip():
                try:
                    if isinstance(obj := json.loads(s), dict):
                        return obj
                except json.JSONDecodeError:
                    continue
    return None

def _pulse_at(ts_ns: int, p_ts: list[int], p_seq: list[int]) -> int:
    if not p_ts:
        return 0
    if (i := bisect_right(p_ts, ts_ns) - 1) < 0:
        return p_seq[0]
    return p_seq[i + 1] if (i + 1 < len(p_ts) and (p_ts[i + 1] - ts_ns) < (ts_ns - p_ts[i])) else p_seq[i]

def _opt_sec(val: Any) -> int | None: return None if (val is None or (iv := int(val)) < 0 or iv >= _SENTINEL_U32) else iv
def _fflt(val: Any, default: float = 0.0) -> float: return fv if (val is not None and math.isfinite(fv := float(val))) else default
def _first(d: dict[str, Any], keys: tuple[str, ...]) -> Any: return next((d[k] for k in keys if k in d and d[k] is not None), None)
def _extract_ohlc(s: dict[str, Any]) -> tuple[int, int, int, int]:
    mid = int(_first(s, ("mid_e8", "close_mid_e8", "close_e8", "px_e8", "price_e8", "mark_px_e8")) or 0)
    return (int(_first(s, ("open_mid_e8", "open_e8")) or mid), int(_first(s, ("high_mid_e8", "high_e8")) or mid), int(_first(s, ("low_mid_e8", "low_e8")) or mid), int(_first(s, ("close_mid_e8", "close_e8")) or mid))

def _finish_bars(pts: list[tuple[int, int]], raw_bars: dict[str, list[tuple[int, int, int, int, int, int]]], load_bars: bool):
    pts.sort()
    p_ts, p_seq, ps = [x[0] for x in pts], [x[1] for x in pts], sorted({x[1] for x in pts})
    gaps = sum(ps[i] - ps[i - 1] - 1 for i in range(1, len(ps)) if ps[i] != ps[i - 1] + 1)
    bars = {sym: BarSeries([r[0] for r in sr], [r[1] for r in sr], [r[2] for r in sr], [r[3] for r in sr], [r[4] for r in sr], [r[5] for r in sr]) for sym, rows in raw_bars.items() for sr in (sorted(rows, key=lambda r: (r[0], r[1])),)} if load_bars else {}
    return bars, p_ts, p_seq, (ps[0] if ps else 0), (ps[-1] if ps else 0), (p_ts[0] if p_ts else 0), (p_ts[-1] if p_ts else 0), gaps

def _parse_market_1m(path: str, load_bars: bool, stats: dict[str, int]):
    pts, raw_bars = [], defaultdict(list)
    for rec in _iter_jsonl(path, stats):
        ts_ns, pseq = int(rec["ts_ns"]), int(rec["pulse_seq"])
        pts.append((ts_ns, pseq))
        if load_bars:
            for s in rec.get("symbols", ()):
                raw_bars[str(s["symbol"])].append((ts_ns, pseq, *_extract_ohlc(s)))
    return _finish_bars(pts, raw_bars, load_bars)

def _build_bar_dict_from_regime(arm_dirs: dict[str, str], stats: dict[str, int]):
    pts_map, raw_bars = {}, defaultdict(dict)
    for arm in ("M4_CycleV1", "M3_CycleV1"):
        if not (adir := arm_dirs.get(arm)):
            continue
        for rec in _iter_jsonl(os.path.join(adir, "regime_1m.jsonl"), stats):
            ts_ns, pseq = int(rec.get("ts_ns", 0)), int(rec.get("pulse_seq", 0))
            if ts_ns > 0:
                pts_map.setdefault(ts_ns, pseq)
            so = _first(rec, ("symbols", "bars", "market", "symbol_regimes", "prices"))
            items = [(str(x["symbol"]), x) for x in so if isinstance(x, dict) and "symbol" in x] if isinstance(so, list) else ([(str(k), v) for k, v in so.items()] if isinstance(so, dict) else [])
            for sym, s in items:
                if ts_ns not in raw_bars[sym]:
                    raw_bars[sym][ts_ns] = (ts_ns, pseq, *(int(s),) * 4) if isinstance(s, (int, float)) else ((ts_ns, pseq, *_extract_ohlc(s)) if isinstance(s, dict) else (ts_ns, pseq, 0, 0, 0, 0))
    return _finish_bars(sorted(pts_map.items()), {k: list(v.values()) for k, v in raw_bars.items()}, True)

def _build_blackbox_rec(ev: dict[str, Any], arm: str, tier: str, sym: str, side: str, trig_ns: int, pulse: int, tid: str, ets: int, stats: dict[str, int]) -> BlackboxRec:
    raw = ev.get("samples") or ()
    all_sp = sorted(((int(sp["ts_ns"]) if "ts_ns" in sp else (int(sp["sample_ts_ns"]) if "sample_ts_ns" in sp else (int(sp["ts_ms"]) * 1_000_000 if "ts_ms" in sp else int(sp["sec_epoch"]) * NS_PER_SEC)), sp) for sp in raw), key=lambda x: x[0])
    causal = [(t_s, sp) for t_s, sp in all_sp if t_s <= trig_ns]
    dropped = len(all_sp) - len(causal); stats["future_samples_dropped_total"] += dropped
    sig_vals = [_fflt(v) for _, sp in causal if (v := _first(sp, ("sigma_60s_bps", "sigma_60s", "sigma_bps", "sigma"))) is not None]
    px_all = [float(v) for _, sp in causal if (v := _first(sp, ("mid_e8", "mark_e8", "px_e8", "price_e8", "mid", "px"))) is not None and float(v) > 0]
    peak_sig = max(sig_vals) if sig_vals else (statistics.pstdev([math.log(b / a) * BPS_DENOM for a, b in zip(px_all, px_all[1:])]) if len(px_all) >= 3 else 0.0)
    l1_keys = ("bid_l1_e8", "bid_l1_usd", "bid_l1", "bid_qty_e8", "bid_qty", "bid_e8") if side == "Long" else ("ask_l1_e8", "ask_l1_usd", "ask_l1", "ask_qty_e8", "ask_qty", "ask_e8")
    l1_pts = [(t_s, max(0.0, _fflt(v))) for t_s, sp in causal if (v := _first(sp, l1_keys)) is not None]
    max_60, l1_30 = max((v for _, v in l1_pts), default=0.0), [v for t_s, v in l1_pts if t_s >= trig_ns - 30 * NS_PER_SEC]
    l1_ratio = max(0.0, min(1.0, min(l1_30) / max_60)) if (max_60 > 0.0 and l1_30) else 1.0
    px_10 = [float(v) for t_s, sp in causal if t_s >= trig_ns - 10 * NS_PER_SEC and (v := _first(sp, ("mid_e8", "mark_e8", "px_e8", "price_e8", "mid", "px"))) is not None]
    adv = sum(1 for i in range(1, len(px_10)) if (px_10[i] < px_10[i - 1] if side == "Long" else px_10[i] > px_10[i - 1]))
    return BlackboxRec(arm, tier, sym, side, str(ev.get("trigger") or ev.get("trigger_kind") or ""), trig_ns, pulse, tid, ets, len(causal), dropped, peak_sig, l1_ratio, (adv / (len(px_10) - 1)) if len(px_10) > 1 else 0.0)

def _cluster_neff_900s(trades: list[TradeRec]) -> dict[str, dict[str, Any]]:
    by_ss = defaultdict(list)
    for t in trades:
        if t.is_liq:
            by_ss[(t.symbol, t.side)].append(t)
    groups: list[list[TradeRec]] = []
    for grp in by_ss.values():
        cur, prev_ts = [], -1
        for t in sorted(grp, key=lambda x: (x.close_ts_ns, x.entry_ts_ns, x.uid)):
            cur = (cur + [t]) if (cur and (t.close_ts_ns - prev_ts) <= _NEFF_WINDOW_NS) else ([t] if not cur else (groups.append(cur) or [t]))
            prev_ts = t.close_ts_ns
        if cur:
            groups.append(cur)
    groups.sort(key=lambda g: (min(t.close_ts_ns for t in g), g[0].symbol, g[0].side))
    clusters, f3 = {}, set(COHORT_F3)
    for idx, grp in enumerate(groups, 1):
        cid = f"NEFF_{idx:03d}"
        for t in grp:
            t.neff_cluster_id = cid
        f3_g = [t for t in grp if t.arm in f3]
        clusters[cid] = {"cluster_id": cid, "symbol": grp[0].symbol, "side": grp[0].side, "first_close_ts_ns": min(t.close_ts_ns for t in grp), "last_close_ts_ns": max(t.close_ts_ns for t in grp), "first_pulse": min(t.close_pulse for t in grp), "last_pulse": max(t.close_pulse for t in grp), "all11_count": len(grp), "f3_count": len(f3_g), "all11_net_e8": sum(t.realized_net_e8 for t in grp), "f3_net_e8": sum(t.realized_net_e8 for t in f3_g), "trade_uids": [t.uid for t in grp]}
    return clusters

def _compute_emp_calib(trades: list[TradeRec]) -> dict[str, Any]:
    f3 = set(COHORT_F3)
    liq_b = [(-t.realized_net_e8 * BPS_DENOM) / t.notional_e8 for t in trades if t.arm in f3 and t.notional_e8 > 0 and t.is_liq]
    tp_b = [(t.realized_net_e8 * BPS_DENOM) / t.notional_e8 for t in trades if t.arm in f3 and t.notional_e8 > 0 and t.is_tp]
    return {"mean_liq_loss_bps": (sum(liq_b) / len(liq_b)) if liq_b else 0.0, "mean_tp_gain_bps": (sum(tp_b) / len(tp_b)) if tp_b else 0.0, "n_liq": len(liq_b), "n_tp": len(tp_b)}

def _make_open_rec(arm: str, tier: str, sym: str, side: str, epx: int, mpx: int, lpx: int, qty: int, ets: int, upnl: int, efee: int, tid: str, eof_ts: int, max_p: int, p_ts: list[int], p_seq: list[int], bars_1m: dict[str, BarSeries]) -> TradeRec:
    not_e8 = abs(qty * epx) // E8
    dliq = (((mpx - lpx) if side == "Long" else (lpx - mpx)) * 100.0 / epx) if (epx > 0 and lpx > 0) else 0.0
    mae = max(0.0, -(((mpx - epx) if side == "Long" else (epx - mpx)) * BPS_DENOM / epx)) if (epx > 0 and mpx > 0) else 0.0
    if epx > 0 and (bs := bars_1m.get(sym)) and (bi := bisect_left(bs.ts_ns, ets)) < len(bs.ts_ns):
        mae = max(mae, ((epx - min(bs.low_e8[bi:])) if side == "Long" else (max(bs.high_e8[bi:]) - epx)) * BPS_DENOM / epx)
    return TradeRec(f"{arm}|{tier}|{tid}", arm, tier, sym, side, ets, eof_ts, _pulse_at(ets, p_ts, p_seq), max_p, epx, mpx, qty, not_e8, 0, 0, 0, 0, efee, "Open", False, False, False, False, mae, None, None, None, None, True, upnl, dliq, lpx, None)

def _load_core(vault_dir: str, label: str, arms_expected: tuple[str, ...], use_regime_bars: bool, load_bars: bool, load_blackboxes: bool, load_open_snaps: bool) -> SnapshotData:
    stats = {"corrupt_jsonl_lines": 0, "non_finite_float_count": 0, "future_samples_dropped_total": 0}
    arm_dirs = {norm_arm(d): os.path.join(vault_dir, d) for d in sorted(os.listdir(vault_dir)) if os.path.isdir(os.path.join(vault_dir, d))}
    with open(os.path.join(vault_dir, "latest_state.json"), "r", encoding="utf-8") as fh:
        ls = json.load(fh)
    mkt_path = os.path.join(vault_dir, "market_1m.jsonl")
    bars_1m, p_ts, p_seq, min_p, max_p, start_ts, mkt_eof, gaps = _build_bar_dict_from_regime(arm_dirs, stats) if (use_regime_bars or not os.path.isfile(mkt_path)) else _parse_market_1m(mkt_path, load_bars, stats)
    trades, raw_funds, open_snaps_15m, flush_events, raw_bb, plus_ok, minus_ok = [], [], [], [], [], 0, 0
    tr_idx, tr_cnt, liq_cnt, cf_cnt, last_osr_pos, last_osr_by_at = defaultdict(list), defaultdict(int), defaultdict(int), defaultdict(int), {}, defaultdict(list)
    for arm in arms_expected:
        if not (adir := arm_dirs.get(arm)):
            continue
        for t in _iter_jsonl(os.path.join(adir, "trades.jsonl"), stats):
            t_arm, tier, sym, side = norm_arm(t.get("arm", arm)), norm_tier(t["tier"]), str(t["symbol"]), norm_side(t["side"])
            ets, cts = int(_first(t, ("first_fill_ts_ns", "entry_ts_ns")) or 0), int(t["close_ts_ns"])
            epx, xpx, qty = int(_first(t, ("entry_px_e8", "entry_price_e8")) or 0), int(_first(t, ("exit_px_e8", "close_px_e8", "close_price_e8")) or 0), int(t.get("qty_e8", 0))
            not_e8 = int(nr) if (nr := _first(t, ("filled_notional_e8", "notional_e8", "target_notional_e8"))) is not None else (abs(qty * epx) // E8)
            net_e8, gross_e8 = int(_first(t, ("net_e8", "realized_net_e8", "realized_e8")) or 0), int(_first(t, ("gross_e8", "gross_pnl_e8")) or 0)
            fin = int(t.get("fee_in_e8", t.get("entry_fee_e8", 0)))
            fees_e8 = (fin + int(t["fee_out_e8"])) if "fee_out_e8" in t else int(t.get("fees_e8", fin))
            fin = (fees_e8 // 2) if ("fee_in_e8" not in t and "entry_fee_e8" not in t) else fin
            if (rfund := int(t.get("funding_e8", 0))) != 0:
                plus_ok += int(net_e8 == gross_e8 - fees_e8 + rfund); minus_ok += int(net_e8 == gross_e8 - fees_e8 - rfund)
            er, pr = str(_first(t, ("exit_reason", "close_reason")) or ""), str(t.get("prune_rule") or "")
            is_liq = er == "IsolatedLiquidation"
            rec = TradeRec(f"{t_arm}|{tier}|{t.get('trade_id', len(trades))}", t_arm, tier, sym, side, ets, cts, _pulse_at(ets, p_ts, p_seq), _pulse_at(cts, p_ts, p_seq), epx, xpx, qty, not_e8, net_e8, gross_e8, fees_e8, rfund, fin, er, is_liq, er.startswith("TakeProfit"), (pr == "BreakevenDecay" or "BreakevenDecay" in er), er.startswith("CycleFlush"), _fflt(t.get("mae_bps")), _opt_sec(_first(t, ("sec_to_mae_200_bp", "sec_to_mae_200"))), _opt_sec(_first(t, ("sec_to_mae_500_bp", "sec_to_mae_500"))), _opt_sec(_first(t, ("sec_to_mae_945_bp", "sec_to_mae_945"))), _opt_sec(_first(t, ("sec_to_mae_1500_bp", "sec_to_mae_1500"))), False, 0, _fflt(t.get("min_dist_liq_pct")), int(t.get("liq_px_e8", 0)), None)
            trades.append(rec); raw_funds.append(rfund); tr_idx[(t_arm, tier, sym, side)].append(rec); tr_cnt[(t_arm, tier)] += 1; liq_cnt[(t_arm, tier)] += int(is_liq)
        last_osr = None
        for osr in _iter_jsonl(os.path.join(adir, "open_snap_15m.jsonl"), stats):
            last_osr = osr
            if load_open_snaps:
                ts_o = int(osr.get("ts_ns", 0))
                open_snaps_15m.append({**{k: v for k, v in osr.items() if k != "positions"}, "arm": norm_arm(osr.get("arm", arm)), "ts_ns": ts_o, "pulse": int(osr["pulse_seq"]) if "pulse_seq" in osr else _pulse_at(ts_o, p_ts, p_seq), "positions": [{**p, "tier": norm_tier(p["tier"]), "side": norm_side(p["side"])} for p in osr.get("positions", ()) if isinstance(p, dict)]})
        for p in (last_osr.get("positions", ()) if last_osr else ()):
            pt, ps = norm_tier(p["tier"]), norm_side(p["side"])
            last_osr_pos[(arm, pt, str(p["symbol"]), ps, int(p.get("entry_px_e8", 0)))] = p; last_osr_by_at[(arm, pt)].append(p)
        for ev in _iter_jsonl(os.path.join(adir, "events.jsonl"), stats):
            et, e_arm, ts_ns = str(ev.get("event_type", "")).replace("_", "").lower(), norm_arm(ev.get("arm", arm)), int(ev.get("ts_ns", 0))
            if et == "cycleflush":
                etier = norm_tier(ev["tier"]); cf_cnt[(e_arm, etier)] += 1
                flush_events.append({"arm": e_arm, "tier": etier, "ts_ns": ts_ns, "pulse": _pulse_at(ts_ns, p_ts, p_seq), "variant": str(ev.get("variant", "")), "cycle_idx": int(ev.get("cycle_num", ev.get("cycle_idx", 0))), "l_red_e8": int(ev.get("actual_red_cost_e8", ev.get("l_red_e8", 0))), "g_c_e8": int(ev.get("g_cycle_e8", ev.get("g_c_e8", 0))), "ratio_pct": _fflt(ev.get("ratio_pct", ev.get("ratio_r"))), "theta_pct": _fflt(ev.get("theta_pct"), 35.0), "vault_locked_delta_e8": int(ev.get("vault_transfer_e8", ev.get("vault_locked_delta_e8", 0))), "debt_paid_e8": int(ev.get("debt_paid_e8", 0)), "liq_debt_e8": int(ev.get("liq_debt_e8", 0)), "drift_e8": int(ev.get("drift_e8", 0))})
            elif et == "flightblackbox60s" and load_blackboxes:
                raw_bb.append((ev, e_arm, norm_tier(ev["tier"]), str(ev["symbol"]), norm_side(ev["side"]), ts_ns, _pulse_at(ts_ns, p_ts, p_seq)))
    funding_sign, trade_drift_e8 = (-1 if minus_ok > plus_ok else 1), 0
    for tr, rf in zip(trades, raw_funds):
        tr.funding_e8 = rf * funding_sign; trade_drift_e8 = max(trade_drift_e8, abs(tr.realized_net_e8 - (tr.gross_pnl_e8 - tr.fees_e8 + tr.funding_e8)))
    eof_ts, start_ts = max([int(ls.get("ts_ns", 0)), mkt_eof] + ([max(t.close_ts_ns for t in trades)] if trades else [])), (start_ts or min((t.entry_ts_ns for t in trades), default=0))
    ops_src = [(norm_arm(op["arm"]), norm_tier(op["tier"]), op) for op in (ls.get("open_positions") or []) if norm_arm(op["arm"]) in arms_expected] or [(oa, ot, op) for (oa, ot), pl in last_osr_by_at.items() for op in pl]
    open_positions = []
    for idx, (o_arm, tier, op) in enumerate(ops_src):
        sym, side, epx, qty = str(op["symbol"]), norm_side(op["side"]), int(_first(op, ("entry_px_e8", "entry_price_e8")) or 0), int(op.get("qty_e8", 0))
        sp = last_osr_pos.get((o_arm, tier, sym, side, epx)) if ls.get("open_positions") else op
        efee = int(sp["open_fee_e8"]) if (sp and "open_fee_e8" in sp) else (abs(qty * epx) // E8 * 2) // BPS_DENOM
        open_positions.append(_make_open_rec(o_arm, tier, sym, side, epx, int(op.get("mark_px_e8", epx)), int(op.get("liq_px_e8", 0)), qty, int(op.get("entry_ts_ns", start_ts)), int(op.get("upnl_e8", 0)), efee, str(sp["trade_id"]) if (sp and "trade_id" in sp) else f"open_{idx}", eof_ts, max_p, p_ts, p_seq, bars_1m))
    op_idx, uid_ets, blackboxes = defaultdict(list), {t.uid: t.entry_ts_ns for t in trades} | {o.uid: o.entry_ts_ns for o in open_positions}, []
    for o in open_positions:
        op_idx[(o.arm, o.tier, o.symbol, o.side)].append(o)
    for ev, b_arm, tier, sym, side, trig_ns, pulse in raw_bb:
        tid, ets = str(ev.get("trade_id", "")), int(ev.get("entry_ts_ns", 0))
        if tid:
            full_uid = f"{b_arm}|{tier}|{tid}"
            if full_uid in uid_ets:
                tid = full_uid
            if ets == 0:
                ets = uid_ets.get(tid, 0)
        elif not tid:
            epx = int(ev.get("entry_px_e8", 0))
            m_tr = [t for t in tr_idx.get((b_arm, tier, sym, side), ()) if (epx == 0 or t.entry_px_e8 == epx) and t.entry_ts_ns - 10 * NS_PER_SEC <= trig_ns <= t.close_ts_ns + 10 * NS_PER_SEC]
            if hit := (m_tr[0] if m_tr else next((o for o in op_idx.get((b_arm, tier, sym, side), ()) if (epx == 0 or o.entry_px_e8 == epx) and o.entry_ts_ns - 10 * NS_PER_SEC <= trig_ns), None)):
                tid, ets = hit.uid, hit.entry_ts_ns
        blackboxes.append(_build_blackbox_rec(ev, b_arm, tier, sym, side, trig_ns, pulse, tid, ets, stats))
    raw_snaps = ls.get("snapshots") if isinstance(ls.get("snapshots"), list) else (ls.get("portfolios") if isinstance(ls.get("portfolios"), list) else ([v for v in (ls.get("portfolios") or {}).values() if isinstance(v, dict)] if isinstance(ls.get("portfolios"), dict) else []))
    ls_map = {(norm_arm(s["arm"]), norm_tier(s["tier"])): s for s in raw_snaps}
    reg_tail = {(arm, norm_tier(td["tier"])): td for arm in arms_expected if (adir := arm_dirs.get(arm)) and (lr := _read_last_jsonl(os.path.join(adir, "regime_1m.jsonl"))) for td in lr.get("tiers", ())}
    portfolios, max_port_drift = {}, abs(int(ls.get("global_max_abs_drift_e8", 0)))
    for arm in arms_expected:
        for tier in TIERS:
            if (s := ls_map.get((arm, tier))) is not None:
                rl, w0, eq = reg_tail.get((arm, tier), {}), int(s.get("w0_e8") or _TIER_W0_E8.get(tier, 0)), int(s.get("equity_mtm_e8", 0))
                real, upnl = int(_first(s, ("realized_net_e8", "realized_e8")) or 0), int(_first(s, ("unrealized_pnl_e8", "upnl_e8")) or 0)
                vlock = int(s["vault_locked_e8"]) if "vault_locked_e8" in s else (int(rl["vault_locked_e8"]) if "vault_locked_e8" in rl else ((eq - int(s["wallet_e8"]) - upnl) if "wallet_e8" in s else 0))
                cf_s = s.get("cycle_flush") or rl.get("cycle_flush") or {}
                d_out, d_paid = int(cf_s.get("liq_debt_e8", s.get("liq_debt_e8", 0))), int(cf_s.get("debt_paid_e8", s.get("liq_debt_paid_e8", 0)))
                drift = max(abs(eq - (w0 + real + upnl)), abs(int(s.get("max_abs_drift_e8", s.get("drift_e8", 0)))), abs(eq - (int(s["wallet_e8"]) + vlock + upnl)) if "wallet_e8" in s else 0)
                max_port_drift = max(max_port_drift, drift)
                portfolios[(arm, tier)] = PortfolioState(arm, tier, w0, eq, real, upnl, vlock, int(cf_s.get("liq_debt_accum_e8", d_out + d_paid)), d_paid, d_out, int(cf_s.get("cycle_op_gain_e8", s.get("g_c_e8", 0))), cf_cnt.get((arm, tier), int(cf_s.get("cycles_completed", s.get("flushes", 0)))), int(s.get("liquidations_count", liq_cnt.get((arm, tier), 0))), int(s.get("trades_closed", tr_cnt.get((arm, tier), 0))), drift)
    neff_clusters, emp_calib, max_drift = _cluster_neff_900s(trades), _compute_emp_calib(trades), max(max_port_drift, trade_drift_e8)
    integrity = {"portfolios_count": len(portfolios), "expected_portfolios": len(arms_expected) * len(TIERS), "max_abs_drift_e8": max_drift, "trade_drift_e8": trade_drift_e8, "portfolio_drift_e8": max_port_drift, "pulse_gaps": gaps, "corrupt_jsonl_lines": stats["corrupt_jsonl_lines"], "non_finite_float_count": stats["non_finite_float_count"], "future_samples_dropped_total": stats["future_samples_dropped_total"], "funding_sign": funding_sign, "all_checks_pass": (len(portfolios) == len(arms_expected) * len(TIERS) and max_drift == 0 and gaps == 0 and stats["corrupt_jsonl_lines"] == 0 and stats["non_finite_float_count"] == 0 and stats["future_samples_dropped_total"] == 0)}
    return SnapshotData(label, str(ls.get("run_id", "")), min_p, max_p, eof_ts, start_ts, portfolios, trades, open_positions, bars_1m, open_snaps_15m, blackboxes, flush_events, integrity, neff_clusters, emp_calib)

def load_v421_snapshot(vault_dir: str, label: str = "98h", load_bars: bool = True, load_blackboxes: bool = True, load_open_snaps: bool = True) -> SnapshotData:
    """Load a V4.21 vault snapshot into SnapshotData."""
    return _load_core(vault_dir, label, ALL_11_ARMS, False, load_bars, load_blackboxes, load_open_snaps)

def load_v41_snapshot(v41_root: str) -> SnapshotData:
    """Load a 9-arm V4.1 snapshot, constructing bars_1m from M4_CycleV1 + M3_CycleV1 regime_1m.jsonl."""
    return _load_core(sub if os.path.isdir(sub := os.path.join(v41_root, "vault_v4_168h")) else v41_root, "v41", _V41_ARMS, True, True, False, False)

def _cohort_summary(snap: SnapshotData, arms: tuple[str, ...], tiers: tuple[str, ...]) -> dict[str, int]:
    aset, tset = set(arms), set(tiers)
    ps = [p for (a, t), p in snap.portfolios.items() if a in aset and t in tset]
    neff_ids = {t.neff_cluster_id for t in snap.trades if t.arm in aset and t.tier in tset and t.is_liq and t.neff_cluster_id}
    return {"eq_mtm_e8": sum(p.equity_mtm_e8 for p in ps), "realized_e8": sum(p.realized_e8 for p in ps), "upnl_e8": sum(p.upnl_e8 for p in ps), "trades": sum(p.trades for p in ps), "liqs": sum(p.liqs for p in ps), "neff": len(neff_ids), "flushes": sum(p.flushes for p in ps)}

def _track_crit_group(ops96: list[TradeRec], snap98: SnapshotData, cutoff_p: int, cutoff_ts: int) -> dict[str, Any]:
    post_tr = [t for t in snap98.trades if t.close_pulse > cutoff_p or t.close_ts_ns > cutoff_ts]
    used_o, used_t, fates, unmatched, d98, u98, r98 = set(), set(), {"still_open": 0, "liq": 0, "tp": 0, "prune": 0, "flush": 0, "other": 0}, 0, [], 0, 0
    for op in ops96:
        k5 = (op.arm, op.tier, op.symbol, op.side, op.entry_ts_ns)
        if (oi := next((i for i, x in enumerate(snap98.open_positions) if i not in used_o and (x.arm, x.tier, x.symbol, x.side, x.entry_ts_ns) == k5), None)) is not None:
            used_o.add(oi); fates["still_open"] += 1; x = snap98.open_positions[oi]; d98.append(x.dliq_pct); u98 += x.upnl_e8
        elif (ti := next((i for i, x in enumerate(post_tr) if i not in used_t and (x.arm, x.tier, x.symbol, x.side, x.entry_ts_ns) == k5), None)) is not None:
            used_t.add(ti); x = post_tr[ti]; r98 += x.realized_net_e8
            fates["liq" if x.is_liq else ("tp" if x.is_tp else ("prune" if x.exit_reason.startswith("Prune") else ("flush" if x.is_cycle_flush else "other")))] += 1
        else:
            unmatched += 1
    return {"count_96h": len(ops96), "count_98h_open": fates["still_open"], "fates": fates, "unmatched": unmatched, "min_dliq_pct_96h": min((o.dliq_pct for o in ops96), default=None), "min_dliq_pct_98h": min(d98, default=None), "upnl_e8_96h": sum(o.upnl_e8 for o in ops96), "upnl_e8_98h": u98, "realized_net_98h_e8": r98}

def compute_block0_delta(snap_96h: SnapshotData, snap_98h: SnapshotData) -> dict[str, Any]:
    """Compute exact 96.13h -> 98.17h K=0 portfolio delta, new events, and 3 critical positions."""
    cohorts = {"All-11": (ALL_11_ARMS, TIERS), "F3": (COHORT_F3, TIERS), "M3": (COHORT_M3, TIERS), "CycleV1": (COHORT_CYCLE_V1, TIERS), "CycleV2": (COHORT_CYCLE_V2, TIERS), "Ref": (COHORT_REF, TIERS), "Small": (ALL_11_ARMS, SMALL_TIERS), "Large": (ALL_11_ARMS, LARGE_TIERS)}
    summary = {cn: {"96h": (s96 := _cohort_summary(snap_96h, a, t)), "98h": (s98 := _cohort_summary(snap_98h, a, t)), **{f"delta_{k}": s98[k] - s96[k] for k in s96}} for cn, (a, t) in cohorts.items()}
    cp, cts, m3_set = snap_96h.max_pulse, snap_96h.eof_ts_ns, set(COHORT_M3)
    new_liqs = [{"uid": t.uid, "arm": t.arm, "tier": t.tier, "symbol": t.symbol, "side": t.side, "close_pulse": t.close_pulse, "close_ts_ns": t.close_ts_ns, "realized_net_e8": t.realized_net_e8, "neff_cluster_id": t.neff_cluster_id} for t in snap_98h.trades if t.is_liq and t.close_pulse > cp]
    crit = {"AAVEUSDT_Short": _track_crit_group([o for o in snap_96h.open_positions if o.symbol == "AAVEUSDT" and o.side == "Short"], snap_98h, cp, cts), "UNIUSDT_Short": _track_crit_group([o for o in snap_96h.open_positions if o.symbol == "UNIUSDT" and o.side == "Short"], snap_98h, cp, cts), "M3_LINKUSDT_Short": _track_crit_group([o for o in snap_96h.open_positions if o.arm in m3_set and o.symbol == "LINKUSDT" and o.side == "Short"], snap_98h, cp, cts)}
    return {"pulses_96h": (snap_96h.min_pulse, snap_96h.max_pulse), "pulses_98h": (snap_98h.min_pulse, snap_98h.max_pulse), "cohorts": summary, "new_liqs": new_liqs, "new_flushes": [f for f in snap_98h.flush_events if int(f.get("pulse", 0)) > cp], "critical_positions": crit, "m3_zero_liqs_98h": not any(t.is_liq for t in snap_98h.trades if t.arm in m3_set)}
