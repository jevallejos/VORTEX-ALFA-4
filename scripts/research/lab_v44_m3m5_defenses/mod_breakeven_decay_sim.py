"""Causal 1m Breakeven-Decay Counterfactual Simulator (Exact i128 E8, Zero Look-Ahead)."""
from __future__ import annotations

import bisect
import math
import statistics
from typing import Any, Callable

from . import (
    BD_RULES, E8, FILL_TIERS, HOUR_NS, LIQ_ADVERSE_BPS, MIN_NS, NS_PER_SEC,
    leg_fee_e8, notional_e8, usd_e8,
)

ALL_VIEWS: tuple[str, ...] = (
    "M3_ALL", "M5_ALL", "M3M5_ALL", "M3_REF", "M3_V2", "M5_REF", "M5_V2",
    "CLEAN_REF_V2", "dedup_m3", "dedup_m5", "dedup_physical",
)
BD2_ATTR_VIEWS: tuple[str, ...] = ("M3_ALL", "M5_ALL", "M3M5_ALL", "dedup_physical")
NON_FORCED_EXITS: frozenset[str] = frozenset({"", "TakeProfitSv", "EndOfStreamMtm", "OPEN_CENSORED_115H"})
_PLACEBO_RULE, _LIQ_ABS_BPS = "_BD3_FORCE_2BP", abs(LIQ_ADVERSE_BPS)


def _trunc_div(num: int, den: int) -> int: return num // den if num >= 0 else -((-num) // den)
def _r(val: float, digits: int = 4) -> float: return round(val, digits) if math.isfinite(val) else 0.0
def _funding_shift_e8(fund_e8: int, qty_e8: int) -> int: return 0 if (fund_e8 <= 0 or qty_e8 <= 0) else (fund_e8 * E8 + qty_e8 - 1) // qty_e8


def quantize_tp_px_e8(side: str, entry_px_e8: int, tp_bps: float, funding_shift_e8: int, tick_size_e8: int, _adverse: bool = False) -> int:
    """Exact match to Rust ablation_hooks.rs:44-50 (compute_funded_tp_px + quantize_price)."""
    is_long = side == "Long"
    raw_f = float(entry_px_e8) * (1.0 + (1.0 if is_long else -1.0) * float(tp_bps) / 10_000.0)
    r = max(1, int(math.floor(raw_f + 0.5))) if math.isfinite(raw_f) else max(1, int(entry_px_e8))
    sh, t = int(funding_shift_e8), int(tick_size_e8)
    p = (r + sh if is_long else max(1, r - sh)) if sh > 0 else r
    if t <= 0: return max(1, p)
    return max(t, ((p + (t - 1 if ((not is_long) if _adverse else is_long) else 0)) // t) * t)


def make_causal_bc01_checker(veto_ts_ns: list[int], open_intervals: list[tuple[int, int, str]]) -> Callable[[int, str], bool]:
    """Causal O(log N) BC-01 saturation predicate using strictly events <= ts_ns."""
    vetos = sorted(int(t) for t in veto_ts_ns)
    ivs = [(int(a), int(b), str(s)) for a, b, s in open_intervals if int(a) < int(b)]
    all_en, all_ex = sorted(a for a, _, _ in ivs), sorted(b for _, b, _ in ivs)
    l_en, l_ex = sorted(a for a, _, s in ivs if s == "Long"), sorted(b for _, b, s in ivs if s == "Long")
    s_en, s_ex = sorted(a for a, _, s in ivs if s != "Long"), sorted(b for _, b, s in ivs if s != "Long")
    win, br = 15 * MIN_NS, bisect.bisect_right

    def is_saturated(ts_ns: int, side: str) -> bool:
        idx = br(vetos, ts_ns)
        if (idx > 0 and vetos[idx - 1] > ts_ns - win) or (br(all_en, ts_ns) - br(all_ex, ts_ns) >= 8): return True
        en, ex = (l_en, l_ex) if side == "Long" else (s_en, s_ex)
        return (br(en, ts_ns) - br(ex, ts_ns)) >= 4

    return is_saturated


def _tier_crossed(is_long: bool, fav_px: int, tp_px: int, spread_bps: float, tier: str) -> bool:
    if tier == "FILL_OPT": return fav_px >= tp_px if is_long else fav_px <= tp_px
    if tier == "FILL_BASE": return (fav_px >= (tp_px * 10_001 + 9_999) // 10_000) if is_long else (fav_px <= (tp_px * 9_999) // 10_000)
    extra = max(2.0, spread_bps * 0.5)
    if is_long: return fav_px >= max((tp_px * 10_002 + 9_999) // 10_000, int(math.ceil(tp_px * (1.0 + extra / 10_000.0))))
    return fav_px <= min((tp_px * 9_998) // 10_000, max(1, int(math.floor(tp_px * (1.0 - extra / 10_000.0)))))


def _eval_rule_target(
    rule: str, family: str, tp_init: float, age_ns: int, mae_bps: float, phi_bps: float, f_shift: int, nm_prior: int, sat: bool, bd3_act: bool,
) -> tuple[float, int, bool, bool, str, bool, bool]:
    bd3_elig = age_ns >= 12 * HOUR_NS and mae_bps > 120.0 and sat
    if rule in ("BD2_TWO_STEP_ASYM", "BD_COMBO_123"):
        s1_a, s1_b = (6 * HOUR_NS, 12 * HOUR_NS) if family == "M5" else (8 * HOUR_NS, 16 * HOUR_NS)
        if age_ns <= s1_a or mae_bps <= 120.0: return tp_init, f_shift, False, False, "none", False, bd3_elig
        if age_ns <= s1_b:
            th = 8.0 if rule == "BD2_TWO_STEP_ASYM" else ((8.0 + min(6.0, max(0.0, phi_bps))) if (age_ns < 24 * HOUR_NS and mae_bps < 400.0) else 4.0)
            return th, 0, True, True, "step1_8bp", False, bd3_elig
        if rule == "BD2_TWO_STEP_ASYM": return 4.0, 0, True, False, "step2_4bp", False, bd3_elig
        if bd3_act or (bd3_elig and nm_prior >= 2): return 2.0, 0, True, False, "step2_4bp", True, bd3_elig
        return ((4.0 + min(6.0, max(0.0, phi_bps))) if (age_ns < 24 * HOUR_NS and mae_bps < 400.0) else 4.0), 0, True, False, "step2_4bp", False, bd3_elig
    if age_ns <= 8 * HOUR_NS or mae_bps <= 120.0: return tp_init, f_shift, False, False, "none", False, bd3_elig
    if rule == "BASE_CURRENT": return 4.0, f_shift, True, False, "step2_4bp", False, bd3_elig
    if rule == "BASE_FLAT_4BP": return 4.0, 0, True, False, "step2_4bp", False, bd3_elig
    if rule == "BD1_FUNDING_COMP": return ((4.0 + min(6.0, max(0.0, phi_bps))) if (age_ns < 24 * HOUR_NS and mae_bps < 400.0) else 4.0), 0, True, False, "step2_4bp", False, bd3_elig
    if rule in ("BD3_NEARMISS_TIEBREAK", _PLACEBO_RULE):
        act = bd3_act or (bd3_elig if rule == _PLACEBO_RULE else (bd3_elig and nm_prior >= 2))
        return (2.0, 0, True, False, "step2_4bp", True, bd3_elig) if act else (4.0, f_shift, True, False, "step2_4bp", False, bd3_elig)
    return -2.0, 0, True, False, "step2_4bp", False, bd3_elig


def _mk_rec(
    rule: str, tier: str, is_open: bool, closed_by: str, exit_ts: int, entry_ts: int, sat_ns: int, exit_px: int,
    pnl: tuple[int, int, int, int, int], manski: tuple[int, int, int], fl: tuple[bool, bool, str, bool, bool],
) -> dict[str, Any]:
    gross, f_in, f_out, fund, net = pnl
    return {
        "rule": rule, "fill_tier": tier, "is_open": is_open, "closed_by": closed_by, "exit_ts_ns": exit_ts,
        "hold_ns": max(0, exit_ts - entry_ts), "sat_hold_ns": sat_ns, "exit_px_e8": exit_px, "gross_e8": gross,
        "fee_in_e8": f_in, "fee_out_e8": f_out, "funding_e8": fund, "net_e8": net, "manski_pess_e8": manski[0],
        "base_eof_mtm_e8": manski[1], "manski_opt_e8": manski[2], "touched_bd": fl[0], "touched_step1_8bp": fl[1],
        "bd2_stage": fl[2], "bd3_triggered": fl[3], "bd3_eligible_12h_sat": fl[4], "drift_e8": abs(net - (gross - f_in - f_out - fund)),
    }


def _open_eof_rec(rule: str, tier: str, tr: dict[str, Any], last_tp_px: int, fl: tuple[bool, bool, str, bool, bool]) -> dict[str, Any]:
    sign, epx, qty, f_in, fund, eof_mid, eof_sp = tr["sign"], tr["entry_px"], tr["qty_e8"], tr["fee_in"], tr["end_fund"], tr["eof_mid"], tr["eof_sp"]
    eof_bbo = max(1, int(math.floor(eof_mid * (1.0 - sign * (eof_sp * 0.5) / 10_000.0) + 0.5)))
    gross_m, fee_m = _trunc_div(sign * (eof_bbo - epx) * qty, E8), leg_fee_e8(notional_e8(eof_bbo, qty), True)
    base_mtm = gross_m - f_in - fee_m - fund
    pess_px = max(1, int(math.floor(eof_bbo * (1.0 - sign * max(100.0, eof_sp) / 10_000.0) + 0.5)))
    pess_net = _trunc_div(sign * (pess_px - epx) * qty, E8) - f_in - leg_fee_e8(notional_e8(pess_px, qty), True) - fund
    m_pess = min(base_mtm, max(-(notional_e8(epx, qty) // 5) - f_in - fund, pess_net))
    m_opt = max(base_mtm, _trunc_div(sign * (last_tp_px - epx) * qty, E8) - f_in - leg_fee_e8(notional_e8(last_tp_px, qty), False) - fund)
    return _mk_rec(rule, tier, True, "OpenEof", tr["sim_horizon"], tr["entry_ts"], tr["end_sat_ns"], eof_bbo,
                   (gross_m, f_in, fee_m, fund, base_mtm), (m_pess, base_mtm, m_opt), fl)


def _build_pos_trace(
    pos: dict[str, Any], bars: list[dict[str, Any]], ts_list: list[int],
    bc01_checker: Callable[[int, str], bool], end_ts_cap_ns: int | None, sat_cache: dict[int, bool] | None = None,
) -> dict[str, Any]:
    entry_ts, orig_end, entry_px, qty_e8, fee_in = int(pos["entry_ts_ns"]), int(pos["end_ts_ns"]), int(pos["entry_px_e8"]), int(pos["qty_e8"]), int(pos["fee_in_e8"])
    is_open_orig, reason_orig = bool(pos["is_open"]), str(pos.get("exit_reason") or "")
    if entry_px <= 0 or qty_e8 <= 0 or (not is_open_orig and (orig_end - entry_ts) < 6 * HOUR_NS and (end_ts_cap_ns is None or orig_end <= int(end_ts_cap_ns))):
        return {"fast": True, "pos": pos}
    side = str(pos["side"])
    is_long, sign, is_forced = side == "Long", (1 if side == "Long" else -1), (not is_open_orig) and (reason_orig not in NON_FORCED_EXITS)
    eof_ts = max(ts_list[-1], orig_end) if ts_list else orig_end
    sim_horizon = min(orig_end if is_forced else eof_ts, int(end_ts_cap_ns)) if end_ts_cap_ns is not None else (orig_end if is_forced else eof_ts)
    lo, hi = bisect.bisect_right(ts_list, entry_ts), bisect.bisect_right(ts_list, sim_horizon)
    fevents = sorted((int(ft), int(fc)) for ft, fc in (pos.get("funding_events") or ()))
    f_not = int(pos.get("filled_notional_e8") or pos.get("notional_e8") or notional_e8(entry_px, qty_e8))
    inv_epx, inv_fnot, isfin = 10_000.0 / entry_px, (10_000.0 / f_not if f_not > 0 else 0.0), math.isfinite
    fe_idx, n_fe, fund_e8, last_fe_bkt, mae_bps, nm_cnt, sat_ns = 0, len(fevents), 0, -1, 0.0, 0, 0
    prev_ts, prev_s, steps, last_valid = entry_ts, entry_ts // NS_PER_SEC, [], None
    for k in range(lo, hi):
        b = bars[k]; t = b["ts_ns"]
        cl_px = b["close_mid_e8"] or b.get("mid_e8", 0)
        hi_px, lo_px = b["high_mid_e8"] or cl_px, b["low_mid_e8"] or cl_px
        if cl_px <= 0 or hi_px <= 0 or lo_px <= 0: continue
        last_valid, cur_s, age_ns, sp_raw = b, t // NS_PER_SEC, t - entry_ts, b["spread_bps"]
        sp = float(sp_raw) if (sp_raw and isfin(sp_raw) and sp_raw >= 0.0) else 0.0
        fav_px, adv_px = (hi_px, lo_px) if is_long else (lo_px, hi_px)
        adv_bps = sign * (entry_px - adv_px) * inv_epx
        if adv_bps > mae_bps: mae_bps = adv_bps
        while fe_idx < n_fe and fevents[fe_idx][0] <= t:
            ft, fc = fevents[fe_idx]; fund_e8 += fc; last_fe_bkt = max(last_fe_bkt, (ft // NS_PER_SEC) // 28800); fe_idx += 1
        cur_bkt = cur_s // 28800
        if t > orig_end and (prev_s // 28800) < cur_bkt and cur_bkt > last_fe_bkt:
            fund_e8 += int(round(sign * notional_e8(cl_px, qty_e8) * int(b.get("funding_rate_e8") or 0) / E8)); last_fe_bkt = cur_bkt
        sat = (sat_cache[t] if t in sat_cache else sat_cache.setdefault(t, bool(bc01_checker(t, side)))) if sat_cache is not None else bool(bc01_checker(t, side))
        if sat: sat_ns += max(0, t - prev_ts)
        liq = adv_bps >= _LIQ_ABS_BPS
        steps.append((t, age_ns, fav_px, adv_px, sp, mae_bps, liq, fund_e8, fund_e8 * inv_fnot if fund_e8 > 0 else 0.0, _funding_shift_e8(fund_e8, qty_e8), nm_cnt, sat, sat_ns))
        if age_ns > 8 * HOUR_NS and 2.0 <= (sign * (fav_px - entry_px) * inv_epx - sp * 0.5) < 4.0: nm_cnt += 1
        prev_ts, prev_s = t, cur_s
        if liq: break
    eof_mid = int(last_valid.get("close_mid_e8") or last_valid.get("mid_e8") or entry_px) if last_valid else entry_px
    sp_l = float(last_valid.get("spread_bps") or 0.0) if last_valid else 0.0
    return {
        "fast": False, "pos": pos, "side": side, "is_long": is_long, "sign": sign, "entry_ts": entry_ts, "orig_end": orig_end,
        "entry_px": entry_px, "qty_e8": qty_e8, "fee_in": fee_in, "tp_init": float(pos["tp_init_bps"]), "sim_horizon": sim_horizon,
        "reached_forced": is_forced and orig_end <= sim_horizon, "reason_orig": reason_orig, "steps": steps,
        "eof_mid": eof_mid, "eof_sp": sp_l if (isfin(sp_l) and sp_l >= 0.0) else 0.0, "end_fund": fund_e8, "end_sat_ns": sat_ns,
    }


def _replay_from_trace(tr: dict[str, Any], tick_size_e8: int, rule: str, tiers: tuple[str, ...], family: str) -> dict[str, dict[str, Any]]:
    pos = tr["pos"]
    if tr["fast"]:
        f0, rsn = (False, False, "none", False, False), str(pos.get("exit_reason") or "TakeProfitSv")
        pnl = (int(pos["gross_e8"]), int(pos["fee_in_e8"]), int(pos["fee_out_e8"]), int(pos["funding_e8"]), int(pos["net_e8"]))
        return {ft: _mk_rec(rule, ft, False, rsn, int(pos["end_ts_ns"]), int(pos["entry_ts_ns"]), 0, int(pos["exit_px_e8"]), pnl, (pnl[4], pnl[4], pnl[4]), f0) for ft in tiers}
    side, is_long, sign, entry_ts, epx, qty, f_in, tp_init = tr["side"], tr["is_long"], tr["sign"], tr["entry_ts"], tr["entry_px"], tr["qty_e8"], tr["fee_in"], tr["tp_init"]
    rem, out, t_bd, t_s1, bd3_act, bd3_el = list(tiers), {}, False, False, False, False
    stage, prev_key, last_tp_px = "none", None, quantize_tp_px_e8(side, epx, tp_init, 0, tick_size_e8)
    for (t, age_ns, fav_px, adv_px, sp, mae, liq, fund, phi, f_sh, nm_p, sat, sat_ns) in tr["steps"]:
        if liq:
            margin = notional_e8(epx, qty) // 5
            f_out, net, fl = min(leg_fee_e8(notional_e8(adv_px, qty), True), margin), -margin - f_in - fund, (t_bd, t_s1, stage, bd3_act, bd3_el)
            for ft in rem: out[ft] = _mk_rec(rule, ft, False, "IsolatedLiquidation", t, entry_ts, sat_ns, adv_px, (f_out - margin, f_in, f_out, fund, net), (net, net, net), fl)
            rem.clear(); break
        th, sh, tb, s1, stage, bd3_act, bel = _eval_rule_target(rule, family, tp_init, age_ns, mae, phi, f_sh, nm_p, sat, bd3_act)
        t_bd, t_s1, bd3_el = t_bd or tb, t_s1 or s1, bd3_el or bel
        if (th, sh) != prev_key:
            last_tp_px, prev_key = quantize_tp_px_e8(side, epx, th, sh, tick_size_e8, _adverse=(th < 0.0)), (th, sh)
        if (fav_px < last_tp_px) if is_long else (fav_px > last_tp_px): continue
        fl, still = (t_bd, t_s1, stage, bd3_act, bd3_el), []
        for ft in rem:
            if _tier_crossed(is_long, fav_px, last_tp_px, sp, ft):
                gross, f_out = _trunc_div(sign * (last_tp_px - epx) * qty, E8), leg_fee_e8(notional_e8(last_tp_px, qty), False)
                net = gross - f_in - f_out - fund
                out[ft] = _mk_rec(rule, ft, False, "TakeProfitSv", t, entry_ts, sat_ns, last_tp_px, (gross, f_in, f_out, fund, net), (net, net, net), fl)
            else:
                still.append(ft)
        rem = still
        if not rem: break
    fl = (t_bd, t_s1, stage, bd3_act, bd3_el)
    for ft in rem:
        if tr["reached_forced"]:
            pnl = (int(pos["gross_e8"]), f_in, int(pos["fee_out_e8"]), int(pos["funding_e8"]), int(pos["net_e8"]))
            out[ft] = _mk_rec(rule, ft, False, tr["reason_orig"], tr["orig_end"], entry_ts, tr["end_sat_ns"], int(pos["exit_px_e8"]), pnl, (pnl[4], pnl[4], pnl[4]), fl)
        else:
            out[ft] = _open_eof_rec(rule, ft, tr, last_tp_px, fl)
    return out


def simulate_position_bd(
    pos: dict[str, Any], bars: list[dict[str, Any]], ts_list: list[int], tick_size_e8: int,
    bc01_checker: Any, rule: str, fill_tier: str, family: str, end_ts_cap_ns: int | None = None,
) -> dict[str, Any]:
    """Purely causal minute-by-minute replay of one position under a BD rule and fill tier."""
    return _replay_from_trace(_build_pos_trace(pos, bars, ts_list, bc01_checker, end_ts_cap_ns), tick_size_e8, rule, (fill_tier,), family)[fill_tier]


def _delta_manski_pos(r: dict[str, Any], b: dict[str, Any]) -> tuple[int, int]:
    ro, bo = r["is_open"], b["is_open"]
    if not ro and not bo: d = r["net_e8"] - b["net_e8"]; return d, d
    if ro and not bo: return r["manski_pess_e8"] - b["net_e8"], r["manski_opt_e8"] - b["net_e8"]
    if not ro and bo: return r["net_e8"] - b["manski_opt_e8"], r["net_e8"] - b["manski_pess_e8"]
    dp, db, do = r["manski_pess_e8"] - b["manski_pess_e8"], r["net_e8"] - b["net_e8"], r["manski_opt_e8"] - b["manski_opt_e8"]
    return min(dp, db, do), max(dp, db, do)


def _build_parity_cal(positions: list[dict[str, Any]], base_sims: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    bd_idxs = [
        i for i, p in enumerate(positions)
        if not p["is_open"] and (int(p["end_ts_ns"]) - int(p["entry_ts_ns"])) >= 8 * HOUR_NS and p.get("exit_reason") == "TakeProfitSv"
        and (p.get("prune_rule") == "BreakevenDecay" or p.get("had_be_prune_event") or abs(float(p.get("mae_bps") or 0.0)) > 120.0)
    ]
    n_bd, out = len(bd_idxs), {}
    for ft in FILL_TIERS:
        matched, errs, real_e8, sim_e8 = 0, [], 0, 0
        for i in bd_idxs:
            p, s = positions[i], base_sims[ft][i]
            real_e8 += int(p["net_e8"]); sim_e8 += s["net_e8"]
            if not s["is_open"] and s["closed_by"] == "TakeProfitSv":
                matched += 1; errs.append(abs(s["exit_px_e8"] - int(p["exit_px_e8"])) / max(1, int(p["entry_px_e8"])) * 10_000.0)
        out[ft] = {"n_bd_trades": n_bd, "fill_match_pct": _r(100.0 * matched / n_bd) if n_bd else 0.0,
                   "median_abs_px_err_bps": _r(statistics.median(errs) if errs else 0.0),
                   "real_net_usd": usd_e8(real_e8), "sim_net_usd": usd_e8(sim_e8), "parity_diff_usd": usd_e8(sim_e8 - real_e8)}
    return out


def _build_bd2_attr(positions: list[dict[str, Any]], views: dict[str, list[int]], base_l: list[dict[str, Any]], bd2_l: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for v in BD2_ATTR_VIEWS:
        cap_c = m4_c = mo_c = ex_e8 = dr_e8 = 0
        for i in views.get(v, ()):
            p, rb, r2 = positions[i], base_l[i], bd2_l[i]; d = r2["net_e8"] - rb["net_e8"]
            if not r2["is_open"] and r2["closed_by"] == "TakeProfitSv" and r2["bd2_stage"] == "step1_8bp": cap_c += 1; ex_e8 += d
            elif r2["touched_step1_8bp"]:
                s1_end = int(p["entry_ts_ns"]) + (12 if p["family"] == "M5" else 16) * HOUR_NS
                if (not rb["is_open"]) and rb["exit_ts_ns"] <= s1_end and (r2["is_open"] or r2["exit_ts_ns"] > rb["exit_ts_ns"]):
                    mo_c += int(r2["is_open"]); m4_c += int(not r2["is_open"]); dr_e8 += d
        out[v] = {"captured_extra_8bp_cnt": cap_c, "missed_8bp_settled_4bp_cnt": m4_c,
                  "missed_8bp_still_open_eof_cnt": mo_c, "extra_pnl_8bp_usd": usd_e8(ex_e8), "drag_missed_8bp_usd": usd_e8(dr_e8)}
    return out


def run_breakeven_decay_lab(ledger: dict[str, Any]) -> dict[str, Any]:
    """Run full 7-rule x 3-tier causal Breakeven-Decay lab across all ledger views."""
    meta, mkt, positions, views_in = ledger["meta"], ledger["market_1m"], ledger["positions"], ledger["views"]
    view_names, eof_ts = tuple(dict.fromkeys((*ALL_VIEWS, *views_in.keys()))), int(meta["eof_ts_ns"])
    start_ts = int(meta.get("start_ts_ns") or mkt.get("first_ts_ns") or (eof_ts - int(meta.get("uptime_secs") or 0) * NS_PER_SEC) or min((int(p["entry_ts_ns"]) for p in positions), default=eof_ts))
    n_hours = max(1, (max(0, eof_ts - start_ts) + HOUR_NS - 1) // HOUR_NS)
    checkers = {k: make_causal_bc01_checker(v.get("veto_ts_ns", []), v.get("open_intervals", [])) for k, v in (ledger.get("bc01_series") or {}).items()}
    empty_chk, sat_caches = make_causal_bc01_checker([], []), {}
    by_sym, ts_sym, tick_sym = mkt["by_symbol"], mkt["ts_by_symbol"], mkt["tick_size_by_symbol"]
    sims: dict[str, dict[str, list[dict[str, Any]]]] = {r: {ft: [] for ft in FILL_TIERS} for r in BD_RULES}
    force2_base, max_drift = {}, 0
    for idx, p in enumerate(positions):
        sym, fam, pt = str(p["symbol"]), str(p["family"]), (p["arm"], p["tier"])
        tr = _build_pos_trace(p, by_sym.get(sym, []), ts_sym.get(sym, []), checkers.get(pt, empty_chk), None, sat_caches.setdefault((pt, str(p["side"])), {}))
        t_sz = int(tick_sym.get(sym, 0))
        for rule in BD_RULES:
            rmap = _replay_from_trace(tr, t_sz, rule, FILL_TIERS, fam)
            for ft in FILL_TIERS: rec = rmap[ft]; max_drift = max(max_drift, rec["drift_e8"]); sims[rule][ft].append(rec)
        b_rec = sims["BASE_CURRENT"]["FILL_BASE"][idx]
        if b_rec["bd3_eligible_12h_sat"]:
            force2_base[idx] = _replay_from_trace(tr, t_sz, _PLACEBO_RULE, ("FILL_BASE",), fam)["FILL_BASE"]["net_e8"] - b_rec["net_e8"]
    grid: dict[str, Any] = {r: {ft: {} for ft in FILL_TIERS} for r in BD_RULES}
    hourly_mem: dict[str, Any] = {r: {ft: {} for ft in FILL_TIERS} for r in BD_RULES}
    sym_mem: dict[str, Any] = {r: {ft: {} for ft in FILL_TIERS} for r in BD_RULES}
    all_manski_ok = all_ft_mono = True
    for rule in BD_RULES:
        for ft in FILL_TIERS:
            r_list, b_list, f4_list = sims[rule][ft], sims["BASE_CURRENT"][ft], sims["BASE_FLAT_4BP"][ft]
            for v in view_names:
                idxs = views_in.get(v, []); n_pos = len(idxs)
                tot_n = tot_b = tot_f4 = mp = mb = mo = dmp = dmo = d_px = d_fn = d_fe = d_h = d_sat = cl_c = op_c = nz_c = rz_c = b3_c = 0
                h_vec, s_map = [0] * n_hours, {}
                for i in idxs:
                    p, r, b, f4 = positions[i], r_list[i], b_list[i], f4_list[i]; d_n = r["net_e8"] - b["net_e8"]
                    tot_n += r["net_e8"]; tot_b += b["net_e8"]; tot_f4 += f4["net_e8"]
                    mp += r["manski_pess_e8"]; mb += r["base_eof_mtm_e8"]; mo += r["manski_opt_e8"]
                    dp_i, do_i = _delta_manski_pos(r, b); dmp += dp_i; dmo += do_i
                    d_px += r["gross_e8"] - b["gross_e8"]; d_fn += r["funding_e8"] - b["funding_e8"]
                    d_fe += (r["fee_in_e8"] + r["fee_out_e8"]) - (b["fee_in_e8"] + b["fee_out_e8"])
                    d_h += r["hold_ns"] - b["hold_ns"]; d_sat += r["sat_hold_ns"] - b["sat_hold_ns"]
                    if r["is_open"]: op_c += 1; nz_c += int(not b["is_open"])
                    else: cl_c += 1; rz_c += int(b["is_open"])
                    b3_c += int(r["bd3_triggered"])
                    h_vec[min(n_hours - 1, max(0, (int(p["end_ts_ns"]) - start_ts) // HOUR_NS))] += d_n
                    sm = str(p["symbol"]); s_map[sm] = s_map.get(sm, 0) + d_n
                d_b, d_f4 = tot_n - tot_b, tot_n - tot_f4
                max_drift = max(max_drift, abs(d_b - (d_px - d_fe - d_fn)))
                mono_m = bool(mp <= mb <= mo and dmp <= d_b <= dmo); all_manski_ok = all_manski_ok and mono_m
                grid[rule][ft][v] = {
                    "n_positions": n_pos, "total_net_e8": tot_n, "total_net_usd": usd_e8(tot_n), "delta_vs_base_e8": d_b,
                    "delta_vs_base_usd": usd_e8(d_b), "delta_vs_flat4_e8": d_f4, "delta_vs_flat4_usd": usd_e8(d_f4),
                    "manski_pess_e8": mp, "base_eof_mtm_e8": mb, "manski_opt_e8": mo, "manski_pess_usd": usd_e8(mp),
                    "base_eof_mtm_usd": usd_e8(mb), "manski_opt_usd": usd_e8(mo), "delta_manski_pess_usd": usd_e8(dmp),
                    "delta_manski_opt_usd": usd_e8(dmo), "monotonic_manski": mono_m, "delta_price_pnl_e8": d_px,
                    "delta_funding_e8": d_fn, "delta_fees_e8": d_fe, "delta_hold_time_h": _r(d_h / HOUR_NS),
                    "bc01_slot_hours_delta": _r(d_sat / HOUR_NS), "fill_rate_pct": _r(100.0 * cl_c / n_pos) if n_pos else 0.0,
                    "closed_cnt": cl_c, "open_eof_cnt": op_c, "new_zombies_created_cnt": nz_c, "rescued_zombies_cnt": rz_c, "bd3_triggered_cnt": b3_c,
                }
                hourly_mem[rule][ft][v], sym_mem[rule][ft][v] = h_vec, s_map
    tier_diag: dict[str, Any] = {r: {} for r in BD_RULES}
    for rule in BD_RULES:
        for v in view_names:
            co, cb, cp = grid[rule]["FILL_OPT"][v], grid[rule]["FILL_BASE"][v], grid[rule]["FILL_PESS"][v]
            mft = bool(cp["total_net_e8"] <= cb["total_net_e8"] <= co["total_net_e8"] and cp["fill_rate_pct"] <= cb["fill_rate_pct"] <= co["fill_rate_pct"])
            all_ft_mono = all_ft_mono and mft
            tier_diag[rule][v] = {
                "maker_queue_illusion": bool(co["delta_vs_base_e8"] > 0 and (cb["delta_vs_base_e8"] <= 0 or cp["delta_vs_base_e8"] <= 0)),
                "monotonic_fill_tiers": mft, "delta_opt_usd": co["delta_vs_base_usd"], "delta_base_usd": cb["delta_vs_base_usd"], "delta_pess_usd": cp["delta_vs_base_usd"],
            }
    b3_b, base_b, g_ctrl = sims["BD3_NEARMISS_TIEBREAK"]["FILL_BASE"], sims["BASE_CURRENT"]["FILL_BASE"], grid["CTRL_SCAR_MINUS2BP"]["FILL_BASE"]
    placebo_pools = {v: {"eligible_deltas_e8": [force2_base[i] for i in views_in.get(v, []) if i in force2_base],
                         "treated_cnt": sum(1 for i in views_in.get(v, []) if b3_b[i]["bd3_triggered"]),
                         "obs_delta_e8": sum(b3_b[i]["net_e8"] - base_b[i]["net_e8"] for i in views_in.get(v, []))} for v in view_names}
    return {
        "schema_tag": "breakeven_decay_sim_v1", "epistemic_tag": "[COUNTERFACTUAL_CAUSAL_1M]", "rules": list(BD_RULES),
        "fill_tiers": list(FILL_TIERS), "views": list(view_names), "zero_lookahead": True, "global_max_abs_drift_e8": max_drift,
        "sanity_scar_lock_reproduced": bool(g_ctrl["M3M5_ALL"]["delta_vs_base_e8"] < 0 and g_ctrl["dedup_physical"]["delta_vs_base_e8"] < 0),
        "all_manski_monotonic": all_manski_ok, "all_fill_tiers_monotonic": all_ft_mono,
        "parity_calibration": _build_parity_cal(positions, sims["BASE_CURRENT"]),
        "bd2_attribution": _build_bd2_attr(positions, views_in, base_b, sims["BD2_TWO_STEP_ASYM"]["FILL_BASE"]),
        "grid": grid, "tier_diagnostics": tier_diag,
        "_in_memory": {"n_hours": n_hours, "hourly_delta_e8": hourly_mem, "symbol_delta_e8": sym_mem, "bd3_placebo_pools": placebo_pools},
    }
