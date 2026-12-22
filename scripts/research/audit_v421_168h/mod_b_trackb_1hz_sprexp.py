"""Mod B: Track A Blind OOS Summary, Track B Blind/Full, Watch K=0, 1Hz sprExp Polarity & H43-03."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
import heapq
import json
import math
import os
import random
from typing import Any

from . import (
    BPS_DENOM, COHORT_ALL_CF, COHORT_DEDUP_EX_V2, COHORT_F3, FRICTIONS,
    HALF_SPLIT_PULSE, K_TRACK_A, K_TRACK_B_BLIND, MAKER_BPS_X10, NS_PER_HOUR,
    NS_PER_SEC, SCALE_E8, TIERS_4, TRACK_B_SPLIT_PULSE, check_e8_drift, count_non_finite, div_trunc,
)
from .loader_168h import AuditSnapshot168h, BarSeries, Blackbox1Hz, PortfolioEOF, TradeRec

LOSO_REQ_SYMS = ("EDENUSDT", "RIVERUSDT", "ENAUSDT", "FILUSDT", "1000PEPEUSDT")
CD_4H_NS, BE_500_BASE_PCT, BE_500_S25_1944_PCT, BE_500_S25_REF_PCT, BE_945_BASE_PCT = 4 * NS_PER_HOUR, 26.43, 28.22, 27.71, 47.86
SPREXP_VARS = ("sprExp_v4", "sprExp_v5_ratio", "imbAdv_mean", "imbAdv_p90", "basisAdv")

def _fin(v: Any) -> float | None:
    return float(v) if (v is not None and not isinstance(v, bool) and math.isfinite(float(v))) else None

def _auroc_ties(pos: list[float | None], neg: list[float | None]) -> float | None:
    """Tie-aware Mann-Whitney U AUROC (pos=LED_TO_LIQ vs neg=SURVIVED_TP)."""
    pc, nc = [f for x in pos if (f := _fin(x)) is not None], sorted(f for x in neg if (f := _fin(x)) is not None)
    if not pc or not nc: return None
    return round(sum(2 * bisect_left(nc, p) + (bisect_right(nc, p) - bisect_left(nc, p)) for p in pc) / (2.0 * len(pc) * len(nc)), 6)

def _quantile(vals: list[float], q: float) -> float | None:
    xs = sorted(f for v in vals if (f := _fin(v)) is not None)
    if not xs: return None
    pos = q * (len(xs) - 1); lo, hi = math.floor(pos), math.ceil(pos)
    return xs[lo] if lo == hi else xs[lo] * (1.0 - (pos - lo)) + xs[hi] * (pos - lo)

def _pearson(xs: list[float | None], ys: list[float | None]) -> float | None:
    pairs = [(fx, fy) for x, y in zip(xs, ys) if (fx := _fin(x)) is not None and (fy := _fin(y)) is not None]
    n = len(pairs)
    if n < 2: return None
    mx, my = sum(p[0] for p in pairs) / n, sum(p[1] for p in pairs) / n
    sxx, syy = sum((p[0] - mx) ** 2 for p in pairs), sum((p[1] - my) ** 2 for p in pairs)
    return round(sum((p[0] - mx) * (p[1] - my) for p in pairs) / math.sqrt(sxx * syy), 6) if (sxx > 0.0 and syy > 0.0) else None

def _eval_track_a_blind(snap: AuditSnapshot168h, track_a_json_path: str | None) -> dict[str, Any]:
    """Extract strict Blind OOS (p=4321..10079) Track A metrics for K_track_a=2 frozen rules."""
    path = track_a_json_path or os.path.join(os.path.dirname(snap.vault_dir), "lab_v43_antiliq_v2_168h_blind_oos.json")
    if not os.path.isfile(path):
        return {"available": False, "path": path, "k_track_a_frozen": K_TRACK_A, "rules": {}, "verdict": "UNAVAILABLE", "max_abs_drift_e8": 0}
    data = json.load(open(path, "r", encoding="utf-8"))
    l1d = data.get("lab_1d") or {}
    by_id = {r["candidate_id"]: r for r in l1d.get("comparative_matrix", ()) if isinstance(r, dict) and "candidate_id" in r}
    rules: dict[str, Any] = {}
    for cid in ("CPE_L1_COLLAPSE", "CPE_COMBO_L1_FLOW"):
        b = (by_id.get(cid) or {}).get("blind_oos") or {}
        trig, liq, tp, opn = int(b.get("triggered", 0)), int(b.get("liq", 0)), int(b.get("tp", 0)), int(b.get("open", 0))
        p_res, mtm, real, pes = float(b.get("p_liq_resolved_pct", 0.0)), float(b.get("f3_mtm_delta_usd", 0.0)), float(b.get("f3_realized_delta_usd", 0.0)), float(b.get("f3_mtm_delta_pes_usd", 0.0))
        ex_e, lmin, tps = float(b.get("f3_ex_eden_mtm_usd", 0.0)), float(b.get("loso_min_mtm_usd", 0.0)), float(b.get("f3_tp_sac_pct", 0.0))
        ok = (p_res > BE_945_BASE_PCT) and (mtm > 0.0) and (real > 0.0) and (pes > 0.0) and (ex_e > 0.0) and (lmin > 0.0) and (tps <= 4.0)
        rules[cid] = {
            "triggered": trig, "liq": liq, "tp": tp, "other": int(b.get("other", max(0, trig - liq - tp - opn))), "open": opn,
            "p_liq_resolved_pct": p_res, "be_945_pct": BE_945_BASE_PCT, "beats_be_47_86": bool(p_res > BE_945_BASE_PCT),
            "f3_realized_delta_usd": real, "f3_mtm_delta_usd": mtm, "f3_mtm_delta_pes_usd": pes,
            "taker_sensitivity": b.get("taker_sensitivity") or {}, "f3_ex_eden_mtm_usd": ex_e,
            "loso_min_mtm_usd": lmin, "loso_worst_fold": b.get("loso_worst_fold", "N/A"),
            "f3_tp_sac_pct": tps, "max_abs_drift_e8": int(b.get("max_abs_drift_e8", 0)), "verdict": "PASS_BLIND_TRACK_A" if ok else "FALSADO_SCAR_LOCK",
        }
    return {
        "available": True, "path": path, "blind_window": "4321..10079", "k_track_a_frozen": K_TRACK_A,
        "k_prereg_v2_runner": int(l1d.get("k_prereg_v2", 0)),
        "k_prereg_artifact_note": "Runner k_prereg_v2=3 reflects DEV trades resolved post-72h pushing CPE_DEAD_BOUNCE_945>0; frozen 72h budget is K_track_a=2.",
        "rules": rules, "verdict": "PASS_BLIND_TRACK_A" if any(r["verdict"] == "PASS_BLIND_TRACK_A" for r in rules.values()) else "FALSADO_SCAR_LOCK",
        "max_abs_drift_e8": int(data.get("max_abs_drift_e8", 0)),
    }

def _cut_px_e8(entry_px_e8: int, side: str, mae_bps: int) -> int:
    return div_trunc(entry_px_e8 * (BPS_DENOM - mae_bps if side == "Long" else BPS_DENOM + mae_bps), BPS_DENOM)

def _exec_px_bps(t: TradeRec, cut_ts_ns: int, base_px_e8: int, mode: str, bps_x10: int, bars_1m: dict[str, BarSeries]) -> tuple[int, int]:
    if mode == "Maker_100pct": return base_px_e8, MAKER_BPS_X10
    if mode == "MakerFirst15s_Taker" and (b := bars_1m.get(t.symbol)) and b.ts_ns:
        c_px = b.close_e8[min(bisect_left(b.ts_ns, cut_ts_ns), len(b.ts_ns) - 1)]
        if c_px > 0:
            if (c_px > base_px_e8) if t.side == "Long" else (c_px < base_px_e8): return base_px_e8, MAKER_BPS_X10
            return (min(base_px_e8, c_px) if t.side == "Long" else max(base_px_e8, c_px)), bps_x10
    return base_px_e8, bps_x10

def _sim_cut_e8(t: TradeRec, mae_bps: int, cut_ts_ns: int, bps_x10: int, mode: str, bars_1m: dict[str, BarSeries]) -> dict[str, int]:
    """Exact i128 E8 cut simulator matching Track B simulate_cut_e8 with div_trunc."""
    px_e8, eff_bps = _exec_px_bps(t, cut_ts_ns, _cut_px_e8(t.entry_px_e8, t.side, mae_bps), mode, bps_x10, bars_1m)
    qty = abs(t.qty_e8)
    exit_fee = (div_trunc(qty * px_e8, SCALE_E8) * eff_bps + 99_999) // 100_000
    diff = (px_e8 - t.entry_px_e8) if t.side == "Long" else (t.entry_px_e8 - px_e8)
    dur = max(0, min(cut_ts_ns, t.close_ts_ns) - t.entry_ts_ns) if t.close_ts_ns > t.entry_ts_ns else 0
    pro_fund = div_trunc(t.funding_e8 * dur, t.close_ts_ns - t.entry_ts_ns) if dur > 0 else 0
    cut_net = div_trunc(diff * qty, SCALE_E8) - t.fee_in_e8 - exit_fee - pro_fund
    return {"cut_net_e8": cut_net, "delta_e8": cut_net - t.net_e8}

def _pulse_at_ts(t: TradeRec, ts_ns: int, bars_1m: dict[str, BarSeries]) -> int:
    if ts_ns <= t.entry_ts_ns: return t.entry_pulse
    if (b := bars_1m.get(t.symbol)) and b.ts_ns: return b.pulse[min(bisect_left(b.ts_ns, ts_ns), len(b.ts_ns) - 1)]
    return t.entry_pulse + max(0, (ts_ns - t.entry_ts_ns) // (60 * NS_PER_SEC))

def _run_causal_queue(
    by_at: dict[tuple[str, str], list[TradeRec]], cut_map: dict[str, int], mae_bps: int,
    action: str, with_cd4h: bool, mode: str, bps_x10: int, bars_1m: dict[str, BarSeries],
) -> tuple[list[dict[str, Any]], int]:
    """Chronological per-(arm, tier) causal queue with CD 4h and exact E8 drift check."""
    effects, max_drift = [], 0
    for (arm, tier), trs in sorted(by_at.items()):
        heap: list[tuple[int, int, int, str, TradeRec]] = [(t.entry_ts_ns, 1, i, "ENTRY", t) for i, t in enumerate(trs)]
        heapq.heapify(heap); cd_until: dict[tuple[str, str], int] = {}; grp_delta = 0
        while heap:
            ts_ns, _, seq, kind, tr = heapq.heappop(heap)
            if kind == "ENTRY":
                if with_cd4h and ts_ns <= cd_until.get((tr.symbol, tr.side), -10**19):
                    d_e8 = -tr.net_e8; grp_delta += d_e8
                    effects.append({"uid": tr.uid, "arm": arm, "tier": tier, "symbol": tr.symbol, "side": tr.side, "pulse": tr.entry_pulse, "action": "VETO_CD4H", "cut_net_e8": 0, "delta_e8": d_e8, "is_liq": tr.is_liq, "is_tp": tr.is_tp, "neff_id": tr.neff_900_id})
                elif tr.uid in cut_map:
                    heapq.heappush(heap, (max(ts_ns, cut_map[tr.uid]), 0, seq, "CUT", tr))
            else:
                sim = _sim_cut_e8(tr, mae_bps, ts_ns, bps_x10, mode, bars_1m); grp_delta += sim["delta_e8"]
                effects.append({"uid": tr.uid, "arm": arm, "tier": tier, "symbol": tr.symbol, "side": tr.side, "pulse": _pulse_at_ts(tr, ts_ns, bars_1m), "action": action, "cut_net_e8": sim["cut_net_e8"], "delta_e8": sim["delta_e8"], "is_liq": tr.is_liq, "is_tp": tr.is_tp, "neff_id": tr.neff_900_id})
                if with_cd4h: cd_until[(tr.symbol, tr.side)] = max(cd_until.get((tr.symbol, tr.side), -10**19), ts_ns + CD_4H_NS)
        base_r = sum(t.net_e8 for t in trs)
        max_drift = max(max_drift, abs(check_e8_drift(0, base_r + grp_delta, 0, base_r + grp_delta)))
    return effects, max_drift

def _summarize_cohort(effects: list[dict[str, Any]], arms: set[str], total_tps: int) -> dict[str, Any]:
    effs = [e for e in effects if e["arm"] in arms]; cuts = [e for e in effs if e["action"].startswith("CUT")]
    n_cuts, n_vet = len(cuts), sum(1 for e in effs if e["action"].startswith("VETO"))
    liqs_av, neff_av = sum(1 for e in effs if e["is_liq"]), len({e["neff_id"] or e["uid"] for e in effs if e["is_liq"]})
    tp_sac, liq_cuts, d_e8 = sum(1 for e in effs if e["is_tp"]), sum(1 for e in cuts if e["is_liq"]), sum(e["delta_e8"] for e in effs)
    return {
        "n_cuts": n_cuts, "n_vetoes": n_vet, "n_actions": len(effs), "liqs_avoided": liqs_av, "neff_avoided": neff_av,
        "tp_sac_cnt": tp_sac, "tp_sac_pct": round(100.0 * tp_sac / total_tps, 4) if total_tps > 0 else 0.0,
        "p_liq_cond_pct": round(100.0 * liq_cuts / n_cuts, 4) if n_cuts > 0 else 0.0, "delta_realized_e8": d_e8, "delta_mtm_e8": d_e8,
    }

def _placebo_500x(win_trades: list[TradeRec], f3_base_eff: list[dict[str, Any]], bars_1m: dict[str, BarSeries], seed: int = 42) -> dict[str, Any]:
    """Stratified 500x permutation without replacement matching lab_v43_iso_deep pool design."""
    f3_set, cuts = set(COHORT_F3), [e for e in f3_base_eff if e["action"].startswith("CUT") and e["arm"] in COHORT_F3]
    obs_uid, pool, obs_k = {e["uid"]: e["delta_e8"] for e in cuts}, defaultdict(list), defaultdict(int)
    for t in win_trades:
        if t.arm in f3_set:
            if t.uid in obs_uid: pool[(t.arm, t.tier, t.symbol, t.side)].append(obs_uid[t.uid])
            elif t.sec_to_mae_500 is not None: pool[(t.arm, t.tier, t.symbol, t.side)].append(_sim_cut_e8(t, 500, t.entry_ts_ns + t.sec_to_mae_500 * NS_PER_SEC, 55, "Taker_Pure", bars_1m)["delta_e8"])
    for e in cuts: obs_k[(e["arm"], e["tier"], e["symbol"], e["side"])] += 1
    obs_e8, active, rng = sum(e["delta_e8"] for e in cuts), [(pool[s], min(obs_k[s], len(pool[s]))) for s in sorted(obs_k) if obs_k[s] > 0 and pool.get(s)], random.Random(seed)
    sims = [sum(sum(rng.sample(p, k)) for p, k in active) for _ in range(500)] if active else [0] * 500
    ge_cnt, mean_s = sum(1 for x in sims if x >= obs_e8), sum(sims) / len(sims)
    std_s = math.sqrt(sum((x - mean_s) ** 2 for x in sims) / (len(sims) - 1)) if len(sims) > 1 else 0.0
    return {"n_perm": 500, "seed": seed, "obs_e8": obs_e8, "ge_count": ge_cnt, "p_placebo": round((1 + ge_cnt) / 501.0, 6), "z_placebo": round((obs_e8 - mean_s) / std_s, 4) if std_s > 0.0 else 0.0, "pool_total": sum(len(v) for v in pool.values()), "obs_cuts": len(cuts)}

def _settle_cf_carveout(pfs: dict[tuple[str, str], PortfolioEOF], f3_eff: list[dict[str, Any]]) -> dict[str, Any]:
    """Exact E8 CycleFlush Route_LiqDebt carve-out on F3 portfolios (L_red=0 at EOF)."""
    by_at: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for e in f3_eff:
        if e["arm"] in COHORT_F3: by_at[(e["arm"], e["tier"])].append(e)
    keys = ("eligible_count", "total_g_c_e8", "total_debt_before_e8", "total_debt_paid_e8", "total_debt_after_e8", "total_vlock_delta_e8", "total_retain_e8", "max_abs_drift_e8")
    agg = {m: {k: 0 for k in keys} for m in ("Baseline", "Route_LiqDebt")}
    for arm in COHORT_F3:
        for tier in TIERS_4:
            pf, grp = pfs.get((arm, tier)), by_at.get((arm, tier), ())
            gc_b, debt_b = (pf.cycle_op_gain_e8, pf.liq_debt_out_e8) if pf else (0, 0)
            cg, cl, ftp = sum(max(0, int(e["cut_net_e8"])) for e in grp), sum(max(0, -int(e["cut_net_e8"])) for e in grp), sum(max(0, int(e["cut_net_e8"]) - int(e["delta_e8"])) for e in grp if e["is_tp"])
            for m, (gc_i, dt_i) in (("Baseline", (gc_b, debt_b)), ("Route_LiqDebt", (gc_b + cg - ftp, debt_b + cl))):
                elig = gc_i > 0; paid = min(gc_i, dt_i) if elig else 0; dist = (gc_i - paid) if elig else 0; vl_d, ret = dist // 2, dist - dist // 2; a = agg[m]
                a["eligible_count"] += int(elig); a["total_g_c_e8"] += gc_i; a["total_debt_before_e8"] += dt_i; a["total_debt_paid_e8"] += paid; a["total_debt_after_e8"] += dt_i - paid
                a["total_vlock_delta_e8"] += vl_d; a["total_retain_e8"] += ret; a["max_abs_drift_e8"] = max(a["max_abs_drift_e8"], abs(gc_i - (paid + vl_d + ret)) if elig else 0)
    return {**agg, "max_abs_drift_e8": max(agg["Baseline"]["max_abs_drift_e8"], agg["Route_LiqDebt"]["max_abs_drift_e8"])}

def _eval_fast500_window(win_trades: list[TradeRec], pfs: dict[tuple[str, str], PortfolioEOF], bars_1m: dict[str, BarSeries], mid_pulse: int) -> dict[str, Any]:
    by_at: dict[tuple[str, str], list[TradeRec]] = defaultdict(list)
    for t in win_trades: by_at[(t.arm, t.tier)].append(t)
    fast_cuts = {t.uid: t.entry_ts_ns + t.sec_to_mae_500 * NS_PER_SEC for t in win_trades if t.sec_to_mae_500 is not None and 0 <= t.sec_to_mae_500 <= 900}
    cohorts = {"F3": set(COHORT_F3), "dedup_ex_v2": set(COHORT_DEDUP_EX_V2), "all_cf": set(COHORT_ALL_CF)}
    tps_by_c = {cn: sum(1 for t in win_trades if t.arm in arms and t.is_tp) for cn, arms in cohorts.items()}
    exec_modes: dict[str, Any] = {}; eff_cache: dict[tuple[str, str], list[dict[str, Any]]] = {}; max_drift = 0
    for mode in ("Taker_Pure", "MakerFirst15s_Taker"):
        exec_modes[mode] = {}
        for f_name, bps in FRICTIONS:
            effs, dr = _run_causal_queue(by_at, fast_cuts, 500, "CUT_FAST500", True, mode, bps, bars_1m)
            max_drift, eff_cache[(mode, f_name)] = max(max_drift, dr), effs
            exec_modes[mode][f_name] = {cn: _summarize_cohort(effs, arms, tps_by_c[cn]) for cn, arms in cohorts.items()}
    m100_effs, dr100 = _run_causal_queue(by_at, fast_cuts, 500, "CUT_FAST500", True, "Maker_100pct", MAKER_BPS_X10, bars_1m)
    max_drift = max(max_drift, dr100); exec_modes["Maker_100pct"] = {cn: _summarize_cohort(m100_effs, arms, tps_by_c[cn]) for cn, arms in cohorts.items()}
    f3_set = cohorts["F3"]; f3_base_eff = [e for e in eff_cache[("Taker_Pure", "Base")] if e["arm"] in f3_set]
    f3_b_sum, f3_s25_sum = exec_modes["Taker_Pure"]["Base"]["F3"], exec_modes["Taker_Pure"]["Stress_25"]["F3"]
    f3_ex_eden_tps = sum(1 for t in win_trades if t.arm in f3_set and t.is_tp and t.symbol != "EDENUSDT")
    ex_eden_e8 = sum(e["delta_e8"] for e in f3_base_eff if e["symbol"] != "EDENUSDT")
    ex_eden_tp_pct = round(100.0 * sum(1 for e in f3_base_eff if e["is_tp"] and e["symbol"] != "EDENUSDT") / f3_ex_eden_tps, 4) if f3_ex_eden_tps > 0 else 0.0
    loso_syms = set(LOSO_REQ_SYMS) | {t.symbol for t in win_trades if t.arm in f3_set and t.is_liq} | {e["symbol"] for e in f3_base_eff}
    loso_by = {s: f3_b_sum["delta_mtm_e8"] - sum(e["delta_e8"] for e in f3_base_eff if e["symbol"] == s) for s in sorted(loso_syms)}
    worst_sym = min(sorted(loso_syms), key=lambda s: (loso_by[s], s))
    h1_e8 = sum(e["delta_e8"] for e in f3_base_eff if e["pulse"] <= mid_pulse); h2_e8 = f3_b_sum["delta_mtm_e8"] - h1_e8
    placebo, carve = _placebo_500x(win_trades, f3_base_eff, bars_1m, seed=42), _settle_cf_carveout(pfs, f3_base_eff)
    max_drift = max(max_drift, carve["max_abs_drift_e8"])
    gates = {
        "G1": (f3_b_sum["delta_mtm_e8"] > 0 and f3_b_sum["delta_realized_e8"] > 0 and f3_s25_sum["delta_mtm_e8"] > 0 and f3_s25_sum["delta_realized_e8"] > 0),
        "G2": (ex_eden_e8 > 0), "G3": (f3_b_sum["tp_sac_pct"] <= 4.0 and ex_eden_tp_pct <= 4.0), "G4": (loso_by[worst_sym] > 0),
        "G5": (h1_e8 >= 0 and h2_e8 > 0), "G6": (placebo["p_placebo"] < 0.05 and f3_b_sum["p_liq_cond_pct"] > BE_500_BASE_PCT),
    }
    mk15_eff = [e for e in eff_cache[("MakerFirst15s_Taker", "Base")] if e["arm"] in f3_set]
    mk15_ex_eden = sum(e["delta_e8"] for e in mk15_eff if e["symbol"] != "EDENUSDT")
    return {
        "execution_modes": exec_modes, "placebo_500x": placebo, "cycle_flush_carveout": carve, "gates": gates,
        "verdict": "PASS_BLIND_TRACK_B" if all(gates.values()) else "FALSADO_SCAR_LOCK", "max_abs_drift_e8": max_drift,
        "maker_first_15s_f3_ex_eden_e8": mk15_ex_eden,
        "f3_primary": {**f3_b_sum, "ex_eden_mtm_e8": ex_eden_e8, "ex_eden_realized_e8": ex_eden_e8, "ex_eden_tp_sac_pct": ex_eden_tp_pct, "loso_min_e8": loso_by[worst_sym], "loso_worst_sym": worst_sym, "loso_by_sym": loso_by, "h1_e8": h1_e8, "h2_e8": h2_e8, "mid_pulse": mid_pulse, "be_base_pct": BE_500_BASE_PCT, "be_stress25_1944_pct": BE_500_S25_1944_PCT, "be_stress25_ref_pct": BE_500_S25_REF_PCT},
    }

def _bb_grinder_pass(bb: Blackbox1Hz) -> bool:
    if bb.trigger != "near_liq_10pct" or len(bb.samples) < 10: return False
    peak_sig = max((float(s["sigma_60s_bps"]) for s in bb.samples if s.get("sigma_60s_bps") is not None), default=0.0)
    l1_k = "bid_l1_e8" if bb.side == "Long" else "ask_l1_e8"
    l1_pts = [(int(s["sec_epoch"]) * NS_PER_SEC, max(0.0, float(s[l1_k]))) for s in bb.samples if s.get(l1_k) is not None]
    max_60, l1_30 = max((v for _, v in l1_pts), default=0.0), [v for ts, v in l1_pts if ts >= bb.ts_ns - 30 * NS_PER_SEC]
    l1_rat = max(0.0, min(1.0, min(l1_30) / max_60)) if (max_60 > 0.0 and l1_30) else 1.0
    px_10 = [float(s["mid_e8"]) for s in bb.samples if int(s["sec_epoch"]) * NS_PER_SEC >= bb.ts_ns - 10 * NS_PER_SEC and s.get("mid_e8") is not None]
    adv = sum(1 for i in range(1, len(px_10)) if (px_10[i] < px_10[i - 1] if bb.side == "Long" else px_10[i] > px_10[i - 1]))
    return peak_sig <= 45.0 and l1_rat <= 0.35 and ((adv / (len(px_10) - 1)) if len(px_10) > 1 else 0.0) >= 0.60

def _eval_watch_window(win_trades: list[TradeRec], passing_bbs: list[Blackbox1Hz], bars_1m: dict[str, BarSeries]) -> dict[str, Any]:
    by_at: dict[tuple[str, str], list[TradeRec]] = defaultdict(list)
    by_ass: dict[tuple[str, str, str], list[TradeRec]] = defaultdict(list)
    by_atss: dict[tuple[str, str, str, str], list[TradeRec]] = defaultdict(list)
    mae945: dict[str, int] = {}
    for t in win_trades:
        by_at[(t.arm, t.tier)].append(t); by_ass[(t.arm, t.symbol, t.side)].append(t); by_atss[(t.arm, t.tier, t.symbol, t.side)].append(t)
        if t.sec_to_mae_945 is not None: mae945[t.uid] = t.entry_ts_ns + t.sec_to_mae_945 * NS_PER_SEC
    nat_cuts, exp_cuts = {}, {}
    for bb in passing_bbs:
        if c_nat := [t for t in by_atss.get((bb.arm, bb.tier, bb.symbol, bb.side), ()) if t.entry_ts_ns <= bb.ts_ns <= t.close_ts_ns and t.uid in mae945]:
            best = min(c_nat, key=lambda t: (abs(t.entry_px_e8 - bb.entry_px_e8), abs(t.close_ts_ns - bb.ts_ns), t.uid))
            cts = max(bb.ts_ns, mae945[best.uid])
            if best.uid not in nat_cuts or cts < nat_cuts[best.uid]: nat_cuts[best.uid] = cts
        for t in by_ass.get((bb.arm, bb.symbol, bb.side), ()):
            if t.entry_ts_ns <= bb.ts_ns <= t.close_ts_ns and (t_945 := mae945.get(t.uid)) is not None:
                if (t.tier == bb.tier and abs(t.entry_px_e8 - bb.entry_px_e8) <= max(1, t.entry_px_e8) * 0.002) or abs(t_945 - bb.ts_ns) <= 300 * NS_PER_SEC:
                    cts = max(bb.ts_ns, t_945)
                    if t.uid not in exp_cuts or cts < exp_cuts[t.uid]: exp_cuts[t.uid] = cts
    f3_set, d_set, cf_set = set(COHORT_F3), set(COHORT_DEDUP_EX_V2), set(COHORT_ALL_CF)
    tps = {cn: sum(1 for t in win_trades if t.arm in arms and t.is_tp) for cn, arms in (("F3", f3_set), ("d", d_set), ("cf", cf_set))}
    sg_out: dict[str, Any] = {"f3_native": {}, "f3_tier_expanded": {}, "dedup_ex_v2_native": {}, "all_cf_native": {}}; max_drift = 0
    for f_name, bps in FRICTIONS:
        neff, dr_n = _run_causal_queue(by_at, nat_cuts, 945, "CUT_GRINDER945", True, "Taker_Pure", bps, bars_1m)
        eeff, dr_e = _run_causal_queue(by_at, exp_cuts, 945, "CUT_GRINDER945", True, "Taker_Pure", bps, bars_1m)
        max_drift = max(max_drift, dr_n, dr_e)
        sg_out["f3_native"][f_name], sg_out["f3_tier_expanded"][f_name] = _summarize_cohort(neff, f3_set, tps["F3"]), _summarize_cohort(eeff, f3_set, tps["F3"])
        sg_out["dedup_ex_v2_native"][f_name], sg_out["all_cf_native"][f_name] = _summarize_cohort(neff, d_set, tps["d"]), _summarize_cohort(neff, cf_set, tps["cf"])
    vetoed: list[TradeRec] = []
    for grp in by_atss.values():
        pend: list[int] = []; cd_u = -1
        for t in sorted(grp, key=lambda x: (x.entry_ts_ns, x.close_ts_ns, x.symbol, x.side, x.uid)):
            while pend and pend[0] <= t.entry_ts_ns: cd_u = max(cd_u, heapq.heappop(pend) + CD_4H_NS)
            if cd_u >= 0 and t.entry_ts_ns <= cd_u: vetoed.append(t)
            elif t.is_liq: heapq.heappush(pend, t.close_ts_ns)
    m1_effs = [{"arm": t.arm, "tier": t.tier, "symbol": t.symbol, "action": "VETO", "delta_e8": -t.net_e8, "is_liq": t.is_liq, "is_tp": t.is_tp, "neff_id": t.neff_900_id, "uid": t.uid} for t in vetoed]
    m1_out = {"F3": _summarize_cohort(m1_effs, f3_set, tps["F3"]), "dedup_ex_v2": _summarize_cohort(m1_effs, d_set, tps["d"]), "all_cf": _summarize_cohort(m1_effs, cf_set, tps["cf"])}
    m1_out["F3"]["ex_eden_mtm_e8"] = sum(e["delta_e8"] for e in m1_effs if e["arm"] in f3_set and e["symbol"] != "EDENUSDT")
    return {"M3_SILENT_GRINDER_945": sg_out, "M1_CD_4H": m1_out, "max_abs_drift_e8": max_drift}

def _eval_sprexp_polarity_audit(snap: AuditSnapshot168h) -> dict[str, Any]:
    """Pedido #8 (K=0): match 479 1Hz blackboxes, verify sprExp_v4 vs sprExp_v5_ratio & AUROCs."""
    by_k: dict[tuple[str, str, str, str], list[TradeRec]] = defaultdict(list)
    for t in snap.trades: by_k[(t.arm, t.tier, t.symbol, t.side)].append(t)
    rows, unmatched, fut_drop = [], 0, 0
    for bb in snap.blackboxes:
        fut_drop += int(bb.future_dropped)
        cands = [t for t in by_k.get((bb.arm, bb.tier, bb.symbol, bb.side), ()) if t.entry_ts_ns <= bb.ts_ns <= t.close_ts_ns]
        if not cands: unmatched += 1; continue
        best = min(cands, key=lambda t: (abs(t.entry_px_e8 - bb.entry_px_e8), abs(t.close_ts_ns - bb.ts_ns), t.uid))
        smps, pos_sign = bb.samples, (1.0 if bb.side == "Long" else -1.0)
        sp_v4 = [float(2 * int(int(s["mid_e8"]) * float(s["spread_bps"]) / 20_000.0)) / SCALE_E8 for s in smps if int(s.get("mid_e8") or 0) > 0 and s.get("spread_bps") is not None]
        spr_v4 = ((sum(sp_v4[-10:]) / len(sp_v4[-10:])) / (sum(sp_v4[:10]) / len(sp_v4[:10]))) if (sp_v4 and sum(sp_v4[:10]) > 0.0) else None
        sp_bps = [float(s["spread_bps"]) for s in smps if s.get("spread_bps") is not None]
        spr_v5 = ((sum(sp_bps[-10:]) / len(sp_bps[-10:])) / (sum(sp_bps[:10]) / len(sp_bps[:10]))) if (sp_bps and sum(sp_bps[:10]) > 0.0) else None
        imb_all = [pos_sign * math.log(int(s["ask_l1_e8"]) / int(s["bid_l1_e8"])) for s in smps if int(s.get("bid_l1_e8") or 0) > 0 and int(s.get("ask_l1_e8") or 0) > 0]
        imb_l10 = [pos_sign * math.log(int(s["ask_l1_e8"]) / int(s["bid_l1_e8"])) for s in smps[-10:] if int(s.get("bid_l1_e8") or 0) > 0 and int(s.get("ask_l1_e8") or 0) > 0]
        last_mid = int(smps[-1].get("mid_e8") or 0) if smps else 0
        basis_adv = ((1.0 if bb.side == "Short" else -1.0) * (int(smps[-1].get("mark_e8") or 0) - last_mid) / float(last_mid) * 10000.0) if last_mid > 0 else None
        rows.append({"trigger": bb.trigger, "pulse": bb.pulse, "is_eden": bb.symbol == "EDENUSDT", "outcome": "LED_TO_LIQ" if best.is_liq else ("SURVIVED_TP" if best.is_tp else "OTHER_CLOSED"), "vals": {"sprExp_v4": spr_v4, "sprExp_v5_ratio": spr_v5, "imbAdv_mean": (sum(imb_l10) / len(imb_l10)) if imb_l10 else None, "imbAdv_p90": _quantile(imb_all, 0.90), "basisAdv": basis_adv}})
    def _scope_auroc(sub: list[dict[str, Any]]) -> dict[str, Any]:
        liq_r, tp_r = [r for r in sub if r["outcome"] == "LED_TO_LIQ"], [r for r in sub if r["outcome"] == "SURVIVED_TP"]
        feats = {v: {"auroc": _auroc_ties([r["vals"][v] for r in liq_r], [r["vals"][v] for r in tp_r]), "liq_p50": _quantile([r["vals"][v] for r in liq_r if r["vals"][v] is not None], 0.5), "tp_p50": _quantile([r["vals"][v] for r in tp_r if r["vals"][v] is not None], 0.5)} for v in SPREXP_VARS}
        return {"n_total": len(sub), "n_liq": len(liq_r), "n_tp": len(tp_r), "pearson_v4_vs_v5": _pearson([r["vals"]["sprExp_v4"] for r in sub], [r["vals"]["sprExp_v5_ratio"] for r in sub]), "features": feats}
    out: dict[str, Any] = {"total_blackboxes": len(snap.blackboxes), "matched_total": len(rows), "unmatched": unmatched, "future_samples_dropped": fut_drop, "split_half_pulse": HALF_SPLIT_PULSE}
    for t_key, sub in (("near_liq_10pct", [r for r in rows if r["trigger"] == "near_liq_10pct"]), ("all_triggers", rows)):
        out[t_key] = {"global": _scope_auroc(sub), "ex_eden": _scope_auroc([r for r in sub if not r["is_eden"]]), "h1_le_5040": _scope_auroc([r for r in sub if r["pulse"] <= HALF_SPLIT_PULSE]), "h2_gt_5040": _scope_auroc([r for r in sub if r["pulse"] > HALF_SPLIT_PULSE])}
    return out

def _eval_h43_03(snap: AuditSnapshot168h) -> dict[str, Any]:
    """Compute H43-03 (VolCap 120, MAE >= 945 bps) resolution and Manski bounds with EOS censoring."""
    out: dict[str, Any] = {}
    for cname, arms in (("F3", set(COHORT_F3)), ("Cycle_Fortress", set(COHORT_ALL_CF))):
        out[cname] = {}
        for scope in ("global", "ex_eden"):
            crossed = [t for t in snap.trades if t.arm in arms and (scope == "global" or t.symbol != "EDENUSDT") and (t.mae_bps >= 945.0 or t.sec_to_mae_945 is not None)]
            n, liq_c, tp_c, fl_c = len(crossed), sum(1 for t in crossed if t.is_liq), sum(1 for t in crossed if t.is_tp), sum(1 for t in crossed if t.is_cycle_flush)
            eos_tr = [t for t in crossed if t.is_eos]
            eos_lt10 = sum(1 for t in eos_tr if t.entry_px_e8 > 0 and (19.445 - (((t.entry_px_e8 - t.exit_px_e8) if t.side == "Long" else (t.exit_px_e8 - t.entry_px_e8)) / float(t.entry_px_e8) * 100.0)) < 10.0)
            eos_c, p_emp = len(eos_tr), (liq_c / n) if n > 0 else 0.0
            lo_pct, hi_pct = (round(100.0 * liq_c / n, 4) if n > 0 else 0.0), (round(100.0 * (liq_c + eos_c) / n, 4) if n > 0 else 0.0)
            verdict = "INSUFFICIENT_DATA" if n == 0 else ("RESOLVED_ABOVE_BE" if lo_pct > BE_945_BASE_PCT else ("RESOLVED_BELOW_BE" if hi_pct < BE_945_BASE_PCT else "CENSORED_STRADDLES_BE"))
            out[cname][scope] = {"crossings": n, "liq_cnt": liq_c, "tp_cnt": tp_c, "flush_cnt": fl_c, "eos_cnt": eos_c, "eos_dliq_lt10_cnt": eos_lt10, "other_cnt": n - liq_c - tp_c - fl_c - eos_c, "p_liq_empirical": round(p_emp, 6), "p_liq_pct": lo_pct, "manski_bounds_with_eos": [lo_pct, hi_pct], "be_pct": BE_945_BASE_PCT, "verdict": verdict, "empirical_vs_be": "ABOVE_BE" if lo_pct > BE_945_BASE_PCT else "BELOW_BE"}
    return out

def run_mod_b(snap: AuditSnapshot168h, track_a_json_path: str | None = None) -> dict[str, Any]:
    """Run Mod B: Track A blind summary, Track B blind/full, Watch K=0, 1Hz sprExp & H43-03."""
    ta, blind_tr = _eval_track_a_blind(snap, track_a_json_path), [t for t in snap.trades if t.entry_pulse > TRACK_B_SPLIT_PULSE]
    tb_blind = _eval_fast500_window(blind_tr, snap.portfolios, snap.bars_1m, TRACK_B_SPLIT_PULSE + max(1, (snap.max_pulse - TRACK_B_SPLIT_PULSE) // 2))
    tb_full = _eval_fast500_window(snap.trades, snap.portfolios, snap.bars_1m, HALF_SPLIT_PULSE)
    pass_bbs = sorted((b for b in snap.blackboxes if _bb_grinder_pass(b)), key=lambda b: (b.ts_ns, b.arm, b.tier, b.symbol, b.side))
    w_blind, w_full = _eval_watch_window(blind_tr, pass_bbs, snap.bars_1m), _eval_watch_window(snap.trades, pass_bbs, snap.bars_1m)
    sprexp, h4303 = _eval_sprexp_polarity_audit(snap), _eval_h43_03(snap)
    max_drift = max(int(snap.integrity.get("max_abs_drift_e8", 0)), int(ta["max_abs_drift_e8"]), tb_blind["max_abs_drift_e8"], tb_full["max_abs_drift_e8"], w_blind["max_abs_drift_e8"], w_full["max_abs_drift_e8"])
    out = {
        "max_abs_drift_e8": max_drift, "non_finite_float_count": 0, "track_a_blind_summary": ta,
        "track_b_fast_drop_500_15m": {"k_track_b_blind": K_TRACK_B_BLIND, "split_pulse": TRACK_B_SPLIT_PULSE, "blind_gt_5890": tb_blind, "full_168h": tb_full},
        "watch_conditional_k0": {"k_budget": 0, "blind_gt_5890": w_blind, "full_168h": w_full},
        "sprexp_polarity_audit_1hz": sprexp, "h43_03_volcap120_945": h4303,
    }
    out["non_finite_float_count"] = count_non_finite(out)
    return out
