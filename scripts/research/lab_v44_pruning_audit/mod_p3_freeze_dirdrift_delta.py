"""Module P3 — Longitudinal Base->Cur Delta, Cycle-Freeze Autopsy, Stepper T0 & EXP-05 DirDrift/A2.4.
Reusable across 42h -> 63h -> 168h -> 432h V4.3.1 continuous vaults with exact integer E8 aggregation.
"""
from __future__ import annotations

import bisect
from collections import defaultdict
from pathlib import Path
import sys
from typing import Any

_RESEARCH_DIR = str(Path(__file__).resolve().parents[1])
if _RESEARCH_DIR not in sys.path: sys.path.insert(0, _RESEARCH_DIR)

from lab_v44_master42h import (ARM_FAMILY, ARM_ID_TO_DIR, ARM_ORDER, CYCLE_V2_ARMS, DEFAULT_T0_NS, E8, EXPECTED_STEPPER_TARGETS_BPS, FAMILY_ARMS, MANUAL_ARMS, MEMORY_HIGH_MIB, MEMORY_MAX_MIB, REF_ARMS, TIERS, VIP0_MAKER_BPS, VIP0_TAKER_BPS)  # noqa: E402
from lab_v44_master42h.loader_42h import (ns_to_iso, opt_float, quantile, round_clean as rc, safe_float, safe_int, stream_jsonl_forensic)  # noqa: E402

FLUSH_REASONS = frozenset({"CycleFlushV2", "CycleTargetFlush", "ManualCycleFlush"})
STEPPER_PEERS = {"M3": ("M3Manual", "M3Ref", "M3CycleV2"), "M5": ("M5Manual", "M5HeavyRef", "M5HeavyCycleV2"), "M4": ("M4Manual", "M4Ref", "M4FortressV3")}
DD_HORIZONS: tuple[tuple[str, float], ...] = (("15m", 900.0), ("1h", 3600.0), ("4h", 14400.0), ("eof", 1e15))
TP_REF_BPS, LIQ_STOP_BPS = 12.0, -1945.0


def _usd(e8: int, d: int = 4) -> float: return rc(e8 / E8, d)
def _bps(num_e8: int, den_e8: int) -> float: return rc(10_000.0 * num_e8 / den_e8, 2) if den_e8 > 0 else 0.0
def _reg_le_pulse(ser: list[tuple[Any, ...]], pseq: int) -> tuple[Any, ...] | None: return next((r for r in reversed(ser) if r[0] <= pseq), ser[0] if ser else None)
def _reg_ge_ts(ser: list[tuple[Any, ...]], ts_ns: int) -> tuple[Any, ...] | None: return next((r for r in ser if r[1] >= ts_ns), ser[-1] if ser else None)


def _ols(pts: list[tuple[float, float]]) -> dict[str, Any]:
    n = len(pts)
    if n == 0: return {"n": 0, "t_start_h": 0.0, "t_end_h": 0.0, "slope_kib_per_h": 0.0, "r2": 0.0, "start_kib": 0.0, "end_kib": 0.0, "delta_kib": 0.0, "max_kib": 0.0}
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    mx, my = sum(xs) / n, sum(ys) / n
    sxx, sxy, syy = sum((x - mx) ** 2 for x in xs), sum((x - mx) * (y - my) for x, y in pts), sum((y - my) ** 2 for y in ys)
    sl, r2 = ((sxy / sxx) if sxx > 1e-12 else 0.0), (((sxy * sxy) / (sxx * syy)) if (sxx > 1e-12 and syy > 1e-12) else 0.0)
    return {"n": n, "t_start_h": rc(xs[0], 4), "t_end_h": rc(xs[-1], 4), "slope_kib_per_h": rc(sl, 3), "r2": rc(r2, 4),
            "start_kib": rc(ys[0], 1), "end_kib": rc(ys[-1], 1), "delta_kib": rc(ys[-1] - ys[0], 1), "max_kib": rc(max(ys), 1)}


def _l5_leg_e8(tr: dict[str, Any], oc: int, m1: dict[str, list[dict[str, Any]]], m1_ts: dict[str, list[int]]) -> tuple[int, int]:
    sym, not_u = str(tr.get("symbol") or ""), max(0.0, safe_int(tr.get("filled_notional_e8")) / E8)
    bars = m1.get(sym) or []
    if bars:
        b = bars[min(bisect.bisect_left(m1_ts[sym], safe_int(tr.get("close_ts_ns"))), len(bars) - 1)]
        l5_u, sp = max(0.0, safe_int(b["min_bid_l5_e8"] if tr.get("side") == "Long" else b["min_ask_l5_e8"]) / E8), max(0.0, safe_float(b.get("spread_bps")))
    else:
        l5_u, sp = 0.0, max(0.0, safe_float(tr.get("exit_spread_byb_bps")))
    imp = (not_u / max(l5_u, 1.0)) if l5_u > 0.0 else min(not_u, 25.0)
    return int(round(not_u * (0.5 * sp + 2.0 * imp) / 1e4 * E8)), int(round(not_u * (sp + 4.0 * imp * (1.0 + 0.15 * max(0, oc - 1))) / 1e4 * E8))


def _resolve_bounds(ds: dict[str, Any], base_m: dict[str, Any] | None) -> dict[str, Any]:
    meta = ds["meta"]
    cur_ps, first_ts, cur_ts = safe_int(meta.get("pulse_seq")), safe_int(meta.get("first_ts_ns")), max(safe_int(meta.get("ts_ns")), safe_int(meta.get("last_ts_ns")))
    cur_h = safe_float(meta.get("uptime_h")) or (safe_int(meta.get("uptime_secs")) / 3600.0)
    if base_m and isinstance(base_m.get("meta"), dict):
        bm = base_m["meta"]
        base_ps, base_ts, base_h = safe_int(bm.get("pulse_seq")), safe_int(bm.get("ts_ns")) or safe_int(bm.get("last_ts_ns")), safe_float(bm.get("uptime_h")) or (safe_int(bm.get("uptime_secs")) / 3600.0)
    else:
        base_ps = max(1, cur_ps // 2)
        pm = next((p for p in reversed(ds.get("market_1m", {}).get("pulses") or ()) if safe_int(p.get("pulse_seq")) <= base_ps), None)
        base_ts = safe_int(pm.get("ts_ns")) if pm else (first_ts + (cur_ts - first_ts) // 2)
        base_h = max(0.0, (base_ts - first_ts) / 3.6e12) if first_ts > 0 else cur_h / 2.0
    return {"baseline_provided": base_m is not None, "base_uptime_h": rc(base_h, 4), "cur_uptime_h": rc(cur_h, 4), "delta_h": rc(max(0.0, cur_h - base_h), 4),
            "base_pulse_seq": base_ps, "cur_pulse_seq": cur_ps, "base_last_ts_ns": base_ts, "base_last_iso": ns_to_iso(base_ts), "cur_last_ts_ns": cur_ts, "cur_last_iso": ns_to_iso(cur_ts)}


def _build_longitudinal_delta(ds: dict[str, Any], base_m: dict[str, Any] | None, cur_m: dict[str, Any] | None, bnd: dict[str, Any]) -> dict[str, Any]:
    reg, base_ps, base_ts, cur_h, base_h, delta_h = ds["regime_series"], bnd["base_pulse_seq"], bnd["base_last_ts_ns"], bnd["cur_uptime_h"], bnd["base_uptime_h"], max(bnd["delta_h"], 1e-6)
    tr_b, tr_c, op_b, op_c, cy_b, cy_c = (defaultdict(int) for _ in range(6))
    for t in ds["trades"]:
        a, fts, cts = str(t.get("arm") or ""), safe_int(t.get("first_fill_ts_ns")), safe_int(t.get("close_ts_ns"))
        tr_c[a] += 1; tr_b[a] += int(cts <= base_ts); op_b[a] += int(fts <= base_ts < cts)
    for op in ds["open_positions"]:
        a = str(op.get("arm") or ""); op_c[a] += 1; op_b[a] += int(safe_int(op.get("entry_ts_ns")) <= base_ts)
    for cf in ds["events_by_type"].get("cycle_flush") or ():
        a = str(cf.get("arm") or ""); cy_c[a] += 1; cy_b[a] += int(safe_int(cf.get("ts_ns")) <= base_ts)
    ae8: dict[str, tuple[int, int, int, int]] = {}
    for arm in ARM_ORDER:
        eb = ec = vlb = vlc = f15b = f15c = 0
        for tier in TIERS:
            ser = reg.get((arm, tier)) or []
            rb, re = _reg_le_pulse(ser, base_ps), (ser[-1] if ser else None)
            if rb: eb += safe_int(rb[2]); vlb += safe_int(rb[4]); f15b += safe_int(rb[5])
            if re: ec += safe_int(re[2]); vlc += safe_int(re[4]); f15c += safe_int(re[5])
        ae8[arm] = (eb, ec, vlc - vlb, f15c - f15b)
    def _agg(arms: tuple[str, ...], extra: dict[str, Any]) -> dict[str, Any]:
        eb, ec, dvl, df15 = (sum(ae8[a][i] for a in arms) for i in range(4))
        tb, tc, ob, oc, cb, cc = (sum(m[a] for a in arms) for m in (tr_b, tr_c, op_b, op_c, cy_b, cy_c))
        return {**extra, "e_mtm_base_usd": _usd(eb), "e_mtm_cur_usd": _usd(ec), "delta_e_mtm_usd": _usd(ec - eb), "delta_vl_usd": _usd(dvl), "delta_f15_usd": _usd(df15),
                "trades_base": tb, "trades_cur": tc, "delta_trades": tc - tb, "open_base": ob, "open_cur": oc, "delta_open_count": oc - ob, "cycles_base": cb, "cycles_cur": cc, "delta_cycles": cc - cb}
    by_arm = {a: _agg((a,), {"arm": a, "family": ARM_FAMILY[a]}) for a in ARM_ORDER}
    by_family = {f: _agg(arms, {"group": f, "arms_count": len(arms)}) for f, arms in FAMILY_ARMS.items()}
    xcheck: dict[str, Any] = {"baseline_provided": base_m is not None}
    if base_m:
        bm, b_tbl = base_m.get("meta") or {}, ((base_m.get("mod_b_cycles_v2_v3_stepper") or {}).get("stepper_clean_window_t0") or {}).get("all_16_arms_by_tier") or {}
        max_d = max((abs(by_arm[a]["e_mtm_base_usd"] - sum(safe_float(b_tbl[a].get(t, {}).get("e_mtm_eof_usd")) for t in TIERS)) for a in ARM_ORDER if a in b_tbl), default=0.0)
        td, od, cd = sum(tr_b.values()) - safe_int(bm.get("trades_count")), sum(op_b.values()) - safe_int(bm.get("total_open_positions")), sum(cy_b.values()) - safe_int((bm.get("cycle_totals") or {}).get("global"))
        xcheck.update({"trades_diff_vs_base_master": td, "open_diff_vs_base_master": od, "cycles_diff_vs_base_master": cd, "max_arm_emtm_diff_usd": rc(max_d, 4), "exact_tape_match": td == 0 and od == 0 and cd == 0 and max_d < 0.01})
    rss_ser = ds.get("feeder_rss_series") or []
    t0_run, rem_168, rem_432 = (rss_ser[0][0] if rss_ser else safe_int(ds["meta"].get("first_ts_ns"))), max(0.0, 168.0 - cur_h), max(0.0, 432.0 - cur_h)
    eng_w = [((ts - t0_run) / 3.6e12, float(er)) for ts, _, er, _ in rss_ser if ts >= base_ts and er > 0]
    feed_w = [((ts - t0_run) / 3.6e12, float(fr)) for ts, _, _, fr in rss_ser if ts >= base_ts and fr > 0]
    b_rss = ((base_m or {}).get("mod_a_health_rss_t0") or {}).get("rss_audit") or {}
    def _rchan(pts: list[tuple[float, float]], key: str) -> dict[str, Any]:
        st = _ols(pts)
        sl, ek, bh2 = st["slope_kib_per_h"], st["end_kib"], opt_float(((b_rss.get(key) or {}).get("h2") or {}).get("slope_kib_per_h"))
        diag = "CONFIRMED_PLATEAU" if (sl <= 50.0 or (sl < 100.0 and st["r2"] < 0.25)) else "CONTINUED_DRIFT"
        return {**st, "baseline_h2_slope_kib_per_h": rc(bh2, 3) if bh2 is not None else None, "slope_delta_vs_base_h2": rc(sl - bh2, 3) if bh2 is not None else None,
                "diagnosis": diag, "end_mib": rc(ek / 1024.0, 2), "proj_168h_mib": rc((ek + max(0.0, sl) * rem_168) / 1024.0, 2), "proj_432h_mib": rc((ek + max(0.0, sl) * rem_432) / 1024.0, 2)}
    er_d, fr_d = _rchan(eng_w, "engine_rss"), _rchan(feed_w, "feeder_rss")
    c168, c432 = rc(er_d["proj_168h_mib"] + fr_d["proj_168h_mib"], 2), rc(er_d["proj_432h_mib"] + fr_d["proj_432h_mib"], 2)
    rss_audit = {"window_h": [bnd["base_uptime_h"], bnd["cur_uptime_h"]], "engine_rss": er_d, "feeder_rss": fr_d,
                 "overall_diagnosis": "CONFIRMED_PLATEAU" if (er_d["diagnosis"] == "CONFIRMED_PLATEAU" and fr_d["diagnosis"] == "CONFIRMED_PLATEAU") else "CONTINUED_DRIFT",
                 "combined_current_mib": rc(er_d["end_mib"] + fr_d["end_mib"], 2), "combined_proj_168h_mib": c168, "combined_proj_432h_mib": c432, "memory_high_mib": MEMORY_HIGH_MIB,
                 "memory_max_mib": MEMORY_MAX_MIB, "safe_under_memory_high_168h": c168 < MEMORY_HIGH_MIB, "safe_under_memory_high_432h": c432 < MEMORY_HIGH_MIB, "safe_under_memory_max_432h": c432 < MEMORY_MAX_MIB}
    cur_d, b_d = ds["disk_audit"], ((base_m or {}).get("mod_a_health_rss_t0") or {}).get("disk_footprint") or {}
    cmib, crate, bmib, brate = safe_float(cur_d.get("total_mib")), safe_float(cur_d.get("mib_per_h")), opt_float(b_d.get("total_mib")), opt_float(b_d.get("mib_per_h"))
    irate = ((cmib - bmib) / delta_h) if bmib is not None else crate
    rb_c, rc_c = sum(1 for ts, st, _, _ in rss_ser if st == "RECONNECT" and ts <= base_ts), sum(1 for _, st, _, _ in rss_ser if st == "RECONNECT")
    disk_reconn = {"disk_base_mib": rc(bmib, 3) if bmib is not None else None, "disk_cur_mib": rc(cmib, 3), "disk_delta_mib": rc(cmib - bmib, 3) if bmib is not None else None,
                   "rate_0_to_base_mib_per_h": rc(brate, 4) if brate is not None else None, "rate_base_to_cur_mib_per_h": rc(irate, 4), "rate_cumulative_mib_per_h": rc(crate, 4),
                   "proj_168h_inc_mib": rc(cmib + max(0.0, irate) * rem_168, 2), "proj_432h_inc_mib": rc(cmib + max(0.0, irate) * rem_432, 2), "proj_168h_cum_mib": rc(cmib + max(0.0, crate) * rem_168, 2),
                   "proj_432h_cum_mib": rc(cmib + max(0.0, crate) * rem_432, 2), "reconnects_base": rb_c, "reconnects_cur": rc_c, "delta_reconnects": rc_c - rb_c,
                   "reconnect_rate_base_per_h": rc(rb_c / max(base_h, 1e-6), 4), "reconnect_rate_window_per_h": rc((rc_c - rb_c) / delta_h, 4)}
    return {"bounds": bnd, "baseline_crosscheck": xcheck, "current_master_provided": cur_m is not None, "global_16_arms": _agg(ARM_ORDER, {"group": "GLOBAL_16", "arms_count": len(ARM_ORDER)}),
            "by_family": by_family, "by_arm": by_arm, "rss_window_audit": rss_audit, "disk_and_reconnect_delta": disk_reconn}


def _build_cycle_freeze_autopsy(ds: dict[str, Any], vault_dir: Path, bnd: dict[str, Any]) -> dict[str, Any]:
    base_ps, base_ts, cyc_arms = bnd["base_pulse_seq"], bnd["base_last_ts_ns"], [a for a in ARM_ORDER if a not in REF_ARMS]
    tgt_tbl, v2_tbl, near_t, near_v2 = {}, {}, [], []
    for arm in cyc_arms:
        is_v2, trk, st = arm in CYCLE_V2_ARMS, {}, {}
        for row, _ in stream_jsonl_forensic(vault_dir / ARM_ID_TO_DIR[arm] / "regime_1m.jsonl", st):
            if safe_int(row.get("pulse_seq")) <= base_ps: continue
            ts_ns = safe_int(row.get("ts_ns"))
            for t in row.get("tiers") or ():
                tier, cf = str(t.get("tier") or ""), t.get("cycle_flush") or {}
                if not is_v2:
                    ge8, wb = safe_int(cf.get("realizable_equity_e8")) - safe_int(cf.get("target_e8")), max(safe_int(cf.get("cycle_start_w_op_e8")), safe_int(cf.get("target_e8")), 1)
                    c = trk.setdefault(tier, [ge8, wb, ts_ns, ge8, wb, cf])
                    if ge8 > c[0]: c[0], c[1], c[2] = ge8, wb, ts_ns
                    c[3], c[4], c[5] = ge8, wb, cf
                else:
                    rp, tp = safe_float(cf.get("ratio_pct")), safe_float(cf.get("theta_pct"))
                    diff, gvs, vr = rp - tp, safe_int(cf.get("cycle_op_gain_e8")) - safe_int(cf.get("g_min_e8")), (cf.get("ratio_bps") is not None or rp > 0.0)
                    c = trk.setdefault(tier, [diff if vr else None, rp, tp, str(cf.get("cycle_state") or ""), ts_ns, gvs, cf])
                    if vr and (c[0] is None or diff < c[0]): c[0], c[1], c[2], c[3], c[4] = diff, rp, tp, str(cf.get("cycle_state") or ""), ts_ns
                    if gvs > c[5]: c[5] = gvs
                    c[6] = cf
        (v2_tbl if is_v2 else tgt_tbl)[arm] = {}
        for tier in TIERS:
            c = trk.get(tier)
            if not c: continue
            if not is_v2:
                lcf = c[5]
                ent = {"arm": arm, "tier": tier, "target_bps": safe_int(lcf.get("target_bps")), "best_gap_to_target_e8": c[0], "best_gap_to_target_usd": _usd(c[0]), "best_gap_bps": _bps(c[0], c[1]),
                       "best_gap_ts_iso": ns_to_iso(c[2]), "eof_gap_to_target_e8": c[3], "eof_gap_to_target_usd": _usd(c[3]), "eof_gap_bps": _bps(c[3], c[4]),
                       "cycle_elapsed_h": rc(safe_float(lcf.get("cycle_elapsed_h")), 2), "cycle_state": str(lcf.get("cycle_state") or ""), "red_positions_count": safe_int(lcf.get("red_positions_count"))}
                tgt_tbl[arm][tier] = ent; near_t.append(ent)
            else:
                lcf = c[6]; erp, etp = safe_float(lcf.get("ratio_pct")), safe_float(lcf.get("theta_pct"))
                ent = {"arm": arm, "tier": tier, "min_ratio_minus_theta_pp": rc(c[0], 2) if c[0] is not None else None, "min_ratio_pct": rc(c[1], 2), "theta_at_min_pct": rc(c[2], 2),
                       "state_at_min": c[3], "min_gap_ts_iso": ns_to_iso(c[4]), "max_cycle_op_gain_vs_gmin_e8": c[5], "max_cycle_op_gain_vs_gmin_usd": _usd(c[5]), "eof_ratio_pct": rc(erp, 2),
                       "eof_theta_pct": rc(etp, 2), "eof_ratio_minus_theta_pp": rc(erp - etp, 2), "eof_cycle_op_gain_e8": safe_int(lcf.get("cycle_op_gain_e8")),
                       "eof_g_min_e8": safe_int(lcf.get("g_min_e8")), "cycle_state": str(lcf.get("cycle_state") or ""), "cycle_elapsed_h": rc(safe_float(lcf.get("cycle_elapsed_h")), 2), "red_positions_count": safe_int(lcf.get("red_positions_count"))}
                v2_tbl[arm][tier] = ent; near_v2.append(ent)
    st_e8, sr_e8, scnt, srcnt, as_e8, as_cnt = (defaultdict(int) for _ in range(6))
    s_arms, s_mae, s_hold, tot_op_e8, tot_red_e8, op_cyc_cnt = defaultdict(set), defaultdict(float), defaultdict(float), 0, 0, 0
    for op in ds["open_positions"]:
        arm = str(op.get("arm") or "")
        if arm in REF_ARMS: continue
        sym, u = str(op.get("symbol") or ""), safe_int(op.get("upnl_e8"))
        op_cyc_cnt += 1; tot_op_e8 += u; st_e8[sym] += u; scnt[sym] += 1; s_arms[sym].add(arm); as_e8[(arm, sym)] += u; as_cnt[(arm, sym)] += 1
        s_mae[sym], s_hold[sym] = max(s_mae[sym], safe_float(op.get("mae_bps"))), max(s_hold[sym], safe_float(op.get("hold_secs")) / 3600.0)
        if u < 0: tot_red_e8 += u; sr_e8[sym] += u; srcnt[sym] += 1
    top_sym = [{"symbol": s, "positions_count": scnt[s], "red_positions_count": srcnt[s], "arms_affected": len(s_arms[s]), "upnl_e8": st_e8[s], "upnl_usd": _usd(st_e8[s]),
                "red_upnl_e8": sr_e8[s], "red_upnl_usd": _usd(sr_e8[s]), "share_of_red_drag_pct": rc(100.0 * sr_e8[s] / tot_red_e8, 2) if tot_red_e8 < 0 else 0.0,
                "share_of_total_upnl_pct": rc(100.0 * st_e8[s] / tot_op_e8, 2) if tot_op_e8 != 0 else 0.0, "max_mae_bps": rc(s_mae[s], 1), "max_hold_h": rc(s_hold[s], 2)}
               for s in sorted(st_e8, key=lambda x: sr_e8[x])]
    top_as = [{"arm": a, "symbol": s, "positions_count": as_cnt[(a, s)], "upnl_e8": e8, "upnl_usd": _usd(e8)} for (a, s), e8 in sorted(as_e8.items(), key=lambda kv: kv[1])[:20]]
    sweeps, sw_pre, sw_win, pre_e8, win_e8 = sorted(ds["events_by_type"].get("vault_sweep") or (), key=lambda e: safe_int(e.get("ts_ns"))), [], [], 0, 0
    for sw in sweeps:
        ts, amt = safe_int(sw.get("ts_ns")), safe_int(sw.get("amount_e8"))
        rec = {"arm": str(sw.get("arm") or ""), "tier": str(sw.get("tier") or ""), "ts_ns": ts, "ts_iso": ns_to_iso(ts), "amount_e8": amt, "amount_usd": _usd(amt), "vault_locked_after_usd": _usd(safe_int(sw.get("vault_locked_after_e8"))), "phase_after": str(sw.get("phase_after") or "")}
        if ts <= base_ts: sw_pre.append(rec); pre_e8 += amt
        else: sw_win.append(rec); win_e8 += amt
    cfl = ds["events_by_type"].get("cycle_flush") or ()
    cpre, cwin_e8 = sum(1 for c in cfl if safe_int(c.get("ts_ns")) <= base_ts), sum(safe_int(c.get("vault_transfer_e8")) for c in cfl if safe_int(c.get("ts_ns")) > base_ts)
    return {
        "freeze_summary": {"window_h": bnd["delta_h"], "cycles_pre_base": cpre, "cycles_in_window": len(cfl) - cpre, "cycles_total": len(cfl), "cycle_arms_count": len(cyc_arms)},
        "target_mtm_arms": tgt_tbl, "cycle_v2_arms": v2_tbl, "closest_target_approaches_top5": sorted(near_t, key=lambda r: -r["best_gap_bps"])[:5],
        "closest_v2_approaches_top5": sorted(near_v2, key=lambda r: (r["min_ratio_minus_theta_pp"] is None, r["min_ratio_minus_theta_pp"] or 1e9))[:5],
        "anchor_positions_blocking_cycles": {"cycle_arms_open_positions_count": op_cyc_cnt, "total_open_upnl_e8": tot_op_e8, "total_open_upnl_usd": _usd(tot_op_e8), "total_red_drag_e8": tot_red_e8, "total_red_drag_usd": _usd(tot_red_e8), "by_symbol_global": top_sym, "top_arm_symbol_anchors": top_as},
        "ref_option_a_plus_contrast": {"pre_base_count": len(sw_pre), "pre_base_locked_e8": pre_e8, "pre_base_locked_usd": _usd(pre_e8), "in_freeze_window_count": len(sw_win), "in_freeze_locked_e8": win_e8, "in_freeze_locked_usd": _usd(win_e8), "total_ref_sweeps_count": len(sweeps), "total_ref_locked_e8": pre_e8 + win_e8, "total_ref_locked_usd": _usd(pre_e8 + win_e8), "cycle_arms_in_freeze_locked_e8": cwin_e8, "cycle_arms_in_freeze_locked_usd": _usd(cwin_e8), "sweeps_pre_base": sw_pre, "sweeps_in_freeze_window": sw_win},
    }


def _build_stepper_clean_window(ds: dict[str, Any], bnd: dict[str, Any], m1: dict[str, list[dict[str, Any]]], m1_ts: dict[str, list[int]], t0_ns: int) -> dict[str, Any]:
    acks = ds["events_by_type"].get("manual_command_ack") or ()
    acks_post = sum(1 for a in acks if safe_int(a.get("ts_ns")) > t0_ns)
    snaps = {(str(s.get("arm") or ""), str(s.get("tier") or "")): safe_int(s.get("target_bps")) for s in (ds["latest_state"].get("snapshots") or ())}
    t_lock = {a: {t: snaps.get((a, t), 0) for t in TIERS} for a in sorted(MANUAL_ARMS)}
    t_ok = all(t_lock[a][t] == EXPECTED_STEPPER_TARGETS_BPS[t] for a in MANUAL_ARMS for t in TIERS)
    hyg = {"t0_ns": t0_ns, "t0_iso": ns_to_iso(t0_ns), "eof_iso": ns_to_iso(bnd["cur_last_ts_ns"]), "clean_window_h": rc(max(0.0, (bnd["cur_last_ts_ns"] - t0_ns) / 3.6e12), 4),
           "acks_pre_t0": len(acks) - acks_post, "acks_post_t0": acks_post, "http_503_lock_respected": acks_post == 0, "stepper_targets_match_20_40_25_50": t_ok, "manual_targets_locked": t_lock, "hygiene_pass": acks_post == 0 and t_ok}
    reg, base_ps, base_ts, post_fl, fl_tr = ds["regime_series"], bnd["base_pulse_seq"], bnd["base_last_ts_ns"], defaultdict(list), defaultdict(list)
    for c in ds["events_by_type"].get("cycle_flush") or ():
        if safe_int(c.get("ts_ns")) >= t0_ns: post_fl[(str(c.get("arm") or ""), str(c.get("tier") or ""))].append(c)
    for t in ds["trades"]:
        if str(t.get("exit_reason") or "") in FLUSH_REASONS and safe_int(t.get("close_ts_ns")) >= t0_ns: fl_tr[(str(t.get("arm") or ""), str(t.get("tier") or ""))].append(t)
    sb = {}
    for fam, peers in STEPPER_PEERS.items():
        fa, f4 = {}, {}
        for arm in peers:
            bt, sr, se1, se2, svl, sf15, sc = {}, 0, 0, 0, 0, 0, 0
            for tier in TIERS:
                ser = reg.get((arm, tier)) or []
                r0, re = _reg_ge_ts(ser, t0_ns), (ser[-1] if ser else None)
                dem, dvl, df15 = ((safe_int(re[i]) - safe_int(r0[i])) if (r0 and re) else 0 for i in (2, 4, 5))
                fls = post_fl.get((arm, tier), [])
                ocm, e1i, e2i = {safe_int(f.get("ts_ns")): safe_int(f.get("open_count_at_flush")) for f in fls}, 0, 0
                for tr in fl_tr.get((arm, tier), []):
                    c1, c2 = _l5_leg_e8(tr, max(ocm.get(safe_int(tr.get("close_ts_ns")), 1), 1), m1, m1_ts)
                    e1i += c1; e2i += c2
                bt[tier] = {"target_bps": EXPECTED_STEPPER_TARGETS_BPS[tier] if arm in MANUAL_ARMS else snaps.get((arm, tier), 0), "delta_t0_eof_raw_usd": _usd(dem), "delta_t0_eof_e1_usd": _usd(dem - e1i),
                            "delta_t0_eof_e2_usd": _usd(dem - e2i), "l5_e1_impact_usd": _usd(e1i), "l5_e2_impact_usd": _usd(e2i), "delta_vl_t0_eof_usd": _usd(dvl), "delta_f15_t0_eof_usd": _usd(df15), "cycles_post_t0": len(fls)}
                sr += dem; se1 += dem - e1i; se2 += dem - e2i; svl += dvl; sf15 += df15; sc += len(fls)
            fa[arm], f4[arm] = bt, {"delta_t0_eof_raw_usd": _usd(sr), "delta_t0_eof_e1_usd": _usd(se1), "delta_t0_eof_e2_usd": _usd(se2), "delta_vl_t0_eof_usd": _usd(svl), "delta_f15_t0_eof_usd": _usd(sf15), "cycles_post_t0": sc}
        man, ref, v2 = peers
        sb[fam] = {"by_tier": fa, "four_tier_sum": f4, "manual_minus_ref_e2_usd": rc(f4[man]["delta_t0_eof_e2_usd"] - f4[ref]["delta_t0_eof_e2_usd"], 4), "manual_minus_cyclev2_e2_usd": rc(f4[man]["delta_t0_eof_e2_usd"] - f4[v2]["delta_t0_eof_e2_usd"], 4)}
    t2k = {}
    for arm in ("M5Manual", "M5HeavyRef", "M5HeavyCycleV2"):
        ser = reg.get((arm, "Tier2000")) or []
        r0, rb, re, sc = _reg_ge_ts(ser, t0_ns), _reg_le_pulse(ser, base_ps), (ser[-1] if ser else None), sb["M5"]["by_tier"][arm]["Tier2000"]
        db, dc = ((safe_int(rb[2]) - safe_int(r0[2])) if (r0 and rb) else 0), ((safe_int(re[2]) - safe_int(r0[2])) if (r0 and re) else 0)
        f15b, f15c = ((safe_int(rb[5]) - safe_int(r0[5])) if (r0 and rb) else 0), ((safe_int(re[5]) - safe_int(r0[5])) if (r0 and re) else 0)
        t2k[arm] = {"e_mtm_base_usd": _usd(safe_int(rb[2])) if rb else 0.0, "e_mtm_cur_usd": _usd(safe_int(re[2])) if re else 0.0, "delta_t0_base_usd": _usd(db), "delta_t0_eof_usd": _usd(dc), "delta_base_to_cur_usd": _usd(dc - db),
                    "delta_t0_eof_e1_usd": sc["delta_t0_eof_e1_usd"], "delta_t0_eof_e2_usd": sc["delta_t0_eof_e2_usd"], "delta_vl_t0_eof_usd": sc["delta_vl_t0_eof_usd"], "delta_f15_t0_base_usd": _usd(f15b),
                    "delta_f15_t0_eof_usd": _usd(f15c), "cycles_t0_base": sum(1 for f in post_fl.get((arm, "Tier2000"), []) if safe_int(f.get("ts_ns")) <= base_ts), "cycles_post_t0": sc["cycles_post_t0"]}
    m5_upd = {"base_uptime_h": bnd["base_uptime_h"], "cur_uptime_h": bnd["cur_uptime_h"], "arms": t2k,
              "lead_vs_ref_base_usd": rc(t2k["M5Manual"]["delta_t0_base_usd"] - t2k["M5HeavyRef"]["delta_t0_base_usd"], 4), "lead_vs_ref_cur_usd": rc(t2k["M5Manual"]["delta_t0_eof_usd"] - t2k["M5HeavyRef"]["delta_t0_eof_usd"], 4),
              "lead_vs_ref_e2_cur_usd": rc(t2k["M5Manual"]["delta_t0_eof_e2_usd"] - t2k["M5HeavyRef"]["delta_t0_eof_e2_usd"], 4), "lead_vs_cyclev2_base_usd": rc(t2k["M5Manual"]["delta_t0_base_usd"] - t2k["M5HeavyCycleV2"]["delta_t0_base_usd"], 4),
              "lead_vs_cyclev2_cur_usd": rc(t2k["M5Manual"]["delta_t0_eof_usd"] - t2k["M5HeavyCycleV2"]["delta_t0_eof_usd"], 4), "lead_vs_cyclev2_e2_cur_usd": rc(t2k["M5Manual"]["delta_t0_eof_e2_usd"] - t2k["M5HeavyCycleV2"]["delta_t0_eof_e2_usd"], 4)}
    return {"hygiene": hyg, "scoreboard_by_family": sb, "m5_manual_t2000_update": m5_upd}


def _replay_dd_events(evs: list[dict[str, Any]], m1: dict[str, list[dict[str, Any]]], m1_ts: dict[str, list[int]]) -> dict[str, Any]:
    n = len(evs)
    if n == 0: return {"events_count": 0, "tp12_missed_pct": 0.0, "adverse_100bp_avoided_pct": 0.0, "adverse_500bp_avoided_pct": 0.0, "mean_ret_1h_bps": 0.0, "mean_ret_4h_bps": 0.0, "cf_ev_avoided_bps": 0.0, "by_horizon": {}}
    acc = {h: [0, 0, 0, 0, 0, 0.0, 0.0] for h, _ in DD_HORIZONS}
    for e in evs:
        sym, is_l, ts, entry = str(e.get("symbol") or ""), str(e.get("side") or "") == "Long", safe_int(e.get("ts_ns")), float(max(safe_int(e.get("mid_e8")), 1))
        bars, tsl, gt, gl, p100, p500, r100, r500, cl, hi = m1.get(sym) or [], m1_ts.get(sym) or [], False, False, False, False, False, False, 0.0, 0
        def _snap(hn: str) -> None:
            a = acc[hn]; a[0] += int(gt); a[1] += int(p100); a[2] += int(p500); a[3] += int(r100); a[4] += int(r500); a[5] += cl
            a[6] += -((TP_REF_BPS - 2.0 * VIP0_MAKER_BPS) if gt else ((LIQ_STOP_BPS if gl else cl) - VIP0_TAKER_BPS - VIP0_MAKER_BPS))
        for b in bars[bisect.bisect_right(tsl, ts):]:
            dt_s = (b["ts_ns"] - ts) / 1e9
            while hi < len(DD_HORIZONS) - 1 and dt_s > DD_HORIZONS[hi][1]: _snap(DD_HORIZONS[hi][0]); hi += 1
            hsp = 0.5 * max(0.0, safe_float(b.get("spread_bps")))
            if is_l: best, worst, cl = (b["high_mid_e8"] / entry - 1.0) * 1e4 - hsp, (b["low_mid_e8"] / entry - 1.0) * 1e4 - hsp, (b["close_mid_e8"] / entry - 1.0) * 1e4 - hsp
            else: best, worst, cl = (1.0 - b["low_mid_e8"] / entry) * 1e4 - hsp, (1.0 - b["high_mid_e8"] / entry) * 1e4 - hsp, (1.0 - b["close_mid_e8"] / entry) * 1e4 - hsp
            r100 = r100 or worst <= -100.0; r500 = r500 or worst <= -500.0
            if not gt and not gl:
                p100 = p100 or worst <= -100.0; p500 = p500 or worst <= -500.0
                if worst <= LIQ_STOP_BPS: gl = True
                elif best >= TP_REF_BPS: gt = True
        while hi < len(DD_HORIZONS): _snap(DD_HORIZONS[hi][0]); hi += 1
    by_h = {h: {"tp12_missed_pct": rc(100.0 * a[0] / n, 2), "adverse_100bp_pre_tp_pct": rc(100.0 * a[1] / n, 2), "adverse_500bp_pre_tp_pct": rc(100.0 * a[2] / n, 2),
                "adverse_100bp_raw_pct": rc(100.0 * a[3] / n, 2), "adverse_500bp_raw_pct": rc(100.0 * a[4] / n, 2), "mean_ret_bps": rc(a[5] / n, 2), "cf_ev_avoided_bps": rc(a[6] / n, 2), "cf_raw_ev_avoided_bps": rc(-a[5] / n, 2)} for h, a in acc.items()}
    return {"events_count": n, "tp12_missed_pct": by_h["4h"]["tp12_missed_pct"], "adverse_100bp_avoided_pct": by_h["4h"]["adverse_100bp_pre_tp_pct"], "adverse_500bp_avoided_pct": by_h["4h"]["adverse_500bp_pre_tp_pct"],
            "adverse_100bp_raw_4h_pct": by_h["4h"]["adverse_100bp_raw_pct"], "adverse_500bp_raw_4h_pct": by_h["4h"]["adverse_500bp_raw_pct"], "mean_ret_15m_bps": by_h["15m"]["mean_ret_bps"], "mean_ret_1h_bps": by_h["1h"]["mean_ret_bps"],
            "mean_ret_4h_bps": by_h["4h"]["mean_ret_bps"], "mean_ret_eof_bps": by_h["eof"]["mean_ret_bps"], "cf_ev_avoided_bps": by_h["4h"]["cf_ev_avoided_bps"], "cf_ev_avoided_1h_bps": by_h["1h"]["cf_ev_avoided_bps"], "cf_ev_avoided_eof_bps": by_h["eof"]["cf_ev_avoided_bps"], "by_horizon": by_h}


def _build_exp05_dirdrift_a24(ds: dict[str, Any], m1: dict[str, list[dict[str, Any]]], m1_ts: dict[str, list[int]]) -> dict[str, Any]:
    dd_a, ss_a = defaultdict(int), defaultdict(int)
    for s in ds["latest_state"].get("snapshots") or ():
        arm, vb = str(s.get("arm") or ""), s.get("veto_breakdown") or {}
        dd_a[arm] += safe_int(vb.get("dir_drift")); ss_a[arm] += safe_int(vb.get("storm_shield"))
    dd_evs = sorted((e for e in (ds["events_by_type"].get("shield_veto_signal") or ()) if str(e.get("layer") or "") == "dir_drift"), key=lambda e: (safe_int(e.get("ts_ns")), str(e.get("arm") or ""), str(e.get("symbol") or "")))
    by_ass, sym_win, dedup15 = defaultdict(list), {}, {}
    for e in dd_evs:
        arm, sym, side, ts = str(e.get("arm") or ""), str(e.get("symbol") or ""), str(e.get("side") or ""), safe_int(e.get("ts_ns"))
        by_ass[(arm, sym, side)].append(e); dedup15.setdefault((sym, side, ts // 900_000_000_000), e)
        sw = sym_win.get((sym, side)); sym_win[(sym, side)] = [ts, ts] if sw is None else [min(sw[0], ts), max(sw[1], ts)]
    ass_rows = [{"arm": a, "symbol": s, "side": sd, "events_1m_dedup": len(lst), "active_minutes": len({safe_int(x.get("ts_ns")) // 60_000_000_000 for x in lst}),
                 "first_iso": ns_to_iso(safe_int(lst[0].get("ts_ns"))), "last_iso": ns_to_iso(safe_int(lst[-1].get("ts_ns"))),
                 "min_dir_drift_6h_bps": rc(min(dr), 1), "p50_dir_drift_6h_bps": quantile(dr, 0.5, 1) or 0.0, "max_dir_drift_6h_bps": rc(max(dr), 1)}
                for (a, s, sd), lst in sorted(by_ass.items()) for dr in ([safe_float(x.get("dir_drift_6h_bps")) for x in lst],)]
    merged: list[list[int]] = []
    for lo, hi in sorted(sym_win.values()):
        if not merged or lo > merged[-1][1]: merged.append([lo, hi])
        else: merged[-1][1] = max(merged[-1][1], hi)
    reg, paired = ds["regime_series"], {}
    for arm in ("M4FortressV3", "M4TargetV3", "M4TargetV4", "M4Manual", "M4Ref"):
        cl_c = op_c = liq = l2a = ne8 = pwe8 = 0; mmae = 0.0
        for t in ds["trades"]:
            if str(t.get("arm") or "") != arm: continue
            w = sym_win.get((str(t.get("symbol") or ""), str(t.get("side") or "")))
            if w and w[0] <= safe_int(t.get("first_fill_ts_ns")) <= w[1]:
                cl_c += 1; ne8 += safe_int(t.get("net_e8")); er = str(t.get("exit_reason") or ""); liq += int(er == "IsolatedLiquidation"); l2a += int(er == "PruneEmergency"); mmae = max(mmae, safe_float(t.get("mae_bps")))
        for op in ds["open_positions"]:
            if str(op.get("arm") or "") != arm: continue
            w = sym_win.get((str(op.get("symbol") or ""), str(op.get("side") or "")))
            if w and w[0] <= safe_int(op.get("entry_ts_ns")) <= w[1]:
                op_c += 1; ne8 += safe_int(op.get("upnl_e8")) - safe_int(op.get("open_fee_e8")) - safe_int(op.get("open_fund_e8")); mmae = max(mmae, safe_float(op.get("mae_bps")))
        for lo, hi in merged:
            for tier in TIERS:
                ser = reg.get((arm, tier)) or []
                r0, r1 = _reg_ge_ts(ser, lo), _reg_ge_ts(ser, hi)
                if r0 and r1: pwe8 += safe_int(r1[2]) - safe_int(r0[2])
        paired[arm] = {"dirdrift_enabled": arm in {"M4TargetV3", "M4TargetV4", "M4Manual"}, "targeted_closed_trades": cl_c, "targeted_open_trades": op_c, "targeted_liqs": liq,
                       "targeted_l2a_emergencies": l2a, "targeted_net_pnl_e8": ne8, "targeted_net_pnl_usd": _usd(ne8), "targeted_max_mae_bps": rc(mmae, 1), "portfolio_4t_delta_emtm_in_windows_usd": _usd(pwe8)}
    d15 = list(dedup15.values())
    return {
        "snapshot_veto_totals": {"snapshots_audited": len(ds["latest_state"].get("snapshots") or ()), "dir_drift_total": sum(dd_a.values()), "dir_drift_by_arm": {a: c for a, c in sorted(dd_a.items()) if c > 0}, "storm_shield_a24_total": sum(ss_a.values()), "storm_shield_a24_by_arm": {a: c for a, c in sorted(ss_a.items()) if c > 0}},
        "shield_veto_signals_dir_drift": {"total_1m_dedup": len(dd_evs), "unique_15m_windows": len(d15), "merged_utc_windows": [{"start_iso": ns_to_iso(a), "end_iso": ns_to_iso(b), "duration_h": rc((b - a) / 3.6e12, 2)} for a, b in merged], "by_arm_symbol_side": ass_rows},
        "counterfactual_market_1m": {"all_1m_dedup": _replay_dd_events(dd_evs, m1, m1_ts), "unique_15m_dedup": _replay_dd_events(d15, m1, m1_ts), "unique_15m_by_symbol": {s: _replay_dd_events([e for e in d15 if str(e.get("symbol") or "") == s], m1, m1_ts) for s in sorted({str(e.get("symbol") or "") for e in d15})}},
        "paired_live_m4_windows": {"arms": paired, "delta_vs_fortress_portfolio_usd": {a: rc(paired[a]["portfolio_4t_delta_emtm_in_windows_usd"] - paired["M4FortressV3"]["portfolio_4t_delta_emtm_in_windows_usd"], 4) for a in ("M4TargetV3", "M4TargetV4", "M4Manual")}},
    }


def run_mod_p3(dataset: dict[str, Any], vault_dir: Path, baseline_master: dict[str, Any] | None, current_master: dict[str, Any] | None, t0_ns: int = DEFAULT_T0_NS) -> dict[str, Any]:
    """Execute Module P3: longitudinal delta, cycle-freeze autopsy, Stepper T0 & EXP-05 DirDrift/A2.4."""
    bounds, m1 = _resolve_bounds(dataset, baseline_master), dataset.get("market_1m", {}).get("by_symbol") or {}
    m1_ts = {s: [b["ts_ns"] for b in bs] for s, bs in m1.items()}
    return {"longitudinal_delta_base_to_cur": _build_longitudinal_delta(dataset, baseline_master, current_master, bounds), "cycle_freeze_autopsy": _build_cycle_freeze_autopsy(dataset, vault_dir, bounds),
            "stepper_clean_window_updated": _build_stepper_clean_window(dataset, bounds, m1, m1_ts, t0_ns), "exp05_dirdrift_and_a24_audit": _build_exp05_dirdrift_a24(dataset, m1, m1_ts)}
