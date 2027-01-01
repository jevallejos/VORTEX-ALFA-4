"""VORTEX-ALFA-4.4 — 188h YE2026 Universe/R4 Audit, PFZ Census & Dual-Cgroup SRE Verification."""
from __future__ import annotations

import bisect, json, math, random, re, statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from . import (CLIP_DEN, CLIP_NUM, E8, HOUR_NS, L5_ALERT_USD, M3_11_SYMS, M3_OPT_11_SYMS, M5_17_SYMS, M5_L5CLEAN_15_SYMS, MAX_OPEN_SLOTS, MAX_SLOTS_PER_SIDE, MEMORY_HIGH_MIB, MEMORY_MAX_MIB, NO_TOUCH_PROD_HOST, OFFICIAL_CUT_CLT, OFFICIAL_CUT_HOURS, REAL_TIERS, SRE_CHECK_HOURS, TIER_W0_E8, WEB_MEMORY_HIGH_MIB, WEB_MEMORY_MAX_MIB, eval_h43_09_l5_e2, sanitize_json, usd_e8)
M3_ARMS, M5_ARMS, CLEAN_M3, CLEAN_M5 = ("M3Ref", "M3CycleV2", "M3TargetV3", "M3Target01", "M3Manual"), ("M5HeavyRef", "M5HeavyCycleV2", "M5HeavyTargetV3", "M5HeavyTarget01", "M5Manual"), ("M3Ref", "M3CycleV2"), ("M5HeavyRef", "M5HeavyCycleV2")
M3M5_ARMS, CLEAN_ARMS = M3_ARMS + M5_ARMS, CLEAN_M3 + CLEAN_M5
M3M5_SET, CLEAN_SET, REAL_TIER_SET, M5_17_SET = frozenset(M3M5_ARMS), frozenset(CLEAN_ARMS), frozenset(REAL_TIERS), frozenset(M5_17_SYMS)
ARM_FAMILY, ARM_DIR = {**{a: "M3" for a in M3_ARMS}, **{a: "M5" for a in M5_ARMS}}, {"M3Ref": "M3_Ref", "M3CycleV2": "M3_CycleV2", "M3TargetV3": "M3_TargetV3", "M3Target01": "M3_Target01", "M3Manual": "M3_Manual", "M5HeavyRef": "M5_Heavy_Ref", "M5HeavyCycleV2": "M5_Heavy_CycleV2", "M5HeavyTargetV3": "M5_Heavy_TargetV3", "M5HeavyTarget01": "M5_Heavy_Target01", "M5Manual": "M5_Manual"}
UNIVERSES, M3_DROP_SYMS, M3_ADD_SYMS, M5_DROP_SYMS = (("M3_11", M3_11_SYMS), ("M3_Opt11", M3_OPT_11_SYMS), ("M5_17", M5_17_SYMS), ("M5_L5Clean", M5_L5CLEAN_15_SYMS)), frozenset(("ADAUSDT", "XLMUSDT")), frozenset(("LTCUSDT", "HBARUSDT")), frozenset(("AAVEUSDT", "OPUSDT"))
TAKER_EXITS, PA02_KEYS = frozenset(("PruneEmergency", "CycleFlushV2", "CycleTargetFlush", "IsolatedLiquidation")), ("stale_entry_cancels_count", "post_only_rejects_count", "queue_aborts_count", "trades_closed")
CLIP_TIER2000_USD, RUST_U32_SENTINEL, PFZ_FILL_MIN, PFZ_FILL_MAX, PFZ_WIDE_MAX, PFZ_AGE_H_MIN, PFZ_MAE_BPS_MIN = 2000.0 * CLIP_NUM / CLIP_DEN, 4_294_967_295, 0.15, 0.35, 0.45, 48.0, 400.0
LIQ_ADVERSE_BPS, PLACEBO_SEED, PLACEBO_DRAWS, MIB_B, GIB_MIB = 1944.5, 44188, 500, 1_048_576.0, 1024.0
STAT_KEYS, EVENT_KEYS, _FREE_MEM, _FREE_SW = ("anon", "file", "inactive_file", "active_file", "slab"), ("low", "high", "max", "oom", "oom_kill", "oom_group_kill", "sock_throttled"), ("mem_total_mib", "mem_used_mib", "mem_free_mib", "mem_shared_mib", "mem_buff_cache_mib", "mem_available_mib"), ("swap_total_mib", "swap_used_mib", "swap_free_mib")
_UNIT_MIB, _PROC_MAP = {"": 1.0 / MIB_B, "K": 1.0 / 1024.0, "M": 1.0, "G": 1024.0, "T": 1_048_576.0}, {"VmPeak": "vm_peak_kib", "VmSize": "vm_size_kib", "VmRSS": "vm_rss_kib", "RssAnon": "rss_anon_kib", "RssFile": "rss_file_kib", "RssShmem": "rss_shmem_kib", "Threads": "threads"}
_SIZE_RE, _PROC_KV_RE, _WEB_PS_RE, _PS112_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([KMGT]?)(?:i?B)?\s*$", re.I), re.compile(r"^(VmPeak|VmSize|VmRSS|RssAnon|RssFile|RssShmem|Threads):\s+(\d+)"), re.compile(r"^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+([0-9.]+)\s+(\S+)\s+(.+?)\s*$"), re.compile(r"^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\S+)\s+(.+?)\s*$")

def _si(v: Any, d: int = 0) -> int:
    try: return int(str(v).strip()) if (v is not None and not isinstance(v, bool)) else d
    except (TypeError, ValueError): return d
def _sf(v: Any, d: float = 0.0) -> float:
    try: return x if (v is not None and not isinstance(v, bool) and math.isfinite(x := float(str(v).strip()))) else d
    except (TypeError, ValueError): return d
def _r(v: float, nd: int = 4) -> float: return round(float(v), nd) if math.isfinite(float(v)) else 0.0
def _pct(num: float, den: float, nd: int = 4) -> float: return _r(100.0 * num / den, nd) if den > 0 else 0.0
def _fee_e8(not_e8: int, is_taker: bool) -> int: return 0 if not_e8 <= 0 else (int(not_e8) * (55_000 if is_taker else 20_000) + 99_999_999) // 100_000_000
def _is_taker_exit(tr: dict[str, Any], ex_not: int) -> bool: return (str(tr.get("exit_reason") or "") in TAKER_EXITS) or (ex_not > 0 and (_si(tr.get("fee_out_e8")) * 10_000 > ex_not * 2.05))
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
def _e2_slip(tr: dict[str, Any], m1_bars: dict[str, Any], m1_ts: dict[str, Any]) -> int:
    qty, xpx = _si(tr.get("qty_e8")), _si(tr.get("exit_px_e8")); ex_not = (qty * xpx) // E8 if (qty > 0 and xpx > 0) else _si(tr.get("filled_notional_e8"))
    if not _is_taker_exit(tr, ex_not): return 0
    sym, side = str(tr.get("symbol") or ""), str(tr.get("side") or ""); bar = _nearest_bar(m1_bars.get(sym, []), m1_ts.get(sym, []), _si(tr.get("close_ts_ns")))
    return eval_h43_09_l5_e2(ex_not, min((v for v in ((bar[4] if side == "Long" else bar[5]) if bar else 0, _si(tr.get("exit_opp_l5_e8"))) if v > 0), default=0))[2]

def _load_vault_m3m5(vault_dir: Path) -> dict[str, Any]:
    vdir = Path(vault_dir); latest = json.loads((vdir / "latest_state.json").read_text(encoding="utf-8"))
    snaps = {(a, t): s for s in (latest.get("snapshots") or ()) if (a := str(s.get("arm") or "")) in M3M5_SET and (t := str(s.get("tier") or "")) in REAL_TIER_SET}
    open_pos = [op for op in (latest.get("open_positions") or ()) if str(op.get("arm") or "") in M3M5_SET and str(op.get("tier") or "") in REAL_TIER_SET]
    max_drift, trunc_tot, corrupt_mid, trunc_by_file = max([abs(_si(latest.get("global_max_abs_drift_e8")))] + [abs(_si(s.get("max_abs_drift_e8"))) for s in snaps.values()]), 0, 0, {}
    def _trk(rel: str, cnt: list[int]) -> None:
        nonlocal trunc_tot, corrupt_mid; trunc_tot += cnt[0]; corrupt_mid += cnt[1]
        if cnt[0]: trunc_by_file[rel] = cnt[0]
    m1_bars, l5_samples, c_m1, m1_pulses, m1_first_ts, m1_last_ts = {s: [] for s in M5_17_SYMS}, {s: [] for s in M5_17_SYMS}, [0, 0], 0, 0, 0
    for rec in _stream_jsonl(vdir / "market_1m.jsonl", c_m1):
        ts_ns = _si(rec.get("ts_ns")); m1_pulses += 1; m1_first_ts = ts_ns if m1_first_ts == 0 else min(m1_first_ts, ts_ns); m1_last_ts = max(m1_last_ts, ts_ns)
        for s in rec.get("symbols") or ():
            if (sym := s.get("symbol")) not in M5_17_SET: continue
            bl5, al5 = _si(s.get("min_bid_l5_e8")), _si(s.get("min_ask_l5_e8"))
            m1_bars[sym].append((ts_ns, _si(s.get("low_mid_e8") or s.get("mid_e8")), _si(s.get("high_mid_e8") or s.get("mid_e8")), _si(s.get("close_mid_e8") or s.get("mid_e8")), bl5, al5))
            if bl5 > 0 or al5 > 0: l5_samples[sym].append((min(bl5, al5) if (bl5 > 0 and al5 > 0) else max(bl5, al5)) / E8)
    _trk("market_1m.jsonl", c_m1); m1_ts = {}
    for sym, bars in m1_bars.items(): bars.sort(key=lambda b: b[0]); m1_ts[sym] = [b[0] for b in bars]
    trades, pfz_keys, open_pfz_by_arm, pfz_sv, pfz_fund = [], set(), defaultdict(list), {}, defaultdict(list)
    for arm in M3M5_ARMS:
        dname, c = ARM_DIR[arm], [0, 0]
        for tr in _stream_jsonl(vdir / dname / "trades.jsonl", c):
            if (t_arm := str(tr.get("arm") or arm)) not in M3M5_SET or (tier := str(tr.get("tier") or "")) not in REAL_TIER_SET: continue
            tr["arm"] = t_arm; max_drift = max(max_drift, abs(_si(tr.get("drift_e8")))); trades.append(tr)
            if PFZ_FILL_MIN <= _sf(tr.get("fill_ratio"), 1.0) <= PFZ_FILL_MAX and (_si(tr.get("hold_ns")) / HOUR_NS) >= PFZ_AGE_H_MIN and abs(_sf(tr.get("mae_bps"))) >= PFZ_MAE_BPS_MIN: pfz_keys.add((t_arm, tier, _si(tr.get("trade_id"))))
        _trk(f"{dname}/trades.jsonl", c)
    for op in open_pos:
        if PFZ_FILL_MIN <= _open_fill_ratio(op, (tier := str(op.get("tier") or ""))) <= PFZ_FILL_MAX and (_sf(op.get("hold_secs")) / 3600.0) >= PFZ_AGE_H_MIN and abs(_sf(op.get("mae_bps"))) >= PFZ_MAE_BPS_MIN:
            arm = str(op.get("arm") or ""); k = (arm, tier, _si(op.get("trade_id"))); pfz_keys.add(k); pfz_sv[k] = [0, 0, 0]; open_pfz_by_arm[arm].append((k, tier, str(op.get("symbol") or ""), str(op.get("side") or ""), _si(op.get("entry_ts_ns"))))
    for arm in M3M5_ARMS:
        dname, c, op_list = ARM_DIR[arm], [0, 0], open_pfz_by_arm.get(arm, ())
        for ev in _stream_jsonl(vdir / dname / "events.jsonl", c):
            if (et := ev.get("event_type")) not in ("slot_veto_signal", "funding_settlement") or (ea := str(ev.get("arm") or arm)) not in M3M5_SET or (etr := str(ev.get("tier") or "")) not in REAL_TIER_SET: continue
            if et == "funding_settlement" and (fk := (ea, etr, _si(ev.get("trade_id")))) in pfz_keys: pfz_fund[fk].append((_si(ev.get("ts_ns")), _si(ev.get("funding_cost_e8"))))
            elif et == "slot_veto_signal" and op_list:
                esym, eside, ets_ev, vk = str(ev.get("symbol") or ""), str(ev.get("side") or ""), _si(ev.get("ts_ns")), str(ev.get("veto_kind") or "")
                for ok, otier, osym, oside, oets in op_list:
                    if ets_ev < oets: continue
                    if esym == osym and eside == oside: pfz_sv[ok][0] += 1; pfz_sv[ok][1] += int(etr == "Tier100")
                    if etr == otier and (vk == "slot_cap" or eside == oside): pfz_sv[ok][2] += 1
        _trk(f"{dname}/events.jsonl", c)
    m4_assert = sum(1 for a, t in list(snaps) + [(r["arm"], r["tier"]) for r in trades] + [(str(o.get("arm") or ""), str(o.get("tier") or "")) for o in open_pos] if a.startswith("M4") or a not in M3M5_SET or t not in REAL_TIER_SET)
    sym_assert = sum(1 for r in trades + open_pos if str(r.get("symbol") or "") not in M5_17_SET)
    if corrupt_mid != 0 or max_drift != 0 or m4_assert != 0 or sym_assert != 0: raise ValueError(f"Integrity failed: m4_assert={m4_assert}, sym_assert={sym_assert}, corrupt_mid={corrupt_mid}, drift_e8={max_drift}")
    up_s, eof_ts = _si(latest.get("uptime_secs")), max(_si(latest.get("ts_ns")), m1_last_ts); start_ts = m1_first_ts if m1_first_ts > 0 else _si(latest.get("ts_ns")); up_h = (up_s / 3600.0) if up_s > 0 else (max(1, eof_ts - start_ts) / HOUR_NS)
    return {"snaps": snaps, "trades": trades, "open_pos": open_pos, "m1_bars": m1_bars, "m1_ts": m1_ts, "l5_samples": l5_samples, "pfz_fund": pfz_fund, "pfz_sv": pfz_sv, "start_ts": start_ts, "eof_ts": eof_ts, "uptime_h": up_h, "integrity": {"m4_rows_excluded_assertion": m4_assert, "drift_e8": max_drift, "corrupt_mid": corrupt_mid, "truncated_tail_lines": trunc_tot, "truncated_tail_by_file": trunc_by_file, "uptime_secs": up_s, "uptime_h": _r(up_h), "pulse_seq": _si(latest.get("pulse_seq")), "portfolios_loaded": len(snaps), "clean_portfolios_loaded": sum(1 for a in CLEAN_ARMS for t in REAL_TIERS if (a, t) in snaps), "closed_trades_m3m5": len(trades), "open_positions_m3m5": len(open_pos), "market_1m_pulses": m1_pulses}}
def _jacobi_eigs(matrix: list[list[float]], tol: float = 1e-12, max_sweeps: int = 50) -> list[float]:
    n = len(matrix)
    if n <= 1: return [max(0.0, float(matrix[0][0]))] if n == 1 else []
    a = [[float(v) for v in row] for row in matrix]
    for _ in range(max(2000, max_sweeps * (n * (n - 1)) // 2)):
        mv, p, q = max(((abs(a[i][j]), i, j) for i in range(n) for j in range(i + 1, n)), default=(0.0, 0, 1))
        if mv <= tol: break
        app, aqq, apq = a[p][p], a[q][q], a[p][q]; tau = (aqq - app) / (2.0 * apq)
        t = (1.0 / (tau + math.sqrt(1.0 + tau * tau))) if tau >= 0.0 else (-1.0 / (-tau + math.sqrt(1.0 + tau * tau))); c = 1.0 / math.sqrt(1.0 + t * t); s = t * c
        a[p][p], a[q][q], a[p][q], a[q][p] = app - t * apq, aqq + t * apq, 0.0, 0.0
        for r in range(n):
            if r != p and r != q: arp, arq = a[r][p], a[r][q]; a[r][p] = a[p][r] = c * arp - s * arq; a[r][q] = a[q][r] = s * arp + c * arq
    return sorted((0.0 if abs(a[i][i]) < 1e-11 else max(0.0, a[i][i]) for i in range(n)), reverse=True)
def _neff_eigen(eigs: list[float]) -> float:
    pos = [v for v in eigs if v > 0.0]; tr = math.fsum(pos)
    if tr <= 0.0: raise ValueError("Eigenvalues must have positive trace")
    return math.exp(-math.fsum((v / tr) * math.log(v / tr) for v in pos))
def _sim_slots_causal(positions: list[dict[str, Any]], max_per_side: int = MAX_SLOTS_PER_SIDE, max_total: int = MAX_OPEN_SLOTS) -> dict[str, Any]:
    norm = sorted(((p["entry_ts_ns"], p["end_ts_ns"], p["trade_id"], p["symbol"], p) for p in positions), key=lambda x: (x[0], x[1], x[2], x[3]))
    active: list[tuple[int, str]] = []; cap_e2 = adm = blk = 0; blk_sym: dict[str, int] = {}
    for ets, end_ts, _, sym, p in norm:
        side, e2_e8 = p["side"], p["net_e8"] - p["e2_slip_e8"]; active = [a for a in active if a[0] > ets]; nl = sum(1 for a in active if a[1] == "Long"); ns = len(active) - nl
        if (nl if side == "Long" else ns) >= max_per_side or len(active) >= max_total: blk += 1; blk_sym[sym] = blk_sym.get(sym, 0) + 1
        else:
            active.append((end_ts, side))
            if (nl + int(side == "Long") if side == "Long" else ns + int(side == "Short")) > max_per_side or len(active) > max_total: raise AssertionError("Causal slot cap invariant violated")
            adm += 1; cap_e2 += e2_e8
    return {"total_entries": len(norm), "admitted_entries": adm, "trades_blocked": blk, "cap_e2_e8": cap_e2, "cap_e2_usd": usd_e8(cap_e2), "blocked_by_symbol": blk_sym}

def _build_universe_and_r4(data: dict[str, Any]) -> dict[str, Any]:
    m1_bars, m1_ts, l5_samples, start_ts, eof_ts, up_h = data["m1_bars"], data["m1_ts"], data["l5_samples"], data["start_ts"], data["eof_ts"], data["uptime_h"]
    by_pt: dict[tuple[str, str], list[dict[str, Any]]] = {(a, t): [] for a in CLEAN_ARMS for t in REAL_TIERS}
    for tr in data["trades"]:
        if tr["arm"] not in CLEAN_SET: continue
        qw = tr.get("exit_queue_wait_ms"); qwf = float(_si(qw)) if (qw is not None and not isinstance(qw, bool) and 0 <= _si(qw, -1) < RUST_U32_SENTINEL) else None
        by_pt[(tr["arm"], str(tr["tier"]))].append({"symbol": str(tr["symbol"]), "side": str(tr["side"]), "trade_id": _si(tr["trade_id"]), "entry_ts_ns": _si(tr.get("first_fill_ts_ns")) or _si(tr.get("order_sent_ts_ns")) or _si(tr.get("signal_ts_ns")), "end_ts_ns": _si(tr["close_ts_ns"]), "net_e8": _si(tr["net_e8"]), "e2_slip_e8": _e2_slip(tr, m1_bars, m1_ts), "exit_queue_wait_ms": qwf, "open_upnl_e8": 0})
    for op in data["open_pos"]:
        if (arm := str(op.get("arm") or "")) not in CLEAN_SET: continue
        upnl = _si(op["upnl_e8"]); by_pt[(arm, str(op["tier"]))].append({"symbol": str(op["symbol"]), "side": str(op["side"]), "trade_id": _si(op["trade_id"]), "entry_ts_ns": _si(op["entry_ts_ns"]), "end_ts_ns": eof_ts + 1, "net_e8": upnl - _si(op.get("open_fee_e8")) - _si(op.get("open_fund_e8")), "e2_slip_e8": 0, "exit_queue_wait_ms": None, "open_upnl_e8": upnl})
    h_close = {s: {(b[0] - start_ts) // HOUR_NS: b[3] for b in m1_bars[s] if b[3] > 0} for s in M5_17_SYMS}
    rets_1h = {s: {hs[i]: math.log(h_close[s][hs[i]] / h_close[s][hs[i - 1]]) for i in range(1, len(hs)) if h_close[s][hs[i - 1]] > 0} for s in M5_17_SYMS for hs in (sorted(h_close[s]),)}
    sym_tr: dict[str, dict[str, list[dict[str, Any]]]] = {s: {"M3": [], "M5": []} for s in M5_17_SYMS}
    for (arm, _), plist in by_pt.items():
        for p in plist: sym_tr[p["symbol"]][ARM_FAMILY[arm]].append(p)
    per_sym: dict[str, Any] = {}
    for s in sorted(M5_17_SYMS):
        l5s, m5p, m3p = sorted(l5_samples[s]), sym_tr[s]["M5"], sym_tr[s]["M3"]; med_l5, p10_l5 = (float(statistics.median(l5s)) if l5s else 0.0), (l5s[int(0.10 * (len(l5s) - 1))] if l5s else 0.0)
        qw5, qw3 = [p["exit_queue_wait_ms"] for p in m5p if p["exit_queue_wait_ms"] is not None], [p["exit_queue_wait_ms"] for p in m3p if p["exit_queue_wait_ms"] is not None]
        per_sym[s] = {"med_min_l5_usd": _r(med_l5, 2), "p10_min_l5_usd": _r(p10_l5, 2), "l5_to_clip_tier2000": _r(med_l5 / CLIP_TIER2000_USD, 2), "l5_lt_5000_alert": bool(med_l5 < L5_ALERT_USD), "trades": len(m5p), "trades_per_h": _r(len(m5p) / up_h), "med_exit_qwait_ms": _r(float(statistics.median(qw5)), 2) if qw5 else 0.0, "e2_mtm_usd": usd_e8(sum(p["net_e8"] - p["e2_slip_e8"] for p in m5p)), "open_upnl_usd": usd_e8(sum(p["open_upnl_e8"] for p in m5p)), "m3_trades": len(m3p), "m3_trades_per_h": _r(len(m3p) / up_h), "m3_med_exit_qwait_ms": _r(float(statistics.median(qw3)), 2) if qw3 else 0.0, "m3_e2_mtm_usd": usd_e8(sum(p["net_e8"] - p["e2_slip_e8"] for p in m3p)), "m3_open_upnl_usd": usd_e8(sum(p["open_upnl_e8"] for p in m3p))}
    m3_alerts, m5_alerts = sorted(s for s in M3_11_SYMS if per_sym[s]["l5_lt_5000_alert"]), sorted(s for s in M5_17_SYMS if per_sym[s]["l5_lt_5000_alert"])
    l5_summary = {"threshold_usd": L5_ALERT_USD, "M3_11_alerts_count": len(m3_alerts), "M3_11_alert_symbols": m3_alerts, "M5_17_alerts_count": len(m5_alerts), "M5_17_alert_symbols": m5_alerts, "new_alerts_beyond_aave_op": sorted(s for s in m5_alerts if s not in M5_DROP_SYMS)}
    _pa02 = lambda grp: (lambda st, po, qa, tc: {"trades_closed": tc, "trades_per_h": _r(tc / up_h), "stale_entry_cancels_count": st, "post_only_rejects_count": po, "queue_aborts_count": qa, "cancel_to_fill_ratio": _r((st + po + qa) / max(tc, 1)), "stale_per_trade": _r(st / max(tc, 1)), "qa_per_trade": _r(qa / max(tc, 1))})(*(sum(_si(data["snaps"].get((a, t), {}).get(k)) for a in grp for t in REAL_TIERS) for k in PA02_KEYS))
    pa02_cad, u_geom = {"M3_clean_total": _pa02(CLEAN_M3), "M5_clean_total": _pa02(CLEAN_M5), "by_arm": {a: _pa02((a,)) for a in CLEAN_ARMS}}, {}
    for uname, syms in UNIVERSES:
        n, common = len(syms), sorted(set.intersection(*(set(rets_1h[s]) for s in syms))); mat, pairs = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)], []
        for i in range(n):
            xi = [rets_1h[syms[i]][h] for h in common]; mxi = math.fsum(xi) / len(xi); sxx = math.fsum((v - mxi) ** 2 for v in xi)
            for j in range(i + 1, n):
                yj = [rets_1h[syms[j]][h] for h in common]; myj = math.fsum(yj) / len(yj); syy = math.fsum((v - myj) ** 2 for v in yj)
                rho = max(-1.0, min(1.0, math.fsum((a - mxi) * (b - myj) for a, b in zip(xi, yj)) / math.sqrt(sxx * syy))) if (sxx > 1e-18 and syy > 1e-18) else 0.0
                mat[i][j] = mat[j][i] = rho; pairs.append(rho)
        mean_rho = math.fsum(pairs) / len(pairs); neff_p, eigs = n / max(1e-12, 1.0 + (n - 1.0) * mean_rho), _jacobi_eigs(mat); neff_e, alerts = _neff_eigen(eigs), sorted(s for s in syms if per_sym[s]["l5_lt_5000_alert"])
        if not (1.0 - 1e-9 <= neff_p <= n + 1e-9 and 1.0 - 1e-9 <= neff_e <= n + 1e-9): raise AssertionError(f"N_eff bounds violated for {uname}: pair={neff_p}, eigen={neff_e}, N={n}")
        u_geom[uname] = {"n_symbols": n, "symbols": list(syms), "common_1h_bars": len(common), "mean_pairwise_corr": _r(mean_rho), "corr_matrix": {"n_pairs": len(pairs), "min": _r(min(pairs)), "median": _r(float(statistics.median(pairs))), "max": _r(max(pairs)), "mean": _r(mean_rho), "top_eigenvalues": [_r(v, 5) for v in eigs[:5]]}, "n_eff_pairwise": _r(neff_p), "n_eff_eigen": _r(neff_e), "l5_alerts_count": len(alerts), "l5_alert_symbols": alerts, "ws_streams_with_btc": n + 1}
    m3_all, m5_all = [p for a in CLEAN_M3 for t in REAL_TIERS for p in by_pt[(a, t)]], [p for a in CLEAN_M5 for t in REAL_TIERS for p in by_pt[(a, t)]]
    m3_n, m3_e2, m3_drop, m5_add = len(m3_all), sum(p["net_e8"] - p["e2_slip_e8"] for p in m3_all), [p for p in m3_all if p["symbol"] in M3_DROP_SYMS], [p for p in m5_all if p["symbol"] in M3_ADD_SYMS]
    st_dn, st_de2 = len(m5_add) - len(m3_drop), sum(p["net_e8"] - p["e2_slip_e8"] for p in m5_add) - sum(p["net_e8"] - p["e2_slip_e8"] for p in m3_drop)
    static_proxy = {"m3_11_baseline_trades": m3_n, "m3_11_baseline_tr_per_h": _r(m3_n / up_h), "m3_11_baseline_e2_mtm_usd": usd_e8(m3_e2), "dropped_ada_xlm_trades": len(m3_drop), "dropped_ada_xlm_e2_usd": usd_e8(sum(p["net_e8"] - p["e2_slip_e8"] for p in m3_drop)), "added_ltc_hbar_trades": len(m5_add), "added_ltc_hbar_e2_usd": usd_e8(sum(p["net_e8"] - p["e2_slip_e8"] for p in m5_add)), "dTrades": st_dn, "dTr_per_h": _r(st_dn / up_h), "dPct": _r(100.0 * st_dn / max(m3_n, 1)), "dE2_MTM_usd": usd_e8(st_de2), "post_trades_per_h": _r((m3_n + st_dn) / up_h), "post_e2_mtm_usd": usd_e8(m3_e2 + st_de2)}
    sc_m = sc_b = sc_blh = sc_bc = sc_a = sc_e2 = 0; sc_pairs: dict[str, Any] = {}
    for m3a, m5a in (("M3Ref", "M5HeavyRef"), ("M3CycleV2", "M5HeavyCycleV2")):
        for t in REAL_TIERS:
            sim = _sim_slots_causal([p for p in by_pt[(m3a, t)] if p["symbol"] not in M3_DROP_SYMS] + [p for p in by_pt[(m5a, t)] if p["symbol"] in M3_ADD_SYMS]); blh = sum(sim["blocked_by_symbol"].get(s, 0) for s in M3_ADD_SYMS); bcore = sim["trades_blocked"] - blh
            sc_m += sim["total_entries"]; sc_b += sim["trades_blocked"]; sc_blh += blh; sc_bc += bcore; sc_a += sim["admitted_entries"]; sc_e2 += sim["cap_e2_e8"]; sc_pairs[f"{m3a}+{m5a}|{t}"] = {"merged_entries": sim["total_entries"], "blocked": sim["trades_blocked"], "blocked_ltc_hbar": blh, "blocked_m3_core": bcore, "cap_e2_usd": sim["cap_e2_usd"]}
    slot_proxy = {"merged_entries": sc_m, "blocked_by_slot_cap": sc_b, "blocked_ltc_hbar": sc_blh, "blocked_m3_core": sc_bc, "admitted_trades": sc_a, "dTrades_vs_m3_11": sc_a - m3_n, "dTr_per_h_vs_m3_11": _r((sc_a - m3_n) / up_h), "dE2_MTM_usd_vs_m3_11": usd_e8(sc_e2 - m3_e2), "post_trades_per_h": _r(sc_a / up_h), "post_e2_mtm_usd": usd_e8(sc_e2), "static_minus_slot_constrained_e2_usd": usd_e8((m3_e2 + st_de2) - sc_e2), "by_arm_tier_pair": sc_pairs}
    m5_n, m5_e2, m5_cl, g_cln = len(m5_all), sum(p["net_e8"] - p["e2_slip_e8"] for p in m5_all), [p for p in m5_all if p["symbol"] not in M5_DROP_SYMS], u_geom["M5_L5Clean"]; m5c_n, m5c_e2 = len(m5_cl), sum(p["net_e8"] - p["e2_slip_e8"] for p in m5_cl)
    m5_l5clean = {"l5_alerts_count": g_cln["l5_alerts_count"], "l5_alert_symbols": g_cln["l5_alert_symbols"], "n_eff_pairwise": g_cln["n_eff_pairwise"], "n_eff_eigen": g_cln["n_eff_eigen"], "trades": m5c_n, "trades_per_h": _r(m5c_n / up_h), "e2_mtm_usd": usd_e8(m5c_e2), "delta_vs_m5_17_trades": m5c_n - m5_n, "delta_vs_m5_17_e2_usd": usd_e8(m5c_e2 - m5_e2), "ws_streams_with_btc": g_cln["ws_streams_with_btc"]}
    return {"epistemic_tags": ["[EMPIRICAL_REAL_188H]", "[MODEL_PROXY]"], "per_symbol_m5_17": per_sym, "l5_alerts_summary": l5_summary, "pa02_cadence": pa02_cad, "universes_geometry": u_geom, "m3_opt11_static_proxy": static_proxy, "m3_opt11_slot_constrained_proxy": slot_proxy, "m5_l5clean_audit": m5_l5clean, "model_proxy_caveat": "[MODEL_PROXY] LTCUSDT/HBARUSDT entries are sourced from M5 (17-pair slot pressure); merged 5L/5S [10] playback and M5_L5Clean static exclusion are timestamp-level proxies and do NOT replace raw L2 FIFO replay or the 432h blind cut."}
def _aalen_johansen_188h(records: list[tuple[float, str]]) -> dict[str, float]:
    if not records: return {"aj_188h_pct": 0.0, "km_188h_rec_pct": 0.0, "aj_forced_pct": 0.0, "aj_liq_pct": 0.0, "aj_open_pct": 100.0, "sum_check_pct": 100.0}
    by_t: dict[float, list[int]] = defaultdict(lambda: [0, 0, 0, 0]); imap = {"GREEN": 0, "LIQ": 1, "FORCED": 2, "CENSORED": 3}
    for t_h, cause in records: by_t[max(0.0, float(t_h))][imap[cause]] += 1
    n_risk, surv, km_s, cif = len(records), 1.0, 1.0, [0.0, 0.0, 0.0]
    for t in sorted(by_t):
        g, lq, fc, cen = by_t[t]; d_tot = g + lq + fc
        if n_risk > 0:
            if g > 0: km_s *= 1.0 - (g / n_risk)
            if d_tot > 0: cif = [cif[k] + (surv * cnt / n_risk if cnt else 0.0) for k, cnt in enumerate((g, lq, fc))]; surv *= 1.0 - (d_tot / n_risk)
        n_risk -= d_tot + cen
    ag, al, af, ao = _r(100.0 * cif[0]), _r(100.0 * cif[1]), _r(100.0 * cif[2]), _r(100.0 * max(0.0, surv))
    return {"aj_188h_pct": ag, "km_188h_rec_pct": _r(100.0 * (1.0 - km_s)), "aj_forced_pct": af, "aj_liq_pct": al, "aj_open_pct": ao, "sum_check_pct": _r(ag + al + af + ao)}
def _build_pfz_188h(data: dict[str, Any]) -> dict[str, Any]:
    up_h, eof_ts, m1_bars, m1_ts, win_net_pt = data["uptime_h"], data["eof_ts"], data["m1_bars"], data["m1_ts"], defaultdict(int)
    for tr in data["trades"]:
        if (n := _si(tr.get("net_e8"))) > 0: win_net_pt[(tr["arm"], str(tr["tier"]))] += n
    raw_pfz, wide_cnt = [], [0, 0, 0]
    for is_open, seq in ((False, data["trades"]), (True, data["open_pos"])):
        for rec in seq:
            arm, tier = str(rec.get("arm") or ""), str(rec.get("tier") or "")
            fr, age_h, mae = (_open_fill_ratio(rec, tier) if is_open else _sf(rec.get("fill_ratio"), 1.0)), ((_sf(rec.get("hold_secs")) / 3600.0) if is_open else (_si(rec.get("hold_ns")) / HOUR_NS)), abs(_sf(rec.get("mae_bps")))
            if not (PFZ_FILL_MIN <= fr <= PFZ_WIDE_MAX and age_h >= PFZ_AGE_H_MIN and mae >= PFZ_MAE_BPS_MIN): continue
            wide_cnt[int(is_open)] += 1
            if fr > PFZ_FILL_MAX: wide_cnt[2] += 1; continue
            tid, sym, side, qty = _si(rec.get("trade_id")), str(rec.get("symbol") or ""), str(rec.get("side") or ""), _si(rec.get("qty_e8"))
            base = {"status": "OPEN" if is_open else "CLOSED", "arm": arm, "tier": tier, "trade_id": tid, "symbol": sym, "side": side, "qty_e8": qty, "entry_px_e8": _si(rec.get("entry_px_e8")), "age_h": age_h, "mae_bps": mae, "fill_ratio": fr}
            if is_open:
                mpx, sv, ebar = _si(rec.get("mark_px_e8")), data["pfz_sv"].get((arm, tier, tid), [0, 0, 0]), _nearest_bar(m1_bars.get(sym, []), m1_ts.get(sym, []), eof_ts)
                raw_pfz.append({**base, "end_px_e8": mpx, "entry_ts_ns": _si(rec.get("entry_ts_ns")), "end_ts_ns": eof_ts, "exit_reason": "OPEN_CENSORED_188H", "actual_loss_e8": _si(rec.get("upnl_e8")) - _si(rec.get("open_fee_e8")) - _si(rec.get("open_fund_e8")), "actual_e2_slip_e8": eval_h43_09_l5_e2((qty * mpx) // E8, (ebar[4] if side == "Long" else ebar[5]) if ebar else 0)[2], "fee_in_e8": _si(rec.get("open_fee_e8")), "funding_e8": _si(rec.get("open_fund_e8")), "bc01_vetoes_caused": sv[0], "bc01_t100": sv[1], "bc01_port_cap": sv[2]})
            else:
                raw_pfz.append({**base, "end_px_e8": _si(rec.get("exit_px_e8")), "entry_ts_ns": _si(rec.get("first_fill_ts_ns")) or _si(rec.get("order_sent_ts_ns")), "end_ts_ns": _si(rec.get("close_ts_ns")), "exit_reason": str(rec.get("exit_reason") or ""), "actual_loss_e8": _si(rec.get("net_e8")), "actual_e2_slip_e8": _e2_slip(rec, m1_bars, m1_ts), "fee_in_e8": _si(rec.get("fee_in_e8")), "funding_e8": _si(rec.get("funding_e8")), "bc01_vetoes_caused": _si(rec.get("vetoes_caused_while_open")), "bc01_t100": None, "bc01_port_cap": None})
    raw_pfz.sort(key=lambda x: (0 if x["status"] == "CLOSED" else 1, x["arm"], x["tier"], x["trade_id"])); cases, aj_recs, phys_buckets, agg_pess, agg_base, agg_opt = [], [], set(), 0, 0, 0
    for c in raw_pfz:
        arm, tier, tid, sym, side = c["arm"], c["tier"], c["trade_id"], c["symbol"], c["side"]; sign, fr, epx, qty = (1 if side == "Long" else -1), c["fill_ratio"], c["entry_px_e8"], c["qty_e8"]
        amp_x, act_e1, act_e2, imp_full = _r(1.0 / fr), c["actual_loss_e8"], c["actual_loss_e8"] - c["actual_e2_slip_e8"], int(round(c["actual_loss_e8"] / fr))
        phys_buckets.add((sym, side, c["entry_ts_ns"] // (300 * 1_000_000_000))); bars, tsl = m1_bars.get(sym, []), m1_ts.get(sym, [])
        i0, i1, t48, run_mae, cut_idx = bisect.bisect_left(tsl, c["entry_ts_ns"]), bisect.bisect_right(tsl, c["end_ts_ns"]), c["entry_ts_ns"] + 48 * HOUR_NS, 0.0, None
        for idx in range(i0, i1):
            b = bars[idx]; run_mae = max(run_mae, sign * (epx - (b[1] if sign > 0 else b[2])) / max(epx, 1) * 10_000.0)
            if b[0] >= t48 and run_mae >= PFZ_MAE_BPS_MIN: cut_idx = idx; break
        if cut_idx is None and i1 > i0: cut_idx = max(i0, min(i1 - 1, bisect.bisect_left(tsl, t48)))
        cb = bars[cut_idx] if cut_idx is not None else None; cut_ts, cut_px, cut_l5 = ((cb[0], cb[3], cb[4] if sign > 0 else cb[5]) if cb else (t48, c["end_px_e8"], 0))
        cut_not, cut_gross = (qty * cut_px) // E8, (sign * (cut_px - epx) * qty) // E8; cut_fout, cut_slip, f_evs = _fee_e8(cut_not, True), eval_h43_09_l5_e2(cut_not, cut_l5)[2], data["pfz_fund"].get((arm, tier, tid))
        fund48 = sum(fc for fts, fc in f_evs if fts <= cut_ts) if f_evs else int(round(c["funding_e8"] * min(1.0, 48.0 / max(c["age_h"], 1e-6))))
        cut48_e2 = cut_gross - c["fee_in_e8"] - cut_fout - fund48 - cut_slip; base_e8 = cut48_e2 - act_e2; opt_carry = max(0, int(round((win_net_pt.get((arm, tier), 0) / (float(MAX_OPEN_SLOTS) * max(up_h, 1e-6))) * max(0.0, (c["end_ts_ns"] - cut_ts) / HOUR_NS))))
        opt_e8, post = base_e8 + opt_carry, (bars[cut_idx:i1] if cut_idx is not None else []); eof_px, wb = (post[-1][3] if post else c["end_px_e8"]), ((min(post, key=lambda b: b[1]) if sign > 0 else max(post, key=lambda b: b[2])) if post else cb)
        worst_px, worst_l5 = ((wb[1] if sign > 0 else wb[2], wb[4] if sign > 0 else wb[5]) if wb else (eof_px, cut_l5))
        adv_eof, adv_max, full_not = max(0.0, sign * (cut_px - eof_px) / max(cut_px, 1) * 10_000.0), max(0.0, sign * (cut_px - worst_px) / max(cut_px, 1) * 10_000.0), int(round(cut_not / fr))
        adv_loss_full = int(round(full_not * min(LIQ_ADVERSE_BPS, max(adv_eof, adv_max)) / 10_000.0)); rem_full = max(0, full_not - adv_loss_full)
        pess_loss = max(0, adv_loss_full + _fee_e8(full_not, False) + _fee_e8(rem_full, True) + eval_h43_09_l5_e2(rem_full, worst_l5)[2]); pess_e8 = base_e8 - pess_loss
        if not (pess_e8 <= base_e8 <= opt_e8) or ((cut48_e2 - act_e2) - base_e8) != 0: raise AssertionError(f"Manski/E8 invariant failed: {arm}|{tier}|{tid}")
        agg_pess += pess_e8; agg_base += base_e8; agg_opt += opt_e8
        aj_recs.append((c["age_h"], "CENSORED" if c["status"] == "OPEN" else ("LIQ" if c["exit_reason"] == "IsolatedLiquidation" else ("GREEN" if (act_e1 > 0 or "TakeProfit" in c["exit_reason"] or c["exit_reason"] == "BreakevenDecay") else "FORCED"))))
        cases.append({"status": c["status"], "arm": arm, "family": ARM_FAMILY[arm], "tier": tier, "trade_id": tid, "symbol": sym, "side": side, "is_flagged_aptusdt_case": arm == "M5HeavyCycleV2" and tier == "Tier100" and tid == 649 and sym == "APTUSDT", "entry_ts_ns": c["entry_ts_ns"], "end_ts_ns": c["end_ts_ns"], "age_h": _r(c["age_h"], 3), "mae_bps": _r(c["mae_bps"], 3), "exit_reason": c["exit_reason"], "fill_ratio": _r(fr, 6), "fill_pct": _r(100.0 * fr), "clip_amplification_x": amp_x, "actual_loss_e8": act_e1, "actual_loss_usd": usd_e8(act_e1), "implied_full_clip_loss_e8": imp_full, "implied_full_clip_loss_usd": usd_e8(imp_full), "cost_asymmetry_ratio": _r(act_e1 / imp_full) if imp_full != 0 else _r(fr), "bc01_vetoes_caused": c["bc01_vetoes_caused"], "bc01_vetoes_arm_sym_side_tier100": c["bc01_t100"], "bc01_vetoes_portfolio_capacity_stream": c["bc01_port_cap"], "cut48_counterfactual": {"cut_ts_ns": cut_ts, "cut_age_h": _r((cut_ts - c["entry_ts_ns"]) / HOUR_NS, 3), "cut_px_e8": cut_px, "cut_l5_e8": cut_l5, "cut_fee_out_e8": cut_fout, "cut_slip_e8": cut_slip, "fund_at_48h_e8": fund48, "cut48_e2_e8": cut48_e2, "cut48_e2_usd": usd_e8(cut48_e2), "actual_e2_e8": act_e2, "actual_e2_usd": usd_e8(act_e2), "eof_adverse_after_48h_bps": _r(adv_eof, 2), "max_adverse_after_48h_bps": _r(adv_max, 2), "opt_tp_carry_e8": opt_carry, "pess_reentry_full_clip_loss_e8": pess_loss, "manski_pess_e8": pess_e8, "base_e8": base_e8, "manski_opt_e8": opt_e8, "manski_pess_usd": usd_e8(pess_e8), "base_usd": usd_e8(base_e8), "manski_opt_usd": usd_e8(opt_e8), "monotonic_pess_le_base_le_opt": pess_e8 <= base_e8 <= opt_e8}})
    if not (agg_pess <= agg_base <= agg_opt): raise AssertionError("Aggregate Manski monotonicity failed")
    n_pfz, n_tp_be, n_liq, n_forced, aj = len(cases), sum(1 for _, x in aj_recs if x == "GREEN"), sum(1 for _, x in aj_recs if x == "LIQ"), sum(1 for _, x in aj_recs if x == "FORCED"), _aalen_johansen_188h(aj_recs)
    if n_pfz < 10: gate = {"n_pfz": n_pfz, "n_eff_physical": len(phys_buckets), "min_n_required": 10, "placebo_seed": PLACEBO_SEED, "power_status": "UNDERPOWERED_N_LT_10", "placebo_executed": False, "placebo_draws": 0, "placebo_p_value": None, "verdict": "DO_NOT_CUT_PFZ_AMPLIFICATION_RISK"}
    else:
        rng, deltas = random.Random(PLACEBO_SEED), [c["cut48_counterfactual"]["base_e8"] for c in cases]; obs = abs(sum(deltas)); pval = _r((sum(1 for _ in range(PLACEBO_DRAWS) if abs(sum(d if rng.getrandbits(1) else -d for d in deltas)) >= obs) + 1) / (PLACEBO_DRAWS + 1), 6)
        gate = {"n_pfz": n_pfz, "n_eff_physical": len(phys_buckets), "min_n_required": 10, "placebo_seed": PLACEBO_SEED, "power_status": "EVALUABLE_N_GE_10", "placebo_executed": True, "placebo_draws": PLACEBO_DRAWS, "placebo_p_value": pval, "verdict": "REJECT_NULL_CUT_REVIEW" if (pval < 0.05 and agg_pess > 0) else "DO_NOT_CUT_PFZ_AMPLIFICATION_RISK"}
    apt, sum_act, sum_full, amps = next((c for c in cases if c["is_flagged_aptusdt_case"]), None), sum(c["actual_loss_e8"] for c in cases), sum(c["implied_full_clip_loss_e8"] for c in cases), [c["clip_amplification_x"] for c in cases]
    return {"epistemic_tags": ["[EMPIRICAL_REAL_188H]", "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"], "definition": {"fill_ratio_min": PFZ_FILL_MIN, "fill_ratio_max": PFZ_FILL_MAX, "age_h_min": PFZ_AGE_H_MIN, "mae_bps_min": PFZ_MAE_BPS_MIN, "scope": "10_M3_M5_ARMS_X_4_REAL_TIERS_40_PORTFOLIOS", "slot_cap": f"{MAX_OPEN_SLOTS} slots / {MAX_SLOTS_PER_SIDE} por lado"}, "census_summary": {"n_pfz": n_pfz, "n_closed": sum(1 for c in cases if c["status"] == "CLOSED"), "n_open": sum(1 for c in cases if c["status"] == "OPEN"), "n_m3": sum(1 for c in cases if c["family"] == "M3"), "n_m5": sum(1 for c in cases if c["family"] == "M5"), "n_eff_physical": len(phys_buckets), "m4_rows_excluded_assertion": 0, "aptusdt_t100_tid649_flagged": apt is not None, "aptusdt_t100_tid649_status": apt["status"] if apt else "MISSING", "aptusdt_t100_tid649_summary": None if apt is None else {k: apt[k] for k in ("status", "arm", "tier", "trade_id", "symbol", "side", "fill_pct", "clip_amplification_x", "age_h", "mae_bps", "exit_reason", "actual_loss_usd", "implied_full_clip_loss_usd")}, "sensitivity_fill_0_15_to_0_45": {"n_total": wide_cnt[0] + wide_cnt[1], "n_closed": wide_cnt[0], "n_open": wide_cnt[1], "extra_in_0_35_to_0_45": wide_cnt[2]}}, "empirical_recovery_rates": {"n_total": n_pfz, "n_tp_be_closed": n_tp_be, "n_forced_closed": n_forced, "n_liq": n_liq, "n_open_censored": sum(1 for _, x in aj_recs if x == "CENSORED"), "LB_rec_pct": _pct(n_tp_be, n_pfz), "AJ_188h_pct": aj["aj_188h_pct"], "km_188h_rec_pct": aj["km_188h_rec_pct"], "obs_liq_pct": _pct(n_liq, n_pfz), "aj_detail": aj}, "exposure_amplification_and_manski_bounds": {"mean_fill_ratio": _r(sum(c["fill_ratio"] for c in cases) / max(n_pfz, 1)), "mean_clip_amplification_x": _r(sum(amps) / max(len(amps), 1)), "min_clip_amplification_x": min(amps, default=0.0), "max_clip_amplification_x": max(amps, default=0.0), "sum_actual_loss_e8": sum_act, "sum_actual_loss_usd": usd_e8(sum_act), "sum_implied_full_clip_loss_e8": sum_full, "sum_implied_full_clip_loss_usd": usd_e8(sum_full), "aggregate_cost_asymmetry_ratio": _r(sum_act / sum_full) if sum_full != 0 else 0.0, "manski_pess_e8": agg_pess, "base_e8": agg_base, "manski_opt_e8": agg_opt, "manski_pess_usd": usd_e8(agg_pess), "base_usd": usd_e8(agg_base), "manski_opt_usd": usd_e8(agg_opt), "monotonic_assert": (agg_pess <= agg_base <= agg_opt) and all(c["cut48_counterfactual"]["monotonic_pess_le_base_le_opt"] for c in cases)}, "power_and_placebo_gate": gate, "cases": cases}
def _size_mib(tok: str) -> float: return _r(_sf(m.group(1)) * _UNIT_MIB.get(m.group(2).upper(), 0.0)) if (m := _SIZE_RE.match(tok or "")) else 0.0
def _etime_s(tok: str) -> int:
    if (s := (tok or "").strip()).isdigit(): return int(s)
    d, rest = (_si(s.split("-", 1)[0]), s.split("-", 1)[1]) if "-" in s else (0, s); p = [_si(x) for x in rest.split(":")]
    return (d * 86400 + p[0] * 3600 + p[1] * 60 + p[2]) if len(p) == 3 else ((d * 86400 + p[0] * 60 + p[1]) if len(p) == 2 else _si(s))
def _utc_s(utc_str: str) -> float | None:
    if not (s := (utc_str or "").strip().removesuffix("UTC").strip()): return None
    try: return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    except ValueError: return None
def _finalize_cg(raw: dict[str, Any], def_hi: float, def_mx: float) -> dict[str, Any]:
    h, st, pgsc, pgst = raw["hdr"], raw["stat"], raw["pgscan"], raw["pgsteal"]; cur, hi, mx, sw = h["memory.current"], h["memory.high"], h["memory.max"], h["memory.swap.current"]; cm, hm, mm, den = _r(cur / MIB_B), (_r(hi / MIB_B) if hi > 0 else def_hi), (_r(mx / MIB_B) if mx > 0 else def_mx), (float(cur) if cur > 0 else 0.0)
    return {"present": bool(raw["present"]), "cgroup_path": raw["path"], "memory_current_bytes": cur, "memory_high_bytes": hi, "memory_max_bytes": mx, "memory_swap_current_bytes": sw, "memory_current_mib": cm, "memory_high_mib": hm, "memory_max_mib": mm, "memory_swap_current_mib": _r(sw / MIB_B), "headroom_to_high_mib": _r(hm - cm), "headroom_to_max_mib": _r(mm - cm), "pct_of_high": _r(100.0 * cm / hm, 2) if hm > 0 else 0.0, "pct_of_max": _r(100.0 * cm / mm, 2) if mm > 0 else 0.0, "memory_events_present": bool(raw["ev_on"]), "memory_events": dict(raw["ev"]), "memory_pressure_present": bool(raw["psi_on"]), "memory_pressure": raw["psi"], "memory_stat": {**st, "pgscan": pgsc, "pgsteal": pgst, "pg_stats_present": bool(raw["pg_on"]), "steal_to_scan_pct": _r(100.0 * pgst / pgsc) if pgsc > 0 else None}, "memory_stat_mib": {**{k: _r(st[k] / MIB_B) for k in STAT_KEYS}, "other_unaccounted": _r(max(0, cur - (st["anon"] + st["file"] + st["slab"])) / MIB_B)}, "shares_of_current_pct": {f"{k}_pct": (_r(100.0 * st[k] / den) if den > 0 else 0.0) for k in ("anon", "file", "inactive_file", "slab")}}

def parse_sre_memstat(text: str) -> dict[str, Any]:
    """Parse 188h/177h/165h/137h/115h/112h SRE cgroup v2 capture isolating cgroup_168h, cgroup_web, and web_proc."""
    utc_s, vdu_raw, vdu_path, m1m_p, vdu_mib, sec, cur_cg, pids, ps_rows = "", "", "", 0, 0.0, "header", "168h", {}, []
    cgs = {k: {"present": False, "path": "", "ev_on": False, "psi_on": False, "pg_on": False, "pgscan": 0, "pgsteal": 0, "hdr": {"memory.current": 0, "memory.high": 0, "memory.max": 0, "memory.swap.current": 0}, "ev": {e: 0 for e in EVENT_KEYS}, "stat": {s: 0 for s in STAT_KEYS}, "psi": {p: {"avg10": 0.0, "avg60": 0.0, "avg300": 0.0, "total_us": 0, "total_ms": 0.0} for p in ("some", "full")}} for k in ("168h", "web")}
    wproc, free_m, df_r = {"present": False, "pid": 0, "ppid": 0, "rss_kib": 0, "rss_mib": 0.0, "vsz_kib": 0, "mem_pct": 0.0, "elapsed_str": "", "elapsed_secs": 0, "elapsed_h": 0.0, "command": "", "vm_peak_kib": 0, "vm_size_kib": 0, "vm_rss_kib": 0, "rss_anon_kib": 0, "rss_file_kib": 0, "rss_shmem_kib": 0, "threads": 0}, {k: 0 for k in (*_FREE_MEM, *_FREE_SW)}, {"filesystem": "", "size": "", "used": "", "avail": "", "mounted_on": "", "use_pct": 0.0, "size_gib": 0.0, "used_gib": 0.0, "avail_gib": 0.0}
    for raw in text.replace("\r\n", "\n").splitlines():
        if not (ln := raw.strip()) or ln.startswith("==="): continue
        if ln.startswith("---"):
            low = ln.lower()
            if "cgroup 168h" in low or "cgroup web" in low: cur_cg, sec = ("web" if "cgroup web" in low else "168h"), "cg"; cgs[cur_cg]["present"], cgs[cur_cg]["path"] = True, (ln.split(":", 1)[1].rstrip("-").strip() if ":" in ln else "")
            elif any(k in low for k in ("memory.events", "memory.pressure", "memory.stat")): cur_cg, sec = ("web" if "web" in low else ("168h" if "168h" in low else cur_cg)), ("events" if "memory.events" in low else ("pressure" if "memory.pressure" in low else "stat")); cgs[cur_cg]["ev_on" if sec == "events" else ("psi_on" if sec == "pressure" else "present")] = True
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
            elif len(pts) >= 2 and pts[0] in ("pgscan", "pgsteal"): cg[pts[0]], cg["pg_on"] = _si(pts[1]), True
            elif len(pts) >= 2 and pts[0] in cg["stat"]: cg["stat"][pts[0]] = _si(pts[1])
        elif sec == "events" and len(pts) >= 2 and pts[0] in cgs[cur_cg]["ev"]: cgs[cur_cg]["ev"][pts[0]] = _si(pts[1])
        elif sec == "pressure" and pts and pts[0] in cgs[cur_cg]["psi"]:
            row = cgs[cur_cg]["psi"][pts[0]]
            for k, v in (tok.split("=", 1) for tok in pts[1:] if "=" in tok):
                if k in ("avg10", "avg60", "avg300"): row[k] = _r(_sf(v))
                elif k == "total": row["total_us"], row["total_ms"] = (tus := _si(v)), _r(tus / 1000.0)
        elif sec == "web_proc":
            if (mk := _PROC_KV_RE.match(ln)) is not None: wproc[_PROC_MAP[mk.group(1)]] = _si(mk.group(2))
            elif (mp := _WEB_PS_RE.match(raw)) is not None: rk, es = _si(mp.group(3)), _etime_s(mp.group(6)); wproc.update(pid=_si(mp.group(1)), ppid=_si(mp.group(2)), rss_kib=rk, rss_mib=_r(rk / 1024.0), vsz_kib=_si(mp.group(4)), mem_pct=_r(_sf(mp.group(5)), 2), elapsed_str=mp.group(6), elapsed_secs=es, elapsed_h=_r(es / 3600.0), command=mp.group(7).strip())
        elif sec == "free" and ((pts[0] == "Mem:" and len(pts) >= 7) or (pts[0] == "Swap:" and len(pts) >= 4)): free_m.update({k: _si(pts[i]) for i, k in enumerate(_FREE_MEM if pts[0] == "Mem:" else _FREE_SW, 1)})
        elif sec == "df" and len(pts) >= 6 and pts[0].lower() != "filesystem": df_r = {"filesystem": pts[0], "size": pts[1], "used": pts[2], "avail": pts[3], "mounted_on": pts[5], "use_pct": _r(_sf(pts[4].rstrip("%")), 2), "size_gib": _r(_size_mib(pts[1]) / GIB_MIB), "used_gib": _r(_size_mib(pts[2]) / GIB_MIB), "avail_gib": _r(_size_mib(pts[3]) / GIB_MIB)}
        elif sec == "ps" and (m1 := _PS112_RE.match(raw)) is not None: rk, es = _si(m1.group(2)), _etime_s(m1.group(4)); ps_rows.append({"pid": _si(m1.group(1)), "rss_kib": rk, "rss_mib": _r(rk / 1024.0), "vsz_kib": _si(m1.group(3)), "elapsed_secs": es, "command": m1.group(5).strip()})
        elif sec == "vault" and pts: vdu_raw, vdu_mib, vdu_path = pts[0], _size_mib(pts[0]), (ln.split(None, 1)[1].strip() if len(ln.split(None, 1)) > 1 else "")
    cg168, cgweb = _finalize_cg(cgs["168h"], MEMORY_HIGH_MIB, MEMORY_MAX_MIB), _finalize_cg(cgs["web"], WEB_MEMORY_HIGH_MIB, WEB_MEMORY_MAX_MIB); ra_b, cg_anon_b = wproc["rss_anon_kib"] * 1024, cgweb["memory_stat"]["anon"]
    wproc.update(vm_rss_mib=_r(wproc["vm_rss_kib"] / 1024.0), vm_rss_mb_si=_r(wproc["vm_rss_kib"] / 1000.0), rss_anon_bytes=ra_b, rss_anon_mib=_r(wproc["rss_anon_kib"] / 1024.0), rss_file_mib=_r(wproc["rss_file_kib"] / 1024.0), rss_anon_matches_cgroup_anon=bool(wproc["present"] and ra_b > 0 and ra_b == cg_anon_b), rss_anon_minus_cgroup_anon_bytes=(ra_b - cg_anon_b) if wproc["present"] else None)
    return sanitize_json({"utc_str": utc_s, "utc_epoch_s": _utc_s(utc_s), "market_1m_pulses": m1m_p, "pids_before": pids, "cgroup_168h": cg168, "cgroup_web": cgweb, "web_proc": wproc, "free_m": free_m, "df_root": df_r, "ps_rss": ps_rows, "vault_du_mib": vdu_mib, "vault_du_raw": vdu_raw, "vault_du_path": vdu_path})
def classify_web_memory_state(web_cg: dict[str, Any], web_proc: dict[str, Any] | None = None, *, anon_slope_kib_per_h: float = 0.0, current_uptime_h: float = 188.3539) -> dict[str, Any]:
    """Classify web.service memory with both 336h and 432h linear anon/current projections."""
    st, ev, wp = (web_cg.get("memory_stat") if isinstance(web_cg.get("memory_stat"), dict) else {}), (web_cg.get("memory_events") if isinstance(web_cg.get("memory_events"), dict) else {}), (web_proc if isinstance(web_proc, dict) else {})
    _cm = lambda k, fl: (_sf(st[k]) / MIB_B) if (k in st and st[k] is not None) else ((_sf(web_cg[f"{k}_bytes"]) / MIB_B) if (f"{k}_bytes" in web_cg and web_cg[f"{k}_bytes"] is not None) else _sf(web_cg.get(fl)))
    cur_m, anon_m, file_m, inact_m = ((_sf(web_cg["memory_current_bytes"]) / MIB_B) if "memory_current_bytes" in web_cg else _sf(web_cg.get("memory_current_mib", web_cg.get("current_mib")))), _cm("anon", "anon_mib"), _cm("file", "file_mib"), _cm("inactive_file", "inactive_file_mib")
    rss_anon_m, rss_file_m = ((_sf(wp["rss_anon_kib"]) / 1024.0) if wp.get("rss_anon_kib") else _sf(wp.get("rss_anon_mib"), anon_m)), ((_sf(wp["rss_file_kib"]) / 1024.0) if wp.get("rss_file_kib") else _sf(wp.get("rss_file_mib")))
    swap_b, ev_h, ev_mx, ev_oom = _si(web_cg.get("memory_swap_current_bytes", web_cg.get("swap_bytes", 0))), _si(ev.get("high", web_cg.get("ev_high", 0))), _si(ev.get("max", web_cg.get("ev_max", 0))), _si(ev.get("oom", web_cg.get("ev_oom", 0))) + _si(ev.get("oom_kill", 0)) + _si(ev.get("oom_group_kill", 0))
    pgsc, pgst = _si(st.get("pgscan", web_cg.get("pgscan", 0))), _si(st.get("pgsteal", web_cg.get("pgsteal", 0))); steal_pct, sl, pos_sl = (_r(100.0 * pgst / pgsc) if pgsc > 0 else None), _sf(anon_slope_kib_per_h), max(0.0, _sf(anon_slope_kib_per_h))
    r336, r432 = max(0.0, SRE_CHECK_HOURS - _sf(current_uptime_h)), max(0.0, OFFICIAL_CUT_HOURS - _sf(current_uptime_h)); a336, a432, c336, c432 = anon_m + pos_sl * r336 / 1024.0, anon_m + pos_sl * r432 / 1024.0, cur_m + pos_sl * r336 / 1024.0, cur_m + pos_sl * r432 / 1024.0
    if ev_oom > 0 or ev_mx > 0 or swap_b > 0 or anon_m >= WEB_MEMORY_HIGH_MIB or a432 >= WEB_MEMORY_MAX_MIB: state, act, rat = "ANON_OOM_RISK_BEFORE_432H", True, f"OOM/high-anon risk: anon={anon_m:.2f} MiB, proj336={a336:.2f} MiB, proj432={a432:.2f} MiB, swap={swap_b}, max={ev_mx}, oom={ev_oom}."
    elif a432 >= WEB_MEMORY_HIGH_MIB or sl >= 150.0: state, act, rat = "ANON_LEAK_WATCH_BELOW_MAX", False, f"Watch below MemoryMax={WEB_MEMORY_MAX_MIB:.0f} MiB: anon={anon_m:.2f} MiB, slope={sl:.2f} KiB/h, proj336={a336:.2f} MiB (<High={a336 < WEB_MEMORY_HIGH_MIB}), proj432={a432:.2f} MiB (<High={a432 < WEB_MEMORY_HIGH_MIB})."
    else: state, act, rat = "PAGE_CACHE_RECLAIMABLE_SAFE", False, f"Safe reclaim proven: cur={cur_m:.2f} MiB, anon={anon_m:.2f} MiB (proj336={a336:.2f}, proj432={a432:.2f} MiB << {WEB_MEMORY_HIGH_MIB:.0f} MiB), swap=0, max=0, oom=0."
    return sanitize_json({"state": state, "action_required_before_432h": act, "epistemic_label": "[EMPIRICAL_REAL_188H]", "projection_epistemic_label": "[MODEL_PROXY]", "rationale": rat, "anon_mib": _r(anon_m), "rss_anon_mib": _r(rss_anon_m), "file_mib": _r(file_m), "inactive_file_mib": _r(inact_m), "rss_file_mib": _r(rss_file_m), "current_mib": _r(cur_m), "swap_bytes": swap_b, "ev_high": ev_h, "ev_max": ev_mx, "ev_oom": ev_oom, "pgscan": pgsc, "pgsteal": pgst, "steal_to_scan_pct": steal_pct, "anon_slope_kib_per_h": _r(sl, 3), "current_uptime_h": _r(_sf(current_uptime_h)), "anon_proj_336h_mib": _r(a336, 2), "anon_proj_432h_mib": _r(a432, 2), "current_proj_336h_mib": _r(c336, 2), "current_proj_432h_mib": _r(c432, 2), "under_high_at_336h": a336 < WEB_MEMORY_HIGH_MIB, "under_high_at_432h": a432 < WEB_MEMORY_HIGH_MIB, "under_max_at_432h": a432 < WEB_MEMORY_MAX_MIB, "rss_anon_matches_cgroup_anon": bool(wp.get("rss_anon_matches_cgroup_anon", False))})

def _build_sre_188h(sre_188h_path: Path, sre_177h_path: Path | None, sre_165h_path: Path | None, sre_137h_path: Path | None, sre_115h_path: Path | None, sre_112h_path: Path | None, uptime_h: float) -> dict[str, Any]:
    _ld = lambda p: parse_sre_memstat(Path(p).read_text(encoding="utf-8")) if (p and Path(p).is_file()) else None
    p188, p177, p165, p137, p115, p112 = parse_sre_memstat(Path(sre_188h_path).read_text(encoding="utf-8")), _ld(sre_177h_path), _ld(sre_165h_path), _ld(sre_137h_path), _ld(sre_115h_path), _ld(sre_112h_path)
    c168, cweb, wproc = p188["cgroup_168h"], p188["cgroup_web"], p188["web_proc"]
    _dtp = lambda old, new: 0.0 if (not old or not new) else (((new["utc_epoch_s"] - old["utc_epoch_s"]) / 3600.0) if (old.get("utc_epoch_s") and new.get("utc_epoch_s") and new["utc_epoch_s"] > old["utc_epoch_s"]) else (((dp := _si(new.get("market_1m_pulses")) - _si(old.get("market_1m_pulses"))) / 60.0) if dp > 0 else 0.0))
    _pt = lambda lbl, hr, p: {"label": lbl, "uptime_h": _r(hr), "utc_str": p["utc_str"], "pulses": p["market_1m_pulses"], "pids": p["pids_before"], "vault_du_mib": p["vault_du_mib"], "epistemic_label": "[EMPIRICAL_REAL_188H]", "cg168_current_mib": p["cgroup_168h"]["memory_current_mib"], "cg168_anon_mib": p["cgroup_168h"]["memory_stat_mib"]["anon"], "cg168_inactive_file_mib": p["cgroup_168h"]["memory_stat_mib"]["inactive_file"], "cg168_events_high": p["cgroup_168h"]["memory_events"]["high"], "cg168_pgscan": p["cgroup_168h"]["memory_stat"]["pgscan"] if p["cgroup_168h"]["memory_stat"]["pg_stats_present"] else None, "cg168_pgsteal": p["cgroup_168h"]["memory_stat"]["pgsteal"] if p["cgroup_168h"]["memory_stat"]["pg_stats_present"] else None, "web_current_mib": p["cgroup_web"]["memory_current_mib"], "web_anon_mib": p["cgroup_web"]["memory_stat_mib"]["anon"], "web_inactive_file_mib": p["cgroup_web"]["memory_stat_mib"]["inactive_file"], "web_events_high": p["cgroup_web"]["memory_events"]["high"] if p["cgroup_web"]["memory_events_present"] else None, "web_pgscan": p["cgroup_web"]["memory_stat"]["pgscan"] if p["cgroup_web"]["memory_stat"]["pg_stats_present"] else None, "web_pgsteal": p["cgroup_web"]["memory_stat"]["pgsteal"] if p["cgroup_web"]["memory_stat"]["pg_stats_present"] else None}
    traj = [_pt(lbl, hr, p) for lbl, hr, p in (("112.44h", 112.44, p112), ("115.25h", 115.25, p115), ("137.60h", 137.60, p137), ("166.04h", 166.04, p165), ("177.89h", 177.89, p177), (f"{uptime_h:.2f}h", uptime_h, p188)) if p]
    dt177, dt165, dt137, dt115, dt112, wa188_ex, ga188_ex, v188 = _dtp(p177, p188), _dtp(p165, p188), _dtp(p137, p188), _dtp(p115, p188), _dtp(p112, p188), cweb["memory_stat"]["anon"] / MIB_B, c168["memory_stat"]["anon"] / MIB_B, p188["vault_du_mib"]
    def _evo(old: dict[str, Any] | None, new: dict[str, Any] | None) -> dict[str, Any] | None:
        if not old or not new or (dt := _dtp(old, new)) <= 1e-6: return None
        dk = (new["cgroup_web"]["memory_stat"]["anon"] - old["cgroup_web"]["memory_stat"]["anon"]) / 1024.0; sl = dk / dt; cl = classify_web_memory_state(cweb, wproc, anon_slope_kib_per_h=sl, current_uptime_h=uptime_h)
        return {"dt_h": _r(dt), "delta_anon_kib": _r(dk, 2), "slope_kib_per_h": _r(sl, 3), "proj_336h_mib": cl["anon_proj_336h_mib"], "proj_432h_mib": cl["anon_proj_432h_mib"], "under_high_336h": cl["under_high_at_336h"], "under_high_432h": cl["under_high_at_432h"], "under_max_432h": cl["under_max_at_432h"], "state": cl["state"]}
    e_137_165, e_165_177, e_177_188, e_137_188 = _evo(p137, p165), _evo(p165, p177), _evo(p177, p188), _evo(p137, p188)
    s_165_177, s_177_188 = (e_165_177["slope_kib_per_h"] if e_165_177 else None), (e_177_188["slope_kib_per_h"] if e_177_188 else None)
    slope_evo = {"137h_to_165h": e_137_165, "165h_to_177h": e_165_177, "177h_to_188h": e_177_188, "137h_to_188h_full_pid": e_137_188, "acceleration_flag": bool(s_177_188 is not None and s_165_177 is not None and s_177_188 > s_165_177), "acceleration_ratio_177_188_vs_165_177": _r(s_177_188 / s_165_177) if (s_177_188 is not None and s_165_177 and s_165_177 > 0) else None, "monotonic_acceleration_137_165_177_188": bool(e_137_165 and e_165_177 and e_177_188 and e_177_188["slope_kib_per_h"] > e_165_177["slope_kib_per_h"] > e_137_165["slope_kib_per_h"])}
    _sl = lambda ref, dt: ((cweb["memory_stat"]["anon"] - ref["cgroup_web"]["memory_stat"]["anon"]) / 1024.0 / dt) if (ref and dt > 1e-6) else 0.0
    web_cls = classify_web_memory_state(cweb, wproc, anon_slope_kib_per_h=(e_177_188["slope_kib_per_h"] if e_177_188 else (_sl(p165, dt165) if p165 else (_sl(p137, dt137) if p137 else (_sl(p115, dt115) if p115 else _sl(p112, dt112))))), current_uptime_h=uptime_h)
    if e_137_188: web_cls["full_pid_window_137_to_188"] = {"dt_h": e_137_188["dt_h"], "delta_anon_kib": e_137_188["delta_anon_kib"], "slope_kib_per_h": e_137_188["slope_kib_per_h"], "anon_proj_336h_mib": e_137_188["proj_336h_mib"], "anon_proj_432h_mib": e_137_188["proj_432h_mib"], "under_high_at_336h": e_137_188["under_high_336h"], "under_high_at_432h": e_137_188["under_high_432h"], "under_max_at_432h": e_137_188["under_max_432h"], "state": e_137_188["state"]}
    r336, r432, avail_gib, size_gib = max(0.0, SRE_CHECK_HOURS - uptime_h), max(0.0, OFFICIAL_CUT_HOURS - uptime_h), _sf(p188["df_root"].get("avail_gib")), _sf(p188["df_root"].get("size_gib"))
    _prow = lambda cur, rh, ch=None, cm=None: {"current_mib": _r(cur), "rate_mib_per_h": _r(rh), "rate_kib_per_h": _r(rh * 1024.0, 3), "proj_336h_mib": _r(p336 := cur + max(0.0, rh) * r336, 2), "proj_432h_mib": _r(p432 := cur + max(0.0, rh) * r432, 2), **({"under_high_at_336h": p336 < ch, "under_high_at_432h": p432 < ch} if ch is not None else {}), **({"under_max_at_432h": p432 < cm} if cm is not None else {})}
    _pb = lambda cur, fn, ch=None, cm=None: {"global_0_to_188h": _prow(cur, (cur / uptime_h) if uptime_h > 0 else 0.0, ch, cm), **{lbl: _prow(cur, (cur - fn(ref)) / dt, ch, cm) for lbl, ref, dt in (("incremental_177_to_188h", p177, dt177), ("incremental_165_to_188h", p165, dt165), ("incremental_137_to_188h", p137, dt137), ("incremental_115_to_188h", p115, dt115), ("incremental_112_to_188h", p112, dt112)) if ref and dt > 1e-6}}
    vdisk = _pb(v188, lambda p: p["vault_du_mib"])
    for row in vdisk.values(): row["proj_336h_gib"], row["proj_432h_gib"], row["root_avail_remaining_336h_gib"], row["root_avail_remaining_432h_gib"] = _r(row["proj_336h_mib"] / GIB_MIB), _r(row["proj_432h_mib"] / GIB_MIB), _r(avail_gib - max(0.0, row["proj_336h_mib"] - v188) / GIB_MIB), _r(avail_gib - max(0.0, row["proj_432h_mib"] - v188) / GIB_MIB)
    ev168, psi168, st168, p188_pids = c168["memory_events"], c168["memory_pressure"], c168["memory_stat"], p188["pids_before"]
    psi168_z, psiw_z = all(psi168[s][k] == 0.0 for s in ("some", "full") for k in ("avg10", "avg60", "avg300")), all(cweb["memory_pressure"][s][k] == 0.0 for s in ("some", "full") for k in ("avg10", "avg60", "avg300"))
    s168_ok = c168["memory_swap_current_bytes"] == 0 and ev168["oom"] == 0 and ev168["max"] == 0 and st168["pgscan"] > 0 and (st168["pgsteal"] >= st168["pgscan"] - 1 or (st168["steal_to_scan_pct"] or 0.0) >= 99.99) and psi168_z
    return {"epistemic_tags": ["[EMPIRICAL_REAL_188H]", "[MODEL_PROXY]"], "epistemic_label": "[EMPIRICAL_REAL_188H]", "uptime_h": _r(uptime_h), "no_touch_prod_host": NO_TOUCH_PROD_HOST, "sre_check_hours": SRE_CHECK_HOURS, "official_cut_hours": OFFICIAL_CUT_HOURS, "official_cut_clt": OFFICIAL_CUT_CLT, "parsed_188h": p188, "longitudinal_trajectory": traj, "pid_continuity": {"eng_pid": p188_pids.get("ENG", 0), "tg_pid": p188_pids.get("TG", 0), "web_pid_188h": p188_pids.get("WEB", wproc["pid"]), "eng_pid_unchanged": all(p["pids_before"].get("ENG") == p188_pids.get("ENG") for p in (p112, p115, p137, p165, p177) if p), "tg_pid_unchanged": all(p["pids_before"].get("TG") == p188_pids.get("TG") for p in (p112, p115, p137, p165, p177) if p), "web_pid_unchanged_137_to_188": all(p["pids_before"].get("WEB") == p188_pids.get("WEB") for p in (p137, p165, p177) if p), "web_elapsed_str": wproc["elapsed_str"], "web_elapsed_secs": wproc["elapsed_secs"], "web_elapsed_h": wproc["elapsed_h"]}, "byte_parity_and_reclaim_verification": {"rss_anon_kib": wproc["rss_anon_kib"], "rss_anon_bytes": wproc["rss_anon_bytes"], "cgroup_web_anon_bytes": cweb["memory_stat"]["anon"], "rss_anon_minus_cgroup_anon_bytes": wproc["rss_anon_minus_cgroup_anon_bytes"], "rss_anon_matches_cgroup_anon": wproc["rss_anon_matches_cgroup_anon"], "web_events_high_137h": p137["cgroup_web"]["memory_events"]["high"] if p137 else None, "web_events_high_165h": p165["cgroup_web"]["memory_events"]["high"] if p165 else None, "web_events_high_177h": p177["cgroup_web"]["memory_events"]["high"] if p177 else None, "web_events_high_188h": cweb["memory_events"]["high"], "web_events_high_unchanged_137_to_188": all(p["cgroup_web"]["memory_events"]["high"] == cweb["memory_events"]["high"] for p in (p137, p165, p177) if p), "web_pgscan": cweb["memory_stat"]["pgscan"], "web_pgsteal": cweb["memory_stat"]["pgsteal"], "web_steal_to_scan_pct": cweb["memory_stat"]["steal_to_scan_pct"], "web_swap_bytes": cweb["memory_swap_current_bytes"], "web_events_max": cweb["memory_events"]["max"], "web_events_oom": cweb["memory_events"]["oom"], "web_psi_avgs_exact_zero": psiw_z, "vault_du_raw": p188["vault_du_raw"], "vault_du_mib": v188, "df_root": p188["df_root"], "free_m": p188["free_m"]}, "web_anon_slope_evolution": slope_evo, "web_classification": web_cls, "service_168h_health": {"status": "HEALTHY_EMPIRICAL_RECLAIM_PROVEN" if s168_ok else "CHECK_168H_MEMORY_STATE", "action_required_before_432h": not s168_ok, "epistemic_label": "[EMPIRICAL_REAL_188H]", "memory_current_mib": c168["memory_current_mib"], "memory_high_mib": c168["memory_high_mib"], "memory_max_mib": c168["memory_max_mib"], "anon_mib": c168["memory_stat_mib"]["anon"], "inactive_file_mib": c168["memory_stat_mib"]["inactive_file"], "events_high": ev168["high"], "events_max": ev168["max"], "events_oom": ev168["oom"] + ev168["oom_kill"] + ev168["oom_group_kill"], "swap_bytes": c168["memory_swap_current_bytes"], "pgscan": st168["pgscan"], "pgsteal": st168["pgsteal"], "steal_to_scan_pct": st168["steal_to_scan_pct"], "psi_full_total_us": psi168["full"]["total_us"], "psi_full_total_ms": psi168["full"]["total_ms"], "psi_avgs_exact_zero": psi168_z}, "projections_336h_and_432h": {"epistemic_label": "[MODEL_PROXY]", "dt_177_to_188_h": _r(dt177), "dt_165_to_188_h": _r(dt165), "dt_137_to_188_h": _r(dt137), "dt_115_to_188_h": _r(dt115), "dt_112_to_188_h": _r(dt112), "rem_to_336h": _r(r336), "rem_to_432h": _r(r432), "df_size_gib": size_gib, "df_avail_gib": avail_gib, "web_anon": _pb(wa188_ex, lambda p: p["cgroup_web"]["memory_stat"]["anon"] / MIB_B, WEB_MEMORY_HIGH_MIB, WEB_MEMORY_MAX_MIB), "cg168h_anon": _pb(ga188_ex, lambda p: p["cgroup_168h"]["memory_stat"]["anon"] / MIB_B, MEMORY_HIGH_MIB, MEMORY_MAX_MIB), "vault_disk": vdisk}}
def run_mod_ye2026_universe_and_sre(vault_dir: Path, sre_188h_path: Path, *, sre_177h_path: Path | None = None, sre_165h_path: Path | None = None, sre_137h_path: Path | None = None, sre_115h_path: Path | None = None, sre_112h_path: Path | None = None) -> dict[str, Any]:
    """Run 188h YE2026 Universe/R4 audit, PFZ census, and Dual-Cgroup SRE verification (K = 0)."""
    data = _load_vault_m3m5(Path(vault_dir))
    return sanitize_json({"module": "mod_ye2026_universe_and_sre", "epistemic_tags": ["[EMPIRICAL_REAL_188H]", "[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_E8]", "[MODEL_PROXY]"], "integrity": data["integrity"], "universe_and_r4_188h": _build_universe_and_r4(data), "pfz_audit_188h": _build_pfz_188h(data), "sre_188h_audit": _build_sre_188h(Path(sre_188h_path), sre_177h_path, sre_165h_path, sre_137h_path, sre_115h_path, sre_112h_path, data["uptime_h"])})
__all__ = ["parse_sre_memstat", "classify_web_memory_state", "run_mod_ye2026_universe_and_sre"]
