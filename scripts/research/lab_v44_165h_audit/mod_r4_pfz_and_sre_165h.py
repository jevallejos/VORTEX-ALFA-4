"""VORTEX-ALFA-4.4 — Mod R4 Clean Cadence, L5 Alerts, PA-02, M3 CF, PFZ Census & SRE 165h Verification."""
from __future__ import annotations

import bisect, json, math, random, re, statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from . import (CLIP_DEN, CLIP_NUM, E8, EPISTEMIC_TAGS, HOUR_NS, INTERMEDIATE_CUT_HOURS, M3_11_SYMS, M5_HEAVY_17_SYMS, MAX_OPEN_SLOTS, MAX_SLOTS_PER_SIDE, MEMORY_HIGH_MIB, MEMORY_MAX_MIB, NO_TOUCH_PROD_HOST, OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, REAL_TIERS, TIER_W0_E8, WEB_MEMORY_HIGH_MIB, WEB_MEMORY_MAX_MIB, eval_h43_09_l5_e2, sanitize_json, usd_e8)

M3_ARMS, M5_ARMS = ("M3Ref", "M3CycleV2", "M3TargetV3", "M3Target01", "M3Manual"), ("M5HeavyRef", "M5HeavyCycleV2", "M5HeavyTargetV3", "M5HeavyTarget01", "M5Manual")
M3M5_ARMS, CLEAN_M3, CLEAN_M5 = M3_ARMS + M5_ARMS, ("M3Ref", "M3CycleV2"), ("M5HeavyRef", "M5HeavyCycleV2")
M3M5_SET, REAL_TIER_SET, M5_SYM_SET, CLEAN_ARMS, CLEAN_SET = frozenset(M3M5_ARMS), frozenset(REAL_TIERS), frozenset(M5_HEAVY_17_SYMS), CLEAN_M3 + CLEAN_M5, frozenset(CLEAN_M3 + CLEAN_M5)
ARM_FAMILY, ARM_DIR = {**{a: "M3" for a in M3_ARMS}, **{a: "M5" for a in M5_ARMS}}, {"M3Ref": "M3_Ref", "M3CycleV2": "M3_CycleV2", "M3TargetV3": "M3_TargetV3", "M3Target01": "M3_Target01", "M3Manual": "M3_Manual", "M5HeavyRef": "M5_Heavy_Ref", "M5HeavyCycleV2": "M5_Heavy_CycleV2", "M5HeavyTargetV3": "M5_Heavy_TargetV3", "M5HeavyTarget01": "M5_Heavy_Target01", "M5Manual": "M5_Manual"}
TAKER_EXITS, PA02_KEYS = frozenset({"PruneEmergency", "CycleFlushV2", "CycleTargetFlush", "IsolatedLiquidation"}), ("stale_entry_cancels_count", "post_only_rejects_count", "queue_aborts_count", "trades_closed")
PFZ_FILL_MIN, PFZ_FILL_MAX, PFZ_WIDE_MAX, PFZ_AGE_H_MIN, PFZ_MAE_BPS_MIN = 0.15, 0.35, 0.45, 48.0, 400.0
LIQ_ADVERSE_BPS, PLACEBO_SEED, PLACEBO_DRAWS, RUST_U32_SENTINEL, L5_ALERT_USD, MIB_B, GIB_MIB = 1944.5, 44165, 500, 4294967295, 5000.0, 1_048_576.0, 1024.0
STAT_KEYS, EVENT_KEYS = ("anon", "file", "inactive_file", "active_file", "slab"), ("low", "high", "max", "oom", "oom_kill", "oom_group_kill", "sock_throttled")
_FREE_MEM, _FREE_SW = ("mem_total_mib", "mem_used_mib", "mem_free_mib", "mem_shared_mib", "mem_buff_cache_mib", "mem_available_mib"), ("swap_total_mib", "swap_used_mib", "swap_free_mib")
_UNIT_MIB, _PROC_MAP = {"": 1.0 / MIB_B, "K": 1.0 / 1024.0, "M": 1.0, "G": 1024.0, "T": 1_048_576.0}, {"VmPeak": "vm_peak_kib", "VmSize": "vm_size_kib", "VmRSS": "vm_rss_kib", "RssAnon": "rss_anon_kib", "RssFile": "rss_file_kib", "RssShmem": "rss_shmem_kib", "Threads": "threads"}
_SIZE_RE, _PROC_KV_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([KMGT]?)(?:i?B)?\s*$", re.I), re.compile(r"^(VmPeak|VmSize|VmRSS|RssAnon|RssFile|RssShmem|Threads):\s+(\d+)")
_WEB_PS_RE, _PS112_RE = re.compile(r"^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+([0-9.]+)\s+(\S+)\s+(.+?)\s*$"), re.compile(r"^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\S+)\s+(.+?)\s*$")

def _si(v: Any, d: int = 0) -> int:
    try: return int(str(v).strip()) if (v is not None and not isinstance(v, bool)) else d
    except (TypeError, ValueError): return d
def _sf(v: Any, d: float = 0.0) -> float:
    try: return x if (v is not None and not isinstance(v, bool) and math.isfinite(x := float(str(v).strip()))) else d
    except (TypeError, ValueError): return d
def _r(v: float, nd: int = 4) -> float: return round(float(v), nd) if math.isfinite(float(v)) else 0.0
def _pct(num: float, den: float, nd: int = 4) -> float: return _r(100.0 * num / den, nd) if den > 0 else 0.0
def _med(vals: list[float], nd: int = 4) -> float: return _r(statistics.median(vals), nd) if vals else 0.0
def _fee_e8(not_e8: int, is_taker: bool) -> int: return 0 if not_e8 <= 0 else (int(not_e8) * (55_000 if is_taker else 20_000) + 99_999_999) // 100_000_000
def _is_taker_exit(tr: dict[str, Any], exit_not_e8: int) -> bool: return (str(tr.get("exit_reason") or "") in TAKER_EXITS) or (exit_not_e8 > 0 and (_si(tr.get("fee_out_e8")) * 10_000 > exit_not_e8 * 2.05))
def _open_fill_ratio(op: dict[str, Any], tier: str) -> float:
    if (fr_bps := op.get("fill_ratio_bps")) is not None and not isinstance(fr_bps, bool) and _si(fr_bps) > 0: return _si(fr_bps) / 10_000.0
    eff, not_e8 = (TIER_W0_E8[tier] * CLIP_NUM) // CLIP_DEN, (_si(op.get("qty_e8")) * _si(op.get("entry_px_e8"))) // E8
    return (not_e8 / eff) if (eff > 0 and not_e8 > 0) else 1.0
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
def _aalen_johansen_165h(records: list[tuple[float, str]]) -> dict[str, float]:
    if not records: return {"aj_165h_pct": 0.0, "km_165h_rec_pct": 0.0, "aj_forced_pct": 0.0, "aj_liq_pct": 0.0, "aj_open_pct": 100.0, "sum_check_pct": 100.0}
    by_t: dict[float, list[int]] = defaultdict(lambda: [0, 0, 0, 0]); imap = {"GREEN": 0, "LIQ": 1, "FORCED": 2, "CENSORED": 3}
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
    return {"aj_165h_pct": ag, "km_165h_rec_pct": _r(100.0 * (1.0 - km_s), 4), "aj_forced_pct": af, "aj_liq_pct": al, "aj_open_pct": ao, "sum_check_pct": _r(ag + al + af + ao, 4)}

def _load_vault_m3m5(vault_dir: Path) -> dict[str, Any]:
    vdir = Path(vault_dir); latest = json.loads((vdir / "latest_state.json").read_text(encoding="utf-8"))
    snaps = {(a, t): s for s in (latest.get("snapshots") or ()) if (a := str(s.get("arm") or "")) in M3M5_SET and (t := str(s.get("tier") or "")) in REAL_TIER_SET}
    open_pos = [op for op in (latest.get("open_positions") or ()) if str(op.get("arm") or "") in M3M5_SET and str(op.get("tier") or "") in REAL_TIER_SET]
    max_drift, trunc_tot, corrupt_mid, trunc_by_file = max([abs(_si(latest.get("global_max_abs_drift_e8")))] + [abs(_si(s.get("max_abs_drift_e8"))) for s in snaps.values()]), 0, 0, {}
    def _trk(rel: str, cnt: list[int]) -> None:
        nonlocal trunc_tot, corrupt_mid; trunc_tot += cnt[0]; corrupt_mid += cnt[1]
        if cnt[0]: trunc_by_file[rel] = cnt[0]
    trades, pfz_keys, open_pfz_by_arm, pfz_sv = [], set(), defaultdict(list), {}
    for arm in M3M5_ARMS:
        dname, c = ARM_DIR[arm], [0, 0]
        for tr in _stream_jsonl(vdir / dname / "trades.jsonl", c):
            t_arm, tier = str(tr.get("arm") or arm), str(tr.get("tier") or "")
            if t_arm not in M3M5_SET or tier not in REAL_TIER_SET: continue
            tr["arm"] = t_arm; max_drift = max(max_drift, abs(_si(tr.get("drift_e8")))); trades.append(tr)
            if PFZ_FILL_MIN <= _sf(tr.get("fill_ratio"), 1.0) <= PFZ_FILL_MAX and (_si(tr.get("hold_ns")) / HOUR_NS) >= PFZ_AGE_H_MIN and abs(_sf(tr.get("mae_bps"))) >= PFZ_MAE_BPS_MIN: pfz_keys.add((t_arm, tier, _si(tr.get("trade_id"))))
        _trk(f"{dname}/trades.jsonl", c)
    for op in open_pos:
        arm, tier = str(op.get("arm") or ""), str(op.get("tier") or "")
        if PFZ_FILL_MIN <= _open_fill_ratio(op, tier) <= PFZ_FILL_MAX and (_sf(op.get("hold_secs")) / 3600.0) >= PFZ_AGE_H_MIN and abs(_sf(op.get("mae_bps"))) >= PFZ_MAE_BPS_MIN:
            k = (arm, tier, _si(op.get("trade_id"))); pfz_keys.add(k); pfz_sv[k] = [0, 0, 0]; open_pfz_by_arm[arm].append((k, tier, str(op.get("symbol") or ""), str(op.get("side") or ""), _si(op.get("entry_ts_ns"))))
    bc01_clean: dict[tuple[str, str], int] = defaultdict(int); qa_clean: dict[tuple[str, str], int] = defaultdict(int); pfz_fund: dict[tuple[str, str, int], list[tuple[int, int]]] = defaultdict(list)
    for arm in M3M5_ARMS:
        dname, c, is_clean, op_list = ARM_DIR[arm], [0, 0], arm in CLEAN_SET, open_pfz_by_arm.get(arm, ())
        for ev in _stream_jsonl(vdir / dname / "events.jsonl", c):
            if (et := ev.get("event_type")) not in ("slot_veto_signal", "queue_abort", "funding_settlement") or (ea := str(ev.get("arm") or arm)) not in M3M5_SET or (etr := str(ev.get("tier") or "")) not in REAL_TIER_SET: continue
            if et == "funding_settlement" and (fk := (ea, etr, _si(ev.get("trade_id")))) in pfz_keys: pfz_fund[fk].append((_si(ev.get("ts_ns")), _si(ev.get("funding_cost_e8"))))
            elif et == "queue_abort" and is_clean: qa_clean[(ea, str(ev.get("symbol") or ""))] += 1
            elif et == "slot_veto_signal":
                esym, eside, ets_ev, vk = str(ev.get("symbol") or ""), str(ev.get("side") or ""), _si(ev.get("ts_ns")), str(ev.get("veto_kind") or "")
                if is_clean: bc01_clean[(ea, esym)] += 1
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
    return {"snaps": snaps, "trades": trades, "open_pos": open_pos, "bc01_clean": bc01_clean, "qa_clean": qa_clean, "pfz_fund": pfz_fund, "pfz_sv": pfz_sv, "m1_bars": m1_bars, "m1_ts": m1_ts, "med_same_l5": med_same_l5, "uptime_h": up_s / 3600.0, "eof_ts_ns": eof_ts,
            "integrity": {"vault_dir": str(vdir), "run_id": str(latest.get("run_id") or ""), "engine_version": str(latest.get("engine_version") or ""), "pulse_seq": _si(latest.get("pulse_seq")), "ts_ns": _si(latest.get("ts_ns")), "eof_ts_ns": eof_ts, "uptime_secs": up_s, "uptime_h": _r(up_s / 3600.0, 4), "arms_loaded": len(M3M5_ARMS), "portfolios_loaded": len(snaps), "m4_rows_excluded_assertion": m4_assert, "drift_e8": max_drift, "corrupt_mid": corrupt_mid, "truncated_tail_lines": trunc_tot, "truncated_tail_by_file": trunc_by_file, "closed_trades_m3m5": len(trades), "open_positions_m3m5": len(open_pos), "market_1m_pulses": m1_pulses}}

def _e2_slip(tr: dict[str, Any], m1_bars: dict[str, Any], m1_ts: dict[str, Any]) -> tuple[bool, int]:
    qty, xpx = _si(tr.get("qty_e8")), _si(tr.get("exit_px_e8")); ex_not = (qty * xpx) // E8 if (qty > 0 and xpx > 0) else _si(tr.get("filled_notional_e8"))
    if not _is_taker_exit(tr, ex_not): return False, 0
    sym, side = str(tr.get("symbol") or ""), str(tr.get("side") or ""); bar = _nearest_bar(m1_bars.get(sym, []), m1_ts.get(sym, []), _si(tr.get("close_ts_ns")))
    return True, eval_h43_09_l5_e2(ex_not, min((v for v in ((bar[4] if side == "Long" else bar[5]) if bar else 0, _si(tr.get("exit_opp_l5_e8"))) if v > 0), default=0))[2]

def _build_r4_cadence_and_pa02(data: dict[str, Any]) -> dict[str, Any]:
    up_h, m1_bars, m1_ts, med_l5 = data["uptime_h"], data["m1_bars"], data["m1_ts"], data["med_same_l5"]
    def _sym_block(arms: tuple[str, ...], syms: tuple[str, ...], ref_arm: str, v2_arm: str) -> dict[str, Any]:
        aset, n_ports = frozenset(arms), len(arms) * len(REAL_TIERS)
        acc = {s: {"tr": 0, "tr_ref": 0, "tr_v2": 0, "wins": 0, "rn": 0, "upnl": 0, "op": 0, "slip": 0, "tk": 0, "qw": []} for s in syms}
        for tr in data["trades"]:
            if tr["arm"] not in aset or (sym := str(tr.get("symbol") or "")) not in acc: continue
            a, net = acc[sym], _si(tr.get("net_e8")); is_tk, slip = _e2_slip(tr, m1_bars, m1_ts)
            a["tr"] += 1; a["tr_ref"] += int(tr["arm"] == ref_arm); a["tr_v2"] += int(tr["arm"] == v2_arm); a["wins"] += int(net > 0); a["rn"] += net; a["tk"] += int(is_tk); a["slip"] += slip
            if (qw := tr.get("exit_queue_wait_ms")) is not None and not isinstance(qw, bool) and 0 <= (qwi := _si(qw, -1)) < RUST_U32_SENTINEL: a["qw"].append(float(qwi))
        for op in data["open_pos"]:
            if op["arm"] in aset and (sym := str(op.get("symbol") or "")) in acc: acc[sym]["op"] += 1; acc[sym]["upnl"] += _si(op.get("upnl_e8"))
        tot_tr, rows = sum(a["tr"] for a in acc.values()), []
        for sym in syms:
            a, l5v = acc[sym], med_l5.get(sym, 0.0); e1, e2 = a["rn"] + a["upnl"], a["rn"] + a["upnl"] - a["slip"]
            if e2 > e1: raise AssertionError(f"E2 > E1 for {sym}")
            rows.append({"symbol": sym, "trades": a["tr"], "trades_ref": a["tr_ref"], "trades_v2": a["tr_v2"], "trades_per_h": _r(a["tr"] / up_h, 4), "trades_per_h_per_port": _r(a["tr"] / (up_h * n_ports), 5), "pct_of_universe": _pct(a["tr"], tot_tr, 4), "win_rate_pct": _pct(a["wins"], a["tr"], 4), "realized_net_e8": a["rn"], "realized_net_usd": usd_e8(a["rn"]), "open_upnl_e8": a["upnl"], "open_upnl_usd": usd_e8(a["upnl"]), "open_count": a["op"], "e1_mtm_e8": e1, "e1_mtm_usd": usd_e8(e1), "e2_l5_slip_e8": a["slip"], "e2_l5_slip_usd": usd_e8(a["slip"]), "taker_exits_count": a["tk"], "e2_mtm_e8": e2, "e2_mtm_usd": usd_e8(e2), "med_same_l5_usd": l5v, "l5_lt_5000_alert": bool(l5v < L5_ALERT_USD), "med_exit_qwait_ms": _med(a["qw"], 2), "bc01_vetoes": sum(data["bc01_clean"].get((arm, sym), 0) for arm in arms), "qa_aborts": sum(data["qa_clean"].get((arm, sym), 0) for arm in arms)})
        rows.sort(key=lambda r: (-r["trades"], r["symbol"])); t_rn, t_up, t_sl = sum(r["realized_net_e8"] for r in rows), sum(r["open_upnl_e8"] for r in rows), sum(r["e2_l5_slip_e8"] for r in rows); t_e1, t_e2 = t_rn + t_up, t_rn + t_up - t_sl
        return {"arms": list(arms), "n_clean_ports": n_ports, "symbols_count": len(rows), "symbols": rows, "totals": {"trades": tot_tr, "trades_per_h": _r(tot_tr / up_h, 4), "trades_per_h_per_port": _r(tot_tr / (up_h * n_ports), 5), "open_count": sum(r["open_count"] for r in rows), "realized_net_e8": t_rn, "realized_net_usd": usd_e8(t_rn), "open_upnl_e8": t_up, "open_upnl_usd": usd_e8(t_up), "e1_mtm_e8": t_e1, "e1_mtm_usd": usd_e8(t_e1), "e2_l5_slip_e8": t_sl, "e2_l5_slip_usd": usd_e8(t_sl), "e2_mtm_e8": t_e2, "e2_mtm_usd": usd_e8(t_e2), "bc01_vetoes": sum(r["bc01_vetoes"] for r in rows), "qa_aborts": sum(r["qa_aborts"] for r in rows), "l5_lt_5000_alerts_count": sum(1 for r in rows if r["l5_lt_5000_alert"])}}
    m3_comb, m5_comb = _sym_block(CLEAN_M3, M3_11_SYMS, "M3Ref", "M3CycleV2"), _sym_block(CLEAN_M5, M5_HEAVY_17_SYMS, "M5HeavyRef", "M5HeavyCycleV2")
    l5_m3, l5_m5 = [{"symbol": r["symbol"], "med_same_l5_usd": r["med_same_l5_usd"]} for r in m3_comb["symbols"] if r["l5_lt_5000_alert"]], [{"symbol": r["symbol"], "med_same_l5_usd": r["med_same_l5_usd"]} for r in m5_comb["symbols"] if r["l5_lt_5000_alert"]]
    l5_m5_syms = sorted(x["symbol"] for x in l5_m5)
    pa02_row = lambda st, po, qa, tc: {"stale_entry_cancels_count": st, "post_only_rejects_count": po, "queue_aborts_count": qa, "trades_closed": tc, "cancel_to_fill_ratio": _r((st + po + qa) / max(tc, 1), 4), "stale_per_trade": _r(st / max(tc, 1), 4), "qa_per_trade": _r(qa / max(tc, 1), 4), "post_only_per_trade": _r(po / max(tc, 1), 4)}
    pa02_arms = {arm: {"tiers": (tm := {t: pa02_row(*(_si(data["snaps"].get((arm, t), {}).get(k)) for k in PA02_KEYS)) for t in REAL_TIERS}), "arm_total": pa02_row(*(sum(v[k] for v in tm.values()) for k in PA02_KEYS))} for arm in CLEAN_ARMS}
    pa02_univ = {lbl: pa02_row(*(sum(pa02_arms[a]["arm_total"][k] for a in grp) for k in PA02_KEYS)) for lbl, grp in (("M3_clean_total", CLEAN_M3), ("M5_clean_total", CLEAN_M5))}
    m3_by_s, m5_by_s, m3_btr, m3_be2 = {r["symbol"]: r for r in m3_comb["symbols"]}, {r["symbol"]: r for r in m5_comb["symbols"]}, m3_comb["totals"]["trades"], m3_comb["totals"]["e2_mtm_e8"]
    def _cf(drop_s: tuple[str, ...], add_s: tuple[str, ...]) -> dict[str, Any]:
        d_tr, d_e2, a_tr, a_e2 = sum(m3_by_s[s]["trades"] for s in drop_s), sum(m3_by_s[s]["e2_mtm_e8"] for s in drop_s), sum(m5_by_s[s]["trades"] for s in add_s), sum(m5_by_s[s]["e2_mtm_e8"] for s in add_s); dlt_tr, dlt_e2 = a_tr - d_tr, a_e2 - d_e2
        mk = lambda tr, e2, syms, src: {"trades": tr, "trades_per_h": _r(tr / up_h, 4), "trades_per_h_per_port": _r(tr / (up_h * 8), 5), "e2_mtm_e8": e2, "e2_mtm_usd": usd_e8(e2), "by_symbol": {s: {"trades": src[s]["trades"], "trades_per_h": src[s]["trades_per_h"], "e2_mtm_usd": src[s]["e2_mtm_usd"]} for s in syms}}
        return {"epistemic_tags": ["[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"], "dropped_syms": list(drop_s), "added_syms": list(add_s), "dropped": mk(d_tr, d_e2, drop_s, m3_by_s), "added": mk(a_tr, a_e2, add_s, m5_by_s), "net_trades_delta": dlt_tr, "net_cadence_delta_trades_per_h": _r(dlt_tr / up_h, 4), "net_cadence_delta_trades_per_h_per_port": _r(dlt_tr / (up_h * 8), 5), "net_cadence_delta_pct": _pct(dlt_tr, m3_btr, 4), "net_e2_mtm_delta_e8": dlt_e2, "net_e2_mtm_delta_usd": usd_e8(dlt_e2), "post_replacement_trades": m3_btr + dlt_tr, "post_replacement_trades_per_h": _r((m3_btr + dlt_tr) / up_h, 4), "post_replacement_e2_mtm_usd": usd_e8(m3_be2 + dlt_e2)}
    full_32 = _cf(("ADAUSDT", "XLMUSDT", "DOTUSDT"), ("LTCUSDT", "HBARUSDT"))
    return {"epistemic_tags": ["[EMPIRICAL_REAL_165H]", "[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"], "qa_aborts_events_scope": "TIER100_ONLY_IN_EVENTS_JSONL",
            "M3_11": {"combined_ref_v2": m3_comb, "M3Ref": _sym_block(("M3Ref",), M3_11_SYMS, "M3Ref", "M3CycleV2"), "M3CycleV2": _sym_block(("M3CycleV2",), M3_11_SYMS, "M3Ref", "M3CycleV2")},
            "M5_HEAVY_17": {"combined_ref_v2": m5_comb, "M5HeavyRef": _sym_block(("M5HeavyRef",), M5_HEAVY_17_SYMS, "M5HeavyRef", "M5HeavyCycleV2"), "M5HeavyCycleV2": _sym_block(("M5HeavyCycleV2",), M5_HEAVY_17_SYMS, "M5HeavyRef", "M5HeavyCycleV2")},
            "l5_depth_alerts_lt_5000": {"threshold_usd": L5_ALERT_USD, "M3_11_count": len(l5_m3), "M3_11_symbols": sorted(x["symbol"] for x in l5_m3), "M3_11_detail": l5_m3, "M5_HEAVY_17_count": len(l5_m5), "M5_HEAVY_17_symbols": l5_m5_syms, "M5_HEAVY_17_detail": l5_m5, "aaveusdt_and_opusdt_flagged": ("AAVEUSDT" in l5_m5_syms) and ("OPUSDT" in l5_m5_syms)},
            "pa02_portfolio_breakdown": {"pa02_granularity": "PORTFOLIO_LEVEL_ONLY_IN_LATEST_STATE", "cancel_to_fill_formula": "(stale_entry_cancels_count + post_only_rejects_count + queue_aborts_count) / max(trades_closed, 1)", "by_arm": pa02_arms, "by_universe": pa02_univ},
            "m3_replacement_counterfactual": {"epistemic_tags": ["[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"], "scaling_basis": "1:1 per-portfolio scaling (M5 clean Ref+V2 8 ports -> M3 clean Ref+V2 8 ports, identical 4-tier composition).", "max_open_slots": MAX_OPEN_SLOTS, "max_slots_per_side": MAX_SLOTS_PER_SIDE, "slot_cap_interaction_caveat": f"Additive static proxy; does NOT model dynamic {MAX_OPEN_SLOTS} slots / {MAX_SLOTS_PER_SIDE} por lado contention, queue priority shifts, or capital reallocation interactions.", "m3_baseline_clean_8ports": {"trades": m3_btr, "trades_per_h": m3_comb["totals"]["trades_per_h"], "trades_per_h_per_port": m3_comb["totals"]["trades_per_h_per_port"], "e2_mtm_e8": m3_be2, "e2_mtm_usd": usd_e8(m3_be2)}, "dropped_3": full_32["dropped"], "added_2": full_32["added"], "net_cadence_delta_trades_per_h": full_32["net_cadence_delta_trades_per_h"], "net_cadence_delta_trades_per_h_per_port": full_32["net_cadence_delta_trades_per_h_per_port"], "net_cadence_delta_pct": full_32["net_cadence_delta_pct"], "net_e2_mtm_delta_e8": full_32["net_e2_mtm_delta_e8"], "net_e2_mtm_delta_usd": full_32["net_e2_mtm_delta_usd"],
                                              "scenarios": {"2_for_2_ADA_XLM_to_LTC_HBAR": _cf(("ADAUSDT", "XLMUSDT"), ("LTCUSDT", "HBARUSDT")), "3_for_2_ADA_XLM_DOT_to_LTC_HBAR": full_32, "2_for_2_ADA_DOT_to_LTC_HBAR": _cf(("ADAUSDT", "DOTUSDT"), ("LTCUSDT", "HBARUSDT")), "2_for_2_XLM_DOT_to_LTC_HBAR": _cf(("XLMUSDT", "DOTUSDT"), ("LTCUSDT", "HBARUSDT"))}}}

def _build_pfz_block(data: dict[str, Any]) -> dict[str, Any]:
    up_h, eof_ts, m1_bars, m1_ts = data["uptime_h"], data["eof_ts_ns"], data["m1_bars"], data["m1_ts"]
    win_net_pt: dict[tuple[str, str], int] = defaultdict(int)
    for tr in data["trades"]:
        if (n := _si(tr.get("net_e8"))) > 0: win_net_pt[(tr["arm"], tr["tier"])] += n
    raw_pfz, wide_cnt = [], [0, 0, 0]
    for is_open, seq in ((False, data["trades"]), (True, data["open_pos"])):
        for rec in seq:
            arm, tier = str(rec.get("arm") or ""), str(rec.get("tier") or "")
            fr, age_h, mae = (_open_fill_ratio(rec, tier) if is_open else _sf(rec.get("fill_ratio"), 1.0)), (_sf(rec.get("hold_secs")) / 3600.0 if is_open else _si(rec.get("hold_ns")) / HOUR_NS), abs(_sf(rec.get("mae_bps")))
            if not (PFZ_FILL_MIN <= fr <= PFZ_WIDE_MAX and age_h >= PFZ_AGE_H_MIN and mae >= PFZ_MAE_BPS_MIN): continue
            wide_cnt[int(is_open)] += 1
            if fr > PFZ_FILL_MAX: wide_cnt[2] += 1; continue
            tid, sym, side, qty = _si(rec.get("trade_id")), str(rec.get("symbol") or ""), str(rec.get("side") or ""), _si(rec.get("qty_e8"))
            base = {"status": "OPEN" if is_open else "CLOSED", "arm": arm, "tier": tier, "trade_id": tid, "symbol": sym, "side": side, "qty_e8": qty, "entry_px_e8": _si(rec.get("entry_px_e8")), "age_h": age_h, "mae_bps": mae, "fill_ratio": fr}
            if is_open:
                mpx, sv, ebar = _si(rec.get("mark_px_e8")), data["pfz_sv"].get((arm, tier, tid), [0, 0, 0]), _nearest_bar(m1_bars.get(sym, []), m1_ts.get(sym, []), eof_ts)
                raw_pfz.append({**base, "end_px_e8": mpx, "entry_ts_ns": _si(rec.get("entry_ts_ns")), "end_ts_ns": eof_ts, "exit_reason": "OPEN_CENSORED_165H", "actual_loss_e8": _si(rec.get("upnl_e8")) - _si(rec.get("open_fee_e8")) - _si(rec.get("open_fund_e8")), "actual_e2_slip_e8": eval_h43_09_l5_e2((qty * mpx) // E8, (ebar[4] if side == "Long" else ebar[5]) if ebar else 0)[2], "fee_in_e8": _si(rec.get("open_fee_e8")), "funding_e8": _si(rec.get("open_fund_e8")), "bc01_vetoes_caused": sv[0], "bc01_t100": sv[1], "bc01_port_cap": sv[2]})
            else:
                raw_pfz.append({**base, "end_px_e8": _si(rec.get("exit_px_e8")), "entry_ts_ns": _si(rec.get("first_fill_ts_ns")) or _si(rec.get("order_sent_ts_ns")), "end_ts_ns": _si(rec.get("close_ts_ns")), "exit_reason": str(rec.get("exit_reason") or ""), "actual_loss_e8": _si(rec.get("net_e8")), "actual_e2_slip_e8": _e2_slip(rec, m1_bars, m1_ts)[1], "fee_in_e8": _si(rec.get("fee_in_e8")), "funding_e8": _si(rec.get("funding_e8")), "bc01_vetoes_caused": _si(rec.get("vetoes_caused_while_open")), "bc01_t100": None, "bc01_port_cap": None})
    raw_pfz.sort(key=lambda x: (0 if x["status"] == "CLOSED" else 1, x["arm"], x["tier"], x["trade_id"]))
    cases, aj_recs, phys_buckets, agg_pess, agg_base, agg_opt = [], [], set(), 0, 0, 0
    for c in raw_pfz:
        arm, tier, tid, sym, side = c["arm"], c["tier"], c["trade_id"], c["symbol"], c["side"]; sign, fr, epx, qty = (1 if side == "Long" else -1), c["fill_ratio"], c["entry_px_e8"], c["qty_e8"]
        amp_x, act_e1, act_e2, imp_full = _r(1.0 / fr, 4), c["actual_loss_e8"], c["actual_loss_e8"] - c["actual_e2_slip_e8"], int(round(c["actual_loss_e8"] / fr))
        phys_buckets.add((sym, side, c["entry_ts_ns"] // (300 * 1_000_000_000))); bars, tsl = m1_bars.get(sym, []), m1_ts.get(sym, [])
        i0, i1, t48, run_mae, cut_idx = bisect.bisect_left(tsl, c["entry_ts_ns"]), bisect.bisect_right(tsl, c["end_ts_ns"]), c["entry_ts_ns"] + 48 * HOUR_NS, 0.0, None
        for idx in range(i0, i1):
            b = bars[idx]; run_mae = max(run_mae, sign * (epx - (b[1] if sign > 0 else b[2])) / max(epx, 1) * 10_000.0)
            if b[0] >= t48 and run_mae >= PFZ_MAE_BPS_MIN: cut_idx = idx; break
        if cut_idx is None and i1 > i0: cut_idx = max(i0, min(i1 - 1, bisect.bisect_left(tsl, t48)))
        cb = bars[cut_idx] if cut_idx is not None else None; cut_ts, cut_px, cut_l5 = ((cb[0], cb[3], cb[4] if sign > 0 else cb[5]) if cb else (t48, c["end_px_e8"], 0))
        cut_not, cut_gross = (qty * cut_px) // E8, (sign * (cut_px - epx) * qty) // E8
        cut_fout, cut_slip, f_evs = _fee_e8(cut_not, True), eval_h43_09_l5_e2(cut_not, cut_l5)[2], data["pfz_fund"].get((arm, tier, tid))
        fund48 = sum(fc for fts, fc in f_evs if fts <= cut_ts) if f_evs else int(round(c["funding_e8"] * min(1.0, 48.0 / max(c["age_h"], 1e-6))))
        cut48_e2 = cut_gross - c["fee_in_e8"] - cut_fout - fund48 - cut_slip; base_e8 = cut48_e2 - act_e2
        opt_carry = max(0, int(round((win_net_pt.get((arm, tier), 0) / (float(MAX_OPEN_SLOTS) * max(up_h, 1e-6))) * max(0.0, (c["end_ts_ns"] - cut_ts) / HOUR_NS))))
        opt_e8, post = base_e8 + opt_carry, (bars[cut_idx:i1] if cut_idx is not None else [])
        eof_px, wb = (post[-1][3] if post else c["end_px_e8"]), ((min(post, key=lambda b: b[1]) if sign > 0 else max(post, key=lambda b: b[2])) if post else cb)
        worst_px, worst_l5 = ((wb[1] if sign > 0 else wb[2], wb[4] if sign > 0 else wb[5]) if wb else (eof_px, cut_l5))
        adv_eof, adv_max, full_not = max(0.0, sign * (cut_px - eof_px) / max(cut_px, 1) * 10_000.0), max(0.0, sign * (cut_px - worst_px) / max(cut_px, 1) * 10_000.0), int(round(cut_not / fr))
        adv_loss_full = int(round(full_not * min(LIQ_ADVERSE_BPS, max(adv_eof, adv_max)) / 10_000.0)); rem_full = max(0, full_not - adv_loss_full)
        pess_loss = max(0, adv_loss_full + _fee_e8(full_not, False) + _fee_e8(rem_full, True) + eval_h43_09_l5_e2(rem_full, worst_l5)[2]); pess_e8 = base_e8 - pess_loss
        if not (pess_e8 <= base_e8 <= opt_e8) or ((cut48_e2 - act_e2) - base_e8) != 0: raise AssertionError(f"Manski/E8 invariant failed: {arm}|{tier}|{tid}")
        agg_pess += pess_e8; agg_base += base_e8; agg_opt += opt_e8
        aj_recs.append((c["age_h"], "CENSORED" if c["status"] == "OPEN" else ("LIQ" if c["exit_reason"] == "IsolatedLiquidation" else ("GREEN" if (act_e1 > 0 or "TakeProfit" in c["exit_reason"] or c["exit_reason"] == "BreakevenDecay") else "FORCED"))))
        cases.append({"status": c["status"], "arm": arm, "family": ARM_FAMILY[arm], "tier": tier, "trade_id": tid, "symbol": sym, "side": side, "is_flagged_aptusdt_case": arm == "M5HeavyCycleV2" and tier == "Tier100" and tid == 649 and sym == "APTUSDT", "entry_ts_ns": c["entry_ts_ns"], "end_ts_ns": c["end_ts_ns"], "age_h": _r(c["age_h"], 3), "mae_bps": _r(c["mae_bps"], 3), "exit_reason": c["exit_reason"], "fill_ratio": _r(fr, 6), "fill_pct": _r(100.0 * fr, 4), "clip_amplification_x": amp_x, "actual_loss_e8": act_e1, "actual_loss_usd": usd_e8(act_e1), "implied_full_clip_loss_e8": imp_full, "implied_full_clip_loss_usd": usd_e8(imp_full), "cost_asymmetry_ratio": _r(act_e1 / imp_full, 4) if imp_full != 0 else _r(fr, 4), "bc01_vetoes_caused": c["bc01_vetoes_caused"], "bc01_vetoes_arm_sym_side_tier100": c["bc01_t100"], "bc01_vetoes_portfolio_capacity_stream": c["bc01_port_cap"],
                      "cut48_counterfactual": {"cut_ts_ns": cut_ts, "cut_age_h": _r((cut_ts - c["entry_ts_ns"]) / HOUR_NS, 3), "cut_px_e8": cut_px, "cut_l5_e8": cut_l5, "cut_fee_out_e8": cut_fout, "cut_slip_e8": cut_slip, "fund_at_48h_e8": fund48, "cut48_e2_e8": cut48_e2, "cut48_e2_usd": usd_e8(cut48_e2), "actual_e2_e8": act_e2, "actual_e2_usd": usd_e8(act_e2), "eof_adverse_after_48h_bps": _r(adv_eof, 2), "max_adverse_after_48h_bps": _r(adv_max, 2), "opt_tp_carry_e8": opt_carry, "pess_reentry_full_clip_loss_e8": pess_loss, "manski_pess_e8": pess_e8, "base_e8": base_e8, "manski_opt_e8": opt_e8, "manski_pess_usd": usd_e8(pess_e8), "base_usd": usd_e8(base_e8), "manski_opt_usd": usd_e8(opt_e8), "monotonic_pess_le_base_le_opt": pess_e8 <= base_e8 <= opt_e8}})
    if not (agg_pess <= agg_base <= agg_opt): raise AssertionError("Aggregate Manski monotonicity failed")
    n_pfz, n_tp_be, n_liq, n_forced, aj = len(cases), sum(1 for _, x in aj_recs if x == "GREEN"), sum(1 for _, x in aj_recs if x == "LIQ"), sum(1 for _, x in aj_recs if x == "FORCED"), _aalen_johansen_165h(aj_recs)
    if n_pfz < 10: gate = {"n_pfz": n_pfz, "n_eff_physical": len(phys_buckets), "min_n_required": 10, "placebo_seed": PLACEBO_SEED, "power_status": "UNDERPOWERED_N_LT_10", "placebo_executed": False, "placebo_draws": 0, "placebo_p_value": None, "verdict": "DO_NOT_CUT_PFZ_AMPLIFICATION_RISK"}
    else:
        rng, deltas = random.Random(PLACEBO_SEED), [c["cut48_counterfactual"]["base_e8"] for c in cases]; obs = abs(sum(deltas))
        pval = _r((sum(1 for _ in range(PLACEBO_DRAWS) if abs(sum(d if rng.getrandbits(1) else -d for d in deltas)) >= obs) + 1) / (PLACEBO_DRAWS + 1), 6)
        gate = {"n_pfz": n_pfz, "n_eff_physical": len(phys_buckets), "min_n_required": 10, "placebo_seed": PLACEBO_SEED, "power_status": "EVALUABLE_N_GE_10", "placebo_executed": True, "placebo_draws": PLACEBO_DRAWS, "placebo_p_value": pval, "verdict": "REJECT_NULL_CUT_REVIEW" if (pval < 0.05 and agg_pess > 0) else "DO_NOT_CUT_PFZ_AMPLIFICATION_RISK"}
    apt, sum_act, sum_full, amps = next((c for c in cases if c["is_flagged_aptusdt_case"]), None), sum(c["actual_loss_e8"] for c in cases), sum(c["implied_full_clip_loss_e8"] for c in cases), [c["clip_amplification_x"] for c in cases]
    return {"epistemic_tags": list(EPISTEMIC_TAGS), "definition": {"fill_ratio_min": PFZ_FILL_MIN, "fill_ratio_max": PFZ_FILL_MAX, "age_h_min": PFZ_AGE_H_MIN, "mae_bps_min": PFZ_MAE_BPS_MIN, "scope": "10_M3_M5_ARMS_X_4_REAL_TIERS_40_PORTFOLIOS", "slot_cap": f"{MAX_OPEN_SLOTS} slots / {MAX_SLOTS_PER_SIDE} por lado"},
            "census_summary": {"n_pfz": n_pfz, "n_closed": sum(1 for c in cases if c["status"] == "CLOSED"), "n_open": sum(1 for c in cases if c["status"] == "OPEN"), "n_m3": sum(1 for c in cases if c["family"] == "M3"), "n_m5": sum(1 for c in cases if c["family"] == "M5"), "n_eff_physical": len(phys_buckets), "m4_rows_excluded_assertion": 0, "aptusdt_t100_tid649_flagged": apt is not None, "aptusdt_t100_tid649_status": apt["status"] if apt else "MISSING", "aptusdt_t100_tid649_summary": None if apt is None else {k: apt[k] for k in ("status", "arm", "tier", "trade_id", "symbol", "side", "fill_pct", "clip_amplification_x", "age_h", "mae_bps", "exit_reason", "actual_loss_usd", "implied_full_clip_loss_usd")}, "sensitivity_fill_0_15_to_0_45": {"n_total": wide_cnt[0] + wide_cnt[1], "n_closed": wide_cnt[0], "n_open": wide_cnt[1], "extra_in_0_35_to_0_45": wide_cnt[2]}},
            "empirical_recovery_rates": {"n_total": n_pfz, "n_tp_be_closed": n_tp_be, "n_forced_closed": n_forced, "n_liq": n_liq, "n_open_censored": sum(1 for _, x in aj_recs if x == "CENSORED"), "LB_rec_pct": _pct(n_tp_be, n_pfz, 4), "AJ_165h_pct": aj["aj_165h_pct"], "km_165h_rec_pct": aj["km_165h_rec_pct"], "obs_liq_pct": _pct(n_liq, n_pfz, 4), "aj_detail": aj},
            "exposure_amplification_and_manski_bounds": {"epistemic_tags": ["[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"], "mean_fill_ratio": _r(sum(c["fill_ratio"] for c in cases) / max(n_pfz, 1), 4), "mean_clip_amplification_x": _r(sum(amps) / max(len(amps), 1), 4), "min_clip_amplification_x": min(amps, default=0.0), "max_clip_amplification_x": max(amps, default=0.0), "sum_actual_loss_e8": sum_act, "sum_actual_loss_usd": usd_e8(sum_act), "sum_implied_full_clip_loss_e8": sum_full, "sum_implied_full_clip_loss_usd": usd_e8(sum_full), "aggregate_cost_asymmetry_ratio": _r(sum_act / sum_full, 4) if sum_full != 0 else 0.0, "manski_pess_e8": agg_pess, "base_e8": agg_base, "manski_opt_e8": agg_opt, "manski_pess_usd": usd_e8(agg_pess), "base_usd": usd_e8(agg_base), "manski_opt_usd": usd_e8(agg_opt), "monotonic_assert": (agg_pess <= agg_base <= agg_opt) and all(c["cut48_counterfactual"]["monotonic_pess_le_base_le_opt"] for c in cases)},
            "power_and_placebo_gate": gate, "cases": cases}

def _size_mib(tok: str) -> float: return _r(_sf(m.group(1)) * _UNIT_MIB.get(m.group(2).upper(), 0.0), 4) if (m := _SIZE_RE.match(tok or "")) else 0.0
def _etime_s(tok: str) -> int:
    if (s := (tok or "").strip()).isdigit(): return int(s)
    d, rest = (_si(s.split("-", 1)[0]), s.split("-", 1)[1]) if "-" in s else (0, s); p = [_si(x) for x in rest.split(":")]
    return (d * 86400 + p[0] * 3600 + p[1] * 60 + p[2]) if len(p) == 3 else ((d * 86400 + p[0] * 60 + p[1]) if len(p) == 2 else _si(s))
def _utc_s(utc_str: str) -> float | None:
    if not (s := (utc_str or "").strip().removesuffix("UTC").strip()): return None
    try: return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    except ValueError: return None
def _finalize_cg(raw: dict[str, Any], def_hi: float, def_mx: float) -> dict[str, Any]:
    h, st, pgsc, pgst = raw["hdr"], raw["stat"], raw["pgscan"], raw["pgsteal"]; cur, hi, mx, sw = h["memory.current"], h["memory.high"], h["memory.max"], h["memory.swap.current"]
    cm, hm, mm, den = _r(cur / MIB_B, 4), (_r(hi / MIB_B, 4) if hi > 0 else def_hi), (_r(mx / MIB_B, 4) if mx > 0 else def_mx), (float(cur) if cur > 0 else 0.0)
    return {"present": bool(raw["present"]), "cgroup_path": raw["path"], "memory_current_bytes": cur, "memory_high_bytes": hi, "memory_max_bytes": mx, "memory_swap_current_bytes": sw, "memory_current_mib": cm, "memory_high_mib": hm, "memory_max_mib": mm, "memory_swap_current_mib": _r(sw / MIB_B, 4), "headroom_to_high_mib": _r(hm - cm, 4), "headroom_to_max_mib": _r(mm - cm, 4), "pct_of_high": _r(100.0 * cm / hm, 2) if hm > 0 else 0.0, "pct_of_max": _r(100.0 * cm / mm, 2) if mm > 0 else 0.0, "memory_events_present": bool(raw["ev_on"]), "memory_events": dict(raw["ev"]), "memory_pressure_present": bool(raw["psi_on"]), "memory_pressure": raw["psi"], "memory_stat": {**st, "pgscan": pgsc, "pgsteal": pgst, "steal_to_scan_pct": _r(100.0 * pgst / pgsc, 4) if pgsc > 0 else None}, "memory_stat_mib": {**{k: _r(st[k] / MIB_B, 4) for k in STAT_KEYS}, "other_unaccounted": _r(max(0, cur - (st["anon"] + st["file"] + st["slab"])) / MIB_B, 4)}, "shares_of_current_pct": {f"{k}_pct": (_r(100.0 * st[k] / den, 4) if den > 0 else 0.0) for k in ("anon", "file", "inactive_file", "slab")}}

def parse_sre_memstat(text: str) -> dict[str, Any]:
    """Parse 165h/137h/115h/112h SRE cgroup v2 capture isolating cgroup_168h, cgroup_web, and web_proc."""
    utc_s, vdu_raw, vdu_path, m1m_p, vdu_mib, sec, cur_cg, pids, ps_rows = "", "", "", 0, 0.0, "header", "168h", {}, []
    cgs = {k: {"present": False, "path": "", "hdr": {"memory.current": 0, "memory.high": 0, "memory.max": 0, "memory.swap.current": 0}, "ev_on": False, "ev": {e: 0 for e in EVENT_KEYS}, "psi_on": False, "psi": {p: {"avg10": 0.0, "avg60": 0.0, "avg300": 0.0, "total_us": 0, "total_ms": 0.0} for p in ("some", "full")}, "stat": {s: 0 for s in STAT_KEYS}, "pgscan": 0, "pgsteal": 0} for k in ("168h", "web")}
    wproc: dict[str, Any] = {"present": False, "pid": 0, "ppid": 0, "rss_kib": 0, "rss_mib": 0.0, "vsz_kib": 0, "mem_pct": 0.0, "elapsed_str": "", "elapsed_secs": 0, "elapsed_h": 0.0, "command": "", "vm_peak_kib": 0, "vm_size_kib": 0, "vm_rss_kib": 0, "rss_anon_kib": 0, "rss_file_kib": 0, "rss_shmem_kib": 0, "threads": 0}
    free_m, df_r = {k: 0 for k in (*_FREE_MEM, *_FREE_SW)}, {"filesystem": "", "size": "", "used": "", "avail": "", "mounted_on": "", "use_pct": 0.0, "size_gib": 0.0, "used_gib": 0.0, "avail_gib": 0.0}
    for raw in text.replace("\r\n", "\n").splitlines():
        if not (ln := raw.strip()) or ln.startswith("==="): continue
        if ln.startswith("---"):
            low = ln.lower()
            if "cgroup 168h" in low or "cgroup web" in low: cur_cg, sec = ("web" if "cgroup web" in low else "168h"), "cg"; cgs[cur_cg]["present"], cgs[cur_cg]["path"] = True, (ln.split(":", 1)[1].rstrip("-").strip() if ":" in ln else "")
            elif any(k in low for k in ("memory.events", "memory.pressure", "memory.stat")):
                cur_cg, sec = ("web" if "web" in low else ("168h" if "168h" in low else cur_cg)), ("events" if "memory.events" in low else ("pressure" if "memory.pressure" in low else "stat"))
                if sec in ("events", "pressure"): cgs[cur_cg]["ev_on" if sec == "events" else "psi_on"] = True
            elif "web proc" in low: sec, wproc["present"] = "web_proc", True
            else: sec = next((s for h, s in (("free -m", "free"), ("df -h", "df"), ("ps rss", "ps"), ("vault", "vault")) if h in low), "other")
            continue
        pts = ln.split()
        if sec == "header":
            if ln.startswith("UTC:"): utc_s = ln.split(":", 1)[1].strip()
            elif ln.startswith("MARKET_1M_PULSES:"): m1m_p = _si(ln.split(":", 1)[1])
            elif ln.startswith("PIDS_BEFORE:"): pids.update({t.split("=", 1)[0].strip(): _si(t.split("=", 1)[1]) for t in ln.split(":", 1)[1].split() if "=" in t})
        elif sec in ("cg", "stat"):
            cg = cgs[cur_cg]
            if sec == "cg" and "=" in ln and (k := ln.split("=", 1)[0].strip()) in cg["hdr"]: cg["hdr"][k] = _si(ln.split("=", 1)[1])
            elif len(pts) >= 2 and pts[0] in ("pgscan", "pgsteal"): cg[pts[0]] = _si(pts[1])
            elif len(pts) >= 2 and pts[0] in cg["stat"]: cg["stat"][pts[0]] = _si(pts[1])
        elif sec == "events" and len(pts) >= 2 and pts[0] in cgs[cur_cg]["ev"]: cgs[cur_cg]["ev"][pts[0]] = _si(pts[1])
        elif sec == "pressure" and pts and pts[0] in cgs[cur_cg]["psi"]:
            row = cgs[cur_cg]["psi"][pts[0]]
            for k, v in (tok.split("=", 1) for tok in pts[1:] if "=" in tok):
                if k in ("avg10", "avg60", "avg300"): row[k] = _r(_sf(v), 4)
                elif k == "total": tus = _si(v); row["total_us"], row["total_ms"] = tus, _r(tus / 1000.0, 4)
        elif sec == "web_proc":
            if (mk := _PROC_KV_RE.match(ln)) is not None: wproc[_PROC_MAP[mk.group(1)]] = _si(mk.group(2))
            elif (mp := _WEB_PS_RE.match(raw)) is not None: rk, es = _si(mp.group(3)), _etime_s(mp.group(6)); wproc.update(pid=_si(mp.group(1)), ppid=_si(mp.group(2)), rss_kib=rk, rss_mib=_r(rk / 1024.0, 4), vsz_kib=_si(mp.group(4)), mem_pct=_r(_sf(mp.group(5)), 2), elapsed_str=mp.group(6), elapsed_secs=es, elapsed_h=_r(es / 3600.0, 4), command=mp.group(7).strip())
        elif sec == "free" and ((pts[0] == "Mem:" and len(pts) >= 7) or (pts[0] == "Swap:" and len(pts) >= 4)): free_m.update({k: _si(pts[i]) for i, k in enumerate(_FREE_MEM if pts[0] == "Mem:" else _FREE_SW, 1)})
        elif sec == "df" and len(pts) >= 6 and pts[0].lower() != "filesystem": df_r = {"filesystem": pts[0], "size": pts[1], "used": pts[2], "avail": pts[3], "mounted_on": pts[5], "use_pct": _r(_sf(pts[4].rstrip("%")), 2), "size_gib": _r(_size_mib(pts[1]) / GIB_MIB, 4), "used_gib": _r(_size_mib(pts[2]) / GIB_MIB, 4), "avail_gib": _r(_size_mib(pts[3]) / GIB_MIB, 4)}
        elif sec == "ps" and (m1 := _PS112_RE.match(raw)) is not None: rk, es = _si(m1.group(2)), _etime_s(m1.group(4)); ps_rows.append({"pid": _si(m1.group(1)), "rss_kib": rk, "rss_mib": _r(rk / 1024.0, 4), "vsz_kib": _si(m1.group(3)), "elapsed_secs": es, "command": m1.group(5).strip()})
        elif sec == "vault" and pts: vdu_raw, vdu_mib, vdu_path = pts[0], _size_mib(pts[0]), (ln.split(None, 1)[1].strip() if len(ln.split(None, 1)) > 1 else "")
    cg168, cgweb = _finalize_cg(cgs["168h"], MEMORY_HIGH_MIB, MEMORY_MAX_MIB), _finalize_cg(cgs["web"], WEB_MEMORY_HIGH_MIB, WEB_MEMORY_MAX_MIB); ra_b, cg_anon_b = wproc["rss_anon_kib"] * 1024, cgweb["memory_stat"]["anon"]
    wproc.update(vm_rss_mib=_r(wproc["vm_rss_kib"] / 1024.0, 4), vm_rss_mb_si=_r(wproc["vm_rss_kib"] / 1000.0, 4), rss_anon_bytes=ra_b, rss_anon_mib=_r(wproc["rss_anon_kib"] / 1024.0, 4), rss_file_mib=_r(wproc["rss_file_kib"] / 1024.0, 4), rss_anon_matches_cgroup_anon=bool(wproc["present"] and ra_b > 0 and ra_b == cg_anon_b), rss_anon_minus_cgroup_anon_bytes=(ra_b - cg_anon_b) if wproc["present"] else None)
    return sanitize_json({"utc_str": utc_s, "utc_epoch_s": _utc_s(utc_s), "market_1m_pulses": m1m_p, "pids_before": pids, "cgroup_168h": cg168, "cgroup_web": cgweb, "web_proc": wproc, "free_m": free_m, "df_root": df_r, "ps_rss": ps_rows, "vault_du_mib": vdu_mib, "vault_du_raw": vdu_raw, "vault_du_path": vdu_path})

def classify_web_memory_state(web_cg: dict[str, Any], web_proc: dict[str, Any] | None = None, *, anon_slope_kib_per_h: float = 0.0, current_uptime_h: float = 166.0367) -> dict[str, Any]:
    """Classify web.service memory: PAGE_CACHE_RECLAIMABLE_SAFE | ANON_LEAK_WATCH_BELOW_MAX | ANON_OOM_RISK_BEFORE_432H."""
    st, ev, wp = (web_cg.get("memory_stat") if isinstance(web_cg.get("memory_stat"), dict) else {}), (web_cg.get("memory_events") if isinstance(web_cg.get("memory_events"), dict) else {}), (web_proc if isinstance(web_proc, dict) else {})
    _cm = lambda k, fl: (_sf(st[k]) / MIB_B) if (k in st and st[k] is not None) else ((_sf(web_cg[f"{k}_bytes"]) / MIB_B) if (f"{k}_bytes" in web_cg and web_cg[f"{k}_bytes"] is not None) else _sf(web_cg.get(fl)))
    cur_m = (_sf(web_cg["memory_current_bytes"]) / MIB_B) if "memory_current_bytes" in web_cg else _sf(web_cg.get("memory_current_mib", web_cg.get("current_mib")))
    anon_m, file_m, inact_m = _cm("anon", "anon_mib"), _cm("file", "file_mib"), _cm("inactive_file", "inactive_file_mib")
    rss_anon_m, rss_file_m = ((_sf(wp["rss_anon_kib"]) / 1024.0) if wp.get("rss_anon_kib") else _sf(wp.get("rss_anon_mib"), anon_m)), ((_sf(wp["rss_file_kib"]) / 1024.0) if wp.get("rss_file_kib") else _sf(wp.get("rss_file_mib")))
    swap_b, ev_h, ev_mx = _si(web_cg.get("memory_swap_current_bytes", web_cg.get("swap_bytes", 0))), _si(ev.get("high", web_cg.get("ev_high", 0))), _si(ev.get("max", web_cg.get("ev_max", 0)))
    ev_oom, pgsc, pgst = _si(ev.get("oom", web_cg.get("ev_oom", 0))) + _si(ev.get("oom_kill", 0)) + _si(ev.get("oom_group_kill", 0)), _si(st.get("pgscan", web_cg.get("pgscan", 0))), _si(st.get("pgsteal", web_cg.get("pgsteal", 0)))
    steal_pct, sl, pos_sl = (_r(100.0 * pgst / pgsc, 4) if pgsc > 0 else None), _sf(anon_slope_kib_per_h), max(0.0, _sf(anon_slope_kib_per_h))
    r168, r432 = max(0.0, INTERMEDIATE_CUT_HOURS - _sf(current_uptime_h)), max(0.0, OFFICIAL_CUT_HOURS - _sf(current_uptime_h))
    a168, a432, c168, c432 = anon_m + pos_sl * r168 / 1024.0, anon_m + pos_sl * r432 / 1024.0, cur_m + pos_sl * r168 / 1024.0, cur_m + pos_sl * r432 / 1024.0
    if ev_oom > 0 or ev_mx > 0 or swap_b > 0 or anon_m >= WEB_MEMORY_HIGH_MIB or a432 >= WEB_MEMORY_MAX_MIB: state, act, rat = "ANON_OOM_RISK_BEFORE_432H", True, f"OOM/high-anon risk: anon={anon_m:.2f} MiB, proj432={a432:.2f} MiB, swap={swap_b}, max={ev_mx}, oom={ev_oom}."
    elif a432 >= WEB_MEMORY_HIGH_MIB or sl >= 150.0: state, act, rat = "ANON_LEAK_WATCH_BELOW_MAX", False, f"Watch below MemoryMax=256 MiB: anon={anon_m:.2f} MiB, slope={sl:.2f} KiB/h, proj432={a432:.2f} MiB."
    else: state, act, rat = "PAGE_CACHE_RECLAIMABLE_SAFE", False, f"Safe page-cache reclaim proven: cur={cur_m:.2f} MiB, anon={anon_m:.2f} MiB (proj432={a432:.2f} MiB << {WEB_MEMORY_HIGH_MIB:.0f} MiB), inactive_file={inact_m:.2f} MiB, pgsteal/pgscan={pgst}/{pgsc} ({steal_pct}%), swap=0, max=0, oom=0."
    return sanitize_json({"state": state, "action_required_before_432h": act, "epistemic_label": "[EMPIRICAL_REAL_165H]", "projection_epistemic_label": "[MODEL_PROXY]", "rationale": rat, "anon_mib": _r(anon_m, 4), "rss_anon_mib": _r(rss_anon_m, 4), "file_mib": _r(file_m, 4), "inactive_file_mib": _r(inact_m, 4), "rss_file_mib": _r(rss_file_m, 4), "current_mib": _r(cur_m, 4), "swap_bytes": swap_b, "ev_high": ev_h, "ev_max": ev_mx, "ev_oom": ev_oom, "pgscan": pgsc, "pgsteal": pgst, "steal_to_scan_pct": steal_pct, "anon_slope_kib_per_h": _r(sl, 3), "current_uptime_h": _r(_sf(current_uptime_h), 4), "anon_proj_168h_mib": _r(a168, 2), "anon_proj_432h_mib": _r(a432, 2), "current_proj_168h_mib": _r(c168, 2), "current_proj_432h_mib": _r(c432, 2), "rss_anon_matches_cgroup_anon": bool(wp.get("rss_anon_matches_cgroup_anon", False))})

def _build_sre_165h_block(sre_165h_path: Path, sre_137h_path: Path | None, sre_115h_path: Path | None, sre_112h_path: Path | None, uptime_h: float) -> dict[str, Any]:
    _load = lambda p: parse_sre_memstat(Path(p).read_text(encoding="utf-8")) if (p and Path(p).is_file()) else None
    p165, p137, p115, p112 = parse_sre_memstat(Path(sre_165h_path).read_text(encoding="utf-8")), _load(sre_137h_path), _load(sre_115h_path), _load(sre_112h_path); c168, cweb, wproc = p165["cgroup_168h"], p165["cgroup_web"], p165["web_proc"]
    _dt = lambda old: 0.0 if not old else (((p165["utc_epoch_s"] - old["utc_epoch_s"]) / 3600.0) if (old.get("utc_epoch_s") and p165.get("utc_epoch_s") and p165["utc_epoch_s"] > old["utc_epoch_s"]) else (((dp := _si(p165.get("market_1m_pulses")) - _si(old.get("market_1m_pulses"))) / 60.0) if dp > 0 else 0.0))
    _pt = lambda lbl, hr, p: {"label": lbl, "uptime_h": _r(hr, 4), "utc_str": p["utc_str"], "pulses": p["market_1m_pulses"], "pids": p["pids_before"], "vault_du_mib": p["vault_du_mib"], "epistemic_label": "[EMPIRICAL_REAL_165H]", "cg168_current_mib": p["cgroup_168h"]["memory_current_mib"], "cg168_anon_mib": p["cgroup_168h"]["memory_stat_mib"]["anon"], "cg168_inactive_file_mib": p["cgroup_168h"]["memory_stat_mib"]["inactive_file"], "cg168_events_high": p["cgroup_168h"]["memory_events"]["high"], "web_current_mib": p["cgroup_web"]["memory_current_mib"], "web_anon_mib": p["cgroup_web"]["memory_stat_mib"]["anon"], "web_inactive_file_mib": p["cgroup_web"]["memory_stat_mib"]["inactive_file"], "web_events_high": p["cgroup_web"]["memory_events"]["high"] if p["cgroup_web"]["memory_events_present"] else None}
    traj = ([_pt("112.44h", 112.44, p112)] if p112 else []) + ([_pt("115.25h", 115.25, p115)] if p115 else []) + [{"label": "129.53h", "uptime_h": 129.53, "utc_str": "", "pulses": None, "pids": None, "vault_du_mib": None, "epistemic_label": "[MODEL_PROXY]", "web_current_before_mib": 108.0, "web_current_after_mib": 156.6, "web_reported_jump_mib": 48.6, "note": "Reported 108.0->156.6 MiB peak checkpoint without raw cgroup dump."}] + ([_pt("137.60h", 137.60, p137)] if p137 else []) + [_pt(f"{uptime_h:.2f}h", uptime_h, p165)]
    dt137, dt115, dt112 = _dt(p137), _dt(p115), _dt(p112); wa165, wi165, wc165, ga165, v165 = cweb["memory_stat_mib"]["anon"], cweb["memory_stat_mib"]["inactive_file"], cweb["memory_current_mib"], c168["memory_stat_mib"]["anon"], p165["vault_du_mib"]
    wa137, wi137, wc137 = (p137["cgroup_web"]["memory_stat_mib"]["anon"], p137["cgroup_web"]["memory_stat_mib"]["inactive_file"], p137["cgroup_web"]["memory_current_mib"]) if p137 else (0.0, 0.0, 0.0)
    sl_137, sl_115, sl_112 = (((wa165 - wa137) * 1024.0 / dt137) if (p137 and dt137 > 1e-6) else 0.0), (((wa165 - p115["cgroup_web"]["memory_stat_mib"]["anon"]) * 1024.0 / dt115) if (p115 and dt115 > 1e-6) else 0.0), (((wa165 - p112["cgroup_web"]["memory_stat_mib"]["anon"]) * 1024.0 / dt112) if (p112 and dt112 > 1e-6) else 0.0)
    web_cls = classify_web_memory_state(cweb, wproc, anon_slope_kib_per_h=(sl_137 if p137 else (sl_115 if p115 else sl_112)), current_uptime_h=uptime_h)
    r168, r432, avail_gib = max(0.0, INTERMEDIATE_CUT_HOURS - uptime_h), max(0.0, OFFICIAL_CUT_HOURS - uptime_h), _sf(p165["df_root"].get("avail_gib"))
    def _prow(cur: float, rate_h: float, ch: float | None = None, cm: float | None = None) -> dict[str, Any]:
        p432 = cur + max(0.0, rate_h) * r432
        return {"current_mib": _r(cur, 4), "rate_mib_per_h": _r(rate_h, 4), "rate_kib_per_h": _r(rate_h * 1024.0, 3), "proj_168h_mib": _r(cur + max(0.0, rate_h) * r168, 2), "proj_432h_mib": _r(p432, 2), **({"under_high_at_432h": p432 < ch} if ch is not None else {}), **({"under_max_at_432h": p432 < cm} if cm is not None else {})}
    def _pb(cur: float, fn: Any, ch: float | None = None, cm: float | None = None) -> dict[str, Any]:
        return {"global_0_to_165h": _prow(cur, (cur / uptime_h) if uptime_h > 0 else 0.0, ch, cm), **{lbl: _prow(cur, (cur - fn(ref)) / dt, ch, cm) for lbl, ref, dt in (("incremental_137_to_165h", p137, dt137), ("incremental_115_to_165h", p115, dt115), ("incremental_112_to_165h", p112, dt112)) if ref and dt > 1e-6}}
    vdisk = _pb(v165, lambda p: p["vault_du_mib"])
    for row in vdisk.values(): row["proj_432h_gib"], row["root_avail_remaining_432h_gib"] = _r(row["proj_432h_mib"] / GIB_MIB, 4), _r(avail_gib - max(0.0, row["proj_432h_mib"] - v165) / GIB_MIB, 4)
    ev168, psi168, st168 = c168["memory_events"], c168["memory_pressure"], c168["memory_stat"]; psi168_z, psiw_z = all(psi168[s][k] == 0.0 for s in ("some", "full") for k in ("avg10", "avg60", "avg300")), all(cweb["memory_pressure"][s][k] == 0.0 for s in ("some", "full") for k in ("avg10", "avg60", "avg300"))
    s168_ok = c168["memory_swap_current_bytes"] == 0 and ev168["oom"] == 0 and ev168["max"] == 0 and st168["pgscan"] > 0 and (st168["pgsteal"] >= st168["pgscan"] - 1 or (st168["steal_to_scan_pct"] or 0.0) >= 99.99) and psi168_z
    wh137, wh165 = (p137["cgroup_web"]["memory_events"]["high"] if p137 else None), cweb["memory_events"]["high"]
    return {"epistemic_tags": ["[EMPIRICAL_REAL_165H]", "[MODEL_PROXY]"], "epistemic_label": "[EMPIRICAL_REAL_165H]", "uptime_h": _r(uptime_h, 4), "no_touch_prod_host": NO_TOUCH_PROD_HOST, "official_cut_hours": OFFICIAL_CUT_HOURS, "official_cut_clt": OFFICIAL_CUT_CLT, "parsed_165h": p165, "longitudinal_trajectory": traj,
            "pid_continuity": {"eng_pid": p165["pids_before"].get("ENG", 0), "tg_pid": p165["pids_before"].get("TG", 0), "web_pid_165h": p165["pids_before"].get("WEB", wproc["pid"]), "eng_pid_unchanged": all(p["pids_before"].get("ENG") == p165["pids_before"].get("ENG") for p in (p112, p115, p137) if p), "tg_pid_unchanged": all(p["pids_before"].get("TG") == p165["pids_before"].get("TG") for p in (p112, p115, p137) if p), "web_pid_unchanged_137_to_165": bool(p137 and p137["pids_before"].get("WEB") == p165["pids_before"].get("WEB")), "web_elapsed_str": wproc["elapsed_str"], "web_elapsed_secs": wproc["elapsed_secs"], "web_elapsed_h": wproc["elapsed_h"]},
            "reclaim_drop_verification": {"epistemic_label": "[EMPIRICAL_REAL_165H]", "reported_129h_peak_mib": 156.6, "captured_137h_current_mib": _r(wc137, 4) if p137 else None, "captured_165h_current_mib": _r(wc165, 4), "delta_current_137_to_165_mib": _r(wc165 - wc137, 4) if p137 else None, "delta_current_129_to_165_mib": _r(wc165 - 156.6, 4), "vm_rss_kib": wproc["vm_rss_kib"], "vm_rss_mib": wproc["vm_rss_mib"], "vm_rss_mb_si": wproc["vm_rss_mb_si"], "web_inactive_file_137h_mib": _r(wi137, 4) if p137 else None, "web_inactive_file_165h_mib": _r(wi165, 4), "delta_inactive_file_137_to_165_mib": _r(wi165 - wi137, 4) if p137 else None, "web_anon_trajectory_mib": {"112h": _r(p112["cgroup_web"]["memory_stat_mib"]["anon"], 4) if p112 else None, "115h": _r(p115["cgroup_web"]["memory_stat_mib"]["anon"], 4) if p115 else None, "137h": _r(wa137, 4) if p137 else None, "165h": _r(wa165, 4)}, "delta_anon_137_to_165_mib": _r(wa165 - wa137, 4) if p137 else None, "anon_slope_137_to_165_kib_per_h": _r(sl_137, 3) if p137 else None, "rss_anon_kib": wproc["rss_anon_kib"], "rss_anon_bytes": wproc["rss_anon_bytes"], "cgroup_web_anon_bytes": cweb["memory_stat"]["anon"], "rss_anon_minus_cgroup_anon_bytes": wproc["rss_anon_minus_cgroup_anon_bytes"], "rss_anon_exact_byte_parity": wproc["rss_anon_matches_cgroup_anon"], "web_events_high_137h": wh137, "web_events_high_165h": wh165, "web_events_high_unchanged_since_137h": bool(p137 and wh137 == wh165), "web_pgscan": cweb["memory_stat"]["pgscan"], "web_pgsteal": cweb["memory_stat"]["pgsteal"], "web_steal_to_scan_pct": cweb["memory_stat"]["steal_to_scan_pct"], "web_swap_bytes": cweb["memory_swap_current_bytes"], "web_events_max": cweb["memory_events"]["max"], "web_events_oom": cweb["memory_events"]["oom"], "web_psi_full_total_us": cweb["memory_pressure"]["full"]["total_us"], "web_psi_avgs_exact_zero": psiw_z, "page_cache_reclaim_drop_confirmed": bool((not p137 or (wc165 < wc137 and wi165 < wi137 and wh137 == wh165)) and cweb["memory_stat"]["pgscan"] > 0 and cweb["memory_stat"]["pgsteal"] == cweb["memory_stat"]["pgscan"] and cweb["memory_swap_current_bytes"] == 0 and cweb["memory_events"]["oom"] == 0 and psiw_z)},
            "web_classification": web_cls,
            "service_168h_health_verification": {"status": "HEALTHY_EMPIRICAL_RECLAIM_PROVEN" if s168_ok else "CHECK_168H_MEMORY_STATE", "action_required_before_432h": not s168_ok, "epistemic_label": "[EMPIRICAL_REAL_165H]", "memory_current_mib": c168["memory_current_mib"], "memory_high_mib": c168["memory_high_mib"], "memory_max_mib": c168["memory_max_mib"], "anon_mib": c168["memory_stat_mib"]["anon"], "inactive_file_mib": c168["memory_stat_mib"]["inactive_file"], "events_high": ev168["high"], "events_max": ev168["max"], "events_oom": ev168["oom"] + ev168["oom_kill"] + ev168["oom_group_kill"], "swap_bytes": c168["memory_swap_current_bytes"], "pgscan": st168["pgscan"], "pgsteal": st168["pgsteal"], "steal_to_scan_pct": st168["steal_to_scan_pct"], "psi_full_total_us": psi168["full"]["total_us"], "psi_full_total_ms": psi168["full"]["total_ms"], "psi_avgs_exact_zero": psi168_z},
            "projections_432h": {"epistemic_label": "[MODEL_PROXY]", "dt_137_to_165_h": _r(dt137, 4), "dt_115_to_165_h": _r(dt115, 4), "dt_112_to_165_h": _r(dt112, 4), "rem_to_168h": _r(r168, 4), "rem_to_432h": _r(r432, 4), "df_avail_gib": avail_gib, "web_anon": _pb(wa165, lambda p: p["cgroup_web"]["memory_stat_mib"]["anon"], WEB_MEMORY_HIGH_MIB, WEB_MEMORY_MAX_MIB), "cg168h_anon": _pb(ga165, lambda p: p["cgroup_168h"]["memory_stat_mib"]["anon"], MEMORY_HIGH_MIB, MEMORY_MAX_MIB), "vault_disk": vdisk}}

def run_mod_r4_pfz_and_sre_165h(vault_dir: Path, sre_165h_path: Path, *, sre_137h_path: Path | None = None, sre_115h_path: Path | None = None, sre_112h_path: Path | None = None) -> dict[str, Any]:
    """Execute 165h Mod R4 (clean cadence, L5 alerts, PA-02, M3 CF), PFZ census, and SRE verification."""
    data = _load_vault_m3m5(Path(vault_dir))
    return sanitize_json({"module": "mod_r4_pfz_and_sre_165h", "epistemic_tags": list(EPISTEMIC_TAGS), "integrity": data["integrity"], "r4_cadence_and_pa02": _build_r4_cadence_and_pa02(data), "pfz_chronic_partial_zombies": _build_pfz_block(data), "sre_165h_verification": _build_sre_165h_block(Path(sre_165h_path), sre_137h_path, sre_115h_path, sre_112h_path, data["uptime_h"])})

__all__ = ["parse_sre_memstat", "classify_web_memory_state", "run_mod_r4_pfz_and_sre_165h"]
