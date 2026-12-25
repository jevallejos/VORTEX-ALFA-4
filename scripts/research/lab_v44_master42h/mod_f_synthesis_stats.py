"""Module F (Q6) — Evolution 17h/19h->Cur, 17-Pair Inference & V4.4 Decision Matrix."""

from __future__ import annotations

import math
import random
from typing import Any

from . import (
    ALL_OPERABLE_23, ALPHA_V4, ARM_ORDER, CYCLE_V2_ARMS, E8, EIGHT_HOURS_NS,
    LARGE_TIERS, M_CUM_REF, MASTER_SEED, POWER_TARGET, SMALL_TIERS,
    T_CRIT_V4, TIER_W0_USD, TIERS, Z_BETA_80,
)
from .loader_42h import opt_float, round_clean, safe_float, safe_int

NW_LAG_FIXED, DEFAULT_BLOCK_LEN, DEFAULT_N_BOOT = 6, 60, 1000
ACTION_PROHIBIDO = "PROHIBIDO_PROMOVER_LT_168H"

GLOBAL_PAIRS: tuple[tuple[str, str, str, str], ...] = (
    ("M3T1-M3Ref", "R2_CAUSAL", "M3Target01", "M3Ref"), ("M3M-M3Ref", "R2_CAUSAL", "M3Manual", "M3Ref"),
    ("M5T1-M5V2", "R2_CAUSAL", "M5HeavyTarget01", "M5HeavyCycleV2"), ("M5M-M5V2", "R2_CAUSAL", "M5Manual", "M5HeavyCycleV2"),
    ("M4T1-M4Ref", "R2_CAUSAL", "M4Target01", "M4Ref"), ("M4T1-M4V3", "R2_CAUSAL", "M4Target01", "M4TargetV3"),
    ("M4M-M4F3", "R2_CAUSAL", "M4Manual", "M4FortressV3"), ("M4M-M4Ref", "R2_CAUSAL", "M4Manual", "M4Ref"),
    ("M3V2-M3Ref", "V2_V3_VS_REF", "M3CycleV2", "M3Ref"), ("M3V3-M3Ref", "V2_V3_VS_REF", "M3TargetV3", "M3Ref"),
    ("M5V2-M5Ref", "V2_V3_VS_REF", "M5HeavyCycleV2", "M5HeavyRef"), ("M5V3-M5Ref", "V2_V3_VS_REF", "M5HeavyTargetV3", "M5HeavyRef"),
    ("M5Ref-M3Ref", "CROSS_UNIVERSE", "M5HeavyRef", "M3Ref"), ("M5V2-M3V2", "CROSS_UNIVERSE", "M5HeavyCycleV2", "M3CycleV2"),
    ("M5V3-M3V3", "CROSS_UNIVERSE", "M5HeavyTargetV3", "M3TargetV3"), ("M4Ref-M3Ref", "CROSS_UNIVERSE", "M4Ref", "M3Ref"),
    ("M4F3-M3V2", "CROSS_UNIVERSE", "M4FortressV3", "M3CycleV2"),
)


def _fin(val: float) -> float:
    return float(val) if math.isfinite(val) else 0.0


def _pct_sorted(vals: list[float], q: float) -> float:
    pos = max(0.0, min(1.0, q)) * (len(vals) - 1)
    lo, hi = int(math.floor(pos)), min(len(vals) - 1, int(math.floor(pos)) + 1)
    return _fin(vals[lo] * (1.0 - (pos - lo)) + vals[hi] * (pos - lo))


def newey_west_tstat(xs: list[float], lag: int | None = None) -> dict[str, float]:
    """Newey-West Bartlett HAC t-stat with explicit lag or auto floor(4*(N/100)^(2/9))."""
    n = len(xs)
    total = _fin(sum(xs))
    mu = _fin(total / n) if n > 0 else 0.0
    if n <= 1:
        return {"n": float(n), "lag": 0.0, "mean": mu, "sum": total, "s_hac": 0.0, "se_hac": 0.0, "t_nw": 0.0, "p_two_sided_norm": 1.0}
    auto_lag = int(math.floor(4.0 * ((n / 100.0) ** (2.0 / 9.0))))
    eff_lag = min(n - 1, max(0, auto_lag if lag is None else int(lag)))
    resid = [x - mu for x in xs]
    lrv = sum(v * v for v in resid) / n
    for k in range(1, eff_lag + 1):
        lrv += 2.0 * (1.0 - k / (eff_lag + 1.0)) * (sum(resid[t] * resid[t - k] for t in range(k, n)) / n)
    s_hac = _fin(math.sqrt(max(lrv, 0.0)))
    se_hac = _fin(s_hac / math.sqrt(n))
    t_nw = _fin(mu / se_hac) if se_hac > 1e-15 else 0.0
    return {"n": float(n), "lag": float(eff_lag), "mean": mu, "sum": total, "s_hac": s_hac, "se_hac": se_hac, "t_nw": t_nw, "p_two_sided_norm": _fin(math.erfc(abs(t_nw) / math.sqrt(2.0)))}


def block_bootstrap_ci(
    xs: list[float], block_len: int = DEFAULT_BLOCK_LEN, n_boot: int = DEFAULT_N_BOOT, seed: int = MASTER_SEED,
) -> tuple[float, float]:
    """Circular moving-block bootstrap 95% CI (lo, hi) for cumulative sum sum(xs)."""
    n = len(xs)
    if n <= 1 or n_boot <= 0:
        s0 = _fin(sum(xs)) if n > 0 else 0.0
        return (s0, s0)
    b = min(max(1, int(block_len)), n)
    rem, n_full = n % b, n // b
    pref = [0.0]
    for v in xs + xs[:b]:
        pref.append(pref[-1] + v)
    blk_full = [pref[s + b] - pref[s] for s in range(n)]
    blk_rem = [pref[s + rem] - pref[s] for s in range(n)] if rem > 0 else []
    rng = random.Random(seed)
    boots = sorted(
        sum(blk_full[rng.randrange(n)] for _ in range(n_full)) + (blk_rem[rng.randrange(n)] if rem > 0 else 0.0)
        for _ in range(n_boot)
    )
    return (_pct_sorted(boots, 0.025), _pct_sorted(boots, 0.975))


def _extract_r1_snap(r1: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(r1, dict):
        return None
    meta, mod_d = r1.get("meta") or {}, r1.get("mod_d") or {}
    sc, unc = meta.get("sample_counts") or {}, mod_d.get("unconditional_inference") or {}
    r1020, tpp8 = unc.get("run_10_20") or {}, unc.get("tp_p8") or {}
    cond = (mod_d.get("conditional_rules_inference") or {}).get("run_10_20") or {}
    c_pass = sum(1 for v in cond.values() if isinstance(v, dict) and (v.get("passes_stage1_prereg") or v.get("passed")))
    l5_t2 = ((((r1.get("mod_c") or {}).get("l5_tier_audit") or {}).get("exit_opp_l5") or {}).get("by_tier") or {}).get("Tier2000") or {}
    return {
        "uptime_h": round_clean(safe_float(meta.get("uptime_h")), 4), "raw_bg01_16arms": safe_int(sc.get("raw_bg01_16arms")),
        "dedup_physical_exact": safe_int(sc.get("dedup_physical_exact")),
        "run_10_20_e1_bps": round_clean(safe_float((r1020.get("nw_e1") or {}).get("mean")), 4),
        "run_10_20_t_nw": round_clean(safe_float(r1020.get("t_nw")), 4),
        "tp_p8_e1_bps": round_clean(safe_float((tpp8.get("nw_e1") or {}).get("mean")), 4),
        "tp_p8_t_nw": round_clean(safe_float(tpp8.get("t_nw")), 4),
        "conditional_rules_passing": c_pass, "conditional_rules_total": len(cond),
        "l5_tier2000_gt20pct_share_pct": round_clean(safe_float(l5_t2.get("gt_20pct_l5_pct")), 2),
        "verdict_code": str((mod_d.get("verdict") or {}).get("code") or "UNKNOWN"),
    }


def _arms_4tier_summary(r2: dict[str, Any] | None, dataset: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    by_fs = (((r2 or {}).get("mod_e_stats_frontier") or {}).get("pareto_frontier") or {}).get("by_family_scale") or {}
    acc: dict[str, dict[str, Any]] = {}
    if by_fs:
        for fam_d in by_fs.values():
            for rows in (fam_d.values() if isinstance(fam_d, dict) else ()):
                for r in (rows or ()):
                    cur = acc.setdefault(str(r.get("arm") or ""), {"e_mtm_net_usd": 0.0, "vl_usd": 0.0, "cyc": 0, "liqs": 0})
                    cur["e_mtm_net_usd"] += safe_float(r.get("e_mtm_net_usd"))
                    cur["vl_usd"] += safe_float(r.get("vl_usd"))
                    cur["cyc"] += safe_int(r.get("cyc"))
                    cur["liqs"] += safe_int(r.get("liqs"))
    elif dataset is not None:
        snaps = {(str(s.get("arm")), str(s.get("tier"))): s for s in (dataset.get("latest_state") or {}).get("snapshots") or ()}
        regime = dataset.get("regime_series") or {}
        for arm in ARM_ORDER:
            eq, vl, cyc, liqs = 0.0, 0.0, 0, 0
            for t in TIERS:
                ser, sn = regime.get((arm, t)), snaps.get((arm, t)) or {}
                cyc, liqs = cyc + safe_int(sn.get("cycles_completed")), liqs + safe_int(sn.get("liquidations_count"))
                if ser:
                    eq, vl = eq + ser[-1][2] / E8 - TIER_W0_USD[t], vl + ser[-1][4] / E8
            acc[arm] = {"e_mtm_net_usd": eq, "vl_usd": vl, "cyc": cyc, "liqs": liqs}
    return {a: {"e_mtm_net_usd": round_clean(acc[a]["e_mtm_net_usd"], 4), "vl_usd": round_clean(acc[a]["vl_usd"], 4), "cyc": int(acc[a]["cyc"]), "liqs": int(acc[a]["liqs"])} for a in ARM_ORDER if a in acc}


def _extract_r2_snap(r2: dict[str, Any] | None, dataset: dict[str, Any] | None, mod_a: dict[str, Any] | None) -> dict[str, Any] | None:
    if r2 is None and dataset is None:
        return None
    meta = (r2.get("meta") if isinstance(r2, dict) else (dataset or {}).get("meta")) or {}
    ct = meta.get("cycle_totals") or {}
    by_arm = ct.get("by_arm") or {}
    v2_fl = {a: safe_int(by_arm.get(a)) for a in sorted(CYCLE_V2_ARMS)}
    v2_fl["total"] = sum(v2_fl.values())
    rc = (r2.get("mod_a_telemetry_cert") if isinstance(r2, dict) else None) or {}
    ev = ((r2.get("mod_e_stats_frontier") if isinstance(r2, dict) else None) or {}).get("epistemic_verdict") or {}
    t17 = (mod_a.get("telemetry_17") if isinstance(mod_a, dict) else None) or {}
    out: dict[str, Any] = {
        "uptime_h": round_clean(safe_float(meta.get("uptime_h")), 4), "pulse_seq": safe_int(meta.get("pulse_seq")),
        "cycle_totals_global": safe_int(ct.get("global")), "cycle_v2_flushes": v2_fl,
        "r2_cert_17": {"passed": safe_int(rc.get("passed_count")), "total": safe_int(rc.get("total_checks")), "overall_pass": bool(rc.get("overall_pass"))} if rc else None,
        "max_abs_t_nw_full": round_clean(safe_float(ev.get("max_abs_t_nw_full")), 4) if ev else None,
        "max_abs_t_nw_ex_liq": round_clean(safe_float(ev.get("max_abs_t_nw_ex_liq")), 4) if ev else None,
        "arms_4tier_summary": _arms_4tier_summary(r2, dataset),
    }
    if t17:
        out["master_cert_17"] = {"passed": safe_int(t17.get("passed_count")), "total": safe_int(t17.get("total_checks")), "overall_pass": bool(t17.get("overall_pass"))}
    return out


def _build_evolution(
    dataset: dict[str, Any], r1_cur: dict[str, Any] | None, r2_cur: dict[str, Any] | None,
    r1_base: dict[str, Any] | None, r2_base: dict[str, Any] | None, mod_a: dict[str, Any],
) -> dict[str, Any]:
    r1_b, r1_c = _extract_r1_snap(r1_base), _extract_r1_snap(r1_cur)
    r1_d = {
        "uptime_h": round_clean(r1_c["uptime_h"] - r1_b["uptime_h"], 4), "raw_bg01_16arms": r1_c["raw_bg01_16arms"] - r1_b["raw_bg01_16arms"], "dedup_physical_exact": r1_c["dedup_physical_exact"] - r1_b["dedup_physical_exact"],
        "run_10_20_e1_bps": round_clean(r1_c["run_10_20_e1_bps"] - r1_b["run_10_20_e1_bps"], 4), "run_10_20_t_nw": round_clean(r1_c["run_10_20_t_nw"] - r1_b["run_10_20_t_nw"], 4),
        "tp_p8_e1_bps": round_clean(r1_c["tp_p8_e1_bps"] - r1_b["tp_p8_e1_bps"], 4), "tp_p8_t_nw": round_clean(r1_c["tp_p8_t_nw"] - r1_b["tp_p8_t_nw"], 4),
        "l5_tier2000_gt20pct_share_pct": round_clean(r1_c["l5_tier2000_gt20pct_share_pct"] - r1_b["l5_tier2000_gt20pct_share_pct"], 2), "verdict_changed": r1_c["verdict_code"] != r1_b["verdict_code"],
    } if (r1_b and r1_c) else None
    r2_b, r2_c = _extract_r2_snap(r2_base, None, None), _extract_r2_snap(r2_cur, dataset, mod_a)
    if r2_b and r2_c:
        ad = {a: {"delta_e_mtm_usd": round_clean(r2_c["arms_4tier_summary"][a]["e_mtm_net_usd"] - r2_b["arms_4tier_summary"][a]["e_mtm_net_usd"], 4), "delta_vl_usd": round_clean(r2_c["arms_4tier_summary"][a]["vl_usd"] - r2_b["arms_4tier_summary"][a]["vl_usd"], 4), "delta_cyc": r2_c["arms_4tier_summary"][a]["cyc"] - r2_b["arms_4tier_summary"][a]["cyc"]} for a in ARM_ORDER if a in r2_b["arms_4tier_summary"] and a in r2_c["arms_4tier_summary"]}
        r2_d = {"uptime_h": round_clean(r2_c["uptime_h"] - r2_b["uptime_h"], 4), "pulse_seq": r2_c["pulse_seq"] - r2_b["pulse_seq"], "cycle_totals_global": r2_c["cycle_totals_global"] - r2_b["cycle_totals_global"], "cycle_v2_flushes_total": r2_c["cycle_v2_flushes"]["total"] - r2_b["cycle_v2_flushes"]["total"], "max_abs_t_nw_full": round_clean(r2_c["max_abs_t_nw_full"] - r2_b["max_abs_t_nw_full"], 4) if (r2_c["max_abs_t_nw_full"] is not None and r2_b["max_abs_t_nw_full"] is not None) else None, "max_abs_t_nw_ex_liq": round_clean(r2_c["max_abs_t_nw_ex_liq"] - r2_b["max_abs_t_nw_ex_liq"], 4) if (r2_c["max_abs_t_nw_ex_liq"] is not None and r2_b["max_abs_t_nw_ex_liq"] is not None) else None, "arms_4tier_delta": ad}
    else:
        r2_d = None
    return {
        "r1_17h_to_cur": {"baseline_available": r1_b is not None, "current_available": r1_c is not None, "baseline": r1_b, "current": r1_c, "delta": r1_d},
        "r2_19h_to_cur": {"baseline_available": r2_b is not None, "current_available": r2_c is not None, "baseline": r2_b, "current": r2_c, "delta": r2_d},
    }


def _build_global_pairs(dataset: dict[str, Any]) -> tuple[list[dict[str, Any]], int, dict[tuple[str, str], float]]:
    regime = dataset.get("regime_series") or {}
    pseqs = sorted({int(r[0]) for ser in regime.values() for r in ser})
    n_pulses, uptime_h = len(pseqs), safe_float((dataset.get("meta") or {}).get("uptime_h"), len(pseqs) / 60.0)
    eq_map: dict[tuple[str, str], list[float]] = {}
    for (arm, tier), ser in regime.items():
        w0, by_p = TIER_W0_USD.get(tier, 0.0), {int(r[0]): r[2] / E8 - TIER_W0_USD.get(tier, 0.0) for r in ser}
        arr, last = [], 0.0
        for ps in pseqs:
            last = by_p.get(ps, last)
            arr.append(last)
        eq_map[(arm, tier)] = arr
    sym_tier: dict[tuple[str, str, str], float] = {}
    sym_arm: dict[tuple[str, str], float] = {}
    for tr in dataset.get("trades") or ():
        k3, v = (str(tr.get("arm") or ""), str(tr.get("tier") or ""), str(tr.get("symbol") or "")), safe_int(tr.get("net_e8")) / E8
        sym_tier[k3], sym_arm[(k3[0], k3[2])] = sym_tier.get(k3, 0.0) + v, sym_arm.get((k3[0], k3[2]), 0.0) + v
    for op in dataset.get("open_positions") or ():
        k3 = (str(op.get("arm") or ""), str(op.get("tier") or ""), str(op.get("symbol") or ""))
        v = (safe_int(op.get("upnl_e8")) - safe_int(op.get("open_fee_e8")) - safe_int(op.get("open_fund_e8"))) / E8
        sym_tier[k3], sym_arm[(k3[0], k3[2])] = sym_tier.get(k3, 0.0) + v, sym_arm.get((k3[0], k3[2]), 0.0) + v

    def _inc_for(a: str, b: str, tiers: tuple[str, ...]) -> tuple[list[float], float]:
        w0 = sum(TIER_W0_USD[t] for t in tiers)
        if n_pulses == 0:
            return [], w0
        diff = [0.0] * n_pulses
        for t in tiers:
            sa, sb = eq_map.get((a, t)), eq_map.get((b, t))
            if sa:
                for i in range(n_pulses):
                    diff[i] += sa[i]
            if sb:
                for i in range(n_pulses):
                    diff[i] -= sb[i]
        return [diff[0]] + [diff[i] - diff[i - 1] for i in range(1, n_pulses)], w0

    same_s = lambda x, y: (x > 0.0 and y > 0.0) or (x < 0.0 and y < 0.0) or (x == 0.0 and y == 0.0)
    c_pw, out = T_CRIT_V4 + Z_BETA_80, []
    for p_idx, (pid, grp, arm_a, arm_b) in enumerate(GLOBAL_PAIRS):
        inc, w0_all = _inc_for(arm_a, arm_b, TIERS)
        nw6, nwa = newey_west_tstat(inc, lag=NW_LAG_FIXED), newey_west_tstat(inc, lag=None)
        ci_lo, ci_hi = block_bootstrap_ci(inc, DEFAULT_BLOCK_LEN, DEFAULT_N_BOOT, MASTER_SEED + 600 + p_idx)
        mid = len(inc) // 2
        h1, h2, delta = float(sum(inc[:mid])), float(sum(inc[mid:])), nw6["sum"]
        strk_diff = sym_arm.get((arm_a, "STRKUSDT"), 0.0) - sym_arm.get((arm_b, "STRKUSDT"), 0.0)
        loso_p = [(s, delta - (sym_arm.get((arm_a, s), 0.0) - sym_arm.get((arm_b, s), 0.0))) for s in ALL_OPERABLE_23]
        l_vals, sgn = [v for _, v in loso_p], (1.0 if delta >= 0.0 else -1.0)
        w_sym, w_val = min(loso_p, key=lambda kv: (sgn * kv[1], kv[0]))
        l_same = all(v > 0.0 for v in l_vals) if delta > 0.0 else (all(v < 0.0 for v in l_vals) if delta < 0.0 else all(v == 0.0 for v in l_vals))
        mu_abs, s_hac = abs(nw6["mean"]), nw6["s_hac"]
        h_req = (math.ceil(((c_pw * s_hac) / mu_abs) ** 2) / 60.0) if (mu_abs > 1e-12 and s_hac > 0.0) else None
        mde = {lbl: round_clean(c_pw * s_hac * math.sqrt(max(float(n_pulses) if lbl == "current" else h * 60.0, 1.0)), 2) for lbl, h in (("current", uptime_h), ("72h", 72.0), ("168h", 168.0), ("336h", 336.0))}
        sc_d: dict[str, dict[str, Any]] = {}
        for sk, trs in (("small", SMALL_TIERS), ("large", LARGE_TIERS)):
            si, sw0 = _inc_for(arm_a, arm_b, trs)
            sn6, sna, sm = newey_west_tstat(si, lag=NW_LAG_FIXED), newey_west_tstat(si, lag=None), len(si) // 2
            sh1, sh2 = float(sum(si[:sm])), float(sum(si[sm:]))
            s_strk = sum(sym_tier.get((arm_a, t, "STRKUSDT"), 0.0) - sym_tier.get((arm_b, t, "STRKUSDT"), 0.0) for t in trs)
            sc_d[sk] = {"w0_usd": sw0, "delta_e_mtm_usd": round_clean(sn6["sum"], 4), "delta_bps_w0": round_clean(10_000.0 * sn6["sum"] / sw0 if sw0 > 0 else 0.0, 2), "t_nw_lag6": round_clean(sn6["t_nw"], 4), "t_nw_auto": round_clean(sna["t_nw"], 4), "h1_usd": round_clean(sh1, 4), "h2_usd": round_clean(sh2, 4), "h1_h2_same_sign": same_s(sh1, sh2), "ex_strk_delta_usd": round_clean(sn6["sum"] - s_strk, 4)}
        out.append({
            "pair_id": pid, "group": grp, "arm_a": arm_a, "arm_b": arm_b, "w0_usd": w0_all,
            "delta_e_mtm_usd": round_clean(delta, 4), "delta_bps_w0": round_clean(10_000.0 * delta / w0_all if w0_all > 0 else 0.0, 2),
            "t_nw_lag6": round_clean(nw6["t_nw"], 4), "p_nw_lag6": round_clean(nw6["p_two_sided_norm"], 6), "s_hac_lag6": round_clean(s_hac, 6), "passes_t_crit_lag6": abs(nw6["t_nw"]) >= T_CRIT_V4,
            "t_nw_auto": round_clean(nwa["t_nw"], 4), "nw_auto_lag": int(nwa["lag"]), "p_nw_auto": round_clean(nwa["p_two_sided_norm"], 6),
            "boot_ci95_usd": [round_clean(ci_lo, 4), round_clean(ci_hi, 4)], "boot_excludes_zero": (ci_lo > 0.0) or (ci_hi < 0.0),
            "h1_usd": round_clean(h1, 4), "h2_usd": round_clean(h2, 4), "h1_h2_same_sign": same_s(h1, h2),
            "ex_strk_delta_usd": round_clean(delta - strk_diff, 4), "strk_contrib_delta_usd": round_clean(strk_diff, 4),
            "loso": {"n_symbols_evaluated": len(ALL_OPERABLE_23), "loso_min_delta_usd": round_clean(min(l_vals), 4), "loso_max_delta_usd": round_clean(max(l_vals), 4), "loso_worst_dropped_sym": w_sym, "loso_worst_delta_usd": round_clean(w_val, 4), "loso_all_same_sign": l_same},
            "power": {"hours_required_tcrit": round_clean(h_req, 2) if h_req is not None else None, "hours_remaining_to_tcrit": round_clean(max(0.0, h_req - uptime_h), 2) if h_req is not None else None, "detectable_at_168h": (h_req is not None and h_req <= 168.0), "detectable_at_336h": (h_req is not None and h_req <= 336.0), "mde_usd": mde},
            "small": sc_d["small"], "large": sc_d["large"],
        })
    return out, n_pulses, sym_arm


def _build_decision_matrix(
    dataset: dict[str, Any], evolution: dict[str, Any], pairs: list[dict[str, Any]], sym_arm: dict[tuple[str, str], float],
    mod_a: dict[str, Any], mod_b: dict[str, Any], mod_c: dict[str, Any], mod_d: dict[str, Any], mod_e: dict[str, Any],
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    uptime_h, pmap = safe_float((dataset.get("meta") or {}).get("uptime_h")), {p["pair_id"]: p for p in pairs}
    r1_c, r2_c = (evolution.get("r1_17h_to_cur") or {}).get("current"), (evolution.get("r2_19h_to_cur") or {}).get("current") or {}
    if r1_c:
        r1_f = str(r1_c["verdict_code"]).startswith("FALSADO") or r1_c["run_10_20_t_nw"] <= -T_CRIT_V4
        r1_st = "SCAR_LOCK_FALSIFIED" if r1_f else ("ALIVE_EXPLORATORY_WAIT_168H" if r1_c["conditional_rules_passing"] > 0 else "UNDERPOWERED_INCONCLUSIVE")
        r1_ev = f"N_dedup={r1_c['dedup_physical_exact']}; run_10_20={r1_c['run_10_20_e1_bps']:+.2f}bp (t={r1_c['run_10_20_t_nw']:+.2f}), tp_p8={r1_c['tp_p8_e1_bps']:+.2f}bp (t={r1_c['tp_p8_t_nw']:+.2f}), cond_pass={r1_c['conditional_rules_passing']}/{r1_c['conditional_rules_total']}, L5_T2000>20%={r1_c['l5_tier2000_gt20pct_share_pct']:.1f}% [{r1_c['verdict_code']}]."
    else:
        r1_st, r1_ev = "UNDERPOWERED_INCONCLUSIVE", f"Frozen R1 JSON absent; raw BG-01={len((dataset.get('events_by_type') or {}).get('post_tp_first_hit_60s') or ())}."

    r2_ps = [p for p in pairs if p["group"] in ("R2_CAUSAL", "V2_V3_VS_REF")]
    r2_b = max(r2_ps, key=lambda p: abs(p["t_nw_lag6"])) if r2_ps else None
    v2_s = ((mod_b.get("cycle_flush_v2_autopsy") or {}).get("summary") or {}) if isinstance(mod_b, dict) else {}
    v3_g = ((mod_b.get("target_v3_enigma") or {}).get("grand_total_all_v3") or {}) if isinstance(mod_b, dict) else {}
    t0_h = safe_float(((mod_a.get("t0_stepper_hygiene") or {}).get("clean_window_h")))
    r2_pos = any(p["delta_e_mtm_usd"] > 0 and p["boot_excludes_zero"] and p["h1_h2_same_sign"] and p["loso"]["loso_all_same_sign"] for p in r2_ps)
    r2_st = "ALIVE_EXPLORATORY_WAIT_168H" if (r2_pos or (r2_b and r2_b["passes_t_crit_lag6"])) else "UNDERPOWERED_INCONCLUSIVE"
    v2_t = f", spared={v2_s['spared_babies_verdict']}" if "spared_babies_verdict" in v2_s else ""
    v3_t = f", V3_tp_rebound={safe_float(v3_g['tp_own_rebound_pct']):.1f}%" if "tp_own_rebound_pct" in v3_g else ""
    r2_ev = f"flushes={safe_int(r2_c.get('cycle_totals_global'))} (CycleV2={safe_int((r2_c.get('cycle_v2_flushes') or {}).get('total'))}{v2_t}), T0_clean={t0_h:.1f}h{v3_t}; max|t_NW6|={abs(r2_b['t_nw_lag6']):.2f} ({r2_b['pair_id']} {r2_b['delta_e_mtm_usd']:+.2f}$), M4M-M4F3={pmap['M4M-M4F3']['delta_e_mtm_usd']:+.2f}$ (ex-STRK {pmap['M4M-M4F3']['ex_strk_delta_usd']:+.2f}$)." if r2_b else "No R2 pairs."

    m4_m3, m5_m3, strk_m4 = pmap["M4Ref-M3Ref"], pmap["M5Ref-M3Ref"], sym_arm.get(("M4Ref", "STRKUSDT"), 0.0)
    emg_n = sum(1 for t in (dataset.get("trades") or ()) if t.get("exit_reason") == "PruneEmergency")
    liq_n = sum(1 for t in (dataset.get("trades") or ()) if t.get("exit_reason") == "IsolatedLiquidation")
    gap_pp = opt_float((((mod_c.get("m4ref_small_vs_large_and_l2_audit") or {}).get("gap_small_minus_large") or {}).get("pct_w0_gap_pp"))) if isinstance(mod_c, dict) else None
    r3_st = "ALIVE_EXPLORATORY_WAIT_168H" if (abs(strk_m4) >= 50.0 or any(p["boot_excludes_zero"] for p in pairs if p["group"] == "CROSS_UNIVERSE")) else "UNDERPOWERED_INCONCLUSIVE"
    r3_ev = f"M5Ref-M3Ref={m5_m3['delta_e_mtm_usd']:+.2f}$ (t6={m5_m3['t_nw_lag6']:+.2f}), M4Ref-M3Ref={m4_m3['delta_e_mtm_usd']:+.2f}$ -> ex-STRK={m4_m3['ex_strk_delta_usd']:+.2f}$ (M4Ref STRK={strk_m4:+.2f}${f', M4Ref_Sm-Lg={gap_pp:+.2f}pp' if gap_pp is not None else ''}); PruneEmg={emg_n}, Liqs={liq_n}."

    pa01, qa = (dataset.get("events_by_type") or {}).get("post_abort_15s") or [], dataset.get("queue_abort_stats") or {}
    wf_vals = [v for e in pa01 if e.get("would_fill_ms") is not None and (v := opt_float(e.get("mo_15s_bbo_bps"))) is not None]
    wf_m, qa_ok = (sum(wf_vals) / len(wf_vals) if wf_vals else 0.0), (safe_int(qa.get("non_tier100")) == 0 and safe_int(qa.get("zero_cancelled")) == 0)
    fa_m = (mod_d.get("false_aborts_vs_adverse_selection_matrix") or {}) if isinstance(mod_d, dict) else {}
    fa_e1, fa_c = opt_float((fa_m.get("overall") or {}).get("ev_e1_bps")), fa_m.get("candidate_relaxations") or {}
    rlx_p, rlx_t = sum(1 for v in fa_c.values() if isinstance(v, dict) and v.get("verdict") == "RELAX_CANDIDATE_STAGE2"), len(fa_c)
    z8_pct = opt_float(((((mod_d.get("pa02_and_bc01_audit") or {}).get("bc01_slot_veto_and_zombie_congestion") or {}).get("zombie_concentration") or {}).get("zombies_ge8h_vetoes_pct"))) if isinstance(mod_d, dict) else None
    r4_st = "ALIVE_EXPLORATORY_WAIT_168H" if (rlx_p > 0 or (rlx_t == 0 and len(wf_vals) >= 30 and wf_m >= 1.0)) else ("SCAR_LOCK_FALSIFIED" if ((rlx_t > 0 and rlx_p == 0 and wf_m < 0.0) or (len(wf_vals) >= 30 and wf_m < 0.0)) else ("HYGIENE_PASS_MONITOR" if qa_ok else "UNDERPOWERED_INCONCLUSIVE"))
    fa_n = f", E1={fa_e1:+.2f}bp, relax={rlx_p}/{rlx_t}" if fa_e1 is not None else (f", relax={rlx_p}/{rlx_t}" if rlx_t else "")
    r4_ev = f"PA-01={len(pa01)} (would_fill={len(wf_vals)}, mean_mo15={wf_m:+.2f}bp{fa_n}); queue_abort={safe_int(qa.get('total'))} (nonT100={safe_int(qa.get('non_tier100'))}, zeroCxl={safe_int(qa.get('zero_cancelled'))}{f', BC01_z>=8h={z8_pct:.1f}%' if z8_pct is not None else ''})."

    tr_8h = [t for t in (dataset.get("trades") or ()) if safe_int(t.get("hold_ns")) >= EIGHT_HOURS_NS]
    bz_ok, op_z = sum(1 for t in tr_8h if t.get("has_best_bbo_8h")), sum(1 for op in (dataset.get("open_positions") or ()) if safe_float(op.get("hold_secs")) >= 28800.0)
    f15 = sum(safe_int(s.get("manual_reserve_e8")) for s in ((dataset.get("latest_state") or {}).get("snapshots") or ())) / E8
    bz_g = ((mod_e.get("bz02_breakeven_decay_counterfactual") or {}).get("counterfactual_grid") or {}) if isinstance(mod_e, dict) else {}
    bz_p = sum(1 for v in bz_g.values() if isinstance(v, dict) and v.get("verdict") == "CANDIDATE_STAGE2")
    bz_r = max((safe_int(v.get("open_zombies_rescued_cnt")) for v in bz_g.values() if isinstance(v, dict) and safe_float(v.get("tau_bps"), 4.0) < 4.0), default=0)
    r5_s = (mod_e.get("r5_fondo15_one_to_one_simulation") or {}) if isinstance(mod_e, dict) else {}
    r5_m = (r5_s.get("manual_arms_real") or {}).get("rules") or {}
    r5_all = [v for c in ("manual_arms_real", "ref_arms_shadow", "combined_manual_plus_ref") for v in ((r5_s.get(c) or {}).get("rules") or {}).values() if isinstance(v, dict)]
    r5_mp, r5_ap = sum(1 for v in r5_m.values() if isinstance(v, dict) and v.get("gate_pass")), sum(1 for v in r5_all if v.get("gate_pass"))
    r5_st = "ALIVE_EXPLORATORY_WAIT_168H" if (bz_p > 0 or r5_ap > 0) else ("SCAR_LOCK_FALSIFIED" if ((bz_g or r5_all) and len(tr_8h) > 0) else ("UNDERPOWERED_INCONCLUSIVE" if (len(tr_8h) > 0 or op_z > 0) else "HYGIENE_PASS_MONITOR"))
    r5_ev = f"closed>=8h={len(tr_8h)} (BZ-02={bz_ok}/{len(tr_8h)}{f', rescued={bz_r}, cand={bz_p}' if bz_g else ''}), open_zombies>=8h={op_z}, Fondo1/5_live=${f15:.2f}{f', R5_gates={r5_mp}/{len(r5_m)}' if r5_m else ''}."

    matrix = {
        "R1_WIN_CEILINGS": {"status": r1_st, "evidence_summary": r1_ev, "action_before_168h": ACTION_PROHIBIDO, "blind_gate_criteria_168h_336h": "Scar-lock F07: reopen only if blind >=168h E1>0, t_NW>=4.1806, >=1 conditional rule passes Holm+placebo+LOSO."},
        "R2_CYCLES_V2_V3_STEPPER": {"status": r2_st, "evidence_summary": r2_ev, "action_before_168h": ACTION_PROHIBIDO, "blind_gate_criteria_168h_336h": "Blind >=168h (rec 336h): ex-liq & ex-STRK t_NW(lag=6)>=4.1806, boot95!=0, H1/H2 same sign, LOSO all same sign, taker_fee/VL<=25%, drift=0."},
        "R3_UNIVERSES_STRK_L2A": {"status": r3_st, "evidence_summary": r3_ev, "action_before_168h": ACTION_PROHIBIDO, "blind_gate_criteria_168h_336h": "Blind >=168h: Cross-Universe delta holds ex-STRK & 23/23 LOSO with t_NW>=4.1806; L2A net saved > false-positive cost."},
        "R4_PA01_QUEUE_ABORTS": {"status": r4_st, "evidence_summary": r4_ev, "action_before_168h": ACTION_PROHIBIDO, "blind_gate_criteria_168h_336h": "Blind >=168h: PA-01 would-fill counterfactual beats VIP0+spread by >=+2bp net across H1/H2 & LOSO; BUG-07 stays 100% Tier100."},
        "R5_ZOMBIES_BZ02_F15": {"status": r5_st, "evidence_summary": r5_ev, "action_before_168h": ACTION_PROHIBIDO, "blind_gate_criteria_168h_336h": "Blind >=168h/336h: BZ-02 >=8h rule beats hold-to-TP net of taker+funding over >=100 closed zombies, H1/H2 & LOSO; Fondo 1/5 never drains VL."},
    }
    top = max(pairs, key=lambda p: abs(p["t_nw_lag6"])) if pairs else None
    stage = "STAGE1_EXPLORATORY_42H" if uptime_h < 72.0 else ("STAGE1_EXPLORATORY_72H" if uptime_h < 168.0 else ("STAGE2_BLIND_OOS_168H" if uptime_h < 336.0 else "STAGE3_BLIND_OOS_336H"))
    return matrix, {
        "stage": stage, "promotion_forbidden_lt_168h": bool(uptime_h < 168.0), "any_pair_passes_t_crit_lag6": any(p["passes_t_crit_lag6"] for p in pairs),
        "max_abs_t_nw_lag6": round_clean(abs(top["t_nw_lag6"]), 4) if top else 0.0, "max_abs_t_nw_lag6_pair_id": top["pair_id"] if top else "",
        "max_abs_t_nw_auto": round_clean(max((abs(p["t_nw_auto"]) for p in pairs), default=0.0), 4),
        "hours_to_168h_gate": round_clean(max(0.0, 168.0 - uptime_h), 2), "hours_to_336h_gate": round_clean(max(0.0, 336.0 - uptime_h), 2),
    }


def run_mod_f(
    dataset: dict[str, Any], r1_cur: dict[str, Any] | None, r2_cur: dict[str, Any] | None,
    r1_base: dict[str, Any] | None, r2_base: dict[str, Any] | None,
    mod_a: dict[str, Any], mod_b: dict[str, Any], mod_c: dict[str, Any], mod_d: dict[str, Any], mod_e: dict[str, Any],
) -> dict[str, Any]:
    """Execute Q6: 17h/19h->current evolution, 17-pair HAC/bootstrap/LOSO/power & V4.4 decision matrix."""
    evolution = _build_evolution(dataset, r1_cur, r2_cur, r1_base, r2_base, mod_a)
    pairs, n_pulses, sym_arm = _build_global_pairs(dataset)
    matrix, epistemic = _build_decision_matrix(dataset, evolution, pairs, sym_arm, mod_a, mod_b, mod_c, mod_d, mod_e)
    return {
        "stats_params": {"n_pulses": n_pulses, "uptime_h": round_clean(safe_float((dataset.get("meta") or {}).get("uptime_h")), 4), "t_crit": T_CRIT_V4, "z_beta": Z_BETA_80, "alpha": ALPHA_V4, "power_target": POWER_TARGET, "m_cum_ref": M_CUM_REF, "nw_lag_fixed": NW_LAG_FIXED, "block_len": DEFAULT_BLOCK_LEN, "n_boot": DEFAULT_N_BOOT, "seed_base": MASTER_SEED + 600},
        "evolution_19h_to_cur": evolution, "global_inference_pairs": pairs, "v44_decision_matrix": matrix, "epistemic_verdict": epistemic,
    }
