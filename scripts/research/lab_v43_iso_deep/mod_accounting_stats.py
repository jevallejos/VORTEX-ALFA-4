"""Exact E8 CycleFlush accounting, Holm thresholds, placebo 500x, and G1-G7 gates."""

import hashlib, json, math, random
from typing import Any
from . import (
    COHORT_ALL_CYCLE_FORTRESS, COHORT_DEDUP_EX_V2, COHORT_F3, FRICTIONS,
    H1_MAX_PULSE, LARGE_TIERS, NS_PER_SEC, SMALL_TIERS, TIERS,
)

LOSO_REQ_SYMS = ("EDENUSDT", "RIVERUSDT", "ENAUSDT", "FILUSDT", "1000PEPEUSDT")
DIRECT_CUT_RULES = {"M3_FAST_DROP_500_15M": "BE_500", "M3_SILENT_GRINDER_945": "BE_945", "M4_VET_ZOMBIE_48H_945": "BE_945"}
_CF_KEYS = (("total_g_c_e8", "g_c_e8"), ("total_l_red_e8", "l_red_e8"), ("total_liq_debt_after_e8", "liq_debt_after_e8"),
            ("total_debt_paid_e8", "debt_paid_e8"), ("total_vlock_delta_e8", "vlock_delta_e8"), ("total_retain_e8", "retain_e8"))
_EFF_FIELDS = ("delta_mtm_pes_e8", "delta_mtm_neu_e8", "delta_mtm_opt_e8", "delta_realized_e8", "delta_upnl_e8", "saved_liq_e8", "fa_loss_e8")
_BUCKET_FIELDS = ("delta_mtm_neu_e8", "delta_realized_e8", "fa_loss_e8", "saved_liq_e8")
_BE_LEVEL = {"M3_FAST_DROP_500_15M": "L500", "M3_SILENT_GRINDER_945": "L945", "M4_VET_ZOMBIE_48H_945": "L945"}


def _get(obj: Any, key: str, default: Any = None) -> Any:
    return obj.get(key, default) if isinstance(obj, dict) else getattr(obj, key, default)

def _sum_i(seq: list[dict], key: str) -> int:
    return sum(int(e.get(key, 0)) for e in seq)

def t_crit_holm(m_cum: int, alpha: float = 0.01, floor: float = 3.50) -> float:
    """Two-sided Holm critical z via 120-step bisection on erfc(t / sqrt(2))."""
    if m_cum <= 0:
        return float(floor)
    target, lo, hi, inv_s2 = float(alpha) / float(m_cum), 0.0, 20.0, 1.0 / math.sqrt(2.0)
    for _ in range(120):
        mid = 0.5 * (lo + hi)
        if math.erfc(mid * inv_s2) > target:
            lo = mid
        else:
            hi = mid
    return max(float(floor), 0.5 * (lo + hi))

def count_non_finite(obj: Any) -> int:
    """Recursively count non-finite floats across dicts, lists, tuples, sets."""
    count, stack = 0, [obj]
    while stack:
        cur = stack.pop()
        if isinstance(cur, float):
            count += int(not math.isfinite(cur))
        elif isinstance(cur, dict):
            for k, v in cur.items():
                stack.extend((k, v))
        elif isinstance(cur, (list, tuple, set, frozenset)):
            stack.extend(cur)
    return count

def settle_cycle_flush_e8(g_c_e8: int, l_red_e8: int, liq_debt_e8: int) -> dict:
    """Execute exact integer CycleFlush NET_50_50 + Liq-Debt carve-out."""
    g_c, l_red, debt_out = int(g_c_e8), max(0, int(l_red_e8)), max(0, int(liq_debt_e8))
    eligible = (g_c > 0) and (10_000 * l_red <= 3_500 * g_c)
    if eligible:
        net = g_c - l_red
        debt_paid = min(net, debt_out)
        dist = net - debt_paid
        vlock_delta, retain = dist // 2, dist - dist // 2
        drift = g_c - (l_red + debt_paid + vlock_delta + retain)
    else:
        net = debt_paid = dist = vlock_delta = retain = drift = 0
    return {"eligible": eligible, "g_c_e8": g_c, "l_red_e8": l_red, "theta_bps": (10_000 * l_red // g_c) if g_c > 0 else -1,
            "net_e8": net, "debt_paid_e8": debt_paid, "dist_e8": dist, "vlock_delta_e8": vlock_delta,
            "retain_e8": retain, "liq_debt_after_e8": debt_out - debt_paid, "drift_e8": drift}

def _iter_open_positions(snap: Any) -> dict[tuple[str, str], list[Any]]:
    raw = _get(snap, "open_positions", ())
    by_pf: dict[tuple[str, str], list[Any]] = {}
    items = raw.items() if isinstance(raw, dict) else ((None, p) for p in raw)
    for k, v in items:
        seq = v if isinstance(v, (list, tuple)) else (v,)
        ka, kt = (k[0], k[1]) if isinstance(k, tuple) and len(k) == 2 else ("", "")
        for pos in seq:
            by_pf.setdefault((str(_get(pos, "arm", ka)), str(_get(pos, "tier", kt))), []).append(pos)
    return by_pf

def _get_portfolio(portfolios: Any, arm: str, tier: str) -> Any:
    if isinstance(portfolios, dict):
        for key in ((arm, tier), f"{arm}:{tier}", f"{arm}|{tier}"):
            if key in portfolios:
                return portfolios[key]
    return {}

def simulate_cycle_flush_e8(snap_98h: Any, effects: list[dict], cohort_arms: tuple[str, ...] = COHORT_F3) -> dict:
    """Compare Baseline vs Route_Gc vs Route_LiqDebt CycleFlush in exact E8."""
    portfolios, eof_ts_ns = _get(snap_98h, "portfolios", {}), int(_get(snap_98h, "eof_ts_ns", 0))
    open_by_pf = _iter_open_positions(snap_98h)
    eff_by_pf: dict[tuple[str, str], list[dict]] = {}
    for eff in effects:
        key = (str(eff.get("arm", "")), str(eff.get("tier", "")))
        if key[0] in cohort_arms:
            eff_by_pf.setdefault(key, []).append(eff)

    modes = ("Baseline", "Route_Gc", "Route_LiqDebt")
    zkeys = ("eligible_count", "total_liq_debt_before_e8", "total_vault_locked_after_e8",
             "observed_flushes_total", "projected_flushes_total", "max_abs_drift_e8") + tuple(ak for ak, _ in _CF_KEYS)
    agg = {m: {k: 0 for k in zkeys} for m in modes}
    details: list[dict[str, Any]] = []
    tot_cut_sum = tot_foregone_tp = tot_l_red_removed = 0

    for arm in cohort_arms:
        for tier in TIERS:
            pf = _get_portfolio(portfolios, arm, tier)
            g_c_b, debt_b = int(_get(pf, "g_c_e8", 0)), int(_get(pf, "liq_debt_outstanding_e8", 0))
            vlock_b, flushes_b = int(_get(pf, "vault_locked_e8", 0)), int(_get(pf, "flushes", 0))
            aged_red: dict[str, int] = {}
            l_red_b = 0
            for pos in open_by_pf.get((arm, tier), ()):
                upnl = int(_get(pos, "upnl_e8", 0))
                if int(_get(pos, "entry_ts_ns", 0)) + 1800 * NS_PER_SEC <= eof_ts_ns and upnl < 0:
                    l_red_b += -upnl
                    if uid := str(_get(pos, "uid", "")):
                        aged_red[uid] = aged_red.get(uid, 0) + (-upnl)
            cut_sum = cut_loss = cut_gain = foregone_tp = l_red_rem = 0
            seen: set[str] = set()
            for eff in eff_by_pf.get((arm, tier), ()):
                uid = str(eff.get("uid", ""))
                if uid and (uid in seen or seen.add(uid)):  # type: ignore[func-returns-value]
                    continue
                l_red_rem += aged_red.get(uid, 0)
                cut_net, d_real = int(eff.get("cut_net_e8", 0)), int(eff.get("delta_realized_e8", 0))
                foregone_tp += max(0, cut_net - d_real) if eff.get("is_tp_sac") else 0
                cut_sum, cut_loss, cut_gain = cut_sum + cut_net, cut_loss + max(0, -cut_net), cut_gain + max(0, cut_net)

            tot_cut_sum, tot_foregone_tp, tot_l_red_removed = tot_cut_sum + cut_sum, tot_foregone_tp + foregone_tp, tot_l_red_removed + l_red_rem
            l_red_cf = max(0, l_red_b - l_red_rem)
            inputs = {"Baseline": (g_c_b, l_red_b, debt_b), "Route_Gc": (g_c_b + cut_sum - foregone_tp, l_red_cf, debt_b),
                      "Route_LiqDebt": (g_c_b + cut_gain - foregone_tp, l_red_cf, debt_b + cut_loss)}
            row: dict[str, Any] = {"arm": arm, "tier": tier, "vlock_base_e8": vlock_b}
            for mode in modes:
                g_c_in, l_red_in, debt_in = inputs[mode]
                s, m_a = settle_cycle_flush_e8(g_c_in, l_red_in, debt_in), agg[mode]
                row[mode] = s
                for ak, sk in _CF_KEYS:
                    m_a[ak] += s[sk]
                m_a["eligible_count"] += int(s["eligible"])
                m_a["total_liq_debt_before_e8"] += max(0, int(debt_in))
                m_a["total_vault_locked_after_e8"] += vlock_b + s["vlock_delta_e8"]
                m_a["observed_flushes_total"] += flushes_b
                m_a["projected_flushes_total"] += flushes_b + int(s["eligible"])
                m_a["max_abs_drift_e8"] = max(m_a["max_abs_drift_e8"], abs(s["drift_e8"]))
            details.append(row)

    return {"cohort_arms": list(cohort_arms), "n_portfolios": len(details), "Baseline": agg["Baseline"],
            "Route_Gc": agg["Route_Gc"], "Route_LiqDebt": agg["Route_LiqDebt"], "cut_sum_e8": tot_cut_sum,
            "foregone_tp_e8": tot_foregone_tp, "l_red_removed_e8": tot_l_red_removed,
            "max_abs_drift_e8": max(agg[m]["max_abs_drift_e8"] for m in modes), "details": details}

def run_placebo_500x(
    pool_by_stratum: dict[tuple[str, str, str, str], list[int]], obs_k_by_stratum: dict[tuple[str, str, str, str], int],
    obs_e8: int, seed: int, n_perm: int = 500,
    cut_pool_by_stratum: dict[tuple[str, str, str, str], list[int]] | None = None,
    obs_cut_k_by_stratum: dict[tuple[str, str, str, str], int] | None = None,
) -> dict:
    """Deterministic stratified permutation without replacement (seed-controlled)."""
    rng = random.Random(seed)
    pools = [(pool_by_stratum, obs_k_by_stratum)] + ([(cut_pool_by_stratum, obs_cut_k_by_stratum)] if cut_pool_by_stratum and obs_cut_k_by_stratum else [])
    active = [(p[s], min(int(km[s]), len(p[s]))) for p, km in pools for s in sorted(km) if km[s] > 0 and p.get(s)]
    sims = [sum(sum(rng.sample(pool, k)) for pool, k in active) for _ in range(n_perm)]
    ge_count = sum(1 for total in sims if total >= obs_e8)
    mean_sim = (sum(sims) / float(len(sims))) if sims else 0.0
    std_sim = math.sqrt(sum((x - mean_sim) ** 2 for x in sims) / float(len(sims) - 1)) if len(sims) > 1 else 0.0
    return {"n_perm": n_perm, "seed": seed, "obs_e8": int(obs_e8), "ge_count": ge_count, "mean_sim_e8": mean_sim,
            "std_sim_e8": std_sim, "p_placebo": float(1 + ge_count) / float(n_perm + 1),
            "z_placebo": ((float(obs_e8) - mean_sim) / std_sim) if std_sim > 0.0 else 0.0}

def _extract_closed_trades(snap: Any) -> list[Any]:
    for attr in ("closed_trades", "trades", "closed_positions", "positions"):
        if (raw := (_get(snap, attr, None) if snap is not None else None)) is not None:
            seq = list(raw.values()) if isinstance(raw, dict) else list(raw)
            return [t for t in seq if not bool(_get(t, "is_open", False))] if attr == "positions" else seq
    return []

def _trade_flag(trade: Any, flag_key: str, match_set: tuple[str, ...], substr: bool = False) -> bool:
    if bool(_get(trade, flag_key, False)):
        return True
    reason = str(_get(trade, "exit_reason", _get(trade, "close_reason", _get(trade, "outcome", "")))).upper()
    return any(m in reason for m in match_set) if substr else reason in match_set

def _count_cohort_tps(snap: Any, cohort_arms: tuple[str, ...], extra_diag: dict | None = None) -> tuple[int, int]:
    if trades := _extract_closed_trades(snap):
        tps = [t for t in trades if str(_get(t, "arm", "")) in cohort_arms and _trade_flag(t, "is_tp", ("TP", "TAKE_PROFIT", "TAKEPROFIT"))]
        return len(tps), sum(1 for t in tps if str(_get(t, "symbol", "")) != "EDENUSDT")
    if extra_diag and "f3_total_tps" in extra_diag:
        tot = int(extra_diag.get("f3_total_tps", 0))
        return tot, int(extra_diag.get("f3_ex_eden_tps", tot))
    pfs = _get(snap, "portfolios", {}) if snap is not None else {}
    tot = sum(int(_get(_get_portfolio(pfs, a, t), "tps", _get(_get_portfolio(pfs, a, t), "tp_count", 0))) for a in cohort_arms for t in TIERS)
    return tot, tot

def _summarize_cohort_effects(eb_fric: dict[str, list[dict]], cohort_arms: tuple[str, ...], total_tps: int) -> dict[str, dict[str, Any]]:
    arm_set, out = set(cohort_arms), {}
    for fric, _bps in FRICTIONS:
        effs = [e for e in eb_fric.get(fric, ()) if e.get("arm") in arm_set]
        tp_sac = sum(1 for e in effs if e.get("is_tp_sac"))
        clusters = {e.get("neff_cluster_id") if e.get("neff_cluster_id") is not None else e.get("uid") for e in effs if e.get("is_liq_avoided")}
        out[fric] = {**{f: _sum_i(effs, f) for f in _EFF_FIELDS}, "n_actions": len(effs),
                     "liqs_avoided": sum(1 for e in effs if e.get("is_liq_avoided")), "neff_avoided": len(clusters),
                     "tp_sac_count": tp_sac, "tp_sac_pct": (100.0 * tp_sac / float(total_tps)) if total_tps > 0 else 0.0}
    return out

def _bucket_stats(effs: list[dict]) -> dict[str, int]:
    return {**{f: _sum_i(effs, f) for f in _BUCKET_FIELDS}, "n_actions": len(effs), "liqs_avoided": sum(1 for e in effs if e.get("is_liq_avoided"))}

def _portfolio_mtm_e8(pf: Any, open_pos: list[Any]) -> int:
    if _get(pf, "equity_mtm_e8", None) is not None and _get(pf, "w0_e8", None) is not None:
        return int(_get(pf, "equity_mtm_e8")) - int(_get(pf, "w0_e8"))
    for key in ("mtm_pnl_e8", "net_mtm_e8", "total_pnl_e8"):
        if (val := _get(pf, key, None)) is not None:
            return int(val)
    if (realized := _get(pf, "realized_pnl_e8", _get(pf, "realized_e8", None))) is not None:
        upnl = _get(pf, "upnl_e8", None)
        return int(realized) + (int(upnl) if upnl is not None else sum(int(_get(p, "upnl_e8", 0)) for p in open_pos))
    eq = _get(pf, "equity_e8", None)
    return (int(eq) + int(_get(pf, "vault_locked_e8", 0)) - int(_get(pf, "initial_capital_e8", 0))) if eq is not None else 0

def _to_pct(val: Any, is_bps: bool = False, is_pct: bool = False) -> float:
    v = float(val)
    return v / 100.0 if (is_bps or v > 100.0) else (v if is_pct or v > 1.0 else v * 100.0)

def _lookup_be_pct(be_table: dict, cand_id: str) -> tuple[bool, str | None, float | None]:
    rule_key = DIRECT_CUT_RULES.get(cand_id)
    if not rule_key or not be_table:
        return False, None, None
    lkey, num = _BE_LEVEL[cand_id], rule_key.split("_")[1]
    for scen in ("empirical_f3", "prompt_ref", "theo_5x_1944_5", "theo_5x_2000_13"):
        sub = be_table.get(scen)
        if isinstance(sub, dict) and isinstance(sub.get(lkey), dict) and sub[lkey].get("Base") is not None:
            v = float(sub[lkey]["Base"])
            if scen != "empirical_f3" or (0.0 < v < 1.0):
                return True, rule_key, _to_pct(v)
    entry = be_table.get(rule_key, be_table.get(lkey, be_table.get(num, be_table.get(int(num)))))
    if isinstance(entry, (int, float)):
        return True, rule_key, _to_pct(entry)
    if isinstance(entry, dict):
        for k in ("be_base_pct", "base_pct", "be_pct", "pct", "be_base_bps", "base_bps", "be_bps", "bps", "Base"):
            if entry.get(k) is not None:
                return True, rule_key, _to_pct(entry[k], "bps" in k, "pct" in k)
    return True, rule_key, None

def _compute_loso(snap_98h: Any, f3_base: list[dict], tot_neu: int) -> tuple[int, int, str, dict[str, int]]:
    syms = set(LOSO_REQ_SYMS) | {str(e["symbol"]) for e in f3_base if e.get("is_liq_avoided") and e.get("symbol")}
    syms |= {str(_get(t, "symbol")) for t in _extract_closed_trades(snap_98h)
             if str(_get(t, "arm", "")) in COHORT_F3 and _trade_flag(t, "is_liq", ("LIQ",), substr=True) and _get(t, "symbol")}
    sym_neu: dict[str, int] = {}
    for e in f3_base:
        sym_neu[str(e.get("symbol", ""))] = sym_neu.get(str(e.get("symbol", "")), 0) + int(e.get("delta_mtm_neu_e8", 0))
    loso_by_sym = {s: tot_neu - sym_neu.get(s, 0) for s in sorted(syms)}
    worst = min(sorted(syms), key=lambda s: (loso_by_sym[s], s))
    return len(syms), loso_by_sym[worst], worst, loso_by_sym

def _eval_v41(supports_v41: bool, res_v41: dict | None, snap_v41: Any) -> dict[str, Any]:
    if not (supports_v41 and res_v41 is not None):
        return {"supports_v41": supports_v41, "status": "N/A_42H", "v41_delta_mtm_neu_e8": None, "v41_liqs_avoided": None, "v41_tp_sac_pct": "N/A_42H", "v41_n_actions": 0}
    raw_effs = list(res_v41.get("effects_by_friction", {}).get("Base", ()))
    has_f3 = any(e.get("arm") in COHORT_F3 for e in raw_effs) or any(str(_get(t, "arm", "")) in COHORT_F3 for t in _extract_closed_trades(snap_v41))
    arms = COHORT_F3 if has_f3 else tuple(sorted({str(e.get("arm", "")) for e in raw_effs} | {str(_get(t, "arm", "")) for t in _extract_closed_trades(snap_v41)}))
    effs = [e for e in raw_effs if e.get("arm") in set(arms)]
    tps, _ = _count_cohort_tps(snap_v41, arms, res_v41.get("extra_diagnostics"))
    tp_sac = sum(1 for e in effs if e.get("is_tp_sac"))
    return {"supports_v41": True, "status": "EVALUATED", "v41_cohort_arms": list(arms),
            "v41_delta_mtm_neu_e8": _sum_i(effs, "delta_mtm_neu_e8"),
            "v41_liqs_avoided": sum(1 for e in effs if e.get("is_liq_avoided")),
            "v41_tp_sac_pct": (100.0 * tp_sac / float(tps)) if tps > 0 else 0.0, "v41_n_actions": len(effs)}

def aggregate_candidate(
    cand_id: str, cand_idx: int, res_98h: dict, res_v41: dict | None, snap_98h: Any, snap_v41: Any, be_table: dict,
) -> dict:
    """Aggregate F3/cohort metrics, LOSO, H1/H2, CycleFlush, Placebo 500x, and G1-G7."""
    extra_diag, eb_fric = (res_98h.get("extra_diagnostics") or {}), res_98h.get("effects_by_friction", {})
    f3_tps, f3_ex_eden_tps = _count_cohort_tps(snap_98h, COHORT_F3, extra_diag)
    f3_summary = _summarize_cohort_effects(eb_fric, COHORT_F3, f3_tps)
    f3_base = [e for e in eb_fric.get("Base", ()) if e.get("arm") in COHORT_F3]
    base_m, s25_m = f3_summary["Base"], f3_summary["Stress_25"]
    tot_neu, tot_real = base_m["delta_mtm_neu_e8"], base_m["delta_realized_e8"]
    small_b, large_b = _bucket_stats([e for e in f3_base if e.get("tier") in SMALL_TIERS]), _bucket_stats([e for e in f3_base if e.get("tier") in LARGE_TIERS])
    open_by_pf, pfs = _iter_open_positions(snap_98h), _get(snap_98h, "portfolios", {})
    gap_before = (sum(_portfolio_mtm_e8(_get_portfolio(pfs, a, t), open_by_pf.get((a, t), [])) for a in COHORT_F3 for t in LARGE_TIERS)
                  - sum(_portfolio_mtm_e8(_get_portfolio(pfs, a, t), open_by_pf.get((a, t), [])) for a in ("M1_Ref", "M4_Ref") for t in LARGE_TIERS))
    gap_after = gap_before + large_b["delta_mtm_neu_e8"]
    eden_effs = [e for e in f3_base if e.get("symbol") == "EDENUSDT"]
    eden_b = _bucket_stats(eden_effs)
    ex_eden_neu, ex_eden_real = tot_neu - eden_b["delta_mtm_neu_e8"], tot_real - eden_b["delta_realized_e8"]
    ex_eden_tp_sac = base_m["tp_sac_count"] - sum(1 for e in eden_effs if e.get("is_tp_sac"))
    ex_eden_tp_sac_pct = (100.0 * ex_eden_tp_sac / float(f3_ex_eden_tps)) if f3_ex_eden_tps > 0 else 0.0
    loso_folds, loso_min_e8, loso_worst_sym, loso_by_sym = _compute_loso(snap_98h, f3_base, tot_neu)
    h1_e8 = sum(int(e.get("delta_mtm_neu_e8", 0)) for e in f3_base if int(e.get("decision_pulse", 0)) <= H1_MAX_PULSE)
    h2_e8 = tot_neu - h1_e8
    h1_h2_cls = ("BOTH_POS" if (h1_e8 >= 0 and h2_e8 > 0) else "H1_NEG_H2_POS" if (h1_e8 < 0 and h2_e8 > 0)
                 else "H1_POS_H2_NEG" if (h1_e8 > 0 and h2_e8 <= 0) else "BOTH_NEG")
    cycle_flush = simulate_cycle_flush_e8(snap_98h, f3_base, COHORT_F3)
    max_drift = max(abs(small_b["delta_mtm_neu_e8"] + large_b["delta_mtm_neu_e8"] - tot_neu),
                    abs(eden_b["delta_mtm_neu_e8"] + ex_eden_neu - tot_neu), cycle_flush["max_abs_drift_e8"])
    supports_v41 = bool(res_98h.get("supports_v41", False))
    v41_info = _eval_v41(supports_v41, res_v41, snap_v41)
    placebo = run_placebo_500x(
        res_98h.get("placebo_pool_by_stratum", {}), res_98h.get("placebo_obs_k_by_stratum", {}),
        int(res_98h.get("placebo_obs_e8", tot_neu)), seed=42 + int(cand_idx), n_perm=500,
        cut_pool_by_stratum=res_98h.get("placebo_cut_pool_by_stratum"), obs_cut_k_by_stratum=res_98h.get("placebo_obs_cut_k_by_stratum"),
    )
    is_cut_rule, be_key, be_pct = _lookup_be_pct(be_table, cand_id)
    cut_effs = [e for e in f3_base if str(e.get("action", "")).startswith("CUT") or int(e.get("cut_net_e8", 0)) != 0]
    n_cuts, saved_cnt = len(cut_effs), sum(1 for e in cut_effs if e.get("is_liq_avoided"))
    p_liq_cond = (100.0 * saved_cnt / float(n_cuts)) if n_cuts > 0 else 0.0
    g1 = (tot_neu > 0) and (tot_real > 0) and (s25_m["delta_mtm_neu_e8"] > 0) and (s25_m["delta_realized_e8"] > 0)
    g2, g3 = (ex_eden_neu > 0) and (ex_eden_real > 0), (base_m["tp_sac_pct"] <= 4.0) and (ex_eden_tp_sac_pct <= 4.0)
    g4, g5 = (loso_min_e8 > 0), ((h1_e8 >= 0) and (h2_e8 > 0))
    g6 = (placebo["p_placebo"] < 0.05) and ((not is_cut_rule) or (be_pct is not None and p_liq_cond > be_pct))
    g7 = True if not supports_v41 else (v41_info["v41_delta_mtm_neu_e8"] is not None and v41_info["v41_delta_mtm_neu_e8"] >= 0)
    gates = {"G1": g1, "G2": g2, "G3": g3, "G4": g4, "G5": g5, "G6": g6, "G7": g7}
    verdict = "PASS_PREREG_TRACK_B_5890" if all(gates.values()) else ("WATCH_CONDITIONAL" if (g1 and g2 and g3) else "FALSADO_SCAR_LOCK")
    rule_spec = res_98h.get("rule_spec", {"cand_id": cand_id})
    sha = hashlib.sha256(json.dumps(rule_spec, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    nocd = res_98h.get("no_cd_ablation")
    f3_out = {
        "by_friction": f3_summary, "small": small_b, "large": large_b, "large_scale_gap_before_e8": gap_before,
        "large_scale_gap_after_e8": gap_after, "large_recovers_vs_ref": gap_after >= 0,
        "eden_mtm_neu_e8": eden_b["delta_mtm_neu_e8"], "ex_eden_mtm_neu_e8": ex_eden_neu, "eden_realized_e8": eden_b["delta_realized_e8"],
        "ex_eden_realized_e8": ex_eden_real, "ex_eden_tp_sac_count": ex_eden_tp_sac, "ex_eden_tp_sac_pct": ex_eden_tp_sac_pct,
        "eden_share_pct": (100.0 * eden_b["delta_mtm_neu_e8"] / float(tot_neu)) if tot_neu != 0 else 0.0,
        "loso_folds": loso_folds, "loso_min_e8": loso_min_e8, "loso_worst_symbol": loso_worst_sym, "loso_by_symbol": loso_by_sym,
        "h1_e8": h1_e8, "h2_e8": h2_e8, "h1_h2_class": h1_h2_cls, "f3_total_tps": f3_tps, "f3_ex_eden_total_tps": f3_ex_eden_tps,
        "be_decay_ge48h_count": sum(1 for e in f3_base if e.get("is_be_decay_ge48h")), "proxy_1m_count": sum(1 for e in f3_base if e.get("is_proxy_1m")),
        "max_abs_drift_e8": max_drift,
    }
    return {
        "cand_id": cand_id, "cand_idx": cand_idx, "family": res_98h.get("family", cand_id.split("_")[0]),
        "rule_spec": rule_spec, "param_sha256": sha, "supports_v41": supports_v41, "f3": f3_out,
        "cohorts": {"dedup_ex_v2": _summarize_cohort_effects(eb_fric, COHORT_DEDUP_EX_V2, _count_cohort_tps(snap_98h, COHORT_DEDUP_EX_V2)[0]),
                    "all_cycle_fortress": _summarize_cohort_effects(eb_fric, COHORT_ALL_CYCLE_FORTRESS, _count_cohort_tps(snap_98h, COHORT_ALL_CYCLE_FORTRESS)[0])},
        "v41": v41_info, "cycle_flush": cycle_flush, "placebo": placebo, "gates": gates,
        "break_even": {"applies": is_cut_rule, "rule_key": be_key, "be_base_pct": be_pct, "p_liq_cond_pct": p_liq_cond if is_cut_rule else None, "saved_liq_count": saved_cnt, "n_cuts": n_cuts},
        "h1_neg_warn": bool(g1 and g2 and g3 and not g5), "fail_reasons": [k for k, ok in gates.items() if not ok], "verdict": verdict,
        "no_cd_ablation": nocd, "no_cd_f3": _summarize_cohort_effects(nocd, COHORT_F3, f3_tps) if isinstance(nocd, dict) else None,
        "false_alarm_asymmetry": res_98h.get("false_alarm_asymmetry"), "extra_diagnostics": extra_diag,
    }
