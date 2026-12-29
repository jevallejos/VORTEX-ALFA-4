"""VORTEX-ALFA-4.4 — M3_11 & M5_HEAVY_17 Streaming Vault Ledger & 115h SRE Parser."""
from __future__ import annotations

import bisect, json, math, re, statistics
from pathlib import Path
from typing import Any, Iterator

from . import ARM_FAMILY, ARM_ROLE, ARM_VAULT_DIR, CLEAN_ARMS, LIQ_ADVERSE_BPS, M3M5_ARMS, M5_HEAVY_17_SYMS, NS_PER_SEC, REAL_TIERS, REGIME_SPLIT_PULSE, TIER_W0_E8, leg_fee_e8, notional_e8

MIB_BYTES, DEDUP_BUCKET_NS = 1_048_576.0, 300 * NS_PER_SEC
M3M5_SET, REAL_TIER_SET, CLEAN_SET = frozenset(M3M5_ARMS), frozenset(REAL_TIERS), frozenset(CLEAN_ARMS)
M3_CLEAN_SET, M5_CLEAN_SET = frozenset(("M3Ref", "M3CycleV2")), frozenset(("M5HeavyRef", "M5HeavyCycleV2"))
DEDUP_EXCL_REASONS, DEDUP_TIER_RANK = frozenset(("CycleFlushV2", "CycleTargetFlush")), {"Tier1000": 0, "Tier2000": 1, "Tier200": 2, "Tier100": 3}
KEEP_MARKET_SYMS, RUST_SENTINELS = frozenset(M5_HEAVY_17_SYMS) | {"BTCUSDT"}, frozenset({4294967295, -2147483648})
BASELINE_112H: dict[str, Any] = {"uptime_h": 112.44, "168h_current_mib": 831.20, "168h_anon_mib": 74.44, "168h_events_high": 35,
                                 "168h_psi_us": 747, "web_current_mib": 104.50, "web_anon_mib": 94.72, "vault_size_mb": 800.8}
_SIZE_RE, _UNIT_MB = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([KMGTP]?)", re.IGNORECASE), {"": 1.0 / MIB_BYTES, "K": 1.0 / 1024.0, "M": 1.0, "G": 1024.0, "T": 1_048_576.0}
_SRE_SECS = (("cgroup 168h", "cg168"), ("cgroup web", "cgweb"), ("memory.events", "events"), ("memory.pressure", "pressure"), ("memory.stat", "stat168"), ("free -m", "free"), ("df -h", "df"), ("vault", "vault"))

def _si(val: Any, default: int = 0) -> int:
    if val is None or isinstance(val, bool): return default
    try: return int(val)
    except (TypeError, ValueError): return default

def _sf(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool): return default
    try: out = float(val)
    except (TypeError, ValueError): return default
    return out if math.isfinite(out) else default

def _opt(val: Any, as_float: bool = False) -> int | float | None:
    if val is None or isinstance(val, bool): return None
    try: num = float(val)
    except (TypeError, ValueError): return None
    if not math.isfinite(num) or num in (4294967295.0, -2147483648.0): return None
    if as_float: return num
    iv = int(round(num)) if isinstance(val, float) else int(val)
    return None if iv in RUST_SENTINELS else iv

def _mib(n: int) -> float: return round(n / MIB_BYTES, 4)

def _sz_mb(tok: str) -> float:
    m = _SIZE_RE.match(tok or "")
    return round(_sf(m.group(1)) * _UNIT_MB.get(m.group(2).upper(), 0.0), 4) if m else 0.0

def _stream_jsonl_safe(path: Path, counts: list[int]) -> Iterator[dict[str, Any]]:
    counts[0] = counts[1] = 0
    if not path.is_file(): return
    pending = False
    with path.open("rb") as fh:
        for raw in fh:
            s = raw.strip()
            if not s: continue
            if pending: counts[1] += 1; pending = False
            try: obj = json.loads(s)
            except (UnicodeDecodeError, json.JSONDecodeError): pending = True; continue
            if isinstance(obj, dict): yield obj
            else: pending = True
    if pending: counts[0] = 1

def read_jsonl_safe(path: Path) -> tuple[list[dict[str, Any]], int, int]:
    """Read UTF-8 JSONL safely, returning (rows, truncated_tail, corrupt_mid)."""
    counts = [0, 0]
    return list(_stream_jsonl_safe(path, counts)), counts[0], counts[1]

def parse_sre_115h_stat(sre_stat_path: Path | None) -> dict[str, Any]:
    """Parse 115h SRE cgroup v2 memory.stat, events, PSI, host stats & 112h->115h deltas."""
    if sre_stat_path is None or not Path(sre_stat_path).is_file():
        return {"present": False, "host": {}, "168h.service": {}, "web.service": {}, "delta_112h_to_115h": {}}
    path, utc, sec = Path(sre_stat_path), "", "header"
    pulses = free_av = sw_used = psi_s = psi_f = 0; disk_av = disk_pct = v_mb = 0.0
    c1 = {"memory.current": 0, "memory.high": 0, "memory.max": 0, "memory.swap.current": 0}
    cw, sw = dict(c1), {"anon": 0, "file": 0, "inactive_file": 0, "slab": 0}
    s1 = {"anon": 0, "file": 0, "inactive_file": 0, "active_file": 0, "slab": 0, "pgscan": 0, "pgsteal": 0}
    ev = {"high": 0, "max": 0, "oom": 0, "oom_kill": 0, "oom_group_kill": 0, "sock_throttled": 0}
    for raw in path.read_text(encoding="utf-8").replace("\r\n", "\n").splitlines():
        ln = raw.strip()
        if not ln or ln.startswith("==="): continue
        if ln.startswith("---"): low = ln.lower(); sec = next((t for ndl, t in _SRE_SECS if ndl in low), "other"); continue
        pts = ln.split()
        if sec in ("header", "cg168"):
            if ln.startswith("UTC:"): utc = ln.split(":", 1)[1].strip()
            elif ln.startswith("MARKET_1M_PULSES:"): pulses = _si(ln.split(":", 1)[1])
            elif "=" in ln and (k := ln.split("=", 1)[0].strip()) in c1: c1[k] = _si(ln.split("=", 1)[1])
        elif sec == "events" and len(pts) >= 2 and pts[0] in ev: ev[pts[0]] = _si(pts[1])
        elif sec == "pressure" and pts and pts[0] in ("some", "full"):
            for tok in pts[1:]:
                if tok.startswith("total="):
                    if pts[0] == "some": psi_s = _si(tok.split("=", 1)[1])
                    else: psi_f = _si(tok.split("=", 1)[1])
        elif sec == "stat168" and len(pts) >= 2 and pts[0] in s1: s1[pts[0]] = _si(pts[1])
        elif sec == "cgweb":
            if "=" in ln and (k := ln.split("=", 1)[0].strip()) in cw: cw[k] = _si(ln.split("=", 1)[1])
            elif len(pts) >= 2 and pts[0] in sw: sw[pts[0]] = _si(pts[1])
        elif sec == "free" and pts:
            if pts[0] == "Mem:" and len(pts) >= 7: free_av = _si(pts[6])
            elif pts[0] == "Swap:" and len(pts) >= 3: sw_used = _si(pts[2])
        elif sec == "df" and len(pts) >= 6 and pts[0].lower() != "filesystem":
            disk_av, disk_pct = round(_sz_mb(pts[3]) / 1024.0, 4), round(_sf(pts[4].rstrip("%")), 2)
        elif sec == "vault" and pts: v_mb = round(_sz_mb(pts[0]), 2)
    cur_b, hi_b, max_b, sw_b = c1["memory.current"], c1["memory.high"], c1["memory.max"], c1["memory.swap.current"]
    pgst_pct, ev_oom = (round(100.0 * s1["pgsteal"] / s1["pgscan"], 4) if s1["pgscan"] > 0 else 100.0), ev["oom"] + ev["oom_kill"] + ev["oom_group_kill"]
    cur_m, hi_m, max_m, an_m, ia_m = _mib(cur_b), _mib(hi_b), _mib(max_b), _mib(s1["anon"]), _mib(s1["inactive_file"])
    an_sh, ia_sh = (round(100.0 * s1["anon"] / cur_b, 4) if cur_b > 0 else 0.0), (round(100.0 * s1["inactive_file"] / cur_b, 4) if cur_b > 0 else 0.0)
    wcur_b, whi_b, wmax_b, wsw_b = cw["memory.current"], cw["memory.high"], cw["memory.max"], cw["memory.swap.current"]
    wcur_m, wan_m, whi_m, wmax_m, wan_sh = _mib(wcur_b), _mib(sw["anon"]), _mib(whi_b), _mib(wmax_b), (round(100.0 * sw["anon"] / wcur_b, 4) if wcur_b > 0 else 0.0)
    up_115 = round(pulses / 60.0, 4) if pulses > 0 else 115.25
    dt_h = round(max(1e-6, up_115 - BASELINE_112H["uptime_h"]), 4)
    d_w_cur, d_w_an = round(wcur_m - BASELINE_112H["web_current_mib"], 4), round(wan_m - BASELINE_112H["web_anon_mib"], 4)
    w_sl = round((d_w_cur * 1024.0) / dt_h, 3)
    w_168, w_432 = round(wcur_m + (w_sl / 1024.0) * max(0.0, 168.0 - up_115), 2), round(wcur_m + (w_sl / 1024.0) * max(0.0, 432.0 - up_115), 2)
    v_168 = ("CRITICAL_SWAP_OOM_OR_ANON_PRESSURE" if (sw_b > 0 or ev_oom > 0 or ev["max"] > 0 or an_m >= 0.75 * hi_m)
             else "HEALTHY_PAGE_CACHE_RECLAIM_PROVEN" if (pgst_pct >= 99.0 and psi_f < 100_000 and an_m < 0.40 * hi_m and ia_sh >= 50.0) else "CHECK_168H_MEMORY")
    v_web = ("CRITICAL_WEB_SWAP_OR_HIGH_BREACHED" if (wsw_b > 0 or wcur_m >= whi_m) else "WATCH_WEB_APPROACHING_HIGH_AT_432H" if w_432 >= whi_m
             else "WATCH_WEB_ANON_DOMINATED_SAFE_432H" if (wcur_m >= 0.60 * whi_m and wan_sh >= 75.0) else "HEALTHY_WEB_CGROUP")
    return {"present": True, "path": str(path),
            "host": {"utc": utc, "market_1m_pulses": pulses, "uptime_h_est": up_115, "free_avail_mb": free_av, "swap_used_mb": sw_used, "disk_avail_gb": disk_av, "disk_use_pct": disk_pct, "vault_size_mb": v_mb},
            "168h.service": {"memory_current_b": cur_b, "memory_high_b": hi_b, "memory_max_b": max_b, "swap_b": sw_b, "anon_b": s1["anon"], "file_b": s1["file"], "inactive_file_b": s1["inactive_file"],
                             "active_file_b": s1["active_file"], "slab_b": s1["slab"], "events_high": ev["high"], "events_max": ev["max"], "events_oom": ev_oom, "pgscan": s1["pgscan"], "pgsteal": s1["pgsteal"],
                             "pgsteal_pct": pgst_pct, "psi_some_total_us": psi_s, "psi_full_total_us": psi_f, "anon_mib": an_m, "inactive_file_mib": ia_m, "current_mib": cur_m, "high_mib": hi_m, "max_mib": max_m,
                             "anon_share_pct": an_sh, "inactive_file_share_pct": ia_sh},
            "web.service": {"memory_current_b": wcur_b, "memory_high_b": whi_b, "memory_max_b": wmax_b, "anon_b": sw["anon"], "file_b": sw["file"], "swap_b": wsw_b,
                            "current_mib": wcur_m, "anon_mib": wan_m, "high_mib": whi_m, "max_mib": wmax_m, "anon_share_pct": wan_sh},
            "delta_112h_to_115h": {"baseline_112h": dict(BASELINE_112H), "uptime_h_115h": up_115, "dt_h": dt_h, "events_high_delta": ev["high"] - BASELINE_112H["168h_events_high"],
                                   "psi_us_delta": psi_f - BASELINE_112H["168h_psi_us"], "168h_current_delta_mib": round(cur_m - BASELINE_112H["168h_current_mib"], 4),
                                   "168h_anon_delta_mib": round(an_m - BASELINE_112H["168h_anon_mib"], 4), "web_current_delta_mib": d_w_cur, "web_anon_delta_mib": d_w_an,
                                   "vault_size_delta_mb": round(v_mb - BASELINE_112H["vault_size_mb"], 2), "web_slope_kib_per_h": w_sl, "web_anon_slope_kib_per_h": round((d_w_an * 1024.0) / dt_h, 3),
                                   "web_168h_mib": w_168, "web_432h_mib": w_432, "verdict_168h": v_168, "verdict_web": v_web}}

def _load_market_1m(path: Path, regime_split_pulse: int) -> tuple[dict[str, Any], int, int]:
    counts, by_sym, pseqs, pts, first_ts, last_ts, split_ts, isf = [0, 0], {s: [] for s in KEEP_MARKET_SYMS}, [], [], 0, 0, 0, math.isfinite
    for rec in _stream_jsonl_safe(path, counts):
        ts_ns, pseq = int(rec.get("ts_ns") or 0), int(rec.get("pulse_seq") or 0)
        pseqs.append(pseq); pts.append(ts_ns)
        if ts_ns > 0 and (first_ts == 0 or ts_ns < first_ts): first_ts = ts_ns
        if ts_ns > last_ts: last_ts = ts_ns
        if pseq == regime_split_pulse: split_ts = ts_ns
        for s in rec.get("symbols") or ():
            sym = s.get("symbol")
            if sym not in KEEP_MARKET_SYMS: continue
            sp, spm, sg = float(s.get("spread_bps") or 0.0), float(s.get("spread_max_1m_bps") or 0.0), float(s.get("sigma_60s_bps") or 0.0)
            by_sym[sym].append({"ts_ns": ts_ns, "pulse_seq": pseq, "mid_e8": int(s.get("mid_e8") or 0), "open_mid_e8": int(s.get("open_mid_e8") or 0),
                                "high_mid_e8": int(s.get("high_mid_e8") or 0), "low_mid_e8": int(s.get("low_mid_e8") or 0), "close_mid_e8": int(s.get("close_mid_e8") or 0),
                                "spread_bps": sp if isf(sp) else 0.0, "spread_max_1m_bps": spm if isf(spm) else 0.0, "min_bid_l5_e8": int(s.get("min_bid_l5_e8") or 0),
                                "min_ask_l5_e8": int(s.get("min_ask_l5_e8") or 0), "sigma_60s_bps": sg if isf(sg) else 0.0, "funding_rate_e8": int(s.get("funding_rate_e8") or 0),
                                "close_oi_e8": int(s.get("close_oi_e8") or 0)})
    by_sym = {sym: bars for sym, bars in by_sym.items() if bars}; ts_by_sym = {}
    for sym, bars in by_sym.items(): bars.sort(key=lambda b: b["ts_ns"]); ts_by_sym[sym] = [b["ts_ns"] for b in bars]
    if split_ts == 0 and pseqs: split_ts = pts[min(bisect.bisect_left(pseqs, regime_split_pulse), len(pts) - 1)]
    return {"by_symbol": by_sym, "ts_by_symbol": ts_by_sym, "pulse_seqs": pseqs, "pulse_ts_ns": pts, "pulses": len(pseqs),
            "first_ts_ns": first_ts, "last_ts_ns": last_ts, "regime_split_pulse": regime_split_pulse, "regime_split_ts_ns": split_ts, "tick_size_by_symbol": {}}, counts[0], counts[1]

def _summarize_blackbox(ev: dict[str, Any], arm_fb: str) -> dict[str, Any]:
    samples, pk_sig, pk_spr, pk_rho, bt, st, ml1 = (ev.get("samples") or ()), 0.0, 0.0, 0.0, 0, 0, 0
    for s in samples:
        pk_sig, pk_spr, pk_rho = max(pk_sig, _sf(s.get("sigma_60s_bps"))), max(pk_spr, _sf(s.get("spread_bps"))), max(pk_rho, _sf(s.get("hawkes_rho")))
        bt += _si(s.get("buy_vol_1s_e8")); st += _si(s.get("sell_vol_1s_e8"))
        for lv in (_si(s.get("bid_l1_e8")), _si(s.get("ask_l1_e8"))):
            if lv > 0 and (ml1 == 0 or lv < ml1): ml1 = lv
    vol, arm = bt + st, str(ev.get("arm") or arm_fb)
    return {"arm": arm, "tier": str(ev.get("tier") or ""), "family": ARM_FAMILY.get(arm, ""), "trade_id": _si(ev.get("trade_id")), "symbol": str(ev.get("symbol") or ""),
            "side": str(ev.get("side") or ""), "ts_ns": _si(ev.get("ts_ns")), "trigger": str(ev.get("trigger") or ""), "entry_px_e8": _si(ev.get("entry_px_e8")),
            "mark_px_e8": _si(ev.get("mark_px_e8")), "mae_bps": _sf(ev.get("mae_bps")), "dist_liq_pct": _sf(ev.get("dist_liq_pct")), "sample_count": len(samples),
            "peak_sigma_60s_bps": round(pk_sig, 4), "peak_spread_bps": round(pk_spr, 4), "peak_hawkes_rho": round(pk_rho, 4), "ofi_1m": round((bt - st) / vol, 4) if vol > 0 else 0.0, "min_l1_e8": ml1}

def _max_simul_red_same_side(plist: list[dict[str, Any]]) -> tuple[int, int, int]:
    ev_s: dict[str, list[tuple[int, int]]] = {"Long": [], "Short": []}
    for p in plist:
        if (p["mae_bps"] >= 50.0 or (p["is_open"] and p["upnl_e8"] < 0)) and p["end_ts_ns"] >= p["entry_ts_ns"] and p["side"] in ev_s:
            ev_s[p["side"]].extend(((p["entry_ts_ns"], 1), (p["end_ts_ns"], -1)))
    pks = {}
    for side, evs in ev_s.items():
        evs.sort(); cur = pk = 0
        for _, d in evs: cur += d; pk = max(pk, cur)
        pks[side] = pk
    return max(pks["Long"], pks["Short"]), pks["Long"], pks["Short"]

def _dedup_indices(positions: list[dict[str, Any]], allowed: frozenset[str]) -> list[int]:
    best: dict[tuple[str, str, int], tuple[tuple[int, int, int, int, str], int]] = {}
    for idx, p in enumerate(positions):
        if p["arm"] not in allowed or p["exit_reason"] in DEDUP_EXCL_REASONS: continue
        bkt, prio = (p["symbol"], p["side"], p["entry_5m_bucket"]), (0 if p["role"] == "Ref" else 1, DEDUP_TIER_RANK.get(p["tier"], 9), p["entry_ts_ns"], p["trade_id"], p["arm"])
        if bkt not in best or prio < best[bkt][0]: best[bkt] = (prio, idx)
    return sorted(pair[1] for pair in best.values())

def _build_position(rec: dict[str, Any], is_open: bool, eof_ts_ns: int, split_ts_ns: int, market_1m: dict[str, Any],
                    tick_by_sym: dict[str, int], fund_by_k: dict[Any, Any], prune_by_k: dict[Any, Any], bb_by_k: dict[Any, Any]) -> dict[str, Any]:
    arm, tier, tid = str(rec.get("arm") or ""), str(rec.get("tier") or ""), _si(rec.get("trade_id"))
    key, sym, side, qty_e8, entry_px_e8 = (arm, tier, tid), str(rec.get("symbol") or ""), str(rec.get("side") or ""), _si(rec.get("qty_e8")), _si(rec.get("entry_px_e8"))
    not_e8, f_ev, p_ev = notional_e8(entry_px_e8, qty_e8), fund_by_k.get(key, []), prune_by_k.get(key, [])
    had_be, em_acts = any(pe["rule"] == "BreakevenDecay" for pe in p_ev), {pe["action"] for pe in p_ev if pe["rule"] == "Emergency"}
    pcls = "L2A" if "emergency_taker_close" in em_acts else ("L2B" if "chronic_taker_close" in em_acts else None)
    bbs = bb_by_k.get(key, []); blackbox = min(bbs, key=lambda b: (0 if b["trigger"] == "near_liq_10pct" else 1, b["ts_ns"])) if bbs else None
    if not is_open:
        entry_ts = _si(rec.get("first_fill_ts_ns")) or _si(rec.get("order_sent_ts_ns")) or _si(rec.get("signal_ts_ns"))
        end_ts, hold_s, exit_px = _si(rec.get("close_ts_ns")), _si(rec.get("hold_ns")) / 1e9, _si(rec.get("exit_px_e8"))
        fr_bps, tp_bps, sig60 = int(round(_sf(rec.get("fill_ratio"), 1.0) * 10000.0)), _sf(rec.get("tp_target_bps")), _sf(rec.get("sigma_60s_bps"))
        gross_e8, fee_in, fee_out, fund_e8, upnl_e8, net_e8, drift_e8 = _si(rec.get("gross_e8")), _si(rec.get("fee_in_e8")), _si(rec.get("fee_out_e8")), _si(rec.get("funding_e8")), 0, _si(rec.get("net_e8")), _si(rec.get("drift_e8"))
        ex_r, pr_r, mfe_bps = str(rec.get("exit_reason") or ""), str(rec.get("prune_rule") or "None"), _sf(rec.get("mfe_bps"))
        liq_px, tp_px, opp_l5, vet, osb = int(round(entry_px_e8 * (1.0 - (1 if side == "Long" else -1) * LIQ_ADVERSE_BPS / 10_000.0))), 0, _si(rec.get("exit_opp_l5_e8")), _si(rec.get("vetoes_caused_while_open")), _si(rec.get("open_slots_before"))
        bz01 = {k: _opt(rec.get(k)) for k in ("age_at_max_mae_s", "best_upnl_after_200bp_bps", "best_upnl_after_max_mae_bps", "sec_to_mae_500_bp")}
        bz02 = {"best_bbo_after_8h_bps": _opt(rec.get("best_bbo_after_8h_bps")), "be_near_miss_cnt": int(_opt(rec.get("be_near_miss_cnt")) or 0), "first_be_touch_ts_ns": _opt(rec.get("first_be_touch_ts_ns"))}
    else:
        entry_ts, end_ts, hold_s, exit_px = _si(rec.get("entry_ts_ns")), eof_ts_ns, _sf(rec.get("hold_secs")), _si(rec.get("mark_px_e8"))
        fr_bps, tp_px, liq_px, ts_arr = _si(rec.get("fill_ratio_bps")) or 10000, _si(rec.get("tp_px_e8")), _si(rec.get("liq_px_e8")), market_1m["ts_by_symbol"].get(sym)
        sig60 = float(market_1m["by_symbol"][sym][max(0, bisect.bisect_right(ts_arr, entry_ts) - 1)]["sigma_60s_bps"]) if ts_arr else 0.0
        tp_bps = abs(tp_px - entry_px_e8) / entry_px_e8 * 10_000.0 if (tp_px > 0 and entry_px_e8 > 0) else 0.0
        upnl_e8, fee_in, fund_e8, fee_out = _si(rec.get("upnl_e8")), _si(rec.get("open_fee_e8")), _si(rec.get("open_fund_e8")), leg_fee_e8(notional_e8(exit_px, qty_e8), True)
        gross_e8, net_e8, drift_e8, ex_r, pr_r, mfe_bps, opp_l5, vet, osb = upnl_e8 + fee_out, upnl_e8 - fee_in - fund_e8, 0, "OPEN_CENSORED_115H", ("BreakevenDecay" if had_be else "None"), 0.0, 0, 0, 0
        bz01 = {"age_at_max_mae_s": None, "best_upnl_after_200bp_bps": None, "best_upnl_after_max_mae_bps": None, "sec_to_mae_500_bp": None}
        bz02 = {"best_bbo_after_8h_bps": None, "be_near_miss_cnt": 0, "first_be_touch_ts_ns": None}
    tp_init = (round(tp_bps, 4) if ((not is_open) and ex_r == "TakeProfitSv" and pr_r != "BreakevenDecay" and tp_bps > 0.0)
               else (round(max(10.0, min(16.0, 0.60 * sig60)), 4) if sig60 > 0.0 else 12.0))
    mae_bps, mdl = _sf(rec.get("mae_bps")), (None if is_open else _opt(rec.get("min_dist_liq_pct"), True))
    return {"idx": -1, "key": key, "arm": arm, "tier": tier, "family": ARM_FAMILY[arm], "role": ARM_ROLE[arm], "trade_id": tid, "symbol": sym, "side": side,
            "is_open": is_open, "entry_ts_ns": entry_ts, "end_ts_ns": end_ts, "hold_s": hold_s, "entry_5m_bucket": entry_ts // DEDUP_BUCKET_NS,
            "regime": "pre_split" if (split_ts_ns > 0 and entry_ts <= split_ts_ns) else "post_split", "qty_e8": qty_e8, "entry_px_e8": entry_px_e8, "exit_px_e8": exit_px,
            "notional_e8": not_e8, "tick_size_e8": tick_by_sym.get(sym, 0), "fill_ratio_bps": fr_bps, "sigma_60s_bps": round(sig60, 4), "tp_target_bps": round(tp_bps, 4),
            "tp_init_bps": tp_init, "tp_px_e8": tp_px, "liq_px_e8": liq_px, "gross_e8": gross_e8, "fee_in_e8": fee_in, "fee_out_e8": fee_out, "funding_e8": fund_e8,
            "upnl_e8": upnl_e8, "net_e8": net_e8, "drift_e8": drift_e8, "exit_reason": ex_r, "prune_rule": pr_r, "prune_class": pcls, "had_be_prune_event": had_be,
            "mfe_bps": mfe_bps, "mae_bps": mae_bps, "min_dist_liq_pct": float(mdl) if mdl is not None else max(0.0, (LIQ_ADVERSE_BPS - mae_bps) / 100.0),
            "exit_opp_l5_e8": opp_l5, "vetoes_caused_while_open": vet, "open_slots_before": osb, "bz01": bz01, "bz02": bz02, "funding_events": f_ev, "prune_events": p_ev, "blackbox": blackbox}

def load_m3_m5_ledger(vault_dir: Path, sre_stat_path: Path | None = None, regime_split_pulse: int = REGIME_SPLIT_PULSE) -> dict[str, Any]:
    """Stream strictly the 10 M3/M5 vaults + market_1m + latest_state into the unified 115h ledger."""
    vdir = Path(vault_dir)
    latest = json.loads((vdir / "latest_state.json").read_text(encoding="utf-8"))
    rsre = sre_stat_path if sre_stat_path is not None else (vdir.parent / "sre_115h_memory_stat.txt")
    sre_115h = parse_sre_115h_stat(rsre if Path(rsre).is_file() else None)
    io_tot, trunc_f, mid_f = [0, 0], {}, {}
    def _trk(rel: str, tr: int, md: int) -> None:
        io_tot[0] += tr; io_tot[1] += md
        if tr: trunc_f[rel] = tr
        if md: mid_f[rel] = md
    market_1m, m_tr, m_md = _load_market_1m(vdir / "market_1m.jsonl", regime_split_pulse); _trk("market_1m.jsonl", m_tr, m_md)
    snaps = {(str(s.get("arm") or ""), str(s.get("tier") or "")): s for s in (latest.get("snapshots") or ()) if str(s.get("arm") or "") in M3M5_SET and str(s.get("tier") or "") in REAL_TIER_SET}
    max_drift = max([abs(_si(latest.get("global_max_abs_drift_e8")))] + [abs(_si(s.get("max_abs_drift_e8"))) for s in snaps.values()])
    raw_trades, raw_ticks, blackboxes, prune_em = [], {}, [], []
    fund_by_k: dict[Any, list[tuple[int, int]]] = {}; prune_by_k: dict[Any, list[dict[str, Any]]] = {}; bb_by_k: dict[Any, list[dict[str, Any]]] = {}
    veto_ts, reg_st = {(a, t): [] for a in M3M5_ARMS for t in REAL_TIERS}, {(a, t): [-1e9, 1e9, 0, 0, 0, -1] for a in M3M5_ARMS for t in REAL_TIERS}
    ev_cnt = {"funding_settlement": 0, "prune_action": 0, "flight_blackbox_60s": 0, "slot_veto_signal": 0}
    for arm in M3M5_ARMS:
        dname = ARM_VAULT_DIR[arm]; adir = vdir / dname
        t_rows, t_tr, t_md = read_jsonl_safe(adir / "trades.jsonl"); _trk(f"{dname}/trades.jsonl", t_tr, t_md)
        for tr in t_rows:
            t_arm, tier = str(tr.get("arm") or arm), str(tr.get("tier") or "")
            if t_arm not in M3M5_SET or tier not in REAL_TIER_SET: continue
            tr["arm"] = t_arm; max_drift = max(max_drift, abs(_si(tr.get("drift_e8"))))
            epx, tbps = _si(tr.get("entry_px_e8")), _sf(tr.get("tick_bps"))
            if epx > 0 and tbps > 0.0: raw_ticks.setdefault(str(tr.get("symbol") or ""), []).append(epx * tbps / 10_000.0)
            raw_trades.append(tr)
        ec = [0, 0]
        for ev in _stream_jsonl_safe(adir / "events.jsonl", ec):
            et = ev.get("event_type")
            if et not in ev_cnt: continue
            ea, etr = str(ev.get("arm") or arm), str(ev.get("tier") or "")
            if ea not in M3M5_SET or etr not in REAL_TIER_SET: continue
            ev_cnt[et] += 1
            if et == "funding_settlement": fund_by_k.setdefault((ea, etr, _si(ev.get("trade_id"))), []).append((_si(ev.get("ts_ns")), _si(ev.get("funding_cost_e8"))))
            elif et == "prune_action":
                tid, rule, act = _si(ev.get("trade_id")), str(ev.get("rule") or ""), str(ev.get("action") or "")
                pe = {"ts_ns": _si(ev.get("ts_ns")), "rule": rule, "action": act, "cost_e8": _si(ev.get("cost_e8")), "age_secs": _sf(ev.get("age_secs")),
                      "mae_bps": _sf(ev.get("mae_bps")), "dist_liq_pct": _sf(ev.get("dist_liq_pct")), "fill_ratio": _sf(ev.get("fill_ratio")), "sinking_fund_e8": _si(ev.get("sinking_fund_e8"))}
                prune_by_k.setdefault((ea, etr, tid), []).append(pe)
                if rule == "Emergency":
                    pcls = "L2A" if act == "emergency_taker_close" else ("L2B" if act == "chronic_taker_close" else None)
                    prune_em.append({"arm": ea, "tier": etr, "family": ARM_FAMILY[ea], "trade_id": tid, "symbol": str(ev.get("symbol") or ""), "side": str(ev.get("side") or ""), "prune_class": pcls, **pe})
            elif et == "flight_blackbox_60s":
                bb = _summarize_blackbox(ev, ea); bb_by_k.setdefault((bb["arm"], bb["tier"], bb["trade_id"]), []).append(bb); blackboxes.append(bb)
            elif et == "slot_veto_signal": veto_ts[(ea, etr)].append(_si(ev.get("ts_ns")))
        _trk(f"{dname}/events.jsonl", ec[0], ec[1])
        rc = [0, 0]
        for row in _stream_jsonl_safe(adir / "regime_1m.jsonl", rc):
            r_arm, pseq = str(row.get("arm") or arm), int(row.get("pulse_seq") or 0)
            if r_arm not in M3M5_SET: continue
            for td in row.get("tiers") or ():
                tier = td.get("tier")
                if tier not in REAL_TIER_SET: continue
                dr = abs(int(td.get("max_abs_drift_e8") or 0)); max_drift = max(max_drift, dr)
                st, upc, zmb = reg_st[(r_arm, tier)], float(td.get("upnl_pct_cap") or 0.0), int(td.get("zombies_open") or 0)
                if math.isfinite(upc): st[0], st[1] = max(st[0], upc), min(st[1], upc)
                st[2] += 1; st[3] = max(st[3], zmb)
                if pseq >= st[5]: st[4], st[5] = int(td.get("vault_locked_e8") or 0), pseq
        _trk(f"{dname}/regime_1m.jsonl", rc[0], rc[1])

    if io_tot[1] > 0 or max_drift != 0: raise ValueError(f"Vault integrity failure: corrupt_mid={io_tot[1]}, global_max_abs_drift_e8={max_drift}")
    for lst in fund_by_k.values(): lst.sort(key=lambda x: x[0])
    for lst in prune_by_k.values(): lst.sort(key=lambda x: x["ts_ns"])
    tick_by_sym = {s: 10 ** max(0, int(round(math.log10(statistics.median(v))))) for s, v in sorted(raw_ticks.items()) if v}
    market_1m["tick_size_by_symbol"] = tick_by_sym
    eof_ts, split_ts = max(_si(latest.get("ts_ns")), market_1m["last_ts_ns"]), market_1m["regime_split_ts_ns"]
    raw_open = [op for op in (latest.get("open_positions") or ()) if str(op.get("arm") or "") in M3M5_SET and str(op.get("tier") or "") in REAL_TIER_SET]
    positions = ([_build_position(tr, False, eof_ts, split_ts, market_1m, tick_by_sym, fund_by_k, prune_by_k, bb_by_k) for tr in raw_trades]
                 + [_build_position(op, True, eof_ts, split_ts, market_1m, tick_by_sym, fund_by_k, prune_by_k, bb_by_k) for op in raw_open])
    positions.sort(key=lambda p: (p["entry_ts_ns"], p["arm"], p["tier"], p["trade_id"]))
    for i, p in enumerate(positions): p["idx"] = i
    m4_assert = sum(1 for p in positions if p["arm"].startswith("M4") or p["arm"] not in M3M5_SET or p["tier"] not in REAL_TIER_SET)
    if m4_assert != 0: raise ValueError(f"Scope leakage detected: m4_rows_excluded_assertion={m4_assert}")

    views = {"M3_ALL": [i for i, p in enumerate(positions) if p["family"] == "M3"], "M5_ALL": [i for i, p in enumerate(positions) if p["family"] == "M5"],
             "M3M5_ALL": list(range(len(positions))), "M3_REF": [i for i, p in enumerate(positions) if p["arm"] == "M3Ref"],
             "M3_V2": [i for i, p in enumerate(positions) if p["arm"] == "M3CycleV2"], "M5_REF": [i for i, p in enumerate(positions) if p["arm"] == "M5HeavyRef"],
             "M5_V2": [i for i, p in enumerate(positions) if p["arm"] == "M5HeavyCycleV2"], "CLEAN_REF_V2": [i for i, p in enumerate(positions) if p["arm"] in CLEAN_SET],
             "dedup_m3": _dedup_indices(positions, M3_CLEAN_SET), "dedup_m5": _dedup_indices(positions, M5_CLEAN_SET), "dedup_physical": _dedup_indices(positions, CLEAN_SET)}
    pos_by_pt: dict[tuple[str, str], list[dict[str, Any]]] = {(a, t): [] for a in M3M5_ARMS for t in REAL_TIERS}
    for p in positions: pos_by_pt[(p["arm"], p["tier"])].append(p)
    bc01_series, portfolios_summary = {}, {}
    for arm in M3M5_ARMS:
        for tier in REAL_TIERS:
            pt = (arm, tier); plist, vts, s, rs = pos_by_pt[pt], sorted(veto_ts[pt]), snaps.get(pt, {}), reg_st[pt]
            bc01_series[pt] = {"veto_ts_ns": vts, "open_intervals": sorted((p["entry_ts_ns"], p["end_ts_ns"], p["side"]) for p in plist)}
            mr, mrl, mrs = _max_simul_red_same_side(plist)
            portfolios_summary[f"{arm}|{tier}"] = {
                "arm": arm, "tier": tier, "family": ARM_FAMILY[arm], "role": ARM_ROLE[arm], "w0_e8": TIER_W0_E8[tier], "wallet_e8": _si(s.get("wallet_e8")), "equity_mtm_e8": _si(s.get("equity_mtm_e8")),
                "unrealized_pnl_e8": _si(s.get("unrealized_pnl_e8")), "realized_net_e8": _si(s.get("realized_net_e8")), "fees_e8": _si(s.get("fees_e8")), "funding_e8": _si(s.get("funding_e8")),
                "vault_locked_e8": rs[4], "manual_reserve_e8": _si(s.get("manual_reserve_e8")), "max_abs_drift_e8": _si(s.get("max_abs_drift_e8")), "trades_closed": _si(s.get("trades_closed")),
                "wins": _si(s.get("wins")), "losses": _si(s.get("losses")), "win_rate": round(_sf(s.get("win_rate")), 6), "active_slots": _si(s.get("active_slots")), "zombies_open": _si(s.get("zombies_open")),
                "max_zombies_open": rs[3], "liquidations_count": _si(s.get("liquidations_count")), "cycles_completed": _si(s.get("cycles_completed")), "regime_pulses": rs[2],
                "peak_upnl_pct_cap": round(rs[0], 6) if rs[2] > 0 else 0.0, "min_upnl_pct_cap": round(rs[1], 6) if rs[2] > 0 else 0.0, "slot_veto_count": len(vts),
                "max_simultaneous_red_slots_same_side": mr, "max_simultaneous_red_long": mrl, "max_simultaneous_red_short": mrs, "closed_count": sum(1 for p in plist if not p["is_open"]),
                "open_count": sum(1 for p in plist if p["is_open"]), "prune_l2a_count": sum(1 for p in plist if p["prune_class"] == "L2A"), "prune_l2b_count": sum(1 for p in plist if p["prune_class"] == "L2B")}
    up_s = _si(latest.get("uptime_secs"))
    meta = {"vault_dir": str(vdir), "run_id": str(latest.get("run_id") or ""), "engine_version": str(latest.get("engine_version") or ""), "pulse_seq": _si(latest.get("pulse_seq")),
            "ts_ns": _si(latest.get("ts_ns")), "eof_ts_ns": eof_ts, "uptime_secs": up_s, "uptime_h": round(up_s / 3600.0, 4), "regime_split_pulse": regime_split_pulse,
            "regime_split_ts_ns": split_ts, "arms_loaded": len(M3M5_ARMS), "portfolios_loaded": len(portfolios_summary), "m4_rows_excluded_assertion": m4_assert,
            "closed_count": len(raw_trades), "open_count": len(raw_open), "unified_count": len(positions), "view_counts": {k: len(v) for k, v in views.items()},
            "global_max_abs_drift_e8": max_drift, "truncated_tail_total": io_tot[0], "corrupt_mid_total": io_tot[1], "truncated_tail_by_file": trunc_f, "corrupt_mid_by_file": mid_f,
            "tick_size_by_symbol": tick_by_sym, "event_counts": ev_cnt, "blackboxes_count": len(blackboxes), "prune_emergency_count": len(prune_em), "market_1m_pulses": len(market_1m["pulse_seqs"])}
    return {"meta": meta, "market_1m": market_1m, "positions": positions, "views": views, "bc01_series": bc01_series, "portfolios_summary": portfolios_summary,
            "blackboxes": blackboxes, "prune_emergency_events": prune_em, "sre_115h": sre_115h}

__all__ = ["load_m3_m5_ledger", "parse_sre_115h_stat", "read_jsonl_safe"]
