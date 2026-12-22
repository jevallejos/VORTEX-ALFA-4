"""Block 3 helpers: exact i128 E8 cycle math, causal 1m OHLC stepper, Placebo 500x, aggregator."""
from __future__ import annotations
from bisect import bisect_left
from dataclasses import dataclass
import math, random, statistics
from typing import Any
from . import (
    LARGE_TIERS, MAKER_BPS_X10, NS_PER_HOUR, NS_PER_MIN, NS_PER_SEC, SCALE_E8,
    SMALL_TIERS, THIN_5_SYMS, TIER_W0_E8, TIERS_4, check_e8_drift, div_trunc,
)
from .loader_168h import AuditSnapshot168h, BarSeries, TradeRec

TARGET_ARMS = ("M3_CycleV1", "M4_CycleV2", "M4_FortressV3", "M1_CycleV2", "M1_FortressV3")
M4_M1_ARMS = ("M4_CycleV2", "M4_FortressV3", "M1_CycleV2", "M1_FortressV3")
_KEEP_30M_NS, _H24_NS, _H48_NS, _H4_NS = 30 * NS_PER_MIN, 24 * NS_PER_HOUR, 48 * NS_PER_HOUR, 4 * NS_PER_HOUR
_LIQ_BPS, _P2_BPS, _DEF_TP_BX100 = 1945, 100, 1600

@dataclass(slots=True, frozen=True)
class SimConfig:
    name: str; k_budget: int; diag_tag: str; valve_40_48h: bool = False; destrabador_mode: str = "OFF"
    destrabador_on_m3: bool = False; p1_age_h: int = 8; p1_mae_bps: float = 120.0
    p2_maker100: bool = False; p3_whale: bool = False; taker_bps_x10: int = 55

@dataclass(slots=True, frozen=True)
class PosSpec:
    trade: TradeRec; bar: BarSeries; is_long: bool; entry_bar: int; close_bar: int; tp_px_e8: int; liq_px_e8: int; p2_px_e8: int

@dataclass(slots=True)
class PosState:
    spec: PosSpec; max_mae_bps: float = 0.0; cur_adv_bps: float = 0.0; be_armed: bool = False
    be_arm_bar: int = 10**9; be_px_e8: int = 0; p2_armed: bool = False; p2_arm_bar: int = 10**9; sim_forward: bool = False; closed: bool = False

@dataclass(slots=True)
class SimContext:
    snap: AuditSnapshot168h; pts: list[int]; n_bars: int; eof_ts_ns: int; init_cycle_ts_ns: int
    specs_by_pt: dict[tuple[str, str], list[PosSpec]]; flushes_by_pt_bar: dict[tuple[str, str], dict[int, dict[str, Any]]]; all_syms: tuple[str, ...]

def close_net_e8(side: str, qty_e8: int, entry_px_e8: int, exit_px_e8: int, fee_in_e8: int, pro_fund_e8: int, exit_bps_x10: int) -> int:
    """Exact i128 E8 close PnL matching Rust: net = gross - fee_in - fee_out - pro_fund."""
    diff = (int(exit_px_e8) - int(entry_px_e8)) if side == "Long" else (int(entry_px_e8) - int(exit_px_e8))
    gross_e8 = div_trunc(diff * int(qty_e8), SCALE_E8)
    fee_out_e8 = div_trunc(div_trunc(abs(int(exit_px_e8)) * abs(int(qty_e8)), SCALE_E8) * int(exit_bps_x10), 100_000)
    return gross_e8 - int(fee_in_e8) - fee_out_e8 - int(pro_fund_e8)

def theta_bps_v2(elapsed_s: int | float, cap_bps: int = 3500) -> int:
    """CycleFlush V2 threshold: Locked24h (<86400s -> 0), then 1000 + 100*floor((t-24h)/1h) capped."""
    es = int(elapsed_s)
    return 0 if es < 86_400 else min(int(cap_bps), 1000 + 100 * ((es - 86_400) // 3600))

def settle_flush_e8(g_c_e8: int, l_red_e8: int, liq_debt_e8: int, theta_bps: int, partial_mode: bool = False) -> dict[str, Any]:
    """Exact integer NET_50_50 + Liq-Debt Carve-Out flush settlement with drift == 0."""
    g_c, l_red, debt = int(g_c_e8), max(0, int(l_red_e8)), max(0, int(liq_debt_e8))
    eligible = (int(theta_bps) > 0) and (g_c > 0) and (10_000 * l_red <= int(theta_bps) * g_c)
    if eligible:
        net = g_c - l_red; debt_paid = min(net, debt); rem = net - debt_paid; vlock_delta = rem // 2
        reinvest = rem - vlock_delta; drift = g_c - (l_red + debt_paid + vlock_delta + reinvest)
    else: net = debt_paid = rem = vlock_delta = reinvest = drift = 0
    return {"eligible": eligible, "partial_mode": bool(partial_mode), "g_c_e8": g_c, "l_red_e8": l_red, "net_e8": net,
            "debt_paid_e8": debt_paid, "rem_e8": rem, "vlock_delta_e8": vlock_delta, "reinvest_e8": reinvest, "liq_debt_after_e8": debt - debt_paid, "drift_e8": drift}

def _prorate_fund(t: TradeRec, ts_ns: int) -> int:
    if t.close_ts_ns <= t.entry_ts_ns or ts_ns >= t.close_ts_ns: return t.funding_e8
    return div_trunc(t.funding_e8 * max(0, int(ts_ns) - t.entry_ts_ns), t.close_ts_ns - t.entry_ts_ns)

def _be_px_e8(t: TradeRec, ts_ns: int) -> int:
    req_gross = div_trunc(t.notional_e8 * 4, 10_000) + max(0, _prorate_fund(t, ts_ns))
    dpx = (req_gross * SCALE_E8 + abs(t.qty_e8) - 1) // max(1, abs(t.qty_e8))
    return t.entry_px_e8 + dpx if t.side == "Long" else max(1, t.entry_px_e8 - dpx)

def _adv_bps(is_long: bool, ep_e8: int, px_e8: int) -> float:
    return max(0.0, ((ep_e8 - px_e8) if is_long else (px_e8 - ep_e8)) / float(max(1, ep_e8)) * 10_000.0)

def build_sim_context(snap: AuditSnapshot168h) -> SimContext:
    """Pre-index causal 1m bars, historical flushes, and deterministic TP/Liq/P2 levels."""
    pts, n_bars = snap.pulses_ts_ns, len(snap.pulses_ts_ns)
    tp_ats: dict[tuple[str, str, str], list[int]] = {}; tp_as: dict[tuple[str, str], list[int]] = {}
    for t in snap.trades:
        if t.arm in TARGET_ARMS and t.is_tp and t.entry_px_e8 > 0:
            bx = max(800, min(4000, int(round(((t.exit_px_e8 - t.entry_px_e8) if t.side == "Long" else (t.entry_px_e8 - t.exit_px_e8)) / float(t.entry_px_e8) * 1_000_000.0))))
            tp_ats.setdefault((t.arm, t.tier, t.symbol), []).append(bx); tp_as.setdefault((t.arm, t.symbol), []).append(bx)
    med_tp, med_as = {k: int(statistics.median(v)) for k, v in tp_ats.items()}, {k: int(statistics.median(v)) for k, v in tp_as.items()}
    specs_by_pt: dict[tuple[str, str], list[PosSpec]] = {(a, tr): [] for a in TARGET_ARMS for tr in TIERS_4}
    syms_set: set[str] = set()
    for t in sorted(snap.trades, key=lambda x: (x.entry_ts_ns, x.close_ts_ns, x.trade_id)):
        if t.arm not in TARGET_ARMS: continue
        syms_set.add(t.symbol); is_l = (t.side == "Long")
        tp_bx = med_tp.get((t.arm, t.tier, t.symbol), med_as.get((t.arm, t.symbol), _DEF_TP_BX100))
        tp_px = t.exit_px_e8 if t.is_tp else div_trunc(t.entry_px_e8 * (1_000_000 + tp_bx if is_l else 1_000_000 - tp_bx), 1_000_000)
        liq_px = t.exit_px_e8 if t.is_liq else div_trunc(t.entry_px_e8 * (10_000 - _LIQ_BPS if is_l else 10_000 + _LIQ_BPS), 10_000)
        specs_by_pt[(t.arm, t.tier)].append(PosSpec(t, snap.bars_1m[t.symbol], is_l, min(n_bars, bisect_left(pts, t.entry_ts_ns)), min(n_bars, bisect_left(pts, t.close_ts_ns)), tp_px, liq_px, div_trunc(t.entry_px_e8 * (10_000 - _P2_BPS if is_l else 10_000 + _P2_BPS), 10_000)))
    fl_pt_bar: dict[tuple[str, str], dict[int, dict[str, Any]]] = {(a, tr): {} for a in TARGET_ARMS for tr in TIERS_4}
    for f in snap.flushes:
        if f["arm"] in TARGET_ARMS: fl_pt_bar[(f["arm"], f["tier"])][min(n_bars - 1, bisect_left(pts, int(f["ts_ns"])))] = f
    return SimContext(snap, pts, n_bars, snap.eof_ts_ns, (pts[0] - 60 * NS_PER_SEC) if pts else 0, specs_by_pt, fl_pt_bar, tuple(sorted(syms_set)))

def _close_pos(st: PosState, net_e8: int, reason: str, ts_ns: int, is_liq: bool, is_eos: bool, amp_tp: bool,
               acc: dict[str, int], outcomes: dict[str, dict[str, Any]], mod_gc: bool = True, trig_net: int | None = None) -> None:
    st.closed = True; t = st.spec.trade; net_ex_in = net_e8 + t.fee_in_e8
    acc["wallet"] += net_ex_in; acc["realized"] += net_ex_in
    if mod_gc:
        tn_ex_in = (net_e8 if trig_net is None else trig_net) + t.fee_in_e8
        acc["g_c"] += (t.fee_in_e8 if is_liq else net_ex_in); acc["g_c_trig"] += (t.fee_in_e8 if is_liq else tn_ex_in)
    if is_liq: acc["liq_debt"] += max(0, -(net_e8 if trig_net is None else trig_net)); acc["liqs"] += 1
    if not is_eos: acc["rnet_ex_eos"] += net_e8
    outcomes[t.uid] = {"net_e8": net_e8, "reason": reason, "close_ts_ns": ts_ns, "is_liq": is_liq, "is_eos": is_eos, "amp_tp": amp_tp}

def _apply_cf_flush(reds: list[tuple[PosState, int, int]], l_trig: int, theta_bps: int, bts: int, partial: bool,
                    acc: dict[str, int], outcomes: dict[str, dict[str, Any]], reason: str) -> bool:
    res = settle_flush_e8(acc["g_c_trig"], l_trig, acc["liq_debt"], theta_bps, partial_mode=partial)
    if not res["eligible"]: return False
    for st, cnet, _ in reds: _close_pos(st, cnet, reason, bts, False, False, False, acc, outcomes, mod_gc=False)
    vtx = res["vlock_delta_e8"]
    acc["wallet"] -= vtx; acc["vlock"] += vtx; acc["liq_debt"] = res["liq_debt_after_e8"]
    acc["g_c"] = acc["g_c_trig"] = 0; acc["w_op_trig"] += (res["g_c_e8"] - l_trig - vtx)
    acc["c_start"] = bts; acc["flushes"] += 1; acc["max_drift"] = max(acc["max_drift"], abs(res["drift_e8"])); return True

def _try_p2_exit(st: PosState, idx: int, bts: int, hi: int, lo: int, acc: dict[str, int], outcomes: dict[str, dict[str, Any]], stats: dict[str, Any], p2_f: list[str]) -> bool:
    sp = st.spec; t = sp.trade
    if not (st.p2_armed and st.p2_arm_bar < idx and ((hi >= sp.p2_px_e8) if sp.is_long else (lo <= sp.p2_px_e8))): return False
    n_e8 = close_net_e8(t.side, t.qty_e8, t.entry_px_e8, sp.p2_px_e8, t.fee_in_e8, _prorate_fund(t, bts), MAKER_BPS_X10)
    if 100 * acc["g_c_trig"] < 286 * max(0, -n_e8): return False
    _close_pos(st, n_e8, "CF_P2_M100", bts, False, False, False, acc, outcomes)
    stats["p2_filled"] += 1; p2_f.append(t.exit_reason); return True

def _step_destr(active: list[PosState], idx: int, bts: int, cfg: SimConfig, acc: dict[str, int], outcomes: dict[str, dict[str, Any]], stats: dict[str, Any], cd_until: dict[tuple[str, str], int]) -> int | None:
    n_open, n_long = len(active), sum(1 for s in active if s.spec.is_long)
    if n_open < 8 and max(n_long, n_open - n_long) < 4: return None
    cands = []
    for st in active:
        t = st.spec.trade
        if (bts - t.entry_ts_ns) >= _H48_NS and st.cur_adv_bps >= st.max_mae_bps - 150.0:
            tn = close_net_e8(t.side, t.qty_e8, t.entry_px_e8, st.spec.bar.close_e8[idx], t.fee_in_e8, _prorate_fund(t, bts), 55); lt = max(0, -tn)
            if tn < 0 and 125 * acc["w_op_trig"] <= 10_000 * lt <= 250 * acc["w_op_trig"] and 100 * acc["g_c_trig"] >= 286 * lt and (cfg.destrabador_mode == "CARVEOUT" or acc["liq_debt"] == 0):
                cands.append((-lt, t.entry_ts_ns, t.trade_id, st, tn))
    if not cands: return None
    _, _, _, best, tn = min(cands, key=lambda x: (x[0], x[1], x[2])); bt = best.spec.trade; l_trig = max(0, -tn)
    cn = tn if cfg.taker_bps_x10 == 55 else close_net_e8(bt.side, bt.qty_e8, bt.entry_px_e8, best.spec.bar.close_e8[idx], bt.fee_in_e8, _prorate_fund(bt, bts), cfg.taker_bps_x10)
    _close_pos(best, cn, f"DESTR_{cfg.destrabador_mode}", bts, False, False, False, acc, outcomes, mod_gc=False)
    if cfg.destrabador_mode == "CARVEOUT":
        g_pair = min(acc["g_c_trig"], div_trunc(286 * l_trig, 100)); sr = settle_flush_e8(g_pair, l_trig, acc["liq_debt"], 3500, partial_mode=True)
        acc["g_c"] -= g_pair; acc["g_c_trig"] -= g_pair; acc["liq_debt"] = sr["liq_debt_after_e8"]; acc["wallet"] -= sr["vlock_delta_e8"]; acc["vlock"] += sr["vlock_delta_e8"]
    else: acc["g_c"] -= max(0, -cn); acc["g_c_trig"] -= l_trig
    cd_until[(bt.symbol, bt.side)] = bts + _H4_NS; stats["destr_cuts"] += 1; return bts

def _step_flush(active: list[PosState], idx: int, bts: int, hf: dict[str, Any] | None, use_valve: bool, use_p3: bool, cycle_mod: bool,
                cfg: SimConfig, acc: dict[str, int], outcomes: dict[str, dict[str, Any]], stats: dict[str, Any], spared_uids: list[str]) -> bool:
    el_s = (bts - acc["c_start"]) // NS_PER_SEC; cap = 4000 if (use_valve and (bts - acc["c_start"]) >= _H48_NS) else 3500
    th = theta_bps_v2(el_s, cap)
    if hf is not None and (not cycle_mod) and (not use_p3) and acc["flushes"] == (int(hf["cycle_num"]) - 1) and th >= int(round(float(hf["theta_pct"]) * 100)):
        ts_ns, vtx = int(hf["ts_ns"]), int(hf["vault_transfer_e8"])
        for st in active:
            if st.spec.trade.is_cycle_flush and abs(st.spec.trade.close_ts_ns - ts_ns) <= 5 * NS_PER_SEC:
                _close_pos(st, st.spec.trade.net_e8, st.spec.trade.exit_reason, ts_ns, False, False, False, acc, outcomes, mod_gc=False)
        acc["wallet"] -= vtx; acc["vlock"] += vtx; acc["liq_debt"] = int(hf["liq_debt_e8"]); acc["g_c"] = acc["g_c_trig"] = 0
        acc["w_op_trig"] = int(hf["op_wallet_after_e8"]); acc["c_start"] = ts_ns; acc["flushes"] += 1; return False
    if not ((cycle_mod or cap > 3500 or use_p3) and el_s >= 86_400 and acc["g_c_trig"] >= max(1, acc["w_op_trig"] // 100)): return cycle_mod
    aged_reds = [(st, tn if cfg.taker_bps_x10 == 55 else close_net_e8(t.side, t.qty_e8, t.entry_px_e8, clp, t.fee_in_e8, pf, cfg.taker_bps_x10), -tn)
                 for st in active for t in (st.spec.trade,) if (bts - t.entry_ts_ns) >= _KEEP_30M_NS
                 for pf, clp in ((_prorate_fund(t, bts), st.spec.bar.close_e8[idx]),)
                 for tn in (close_net_e8(t.side, t.qty_e8, t.entry_px_e8, clp, t.fee_in_e8, pf, 55),) if tn < 0]
    l_all = sum(x[2] for x in aged_reds)
    if aged_reds and 10_000 * l_all <= th * acc["g_c_trig"] and _apply_cf_flush(aged_reds, l_all, th, bts, False, acc, outcomes, "CF_FlushV2"): return False
    if use_p3 and (bts - acc["c_start"]) >= _H48_NS and 10_000 * l_all > 3500 * acc["g_c_trig"] and (len(active) >= 8 or max(sum(1 for s in active if s.spec.is_long), len(active) - sum(1 for s in active if s.spec.is_long)) >= 4):
        deep = sorted([(s, cn, lt) for s, cn, lt in aged_reds if s.max_mae_bps >= 500.0 and s.cur_adv_bps >= s.max_mae_bps - 150.0], key=lambda x: (-x[2], x[0].spec.trade.entry_ts_ns, x[0].spec.trade.trade_id))
        s_deep, l_trig = [], 0
        for s, cn, lt in deep:
            if 10_000 * (l_trig + lt) <= 3500 * acc["g_c_trig"]: s_deep.append((s, cn, lt)); l_trig += lt
        if s_deep and _apply_cf_flush(s_deep, l_trig, 3500, bts, True, acc, outcomes, "CF_P3_Whale"):
            stats["p3_flushes"] += 1; stats["p3_reds"] += len(s_deep); chosen = {id(s) for s, _, _ in s_deep}
            for s in active:
                if id(s) not in chosen: stats["p3_spared"] += 1; spared_uids.append(s.spec.trade.uid)
            return True
    return cycle_mod

def _step_bar_exits(active: list[PosState], idx: int, bts: int, cfg: SimConfig, acc: dict[str, int], outcomes: dict[str, dict[str, Any]], stats: dict[str, Any], p2_f: list[str]) -> bool:
    if not active: return False
    cmod = False
    for st in active:
        sp = st.spec; t, b, is_l = sp.trade, sp.bar, sp.is_long; hi, lo, cl = b.high_e8[idx], b.low_e8[idx], b.close_e8[idx]
        st.max_mae_bps = max(st.max_mae_bps, _adv_bps(is_l, t.entry_px_e8, lo if is_l else hi))
        st.cur_adv_bps = _adv_bps(is_l, t.entry_px_e8, cl)
        if st.be_armed and t.funding_e8 > 0: st.be_px_e8 = _be_px_e8(t, bts)
        if st.sim_forward:
            if (lo <= sp.liq_px_e8) if is_l else (hi >= sp.liq_px_e8):
                tn = close_net_e8(t.side, t.qty_e8, t.entry_px_e8, sp.liq_px_e8, t.fee_in_e8, t.funding_e8, 55)
                cn = tn if cfg.taker_bps_x10 == 55 else close_net_e8(t.side, t.qty_e8, t.entry_px_e8, sp.liq_px_e8, t.fee_in_e8, t.funding_e8, cfg.taker_bps_x10)
                _close_pos(st, cn, "SimLiq", bts, True, False, False, acc, outcomes, trig_net=tn)
            elif st.be_armed and st.be_arm_bar < idx and ((hi >= st.be_px_e8) if is_l else (lo <= st.be_px_e8)):
                _close_pos(st, close_net_e8(t.side, t.qty_e8, t.entry_px_e8, st.be_px_e8, t.fee_in_e8, _prorate_fund(t, bts), MAKER_BPS_X10), "CF_BE", bts, False, False, False, acc, outcomes); stats["p1_rescued"] += 1
            elif _try_p2_exit(st, idx, bts, hi, lo, acc, outcomes, stats, p2_f): cmod = True
            elif (hi >= sp.tp_px_e8) if is_l else (lo <= sp.tp_px_e8):
                _close_pos(st, close_net_e8(t.side, t.qty_e8, t.entry_px_e8, sp.tp_px_e8, t.fee_in_e8, t.funding_e8, MAKER_BPS_X10), "SimTP", bts, False, False, False, acc, outcomes)
        else:
            due = (t.close_ts_ns <= bts) and (not t.is_cycle_flush)
            if due and t.is_liq: _close_pos(st, t.net_e8, t.exit_reason, t.close_ts_ns, True, False, False, acc, outcomes); continue
            if st.be_armed and st.be_arm_bar < idx and (bts < t.entry_ts_ns + 8 * NS_PER_HOUR) and (((hi >= st.be_px_e8) if is_l else (lo <= st.be_px_e8)) or (due and t.is_tp and ((t.exit_px_e8 >= st.be_px_e8) if is_l else (t.exit_px_e8 <= st.be_px_e8)))):
                n_e8 = close_net_e8(t.side, t.qty_e8, t.entry_px_e8, st.be_px_e8, t.fee_in_e8, _prorate_fund(t, min(bts, t.close_ts_ns)), MAKER_BPS_X10)
                _close_pos(st, n_e8, "CF_BE", min(bts, t.close_ts_ns), False, False, t.is_tp, acc, outcomes); cmod = True
                if t.is_tp: stats["p1_amp_tp"] += 1; stats["p1_bps_ceded"] += max(0.0, (t.net_e8 - n_e8) / float(max(1, t.notional_e8)) * 10_000.0)
                else: stats["p1_rescued"] += 1
            elif _try_p2_exit(st, idx, bts, hi, lo, acc, outcomes, stats, p2_f): cmod = True
            elif due: _close_pos(st, t.net_e8, t.exit_reason, t.close_ts_ns, False, False, False, acc, outcomes)
    return cmod

def simulate_arm_tier(ctx: SimContext, arm: str, tier: str, cfg: SimConfig) -> dict[str, Any]:
    """Run strictly causal 1m OHLC simulation for one (arm, tier) with zero lookahead."""
    w0, specs, fl_map, n_bars, is_m3 = TIER_W0_E8[tier], ctx.specs_by_pt[(arm, tier)], ctx.flushes_by_pt_bar[(arm, tier)], ctx.n_bars, (arm == "M3_CycleV1")
    use_valve, use_p3, use_p1 = cfg.valve_40_48h and (not is_m3), cfg.p3_whale and (not is_m3), (cfg.p1_age_h < 8) or (cfg.p1_mae_bps < 120.0)
    use_destr = cfg.destrabador_mode != "OFF" and (cfg.destrabador_on_m3 or not is_m3)
    by_eb: dict[int, list[PosSpec]] = {}
    for sp in specs: by_eb.setdefault(sp.entry_bar, []).append(sp)
    acc = {"wallet": w0, "vlock": 0, "realized": 0, "rnet_ex_eos": 0, "g_c": 0, "g_c_trig": 0, "liq_debt": 0, "w_op_trig": w0, "c_start": ctx.init_cycle_ts_ns, "liqs": 0, "flushes": 0, "max_drift": 0}
    stats = {"p1_rescued": 0, "p1_amp_tp": 0, "p1_bps_ceded": 0.0, "p2_armed": 0, "p2_filled": 0, "p3_flushes": 0, "p3_reds": 0, "p3_spared": 0, "destr_cuts": 0, "vetoes_cd4h": 0}
    p2_f: list[str] = []; p2_a: list[str] = []; spared_uids: list[str] = []; outcomes: dict[str, dict[str, Any]] = {}
    active: list[PosState] = []; cd_until: dict[tuple[str, str], int] = {}; last_destr_ts = -10**19; cmod = False
    for idx in range(n_bars):
        bts = ctx.pts[idx]
        for sp in by_eb.get(idx, ()):
            t = sp.trade
            if use_destr and t.entry_ts_ns <= cd_until.get((t.symbol, t.side), -10**19):
                stats["vetoes_cd4h"] += 1; cmod = True; outcomes[t.uid] = {"net_e8": 0, "reason": "VETO_CD4H", "close_ts_ns": t.entry_ts_ns, "is_liq": False, "is_eos": False, "amp_tp": False}; continue
            acc["wallet"] -= t.fee_in_e8; acc["realized"] -= t.fee_in_e8; acc["g_c"] -= t.fee_in_e8; acc["g_c_trig"] -= t.fee_in_e8
            if sp.close_bar == idx and not t.is_cycle_flush: _close_pos(PosState(sp), t.net_e8, t.exit_reason, t.close_ts_ns, t.is_liq, False, False, acc, outcomes)
            else: active.append(PosState(sp))
        if not active: continue
        if _step_bar_exits(active, idx, bts, cfg, acc, outcomes, stats, p2_f): cmod = True
        active = [s for s in active if not s.closed]
        for st in active:
            t = st.spec.trade; age_ns = bts - t.entry_ts_ns
            if use_p1 and (not st.be_armed) and (((age_ns >= cfg.p1_age_h * NS_PER_HOUR) and (st.max_mae_bps >= cfg.p1_mae_bps)) or ((age_ns >= 8 * NS_PER_HOUR) and (st.max_mae_bps >= 120.0))):
                st.be_armed, st.be_arm_bar, st.be_px_e8 = True, idx, _be_px_e8(t, bts)
            if cfg.p2_maker100 and (not st.p2_armed) and (age_ns >= 12 * NS_PER_HOUR) and (st.max_mae_bps >= 800.0):
                p2_net = close_net_e8(t.side, t.qty_e8, t.entry_px_e8, st.spec.p2_px_e8, t.fee_in_e8, _prorate_fund(t, bts), MAKER_BPS_X10)
                if 100 * acc["g_c_trig"] >= 286 * max(0, -p2_net): st.p2_armed, st.p2_arm_bar = True, idx; stats["p2_armed"] += 1; p2_a.append(t.exit_reason)
        if use_destr and (bts - last_destr_ts >= _H24_NS) and (d_ts := _step_destr(active, idx, bts, cfg, acc, outcomes, stats, cd_until)) is not None:
            last_destr_ts = d_ts; cmod = True; active = [s for s in active if not s.closed]
        cmod = _step_flush(active, idx, bts, fl_map.get(idx), use_valve, use_p3, cmod, cfg, acc, outcomes, stats, spared_uids)
        active = [s for s in active if not s.closed]
        for st in active:
            if (not st.sim_forward) and st.spec.trade.is_cycle_flush and st.spec.trade.close_ts_ns <= bts: st.sim_forward = True
        acc["max_drift"] = max(acc["max_drift"], abs(check_e8_drift(w0, acc["wallet"], acc["vlock"], acc["realized"])))
    for sp in by_eb.get(n_bars, ()):
        t = sp.trade
        if use_destr and t.entry_ts_ns <= cd_until.get((t.symbol, t.side), -10**19):
            stats["vetoes_cd4h"] += 1; outcomes[t.uid] = {"net_e8": 0, "reason": "VETO_CD4H", "close_ts_ns": t.entry_ts_ns, "is_liq": False, "is_eos": False, "amp_tp": False}
        else:
            acc["wallet"] -= t.fee_in_e8; acc["realized"] -= t.fee_in_e8; acc["g_c"] -= t.fee_in_e8; acc["g_c_trig"] -= t.fee_in_e8
            _close_pos(PosState(sp), t.net_e8, t.exit_reason, t.close_ts_ns, t.is_liq, t.is_eos, False, acc, outcomes)
    for st in active:
        t = st.spec.trade; n_e8 = close_net_e8(t.side, t.qty_e8, t.entry_px_e8, st.spec.bar.close_e8[-1], t.fee_in_e8, t.funding_e8, cfg.taker_bps_x10) if st.sim_forward else t.net_e8
        _close_pos(st, n_e8, "SimEOS" if st.sim_forward else t.exit_reason, ctx.eof_ts_ns, False, True, False, acc, outcomes)
    return {"arm": arm, "tier": tier, "w0_e8": w0, "equity_mtm_e8": acc["wallet"] + acc["vlock"], "wallet_e8": acc["wallet"], "vault_locked_e8": acc["vlock"],
            "realized_net_e8": acc["realized"], "rnet_ex_eos_e8": acc["rnet_ex_eos"], "liqs": acc["liqs"], "flushes": acc["flushes"],
            "max_abs_drift_e8": max(acc["max_drift"], abs(check_e8_drift(w0, acc["wallet"], acc["vlock"], acc["realized"]))), "stats": stats,
            "p2_filled_orig": p2_f, "p2_armed_orig": p2_a, "spared_uids": spared_uids, "outcomes": outcomes}

def placebo_500x(pool_by_st: dict[tuple[str, str, str, str], list[int]], obs_k_by_st: dict[tuple[str, str, str, str], int], obs_e8: int, seed: int = 42, n_perm: int = 500) -> dict[str, Any]:
    """Deterministic stratified permutation without replacement by (arm, tier, symbol, side)."""
    rng = random.Random(seed)
    active = [(pool_by_st[s], min(k, len(pool_by_st[s]))) for s, k in sorted(obs_k_by_st.items()) if k > 0 and pool_by_st.get(s)]
    if not active: return {"n_perm": n_perm, "seed": seed, "obs_e8": int(obs_e8), "ge_count": n_perm, "mean_sim_e8": 0.0, "std_sim_e8": 0.0, "p_placebo": 1.0, "z_placebo": 0.0}
    sims = [sum(sum(rng.sample(pool, k)) for pool, k in active) for _ in range(n_perm)]
    ge = sum(1 for x in sims if x >= obs_e8); mean = sum(sims) / float(len(sims)); std = math.sqrt(sum((x - mean) ** 2 for x in sims) / float(len(sims) - 1)) if len(sims) > 1 else 0.0
    return {"n_perm": n_perm, "seed": seed, "obs_e8": int(obs_e8), "ge_count": ge, "mean_sim_e8": round(mean, 4), "std_sim_e8": round(std, 4),
            "p_placebo": round((1.0 + ge) / float(n_perm + 1), 6), "z_placebo": round((float(obs_e8) - mean) / std, 4) if std > 0.0 else 0.0}

def _placebo_unmod(ctx: SimContext, sp: PosSpec, base_net: int, cfg: SimConfig) -> int:
    t, eb, cb = sp.trade, min(ctx.n_bars - 1, sp.entry_bar), min(ctx.n_bars - 1, sp.close_bar)
    if cb <= eb: return 0
    mid, b = (eb + cb) // 2, sp.bar
    if (cfg.p1_age_h < 8) or cfg.p2_maker100:
        bpx = _be_px_e8(t, ctx.pts[mid])
        for j in range(mid + 1, cb + 1):
            if (b.low_e8[j] <= sp.liq_px_e8) if sp.is_long else (b.high_e8[j] >= sp.liq_px_e8): return 0
            if (b.high_e8[j] >= bpx) if sp.is_long else (b.low_e8[j] <= bpx): return close_net_e8(t.side, t.qty_e8, t.entry_px_e8, bpx, t.fee_in_e8, _prorate_fund(t, ctx.pts[j]), MAKER_BPS_X10) - base_net
        return 0
    return close_net_e8(t.side, t.qty_e8, t.entry_px_e8, b.close_e8[mid], t.fee_in_e8, _prorate_fund(t, ctx.pts[mid]), 55) - base_net

def _fate_pct(reasons: list[str]) -> dict[str, Any]:
    n = len(reasons)
    if n == 0: return {"n": 0, "liq_pct": 0.0, "be_tp_pct": 0.0, "flush_eos_pct": 0.0}
    liq, btp = sum(1 for r in reasons if r == "IsolatedLiquidation"), sum(1 for r in reasons if r.startswith("TakeProfit") or "Breakeven" in r or r == "CF_BE")
    return {"n": n, "liq_pct": round(100.0 * liq / n, 2), "be_tp_pct": round(100.0 * btp / n, 2), "flush_eos_pct": round(100.0 * (n - liq - btp) / n, 2)}

def aggregate_candidate(cfg: SimConfig, ctx: SimContext, base_res: dict[tuple[str, str], dict[str, Any]],
                        cf_base: dict[tuple[str, str], dict[str, Any]], cf_s25: dict[tuple[str, str], dict[str, Any]], arms: tuple[str, ...] = TARGET_ARMS) -> dict[str, Any]:
    """Aggregate Delta_E_MTM, Delta_RNet, LOSO, Ex-EDEN/THIN_5, Small/Large, Placebo 500x, and verdict."""
    d_sym_b: dict[str, int] = {}; d_sym_s25: dict[str, int] = {}; pool: dict[tuple[str, str, str, str], list[int]] = {}; obs_k: dict[tuple[str, str, str, str], int] = {}
    d_mtm_b = d_mtm_s25 = d_rnet_b = d_rnet_s25 = d_liqs = d_flushes = small_b = large_b = small_s25 = large_s25 = drift = 0
    st_tot: dict[str, Any] = {"p1_rescued": 0, "p1_amp_tp": 0, "p1_bps_ceded": 0.0, "p2_armed": 0, "p2_filled": 0, "p3_flushes": 0, "p3_reds": 0, "p3_spared": 0, "destr_cuts": 0, "vetoes_cd4h": 0}
    p2_f_orig: list[str] = []; p2_a_orig: list[str] = []; spared_fate: list[str] = []; by_arm: dict[str, Any] = {}
    for arm in arms:
        am = ar = al = af = am_s25 = ar_s25 = 0
        for tier in TIERS_4:
            rb, rc, rs = base_res[(arm, tier)], cf_base[(arm, tier)], cf_s25[(arm, tier)]
            drift = max(drift, rb["max_abs_drift_e8"], rc["max_abs_drift_e8"], rs["max_abs_drift_e8"])
            dm_b, dm_s, dr_b, dr_s = rc["equity_mtm_e8"] - rb["equity_mtm_e8"], rs["equity_mtm_e8"] - rb["equity_mtm_e8"], rc["rnet_ex_eos_e8"] - rb["rnet_ex_eos_e8"], rs["rnet_ex_eos_e8"] - rb["rnet_ex_eos_e8"]
            d_mtm_b += dm_b; d_mtm_s25 += dm_s; d_rnet_b += dr_b; d_rnet_s25 += dr_s; d_liqs += rc["liqs"] - rb["liqs"]; d_flushes += rc["flushes"] - rb["flushes"]
            am += dm_b; ar += dr_b; am_s25 += dm_s; ar_s25 += dr_s; al += rc["liqs"] - rb["liqs"]; af += rc["flushes"] - rb["flushes"]
            if tier in SMALL_TIERS: small_b += dm_b; small_s25 += dm_s
            elif tier in LARGE_TIERS: large_b += dm_b; large_s25 += dm_s
            for k in st_tot: st_tot[k] += rc["stats"][k]
            p2_f_orig.extend(rc["p2_filled_orig"]); p2_a_orig.extend(rc["p2_armed_orig"]); spared_fate.extend(rc["outcomes"][suid]["reason"] for suid in rc["spared_uids"])
            bo, co, so = rb["outcomes"], rc["outcomes"], rs["outcomes"]
            for sp in ctx.specs_by_pt[(arm, tier)]:
                t = sp.trade; b_out, c_out, s_out = bo[t.uid], co[t.uid], so[t.uid]
                dt_b, dt_s = c_out["net_e8"] - b_out["net_e8"], s_out["net_e8"] - b_out["net_e8"]
                d_sym_b[t.symbol] = d_sym_b.get(t.symbol, 0) + dt_b; d_sym_s25[t.symbol] = d_sym_s25.get(t.symbol, 0) + dt_s
                st_k = (arm, tier, t.symbol, t.side)
                if dt_b != 0 or c_out["reason"] != b_out["reason"]: obs_k[st_k] = obs_k.get(st_k, 0) + 1; pool.setdefault(st_k, []).append(dt_b)
                else: pool.setdefault(st_k, []).append(_placebo_unmod(ctx, sp, b_out["net_e8"], cfg))
        by_arm[arm] = {"delta_e_mtm_base_e8": am, "delta_e_mtm_stress25_e8": am_s25, "delta_rnet_base_e8": ar, "delta_rnet_stress25_e8": ar_s25, "delta_liqs": al, "delta_flushes": af}
    if "M3_CycleV1" in arms:
        m3s = [(bo[sp.trade.uid], co[sp.trade.uid], so[sp.trade.uid]) for tr in TIERS_4 for bo, co, so in [(base_res[("M3_CycleV1", tr)]["outcomes"], cf_base[("M3_CycleV1", tr)]["outcomes"], cf_s25[("M3_CycleV1", tr)]["outcomes"])] for sp in ctx.specs_by_pt[("M3_CycleV1", tr)] if sp.trade.symbol != "PENDLEUSDT"]
        by_arm["M3_11"] = {"delta_e_mtm_base_e8": sum(c["net_e8"] - b["net_e8"] for b, c, _ in m3s), "delta_e_mtm_stress25_e8": sum(s["net_e8"] - b["net_e8"] for b, _, s in m3s),
                           "delta_rnet_base_e8": sum((0 if c["is_eos"] else c["net_e8"]) - (0 if b["is_eos"] else b["net_e8"]) for b, c, _ in m3s),
                           "delta_rnet_stress25_e8": sum((0 if s["is_eos"] else s["net_e8"]) - (0 if b["is_eos"] else b["net_e8"]) for b, _, s in m3s),
                           "delta_liqs": sum(int(c["is_liq"]) - int(b["is_liq"]) for b, c, _ in m3s), "delta_flushes": sum(int("Flush" in c["reason"]) - int("Flush" in b["reason"]) for b, c, _ in m3s)}
    ex_eden_b, ex_eden_s25 = d_mtm_b - d_sym_b.get("EDENUSDT", 0), d_mtm_s25 - d_sym_s25.get("EDENUSDT", 0)
    ex_thin_b, ex_thin_s25 = d_mtm_b - sum(d_sym_b.get(s, 0) for s in THIN_5_SYMS), d_mtm_s25 - sum(d_sym_s25.get(s, 0) for s in THIN_5_SYMS)
    loso_by_sym = {s: d_mtm_b - d_sym_b.get(s, 0) for s in ctx.all_syms}
    worst_sym = min(sorted(loso_by_sym), key=lambda s: (loso_by_sym[s], s)) if loso_by_sym else ""; loso_min_b = loso_by_sym.get(worst_sym, 0)
    plac = placebo_500x(pool, obs_k, d_mtm_b, seed=42, n_perm=500)
    gates = {"base_mtm_pos": d_mtm_b > 0, "stress25_mtm_pos": d_mtm_s25 > 0, "rnet_pos": d_rnet_b > 0, "ex_eden_pos": ex_eden_b > 0,
             "ex_thin5_pos": ex_thin_b > 0, "loso_min_pos": loso_min_b > 0, "placebo_lt_005": plac["p_placebo"] < 0.05, "zero_drift": drift == 0}
    verdict = "PASS_CANDIDATE_V5_S02" if (cfg.k_budget > 0 and all(gates.values())) else ("BASELINE_K0" if cfg.name == "BASE_V2_35" else ("PASS_DIAG_K0" if (cfg.k_budget == 0 and all(gates.values())) else "FALSADO_SCAR_LOCK"))
    return {"name": cfg.name, "k_budget": cfg.k_budget, "diag_tag": cfg.diag_tag, "verdict": verdict, "gates": gates, "fail_reasons": [k for k, ok in gates.items() if not ok],
            "max_abs_drift_e8": drift, "delta_e_mtm_base_e8": d_mtm_b, "delta_e_mtm_stress25_e8": d_mtm_s25, "delta_rnet_base_e8": d_rnet_b, "delta_rnet_stress25_e8": d_rnet_s25,
            "delta_liqs": d_liqs, "liqs_avoided": -d_liqs, "delta_flushes": d_flushes, "amputated_be_tp": st_tot["p1_amp_tp"], "trades_rescued": st_tot["p1_rescued"],
            "bps_ceded": round(st_tot["p1_bps_ceded"], 2), "ex_eden_base_e8": ex_eden_b, "ex_eden_stress25_e8": ex_eden_s25, "ex_thin5_base_e8": ex_thin_b,
            "ex_thin5_stress25_e8": ex_thin_s25, "loso_min_base_e8": loso_min_b, "worst_sym": worst_sym, "loso_by_sym_e8": loso_by_sym, "small_base_e8": small_b, "large_base_e8": large_b,
            "small_stress25_e8": small_s25, "large_stress25_e8": large_s25, "placebo_500x": plac, "by_arm": by_arm, "rule_stats": st_tot,
            "p2_details": {"n_armed": st_tot["p2_armed"], "n_filled_at_m100": st_tot["p2_filled"], "filled_orig_fate": _fate_pct(p2_f_orig), "armed_orig_fate": _fate_pct(p2_a_orig)},
            "p3_details": {"partial_flushes": st_tot["p3_flushes"], "reds_closed": st_tot["p3_reds"], "warm_spared": st_tot["p3_spared"], "spared_outcomes": {k: sum(1 for r in spared_fate if r == k) for k in sorted(set(spared_fate))}}}
