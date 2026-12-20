"""Exact causal E8 integer FSM (EXP_05_DIR_DRIFT) & M1/M3/M4 counterfactual engine."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
import math
import random

from lab_exp05_m2l5 import (
    E8, FSM_REL_BPS, FSM_TRIG_BPS, FSM_WARMUP_MIN, H1_CUTOFF_PULSE,
    HIVOL_12, PRE_V5_CUTOFF_PULSE, STANDARD_12, UNIVERSE_18,
)
from lab_exp05_m2l5.loader_exp05_m2 import ArmData, MarketSeries, OpenPosRec, TradeRec, VaultData

NS_PER_MIN, NS_PER_HOUR = 60_000_000_000, 3_600_000_000_000
HIGHLIGHT_M3_SYMS = frozenset({"LINKUSDT", "NEARUSDT", "SOLUSDT", "DOTUSDT"})

@dataclass(frozen=True)
class SymbolFsmTimeline:
    symbol: str
    pulses: tuple[int, ...]
    ts_ns: tuple[int, ...]
    mid_e8: tuple[int, ...]
    ret_6h_bps: tuple[int | None, ...]
    short_blocked: tuple[bool, ...]
    long_blocked: tuple[bool, ...]
    short_blocked_mins: int
    long_blocked_mins: int
    either_blocked_mins: int
    total_mins: int

def build_symbol_fsm(
    series: MarketSeries, warmup_min: int = FSM_WARMUP_MIN,
    trig_bps: int = FSM_TRIG_BPS, rel_bps: int = FSM_REL_BPS,
) -> SymbolFsmTimeline:
    pulses, ts_ns, mid_e8 = tuple(series.pulses), tuple(series.ts_ns), tuple(series.mid_e8)
    n = len(ts_ns)
    if n == 0:
        return SymbolFsmTimeline(series.symbol, (), (), (), (), (), (), 0, 0, 0, 0)
    warmup_ns, p0 = warmup_min * NS_PER_MIN, pulses[0]
    ret_list: list[int | None] = []
    sb_list: list[bool] = []
    lb_list: list[bool] = []
    sb = lb = False
    for i in range(n):
        prev_idx = bisect_right(ts_ns, ts_ns[i] - warmup_ns) - 1
        if i == 0 or (pulses[i] - p0) < warmup_min or prev_idx < 0 or mid_e8[prev_idx] <= 0:
            ret_list.append(None); sb = lb = False; sb_list.append(False); lb_list.append(False)
            continue
        prev = mid_e8[prev_idx]
        diff = mid_e8[i] - prev
        lhs = diff * 10000
        sb = True if lhs >= trig_bps * prev else (False if lhs <= rel_bps * prev else sb)
        lb = True if lhs <= -trig_bps * prev else (False if lhs >= -rel_bps * prev else lb)
        ret_list.append((abs(diff) * 10000 // prev) * (1 if diff >= 0 else -1))
        sb_list.append(sb); lb_list.append(lb)
    sb_t, lb_t = tuple(sb_list), tuple(lb_list)
    either = sum(1 for s, l in zip(sb_t, lb_t) if s or l)
    return SymbolFsmTimeline(series.symbol, pulses, ts_ns, mid_e8, tuple(ret_list), sb_t, lb_t, sum(sb_t), sum(lb_t), either, n)

def build_vault_fsm(
    vault: VaultData, warmup_min: int = FSM_WARMUP_MIN,
    trig_bps: int = FSM_TRIG_BPS, rel_bps: int = FSM_REL_BPS,
) -> dict[str, SymbolFsmTimeline]:
    return {s: build_symbol_fsm(ms, warmup_min, trig_bps, rel_bps) for s, ms in vault.market.items()}

def is_entry_blocked(timeline: SymbolFsmTimeline | None, entry_ts_ns: int, side: str) -> tuple[bool, int | None]:
    if timeline is None or not timeline.ts_ns:
        return False, None
    idx = bisect_right(timeline.ts_ns, entry_ts_ns) - 1
    if idx < 0:
        return False, None
    return (timeline.long_blocked[idx] if side == "LONG" else timeline.short_blocked[idx]), timeline.ret_6h_bps[idx]

def count_n_eff(liq_trades: list[TradeRec] | tuple[TradeRec, ...], window_ns: int = NS_PER_HOUR) -> int:
    grouped: dict[tuple[str, str], list[int]] = defaultdict(list)
    for t in liq_trades:
        grouped[(t.symbol, t.side)].append(t.exit_ts_ns if t.exit_ts_ns > 0 else t.entry_ts_ns)
    n_eff = 0
    for ts_list in grouped.values():
        ts_list.sort()
        last_ts: int | None = None
        for ts in ts_list:
            if last_ts is None or ts - last_ts > window_ns:
                n_eff += 1
            last_ts = ts
    return n_eff

def _int_median(vals: list[int]) -> int:
    if not vals:
        return 0
    s = sorted(vals); m = len(s)
    return s[m // 2] if (m & 1) else (s[m // 2 - 1] + s[m // 2]) // 2

def _keep(rec: TradeRec | OpenPosRec, universe: frozenset[str] | None, pr: tuple[int | None, int | None] | None) -> bool:
    if universe is not None and rec.symbol not in universe:
        return False
    if pr is not None and ((pr[0] is not None and rec.entry_p < pr[0]) or (pr[1] is not None and rec.entry_p > pr[1])):
        return False
    return True

def _accum_seg(segs: dict[str, int], sym: str, tg: str, base_v: int, delta_v: int) -> None:
    if tg in ("Small", "Large"):
        k = "small" if tg == "Small" else "large"
        segs[k + "_b"] += base_v; segs[k + "_d"] += delta_v
    ek = "eden" if sym == "EDENUSDT" else "ex_eden"
    segs[ek + "_b"] += base_v; segs[ek + "_d"] += delta_v
    sk = "strk" if sym == "STRKUSDT" else "ex_strk"
    segs[sk + "_b"] += base_v; segs[sk + "_d"] += delta_v

def _blocked_window_mins(fsm_map: dict[str, SymbolFsmTimeline], syms: list[str], pr: tuple[int | None, int | None] | None) -> tuple[int, int]:
    blk = tot = 0
    for s in syms:
        tl = fsm_map.get(s)
        if tl is None or not tl.pulses:
            continue
        if pr is None:
            blk += tl.either_blocked_mins; tot += tl.total_mins
        else:
            i0 = 0 if pr[0] is None else bisect_left(tl.pulses, pr[0])
            i1 = len(tl.pulses) if pr[1] is None else bisect_right(tl.pulses, pr[1])
            if i1 > i0:
                tot += i1 - i0
                blk += sum(1 for k in range(i0, i1) if tl.short_blocked[k] or tl.long_blocked[k])
    return blk, tot

def eval_static_exp05(
    arm: ArmData, fsm_map: dict[str, SymbolFsmTimeline],
    universe: frozenset[str] | None = None,
    pulse_range: tuple[int | None, int | None] | None = None,
    seed: int = 42, n_placebo: int = 500,
) -> dict:
    trades = [t for t in arm.trades if _keep(t, universe, pulse_range)]
    opens = [o for o in arm.open_positions if _keep(o, universe, pulse_range)]
    wins_by_tier: dict[str, list[int]] = defaultdict(list)
    for t in trades:
        if t.is_win:
            wins_by_tier[t.tier].append(t.net_pnl_e8)
    tier_med_win = {tier: _int_median(vals) for tier, vals in wins_by_tier.items()}

    segs = {k: 0 for k in ("small_b", "small_d", "large_b", "large_d", "eden_b", "eden_d", "ex_eden_b", "ex_eden_d", "strk_b", "strk_d", "ex_strk_b", "ex_strk_d")}
    sym_deltas: dict[str, int] = defaultdict(int)
    c_pool, c_k = defaultdict(list), defaultdict(int)
    o_pool, o_k = defaultdict(list), defaultdict(int)
    base_rnet = delta_rnet = trades_vetoed = wins_base = wins_vetoed = 0
    liqs_b: list[TradeRec] = []
    liqs_c: list[TradeRec] = []
    for t in trades:
        blk, _ = is_entry_blocked(fsm_map.get(t.symbol), t.entry_ts_ns, t.side)
        base_rnet += t.net_pnl_e8
        dv = -t.net_pnl_e8 if blk else 0
        delta_rnet += dv
        _accum_seg(segs, t.symbol, t.tier_group, t.net_pnl_e8, dv)
        key = (t.tier, t.symbol, t.side)
        c_pool[key].append(-t.net_pnl_e8)
        if blk:
            trades_vetoed += 1; c_k[key] += 1; sym_deltas[t.symbol] += dv
        if t.is_liq:
            liqs_b.append(t)
            if not blk:
                liqs_c.append(t)
        if t.is_win:
            wins_base += 1; wins_vetoed += int(blk)

    base_upnl = delta_upnl = open_vetoed = open_pes_d = open_opt_d = 0
    for o in opens:
        blk, _ = is_entry_blocked(fsm_map.get(o.symbol), o.entry_ts_ns, o.side)
        base_upnl += o.upnl_e8
        dv = -o.upnl_e8 if blk else 0
        delta_upnl += dv
        _accum_seg(segs, o.symbol, o.tier_group, o.upnl_e8, dv)
        key = (o.tier, o.symbol, o.side)
        o_pool[key].append(-o.upnl_e8)
        if blk:
            open_vetoed += 1; o_k[key] += 1; sym_deltas[o.symbol] += dv
            open_pes_d += min(-o.upnl_e8, -tier_med_win.get(o.tier, 0))
            liq_save = o.margin_e8 if o.margin_e8 > 0 else (o.notional_e8 if o.notional_e8 > 0 else abs(o.upnl_e8))
            open_opt_d += max(-o.upnl_e8, liq_save)

    base_mtm, delta_mtm_neu = base_rnet + base_upnl, delta_rnet + delta_upnl
    cf_mtm, pes_delta, opt_delta = base_mtm + delta_mtm_neu, delta_rnet + open_pes_d, delta_rnet + open_opt_d
    assert pes_delta <= delta_mtm_neu <= opt_delta
    neff_b, neff_c = count_n_eff(liqs_b), count_n_eff(liqs_c)
    eval_syms = sorted({t.symbol for t in trades} | {o.symbol for o in opens})
    loso_delta, loso_sym = min(((delta_mtm_neu - sym_deltas[s], s) for s in eval_syms), key=lambda x: (x[0], x[1])) if eval_syms else (0, "")
    blk_mins, tot_mins = _blocked_window_mins(fsm_map, sorted(universe) if universe is not None else sorted(fsm_map), pulse_range)

    p_val, z_val = 1.0, 0.0
    if n_placebo > 0:
        rng = random.Random(seed)
        c_st = [(c_pool[k], c_k[k]) for k in sorted(c_k) if c_k[k] > 0]
        o_st = [(o_pool[k], o_k[k]) for k in sorted(o_k) if o_k[k] > 0]
        ds = [sum(sum(rng.sample(p, k)) for p, k in c_st) + sum(sum(rng.sample(p, k)) for p, k in o_st) for _ in range(n_placebo)]
        p_val = (1 + sum(1 for d in ds if d >= delta_mtm_neu)) / (1 + n_placebo)
        mean_d = sum(ds) / n_placebo
        std_d = math.sqrt(sum(((d - mean_d) / E8) ** 2 for d in ds) / n_placebo) * E8
        z_val = (delta_mtm_neu - mean_d) / std_d if std_d > 0.0 else 0.0

    arm_tot = sum(arm.mtm_e8.values()) if isinstance(arm.mtm_e8, dict) else int(arm.mtm_e8)
    drift_e8 = max(
        abs((segs["small_b"] + segs["large_b"]) - base_mtm), abs((segs["small_d"] + segs["large_d"]) - delta_mtm_neu),
        abs((segs["eden_b"] + segs["ex_eden_b"]) - base_mtm), abs((segs["eden_d"] + segs["ex_eden_d"]) - delta_mtm_neu),
        abs((segs["strk_b"] + segs["ex_strk_b"]) - base_mtm), abs((segs["strk_d"] + segs["ex_strk_d"]) - delta_mtm_neu),
        abs(base_mtm - arm_tot) if (universe is None and pulse_range is None) else 0,
    )
    return {
        "arm_name": arm.name, "universe_count": len(universe) if universe is not None else len(fsm_map), "pulse_range": pulse_range,
        "base_rnet_e8": base_rnet, "base_upnl_e8": base_upnl, "base_mtm_e8": base_mtm,
        "delta_rnet_e8": delta_rnet, "delta_upnl_e8": delta_upnl, "delta_mtm_neu_e8": delta_mtm_neu,
        "cf_rnet_e8": base_rnet + delta_rnet, "cf_upnl_e8": base_upnl + delta_upnl, "cf_mtm_e8": cf_mtm,
        "manski_pes_delta_e8": pes_delta, "manski_opt_delta_e8": opt_delta, "manski_pes_mtm_e8": base_mtm + pes_delta, "manski_opt_mtm_e8": base_mtm + opt_delta,
        "trades_base": len(trades), "trades_vetoed": trades_vetoed, "open_base": len(opens), "open_vetoed": open_vetoed,
        "liqs_base": len(liqs_b), "liqs_cf": len(liqs_c), "delta_liqs": len(liqs_c) - len(liqs_b),
        "neff_base": neff_b, "neff_cf": neff_c, "delta_neff": neff_c - neff_b,
        "wins_base": wins_base, "wins_vetoed": wins_vetoed, "tp_sac_static_pct": 100.0 * wins_vetoed / max(1, wins_base),
        "small_base_mtm_e8": segs["small_b"], "small_delta_e8": segs["small_d"], "large_base_mtm_e8": segs["large_b"], "large_delta_e8": segs["large_d"],
        "eden_base_mtm_e8": segs["eden_b"], "eden_delta_e8": segs["eden_d"], "ex_eden_base_mtm_e8": segs["ex_eden_b"], "ex_eden_delta_e8": segs["ex_eden_d"],
        "strk_base_mtm_e8": segs["strk_b"], "strk_delta_e8": segs["strk_d"], "ex_strk_base_mtm_e8": segs["ex_strk_b"], "ex_strk_delta_e8": segs["ex_strk_d"],
        "loso_min_sym": loso_sym, "loso_min_delta_e8": loso_delta, "blocked_time_pct": 100.0 * blk_mins / max(1, tot_mins),
        "active_blocked_hours": blk_mins / 60.0, "p_placebo": p_val, "z_placebo": z_val, "n_placebo": n_placebo, "drift_e8": drift_e8,
    }

def _arm_stats(arm: ArmData, universe: frozenset[str] | None = None) -> dict[str, int]:
    trades = [t for t in arm.trades if universe is None or t.symbol in universe]
    opens = [o for o in arm.open_positions if universe is None or o.symbol in universe]
    out = {k: 0 for k in ("mtm_e8", "small_e8", "large_e8", "eden_e8", "ex_eden_e8", "strk_e8", "ex_strk_e8", "liqs", "wins")}
    liqs_list: list[TradeRec] = []
    for rec in (*trades, *opens):
        v = rec.net_pnl_e8 if isinstance(rec, TradeRec) else rec.upnl_e8
        out["mtm_e8"] += v
        if rec.tier_group in ("Small", "Large"):
            out["small_e8" if rec.tier_group == "Small" else "large_e8"] += v
        out["eden_e8" if rec.symbol == "EDENUSDT" else "ex_eden_e8"] += v
        out["strk_e8" if rec.symbol == "STRKUSDT" else "ex_strk_e8"] += v
    for t in trades:
        if t.is_liq:
            out["liqs"] += 1; liqs_list.append(t)
        out["wins"] += int(t.is_win)
    out["neff"] = count_n_eff(liqs_list)
    return out

def _decomp(c: int, l: int, o: int, e8_keys: bool) -> dict[str, int]:
    s = "_e8" if e8_keys else ""
    return {f"ctrl{s}": c, f"live{s}": l, f"offline{s}": o, f"delta_total_live{s}": l - c, f"delta_static_veto{s}": o - c, f"delta_dynamic_slots{s}": l - o}

def run_block1_v5_calibration(v5: VaultData, fsm_v5: dict[str, SymbolFsmTimeline]) -> dict:
    ctrl_arm, live_arm = v5.arms["EXP_00_CTRL"], v5.arms["EXP_05_DIR_DRIFT"]
    t_by_sym: dict[str, list] = defaultdict(list)
    for rec in (*live_arm.trades, *live_arm.open_positions):
        t_by_sym[rec.symbol].append(rec)
    by_sym: dict[str, dict[str, int | float]] = {}
    blocked_total = 0
    for sym in sorted(set(fsm_v5) | set(t_by_sym)):
        tl = fsm_v5.get(sym)
        blk_cnt = sum(1 for r in t_by_sym[sym] if is_entry_blocked(tl, r.entry_ts_ns, r.side)[0])
        blocked_total += blk_cnt
        s_m, l_m, e_m, t_m = (tl.short_blocked_mins, tl.long_blocked_mins, tl.either_blocked_mins, tl.total_mins) if tl else (0, 0, 0, 0)
        by_sym[sym] = {"live_trades": len(t_by_sym[sym]), "blocked_count": blk_cnt, "short_blocked_mins": s_m, "long_blocked_mins": l_m, "either_blocked_mins": e_m, "blocked_pct": 100.0 * e_m / max(1, t_m)}
    total_live = len(live_arm.trades) + len(live_arm.open_positions)
    parity_audit = {"total_live_trades": total_live, "closed_live_trades": len(live_arm.trades), "open_live_positions": len(live_arm.open_positions), "blocked_by_fsm_count": blocked_total, "parity_violation_pct": 100.0 * blocked_total / max(1, total_live), "by_symbol": by_sym}

    c_st, l_st, off = _arm_stats(ctrl_arm), _arm_stats(live_arm), eval_static_exp05(ctrl_arm, fsm_v5, n_placebo=0)
    o_st = {"mtm_e8": off["cf_mtm_e8"], "small_e8": off["small_base_mtm_e8"] + off["small_delta_e8"], "large_e8": off["large_base_mtm_e8"] + off["large_delta_e8"], "eden_e8": off["eden_base_mtm_e8"] + off["eden_delta_e8"], "ex_eden_e8": off["ex_eden_base_mtm_e8"] + off["ex_eden_delta_e8"], "strk_e8": off["strk_base_mtm_e8"] + off["strk_delta_e8"], "ex_strk_e8": off["ex_strk_base_mtm_e8"] + off["ex_strk_delta_e8"], "liqs": off["liqs_cf"], "neff": off["neff_cf"], "wins": off["wins_base"] - off["wins_vetoed"]}
    tot_d = _decomp(c_st["mtm_e8"], l_st["mtm_e8"], o_st["mtm_e8"], True)
    segs_d = {k: _decomp(c_st[f"{k}_e8"], l_st[f"{k}_e8"], o_st[f"{k}_e8"], True) for k in ("small", "large", "eden", "ex_eden", "strk", "ex_strk")}
    wins_d = _decomp(c_st["wins"], l_st["wins"], o_st["wins"], False)
    wins_d["tp_sac_live_pct"], wins_d["tp_sac_static_pct"] = 100.0 * (c_st["wins"] - l_st["wins"]) / max(1, c_st["wins"]), off["tp_sac_static_pct"]
    ctrl_tot = sum(ctrl_arm.mtm_e8.values()) if isinstance(ctrl_arm.mtm_e8, dict) else int(ctrl_arm.mtm_e8)
    live_tot = sum(live_arm.mtm_e8.values()) if isinstance(live_arm.mtm_e8, dict) else int(live_arm.mtm_e8)
    drift = max(off["drift_e8"], abs(c_st["mtm_e8"] - ctrl_tot), abs(l_st["mtm_e8"] - live_tot), *(abs((segs_d[a][k] + segs_d[b][k]) - tot_d[k]) for a, b in (("small", "large"), ("eden", "ex_eden"), ("strk", "ex_strk")) for k in tot_d))
    decomp = {"decomposition_drift_e8": drift, "ctrl_mtm_e8": c_st["mtm_e8"], "live_mtm_e8": l_st["mtm_e8"], "offline_mtm_e8": o_st["mtm_e8"], "delta_total_live_e8": tot_d["delta_total_live_e8"], "delta_static_veto_e8": tot_d["delta_static_veto_e8"], "delta_dynamic_slots_e8": tot_d["delta_dynamic_slots_e8"], **segs_d, "liqs": _decomp(c_st["liqs"], l_st["liqs"], o_st["liqs"], False), "neff": _decomp(c_st["neff"], l_st["neff"], o_st["neff"], False), "wins": wins_d}
    return {"parity_audit": parity_audit, "decomposition": decomp}

def _v5_subset_cmp(v5: VaultData, fsm_v5: dict[str, SymbolFsmTimeline], universe: frozenset[str]) -> dict:
    ctrl_arm, live_arm = v5.arms["EXP_00_CTRL"], v5.arms["EXP_05_DIR_DRIFT"]
    c_st, l_st, off = _arm_stats(ctrl_arm, universe), _arm_stats(live_arm, universe), eval_static_exp05(ctrl_arm, fsm_v5, universe=universe, n_placebo=0)
    d_live, missing = l_st["mtm_e8"] - c_st["mtm_e8"], sorted(universe - set(fsm_v5))
    return {
        "overlap_symbols": sorted(universe & set(fsm_v5)), "missing_symbols": missing, "partial_overlap": bool(missing),
        "ctrl_mtm_e8": c_st["mtm_e8"], "live_mtm_e8": l_st["mtm_e8"], "offline_mtm_e8": off["cf_mtm_e8"],
        "delta_total_live_e8": d_live, "delta_static_veto_e8": off["delta_mtm_neu_e8"], "delta_dynamic_slots_e8": d_live - off["delta_mtm_neu_e8"],
        "ctrl_liqs": c_st["liqs"], "live_liqs": l_st["liqs"], "offline_liqs": off["liqs_cf"],
        "ctrl_neff": c_st["neff"], "live_neff": l_st["neff"], "offline_neff": off["neff_cf"],
        "ctrl_wins": c_st["wins"], "live_wins": l_st["wins"], "tp_sac_live_pct": 100.0 * (c_st["wins"] - l_st["wins"]) / max(1, c_st["wins"]),
        "tp_sac_static_pct": off["tp_sac_static_pct"], "blocked_time_pct": off["blocked_time_pct"],
    }

def _m3_open_audit(m3_arm: ArmData, fsm_421: dict[str, SymbolFsmTimeline]) -> dict:
    recs = [{"symbol": o.symbol, "tier": o.tier, "tier_group": o.tier_group, "side": o.side, "entry_p": o.entry_p, "entry_ts_ns": o.entry_ts_ns, "upnl_e8": o.upnl_e8, "margin_e8": o.margin_e8, "notional_e8": o.notional_e8, "would_veto": blk, "ret_6h_bps": ret_bps} for o in m3_arm.open_positions for blk, ret_bps in (is_entry_blocked(fsm_421.get(o.symbol), o.entry_ts_ns, o.side),)]
    recs.sort(key=lambda r: (r["upnl_e8"], r["symbol"], r["entry_ts_ns"]))
    highlights = [r for i, r in enumerate(recs) if r["symbol"] in HIGHLIGHT_M3_SYMS or i < 10]
    by_sym_hours: dict[str, dict[str, int | float]] = {}
    tot_blk_mins = tot_mins = 0
    for s in sorted(STANDARD_12):
        tl = fsm_421.get(s)
        s_m, l_m, e_m, t_m = (tl.short_blocked_mins, tl.long_blocked_mins, tl.either_blocked_mins, tl.total_mins) if tl else (0, 0, 0, 0)
        tot_blk_mins += e_m; tot_mins += t_m
        by_sym_hours[s] = {"short_blocked_hours": s_m / 60.0, "long_blocked_hours": l_m / 60.0, "either_blocked_hours": e_m / 60.0, "blocked_pct": 100.0 * e_m / max(1, t_m), "short_blocked_mins": s_m, "long_blocked_mins": l_m, "either_blocked_mins": e_m, "total_mins": t_m}
    return {"total_open_count": len(recs), "vetoed_open_count": sum(1 for r in recs if r["would_veto"]), "standard12_active_hours_total": tot_blk_mins / 60.0, "standard12_blocked_time_pct": 100.0 * tot_blk_mins / max(1, tot_mins), "highlight_positions": highlights, "by_symbol_hours": by_sym_hours}

def _arm_u(arm: ArmData, univ: frozenset[str]) -> frozenset[str] | None:
    return univ if ({t.symbol for t in arm.trades} | {o.symbol for o in arm.open_positions}) <= univ else None

def run_block2_m1_m3_m4(
    v421: VaultData, fsm_421: dict[str, SymbolFsmTimeline],
    v41: VaultData, fsm_41: dict[str, SymbolFsmTimeline],
    v5: VaultData, fsm_v5: dict[str, SymbolFsmTimeline],
) -> dict:
    specs = (("EXP05_ON_M1_F3", "M1_FortressV3", "M1_Ref", "M1_CycleV1", "HIVOL_12", HIVOL_12), ("EXP05_ON_M3_V1", "M3_CycleV1", "M3_Ref", "M3_Ref", "STANDARD_12", STANDARD_12), ("EXP05_ON_M4_F3", "M4_FortressV3", "M4_Ref", "M4_CycleV1", "UNIVERSE_18", UNIVERSE_18))
    add_keys = ("base_rnet_e8", "base_upnl_e8", "base_mtm_e8", "delta_rnet_e8", "delta_upnl_e8", "delta_mtm_neu_e8", "cf_mtm_e8", "manski_opt_delta_e8", "trades_base", "trades_vetoed", "open_base", "open_vetoed", "liqs_base", "liqs_cf", "wins_base", "wins_vetoed")
    max_drift, candidates = 0, {}
    for cid, p_name, r_name, v41_name, u_name, univ in specs:
        p_arm, r_arm, v41_arm = v421.arms[p_name], v421.arms[r_name], v41.arms[v41_name]
        u_p, u_r, u_41 = _arm_u(p_arm, univ), _arm_u(r_arm, univ), _arm_u(v41_arm, univ)
        pre = eval_static_exp05(p_arm, fsm_421, u_p, (None, PRE_V5_CUTOFF_PULSE), 42, 500)
        ov = eval_static_exp05(p_arm, fsm_421, u_p, (PRE_V5_CUTOFF_PULSE + 1, None), 42, 500)
        tot = eval_static_exp05(p_arm, fsm_421, u_p, None, 42, 500)
        h1 = eval_static_exp05(p_arm, fsm_421, u_p, (None, H1_CUTOFF_PULSE), 42, 0)
        h2 = eval_static_exp05(p_arm, fsm_421, u_p, (H1_CUTOFF_PULSE + 1, None), 42, 0)
        ref = eval_static_exp05(r_arm, fsm_421, u_r, None, 42, 500)
        v41_tot = eval_static_exp05(v41_arm, fsm_41, u_41, None, 42, 500)
        max_drift = max(max_drift, pre["drift_e8"], ov["drift_e8"], tot["drift_e8"], h1["drift_e8"], h2["drift_e8"], ref["drift_e8"], v41_tot["drift_e8"], *(abs((pre[k] + ov[k]) - tot[k]) for k in add_keys), *(abs((h1[k] + h2[k]) - tot[k]) for k in add_keys))
        candidates[cid] = {
            "primary_arm": p_name, "ref_arm": r_name, "v41_arm": v41_name, "universe_name": u_name,
            "v421_pre_v5": pre, "v421_overlap_v5": ov, "v421_total": tot, "v421_h1": h1, "v421_h2": h2,
            "h1_h2_regime": {"h1_cutoff_pulse": H1_CUTOFF_PULSE, "h1_delta_mtm_neu_e8": h1["delta_mtm_neu_e8"], "h2_delta_mtm_neu_e8": h2["delta_mtm_neu_e8"], "h1_base_mtm_e8": h1["base_mtm_e8"], "h2_base_mtm_e8": h2["base_mtm_e8"], "h1_blocked_time_pct": h1["blocked_time_pct"], "h2_blocked_time_pct": h2["blocked_time_pct"], "both_halves_positive": h1["delta_mtm_neu_e8"] > 0 and h2["delta_mtm_neu_e8"] > 0},
            "v421_ref_total": ref, "v41_total": v41_tot, "v5_live_subset": _v5_subset_cmp(v5, fsm_v5, univ),
        }
    return {"max_abs_drift_e8": max_drift, "candidates": candidates, "m3_dangerous_open_audit": _m3_open_audit(v421.arms["M3_CycleV1"], fsm_421)}
