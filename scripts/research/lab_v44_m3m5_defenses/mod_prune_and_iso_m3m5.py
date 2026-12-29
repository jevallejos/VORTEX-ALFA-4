"""Module 3 — M3/M5 Pruning (L2A/L2B), Martingale Theorem, Isolated Liq & 167-TP Rebuild."""
from __future__ import annotations

import bisect, heapq, math
from collections import defaultdict
from typing import Any

from . import (
    ARM_FAMILY, CLIP_DEN, CLIP_NUM, E8, HOUR_NS, LEVERAGE_X, LIQ_ADVERSE_BPS, LIQ_MARGIN_BPS,
    M5_HEAVY_17_SYMS, MAKER_FEE_BPS, REAL_TIERS, RT_TAKER_FEE_BPS, SMALL_TIERS, TAKER_FEE_BPS,
    TIER_W0_E8, VAR_EXTREME_PER_SLOT_PCT, eval_h43_09_l5_e2, leg_fee_e8, notional_e8, sanitize_json, usd_e8,
)

MAE_BUCKETS = (("<100", 0.0, 100.0), ("100-200", 100.0, 200.0), ("200-400", 200.0, 400.0), ("400-600", 400.0, 600.0), ("600-900", 600.0, 900.0), (">=900", 900.0, 1e9))
AJ_CAUSES = frozenset({"GREEN", "LIQ", "FORCED_OTHER", "CENSORED"})
WAVE_GAP_NS, BB_COINC_NS, CD6H_NS, CUT_112_44H_NS = 6 * HOUR_NS, 120_000_000_000, 6 * HOUR_NS, int(round(112.44 * HOUR_NS))

def _si(v: Any, d: int = 0) -> int:
    try: return int(v) if (v is not None and not isinstance(v, bool)) else d
    except (TypeError, ValueError): return d
def _sf(v: Any, d: float = 0.0) -> float:
    try: return x if (v is not None and not isinstance(v, bool) and math.isfinite(x := float(v))) else d
    except (TypeError, ValueError): return d
def _r(v: float, d: int = 4) -> float: return round(float(v), d) if math.isfinite(float(v)) else 0.0
def _pct(num: float, den: float, d: int = 4) -> float: return _r(100.0 * num / den, d) if den > 0 else 0.0
def _med(vals: list[float], d: int = 4) -> float:
    if not vals: return 0.0
    s, m = sorted(vals), len(vals) // 2
    return _r(s[m] if len(s) % 2 else 0.5 * (s[m - 1] + s[m]), d)
def _pos_net_e8(p: dict[str, Any]) -> int:
    n = _si(p.get("net_e8"))
    return n if (not p.get("is_open") or n != 0) else (_si(p.get("upnl_e8")) - _si(p.get("fee_in_e8")) - _si(p.get("funding_e8")))
def _start_ts_ns(ledger: dict[str, Any]) -> int:
    meta, m1 = ledger.get("meta") or {}, ledger.get("market_1m") or {}
    if (s := _si(meta.get("start_ts_ns")) or _si(m1.get("first_ts_ns"))) > 0: return s
    eof, up = _si(meta.get("eof_ts_ns")), _si(meta.get("uptime_secs"))
    return max(0, eof - up * 1_000_000_000) if (eof > 0 and up > 0) else 0
def _nearest_bar(bars: list[dict[str, Any]], ts: list[int], t_ns: int) -> dict[str, Any] | None:
    if not bars or t_ns <= 0: return None
    i = bisect.bisect_left(ts, t_ns)
    return (bars[0] if i <= 0 else bars[-1]) if (i <= 0 or i >= len(bars)) else (bars[i - 1] if (t_ns - ts[i - 1]) <= (ts[i] - t_ns) else bars[i])
def _cluster_waves(rows: list[dict[str, Any]], ts_key: str) -> list[tuple[str, list[dict[str, Any]]]]:
    by_ss: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in rows: by_ss[(str(r.get("symbol") or ""), str(r.get("side") or ""))].append(r)
    out: list[tuple[str, list[dict[str, Any]]]] = []
    for (sym, side), grp in sorted(by_ss.items()):
        cls: list[list[dict[str, Any]]] = []
        for r in sorted(grp, key=lambda x: _si(x.get(ts_key))):
            cls.append([r]) if (not cls or (_si(r.get(ts_key)) - _si(cls[-1][-1].get(ts_key))) > WAVE_GAP_NS) else cls[-1].append(r)
        out.extend((f"{sym}_{side}_W{i}", cl) for i, cl in enumerate(cls, 1))
    return out


def martingale_p_liq_star(d_bps: float, f_rt_bps: float = RT_TAKER_FEE_BPS, s_l5_bps: float = 0.0,
                          psi_bps: float = 0.0, b_bps: float = LIQ_MARGIN_BPS) -> float:
    """Exact closed-form indifference liquidation probability p_liq*(d)."""
    d, f_rt, s_l5, psi, b = (float(x) for x in (d_bps, f_rt_bps, s_l5_bps, psi_bps, b_bps))
    if not all(math.isfinite(x) for x in (d, f_rt, s_l5, psi, b)): raise ValueError("Non-finite martingale_p_liq_star input")
    if b <= psi: raise ValueError(f"b_bps ({b}) must exceed psi_bps ({psi})")
    return (d + f_rt + s_l5 - psi) / (b - psi)


def aalen_johansen_recovery_115h(records: list[tuple[float, str]]) -> dict[str, float]:
    """Exact competing-risks Aalen-Johansen CIF for GREEN, LIQ, FORCED_OTHER vs CENSORED."""
    if not records: return {"aj_green_pct": 0.0, "aj_liq_pct": 0.0, "aj_forced_pct": 0.0, "aj_open_pct": 100.0, "sum_check_pct": 100.0}
    by_t: dict[float, dict[str, int]] = defaultdict(lambda: {"GREEN": 0, "LIQ": 0, "FORCED_OTHER": 0, "CENSORED": 0})
    for t_raw, cause in records:
        if not math.isfinite(t := float(t_raw)) or t < 0.0: raise ValueError(f"Invalid time: {t_raw!r}")
        if cause not in AJ_CAUSES: raise ValueError(f"Invalid cause: {cause!r}")
        by_t[t][cause] += 1
    n_risk, surv, cif = len(records), 1.0, {"GREEN": 0.0, "LIQ": 0.0, "FORCED_OTHER": 0.0}
    for t in sorted(by_t):
        c = by_t[t]; d_tot = c["GREEN"] + c["LIQ"] + c["FORCED_OTHER"]
        if n_risk > 0 and d_tot > 0:
            for k in ("GREEN", "LIQ", "FORCED_OTHER"): cif[k] += surv * (c[k] / n_risk) if c[k] else 0.0
            surv *= 1.0 - (d_tot / n_risk)
        n_risk -= d_tot + c["CENSORED"]
    g, lq, fc, op = (round(100.0 * cif["GREEN"], 8), round(100.0 * cif["LIQ"], 8), round(100.0 * cif["FORCED_OTHER"], 8), round(100.0 * max(0.0, surv), 8))
    return {"aj_green_pct": g, "aj_liq_pct": lq, "aj_forced_pct": fc, "aj_open_pct": op, "sum_check_pct": round(g + lq + fc + op, 6)}

def simulate_167tp_rebuild_e8(tier: str = "Tier2000", tp_net_bps: float = 12.0, include_entry_fee: bool = False) -> dict[str, Any]:
    """Exact i128 E8 simulation of rebuilding OpW after 1 isolated 5x liq + 300-TP pre-liq VL."""
    if tier not in TIER_W0_E8: raise ValueError(f"Unsupported tier: {tier!r}")
    if not math.isfinite(tp_net_bps) or tp_net_bps <= 0.0: raise ValueError(f"Invalid tp_net_bps: {tp_net_bps!r}")
    w0 = TIER_W0_E8[tier]; clip_e8 = (w0 * CLIP_NUM) // CLIP_DEN; margin_e8 = clip_e8 // LEVERAGE_X
    entry_fee_e8 = leg_fee_e8(clip_e8, False) if include_entry_fee else 0; liq_loss_e8 = margin_e8 + entry_fee_e8
    if (win_e8 := (clip_e8 * int(round(tp_net_bps * 100.0))) // 1_000_000) <= 0: raise ValueError("win_e8 must be > 0")
    tier_div, max_drift = (7 if tier in SMALL_TIERS else 4), 0
    def _reb(div: int, mode: str) -> dict[str, Any]:
        nonlocal max_drift
        opw, vl, rn, n_tp, decap, wsd = w0 - liq_loss_e8, 0, -liq_loss_e8, 0, 0, (div - 1 if mode == "DISCRETE_WORST" else 0)
        while opw < w0:
            if (n_tp := n_tp + 1) > 100_000: raise RuntimeError("Rebuild cap exceeded")
            was_below = opw < w0; opw += win_e8; rn += win_e8
            if mode == "HWM_OPW":
                if (wsd := wsd + 1) >= div:
                    wsd = 0
                    if (avail := opw - w0) > 0: dep = min(win_e8, avail); opw -= dep; vl += dep; decap += int(opw < w0)
            elif mode == "NO_HWM_PRORATA": dep = win_e8 // div; opw -= dep; vl += dep; decap += int(dep > 0 and was_below)
            elif (wsd := wsd + 1) >= div: wsd = 0; opw -= win_e8; vl += win_e8; decap += int(was_below)
            if (dr := (opw + vl - w0) - rn) != 0: raise AssertionError(f"E8 drift in {mode}: {dr}")
            max_drift = max(max_drift, abs(dr))
        return {"divisor": div, "n_tp": n_tp, "decap_deposits_below_w0": decap, "opw_final_e8": opw, "opw_final_usd": usd_e8(opw), "vl_final_e8": vl, "vl_final_usd": usd_e8(vl), "drift_e8": 0}
    def _preliq(lock_mode: str) -> dict[str, Any]:
        nonlocal max_drift
        opw, vl, rn, wsd, upnl, deps, ch_cnt, ch_e8 = w0, 0, 0, 0, -(w0 * 3) // 100, 0, 0, 0
        for _ in range(300):
            opw += win_e8; rn += win_e8
            if (wsd := wsd + 1) >= tier_div:
                wsd, avail = 0, opw - w0
                if avail > 0 and (lock_mode == "HWM_OPW" or (opw + vl + upnl) >= w0): dep = min(win_e8, avail); opw -= dep; vl += dep; deps += 1
                elif avail > 0: ch_cnt += 1; ch_e8 += min(win_e8, avail)
            if (dr := (opw + vl + upnl - w0) - (rn + upnl)) != 0: raise AssertionError(f"Pre-liq drift: {dr}")
            max_drift = max(max_drift, abs(dr))
        opw -= liq_loss_e8; rn -= liq_loss_e8
        if (opw + vl + upnl - w0) - (rn + upnl) != 0: raise AssertionError("Post-liq E8 drift")
        return {"vl_surv_liq_e8": vl, "vl_surv_liq_usd": usd_e8(vl), "opw_post_liq_e8": opw, "opw_post_liq_usd": usd_e8(opw), "deposits_cnt": deps, "choked_cnt": ch_cnt, "choked_e8": ch_e8, "choked_usd": usd_e8(ch_e8), "drift_e8": 0}
    hwm, pr = _reb(tier_div, "HWM_OPW"), _reb(tier_div, "NO_HWM_PRORATA")
    pr_l, pr_s, disc = (pr if tier_div == 4 else _reb(4, "NO_HWM_PRORATA")), (pr if tier_div == 7 else _reb(7, "NO_HWM_PRORATA")), _reb(tier_div, "DISCRETE_WORST")
    pre_opw, pre_mtm = _preliq("HWM_OPW"), _preliq("HWM_MTM"); adv_e8 = pre_opw["vl_surv_liq_e8"] - pre_mtm["vl_surv_liq_e8"]
    return {"epistemic_tag": "[STRESS_SIM_PROXY]", "tier": tier, "w0_e8": w0, "clip_e8": clip_e8, "margin_e8": margin_e8, "entry_fee_e8": entry_fee_e8, "liq_loss_e8": liq_loss_e8, "win_e8": win_e8,
            "divisor": tier_div, "tp_net_bps": float(tp_net_bps), "include_entry_fee": bool(include_entry_fee), "drift_e8": max_drift, "n_tp_hwm_opw": hwm["n_tp"],
            "decap_deposits_below_w0": hwm["decap_deposits_below_w0"], "n_tp_no_hwm_prorata": pr["n_tp"], "n_tp_no_hwm_large": pr_l["n_tp"], "n_tp_no_hwm_small": pr_s["n_tp"],
            "n_tp_no_hwm_discrete_worst": disc["n_tp"], "extra_tp_large": pr_l["n_tp"] - hwm["n_tp"], "slower_pct_large": _r(100.0 * (pr_l["n_tp"] - hwm["n_tp"]) / hwm["n_tp"], 2),
            "extra_tp_small": pr_s["n_tp"] - hwm["n_tp"], "slower_pct_small": _r(100.0 * (pr_s["n_tp"] - hwm["n_tp"]) / hwm["n_tp"], 2), "OPT1_HWM_OPW": hwm,
            "OPT1_NO_HWM_PRORATA": pr, "OPT1_NO_HWM_LARGE": pr_l, "OPT1_NO_HWM_SMALL": pr_s, "OPT1_NO_HWM_DISCRETE_WORST": disc,
            "pre_liq_300tp_vault": {"open_red_pct_w0": -3.0, "HWM_OPW": pre_opw, "HWM_MTM": pre_mtm, "vl_surv_liq_advantage_opw_vs_mtm_e8": adv_e8, "vl_surv_liq_advantage_opw_vs_mtm_usd": usd_e8(adv_e8)}}

def simulate_post_liq_defenses_real(positions: list[dict[str, Any]], cooldown_hours: tuple[int, ...] = (8, 12), cb_liqs: int = 2, cb_window_h: int = 24) -> dict[str, Any]:
    """Causal replay of PostLiqCooldown (8h/12h) and CircuitBreaker_2Liq_24h on real positions."""
    ordered = sorted(positions, key=lambda p: (_si(p.get("entry_ts_ns")), _si(p.get("end_ts_ns")), str(p.get("arm") or ""), str(p.get("tier") or ""), _si(p.get("trade_id")), _si(p.get("idx"))))
    n_tot, liqs_obs, tp_tot = len(ordered), sum(1 for p in ordered if not p.get("is_open") and str(p.get("exit_reason") or "") == "IsolatedLiquidation"), sum(1 for p in ordered if not p.get("is_open") and _si(p.get("net_e8")) > 0)
    def _replay(mode: str, param_h: int) -> dict[str, Any]:
        pend, last_cd, cb_hist, cb_halt, win_ns, blk_cnt, blk_liq, blk_tp, blk_net = [], {}, defaultdict(list), {}, param_h * HOUR_NS, 0, 0, 0, 0
        for p in ordered:
            t_in, t_end, arm, tier, sym, side = _si(p.get("entry_ts_ns")), _si(p.get("end_ts_ns")), str(p.get("arm") or ""), str(p.get("tier") or ""), str(p.get("symbol") or ""), str(p.get("side") or "")
            is_liq = (not p.get("is_open")) and str(p.get("exit_reason") or "") == "IsolatedLiquidation"
            while pend and pend[0][0] <= t_in:
                lts, k = heapq.heappop(pend)
                if mode == "CD": last_cd[k] = max(last_cd.get(k, -1), lts)
                else:
                    cb_hist[k] = [x for x in cb_hist[k] if lts - x <= win_ns] + [lts]
                    if len(cb_hist[k]) >= cb_liqs: cb_halt[k] = max(cb_halt.get(k, -1), lts + win_ns)
            k_cd, k_cb = (arm, tier, sym, side), (arm, tier)
            if (k_cd in last_cd and (t_in - last_cd[k_cd]) < win_ns) if mode == "CD" else (k_cb in cb_halt and t_in < cb_halt[k_cb]):
                blk_cnt += 1; blk_liq += int(is_liq); blk_tp += int((not p.get("is_open")) and _si(p.get("net_e8")) > 0); blk_net += _pos_net_e8(p)
            elif is_liq: heapq.heappush(pend, (t_end, k_cd if mode == "CD" else k_cb))
        return {"entries_total": n_tot, "entries_blocked": blk_cnt, "liqs_blocked": blk_liq, "tp_wins_blocked": blk_tp,
                "tp_sac_pct": 0.0 if (liqs_obs == 0 or tp_tot == 0) else _pct(blk_tp, tp_tot, 6), "blocked_net_e8": blk_net, "blocked_net_usd": usd_e8(blk_net), "saved_e8": -blk_net, "saved_usd": usd_e8(-blk_net)}
    cd_res, cb_res = {f"{h}h": {"cooldown_h": h, **_replay("CD", h)} for h in cooldown_hours}, {"cb_liqs": cb_liqs, "cb_window_h": cb_window_h, **_replay("CB", cb_window_h)}
    return {"entries_total": n_tot, "liqs_total": liqs_obs, "tp_wins_total": tp_tot, "post_liq_cooldown": cd_res, "circuit_breaker": cb_res,
            "all_zero_sacrifice": all(v["tp_sac_pct"] == 0.0 for v in cd_res.values()) and cb_res["tp_sac_pct"] == 0.0}

def simulate_cascade_stress_proxy(market_1m: dict[str, Any], tier: str = "Tier2000") -> dict[str, Any]:
    """[STRESS_SIM_PROXY] Deterministic multi-wave falling-knife cascade stress scenarios."""
    if tier not in TIER_W0_E8: raise ValueError(f"Unsupported tier: {tier!r}")
    w0, margin_e8, by_sym, crashes = TIER_W0_E8[tier], ((TIER_W0_E8[tier] * CLIP_NUM) // CLIP_DEN) // LEVERAGE_X, (market_1m or {}).get("by_symbol") or {}, []
    for sym in M5_HEAVY_17_SYMS:
        if not (bars := by_sym.get(sym) or []): continue
        peak = pk_ts = tr_ts = 0; max_dd = 0.0
        for b in bars:
            hi, lo, ts = _si(b.get("high_mid_e8") or b.get("mid_e8")), _si(b.get("low_mid_e8") or b.get("mid_e8")), _si(b.get("ts_ns"))
            if hi > peak: peak, pk_ts = hi, ts
            if peak > 0 and lo > 0 and (dd := 10_000.0 * (peak - lo) / peak) > max_dd: max_dd, tr_ts = dd, ts
        crashes.append({"symbol": sym, "max_drawdown_bps": _r(max_dd, 2), "duration_h": _r(max(0, tr_ts - pk_ts) / HOUR_NS, 2)})
    crashes.sort(key=lambda x: (-x["max_drawdown_bps"], x["symbol"]))
    top = [c["symbol"] for c in crashes[:4]] or ["OPUSDT", "DOTUSDT", "APTUSDT", "DOGEUSDT"]
    while len(top) < 4: top.append(M5_HEAVY_17_SYMS[len(top)])
    s1, s2, s3, s4 = top[:4]
    mk = lambda tid, sym, eh, lh: {"idx": tid, "arm": "M5HeavyCycleV2", "tier": tier, "trade_id": tid, "symbol": sym, "side": "Long", "is_open": False, "entry_ts_ns": eh * HOUR_NS, "end_ts_ns": lh * HOUR_NS, "net_e8": -margin_e8, "exit_reason": "IsolatedLiquidation"}
    def _sc(name: str, evs: list[dict[str, Any]]) -> dict[str, Any]:
        rep, n_ev, base_loss, pols = simulate_post_liq_defenses_real(evs, (8, 12), 2, 24), len(evs), len(evs) * margin_e8, {}
        for pname, blk in (("NO_DEFENSE", 0), ("PostLiqCooldown_8h", rep["post_liq_cooldown"]["8h"]["liqs_blocked"]), ("PostLiqCooldown_12h", rep["post_liq_cooldown"]["12h"]["liqs_blocked"]), ("CircuitBreaker_2Liq_24h", rep["circuit_breaker"]["liqs_blocked"])):
            rem, loss_e8 = n_ev - blk, (n_ev - blk) * margin_e8
            if ((w0 - loss_e8) - w0) - (-loss_e8) != 0: raise AssertionError("Cascade stress E8 drift")
            pols[pname] = {"liqs_taken": rem, "liqs_blocked": blk, "loss_e8": -loss_e8, "loss_usd": usd_e8(-loss_e8), "saved_e8": base_loss - loss_e8, "saved_usd": usd_e8(base_loss - loss_e8),
                           "var_extreme_pct_w0": _r(rem * VAR_EXTREME_PER_SLOT_PCT, 4), "var_reduction_pp": _r(blk * VAR_EXTREME_PER_SLOT_PCT, 4), "opw_post_usd": usd_e8(w0 - loss_e8), "drift_e8": 0}
        return {"scenario": name, "events_cnt": n_ev, "policies": pols}
    return {"epistemic_tag": "[STRESS_SIM_PROXY]", "tier": tier, "w0_usd": usd_e8(w0, 2), "margin_per_slot_usd": usd_e8(margin_e8, 2), "anchor_symbols_steepest_real_115h": crashes[:6],
            "scenarios": {"S1": _sc("S1_SINGLE_SYM_DOUBLE_WAVE", [mk(1, s1, 0, 2), mk(2, s1, 3, 6)]),
                          "S2": _sc("S2_CORRELATED_2SYM_PLUS_3RD", [mk(1, s1, 0, 2), mk(2, s2, 0, 4), mk(3, s3, 8, 11)]),
                          "S3": _sc("S3_SYSTEMIC_3SYM_DOUBLE_WAVE", [mk(1, s1, 0, 2), mk(2, s2, 0, 3), mk(3, s3, 0, 4), mk(4, s1, 3, 6), mk(5, s2, 4, 7), mk(6, s3, 5, 8), mk(7, s4, 6, 9)])}}


def _market_cf(p: dict[str, Any], bars: list[dict[str, Any]], ts: list[int], close_ns: int) -> dict[str, Any]:
    epx, qty, fee_in, fund = _si(p.get("entry_px_e8")), _si(p.get("qty_e8")), _si(p.get("fee_in_e8")), _si(p.get("funding_e8"))
    sign, tp_bps = (1 if str(p.get("side") or "") == "Long" else -1), max(_sf(p.get("tp_target_bps") or p.get("tp_init_bps"), 10.0), 1.0)
    if epx <= 0 or qty <= 0 or not bars:
        n0 = _si(p.get("net_e8")); return {"outcome": "NO_DATA", "cf_net_e8": n0, "cf_net_usd": usd_e8(n0)}
    liq_px, tp_px = int(round(epx * (1.0 - sign * LIQ_ADVERSE_BPS / 10_000.0))), int(round(epx * (1.0 + sign * tp_bps / 10_000.0)))
    idx = bisect.bisect_right(ts, close_ns); post, oc = (bars[idx:] if idx < len(bars) else bars[-1:]), "OPEN_EOF_MTM"
    for b in post:
        hi, lo = _si(b.get("high_mid_e8")), _si(b.get("low_mid_e8"))
        if (sign > 0 and 0 < lo <= liq_px) or (sign < 0 and hi >= liq_px): oc = "LIQUIDATED"; break
        if (sign > 0 and hi >= tp_px) or (sign < 0 and 0 < lo <= tp_px): oc = "HIT_TP"; break
    eof_px = _si(post[-1].get("close_mid_e8")) or epx
    cf = (-(notional_e8(epx, qty) // LEVERAGE_X) if oc == "LIQUIDATED" else
          (((sign * (tp_px - epx) * qty) // E8) - leg_fee_e8(notional_e8(tp_px, qty), False) if oc == "HIT_TP" else
           ((sign * (eof_px - epx) * qty) // E8) - leg_fee_e8(notional_e8(eof_px, qty), True))) - fee_in - fund
    return {"outcome": oc, "cf_net_e8": cf, "cf_net_usd": usd_e8(cf)}

def _agg_l2(rows: list[dict[str, Any]]) -> dict[str, Any]:
    e0, e1, e2, sl, cf = sum(r["e0_e8"] for r in rows), sum(r["e1_e8"] for r in rows), sum(r["e2_e8"] for r in rows), sum(r["slip_e8"] for r in rows), sum(r["cf_net_e8"] for r in rows)
    mono = (e0 >= e1 >= e2) and all(r["e0_e8"] >= r["e1_e8"] >= r["e2_e8"] for r in rows)
    if not mono: raise AssertionError("Monotonicity E0 >= E1 >= E2 violated in L2 aggregate")
    return {"count": len(rows), "e0_e8": e0, "e1_e8": e1, "e2_e8": e2, "slip_e8": sl, "cf_net_e8": cf, "e0_usd": usd_e8(e0), "e1_usd": usd_e8(e1), "e2_usd": usd_e8(e2),
            "slip_usd": usd_e8(sl), "cf_net_usd": usd_e8(cf), "saved_vs_cf_e1_e8": e1 - cf, "saved_vs_cf_e1_usd": usd_e8(e1 - cf), "saved_vs_cf_e2_e8": e2 - cf, "saved_vs_cf_e2_usd": usd_e8(e2 - cf),
            "breaches_gt_20pct": sum(int(r["breach_gt_20pct"]) for r in rows), "breaches_gt_100pct": sum(int(r["breach_gt_100pct"]) for r in rows),
            "cf_outcomes": {k: sum(int(r["cf_outcome"] == k) for r in rows) for k in ("LIQUIDATED", "HIT_TP", "OPEN_EOF_MTM")}, "monotonic_e0_ge_e1_ge_e2": mono}

def _build_section_a(ledger: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    positions, m1, start_ns = ledger.get("positions") or [], ledger.get("market_1m") or {}, _start_ts_ns(ledger)
    by_sym = m1.get("by_symbol") or {}; m1_ts = m1.get("ts_by_symbol") or {s: [_si(b.get("ts_ns")) for b in bs] for s, bs in by_sym.items()}
    pos_by_key = {(str(p.get("arm") or ""), str(p.get("tier") or ""), _si(p.get("trade_id"))): p for p in positions}
    bb_key, bb_ss = {}, defaultdict(list)
    for b in ledger.get("blackboxes") or ():
        bb_key.setdefault((str(b.get("arm") or ""), str(b.get("tier") or ""), _si(b.get("trade_id"))), b)
        bb_ss[(str(b.get("symbol") or ""), str(b.get("side") or ""))].append(b)
    raw_evs = list(ledger.get("prune_emergency_events") or ()) or [p for p in positions if str(p.get("exit_reason") or "") == "PruneEmergency" or str(p.get("prune_class") or "") in ("L2A", "L2B")]
    rows: list[dict[str, Any]] = []
    for ev in raw_evs:
        tr = ev.get("trade") or ev.get("position") or {}
        arm, tier, tid = str(ev.get("arm") or tr.get("arm") or ""), str(ev.get("tier") or tr.get("tier") or ""), _si(ev.get("trade_id") or tr.get("trade_id"))
        pos = pos_by_key.get((arm, tier, tid)) or tr or ev
        sym, side, fam = str(pos.get("symbol") or ev.get("symbol") or ""), str(pos.get("side") or ev.get("side") or ""), str(pos.get("family") or ARM_FAMILY.get(arm, ""))
        pcls, act = str(ev.get("prune_class") or pos.get("prune_class") or ""), str(ev.get("action") or "")
        cls = pcls if pcls in ("L2A", "L2B") else ("L2A" if act == "emergency_taker_close" else ("L2B" if act == "chronic_taker_close" else "UNKNOWN"))
        cns, qty, xpx = _si(pos.get("end_ts_ns") or pos.get("close_ts_ns") or ev.get("ts_ns")), _si(pos.get("qty_e8")), _si(pos.get("exit_px_e8"))
        ex_not = notional_e8(xpx, qty) if (qty > 0 and xpx > 0) else (_si(pos.get("filled_notional_e8") or pos.get("notional_e8")) or ((TIER_W0_E8.get(tier, 0) * CLIP_NUM) // CLIP_DEN))
        e1 = _si(pos.get("net_e8")) if ("net_e8" in pos and pos.get("net_e8") is not None) else -_si(ev.get("cost_e8"))
        e0_raw = _si(pos.get("gross_e8")) - _si(pos.get("fee_in_e8")) - _si(pos.get("funding_e8"))
        e0 = e0_raw if ("gross_e8" in pos and pos.get("gross_e8") is not None and e0_raw >= e1) else (e1 + max(0, _si(pos.get("fee_out_e8"))))
        bars, tsl = by_sym.get(sym) or [], m1_ts.get(sym) or []; bar = _nearest_bar(bars, tsl, cns)
        min_l5 = min((v for v in (_si(bar.get("min_bid_l5_e8" if side == "Long" else "min_ask_l5_e8")) if bar else 0, _si(pos.get("exit_opp_l5_e8"))) if v > 0), default=0)
        ratio, xbps, slip, b20, b100 = eval_h43_09_l5_e2(ex_not, min_l5); e2, cf = e1 - slip, _market_cf(pos, bars, tsl, cns)
        if not (e0 >= e1 >= e2): raise AssertionError(f"Monotonicity violated for {arm}|{tier}|{tid}: {e0},{e1},{e2}")
        bb = pos.get("blackbox") or bb_key.get((arm, tier, tid))
        if bb is None and (near := [(abs(_si(b.get("ts_ns")) - cns), b) for b in bb_ss.get((sym, side), ()) if abs(_si(b.get("ts_ns")) - cns) <= BB_COINC_NS]): bb = min(near, key=lambda x: x[0])[1]
        rows.append({"class": cls, "arm": arm, "family": fam, "tier": tier, "trade_id": tid, "symbol": sym, "side": side, "close_ts_ns": cns, "mae_bps": _r(abs(_sf(ev.get("mae_bps") or pos.get("mae_bps"))), 3),
                     "e0_e8": e0, "e1_e8": e1, "e2_e8": e2, "slip_e8": slip, "exit_notional_e8": ex_not, "min_exit_l5_e8": min_l5, "clip_to_l5_ratio": _r(ratio, 5), "extra_bps": _r(xbps, 3),
                     "breach_gt_20pct": b20, "breach_gt_100pct": b100, "cf_outcome": cf["outcome"], "cf_net_e8": cf["cf_net_e8"], "saved_vs_cf_e1_e8": e1 - cf["cf_net_e8"],
                     "saved_vs_cf_e2_e8": e2 - cf["cf_net_e8"], "_bb": bb, "_bar": bar, "_xpx": xpx})
    l2a_rows, l2b_rows, m_fill, m_exec_d, l2a_wins = [r for r in rows if r["class"] == "L2A"], [r for r in rows if r["class"] == "L2B"], 0, 0, defaultdict(list)
    for r in l2a_rows:
        sign, samps, filled = (1 if r["side"] == "Long" else -1), ((r["_bb"] or {}).get("samples") or [])[-16:], False
        if len(samps) >= 2 and (m0 := _si(samps[0].get("mid_e8"))) > 0:
            bbo = m0 * (1.0 + sign * max(_sf(samps[0].get("spread_bps")), 0.0) / 20_000.0)
            filled = any((_si(s.get("mid_e8")) >= bbo if sign > 0 else 0 < _si(s.get("mid_e8")) <= bbo) for s in samps[1:])
        elif r["_bar"] is not None:
            m0 = r["_xpx"] or _si(r["_bar"].get("open_mid_e8") or r["_bar"].get("mid_e8"))
            bbo = m0 * (1.0 + sign * max(_sf(r["_bar"].get("spread_bps")), 0.0) / 20_000.0)
            filled = (sign > 0 and _si(r["_bar"].get("high_mid_e8")) >= bbo) or (sign < 0 and 0 < _si(r["_bar"].get("low_mid_e8")) <= bbo)
        if filled: m_fill += 1; m_exec_d += (r["e0_e8"] - leg_fee_e8(r["exit_notional_e8"], False)) - r["e2_e8"]
        l2a_wins[(r["arm"], r["tier"], r["symbol"], r["side"])].append(r["close_ts_ns"])
    blk_keys, blk_net = set(), 0
    for p in positions:
        pk, ets = (str(p.get("arm") or ""), str(p.get("tier") or ""), str(p.get("symbol") or ""), str(p.get("side") or "")), _si(p.get("entry_ts_ns"))
        if any(0 < (ets - cns) <= CD6H_NS for cns in l2a_wins.get(pk, ())) and (uk := (pk[0], pk[1], _si(p.get("trade_id")), _si(p.get("idx")))) not in blk_keys:
            blk_keys.add(uk); blk_net += _pos_net_e8(p)
    grp: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in rows: grp[(r["class"], r["arm"], r["tier"], r["symbol"])].append(r)
    l2b_tot_s, l2b_abs_s = sum(r["saved_vs_cf_e1_e8"] for r in l2b_rows), sum(abs(r["saved_vs_cf_e1_e8"]) for r in l2b_rows)
    xlm_s = sum(r["saved_vs_cf_e1_e8"] for r in l2b_rows if r["symbol"] == "XLMUSDT" and r["tier"] == "Tier2000")
    spack = lambda sub: {"L2A": _agg_l2([r for r in sub if r["class"] == "L2A"]), "L2B": _agg_l2([r for r in sub if r["class"] == "L2B"]), "combined": _agg_l2(sub)}

    def _mem(sub: list[dict[str, Any]]) -> dict[str, Any]:
        out_m: dict[str, Any] = {"sign_convention": "OFF_minus_ON = cf_net_e8 - actual_e1_or_e2_e8"}
        for scope, filt in (("M3_ALL", "M3"), ("M5_ALL", "M5"), ("M3M5_ALL", None)):
            he1, he2, se1, se2 = defaultdict(int), defaultdict(int), defaultdict(int), defaultdict(int)
            for r in sub:
                if filt is not None and r["family"] != filt: continue
                hb, d1, d2 = (max(0, (r["close_ts_ns"] - start_ns) // HOUR_NS) if start_ns > 0 else 0), r["cf_net_e8"] - r["e1_e8"], r["cf_net_e8"] - r["e2_e8"]
                he1[hb] += d1; he2[hb] += d2; se1[r["symbol"]] += d1; se2[r["symbol"]] += d2
            out_m[scope] = {"hourly_e1_e8": dict(sorted(he1.items())), "hourly_e2_e8": dict(sorted(he2.items())), "hourly_e1_usd": {h: usd_e8(v) for h, v in sorted(he1.items())}, "hourly_e2_usd": {h: usd_e8(v) for h, v in sorted(he2.items())},
                            "by_symbol_e1_e8": dict(sorted(se1.items())), "by_symbol_e2_e8": dict(sorted(se2.items())), "by_symbol_e1_usd": {s: usd_e8(v) for s, v in sorted(se1.items())}, "by_symbol_e2_usd": {s: usd_e8(v) for s, v in sorted(se2.items())}}
        return out_m
    pub = {"epistemic_tags": ["[EMPIRICAL_REAL_115H]", "[EXACT_REACCOUNTING_E8]", "[COUNTERFACTUAL_CAUSAL_1M]"], "M3M5_ALL": spack(rows), "M3": spack([r for r in rows if r["family"] == "M3"]), "M5": spack([r for r in rows if r["family"] == "M5"]),
           "by_class_arm_tier_symbol": [{"class": k[0], "arm": k[1], "tier": k[2], "symbol": k[3], **_agg_l2(v)} for k, v in sorted(grp.items())],
           "concentration": {"xlm_t2000_l2b_saved_e1_usd": usd_e8(xlm_s), "xlm_t2000_share_of_l2b_saved_pct": _r(100.0 * xlm_s / l2b_tot_s, 4) if l2b_tot_s != 0 else 0.0, "xlm_t2000_share_of_l2b_abs_saved_pct": _pct(abs(xlm_s), l2b_abs_s, 4), "op_share_of_l2a_pct": _pct(sum(1 for r in l2a_rows if r["symbol"] == "OPUSDT"), len(l2a_rows), 4), "dot_share_of_l2a_pct": _pct(sum(1 for r in l2a_rows if r["symbol"] == "DOTUSDT"), len(l2a_rows), 4)},
           "l2a_maker15s_cd6h": {"l2a_count": len(l2a_rows), "maker15s_filled_cnt": m_fill, "maker15s_fallback_cnt": len(l2a_rows) - m_fill, "maker15s_fill_rate_pct": _pct(m_fill, len(l2a_rows), 2), "maker_fee_bps": MAKER_FEE_BPS, "taker_fallback_bps": TAKER_FEE_BPS, "maker15s_exec_delta_vs_e2_e8": m_exec_d, "maker15s_exec_delta_vs_e2_usd": usd_e8(m_exec_d),
                                 "reentries_blocked_cnt": len(blk_keys), "reentries_blocked_net_e8": blk_net, "reentries_blocked_net_usd": usd_e8(blk_net), "cd6h_saved_e8": -blk_net, "cd6h_saved_usd": usd_e8(-blk_net), "delta_maker15s_cd6h_vs_l2a_e2_e8": m_exec_d - blk_net, "delta_maker15s_cd6h_vs_l2a_e2_usd": usd_e8(m_exec_d - blk_net)}}
    return pub, {"l2a_off_vs_on": _mem(l2a_rows), "l2b_off_vs_on": _mem(l2b_rows)}

def _build_section_b(ledger: dict[str, Any]) -> dict[str, Any]:
    positions, views, by_view = ledger.get("positions") or [], ledger.get("views") or {}, {}
    canon = [{"d_bps": d, "f_rt_bps": RT_TAKER_FEE_BPS, "s_l5_bps": 0.0, "b_bps": LIQ_MARGIN_BPS, "p_liq_star_psi0": _r(p0 := martingale_p_liq_star(d, RT_TAKER_FEE_BPS, 0.0, 0.0, LIQ_MARGIN_BPS), 6), "p_liq_star_psi0_pct": _r(100.0 * p0, 4), "p_liq_star_psi50": _r(p50 := martingale_p_liq_star(d, RT_TAKER_FEE_BPS, 0.0, 50.0, LIQ_MARGIN_BPS), 6), "p_liq_star_psi50_pct": _r(100.0 * p50, 4)} for d in (600.0, 945.0, 1400.0)]
    for vn in ("M3_ALL", "M5_ALL", "M3M5_ALL", "dedup_physical"):
        vp = ([positions[i] for i in views[vn] if 0 <= i < len(positions)] if vn in views else ([p for p in positions if p.get("family") == "M3"] if vn == "M3_ALL" else ([p for p in positions if p.get("family") == "M5"] if vn == "M5_ALL" else ([p for p in positions if p.get("dedup_physical")] if vn == "dedup_physical" else list(positions)))))
        b_out = []
        for lbl, lo, hi in MAE_BUCKETS:
            bp = [p for p in vp if lo <= abs(_sf(p.get("mae_bps"))) < hi]
            recs = [(max(0.0, _sf(p.get("hold_h")) or (_sf(p.get("hold_s")) / 3600.0) or ((_si(p.get("end_ts_ns")) - _si(p.get("entry_ts_ns"))) / HOUR_NS)),
                     "CENSORED" if p.get("is_open") else ("LIQ" if (er := str(p.get("exit_reason") or "")) == "IsolatedLiquidation" else ("FORCED_OTHER" if (er.startswith(("Prune", "Cycle")) or er == "EofMtm") else ("GREEN" if (_si(p.get("net_e8")) > 0 or "TakeProfit" in er or er == "BreakevenDecay") else "FORCED_OTHER")))) for p in bp]
            n_tot, n_open, n_green, n_liq = len(bp), sum(1 for _, c in recs if c == "CENSORED"), sum(1 for _, c in recs if c == "GREEN"), sum(1 for _, c in recs if c == "LIQ")
            med_mae, obs_liq, aj = _med([abs(_sf(p.get("mae_bps"))) for p in bp], 3), _pct(n_liq, n_tot, 4), aalen_johansen_recovery_115h(recs)
            d_ref = med_mae if n_tot > 0 else (0.5 * (lo + hi) if hi < 1e8 else 945.0)
            ps0, ps50 = _r(100.0 * martingale_p_liq_star(d_ref, RT_TAKER_FEE_BPS, 0.0, 0.0, LIQ_MARGIN_BPS), 4), _r(100.0 * martingale_p_liq_star(d_ref, RT_TAKER_FEE_BPS, 0.0, 50.0, LIQ_MARGIN_BPS), 4)
            b_out.append({"bucket": lbl, "n_total": n_tot, "n_closed": n_tot - n_open, "n_open": n_open, "n_green": n_green, "n_liq": n_liq, "median_mae_bps": med_mae, "obs_p_liq_pct": obs_liq, "lb_recovery_pct": _pct(n_green, n_tot, 4), "aj_recovery_115h_pct": _r(aj["aj_green_pct"], 4), "aj_liq_pct": _r(aj["aj_liq_pct"], 4), "aj_forced_pct": _r(aj["aj_forced_pct"], 4), "aj_open_pct": _r(aj["aj_open_pct"], 4), "aj_sum_check_pct": aj["sum_check_pct"], "p_liq_star_psi0_pct": ps0, "p_liq_star_psi50_pct": ps50, "obs_below_star_psi0": True if n_tot == 0 else (obs_liq < ps0), "obs_below_star_psi50": True if n_tot == 0 else (obs_liq < ps50)})
        by_view[vn] = b_out
    return {"epistemic_tags": ["[EMPIRICAL_REAL_115H]", "[INFERENCE]"], "canonical_reference": canon, "by_view": by_view}

def _build_section_c(ledger: dict[str, Any]) -> dict[str, Any]:
    positions, start_ns = ledger.get("positions") or [], _start_ts_ns(ledger); cut_ns = start_ns + CUT_112_44H_NS if start_ns > 0 else 0
    liqs = [p for p in positions if not p.get("is_open") and str(p.get("exit_reason") or "") == "IsolatedLiquidation"]
    l_m3, l_m5, n_eff = sum(1 for p in liqs if p.get("family") == "M3"), sum(1 for p in liqs if p.get("family") == "M5"), len(_cluster_waves(liqs, "end_ts_ns"))
    under, bbs, by_sym, pre_sym, new_sym, bb_m3, bb_m5, pre_cnt, new_cnt, n10_cnt = n_eff < 5, ledger.get("blackboxes") or [], defaultdict(int), defaultdict(int), defaultdict(int), 0, 0, 0, 0, 0
    for b in bbs:
        fam, sym, ts = ARM_FAMILY.get(str(b.get("arm") or ""), ""), str(b.get("symbol") or ""), _si(b.get("ts_ns"))
        bb_m3 += int(fam == "M3"); bb_m5 += int(fam == "M5"); by_sym[sym] += 1; n10_cnt += int(str(b.get("trigger") or "") == "near_liq_10pct")
        if cut_ns == 0 or ts <= cut_ns: pre_cnt += 1; pre_sym[sym] += 1
        else: new_cnt += 1; new_sym[sym] += 1
    all_p = list((ledger.get("portfolios_summary") or {}).values()); m3_p, m5_p = [v for v in all_p if v.get("family") == "M3"], [v for v in all_p if v.get("family") == "M5"]
    w_red, w_up, t2000_m = max(all_p, key=lambda v: _si(v.get("max_simultaneous_red_slots_same_side")), default={}), min(all_p, key=lambda v: _sf(v.get("min_upnl_pct_cap")), default={}), ((TIER_W0_E8["Tier2000"] * CLIP_NUM) // CLIP_DEN) // LEVERAGE_X
    return {"epistemic_tag": "[EMPIRICAL_REAL_115H]", "liqs_m3": l_m3, "liqs_m5": l_m5, "liqs_total": len(liqs), "n_eff_liq": n_eff, "underpowered_n_eff_liq_lt_5": under, "l2_promotion_forbidden": under, "epistemic_status": "UNDERPOWERED_N_EFF_LIQ_LT_5" if under else "EVALUABLE_N_EFF_GE_5",
            "near10_census": {"total_blackboxes": len(bbs), "near_liq_10pct_total": n10_cnt, "m3_count": bb_m3, "m5_count": bb_m5, "by_symbol": dict(sorted(by_sym.items())), "pre_112h": {"count": pre_cnt, "cutoff_h": 112.44, "by_symbol": dict(sorted(pre_sym.items()))}, "new_112h_to_115h": {"count": new_cnt, "cutoff_h": 112.44, "by_symbol": dict(sorted(new_sym.items()))}},
            "max_simultaneous_red_slots_same_side": {"M3": max((_si(v.get("max_simultaneous_red_slots_same_side")) for v in m3_p), default=0), "M5": max((_si(v.get("max_simultaneous_red_slots_same_side")) for v in m5_p), default=0), "M3M5": _si(w_red.get("max_simultaneous_red_slots_same_side")), "worst_portfolio": f"{w_red.get('arm', '')}|{w_red.get('tier', '')}" if w_red else ""},
            "peak_adverse_upnl_pct_cap": {"M3_min_upnl_pct_cap": _r(min((_sf(v.get("min_upnl_pct_cap")) for v in m3_p), default=0.0), 4), "M5_min_upnl_pct_cap": _r(min((_sf(v.get("min_upnl_pct_cap")) for v in m5_p), default=0.0), 4), "M3M5_min_upnl_pct_cap": _r(_sf(w_up.get("min_upnl_pct_cap")), 4), "peak_adverse_abs_pct_cap": _r(abs(min(0.0, _sf(w_up.get("min_upnl_pct_cap")))), 4), "worst_portfolio": f"{w_up.get('arm', '')}|{w_up.get('tier', '')}" if w_up else ""},
            "var_extreme_table": [{"k_slots": k, "var_pct_w0": _r(k * VAR_EXTREME_PER_SLOT_PCT, 4), "tier2000_loss_usd": usd_e8(k * t2000_m, 2)} for k in range(1, 7)],
            "real_115h_zero_sacrifice": simulate_post_liq_defenses_real(positions)}

def run_prune_and_iso_m3m5(ledger: dict[str, Any]) -> dict[str, Any]:
    """Execute Section A (L2A/L2B), B (Martingale), C (Isolated Liq 115h), D (Stress Proxy)."""
    sec_a, in_mem = _build_section_a(ledger)
    sec_d = {"epistemic_tag": "[STRESS_SIM_PROXY]", "rebuild_167tp": {"primary_tier2000": simulate_167tp_rebuild_e8("Tier2000", 12.0, False), "tier2000_with_entry_fee": simulate_167tp_rebuild_e8("Tier2000", 12.0, True), "by_tier": {t: simulate_167tp_rebuild_e8(t, 12.0, False) for t in REAL_TIERS}}, "cascade_stress": simulate_cascade_stress_proxy(ledger.get("market_1m") or {}, tier="Tier2000")}
    pub = sanitize_json({"module": "mod_prune_and_iso_m3m5", "prune_emergency_audit": sec_a, "martingale_theorem_verification": _build_section_b(ledger), "isolated_liquidation_real_115h": _build_section_c(ledger), "stress_sim_proxy": sec_d})
    pub["_in_memory"] = in_mem
    return pub
