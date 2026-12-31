"""VORTEX-ALFA-4.4 — Core_Cap4 Causal Slot Simulator & Universe Swap Rigor Audit (177h)."""
from __future__ import annotations

import bisect, json, math, statistics
from pathlib import Path
from typing import Any, Iterator

from . import (
    CAP4_OPEN_SLOTS, CAP4_SLOTS_PER_SIDE, CLIP_DEN, CLIP_NUM, E8, HOUR_NS, L5_ALERT_USD,
    LEVERAGE_X, M3_11_SYMS, M3_OPT_11_SYMS, M5_17_SYMS, M5_L5CLEAN_15_SYMS, MAX_OPEN_SLOTS,
    MAX_SLOTS_PER_SIDE, REAL_TIERS, T_CRIT_V4, TIER_W0_E8, TP_SAC_MAX_PCT,
    eval_h43_09_l5_e2, sanitize_json, usd_e8,
)

CLEAN_ARM_DIRS: tuple[tuple[str, str], ...] = (
    ("M3Ref", "M3_Ref"), ("M3CycleV2", "M3_CycleV2"), ("M5HeavyRef", "M5_Heavy_Ref"), ("M5HeavyCycleV2", "M5_Heavy_CycleV2"),
)
CLEAN_ARMS: tuple[str, ...] = tuple(a for a, _ in CLEAN_ARM_DIRS)
CLEAN_ARM_SET, REAL_TIER_SET, M5_17_SET = frozenset(CLEAN_ARMS), frozenset(REAL_TIERS), frozenset(M5_17_SYMS)
ARM_FAMILY = {"M3Ref": "M3", "M3CycleV2": "M3", "M5HeavyRef": "M5", "M5HeavyCycleV2": "M5"}
SMALL_TIERS, LARGE_TIERS = frozenset(("Tier100", "Tier200")), frozenset(("Tier1000", "Tier2000"))
MAKER_TAKER_SPLIT_BPS, NEAR10_MAE_BPS, CLIP_TIER2000_USD = 3.75, 944.5, 2000.0 * CLIP_NUM / CLIP_DEN
M3_DROP_SYMS, M3_ADD_SYMS, M5_DROP_SYMS = frozenset(("ADAUSDT", "XLMUSDT")), frozenset(("LTCUSDT", "HBARUSDT")), frozenset(("AAVEUSDT", "OPUSDT"))
UNIVERSES = (("M3_11", M3_11_SYMS), ("M3_Opt11", M3_OPT_11_SYMS), ("M5_17", M5_17_SYMS), ("M5_L5Clean", M5_L5CLEAN_15_SYMS))


def _r(val: float, digits: int = 4) -> float: return round(float(val), digits) if math.isfinite(float(val)) else 0.0
def _si(val: Any, default: int = 0) -> int:
    if val is None or isinstance(val, bool): return default
    try: return int(val)
    except (TypeError, ValueError): return default
def _sf(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool): return default
    try: num = float(val)
    except (TypeError, ValueError): return default
    return num if math.isfinite(num) else default
def _stream_jsonl_safe(path: Path, counts: list[int]) -> Iterator[dict[str, Any]]:
    counts[0] = counts[1] = 0
    if not path.is_file(): return
    pending = False
    with path.open("rb") as fh:
        for raw in fh:
            if not (s := raw.strip()): continue
            if pending: counts[1] += 1; pending = False
            try: obj = json.loads(s)
            except (UnicodeDecodeError, json.JSONDecodeError): pending = True; continue
            if isinstance(obj, dict): yield obj
            else: pending = True
    if pending: counts[0] = 1

def _newey_west_lag6(xs: list[float], lag: int = 6) -> dict[str, Any]:
    vals = [float(x) for x in xs if math.isfinite(float(x))]
    if not (n := len(vals)):
        return {"n_hours": 0, "lag": 0, "sum_usd": 0.0, "mean_usd": 0.0, "se_hac": 0.0, "t_nw6": 0.0, "p_two_sided": 1.0, "passes_t_crit_v4": False}
    total = math.fsum(vals); mu = total / n; res = [x - mu for x in vals]; el = max(0, min(int(lag), n - 1))
    lrv = math.fsum(v * v for v in res) / n + sum(2.0 * (1.0 - k / (el + 1.0)) * (math.fsum(res[t] * res[t - k] for t in range(k, n)) / n) for k in range(1, el + 1))
    se = math.sqrt(max(lrv, 0.0)) / math.sqrt(n); t_stat = (mu / se) if se > 1e-15 else 0.0
    return {"n_hours": n, "lag": el, "sum_usd": _r(total), "mean_usd": _r(mu, 6), "se_hac": _r(se, 6),
            "t_nw6": _r(t_stat), "p_two_sided": _r(math.erfc(abs(t_stat) / math.sqrt(2.0)), 6), "passes_t_crit_v4": bool(abs(t_stat) >= T_CRIT_V4)}

def _jacobi_eigs(matrix: list[list[float]], tol: float = 1e-12, max_sweeps: int = 50) -> list[float]:
    n = len(matrix)
    if n <= 1: return [max(0.0, float(matrix[0][0]))] if n == 1 else []
    a = [[float(v) for v in row] for row in matrix]
    for _ in range(max(2000, max_sweeps * (n * (n - 1)) // 2)):
        mv, p, q = 0.0, 0, 1
        for i in range(n):
            for j in range(i + 1, n):
                if (v := abs(a[i][j])) > mv: mv, p, q = v, i, j
        if mv <= tol: break
        app, aqq, apq = a[p][p], a[q][q], a[p][q]; tau = (aqq - app) / (2.0 * apq)
        t = (1.0 / (tau + math.sqrt(1.0 + tau * tau))) if tau >= 0.0 else (-1.0 / (-tau + math.sqrt(1.0 + tau * tau)))
        c = 1.0 / math.sqrt(1.0 + t * t); s = t * c
        a[p][p], a[q][q], a[p][q], a[q][p] = app - t * apq, aqq + t * apq, 0.0, 0.0
        for r in range(n):
            if r != p and r != q:
                arp, arq = a[r][p], a[r][q]; a[r][p] = a[p][r] = c * arp - s * arq; a[r][q] = a[q][r] = s * arp + c * arq
    return sorted((0.0 if abs(a[i][i]) < 1e-11 else max(0.0, a[i][i]) for i in range(n)), reverse=True)

def _neff_eigen(eigs: list[float]) -> float:
    pos = [v for v in eigs if v > 0.0]; tr = math.fsum(pos)
    if tr <= 0.0: raise ValueError("Eigenvalues must have positive trace")
    return math.exp(-math.fsum((v / tr) * math.log(v / tr) for v in pos))

def simulate_cap_causal(positions: list[dict[str, Any]], *, max_per_side: int = CAP4_SLOTS_PER_SIDE, max_total: int = CAP4_OPEN_SLOTS, eof_ts_ns: int = 0, start_ts_ns: int = 0, n_hours: int = 0) -> dict[str, Any]:
    """Deterministic causal slot-contention simulator enforcing max_per_side & max_total."""
    if max_per_side < 0 or max_total < 0: raise ValueError("Cap limits must be non-negative")
    norm = sorted(((_si(p["entry_ts_ns"]), _si(p["end_ts_ns"]) if p.get("end_ts_ns") is not None else ((int(eof_ts_ns) + 1) if (bool(p.get("is_open", False)) and eof_ts_ns > 0) else (_si(p["entry_ts_ns"]) + 1)),
                    p["trade_id"], str(p.get("symbol") or ""), p) for p in positions), key=lambda x: (x[0], x[1], x[2], x[3]))
    if n_hours > 0 and start_ts_ns > 0: h_base, hourly = int(start_ts_ns), [0] * int(n_hours)
    elif norm:
        h_base = int(start_ts_ns) if start_ts_ns > 0 else norm[0][0]
        h_end = max(int(eof_ts_ns), max((min(x[1], int(eof_ts_ns)) if eof_ts_ns > 0 else x[1]) for x in norm))
        hourly = [0] * min(10_000, max(1, int((h_end - h_base) // HOUR_NS) + 1))
    else: h_base, hourly = 0, ([0] * int(n_hours) if n_hours > 0 else [])
    active: list[tuple[int, str]] = []; max_l = max_s = max_side = max_tot = tp_tot = tp_blk = n10_tot = n10_av = base_e2 = cap_e2 = 0
    blk_side, blk_sym, adm_ids, blk_ids = {"Long": 0, "Short": 0}, {}, [], []
    for ets, end_ts, tid, sym, p in norm:
        side, is_open, net_e8 = str(p["side"]), bool(p.get("is_open", False)), _si(p["net_e8"])
        e2_e8 = net_e8 - _si(p.get("e2_slip_e8", 0))
        is_tp = bool(p["is_tp_win"]) if "is_tp_win" in p else ((not is_open) and net_e8 > 0)
        is_n10 = bool(p["is_near10"]) if "is_near10" in p else (abs(_sf(p.get("mae_bps"))) >= NEAR10_MAE_BPS)
        base_e2 += e2_e8; tp_tot += int(is_tp); n10_tot += int(is_n10); active = [a for a in active if a[0] > ets]
        nl = sum(1 for a in active if a[1] == "Long"); ns = len(active) - nl; n_same, n_tot = (nl if side == "Long" else ns), len(active)
        if n_same >= max_per_side or n_tot >= max_total:
            blk_side[side] = blk_side.get(side, 0) + 1; blk_sym[sym] = blk_sym.get(sym, 0) + 1; blk_ids.append(tid); tp_blk += int(is_tp); n10_av += int(is_n10)
            if hourly: hourly[max(0, min(len(hourly) - 1, ((min(end_ts, int(eof_ts_ns)) if eof_ts_ns > 0 else end_ts) - h_base) // HOUR_NS))] -= e2_e8
        else:
            active.append((end_ts, side)); new_l, new_s, new_tot = nl + int(side == "Long"), ns + int(side == "Short"), n_tot + 1
            new_same = new_l if side == "Long" else new_s
            if new_same > max_per_side or new_tot > max_total: raise AssertionError(f"Slot cap invariant violated: side={new_same}/{max_per_side}, tot={new_tot}/{max_total}")
            max_l, max_s, max_side, max_tot = max(max_l, new_l), max(max_s, new_s), max(max_side, new_same), max(max_tot, new_tot)
            cap_e2 += e2_e8; adm_ids.append(tid)
    tot_n, blk_n, delta_e2, tp_sac = len(norm), len(blk_ids), cap_e2 - base_e2, _r(100.0 * tp_blk / max(tp_tot, 1))
    return {"max_per_side": int(max_per_side), "max_total": int(max_total), "total_entries": tot_n, "admitted_entries": len(adm_ids), "trades_blocked": blk_n,
            "blocked_pct": _r(100.0 * blk_n / max(tot_n, 1)), "max_observed_long": max_l, "max_observed_short": max_s, "max_observed_same_side": max_side, "max_observed_total": max_tot,
            "tp_wins_total": tp_tot, "tp_wins_blocked": tp_blk, "tp_sac_pct": tp_sac, "passes_tp_sac_le_4pct": bool(tp_sac <= TP_SAC_MAX_PCT), "baseline_e2_e8": base_e2, "cap_e2_e8": cap_e2,
            "delta_e2_e8": delta_e2, "baseline_e2_usd": usd_e8(base_e2), "cap_e2_usd": usd_e8(cap_e2), "delta_e2_usd": usd_e8(delta_e2), "near10_total": n10_tot, "near10_avoided": n10_av,
            "blocked_by_side": blk_side, "blocked_by_symbol": dict(sorted(blk_sym.items())), "admitted_trade_ids": adm_ids, "blocked_trade_ids": blk_ids, "hourly_delta_e2_e8": hourly}

def _concurrency_timeline(positions: list[dict[str, Any]], start_ts: int, eof_ts: int) -> dict[str, Any]:
    evs = sorted([(p["entry_ts_ns"], 1, p["side"]) for p in positions] + [(min(p["end_ts_ns"], eof_ts), -1, p["side"]) for p in positions], key=lambda e: (e[0], e[1]))
    nl = ns = max_l = max_s = max_side = max_t = ge4 = eq5 = tge8 = 0; prev, span = start_ts, max(1, eof_ts - start_ts)
    for ts, d, side in evs:
        if (cl := max(start_ts, min(eof_ts, ts))) > prev:
            dt = cl - prev; ge4 += dt if max(nl, ns) >= 4 else 0; eq5 += dt if max(nl, ns) >= 5 else 0; tge8 += dt if nl + ns >= 8 else 0; prev = cl
        if side == "Long": nl = max(0, nl + d)
        else: ns = max(0, ns + d)
        max_l, max_s, max_side, max_t = max(max_l, nl), max(max_s, ns), max(max_side, nl, ns), max(max_t, nl + ns)
    if eof_ts > prev:
        dt = eof_ts - prev; ge4 += dt if max(nl, ns) >= 4 else 0; eq5 += dt if max(nl, ns) >= 5 else 0; tge8 += dt if nl + ns >= 8 else 0
    return {"max_n_long": max_l, "max_n_short": max_s, "max_same_side": max_side, "max_total": max_t,
            "pct_time_same_side_ge_4": _r(100.0 * ge4 / span), "pct_time_same_side_eq_5": _r(100.0 * eq5 / span), "pct_time_total_ge_8": _r(100.0 * tge8 / span)}

def _peak_same_side_upnl_e8(positions: list[dict[str, Any]], pts: list[int], close_m: dict[str, list[int]]) -> int:
    if not pts or not positions: return 0
    lu, su = [0] * len(pts), [0] * len(pts)
    for p in positions:
        if not (carr := close_m.get(p["symbol"])): continue
        i0, i1 = bisect.bisect_left(pts, p["entry_ts_ns"]), bisect.bisect_left(pts, p["end_ts_ns"])
        if i0 >= i1: continue
        tgt, sgn, epx, qty = (lu if p["side"] == "Long" else su), (1 if p["side"] == "Long" else -1), p["entry_px_e8"], p["qty_e8"]
        for i in range(i0, i1):
            if (px := carr[i]) > 0: tgt[i] += (sgn * (px - epx) * qty) // E8
    return min(0, min(lu), min(su))

def _load_market_and_vault(vault_dir: Path) -> dict[str, Any]:
    vdir = Path(vault_dir); latest = json.loads((vdir / "latest_state.json").read_text(encoding="utf-8"))
    trunc_tot = mid_tot = closed_cnt = open_cnt = 0; pts: list[int] = []
    close_m, bid_l5, ask_l5 = {s: [] for s in M5_17_SYMS}, {s: [] for s in M5_17_SYMS}, {s: [] for s in M5_17_SYMS}; mc = [0, 0]
    for rec in _stream_jsonl_safe(vdir / "market_1m.jsonl", mc):
        pts.append(_si(rec.get("ts_ns")))
        rmap = {x.get("symbol"): x for x in (rec.get("symbols") or ()) if x.get("symbol") in M5_17_SET}
        for sym in M5_17_SYMS:
            x = rmap.get(sym); close_m[sym].append(_si(x.get("close_mid_e8")) if x else 0)
            bid_l5[sym].append(_si(x.get("min_bid_l5_e8")) if x else 0); ask_l5[sym].append(_si(x.get("min_ask_l5_e8")) if x else 0)
    trunc_tot += mc[0]; mid_tot += mc[1]
    eof_ts, start_ts = max(_si(latest.get("ts_ns")), pts[-1] if pts else 0), (pts[0] if pts else _si(latest.get("ts_ns")))
    max_drift = max([abs(_si(latest.get("global_max_abs_drift_e8")))] + [abs(_si(sn.get("max_abs_drift_e8"))) for sn in (latest.get("snapshots") or ()) if sn.get("arm") in CLEAN_ARM_SET and sn.get("tier") in REAL_TIER_SET])

    def _near_l5(sym: str, side: str, ts_ns: int) -> int:
        if not pts or sym not in bid_l5: return 0
        i = bisect.bisect_left(pts, ts_ns)
        b = 0 if i <= 0 else (len(pts) - 1 if i >= len(pts) else (i - 1 if (ts_ns - pts[i - 1]) <= (pts[i] - ts_ns) else i))
        return bid_l5[sym][b] if side == "Long" else ask_l5[sym][b]

    by_pt: dict[tuple[str, str], list[dict[str, Any]]] = {(a, t): [] for a in CLEAN_ARMS for t in REAL_TIERS}
    for arm, dname in CLEAN_ARM_DIRS:
        bb_n10: set[tuple[str, int]] = set(); ec, tc = [0, 0], [0, 0]
        for ev in _stream_jsonl_safe(vdir / dname / "events.jsonl", ec):
            if ev.get("event_type") == "flight_blackbox_60s" and ev.get("trigger") == "near_liq_10pct" and (et := str(ev.get("tier") or "")) in REAL_TIER_SET: bb_n10.add((et, _si(ev.get("trade_id"))))
        trunc_tot += ec[0]; mid_tot += ec[1]
        for tr in _stream_jsonl_safe(vdir / dname / "trades.jsonl", tc):
            if str(tr.get("arm") or arm) != arm or (tier := str(tr.get("tier") or "")) not in REAL_TIER_SET: continue
            max_drift = max(max_drift, abs(_si(tr.get("drift_e8")))); sym, side, tid, qty_e8 = str(tr["symbol"]), str(tr["side"]), _si(tr["trade_id"]), _si(tr["qty_e8"])
            ets = _si(tr.get("first_fill_ts_ns")) or _si(tr.get("order_sent_ts_ns")) or _si(tr.get("signal_ts_ns"))
            cts, net_e8, epx, er = _si(tr["close_ts_ns"]), _si(tr["net_e8"]), _si(tr["entry_px_e8"]), str(tr.get("exit_reason") or "")
            ex_not = (_si(tr.get("exit_px_e8")) * qty_e8) // E8 or _si(tr.get("filled_notional_e8"))
            is_tkr = er in ("CycleFlushV2", "PruneEmergency") or (er == "PruneAntiStub" and _si(tr.get("fee_out_e8")) * 10_000.0 / max(ex_not, 1) > MAKER_TAKER_SPLIT_BPS)
            pos_l5 = [v for v in (_near_l5(sym, side, cts), _si(tr.get("exit_opp_l5_e8"))) if v > 0] if is_tkr else []
            slip_e8, mae = (eval_h43_09_l5_e2(ex_not, min(pos_l5))[2] if pos_l5 else 0), _sf(tr.get("mae_bps")); closed_cnt += 1
            by_pt[(arm, tier)].append({"arm": arm, "tier": tier, "symbol": sym, "side": side, "trade_id": tid, "is_open": False, "entry_ts_ns": ets, "end_ts_ns": cts,
                                       "qty_e8": qty_e8, "entry_px_e8": epx, "net_e8": net_e8, "e2_slip_e8": slip_e8, "is_tp_win": net_e8 > 0, "mae_bps": mae,
                                       "is_near10": abs(mae) >= NEAR10_MAE_BPS or (tier, tid) in bb_n10, "exit_queue_wait_ms": _sf(tr.get("exit_queue_wait_ms")), "open_upnl_e8": 0})
        trunc_tot += tc[0]; mid_tot += tc[1]
        for op in latest.get("open_positions") or ():
            if str(op.get("arm") or "") != arm or (tier := str(op.get("tier") or "")) not in REAL_TIER_SET: continue
            tid, sym, side, upnl, mae = _si(op["trade_id"]), str(op["symbol"]), str(op["side"]), _si(op["upnl_e8"]), _sf(op.get("mae_bps")); open_cnt += 1
            by_pt[(arm, tier)].append({"arm": arm, "tier": tier, "symbol": sym, "side": side, "trade_id": tid, "is_open": True, "entry_ts_ns": _si(op["entry_ts_ns"]),
                                       "end_ts_ns": eof_ts + 1, "qty_e8": _si(op["qty_e8"]), "entry_px_e8": _si(op["entry_px_e8"]),
                                       "net_e8": upnl - _si(op.get("open_fee_e8")) - _si(op.get("open_fund_e8")), "e2_slip_e8": 0, "is_tp_win": False, "mae_bps": mae,
                                       "is_near10": abs(mae) >= NEAR10_MAE_BPS or (tier, tid) in bb_n10, "exit_queue_wait_ms": None, "open_upnl_e8": upnl})
    m4_leak = sum(1 for pl in by_pt.values() for p in pl if p["arm"].startswith("M4") or p["arm"] not in CLEAN_ARM_SET or p["tier"] not in REAL_TIER_SET or p["symbol"] not in M5_17_SET)
    if m4_leak != 0 or mid_tot != 0 or max_drift != 0: raise ValueError(f"Integrity failed: m4_leak={m4_leak}, corrupt_mid={mid_tot}, drift_e8={max_drift}")
    up_s = _si(latest.get("uptime_secs")); up_h = round(up_s / 3600.0, 4) if up_s > 0 else round(max(1, eof_ts - start_ts) / HOUR_NS, 4)
    return {"by_pt": by_pt, "pts": pts, "close_m": close_m, "bid_l5": bid_l5, "ask_l5": ask_l5, "start_ts": start_ts, "eof_ts": eof_ts,
            "n_hours": max(1, int((eof_ts - start_ts) // HOUR_NS) + 1),
            "integrity": {"m4_rows_excluded_assertion": m4_leak, "drift_e8": max_drift, "corrupt_mid": mid_tot, "truncated_tail_lines": trunc_tot,
                          "uptime_h": up_h, "pulse_seq": _si(latest.get("pulse_seq")), "portfolios_loaded": len(by_pt), "closed_trades_loaded": closed_cnt, "open_positions_loaded": open_cnt}}

def _agg_cap4(keys: list[tuple[str, str]], c4_res: dict[tuple[str, str], dict[str, Any]], pk_b: dict[tuple[str, str], int], pk_4: dict[tuple[str, str], int], n_h: int) -> dict[str, Any]:
    rs = [c4_res[k] for k in keys]; b_e2, c_e2 = sum(r["baseline_e2_e8"] for r in rs), sum(r["cap_e2_e8"] for r in rs)
    d_e2, tp_t, tp_b = c_e2 - b_e2, sum(r["tp_wins_total"] for r in rs), sum(r["tp_wins_blocked"] for r in rs)
    tot_e, blk_e, tp_sac = sum(r["total_entries"] for r in rs), sum(r["trades_blocked"] for r in rs), _r(100.0 * tp_b / max(tp_t, 1))
    hac = _newey_west_lag6([sum(r["hourly_delta_e2_e8"][h] for r in rs) / E8 for h in range(n_h)])
    sb, s4 = sum(pk_b[k] for k in keys), sum(pk_4[k] for k in keys); red_e8 = abs(sb) - abs(s4)
    return {"portfolios": len(keys), "total_entries": tot_e, "trades_blocked": blk_e, "blocked_pct": _r(100.0 * blk_e / max(tot_e, 1)),
            "tp_wins_total": tp_t, "tp_wins_blocked": tp_b, "tp_sac_pct": tp_sac, "passes_tp_sac_le_4pct": bool(tp_sac <= TP_SAC_MAX_PCT),
            "baseline_e2_e8": b_e2, "cap_e2_e8": c_e2, "delta_e2_e8": d_e2, "baseline_e2_usd": usd_e8(b_e2), "cap_e2_usd": usd_e8(c_e2), "delta_e2_usd": usd_e8(d_e2),
            "near10_total": sum(r["near10_total"] for r in rs), "near10_avoided": sum(r["near10_avoided"] for r in rs),
            "peak_same_side_upnl_baseline_usd": usd_e8(sb), "peak_same_side_upnl_cap4_usd": usd_e8(s4),
            "peak_same_side_upnl_reduction_usd": usd_e8(red_e8), "peak_same_side_upnl_reduction_pct": _r(100.0 * red_e8 / max(abs(sb), 1)),
            "t_nw6": hac["t_nw6"], "hac_nw6": hac}

def _compute_universe_audit(data: dict[str, Any]) -> dict[str, Any]:
    by_pt, pts, close_m, bid_l5, ask_l5 = data["by_pt"], data["pts"], data["close_m"], data["bid_l5"], data["ask_l5"]
    start_ts, eof_ts, up_h = data["start_ts"], data["eof_ts"], data["integrity"]["uptime_h"]
    h_close: dict[str, dict[int, int]] = {s: {} for s in M5_17_SYMS}
    for i, ts in enumerate(pts):
        hb = (ts - start_ts) // HOUR_NS
        for s in M5_17_SYMS:
            if (px := close_m[s][i]) > 0: h_close[s][hb] = px
    rets_1h = {s: {hs[i]: math.log(h_close[s][hs[i]] / h_close[s][hs[i - 1]]) for i in range(1, len(hs)) if h_close[s][hs[i - 1]] > 0}
               for s in M5_17_SYMS for hs in (sorted(h_close[s]),)}
    sym_tr: dict[str, dict[str, list[dict[str, Any]]]] = {s: {"M3": [], "M5": []} for s in M5_17_SYMS}
    for (arm, _), plist in by_pt.items():
        for p in plist: sym_tr[p["symbol"]][ARM_FAMILY[arm]].append(p)

    per_sym: dict[str, Any] = {}
    for s in sorted(M5_17_SYMS):
        l5s = sorted((min(b, a) if (b > 0 and a > 0) else max(b, a)) / E8 for b, a in zip(bid_l5[s], ask_l5[s]) if max(b, a) > 0)
        med_l5, p10_l5 = (float(statistics.median(l5s)) if l5s else 0.0), (l5s[int(0.10 * (len(l5s) - 1))] if l5s else 0.0)
        m5p, m3p = sym_tr[s]["M5"], sym_tr[s]["M3"]
        qw5, qw3 = [p["exit_queue_wait_ms"] for p in m5p if p["exit_queue_wait_ms"] is not None], [p["exit_queue_wait_ms"] for p in m3p if p["exit_queue_wait_ms"] is not None]
        per_sym[s] = {"med_min_l5_usd": _r(med_l5, 2), "p10_min_l5_usd": _r(p10_l5, 2), "l5_to_clip_tier2000": _r(med_l5 / CLIP_TIER2000_USD, 2),
                      "l5_lt_5000_alert": bool(med_l5 < L5_ALERT_USD), "trades": len(m5p), "trades_per_h": _r(len(m5p) / up_h),
                      "med_exit_qwait_ms": _r(float(statistics.median(qw5)), 2) if qw5 else 0.0,
                      "e2_mtm_usd": usd_e8(sum(p["net_e8"] - p["e2_slip_e8"] for p in m5p)), "open_upnl_usd": usd_e8(sum(p["open_upnl_e8"] for p in m5p)),
                      "m3_trades": len(m3p), "m3_trades_per_h": _r(len(m3p) / up_h), "m3_med_exit_qwait_ms": _r(float(statistics.median(qw3)), 2) if qw3 else 0.0,
                      "m3_e2_mtm_usd": usd_e8(sum(p["net_e8"] - p["e2_slip_e8"] for p in m3p)), "m3_open_upnl_usd": usd_e8(sum(p["open_upnl_e8"] for p in m3p))}

    u_geom: dict[str, Any] = {}
    for uname, syms in UNIVERSES:
        n, common = len(syms), sorted(set.intersection(*(set(rets_1h[s]) for s in syms)))
        mat = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]; pairs: list[float] = []
        for i in range(n):
            xi = [rets_1h[syms[i]][h] for h in common]; mxi = math.fsum(xi) / len(xi); sxx = math.fsum((v - mxi) ** 2 for v in xi)
            for j in range(i + 1, n):
                yj = [rets_1h[syms[j]][h] for h in common]; myj = math.fsum(yj) / len(yj); syy = math.fsum((v - myj) ** 2 for v in yj)
                sxy = math.fsum((a - mxi) * (b - myj) for a, b in zip(xi, yj))
                rho = max(-1.0, min(1.0, sxy / math.sqrt(sxx * syy))) if (sxx > 1e-18 and syy > 1e-18) else 0.0
                mat[i][j] = mat[j][i] = rho; pairs.append(rho)
        mean_rho = math.fsum(pairs) / len(pairs); neff_p = n / max(1e-12, 1.0 + (n - 1.0) * mean_rho); eigs = _jacobi_eigs(mat); neff_e = _neff_eigen(eigs)
        if not (1.0 - 1e-9 <= neff_p <= n + 1e-9 and 1.0 - 1e-9 <= neff_e <= n + 1e-9):
            raise AssertionError(f"N_eff bounds violated for {uname}: pair={neff_p}, eigen={neff_e}, N={n}")
        alerts = [s for s in syms if per_sym[s]["l5_lt_5000_alert"]]
        u_geom[uname] = {"n_symbols": n, "symbols": list(syms), "common_1h_bars": len(common), "mean_pairwise_corr": _r(mean_rho),
                         "corr_matrix": {"n_pairs": len(pairs), "min": _r(min(pairs)), "median": _r(float(statistics.median(pairs))),
                                         "max": _r(max(pairs)), "mean": _r(mean_rho), "top_eigenvalues": [_r(v, 5) for v in eigs[:5]]},
                         "n_eff_pairwise": _r(neff_p), "n_eff_eigen": _r(neff_e), "l5_alerts_count": len(alerts), "l5_alert_symbols": alerts}

    m3_all = [p for a in ("M3Ref", "M3CycleV2") for t in REAL_TIERS for p in by_pt[(a, t)]]
    m5_all = [p for a in ("M5HeavyRef", "M5HeavyCycleV2") for t in REAL_TIERS for p in by_pt[(a, t)]]
    m3_n, m3_e2 = len(m3_all), sum(p["net_e8"] - p["e2_slip_e8"] for p in m3_all)
    m3_drop, m5_add = [p for p in m3_all if p["symbol"] in M3_DROP_SYMS], [p for p in m5_all if p["symbol"] in M3_ADD_SYMS]
    st_dn = len(m5_add) - len(m3_drop); st_de2 = sum(p["net_e8"] - p["e2_slip_e8"] for p in m5_add) - sum(p["net_e8"] - p["e2_slip_e8"] for p in m3_drop)
    st_post_n, st_post_e2 = m3_n + st_dn, m3_e2 + st_de2
    static_proxy = {"m3_11_baseline_trades": m3_n, "m3_11_baseline_tr_per_h": _r(m3_n / up_h), "m3_11_baseline_e2_mtm_usd": usd_e8(m3_e2),
                    "dropped_ada_xlm_trades": len(m3_drop), "dropped_ada_xlm_e2_usd": usd_e8(sum(p["net_e8"] - p["e2_slip_e8"] for p in m3_drop)),
                    "added_ltc_hbar_trades": len(m5_add), "added_ltc_hbar_e2_usd": usd_e8(sum(p["net_e8"] - p["e2_slip_e8"] for p in m5_add)),
                    "dTrades": st_dn, "dTr_per_h": _r(st_dn / up_h), "dPct": _r(100.0 * st_dn / max(m3_n, 1)),
                    "dE2_MTM_usd": usd_e8(st_de2), "post_trades_per_h": _r(st_post_n / up_h), "post_e2_mtm_usd": usd_e8(st_post_e2)}

    sc_m = sc_b = sc_blh = sc_bc = sc_a = sc_e2 = 0; sc_pairs: dict[str, Any] = {}
    for m3a, m5a in (("M3Ref", "M5HeavyRef"), ("M3CycleV2", "M5HeavyCycleV2")):
        for t in REAL_TIERS:
            merged = [p for p in by_pt[(m3a, t)] if p["symbol"] not in M3_DROP_SYMS] + [p for p in by_pt[(m5a, t)] if p["symbol"] in M3_ADD_SYMS]
            sim = simulate_cap_causal(merged, max_per_side=MAX_SLOTS_PER_SIDE, max_total=MAX_OPEN_SLOTS, eof_ts_ns=eof_ts)
            blh = sum(sim["blocked_by_symbol"].get(s, 0) for s in M3_ADD_SYMS); bcore = sim["trades_blocked"] - blh
            sc_m += sim["total_entries"]; sc_b += sim["trades_blocked"]; sc_blh += blh; sc_bc += bcore; sc_a += sim["admitted_entries"]; sc_e2 += sim["cap_e2_e8"]
            sc_pairs[f"{m3a}+{m5a}|{t}"] = {"merged_entries": sim["total_entries"], "blocked": sim["trades_blocked"], "blocked_ltc_hbar": blh, "blocked_m3_core": bcore, "cap_e2_usd": sim["cap_e2_usd"]}
    slot_proxy = {"merged_entries": sc_m, "blocked_by_slot_cap": sc_b, "blocked_ltc_hbar": sc_blh, "blocked_m3_core": sc_bc, "admitted_trades": sc_a,
                  "dTrades_vs_m3_11": sc_a - m3_n, "dTr_per_h_vs_m3_11": _r((sc_a - m3_n) / up_h), "dE2_MTM_usd_vs_m3_11": usd_e8(sc_e2 - m3_e2),
                  "post_trades_per_h": _r(sc_a / up_h), "post_e2_mtm_usd": usd_e8(sc_e2), "static_minus_slot_constrained_e2_usd": usd_e8(st_post_e2 - sc_e2), "by_arm_tier_pair": sc_pairs}

    m5_n, m5_e2 = len(m5_all), sum(p["net_e8"] - p["e2_slip_e8"] for p in m5_all)
    m5_cl = [p for p in m5_all if p["symbol"] not in M5_DROP_SYMS]; m5c_n, m5c_e2 = len(m5_cl), sum(p["net_e8"] - p["e2_slip_e8"] for p in m5_cl)
    if u_geom["M5_L5Clean"]["l5_alerts_count"] != 0: raise AssertionError("M5_L5Clean must have l5_alerts_count == 0")
    m5_l5clean = {"l5_alerts_count": 0, "n_eff_pairwise": u_geom["M5_L5Clean"]["n_eff_pairwise"], "n_eff_eigen": u_geom["M5_L5Clean"]["n_eff_eigen"],
                  "trades": m5c_n, "trades_per_h": _r(m5c_n / up_h), "e2_mtm_usd": usd_e8(m5c_e2), "delta_vs_m5_17_trades": m5c_n - m5_n, "delta_vs_m5_17_e2_usd": usd_e8(m5c_e2 - m5_e2)}
    return {"per_symbol_m5_17": per_sym, "universes_geometry": u_geom, "m3_opt11_static_proxy": static_proxy, "m3_opt11_slot_constrained_proxy": slot_proxy, "m5_l5clean_audit": m5_l5clean,
            "model_proxy_caveat": "[MODEL_PROXY] LTCUSDT/HBARUSDT entries were sourced from M5 (competing against 17 pairs, higher slot pressure than an 11-pair pool); merged playback and M5_L5Clean static exclusion are timestamp-level proxies and do NOT replace raw L2 FIFO replay (4-8 ene) or the 432h blind cut."}

def run_mod_cap4_and_universe_slots(vault_dir: Path) -> dict[str, Any]:
    """Run Core_Cap4 causal simulator (Block 1) & Ex-Ante Universe Swap Rigor Audit (Block 2)."""
    data = _load_market_and_vault(Path(vault_dir))
    by_pt, pts, close_m, start_ts, eof_ts, n_h = data["by_pt"], data["pts"], data["close_m"], data["start_ts"], data["eof_ts"], data["n_hours"]
    cap5_blk = cap5_max_abs = 0; c4_res, timelines, pk_b, pk_4, by_port_pub = {}, {}, {}, {}, {}
    for arm in CLEAN_ARMS:
        for tier in REAL_TIERS:
            k, plist = (arm, tier), by_pt[(arm, tier)]
            c5 = simulate_cap_causal(plist, max_per_side=MAX_SLOTS_PER_SIDE, max_total=MAX_OPEN_SLOTS, eof_ts_ns=eof_ts, start_ts_ns=start_ts, n_hours=n_h)
            cap5_blk += c5["trades_blocked"]; cap5_max_abs = max(cap5_max_abs, abs(c5["delta_e2_e8"]))
            c4 = simulate_cap_causal(plist, max_per_side=CAP4_SLOTS_PER_SIDE, max_total=CAP4_OPEN_SLOTS, eof_ts_ns=eof_ts, start_ts_ns=start_ts, n_hours=n_h)
            c4_res[k], adm_set = c4, set(c4["admitted_trade_ids"])
            pk_b[k], pk_4[k] = _peak_same_side_upnl_e8(plist, pts, close_m), _peak_same_side_upnl_e8([p for p in plist if p["trade_id"] in adm_set], pts, close_m)
            tl = _concurrency_timeline(plist, start_ts, eof_ts); timelines[f"{arm}|{tier}"] = tl; red_e8 = abs(pk_b[k]) - abs(pk_4[k])
            by_port_pub[f"{arm}|{tier}"] = {**{f: c4[f] for f in c4 if f not in ("admitted_trade_ids", "hourly_delta_e2_e8")},
                                            "peak_same_side_upnl_baseline_usd": usd_e8(pk_b[k]), "peak_same_side_upnl_cap4_usd": usd_e8(pk_4[k]),
                                            "peak_same_side_upnl_reduction_usd": usd_e8(red_e8), "peak_same_side_upnl_reduction_pct": _r(100.0 * red_e8 / max(abs(pk_b[k]), 1)),
                                            "peak_same_side_pct_w0_baseline": _r(100.0 * pk_b[k] / TIER_W0_E8[tier]), "peak_same_side_pct_w0_cap4": _r(100.0 * pk_4[k] / TIER_W0_E8[tier]), "concurrency_timeline": tl}
    by_arm = {a: _agg_cap4([(a, t) for t in REAL_TIERS], c4_res, pk_b, pk_4, n_h) for a in CLEAN_ARMS}
    by_fam = {"M3": _agg_cap4([(a, t) for a in ("M3Ref", "M3CycleV2") for t in REAL_TIERS], c4_res, pk_b, pk_4, n_h),
              "M5": _agg_cap4([(a, t) for a in ("M5HeavyRef", "M5HeavyCycleV2") for t in REAL_TIERS], c4_res, pk_b, pk_4, n_h),
              "M3M5": _agg_cap4([(a, t) for a in CLEAN_ARMS for t in REAL_TIERS], c4_res, pk_b, pk_4, n_h)}
    by_scale = {"Small": _agg_cap4([(a, t) for a in CLEAN_ARMS for t in REAL_TIERS if t in SMALL_TIERS], c4_res, pk_b, pk_4, n_h),
                "Large": _agg_cap4([(a, t) for a in CLEAN_ARMS for t in REAL_TIERS if t in LARGE_TIERS], c4_res, pk_b, pk_4, n_h)}
    margin_slot_pct = 100.0 * (CLIP_NUM / CLIP_DEN) / LEVERAGE_X; tail_b, tail_4 = -MAX_SLOTS_PER_SIDE * margin_slot_pct, -CAP4_SLOTS_PER_SIDE * margin_slot_pct
    cap4_block = {
        "baseline_cap5_identity_check": {"total_trades_blocked": cap5_blk, "max_abs_delta_e2_e8": cap5_max_abs, "identity_pass": bool(cap5_blk == 0 and cap5_max_abs == 0)},
        "concurrency_timelines_summary": {"max_same_side_observed": max(v["max_same_side"] for v in timelines.values()), "max_total_observed": max(v["max_total"] for v in timelines.values()),
                                          "mean_pct_time_same_side_ge_4": _r(sum(v["pct_time_same_side_ge_4"] for v in timelines.values()) / len(timelines)),
                                          "mean_pct_time_same_side_eq_5": _r(sum(v["pct_time_same_side_eq_5"] for v in timelines.values()) / len(timelines)),
                                          "mean_pct_time_total_ge_8": _r(sum(v["pct_time_total_ge_8"] for v in timelines.values()) / len(timelines))},
        "by_portfolio_16": by_port_pub, "by_arm": by_arm, "by_family": by_fam, "by_scale": by_scale,
        "passes_tp_sac_le_4pct": by_fam["M3M5"]["passes_tp_sac_le_4pct"], "passes_tp_sac_le_4pct_by_family": {k: v["passes_tp_sac_le_4pct"] for k, v in by_fam.items()},
        "theoretical_unilateral_tail": {"margin_per_slot_pct_wop": _r(margin_slot_pct), "baseline_5slots_pct_wop": _r(tail_b), "cap4_4slots_pct_wop": _r(tail_4),
                                        "reduction_pp_wop": _r(tail_b - tail_4), "relative_reduction_pct": _r(100.0 * (abs(tail_b) - abs(tail_4)) / abs(tail_b))},
        "model_proxy_caveat": "[MODEL_PROXY] Core_Cap4 replays realized entry/exit timestamps causally (dynamically reflecting blocked slots) and does NOT replace raw L2 FIFO replay (4-8 ene) or the 432h blind cut.",
    }
    return sanitize_json({"module": "mod_cap4_and_universe_slots", "epistemic_tags": ["[EMPIRICAL_REAL_177H]", "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"],
                          "integrity": data["integrity"], "cap4_slot_contention_sim": cap4_block, "universe_rigor_audit": _compute_universe_audit(data)})
__all__ = ["run_mod_cap4_and_universe_slots", "simulate_cap_causal"]
