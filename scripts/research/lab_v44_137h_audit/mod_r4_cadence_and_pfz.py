"""VORTEX-ALFA-4.4 — Mod R4: Clean Cadence, PA-02, M3 Replacement CF & PFZ Census (137.60h)."""
from __future__ import annotations

import bisect, json, math, random, statistics
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterator

from . import CLIP_DEN, CLIP_NUM, E8, HOUR_NS, M3_11_SYMS, M5_HEAVY_17_SYMS, REAL_TIERS, TIER_W0_E8, eval_h43_09_l5_e2, sanitize_json, usd_e8

M3_ARMS, M5_ARMS = ("M3Ref", "M3CycleV2", "M3TargetV3", "M3Target01", "M3Manual"), ("M5HeavyRef", "M5HeavyCycleV2", "M5HeavyTargetV3", "M5HeavyTarget01", "M5Manual")
M3M5_ARMS = M3_ARMS + M5_ARMS
M3M5_SET, REAL_TIER_SET, M5_SYM_SET = frozenset(M3M5_ARMS), frozenset(REAL_TIERS), frozenset(M5_HEAVY_17_SYMS)
CLEAN_M3, CLEAN_M5 = ("M3Ref", "M3CycleV2"), ("M5HeavyRef", "M5HeavyCycleV2")
CLEAN_ARMS, CLEAN_SET, ARM_FAMILY = CLEAN_M3 + CLEAN_M5, frozenset(CLEAN_M3 + CLEAN_M5), {**{a: "M3" for a in M3_ARMS}, **{a: "M5" for a in M5_ARMS}}
ARM_DIR: dict[str, str] = {"M3Ref": "M3_Ref", "M3CycleV2": "M3_CycleV2", "M3TargetV3": "M3_TargetV3", "M3Target01": "M3_Target01", "M3Manual": "M3_Manual",
                           "M5HeavyRef": "M5_Heavy_Ref", "M5HeavyCycleV2": "M5_Heavy_CycleV2", "M5HeavyTargetV3": "M5_Heavy_TargetV3", "M5HeavyTarget01": "M5_Heavy_Target01", "M5Manual": "M5_Manual"}
TAKER_EXITS = frozenset({"PruneEmergency", "CycleFlushV2", "CycleTargetFlush", "IsolatedLiquidation"})
PFZ_FILL_MIN, PFZ_FILL_MAX, PFZ_WIDE_MAX, PFZ_AGE_H_MIN, PFZ_MAE_BPS_MIN = 0.15, 0.35, 0.45, 48.0, 400.0
LIQ_ADVERSE_BPS, PLACEBO_SEED, PLACEBO_DRAWS, RUST_U32_SENTINEL = 1944.5, 44137, 500, 4294967295
PA02_KEYS = ("stale_entry_cancels_count", "post_only_rejects_count", "queue_aborts_count", "trades_closed")

def _si(v: Any, d: int = 0) -> int:
    try: return int(v) if (v is not None and not isinstance(v, bool)) else d
    except (TypeError, ValueError): return d
def _sf(v: Any, d: float = 0.0) -> float:
    try: return x if (v is not None and not isinstance(v, bool) and math.isfinite(x := float(v))) else d
    except (TypeError, ValueError): return d
def _r(v: float, nd: int = 4) -> float: return round(float(v), nd) if math.isfinite(float(v)) else 0.0
def _pct(num: float, den: float, nd: int = 4) -> float: return _r(100.0 * num / den, nd) if den > 0 else 0.0
def _med(vals: list[float], nd: int = 4) -> float: return _r(statistics.median(vals), nd) if vals else 0.0
def _fee_e8(not_e8: int, is_taker: bool) -> int: return 0 if not_e8 <= 0 else (int(not_e8) * (55_000 if is_taker else 20_000) + 99_999_999) // 100_000_000
def _is_taker_exit(tr: dict[str, Any], exit_not_e8: int) -> bool:
    return (str(tr.get("exit_reason") or "") in TAKER_EXITS) or (exit_not_e8 > 0 and (_si(tr.get("fee_out_e8")) * 10_000 > exit_not_e8 * 2.05))
def _open_fill_ratio(op: dict[str, Any], tier: str) -> float:
    fr_bps = op.get("fill_ratio_bps")
    if fr_bps is not None and not isinstance(fr_bps, bool) and _si(fr_bps) > 0: return _si(fr_bps) / 10_000.0
    eff_clip, not_e8 = (TIER_W0_E8[tier] * CLIP_NUM) // CLIP_DEN, (_si(op.get("qty_e8")) * _si(op.get("entry_px_e8"))) // E8
    return (not_e8 / eff_clip) if (eff_clip > 0 and not_e8 > 0) else 1.0
def _nearest_bar(bars: list[tuple[int, int, int, int, int, int]], tsl: list[int], t_ns: int) -> tuple[int, int, int, int, int, int] | None:
    if not bars or t_ns <= 0: return None
    i = bisect.bisect_left(tsl, t_ns)
    return (bars[0] if i <= 0 else bars[-1]) if (i <= 0 or i >= len(bars)) else (bars[i - 1] if (t_ns - tsl[i - 1]) <= (tsl[i] - t_ns) else bars[i])

def _stream_jsonl(path: Path, counts: list[int]) -> Iterator[dict[str, Any]]:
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

def _aalen_johansen_137h(records: list[tuple[float, str]]) -> dict[str, float]:
    """Competing-risks Aalen-Johansen CIF & KM recovery estimate at 137.6h."""
    if not records: return {"aj_137h_pct": 0.0, "km_137h_rec_pct": 0.0, "aj_forced_pct": 0.0, "aj_liq_pct": 0.0, "aj_open_pct": 100.0, "sum_check_pct": 100.0}
    by_t: dict[float, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    imap = {"GREEN": 0, "LIQ": 1, "FORCED": 2, "CENSORED": 3}
    for t_h, cause in records: by_t[max(0.0, float(t_h))][imap[cause]] += 1
    n_risk, surv, km_s, cif = len(records), 1.0, 1.0, [0.0, 0.0, 0.0]
    for t in sorted(by_t):
        g, lq, fc, cen = by_t[t]; d_tot = g + lq + fc
        if n_risk > 0:
            if g > 0: km_s *= 1.0 - (g / n_risk)
            if d_tot > 0:
                for k, cnt in enumerate((g, lq, fc)): cif[k] += (surv * cnt / n_risk) if cnt else 0.0
                surv *= 1.0 - (d_tot / n_risk)
        n_risk -= d_tot + cen
    ag, al, af, ao = _r(100.0 * cif[0], 4), _r(100.0 * cif[1], 4), _r(100.0 * cif[2], 4), _r(100.0 * max(0.0, surv), 4)
    return {"aj_137h_pct": ag, "km_137h_rec_pct": _r(100.0 * (1.0 - km_s), 4), "aj_forced_pct": af, "aj_liq_pct": al, "aj_open_pct": ao, "sum_check_pct": _r(ag + al + af + ao, 4)}

def _load_vault_m3m5(vault_dir: Path) -> dict[str, Any]:
    vdir = Path(vault_dir)
    latest = json.loads((vdir / "latest_state.json").read_text(encoding="utf-8"))
    raw_snaps, raw_open = latest.get("snapshots") or (), latest.get("open_positions") or ()
    snaps = {(a, t): s for s in raw_snaps if (a := str(s.get("arm") or "")) in M3M5_SET and (t := str(s.get("tier") or "")) in REAL_TIER_SET}
    open_pos = [op for op in raw_open if str(op.get("arm") or "") in M3M5_SET and str(op.get("tier") or "") in REAL_TIER_SET]
    m4_snaps_skip, m4_open_skip = len(raw_snaps) - len(snaps), len(raw_open) - len(open_pos)
    max_drift = max([abs(_si(latest.get("global_max_abs_drift_e8")))] + [abs(_si(s.get("max_abs_drift_e8"))) for s in snaps.values()])
    trunc_tot, corrupt_mid, trunc_by_file = 0, 0, {}
    def _trk(rel: str, cnt: list[int]) -> None:
        nonlocal trunc_tot, corrupt_mid
        trunc_tot += cnt[0]; corrupt_mid += cnt[1]
        if cnt[0]: trunc_by_file[rel] = cnt[0]

    trades, pfz_keys, open_pfz_by_arm, pfz_sv = [], set(), defaultdict(list), {}
    for arm in M3M5_ARMS:
        dname, c = ARM_DIR[arm], [0, 0]
        for tr in _stream_jsonl(vdir / dname / "trades.jsonl", c):
            t_arm, tier = str(tr.get("arm") or arm), str(tr.get("tier") or "")
            if t_arm not in M3M5_SET or tier not in REAL_TIER_SET: continue
            tr["arm"] = t_arm; max_drift = max(max_drift, abs(_si(tr.get("drift_e8")))); trades.append(tr)
            if PFZ_FILL_MIN <= _sf(tr.get("fill_ratio"), 1.0) <= PFZ_FILL_MAX and (_si(tr.get("hold_ns")) / HOUR_NS) >= PFZ_AGE_H_MIN and abs(_sf(tr.get("mae_bps"))) >= PFZ_MAE_BPS_MIN:
                pfz_keys.add((t_arm, tier, _si(tr.get("trade_id"))))
        _trk(f"{dname}/trades.jsonl", c)
    for op in open_pos:
        arm, tier = str(op.get("arm") or ""), str(op.get("tier") or "")
        if PFZ_FILL_MIN <= _open_fill_ratio(op, tier) <= PFZ_FILL_MAX and (_sf(op.get("hold_secs")) / 3600.0) >= PFZ_AGE_H_MIN and abs(_sf(op.get("mae_bps"))) >= PFZ_MAE_BPS_MIN:
            k = (arm, tier, _si(op.get("trade_id")))
            pfz_keys.add(k); pfz_sv[k] = [0, 0, 0]; open_pfz_by_arm[arm].append((k, tier, str(op.get("symbol") or ""), str(op.get("side") or ""), _si(op.get("entry_ts_ns"))))
    bc01_clean: dict[tuple[str, str], int] = defaultdict(int); qa_clean: dict[tuple[str, str], int] = defaultdict(int); pfz_fund: dict[tuple[str, str, int], list[tuple[int, int]]] = defaultdict(list)
    for arm in M3M5_ARMS:
        dname, c, is_clean, op_list = ARM_DIR[arm], [0, 0], arm in CLEAN_SET, open_pfz_by_arm.get(arm, ())
        for ev in _stream_jsonl(vdir / dname / "events.jsonl", c):
            if (et := ev.get("event_type")) not in ("slot_veto_signal", "queue_abort", "funding_settlement"): continue
            ea, etr = str(ev.get("arm") or arm), str(ev.get("tier") or "")
            if ea not in M3M5_SET or etr not in REAL_TIER_SET: continue
            if et == "funding_settlement":
                if (fk := (ea, etr, _si(ev.get("trade_id")))) in pfz_keys: pfz_fund[fk].append((_si(ev.get("ts_ns")), _si(ev.get("funding_cost_e8"))))
            elif et == "queue_abort":
                if is_clean: qa_clean[(ea, str(ev.get("symbol") or ""))] += 1
            else:
                esym, eside, ets_ev = str(ev.get("symbol") or ""), str(ev.get("side") or ""), _si(ev.get("ts_ns"))
                if is_clean: bc01_clean[(ea, esym)] += 1
                if op_list:
                    vk = str(ev.get("veto_kind") or "")
                    for ok, otier, osym, oside, oets in op_list:
                        if ets_ev >= oets:
                            if esym == osym and eside == oside: pfz_sv[ok][0] += 1; pfz_sv[ok][1] += int(etr == "Tier100")
                            if etr == otier and (vk == "slot_cap" or eside == oside): pfz_sv[ok][2] += 1
        _trk(f"{dname}/events.jsonl", c)
    m1_bars, l5_samples, c_m1, m1_pulses, m1_last_ts = {s: [] for s in M5_HEAVY_17_SYMS}, {s: [] for s in M5_HEAVY_17_SYMS}, [0, 0], 0, 0
    for rec in _stream_jsonl(vdir / "market_1m.jsonl", c_m1):
        ts_ns = _si(rec.get("ts_ns")); m1_pulses += 1; m1_last_ts = max(m1_last_ts, ts_ns)
        for s in rec.get("symbols") or ():
            if (sym := s.get("symbol")) not in M5_SYM_SET: continue
            bl5, al5 = _si(s.get("min_bid_l5_e8")), _si(s.get("min_ask_l5_e8"))
            m1_bars[sym].append((ts_ns, _si(s.get("low_mid_e8") or s.get("mid_e8")), _si(s.get("high_mid_e8") or s.get("mid_e8")), _si(s.get("close_mid_e8") or s.get("mid_e8")), bl5, al5))
            if bl5 > 0 or al5 > 0: l5_samples[sym].append((min(bl5, al5) if (bl5 > 0 and al5 > 0) else max(bl5, al5)) / E8)
    _trk("market_1m.jsonl", c_m1)
    m1_ts, med_same_l5 = {}, {}
    for sym, bars in m1_bars.items(): bars.sort(key=lambda b: b[0]); m1_ts[sym] = [b[0] for b in bars]; med_same_l5[sym] = _med(l5_samples[sym], 2)
    m4_assert = sum(1 for a, t in list(snaps) + [(r["arm"], r["tier"]) for r in trades] + [(str(o.get("arm") or ""), str(o.get("tier") or "")) for o in open_pos] if a.startswith("M4") or a not in M3M5_SET or t not in REAL_TIER_SET)
    if corrupt_mid != 0 or max_drift != 0 or m4_assert != 0: raise ValueError(f"Integrity failure: corrupt_mid={corrupt_mid}, drift_e8={max_drift}, m4_assert={m4_assert}")
    up_s, eof_ts = _si(latest.get("uptime_secs")), max(_si(latest.get("ts_ns")), m1_last_ts)
    return {"snaps": snaps, "trades": trades, "open_pos": open_pos, "bc01_clean": bc01_clean, "qa_clean": qa_clean, "pfz_fund": pfz_fund, "pfz_sv": pfz_sv,
            "m1_bars": m1_bars, "m1_ts": m1_ts, "med_same_l5": med_same_l5, "uptime_h": up_s / 3600.0, "eof_ts_ns": eof_ts,
            "integrity": {"vault_dir": str(vdir), "run_id": str(latest.get("run_id") or ""), "engine_version": str(latest.get("engine_version") or ""), "pulse_seq": _si(latest.get("pulse_seq")),
                          "ts_ns": _si(latest.get("ts_ns")), "eof_ts_ns": eof_ts, "uptime_secs": up_s, "uptime_h": _r(up_s / 3600.0, 4), "arms_loaded": len(M3M5_ARMS), "portfolios_loaded": len(snaps),
                          "m4_rows_excluded_assertion": m4_assert, "m4_rows_skipped_from_latest_state": {"snapshots": m4_snaps_skip, "open_positions": m4_open_skip},
                          "drift_e8": max_drift, "corrupt_mid": corrupt_mid, "truncated_tail_lines": trunc_tot, "truncated_tail_by_file": trunc_by_file,
                          "closed_trades_m3m5": len(trades), "open_positions_m3m5": len(open_pos), "market_1m_pulses": m1_pulses}}

def _e2_slip_for_trade(tr: dict[str, Any], m1_bars: dict[str, Any], m1_ts: dict[str, Any]) -> tuple[bool, int]:
    qty, xpx = _si(tr.get("qty_e8")), _si(tr.get("exit_px_e8"))
    ex_not = (qty * xpx) // E8 if (qty > 0 and xpx > 0) else _si(tr.get("filled_notional_e8"))
    if not _is_taker_exit(tr, ex_not): return False, 0
    sym, side = str(tr.get("symbol") or ""), str(tr.get("side") or "")
    bar = _nearest_bar(m1_bars.get(sym, []), m1_ts.get(sym, []), _si(tr.get("close_ts_ns")))
    min_l5 = min((v for v in ((bar[4] if side == "Long" else bar[5]) if bar else 0, _si(tr.get("exit_opp_l5_e8"))) if v > 0), default=0)
    return True, eval_h43_09_l5_e2(ex_not, min_l5)[2]

def _build_r4_cadence_and_pa02(data: dict[str, Any]) -> dict[str, Any]:
    up_h, m1_bars, m1_ts, med_l5 = data["uptime_h"], data["m1_bars"], data["m1_ts"], data["med_same_l5"]
    def _sym_block(arms: tuple[str, ...], syms: tuple[str, ...], ref_arm: str, v2_arm: str) -> dict[str, Any]:
        aset, n_ports = frozenset(arms), len(arms) * len(REAL_TIERS)
        acc = {s: {"tr": 0, "tr_ref": 0, "tr_v2": 0, "wins": 0, "rn": 0, "upnl": 0, "op": 0, "slip": 0, "tk": 0, "qw": []} for s in syms}
        for tr in data["trades"]:
            if tr["arm"] not in aset or (sym := str(tr.get("symbol") or "")) not in acc: continue
            a, net = acc[sym], _si(tr.get("net_e8")); is_tk, slip = _e2_slip_for_trade(tr, m1_bars, m1_ts)
            a["tr"] += 1; a["tr_ref"] += int(tr["arm"] == ref_arm); a["tr_v2"] += int(tr["arm"] == v2_arm)
            a["wins"] += int(net > 0); a["rn"] += net; a["tk"] += int(is_tk); a["slip"] += slip
            qw = tr.get("exit_queue_wait_ms")
            if qw is not None and not isinstance(qw, bool) and 0 <= (qwi := _si(qw, -1)) < RUST_U32_SENTINEL: a["qw"].append(float(qwi))
        for op in data["open_pos"]:
            if op["arm"] in aset and (sym := str(op.get("symbol") or "")) in acc: acc[sym]["op"] += 1; acc[sym]["upnl"] += _si(op.get("upnl_e8"))
        tot_tr, rows = sum(a["tr"] for a in acc.values()), []
        for sym in syms:
            a = acc[sym]; e1, e2 = a["rn"] + a["upnl"], a["rn"] + a["upnl"] - a["slip"]
            if e2 > e1: raise AssertionError(f"E2 > E1 for {sym}")
            rows.append({"symbol": sym, "trades": a["tr"], "trades_ref": a["tr_ref"], "trades_v2": a["tr_v2"], "trades_per_h": _r(a["tr"] / up_h, 4),
                         "trades_per_h_per_port": _r(a["tr"] / (up_h * n_ports), 5), "pct_of_universe": _pct(a["tr"], tot_tr, 4), "win_rate_pct": _pct(a["wins"], a["tr"], 4),
                         "realized_net_e8": a["rn"], "realized_net_usd": usd_e8(a["rn"]), "open_upnl_e8": a["upnl"], "open_upnl_usd": usd_e8(a["upnl"]), "open_count": a["op"],
                         "e1_mtm_e8": e1, "e1_mtm_usd": usd_e8(e1), "e2_l5_slip_e8": a["slip"], "e2_l5_slip_usd": usd_e8(a["slip"]), "taker_exits_count": a["tk"],
                         "e2_mtm_e8": e2, "e2_mtm_usd": usd_e8(e2), "med_same_l5_usd": med_l5.get(sym, 0.0), "med_exit_qwait_ms": _med(a["qw"], 2),
                         "bc01_vetoes": sum(data["bc01_clean"].get((arm, sym), 0) for arm in arms), "qa_aborts": sum(data["qa_clean"].get((arm, sym), 0) for arm in arms)})
        rows.sort(key=lambda r: (-r["trades"], r["symbol"]))
        t_rn, t_up, t_sl = sum(r["realized_net_e8"] for r in rows), sum(r["open_upnl_e8"] for r in rows), sum(r["e2_l5_slip_e8"] for r in rows)
        t_e1, t_e2 = t_rn + t_up, t_rn + t_up - t_sl
        return {"arms": list(arms), "n_clean_ports": n_ports, "symbols_count": len(rows), "symbols": rows,
                "totals": {"trades": tot_tr, "trades_per_h": _r(tot_tr / up_h, 4), "trades_per_h_per_port": _r(tot_tr / (up_h * n_ports), 5), "open_count": sum(r["open_count"] for r in rows),
                           "realized_net_e8": t_rn, "realized_net_usd": usd_e8(t_rn), "open_upnl_e8": t_up, "open_upnl_usd": usd_e8(t_up), "e1_mtm_e8": t_e1, "e1_mtm_usd": usd_e8(t_e1),
                           "e2_l5_slip_e8": t_sl, "e2_l5_slip_usd": usd_e8(t_sl), "e2_mtm_e8": t_e2, "e2_mtm_usd": usd_e8(t_e2),
                           "bc01_vetoes": sum(r["bc01_vetoes"] for r in rows), "qa_aborts": sum(r["qa_aborts"] for r in rows)}}

    m3_comb, m5_comb = _sym_block(CLEAN_M3, M3_11_SYMS, "M3Ref", "M3CycleV2"), _sym_block(CLEAN_M5, M5_HEAVY_17_SYMS, "M5HeavyRef", "M5HeavyCycleV2")
    pa02_row = lambda st, po, qa, tc: {"stale_entry_cancels_count": st, "post_only_rejects_count": po, "queue_aborts_count": qa, "trades_closed": tc,
                                       "cancel_to_fill_ratio": _r((st + po + qa) / max(tc, 1), 4), "stale_per_trade": _r(st / max(tc, 1), 4), "qa_per_trade": _r(qa / max(tc, 1), 4), "post_only_per_trade": _r(po / max(tc, 1), 4)}
    pa02_arms = {arm: {"tiers": (tm := {t: pa02_row(*(_si(data["snaps"].get((arm, t), {}).get(k)) for k in PA02_KEYS)) for t in REAL_TIERS}),
                       "arm_total": pa02_row(*(sum(v[k] for v in tm.values()) for k in PA02_KEYS))} for arm in CLEAN_ARMS}
    pa02_univ = {lbl: pa02_row(*(sum(pa02_arms[a]["arm_total"][k] for a in grp) for k in PA02_KEYS)) for lbl, grp in (("M3_clean_total", CLEAN_M3), ("M5_clean_total", CLEAN_M5))}
    m3_by_s, m5_by_s, m3_btr, m3_be2 = {r["symbol"]: r for r in m3_comb["symbols"]}, {r["symbol"]: r for r in m5_comb["symbols"]}, m3_comb["totals"]["trades"], m3_comb["totals"]["e2_mtm_e8"]
    def _cf_swap(drop_syms: tuple[str, ...], add_syms: tuple[str, ...]) -> dict[str, Any]:
        d_tr, d_e2, a_tr, a_e2 = sum(m3_by_s[s]["trades"] for s in drop_syms), sum(m3_by_s[s]["e2_mtm_e8"] for s in drop_syms), sum(m5_by_s[s]["trades"] for s in add_syms), sum(m5_by_s[s]["e2_mtm_e8"] for s in add_syms)
        dlt_tr, dlt_e2 = a_tr - d_tr, a_e2 - d_e2
        mk = lambda tr, e2, syms, src: {"trades": tr, "trades_per_h": _r(tr / up_h, 4), "trades_per_h_per_port": _r(tr / (up_h * 8), 5), "e2_mtm_e8": e2, "e2_mtm_usd": usd_e8(e2),
                                        "by_symbol": {s: {"trades": src[s]["trades"], "trades_per_h": src[s]["trades_per_h"], "e2_mtm_usd": src[s]["e2_mtm_usd"]} for s in syms}}
        return {"epistemic_tags": ["[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"], "dropped_syms": list(drop_syms), "added_syms": list(add_syms), "dropped": mk(d_tr, d_e2, drop_syms, m3_by_s),
                "added": mk(a_tr, a_e2, add_syms, m5_by_s), "net_trades_delta": dlt_tr, "net_cadence_delta_trades_per_h": _r(dlt_tr / up_h, 4), "net_cadence_delta_trades_per_h_per_port": _r(dlt_tr / (up_h * 8), 5),
                "net_cadence_delta_pct": _pct(dlt_tr, m3_btr, 4), "net_e2_mtm_delta_e8": dlt_e2, "net_e2_mtm_delta_usd": usd_e8(dlt_e2), "post_replacement_trades": m3_btr + dlt_tr,
                "post_replacement_trades_per_h": _r((m3_btr + dlt_tr) / up_h, 4), "post_replacement_e2_mtm_usd": usd_e8(m3_be2 + dlt_e2)}
    full_32 = _cf_swap(("ADAUSDT", "XLMUSDT", "DOTUSDT"), ("LTCUSDT", "HBARUSDT"))
    return {
        "epistemic_tags": ["[EMPIRICAL_REAL_137H]", "[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"], "qa_aborts_events_scope": "TIER100_ONLY_IN_EVENTS_JSONL",
        "M3_11": {"combined_ref_v2": m3_comb, "M3Ref": _sym_block(("M3Ref",), M3_11_SYMS, "M3Ref", "M3CycleV2"), "M3CycleV2": _sym_block(("M3CycleV2",), M3_11_SYMS, "M3Ref", "M3CycleV2")},
        "M5_HEAVY_17": {"combined_ref_v2": m5_comb, "M5HeavyRef": _sym_block(("M5HeavyRef",), M5_HEAVY_17_SYMS, "M5HeavyRef", "M5HeavyCycleV2"), "M5HeavyCycleV2": _sym_block(("M5HeavyCycleV2",), M5_HEAVY_17_SYMS, "M5HeavyRef", "M5HeavyCycleV2")},
        "pa02_portfolio_breakdown": {"pa02_granularity": "PORTFOLIO_LEVEL_ONLY_IN_LATEST_STATE", "cancel_to_fill_formula": "(stale_entry_cancels_count + post_only_rejects_count + queue_aborts_count) / max(trades_closed, 1)",
                                     "note": "stale_entry_cancels_count & post_only_rejects_count exist only at portfolio level in latest_state.json snapshots; queue_abort in events.jsonl is Tier100-only.", "by_arm": pa02_arms, "by_universe": pa02_univ},
        "m3_replacement_counterfactual": {"epistemic_tags": ["[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"], "scaling_basis": "1:1 per-portfolio scaling (M5 clean Ref+V2 8 ports -> M3 clean Ref+V2 8 ports, identical 4-tier composition).",
                                          "slot_cap_interaction_caveat": "Additive static proxy; does NOT model dynamic 4-slot / 2-side-cap contention, queue priority shifts, or capital reallocation interactions.",
                                          "m3_baseline_clean_8ports": {"trades": m3_btr, "trades_per_h": m3_comb["totals"]["trades_per_h"], "trades_per_h_per_port": m3_comb["totals"]["trades_per_h_per_port"], "e2_mtm_e8": m3_be2, "e2_mtm_usd": usd_e8(m3_be2)},
                                          "dropped_3": full_32["dropped"], "added_2": full_32["added"], "net_cadence_delta_trades_per_h": full_32["net_cadence_delta_trades_per_h"],
                                          "net_cadence_delta_trades_per_h_per_port": full_32["net_cadence_delta_trades_per_h_per_port"], "net_cadence_delta_pct": full_32["net_cadence_delta_pct"],
                                          "net_e2_mtm_delta_e8": full_32["net_e2_mtm_delta_e8"], "net_e2_mtm_delta_usd": full_32["net_e2_mtm_delta_usd"],
                                          "scenarios": {"3_for_2_ADA_XLM_DOT_to_LTC_HBAR": full_32, "2_for_2_ADA_DOT_to_LTC_HBAR": _cf_swap(("ADAUSDT", "DOTUSDT"), ("LTCUSDT", "HBARUSDT")),
                                                        "2_for_2_ADA_XLM_to_LTC_HBAR": _cf_swap(("ADAUSDT", "XLMUSDT"), ("LTCUSDT", "HBARUSDT")), "2_for_2_XLM_DOT_to_LTC_HBAR": _cf_swap(("XLMUSDT", "DOTUSDT"), ("LTCUSDT", "HBARUSDT"))}},
    }

def _build_pfz_block(data: dict[str, Any]) -> dict[str, Any]:
    up_h, eof_ts, m1_bars, m1_ts = data["uptime_h"], data["eof_ts_ns"], data["m1_bars"], data["m1_ts"]
    win_net_pt: dict[tuple[str, str], int] = defaultdict(int)
    for tr in data["trades"]:
        if (n := _si(tr.get("net_e8"))) > 0: win_net_pt[(tr["arm"], tr["tier"])] += n
    raw_pfz, wide_cnt = [], [0, 0, 0]
    for is_open, seq in ((False, data["trades"]), (True, data["open_pos"])):
        for rec in seq:
            arm, tier = str(rec.get("arm") or ""), str(rec.get("tier") or "")
            fr = _open_fill_ratio(rec, tier) if is_open else _sf(rec.get("fill_ratio"), 1.0)
            age_h, mae = (_sf(rec.get("hold_secs")) / 3600.0 if is_open else _si(rec.get("hold_ns")) / HOUR_NS), abs(_sf(rec.get("mae_bps")))
            if not (PFZ_FILL_MIN <= fr <= PFZ_WIDE_MAX and age_h >= PFZ_AGE_H_MIN and mae >= PFZ_MAE_BPS_MIN): continue
            wide_cnt[int(is_open)] += 1
            if fr > PFZ_FILL_MAX: wide_cnt[2] += 1; continue
            tid, sym, side, qty = _si(rec.get("trade_id")), str(rec.get("symbol") or ""), str(rec.get("side") or ""), _si(rec.get("qty_e8"))
            base_row = {"status": "OPEN" if is_open else "CLOSED", "arm": arm, "tier": tier, "trade_id": tid, "symbol": sym, "side": side, "qty_e8": qty,
                        "entry_px_e8": _si(rec.get("entry_px_e8")), "age_h": age_h, "mae_bps": mae, "fill_ratio": fr}
            if is_open:
                mpx, sv, ebar = _si(rec.get("mark_px_e8")), data["pfz_sv"].get((arm, tier, tid), [0, 0, 0]), _nearest_bar(m1_bars.get(sym, []), m1_ts.get(sym, []), eof_ts)
                raw_pfz.append({**base_row, "end_px_e8": mpx, "entry_ts_ns": _si(rec.get("entry_ts_ns")), "end_ts_ns": eof_ts, "exit_reason": "OPEN_CENSORED_137H",
                                "actual_loss_e8": _si(rec.get("upnl_e8")) - _si(rec.get("open_fee_e8")) - _si(rec.get("open_fund_e8")),
                                "actual_e2_slip_e8": eval_h43_09_l5_e2((qty * mpx) // E8, (ebar[4] if side == "Long" else ebar[5]) if ebar else 0)[2],
                                "fee_in_e8": _si(rec.get("open_fee_e8")), "funding_e8": _si(rec.get("open_fund_e8")), "bc01_vetoes_caused": sv[0], "bc01_t100": sv[1], "bc01_port_cap": sv[2]})
            else:
                raw_pfz.append({**base_row, "end_px_e8": _si(rec.get("exit_px_e8")), "entry_ts_ns": _si(rec.get("first_fill_ts_ns")) or _si(rec.get("order_sent_ts_ns")),
                                "end_ts_ns": _si(rec.get("close_ts_ns")), "exit_reason": str(rec.get("exit_reason") or ""), "actual_loss_e8": _si(rec.get("net_e8")),
                                "actual_e2_slip_e8": _e2_slip_for_trade(rec, m1_bars, m1_ts)[1], "fee_in_e8": _si(rec.get("fee_in_e8")), "funding_e8": _si(rec.get("funding_e8")),
                                "bc01_vetoes_caused": _si(rec.get("vetoes_caused_while_open")), "bc01_t100": None, "bc01_port_cap": None})
    raw_pfz.sort(key=lambda x: (0 if x["status"] == "CLOSED" else 1, x["arm"], x["tier"], x["trade_id"]))
    cases, aj_recs, phys_buckets, agg_pess, agg_base, agg_opt = [], [], set(), 0, 0, 0
    for c in raw_pfz:
        arm, tier, tid, sym, side = c["arm"], c["tier"], c["trade_id"], c["symbol"], c["side"]
        sign, fr, epx, qty = (1 if side == "Long" else -1), c["fill_ratio"], c["entry_px_e8"], c["qty_e8"]
        amp_x, act_e1, act_e2, imp_full = _r(1.0 / fr, 4), c["actual_loss_e8"], c["actual_loss_e8"] - c["actual_e2_slip_e8"], int(round(c["actual_loss_e8"] / fr))
        asym = _r(act_e1 / imp_full, 4) if imp_full != 0 else _r(fr, 4)
        phys_buckets.add((sym, side, c["entry_ts_ns"] // (300 * 1_000_000_000)))
        bars, tsl = m1_bars.get(sym, []), m1_ts.get(sym, [])
        i0, i1, t48 = bisect.bisect_left(tsl, c["entry_ts_ns"]), bisect.bisect_right(tsl, c["end_ts_ns"]), c["entry_ts_ns"] + 48 * HOUR_NS
        run_mae, cut_idx = 0.0, None
        for idx in range(i0, i1):
            b = bars[idx]; run_mae = max(run_mae, sign * (epx - (b[1] if sign > 0 else b[2])) / max(epx, 1) * 10_000.0)
            if b[0] >= t48 and run_mae >= PFZ_MAE_BPS_MIN: cut_idx = idx; break
        if cut_idx is None and i1 > i0: cut_idx = max(i0, min(i1 - 1, bisect.bisect_left(tsl, t48)))
        cb = bars[cut_idx] if cut_idx is not None else None
        cut_ts, cut_px, cut_l5 = ((cb[0], cb[3], cb[4] if sign > 0 else cb[5]) if cb else (t48, c["end_px_e8"], 0))
        cut_not, cut_gross = (qty * cut_px) // E8, (sign * (cut_px - epx) * qty) // E8
        cut_fout, cut_slip, f_evs = _fee_e8(cut_not, True), eval_h43_09_l5_e2(cut_not, cut_l5)[2], data["pfz_fund"].get((arm, tier, tid))
        fund48 = sum(fc for fts, fc in f_evs if fts <= cut_ts) if f_evs else int(round(c["funding_e8"] * min(1.0, 48.0 / max(c["age_h"], 1e-6))))
        cut48_e2 = cut_gross - c["fee_in_e8"] - cut_fout - fund48 - cut_slip
        base_e8 = cut48_e2 - act_e2
        opt_carry = max(0, int(round((win_net_pt.get((arm, tier), 0) / (4.0 * max(up_h, 1e-6))) * max(0.0, (c["end_ts_ns"] - cut_ts) / HOUR_NS))))
        opt_e8, post = base_e8 + opt_carry, (bars[cut_idx:i1] if cut_idx is not None else [])
        eof_px, wb = (post[-1][3] if post else c["end_px_e8"]), ((min(post, key=lambda b: b[1]) if sign > 0 else max(post, key=lambda b: b[2])) if post else cb)
        worst_px, worst_l5 = ((wb[1] if sign > 0 else wb[2], wb[4] if sign > 0 else wb[5]) if wb else (eof_px, cut_l5))
        adv_eof, adv_max, full_not = max(0.0, sign * (cut_px - eof_px) / max(cut_px, 1) * 10_000.0), max(0.0, sign * (cut_px - worst_px) / max(cut_px, 1) * 10_000.0), int(round(cut_not / fr))
        adv_loss_full = int(round(full_not * min(LIQ_ADVERSE_BPS, max(adv_eof, adv_max)) / 10_000.0))
        rem_full = max(0, full_not - adv_loss_full)
        pess_loss = max(0, adv_loss_full + _fee_e8(full_not, False) + _fee_e8(rem_full, True) + eval_h43_09_l5_e2(rem_full, worst_l5)[2])
        pess_e8 = base_e8 - pess_loss
        if not (pess_e8 <= base_e8 <= opt_e8) or ((cut48_e2 - act_e2) - base_e8) != 0: raise AssertionError(f"Manski/E8 invariant failed: {arm}|{tier}|{tid}")
        agg_pess += pess_e8; agg_base += base_e8; agg_opt += opt_e8
        cause = "CENSORED" if c["status"] == "OPEN" else ("LIQ" if c["exit_reason"] == "IsolatedLiquidation" else ("GREEN" if (act_e1 > 0 or "TakeProfit" in c["exit_reason"] or c["exit_reason"] == "BreakevenDecay") else "FORCED"))
        aj_recs.append((c["age_h"], cause))
        cases.append({"status": c["status"], "arm": arm, "family": ARM_FAMILY[arm], "tier": tier, "trade_id": tid, "symbol": sym, "side": side,
                      "is_flagged_aptusdt_case": arm == "M5HeavyCycleV2" and tier == "Tier100" and tid == 649 and sym == "APTUSDT",
                      "entry_ts_ns": c["entry_ts_ns"], "end_ts_ns": c["end_ts_ns"], "age_h": _r(c["age_h"], 3), "mae_bps": _r(c["mae_bps"], 3), "exit_reason": c["exit_reason"],
                      "fill_ratio": _r(fr, 6), "fill_pct": _r(100.0 * fr, 4), "clip_amplification_x": amp_x, "actual_loss_e8": act_e1, "actual_loss_usd": usd_e8(act_e1),
                      "implied_full_clip_loss_e8": imp_full, "implied_full_clip_loss_usd": usd_e8(imp_full), "cost_asymmetry_ratio": asym,
                      "bc01_vetoes_caused": c["bc01_vetoes_caused"], "bc01_vetoes_arm_sym_side_tier100": c["bc01_t100"], "bc01_vetoes_portfolio_capacity_stream": c["bc01_port_cap"],
                      "bc01_vetoes_source": "trades.jsonl:vetoes_caused_while_open" if c["status"] == "CLOSED" else "events.jsonl:slot_veto_signal(arm+symbol+side,after_entry;veto_dedup_stream)",
                      "cut48_counterfactual": {"cut_ts_ns": cut_ts, "cut_age_h": _r((cut_ts - c["entry_ts_ns"]) / HOUR_NS, 3), "cut_px_e8": cut_px, "cut_l5_e8": cut_l5, "cut_fee_out_e8": cut_fout,
                                               "cut_slip_e8": cut_slip, "fund_at_48h_e8": fund48, "cut48_e2_e8": cut48_e2, "cut48_e2_usd": usd_e8(cut48_e2), "actual_e2_e8": act_e2, "actual_e2_usd": usd_e8(act_e2),
                                               "eof_adverse_after_48h_bps": _r(adv_eof, 2), "max_adverse_after_48h_bps": _r(adv_max, 2), "opt_tp_carry_e8": opt_carry, "pess_reentry_full_clip_loss_e8": pess_loss,
                                               "manski_pess_e8": pess_e8, "base_e8": base_e8, "manski_opt_e8": opt_e8, "manski_pess_usd": usd_e8(pess_e8), "base_usd": usd_e8(base_e8),
                                               "manski_opt_usd": usd_e8(opt_e8), "monotonic_pess_le_base_le_opt": pess_e8 <= base_e8 <= opt_e8}})
    if not (agg_pess <= agg_base <= agg_opt): raise AssertionError("Aggregate Manski monotonicity failed")
    n_pfz, n_tp_be, n_liq, n_forced = len(cases), sum(1 for _, x in aj_recs if x == "GREEN"), sum(1 for _, x in aj_recs if x == "LIQ"), sum(1 for _, x in aj_recs if x == "FORCED")
    aj = _aalen_johansen_137h(aj_recs)
    if n_pfz < 10:
        gate = {"n_pfz": n_pfz, "n_eff_physical": len(phys_buckets), "min_n_required": 10, "placebo_seed": PLACEBO_SEED, "power_status": "UNDERPOWERED_N_LT_10", "placebo_executed": False, "placebo_draws": 0, "placebo_p_value": None, "verdict": "UNDERPOWERED_N_LT_10_DO_NOT_CUT_PFZ_AMPLIFICATION_RISK"}
    else:
        rng, deltas = random.Random(PLACEBO_SEED), [c["cut48_counterfactual"]["base_e8"] for c in cases]
        obs = abs(sum(deltas))
        pval = _r((sum(1 for _ in range(PLACEBO_DRAWS) if abs(sum(d if rng.getrandbits(1) else -d for d in deltas)) >= obs) + 1) / (PLACEBO_DRAWS + 1), 6)
        gate = {"n_pfz": n_pfz, "n_eff_physical": len(phys_buckets), "min_n_required": 10, "placebo_seed": PLACEBO_SEED, "power_status": "EVALUABLE_N_GE_10", "placebo_executed": True, "placebo_draws": PLACEBO_DRAWS, "placebo_p_value": pval, "verdict": "REJECT_NULL_CUT_REVIEW" if (pval < 0.05 and agg_pess > 0) else "DO_NOT_CUT_PFZ_AMPLIFICATION_RISK"}
    apt, sum_act, sum_full, amps = next((c for c in cases if c["is_flagged_aptusdt_case"]), None), sum(c["actual_loss_e8"] for c in cases), sum(c["implied_full_clip_loss_e8"] for c in cases), [c["clip_amplification_x"] for c in cases]
    return {
        "epistemic_tags": ["[EMPIRICAL_REAL_137H]", "[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]", "[INFERENCE]"],
        "definition": {"fill_ratio_min": PFZ_FILL_MIN, "fill_ratio_max": PFZ_FILL_MAX, "age_h_min": PFZ_AGE_H_MIN, "mae_bps_min": PFZ_MAE_BPS_MIN, "scope": "10_M3_M5_ARMS_X_4_REAL_TIERS_40_PORTFOLIOS_ZERO_M4"},
        "census_summary": {"n_pfz": n_pfz, "n_closed": sum(1 for c in cases if c["status"] == "CLOSED"), "n_open": sum(1 for c in cases if c["status"] == "OPEN"),
                           "n_m3": sum(1 for c in cases if c["family"] == "M3"), "n_m5": sum(1 for c in cases if c["family"] == "M5"), "n_eff_physical": len(phys_buckets), "m4_rows_excluded_assertion": 0,
                           "aptusdt_t100_tid649_flagged": apt is not None, "aptusdt_t100_tid649_summary": None if apt is None else {k: apt[k] for k in ("arm", "tier", "trade_id", "symbol", "fill_pct", "clip_amplification_x", "age_h", "mae_bps", "actual_loss_usd", "implied_full_clip_loss_usd")},
                           "sensitivity_fill_0_15_to_0_45": {"n_total": wide_cnt[0] + wide_cnt[1], "n_closed": wide_cnt[0], "n_open": wide_cnt[1], "extra_in_0_35_to_0_45": wide_cnt[2]}},
        "empirical_recovery_rates": {"n_total": n_pfz, "n_tp_be_closed": n_tp_be, "n_forced_closed": n_forced, "n_liq": n_liq, "n_open_censored": sum(1 for _, x in aj_recs if x == "CENSORED"),
                                     "LB_rec_pct": _pct(n_tp_be, n_pfz, 4), "AJ_137h_pct": aj["aj_137h_pct"], "km_137h_rec_pct": aj["km_137h_rec_pct"], "obs_liq_pct": _pct(n_liq, n_pfz, 4), "aj_detail": aj},
        "exposure_amplification_and_manski_bounds": {"epistemic_tags": ["[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"], "mean_fill_ratio": _r(sum(c["fill_ratio"] for c in cases) / max(n_pfz, 1), 4),
                                                     "mean_clip_amplification_x": _r(sum(amps) / max(len(amps), 1), 4), "min_clip_amplification_x": min(amps, default=0.0), "max_clip_amplification_x": max(amps, default=0.0),
                                                     "sum_actual_loss_e8": sum_act, "sum_actual_loss_usd": usd_e8(sum_act), "sum_implied_full_clip_loss_e8": sum_full, "sum_implied_full_clip_loss_usd": usd_e8(sum_full),
                                                     "aggregate_cost_asymmetry_ratio": _r(sum_act / sum_full, 4) if sum_full != 0 else 0.0, "manski_pess_e8": agg_pess, "base_e8": agg_base, "manski_opt_e8": agg_opt,
                                                     "manski_pess_usd": usd_e8(agg_pess), "base_usd": usd_e8(agg_base), "manski_opt_usd": usd_e8(agg_opt),
                                                     "monotonic_assert": (agg_pess <= agg_base <= agg_opt) and all(c["cut48_counterfactual"]["monotonic_pess_le_base_le_opt"] for c in cases)},
        "power_and_placebo_gate": gate, "cases": cases,
    }

def run_mod_r4_cadence_and_pfz(vault_dir: Path) -> dict[str, Any]:
    """Execute Mod R4 (clean cadence, PA-02, M3 replacement CF) and PFZ census on 137.60h vault."""
    data = _load_vault_m3m5(Path(vault_dir))
    return sanitize_json({"module": "mod_r4_cadence_and_pfz", "epistemic_tags": ["[EMPIRICAL_REAL_137H]", "[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]", "[INFERENCE]"],
                          "integrity": data["integrity"], "r4_cadence_and_pa02": _build_r4_cadence_and_pa02(data), "pfz_chronic_partial_zombies": _build_pfz_block(data)})

__all__ = ["run_mod_r4_cadence_and_pfz"]
