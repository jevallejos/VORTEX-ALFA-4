"""Track B (V4.3) Agents M3/M4/M5 intra-trade kinematics and microstructure rules."""

from bisect import bisect_left
import heapq
from typing import Any

try:
    from lab_v43_iso_deep import BPS_DENOM, COHORT_F3, E8, FRICTIONS, LARGE_TIERS, NS_PER_HOUR, NS_PER_SEC, SMALL_TIERS
except ImportError:
    from . import BPS_DENOM, COHORT_F3, E8, FRICTIONS, LARGE_TIERS, NS_PER_HOUR, NS_PER_SEC, SMALL_TIERS

NS_PER_MIN, CD_4H_NS, WIN_15M_NS = 60 * NS_PER_SEC, 4 * NS_PER_HOUR, 900 * NS_PER_SEC
AGE_48H_NS, DEDUP_300S_NS = 48 * NS_PER_HOUR, 300 * NS_PER_SEC


def break_even_prob_bps(cut_mae_bps: float, exit_cost_bps: float, liq_loss_bps: float, tp_net_bps: float) -> float:
    """Analytical break-even p_liq for cutting at -cut_mae_bps."""
    denom = liq_loss_bps + tp_net_bps
    return (cut_mae_bps + exit_cost_bps + tp_net_bps) / denom if denom > 0.0 else 1.0


def compute_break_even_table(emp_calib: dict[str, Any]) -> dict[str, Any]:
    """Compute break-even p_liq matrix across theoretical, empirical, and ref params."""
    emp = (abs(float(emp_calib.get("mean_liq_loss_bps", 0.0))), float(emp_calib.get("mean_tp_gain_bps", 0.0)))
    scenarios = {"theo_5x_1944_5": (1944.5, 11.5), "theo_5x_2000_13": (2000.0, 13.0), "empirical_f3": emp}
    out: dict[str, Any] = {
        name: {f"L{m}": {f: break_even_prob_bps(float(m), bx / 10.0, lq, tp) for f, bx in FRICTIONS} for m in (500, 945)}
        for name, (lq, tp) in scenarios.items()
    }
    out["prompt_ref"] = {
        "L500": {"Base": 0.2643, "Stress_25": 0.2771, "Stress_50": 0.2899},
        "L945": {"Base": 0.4786, "Stress_25": 0.4914, "Stress_50": 0.5042},
    }
    return out


def _px_at_mae_bps(entry_px_e8: int, side: str, mae_bps: int) -> int:
    if side not in ("Long", "Short"):
        raise ValueError(f"Unsupported side: {side}")
    return (entry_px_e8 * (BPS_DENOM - mae_bps if side == "Long" else BPS_DENOM + mae_bps)) // BPS_DENOM

def _outcome_deltas(trade: Any, net_e8: int, is_veto: bool) -> dict[str, int]:
    cut_net = 0 if is_veto else net_e8
    if trade.is_open:
        u = trade.upnl_e8
        d_real, d_upnl, neu = cut_net, -u, net_e8 - u
        pes = net_e8 - max(u, (trade.notional_e8 * 8) // BPS_DENOM)
        opt = net_e8 - min(u, -(trade.notional_e8 * 1950) // BPS_DENOM - trade.entry_fee_e8)
        sv, fa = 0, max(0, -neu)
    else:
        d_real = -trade.realized_net_e8 if is_veto else (net_e8 - trade.realized_net_e8)
        d_upnl, pes, neu, opt = 0, d_real, d_real, d_real
        sv, fa = (d_real if trade.is_liq else 0), (max(0, -d_real) if not trade.is_liq else 0)
    return {
        "cut_net_e8": cut_net, "delta_realized_e8": d_real, "delta_upnl_e8": d_upnl,
        "delta_mtm_pes_e8": pes, "delta_mtm_neu_e8": neu, "delta_mtm_opt_e8": opt,
        "saved_liq_e8": sv, "fa_loss_e8": fa,
    }


def simulate_cut_e8(
    trade: Any, cut_mae_bps: int | None, cut_ts_ns: int, bps_x10: int,
    eof_ts_ns: int, cut_px_e8: int | None = None,
) -> dict[str, Any]:
    """Exact integer E8 counterfactual cut simulator for closed and EOF-open trades."""
    if trade.side not in ("Long", "Short"):
        raise ValueError(f"Unsupported side: {trade.side}")
    if cut_px_e8 is None:
        if cut_mae_bps is None:
            raise ValueError("Either cut_mae_bps or cut_px_e8 must be provided")
        cut_px_e8 = _px_at_mae_bps(trade.entry_px_e8, trade.side, cut_mae_bps)
    exit_notional_e8 = (trade.qty_e8 * cut_px_e8) // E8
    exit_fee_e8 = (exit_notional_e8 * bps_x10 + 99_999) // 100_000
    diff = (cut_px_e8 - trade.entry_px_e8) if trade.side == "Long" else (trade.entry_px_e8 - cut_px_e8)
    raw_pnl_e8 = (diff * trade.qty_e8) // E8
    pro_fund_e8 = 0
    if (not trade.is_open) and trade.close_ts_ns > trade.entry_ts_ns:
        dur = max(0, min(cut_ts_ns, trade.close_ts_ns) - trade.entry_ts_ns)
        pro_fund_e8 = (trade.funding_e8 * dur) // (trade.close_ts_ns - trade.entry_ts_ns)
    cut_net_e8 = raw_pnl_e8 - trade.entry_fee_e8 - exit_fee_e8 + pro_fund_e8
    res: dict[str, Any] = _outcome_deltas(trade, cut_net_e8, False)
    res.update({"cut_px_e8": cut_px_e8, "exit_notional_e8": exit_notional_e8, "exit_fee_e8": exit_fee_e8, "raw_pnl_e8": raw_pnl_e8, "pro_fund_e8": pro_fund_e8})
    return res


def _resolve_pulse(trade: Any, decision_ts_ns: int, bars_by_sym: dict[str, Any]) -> int:
    if decision_ts_ns <= trade.entry_ts_ns:
        return trade.entry_pulse
    bars = bars_by_sym.get(trade.symbol)
    if bars and bars.ts_ns:
        ts_arr = bars.ts_ns
        idx = bisect_left(ts_arr, decision_ts_ns)
        if idx < len(ts_arr) and ts_arr[idx] == decision_ts_ns:
            return bars.pulse[idx]
        if idx > 0 and (decision_ts_ns - ts_arr[idx - 1]) <= 2 * NS_PER_MIN:
            return bars.pulse[idx - 1]
        if idx < len(ts_arr) and (ts_arr[idx] - decision_ts_ns) <= 2 * NS_PER_MIN:
            return bars.pulse[idx]
    return trade.entry_pulse + max(0, (decision_ts_ns - trade.entry_ts_ns) // NS_PER_MIN)

def _make_effect(trade: Any, decision_ts_ns: int, action: str, sim: dict[str, Any], bars_by_sym: dict[str, Any], is_proxy_1m: bool) -> dict[str, Any]:
    return {
        "uid": trade.uid, "arm": trade.arm, "tier": trade.tier, "symbol": trade.symbol, "side": trade.side,
        "decision_pulse": _resolve_pulse(trade, decision_ts_ns, bars_by_sym), "decision_ts_ns": decision_ts_ns, "action": action,
        "delta_realized_e8": sim["delta_realized_e8"], "delta_upnl_e8": sim["delta_upnl_e8"],
        "delta_mtm_pes_e8": sim["delta_mtm_pes_e8"], "delta_mtm_neu_e8": sim["delta_mtm_neu_e8"],
        "delta_mtm_opt_e8": sim["delta_mtm_opt_e8"], "cut_net_e8": sim["cut_net_e8"],
        "is_liq_avoided": (not trade.is_open) and bool(trade.is_liq), "is_tp_sac": (not trade.is_open) and bool(trade.is_tp),
        "is_be_decay_ge48h": (not trade.is_open) and bool(trade.is_be_decay) and (trade.close_ts_ns - trade.entry_ts_ns) >= AGE_48H_NS,
        "neff_cluster_id": trade.neff_cluster_id, "is_open": bool(trade.is_open), "is_proxy_1m": bool(is_proxy_1m),
        "saved_liq_e8": sim["saved_liq_e8"], "fa_loss_e8": sim["fa_loss_e8"],
    }

def _scan_first_touch_1m(
    bars: Any, start_ts_ns: int, end_ts_ns: int, side: str, px_e8: int, check_open_gap: bool = False,
) -> tuple[int, int | None] | None:
    """Causal O(log N) 1m bar scan for first price touch/gap at or beyond px_e8."""
    if not bars or not bars.ts_ns or end_ts_ns < start_ts_ns:
        return None
    ts_arr, n, is_long = bars.ts_ns, len(bars.ts_ns), (side == "Long")
    idx = bisect_left(ts_arr, start_ts_ns)
    while idx < n and ts_arr[idx] <= end_ts_ns:
        opn = bars.open_e8[idx]
        if check_open_gap and ((opn <= px_e8) if is_long else (opn >= px_e8)):
            return ts_arr[idx], opn
        extr = bars.low_e8[idx] if is_long else bars.high_e8[idx]
        if (extr <= px_e8) if is_long else (extr >= px_e8):
            return ts_arr[idx], None
        idx += 1
    return None

def _build_fast500_cuts(all_trades: list[Any], bars_by_sym: dict[str, Any], eof_ts_ns: int, has_v42: bool) -> tuple[dict[Any, tuple[int, int, int | None, bool]], dict[Any, int]]:
    cuts, mae500_ts = {}, {}
    for t in all_trades:
        if t.sec_to_mae_500 is not None:
            t_500 = t.entry_ts_ns + t.sec_to_mae_500 * NS_PER_SEC
            mae500_ts[t.uid] = t_500
            if 0 <= t.sec_to_mae_500 <= 900:
                cuts[t.uid] = (t_500, 500, None, False)
        elif (not has_v42) or t.is_open:
            hit = _scan_first_touch_1m(bars_by_sym.get(t.symbol), t.entry_ts_ns, eof_ts_ns if t.is_open else t.close_ts_ns, t.side, _px_at_mae_bps(t.entry_px_e8, t.side, 500))
            if hit is not None:
                mae500_ts[t.uid] = hit[0]
                if hit[0] <= t.entry_ts_ns + WIN_15M_NS:
                    cuts[t.uid] = (hit[0], 500, None, True)
    return cuts, mae500_ts

def _match_grinder_bbs(
    passing: list[Any], by_ass: dict[tuple[str, str, str], list[Any]], mae945_ts: dict[Any, int], eof_ts_ns: int, expand_tiers: bool,
) -> tuple[dict[Any, tuple[int, int, int | None, bool]], int]:
    cuts, uid_dups = {}, 0
    for bb in passing:
        bid_s = str(bb.trade_id)
        cand = [t for t in by_ass.get((bb.arm, bb.symbol, bb.side), ()) if t.entry_ts_ns <= bb.trigger_ts_ns <= (eof_ts_ns if t.is_open else t.close_ts_ns) and (expand_tiers or t.tier == bb.tier)]
        if not expand_tiers:
            cand = [t for t in cand if str(t.uid) == bid_s or str(t.uid).endswith(f":{bid_s}")] or [t for t in cand if t.entry_ts_ns == bb.entry_ts_ns] or cand
        for t in cand:
            t_945 = mae945_ts.get(t.uid)
            is_nat = str(t.uid) == bid_s or str(t.uid).endswith(f":{bid_s}")
            if t_945 is None or (expand_tiers and not (is_nat or abs(t_945 - bb.trigger_ts_ns) <= DEDUP_300S_NS)):
                continue
            cut_ts = max(bb.trigger_ts_ns, t_945)
            prev = cuts.get(t.uid)
            uid_dups += int(prev is not None)
            if prev is None or cut_ts < prev[0]:
                cuts[t.uid] = (cut_ts, 945, None, t.sec_to_mae_945 is None)
    return cuts, uid_dups

def _build_grinder945_cuts(all_trades: list[Any], blackboxes: list[Any], bars_by_sym: dict[str, Any], eof_ts_ns: int) -> tuple[dict, dict, dict, dict]:
    passing = sorted(
        (bb for bb in blackboxes if bb.trigger_kind == "near_liq_10pct" and (bb.n_causal_samples or 0) >= 10
         and bb.peak_sigma_60s is not None and bb.peak_sigma_60s <= 45.0
         and bb.same_side_l1_collapse_ratio_30s is not None and bb.same_side_l1_collapse_ratio_30s <= 0.35
         and bb.monotonic_adverse_ticks_frac_10s is not None and bb.monotonic_adverse_ticks_frac_10s >= 0.60),
        key=lambda b: (b.trigger_ts_ns, b.arm, b.tier, b.symbol, b.side, str(b.trade_id)),
    )
    mae945_ts, by_ass, last_ass, clusters = {}, {}, {}, 0
    for t in all_trades:
        if t.sec_to_mae_945 is not None:
            mae945_ts[t.uid] = t.entry_ts_ns + t.sec_to_mae_945 * NS_PER_SEC
        elif t.is_open and t.mae_bps is not None and t.mae_bps >= 945.0:
            hit = _scan_first_touch_1m(bars_by_sym.get(t.symbol), t.entry_ts_ns, eof_ts_ns, t.side, _px_at_mae_bps(t.entry_px_e8, t.side, 945))
            mae945_ts[t.uid] = hit[0] if hit is not None else eof_ts_ns
        by_ass.setdefault((t.arm, t.symbol, t.side), []).append(t)
    for bb in passing:
        k = (bb.arm, bb.symbol, bb.side)
        clusters += int(bb.trigger_ts_ns - last_ass.get(k, -10**19) <= DEDUP_300S_NS)
        last_ass[k] = bb.trigger_ts_ns
    nat_cuts, _ = _match_grinder_bbs(passing, by_ass, mae945_ts, eof_ts_ns, False)
    exp_cuts, uid_dups = _match_grinder_bbs(passing, by_ass, mae945_ts, eof_ts_ns, True)
    return nat_cuts, exp_cuts, mae945_ts, {"dedup_300s_gap": 300, "raw_passing_blackboxes": len(passing), "triggers_within_300s_same_ass": clusters, "uid_deduped_matches": uid_dups}

def _build_zombie48h_cuts(all_trades: list[Any], bars_by_sym: dict[str, Any], eof_ts_ns: int) -> tuple[dict[Any, tuple[int, int, int | None, bool]], dict[str, int]]:
    cuts, be_f3, be_all = {}, 0, 0
    for t in all_trades:
        end_ts, t_48h = (eof_ts_ns if t.is_open else t.close_ts_ns), t.entry_ts_ns + AGE_48H_NS
        if (not t.is_open) and t.is_be_decay and (t.close_ts_ns - t.entry_ts_ns) >= AGE_48H_NS:
            be_all += 1
            be_f3 += int(t.arm in COHORT_F3)
        if t_48h > end_ts or t_48h > eof_ts_ns or ((not t.is_open) and (t.sec_to_mae_945 is None or t.close_ts_ns < t_48h)):
            continue
        px_945 = _px_at_mae_bps(t.entry_px_e8, t.side, 945)
        hit = _scan_first_touch_1m(bars_by_sym.get(t.symbol), t_48h, end_ts, t.side, px_945, check_open_gap=True)
        if hit is not None:
            cuts[t.uid] = (hit[0], 945, hit[1] if hit[1] is not None else px_945, True)
    return cuts, {"be_decay_ge48h_total": be_f3, "be_decay_ge48h_total_all": be_all}

def _run_causal_queue(
    by_arm_tier: dict[tuple[str, str], list[Any]], cut_map: dict[Any, tuple[int, int, int | None, bool]],
    cut_action: str, with_cd4h: bool, bps_x10: int, eof_ts_ns: int, bars_by_sym: dict[str, Any], cd_on_liq: bool = False,
) -> list[dict[str, Any]]:
    """Unified chronological event queue per (arm, tier) with zero double counting."""
    effects: list[dict[str, Any]] = []
    for _, trades in sorted(by_arm_tier.items()):
        heap: list[tuple[int, int, int, str, Any]] = [(t.entry_ts_ns, 1, i, "ENTRY", t) for i, t in enumerate(trades)]
        heapq.heapify(heap)
        cd_until: dict[tuple[str, str], int] = {}
        while heap:
            ts_ns, _, seq, kind, payload = heapq.heappop(heap)
            if kind == "ENTRY":
                if with_cd4h and ts_ns <= cd_until.get((payload.symbol, payload.side), -10**19):
                    effects.append(_make_effect(payload, ts_ns, "VETO_CD4H", _outcome_deltas(payload, 0, True), bars_by_sym, False))
                elif (spec := cut_map.get(payload.uid)) is not None:
                    heapq.heappush(heap, (max(ts_ns, spec[0]), 0, seq, "CUT", (payload, spec)))
                elif with_cd4h and cd_on_liq and (not payload.is_open) and payload.is_liq:
                    heapq.heappush(heap, (payload.close_ts_ns, 0, seq, "LIQ_CLOSE", payload))
            elif kind == "CUT":
                tr, (cut_ts, cut_mae, cut_px, is_proxy) = payload
                sim = simulate_cut_e8(tr, cut_mae, cut_ts, bps_x10, eof_ts_ns, cut_px_e8=cut_px)
                effects.append(_make_effect(tr, cut_ts, cut_action, sim, bars_by_sym, is_proxy))
                if with_cd4h:
                    cd_until[(tr.symbol, tr.side)] = max(cd_until.get((tr.symbol, tr.side), -10**19), cut_ts + CD_4H_NS)
            else:
                key = (payload.symbol, payload.side)
                cd_until[key] = max(cd_until.get(key, -10**19), ts_ns + CD_4H_NS)
    effects.sort(key=lambda e: (e["decision_ts_ns"], e["arm"], e["tier"], str(e["uid"])))
    return effects

def _compute_faa(effects: list[dict[str, Any]], target_arms: set[str]) -> dict[str, dict[str, Any]]:
    f_eff, out = [e for e in effects if e["arm"] in target_arms], {}
    for name, grp in (("Global", f_eff), ("Small", [e for e in f_eff if e["tier"] in SMALL_TIERS]), ("Large", [e for e in f_eff if e["tier"] in LARGE_TIERS])):
        fa, sv = [e["fa_loss_e8"] for e in grp if e["fa_loss_e8"] > 0], [e["saved_liq_e8"] for e in grp if e["saved_liq_e8"] > 0]
        m_fa, m_sv = (sum(fa) / len(fa) if fa else 0.0), (sum(sv) / len(sv) if sv else 0.0)
        out[name] = {"n_fa": len(fa), "n_saved_liq": len(sv), "mean_fa_loss_e8": m_fa, "mean_saved_liq_e8": m_sv, "ratio": (m_fa / m_sv) if m_sv > 0.0 else 0.0}
    return out

def _summarize_effects(effects: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "n_effects": len(effects), "n_cuts": sum(1 for e in effects if e["action"].startswith("CUT")),
        "n_vetoes": sum(1 for e in effects if e["action"] == "VETO_CD4H"),
        "delta_realized_e8": sum(e["delta_realized_e8"] for e in effects), "delta_mtm_neu_e8": sum(e["delta_mtm_neu_e8"] for e in effects),
    }

def _placebo_cut_only(all_trades: list[Any], pool_fn: Any, base_effects: list[dict[str, Any]], target_arms: set[str]) -> dict[str, Any]:
    cuts = [e for e in base_effects if e["action"].startswith("CUT") and e["arm"] in target_arms]
    obs_uid, pool, obs_k = {e["uid"]: e["delta_mtm_neu_e8"] for e in cuts}, {}, {}
    for t in all_trades:
        if t.arm in target_arms and (val := (obs_uid[t.uid] if t.uid in obs_uid else pool_fn(t))) is not None:
            pool.setdefault((t.arm, t.tier, t.symbol, t.side), []).append(val)
    for e in cuts:
        st = (e["arm"], e["tier"], e["symbol"], e["side"])
        obs_k[st] = obs_k.get(st, 0) + 1
    return {"placebo_pool_by_stratum": pool, "placebo_obs_k_by_stratum": obs_k, "placebo_obs_e8": sum(e["delta_mtm_neu_e8"] for e in cuts)}

def _placebo_m5(all_trades: list[Any], fast_cuts: dict[Any, tuple[int, int, int | None, bool]], base_effects: list[dict[str, Any]], eof_ts_ns: int, target_arms: set[str]) -> dict[str, Any]:
    pv, pc, ok, ock, vetoed_fast, by_uid = {}, {}, {}, {}, {}, {t.uid: t for t in all_trades}
    f_eff = [e for e in base_effects if e["arm"] in target_arms]
    for e in f_eff:
        st = (e["arm"], e["tier"], e["symbol"], e["side"])
        if e["action"] == "VETO_CD4H":
            ok[st] = ok.get(st, 0) + 1
            if e["uid"] in fast_cuts:
                vetoed_fast.setdefault(st, []).append(e["uid"])
        elif e["action"] == "CUT_FAST500":
            ock[st] = ock.get(st, 0) + 1
    for t in all_trades:
        if t.arm not in target_arms:
            continue
        st = (t.arm, t.tier, t.symbol, t.side)
        if t.uid in fast_cuts:
            pc.setdefault(st, []).append(simulate_cut_e8(t, 500, fast_cuts[t.uid][0], 55, eof_ts_ns)["delta_mtm_neu_e8"])
        else:
            pv.setdefault(st, []).append(_outcome_deltas(t, 0, True)["delta_mtm_neu_e8"])
    for st, kv in ok.items():
        lst = pv.setdefault(st, [])
        for uid in vetoed_fast.get(st, ()):
            if len(lst) >= kv: break
            lst.append(_outcome_deltas(by_uid[uid], 0, True)["delta_mtm_neu_e8"])
    return {"placebo_pool_by_stratum": pv, "placebo_cut_pool_by_stratum": pc, "placebo_obs_k_by_stratum": ok, "placebo_obs_cut_k_by_stratum": ock, "placebo_obs_e8": sum(e["delta_mtm_neu_e8"] for e in f_eff)}

def evaluate_m3_m4(snapshot: Any) -> dict[str, dict[str, Any]]:
    """Evaluate Track B candidates 5..8 across all 3 frictions and CD4H ablations."""
    seen: set[Any] = set()
    all_trades = sorted((t for t in list(snapshot.trades) + list(snapshot.open_positions) if not (t.uid in seen or seen.add(t.uid))), key=lambda t: (t.entry_ts_ns, t.close_ts_ns, str(t.uid)))
    by_arm_tier: dict[tuple[str, str], list[Any]] = {}
    for t in all_trades: by_arm_tier.setdefault((t.arm, t.tier), []).append(t)
    eof, bars = snapshot.eof_ts_ns, snapshot.bars_1m
    has_v42 = ("4.2" in str(getattr(snapshot, "label", ""))) or bool(snapshot.blackboxes) or any(t.sec_to_mae_500 is not None or t.sec_to_mae_200 is not None or t.sec_to_mae_945 is not None for t in all_trades)
    fast_cuts, mae500_ts = _build_fast500_cuts(all_trades, bars, eof, has_v42)
    nat_cuts, exp_cuts, mae945_ts, bb_diag = _build_grinder945_cuts(all_trades, snapshot.blackboxes, bars, eof)
    zmb_cuts, zmb_diag = _build_zombie48h_cuts(all_trades, bars, eof)
    def _zpool(t: Any) -> int | None:
        t48, end = t.entry_ts_ns + AGE_48H_NS, (eof if t.is_open else t.close_ts_ns)
        if t48 > end or t48 > eof: return None
        b = bars.get(t.symbol)
        idx = bisect_left(b.ts_ns, t48) if b and b.ts_ns else -1
        return simulate_cut_e8(t, None, b.ts_ns[idx], 55, eof, cut_px_e8=b.open_e8[idx])["delta_mtm_neu_e8"] if 0 <= idx < len(b.ts_ns) and b.ts_ns[idx] <= end else 0
    pool_fns = {"M3_FAST_DROP_500_15M": lambda t: simulate_cut_e8(t, 500, mae500_ts[t.uid], 55, eof)["delta_mtm_neu_e8"] if t.uid in mae500_ts else None, "M3_SILENT_GRINDER_945": lambda t: simulate_cut_e8(t, 945, mae945_ts[t.uid], 55, eof)["delta_mtm_neu_e8"] if t.uid in mae945_ts else None, "M4_VET_ZOMBIE_48H_945": _zpool}
    f3_set = set(COHORT_F3)
    target_arms = f3_set if any(t.arm in f3_set for t in all_trades) else {t.arm for t in all_trades}
    specs = {"M3_FAST_DROP_500_15M": {"kind": "fast_drop_mae", "mae_bps": 500, "window_s": 900, "cd_h": 4}, "M3_SILENT_GRINDER_945": {"kind": "silent_grinder", "mae_bps": 945, "peak_sigma_max": 45.0, "same_l1_ratio_30s_max": 0.35, "mono_adv_10s_min": 0.60, "cd_h": 4}, "M4_VET_ZOMBIE_48H_945": {"kind": "vet_zombie", "age_h_min": 48, "mae_bps": 945, "cd_h": 4}, "M5_COMBO_CD4H_FAST500": {"kind": "combo_cd4h_fast500", "mae_bps": 500, "window_s": 900, "cd_h": 4}}
    results: dict[str, dict[str, Any]] = {}
    for cid, cmap, action, sup_v41, cd_liq in (("M3_FAST_DROP_500_15M", fast_cuts, "CUT_FAST500", True, False), ("M3_SILENT_GRINDER_945", exp_cuts, "CUT_GRINDER945", False, False), ("M4_VET_ZOMBIE_48H_945", zmb_cuts, "CUT_ZOMBIE48H", False, False), ("M5_COMBO_CD4H_FAST500", fast_cuts, "CUT_FAST500", True, True)):
        eff = {f: _run_causal_queue(by_arm_tier, cmap, action, True, bps, eof, bars, cd_liq) for f, bps in FRICTIONS}
        nocd = {f: _run_causal_queue(by_arm_tier, cmap, action, False, bps, eof, bars, False) for f, bps in FRICTIONS}
        faa, extra = {f: _compute_faa(e, target_arms) for f, e in eff.items()}, {"no_cd_ablation_summary": {f: _summarize_effects(e) for f, e in nocd.items()}}
        if cid == "M3_SILENT_GRINDER_945":
            nat_eff = {f: _run_causal_queue(by_arm_tier, nat_cuts, action, True, bps, eof, bars, False) for f, bps in FRICTIONS}
            extra.update({**bb_diag, "f3_native": {f: _summarize_effects([x for x in e if x["arm"] in target_arms]) for f, e in nat_eff.items()}, "f3_tier_expanded": {f: _summarize_effects([x for x in e if x["arm"] in target_arms]) for f, e in eff.items()}})
        elif cid == "M4_VET_ZOMBIE_48H_945":
            bcuts = [e for e in eff["Base"] if e["action"] == action]
            extra.update({**zmb_diag, "be_decay_ge48h_amputated": sum(1 for e in bcuts if e["arm"] in COHORT_F3 and e["is_be_decay_ge48h"]), "be_decay_ge48h_amputated_all": sum(1 for e in bcuts if e["is_be_decay_ge48h"])})
        entry: dict[str, Any] = {"candidate_id": cid, "rule_spec": specs[cid], "supports_v41": sup_v41, "effects": eff["Base"], "effects_by_friction": eff, "no_cd_ablation": nocd, "false_alarm_asymmetry": faa["Base"], "false_alarm_asymmetry_by_friction": faa, "extra_diagnostics": extra}
        entry.update(_placebo_m5(all_trades, fast_cuts, eff["Base"], eof, target_arms) if cid == "M5_COMBO_CD4H_FAST500" else _placebo_cut_only(all_trades, pool_fns[cid], eff["Base"], target_arms))
        results[cid] = entry
    return results
