"""Wave 1 Agent 2 — 188h YE2026 Frozen-6 Parity, Longitudinal 2026, Pruning Quadrant OOW & Core_Cap4 (K = 0)."""
from __future__ import annotations

import bisect, json, math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from . import (
    CAP4_OPEN_SLOTS, CAP4_SLOTS_PER_SIDE, CLIP_DEN, CLIP_NUM, DEFAULT_PATHS, E8, HOUR_NS, LEVERAGE_X, M5_17_SYMS,
    MAX_OPEN_SLOTS, MAX_SLOTS_PER_SIDE, NS_PER_SEC, REAL_TIERS, T_CRIT_V4, TIER_W0_E8, TP_SAC_MAX_PCT,
    TS177_DEFAULT_NS, eval_h43_09_l5_e2, sanitize_json, usd_e8,
)

__all__ = ["run_mod_ye2026_pruning_and_leaders", "simulate_cap_causal"]

CLEAN_ARM_DIRS = (("M3Ref", "M3_Ref"), ("M3CycleV2", "M3_CycleV2"), ("M5HeavyRef", "M5_Heavy_Ref"), ("M5HeavyCycleV2", "M5_Heavy_CycleV2"))
CLEAN_ARMS = tuple(a for a, _ in CLEAN_ARM_DIRS)
CLEAN_ARM_SET, REAL_TIER_SET, M5_17_SET = frozenset(CLEAN_ARMS), frozenset(REAL_TIERS), frozenset(M5_17_SYMS)
SMALL_TIERS, LARGE_TIERS = frozenset(("Tier100", "Tier200")), frozenset(("Tier1000", "Tier2000"))
QUAD_ARMS, MAKER_TAKER_SPLIT_BPS, L2A_MAE_THRESH_BPS = (("M3", "M3Ref"), ("M5", "M5HeavyRef")), 3.75, 944.5
OPT1_VARIANTS = (("OPT1_STATIC_HWM_OPW", "OPT1_STATIC_HWM_OPW"), ("OPT1_STATIC_HWM_MTM", "OPT1_STATIC_HWM_MTM"), ("V15_FLAT_HWM_OPW", "FLAT_V15_HWM_OPW"))
CD_SUM_KEYS = (
    "l2b_triggers_cnt", "l2b_triggers_pre_177h", "l2b_triggers_oow_188h", "reentries_blocked", "closed_blocked", "open_blocked",
    "reentries_blocked_pre_177h", "reentries_blocked_oow_188h", "l2a_chains_avoided", "l2a_chains_avoided_pre_177h", "l2a_chains_avoided_oow_188h",
    "tp_wins_blocked", "tp_wins_blocked_pre_177h", "tp_wins_blocked_oow_188h", "tp_wins_total",
    "delta_vs_q2_e2_e8", "delta_vs_q2_e2_pre_177h_e8", "delta_vs_q2_e2_oow_188h_e8", "q2_cd_e2_slip_e8", "on_q1_actual_delta_e2_e8",
)

def _si(val: Any, default: int = 0) -> int:
    if val is None or isinstance(val, bool): return default
    try: return int(val)
    except (TypeError, ValueError): return default

def _sf(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool): return default
    try: num = float(val)
    except (TypeError, ValueError): return default
    return num if math.isfinite(num) else default

def _r(val: Any, digits: int = 4) -> float: return round(_sf(val), digits)
def _iso(ts_ns: int) -> str: return "" if ts_ns <= 0 else datetime.fromtimestamp(ts_ns / NS_PER_SEC, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
def _load_json(path: Path | None) -> dict[str, Any] | None: return json.loads(Path(path).read_text(encoding="utf-8")) if (path and Path(path).is_file()) else None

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
    if not (n := len(vals)): return {"n_hours": 0, "lag": 0, "sum_usd": 0.0, "mean_usd": 0.0, "se_hac": 0.0, "t_nw6": 0.0, "p_two_sided": 1.0, "passes_t_crit_v4": False}
    total = math.fsum(vals); mu = total / n; res = [x - mu for x in vals]; el = max(0, min(int(lag), n - 1))
    lrv = math.fsum(v * v for v in res) / n + sum(2.0 * (1.0 - k / (el + 1.0)) * (math.fsum(res[t] * res[t - k] for t in range(k, n)) / n) for k in range(1, el + 1))
    se = math.sqrt(max(lrv, 0.0)) / math.sqrt(n); t_stat = (mu / se) if se > 1e-15 else 0.0
    return {"n_hours": n, "lag": el, "sum_usd": _r(total), "mean_usd": _r(mu, 6), "se_hac": _r(se, 6), "t_nw6": _r(t_stat), "p_two_sided": _r(math.erfc(abs(t_stat) / math.sqrt(2.0)), 6), "passes_t_crit_v4": bool(abs(t_stat) >= T_CRIT_V4)}

def simulate_cap_causal(positions: list[dict[str, Any]], *, max_per_side: int = CAP4_SLOTS_PER_SIDE, max_total: int = CAP4_OPEN_SLOTS, eof_ts_ns: int = 0, start_ts_ns: int = 0, n_hours: int = 0) -> dict[str, Any]:
    """Deterministic causal slot-contention simulator enforcing max_per_side & max_total."""
    if max_per_side < 0 or max_total < 0: raise ValueError("Cap limits must be non-negative")
    norm = sorted(((_si(p["entry_ts_ns"]), _si(p["end_ts_ns"]) if p.get("end_ts_ns") is not None else ((int(eof_ts_ns) + 1) if (bool(p.get("is_open", False)) and eof_ts_ns > 0) else (_si(p["entry_ts_ns"]) + 1)), p["trade_id"], str(p.get("symbol") or ""), p) for p in positions), key=lambda x: (x[0], x[1], x[2], x[3]))
    if n_hours > 0 and start_ts_ns > 0: h_base, hourly = int(start_ts_ns), [0] * int(n_hours)
    elif norm:
        h_base = int(start_ts_ns) if start_ts_ns > 0 else norm[0][0]
        h_end = max(int(eof_ts_ns), max((min(x[1], int(eof_ts_ns)) if eof_ts_ns > 0 else x[1]) for x in norm))
        hourly = [0] * min(10_000, max(1, int((h_end - h_base) // HOUR_NS) + 1))
    else: h_base, hourly = 0, ([0] * int(n_hours) if n_hours > 0 else [])
    active: list[tuple[int, str]] = []; max_l = max_s = max_side = max_tot = tp_tot = tp_blk = n10_tot = n10_av = base_e2 = cap_e2 = 0
    blk_side, blk_sym, adm_ids, blk_ids = {"Long": 0, "Short": 0}, {}, [], []
    for ets, end_ts, tid, sym, p in norm:
        side, is_open, net_e8 = str(p["side"]), bool(p.get("is_open", False)), _si(p["net_e8"]); e2_e8 = net_e8 - _si(p.get("e2_slip_e8", 0))
        is_tp = bool(p["is_tp_win"]) if "is_tp_win" in p else ((not is_open) and net_e8 > 0)
        is_n10 = bool(p["is_near10"]) if "is_near10" in p else (abs(_sf(p.get("mae_bps"))) >= L2A_MAE_THRESH_BPS)
        base_e2 += e2_e8; tp_tot += int(is_tp); n10_tot += int(is_n10); active = [a for a in active if a[0] > ets]
        nl = sum(1 for a in active if a[1] == "Long"); ns = len(active) - nl; n_same, n_tot = (nl if side == "Long" else ns), len(active)
        if n_same >= max_per_side or n_tot >= max_total:
            blk_side[side] = blk_side.get(side, 0) + 1; blk_sym[sym] = blk_sym.get(sym, 0) + 1; blk_ids.append(tid); tp_blk += int(is_tp); n10_av += int(is_n10)
            if hourly: hourly[max(0, min(len(hourly) - 1, ((min(end_ts, int(eof_ts_ns)) if eof_ts_ns > 0 else end_ts) - h_base) // HOUR_NS))] -= e2_e8
        else:
            active.append((end_ts, side)); new_l, new_s, new_tot = nl + int(side == "Long"), ns + int(side == "Short"), n_tot + 1; new_same = new_l if side == "Long" else new_s
            if new_same > max_per_side or new_tot > max_total: raise AssertionError(f"Slot cap violated: {new_same}/{max_per_side}, {new_tot}/{max_total}")
            max_l, max_s, max_side, max_tot = max(max_l, new_l), max(max_s, new_s), max(max_side, new_same), max(max_tot, new_tot); cap_e2 += e2_e8; adm_ids.append(tid)
    tot_n, blk_n, delta_e2, tp_sac = len(norm), len(blk_ids), cap_e2 - base_e2, _r(100.0 * tp_blk / max(tp_tot, 1))
    return {"max_per_side": int(max_per_side), "max_total": int(max_total), "total_entries": tot_n, "admitted_entries": len(adm_ids), "trades_blocked": blk_n, "blocked_pct": _r(100.0 * blk_n / max(tot_n, 1)),
            "max_observed_long": max_l, "max_observed_short": max_s, "max_observed_same_side": max_side, "max_observed_total": max_tot, "tp_wins_total": tp_tot, "tp_wins_blocked": tp_blk,
            "tp_sac_pct": tp_sac, "passes_tp_sac_le_4pct": bool(tp_sac <= TP_SAC_MAX_PCT), "baseline_e2_e8": base_e2, "cap_e2_e8": cap_e2, "delta_e2_e8": delta_e2, "baseline_e2_usd": usd_e8(base_e2),
            "cap_e2_usd": usd_e8(cap_e2), "delta_e2_usd": usd_e8(delta_e2), "near10_total": n10_tot, "near10_avoided": n10_av, "blocked_by_side": blk_side, "blocked_by_symbol": dict(sorted(blk_sym.items())),
            "admitted_trade_ids": adm_ids, "blocked_trade_ids": blk_ids, "hourly_delta_e2_e8": hourly}

def _concurrency_timeline(positions: list[dict[str, Any]], start_ts: int, eof_ts: int) -> dict[str, Any]:
    evs = sorted([(p["entry_ts_ns"], 1, p["side"]) for p in positions] + [(min(p["end_ts_ns"], eof_ts), -1, p["side"]) for p in positions], key=lambda e: (e[0], e[1]))
    nl = ns = max_l = max_s = max_side = max_t = ge4 = eq5 = tge8 = 0; prev, span = start_ts, max(1, eof_ts - start_ts)
    for ts, d, side in evs:
        if (cl := max(start_ts, min(eof_ts, ts))) > prev:
            dt = cl - prev; ge4 += dt if max(nl, ns) >= 4 else 0; eq5 += dt if max(nl, ns) >= 5 else 0; tge8 += dt if nl + ns >= 8 else 0; prev = cl
        nl, ns = (max(0, nl + d), ns) if side == "Long" else (nl, max(0, ns + d)); max_l, max_s, max_side, max_t = max(max_l, nl), max(max_s, ns), max(max_side, nl, ns), max(max_t, nl + ns)
    if eof_ts > prev: dt = eof_ts - prev; ge4 += dt if max(nl, ns) >= 4 else 0; eq5 += dt if max(nl, ns) >= 5 else 0; tge8 += dt if nl + ns >= 8 else 0
    return {"max_n_long": max_l, "max_n_short": max_s, "max_same_side": max_side, "max_total": max_t, "pct_time_same_side_ge_4": _r(100.0 * ge4 / span), "pct_time_same_side_eq_5": _r(100.0 * eq5 / span), "pct_time_total_ge_8": _r(100.0 * tge8 / span)}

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

def _load_clean_vault(vault_dir: Path) -> dict[str, Any]:
    vdir = Path(vault_dir); latest = json.loads((vdir / "latest_state.json").read_text(encoding="utf-8"))
    trunc_tot = mid_tot = closed_cnt = open_cnt = 0; pts: list[int] = []; mc = [0, 0]
    close_m, bid_l5, ask_l5 = {s: [] for s in M5_17_SYMS}, {s: [] for s in M5_17_SYMS}, {s: [] for s in M5_17_SYMS}
    for rec in _stream_jsonl_safe(vdir / "market_1m.jsonl", mc):
        pts.append(_si(rec.get("ts_ns"))); rmap = {x.get("symbol"): x for x in (rec.get("symbols") or ()) if x.get("symbol") in M5_17_SET}
        for sym in M5_17_SYMS: x = rmap.get(sym); close_m[sym].append(_si(x.get("close_mid_e8")) if x else 0); bid_l5[sym].append(_si(x.get("min_bid_l5_e8")) if x else 0); ask_l5[sym].append(_si(x.get("min_ask_l5_e8")) if x else 0)
    trunc_tot += mc[0]; mid_tot += mc[1]; eof_ts, start_ts = max(_si(latest.get("ts_ns")), pts[-1] if pts else 0), (pts[0] if pts else _si(latest.get("ts_ns")))
    max_drift = max([abs(_si(latest.get("global_max_abs_drift_e8")))] + [abs(_si(sn.get("max_abs_drift_e8"))) for sn in (latest.get("snapshots") or ()) if sn.get("arm") in CLEAN_ARM_SET and sn.get("tier") in REAL_TIER_SET])
    def _near_l5(sym: str, side: str, ts_ns: int) -> int:
        if not pts or sym not in bid_l5: return 0
        i = bisect.bisect_left(pts, ts_ns); b = 0 if i <= 0 else (len(pts) - 1 if i >= len(pts) else (i - 1 if (ts_ns - pts[i - 1]) <= (pts[i] - ts_ns) else i))
        return bid_l5[sym][b] if side == "Long" else ask_l5[sym][b]
    by_pt: dict[tuple[str, str], list[dict[str, Any]]] = {(a, t): [] for a in CLEAN_ARMS for t in REAL_TIERS}; pa_em: dict[tuple[str, str, int], str] = {}
    for arm, dname in CLEAN_ARM_DIRS:
        bb_n10: set[tuple[str, int]] = set(); ec, tc = [0, 0], [0, 0]
        for ev in _stream_jsonl_safe(vdir / dname / "events.jsonl", ec):
            if (t := str(ev.get("tier") or "")) not in REAL_TIER_SET: continue
            if ev.get("event_type") == "flight_blackbox_60s" and ev.get("trigger") == "near_liq_10pct": bb_n10.add((t, _si(ev.get("trade_id"))))
            elif ev.get("event_type") == "prune_action" and ev.get("rule") == "Emergency": pa_em[(arm, t, _si(ev.get("trade_id")))] = str(ev.get("action") or "")
        trunc_tot += ec[0]; mid_tot += ec[1]
        for tr in _stream_jsonl_safe(vdir / dname / "trades.jsonl", tc):
            if str(tr.get("arm") or arm) != arm or (tier := str(tr.get("tier") or "")) not in REAL_TIER_SET: continue
            net_e8 = _si(tr["net_e8"]); max_drift = max(max_drift, abs(_si(tr.get("drift_e8"))), abs(_si(tr["gross_e8"]) - _si(tr["fee_in_e8"]) - _si(tr["fee_out_e8"]) - _si(tr["funding_e8"]) - net_e8))
            sym, side, tid, qty_e8, cts, epx, er = str(tr["symbol"]), str(tr["side"]), _si(tr["trade_id"]), _si(tr["qty_e8"]), _si(tr["close_ts_ns"]), _si(tr["entry_px_e8"]), str(tr.get("exit_reason") or "")
            ets = _si(tr.get("first_fill_ts_ns")) or _si(tr.get("order_sent_ts_ns")) or _si(tr.get("signal_ts_ns"))
            ex_not = (_si(tr.get("exit_px_e8")) * qty_e8) // E8 or _si(tr.get("filled_notional_e8"))
            is_tkr = er in ("CycleFlushV2", "PruneEmergency") or (er == "PruneAntiStub" and _si(tr.get("fee_out_e8")) * 10_000.0 / max(ex_not, 1) > MAKER_TAKER_SPLIT_BPS)
            pos_l5 = [v for v in (_near_l5(sym, side, cts), _si(tr.get("exit_opp_l5_e8"))) if v > 0] if is_tkr else []
            slip_e8, mae = (eval_h43_09_l5_e2(ex_not, min(pos_l5))[2] if pos_l5 else 0), _sf(tr.get("mae_bps")); closed_cnt += 1
            by_pt[(arm, tier)].append({"arm": arm, "tier": tier, "symbol": sym, "side": side, "trade_id": tid, "is_open": False, "entry_ts_ns": ets, "end_ts_ns": cts, "qty_e8": qty_e8, "entry_px_e8": epx,
                                       "net_e8": net_e8, "e2_slip_e8": slip_e8, "exit_reason": er, "is_tp_win": net_e8 > 0, "is_tp_sv_win": er == "TakeProfitSv" and net_e8 > 0, "mae_bps": mae, "is_near10": abs(mae) >= L2A_MAE_THRESH_BPS or (tier, tid) in bb_n10})
        trunc_tot += tc[0]; mid_tot += tc[1]
        for op in latest.get("open_positions") or ():
            if str(op.get("arm") or "") != arm or (tier := str(op.get("tier") or "")) not in REAL_TIER_SET: continue
            tid, sym, side, upnl, mae = _si(op["trade_id"]), str(op["symbol"]), str(op["side"]), _si(op["upnl_e8"]), _sf(op.get("mae_bps")); open_cnt += 1
            by_pt[(arm, tier)].append({"arm": arm, "tier": tier, "symbol": sym, "side": side, "trade_id": tid, "is_open": True, "entry_ts_ns": _si(op["entry_ts_ns"]), "end_ts_ns": eof_ts + 1, "qty_e8": _si(op["qty_e8"]), "entry_px_e8": _si(op["entry_px_e8"]),
                                       "net_e8": upnl - _si(op.get("open_fee_e8")) - _si(op.get("open_fund_e8")), "e2_slip_e8": 0, "exit_reason": "", "is_tp_win": False, "is_tp_sv_win": False, "mae_bps": mae, "is_near10": abs(mae) >= L2A_MAE_THRESH_BPS or (tier, tid) in bb_n10})
    m4_leak = sum(1 for pl in by_pt.values() for p in pl if p["arm"].startswith("M4") or p["arm"] not in CLEAN_ARM_SET or p["tier"] not in REAL_TIER_SET or p["symbol"] not in M5_17_SET)
    if m4_leak != 0 or mid_tot != 0 or max_drift != 0: raise ValueError(f"Integrity failed: m4_leak={m4_leak}, corrupt_mid={mid_tot}, drift_e8={max_drift}")
    up_s = _si(latest.get("uptime_secs")); up_h = round(up_s / 3600.0, 4) if up_s > 0 else round(max(1, eof_ts - start_ts) / HOUR_NS, 4)
    return {"latest": latest, "by_pt": by_pt, "pa_em": pa_em, "pts": pts, "close_m": close_m, "start_ts": start_ts, "eof_ts": eof_ts, "n_hours": max(1, int((eof_ts - start_ts) // HOUR_NS) + 1),
            "integrity": {"m4_rows_excluded_assertion": m4_leak, "drift_e8": max_drift, "corrupt_mid": mid_tot, "truncated_tail_lines": trunc_tot, "uptime_h": up_h, "pulse_seq": _si(latest.get("pulse_seq")), "portfolios_loaded": len(by_pt), "closed_trades_loaded": closed_cnt, "open_positions_loaded": open_cnt}}

def _r1_pt(d: dict[str, Any]) -> dict[str, Any]:
    sc, ui, cond = (d.get("meta") or {}).get("sample_counts") or {}, (d.get("mod_d") or {}).get("unconditional_inference") or {}, (d.get("mod_d") or {}).get("conditional_rules_inference") or {}
    r10, tp8 = (ui.get("run_10_20") or {}).get("nw_e1") or {}, (ui.get("tp_p8") or {}).get("nw_e1") or {}
    cp = sum(1 for cell in cond.values() if isinstance(cell, dict) for r in cell.values() if isinstance(r, dict) and r.get("passes_stage1_prereg"))
    return {"dedup_n": _si(sc.get("dedup_physical_exact")), "run_10_20_bps": _r(r10.get("mean")), "run_10_20_t": _r(r10.get("t_stat")), "tp_p8_bps": _r(tp8.get("mean")), "tp_p8_t": _r(tp8.get("t_stat")), "cond_pass": cp}

def _frozen_6runners_parity(r1: dict[str, Any], r2: dict[str, Any], master: dict[str, Any], v15: dict[str, Any], opt1: dict[str, Any], m3m5: dict[str, Any]) -> dict[str, Any]:
    r1p, r1m, r1v = _r1_pt(r1), r1.get("meta") or {}, (r1.get("mod_d") or {}).get("verdict") or {}
    r1_b = {"dedup_n": r1p["dedup_n"], "raw_bg01": _si((r1m.get("sample_counts") or {}).get("raw_bg01_16arms")), "verdict_code": str(r1v.get("code") or ""), "cond_pass_count": r1p["cond_pass"], "drift_e8": _si(r1m.get("global_max_abs_drift_e8")), "run_10_20_e1_bps": r1p["run_10_20_bps"], "run_10_20_t_nw": r1p["run_10_20_t"], "tp_p8_e1_bps": r1p["tp_p8_bps"], "tp_p8_t_nw": r1p["tp_p8_t"]}
    r2m, r2a, r2e = r2.get("meta") or {}, r2.get("mod_a_telemetry_cert") or {}, r2.get("mod_e_stats_frontier") or {}; r2ev = r2e.get("epistemic_verdict") or {}
    r2_pass = sum(1 for cp in (r2e.get("causal_pairs") or ()) for tg in ("all_tiers", "small", "large") for sl in ("full", "ex_liq") if abs(_sf(((cp.get(tg) or {}).get(sl) or {}).get("t_nw"))) >= T_CRIT_V4)
    r2_b = {"cycles_global": _si((r2m.get("cycle_totals") or {}).get("global")), "cert_passed": _si(r2a.get("passed_count")), "cert_total": _si(r2a.get("total_checks")), "drift_e8": _si(r2m.get("global_max_abs_drift_e8")), "max_abs_t_nw_full": _r(r2ev.get("max_abs_t_nw_full")), "max_abs_t_nw_ex_liq": _r(r2ev.get("max_abs_t_nw_ex_liq")), "any_passes_t_crit": bool(r2ev.get("any_pair_passes_t_crit_full") or r2ev.get("any_pair_passes_t_crit_ex_liq") or r2ev.get("any_pair_passes_t_crit_ex_liq_emg") or r2_pass > 0)}
    mt17, mf = (master.get("mod_a_health_rss_t0") or {}).get("telemetry_17") or {}, master.get("mod_f_synthesis_stats") or {}; mev, mdm = mf.get("epistemic_verdict") or {}, mf.get("v44_decision_matrix") or {}
    m_pass, m_cp, m_ct = sum(1 for p in (mf.get("global_inference_pairs") or ()) if p.get("passes_t_crit_lag6") or abs(_sf(p.get("t_nw_auto"))) >= T_CRIT_V4), _si(mt17.get("passed_count")), _si(mt17.get("total_checks"))
    master_b = {"cert_passed": m_cp, "cert_total": m_ct, "cert_17_of_17": bool(m_cp == 17 and m_ct == 17 and mt17.get("overall_pass")), "drift_e8": _si((master.get("meta") or {}).get("global_max_abs_drift_e8")), "pairs_passing_t_crit": m_pass, "max_abs_t_nw6": _r(mev.get("max_abs_t_nw_lag6")), "max_abs_t_nw_auto": _r(mev.get("max_abs_t_nw_auto")), "r1_status": str((mdm.get("R1_WIN_CEILINGS") or {}).get("status") or ""), "r4_status": str((mdm.get("R4_PA01_QUEUE_ABORTS") or {}).get("status") or ""), "r5_status": str((mdm.get("R5_ZOMBIES_BZ02_F15") or {}).get("status") or "")}
    vsa, vmv, vev = v15.get("snapshot_audit") or {}, (v15.get("snapshot_audit") or {}).get("manual_v15_parity_1to1") or {}, (v15.get("benchmarks_and_stats") or {}).get("epistemic_verdict") or {}
    v15_dr = max(_si(vsa.get("global_max_abs_drift_e8")), _si((v15.get("simulations_e8") or {}).get("global_max_abs_drift_e8")))
    v15_b = {"drift_e8": v15_dr, "manual_parity_12_of_12": bool(vmv.get("all_12_exact_zero_diff")) and _si(vmv.get("max_abs_diff_e8")) == 0, "manual_max_abs_diff_e8": _si(vmv.get("max_abs_diff_e8")), "any_passes_t_crit": bool(vev.get("any_diff_passes_t_crit")), "max_abs_t_nw6": _r(vev.get("max_abs_t_nw6"))}
    oev, ogss = opt1.get("epistemic_verdict") or {}, (opt1.get("bootstrap_inference") or {}).get("global_significance_summary") or {}
    opt1_pass = sum(1 for du in ((opt1.get("bootstrap_inference") or {}).get("strategy_duels") or {}).values() for u in du.values() if isinstance(u, dict) for c in u.values() if isinstance(c, dict) and c.get("passes_t_crit_any"))
    opt1_b = {"drift_zero": bool(oev.get("all_drift_zero")), "parity_60_exact_zero": bool(oev.get("parity_60_exact_zero")), "all_e0_ge_e1_ge_e2": bool(oev.get("all_e0_ge_e1_ge_e2")), "cells_evaluated": _si(ogss.get("cells_evaluated")), "passing_t_crit": opt1_pass, "any_passes_t_crit": bool(oev.get("any_strategy_duel_passes_t_crit") or opt1_pass > 0), "max_abs_t_nw6": _r(ogss.get("max_abs_t_nw6")), "max_abs_t_nw12": _r(ogss.get("max_abs_t_nw12")), "max_abs_t_andrews": _r(ogss.get("max_abs_t_andrews"))}
    mlm, mss = m3m5.get("ledger_meta") or {}, (m3m5.get("stats") or {}).get("summary") or {}
    m3m5_pass = sum(1 for grp in ("bd_candidates", "prune_candidates") for cand in ((m3m5.get("stats") or {}).get(grp) or {}).values() if isinstance(cand, dict) for c in cand.values() if isinstance(c, dict) and c.get("passes_t_crit_344"))
    m3m5_b = {"drift_e8": _si(mlm.get("global_max_abs_drift_e8")), "corrupt_mid": _si(mlm.get("corrupt_mid_total")), "m4_excluded": _si(mlm.get("m4_rows_excluded_assertion")), "passing_t_crit": m3m5_pass, "any_passes_t_crit": bool(mss.get("any_passes_t_crit_344") or m3m5_pass > 0), "max_abs_t_nw6": _r(mss.get("max_abs_t_nw6")), "max_abs_t_andrews": _r(mss.get("max_abs_t_andrews"))}
    tot_pass = r1_b["cond_pass_count"] + r2_pass + m_pass + int(v15_b["any_passes_t_crit"]) + opt1_pass + m3m5_pass
    ok = bool(r1_b["drift_e8"] == 0 and r1_b["verdict_code"] == "FALSADO_CONFIRMA_F07" and r1_b["cond_pass_count"] == 0 and r2_b["drift_e8"] == 0 and not r2_b["any_passes_t_crit"] and master_b["cert_17_of_17"] and master_b["drift_e8"] == 0 and master_b["pairs_passing_t_crit"] == 0 and v15_b["drift_e8"] == 0 and v15_b["manual_parity_12_of_12"] and not v15_b["any_passes_t_crit"] and opt1_b["drift_zero"] and opt1_b["parity_60_exact_zero"] and opt1_b["all_e0_ge_e1_ge_e2"] and not opt1_b["any_passes_t_crit"] and m3m5_b["drift_e8"] == 0 and m3m5_b["corrupt_mid"] == 0 and m3m5_b["m4_excluded"] == 0 and not m3m5_b["any_passes_t_crit"] and tot_pass == 0)
    return {"r1_188h": r1_b, "r2_188h": r2_b, "master_188h": master_b, "v15_188h": v15_b, "opt1_188h": opt1_b, "m3m5_188h": m3m5_b, "all_6_frozen_parity_ok": ok, "total_passing_t_crit_across_6_runners": tot_pass, "t_crit_v4": T_CRIT_V4}

def _opt1_hwm_pt(d: dict[str, Any] | None) -> dict[str, Any] | None:
    if not d: return None
    fs = ((((d.get("e2_and_clean_universes") or {}).get("universes") or {}).get("Full") or {}).get("by_family_scale") or {}).get("ALL", {}).get("All", {})
    return {base: {ok: {"vl_usd": _r((row := fs.get(f"{base}__{sk}") or {}).get("vault_locked_usd")), "vl_surv_usd": _r(row.get("vl_surviving_after_liq_usd")), "min_eff_eq_pct": _r(row.get("min_effective_equity_pct_w0")), "decap_below_w0": _si(row.get("decap_deposits_below_w0"))} for ok, sk in OPT1_VARIANTS} for base in ("REF_PURE", "V2_NOCYCLE")}

def _m3m5_pt(d: dict[str, Any] | None) -> dict[str, Any] | None:
    if not d: return None
    st, iso = d.get("stats") or {}, (d.get("prune_and_iso") or {}).get("isolated_liquidation_real_115h") or {}
    pc, bc, zs = st.get("prune_candidates") or {}, st.get("bd_candidates") or {}, iso.get("real_115h_zero_sacrifice") or {}
    return {"liqs": _si(iso.get("liqs_total")), "near10": _si((iso.get("near10_census") or {}).get("near_liq_10pct_total")), "tp_sac_pct": _r(((zs.get("circuit_breaker") or {}).get("tp_sac_pct"))),
            "L2A_OFF_vs_ON_E2": {f: _r(((pc.get("L2A_OFF_vs_ON_E2") or {}).get(f"{f}_ALL") or {}).get("delta_usd")) for f in ("M3", "M5", "M3M5")},
            "L2B_OFF_vs_ON_E2": {f: _r(((pc.get("L2B_OFF_vs_ON_E2") or {}).get(f"{f}_ALL") or {}).get("delta_usd")) for f in ("M3", "M5", "M3M5")},
            "BD1": _r(((bc.get("BD1_FUNDING_COMP") or {}).get("M3M5_ALL") or {}).get("delta_base_usd")), "BD2": _r(((bc.get("BD2_TWO_STEP_ASYM") or {}).get("M3M5_ALL") or {}).get("delta_base_usd")),
            "BD3": _r(((bc.get("BD3_NEARMISS_TIEBREAK") or {}).get("M3M5_ALL") or {}).get("delta_base_usd")), "BD_COMBO_123": _r(((bc.get("BD_COMBO_123") or {}).get("M3M5_ALL") or {}).get("delta_base_usd")),
            "CTRL_SCAR": {"m3m5_usd": _r(((bc.get("CTRL_SCAR_MINUS2BP") or {}).get("M3M5_ALL") or {}).get("delta_base_usd")), "dedup_usd": _r(((bc.get("CTRL_SCAR_MINUS2BP") or {}).get("dedup_physical") or {}).get("delta_base_usd"))},
            "PostLiqCD_12h_tp_sac_pct": _r((((zs.get("post_liq_cooldown") or {}).get("12h") or {}).get("tp_sac_pct"))), "CB2_Liq_tp_sac_pct": _r(((zs.get("circuit_breaker") or {}).get("tp_sac_pct")))}

def _build_longitudinal_2026(latest: dict[str, Any], r1_188: dict[str, Any], master_188: dict[str, Any], opt1_188: dict[str, Any], m3m5_188: dict[str, Any], hpaths: dict[str, Path]) -> dict[str, Any]:
    r1_traj = {h: (_r1_pt(d) if d else None) for h, d in (("42h", _load_json(hpaths.get("r1_42h"))), ("63h", _load_json(hpaths.get("r1_63h"))), ("88h", _load_json(hpaths.get("r1_88h"))), ("112h", _load_json(hpaths.get("r1_112h"))), ("188h", r1_188))}
    r4_traj, r5_traj = {}, {}
    for h, md in (("42h", _load_json(hpaths.get("master_42h"))), ("63h", _load_json(hpaths.get("master_63h"))), ("88h", _load_json(hpaths.get("master_88h"))), ("112h", _load_json(hpaths.get("master_112h"))), ("188h", master_188)):
        if not md: r4_traj[h] = r5_traj[h] = None; continue
        d4, d5 = md.get("mod_d_pa01_queue_aborts") or {}, md.get("mod_e_zombies_bz02_r5") or {}
        ov, fa = (d4.get("pa01_overview_and_stratification") or {}).get("overall") or {}, d4.get("false_aborts_vs_adverse_selection_matrix") or {}
        r4_traj[h] = {"n_pa01": _si(ov.get("n")), "wf_mo15_bps": _r(ov.get("wf_mo_15s_mean_bps")), "e1_bps": _r((fa.get("overall") or {}).get("ev_e1_bps")), "relax_pass": len(((fa.get("summary_verdicts") or {}).get("passed_candidates")) or ())}
        rcp, bz0 = (d5.get("unified_zombie_population_no_censoring") or {}).get("right_censoring_proof") or {}, ((d5.get("bz02_breakeven_decay_counterfactual") or {}).get("counterfactual_grid") or {}).get("+0.0bp") or {}
        f15r = ((d5.get("r5_fondo15_one_to_one_simulation") or {}).get("combined_manual_plus_ref") or {}).get("rules") or {}
        r5_traj[h] = {"closed_ge8h": _si(rcp.get("ge8h_closed_cnt")), "open_ge8h": _si(rcp.get("ge8h_open_alive_cnt")), "bz02_rescued": _si(bz0.get("open_zombies_rescued_cnt")), "f15_gates_passed": sum(1 for rv in f15r.values() if isinstance(rv, dict) and rv.get("gate_pass"))}
    mdm = (master_188.get("mod_f_synthesis_stats") or {}).get("v44_decision_matrix") or {}
    sealed = (all(v and v["cond_pass"] == 0 for v in r1_traj.values()) and all(v and v["relax_pass"] == 0 for v in r4_traj.values()) and all(v and v["f15_gates_passed"] == 0 for v in r5_traj.values()) and all((mdm.get(k) or {}).get("status") == "SCAR_LOCK_FALSIFIED" for k in ("R1_WIN_CEILINGS", "R4_PA01_QUEUE_ABORTS", "R5_ZOMBIES_BZ02_F15")))
    scar = {"R1_BG01": {"status": "SCAR_LOCK_FALSIFIED", "trajectory": r1_traj}, "R4_PA01": {"status": "SCAR_LOCK_FALSIFIED", "trajectory": r4_traj}, "R5_BZ02_F15": {"status": "SCAR_LOCK_FALSIFIED", "trajectory": r5_traj}, "all_scar_locks_sealed": bool(sealed)}
    dl188 = ((opt1_188.get("bootstrap_inference") or {}).get("strategy_duels") or {}).get("V2_NOCYCLE_vs_REF_PURE") or {}
    duel_row = lambda d: {"delta_e2_usd": _r(d.get("delta_e2_usd")), "t_nw6": _r(d.get("t_nw6")), "t_nw12": _r(d.get("t_nw12")), "t_andrews": _r(d.get("t_andrews")), "boot_ci95_lo": _r((d.get("boot") or {}).get("ci95_lo")), "boot_ci95_hi": _r((d.get("boot") or {}).get("ci95_hi")), "p_gt_zero": _r((d.get("boot") or {}).get("p_gt_zero")), "passes_t_crit_any": bool(d.get("passes_t_crit_any")), "loso_worst_sym": str((d.get("loso") or {}).get("loso_worst_symbol") or ""), "loso_worst_usd": _r((d.get("loso") or {}).get("loso_worst_delta_usd"))}
    v2_vs_ref = {**{u: duel_row((dl188.get(u) or {}).get("ALL") or {}) for u in ("Full", "Ex-STRK", "Ex-THIN")}, **{f: duel_row((dl188.get("Full") or {}).get(f) or {}) for f in ("M3", "M5", "M4")}}
    sn_vc: dict[str, dict[str, int]] = defaultdict(dict)
    for sn in latest.get("snapshots") or (): sn_vc[str(sn["arm"])][str(sn["tier"])] = _si((sn.get("veto_breakdown") or {}).get("vol_cap"))
    vc_arms = {a: {"total": sum(sn_vc[a].values()), "by_tier": {t: sn_vc[a].get(t, 0) for t in REAL_TIERS}} for a in ("M3CycleV2", "M5HeavyCycleV2", "M4FortressV3")}
    attr = ((opt1_188.get("stress_regime_anatomy") or {}).get("reversal_90h_to_112h_and_volcap392") or {}).get("v2_nocycle_vs_ref_pure_attribution") or {}; abf = attr.get("by_family") or {}
    drag = {f: {"dAntiStub_e8": _si((ab := abf.get(f) or {}).get("antistub_hyper1200_direct", {}).get("total_e8")), "dAntiStub_usd": _r(ab.get("antistub_hyper1200_direct", {}).get("total_usd")), "volcap120_direct_e8": _si(ab.get("volcap120_direct", {}).get("total_e8")), "volcap120_direct_usd": _r(ab.get("volcap120_direct", {}).get("total_usd")), "slot_phase_residual_e8": _si(ab.get("slot_phase_residual", {}).get("total_e8")), "slot_phase_residual_usd": _r(ab.get("slot_phase_residual", {}).get("total_usd")), "total_v2_minus_ref_pure_e8": _si(ab.get("total_v2_minus_ref_pure", {}).get("total_e8")), "total_v2_minus_ref_pure_usd": _r(ab.get("total_v2_minus_ref_pure", {}).get("total_usd")), "identity_exact": bool(ab.get("identity_exact"))} for f in ("M3", "M5", "M4", "ALL")}
    m3_vcd0, m5_vcd0 = drag["M3"]["volcap120_direct_e8"] == 0, drag["M5"]["volcap120_direct_e8"] == 0
    redundancy = {"volcap120_vetoes": {**vc_arms, "m3_volcap_direct_zero": m3_vcd0, "m5_volcap_direct_zero": m5_vcd0}, "antistub_hyper1200_drag": {"identity_exact": bool(attr.get("identity_exact")), "identity_max_abs_diff_e8": _si(attr.get("identity_max_abs_diff_e8")), "by_family": drag}, "collapse_to_redundant_in_m3m5": bool(m3_vcd0 and m5_vcd0 and not v2_vs_ref["M3"]["passes_t_crit_any"] and not v2_vs_ref["M5"]["passes_t_crit_any"])}
    opt1_traj = {h: _opt1_hwm_pt(d) for h, d in (("112h", _load_json(hpaths.get("opt1_112h"))), ("137h", _load_json(hpaths.get("opt1_137h"))), ("166h", _load_json(hpaths.get("opt1_165h"))), ("177h", _load_json(hpaths.get("opt1_177h"))), ("188h", opt1_188))}
    m3m5_traj = {h: _m3m5_pt(d) for h, d in (("115h", _load_json(hpaths.get("m3m5_115h"))), ("137h", _load_json(hpaths.get("m3m5_137h"))), ("166h", _load_json(hpaths.get("m3m5_165h"))), ("177h", _load_json(hpaths.get("m3m5_177h"))), ("188h", m3m5_188))}
    return {"scar_lock_r1_r4_r5": scar, "v2_nocycle_vs_ref_pure_188h": v2_vs_ref, "redundancy_volcap_antistub": redundancy, "opt1_hwm_vs_mtm_vs_flat": {"at_188h": opt1_traj["188h"], "trajectory_5pt": opt1_traj}, "m3m5_defenses_trajectory": m3m5_traj}

def _oow_verdict(c: dict[str, Any]) -> str:
    if c["l2a_chains_avoided_oow_188h"] == 0 and c["reentries_blocked_oow_188h"] == 0: return "CONCENTRATED_100PCT_IN_PRIOR_3_UNI_CHAINS_ZERO_NEW_OOW_CHAINS" if c["l2a_chains_avoided_pre_177h"] > 0 else "ZERO_CHAINS_AND_ZERO_NEW_OOW_EVENTS"
    if c["l2a_chains_avoided_oow_188h"] == 0: return "CONCENTRATED_100PCT_IN_PRIOR_3_UNI_CHAINS_ZERO_NEW_OOW_CHAINS" if c["delta_vs_q2_e2_oow_188h_e8"] <= 0 else "ZERO_NEW_OOW_L2A_CHAINS_POSITIVE_OOW_NONCHAIN_DELTA"
    return "ADDED_NEW_OOW_VALUE" if c["delta_vs_q2_e2_oow_188h_e8"] > 0 else "OOW_CHAINS_DETECTED_NONPOSITIVE_DELTA"

def _build_pruning_quadrant_oow(data: dict[str, Any], v15: dict[str, Any], opt1: dict[str, Any], m3m5: dict[str, Any], ts177_ns: int) -> dict[str, Any]:
    bp24 = (((opt1.get("e2_and_clean_universes") or {}).get("universes") or {}).get("Full") or {}).get("by_portfolio_24") or {}
    l2a_cf = {(str(x["arm"]), str(x["tier"]), _si(x["trade_id"])): x for x in ((v15.get("counterfactual_autopsy") or {}).get("ref_l2a") or {}).get("legs") or ()}
    iso = (m3m5.get("prune_and_iso") or {}).get("isolated_liquidation_real_115h") or {}; zs = iso.get("real_115h_zero_sacrifice") or {}
    def _agg(rows: list[dict[str, Any]], vl_ok: bool = True) -> dict[str, Any]:
        e1, sl = sum(r["e1"] for r in rows), sum(r["sl"] for r in rows); vl, dc = (sum(r["vl"] for r in rows), sum(r["dc"] for r in rows)) if vl_ok else (None, None)
        return {"e1_mtm_net_e8": e1, "e1_mtm_usd": usd_e8(e1), "e1_e2_slip_e8": sl, "e2_slip_usd": usd_e8(sl), "e2_mtm_net_e8": e1 - sl, "e2_mtm_usd": usd_e8(e1 - sl), "vault_locked_e8": vl, "vl_usd": usd_e8(vl) if vl is not None else None, "decap_deposits_below_w0": dc}
    cells: dict[str, dict[str, list[dict[str, Any]]]] = {q: {"M3": [], "M5": []} for q in ("Q1", "Q2", "Q3", "Q4")}; v15_err = add_err = decap_tot = 0
    for fam, arm in QUAD_ARMS:
        for t in REAL_TIERS:
            p = bp24[f"{arm}|{t}"]
            r1, r3, r4 = ({"e1": _si(p[vk]["e1_mtm_net_e8"]), "sl": _si(p[vk]["e1_e2_slip_e8"]), "vl": _si(p[vk].get("vault_locked_e8")), "dc": _si(p[vk].get("decap_deposits_below_w0"))} for vk in ("REF_ACTUAL", "REF_NOVAULT__OPT1_STATIC_HWM_OPW", "REF_PURE__OPT1_STATIC_HWM_OPW"))
            d_e1, d_sl = r4["e1"] - r3["e1"], r3["sl"] - r4["sl"]; r2 = {"e1": r1["e1"] + d_e1, "sl": r1["sl"] - d_sl, "vl": 0, "dc": 0}
            v15_err = max(v15_err, abs(d_e1 - sum(_si(v["delta_vs_actual_e8"]) for k, v in l2a_cf.items() if k[0] == arm and k[1] == t)))
            add_err = max(add_err, abs((r4["e1"] - r1["e1"]) - ((r2["e1"] - r1["e1"]) + (r3["e1"] - r1["e1"]))), abs(((r4["e1"] - r4["sl"]) - (r1["e1"] - r1["sl"])) - (((r2["e1"] - r2["sl"]) - (r1["e1"] - r1["sl"])) + ((r3["e1"] - r3["sl"]) - (r1["e1"] - r1["sl"])))))
            decap_tot += r1["dc"] + r3["dc"] + r4["dc"]
            for qk, rr in (("Q1", r1), ("Q2", r2), ("Q3", r3), ("Q4", r4)): cells[qk][fam].append(rr)
    quad = {qk: {**{f: _agg(cells[qk][f], qk != "Q2") for f in ("M3", "M5")}, "M3M5": _agg(cells[qk]["M3"] + cells[qk]["M5"], qk != "Q2")} for qk in ("Q1", "Q2", "Q3", "Q4")}
    quad["Q4"]["post_liq_cd_and_cb2liq"] = {"liqs_m3m5": _si(iso.get("liqs_total")), "cb_2liq_tp_sac_pct": _r(((zs.get("circuit_breaker") or {}).get("tp_sac_pct"))), "post_liq_cd_12h_tp_sac_pct": _r((((zs.get("post_liq_cooldown") or {}).get("12h") or {}).get("tp_sac_pct"))), "all_zero_sacrifice": bool(zs.get("all_zero_sacrifice"))}
    by_pt, pa_em, cd_res, split_err_max = data["by_pt"], data["pa_em"], {}, 0
    for h in (12, 24):
        w_ns, fam_cd = h * HOUR_NS, {}
        for fam, arm in QUAD_ARMS:
            plist, l2b_ts = [p for t in REAL_TIERS for p in by_pt[(arm, t)]], defaultdict(list); t_pre = t_oow = 0
            for p in plist:
                if p["is_open"] or p["exit_reason"] != "PruneEmergency": continue
                k = (arm, p["tier"], p["trade_id"])
                if pa_em.get(k) == "chronic_taker_close" or (k not in pa_em and p["mae_bps"] < L2A_MAE_THRESH_BPS):
                    l2b_ts[(p["tier"], p["symbol"], p["side"])].append(p["end_ts_ns"]); t_pre, t_oow = (t_pre + 1, t_oow) if p["end_ts_ns"] <= ts177_ns else (t_pre, t_oow + 1)
            tp_tot = sum(1 for p in plist if p["is_tp_sv_win"]); blk_cl = blk_op = b_pre = b_oow = tp_pre = tp_oow = ch_pre = ch_oow = dq2_pre = dq2_oow = dq1 = blk_sl = 0; chains, oow_items = [], []
            for p in plist:
                if not (tsl := l2b_ts.get((p["tier"], p["symbol"], p["side"]))) or not (mts := [cts for cts in tsl if 0 < p["entry_ts_ns"] - cts <= w_ns]): continue
                en, is_oow, tk = p["entry_ts_ns"], p["entry_ts_ns"] > ts177_ns, (arm, p["tier"], p["trade_id"])
                e2_act, is_tp, is_ch = p["net_e8"] - p["e2_slip_e8"], p["is_tp_sv_win"], (not p["is_open"]) and (tk in l2a_cf)
                if p["is_open"]: blk_op += 1; d_item = -p["net_e8"]; dq1 -= p["net_e8"]
                elif is_ch:
                    blk_cl += 1; cf_e8 = _si(l2a_cf[tk]["cf_net_e8"]); d_item = -cf_e8; dq1 -= e2_act
                    chains.append({"arm": arm, "tier": tk[1], "trade_id": tk[2], "symbol": p["symbol"], "side": p["side"], "is_oow_188h": is_oow, "l2b_close_iso": _iso(max(mts)), "reentry_iso": _iso(en), "delay_h": _r((en - max(mts)) / HOUR_NS), "q1_actual_e2_usd": usd_e8(e2_act), "q2_cf_e2_usd": usd_e8(cf_e8)})
                else: blk_cl += 1; d_item = -e2_act; dq1 -= e2_act; blk_sl += p["e2_slip_e8"]
                if is_oow:
                    b_oow += 1; tp_oow += int(is_tp); ch_oow += int(is_ch); dq2_oow += d_item
                    oow_items.append({"arm": arm, "tier": tk[1], "trade_id": tk[2], "symbol": p["symbol"], "side": p["side"], "is_open": p["is_open"], "exit_reason": p["exit_reason"], "reentry_ts_ns": en, "reentry_iso": _iso(en), "l2b_close_iso": _iso(max(mts)), "delay_h": _r((en - max(mts)) / HOUR_NS), "is_l2a_chain": is_ch, "is_tp_win": is_tp, "delta_vs_q2_e2_e8": d_item, "delta_vs_q2_e2_usd": usd_e8(d_item)})
                else: b_pre += 1; tp_pre += int(is_tp); ch_pre += int(is_ch); dq2_pre += d_item
            dq2, tp_blk, blk_all = dq2_pre + dq2_oow, tp_pre + tp_oow, blk_cl + blk_op
            s_err = abs((dq2_pre + dq2_oow) - dq2) + abs((b_pre + b_oow) - blk_all) + abs((ch_pre + ch_oow) - len(chains)); split_err_max = max(split_err_max, s_err)
            q2_e2, q1_e2, q2_sl = quad["Q2"][fam]["e2_mtm_net_e8"], quad["Q1"][fam]["e2_mtm_net_e8"], max(0, quad["Q2"][fam]["e1_e2_slip_e8"] - blk_sl)
            row = {"l2b_triggers_cnt": t_pre + t_oow, "l2b_triggers_pre_177h": t_pre, "l2b_triggers_oow_188h": t_oow, "reentries_blocked": blk_all, "closed_blocked": blk_cl, "open_blocked": blk_op, "reentries_blocked_pre_177h": b_pre, "reentries_blocked_oow_188h": b_oow, "l2a_chains_avoided": len(chains), "l2a_chains_avoided_pre_177h": ch_pre, "l2a_chains_avoided_oow_188h": ch_oow, "l2a_chains_details": chains, "tp_wins_blocked": tp_blk, "tp_wins_blocked_pre_177h": tp_pre, "tp_wins_blocked_oow_188h": tp_oow, "tp_wins_total": tp_tot, "tp_sac_pct": _r(100.0 * tp_blk / max(tp_tot, 1)), "delta_vs_q2_e2_e8": dq2, "delta_vs_q2_e2_usd": usd_e8(dq2), "delta_vs_q2_e2_pre_177h_e8": dq2_pre, "delta_vs_q2_e2_pre_177h_usd": usd_e8(dq2_pre), "delta_vs_q2_e2_oow_188h_e8": dq2_oow, "delta_vs_q2_e2_oow_188h_usd": usd_e8(dq2_oow), "split_additivity_err_e8": s_err, "oow_blocked_items": oow_items, "delta_vs_q1_e2_e8": (q2_e2 + dq2) - q1_e2, "delta_vs_q1_e2_usd": usd_e8((q2_e2 + dq2) - q1_e2), "q2_cd_e2_slip_e8": q2_sl, "q2_cd_e2_mtm_e8": q2_e2 + dq2, "q2_cd_e2_mtm_usd": usd_e8(q2_e2 + dq2), "on_q1_actual_delta_e2_e8": dq1, "on_q1_actual_delta_e2_usd": usd_e8(dq1)}
            row["oow_verdict"] = _oow_verdict(row); fam_cd[fam] = row
        m3c, m5c = fam_cd["M3"], fam_cd["M5"]; sm = {k: m3c[k] + m5c[k] for k in CD_SUM_KEYS}; q2_a, q1_a = quad["Q2"]["M3M5"]["e2_mtm_net_e8"], quad["Q1"]["M3M5"]["e2_mtm_net_e8"]
        m_err = abs((sm["delta_vs_q2_e2_pre_177h_e8"] + sm["delta_vs_q2_e2_oow_188h_e8"]) - sm["delta_vs_q2_e2_e8"]); split_err_max = max(split_err_max, m_err)
        m_row = {**sm, "l2a_chains_details": m3c["l2a_chains_details"] + m5c["l2a_chains_details"], "tp_sac_pct": _r(100.0 * sm["tp_wins_blocked"] / max(sm["tp_wins_total"], 1)), "delta_vs_q2_e2_usd": usd_e8(sm["delta_vs_q2_e2_e8"]), "delta_vs_q2_e2_pre_177h_usd": usd_e8(sm["delta_vs_q2_e2_pre_177h_e8"]), "delta_vs_q2_e2_oow_188h_usd": usd_e8(sm["delta_vs_q2_e2_oow_188h_e8"]), "split_additivity_err_e8": m_err, "oow_blocked_items": m3c["oow_blocked_items"] + m5c["oow_blocked_items"], "delta_vs_q1_e2_e8": (q2_a + sm["delta_vs_q2_e2_e8"]) - q1_a, "delta_vs_q1_e2_usd": usd_e8((q2_a + sm["delta_vs_q2_e2_e8"]) - q1_a), "q2_cd_e2_mtm_e8": q2_a + sm["delta_vs_q2_e2_e8"], "q2_cd_e2_mtm_usd": usd_e8(q2_a + sm["delta_vs_q2_e2_e8"]), "on_q1_actual_delta_e2_usd": usd_e8(sm["on_q1_actual_delta_e2_e8"])}
        m_row["oow_verdict"] = _oow_verdict(m_row); fam_cd["M3M5"] = m_row; cd_res[f"Q2_CD{h}H"] = fam_cd
    q1_m35, q_rows = quad["Q1"]["M3M5"]["e2_mtm_net_e8"], []
    for k, tag, qk in (("Q1_Ref_Control", "[EXACT_REACCOUNTING_E8]", "Q1"), ("Q2_L2A_OFF_L2B_ON", "[COUNTERFACTUAL_E8]", "Q2"), ("Q3_L2A_ON_L2B_OFF", "[COUNTERFACTUAL_E8]", "Q3"), ("Q4_Core_Pure", "[COUNTERFACTUAL_E8]", "Q4")):
        c = quad[qk]["M3M5"]; q_rows.append((k, tag, c["e1_mtm_usd"], c["e2_slip_usd"], c["e2_mtm_usd"], usd_e8(c["e2_mtm_net_e8"] - q1_m35), c["vl_usd"], c["decap_deposits_below_w0"]))
    for ck in ("Q2_CD12H", "Q2_CD24H"): c = cd_res[ck]["M3M5"]; q_rows.append((ck, "[MODEL_PROXY]", usd_e8(c["q2_cd_e2_mtm_e8"] + c["q2_cd_e2_slip_e8"]), usd_e8(c["q2_cd_e2_slip_e8"]), c["q2_cd_e2_mtm_usd"], c["delta_vs_q1_e2_usd"], None, None))
    ranking = [{"rank": idx, "variant": k, "epistemic_tag": tag, "e1_mtm_usd": e1, "e2_slip_usd": sl, "e2_mtm_usd": e2, "delta_vs_q1_e2_usd": dq1, "vl_usd": vl, "decap_below_w0": dc} for idx, (k, tag, e1, sl, e2, dq1, vl, dc) in enumerate(sorted(q_rows, key=lambda x: -x[4]), 1)]
    if add_err != 0 or v15_err != 0 or split_err_max != 0: raise ValueError(f"Quadrant/OOW E8 mismatch: add={add_err}, v15={v15_err}, split={split_err_max}")
    return {"epistemic_tags": ["[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"], "ts177_ns": ts177_ns, "ts177_iso": _iso(ts177_ns), "v15_l2a_match_err_e8": v15_err, "quadrant_additivity_err_e8": add_err, "split_additivity_err_e8": split_err_max, "decap_below_w0": decap_tot, "Q1_Ref_Control": quad["Q1"], "Q2_L2A_OFF_L2B_ON": quad["Q2"], "Q3_L2A_ON_L2B_OFF": quad["Q3"], "Q4_Core_Pure": quad["Q4"], "anti_chain_l2b_cooldown": cd_res, "oow_verdict": cd_res["Q2_CD12H"]["M3M5"]["oow_verdict"], "quadrant_ranking_m3m5": ranking}

def _agg_cap4(keys: list[tuple[str, str]], c4_res: dict[tuple[str, str], dict[str, Any]], pk_b: dict[tuple[str, str], int], pk_4: dict[tuple[str, str], int], n_h: int) -> dict[str, Any]:
    rs = [c4_res[k] for k in keys]; b_e2, c_e2 = sum(r["baseline_e2_e8"] for r in rs), sum(r["cap_e2_e8"] for r in rs); d_e2, tp_t, tp_b = c_e2 - b_e2, sum(r["tp_wins_total"] for r in rs), sum(r["tp_wins_blocked"] for r in rs)
    tot_e, blk_e, tp_sac = sum(r["total_entries"] for r in rs), sum(r["trades_blocked"] for r in rs), _r(100.0 * tp_b / max(tp_t, 1))
    hac = _newey_west_lag6([sum(r["hourly_delta_e2_e8"][h] for r in rs) / E8 for h in range(n_h)]); sb, s4 = sum(pk_b[k] for k in keys), sum(pk_4[k] for k in keys); red_e8 = abs(sb) - abs(s4)
    return {"portfolios": len(keys), "total_entries": tot_e, "trades_blocked": blk_e, "blocked_pct": _r(100.0 * blk_e / max(tot_e, 1)), "tp_wins_total": tp_t, "tp_wins_blocked": tp_b, "tp_sac_pct": tp_sac, "passes_tp_sac_le_4pct": bool(tp_sac <= TP_SAC_MAX_PCT), "baseline_e2_e8": b_e2, "cap_e2_e8": c_e2, "delta_e2_e8": d_e2, "baseline_e2_usd": usd_e8(b_e2), "cap_e2_usd": usd_e8(c_e2), "delta_e2_usd": usd_e8(d_e2), "near10_total": sum(r["near10_total"] for r in rs), "near10_avoided": sum(r["near10_avoided"] for r in rs), "peak_same_side_upnl_baseline_usd": usd_e8(sb), "peak_same_side_upnl_cap4_usd": usd_e8(s4), "peak_same_side_upnl_reduction_usd": usd_e8(red_e8), "peak_same_side_upnl_reduction_pct": _r(100.0 * red_e8 / max(abs(sb), 1)), "t_nw6": hac["t_nw6"], "hac_nw6": hac}

def _build_core_cap4(data: dict[str, Any]) -> dict[str, Any]:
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
            by_port_pub[f"{arm}|{tier}"] = {**{f: c4[f] for f in c4 if f not in ("admitted_trade_ids", "hourly_delta_e2_e8")}, "peak_same_side_upnl_baseline_usd": usd_e8(pk_b[k]), "peak_same_side_upnl_cap4_usd": usd_e8(pk_4[k]), "peak_same_side_upnl_reduction_usd": usd_e8(red_e8), "peak_same_side_upnl_reduction_pct": _r(100.0 * red_e8 / max(abs(pk_b[k]), 1)), "peak_same_side_pct_w0_baseline": _r(100.0 * pk_b[k] / TIER_W0_E8[tier]), "peak_same_side_pct_w0_cap4": _r(100.0 * pk_4[k] / TIER_W0_E8[tier]), "concurrency_timeline": tl}
    by_arm = {a: _agg_cap4([(a, t) for t in REAL_TIERS], c4_res, pk_b, pk_4, n_h) for a in CLEAN_ARMS}
    by_fam = {"M3": _agg_cap4([(a, t) for a in ("M3Ref", "M3CycleV2") for t in REAL_TIERS], c4_res, pk_b, pk_4, n_h), "M5": _agg_cap4([(a, t) for a in ("M5HeavyRef", "M5HeavyCycleV2") for t in REAL_TIERS], c4_res, pk_b, pk_4, n_h), "M3M5": _agg_cap4([(a, t) for a in CLEAN_ARMS for t in REAL_TIERS], c4_res, pk_b, pk_4, n_h)}
    by_scale = {"Small": _agg_cap4([(a, t) for a in CLEAN_ARMS for t in REAL_TIERS if t in SMALL_TIERS], c4_res, pk_b, pk_4, n_h), "Large": _agg_cap4([(a, t) for a in CLEAN_ARMS for t in REAL_TIERS if t in LARGE_TIERS], c4_res, pk_b, pk_4, n_h)}
    mslot = 100.0 * (CLIP_NUM / CLIP_DEN) / LEVERAGE_X; tail_b, tail_4 = -MAX_SLOTS_PER_SIDE * mslot, -CAP4_SLOTS_PER_SIDE * mslot
    return {"epistemic_tags": ["[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"], "integrity": data["integrity"],
            "baseline_cap5_identity_check": {"total_trades_blocked": cap5_blk, "max_abs_delta_e2_e8": cap5_max_abs, "identity_pass": bool(cap5_blk == 0 and cap5_max_abs == 0)},
            "concurrency_timelines_summary": {"max_same_side_observed": max(v["max_same_side"] for v in timelines.values()), "max_total_observed": max(v["max_total"] for v in timelines.values()), "mean_pct_time_same_side_ge_4": _r(sum(v["pct_time_same_side_ge_4"] for v in timelines.values()) / len(timelines)), "mean_pct_time_same_side_eq_5": _r(sum(v["pct_time_same_side_eq_5"] for v in timelines.values()) / len(timelines)), "mean_pct_time_total_ge_8": _r(sum(v["pct_time_total_ge_8"] for v in timelines.values()) / len(timelines))},
            "by_portfolio_16": by_port_pub, "by_arm": by_arm, "by_family": by_fam, "by_scale": by_scale, "passes_tp_sac_le_4pct": by_fam["M3M5"]["passes_tp_sac_le_4pct"], "passes_tp_sac_le_4pct_by_family": {k: v["passes_tp_sac_le_4pct"] for k, v in by_fam.items()},
            "theoretical_unilateral_tail": {"margin_per_slot_pct_wop": _r(mslot), "baseline_5slots_pct_wop": _r(tail_b), "cap4_4slots_pct_wop": _r(tail_4), "reduction_pp_wop": _r(tail_b - tail_4), "relative_reduction_pct": _r(100.0 * (abs(tail_b) - abs(tail_4)) / abs(tail_b))},
            "model_proxy_caveat": "[MODEL_PROXY] Core_Cap4 replays realized entry/exit timestamps causally (dynamically reflecting blocked slots) and does NOT replace raw L2 FIFO replay or the 432h blind cut."}

def run_mod_ye2026_pruning_and_leaders(
    vault_dir: Path, r1_188h_json: Path, r2_188h_json: Path, master_188h_json: Path, v15_188h_json: Path, opt1_188h_json: Path, m3m5_188h_json: Path,
    *, vault_177h_ls: Path | None = None, hist_paths: dict[str, Path] | None = None,
) -> dict[str, Any]:
    """Run Wave 1 Agent 2 audit: frozen-6 parity, longitudinal 2026, pruning quadrant OOW split & Core_Cap4 (188h)."""
    repo_root = Path(__file__).resolve().parents[3]
    hpaths = {k: Path(v) for k, v in hist_paths.items()} if hist_paths is not None else {k: repo_root / rel for k, rel in DEFAULT_PATHS.items() if (repo_root / rel).is_file()}
    ts177_ns = _si((_load_json(Path(vault_177h_ls) if vault_177h_ls is not None else hpaths.get("vault_177h_ls")) or {}).get("ts_ns"), TS177_DEFAULT_NS)
    r1, r2, master, v15, opt1, m3m5 = (_load_json(p) or {} for p in (r1_188h_json, r2_188h_json, master_188h_json, v15_188h_json, opt1_188h_json, m3m5_188h_json))
    data = _load_clean_vault(Path(vault_dir))
    return sanitize_json({"module": "mod_ye2026_pruning_and_leaders", "epistemic_tags": ["[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]", "[INFERENCE]"],
                          "frozen_6runners_parity": _frozen_6runners_parity(r1, r2, master, v15, opt1, m3m5), "longitudinal_2026": _build_longitudinal_2026(data["latest"], r1, master, opt1, m3m5, hpaths),
                          "pruning_quadrant_oow_188h": _build_pruning_quadrant_oow(data, v15, opt1, m3m5, ts177_ns), "core_cap4_188h": _build_core_cap4(data)})
